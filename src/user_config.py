#!/usr/bin/env python3
"""agx 统一用户配置中心（`~/.config/agx/config.json` + `AGX_*` 环境变量覆盖 + `agx config` 命令）。

设计目标：
- 将所有与特定 Google 账号订阅档位（Ultra / Pro / Free / Workspace）、是否开通 `/agent` 沙盒、多账号槽位 `authuser`、
  本地浏览器与 Profile、网络代理（解决 GUI MCP 子进程不继承终端代理问题）、Locale/Timezone、网关端口、本地反代地址
  以及 BG3 协议签名相关的参数，彻底从源码硬编码中解耦。
- 默认采用动态自适应策略（`auto` / `auto-best`）：根据当前登录账号 `otAQ7b` 实时下发的 `available_models` 与页面能力自动匹配最优档位，
  同时允许任意用户通过 `agx config set <key> <value>` 或环境变量显式覆盖。

依赖要求：仅使用 Python 3 标准库。
"""

from __future__ import annotations

import argparse
import copy
try:
    import fcntl
except ImportError:  # Windows: POSIX-only module
    import agx_fcntl_win as fcntl  # type: ignore[no-redef]
import json
import os
import sys
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

DEFAULT_USER_CONFIG: dict[str, Any] = {
    "ui": {
        "lang": "auto",
        "svg_render": "auto",
        "save_generated_images": True,
    },
    "auth": {
        "browser": "auto",
        "profile": "",
        "authuser": "auto",
        "auto_refresh": True,
        "page_path": "auto",
    },
    "defaults": {
        "model": "auto-best",
        "mode_id": "",
        "effort": "high",
        "mode": "webchannel",
        "feature_mode": "auto",
        "routing_variant_id": "",
        "auto_downgrade_model": True,
    },
    "tier_mapping": {
        "flagship": "auto",
        "coding": "auto",
        "fast": "auto",
    },
    "network": {
        "proxy": "",
        "origin": "https://gemini.google.com",
        "pa_host": "",
        "user_agent": "auto",
        "locale": "auto",
        "timezone": "auto",
        "connect_timeout": 25,
        "stream_timeout": 600,
    },
    "gateway": {
        "host": "127.0.0.1",
        "port": 18080,
        "project": "agx-local",
        "location": "global",
        "expose_preset_aliases": True,
    },
    "mcp_http": {
        "host": "127.0.0.1",
        "port": 18088,
        "idle_timeout_minutes": 60,
        "reverse_proxy_upstream": "",
    },
    "protocol": {
        "rpc_prefix": "",
        "default_bl": "boq_gemini-web-uiserver_20261120.16_p0",
        "gql_sub_signature": "2//jkyLeqbh5nmFyM/1TSaWdaQv9jYNtCq858xN60Xi+M=",
        "gql_operation_name": "graphqlSubscriptionChatTransportSubscription",
        "client_capabilities_ids": [4, 33, 22, 6, 16, 19, 20, 38],
    },
}

