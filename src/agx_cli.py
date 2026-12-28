#!/usr/bin/env python3
"""基于 BG3 GraphQL 纯 JSON 与 WebChannel 协议的 agx 命令行工具。

依赖要求：仅使用 Python 3 标准库与系统 `curl` 命令。
"""

from __future__ import annotations

import argparse
import base64
import codecs
import concurrent.futures
try:
    import fcntl
except ImportError:  # Windows: POSIX-only module
    import agx_fcntl_win as fcntl  # type: ignore[no-redef]
import hashlib
import ipaddress
import json
import os
import random
import re
import selectors
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.parse
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

_O_BINARY = getattr(os, "O_BINARY", 0)


def _configure_win32_utf8_stdio() -> None:
    """在 Windows 下将非 UTF-8 的标准输出/错误流重配置为 UTF-8，免疫 cp936/cp1252 管道重定向 UnicodeEncodeError。"""
    if sys.platform != "win32":
        return
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconf = getattr(stream, "reconfigure", None)
        if not callable(reconf):
            continue
        cur_enc = str(getattr(stream, "encoding", "") or "").lower().replace("-", "").replace("_", "")
        if cur_enc != "utf8":
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass


_configure_win32_utf8_stdio()


def get_self_entrypoint_path() -> Path:
    """获取当前程序的可执行入口路径（兼容源码文件直接运行与 zipapp 单文件二进制归档运行）。"""
    loader_archive = getattr(globals().get("__loader__"), "archive", None)
    if loader_archive:
        return Path(str(loader_archive)).resolve()
    p = Path(__file__).resolve()
    for anc in (p, *p.parents):
        if anc.is_file():
            return anc
    return p


def _is_bundled_archive() -> bool:
    if getattr(globals().get("__loader__"), "archive", None):
        return True
    return not Path(__file__).resolve().is_file()


SCRIPT_DIR = Path(__file__).resolve().parent
if not _is_bundled_archive() and str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import i18n


def _tighten_win32_user_acl(path: Path) -> None:
    """仅在 Windows 下通过 icacls 收紧配置目录与密钥文件的 NTFS ACL 为当前用户独享访问（PR #9：限定 USERDOMAIN 防止同名主机账户误锁）。"""
    if sys.platform != "win32":
        return
    user = os.environ.get("USERNAME", "").strip()
    if not user:
        return
    domain = os.environ.get("USERDOMAIN", "").strip()
    principal = f"{domain}\\{user}" if domain and "\\" not in user else user
    try:
        is_dir = path.is_dir()
        grant_spec = f"{principal}:(OI)(CI)F" if is_dir else f"{principal}:F"
        subprocess.run(
            ["icacls", str(path), "/inheritance:r", "/grant:r", grant_spec],
            capture_output=True,
            timeout=5,
            check=False,
        )
    except Exception:  # noqa: BLE001
        pass


class _Win32PipeSelector:
    """Windows 命名/匿名管道非阻塞可读轮询器（64 位 HANDLE 安全，兼容 selectors.BaseSelector 接口）。"""

    def __init__(self, fd: int) -> None:
        import ctypes
        from ctypes import wintypes
        import msvcrt

        self._ctypes = ctypes
        self._wintypes = wintypes
        self._handle = wintypes.HANDLE(msvcrt.get_osfhandle(fd))
        peek_fn = ctypes.windll.kernel32.PeekNamedPipe
        peek_fn.argtypes = [
            wintypes.HANDLE,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
            ctypes.POINTER(wintypes.DWORD),
            ctypes.POINTER(wintypes.DWORD),
        ]
        peek_fn.restype = wintypes.BOOL
        self._peek = peek_fn

    def select(self, timeout: float | None = None) -> list[bool]:
        wait_budget = 0.0 if timeout is None else max(0.0, float(timeout))
        deadline = time.monotonic() + wait_budget
        avail = self._wintypes.DWORD(0)
        while True:
            ok = self._peek(self._handle, None, 0, None, self._ctypes.byref(avail), None)
            if not ok or avail.value > 0:
                return [True]
            if timeout is not None:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    return []
                time.sleep(min(0.015, rem))
            else:
                time.sleep(0.015)

    def close(self) -> None:
        return None


def _pipe_selector(fd: int) -> Any:
    """跨平台子进程管道可读选择器：POSIX 走 DefaultSelector，Windows 走 PeekNamedPipe 轮询。"""
    if sys.platform != "win32":
        sel = selectors.DefaultSelector()
        sel.register(fd, selectors.EVENT_READ)
        return sel
    return _Win32PipeSelector(fd)


def _resolve_base_dir() -> Path:
    env_home = os.environ.get("AGX_HOME", "").strip()
    if env_home:
        d = Path(env_home).expanduser().resolve()
    elif not _is_bundled_archive() and (
        (SCRIPT_DIR / "cookie.txt").exists() or (SCRIPT_DIR / "session_state.json").exists()
    ):
        d = SCRIPT_DIR
    else:
        xdg_cfg = os.environ.get("XDG_CONFIG_HOME", "").strip()
        cfg_root = Path(xdg_cfg).expanduser().resolve() if xdg_cfg else (Path.home() / ".config")
        d = cfg_root / "agx"
    try:
        existed = d.exists()
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)
        if not existed:
            _tighten_win32_user_acl(d)
    except OSError:
        pass
    return d


def _detect_local_timezone() -> str:
    tz_env = os.environ.get("TZ", "").strip().lstrip(":")
    if tz_env and "/" in tz_env and not tz_env.startswith("/"):
        return tz_env
    try:
        real_lt = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in real_lt:
            cand = real_lt.split("zoneinfo/", 1)[1].strip("/")
            if cand and "/" in cand:
                return cand
    except OSError:
        pass
    return "UTC"


BASE_DIR = _resolve_base_dir()
COOKIE_FILE = BASE_DIR / "cookie.txt"
STATE_FILE = BASE_DIR / "session_state.json"
STATE_LOCK_FILE = BASE_DIR / ".session_state.lock"
ENV_FILE = BASE_DIR / "session.env"
REPL_HISTORY_FILE = BASE_DIR / ".repl_history"
_STATE_LOCK = threading.RLock()
_STATE_FLOCK_DEPTH = 0
_XSRF_LOCK = threading.RLock()


@contextmanager
def _state_flock() -> Iterator[None]:
    """可重入的进程内线程锁 + 跨进程 flock 排他文件锁，保护 session_state.json 并发读写。"""
    global _STATE_FLOCK_DEPTH
    with _STATE_LOCK:
        fd: int | None = None
        if _STATE_FLOCK_DEPTH == 0:
            STATE_LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(STATE_LOCK_FILE), os.O_CREAT | os.O_RDWR | _O_BINARY, 0o600)
            try:
                os.chmod(STATE_LOCK_FILE, 0o600)
            except OSError:
                pass
            fcntl.flock(fd, fcntl.LOCK_EX)
        _STATE_FLOCK_DEPTH += 1
        try:
            yield
        finally:
            _STATE_FLOCK_DEPTH -= 1
            if _STATE_FLOCK_DEPTH == 0 and fd is not None:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                finally:
                    os.close(fd)

AGX_VERSION = "1.2.0"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
)


def inspect_posix_pid(pid: int) -> tuple[bool, str | None]:
    """检测 POSIX 进程是否真正存活（剔除 `Z` 僵尸与 `X` 死亡态）并返回其命令行。

    Linux 优先零子进程读取 `/proc/<pid>/status` 与 `/proc/<pid>/cmdline`（兼容无 `ps` 的精简容器并避免
    容器内无 `--init` 时将已终止的 `Z (zombie)` 守护进程误判为存活）；macOS/BSD 回退 `ps -o state=,command=`。
    返回 `(alive, cmdline)`；若进程存活但当前环境/权限无法读取命令行，`cmdline` 为 `None`。
    """
    if not isinstance(pid, int) or pid <= 0:
        return False, None

    waitpid_fn = getattr(os, "waitpid", None)
    wnohang = getattr(os, "WNOHANG", 1)
    if callable(waitpid_fn):
        try:
            wpid, _ = waitpid_fn(pid, wnohang)
            if wpid == pid:
                return False, None
        except OSError:
            pass

    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False, None
    except PermissionError:
        pass
    except OSError:
        return False, None

    proc_dir = Path("/proc") / str(pid)
    status_file = proc_dir / "status"
    if sys.platform.startswith("linux") and Path("/proc").is_dir():
        try:
            status_txt = status_file.read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            return False, None
        except PermissionError:
            return True, None
        except OSError:
            return False, None

        for line in status_txt.splitlines():
            if line.startswith("State:"):
                state_code = line.split(":", 1)[1].strip()[:1].upper()
                if state_code in ("Z", "X"):
                    return False, None
                break

        try:
            raw_cmd = (proc_dir / "cmdline").read_bytes()
            cmd_txt = raw_cmd.replace(b"\x00", b" ").decode("utf-8", errors="replace").strip()
            return True, cmd_txt
        except FileNotFoundError:
            return False, None
        except OSError:
            return True, None

    try:
        proc = subprocess.run(
            ["ps", "-p", str(pid), "-o", "state=,command="],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if proc.returncode != 0:
            return False, None
        out = (proc.stdout or "").strip()
        if not out:
            return False, None
        first_line = out.splitlines()[0].strip()
        parts = first_line.split(None, 1)
        state_tok = parts[0].upper() if parts else ""
        if state_tok.startswith(("Z", "X")):
            return False, None
        cmd_str = parts[1].strip() if len(parts) > 1 else ""
        return True, cmd_str
    except FileNotFoundError:
        return True, None
    except Exception:  # noqa: BLE001
        return True, None
ORIGIN = "https://gemini.google.com"
DEFAULT_RPC_PREFIX = "/_/BardChatUi"

DEFAULT_BL = "boq_gemini-web-uiserver_20261120.16_p0"
DEFAULT_API_KEY = ""
DEFAULT_PA_HOST = "https://geminiweb-pa.clients6.google.com"
DEFAULT_UPLOAD_URL = "https://push.clients6.google.com/upload/"
DEFAULT_UPLOAD_FEED = "feeds/mcudyrk2a4khkz"
DEFAULT_UPLOAD_PCTX = "CgcSBWjK7pYx"
DEFAULT_UPLOAD_TENANT = "bard-storage"
_ALLOWED_UPLOAD_HOSTS = frozenset({
    "push.clients6.google.com",
    "contribution-qw.usercontent.google.com",
    "contribution-rt.usercontent.google.com",
})
MAX_MEDIA_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_IMAGE_UPLOAD_BYTES = MAX_MEDIA_UPLOAD_BYTES
_SCOTTY_BLOB_TTL_SECONDS = 6 * 3600
_SCOTTY_BLOB_MAX_ENTRIES = 256
_SCOTTY_CACHE_LOCK = threading.Lock()
_SCOTTY_BLOB_CACHE: dict[tuple[str, str, str], tuple[str, float]] = {}
_MEDIA_MIME_EXT: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/bmp": ".bmp",
    "image/avif": ".avif",
    "image/heic": ".heic",
    "image/heif": ".heif",
    "image/svg+xml": ".svg",
    "image/x-icon": ".ico",
    "image/vnd.microsoft.icon": ".ico",
    "image/tiff": ".tiff",
    "application/pdf": ".pdf",
}
DEFAULT_TIMEZONE = _detect_local_timezone()
GQL_SUB_SIGNATURE = "2//jkyLeqbh5nmFyM/1TSaWdaQv9jYNtCq858xN60Xi+M="
GQL_OPERATION_NAME = "graphqlSubscriptionChatTransportSubscription"

CLIENT_CAPABILITIES_IDS = [4, 33, 22, 6, 16, 19, 20, 38]


def _load_user_cfg() -> dict[str, Any]:
    try:
        import user_config as _uc

        return _uc.load_effective_config(include_env=True)
    except Exception:  # noqa: BLE001
        return {}


def _get_effective_user_agent() -> str:
    cfg = _load_user_cfg()
    ua = str(((cfg.get("network") or {}).get("user_agent")) or "").strip()
    if ua and ua.lower() != "auto":
        return ua
    try:
        import user_config as _uc

        return _uc.default_platform_user_agent()
    except Exception:  # noqa: BLE001
        return USER_AGENT


def _get_configured_proxy() -> str:
    cfg = _load_user_cfg()
    return str(((cfg.get("network") or {}).get("proxy")) or "").strip()


def _get_effective_locale(state: dict[str, Any] | None = None) -> str:
    cfg = _load_user_cfg()
    loc = str(((cfg.get("network") or {}).get("locale")) or "").strip()
    if loc and loc.lower() != "auto":
        return loc
    if isinstance(state, dict):
        acct_loc = str(state.get("account_locale") or "").strip()
        if acct_loc and re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", acct_loc):
            return acct_loc
    return "en-US"


def _get_effective_timezone() -> str:
    cfg = _load_user_cfg()
    tz = str(((cfg.get("network") or {}).get("timezone")) or "").strip()
    if tz and tz.lower() != "auto":
        return tz
    return DEFAULT_TIMEZONE


def _get_effective_gql_signature(state: dict[str, Any] | None = None) -> str:
    env_sig = os.environ.get("AGX_GQL_SIGNATURE", "").strip()
    if env_sig:
        return env_sig
    cfg = _load_user_cfg()
    try:
        import user_config as _uc

        raw_disk = _uc.load_raw_disk_config()
        disk_sig = str(((raw_disk.get("protocol") or {}).get("gql_sub_signature")) or "").strip()
        if disk_sig:
            return disk_sig
    except Exception:  # noqa: BLE001
        pass
    if isinstance(state, dict):
        synced_sig = str(state.get("gql_sub_signature") or "").strip()
        if synced_sig:
            return synced_sig
    return str(((cfg.get("protocol") or {}).get("gql_sub_signature")) or GQL_SUB_SIGNATURE)


def _get_effective_gql_operation() -> str:
    cfg = _load_user_cfg()
    return str(((cfg.get("protocol") or {}).get("gql_operation_name")) or GQL_OPERATION_NAME)


def _get_effective_capabilities_ids() -> list[int]:
    cfg = _load_user_cfg()
    ids = (cfg.get("protocol") or {}).get("client_capabilities_ids")
    if isinstance(ids, list) and ids and all(isinstance(x, int) for x in ids):
        return list(ids)
    return list(CLIENT_CAPABILITIES_IDS)


def _get_effective_default_bl() -> str:
    cfg = _load_user_cfg()
    return str(((cfg.get("protocol") or {}).get("default_bl")) or DEFAULT_BL)


def _get_effective_connect_timeout() -> int:
    cfg = _load_user_cfg()
    val = ((cfg.get("network") or {}).get("connect_timeout"))
    if isinstance(val, int) and val >= 1:
        return val
    return STREAM_CONNECT_TIMEOUT


def _get_effective_stream_timeout() -> int:
    cfg = _load_user_cfg()
    val = ((cfg.get("network") or {}).get("stream_timeout"))
    if isinstance(val, int) and val >= 1:
        return val
    return DEFAULT_STREAM_TIMEOUT


def _get_effective_pa_host(state: dict[str, Any] | None = None) -> str:
    cfg = _load_user_cfg()
    override = str(((cfg.get("network") or {}).get("pa_host")) or "").strip().rstrip("/")
    if override:
        return override
    if isinstance(state, dict):
        st_pa = str(state.get("pa_host") or "").strip().rstrip("/")
        if st_pa:
            return st_pa
    return DEFAULT_PA_HOST

CORE_LOGIN_COOKIES = (
    "__Secure-1PSID",
    "__Secure-3PSID",
    "__Secure-1PSIDTS",
    "__Secure-1PSIDCC",
)

GOOGLE_SESSION_COOKIE_KEYS = (
    "__Secure-1PSID",
    "__Secure-3PSID",
    "__Secure-1PSIDTS",
    "__Secure-3PSIDTS",
    "__Secure-1PSIDCC",
    "__Secure-3PSIDCC",
    "SAPISID",
    "__Secure-1PAPISID",
    "__Secure-3PAPISID",
    "SID",
    "HSID",
    "SSID",
    "APISID",
    "OSID",
    "__Secure-OSID",
)

# 对齐 bg3_mountIsland.js so()
TERMINAL_PHASES = frozenset({
    "COMPLETED",
    "FAILED",
    "STOPPED",
    "HANDED_OFF",
    "REQUIRES_CLIENT_ACTION",
})

FLAG_LABELS = {
    "45771354": "Bidi WebChannel 总开关 (enableBidiStreamingForChat)",
    "45863277": "Bidi 放行 mode 42/43",
    "45829880": "默认 Agent featureMode",
    "45833684": "多轮会话走 field 72 (ZCb)",
    "45859526": "Bidi 连接预热 (Ame)",
    "45841767": "非 Oxygen 270s 自动续传 (QK)",
    "45874530": "Oxygen 后端路由 (KGb)",
    "45894192": "Oxygen Steering 复用 (BGb)",
    "45806759": "SSE 流开关 (Lme)",
    "45428920": "BotGuard 签名开关 (qOb)",
    "45842498": "MCP 工具能力位",
}

FEATURE_MODE_MAP = {
    "remy": "FEATURE_MODE_REMY",
    "janus": "FEATURE_MODE_JANUS_REMY",
    "vesper": "FEATURE_MODE_VESPER",
    "image": "FEATURE_MODE_IMAGE_GENERATION",
    "image_gen": "FEATURE_MODE_IMAGE_GENERATION",
    "chat": "",
}

# 对齐 HvRw6c.js / vLefie.js lIb()
MODE_CATEGORY_SPECS: dict[str, tuple[str, int]] = {
    "auto": ("MODE_CATEGORY_AUTO", 4),
    "fast": ("MODE_CATEGORY_FAST", 1),
    "fast-dynamic": ("MODE_CATEGORY_FAST_DYNAMIC_THINKING", 5),
    "thinking": ("MODE_CATEGORY_THINKING", 2),
    "pro": ("MODE_CATEGORY_PRO", 3),
    "flash-lite": ("MODE_CATEGORY_FLASH_LITE", 6),
    "flash-plus": ("MODE_CATEGORY_FLASH_PLUS", 7),
    "ultra": ("MODE_CATEGORY_ULTRA", 8),
}
MODE_CATEGORY_ENUM_TO_INT: dict[str, int] = {
    "MODE_CATEGORY_UNSPECIFIED": 0,
    **{enum_name: proto_num for enum_name, proto_num in MODE_CATEGORY_SPECS.values()},
}
MODE_CATEGORY_INT_TO_ENUM: dict[int, str] = {
    proto_num: enum_name for enum_name, proto_num in MODE_CATEGORY_ENUM_TO_INT.items()
}
XSRF_ERROR_TYPE_URL = "type.googleapis.com/fava.request.XsrfData"

# 对齐 HvRw6c.js / vLefie.js mIb()
EFFORT_SPECS: dict[str, tuple[str, int]] = {
    "auto": ("THINKING_LEVEL_UNSPECIFIED", 0),
    "unspecified": ("THINKING_LEVEL_UNSPECIFIED", 0),
    "low": ("THINKING_LEVEL_STANDARD", 1),
    "standard": ("THINKING_LEVEL_STANDARD", 1),
    "medium": ("THINKING_LEVEL_MEDIUM", 4),
    "high": ("THINKING_LEVEL_EXTENDED", 2),
    "extended": ("THINKING_LEVEL_EXTENDED", 2),
    # 实测 Google 服务端对 THINKING_LEVEL_DEEP_THINK(3) 会静默降级为 STANDARD(1)，
    # THINKING_LEVEL_EXTENDED(2) 才是 Carbon/Neon/Hydrogen 全系实际生效的最高深度思考档。
    "max": ("THINKING_LEVEL_EXTENDED", 2),
    "xhigh": ("THINKING_LEVEL_EXTENDED", 2),
    "deep": ("THINKING_LEVEL_DEEP_THINK", 3),
    "deep-think": ("THINKING_LEVEL_DEEP_THINK", 3),
}
EFFORT_ENUM_TO_INT: dict[str, int] = {
    enum_name: proto_num for enum_name, proto_num in EFFORT_SPECS.values()
}

BUILTIN_DEFAULTS: dict[str, str] = {
    "model": "auto-best",
    "mode_id": "",
    "effort": "high",
    "mode": "webchannel",
    "feature_mode": "auto",
    "routing_variant_id": "",
}
MAX_WEBCHANNEL_RECONNECTS = 30


class AnsiPalette:
    """无第三方依赖的终端 ANSI 语义配色器，支持 auto/always/never 与 NO_COLOR。"""

    def __init__(self, mode: str = "auto") -> None:
        no_color = bool(os.environ.get("NO_COLOR", "")) or os.environ.get("TERM") == "dumb"
        if mode == "never":
            self.enabled = False
        elif mode == "always":
            self.enabled = True
        else:
            self.enabled = (not no_color) and sys.stdout.isatty()

    def _wrap(self, code: str, text: str) -> str:
        if not self.enabled or not text:
            return text
        return f"\033[{code}m{text}\033[0m"

    def header(self, text: str) -> str:
        return self._wrap("1;36", i18n.tr(str(text)))

    def model(self, text: str) -> str:
        return self._wrap("1;96", text)

    def meta(self, text: str) -> str:
        return self._wrap("2", i18n.tr(str(text)))

    def status(self, text: str) -> str:
        return self._wrap("33", i18n.tr(str(text)))

    def status_raw(self, text: str) -> str:
        return self._wrap("33", str(text))

    def thought(self, text: str) -> str:
        return self._wrap("2;3;35", text)

    def heading(self, text: str) -> str:
        return self._wrap("1;34", text)

    def bold(self, text: str) -> str:
        return self._wrap("1", i18n.tr(str(text)))

    def code(self, text: str) -> str:
        return self._wrap("36", text)

    def quote(self, text: str) -> str:
        return self._wrap("2;37", text)

    def ok(self, text: str) -> str:
        return self._wrap("32", i18n.tr(str(text)))

    def warn(self, text: str) -> str:
        return self._wrap("33", i18n.tr(str(text)))

    def error(self, text: str) -> str:
        return self._wrap("1;31", i18n.tr(str(text)))

    def accent(self, text: str) -> str:
        return self._wrap("1;38;5;209", text)

    def thought_header(self, text: str) -> str:
        return self._wrap("3;35", i18n.tr(str(text)))

    def rail(self, text: str) -> str:
        return self._wrap("2;35", text)

    def rule(self, text: str) -> str:
        return self._wrap("2;90", text)


_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def _strip_ansi(text: str) -> str:
    """移除字符串中的 ANSI 转义控制序列。"""
    return _ANSI_ESCAPE_RE.sub("", text)


def _display_width(text: str) -> int:
    """计算终端可见宽度（考虑 CJK 宽字符与组合符，忽略 ANSI 控制序列）。"""
    width = 0
    for ch in _strip_ansi(text):
        if unicodedata.combining(ch):
            continue
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def get_palette(args: argparse.Namespace | None = None) -> AnsiPalette:
    """从命令行参数构建配色实例。"""
    mode = getattr(args, "color", "auto") if args is not None else "auto"
    return AnsiPalette(mode or "auto")


def is_explicit_markdown_request(prompt: str) -> bool:
    """判断用户是否明确要求返回 Markdown 源码或文档格式。"""
    return bool(
        re.search(
            r"(?i)\b(?:markdown|readme\.md|changelog\.md|\.md)\b|用\s*md\b|md\s*格式|markdown\s*格式",
            prompt or "",
        )
    )


def is_genuine_markdown_document(text: str) -> bool:
    """判断模型回复本身是否确属结构化 Markdown 文档，而非普通带加粗/列表的聊天回答。"""
    if not text:
        return False
    if re.search(r"(?im)^[ \t]*```(?:markdown|md)\b", text):
        return True
    if re.match(r"\A---\r?\n[\s\S]+?\r?\n---\r?\n", text):
        return True
    if re.search(r"(?m)^\s*\|?(?:\s*:?-{3,}:?\s*\|)+(?:\s*:?-{3,}:?\s*)?$", text):
        return True
    heading_count = len(re.findall(r"(?m)^#{1,6}\s+\S", text))
    if heading_count >= 2 and (
        re.search(r"\[[^\]]+\]\(https?://[^)]+\)", text)
        or re.search(r"(?m)^[ \t]*```", text)
    ):
        return True
    return False


def should_preserve_markdown(markdown_mode: str, prompt: str, text: str) -> bool:
    """综合 --markdown 模式、用户提示与内容特征决定是否保留原始 Markdown 符号。"""
    if markdown_mode == "raw":
        return True
    if markdown_mode == "plain":
        return False
    return is_explicit_markdown_request(prompt) or is_genuine_markdown_document(text)


def _format_plain_segment(segment: str, palette: AnsiPalette) -> str:
    """清洗非代码行内文本的 LaTeX 数学公式与 Markdown 符号，先保护公式避免 `$A^*$` 与 `*...*` 冲突。"""
    math_slots: list[str] = []
    work = segment
    if "$" in work or "\\(" in work or "\\[" in work:
        try:
            import widget_math_render as _wmr

            shielded: list[str] = []
            for is_m, m_txt in _wmr.split_inline_math_segments(work):
                if is_m:
                    sid = len(math_slots)
                    math_slots.append(m_txt)
                    shielded.append(f"\ue010{sid}\ue011")
                else:
                    shielded.append(m_txt)
            work = "".join(shielded)
        except Exception:  # noqa: BLE001
            pass

    def _restore_slots(s: str, bold: bool = False) -> str:
        if not math_slots:
            return s
        code = "1;38;5;222" if bold else "38;5;222"
        return re.sub(r"\ue010(\d+)\ue011", lambda mm: palette._wrap(code, math_slots[int(mm.group(1))]), s)

    out = re.sub(r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", work)
    out = re.sub(r"\*\*([^*\n]+?)\*\*", lambda m: palette._wrap("1", _restore_slots(m.group(1), bold=True)), out)
    out = re.sub(r"__([^_\n]+?)__", lambda m: palette._wrap("1", _restore_slots(m.group(1), bold=True)), out)
    out = re.sub(
        r"(?<![A-Za-z0-9\\*])\*([^\s*][^*\n]*?[^\s*]|[^\s*])\*(?![A-Za-z0-9*])",
        r"\1",
        out,
    )
    return _restore_slots(out, bold=False)


def render_inline_clean(text: str, palette: AnsiPalette) -> str:
    """保护行内代码不被误拆，剥离反引号与加粗/链接标记并着色。"""
    if "`" not in text:
        return _format_plain_segment(text, palette)

    parts: list[str] = []
    pos = 0
    for m in re.finditer(r"`([^`\n]+)`", text):
        if m.start() > pos:
            parts.append(_format_plain_segment(text[pos : m.start()], palette))
        parts.append(palette.code(m.group(1)))
        pos = m.end()
    if pos < len(text):
        parts.append(_format_plain_segment(text[pos:], palette))
    return "".join(parts)


def render_clean_line(
    line: str,
    palette: AnsiPalette,
    in_code_block: bool,
) -> tuple[str | None, bool]:
    """将单行普通 Markdown 回复清洗为干净彩色终端文本并追踪围栏代码块状态。"""
    fence = re.match(r"^\s*```(.*)$", line)
    if fence:
        if not in_code_block:
            lang = fence.group(1).strip()
            return (palette._wrap("2", f"  [{lang}]") if lang else None), True
        return None, False

    if in_code_block:
        return ("  " + palette.code(line)), True

    heading = re.match(r"^\s*#{1,6}\s+(.+?)\s*#*$", line)
    if heading:
        clean_title = render_inline_clean(heading.group(1), AnsiPalette("never"))
        return palette.heading(clean_title), False

    if re.match(r"^\s*(?:[-*_]\s*){3,}$", line):
        return palette._wrap("2", "────────"), False

    quote = re.match(r"^\s*>\s?(.*)$", line)
    if quote:
        clean_quote = render_inline_clean(quote.group(1), AnsiPalette("never"))
        return palette.quote("│ " + clean_quote), False

    bullet = re.match(r"^(\s*)[*-]\s+(.+)$", line)
    if bullet:
        return f"{bullet.group(1)}• {render_inline_clean(bullet.group(2), palette)}", False

    return render_inline_clean(line, palette), False


def extract_code_blocks(text: str) -> list[dict[str, str]]:
    """提取 Markdown 回复中的所有用户可见围栏代码块（自动剔除顶层可视化 Widget 块），供 /copy <编号|code> 精准对齐。"""
    if not text:
        return []
    cleaned = text
    if "templatewidget" in cleaned.lower() or "generatewidget" in cleaned.lower() or "agx-widget" in cleaned.lower():
        try:
            import widget_math_render as _wmr

            cleaned = _wmr.strip_top_level_widgets(cleaned)
        except Exception:  # noqa: BLE001
            pass
    blocks: list[dict[str, str]] = []
    raw_lines = cleaned.splitlines()
    i = 0
    n = len(raw_lines)
    while i < n:
        fence = re.match(r"^\s*```(.*)$", raw_lines[i])
        if fence:
            lang = fence.group(1).strip().split()[0] if fence.group(1).strip() else ""
            buf: list[str] = []
            i += 1
            while i < n:
                if re.match(r"^\s*```\s*$", raw_lines[i]):
                    i += 1
                    break
                buf.append(raw_lines[i])
                i += 1
            blocks.append({"lang": lang, "code": "\n".join(buf)})
            continue
        i += 1
    return blocks


def _highlight_code_block_ansi(
    code_lines: list[str],
    lang: str,
    palette: AnsiPalette,
    block_index: int | None = None,
) -> list[str]:
    """将代码块渲染为无左右边框、可直接干净拖选复制的 Pygments ANSI 语法高亮代码段。"""
    label = (lang or "code").strip()
    idx_tag = f"#{block_index} " if block_index is not None else ""
    bar_w = 56
    head_dashes = max(4, bar_w - len(idx_tag) - len(label) - 5)
    out: list[str] = [palette._wrap("2", f"  ─── {idx_tag}{label} " + "─" * head_dashes)]

    colored_lines = list(code_lines)
    if palette.enabled and code_lines:
        try:
            from pygments import highlight as _pyg_hl
            from pygments.formatters import Terminal256Formatter
            from pygments.lexers import get_lexer_by_name

            aliases = {"sh": "bash", "zsh": "bash", "shell": "bash", "py": "python", "js": "javascript", "ts": "typescript", "yml": "yaml", "caddyfile": "nginx"}
            norm = aliases.get(label.lower(), label.lower()) if lang else "text"
            lex = get_lexer_by_name(norm, stripnl=False, ensurenl=False)
            rendered = _pyg_hl("\n".join(code_lines), lex, Terminal256Formatter(style="monokai"))
            colored_lines = rendered.splitlines()
            while len(colored_lines) < len(code_lines):
                colored_lines.append("")
        except Exception:  # noqa: BLE001
            colored_lines = [palette.code(ln) for ln in code_lines]

    for ln in colored_lines:
        out.append("  " + ln)
    out.append(palette._wrap("2", "  " + "─" * bar_w))
    return out


def _normalize_unfenced_svgs_for_render(text: str) -> str:
    """将正文中未包裹 ``` 代码围栏的内联 `<svg>...</svg>` 或 `data:image/svg+xml` 规范化为 ```svg 围栏块，便于统一渲染。"""
    if not text or ("<svg" not in text.lower() and "image/svg+xml" not in text.lower()):
        return text
    try:
        import svg_render as _sr

        if _sr.get_svg_render_mode() == "off":
            return text
        blks = _sr.extract_svg_blocks(text)
        unfenced = [b for b in blks if not b.is_fenced or text[b.start : b.start + 2] == "!["]
        if not unfenced:
            return text
        parts: list[str] = []
        cur = 0
        for b in unfenced:
            parts.append(text[cur : b.start])
            parts.append(f"\n```svg\n{b.raw_svg.strip()}\n```\n")
            cur = b.end
        parts.append(text[cur:])
        return "".join(parts)
    except Exception:  # noqa: BLE001
        return text


def _emit_streamed_svg_cards(text: str, palette: AnsiPalette) -> None:
    """当实时流式输出已将原始 SVG / TemplateWidget 源码逐行打印后，在回合收尾自动补绘终端可视化画布。"""
    if not text:
        return
    low = text.lower()
    max_c = max(36, min(shutil.get_terminal_size((100, 24)).columns - 4, 112))
    if "templatewidget" in low or "generatewidget" in low:
        try:
            import widget_math_render as _wmr

            for m_w in _wmr.iter_closed_widget_blocks(text):
                print(_wmr.render_widget_ansi(m_w, max_cols=max_c, color_enabled=palette.enabled, indent="  "))
            svg_scan_text = _wmr.strip_top_level_widgets(text)
        except Exception:  # noqa: BLE001
            svg_scan_text = text
    else:
        svg_scan_text = text
    low_svg = svg_scan_text.lower()
    if "<svg" not in low_svg and "image/svg+xml" not in low_svg:
        return
    try:
        import svg_render as _sr

        mode = _sr.get_svg_render_mode()
        if mode == "off":
            return
        blks = _sr.extract_svg_blocks(svg_scan_text)
        if not blks:
            return
        for blk in blks:
            print(_sr.render_svg_block_ansi(blk, max_cols=max_c, color_enabled=palette.enabled, mode=mode))
    except Exception:  # noqa: BLE001
        pass


def render_clean_text(text: str, palette: AnsiPalette) -> str:
    """将完整多行回复渲染为带代码块语法高亮、内联 SVG 矢量画布、TemplateWidget 图表与 LaTeX 公式的终端文本。"""
    if not text:
        return ""
    norm_text = text
    try:
        import widget_math_render as _wmr

        norm_text = _wmr.normalize_template_widgets_for_render(norm_text)
    except Exception:  # noqa: BLE001
        _wmr = None  # type: ignore[assignment]
    norm_text = _normalize_unfenced_svgs_for_render(norm_text)
    lines_out: list[str] = []
    raw_lines = norm_text.splitlines()
    i = 0
    n = len(raw_lines)
    block_seq = 0
    while i < n:
        raw_line = raw_lines[i]
        fence = re.match(r"^\s*```(.*)$", raw_line)
        if fence:
            lang = fence.group(1).strip().split()[0] if fence.group(1).strip() else ""
            is_agx_widget = lang.lower() == "agx-widget"
            if not is_agx_widget:
                block_seq += 1
            code_buf: list[str] = []
            i += 1
            while i < n:
                if re.match(r"^\s*```\s*$", raw_lines[i]):
                    i += 1
                    break
                code_buf.append(raw_lines[i])
                i += 1
            if is_agx_widget and _wmr is not None:
                try:
                    max_c = max(36, min(shutil.get_terminal_size((100, 24)).columns - 4, 112))
                    lines_out.append(_wmr.render_widget_ansi("\n".join(code_buf), max_cols=max_c, color_enabled=palette.enabled, indent="  "))
                    continue
                except Exception:  # noqa: BLE001
                    pass
            rendered_svg = False
            if lang.lower() in ("svg", "xml", "html", ""):
                try:
                    import svg_render as _sr

                    svg_mode = _sr.get_svg_render_mode()
                    if svg_mode != "off":
                        blks = _sr.extract_svg_blocks(f"```{lang}\n" + "\n".join(code_buf) + "\n```")
                        if blks:
                            max_c = max(36, min(shutil.get_terminal_size((100, 24)).columns - 4, 112))
                            for blk in blks:
                                lines_out.append(_sr.render_svg_block_ansi(blk, max_cols=max_c, color_enabled=palette.enabled, mode=svg_mode))
                            rendered_svg = True
                except Exception:  # noqa: BLE001
                    rendered_svg = False
            if not rendered_svg:
                lines_out.extend(_highlight_code_block_ansi(code_buf, lang, palette, block_index=block_seq))
            continue
        if _wmr is not None:
            disp_m = _wmr.extract_display_math_block(raw_lines, i)
            if disp_m is not None:
                math_u, next_i = disp_m
                rail = palette._wrap("38;5;73", "  │  ")
                for m_ln in math_u.splitlines() or [math_u]:
                    lines_out.append(rail + palette._wrap("38;5;222;1", m_ln))
                i = next_i
                continue
        rendered, _ = render_clean_line(raw_line, palette, False)
        if rendered is not None:
            lines_out.append(rendered)
        i += 1
    return "\n".join(lines_out)


def _get_origin() -> str:
    """返回上游 Gemini Web Origin（默认 https://gemini.google.com，可通过 AGX_ORIGIN 或 config.json network.origin 覆盖）。"""
    override = os.environ.get("AGX_ORIGIN", "").strip().rstrip("/")
    if override:
        return override
    cfg = _load_user_cfg()
    cfg_origin = str(((cfg.get("network") or {}).get("origin")) or "").strip().rstrip("/")
    return cfg_origin or ORIGIN


def build_agent_page_url(authuser: str = "0", page_path: str = "/agent") -> str:
    """构造对应账号槽位的 /agent 或 /app 页面 URL。"""
    base = _get_origin()
    clean_path = "/" + str(page_path or "/agent").strip().lstrip("/")
    if clean_path not in ("/agent", "/app"):
        clean_path = "/agent"
    au = str(authuser or "0").strip()
    if au and au != "0" and au.isdigit():
        return f"{base}/u/{au}{clean_path}"
    return f"{base}{clean_path}"


def normalize_rpc_prefix(raw_prefix: str) -> str:
    """规范化 WIZ RPC 路径前缀（如 /_/BardChatUi 或 /u/1/_/BardChatUi）。"""
    cleaned = (raw_prefix or "").strip().rstrip("/")
    if not cleaned or not cleaned.startswith("/") or "/_/BardChatUi" not in cleaned:
        return DEFAULT_RPC_PREFIX
    idx = cleaned.index("/_/BardChatUi")
    return f"{cleaned[:idx]}/_/BardChatUi"


def build_rpc_endpoints(rpc_prefix: str = DEFAULT_RPC_PREFIX) -> dict[str, str]:
    """根据账号路径前缀构造 GraphQL 与 batchexecute 接口 URL。"""
    base = _get_origin()
    prefix = normalize_rpc_prefix(rpc_prefix)
    return {
        "xsrf_url": f"{base}{prefix}/graphql/xsrfToken",
        "gql_sub_url": f"{base}{prefix}/graphql/schemas/GEMINI_WEB_GRAPHQL/executeSubscription",
        "batchexecute_url": f"{base}{prefix}/data/batchexecute",
    }


def write_secret_file(path: Path, content: str) -> None:
    """以 0600 权限原子安全写入包含会话凭证的文件（并发安全）。"""
    with _STATE_LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_name = f".{path.name}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex[:8]}.tmp"
        tmp_path = path.parent / tmp_name
        try:
            fd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | _O_BINARY, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, path)
            os.chmod(path, 0o600)
            _tighten_win32_user_acl(path)
        finally:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass


def mask_secret(value: str, show_secrets: bool = False) -> str:
    """默认对凭证和账号标识脱敏，避免终端直接泄露。"""
    if not value:
        return i18n.tr("(空)")
    if show_secrets:
        return value
    if len(value) <= 10:
        return f"{value[:2]}***{value[-2:]}" if len(value) > 4 else "***"
    return f"{value[:6]}...{value[-4:]}"


def normalize_cookie_pairs(cookie_str: str) -> str:
    """规范化 Cookie 键值对顺序并去重（仅保留合法 Cookie 键名）。"""
    pairs: dict[str, str] = {}
    for part in cookie_str.split(";"):
        chunk = part.strip()
        if not chunk or "=" not in chunk:
            continue
        key, _, val = chunk.partition("=")
        k = key.strip()
        # 过滤明显的 CLI 选项（如 --model=pro）和空白/非法键名
        if not k or k.startswith("--"):
            continue
        if re.fullmatch(r"[A-Za-z0-9_.-]+", k):
            pairs[k] = val.strip()
    return "; ".join(f"{k}={v}" for k, v in pairs.items())


def _decode_ansi_c_token(match: re.Match[str]) -> str:
    """将 bash $'...' 令牌转换为标准 POSIX shlex 可解析的引号字符串。"""
    body = match.group(1)

    def _replace(m: re.Match[str]) -> str:
        esc = m.group(1)
        simple = {
            "\\": "\\",
            "'": "'",
            '"': '"',
            "a": "\a",
            "b": "\b",
            "f": "\f",
            "n": "\n",
            "r": "\r",
            "t": "\t",
            "v": "\v",
        }
        if esc in simple:
            return simple[esc]
        if esc.startswith(("x", "u", "U")):
            try:
                return chr(int(esc[1:], 16))
            except ValueError:
                return esc
        return esc

    decoded = re.sub(
        r"\\([\\'\"abfnrtv]|x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8})",
        _replace,
        body,
    )
    return shlex.quote(decoded)


def _normalize_cmd_curl(text: str) -> str:
    """将 Windows Chrome Copy as cURL (cmd) 的 ^ 续行与 ^" 转义还原为标准 POSIX 形式。"""
    joined = re.sub(r"\^\r?\n\s*", " ", text)
    if '^"' not in joined:
        return joined

    out: list[str] = []
    i = 0
    n = len(joined)
    in_quote = False
    while i < n:
        if joined[i : i + 2] == '^"':
            out.append('"')
            in_quote = not in_quote
            i += 2
            continue
        if joined[i] == "^" and i + 1 < n:
            nxt = joined[i + 1]
            if nxt in '^%&|<>!;()= ':
                out.append(nxt)
                i += 2
                continue
        if in_quote and joined[i] == '"':
            out.append('\\"')
            i += 1
            continue
        out.append(joined[i])
        i += 1
    return "".join(out)


def _domain_match_rank(domain: str) -> int:
    """按 RFC 6265 精确判定域名是否适用于 gemini.google.com 并返回优先级。

    返回值：
    - 2: gemini.google.com / .gemini.google.com（最高优先，避免被 .google.com 覆盖）
    - 1: google.com / .google.com（父域通配）
    - 0: 其他子域或无关域（如 accounts.google.com / mail.google.com，拒绝以防污染 OSID 等主域 Cookie）
    """
    d = (domain or "").strip().lower().lstrip(".")
    if not d:
        return 1
    if d == "gemini.google.com":
        return 2
    if d == "google.com":
        return 1
    return 0


def _merge_ranked_cookie_pairs(ranked_pairs: list[tuple[int, str]]) -> str:
    """按域名优先级从低到高合并 Cookie，确保 gemini.google.com 专属 Cookie 优先于 .google.com。"""
    ordered = [pair for _, pair in sorted(ranked_pairs, key=lambda x: x[0])]
    return normalize_cookie_pairs("; ".join(ordered))


def _curl_segment_priority(segment: str) -> int:
    """判定单条 curl 命令的目标域名优先级（供 Copy all as cURL 避免被非 Gemini 请求覆盖）。"""
    urls = re.findall(r"https?://([A-Za-z0-9.-]+)", segment, re.I)
    best = 0
    for host in urls:
        h = host.lower()
        if h == "gemini.google.com":
            return 3
        if h == "geminiweb-pa.clients6.google.com" or h.endswith(".gemini.google.com"):
            best = max(best, 2)
        elif h == "google.com" or h.endswith(".google.com"):
            best = max(best, 1)
    return best


def _extract_single_curl_cookie(sanitized: str) -> str:
    """从规范化后的单段（或整段）cURL 文本中提取 Cookie。"""
    extracted_parts: list[str] = []
    try:
        tokens = shlex.split(sanitized)
    except ValueError:
        tokens = []

    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("-b", "--cookie") and i + 1 < len(tokens):
            if "=" in tokens[i + 1]:
                extracted_parts.append(tokens[i + 1])
            i += 2
            continue
        if tok.startswith("-b") and len(tok) > 2:
            if "=" in tok[2:]:
                extracted_parts.append(tok[2:])
        elif tok.startswith("--cookie="):
            val = tok.split("=", 1)[1]
            if "=" in val:
                extracted_parts.append(val)
        elif tok in ("-H", "--header") and i + 1 < len(tokens):
            hdr = tokens[i + 1]
            if hdr.lower().startswith("cookie:"):
                extracted_parts.append(hdr.split(":", 1)[1].strip())
            i += 2
            continue
        elif tok.startswith("-H") and len(tok) > 2:
            hdr = tok[2:]
            if hdr.lower().startswith("cookie:"):
                extracted_parts.append(hdr.split(":", 1)[1].strip())
        elif tok.startswith("--header="):
            hdr = tok.split("=", 1)[1]
            if hdr.lower().startswith("cookie:"):
                extracted_parts.append(hdr.split(":", 1)[1].strip())
        i += 1

    if extracted_parts:
        return normalize_cookie_pairs("; ".join(extracted_parts))

    # 回退正则：同时兼容 '\'' 与 shlex.quote 产生的 '"'"' 单引号转义
    sq_body = r"""((?:[^']|'\\''|'"'"')*)"""
    dq_body = r"""((?:\\.|[^"\\])*)"""
    regex_parts: list[str] = []
    patterns = (
        rf"""(?:-H|--header)(?:\s*=\s*|\s*)'cookie:\s*{sq_body}'""",
        rf"""(?:-H|--header)(?:\s*=\s*|\s*)"cookie:\s*{dq_body}" """,
        rf"""(?:-b|--cookie)(?:\s*=\s*|\s*)'{sq_body}'""",
        rf"""(?:-b|--cookie)(?:\s*=\s*|\s*)"{dq_body}" """,
    )
    for pat in patterns:
        for match in re.finditer(pat.rstrip(), sanitized, re.I | re.S):
            val = (
                match.group(1)
                .replace("'\"'\"'", "'")
                .replace("'\\''", "'")
                .replace('\\"', '"')
                .strip()
            )
            if val and "=" in val:
                regex_parts.append(val)
    if regex_parts:
        return normalize_cookie_pairs("; ".join(regex_parts))
    return ""


def _extract_curl_cookie(raw_text: str) -> str:
    """从 Copy as cURL (bash/cmd/all) 字符串中提取 Cookie，多命令时优先保留 gemini.google.com。"""
    if re.search(r'\^\r?\n|\^"', raw_text):
        joined = _normalize_cmd_curl(raw_text)
    else:
        joined = re.sub(r"\\\r?\n\s*", " ", raw_text)

    sanitized = re.sub(
        r"(?:(?<=^)|(?<=\s)|(?<=-b)|(?<=-H)|(?<==))\$'((?:\\.|[^'\\])*)'",
        _decode_ansi_c_token,
        joined,
    )

    # 检测 Copy all as cURL 多条 curl 命令，按目标域名优先级筛选，防止 accounts/ogs 子域覆盖 Gemini Cookie
    segments = [
        seg.strip()
        for seg in re.split(r"(?:^|\n|;)\s*(?=curl\b)", sanitized, flags=re.I)
        if seg.strip()
    ]
    if len(segments) > 1:
        by_rank: dict[int, list[str]] = {}
        for seg in segments:
            cookie_val = _extract_single_curl_cookie(seg)
            if not cookie_val:
                continue
            rank = _curl_segment_priority(seg)
            by_rank.setdefault(rank, []).append(cookie_val)
        for rank in (3, 2, 1, 0):
            if by_rank.get(rank):
                return normalize_cookie_pairs("; ".join(by_rank[rank]))
        return ""

    return _extract_single_curl_cookie(sanitized)


def _extract_powershell_cookie(text: str) -> str:
    """从浏览器 Copy as PowerShell 中提取适用于 gemini.google.com 的 Cookie。"""
    ranked: list[tuple[int, str]] = []
    # 1. $session.Cookies.Add((New-Object System.Net.Cookie("NAME", "VALUE", "/", ".google.com")))
    for m in re.finditer(
        r"""System\.Net\.Cookie\(\s*["']([^"']+)["']\s*,\s*["']([^"']*)["'](?:\s*,\s*["'][^"']*["']\s*,\s*["']([^"']*)["'])?""",
        text,
        re.I,
    ):
        name, val, domain = m.group(1).strip(), m.group(2).strip(), (m.group(3) or "")
        rank = _domain_match_rank(domain)
        if name and rank > 0:
            ranked.append((rank, f"{name}={val}"))

    # 2. -Headers @{"cookie"="..."} 或 "cookie" = "..."
    for m in re.finditer(r"""["']cookie["']\s*=\s*["']((?:`.|[^"'])+)["']""", text, re.I):
        val = m.group(1).replace('`"', '"').replace("`'", "'")
        ranked.append((2, val))

    return _merge_ranked_cookie_pairs(ranked) if ranked else ""


def _extract_json_string_after_key(text: str, key_pattern: str) -> str:
    """在 JS/JSON 片段（如 Copy as fetch Node.js）中提取指定键对应的字符串值，兼容转义引号。"""
    for m in re.finditer(key_pattern + r"\s*:\s*", text, re.I):
        pos = m.end()
        if pos >= len(text):
            continue
        quote = text[pos]
        if quote == '"':
            try:
                val, _ = json.JSONDecoder().raw_decode(text, pos)
                if isinstance(val, str) and val.strip():
                    return val.strip()
            except json.JSONDecodeError:
                pass
        elif quote == "'":
            end = pos + 1
            chars: list[str] = []
            while end < len(text):
                ch = text[end]
                if ch == "\\" and end + 1 < len(text):
                    chars.append(text[end + 1])
                    end += 2
                    continue
                if ch == "'":
                    return "".join(chars).strip()
                chars.append(ch)
                end += 1
    return ""


def _is_netscape_cookie_cols(cols: list[str]) -> bool:
    """精准区分 Netscape cookies.txt (domain, flag, path, secure, expiry, name, value) 与 Chrome 表格。"""
    if len(cols) < 7:
        return False
    domain = cols[0].strip().lower()
    flag = cols[1].strip().upper()
    secure = cols[3].strip().upper()
    expiry = cols[4].strip()
    return (
        ("." in domain or domain == "localhost")
        and flag in ("TRUE", "FALSE")
        and secure in ("TRUE", "FALSE")
        and bool(re.fullmatch(r"-?\d+", expiry))
    )


def extract_authuser_from_raw(raw: str) -> str | None:
    """从输入（如 Copy as cURL / fetch / Request Headers）识别显式的多账号槽位（如 /u/1/ 或 ?authuser=1）；未带槽位时返回 None 以便尊重 config.json auth.authuser。"""
    if not raw:
        return None
    m_path = re.search(r"https?://gemini\.google\.com/u/(\d+)/", raw, re.I)
    if m_path:
        return m_path.group(1)
    m_qs = re.search(r"[?&]authuser=(\d+)\b", raw, re.I)
    if m_qs:
        return m_qs.group(1)
    return None


def parse_cookie_input(raw: str) -> str:
    """支持 Copy as cURL (bash/cmd/all)、PowerShell、JSON 数组/对象、fetch(Node.js)、Application 表格、Netscape、Request Headers 与裸 Cookie。"""
    text = raw.strip()
    if not text:
        return ""

    # 兼容直接从文档/终端复制时带上的提示符前缀（如 "$ curl ..." 或 "% curl ..."）
    curl_candidate = re.sub(r"^\s*[$%#>]\s+(?=curl\b)", "", text, flags=re.I)

    # 1. 浏览器 Copy as cURL（兼容 POSIX \ 与 Windows ^ 续行与 ^" 转义）
    if re.search(r"^\s*curl\b", curl_candidate, re.I):
        return _extract_curl_cookie(curl_candidate)

    # 2. 浏览器 Copy as PowerShell
    if re.search(r"Invoke-WebRequest|Invoke-RestMethod|System\.Net\.Cookie", text, re.I):
        return _extract_powershell_cookie(text)

    # 3. JSON Cookie 数组或键值对象导出（如 Cookie-Editor 数组、{"__Secure-1PSID": "..."} 或 {"headers": {"cookie": "..."}}）
    if text.startswith(("[", "{")):
        try:
            loaded = json.loads(text)
        except json.JSONDecodeError:
            loaded = None
        if isinstance(loaded, list) and loaded and all(isinstance(x, dict) for x in loaded):
            ranked_json: list[tuple[int, str]] = []
            for item in loaded:
                name = str(item.get("name", "") or "").strip()
                val = str(item.get("value", "") or "").strip()
                domain = str(item.get("domain", "") or "")
                rank = _domain_match_rank(domain)
                if name and rank > 0:
                    ranked_json.append((rank, f"{name}={val}"))
            if ranked_json:
                return _merge_ranked_cookie_pairs(ranked_json)
        elif isinstance(loaded, dict):
            headers_obj = loaded.get("headers")
            if isinstance(headers_obj, dict):
                for hk, hv in headers_obj.items():
                    if str(hk).lower() == "cookie" and isinstance(hv, str) and hv.strip():
                        return normalize_cookie_pairs(hv)
            if isinstance(loaded.get("cookie"), str) and "=" in loaded["cookie"]:
                return normalize_cookie_pairs(loaded["cookie"])
            cookies_sub = loaded.get("cookies") if isinstance(loaded.get("cookies"), dict) else loaded
            if isinstance(cookies_sub, dict):
                kv_pairs = [
                    f"{k.strip()}={v.strip()}"
                    for k, v in cookies_sub.items()
                    if isinstance(k, str)
                    and isinstance(v, str)
                    and re.fullmatch(r"[A-Za-z0-9_.-]+", k.strip())
                    and v.strip()
                ]
                if kv_pairs:
                    return normalize_cookie_pairs("; ".join(kv_pairs))

    # 4. 浏览器 Copy as fetch / JS 对象片段
    if "fetch(" in text or re.search(r"""["']cookie["']\s*:""", text, re.I):
        extracted = _extract_json_string_after_key(text, r"""["']cookie["']""")
        if extracted:
            return normalize_cookie_pairs(extracted)
        if "fetch(" in text:
            return ""

    # 5. export GEMINI_COOKIE="..." / GEMINI_COOKIE=... 单行导出
    env_match = re.match(r"""^\s*(?:export\s+)?GEMINI_COOKIE\s*=\s*(.+?)\s*$""", text, re.S)
    if env_match:
        val = env_match.group(1).strip()
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        if "=" in val and "$(" not in val:
            return normalize_cookie_pairs(val)
        return ""

    # 6. Tab 分隔格式：精准区分 Netscape cookies.txt、Chrome Application Cookies 表格（9~12 列）、cookie\t... 与 2 列 Name\tValue 表
    lines = text.splitlines()
    ranked_tab_pairs: list[tuple[int, str]] = []
    two_col_kv_pairs: list[str] = []
    saw_tab_cookie_line = False
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        candidate = stripped[10:] if stripped.startswith("#HttpOnly_") else stripped
        if candidate.startswith("#"):
            continue
        cols = candidate.split("\t")
        if _is_netscape_cookie_cols(cols):
            saw_tab_cookie_line = True
            rank = _domain_match_rank(cols[0])
            if rank > 0 and cols[5].strip():
                ranked_tab_pairs.append((rank, f"{cols[5].strip()}={cols[6].strip()}"))
        elif len(cols) >= 3 and re.fullmatch(r"[A-Za-z0-9_.-]+", cols[0].strip()):
            # Chrome / Edge DevTools -> Application -> Cookies (Name\tValue\tDomain\tPath\t...)
            domain_col = cols[2].strip()
            if "." in domain_col:
                saw_tab_cookie_line = True
                rank = _domain_match_rank(domain_col)
                if rank > 0:
                    ranked_tab_pairs.append((rank, f"{cols[0].strip()}={cols[1].strip()}"))
        elif len(cols) == 2 and cols[0].strip().rstrip(":").lower() == "cookie" and "=" in cols[1]:
            saw_tab_cookie_line = True
            ranked_tab_pairs.append((2, cols[1].strip().rstrip(";")))
        elif (
            len(cols) == 2
            and re.fullmatch(r"[A-Za-z0-9_.-]+", cols[0].strip())
            and cols[1].strip()
            and not cols[0].strip().startswith(":")
        ):
            two_col_kv_pairs.append(f"{cols[0].strip()}={cols[1].strip()}")
    if saw_tab_cookie_line:
        return _merge_ranked_cookie_pairs(ranked_tab_pairs)
    if two_col_kv_pairs:
        merged_two_col = normalize_cookie_pairs("; ".join(two_col_kv_pairs))
        if has_google_session_cookie(merged_two_col):
            return merged_two_col

    # 7. Chrome DevTools Request Headers 块（兼容同行 cookie: ...、Tab 分隔 cookie\t... 与两行 cookie:\n... / cookie\n...）
    header_cookie_lines: list[str] = []
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        same_line = re.match(r"^\s*cookie\s*(?::|\t)\s*(.+)$", line, re.I)
        if same_line and "=" in same_line.group(1):
            header_cookie_lines.append(same_line.group(1).strip().rstrip(";"))
            idx += 1
            continue
        if re.match(r"^\s*cookie\s*:?\s*$", line, re.I):
            nxt_idx = idx + 1
            while nxt_idx < len(lines) and not lines[nxt_idx].strip():
                nxt_idx += 1
            if nxt_idx < len(lines) and "=" in lines[nxt_idx]:
                header_cookie_lines.append(lines[nxt_idx].strip().rstrip(";"))
                idx = nxt_idx + 1
                continue
        idx += 1
    if header_cookie_lines:
        return normalize_cookie_pairs("; ".join(header_cookie_lines))

    # 8. 裸 k=v; k2=v2 字符串（先拦截明显的 URL / Shell 命令误粘贴）
    if re.match(r"^(?:https?://|agx\b|export\s+|source\s+|cd\s+|ls\b|python3?\b)", text, re.I):
        return ""
    cleaned_lines = [
        re.sub(r"^cookie\s*(?::|\t)\s*", "", s, flags=re.I).rstrip(";")
        for line in lines
        if (s := line.strip())
    ]
    return normalize_cookie_pairs("; ".join(cleaned_lines))


def cookie_to_dict(cookie_str: str) -> dict[str, str]:
    """将标准 Cookie 字符串解析为字典。"""
    result: dict[str, str] = {}
    for part in cookie_str.split(";"):
        chunk = part.strip()
        if not chunk or "=" not in chunk:
            continue
        key, _, val = chunk.partition("=")
        k = key.strip()
        if k:
            result[k] = val.strip()
    return result


def has_google_session_cookie(cookie_str: str) -> bool:
    """判断清洗后的 Cookie 是否包含关键 Google 会话或签名字段。"""
    cookies = cookie_to_dict(cookie_str)
    return any(bool(cookies.get(k)) for k in GOOGLE_SESSION_COOKIE_KEYS)


def check_cookie_health(cookies: dict[str, str]) -> dict[str, Any]:
    """检查登录态 Cookie 与 SAPISIDHASH 签名必需字段（含 B$a 回退规则）。"""
    missing_core = [k for k in CORE_LOGIN_COOKIES if not cookies.get(k)]
    has_sapisid = bool(cookies.get("SAPISID"))
    has_1p = bool(cookies.get("__Secure-1PAPISID"))
    has_3p = bool(cookies.get("__Secure-3PAPISID"))

    if has_sapisid:
        sapisidhash_source = "SAPISID"
    elif has_3p:
        sapisidhash_source = "__Secure-3PAPISID (回退)"
    else:
        sapisidhash_source = ""

    missing_signing = []
    if not sapisidhash_source:
        missing_signing.append("SAPISID 或 __Secure-3PAPISID")
    if not has_1p:
        missing_signing.append("__Secure-1PAPISID")
    if not has_3p:
        missing_signing.append("__Secure-3PAPISID")

    return {
        "total_keys": len(cookies),
        "missing_core": missing_core,
        "core_ok": len(missing_core) == 0,
        "sapisidhash_source": sapisidhash_source,
        "signing_ok": bool(sapisidhash_source) and (has_1p or has_3p),
        "missing_signing": missing_signing,
    }


def encode_varint(value: int) -> bytes:
    """编码 Protobuf 无符号 varint。"""
    out = bytearray()
    v = int(value)
    while True:
        byte = v & 0x7F
        v >>= 7
        out.append(byte | 0x80 if v else byte)
        if not v:
            return bytes(out)


def pv(field_num: int, value: int) -> bytes:
    """编码 Protobuf varint 字段。"""
    return encode_varint((field_num << 3) | 0) + encode_varint(value)


def pb(field_num: int, data: bytes) -> bytes:
    """编码 Protobuf length-delimited 字节字段。"""
    return encode_varint((field_num << 3) | 2) + encode_varint(len(data)) + data


def ps(field_num: int, text: str) -> bytes:
    """编码 Protobuf UTF-8 字符串字段。"""
    return pb(field_num, text.encode("utf-8"))


def pp(field_num: int, values: list[int]) -> bytes:
    """编码 Protobuf packed repeated varint 字段。"""
    return pb(field_num, b"".join(encode_varint(v) for v in values))


def b64_std(raw: bytes) -> str:
    """对齐 Closure _.Na 的标准 Base64 编码（保留 +/ 与 =）。"""
    return base64.b64encode(raw).decode("ascii")


def build_ext_525001261(
    bl: str,
    locale: str = "",
    timezone: str = "",
    mode_category_num: int = 1,
    thinking_level_num: int = 0,
    mode_id: str = "",
    routing_variant_id: str = "",
) -> str:
    """构造 x-goog-ext-525001261-bin（对齐 HvRw6c.js _.tIb）。"""
    eff_locale = locale or _get_effective_locale()
    eff_tz = timezone or _get_effective_timezone()
    raw = pv(1, 1)
    if mode_id:
        raw += ps(5, mode_id)
    raw += ps(7, eff_locale)
    raw += pp(9, _get_effective_capabilities_ids())
    if mode_category_num > 0:
        raw += pv(15, mode_category_num)
    if thinking_level_num > 0:
        raw += pv(16, thinking_level_num)
    raw += ps(17, str(uuid.uuid4()))
    raw += pb(18, ps(1, bl))
    if routing_variant_id:
        raw += ps(26, routing_variant_id)
    raw += ps(28, eff_tz)
    return b64_std(raw)


def build_ext_headers(
    bl: str,
    turn_id: str,
    locale: str = "",
    timezone: str = "",
    mode_category_num: int = 1,
    thinking_level_num: int = 0,
    mode_id: str = "",
    routing_variant_id: str = "",
) -> dict[str, str]:
    """构造 4 个二进制扩展头；73010990 全 false 时固定编码为 CAAQABgA。"""
    return {
        "x-goog-ext-525001261-bin": build_ext_525001261(
            bl=bl,
            locale=locale,
            timezone=timezone,
            mode_category_num=mode_category_num,
            thinking_level_num=thinking_level_num,
            mode_id=mode_id,
            routing_variant_id=routing_variant_id,
        ),
        "x-goog-ext-73010989-bin": b64_std(pv(1, 0)),
        "x-goog-ext-525005358-bin": b64_std(ps(1, turn_id) + pv(2, 1)),
        "x-goog-ext-73010990-bin": b64_std(pv(1, 0) + pv(2, 0) + pv(3, 0)),
    }


def compute_sapisidhash(cookies: dict[str, str], origin: str = "") -> str:
    """计算 SAPISIDHASH 三联签名，缺失 SAPISID 时自动回退到 __Secure-3PAPISID。"""
    eff_origin = (origin or _get_origin()).rstrip("/")
    ts = int(time.time())
    s0 = cookies.get("SAPISID") or cookies.get("__Secure-3PAPISID", "")
    s1 = cookies.get("__Secure-1PAPISID", "")
    s3 = cookies.get("__Secure-3PAPISID", "")

    def sign(prefix: str, val: str) -> str:
        digest = hashlib.sha1(f"{ts} {val} {eff_origin}".encode("utf-8")).hexdigest()
        return f"{prefix} {ts}_{digest}"

    parts = []
    if s0:
        parts.append(sign("SAPISIDHASH", s0))
    if s1:
        parts.append(sign("SAPISID1PHASH", s1))
    if s3:
        parts.append(sign("SAPISID3PHASH", s3))
    return " ".join(parts)


def _curl_cfg_escape(value: str) -> str:
    """转义 curl -K 配置文件双引号内的值并剥离 CR/LF，防止配置语法错位或头注入。"""
    cleaned = value.replace("\r", "").replace("\n", "")
    return cleaned.replace("\\", "\\\\").replace('"', '\\"')


DEFAULT_STREAM_TIMEOUT = 600
STREAM_CONNECT_TIMEOUT = 25
MAX_STREAM_WALL_TIME = 3600


def _build_curl_config(
    url: str,
    method: str = "GET",
    headers: list[str] | None = None,
    user_agent: str = "",
    body_file: str | None = None,
    follow_redirects: bool = False,
    include_headers: bool = False,
    connect_timeout: int | None = None,
    max_time: int | None = None,
    write_out: str | None = None,
    https_only: bool = False,
    max_redirs: int | None = None,
) -> str:
    """构造传递给系统 `curl -K` 的安全配置文本（避免 Cookie/XSRF/body 暴露在 ps aux 或触碰 ARG_MAX）。"""
    eff_ua = user_agent or _get_effective_user_agent()
    lines = [
        f'url = "{_curl_cfg_escape(url)}"',
        f'user-agent = "{_curl_cfg_escape(eff_ua)}"',
    ]
    proxy_url = _get_configured_proxy()
    if proxy_url:
        lines.append(f'proxy = "{_curl_cfg_escape(proxy_url)}"')
    if https_only:
        lines.append('proto = "=https"')
        lines.append('proto-redir = "=https"')
    if max_redirs is not None:
        lines.append(f"max-redirs = {max(0, int(max_redirs))}")
    if method and method.upper() != "GET":
        lines.append(f'request = "{_curl_cfg_escape(method.upper())}"')
    if follow_redirects:
        lines.append("location")
    if include_headers:
        lines.append("include")
    if connect_timeout is not None:
        lines.append(f"connect-timeout = {max(1, int(connect_timeout))}")
    if max_time is not None:
        lines.append(f"max-time = {int(max_time)}")
    if write_out is not None:
        escaped_wo = write_out.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        lines.append(f'write-out = "{escaped_wo}"')
    for hdr in headers or []:
        lines.append(f'header = "{_curl_cfg_escape(hdr)}"')
    if body_file is not None:
        lines.append(f'data-binary = "@{_curl_cfg_escape(body_file)}"')
    return "\n".join(lines) + "\n"


def _write_temp_secret_bytes(dir_path: Path, filename: str, data: bytes) -> Path:
    """在 0700 临时目录内写入 0600 临时文件。"""
    fpath = dir_path / filename
    fd = os.open(str(fpath), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | _O_BINARY, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.chmod(fpath, 0o600)
    return fpath


def run_curl_request(
    url: str,
    method: str = "GET",
    headers: list[str] | None = None,
    body: str | bytes | None = None,
    follow_redirects: bool = False,
    include_headers: bool = False,
    timeout: int = 30,
    with_meta: bool = False,
    https_only: bool = False,
    max_redirs: int | None = None,
) -> tuple[str, str, str]:
    """通过 `curl -K -` 执行请求，返回 (http_status, effective_url, body_text)。

    所有敏感头与请求体均经标准输入配置或 0600 临时文件传递，不出现在进程参数表也不受 ARG_MAX 限制。
    """
    status_marker = "\n__HTTP_STATUS__:"
    url_marker = "\n__EFFECTIVE_URL__:"
    write_out = f"{status_marker}%{{http_code}}{url_marker}%{{url_effective}}" if with_meta else None
    conn_to = min(_get_effective_connect_timeout(), max(1, int(timeout)))

    with tempfile.TemporaryDirectory(prefix="agx_") as tmpdir:
        os.chmod(tmpdir, 0o700)
        body_path: str | None = None
        if body is not None:
            raw_bytes = body.encode("utf-8") if isinstance(body, str) else body
            body_path = str(_write_temp_secret_bytes(Path(tmpdir), "body.bin", raw_bytes))

        cfg_text = _build_curl_config(
            url=url,
            method=method,
            headers=headers,
            body_file=body_path,
            follow_redirects=follow_redirects,
            include_headers=include_headers,
            connect_timeout=conn_to,
            max_time=timeout,
            write_out=write_out,
            https_only=https_only,
            max_redirs=max_redirs,
        )
        proc = subprocess.run(
            ["curl", "-sS", "-K", "-"],
            input=cfg_text.encode("utf-8"),
            capture_output=True,
            timeout=timeout + 5,
        )
        if proc.returncode != 0:
            err = proc.stderr.decode("utf-8", errors="replace").strip() or f"exit code {proc.returncode}"
            raise RuntimeError(i18n.tr(f"curl 执行失败: {err}"))
        out = proc.stdout.decode("utf-8", errors="replace")

    if not with_meta:
        return "", "", out

    eff_url = ""
    http_status = ""
    body_text = out
    if url_marker in body_text:
        body_text, _, eff_url = body_text.rpartition(url_marker)
        eff_url = eff_url.strip()
    if status_marker in body_text:
        body_text, _, http_status = body_text.rpartition(status_marker)
        http_status = http_status.strip()
    return http_status, eff_url, body_text


class ScottyUploadError(RuntimeError):
    """Scotty 媒体上传失败异常（保留 HTTP 状态码以便区分鉴权与上游错误）。"""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


def sniff_media_mime(data: bytes, fallback: str = "", *, allow_pdf: bool = False) -> str:
    """根据文件魔数识别常见图片（及可选 PDF）MIME 类型。"""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"BM"):
        return "image/bmp"
    if data.startswith(b"\x00\x00\x01\x00"):
        return "image/x-icon"
    if data.startswith((b"II*\x00", b"MM\x00*")):
        return "image/tiff"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand in (b"avif", b"avis"):
            return "image/avif"
        if brand in (b"heic", b"heix", b"hevc", b"mif1", b"hevx"):
            return "image/heic"
        if brand == b"msf1":
            return "image/heif"
    if allow_pdf and data.startswith(b"%PDF-"):
        return "application/pdf"
    head = data[:512].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in head):
        return "image/svg+xml"
    fb = fallback.split(";", 1)[0].strip().lower()
    if fb == "image/jpg":
        fb = "image/jpeg"
    if fb.startswith("image/"):
        return fb
    if allow_pdf and fb == "application/pdf":
        return fb
    return ""


def sniff_image_mime(data: bytes, fallback: str = "") -> str:
    """根据文件魔数识别常见图片 MIME 类型。"""
    return sniff_media_mime(data, fallback=fallback, allow_pdf=False)


def _normalize_media_filename(filename: str, norm_mime: str) -> str:
    ext = _MEDIA_MIME_EXT.get(norm_mime, ".pdf" if norm_mime == "application/pdf" else ".png")
    fname = Path(str(filename or "").strip()).name
    if not fname:
        base = "document" if norm_mime == "application/pdf" else "image"
        return f"{base}{ext}"
    if "." not in fname:
        return f"{fname}{ext}"
    return fname


def decode_base64_media(
    b64_data: str,
    mime_type: str = "",
    filename: str = "",
    *,
    allow_pdf: bool = False,
    require_magic: bool = False,
) -> dict[str, Any]:
    """校验并解码 Base64 图片/PDF 数据（兼容 URL-safe base64、缺失 `=` padding 与内嵌 data: URI）。"""
    raw_str = str(b64_data or "").strip()
    if raw_str.lower().startswith("data:") and "," in raw_str:
        return parse_media_data_uri(raw_str, filename=filename, allow_pdf=allow_pdf)
    cleaned = re.sub(r"\s+", "", raw_str)
    if not cleaned:
        raise ValueError("Media base64 payload is empty.")
    if "-" in cleaned or "_" in cleaned:
        cleaned = cleaned.replace("-", "+").replace("_", "/")
    pad_rem = (-len(cleaned)) % 4
    if pad_rem:
        cleaned += "=" * pad_rem
    try:
        raw = base64.b64decode(cleaned, validate=True)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Invalid base64 media data: {exc}") from exc
    if not raw:
        raise ValueError("Decoded media payload is empty.")
    if len(raw) > MAX_MEDIA_UPLOAD_BYTES:
        raise ValueError(f"Media exceeds {MAX_MEDIA_UPLOAD_BYTES // (1024 * 1024)} MB limit.")
    norm_mime = sniff_media_mime(raw, fallback="" if require_magic else mime_type, allow_pdf=allow_pdf)
    if not norm_mime:
        kind_lbl = "media" if allow_pdf else "image"
        raise ValueError(f"Unsupported or unrecognized {kind_lbl} mimeType '{mime_type or 'unknown'}'.")
    fname = _normalize_media_filename(filename, norm_mime)
    return {"data": raw, "mime_type": norm_mime, "filename": fname}


def decode_base64_image(b64_data: str, mime_type: str = "", filename: str = "") -> dict[str, Any]:
    """校验并解码 Base64 图片数据，返回标准媒体描述字典。"""
    return decode_base64_media(b64_data, mime_type=mime_type, filename=filename, allow_pdf=False)


def parse_media_data_uri(uri: str, *, filename: str = "", allow_pdf: bool = False) -> dict[str, Any]:
    """解析 data:image/...;base64,...（及可选 application/pdf）URI。"""
    raw_uri = str(uri or "").strip()
    if not raw_uri.lower().startswith("data:") or "," not in raw_uri:
        raise ValueError("Invalid data URI for media.")
    header, payload = raw_uri[5:].split(",", 1)
    parts = [p.strip() for p in header.split(";") if p.strip()]
    mime = parts[0].lower() if parts and "/" in parts[0] else ""
    is_b64 = any(p.lower() == "base64" for p in parts[1:])
    if is_b64:
        return decode_base64_media(payload, mime_type=mime, filename=filename, allow_pdf=allow_pdf)
    if mime == "image/svg+xml":
        raw = urllib.parse.unquote_to_bytes(payload)
        if not raw or len(raw) > MAX_MEDIA_UPLOAD_BYTES:
            raise ValueError("SVG image payload is empty or exceeds size limit.")
        fname = _normalize_media_filename(filename or "image.svg", mime)
        return {"data": raw, "mime_type": mime, "filename": fname}
    raise ValueError("Only base64-encoded data:image/... URIs are supported.")


def parse_image_data_uri(uri: str, *, filename: str = "") -> dict[str, Any]:
    """解析 data:image/...;base64,... URI。"""
    return parse_media_data_uri(uri, filename=filename, allow_pdf=False)


def _split_http_headers_and_body(raw_text: str) -> tuple[dict[str, str], str]:
    rest = raw_text
    headers: dict[str, str] = {}
    while rest.startswith("HTTP/"):
        sep = "\r\n\r\n" if "\r\n\r\n" in rest else ("\n\n" if "\n\n" in rest else "")
        if not sep:
            break
        head_block, _, rest = rest.partition(sep)
        lines = head_block.splitlines()
        status_line = lines[0] if lines else ""
        parsed_hdrs: dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                parsed_hdrs[k.strip().lower()] = v.strip()
        headers = parsed_hdrs
        if " 100 " not in status_line:
            break
    return headers, rest


def _resolve_public_https_ip(host: str, port: int) -> str:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"Failed to resolve media host '{host}': {exc}") from exc
    chosen = ""
    for info in infos:
        addr = str(info[4][0]).split("%", 1)[0]
        ip_obj = ipaddress.ip_address(addr)
        mapped = getattr(ip_obj, "ipv4_mapped", None)
        check_ip = mapped if mapped is not None else ip_obj
        if (
            check_ip.is_private
            or check_ip.is_loopback
            or check_ip.is_link_local
            or check_ip.is_multicast
            or check_ip.is_reserved
            or check_ip.is_unspecified
        ):
            raise ValueError(f"Refusing non-public media host address for '{host}'.")
        if not chosen:
            chosen = addr
    if not chosen:
        raise ValueError(f"No usable IP address resolved for '{host}'.")
    return chosen


def fetch_https_media(
    url: str,
    *,
    mime_type: str = "",
    filename: str = "",
    timeout: int = 20,
    allow_pdf: bool = False,
) -> dict[str, Any]:
    """安全拉取公网 HTTPS 图片/PDF（校验公网 IP 并固定 --resolve 防 SSRF 与 DNS 重绑定）。"""
    cur_url = str(url or "").strip()
    conn_to = min(_get_effective_connect_timeout(), max(1, int(timeout)))
    for _ in range(4):
        parsed = urllib.parse.urlparse(cur_url)
        if parsed.scheme.lower() != "https" or not parsed.hostname:
            raise ValueError("Only https:// media URLs are supported.")
        host = parsed.hostname
        port = parsed.port or 443
        pinned_ip = _resolve_public_https_ip(host, port)
        resolve_entry = f"{host}:{port}:[{pinned_ip}]" if ":" in pinned_ip else f"{host}:{port}:{pinned_ip}"

        with tempfile.TemporaryDirectory(prefix="agx_img_") as tmpdir:
            try:
                os.chmod(tmpdir, 0o700)
            except OSError:
                pass
            tdir = Path(tmpdir)
            hdr_path = tdir / "headers.txt"
            out_path = tdir / "body.bin"
            cfg_lines = [
                f'url = "{_curl_cfg_escape(cur_url)}"',
                f'user-agent = "{_curl_cfg_escape(_get_effective_user_agent())}"',
                'proto = "=https"',
                f'resolve = "{_curl_cfg_escape(resolve_entry)}"',
                f"connect-timeout = {conn_to}",
                f"max-time = {int(timeout)}",
                f"max-filesize = {MAX_MEDIA_UPLOAD_BYTES}",
                f'dump-header = "{_curl_cfg_escape(str(hdr_path))}"',
                f'output = "{_curl_cfg_escape(str(out_path))}"',
                'write-out = "\\n__HTTP_STATUS__:%{http_code}"',
            ]
            proxy_url = _get_configured_proxy()
            if proxy_url:
                cfg_lines.append(f'proxy = "{_curl_cfg_escape(proxy_url)}"')
            proc = subprocess.run(
                ["curl", "-sS", "-K", "-"],
                input=("\n".join(cfg_lines) + "\n").encode("utf-8"),
                capture_output=True,
                timeout=timeout + 5,
            )
            if proc.returncode != 0:
                err = proc.stderr.decode("utf-8", errors="replace").strip() or f"exit code {proc.returncode}"
                raise ValueError(f"Failed to fetch media URL: {err}")
            stdout_txt = proc.stdout.decode("utf-8", errors="replace")
            status = stdout_txt.rpartition("__HTTP_STATUS__:")[2].strip() if "__HTTP_STATUS__:" in stdout_txt else ""
            hdr_txt = hdr_path.read_text(encoding="utf-8", errors="replace") if hdr_path.exists() else ""
            hdrs, _ = _split_http_headers_and_body(hdr_txt + "\r\n\r\n")
            if status in ("301", "302", "303", "307", "308"):
                loc = hdrs.get("location", "").strip()
                if not loc:
                    raise ValueError(f"Media URL returned redirect {status} without Location.")
                cur_url = urllib.parse.urljoin(cur_url, loc)
                continue
            if status != "200":
                raise ValueError(f"Failed to fetch media URL (HTTP {status or 'unknown'}).")
            raw = out_path.read_bytes() if out_path.exists() else b""
            if not raw or len(raw) > MAX_MEDIA_UPLOAD_BYTES:
                raise ValueError("Fetched media is empty or exceeds size limit.")
            ct = hdrs.get("content-type", "") or mime_type
            norm_mime = sniff_media_mime(raw, fallback=ct, allow_pdf=allow_pdf)
            if not norm_mime:
                raise ValueError(f"Fetched URL did not return a supported media type (Content-Type: {ct or 'unknown'}).")
            raw_url_name = Path(urllib.parse.unquote(parsed.path)).name
            fname = _normalize_media_filename(filename or raw_url_name, norm_mime)
            return {"data": raw, "mime_type": norm_mime, "filename": fname}
    raise ValueError("Too many redirects while fetching media URL.")


def fetch_https_image(url: str, *, mime_type: str = "", filename: str = "", timeout: int = 20) -> dict[str, Any]:
    """安全拉取公网 HTTPS 图片。"""
    return fetch_https_media(url, mime_type=mime_type, filename=filename, timeout=timeout, allow_pdf=False)


def resolve_media_source(
    url_or_data: str,
    *,
    mime_type: str = "",
    filename: str = "",
    allow_pdf: bool = False,
    defer_remote_fetch: bool = False,
) -> dict[str, Any]:
    """统一解析 data:... URI、公网 https:// URL 或带魔数头的裸 Base64 媒体数据。"""
    src = str(url_or_data or "").strip()
    if not src:
        raise ValueError("Media source URL or data URI is empty.")
    low = src.lower()
    if low.startswith("data:"):
        return parse_media_data_uri(src, filename=filename, allow_pdf=allow_pdf)
    if low.startswith("https://"):
        parsed = urllib.parse.urlparse(src)
        if not parsed.hostname:
            raise ValueError("Invalid https:// media URL: missing hostname.")
        if defer_remote_fetch:
            guess_mime = (mime_type or "").split(";", 1)[0].strip().lower()
            if not guess_mime:
                ext_l = Path(urllib.parse.unquote(parsed.path)).suffix.lower()
                guess_mime = "application/pdf" if (allow_pdf and ext_l == ".pdf") else "image/png"
            raw_url_name = Path(urllib.parse.unquote(parsed.path)).name
            fname = _normalize_media_filename(filename or raw_url_name, guess_mime)
            return {"deferred_url": src, "data": b"", "mime_type": guess_mime, "filename": fname}
        return fetch_https_media(src, mime_type=mime_type, filename=filename, allow_pdf=allow_pdf)
    if "://" not in src[:24]:
        try:
            return decode_base64_media(
                src,
                mime_type=mime_type,
                filename=filename,
                allow_pdf=allow_pdf,
                require_magic=not bool(mime_type),
            )
        except ValueError:
            pass
    raise ValueError("Only data:image/...;base64,... or https:// image URLs are supported.")


def resolve_image_source(
    url_or_data: str,
    *,
    mime_type: str = "",
    filename: str = "",
    defer_remote_fetch: bool = False,
) -> dict[str, Any]:
    """统一解析 data:image/... URI 或公网 https:// 图片 URL。"""
    return resolve_media_source(
        url_or_data,
        mime_type=mime_type,
        filename=filename,
        allow_pdf=False,
        defer_remote_fetch=defer_remote_fetch,
    )


def _get_explicit_loopback_test_origin() -> str:
    """仅当本地进程环境变量 `AGX_ORIGIN` 显式指定 `http://127.0.0.1:<port>` 时返回该回环基址。"""
    raw_env = os.environ.get("AGX_ORIGIN", "").strip().rstrip("/")
    if not raw_env:
        return ""
    parsed = urllib.parse.urlparse(raw_env)
    if parsed.scheme == "http" and parsed.hostname == "127.0.0.1" and parsed.port:
        return f"http://127.0.0.1:{parsed.port}"
    return ""


def _resolve_upload_target(state: dict[str, Any]) -> tuple[str, str, str]:
    raw_url = str(state.get("upload_url") or DEFAULT_UPLOAD_URL).strip()
    parsed = urllib.parse.urlparse(raw_url)
    host = (parsed.hostname or "").lower()
    loop_origin = _get_explicit_loopback_test_origin()
    if loop_origin and raw_url.startswith(f"{loop_origin}/"):
        upload_url = raw_url
    elif loop_origin and (not state.get("upload_url") or raw_url == DEFAULT_UPLOAD_URL):
        upload_url = f"{loop_origin}/upload/"
    else:
        upload_url = raw_url if (parsed.scheme == "https" and host in _ALLOWED_UPLOAD_HOSTS) else DEFAULT_UPLOAD_URL
    feed = str(state.get("upload_feed") or DEFAULT_UPLOAD_FEED).strip() or DEFAULT_UPLOAD_FEED
    pctx = str(state.get("upload_pctx") or DEFAULT_UPLOAD_PCTX).strip() or DEFAULT_UPLOAD_PCTX
    return upload_url, feed, pctx


def infer_bg3_file_type(mime_type: str, filename: str = "") -> str:
    """对齐 BG3 前端 V(mimeType, fileName) 映射为 FILE_TYPE_* 枚举。"""
    mime = str(mime_type or "").split(";", 1)[0].strip().lower()
    if mime.startswith("image/"):
        return "FILE_TYPE_IMAGE"
    if mime == "application/pdf":
        return "FILE_TYPE_PDF"
    if mime.startswith("audio/"):
        return "FILE_TYPE_AUDIO"
    if mime.startswith("video/"):
        return "FILE_TYPE_VIDEO"
    if mime == "application/json":
        return "FILE_TYPE_JSON"
    if mime.startswith("text/"):
        return "FILE_TYPE_TEXT"
    ext = Path(filename or "").suffix.lower()
    if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".avif", ".heic", ".heif", ".svg", ".ico", ".tiff"):
        return "FILE_TYPE_IMAGE"
    if ext == ".pdf":
        return "FILE_TYPE_PDF"
    return "FILE_TYPE_UNKNOWN"


def _scotty_account_cache_key(state: dict[str, Any], cookie_str: str) -> str:
    ident = str(state.get("gaia_id") or state.get("email") or cookie_str or "").strip()
    if not ident:
        return ""
    return hashlib.sha256(ident.encode("utf-8")).hexdigest()[:16]


def invalidate_scotty_blob_cache() -> None:
    """清空进程内 Scotty blobId 缓存。"""
    with _SCOTTY_CACHE_LOCK:
        _SCOTTY_BLOB_CACHE.clear()


def upload_scotty_blob(
    data: bytes,
    mime_type: str,
    state: dict[str, Any],
    cookie_str: str,
    *,
    filename: str = "image.png",
    timeout: int = 60,
    use_cache: bool = True,
) -> str:
    """通过 Google Scotty resumable upload 上传媒体字节并返回 blobId（内置账号级 SHA-256 TTL 缓存）。"""
    if not data:
        raise ValueError("Cannot upload empty media payload.")
    if not cookie_str:
        raise ScottyUploadError(401, "Missing session cookie for Scotty media upload.")

    norm_mime = str(mime_type or "image/png").split(";", 1)[0].strip().lower() or "image/png"
    acct_key = _scotty_account_cache_key(state, cookie_str)
    data_hash = hashlib.sha256(data).hexdigest()
    cache_key = (acct_key, data_hash, norm_mime)
    now_mono = time.monotonic()

    if use_cache and acct_key:
        with _SCOTTY_CACHE_LOCK:
            cached = _SCOTTY_BLOB_CACHE.get(cache_key)
            if cached is not None:
                cached_blob, exp_ts = cached
                if now_mono < exp_ts and cached_blob:
                    return cached_blob
                _SCOTTY_BLOB_CACHE.pop(cache_key, None)

    upload_url, feed, pctx = _resolve_upload_target(state)
    loop_origin = _get_explicit_loopback_test_origin()
    use_https_only = not (loop_origin and upload_url.startswith(f"{loop_origin}/"))
    eff_origin = _get_origin()
    base_hdrs = [
        f"Origin: {eff_origin}",
        f"Referer: {eff_origin}/",
        f"Push-ID: {feed}",
        f"X-Tenant-Id: {DEFAULT_UPLOAD_TENANT}",
        f"Cookie: {cookie_str}",
    ]
    if pctx:
        base_hdrs.append(f"X-Client-Pctx: {pctx}")

    start_hdrs = base_hdrs + [
        "X-Goog-Upload-Command: start",
        "X-Goog-Upload-Protocol: resumable",
        f"X-Goog-Upload-Header-Content-Length: {len(data)}",
        f"X-Goog-Upload-Header-Content-Type: {norm_mime}",
    ]
    st1, _, raw1 = run_curl_request(
        url=upload_url,
        method="POST",
        headers=start_hdrs,
        body=b"",
        include_headers=True,
        timeout=min(30, max(5, int(timeout))),
        with_meta=True,
        https_only=use_https_only,
    )
    hdrs1, body1 = _split_http_headers_and_body(raw1)
    if st1 != "200":
        code1 = int(st1) if st1.isdigit() else 502
        raise ScottyUploadError(code1, f"Scotty upload init failed (HTTP {st1 or 'unknown'}): {body1[:240]}")
    session_url = hdrs1.get("x-goog-upload-url") or hdrs1.get("location") or ""
    valid_session_url = session_url.startswith("https://") or (
        not use_https_only and bool(loop_origin) and session_url.startswith(f"{loop_origin}/")
    )
    if not valid_session_url:
        raise ScottyUploadError(502, "Scotty upload init did not return a valid HTTPS upload URL.")

    chunk_size = 2 * 1024 * 1024
    offset = 0
    final_hdrs: dict[str, str] = {}
    final_body = ""
    while offset < len(data):
        end = min(offset + chunk_size, len(data))
        is_last = end >= len(data)
        cmd = "upload, finalize" if is_last else "upload"
        chunk_hdrs = base_hdrs + [
            f"X-Goog-Upload-Command: {cmd}",
            f"X-Goog-Upload-Offset: {offset}",
            f"Content-Type: {norm_mime}",
        ]
        st2, _, raw2 = run_curl_request(
            url=session_url,
            method="POST",
            headers=chunk_hdrs,
            body=data[offset:end],
            include_headers=True,
            timeout=max(10, int(timeout)),
            with_meta=True,
            https_only=use_https_only,
        )
        hdrs2, body2 = _split_http_headers_and_body(raw2)
        if st2 != "200":
            code2 = int(st2) if st2.isdigit() else 502
            raise ScottyUploadError(code2, f"Scotty chunk upload failed at offset {offset} (HTTP {st2 or 'unknown'}): {body2[:240]}")
        offset = end
        final_hdrs, final_body = hdrs2, body2
        if hdrs2.get("x-goog-upload-status", "").lower() == "final":
            break

    blob_id = (
        final_hdrs.get("x-goog-upload-header-blob-id")
        or final_hdrs.get("x-goog-upload-blob-id")
        or final_hdrs.get("x-goog-upload-id")
        or ""
    ).strip()
    if not blob_id and final_body.strip():
        try:
            parsed = json.loads(final_body)
            if isinstance(parsed, dict):
                for k in ("blobId", "scottyBlobId", "blob_ref", "blobRef", "id"):
                    val = parsed.get(k)
                    if isinstance(val, str) and val.strip():
                        blob_id = val.strip()
                        break
        except json.JSONDecodeError:
            blob_id = final_body.strip()
    if not blob_id:
        raise ScottyUploadError(502, "Scotty upload completed without returning a blobId.")

    if use_cache and acct_key:
        with _SCOTTY_CACHE_LOCK:
            if len(_SCOTTY_BLOB_CACHE) >= _SCOTTY_BLOB_MAX_ENTRIES:
                expired_keys = [k for k, (_, exp) in _SCOTTY_BLOB_CACHE.items() if now_mono >= exp]
                for k in expired_keys:
                    _SCOTTY_BLOB_CACHE.pop(k, None)
                while len(_SCOTTY_BLOB_CACHE) >= _SCOTTY_BLOB_MAX_ENTRIES:
                    oldest_key = next(iter(_SCOTTY_BLOB_CACHE))
                    _SCOTTY_BLOB_CACHE.pop(oldest_key, None)
            _SCOTTY_BLOB_CACHE[cache_key] = (blob_id, time.monotonic() + _SCOTTY_BLOB_TTL_SECONDS)

    return blob_id


def _try_auto_refresh_session(
    state: dict[str, Any],
    *,
    cookie_file: Path | None = None,
    state_file: Path | None = None,
    profile_dir: Path | None = None,
    expected_email: str = "",
) -> tuple[bool, str, dict[str, Any]]:
    """根据 cookie_source.mode 智能调度本机 Chrome 或无头 CDP Profile 自动续期 Google 会话 Cookie。"""
    st = state if isinstance(state, dict) else {}
    src = st.get("cookie_source") if isinstance(st.get("cookie_source"), dict) else {}
    mode = str(src.get("mode") or "").strip().lower()

    eff_cf = (
        Path(cookie_file).expanduser()
        if cookie_file is not None
        else (Path(str(st["_cookie_file"])).expanduser() if st.get("_cookie_file") else None)
    )
    eff_sf = (
        Path(state_file).expanduser()
        if state_file is not None
        else (Path(str(st["_state_file"])).expanduser() if st.get("_state_file") else None)
    )
    eff_prof = (
        Path(profile_dir).expanduser()
        if profile_dir is not None
        else (
            Path(str(src["profile_dir"])).expanduser()
            if src.get("profile_dir")
            else (Path(str(st["_account_dir"])).expanduser() / "cdp-profile" if st.get("_account_dir") else None)
        )
    )
    exp_em = str(expected_email or "").strip()

    def _run_chrome() -> tuple[bool, str, dict[str, Any]]:
        try:
            import chrome_cookie as _cc

            ref_ok, new_ck, new_st = _cc.try_auto_refresh_from_chrome(
                st,
                cookie_file=eff_cf,
                state_file=eff_sf,
                expected_email=exp_em,
            )
            if ref_ok and new_ck:
                out_st = dict(new_st)
                out_st["_refreshed_cookie"] = new_ck
                return True, new_ck, out_st
        except Exception:  # noqa: BLE001
            pass
        return False, "", {}

    def _run_cdp() -> tuple[bool, str, dict[str, Any]]:
        try:
            import cdp_cookie as _cdp

            cdp_in = dict(st)
            if exp_em and not cdp_in.get("email"):
                cdp_in["email"] = exp_em
            ref_ok2, new_ck2, new_st2 = _cdp.try_auto_refresh_from_cdp(
                cdp_in,
                cookie_file=eff_cf,
                state_file=eff_sf,
                profile_dir=eff_prof,
            )
            if ref_ok2 and new_ck2:
                got_em = str(new_st2.get("email") or "").strip().lower()
                if exp_em and got_em and got_em != exp_em.lower():
                    return False, "", {}
                out_st2 = dict(new_st2)
                out_st2["_refreshed_cookie"] = new_ck2
                return True, new_ck2, out_st2
        except Exception:  # noqa: BLE001
            pass
        return False, "", {}

    if mode == "cdp":
        ok1, ck1, st1 = _run_cdp()
        if ok1:
            return True, ck1, st1
        return _run_chrome()

    ok1, ck1, st1 = _run_chrome()
    if ok1:
        return True, ck1, st1
    return _run_cdp()


def upload_media_attachments(
    media_items: list[dict[str, Any]],
    state: dict[str, Any],
    cookie_str: str,
    *,
    timeout: int = 60,
) -> list[dict[str, Any]]:
    """批量上传媒体项并构造 BG3 query.attachments 列表（401/403 时尝试自动续期会话重试一次）。"""
    if not media_items:
        return []
    if not cookie_str:
        raise ScottyUploadError(401, "Missing session cookie for Scotty media upload.")

    def _upload_all(cur_state: dict[str, Any], cur_cookie: str, *, use_cache: bool = True) -> list[dict[str, Any]]:
        def _one(item: dict[str, Any]) -> dict[str, Any]:
            if "blob" in item and "name" in item:
                return item
            resolved = item
            if not resolved.get("data") and resolved.get("deferred_url"):
                resolved = fetch_https_media(
                    str(resolved["deferred_url"]),
                    mime_type=str(resolved.get("mime_type") or ""),
                    filename=str(resolved.get("filename") or ""),
                    timeout=min(30, max(10, int(timeout))),
                    allow_pdf=True,
                )
            mime = str(resolved.get("mime_type") or "image/png")
            fname = str(resolved.get("filename") or "image.png")
            blob_id = upload_scotty_blob(
                resolved["data"],
                mime,
                cur_state,
                cur_cookie,
                filename=fname,
                timeout=timeout,
                use_cache=use_cache,
            )
            return {
                "name": fname,
                "blob": {
                    "fileType": infer_bg3_file_type(mime, fname),
                    "mimeType": mime,
                    "blobId": blob_id,
                },
            }

        if len(media_items) == 1:
            return [_one(media_items[0])]
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(media_items))) as pool:
            return list(pool.map(_one, media_items))

    try:
        return _upload_all(state, cookie_str, use_cache=True)
    except ScottyUploadError as exc:
        if exc.status_code in (401, 403):
            slot_cf = Path(str(state["_cookie_file"])).expanduser() if state.get("_cookie_file") else None
            slot_sf = Path(str(state["_state_file"])).expanduser() if state.get("_state_file") else None
            slot_prof = (
                Path(str(state["_account_dir"])).expanduser() / "cdp-profile"
                if state.get("_account_dir")
                else None
            )
            ref_ok, new_ck, new_st = _try_auto_refresh_session(
                state,
                cookie_file=slot_cf,
                state_file=slot_sf,
                profile_dir=slot_prof,
                expected_email=str(state.get("email") or "").strip(),
            )
            if ref_ok and new_ck:
                state.update(new_st)
                state["_refreshed_cookie"] = new_ck
                invalidate_scotty_blob_cache()
                return _upload_all(state, new_ck, use_cache=False)
        raise


def run_curl(args: list[str], timeout: int = 30) -> str:
    """执行系统 curl 命令并返回 stdout 文本（兼容直传参数调用）。"""
    cmd = ["curl"] + args
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if proc.returncode != 0:
        err = proc.stderr.strip() or f"exit code {proc.returncode}"
        raise RuntimeError(i18n.tr(f"curl 执行失败: {err}"))
    return proc.stdout


def run_curl_with_status(args: list[str], timeout: int = 30) -> tuple[str, str]:
    """执行 curl 并分离返回 (http_status, body_text)。"""
    marker = "\n__HTTP_STATUS__:"
    raw = run_curl(["-w", f"{marker}%{{http_code}}"] + args, timeout=timeout)
    if marker in raw:
        body, _, status = raw.rpartition(marker)
        return status.strip(), body
    return "", raw


def load_cookie(cookie_file: Path | None = None) -> str:
    """按优先级加载 Cookie：显式文件 > 环境变量 GEMINI_COOKIE > 默认 cookie.txt。"""
    if cookie_file is not None:
        if not cookie_file.exists():
            raise FileNotFoundError(i18n.tr(f"未找到指定的 Cookie 文件: {cookie_file}"))
        return parse_cookie_input(cookie_file.read_text(encoding="utf-8"))

    env_cookie = os.environ.get("GEMINI_COOKIE", "").strip()
    if env_cookie:
        return parse_cookie_input(env_cookie)

    if COOKIE_FILE.exists():
        return parse_cookie_input(COOKIE_FILE.read_text(encoding="utf-8"))
    return ""


def load_state() -> dict[str, Any]:
    """读取本地会话状态缓存（受跨进程排他锁保护）。"""
    with _state_flock():
        if not STATE_FILE.exists():
            return {}
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, OSError):
            return {}


def pick_best_account_model(state: dict[str, Any] | None = None) -> tuple[str, str]:
    """根据当前账号 otAQ7b 实时下发的 available_models 动态选择该账号订阅下的最优可用模型与思考强度。"""
    st = state if isinstance(state, dict) else {}
    avail = st.get("available_models")
    if not isinstance(avail, list) or not avail:
        return "auto", "high"
    tier_order: tuple[tuple[str, str, str], ...] = (
        ("MODE_CATEGORY_ULTRA", "ultra", "high"),
        ("MODE_CATEGORY_PRO", "pro", "high"),
        ("MODE_CATEGORY_THINKING", "thinking", "high"),
        ("MODE_CATEGORY_FAST_DYNAMIC_THINKING", "fast-dynamic", "high"),
        ("MODE_CATEGORY_FLASH_PLUS", "flash-plus", "high"),
        ("MODE_CATEGORY_FAST", "fast", "high"),
        ("MODE_CATEGORY_FLASH_LITE", "flash-lite", "high"),
        ("MODE_CATEGORY_AUTO", "auto", "high"),
    )
    for cat_enum, fallback_alias, rec_effort in tier_order:
        for rec in avail:
            if not isinstance(rec, dict):
                continue
            if str(rec.get("mode_category") or "").strip() == cat_enum:
                aliases = model_short_aliases(rec)
                chosen = aliases[0] if aliases else (str(rec.get("id") or "").strip() or fallback_alias)
                return chosen, rec_effort
    first = next((r for r in avail if isinstance(r, dict)), None)
    if first:
        aliases = model_short_aliases(first)
        return (aliases[0] if aliases else (str(first.get("id") or "auto"))), "high"
    return "auto", "high"


def normalize_feature_mode_setting(raw_feature: str | None) -> str:
    """规范化配置层或命令行传入的 `feature_mode` 设定值，保留 `'auto'` 以便在实际请求确定模型时再延迟求值。"""
    val = str(raw_feature or "").strip().lower()
    if not val or val == "auto":
        return "auto"
    if val in ("standard", "none", "app", "web"):
        return "chat"
    return val


def resolve_effective_feature_mode(
    raw_feature: str | None,
    state: dict[str, Any] | None = None,
    *,
    mode_cat_enum: str = "",
    model: str = "",
    mode_id: str = "",
    dm: bool = False,
) -> str:
    """按实际请求模型与账号能力解析最终生效的 `feature_mode`（Issue #8 / #19）：
    - 显式指定 `'remy'` / `'janus'` / `'vesper'` / `'chat'` 时原样遵循；
    - `'auto'` 时：`MODE_CATEGORY_ULTRA`（4 Carbon）或 `--dm` 走 `'remy'`；非 Ultra 模型（4 Neon / 4 Hydrogen 等）
      走 `'chat'`，确保 `effort=high`/`medium`（`THINKING_LEVEL_EXTENDED`/`MEDIUM`）在服务端真实生效而不被锁回 `STANDARD`。
    """
    setting = normalize_feature_mode_setting(raw_feature)
    st = state if isinstance(state, dict) else {}
    if setting != "auto":
        if setting in FEATURE_MODE_MAP:
            return setting
        return "remy" if bool(st.get("agent_supported", True)) else "chat"
    if not bool(st.get("agent_supported", True)):
        return "chat"
    if dm:
        return "remy"

    cat = str(mode_cat_enum or "").strip()
    if not cat and (model or mode_id):
        m_probe = str(model or "").strip()
        if m_probe.lower() in ("auto-best", "best"):
            m_probe = pick_best_account_model(st)[0]
        try:
            cat, _, _ = resolve_model_spec(m_probe or None, mode_id or None, st)
        except Exception:  # noqa: BLE001
            cat = ""

    if cat == "MODE_CATEGORY_ULTRA":
        return "remy"
    if cat and cat not in ("MODE_CATEGORY_AUTO", "MODE_CATEGORY_UNSPECIFIED"):
        return "chat"

    avail = st.get("available_models")
    if isinstance(avail, list) and avail:
        has_ultra = any(
            isinstance(r, dict) and str(r.get("mode_category") or "").strip() == "MODE_CATEGORY_ULTRA"
            for r in avail
        )
        return "remy" if has_ultra else "chat"

    m_low = str(model or "").strip().lower()
    if any(k in m_low for k in ("neon", "hydrogen", "pro", "fast", "flash", "thinking")):
        return "chat"
    return "remy"


def _normalize_feature_mode_key(
    raw_feature: str | None,
    state: dict[str, Any] | None = None,
    *,
    mode_cat_enum: str = "",
    model: str = "",
    mode_id: str = "",
    dm: bool = False,
) -> str:
    return resolve_effective_feature_mode(
        raw_feature,
        state,
        mode_cat_enum=mode_cat_enum,
        model=model,
        mode_id=mode_id,
        dm=dm,
    )


def get_effective_defaults(state: dict[str, Any]) -> dict[str, str]:
    """合并内置自适应默认配置、`agx use` 状态、`config.json` 显式用户覆写与 `AGX_*` 环境变量。"""
    merged = dict(BUILTIN_DEFAULTS)

    saved = state.get("defaults")
    if isinstance(saved, dict):
        for key in BUILTIN_DEFAULTS:
            if key in saved and isinstance(saved[key], str):
                if key == "feature_mode" and saved[key].strip().lower() == "remy" and not bool(saved.get("feature_mode_explicit")):
                    # 平滑迁移历史版本 `/save` 将过早拍扁的 `'remy'` 顺手固化进 `session_state.json` 的遗留值
                    continue
                if key in ("mode_id", "routing_variant_id") or saved[key] != "":
                    merged[key] = saved[key]

    try:
        import user_config as _uc

        raw_disk = _uc.load_raw_disk_config()
        disk_defs = raw_disk.get("defaults") if isinstance(raw_disk.get("defaults"), dict) else {}
    except Exception:  # noqa: BLE001
        disk_defs = {}
    for key in BUILTIN_DEFAULTS:
        if key in disk_defs and isinstance(disk_defs[key], str):
            if key in ("mode_id", "routing_variant_id") or disk_defs[key] != "":
                merged[key] = disk_defs[key]

    env_map = (
        ("AGX_DEFAULT_MODEL", "model"),
        ("AGX_DEFAULT_MODE_ID", "mode_id"),
        ("AGX_DEFAULT_EFFORT", "effort"),
        ("AGX_DEFAULT_TRANSPORT", "mode"),
        ("AGX_FEATURE_MODE", "feature_mode"),
    )
    for env_k, key in env_map:
        ev = os.environ.get(env_k, "").strip()
        if ev:
            merged[key] = ev

    best_m, best_e = pick_best_account_model(state)
    if merged["model"].strip().lower() in ("", "auto-best", "best"):
        merged["model"] = best_m
    if merged["effort"].strip().lower() in ("", "auto-best", "best"):
        merged["effort"] = best_e
    norm_fm_setting = normalize_feature_mode_setting(merged["feature_mode"])
    merged["feature_mode"] = norm_fm_setting if (norm_fm_setting == "auto" or norm_fm_setting in FEATURE_MODE_MAP) else "auto"
    return merged


def resolve_effective_transport(
    explicit_transport: str | None,
    defaults: dict[str, str],
    cookie_str: str = "",
) -> str:
    """解析实际生效的上游传输通道（默认 webchannel 以完整保留 Carbon/Neon 路由；未显式指定且缺签名键时平滑回退 http）。"""
    raw_exp = str(explicit_transport or "").strip().lower()
    if raw_exp in ("http", "webchannel"):
        return raw_exp
    cand = str(defaults.get("mode") or BUILTIN_DEFAULTS["mode"] or "webchannel").strip().lower()
    if cand not in ("http", "webchannel"):
        cand = "webchannel"
    if cand == "webchannel":
        if not cookie_str:
            return "http"
        health = check_cookie_health(cookie_to_dict(cookie_str))
        if not health.get("signing_ok"):
            return "http"
    return cand


_TRANSIENT_RUNTIME_STATE_KEYS = frozenset({
    "_account_name",
    "_account_dir",
    "_cookie_file",
    "_state_file",
    "_refreshed_cookie",
})


def _strip_transient_state_keys(state: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in state.items() if k not in _TRANSIENT_RUNTIME_STATE_KEYS}


def _decorate_slot_state(slot: Any, base_state: dict[str, Any] | None = None) -> dict[str, Any]:
    st = dict(base_state if isinstance(base_state, dict) else slot.state)
    st["_account_name"] = slot.name
    st["_account_dir"] = str(slot.account_dir)
    st["_cookie_file"] = str(slot.cookie_file)
    st["_state_file"] = str(slot.state_file)
    return st


def _read_state_file_raw(target_sf: Path) -> dict[str, Any]:
    if not target_sf.is_file():
        return {}
    try:
        loaded = json.loads(target_sf.read_text(encoding="utf-8"))
        return _strip_transient_state_keys(loaded) if isinstance(loaded, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _persist_state_for_target(
    state: dict[str, Any],
    *,
    update_xsrf: str | None = None,
    update_last_conversation: dict[str, Any] | None = None,
    write_env_if_root: bool = False,
) -> None:
    """按 state 绑定的 `_state_file` 定向落盘运行时字段（非根槽位绝不污染全局根 `session_state.json`）。"""
    raw_sf = str(state.get("_state_file") or "").strip()
    target_sf = Path(raw_sf).expanduser() if raw_sf else STATE_FILE
    is_root = target_sf.resolve() == STATE_FILE.resolve()
    if is_root:
        with _state_flock():
            disk_st = load_state()
            base_st = _strip_transient_state_keys(disk_st if disk_st else state)
            if update_xsrf is not None:
                base_st["graphql_xsrf"] = update_xsrf
            if update_last_conversation is not None:
                base_st["last_conversation"] = update_last_conversation
            save_state(base_st)
            if write_env_if_root:
                save_env_file(base_st)
        return

    disk_slot = _read_state_file_raw(target_sf)
    base_slot = dict(disk_slot if disk_slot else _strip_transient_state_keys(state))
    if update_xsrf is not None:
        base_slot["graphql_xsrf"] = update_xsrf
    if update_last_conversation is not None:
        base_slot["last_conversation"] = update_last_conversation
    write_secret_file(target_sf, json.dumps(base_slot, ensure_ascii=False, indent=2) + "\n")


def save_state(state: dict[str, Any]) -> None:
    """保存会话状态并保持 0600 权限（受跨进程排他锁保护）。"""
    clean = _strip_transient_state_keys(state)
    with _state_flock():
        write_secret_file(
            STATE_FILE,
            json.dumps(clean, ensure_ascii=False, indent=2) + "\n",
        )


def save_env_file(state: dict[str, Any]) -> None:
    """生成可直接 source 的环境变量文件（不硬编码明文 Cookie）。"""
    defaults = get_effective_defaults(state)
    rpc_prefix = normalize_rpc_prefix(str(state.get("rpc_prefix", DEFAULT_RPC_PREFIX)))
    cookie_path_q = shlex.quote(str(COOKIE_FILE))
    lines = [
        "# 由 agx sync 自动生成；可安全 source",
        f'if [ -f {cookie_path_q} ]; then export GEMINI_COOKIE="$(cat {cookie_path_q})"; fi',
        f"export GEMINI_BL={shlex.quote(str(state.get('bl', DEFAULT_BL)))}",
        f"export GEMINI_FSID={shlex.quote(str(state.get('f_sid', '')))}",
        f"export GEMINI_SNLM0E={shlex.quote(str(state.get('snlm0e', '')))}",
        f"export GEMINI_PI9WOB={shlex.quote(str(state.get('server_token', '')))}",
        f"export GEMINI_API_KEY={shlex.quote(str(state.get('api_key', DEFAULT_API_KEY)))}",
        f"export GEMINI_AUTHUSER={shlex.quote(str(state.get('authuser', '0')))}",
        f"export GEMINI_RPC_PREFIX={shlex.quote(rpc_prefix)}",
        f"export GEMINI_XSRF={shlex.quote(str(state.get('graphql_xsrf', '')))}",
        f"export GEMINI_PA_HOST={shlex.quote(str(state.get('pa_host', DEFAULT_PA_HOST)))}",
        f"export GEMINI_MODEL={shlex.quote(defaults['model'])}",
        f"export GEMINI_MODE_ID={shlex.quote(defaults['mode_id'])}",
        f"export GEMINI_EFFORT={shlex.quote(defaults['effort'])}",
    ]
    write_secret_file(ENV_FILE, "\n".join(lines) + "\n")


def parse_wiz_global_data(html: str) -> dict[str, Any]:
    """从 /agent 页面 HTML 使用 JSONDecoder.raw_decode 稳健提取 window.WIZ_global_data。"""
    match = re.search(r"window\.WIZ_global_data\s*=\s*", html)
    if not match:
        raise ValueError(i18n.tr("未能从 /agent 页面提取 window.WIZ_global_data（可能被重定向到了登录页或风控页）"))
    decoder = json.JSONDecoder()
    obj, _ = decoder.raw_decode(html, match.end())
    if not isinstance(obj, dict):
        raise ValueError(i18n.tr("window.WIZ_global_data 不是合法的 JSON 对象"))
    return obj


def extract_flags(wiz: dict[str, Any]) -> dict[str, Any]:
    """容错解析 TSDtV 中的实验开关字典。"""
    raw_tsdtv = wiz.get("TSDtV")
    if not raw_tsdtv:
        return {}
    try:
        parsed = json.loads(raw_tsdtv) if isinstance(raw_tsdtv, str) else raw_tsdtv
    except json.JSONDecodeError:
        return {}
    flags = parsed.get("flags", {}) if isinstance(parsed, dict) else {}
    return {fid: flags.get(fid, "(未下发)") for fid in FLAG_LABELS}


def strip_xssi_prefix(text: str) -> str:
    """条件剥离 Google API 可选的 )]}' 防 XSSI 前缀。"""
    cleaned = text.lstrip()
    if cleaned.startswith(")]}'"):
        newline_idx = cleaned.find("\n")
        return cleaned[newline_idx + 1 :] if newline_idx != -1 else ""
    return cleaned


def fetch_graphql_xsrf(
    cookie_str: str,
    rpc_prefix: str = DEFAULT_RPC_PREFIX,
    timeout: int = 20,
) -> tuple[str, str]:
    """请求 GraphQL XSRF 令牌并严格校验 HTTP 200 与纯文本格式，避免把 HTML 错误页误当令牌。"""
    xsrf_url = build_rpc_endpoints(rpc_prefix)["xsrf_url"]
    headers = ["Accept: text/plain"]
    if cookie_str:
        headers.append(f"Cookie: {cookie_str}")
    status, _, body = run_curl_request(
        url=xsrf_url,
        method="GET",
        headers=headers,
        timeout=timeout,
        with_meta=True,
    )
    token = body.strip("\r\n ")
    if status != "200" or not token:
        return status, ""
    if token.startswith("<") or "\n" in token or "\r" in token or len(token) > 512:
        return status, ""
    return status, token


def call_batchexecute(
    rpc_id: str,
    inner_payload: str,
    cookie_str: str,
    bl: str,
    f_sid: str = "",
    snlm0e: str = "",
    rpc_prefix: str = DEFAULT_RPC_PREFIX,
    timeout: int = 20,
    source_path: str = "/agent",
) -> tuple[str, list[list[Any]]]:
    """调用 batchexecute 并解析 wrb.fr / er 响应行。"""
    batchexecute_url = build_rpc_endpoints(rpc_prefix)["batchexecute_url"]
    reqid = str(int(time.time() * 1000) % 900000 + 100000)
    eff_bl = bl or _get_effective_default_bl()
    eff_origin = _get_origin()
    clean_sp = "/" + str(source_path or "/agent").strip().lstrip("/")
    if clean_sp not in ("/agent", "/app"):
        clean_sp = "/agent"
    url = (
        f"{batchexecute_url}?rpcids={urllib.parse.quote(rpc_id, safe='')}"
        f"&source-path={urllib.parse.quote(clean_sp, safe='/')}&bl={urllib.parse.quote(eff_bl, safe='')}"
        f"&hl=en-US&_reqid={reqid}&rt=c"
    )
    if f_sid:
        url += f"&f.sid={urllib.parse.quote(f_sid, safe='')}"

    f_req = json.dumps([[[rpc_id, inner_payload, None, "generic"]]], separators=(",", ":"))
    form_fields: list[tuple[str, str]] = [("f.req", f_req)]
    if snlm0e:
        form_fields.append(("at", snlm0e))
    encoded_body = urllib.parse.urlencode(form_fields)

    headers = [
        f"Origin: {eff_origin}",
        f"Referer: {eff_origin}{clean_sp}",
        "X-Same-Domain: 1",
        "Content-Type: application/x-www-form-urlencoded;charset=UTF-8",
    ]
    if cookie_str:
        headers.append(f"Cookie: {cookie_str}")

    http_status, _, body_text = run_curl_request(
        url=url,
        method="POST",
        headers=headers,
        body=encoded_body,
        timeout=timeout,
        with_meta=True,
    )
    entries: list[list[Any]] = []
    cleaned = strip_xssi_prefix(body_text)
    for line in cleaned.splitlines():
        s = line.strip()
        if not s.startswith("["):
            continue
        try:
            row = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(row, list):
            for entry in row:
                if isinstance(entry, list) and len(entry) >= 3:
                    entries.append(entry)
    return http_status, entries


def fetch_available_models(
    cookie_str: str,
    bl: str,
    f_sid: str = "",
    snlm0e: str = "",
    rpc_prefix: str = DEFAULT_RPC_PREFIX,
    source_path: str = "/agent",
) -> list[dict[str, str]]:
    """通过 batchexecute otAQ7b (GetUserStatus) 拉取当前账号实时可用模型列表（含 item[17] modeCategory）。"""
    try:
        _, entries = call_batchexecute(
            rpc_id="otAQ7b",
            inner_payload="[]",
            cookie_str=cookie_str,
            bl=bl,
            f_sid=f_sid,
            snlm0e=snlm0e,
            rpc_prefix=rpc_prefix,
            timeout=20,
            source_path=source_path,
        )
    except Exception:
        return []

    models: list[dict[str, str]] = []
    for entry in entries:
        if entry[0] == "wrb.fr" and entry[1] == "otAQ7b" and entry[2]:
            try:
                data = json.loads(entry[2])
            except json.JSONDecodeError:
                continue
            if not (isinstance(data, list) and len(data) > 15 and isinstance(data[15], list)):
                continue
            for item in data[15]:
                if not (isinstance(item, list) and len(item) >= 3):
                    continue
                mid = str(item[0] or "").strip()
                if not mid:
                    continue
                # 对齐 vLefie.js _.Qkd.prototype.wF = _.Rf(this, 18) -> index 17
                cat_enum = ""
                if len(item) > 17 and isinstance(item[17], int):
                    cat_enum = MODE_CATEGORY_INT_TO_ENUM.get(item[17], "")
                models.append({
                    "id": mid,
                    "title": str(item[1] or "").strip(),
                    "description": str(item[2] or "").strip(),
                    "mode_category": cat_enum,
                })
    return models


def find_model_record(
    mode_cat_enum: str,
    mode_id: str,
    state: dict[str, Any],
) -> dict[str, Any] | None:
    """按 mode_id 或 mode_category 从已同步的 available_models 查找对应模型信息。"""
    avail = state.get("available_models", [])
    if not isinstance(avail, list):
        return None
    target_id = (mode_id or "").strip().lower()
    if target_id:
        for item in avail:
            if isinstance(item, dict) and str(item.get("id", "")).strip().lower() == target_id:
                return item
    if mode_cat_enum:
        cat_matches = [
            item
            for item in avail
            if isinstance(item, dict) and str(item.get("mode_category", "")).strip() == mode_cat_enum
        ]
        if len(cat_matches) == 1:
            return cat_matches[0]
    return None


def model_display_name_from_record(rec: dict[str, Any]) -> str:
    """提取适合展示的真实模型名称（如 4 Carbon / 4 Neon / 4 Hydrogen / Auto）。"""
    title = str(rec.get("title", "") or "").strip()
    desc = str(rec.get("description", "") or "").strip()
    if desc and len(desc) <= 24 and "." not in desc and title and title.lower() in desc.lower():
        return desc
    return title or desc


def model_short_aliases(rec: dict[str, Any]) -> list[str]:
    """为实时可用模型生成可直接用于 -m 的快捷别名列表。"""
    aliases: list[str] = []
    title = str(rec.get("title", "") or "").strip()
    desc = str(rec.get("description", "") or "").strip()
    cat = str(rec.get("mode_category", "") or "").strip()

    sources: list[str] = []
    if title:
        sources.append(title)
    if desc and len(desc) <= 24 and "." not in desc and title and title.lower() in desc.lower():
        sources.append(desc)

    for source in sources:
        words = [w.lower() for w in re.split(r"[\s_-]+", source) if w and not w.isdigit()]
        if len(words) == 1 and words[0] not in aliases:
            aliases.append(words[0])
        elif len(words) > 1:
            hyphen = re.sub(r"[\s_]+", "-", source.lower())
            if hyphen not in aliases:
                aliases.append(hyphen)
            alnum_hyphen = re.sub(r"[^a-z0-9]+", "-", source.lower()).strip("-")
            if alnum_hyphen and alnum_hyphen not in aliases:
                aliases.append(alnum_hyphen)

    for alias, (enum_name, _) in MODE_CATEGORY_SPECS.items():
        if enum_name == cat and alias not in aliases:
            aliases.append(alias)
            break
    return aliases


def format_model_display(
    mode_cat_enum: str,
    mode_id: str,
    state: dict[str, Any],
) -> str:
    """组合真实模型名与类别短名，例如 '4 Carbon (ultra)' 或 '4 Neon (pro)'。"""
    rec = find_model_record(mode_cat_enum, mode_id, state)
    short_cat = ""
    for alias, (enum_name, _) in MODE_CATEGORY_SPECS.items():
        if enum_name == mode_cat_enum:
            short_cat = alias
            break

    if rec is not None:
        name = model_display_name_from_record(rec)
        if name:
            if short_cat and name.lower() != short_cat:
                return f"{name} ({short_cat})"
            return name
    if mode_cat_enum and mode_cat_enum != "MODE_CATEGORY_UNSPECIFIED":
        return f"{mode_cat_enum} ({short_cat})" if short_cat else mode_cat_enum
    return mode_id or i18n.tr("(自动)")


def resolve_model_spec(
    model_input: str,
    mode_id_override: str,
    state: dict[str, Any],
) -> tuple[str, int, str]:
    """将模型别名、真实代号（如 carbon/neon/hydrogen）、枚举名、或 16 位 hex ID 解析为 (类别枚举, 类别整数, modeId)。"""
    raw = (model_input or "").strip()
    if raw.lower() in ("auto-best", "best"):
        raw, _ = pick_best_account_model(state)
    override_id = (mode_id_override or "").strip()
    if override_id.lower() in ("auto", "none", "clear"):
        override_id = ""
    avail = state.get("available_models", [])
    if not isinstance(avail, list):
        avail = []

    def _auto_downgrade_if_unavailable(cat_enum: str, cat_num: int, resolved_id: str) -> tuple[str, int, str]:
        """当账号已登录且拥有实时模型列表，但并不具备所请求的高阶订阅档位（如非 Ultra 账号请求 carbon/ultra）时，自动平滑适配到该账号最高可用档位。"""
        if override_id or resolved_id or not avail or not bool(state.get("logged_in")):
            return cat_enum, cat_num, resolved_id
        if cat_enum in ("", "MODE_CATEGORY_AUTO", "MODE_CATEGORY_UNSPECIFIED"):
            return cat_enum, cat_num, resolved_id
        has_cat = any(isinstance(m, dict) and str(m.get("mode_category") or "").strip() == cat_enum for m in avail)
        if has_cat:
            return cat_enum, cat_num, resolved_id
        cfg = _load_user_cfg()
        allow_dg = bool(((cfg.get("defaults") or {}).get("auto_downgrade_model", True)))
        if not allow_dg:
            return cat_enum, cat_num, resolved_id
        best_alias, _ = pick_best_account_model(state)
        if best_alias and best_alias.lower() != raw.lower():
            for m in avail:
                if not isinstance(m, dict):
                    continue
                if best_alias in model_short_aliases(m) or str(m.get("id") or "") == best_alias:
                    m_id = str(m.get("id") or "").strip()
                    m_cat = str(m.get("mode_category") or "").strip()
                    m_num = MODE_CATEGORY_ENUM_TO_INT.get(m_cat, 0)
                    return m_cat, m_num, m_id
        return cat_enum, cat_num, resolved_id

    def match_available_id(target_title_key: str, target_cat_enum: str = "") -> str:
        # 优先按 otAQ7b item[17] 下发的 mode_category 唯一匹配，再按 title/description 唯一匹配
        if target_cat_enum:
            cat_matches = [
                str(m.get("id", "")).strip()
                for m in avail
                if isinstance(m, dict)
                and str(m.get("mode_category", "")).strip() == target_cat_enum
                and m.get("id")
            ]
            if len(cat_matches) == 1:
                return cat_matches[0]
        matches = [
            str(m.get("id", "")).strip()
            for m in avail
            if isinstance(m, dict)
            and (
                re.sub(r"[\s_]+", "-", str(m.get("title", "")).strip().lower()) == target_title_key
                or re.sub(r"[\s_]+", "-", str(m.get("description", "")).strip().lower()) == target_title_key
            )
            and m.get("id")
        ]
        return matches[0] if len(matches) == 1 else ""

    if not raw:
        if override_id:
            norm_id = override_id.lower() if re.fullmatch(r"[0-9a-fA-F]{16}", override_id) else override_id
            rec = find_model_record("", norm_id, state)
            cat_enum = str(rec.get("mode_category", "")).strip() if rec else ""
            cat_num = MODE_CATEGORY_ENUM_TO_INT.get(cat_enum, 0)
            return cat_enum, cat_num, norm_id
        return "MODE_CATEGORY_FAST", 1, match_available_id("fast", "MODE_CATEGORY_FAST")

    lower_key = re.sub(r"[\s_]+", "-", raw.lower())
    upper_key = re.sub(r"[\s-]+", "_", raw.upper())

    if lower_key in MODE_CATEGORY_SPECS:
        cat_enum, cat_num = MODE_CATEGORY_SPECS[lower_key]
        resolved_id = override_id or match_available_id(lower_key, cat_enum)
        return _auto_downgrade_if_unavailable(cat_enum, cat_num, resolved_id)

    if upper_key in MODE_CATEGORY_ENUM_TO_INT:
        cat_num = MODE_CATEGORY_ENUM_TO_INT[upper_key]
        short = upper_key.removeprefix("MODE_CATEGORY_").lower().replace("_", "-")
        resolved_id = override_id or match_available_id(short, upper_key)
        return _auto_downgrade_if_unavailable(upper_key, cat_num, resolved_id)

    if re.fullmatch(r"[0-9a-fA-F]{16}", raw):
        norm_id = override_id or raw.lower()
        cat_enum, cat_num = "", 0
        for item in avail:
            if isinstance(item, dict) and str(item.get("id", "")).lower() == norm_id:
                item_cat = str(item.get("mode_category", "")).strip()
                if item_cat in MODE_CATEGORY_ENUM_TO_INT and item_cat != "MODE_CATEGORY_UNSPECIFIED":
                    cat_enum = item_cat
                    cat_num = MODE_CATEGORY_ENUM_TO_INT[item_cat]
                else:
                    t_key = re.sub(r"[\s_]+", "-", str(item.get("title", "")).strip().lower())
                    if t_key in MODE_CATEGORY_SPECS:
                        cat_enum, cat_num = MODE_CATEGORY_SPECS[t_key]
                break
        return cat_enum, cat_num, norm_id

    # 动态匹配 available_models（精确 title / description 归一化匹配 -> 唯一词元匹配，兼容 carbon/neon/hydrogen 等）
    def _match_record_to_tuple(matched_item: dict[str, Any]) -> tuple[str, int, str]:
        matched_id = override_id or str(matched_item.get("id", "")).strip()
        item_cat = str(matched_item.get("mode_category", "")).strip()
        if item_cat in MODE_CATEGORY_ENUM_TO_INT and item_cat != "MODE_CATEGORY_UNSPECIFIED":
            return item_cat, MODE_CATEGORY_ENUM_TO_INT[item_cat], matched_id
        return "", 0, matched_id

    alnum_key = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")
    exact_matches = [
        item
        for item in avail
        if isinstance(item, dict)
        and (
            re.sub(r"[\s_]+", "-", str(item.get("title", "")).strip().lower()) == lower_key
            or re.sub(r"[\s_]+", "-", str(item.get("description", "")).strip().lower()) == lower_key
            or (alnum_key and re.sub(r"[^a-z0-9]+", "-", str(item.get("title", "")).strip().lower()).strip("-") == alnum_key)
            or (alnum_key and re.sub(r"[^a-z0-9]+", "-", str(item.get("description", "")).strip().lower()).strip("-") == alnum_key)
        )
    ]
    if len(exact_matches) == 1:
        return _match_record_to_tuple(exact_matches[0])

    token_matches = []
    for item in avail:
        if not isinstance(item, dict):
            continue
        combined = f"{item.get('title', '')} {item.get('description', '')}".lower()
        words = set(re.split(r"[\s_-]+", combined))
        if lower_key in words or raw.lower() in words:
            token_matches.append(item)
    if len(token_matches) == 1:
        return _match_record_to_tuple(token_matches[0])

    # 当尚未同步 available_models（冷启动或无登录探活）时，为常见代号提供标准类别回退
    fallback_cat = {
        "carbon": "ultra",
        "4-carbon": "ultra",
        "gemini-4-carbon": "ultra",
        "neon": "pro",
        "4-neon": "pro",
        "gemini-4-neon": "pro",
        "hydrogen": "fast",
        "4-hydrogen": "fast",
        "gemini-4-hydrogen": "fast",
    }.get(lower_key)
    if fallback_cat and fallback_cat in MODE_CATEGORY_SPECS:
        cat_enum, cat_num = MODE_CATEGORY_SPECS[fallback_cat]
        return _auto_downgrade_if_unavailable(cat_enum, cat_num, override_id)

    avail_hints = [
        model_display_name_from_record(m)
        for m in avail
        if isinstance(m, dict) and model_display_name_from_record(m)
    ]
    hint_suffix = i18n.tr(f"；当前账号实时模型: {', '.join(avail_hints)}") if avail_hints else ""
    supported = ", ".join(MODE_CATEGORY_SPECS.keys())
    raise ValueError(
        i18n.tr(
            f"未知的模型标识 '{raw}'。支持类别别名: {supported}{hint_suffix}"
            "；或传入 16 位十六进制 modeId（可用 `agx models` 查看详情）。"
        )
    )


def resolve_effort_spec(effort_input: str) -> tuple[str, int]:
    """将用户传入的思考强度/effort 别名或枚举解析为 (枚举名, Protobuf 整数)。"""
    raw = (effort_input or "").strip()
    if not raw:
        return "THINKING_LEVEL_UNSPECIFIED", 0

    lower_key = re.sub(r"[\s_]+", "-", raw.lower())
    upper_key = re.sub(r"[\s-]+", "_", raw.upper())

    if lower_key in EFFORT_SPECS:
        return EFFORT_SPECS[lower_key]
    if upper_key in EFFORT_ENUM_TO_INT:
        return upper_key, EFFORT_ENUM_TO_INT[upper_key]

    raise ValueError(
        i18n.tr(
            f"未知的 effort 档位 '{raw}'。支持: auto / low(standard) / medium / "
            "high(extended) / max(xhigh, deep-think) 或 THINKING_LEVEL_*。"
        )
    )


def perform_sync(
    cookie_file: Path | None = None,
    allow_unauth: bool = False,
    show_secrets: bool = False,
    authuser_override: str | None = None,
    palette: AnsiPalette | None = None,
    quiet: bool = False,
    *,
    state_file: Path | None = None,
    write_env: bool = True,
) -> dict[str, Any]:
    """抓取 /agent 页面、GraphQL XSRF 与可用模型列表，并写入本地配置缓存。"""
    pal = palette or AnsiPalette("auto")
    cookie_str = load_cookie(cookie_file)
    if not cookie_str and not allow_unauth:
        raise RuntimeError(
            i18n.tr(
                "未检测到 Cookie。请运行 `agx login` 按提示复制浏览器请求，"
                "或添加 --allow-unauth 进行无登录态探活。"
            )
        )

    target_sf = Path(state_file).expanduser() if state_file is not None else STATE_FILE
    is_root_state = target_sf.resolve() == STATE_FILE.resolve()

    cookies = cookie_to_dict(cookie_str)
    health = check_cookie_health(cookies)
    prev = load_state() if is_root_state else _read_state_file_raw(target_sf)
    ucfg = _load_user_cfg()
    auth_cfg = ucfg.get("auth") if isinstance(ucfg.get("auth"), dict) else {}
    proto_cfg = ucfg.get("protocol") if isinstance(ucfg.get("protocol"), dict) else {}

    cfg_authuser = str(auth_cfg.get("authuser") or "auto").strip()
    if authuser_override is not None and str(authuser_override).strip() and str(authuser_override).strip().lower() != "auto":
        target_authuser = str(authuser_override).strip()
    elif cfg_authuser and cfg_authuser.lower() != "auto":
        target_authuser = cfg_authuser
    else:
        target_authuser = str(prev.get("authuser", "0") or "0")

    cfg_page_path = str(auth_cfg.get("page_path") or "auto").strip().lower()
    if cfg_page_path in ("/app", "app"):
        candidate_paths = ["/app"]
    elif cfg_page_path in ("/agent", "agent"):
        candidate_paths = ["/agent"]
    else:
        candidate_paths = ["/agent", "/app"]

    page_headers: list[str] = []
    if cookie_str:
        page_headers.append(f"Cookie: {cookie_str}")

    wiz: dict[str, Any] | None = None
    html = ""
    chosen_page_path = candidate_paths[0]
    agent_supported = chosen_page_path == "/agent"

    for idx_p, cand_path in enumerate(candidate_paths):
        page_url = build_agent_page_url(target_authuser, cand_path)
        if not quiet:
            print(pal.meta(f"[1/3] 正在抓取页面配置 ({page_url})..."), flush=True)
        page_status, eff_u, raw_html = run_curl_request(
            url=page_url,
            method="GET",
            headers=page_headers,
            follow_redirects=True,
            timeout=30,
            with_meta=True,
        )
        if eff_u:
            eff_host = urllib.parse.urlparse(eff_u).netloc.lower()
            expected_host = urllib.parse.urlparse(_get_origin()).netloc.lower()
            if eff_host and eff_host not in (expected_host, "gemini.google.com"):
                raise RuntimeError(
                    i18n.tr(
                        f"请求 {page_url} 被重定向至 {eff_host}（通常是 Cookie 已失效、需要重新登录或触发 Google 校验页），"
                        "请在浏览器重新确认已登录 https://gemini.google.com 后再运行 `agx login`。"
                    )
                )
        if page_status and page_status not in ("200", "302"):
            if idx_p + 1 < len(candidate_paths) and page_status in ("403", "404"):
                continue
            raise RuntimeError(i18n.tr(f"请求 {page_url} 返回异常 HTTP {page_status}"))
        try:
            wiz = parse_wiz_global_data(raw_html)
            html = raw_html
            chosen_page_path = cand_path
            eff_path = urllib.parse.urlparse(eff_u).path.lower() if eff_u else cand_path
            if cand_path == "/app" or (cand_path == "/agent" and eff_path.endswith("/app")):
                agent_supported = False
            else:
                agent_supported = True
            break
        except ValueError:
            if idx_p + 1 < len(candidate_paths):
                continue
            raise

    assert wiz is not None
    cfg_rpc_prefix = str(proto_cfg.get("rpc_prefix") or "").strip()
    rpc_prefix = normalize_rpc_prefix(cfg_rpc_prefix or str(wiz.get("eptZe") or wiz.get("Im6cmf") or DEFAULT_RPC_PREFIX))

    if not quiet:
        print(pal.meta(f"[2/3] 正在获取 GraphQL XSRF 令牌 ({rpc_prefix}/graphql/xsrfToken)..."), flush=True)
    _, graphql_xsrf = fetch_graphql_xsrf(cookie_str=cookie_str, rpc_prefix=rpc_prefix, timeout=20)

    snlm0e = str(wiz.get("SNlM0e", "") or "")
    email = str(wiz.get("oPEP7c", "") or "")
    gaia_id = str(wiz.get("S06Grb", "") or "")
    authuser_raw = str(wiz.get("QrtxK", "") or "").strip()
    authuser = authuser_raw if authuser_raw else target_authuser
    logged_in = bool(snlm0e or graphql_xsrf or email or gaia_id)
    bl = str(wiz.get("cfb2h") or _get_effective_default_bl())
    f_sid = str(wiz.get("FdrFJe") or "")

    html_lang_m = re.search(r'<html[^>]*\blang=["\']([A-Za-z0-9_-]{2,16})["\']', html, re.I)
    account_locale = str(wiz.get("TuX5cc") or (html_lang_m.group(1) if html_lang_m else "") or "").strip()
    sig_m = re.search(
        r'graphqlSubscriptionChatTransportSubscription["\']\s*[,:]\s*["\']([A-Za-z0-9+/=_-]{24,80})["\']',
        html,
    )
    detected_gql_sig = sig_m.group(1) if sig_m else ""

    flags_dict = extract_flags(wiz)
    if str(flags_dict.get("45829880") or "").strip().lower() in ("false", "0"):
        agent_supported = False
    eff_page_path = "/app" if not agent_supported else chosen_page_path

    if not quiet:
        print(pal.meta("[3/3] 正在拉取当前账号实时可用模型 (otAQ7b)..."), flush=True)
    available_models = fetch_available_models(
        cookie_str=cookie_str,
        bl=bl,
        f_sid=f_sid,
        snlm0e=snlm0e,
        rpc_prefix=rpc_prefix,
        source_path=eff_page_path,
    )

    state: dict[str, Any] = {
        "synced_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "logged_in": logged_in,
        "email": email,
        "gaia_id": gaia_id,
        "bl": bl,
        "api_key": str(wiz.get("d2zJAe") or DEFAULT_API_KEY),
        "f_sid": f_sid,
        "snlm0e": snlm0e,
        "server_token": str(wiz.get("PI9WOb") or ""),
        "authuser": authuser,
        "page_path": eff_page_path,
        "agent_supported": agent_supported,
        "account_locale": account_locale,
        "rpc_prefix": rpc_prefix,
        "pa_host": str(wiz.get("GK6dn") or _get_effective_pa_host()).rstrip("/"),
        "upload_url": str(wiz.get("h1eoVe") or DEFAULT_UPLOAD_URL).strip(),
        "upload_feed": str(wiz.get("qKIAYe") or DEFAULT_UPLOAD_FEED).strip(),
        "upload_pctx": str(wiz.get("Ylro7b") or DEFAULT_UPLOAD_PCTX).strip(),
        "graphql_xsrf": graphql_xsrf,
        "flags": flags_dict,
        "cookie_health": health,
        "available_models": available_models,
    }
    if detected_gql_sig:
        state["gql_sub_signature"] = detected_gql_sig
    if is_root_state:
        with _state_flock():
            latest_prev = load_state() or prev
            for keep_key in ("last_conversation", "defaults", "cookie_source"):
                if keep_key in latest_prev:
                    state[keep_key] = latest_prev[keep_key]
            save_state(state)
            if write_env:
                save_env_file(state)
    else:
        latest_prev = _read_state_file_raw(target_sf) or prev
        for keep_key in ("last_conversation", "defaults", "cookie_source"):
            if keep_key in latest_prev:
                state[keep_key] = latest_prev[keep_key]
        write_secret_file(target_sf, json.dumps(_strip_transient_state_keys(state), ensure_ascii=False, indent=2) + "\n")
        if write_env:
            save_env_file(state)
    if not quiet:
        print_sync_report(state, show_secrets=show_secrets, palette=pal)
    return state


def print_sync_report(
    state: dict[str, Any],
    show_secrets: bool = False,
    palette: AnsiPalette | None = None,
) -> None:
    """打印简体中文登录后配置状态与通道就绪报告。"""
    pal = palette or AnsiPalette("auto")
    health = state.get("cookie_health", {})
    flags = state.get("flags", {})
    defaults = get_effective_defaults(state)
    models = state.get("available_models", [])
    logged_in = bool(state.get("logged_in"))

    try:
        m_cat, _, m_id = resolve_model_spec(defaults["model"], defaults["mode_id"], state)
        default_model_label = format_model_display(m_cat, m_id, state)
    except ValueError:
        default_model_label = defaults["model"]

    print(pal.header("agx 登录配置同步报告"))
    print(i18n.tr(f"同步时间: {pal.meta(str(state.get('synced_at', '')))}"))
    status_badge = pal.ok("已登录") if logged_in else pal.warn("未登录 (仅探活模式)")
    print(i18n.tr(f"登录状态: {status_badge}"))
    if state.get("email") or state.get("gaia_id"):
        print(
            i18n.tr(
                f"账号标识: email={mask_secret(state.get('email', ''), show_secrets)} | "
                f"gaia_id={mask_secret(state.get('gaia_id', ''), show_secrets)} | "
                f"authuser={state.get('authuser', '0')}"
            )
        )

    print("")
    print(pal.header("Cookie 检查"))
    print(i18n.tr(f"已解析键值数量: {health.get('total_keys', 0)}"))
    print(
        i18n.tr(
            f"核心会话 Cookie: {pal.ok('完整') if health.get('core_ok') else pal.warn('缺失: ' + ', '.join(health.get('missing_core', [])))}"
        )
    )
    print(
        i18n.tr(
            f"WebChannel 签名 Cookie: "
            f"{pal.ok('可用 (SAPISIDHASH 来源: ' + health.get('sapisidhash_source', '') + ')') if health.get('signing_ok') else pal.warn('缺失: ' + ', '.join(health.get('missing_signing', [])))}"
        )
    )

    print("")
    print(pal.header("当前默认对话配置 (可用 `agx use` 修改)"))
    mode_id_disp = defaults["mode_id"] or i18n.tr("(自动)")
    print(
        i18n.tr(
            f"模型={pal.model(default_model_label)} | input={defaults['model']} | "
            f"mode_id={mode_id_disp} | "
            f"effort={defaults['effort']} | mode={defaults['mode']} | feature={defaults['feature_mode']}"
        )
    )

    print("")
    print(pal.header("核心动态参数"))
    print(f"bl (cfb2h): {state.get('bl', '')}")
    print(f"f.sid (FdrFJe): {state.get('f_sid', '')}")
    print(f"rpc_prefix: {state.get('rpc_prefix', DEFAULT_RPC_PREFIX)}")
    print(f"pa_host (GK6dn): {state.get('pa_host', '')}")
    print(f"api_key (d2zJAe): {mask_secret(state.get('api_key', ''), show_secrets)}")
    print(f"X-Framework-XSRF-Token: {mask_secret(state.get('graphql_xsrf', ''), show_secrets)}")
    print(f"at (SNlM0e): {mask_secret(state.get('snlm0e', ''), show_secrets)}")
    print(f"X-Server-Token (PI9WOb): {mask_secret(state.get('server_token', ''), show_secrets)}")

    plan_a_ready = bool(state.get("graphql_xsrf")) and bool(health.get("total_keys"))
    plan_b_ready = bool(health.get("signing_ok")) and bool(state.get("api_key")) and logged_in
    ctrl_ready = bool(state.get("snlm0e")) and bool(state.get("f_sid"))
    print("")
    print(pal.header("通道就绪状态"))
    print(i18n.tr(f"方案 A (BG3 HTTP executeSubscription): {pal.ok('就绪') if plan_a_ready else pal.warn('需有效登录 Cookie 与 XSRF')}"))
    print(i18n.tr(f"方案 B (BG3 WebChannel /v1/executeGraphqlStream): {pal.ok('就绪') if plan_b_ready else pal.warn('需有效登录 Cookie 与 SAPISIDHASH')}"))
    print(i18n.tr(f"控制面 (batchexecute MaZiqc): {pal.ok('就绪') if ctrl_ready else pal.warn('需有效登录 Cookie 与 SNlM0e')}"))

    if isinstance(models, list) and models:
        print("")
        print(pal.header(f"当前账号实时可用模型 (otAQ7b, 共 {len(models)} 个)"))
        for item in models:
            disp = model_display_name_from_record(item)
            aliases = model_short_aliases(item)
            alias_str = f"  [-m {' / '.join(aliases)}]" if aliases else ""
            cat_tag = f" | {item['mode_category']}" if item.get("mode_category") else ""
            print(f"  - {pal.model(disp)} ({item.get('id', '')}{cat_tag}){pal.meta(alias_str)}")

    print("")
    print(pal.header("当前账号实时灰度位 (TSDtV.flags)"))
    for fid, label in FLAG_LABELS.items():
        flag_val = flags.get(fid, "(未下发)")
        val_disp = i18n.tr(flag_val) if isinstance(flag_val, str) else flag_val
        print(f"  {fid} ({i18n.tr(label)}): {val_disp}")

    print("")
    print(pal.meta(f"已写入缓存: {STATE_FILE} (0600)"))
    print(pal.meta(f"已写入环境: {ENV_FILE} (0600)"))
    if logged_in:
        print(pal.ok('现在可以直接对话，例如: agx chat "你好，介绍一下你能做什么"'))


def build_identifiers(args: argparse.Namespace, state: dict[str, Any]) -> dict[str, str]:
    """按 bg3_thread.js An() 规则构建续聊标识。"""
    last = state.get("last_conversation", {}) if args.cont else {}
    conv_id = args.conversation_id or last.get("conversationId", "")
    req_id = args.parent_request_id or last.get("parentRequestId", "")
    resp_id = args.parent_response_id or last.get("parentResponseId", "")

    if not conv_id:
        if args.cont:
            print(i18n.tr("[提示] 本地尚无上次会话记录，本次将开启新会话。"), flush=True)
        return {}
    if req_id and resp_id:
        return {
            "conversationId": conv_id,
            "parentRequestId": req_id,
            "parentResponseId": resp_id,
        }
    return {"conversationId": conv_id}


def build_graphql_payloads(
    prompt: str,
    turn_id: str,
    args: argparse.Namespace,
    state: dict[str, Any],
    attachments: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """构造方案 A 与方案 B 共享的 request、variables 与解析后的模型/effort 元数据。"""
    defaults = get_effective_defaults(state)
    model_arg = args.model if args.model is not None else defaults["model"]
    mode_id_arg = args.mode_id if args.mode_id is not None else defaults["mode_id"]
    effort_arg = args.effort if args.effort is not None else defaults["effort"]
    feature_key = args.feature_mode if args.feature_mode is not None else defaults["feature_mode"]
    routing_variant_id = (
        args.routing_variant_id
        if args.routing_variant_id is not None
        else defaults["routing_variant_id"]
    )

    # 若单次对话显式指定了 -m/--model（无论是类别别名、标题还是新的 16 位 modeId）且未同时传 --mode-id，
    # 必须忽略默认配置里保存的旧 mode_id，避免旧 mode_id 覆盖用户本次显式选择的模型。
    if args.model is not None and args.mode_id is None:
        mode_id_arg = ""

    mode_cat_enum, mode_cat_num, mode_id = resolve_model_spec(model_arg, mode_id_arg, state)
    eff_effort_arg = (
        pick_best_account_model(state)[1]
        if str(effort_arg or "").strip().lower() in ("auto-best", "best")
        else effort_arg
    )
    thinking_enum, thinking_num = resolve_effort_spec(eff_effort_arg)
    norm_feature_key = resolve_effective_feature_mode(
        feature_key,
        state,
        mode_cat_enum=mode_cat_enum,
        model=str(model_arg or ""),
        mode_id=str(mode_id or ""),
        dm=bool(getattr(args, "dm", False)),
    )
    if norm_feature_key not in FEATURE_MODE_MAP:
        norm_feature_key = "remy" if bool(state.get("agent_supported", True)) else "chat"
    feature_enum = FEATURE_MODE_MAP[norm_feature_key]
    is_agent_chat = feature_enum in (
        "FEATURE_MODE_REMY",
        "FEATURE_MODE_JANUS_REMY",
        "FEATURE_MODE_VESPER",
    )

    identifiers = build_identifiers(args, state)
    query_obj: dict[str, Any] = {"text": prompt, "isZeroStatePrompt": False}
    if attachments:
        query_obj["attachments"] = list(attachments)
    req_obj: dict[str, Any] = {
        "query": query_obj,
        "enableTokenStreaming": True,
        "disableQuiz": False,
        "clientCapabilities": ["AST", "MULTI_MODE_PICKER"],
        "isAgentChat": is_agent_chat,
        "clientTurnId": turn_id,
        "identifiers": identifiers,
    }
    if feature_enum:
        req_obj["userSelectedFeatureMode"] = feature_enum
    if mode_id:
        req_obj["requestedModeId"] = mode_id
    if mode_cat_enum and mode_cat_enum != "MODE_CATEGORY_UNSPECIFIED":
        req_obj["requestedModeCategory"] = mode_cat_enum
    if thinking_enum and thinking_enum != "THINKING_LEVEL_UNSPECIFIED":
        req_obj["requestedThinkingLevel"] = thinking_enum
    if args.dm:
        req_obj["isAgentDirectMessage"] = True

    variables = {
        "input": {"request": req_obj, "clientTurnId": turn_id},
        "turnConnections": [],
        "sidebarConnections": [],
        "isAgentDirectMessage": bool(args.dm),
    }
    meta = {
        "mode_cat_enum": mode_cat_enum,
        "mode_cat_num": mode_cat_num,
        "mode_id": mode_id,
        "model_display": format_model_display(mode_cat_enum, mode_id, state),
        "effort_input": eff_effort_arg,
        "thinking_enum": thinking_enum,
        "thinking_num": thinking_num,
        "routing_variant_id": routing_variant_id,
        "feature_input": normalize_feature_mode_setting(feature_key),
        "feature_key": norm_feature_key,
        "feature_enum": feature_enum or "STANDARD_WEB_CHAT",
    }
    return req_obj, variables, meta


def print_effective_chat_meta(
    transport_mode: str,
    meta: dict[str, Any],
    palette: AnsiPalette | None = None,
) -> None:
    """输出当前请求实际注入的真实模型名称、思考强度与通道参数。"""
    pal = palette or AnsiPalette("auto")
    model_name = str(meta.get("model_display") or meta.get("mode_cat_enum") or i18n.tr("(未指定)"))
    id_part = f" [{meta['mode_id']}]" if meta.get("mode_id") else ""
    effort_short = str(meta.get("effort_input") or "auto")
    effort_enum = str(meta.get("thinking_enum") or "THINKING_LEVEL_UNSPECIFIED")
    effort_desc = f"{effort_short} ({effort_enum.removeprefix('THINKING_LEVEL_')})"
    print(
        i18n.tr(
            f"{pal.meta('生效配置:')} 模型={pal.model(model_name)}{pal.meta(id_part)} "
            f"{pal.meta('|')} effort={effort_desc} "
            f"{pal.meta('|')} 通道={transport_mode} "
            f"{pal.meta('|')} Agent={meta['feature_enum']}"
        ),
        flush=True,
    )


class GraphQLArrayStreamParser:
    """对齐 bg3_mountIsland.js Bs 的增量流式 GraphQL JSON 数组解析器。"""

    def __init__(self) -> None:
        self.started = False
        self.done = False
        self.prefix = ""
        self.item_chars: list[str] = []
        self.depth = 0
        self.in_string = False
        self.escaped = False

    def push(self, chunk: str) -> list[dict[str, Any]]:
        if not chunk or self.done:
            return []
        data = chunk
        if not self.started:
            self.prefix += data
            stripped = strip_xssi_prefix(self.prefix)
            idx_arr = stripped.find("[")
            idx_obj = stripped.find("{")
            if idx_arr == -1 and idx_obj == -1:
                return []
            if idx_arr != -1 and (idx_obj == -1 or idx_arr < idx_obj):
                data = stripped[idx_arr + 1 :]
            else:
                data = stripped[idx_obj:]
            self.prefix = ""
            self.started = True

        emitted: list[dict[str, Any]] = []
        for ch in data:
            if self.done:
                break
            if self.depth > 0:
                self.item_chars.append(ch)
                if self.in_string:
                    if self.escaped:
                        self.escaped = False
                    elif ch == "\\":
                        self.escaped = True
                    elif ch == '"':
                        self.in_string = False
                    continue
                if ch == '"':
                    self.in_string = True
                    continue
                if ch in "{[":
                    self.depth += 1
                    continue
                if ch in "}]":
                    self.depth -= 1
                    if self.depth == 0:
                        raw_item = "".join(self.item_chars)
                        self.item_chars.clear()
                        try:
                            parsed = json.loads(raw_item)
                        except json.JSONDecodeError:
                            continue
                        if isinstance(parsed, dict):
                            emitted.append(parsed)
                continue

            if ch in " \t\r\n,":
                continue
            if ch == "]":
                self.done = True
                break
            if ch == "{":
                self.item_chars = [ch]
                self.depth = 1
                self.in_string = False
                self.escaped = False
        return emitted


def decode_json_stream_items(raw_text: str) -> list[dict[str, Any]]:
    """兼容解析单数组 [{...}]、多块 JSON 对象流及逐项逗号分隔流。"""
    parser = GraphQLArrayStreamParser()
    items = parser.push(raw_text)
    if items:
        return items

    text = strip_xssi_prefix(raw_text).strip()
    if not text:
        return []
    decoder = json.JSONDecoder()
    out: list[dict[str, Any]] = []
    idx = 0
    length = len(text)
    while idx < length:
        while idx < length and text[idx] in " \t\r\n,[":
            idx += 1
        if idx >= length or text[idx] == "]":
            break
        try:
            obj, end_idx = decoder.raw_decode(text, idx)
        except json.JSONDecodeError:
            break
        idx = end_idx
        if isinstance(obj, list):
            out.extend(x for x in obj if isinstance(x, dict))
        elif isinstance(obj, dict):
            out.append(obj)
    return out


def _extract_ast_text(node: Any, parts: list[str], top_level: bool = False) -> None:
    """从 selectedParsedResponse.constrainedChildren 递归拼接正文文本，兼容 DisplayText 与 contents。"""
    skip_keys = {
        "__typename",
        "id",
        "sourceItemId",
        "conversationId",
        "requestId",
        "responseId",
        "clientTurnId",
        "draftId",
        "resumeToken",
        "language",
        "mimeType",
        "url",
        "uri",
        "href",
    }
    if isinstance(node, dict):
        for direct_key in ("markdownResponse", "markdown", "displayText", "code"):
            val = node.get(direct_key)
            if isinstance(val, str) and val:
                parts.append(val)
                return
        text_val = node.get("text")
        if isinstance(text_val, str) and text_val:
            parts.append(text_val)
            return
        if isinstance(text_val, (dict, list)):
            _extract_ast_text(text_val, parts, top_level=False)
            return
        for key, val in node.items():
            if key in skip_keys:
                continue
            if isinstance(val, (dict, list)):
                _extract_ast_text(val, parts, top_level=False)
    elif isinstance(node, list):
        for item in node:
            before = len(parts)
            _extract_ast_text(item, parts, top_level=False)
            if top_level and len(parts) > before and parts[-1] and not parts[-1].endswith("\n"):
                parts.append("\n")


def _extract_thought_texts(
    node: Any,
    out: list[str],
    headers: list[str] | None = None,
) -> None:
    """从 thoughts / thinkingState / thoughtSteps / remyModelThoughtSummary 提取思考标题与思考正文。"""
    if isinstance(node, str):
        s = node.strip()
        if s and s not in out:
            out.append(s)
        return
    if isinstance(node, dict):
        for hkey in ("thoughtHeader", "thoughtToolHeader", "toolThoughtHeader", "header", "title"):
            hval = node.get(hkey)
            if isinstance(hval, str):
                hs = hval.strip()
                if hs:
                    if headers is not None and hs not in headers:
                        headers.append(hs)
                    if hs not in out:
                        out.append(hs)
        for bkey in (
            "thoughtBody",
            "thoughtSnippet",
            "markdownResponse",
            "markdown",
            "summary",
            "modelThoughtSummary",
            "displayText",
            "text",
        ):
            bval = node.get(bkey)
            if isinstance(bval, str):
                bs = bval.strip()
                if bs and bs not in out:
                    out.append(bs)
            elif isinstance(bval, (dict, list)):
                _extract_thought_texts(bval, out, headers)
        for key, val in node.items():
            if key in (
                "__typename",
                "id",
                "statusUpdateResponses",
                "toolIconUrl",
                "thoughtHeader",
                "thoughtToolHeader",
                "toolThoughtHeader",
                "header",
                "title",
                "thoughtBody",
                "thoughtSnippet",
                "markdownResponse",
                "markdown",
                "summary",
                "modelThoughtSummary",
                "displayText",
                "text",
            ):
                continue
            if isinstance(val, (dict, list)):
                _extract_thought_texts(val, out, headers)
    elif isinstance(node, list):
        for item in node:
            _extract_thought_texts(item, out, headers)


def _extract_status_texts(node: Any, out: list[str]) -> None:
    """从 statusUpdateResponses 中提取可读的 Agent 执行状态提示。"""
    if isinstance(node, dict):
        for key in ("displayMessage", "statusMessage", "toolName", "message", "text", "title", "label", "summary"):
            val = node.get(key)
            if isinstance(val, str):
                s = val.strip()
                if s and s not in out:
                    out.append(s)
        for key, val in node.items():
            if key in ("__typename", "id", "emoji", "remyModelThoughtSummary", "modelThoughtSummary"):
                continue
            if isinstance(val, (dict, list)):
                _extract_status_texts(val, out)
    elif isinstance(node, list):
        for item in node:
            _extract_status_texts(item, out)


def _pick_selected_model_response(resp: dict[str, Any]) -> dict[str, Any] | None:
    """对齐 bg3_thread.js Dn()：按 selectedResponseId 选择目标 modelResponse，缺省取首项。"""
    mr_list = resp.get("modelResponses")
    if not isinstance(mr_list, list) or not mr_list:
        return None
    selected_id = resp.get("selectedResponseId")
    if isinstance(selected_id, str) and selected_id:
        for item in mr_list:
            if isinstance(item, dict) and item.get("responseId") == selected_id:
                return item
    for item in mr_list:
        if isinstance(item, dict):
            return item
    return None


_LEADING_CANNED_BOILERPLATE_RE = re.compile(
    r"^\s*(?:"
    r"I['\u2019]m having a hard time fulfilling your request\.\s*Can I help you with something else instead\?"
    r"|I seem to be encountering an error\.\s*Can I try something else for you\?"
    r"|I encountered an error doing what you asked\.\s*Could you try again\?"
    r"(?:\s*I['\u2019]ll need your permission to turn on the Workspace app\.)?"
    r"|I['\u2019]ll need your permission to turn on the Workspace app\."
    r")\s*",
    re.IGNORECASE,
)


def _strip_leading_canned_boilerplate(text: str) -> tuple[str, bool]:
    if not text:
        return text, False
    cur = text
    had = False
    while True:
        m = _LEADING_CANNED_BOILERPLATE_RE.match(cur)
        if not m:
            break
        had = True
        cur = cur[m.end() :]
    return cur, had


def _node_has_builtin_code_execution(node: Any) -> bool:
    """递归检测响应结构中是否存在 Gemini Web 内置 Python 沙盒 `codeExecution.executedCode`（Issue #10）。"""
    if isinstance(node, dict):
        ce = node.get("codeExecution")
        if isinstance(ce, dict) and str(ce.get("executedCode") or "").strip():
            return True
        for k, v in node.items():
            if k in ("__typename", "markdownResponse", "textResponse", "selectedParsedResponse"):
                continue
            if isinstance(v, (dict, list)) and _node_has_builtin_code_execution(v):
                return True
    elif isinstance(node, list):
        for it in node:
            if isinstance(it, (dict, list)) and _node_has_builtin_code_execution(it):
                return True
    return False


def extract_frame_snapshot(item: dict[str, Any]) -> dict[str, Any]:
    """从单条 GraphQL 响应帧中提取阶段、错误、续聊坐标、模型归属、正文、思考与状态。"""
    snap: dict[str, Any] = {
        "phase": "",
        "errors": [],
        "conversationId": "",
        "requestId": "",
        "responseId": "",
        "modelAttributionName": "",
        "resolvedModeCategory": "",
        "thinkingLevel": "",
        "text": "",
        "thoughts": [],
        "thought_headers": [],
        "status_updates": [],
        "saw_code_execution": False,
        "saw_canned_error": False,
        "generated_images": [],
    }
    top_errors = item.get("errors")
    if isinstance(top_errors, list):
        for err in top_errors:
            if isinstance(err, dict):
                snap["errors"].append(err)
            elif isinstance(err, str) and err.strip():
                snap["errors"].append({"message": err.strip()})

    top_error = item.get("error")
    if isinstance(top_error, dict):
        snap["errors"].append(top_error)
    elif isinstance(top_error, str) and top_error.strip():
        snap["errors"].append({"message": top_error.strip()})

    data = item.get("data")
    if not isinstance(data, dict):
        return snap
    gen = data.get("generate")
    if not isinstance(gen, dict):
        return snap

    phase = gen.get("phase")
    if isinstance(phase, str) and phase:
        snap["phase"] = phase

    gen_err = gen.get("error")
    if isinstance(gen_err, dict):
        snap["errors"].append(gen_err)

    if isinstance(gen.get("conversationId"), str) and gen["conversationId"]:
        snap["conversationId"] = gen["conversationId"]
    if isinstance(gen.get("requestId"), str) and gen["requestId"]:
        snap["requestId"] = gen["requestId"]

    conv = gen.get("conversation")
    if isinstance(conv, dict):
        cid = conv.get("conversationId") or conv.get("id")
        if isinstance(cid, str) and cid and not snap["conversationId"]:
            snap["conversationId"] = cid

    turn = gen.get("turn")
    if not isinstance(turn, dict):
        return snap

    cti = turn.get("currentTurnIdentifiers")
    if isinstance(cti, dict):
        if isinstance(cti.get("conversationId"), str) and cti["conversationId"]:
            snap["conversationId"] = cti["conversationId"]
        if isinstance(cti.get("requestId"), str) and cti["requestId"]:
            snap["requestId"] = cti["requestId"]
        if isinstance(cti.get("responseId"), str) and cti["responseId"]:
            snap["responseId"] = cti["responseId"]

    if isinstance(turn.get("conversationId"), str) and turn["conversationId"] and not snap["conversationId"]:
        snap["conversationId"] = turn["conversationId"]
    if isinstance(turn.get("requestId"), str) and turn["requestId"] and not snap["requestId"]:
        snap["requestId"] = turn["requestId"]
    if isinstance(turn.get("responseId"), str) and turn["responseId"] and not snap["responseId"]:
        snap["responseId"] = turn["responseId"]

    resp = turn.get("response") if isinstance(turn.get("response"), dict) else turn
    if not isinstance(resp, dict):
        return snap

    if isinstance(resp.get("selectedResponseId"), str) and resp["selectedResponseId"]:
        snap["responseId"] = resp["selectedResponseId"]
    elif isinstance(resp.get("responseId"), str) and resp["responseId"] and not snap["responseId"]:
        snap["responseId"] = resp["responseId"]

    for key in ("modelAttributionName",):
        if isinstance(resp.get(key), str) and resp[key].strip():
            snap["modelAttributionName"] = resp[key].strip()
    if isinstance(resp.get("resolvedModeCategory"), str) and resp["resolvedModeCategory"].strip():
        snap["resolvedModeCategory"] = resp["resolvedModeCategory"].strip()
    if isinstance(resp.get("thinkingLevel"), str) and resp["thinkingLevel"].strip():
        snap["thinkingLevel"] = resp["thinkingLevel"].strip()

    chosen = _pick_selected_model_response(resp)
    if chosen is not None:
        if isinstance(chosen.get("responseId"), str) and chosen["responseId"] and not snap["responseId"]:
            snap["responseId"] = chosen["responseId"]
        if isinstance(chosen.get("modelAttributionName"), str) and chosen["modelAttributionName"].strip():
            snap["modelAttributionName"] = chosen["modelAttributionName"].strip()
        if isinstance(chosen.get("resolvedModeCategory"), str) and chosen["resolvedModeCategory"].strip():
            snap["resolvedModeCategory"] = chosen["resolvedModeCategory"].strip()
        if isinstance(chosen.get("thinkingLevel"), str) and chosen["thinkingLevel"].strip():
            snap["thinkingLevel"] = chosen["thinkingLevel"].strip()

        md_resp = chosen.get("markdownResponse")
        if isinstance(md_resp, str) and md_resp.strip():
            snap["text"] = md_resp
        else:
            tr = chosen.get("textResponse")
            if isinstance(tr, dict) and isinstance(tr.get("text"), str) and tr["text"].strip():
                snap["text"] = tr["text"]
            elif isinstance(tr, str) and tr.strip():
                snap["text"] = tr

        for tkey in ("thinkingState", "thoughtSteps", "thoughtBlocks", "thoughts", "structuredThought", "structuredThoughtSteps"):
            if chosen.get(tkey):
                _extract_thought_texts(chosen[tkey], snap["thoughts"], snap["thought_headers"])

    for tkey in ("thinkingState", "thoughtSteps", "thoughtBlocks"):
        if resp.get(tkey):
            _extract_thought_texts(resp[tkey], snap["thoughts"], snap["thought_headers"])

    if not snap["text"]:
        spr = resp.get("selectedParsedResponse")
        if isinstance(spr, dict) and isinstance(spr.get("constrainedChildren"), list):
            ast_parts: list[str] = []
            _extract_ast_text(spr["constrainedChildren"], ast_parts, top_level=True)
            joined_ast = "".join(ast_parts).strip()
            if joined_ast:
                snap["text"] = joined_ast

    if snap["text"]:
        cleaned_txt, had_canned = _strip_leading_canned_boilerplate(snap["text"])
        if had_canned:
            snap["saw_canned_error"] = True
            is_final_resp = bool(resp.get("finalResponse") is True or snap["phase"] in TERMINAL_PHASES)
            # When genuine answer nodes follow the canned node, always keep only the real answer.
            # On interim thinking frames (`finalResponse=false`) carrying ONLY the canned sentence, suppress it
            # so streaming gateways don't leak premature canned boilerplate while thinking is still in flight.
            if cleaned_txt.strip():
                snap["text"] = cleaned_txt.lstrip()
            elif not is_final_resp:
                snap["text"] = ""

    if snap["text"] and chosen is not None and isinstance(chosen.get("clientMiniAppArtifactContents"), list):
        mini_map: dict[str, str] = {}
        for art in chosen["clientMiniAppArtifactContents"]:
            if isinstance(art, dict):
                pid = str(art.get("componentPlaceholderId") or art.get("placeholderId") or art.get("id") or "").strip()
                content = str(art.get("content") or art.get("html") or art.get("markdown") or art.get("code") or "").strip()
                if pid and content:
                    mini_map[pid] = content
        if mini_map and "<generatewidget" in snap["text"].lower():
            try:
                import interactive_support as _isup

                snap["text"] = _isup.inject_miniapp_artifacts_into_widgets(snap["text"], mini_map)
            except Exception:  # noqa: BLE001
                pass

    if (chosen is not None and _node_has_builtin_code_execution(chosen)) or _node_has_builtin_code_execution(resp):
        snap["saw_code_execution"] = True

    status_list = resp.get("statusUpdateResponses")
    if isinstance(status_list, list):
        for su in status_list:
            if not isinstance(su, dict):
                continue
            remy_state = su.get("remyProcessingState")
            if isinstance(remy_state, dict):
                if remy_state.get("remyModelThoughtSummary"):
                    _extract_thought_texts(remy_state["remyModelThoughtSummary"], snap["thoughts"], snap["thought_headers"])
                if isinstance(remy_state.get("modelThoughtSummary"), str):
                    _extract_thought_texts(remy_state["modelThoughtSummary"], snap["thoughts"], snap["thought_headers"])
            _extract_status_texts(su, snap["status_updates"])

    try:
        import image_gen as _ig

        gen_imgs = _ig.extract_generated_images_from_response(resp, chosen)
        if gen_imgs:
            snap["generated_images"] = gen_imgs
    except Exception:  # noqa: BLE001
        pass

    return snap


_TOKEN_SCAN_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]"
    r"|[A-Za-z]+"
    r"|[0-9]+"
    r"|\n[ \t]*"
    r"|[^\s\w]",
)


def estimate_gemini_tokens(text: str) -> int:
    """零依赖估算 Gemini SentencePiece 256k 词表下的 Token 数量（兼顾中英日韩、代码与数学符号）。"""
    if not text:
        return 0
    total = 0.0
    for m in _TOKEN_SCAN_RE.finditer(text):
        tok = m.group(0)
        c0 = ord(tok[0])
        if c0 >= 0x3040:
            total += 0.68
        elif (65 <= c0 <= 90) or (97 <= c0 <= 122):
            ln = len(tok)
            total += 1.0 if ln <= 4 else (1.0 + (ln - 4) / 4.2)
        elif 48 <= c0 <= 57:
            total += max(1, (len(tok) + 2) // 3)
        elif c0 == 10:
            total += 0.5
        else:
            total += 0.65
    return max(1, int(round(total)))


def format_token_count_short(count: int) -> str:
    """将 Token 数格式化为紧凑字符串（如 642 或 1.3K）。"""
    n = max(0, int(count or 0))
    if n >= 10000:
        return f"{n / 1000.0:.1f}K"
    if n >= 1000:
        return f"{n / 1000.0:.2f}K".rstrip("0").rstrip(".") + "K" if False else f"{n / 1000.0:.1f}K"
    return str(n)


class StreamSpeedTracker:
    """毫秒级流式 Token 生成与自回归解码测速器（剥离末尾沙盒收尾空转与 TCP 粘包假峰值）。"""

    MIN_PEAK_WINDOW_SEC = 0.45
    SLIDING_WINDOW_SEC = 2.0

    def __init__(self, start_ts: float | None = None) -> None:
        self.start_ts: float = start_ts if start_ts is not None else time.monotonic()
        self.routed_ts: float | None = None
        self.first_thought_ts: float | None = None
        self.first_text_ts: float | None = None
        self.last_text_growth_ts: float | None = None
        self.first_text_tokens: int = 0
        self.output_tokens: int = 0
        self.output_chars: int = 0
        self.visible_thought_tokens: int = 0
        self._last_text_len: int = 0
        self._last_thought_chars: int = 0
        self._samples: list[tuple[float, int]] = []
        self.live_tps: float = 0.0
        self.peak_tps: float = 0.0

    def observe_snapshot(self, snap: dict[str, Any], now: float | None = None) -> None:
        ts = now if now is not None else time.monotonic()
        if self.routed_ts is None:
            self.routed_ts = ts

        thoughts = snap.get("thoughts") or []
        if thoughts:
            if self.first_thought_ts is None:
                self.first_thought_ts = ts
            joined_th = "\n".join(str(x) for x in thoughts if x)
            if len(joined_th) > self._last_thought_chars:
                self._last_thought_chars = len(joined_th)
                self.visible_thought_tokens = estimate_gemini_tokens(joined_th)

        txt = str(snap.get("text") or "")
        if txt and len(txt) > self._last_text_len:
            self._last_text_len = len(txt)
            self.output_chars = len(txt)
            cur_toks = estimate_gemini_tokens(txt)
            if cur_toks < self.output_tokens:
                cur_toks = self.output_tokens
            self.output_tokens = cur_toks
            self.last_text_growth_ts = ts
            if self.first_text_ts is None:
                self.first_text_ts = ts
                self.first_text_tokens = cur_toks
                self._samples = [(ts, cur_toks)]
            else:
                # 合并 20ms 内的同一 TCP 分块粘包帧，消除除零飙高假峰值
                if self._samples and (ts - self._samples[-1][0]) < 0.02:
                    self._samples[-1] = (self._samples[-1][0], cur_toks)
                else:
                    self._samples.append((ts, cur_toks))
                cutoff = ts - self.SLIDING_WINDOW_SEC
                while len(self._samples) > 2 and self._samples[0][0] < cutoff:
                    self._samples.pop(0)

                base_ts, base_tok = self._samples[0]
                win_dt = ts - base_ts
                delta_tok = cur_toks - base_tok
                if win_dt >= self.MIN_PEAK_WINDOW_SEC and delta_tok > 0:
                    rate = delta_tok / win_dt
                    self.live_tps = rate
                    if rate > self.peak_tps:
                        self.peak_tps = rate
                elif (ts - self.first_text_ts) >= 0.12 and (cur_toks > self.first_text_tokens):
                    self.live_tps = (cur_toks - self.first_text_tokens) / (ts - self.first_text_ts)

    def finalize_with_text(self, final_text: str) -> None:
        if final_text and len(final_text) > self._last_text_len:
            now = time.monotonic()
            self._last_text_len = len(final_text)
            self.output_chars = len(final_text)
            self.output_tokens = max(self.output_tokens, estimate_gemini_tokens(final_text))
            if self.first_text_ts is None:
                self.first_text_ts = now
                self.first_text_tokens = self.output_tokens
            self.last_text_growth_ts = now

    def snapshot(self, *, finished: bool = False, end_ts: float | None = None) -> dict[str, Any]:
        now = end_ts if end_ts is not None else time.monotonic()
        total_s = max(0.001, now - self.start_ts)
        ttfr_s = round(max(0.0, self.routed_ts - self.start_ts), 2) if self.routed_ts is not None else None
        ttft_s = round(max(0.0, self.first_text_ts - self.start_ts), 2) if self.first_text_ts is not None else None
        think_anchor = self.routed_ts if self.routed_ts is not None else self.start_ts
        if self.first_text_ts is not None:
            thinking_s = max(0.0, self.first_text_ts - think_anchor)
        elif self.first_thought_ts is not None:
            thinking_s = max(0.0, now - think_anchor)
        else:
            thinking_s = 0.0

        decode_span = 0.0
        decode_tps = 0.0
        if self.first_text_ts is not None and self.last_text_growth_ts is not None:
            decode_span = max(0.0, self.last_text_growth_ts - self.first_text_ts)
            delta_tok = max(0, self.output_tokens - self.first_text_tokens)
            if decode_span >= 0.12 and delta_tok >= 2:
                decode_tps = round(delta_tok / decode_span, 1)

        live_tps = round(self.live_tps, 1) if self.live_tps > 0 else decode_tps
        if not finished and self.last_text_growth_ts is not None and (now - self.last_text_growth_ts) > 2.5:
            live_tps = decode_tps
        peak_tps = round(max(self.peak_tps, decode_tps), 1) if (self.peak_tps > 0 or decode_tps > 0) else 0.0
        e2e_tps = round(self.output_tokens / total_s, 1) if self.output_tokens > 0 else 0.0

        ref_tps = decode_tps if decode_tps >= 25.0 else 125.0
        est_hidden_thought_tok = (
            max(self.visible_thought_tokens, int(round(thinking_s * ref_tps)))
            if (self.first_thought_ts is not None and thinking_s >= 1.0)
            else self.visible_thought_tokens
        )

        return {
            "output_tokens_est": self.output_tokens,
            "output_chars": self.output_chars,
            "visible_thought_tokens_est": self.visible_thought_tokens,
            "hidden_thought_tokens_est": est_hidden_thought_tok,
            "live_tokens_per_sec": live_tps,
            "decode_tokens_per_sec": decode_tps,
            "peak_tokens_per_sec": peak_tps,
            "e2e_tokens_per_sec": e2e_tps,
            "ttfr_seconds": ttfr_s,
            "ttft_seconds": ttft_s,
            "thinking_seconds": round(thinking_s, 2),
            "decode_window_seconds": round(decode_span, 2),
            "total_seconds": round(total_s, 2),
        }


def format_telemetry_badges(tel: dict[str, Any] | None) -> list[str]:
    """将单轮遥测快照格式化为紧凑底栏徽标列表（无冗余解释小字）。"""
    if not isinstance(tel, dict):
        return []
    out_tok = int(tel.get("output_tokens_est") or 0)
    if out_tok <= 0:
        return []
    badges: list[str] = [i18n.tr(f"出 {format_token_count_short(out_tok)} tok")]
    dec_tps = float(tel.get("decode_tokens_per_sec") or 0.0)
    peak_tps = float(tel.get("peak_tokens_per_sec") or 0.0)
    e2e_tps = float(tel.get("e2e_tokens_per_sec") or 0.0)
    ttft_s = tel.get("ttft_seconds")
    if dec_tps > 0:
        if peak_tps > dec_tps * 1.08:
            badges.append(i18n.tr(f"解码 {dec_tps:.1f} t/s (峰值 {peak_tps:.0f})"))
        else:
            badges.append(i18n.tr(f"解码 {dec_tps:.1f} t/s"))
    if e2e_tps > 0:
        badges.append(i18n.tr(f"端到端 {e2e_tps:.1f} t/s"))
    if isinstance(ttft_s, (int, float)) and float(ttft_s) >= 1.0:
        badges.append(i18n.tr(f"首字 {float(ttft_s):.1f}s"))
    return badges


def format_error_code(err: dict[str, Any]) -> str:
    """规范提取并格式化 GraphQL / BardErrorInfo / Google API 单数 error 错误码（去除 1061.0 尾零）。"""
    code: Any = err.get("code")
    if code is None and isinstance(err.get("details"), list):
        for detail in err["details"]:
            if not isinstance(detail, dict):
                continue
            meta = detail.get("metadata")
            if isinstance(meta, dict) and meta.get("bard_error_code"):
                code = meta["bard_error_code"]
                break
            if detail.get("code") is not None:
                code = detail["code"]
                break
    ext = err.get("extensions")
    if code is None and isinstance(ext, dict):
        status = ext.get("status")
        if isinstance(status, dict):
            details = status.get("details")
            if isinstance(details, list):
                for detail in details:
                    if not isinstance(detail, dict):
                        continue
                    meta = detail.get("metadata")
                    if isinstance(meta, dict) and meta.get("bard_error_code"):
                        code = meta["bard_error_code"]
                        break
                    if detail.get("code") is not None:
                        code = detail["code"]
                        break
            if code is None:
                code = status.get("code") or status.get("status")
        if code is None:
            code = ext.get("code")
    if code is None and err.get("status"):
        code = err.get("status")

    if isinstance(code, float) and code.is_integer():
        return str(int(code))
    if code is None:
        return "UNKNOWN"
    return str(code)


def error_hint_for_code(code_str: str) -> str:
    """针对常见服务端错误码给出排障建议。"""
    if code_str in ("1061", "7", "16", "401", "403", "UNAUTHENTICATED", "PERMISSION_DENIED"):
        return i18n.tr("（提示：当前未登录、Cookie 已失效或该账号无权限，请重新运行 `agx login`）")
    if code_str in ("429", "8", "1030", "1037", "1087", "RESOURCE_EXHAUSTED"):
        return i18n.tr("（提示：触发额度/频控限制，可稍后重试或切换 `-m fast`）")
    return ""


def summarize_graphql_items(
    items: list[dict[str, Any]],
    state: dict[str, Any],
    persist_conversation: bool = True,
) -> dict[str, Any]:
    """汇总 GraphQL 订阅返回的阶段、错误、对话 ID、模型归属、状态更新、思考与正文。"""
    phases: list[str] = []
    errors: list[dict[str, Any]] = []
    conv_id = ""
    req_id = ""
    resp_id = ""
    model_attr_name = ""
    resolved_mode_cat = ""
    thinking_level_resp = ""
    latest_text = ""
    thoughts: list[str] = []
    thought_headers: list[str] = []
    status_updates: list[str] = []
    saw_code_execution = False
    saw_canned_error = False
    generated_images: list[dict[str, Any]] = []

    for item in items:
        snap = extract_frame_snapshot(item)
        if snap.get("saw_code_execution"):
            saw_code_execution = True
        if snap.get("saw_canned_error"):
            saw_canned_error = True
        if snap["phase"] and (not phases or phases[-1] != snap["phase"]):
            phases.append(snap["phase"])
        errors.extend(snap["errors"])
        if snap["conversationId"]:
            conv_id = snap["conversationId"]
        if snap["requestId"]:
            req_id = snap["requestId"]
        if snap["responseId"]:
            resp_id = snap["responseId"]
        if snap["modelAttributionName"]:
            model_attr_name = snap["modelAttributionName"]
        if snap["resolvedModeCategory"]:
            resolved_mode_cat = snap["resolvedModeCategory"]
        if snap.get("thinkingLevel"):
            thinking_level_resp = snap["thinkingLevel"]
        if snap["text"]:
            if len(snap["text"]) >= len(latest_text) or snap["phase"] in TERMINAL_PHASES:
                latest_text = snap["text"]
        for t in snap["thoughts"]:
            if t not in thoughts:
                thoughts.append(t)
        for h in snap["thought_headers"]:
            if h not in thought_headers:
                thought_headers.append(h)
        for s in snap["status_updates"]:
            if s not in status_updates:
                status_updates.append(s)
        if snap.get("generated_images"):
            try:
                import image_gen as _ig

                generated_images = _ig.merge_image_entries(generated_images, snap["generated_images"])
            except Exception:  # noqa: BLE001
                pass

    if latest_text:
        try:
            import image_gen as _ig

            md_imgs = _ig.extract_generated_images_from_markdown(latest_text)
            if md_imgs:
                generated_images = _ig.merge_image_entries(generated_images, md_imgs)
        except Exception:  # noqa: BLE001
            pass

    if conv_id and persist_conversation:
        raw_sf = str(state.get("_state_file") or "").strip()
        target_sf = Path(raw_sf).expanduser() if raw_sf else STATE_FILE
        is_root = target_sf.resolve() == STATE_FILE.resolve()
        disk_state = load_state() if is_root else _read_state_file_raw(target_sf)
        base_st = disk_state if disk_state else state
        prev_last = base_st.get("last_conversation", {}) if isinstance(base_st.get("last_conversation"), dict) else {}
        same_conv = prev_last.get("conversationId") == conv_id
        if not (same_conv and not req_id and not resp_id and not latest_text and errors):
            last_conv: dict[str, str] = {"conversationId": conv_id}
            if req_id:
                last_conv["parentRequestId"] = req_id
            elif same_conv and prev_last.get("parentRequestId"):
                last_conv["parentRequestId"] = str(prev_last["parentRequestId"])
            if resp_id:
                last_conv["parentResponseId"] = resp_id
            elif same_conv and prev_last.get("parentResponseId"):
                last_conv["parentResponseId"] = str(prev_last["parentResponseId"])
            state["last_conversation"] = last_conv
            _persist_state_for_target(state, update_last_conversation=last_conv)

    return {
        "phases": phases,
        "errors": errors,
        "conversationId": conv_id,
        "requestId": req_id,
        "responseId": resp_id,
        "modelAttributionName": model_attr_name,
        "resolvedModeCategory": resolved_mode_cat,
        "thinkingLevel": thinking_level_resp,
        "text": latest_text,
        "texts": [latest_text] if latest_text else [],
        "thoughts": thoughts,
        "thought_headers": thought_headers,
        "status_updates": status_updates,
        "saw_code_execution": saw_code_execution,
        "saw_canned_error": saw_canned_error,
        "generated_images": generated_images,
    }


def _should_save_generated_images() -> bool:
    try:
        cfg = _load_user_cfg()
        val = (cfg.get("ui") or {}).get("save_generated_images", True)
        return bool(val)
    except Exception:  # noqa: BLE001
        return True


def _hydrate_summary_generated_images(
    summary: dict[str, Any],
    cookie_str: str,
    state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Download/decode any captured generated images and attach clean metadata to summary."""
    if not isinstance(summary, dict):
        return summary
    gen_imgs = summary.get("generated_images")
    if not isinstance(gen_imgs, list) or not gen_imgs:
        return summary
    try:
        import image_gen as _ig

        au = str((state or {}).get("authuser") or "").strip()
        summary["generated_images"] = _ig.materialize_generated_images(
            gen_imgs,
            cookie_str=cookie_str,
            authuser=au,
            conversation_id=str(summary.get("conversationId") or ""),
            save_to_disk=_should_save_generated_images(),
        )
    except Exception:  # noqa: BLE001
        pass
    return summary


def _common_prefix_len(a: str, b: str) -> int:
    limit = min(len(a), len(b))
    idx = 0
    while idx < limit and a[idx] == b[idx]:
        idx += 1
    return idx


def _has_open_inline_markdown(text: str) -> bool:
    """判断当前尚未刷出的片段是否包含未闭合的行内 Markdown 符号，防止半截闪烁。"""
    if text.count("**") % 2 != 0:
        return True
    if text.count("__") % 2 != 0:
        return True
    if text.count("`") % 2 != 0:
        return True
    # 排除 ** 后的单 * 计数
    single_stars = text.replace("**", "")
    if single_stars.count("*") % 2 != 0:
        return True
    last_lbracket = text.rfind("[")
    last_rbracket = text.rfind("]")
    if last_lbracket > last_rbracket:
        return True
    if "](" in text[max(0, last_rbracket) :]:
        if text.rfind(")") < text.rfind("]("):
            return True
    return False


class LiveStreamPrinter:
    """低延迟流式渲染器：支持经典模式与 Claude Code 风格实时思考流、Spinner 与智能去 Markdown。"""

    SPINNER_FRAMES = ("✻", "✳", "✶", "✢", "·", "✢", "✶", "✳")

    def __init__(
        self,
        enabled: bool,
        palette: AnsiPalette | None = None,
        markdown_mode: str = "auto",
        prompt: str = "",
        show_thoughts: bool = False,
        ui_style: str = "classic",
        thinking_mode: str = "",
        model_label: str = "",
        effort_label: str = "",
        spinner_enabled: bool | None = None,
    ) -> None:
        self.enabled = enabled
        self.palette = palette or AnsiPalette("auto")
        self.markdown_mode = markdown_mode
        self.prompt = prompt
        self.ui_style = ui_style if ui_style in ("classic", "interactive") else "classic"
        if self.ui_style == "interactive":
            self.thinking_mode = thinking_mode or ("expanded" if show_thoughts else "compact")
            self.show_thoughts = self.thinking_mode == "expanded"
        else:
            self.thinking_mode = thinking_mode
            self.show_thoughts = bool(show_thoughts)
        self.model_label = model_label
        self.effort_label = effort_label
        self.spinner_enabled = (
            bool(spinner_enabled)
            if spinner_enabled is not None
            else (self.ui_style == "interactive" and enabled and sys.stdout.isatty())
        )

        self.start_ts = time.monotonic()
        self.speed_tracker = StreamSpeedTracker(self.start_ts)
        self.thought_start_ts: float | None = None
        self.thought_closed = False
        self.thought_at_line_start = True
        self._spinner_idx = 0
        self._spinner_visible = False
        self._last_spinner_ts = 0.0
        self._latest_thought_header = ""
        self._compact_thought_steps: list[str] = []

        self.seen_statuses: set[str] = set()
        self.seen_thought_headers: set[str] = set()
        self.seen_thought_items: set[str] = set()
        self.last_emitted_thought_item = ""
        self.emitted_thought_text = ""
        self.started_thoughts = False

        self.raw_received = ""
        self.pending_line = ""
        self.deferred_lines: list[str] = []
        self.in_code_block = False
        self.line_flushed_partial = False
        self.started_text = False
        self.switched_to_raw = False
        self.preserve_markdown = (
            markdown_mode == "raw"
            or (markdown_mode == "auto" and is_explicit_markdown_request(prompt))
        )

    @property
    def emitted_text(self) -> str:
        return self.raw_received

    def _clear_spinner(self) -> None:
        if self._spinner_visible:
            sys.stdout.write("\r\033[2K")
            sys.stdout.flush()
            self._spinner_visible = False

    def on_tick(self) -> None:
        """交互模式下定时刷新单行 Claude Code 风格 Spinner（零锁单线程）。"""
        if not self.enabled or not self.spinner_enabled or self.started_text:
            return
        if self.ui_style == "interactive" and self.thinking_mode == "expanded" and self.started_thoughts:
            return
        now = time.monotonic()
        if self._spinner_visible and (now - self._last_spinner_ts) < 0.11:
            return
        self._last_spinner_ts = now
        elapsed = max(0.0, now - (self.thought_start_ts or self.start_ts))
        glyph = self.SPINNER_FRAMES[self._spinner_idx % len(self.SPINNER_FRAMES)]
        self._spinner_idx += 1
        ctrl_c_lbl = i18n.tr("Ctrl+C 中断")
        if self.ui_style == "interactive" and self.thinking_mode == "off":
            tail = f" Working… ({elapsed:.1f}s · {ctrl_c_lbl})"
        elif self._latest_thought_header:
            hdr = self._latest_thought_header[:42] + ("..." if len(self._latest_thought_header) > 42 else "")
            tail = f" Thinking: {hdr}… ({elapsed:.1f}s · {ctrl_c_lbl})"
        else:
            tail = f" Thinking… ({elapsed:.1f}s · {ctrl_c_lbl})"
        rendered = (self.palette.accent(glyph) + self.palette.thought(tail)) if self.palette.enabled else f"{glyph}{tail}"
        sys.stdout.write("\r\033[2K" + rendered)
        sys.stdout.flush()
        self._spinner_visible = True

    def _start_expanded_thoughts_header(self) -> None:
        if self.started_thoughts:
            return
        self._clear_spinner()
        self.thought_start_ts = self.thought_start_ts or time.monotonic()
        self.started_thoughts = True
        self.thought_at_line_start = True
        if self.ui_style == "interactive":
            meta_parts = [p for p in (self.model_label, self.effort_label) if p]
            hdr_suffix = f" ({' · '.join(meta_parts)})" if meta_parts else ""
            print(
                f"{self.palette.accent('∴')} {self.palette.thought_header('Thinking' + hdr_suffix)}",
                flush=True,
            )
        else:
            print(self.palette.thought(i18n.tr("思考过程:")), flush=True)

    def _close_thought_block(self) -> None:
        self._clear_spinner()
        if self.ui_style != "interactive" or not self.started_thoughts or self.thought_closed:
            return
        self.thought_closed = True
        elapsed = max(0.0, time.monotonic() - (self.thought_start_ts or self.start_ts))
        if self.thinking_mode == "expanded":
            if not self.thought_at_line_start:
                sys.stdout.write("\n")
                self.thought_at_line_start = True
            print(self.palette.rail(f"  └─ Thought for {elapsed:.1f}s"), flush=True)
        elif self.thinking_mode == "compact":
            steps_tail = " → ".join(self._compact_thought_steps[-3:])
            expand_tip = i18n.tr("Ctrl+O 展开思考")
            if steps_tail:
                info = f"Thought for {elapsed:.1f}s ({steps_tail} · {expand_tip})"
            else:
                info = f"Thought for {elapsed:.1f}s ({expand_tip})"
            print(f"{self.palette.accent('  ∴')} {self.palette.thought(info)}", flush=True)

    def _write_thought_fragment(self, text: str) -> None:
        if self.ui_style == "interactive":
            for chunk_line in text.splitlines(keepends=True):
                if self.thought_at_line_start:
                    sys.stdout.write(self.palette.rail("  │ "))
                    self.thought_at_line_start = False
                if chunk_line.endswith("\n"):
                    body = chunk_line[:-1]
                    if body:
                        sys.stdout.write(self.palette.thought(body))
                    sys.stdout.write("\n")
                    self.thought_at_line_start = True
                else:
                    sys.stdout.write(self.palette.thought(chunk_line))
            return

        for chunk_line in text.splitlines(keepends=True):
            if chunk_line.endswith("\n"):
                sys.stdout.write(self.palette.thought(chunk_line[:-1]) + "\n")
            else:
                sys.stdout.write(self.palette.thought(chunk_line))

    def _emit_thoughts_for_frame(self, snap: dict[str, Any]) -> None:
        headers = list(snap["thought_headers"])
        if not headers and snap["thoughts"]:
            first_line = snap["thoughts"][0].splitlines()[0].strip()
            if first_line:
                headers = [first_line[:56] + ("..." if len(first_line) > 56 else "")]

        header_changed = False
        for hdr in headers:
            self._latest_thought_header = hdr
            if hdr not in self._compact_thought_steps:
                self._compact_thought_steps.append(hdr)
                header_changed = True

        if self.ui_style == "interactive":
            if self.thinking_mode == "off":
                return
            if self.thinking_mode == "compact":
                if headers or snap["thoughts"]:
                    self.thought_start_ts = self.thought_start_ts or time.monotonic()
                    self.started_thoughts = True
                for hdr in headers:
                    if hdr not in self.seen_thought_headers:
                        self.seen_thought_headers.add(hdr)
                        if not self.spinner_enabled:
                            print(
                                f"{self.palette.accent('  ∴')} {self.palette.thought(f'Thinking: {hdr}')}",
                                flush=True,
                            )
                if self._compact_thought_steps:
                    self.emitted_thought_text = "\n".join(self._compact_thought_steps)
                if self.spinner_enabled and header_changed:
                    self._last_spinner_ts = 0.0
                    self.on_tick()
                return

        if self.show_thoughts:
            full_thought = "\n".join(snap["thoughts"])
            if not full_thought:
                return
            if full_thought.startswith(self.emitted_thought_text):
                delta = full_thought[len(self.emitted_thought_text) :]
                if not delta:
                    return
                self._start_expanded_thoughts_header()
                self._write_thought_fragment(delta)
                sys.stdout.flush()
                self.emitted_thought_text = full_thought
                self.seen_thought_items.update(snap["thoughts"])
                self.last_emitted_thought_item = snap["thoughts"][-1]
                return

            wrote = False
            for item_text in snap["thoughts"]:
                if self.last_emitted_thought_item and item_text.startswith(self.last_emitted_thought_item):
                    delta = item_text[len(self.last_emitted_thought_item) :]
                    if delta:
                        self._write_thought_fragment(delta)
                        self.emitted_thought_text += delta
                        wrote = True
                    self.seen_thought_items.add(item_text)
                    self.last_emitted_thought_item = item_text
                    continue
                if item_text in self.seen_thought_items:
                    continue
                if not self.started_thoughts:
                    self._start_expanded_thoughts_header()
                elif self.emitted_thought_text and not self.emitted_thought_text.endswith("\n"):
                    sys.stdout.write("\n")
                    self.thought_at_line_start = True
                    self.emitted_thought_text += "\n"
                self._write_thought_fragment(item_text)
                self.seen_thought_items.add(item_text)
                self.last_emitted_thought_item = item_text
                self.emitted_thought_text += item_text
                wrote = True
            if wrote:
                sys.stdout.flush()
            return

        # 经典模式未指定 --show-thoughts 时也实时输出精简思考标题，消除深度思考期间的黑屏干等
        thought_badge = i18n.tr("[思考]")
        for hdr in headers:
            if hdr not in self.seen_thought_headers:
                self.seen_thought_headers.add(hdr)
                print(self.palette.thought(f"{thought_badge} {hdr}"), flush=True)

    def _flush_deferred_as_clean(self) -> None:
        while self.deferred_lines:
            dline = self.deferred_lines.pop(0)
            rendered, self.in_code_block = render_clean_line(dline, self.palette, self.in_code_block)
            if rendered is not None:
                sys.stdout.write(rendered + "\n")
        sys.stdout.flush()

    def _flush_deferred_as_raw(self) -> None:
        while self.deferred_lines:
            dline = self.deferred_lines.pop(0)
            sys.stdout.write(dline + "\n")
        sys.stdout.flush()

    def _emit_text_delta(self, delta: str) -> None:
        if not delta:
            return
        if not self.started_text:
            self._clear_spinner()
            if self.ui_style == "interactive":
                had_thoughts = self.started_thoughts
                self._close_thought_block()
                if had_thoughts:
                    print("", flush=True)
                lbl = self.model_label or "Gemini"
                print(f"{self.palette.accent('✦')} {self.palette.model(lbl)}", flush=True)
            else:
                if self.started_thoughts and not self.emitted_thought_text.endswith("\n"):
                    print("", flush=True)
                print(self.palette.header("模型输出:"), flush=True)
            self.started_text = True

        if (
            self.markdown_mode == "auto"
            and not self.preserve_markdown
            and is_genuine_markdown_document(self.raw_received)
        ):
            self.preserve_markdown = True
            self.switched_to_raw = True
            self._flush_deferred_as_raw()
            if self.pending_line:
                sys.stdout.write(self.pending_line)
                self.pending_line = ""
            # 只追加本次 delta 未刷部分中扣掉已进入 pending_line 的剩余，已在下面直接写出

        if self.preserve_markdown:
            self._flush_deferred_as_raw()
            if self.pending_line:
                sys.stdout.write(self.pending_line)
                self.pending_line = ""
            sys.stdout.write(delta)
            sys.stdout.flush()
            return

        self.pending_line += delta
        while "\n" in self.pending_line:
            line, self.pending_line = self.pending_line.split("\n", 1)
            if self.line_flushed_partial:
                self._flush_deferred_as_clean()
                sys.stdout.write(render_inline_clean(line, self.palette) + "\n")
                sys.stdout.flush()
                self.line_flushed_partial = False
                continue

            if (
                self.markdown_mode == "auto"
                and not self.in_code_block
                and line.lstrip().startswith("|")
                and line.count("|") >= 2
                and len(self.deferred_lines) < 2
            ):
                self.deferred_lines.append(line)
                continue

            self._flush_deferred_as_clean()
            rendered, self.in_code_block = render_clean_line(line, self.palette, self.in_code_block)
            if rendered is not None:
                sys.stdout.write(rendered + "\n")
                sys.stdout.flush()

        # 行内亚秒级安全分句流式（无未闭合 Markdown 符号且非块前缀起始时立刻刷新）
        if (
            self.pending_line
            and not self.in_code_block
            and not self.deferred_lines
            and not _has_open_inline_markdown(self.pending_line)
        ):
            can_flush_prefix = self.line_flushed_partial or not re.match(
                r"^\s*(?:#|>|\*|-|\d+\.|`|\||$)", self.pending_line
            )
            hit_boundary = bool(
                re.search(r"[。！？；，、,.!?;:]\s*$", self.pending_line)
                or (len(self.pending_line) >= 24 and self.pending_line.endswith(" "))
            )
            if can_flush_prefix and hit_boundary:
                sys.stdout.write(render_inline_clean(self.pending_line, self.palette))
                sys.stdout.flush()
                self.pending_line = ""
                self.line_flushed_partial = True

    def on_frame(self, item: dict[str, Any]) -> None:
        snap = extract_frame_snapshot(item)
        self.speed_tracker.observe_snapshot(snap)
        if not self.enabled:
            return
        if not self.started_text:
            for st in snap["status_updates"]:
                if st not in self.seen_statuses:
                    self.seen_statuses.add(st)
                    self._clear_spinner()
                    if self.ui_style == "interactive":
                        print(self.palette.status_raw(f"  ⚙ {st}"), flush=True)
                    else:
                        ag_st_lbl = i18n.tr("[Agent 状态]")
                        print(self.palette.status_raw(f"{ag_st_lbl} {st}"), flush=True)
            self._emit_thoughts_for_frame(snap)

        text = snap["text"]
        if not text:
            return

        if text.startswith(self.raw_received):
            delta = text[len(self.raw_received) :]
            self.raw_received = text
            self._emit_text_delta(delta)
            return

        # 兼容 AST 闭合或尾部微小校正导致的非严格前缀增长，尽量恢复增量流
        if len(text) > len(self.raw_received) and self.raw_received:
            cp = _common_prefix_len(self.raw_received, text)
            rewind = len(self.raw_received) - cp
            if cp >= int(len(self.raw_received) * 0.8) and rewind <= len(self.pending_line):
                if rewind > 0:
                    self.pending_line = self.pending_line[:-rewind]
                delta = text[cp:]
                self.raw_received = text
                self._emit_text_delta(delta)

    def finish(self) -> None:
        if not self.enabled:
            return
        self._clear_spinner()
        if self.ui_style == "interactive":
            if self.started_thoughts and not self.started_text:
                self._close_thought_block()
        elif self.started_thoughts and not self.started_text and not self.emitted_thought_text.endswith("\n"):
            print("", flush=True)
        if self.preserve_markdown:
            self._flush_deferred_as_raw()
            if self.pending_line:
                sys.stdout.write(self.pending_line)
                self.pending_line = ""
            if self.started_text and not self.raw_received.endswith("\n"):
                print("", flush=True)
            return

        self._flush_deferred_as_clean()
        if self.pending_line:
            if self.line_flushed_partial:
                sys.stdout.write(render_inline_clean(self.pending_line, self.palette) + "\n")
            else:
                rendered, self.in_code_block = render_clean_line(
                    self.pending_line, self.palette, self.in_code_block
                )
                if rendered is not None:
                    sys.stdout.write(rendered + "\n")
            sys.stdout.flush()
            self.pending_line = ""
        elif self.line_flushed_partial:
            print("", flush=True)


def print_summary(
    summary: dict[str, Any],
    http_status: str = "",
    show_thoughts: bool = False,
    already_streamed_text: str = "",
    already_streamed_statuses: set[str] | None = None,
    already_streamed_thoughts: str = "",
    palette: AnsiPalette | None = None,
    markdown_mode: str = "auto",
    prompt: str = "",
    state: dict[str, Any] | None = None,
) -> None:
    """统一打印解析后的对话响应摘要，按 --color 与 --markdown 自动配色清洗。"""
    pal = palette or AnsiPalette("auto")
    st_dict = state or {}

    if http_status:
        status_out = pal.ok(http_status) if http_status == "200" else pal.error(http_status)
        print(f"{pal.meta('HTTP 状态:')} {status_out}")
    if summary.get("phases"):
        phase_str = " -> ".join(summary["phases"])
        colored_phase = pal.error(phase_str) if summary["phases"][-1] == "FAILED" else pal.meta(phase_str)
        print(f"{pal.meta('执行阶段:')} {colored_phase}")

    attr_name = summary.get("modelAttributionName", "")
    resolved_cat = summary.get("resolvedModeCategory", "")
    if attr_name or resolved_cat:
        display_actual = attr_name or format_model_display(resolved_cat, "", st_dict)
        print(f"{pal.meta('实际响应模型:')} {pal.model(display_actual)}")

    if summary.get("conversationId"):
        coord = (
            f"conversationId={summary['conversationId']} "
            f"requestId={summary.get('requestId') or '-'} "
            f"responseId={summary.get('responseId') or '-'}"
        )
        print(f"{pal.meta('会话坐标:')} {pal.meta(coord)}")

    if show_thoughts and summary.get("thoughts") and not already_streamed_thoughts:
        print(pal.thought(i18n.tr("思考摘要:")))
        for line in summary["thoughts"]:
            print(pal.thought(f"  - {line}"))

    seen_st = already_streamed_statuses or set()
    unseen_statuses = [s for s in summary.get("status_updates", []) if s not in seen_st]
    if not already_streamed_text and unseen_statuses:
        print(pal.status("Agent 状态更新:"))
        for line in unseen_statuses:
            print(pal.status_raw(f"  - {line}"))

    final_text = summary.get("text", "")
    display_text = str(summary.get("display_text") if summary.get("display_text") is not None else final_text)
    render_source = final_text if markdown_mode == "raw" else display_text
    if render_source and render_source != already_streamed_text:
        header_label = "模型输出 (最终修订):" if already_streamed_text else "模型输出:"
        print(pal.header(header_label))
        if markdown_mode == "raw":
            print(render_source)
        else:
            print(render_clean_text(render_source, pal))
    elif render_source and markdown_mode != "raw":
        _emit_streamed_svg_cards(render_source, pal)

    gen_imgs = summary.get("generated_images") or []
    if gen_imgs:
        print(pal.header(i18n.tr("生成图片:")))
        for img in gen_imgs:
            if not isinstance(img, dict):
                continue
            if img.get("path"):
                dims = f"{img.get('width')}x{img.get('height')}" if img.get("width") and img.get("height") else ""
                info = " · ".join(
                    x for x in (str(img.get("mime_type") or ""), dims, f"{img.get('bytes')}B" if img.get("bytes") else "") if x
                )
                suffix = f" ({info})" if info else ""
                print(f"  - {pal.ok(str(img['path']))}{pal.meta(suffix)}")
            elif img.get("error"):
                print(f"  - {pal.warn(str(img['error']))}")

    prompts = summary.get("interactive_prompts") or []
    if prompts:
        try:
            import interactive_support as _isup

            _isup.render_interactive_prompts_cli(prompts, pal)
        except Exception:  # noqa: BLE001
            pass

    if summary.get("errors"):
        print(pal.error("服务端错误:"))
        for err in summary["errors"]:
            code_str = format_error_code(err)
            msg = err.get("message") or json.dumps(err, ensure_ascii=False)
            hint = error_hint_for_code(code_str)
            print(f"  - {pal.error(f'code={code_str}')} message={msg}{pal.warn(hint)}")


def summary_is_failure(summary: dict[str, Any], http_status: str = "") -> bool:
    """判断汇总结果是否为错误失败（供 CLI 与网关准确拦截中途断流或非终态空流）。"""
    if http_status and http_status != "200":
        return True
    if not summary:
        return True
    if summary.get("text") or summary.get("interactive_prompts") or any(
        isinstance(im, dict) and (im.get("path") or im.get("bytes")) for im in (summary.get("generated_images") or [])
    ):
        return False
    phases = summary.get("phases", [])
    if summary.get("errors") or summary.get("incomplete_stream"):
        return True
    if not phases or phases[-1] not in TERMINAL_PHASES:
        return True
    if phases[-1] == "FAILED":
        return True
    return False


def _print_server_errors(errors: list[dict[str, Any]], pal: AnsiPalette) -> None:
    """统一打印服务端 GraphQL / BardErrorInfo 错误及排障建议。"""
    if not errors:
        return
    print(pal.error("服务端错误:"))
    for err in errors:
        code_str = format_error_code(err)
        msg = err.get("message") or json.dumps(err, ensure_ascii=False)
        hint = error_hint_for_code(code_str)
        print(f"  - {pal.error(f'code={code_str}')} message={msg}{pal.warn(hint)}")


def _finalize_chat_turn(
    *,
    interactive: bool,
    thinking_mode: str,
    result_out: dict[str, Any] | None,
    args: argparse.Namespace,
    state: dict[str, Any],
    prompt: str,
    meta: dict[str, Any],
    collected_items: list[dict[str, Any]],
    live_printer: LiveStreamPrinter,
    pal: AnsiPalette,
    markdown_mode: str,
    timed_out: bool,
    turn_t0: float,
    channel_label: str = "http",
    http_status: str = "",
    stderr_text: str = "",
    raw_preview: str = "",
    webchannel_sid: str = "",
    cookie_str: str = "",
    persist_conversation: bool = True,
) -> int:
    """统一收尾单轮对话输出（兼容经典详细摘要与交互式紧凑底栏）。"""
    elapsed = max(0.0, time.monotonic() - turn_t0)

    eff_to = max(1, int(getattr(args, "timeout", None) or _get_effective_stream_timeout()))

    def _hydrate(s: dict[str, Any]) -> dict[str, Any]:
        try:
            import interactive_support as _isup

            poll_budget = (
                float(min(max(30, eff_to), 600))
                if (not timed_out and (not http_status or http_status == "200"))
                else 0.0
            )
            return _isup.hydrate_summary_interactive_prompts(
                s,
                state,
                cookie_str,
                persist_conversation=persist_conversation,
                wait_for_completion_seconds=poll_budget,
            )
        except Exception:  # noqa: BLE001
            return s

    if not interactive:
        if webchannel_sid:
            print(pal.meta(f"WebChannel 会话已建立并关闭 (SID={mask_secret(webchannel_sid, False)})"))
        if not collected_items:
            if channel_label == "http":
                print(f"{pal.meta('HTTP 状态:')} {pal.error(http_status or '(无)')}")
                if timed_out:
                    print(i18n.tr(f"请求超过 {eff_to}s 超时且未收到有效 JSON 帧。"), file=sys.stderr)
                if stderr_text:
                    print(i18n.tr(f"curl 诊断: {stderr_text}"), file=sys.stderr)
                if raw_preview.strip():
                    print(i18n.tr(f"未解析到有效 JSON 帧，原始响应片段: {raw_preview[:400]}"))
            else:
                if timed_out:
                    print(i18n.tr(f"WebChannel 请求超过 {eff_to}s 超时且未收到事件载荷。"), file=sys.stderr)
                print(i18n.tr(f"未捕获到事件载荷，原始下行片段: {raw_preview[:400]}"))
            if result_out is not None:
                result_out.update({
                    "summary": {},
                    "meta": meta,
                    "elapsed": elapsed,
                    "failed": True,
                    "http_status": http_status,
                    "timed_out": timed_out,
                    "emitted_text": live_printer.emitted_text,
                })
            return 1

        summary = _hydrate_summary_generated_images(
        _hydrate(summarize_graphql_items(collected_items, state, persist_conversation=persist_conversation)),
        cookie_str,
        state,
    )
        live_printer.speed_tracker.finalize_with_text(str(summary.get("text") or ""))
        tel = live_printer.speed_tracker.snapshot(finished=True)
        summary["telemetry"] = tel
        print_summary(
            summary,
            http_status=http_status,
            show_thoughts=bool(args.show_thoughts),
            already_streamed_text=live_printer.emitted_text,
            already_streamed_statuses=live_printer.seen_statuses,
            already_streamed_thoughts=live_printer.emitted_thought_text,
            palette=pal,
            markdown_mode=markdown_mode,
            prompt=prompt,
            state=state,
        )
        tel_badges = format_telemetry_badges(tel)
        if tel_badges:
            print(f"{pal.meta('生成遥测:')} {pal.model(' · '.join(tel_badges))} {pal.meta(f'· 总 {elapsed:.1f}s')}")
        failed = timed_out or summary_is_failure(summary, http_status=http_status)
        if result_out is not None:
            result_out.update({
                "summary": summary,
                "meta": meta,
                "elapsed": elapsed,
                "failed": failed,
                "telemetry": tel,
                "http_status": http_status,
                "timed_out": timed_out,
                "emitted_text": live_printer.emitted_text,
            })
        if timed_out:
            label = i18n.tr("流式连接") if channel_label == "http" else i18n.tr("WebChannel 流式连接")
            print(i18n.tr(f"警告: {label}达到 {eff_to}s 超时限制，上方为已捕获的部分结果。"), file=sys.stderr)
            return 1
        return 1 if failed else 0

    if not collected_items:
        if channel_label == "http":
            none_lbl = http_status or i18n.tr("无")
            print(f"{pal.error('请求未返回有效 JSON 帧')} (HTTP {none_lbl})")
            if stderr_text:
                print(pal.warn(f"  curl 诊断: {stderr_text}"))
            if raw_preview.strip():
                print(pal.meta(f"  响应片段: {raw_preview[:240]}"))
        else:
            print(pal.error("WebChannel 未捕获到有效事件载荷"))
            if raw_preview.strip():
                print(pal.meta(f"  下行片段: {raw_preview[:240]}"))
        if timed_out:
            print(pal.warn(f"  ⚠ 请求超过 {eff_to}s 超时"))
        foot = f"{meta['model_display']} · {meta.get('effort_input') or 'auto'} · {elapsed:.1f}s"
        print(f"  {pal.error('✗')} {pal.meta(foot)}\n")
        if result_out is not None:
            result_out.update({
                "summary": {},
                "meta": meta,
                "elapsed": elapsed,
                "failed": True,
                "http_status": http_status,
                "timed_out": timed_out,
                "emitted_text": live_printer.emitted_text,
            })
        return 1

    summary = _hydrate_summary_generated_images(
        _hydrate(summarize_graphql_items(collected_items, state, persist_conversation=persist_conversation)),
        cookie_str,
        state,
    )
    live_printer.speed_tracker.finalize_with_text(str(summary.get("text") or ""))
    tel = live_printer.speed_tracker.snapshot(finished=True)
    summary["telemetry"] = tel
    if summary.get("thoughts") and not live_printer.emitted_thought_text:
        if thinking_mode == "expanded":
            hdr_meta = " · ".join(p for p in (meta["model_display"], str(meta.get("effort_input") or "auto")) if p)
            print(f"{pal.accent('∴')} {pal.thought_header(f'Thinking ({hdr_meta})')}")
            for tline in summary["thoughts"]:
                for subline in str(tline).splitlines():
                    print(f"{pal.rail('  │ ')}{pal.thought(subline)}")
            print(pal.rail(f"  └─ Thought for {elapsed:.1f}s"))
            print("")
        elif thinking_mode == "compact":
            expand_tip = i18n.tr("Ctrl+O 展开思考")
            print(f"{pal.accent('  ∴')} {pal.thought(f'Thought for {elapsed:.1f}s ({expand_tip})')}")
            print("")

    seen_st = live_printer.seen_statuses
    unseen_statuses = [s for s in summary.get("status_updates", []) if s not in seen_st]
    if not live_printer.emitted_text and unseen_statuses:
        for line in unseen_statuses:
            print(pal.status_raw(f"  ⚙ {line}"))

    final_text = summary.get("text", "")
    display_text = str(summary.get("display_text") if summary.get("display_text") is not None else final_text)
    render_source = final_text if markdown_mode == "raw" else display_text
    if render_source and render_source != live_printer.emitted_text:
        if live_printer.emitted_text:
            rev_lbl = i18n.tr("(最终修订)")
            mdl_disp = meta["model_display"]
            print(f"{pal.accent('✦')} {pal.model(f'{mdl_disp} {rev_lbl}')}")
        else:
            print(f"{pal.accent('✦')} {pal.model(meta['model_display'])}")
        if markdown_mode == "raw":
            print(render_source)
        else:
            print(render_clean_text(render_source, pal))
    elif render_source and markdown_mode != "raw":
        _emit_streamed_svg_cards(render_source, pal)

    prompts = summary.get("interactive_prompts") or []
    if prompts:
        try:
            import interactive_support as _isup

            _isup.render_interactive_prompts_cli(prompts, pal)
        except Exception:  # noqa: BLE001
            pass

    if summary.get("errors"):
        _print_server_errors(summary["errors"], pal)

    failed = timed_out or summary_is_failure(summary, http_status=http_status)
    actual_model = summary.get("modelAttributionName") or meta["model_display"]
    cid = summary.get("conversationId") or ""
    foot_parts = [actual_model, str(meta.get("effort_input") or "auto"), *format_telemetry_badges(tel), f"{elapsed:.1f}s"]
    if cid:
        foot_parts.append(cid)
    mark = pal.error("✗") if failed else pal.ok("✓")
    print(f"  {mark} {pal.meta(' · '.join(foot_parts))}")
    if timed_out:
        print(pal.warn(f"  ⚠ 流式连接达到 {eff_to}s 超时限制，上方为已捕获的部分结果"), flush=True)
    print("")

    if result_out is not None:
        result_out.update({
            "summary": summary,
            "meta": meta,
            "elapsed": elapsed,
            "failed": failed,
            "telemetry": tel,
            "http_status": http_status,
            "timed_out": timed_out,
            "emitted_text": live_printer.emitted_text,
        })
    return 1 if failed else 0


def format_safe_http_curl(gql_sub_url: str, body: str, ext_525001261: str) -> str:
    """生成带占位符的可复制安全版方案 A curl 命令。"""
    eff_origin = _get_origin()
    return (
        f'curl -sS -N -X POST "{gql_sub_url}" \\\n'
        '  -H "Cookie: ${GEMINI_COOKIE}" \\\n'
        f'  -H "Origin: {eff_origin}" \\\n'
        f'  -H "Referer: {eff_origin}/" \\\n'
        '  -H "Content-Type: application/json" \\\n'
        '  -H "Accept: application/json" \\\n'
        '  -H "X-Framework-XSRF-Token: ${GEMINI_XSRF}" \\\n'
        f'  -H "x-goog-ext-525001261-bin: {ext_525001261}" \\\n'
        f"  --data {shlex.quote(body)}"
    )


def _is_xsrf_400_error(http_status: str, body_text: str) -> bool:
    """对齐 bg3_mountIsland.js lu()/uu()：检测 XSRF 失效导致的 HTTP 400（含 fava.request.XsrfData）。"""
    if http_status != "400":
        return False
    if re.search(r"XsrfException|XSRF token", body_text, re.I):
        return True
    cleaned = strip_xssi_prefix(body_text).strip()
    if not cleaned:
        return False
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return False
    entries_to_check = parsed if isinstance(parsed, list) else ([parsed] if isinstance(parsed, dict) else [])
    for entry in entries_to_check:
        if not isinstance(entry, dict):
            continue
        err = entry.get("error")
        if not isinstance(err, dict):
            continue
        details = err.get("details")
        if isinstance(details, list):
            for detail in details:
                if isinstance(detail, dict) and detail.get("@type") == XSRF_ERROR_TYPE_URL:
                    return True
    return False


def _handle_turn_interrupt(
    live_printer: LiveStreamPrinter,
    pal: AnsiPalette,
    result_out: dict[str, Any] | None,
) -> int:
    """统一处理流式对话期间的 Ctrl+C 中断（保持会话上下文不丢失）。"""
    live_printer.finish()
    print(f"\n{pal.warn('⊘ 已中断当前生成（会话上下文保留，可继续提问）')}\n", flush=True)
    if result_out is not None:
        result_out["interrupted"] = True
    return 130


def _stream_http_subscription(
    url: str,
    headers: list[str],
    body: str,
    timeout: int,
    raw_mode: bool,
    live_printer: LiveStreamPrinter,
) -> tuple[str, str, list[dict[str, Any]], bool, str, bool]:
    """流式读取方案 A HTTP 订阅响应（滑动空闲看门狗：只要持续收到思考或正文帧即自动续期，不误杀长程 Deep Think）。"""
    marker = "\n__HTTP_STATUS__:"
    idle_timeout = max(1, int(timeout or _get_effective_stream_timeout()))
    curl_max_time = max(idle_timeout * 4, MAX_STREAM_WALL_TIME)
    conn_to = min(_get_effective_connect_timeout(), idle_timeout)
    with tempfile.TemporaryDirectory(prefix="agx_sub_") as tmpdir:
        os.chmod(tmpdir, 0o700)
        tdir = Path(tmpdir)
        body_path = _write_temp_secret_bytes(tdir, "body.json", body.encode("utf-8"))
        cfg_text = _build_curl_config(
            url=url,
            method="POST",
            headers=headers,
            body_file=str(body_path),
            connect_timeout=conn_to,
            max_time=curl_max_time,
            write_out=f"{marker}%{{http_code}}",
        )
        cfg_path = _write_temp_secret_bytes(tdir, "curl.cfg", cfg_text.encode("utf-8"))

        proc = subprocess.Popen(
            ["curl", "-sS", "-N", "-K", str(cfg_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        assert proc.stdout is not None
        fd = proc.stdout.fileno()
        sel = _pipe_selector(fd)
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        parser = GraphQLArrayStreamParser()
        raw_chunks: list[str] = []
        items: list[dict[str, Any]] = []
        saw_terminal = False
        timed_out = False
        interrupted = False
        idle_deadline = time.monotonic() + idle_timeout + 5

        try:
            while True:
                rem = idle_deadline - time.monotonic()
                if rem <= 0:
                    timed_out = True
                    break
                live_printer.on_tick()
                sel_timeout = min(0.12 if live_printer.spinner_enabled else 0.5, rem)
                events = sel.select(timeout=sel_timeout)
                if not events:
                    if proc.poll() is not None:
                        break
                    continue
                chunk = os.read(fd, 65536)
                if not chunk:
                    break
                idle_deadline = time.monotonic() + idle_timeout
                text = decoder.decode(chunk, final=False)
                raw_chunks.append(text)
                if not raw_mode:
                    new_items = parser.push(text)
                    for it in new_items:
                        items.append(it)
                        if extract_frame_snapshot(it).get("phase") in TERMINAL_PHASES:
                            saw_terminal = True
                        live_printer.on_frame(it)
            tail = decoder.decode(b"", final=True)
            if tail:
                raw_chunks.append(tail)
                if not raw_mode:
                    for it in parser.push(tail):
                        items.append(it)
                        if extract_frame_snapshot(it).get("phase") in TERMINAL_PHASES:
                            saw_terminal = True
                        live_printer.on_frame(it)
        except KeyboardInterrupt:
            interrupted = True
        finally:
            sel.close()
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)

        stderr_text = proc.stderr.read().decode("utf-8", errors="replace").strip() if proc.stderr else ""
        if proc.returncode == 28 and not interrupted and not saw_terminal:
            timed_out = True

    full_raw = "".join(raw_chunks)
    http_status = ""
    body_text = full_raw
    if marker in full_raw:
        body_text, _, http_status = full_raw.rpartition(marker)
        http_status = http_status.strip()
    if not raw_mode and not items and body_text:
        items = decode_json_stream_items(body_text)
    return http_status, body_text, items, timed_out, stderr_text, interrupted


def chat_http_mode(
    prompt: str,
    args: argparse.Namespace,
    state: dict[str, Any],
    cookie_str: str,
    interactive: bool = False,
    thinking_mode: str = "",
    result_out: dict[str, Any] | None = None,
    attachments: list[dict[str, Any]] | None = None,
    persist_conversation: bool = True,
) -> int:
    """方案 A：通过 BG3 GraphQL HTTP executeSubscription 单条 curl 发起对话（含流式输出与 400 XSRF 自动刷新重试）。"""
    turn_t0 = time.monotonic()
    pal = get_palette(args)
    markdown_mode = getattr(args, "markdown", "auto") or "auto"
    effective_thinking = thinking_mode or ("expanded" if getattr(args, "show_thoughts", False) else ("compact" if interactive else ""))
    turn_id = str(uuid.uuid4())
    _, variables, meta = build_graphql_payloads(prompt, turn_id, args, state, attachments=attachments)
    body = json.dumps(
        {"querySignature": _get_effective_gql_signature(state), "variables": variables},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    bl = str(state.get("bl") or _get_effective_default_bl())
    rpc_prefix = normalize_rpc_prefix(str(state.get("rpc_prefix", DEFAULT_RPC_PREFIX)))
    gql_sub_url = build_rpc_endpoints(rpc_prefix)["gql_sub_url"]
    ext_525001261 = build_ext_525001261(
        bl=bl,
        locale=_get_effective_locale(state),
        mode_category_num=meta["mode_cat_num"],
        thinking_level_num=meta["thinking_num"],
        mode_id=meta["mode_id"],
        routing_variant_id=meta["routing_variant_id"],
    )

    def _new_printer() -> LiveStreamPrinter:
        return LiveStreamPrinter(
            enabled=not args.raw and not args.no_stream,
            palette=pal,
            markdown_mode=markdown_mode,
            prompt=prompt,
            show_thoughts=(effective_thinking == "expanded") if interactive else bool(args.show_thoughts),
            ui_style="interactive" if interactive else "classic",
            thinking_mode=effective_thinking,
            model_label=meta["model_display"],
            effort_label=str(meta.get("effort_input") or "auto"),
        )

    xsrf = str(state.get("graphql_xsrf") or "")
    live_printer = _new_printer()
    try:
        if not xsrf and cookie_str and not args.allow_unauth:
            if interactive:
                live_printer.on_tick()
            _, fetched_xsrf = fetch_graphql_xsrf(cookie_str=cookie_str, rpc_prefix=rpc_prefix, timeout=20)
            if fetched_xsrf:
                xsrf = fetched_xsrf
                state["graphql_xsrf"] = xsrf
                _persist_state_for_target(state, update_xsrf=xsrf, write_env_if_root=True)
    except KeyboardInterrupt:
        return _handle_turn_interrupt(live_printer, pal, result_out)

    if not interactive:
        print_effective_chat_meta("http", meta, palette=pal)
    if args.print_curl:
        print(pal.meta("可复现 curl 命令（敏感值已占位）:"))
        print(format_safe_http_curl(gql_sub_url, body, ext_525001261))
        print("")

    def _build_headers(token: str) -> list[str]:
        eff_origin = _get_origin()
        hdrs = [
            f"Origin: {eff_origin}",
            f"Referer: {eff_origin}/",
            "Content-Type: application/json",
            "Accept: application/json",
            f"X-Framework-XSRF-Token: {token}",
            f"x-goog-ext-525001261-bin: {ext_525001261}",
        ]
        if cookie_str:
            hdrs.append(f"Cookie: {cookie_str}")
        return hdrs

    if interactive:
        live_printer.on_tick()
    http_status, body_text, items, timed_out, stderr_text, interrupted = _stream_http_subscription(
        url=gql_sub_url,
        headers=_build_headers(xsrf),
        body=body,
        timeout=args.timeout,
        raw_mode=args.raw,
        live_printer=live_printer,
    )
    if interrupted:
        return _handle_turn_interrupt(live_printer, pal, result_out)

    # 对齐 bg3_mountIsland.js Vl()：HTTP 400 XSRF 过期时自动静默刷新一次并重发
    if _is_xsrf_400_error(http_status, body_text) and cookie_str:
        print(pal.warn("[提示] 检测到 XSRF 令牌已过期，正在自动刷新并重试一次..."), flush=True)
        try:
            _, new_xsrf = fetch_graphql_xsrf(cookie_str=cookie_str, rpc_prefix=rpc_prefix, timeout=20)
        except KeyboardInterrupt:
            return _handle_turn_interrupt(live_printer, pal, result_out)
        if new_xsrf:
            state["graphql_xsrf"] = new_xsrf
            _persist_state_for_target(state, update_xsrf=new_xsrf, write_env_if_root=True)
            live_printer = _new_printer()
            if interactive:
                live_printer.on_tick()
            http_status, body_text, items, timed_out, stderr_text, interrupted = _stream_http_subscription(
                url=gql_sub_url,
                headers=_build_headers(new_xsrf),
                body=body,
                timeout=args.timeout,
                raw_mode=args.raw,
                live_printer=live_printer,
            )
            if interrupted:
                return _handle_turn_interrupt(live_printer, pal, result_out)

    live_printer.finish()

    if args.raw:
        print(i18n.tr(f"HTTP 状态: {http_status}"))
        print(body_text)
        return 0 if http_status == "200" and not timed_out else 1

    return _finalize_chat_turn(
        interactive=interactive,
        thinking_mode=effective_thinking,
        result_out=result_out,
        args=args,
        state=state,
        prompt=prompt,
        meta=meta,
        collected_items=items,
        live_printer=live_printer,
        pal=pal,
        markdown_mode=markdown_mode,
        timed_out=timed_out,
        turn_t0=turn_t0,
        channel_label="http",
        http_status=http_status,
        stderr_text=stderr_text,
        raw_preview=body_text,
        cookie_str=cookie_str,
        persist_conversation=persist_conversation,
    )


def parse_webchannel_frames(buf: str) -> tuple[list[Any], str]:
    """从 Google Closure WebChannel 长度前缀流中解析完整的 JSON 数组帧。"""
    frames: list[Any] = []
    decoder = json.JSONDecoder()
    pos = 0
    n = len(buf)

    while pos < n:
        while pos < n and buf[pos] in " \t\r\n":
            pos += 1
        if pos >= n:
            break
        if buf[pos].isdigit():
            nl = buf.find("\n", pos)
            if nl == -1:
                break
            line = buf[pos:nl].strip()
            if line.isdigit():
                pos = nl + 1
                continue
        if buf[pos] != "[":
            nl = buf.find("\n", pos)
            if nl == -1:
                break
            pos = nl + 1
            continue
        try:
            obj, end_pos = decoder.raw_decode(buf, pos)
        except json.JSONDecodeError:
            break
        frames.append(obj)
        pos = end_pos

    return frames, buf[pos:]


def chat_webchannel_mode(
    prompt: str,
    args: argparse.Namespace,
    state: dict[str, Any],
    cookie_str: str,
    interactive: bool = False,
    thinking_mode: str = "",
    result_out: dict[str, Any] | None = None,
    attachments: list[dict[str, Any]] | None = None,
    persist_conversation: bool = True,
) -> int:
    """方案 B：通过 BG3 WebChannel JSON (/v1/executeGraphqlStream) 三步双工发起对话。"""
    turn_t0 = time.monotonic()
    cookies = cookie_to_dict(cookie_str)
    bl = str(state.get("bl") or _get_effective_default_bl())
    api_key = str(state.get("api_key") or DEFAULT_API_KEY)
    server_token = str(state.get("server_token") or "")
    authuser = str(state.get("authuser") or "0")
    pa_host = _get_effective_pa_host(state)
    endpoint = f"{pa_host}/v1/executeGraphqlStream"
    authuser_qs = f"&authuser={urllib.parse.quote(authuser, safe='')}" if authuser != "0" else ""

    pal = get_palette(args)
    markdown_mode = getattr(args, "markdown", "auto") or "auto"
    effective_thinking = thinking_mode or ("expanded" if getattr(args, "show_thoughts", False) else ("compact" if interactive else ""))
    turn_id = str(uuid.uuid4())
    req_obj, variables, meta = build_graphql_payloads(prompt, turn_id, args, state, attachments=attachments)
    eff_locale = _get_effective_locale(state)
    ext_headers = build_ext_headers(
        bl=bl,
        turn_id=turn_id,
        locale=eff_locale,
        mode_category_num=meta["mode_cat_num"],
        thinking_level_num=meta["thinking_num"],
        mode_id=meta["mode_id"],
        routing_variant_id=meta["routing_variant_id"],
    )
    sapisid_auth = compute_sapisidhash(cookies) if cookies else ""

    if not interactive:
        print_effective_chat_meta("webchannel", meta, palette=pal)

    # 对齐 vLefie.js _.ITb / vqb：认证与协议头在 handshake、backchannel、forward、terminate 均需携带
    auth_hdr_lines: list[str] = []
    if sapisid_auth:
        auth_hdr_lines.append(f"Authorization:{sapisid_auth}")
    auth_hdr_lines.extend([
        f"X-Goog-AuthUser:{authuser}",
        f"X-Goog-Api-Key:{api_key}",
        "X-Client-Protocol:webchannel",
    ])
    if server_token:
        auth_hdr_lines.append(f"X-Server-Token:{server_token}")

    init_hdr_lines = list(auth_hdr_lines)
    init_hdr_lines.append("X-WebChannel-Content-Type:application/json")
    for k, v in ext_headers.items():
        init_hdr_lines.append(f"{k}:{v}")

    encoded_auth_hdrs = urllib.parse.quote("".join(f"{line}\r\n" for line in auth_hdr_lines), safe="")
    encoded_init_hdrs = urllib.parse.quote("".join(f"{line}\r\n" for line in init_hdr_lines), safe="")

    client_metadata: dict[str, Any] = {
        "locale": eff_locale,
        "requestSource": "SOURCE_UNSPECIFIED",
        "turnId": turn_id,
    }
    if meta["mode_id"]:
        client_metadata["modeId"] = meta["mode_id"]

    req0 = json.dumps(
        {
            "sessionRequest": {
                "initialRequest": {
                    "clientSessionTimeUsec": "0",
                    "clientMetadata": client_metadata,
                    "sessionStart": {
                        "bard": {
                            "requestTemplate": req_obj,
                            "interactionMode": "BARD_INTERACTION_MODE_CLASSIC",
                        }
                    },
                }
            }
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    req1 = json.dumps(
        {
            "start": {
                "subscriptionId": "1",
                "persistedQueryId": _get_effective_gql_signature(state),
                "operationName": _get_effective_gql_operation(),
                "variablesJson": json.dumps(variables, ensure_ascii=False, separators=(",", ":")),
            }
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )

    base_rid = random.randint(10000, 89999)
    handshake_url = (
        f"{endpoint}?VER=8&RID={base_rid}&CVER=22&X-HTTP-Session-Id=gsessionid"
        f"&%24httpHeaders={encoded_init_hdrs}&t=1{authuser_qs}"
    )

    if args.print_curl:
        print(i18n.tr("方案 B 握手 URL 模板（含 $httpHeaders，已含签名与 4 个 -bin 头）:"))
        print(
            f'curl -sS -i -X POST "{endpoint}?VER=8&RID={base_rid}&CVER=22&X-HTTP-Session-Id=gsessionid&%24httpHeaders=..." '
            '--data "count=0"'
        )
        print("")

    eff_origin = _get_origin()
    base_headers = [
        f"Origin: {eff_origin}",
        f"Referer: {eff_origin}/",
    ]
    if cookie_str:
        base_headers.append(f"Cookie: {cookie_str}")
    form_headers = base_headers + ["Content-Type: application/x-www-form-urlencoded"]

    collected_items: list[dict[str, Any]] = []
    raw_chunks: list[str] = []
    saw_terminal = False
    timed_out = False
    interrupted = False
    last_aid = 0
    buf = ""
    utf8_decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    live_printer = LiveStreamPrinter(
        enabled=not args.raw and not args.no_stream,
        palette=pal,
        markdown_mode=markdown_mode,
        prompt=prompt,
        show_thoughts=(effective_thinking == "expanded") if interactive else bool(args.show_thoughts),
        ui_style="interactive" if interactive else "classic",
        thinking_mode=effective_thinking,
        model_label=meta["model_display"],
        effort_label=str(meta.get("effort_input") or "auto"),
    )

    def _consume_frames(frames: list[Any]) -> bool:
        nonlocal last_aid, saw_terminal
        got_business_event = False
        for frame in frames:
            if not isinstance(frame, list):
                continue
            for entry in frame:
                if not (isinstance(entry, list) and len(entry) >= 2):
                    continue
                if isinstance(entry[0], int) and entry[0] > last_aid:
                    last_aid = entry[0]
                payload = entry[1]
                if not isinstance(payload, list):
                    continue
                for msg in payload:
                    if not isinstance(msg, dict):
                        continue
                    if "complete" in msg:
                        saw_terminal = True
                        got_business_event = True
                    sess_resp = msg.get("sessionResponse")
                    if isinstance(sess_resp, dict) and (
                        sess_resp.get("disconnectConfirmed") is not None
                        or sess_resp.get("reconnect") is not None
                    ):
                        saw_terminal = True
                        got_business_event = True
                    event = msg.get("event")
                    if isinstance(event, dict) and isinstance(event.get("payloadJson"), str):
                        try:
                            parsed_ev = json.loads(event["payloadJson"])
                        except json.JSONDecodeError:
                            continue
                        if isinstance(parsed_ev, dict):
                            got_business_event = True
                            collected_items.append(parsed_ev)
                            live_printer.on_frame(parsed_ev)
                            if parsed_ev.get("errors") or parsed_ev.get("error"):
                                saw_terminal = True
                            ev_data = parsed_ev.get("data")
                            gen = ev_data.get("generate") if isinstance(ev_data, dict) else None
                            if isinstance(gen, dict) and gen.get("phase") in TERMINAL_PHASES:
                                saw_terminal = True
        return got_business_event

    sid = ""
    try:
        if interactive:
            live_printer.on_tick()
        _, _, handshake = run_curl_request(
            url=handshake_url,
            method="POST",
            headers=form_headers,
            body="count=0",
            include_headers=True,
            timeout=20,
            with_meta=False,
        )
        gsid_match = re.search(r"^x-http-session-id:\s*([^\r\n]+)", handshake, re.I | re.M)
        sid_match = re.search(r'"c","([^"]+)"', handshake)
        if not gsid_match or not sid_match:
            hs_status_match = re.search(r"^HTTP/\S+\s+(\d{3})\b", handshake, re.M)
            hs_status = hs_status_match.group(1) if hs_status_match else "502"
            if hs_status == "200":
                hs_status = "502"
            live_printer.finish()
            err_msg = i18n.tr(f"WebChannel 握手失败，响应摘要:\n{handshake[:500]}")
            print(err_msg, file=sys.stderr)
            if result_out is not None:
                result_out.update({
                    "failed": True,
                    "http_status": hs_status,
                    "summary": {"errors": [{"code": int(hs_status) if hs_status.isdigit() else 502, "message": err_msg}], "text": "", "thoughts": []},
                })
            return 1

        gsid = gsid_match.group(1).strip()
        sid = sid_match.group(1).strip()
        gsid_q = urllib.parse.quote(gsid, safe="")
        sid_q = urllib.parse.quote(sid, safe="")

        with tempfile.TemporaryDirectory(prefix="agx_wc_") as tmpdir:
            os.chmod(tmpdir, 0o700)
            wc_idle_to = max(1, int(args.timeout or _get_effective_stream_timeout()))
            wall_deadline = turn_t0 + max(float(wc_idle_to) * 4.0, float(MAX_STREAM_WALL_TIME))
            idle_deadline = time.monotonic() + float(wc_idle_to)
            sent_forward = False
            consecutive_empty_eof = 0
            cur_proc: subprocess.Popen[bytes] | None = None
            selector: Any = None
            try:
                for back_attempt in range(MAX_WEBCHANNEL_RECONNECTS):
                    if saw_terminal or timed_out or interrupted:
                        break
                    back_url = (
                        f"{endpoint}?gsessionid={gsid_q}&VER=8&RID=rpc&SID={sid_q}"
                        f"&AID={last_aid}&CI=0&TYPE=xmlhttp&%24httpHeaders={encoded_auth_hdrs}&t={back_attempt + 1}{authuser_qs}"
                    )
                    back_cfg = _build_curl_config(
                        url=back_url,
                        method="GET",
                        headers=base_headers,
                        connect_timeout=min(_get_effective_connect_timeout(), wc_idle_to),
                        max_time=max(wc_idle_to * 4, MAX_STREAM_WALL_TIME),
                    )
                    back_cfg_path = _write_temp_secret_bytes(Path(tmpdir), f"back_{back_attempt}.cfg", back_cfg.encode("utf-8"))
                    cur_proc = subprocess.Popen(
                        ["curl", "-sS", "-N", "-K", str(back_cfg_path)],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        bufsize=0,
                    )
                    if not sent_forward:
                        if interactive:
                            live_printer.on_tick()
                        time.sleep(0.35)

                        forward_url = (
                            f"{endpoint}?gsessionid={gsid_q}&VER=8&SID={sid_q}"
                            f"&RID={base_rid + 1}&AID={last_aid}&%24httpHeaders={encoded_auth_hdrs}&t=1{authuser_qs}"
                        )
                        post_body = (
                            "count=2&ofs=0"
                            f"&req0___data__={urllib.parse.quote(req0, safe='')}"
                            f"&req1___data__={urllib.parse.quote(req1, safe='')}"
                        )
                        if interactive:
                            live_printer.on_tick()
                        fwd_status, _, fwd_body = run_curl_request(
                            url=forward_url,
                            method="POST",
                            headers=form_headers,
                            body=post_body,
                            timeout=20,
                            with_meta=True,
                        )
                        if fwd_status and fwd_status != "200":
                            live_printer.finish()
                            err_msg = i18n.tr(f"WebChannel 上行消息发送失败 (HTTP {fwd_status}): {fwd_body[:300]}")
                            print(err_msg, file=sys.stderr)
                            if result_out is not None:
                                result_out.update({
                                    "failed": True,
                                    "http_status": fwd_status,
                                    "summary": {"errors": [{"code": int(fwd_status) if fwd_status.isdigit() else 502, "message": err_msg}], "text": "", "thoughts": []},
                                })
                            return 1
                        sent_forward = True
                        idle_deadline = time.monotonic() + float(wc_idle_to)

                    assert cur_proc.stdout is not None
                    fd = cur_proc.stdout.fileno()
                    selector = _pipe_selector(fd)
                    attempt_bytes = 0
                    utf8_decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
                    buf = ""

                    while True:
                        now_m = time.monotonic()
                        rem = min(idle_deadline, wall_deadline) - now_m
                        if rem <= 0:
                            if not saw_terminal:
                                timed_out = True
                            break
                        live_printer.on_tick()
                        sel_timeout = max(0.05, min(0.12 if live_printer.spinner_enabled else 0.5, rem))
                        events = selector.select(timeout=sel_timeout)
                        if not events:
                            if saw_terminal or cur_proc.poll() is not None:
                                break
                            continue

                        chunk = os.read(fd, 65536)
                        if not chunk:
                            break
                        attempt_bytes += len(chunk)
                        text_chunk = utf8_decoder.decode(chunk, final=False)
                        raw_chunks.append(text_chunk)
                        buf += text_chunk

                        frames, buf = parse_webchannel_frames(buf)
                        if _consume_frames(frames) and not saw_terminal:
                            idle_deadline = time.monotonic() + float(wc_idle_to)
                        if saw_terminal:
                            idle_deadline = min(idle_deadline, time.monotonic() + 0.35)

                    tail = utf8_decoder.decode(b"", final=True)
                    if tail:
                        raw_chunks.append(tail)
                        buf += tail
                    if buf.strip():
                        rem_frames, buf = parse_webchannel_frames(buf)
                        if _consume_frames(rem_frames) and not saw_terminal:
                            idle_deadline = time.monotonic() + float(wc_idle_to)

                    selector.close()
                    selector = None
                    if cur_proc.poll() is None:
                        cur_proc.terminate()
                        try:
                            cur_proc.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            cur_proc.kill()
                            cur_proc.wait(timeout=2)
                    for _p_stream in (cur_proc.stdout, cur_proc.stderr):
                        if _p_stream is not None:
                            try:
                                _p_stream.close()
                            except OSError:
                                pass
                    rc_back = cur_proc.returncode
                    cur_proc = None
                    if rc_back == 28 and not saw_terminal:
                        timed_out = True
                        break
                    if saw_terminal or timed_out:
                        break
                    if time.monotonic() >= min(idle_deadline, wall_deadline):
                        timed_out = True
                        break
                    if attempt_bytes > 0:
                        consecutive_empty_eof = 0
                    else:
                        consecutive_empty_eof += 1
                        if consecutive_empty_eof >= 2:
                            break
                        time.sleep(0.25)
            finally:
                if selector is not None:
                    selector.close()
                term_url = (
                    f"{endpoint}?gsessionid={gsid_q}&VER=8&SID={sid_q}"
                    f"&RID={base_rid + 2}&AID={last_aid}&TYPE=terminate&%24httpHeaders={encoded_auth_hdrs}&t=1{authuser_qs}"
                )
                try:
                    run_curl_request(
                        url=term_url,
                        method="POST",
                        headers=base_headers,
                        timeout=5,
                        with_meta=False,
                    )
                except Exception:
                    pass
                if cur_proc is not None and cur_proc.poll() is None:
                    cur_proc.terminate()
                    try:
                        cur_proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        cur_proc.kill()
                        cur_proc.wait(timeout=2)
                if cur_proc is not None:
                    for _p_stream in (cur_proc.stdout, cur_proc.stderr):
                        if _p_stream is not None:
                            try:
                                _p_stream.close()
                            except OSError:
                                pass
                    if cur_proc.returncode == 28 and not saw_terminal:
                        timed_out = True
    except KeyboardInterrupt:
        interrupted = True

    if interrupted:
        return _handle_turn_interrupt(live_printer, pal, result_out)

    live_printer.finish()

    if args.raw:
        print("".join(raw_chunks))
        return 0 if raw_chunks and not timed_out else 1

    return _finalize_chat_turn(
        interactive=interactive,
        thinking_mode=effective_thinking,
        result_out=result_out,
        args=args,
        state=state,
        prompt=prompt,
        meta=meta,
        collected_items=collected_items,
        live_printer=live_printer,
        pal=pal,
        markdown_mode=markdown_mode,
        timed_out=timed_out,
        turn_t0=turn_t0,
        channel_label="webchannel",
        raw_preview="".join(raw_chunks),
        webchannel_sid=sid,
        cookie_str=cookie_str,
        persist_conversation=persist_conversation,
    )


def _refresh_xsrf_threadsafe(
    cookie_str: str,
    rpc_prefix: str,
    stale_xsrf: str,
    state: dict[str, Any],
    timeout: int = 20,
) -> str:
    """并发安全地刷新 GraphQL XSRF 令牌（不覆盖用户现有会话坐标，支持多账号池独立槽位）。"""
    with _XSRF_LOCK:
        raw_sf = str(state.get("_state_file") or "").strip()
        target_sf = Path(raw_sf).expanduser() if raw_sf else STATE_FILE
        is_root = target_sf.resolve() == STATE_FILE.resolve()
        disk_state = load_state() if is_root else _read_state_file_raw(target_sf)
        disk_xsrf = str(disk_state.get("graphql_xsrf") or "")
        if disk_xsrf and disk_xsrf != stale_xsrf:
            state["graphql_xsrf"] = disk_xsrf
            return disk_xsrf
        _, new_xsrf = fetch_graphql_xsrf(cookie_str=cookie_str, rpc_prefix=rpc_prefix, timeout=timeout)
        if new_xsrf:
            state["graphql_xsrf"] = new_xsrf
            _persist_state_for_target(state, update_xsrf=new_xsrf, write_env_if_root=True)
        return new_xsrf


def _is_xsrf_400_frame(item: dict[str, Any]) -> bool:
    """判断单个解析后的 JSON 帧是否为 XSRF 失效错误帧（便于自动重试前不提前回调上层）。"""
    err = item.get("error")
    if not isinstance(err, dict):
        return False
    details = err.get("details")
    if isinstance(details, list):
        for detail in details:
            if isinstance(detail, dict) and detail.get("@type") == XSRF_ERROR_TYPE_URL:
                return True
    msg = str(err.get("message") or "")
    return bool(re.search(r"XsrfException|XSRF token", msg, re.I))


def _stream_http_raw_callback(
    url: str,
    headers: list[str],
    body: str,
    timeout: int,
    on_frame: Callable[[dict[str, Any], dict[str, Any]], None] | None = None,
    cancel_event: threading.Event | None = None,
    stall_timeout: float | None = None,
) -> tuple[str, str, list[dict[str, Any]], bool, str, bool]:
    """静默、可取消、滑动空闲看门狗驱动的方案 A HTTP 订阅流（活跃思考或流式输出期间自动续期）。"""
    marker = "\n__HTTP_STATUS__:"
    idle_timeout = max(1, int(timeout or _get_effective_stream_timeout()))
    eff_idle = min(float(idle_timeout), max(0.2, float(stall_timeout))) if stall_timeout is not None else float(idle_timeout)
    curl_max_time = max(idle_timeout * 4, MAX_STREAM_WALL_TIME)
    conn_to = min(_get_effective_connect_timeout(), idle_timeout)
    with tempfile.TemporaryDirectory(prefix="agx_stream_") as tmpdir:
        os.chmod(tmpdir, 0o700)
        tdir = Path(tmpdir)
        body_path = _write_temp_secret_bytes(tdir, "body.json", body.encode("utf-8"))
        cfg_text = _build_curl_config(
            url=url,
            method="POST",
            headers=headers,
            body_file=str(body_path),
            connect_timeout=conn_to,
            max_time=curl_max_time,
            write_out=f"{marker}%{{http_code}}",
        )
        cfg_path = _write_temp_secret_bytes(tdir, "curl.cfg", cfg_text.encode("utf-8"))

        proc = subprocess.Popen(
            ["curl", "-sS", "-N", "-K", str(cfg_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        assert proc.stdout is not None
        fd = proc.stdout.fileno()
        sel = _pipe_selector(fd)
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        parser = GraphQLArrayStreamParser()
        raw_chunks: list[str] = []
        items: list[dict[str, Any]] = []
        saw_terminal = False
        timed_out = False
        cancelled = False
        idle_deadline = time.monotonic() + eff_idle + (0.0 if stall_timeout is not None else 5.0)

        try:
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    cancelled = True
                    break
                rem = idle_deadline - time.monotonic()
                if rem <= 0:
                    timed_out = True
                    break
                sel_timeout = min(0.08, rem)
                events = sel.select(timeout=sel_timeout)
                if not events:
                    if proc.poll() is not None:
                        break
                    continue
                chunk = os.read(fd, 65536)
                if not chunk:
                    break
                idle_deadline = time.monotonic() + eff_idle
                text = decoder.decode(chunk, final=False)
                raw_chunks.append(text)
                for it in parser.push(text):
                    items.append(it)
                    snap = extract_frame_snapshot(it)
                    if snap.get("phase") in TERMINAL_PHASES:
                        saw_terminal = True
                    if on_frame is not None and not _is_xsrf_400_frame(it):
                        on_frame(snap, it)
                        if cancel_event is not None and cancel_event.is_set():
                            cancelled = True
                            break
                if cancelled:
                    break
            if not cancelled:
                tail = decoder.decode(b"", final=True)
                if tail:
                    raw_chunks.append(tail)
                    for it in parser.push(tail):
                        items.append(it)
                        snap = extract_frame_snapshot(it)
                        if snap.get("phase") in TERMINAL_PHASES:
                            saw_terminal = True
                        if on_frame is not None and not _is_xsrf_400_frame(it):
                            on_frame(snap, it)
        finally:
            sel.close()
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)

        stderr_text = proc.stderr.read().decode("utf-8", errors="replace").strip() if proc.stderr else ""
        if proc.returncode == 28 and not cancelled and not saw_terminal:
            timed_out = True

    full_raw = "".join(raw_chunks)
    http_status = ""
    body_text = full_raw
    if marker in full_raw:
        body_text, _, http_status = full_raw.rpartition(marker)
        http_status = http_status.strip()
    if not items and body_text and not cancelled:
        items = decode_json_stream_items(body_text)
        if on_frame is not None:
            for it in items:
                if not _is_xsrf_400_frame(it):
                    on_frame(extract_frame_snapshot(it), it)
    return http_status, body_text, items, timed_out, stderr_text, cancelled


def _has_auth_expiry_error(summary: dict[str, Any], http_status: str) -> bool:
    if http_status in ("401", "403"):
        return True
    for err in summary.get("errors") or []:
        if isinstance(err, dict):
            c = format_error_code(err)
            if c in ("1061", "7", "16", "401", "403", "UNAUTHENTICATED", "PERMISSION_DENIED"):
                return True
    return False


def stream_gemini_turn(
    prompt: str,
    state: dict[str, Any],
    cookie_str: str,
    *,
    model: str | None = None,
    mode_id: str | None = None,
    effort: str | None = None,
    transport: str | None = None,
    feature_mode: str | None = None,
    routing_variant_id: str | None = None,
    conversation_id: str = "",
    parent_request_id: str = "",
    parent_response_id: str = "",
    dm: bool = False,
    timeout: int | None = None,
    stall_timeout: float | None = None,
    allow_unauth: bool = False,
    persist_conversation: bool = True,
    attachments: list[dict[str, Any]] | None = None,
    on_frame: Callable[[dict[str, Any], dict[str, Any]], None] | None = None,
    on_event: Callable[[str, Any], None] | None = None,
    cancel_event: threading.Event | None = None,
    _chrome_retried: bool = False,
    _remy_fallback_retried: bool = False,
) -> dict[str, Any]:
    """统一、无 stdout 副作用、支持取消与并发的 BG3 流式核心引擎（供 TUI 与 Vertex AI 网关共用）。"""
    turn_t0 = time.monotonic()
    eff_stream_to = max(1, int(timeout or _get_effective_stream_timeout()))
    speed_tracker = StreamSpeedTracker(turn_t0)

    def _tracked_on_frame(snap: dict[str, Any], raw_ev: dict[str, Any]) -> None:
        speed_tracker.observe_snapshot(snap)
        if on_frame is not None:
            on_frame(snap, raw_ev)

    local_state = dict(state)
    defaults = get_effective_defaults(local_state)
    channel = resolve_effective_transport(transport, defaults, cookie_str)

    turn_args = argparse.Namespace(
        model=model,
        mode_id=mode_id,
        effort=effort,
        feature_mode=feature_mode,
        routing_variant_id=routing_variant_id,
        dm=bool(dm),
        cont=False,
        conversation_id=conversation_id or None,
        parent_request_id=parent_request_id or None,
        parent_response_id=parent_response_id or None,
    )
    turn_id = str(uuid.uuid4())
    req_obj, variables, meta = build_graphql_payloads(prompt, turn_id, turn_args, local_state, attachments=attachments)
    if on_event is not None:
        on_event("meta", meta)
    allow_auto_remy_fallback = bool(
        not _remy_fallback_retried
        and meta.get("feature_input") == "auto"
        and meta.get("feature_key") == "chat"
        and local_state.get("agent_supported", True)
    )

    bl = str(local_state.get("bl") or _get_effective_default_bl())
    rpc_prefix = normalize_rpc_prefix(str(local_state.get("rpc_prefix", DEFAULT_RPC_PREFIX)))
    eff_locale = _get_effective_locale(local_state)

    if channel == "http":
        body = json.dumps(
            {"querySignature": _get_effective_gql_signature(local_state), "variables": variables},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        gql_sub_url = build_rpc_endpoints(rpc_prefix)["gql_sub_url"]
        ext_525001261 = build_ext_525001261(
            bl=bl,
            locale=eff_locale,
            mode_category_num=meta["mode_cat_num"],
            thinking_level_num=meta["thinking_num"],
            mode_id=meta["mode_id"],
            routing_variant_id=meta["routing_variant_id"],
        )

        xsrf = str(local_state.get("graphql_xsrf") or "")
        if not xsrf and cookie_str and not allow_unauth:
            xsrf = _refresh_xsrf_threadsafe(cookie_str, rpc_prefix, "", local_state, timeout=20)
            if xsrf and on_event is not None:
                on_event("xsrf_refreshed", xsrf)

        def _build_headers(token: str) -> list[str]:
            eff_origin = _get_origin()
            hdrs = [
                f"Origin: {eff_origin}",
                f"Referer: {eff_origin}/",
                "Content-Type: application/json",
                "Accept: application/json",
                f"X-Framework-XSRF-Token: {token}",
                f"x-goog-ext-525001261-bin: {ext_525001261}",
            ]
            if cookie_str:
                hdrs.append(f"Cookie: {cookie_str}")
            return hdrs

        http_status, body_text, items, timed_out, stderr_text, cancelled = _stream_http_raw_callback(
            url=gql_sub_url,
            headers=_build_headers(xsrf),
            body=body,
            timeout=eff_stream_to,
            on_frame=_tracked_on_frame,
            cancel_event=cancel_event,
            stall_timeout=stall_timeout,
        )

        if not cancelled and _is_xsrf_400_error(http_status, body_text) and cookie_str:
            new_xsrf = _refresh_xsrf_threadsafe(cookie_str, rpc_prefix, xsrf, local_state, timeout=20)
            if new_xsrf:
                if on_event is not None:
                    on_event("xsrf_refreshed", new_xsrf)
                speed_tracker = StreamSpeedTracker(time.monotonic())
                http_status, body_text, items, timed_out, stderr_text, cancelled = _stream_http_raw_callback(
                    url=gql_sub_url,
                    headers=_build_headers(new_xsrf),
                    body=body,
                    timeout=eff_stream_to,
                    on_frame=_tracked_on_frame,
                    cancel_event=cancel_event,
                    stall_timeout=stall_timeout,
                )

        summary = summarize_graphql_items(items, local_state, persist_conversation=persist_conversation) if items else {}
        if summary and not cancelled:
            summary = _hydrate_summary_generated_images(summary, cookie_str, local_state)
        if summary and not cancelled:
            try:
                import interactive_support as _isup

                poll_budget = (
                    float(min(max(30, eff_stream_to), 600))
                    if (http_status == "200" and not timed_out)
                    else 0.0
                )
                summary = _isup.hydrate_summary_interactive_prompts(
                    summary,
                    local_state,
                    cookie_str,
                    persist_conversation=persist_conversation,
                    wait_for_completion_seconds=poll_budget,
                    cancel_event=cancel_event,
                    on_frame=_tracked_on_frame,
                )
            except Exception:  # noqa: BLE001
                pass
        if summary:
            speed_tracker.finalize_with_text(str(summary.get("text") or ""))
            summary["telemetry"] = speed_tracker.snapshot(finished=True)
        if persist_conversation and "last_conversation" in local_state:
            state["last_conversation"] = local_state["last_conversation"]
        if local_state.get("graphql_xsrf"):
            state["graphql_xsrf"] = local_state["graphql_xsrf"]

        elapsed = max(0.0, time.monotonic() - turn_t0)
        failed = bool(
            cancelled
            or timed_out
            or not items
            or summary_is_failure(summary, http_status=http_status)
        )
        # 若绑定了本地 Chrome 或 CDP Profile 且遇到 1061 会话轮换过期，自动无感刷新一次最新 Cookie 并重发
        if (
            failed
            and not cancelled
            and not timed_out
            and not _chrome_retried
            and not allow_unauth
            and not (summary.get("text") or "").strip()
            and _has_auth_expiry_error(summary, http_status)
        ):
            try:
                slot_cf = Path(str(local_state["_cookie_file"])).expanduser() if local_state.get("_cookie_file") else None
                slot_sf = Path(str(local_state["_state_file"])).expanduser() if local_state.get("_state_file") else None
                slot_prof = (
                    Path(str(local_state["_account_dir"])).expanduser() / "cdp-profile"
                    if local_state.get("_account_dir")
                    else None
                )
                refreshed_ok, new_ck, new_st = _try_auto_refresh_session(
                    local_state,
                    cookie_file=slot_cf,
                    state_file=slot_sf,
                    profile_dir=slot_prof,
                    expected_email=str(local_state.get("email") or "").strip(),
                )
                if refreshed_ok and new_ck:
                    state.update(new_st)
                    state["_refreshed_cookie"] = new_ck
                    if on_event is not None:
                        on_event("chrome_cookie_refreshed", True)
                    return stream_gemini_turn(
                        prompt,
                        state,
                        new_ck,
                        model=model,
                        mode_id=mode_id,
                        effort=effort,
                        transport=transport,
                        feature_mode=feature_mode,
                        routing_variant_id=routing_variant_id,
                        conversation_id=conversation_id,
                        parent_request_id=parent_request_id,
                        parent_response_id=parent_response_id,
                        dm=dm,
                        timeout=timeout,
                        stall_timeout=stall_timeout,
                        allow_unauth=allow_unauth,
                        persist_conversation=persist_conversation,
                        attachments=attachments,
                        on_frame=on_frame,
                        on_event=on_event,
                        cancel_event=cancel_event,
                        _chrome_retried=True,
                        _remy_fallback_retried=_remy_fallback_retried,
                    )
            except Exception:  # noqa: BLE001
                pass

        if (
            failed
            and allow_auto_remy_fallback
            and http_status == "200"
            and not timed_out
            and not cancelled
            and not (summary.get("text") or "").strip()
            and not summary.get("interactive_prompts")
            and not summary.get("errors")
        ):
            if on_event is not None:
                on_event("feature_mode_fallback", {"from": "chat", "to": "remy"})
            return stream_gemini_turn(
                prompt,
                state,
                cookie_str,
                model=model,
                mode_id=mode_id,
                effort=effort,
                transport=transport,
                feature_mode="remy",
                routing_variant_id=routing_variant_id,
                conversation_id=conversation_id,
                parent_request_id=parent_request_id,
                parent_response_id=parent_response_id,
                dm=dm,
                timeout=timeout,
                stall_timeout=stall_timeout,
                allow_unauth=allow_unauth,
                persist_conversation=persist_conversation,
                attachments=attachments,
                on_frame=on_frame,
                on_event=on_event,
                cancel_event=cancel_event,
                _chrome_retried=_chrome_retried,
                _remy_fallback_retried=True,
            )

        return {
            "ok": not failed,
            "http_status": http_status,
            "summary": summary,
            "telemetry": summary.get("telemetry") if isinstance(summary, dict) and summary.get("telemetry") else speed_tracker.snapshot(finished=True),
            "meta": meta,
            "elapsed": elapsed,
            "timed_out": timed_out,
            "stall_timed_out": bool(timed_out and stall_timeout is not None),
            "cancelled": cancelled,
            "stderr_text": stderr_text,
            "raw_preview": body_text[:600],
            "channel": "http",
        }

    # 方案 B：BG3 WebChannel v8 (/v1/executeGraphqlStream)
    cookies = cookie_to_dict(cookie_str)
    api_key = str(local_state.get("api_key") or DEFAULT_API_KEY)
    server_token = str(local_state.get("server_token") or "")
    authuser = str(local_state.get("authuser") or "0")
    pa_host = _get_effective_pa_host(local_state)
    endpoint = f"{pa_host}/v1/executeGraphqlStream"
    authuser_qs = f"&authuser={urllib.parse.quote(authuser, safe='')}" if authuser != "0" else ""

    ext_headers = build_ext_headers(
        bl=bl,
        turn_id=turn_id,
        locale=eff_locale,
        mode_category_num=meta["mode_cat_num"],
        thinking_level_num=meta["thinking_num"],
        mode_id=meta["mode_id"],
        routing_variant_id=meta["routing_variant_id"],
    )
    sapisid_auth = compute_sapisidhash(cookies) if cookies else ""

    auth_hdr_lines: list[str] = []
    if sapisid_auth:
        auth_hdr_lines.append(f"Authorization:{sapisid_auth}")
    auth_hdr_lines.extend([
        f"X-Goog-AuthUser:{authuser}",
        f"X-Goog-Api-Key:{api_key}",
        "X-Client-Protocol:webchannel",
    ])
    if server_token:
        auth_hdr_lines.append(f"X-Server-Token:{server_token}")

    init_hdr_lines = list(auth_hdr_lines)
    init_hdr_lines.append("X-WebChannel-Content-Type:application/json")
    for k, v in ext_headers.items():
        init_hdr_lines.append(f"{k}:{v}")

    encoded_auth_hdrs = urllib.parse.quote("".join(f"{line}\r\n" for line in auth_hdr_lines), safe="")
    encoded_init_hdrs = urllib.parse.quote("".join(f"{line}\r\n" for line in init_hdr_lines), safe="")

    client_metadata: dict[str, Any] = {
        "locale": eff_locale,
        "requestSource": "SOURCE_UNSPECIFIED",
        "turnId": turn_id,
    }
    if meta["mode_id"]:
        client_metadata["modeId"] = meta["mode_id"]

    req0 = json.dumps(
        {
            "sessionRequest": {
                "initialRequest": {
                    "clientSessionTimeUsec": "0",
                    "clientMetadata": client_metadata,
                    "sessionStart": {
                        "bard": {
                            "requestTemplate": req_obj,
                            "interactionMode": "BARD_INTERACTION_MODE_CLASSIC",
                        }
                    },
                }
            }
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    req1 = json.dumps(
        {
            "start": {
                "subscriptionId": "1",
                "persistedQueryId": _get_effective_gql_signature(local_state),
                "operationName": _get_effective_gql_operation(),
                "variablesJson": json.dumps(variables, ensure_ascii=False, separators=(",", ":")),
            }
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )

    base_rid = random.randint(10000, 89999)
    handshake_url = (
        f"{endpoint}?VER=8&RID={base_rid}&CVER=22&X-HTTP-Session-Id=gsessionid"
        f"&%24httpHeaders={encoded_init_hdrs}&t=1{authuser_qs}"
    )
    eff_origin = _get_origin()
    base_headers = [f"Origin: {eff_origin}", f"Referer: {eff_origin}/"]
    if cookie_str:
        base_headers.append(f"Cookie: {cookie_str}")
    form_headers = base_headers + ["Content-Type: application/x-www-form-urlencoded"]

    def _retry_wc_after_auth_refresh() -> dict[str, Any] | None:
        if _chrome_retried or allow_unauth or (cancel_event is not None and cancel_event.is_set()):
            return None
        try:
            slot_cf = Path(str(local_state["_cookie_file"])).expanduser() if local_state.get("_cookie_file") else None
            slot_sf = Path(str(local_state["_state_file"])).expanduser() if local_state.get("_state_file") else None
            slot_prof = (
                Path(str(local_state["_account_dir"])).expanduser() / "cdp-profile"
                if local_state.get("_account_dir")
                else None
            )
            refreshed_ok, new_ck, new_st = _try_auto_refresh_session(
                local_state,
                cookie_file=slot_cf,
                state_file=slot_sf,
                profile_dir=slot_prof,
                expected_email=str(local_state.get("email") or "").strip(),
            )
            if refreshed_ok and new_ck:
                state.update(new_st)
                state["_refreshed_cookie"] = new_ck
                if on_event is not None:
                    on_event("chrome_cookie_refreshed", True)
                return stream_gemini_turn(
                    prompt,
                    state,
                    new_ck,
                    model=model,
                    mode_id=mode_id,
                    effort=effort,
                    transport=transport,
                    feature_mode=feature_mode,
                    routing_variant_id=routing_variant_id,
                    conversation_id=conversation_id,
                    parent_request_id=parent_request_id,
                    parent_response_id=parent_response_id,
                    dm=dm,
                    timeout=timeout,
                    stall_timeout=stall_timeout,
                    allow_unauth=allow_unauth,
                    persist_conversation=persist_conversation,
                    attachments=attachments,
                    on_frame=on_frame,
                    on_event=on_event,
                    cancel_event=cancel_event,
                    _chrome_retried=True,
                    _remy_fallback_retried=_remy_fallback_retried,
                )
        except Exception:  # noqa: BLE001
            return None
        return None

    collected_items: list[dict[str, Any]] = []
    raw_chunks: list[str] = []
    saw_terminal = False
    timed_out = False
    cancelled = False
    last_aid = 0
    stderr_text = ""

    def _consume_frames(frames: list[Any]) -> bool:
        nonlocal last_aid, saw_terminal, cancelled
        got_business_event = False
        for frame in frames:
            if not isinstance(frame, list):
                continue
            for entry in frame:
                if not (isinstance(entry, list) and len(entry) >= 2):
                    continue
                if isinstance(entry[0], int) and entry[0] > last_aid:
                    last_aid = entry[0]
                payload = entry[1]
                if not isinstance(payload, list):
                    continue
                for msg in payload:
                    if not isinstance(msg, dict):
                        continue
                    if "complete" in msg:
                        saw_terminal = True
                        got_business_event = True
                    sess_resp = msg.get("sessionResponse")
                    if isinstance(sess_resp, dict) and (
                        sess_resp.get("disconnectConfirmed") is not None
                        or sess_resp.get("reconnect") is not None
                    ):
                        saw_terminal = True
                        got_business_event = True
                    event = msg.get("event")
                    if isinstance(event, dict) and isinstance(event.get("payloadJson"), str):
                        try:
                            parsed_ev = json.loads(event["payloadJson"])
                        except json.JSONDecodeError:
                            continue
                        if isinstance(parsed_ev, dict):
                            got_business_event = True
                            collected_items.append(parsed_ev)
                            snap_ev = extract_frame_snapshot(parsed_ev)
                            speed_tracker.observe_snapshot(snap_ev)
                            if on_frame is not None:
                                on_frame(snap_ev, parsed_ev)
                                if cancel_event is not None and cancel_event.is_set():
                                    cancelled = True
                                    return got_business_event
                            if parsed_ev.get("errors") or parsed_ev.get("error"):
                                saw_terminal = True
                            ev_data = parsed_ev.get("data")
                            gen = ev_data.get("generate") if isinstance(ev_data, dict) else None
                            if isinstance(gen, dict) and gen.get("phase") in TERMINAL_PHASES:
                                saw_terminal = True
        return got_business_event

    try:
        _, _, handshake = run_curl_request(
            url=handshake_url,
            method="POST",
            headers=form_headers,
            body="count=0",
            include_headers=True,
            timeout=20,
            with_meta=False,
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "http_status": "502",
            "summary": {},
            "meta": meta,
            "elapsed": max(0.0, time.monotonic() - turn_t0),
            "timed_out": False,
            "cancelled": False,
            "stderr_text": i18n.tr(f"WebChannel 握手网络异常: {exc}"),
            "raw_preview": str(exc)[:600],
            "channel": "webchannel",
        }
    gsid_match = re.search(r"^x-http-session-id:\s*([^\r\n]+)", handshake, re.I | re.M)
    sid_match = re.search(r'"c","([^"]+)"', handshake)
    if not gsid_match or not sid_match:
        hs_status_match = re.search(r"^HTTP/\S+\s+(\d{3})\b", handshake, re.M)
        hs_status = hs_status_match.group(1) if hs_status_match else "502"
        if hs_status == "200":
            hs_status = "502"
        if hs_status in ("401", "403"):
            retried_res = _retry_wc_after_auth_refresh()
            if retried_res is not None:
                return retried_res
        return {
            "ok": False,
            "http_status": hs_status,
            "summary": {},
            "meta": meta,
            "elapsed": max(0.0, time.monotonic() - turn_t0),
            "timed_out": False,
            "cancelled": False,
            "stderr_text": i18n.tr(f"WebChannel 握手失败: {handshake[:300]}"),
            "raw_preview": handshake[:600],
            "channel": "webchannel",
        }

    gsid = gsid_match.group(1).strip()
    sid = sid_match.group(1).strip()
    gsid_q = urllib.parse.quote(gsid, safe="")
    sid_q = urllib.parse.quote(sid, safe="")

    with tempfile.TemporaryDirectory(prefix="agx_wc_stream_") as tmpdir:
        os.chmod(tmpdir, 0o700)
        wc_idle_to = eff_stream_to
        eff_wc_idle = min(float(wc_idle_to), max(0.2, float(stall_timeout))) if stall_timeout is not None else float(wc_idle_to)
        wall_deadline = turn_t0 + max(float(wc_idle_to) * 4.0, float(MAX_STREAM_WALL_TIME))
        idle_deadline = time.monotonic() + eff_wc_idle
        sent_forward = False
        consecutive_empty_eof = 0
        cur_proc: subprocess.Popen[bytes] | None = None
        selector: Any = None
        try:
            for back_attempt in range(MAX_WEBCHANNEL_RECONNECTS):
                if saw_terminal or cancelled or timed_out:
                    break
                back_url = (
                    f"{endpoint}?gsessionid={gsid_q}&VER=8&RID=rpc&SID={sid_q}"
                    f"&AID={last_aid}&CI=0&TYPE=xmlhttp&%24httpHeaders={encoded_auth_hdrs}&t={back_attempt + 1}{authuser_qs}"
                )
                back_cfg = _build_curl_config(
                    url=back_url,
                    method="GET",
                    headers=base_headers,
                    connect_timeout=min(_get_effective_connect_timeout(), wc_idle_to),
                    max_time=max(wc_idle_to * 4, MAX_STREAM_WALL_TIME),
                )
                back_cfg_path = _write_temp_secret_bytes(Path(tmpdir), f"back_{back_attempt}.cfg", back_cfg.encode("utf-8"))
                cur_proc = subprocess.Popen(
                    ["curl", "-sS", "-N", "-K", str(back_cfg_path)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    bufsize=0,
                )
                if not sent_forward:
                    if cancel_event is not None:
                        cancel_event.wait(0.15)
                    else:
                        time.sleep(0.15)
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled = True
                        break
                    forward_url = (
                        f"{endpoint}?gsessionid={gsid_q}&VER=8&SID={sid_q}"
                        f"&RID={base_rid + 1}&AID={last_aid}&%24httpHeaders={encoded_auth_hdrs}&t=1{authuser_qs}"
                    )
                    post_body = (
                        "count=2&ofs=0"
                        f"&req0___data__={urllib.parse.quote(req0, safe='')}"
                        f"&req1___data__={urllib.parse.quote(req1, safe='')}"
                    )
                    try:
                        fwd_status, _, fwd_body = run_curl_request(
                            url=forward_url,
                            method="POST",
                            headers=form_headers,
                            body=post_body,
                            timeout=20,
                            with_meta=True,
                        )
                    except Exception as exc:  # noqa: BLE001
                        return {
                            "ok": False,
                            "http_status": "502",
                            "summary": {},
                            "meta": meta,
                            "elapsed": max(0.0, time.monotonic() - turn_t0),
                            "timed_out": False,
                            "cancelled": False,
                            "stderr_text": i18n.tr(f"WebChannel 上行发送异常: {exc}"),
                            "raw_preview": str(exc)[:600],
                            "channel": "webchannel",
                        }
                    if fwd_status and fwd_status != "200":
                        if fwd_status in ("401", "403"):
                            retried_res = _retry_wc_after_auth_refresh()
                            if retried_res is not None:
                                return retried_res
                        return {
                            "ok": False,
                            "http_status": fwd_status,
                            "summary": {},
                            "meta": meta,
                            "elapsed": max(0.0, time.monotonic() - turn_t0),
                            "timed_out": False,
                            "cancelled": False,
                            "stderr_text": i18n.tr(f"WebChannel 上行发送失败 (HTTP {fwd_status}): {fwd_body[:300]}"),
                            "raw_preview": fwd_body[:600],
                            "channel": "webchannel",
                        }
                    sent_forward = True
                    idle_deadline = time.monotonic() + eff_wc_idle

                assert cur_proc.stdout is not None
                fd = cur_proc.stdout.fileno()
                selector = _pipe_selector(fd)
                attempt_bytes = 0
                utf8_decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
                buf = ""

                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled = True
                        break
                    rem = min(idle_deadline, wall_deadline) - time.monotonic()
                    if rem <= 0:
                        if not saw_terminal:
                            timed_out = True
                        break
                    events = selector.select(timeout=max(0.05, min(0.08, rem)))
                    if not events:
                        if saw_terminal or cur_proc.poll() is not None:
                            break
                        continue
                    chunk = os.read(fd, 65536)
                    if not chunk:
                        break
                    attempt_bytes += len(chunk)
                    text_chunk = utf8_decoder.decode(chunk, final=False)
                    raw_chunks.append(text_chunk)
                    buf += text_chunk
                    frames, buf = parse_webchannel_frames(buf)
                    if _consume_frames(frames) and not saw_terminal:
                        idle_deadline = time.monotonic() + eff_wc_idle
                    if cancelled:
                        break
                    if saw_terminal:
                        idle_deadline = min(idle_deadline, time.monotonic() + 0.35)

                if not cancelled:
                    tail = utf8_decoder.decode(b"", final=True)
                    if tail:
                        raw_chunks.append(tail)
                        buf += tail
                    if buf.strip():
                        rem_frames, buf = parse_webchannel_frames(buf)
                        if _consume_frames(rem_frames) and not saw_terminal:
                            idle_deadline = time.monotonic() + eff_wc_idle

                selector.close()
                selector = None
                if cur_proc.poll() is None:
                    cur_proc.terminate()
                    try:
                        cur_proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        cur_proc.kill()
                        cur_proc.wait(timeout=2)
                if cur_proc.stdout is not None:
                    try:
                        cur_proc.stdout.close()
                    except OSError:
                        pass
                if cur_proc.stderr is not None:
                    try:
                        err_part = cur_proc.stderr.read().decode("utf-8", errors="replace").strip()
                        if err_part:
                            stderr_text = err_part
                    finally:
                        try:
                            cur_proc.stderr.close()
                        except OSError:
                            pass
                rc_back = cur_proc.returncode
                cur_proc = None
                if rc_back == 28 and not saw_terminal and not cancelled:
                    timed_out = True
                    break
                if saw_terminal or cancelled or timed_out:
                    break
                if time.monotonic() >= min(idle_deadline, wall_deadline):
                    timed_out = True
                    break
                if attempt_bytes > 0:
                    consecutive_empty_eof = 0
                else:
                    consecutive_empty_eof += 1
                    if consecutive_empty_eof >= 2:
                        break
                    if cancel_event is not None:
                        if cancel_event.wait(0.25):
                            cancelled = True
                            break
                    else:
                        time.sleep(0.25)
        finally:
            if selector is not None:
                selector.close()
            term_url = (
                f"{endpoint}?gsessionid={gsid_q}&VER=8&SID={sid_q}"
                f"&RID={base_rid + 2}&AID={last_aid}&TYPE=terminate&%24httpHeaders={encoded_auth_hdrs}&t=1{authuser_qs}"
            )
            try:
                run_curl_request(url=term_url, method="POST", headers=base_headers, timeout=5, with_meta=False)
            except Exception:
                pass
            if cur_proc is not None:
                if cur_proc.poll() is None:
                    cur_proc.terminate()
                    try:
                        cur_proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        cur_proc.kill()
                        cur_proc.wait(timeout=2)
                if cur_proc.stdout is not None:
                    try:
                        cur_proc.stdout.close()
                    except OSError:
                        pass
                if cur_proc.stderr is not None:
                    try:
                        err_part = cur_proc.stderr.read().decode("utf-8", errors="replace").strip()
                        if err_part:
                            stderr_text = err_part
                    finally:
                        try:
                            cur_proc.stderr.close()
                        except OSError:
                            pass
                if cur_proc.returncode == 28 and not saw_terminal and not cancelled:
                    timed_out = True

    summary = summarize_graphql_items(collected_items, local_state, persist_conversation=persist_conversation) if collected_items else {}
    if summary and not cancelled:
        summary = _hydrate_summary_generated_images(summary, cookie_str, local_state)
    if summary and not cancelled:
        try:
            import interactive_support as _isup

            poll_budget = (
                float(min(max(30, eff_stream_to), 600))
                if (collected_items and not timed_out)
                else 0.0
            )
            summary = _isup.hydrate_summary_interactive_prompts(
                summary,
                local_state,
                cookie_str,
                persist_conversation=persist_conversation,
                wait_for_completion_seconds=poll_budget,
                cancel_event=cancel_event,
                on_frame=_tracked_on_frame,
            )
        except Exception:  # noqa: BLE001
            pass
    if summary and not saw_terminal and not cancelled and not (summary.get("text") or "").strip() and not summary.get("interactive_prompts") and not any(isinstance(im, dict) and (im.get("path") or im.get("bytes")) for im in (summary.get("generated_images") or [])):
        summary["incomplete_stream"] = True
    if summary:
        speed_tracker.finalize_with_text(str(summary.get("text") or ""))
        summary["telemetry"] = speed_tracker.snapshot(finished=True)
    if persist_conversation and "last_conversation" in local_state:
        state["last_conversation"] = local_state["last_conversation"]
    elapsed = max(0.0, time.monotonic() - turn_t0)
    failed = bool(cancelled or timed_out or not collected_items or summary_is_failure(summary))
    if (
        failed
        and not cancelled
        and not timed_out
        and not (summary.get("text") or "").strip()
        and _has_auth_expiry_error(summary, "200" if collected_items else "")
    ):
        retried_res = _retry_wc_after_auth_refresh()
        if retried_res is not None:
            return retried_res
    if (
        failed
        and allow_auto_remy_fallback
        and not timed_out
        and not cancelled
        and not (summary.get("text") or "").strip()
        and not summary.get("interactive_prompts")
        and not summary.get("errors")
    ):
        if on_event is not None:
            on_event("feature_mode_fallback", {"from": "chat", "to": "remy"})
        return stream_gemini_turn(
            prompt,
            state,
            cookie_str,
            model=model,
            mode_id=mode_id,
            effort=effort,
            transport=transport,
            feature_mode="remy",
            routing_variant_id=routing_variant_id,
            conversation_id=conversation_id,
            parent_request_id=parent_request_id,
            parent_response_id=parent_response_id,
            dm=dm,
            timeout=timeout,
            stall_timeout=stall_timeout,
            allow_unauth=allow_unauth,
            persist_conversation=persist_conversation,
            attachments=attachments,
            on_frame=on_frame,
            on_event=on_event,
            cancel_event=cancel_event,
            _chrome_retried=_chrome_retried,
            _remy_fallback_retried=True,
        )
    return {
        "ok": not failed,
        "http_status": "200" if collected_items else "",
        "summary": summary,
        "telemetry": summary.get("telemetry") if isinstance(summary, dict) and summary.get("telemetry") else speed_tracker.snapshot(finished=True),
        "meta": meta,
        "elapsed": elapsed,
        "timed_out": timed_out,
        "stall_timed_out": bool(timed_out and stall_timeout is not None),
        "cancelled": cancelled,
        "stderr_text": stderr_text,
        "raw_preview": "".join(raw_chunks)[:600],
        "channel": "webchannel",
    }


def _describe_pool_selection_error(requested_model: str, mode_id: str, preferred_account: str) -> str:
    import account_pool as _ap

    pref = str(preferred_account or "").strip()
    if pref:
        cfg = _ap.load_pool_config()
        entry = next((a for a in (cfg.get("accounts") or []) if a["name"] == pref), None)
        if entry is None:
            return i18n.tr(f"账号池中不存在槽位 '{pref}'（运行 `agx account list` 查看已注册账号）。")
        if not entry.get("enabled", True):
            return i18n.tr(f"账号槽位 '{pref}' 当前已停用（运行 `agx account enable {pref}` 恢复）。")
        return i18n.tr(f"账号槽位 '{pref}' 当前订阅不支持所请求的模型 '{requested_model or mode_id}'。")
    unsat = _ap.describe_unsatisfied_model_accounts(requested_model, mode_id)
    if unsat:
        summary_s = ", ".join(f"{u['name']}({u['tier_badge']})" for u in unsat)
        return i18n.tr(f"账号池中没有支持模型 '{requested_model or mode_id}' 的已启用账号（已过滤: {summary_s}）。")
    return i18n.tr("账号池中当前没有可用的已启用账号。")


def stream_gemini_turn_pooled(
    prompt: str,
    state: dict[str, Any],
    cookie_str: str,
    *,
    preferred_account: str = "",
    media_items: list[dict[str, Any]] | None = None,
    attachments: list[dict[str, Any]] | None = None,
    model: str | None = None,
    mode_id: str | None = None,
    effort: str | None = None,
    transport: str | None = None,
    feature_mode: str | None = None,
    routing_variant_id: str | None = None,
    conversation_id: str = "",
    parent_request_id: str = "",
    parent_response_id: str = "",
    dm: bool = False,
    timeout: int | None = None,
    stall_timeout: float | None = None,
    allow_unauth: bool = False,
    persist_conversation: bool = True,
    on_frame: Callable[[dict[str, Any], dict[str, Any]], None] | None = None,
    on_event: Callable[[str, Any], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any]:
    """多账号池感知的流式对话封装：按模型能力选路，未输出正文前遇 429/401/403/5xx 自动切换备用槽位并重传 Scotty 媒体。"""
    import account_pool as _ap

    pref = str(preferred_account or "").strip()
    if not _ap.has_pool_accounts() and not pref:
        eff_attachments = attachments
        if media_items and not eff_attachments:
            eff_attachments = upload_media_attachments(media_items, state, cookie_str)
            if state.get("_refreshed_cookie"):
                cookie_str = str(state["_refreshed_cookie"])
        return stream_gemini_turn(
            prompt,
            state,
            cookie_str,
            model=model,
            mode_id=mode_id,
            effort=effort,
            transport=transport,
            feature_mode=feature_mode,
            routing_variant_id=routing_variant_id,
            conversation_id=conversation_id,
            parent_request_id=parent_request_id,
            parent_response_id=parent_response_id,
            dm=dm,
            timeout=timeout,
            stall_timeout=stall_timeout,
            allow_unauth=allow_unauth,
            persist_conversation=persist_conversation,
            attachments=eff_attachments or None,
            on_frame=on_frame,
            on_event=on_event,
            cancel_event=cancel_event,
        )

    defaults = get_effective_defaults(state)
    req_model = str(model if model is not None else defaults["model"]).strip()
    req_mode_id = str(mode_id if mode_id is not None else ("" if model is not None else defaults["mode_id"])).strip()

    candidates = _ap.select_candidate_slots(
        requested_model=req_model,
        mode_id=req_mode_id,
        preferred_account=pref,
    )
    if not candidates:
        msg = _describe_pool_selection_error(req_model, req_mode_id, pref)
        return {
            "ok": False,
            "http_status": "400",
            "summary": {"errors": [{"code": 400, "message": msg}], "text": "", "thoughts": []},
            "telemetry": {},
            "meta": {},
            "elapsed": 0.0,
            "timed_out": False,
            "stall_timed_out": False,
            "cancelled": False,
            "stderr_text": msg,
            "raw_preview": msg,
            "channel": transport or defaults.get("mode") or "webchannel",
        }

    last_res: dict[str, Any] = {}
    for idx, slot in enumerate(candidates):
        has_next = (idx + 1) < len(candidates)
        slot_state = _decorate_slot_state(slot)
        slot_cookie = slot.cookie_str
        eff_persist = bool(persist_conversation and idx == 0)

        slot_attachments: list[dict[str, Any]] | None = None
        if media_items:
            try:
                slot_attachments = upload_media_attachments(media_items, slot_state, slot_cookie)
                if slot_state.get("_refreshed_cookie"):
                    slot_cookie = str(slot_state["_refreshed_cookie"])
            except ScottyUploadError as exc:
                can_fo, reason = _ap.classify_failover_error(scotty_status=exc.status_code)
                if can_fo:
                    _ap.record_account_failure(slot.name, reason)
                    if has_next:
                        if on_event is not None:
                            on_event(
                                "account_failover",
                                {"from": slot.name, "to": candidates[idx + 1].name, "reason": reason},
                            )
                        continue
                raise
        elif idx == 0 and attachments:
            slot_attachments = attachments

        emitted_visible_text = False

        def _wrapped_on_frame(snap: dict[str, Any], raw_ev: dict[str, Any]) -> None:
            nonlocal emitted_visible_text
            if (snap.get("text") or "").strip():
                emitted_visible_text = True
            if on_frame is not None:
                on_frame(snap, raw_ev)

        eff_conv = "" if idx > 0 else conversation_id
        eff_preq = "" if idx > 0 else parent_request_id
        eff_presp = "" if idx > 0 else parent_response_id

        res = stream_gemini_turn(
            prompt,
            slot_state,
            slot_cookie,
            model=model,
            mode_id=mode_id,
            effort=effort,
            transport=transport,
            feature_mode=feature_mode,
            routing_variant_id=routing_variant_id,
            conversation_id=eff_conv,
            parent_request_id=eff_preq,
            parent_response_id=eff_presp,
            dm=dm,
            timeout=timeout,
            stall_timeout=stall_timeout,
            allow_unauth=allow_unauth,
            persist_conversation=eff_persist,
            attachments=slot_attachments or None,
            on_frame=_wrapped_on_frame if on_frame is not None else None,
            on_event=on_event,
            cancel_event=cancel_event,
        )
        res["account_name"] = slot.name
        res["failover_count"] = idx
        last_res = res

        summary = res.get("summary") or {}
        refreshed_ck = str(slot_state.get("_refreshed_cookie") or "").strip() or None
        if res.get("ok") and not summary_is_failure(summary, str(res.get("http_status") or "")):
            _ap.record_account_success(slot.name)
            _ap.save_slot_runtime_state(
                slot,
                slot_state,
                cookie_str=refreshed_ck,
                persist_conversation=eff_persist,
            )
            if idx == 0:
                if eff_persist and "last_conversation" in slot_state:
                    state["last_conversation"] = slot_state["last_conversation"]
                if slot_state.get("graphql_xsrf"):
                    state["graphql_xsrf"] = slot_state["graphql_xsrf"]
                if refreshed_ck:
                    state["_refreshed_cookie"] = refreshed_ck
            return res

        can_fo, reason = _ap.classify_failover_error(result=res)
        if can_fo:
            _ap.record_account_failure(slot.name, reason)
            if has_next and not emitted_visible_text and not str(summary.get("text") or "").strip():
                if on_event is not None:
                    on_event(
                        "account_failover",
                        {"from": slot.name, "to": candidates[idx + 1].name, "reason": reason},
                    )
                continue
        return res

    return last_res


def _has_system_clipboard() -> bool:
    """检测当前平台是否具备可用的系统剪贴板读取工具（macOS / Windows / Linux）。"""
    if sys.platform == "darwin":
        return shutil.which("pbpaste") is not None
    if sys.platform == "win32":
        return shutil.which("powershell") is not None or shutil.which("pwsh") is not None
    return shutil.which("wl-paste") is not None or shutil.which("xclip") is not None


def read_macos_clipboard() -> str:
    """读取系统剪贴板内容（兼容 macOS pbpaste、Windows Get-Clipboard 与 Linux wl-paste/xclip）。"""
    if sys.platform == "darwin":
        env = dict(os.environ)
        env.setdefault("LANG", "en_US.UTF-8")
        env.setdefault("LC_CTYPE", "en_US.UTF-8")
        try:
            proc = subprocess.run(
                ["pbpaste"],
                capture_output=True,
                env=env,
                timeout=4,
                check=False,
            )
            if proc.returncode == 0:
                return proc.stdout.decode("utf-8", errors="replace")
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return ""

    if sys.platform == "win32":
        ps_bin = "powershell" if shutil.which("powershell") else (shutil.which("pwsh") or "powershell")
        try:
            proc = subprocess.run(
                [ps_bin, "-NoProfile", "-NonInteractive", "-Command", "Get-Clipboard"],
                capture_output=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0:
                return proc.stdout.decode("utf-8", errors="replace")
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return ""

    if shutil.which("wl-paste"):
        try:
            proc = subprocess.run(
                ["wl-paste", "--no-newline"],
                capture_output=True,
                timeout=4,
                check=False,
            )
            if proc.returncode == 0:
                return proc.stdout.decode("utf-8", errors="replace")
        except (OSError, subprocess.TimeoutExpired):
            pass
    if shutil.which("xclip"):
        try:
            proc = subprocess.run(
                ["xclip", "-o", "-selection", "clipboard"],
                capture_output=True,
                timeout=4,
                check=False,
            )
            if proc.returncode == 0:
                return proc.stdout.decode("utf-8", errors="replace")
        except (OSError, subprocess.TimeoutExpired):
            pass
    return ""


def write_macos_clipboard(text: str) -> bool:
    """将文本写入系统剪贴板（兼容 macOS pbcopy、Windows Set-Clipboard/clip 与 Linux wl-copy/xclip）。"""
    data = text.encode("utf-8")
    if sys.platform == "darwin":
        env = dict(os.environ)
        env.setdefault("LANG", "en_US.UTF-8")
        env.setdefault("LC_CTYPE", "en_US.UTF-8")
        try:
            proc = subprocess.run(
                ["pbcopy"],
                input=data,
                capture_output=True,
                env=env,
                timeout=4,
                check=False,
            )
            return proc.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    if sys.platform == "win32":
        ps_bin = shutil.which("powershell") or shutil.which("pwsh")
        if ps_bin:
            try:
                proc = subprocess.run(
                    [ps_bin, "-NoProfile", "-NonInteractive", "-Command", "$input | Set-Clipboard"],
                    input=data,
                    capture_output=True,
                    timeout=5,
                    check=False,
                )
                if proc.returncode == 0:
                    return True
            except (OSError, subprocess.TimeoutExpired):
                pass
        if shutil.which("clip"):
            try:
                proc = subprocess.run(["clip"], input=data, capture_output=True, timeout=4, check=False)
                return proc.returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                return False
        return False

    if shutil.which("wl-copy"):
        try:
            proc = subprocess.run(["wl-copy"], input=data, capture_output=True, timeout=4, check=False)
            if proc.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            pass
    if shutil.which("xclip"):
        try:
            proc = subprocess.run(
                ["xclip", "-selection", "clipboard"],
                input=data,
                capture_output=True,
                timeout=4,
                check=False,
            )
            return proc.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
    return False


def diagnose_cookie_failure(raw: str) -> str:
    """针对解析失败生成无敏感值泄露的精准排障提示。"""
    stripped = raw.strip()
    if not stripped:
        return i18n.tr("剪贴板为空，请先去浏览器 gemini.google.com 的 Network 面板右键请求选择 Copy -> Copy as cURL。")
    curl_stripped = re.sub(r"^\s*[$%#>]\s+(?=curl\b)", "", stripped, flags=re.I)
    if re.search(r"^\s*curl\b", curl_stripped, re.I):
        host_match = re.search(r"(https?://[A-Za-z0-9.-]+(?::\d+)?)", curl_stripped, re.I)
        host_desc = host_match.group(1) if host_match else i18n.tr("目标站点")
        return i18n.tr(
            f"检测到发往 {host_desc} 的 cURL 命令，但其中未包含 Cookie（`-b` 或 `-H 'cookie:'`）。"
            "请改选发往 gemini.google.com 的主页面或接口请求再点 Copy -> Copy as cURL。"
        )
    if "fetch(" in stripped:
        return i18n.tr(
            "检测到浏览器 Copy as fetch 代码，Chrome 的 Copy as fetch 默认不包含 Cookie"
            "（只有 credentials: include）。请改选 Copy -> Copy as cURL 或 Copy as fetch (Node.js)。"
        )
    if re.match(r"^(?:agx|agx)\b", stripped, re.I) or (len(stripped) <= 100 and "=" not in stripped):
        preview = stripped if len(stripped) <= 60 else stripped[:57] + "..."
        return i18n.tr(
            f"当前输入内容是 {preview!r}（不是 Cookie）。"
            "这通常是因为刚复制了终端命令覆盖了剪贴板；若处于监听模式，请保持终端不要关，切回浏览器重新右键点 Copy -> Copy as cURL。"
        )
    line_count = len(stripped.splitlines())
    return i18n.tr(
        f"未能从输入中解析出有效 Google 登录 Cookie（共 {len(stripped)} 字符 / {line_count} 行）。"
        "请确认在已登录的 gemini.google.com 页面打开开发者工具 Network 面板，"
        "选中发往 gemini.google.com 的请求，右键 Copy -> Copy as cURL。"
    )


def read_raw_cookie_source(args: argparse.Namespace, allow_clipboard: bool) -> str | None:
    """按参数或系统剪贴板读取原始 Cookie/cURL 输入。"""
    if args.file:
        return Path(args.file).expanduser().read_text(encoding="utf-8")
    if args.from_stdin:
        return sys.stdin.read()
    if args.cookie_text:
        return args.cookie_text
    if not sys.stdin.isatty():
        return sys.stdin.read()
    if allow_clipboard and _has_system_clipboard():
        return read_macos_clipboard()
    print(i18n.tr("请提供 Cookie 字符串、--file PATH 或 --from-stdin。"), file=sys.stderr)
    return None


def save_cookie_and_report(raw: str, allow_non_google: bool = False) -> bool:
    """清洗并校验后落盘 cookie.txt (0600)，不合法时不破坏现有 cookie.txt。"""
    normalized = parse_cookie_input(raw)
    if not normalized:
        print(diagnose_cookie_failure(raw), file=sys.stderr)
        return False

    cookies = cookie_to_dict(normalized)
    if not allow_non_google and not has_google_session_cookie(normalized):
        keys_preview = ", ".join(list(cookies.keys())[:6])
        print(
            i18n.tr(
                f"仅解析到非 Google 登录字段 ({keys_preview})，缺少 __Secure-1PSID / SAPISID 等核心会话 Cookie，"
                "已保护原 cookie.txt 不被覆盖。请确认从已登录的 gemini.google.com 请求执行 Copy as cURL。"
            ),
            file=sys.stderr,
        )
        return False

    write_secret_file(COOKIE_FILE, normalized + "\n")
    health = check_cookie_health(cookies)
    print(i18n.tr(f"已规范化并保存 {health['total_keys']} 个 Cookie 到 {COOKIE_FILE} (权限 0600)"))
    core_st = i18n.tr("完整") if health["core_ok"] else i18n.tr(f"缺少 {', '.join(health['missing_core'])}")
    print(i18n.tr(f"核心登录 Cookie: {core_st}"))
    sign_st = (
        i18n.tr(f"可用 ({health['sapisidhash_source']})")
        if health["signing_ok"]
        else i18n.tr(f"缺少 {', '.join(health['missing_signing'])}")
    )
    print(i18n.tr(f"WebChannel 签名字段: {sign_st}"))
    return True


def _wait_for_clipboard_cookie(wait_seconds: int, require_new: bool = False) -> str | None:
    """在终端实时监听系统剪贴板，捕获到有效 Google Cookie 立即返回并打印进度与心跳。"""
    current = read_macos_clipboard()
    if not require_new:
        parsed = parse_cookie_input(current)
        if parsed and has_google_session_cookie(parsed):
            print(
                i18n.tr(
                    f"当前剪贴板已包含 Google 登录态 Cookie（共 {len(cookie_to_dict(parsed))} 个键），"
                    "正在保存并同步配置..."
                ),
                flush=True,
            )
            return current
        if current.strip():
            if not parsed:
                print(i18n.tr(f"[当前剪贴板未命中] {diagnose_cookie_failure(current)}"), flush=True)
            else:
                keys = list(cookie_to_dict(parsed).keys())
                print(
                    i18n.tr(
                        f"[当前剪贴板未命中] 仅提取到 {len(keys)} 个非登录键 ({', '.join(keys[:6])})，"
                        "缺少 Google 登录核心 Cookie。"
                    ),
                    flush=True,
                )

    print("", flush=True)
    print(i18n.tr(f"正在实时监听剪贴板（最多等待 {wait_seconds} 秒，按 Ctrl+C 可随时取消）..."), flush=True)
    print(i18n.tr("请切到浏览器已登录的 https://gemini.google.com/agent："), flush=True)
    print(i18n.tr("  1. 打开开发者工具 (Command + Option + I) -> 切到 Network 面板并刷新页面；"), flush=True)
    print(i18n.tr("  2. 点击任意发往 gemini.google.com 的请求（如 agent 或 batchexecute）；"), flush=True)
    print(i18n.tr("  3. 右键该请求 -> Copy -> Copy as cURL（复制完切回终端即自动开始同步）。"), flush=True)

    start_ts = time.monotonic()
    deadline = start_ts + wait_seconds
    last_seen = current
    next_heartbeat = start_ts + 15.0

    try:
        while time.monotonic() < deadline:
            time.sleep(0.4)
            now = time.monotonic()
            candidate = read_macos_clipboard()
            if candidate == last_seen:
                if now >= next_heartbeat:
                    elapsed = int(now - start_ts)
                    print(
                        i18n.tr(
                            f"仍在等待剪贴板更新... ({elapsed}s / {wait_seconds}s，复制发往 gemini.google.com 的 Copy as cURL 后会自动继续)"
                        ),
                        flush=True,
                    )
                    next_heartbeat = now + 15.0
                continue

            last_seen = candidate
            next_heartbeat = now + 15.0
            if not candidate.strip():
                continue

            parsed_cand = parse_cookie_input(candidate)
            if not parsed_cand:
                print(
                    i18n.tr(f"[检测到剪贴板更新，长度 {len(candidate)}] {diagnose_cookie_failure(candidate)}"),
                    flush=True,
                )
                continue

            cand_dict = cookie_to_dict(parsed_cand)
            if not has_google_session_cookie(parsed_cand):
                keys = list(cand_dict.keys())
                print(
                    i18n.tr(
                        f"[检测到剪贴板更新] 提取到 {len(keys)} 个 Cookie 键 ({', '.join(keys[:6])})，"
                        "但缺少 Google 登录核心字段 (__Secure-1PSID / SAPISID 等)，"
                        "请确认选的是发往 gemini.google.com 的已登录请求。"
                    ),
                    flush=True,
                )
                continue

            print(
                i18n.tr(f"已捕获包含 Google 登录态的 Cookie（共 {len(cand_dict)} 个键），正在保存并同步配置..."),
                flush=True,
            )
            return candidate
    except KeyboardInterrupt:
        print("\n" + i18n.tr("已取消剪贴板监听。"), file=sys.stderr)
        return None

    print(
        i18n.tr(f"等待超时（{wait_seconds} 秒）：未在剪贴板检测到包含 Google 登录态的有效 Cookie/cURL。"),
        file=sys.stderr,
    )
    return None


def cmd_set_cookie(args: argparse.Namespace) -> int:
    """处理 set-cookie 子命令。"""
    pal = get_palette(args)
    raw = read_raw_cookie_source(args, allow_clipboard=False)
    if raw is None or not save_cookie_and_report(raw, allow_non_google=args.allow_unauth):
        return 1
    detected_authuser = extract_authuser_from_raw(raw)
    if args.sync:
        print("")
        state = perform_sync(
            allow_unauth=args.allow_unauth,
            show_secrets=args.show_secrets,
            authuser_override=detected_authuser,
            palette=pal,
        )
        if not state.get("logged_in") and not args.allow_unauth:
            return 1
    return 0


def _sync_active_pool_slot_if_matching(cookie_str: str, state: dict[str, Any]) -> None:
    """当多账号池已启用且根登录更新与当前 active 槽位属于同一身份时，保持 active 槽位镜像一致。"""
    try:
        import account_pool as _ap

        if not _ap.has_pool_accounts():
            return
        cfg = _ap.load_pool_config()
        act = str(cfg.get("active") or "").strip()
        if not act:
            return
        slot = _ap.get_account_slot(act)
        slot_em = str(slot.state.get("email") or "").strip().lower()
        new_em = str(state.get("email") or "").strip().lower()
        if not slot_em or not new_em or slot_em == new_em:
            _ap.save_slot_runtime_state(slot, state, cookie_str=cookie_str or None, persist_conversation=True)
            _ap.clear_account_cooldown(slot.name)
    except Exception:  # noqa: BLE001
        pass


def _format_chrome_account_label(cand: dict[str, Any], *, show_secrets: bool = False) -> str:
    """格式化单个本机浏览器 Google 账号候选条目的可读标签。"""
    b_name = str(cand.get("browser") or "chrome")
    prof_id = str(cand.get("profile_id") or "Default")
    au = str(cand.get("authuser") or "0")
    disp = str(cand.get("display_name") or "").strip()
    em = str(cand.get("email") or cand.get("user_name") or "").strip()
    em_disp = mask_secret(em, show_secrets) if em else i18n.tr("(未识别邮箱)")
    prof_part = f"{prof_id}·{disp}" if disp and disp != prof_id else prof_id
    return f"{b_name} / {prof_part} (u/{au})  {em_disp}"


def _prompt_select_chrome_accounts(
    accounts: list[dict[str, Any]],
    pal: AnsiPalette,
    *,
    existing_keys: set[tuple[str, str]] | None = None,
    existing_emails: set[str] | None = None,
    allow_multi: bool = True,
    show_secrets: bool = False,
    default_index: int = 0,
    non_interactive: bool = False,
    prompt_verb: str = "登录",
) -> list[dict[str, Any]] | None:
    """当本机检测到多个 Google 账号时交互选择目标账号（默认第 1 个，支持回车默认、编号单选、逗号多选或 `a` 全选；非交互直接选默认）。"""
    if not accounts:
        return []
    def_idx = max(0, min(int(default_index), len(accounts) - 1))
    if len(accounts) == 1:
        return [accounts[0]]

    ex_keys = existing_keys or set()
    ex_emails = existing_emails or set()

    def _is_in_pool(item: dict[str, Any]) -> bool:
        em_l = str(item.get("email") or item.get("user_name") or "").strip().lower()
        au_s = str(item.get("authuser") or "0").strip()
        if em_l and (em_l, au_s) in ex_keys:
            return True
        if em_l and em_l in ex_emails:
            return True
        return False

    if non_interactive or not sys.stdin.isatty():
        chosen = accounts[def_idx]
        lbl = _format_chrome_account_label(chosen, show_secrets=show_secrets)
        print(
            pal.meta(
                i18n.tr(
                    f"检测到本机 {len(accounts)} 个 Google 账号，非交互模式默认选择第 {def_idx + 1} 个: {lbl}（可用 `agx login` 交互选择或 `agx account add` 入池）。"
                )
            ),
            flush=True,
        )
        return [chosen]

    print(pal.header(i18n.tr(f"检测到本机 {len(accounts)} 个已登录 Google 账号:")), flush=True)
    for idx, item in enumerate(accounts, start=1):
        lbl = _format_chrome_account_label(item, show_secrets=show_secrets)
        tags: list[str] = []
        if idx - 1 == def_idx:
            tags.append(pal.ok(i18n.tr("默认")))
        if _is_in_pool(item):
            tags.append(pal.meta(i18n.tr("已在池中")))
        tag_s = f"  [{' · '.join(tags)}]" if tags else ""
        num_s = pal.model(f"[{idx}]")
        print(f"  {num_s} {lbl}{tag_s}", flush=True)

    hint_multi = i18n.tr("，逗号多选如 1,2，或输入 a 全部加入多账号池") if allow_multi else ""
    prompt_line = pal.accent(
        i18n.tr(f"请选择要{prompt_verb}的账号 [1-{len(accounts)}]（直接回车默认选 {def_idx + 1}{hint_multi}，输入 q 取消）: ")
    )

    for _ in range(3):
        try:
            raw_in = input(prompt_line).strip()
        except (EOFError, KeyboardInterrupt):
            print("", flush=True)
            return None
        if not raw_in:
            return [accounts[def_idx]]
        low = raw_in.lower()
        if low in ("q", "quit", "exit", "cancel"):
            return None
        if allow_multi and low in ("a", "all", "*"):
            not_in_pool = [it for it in accounts if not _is_in_pool(it)]
            return not_in_pool if not_in_pool else list(accounts)

        tokens = [t.strip() for t in re.split(r"[\s,，]+", raw_in) if t.strip()]
        if not allow_multi and len(tokens) > 1:
            print(pal.warn(i18n.tr("当前模式仅支持选择 1 个账号，请输入单个编号。")), flush=True)
            continue
        picked_indices: list[int] = []
        valid = True
        for tok in tokens:
            if not tok.isdigit():
                valid = False
                break
            num = int(tok)
            if not (1 <= num <= len(accounts)):
                valid = False
                break
            if (num - 1) not in picked_indices:
                picked_indices.append(num - 1)
        if valid and picked_indices:
            return [accounts[i] for i in picked_indices]
        print(pal.warn(i18n.tr(f"输入无效 `{raw_in}`，请输入 1-{len(accounts)} 之间的编号或直接回车。")), flush=True)

    print(pal.meta(i18n.tr(f"未收到有效选择，自动使用默认第 {def_idx + 1} 个账号。")), flush=True)
    return [accounts[def_idx]]


def _sync_selected_chrome_accounts_into_pool(
    selected: list[dict[str, Any]],
    *,
    pal: AnsiPalette,
    cfg_auto_refresh: bool,
    show_secrets: bool,
    make_first_active: bool = True,
) -> int:
    """将交互多选的多个本机浏览器 Google 账号批量同步并加入 agx 多账号池。"""
    import account_pool as _ap

    _ap.adopt_root_account_if_needed()
    added_slots: list[Any] = []
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    for idx, cand in enumerate(selected):
        chosen_au = str(cand.get("authuser") or "0").strip() or "0"
        lbl = _format_chrome_account_label(cand, show_secrets=show_secrets)
        print(pal.meta(f"[{idx + 1}/{len(selected)}] 正在同步 {lbl}..."), flush=True)
        with tempfile.TemporaryDirectory(prefix=".acct_batch_", dir=str(BASE_DIR)) as tmp_d:
            td = Path(tmp_d)
            os.chmod(td, 0o700)
            st_cf = td / "cookie.txt"
            st_sf = td / "session_state.json"
            write_secret_file(st_cf, cand["cookie_str"] + "\n")
            try:
                synced_st = perform_sync(
                    cookie_file=st_cf,
                    state_file=st_sf,
                    write_env=False,
                    allow_unauth=False,
                    show_secrets=show_secrets,
                    authuser_override=chosen_au,
                    palette=pal,
                    quiet=True,
                )
            except Exception as exc:  # noqa: BLE001
                print(pal.warn(f"  跳过 {lbl}: 同步失败 ({exc})"), flush=True)
                continue
            if not synced_st.get("logged_in"):
                print(pal.warn(f"  跳过 {lbl}: 会话未登录或已过期。"), flush=True)
                continue
            if cfg_auto_refresh:
                synced_st["cookie_source"] = {
                    "mode": "chrome",
                    "browser": cand["browser"],
                    "profile_id": cand["profile_id"],
                    "authuser": str(synced_st.get("authuser") or chosen_au),
                    "refreshed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
            slot_name = _ap.derive_account_name_from_state(synced_st, fallback=f"account-{idx + 1}")
            slot = _ap.upsert_account_slot(
                slot_name,
                cand["cookie_str"],
                synced_st,
                make_active=(make_first_active and len(added_slots) == 0),
                enabled=True,
            )
            added_slots.append(slot)
            badge = _ap.account_tier_badge(slot.state)
            mdl_cnt = len(slot.state.get("available_models") or [])
            act_tag = " (默认活跃)" if slot.is_active else ""
            print(pal.ok(f"  ✓ 已入池 `{slot.name}` [{badge}, {mdl_cnt} 模型]{act_tag}"), flush=True)

    if not added_slots:
        print(pal.error("未能成功同步任何选中账号。"), file=sys.stderr)
        return 1
    print(pal.ok(f"✓ 批量入池完成：共接入 {len(added_slots)} 个账号（运行 `agx account list` 查看与切换）。"))
    return 0


def cmd_login(args: argparse.Namespace) -> int:
    """一键自动扫描本地 Chrome 登录态、CDP 专用 Profile 无感续期，或从剪贴板/文件导入 Cookie 并自动同步。"""
    pal = get_palette(args)
    import cdp_cookie as _cdp
    import chrome_cookie as _cc

    ucfg = _load_user_cfg()
    auth_cfg = ucfg.get("auth") if isinstance(ucfg.get("auth"), dict) else {}

    if getattr(args, "list_profiles", False):
        raw_b = getattr(args, "browser", None) or str(auth_cfg.get("browser") or "auto")
        if raw_b in ("auto", "cdp"):
            b_candidates = list(_cc.MACOS_BROWSERS if sys.platform == "darwin" else _cc.LINUX_BROWSERS)
        else:
            b_candidates = [raw_b]
        found_total = 0
        for b_name in b_candidates:
            profs = _cc.discover_browser_profiles(b_name)
            if not profs:
                continue
            found_total += len(profs)
            print(pal.header(f"本机 {b_name} 可用 Profile 列表 ({len(profs)} 个)"))
            for p in profs:
                acct = f" ({mask_secret(p['user_name'], bool(args.show_secrets))})" if p["user_name"] else ""
                print(f"  • {pal.model(p['profile_id']):16s}  {p['display_name']}{acct}")
        if found_total == 0:
            print(pal.warn(f"未在本机找到 {raw_b} 浏览器的 Profile 数据目录。"))
            return 1
        return 0

    b_hint = getattr(args, "browser", None) or str(auth_cfg.get("browser") or "auto")
    if getattr(args, "cdp_login", False):
        ok_cdp_login, ck_cdp, st_cdp = _cdp.interactive_cdp_login(
            browser_hint=b_hint,
            authuser=str(args.authuser or ""),
            palette=pal,
            quiet=False,
            timeout=max(60, int(getattr(args, "wait_seconds", 300) or 300)),
        )
        if ok_cdp_login:
            _sync_active_pool_slot_if_matching(ck_cdp, st_cdp)
            return 0
        return 1

    if getattr(args, "cdp", False):
        if not _cdp.has_cdp_profile():
            print(
                pal.warn(
                    i18n.tr(
                        "尚未初始化本地 CDP 专用登录 Profile；请先运行 `agx login --cdp-login` 完成一次可见窗口登录，之后即可自动无头续期。"
                    )
                ),
                file=sys.stderr,
            )
            return 1
        ok_cdp, ck_cdp, st_cdp = _cdp.refresh_from_cdp(
            browser_hint=b_hint,
            authuser=str(args.authuser or ""),
            palette=pal,
            quiet=False,
        )
        if ok_cdp:
            _sync_active_pool_slot_if_matching(ck_cdp, st_cdp)
            return 0
        print(
            pal.error(
                i18n.tr("CDP 无头续期未能获取有效会话；请运行 `agx login --cdp-login` 重新完成一次浏览器登录。")
            ),
            file=sys.stderr,
        )
        return 1

    has_explicit_manual = bool(
        args.file
        or args.from_stdin
        or args.cookie_text
        or args.wait
        or args.wait_new
        or getattr(args, "clipboard", False)
    )

    if not has_explicit_manual and not getattr(args, "chrome", False):
        if sys.platform == "win32":
            if _cdp.has_cdp_profile():
                ok_win_cdp, ck_win, st_win = _cdp.refresh_from_cdp(
                    browser_hint=b_hint,
                    authuser=str(args.authuser or ""),
                    palette=pal,
                    quiet=False,
                )
                if ok_win_cdp:
                    _sync_active_pool_slot_if_matching(ck_win, st_win)
                    return 0
                print(
                    pal.warn(
                        i18n.tr(
                            "现有 CDP Profile 无头续期未命中有效登录态；推荐运行 `agx login --cdp-login` 重新登录，或在下方使用剪贴板导入...\n"
                        )
                    ),
                    flush=True,
                )
            else:
                print(
                    pal.warn(
                        i18n.tr(
                            "Windows 提示: Chromium v127+ 启用了 App-Bound Encryption；推荐运行 `agx login --cdp-login`（完成一次可见窗口登录，后续全程后台无头自动续期），或直接复制浏览器请求从剪贴板导入。"
                        )
                    ),
                    flush=True,
                )
        elif str(b_hint).strip().lower() == "cdp" and _cdp.has_cdp_profile():
            ok_cfg_cdp, ck_cfg, st_cfg = _cdp.refresh_from_cdp(
                browser_hint="auto",
                authuser=str(args.authuser or ""),
                palette=pal,
                quiet=False,
            )
            if ok_cfg_cdp:
                _sync_active_pool_slot_if_matching(ck_cfg, st_cfg)
                return 0

    want_chrome = bool(getattr(args, "chrome", False)) or (
        not has_explicit_manual and _cc.is_supported_platform()
    )

    if want_chrome:
        b_name = getattr(args, "browser", None) or str(auth_cfg.get("browser") or "auto")
        prof_arg = getattr(args, "profile", None) or (str(auth_cfg.get("profile") or "").strip() or None)
        cfg_au = str(auth_cfg.get("authuser") or "auto").strip()
        eff_au_arg = args.authuser if args.authuser is not None else (None if cfg_au.lower() == "auto" else cfg_au)
        cfg_auto_refresh = bool(auth_cfg.get("auto_refresh", True)) and not getattr(args, "no_auto_refresh", False)
        all_browsers = bool(getattr(args, "all_browsers", False))
        explicit_locked = bool(prof_arg and eff_au_arg is not None)
        non_interactive = bool(getattr(args, "yes", False)) or (not sys.stdin.isatty()) or explicit_locked
        try:
            b_disp = i18n.tr("本地已安装的 Chromium 系") if b_name == "auto" else i18n.tr(f"本机 {b_name} ")
            print(pal.meta(f"正在扫描{b_disp}浏览器的 Google 登录会话 (仅只读 .google.com 白名单键)..."), flush=True)
            accounts = _cc.discover_chrome_google_accounts(
                browser=b_name,
                profile=prof_arg,
                authuser=eff_au_arg,
                probe_multi_login=(eff_au_arg is None and (not non_interactive)),
                all_browsers=all_browsers,
            )
            if not accounts:
                raise RuntimeError(i18n.tr(f"在 {b_name} 中未检测到已登录的 Google 会话 Cookie。"))

            if len(accounts) > 1:
                selected = _prompt_select_chrome_accounts(
                    accounts,
                    pal,
                    allow_multi=True,
                    show_secrets=bool(args.show_secrets),
                    default_index=0,
                    non_interactive=non_interactive,
                    prompt_verb="登录",
                )
                if selected is None:
                    print(pal.meta("已取消登录。"))
                    return 0
                if len(selected) > 1:
                    return _sync_selected_chrome_accounts_into_pool(
                        selected,
                        pal=pal,
                        cfg_auto_refresh=cfg_auto_refresh,
                        show_secrets=bool(args.show_secrets),
                        make_first_active=True,
                    )
                ordered_candidates = selected if not non_interactive else (selected + [a for a in accounts if a is not selected[0]])
            else:
                ordered_candidates = accounts

            for cand in ordered_candidates:
                chosen_au = str(cand.get("authuser") or eff_au_arg or "0").strip() or "0"
                lbl = _format_chrome_account_label(cand, show_secrets=bool(args.show_secrets))
                print(
                    pal.meta(
                        f"发现候选会话: {lbl} ({cand['key_count']} 个键)，正在验证同步..."
                    ),
                    flush=True,
                )
                write_secret_file(COOKIE_FILE, cand["cookie_str"] + "\n")
                state = perform_sync(
                    allow_unauth=args.allow_unauth,
                    show_secrets=args.show_secrets,
                    authuser_override=chosen_au,
                    palette=pal,
                )
                if state.get("logged_in") or args.allow_unauth:
                    if cfg_auto_refresh:
                        with _state_flock():
                            disk = load_state() or state
                            disk["cookie_source"] = {
                                "mode": "chrome",
                                "browser": cand["browser"],
                                "profile_id": cand["profile_id"],
                                "authuser": str(disk.get("authuser") or chosen_au),
                                "refreshed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                            }
                            save_state(disk)
                            state = disk
                        print(
                            pal.ok(
                                f"已绑定本地 {cand['browser']} ({cand['profile_id']} · u/{state.get('authuser', chosen_au)}) 自动无感续期：后续遇到 Cookie 轮换过期将后台自动重连。"
                            )
                        )
                    _sync_active_pool_slot_if_matching(cand["cookie_str"], state)
                    return 0

            if getattr(args, "chrome", False):
                print(pal.error("已扫描所有候选 Chrome Profile，但均未处于有效的 Gemini 登录状态。"), file=sys.stderr)
                return 1
            print(pal.warn("本地 Chrome 会话未处于有效登录态，自动回退至剪贴板 Copy as cURL 模式...\n"), flush=True)
        except Exception as exc:  # noqa: BLE001
            if getattr(args, "chrome", False):
                print(pal.error(f"扫描本地浏览器 Cookie 失败: {exc}"), file=sys.stderr)
                return 1
            print(pal.warn(f"自动扫描本地 Chrome 未命中 ({exc})，已回退至剪贴板捕获模式...\n"), flush=True)

    has_explicit_source = bool(args.file or args.from_stdin or args.cookie_text)
    has_clip = _has_system_clipboard()
    interactive_clipboard = not has_explicit_source and sys.stdin.isatty() and has_clip

    if args.wait or args.wait_new:
        if not has_clip:
            print(
                i18n.tr("--wait 剪贴板监听模式需要系统剪贴板工具（pbpaste / Get-Clipboard / wl-paste / xclip）；请改用 --chrome、--from-stdin 或 --file。"),
                file=sys.stderr,
            )
            return 1
        raw = _wait_for_clipboard_cookie(args.wait_seconds, require_new=bool(args.wait_new))
    elif interactive_clipboard and not args.no_wait:
        raw = _wait_for_clipboard_cookie(args.wait_seconds, require_new=False)
    else:
        raw = read_raw_cookie_source(args, allow_clipboard=True)

    if raw is None or not save_cookie_and_report(raw, allow_non_google=args.allow_unauth):
        return 1

    detected_authuser = args.authuser if args.authuser is not None else extract_authuser_from_raw(raw)
    print("", flush=True)
    state = perform_sync(
        allow_unauth=args.allow_unauth,
        show_secrets=args.show_secrets,
        authuser_override=detected_authuser,
        palette=pal,
    )
    if state.get("logged_in"):
        with _state_flock():
            disk = load_state() or state
            disk["cookie_source"] = {"mode": "manual", "refreshed_at": time.strftime("%Y-%m-%d %H:%M:%S")}
            save_state(disk)
            state = disk
        _sync_active_pool_slot_if_matching(load_cookie(), state)
    if not state.get("logged_in") and not args.allow_unauth:
        print(
            i18n.tr(
                "警告: 已保存 Cookie，但服务端判定当前会话未登录或已过期。"
                "请确认浏览器已登录 https://gemini.google.com/agent 后重新运行 `agx login`。"
            ),
            file=sys.stderr,
        )
        return 1
    return 0


def _resolve_cli_slot(account_arg: str | None) -> Any:
    """按 CLI `-a/--account` 参数解析目标 `AccountSlot`（未开启账号池且未指定时返回默认根槽位）。"""
    import account_pool as _ap

    raw_acct = str(account_arg or "").strip()
    if raw_acct:
        if _ap.has_pool_accounts():
            try:
                return _ap.get_account_slot(raw_acct)
            except KeyError as exc:
                raise ValueError(
                    i18n.tr(f"账号池中未找到槽位 '{raw_acct}'（运行 `agx account list` 查看已注册账号）。")
                ) from exc
        if raw_acct == "default":
            return _ap.load_legacy_root_slot()
        raise ValueError(
            i18n.tr(f"当前尚未配置多账号池，无法指定槽位 '{raw_acct}'（运行 `agx account add` 添加多账号）。")
        )

    if _ap.has_pool_accounts():
        cfg = _ap.load_pool_config()
        act = str(cfg.get("active") or "").strip()
        if act:
            try:
                return _ap.get_account_slot(act)
            except KeyError:
                pass
    return _ap.load_legacy_root_slot()


def cmd_account(args: argparse.Namespace) -> int:
    """处理 `agx account` / `agx accounts` 多账号池管理子命令。"""
    import account_pool as _ap
    import cdp_cookie as _cdp
    import chrome_cookie as _cc

    pal = get_palette(args)
    sub_cmd = str(getattr(args, "account_command", None) or "list").strip().lower()
    show_sec = bool(getattr(args, "show_secrets", False))

    if sub_cmd == "list":
        as_json = bool(getattr(args, "json", False))
        pool_on = _ap.has_pool_accounts()
        if pool_on:
            rows = _ap.list_accounts()
            cfg = _ap.load_pool_config()
            active_name = str(cfg.get("active") or "")
        else:
            legacy = _ap.load_legacy_root_slot()
            rows = []
            active_name = ""
            if legacy.state.get("logged_in") or legacy.cookie_str:
                avail = [
                    model_display_name_from_record(m)
                    for m in (legacy.state.get("available_models") or [])
                    if isinstance(m, dict) and model_display_name_from_record(m)
                ]
                rows.append({
                    "name": "default",
                    "active": True,
                    "enabled": True,
                    "logged_in": bool(legacy.state.get("logged_in")),
                    "email": str(legacy.state.get("email") or ""),
                    "gaia_id": str(legacy.state.get("gaia_id") or ""),
                    "models_count": len(avail),
                    "model_titles": avail,
                    "tier_badge": _ap.account_tier_badge(legacy.state),
                    "cooldown_remaining_sec": 0.0,
                    "fail_count": 0,
                    "last_error_code": "",
                    "cookie_source_mode": str((legacy.state.get("cookie_source") or {}).get("mode") or "")
                    if isinstance(legacy.state.get("cookie_source"), dict)
                    else "",
                })
                active_name = "default"

        if as_json:
            sanitized_rows = []
            for r in rows:
                item = dict(r)
                item["email"] = mask_secret(str(r.get("email") or ""), show_sec)
                if not show_sec:
                    item.pop("gaia_id", None)
                sanitized_rows.append(item)
            print(
                json.dumps(
                    {
                        "pool_enabled": pool_on,
                        "active": active_name,
                        "total": len(sanitized_rows),
                        "accounts": sanitized_rows,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0

        title = f"agx 多账号池 ({len(rows)} 个槽位)" if pool_on else "agx 账号状态 (单账号默认模式)"
        print(pal.header(title))
        if not rows:
            print(pal.warn("  当前尚无已登录账号。运行 `agx login` 或 `agx account add` 添加账号。"))
            return 0
        for r in rows:
            mark = pal.accent("✦") if r["active"] else " "
            tier = pal.model(f"[{r['tier_badge'] or 'Unknown'}]")
            em = mask_secret(str(r.get("email") or ""), show_sec) or "(未知邮箱)"
            rem = float(r.get("cooldown_remaining_sec") or 0.0)
            if not r["enabled"]:
                health_s = pal.warn("已停用")
            elif rem > 0:
                health_s = pal.warn(f"冷却中 {int(round(rem))}s (err={r.get('last_error_code') or '-'})")
            elif r["logged_in"]:
                health_s = pal.ok("就绪")
            else:
                health_s = pal.warn("未登录")
            src_m = r.get("cookie_source_mode") or "manual"
            mdl_s = ", ".join(r.get("model_titles") or []) or "未同步模型"
            row_name = str(r["name"])
            print(
                f"  {mark} {pal.model(f'{row_name:16s}')} {tier:10s} {health_s} | {em} | "
                f"来源={src_m} | 模型({r['models_count']}): {pal.meta(mdl_s)}"
            )
        if not pool_on:
            print(pal.meta("  提示: 运行 `agx account add` 可无损纳管当前账号并添加第 2 个账号开启 429 自动故障转移。"))
        return 0

    if sub_cmd == "add":
        raw_name = str(getattr(args, "name", None) or "").strip()
        if raw_name:
            raw_name = _ap.validate_account_name(raw_name)

        # 入池前自动保护原有的首个根登录态不丢失
        adopted_root = _ap.adopt_root_account_if_needed()
        if adopted_root:
            print(pal.ok(f"✓ 已自动保护并纳管原有根登录会话为槽位: {adopted_root}"), flush=True)

        BASE_DIR.mkdir(parents=True, exist_ok=True)
        ucfg = _load_user_cfg()
        auth_cfg = ucfg.get("auth") if isinstance(ucfg.get("auth"), dict) else {}
        b_hint = getattr(args, "browser", None) or str(auth_cfg.get("browser") or "auto")
        prof_arg = getattr(args, "profile", None)

        with tempfile.TemporaryDirectory(prefix=".acct_add_", dir=str(BASE_DIR)) as tmp_dir_s:
            tmp_dir = Path(tmp_dir_s)
            os.chmod(tmp_dir, 0o700)
            stage_cf = tmp_dir / "cookie.txt"
            stage_sf = tmp_dir / "session_state.json"
            target_cdp_dir = (
                (_ap.get_account_dir(raw_name) / "cdp-profile")
                if raw_name
                else (tmp_dir / "cdp-profile")
            )

            acquired_ok = False
            acquired_ck = ""
            acquired_st: dict[str, Any] = {}

            if getattr(args, "cdp_login", False):
                acquired_ok, acquired_ck, acquired_st = _cdp.interactive_cdp_login(
                    browser_hint=b_hint,
                    profile_dir=target_cdp_dir,
                    cookie_file=stage_cf,
                    state_file=stage_sf,
                    authuser=str(getattr(args, "authuser", None) or ""),
                    palette=pal,
                    quiet=False,
                    timeout=max(60, int(getattr(args, "wait_seconds", 300) or 300)),
                )
            elif getattr(args, "cdp", False):
                acquired_ok, acquired_ck, acquired_st = _cdp.refresh_from_cdp(
                    browser_hint=b_hint,
                    profile_dir=target_cdp_dir,
                    cookie_file=stage_cf,
                    state_file=stage_sf,
                    authuser=str(getattr(args, "authuser", None) or ""),
                    palette=pal,
                    quiet=False,
                )
            elif (
                getattr(args, "cookie_file", None)
                or getattr(args, "from_stdin", False)
                or getattr(args, "clipboard", False)
            ):
                if getattr(args, "cookie_file", None):
                    cf_in = Path(args.cookie_file).expanduser()
                    if not cf_in.is_file():
                        print(pal.error(f"未找到指定的 Cookie 文件: {cf_in}"), file=sys.stderr)
                        return 1
                    raw_cookie_in: str | None = cf_in.read_text(encoding="utf-8")
                elif getattr(args, "from_stdin", False):
                    raw_cookie_in = sys.stdin.read()
                else:
                    if sys.stdin.isatty() and _has_system_clipboard() and not getattr(args, "no_wait", False):
                        raw_cookie_in = _wait_for_clipboard_cookie(
                            int(getattr(args, "wait_seconds", 180) or 180),
                            require_new=False,
                        )
                    else:
                        raw_cookie_in = read_macos_clipboard()
                parsed_ck = parse_cookie_input(raw_cookie_in or "")
                if not parsed_ck:
                    print(pal.error(diagnose_cookie_failure(raw_cookie_in or "")), file=sys.stderr)
                    return 1
                write_secret_file(stage_cf, parsed_ck + "\n")
                det_au = getattr(args, "authuser", None) or extract_authuser_from_raw(raw_cookie_in or "")
                synced_st = perform_sync(
                    cookie_file=stage_cf,
                    state_file=stage_sf,
                    write_env=False,
                    allow_unauth=False,
                    show_secrets=show_sec,
                    authuser_override=det_au,
                    palette=pal,
                    quiet=False,
                )
                if synced_st.get("logged_in"):
                    synced_st["cookie_source"] = {
                        "mode": "manual",
                        "refreshed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    acquired_ok = True
                    acquired_ck = parsed_ck
                    acquired_st = synced_st
            else:
                if _cc.is_supported_platform():
                    explicit_au = getattr(args, "authuser", None)
                    all_browsers = bool(getattr(args, "all_browsers", False))
                    existing_slots = _ap.list_account_slots()
                    existing_emails = {
                        str(s.state.get("email") or "").strip().lower()
                        for s in existing_slots
                        if str(s.state.get("email") or "").strip()
                    }
                    existing_keys = {
                        (str(s.state.get("email") or "").strip().lower(), str(s.state.get("authuser") or "0").strip())
                        for s in existing_slots
                        if str(s.state.get("email") or "").strip()
                    }
                    b_scan = b_hint if b_hint != "cdp" else "auto"
                    try:
                        discovered = _cc.discover_chrome_google_accounts(
                            browser=b_scan,
                            profile=prof_arg,
                            authuser=explicit_au,
                            probe_multi_login=(explicit_au is None),
                            all_browsers=all_browsers,
                        )
                    except Exception as exc:  # noqa: BLE001
                        print(pal.error(f"扫描本地浏览器账号失败: {exc}"), file=sys.stderr)
                        return 1

                    if discovered:
                        default_idx = 0
                        for idx_d, cand_d in enumerate(discovered):
                            em_l = str(cand_d.get("email") or cand_d.get("user_name") or "").strip().lower()
                            if em_l and em_l not in existing_emails:
                                default_idx = idx_d
                                break
                        explicit_locked = bool(prof_arg and explicit_au is not None)
                        non_interactive = bool(getattr(args, "yes", False)) or (not sys.stdin.isatty()) or explicit_locked
                        selected_accts = _prompt_select_chrome_accounts(
                            discovered,
                            pal,
                            existing_keys=existing_keys,
                            existing_emails=existing_emails,
                            allow_multi=(not raw_name),
                            show_secrets=show_sec,
                            default_index=default_idx,
                            non_interactive=non_interactive,
                            prompt_verb="入池",
                        )
                        if selected_accts is None:
                            print(pal.meta("已取消添加账号。"))
                            return 0
                        if len(selected_accts) > 1:
                            return _sync_selected_chrome_accounts_into_pool(
                                selected_accts,
                                pal=pal,
                                cfg_auto_refresh=True,
                                show_secrets=show_sec,
                                make_first_active=bool(getattr(args, "use", False)),
                            )
                        chosen_cand = selected_accts[0]
                        chosen_au = str(chosen_cand.get("authuser") or explicit_au or "0").strip() or "0"
                        write_secret_file(stage_cf, chosen_cand["cookie_str"] + "\n")
                        synced_st = perform_sync(
                            cookie_file=stage_cf,
                            state_file=stage_sf,
                            write_env=False,
                            allow_unauth=False,
                            show_secrets=show_sec,
                            authuser_override=chosen_au,
                            palette=pal,
                            quiet=False,
                        )
                        if synced_st.get("logged_in"):
                            synced_st["cookie_source"] = {
                                "mode": "chrome",
                                "browser": chosen_cand["browser"],
                                "profile_id": chosen_cand["profile_id"],
                                "authuser": str(synced_st.get("authuser") or chosen_au),
                                "refreshed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                            }
                            acquired_ok = True
                            acquired_ck = chosen_cand["cookie_str"]
                            acquired_st = synced_st
                elif sys.platform == "win32" and _cdp.has_cdp_profile(target_cdp_dir):
                    acquired_ok, acquired_ck, acquired_st = _cdp.refresh_from_cdp(
                        browser_hint=b_hint,
                        profile_dir=target_cdp_dir,
                        cookie_file=stage_cf,
                        state_file=stage_sf,
                        authuser=str(getattr(args, "authuser", None) or ""),
                        palette=pal,
                        quiet=False,
                    )
                else:
                    print(
                        pal.warn(
                            i18n.tr(
                                "请指定登录来源，例如 `agx account add --cdp-login`（打开独立浏览器窗口登录）或 `agx account add --clipboard` / `--cookie-file <路径>`。"
                            )
                        ),
                        file=sys.stderr,
                    )
                    return 1

            if not acquired_ok or not acquired_ck or not acquired_st.get("logged_in"):
                print(pal.error("未能获取有效的已登录 Google 会话，已放弃入池。"), file=sys.stderr)
                return 1

            final_name = raw_name or _ap.derive_account_name_from_state(acquired_st, fallback="account-1")
            final_acct_dir = _ap.get_account_dir(final_name)
            final_cdp_dir = final_acct_dir / "cdp-profile"
            if not raw_name and target_cdp_dir.exists() and target_cdp_dir.resolve() != final_cdp_dir.resolve():
                final_acct_dir.mkdir(parents=True, exist_ok=True)
                os.chmod(final_acct_dir, 0o700)
                if final_cdp_dir.exists():
                    shutil.rmtree(final_cdp_dir)
                shutil.move(str(target_cdp_dir), str(final_cdp_dir))
                if isinstance(acquired_st.get("cookie_source"), dict) and acquired_st["cookie_source"].get("mode") == "cdp":
                    acquired_st["cookie_source"] = dict(acquired_st["cookie_source"])
                    acquired_st["cookie_source"]["profile_dir"] = str(final_cdp_dir)

            slot = _ap.upsert_account_slot(
                final_name,
                acquired_ck,
                acquired_st,
                make_active=bool(getattr(args, "use", False)),
                enabled=True,
            )
            badge = _ap.account_tier_badge(slot.state)
            mdl_cnt = len(slot.state.get("available_models") or [])
            act_note = " (已设为当前默认活跃账号)" if slot.is_active else ""
            print(
                pal.ok(
                    f"✓ 账号槽位 `{slot.name}` [{badge}, {mdl_cnt} 个模型] 已成功入池{act_note}。"
                )
            )
            return 0

    if sub_cmd == "use":
        slot = _ap.set_active_account(args.name)
        badge = _ap.account_tier_badge(slot.state)
        print(pal.ok(f"✓ 已切换默认活跃账号为 `{slot.name}` [{badge}]（已同步至根会话配置）。"))
        return 0

    if sub_cmd in ("remove", "rm", "delete"):
        info = _ap.remove_account(args.name)
        promo = f"，已自动切换活跃账号为 `{info['active']}`" if info["was_active"] and info["active"] else ""
        print(pal.ok(f"✓ 已移除账号槽位 `{info['removed']}`（剩余 {info['remaining']} 个槽位{promo}）。"))
        return 0

    if sub_cmd == "enable":
        _ap.set_account_enabled(args.name, True)
        print(pal.ok(f"✓ 已启用账号槽位 `{args.name}`。"))
        return 0

    if sub_cmd == "disable":
        _ap.set_account_enabled(args.name, False)
        print(pal.ok(f"✓ 已停用账号槽位 `{args.name}`。"))
        return 0

    if sub_cmd == "clear-cooldown":
        if getattr(args, "all", False):
            cnt = _ap.clear_all_account_cooldowns()
            print(pal.ok(f"✓ 已清除账号池全部冷却状态（重置 {cnt} 个槽位）。"))
            return 0
        target_name = str(getattr(args, "name", None) or "").strip()
        if not target_name:
            cfg = _ap.load_pool_config()
            target_name = str(cfg.get("active") or "").strip()
        if not target_name:
            print(pal.warn("请指定账号名称或传入 `--all`。"), file=sys.stderr)
            return 1
        _ap.clear_account_cooldown(target_name)
        print(pal.ok(f"✓ 已清除账号槽位 `{target_name}` 的冷却状态。"))
        return 0

    if sub_cmd == "refresh":
        slots_to_refresh = []
        if getattr(args, "all", False):
            if _ap.has_pool_accounts():
                cfg = _ap.load_pool_config()
                slots_to_refresh = [_ap.get_account_slot(a["name"]) for a in (cfg.get("accounts") or [])]
            else:
                slots_to_refresh = [_ap.load_legacy_root_slot()]
        elif getattr(args, "name", None):
            slots_to_refresh = [_ap.get_account_slot(args.name)]
        else:
            slots_to_refresh = [_resolve_cli_slot(None)]

        ok_count = 0
        for slot in slots_to_refresh:
            src = slot.state.get("cookie_source") if isinstance(slot.state.get("cookie_source"), dict) else {}
            mode = str(src.get("mode") or "").strip().lower()
            exp_em = str(slot.state.get("email") or "").strip()
            ref_ok = False
            new_ck = slot.cookie_str
            new_st: dict[str, Any] = {}

            if mode == "cdp" or _cdp.has_cdp_profile(slot.cdp_profile_dir):
                ref_ok, ck_out, st_out = _cdp.refresh_from_cdp(
                    browser_hint=str(src.get("browser") or ""),
                    profile_dir=slot.cdp_profile_dir,
                    cookie_file=slot.cookie_file,
                    state_file=slot.state_file,
                    expected_email=exp_em,
                    authuser=str(slot.state.get("authuser") or ""),
                    palette=pal,
                    quiet=False,
                )
                if ref_ok:
                    new_ck, new_st = ck_out, st_out

            if not ref_ok and mode == "chrome" and _cc.is_supported_platform():
                ref_ok, ck_out, st_out = _cc.bootstrap_chrome_login(
                    browser=str(src.get("browser") or ""),
                    profile=str(src.get("profile_id") or "") or None,
                    authuser=str(slot.state.get("authuser") or "") or None,
                    palette=pal,
                    quiet=False,
                    cookie_file=slot.cookie_file,
                    state_file=slot.state_file,
                    expected_email=exp_em,
                )
                if ref_ok:
                    new_ck, new_st = ck_out, st_out

            if not ref_ok and slot.cookie_str:
                try:
                    synced_st = perform_sync(
                        cookie_file=slot.cookie_file,
                        state_file=slot.state_file,
                        write_env=slot.is_legacy_root or slot.is_active,
                        allow_unauth=False,
                        show_secrets=show_sec,
                        palette=pal,
                        quiet=False,
                    )
                    if synced_st.get("logged_in"):
                        ref_ok = True
                        new_st = synced_st
                except Exception as exc:  # noqa: BLE001
                    print(pal.warn(f"  槽位 `{slot.name}` 同步失败: {exc}"), file=sys.stderr)

            if ref_ok and new_st.get("logged_in"):
                if not slot.is_legacy_root:
                    _ap.save_slot_runtime_state(slot, new_st, cookie_str=new_ck, persist_conversation=True)
                    _ap.clear_account_cooldown(slot.name)
                    if slot.is_active:
                        _ap.sync_active_slot_to_root(slot.name)
                ok_count += 1
                print(pal.ok(f"✓ 槽位 `{slot.name}` 刷新就绪并已清零冷却。"))
            else:
                print(pal.error(f"✗ 槽位 `{slot.name}` 未能完成有效登录续期。"), file=sys.stderr)

        return 0 if ok_count == len(slots_to_refresh) else 1

    print(pal.error(f"未知 account 子命令: {sub_cmd}"), file=sys.stderr)
    return 1


def cmd_sync(args: argparse.Namespace) -> int:
    """处理 sync 子命令。"""
    import account_pool as _ap

    pal = get_palette(args)
    acct_arg = getattr(args, "account", None)
    if acct_arg:
        slot = _resolve_cli_slot(acct_arg)
        cookie_path = Path(args.cookie_file).expanduser() if args.cookie_file else slot.cookie_file
        state = perform_sync(
            cookie_file=cookie_path,
            state_file=slot.state_file,
            write_env=slot.is_legacy_root or slot.is_active,
            allow_unauth=args.allow_unauth,
            show_secrets=args.show_secrets,
            authuser_override=args.authuser,
            palette=pal,
        )
        if state.get("logged_in") and not slot.is_legacy_root:
            _ap.save_slot_runtime_state(
                slot,
                state,
                cookie_str=load_cookie(cookie_path),
                persist_conversation=True,
            )
            _ap.clear_account_cooldown(slot.name)
        return 0 if state.get("logged_in") or args.allow_unauth else 1

    cookie_path = Path(args.cookie_file).expanduser() if args.cookie_file else None
    state = perform_sync(
        cookie_file=cookie_path,
        allow_unauth=args.allow_unauth,
        show_secrets=args.show_secrets,
        authuser_override=args.authuser,
        palette=pal,
    )
    if state.get("logged_in") and not cookie_path:
        _sync_active_pool_slot_if_matching(load_cookie(), state)
    if not state.get("logged_in") and not args.allow_unauth:
        return 1
    return 0


def _resolve_default_model_label(defaults: dict[str, str], state: dict[str, Any]) -> str:
    try:
        m_cat, _, m_id = resolve_model_spec(defaults["model"], defaults["mode_id"], state)
        return format_model_display(m_cat, m_id, state)
    except ValueError:
        return defaults["model"]


def cmd_status(args: argparse.Namespace) -> int:
    """查看本地缓存的登录状态、Cookie 健康度、默认配置与最近会话（默认零网络开销）。"""
    import account_pool as _ap

    pal = get_palette(args)
    acct_arg = getattr(args, "account", None)
    slot = _resolve_cli_slot(acct_arg)
    if args.verify:
        state = perform_sync(
            cookie_file=None if slot.is_legacy_root else slot.cookie_file,
            state_file=slot.state_file,
            write_env=slot.is_legacy_root or slot.is_active,
            allow_unauth=args.allow_unauth,
            show_secrets=args.show_secrets,
            palette=pal,
        )
        if state.get("logged_in") and not slot.is_legacy_root:
            _ap.save_slot_runtime_state(slot, state, cookie_str=slot.cookie_str, persist_conversation=True)
            _ap.clear_account_cooldown(slot.name)
        return 0 if state.get("logged_in") or args.allow_unauth else 1

    state = load_state() if slot.is_legacy_root else slot.state
    cookie_str = load_cookie() if slot.is_legacy_root else slot.cookie_str
    target_cookie_file = COOKIE_FILE if slot.is_legacy_root else slot.cookie_file
    cookies = cookie_to_dict(cookie_str)
    health = check_cookie_health(cookies)
    defaults = get_effective_defaults(state)
    default_model_label = _resolve_default_model_label(defaults, state)

    print(pal.header("agx 本地状态"))
    if _ap.has_pool_accounts():
        rows = _ap.list_accounts()
        cfg_p = _ap.load_pool_config()
        ready_n = sum(1 for r in rows if r["enabled"] and r["logged_in"] and r["cooldown_remaining_sec"] <= 0)
        print(
            i18n.tr(
                f"多账号池: 当前查看={pal.model(slot.name)} ({_ap.account_tier_badge(state)}) | "
                f"默认活跃={cfg_p.get('active') or '-'} | 就绪={ready_n}/{len(rows)}"
            )
        )
    print(i18n.tr(f"Cookie 文件: {target_cookie_file} ({pal.ok('存在') if target_cookie_file.exists() else pal.warn('不存在')})"))
    print(
        i18n.tr(
            f"Cookie 状态: 共 {health['total_keys']} 个键 | "
            f"核心登录={pal.ok('完整') if health['core_ok'] else pal.warn('不完整')} | "
            f"WebChannel签名={pal.ok('可用') if health['signing_ok'] else pal.warn('不可用')}"
        )
    )
    auto_lbl = i18n.tr("(自动)")
    if not state.get("synced_at"):
        print(pal.warn("同步缓存: 尚未初始化（请运行 `agx login` 完成首次同步）"))
        print(
            i18n.tr(
                f"默认配置: 模型={pal.model(default_model_label)} | input={defaults['model']} | "
                f"mode_id={defaults['mode_id'] or auto_lbl} | "
                f"effort={defaults['effort']} | mode={defaults['mode']} | feature={defaults['feature_mode']}"
            )
        )
        return 0

    logged_in = bool(state.get("logged_in"))
    print(
        i18n.tr(
            f"上次同步: {pal.meta(str(state.get('synced_at', '')))} | 登录状态: {pal.ok('已登录') if logged_in else pal.warn('未登录')}"
        )
    )
    if state.get("email") or state.get("gaia_id"):
        print(
            i18n.tr(
                f"账号标识: email={mask_secret(state.get('email', ''), args.show_secrets)} | "
                f"authuser={state.get('authuser', '0')} | rpc_prefix={state.get('rpc_prefix', DEFAULT_RPC_PREFIX)}"
            )
        )
    print(
        i18n.tr(
            f"默认配置: 模型={pal.model(default_model_label)} | input={defaults['model']} | "
            f"mode_id={defaults['mode_id'] or auto_lbl} | "
            f"effort={defaults['effort']} | mode={defaults['mode']} | feature={defaults['feature_mode']}"
        )
    )
    last_conv = state.get("last_conversation")
    if isinstance(last_conv, dict) and last_conv.get("conversationId"):
        print(
            i18n.tr(
                f"最近会话: {pal.meta('conversationId=' + str(last_conv.get('conversationId')))} | "
                f"{pal.meta('parentRequestId=' + str(last_conv.get('parentRequestId', '-')))} | "
                f"{pal.meta('parentResponseId=' + str(last_conv.get('parentResponseId', '-')))}"
            )
        )
    else:
        print(i18n.tr(f"最近会话: {pal.meta('(无)')}"))
    return 0


def cmd_models(args: argparse.Namespace) -> int:
    """查看实时账号可用模型（如 4 Carbon / 4 Neon / 4 Hydrogen）、默认配置与全部参数表。"""
    import account_pool as _ap

    pal = get_palette(args)
    acct_arg = getattr(args, "account", None)
    slot = _resolve_cli_slot(acct_arg)
    cookie_str = load_cookie() if slot.is_legacy_root else slot.cookie_str
    state = load_state() if slot.is_legacy_root else dict(slot.state)
    if not state.get("synced_at"):
        state = perform_sync(
            cookie_file=None if slot.is_legacy_root else slot.cookie_file,
            state_file=slot.state_file,
            write_env=slot.is_legacy_root or slot.is_active,
            allow_unauth=args.allow_unauth,
            palette=pal,
        )
        if not slot.is_legacy_root and state.get("logged_in"):
            _ap.save_slot_runtime_state(slot, state, cookie_str=cookie_str, persist_conversation=True)
        print("")
    elif args.refresh or not state.get("available_models"):
        models = fetch_available_models(
            cookie_str=cookie_str,
            bl=str(state.get("bl") or DEFAULT_BL),
            f_sid=str(state.get("f_sid") or ""),
            snlm0e=str(state.get("snlm0e") or ""),
            rpc_prefix=str(state.get("rpc_prefix") or DEFAULT_RPC_PREFIX),
        )
        if models:
            state["available_models"] = models
            if slot.is_legacy_root:
                save_state(state)
            else:
                _ap.save_slot_runtime_state(slot, state, cookie_str=cookie_str, persist_conversation=True)

    if not acct_arg and _ap.has_pool_accounts():
        merged_pool_models = _ap.merge_pool_available_models()
        if merged_pool_models:
            state = dict(state)
            state["available_models"] = merged_pool_models

    defaults = get_effective_defaults(state)
    models = state.get("available_models", [])
    default_model_label = _resolve_default_model_label(defaults, state)

    print(pal.header("当前默认配置 (用 `agx use ...` 修改)"))
    auto_lbl = i18n.tr("(自动)")
    print(
        i18n.tr(
            f"  模型={pal.model(default_model_label)} | input={defaults['model']} | "
            f"mode_id={defaults['mode_id'] or auto_lbl} | "
            f"effort={defaults['effort']} | mode={defaults['mode']} | feature={defaults['feature_mode']}"
        )
    )

    print("")
    if isinstance(models, list) and models:
        print(pal.header(f"当前账号实时可用模型 (otAQ7b, 共 {len(models)} 个)"))
        for item in models:
            disp = model_display_name_from_record(item)
            aliases = model_short_aliases(item)
            alias_str = f"-m {' / '.join(aliases)}" if aliases else ""
            cat_tag = item.get("mode_category") or "UNSPECIFIED"
            mid = item.get("id", "")
            print(f"  - {pal.model(f'{disp:14s}')}  {pal.ok(f'{alias_str:24s}')}  {pal.meta(f'[{mid} | {cat_tag}]')}")
    else:
        print(pal.warn("当前未获取到账号实时模型列表，可运行 `agx sync` 刷新。"))

    cat_to_live_names: dict[str, list[str]] = {}
    if isinstance(models, list):
        for item in models:
            if isinstance(item, dict) and item.get("mode_category"):
                cat_to_live_names.setdefault(str(item["mode_category"]), []).append(
                    model_display_name_from_record(item)
                )

    print("")
    print(pal.header("支持的 --model / -m 模型类别别名（含真实模型代号直选）"))
    for alias, (enum_name, proto_num) in MODE_CATEGORY_SPECS.items():
        live_names = cat_to_live_names.get(enum_name, [])
        live_suffix = i18n.tr(f"  当前账号: {', '.join(live_names)}") if live_names else ""
        print(
            f"  - {alias:14s} -> {enum_name} (525001261.field 15 = {proto_num})"
            f"{pal.model(live_suffix)}"
        )

    print("")
    print(pal.header("支持的 --effort / -e 思考强度档位"))
    for alias, (enum_name, proto_num) in EFFORT_SPECS.items():
        print(f"  - {alias:14s} -> {enum_name} (525001261.field 16 = {proto_num})")
    return 0


def cmd_use(args: argparse.Namespace) -> int:
    """设置或重置持久化的默认模型、effort、传输模式与 Agent 子模式。"""
    pal = get_palette(args)
    state = load_state()

    if args.reset:
        with _state_flock():
            state = load_state()
            state.pop("defaults", None)
            save_state(state)
            save_env_file(state)
        try:
            import user_config as _uc

            _uc.clear_disk_defaults_keys(None)
        except Exception:  # noqa: BLE001
            pass
        eff = get_effective_defaults(state)
        label = _resolve_default_model_label(eff, state)
        print(
            i18n.tr(
                f"{pal.ok('已重置为内置默认配置:')} 模型={pal.model(label)} | "
                f"effort={eff['effort']} | mode={eff['mode']} | feature={eff['feature_mode']}"
            )
        )
        return 0

    saved = dict(state.get("defaults", {})) if isinstance(state.get("defaults"), dict) else {}
    changed = False
    touched_keys: set[str] = set()

    if args.model is not None or args.mode_id is not None:
        m_val = args.model if args.model is not None else saved.get("model", BUILTIN_DEFAULTS["model"])
        if args.mode_id is not None:
            id_val = "" if args.mode_id.strip().lower() in ("", "auto", "none", "clear") else args.mode_id.strip()
        elif args.model is not None:
            id_val = ""
        else:
            id_val = saved.get("mode_id", "")

        resolve_model_spec(m_val, id_val, state)
        if args.model is not None:
            saved["model"] = args.model.strip()
            touched_keys.add("model")
        saved["mode_id"] = id_val
        touched_keys.add("mode_id")
        changed = True

    if args.effort is not None:
        resolve_effort_spec(args.effort)
        saved["effort"] = args.effort.strip()
        touched_keys.add("effort")
        changed = True

    if args.mode is not None:
        saved["mode"] = args.mode
        touched_keys.add("mode")
        changed = True

    if args.feature_mode is not None:
        norm_fm_arg = normalize_feature_mode_setting(args.feature_mode)
        saved["feature_mode"] = norm_fm_arg
        saved["feature_mode_explicit"] = norm_fm_arg != "auto"
        touched_keys.update(("feature_mode", "feature_mode_explicit"))
        changed = True

    if args.routing_variant_id is not None:
        saved["routing_variant_id"] = args.routing_variant_id.strip()
        touched_keys.add("routing_variant_id")
        changed = True

    if changed:
        with _state_flock():
            fresh_st = load_state()
            fresh_saved = dict(fresh_st.get("defaults", {})) if isinstance(fresh_st.get("defaults"), dict) else {}
            for tk in touched_keys:
                if tk in saved:
                    fresh_saved[tk] = saved[tk]
            fresh_st["defaults"] = fresh_saved
            save_state(fresh_st)
            save_env_file(fresh_st)
            state = fresh_st
        try:
            import user_config as _uc

            _uc.clear_disk_defaults_keys(touched_keys)
        except Exception:  # noqa: BLE001
            pass

    eff = get_effective_defaults(state)
    label = _resolve_default_model_label(eff, state)
    prefix = pal.ok("已更新默认配置:") if changed else pal.header("当前默认配置:")
    auto_lbl = i18n.tr("(自动)")
    print(
        i18n.tr(
            f"{prefix} 模型={pal.model(label)} | input={eff['model']} | "
            f"mode_id={eff['mode_id'] or auto_lbl} | "
            f"effort={eff['effort']} | mode={eff['mode']} | feature={eff['feature_mode']}"
        )
    )
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    """处理 chat 子命令（支持直接传提示词或 `-`/`--interactive` 进入交互模式）。"""
    if getattr(args, "interactive", False):
        return cmd_repl(args)
    pal = get_palette(args)
    output_fmt = str(getattr(args, "output_format", "text") or "text").lower()
    is_structured_out = output_fmt in ("json", "ndjson")

    prompt = args.prompt
    raw_conv_arg = getattr(args, "conversation_id", None)
    # 解歧 `agx chat -r "提示词"`：当 -r (nargs='?') 误吞了唯一位置提示词且并非会话标识时自动回填
    if (
        prompt is None
        and isinstance(raw_conv_arg, str)
        and raw_conv_arg
        and raw_conv_arg != "__PICK__"
        and not raw_conv_arg.startswith("__PICK__:")
        and sys.stdin.isatty()
    ):
        import interactive_support as _isup

        if not _isup.is_direct_conversation_ref(raw_conv_arg):
            prompt = raw_conv_arg
            args.prompt = prompt
            args.conversation_id = "__PICK__"
            raw_conv_arg = "__PICK__"

    if prompt is None or prompt == "-":
        if sys.stdin.isatty():
            print(i18n.tr('请提供提示词，例如: agx chat "你好"，或通过管道传入。'), file=sys.stderr)
            return 1
        prompt = sys.stdin.read().strip()
    if not prompt:
        print(i18n.tr("提示词不能为空。"), file=sys.stderr)
        return 1

    import account_pool as _ap

    pref_acct = str(getattr(args, "account", None) or "").strip()
    use_pool = _ap.has_pool_accounts() or bool(pref_acct)
    pool_candidates: list[Any] = []
    active_slot: Any = None

    if use_pool:
        base_defaults = get_effective_defaults(load_state())
        req_model = str(getattr(args, "model", None) or base_defaults["model"]).strip()
        req_mode_id = str(
            getattr(args, "mode_id", None)
            or ("" if getattr(args, "model", None) is not None else base_defaults["mode_id"])
        ).strip()
        pool_candidates = _ap.select_candidate_slots(
            requested_model=req_model,
            mode_id=req_mode_id,
            preferred_account=pref_acct,
        )
        if not pool_candidates:
            err_msg = _describe_pool_selection_error(req_model, req_mode_id, pref_acct)
            if is_structured_out:
                err_payload: dict[str, Any] = {
                    "ok": False,
                    "http_status": "400",
                    "channel": str(getattr(args, "mode", None) or base_defaults.get("mode") or "webchannel"),
                    "elapsed": 0.0,
                    "telemetry": {},
                    "model": req_model,
                    "conversation_id": "",
                    "request_id": "",
                    "response_id": "",
                    "text": "",
                    "display_text": "",
                    "thoughts": [],
                    "status_updates": [],
                    "code_blocks": [],
                    "rendered_svgs": [],
                    "generated_images": [],
                    "interactive_prompts": [],
                    "errors": [{"code": 400, "message": err_msg}],
                    "timed_out": False,
                }
                if output_fmt == "ndjson":
                    err_payload["event"] = "final"
                print(json.dumps(err_payload, ensure_ascii=False, indent=None if output_fmt == "ndjson" else 2), flush=True)
            else:
                print(pal.error(err_msg), file=sys.stderr)
            return 1
        active_slot = pool_candidates[0]
        cookie_str = active_slot.cookie_str
        state = _decorate_slot_state(active_slot)
    else:
        cookie_str = load_cookie()
        state = load_state()

    if (not cookie_str or not state.get("logged_in")) and not args.allow_unauth and sys.stdin.isatty() and not use_pool:
        try:
            import chrome_cookie as _cc

            ok_boot, boot_ck, boot_st = _cc.bootstrap_chrome_login(palette=pal, quiet=is_structured_out)
            if ok_boot:
                cookie_str, state = boot_ck, boot_st
        except Exception:  # noqa: BLE001
            pass

    if args.auto_sync or not state.get("synced_at"):
        if active_slot is not None and not active_slot.is_legacy_root:
            synced = perform_sync(
                cookie_file=active_slot.cookie_file,
                state_file=active_slot.state_file,
                write_env=active_slot.is_active,
                allow_unauth=args.allow_unauth,
                palette=pal,
                quiet=is_structured_out,
            )
            _ap.save_slot_runtime_state(active_slot, synced, cookie_str=cookie_str, persist_conversation=True)
            state = _decorate_slot_state(active_slot, synced)
        else:
            state = perform_sync(allow_unauth=args.allow_unauth, palette=pal, quiet=is_structured_out)
        if not is_structured_out:
            print("")

    if not state.get("logged_in") and not args.allow_unauth:
        print(
            i18n.tr(
                "当前状态为未登录。请先运行 `agx login` 自动连接本机 Chrome（或从剪贴板导入），"
                "或传入 --allow-unauth 仅做协议层探活。"
            ),
            file=sys.stderr,
        )
        return 1

    if getattr(args, "conversation_id", None):
        try:
            import interactive_support as _isup

            conv_target = str(args.conversation_id)
            if conv_target == "__PICK__" or conv_target.startswith("__PICK__:"):
                if not sys.stdin.isatty() or is_structured_out:
                    print(
                        pal.error("非交互模式或 JSON 输出下 `-r/--resume` 必须显式指定会话 ID、网页 URL 或分享短链。"),
                        file=sys.stderr,
                    )
                    return 1
                pick_q = conv_target.split(":", 1)[1] if ":" in conv_target else ""
                chosen_cid = _isup.run_conversation_picker_cli(state, cookie_str, pal, query=pick_q)
                if not chosen_cid:
                    print(pal.warn("已取消选择历史会话。"), file=sys.stderr)
                    return 1
                conv_target = chosen_cid

            need_turns = not (getattr(args, "parent_request_id", None) and getattr(args, "parent_response_id", None))
            resolved = _isup.resolve_conversation_target(
                conv_target,
                state,
                cookie_str,
                load_turns=need_turns,
                history_limit=4,
            )
            args.conversation_id = resolved["conversation_id"]
            if not getattr(args, "parent_request_id", None) and resolved.get("parent_request_id"):
                args.parent_request_id = resolved["parent_request_id"]
            if not getattr(args, "parent_response_id", None) and resolved.get("parent_response_id"):
                args.parent_response_id = resolved["parent_response_id"]
            if resolved.get("source") != "direct_id" and not is_structured_out:
                title_part = f" ({resolved['title']})" if resolved.get("title") else ""
                print(pal.meta(f"已定位历史会话: {args.conversation_id}{title_part}"), flush=True)
        except Exception as exc:  # noqa: BLE001
            print(pal.error(f"解析目标会话失败: {exc}"), file=sys.stderr)
            return 1

    try:
        import interactive_support as _isup

        prompt, attached_files = _isup.expand_at_file_references(prompt)
        text_files = [x for x in attached_files if x.get("kind") not in ("image", "media")]
        media_files = [x for x in attached_files if x.get("kind") in ("image", "media")]
        if text_files and not is_structured_out:
            names = ", ".join(f"{x['ref']} ({x['bytes']}B)" for x in text_files)
            print(pal.meta(f"已内联本地文件: {names}"), flush=True)
    except Exception as exc:  # noqa: BLE001
        print(pal.error(f"读取 @file 附件失败: {exc}"), file=sys.stderr)
        return 1

    attachments: list[dict[str, Any]] = []
    if media_files and not is_structured_out:
        while True:
            try:
                attachments = upload_media_attachments(media_files, state, cookie_str)
                cookie_str = str(state.get("_refreshed_cookie") or cookie_str)
                names = ", ".join(f"{x['ref']} ({x['bytes']}B)" for x in media_files)
                print(pal.meta(f"已上传媒体附件: {names}"), flush=True)
                break
            except ScottyUploadError as exc:
                can_fo, reason = _ap.classify_failover_error(scotty_status=exc.status_code)
                if use_pool and can_fo and active_slot is not None:
                    _ap.record_account_failure(active_slot.name, reason)
                    if len(pool_candidates) > 1:
                        prev_name = active_slot.name
                        pool_candidates = pool_candidates[1:]
                        active_slot = pool_candidates[0]
                        state = _decorate_slot_state(active_slot)
                        cookie_str = active_slot.cookie_str
                        print(
                            pal.warn(
                                f"[账号池故障转移] 槽位 `{prev_name}` 上传媒体遇到 HTTP {reason}，正在切换至 `{active_slot.name}` 重传..."
                            ),
                            flush=True,
                        )
                        continue
                print(pal.error(f"上传媒体附件失败: {exc}"), file=sys.stderr)
                return 1
            except Exception as exc:  # noqa: BLE001
                print(pal.error(f"上传媒体附件失败: {exc}"), file=sys.stderr)
                return 1

    defaults = get_effective_defaults(state)
    transport = resolve_effective_transport(args.mode, defaults, cookie_str)

    if output_fmt in ("json", "ndjson"):
        emitted_text = ""
        seen_thoughts: set[str] = set()
        seen_statuses: set[str] = set()

        def _ndjson_frame(snap: dict[str, Any], _raw: dict[str, Any]) -> None:
            nonlocal emitted_text
            if output_fmt != "ndjson":
                return
            for th in snap.get("thoughts") or []:
                s = str(th).strip()
                if s and s not in seen_thoughts:
                    seen_thoughts.add(s)
                    print(json.dumps({"event": "thought", "text": s}, ensure_ascii=False), flush=True)
            for st in snap.get("status_updates") or []:
                s = str(st).strip()
                if s and s not in seen_statuses:
                    seen_statuses.add(s)
                    print(json.dumps({"event": "status", "text": s}, ensure_ascii=False), flush=True)
            cur_t = str(snap.get("text") or "")
            if cur_t and len(cur_t) > len(emitted_text):
                delta = cur_t[len(emitted_text):] if cur_t.startswith(emitted_text) else cur_t
                emitted_text = cur_t
                print(json.dumps({"event": "text_delta", "delta": delta}, ensure_ascii=False), flush=True)

        conv_id_arg = str(getattr(args, "conversation_id", None) or "")
        parent_req_arg = str(getattr(args, "parent_request_id", None) or "")
        parent_resp_arg = str(getattr(args, "parent_response_id", None) or "")
        if getattr(args, "cont", False) and not conv_id_arg:
            last = state.get("last_conversation", {})
            if isinstance(last, dict):
                conv_id_arg = str(last.get("conversationId") or "")
                parent_req_arg = parent_req_arg or str(last.get("parentRequestId") or "")
                parent_resp_arg = parent_resp_arg or str(last.get("parentResponseId") or "")

        try:
            res = stream_gemini_turn_pooled(
                prompt,
                state,
                cookie_str,
                preferred_account=pref_acct,
                media_items=media_files or None,
                attachments=attachments or None,
                model=getattr(args, "model", None),
                mode_id=getattr(args, "mode_id", None),
                effort=getattr(args, "effort", None),
                transport=transport,
                feature_mode=getattr(args, "feature_mode", None),
                routing_variant_id=getattr(args, "routing_variant_id", None),
                conversation_id=conv_id_arg,
                parent_request_id=parent_req_arg,
                parent_response_id=parent_resp_arg,
                dm=bool(getattr(args, "dm", False)),
                timeout=int(getattr(args, "timeout", None) or _get_effective_stream_timeout()),
                allow_unauth=bool(getattr(args, "allow_unauth", False)),
                persist_conversation=True,
                on_frame=_ndjson_frame if output_fmt == "ndjson" else None,
            )
        except Exception as exc:  # noqa: BLE001
            res = {
                "ok": False,
                "http_status": "502",
                "summary": {"errors": [{"code": 502, "message": str(exc)}], "text": "", "thoughts": []},
                "elapsed": 0.0,
                "timed_out": False,
            }
        summary = res.get("summary") or {}
        raw_ans = str(summary.get("text") or "")
        disp_ans = str(summary.get("display_text") if summary.get("display_text") is not None else raw_ans)
        payload = {
            "event": "final" if output_fmt == "ndjson" else None,
            "ok": bool(res.get("ok")),
            "http_status": res.get("http_status") or "",
            "channel": res.get("channel") or transport,
            "elapsed": round(float(res.get("elapsed") or 0.0), 3),
            "telemetry": res.get("telemetry") or summary.get("telemetry") or {},
            "model": summary.get("modelAttributionName") or (res.get("meta") or {}).get("model_display") or "",
            "conversation_id": summary.get("conversationId") or "",
            "request_id": summary.get("requestId") or "",
            "response_id": summary.get("responseId") or "",
            "text": raw_ans,
            "display_text": disp_ans,
            "thoughts": list(summary.get("thoughts") or []),
            "status_updates": list(summary.get("status_updates") or []),
            "code_blocks": extract_code_blocks(raw_ans),
            "rendered_svgs": (
                [{k: v for k, v in it.items() if k != "png_base64"} for it in __import__("svg_render").render_svgs_for_return(raw_ans)]
                if ("<svg" in raw_ans.lower() or "image/svg+xml" in raw_ans.lower())
                else []
            ),
            "generated_images": list(summary.get("generated_images") or []),
            "interactive_prompts": list(summary.get("interactive_prompts") or []),
            "errors": list(summary.get("errors") or []),
            "timed_out": bool(res.get("timed_out")),
        }
        if output_fmt == "json":
            payload.pop("event", None)
        print(json.dumps(payload, ensure_ascii=False, indent=None if output_fmt == "ndjson" else 2), flush=True)
        return 0 if payload["ok"] else 1

    cur_prompt = prompt
    cur_attachments: list[dict[str, Any]] | None = attachments or None
    chrome_turn_retried = False
    did_pool_failover = False
    while True:
        eff_persist = not did_pool_failover
        result_out: dict[str, Any] = {}
        if transport == "http":
            rc = chat_http_mode(
                cur_prompt,
                args,
                state,
                cookie_str,
                result_out=result_out,
                attachments=cur_attachments,
                persist_conversation=eff_persist,
            )
        else:
            rc = chat_webchannel_mode(
                cur_prompt,
                args,
                state,
                cookie_str,
                result_out=result_out,
                attachments=cur_attachments,
                persist_conversation=eff_persist,
            )
        summary = result_out.get("summary") if isinstance(result_out, dict) else None
        if (
            rc != 0
            and not chrome_turn_retried
            and not args.allow_unauth
            and isinstance(summary, dict)
            and _has_auth_expiry_error(summary, str(result_out.get("http_status") or ""))
        ):
            try:
                slot_cf = Path(str(state["_cookie_file"])).expanduser() if state.get("_cookie_file") else None
                slot_sf = Path(str(state["_state_file"])).expanduser() if state.get("_state_file") else None
                slot_prof = (
                    Path(str(state["_account_dir"])).expanduser() / "cdp-profile"
                    if state.get("_account_dir")
                    else None
                )
                ref_ok, new_ck, new_st = _try_auto_refresh_session(
                    state,
                    cookie_file=slot_cf,
                    state_file=slot_sf,
                    profile_dir=slot_prof,
                    expected_email=str(state.get("email") or "").strip(),
                )
                if ref_ok and new_ck:
                    chrome_turn_retried = True
                    cookie_str = new_ck
                    state.update(new_st)
                    state["_refreshed_cookie"] = new_ck
                    print(pal.ok("[自动续期] 已刷新最新会话 Cookie，正在自动重试..."), flush=True)
                    continue
            except Exception:  # noqa: BLE001
                pass

        if rc != 0 and use_pool and active_slot is not None:
            emitted_any = bool(str(result_out.get("emitted_text") or "").strip()) or bool(
                isinstance(summary, dict) and str(summary.get("text") or "").strip()
            )
            can_fo, reason = _ap.classify_failover_error(
                result={
                    "ok": False,
                    "http_status": str(result_out.get("http_status") or ""),
                    "summary": summary if isinstance(summary, dict) else {},
                    "timed_out": bool(result_out.get("timed_out")),
                }
            )
            if can_fo:
                _ap.record_account_failure(active_slot.name, reason)
                if not emitted_any and len(pool_candidates) > 1:
                    prev_name = active_slot.name
                    pool_candidates = pool_candidates[1:]
                    active_slot = pool_candidates[0]
                    state = _decorate_slot_state(active_slot)
                    cookie_str = active_slot.cookie_str
                    chrome_turn_retried = False
                    did_pool_failover = True
                    args.cont = False
                    args.conversation_id = None
                    args.parent_request_id = None
                    args.parent_response_id = None
                    print(
                        pal.warn(
                            f"[账号池故障转移] 槽位 `{prev_name}` 遇到错误 {reason}，正在切换至 `{active_slot.name}` 重试..."
                        ),
                        flush=True,
                    )
                    if media_files and cur_attachments is not None:
                        try:
                            cur_attachments = upload_media_attachments(media_files, state, cookie_str)
                            cookie_str = str(state.get("_refreshed_cookie") or cookie_str)
                        except Exception as exc:  # noqa: BLE001
                            print(pal.error(f"备用槽位重传媒体附件失败: {exc}"), file=sys.stderr)
                            return 1
                    continue

        if rc == 0 and use_pool and active_slot is not None and not active_slot.is_legacy_root:
            _ap.record_account_success(active_slot.name)
            _ap.save_slot_runtime_state(
                active_slot,
                state,
                cookie_str=str(state.get("_refreshed_cookie") or "") or None,
                persist_conversation=eff_persist,
            )

        if rc != 0 or not isinstance(summary, dict) or not sys.stdin.isatty() or getattr(args, "raw", False):
            return rc
        prompts = summary.get("interactive_prompts") or []
        try:
            import interactive_support as _isup

            if not _isup.has_blocking_prompt(prompts):
                return rc
            chosen_reply = _isup.run_interactive_picker_cli(prompts, pal, only_blocking=True)
        except Exception:  # noqa: BLE001
            return rc
        if not chosen_reply:
            return rc
        if summary.get("conversationId"):
            args.conversation_id = str(summary["conversationId"])
        if summary.get("requestId"):
            args.parent_request_id = str(summary["requestId"])
        if summary.get("responseId"):
            args.parent_response_id = str(summary["responseId"])
        args.cont = False
        cur_prompt = chosen_reply
        cur_attachments = None
        print(pal.accent("\n" + i18n.tr("❯ 已提交选择，正在继续对话…") + "\n"), flush=True)


def parse_maziqc_conversations(parsed: Any) -> tuple[list[dict[str, Any]], str]:
    """对齐 vLefie.js _.ayc / _.kle：解析 MaZiqc 会话列表（field 3 -> index 2，仅当长度 <= 2 时回退 index 0）。"""
    if not isinstance(parsed, list):
        return [], ""

    next_page_token = str(parsed[1]) if len(parsed) > 1 and isinstance(parsed[1], str) else ""
    raw_convs: Any = None
    if len(parsed) > 2:
        raw_convs = parsed[2] if isinstance(parsed[2], list) else []
    elif len(parsed) > 0 and isinstance(parsed[0], list):
        raw_convs = parsed[0]

    convs: list[dict[str, Any]] = []
    if isinstance(raw_convs, list):
        for item in raw_convs:
            if not isinstance(item, list) or not item:
                continue
            cid = str(item[0] or "").strip() if len(item) > 0 else ""
            title = str(item[1] or "").strip() if len(item) > 1 and item[1] is not None else "(无标题)"
            pinned = bool(item[2]) if len(item) > 2 and item[2] is not None else False
            if cid:
                convs.append({"id": cid, "title": title or "(无标题)", "pinned": pinned})
    return convs, next_page_token


def cmd_list(args: argparse.Namespace) -> int:
    """处理 list 子命令：调用 batchexecute MaZiqc 列出 Agent 会话（或 --all 全部会话，含置顶会话）。"""
    pal = get_palette(args)
    cookie_str = load_cookie()
    state = load_state()
    if (not cookie_str or not state.get("logged_in")) and not args.allow_unauth and sys.stdin.isatty():
        try:
            import chrome_cookie as _cc

            ok_b, boot_ck, boot_st = _cc.bootstrap_chrome_login(palette=pal, quiet=False)
            if ok_b:
                cookie_str, state = boot_ck, boot_st
                print("")
        except Exception:  # noqa: BLE001
            pass

    if not state.get("synced_at") and (cookie_str or args.allow_unauth):
        state = perform_sync(allow_unauth=args.allow_unauth, palette=pal)
        print("")

    if not state.get("logged_in") and not args.allow_unauth:
        print(i18n.tr("当前状态为未登录，请先执行 `agx login` 或加 --allow-unauth 探活。"), file=sys.stderr)
        return 1

    import interactive_support as _isup

    res = _isup.fetch_account_conversations(
        state,
        cookie_str,
        limit=args.limit,
        include_all=bool(args.all),
        timeout=20,
        allow_interactive_bootstrap=(not args.allow_unauth and sys.stdin.isatty()),
    )
    http_status = str(res.get("http_status") or "000")
    print(f"{pal.meta('HTTP 状态:')} {pal.ok(http_status) if http_status == '200' else pal.error(http_status)}")
    if res.get("refreshed_from_chrome"):
        print(pal.ok("检测到旧 Cookie 已轮换，已自动从本机 Chrome 刷新登录态。"))
    if res.get("auth_expired") and not args.allow_unauth:
        print(
            pal.error("当前 Google 登录 Cookie 已过期失效，MaZiqc 未返回会话。")
            + pal.warn("（请执行一次 `agx login` 自动连接本机 Chrome）"),
            file=sys.stderr,
        )
        return 1

    convs = list(res.get("conversations") or [])
    next_token = str(res.get("next_page_token") or "")
    label = i18n.tr("全部会话") if args.all else i18n.tr("Agent 会话")
    print(pal.header(f"获取到 {label} 列表 ({len(convs)} 条):"))
    for item in convs:
        pin_tag = pal.warn(" [置顶]") if item.get("pinned") else ""
        raw_t = str(item.get("title") or "")
        disp_t = i18n.tr("(无标题)") if raw_t in ("", "(无标题)") else raw_t
        print(f"  - {pal._wrap('2', str(item['id']))}: {disp_t}{pin_tag}")
    if next_token:
        print(pal.meta(f"  (还有更多会话，nextPageToken={mask_secret(next_token, False)})"))
    return 0 if http_status == "200" else 1


REPL_EFFORT_CYCLE = ("high", "medium", "low", "auto")
REPL_THINK_CYCLE = ("expanded", "compact", "off")
REPL_MARKDOWN_CYCLE = ("auto", "plain", "raw")
REPL_SLASH_COMMANDS: tuple[tuple[str, str], ...] = (
    ("/help", "查看交互命令与快捷键帮助"),
    ("/model", "查看或切换模型（如 /model carbon）"),
    ("/m", "/model 的简写"),
    ("/effort", "查看或切换思考强度（auto/low/medium/high/max）"),
    ("/e", "/effort 的简写"),
    ("/think", "切换思考显示（expanded/compact/off）"),
    ("/thinking", "/think 的别名"),
    ("/markdown", "切换排版模式（auto/plain/raw）"),
    ("/md", "/markdown 的简写"),
    ("/mode", "切换传输通道（http/webchannel）"),
    ("/feature", "切换 Agent 子模式（auto/remy/janus/vesper/chat）"),
    ("/gateway", "Vertex AI 网关控制（start/stop/status/key/snippet/copy）"),
    ("/gw", "/gateway 的简写"),
    ("/key", "查看或生成 Vertex AI 网关 API Key"),
    ("/copy", "复制最近一次回复，或 /copy <编号|code> 复制指定代码块"),
    ("/export", "将当前会话导出为本地 Markdown 文件（如 /export ./note.md）"),
    ("/new", "清空会话坐标，开启全新对话"),
    ("/continue", "恢复最近会话，或接续指定会话ID/网页URL/分享链接"),
    ("/resume", "/continue 的别名"),
    ("/pick", "打开或按编号选择最近一轮的交互选项/确认卡片"),
    ("/save", "将当前模型与 effort 保存为全局默认"),
    ("/models", "列出当前账号实时可用模型"),
    ("/account", "查看或切换当前交互绑定的账号池槽位（/account [list|auto|名称]）"),
    ("/status", "查看当前交互状态与会话信息"),
    ("/history", "查看本轮交互提问历史"),
    ("/list", "从服务端拉取近期 Agent 会话列表"),
    ("/sync", "重新抓取页面配置、XSRF 与实时模型"),
    ("/lang", "查看或切换界面语言（auto/en/zh-CN/zh-TW/ja/ko/es/fr/de）"),
    ("/clear", "清屏并重绘欢迎卡片"),
    ("/exit", "退出交互模式"),
    ("/quit", "退出交互模式"),
    ("/q", "退出交互模式"),
)
KNOWN_SUBCOMMANDS = frozenset({
    "login",
    "account",
    "accounts",
    "set-cookie",
    "sync",
    "status",
    "models",
    "use",
    "config",
    "lang",
    "chat",
    "list",
    "resume",
    "mcp-serve",
    "mcp-http",
    "_mcp-worker",
    "repl",
    "tui",
    "gateway",
    "gw",
    "serve",
    "connect",
    "launch",
    "wrap",
    "mcp-agent",
})


def _ensure_history_file() -> None:
    """安全初始化或收紧 REPL 历史文件权限为 0600。"""
    REPL_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not REPL_HISTORY_FILE.exists():
        write_secret_file(REPL_HISTORY_FILE, "")
    else:
        os.chmod(REPL_HISTORY_FILE, 0o600)


def _unwrap_multiline_input(raw_text: str) -> str:
    """剥离多行块包裹的成对三引号（若存在）。"""
    stripped = raw_text.strip()
    if stripped.startswith('"""') and stripped.endswith('"""') and len(stripped) >= 6:
        inner = stripped[3:-3]
        if inner.startswith("\n"):
            inner = inner[1:]
        if inner.endswith("\n"):
            inner = inner[:-1]
        return inner
    return raw_text


class ReplSession:
    """Claude Code 风格交互式 REPL 会话状态容器与斜杠命令路由器。"""

    def __init__(
        self,
        args: argparse.Namespace,
        state: dict[str, Any],
        cookie_str: str,
        pal: AnsiPalette,
    ) -> None:
        self.args = args
        self.state = state
        self.cookie_str = cookie_str
        self.pal = pal
        self.color_mode = getattr(args, "color", "auto") or "auto"

        defaults = get_effective_defaults(state)
        self.model: str = args.model if getattr(args, "model", None) is not None else defaults["model"]
        if getattr(args, "mode_id", None) is not None:
            raw_mid = str(args.mode_id).strip()
            self.mode_id = "" if raw_mid.lower() in ("", "auto", "none", "clear") else raw_mid
        elif getattr(args, "model", None) is not None:
            self.mode_id = ""
        else:
            self.mode_id = defaults["mode_id"]

        self.effort: str = args.effort if getattr(args, "effort", None) is not None else defaults["effort"]
        self.mode: str = resolve_effective_transport(getattr(args, "mode", None), defaults, cookie_str)
        self.feature_mode: str = normalize_feature_mode_setting(
            args.feature_mode if getattr(args, "feature_mode", None) is not None else defaults["feature_mode"]
        )
        self._feature_mode_explicit: bool = bool(
            (getattr(args, "feature_mode", None) is not None and self.feature_mode != "auto")
            or (isinstance(state.get("defaults"), dict) and state["defaults"].get("feature_mode_explicit") and self.feature_mode != "auto")
        )
        self.routing_variant_id: str = (
            args.routing_variant_id
            if getattr(args, "routing_variant_id", None) is not None
            else defaults["routing_variant_id"]
        )
        self.thinking_mode: str = getattr(args, "think", "expanded") or "expanded"
        self.markdown_mode: str = getattr(args, "markdown", "auto") or "auto"
        self.timeout: int = int(getattr(args, "timeout", None) or _get_effective_stream_timeout())
        self.no_stream: bool = bool(getattr(args, "no_stream", False))
        self.allow_unauth: bool = bool(getattr(args, "allow_unauth", False))

        self.conv_id: str = str(getattr(args, "conversation_id", None) or "")
        self.parent_req_id: str = str(getattr(args, "parent_request_id", None) or "")
        self.parent_resp_id: str = str(getattr(args, "parent_response_id", None) or "")
        self.last_prompts: list[dict[str, Any]] = []
        if self.conv_id == "__PICK__" or self.conv_id.startswith("__PICK__:"):
            pick_q = self.conv_id.split(":", 1)[1] if ":" in self.conv_id else ""
            self.conv_id = ""
            try:
                import interactive_support as _isup

                chosen_cid = _isup.run_conversation_picker_cli(self.state, self.cookie_str, pal, query=pick_q)
                if chosen_cid:
                    self._attach_conversation_target(chosen_cid, print_history=True)
            except Exception as exc:  # noqa: BLE001
                print(pal.error(f"拉取历史会话失败: {exc}\n"))
        elif self.conv_id:
            self._attach_conversation_target(self.conv_id, print_history=True)
        elif getattr(args, "cont", False):
            last = state.get("last_conversation", {})
            if isinstance(last, dict) and last.get("conversationId"):
                self.conv_id = str(last["conversationId"])
                self.parent_req_id = str(last.get("parentRequestId") or "")
                self.parent_resp_id = str(last.get("parentResponseId") or "")
            else:
                print(pal.warn("提示: 本地尚无历史会话记录，已自动开启新会话。"))

        self.turns: list[dict[str, Any]] = []
        self.last_answer_text: str = ""
        self.bound_account: str = str(getattr(args, "account", None) or "").strip()

    def _attach_conversation_target(self, target: str, *, print_history: bool = True) -> bool:
        """解析任意会话 ID / URL / 分享短链，加载末轮父坐标并可选回放最近历史与交互卡片。"""
        pal = self.pal
        try:
            import interactive_support as _isup

            resolved = _isup.resolve_conversation_target(
                target,
                self.state,
                self.cookie_str,
                load_turns=True,
                history_limit=6,
            )
        except Exception as exc:  # noqa: BLE001
            print(pal.error(f"加载目标会话失败: {exc}\n"))
            return False

        self.conv_id = str(resolved["conversation_id"])
        if resolved.get("parent_request_id"):
            self.parent_req_id = str(resolved["parent_request_id"])
        if resolved.get("parent_response_id"):
            self.parent_resp_id = str(resolved["parent_response_id"])

        turns = resolved.get("turns") or []
        title_part = f" · {resolved['title']}" if resolved.get("title") else ""
        resume_line = i18n.tr(f"{pal.ok('✓')} 已接续会话: __AGX_CONV_REF__ ({len(turns)} 轮历史)").replace(
            "__AGX_CONV_REF__", f"{pal.model(self.conv_id)}{title_part}"
        )
        print(resume_line)
        self.last_prompts = []
        if print_history and turns:
            for item in turns[-3:]:
                if item.get("user_text"):
                    u_snip = str(item["user_text"]).replace("\n", " ")[:120]
                    print(f"  {pal.accent('❯')} {u_snip}")
                d_txt = str(item.get("display_text") or "").strip()
                if d_txt:
                    a_snip = d_txt.replace("\n", " ")[:180]
                    print(f"  {pal._wrap('2', '✦ ' + a_snip)}")
            last_t = turns[-1]
            if last_t.get("display_text"):
                self.last_answer_text = str(last_t["display_text"])
            self.last_prompts = list(last_t.get("interactive_prompts") or [])
            if self.last_prompts:
                print("")
                _isup.render_interactive_prompts_cli(self.last_prompts, pal)
        print("")
        return True

    def current_model_display(self) -> str:
        """解析当前会话生效的真实模型名（如 4 Carbon (ultra)）。"""
        try:
            cat_enum, _, mid = resolve_model_spec(self.model, self.mode_id, self.state)
            return format_model_display(cat_enum, mid, self.state)
        except ValueError:
            return self.model

    def cycle_effort(self) -> str:
        """按预设档位循环切换思考强度 (effort)。"""
        alias_norm = {"standard": "low", "extended": "high", "max": "high", "xhigh": "high", "deep": "high", "deep-think": "high", "unspecified": "auto"}
        cur = alias_norm.get(self.effort.strip().lower(), self.effort.strip().lower())
        idx = REPL_EFFORT_CYCLE.index(cur) if cur in REPL_EFFORT_CYCLE else -1
        self.effort = REPL_EFFORT_CYCLE[(idx + 1) % len(REPL_EFFORT_CYCLE)]
        return self.effort

    def cycle_thinking(self) -> str:
        """在 expanded -> compact -> off 之间循环切换思考显示模式。"""
        idx = REPL_THINK_CYCLE.index(self.thinking_mode) if self.thinking_mode in REPL_THINK_CYCLE else -1
        self.thinking_mode = REPL_THINK_CYCLE[(idx + 1) % len(REPL_THINK_CYCLE)]
        return self.thinking_mode

    def render_toolbar_text(self) -> str:
        """生成底部状态栏纯字符串（带 ANSI 颜色，供 prompt_toolkit 与校验复用）。"""
        sess_tag = i18n.tr(f"续聊:{self.conv_id[:12]}") if self.conv_id else i18n.tr("新会话")
        hint_tag = i18n.tr("[Shift+Tab 换effort · Ctrl+O 切换思考 · / 命令]")
        bar = (
            f" {self.current_model_display()} | effort:{self.effort} | "
            f"think:{self.thinking_mode} | {self.mode} | {sess_tag}   "
            f"{hint_tag}"
        )
        return self.pal._wrap("2", bar)

    def send_prompt(self, prompt_text: str) -> int:
        """发送一轮交互对话并在结束后更新续聊上下文与本地历史记录。"""
        try:
            import interactive_support as _isup

            prompt_text, attached_files = _isup.expand_at_file_references(prompt_text)
            text_files = [x for x in attached_files if x.get("kind") not in ("image", "media")]
            media_files = [x for x in attached_files if x.get("kind") in ("image", "media")]
            if text_files:
                names = ", ".join(f"{x['ref']} ({x['bytes']}B)" for x in text_files)
                print(self.pal.meta(f"已内联本地文件: {names}"), flush=True)
        except Exception as exc:  # noqa: BLE001
            print(self.pal.error(f"读取 @file 附件失败: {exc}\n"))
            return 1

        attachments: list[dict[str, Any]] = []
        if media_files:
            try:
                attachments = upload_media_attachments(media_files, self.state, self.cookie_str)
                self.cookie_str = load_cookie() or self.cookie_str
                names = ", ".join(f"{x['ref']} ({x['bytes']}B)" for x in media_files)
                print(self.pal.meta(f"已上传媒体附件: {names}"), flush=True)
            except Exception as exc:  # noqa: BLE001
                print(self.pal.error(f"上传媒体附件失败: {exc}\n"))
                return 1

        turn_args = argparse.Namespace(
            model=self.model,
            mode_id=self.mode_id if self.mode_id else None,
            effort=self.effort,
            mode=self.mode,
            feature_mode=self.feature_mode,
            routing_variant_id=self.routing_variant_id,
            dm=False,
            cont=False,
            conversation_id=self.conv_id or None,
            parent_request_id=self.parent_req_id or None,
            parent_response_id=self.parent_resp_id or None,
            timeout=self.timeout,
            print_curl=False,
            raw=False,
            no_stream=self.no_stream,
            show_thoughts=(self.thinking_mode == "expanded"),
            markdown=self.markdown_mode,
            color=self.color_mode,
            allow_unauth=self.allow_unauth,
        )
        result_out: dict[str, Any] = {}
        try:
            if self.mode == "http":
                rc = chat_http_mode(
                    prompt_text,
                    turn_args,
                    self.state,
                    self.cookie_str,
                    interactive=True,
                    thinking_mode=self.thinking_mode,
                    result_out=result_out,
                    attachments=attachments or None,
                )
            else:
                rc = chat_webchannel_mode(
                    prompt_text,
                    turn_args,
                    self.state,
                    self.cookie_str,
                    interactive=True,
                    thinking_mode=self.thinking_mode,
                    result_out=result_out,
                    attachments=attachments or None,
                )
        except KeyboardInterrupt:
            print(f"\n{self.pal.warn('⊘ 已中断当前生成（会话上下文保留，可继续提问）')}\n", flush=True)
            result_out["interrupted"] = True
            rc = 130

        summary = result_out.get("summary")
        if isinstance(summary, dict):
            if summary.get("display_text") or summary.get("text"):
                self.last_answer_text = str(summary.get("display_text") or summary.get("text"))
            self.last_prompts = list(summary.get("interactive_prompts") or [])
        if not result_out.get("interrupted") and isinstance(summary, dict) and summary.get("conversationId"):
            self.conv_id = str(summary["conversationId"])
            if summary.get("requestId"):
                self.parent_req_id = str(summary["requestId"])
            if summary.get("responseId"):
                self.parent_resp_id = str(summary["responseId"])

        status_flag = "interrupted" if result_out.get("interrupted") else ("ok" if rc == 0 else "error")
        self.turns.append({
            "index": len(self.turns) + 1,
            "prompt": prompt_text,
            "model": self.current_model_display(),
            "effort": self.effort,
            "elapsed": float(result_out.get("elapsed") or 0.0),
            "status": status_flag,
        })

        # 若本轮弹出阻塞式选择卡片（151 选择问卷或 154 操作确认卡）且为交互 TTY，自动进入终端选择
        if rc == 0 and not result_out.get("interrupted") and self.last_prompts and sys.stdin.isatty():
            try:
                import interactive_support as _isup

                if _isup.has_blocking_prompt(self.last_prompts):
                    chosen = _isup.run_interactive_picker_cli(self.last_prompts, self.pal, only_blocking=True)
                    if chosen:
                        print(self.pal.accent("\n" + i18n.tr("❯ 已提交选择，正在继续对话…") + "\n"), flush=True)
                        return self.send_prompt(chosen)
            except Exception:  # noqa: BLE001
                pass
        return rc

    def _print_help(self) -> None:
        pal = self.pal
        print(pal.header("交互命令与快捷键"))
        print(f"  {pal.accent('/m, /model [代号]')}      {i18n.tr('查看或热切模型（如 /m carbon、/m neon、/m hydrogen）')}")
        print(f"  {pal.accent('/e, /effort [档位]')}     {i18n.tr('切换思考强度（auto / low / medium / high / max）')}")
        print(f"  {pal.accent('/think [模式]')}          {i18n.tr('切换思考过程显示（expanded / compact / off）')}")
        print(f"  {pal.accent('/md, /markdown [模式]')}  {i18n.tr('切换去 Markdown 策略（auto / plain / raw）')}")
        print(f"  {pal.accent('/mode [通道]')}           {i18n.tr('切换通道（http / webchannel）')}")
        print(f"  {pal.accent('/feature [子模式]')}      {i18n.tr('切换 Agent 子模式（auto / remy / janus / vesper / chat）')}")
        print(f"  {pal.accent('/gw, /key [子命令]')}     {i18n.tr('查看/生成 Vertex AI 网关配置、API Key 与调用代码')}")
        print(f"  {pal.accent('/copy')}                  {i18n.tr('复制最近一次助手回复到系统剪贴板')}")
        print(f"  {pal.accent('/new')}                   {i18n.tr('开启全新会话（保留当前模型与参数）')}")
        print(f"  {pal.accent('/continue [ID/URL]')}     {i18n.tr('恢复最近会话，或接续指定 ID / 网页URL / 分享链接')}")
        print(f"  {pal.accent('/pick [编号]')}           {i18n.tr('交互选择最近一轮的选择题、确认卡或推荐追问')}")
        print(f"  {pal.accent('/save')}                  {i18n.tr('将当前模型/effort/通道保存为全局默认')}")
        print(f"  {pal.accent('/lang [代码]')}           {i18n.tr('查看或切换界面语言（auto/en/zh-CN/zh-TW/ja/ko/es/fr/de）')}")
        print(f"  {pal.accent('/models /status /list')}  {i18n.tr('查看可用模型 / 当前状态 / 远端会话列表')}")
        print(f"  {pal.accent('/history /sync /clear')}  {i18n.tr('查看本轮历史 / 刷新登录同步 / 清屏')}")
        print(f"  {pal.accent('/exit, /quit, /q')}       {i18n.tr('退出交互模式（以 // 开头可发送字面 / 文本）')}")
        print(pal.meta('  快捷键: Shift+Tab 换 effort · Ctrl+O 切换 thinking · """ 多行块 · Ctrl+C 中断流式'))
        print("")

    def handle_slash_command(self, raw_line: str) -> bool:
        """处理单个斜杠命令，返回 False 表示退出 REPL。"""
        pal = self.pal
        cmd, _, arg = raw_line.strip().partition(" ")
        cmd_l = cmd.lower()
        arg = arg.strip()

        if cmd_l in ("/exit", "/quit", "/q"):
            print(pal.meta("已退出 agx 交互模式。"))
            return False

        if cmd_l in ("/help", "/", "/?"):
            self._print_help()
            return True

        if cmd_l in ("/lang", "/language"):
            import user_config as _uc

            if not arg or arg.lower() in ("show", "list", "status"):
                cur_lang, src = i18n.resolve_ui_lang_with_source()
                raw_cfg = str(((_uc.load_raw_disk_config().get("ui") or {}).get("lang")) or "auto")
                print(pal.header("agx 界面语言设置 (CLI / TUI / MCP / 插件下拉菜单)"))
                print(pal.meta(f"当前生效语言: {cur_lang} ({i18n.LANG_DISPLAY_NAMES.get(cur_lang, cur_lang)}) | 来源={src} | 配置项 ui.lang={raw_cfg}"))
                for code in i18n.SUPPORTED_LANGS:
                    mark = pal.accent("✦") if (code == cur_lang and raw_cfg != "auto") or (code == "auto" and raw_cfg == "auto") else " "
                    eff_note = f" -> {cur_lang}" if code == "auto" else ""
                    print(f"  {mark} {pal.model(f'{code:8s}')}  {i18n.LANG_DISPLAY_NAMES.get(code, code)}{eff_note}")
                print("")
                return True
            if not i18n.is_valid_lang_choice(arg):
                valid_s = ", ".join(i18n.SUPPORTED_LANGS)
                print(pal.warn(f"不支持的语言代码 `{arg}`。可选内置语言: {valid_s}\n"))
                return True
            norm_code = i18n.normalize_lang_code(arg)
            i18n.set_ui_lang(norm_code)
            cfg_p, saved_val = _uc.set_config_value("ui.lang", norm_code)
            eff_now, _ = i18n.resolve_ui_lang_with_source()
            disp = i18n.LANG_DISPLAY_NAMES.get(eff_now, eff_now)
            print(pal.ok(f"✓ 已切换界面语言为 {saved_val} ({disp}) ({cfg_p})") + "\n")
            return True

        if cmd_l in ("/m", "/model"):
            if not arg:
                print(i18n.tr(f"当前模型: {pal.model(self.current_model_display())}"))
                models = self.state.get("available_models", [])
                if isinstance(models, list) and models:
                    for item in models:
                        disp = model_display_name_from_record(item)
                        aliases = model_short_aliases(item)
                        alias_s = " / ".join(aliases)
                        mark = pal.accent("✦ ") if disp in self.current_model_display() else "  "
                        print(f"{mark}{pal.model(f'{disp:14s}')} {pal.meta(f'(/m {alias_s})')} {pal.meta(str(item.get('id', '')))}")
                print(pal.meta(f"类别别名: {', '.join(MODE_CATEGORY_SPECS.keys())}\n"))
                return True
            try:
                cat_enum, _, mid = resolve_model_spec(arg, "", self.state)
                self.model = arg
                self.mode_id = ""
                disp = format_model_display(cat_enum, mid, self.state)
                print(i18n.tr(f"{pal.ok('✓')} 已切换模型为 {pal.model(disp)} {pal.meta(f'(effort={self.effort})')}") + "\n")
            except ValueError as exc:
                print(pal.error(f"{exc}\n"))
            return True

        if cmd_l in ("/e", "/effort"):
            if not arg:
                print(i18n.tr(f"当前 effort: {pal.model(self.effort)}  {pal.meta('(可选: auto / low / medium / high / max)')}") + "\n")
                return True
            try:
                enum_name, _ = resolve_effort_spec(arg)
                self.effort = arg
                short_e = enum_name.removeprefix("THINKING_LEVEL_")
                print(i18n.tr(f"{pal.ok('✓')} 已切换 effort 为 {pal.model(arg)} {pal.meta(f'({short_e})')}") + "\n")
            except ValueError as exc:
                print(pal.error(f"{exc}\n"))
            return True

        if cmd_l in ("/think", "/thinking"):
            if not arg:
                self.cycle_thinking()
            else:
                norm = "expanded" if arg.lower() == "on" else arg.lower()
                if norm not in REPL_THINK_CYCLE:
                    print(pal.warn("无效思考模式，可选: expanded / compact / off / on\n"))
                    return True
                self.thinking_mode = norm
            desc = i18n.tr({"expanded": "实时展开竖线思考块", "compact": "折叠为单行摘要", "off": "隐藏思考内容"}[self.thinking_mode])
            print(i18n.tr(f"{pal.ok('✓')} thinking 模式: {pal.model(self.thinking_mode)} {pal.meta(f'({desc})')}") + "\n")
            return True

        if cmd_l in ("/md", "/markdown"):
            if not arg:
                idx = REPL_MARKDOWN_CYCLE.index(self.markdown_mode) if self.markdown_mode in REPL_MARKDOWN_CYCLE else -1
                self.markdown_mode = REPL_MARKDOWN_CYCLE[(idx + 1) % len(REPL_MARKDOWN_CYCLE)]
            elif arg.lower() in REPL_MARKDOWN_CYCLE:
                self.markdown_mode = arg.lower()
            else:
                print(pal.warn("无效参数，可选: auto / plain / raw\n"))
                return True
            print(i18n.tr(f"{pal.ok('✓')} Markdown 排版模式: {pal.model(self.markdown_mode)}") + "\n")
            return True

        if cmd_l == "/mode":
            if not arg:
                self.mode = "webchannel" if self.mode == "http" else "http"
            elif arg.lower() in ("http", "webchannel"):
                self.mode = arg.lower()
            else:
                print(pal.warn("无效通道，可选: http / webchannel\n"))
                return True
            print(i18n.tr(f"{pal.ok('✓')} 传输通道切换为: {pal.model(self.mode)}") + "\n")
            return True

        if cmd_l == "/feature":
            if not arg:
                eff_now = resolve_effective_feature_mode(self.feature_mode, self.state, model=self.model, mode_id=self.mode_id)
                disp_f = f"auto ({eff_now})" if self.feature_mode == "auto" else self.feature_mode
                print(i18n.tr(f"当前 Agent 子模式: {pal.model(disp_f)} {pal.meta('(可选: auto / remy / janus / vesper / chat)')}") + "\n")
                return True
            low_f = normalize_feature_mode_setting(arg)
            if low_f != "auto" and low_f not in FEATURE_MODE_MAP:
                print(pal.warn("无效子模式，可选: auto / remy / janus / vesper / chat\n"))
                return True
            self.feature_mode = low_f
            self._feature_mode_explicit = low_f != "auto"
            eff_now = resolve_effective_feature_mode(self.feature_mode, self.state, model=self.model, mode_id=self.mode_id)
            disp_f = f"auto ({eff_now})" if self.feature_mode == "auto" else self.feature_mode
            print(i18n.tr(f"{pal.ok('✓')} Agent 子模式切换为: {pal.model(disp_f)}") + "\n")
            return True

        if cmd_l == "/new":
            self.conv_id = ""
            self.parent_req_id = ""
            self.parent_resp_id = ""
            print(pal.ok("✦ 已开启全新会话（保留当前模型、effort 与 thinking 设置）\n"))
            return True

        if cmd_l in ("/continue", "/resume"):
            try:
                import interactive_support as _isup
            except Exception:  # noqa: BLE001
                _isup = None
            target_cid = ""
            if arg and _isup is not None and _isup.is_direct_conversation_ref(arg):
                target_cid = arg
            elif _isup is not None and sys.stdin.isatty():
                picked = _isup.run_conversation_picker_cli(self.state, self.cookie_str, pal, query=arg)
                if not picked:
                    print("")
                    return True
                target_cid = picked
            elif arg:
                target_cid = arg

            if target_cid:
                ok_load = self._attach_conversation_target(target_cid, print_history=True)
                if ok_load and self.last_prompts and sys.stdin.isatty() and _isup is not None:
                    try:
                        if _isup.has_blocking_prompt(self.last_prompts):
                            chosen = _isup.run_interactive_picker_cli(self.last_prompts, pal, only_blocking=True)
                            if chosen:
                                self.send_prompt(chosen)
                    except Exception:  # noqa: BLE001
                        pass
                return True
            latest = load_state()
            last = latest.get("last_conversation", {})
            if isinstance(last, dict) and last.get("conversationId"):
                self.conv_id = str(last["conversationId"])
                self.parent_req_id = str(last.get("parentRequestId") or "")
                self.parent_resp_id = str(last.get("parentResponseId") or "")
                print(i18n.tr(f"{pal.ok('✓')} 已接续最近会话: {pal.model(self.conv_id)}") + "\n")
            else:
                print(pal.warn("本地尚无保存的历史会话坐标。\n"))
            return True

        if cmd_l == "/pick":
            if not self.last_prompts:
                print(pal.warn("当前轮次没有可选择的交互卡片或推荐追问。\n"))
                return True
            try:
                import interactive_support as _isup

                direct_idx = int(arg) if arg.isdigit() else None
                chosen = _isup.run_interactive_picker_cli(self.last_prompts, pal, direct_index=direct_idx)
                if chosen:
                    self.send_prompt(chosen)
            except Exception as exc:  # noqa: BLE001
                print(pal.error(f"交互选择失败: {exc}\n"))
            return True

        if cmd_l == "/save":
            new_defaults: dict[str, Any] = {
                "model": self.model,
                "mode_id": self.mode_id,
                "effort": self.effort,
                "mode": self.mode,
                "feature_mode": self.feature_mode,
                "feature_mode_explicit": bool(self._feature_mode_explicit and self.feature_mode != "auto"),
                "routing_variant_id": self.routing_variant_id,
            }
            with _state_flock():
                disk_st = load_state()
                base_st = disk_st if disk_st else self.state
                base_st["defaults"] = new_defaults
                self.state["defaults"] = new_defaults
                save_state(base_st)
                save_env_file(base_st)
            try:
                import user_config as _uc

                _uc.clear_disk_defaults_keys(tuple(new_defaults.keys()))
            except Exception:  # noqa: BLE001
                pass
            print(
                i18n.tr(
                    f"{pal.ok('✓')} 已持久化为全局默认: 模型={pal.model(self.current_model_display())} "
                    f"| effort={self.effort} | mode={self.mode}"
                )
                + "\n"
            )
            return True

        if cmd_l in ("/account", "/accounts"):
            import account_pool as _ap

            if not arg or arg.lower() == "list":
                cmd_account(argparse.Namespace(account_command="list", json=False, show_secrets=False, color=self.color_mode))
                bind_lbl = self.bound_account or ("自动池路由" if _ap.has_pool_accounts() else "default")
                print(pal.meta(f"  当前会话账号绑定: {bind_lbl}\n"))
                return True
            if arg.lower() in ("auto", "pool"):
                self.bound_account = ""
                slot = _resolve_cli_slot(None)
                self.state = _decorate_slot_state(slot)
                self.cookie_str = slot.cookie_str
                self.conv_id = ""
                self.parent_req_id = ""
                self.parent_resp_id = ""
                print(pal.ok("✓ 已切换为多账号池自动路由模式（遇 429 自动故障转移，已开启新会话）。\n"))
                return True
            try:
                slot = _resolve_cli_slot(arg)
                self.bound_account = "" if slot.is_legacy_root else slot.name
                self.state = _decorate_slot_state(slot)
                self.cookie_str = slot.cookie_str
                self.conv_id = ""
                self.parent_req_id = ""
                self.parent_resp_id = ""
                self.mode_id = ""
                if not _ap.account_supports_model(self.state, self.model, ""):
                    self.model = get_effective_defaults(self.state)["model"]
                badge = _ap.account_tier_badge(self.state)
                print(pal.ok(f"✓ 当前交互会话已绑定账号槽位 `{slot.name}` [{badge}]（已开启新会话）。\n"))
            except Exception as exc:  # noqa: BLE001
                print(pal.error(f"{exc}\n"))
            return True

        if cmd_l == "/models":
            cmd_models(argparse.Namespace(refresh=False, allow_unauth=self.allow_unauth, color=self.color_mode))
            print("")
            return True

        if cmd_l == "/status":
            cookies = cookie_to_dict(self.cookie_str)
            health = check_cookie_health(cookies)
            sess_desc = self.conv_id if self.conv_id else i18n.tr("新会话")
            unsynced_lbl = i18n.tr("(未同步)")
            print(pal.header("当前交互会话状态"))
            print(i18n.tr(f"  模型 / 强度: {pal.model(self.current_model_display())} | effort={self.effort} | thinking={self.thinking_mode}"))
            print(i18n.tr(f"  通道 / 排版: mode={self.mode} | feature={self.feature_mode} | markdown={self.markdown_mode}"))
            print(i18n.tr(f"  会话坐标:    {pal.meta(sess_desc)} | 本次已对话 {len(self.turns)} 轮"))
            print(i18n.tr(f"  账号同步:    {self.state.get('synced_at') or unsynced_lbl} | Cookie={health['total_keys']} 键"))
            print("")
            return True

        if cmd_l == "/history":
            if not self.turns:
                print(pal.meta("本次交互尚无对话记录。\n"))
                return True
            print(pal.header(f"本次交互记录 ({len(self.turns)} 轮)"))
            for item in self.turns:
                mark = pal.ok("✓") if item["status"] == "ok" else (pal.warn("⊘") if item["status"] == "interrupted" else pal.error("✗"))
                snippet = item["prompt"].replace("\n", " ")[:48]
                print(f"  {mark} #{item['index']} [{item['model']} · {item['effort']} · {item['elapsed']:.1f}s] {snippet}")
            print("")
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
                    print(pal.warn("用法: /list [条数] [all]，例如 /list 15 all\n"))
                    return True
            try:
                cmd_list(argparse.Namespace(limit=limit, all=show_all, allow_unauth=self.allow_unauth, color=self.color_mode))
            except Exception as exc:  # noqa: BLE001
                print(pal.error(f"拉取会话列表失败: {exc}"))
            print("")
            return True

        if cmd_l == "/sync":
            try:
                self.state = perform_sync(allow_unauth=self.allow_unauth, palette=pal)
                self.cookie_str = load_cookie()
            except Exception as exc:  # noqa: BLE001
                print(pal.error(f"同步失败: {exc}"))
            print("")
            return True

        if cmd_l == "/clear":
            if sys.stdout.isatty():
                sys.stdout.write("\033[2J\033[H")
                sys.stdout.flush()
            _render_repl_banner(self)
            return True

        if cmd_l == "/copy":
            if not self.last_answer_text:
                print(pal.warn("当前尚无可复制的助手回复。\n"))
                return True
            blocks = extract_code_blocks(self.last_answer_text)
            if arg:
                low_a = arg.lower()
                if low_a in ("code", "c", "last"):
                    if not blocks:
                        print(pal.warn("最近一条回复中没有代码块。\n"))
                        return True
                    blk = blocks[-1]
                    if write_macos_clipboard(blk["code"]):
                        print(i18n.tr(f"{pal.ok('✓')} 已复制代码块 #{len(blocks)} ({blk['lang'] or 'code'}, {len(blk['code'])} 字符)") + "\n")
                    else:
                        print(pal.warn("系统剪贴板不可用（仅 macOS pbcopy 支持）。\n"))
                    return True
                if low_a.isdigit():
                    idx = int(low_a)
                    if not blocks or not (1 <= idx <= len(blocks)):
                        print(pal.warn(f"代码块编号无效（当前共有 {len(blocks)} 个代码块）。\n"))
                        return True
                    blk = blocks[idx - 1]
                    if write_macos_clipboard(blk["code"]):
                        print(i18n.tr(f"{pal.ok('✓')} 已复制代码块 #{idx} ({blk['lang'] or 'code'}, {len(blk['code'])} 字符)") + "\n")
                    else:
                        print(pal.warn("系统剪贴板不可用（仅 macOS pbcopy 支持）。\n"))
                    return True
            if write_macos_clipboard(self.last_answer_text):
                extra = i18n.tr(f"（可用 /copy 1..{len(blocks)} 单独复制代码块）") if blocks else ""
                print(i18n.tr(f"{pal.ok('✓')} 已复制最近一次助手回复到剪贴板 ({len(self.last_answer_text)} 字符){extra}") + "\n")
            else:
                print(pal.warn("系统剪贴板不可用（仅 macOS pbcopy 支持）。\n"))
            return True

        if cmd_l == "/export":
            try:
                import interactive_support as _isup

                turns_to_export: list[dict[str, Any]] = []
                if self.conv_id:
                    turns_to_export = _isup.fetch_conversation_turns(self.conv_id, self.state, self.cookie_str, limit=30)
                if not turns_to_export:
                    print(pal.warn("当前尚无可导出的会话轮次。\n"))
                    return True
                saved_p = _isup.export_conversation_markdown(self.conv_id, turns_to_export, out_path=arg or None)
                print(i18n.tr(f"{pal.ok('✓')} 已导出 {len(turns_to_export)} 轮对话到: {pal.model(saved_p)}") + "\n")
            except Exception as exc:  # noqa: BLE001
                print(pal.error(f"导出失败: {exc}\n"))
            return True

        if cmd_l in ("/gw", "/gateway", "/key"):
            try:
                import vertex_gateway

                sub_text = f"key {arg}".strip() if cmd_l == "/key" else arg
                print(vertex_gateway.handle_inline_gateway_command(sub_text, state=self.state, pal=pal))
            except Exception as exc:  # noqa: BLE001
                print(pal.error(f"网关命令执行失败: {exc}"))
            print("")
            return True

        print(pal.warn(f"未知斜杠命令 '{cmd}'，输入 /help 查看全部命令；如需按普通文本发送请用 //{cmd[1:]}\n"))
        return True


def _render_repl_banner(session: ReplSession) -> None:
    """绘制与 Claude Code 一致的圆角边框欢迎卡片（按终端可见宽度精确右对齐）。"""
    pal = session.pal
    sess_desc = i18n.tr(f"续聊 {session.conv_id}") if session.conv_id else i18n.tr("新会话")
    model_disp = session.current_model_display()
    cur_m_lbl = i18n.tr("当前模型:")
    sess_st_lbl = i18n.tr("会话状态:")
    chan_lbl = i18n.tr("通道:")
    fmt_lbl = i18n.tr("排版:")
    row3_txt = i18n.tr("  /help 命令  /m 换模型  /e 强度  /think 思考  /new 新会话  /exit 退出")
    row4_txt = i18n.tr('  快捷键: Shift+Tab 换 effort · Ctrl+O 切换 thinking · """ 多行 · Ctrl+C 中断')

    raw_rows = [
        f"  ✦ {cur_m_lbl} {model_disp}   effort: {session.effort}   thinking: {session.thinking_mode}",
        f"  ◎ {sess_st_lbl} {sess_desc}   {chan_lbl} {session.mode}   {fmt_lbl} {session.markdown_mode}",
        row3_txt,
        row4_txt,
    ]
    styled_rows = [
        f"  {pal.accent('✦')} {cur_m_lbl} {pal.model(model_disp)}   effort: {pal.model(session.effort)}   thinking: {pal.model(session.thinking_mode)}",
        f"  {pal._wrap('2', '◎')} {sess_st_lbl} {pal._wrap('2', sess_desc)}   {chan_lbl} {pal._wrap('2', session.mode)}   {fmt_lbl} {pal._wrap('2', session.markdown_mode)}",
        pal._wrap("2", row3_txt),
        pal._wrap("2", row4_txt),
    ]

    term_w = shutil.get_terminal_size((80, 24)).columns
    content_max = max(_display_width(r) for r in raw_rows)
    inner_w = max(min(max(term_w - 2, 58), 78) - 2, content_max + 2)

    title_tag = " ✦ agx "
    right_dashes = max(2, inner_w - 2 - _display_width(title_tag))
    top_border = f"{pal.rule('╭──')}{pal.accent(title_tag)}{pal.rule('─' * right_dashes + '╮')}"
    bottom_border = pal.rule(f"╰{'─' * inner_w}╯")

    print(top_border)
    for raw_r, sty_r in zip(raw_rows, styled_rows):
        pad = max(0, inner_w - _display_width(raw_r))
        print(f"{pal.rule('│')}{sty_r}{' ' * pad}{pal.rule('│')}")
    print(bottom_border)
    print("")


def _build_prompt_toolkit_components(
    session: ReplSession,
    pt_input: Any = None,
    pt_output: Any = None,
) -> tuple[Any, Any, Any, Any]:
    """懒加载并构建 Claude Code 风格 prompt_toolkit 会话、斜杠补全、快捷键与底部工具栏。"""
    from prompt_toolkit import PromptSession
    from prompt_toolkit.completion import Completer, Completion
    from prompt_toolkit.formatted_text import ANSI
    from prompt_toolkit.history import FileHistory
    from prompt_toolkit.key_binding import KeyBindings

    class SlashCompleter(Completer):
        def get_completions(self, document: Any, complete_event: Any) -> Any:
            text = document.text_before_cursor
            stripped = text.lstrip()
            if not stripped.startswith("/") or stripped.startswith("//"):
                return
            if " " not in stripped:
                low = stripped.lower()
                for cmd_name, desc in REPL_SLASH_COMMANDS:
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
                seen_keys: set[str] = set()
                for rec in session.state.get("available_models", []):
                    if not isinstance(rec, dict):
                        continue
                    disp = model_display_name_from_record(rec)
                    for alias in model_short_aliases(rec):
                        if alias not in seen_keys:
                            seen_keys.add(alias)
                            candidates.append((alias, f"当前账号模型: {disp}"))
                for cat_alias, (cat_enum, _) in MODE_CATEGORY_SPECS.items():
                    if cat_alias not in seen_keys:
                        seen_keys.add(cat_alias)
                        candidates.append((cat_alias, cat_enum))
            elif cmd_l in ("/e", "/effort"):
                candidates = [
                    ("high", "EXTENDED (默认最高深度思考)"),
                    ("max", "EXTENDED (同 high 最高档)"),
                    ("medium", "MEDIUM (中度思考)"),
                    ("low", "STANDARD (标准)"),
                    ("auto", "模型默认"),
                ]
            elif cmd_l in ("/think", "/thinking"):
                candidates = [
                    ("expanded", "默认：展开思考树"),
                    ("compact", "仅单行摘要"),
                    ("off", "隐藏思考内容"),
                ]
            elif cmd_l in ("/md", "/markdown"):
                candidates = [
                    ("auto", "普通清洗，文档表格原样保留"),
                    ("plain", "强制去 Markdown 符号"),
                    ("raw", "始终保留原始 Markdown"),
                ]
            elif cmd_l == "/mode":
                candidates = [("webchannel", "BG3 WebChannel v8 (默认，完整支持 Carbon/Neon)"), ("http", "BG3 HTTP executeSubscription")]
            elif cmd_l == "/feature":
                candidates = [("auto", "AUTO_BY_MODEL (Carbon->remy, Neon/Hydrogen->chat)"), *FEATURE_MODE_MAP.items()]
            elif cmd_l in ("/gw", "/gateway"):
                candidates = [
                    ("status", "查看 Vertex 网关状态与 Base URL"),
                    ("init", "初始化网关配置并生成 API Key"),
                    ("key", "查看、生成或轮换 Vertex API Key"),
                    ("snippet", "打印 Vertex curl / Python / Node / env 示例"),
                ]
            elif cmd_l == "/key":
                candidates = [
                    ("show", "显示当前 Vertex API Key"),
                    ("new", "创建新 Vertex API Key"),
                    ("rotate", "轮换主 API Key"),
                ]
            elif cmd_l in ("/lang", "/language"):
                candidates = [(code, i18n.LANG_DISPLAY_NAMES.get(code, code)) for code in i18n.SUPPORTED_LANGS]

            for cand, meta_desc in candidates:
                if cand.lower().startswith(sub_low):
                    yield Completion(cand, start_position=-len(rest_l), display_meta=i18n.tr(meta_desc))

    kb = KeyBindings()

    @kb.add("s-tab")
    def _on_shift_tab(event: Any) -> None:
        session.cycle_effort()
        event.app.invalidate()

    @kb.add("c-o")
    def _on_ctrl_o(event: Any) -> None:
        session.cycle_thinking()
        event.app.invalidate()

    @kb.add("c-j")
    @kb.add("escape", "enter")
    def _on_newline(event: Any) -> None:
        event.current_buffer.insert_text("\n")

    @kb.add("enter")
    def _on_enter(event: Any) -> None:
        buf = event.current_buffer
        if buf.complete_state and buf.complete_state.current_completion:
            buf.apply_completion(buf.complete_state.current_completion)
            return
        txt = buf.text
        before = buf.document.text_before_cursor
        if before.endswith("\\"):
            buf.delete_before_cursor(1)
            buf.insert_text("\n")
            return
        if txt.count('"""') % 2 == 1:
            buf.insert_text("\n")
            return
        buf.validate_and_handle()

    def toolbar_fn() -> Any:
        return ANSI(session.render_toolbar_text())

    _ensure_history_file()
    completer = SlashCompleter()
    pt_kwargs: dict[str, Any] = {
        "history": FileHistory(str(REPL_HISTORY_FILE)),
        "completer": completer,
        "complete_while_typing": True,
        "key_bindings": kb,
        "bottom_toolbar": toolbar_fn,
    }
    if pt_input is not None:
        pt_kwargs["input"] = pt_input
    if pt_output is not None:
        pt_kwargs["output"] = pt_output
    pt_session = PromptSession(**pt_kwargs)
    return pt_session, completer, kb, toolbar_fn


def _read_fallback_turn(session: ReplSession) -> str | None:
    """无 prompt_toolkit 或管道输入时的多行/历史回退读取器（返回 None 表示 EOF 退出）。"""
    prompt_tag = session.pal.accent("❯ ") if session.pal.enabled else "❯ "
    cont_tag = session.pal.meta(".. ") if session.pal.enabled else ".. "
    first = input(prompt_tag)
    if first.count('"""') % 2 == 1:
        lines = [first]
        while True:
            try:
                nxt = input(cont_tag)
            except EOFError:
                break
            lines.append(nxt)
            if "\n".join(lines).count('"""') % 2 == 0:
                break
        return "\n".join(lines)

    if first.rstrip().endswith("\\"):
        lines = [first.rstrip()[:-1]]
        while True:
            try:
                nxt = input(cont_tag)
            except EOFError:
                break
            if nxt.rstrip().endswith("\\"):
                lines.append(nxt.rstrip()[:-1])
            else:
                lines.append(nxt)
                break
        return "\n".join(lines)
    return first


def cmd_tui(args: argparse.Namespace) -> int:
    """启动全屏交互 TUI（内置实时 Thinking 流、模型/effort 热切与 Vertex AI 网关控制面板）。"""
    if getattr(args, "classic", False):
        return _cmd_classic_repl(args)
    if sys.stdin.isatty() and sys.stdout.isatty():
        try:
            import tui_app

            return tui_app.run_tui(args)
        except ImportError as exc:
            print(i18n.tr(f"[提示] 未能加载全屏 TUI ({exc})，自动回退经典交互模式。"), file=sys.stderr)
    return _cmd_classic_repl(args)


def cmd_repl(args: argparse.Namespace) -> int:
    """进入交互模式：在交互终端默认启动全屏 TUI，传 --classic 或非 TTY 时使用经典行式 REPL。"""
    if not getattr(args, "classic", False) and sys.stdin.isatty() and sys.stdout.isatty():
        try:
            import tui_app

            return tui_app.run_tui(args)
        except ImportError:
            pass
    return _cmd_classic_repl(args)


def _cmd_classic_repl(args: argparse.Namespace) -> int:
    """经典行式滚动连续交互终端（用于 --classic 或非 TTY 管道场景）。"""
    import account_pool as _ap

    pal = get_palette(args)
    acct_arg = getattr(args, "account", None)
    slot = _resolve_cli_slot(acct_arg)
    cookie_str = load_cookie() if slot.is_legacy_root else slot.cookie_str
    state = load_state() if slot.is_legacy_root else _decorate_slot_state(slot)
    if (
        (not cookie_str or not state.get("logged_in"))
        and not getattr(args, "allow_unauth", False)
        and sys.stdin.isatty()
        and slot.is_legacy_root
    ):
        try:
            import chrome_cookie as _cc

            ok_b, boot_ck, boot_st = _cc.bootstrap_chrome_login(palette=pal, quiet=False)
            if ok_b:
                cookie_str, state = boot_ck, boot_st
                print("")
        except Exception:  # noqa: BLE001
            pass

    if getattr(args, "auto_sync", False) or not state.get("synced_at"):
        if cookie_str or getattr(args, "allow_unauth", False):
            synced = perform_sync(
                cookie_file=None if slot.is_legacy_root else slot.cookie_file,
                state_file=slot.state_file,
                write_env=slot.is_legacy_root or slot.is_active,
                allow_unauth=bool(getattr(args, "allow_unauth", False)),
                palette=pal,
            )
            if not slot.is_legacy_root and synced.get("logged_in"):
                _ap.save_slot_runtime_state(slot, synced, cookie_str=cookie_str, persist_conversation=True)
                state = _decorate_slot_state(slot, synced)
            else:
                state = synced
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

    session = ReplSession(args, state, cookie_str, pal)
    resolve_model_spec(session.model, session.mode_id, session.state)
    resolve_effort_spec(session.effort)

    _render_repl_banner(session)

    initial_prompt = getattr(args, "prompt", None)
    if isinstance(initial_prompt, str) and initial_prompt.strip() and initial_prompt.strip() != "-":
        session.send_prompt(initial_prompt.strip())

    use_pt = sys.stdin.isatty() and sys.stdout.isatty()
    pt_session: Any = None
    pt_ansi: Any = None
    if use_pt:
        try:
            from prompt_toolkit.formatted_text import ANSI as _PT_ANSI

            pt_session, _, _, _ = _build_prompt_toolkit_components(session)
            pt_ansi = _PT_ANSI
        except Exception:  # noqa: BLE001
            pt_session = None

    use_readline = False
    readline_mod: Any = None
    if pt_session is None and sys.stdin.isatty():
        try:
            import readline as _rl

            _ensure_history_file()
            _rl.read_history_file(str(REPL_HISTORY_FILE))
            use_readline = True
            readline_mod = _rl
        except Exception:  # noqa: BLE001
            readline_mod = None

    consecutive_interrupts = 0
    try:
        while True:
            try:
                term_w = shutil.get_terminal_size((80, 24)).columns
                print(pal.rule("─" * min(max(term_w - 2, 48), 78)))
                if pt_session is not None and pt_ansi is not None:
                    prompt_msg = pt_ansi(pal.accent("❯ ") if pal.enabled else "❯ ")
                    raw_input = pt_session.prompt(prompt_msg)
                else:
                    raw_input = _read_fallback_turn(session)
                    if raw_input is None:
                        break
                consecutive_interrupts = 0
            except EOFError:
                print("")
                break
            except KeyboardInterrupt:
                consecutive_interrupts += 1
                print("")
                if consecutive_interrupts >= 2:
                    print(pal.meta("连续两次 Ctrl+C，已退出交互模式。"))
                    break
                print(pal.meta("已清空输入（再次按 Ctrl+C 或输入 /exit 退出）"))
                continue

            cleaned = _unwrap_multiline_input(raw_input).strip()
            if not cleaned:
                continue
            if cleaned.startswith("//"):
                session.send_prompt(cleaned[1:])
                continue
            if cleaned.startswith("/"):
                if not session.handle_slash_command(cleaned):
                    break
                continue
            session.send_prompt(cleaned)
    finally:
        if REPL_HISTORY_FILE.exists():
            os.chmod(REPL_HISTORY_FILE, 0o600)
        if use_readline and readline_mod is not None:
            try:
                _ensure_history_file()
                readline_mod.write_history_file(str(REPL_HISTORY_FILE))
                os.chmod(REPL_HISTORY_FILE, 0o600)
            except Exception:  # noqa: BLE001
                pass
    return 0


def _add_color_option(subparser: argparse.ArgumentParser) -> None:
    if "--color" not in getattr(subparser, "_option_string_actions", {}):
        subparser.add_argument(
            "--color",
            choices=("auto", "always", "never"),
            default=argparse.SUPPRESS,
            help="终端颜色模式: auto(TTY 自动开启) / always / never",
        )
    if "--lang" not in getattr(subparser, "_option_string_actions", {}):
        subparser.add_argument(
            "--lang",
            default=argparse.SUPPRESS,
            help="界面显示语言 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
        )


def _add_chat_runtime_options(subparser: argparse.ArgumentParser) -> None:
    """为 chat 与 repl 共享注册模型、effort、通道、续聊与排版参数。"""
    subparser.add_argument(
        "--mode",
        choices=("http", "webchannel"),
        default=None,
        help="传输通道：webchannel=BG3 /v1/executeGraphqlStream（默认，完整支持 Carbon/Neon），http=BG3 executeSubscription",
    )
    subparser.add_argument(
        "--feature-mode",
        choices=("auto", "remy", "janus", "vesper", "image", "image_gen", "chat"),
        default=None,
        help="Agent 子模式 (auto 自动检测 / remy 标准沙盒 / janus / vesper / image|image_gen 图片生成 / chat 普通网页对话)",
    )
    subparser.add_argument(
        "-m",
        "--model",
        "--mode-category",
        dest="model",
        default=None,
        help="模型代号(如 carbon/neon/hydrogen)、类别(auto/fast/thinking/pro/ultra)或 16 位 modeId",
    )
    subparser.add_argument("--mode-id", default=None, help="显式指定 16 位十六进制 requestedModeId")
    subparser.add_argument(
        "-e",
        "--effort",
        "--thinking-level",
        dest="effort",
        default=None,
        help="思考强度: auto / low(standard) / medium / high(extended) / max(xhigh/deep-think)",
    )
    subparser.add_argument("--routing-variant-id", default=None, help="指定 routingVariantId")
    subparser.add_argument(
        "-r",
        "--resume",
        "--conversation-id",
        dest="conversation_id",
        nargs="?",
        const="__PICK__",
        default=None,
        help="不传值时弹出网页历史会话选择器；也可直接传 c_xxx、网页 URL 或 share.gemini.google 分享链接",
    )
    subparser.add_argument("--parent-request-id", help="指定父请求 ID")
    subparser.add_argument("--parent-response-id", help="指定父响应 ID")
    subparser.add_argument(
        "--timeout",
        type=int,
        default=None,
        help=f"流式无响应空闲超时秒数（默认读取 network.stream_timeout 或 {DEFAULT_STREAM_TIMEOUT}；持续收到思考或正文期间自动续期）",
    )
    subparser.add_argument("--no-stream", action="store_true", help="关闭增量流式输出，等待完整响应后汇总打印")
    subparser.add_argument(
        "--markdown",
        choices=("auto", "plain", "raw"),
        default="auto",
        help="输出排版模式: auto(默认普通回复清洗符号, 真 Markdown 文档原样保留) / plain / raw",
    )
    subparser.add_argument(
        "-a",
        "--account",
        default=None,
        help="指定多账号池槽位名（默认自动按模型能力选路并在遇 429 时无感故障转移）",
    )
    _add_color_option(subparser)
    subparser.add_argument("--allow-unauth", action="store_true", help="允许无登录态时发包探活")
    subparser.add_argument("--auto-sync", action="store_true", help="发包前先重新同步页面参数")


def build_parser() -> argparse.ArgumentParser:
    """构建 CLI 参数解析器。"""
    parser = argparse.ArgumentParser(
        prog="agx",
        allow_abbrev=False,
        description="agx 终端客户端（支持 Claude Code 风格连续交互、Thinking 流式、彩色排版与模型切换）",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {AGX_VERSION}",
    )
    parser.add_argument(
        "--color",
        choices=("auto", "always", "never"),
        default="auto",
        help="终端颜色模式: auto(TTY 自动开启) / always / never",
    )
    parser.add_argument(
        "--lang",
        default=None,
        help="界面显示语言 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    )
    sub = parser.add_subparsers(dest="command", required=False)

    p_login = sub.add_parser("login", help="自动扫描本机 Chrome 登录态直连、CDP 无头续期，或从剪贴板/文件导入 Cookie")
    p_login.add_argument("cookie_text", nargs="?", help="可选：直接粘贴的 Cookie 或 cURL 文本")
    p_login.add_argument("--chrome", action="store_true", help="强制从本机 Chrome/Chromium 浏览器自动提取登录态（macOS/Linux 默认优先）")
    p_login.add_argument("--cdp", action="store_true", help="使用专用 CDP Profile 后台无头刷新 Google 登录态")
    p_login.add_argument("--cdp-login", action="store_true", help="启动可见专用 Profile 浏览器窗口完成首次 Google 登录并自动绑定后台无头续期")
    p_login.add_argument("--browser", choices=("auto", "chrome", "canary", "chromium", "brave", "edge", "arc", "browseros", "cdp"), default=None, help="指定要扫描或启动的 Chromium 内核浏览器（默认 auto 自动跨浏览器探测，可通过 `agx config set auth.browser` 固定）")
    p_login.add_argument("--profile", default=None, help="指定浏览器 Profile 名称或邮箱（如 'Default' 或 'Profile 1'，默认自动优选已登录 Profile）")
    p_login.add_argument("--list-profiles", action="store_true", help="只读列出本机检测到的浏览器 Profile 列表")
    p_login.add_argument("--no-auto-refresh", action="store_true", help="禁用后续遇到 1061 过期时从本地 Chrome 后台自动续期")
    p_login.add_argument("--clipboard", action="store_true", help="跳过浏览器数据库扫描，改用剪贴板 Copy as cURL 导入")
    p_login.add_argument("--file", help="从指定文件读取 Cookie / Copy as cURL / cookies.txt")
    p_login.add_argument("--from-stdin", action="store_true", help="从标准输入读取多行内容")
    p_login.add_argument("--wait", action="store_true", help="监听剪贴板直到捕获有效 Google Cookie/cURL")
    p_login.add_argument("--wait-new", action="store_true", help="忽略当前剪贴板旧内容，强制等待下一次新复制")
    p_login.add_argument("--no-wait", action="store_true", help="非监听模式：仅检查当前剪贴板，未命中直接退出")
    p_login.add_argument("--wait-seconds", type=int, default=180, help="剪贴板监听最大等待秒数（默认 180）")
    p_login.add_argument("--authuser", default=None, help="显式指定多账号槽位编号（默认交互选择或第 1 个账号 u/0）")
    p_login.add_argument("-y", "--yes", action="store_true", help="跳过多账号交互选择，直接默认使用第 1 个检测到的 Google 账号")
    p_login.add_argument("--all-browsers", action="store_true", help="跨本机全部已安装 Chromium 系浏览器扫描全部 Google 账号")
    p_login.add_argument("--allow-unauth", action="store_true", help="允许无登录态探活")
    p_login.add_argument("--show-secrets", action="store_true", help="同步报告中显示明文令牌")
    _add_color_option(p_login)
    p_login.set_defaults(func=cmd_login)

    p_set = sub.add_parser("set-cookie", help="导入并清洗 Cookie 到本地 cookie.txt (0600)")
    p_set.add_argument("cookie_text", nargs="?", help="直接粘贴的 Cookie、cURL 或 Netscape 文本")
    p_set.add_argument("--file", help="从指定文件读取 Cookie / Copy as cURL / cookies.txt")
    p_set.add_argument("--from-stdin", action="store_true", help="从标准输入读取多行内容")
    p_set.add_argument("--sync", action="store_true", help="保存后立即同步页面动态配置")
    p_set.add_argument("--allow-unauth", action="store_true", help="配合 --sync 允许无登录态探活")
    p_set.add_argument("--show-secrets", action="store_true", help="同步报告中显示明文令牌")
    _add_color_option(p_set)
    p_set.set_defaults(func=cmd_set_cookie)

    p_acct = sub.add_parser(
        "account",
        aliases=["accounts"],
        help="管理多账号池（支持 Plus/Pro/Ultra 混合模型选路与 429 自动冷却故障转移）",
    )
    _add_color_option(p_acct)
    p_acct.set_defaults(func=cmd_account)
    acct_sub = p_acct.add_subparsers(dest="account_command", required=False)

    p_acct_list = acct_sub.add_parser("list", help="列出多账号池中所有槽位、模型档位与冷却状态")
    p_acct_list.add_argument("--json", action="store_true", help="以 JSON 格式输出脱敏后的账号池状态")
    p_acct_list.add_argument("--show-secrets", action="store_true", help="显示未脱敏的完整账号邮箱")
    _add_color_option(p_acct_list)
    p_acct_list.set_defaults(func=cmd_account)

    p_acct_add = acct_sub.add_parser("add", help="添加或更新账号槽位（首次入池自动无损保护原根登录态）")
    p_acct_add.add_argument("name", nargs="?", default=None, help="可选：自定义槽位名称（留空自动按邮箱派生）")
    p_acct_add.add_argument("--browser", choices=("auto", "chrome", "canary", "chromium", "brave", "edge", "arc", "browseros", "cdp"), default=None, help="指定扫描或启动的 Chromium 系浏览器")
    p_acct_add.add_argument("--profile", default=None, help="指定浏览器 Profile 名称（如 'Default' 或 'Profile 2'）")
    p_acct_add.add_argument("--cdp", action="store_true", help="从该槽位专用 CDP Profile 无头采集续期")
    p_acct_add.add_argument("--cdp-login", action="store_true", help="打开独立可见 Profile 窗口登录 Google 账号并自动入池")
    p_acct_add.add_argument("--cookie-file", default=None, help="从指定 Cookie / cURL 文本文件导入")
    p_acct_add.add_argument("--clipboard", action="store_true", help="从系统剪贴板读取 Cookie / Copy as cURL")
    p_acct_add.add_argument("--from-stdin", action="store_true", help="从标准输入读取 Cookie / Copy as cURL")
    p_acct_add.add_argument("--no-wait", action="store_true", help="配合 --clipboard 仅读取当前剪贴板而不等待")
    p_acct_add.add_argument("--wait-seconds", type=int, default=180, help="交互式登录或剪贴板等待超时秒数")
    p_acct_add.add_argument("--authuser", default=None, help="显式指定 Google authuser 编号")
    p_acct_add.add_argument("-y", "--yes", action="store_true", help="跳过多账号交互选择，自动选择第一个未入池账号")
    p_acct_add.add_argument("--all-browsers", action="store_true", help="跨本机全部已安装 Chromium 系浏览器扫描候选账号")
    p_acct_add.add_argument("--use", action="store_true", help="入池后立即切换为当前默认活跃账号")
    p_acct_add.add_argument("--show-secrets", action="store_true", help="同步报告中显示明文账号")
    _add_color_option(p_acct_add)
    p_acct_add.set_defaults(func=cmd_account)

    p_acct_use = acct_sub.add_parser("use", help="切换当前默认活跃账号并同步根会话配置")
    p_acct_use.add_argument("name", help="目标账号槽位名称")
    _add_color_option(p_acct_use)
    p_acct_use.set_defaults(func=cmd_account)

    p_acct_rm = acct_sub.add_parser("remove", aliases=["rm", "delete"], help="从多账号池移除指定槽位")
    p_acct_rm.add_argument("name", help="要移除的账号槽位名称")
    _add_color_option(p_acct_rm)
    p_acct_rm.set_defaults(func=cmd_account)

    p_acct_ref = acct_sub.add_parser("refresh", help="按槽位来源刷新 Chrome/CDP 登录态或重跑同步并清零冷却")
    p_acct_ref.add_argument("name", nargs="?", default=None, help="可选：指定槽位名（默认刷新当前活跃槽位）")
    p_acct_ref.add_argument("--all", action="store_true", help="批量刷新池中所有账号槽位")
    p_acct_ref.add_argument("--show-secrets", action="store_true", help="同步报告中显示明文令牌")
    _add_color_option(p_acct_ref)
    p_acct_ref.set_defaults(func=cmd_account)

    p_acct_en = acct_sub.add_parser("enable", help="启用指定账号槽位参与池调度")
    p_acct_en.add_argument("name", help="账号槽位名称")
    _add_color_option(p_acct_en)
    p_acct_en.set_defaults(func=cmd_account)

    p_acct_dis = acct_sub.add_parser("disable", help="暂停指定账号槽位参与池调度")
    p_acct_dis.add_argument("name", help="账号槽位名称")
    _add_color_option(p_acct_dis)
    p_acct_dis.set_defaults(func=cmd_account)

    p_acct_clr = acct_sub.add_parser("clear-cooldown", help="手动清零指定槽位或全池的 429/错误冷却计时")
    p_acct_clr.add_argument("name", nargs="?", default=None, help="可选：指定账号槽位名称")
    p_acct_clr.add_argument("--all", action="store_true", help="清除池内全部账号的冷却状态")
    _add_color_option(p_acct_clr)
    p_acct_clr.set_defaults(func=cmd_account)

    p_sync = sub.add_parser("sync", help="自动抓取登录态页面参数、XSRF、灰度开关与可用模型")
    p_sync.add_argument("-a", "--account", default=None, help="针对指定多账号池槽位执行同步")
    p_sync.add_argument("--cookie-file", help="临时指定其他 Cookie 文件")
    p_sync.add_argument("--authuser", default=None, help="指定 Google 多账号编号（如 0 / 1）")
    p_sync.add_argument("--allow-unauth", action="store_true", help="允许无登录态时执行协议探活")
    p_sync.add_argument("--show-secrets", action="store_true", help="终端输出完整令牌而不打码")
    _add_color_option(p_sync)
    p_sync.set_defaults(func=cmd_sync)

    p_status = sub.add_parser("status", help="查看当前登录状态、默认配置与最近会话坐标")
    p_status.add_argument("-a", "--account", default=None, help="查看指定多账号池槽位的状态")
    p_status.add_argument("--verify", action="store_true", help="联网重新同步并校验登录态")
    p_status.add_argument("--allow-unauth", action="store_true", help="配合 --verify 允许无登录态探活")
    p_status.add_argument("--show-secrets", action="store_true", help="显示明文账号与令牌")
    _add_color_option(p_status)
    p_status.set_defaults(func=cmd_status)

    p_models = sub.add_parser("models", help="查看当前账号可用模型、默认配置与全部模型/effort 参数表")
    p_models.add_argument("-a", "--account", default=None, help="查看指定多账号池槽位的实时模型列表")
    p_models.add_argument("--refresh", action="store_true", help="重新向服务端请求实时可用模型清单")
    p_models.add_argument("--allow-unauth", action="store_true", help="允许无登录态初始化探活")
    _add_color_option(p_models)
    p_models.set_defaults(func=cmd_models)

    p_use = sub.add_parser("use", help="设置或重置默认的模型、effort、传输模式与 Agent 模式")
    p_use.add_argument("-m", "--model", "--mode-category", dest="model", default=None, help="默认模型代号(如 carbon/neon/hydrogen)、类别或 16 位 modeId")
    p_use.add_argument("--mode-id", default=None, help="默认 16 位十六进制 modeId（传 auto/clear 可清除）")
    p_use.add_argument("-e", "--effort", "--thinking-level", dest="effort", default=None, help="默认思考强度 (auto/low/medium/high/max)")
    p_use.add_argument("--mode", choices=("http", "webchannel"), default=None, help="默认传输模式")
    p_use.add_argument("--feature-mode", choices=("auto", "remy", "janus", "vesper", "image", "image_gen", "chat"), default=None, help="默认 Agent 子模式 (auto / remy / janus / vesper / image / image_gen / chat)")
    p_use.add_argument("--routing-variant-id", default=None, help="默认 routingVariantId")
    p_use.add_argument("--reset", action="store_true", help="恢复为内置默认配置")
    _add_color_option(p_use)
    p_use.set_defaults(func=cmd_use)

    p_chat = sub.add_parser("chat", help="发起 agx 对话（加 -i 可直接进入交互 TUI）")
    p_chat.add_argument("prompt", nargs="?", help="发送给 Agent 的提示词文本（传 - 或留空可从标准输入管道读取）")
    p_chat.add_argument("--dm", action="store_true", help="标记为 Agent Direct Message")
    p_chat.add_argument("--continue", dest="cont", action="store_true", help="沿用上次缓存的会话继续对话")
    p_chat.add_argument("--print-curl", action="store_true", help="打印脱敏后的可复现 curl 命令")
    p_chat.add_argument("--raw", action="store_true", help="直接打印原始流式响应内容")
    p_chat.add_argument(
        "--output-format",
        choices=("text", "json", "ndjson"),
        default="text",
        help="输出格式：text(默认终端排版) / json(单对象结构化JSON) / ndjson(流式事件JSON)",
    )
    p_chat.add_argument("--show-thoughts", action="store_true", help="实时展示模型思考过程摘要")
    p_chat.add_argument("-i", "--interactive", action="store_true", help="进入全屏交互 TUI（非 TTY 自动回退行式交互）")
    p_chat.add_argument("--classic", "--no-tui", dest="classic", action="store_true", help="配合 -i 强制使用经典行式 REPL")
    _add_chat_runtime_options(p_chat)
    p_chat.set_defaults(func=cmd_chat)

    def _add_interactive_options(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("-c", "--continue", dest="cont", action="store_true", help="沿用上次缓存的会话继续对话")
        sp.add_argument(
            "--think",
            choices=("expanded", "compact", "off"),
            default="expanded",
            help="思考过程显示方式: expanded(默认实时展开竖线块) / compact(单行摘要) / off(关闭)",
        )
        sp.add_argument("--classic", "--no-tui", dest="classic", action="store_true", help="禁用全屏 TUI，回退为经典行式 REPL")
        sp.add_argument("--with-gateway", action="store_true", help="启动 TUI 时自动一并拉起本地 Vertex AI 兼容网关")
        sp.add_argument("--gateway-port", type=int, default=None, help="配合 --with-gateway 指定本地网关监听端口")
        _add_chat_runtime_options(sp)

    p_tui = sub.add_parser("tui", help="启动全屏交互 TUI（默认入口，含实时 Thinking 面板与 Vertex AI 网关控制）")
    _add_interactive_options(p_tui)
    p_tui.set_defaults(func=cmd_tui)

    p_repl = sub.add_parser("repl", help="进入交互模式（TTY 默认全屏 TUI，加 --classic 使用经典行式 REPL）")
    _add_interactive_options(p_repl)
    p_repl.set_defaults(func=cmd_repl)

    def _cmd_resume(args: argparse.Namespace) -> int:
        raw_t = str(getattr(args, "target", None) or "").strip()
        if not getattr(args, "conversation_id", None):
            if not raw_t:
                args.conversation_id = "__PICK__"
            else:
                try:
                    import interactive_support as _isup

                    args.conversation_id = raw_t if _isup.is_direct_conversation_ref(raw_t) else f"__PICK__:{raw_t}"
                except Exception:  # noqa: BLE001
                    args.conversation_id = raw_t
        return cmd_repl(args)

    p_resume = sub.add_parser("resume", help="弹出 Gemini 网页历史会话列表，交互选择并直接续聊（也可直接传关键字/ID/分享链接）")
    p_resume.add_argument("target", nargs="?", default=None, help="可选：搜索关键字、会话 ID、网页 URL 或分享短链")
    _add_interactive_options(p_resume)
    p_resume.set_defaults(func=_cmd_resume)

    p_list = sub.add_parser("list", help="通过 batchexecute MaZiqc 列出 Agent 会话")
    p_list.add_argument("--limit", type=int, default=10, help="拉取条数（默认 10）")
    p_list.add_argument("--all", action="store_true", help="同时列出非 Agent 的全部 Gemini 会话")
    p_list.add_argument("--allow-unauth", action="store_true", help="允许无登录态时探活")
    _add_color_option(p_list)
    p_list.set_defaults(func=cmd_list)

    def _cmd_mcp_serve(args: argparse.Namespace) -> int:
        if getattr(args, "http", False):
            import mcp_http

            cfg, _ = mcp_http.ensure_mcp_http_config(
                host=args.host,
                port=args.port,
                read_only=True if args.read_only else None,
                allow_query_token=True if args.allow_query_token else None,
                idle_timeout_minutes=args.idle_timeout,
            )
            return mcp_http.run_foreground_server(cfg, write_pid=True, quiet=False, pal=get_palette(args))
        import mcp_server

        return mcp_server.serve_stdio()

    p_mcp = sub.add_parser("mcp-serve", help="启动标准 MCP Server（默认本地 Stdio；加 --http 启动加固型远程 HTTP/SSE 网关）")
    p_mcp.add_argument("--http", action="store_true", help="切换为加固型远程 Streamable HTTP + SSE 模式")
    p_mcp.add_argument("--host", default=None, help="配合 --http 指定监听地址（默认 127.0.0.1）")
    p_mcp.add_argument("--port", type=int, default=None, help="配合 --http 指定监听端口（默认 18088）")
    p_mcp.add_argument("--read-only", action="store_true", help="配合 --http 强制只暴露只读 MCP 工具")
    p_mcp.add_argument("--allow-query-token", action="store_true", help="配合 --http 允许短期子令牌走 ?token=")
    p_mcp.add_argument("--idle-timeout", type=int, default=None, help="配合 --http 空闲自动熔断关停分钟数")
    _add_color_option(p_mcp)
    p_mcp.set_defaults(func=_cmd_mcp_serve)

    def _cmd_mcp_worker(args: argparse.Namespace) -> int:
        import mcp_server

        return mcp_server.run_detached_worker(args.task_id, args.worker_token)

    p_worker = sub.add_parser("_mcp-worker", help=argparse.SUPPRESS)
    p_worker.add_argument("task_id")
    p_worker.add_argument("worker_token")
    p_worker.set_defaults(func=_cmd_mcp_worker)

    try:
        import user_config

        user_config.register_config_subparser(sub, _add_color_option)
    except ImportError:
        pass

    try:
        import mcp_http

        mcp_http.register_mcp_http_subparser(sub, _add_color_option)
    except ImportError:
        pass

    try:
        import vertex_gateway

        vertex_gateway.register_gateway_subparser(sub, _add_color_option)
    except ImportError:
        pass

    try:
        import model_bridge

        model_bridge.register_bridge_subparsers(sub, _add_color_option)
    except ImportError:
        pass

    try:
        import mcp_relay_agent

        mcp_relay_agent.register_mcp_agent_subparser(sub, _add_color_option)
    except ImportError:
        pass

    i18n.register_lang_subparser(sub, _add_color_option)

    return i18n.localize_argparse(parser)


def _route_cli_argv(argv: list[str]) -> list[str] | None:
    """将裸调用与直接传参（如 `agx` 或 `agx -m carbon -e high`）路由到交互模式 repl。"""
    if any(tok in ("-h", "--help") for tok in argv):
        return argv
    idx = 0
    while idx < len(argv):
        tok = argv[idx]
        if tok in ("--color", "--lang"):
            idx += 2
            continue
        if tok.startswith(("--color=", "--lang=")):
            idx += 1
            continue
        break
    if idx >= len(argv):
        if sys.stdin.isatty():
            return ["repl", *argv]
        return None
    if argv[idx] in ("-V", "--version"):
        return argv
    if argv[idx] not in KNOWN_SUBCOMMANDS and argv[idx].startswith("-"):
        return ["repl", *argv]
    return argv


def _active_subcommand_token(routed: list[str]) -> str:
    idx = 0
    while idx < len(routed):
        tok = routed[idx]
        if tok in ("--color", "--lang"):
            idx += 2
            continue
        if tok.startswith(("--color=", "--lang=")):
            idx += 1
            continue
        return tok
    return ""


def main(argv: list[str] | None = None) -> int:
    _configure_win32_utf8_stdio()
    cleaned_argv = i18n.bootstrap_cli_lang(argv)
    routed = _route_cli_argv(cleaned_argv)
    parser = build_parser()
    if routed is None:
        parser.print_help()
        return 0
    if _active_subcommand_token(routed) in ("launch", "wrap"):
        if "--" in routed:
            sep_idx = routed.index("--")
            head_argv, dash_tail = routed[:sep_idx], routed[sep_idx + 1 :]
        else:
            head_argv, dash_tail = routed, []
        args, unknown_extra = parser.parse_known_args(head_argv)
        args.extra_client_args = [*unknown_extra, *dash_tail]
    else:
        args = parser.parse_args(routed)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except Exception as exc:  # noqa: BLE001
        print(i18n.tr(f"执行出错: {exc}"), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
