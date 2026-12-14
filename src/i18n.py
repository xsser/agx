#!/usr/bin/env python3
"""agx multi-language UI localization engine (`i18n`).

Supports 8 built-in locales (`en`, `zh-CN`, `zh-TW`, `ja`, `ko`, `es`, `fr`, `de`)
plus user-extensible JSON language packs in `~/.config/agx/locales/<lang>.json`.

Safety invariant:
- Translates ONLY registered anchored UI strings and templates (CLI `--help`,
  status/diagnostics, TUI menus/chrome/notices, REPL, MCP tool schemas, and
  plugin labels).
- NEVER performs free-form substring replacement on unmatched text, ensuring
  model responses, thinking streams, code blocks, remote conversation titles,
  and user prompts remain 100% byte-for-byte untouched.
"""

from __future__ import annotations

import argparse
import gettext
import json
import os
import plistlib
import re
import sys
import threading
from pathlib import Path
from typing import Any, Callable

SUPPORTED_LANGS: tuple[str, ...] = (
    "auto",
    "en",
    "zh-CN",
    "zh-TW",
    "ja",
    "ko",
    "es",
    "fr",
    "de",
)

LANG_DISPLAY_NAMES: dict[str, str] = {
    "auto": "Auto (System / Terminal Locale)",
    "en": "English",
    "zh-CN": "简体中文 (Simplified Chinese)",
    "zh-TW": "繁體中文 (Traditional Chinese)",
    "ja": "日本語 (Japanese)",
    "ko": "한국어 (Korean)",
    "es": "Español (Spanish)",
    "fr": "Français (French)",
    "de": "Deutsch (German)",
}

_CUSTOM_CODE_RE = re.compile(r"^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})*$")
_ANSI_WRAP_RE = re.compile(r"^((?:\x1b\[[0-9;]*m)+)(.*?)((?:\x1b\[[0-9;]*m)+)$", re.DOTALL)
_UI_DECOR_RE = re.compile(
    r"^(\s*(?:(?:[✓✗⚠✦▸•⚙∴❯►◆◇●○]|\[[0-9]+/[0-9]+\])\s+|-\s+)?)(.*?)(\s*)$",
    re.DOTALL,
)
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")

_LANG_LOCK = threading.RLock()
_RUNTIME_LANG_OVERRIDE: str = ""
_OS_LOCALE_CACHE: str | None = None
_COMPILED_LOCK = threading.RLock()
_COMPILED_TEMPLATES: list[tuple[re.Pattern[str], str, dict[str, str]]] | None = None
_CUSTOM_PACK_CACHE: dict[str, tuple[float, dict[str, str]]] = {}

_ARGPARSE_HEADINGS: dict[str, dict[str, str]] = {
    "usage: ": {
        "en": "usage: ",
        "zh-CN": "用法: ",
        "zh-TW": "用法: ",
        "ja": "使用法: ",
        "ko": "사용법: ",
        "es": "uso: ",
        "fr": "utilisation : ",
        "de": "Verwendung: ",
    },
    "positional arguments": {
        "en": "positional arguments",
        "zh-CN": "位置参数",
        "zh-TW": "位置參數",
        "ja": "位置引数",
        "ko": "위치 인자",
        "es": "argumentos posicionales",
        "fr": "arguments positionnels",
        "de": "Positionsargumente",
    },
    "options": {
        "en": "options",
        "zh-CN": "可选参数",
        "zh-TW": "可選參數",
        "ja": "オプション",
        "ko": "옵션",
        "es": "opciones",
        "fr": "options",
        "de": "Optionen",
    },
    "optional arguments": {
        "en": "options",
        "zh-CN": "可选参数",
        "zh-TW": "可選參數",
        "ja": "オプション",
        "ko": "옵션",
        "es": "opciones",
        "fr": "options",
        "de": "Optionen",
    },
    "subcommands": {
        "en": "subcommands",
        "zh-CN": "子命令",
        "zh-TW": "子命令",
        "ja": "サブコマンド",
        "ko": "하위 명령",
        "es": "subcomandos",
        "fr": "sous-commandes",
        "de": "Unterbefehle",
    },
    "show this help message and exit": {
        "en": "show this help message and exit",
        "zh-CN": "显示此帮助信息并退出",
        "zh-TW": "顯示此說明訊息並退出",
        "ja": "このヘルプメッセージを表示して終了",
        "ko": "이 도움말 메시지를 표시하고 종료",
        "es": "mostrar este mensaje de ayuda y salir",
        "fr": "afficher ce message d'aide et quitter",
        "de": "diese Hilfemeldung anzeigen und beenden",
    },
}