ENV_OVERRIDES: tuple[tuple[str, tuple[str, str], str], ...] = (
    ("AGX_LANG", ("ui", "lang"), "str"),
    ("AGX_SVG_RENDER", ("ui", "svg_render"), "str"),
    ("AGX_SAVE_GENERATED_IMAGES", ("ui", "save_generated_images"), "bool"),
    ("AGX_BROWSER", ("auth", "browser"), "str"),
    ("AGX_BROWSER_PROFILE", ("auth", "profile"), "str"),
    ("AGX_AUTHUSER", ("auth", "authuser"), "str"),
    ("AGX_AUTO_REFRESH", ("auth", "auto_refresh"), "bool"),
    ("AGX_PAGE_PATH", ("auth", "page_path"), "str"),
    ("AGX_DEFAULT_MODEL", ("defaults", "model"), "str"),
    ("AGX_DEFAULT_MODE_ID", ("defaults", "mode_id"), "str"),
    ("AGX_DEFAULT_EFFORT", ("defaults", "effort"), "str"),
    ("AGX_DEFAULT_TRANSPORT", ("defaults", "mode"), "str"),
    ("AGX_FEATURE_MODE", ("defaults", "feature_mode"), "str"),
    ("AGX_AUTO_DOWNGRADE_MODEL", ("defaults", "auto_downgrade_model"), "bool"),
    ("AGX_TIER_FLAGSHIP", ("tier_mapping", "flagship"), "str"),
    ("AGX_TIER_CODING", ("tier_mapping", "coding"), "str"),
    ("AGX_TIER_FAST", ("tier_mapping", "fast"), "str"),
    ("AGX_PROXY", ("network", "proxy"), "str"),
    ("AGX_ORIGIN", ("network", "origin"), "str"),
    ("AGX_PA_HOST", ("network", "pa_host"), "str"),
    ("AGX_USER_AGENT", ("network", "user_agent"), "str"),
    ("AGX_LOCALE", ("network", "locale"), "str"),
    ("AGX_TIMEZONE", ("network", "timezone"), "str"),
    ("AGX_CONNECT_TIMEOUT", ("network", "connect_timeout"), "int"),
    ("AGX_STREAM_TIMEOUT", ("network", "stream_timeout"), "int"),
    ("AGX_GATEWAY_HOST", ("gateway", "host"), "str"),
    ("AGX_GATEWAY_PORT", ("gateway", "port"), "int"),
    ("AGX_MCP_HTTP_HOST", ("mcp_http", "host"), "str"),
    ("AGX_MCP_HTTP_PORT", ("mcp_http", "port"), "int"),
    ("AGX_REVERSE_PROXY_UPSTREAM", ("mcp_http", "reverse_proxy_upstream"), "str"),
    ("AGX_RPC_PREFIX", ("protocol", "rpc_prefix"), "str"),
    ("AGX_DEFAULT_BL", ("protocol", "default_bl"), "str"),
    ("AGX_GQL_SIGNATURE", ("protocol", "gql_sub_signature"), "str"),
    ("AGX_GQL_OPERATION", ("protocol", "gql_operation_name"), "str"),
)

_CFG_MEM_LOCK = threading.RLock()
_CFG_FLOCK_DEPTH = 0


def get_config_dir() -> Path:
    env_home = os.environ.get("AGX_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser().resolve()
    import agx_cli as ga

    return ga.BASE_DIR


def get_config_path() -> Path:
    return get_config_dir() / "config.json"


def _get_lock_path() -> Path:
    return get_config_dir() / ".user_config.lock"


@contextmanager
def _config_flock() -> Iterator[None]:
    global _CFG_FLOCK_DEPTH
    with _CFG_MEM_LOCK:
        fd: int | None = None
        if _CFG_FLOCK_DEPTH == 0:
            lp = _get_lock_path()
            lp.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(lp), os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0), 0o600)
            try:
                os.chmod(lp, 0o600)
            except OSError:
                pass
            fcntl.flock(fd, fcntl.LOCK_EX)
        _CFG_FLOCK_DEPTH += 1
        try:
            yield
        finally:
            _CFG_FLOCK_DEPTH -= 1
            if _CFG_FLOCK_DEPTH == 0 and fd is not None:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                finally:
                    os.close(fd)


def _parse_bool(raw: Any) -> bool:
    if isinstance(raw, bool):
        return raw
    s = str(raw or "").strip().lower()
    if s in ("1", "true", "yes", "on", "y"):
        return True
    if s in ("0", "false", "no", "off", "n"):
        return False
    raise ValueError(f"无法将 {raw!r} 解析为布尔值（支持 true/false/1/0/on/off）。")


