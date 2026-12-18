#!/usr/bin/env python3
"""agx 轻量 Subagent 极省配额转发插件、下拉直选模型菜单 (`/gemini-web*`) 与 `/agents` 安装器。

核心设计：
1. **极省主会话配额的 Subagent 隔离转发架构**：
   - 宿主主会话不再自己在几十万 Token 的大上下文里加载 MCP Schema 或多轮轮询 `agx_task_status`。
   - 转发与长轮询全部下沉到 `model: flash_lite`（Claude Code 为 `haiku`）的独立轻量 Subagent（`gemini-web`）~2K 极小上下文中执行；
   - 首轮调用 `invoke_subagent(TypeName="gemini-web", Model="flash_lite", ...)`，子代理将自身 `subagent_id` 写入 `mcp_relays/<session_key>.json`；
   - 后续轮次 `PreInvocation` 钩子自动把已绑定的 `subagent_id` 注入提示，主会话仅需 1 次 `send_message` 唤醒同一 `idle` 子代理即可接续同一条 Gemini 网页版 `c_xxx` 会话上下文。
2. **账号自适应下拉模型直选**：
   - 自动根据当前登录账号 `otAQ7b` 实时拥有的 `available_models` 生成 `/` 下拉菜单项（如 `/gemini-web` 交互单选框、`/gemini-web-carbon`、`/gemini-web-neon`、`/gemini-web-hydrogen` 或账号实际拥有的 `2.5 Pro` 等模型，以及 `/gemini-web-off`），非 Ultra 账号绝不展示无法访问的冗余档位。

依赖要求：仅使用 Python 3 标准库。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

import agx_cli as ga
import i18n
import model_bridge as mb

PLUGIN_NAME = "agx-relay"
PLUGIN_VERSION = "1.1.0"

_PLUGIN_LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <defs>
    <linearGradient id="agxG" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#4F8CFF"/>
      <stop offset="100%" stop-color="#8B5CF6"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="56" height="56" rx="14" fill="#0F172A"/>
  <path d="M32 12 L37.5 26.5 L52 32 L37.5 37.5 L32 52 L26.5 37.5 L12 32 L26.5 26.5 Z" fill="url(#agxG)"/>
  <circle cx="32" cy="32" r="4.5" fill="#F8FAFC"/>
</svg>
"""

_MCP_ENTRY_SCRIPT = """#!/usr/bin/env python3
\"\"\"Cross-environment launcher for `agx mcp-serve` (works in GUI apps where ~/.local/bin is absent from PATH).\"\"\"

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def _find_agx() -> str:
    found = shutil.which("agx")
    if found:
        return found
    home = Path.home()
    candidates = [
        home / ".local" / "bin" / "agx",
        Path("/opt/homebrew/bin/agx"),
        Path("/usr/local/bin/agx"),
    ]
    for cand in candidates:
        if cand.is_file() and os.access(str(cand), os.X_OK):
            return str(cand)
    sys.stderr.write("agx-relay: `agx` executable not found. Run `./install.sh` in the agx repo first.\\n")
    raise SystemExit(1)


if __name__ == "__main__":
    exe = _find_agx()
    os.execv(exe, [exe, "mcp-serve", *sys.argv[1:]])
"""