def normalize_lang_code(raw: str | None) -> str:
    """Normalize arbitrary POSIX/BCP-47 locale strings into canonical agx language codes."""
    if not raw:
        return "auto"
    s = str(raw).strip()
    if not s:
        return "auto"
    # Strip encoding / modifier suffixes like `zh_CN.UTF-8@euro` and handle `en_US:en`
    s = s.split(":", 1)[0].split(".", 1)[0].split("@", 1)[0].strip().replace("_", "-")
    low = s.lower()
    if low in ("auto", "default", "system"):
        return "auto"
    if low in ("c", "posix"):
        return ""
    if low in ("zh-tw", "zh-hk", "zh-mo", "zh-hant", "cht", "tw", "hk") or low.startswith("zh-hant-"):
        return "zh-TW"
    if low in ("zh", "zh-cn", "zh-sg", "zh-hans", "chs", "cn") or low.startswith("zh-hans-") or low.startswith("zh-"):
        return "zh-CN"
    if low == "en" or low.startswith("en-"):
        return "en"
    if low in ("ja", "jp") or low.startswith("ja-"):
        return "ja"
    if low in ("ko", "kr") or low.startswith("ko-"):
        return "ko"
    if low == "es" or low.startswith("es-"):
        return "es"
    if low == "fr" or low.startswith("fr-"):
        return "fr"
    if low == "de" or low.startswith("de-"):
        return "de"
    if _CUSTOM_CODE_RE.fullmatch(s):
        return s
    return ""


def _get_locales_dir() -> Path:
    try:
        import user_config as _uc

        return _uc.get_config_dir() / "locales"
    except Exception:  # noqa: BLE001
        xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
        base = Path(xdg).expanduser() if xdg else (Path.home() / ".config")
        return base / "agx" / "locales"


def is_valid_lang_choice(raw: str) -> bool:
    norm = normalize_lang_code(raw)
    if norm in SUPPORTED_LANGS:
        return True
    if norm and (_get_locales_dir() / f"{norm}.json").is_file():
        return True
    return False


def _detect_os_native_locale() -> str:
    global _OS_LOCALE_CACHE
    if _OS_LOCALE_CACHE is not None:
        return _OS_LOCALE_CACHE

    detected = ""
    if sys.platform == "darwin":
        try:
            gp = Path.home() / "Library" / "Preferences" / ".GlobalPreferences.plist"
            if gp.is_file():
                data = plistlib.loads(gp.read_bytes())
                langs = data.get("AppleLanguages")
                if isinstance(langs, list) and langs:
                    detected = normalize_lang_code(str(langs[0]))
                if not detected and data.get("AppleLocale"):
                    detected = normalize_lang_code(str(data["AppleLocale"]))
        except Exception:  # noqa: BLE001
            detected = ""
    elif sys.platform == "win32":
        try:
            import ctypes

            buf = ctypes.create_unicode_buffer(85)
            if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 85) > 0:
                detected = normalize_lang_code(buf.value)
        except Exception:  # noqa: BLE001
            detected = ""

    _OS_LOCALE_CACHE = detected
    return detected