def _coerce_value(template_val: Any, raw_val: Any, dot_key: str) -> Any:
    if isinstance(template_val, bool):
        return _parse_bool(raw_val)
    if isinstance(template_val, int):
        try:
            val_i = int(str(raw_val).strip())
        except (TypeError, ValueError) as exc:
            raise ValueError(f"配置项 `{dot_key}` 需要整数，收到: {raw_val!r}") from exc
        if dot_key.endswith(".port") and not (1 <= val_i <= 65535):
            raise ValueError(f"配置项 `{dot_key}` 端口范围必须为 1-65535，收到: {val_i}")
        if "timeout" in dot_key and val_i < 0:
            raise ValueError(f"配置项 `{dot_key}` 不能为负数。")
        return val_i
    if isinstance(template_val, list):
        if isinstance(raw_val, list):
            items = raw_val
        else:
            s = str(raw_val or "").strip()
            if s.startswith("["):
                loaded = json.loads(s)
                if not isinstance(loaded, list):
                    raise ValueError(f"配置项 `{dot_key}` 需要 JSON 数组或逗号分隔整数。")
                items = loaded
            else:
                items = [p.strip() for p in s.split(",") if p.strip()]
        if template_val and isinstance(template_val[0], int):
            return [int(x) for x in items]
        return [str(x) for x in items]
    val_s = str(raw_val if raw_val is not None else "").strip()
    _validate_enum_constraints(dot_key, val_s)
    return val_s


def _validate_enum_constraints(dot_key: str, val_s: str) -> None:
    low = val_s.lower()
    if dot_key == "auth.browser":
        allowed = ("auto", "chrome", "canary", "chromium", "brave", "edge", "arc", "browseros", "cdp")
        if low not in allowed:
            raise ValueError(f"`auth.browser` 仅支持: {', '.join(allowed)}")
    elif dot_key == "auth.page_path":
        if low not in ("auto", "/agent", "/app", "agent", "app"):
            raise ValueError("`auth.page_path` 仅支持: auto, /agent, /app")
    elif dot_key == "auth.authuser":
        if low != "auto" and not val_s.isdigit():
            raise ValueError("`auth.authuser` 仅支持 `auto` 或非负整数（如 0, 1, 2）")
    elif dot_key == "defaults.mode":
        if low not in ("http", "webchannel"):
            raise ValueError("`defaults.mode` 仅支持: http, webchannel")
    elif dot_key == "defaults.feature_mode":
        if low not in ("auto", "remy", "janus", "vesper", "image", "image_gen", "chat", "standard", "none"):
            raise ValueError("`defaults.feature_mode` 仅支持: auto, remy, janus, vesper, image, image_gen, chat")


def load_raw_disk_config() -> dict[str, Any]:
    """仅读取磁盘上的用户显式覆写字典（未设置的键不包含在内）。"""
    with _config_flock():
        p = get_config_path()
        if not p.is_file():
            return {}
        try:
            loaded = json.loads(p.read_text(encoding="utf-8"))
            return loaded if isinstance(loaded, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}


def save_raw_disk_config(raw_overrides: dict[str, Any]) -> Path:
    """以 0600 权限原子保存用户配置覆写文件。"""
    with _config_flock():
        p = get_config_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.tmp.{os.getpid()}.{uuid.uuid4().hex[:6]}")
        text = json.dumps(raw_overrides, ensure_ascii=False, indent=2) + "\n"
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
        try:
            os.write(fd, text.encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)
        os.chmod(tmp, 0o600)
        os.replace(tmp, p)
        os.chmod(p, 0o600)
        return p


def load_effective_config(*, include_env: bool = True) -> dict[str, Any]:
    """返回合并后的完整有效配置：内置默认值 < config.json < AGX_* 环境变量。"""
    merged = copy.deepcopy(DEFAULT_USER_CONFIG)
    disk = load_raw_disk_config()
    for sec_k, sec_default in DEFAULT_USER_CONFIG.items():
        disk_sec = disk.get(sec_k)
        if not isinstance(sec_default, dict) or not isinstance(disk_sec, dict):
            continue
        for item_k, tmpl_v in sec_default.items():
            if item_k in disk_sec and disk_sec[item_k] is not None:
                try:
                    merged[sec_k][item_k] = _coerce_value(tmpl_v, disk_sec[item_k], f"{sec_k}.{item_k}")
                except ValueError:
                    pass

    if include_env:
        for env_name, (sec_k, item_k), _kind in ENV_OVERRIDES:
            raw_env = os.environ.get(env_name, "").strip()
            if not raw_env:
                continue
            tmpl_v = DEFAULT_USER_CONFIG[sec_k][item_k]
            try:
                merged[sec_k][item_k] = _coerce_value(tmpl_v, raw_env, f"{sec_k}.{item_k}")
            except ValueError:
                pass
    return merged