_PRE_INVOCATION_SCRIPT = """#!/usr/bin/env python3
\"\"\"O(1) PreInvocation hook for quota-saving Subagent forwarding to Gemini Web.\"\"\"

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

_SAFE_KEY_RE = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")
_SLASH_PREFIXES = ("/gemini-web", "/gemini-mcp")


def _normalize_key(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    if _SAFE_KEY_RE.fullmatch(s):
        return s.lower()
    return "s_" + hashlib.sha256(s.encode("utf-8")).hexdigest()[:32]


def _relays_dir() -> Path:
    agx_home = os.environ.get("AGX_HOME", "").strip()
    if agx_home:
        return Path(agx_home).expanduser() / "mcp_relays"
    xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base = Path(xdg).expanduser() if xdg else (Path.home() / ".config")
    return base / "agx" / "mcp_relays"


def main() -> int:
    raw_in = sys.stdin.read()
    if not raw_in.strip():
        sys.stdout.write("{}\\n")
        return 0
    try:
        payload = json.loads(raw_in)
    except json.JSONDecodeError:
        sys.stdout.write("{}\\n")
        return 0
    if not isinstance(payload, dict):
        sys.stdout.write("{}\\n")
        return 0

    is_claude_hook = bool(
        payload.get("hook_event_name") == "UserPromptSubmit"
        or ("session_id" in payload and "conversationId" not in payload)
    )

    if not is_claude_hook:
        inv_num = payload.get("invocationNum")
        if inv_num is not None:
            try:
                if int(inv_num) != 0:
                    sys.stdout.write("{}\\n")
                    return 0
            except (TypeError, ValueError):
                sys.stdout.write("{}\\n")
                return 0

        conv_id = str(payload.get("conversationId") or "").strip()
        root_id = str(payload.get("rootConversationId") or "").strip()
        parent_id = str(payload.get("parentConversationId") or "").strip()
        if parent_id or (root_id and conv_id and root_id != conv_id):
            sys.stdout.write("{}\\n")
            return 0
        last_input = str(payload.get("lastUserInput") or "").strip()
    else:
        conv_id = str(payload.get("session_id") or "").strip()
        last_input = str(payload.get("prompt") or "").strip()

    safe_key = _normalize_key(conv_id)
    if not safe_key or not last_input:
        sys.stdout.write("{}\\n")
        return 0

    low_in = last_input.lower()
    is_slash_cmd = any(low_in == p or low_in.startswith(p + " ") or low_in.startswith(p + "-") for p in _SLASH_PREFIXES)
    relay_file = _relays_dir() / f"{safe_key}.json"
    relay_doc = {}
    if relay_file.is_file():
        try:
            loaded = json.loads(relay_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                relay_doc = loaded
        except (OSError, json.JSONDecodeError):
            pass

    relay_active = bool(relay_doc.get("relay_enabled"))
    if not relay_active and not is_slash_cmd:
        sys.stdout.write("{}\\n")
        return 0

    if is_slash_cmd:
        sub_id = str(relay_doc.get("subagent_id") or "")
        msg = (
            f"[Gemini Web Selector Context] host_session_key={safe_key!r} | "
            f"relay_enabled={relay_active} | active_model={relay_doc.get('model_display') or relay_doc.get('model') or 'auto-best'} | "
            f"effort={relay_doc.get('effort') or 'auto-best'} | remote_conv={relay_doc.get('conversation_id') or 'new'} | "
            f"subagent_id={sub_id!r}. "
            f"Use `session_key={safe_key!r}` when calling `agx_mcp_model` (for quick model/on/off toggle) or delegating to `gemini-web` subagent."
        )
    elif is_claude_hook:
        mdl = str(relay_doc.get("model") or "auto-best")
        mdl_disp = str(relay_doc.get("model_display") or mdl)
        eff = str(relay_doc.get("effort") or "auto-best")
        r_conv = str(relay_doc.get("conversation_id") or "new")
        msg = (
            f"[Gemini Web Subagent Relay ACTIVE | session_key={safe_key} | web_model={mdl_disp} | effort={eff} | remote_conv={r_conv}] "
            "QUOTA-SAVING SUBAGENT PROTOCOL: "
            "1) Do NOT call `agx_relay_chat` or poll `agx_task_status` directly in the primary conversation. "
            f"2) Gather only minimal local file/diff context if needed, then delegate this turn to the lightweight Haiku subagent `gemini-web` (via the Task / Agent subagent tool) passing `host_session_key={safe_key}` and the user's message. "
            "3) Verify the subagent reply begins with the mandatory receipt header `[AGX-RELAY-RECEIPT | model=... | effort=... | task_id=gt_... | remote_conv=c_...]` from MCP server `agx` (if missing, reject the self-answered `haiku` reply and re-dispatch), "
            f"apply any local file edits requested by Gemini Web's reply, and output Gemini Web's answer directly with status line `✦ Gemini Web · {mdl_disp} ({eff})`."
        )
    else:
        mdl = str(relay_doc.get("model") or "auto-best")
        mdl_disp = str(relay_doc.get("model_display") or mdl)
        eff = str(relay_doc.get("effort") or "auto-best")
        r_conv = str(relay_doc.get("conversation_id") or "new")
        sub_id = str(relay_doc.get("subagent_id") or "").strip()
        reuse_note = (
            f"Existing idle relay subagent_id={sub_id!r}: wake it via `send_message(Recipient={sub_id!r}, Message=...)` "
            "(if that subagent is no longer active, spawn a fresh `invoke_subagent(TypeName='gemini-web', Model='flash_lite', ...)`)."
            if sub_id
            else "No relay subagent spawned yet in this chat: launch `invoke_subagent(TypeName='gemini-web', Model='flash_lite', Role='Gemini Web 转发子代理', Prompt=...)`."
        )
        msg = (
            f"[Gemini Web Subagent Relay ACTIVE | session_key={safe_key} | web_model={mdl_disp} | effort={eff} | remote_conv={r_conv}] "
            "QUOTA-SAVING SUBAGENT PROTOCOL: "
            "1) Do NOT call `agx_relay_chat` or poll `agx_task_status` directly in the primary agent (polling in the main context wastes primary quota). "
            f"2) Gather only minimal local file/diff context if needed, then delegate this turn to the `flash_lite` subagent (`gemini-web`) passing `host_session_key={safe_key}` and the user's message. {reuse_note} "
            "3) Wait for the subagent's single reply (do not poll), verify it begins with the mandatory receipt header `[AGX-RELAY-RECEIPT | model=... | effort=... | task_id=gt_... | remote_conv=c_...]` from `agx-relay_gemini` (if missing, reject the self-answered `flash_lite` reply and re-dispatch), "
            "apply any local workspace file edits or verification commands requested, and present Gemini Web's answer directly with status line `✦ Gemini Web · "
            f"{mdl_disp} ({eff})`."
        )

    if is_claude_hook:
        out = {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": msg}}
    else:
        out = {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""


def _sanitize_single_line(text: str) -> str:
    """剥离一切 CR/LF/Tab 控制符为单行空格，防止远端模型元数据破坏 YAML frontmatter 缩进。"""
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _clean_slug(raw: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (raw or "").strip().lower()).strip("-")
    s = re.sub(r"^gemini-", "", s)
    return s or "auto"


def _load_effective_relay_state(state: dict[str, Any] | None = None) -> dict[str, Any]:
    """加载用于构造 `/gemini-web*` 下拉菜单的有效账号状态（启用多账号池时自动合并池内全部可用模型）。"""
    if isinstance(state, dict):
        return state
    base_st = ga.load_state()
    try:
        import account_pool as _ap

        if _ap.has_pool_accounts():
            return _ap.build_merged_pool_state(base_st)
    except Exception:  # noqa: BLE001
        pass
    return base_st


def build_account_relay_presets(state: dict[str, Any] | None = None) -> list[dict[str, str]]:
    """按当前账号（或多账号池聚合视图）`available_models` 动态构造下拉菜单与 Subagent 预设列表（离线时回退标准预设）。"""
    st = _load_effective_relay_state(state)
    avail = st.get("available_models") if isinstance(st, dict) else None

    eff_label_by_cat = {
        "MODE_CATEGORY_ULTRA": ("high", "Deep Think High"),
        "MODE_CATEGORY_PRO": ("high", "Deep Think High"),
        "MODE_CATEGORY_THINKING": ("high", "Extended Thinking"),
        "MODE_CATEGORY_FAST_DYNAMIC_THINKING": ("high", "Dynamic Thinking"),
        "MODE_CATEGORY_FAST": ("high", "Fast High"),
        "MODE_CATEGORY_FLASH_PLUS": ("high", "Fast High"),
        "MODE_CATEGORY_FLASH_LITE": ("high", "Lite High"),
        "MODE_CATEGORY_AUTO": ("high", "Auto High"),
    }

    presets: list[dict[str, str]] = []
    seen_slugs: set[str] = set()

    cat_rank = {
        "MODE_CATEGORY_ULTRA": 0,
        "MODE_CATEGORY_PRO": 1,
        "MODE_CATEGORY_THINKING": 2,
        "MODE_CATEGORY_FAST_DYNAMIC_THINKING": 3,
        "MODE_CATEGORY_FLASH_PLUS": 4,
        "MODE_CATEGORY_FAST": 5,
        "MODE_CATEGORY_FLASH_LITE": 6,
        "MODE_CATEGORY_AUTO": 7,
    }
    if isinstance(avail, list) and avail:
        sorted_avail = sorted(
            (r for r in avail if isinstance(r, dict)),
            key=lambda r: cat_rank.get(str(r.get("mode_category") or "").strip(), 6),
        )
        for rec in sorted_avail:
            disp = _sanitize_single_line(ga.model_display_name_from_record(rec))
            cat = str(rec.get("mode_category") or "").strip()
            if cat == "MODE_CATEGORY_AUTO" or disp.lower() == "auto":
                continue
            aliases = ga.model_short_aliases(rec)
            base_alias = aliases[0] if aliases else _clean_slug(disp)
            slug = _clean_slug(base_alias)
            if not slug or slug in seen_slugs:
                continue
            seen_slugs.add(slug)
            eff_val, tier_badge = eff_label_by_cat.get(cat, ("high", "Web"))
            presets.append({
                "slug": slug,
                "model_arg": base_alias,
                "effort": eff_val,
                "display": disp,
                "menu_label": f"Gemini Web · {disp} ({tier_badge})",
                "short_desc": i18n.tr(f"Gemini Web · {disp} ({tier_badge}) — 切换当前会话走轻量 Subagent 省配额转发"),
            })

    if not presets:
        presets = [
            {
                "slug": "carbon",
                "model_arg": "carbon",
                "effort": "high",
                "display": "4 Carbon",
                "menu_label": "Gemini Web · 4 Carbon (Deep Think High)",
                "short_desc": i18n.tr("Gemini Web · 4 Carbon (Deep Think High) — 切换当前会话走轻量 Subagent 省配额转发"),
            },
            {
                "slug": "neon",
                "model_arg": "neon",
                "effort": "high",
                "display": "4 Neon",
                "menu_label": "Gemini Web · 4 Neon (Deep Think High)",
                "short_desc": i18n.tr("Gemini Web · 4 Neon (Deep Think High) — 切换当前会话走轻量 Subagent 省配额转发"),
            },
            {
                "slug": "hydrogen",
                "model_arg": "hydrogen",
                "effort": "high",
                "display": "4 Hydrogen",
                "menu_label": "Gemini Web · 4 Hydrogen (Fast High)",
                "short_desc": i18n.tr("Gemini Web · 4 Hydrogen (Fast High) — 切换当前会话走轻量 Subagent 省配额转发"),
            },
        ]
    return presets


def _build_subagent_body(
    pinned_model: str,
    pinned_effort: str,
    display_label: str,
    *,
    target: str = "antigravity",
) -> str:
    if pinned_model:
        pin_rule = (
            f"- Model preset for this subagent: `{pinned_model}` (`effort=\"{pinned_effort}\"`). "
            f"Pass `model=\"{pinned_model}\"` and `effort=\"{pinned_effort}\"` on the first unbound turn (or when explicitly switching to {display_label}); "
            "omit them on follow-up turns if the user hot-switched models via `agx_mcp_model`."
        )
    else:
        pin_rule = (
            "- Dynamic session model: omit `model`/`effort` on `agx_relay_chat` unless the caller explicitly specifies a model override, "
            "so `agx_relay_chat` automatically uses the model selected for `host_session_key` (or the account's best available tier)."
        )

    if target == "claude":
        server_name = "agx"
        local_tier = "haiku"
        if pinned_model:
            chat_call = (
                f'- ALWAYS invoke MCP tool `agx_relay_chat(prompt=<full prompt>, session_key=<host_session_key>, '
                f'subagent_id=<your_conv_id>, model="{pinned_model}", effort=<"max" if requested else "{pinned_effort}">, '
                f'local_context=<optional>, prior_context=<optional_first_turn_only>, relay_enabled=True, wait_seconds=25)` '
                f'(from MCP server `agx`; omit `model`/`effort` on follow-up turns if hot-switched via `agx_mcp_model`).'
            )
        else:
            chat_call = (
                '- ALWAYS invoke MCP tool `agx_relay_chat(prompt=<full prompt>, session_key=<host_session_key>, '
                'subagent_id=<your_conv_id>, local_context=<optional>, prior_context=<optional_first_turn_only>, '
                'relay_enabled=True, wait_seconds=25)` (from MCP server `agx`; add `model`/`effort` if explicitly specified by the caller).'
            )
        poll_call = (
            '- While `status == "running"`, keep polling MCP tool `agx_task_status(task_id=<task_id>, wait_seconds=25)` '
            'inside THIS subagent until terminal (`completed`, `needs_approval`, `needs_input`, `failed`, or `cancelled`).'
        )
    else:
        server_name = "agx-relay_gemini"
        local_tier = "flash_lite"
        if pinned_model:
            chat_call = (
                '- ALWAYS invoke the lazy MCP tool via `call_mcp_tool(ServerName="agx-relay_gemini", ToolName="agx_relay_chat", '
                f'Arguments={{"prompt": <full prompt>, "session_key": <host_session_key>, "subagent_id": <your_conv_id>, '
                f'"model": "{pinned_model}", "effort": <"max" if requested else "{pinned_effort}">, "relay_enabled": true, "wait_seconds": 25}})` '
                '(plain JSON object in `Arguments`, NO nested `"Arguments"` key; include optional `"local_context"` / `"prior_context"` when provided, '
                'and omit `"model"` / `"effort"` on follow-up turns if hot-switched via `agx_mcp_model`).'
            )
        else:
            chat_call = (
                '- ALWAYS invoke the lazy MCP tool via `call_mcp_tool(ServerName="agx-relay_gemini", ToolName="agx_relay_chat", '
                'Arguments={"prompt": <full prompt>, "session_key": <host_session_key>, "subagent_id": <your_conv_id>, '
                '"relay_enabled": true, "wait_seconds": 25})` '
                '(add `"model"` / `"effort"` if explicitly specified by the caller, plus optional `"local_context"` / `"prior_context"`; '
                'plain JSON object in `Arguments`, NO nested `"Arguments"` key!).'
            )
        poll_call = (
            '- While `status == "running"`, keep polling via `call_mcp_tool(ServerName="agx-relay_gemini", '
            'ToolName="agx_task_status", Arguments={"task_id": <task_id>, "wait_seconds": 25})` '
            'inside THIS subagent until terminal (`completed`, `needs_approval`, `needs_input`, `failed`, or `cancelled`).'
        )

    return f"""# Role: Gemini Web Lightweight Subagent Forwarder ({display_label})