def set_ui_lang(lang: str | None) -> str:
    """Set in-process UI language override (`""` or `"auto"` clears override)."""
    global _RUNTIME_LANG_OVERRIDE
    with _LANG_LOCK:
        norm = normalize_lang_code(lang)
        _RUNTIME_LANG_OVERRIDE = "" if norm in ("", "auto") else norm
        return get_ui_lang()


def bootstrap_cli_lang(argv: list[str] | None = None) -> list[str]:
    """Pre-scan `--lang <code>` / `--lang=<code>` from argv before `build_parser()` runs
    so `agx --lang en --help` and subcommand `--help` immediately render in the target language.
    Returns cleaned argv with `--lang` consumed (or kept if handled by parser).
    """
    args = list(sys.argv[1:] if argv is None else argv)
    cleaned: list[str] = []
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == "--":
            cleaned.extend(args[i:])
            break
        if tok == "--lang" and (i + 1) < len(args):
            raw_v = args[i + 1]
            if is_valid_lang_choice(raw_v):
                cand = normalize_lang_code(raw_v)
                set_ui_lang("auto" if cand == "auto" else cand)
                i += 2
                continue
        if tok.startswith("--lang="):
            val = tok.split("=", 1)[1]
            if is_valid_lang_choice(val):
                cand = normalize_lang_code(val)
                set_ui_lang("auto" if cand == "auto" else cand)
                i += 1
                continue
        cleaned.append(tok)
        i += 1
    return cleaned


def resolve_ui_lang_with_source() -> tuple[str, str]:
    """Return `(effective_lang_code, resolution_source)`."""
    with _LANG_LOCK:
        if _RUNTIME_LANG_OVERRIDE:
            return _RUNTIME_LANG_OVERRIDE, "cli/session"

    env_agx = os.environ.get("AGX_LANG", "").strip()
    if env_agx:
        norm = normalize_lang_code(env_agx)
        if norm and norm != "auto":
            return norm, "env:AGX_LANG"

    try:
        import user_config as _uc

        raw_disk = _uc.load_raw_disk_config()
        cfg_lang = str(((raw_disk.get("ui") or {}).get("lang")) or "").strip()
        if cfg_lang:
            norm_cfg = normalize_lang_code(cfg_lang)
            if norm_cfg and norm_cfg != "auto":
                return norm_cfg, "config:ui.lang"
    except Exception:  # noqa: BLE001
        pass

    for env_k in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        val = os.environ.get(env_k, "").strip()
        if not val:
            continue
        norm_env = normalize_lang_code(val)
        if norm_env and norm_env != "auto":
            return norm_env, f"env:{env_k}"

    os_loc = _detect_os_native_locale()
    if os_loc and os_loc != "auto":
        return os_loc, "os:native"

    return "en", "default"


def get_ui_lang() -> str:
    return resolve_ui_lang_with_source()[0]