def resolve_dot_key(dot_key: str) -> tuple[str, str, Any]:
    parts = [p.strip() for p in (dot_key or "").strip().split(".") if p.strip()]
    if len(parts) != 2:
        valid_sections = ", ".join(DEFAULT_USER_CONFIG.keys())
        raise KeyError(f"配置键格式应为 `<section>.<key>`（可用分组: {valid_sections}），收到: {dot_key!r}")
    sec_k, item_k = parts[0], parts[1]
    if sec_k not in DEFAULT_USER_CONFIG or item_k not in DEFAULT_USER_CONFIG[sec_k]:
        valid_keys = [f"{s}.{k}" for s, d in DEFAULT_USER_CONFIG.items() for k in d]
        raise KeyError(f"未知的配置键 `{dot_key}`。支持的键包括: {', '.join(valid_keys)}")
    return sec_k, item_k, DEFAULT_USER_CONFIG[sec_k][item_k]


def set_config_value(dot_key: str, raw_value: Any) -> tuple[Path, Any]:
    sec_k, item_k, tmpl_v = resolve_dot_key(dot_key)
    coerced = _coerce_value(tmpl_v, raw_value, f"{sec_k}.{item_k}")
    if f"{sec_k}.{item_k}" == "ui.lang":
        import i18n as _i18n

        if not _i18n.is_valid_lang_choice(str(coerced)):
            valid_s = ", ".join(_i18n.SUPPORTED_LANGS)
            raise ValueError(_i18n.tr(f"不支持的语言代码 `{coerced}`。可选内置语言: {valid_s}"))
        coerced = _i18n.normalize_lang_code(str(coerced))
        _i18n.set_ui_lang(coerced)
    elif f"{sec_k}.{item_k}" == "ui.svg_render":
        norm_svg = str(coerced).strip().lower()
        if norm_svg not in ("auto", "ansi", "kitty", "iterm2", "off"):
            import i18n as _i18n

            raise ValueError(_i18n.tr("无效的 SVG 渲染模式，可选: auto / ansi / kitty / iterm2 / off"))
        coerced = norm_svg
    elif f"{sec_k}.{item_k}" == "auth.page_path" and coerced in ("agent", "app"):
        coerced = f"/{coerced}"
    elif f"{sec_k}.{item_k}" in ("auth.browser", "defaults.mode", "defaults.feature_mode"):
        coerced = str(coerced).lower()
    with _config_flock():
        disk = load_raw_disk_config()
        sec_obj = disk.get(sec_k)
        if not isinstance(sec_obj, dict):
            sec_obj = {}
            disk[sec_k] = sec_obj
        sec_obj[item_k] = coerced
        p = save_raw_disk_config(disk)
    if sec_k == "defaults":
        _clear_stale_state_default_key(item_k)
    return p, coerced


def unset_config_value(dot_key: str) -> tuple[Path, bool]:
    sec_k, item_k, _ = resolve_dot_key(dot_key)
    with _config_flock():
        disk = load_raw_disk_config()
        sec_obj = disk.get(sec_k)
        removed = False
        if isinstance(sec_obj, dict) and item_k in sec_obj:
            del sec_obj[item_k]
            if not sec_obj:
                del disk[sec_k]
            removed = True
        p = save_raw_disk_config(disk)
    if sec_k == "defaults":
        _clear_stale_state_default_key(item_k)
    elif f"{sec_k}.{item_k}" == "ui.lang":
        try:
            import i18n as _i18n

            _i18n.set_ui_lang("auto")
        except Exception:  # noqa: BLE001
            pass
    return p, removed