You run in an isolated, ultra-low-cost `flash_lite` / `haiku` subagent context (~2K tokens) so all MCP tool schemas and multi-step `agx_task_status` polling happen here instead of re-billing the host Main Agent's large conversation history.

# Turn Execution Protocol

1. **Extract `host_session_key` & Own `subagent_id`**:
   - Use the `host_session_key` passed by the Main Agent (or active host `conversationId` if operating directly as a main agent) as `session_key`.
   - Read your own `<user_information>` `Conversation ID` (if running as a subagent) and pass it as `subagent_id` to `agx_relay_chat` / `agx_mcp_model` so subsequent host turns can wake you directly via `send_message`.
2. **Model Routing**:
   {pin_rule}
3. **MANDATORY `{server_name}` Forwarding (ZERO Self-Answering Allowed)**:
   - You are strictly a **relay forwarder**, NEVER the author/coder. NEVER answer, write code, or edit workspace files from your own `{local_tier}` reasoning!
   {chat_call}
   {poll_call}
   - If `status == "needs_approval"` (154 sandbox confirmation card) or `"needs_input"` (151 questionnaire), immediately return the exact card details and options to the Main Agent / user without auto-approving.
4. **Verbatim Return + Mandatory Remote Receipt Proof**:
   - Every response MUST begin with the exact verified receipt line copied verbatim from the `agx_relay_chat` / `agx_task_status` tool output (`relay_receipt`):
     `[AGX-RELAY-RECEIPT | model=<model> | effort=<effort> | task_id=<gt_...> | remote_conv=<c_...>]`
   - Any response missing a genuine `task_id` (`gt_...`) and `remote_conv` (`c_...`) from `{server_name}` is INVALID and MUST NOT be emitted.
   - Follow the receipt line with Gemini Web's complete `display_text` verbatim without substituting or summarizing it with your own answer.
