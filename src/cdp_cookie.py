#!/usr/bin/env python3
"""零第三方依赖的跨平台 DevTools/CDP 会话登录与无感续期模块。

安全与架构边界契约：
1. 零第三方依赖：仅使用 Python 3 标准库实现浏览器发现、DevToolsActivePort 协商、
   加固版 RFC 6455 WebSocket 客户端与进程树回收。
2. 零 CWE-426 搜索路径劫持：显式绝对安装目录探测均校验基路径为绝对路径，PATH 查找统一使用
   `shutil.which`，严禁手写 `PATH.split` 将空段当作当前工作目录 `.`。
3. 零 TOCTOU 端口抢占：启动前清理旧 `DevToolsActivePort`，固定以
   `--remote-debugging-port=0 --remote-debugging-address=127.0.0.1` 由操作系统内核原子分配回环端口，
   并从专用 `profile_dir / "DevToolsActivePort"` 读取真实端口，杜绝预先 bind/close 传参的时间窗抢占。
4. 加固版 RFC 6455 `_CdpWebSocket`：强制校验 `ws://127.0.0.1:<expected_port>/...`；握手响应头限制
   `16384` 字节并严格校验 HTTP `101` 与 `Sec-WebSocket-Accept` SHA-1 签名；单帧与分片重组消息均限制
   `4 * 1024 * 1024` 字节；完整支持 `0x0` 分片续接、`Ping (0x9)` 自动回复掩码 `Pong (0xA)`、`Close (0x8)`
   干净关闭，所有客户端发送帧统一使用 `os.urandom(4)` 掩码。
5. 最小范围 Cookie 采集与无损回滚：仅调用 `Network.getCookies` 查询 Google 认证域名并二次白名单过滤，
   严禁调用 `Storage.getCookies`；支持多账号池定向 `cookie_file` / `state_file` 与 `expected_email` 校验，
   未登录或账号不匹配时字节级无损恢复原凭证文件。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import inspect
import json
import ntpath
import os
import posixpath
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

import i18n
from chrome_cookie import CORE_REQUIRED_KEYS, GOOGLE_COOKIE_WHITELIST

_O_BINARY = getattr(os, "O_BINARY", 0)
_WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_HANDSHAKE_BYTES = 16384
MAX_WS_FRAME_BYTES = 4 * 1024 * 1024
MAX_WS_MESSAGE_BYTES = 4 * 1024 * 1024

GEMINI_APP_URL = "https://gemini.google.com/app"
CDP_GOOGLE_COOKIE_URLS: tuple[str, ...] = (
    "https://gemini.google.com/",
    "https://accounts.google.com/",
    "https://www.google.com/",
)

SUPPORTED_CDP_BROWSERS: tuple[str, ...] = (
    "chrome",
    "edge",
    "brave",
    "chromium",
    "browseros",
    "canary",
    "arc",
)

_PLATFORM_BROWSER_ORDER: dict[str, tuple[str, ...]] = {
    "win32": ("chrome", "edge", "brave", "browseros", "chromium", "canary", "arc"),
    "darwin": ("chrome", "brave", "edge", "browseros", "chromium", "canary", "arc"),
    "linux": ("chrome", "chromium", "brave", "edge", "browseros", "canary", "arc"),
}

# Windows 标准安装相对路径（相对于 %PROGRAMFILES%, %PROGRAMFILES(X86)%, %LOCALAPPDATA%）
_WIN_REL_PATHS: dict[str, tuple[str, ...]] = {
    "chrome": (r"Google\Chrome\Application\chrome.exe",),
    "canary": (r"Google\Chrome SxS\Application\chrome.exe",),
    "edge": (r"Microsoft\Edge\Application\msedge.exe",),
    "brave": (r"BraveSoftware\Brave-Browser\Application\brave.exe",),
    "browseros": (
        r"BrowserOS\Application\browseros.exe",
        r"BrowserOS\Application\chrome.exe",
        r"BrowserOS\browseros.exe",
        r"Programs\BrowserOS\BrowserOS.exe",
        r"BrowserClaw\Application\browserclaw.exe",
        r"BrowserClaw\Application\browseros.exe",
    ),
    "chromium": (r"Chromium\Application\chrome.exe",),
    "arc": (
        r"Arc\Application\Arc.exe",
        r"Microsoft\WindowsApps\Arc.exe",
    ),
}

# macOS .app 包内可执行文件相对路径（相对于 /Applications 与 ~/Applications）
_MAC_APP_REL_PATHS: dict[str, tuple[str, ...]] = {
    "chrome": ("Google Chrome.app/Contents/MacOS/Google Chrome",),
    "canary": ("Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary",),
    "edge": ("Microsoft Edge.app/Contents/MacOS/Microsoft Edge",),
    "brave": ("Brave Browser.app/Contents/MacOS/Brave Browser",),
    "browseros": (
        "BrowserOS.app/Contents/MacOS/BrowserOS",
        "BrowserOS.app/Contents/MacOS/BrowserClaw",
        "BrowserClaw.app/Contents/MacOS/BrowserClaw",
    ),
    "chromium": ("Chromium.app/Contents/MacOS/Chromium",),
    "arc": ("Arc.app/Contents/MacOS/Arc",),
}

# PATH 可执行命令名候选（仅允许通过 shutil.which 查找）
_WHICH_NAMES: dict[str, tuple[str, ...]] = {
    "chrome": ("google-chrome", "google-chrome-stable", "chrome"),
    "canary": ("google-chrome-canary", "google-chrome-unstable"),
    "edge": ("microsoft-edge", "microsoft-edge-stable", "msedge"),
    "brave": ("brave-browser", "brave-browser-stable", "brave"),
    "browseros": ("browseros", "browser-os", "browserclaw"),
    "chromium": ("chromium", "chromium-browser"),
    "arc": ("arc",),
}

_AUTO_REFRESH_LOCK = threading.Lock()
_LAST_AUTO_REFRESH_BY_TARGET: dict[str, float] = {}
_MIN_REFRESH_INTERVAL_SEC = 10.0
_HEADLESS_SETTLE_SEC = 0.6


def _normalize_browser_hint(browser_hint: str) -> str:
    raw = str(browser_hint or "").strip()
    if not raw:
        return "auto"
    low = raw.lower()
    if low in ("auto", "cdp"):
        return "auto"
    if low in SUPPORTED_CDP_BROWSERS:
        return low
    for token, canonical in (
        ("browseros", "browseros"),
        ("browserclaw", "browseros"),
        ("canary", "canary"),
        ("brave", "brave"),
        ("msedge", "edge"),
        ("edge", "edge"),
        ("edg/", "edge"),
        ("arc", "arc"),
        ("chromium", "chromium"),
        ("chrome", "chrome"),
    ):
        if token in low and "/" not in raw and "\\" not in raw:
            return canonical
    return raw


def _is_abs_env_dir(raw_dir: str) -> bool:
    if not raw_dir:
        return False
    return os.path.isabs(raw_dir) or ntpath.isabs(raw_dir) or posixpath.isabs(raw_dir)


def _probe_single_browser(browser_key: str) -> str | None:
    if sys.platform == "win32":
        win_roots: list[str] = []
        for env_k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            val = os.environ.get(env_k, "").strip()
            if _is_abs_env_dir(val) and val not in win_roots:
                win_roots.append(val)
        for root in win_roots:
            for rel in _WIN_REL_PATHS.get(browser_key, ()):
                cand = Path(ntpath.join(root, rel)) if "\\" in root or ":" in root else (Path(root) / Path(rel.replace("\\", "/")))
                if cand.is_file():
                    return str(cand)

    elif sys.platform == "darwin":
        mac_roots = [Path("/Applications"), Path.home() / "Applications"]
        for root in mac_roots:
            for rel in _MAC_APP_REL_PATHS.get(browser_key, ()):
                cand = root / rel
                if cand.is_file():
                    return str(cand)

    for cmd_name in _WHICH_NAMES.get(browser_key, ()):
        found = shutil.which(cmd_name)
        if found and Path(found).is_file():
            return str(found)

    return None


def find_chromium_binary(browser_hint: str = "") -> tuple[str, str]:
    """跨平台探测 Chromium 内核浏览器可执行文件，返回 `(binary_path, detected_name)`。

    支持 `chrome`, `edge`, `brave`, `chromium`, `browseros`, `canary`, `arc`（或 `auto`/空自动探测）。
    PATH 检索严格使用 `shutil.which`，杜绝手写 `PATH.split` 空段导致的当前目录劫持（CWE-426）。
    """
    raw = str(browser_hint or "").strip()
    if raw and ("/" in raw or "\\" in raw):
        explicit = Path(raw).expanduser()
        if explicit.is_file():
            stem_low = explicit.stem.lower()
            inferred = _normalize_browser_hint(stem_low)
            if inferred not in SUPPORTED_CDP_BROWSERS:
                inferred = "chromium"
            return str(explicit), inferred
        raise FileNotFoundError(i18n.tr(f"指定的浏览器可执行文件不存在: {raw}"))

    norm = _normalize_browser_hint(raw)
    if norm == "auto":
        plat_key = "win32" if sys.platform == "win32" else ("darwin" if sys.platform == "darwin" else "linux")
        candidates = _PLATFORM_BROWSER_ORDER[plat_key]
    elif norm in SUPPORTED_CDP_BROWSERS:
        candidates = (norm,)
    else:
        raise ValueError(
            i18n.tr(f"不支持的浏览器标识: {browser_hint}（可选: auto, {', '.join(SUPPORTED_CDP_BROWSERS)}）")
        )

    for b_name in candidates:
        found_bin = _probe_single_browser(b_name)
        if found_bin:
            return found_bin, b_name

    target_desc = norm if norm != "auto" else "/".join(candidates)
    raise RuntimeError(i18n.tr(f"未在本机找到可用的 Chromium 系浏览器 ({target_desc})，无法执行 CDP 会话操作。"))


def _resolve_profile_dir(profile_dir: Path | None = None) -> Path:
    if profile_dir is not None:
        return Path(profile_dir).expanduser()
    import agx_cli as ga

    return Path(ga.BASE_DIR) / "cdp-profile"


def _ensure_secure_profile_dir(profile_dir: Path | None = None) -> Path:
    import agx_cli as ga

    prof = _resolve_profile_dir(profile_dir)
    prof.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(prof, 0o700)
    except OSError:
        pass
    ga._tighten_win32_user_acl(prof)
    return prof


def has_cdp_profile(profile_dir: Path | None = None) -> bool:
    """检查指定或默认的 CDP 专用 Profile 目录是否已初始化并包含浏览器状态。"""
    prof = _resolve_profile_dir(profile_dir)
    if not prof.is_dir():
        return False
    if (prof / "Local State").is_file() or (prof / "Default").is_dir():
        return True
    try:
        return any(p.is_dir() for p in prof.glob("Profile *"))
    except OSError:
        return False


def _parse_devtools_active_port(raw_text: str) -> tuple[int, str]:
    """解析 Chromium `DevToolsActivePort` 文件（第 1 行为端口，第 2 行为浏览器调试路径）。"""
    lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip()]
    if len(lines) < 2:
        raise ValueError("DevToolsActivePort 内容不完整（需要端口与调试路径两行）。")
    if not lines[0].isdigit():
        raise ValueError(f"DevToolsActivePort 端口号非法: {lines[0]!r}")
    port = int(lines[0])
    if not (1 <= port <= 65535):
        raise ValueError(f"DevToolsActivePort 端口超出合法范围: {port}")
    ws_path = lines[1]
    if not ws_path.startswith("/"):
        raise ValueError(f"DevToolsActivePort 路径非法: {ws_path!r}")
    return port, ws_path


def _read_cdp_stderr_tail(profile_dir: Path, max_chars: int = 320) -> str:
    err_file = profile_dir / ".cdp_stderr.log"
    if not err_file.is_file():
        return ""
    try:
        with err_file.open("rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 4096), os.SEEK_SET)
            raw = fh.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if not lines:
        return ""
    prioritized = [ln for ln in lines if any(k in ln.lower() for k in ("error:", "fatal:", "sandbox", "singleton"))]
    chosen = " | ".join((prioritized or lines)[-2:])
    return chosen[:max_chars]


def _linux_needs_no_sandbox_upfront() -> bool:
    if not sys.platform.startswith("linux"):
        return False
    get_euid = getattr(os, "geteuid", None)
    if callable(get_euid):
        try:
            if get_euid() == 0:
                return True
        except OSError:
            pass
    return Path("/.dockerenv").exists() or Path("/run/.containerenv").exists()


def _is_linux_sandbox_crash(stderr_text: str) -> bool:
    low = (stderr_text or "").lower()
    return any(
        tok in low
        for tok in (
            "no usable sandbox",
            "running as root without --no-sandbox",
            "zygote_host_impl_linux",
            "setuid_sandbox_host",
            "namespace_sandbox",
        )
    )


def _wait_for_devtools_active_port(
    proc: subprocess.Popen[Any],
    profile_dir: Path,
    timeout: float = 20.0,
) -> tuple[int, str]:
    """轮询子进程存活与 `DevToolsActivePort` 文件，消除预先绑定/释放端口的 TOCTOU 抢占风险。"""
    port_file = profile_dir / "DevToolsActivePort"
    deadline = time.monotonic() + max(0.5, float(timeout))
    last_err: Exception | None = None

    while time.monotonic() < deadline:
        if port_file.is_file():
            try:
                content = port_file.read_text(encoding="utf-8", errors="replace")
                return _parse_devtools_active_port(content)
            except (OSError, ValueError) as exc:
                last_err = exc
        if proc.poll() is not None and not (sys.platform == "win32" and proc.returncode == 0):
            err_tail = _read_cdp_stderr_tail(profile_dir)
            reason_suffix = f" [stderr: {err_tail}]" if err_tail else "（可能同一 Profile 已被其他浏览器占用）"
            raise RuntimeError(
                i18n.tr(
                    f"CDP 浏览器进程提前退出 (exit={proc.returncode})，未能生成有效的 DevToolsActivePort{reason_suffix}。"
                )
            )
        time.sleep(0.05)

    detail = f" ({last_err})" if last_err else ""
    raise TimeoutError(i18n.tr(f"等待浏览器写入 DevToolsActivePort 超时{detail}。"))


def _build_loopback_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _validate_loopback_ws_url(ws_url: str, expected_port: int | None = None) -> tuple[str, int, str]:
    parsed = urllib.parse.urlparse(str(ws_url or "").strip())
    if parsed.scheme != "ws":
        raise ValueError(f"CDP WebSocket URL 必须使用 ws:// 协议: {ws_url!r}")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("CDP WebSocket URL 禁止包含用户凭据字段。")
    if parsed.hostname != "127.0.0.1":
        raise ValueError(f"CDP WebSocket URL 主机必须严格为 127.0.0.1，收到: {parsed.hostname!r}")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"CDP WebSocket URL 端口非法: {ws_url!r}") from exc
    if port is None or not (1 <= port <= 65535):
        raise ValueError(f"CDP WebSocket URL 缺少有效端口: {ws_url!r}")
    if expected_port is not None and port != int(expected_port):
        raise ValueError(f"CDP WebSocket URL 端口不匹配: 期望 {expected_port}，实际 {port}")
    path = parsed.path or "/"
    if not path.startswith("/"):
        path = "/" + path
    if parsed.query:
        path = f"{path}?{parsed.query}"
    return "127.0.0.1", port, path


def _discover_page_ws_url(
    port: int,
    proc: subprocess.Popen[Any] | None = None,
    target_url: str = GEMINI_APP_URL,
    timeout: float = 15.0,
) -> str:
    """通过 `127.0.0.1:<port>/json/list` 或 `/json/new` 获取并校验页面级 `webSocketDebuggerUrl`。"""
    opener = _build_loopback_opener()
    deadline = time.monotonic() + max(0.5, float(timeout))
    last_exc: Exception | None = None
    tried_new = False

    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None and not (sys.platform == "win32" and proc.returncode == 0):
            raise RuntimeError(i18n.tr("CDP 浏览器进程在页面目标就绪前已退出。"))
        try:
            list_req = urllib.request.Request(f"http://127.0.0.1:{port}/json/list", method="GET")
            with opener.open(list_req, timeout=2.5) as resp:
                targets = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(targets, list):
                pages = [
                    t
                    for t in targets
                    if isinstance(t, dict)
                    and t.get("type") == "page"
                    and str(t.get("webSocketDebuggerUrl") or "").strip()
                ]
                pages.sort(
                    key=lambda t: (
                        0
                        if any(
                            h in str(t.get("url") or "").lower()
                            for h in ("gemini.google.com", "accounts.google.com")
                        )
                        else 1
                    )
                )
                for page in pages:
                    ws_url = str(page["webSocketDebuggerUrl"]).strip()
                    _validate_loopback_ws_url(ws_url, expected_port=port)
                    return ws_url

            if not tried_new:
                tried_new = True
                encoded_target = urllib.parse.quote(target_url, safe=":/?=&")
                new_endpoint = f"http://127.0.0.1:{port}/json/new?{encoded_target}"
                for method in ("PUT", "GET"):
                    try:
                        new_req = urllib.request.Request(new_endpoint, method=method)
                        with opener.open(new_req, timeout=3.0) as resp:
                            created = json.loads(resp.read().decode("utf-8", errors="replace"))
                        if isinstance(created, dict) and created.get("webSocketDebuggerUrl"):
                            ws_url = str(created["webSocketDebuggerUrl"]).strip()
                            _validate_loopback_ws_url(ws_url, expected_port=port)
                            return ws_url
                    except urllib.error.HTTPError as http_err:
                        if http_err.code in (400, 405) and method == "PUT":
                            continue
                        last_exc = http_err
                        break
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
        time.sleep(0.1)

    raise RuntimeError(i18n.tr(f"未能从 DevTools 端口 {port} 获取页面调试 WebSocket 地址: {last_exc}"))


class _CdpWebSocket:
    """加固版零依赖 RFC 6455 WebSocket 客户端（仅限 `ws://127.0.0.1:<expected_port>/...`）。"""

    def __init__(
        self,
        ws_url: str,
        *,
        expected_port: int | None = None,
        timeout: float = 15.0,
    ) -> None:
        host, port, path = _validate_loopback_ws_url(ws_url, expected_port=expected_port)
        self._host = host
        self._port = port
        self._path = path
        self._timeout = float(timeout)
        self._rx_buf = bytearray()
        self._closed = False
        self._close_sent = False
        self._next_id = 1
        self._sock = socket.create_connection((self._host, self._port), timeout=self._timeout)
        try:
            self._perform_handshake()
        except Exception:
            self._force_close_socket()
            raise

    def __enter__(self) -> _CdpWebSocket:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def _force_close_socket(self) -> None:
        self._closed = True
        try:
            self._sock.close()
        except OSError:
            pass

    def _perform_handshake(self) -> None:
        sec_key = base64.b64encode(os.urandom(16)).decode("ascii")
        expected_accept = base64.b64encode(
            hashlib.sha1((sec_key + _WS_GUID).encode("ascii")).digest()
        ).decode("ascii")

        req = (
            f"GET {self._path} HTTP/1.1\r\n"
            f"Host: {self._host}:{self._port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {sec_key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self._sock.sendall(req.encode("ascii"))

        buf = bytearray()
        marker_idx = -1
        while True:
            marker_idx = buf.find(b"\r\n\r\n")
            if marker_idx != -1:
                if marker_idx + 4 > MAX_HANDSHAKE_BYTES:
                    raise RuntimeError(
                        f"WebSocket 握手响应头超出 {MAX_HANDSHAKE_BYTES} 字节上限。"
                    )
                break
            if len(buf) >= MAX_HANDSHAKE_BYTES:
                raise RuntimeError(
                    f"WebSocket 握手响应头超出 {MAX_HANDSHAKE_BYTES} 字节上限。"
                )
            read_budget = min(4096, MAX_HANDSHAKE_BYTES + 4 - len(buf))
            chunk = self._sock.recv(max(1, read_budget))
            if not chunk:
                raise ConnectionError("WebSocket 握手在响应头结束前断开。")
            buf.extend(chunk)

        raw_head = bytes(buf[:marker_idx]).decode("latin-1")
        self._rx_buf = bytearray(buf[marker_idx + 4 :])

        lines = raw_head.split("\r\n")
        status_line = lines[0] if lines else ""
        parts = status_line.split(None, 2)
        if len(parts) < 2 or not parts[0].startswith("HTTP/1.") or parts[1] != "101":
            raise RuntimeError(f"WebSocket 升级握手未返回 101 状态码: {status_line[:120]}")

        headers: dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()

        if headers.get("upgrade", "").lower() != "websocket":
            raise RuntimeError("WebSocket 升级响应缺少有效的 `Upgrade: websocket` 头。")
        conn_tokens = [tok.strip().lower() for tok in headers.get("connection", "").split(",")]
        if "upgrade" not in conn_tokens:
            raise RuntimeError("WebSocket 升级响应缺少有效的 `Connection: Upgrade` 头。")

        got_accept = headers.get("sec-websocket-accept", "")
        if not got_accept or not hmac.compare_digest(got_accept, expected_accept):
            raise RuntimeError("WebSocket `Sec-WebSocket-Accept` SHA-1 签名校验失败。")

    def _read_exact(self, n: int) -> bytes:
        if n <= 0:
            return b""
        if n > MAX_WS_FRAME_BYTES:
            self._force_close_socket()
            raise RuntimeError(f"WebSocket 单帧长度超出上限 ({n} > {MAX_WS_FRAME_BYTES})。")
        while len(self._rx_buf) < n:
            need = n - len(self._rx_buf)
            chunk = self._sock.recv(min(65536, need))
            if not chunk:
                self._closed = True
                raise ConnectionError("WebSocket 连接已关闭。")
            self._rx_buf.extend(chunk)
        out = bytes(self._rx_buf[:n])
        del self._rx_buf[:n]
        return out

    def _send_frame(self, payload: bytes, opcode: int = 0x1, fin: bool = True) -> None:
        if self._closed:
            raise ConnectionError("WebSocket 已关闭，无法发送帧。")
        n = len(payload)
        if n > MAX_WS_FRAME_BYTES:
            raise ValueError(f"发送的 WebSocket 帧超出上限 ({n} > {MAX_WS_FRAME_BYTES})。")
        b0 = (0x80 if fin else 0x00) | (opcode & 0x0F)
        header = bytearray([b0])
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack(">H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack(">Q", n))

        mask = os.urandom(4)
        header.extend(mask)
        masked_payload = bytes(b ^ mask[i & 3] for i, b in enumerate(payload))
        self._sock.sendall(bytes(header) + masked_payload)

    def _recv_frame(self) -> tuple[bool, int, bytes]:
        b1, b2 = self._read_exact(2)
        fin = bool(b1 & 0x80)
        rsv = b1 & 0x70
        if rsv != 0:
            self._force_close_socket()
            raise RuntimeError(f"WebSocket 收到非预期的扩展保留位 (RSV={rsv:#x})。")
        opcode = b1 & 0x0F
        masked = bool(b2 & 0x80)
        length = b2 & 0x7F
        if length == 126:
            length = struct.unpack(">H", self._read_exact(2))[0]
        elif length == 127:
            length = struct.unpack(">Q", self._read_exact(8))[0]

        if opcode >= 0x8 and (not fin or length > 125):
            self._force_close_socket()
            raise RuntimeError("WebSocket 控制帧违反 RFC 6455 长度或分片约束。")
        if length > MAX_WS_FRAME_BYTES:
            self._force_close_socket()
            raise RuntimeError(f"WebSocket 单帧负载超出上限 ({length} > {MAX_WS_FRAME_BYTES})。")

        mask_key = self._read_exact(4) if masked else None
        payload = self._read_exact(length) if length > 0 else b""
        if mask_key is not None:
            payload = bytes(b ^ mask_key[i & 3] for i, b in enumerate(payload))
        return fin, opcode, payload

    def send_text(self, text: str) -> None:
        self._send_frame(text.encode("utf-8"), opcode=0x1, fin=True)

    def recv_message(self, timeout: float | None = None) -> str | None:
        """接收并重组一条完整的 WebSocket 消息；自动响应 Ping 并干净处理 Close。"""
        if self._closed:
            return None
        deadline = (time.monotonic() + float(timeout)) if timeout is not None else None
        fragments: list[bytes] | None = None
        total_bytes = 0

        while True:
            if deadline is not None:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    raise TimeoutError("等待 WebSocket 消息超时。")
                self._sock.settimeout(max(0.05, rem))
            else:
                self._sock.settimeout(self._timeout)

            fin, opcode, payload = self._recv_frame()

            if opcode == 0x9:  # Ping -> 自动回复掩码 Pong
                if not self._closed and not self._close_sent:
                    self._send_frame(payload, opcode=0xA, fin=True)
                continue

            if opcode == 0xA:  # Pong
                continue

            if opcode == 0x8:  # Close -> 回复掩码 Close 并干净关闭
                if not self._close_sent and not self._closed:
                    self._close_sent = True
                    echo = payload[:2] if len(payload) >= 2 else b""
                    try:
                        self._send_frame(echo, opcode=0x8, fin=True)
                    except OSError:
                        pass
                self._force_close_socket()
                return None

            if opcode in (0x1, 0x2):
                if fragments is not None:
                    self._force_close_socket()
                    raise RuntimeError("WebSocket 分片未结束前收到新的起始数据帧。")
                total_bytes = len(payload)
                if total_bytes > MAX_WS_MESSAGE_BYTES:
                    self._force_close_socket()
                    raise RuntimeError(
                        f"WebSocket 消息大小超出上限 ({total_bytes} > {MAX_WS_MESSAGE_BYTES})。"
                    )
                if fin:
                    return payload.decode("utf-8", errors="replace")
                fragments = [payload]
                continue

            if opcode == 0x0:
                if fragments is None:
                    self._force_close_socket()
                    raise RuntimeError("WebSocket 收到无起始帧的孤立分片续接帧 (0x0)。")
                total_bytes += len(payload)
                if total_bytes > MAX_WS_MESSAGE_BYTES:
                    self._force_close_socket()
                    raise RuntimeError(
                        f"WebSocket 分片重组总大小超出上限 ({total_bytes} > {MAX_WS_MESSAGE_BYTES})。"
                    )
                fragments.append(payload)
                if fin:
                    assembled = b"".join(fragments)
                    fragments = None
                    return assembled.decode("utf-8", errors="replace")
                continue

            self._force_close_socket()
            raise RuntimeError(f"不支持的 WebSocket opcode: {opcode:#x}")

    def call(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        *,
        timeout: float = 15.0,
    ) -> dict[str, Any]:
        msg_id = self._next_id
        self._next_id += 1
        req_payload = json.dumps({"id": msg_id, "method": method, "params": params or {}})
        self.send_text(req_payload)

        deadline = time.monotonic() + max(0.2, float(timeout))
        while True:
            rem = deadline - time.monotonic()
            if rem <= 0:
                raise TimeoutError(f"CDP 方法调用超时: {method}")
            raw_msg = self.recv_message(timeout=rem)
            if raw_msg is None:
                raise ConnectionError(f"CDP WebSocket 在等待 {method} 响应时关闭。")
            obj = json.loads(raw_msg)
            if isinstance(obj, dict) and obj.get("id") == msg_id:
                if "error" in obj:
                    raise RuntimeError(
                        f"CDP 调用 {method} 返回错误: {json.dumps(obj['error'], ensure_ascii=False)[:300]}"
                    )
                res = obj.get("result")
                return res if isinstance(res, dict) else {}

    def close(self) -> None:
        if self._closed:
            return
        if not self._close_sent:
            self._close_sent = True
            try:
                self._sock.settimeout(1.0)
                self._send_frame(struct.pack(">H", 1000), opcode=0x8, fin=True)
            except Exception:  # noqa: BLE001
                pass
        self._force_close_socket()


def _filter_google_cookies(raw_cookies: list[dict[str, Any]]) -> dict[str, str]:
    """按 `GOOGLE_COOKIE_WHITELIST` 与 `.google.com` 域名对 CDP `Network.getCookies` 结果做严格二次过滤。"""
    now_ts = time.time()
    candidates: list[dict[str, Any]] = []
    for item in raw_cookies:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if name not in GOOGLE_COOKIE_WHITELIST:
            continue
        domain = str(item.get("domain") or "").strip().lower()
        clean_dom = domain.lstrip(".")
        if clean_dom != "google.com" and not clean_dom.endswith(".google.com"):
            continue
        value = str(item.get("value") or "").strip()
        if not value or any(ch in value for ch in (";", "\r", "\n", "\x00")):
            continue
        try:
            expires = float(item.get("expires") or 0.0)
        except (TypeError, ValueError):
            expires = 0.0
        if expires > 0.0 and expires <= now_ts:
            continue
        candidates.append({"name": name, "value": value, "domain": domain, "expires": expires})

    # 优先使顶级 `.google.com` 域与较新过期时间的条目生效
    candidates.sort(key=lambda c: (1 if c["domain"].startswith(".") else 0, c["expires"]))
    jar: dict[str, str] = {}
    for c in candidates:
        jar[c["name"]] = c["value"]
    return jar


def _launch_cdp_browser(
    *,
    binary_path: str,
    profile_dir: Path,
    headless: bool,
    target_url: str = GEMINI_APP_URL,
    no_sandbox: bool = False,
) -> subprocess.Popen[Any]:
    port_file = profile_dir / "DevToolsActivePort"
    err_file = profile_dir / ".cdp_stderr.log"
    for stale_f in (port_file, err_file):
        try:
            stale_f.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass

    cmd = [
        binary_path,
        "--remote-debugging-port=0",
        "--remote-debugging-address=127.0.0.1",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    if headless:
        cmd.append("--headless=new")
        cmd.append("--disable-gpu")
        if sys.platform.startswith("linux"):
            cmd.append("--disable-dev-shm-usage")
    if no_sandbox or _linux_needs_no_sandbox_upfront():
        cmd.append("--no-sandbox")

    popen_kwargs: dict[str, Any] = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if sys.platform == "win32":
        if headless:
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    else:
        popen_kwargs["start_new_session"] = True

    cmd.append(target_url)

    err_fd: int | None = None
    try:
        err_fd = os.open(str(err_file), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | _O_BINARY, 0o600)
        popen_kwargs["stderr"] = err_fd
    except OSError:
        err_fd = None

    try:
        proc = subprocess.Popen(cmd, **popen_kwargs)
    finally:
        if err_fd is not None:
            try:
                os.close(err_fd)
            except OSError:
                pass

    if type(proc) is subprocess.Popen:
        if sys.platform == "win32":
            _attach_win32_browser_job(proc)
        else:
            setattr(proc, "_agx_own_pgrp", True)
        setattr(proc, "_agx_stderr_file", err_file)
    return proc


def _attach_win32_browser_job(proc: subprocess.Popen[Any]) -> None:
    """将 Windows 浏览器根进程绑定至内核 Job Object，确保子孙进程（Crashpad/NetworkService/LevelDB）零孤儿残留。"""
    raw_proc_h = getattr(proc, "_handle", None)
    if sys.platform != "win32" or not raw_proc_h:
        return
    try:
        import ctypes
        from ctypes import wintypes

        class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class _IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_uint64),
                ("WriteOperationCount", ctypes.c_uint64),
                ("OtherOperationCount", ctypes.c_uint64),
                ("ReadTransferCount", ctypes.c_uint64),
                ("WriteTransferCount", ctypes.c_uint64),
                ("OtherTransferCount", ctypes.c_uint64),
            ]

        class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", _IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        k32 = ctypes.windll.kernel32
        create_job = k32.CreateJobObjectW
        create_job.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        create_job.restype = wintypes.HANDLE
        set_info = k32.SetInformationJobObject
        set_info.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        set_info.restype = wintypes.BOOL
        assign_job = k32.AssignProcessToJobObject
        assign_job.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        assign_job.restype = wintypes.BOOL
        close_h = k32.CloseHandle
        close_h.argtypes = [wintypes.HANDLE]
        close_h.restype = wintypes.BOOL

        h_job = create_job(None, None)
        if not h_job:
            return
        ext_info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        ext_info.BasicLimitInformation.LimitFlags = 0x00002000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        set_info(h_job, 9, ctypes.byref(ext_info), ctypes.sizeof(ext_info))
        if assign_job(h_job, wintypes.HANDLE(int(raw_proc_h))):
            setattr(proc, "_agx_win_job", int(h_job))
        else:
            close_h(h_job)
    except Exception:  # noqa: BLE001
        pass


def _close_win32_browser_job(proc: subprocess.Popen[Any], *, force_terminate: bool) -> bool:
    """回收 Windows Job Object 内全部浏览器子孙进程并阻塞等待 ActiveProcesses 归零（NTFS 文件句柄 100% 释放）。"""
    raw_job = getattr(proc, "_agx_win_job", 0)
    if not raw_job:
        return False
    setattr(proc, "_agx_win_job", 0)
    try:
        import ctypes
        from ctypes import wintypes

        class _JOBOBJECT_BASIC_ACCOUNTING_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("TotalUserTime", ctypes.c_int64),
                ("TotalKernelTime", ctypes.c_int64),
                ("ThisPeriodTotalUserTime", ctypes.c_int64),
                ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                ("TotalPageFaultCount", wintypes.DWORD),
                ("TotalProcesses", wintypes.DWORD),
                ("ActiveProcesses", wintypes.DWORD),
                ("TotalTerminatedProcesses", wintypes.DWORD),
            ]

        k32 = ctypes.windll.kernel32
        term_job = k32.TerminateJobObject
        term_job.argtypes = [wintypes.HANDLE, wintypes.UINT]
        term_job.restype = wintypes.BOOL
        query_job = k32.QueryInformationJobObject
        query_job.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
        ]
        query_job.restype = wintypes.BOOL
        close_h = k32.CloseHandle
        close_h.argtypes = [wintypes.HANDLE]
        close_h.restype = wintypes.BOOL

        h_job = wintypes.HANDLE(int(raw_job))
        try:
            terminated = False
            if force_terminate:
                term_job(h_job, 1)
                terminated = True
            t0 = time.monotonic()
            deadline = t0 + 3.0
            acct = _JOBOBJECT_BASIC_ACCOUNTING_INFORMATION()
            while time.monotonic() < deadline:
                if not query_job(h_job, 1, ctypes.byref(acct), ctypes.sizeof(acct), None):
                    break
                if int(acct.ActiveProcesses) == 0:
                    break
                if not terminated and (time.monotonic() - t0) >= 0.25:
                    term_job(h_job, 1)
                    terminated = True
                time.sleep(0.015)
            return True
        finally:
            close_h(h_job)
    except Exception:  # noqa: BLE001
        return False


def _cleanup_proc_stderr_file(proc: subprocess.Popen[Any] | None) -> None:
    err_f = getattr(proc, "_agx_stderr_file", None)
    if isinstance(err_f, Path):
        attempts = 20 if sys.platform == "win32" else 1
        for idx in range(attempts):
            try:
                err_f.unlink(missing_ok=True)
                return
            except PermissionError:
                if idx + 1 >= attempts:
                    return
                time.sleep(0.025)
            except OSError:
                return


def _terminate_browser_process(
    proc: subprocess.Popen[Any] | None,
    ws: _CdpWebSocket | None = None,
) -> None:
    """可靠关闭 CDP 连接并回收整个浏览器进程树（优先等待 Browser.close 刷盘 Cookie，超时再强杀）。"""
    browser_close_sent = False
    if ws is not None:
        try:
            ws.call("Browser.close", {}, timeout=1.5)
            browser_close_sent = True
        except Exception:  # noqa: BLE001
            pass
        finally:
            try:
                ws.close()
            except Exception:  # noqa: BLE001
                pass

    if proc is None:
        return

    # 真实浏览器收到 Browser.close 后需约 30~300ms 将 Network Service 内存 Cookie 刷入 SQLite；
    # 若立即发送 SIGTERM 会腰斩 Linux Chromium 的异步 FlushStore 导致新登录/轮换 Cookie 丢失。
    if browser_close_sent and type(proc) is subprocess.Popen:
        grace_deadline = time.monotonic() + 1.5
        while time.monotonic() < grace_deadline:
            if proc.poll() is not None:
                break
            time.sleep(0.02)

    # Windows 下优先通过内核 Job Object 同步回收全部子孙进程并等待 ActiveProcesses == 0，
    # 彻底消除 TerminateProcess/taskkill 异步退出导致的 NTFS WinError 32 文件句柄占用。
    if sys.platform == "win32" and type(proc) is subprocess.Popen:
        still_running = proc.poll() is None
        job_handled = _close_win32_browser_job(proc, force_terminate=still_running)
        if not job_handled and still_running:
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    capture_output=True,
                    timeout=5,
                    check=False,
                )
            except Exception:  # noqa: BLE001
                pass

    try:
        if proc.poll() is None:
            proc.terminate()
    except Exception:  # noqa: BLE001
        pass

    try:
        proc.wait(timeout=3)
        _cleanup_proc_stderr_file(proc)
        return
    except subprocess.TimeoutExpired:
        pass
    except Exception:  # noqa: BLE001
        if proc.poll() is not None:
            _cleanup_proc_stderr_file(proc)
            return

    if sys.platform == "win32":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
                timeout=5,
                check=False,
            )
        except Exception:  # noqa: BLE001
            pass
        try:
            proc.wait(timeout=2)
        except Exception:  # noqa: BLE001
            pass
    else:
        if getattr(proc, "_agx_own_pgrp", None) is True and isinstance(getattr(proc, "pid", None), int) and proc.pid > 0:
            killpg_fn = getattr(os, "killpg", None)
            if callable(killpg_fn):
                try:
                    killpg_fn(proc.pid, getattr(signal, "SIGKILL", 9))
                except Exception:  # noqa: BLE001
                    pass
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass
        try:
            proc.wait(timeout=2)
        except Exception:  # noqa: BLE001
            pass
    _cleanup_proc_stderr_file(proc)


def _poll_cookies_until_ready(
    *,
    ws: _CdpWebSocket,
    port: int,
    proc: subprocess.Popen[Any] | None,
    headless: bool,
    timeout: float,
) -> tuple[dict[str, str], _CdpWebSocket]:
    """事件/轮询驱动采集：一旦核心键齐备且 `document.readyState == 'complete'` 立即结束。"""
    deadline = time.monotonic() + max(1.0, float(timeout))
    active_ws = ws
    poll_interval = 0.25 if headless else 0.5

    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None and not (sys.platform == "win32" and proc.returncode == 0):
            raise RuntimeError(i18n.tr("浏览器窗口已关闭，中止 CDP 会话采集。"))

        rem = max(0.5, min(8.0, deadline - time.monotonic()))
        try:
            cookie_res = active_ws.call(
                "Network.getCookies",
                {"urls": list(CDP_GOOGLE_COOKIE_URLS)},
                timeout=rem,
            )
            jar = _filter_google_cookies(list(cookie_res.get("cookies") or []))

            eval_res = active_ws.call(
                "Runtime.evaluate",
                {"expression": "document.readyState", "returnByValue": True},
                timeout=rem,
            )
            inner = eval_res.get("result") if isinstance(eval_res.get("result"), dict) else {}
            ready_state = str(inner.get("value") or "").strip().lower()
        except (ConnectionError, OSError, RuntimeError, TimeoutError):
            if not headless and (proc is None or proc.poll() is None) and time.monotonic() + 1.0 < deadline:
                # 交互式登录期间用户可能关闭初始标签页并打开新标签页，尝试重连活跃 page 目标
                try:
                    active_ws.close()
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(poll_interval)
                try:
                    new_ws_url = _discover_page_ws_url(
                        port,
                        proc=proc,
                        target_url=GEMINI_APP_URL,
                        timeout=min(3.0, max(0.6, deadline - time.monotonic())),
                    )
                    active_ws = _CdpWebSocket(new_ws_url, expected_port=port, timeout=10.0)
                except Exception:  # noqa: BLE001
                    pass
                continue
            raise

        if CORE_REQUIRED_KEYS.issubset(jar.keys()) and ready_state == "complete":
            if headless and _HEADLESS_SETTLE_SEC > 0:
                time.sleep(_HEADLESS_SETTLE_SEC)
                try:
                    cookie_res2 = active_ws.call(
                        "Network.getCookies",
                        {"urls": list(CDP_GOOGLE_COOKIE_URLS)},
                        timeout=max(1.0, min(5.0, deadline - time.monotonic() + 1.0)),
                    )
                    jar2 = _filter_google_cookies(list(cookie_res2.get("cookies") or []))
                    if CORE_REQUIRED_KEYS.issubset(jar2.keys()):
                        jar = jar2
                except Exception:  # noqa: BLE001
                    pass
            return jar, active_ws

        sleep_for = min(poll_interval, max(0.05, deadline - time.monotonic()))
        if sleep_for > 0:
            time.sleep(sleep_for)

    raise TimeoutError(
        i18n.tr("等待 Google 核心会话 Cookie (`__Secure-1PSID`, `SAPISID`) 就绪超时。")
    )


def _harvest_cdp_session(
    *,
    browser_hint: str,
    profile_dir: Path | None,
    headless: bool,
    timeout: int,
) -> tuple[str, str, Path]:
    """拉起专用 Profile 浏览器完成零 TOCTOU 采集并确保回收整个进程树。

    返回 `(cookie_str, detected_browser_name, effective_profile_dir)`。
    """
    eff_hint = browser_hint
    if not str(eff_hint or "").strip():
        try:
            import agx_cli as ga

            ucfg = ga._load_user_cfg()
            cfg_b = str((ucfg.get("auth") or {}).get("browser") or "auto").strip()
            if cfg_b.lower() not in ("", "auto", "cdp"):
                try:
                    find_chromium_binary(cfg_b)
                    eff_hint = cfg_b
                except Exception:  # noqa: BLE001
                    eff_hint = "auto"
        except Exception:  # noqa: BLE001
            eff_hint = "auto"

    binary_path, detected_name = find_chromium_binary(eff_hint)
    eff_prof = _ensure_secure_profile_dir(profile_dir)

    total_budget = max(2.0, float(timeout))
    startup_budget = min(20.0, total_budget * 0.6) if total_budget > 5.0 else total_budget * 0.5
    overall_deadline = time.monotonic() + total_budget

    proc: subprocess.Popen[Any] | None = None
    ws: _CdpWebSocket | None = None
    try:
        used_no_sandbox = _linux_needs_no_sandbox_upfront()
        proc = _launch_cdp_browser(
            binary_path=binary_path,
            profile_dir=eff_prof,
            headless=headless,
            target_url=GEMINI_APP_URL,
            no_sandbox=used_no_sandbox,
        )
        try:
            port, _ws_browser_path = _wait_for_devtools_active_port(
                proc,
                eff_prof,
                timeout=startup_budget,
            )
        except RuntimeError as launch_exc:
            # Ubuntu 23.10+/Debian AppArmor 禁用非特权 userns 时，按需降级重试一次 --no-sandbox
            if (
                sys.platform.startswith("linux")
                and not used_no_sandbox
                and (_is_linux_sandbox_crash(str(launch_exc)) or _is_linux_sandbox_crash(_read_cdp_stderr_tail(eff_prof)))
            ):
                _terminate_browser_process(proc)
                proc = _launch_cdp_browser(
                    binary_path=binary_path,
                    profile_dir=eff_prof,
                    headless=headless,
                    target_url=GEMINI_APP_URL,
                    no_sandbox=True,
                )
                retry_budget = max(1.0, min(startup_budget, overall_deadline - time.monotonic()))
                port, _ws_browser_path = _wait_for_devtools_active_port(
                    proc,
                    eff_prof,
                    timeout=retry_budget,
                )
            else:
                raise
        rem_for_target = max(1.0, min(15.0, overall_deadline - time.monotonic()))
        page_ws_url = _discover_page_ws_url(
            port,
            proc=proc,
            target_url=GEMINI_APP_URL,
            timeout=rem_for_target,
        )
        ws = _CdpWebSocket(page_ws_url, expected_port=port, timeout=min(15.0, max(2.0, overall_deadline - time.monotonic())))
        rem_for_poll = max(1.0, overall_deadline - time.monotonic())
        jar, ws = _poll_cookies_until_ready(
            ws=ws,
            port=port,
            proc=proc,
            headless=headless,
            timeout=rem_for_poll,
        )
        cookie_str = "; ".join(f"{k}={v}" for k, v in jar.items())
        return cookie_str, detected_name, eff_prof
    finally:
        _terminate_browser_process(proc, ws=ws)


def _restore_file_bytes(path: Path, orig_bytes: bytes | None) -> None:
    """字节级无损恢复目标凭证/状态文件（若调用前不存在则删除本次产生的临时残留）。"""
    import agx_cli as ga

    if orig_bytes is None:
        try:
            if path.exists() or path.is_symlink():
                path.unlink()
        except OSError:
            pass
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.parent / f".{path.name}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex[:8]}.rb.tmp"
    try:
        fd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | _O_BINARY, 0o600)
        try:
            os.write(fd, orig_bytes)
        finally:
            os.close(fd)
        try:
            os.chmod(tmp_path, 0o600)
        except OSError:
            pass
        os.replace(tmp_path, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        ga._tighten_win32_user_acl(path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _read_json_dict(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _run_targeted_sync(
    *,
    cookie_str: str,
    cookie_source: dict[str, Any],
    cookie_file: Path | None,
    state_file: Path | None,
    expected_email: str,
    implicit_email: str,
    authuser: str,
    palette: Any,
    quiet: bool,
) -> tuple[bool, str, dict[str, Any]]:
    """对指定 `cookie_file` / `state_file` 执行受控同步（绝不篡改全局默认文件），失败或串号时无损回滚原字节。"""
    import agx_cli as ga

    default_cf = Path(ga.COOKIE_FILE)
    default_sf = Path(ga.STATE_FILE)
    target_cf = Path(cookie_file).expanduser() if cookie_file is not None else default_cf
    target_sf = Path(state_file).expanduser() if state_file is not None else default_sf
    is_default_target = (target_cf.resolve() == default_cf.resolve()) and (target_sf.resolve() == default_sf.resolve())

    orig_cookie_bytes = target_cf.read_bytes() if target_cf.is_file() else None
    orig_state_bytes = target_sf.read_bytes() if target_sf.is_file() else None
    prior_target_state = _read_json_dict(target_sf)

    clean_au = str(authuser or "").strip()
    if clean_au and clean_au.lower() != "auto":
        eff_au: str | None = clean_au
    else:
        prev_au = str(prior_target_state.get("authuser") or "").strip()
        eff_au = prev_au if prev_au else None

    exp_em = str(expected_email or "").strip().lower()
    imp_em = str(implicit_email or "").strip().lower()
    committed = False

    try:
        ga.write_secret_file(target_cf, cookie_str.strip() + "\n")

        sig = inspect.signature(ga.perform_sync)
        params = sig.parameters
        sync_kwargs: dict[str, Any] = {
            "cookie_file": target_cf,
            "allow_unauth": False,
            "quiet": quiet,
            "authuser_override": eff_au,
        }
        if palette is not None and "palette" in params:
            sync_kwargs["palette"] = palette

        if "state_file" in params:
            sync_kwargs["state_file"] = target_sf
            if "write_env" in params:
                sync_kwargs["write_env"] = is_default_target
            new_state = ga.perform_sync(**sync_kwargs)
        else:
            with ga._STATE_LOCK:
                saved_cf = ga.COOKIE_FILE
                saved_sf = ga.STATE_FILE
                saved_lf = ga.STATE_LOCK_FILE
                saved_ef = ga.ENV_FILE
                temp_ef = target_sf.with_name(f".{target_sf.name}.env.tmp")
                had_temp_ef = temp_ef.exists()
                try:
                    if not is_default_target:
                        ga.COOKIE_FILE = target_cf
                        ga.STATE_FILE = target_sf
                        ga.STATE_LOCK_FILE = target_sf.with_name(f".{target_sf.name}.lock")
                        ga.ENV_FILE = temp_ef
                    new_state = ga.perform_sync(**sync_kwargs)
                finally:
                    ga.COOKIE_FILE = saved_cf
                    ga.STATE_FILE = saved_sf
                    ga.STATE_LOCK_FILE = saved_lf
                    ga.ENV_FILE = saved_ef
                    if not is_default_target and not had_temp_ef and temp_ef.exists():
                        try:
                            temp_ef.unlink()
                        except OSError:
                            pass

        if not isinstance(new_state, dict) or not new_state.get("logged_in"):
            return False, "", {}

        got_em = str(new_state.get("email") or "").strip().lower()
        if exp_em and got_em != exp_em:
            return False, "", {}
        if not exp_em and imp_em and got_em and got_em != imp_em:
            return False, "", {}

        disk_state = _read_json_dict(target_sf)
        merged_state = dict(prior_target_state)
        merged_state.update(disk_state)
        merged_state.update(new_state)
        for transient_k in ("_account_name", "_account_dir", "_cookie_file", "_state_file", "_refreshed_cookie"):
            merged_state.pop(transient_k, None)
        merged_state["cookie_source"] = dict(cookie_source)

        if is_default_target:
            with ga._state_flock():
                ga.write_secret_file(target_sf, json.dumps(merged_state, ensure_ascii=False, indent=2) + "\n")
        else:
            ga.write_secret_file(target_sf, json.dumps(merged_state, ensure_ascii=False, indent=2) + "\n")

        out_state = dict(merged_state)
        committed = True
        return True, cookie_str, out_state
    except Exception:  # noqa: BLE001
        return False, "", {}
    finally:
        if not committed:
            _restore_file_bytes(target_cf, orig_cookie_bytes)
            _restore_file_bytes(target_sf, orig_state_bytes)


def interactive_cdp_login(
    *,
    browser_hint: str = "",
    profile_dir: Path | None = None,
    cookie_file: Path | None = None,
    state_file: Path | None = None,
    authuser: str = "",
    palette: Any = None,
    quiet: bool = False,
    timeout: int = 300,
    expected_email: str = "",
) -> tuple[bool, str, dict[str, Any]]:
    """打开可见专用 Profile 浏览器窗口完成交互式 Google 登录并自动采集与同步。"""
    import agx_cli as ga

    pal = palette or ga.AnsiPalette("auto")
    if not quiet:
        print(
            pal.meta(
                i18n.tr(
                    "正在启动专用 Profile 浏览器窗口（127.0.0.1 随机临时端口），请在窗口中完成 Google 登录..."
                )
            ),
            flush=True,
        )

    try:
        cookie_str, detected_name, eff_prof = _harvest_cdp_session(
            browser_hint=browser_hint,
            profile_dir=profile_dir,
            headless=False,
            timeout=timeout,
        )
    except Exception as exc:  # noqa: BLE001
        if not quiet:
            print(pal.warn(i18n.tr(f"CDP 交互式登录未能获取会话: {exc}")), flush=True)
        return False, "", {}

    cookie_source = {
        "mode": "cdp",
        "browser": detected_name,
        "profile_dir": str(eff_prof),
    }
    ok, ck, st = _run_targeted_sync(
        cookie_str=cookie_str,
        cookie_source=cookie_source,
        cookie_file=cookie_file,
        state_file=state_file,
        expected_email=expected_email,
        implicit_email="",
        authuser=authuser,
        palette=pal,
        quiet=quiet,
    )
    if ok and not quiet:
        print(
            pal.ok(
                i18n.tr(
                    f"已通过 CDP ({detected_name}) 完成 Google 会话绑定，后续过期将后台无头自动续期。"
                )
            ),
            flush=True,
        )
    return ok, ck, st


def refresh_from_cdp(
    *,
    browser_hint: str = "",
    profile_dir: Path | None = None,
    cookie_file: Path | None = None,
    state_file: Path | None = None,
    expected_email: str = "",
    authuser: str = "",
    palette: Any = None,
    quiet: bool = True,
    timeout: int = 45,
) -> tuple[bool, str, dict[str, Any]]:
    """通过无头 CDP 专用 Profile 刷新 `.google.com` 白名单会话 Cookie 并验证同步。"""
    import agx_cli as ga

    pal = palette or ga.AnsiPalette("auto")
    if not quiet:
        print(
            pal.meta(
                i18n.tr("正在通过无头 DevTools/CDP 续期 Google 会话 (仅读取 .google.com 白名单键)...")
            ),
            flush=True,
        )

    try:
        cookie_str, detected_name, eff_prof = _harvest_cdp_session(
            browser_hint=browser_hint,
            profile_dir=profile_dir,
            headless=True,
            timeout=timeout,
        )
    except Exception as exc:  # noqa: BLE001
        if not quiet:
            print(pal.warn(i18n.tr(f"CDP 无头续期失败: {exc}")), flush=True)
        return False, "", {}

    cookie_source = {
        "mode": "cdp",
        "browser": detected_name,
        "profile_dir": str(eff_prof),
    }
    ok, ck, st = _run_targeted_sync(
        cookie_str=cookie_str,
        cookie_source=cookie_source,
        cookie_file=cookie_file,
        state_file=state_file,
        expected_email=expected_email,
        implicit_email="",
        authuser=authuser,
        palette=pal,
        quiet=quiet,
    )
    if ok and not quiet:
        print(pal.ok(i18n.tr(f"已通过无头 CDP ({detected_name}) 刷新 Google 会话。")), flush=True)
    return ok, ck, st


def try_auto_refresh_from_cdp(
    state: dict[str, Any],
    *,
    cookie_file: Path | None = None,
    state_file: Path | None = None,
    profile_dir: Path | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """会话遇到 1061/401 轮换过期时的自动 CDP 后台续期入口（支持单账号与多账号池隔离路径）。"""
    import agx_cli as ga

    st = state if isinstance(state, dict) else {}
    src = st.get("cookie_source") if isinstance(st.get("cookie_source"), dict) else {}

    eff_cf = (
        Path(cookie_file).expanduser()
        if cookie_file is not None
        else (Path(str(st["_cookie_file"])) if st.get("_cookie_file") else Path(ga.COOKIE_FILE))
    )
    eff_sf = (
        Path(state_file).expanduser()
        if state_file is not None
        else (Path(str(st["_state_file"])) if st.get("_state_file") else Path(ga.STATE_FILE))
    )

    if profile_dir is not None:
        eff_prof: Path | None = Path(profile_dir).expanduser()
    elif src.get("profile_dir"):
        eff_prof = Path(str(src["profile_dir"])).expanduser()
    elif st.get("_account_dir"):
        eff_prof = Path(str(st["_account_dir"])).expanduser() / "cdp-profile"
    else:
        eff_prof = _resolve_profile_dir(None)

    if src.get("mode") != "cdp":
        cfg_browser = ""
        try:
            cfg_browser = str((ga._load_user_cfg().get("auth") or {}).get("browser") or "").strip().lower()
        except Exception:  # noqa: BLE001
            cfg_browser = ""
        if (sys.platform != "win32" and cfg_browser != "cdp") or not has_cdp_profile(eff_prof):
            return False, "", {}

    target_key = str(eff_cf.resolve())
    with _AUTO_REFRESH_LOCK:
        now = time.monotonic()
        last_ok_ts = _LAST_AUTO_REFRESH_BY_TARGET.get(target_key, 0.0)
        if last_ok_ts > 0.0 and (now - last_ok_ts) < _MIN_REFRESH_INTERVAL_SEC and eff_cf.is_file():
            try:
                cached_ck = ga.load_cookie(eff_cf)
            except Exception:  # noqa: BLE001
                cached_ck = ""
            cached_st = _read_json_dict(eff_sf) or dict(st)
            for tk in ("_account_name", "_account_dir", "_cookie_file", "_state_file"):
                if tk in st:
                    cached_st[tk] = st[tk]
            if cached_ck and cached_st.get("logged_in"):
                return True, cached_ck, cached_st

        browser_hint = str(src.get("browser") or "").strip()
        prev_au = str(st.get("authuser") or "").strip()
        prev_email = str(st.get("email") or "").strip()

        try:
            cookie_str, detected_name, resolved_prof = _harvest_cdp_session(
                browser_hint=browser_hint,
                profile_dir=eff_prof,
                headless=True,
                timeout=45,
            )
        except Exception:  # noqa: BLE001
            return False, "", {}

        cookie_source = {
            "mode": "cdp",
            "browser": detected_name,
            "profile_dir": str(resolved_prof),
        }
        ok, new_ck, new_st = _run_targeted_sync(
            cookie_str=cookie_str,
            cookie_source=cookie_source,
            cookie_file=eff_cf,
            state_file=eff_sf,
            expected_email="",
            implicit_email=prev_email,
            authuser=prev_au,
            palette=None,
            quiet=True,
        )
        if not ok:
            return False, "", {}

        _LAST_AUTO_REFRESH_BY_TARGET[target_key] = time.monotonic()
        for tk in ("_account_name", "_account_dir", "_cookie_file", "_state_file"):
            if tk in st:
                new_st[tk] = st[tk]
        return True, new_ck, new_st