def _load_custom_pack(lang: str) -> dict[str, str]:
    p = _get_locales_dir() / f"{lang}.json"
    if not p.is_file():
        return {}
    try:
        st = p.stat()
        cached = _CUSTOM_PACK_CACHE.get(lang)
        if cached and cached[0] == st.st_mtime:
            return cached[1]
        loaded = json.loads(p.read_text(encoding="utf-8"))
        pack = {str(k): str(v) for k, v in loaded.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(loaded, dict) else {}
        _CUSTOM_PACK_CACHE[lang] = (st.st_mtime, pack)
        return pack
    except Exception:  # noqa: BLE001
        return {}


def _compile_template_regex(tmpl: str) -> re.Pattern[str] | None:
    parts = re.split(r"(\{[0-9]+\})", tmpl)
    if len(parts) < 2:
        return None
    ph_Indices = [idx for idx, p in enumerate(parts) if re.fullmatch(r"\{[0-9]+\}", p)]
    if not ph_Indices:
        return None
    last_ph_idx = ph_Indices[-1]
    is_trailing_ph = last_ph_idx == len(parts) - 1 or all(parts[j] == "" for j in range(last_ph_idx + 1, len(parts)))

    regex_chunks = ["^"]
    for idx, part in enumerate(parts):
        if re.fullmatch(r"\{[0-9]+\}", part):
            p_num = part[1:-1]
            if idx == last_ph_idx and is_trailing_ph:
                regex_chunks.append(f"(?P<g{p_num}>.*)")
            else:
                regex_chunks.append(f"(?P<g{p_num}>.*?)")
        else:
            regex_chunks.append(re.escape(part))
    regex_chunks.append("$")
    return re.compile("".join(regex_chunks))


def _get_catalog_module() -> Any:
    try:
        import i18n_catalog as _cat

        return _cat
    except Exception:  # noqa: BLE001
        return None


def _get_compiled_templates() -> list[tuple[re.Pattern[str], str, dict[str, str]]]:
    global _COMPILED_TEMPLATES
    with _COMPILED_LOCK:
        if _COMPILED_TEMPLATES is not None:
            return _COMPILED_TEMPLATES
        cat = _get_catalog_module()
        if cat is None:
            _COMPILED_TEMPLATES = []
            return _COMPILED_TEMPLATES
        raw_tmpls: dict[str, dict[str, str]] = getattr(cat, "TEMPLATE_CATALOG", {}) or {}
        compiled: list[tuple[int, re.Pattern[str], str, dict[str, str]]] = []
        for src_tmpl, trans_map in raw_tmpls.items():
            pat = _compile_template_regex(src_tmpl)
            if pat is not None and isinstance(trans_map, dict):
                lit_len = len(re.sub(r"\{[0-9]+\}", "", src_tmpl))
                compiled.append((lit_len, pat, src_tmpl, trans_map))
        # Match most specific (longest literal anchor) templates first
        compiled.sort(key=lambda item: (-item[0], item[2]))
        _COMPILED_TEMPLATES = [(pat, src_t, tmap) for _l, pat, src_t, tmap in compiled]
        return _COMPILED_TEMPLATES


def _pick_target_string(trans_map: dict[str, str], eff_lang: str, fallback_src: str, cat: Any) -> str | None:
    if eff_lang in trans_map and trans_map[eff_lang]:
        return trans_map[eff_lang]
    if eff_lang == "zh-TW":
        conv = getattr(cat, "to_traditional_chinese", None) if cat else None
        if callable(conv):
            return str(conv(fallback_src))
    # Phrase / compositional fallback for ja / ko / es / fr / de if English exists
    phrase_fn = getattr(cat, "translate_via_glossary", None) if cat else None
    if eff_lang in ("ja", "ko", "es", "fr", "de"):
        if callable(phrase_fn):
            via_g = phrase_fn(fallback_src, eff_lang, trans_map.get("en"))
            if via_g:
                return str(via_g)
        if "en" in trans_map and trans_map["en"]:
            return trans_map["en"]
    if "en" in trans_map and trans_map["en"] and eff_lang != "zh-CN":
        return trans_map["en"]
    return None


def _translate_single_segment(seg: str, eff_lang: str, custom_pack: dict[str, str], depth: int = 0) -> str:
    if not seg or depth > 3:
        return seg

    # Unwrap outer ANSI SGR color wrapper if present so colored badges inside f-strings translate cleanly
    ansi_m = _ANSI_WRAP_RE.match(seg)
    if ansi_m:
        pre_a, inner_a, post_a = ansi_m.group(1), ansi_m.group(2), ansi_m.group(3)
        if "\x1b[" not in inner_a:
            return f"{pre_a}{_translate_single_segment(inner_a, eff_lang, custom_pack, depth + 1)}{post_a}"

    if seg in custom_pack:
        return custom_pack[seg]

    m_dec = _UI_DECOR_RE.match(seg)
    if m_dec:
        lead, core, trail = m_dec.group(1), m_dec.group(2), m_dec.group(3)
    else:
        lead, core, trail = "", seg, ""

    if not core:
        return seg

    if core in custom_pack:
        return f"{lead}{custom_pack[core]}{trail}"

    if not _CJK_RE.search(core):
        return seg

    cat = _get_catalog_module()
    exact_cat: dict[str, dict[str, str]] = getattr(cat, "EXACT_CATALOG", {}) if cat else {}
    if core in exact_cat:
        picked = _pick_target_string(exact_cat[core], eff_lang, core, cat)
        if picked is not None:
            return f"{lead}{picked}{trail}"

    for pat, src_tmpl, trans_map in _get_compiled_templates():
        m = pat.match(core)
        if not m:
            continue
        target_tmpl = _pick_target_string(trans_map, eff_lang, src_tmpl, cat)
        if target_tmpl is None:
            continue
        gd = m.groupdict()
        max_idx = -1
        for gk in gd:
            if gk.startswith("g") and gk[1:].isdigit():
                max_idx = max(max_idx, int(gk[1:]))
        args: list[str] = []
        for idx in range(max_idx + 1):
            raw_val = gd.get(f"g{idx}", "")
            # Translate dynamic slot ONLY when its stripped core is an exact registered UI token (never mutate free text/titles)
            t_val = raw_val
            if raw_val:
                ansi_sub = _ANSI_WRAP_RE.match(raw_val)
                if ansi_sub and "\x1b[" not in ansi_sub.group(2):
                    sub_core = ansi_sub.group(2).strip()
                    if sub_core in custom_pack:
                        t_val = f"{ansi_sub.group(1)}{custom_pack[sub_core]}{ansi_sub.group(3)}"
                    elif sub_core in exact_cat:
                        picked_sub = _pick_target_string(exact_cat[sub_core], eff_lang, sub_core, cat)
                        if picked_sub is not None:
                            t_val = f"{ansi_sub.group(1)}{picked_sub}{ansi_sub.group(3)}"
                else:
                    sub_core = raw_val.strip()
                    if sub_core in custom_pack:
                        t_val = custom_pack[sub_core]
                    elif sub_core in exact_cat:
                        picked_sub = _pick_target_string(exact_cat[sub_core], eff_lang, sub_core, cat)
                        if picked_sub is not None:
                            t_val = picked_sub
            args.append(t_val)
        try:
            safe_tmpl = re.sub(r"\{(?![0-9]+\})", "{{", target_tmpl)
            safe_tmpl = re.sub(r"(?<!\{[0-9])(?<!\{[0-9][0-9])\}", "}}", safe_tmpl)
            rendered = safe_tmpl.format(*args)
            return f"{lead}{rendered}{trail}"
        except (IndexError, KeyError, ValueError):
            continue

    # Compositional UI glossary fallback ONLY when individual segments match anchored catalog entries (bounded depth)
    comp_fn = getattr(cat, "translate_structured_ui_line", None) if cat else None
    if callable(comp_fn) and depth < 2:
        comp_out = comp_fn(core, eff_lang, depth + 1)
        if comp_out and comp_out != core:
            return f"{lead}{comp_out}{trail}"

    return seg


def tr(text: str, *, lang: str | None = None) -> str:
    """Translate an agx UI string or formatted UI line into the active UI language."""
    if not text or not isinstance(text, str):
        return text
    eff_lang = normalize_lang_code(lang) if lang else get_ui_lang()
    if not eff_lang or eff_lang == "auto":
        eff_lang = get_ui_lang()

    custom_pack = _load_custom_pack(eff_lang)
    if eff_lang == "zh-CN" and not custom_pack:
        return text

    if text in custom_pack:
        return custom_pack[text]

    cat = _get_catalog_module()
    exact_cat: dict[str, dict[str, str]] = getattr(cat, "EXACT_CATALOG", {}) if cat else {}
    stripped = text.strip()
    if stripped and stripped in exact_cat:
        lead_ws = text[: len(text) - len(text.lstrip())]
        trail_ws = text[len(text.rstrip()) :]
        picked = _pick_target_string(exact_cat[stripped], eff_lang, stripped, cat)
        if picked is not None:
            return f"{lead_ws}{picked}{trail_ws}"

    if "\n" in text:
        return "\n".join(_translate_single_segment(line, eff_lang, custom_pack, 0) for line in text.split("\n"))
    return _translate_single_segment(text, eff_lang, custom_pack, 0)


def localize_argparse(parser: argparse.ArgumentParser, *, lang: str | None = None) -> argparse.ArgumentParser:
    """Recursively localize an ArgumentParser tree and patch argparse section headings."""
    eff_lang = normalize_lang_code(lang) if lang else get_ui_lang()
    if not eff_lang or eff_lang == "auto":
        eff_lang = get_ui_lang()

    orig_gettext = gettext.gettext

    def _agx_argparse_gettext(message: str) -> str:
        cur_l = get_ui_lang()
        row = _ARGPARSE_HEADINGS.get(message)
        if row:
            return row.get(cur_l) or row.get("en") or message
        return orig_gettext(message)

    argparse._ = _agx_argparse_gettext  # type: ignore[attr-defined]

    visited: set[int] = set()

    def _walk(p: argparse.ArgumentParser) -> None:
        if id(p) in visited:
            return
        visited.add(id(p))
        if p.description:
            p.description = tr(p.description, lang=eff_lang)
        if p.epilog:
            p.epilog = tr(p.epilog, lang=eff_lang)
        for group in getattr(p, "_action_groups", ()):
            if getattr(group, "title", None):
                row = _ARGPARSE_HEADINGS.get(str(group.title))
                if row:
                    group.title = row.get(eff_lang) or row.get("en") or group.title
                else:
                    group.title = tr(str(group.title), lang=eff_lang)
            if getattr(group, "description", None):
                group.description = tr(str(group.description), lang=eff_lang)
        for act in getattr(p, "_actions", ()):
            if getattr(act, "help", None) and act.help != argparse.SUPPRESS:
                if act.help == "show this help message and exit":
                    row = _ARGPARSE_HEADINGS["show this help message and exit"]
                    act.help = row.get(eff_lang) or row["en"]
                else:
                    # Escape `%` only if needed when raw `%` isn't already `%%`
                    translated_h = tr(str(act.help), lang=eff_lang)
                    act.help = re.sub(r"%(?!%|\([a-zA-Z_]+\))", "%%", translated_h)
            if isinstance(act, argparse._SubParsersAction):
                for choice_act in getattr(act, "_choices_actions", ()):
                    if getattr(choice_act, "help", None):
                        ch_h = tr(str(choice_act.help), lang=eff_lang)
                        choice_act.help = re.sub(r"%(?!%|\([a-zA-Z_]+\))", "%%", ch_h)
                for sub_p in act.choices.values():
                    _walk(sub_p)

    _walk(parser)
    return parser


def export_locale_catalog(target_lang: str) -> dict[str, str]:
    """Export all extracted UI strings and templates as a flat JSON dictionary for community translation."""
    norm = normalize_lang_code(target_lang) or "en"
    if norm == "auto":
        norm = "en"
    cat = _get_catalog_module()
    out: dict[str, str] = {}
    if cat is None:
        return out
    exact_cat: dict[str, dict[str, str]] = getattr(cat, "EXACT_CATALOG", {}) or {}
    tmpl_cat: dict[str, dict[str, str]] = getattr(cat, "TEMPLATE_CATALOG", {}) or {}
    for k in sorted(exact_cat.keys()):
        if norm == "zh-CN":
            out[k] = k
        else:
            out[k] = _pick_target_string(exact_cat[k], norm, k, cat) or exact_cat[k].get("en", k)
    for k in sorted(tmpl_cat.keys()):
        if norm == "zh-CN":
            out[k] = k
        else:
            out[k] = _pick_target_string(tmpl_cat[k], norm, k, cat) or tmpl_cat[k].get("en", k)
    return out


def _cmd_lang(args: argparse.Namespace) -> int:
    import agx_cli as ga
    import user_config as uc

    pal = ga.get_palette(args)
    target = (args.lang_target or "").strip()

    if target.lower() == "export":
        exp_code = normalize_lang_code(args.export_code or "en") or "en"
        data = export_locale_catalog(exp_code)
        payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            out_p = Path(args.output).expanduser().resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(payload, encoding="utf-8")
            print(pal.ok(tr(f"✓ 已导出语言包模板 ({len(data)} 条文案): {out_p}")))
        else:
            sys.stdout.write(payload)
        return 0

    if not target or target.lower() in ("show", "list", "status"):
        cur_lang, src = resolve_ui_lang_with_source()
        raw_cfg = str(((uc.load_raw_disk_config().get("ui") or {}).get("lang")) or "auto")
        print(pal.header(tr("agx 界面语言设置 (CLI / TUI / MCP / 插件下拉菜单)")))
        print(pal.meta(tr(f"当前生效语言: {cur_lang} ({LANG_DISPLAY_NAMES.get(cur_lang, cur_lang)}) | 来源={src} | 配置项 ui.lang={raw_cfg}")))
        print("")
        for code in SUPPORTED_LANGS:
            mark = "✦" if (code == cur_lang and raw_cfg != "auto") or (code == "auto" and raw_cfg == "auto") else " "
            eff_note = f" -> {cur_lang}" if code == "auto" else ""
            print(f"  {pal.accent(mark)} {pal.model(f'{code:8s}')}  {LANG_DISPLAY_NAMES.get(code, code)}{eff_note}")
        custom_dir = _get_locales_dir()
        print("")
        print(pal.meta(tr(f"切换示例: `agx lang en` | `agx lang zh-CN` | `agx lang ja` | `agx lang auto` | 单次运行 `--lang en` | 自定义语言目录 `{custom_dir}`")))
        return 0

    if not is_valid_lang_choice(target):
        valid_s = ", ".join(SUPPORTED_LANGS)
        print(pal.error(tr(f"不支持的语言代码 `{target}`。可选内置语言: {valid_s}（或在 ~/.config/agx/locales/<code>.json 放置自定义语言包）")), file=sys.stderr)
        return 1

    norm_code = normalize_lang_code(target)
    set_ui_lang(norm_code)
    cfg_p, saved_val = uc.set_config_value("ui.lang", norm_code)
    eff_now, _ = resolve_ui_lang_with_source()
    disp = LANG_DISPLAY_NAMES.get(eff_now, eff_now)
    print(pal.ok(tr(f"✓ 已切换界面语言为 {saved_val} ({disp}) ({cfg_p})")))
    return 0


def register_lang_subparser(
    subparsers: argparse._SubParsersAction[Any],
    add_color_fn: Callable[[argparse.ArgumentParser], None],
) -> None:
    p_lang = subparsers.add_parser(
        "lang",
        allow_abbrev=False,
        help="查看、切换或导出终端/TUI/MCP 多语言界面语言 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    )
    p_lang.add_argument(
        "lang_target",
        nargs="?",
        default="show",
        help="语言代码 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)，或 `export` 导出全量文案 JSON",
    )
    p_lang.add_argument("export_code", nargs="?", default="en", help="配合 `agx lang export <code>` 指定导出目标语言代码")
    p_lang.add_argument("-o", "--output", default="", help="配合 `export` 将语言包写入指定 JSON 文件路径")
    add_color_fn(p_lang)
    p_lang.set_defaults(func=_cmd_lang)