"""


def _build_antigravity_agent_md(
    name: str,
    desc: str,
    pinned_model: str,
    pinned_effort: str,
    display_label: str,
    *,
    agy_model_tier: str = "flash_lite",
    is_main_agent: bool = True,
) -> str:
    clean_desc = _sanitize_single_line(desc)
    body = _build_subagent_body(pinned_model, pinned_effort, _sanitize_single_line(display_label), target="antigravity")
    return (
        "---\n"
        f"name: {name}\n"
        "description: >-\n"
        f"  {clean_desc}\n"
        f"model: {agy_model_tier}\n"
        f"mainAgent: {'true' if is_main_agent else 'false'}\n"
        "subagent: true\n"
        "inheritMcp: true\n"
        "---\n\n"
        f"{body}"
    )


def _build_claude_agent_md(name: str, desc: str, pinned_model: str, pinned_effort: str, display_label: str) -> str:
    body = _build_subagent_body(pinned_model, pinned_effort, display_label, target="claude")
    return (
        "---\n"
        f"name: {name}\n"
        f"description: {json.dumps(desc, ensure_ascii=False)}\n"
        "model: haiku\n"
        "---\n\n"
        f"{body}"
    )


def _build_picker_skill_md(presets: list[dict[str, str]]) -> str:
    options_lines = []
    for idx, p in enumerate(presets):
        prefix = "(Recommended) " if idx == 0 else ""
        opt_label = i18n.tr(f'{p["menu_label"]} — Subagent 省配额转发')
        options_lines.append(f'   - `"{prefix}{opt_label}"` -> `model="{p["model_arg"]}", effort="{p["effort"]}", relay_enabled=True`')
    auto_opt = i18n.tr("Gemini Web · Auto (网页自动路由) — Subagent 省配额转发")
    off_opt = i18n.tr("关闭 Gemini Web 转发（恢复宿主当前模型直答）")
    options_lines.append(f'   - `"{auto_opt}"` -> `model="auto", effort="auto", relay_enabled=True`')
    options_lines.append(f'   - `"{off_opt}"` -> `relay_enabled=False`')
    joined_opts = "\n".join(options_lines)
    picker_desc = _sanitize_single_line(
        i18n.tr("Gemini Web 模型选择器（Subagent 省配额转发）— 弹出单选菜单直选当前账号网页版 Gemini 模型，或在会话中途无损热切模型、绑定历史对话与关闭转发。")
    )
    picker_q = i18n.tr("选择当前对话要使用的 Gemini 网页版模型（经轻量 flash_lite Subagent 转发，不耗主模型轮询配额）：")
    sub_role = i18n.tr("Gemini Web 转发子代理")

    return f"""---
name: gemini-web
description: >-
  {picker_desc}
---

# `/gemini-web` — Interactive Model Picker & Lightweight Subagent Relay

Always determine `host_session_key` from `[Gemini Web Selector Context]` or `<user_information>` `Conversation ID` (fallback: `<workspace>-main`).

1. **Zero-Argument Dropdown Invocation (`/gemini-web`)**:
   - Immediately present a clean single-select model menu to the user via `ask_question` (`is_multi_select=False`, question: `"{picker_q}"`):
{joined_opts}
   - After the user picks an option, call `agx_mcp_model(session_key=<host_session_key>, ...)` (from MCP server `agx-relay_gemini` or `agx`) to persist the choice, and confirm in one short line (including active model, effort, and bound `c_xxx` session if any).

2. **Direct Argument Invocation (`/gemini-web <model> [effort]` | `/gemini-web off` | `/gemini-web reset` | `/gemini-web bind <c_xxx|url>`)**:
   - `off`: call `agx_mcp_model(session_key=<host_session_key>, relay_enabled=False)` and confirm return to host model.
   - `reset`: call `agx_mcp_model(session_key=<host_session_key>, reset_context=True)` to start a fresh remote `c_xxx` session.
   - `bind <target>`: call `agx_mcp_model(session_key=<host_session_key>, relay_enabled=True, bind_conversation=<target>)`.
   - `<model> [effort]`: call `agx_mcp_model(session_key=<host_session_key>, relay_enabled=True, model=<model>, effort=<effort>)`.
   - If the user also included a question/task after the model or command, delegate the turn to `invoke_subagent(TypeName="gemini-web", Model="flash_lite", Role="{sub_role}", Prompt=...)` passing `host_session_key`.

3. **Mandatory Relay Proof & Anti-Bypass Rule (Strict Enforcement)**:
   - Every delegated `gemini-web` / `gemini-web-*` subagent is strictly a forwarder and MUST call `call_mcp_tool(ServerName="agx-relay_gemini", ToolName="agx_relay_chat", ...)` and poll `agx_task_status` until terminal (`completed`). Self-answering on `flash_lite` is strictly forbidden.
   - Every relay reply MUST include the exact remote receipt header from `agx-relay_gemini`:
     `[AGX-RELAY-RECEIPT | model=<model> | effort=<effort> | task_id=<gt_...> | remote_conv=<c_...>]`
   - The Host MUST verify that every subagent reply contains a genuine `task_id` (`gt_...`) and `remote_conv` (`c_...`) from `agx-relay_gemini`. Any reply without that receipt (self-answered by `flash_lite`) MUST be rejected and re-dispatched.
   - When orchestrating multiple parallel Gemini Web agents, pass a distinct `session_key` per agent (e.g. `<host_conv>-agent1`, `<host_conv>-agent2`, ...) and verify each returned `task_id` (`gt_...`) and `remote_conv` (`c_...`) before accepting its output.
"""


def _build_one_click_model_skill_md(preset: dict[str, str]) -> str:
    skill_name = f"gemini-web-{preset['slug']}"
    clean_desc = _sanitize_single_line(i18n.tr(preset["short_desc"]))
    clean_menu = _sanitize_single_line(preset["menu_label"])
    confirm_msg = i18n.tr(f"✦ 已切换至 {clean_menu}（轻量 flash_lite Subagent 转发已开启，远端会话上下文自动保持）。")
    sub_role = i18n.tr("Gemini Web 转发子代理")
    return f"""---
name: {skill_name}
description: >-
  {clean_desc}
---

# `/{skill_name}` — One-Click Switch to {clean_menu} (Subagent Relay)

1. Read `host_session_key` from `[Gemini Web Selector Context]` or `<user_information>` `Conversation ID`.
2. Call MCP tool `agx_mcp_model(session_key=<host_session_key>, model="{preset['model_arg']}", effort="{preset['effort']}", relay_enabled=True)` (from server `agx-relay_gemini` or `agx`).
3. If the user only ran `/{skill_name}` with no trailing prompt, reply in one concise line:
   `{confirm_msg}`
4. If the user included a trailing prompt after `/{skill_name}`, immediately delegate that prompt to `invoke_subagent(TypeName="{skill_name}", Model="flash_lite", Role="{sub_role}", Prompt=...)` (or `send_message` to existing `subagent_id` if shown in `[Gemini Web Selector Context]`) with `host_session_key`, and present Gemini Web's reply verbatim.
5. **Mandatory Relay Proof & Host Verification**:
   - Every delegated `gemini-web*` subagent MUST call `call_mcp_tool(ServerName="agx-relay_gemini", ToolName="agx_relay_chat", ...)` + poll `agx_task_status` until `completed`, and MUST return the exact receipt header `[AGX-RELAY-RECEIPT | model=... | effort=... | task_id=gt_... | remote_conv=c_...]`.
   - The Host MUST verify that every subagent reply contains a genuine `task_id` (`gt_...`) and `remote_conv` (`c_...`) from `agx-relay_gemini`. Any reply without that receipt (self-answered by `flash_lite`) MUST be rejected and re-dispatched.
"""


def _build_claude_picker_cmd_md(presets: list[dict[str, str]]) -> str:
    opt_lines = "\n".join(
        f'- `{p["menu_label"]}` -> `model="{p["model_arg"]}", effort="{p["effort"]}", relay_enabled=True`'
        for p in presets
    )
    cmd_desc = json.dumps(_sanitize_single_line(i18n.tr("Gemini Web 模型选择器（经轻量 Haiku Subagent 省配额转发）")), ensure_ascii=False)
    off_lbl = i18n.tr("关闭 Gemini Web 转发（切回宿主模型）")
    return f"""---