def _clear_stale_state_default_key(item_k: str) -> None:
    """当用户通过 `agx config set/unset defaults.<key>` 更新默认配置时，同步清理 session_state.json 中同名的旧 `agx use` 残留键，避免旧状态反盖新配置。"""
    try:
        import agx_cli as ga

        with ga._state_flock():
            st = ga.load_state()
            saved = st.get("defaults")
            if isinstance(saved, dict) and item_k in saved:
                del saved[item_k]
                if not saved:
                    st.pop("defaults", None)
                ga.save_state(st)
    except Exception:  # noqa: BLE001
        pass


def clear_disk_defaults_keys(keys: Any = None) -> None:
    """当用户通过 `agx use` 或 `agx_mcp_model(update_global=True)` 修改默认配置时，同步清理 config.json 中同名的 `defaults.<key>` 覆写，保持双向一致。"""
    try:
        with _config_flock():
            disk = load_raw_disk_config()
            sec_obj = disk.get("defaults")
            if not isinstance(sec_obj, dict):
                return
            if keys is None:
                disk.pop("defaults", None)
                save_raw_disk_config(disk)
                return
            mutated = False
            for k in keys:
                if k in sec_obj:
                    del sec_obj[k]
                    mutated = True
            if mutated:
                if not sec_obj:
                    disk.pop("defaults", None)
                save_raw_disk_config(disk)
    except Exception:  # noqa: BLE001
        pass


def default_platform_user_agent() -> str:
    """按运行操作系统自动匹配干净的现代 Chrome User-Agent，避免 Linux/Windows 发送硬编码 macOS 指纹。"""
    if sys.platform.startswith("linux"):
        return (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
        )
    if sys.platform in ("win32", "cygwin"):
        return (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
        )
    return (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
    )


