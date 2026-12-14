#!/usr/bin/env python3
"""Gemini Agent 全屏交互 TUI（基于 prompt_toolkit Application）。

核心特性：
- 顶部状态栏（真实模型名、effort、thinking、通道、会话与 Vertex AI 网关实时状态徽章）
- 可折叠 Vertex AI 兼容网关控制面板（Ctrl+G / /gw：Base URL、Vertex 端点、API Key 生成/轮换、实时请求日志）
- CJK 宽度精确换行的可滚动对话视口（支持滚轮/PgUp/PgDn、实时 Thinking 竖线流、Ctrl+O 全历史热切换展开/折叠/隐藏）
- 底部圆角多行输入框、浮动斜杠命令自动补全菜单与快捷键提示条
- 异步流式推理与即时取消（Esc/Ctrl+C 立即终止 curl 子进程并保留会话上下文）
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import shlex
import sys
import threading
import time
from typing import Any

from prompt_toolkit.application import Application
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.data_structures import Point
from prompt_toolkit.filters import Condition
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout.containers import (
    ConditionalContainer,
    Float,
    FloatContainer,
    HSplit,
    VSplit,
    Window,
)
from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl, UIContent, UIControl
from prompt_toolkit.layout.dimension import Dimension
from prompt_toolkit.layout.layout import Layout
from prompt_toolkit.layout.margins import ScrollbarMargin
from prompt_toolkit.layout.menus import CompletionsMenu
from prompt_toolkit.mouse_events import MouseEvent, MouseEventType
from prompt_toolkit.styles import Style
from prompt_toolkit.utils import get_cwidth

import agx_cli as ga
import i18n
import interactive_support as isup
import user_config as uc
import vertex_gateway as vg

StyleAndTextTuples = list[tuple[str, str]]

SPINNER_FRAMES = ("✻", "✳", "✶", "✢", "·", "✢", "✶", "✳")

TUI_SLASH_COMMANDS: tuple[tuple[str, str], ...] = (
    ("/help", "查看全屏 TUI 命令与快捷键说明"),
    ("/model", "查看或热切模型（如 /model carbon / neon / hydrogen）"),
    ("/m", "/model 的简写"),
    ("/effort", "查看或热切思考强度（auto/low/medium/high/max）"),
    ("/e", "/effort 的简写"),
    ("/think", "切换思考显示并立即重绘（expanded/compact/off）"),
    ("/thinking", "/think 的别名"),
    ("/md", "切换去 Markdown 清洗策略（auto/plain/raw）"),
    ("/markdown", "/md 的完整写法"),
    ("/mode", "切换上游通道（http/webchannel）"),
    ("/feature", "切换 Agent 子模式（auto/remy/janus/vesper/chat）"),
    ("/gw", "Vertex AI 网关控制（start/stop/status/key/rotate/snippet/copy）"),
    ("/gateway", "/gw 的完整写法"),
    ("/key", "查看、生成或轮换 Vertex AI 网关 API Key"),
    ("/copy", "复制最近一条回复，或 /copy <编号|code> 一键复制指定代码块"),
    ("/export", "将当前会话导出为本地 Markdown 文件（如 /export ./note.md）"),
    ("/more", "为当前接续会话拉取更早的历史轮次（如 /more 100）"),
    ("/top", "滚动到当前对话历史最顶部"),
    ("/bottom", "滚动回当前对话最新底部并恢复自动跟随"),
    ("/timeout", "查看或修改流式空闲超时秒数（默认 600，持续收到思考或正文期间自动续期）"),
    ("/mouse", "开关鼠标滚轮直接捕获（默认关闭以支持鼠标左键直接划选复制，触控板通过 1007 协议原生可滚）"),
    ("/new", "开启全新会话（保留模型、effort 与网关状态）"),
    ("/resume", "弹出 Gemini 网页历史会话选择面板（或传关键字/ID/分享链接）"),
    ("/continue", "/resume 的别名（直接选择或接续网页历史会话）"),
    ("/pick", "打开交互选择面板（或 /pick <编号> 快速选推荐选项）"),
    ("/save", "将当前模型、effort 与通道保存为全局默认"),
    ("/models", "列出当前账号实时可用模型与 Vertex 模型名"),
    ("/status", "查看账号、会话与网关综合状态"),
    ("/history", "查看本次 TUI 提问历史"),
    ("/list", "从服务端拉取近期 Agent 会话列表"),
    ("/sync", "后台刷新页面配置、XSRF 与实时模型"),
    ("/lang", "查看或切换界面语言（auto/en/zh-CN/zh-TW/ja/ko/es/fr/de）"),
    ("/clear", "清空视口并保留当前会话上下文"),
    ("/exit", "退出 TUI（自动关闭内置网关）"),
    ("/quit", "退出 TUI"),
    ("/q", "退出 TUI"),
)

TUI_STYLE = Style.from_dict({
    "topbar": "bg:#1f2430 #d8dee9",
    "topbar.brand": "bg:#1f2430 #ff875f bold",
    "topbar.model": "bg:#1f2430 #5fd7ff bold",
    "topbar.dim": "bg:#1f2430 #8b949e",
    "topbar.ok": "bg:#1f2430 #5fd787 bold",
    "topbar.warn": "bg:#1f2430 #ffd75f bold",
    "topbar.off": "bg:#1f2430 #8b949e",
    "gw.frame": "#585858",
    "gw.title": "#5fd787 bold",
    "gw.title.off": "#ffd75f bold",
    "gw.label": "#8b949e",
    "gw.url": "#5fd7ff",
    "gw.key": "#ff875f bold",
    "gw.ok": "#5fd787",
    "gw.err": "#ff5f5f",
    "gw.dim": "#808080",
    "border": "#585858",
    "accent": "#ff875f bold",
    "model": "#5fd7ff bold",
    "user.prompt": "#ff875f bold",
    "user.text": "bold",
    "thought.header": "#af87d7 italic",
    "thought.rail": "#7b6399",
    "thought.body": "#9e86bd italic",
    "status": "#ffd75f",
    "heading": "#5fafff bold",
    "heading.h1": "#5fd7ff bold",
    "heading.h2": "#5fafff bold",
    "heading.h3": "#ffd75f bold",
    "bold": "bold",
    "italic": "italic",
    "link": "#61afef underline",
    "code": "#5fd7d7",
    "code.inline": "#5fd7d7 bold",
    "code.frame": "#4b5563",
    "code.lang": "#5fd7ff bold",
    "code.bg": "#d8dee9",
    "code.lineno": "#636d83",
    "code.kw": "#c678dd bold",
    "code.fn": "#61afef",
    "code.type": "#e5c07b",
    "code.str": "#98c379",
    "code.num": "#d19a66",
    "code.cmt": "#7f848e italic",
    "code.builtin": "#56b6c2",
    "code.op": "#56b6c2",
    "code.attr": "#e06c75",
    "table.border": "#4b5563",
    "table.header": "#5fafff bold",
    "quote": "#9a9a9a",
    "meta": "#808080",
    "ok": "#5fd787",
    "warn": "#ffd75f",
    "error": "#ff5f5f bold",
    "text": "",
    "scroll.hint": "bg:#2b303b #ffd75f bold",
    "composer.border": "#585858",
    "composer.border.busy": "#ff875f",
    "composer.title": "#ff875f bold",
    "composer.title.busy": "#ffd75f bold",
    "composer.prompt": "#ff875f bold",
    "footer": "bg:#1c202a #9ca3af",
    "footer.key": "bg:#1c202a #e5e7eb bold",
    "footer.notice": "bg:#1c202a #ffd75f bold",
    "completion-menu": "bg:#232834 #e5e7eb",
    "completion-menu.completion.current": "bg:#3b4252 #5fd7ff bold",
    "completion-menu.meta.completion": "bg:#1f2430 #9ca3af",
    "completion-menu.meta.completion.current": "bg:#3b4252 #ffd75f",
    "scrollbar.background": "bg:#1e222a",
    "scrollbar.button": "bg:#4b5563",
    "scrollbar.arrow": "#8b949e",
    "picker.frame": "#5fd7ff",
    "picker.frame.warn": "#ffd75f",
    "picker.title": "#5fd7ff bold",
    "picker.title.warn": "#ffd75f bold",
    "picker.question": "#e5e7eb bold",
    "picker.opt": "#d8dee9",
    "picker.opt.selected": "bg:#3b4252 #5fd7ff bold",
    "picker.opt.danger": "bg:#4a252a #ff8787 bold",
    "picker.dim": "#8b949e",
    "picker.done": "#5fd787",
})


class InteractivePickerState:
    """TUI 交互选择面板状态机（兼容 151 多题问卷 / 154 操作确认卡 / Elicitations / 网页历史会话选择器）。"""

    def __init__(self) -> None:
        self.active: bool = False
        self.prompt: dict[str, Any] | None = None
        self.q_idx: int = 0
        self.opt_idx: int = 0
        self.scroll_offset: int = 0
        self.filter_text: str = ""
        self.multi_selected: dict[int, set[int]] = {}
        self.answers: dict[int, str] = {}
        self.editing_custom: bool = False
        self.locale: str = ""

    def open(self, prompt: dict[str, Any]) -> None:
        self.prompt = prompt
        self.active = True
        self.q_idx = 0
        self.opt_idx = 0
        self.scroll_offset = 0
        self.filter_text = str(prompt.get("initial_filter") or "")
        self.multi_selected = {}
        self.answers = {}
        self.editing_custom = False

    def close(self) -> None:
        self.active = False
        self.editing_custom = False
        self.filter_text = ""

    def kind(self) -> str:
        return str((self.prompt or {}).get("kind") or "")

    def set_filter(self, text: str) -> None:
        if self.kind() != "conversation_picker":
            return
        new_f = text.strip()
        if new_f != self.filter_text:
            self.filter_text = new_f
            self.opt_idx = 0
            self.scroll_offset = 0

    def append_conversations(self, new_convs: list[dict[str, Any]], next_page_token: str) -> None:
        if self.kind() != "conversation_picker" or not self.prompt:
            return
        existing: list[dict[str, Any]] = list(self.prompt.get("conversations") or [])
        seen = {str(c.get("id") or "") for c in existing}
        for c in new_convs:
            cid = str(c.get("id") or "")
            if cid and cid not in seen:
                existing.append(c)
                seen.add(cid)
        self.prompt["conversations"] = existing
        self.prompt["next_page_token"] = next_page_token or ""
        opts = self.current_options()
        if opts and self.opt_idx >= len(opts):
            self.opt_idx = max(0, len(opts) - 1)

    def current_question(self) -> dict[str, Any] | None:
        if self.kind() != "questionnaire" or not self.prompt:
            return None
        qs = self.prompt.get("questions") or []
        if 0 <= self.q_idx < len(qs):
            return qs[self.q_idx]
        return None

    def current_options(self) -> list[dict[str, Any]]:
        """返回当前展示的选项列表（questionnaire 末尾自动附加自定义输入项；conversation_picker 支持实时过滤与翻页）。"""
        if not self.prompt:
            return []
        k = self.kind()
        if k == "conversation_picker":
            convs = list(self.prompt.get("conversations") or [])
            low = self.filter_text.lower()
            opts: list[dict[str, Any]] = []
            for c in convs:
                raw_title = str(c.get("title") or "")
                title = i18n.tr("(无标题)") if raw_title in ("", "(无标题)") else raw_title
                cid = str(c.get("id") or "")
                if low and (low not in title.lower() and low not in raw_title.lower() and low not in cid.lower()):
                    continue
                opts.append({
                    "label": title,
                    "value": cid,
                    "pinned": bool(c.get("pinned")),
                })
            if self.prompt.get("next_page_token"):
                opts.append({
                    "label": i18n.tr("加载更多网页历史会话…"),
                    "value": "__LOAD_MORE__",
                    "is_load_more": True,
                })
            return opts
        if k == "questionnaire":
            q = self.current_question()
            if not q:
                return []
            opts = [dict(o) for o in (q.get("options") or [])]
            opts.append({"label": i18n.tr("其他（自定义输入）"), "value": "__CUSTOM__", "is_custom": True})
            return opts
        return [dict(o) for o in (self.prompt.get("options") or [])]

    def move_opt(self, delta: int) -> None:
        opts = self.current_options()
        if not opts:
            return
        self.opt_idx = (self.opt_idx + delta) % len(opts)
        self._sync_window(len(opts))

    def _sync_window(self, total: int, max_rows: int = 10) -> None:
        if total <= max_rows:
            self.scroll_offset = 0
            return
        if self.opt_idx < self.scroll_offset:
            self.scroll_offset = self.opt_idx
        elif self.opt_idx >= self.scroll_offset + max_rows:
            self.scroll_offset = self.opt_idx - max_rows + 1
        self.scroll_offset = max(0, min(self.scroll_offset, max(0, total - max_rows)))

    def select_digit(self, num_1based: int) -> bool:
        opts = self.current_options()
        if 1 <= num_1based <= len(opts):
            self.opt_idx = num_1based - 1
            self._sync_window(len(opts))
            return True
        return False

    def toggle_multi(self) -> None:
        q = self.current_question()
        if not q or not q.get("multi"):
            return
        opts = self.current_options()
        if not (0 <= self.opt_idx < len(opts)):
            return
        if opts[self.opt_idx].get("is_custom"):
            return
        picked = self.multi_selected.setdefault(self.q_idx, set())
        if self.opt_idx in picked:
            picked.remove(self.opt_idx)
        else:
            picked.add(self.opt_idx)

    def move_question(self, delta: int) -> None:
        if self.kind() != "questionnaire" or not self.prompt:
            return
        qs = self.prompt.get("questions") or []
        if not qs:
            return
        self.q_idx = (self.q_idx + delta) % len(qs)
        self.opt_idx = 0

    def commit_custom_answer(self, text: str) -> str | None:
        """提交当前题目的自定义回答，若所有题均已答完返回最终格式化文本，否则切到下一未答题。"""
        val = text.strip()
        self.editing_custom = False
        if not val or self.kind() != "questionnaire" or not self.prompt:
            return None
        self.answers[self.q_idx] = val
        return self._advance_or_finalize_questionnaire()

    def confirm_current(self) -> tuple[str, str | None]:
        """确认当前高亮选项。返回 (action, payload)：action 为 'send' / 'custom' / 'next' / 'noop'。"""
        if not self.active or not self.prompt:
            return "noop", None
        k = self.kind()
        opts = self.current_options()
        if not opts or not (0 <= self.opt_idx < len(opts)):
            return "noop", None
        cur_opt = opts[self.opt_idx]

        if k == "conversation_picker":
            if cur_opt.get("is_load_more"):
                tok = str(self.prompt.get("next_page_token") or "")
                return ("load_more", tok) if tok else ("noop", None)
            cid = str(cur_opt.get("value") or "").strip()
            self.close()
            return ("resume", cid) if cid else ("noop", None)

        if k in ("action_card", "elicitations"):
            val = str(cur_opt.get("value") or cur_opt.get("label") or "").strip()
            self.close()
            return ("send", val) if val else ("noop", None)

        if k == "questionnaire":
            if cur_opt.get("is_custom"):
                self.editing_custom = True
                return "custom", None
            q = self.current_question()
            if q and q.get("multi"):
                picked = sorted(self.multi_selected.get(self.q_idx) or set())
                if not picked:
                    picked = [self.opt_idx]
                vals = [str(opts[i]["value"]) for i in picked if 0 <= i < len(opts) and not opts[i].get("is_custom")]
                if not vals:
                    return "noop", None
                self.answers[self.q_idx] = "、".join(vals)
            else:
                self.answers[self.q_idx] = str(cur_opt["value"])
            final_text = self._advance_or_finalize_questionnaire()
            if final_text is not None:
                self.close()
                return "send", final_text
            return "next", None

        return "noop", None

    def _advance_or_finalize_questionnaire(self) -> str | None:
        if not self.prompt:
            return None
        qs = self.prompt.get("questions") or []
        if not qs:
            return None
        for idx in range(self.q_idx + 1, len(qs)):
            if idx not in self.answers:
                self.q_idx = idx
                self.opt_idx = 0
                return None
        for idx in range(len(qs)):
            if idx not in self.answers:
                self.q_idx = idx
                self.opt_idx = 0
                return None
        ordered_answers = [self.answers[i] for i in range(len(qs))]
        return isup.format_questionnaire_answer(qs, ordered_answers, locale=self.locale)


def _fragments_width(frags: StyleAndTextTuples) -> int:
    return sum(max(0, get_cwidth(ch)) for _, txt in frags for ch in txt)


def _truncate_to_width(text: str, max_width: int, ellipsis: str = "…") -> str:
    """按终端 CJK 可见宽度精确截断文本，绝不超宽或截断乱码。"""
    limit = max(0, int(max_width))
    if limit == 0 or not text:
        return ""
    if _fragments_width([("", text)]) <= limit:
        return text
    ell_w = _fragments_width([("", ellipsis)]) if ellipsis else 0
    budget = max(0, limit - ell_w)
    out: list[str] = []
    used = 0
    for ch in text:
        cw = max(0, get_cwidth(ch))
        if used + cw > budget:
            break
        out.append(ch)
        used += cw
    return "".join(out) + (ellipsis if ell_w <= limit else "")


def _clip_fragments_to_width(frags: StyleAndTextTuples, max_width: int, ellipsis: str = "…") -> StyleAndTextTuples:
    """将 styled fragments 列表严格裁剪至 max_width 列以内。"""
    limit = max(1, int(max_width))
    if _fragments_width(frags) <= limit:
        return list(frags)
    ell_w = _fragments_width([("", ellipsis)]) if ellipsis else 0
    budget = max(0, limit - ell_w)
    out: StyleAndTextTuples = []
    used = 0
    for style, text in frags:
        if not text:
            continue
        buf: list[str] = []
        stop = False
        for ch in text:
            cw = max(0, get_cwidth(ch))
            if used + cw > budget:
                stop = True
                break
            buf.append(ch)
            used += cw
        if buf:
            out.append((style, "".join(buf)))
        if stop:
            if ellipsis and ell_w <= limit:
                out.append((style, ellipsis))
            break
    return out


def _wrap_styled_fragments(
    frags: StyleAndTextTuples,
    width: int,
    *,
    first_prefix: StyleAndTextTuples | None = None,
    cont_prefix: StyleAndTextTuples | None = None,
) -> list[StyleAndTextTuples]:
    """按终端 CJK 可见宽度精确折行 styled fragments，绝不破坏边框或切断宽字符。"""
    max_w = max(12, int(width))
    fp = list(first_prefix or [])
    cp = list(cont_prefix if cont_prefix is not None else fp)
    fp_w = _fragments_width(fp)
    cp_w = _fragments_width(cp)

    lines: list[StyleAndTextTuples] = []
    cur: StyleAndTextTuples = list(fp)
    cur_w = fp_w

    def _push_chunk(style: str, ch: str) -> None:
        if cur and cur[-1][0] == style:
            cur[-1] = (style, cur[-1][1] + ch)
        else:
            cur.append((style, ch))

    def _newline() -> None:
        nonlocal cur, cur_w
        lines.append(cur)
        cur = list(cp)
        cur_w = cp_w

    for style, text in frags:
        if not text:
            continue
        for ch in text:
            if ch == "\r":
                continue
            if ch == "\n":
                _newline()
                continue
            if ch == "\t":
                ch = "  "
                cw = 2
            else:
                cw = max(0, get_cwidth(ch))
            if cur_w + cw > max_w and cur_w > (fp_w if not lines else cp_w):
                _newline()
            _push_chunk(style, ch)
            cur_w += cw

    lines.append(cur)
    return lines


def _inline_clean_to_fragments(text: str, base_style: str = "class:text") -> StyleAndTextTuples:
    """将单行行内 Markdown 清洗为 prompt_toolkit styled fragments（支持加粗、行内代码、链接）。"""
    out: StyleAndTextTuples = []

    def _parse_plain(seg: str) -> None:
        seg = re.sub(r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", seg)
        pos = 0
        for m in re.finditer(r"(\*\*([^*\n]+?)\*\*|__([^_\n]+?)__)", seg):
            if m.start() > pos:
                chunk = seg[pos : m.start()]
                chunk = re.sub(
                    r"(?<![A-Za-z0-9\\*])\*([^\s*][^*\n]*?[^\s*]|[^\s*])\*(?![A-Za-z0-9*])",
                    r"\1",
                    chunk,
                )
                if chunk:
                    out.append((base_style, chunk))
            bold_txt = m.group(2) if m.group(2) is not None else (m.group(3) or "")
            out.append(("class:bold", bold_txt))
            pos = m.end()
        if pos < len(seg):
            tail = seg[pos:]
            tail = re.sub(
                r"(?<![A-Za-z0-9\\*])\*([^\s*][^*\n]*?[^\s*]|[^\s*])\*(?![A-Za-z0-9*])",
                r"\1",
                tail,
            )
            if tail:
                out.append((base_style, tail))

    pos = 0
    for m in re.finditer(r"`([^`\n]+)`", text):
        if m.start() > pos:
            _parse_plain(text[pos : m.start()])
        out.append(("class:code.inline", f" {m.group(1)} "))
        pos = m.end()
    if pos < len(text):
        _parse_plain(text[pos:])
    return out or [(base_style, "")]


_LEXER_CACHE: dict[str, Any] = {}
_LANG_ALIASES: dict[str, str] = {
    "sh": "bash",
    "zsh": "bash",
    "shell": "bash",
    "shellsession": "console",
    "py": "python",
    "js": "javascript",
    "ts": "typescript",
    "yml": "yaml",
    "md": "markdown",
    "caddyfile": "nginx",
    "dockerfile": "docker",
    "conf": "ini",
}


def _get_pygments_lexer(lang: str) -> Any:
    key = (lang or "").strip().lower()
    if not key:
        return None
    if key in _LEXER_CACHE:
        return _LEXER_CACHE[key]
    try:
        from pygments.lexers import get_lexer_by_name

        norm = _LANG_ALIASES.get(key, key)
        lex = get_lexer_by_name(norm, stripnl=False, ensurenl=False)
    except Exception:  # noqa: BLE001
        lex = None
    _LEXER_CACHE[key] = lex
    return lex


def _token_to_style(ttype: Any) -> str:
    """将 Pygments TokenType 映射到 One Dark Pro 代码块样式类。"""
    s = str(ttype)
    if "Comment" in s:
        return "class:code.cmt"
    if "String" in s or "Literal.Date" in s:
        return "class:code.str"
    if "Number" in s:
        return "class:code.num"
    if "Keyword.Type" in s or "Name.Class" in s:
        return "class:code.type"
    if "Keyword" in s:
        return "class:code.kw"
    if "Name.Function" in s or "Name.Decorator" in s:
        return "class:code.fn"
    if "Name.Builtin" in s:
        return "class:code.builtin"
    if "Name.Attribute" in s or "Name.Tag" in s or "Name.Variable" in s:
        return "class:code.attr"
    if "Operator" in s:
        return "class:code.op"
    return "class:code.bg"


def _lex_code_lines(code_lines: list[str], lang: str) -> list[StyleAndTextTuples]:
    """将多行代码做 Pygments 词法高亮并按行拆分为 styled fragments。"""
    if not code_lines:
        return []
    lex = _get_pygments_lexer(lang)
    if lex is None:
        # 优雅降级：基础注释/引号着色，保留完整暗色代码底色
        fallback_rows: list[StyleAndTextTuples] = []
        for ln in code_lines:
            s_ln = ln.lstrip()
            if s_ln.startswith("#") or s_ln.startswith("//"):
                fallback_rows.append([("class:code.cmt", ln)])
            else:
                row: StyleAndTextTuples = []
                pos = 0
                for m in re.finditer(r'("[^"\\]*(?:\\.[^"\\]*)*"|\'[^\'\\]*(?:\\.[^\'\\]*)*\')', ln):
                    if m.start() > pos:
                        row.append(("class:code.bg", ln[pos : m.start()]))
                    row.append(("class:code.str", m.group(0)))
                    pos = m.end()
                if pos < len(ln):
                    row.append(("class:code.bg", ln[pos:]))
                fallback_rows.append(row or [("class:code.bg", "")])
        return fallback_rows

    try:
        from pygments import lex as _pyg_lex

        joined = "\n".join(code_lines)
        rows: list[StyleAndTextTuples] = [[]]
        for ttype, val in _pyg_lex(joined, lex):
            st = _token_to_style(ttype)
            parts = val.split("\n")
            for idx, part in enumerate(parts):
                if idx > 0:
                    rows.append([])
                if part:
                    rows[-1].append((st, part))
        while len(rows) < len(code_lines):
            rows.append([])
        return rows[: len(code_lines)]
    except Exception:  # noqa: BLE001
        return [[("class:code.bg", ln)] for ln in code_lines]


def _render_code_block_box(
    code_lines: list[str],
    lang: str,
    width: int,
    *,
    closed: bool = True,
    block_index: int | None = None,
) -> list[StyleAndTextTuples]:
    """渲染无左右边框/无行号污染的可直接拖选语法高亮代码块（顶底细线 + 编号 + Pygments 高亮）。"""
    bar_w = max(28, min(width - 4, 96))
    lang_label = (lang or "code").strip()
    idx_prefix = f"#{block_index} " if block_index is not None else ""
    tag = f" {idx_prefix}{lang_label} "
    copy_hint = f" /copy {block_index} " if block_index is not None else ""
    tag_w = _fragments_width([("class:code.lang", tag)])
    hint_w = _fragments_width([("class:meta", copy_hint)])
    mid_dashes = max(2, bar_w - 3 - tag_w - hint_w)
    header_row: StyleAndTextTuples = [
        ("class:text", "  "),
        ("class:code.frame", "───"),
        ("class:code.lang", tag),
        ("class:code.frame", "─" * mid_dashes),
    ]
    if copy_hint:
        header_row.append(("class:meta", copy_hint))
    out: list[StyleAndTextTuples] = [header_row]

    highlighted = _lex_code_lines(code_lines, lang)
    code_max_w = max(16, width - 4)
    indent_code: StyleAndTextTuples = [("class:text", "  ")]
    for frag_row in highlighted:
        # 零左右竖线、零行号、零行尾补齐空格：鼠标跨行拖选即 100% 纯净可运行代码
        wrapped = _wrap_styled_fragments(frag_row or [("class:code.bg", "")], code_max_w, first_prefix=indent_code, cont_prefix=indent_code)
        out.extend(wrapped)

    if not highlighted:
        out.append([("class:text", "  ")])

    bottom_ch = "─" * bar_w if closed else "┄" * bar_w
    out.append([("class:text", "  "), ("class:code.frame", bottom_ch)])
    return out


def _is_table_sep_line(line: str) -> bool:
    s = line.strip()
    if "|" not in s:
        return False
    return bool(re.fullmatch(r"\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{0,}:?\s*\|?", s))


def _split_table_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [cell.strip() for cell in s.split("|")]


def _render_markdown_table(table_lines: list[str], width: int) -> list[StyleAndTextTuples]:
    """将 Markdown 表格渲染为 CJK 对齐的 Unicode 细框线表格。"""
    rows: list[list[str]] = []
    has_header = False
    for idx, ln in enumerate(table_lines):
        if idx == 1 and _is_table_sep_line(ln):
            has_header = True
            continue
        rows.append(_split_table_row(ln))
    if not rows:
        return []

    ncols = max(len(r) for r in rows)
    norm_rows = [r + [""] * (ncols - len(r)) for r in rows]
    clean_rows = [[ga.render_inline_clean(c, ga.AnsiPalette("never")) for c in r] for r in norm_rows]

    raw_widths = [max(3, max(_fragments_width([("", r[c])]) for r in clean_rows)) for c in range(ncols)]
    avail = max(20, width - 4 - (ncols * 3 + 1))
    total_w = sum(raw_widths)
    if total_w > avail and total_w > 0:
        col_widths = [max(4, int(w * avail / total_w)) for w in raw_widths]
    else:
        col_widths = raw_widths

    top_border = "┌" + "┬".join("─" * (w + 2) for w in col_widths) + "┐"
    mid_border = "├" + "┼".join("─" * (w + 2) for w in col_widths) + "┤"
    bot_border = "└" + "┴".join("─" * (w + 2) for w in col_widths) + "┘"

    out: list[StyleAndTextTuples] = [[("class:text", "  "), ("class:table.border", top_border)]]
    for r_idx, row_cells in enumerate(norm_rows):
        is_hdr = has_header and r_idx == 0
        cell_wrapped: list[list[StyleAndTextTuples]] = []
        for c_idx, cell_raw in enumerate(row_cells):
            frags = (
                [("class:table.header", ga.render_inline_clean(cell_raw, ga.AnsiPalette("never")))]
                if is_hdr
                else _inline_clean_to_fragments(cell_raw)
            )
            cell_wrapped.append(_wrap_styled_fragments(frags, col_widths[c_idx]))
        max_sub = max(len(cw) for cw in cell_wrapped)
        for sub_i in range(max_sub):
            line_frags: StyleAndTextTuples = [("class:text", "  "), ("class:table.border", "│")]
            for c_idx in range(ncols):
                sub_frags = cell_wrapped[c_idx][sub_i] if sub_i < len(cell_wrapped[c_idx]) else []
                pad = max(0, col_widths[c_idx] - _fragments_width(sub_frags))
                line_frags.append(("", " "))
                line_frags.extend(sub_frags)
                line_frags.append(("", " " * (pad + 1)))
                line_frags.append(("class:table.border", "│"))
            out.append(line_frags)
        if is_hdr:
            out.append([("class:text", "  "), ("class:table.border", mid_border)])
    out.append([("class:text", "  "), ("class:table.border", bot_border)])
    return out


def _render_answer_text_lines(
    text: str,
    width: int,
    *,
    markdown_mode: str,
    prompt: str,
) -> list[StyleAndTextTuples]:
    """将助手回复渲染为支持 Pygments 代码语法高亮、表格框线与富样式 Markdown 的终端折行片段。"""
    if not text:
        return []
    indent: StyleAndTextTuples = [("class:text", "  ")]
    out_lines: list[StyleAndTextTuples] = []

    # 仅显式选择 --markdown raw / `/md raw` 时原样输出原始源码
    if markdown_mode == "raw":
        for raw_line in text.splitlines():
            out_lines.extend(_wrap_styled_fragments([("class:text", raw_line)], width, first_prefix=indent, cont_prefix=indent))
        return out_lines

    norm_text = ga._normalize_unfenced_svgs_for_render(text)
    raw_lines = norm_text.splitlines()
    i = 0
    n = len(raw_lines)
    code_block_seq = 0
    while i < n:
        raw_line = raw_lines[i]
        fence = re.match(r"^\s*```(.*)$", raw_line)
        if fence:
            code_block_seq += 1
            lang = fence.group(1).strip().split()[0] if fence.group(1).strip() else ""
            code_buf: list[str] = []
            closed = False
            i += 1
            while i < n:
                if re.match(r"^\s*```\s*$", raw_lines[i]):
                    closed = True
                    i += 1
                    break
                code_buf.append(raw_lines[i])
                i += 1
            rendered_svg_lines: list[StyleAndTextTuples] = []
            if closed and lang.lower() in ("svg", "xml", "html", ""):
                try:
                    import svg_render as _sr

                    if _sr.get_svg_render_mode() != "off":
                        blks = _sr.extract_svg_blocks(f"```{lang}\n" + "\n".join(code_buf) + "\n```")
                        if blks:
                            ptk_frags = _sr.render_svg_ptk_fragments(
                                blks[0].raw_svg,
                                max_cols=min(72, max(28, width - 8)),
                                indent="  ",
                            )
                            cur_row: StyleAndTextTuples = []
                            for st_s, tx_s in ptk_frags:
                                parts_nl = tx_s.split("\n")
                                for pidx, seg_s in enumerate(parts_nl):
                                    if seg_s:
                                        cur_row.append((st_s, seg_s))
                                    if pidx < len(parts_nl) - 1:
                                        rendered_svg_lines.append(cur_row or [("class:text", "")])
                                        cur_row = []
                            if cur_row:
                                rendered_svg_lines.append(cur_row)
                except Exception:  # noqa: BLE001
                    rendered_svg_lines = []
            if rendered_svg_lines:
                out_lines.extend(rendered_svg_lines)
            else:
                out_lines.extend(_render_code_block_box(code_buf, lang, width, closed=closed, block_index=code_block_seq))
            continue

        # 检测连续 Markdown 表格块
        if "|" in raw_line and i + 1 < n and _is_table_sep_line(raw_lines[i + 1]):
            tbl_buf = [raw_line, raw_lines[i + 1]]
            i += 2
            while i < n and "|" in raw_lines[i] and raw_lines[i].strip():
                tbl_buf.append(raw_lines[i])
                i += 1
            out_lines.extend(_render_markdown_table(tbl_buf, width))
            continue

        heading = re.match(r"^\s*(#{1,6})\s+(.+?)\s*#*$", raw_line)
        if heading:
            level = len(heading.group(1))
            h_style = "class:heading.h1" if level == 1 else ("class:heading.h2" if level == 2 else "class:heading.h3")
            clean_title = ga.render_inline_clean(heading.group(2), ga.AnsiPalette("never"))
            out_lines.extend(_wrap_styled_fragments([(h_style, clean_title)], width, first_prefix=indent, cont_prefix=indent))
            i += 1
            continue

        if re.match(r"^\s*(?:[-*_]\s*){3,}$", raw_line):
            out_lines.append([("class:meta", "  " + "─" * min(40, max(12, width - 6)))])
            i += 1
            continue

        quote = re.match(r"^\s*>\s?(.*)$", raw_line)
        if quote:
            q_frags = _inline_clean_to_fragments(quote.group(1), base_style="class:quote")
            q_pref: StyleAndTextTuples = [("class:quote", "  │ ")]
            out_lines.extend(_wrap_styled_fragments(q_frags, width, first_prefix=q_pref, cont_prefix=q_pref))
            i += 1
            continue

        bullet = re.match(r"^(\s*)[*-]\s+(.+)$", raw_line)
        if bullet:
            b_pref: StyleAndTextTuples = [("class:accent", f"  {bullet.group(1)}• ")]
            c_pref: StyleAndTextTuples = [("class:text", f"  {bullet.group(1)}  ")]
            frags = _inline_clean_to_fragments(bullet.group(2))
            out_lines.extend(_wrap_styled_fragments(frags, width, first_prefix=b_pref, cont_prefix=c_pref))
            i += 1
            continue

        ordered = re.match(r"^(\s*)(\d+[.)])\s+(.+)$", raw_line)
        if ordered:
            num_tok = ordered.group(2)
            o_pref: StyleAndTextTuples = [("class:model", f"  {ordered.group(1)}{num_tok} ")]
            o_cont: StyleAndTextTuples = [("class:text", "  " + ordered.group(1) + " " * (len(num_tok) + 1))]
            frags = _inline_clean_to_fragments(ordered.group(3))
            out_lines.extend(_wrap_styled_fragments(frags, width, first_prefix=o_pref, cont_prefix=o_cont))
            i += 1
            continue

        frags = _inline_clean_to_fragments(raw_line)
        out_lines.extend(_wrap_styled_fragments(frags, width, first_prefix=indent, cont_prefix=indent))
        i += 1

    return out_lines


def _render_rounded_box(
    title: str,
    rows: list[StyleAndTextTuples],
    width: int,
    *,
    border_style: str = "class:border",
    title_style: str = "class:accent",
) -> list[StyleAndTextTuples]:
    """绘制自适应终端宽度且 CJK 精确右对齐的圆角卡片。"""
    max_box_w = min(max(width, 24), min(max(width - 2, 24), 104))
    inner_w = max(20, max_box_w - 2)
    title_tag = f" {title} "
    title_w = _fragments_width([(title_style, title_tag)])
    if title_w > inner_w - 4:
        clipped_title = _truncate_to_width(title, max(4, inner_w - 6))
        title_tag = f" {clipped_title} "
        title_w = _fragments_width([(title_style, title_tag)])
    right_dashes = max(1, inner_w - 2 - title_w)
    lines: list[StyleAndTextTuples] = [
        [
            (border_style, "╭──"),
            (title_style, title_tag),
            (border_style, "─" * right_dashes + "╮"),
        ]
    ]
    for row in rows:
        wrapped = _wrap_styled_fragments(row, inner_w - 2)
        for wline in wrapped:
            line_w = _fragments_width(wline)
            pad = max(0, inner_w - 1 - line_w)
            lines.append([(border_style, "│ "), *wline, ("", " " * pad), (border_style, "│")])
    lines.append([(border_style, f"╰{'─' * inner_w}╯")])
    return lines


class TuiSlashCompleter(Completer):
    """TUI 斜杠命令与参数实时补全器（支持模型、effort、思考模式与 Vertex 网关子命令）。"""

    def __init__(self, tui: "GeminiTuiApp") -> None:
        self.tui = tui

    def get_completions(self, document: Any, complete_event: Any) -> Any:
        text = document.text_before_cursor
        if "\n" in text:
            return
        stripped = text.lstrip()
        if not stripped.startswith("/") or stripped.startswith("//"):
            return
        if " " not in stripped:
            low = stripped.lower()
            for cmd_name, desc in TUI_SLASH_COMMANDS:
                if cmd_name.startswith(low):
                    yield Completion(cmd_name, start_position=-len(stripped), display_meta=i18n.tr(desc))
            return

        cmd_part, _, rest = stripped.partition(" ")
        cmd_l = cmd_part.lower()
        rest_l = rest.lstrip()
        if " " in rest_l:
            return
        sub_low = rest_l.lower()
        candidates: list[tuple[str, str]] = []

        if cmd_l in ("/m", "/model"):
            seen: set[str] = set()
            for rec in self.tui.state.get("available_models", []):
                if not isinstance(rec, dict):
                    continue
                disp = ga.model_display_name_from_record(rec)
                for alias in ga.model_short_aliases(rec):
                    if alias not in seen:
                        seen.add(alias)
                        candidates.append((alias, f"当前账号模型: {disp}"))
            for cat_alias, (cat_enum, _) in ga.MODE_CATEGORY_SPECS.items():
                if cat_alias not in seen:
                    seen.add(cat_alias)
                    candidates.append((cat_alias, cat_enum))
        elif cmd_l in ("/e", "/effort"):
            candidates = [
                ("auto", "模型默认"),
                ("low", "STANDARD"),
                ("medium", "MEDIUM"),
                ("high", "EXTENDED"),
                ("max", "DEEP_THINK"),
            ]
        elif cmd_l in ("/think", "/thinking"):
            candidates = [
                ("expanded", "实时展开竖线思考树"),
                ("compact", "折叠为单行思考摘要"),
                ("off", "隐藏思考内容"),
            ]
        elif cmd_l in ("/md", "/markdown"):
            candidates = [
                ("auto", "普通去符号，真实文档表格保留"),
                ("plain", "强制去 Markdown 符号"),
                ("raw", "始终保留原始 Markdown"),
            ]
        elif cmd_l == "/mode":
            candidates = [("http", "BG3 HTTP executeSubscription"), ("webchannel", "BG3 WebChannel v8")]
        elif cmd_l == "/feature":
            candidates = [(k, v) for k, v in ga.FEATURE_MODE_MAP.items()]
        elif cmd_l in ("/gw", "/gateway"):
            candidates = [
                ("start", "启动本地 Vertex AI 兼容网关（可加端口号）"),
                ("stop", "停止内置 Vertex AI 网关"),
                ("status", "查看网关状态与 Base URL"),
                ("panel", "展开/收起网关状态面板 (同 Ctrl+G)"),
                ("key", "显示完整 Vertex API Key（或 /gw key new/rotate）"),
                ("rotate", "轮换生成新的 Vertex API Key"),
                ("new-key", "新增一个 Vertex API Key"),
                ("aiza", "生成 AIzaSy 风格的兼容 Key"),
                ("snippet", "打印 Vertex curl / Python / Node / env 示例"),
                ("python", "打印官方 google-genai Python SDK 示例"),
                ("curl", "打印 Vertex REST curl 示例"),
                ("copy", "复制 Base URL 与 API Key 到系统剪贴板"),
            ]
        elif cmd_l == "/key":
            candidates = [
                ("show", "显示当前完整 Vertex API Key"),
                ("new", "创建新 Vertex API Key (AQ.xxx)"),
                ("aiza", "创建 AIzaSy 风格 API Key"),
                ("rotate", "轮换主 API Key"),
            ]
        elif cmd_l in ("/lang", "/language"):
            candidates = [(code, i18n.LANG_DISPLAY_NAMES.get(code, code)) for code in i18n.SUPPORTED_LANGS]

        for cand, desc in candidates:
            if cand.lower().startswith(sub_low):
                yield Completion(cand, start_position=-len(rest_l), display_meta=i18n.tr(desc))


class TranscriptControl(UIControl):
    """自定义全屏对话视口控件：缓存折行行表、支持滚轮与键盘滚动、实时跟随流式底部。"""

    def __init__(self, tui: "GeminiTuiApp") -> None:
        self.tui = tui
        self._cache_key: tuple[int, int] = (-1, -1)
        self._cached_lines: list[StyleAndTextTuples] = []
        self.auto_follow: bool = True
        self.scroll_offset: int = 0
        self.last_line_count: int = 0
        self.last_height: int = 20

    def is_focusable(self) -> bool:
        return False

    def _ensure_lines(self, width: int) -> list[StyleAndTextTuples]:
        w = max(24, int(width))
        key = (self.tui.render_version, w)
        if key != self._cache_key:
            self._cached_lines = self.tui.build_transcript_lines(w)
            self._cache_key = key
        return self._cached_lines

    def create_content(self, width: int, height: int) -> UIContent:
        lines = self._ensure_lines(width)
        self.last_line_count = len(lines)
        self.last_height = max(1, int(height))
        max_scroll = max(0, self.last_line_count - self.last_height)
        if self.auto_follow:
            self.scroll_offset = max_scroll
        else:
            self.scroll_offset = max(0, min(self.scroll_offset, max_scroll))

        def _get_line(idx: int) -> StyleAndTextTuples:
            if 0 <= idx < len(lines):
                return lines[idx]
            return []

        return UIContent(
            get_line=_get_line,
            line_count=max(1, len(lines)),
            cursor_position=Point(0, min(self.scroll_offset, max(0, len(lines) - 1))),
            show_cursor=False,
        )

    def get_vertical_scroll(self, _window: Window) -> int:
        max_scroll = self.max_scroll()
        if self.auto_follow:
            self.scroll_offset = max_scroll
        else:
            self.scroll_offset = max(0, min(self.scroll_offset, max_scroll))
        return self.scroll_offset

    def max_scroll(self) -> int:
        return max(0, self.last_line_count - self.last_height)

    def scroll_by(self, delta: int) -> None:
        max_scroll = self.max_scroll()
        target = max(0, min(self.scroll_offset + delta, max_scroll))
        self.scroll_offset = target
        self.auto_follow = target >= max_scroll

    def scroll_to_top(self) -> None:
        self.scroll_offset = 0
        self.auto_follow = self.last_line_count <= self.last_height

    def scroll_to_bottom(self) -> None:
        max_scroll = max(0, self.last_line_count - self.last_height)
        self.scroll_offset = max_scroll
        self.auto_follow = True

    def mouse_handler(self, mouse_event: MouseEvent) -> Any:
        if mouse_event.event_type == MouseEventType.SCROLL_UP:
            self.scroll_by(-3)
            self.tui.invalidate()
            return None
        if mouse_event.event_type == MouseEventType.SCROLL_DOWN:
            self.scroll_by(3)
            self.tui.invalidate()
            return None
        return NotImplemented


class GeminiTuiApp:
    """全屏交互式 Gemini Agent + Vertex AI 兼容网关 TUI 应用控制器。"""

    def __init__(
        self,
        args: argparse.Namespace,
        state: dict[str, Any],
        cookie_str: str,
        *,
        pt_input: Any = None,
        pt_output: Any = None,
    ) -> None:
        self.args = args
        self.state = state
        self.cookie_str = cookie_str

        defaults = ga.get_effective_defaults(state)
        self.model: str = args.model if getattr(args, "model", None) is not None else defaults["model"]
        if getattr(args, "mode_id", None) is not None:
            raw_mid = str(args.mode_id).strip()
            self.mode_id = "" if raw_mid.lower() in ("", "auto", "none", "clear") else raw_mid
        elif getattr(args, "model", None) is not None:
            self.mode_id = ""
        else:
            self.mode_id = defaults["mode_id"]

        self.effort: str = args.effort if getattr(args, "effort", None) is not None else defaults["effort"]
        self.mode: str = args.mode if getattr(args, "mode", None) is not None else defaults["mode"]
        self.feature_mode: str = (
            args.feature_mode if getattr(args, "feature_mode", None) is not None else defaults["feature_mode"]
        )
        self.routing_variant_id: str = (
            args.routing_variant_id
            if getattr(args, "routing_variant_id", None) is not None
            else defaults["routing_variant_id"]
        )
        self.thinking_mode: str = getattr(args, "think", "expanded") or "expanded"
        self.markdown_mode: str = getattr(args, "markdown", "auto") or "auto"
        eff_stream_to = ga._get_effective_stream_timeout()
        self.timeout: int = int(getattr(args, "timeout", None) or eff_stream_to)
        self.allow_unauth: bool = bool(getattr(args, "allow_unauth", False))

        self.conv_id: str = str(getattr(args, "conversation_id", None) or "")
        self.parent_req_id: str = str(getattr(args, "parent_request_id", None) or "")
        self.parent_resp_id: str = str(getattr(args, "parent_response_id", None) or "")
        self._pending_resume_target: str = ""
        self._pending_initial_prompt: str = ""
        self._startup_notice = ""
        if self.conv_id:
            self._pending_resume_target = self.conv_id
            # 若传入的是分享链/URL/非规范 ID，先清空展示位，待异步解析完填充真实 c_xxx
            if not isup.CONV_ID_RE.match(self.conv_id):
                self.conv_id = ""
        elif getattr(args, "cont", False):
            last = state.get("last_conversation", {})
            if isinstance(last, dict) and last.get("conversationId"):
                self.conv_id = str(last["conversationId"])
                self.parent_req_id = str(last.get("parentRequestId") or "")
                self.parent_resp_id = str(last.get("parentResponseId") or "")
                self._pending_resume_target = self.conv_id
            else:
                self._startup_notice = "本地尚无历史会话记录，已自动开启新会话"

        # 校验初始模型与 effort 参数合法性
        ga.resolve_model_spec(self.model, self.mode_id, self.state)
        ga.resolve_effort_spec(self.effort)

        # 运行时交互与流式状态
        self.render_version: int = 1
        self.entries: list[dict[str, Any]] = [{"kind": "welcome"}]
        self.turns_history: list[dict[str, Any]] = []
        self.latest_prompts: list[dict[str, Any]] = []
        self.picker = InteractivePickerState()
        self.picker.locale = ga._get_effective_locale(self.state)
        self.is_streaming: bool = False
        self.spinner_idx: int = 0
        self.active_cancel: threading.Event | None = None
        self.active_turn: dict[str, Any] | None = None
        self.last_telemetry: dict[str, Any] | None = None
        self.footer_flash: str = self._startup_notice
        self.footer_flash_until: float = time.monotonic() + 5.0 if self._startup_notice else 0.0
        self._last_ctrl_c_ts: float = 0.0
        self._last_scroll_ev_ts: float = 0.0
        self._loaded_history_limit: int = 40
        # 默认关闭鼠标点击捕获以保留终端原生鼠标左键划选复制，同时启用 DECSET 1007 Alternate Scroll 让触控板/滚轮顺滑滚动历史
        self.mouse_enabled: bool = False

        # Vertex AI 网关面板与控制器
        self.gw_panel_open: bool = False
        self.gw_reveal_key: bool = False
        self.gw_external_running: bool = False
        self.gw_controller = vg.VertexGatewayController(on_log=self._on_gateway_log_threadsafe)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._spinner_task: asyncio.Task[Any] | None = None
        self._cookie_sig: tuple[int, int, int] = vg._LiveRuntimeStore._safe_sig(ga.COOKIE_FILE)
        self._state_sig: tuple[int, int, int] = vg._LiveRuntimeStore._safe_sig(ga.STATE_FILE)

        # 构建 prompt_toolkit 组件
        ga._ensure_history_file()
        self.completer = TuiSlashCompleter(self)
        self.composer_buffer = Buffer(
            name="composer",
            multiline=True,
            completer=self.completer,
            complete_while_typing=True,
            history=FileHistory(str(ga.REPL_HISTORY_FILE)),
            on_text_changed=self._on_composer_text_changed,
        )
        self.transcript_control = TranscriptControl(self)
        self.transcript_window = Window(
            content=self.transcript_control,
            always_hide_cursor=True,
            get_vertical_scroll=self.transcript_control.get_vertical_scroll,
        )
        self.kb = self._build_key_bindings()
        self.layout = self._build_layout()
        app_kwargs: dict[str, Any] = {
            "layout": self.layout,
            "key_bindings": self.kb,
            "style": TUI_STYLE,
            "full_screen": True,
            "mouse_support": Condition(lambda: self.mouse_enabled),
            "erase_when_done": False,
        }
        if pt_input is not None:
            app_kwargs["input"] = pt_input
        if pt_output is not None:
            app_kwargs["output"] = pt_output
        self.app: Application[Any] = Application(**app_kwargs)
        self.app.ttimeoutlen = 0.05

    def _reload_auth_if_changed(self) -> None:
        """检测外部是否更新了 cookie.txt / session_state.json（如另开终端执行 agx login）并热同步。"""
        cf = Path(str(self.state["_cookie_file"])) if self.state.get("_cookie_file") else ga.COOKIE_FILE
        sf = Path(str(self.state["_state_file"])) if self.state.get("_state_file") else ga.STATE_FILE
        csig = vg._LiveRuntimeStore._safe_sig(cf)
        if csig != self._cookie_sig:
            self.cookie_str = ga.load_cookie(cf) if cf.exists() else ""
            self._cookie_sig = csig
        ssig = vg._LiveRuntimeStore._safe_sig(sf)
        if ssig != self._state_sig:
            disk_state = ga.load_state(sf)
            if disk_state:
                for k in (
                    "synced_at",
                    "logged_in",
                    "email",
                    "gaia_id",
                    "bl",
                    "api_key",
                    "f_sid",
                    "snlm0e",
                    "server_token",
                    "authuser",
                    "page_path",
                    "agent_supported",
                    "account_locale",
                    "gql_sub_signature",
                    "rpc_prefix",
                    "pa_host",
                    "graphql_xsrf",
                    "flags",
                    "cookie_health",
                    "cookie_source",
                    "available_models",
                ):
                    if k in disk_state:
                        self.state[k] = disk_state[k]
            self._state_sig = ssig

    def _on_composer_text_changed(self, buf: Buffer) -> None:
        if self.picker.active and self.picker.kind() == "conversation_picker":
            self.picker.set_filter(buf.text)
            self.invalidate()

    def current_model_display(self) -> str:
        try:
            cat_enum, _, mid = ga.resolve_model_spec(self.model, self.mode_id, self.state)
            return ga.format_model_display(cat_enum, mid, self.state)
        except ValueError:
            return self.model

    def touch(self) -> None:
        self.render_version += 1
        self.invalidate()

    def invalidate(self) -> None:
        try:
            self.app.invalidate()
        except Exception:  # noqa: BLE001
            pass

    def flash(self, message: str, seconds: float = 3.5) -> None:
        self.footer_flash = i18n.tr(str(message))
        self.footer_flash_until = time.monotonic() + seconds
        self.invalidate()

    def add_notice(self, title: str, lines: list[Any], level: str = "info") -> None:
        self.entries.append({"kind": "notice", "title": title, "lines": lines, "level": level})
        self.transcript_control.auto_follow = True
        self.touch()

    def _on_gateway_log_threadsafe(self, _entry: dict[str, Any]) -> None:
        loop = self._loop
        if loop is not None and loop.is_running():
            loop.call_soon_threadsafe(self.invalidate)

    def _cycle_effort(self) -> str:
        alias_norm = {
            "standard": "low",
            "extended": "high",
            "xhigh": "max",
            "deep": "max",
            "deep-think": "max",
            "unspecified": "auto",
        }
        cur = alias_norm.get(self.effort.strip().lower(), self.effort.strip().lower())
        idx = ga.REPL_EFFORT_CYCLE.index(cur) if cur in ga.REPL_EFFORT_CYCLE else -1
        self.effort = ga.REPL_EFFORT_CYCLE[(idx + 1) % len(ga.REPL_EFFORT_CYCLE)]
        self.flash(f"已切换 effort -> {self.effort}")
        self.touch()
        return self.effort

    def _cycle_thinking(self) -> str:
        idx = ga.REPL_THINK_CYCLE.index(self.thinking_mode) if self.thinking_mode in ga.REPL_THINK_CYCLE else -1
        self.thinking_mode = ga.REPL_THINK_CYCLE[(idx + 1) % len(ga.REPL_THINK_CYCLE)]
        desc = i18n.tr({"expanded": "展开思考树", "compact": "单行思考摘要", "off": "隐藏思考"}[self.thinking_mode])
        self.flash(f"thinking 模式 -> {self.thinking_mode} ({desc})")
        self.touch()
        return self.thinking_mode

    def _gw_status_info(self) -> dict[str, Any]:
        snap = self.gw_controller.status_snapshot()
        snap["external_running"] = (not snap["running"]) and self.gw_external_running
        return snap

    def _render_topbar(self) -> StyleAndTextTuples:
        cols = self._term_cols()
        model_disp = self.current_model_display()
        sess_tag = i18n.tr(f"续聊:{self.conv_id[:10]}") if self.conv_id else i18n.tr("新会话")
        gw = self._gw_status_info()
        port_s = gw["urls"]["port"]

        speed_chip = ""
        speed_style = "class:topbar.dim"
        if self.is_streaming and isinstance(self.active_turn, dict):
            tr = self.active_turn.get("speed_tracker")
            if tr is not None:
                live_snap = tr.snapshot(finished=False)
                live_rate = float(live_snap.get("live_tokens_per_sec") or 0.0)
                out_tok = int(live_snap.get("output_tokens_est") or 0)
                if live_rate > 0:
                    speed_chip = f"⚡ {live_rate:.1f} t/s · {ga.format_token_count_short(out_tok)} tok"
                    speed_style = "class:topbar.ok"
                elif out_tok > 0:
                    speed_chip = f"⚡ {ga.format_token_count_short(out_tok)} tok"
                    speed_style = "class:topbar.ok"
                else:
                    th_s = max(0.0, time.monotonic() - float(self.active_turn.get("started_at") or time.monotonic()))
                    speed_chip = i18n.tr(f"∴ 思考 {th_s:.1f}s")
                    speed_style = "class:topbar.warn"
        elif isinstance(self.last_telemetry, dict):
            last_dec = float(self.last_telemetry.get("decode_tokens_per_sec") or 0.0)
            last_e2e = float(self.last_telemetry.get("e2e_tokens_per_sec") or 0.0)
            show_rate = last_dec if last_dec > 0 else last_e2e
            if show_rate > 0:
                lbl = i18n.tr("解码") if last_dec > 0 else i18n.tr("速率")
                speed_chip = f"⚡ {lbl} {show_rate:.1f} t/s"
                speed_style = "class:topbar.model"

        if cols >= 112:
            if gw["running"]:
                gw_pill = ("class:topbar.ok", f" ● Vertex GW :{port_s} ({gw['total_requests']}) ")
            elif gw["external_running"]:
                ext_lbl = i18n.tr("外部")
                gw_pill = ("class:topbar.ok", f" ● Vertex GW :{port_s} ({ext_lbl}) ")
            else:
                gw_pill = ("class:topbar.off", " ○ GW:OFF ")
            left: StyleAndTextTuples = [
                ("class:topbar.brand", " ✦ agx TUI "),
                ("class:topbar.dim", "│ "),
                ("class:topbar.model", model_disp),
                ("class:topbar.dim", " · "),
                ("class:topbar", f"effort:{self.effort}"),
                ("class:topbar.dim", " · "),
                ("class:topbar", f"think:{self.thinking_mode}"),
                ("class:topbar.dim", " · "),
                ("class:topbar", self.mode),
                ("class:topbar.dim", " │ "),
                ("class:topbar.dim", sess_tag),
            ]
            if speed_chip:
                left.extend([("class:topbar.dim", " │ "), (speed_style, speed_chip)])
        elif cols >= 72:
            short_model = re.sub(r"\s*\([^)]*\)\s*$", "", model_disp).strip() or model_disp
            short_think = {"expanded": "exp", "compact": "cmp", "off": "off"}.get(self.thinking_mode, self.thinking_mode)
            if gw["running"]:
                gw_pill = ("class:topbar.ok", f" ● GW:{port_s}({gw['total_requests']}) ")
            elif gw["external_running"]:
                ext_s = i18n.tr("外")
                gw_pill = ("class:topbar.ok", f" ● GW:{port_s}({ext_s}) ")
            else:
                gw_pill = ("class:topbar.off", " ○ GW:OFF ")
            left = [
                ("class:topbar.brand", " ✦ agx TUI "),
                ("class:topbar.dim", "│ "),
                ("class:topbar.model", short_model),
                ("class:topbar.dim", " · "),
                ("class:topbar", f"e:{self.effort}"),
                ("class:topbar.dim", " · "),
                ("class:topbar", f"t:{short_think}"),
                ("class:topbar.dim", " · "),
                ("class:topbar.dim", sess_tag),
            ]
            if speed_chip:
                left.extend([("class:topbar.dim", " │ "), (speed_style, speed_chip)])
        else:
            short_model = re.sub(r"\s*\([^)]*\)\s*$", "", model_disp).strip() or model_disp
            if gw["running"] or gw["external_running"]:
                gw_pill = ("class:topbar.ok", f" ● GW:{port_s} ")
            else:
                gw_pill = ("class:topbar.off", " ○ GW ")
            left = [
                ("class:topbar.brand", " ✦ TUI "),
                ("class:topbar.dim", "│ "),
                ("class:topbar.model", short_model),
            ]

        sep: StyleAndTextTuples = [("class:topbar.dim", " │")]
        right_w = _fragments_width(sep) + _fragments_width([gw_pill])
        max_left_w = max(8, cols - right_w)
        clipped_left = _clip_fragments_to_width(left, max_left_w)
        pad = max(0, cols - _fragments_width(clipped_left) - right_w)
        res: StyleAndTextTuples = list(clipped_left)
        if pad > 0:
            res.append(("class:topbar", " " * pad))
        res.extend(sep)
        res.append(gw_pill)
        return res

    def _term_cols(self) -> int:
        try:
            cols = int(self.app.output.get_size().columns)
            return max(40, cols)
        except Exception:  # noqa: BLE001
            return 80

    def _render_gw_panel(self) -> StyleAndTextTuples:
        gw = self._gw_status_info()
        urls = gw["urls"]
        running = gw["running"] or gw["external_running"]
        key_raw = gw.get("api_key") or ""
        if key_raw:
            key_disp = key_raw if self.gw_reveal_key else ga.mask_secret(key_raw, False)
        else:
            key_disp = i18n.tr("(尚未生成，输入 /gw start 或 /gw key 一键生成)")

        mode_tag = (
            i18n.tr("运行中 (内置)")
            if gw["running"]
            else (i18n.tr("运行中 (外部进程)") if gw["external_running"] else i18n.tr("未启动"))
        )
        title_style = "class:gw.title" if running else "class:gw.title.off"
        cols = self._term_cols()
        inner_w = max(24, cols - 2)
        pref: StyleAndTextTuples = [("class:gw.frame", "│ ")]
        cont: StyleAndTextTuples = [("class:gw.frame", "│   ")]

        header_frags: StyleAndTextTuples = [
            ("class:gw.frame", "╭─ "),
            (title_style, i18n.tr(f"Vertex AI 兼容网关 · {mode_tag}")),
            ("class:gw.dim", " " + i18n.tr(f"[请求:{gw['total_requests']} 活跃:{gw['active_requests']} 错误:{gw['error_requests']}] (Ctrl+G 收起)")),
        ]
        lines: list[StyleAndTextTuples] = [_clip_fragments_to_width(header_frags, cols)]

        body_rows: list[StyleAndTextTuples] = [
            [
                ("class:gw.label", "Base URL: "),
                ("class:gw.url", urls["base_url"]),
                ("class:gw.dim", "  │  "),
                ("class:gw.label", "API Key: "),
                ("class:gw.key", key_disp),
            ],
            [
                ("class:gw.label", i18n.tr("Vertex 端点: ")),
                ("class:gw.url", f"{urls['vertex_project_base']}/publishers/google/models/{{model}}:streamGenerateContent?alt=sse"),
            ],
            [
                ("class:gw.dim", i18n.tr("快捷操作: /gw start [端口] · /gw stop · /gw key · /gw rotate · /gw snippet · /gw copy")),
            ],
        ]
        recent = gw.get("recent_logs") or []
        if recent:
            for item in recent[-3:]:
                st = int(item.get("status", 200))
                st_cls = "class:gw.ok" if st < 400 else "class:gw.err"
                mdl = f" [{item['model']}]" if item.get("model") else ""
                body_rows.append([
                    ("class:gw.dim", f"{item.get('time', '')} {item.get('method', '')} {item.get('path', '')}{mdl} -> "),
                    (st_cls, str(st)),
                    ("class:gw.dim", f" ({item.get('elapsed', 0):.2f}s)"),
                ])

        for row in body_rows:
            lines.extend(_wrap_styled_fragments(row, cols, first_prefix=pref, cont_prefix=cont))

        lines.append([("class:gw.frame", "╰" + "─" * max(20, inner_w))])

        out: StyleAndTextTuples = []
        for idx, row in enumerate(lines):
            out.extend(row)
            if idx < len(lines) - 1:
                out.append(("", "\n"))
        return out

    def _render_picker_panel(self) -> StyleAndTextTuples:
        """渲染交互选择面板（支持 151 多题选择问卷 / 154 操作确认卡 / Elicitations 推荐选项）。"""
        if not self.picker.active or not self.picker.prompt:
            return []
        cols = self._term_cols()
        inner_w = max(24, cols - 2)
        p = self.picker.prompt
        kind = self.picker.kind()
        is_warn = kind == "action_card"
        f_cls = "class:picker.frame.warn" if is_warn else "class:picker.frame"
        t_cls = "class:picker.title.warn" if is_warn else "class:picker.title"
        pref: StyleAndTextTuples = [(f_cls, "│ ")]
        cont: StyleAndTextTuples = [(f_cls, "│   ")]

        body_rows: list[StyleAndTextTuples] = []
        if kind == "conversation_picker":
            opts = self.picker.current_options()
            total_all = len(p.get("conversations") or [])
            max_rows = 10
            self.picker._sync_window(len(opts), max_rows=max_rows)
            start = self.picker.scroll_offset
            end = min(len(opts), start + max_rows)
            filt_tag = (" · " + i18n.tr(f"搜索: {self.picker.filter_text}")) if self.picker.filter_text else ""
            matched_count = sum(1 for o in opts if not o.get("is_load_more"))
            header_title = i18n.tr(f"选择 Gemini 网页历史会话 ({matched_count}/{total_all} 条{filt_tag})")
            if not opts:
                body_rows.append([("class:warn", i18n.tr("未匹配到历史会话（按 Esc 清空过滤词，或改换关键词）"))])
            else:
                if start > 0:
                    body_rows.append([("class:picker.dim", "  " + i18n.tr(f"↑ 上方还有 {start} 条…"))])
                for idx in range(start, end):
                    opt = opts[idx]
                    focused = idx == self.picker.opt_idx
                    pointer = "▸ " if focused else "  "
                    if opt.get("is_load_more"):
                        st = "class:picker.opt.selected" if focused else "class:model"
                        body_rows.append([(st, f"{pointer}⟳ {opt['label']}")])
                    else:
                        pin_tag = (" " + i18n.tr("[置顶]")) if opt.get("pinned") else ""
                        cid_s = str(opt.get("value") or "")
                        st = "class:picker.opt.selected" if focused else "class:picker.opt"
                        row_f: StyleAndTextTuples = [(st, f"{pointer}{idx + 1:2d}. {opt['label']}{pin_tag} ")]
                        row_f.append(("class:picker.dim", f"({cid_s})"))
                        body_rows.append(row_f)
                if end < len(opts):
                    body_rows.append([("class:picker.dim", "  " + i18n.tr(f"↓ 下方还有 {len(opts) - end} 条…"))])
            body_rows.append([("class:picker.dim", i18n.tr("↑/↓ 选择 · 直接在下方打字实时搜索标题 · Enter 加载并续聊 · Esc 清空/关闭"))])
        elif kind == "questionnaire":
            qs = p.get("questions") or []
            q = self.picker.current_question() or {}
            answered_cnt = len(self.picker.answers)
            mode_tag = i18n.tr("多选·空格勾选") if q.get("multi") else i18n.tr("单选")
            header_title = i18n.tr(f"交互选择 · 问题 {self.picker.q_idx + 1}/{len(qs)} ({mode_tag} · 已答 {answered_cnt}/{len(qs)})")
            body_rows.append([("class:picker.question", f"Q{self.picker.q_idx + 1}. {q.get('question', '')}")])
            if self.picker.q_idx in self.picker.answers:
                ans_val = str(self.picker.answers[self.picker.q_idx])
                body_rows.append([("class:picker.done", i18n.tr("已选: __AGX_ANS__").replace("__AGX_ANS__", ans_val))])
            opts = self.picker.current_options()
            picked_set = self.picker.multi_selected.get(self.picker.q_idx) or set()
            for idx, opt in enumerate(opts):
                focused = idx == self.picker.opt_idx
                pointer = "▸ " if focused else "  "
                if q.get("multi") and not opt.get("is_custom"):
                    box = "[✓] " if idx in picked_set else "[ ] "
                else:
                    box = f"[{idx + 1}] " if not opt.get("is_custom") else "[0] "
                st = "class:picker.opt.selected" if focused else "class:picker.opt"
                body_rows.append([(st, f"{pointer}{box}{opt.get('label', '')}")])
            hint = i18n.tr("↑/↓ 选择 · Enter 确认 · ←/→/Tab 切题 · 1-9 快选 · Esc 收起")
            if self.picker.editing_custom:
                hint = i18n.tr("正在下方输入本题自定义回答：按 Enter 确认本题 · Esc 返回选项")
            body_rows.append([("class:picker.dim", hint)])
        elif kind == "action_card":
            raw_card_t = str(p.get("title") or "")
            card_t = raw_card_t if raw_card_t else i18n.tr("操作确认")
            header_title = i18n.tr("⚠ 操作确认卡片 · __AGX_CARD_T__").replace("__AGX_CARD_T__", card_t)
            if p.get("warning"):
                body_rows.append([("class:error", str(p["warning"]))])
            for d in (p.get("details") or [])[:2]:
                d_lbl = str(d.get("label") or "") or i18n.tr("详情")
                body_rows.append([("class:picker.question", f"[{d_lbl}]")])
                d_lines = str(d.get("content") or "").splitlines()
                for ln in d_lines[:8]:
                    body_rows.append([("class:code", ln)])
                if len(d_lines) > 8:
                    body_rows.append([("class:picker.dim", i18n.tr(f"... (完整命令共 {len(d_lines)} 行，上方对话区可滚动查看全部)"))])
            if p.get("footnote"):
                body_rows.append([("class:picker.dim", str(p["footnote"]))])
            opts = self.picker.current_options()
            for idx, opt in enumerate(opts):
                focused = idx == self.picker.opt_idx
                pointer = "▸ " if focused else "  "
                if focused:
                    st = "class:picker.opt.danger" if opt.get("role") == "secondary" else "class:picker.opt.selected"
                else:
                    st = "class:picker.opt"
                body_rows.append([(st, f"{pointer}[{idx + 1}] {opt.get('label', '')}")])
            body_rows.append([("class:picker.dim", i18n.tr("请审阅操作详情后按 ↑/↓ 选择 · Enter 发送决定 · Esc 取消"))])
        else:
            raw_msg = str(p.get("message") or "")
            msg_disp = raw_msg if raw_msg else i18n.tr("选择一项继续")
            header_title = i18n.tr("推荐后续方向 · __AGX_ELIC_M__").replace("__AGX_ELIC_M__", msg_disp)
            opts = self.picker.current_options()
            for idx, opt in enumerate(opts):
                focused = idx == self.picker.opt_idx
                pointer = "▸ " if focused else "  "
                st = "class:picker.opt.selected" if focused else "class:picker.opt"
                body_rows.append([(st, f"{pointer}[{idx + 1}] {opt.get('label', '')}")])
            body_rows.append([("class:picker.dim", i18n.tr("↑/↓ 或 1-9 选择 · Enter 直接发送 · Esc 收起"))])

        header_frags: StyleAndTextTuples = [
            (f_cls, "╭─ "),
            (t_cls, header_title),
            (f_cls, " "),
        ]
        lines: list[StyleAndTextTuples] = [_clip_fragments_to_width(header_frags, cols)]
        for row in body_rows:
            lines.extend(_wrap_styled_fragments(row, cols, first_prefix=pref, cont_prefix=cont))
        lines.append([(f_cls, "╰" + "─" * max(20, inner_w))])

        out: StyleAndTextTuples = []
        for idx, row in enumerate(lines):
            out.extend(row)
            if idx < len(lines) - 1:
                out.append(("", "\n"))
        return out

    def _render_scroll_hint(self) -> StyleAndTextTuples:
        total_lines = max(1, self.transcript_control.last_line_count)
        max_sc = max(1, self.transcript_control.max_scroll())
        cur_sc = max(0, min(self.transcript_control.scroll_offset, max_sc))
        pct = int(round((cur_sc / max_sc) * 100))
        top_line = cur_sc + 1
        bot_line = min(total_lines, cur_sc + self.transcript_control.last_height)
        hint_s = i18n.tr(
            f"↑ 历史回看 ({pct}% · 行 {top_line}-{bot_line}/{total_lines}) · 触控板/↑↓ 滚动 · PgUp/PgDn 快翻 · End 回到底部"
        )
        return [("class:scroll.hint", f" {hint_s} ")]

    def _render_composer_top(self) -> StyleAndTextTuples:
        cols = self._term_cols()
        if self.picker.active and self.picker.kind() == "conversation_picker":
            lead = [
                ("class:picker.frame", "╭─ "),
                ("class:picker.title", i18n.tr("⌕ 输入关键字过滤网页历史会话")),
                ("class:picker.frame", f" {i18n.tr('(↑/↓ 选择 · Enter 接续 · Esc 关闭)')} "),
            ]
            lead = _clip_fragments_to_width(lead, max(16, cols - 2))
            rem = max(0, cols - _fragments_width(lead) - 1)
            if rem > 0:
                lead.append(("class:picker.frame", "─" * rem))
            return lead
        if self.picker.active and self.picker.editing_custom:
            q_num = self.picker.q_idx + 1
            lead = [
                ("class:picker.frame", "╭─ "),
                ("class:picker.title", i18n.tr(f"✎ 输入问题 {q_num} 的自定义回答")),
                ("class:picker.frame", f" {i18n.tr('(Enter 确认 · Esc 返回选项)')} "),
            ]
            lead = _clip_fragments_to_width(lead, max(16, cols - 2))
            rem = max(0, cols - _fragments_width(lead) - 1)
            if rem > 0:
                lead.append(("class:picker.frame", "─" * rem))
            return lead
        if self.is_streaming:
            glyph = SPINNER_FRAMES[self.spinner_idx % len(SPINNER_FRAMES)]
            act = self.active_turn or {}
            t_start = float(act.get("started_at") or time.monotonic())
            elapsed_s = max(0.0, time.monotonic() - t_start)
            tr = act.get("speed_tracker")
            live_info = ""
            if tr is not None:
                ls = tr.snapshot(finished=False)
                l_tps = float(ls.get("live_tokens_per_sec") or 0.0)
                p_tps = float(ls.get("peak_tokens_per_sec") or 0.0)
                o_tok = int(ls.get("output_tokens_est") or 0)
                if l_tps > 0:
                    pk_s = (" · " + i18n.tr(f"峰值 {p_tps:.0f}")) if p_tps > l_tps * 1.08 else ""
                    live_info = i18n.tr(
                        f"解码 {l_tps:.1f} t/s{pk_s} · 已出 {ga.format_token_count_short(o_tok)} tok ({int(elapsed_s)}s)"
                    )
                elif o_tok > 0:
                    live_info = i18n.tr(f"已出 {ga.format_token_count_short(o_tok)} tok ({int(elapsed_s)}s)")
            if live_info:
                stop_hint = i18n.tr("按 Esc 或 Ctrl+C 中断") if cols >= 80 else i18n.tr("Esc 中断")
                msg = f"{glyph} {live_info} · {stop_hint}"
            else:
                think_body = (
                    i18n.tr(
                        f"思考中 ({int(elapsed_s)}s)... 按 Esc 或 Ctrl+C 中断 (活跃思考自动续期 · 空闲上限 {self.timeout}s)"
                    )
                    if cols >= 84
                    else i18n.tr(f"思考中 ({int(elapsed_s)}s)... Esc/Ctrl+C 中断")
                )
                msg = f"{glyph} {think_body}"
            lead: StyleAndTextTuples = [
                ("class:composer.border.busy", "╭─ "),
                ("class:composer.title.busy", msg),
                ("class:composer.border.busy", " "),
            ]
            lead = _clip_fragments_to_width(lead, max(16, cols - 2))
            rem = max(0, cols - _fragments_width(lead) - 1)
            if rem > 0:
                lead.append(("class:composer.border.busy", "─" * rem))
            return lead
        if cols >= 72:
            lead = [
                ("class:composer.border", "╭─ "),
                ("class:composer.title", i18n.tr("❯ 提问或输入 / 命令")),
                ("class:composer.border", f"  {i18n.tr('(Enter 发送 · Ctrl+J 换行 · / 补全)')} "),
            ]
        else:
            lead = [
                ("class:composer.border", "╭─ "),
                ("class:composer.title", i18n.tr("❯ 提问 / 命令")),
                ("class:composer.border", " "),
            ]
        lead = _clip_fragments_to_width(lead, max(16, cols - 2))
        rem = max(0, cols - _fragments_width(lead) - 1)
        if rem > 0:
            lead.append(("class:composer.border", "─" * rem))
        return lead

    def _render_composer_bottom(self) -> StyleAndTextTuples:
        cols = self._term_cols()
        style = "class:composer.border.busy" if self.is_streaming else "class:composer.border"
        return [(style, "╰" + "─" * max(20, cols - 2))]

    def _render_footer(self) -> StyleAndTextTuples:
        cols = self._term_cols()
        now = time.monotonic()
        if self.footer_flash and now < self.footer_flash_until:
            flash_s = i18n.tr(self.footer_flash)
            raw: StyleAndTextTuples = [
                ("class:footer.notice", f" ✦ {flash_s}  "),
                ("class:footer", i18n.tr("│ Shift+Tab effort · Ctrl+O 思考 · Ctrl+G Vertex网关 · /help")),
            ]
            return _clip_fragments_to_width(raw, cols)
        mouse_tag = i18n.tr("滚轮捕获:开(⌥拖选)") if self.mouse_enabled else i18n.tr("触控板滚动+划选复制:开")
        if cols >= 92:
            raw = [
                ("class:footer.key", " Shift+Tab"),
                ("class:footer", " effort · "),
                ("class:footer.key", "Ctrl+O"),
                ("class:footer", f" {i18n.tr('思考')} · "),
                ("class:footer.key", "Ctrl+P"),
                ("class:footer", f" {i18n.tr('选择面板')} · "),
                ("class:footer.key", "Ctrl+G"),
                ("class:footer", f" {i18n.tr('网关')} · "),
                ("class:footer.key", i18n.tr("滚轮/↑↓")),
                ("class:footer", f" {i18n.tr('滚历史')} · "),
                ("class:footer.key", "⌥↑↓"),
                ("class:footer", f" {i18n.tr('翻输入')} · {mouse_tag}"),
            ]
        else:
            raw = [
                ("class:footer.key", " S-Tab"),
                ("class:footer", f" {i18n.tr('强度')} · "),
                ("class:footer.key", "^O"),
                ("class:footer", f" {i18n.tr('思考')} · "),
                ("class:footer.key", "^G"),
                ("class:footer", f" {i18n.tr('网关')} · "),
                ("class:footer.key", "^C"),
                ("class:footer", f" {i18n.tr('退出')} · {mouse_tag}"),
            ]
        return _clip_fragments_to_width(raw, cols)

    def _build_layout(self) -> Layout:
        topbar = Window(
            content=FormattedTextControl(self._render_topbar),
            height=1,
            style="class:topbar",
            dont_extend_height=True,
        )
        gw_dock = ConditionalContainer(
            content=Window(
                content=FormattedTextControl(self._render_gw_panel),
                dont_extend_height=True,
                wrap_lines=False,
            ),
            filter=Condition(lambda: self.gw_panel_open),
        )
        scroll_banner = ConditionalContainer(
            content=Window(
                content=FormattedTextControl(self._render_scroll_hint),
                height=1,
                dont_extend_height=True,
            ),
            filter=Condition(lambda: not self.transcript_control.auto_follow),
        )
        picker_dock = ConditionalContainer(
            content=Window(
                content=FormattedTextControl(self._render_picker_panel),
                dont_extend_height=True,
                wrap_lines=False,
            ),
            filter=Condition(lambda: self.picker.active),
        )
        composer_top = Window(
            content=FormattedTextControl(self._render_composer_top),
            height=1,
            dont_extend_height=True,
        )
        composer_input = VSplit([
            Window(
                content=FormattedTextControl(lambda: [("class:composer.prompt", "│ ❯ ")]),
                width=4,
                dont_extend_width=True,
            ),
            Window(
                content=BufferControl(buffer=self.composer_buffer),
                height=Dimension(min=1, max=6),
                wrap_lines=True,
            ),
        ])
        composer_bottom = Window(
            content=FormattedTextControl(self._render_composer_bottom),
            height=1,
            dont_extend_height=True,
        )
        footer = Window(
            content=FormattedTextControl(self._render_footer),
            height=1,
            style="class:footer",
            dont_extend_height=True,
        )

        body = HSplit([
            topbar,
            gw_dock,
            self.transcript_window,
            scroll_banner,
            picker_dock,
            composer_top,
            composer_input,
            composer_bottom,
            footer,
        ])

        root = FloatContainer(
            content=body,
            floats=[
                Float(
                    xcursor=True,
                    ycursor=True,
                    content=CompletionsMenu(max_height=10, scroll_offset=1),
                )
            ],
        )
        return Layout(root, focused_element=self.composer_buffer)

    def build_transcript_lines(self, width: int) -> list[StyleAndTextTuples]:
        """将全部结构化条目渲染为按 width 精确折行后的 styled lines。"""
        out: list[StyleAndTextTuples] = []
        for entry in self.entries:
            kind = entry.get("kind")
            if kind == "welcome":
                sess_desc = i18n.tr(f"续聊 {self.conv_id}") if self.conv_id else i18n.tr("新会话")
                gw = self._gw_status_info()
                gw_desc = (
                    i18n.tr(f"运行中 ({gw['urls']['base_url']})")
                    if (gw["running"] or gw["external_running"])
                    else i18n.tr("未启动（输入 /gw start 或按 Ctrl+G）")
                )
                rows: list[StyleAndTextTuples] = [
                    [
                        ("class:accent", "✦ "),
                        ("class:text", f"{i18n.tr('当前模型:')} "),
                        ("class:model", self.current_model_display()),
                        ("class:text", "   effort: "),
                        ("class:model", self.effort),
                        ("class:text", "   thinking: "),
                        ("class:model", self.thinking_mode),
                    ],
                    [
                        ("class:meta", f"◎ {i18n.tr('会话状态:')} "),
                        ("class:meta", f"{sess_desc}   {i18n.tr('通道:')} {self.mode}   {i18n.tr('排版:')} {self.markdown_mode}"),
                    ],
                    [
                        ("class:ok" if (gw["running"] or gw["external_running"]) else "class:meta", f"◈ {i18n.tr('Vertex 网关:')} "),
                        ("class:gw.url" if (gw["running"] or gw["external_running"]) else "class:meta", gw_desc),
                    ],
                    [
                        ("class:meta", i18n.tr("/help 帮助 · /m 换模型 · /e 强度 · /gw start 启Vertex网关 · /key 查Key · /exit 退出")),
                    ],
                ]
                out.extend(_render_rounded_box(i18n.tr("✦ Gemini Agent TUI"), rows, width))
                out.append([])
                continue

            if kind == "user":
                pref: StyleAndTextTuples = [("class:user.prompt", "❯ ")]
                cont: StyleAndTextTuples = [("class:user.prompt", "  ")]
                out.extend(_wrap_styled_fragments([("class:user.text", str(entry.get("text", "")))], width, first_prefix=pref, cont_prefix=cont))
                out.append([])
                continue

            if kind == "notice":
                lvl = entry.get("level", "info")
                t_style = {"ok": "class:ok", "warn": "class:warn", "error": "class:error"}.get(lvl, "class:model")
                raw_nt = str(entry.get("title") or "")
                title = raw_nt if entry.get("raw_title") else i18n.tr(raw_nt)
                if title:
                    out.extend(
                        _wrap_styled_fragments(
                            [(t_style, title)],
                            width,
                            first_prefix=[(t_style, "▸ ")],
                            cont_prefix=[(t_style, "  ")],
                        )
                    )
                for ln in entry.get("lines") or []:
                    if isinstance(ln, list):
                        loc_frags: StyleAndTextTuples = [
                            (st_c, i18n.tr(str(tx_c)) if st_c == "class:meta" else str(tx_c))
                            for st_c, tx_c in ln
                        ]
                        out.extend(_wrap_styled_fragments(loc_frags, width, first_prefix=[("class:text", "  ")], cont_prefix=[("class:text", "  ")]))
                    else:
                        out.extend(_wrap_styled_fragments([("class:text", i18n.tr(str(ln)))], width, first_prefix=[("class:text", "  ")], cont_prefix=[("class:text", "  ")]))
                out.append([])
                continue

            if kind == "turn":
                self._render_turn_entry(entry, width, out)
                continue

        if not out:
            out.append([])
        return out

    def _render_turn_entry(self, turn: dict[str, Any], width: int, out: list[StyleAndTextTuples]) -> None:
        state_flag = str(turn.get("state") or "done")
        raw_model_lbl = str(turn.get("actual_model") or turn.get("model_display") or "Gemini")
        is_hist_lbl = raw_model_lbl.startswith("历史记录 #")
        model_lbl = i18n.tr(raw_model_lbl) if is_hist_lbl else raw_model_lbl
        effort_lbl = str(turn.get("effort") or "auto")
        statuses: list[str] = list(turn.get("statuses") or [])
        thoughts: list[str] = list(turn.get("thoughts") or [])
        headers: list[str] = list(turn.get("thought_headers") or [])
        raw_text: str = str(turn.get("text") or "")
        md_mode = str(turn.get("markdown_mode") or self.markdown_mode)
        if md_mode == "raw":
            text = raw_text
        elif turn.get("display_text") is not None:
            text = str(turn.get("display_text") or "")
        else:
            text, _ = isup.extract_prompts_from_text(raw_text)
        interactive_prompts: list[dict[str, Any]] = list(turn.get("interactive_prompts") or [])
        errors: list[str] = list(turn.get("errors") or [])

        for st in statuses:
            out.extend(
                _wrap_styled_fragments(
                    [("class:status", st)],
                    width,
                    first_prefix=[("class:status", "  ⚙ ")],
                    cont_prefix=[("class:status", "    ")],
                )
            )

        # 思考过程实时按当前 thinking_mode 动态渲染（Ctrl+O 立即刷新全部历史！）
        t_elapsed = turn.get("thought_elapsed")
        if t_elapsed is None and turn.get("thought_started_at") is not None:
            t_elapsed = max(0.0, time.monotonic() - float(turn["thought_started_at"]))
        elif t_elapsed is None:
            t_elapsed = float(turn.get("elapsed") or 0.0)

        if self.thinking_mode == "expanded" and thoughts:
            out.extend(
                _wrap_styled_fragments(
                    [("class:thought.header", f"Thinking ({model_lbl} · {effort_lbl})")],
                    width,
                    first_prefix=[("class:accent", "∴ ")],
                    cont_prefix=[("class:thought.header", "  ")],
                )
            )
            rail: StyleAndTextTuples = [("class:thought.rail", "  │ ")]
            for item in thoughts:
                for subline in str(item).splitlines():
                    out.extend(_wrap_styled_fragments([("class:thought.body", subline)], width, first_prefix=rail, cont_prefix=rail))
            if state_flag != "streaming" or text:
                out.extend(_wrap_styled_fragments([("class:thought.rail", f"  └─ Thought for {t_elapsed:.1f}s")], width))
            out.append([])
        elif self.thinking_mode == "compact" and (thoughts or headers):
            expand_lbl = i18n.tr("Ctrl+O 展开")
            if state_flag == "streaming" and not text:
                glyph = SPINNER_FRAMES[self.spinner_idx % len(SPINNER_FRAMES)]
                latest = headers[-1] if headers else str(thoughts[-1]).splitlines()[0][:42]
                out.extend(
                    _wrap_styled_fragments(
                        [("class:thought.body", f"Thinking: {latest}… ({t_elapsed:.1f}s · {expand_lbl})")],
                        width,
                        first_prefix=[("class:accent", f"  {glyph} ")],
                        cont_prefix=[("class:thought.body", "    ")],
                    )
                )
            else:
                steps_tail = " → ".join(headers[-3:]) if headers else ""
                detail = f" ({steps_tail} · {expand_lbl})" if steps_tail else f" ({i18n.tr('Ctrl+O 展开思考')})"
                out.extend(
                    _wrap_styled_fragments(
                        [("class:thought.body", f"Thought for {t_elapsed:.1f}s{detail}")],
                        width,
                        first_prefix=[("class:accent", "  ∴ ")],
                        cont_prefix=[("class:thought.body", "    ")],
                    )
                )
                out.append([])

        if state_flag == "streaming" and not text and not (self.thinking_mode == "compact" and (thoughts or headers)):
            glyph = SPINNER_FRAMES[self.spinner_idx % len(SPINNER_FRAMES)]
            elapsed_now = max(0.0, time.monotonic() - float(turn.get("started_at") or time.monotonic()))
            label = "Working…" if self.thinking_mode == "off" else "Thinking…"
            stop_lbl = i18n.tr("Esc/Ctrl+C 中断")
            out.extend(
                _wrap_styled_fragments(
                    [("class:thought.body", f"{label} ({elapsed_now:.1f}s · {stop_lbl})")],
                    width,
                    first_prefix=[("class:accent", f"  {glyph} ")],
                    cont_prefix=[("class:thought.body", "    ")],
                )
            )

        if text:
            out.extend(
                _wrap_styled_fragments(
                    [("class:model", model_lbl)],
                    width,
                    first_prefix=[("class:accent", "✦ ")],
                    cont_prefix=[("class:model", "  ")],
                )
            )
            out.extend(
                _render_answer_text_lines(
                    text,
                    width,
                    markdown_mode=md_mode,
                    prompt=str(turn.get("prompt") or ""),
                )
            )

        if interactive_prompts:
            self._render_turn_interactive_cards(interactive_prompts, width, out)

        if errors:
            out.append([("class:error", f"  {i18n.tr('服务端错误:')}")])
            for err_msg in errors:
                out.extend(
                    _wrap_styled_fragments(
                        [("class:error", err_msg)],
                        width,
                        first_prefix=[("class:error", "  • ")],
                        cont_prefix=[("class:error", "    ")],
                    )
                )

        if state_flag != "streaming":
            elapsed = float(turn.get("elapsed") or 0.0)
            cid = str(turn.get("conversation_id") or "")
            tel_badges = ga.format_telemetry_badges(turn.get("telemetry"))
            foot_parts = [model_lbl, effort_lbl, *tel_badges]
            if elapsed > 0.0 or not is_hist_lbl:
                foot_parts.append(f"{elapsed:.1f}s")
            if cid:
                foot_parts.append(cid)
            if state_flag == "done":
                mark = ("class:ok", "  ✓ ")
            elif state_flag == "cancelled":
                mark = ("class:warn", f"  ⊘ {i18n.tr('已中断')} · ")
            else:
                mark = ("class:error", "  ✗ ")
            out.extend(
                _wrap_styled_fragments(
                    [("class:meta", " · ".join(foot_parts))],
                    width,
                    first_prefix=[mark],
                    cont_prefix=[("class:meta", "    ")],
                )
            )
            out.append([])

    def _render_turn_interactive_cards(
        self,
        prompts: list[dict[str, Any]],
        width: int,
        out: list[StyleAndTextTuples],
    ) -> None:
        """在对话历史视口内渲染 151 选择问卷、154 操作确认卡与推荐选项卡片。"""
        for p in prompts:
            kind = p.get("kind")
            if kind == "questionnaire":
                qs = p.get("questions") or []
                rows: list[StyleAndTextTuples] = []
                for qi, q in enumerate(qs, 1):
                    m_tag = f" {i18n.tr('[多选]')}" if q.get("multi") else f" {i18n.tr('[单选]')}"
                    rows.append([("class:picker.question", f"Q{qi}. {q.get('question', '')}"), ("class:meta", m_tag)])
                    for oi, opt in enumerate(q.get("options") or [], 1):
                        rows.append([("class:model", f"  [{oi}] "), ("class:text", str(opt.get("label", "")))])
                rows.append([("class:meta", i18n.tr("按 Ctrl+P 或输入 /pick 打开交互选择面板作答"))])
                out.extend(
                    _render_rounded_box(
                        i18n.tr(f"❖ 交互选择（{len(qs)} 个问题）"),
                        rows,
                        width,
                        border_style="class:picker.frame",
                        title_style="class:picker.title",
                    )
                )
                out.append([])
            elif kind == "action_card":
                rows = []
                if p.get("warning"):
                    rows.append([("class:error", str(p["warning"]))])
                for d in p.get("details") or []:
                    d_lbl = str(d.get("label") or "") or i18n.tr("详情")
                    rows.append([("class:picker.question", f"[{d_lbl}]")])
                    for ln in str(d.get("content") or "").splitlines()[:24]:
                        rows.append([("class:code", ln)])
                    total_ln = len(str(d.get("content") or "").splitlines())
                    if total_ln > 24:
                        rows.append([("class:meta", i18n.tr(f"... (共 {total_ln} 行)"))])
                if p.get("footnote"):
                    rows.append([("class:meta", str(p["footnote"]))])
                btn_lbls = "   ".join(f"[{i}] {o.get('label', '')}" for i, o in enumerate(p.get("options") or [], 1))
                rows.append([("class:warn", i18n.tr("可选操作: __AGX_BTNS__  (Ctrl+P 或 /pick 选择)").replace("__AGX_BTNS__", btn_lbls))])
                raw_ct = str(p.get("title") or "")
                card_t = raw_ct if raw_ct else i18n.tr("操作确认")
                out.extend(
                    _render_rounded_box(
                        i18n.tr("⚠ 操作确认 · __AGX_CT__").replace("__AGX_CT__", card_t),
                        rows,
                        width,
                        border_style="class:picker.frame.warn",
                        title_style="class:picker.title.warn",
                    )
                )
                out.append([])
            elif kind == "elicitations":
                rows = []
                if p.get("message"):
                    rows.append([("class:text", str(p["message"]))])
                for oi, opt in enumerate(p.get("options") or [], 1):
                    rows.append([("class:model", f"[{oi}] "), ("class:text", str(opt.get("label", "")))])
                rows.append([("class:meta", i18n.tr("按 Ctrl+P 或输入 /pick [编号] 快速发送"))])
                out.extend(
                    _render_rounded_box(
                        i18n.tr("✦ 推荐后续方向"),
                        rows,
                        width,
                        border_style="class:border",
                        title_style="class:model",
                    )
                )
                out.append([])

    def _build_key_bindings(self) -> KeyBindings:
        kb = KeyBindings()

        @kb.add("s-tab")
        def _shift_tab(_event: Any) -> None:
            self._cycle_effort()

        @kb.add("c-o")
        def _ctrl_o(_event: Any) -> None:
            self._cycle_thinking()

        picker_nav = Condition(lambda: self.picker.active and not self.picker.editing_custom and not self.composer_buffer.text)
        picker_custom = Condition(lambda: self.picker.active and self.picker.editing_custom)

        @kb.add("c-p")
        def _ctrl_p(_event: Any) -> None:
            if self.picker.active:
                self.picker.close()
                self.invalidate()
                return
            primary = isup.pick_primary_prompt(self.latest_prompts)
            if primary is None:
                self.flash("当前轮次没有可选择的交互卡片或推荐选项")
                return
            self.picker.open(primary)
            self.invalidate()

        @kb.add("left", filter=picker_nav)
        def _picker_left(_event: Any) -> None:
            self.picker.move_question(-1)
            self.invalidate()

        @kb.add("right", filter=picker_nav)
        def _picker_right(_event: Any) -> None:
            self.picker.move_question(1)
            self.invalidate()

        @kb.add(" ", filter=picker_nav)
        def _picker_space(_event: Any) -> None:
            self.picker.toggle_multi()
            self.invalidate()

        for _d in "123456789":
            def _make_digit_handler(d_val: int) -> Any:
                def _handler(_event: Any) -> None:
                    if self.picker.select_digit(d_val):
                        self.invalidate()
                return _handler
            kb.add(_d, filter=picker_nav)(_make_digit_handler(int(_d)))

        @kb.add("0", filter=picker_nav)
        def _picker_zero(_event: Any) -> None:
            opts = self.picker.current_options()
            for idx, opt in enumerate(opts):
                if opt.get("is_custom"):
                    self.picker.opt_idx = idx
                    self.invalidate()
                    return

        @kb.add("c-g")
        def _ctrl_g(_event: Any) -> None:
            self.gw_panel_open = not self.gw_panel_open
            if self.gw_panel_open:
                vg.ensure_gateway_config()
                if self._loop is not None and self._loop.is_running() and not self.gw_controller.is_running:
                    self._loop.create_task(self._probe_external_gateway())
            self.invalidate()

        @kb.add("c-l")
        def _ctrl_l(_event: Any) -> None:
            self.entries = [{"kind": "welcome"}]
            self.transcript_control.scroll_to_top()
            self.flash("已清空视口（当前会话上下文保持不变）")
            self.touch()

        @kb.add("pageup")
        def _page_up(_event: Any) -> None:
            step = max(4, self.transcript_control.last_height // 2)
            self.transcript_control.scroll_by(-step)
            self.invalidate()

        @kb.add("pagedown")
        def _page_down(_event: Any) -> None:
            step = max(4, self.transcript_control.last_height // 2)
            self.transcript_control.scroll_by(step)
            self.invalidate()

        def _next_scroll_step() -> int:
            now = time.monotonic()
            dt = now - self._last_scroll_ev_ts
            self._last_scroll_ev_ts = now
            if dt < 0.018:
                return 4
            if dt < 0.048:
                return 3
            return 2

        @kb.add("s-up")
        def _scroll_up(_event: Any) -> None:
            self.transcript_control.scroll_by(-3)
            self.invalidate()

        @kb.add("s-down")
        def _scroll_down(_event: Any) -> None:
            self.transcript_control.scroll_by(3)
            self.invalidate()

        @kb.add("escape", "up")
        def _history_prev(event: Any) -> None:
            event.current_buffer.history_backward()

        @kb.add("escape", "down")
        def _history_next(event: Any) -> None:
            event.current_buffer.history_forward()

        @kb.add("home", filter=Condition(lambda: not self.composer_buffer.text))
        def _scroll_home(_event: Any) -> None:
            self.transcript_control.scroll_to_top()
            self.invalidate()

        @kb.add("end", filter=Condition(lambda: not self.composer_buffer.text))
        def _scroll_end(_event: Any) -> None:
            self.transcript_control.scroll_to_bottom()
            self.invalidate()

        @kb.add("tab")
        def _on_tab(event: Any) -> None:
            if self.picker.active and not self.picker.editing_custom:
                self.picker.move_question(1)
                self.invalidate()
                return
            buf = event.current_buffer
            if buf.complete_state:
                buf.complete_next()
            elif buf.text.lstrip().startswith("/"):
                buf.start_completion(select_first=True)
            else:
                buf.insert_text("  ")

        @kb.add("c-j")
        @kb.add("escape", "enter")
        def _on_newline(event: Any) -> None:
            event.current_buffer.insert_text("\n")

        @kb.add("escape")
        def _on_escape(event: Any) -> None:
            if self.picker.active:
                if self.picker.kind() == "conversation_picker" and event.current_buffer.text:
                    event.current_buffer.reset()
                    self.picker.set_filter("")
                    self.flash("已清空会话过滤词（再按 Esc 关闭选择面板）")
                    self.invalidate()
                    return
                if self.picker.editing_custom:
                    self.picker.editing_custom = False
                    event.current_buffer.reset()
                    self.flash("已退出自定义输入，返回选项列表")
                else:
                    self.picker.close()
                    self.flash("已收起选择面板（按 Ctrl+P 或 /resume 可重新打开）")
                self.invalidate()
                return
            buf = event.current_buffer
            if buf.complete_state:
                buf.cancel_completion()
                return
            if self.is_streaming and self.active_cancel is not None:
                self.active_cancel.set()
                self.flash("正在中断当前生成…")
                return
            if self.gw_panel_open:
                self.gw_panel_open = False
                self.invalidate()

        @kb.add("c-c")
        def _on_ctrl_c(event: Any) -> None:
            if self.is_streaming and self.active_cancel is not None:
                self.active_cancel.set()
                self.flash("已发送中断信号，保留会话上下文")
                return
            buf = event.current_buffer
            if buf.text:
                buf.reset()
                self._last_ctrl_c_ts = 0.0
                self.flash("已清空输入（空输入再按两次 Ctrl+C 或输入 /exit 退出）")
                return
            now = time.monotonic()
            if now - self._last_ctrl_c_ts <= 2.5:
                event.app.exit(result=0)
                return
            self._last_ctrl_c_ts = now
            self.flash("再按一次 Ctrl+C 或输入 /exit 退出 TUI", seconds=2.6)

        @kb.add("c-d")
        def _on_ctrl_d(event: Any) -> None:
            if not self.is_streaming and not event.current_buffer.text:
                event.app.exit(result=0)

        @kb.add("c-q")
        def _on_ctrl_q(event: Any) -> None:
            if self.is_streaming and self.active_cancel is not None:
                self.active_cancel.set()
            event.app.exit(result=0)

        @kb.add("up")
        def _on_up(event: Any) -> None:
            if self.picker.active and (self.picker.kind() == "conversation_picker" or not self.picker.editing_custom):
                self.picker.move_opt(-1)
                self.invalidate()
                return
            buf = event.current_buffer
            if buf.complete_state:
                buf.complete_previous()
                return
            if buf.document.cursor_position_row > 0:
                buf.cursor_up()
                return
            step = _next_scroll_step()
            if self.transcript_control.max_scroll() > 0 and (
                self.transcript_control.auto_follow or self.transcript_control.scroll_offset > 0
            ):
                self.transcript_control.scroll_by(-step)
                self.invalidate()
                return
            if not buf.text:
                buf.history_backward()

        @kb.add("down")
        def _on_down(event: Any) -> None:
            if self.picker.active and (self.picker.kind() == "conversation_picker" or not self.picker.editing_custom):
                self.picker.move_opt(1)
                self.invalidate()
                return
            buf = event.current_buffer
            if buf.complete_state:
                buf.complete_next()
                return
            if buf.document.cursor_position_row < buf.document.line_count - 1:
                buf.cursor_down()
                return
            step = _next_scroll_step()
            if not self.transcript_control.auto_follow and self.transcript_control.max_scroll() > 0:
                self.transcript_control.scroll_by(step)
                self.invalidate()
                return
            if not buf.text:
                buf.history_forward()

        @kb.add("enter")
        def _on_enter(event: Any) -> None:
            buf = event.current_buffer
            if self.picker.active:
                if self.picker.kind() == "conversation_picker":
                    action, payload = self.picker.confirm_current()
                    if action == "resume" and payload:
                        buf.reset()
                        loop = self._loop
                        if loop is not None:
                            self.flash(f"正在加载网页会话 {payload}…")
                            loop.create_task(self._async_load_conversation(payload))
                        self.invalidate()
                        return
                    if action == "load_more" and payload:
                        loop = self._loop
                        if loop is not None:
                            self.flash("正在加载下一页网页历史会话…")
                            loop.create_task(self._async_load_more_conversations(payload))
                        self.invalidate()
                        return
                    return
                if self.picker.editing_custom:
                    custom_val = buf.text.strip()
                    buf.reset()
                    if not custom_val:
                        self.picker.editing_custom = False
                        self.flash("自定义输入为空，已返回选项列表")
                        self.invalidate()
                        return
                    final_payload = self.picker.commit_custom_answer(custom_val)
                    if final_payload is not None:
                        self.picker.close()
                        self._start_chat_turn(final_payload)
                    else:
                        self.flash(f"已记录自定义答案，请继续回答问题 {self.picker.q_idx + 1}")
                    self.invalidate()
                    return
                # 若用户在底部输入框主动键入了命令或自定义文本，优先按常规输入提交并收起选择面板
                if buf.text.strip():
                    self.picker.close()
                else:
                    action, payload = self.picker.confirm_current()
                    if action == "custom":
                        buf.reset()
                        self.flash(f"请在下方输入问题 {self.picker.q_idx + 1} 的自定义回答后按 Enter")
                        self.invalidate()
                        return
                    if action == "send" and payload:
                        self._start_chat_turn(payload)
                        self.invalidate()
                        return
                    if action == "next":
                        self.flash(f"已记录答案，请继续回答问题 {self.picker.q_idx + 1}")
                        self.invalidate()
                        return
                    return
            if buf.complete_state and buf.complete_state.current_completion:
                comp = buf.complete_state.current_completion
                before = buf.document.text_before_cursor
                cur_word = before[len(before) + comp.start_position :] if comp.start_position < 0 else ""
                if cur_word != comp.text:
                    buf.apply_completion(comp)
                    return
                buf.cancel_completion()

            txt = buf.text
            before = buf.document.text_before_cursor
            if before.endswith("\\"):
                buf.delete_before_cursor(1)
                buf.insert_text("\n")
                return
            if txt.count('"""') % 2 == 1:
                buf.insert_text("\n")
                return

            raw_text = buf.text
            cleaned_preview = ga._unwrap_multiline_input(raw_text).strip()
            if not cleaned_preview:
                return
            is_slash_cmd = cleaned_preview.startswith("/") and not cleaned_preview.startswith("//")
            if self.is_streaming and not is_slash_cmd:
                self.flash("上一轮仍在生成中，输入已保留；按 Esc 中断或等待完成后再按 Enter")
                return
            buf.append_to_history()
            buf.reset()
            self.submit_text(raw_text)

        return kb

    def submit_text(self, raw_text: str) -> None:
        """统一入口：处理普通对话文本、// 转义文本或 / 斜杠命令。"""
        cleaned = ga._unwrap_multiline_input(raw_text).strip()
        if not cleaned:
            return
        if cleaned.startswith("//"):
            self._start_chat_turn(cleaned[1:])
            return
        if cleaned.startswith("/"):
            should_continue = self.handle_slash_command(cleaned)
            if not should_continue:
                self.app.exit(result=0)
            return
        self._start_chat_turn(cleaned)

    def _start_chat_turn(self, prompt_text: str) -> None:
        if self.is_streaming:
            self.flash("上一轮仍在生成中，请先按 Esc/Ctrl+C 中断或等待完成")
            return
        self._reload_auth_if_changed()

        display_prompt = prompt_text
        image_files: list[dict[str, Any]] = []
        try:
            prompt_text, attached_files = isup.expand_at_file_references(prompt_text)
            text_files = [x for x in attached_files if x.get("kind") != "image"]
            image_files = [x for x in attached_files if x.get("kind") == "image"]
            if text_files or image_files:
                names = ", ".join(f"{x['ref']} ({x['bytes']}B)" for x in attached_files)
                label = "已附带本地文件/图片" if image_files else "已内联本地文件"
                self.flash(f"{label}: {names}", seconds=5.0)
        except Exception as exc:  # noqa: BLE001
            self.add_notice("读取 @file 附件失败", [str(exc)], level="error")
            return

        self.entries.append({"kind": "user", "text": display_prompt, "time": time.strftime("%H:%M:%S")})
        t_now = time.monotonic()
        turn: dict[str, Any] = {
            "kind": "turn",
            "prompt": prompt_text,
            "model_display": self.current_model_display(),
            "actual_model": "",
            "effort": self.effort,
            "markdown_mode": self.markdown_mode,
            "statuses": [],
            "thoughts": [],
            "thought_headers": [],
            "text": "",
            "errors": [],
            "conversation_id": "",
            "started_at": t_now,
            "speed_tracker": ga.StreamSpeedTracker(t_now),
            "telemetry": None,
            "thought_started_at": None,
            "thought_elapsed": None,
            "elapsed": 0.0,
            "state": "streaming",
        }
        self.entries.append(turn)
        self.active_turn = turn
        self.active_cancel = threading.Event()
        self.is_streaming = True
        self.transcript_control.auto_follow = True
        self.touch()

        loop = self._loop
        if loop is None:
            loop = asyncio.get_event_loop()
            self._loop = loop
        if self._spinner_task is None or self._spinner_task.done():
            self._spinner_task = loop.create_task(self._spinner_loop())
        loop.create_task(self._run_turn_async(prompt_text, turn, self.active_cancel, image_files=image_files))

    async def _spinner_loop(self) -> None:
        try:
            while self.is_streaming:
                self.spinner_idx = (self.spinner_idx + 1) % len(SPINNER_FRAMES)
                self.render_version += 1
                self.invalidate()
                await asyncio.sleep(0.12)
        except asyncio.CancelledError:
            pass

    async def _run_turn_async(
        self,
        prompt_text: str,
        turn: dict[str, Any],
        cancel_event: threading.Event,
        *,
        image_files: list[dict[str, Any]] | None = None,
    ) -> None:
        loop = asyncio.get_running_loop()
        turn_finished = False

        def _merge_thoughts(existing: list[str], incoming: list[str]) -> list[str]:
            if not incoming:
                return existing
            if not existing:
                return list(incoming)
            # 若 incoming 看起来是完整累积列表（长度 >= 已有且包含首条或扩展了首条）
            if len(incoming) >= len(existing) and (
                incoming[0] == existing[0] or incoming[0].startswith(existing[0])
            ):
                return list(incoming)
            merged = list(existing)
            for item_s in incoming:
                if item_s in merged:
                    continue
                if merged and item_s.startswith(merged[-1]):
                    merged[-1] = item_s
                else:
                    merged.append(item_s)
            return merged

        def _apply_frame(snap: dict[str, Any]) -> None:
            if turn_finished:
                return
            tr = turn.get("speed_tracker")
            if tr is not None:
                tr.observe_snapshot(snap)
            changed = False
            if snap.get("modelAttributionName"):
                turn["actual_model"] = str(snap["modelAttributionName"])
                changed = True
            if snap.get("conversationId"):
                turn["conversation_id"] = str(snap["conversationId"])
            for st in snap.get("status_updates") or []:
                if st not in turn["statuses"]:
                    turn["statuses"].append(st)
                    changed = True
            if snap.get("thoughts"):
                if turn["thought_started_at"] is None:
                    turn["thought_started_at"] = time.monotonic()
                merged_thoughts = _merge_thoughts(turn["thoughts"], [str(x) for x in snap["thoughts"] if x])
                if merged_thoughts != turn["thoughts"]:
                    turn["thoughts"] = merged_thoughts
                    changed = True
            if snap.get("thought_headers"):
                for hdr in snap["thought_headers"]:
                    if hdr not in turn["thought_headers"]:
                        turn["thought_headers"].append(hdr)
                        changed = True
            if snap.get("text"):
                new_text = str(snap["text"])
                if len(new_text) >= len(turn["text"]) or snap.get("phase") in ga.TERMINAL_PHASES:
                    if not turn["text"] and turn["thought_started_at"] is not None and turn["thought_elapsed"] is None:
                        turn["thought_elapsed"] = max(0.0, time.monotonic() - float(turn["thought_started_at"]))
                    if new_text != turn["text"]:
                        turn["text"] = new_text
                        changed = True
            if changed:
                self.touch()

        def _on_frame_bg(snap: dict[str, Any], _raw: dict[str, Any]) -> None:
            if not turn_finished and loop.is_running():
                loop.call_soon_threadsafe(_apply_frame, snap)

        def _worker() -> dict[str, Any]:
            return ga.stream_gemini_turn_with_failover(
                prompt_text,
                self.state,
                self.cookie_str,
                model=self.model,
                mode_id=self.mode_id or None,
                effort=self.effort,
                transport=self.mode,
                feature_mode=self.feature_mode,
                routing_variant_id=self.routing_variant_id,
                conversation_id=self.conv_id,
                parent_request_id=self.parent_req_id,
                parent_response_id=self.parent_resp_id,
                timeout=self.timeout,
                allow_unauth=self.allow_unauth,
                persist_conversation=True,
                media_items=image_files or None,
                on_frame=_on_frame_bg,
                cancel_event=cancel_event,
            )

        try:
            result = await asyncio.to_thread(_worker)
        except Exception as exc:  # noqa: BLE001
            result = {
                "ok": False,
                "summary": {},
                "elapsed": max(0.0, time.monotonic() - float(turn["started_at"])),
                "cancelled": cancel_event.is_set(),
                "timed_out": False,
                "stderr_text": str(exc),
                "http_status": "",
            }
        finally:
            turn_finished = True

        summary = result.get("summary") or {}
        if summary.get("modelAttributionName"):
            turn["actual_model"] = str(summary["modelAttributionName"])
        if summary.get("text"):
            turn["text"] = str(summary["text"])
        if summary.get("display_text") is not None:
            turn["display_text"] = str(summary["display_text"])
        prompts_found = list(summary.get("interactive_prompts") or [])
        turn["interactive_prompts"] = prompts_found
        self.latest_prompts = prompts_found
        if summary.get("thoughts"):
            turn["thoughts"] = list(summary["thoughts"])
        if summary.get("thought_headers"):
            turn["thought_headers"] = list(summary["thought_headers"])
        if summary.get("conversationId"):
            turn["conversation_id"] = str(summary["conversationId"])
        if turn["thought_started_at"] is not None and turn["thought_elapsed"] is None:
            turn["thought_elapsed"] = max(0.0, time.monotonic() - float(turn["thought_started_at"]))
        turn["elapsed"] = float(result.get("elapsed") or 0.0)
        tr_done = turn.get("speed_tracker")
        if tr_done is not None and turn.get("text"):
            tr_done.finalize_with_text(str(turn["text"]))
        tel_final = result.get("telemetry") or summary.get("telemetry") or (
            tr_done.snapshot(finished=True) if tr_done is not None else None
        )
        turn["telemetry"] = tel_final
        if isinstance(tel_final, dict) and int(tel_final.get("output_tokens_est") or 0) > 0:
            self.last_telemetry = tel_final

        err_msgs: list[str] = []
        for err in summary.get("errors") or []:
            if isinstance(err, dict):
                code_s = ga.format_error_code(err)
                msg = str(err.get("message") or err)
                hint = ga.error_hint_for_code(code_s)
                err_msgs.append(f"code={code_s} {msg}{hint}")
            else:
                err_msgs.append(str(err))
        if result.get("timed_out"):
            err_msgs.append(i18n.tr(f"流式连接连续 {self.timeout}s 无新帧响应超时（可用 /timeout <秒数> 调大）"))
        if not result.get("ok") and not result.get("cancelled") and not err_msgs:
            detail = str(result.get("stderr_text") or result.get("raw_preview") or f"HTTP {result.get('http_status') or i18n.tr('无')}")
            err_msgs.append(detail[:260])
        turn["errors"] = err_msgs

        if result.get("cancelled"):
            turn["state"] = "cancelled"
        elif result.get("ok"):
            turn["state"] = "done"
        else:
            turn["state"] = "error"

        if not result.get("cancelled") and summary.get("conversationId"):
            self.conv_id = str(summary["conversationId"])
            if summary.get("requestId"):
                self.parent_req_id = str(summary["requestId"])
            if summary.get("responseId"):
                self.parent_resp_id = str(summary["responseId"])

        self.turns_history.append({
            "index": len(self.turns_history) + 1,
            "prompt": prompt_text,
            "model": turn["actual_model"] or turn["model_display"],
            "effort": self.effort,
            "elapsed": turn["elapsed"],
            "status": turn["state"],
        })

        self.is_streaming = False
        self.active_cancel = None
        self.active_turn = None

        # 遇到阻塞式交互卡片（151 选择问卷或 154 操作确认卡）自动弹出选择面板；推荐选项则闪现提示不抢焦点
        if not result.get("cancelled") and prompts_found:
            primary_p = isup.pick_primary_prompt(prompts_found)
            if primary_p is not None and isup.has_blocking_prompt(prompts_found):
                self.picker.open(primary_p)
                self.flash("检测到交互选择卡片，请用 ↑/↓ 与 Enter 完成选择（Esc 收起）", seconds=6.0)
            elif primary_p is not None:
                opt_n = len(primary_p.get("options") or [])
                self.flash(f"附带 {opt_n} 个推荐方向，按 Ctrl+P 或输入 /pick 快速选择", seconds=5.0)
        self.touch()

    def _start_gateway_inline(self, port_override: int | None = None, host_override: str | None = None) -> None:
        if port_override is not None and not (0 <= port_override <= 65535):
            self.add_notice("参数错误", [f"无效端口号: {port_override}（范围 0-65535）"], level="warn")
            return

        restarted = False
        if self.gw_controller.is_running:
            cur_snap = self.gw_controller.status_snapshot()
            cur_host = cur_snap["urls"]["bind_host"]
            cur_port = self.gw_controller.bound_port
            want_change = (
                (port_override is not None and (port_override == 0 or port_override != cur_port))
                or (host_override is not None and host_override != cur_host)
            )
            if not want_change:
                self.gw_panel_open = True
                self.add_notice(
                    f"Vertex AI 兼容网关已在运行中 ({cur_snap['urls']['base_url']})",
                    [
                        [("class:meta", "Base URL (SDK): "), ("class:gw.url", cur_snap["urls"]["base_url"])],
                        [("class:meta", "API Key:        "), ("class:gw.key", cur_snap.get("api_key") or "")],
                        [("class:meta", "如需切换端口请执行 `/gw start <新端口>`，或 `/gw stop` 停止。")],
                    ],
                    level="info",
                )
                self.flash(f"Vertex 网关已在运行 -> {cur_snap['urls']['base_url']}")
                return
            self.gw_controller.stop()
            restarted = True

        try:
            snap = self.gw_controller.start(
                host=host_override,
                port=port_override,
                default_model=self.model,
                default_effort=self.effort,
                default_transport=self.mode,
                default_feature_mode=self.feature_mode,
                allow_unauth_upstream=self.allow_unauth,
            )
            self.gw_panel_open = True
            self.gw_external_running = False
            urls = snap["urls"]
            key_val = snap.get("api_key") or ""
            verb = "已切换并重启" if restarted else "已启动"
            self.add_notice(
                f"Vertex AI 兼容网关{verb} ({urls['base_url']})",
                [
                    [("class:meta", "Base URL (SDK):     "), ("class:gw.url", urls["base_url"])],
                    [("class:meta", "Vertex Project URL: "), ("class:gw.url", urls["vertex_project_base"])],
                    [("class:meta", "Vertex Express URL: "), ("class:gw.url", urls["vertex_express_base"])],
                    [("class:meta", "API Key:            "), ("class:gw.key", key_val)],
                    [("class:meta", "支持鉴权: x-goog-api-key | ?key= | Authorization: Bearer <key>")],
                    [("class:meta", "输入 /gw snippet 查看可直接运行的 Vertex curl & Python SDK 代码，或 /gw copy 复制配置")],
                ],
                level="ok",
            )
            self.flash(f"Vertex 网关{verb} -> {urls['base_url']}")
        except OSError as exc:
            self.add_notice(
                "启动 Vertex AI 网关失败",
                [f"监听端口失败: {exc}（可指定其他端口，如 /gw start 18081）"],
                level="error",
            )

    def _handle_gw_slash(self, arg: str) -> None:
        try:
            parts = shlex.split(arg) if arg.strip() else []
        except ValueError:
            parts = arg.split()
        sub = parts[0].lower() if parts else "panel"

        if sub == "panel":
            self.gw_panel_open = not self.gw_panel_open
            if self.gw_panel_open:
                vg.ensure_gateway_config()
                if self._loop is not None and self._loop.is_running() and not self.gw_controller.is_running:
                    self._loop.create_task(self._probe_external_gateway())
            self.touch()
            return

        if sub == "start":
            port_val: int | None = None
            host_val: str | None = None
            if len(parts) > 1:
                if ":" in parts[1]:
                    h, _, p_str = parts[1].rpartition(":")
                    host_val = h.strip() or None
                    try:
                        port_val = int(p_str)
                    except ValueError:
                        self.add_notice("参数错误", [f"无效端口号: {parts[1]}"], level="warn")
                        return
                else:
                    try:
                        port_val = int(parts[1])
                    except ValueError:
                        self.add_notice("参数错误", [f"无效端口号: {parts[1]}，示例: /gw start 18080"], level="warn")
                        return
            self._start_gateway_inline(port_override=port_val, host_override=host_val)
            return

        if sub == "stop":
            if self.gw_controller.is_running:
                self.gw_controller.stop()
                self.add_notice("Vertex AI 网关已停止", ["内置 HTTP 服务已优雅关闭。"], level="ok")
                self.flash("Vertex 网关已停止")
            else:
                self.add_notice("提示", ["当前 TUI 内置网关未运行（若为后台守护进程请用 `agx gateway stop`）。"], level="warn")
            self.touch()
            return

        if sub in ("key", "show-key"):
            sub2 = parts[1].lower() if len(parts) > 1 else "show"
            if sub2 in ("new", "create"):
                name = parts[2] if len(parts) > 2 else ""
                style = "aiza" if "aiza" in parts else "vertex"
                cfg, rec = vg.create_api_key(name=name, style=style)
                self.gw_reveal_key = True
                self.add_notice(
                    f"已创建新 Vertex API Key ({rec['id']} / {rec['name']})",
                    [
                        [("class:meta", "API Key:  "), ("class:gw.key", rec["key"])],
                        [("class:meta", "Base URL: "), ("class:gw.url", vg.build_gateway_urls(cfg, actual_port=self.gw_controller.bound_port if self.gw_controller.is_running else None)["base_url"])],
                    ],
                    level="ok",
                )
                return
            if sub2 == "rotate":
                style = "aiza" if "aiza" in parts else "vertex"
                cfg, rec = vg.rotate_api_key(style=style)
                self.gw_reveal_key = True
                self.add_notice(
                    f"已轮换主 Vertex API Key ({rec['id']})",
                    [
                        [("class:meta", "新 API Key: "), ("class:gw.key", rec["key"])],
                        [("class:meta", "已实时生效（无需重启运行中的网关）")],
                    ],
                    level="ok",
                )
                return
            if sub2 == "aiza":
                cfg, rec = vg.create_api_key(name="aiza", style="aiza")
                self.gw_reveal_key = True
                self.add_notice(
                    f"已生成 AIzaSy 兼容 Key ({rec['id']})",
                    [[("class:meta", "API Key: "), ("class:gw.key", rec["key"])]],
                    level="ok",
                )
                return
            cfg, _, _ = vg.ensure_gateway_config()
            self.gw_reveal_key = not self.gw_reveal_key if sub2 == "toggle" else True
            key_val = vg.get_primary_api_key(cfg)
            urls = vg.build_gateway_urls(cfg, actual_port=self.gw_controller.bound_port if self.gw_controller.is_running else None)
            self.add_notice(
                "当前 Vertex AI 网关 API Key",
                [
                    [("class:meta", "API Key:            "), ("class:gw.key", key_val)],
                    [("class:meta", "Base URL (SDK):     "), ("class:gw.url", urls["base_url"])],
                    [("class:meta", "Vertex Project URL: "), ("class:gw.url", urls["vertex_project_base"])],
                    [("class:meta", "使用 /gw rotate 轮换密钥 · /gw new-key 新增 · /gw aiza 生成 AIzaSy 格式")],
                ],
                level="ok",
            )
            return

        if sub == "rotate":
            cfg, rec = vg.rotate_api_key()
            self.gw_reveal_key = True
            self.add_notice(
                f"已轮换主 Vertex API Key ({rec['id']})",
                [
                    [("class:meta", "新 API Key: "), ("class:gw.key", rec["key"])],
                    [("class:meta", "已写入 0600 权限配置并立即生效")],
                ],
                level="ok",
            )
            return

        if sub in ("new-key", "aiza"):
            style = "aiza" if sub == "aiza" else "vertex"
            name = parts[1] if len(parts) > 1 else ""
            cfg, rec = vg.create_api_key(name=name, style=style)
            self.gw_reveal_key = True
            self.add_notice(
                f"已生成新 Vertex API Key ({rec['id']} / {rec['name']})",
                [[("class:meta", "API Key: "), ("class:gw.key", rec["key"])]],
                level="ok",
            )
            return

        if sub in ("snippet", "code", "curl", "python", "node", "env"):
            lang = sub if sub in ("curl", "python", "node", "env") else (parts[1].lower() if len(parts) > 1 else "all")
            if lang not in ("all", "curl", "python", "node", "env"):
                lang = "all"
            cfg, _, _ = vg.ensure_gateway_config()
            port = self.gw_controller.bound_port if self.gw_controller.is_running else None
            snippet = vg.render_vertex_snippets(cfg, state=self.state, lang=lang, show_secrets=True, actual_port=port)
            self.add_notice(f"Vertex AI 调用代码 ({lang})", snippet.splitlines(), level="info")
            return

        if sub == "copy":
            cfg, _, _ = vg.ensure_gateway_config()
            port = self.gw_controller.bound_port if self.gw_controller.is_running else None
            urls = vg.build_gateway_urls(cfg, actual_port=port)
            key_val = vg.get_primary_api_key(cfg)
            payload = (
                f"BASE_URL={urls['base_url']}\n"
                f"VERTEX_PROJECT_URL={urls['vertex_project_base']}\n"
                f"VERTEX_EXPRESS_URL={urls['vertex_express_base']}\n"
                f"API_KEY={key_val}\n"
            )
            if ga.write_macos_clipboard(payload):
                self.flash("已复制 Vertex 网关 Base URL 与 API Key 到剪贴板")
                self.add_notice("已复制到剪贴板", payload.splitlines(), level="ok")
            else:
                self.add_notice("剪贴板不可用（请手动复制）", payload.splitlines(), level="warn")
            return

        # 默认 status
        cfg, _, _ = vg.ensure_gateway_config()
        if not self.gw_controller.is_running:
            urls = vg.build_gateway_urls(cfg)
            self.gw_external_running = vg.probe_gateway_health(urls["base_url"], timeout=0.2) is not None
        gw = self._gw_status_info()
        port = self.gw_controller.bound_port if self.gw_controller.is_running else None
        card = vg._format_gateway_card_text(
            cfg,
            running=(gw["running"] or gw["external_running"]),
            actual_port=port,
            show_secrets=self.gw_reveal_key,
            state=self.state,
        )
        self.add_notice("Vertex AI 兼容网关状态", card.splitlines(), level="info")

    def handle_slash_command(self, raw_line: str) -> bool:
        """处理 TUI 内斜杠命令，返回 False 表示退出 TUI。"""
        cmd, _, arg = raw_line.strip().partition(" ")
        cmd_l = cmd.lower()
        arg = arg.strip()

        if cmd_l in ("/exit", "/quit", "/q"):
            return False

        if cmd_l in ("/help", "/", "/?"):
            self.add_notice(
                "TUI 交互命令与快捷键",
                [
                    "/m, /model [代号]        热切模型（如 /m carbon / neon / hydrogen / pro）",
                    "/e, /effort [档位]       切换思考强度（auto / low / medium / high / max）",
                    "/think [模式]            切换思考展示并重绘（expanded / compact / off）",
                    "/md [auto|plain|raw]     切换去 Markdown 清洗模式",
                    "/mode [http|webchannel]  切换上游 BG3 通道",
                    "/feature [auto|remy|janus|vesper|chat]  切换 Agent 子模式",
                    "/lang [代码]             查看或热切界面语言（auto/en/zh-CN/zh-TW/ja/ko/es/fr/de）",
                    "/resume [关键字/链接]    弹出 Gemini 网页全部历史会话选择器（实时打字过滤）",
                    "/copy [code|编号]        复制最新回复或指定代码块（默认可直接鼠标拖选复制）",
                    "/export [路径]           导出当前会话为 0600 Markdown（提问支持 @文件路径 内联）",
                    "/mouse                   开关鼠标滚轮捕获（默认关闭，保持自由划选复制）",
                    "/gw start [端口]         在 TUI 内启动 Vertex AI 兼容 API 网关",
                    "/gw stop / status / key / rotate / snippet / copy  管理网关与 Vertex Key",
                    "/new / /resume [关键字/ID] / /more [轮数] / /top / /bottom / /pick [编号] / /save",
                    "/models / /status / /history / /list [条数] [all] / /sync / /clear / /exit",
                    "快捷键: 触控板/滚轮/↑↓ 滚动历史 · Option+↑↓ 翻输入历史 · Shift+Tab 换effort · Ctrl+O 思考 · Ctrl+P 面板",
                ],
                level="info",
            )
            return True

        if cmd_l in ("/lang", "/language"):
            if not arg or arg.lower() in ("show", "list", "status"):
                cur_lang, src = i18n.resolve_ui_lang_with_source()
                raw_cfg = str(((uc.load_raw_disk_config().get("ui") or {}).get("lang")) or "auto")
                lines = [
                    i18n.tr(f"当前生效语言: {cur_lang} ({i18n.LANG_DISPLAY_NAMES.get(cur_lang, cur_lang)}) | 来源={src} | 配置项 ui.lang={raw_cfg}")
                ]
                for code in i18n.SUPPORTED_LANGS:
                    mark = "✦" if (code == cur_lang and raw_cfg != "auto") or (code == "auto" and raw_cfg == "auto") else " "
                    eff_note = f" -> {cur_lang}" if code == "auto" else ""
                    lines.append(f"{mark} {code:8s}  {i18n.LANG_DISPLAY_NAMES.get(code, code)}{eff_note}")
                self.add_notice("agx 界面语言设置 (CLI / TUI / MCP / 插件下拉菜单)", lines, level="info")
                return True
            if not i18n.is_valid_lang_choice(arg):
                valid_s = ", ".join(i18n.SUPPORTED_LANGS)
                self.add_notice(
                    "参数错误",
                    [i18n.tr(f"不支持的语言代码 `{arg}`。可选内置语言: {valid_s}")],
                    level="warn",
                )
                return True
            norm_code = i18n.normalize_lang_code(arg)
            i18n.set_ui_lang(norm_code)
            cfg_p, saved_val = uc.set_config_value("ui.lang", norm_code)
            eff_now, _ = i18n.resolve_ui_lang_with_source()
            disp = i18n.LANG_DISPLAY_NAMES.get(eff_now, eff_now)
            self.flash(i18n.tr(f"✓ 已切换界面语言为 {saved_val} ({disp})"))
            self.add_notice(
                "agx 界面语言设置 (CLI / TUI / MCP / 插件下拉菜单)",
                [i18n.tr(f"✓ 已切换界面语言为 {saved_val} ({disp}) ({cfg_p})")],
                level="ok",
            )
            self.touch()
            self.invalidate()
            return True

        if cmd_l in ("/gw", "/gateway"):
            self._handle_gw_slash(arg)
            return True

        if cmd_l == "/key":
            self._handle_gw_slash(f"key {arg}".strip())
            return True

        if cmd_l == "/copy":
            last_turn: dict[str, Any] | None = None
            for item in reversed(self.entries):
                if item.get("kind") == "turn":
                    last_turn = item
                    break
            if last_turn is None:
                self.flash("当前还没有可复制的助手回复")
                return True
            raw_text = str(last_turn.get("text") or "")
            disp_raw = last_turn.get("display_text")
            clean_text = (
                str(disp_raw).strip()
                if disp_raw is not None and str(disp_raw).strip()
                else isup.extract_prompts_from_text(raw_text)[0].strip()
            )
            if not raw_text and not clean_text:
                if last_turn.get("interactive_prompts"):
                    self.flash("最近一轮为交互选择卡片（无正文可复制），请先完成选择")
                else:
                    self.flash("当前还没有可复制的助手回复")
                return True
            blocks = ga.extract_code_blocks(raw_text)
            if arg:
                low_a = arg.lower()
                if low_a in ("code", "c", "last"):
                    if not blocks:
                        self.flash("最近一条回复中没有代码块")
                        return True
                    blk = blocks[-1]
                    if ga.write_macos_clipboard(blk["code"]):
                        self.flash(f"已复制代码块 #{len(blocks)} ({blk['lang'] or 'code'}, {len(blk['code'])} 字符)")
                    else:
                        self.flash("系统剪贴板不可用（仅 macOS pbcopy 支持）")
                    return True
                if low_a.isdigit():
                    idx = int(low_a)
                    if not blocks:
                        self.flash("最近一条回复中没有代码块")
                        return True
                    if 1 <= idx <= len(blocks):
                        blk = blocks[idx - 1]
                        if ga.write_macos_clipboard(blk["code"]):
                            self.flash(f"已复制代码块 #{idx} ({blk['lang'] or 'code'}, {len(blk['code'])} 字符)")
                        else:
                            self.flash("系统剪贴板不可用（仅 macOS pbcopy 支持）")
                    else:
                        self.flash(f"代码块编号超出范围（可选 1-{len(blocks)}）")
                    return True
            copy_payload = clean_text or raw_text
            if ga.write_macos_clipboard(copy_payload):
                extra = f"（共 {len(blocks)} 个代码块，可用 /copy 1..{len(blocks)} 单独复制代码）" if blocks else ""
                self.flash(f"已复制最近一次助手回复 ({len(copy_payload)} 字符){extra}")
            else:
                self.flash("系统剪贴板不可用（仅 macOS pbcopy 支持）")
            return True

        if cmd_l == "/export":
            loop = self._loop
            if loop is not None:
                self.flash("正在导出当前会话为 Markdown…")
                loop.create_task(self._async_export(arg))
            return True

        if cmd_l == "/top":
            self.transcript_control.scroll_to_top()
            self.flash("已滚动至当前历史记录顶部（按 End 或 /bottom 回到最新底部）")
            self.invalidate()
            return True

        if cmd_l == "/bottom":
            self.transcript_control.scroll_to_bottom()
            self.flash("已回到最新底部并恢复自动跟随")
            self.invalidate()
            return True

        if cmd_l == "/more":
            if not self.conv_id:
                self.add_notice("提示", ["当前尚未接续任何历史会话，请先用 /resume 选择历史对话。"], level="warn")
                return True
            want_limit = min(200, max(60, self._loaded_history_limit * 2))
            if arg and arg.strip().isdigit():
                want_limit = min(200, max(10, int(arg.strip())))
            loop = self._loop
            if loop is not None:
                self.flash(f"正在拉取最近 {want_limit} 轮更早的历史对话…")
                loop.create_task(self._async_load_conversation(self.conv_id, history_limit=want_limit, jump_to_top=True))
            return True

        if cmd_l == "/timeout":
            if not arg or not arg.strip():
                self.add_notice(
                    "流式空闲超时设置",
                    [f"当前空闲超时: {self.timeout}s（持续收到思考或正文帧期间自动续期；可用 `/timeout 1200` 热修改）"],
                    level="info",
                )
                return True
            if not arg.strip().isdigit():
                self.add_notice("无效秒数", ["请传入整数秒数（范围 15 ~ 7200，例如 `/timeout 1200`）。"], level="warn")
                return True
            self.timeout = max(15, min(int(arg.strip()), 7200))
            self.flash(f"流式空闲超时已更新 -> {self.timeout}s（活跃输出自动续期）")
            self.touch()
            return True

        if cmd_l == "/mouse":
            self.mouse_enabled = not self.mouse_enabled
            if not self.mouse_enabled:
                self._set_alternate_scroll(True)
            state_txt = (
                "已开启鼠标滚轮直接捕获（此时拖选复制需按住 Option 键）"
                if self.mouse_enabled
                else "已恢复自由划选复制模式（鼠标可直接拖选代码，触控板通过 1007 协议滚动历史）"
            )
            self.flash(state_txt)
            self.touch()
            return True

        if cmd_l in ("/m", "/model"):
            if not arg:
                lines: list[Any] = [f"当前模型: {self.current_model_display()}"]
                for rec in self.state.get("available_models", []):
                    if not isinstance(rec, dict):
                        continue
                    disp = ga.model_display_name_from_record(rec)
                    aliases = " / ".join(ga.model_short_aliases(rec))
                    slug = vg._slugify_model_name(disp)
                    lines.append(f"• {disp:14s}  /m {aliases:18s}  Vertex: {slug}")
                lines.append(f"类别别名: {', '.join(ga.MODE_CATEGORY_SPECS.keys())}")
                self.add_notice("模型切换", lines, level="info")
                return True
            try:
                cat_enum, _, mid = ga.resolve_model_spec(arg, "", self.state)
                self.model = arg
                self.mode_id = ""
                disp = ga.format_model_display(cat_enum, mid, self.state)
                self.flash(f"已切换模型 -> {disp}")
                self.add_notice("模型已切换", [f"当前模型: {disp} (effort={self.effort})"], level="ok")
            except ValueError as exc:
                self.add_notice("切换模型失败", [str(exc)], level="error")
            return True

        if cmd_l in ("/e", "/effort"):
            if not arg:
                self._cycle_effort()
                return True
            try:
                enum_name, _ = ga.resolve_effort_spec(arg)
                self.effort = arg
                self.flash(f"已切换 effort -> {arg} ({enum_name.removeprefix('THINKING_LEVEL_')})")
                self.touch()
            except ValueError as exc:
                self.add_notice("切换 effort 失败", [str(exc)], level="error")
            return True

        if cmd_l in ("/think", "/thinking"):
            if not arg:
                self._cycle_thinking()
                return True
            norm = "expanded" if arg.lower() == "on" else arg.lower()
            if norm not in ga.REPL_THINK_CYCLE:
                self.add_notice("无效参数", ["可选: expanded / compact / off / on"], level="warn")
                return True
            self.thinking_mode = norm
            self.flash(f"thinking 模式 -> {norm}")
            self.touch()
            return True

        if cmd_l in ("/md", "/markdown"):
            if not arg:
                idx = ga.REPL_MARKDOWN_CYCLE.index(self.markdown_mode) if self.markdown_mode in ga.REPL_MARKDOWN_CYCLE else -1
                self.markdown_mode = ga.REPL_MARKDOWN_CYCLE[(idx + 1) % len(ga.REPL_MARKDOWN_CYCLE)]
            elif arg.lower() in ga.REPL_MARKDOWN_CYCLE:
                self.markdown_mode = arg.lower()
            else:
                self.add_notice("无效参数", ["可选: auto / plain / raw"], level="warn")
                return True
            self.flash(f"Markdown 排版 -> {self.markdown_mode}")
            self.touch()
            return True

        if cmd_l == "/mode":
            if not arg:
                self.mode = "webchannel" if self.mode == "http" else "http"
            elif arg.lower() in ("http", "webchannel"):
                self.mode = arg.lower()
            else:
                self.add_notice("无效通道", ["可选: http / webchannel"], level="warn")
                return True
            self.flash(f"传输通道 -> {self.mode}")
            self.touch()
            return True

        if cmd_l == "/feature":
            if not arg:
                self.add_notice("Agent 子模式", [f"当前: {self.feature_mode}（可选: auto / remy / janus / vesper / chat）"], level="info")
                return True
            low_f = arg.lower()
            if low_f == "auto":
                low_f = ga._normalize_feature_mode_key("auto", self.state)
            if low_f not in ga.FEATURE_MODE_MAP:
                self.add_notice("无效子模式", ["可选: auto / remy / janus / vesper / chat"], level="warn")
                return True
            self.feature_mode = low_f
            self.flash(f"Agent 子模式 -> {self.feature_mode}")
            self.touch()
            return True

        if cmd_l == "/new":
            self.conv_id = ""
            self.parent_req_id = ""
            self.parent_resp_id = ""
            self.latest_prompts = []
            self.picker.close()
            self.add_notice("已开启全新会话", ["会话坐标已重置（当前模型、effort 与网关保持不变）。"], level="ok")
            return True

        if cmd_l in ("/continue", "/resume"):
            loop = self._loop
            if arg and isup.is_direct_conversation_ref(arg):
                if loop is not None:
                    self.flash(f"正在解析并加载会话 {arg[:36]}…")
                    loop.create_task(self._async_load_conversation(arg))
                return True
            if loop is not None:
                self.flash("正在拉取 Gemini 网页历史会话列表…")
                loop.create_task(self._async_open_conversation_picker(initial_filter=arg))
            return True

        if cmd_l == "/pick":
            primary = isup.pick_primary_prompt(self.latest_prompts)
            if primary is None:
                self.add_notice("提示", ["当前轮次没有可选择的交互卡片或推荐选项。"], level="warn")
                return True
            if arg and arg.isdigit():
                idx = int(arg)
                opts = primary.get("options") or []
                if primary.get("kind") == "elicitations" and 1 <= idx <= len(opts):
                    self.picker.close()
                    self._start_chat_turn(str(opts[idx - 1]["value"]))
                    return True
                self.picker.open(primary)
                self.picker.select_digit(idx)
                self.invalidate()
                return True
            self.picker.open(primary)
            self.invalidate()
            return True

        if cmd_l == "/save":
            new_defaults = {
                "model": self.model,
                "mode_id": self.mode_id,
                "effort": self.effort,
                "mode": self.mode,
                "feature_mode": self.feature_mode,
                "routing_variant_id": self.routing_variant_id,
            }
            target_sf = ga._state_file_from_state(self.state)
            with ga._state_flock(ga._lock_for_state_file(target_sf)):
                disk_st = ga.load_state(target_sf)
                base_st = disk_st if disk_st else self.state
                base_st["defaults"] = new_defaults
                self.state["defaults"] = new_defaults
                ga.save_state(base_st, target_sf)
                ga.save_env_file(base_st)
            try:
                import user_config as _uc

                _uc.clear_disk_defaults_keys(tuple(new_defaults.keys()))
            except Exception:  # noqa: BLE001
                pass
            self.add_notice(
                "已保存全局默认配置",
                [f"模型={self.current_model_display()} | effort={self.effort} | mode={self.mode}"],
                level="ok",
            )
            return True

        if cmd_l == "/models":
            import account_pool as ap

            catalog = vg.build_vertex_model_catalog(ap.merge_pool_available_models(self.state))
            lines = [f"当前模型: {self.current_model_display()}"]
            for item in catalog[:10]:
                lines.append(f"• {item['baseModelId']:22s} -> {item['displayName']}")
            self.add_notice("可用模型列表 (CLI 与 Vertex AI 网关)", lines, level="info")
            return True

        if cmd_l == "/status":
            cookies = ga.cookie_to_dict(self.cookie_str)
            health = ga.check_cookie_health(cookies)
            gw = self._gw_status_info()
            gw_txt = f"运行中 ({gw['urls']['base_url']})" if (gw["running"] or gw["external_running"]) else "未启动"
            self.add_notice(
                "当前 TUI 综合状态",
                [
                    f"模型 / 强度: {self.current_model_display()} | effort={self.effort} | thinking={self.thinking_mode}",
                    f"通道 / 排版: mode={self.mode} | feature={self.feature_mode} | markdown={self.markdown_mode}",
                    f"会话坐标:    {self.conv_id or '新会话'} | 本次已对话 {len(self.turns_history)} 轮",
                    f"账号同步:    {self.state.get('synced_at') or '(未同步)'} | Cookie={health['total_keys']} 键",
                    f"Vertex 网关: {gw_txt} (请求数={gw['total_requests']})",
                ],
                level="info",
            )
            return True

        if cmd_l == "/history":
            if not self.turns_history:
                self.add_notice("本次交互记录", ["尚无对话记录。"], level="info")
                return True
            lines = []
            for it in self.turns_history:
                mark = "✓" if it["status"] == "done" else ("⊘" if it["status"] == "cancelled" else "✗")
                snippet = str(it["prompt"]).replace("\n", " ")[:48]
                lines.append(f"{mark} #{it['index']} [{it['model']} · {it['effort']} · {it['elapsed']:.1f}s] {snippet}")
            self.add_notice(f"本次交互记录 ({len(self.turns_history)} 轮)", lines, level="info")
            return True

        if cmd_l == "/clear":
            self.entries = [{"kind": "welcome"}]
            self.transcript_control.scroll_to_top()
            self.touch()
            return True

        if cmd_l == "/sync":
            loop = self._loop
            if loop is None:
                self.add_notice("提示", ["事件循环尚未就绪。"], level="warn")
                return True
            self.flash("正在后台刷新页面配置与实时模型…")
            loop.create_task(self._async_sync())
            return True

        if cmd_l == "/list":
            limit = 10
            show_all = False
            for tok in arg.split():
                if tok.lower() in ("all", "--all", "-a"):
                    show_all = True
                elif tok.isdigit():
                    limit = max(1, int(tok))
                else:
                    self.add_notice("参数错误", ["用法: /list [条数] [all]，例如 /list 15 all"], level="warn")
                    return True
            loop = self._loop
            if loop is not None:
                self.flash("正在后台拉取远端会话列表…")
                loop.create_task(self._async_list(limit, show_all=show_all))
            return True

        self.add_notice(
            f"未知斜杠命令 '{cmd}'",
            [f"输入 /help 查看全部命令；如需按普通文本发送请用 //{cmd[1:]}"],
            level="warn",
        )
        return True

    async def _async_export(self, out_arg: str) -> None:
        try:
            turns_data: list[dict[str, Any]] = []
            if self.conv_id:
                turns_data = await asyncio.to_thread(
                    isup.fetch_conversation_turns,
                    self.conv_id,
                    self.state,
                    self.cookie_str,
                    limit=30,
                )
            if not turns_data:
                # 若本地新会话尚未拉到远端记录，回退导出当前 TUI 内存中的对话条目
                for entry in self.entries:
                    if entry.get("kind") == "turn":
                        turns_data.append({
                            "prompt": entry.get("prompt") or "",
                            "thoughts": entry.get("thoughts") or [],
                            "display_text": entry.get("display_text") or entry.get("text") or "",
                        })
            if not turns_data:
                self.add_notice("导出提示", ["当前还没有可导出的对话内容。"], level="warn")
                return
            saved_p = await asyncio.to_thread(
                isup.export_conversation_markdown,
                self.conv_id,
                turns_data,
                out_path=out_arg or None,
            )
            self.add_notice("会话导出成功", [f"已导出 {len(turns_data)} 轮对话至: {saved_p}"], level="ok")
            self.flash(f"已导出至 {saved_p}")
        except Exception as exc:  # noqa: BLE001
            self.add_notice("导出失败", [str(exc)], level="error")

    async def _async_sync(self) -> None:
        try:
            target_cf = Path(str(self.state["_cookie_file"])) if self.state.get("_cookie_file") else None
            target_sf = Path(str(self.state["_state_file"])) if self.state.get("_state_file") else None
            new_state = await asyncio.to_thread(
                ga.perform_sync,
                cookie_file=target_cf,
                allow_unauth=self.allow_unauth,
                quiet=True,
                state_file=target_sf,
                write_env=(target_sf is None),
            )
            import account_pool as ap

            self.state = ap.merge_pool_available_models(new_state)
            self.cookie_str = ga.load_cookie(target_cf) if target_cf else ga.load_cookie()
            avail_cnt = len(self.state.get("available_models") or [])
            self.add_notice(
                "同步成功",
                [f"登录状态: {'已登录' if self.state.get('logged_in') else '未登录'} | 实时模型: {avail_cnt} 个 | 同步时间: {self.state.get('synced_at')}"],
                level="ok",
            )
            self.flash("配置与实时模型已刷新")
        except Exception as exc:  # noqa: BLE001
            self.add_notice("同步失败", [str(exc)], level="error")

    async def _async_list(self, limit: int, *, show_all: bool = False) -> None:
        self._reload_auth_if_changed()
        try:
            res = await asyncio.to_thread(
                isup.fetch_account_conversations,
                self.state,
                self.cookie_str,
                limit=limit,
                include_all=show_all,
                timeout=20,
                allow_interactive_bootstrap=sys.stdin.isatty(),
            )
            self._reload_auth_if_changed()
            http_status = str(res.get("http_status") or "无")
            convs = list(res.get("conversations") or [])
            lines = [
                [
                    ("class:meta", f"{c['id']}: "),
                    ("class:text", str(c["title"])),
                    *( [("class:warn", f" {i18n.tr('[置顶]')}")] if c.get("pinned") else [] ),
                ]
                for c in convs
            ]
            if not lines:
                if res.get("auth_expired"):
                    self.add_notice(
                        "登录态已过期",
                        [
                            "当前 Google Cookie 已被服务端轮换失效（MaZiqc 未返回会话）。",
                            "请按 Ctrl+Q 退出后在终端执行一次 `agx login` 自动连接本机 Chrome，之后即可自动无感续期。",
                        ],
                        level="error",
                    )
                    return
                lines = [f"当前账号下暂无历史会话记录 (HTTP {http_status})"]
            label = "全部会话" if show_all else "近期 Agent 会话"
            self.add_notice(f"{label} (HTTP {http_status})", lines, level="info")
        except Exception as exc:  # noqa: BLE001
            self.add_notice("拉取会话列表失败", [str(exc)], level="error")

    async def _async_open_conversation_picker(self, *, initial_filter: str = "") -> None:
        """异步拉取账号下的 Gemini 网页全部历史会话并弹出交互式选择面板。"""
        self._reload_auth_if_changed()
        try:
            res = await asyncio.to_thread(
                isup.fetch_account_conversations,
                self.state,
                self.cookie_str,
                limit=30,
                include_all=True,
                allow_interactive_bootstrap=sys.stdin.isatty(),
            )
        except Exception as exc:  # noqa: BLE001
            self.add_notice("拉取网页历史会话失败", [str(exc)], level="error")
            self.flash("历史会话拉取失败")
            return
        self._reload_auth_if_changed()
        convs = list(res.get("conversations") or [])
        if not convs:
            if res.get("auth_expired") or not self.state.get("logged_in"):
                self.add_notice(
                    "登录态已过期",
                    [
                        "旧 Cookie 已被 Google 轮换失效（MaZiqc 返回未授权空列表）。",
                        "请按 Ctrl+Q 退出后在终端执行一次 `agx login`（在系统钥匙串弹窗点“始终允许”绑定 Chrome），之后 resume 与对话均会自动续期。",
                    ],
                    level="error",
                )
                self.flash("登录 Cookie 已过期，请退出运行一次 agx login 连接 Chrome", seconds=8.0)
            else:
                self.add_notice("提示", [f"当前 Google 账号下暂无网页历史会话 (HTTP {res.get('http_status') or '无'})"], level="warn")
            return
        self.composer_buffer.reset()
        self.picker.open({
            "kind": "conversation_picker",
            "conversations": convs,
            "next_page_token": str(res.get("next_page_token") or ""),
            "initial_filter": initial_filter.strip(),
        })
        if initial_filter.strip():
            self.composer_buffer.text = initial_filter.strip()
        refreshed_note = "（已从本机 Chrome 自动刷新过期 Cookie）" if res.get("refreshed_from_chrome") else ""
        self.flash(f"已加载 {len(convs)} 条网页历史会话{refreshed_note}，用 ↑/↓ 滚选或直接打字过滤，Enter 接续", seconds=6.0)
        self.invalidate()

    async def _async_load_more_conversations(self, page_token: str) -> None:
        """为历史会话选择器异步加载下一页会话。"""
        try:
            res = await asyncio.to_thread(
                isup.fetch_account_conversations,
                self.state,
                self.cookie_str,
                limit=30,
                include_all=True,
                page_token=page_token,
            )
            new_convs = list(res.get("conversations") or [])
            self.picker.append_conversations(new_convs, str(res.get("next_page_token") or ""))
            self.flash(f"已追加 {len(new_convs)} 条更早的网页历史会话")
            self.invalidate()
        except Exception as exc:  # noqa: BLE001
            self.add_notice("加载更多会话失败", [str(exc)], level="error")

    async def _async_load_conversation(
        self,
        target: str,
        *,
        history_limit: int = 40,
        jump_to_top: bool = False,
    ) -> None:
        """异步解析任意会话 ID / 网页URL / 分享链接，回放完整历史对话并挂载末轮父坐标与选择卡片。"""
        self._reload_auth_if_changed()
        req_limit = max(8, min(int(history_limit or 40), 200))
        try:
            resolved = await asyncio.to_thread(
                isup.resolve_conversation_target,
                target,
                self.state,
                self.cookie_str,
                load_turns=True,
                history_limit=req_limit,
            )
        except Exception as exc:  # noqa: BLE001
            self.add_notice("加载目标会话失败", [str(exc)], level="error")
            self.flash("目标会话加载失败")
            return
        self._reload_auth_if_changed()

        self.conv_id = str(resolved["conversation_id"])
        self._loaded_history_limit = req_limit
        if resolved.get("parent_request_id"):
            self.parent_req_id = str(resolved["parent_request_id"])
        if resolved.get("parent_response_id"):
            self.parent_resp_id = str(resolved["parent_response_id"])

        turns = list(resolved.get("turns") or [])
        title_s = f" · {resolved['title']}" if resolved.get("title") else ""
        more_tip = "；如需拉取更早记录输入 /more 100" if len(turns) >= req_limit else ""
        resumed_hdr = i18n.tr(f"已接续历史会话 {self.conv_id}__AGX_TITLE__").replace("__AGX_TITLE__", title_s)
        self.entries = [{"kind": "welcome"}]
        self.entries.append({
            "kind": "notice",
            "title": resumed_hdr,
            "raw_title": True,
            "lines": [
                i18n.tr(f"父坐标: requestId={self.parent_req_id or '-'} · responseId={self.parent_resp_id or '-'}"),
                i18n.tr(f"已完整加载最近 {len(turns)} 轮历史对话（直接用触控板/滚轮或 ↑/↓ 向上滚动回看{more_tip}）"),
            ],
            "level": "ok",
        })
        for idx, t in enumerate(turns, 1):
            if t.get("user_text"):
                self.entries.append({"kind": "user", "text": str(t["user_text"]), "time": f"历史 #{idx}"})
            self.entries.append({
                "kind": "turn",
                "prompt": str(t.get("user_text") or ""),
                "model_display": f"历史记录 #{idx}",
                "actual_model": f"历史记录 #{idx}",
                "effort": self.effort,
                "markdown_mode": self.markdown_mode,
                "statuses": [],
                "thoughts": list(t.get("thoughts") or []),
                "thought_headers": [],
                "text": str(t.get("assistant_text") or ""),
                "display_text": str(t.get("display_text") or ""),
                "interactive_prompts": list(t.get("interactive_prompts") or []),
                "errors": [],
                "conversation_id": self.conv_id,
                "started_at": 0.0,
                "thought_started_at": None,
                "thought_elapsed": 0.0,
                "elapsed": 0.0,
                "state": "done",
            })

        self.latest_prompts = list(turns[-1].get("interactive_prompts") or []) if turns else []
        self.picker.close()
        if self.latest_prompts:
            primary_p = isup.pick_primary_prompt(self.latest_prompts)
            if primary_p is not None and isup.has_blocking_prompt(self.latest_prompts):
                self.picker.open(primary_p)
                self.flash("末轮存在待处理的选择卡片，可直接用 ↑/↓ + Enter 选择", seconds=6.0)
            elif primary_p is not None:
                self.flash("末轮附带推荐选项，按 Ctrl+P 或 /pick 快速选择", seconds=5.0)
        else:
            self.flash(f"已加载 {len(turns)} 轮历史对话，触控板/滚轮/↑↓ 可随时上下滚动回看", seconds=6.0)
        if jump_to_top:
            self.transcript_control.scroll_to_top()
        else:
            self.transcript_control.auto_follow = True
        if self._pending_initial_prompt:
            pending_p = self._pending_initial_prompt
            self._pending_initial_prompt = ""
            if self.picker.active:
                self.composer_buffer.text = pending_p
            else:
                self._start_chat_turn(pending_p)
        self.touch()

    async def _probe_external_gateway(self) -> None:
        cfg = vg.load_gateway_config()
        if not cfg:
            if self.gw_external_running:
                self.gw_external_running = False
                self.touch()
            return
        urls = vg.build_gateway_urls(cfg)
        health = await asyncio.to_thread(vg.probe_gateway_health, urls["base_url"], 0.25)
        new_ext = (health is not None) and (not self.gw_controller.is_running)
        if new_ext != self.gw_external_running:
            self.gw_external_running = new_ext
            self.touch()

    def _set_alternate_scroll(self, enabled: bool) -> None:
        """显式启用/复位 xterm DECSET 1007 (Alternate Scroll Mode)：
        在备用屏幕且未劫持鼠标左键复制时，将触控板/滚轮滑动转为方向键滚动聊天历史。
        """
        seq = "\x1b[?1007h" if enabled else "\x1b[?1007l"
        try:
            self.app.output.write_raw(seq)
            self.app.output.flush()
        except Exception:  # noqa: BLE001
            pass

    async def run_async(self) -> int:
        """在 asyncio 循环内启动全屏 TUI 并负责退出清理。"""
        self._loop = asyncio.get_running_loop()

        if getattr(self.args, "with_gateway", False) or getattr(self.args, "gateway_port", None) is not None:
            self._start_gateway_inline(port_override=getattr(self.args, "gateway_port", None))
        else:
            self._loop.create_task(self._probe_external_gateway())

        initial_prompt = getattr(self.args, "prompt", None)
        if self._pending_resume_target:
            resume_target = self._pending_resume_target
            self._pending_resume_target = ""

            async def _startup_resume_then_prompt() -> None:
                if resume_target == "__PICK__" or resume_target.startswith("__PICK__:"):
                    if isinstance(initial_prompt, str) and initial_prompt.strip() and initial_prompt.strip() != "-":
                        self._pending_initial_prompt = initial_prompt.strip()
                    init_f = resume_target.split(":", 1)[1] if ":" in resume_target else ""
                    await self._async_open_conversation_picker(initial_filter=init_f)
                    return
                await self._async_load_conversation(resume_target)
                if isinstance(initial_prompt, str) and initial_prompt.strip() and initial_prompt.strip() != "-":
                    self._start_chat_turn(initial_prompt.strip())

            self._loop.create_task(_startup_resume_then_prompt())
        elif isinstance(initial_prompt, str) and initial_prompt.strip() and initial_prompt.strip() != "-":
            self._start_chat_turn(initial_prompt.strip())

        try:
            result = await self.app.run_async(pre_run=lambda: self._set_alternate_scroll(True))
            return int(result or 0)
        finally:
            self._set_alternate_scroll(False)
            if self.active_cancel is not None:
                self.active_cancel.set()
            if self._spinner_task is not None and not self._spinner_task.done():
                self._spinner_task.cancel()
            self.gw_controller.stop()
            if ga.REPL_HISTORY_FILE.exists():
                try:
                    os.chmod(ga.REPL_HISTORY_FILE, 0o600)
                except OSError:
                    pass