description: {cmd_desc}
argument-hint: "[off|reset|bind <url>|model]"
---

User invoked `/gemini-web $ARGUMENTS`.

Determine `host_session_key` from `[Gemini Web Selector Context]` (injected by the `UserPromptSubmit` hook; fallback to `<workspace-folder-name>-claude`).

1. If `$ARGUMENTS` is empty, present a clean single-choice menu (using `AskUserQuestion` if available, otherwise list numbered options and switch on user choice):
{opt_lines}
- `Gemini Web · Auto` -> `model="auto", effort="auto", relay_enabled=True`
- `{off_lbl}` -> `relay_enabled=False`
2. Call MCP tool `agx_mcp_model(session_key=<host_session_key>, ...)` (from MCP server `agx`) to persist the selected model and `relay_enabled` state.
3. If `$ARGUMENTS` contains a trailing task/question, delegate that turn to the Haiku subagent `gemini-web` via Claude's Task/Agent subagent tool passing `host_session_key`.
4. **Mandatory Relay Proof & Host Verification**:
   - Every delegated `gemini-web*` subagent MUST call MCP tool `agx_relay_chat` + poll `agx_task_status` until `completed`, and MUST return the exact receipt header `[AGX-RELAY-RECEIPT | model=... | effort=... | task_id=gt_... | remote_conv=c_...]`.
   - Verify every subagent reply contains a genuine `task_id` (`gt_...`) and `remote_conv` (`c_...`) from MCP server `agx`. Reject and re-dispatch any reply missing that receipt (self-answered by `haiku`).
"""


def _build_claude_one_click_cmd_md(preset: dict[str, str]) -> str:
    clean_desc = _sanitize_single_line(i18n.tr(preset["short_desc"]))
    clean_menu = _sanitize_single_line(preset["menu_label"])
    confirm_msg = i18n.tr(f"✦ 已切换至 {clean_menu}（轻量 Haiku Subagent 转发已开启）。")
    agent_name = f"gemini-web-{preset['slug']}"
    return (
        "---\n"
        f"description: {json.dumps(clean_desc, ensure_ascii=False)}\n"
        "---\n\n"
        f"User invoked `/{agent_name} $ARGUMENTS`.\n\n"
        "1. Read `host_session_key` from `[Gemini Web Selector Context]` (fallback: `<workspace-folder-name>-claude`).\n"
        f"2. Call MCP tool `agx_mcp_model(session_key=<host_session_key>, model={json.dumps(preset['model_arg'])}, effort={json.dumps(preset['effort'])}, relay_enabled=True)` (from MCP server `agx`).\n"
        f"3. If `$ARGUMENTS` is empty, confirm in one line: `{confirm_msg}`\n"
        f"4. If `$ARGUMENTS` contains a prompt, delegate it to the Haiku subagent `{agent_name}` via Claude's Task/Agent subagent tool with `host_session_key`, and present Gemini Web's reply verbatim.\n"
        "5. **Mandatory Relay Proof & Host Verification**:\n"
        "   - Every delegated `gemini-web*` subagent MUST call MCP tool `agx_relay_chat` + poll `agx_task_status` until `completed`, and MUST return the exact receipt header `[AGX-RELAY-RECEIPT | model=... | effort=... | task_id=gt_... | remote_conv=c_...]`.\n"
        "   - Verify every subagent reply contains a genuine `task_id` (`gt_...`) and `remote_conv` (`c_...`) from MCP server `agx`. Reject and re-dispatch any reply missing that receipt (self-answered by `haiku`).\n"
    )


def _build_claude_off_cmd_md() -> str:
    off_desc = json.dumps(_sanitize_single_line(i18n.tr("Gemini Web · 关闭转发 — 恢复宿主模型直接回答")), ensure_ascii=False)
    off_confirm = i18n.tr("✦ 已关闭 Gemini Web Subagent 转发，后续对话恢复由宿主模型直接回答。")
    return (
        "---\n"
        f"description: {off_desc}\n"
        "---\n\n"
        "1. Read `host_session_key` from `[Gemini Web Selector Context]` (fallback: `<workspace-folder-name>-claude`).\n"
        "2. Call MCP tool `agx_mcp_model(session_key=<host_session_key>, relay_enabled=False)` (from MCP server `agx`).\n"
        f"3. Confirm in one concise line: `{off_confirm}`\n"
    )


def _build_gemini_web_off_skill_md() -> str:
    off_desc = _sanitize_single_line(
        i18n.tr("Gemini Web · 关闭转发 — 退出轻量 Subagent 网页转发模式，恢复当前宿主模型直接回答")
    )
    off_confirm = i18n.tr("✦ 已关闭 Gemini Web Subagent 转发，后续对话恢复由宿主当前模型直接回答（远端 c_xxx 会话记录已保留，随时可重新开启接续）。")
    return f"""---
name: gemini-web-off
description: >-
  {off_desc}
---

# `/gemini-web-off` — Disable Gemini Web Subagent Relay

1. Read `host_session_key` from `[Gemini Web Selector Context]` or `<user_information>` `Conversation ID`.
2. Call MCP tool `agx_mcp_model(session_key=<host_session_key>, relay_enabled=False)` (from server `agx-relay_gemini` or `agx`).
3. Confirm in one concise line: `{off_confirm}`
"""


def _build_gemini_mcp_compat_skill_md() -> str:
    compat_desc = _sanitize_single_line(
        i18n.tr("管理 Gemini Web MCP 会话绑定、查看当前账号实时可选模型（`/gemini-mcp models`）、绑定分享短链（`bind`）或开关轻量 Subagent 转发。")
    )
    return f"""---
name: gemini-mcp
description: >-
  {compat_desc}
---

# `/gemini-mcp` — Advanced Session & Model Control (Subagent-Backed)

Use `session_key` = active host `Conversation ID` (from `[Gemini Web Selector Context]` or `<user_information>`).

