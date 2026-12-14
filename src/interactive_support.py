#!/usr/bin/env python3
"""Gemini Agent 会话续聊解析（含分享短链/URL/末轮坐标拉取）与交互选择卡片引擎。

支持的三类原生交互选择组件（均基于真实服务端协议验证）：
1. questionnaire (hNvQHb 扩展 key '151')：多题单选/多选澄清问卷，支持自定义“其他”答案；
   提交格式严格对齐网页端：`回答了 N 个问题\\n\\n问题1\\n答案1\\n\\n问题2\\n答案2`。
2. action_card (hNvQHb 扩展 key '154')：操作确认卡片（如“运行命令”的“允许”/“不允许”）；
   完整呈现风险提示与操作详情，由用户本人显式选择后发送对应按钮值，绝不静默代签。
3. elicitations (正文 XML 标签 <ElicitationsGroup>/<Elicitation>/<FollowUp>)：
   推荐追问/方向选择按钮，选中后发送对应 query。
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
import time
import urllib.parse
import uuid
from pathlib import Path
from typing import Any

import i18n

ACTION_CARD_URL_RE = re.compile(r"https?://googleusercontent\.com/action_card_content/[A-Za-z0-9_-]+")
ELICITATIONS_GROUP_RE = re.compile(
    r"<ElicitationsGroup(?:\s+([^>]*?))?>(.*?)</ElicitationsGroup>",
    re.S | re.I,
)
ELICITATION_ITEM_RE = re.compile(
    r"<Elicitation\s+([^>]*?)/?>",
    re.S | re.I,
)
FOLLOWUP_ITEM_RE = re.compile(
    r"<FollowUp\s+([^>]*?)/?>",
    re.S | re.I,
)
SEQUENCE_BLOCK_RE = re.compile(r"<Sequence\b[^>]*>(.*?)</Sequence>", re.S | re.I)
STEP_BLOCK_RE = re.compile(r"<Step(?:\s+([^>]*?))?>(.*?)</Step>", re.S | re.I)
EXPANSION_BLOCK_RE = re.compile(r"<Expansion(?:\s+([^>]*?))?>(.*?)</Expansion>", re.S | re.I)
XML_ATTR_RE = re.compile(r'([A-Za-z0-9_:-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', re.S)

CONV_ID_RE = re.compile(r"^c_[0-9a-f]{8,}$", re.I)
HEX_ID_RE = re.compile(r"^[0-9a-f]{12,32}$", re.I)
GEMINI_CONV_URL_RE = re.compile(
    r"https?://gemini\.google\.com/(?:u/\d+/)?(?:app|agent|gem/[^/?#]+)/([0-9a-f]{12,32})(?:[/?#]|$)",
    re.I,
)
GEMINI_SHARE_URL_RE = re.compile(
    r"https://(?:share\.gemini\.google/[A-Za-z0-9_-]+|gemini\.google\.com/(?:u/\d+/)?share/[A-Za-z0-9_-]+)(?:\?[A-Za-z0-9_=&%-]+)?",
    re.I,
)


def _parse_xml_attrs(attr_str: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    if not attr_str:
        return attrs
    for m in XML_ATTR_RE.finditer(attr_str):
        key = m.group(1).strip()
        val = m.group(2) if m.group(2) is not None else (m.group(3) or "")
        attrs[key] = html.unescape(val).strip()
    return attrs


def extract_prompts_from_text(text: str) -> tuple[str, list[dict[str, Any]]]:
    """从回复文本中提取 <ElicitationsGroup>/<Elicitation>/<FollowUp> 交互选项，并生成整洁阅读文本。"""
    if not text:
        return "", []

    prompts: list[dict[str, Any]] = []
    cleaned = text

    def _consume_group(match: re.Match[str]) -> str:
        group_attrs = _parse_xml_attrs(match.group(1) or "")
        body = match.group(2) or ""
        options: list[dict[str, str]] = []
        for item_m in ELICITATION_ITEM_RE.finditer(body):
            item_attrs = _parse_xml_attrs(item_m.group(1) or "")
            label = item_attrs.get("label") or item_attrs.get("title") or ""
            query = item_attrs.get("query") or label
            if label:
                options.append({"label": label, "value": query})
        if options:
            prompts.append({
                "kind": "elicitations",
                "source": "xml_elicitations_group",
                "message": group_attrs.get("message") or "可选后续方向：",
                "options": options,
            })
        return ""

    cleaned = ELICITATIONS_GROUP_RE.sub(_consume_group, cleaned)

    standalone_elicitations: list[dict[str, str]] = []

    def _consume_single_elicitation(match: re.Match[str]) -> str:
        attrs = _parse_xml_attrs(match.group(1) or "")
        label = attrs.get("label") or attrs.get("title") or ""
        query = attrs.get("query") or label
        if label:
            standalone_elicitations.append({"label": label, "value": query})
        return ""

    cleaned = ELICITATION_ITEM_RE.sub(_consume_single_elicitation, cleaned)

    followups: list[dict[str, str]] = []

    def _consume_followup(match: re.Match[str]) -> str:
        attrs = _parse_xml_attrs(match.group(1) or "")
        label = attrs.get("label") or attrs.get("title") or ""
        query = attrs.get("query") or label
        if label:
            followups.append({"label": label, "value": query})
        return ""

    cleaned = FOLLOWUP_ITEM_RE.sub(_consume_followup, cleaned)

    merged_extra = standalone_elicitations + followups
    if merged_extra:
        prompts.append({
            "kind": "elicitations",
            "source": "xml_followup",
            "message": "推荐后续追问：",
            "options": merged_extra,
        })

    # 将 <Sequence>/<Step> 和 <Expansion> 转成整洁易读排版
    def _format_sequence(match: re.Match[str]) -> str:
        inner = match.group(1) or ""
        steps_out: list[str] = []
        step_idx = 0

        def _fmt_step(sm: re.Match[str]) -> str:
            nonlocal step_idx
            step_idx += 1
            attrs = _parse_xml_attrs(sm.group(1) or "")
            title = attrs.get("title") or f"步骤 {step_idx}"
            subtitle = attrs.get("subtitle") or ""
            body = (sm.group(2) or "").strip()
            head = f"{step_idx}. **{title}**" + (f"（{subtitle}）" if subtitle else "")
            steps_out.append(f"{head}\n{body}" if body else head)
            return ""

        rem = STEP_BLOCK_RE.sub(_fmt_step, inner).strip()
        if steps_out:
            joined = "\n\n".join(steps_out)
            return f"{joined}\n\n{rem}".strip() if rem else joined
        return rem

    cleaned = SEQUENCE_BLOCK_RE.sub(_format_sequence, cleaned)

    def _format_expansion(match: re.Match[str]) -> str:
        attrs = _parse_xml_attrs(match.group(1) or "")
        term = attrs.get("term") or ""
        body = (match.group(2) or "").strip()
        if term and body:
            return f"{term}（{body}）"
        return term or body

    cleaned = EXPANSION_BLOCK_RE.sub(_format_expansion, cleaned)

    # 移除正文里的裸 action_card_content 占位链接行（下方会渲染结构化卡片）
    cleaned = ACTION_CARD_URL_RE.sub("", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned, prompts


def _parse_card_151(payload: Any) -> dict[str, Any] | None:
    """解析 hNvQHb 扩展 key '151'（多题交互选择问卷）。"""
    if not isinstance(payload, list) or not payload:
        return None

    q_list_raw = payload[0] if isinstance(payload[0], list) else payload
    if not isinstance(q_list_raw, list):
        return None


    questions: list[dict[str, Any]] = []
    for item in q_list_raw:
        if not isinstance(item, list) or not item:
            continue
        q_text = str(item[0] or "").strip()
        if not q_text:
            continue
        raw_opts = item[1] if len(item) > 1 and isinstance(item[1], list) else []
        options: list[dict[str, str]] = []
        for opt in raw_opts:
            if isinstance(opt, list) and opt:
                label = str(opt[0] or "").strip()
                val = str(opt[1] if len(opt) > 1 and opt[1] is not None else label).strip()
                if label:
                    options.append({"label": label, "value": val or label})
            elif isinstance(opt, str) and opt.strip():
                options.append({"label": opt.strip(), "value": opt.strip()})
        sel_mode = item[2] if len(item) > 2 and isinstance(item[2], int) else 1
        if options:
            questions.append({
                "question": q_text,
                "options": options,
                "multi": (sel_mode == 2),
                "selection_mode": sel_mode,
            })
    if not questions:
        return None

    return {
        "kind": "questionnaire",
        "source": "card_151",
        "questions": questions,
    }


def _extract_action_button(btn_group: Any, role: str) -> list[dict[str, str]]:
    """提取 Action Card '154' 中的操作按钮列表（索引 6 主按钮 / 索引 8 次按钮）。"""
    out: list[dict[str, str]] = []
    if not isinstance(btn_group, list):
        return out
    for btn in btn_group:
        if not isinstance(btn, list) or not btn:
            continue
        label = str(btn[0] or "").strip()
        submit_val = label
        if len(btn) > 1 and isinstance(btn[1], list):
            for elem in reversed(btn[1]):
                if isinstance(elem, str) and elem.strip():
                    submit_val = elem.strip()
                    break
        done_label = str(btn[9]).strip() if len(btn) > 9 and isinstance(btn[9], str) else ""
        if label:
            out.append({
                "label": label,
                "value": submit_val or label,
                "role": role,
                "done_label": done_label,
            })
    return out


def _parse_card_154(payload: Any, card_url: str = "") -> dict[str, Any] | None:
    """解析 hNvQHb 扩展 key '154'（Action Card 操作确认卡片）。"""
    if not isinstance(payload, list) or len(payload) < 3:
        return None

    title = str(payload[1] or "").strip() if len(payload) > 1 and payload[1] is not None else "操作确认"
    warning = str(payload[2] or "").strip() if len(payload) > 2 and payload[2] is not None else ""
    primary_btns = _extract_action_button(payload[6] if len(payload) > 6 else None, "primary")
    secondary_btns = _extract_action_button(payload[8] if len(payload) > 8 else None, "secondary")
    options = primary_btns + secondary_btns
    footnote = str(payload[10] or "").strip() if len(payload) > 10 and isinstance(payload[10], str) else ""

    details: list[dict[str, str]] = []
    raw_details = payload[11] if len(payload) > 11 and isinstance(payload[11], list) else []
    for d in raw_details:
        if isinstance(d, list) and len(d) >= 3:
            icon = str(d[0] or "").strip()
            d_label = str(d[1] or "").strip()
            d_content = str(d[2] or "").strip()
            if d_label or d_content:
                details.append({"icon": icon, "label": d_label or "详情", "content": d_content})

    if not options and not details and not warning:
        return None

    if not options:
        is_cjk = bool(re.search(r"[\u4e00-\u9fff]", f"{title} {warning}"))
        if is_cjk:
            options = [
                {"label": "允许", "value": "允许", "role": "primary", "done_label": "已允许"},
                {"label": "不允许", "value": "不允许", "role": "secondary", "done_label": "已拒绝"},
            ]
        else:
            options = [
                {"label": "Allow", "value": "Allow", "role": "primary", "done_label": "Allowed"},
                {"label": "Deny", "value": "Deny", "role": "secondary", "done_label": "Denied"},
            ]
    return {
        "kind": "action_card",
        "source": "card_154",
        "card_url": card_url,
        "title": title or "操作确认",
        "warning": warning,
        "footnote": footnote,
        "details": details,
        "options": options,
    }


def extract_prompts_from_card_container(container: Any) -> list[dict[str, Any]]:
    """递归扫描 candidate 扩展字段（通常位于 cand[12][34]），提取 151 选择问卷与 154 操作确认卡片。"""
    prompts: list[dict[str, Any]] = []
    seen_sigs: set[str] = set()

    def _walk(node: Any, nearby_url: str = "") -> None:
        if isinstance(node, dict):
            if "151" in node:
                parsed_151 = _parse_card_151(node["151"])
                if parsed_151:
                    sig = "151:" + json.dumps(parsed_151["questions"], ensure_ascii=False, sort_keys=True)
                    if sig not in seen_sigs:
                        seen_sigs.add(sig)
                        prompts.append(parsed_151)
            if "154" in node:
                parsed_154 = _parse_card_154(node["154"], card_url=nearby_url)
                if parsed_154:
                    sig = f"154:{parsed_154['title']}:{nearby_url}:{len(parsed_154['details'])}"
                    if sig not in seen_sigs:
                        seen_sigs.add(sig)
                        prompts.append(parsed_154)
            for k, v in node.items():
                if k in ("151", "154"):
                    continue
                if isinstance(v, (list, dict)):
                    _walk(v, nearby_url)
        elif isinstance(node, list):
            local_url = nearby_url
            for item in node:
                if isinstance(item, list) and item and isinstance(item[0], str) and "action_card_content/" in item[0]:
                    local_url = item[0]
                elif isinstance(item, str) and "action_card_content/" in item:
                    local_url = item
            for item in node:
                if isinstance(item, (list, dict)):
                    _walk(item, local_url)

    _walk(container)
    return prompts


def format_questionnaire_answer(questions: list[dict[str, Any]], answers: list[str], *, locale: str = "") -> str:
    """按网页版 Gemini 真实提交协议格式化多题选择答案（自动按题目语言或账号 locale 适配中英文头部）。"""
    pairs: list[tuple[str, str]] = []
    for q, ans in zip(questions, answers):
        q_text = str(q.get("question") or "").strip()
        a_text = str(ans or "").strip()
        if q_text and a_text:
            pairs.append((q_text, a_text))
    if not pairs:
        return ""
    sample_text = " ".join(f"{q} {a}" for q, a in pairs)
    use_zh = locale.lower().startswith("zh") or bool(re.search(r"[\u4e00-\u9fff]", sample_text))
    if use_zh:
        header = f"回答了 {len(pairs)} 个问题"
    else:
        noun = "question" if len(pairs) == 1 else "questions"
        header = f"Answered {len(pairs)} {noun}"
    blocks = [f"{q}\n{a}" for q, a in pairs]
    return header + "\n\n" + "\n\n".join(blocks)


def has_blocking_prompt(prompts: list[dict[str, Any]]) -> bool:
    """是否存在等待用户选择的阻塞式交互卡片（151 选择问卷或 154 操作确认卡）。"""
    return any(p.get("kind") in ("questionnaire", "action_card") for p in prompts)


def pick_primary_prompt(prompts: list[dict[str, Any]]) -> dict[str, Any] | None:
    """按优先级选取应展示的主交互卡片：questionnaire > action_card > elicitations。"""
    for kind in ("questionnaire", "action_card", "elicitations"):
        for p in prompts:
            if p.get("kind") == kind:
                return p
    return prompts[0] if prompts else None


def needs_card_hydration(summary: dict[str, Any]) -> bool:
    """判断本轮流式响应是否需要通过 hNvQHb 补全 151/154 交互选择卡片。"""
    if not isinstance(summary, dict) or not summary.get("conversationId"):
        return False
    if summary.get("errors"):
        return False
    existing = summary.get("interactive_prompts") or []
    if has_blocking_prompt(existing):
        return False
    raw_text = str(summary.get("text") or "")
    stripped = raw_text.strip()
    if not stripped:
        return True
    if ACTION_CARD_URL_RE.search(raw_text):
        return True
    if "您确定要继续执行此操作吗" in stripped or "Are you sure you want to proceed" in stripped:
        return True
    return False


def _extract_thoughts_from_cand(cand: list[Any]) -> list[str]:
    """从 hNvQHb candidate 的索引 37 提取思考摘要文本列表。"""
    out: list[str] = []
    if len(cand) <= 37 or not isinstance(cand[37], list) or not cand[37]:
        return out
    t_block = cand[37]
    if isinstance(t_block[0], list) and t_block[0] and isinstance(t_block[0][0], str):
        for ln in t_block[0][0].splitlines():
            s = ln.strip()
            if s and s not in out:
                out.append(s)
    return out


def fetch_conversation_turns(
    conv_id: str,
    state: dict[str, Any],
    cookie_str: str,
    *,
    limit: int = 10,
    timeout: int = 20,
    allow_interactive_bootstrap: bool = False,
    _retried: bool = False,
) -> list[dict[str, Any]]:
    """通过只读 batchexecute hNvQHb 拉取指定会话历史轮次（按时间正序：旧 -> 新）。"""
    import agx_cli as ga

    cid = str(conv_id or "").strip()
    if not cid:
        return []
    payload = json.dumps([cid, max(1, int(limit)), None, 1, [0], [4], None, 1], separators=(",", ":"))
    http_status, entries = ga.call_batchexecute(
        rpc_id="hNvQHb",
        inner_payload=payload,
        cookie_str=cookie_str,
        bl=str(state.get("bl") or ga.DEFAULT_BL),
        f_sid=str(state.get("f_sid") or ""),
        snlm0e=str(state.get("snlm0e") or ""),
        rpc_prefix=str(state.get("rpc_prefix") or ga.DEFAULT_RPC_PREFIX),
        timeout=timeout,
    )
    raw_turns: list[Any] = []
    rpc_error = http_status != "200"
    if http_status == "200":
        for entry in entries:
            if not isinstance(entry, list) or not entry:
                continue
            if entry[0] == "er":
                rpc_error = True
            elif len(entry) >= 3 and entry[0] == "wrb.fr" and entry[1] == "hNvQHb":
                if entry[2]:
                    try:
                        parsed = json.loads(entry[2])
                    except json.JSONDecodeError:
                        continue
                    if isinstance(parsed, list) and parsed and isinstance(parsed[0], list):
                        raw_turns = parsed[0]
                        break
                else:
                    rpc_error = True

    if not raw_turns and rpc_error and not _retried:
        try:
            import chrome_cookie as _cc

            ok_ref, new_ck, new_st = _cc.refresh_or_bootstrap_session(
                state,
                allow_interactive_bootstrap=allow_interactive_bootstrap,
            )
            if ok_ref and new_ck:
                state.update(new_st)
                return fetch_conversation_turns(
                    cid,
                    state,
                    new_ck,
                    limit=limit,
                    timeout=timeout,
                    allow_interactive_bootstrap=False,
                    _retried=True,
                )
        except Exception:  # noqa: BLE001
            pass

    if http_status != "200":
        return []

    parsed_turns: list[dict[str, Any]] = []
    for t in raw_turns:
        if not isinstance(t, list) or not t:
            continue
        ids = t[0] if isinstance(t[0], list) else []
        t_cid = str(ids[0]) if len(ids) > 0 and ids[0] else cid
        req_id = str(ids[1]) if len(ids) > 1 and ids[1] else ""

        user_text = ""
        if len(t) > 2 and isinstance(t[2], list) and t[2]:
            if isinstance(t[2][0], list) and t[2][0] and isinstance(t[2][0][0], str):
                user_text = t[2][0][0]
            elif isinstance(t[2][0], str):
                user_text = t[2][0]

        resp_id = ""
        raw_ans = ""
        thoughts: list[str] = []
        card_prompts: list[dict[str, Any]] = []

        if len(t) > 3 and isinstance(t[3], list) and t[3]:
            cands = t[3][0] if isinstance(t[3][0], list) else []
            cand: list[Any] = []
            if cands:
                if isinstance(cands[0], list) and cands[0] and isinstance(cands[0][0], str):
                    cand = cands[0]
                elif isinstance(cands[0], str):
                    cand = cands
            if cand:
                resp_id = str(cand[0] or "")
                if len(cand) > 1 and isinstance(cand[1], list) and cand[1] and isinstance(cand[1][0], str):
                    raw_ans = cand[1][0]
                thoughts = _extract_thoughts_from_cand(cand)
                if len(cand) > 12 and cand[12] is not None:
                    card_prompts.extend(extract_prompts_from_card_container(cand[12]))

        display_text, xml_prompts = extract_prompts_from_text(raw_ans)
        all_prompts = card_prompts + xml_prompts

        parsed_turns.append({
            "conversationId": t_cid,
            "requestId": req_id,
            "responseId": resp_id,
            "user_text": user_text,
            "assistant_text": raw_ans,
            "display_text": display_text,
            "thoughts": thoughts,
            "interactive_prompts": all_prompts,
        })

    # hNvQHb 返回顺序为最新在前，反转为时间正序（旧 -> 新）
    parsed_turns.reverse()
    return parsed_turns


def hydrate_summary_interactive_prompts(
    summary: dict[str, Any],
    state: dict[str, Any],
    cookie_str: str,
    *,
    persist_conversation: bool = True,
    history_limit: int = 3,
    wait_for_completion_seconds: float = 0.0,
    cancel_event: Any = None,
    on_frame: Any = None,
) -> dict[str, Any]:
    """为单轮 summary 补充提取正文 XML 选项，通过 hNvQHb 补齐 151/154 卡片，并在 GFE ~270s 提前收口时自动跟进后台完结。"""
    import agx_cli as ga

    if not isinstance(summary, dict) or not summary:
        return summary

    raw_text = str(summary.get("text") or "")
    display_text, xml_prompts = extract_prompts_from_text(raw_text)
    prompts: list[dict[str, Any]] = list(summary.get("interactive_prompts") or [])
    if xml_prompts and not any(p.get("kind") == "elicitations" for p in prompts):
        prompts.extend(xml_prompts)
    summary["interactive_prompts"] = prompts
    summary["display_text"] = display_text

    if cookie_str and needs_card_hydration(summary):
        cid = str(summary.get("conversationId") or "")
        want_resp = str(summary.get("responseId") or "")
        want_req = str(summary.get("requestId") or "")
        phases = list(summary.get("phases") or [])
        stream_cut_midflight = bool(
            wait_for_completion_seconds > 0
            and not raw_text.strip()
            and not summary.get("errors")
            and (want_req or want_resp)
            and phases
            and phases[-1] not in ga.TERMINAL_PHASES
        )
        poll_deadline = time.monotonic() + (float(wait_for_completion_seconds) if stream_cut_midflight else 0.0)
        turns: list[dict[str, Any]] = []
        target_turn: dict[str, Any] | None = None

        while True:
            try:
                turns = fetch_conversation_turns(cid, state, cookie_str, limit=max(3, history_limit), timeout=15)
            except Exception:  # noqa: BLE001
                turns = []

            target_turn = None
            for cand_t in reversed(turns):
                if want_resp and cand_t.get("responseId") == want_resp:
                    target_turn = cand_t
                    break
                if want_req and cand_t.get("requestId") == want_req:
                    target_turn = cand_t
                    break
            if target_turn is None and turns and not stream_cut_midflight:
                target_turn = turns[-1]

            if target_turn is not None:
                t_thoughts = [str(x) for x in (target_turn.get("thoughts") or []) if x]
                if t_thoughts:
                    cur_th = list(summary.get("thoughts") or [])
                    for th in t_thoughts:
                        if th not in cur_th:
                            cur_th.append(th)
                    summary["thoughts"] = cur_th
                    if on_frame is not None and stream_cut_midflight:
                        try:
                            on_frame(
                                {
                                    "conversationId": cid,
                                    "requestId": str(target_turn.get("requestId") or want_req),
                                    "responseId": str(target_turn.get("responseId") or want_resp),
                                    "thoughts": cur_th,
                                    "thought_headers": [],
                                    "status_updates": [],
                                    "text": str(target_turn.get("assistant_text") or ""),
                                    "phase": "COMPLETED" if target_turn.get("assistant_text") else "STREAMING",
                                    "errors": [],
                                    "modelAttributionName": "",
                                    "resolvedModeCategory": "",
                                },
                                {},
                            )
                        except Exception:  # noqa: BLE001
                            pass

                has_done_payload = bool(
                    (target_turn.get("assistant_text") or "").strip()
                    or has_blocking_prompt(target_turn.get("interactive_prompts") or [])
                )
                if not stream_cut_midflight or has_done_payload:
                    if stream_cut_midflight and has_done_payload and (not phases or phases[-1] not in ga.TERMINAL_PHASES):
                        phases.append("COMPLETED")
                        summary["phases"] = phases
                    break

            if not stream_cut_midflight or time.monotonic() >= poll_deadline:
                break
            if cancel_event is not None:
                if cancel_event.wait(3.0):
                    break
            else:
                time.sleep(3.0)

        if target_turn is not None:
            card_prompts = [
                p for p in (target_turn.get("interactive_prompts") or [])
                if p.get("kind") in ("questionnaire", "action_card")
            ]
            if card_prompts:
                summary["interactive_prompts"] = card_prompts + [
                    p for p in prompts if p.get("kind") not in ("questionnaire", "action_card")
                ]
            if not summary.get("text") and target_turn.get("assistant_text"):
                summary["text"] = str(target_turn["assistant_text"])
                d_txt, more_xml = extract_prompts_from_text(summary["text"])
                summary["display_text"] = d_txt
                if more_xml and not any(p.get("kind") == "elicitations" for p in summary["interactive_prompts"]):
                    summary["interactive_prompts"].extend(more_xml)
            if target_turn.get("requestId") and not summary.get("requestId"):
                summary["requestId"] = str(target_turn["requestId"])
            if target_turn.get("responseId") and not summary.get("responseId"):
                summary["responseId"] = str(target_turn["responseId"])
            if persist_conversation and cid and (summary.get("requestId") or summary.get("responseId")):
                target_sf = ga._state_file_from_state(state)
                with ga._state_flock(ga._lock_for_state_file(target_sf)):
                    disk_st = ga.load_state(target_sf)
                    base_st = disk_st if disk_st else state
                    last_conv = dict(base_st.get("last_conversation") or {})
                    last_conv["conversationId"] = cid
                    if summary.get("requestId"):
                        last_conv["parentRequestId"] = str(summary["requestId"])
                    if summary.get("responseId"):
                        last_conv["parentResponseId"] = str(summary["responseId"])
                    state["last_conversation"] = last_conv
                    base_st["last_conversation"] = last_conv
                    ga.save_state(base_st, target_sf)

    return summary


def _extract_share_title(share_url: str, timeout: int = 15) -> str:
    """只读跟踪分享短链重定向并提取页面标题（严格限制 HTTPS 协议，复用 curl -K 以继承 network.proxy 与 user_agent）。"""
    import agx_cli as ga

    _, _, raw_html = ga.run_curl_request(
        url=share_url,
        method="GET",
        follow_redirects=True,
        timeout=timeout,
        https_only=True,
        max_redirs=5,
    )
    if not raw_html:
        return ""
    title = ""
    m_og = re.search(r'property=["\']og:title["\'][^>]*content=["\']([^"\']+)["\']', raw_html, re.I)
    if not m_og:
        m_og = re.search(r'content=["\']([^"\']+)["\'][^>]*property=["\']og:title["\']', raw_html, re.I)
    if m_og:
        title = html.unescape(m_og.group(1))
    else:
        m_t = re.search(r"<title[^>]*>(.*?)</title>", raw_html, re.S | re.I)
        if m_t:
            title = html.unescape(m_t.group(1))
    title = re.sub(r"[\u200e\u200f\u202a-\u202e\ufeff]", "", title).strip()
    title = re.sub(r"^(?:Google\s+)?Gemini\s*[-–—|:]\s*", "", title, flags=re.I).strip()
    return title


def _normalize_title_key(text: str) -> str:
    return re.sub(r"\s+", "", text or "").strip().lower()


def fetch_account_conversations(
    state: dict[str, Any],
    cookie_str: str,
    *,
    limit: int = 30,
    include_all: bool = True,
    page_token: str | None = None,
    timeout: int = 20,
    allow_interactive_bootstrap: bool = False,
    _retried: bool = False,
) -> dict[str, Any]:
    """通过只读 batchexecute MaZiqc 拉取账号下的历史会话列表（遇到旧 Cookie 轮换失效时自动从本机 Chrome 自愈重拉）。"""
    import agx_cli as ga

    filter_obj = (
        [None, None, 1, None, None, None, None, None, None, 1]
        if include_all
        else [None, None, 1, None, None, None, 1, None, None, 1]
    )
    inner_arg = json.dumps([max(1, int(limit)), page_token or None, filter_obj], separators=(",", ":"))
    http_status, entries = ga.call_batchexecute(
        rpc_id="MaZiqc",
        inner_payload=inner_arg,
        cookie_str=cookie_str,
        bl=str(state.get("bl") or ga.DEFAULT_BL),
        f_sid=str(state.get("f_sid") or ""),
        snlm0e=str(state.get("snlm0e") or ""),
        rpc_prefix=str(state.get("rpc_prefix") or ga.DEFAULT_RPC_PREFIX),
        timeout=timeout,
    )
    convs: list[dict[str, Any]] = []
    next_tok = ""
    rpc_error = http_status != "200"
    if http_status == "200":
        for entry in entries:
            if not isinstance(entry, list) or not entry:
                continue
            if entry[0] == "er":
                rpc_error = True
            elif len(entry) >= 3 and entry[0] == "wrb.fr" and entry[1] == "MaZiqc":
                if entry[2]:
                    convs, next_tok = ga.parse_maziqc_conversations(json.loads(entry[2]))
                    break
                rpc_error = True

    auth_expired = False
    if not _retried and (rpc_error or (not convs and not page_token)):
        need_chrome_recover = False
        if not cookie_str or http_status in ("401", "403") or rpc_error:
            need_chrome_recover = True
        else:
            # MaZiqc 在 Cookie 过期退化为访客态时可能返回 HTTP 200 + 空数组；在线核验一次真实登录态以区分"真新号 0 记录"与"Cookie 已过期"
            try:
                old_snlm0e = str(state.get("snlm0e") or "")
                target_cf = Path(str(state["_cookie_file"])) if state.get("_cookie_file") else None
                target_sf = Path(str(state["_state_file"])) if state.get("_state_file") else None
                synced = ga.perform_sync(
                    cookie_file=target_cf,
                    allow_unauth=False,
                    quiet=True,
                    state_file=target_sf,
                    write_env=(target_sf is None),
                )
                state.update(synced)
                if not synced.get("logged_in"):
                    need_chrome_recover = True
                elif synced.get("snlm0e") and str(synced.get("snlm0e")) != old_snlm0e:
                    return fetch_account_conversations(
                        state,
                        cookie_str,
                        limit=limit,
                        include_all=include_all,
                        page_token=page_token,
                        timeout=timeout,
                        allow_interactive_bootstrap=False,
                        _retried=True,
                    )
            except Exception:  # noqa: BLE001
                need_chrome_recover = True

        if need_chrome_recover:
            recovered = False
            try:
                import chrome_cookie as _cc

                ok_ref, new_ck, new_st = _cc.refresh_or_bootstrap_session(
                    state,
                    allow_interactive_bootstrap=allow_interactive_bootstrap,
                )
                if ok_ref and new_ck:
                    state.update(new_st)
                    retried_res = fetch_account_conversations(
                        state,
                        new_ck,
                        limit=limit,
                        include_all=include_all,
                        page_token=page_token,
                        timeout=timeout,
                        allow_interactive_bootstrap=False,
                        _retried=True,
                    )
                    retried_res["refreshed_from_chrome"] = True
                    return retried_res
            except Exception:  # noqa: BLE001
                recovered = False
            if not recovered:
                auth_expired = True
                state["logged_in"] = False

    return {
        "http_status": http_status,
        "conversations": convs,
        "next_page_token": next_tok,
        "auth_expired": auth_expired,
        "refreshed_from_chrome": False,
    }


def is_direct_conversation_ref(raw_target: str) -> bool:
    """判断输入是否为显式会话 ID、网页会话 URL 或分享链接（否则视为搜索过滤关键字）。"""
    s = str(raw_target or "").strip()
    if not s:
        return False
    return bool(
        CONV_ID_RE.match(s)
        or HEX_ID_RE.match(s)
        or GEMINI_CONV_URL_RE.search(s)
        or GEMINI_SHARE_URL_RE.search(s)
    )


def run_conversation_picker_cli(
    state: dict[str, Any],
    cookie_str: str,
    pal: Any,
    *,
    query: str = "",
    limit: int = 25,
) -> str | None:
    """经典行式终端下的网页历史会话交互选择器，返回选中的 c_xxx 会话 ID（取消返回 None）。"""
    if not sys.stdin.isatty():
        return None

    all_convs: list[dict[str, Any]] = []
    next_tok: str | None = None
    filt = query.strip()

    def _load_page() -> None:
        nonlocal next_tok, cookie_str
        res = fetch_account_conversations(
            state,
            cookie_str,
            limit=limit,
            include_all=True,
            page_token=next_tok,
            allow_interactive_bootstrap=True,
        )
        if res.get("refreshed_from_chrome"):
            import agx_cli as _ga

            cf = Path(str(state["_cookie_file"])) if state.get("_cookie_file") else None
            cookie_str = (_ga.load_cookie(cf) if cf else _ga.load_cookie()) or cookie_str
        if res.get("auth_expired") and not res.get("conversations"):
            print(pal.error(i18n.tr("当前登录 Cookie 已过期失效，请先在终端运行一次 `agx login` 自动连接本机 Chrome。")))
        seen_ids = {c["id"] for c in all_convs}
        for c in res["conversations"]:
            if c["id"] not in seen_ids:
                all_convs.append(c)
                seen_ids.add(c["id"])
        next_tok = res["next_page_token"] or None

    _load_page()
    while True:
        low = filt.lower()
        shown = [c for c in all_convs if (not low or low in c["title"].lower() or low in c["id"].lower())]
        hdr = i18n.tr(f"Gemini 网页历史会话 ({len(shown)}/{len(all_convs)} 条)") + (i18n.tr(f" · 过滤: {filt}") if filt else "")
        print(pal.header(hdr))
        if not shown:
            print(pal.warn(i18n.tr("  未匹配到会话。")))
        else:
            for idx, c in enumerate(shown[:25], 1):
                pin = pal.warn(i18n.tr(" [置顶]")) if c.get("pinned") else ""
                print(f"  {pal.model(f'[{idx:2d}]')} {c['title']}{pin}  {pal.meta(c['id'])}")
        more_hint = i18n.tr(" · n 加载更多") if next_tok else ""
        try:
            raw = input(i18n.tr(f"输入编号接续（输入文字过滤{more_hint} · 回车取消）: ")).strip()
        except (EOFError, KeyboardInterrupt):
            print("")
            return None

        if not raw or raw.lower() in ("q", "quit", "cancel"):
            return None

        if raw.lower() == "n" and next_tok:
            _load_page()
            continue
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(shown[:25]):
                return str(shown[idx - 1]["id"])
            print(pal.warn(i18n.tr("编号超出范围。")))
            continue
        if raw == "*":
            filt = ""
            continue
        filt = raw


def _search_account_conversations_by_title(
    title: str,
    state: dict[str, Any],
    cookie_str: str,
    *,
    max_pages: int = 5,
    page_size: int = 30,
) -> dict[str, Any] | None:
    """分页调用 MaZiqc (--all 范围) 按标题查找当前账号下匹配的会话 ID。"""
    import agx_cli as ga

    want_exact = title.strip()
    want_norm = _normalize_title_key(title)
    if not want_norm:
        return None

    page_token: str | None = None
    fallback_match: dict[str, Any] | None = None
    cur_ck = cookie_str

    for page_idx in range(max_pages):
        res = fetch_account_conversations(
            state,
            cur_ck,
            limit=page_size,
            include_all=True,
            page_token=page_token,
            timeout=20,
            allow_interactive_bootstrap=(page_idx == 0 and sys.stdin.isatty()),
        )
        if res.get("refreshed_from_chrome"):
            cf = Path(str(state["_cookie_file"])) if state.get("_cookie_file") else None
            cur_ck = (ga.load_cookie(cf) if cf else ga.load_cookie()) or cur_ck
        if res.get("http_status") != "200":
            break
        convs = list(res.get("conversations") or [])
        next_tok = str(res.get("next_page_token") or "")
        for c in convs:
            ct = str(c.get("title") or "").strip()
            if ct == want_exact:
                return c
            if fallback_match is None and _normalize_title_key(ct) == want_norm:
                fallback_match = c
        if not next_tok:
            break
        page_token = next_tok

    return fallback_match


def resolve_conversation_target(
    raw_target: str,
    state: dict[str, Any],
    cookie_str: str,
    *,
    load_turns: bool = True,
    history_limit: int = 10,
) -> dict[str, Any]:
    """将 c_xxx、裸 ID、gemini.google.com 会话 URL 或 share.gemini.google 分享短链解析为真实会话坐标与历史轮次。"""
    target = str(raw_target or "").strip()
    if not target:
        raise ValueError(i18n.tr("会话目标不能为空。"))

    conv_id = ""
    title = ""
    source = "direct_id"

    if CONV_ID_RE.match(target):
        conv_id = target
    elif HEX_ID_RE.match(target):
        conv_id = f"c_{target.lower()}"
        source = "hex_id"
    else:
        m_url = GEMINI_CONV_URL_RE.search(target)
        if m_url:
            conv_id = f"c_{m_url.group(1).lower()}"
            source = "conversation_url"
        elif m_share := GEMINI_SHARE_URL_RE.search(target):
            share_url = m_share.group(0)
            share_title = _extract_share_title(share_url)
            if not share_title:
                raise ValueError(
                    i18n.tr(
                        f"未能从分享链接读取会话标题 ({share_url})。"
                        "请确认链接可公开访问，或先在浏览器打开后直接传入地址栏中的会话 URL。"
                    )
                )
            matched = _search_account_conversations_by_title(share_title, state, cookie_str)
            if not matched:
                raise ValueError(
                    i18n.tr(
                        f'分享链接标题为 "{share_title}"，但在当前账号最近会话中未找到同名对话。'
                        "若这是他人分享的只读快照，请先在浏览器打开该链接并点击“继续此对话”克隆到你的账号，再用 `agx list --all` 获取新 ID。"
                    )
                )
            conv_id = str(matched["id"])
            title = str(matched.get("title") or share_title)
            source = "share_url_matched"
        else:
            # 允许直接按标题关键字在账号列表中匹配
            matched = _search_account_conversations_by_title(target, state, cookie_str, max_pages=3)
            if matched:
                conv_id = str(matched["id"])
                title = str(matched.get("title") or target)
                source = "title_matched"
            else:
                raise ValueError(
                    i18n.tr(
                        f"无法识别会话标识: {target}（支持 c_xxx、16位ID、gemini.google.com/app|agent/... URL 或 share.gemini.google/... 分享链接）"
                    )
                )

    turns: list[dict[str, Any]] = []
    parent_req_id = ""
    parent_resp_id = ""
    if load_turns and cookie_str:
        turns = fetch_conversation_turns(conv_id, state, cookie_str, limit=history_limit)
        if turns:
            last_t = turns[-1]
            parent_req_id = str(last_t.get("requestId") or "")
            parent_resp_id = str(last_t.get("responseId") or "")

    return {
        "conversation_id": conv_id,
        "parent_request_id": parent_req_id,
        "parent_response_id": parent_resp_id,
        "title": title,
        "source": source,
        "turns": turns,
    }


def render_interactive_prompts_cli(prompts: list[dict[str, Any]], pal: Any) -> None:
    """在终端以清晰可读的卡片格式打印交互选择组件（151 问卷 / 154 确认卡 / 推荐追问）。"""
    if not prompts:
        return
    for p in prompts:
        kind = p.get("kind")
        if kind == "questionnaire":
            qs = p.get("questions") or []
            print(pal.header(i18n.tr(f"交互选择（共 {len(qs)} 个问题）")))
            for qi, q in enumerate(qs, 1):
                mode_tag = i18n.tr(" [多选]") if q.get("multi") else i18n.tr(" [单选]")
                print(f"  {pal.accent(f'Q{qi}.')} {q.get('question', '')}{pal.meta(mode_tag)}")
                for oi, opt in enumerate(q.get("options") or [], 1):
                    print(f"      {pal.model(f'[{oi}]')} {opt.get('label', '')}")
                print(f"      {pal.meta(i18n.tr('[0] 其他（自定义输入）'))}")
            print("")
        elif kind == "action_card":
            title = str(p.get("title") or i18n.tr("操作确认"))
            card_hdr = i18n.tr("⚠ 操作确认卡片: {0}").format("__AGX_TITLE__") if "{0}" in i18n.tr("⚠ 操作确认卡片: {0}") else f"{i18n.tr('⚠ 操作确认卡片')}: __AGX_TITLE__"
            print(pal._wrap("33", card_hdr.replace("__AGX_TITLE__", title)))
            if p.get("warning"):
                print(f"  {pal._wrap('31', str(p['warning']))}")
            for d in p.get("details") or []:
                d_lbl = str(d.get("label") or i18n.tr("详情"))
                print(f"  {pal._wrap('2', f'[{d_lbl}]')}")
                for ln in str(d.get("content") or "").splitlines()[:24]:
                    print(f"    {ln}")
                total_lines = len(str(d.get("content") or "").splitlines())
                if total_lines > 24:
                    print(pal.meta(i18n.tr(f"    ... (共 {total_lines} 行，已截断预览)")))
            if p.get("footnote"):
                print(f"  {pal._wrap('2', str(p['footnote']))}")
            btn_parts = [f"[{i}] {opt.get('label', '')}" for i, opt in enumerate(p.get("options") or [], 1)]
            print(i18n.tr(f"  可选操作: {pal.model('   '.join(btn_parts))}"))
            print("")
        elif kind == "elicitations":
            msg = str(p.get("message") or i18n.tr("推荐后续选项："))
            print(pal._wrap("1;36", msg))
            for oi, opt in enumerate(p.get("options") or [], 1):
                print(f"  {pal.model(f'[{oi}]')} {opt.get('label', '')}")
            print(pal.meta(i18n.tr("  （交互模式下输入 /pick [编号] 可直接选中发送）")))
            print("")


def run_interactive_picker_cli(
    prompts: list[dict[str, Any]],
    pal: Any,
    *,
    only_blocking: bool = False,
    direct_index: int | None = None,
) -> str | None:
    """在经典 REPL 或单轮 chat TTY 中交互式采集用户选择，返回要发送的下一轮文本（取消返回 None）。"""
    if not prompts:
        return None

    primary = pick_primary_prompt(prompts)
    if primary is None:
        return None

    kind = primary.get("kind")
    if only_blocking and kind not in ("questionnaire", "action_card"):
        return None


    if kind == "elicitations":
        opts = primary.get("options") or []
        if not opts:
            return None

        if direct_index is not None:
            if 1 <= direct_index <= len(opts):
                return str(opts[direct_index - 1]["value"])
            print(pal.warn(i18n.tr(f"编号超出范围（可选 1-{len(opts)}）。")))
            return None

        if not sys.stdin.isatty():
            return None

        print(pal.header(str(primary.get("message") or i18n.tr("选择一项后续方向："))))
        for oi, opt in enumerate(opts, 1):
            print(f"  {pal.model(f'[{oi}]')} {opt.get('label', '')}")
        try:
            raw = input(i18n.tr(f"请选择编号 (1-{len(opts)}，回车取消): ")).strip()
        except (EOFError, KeyboardInterrupt):
            print("")
            return None

        if not raw or raw.lower() in ("q", "quit", "cancel"):
            return None

        try:
            idx = int(raw)
        except ValueError:
            print(pal.warn(i18n.tr("无效编号，已取消选择。")))
            return None

        if 1 <= idx <= len(opts):
            return str(opts[idx - 1]["value"])
        print(pal.warn(i18n.tr(f"编号超出范围（可选 1-{len(opts)}）。")))
        return None


    if not sys.stdin.isatty():
        return None


    if kind == "action_card":
        opts = primary.get("options") or []
        if not opts:
            return None

        btn_hint = " / ".join(f"{i}={o['label']}" for i, o in enumerate(opts, 1))
        try:
            raw = input(i18n.tr(f"请审阅上述操作后选择 ({btn_hint}，直接回车取消不发送): ")).strip()
        except (EOFError, KeyboardInterrupt):
            print("")
            return None

        if not raw or raw.lower() in ("q", "quit", "cancel"):
            return None

        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(opts):
                return str(opts[idx - 1]["value"])
        for o in opts:
            if raw == o.get("label") or raw == o.get("value"):
                return str(o["value"])
        print(pal.warn(i18n.tr("未匹配到有效操作按钮，已取消。")))
        return None


    if kind == "questionnaire":
        qs = primary.get("questions") or []
        if not qs:
            return None

        answers: list[str] = []
        for qi, q in enumerate(qs, 1):
            opts = q.get("options") or []
            multi = bool(q.get("multi"))
            mode_desc = i18n.tr("可逗号多选，如 1,2") if multi else i18n.tr("输入编号")
            q_lbl = i18n.tr(f"问题 {qi}/{len(qs)}:")
            print(f"\n{pal.accent(q_lbl)} {q.get('question', '')}")
            for oi, opt in enumerate(opts, 1):
                print(f"  {pal.model(f'[{oi}]')} {opt.get('label', '')}")
            print(f"  {pal.meta(i18n.tr('[0] 其他（自定义输入）'))}")
            while True:
                try:
                    raw = input(i18n.tr(f"请选择 ({mode_desc}，0 自定义，q 取消): ")).strip()
                except (EOFError, KeyboardInterrupt):
                    print("")
                    return None

                if not raw or raw.lower() in ("q", "quit", "cancel"):
                    return None

                if raw == "0":
                    try:
                        custom = input(i18n.tr("请输入自定义回答: ")).strip()
                    except (EOFError, KeyboardInterrupt):
                        print("")
                        return None

                    if custom:
                        answers.append(custom)
                        break
                    print(pal.warn(i18n.tr("自定义内容不能为空。")))
                    continue
                if multi:
                    parts = [p.strip() for p in re.split(r"[,，\s]+", raw) if p.strip()]
                    picked: list[str] = []
                    valid = bool(parts)
                    for part in parts:
                        if part.isdigit() and 1 <= int(part) <= len(opts):
                            picked.append(str(opts[int(part) - 1]["value"]))
                        else:
                            valid = False
                            break
                    if valid and picked:
                        answers.append("、".join(picked))
                        break
                    print(pal.warn(i18n.tr(f"请输入有效编号（1-{len(opts)}，多项用逗号分隔）。")))
                else:
                    if raw.isdigit() and 1 <= int(raw) <= len(opts):
                        answers.append(str(opts[int(raw) - 1]["value"]))
                        break
                    # 也允许用户直接输入自定义答案文本
                    answers.append(raw)
                    break
        import agx_cli as _ga

        return format_questionnaire_answer(qs, answers, locale=_ga._get_effective_locale(_ga.load_state()))

    return None


AT_FILE_TOKEN_RE = re.compile(r"(?:^|(?<=\s))@([^\s\"'<>`]+)")
MAX_AT_FILE_BYTES = 128 * 1024
MAX_AT_TOTAL_BYTES = 256 * 1024
MAX_AT_IMAGE_BYTES = 20 * 1024 * 1024
MAX_AT_IMAGE_TOTAL_BYTES = 50 * 1024 * 1024
_IMAGE_EXT_TO_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".avif": "image/avif",
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
}
_BLOCKED_FILE_NAMES = frozenset({
    "cookie.txt",
    "config.json",
    "session.env",
    "session_state.json",
    "gateway_config.json",
    "gateway.env",
    "mcp_http_config.json",
    "mcp_http.log",
    "mcp_http_audit.log",
    ".env",
    ".netrc",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "credentials",
})
_BLOCKED_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".keystore")
_EXT_TO_LANG = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".jsx": "jsx",
    ".sh": "bash",
    ".zsh": "zsh",
    ".go": "go",
    ".rs": "rust",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".md": "markdown",
    ".sql": "sql",
    ".html": "html",
    ".css": "css",
}


def _is_sensitive_local_path(resolved_path: Any) -> bool:
    name_l = resolved_path.name.lower()
    if name_l in _BLOCKED_FILE_NAMES or name_l.startswith(".env.") or name_l.startswith("cookie.txt."):
        return True
    if any(name_l.endswith(suf) for suf in _BLOCKED_SUFFIXES):
        return True
    parts_l = {p.lower() for p in resolved_path.parts}
    if ".ssh" in parts_l or ".aws" in parts_l or ".gnupg" in parts_l:
        return True
    try:
        import agx_cli as _ga

        agx_dirs = {_ga.BASE_DIR.resolve()}
        env_home = os.environ.get("AGX_HOME", "").strip()
        if env_home:
            agx_dirs.add(Path(env_home).expanduser().resolve())
        rp = resolved_path.resolve()
        for ad in agx_dirs:
            if rp == ad or ad in rp.parents:
                return True
    except Exception:  # noqa: BLE001
        pass
    return False


def expand_at_file_references(prompt_text: str, *, cwd: str | None = None) -> tuple[str, list[dict[str, Any]]]:
    """将提示词中独立的 @path 本地文件引用安全展开为附带代码块（自动跳过不存在的路径，拦截敏感凭据与二进制文件）。"""
    from pathlib import Path

    if "@" not in prompt_text:
        return prompt_text, []

    base_dir = Path(cwd).expanduser().resolve() if cwd else Path.cwd().resolve()
    attached: list[dict[str, Any]] = []
    seen_resolved: set[str] = set()
    total_bytes = 0
    image_total_bytes = 0
    blocks: list[str] = []

    for m in AT_FILE_TOKEN_RE.finditer(prompt_text):
        raw_tok = m.group(1).rstrip(".,;:!?)]}")
        if not raw_tok or raw_tok.startswith("@"):
            continue
        # 仅当看起来像路径或真实文件时处理，避免误触普通 @handle
        cand = Path(raw_tok).expanduser()
        if not cand.is_absolute():
            cand = base_dir / cand
        if not cand.exists() or not cand.is_file():
            continue
        real_p = cand.resolve()
        if _is_sensitive_local_path(real_p):
            raise ValueError(i18n.tr(f"出于安全策略，拒绝通过 @file 附带敏感凭据文件: {raw_tok}"))
        real_key = str(real_p)
        if real_key in seen_resolved:
            continue
        size = real_p.stat().st_size
        ext_l = real_p.suffix.lower()
        if ext_l in _IMAGE_EXT_TO_MIME:
            if size <= 0:
                raise ValueError(f"@file 图片文件为空: {raw_tok}")
            if size > MAX_AT_IMAGE_BYTES:
                raise ValueError(f"@file 图片过大 ({size} 字节，上限 {MAX_AT_IMAGE_BYTES} 字节): {raw_tok}")
            if image_total_bytes + size > MAX_AT_IMAGE_TOTAL_BYTES:
                raise ValueError(f"@file 累计图片体积超限（上限 {MAX_AT_IMAGE_TOTAL_BYTES} 字节）: {raw_tok}")
            raw_bytes = real_p.read_bytes()
            import agx_cli as _ga

            mime = _ga.sniff_image_mime(raw_bytes, fallback=_IMAGE_EXT_TO_MIME[ext_l]) or _IMAGE_EXT_TO_MIME[ext_l]
            blocks.append(f"[Attached Image: {real_p.name}]")
            seen_resolved.add(real_key)
            image_total_bytes += size
            attached.append({
                "kind": "image",
                "ref": raw_tok,
                "path": real_key,
                "bytes": size,
                "filename": real_p.name,
                "mime_type": mime,
                "data": raw_bytes,
            })
            continue
        if size > MAX_AT_FILE_BYTES:
            raise ValueError(i18n.tr(f"@file 文件过大 ({size} 字节，上限 {MAX_AT_FILE_BYTES} 字节): {raw_tok}"))
        if total_bytes + size > MAX_AT_TOTAL_BYTES:
            raise ValueError(i18n.tr(f"@file 累计附件体积超限（上限 {MAX_AT_TOTAL_BYTES} 字节）: {raw_tok}"))
        raw_bytes = real_p.read_bytes()
        if b"\x00" in raw_bytes[:4096]:
            raise ValueError(i18n.tr(f"@file 仅支持文本文件或常见图片，检测到二进制内容: {raw_tok}"))
        content = raw_bytes.decode("utf-8", errors="replace")
        lang = _EXT_TO_LANG.get(ext_l, "")
        fence = "````" if "```" in content else "```"
        blocks.append(f"[附带本地文件: {raw_tok}]\n{fence}{lang}\n{content.rstrip()}\n{fence}")
        seen_resolved.add(real_key)
        total_bytes += size
        attached.append({"kind": "text", "ref": raw_tok, "path": real_key, "bytes": size})

    if not blocks:
        return prompt_text, []
    expanded = prompt_text.rstrip() + "\n\n" + "\n\n".join(blocks)
    return expanded, attached


def export_conversation_markdown(
    conv_id: str,
    turns: list[dict[str, Any]],
    *,
    out_path: str | None = None,
    title: str = "",
) -> str:
    """将对话轮次列表导出为结构化本地 Markdown 文件并返回绝对路径。"""
    import datetime as _dt
    from pathlib import Path

    safe_cid = re.sub(r"[^A-Za-z0-9_-]+", "_", conv_id or "session")
    target = Path(out_path).expanduser() if out_path else (Path.cwd() / f"agx-export-{safe_cid}.md")
    if target.exists() and target.is_dir() and not target.is_symlink():
        target = target / f"agx-export-{safe_cid}.md"
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError(i18n.tr(f"拒绝写入非常规文件或符号链接: {target}"))
    target.parent.mkdir(parents=True, exist_ok=True)

    now_str = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines: list[str] = [
        f"# Gemini 会话归档{f'：{title}' if title else ''}",
        "",
        f"- 会话 ID: `{conv_id or '(本地新会话)'}`",
        f"- 导出时间: {now_str}",
        f"- 轮次数: {len(turns)}",
        "",
    ]
    for idx, t in enumerate(turns, 1):
        lines.append(f"## 第 {idx} 轮")
        lines.append("")
        u_txt = str(t.get("user_text") or t.get("prompt") or "").strip()
        if u_txt:
            lines.append("**用户**")
            lines.append("")
            lines.append(u_txt)
            lines.append("")
        thoughts = list(t.get("thoughts") or [])
        if thoughts:
            lines.append("<details><summary>思考过程摘要</summary>")
            lines.append("")
            for th in thoughts:
                lines.append(f"- {th}")
            lines.append("")
            lines.append("</details>")
            lines.append("")
        a_txt = str(t.get("display_text") or t.get("assistant_text") or t.get("text") or "").strip()
        if a_txt:
            lines.append("**Gemini**")
            lines.append("")
            lines.append(a_txt)
            lines.append("")

    payload_bytes = ("\n".join(lines).rstrip() + "\n").encode("utf-8")
    tmp_path = target.with_name(f".{target.name}.tmp.{os.getpid()}.{uuid.uuid4().hex[:6]}")
    fd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, payload_bytes)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, target)
    os.chmod(target, 0o600)
    return str(target.resolve())