def run_tui(args: argparse.Namespace) -> int:
    """加载会话态并启动全屏交互 TUI（首次未登录时自动尝试连接本机 Chrome 会话）。"""
    pal = ga.get_palette(args)
    cookie_str, state = ga._load_initial_auth_with_pool()
    if (not cookie_str or not state.get("logged_in")) and not getattr(args, "allow_unauth", False) and sys.stdin.isatty():
        try:
            import chrome_cookie as _cc

            ok_boot, boot_ck, boot_st = _cc.bootstrap_chrome_login(palette=pal, quiet=False)
            if ok_boot:
                cookie_str, state = boot_ck, boot_st
                print("")
        except Exception:  # noqa: BLE001
            pass

    if getattr(args, "auto_sync", False) or not state.get("synced_at"):
        if cookie_str or getattr(args, "allow_unauth", False):
            target_cf = Path(str(state["_cookie_file"])) if state.get("_cookie_file") else None
            target_sf = Path(str(state["_state_file"])) if state.get("_state_file") else None
            state = ga.perform_sync(
                cookie_file=target_cf,
                allow_unauth=bool(getattr(args, "allow_unauth", False)),
                palette=pal,
                state_file=target_sf,
            )
            print("")

    if not state.get("logged_in") and not getattr(args, "allow_unauth", False):
        print(
            i18n.tr(
                "当前状态为未登录。请运行 `agx login` 自动扫描本机 Chrome 登录态（或复制浏览器 cURL 导入），"
                "或传入 --allow-unauth 仅做协议层探活。"
            ),
            file=sys.stderr,
        )
        return 1

    tui = GeminiTuiApp(args, state, cookie_str)
    return asyncio.run(tui.run_async())