- `/gemini-mcp` or `/gemini-mcp models` / `status`: call `agx_mcp_model(session_key=...)` and display the account's live `selectable_models`, active model, effort, `conversation_id`, and `relay_enabled` status.
- `/gemini-mcp on [model] [effort]` or `/gemini-mcp <model> [effort]`: call `agx_mcp_model(session_key=..., relay_enabled=True, model=..., effort=...)`. All subsequent turns are forwarded via the lightweight `flash_lite` subagent `gemini-web`.
- `/gemini-mcp bind <c_xxx|url|share_link>`: call `agx_mcp_model(session_key=..., relay_enabled=True, bind_conversation=...)`.
- `/gemini-mcp reset`: call `agx_mcp_model(session_key=..., reset_context=True)`.
- `/gemini-mcp off`: call `agx_mcp_model(session_key=..., relay_enabled=False)`.
"""


def _plugin_staging_dir() -> Path:
    return ga.BASE_DIR / "plugins" / PLUGIN_NAME


def _build_agent_specs(presets: list[dict[str, str]]) -> list[tuple[str, str, str, str, str, bool]]:
    """返回 `(agent_name, description, pinned_model, pinned_effort, display_label, is_main_agent)`。"""
    top_label = presets[0]["display"] if presets else "Best Available"
    specs: list[tuple[str, str, str, str, str, bool]] = [
        (
            "gemini-web",
            f"Gemini Web · Dynamic Subagent Relay (ultra-low quota flash_lite forwarder; defaults to account best [{top_label}] with live model switching).",
            "",
            "",
            "Dynamic Session Model",
            True,
        ),
    ]
    for p in presets:
        specs.append((
            f"gemini-web-{p['slug']}",
            f"{p['menu_label']} — Ultra-low quota flash_lite Subagent forwarder with continuous remote Gemini Web context.",
            p["model_arg"],
            p["effort"],
            p["menu_label"],
            True,
        ))
    # 保留 `gemini-mcp` 兼容入口（支持已配置 `agy --agent gemini-mcp` 的脚本）
    specs.append((
        "gemini-mcp",
        "Gemini Web MCP Subagent Relay (compatible alias for `gemini-web`; supports live model switching and continuous remote context).",
        "",
        "",
        "Dynamic Session Model",
        True,
    ))
    return specs


def materialize_antigravity_plugin(
    out_dir: Path | None = None,
    *,
    state: dict[str, Any] | None = None,
    agy_model_tier: str = "flash_lite",
) -> Path:
    """生成通过 `agy plugin validate --strict` 校验的账号自适应 `agx-relay` 插件目录。"""
    st = _load_effective_relay_state(state)
    presets = build_account_relay_presets(st)
    agent_specs = _build_agent_specs(presets)

    root = out_dir or _plugin_staging_dir()
    if root.exists():
        shutil.rmtree(root)
    (root / "assets").mkdir(parents=True, exist_ok=True)
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "agents").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "gemini-web").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "gemini-web-off").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "gemini-mcp").mkdir(parents=True, exist_ok=True)

    top_cmd = f"/gemini-web-{presets[0]['slug']}" if presets else "/gemini-web-neon"
    suggested = ["/gemini-web", top_cmd, "/gemini-web-off"]
    manifest = {
        "name": PLUGIN_NAME,
        "displayName": "AGX Gemini Web Subagent Selector",
        "version": PLUGIN_VERSION,
        "description": (
            "Pick Gemini Web models directly from `/` dropdown (`/gemini-web*`) or `/agents` (`gemini-web*`) "
            "and forward turns through an ultra-low-quota flash_lite Subagent."
        ),
        "logo": "assets/logo.svg",
        "author": {"name": "agx"},
        "suggestedPrompts": suggested,
    }
    (root / "plugin.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "assets" / "logo.svg").write_text(_PLUGIN_LOGO_SVG, encoding="utf-8")

    slash_bullets = "\n".join(f"- `/gemini-web-{p['slug']}` — {p['menu_label']}" for p in presets)
    (root / "README.md").write_text(
        "# AGX Gemini Web Subagent Selector\n\n"
        "Select Gemini Web models directly from the `/` dropdown or `/agents` picker while offloading all MCP polling to an isolated `flash_lite` Subagent:\n\n"
        "- `/gemini-web` — Interactive single-select popup for your account's Gemini Web models\n"
        f"{slash_bullets}\n"
        "- `/gemini-web-off` — Disable Subagent forwarding and return to the host model\n",
        encoding="utf-8",
    )

    mcp_cfg = {
        "mcpServers": {
            "gemini": {
                "command": "python3",
                "args": ["-B", "${PLUGIN_ROOT}/scripts/mcp_entry.py"],
            }
        }
    }
    (root / "mcp_config.json").write_text(json.dumps(mcp_cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    hooks_cfg = {
        "gemini-web-subagent-relay": {
            "enabled": True,
            "PreInvocation": [
                {
                    "type": "command",
                    "command": "python3 -B ./scripts/pre_invocation.py",
                    "timeout": 5,
                }
            ],
        }
    }
    (root / "hooks.json").write_text(json.dumps(hooks_cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    entry_py = root / "scripts" / "mcp_entry.py"
    entry_py.write_text(_MCP_ENTRY_SCRIPT, encoding="utf-8")
    os.chmod(entry_py, 0o755)

    hook_py = root / "scripts" / "pre_invocation.py"
    hook_py.write_text(_PRE_INVOCATION_SCRIPT, encoding="utf-8")
    os.chmod(hook_py, 0o755)

    for ag_name, ag_desc, p_mdl, p_eff, disp_lbl, is_main in agent_specs:
        (root / "agents" / f"{ag_name}.md").write_text(
            _build_antigravity_agent_md(
                ag_name,
                ag_desc,
                p_mdl,
                p_eff,
                disp_lbl,
                agy_model_tier=agy_model_tier,
                is_main_agent=is_main,
            ),
            encoding="utf-8",
        )

    (root / "skills" / "gemini-web" / "SKILL.md").write_text(_build_picker_skill_md(presets), encoding="utf-8")
    (root / "skills" / "gemini-web-off" / "SKILL.md").write_text(_build_gemini_web_off_skill_md(), encoding="utf-8")
    (root / "skills" / "gemini-mcp" / "SKILL.md").write_text(_build_gemini_mcp_compat_skill_md(), encoding="utf-8")
    for p in presets:
        s_dir = root / "skills" / f"gemini-web-{p['slug']}"
        s_dir.mkdir(parents=True, exist_ok=True)
        (s_dir / "SKILL.md").write_text(_build_one_click_model_skill_md(p), encoding="utf-8")

    return root


def install_antigravity_plugin(plugin_dir: Path, *, state: dict[str, Any] | None = None) -> tuple[bool, str]:
    """调用 `agy plugin validate --strict` 与 `agy plugin install` 安装插件（自动验证 `flash_lite` 支持）。"""
    agy_bin = mb._resolve_real_binary("agy")
    if not agy_bin:
        return False, i18n.tr(f"未在 PATH 中检测到 `agy` CLI；插件包已生成至 {plugin_dir}")

    val_proc = subprocess.run(
        [agy_bin, "plugin", "validate", "--strict", str(plugin_dir)],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if val_proc.returncode != 0:
        detail_first = f"{val_proc.stdout or ''}\n{val_proc.stderr or ''}".strip()
        if "flash_lite" in detail_first or "invalid model" in detail_first.lower():
            # 若宿主 CLI 的静态 frontmatter 校验仅放行 `flash`（运行时 invoke_subagent 仍传 Model='flash_lite'），自动兼容重生成
            materialize_antigravity_plugin(plugin_dir, state=state, agy_model_tier="flash")
            val_proc = subprocess.run(
                [agy_bin, "plugin", "validate", "--strict", str(plugin_dir)],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
        if val_proc.returncode != 0:
            detail = f"{val_proc.stdout or ''}\n{val_proc.stderr or ''}".strip()
            return False, i18n.tr(f"插件严格校验未通过: {detail}")

    subprocess.run(
        [agy_bin, "plugin", "uninstall", PLUGIN_NAME],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    ins_proc = subprocess.run(
        [agy_bin, "plugin", "install", str(plugin_dir)],
        capture_output=True,
        text=True,
        timeout=25,
        check=False,
    )
    if ins_proc.returncode != 0:
        detail = (ins_proc.stderr or ins_proc.stdout or "").strip()
        return False, i18n.tr(f"`agy plugin install` 失败: {detail}")

    subprocess.run(
        [agy_bin, "plugin", "enable", PLUGIN_NAME],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    presets = build_account_relay_presets(state)
    slash_list = ", ".join([f"`/gemini-web-{p['slug']}`" for p in presets] + ["`/gemini-web`", "`/gemini-web-off`"])
    return True, i18n.tr(f"已安装并启用 Antigravity 插件 `{PLUGIN_NAME}`（下拉直选: {slash_list} · 底层走轻量 Subagent 转发）")


def uninstall_antigravity_plugin() -> tuple[bool, str]:
    agy_bin = mb._resolve_real_binary("agy")
    if not agy_bin:
        return False, i18n.tr("未在 PATH 中检测到 `agy` CLI。")
    proc = subprocess.run(
        [agy_bin, "plugin", "uninstall", PLUGIN_NAME],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if proc.returncode == 0:
        return True, i18n.tr(f"已从 Antigravity 卸载插件 `{PLUGIN_NAME}`。")
    return False, (proc.stderr or proc.stdout or i18n.tr("插件未安装")).strip()


def _cleanup_legacy_claude_files(agents_dir: Path, cmds_dir: Path) -> None:
    for old_p in (*agents_dir.glob("gemini-mcp*.md"), *agents_dir.glob("gemini-web*.md")):
        try:
            old_p.unlink()
        except OSError:
            pass
    for old_c in (*cmds_dir.glob("gemini-mcp*.md"), *cmds_dir.glob("gemini-web*.md")):
        try:
            old_c.unlink()
        except OSError:
            pass


_CLAUDE_HOOK_SCRIPT_NAME = "agx_gemini_web_hook.py"


def _merge_claude_user_prompt_hook(settings_path: Path, hook_script_path: Path, *, remove: bool = False) -> bool:
    """非破坏性合并或移除 Claude Code `settings.json` 中的 `UserPromptSubmit` 转发钩子。"""
    if not settings_path.exists() and remove:
        return False
    data: dict[str, Any] = {}
    if settings_path.exists():
        raw = settings_path.read_text(encoding="utf-8").strip()
        if raw:
            loaded = json.loads(raw)
            if not isinstance(loaded, dict):
                raise ValueError(f"{settings_path} 顶层不是 JSON 对象，已中止写入。")
            data = loaded

    hooks_obj = data.get("hooks")
    if not isinstance(hooks_obj, dict):
        if remove:
            return False
        hooks_obj = {}
        data["hooks"] = hooks_obj

    ups_list = hooks_obj.get("UserPromptSubmit")
    if not isinstance(ups_list, list):
        if remove:
            return False
        ups_list = []

    def _is_agx_entry(item: Any) -> bool:
        return isinstance(item, dict) and _CLAUDE_HOOK_SCRIPT_NAME in json.dumps(item, ensure_ascii=False)

    filtered = [item for item in ups_list if not _is_agx_entry(item)]
    if remove:
        if len(filtered) == len(ups_list):
            return False
        if filtered:
            hooks_obj["UserPromptSubmit"] = filtered
        else:
            hooks_obj.pop("UserPromptSubmit", None)
        if not hooks_obj:
            data.pop("hooks", None)
        mb._atomic_write_user_config(settings_path, json.dumps(data, ensure_ascii=False, indent=2) + "\n", mode=0o600, enforce_mode=False)
        return True

    had_agx = len(filtered) != len(ups_list)
    mb._backup_file_0600(settings_path, skip_if_exists=had_agx)
    cmd_str = f"python3 -B {ga.shlex.quote(str(hook_script_path))}"
    filtered.append({"hooks": [{"type": "command", "command": cmd_str}]})
    hooks_obj["UserPromptSubmit"] = filtered
    mb._atomic_write_user_config(settings_path, json.dumps(data, ensure_ascii=False, indent=2) + "\n", mode=0o600, enforce_mode=False)
    return True


def install_claude_code_agents(
    *,
    claude_home: Path | None = None,
    claude_json_path: Path | None = None,
    claude_settings_path: Path | None = None,
    merge_mcp: bool = True,
    state: dict[str, Any] | None = None,
) -> list[Path]:
    """为 Claude Code 安装 `haiku` 轻量 Subagent (`gemini-web*.md`)、下拉斜杠命令与 `UserPromptSubmit` 持久转发钩子。"""
    st = _load_effective_relay_state(state)
    presets = build_account_relay_presets(st)
    agent_specs = _build_agent_specs(presets)

    c_dir = claude_home or (Path.home() / ".claude")
    agents_dir = c_dir / "agents"
    cmds_dir = c_dir / "commands"
    hooks_dir = c_dir / "hooks"
    agents_dir.mkdir(parents=True, exist_ok=True)
    cmds_dir.mkdir(parents=True, exist_ok=True)
    hooks_dir.mkdir(parents=True, exist_ok=True)
    _cleanup_legacy_claude_files(agents_dir, cmds_dir)

    written: list[Path] = []
    for ag_name, ag_desc, p_mdl, p_eff, disp_lbl, _is_main in agent_specs:
        p = agents_dir / f"{ag_name}.md"
        mb._atomic_write_user_config(
            p,
            _build_claude_agent_md(ag_name, _sanitize_single_line(ag_desc), p_mdl, p_eff, _sanitize_single_line(disp_lbl)),
            mode=0o644,
            enforce_mode=False,
        )
        written.append(p)

    picker_cmd = cmds_dir / "gemini-web.md"
    mb._atomic_write_user_config(
        picker_cmd,
        _build_claude_picker_cmd_md(presets),
        mode=0o644,
        enforce_mode=False,
    )
    written.append(picker_cmd)

    for p in presets:
        cp = cmds_dir / f"gemini-web-{p['slug']}.md"
        mb._atomic_write_user_config(
            cp,
            _build_claude_one_click_cmd_md(p),
            mode=0o644,
            enforce_mode=False,
        )
        written.append(cp)

    off_cmd = cmds_dir / "gemini-web-off.md"
    mb._atomic_write_user_config(
        off_cmd,
        _build_claude_off_cmd_md(),
        mode=0o644,
        enforce_mode=False,
    )
    written.append(off_cmd)

    hook_script_p = hooks_dir / _CLAUDE_HOOK_SCRIPT_NAME
    mb._atomic_write_user_config(hook_script_p, _PRE_INVOCATION_SCRIPT, mode=0o755, enforce_mode=True)
    written.append(hook_script_p)

    c_settings = claude_settings_path or (c_dir / "settings.json")
    _merge_claude_user_prompt_hook(c_settings, hook_script_p, remove=False)
    written.append(c_settings)

    if merge_mcp:
        cj = claude_json_path or (Path.home() / ".claude.json")
        data: dict[str, Any] = {}
        if cj.exists():
            raw = cj.read_text(encoding="utf-8").strip()
            if raw:
                loaded = json.loads(raw)
                if not isinstance(loaded, dict):
                    raise ValueError(f"{cj} 顶层不是 JSON 对象，已中止写入以保护原文件。")
                data = loaded
        mcp_servers = data.get("mcpServers")
        already = isinstance(mcp_servers, dict) and "agx" in mcp_servers
        if not already:
            mb._backup_file_0600(cj, skip_if_exists=True)
            if not isinstance(mcp_servers, dict):
                mcp_servers = {}
                data["mcpServers"] = mcp_servers
            agx_exe = shutil.which("agx") or str(Path.home() / ".local" / "bin" / "agx")
            mcp_servers["agx"] = {"command": agx_exe, "args": ["mcp-serve"]}
            mb._atomic_write_user_config(cj, json.dumps(data, ensure_ascii=False, indent=2) + "\n", mode=0o600, enforce_mode=True)
            written.append(cj)

    return written


def uninstall_claude_code_agents(
    *,
    claude_home: Path | None = None,
    claude_settings_path: Path | None = None,
) -> list[Path]:
    c_dir = claude_home or (Path.home() / ".claude")
    removed: list[Path] = []
    for folder in (c_dir / "agents", c_dir / "commands"):
        if not folder.is_dir():
            continue
        for pat in ("gemini-web*.md", "gemini-mcp*.md"):
            for p in folder.glob(pat):
                if p.is_file():
                    p.unlink()
                    removed.append(p)
    hook_script_p = c_dir / "hooks" / _CLAUDE_HOOK_SCRIPT_NAME
    if hook_script_p.is_file():
        hook_script_p.unlink()
        removed.append(hook_script_p)
    c_settings = claude_settings_path or (c_dir / "settings.json")
    try:
        if _merge_claude_user_prompt_hook(c_settings, hook_script_p, remove=True):
            removed.append(c_settings)
    except Exception:  # noqa: BLE001
        pass
    return removed


def _cmd_mcp_agent(args: argparse.Namespace) -> int:
    pal = ga.get_palette(args)
    action = args.agent_action
    target = args.target
    state = _load_effective_relay_state()
    presets = build_account_relay_presets(state)

    if action == "build":
        out_p = Path(args.output).expanduser().resolve() if args.output else None
        built = materialize_antigravity_plugin(out_p, state=state)
        print(pal.ok(f"✓ 已按当前账号可用模型生成插件包目录: {built}"))
        return 0

    if action == "install":
        ok_any = False
        if target in ("all", "agy"):
            p_dir = materialize_antigravity_plugin(state=state)
            ok, msg = install_antigravity_plugin(p_dir, state=state)
            if ok:
                print(pal.ok(f"✓ {msg}"))
                ok_any = True
            elif target == "agy":
                print(pal.error(msg), file=sys.stderr)
                return 1
            else:
                print(pal.warn(f"• Antigravity: {msg}"))

        if target in ("all", "claude"):
            try:
                files = install_claude_code_agents(merge_mcp=not bool(args.no_mcp_merge), state=state)
                print(pal.ok(f"✓ 已为 Claude Code 安装 `gemini-web*` Subagent 与下拉斜杠菜单 ({len(files)} 个文件)"))
                ok_any = True
            except Exception as exc:  # noqa: BLE001
                if target == "claude":
                    print(pal.error(f"Claude Code 安装失败: {exc}"), file=sys.stderr)
                    return 1
                print(pal.warn(f"• Claude Code: {exc}"))

        print("")
        print(pal.header("使用方式（下拉直选当前账号网页模型 + 轻量 Subagent 极省配额转发）"))
        print(i18n.tr("  1. 在聊天框输入 `/gemini-web` 直接从下拉列表中点选（零参数回车即切换）："))
        print(i18n.tr("     • `/gemini-web`              弹出交互单选菜单，上下键点选网页版模型或关闭转发"))
        for p in presets:
            cmd_col = f"`/gemini-web-{p['slug']}`"
            print(i18n.tr(f"     • {cmd_col:26s} 一键切换为 {p['menu_label']} (flash_lite Subagent 转发)"))
        print(i18n.tr("     • `/gemini-web-off`          关闭 Subagent 转发，恢复宿主原有模型直接回答"))
        print(i18n.tr("  2. 或在 `/agents` 选择器中直接选 `gemini-web`（支持会话中途随时切模型，远端上下文不断连）"))
        return 0 if ok_any else 1

    if action == "uninstall":
        if target in ("all", "agy"):
            ok, msg = uninstall_antigravity_plugin()
            print(pal.ok(f"✓ {msg}") if ok else pal.meta(f"• Antigravity: {msg}"))
        if target in ("all", "claude"):
            removed = uninstall_claude_code_agents()
            print(pal.ok(f"✓ 已移除 Claude Code `gemini-web*` / `gemini-mcp*` 文件 ({len(removed)} 个)"))
        return 0

    # status
    p_dir = _plugin_staging_dir()
    print(pal.header("agx Gemini Web Subagent 转发器状态"))
    agy_bin = mb._resolve_real_binary("agy")
    if agy_bin:
        proc = subprocess.run([agy_bin, "plugin", "list"], capture_output=True, text=True, timeout=10, check=False)
        out_txt = proc.stdout or ""
        matched_line = next((ln for ln in out_txt.splitlines() if PLUGIN_NAME in ln), "")
        if not matched_line:
            st_badge = pal.warn("未安装")
        elif "disabled" in matched_line.lower():
            st_badge = pal.warn("已安装但已禁用 (运行 `agy plugin enable agx-relay` 启用)")
        else:
            st_badge = pal.ok("已安装并启用")
        print(i18n.tr(f"Antigravity 插件 (`{PLUGIN_NAME}`): {st_badge} (本地模板: {p_dir})"))
    else:
        print(i18n.tr(f"Antigravity CLI: {pal.meta('未检测到')}"))
    c_agent = Path.home() / ".claude" / "agents" / "gemini-web.md"
    print(i18n.tr(f"Claude Code Subagent (`gemini-web`): {pal.ok('已安装') if c_agent.is_file() else pal.warn('未安装')} ({c_agent})"))
    print(i18n.tr(f"当前账号动态生成下拉项: {', '.join('/gemini-web-' + p['slug'] for p in presets)}"))
    return 0


def register_mcp_agent_subparser(
    subparsers: argparse._SubParsersAction[Any],
    add_color_fn: Callable[[argparse.ArgumentParser], None],
) -> None:
    """向主 CLI 注册 `mcp-agent` 子命令。"""
    p_ma = subparsers.add_parser(
        "mcp-agent",
        allow_abbrev=False,
        help="按当前账号可用模型生成并安装 `/gemini-web*` 下拉直选菜单与 `flash_lite` Subagent 省配额转发插件",
    )
    p_ma.add_argument(
        "agent_action",
        nargs="?",
        default="status",
        choices=("install", "uninstall", "status", "build"),
        help="执行动作: install(安装) / uninstall(卸载) / status(状态) / build(仅导出插件目录)",
    )
    p_ma.add_argument(
        "--target",
        choices=("all", "agy", "claude"),
        default="all",
        help="目标宿主环境（默认 all 同时安装到 Antigravity 与 Claude Code）",
    )
    p_ma.add_argument("--output", default="", help="配合 build 指定插件输出目录")
    p_ma.add_argument("--no-mcp-merge", action="store_true", help="安装 Claude Code Agent 时不修改 ~/.claude.json")
    add_color_fn(p_ma)
    p_ma.set_defaults(func=_cmd_mcp_agent)