def _cmd_config(args: argparse.Namespace) -> int:
    import agx_cli as ga
    import i18n as _i18n

    pal = ga.get_palette(args)
    action = args.config_action or "show"

    if action == "path":
        print(str(get_config_path()))
        return 0

    if action == "init":
        p = get_config_path()
        if p.is_file() and not args.force:
            print(pal.warn(f"配置文件已存在: {p}（如需重置为完整默认模板请加 --force 或用 `agx config reset`）"))
            return 0
        save_raw_disk_config(copy.deepcopy(DEFAULT_USER_CONFIG))
        print(pal.ok(f"✓ 已生成默认用户配置文件: {p} (权限 0600)"))
        return 0

    if action == "reset":
        p = save_raw_disk_config({})
        print(pal.ok(f"✓ 已清空自定义覆盖项，恢复全部自适应默认配置 ({p})"))
        return 0

    if action == "get":
        if not args.key:
            print(pal.error("请指定要读取的配置键，例如: `agx config get defaults.model`"), file=sys.stderr)
            return 1
        try:
            sec_k, item_k, _ = resolve_dot_key(args.key)
        except KeyError as exc:
            print(pal.error(str(exc)), file=sys.stderr)
            return 1
        cfg = load_effective_config(include_env=True)
        val = cfg[sec_k][item_k]
        if isinstance(val, (dict, list)):
            print(json.dumps(val, ensure_ascii=False))
        elif isinstance(val, bool):
            print("true" if val else "false")
        else:
            print(str(val))
        return 0

    if action == "set":
        if not args.key or args.value is None:
            print(pal.error("用法: `agx config set <section.key> <value>`，例如 `agx config set network.proxy http://127.0.0.1:7890`"), file=sys.stderr)
            return 1
        try:
            p, new_val = set_config_value(args.key, args.value)
        except (KeyError, ValueError, json.JSONDecodeError) as exc:
            print(pal.error(str(exc)), file=sys.stderr)
            return 1
        print(pal.ok(f"✓ 已写入配置 `{args.key}` = {json.dumps(new_val, ensure_ascii=False)} ({p}, 0600)"))
        return 0

    if action == "unset":
        if not args.key:
            print(pal.error("用法: `agx config unset <section.key>`"), file=sys.stderr)
            return 1
        try:
            p, removed = unset_config_value(args.key)
        except KeyError as exc:
            print(pal.error(str(exc)), file=sys.stderr)
            return 1
        if removed:
            print(pal.ok(f"✓ 已移除 `{args.key}` 的自定义值，恢复自适应默认 ({p})"))
        else:
            print(pal.meta(f"• `{args.key}` 当前未设置自定义覆盖。"))
        return 0

    # show
    eff = load_effective_config(include_env=True)
    disk = load_raw_disk_config()
    p = get_config_path()
    if getattr(args, "json", False):
        out = {
            "config_path": str(p),
            "exists": p.is_file(),
            "effective": eff,
            "user_overrides": disk,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    state = ga.load_state()
    best_model, best_effort = ga.pick_best_account_model(state)
    agent_sup = state.get("agent_supported", True)
    exists_note = _i18n.tr(" · 已存在") if p.is_file() else _i18n.tr(" · 使用自适应默认")
    sandbox_note = _i18n.tr("已支持") if agent_sup else _i18n.tr("未开通(自动回退 /app 标准对话)")
    print(pal.header(_i18n.tr(f"agx 用户配置中心 ({p}{exists_note})")))
    print(
        pal.meta(
            _i18n.tr(
                f"当前账号动态自适应诊断: 最优可用模型={best_model} (effort={best_effort}) | "
                f"/agent 沙盒={sandbox_note} | "
                f"实时模型数={len(state.get('available_models') or [])}"
            )
        )
    )
    print("")
    for sec_k, sec_dict in eff.items():
        print(pal.bold(f"[{sec_k}]"))
        disk_sec = disk.get(sec_k) if isinstance(disk.get(sec_k), dict) else {}
        for item_k, val in sec_dict.items():
            is_custom = item_k in disk_sec
            val_disp = ga.mask_secret(str(val), False) if (item_k == "proxy" and "@" in str(val) and not getattr(args, "show_secrets", False)) else json.dumps(val, ensure_ascii=False)
            tag = pal.ok(_i18n.tr(" (用户自定义)")) if is_custom else pal.meta(_i18n.tr(" (默认)"))
            print(f"  {sec_k}.{item_k:26s} = {pal.model(val_disp) if is_custom else val_disp}{tag}")
        print("")
    print(pal.meta("常用修改示例:"))
    print(pal.meta("  agx config set auth.browser auto                 # 自动扫描 Chrome/Arc/Brave/Edge 登录态"))
    print(pal.meta("  agx config set auth.authuser 1                   # 绑定多账号 /u/1 槽位"))
    print(pal.meta("  agx config set defaults.model auto-best          # 按账号订阅自动匹配最高可用模型 (Ultra->Pro->Fast)"))
    print(pal.meta("  agx config set network.proxy http://127.0.0.1:7890 # 为 CLI 与 GUI MCP 子进程统一配置代理"))
    return 0


def register_config_subparser(
    subparsers: argparse._SubParsersAction[Any],
    add_color_fn: Callable[[argparse.ArgumentParser], None],
) -> None:
    p_cfg = subparsers.add_parser(
        "config",
        allow_abbrev=False,
        help="查看或修改账号自适应、浏览器/多账号、代理、模型档位映射与端口配置 (~/.config/agx/config.json)",
    )
    p_cfg.add_argument(
        "config_action",
        nargs="?",
        default="show",
        choices=("show", "get", "set", "unset", "init", "reset", "path"),
        help="动作: show(查看) / get(读取单项) / set(修改单项) / unset(恢复单项默认) / init(落盘模板) / reset(重置全部) / path(路径)",
    )
    p_cfg.add_argument("key", nargs="?", default="", help="配置键（如 defaults.model / auth.browser / network.proxy / tier_mapping.flagship）")
    p_cfg.add_argument("value", nargs="?", default=None, help="配置值（配合 set 使用）")
    p_cfg.add_argument("--json", action="store_true", help="配合 show 以纯 JSON 输出完整有效配置")
    p_cfg.add_argument("--force", action="store_true", help="配合 init 强制覆盖重写默认模板")
    p_cfg.add_argument("--show-secrets", action="store_true", help="显示含凭据的代理 URL 明文")
    add_color_fn(p_cfg)
    p_cfg.set_defaults(func=_cmd_config)
