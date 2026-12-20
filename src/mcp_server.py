#!/usr/bin/env python3
"""Gemini Agent Stdio MCP Server 与脱离进程组持久化后台任务引擎。

核心设计：
- 零第三方依赖（仅 Python 3 标准库 + 同目录 agx_cli / interactive_support）。
- 严格遵循 MCP stdio JSON-RPC 2.0 换行分帧协议（stdout 仅输出 JSON-RPC 消息，零杂音）。
- 兼容长驻 MCP 客户端与短生命周期按需 stdio 调用器：
  每个异步任务均写入 0600 持久化账本并使用独立脱离会话（start_new_session=True）子进程执行，
  单次 stdio 进程退出后，后台 Worker 仍可稳定跑完长程 Carbon Deep Think 任务。
- 安全门禁：遇到 154 高危操作确认卡时任务强制进入 `needs_approval`，必须显式传
  `user_confirmed=true` 才允许提交决定，严禁 MCP 层静默代签。
- 本地文件隔离契约：MCP 层严格不解析、不自动内联提示词中的 `@file` 本地路径，
  防止远端网页内容通过间接提示词注入诱导读取本地源码外传。
"""

from __future__ import annotations

import atexit
import codecs
import concurrent.futures
import copy
import datetime
try:
    import fcntl
except ImportError:  # Windows: POSIX-only module
    import agx_fcntl_win as fcntl  # type: ignore[no-redef]
import hashlib
import http.client
import json
import os
import re
import signal
import socket
import ssl
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import uuid
from collections import deque
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

import account_pool as ap
import agx_cli as ga
import i18n
import interactive_support as isup

SERVER_NAME = "agx-mcp"
SERVER_VERSION = "1.0.0"
SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")

TASK_ID_RE = re.compile(r"^[a-z0-9_-]{8,64}$")
TASK_TTL_SECONDS = 7 * 86400
RELAY_TTL_SECONDS = 30 * 86400
MAX_TIMEOUT_SECONDS = 3600
MIN_TIMEOUT_SECONDS = 30
# Antigravity and most MCP clients default to a 60s tools/call timeout unless overridden.
# Default to 45s (~15s safety margin below 60s); hosts with >=120s timeout may set
# AGX_MCP_MAX_WAIT_SECONDS up to 90.0.
DEFAULT_MAX_WAIT_SECONDS = 45.0
HARD_MAX_WAIT_SECONDS = 90.0
MAX_WAIT_SECONDS = DEFAULT_MAX_WAIT_SECONDS
PROACTIVE_CDP_REFRESH_INTERVAL_SECONDS = 16 * 60
_HTTP_POOL_MAX_PER_HOST = 4
_HTTP_POOL_IDLE_TTL_SECONDS = 90.0


def _get_max_wait_seconds() -> float:
    raw = os.environ.get("AGX_MCP_MAX_WAIT_SECONDS", "").strip()
    if raw:
        try:
            val = float(raw)
            return max(5.0, min(val, HARD_MAX_WAIT_SECONDS))
        except ValueError:
            pass
    return DEFAULT_MAX_WAIT_SECONDS


def _get_cdp_refresh_interval_seconds() -> float:
    raw = os.environ.get("AGX_MCP_CDP_REFRESH_INTERVAL_SECONDS", "").strip()
    if raw:
        try:
            return float(raw)
        except ValueError:
            pass
    return float(PROACTIVE_CDP_REFRESH_INTERVAL_SECONDS)


# ---------------------------------------------------------------------------
# In-process persistent worker pool, HTTPS keep-alive pool & CDP refresh
# ---------------------------------------------------------------------------

_SHUTDOWN_EVENT = threading.Event()
_RUNTIME_LOCK = threading.Lock()
_RUNTIME_ACTIVE = False
_WORKER_POOL_LOCK = threading.Lock()
_WORKER_EXECUTOR: concurrent.futures.ThreadPoolExecutor | None = None
_INPROC_TASKS_LOCK = threading.Lock()
_INPROC_TASKS: dict[str, dict[str, Any]] = {}
_AUTH_REFRESH_LOCK = threading.Lock()
_CDP_REFRESH_LOCK = threading.Lock()
_CDP_REFRESH_THREAD: threading.Thread | None = None
_ORIG_STREAM_HTTP_RAW_CALLBACK: Callable[..., Any] | None = None


class _HttpsKeepAlivePool:
    """Thread-safe stdlib HTTPSConnection keep-alive pool keyed by (host, port)."""

    def __init__(
        self,
        *,
        max_per_host: int = _HTTP_POOL_MAX_PER_HOST,
        idle_ttl: float = _HTTP_POOL_IDLE_TTL_SECONDS,
    ) -> None:
        self._max_per_host = max(1, int(max_per_host))
        self._idle_ttl = max(1.0, float(idle_ttl))
        self._lock = threading.Lock()
        self._idle: dict[tuple[str, int], deque[tuple[float, http.client.HTTPSConnection]]] = {}
        self._ssl_ctx: ssl.SSLContext | None = None
        self._stats = {"created": 0, "reused": 0, "retries": 0, "closed": 0}

    def _get_ssl_context(self) -> ssl.SSLContext:
        if self._ssl_ctx is None:
            self._ssl_ctx = ssl.create_default_context()
        return self._ssl_ctx

    def _close_conn_quiet(self, conn: http.client.HTTPSConnection) -> None:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
        with self._lock:
            self._stats["closed"] += 1

    def acquire(self, host: str, port: int, timeout: float) -> tuple[http.client.HTTPSConnection, bool]:
        key = (host, int(port))
        now = time.monotonic()
        stale: list[http.client.HTTPSConnection] = []
        chosen: http.client.HTTPSConnection | None = None
        with self._lock:
            bucket = self._idle.get(key)
            while bucket:
                ts, conn = bucket.pop()  # LIFO picks warmest socket first
                if (now - ts) > self._idle_ttl or getattr(conn, "sock", None) is None:
                    stale.append(conn)
                    continue
                chosen = conn
                break
        for sc in stale:
            self._close_conn_quiet(sc)
        if chosen is not None:
            try:
                if chosen.sock is not None:
                    chosen.sock.settimeout(max(0.5, float(timeout)))
                chosen.timeout = max(0.5, float(timeout))
            except Exception:  # noqa: BLE001
                self._close_conn_quiet(chosen)
                chosen = None
            else:
                with self._lock:
                    self._stats["reused"] += 1
                return chosen, True
        with self._lock:
            self._stats["created"] += 1
            ctx = self._get_ssl_context()
        return http.client.HTTPSConnection(host, int(port), timeout=max(0.5, float(timeout)), context=ctx), False

    def release(self, host: str, port: int, conn: http.client.HTTPSConnection) -> None:
        if _SHUTDOWN_EVENT.is_set() or getattr(conn, "sock", None) is None:
            self._close_conn_quiet(conn)
            return
        key = (host, int(port))
        evict: list[http.client.HTTPSConnection] = []
        with self._lock:
            bucket = self._idle.setdefault(key, deque())
            bucket.append((time.monotonic(), conn))
            while len(bucket) > self._max_per_host:
                _, old_conn = bucket.popleft()
                evict.append(old_conn)
        for old_conn in evict:
            self._close_conn_quiet(old_conn)

    def discard(self, conn: http.client.HTTPSConnection, *, is_retry: bool = False) -> None:
        if is_retry:
            with self._lock:
                self._stats["retries"] += 1
        self._close_conn_quiet(conn)

    def close_all(self) -> None:
        to_close: list[http.client.HTTPSConnection] = []
        with self._lock:
            for bucket in self._idle.values():
                while bucket:
                    _, conn = bucket.popleft()
                    to_close.append(conn)
            self._idle.clear()
        for conn in to_close:
            self._close_conn_quiet(conn)

    def stats(self) -> dict[str, int]:
        with self._lock:
            return dict(self._stats)


_HTTP_POOL = _HttpsKeepAlivePool()


def _parse_header_list(headers: list[str], body_len: int) -> dict[str, str]:
    parsed: dict[str, str] = {
        "User-Agent": ga._get_effective_user_agent(),
        "Connection": "keep-alive",
        "Accept-Encoding": "identity",
        "Content-Length": str(body_len),
    }
    for raw_h in headers:
        if ":" not in raw_h:
            continue
        k, v = raw_h.split(":", 1)
        k = k.strip()
        if not k or k.lower() in ("host", "content-length", "connection"):
            continue
        parsed[k] = v.strip()
    return parsed


def _pooled_stream_http_raw_callback(
    url: str,
    headers: list[str],
    body: str,
    timeout: int,
    on_frame: Callable[[dict[str, Any], dict[str, Any]], None] | None = None,
    cancel_event: threading.Event | None = None,
    stall_timeout: float | None = None,
) -> tuple[str, str, list[dict[str, Any]], bool, str, bool]:
    """Keep-alive HTTPSConnection replacement for per-turn curl subprocesses in mcp-serve."""
    orig_cb = _ORIG_STREAM_HTTP_RAW_CALLBACK
    proxy_url = ""
    try:
        proxy_url = ga._get_configured_proxy()
    except Exception:  # noqa: BLE001
        proxy_url = ""
    parsed_url = urllib.parse.urlsplit(url)
    if (proxy_url or parsed_url.scheme != "https" or not parsed_url.hostname) and orig_cb is not None:
        return orig_cb(
            url=url,
            headers=headers,
            body=body,
            timeout=timeout,
            on_frame=on_frame,
            cancel_event=cancel_event,
            stall_timeout=stall_timeout,
        )

    host = str(parsed_url.hostname or "")
    port = int(parsed_url.port or 443)
    target = (parsed_url.path or "/") + (f"?{parsed_url.query}" if parsed_url.query else "")
    body_bytes = body.encode("utf-8")
    req_headers = _parse_header_list(headers, len(body_bytes))

    idle_timeout = max(1, int(timeout or ga._get_effective_stream_timeout()))
    eff_idle = min(float(idle_timeout), max(0.2, float(stall_timeout))) if stall_timeout is not None else float(idle_timeout)
    conn_to = float(min(ga._get_effective_connect_timeout(), idle_timeout))
    retryable_exc = (
        http.client.RemoteDisconnected,
        http.client.BadStatusLine,
        http.client.CannotSendRequest,
        ConnectionResetError,
        BrokenPipeError,
        ssl.SSLError,
        OSError,
    )

    conn: http.client.HTTPSConnection | None = None
    resp: http.client.HTTPResponse | None = None
    reused = False
    http_status = ""
    stderr_text = ""

    for attempt in range(2):
        if cancel_event is not None and cancel_event.is_set():
            return "", "", [], False, "", True
        conn, reused = _HTTP_POOL.acquire(host, port, conn_to)
        try:
            conn.request("POST", target, body=body_bytes, headers=req_headers)
            resp = conn.getresponse()
            http_status = str(resp.status)
            break
        except retryable_exc as exc:
            stderr_text = f"{type(exc).__name__}: {exc}"
            _HTTP_POOL.discard(conn, is_retry=(attempt == 0 and reused))
            conn = None
            resp = None
            if reused and attempt == 0:
                continue
            # If TLS/socket fails before any bytes were sent, fall back seamlessly to curl if available
            if orig_cb is not None and (cancel_event is None or not cancel_event.is_set()):
                return orig_cb(
                    url=url,
                    headers=headers,
                    body=body,
                    timeout=timeout,
                    on_frame=on_frame,
                    cancel_event=cancel_event,
                    stall_timeout=stall_timeout,
                )
            return "", "", [], False, stderr_text, False

    if conn is None or resp is None:
        return "", "", [], False, stderr_text or "HTTP connection failed", False

    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    parser = ga.GraphQLArrayStreamParser()
    raw_chunks: list[str] = []
    items: list[dict[str, Any]] = []
    timed_out = False
    cancelled = False
    read_failed = False
    reached_eof = False
    idle_deadline = time.monotonic() + eff_idle + (0.0 if stall_timeout is not None else 5.0)
    read_fn = getattr(resp, "read1", resp.read)

    try:
        while True:
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                break
            rem = idle_deadline - time.monotonic()
            if rem <= 0:
                timed_out = True
                break
            if conn.sock is not None:
                try:
                    conn.sock.settimeout(max(0.05, min(0.5, rem)))
                except OSError:
                    pass
            try:
                chunk = read_fn(65536)
            except (socket.timeout, TimeoutError):
                continue
            except (http.client.IncompleteRead, OSError, ssl.SSLError) as exc:
                if isinstance(exc, http.client.IncompleteRead) and exc.partial:
                    text = decoder.decode(exc.partial, final=False)
                    raw_chunks.append(text)
                    for it in parser.push(text):
                        items.append(it)
                        if on_frame is not None and not ga._is_xsrf_400_frame(it):
                            on_frame(ga.extract_frame_snapshot(it), it)
                stderr_text = f"{type(exc).__name__}: {exc}"
                read_failed = True
                break
            if not chunk:
                reached_eof = True
                break
            idle_deadline = time.monotonic() + eff_idle
            text = decoder.decode(chunk, final=False)
            raw_chunks.append(text)
            for it in parser.push(text):
                items.append(it)
                snap = ga.extract_frame_snapshot(it)
                if on_frame is not None and not ga._is_xsrf_400_frame(it):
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
                    if on_frame is not None and not ga._is_xsrf_400_frame(it):
                        on_frame(ga.extract_frame_snapshot(it), it)
    finally:
        will_close = bool(getattr(resp, "will_close", True))
        try:
            resp.close()
        except Exception:  # noqa: BLE001
            pass
        if reached_eof and not cancelled and not timed_out and not read_failed and not will_close and resp.isclosed():
            _HTTP_POOL.release(host, port, conn)
        else:
            _HTTP_POOL.discard(conn)

    body_text = "".join(raw_chunks)
    if not items and body_text and not cancelled:
        items = ga.decode_json_stream_items(body_text)
        if on_frame is not None:
            for it in items:
                if not ga._is_xsrf_400_frame(it):
                    on_frame(ga.extract_frame_snapshot(it), it)

    # Seamless fallback to curl if Google rejects Python TLS/headers with 403/empty before returning any items
    if (
        orig_cb is not None
        and not cancelled
        and not timed_out
        and not items
        and http_status in ("403", "")
    ):
        return orig_cb(
            url=url,
            headers=headers,
            body=body,
            timeout=timeout,
            on_frame=on_frame,
            cancel_event=cancel_event,
            stall_timeout=stall_timeout,
        )
    return http_status, body_text, items, timed_out, stderr_text, cancelled


def _get_worker_executor() -> concurrent.futures.ThreadPoolExecutor:
    global _WORKER_EXECUTOR
    with _WORKER_POOL_LOCK:
        if _WORKER_EXECUTOR is None:
            _WORKER_EXECUTOR = concurrent.futures.ThreadPoolExecutor(
                max_workers=4,
                thread_name_prefix="agx-mcp-worker",
            )
        return _WORKER_EXECUTOR


def _has_active_inproc_tasks() -> bool:
    with _INPROC_TASKS_LOCK:
        return any(not entry["done"].is_set() for entry in _INPROC_TASKS.values())


def _is_inproc_worker_alive(task_id: str, worker_token: str = "") -> bool:
    with _INPROC_TASKS_LOCK:
        entry = _INPROC_TASKS.get(task_id)
        if entry is None:
            return False
        if worker_token and entry.get("token") != worker_token:
            return False
        return not entry["done"].is_set()


def _get_inproc_done_event(task_id: str, worker_token: str = "") -> threading.Event | None:
    with _INPROC_TASKS_LOCK:
        entry = _INPROC_TASKS.get(task_id)
        if entry is None:
            return None
        if worker_token and entry.get("token") != worker_token:
            return None
        return entry["done"]


def _activate_mcp_runtime() -> None:
    global _RUNTIME_ACTIVE, _ORIG_STREAM_HTTP_RAW_CALLBACK
    with _RUNTIME_LOCK:
        _SHUTDOWN_EVENT.clear()
        if not _RUNTIME_ACTIVE:
            _ORIG_STREAM_HTTP_RAW_CALLBACK = ga._stream_http_raw_callback
            ga._stream_http_raw_callback = _pooled_stream_http_raw_callback
            _RUNTIME_ACTIVE = True


def _parse_synced_at_epoch(raw: Any) -> float | None:
    s = str(raw or "").strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            dt = datetime.datetime.strptime(s, fmt)
            if fmt.endswith("Z"):
                dt = dt.replace(tzinfo=datetime.timezone.utc)
            return dt.timestamp()
        except ValueError:
            continue
    return None


def _proactive_cdp_refresh_once() -> bool:
    """Refresh CDP session cookies proactively while mcp-serve is idle (never races live turns)."""
    if _SHUTDOWN_EVENT.is_set() or _has_active_inproc_tasks():
        return False
    interval = _get_cdp_refresh_interval_seconds()
    if interval <= 0:
        return False
    try:
        state = ga.load_state()
    except Exception:  # noqa: BLE001
        return False
    src = state.get("cookie_source") if isinstance(state.get("cookie_source"), dict) else {}
    if str(src.get("mode") or "").strip().lower() != "cdp":
        return False
    synced_ts = _parse_synced_at_epoch(state.get("synced_at"))
    if synced_ts is not None and (time.time() - synced_ts) < (interval * 0.75):
        return False
    if not _AUTH_REFRESH_LOCK.acquire(blocking=False):
        return False
    try:
        if _SHUTDOWN_EVENT.is_set() or _has_active_inproc_tasks():
            return False
        import cdp_cookie as _cdp

        ok_ref, _new_ck, _new_st = _cdp.try_auto_refresh_from_cdp(state)
        return bool(ok_ref)
    except Exception:  # noqa: BLE001
        return False
    finally:
        _AUTH_REFRESH_LOCK.release()


def _cdp_refresh_loop() -> None:
    interval = _get_cdp_refresh_interval_seconds()
    if interval <= 0:
        return
    # Initial check shortly after startup only if cached session is already stale;
    # otherwise wake up every `interval` (or retry after 30s when busy).
    next_wait = min(30.0, interval)
    while not _SHUTDOWN_EVENT.wait(timeout=next_wait):
        if _has_active_inproc_tasks():
            next_wait = 30.0
            continue
        _proactive_cdp_refresh_once()
        next_wait = max(30.0, _get_cdp_refresh_interval_seconds())


def _start_proactive_cdp_refresh_thread() -> None:
    global _CDP_REFRESH_THREAD
    interval = _get_cdp_refresh_interval_seconds()
    if interval <= 0:
        return
    with _CDP_REFRESH_LOCK:
        if _CDP_REFRESH_THREAD is not None and _CDP_REFRESH_THREAD.is_alive():
            return
        t = threading.Thread(
            target=_cdp_refresh_loop,
            name="agx-cdp-refresh",
            daemon=True,
        )
        _CDP_REFRESH_THREAD = t
        t.start()


def shutdown_mcp_runtime(*, join_timeout: float = 2.0) -> None:
    """Cleanly stop in-process workers, CDP refresh daemon, and pooled HTTPS sockets."""
    global _WORKER_EXECUTOR, _CDP_REFRESH_THREAD, _RUNTIME_ACTIVE, _ORIG_STREAM_HTTP_RAW_CALLBACK
    _SHUTDOWN_EVENT.set()
    with _INPROC_TASKS_LOCK:
        for entry in _INPROC_TASKS.values():
            if not entry["done"].is_set():
                entry["cancel"].set()
    with _CDP_REFRESH_LOCK:
        refresh_t = _CDP_REFRESH_THREAD
        _CDP_REFRESH_THREAD = None
    if refresh_t is not None and refresh_t.is_alive() and refresh_t is not threading.current_thread():
        refresh_t.join(timeout=max(0.1, float(join_timeout)))
    with _WORKER_POOL_LOCK:
        executor = _WORKER_EXECUTOR
        _WORKER_EXECUTOR = None
    if executor is not None:
        try:
            executor.shutdown(wait=True, cancel_futures=True)
        except TypeError:
            executor.shutdown(wait=True)
    with _INPROC_TASKS_LOCK:
        _INPROC_TASKS.clear()
    _HTTP_POOL.close_all()
    with _RUNTIME_LOCK:
        if _RUNTIME_ACTIVE and _ORIG_STREAM_HTTP_RAW_CALLBACK is not None:
            ga._stream_http_raw_callback = _ORIG_STREAM_HTTP_RAW_CALLBACK
            _ORIG_STREAM_HTTP_RAW_CALLBACK = None
        _RUNTIME_ACTIVE = False


atexit.register(shutdown_mcp_runtime)

_REDACT_KEYS = tuple(ga.GOOGLE_SESSION_COOKIE_KEYS) + ("X-Framework-XSRF-Token", "SNlM0e")
_SENSITIVE_TEXT_RE = re.compile(
    r"(?:" + "|".join(re.escape(k) for k in _REDACT_KEYS) + r")\s*[:=]\s*[^\s;\"',}]+",
    re.I,
)


def _utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _redact_diagnostic(text: str) -> str:
    if not text:
        return ""
    return _SENSITIVE_TEXT_RE.sub("[REDACTED_CREDENTIAL]", text)


def _tasks_dir() -> Path:
    d = ga.BASE_DIR / "mcp_tasks"
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d


_SAFE_SESSION_KEY_RE = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")


def _relays_dir() -> Path:
    d = ga.BASE_DIR / "mcp_relays"
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d


def normalize_relay_session_key(raw_key: str) -> str:
    cleaned = str(raw_key or "").strip()
    if not cleaned:
        return "default"
    if _SAFE_SESSION_KEY_RE.fullmatch(cleaned):
        return cleaned.lower()
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:32]
    return f"s_{digest}"


def _relay_json_path(session_key: str) -> Path:
    sk = normalize_relay_session_key(session_key)
    return _relays_dir() / f"{sk}.json"


def _relay_lock_path(session_key: str) -> Path:
    sk = normalize_relay_session_key(session_key)
    return _relays_dir() / f"{sk}.lock"


@contextmanager
def _relay_flock(session_key: str) -> Iterator[str]:
    sk = normalize_relay_session_key(session_key)
    lp = _relay_lock_path(sk)
    fd = os.open(str(lp), os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.chmod(lp, 0o600)
    except OSError:
        pass
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield sk
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def _read_relay_unlocked(session_key: str) -> dict[str, Any]:
    sk = normalize_relay_session_key(session_key)
    p = _relay_json_path(sk)
    if p.is_file():
        try:
            loaded = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                loaded.setdefault("session_key", sk)
                return loaded
        except Exception:  # noqa: BLE001
            pass
    return {
        "session_key": sk,
        "relay_enabled": False,
        "model": "",
        "effort": "",
        "feature_mode": "",
        "transport": "",
        "conversation_id": "",
        "parent_request_id": "",
        "parent_response_id": "",
        "last_task_id": "",
        "subagent_id": "",
        "turn_count": 0,
        "updated_at": "",
    }


def _write_relay_unlocked(session_key: str, data: dict[str, Any]) -> None:
    sk = normalize_relay_session_key(session_key)
    p = _relay_json_path(sk)
    data["session_key"] = sk
    data["updated_at"] = _utc_now_iso()
    tmp = p.with_name(f".{p.name}.tmp.{os.getpid()}.{uuid.uuid4().hex[:6]}")
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.write(fd, payload.encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)


def _apply_task_to_relay_unlocked(rel: dict[str, Any], task: dict[str, Any]) -> bool:
    """将已完成或挂起任务的远端会话坐标幂等合并进已持锁的转发账本。"""
    r_gen = str(task.get("relay_generation") or "").strip()
    if r_gen and rel.get("context_generation") and rel.get("context_generation") != r_gen:
        return False
    tid = str(task.get("task_id") or "")
    t_status = str(task.get("status") or "")
    rounds_len = len(task.get("rounds") or [])
    marker = f"{tid}:{rounds_len}:{t_status}" if tid else ""
    changed = False
    if task.get("conversation_id") and rel.get("conversation_id") != str(task["conversation_id"]):
        rel["conversation_id"] = str(task["conversation_id"])
        changed = True
    if task.get("parent_request_id") and rel.get("parent_request_id") != str(task["parent_request_id"]):
        rel["parent_request_id"] = str(task["parent_request_id"])
        changed = True
    if task.get("parent_response_id") and rel.get("parent_response_id") != str(task["parent_response_id"]):
        rel["parent_response_id"] = str(task["parent_response_id"])
        changed = True
    if task.get("model_actual") and rel.get("last_model_actual") != str(task["model_actual"]):
        rel["last_model_actual"] = str(task["model_actual"])
        changed = True
    if task.get("account_name") and rel.get("account_name") != str(task["account_name"]):
        rel["account_name"] = str(task["account_name"])
        changed = True
    if marker and rel.get("last_synced_marker") != marker and t_status in ("completed", "needs_input", "needs_approval"):
        rel["turn_count"] = int(rel.get("turn_count") or 0) + 1
        rel["last_synced_marker"] = marker
        changed = True
    return changed


def _sync_relay_from_completed_task(task: dict[str, Any]) -> None:
    """后台 Worker 或同步等待收敛后，幂等地将最新远端会话坐标写回宿主转发会话账本。"""
    r_key = str(task.get("relay_session_key") or "").strip()
    if not r_key:
        return
    with _relay_flock(r_key) as sk:
        rel = _read_relay_unlocked(sk)
        if _apply_task_to_relay_unlocked(rel, task):
            _write_relay_unlocked(sk, rel)


def _validate_task_id(task_id: str) -> str:
    tid = str(task_id or "").strip()
    if not TASK_ID_RE.fullmatch(tid):
        raise ValueError(i18n.tr("无效的 task_id（仅允许 8-64 位小写字母、数字、下划线或连字符）。"))
    return tid


def _task_json_path(task_id: str) -> Path:
    tid = _validate_task_id(task_id)
    return _tasks_dir() / f"{tid}.json"


def _task_lock_path(task_id: str) -> Path:
    tid = _validate_task_id(task_id)
    return _tasks_dir() / f"{tid}.lock"


def _task_log_path(task_id: str) -> Path:
    tid = _validate_task_id(task_id)
    return _tasks_dir() / f"{tid}.worker.log"


@contextmanager
def _task_flock(task_id: str) -> Iterator[None]:
    lp = _task_lock_path(task_id)
    fd = os.open(str(lp), os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.chmod(lp, 0o600)
    except OSError:
        pass
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def _read_task_unlocked(task_id: str) -> dict[str, Any] | None:
    p = _task_json_path(task_id)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001
        return None


def _write_task_unlocked(task_id: str, data: dict[str, Any]) -> None:
    p = _task_json_path(task_id)
    tmp = p.with_name(f".{p.name}.tmp.{os.getpid()}.{uuid.uuid4().hex[:6]}")
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.write(fd, payload.encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)


def _get_win32_process_create_time(pid: int) -> int:
    """读取 Windows 进程 64 位创建时间（FILETIME 100ns 整数）；非 Windows 或无权限/不存在返回 0。"""
    if sys.platform != "win32" or not isinstance(pid, int) or pid <= 1:
        return 0
    try:
        import ctypes
        from ctypes import wintypes

        class _FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        kernel32 = ctypes.windll.kernel32
        open_proc = kernel32.OpenProcess
        open_proc.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        open_proc.restype = wintypes.HANDLE
        get_times = kernel32.GetProcessTimes
        get_times.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(_FILETIME),
            ctypes.POINTER(_FILETIME),
            ctypes.POINTER(_FILETIME),
            ctypes.POINTER(_FILETIME),
        ]
        get_times.restype = wintypes.BOOL
        close_h = kernel32.CloseHandle
        close_h.argtypes = [wintypes.HANDLE]
        close_h.restype = wintypes.BOOL

        handle = open_proc(0x1000, False, int(pid))
        if not handle:
            return 0
        try:
            ft_create = _FILETIME()
            ft_exit = _FILETIME()
            ft_kernel = _FILETIME()
            ft_user = _FILETIME()
            if not get_times(
                handle,
                ctypes.byref(ft_create),
                ctypes.byref(ft_exit),
                ctypes.byref(ft_kernel),
                ctypes.byref(ft_user),
            ):
                return 0
            return (int(ft_create.dwHighDateTime) << 32) | int(ft_create.dwLowDateTime)
        finally:
            close_h(handle)
    except Exception:  # noqa: BLE001
        return 0


def _is_expected_worker_alive(pid: int, task_id: str, expected_create_time: int = 0) -> bool:
    """校验 PID 存活且对应当前 task_id 的 _mcp-worker（防止 OS PID 复用误判/误杀）。"""
    if not isinstance(pid, int) or pid <= 1:
        return False
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.windll.kernel32
            open_proc = kernel32.OpenProcess
            open_proc.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            open_proc.restype = wintypes.HANDLE
            get_exit = kernel32.GetExitCodeProcess
            get_exit.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
            get_exit.restype = wintypes.BOOL
            close_h = kernel32.CloseHandle
            close_h.argtypes = [wintypes.HANDLE]
            close_h.restype = wintypes.BOOL

            handle = open_proc(0x1000, False, int(pid))
            if not handle:
                return False
            try:
                exit_code = wintypes.DWORD(0)
                if not get_exit(handle, ctypes.byref(exit_code)) or int(exit_code.value) != 259:
                    return False
            finally:
                close_h(handle)
            if expected_create_time <= 0:
                return False
            actual_ct = _get_win32_process_create_time(pid)
            return actual_ct > 0 and actual_ct == int(expected_create_time)
        except Exception:  # noqa: BLE001
            return False
    alive, cmd = ga.inspect_posix_pid(pid)
    if not alive or not cmd:
        return False
    return ("_mcp-worker" in cmd) and (task_id in cmd)


def _reconcile_task_unlocked(task_id: str, task: dict[str, Any]) -> dict[str, Any]:
    """检测僵死或已异常退出的 Worker，将悬挂 running 状态收敛为 failed。"""
    if task.get("status") != "running":
        return task
    pid = int(task.get("worker_pid") or 0)
    w_ct = int(task.get("worker_create_time") or 0)
    started_ts = float(task.get("round_started_ts") or 0.0)
    if _is_inproc_worker_alive(task_id, str(task.get("worker_token") or "")):
        return task
    # 给刚拉起的子进程短暂宽限期（2 秒），避免 spawn 瞬间误判
    if pid > 1 and pid != os.getpid() and _is_expected_worker_alive(pid, task_id, w_ct):
        return task
    if started_ts > 0 and (time.time() - started_ts) < 2.0:
        return task
    tail = ""
    log_p = _task_log_path(task_id)
    if log_p.is_file():
        try:
            tail = _redact_diagnostic(log_p.read_text(encoding="utf-8", errors="replace")[-500:].strip())
        except OSError:
            pass
    task["status"] = "failed"
    task["worker_pid"] = 0
    task["worker_create_time"] = 0
    task["updated_at"] = _utc_now_iso()
    err_msg = i18n.tr("后台 Worker 进程已非正常退出。") + (i18n.tr(f" 诊断日志: {tail}") if tail else "")
    errs = list(task.get("errors") or [])
    if err_msg not in errs:
        errs.append(err_msg)
    task["errors"] = errs
    _write_task_unlocked(task_id, task)
    return task


def _cleanup_expired_relays() -> None:
    """清理超过 30 天未活跃的转发会话账本及配对锁文件。"""
    now = time.time()
    try:
        rd = _relays_dir()
    except OSError:
        return
    for p in rd.glob("*.json"):
        try:
            if (now - p.stat().st_mtime) < RELAY_TTL_SECONDS:
                continue
            sk = p.stem
            if not _SAFE_SESSION_KEY_RE.fullmatch(sk):
                continue
            with _relay_flock(sk):
                if p.exists() and (now - p.stat().st_mtime) >= RELAY_TTL_SECONDS:
                    p.unlink(missing_ok=True)
                    _relay_lock_path(sk).unlink(missing_ok=True)
        except OSError:
            continue


def _cleanup_expired_tasks() -> None:
    """清理超过 7 天的已结束历史任务账本与超过 30 天的过期转发会话账本。"""
    _cleanup_expired_relays()
    now = time.time()
    try:
        d = _tasks_dir()
    except OSError:
        return
    for p in d.glob("*.json"):
        try:
            st = p.stat()
            if (now - st.st_mtime) < TASK_TTL_SECONDS:
                continue
            tid = p.stem
            if not TASK_ID_RE.fullmatch(tid):
                continue
            with _task_flock(tid):
                data = _read_task_unlocked(tid)
                if data and data.get("status") == "running":
                    if _is_expected_worker_alive(
                        int(data.get("worker_pid") or 0),
                        tid,
                        int(data.get("worker_create_time") or 0),
                    ):
                        continue
                for target in (_task_json_path(tid), _task_log_path(tid), _task_lock_path(tid)):
                    try:
                        target.unlink(missing_ok=True)
                    except OSError:
                        pass
        except OSError:
            continue


def _spawn_detached_subprocess(task_id: str, worker_token: str) -> int:
    """脱离当前进程组启动独立后台 Worker，不受父 stdio 进程组退出影响。"""
    script_path = ga.get_self_entrypoint_path()
    log_p = _task_log_path(task_id)
    log_fd = os.open(str(log_p), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.chmod(log_p, 0o600)
    except OSError:
        pass
    env = dict(os.environ)
    env["AGX_HOME"] = str(ga.BASE_DIR)
    if sys.platform == "win32":
        with os.fdopen(log_fd, "wb") as log_fh:
            proc = subprocess.Popen(
                [sys.executable, str(script_path), "_mcp-worker", task_id, worker_token],
                stdin=subprocess.DEVNULL,
                stdout=log_fh,
                stderr=log_fh,
                creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                close_fds=True,
                env=env,
            )
            return int(proc.pid)
    try:
        proc = subprocess.Popen(
            [sys.executable, str(script_path), "_mcp-worker", task_id, worker_token],
            stdin=subprocess.DEVNULL,
            stdout=log_fd,
            stderr=log_fd,
            start_new_session=True,
            close_fds=True,
            env=env,
        )
        return int(proc.pid)
    finally:
        os.close(log_fd)


def _run_inproc_worker(
    task_id: str,
    worker_token: str,
    done_ev: threading.Event,
    cancel_ev: threading.Event,
) -> int:
    try:
        return _execute_task_round(task_id, worker_token, cancel_event=cancel_ev)
    finally:
        done_ev.set()


def _spawn_detached_worker(task_id: str, worker_token: str) -> int:
    """默认提交至进程内持久线程池（零子进程冷启动 + Event 即时唤醒）；设 AGX_MCP_DETACHED_WORKER=1 可切回独立子进程模式。"""
    if os.environ.get("AGX_MCP_DETACHED_WORKER", "").strip().lower() in ("1", "true", "yes"):
        return _spawn_detached_subprocess(task_id, worker_token)
    _activate_mcp_runtime()
    done_ev = threading.Event()
    cancel_ev = threading.Event()
    entry: dict[str, Any] = {
        "token": worker_token,
        "done": done_ev,
        "cancel": cancel_ev,
        "future": None,
    }
    with _INPROC_TASKS_LOCK:
        # Prune already-finished entries to keep map bounded
        stale_ids = [k for k, v in _INPROC_TASKS.items() if v["done"].is_set() and k != task_id]
        for k in stale_ids[:-64]:
            _INPROC_TASKS.pop(k, None)
        _INPROC_TASKS[task_id] = entry
    fut = _get_worker_executor().submit(_run_inproc_worker, task_id, worker_token, done_ev, cancel_ev)
    entry["future"] = fut
    return os.getpid()


def _derive_terminal_status(ok: bool, prompts: list[dict[str, Any]], cancelled: bool) -> str:
    if cancelled:
        return "cancelled"
    if not ok:
        return "failed"
    if any(p.get("kind") == "action_card" for p in prompts):
        return "needs_approval"
    if any(p.get("kind") == "questionnaire" for p in prompts):
        return "needs_input"
    return "completed"


def run_detached_worker(task_id: str, worker_token: str) -> int:
    """独立后台 Worker 入口（由 `agx _mcp-worker <task_id> <token>` 调用）。"""
    return _execute_task_round(task_id, worker_token, cancel_event=_make_sigterm_cancel_event())


def _execute_task_round(
    task_id: str,
    worker_token: str,
    *,
    cancel_event: threading.Event | None = None,
) -> int:
    """执行单轮后台 MCP 任务（供进程内线程池与独立子进程 Worker 共用）。"""
    tid = _validate_task_id(task_id)
    if cancel_event is None:
        cancel_event = threading.Event()

    with _task_flock(tid):
        task = _read_task_unlocked(tid)
        if not task or task.get("worker_token") != worker_token:
            return 0
        req_cfg = dict(task.get("pending_request") or {})
        conv_id = str(task.get("conversation_id") or "")
        parent_req_id = str(task.get("parent_request_id") or "")
        parent_resp_id = str(task.get("parent_response_id") or "")
        bound_acct = str(req_cfg.get("account") or task.get("account_name") or "").strip()
        cur_pid = os.getpid()
        task["worker_pid"] = cur_pid
        task["worker_create_time"] = int(task.get("worker_create_time") or _get_win32_process_create_time(cur_pid))
        task["updated_at"] = _utc_now_iso()
        _write_task_unlocked(tid, task)

    prompt_text = str(req_cfg.get("prompt") or "")
    if not prompt_text:
        with _task_flock(tid):
            t = _read_task_unlocked(tid)
            if t and t.get("worker_token") == worker_token:
                t["status"] = "failed"
                t["errors"] = [i18n.tr("任务提示词为空。")]
                t["worker_pid"] = 0
                t["worker_create_time"] = 0
                t["updated_at"] = _utc_now_iso()
                _write_task_unlocked(tid, t)
        return 1

    last_flush_ts = 0.0
    live_thoughts: list[str] = []
    live_statuses: list[str] = []
    live_text = ""

    def _on_frame(snap: dict[str, Any], _raw: dict[str, Any]) -> None:
        nonlocal last_flush_ts, live_text
        changed = False
        for th in snap.get("thoughts") or []:
            s = str(th).strip()
            if s and s not in live_thoughts:
                live_thoughts.append(s)
                changed = True
        for st in snap.get("status_updates") or []:
            s = str(st).strip()
            if s and s not in live_statuses:
                live_statuses.append(s)
                changed = True
        if snap.get("text"):
            nt = str(snap["text"])
            if len(nt) >= len(live_text):
                live_text = nt
                changed = True
        now = time.monotonic()
        if changed and (now - last_flush_ts >= 1.0):
            last_flush_ts = now
            with _task_flock(tid):
                cur = _read_task_unlocked(tid)
                if cur and cur.get("worker_token") == worker_token and cur.get("status") == "running":
                    cur["live_thoughts"] = live_thoughts[-12:]
                    cur["live_statuses"] = live_statuses[-12:]
                    cur["live_text_preview"] = live_text[-1200:]
                    if snap.get("conversationId"):
                        cur["conversation_id"] = str(snap["conversationId"])
                    cur["updated_at"] = _utc_now_iso()
                    _write_task_unlocked(tid, cur)

    try:
        state, cookie_str = _load_auth_or_auto_refresh(sync_if_missing=True)
        if not state.get("logged_in"):
            raise RuntimeError(i18n.tr("当前未登录 Gemini Agent，请先在终端运行 `agx login` 连接本机 Chrome 或导入 Cookie。"))

        eff_pref_acct = bound_acct
        if eff_pref_acct and ap.has_pool_accounts():
            cands_check = ap.select_candidate_slots(
                requested_model=str(req_cfg.get("model") or ""),
                preferred_account=eff_pref_acct,
                include_cooling_fallback=False,
            )
            if not cands_check:
                eff_pref_acct = ""
                if conv_id:
                    conv_id = ""
                    parent_req_id = ""
                    parent_resp_id = ""

        # 若指定了目标会话/URL/分享链接且尚无父坐标，先在目标槽位上解析一次
        raw_conv_target = str(req_cfg.get("conversation_target") or "").strip()
        if raw_conv_target and not conv_id:
            res_state, res_cookie = state, cookie_str
            if ap.has_pool_accounts():
                cands_for_conv = ap.select_candidate_slots(
                    requested_model=str(req_cfg.get("model") or ""),
                    preferred_account=eff_pref_acct,
                )
                if cands_for_conv:
                    eff_pref_acct = cands_for_conv[0].name
                    res_state = ga._decorate_slot_state(cands_for_conv[0])
                    res_cookie = cands_for_conv[0].cookie_str
            resolved = isup.resolve_conversation_target(raw_conv_target, res_state, res_cookie, load_turns=True, history_limit=4)
            conv_id = str(resolved["conversation_id"])
            parent_req_id = str(resolved.get("parent_request_id") or "")
            parent_resp_id = str(resolved.get("parent_response_id") or "")
            with _task_flock(tid):
                cur = _read_task_unlocked(tid)
                if cur and cur.get("worker_token") == worker_token:
                    cur["conversation_id"] = conv_id
                    cur["parent_request_id"] = parent_req_id
                    cur["parent_response_id"] = parent_resp_id
                    if eff_pref_acct:
                        cur["account_name"] = eff_pref_acct
                    cur["updated_at"] = _utc_now_iso()
                    _write_task_unlocked(tid, cur)

        result = ga.stream_gemini_turn_pooled(
            prompt_text,
            state,
            cookie_str,
            preferred_account=eff_pref_acct,
            model=req_cfg.get("model") or None,
            effort=req_cfg.get("effort") or None,
            transport=req_cfg.get("transport") or None,
            feature_mode=req_cfg.get("feature_mode") or None,
            conversation_id=conv_id,
            parent_request_id=parent_req_id,
            parent_response_id=parent_resp_id,
            timeout=int(req_cfg.get("timeout") or ga._get_effective_stream_timeout()),
            allow_unauth=False,
            persist_conversation=False,
            on_frame=_on_frame,
            cancel_event=cancel_event,
        )
        summary = result.get("summary") or {}
        prompts = list(summary.get("interactive_prompts") or [])
        cancelled = bool(result.get("cancelled") or cancel_event.is_set())
        ok = bool(result.get("ok")) and not cancelled
        final_status = _derive_terminal_status(ok, prompts, cancelled)

        err_list: list[str] = []
        for e in summary.get("errors") or []:
            if isinstance(e, dict):
                cs = ga.format_error_code(e)
                msg = _redact_diagnostic(str(e.get("message") or e))
                hint = ga.error_hint_for_code(cs)
                err_list.append(f"code={cs} {msg}{hint}")
            else:
                err_list.append(_redact_diagnostic(str(e)))
        if result.get("timed_out"):
            err_list.append(i18n.tr(f"流式请求达到 {int(req_cfg.get('timeout') or ga._get_effective_stream_timeout())}s 超时限制。"))
        if not ok and not cancelled and not err_list:
            err_list.append(_redact_diagnostic(str(result.get("stderr_text") or result.get("raw_preview") or i18n.tr("未知错误"))[:300]))

        raw_ans = str(summary.get("text") or "")
        disp_ans = str(summary.get("display_text") if summary.get("display_text") is not None else raw_ans)
        code_blocks = ga.extract_code_blocks(raw_ans)
        rendered_svgs_meta: list[dict[str, Any]] = []
        if "<svg" in raw_ans.lower() or "image/svg+xml" in raw_ans.lower():
            try:
                import svg_render as _sr

                rendered_svgs_meta = [
                    {k: v for k, v in it.items() if k != "png_base64"}
                    for it in _sr.render_svgs_for_return(raw_ans)
                ]
            except Exception:  # noqa: BLE001
                rendered_svgs_meta = []

        with _task_flock(tid):
            cur = _read_task_unlocked(tid)
            if not cur or cur.get("worker_token") != worker_token:
                return 0
            if summary.get("conversationId"):
                cur["conversation_id"] = str(summary["conversationId"])
            if summary.get("requestId"):
                cur["parent_request_id"] = str(summary["requestId"])
            if summary.get("responseId"):
                cur["parent_response_id"] = str(summary["responseId"])
            if result.get("account_name"):
                cur["account_name"] = str(result["account_name"])
            cur["status"] = final_status
            cur["worker_pid"] = 0
            cur["worker_create_time"] = 0
            cur["model_actual"] = str(summary.get("modelAttributionName") or (result.get("meta") or {}).get("model_display") or "")
            cur["thinking_level_actual"] = str(summary.get("thinkingLevel") or (result.get("meta") or {}).get("thinking_enum") or "")
            cur["feature_mode_actual"] = str((result.get("meta") or {}).get("feature_key") or "")
            cur["elapsed"] = round(float(result.get("elapsed") or 0.0), 2)
            cur["telemetry"] = result.get("telemetry") or summary.get("telemetry") or {}
            cur["text"] = raw_ans
            cur["display_text"] = disp_ans
            cur["thoughts"] = list(summary.get("thoughts") or live_thoughts)
            cur["status_updates"] = list(summary.get("status_updates") or live_statuses)
            cur["code_blocks"] = code_blocks
            if rendered_svgs_meta:
                cur["rendered_svgs"] = rendered_svgs_meta
            cur["interactive_prompts"] = prompts
            cur["errors"] = err_list
            cur["updated_at"] = _utc_now_iso()
            rounds = list(cur.get("rounds") or [])
            rounds.append({
                "round": len(rounds) + 1,
                "prompt_preview": prompt_text[:200],
                "status": final_status,
                "elapsed": cur["elapsed"],
                "request_id": cur.get("parent_request_id") or "",
                "response_id": cur.get("parent_response_id") or "",
                "completed_at": cur["updated_at"],
            })
            cur["rounds"] = rounds[-20:]
            _write_task_unlocked(tid, cur)
        _sync_relay_from_completed_task(cur)
        return 0 if ok else 1
    except Exception as exc:  # noqa: BLE001
        err_detail = _redact_diagnostic(f"{type(exc).__name__}: {exc}")
        with _task_flock(tid):
            cur = _read_task_unlocked(tid)
            if cur and cur.get("worker_token") == worker_token:
                cur["status"] = "cancelled" if cancel_event.is_set() else "failed"
                cur["worker_pid"] = 0
                cur["worker_create_time"] = 0
                cur["errors"] = [err_detail]
                cur["updated_at"] = _utc_now_iso()
                _write_task_unlocked(tid, cur)
        traceback.print_exc(file=sys.stderr)
        return 1


def _make_sigterm_cancel_event() -> Any:
    import threading

    ev = threading.Event()

    def _handle(_signum: int, _frame: Any) -> None:
        ev.set()

    signal.signal(signal.SIGTERM, _handle)
    signal.signal(signal.SIGINT, _handle)
    return ev


def _wait_task_briefly(task_id: str, wait_seconds: float) -> dict[str, Any]:
    """在安全上限内短暂等待任务收敛：进程内任务使用 threading.Event 即时唤醒，独立子进程模式回退文件轮询。"""
    cap = max(0.0, min(float(wait_seconds or 0.0), _get_max_wait_seconds()))
    deadline = time.monotonic() + cap
    with _task_flock(task_id):
        t = _read_task_unlocked(task_id)
        if t is None:
            raise ValueError(i18n.tr(f"未找到任务: {task_id}"))
        t = _reconcile_task_unlocked(task_id, t)
        tok = str(t.get("worker_token") or "")
    if t.get("status") != "running":
        _sync_relay_from_completed_task(t)
        return t

    done_ev = _get_inproc_done_event(task_id, tok)
    if done_ev is not None:
        rem = deadline - time.monotonic()
        if rem > 0:
            done_ev.wait(timeout=rem)
        with _task_flock(task_id):
            t = _read_task_unlocked(task_id)
            if t is None:
                raise ValueError(i18n.tr(f"未找到任务: {task_id}"))
            t = _reconcile_task_unlocked(task_id, t)
        if t.get("status") != "running":
            _sync_relay_from_completed_task(t)
        return t

    while True:
        if time.monotonic() >= deadline:
            return t
        time.sleep(min(0.4, max(0.05, deadline - time.monotonic())))
        with _task_flock(task_id):
            t = _read_task_unlocked(task_id)
            if t is None:
                raise ValueError(i18n.tr(f"未找到任务: {task_id}"))
            t = _reconcile_task_unlocked(task_id, t)
        if t.get("status") != "running":
            _sync_relay_from_completed_task(t)
            return t


def _public_task_view(task: dict[str, Any], *, max_text_chars: int = 16000) -> dict[str, Any]:
    """生成给 MCP 调用方的干净结构化任务视图（无内部令牌、限制超长正文防爆上下文）。"""
    status = str(task.get("status") or "unknown")
    disp = str(task.get("display_text") or task.get("text") or "")
    truncated = False
    if max_text_chars > 0 and len(disp) > max_text_chars:
        trunc_note = i18n.tr(f"... (共 {len(disp)} 字符，已截断；可用 agx_conversation_read 或调大 max_text_chars 查看)")
        disp = disp[:max_text_chars] + "\n" + trunc_note
        truncated = True
    view: dict[str, Any] = {
        "task_id": task.get("task_id"),
        "status": status,
        "conversation_id": task.get("conversation_id") or "",
        "parent_request_id": task.get("parent_request_id") or "",
        "parent_response_id": task.get("parent_response_id") or "",
        "model": task.get("model_actual") or (task.get("pending_request") or {}).get("model") or "",
        "thinking_level": task.get("thinking_level_actual") or "",
        "feature_mode": task.get("feature_mode_actual") or (task.get("pending_request") or {}).get("feature_mode") or "",
        "elapsed": task.get("elapsed", 0.0),
        "telemetry": task.get("telemetry") or {},
        "round_count": len(task.get("rounds") or []),
        "updated_at": task.get("updated_at") or "",
    }
    if status == "running":
        view["live_thoughts"] = list(task.get("live_thoughts") or [])[-6:]
        view["live_statuses"] = list(task.get("live_statuses") or [])[-6:]
        view["live_text_preview"] = str(task.get("live_text_preview") or "")[-600:]
        view["next_action"] = i18n.tr("任务仍在云端运行，请稍后再次调用 agx_task_status 轮询。")
    else:
        view["display_text"] = disp
        view["text_truncated"] = truncated
        view["thoughts"] = list(task.get("thoughts") or [])[-12:]
        view["status_updates"] = list(task.get("status_updates") or [])[-12:]
        view["code_blocks"] = list(task.get("code_blocks") or [])
        view["interactive_prompts"] = list(task.get("interactive_prompts") or [])
        view["errors"] = list(task.get("errors") or [])
        if status == "needs_approval":
            view["next_action"] = i18n.tr(
                "云端沙盒弹出了 154 操作确认卡片。请先向终端用户完整展示 interactive_prompts 中的警告与命令详情，"
                "获得用户明确指示后再调用 agx_task_reply(task_id=..., action_choice=..., user_confirmed=true)。"
            )
        elif status == "needs_input":
            view["next_action"] = i18n.tr(
                "服务端弹出了 151 选择题问卷。请调用 agx_task_reply(task_id=..., questionnaire_answers=[...]) 提交答案继续。"
            )
    return view


# ---------------------------------------------------------------------------
# MCP 工具实现
# ---------------------------------------------------------------------------

def _build_mcp_account_pool_summary() -> dict[str, Any]:
    if not ap.has_pool_accounts():
        return {
            "enabled": False,
            "active": "",
            "total": 0,
            "ready": 0,
            "cooling": 0,
            "accounts": [],
        }
    rows = ap.list_accounts()
    cfg = ap.load_pool_config()
    enabled_rows = [r for r in rows if r.get("enabled", True)]
    ready = sum(
        1
        for r in enabled_rows
        if bool(r.get("logged_in")) and float(r.get("cooldown_remaining_sec") or 0.0) <= 0.0
    )
    cooling = sum(1 for r in enabled_rows if float(r.get("cooldown_remaining_sec") or 0.0) > 0.0)
    return {
        "enabled": True,
        "active": str(cfg.get("active") or ""),
        "total": len(rows),
        "ready": ready,
        "cooling": cooling,
        "accounts": [
            {
                "name": r["name"],
                "active": bool(r["active"]),
                "enabled": bool(r["enabled"]),
                "logged_in": bool(r["logged_in"]),
                "email_masked": ga.mask_secret(str(r.get("email") or ""), False),
                "tier_badge": r.get("tier_badge") or "",
                "models_count": int(r.get("models_count") or 0),
                "cooldown_remaining_sec": float(r.get("cooldown_remaining_sec") or 0.0),
                "fail_count": int(r.get("fail_count") or 0),
                "cookie_source_mode": r.get("cookie_source_mode") or "",
            }
            for r in rows
        ],
    }


def _tool_auth_status(args: dict[str, Any]) -> dict[str, Any]:
    verify = bool(args.get("verify", False))
    state = ga.load_state()
    cookie_str = ga.load_cookie()
    sync_error = ""
    if cookie_str and (verify or not state.get("synced_at")):
        try:
            state = ga.perform_sync(allow_unauth=False, quiet=True)
        except Exception as exc:  # noqa: BLE001
            sync_error = _redact_diagnostic(str(exc))
    if not state.get("logged_in"):
        try:
            with _AUTH_REFRESH_LOCK:
                ok_ref, new_ck, new_st = ga._try_auto_refresh_session(state)
                if ok_ref and new_ck:
                    cookie_str, state = new_ck, new_st
                    sync_error = ""
        except Exception:  # noqa: BLE001
            pass
    pool_summary = _build_mcp_account_pool_summary()
    view_state = ap.build_merged_pool_state(state) if pool_summary["enabled"] else state
    cookies = ga.cookie_to_dict(cookie_str)
    health = ga.check_cookie_health(cookies)
    defaults = ga.get_effective_defaults(view_state)
    models = [
        {
            "display": ga.model_display_name_from_record(m),
            "aliases": ga.model_short_aliases(m),
            "mode_id": m.get("id", ""),
            "category": m.get("mode_category", ""),
        }
        for m in (view_state.get("available_models") or [])
        if isinstance(m, dict)
    ]
    is_logged_in = bool(state.get("logged_in") or pool_summary["ready"] > 0)
    return {
        "logged_in": is_logged_in,
        "synced_at": state.get("synced_at") or "",
        "account_masked": ga.mask_secret(str(state.get("email") or ""), False),
        "authuser": state.get("authuser", "0"),
        "cookie_keys": health.get("total_keys", 0),
        "cookie_core_ok": bool(health.get("core_ok")),
        "webchannel_signing_ok": bool(health.get("signing_ok")),
        "defaults": defaults,
        "available_models": models,
        "account_pool": pool_summary,
        "sync_error": sync_error,
        "remediation": "" if is_logged_in else i18n.tr("请在终端运行 `agx login` 导入并同步最新浏览器 Cookie。"),
    }


def _load_auth_or_auto_refresh(*, sync_if_missing: bool = False) -> tuple[dict[str, Any], str]:
    """加载会话态与 Cookie；若缓存已标记掉线但绑定了本机 Chrome / CDP，后台无感刷新一次；若启用了多账号池则叠加全池模型视图。"""
    state = ga.load_state()
    cookie_str = ga.load_cookie()
    if sync_if_missing and cookie_str and not state.get("synced_at"):
        state = ga.perform_sync(allow_unauth=False, quiet=True)
    if not state.get("logged_in"):
        try:
            with _AUTH_REFRESH_LOCK:
                ok_ref, new_ck, new_st = ga._try_auto_refresh_session(state)
                if ok_ref and new_ck:
                    state, cookie_str = new_st, new_ck
        except Exception:  # noqa: BLE001
            pass
    if ap.has_pool_accounts():
        cands = ap.select_candidate_slots()
        if cands:
            base = ga._decorate_slot_state(cands[0])
            cookie_str = cands[0].cookie_str or cookie_str
            state = ap.build_merged_pool_state(base)
            for tk in ("_account_name", "_account_dir", "_cookie_file", "_state_file"):
                if tk in base:
                    state[tk] = base[tk]
        else:
            state = ap.build_merged_pool_state(state)
    return state, cookie_str


def _tool_conversations_list(args: dict[str, Any]) -> dict[str, Any]:
    state, cookie_str = _load_auth_or_auto_refresh()
    if not state.get("logged_in"):
        raise RuntimeError(i18n.tr("当前未登录或 Cookie 已过期，请先在终端运行 `agx login` 连接本机 Chrome。"))
    limit = max(1, min(int(args.get("limit", 25) or 25), 50))
    include_all = bool(args.get("include_all", True))
    page_token = str(args.get("page_token") or "").strip() or None
    query = str(args.get("query") or "").strip().lower()

    res = isup.fetch_account_conversations(
        state,
        cookie_str,
        limit=limit,
        include_all=include_all,
        page_token=page_token,
    )
    if res.get("auth_expired") and not res.get("conversations"):
        raise RuntimeError(i18n.tr("当前登录 Cookie 已过期失效，请在宿主机终端运行一次 `agx login` 连接本机 Chrome。"))
    convs = list(res.get("conversations") or [])
    if query:
        convs = [c for c in convs if query in str(c.get("title") or "").lower() or query in str(c.get("id") or "").lower()]
    return {
        "http_status": res.get("http_status", ""),
        "count": len(convs),
        "conversations": convs,
        "next_page_token": res.get("next_page_token") or "",
        "refreshed_from_chrome": bool(res.get("refreshed_from_chrome")),
    }


def _tool_conversation_read(args: dict[str, Any]) -> dict[str, Any]:
    target = str(args.get("conversation") or "").strip()
    if not target:
        raise ValueError(i18n.tr("缺少必填参数 `conversation`（支持 c_xxx、网页 URL 或 share.gemini.google 分享短链）。"))
    state, cookie_str = _load_auth_or_auto_refresh()
    if not state.get("logged_in"):
        raise RuntimeError(i18n.tr("当前未登录或 Cookie 已过期，请先在终端运行 `agx login` 连接本机 Chrome。"))
    limit = max(1, min(int(args.get("limit", 8) or 8), 20))
    max_chars = max(200, min(int(args.get("max_chars_per_turn", 4000) or 4000), 30000))
    include_thoughts = bool(args.get("include_thoughts", False))

    resolved = isup.resolve_conversation_target(target, state, cookie_str, load_turns=True, history_limit=limit)
    out_turns: list[dict[str, Any]] = []
    for idx, t in enumerate(resolved.get("turns") or [], 1):
        u_txt = str(t.get("user_text") or "")
        a_txt = str(t.get("display_text") or "")
        item: dict[str, Any] = {
            "turn_index": idx,
            "request_id": t.get("requestId") or "",
            "response_id": t.get("responseId") or "",
            "user_text": u_txt[:max_chars],
            "assistant_text": a_txt[:max_chars],
            "assistant_truncated": len(a_txt) > max_chars,
            "code_blocks": ga.extract_code_blocks(str(t.get("assistant_text") or "")),
            "interactive_prompts": list(t.get("interactive_prompts") or []),
        }
        if include_thoughts:
            item["thoughts"] = list(t.get("thoughts") or [])
        out_turns.append(item)
    return {
        "conversation_id": resolved["conversation_id"],
        "title": resolved.get("title") or "",
        "source": resolved.get("source") or "",
        "parent_request_id": resolved.get("parent_request_id") or "",
        "parent_response_id": resolved.get("parent_response_id") or "",
        "turns_count": len(out_turns),
        "turns": out_turns,
    }


def _tool_task_start(args: dict[str, Any]) -> dict[str, Any]:
    _cleanup_expired_tasks()
    prompt = str(args.get("prompt") or "").strip()
    if not prompt:
        raise ValueError(i18n.tr("缺少必填参数 `prompt`。"))

    # 校验模型/effort/通道/子模式参数，早失败不建脏任务
    state, _ = _load_auth_or_auto_refresh()
    if not state.get("logged_in"):
        raise RuntimeError(i18n.tr("当前未登录或 Cookie 已过期，请先在终端运行 `agx login` 连接本机 Chrome。"))

    model_arg = str(args.get("model") or "").strip() or None
    effort_arg = str(args.get("effort") or "").strip() or None
    transport_arg = str(args.get("transport") or "").strip().lower() or None
    feature_arg = _validate_mcp_feature_arg(args.get("feature_mode"), state)
    if model_arg is not None:
        ga.resolve_model_spec(model_arg, "", state)
    if effort_arg is not None:
        ga.resolve_effort_spec(effort_arg)
    if transport_arg is not None and transport_arg not in ("http", "webchannel"):
        raise ValueError(i18n.tr("`transport` 仅支持 'http' 或 'webchannel'。"))

    def_to = ga._get_effective_stream_timeout()
    timeout_s = max(MIN_TIMEOUT_SECONDS, min(int(args.get("timeout", def_to) or def_to), MAX_TIMEOUT_SECONDS))
    wait_s = max(0.0, min(float(args.get("wait_seconds", 0.0) or 0.0), _get_max_wait_seconds()))
    conv_target = str(args.get("conversation") or "").strip()

    task_id = f"gt_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    worker_token = uuid.uuid4().hex
    now_iso = _utc_now_iso()

    task_doc: dict[str, Any] = {
        "task_id": task_id,
        "status": "running",
        "created_at": now_iso,
        "updated_at": now_iso,
        "round_started_ts": time.time(),
        "worker_pid": 0,
        "worker_create_time": 0,
        "worker_token": worker_token,
        "conversation_id": conv_target if isup.CONV_ID_RE.match(conv_target) else "",
        "parent_request_id": str(args.get("parent_request_id") or "").strip(),
        "parent_response_id": str(args.get("parent_response_id") or "").strip(),
        "pending_request": {
            "prompt": prompt,
            "conversation_target": conv_target,
            "model": model_arg,
            "effort": effort_arg,
            "transport": transport_arg,
            "feature_mode": feature_arg,
            "timeout": timeout_s,
        },
        "rounds": [],
        "live_thoughts": [],
        "live_statuses": [],
        "live_text_preview": "",
        "errors": [],
    }

    with _task_flock(task_id):
        _write_task_unlocked(task_id, task_doc)
        pid = _spawn_detached_worker(task_id, worker_token)
        task_doc["worker_pid"] = pid
        task_doc["worker_create_time"] = _get_win32_process_create_time(pid)
        _write_task_unlocked(task_id, task_doc)

    if wait_s > 0:
        task_doc = _wait_task_briefly(task_id, wait_s)
    return _public_task_view(task_doc)


def _tool_task_status(args: dict[str, Any]) -> dict[str, Any]:
    raw_tid = str(args.get("task_id") or "").strip()
    if not raw_tid:
        # 列出近期所有本地 MCP 任务摘要
        items: list[dict[str, Any]] = []
        for p in sorted(_tasks_dir().glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:20]:
            tid = p.stem
            if not TASK_ID_RE.fullmatch(tid):
                continue
            with _task_flock(tid):
                t = _read_task_unlocked(tid)
                if t is None:
                    continue
                t = _reconcile_task_unlocked(tid, t)
                items.append({
                    "task_id": tid,
                    "status": t.get("status"),
                    "conversation_id": t.get("conversation_id") or "",
                    "rounds": len(t.get("rounds") or []),
                    "updated_at": t.get("updated_at") or "",
                })
        return {"count": len(items), "tasks": items}

    tid = _validate_task_id(raw_tid)
    wait_s = max(0.0, min(float(args.get("wait_seconds", 0.0) or 0.0), _get_max_wait_seconds()))
    max_chars = max(500, min(int(args.get("max_text_chars", 16000) or 16000), 60000))
    task = _wait_task_briefly(tid, wait_s)
    return _public_task_view(task, max_text_chars=max_chars)


def _tool_task_reply(args: dict[str, Any]) -> dict[str, Any]:
    tid = _validate_task_id(str(args.get("task_id") or ""))
    wait_s = max(0.0, min(float(args.get("wait_seconds", 0.0) or 0.0), _get_max_wait_seconds()))

    with _task_flock(tid):
        task = _read_task_unlocked(tid)
        if task is None:
            raise ValueError(i18n.tr(f"未找到任务: {tid}"))
        task = _reconcile_task_unlocked(tid, task)
        cur_status = str(task.get("status") or "")
        if cur_status == "running":
            raise RuntimeError(i18n.tr(f"任务 {tid} 仍在运行中，请等待完成或先调用 agx_task_cancel。"))

        prompts = list(task.get("interactive_prompts") or [])
        reply_text = ""

        # 分支 1：154 操作确认卡片强制安全门禁
        if cur_status == "needs_approval":
            action_card = next((p for p in prompts if p.get("kind") == "action_card"), None)
            if not bool(args.get("user_confirmed", False)):
                raise PermissionError(
                    i18n.tr(
                        "安全门禁拦截：当前任务处于 `needs_approval`（154 操作确认卡片）。"
                        "必须先向终端用户展示风险提示与完整命令详情并取得明确确认，然后携带 `user_confirmed: true` 与 `action_choice` 提交。"
                    )
                )
            choice = str(args.get("action_choice") or args.get("prompt") or "").strip()
            if not choice:
                raise ValueError(i18n.tr("请提供 `action_choice`（例如卡片中的 '允许' 或 '不允许'）。"))
            if action_card:
                valid_vals = {
                    str(o.get("value") or "").strip()
                    for o in (action_card.get("options") or [])
                } | {
                    str(o.get("label") or "").strip()
                    for o in (action_card.get("options") or [])
                }
                if valid_vals and choice not in valid_vals:
                    raise ValueError(i18n.tr(f"`action_choice` 必须是卡片提供的按钮之一: {sorted(valid_vals)}"))
            reply_text = choice

        # 分支 2：151 多题选择问卷结构化作答
        elif args.get("questionnaire_answers") is not None:
            q_answers = args.get("questionnaire_answers")
            if not isinstance(q_answers, list) or not q_answers:
                raise ValueError(i18n.tr("`questionnaire_answers` 必须是非空字符串数组。"))
            q_card = next((p for p in prompts if p.get("kind") == "questionnaire"), None)
            if not q_card:
                raise ValueError(i18n.tr("当前任务末轮没有待回答的 151 选择题问卷。"))
            qs = q_card.get("questions") or []
            if len(q_answers) != len(qs):
                raise ValueError(i18n.tr(f"题目数量不匹配：需要 {len(qs)} 个答案，实际收到 {len(q_answers)} 个。"))
            st_loc, _ = _load_auth_or_auto_refresh()
            reply_text = isup.format_questionnaire_answer(
                qs,
                [str(x) for x in q_answers],
                locale=ga._get_effective_locale(st_loc),
            )

        # 分支 3：按编号选中 Elicitations 推荐方向
        elif args.get("elicitation_index") is not None:
            idx = int(args["elicitation_index"])
            el_card = next((p for p in prompts if p.get("kind") == "elicitations"), None)
            if not el_card:
                raise ValueError(i18n.tr("当前任务末轮没有推荐追问选项。"))
            opts = el_card.get("options") or []
            if not (1 <= idx <= len(opts)):
                raise ValueError(i18n.tr(f"`elicitation_index` 超出范围（可选 1-{len(opts)}）。"))
            reply_text = str(opts[idx - 1]["value"])

        # 分支 4：常规续聊追问
        else:
            reply_text = str(args.get("prompt") or "").strip()

        if not reply_text:
            raise ValueError(i18n.tr("缺少回复内容：请提供 `prompt`、`questionnaire_answers`、`action_choice` 或 `elicitation_index`。"))

        prev_req = dict(task.get("pending_request") or {})
        def_rep_to = ga._get_effective_stream_timeout()
        timeout_s = max(
            MIN_TIMEOUT_SECONDS,
            min(int(args.get("timeout") or prev_req.get("timeout") or def_rep_to), MAX_TIMEOUT_SECONDS),
        )
        worker_token = uuid.uuid4().hex
        task["status"] = "running"
        task["round_started_ts"] = time.time()
        task["worker_token"] = worker_token
        task["updated_at"] = _utc_now_iso()
        task["live_thoughts"] = []
        task["live_statuses"] = []
        task["live_text_preview"] = ""
        task["errors"] = []
        st_rep, _ = _load_auth_or_auto_refresh()
        raw_rep_fm = args.get("feature_mode")
        if raw_rep_fm:
            rep_fm = _validate_mcp_feature_arg(raw_rep_fm, st_rep)
        else:
            prev_fm = prev_req.get("feature_mode")
            if prev_fm in (None, "", "auto") and (
                cur_status in ("needs_approval", "needs_input") or str(task.get("feature_mode_actual") or "") == "remy"
            ):
                rep_fm = "remy"
            else:
                rep_fm = _validate_mcp_feature_arg(prev_fm, st_rep)
        task["pending_request"] = {
            "prompt": reply_text,
            "conversation_target": str(task.get("conversation_id") or ""),
            "model": str(args.get("model") or prev_req.get("model") or "").strip() or None,
            "effort": str(args.get("effort") or prev_req.get("effort") or "").strip() or None,
            "transport": str(args.get("transport") or prev_req.get("transport") or "").strip() or None,
            "feature_mode": rep_fm,
            "timeout": timeout_s,
        }
        _write_task_unlocked(tid, task)
        pid = _spawn_detached_worker(tid, worker_token)
        task["worker_pid"] = pid
        task["worker_create_time"] = _get_win32_process_create_time(pid)
        _write_task_unlocked(tid, task)

    if wait_s > 0:
        task = _wait_task_briefly(tid, wait_s)
    return _public_task_view(task)


def _parse_mcp_model_and_effort(
    raw_model: str | None,
    raw_effort: str | None,
    state: dict[str, Any],
) -> tuple[str | None, str | None]:
    """解析 MCP 模型与思考强度（兼容 `carbon-max`、`gemini-4-neon-xhigh` 等组合写法）。"""
    m_val = str(raw_model or "").strip() or None
    e_val = str(raw_effort or "").strip().lower() or None
    if m_val is not None:
        try:
            import model_bridge as mb

            cleaned = mb.strip_provider_prefix(m_val)
            low = re.sub(r"[\s_]+", "-", cleaned.lower()).strip("-")
            low_no_gem = low.removeprefix("gemini-") if low.startswith("gemini-") else low
            for suffix, eff in mb.EFFORT_SUFFIX_RULES:
                if low_no_gem.endswith(suffix) and len(low_no_gem) > len(suffix):
                    cand_base = low_no_gem[: len(low_no_gem) - len(suffix)]
                    try:
                        ga.resolve_model_spec(cand_base, "", state)
                        m_val = cand_base
                        if e_val is None:
                            e_val = eff
                        break
                    except ValueError:
                        continue
            else:
                try:
                    ga.resolve_model_spec(m_val, "", state)
                except ValueError:
                    ga.resolve_model_spec(low_no_gem, "", state)
                    m_val = low_no_gem
        except ImportError:
            ga.resolve_model_spec(m_val, "", state)

    if e_val is not None:
        eff_aliases = {"xhigh": "max", "deep-think": "max", "deep": "max", "extended": "high", "standard": "low", "minimal": "low"}
        e_val = eff_aliases.get(e_val, e_val)
        ga.resolve_effort_spec(e_val)
    return m_val, e_val


def _build_mcp_selectable_catalog(state: dict[str, Any]) -> list[dict[str, Any]]:
    """根据当前登录账号 `available_models` 动态构造可选模型目录（离线未同步时回退通用预设）。"""
    avail = state.get("available_models")
    if isinstance(avail, list) and avail:
        catalog: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        eff_by_cat = {
            "MODE_CATEGORY_ULTRA": "high",
            "MODE_CATEGORY_PRO": "high",
            "MODE_CATEGORY_THINKING": "high",
            "MODE_CATEGORY_FAST_DYNAMIC_THINKING": "high",
            "MODE_CATEGORY_FAST": "high",
            "MODE_CATEGORY_FLASH_PLUS": "high",
            "MODE_CATEGORY_FLASH_LITE": "high",
            "MODE_CATEGORY_AUTO": "high",
        }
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
        sorted_avail = sorted(
            (r for r in avail if isinstance(r, dict)),
            key=lambda r: cat_rank.get(str(r.get("mode_category") or "").strip(), 6),
        )
        for rec in sorted_avail:
            disp = ga.model_display_name_from_record(rec)
            aliases = ga.model_short_aliases(rec)
            cat = str(rec.get("mode_category") or "")
            mid = str(rec.get("id") or "")
            primary_id = aliases[0] if aliases else (mid or disp.lower())
            if not primary_id or primary_id in seen_ids:
                continue
            seen_ids.add(primary_id)
            rec_eff = eff_by_cat.get(cat, "high")
            sel_alias = f"{primary_id}-max" if cat == "MODE_CATEGORY_ULTRA" else (f"{primary_id}-xhigh" if cat == "MODE_CATEGORY_PRO" else primary_id)
            catalog.append({
                "id": primary_id,
                "selector_alias": sel_alias,
                "display": disp,
                "recommended_effort": rec_eff,
                "category": cat,
                "mode_id": mid,
            })
        if "auto" not in seen_ids:
            catalog.append({
                "id": "auto",
                "selector_alias": "auto",
                "display": "Auto (Gemini Web Dynamic)",
                "recommended_effort": "high",
                "category": "MODE_CATEGORY_AUTO",
            })
        return catalog

    return [
        {"id": "auto", "selector_alias": "auto", "display": "Auto (Gemini Web Dynamic)", "recommended_effort": "high", "category": "MODE_CATEGORY_AUTO"},
        {"id": "carbon", "selector_alias": "carbon-max", "display": "4 Carbon (Ultra / Deep Think)", "recommended_effort": "high", "category": "MODE_CATEGORY_ULTRA"},
        {"id": "neon", "selector_alias": "neon-xhigh", "display": "4 Neon (Pro / Extra High)", "recommended_effort": "high", "category": "MODE_CATEGORY_PRO"},
        {"id": "hydrogen", "selector_alias": "hydrogen", "display": "4 Hydrogen (Fast)", "recommended_effort": "high", "category": "MODE_CATEGORY_FAST"},
    ]


def _validate_mcp_feature_arg(raw_val: Any, state: dict[str, Any]) -> str | None:
    s = str(raw_val or "").strip().lower()
    if not s:
        return None
    norm = ga.normalize_feature_mode_setting(s)
    if norm == "auto":
        return "auto"
    if norm not in ga.FEATURE_MODE_MAP:
        raise ValueError(i18n.tr(f"`feature_mode` 仅支持: auto, {', '.join(ga.FEATURE_MODE_MAP.keys())}。"))
    return norm


def _tool_mcp_model(args: dict[str, Any]) -> dict[str, Any]:
    """在 MCP 转发通道内部查看可选模型、热切换模型/思考强度、或开关/重置会话上下文转发绑定。"""
    state, cookie_str = _load_auth_or_auto_refresh()
    raw_sk = str(args.get("session_key") or "default").strip()
    m_val, e_val = _parse_mcp_model_and_effort(args.get("model"), args.get("effort"), state)
    f_val = _validate_mcp_feature_arg(args.get("feature_mode"), state)
    sub_id_arg = str(args.get("subagent_id") or "").strip() if args.get("subagent_id") is not None else None

    bind_conv = str(args.get("bind_conversation") or "").strip()
    resolved_bind: dict[str, Any] | None = None
    if bind_conv:
        if not state.get("logged_in"):
            raise RuntimeError(i18n.tr("当前未登录 Gemini Agent，请先在终端运行 `agx login`。"))
        resolved_bind = isup.resolve_conversation_target(bind_conv, state, cookie_str, load_turns=True, history_limit=2)

    if bool(args.get("update_global", False)) and (m_val or e_val or f_val):
        touched_keys: set[str] = set()
        with ga._state_flock():
            st_mut = ga.load_state() or state
            saved = dict(st_mut.get("defaults") or {}) if isinstance(st_mut.get("defaults"), dict) else {}
            if m_val:
                is_exact_hex = bool(re.fullmatch(r"[0-9a-fA-F]{16}", m_val))
                id_val = m_val if is_exact_hex else ""
                ga.resolve_model_spec(m_val, id_val, st_mut)
                saved["model"] = m_val
                saved["mode_id"] = id_val
                touched_keys.update(("model", "mode_id"))
            if e_val:
                ga.resolve_effort_spec(e_val)
                saved["effort"] = e_val
                touched_keys.add("effort")
            if f_val:
                saved["feature_mode"] = f_val
                saved["feature_mode_explicit"] = f_val != "auto"
                touched_keys.update(("feature_mode", "feature_mode_explicit"))
            st_mut["defaults"] = saved
            ga.save_state(st_mut)
            ga.save_env_file(st_mut)
            state = st_mut
        if touched_keys:
            try:
                import user_config as _uc

                _uc.clear_disk_defaults_keys(touched_keys)
            except Exception:  # noqa: BLE001
                pass

    defaults = ga.get_effective_defaults(state)
    with _relay_flock(raw_sk) as sk:
        rel = _read_relay_unlocked(sk)
        changed = False
        if args.get("relay_enabled") is not None:
            rel["relay_enabled"] = bool(args["relay_enabled"])
            changed = True
        if m_val is not None:
            rel["model"] = m_val
            changed = True
        if e_val is not None:
            rel["effort"] = e_val
            changed = True
        if f_val is not None:
            rel["feature_mode"] = f_val
            changed = True
        if sub_id_arg is not None and re.fullmatch(r"[A-Za-z0-9_-]{0,80}", sub_id_arg):
            rel["subagent_id"] = sub_id_arg
            changed = True
        if rel.get("relay_enabled"):
            if not rel.get("model"):
                rel["model"] = str(defaults.get("model") or "auto")
                changed = True
            if not rel.get("effort"):
                rel["effort"] = str(defaults.get("effort") or "high")
                changed = True
        if bool(args.get("reset_context", False)):
            rel["conversation_id"] = ""
            rel["parent_request_id"] = ""
            rel["parent_response_id"] = ""
            rel["account_name"] = ""
            rel["last_task_id"] = ""
            rel["last_synced_marker"] = ""
            rel["turn_count"] = 0
            rel["context_generation"] = uuid.uuid4().hex[:12]
            changed = True
        if resolved_bind is not None:
            rel["conversation_id"] = str(resolved_bind["conversation_id"])
            rel["parent_request_id"] = str(resolved_bind.get("parent_request_id") or "")
            rel["parent_response_id"] = str(resolved_bind.get("parent_response_id") or "")
            rel["last_task_id"] = ""
            rel["last_synced_marker"] = ""
            rel["turn_count"] = 0
            rel["context_generation"] = uuid.uuid4().hex[:12]
            changed = True
        if changed:
            try:
                cat_d, _, mid_d = ga.resolve_model_spec(str(rel.get("model") or defaults.get("model") or "auto"), "", state)
                rel["model_display"] = ga.format_model_display(cat_d, mid_d, state)
            except ValueError:
                rel["model_display"] = str(rel.get("model") or "auto")
            _write_relay_unlocked(sk, rel)

    eff_model = str(rel.get("model") or defaults.get("model") or "auto")
    eff_effort = str(rel.get("effort") or defaults.get("effort") or "high")
    raw_feature = str(rel.get("feature_mode") or defaults.get("feature_mode") or "auto")
    eff_feature = ga.resolve_effective_feature_mode(raw_feature, state, model=eff_model)
    try:
        cat_e, _, mid_e = ga.resolve_model_spec(eff_model, "", state)
        eff_display = ga.format_model_display(cat_e, mid_e, state)
    except ValueError:
        eff_display = eff_model

    return {
        "logged_in": bool(state.get("logged_in")),
        "session_key": rel["session_key"],
        "relay_enabled": bool(rel.get("relay_enabled")),
        "active_model": eff_model,
        "active_model_display": eff_display,
        "active_effort": eff_effort,
        "active_feature_mode": eff_feature,
        "configured_feature_mode": raw_feature,
        "conversation_id": rel.get("conversation_id") or "",
        "subagent_id": rel.get("subagent_id") or "",
        "turn_count": int(rel.get("turn_count") or 0),
        "last_task_id": rel.get("last_task_id") or "",
        "selectable_models": _build_mcp_selectable_catalog(state),
        "selectable_efforts": ["auto", "low", "medium", "high", "max"],
        "selectable_feature_modes": ["auto", *ga.FEATURE_MODE_MAP.keys()],
    }


def _tool_relay_chat(args: dict[str, Any]) -> dict[str, Any]:
    """主 Agent 透明上下文转发入口：按 session_key 自动延续同一条 Gemini Web 会话上下文并应用会话内所选 MCP 模型。"""
    _cleanup_expired_tasks()
    user_prompt = str(args.get("prompt") or "").strip()
    if not user_prompt:
        raise ValueError(i18n.tr("缺少必填参数 `prompt`。"))

    state, cookie_str = _load_auth_or_auto_refresh()
    if not state.get("logged_in"):
        raise RuntimeError(i18n.tr("当前未登录或 Cookie 已过期，请先在终端运行 `agx login` 连接本机 Chrome。"))

    raw_sk = str(args.get("session_key") or "default").strip()
    m_override, e_override = _parse_mcp_model_and_effort(args.get("model"), args.get("effort"), state)
    f_override = _validate_mcp_feature_arg(args.get("feature_mode"), state)
    sub_id_arg = str(args.get("subagent_id") or "").strip() if args.get("subagent_id") is not None else None

    bind_conv = str(args.get("bind_conversation") or "").strip()
    resolved_bind: dict[str, Any] | None = None
    if bind_conv:
        resolved_bind = isup.resolve_conversation_target(bind_conv, state, cookie_str, load_turns=True, history_limit=2)

    persist_model = bool(args.get("persist_model", True))
    enable_hook = args.get("relay_enabled")
    def_to = ga._get_effective_stream_timeout()
    max_wait = _get_max_wait_seconds()
    timeout_s = max(MIN_TIMEOUT_SECONDS, min(int(args.get("timeout", def_to) or def_to), MAX_TIMEOUT_SECONDS))
    wait_s = max(0.0, min(float(args.get("wait_seconds", max_wait) if args.get("wait_seconds") is not None else max_wait), max_wait))

    with _relay_flock(raw_sk) as sk:
        rel = _read_relay_unlocked(sk)

        # 检查上一轮任务是否仍在运行或等待用户确认 154/151 卡片（除非显式 reset_context 或切换绑定会话）
        prev_tid = str(rel.get("last_task_id") or "").strip()
        bypass_prev = bool(args.get("reset_context", False)) or (resolved_bind is not None)
        if prev_tid and not bypass_prev and TASK_ID_RE.fullmatch(prev_tid):
            with _task_flock(prev_tid):
                prev_t = _read_task_unlocked(prev_tid)
                if prev_t is not None:
                    prev_t = _reconcile_task_unlocked(prev_tid, prev_t)
                    p_status = str(prev_t.get("status") or "")
                    if p_status == "running":
                        raise RuntimeError(
                            i18n.tr(
                                f"当前会话上一轮任务 ({prev_tid}) 仍在云端运行中；请调用 agx_task_status(task_id='{prev_tid}', wait_seconds={int(max_wait)}) 等待结果，或调用 agx_task_cancel 终止后再发新消息。"
                            )
                        )
                    if p_status in ("needs_approval", "needs_input"):
                        _apply_task_to_relay_unlocked(rel, prev_t)
                        _write_relay_unlocked(sk, rel)
                        raise RuntimeError(
                            i18n.tr(
                                f"当前会话挂起在交互卡片状态 ({p_status}, task_id='{prev_tid}')；请先向用户展示卡片并调用 agx_task_reply(task_id='{prev_tid}', ...) 提交回复。"
                            )
                        )
                    # 原地幂等合并上一轮已完成任务的最新远端坐标，消除 Worker 释放 _task_flock 到获取 _relay_flock 间的跨进程竞态窗口
                    _apply_task_to_relay_unlocked(rel, prev_t)

        if bool(args.get("reset_context", False)):
            rel["conversation_id"] = ""
            rel["parent_request_id"] = ""
            rel["parent_response_id"] = ""
            rel["account_name"] = ""
            rel["last_task_id"] = ""
            rel["last_synced_marker"] = ""
            rel["turn_count"] = 0
            rel["context_generation"] = uuid.uuid4().hex[:12]

        if resolved_bind is not None:
            rel["conversation_id"] = str(resolved_bind["conversation_id"])
            rel["parent_request_id"] = str(resolved_bind.get("parent_request_id") or "")
            rel["parent_response_id"] = str(resolved_bind.get("parent_response_id") or "")
            rel["last_task_id"] = ""
            rel["last_synced_marker"] = ""
            rel["turn_count"] = 0
            rel["context_generation"] = uuid.uuid4().hex[:12]

        if persist_model:
            if m_override is not None:
                rel["model"] = m_override
            if e_override is not None:
                rel["effort"] = e_override
            if f_override is not None:
                rel["feature_mode"] = f_override

        if enable_hook is not None:
            rel["relay_enabled"] = bool(enable_hook)
        if sub_id_arg and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", sub_id_arg):
            rel["subagent_id"] = sub_id_arg

        defaults = ga.get_effective_defaults(state)
        eff_model = m_override or str(rel.get("model") or defaults.get("model") or "auto")
        eff_effort = e_override or str(rel.get("effort") or defaults.get("effort") or "high")
        raw_feature = f_override or str(rel.get("feature_mode") or defaults.get("feature_mode") or "auto")
        eff_feature = ga.resolve_effective_feature_mode(raw_feature, state, model=eff_model)
        if not rel.get("model"):
            rel["model"] = eff_model
        if not rel.get("effort"):
            rel["effort"] = eff_effort
        try:
            cat_d, _, mid_d = ga.resolve_model_spec(eff_model, "", state)
            rel["model_display"] = ga.format_model_display(cat_d, mid_d, state)
        except ValueError:
            rel["model_display"] = eff_model

        conv_id = str(rel.get("conversation_id") or "")
        parent_req_id = str(rel.get("parent_request_id") or "")
        parent_resp_id = str(rel.get("parent_response_id") or "")
        ctx_gen = str(rel.get("context_generation") or "")
        if not ctx_gen:
            ctx_gen = uuid.uuid4().hex[:12]
            rel["context_generation"] = ctx_gen

        # 组装转发载荷：仅在远端尚未建立会话（首轮或重置后首轮）注入 prior_context，防止历史重复叠加
        prompt_sections: list[str] = []
        prior_ctx = str(args.get("prior_context") or "").strip()
        if prior_ctx and not conv_id:
            prompt_sections.append(f"[Prior Host Conversation Context]\n{prior_ctx}")
        local_ctx = str(args.get("local_context") or "").strip()
        if local_ctx:
            prompt_sections.append(f"[Host Workspace / Local Tool Context]\n{local_ctx}")
        prompt_sections.append(user_prompt)
        composed_prompt = "\n\n".join(prompt_sections)

        task_id = f"gt_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        worker_token = uuid.uuid4().hex
        now_iso = _utc_now_iso()
        task_doc: dict[str, Any] = {
            "task_id": task_id,
            "status": "running",
            "created_at": now_iso,
            "updated_at": now_iso,
            "round_started_ts": time.time(),
            "worker_pid": 0,
            "worker_create_time": 0,
            "worker_token": worker_token,
            "relay_session_key": sk,
            "relay_generation": ctx_gen,
            "conversation_id": conv_id,
            "parent_request_id": parent_req_id,
            "parent_response_id": parent_resp_id,
            "account_name": str(rel.get("account_name") or ""),
            "pending_request": {
                "prompt": composed_prompt,
                "conversation_target": conv_id,
                "account": str(rel.get("account_name") or ""),
                "model": eff_model,
                "effort": eff_effort,
                "transport": None,
                "feature_mode": raw_feature,
                "timeout": timeout_s,
            },
            "rounds": [],
            "live_thoughts": [],
            "live_statuses": [],
            "live_text_preview": "",
            "errors": [],
        }

        with _task_flock(task_id):
            _write_task_unlocked(task_id, task_doc)
            pid = _spawn_detached_worker(task_id, worker_token)
            task_doc["worker_pid"] = pid
            task_doc["worker_create_time"] = _get_win32_process_create_time(pid)
            _write_task_unlocked(task_id, task_doc)

        rel["last_task_id"] = task_id
        _write_relay_unlocked(sk, rel)

    if wait_s > 0:
        task_doc = _wait_task_briefly(task_id, wait_s)

    view = _public_task_view(task_doc)
    view["session_key"] = sk
    view["selected_model"] = eff_model
    view["selected_effort"] = eff_effort
    view["selected_feature_mode"] = eff_feature
    view["configured_feature_mode"] = raw_feature
    return view


def _tool_task_cancel(args: dict[str, Any]) -> dict[str, Any]:
    tid = _validate_task_id(str(args.get("task_id") or ""))
    killed = False
    with _task_flock(tid):
        task = _read_task_unlocked(tid)
        if task is None:
            raise ValueError(i18n.tr(f"未找到任务: {tid}"))
        pid = int(task.get("worker_pid") or 0)
        w_ct = int(task.get("worker_create_time") or 0)
        tok = str(task.get("worker_token") or "")
        with _INPROC_TASKS_LOCK:
            inproc = _INPROC_TASKS.get(tid)
            if inproc is not None and inproc.get("token") == tok and not inproc["done"].is_set():
                inproc["cancel"].set()
                killed = True
        if not killed and pid > 1 and pid != os.getpid() and _is_expected_worker_alive(pid, tid, w_ct):
            try:
                if hasattr(os, "getpgid"):
                    pgid = os.getpgid(pid)
                    if pgid == pid and pgid != os.getpgrp():
                        os.killpg(pgid, signal.SIGTERM)
                    else:
                        os.kill(pid, signal.SIGTERM)
                else:
                    os.kill(pid, signal.SIGTERM)
                killed = True
            except OSError:
                pass
        task["status"] = "cancelled"
        task["worker_pid"] = 0
        task["worker_create_time"] = 0
        task["worker_token"] = uuid.uuid4().hex  # 使旧 Worker 后续写回失效
        task["updated_at"] = _utc_now_iso()
        _write_task_unlocked(tid, task)
    return {"task_id": tid, "status": "cancelled", "signal_sent": killed}


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "agx_auth_status",
        "description": "只读检查本机 agx（Gemini 网页版 Agent）登录状态、Cookie 健康度、默认配置与账号实时可用模型清单。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "verify": {"type": "boolean", "description": "是否联网重新同步并验证登录态（默认 false）", "default": False},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
    },
    {
        "name": "agx_conversations_list",
        "description": "只读列出账号在 Gemini 网页版中的历史聊天列表（支持关键字过滤与分页游标）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 25, "description": "每页拉取条数"},
                "include_all": {"type": "boolean", "default": True, "description": "是否包含非 Agent 的全部普通网页会话"},
                "query": {"type": "string", "description": "可选：按标题或会话 ID 子串过滤"},
                "page_token": {"type": "string", "description": "可选：上一页返回的 next_page_token"},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
    },
    {
        "name": "agx_conversation_read",
        "description": "只读读取指定 Gemini 网页历史对话内容、父坐标、代码块与交互卡片（支持 c_xxx、网页 URL 或 share.gemini.google 分享短链）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "conversation": {"type": "string", "description": "必填：会话 ID（c_xxx）、gemini.google.com 会话链接或 share.gemini.google 分享短链"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 8, "description": "拉取最近轮数"},
                "max_chars_per_turn": {"type": "integer", "minimum": 200, "maximum": 30000, "default": 4000, "description": "每轮正文最大返回字符数"},
                "include_thoughts": {"type": "boolean", "default": False, "description": "是否返回思考过程摘要"},
            },
            "required": ["conversation"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
    },
    {
        "name": "agx_task_start",
        "description": "向 Gemini 网页版 Agent/云端容器异步派发任务或续聊，立即返回 task_id（兼容长程 Carbon Deep Think，不受短超时或 stdio 进程回收影响）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "必填：任务描述或提问内容"},
                "conversation": {"type": "string", "description": "可选：续聊目标（c_xxx、网页 URL 或分享短链）"},
                "model": {"type": "string", "description": "可选：模型代号（carbon / neon / hydrogen / auto），默认沿用 agx 全局配置"},
                "effort": {"type": "string", "description": "可选：思考强度（auto / low / medium / high / max）"},
                "feature_mode": {"type": "string", "enum": ["auto", "remy", "janus", "vesper", "chat"], "description": "可选：Agent 子模式（auto 按模型自动匹配：4 Carbon/Ultra 走 remy 云端 Agent，4 Neon/Hydrogen 走 chat 以启用 EXTENDED 高阶思考并支持空断流自动回退 remy；如需在非 Ultra 模型强制启用云端沙盒可显式传 remy）"},
                "transport": {"type": "string", "enum": ["http", "webchannel"], "description": "可选：传输通道"},
                "timeout": {"type": "integer", "minimum": 30, "maximum": 3600, "default": 600, "description": "后台任务流式空闲超时秒数（默认 600，持续收到思考或正文期间自动续期）"},
                "wait_seconds": {"type": "number", "minimum": 0, "maximum": 90, "default": 0, "description": "可选：启动后短暂等待秒数（0 表示立即异步返回，>0 可让短任务一次拿结果）"},
            },
            "required": ["prompt"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    },
    {
        "name": "agx_task_status",
        "description": "只读查询异步任务进度与结果（状态：running / needs_input / needs_approval / completed / failed / cancelled）；不传 task_id 则列出近期本地任务。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "可选：任务 ID；省略时列出近期任务摘要"},
                "wait_seconds": {"type": "number", "minimum": 0, "maximum": 90, "default": 0, "description": "可选：长轮询等待秒数（默认上限 45s，可通过 AGX_MCP_MAX_WAIT_SECONDS 调至 90s）"},
                "max_text_chars": {"type": "integer", "minimum": 500, "maximum": 60000, "default": 16000, "description": "返回正文最大字符数"},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "agx_task_reply",
        "description": "对已有任务续发下一轮消息、提交 151 选择题答案或经用户确认后响应 154 操作确认卡（154 确认卡强制要求 user_confirmed=true）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "必填：目标任务 ID"},
                "prompt": {"type": "string", "description": "常规续聊文本"},
                "questionnaire_answers": {"type": "array", "items": {"type": "string"}, "description": "回答 151 多题选择问卷的有序答案数组"},
                "action_choice": {"type": "string", "description": "响应 154 操作确认卡的按钮文本（如 '允许' 或 '不允许'）"},
                "user_confirmed": {"type": "boolean", "default": False, "description": "154 安全确认门禁：仅在已向终端用户展示完整风险并获明确同意后才可设为 true"},
                "elicitation_index": {"type": "integer", "minimum": 1, "description": "按 1-based 编号选中推荐追问选项"},
                "model": {"type": "string", "description": "可选：续聊时热切换模型代号（carbon / neon / hydrogen / auto）"},
                "effort": {"type": "string", "description": "可选：续聊时覆盖思考强度（auto / low / medium / high / max）"},
                "feature_mode": {"type": "string", "enum": ["auto", "remy", "janus", "vesper", "chat"], "description": "可选：覆盖 Agent 子模式"},
                "transport": {"type": "string", "enum": ["http", "webchannel"], "description": "可选：覆盖传输通道"},
                "timeout": {"type": "integer", "minimum": 30, "maximum": 3600, "description": "可选：覆盖本轮流式空闲超时秒数"},
                "wait_seconds": {"type": "number", "minimum": 0, "maximum": 90, "default": 0, "description": "可选：短暂等待秒数"},
            },
            "required": ["task_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    },
    {
        "name": "agx_task_cancel",
        "description": "终止正在运行的后台任务 Worker，保留已完成的会话上下文坐标。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "必填：要终止的任务 ID"},
            },
            "required": ["task_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "agx_mcp_model",
        "description": "在 Gemini MCP 转发通道内部列出可选模型（4 Carbon / 4 Neon / 4 Hydrogen / Auto）、热切换当前会话或全局的 MCP 模型与思考强度（auto..max）、开启/关闭持久转发态或重置远端会话上下文。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_key": {"type": "string", "default": "default", "description": "宿主会话标识（建议传当前宿主 conversationId，以实现按会话独立绑定上下文与模型）"},
                "model": {"type": "string", "description": "可选：要切换的 MCP 模型（carbon / neon / hydrogen / auto / carbon-max / neon-xhigh 或 16 位 modeId）；省略时仅查询"},
                "effort": {"type": "string", "description": "可选：要切换的思考强度（auto / low / medium / high / max）"},
                "feature_mode": {"type": "string", "enum": ["auto", "remy", "janus", "vesper", "chat"], "description": "可选：Agent 子模式"},
                "relay_enabled": {"type": "boolean", "description": "可选：开启(true)或关闭(false)当前宿主会话的 Subagent 自动转发钩子"},
                "subagent_id": {"type": "string", "description": "可选：绑定负责本会话转发的常驻轻量 Subagent conversationId 以便后续轮次零开销复用"},
                "reset_context": {"type": "boolean", "default": False, "description": "可选：清空已绑定的远端 conversation_id 以开启新上下文（保留当前所选模型）"},
                "bind_conversation": {"type": "string", "description": "可选：将当前转发会话绑定到指定 Gemini 网页会话（c_xxx、URL 或分享短链）"},
                "update_global": {"type": "boolean", "default": False, "description": "可选：是否同时写入全局默认模型配置"},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
    },
    {
        "name": "agx_relay_chat",
        "description": "主 Agent 透明上下文转发专用入口：自动按 session_key 持久化绑定并接续同一条 Gemini Web 远端会话上下文，使用 agx_mcp_model 选定的模型与思考强度执行对话（默认等待最多 25 秒返回结果；超长思考任务返回 running 与 task_id 供 agx_task_status 续查）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "必填：本轮用户输入或主 Agent 执行本地工具后的回传信息"},
                "session_key": {"type": "string", "default": "default", "description": "宿主会话标识（传宿主 conversationId 即可自动维持多轮连续上下文）"},
                "prior_context": {"type": "string", "description": "可选：从普通会话中途切入 MCP 转发模式时，首轮附带的此前历史对话摘要（已建连后自动忽略防重复）"},
                "local_context": {"type": "string", "description": "可选：主 Agent 在本地工作区读取的相关代码片段、diff 或命令输出"},
                "model": {"type": "string", "description": "可选：切换或覆盖本会话的 MCP 模型（carbon / neon / hydrogen / auto）"},
                "effort": {"type": "string", "description": "可选：切换或覆盖思考强度（auto / low / medium / high / max）"},
                "feature_mode": {"type": "string", "enum": ["auto", "remy", "janus", "vesper", "chat"], "description": "可选：Agent 子模式"},
                "persist_model": {"type": "boolean", "default": True, "description": "若传了 model/effort，是否持久保存为该 session_key 后续轮次的默认 MCP 模型"},
                "relay_enabled": {"type": "boolean", "description": "可选：同步更新该会话的持久转发开关状态"},
                "subagent_id": {"type": "string", "description": "可选：记录执行本次转发的 Subagent conversationId，供宿主下一轮通过 send_message 复用"},
                "bind_conversation": {"type": "string", "description": "可选：绑定接续指定网页会话（c_xxx、URL 或分享短链）"},
                "reset_context": {"type": "boolean", "default": False, "description": "可选：重置远端上下文并开启全新会话"},
                "timeout": {"type": "integer", "minimum": 30, "maximum": 3600, "default": 600, "description": "后台流式空闲超时秒数"},
                "wait_seconds": {"type": "number", "minimum": 0, "maximum": 90, "default": 45, "description": "同步等待秒数（默认 45s，可通过 AGX_MCP_MAX_WAIT_SECONDS 调至 90s，短中任务单次调用直出回复）"},
            },
            "required": ["prompt"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    },
]

MCP_TOOLS = TOOL_DEFINITIONS

READONLY_TOOL_NAMES: frozenset[str] = frozenset({
    "agx_auth_status",
    "agx_conversations_list",
    "agx_conversation_read",
    "agx_task_status",
})


def get_localized_mcp_tools(*, readonly: bool = False, lang: str | None = None) -> list[dict[str, Any]]:
    """按当前生效 UI 语言对 MCP_TOOLS 深拷贝翻译工具与参数 description（工具名、参数键名、enum 值 100% 不变）。"""
    eff_lang = i18n.normalize_lang_code(lang) if lang else i18n.get_ui_lang()
    if not eff_lang or eff_lang == "auto":
        eff_lang = i18n.get_ui_lang()
    base_tools = [t for t in MCP_TOOLS if t["name"] in READONLY_TOOL_NAMES] if readonly else MCP_TOOLS
    localized = copy.deepcopy(base_tools)
    for tool in localized:
        if isinstance(tool.get("description"), str) and tool["description"]:
            tool["description"] = i18n.tr(tool["description"], lang=eff_lang)
        schema = tool.get("inputSchema")
        if isinstance(schema, dict) and isinstance(schema.get("properties"), dict):
            for prop_spec in schema["properties"].values():
                if isinstance(prop_spec, dict) and isinstance(prop_spec.get("description"), str) and prop_spec["description"]:
                    prop_spec["description"] = i18n.tr(prop_spec["description"], lang=eff_lang)
    return localized

_TOOL_HANDLERS = {
    "agx_auth_status": _tool_auth_status,
    "agx_conversations_list": _tool_conversations_list,
    "agx_conversation_read": _tool_conversation_read,
    "agx_task_start": _tool_task_start,
    "agx_task_status": _tool_task_status,
    "agx_task_reply": _tool_task_reply,
    "agx_task_cancel": _tool_task_cancel,
    "agx_mcp_model": _tool_mcp_model,
    "agx_relay_chat": _tool_relay_chat,
}


def _emit_jsonrpc(payload: dict[str, Any]) -> None:
    wire = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    sys.stdout.write(wire)
    sys.stdout.flush()


def _handle_jsonrpc_message(msg: dict[str, Any], *, readonly: bool = False) -> dict[str, Any] | None:
    msg_id = msg.get("id")
    method = str(msg.get("method") or "")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    # 通知消息无 id，不返回响应
    if msg_id is None:
        return None

    if method == "initialize":
        client_ver = str(params.get("protocolVersion") or "").strip()
        chosen_ver = client_ver if client_ver in SUPPORTED_PROTOCOL_VERSIONS else SUPPORTED_PROTOCOL_VERSIONS[0]
        mode_note = i18n.tr("（当前会话受限于 readonly 只读安全策略）") if readonly else ""
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": chosen_ver,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "instructions": i18n.tr(
                    f"通过 agx MCP 调用本机已登录的 Gemini 网页版 Agent/云端容器{mode_note}。"
                    "长任务请用 agx_task_start + agx_task_status 异步轮询；"
                    "若状态返回 needs_approval（154 操作确认卡），必须先向用户展示风险与命令原文并取得同意后再调 agx_task_reply(user_confirmed=true)。"
                ),
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

    if method == "tools/list":
        visible_tools = get_localized_mcp_tools(readonly=readonly)
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": visible_tools}}

    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        tool_args = params.get("arguments")
        if tool_args is None:
            tool_args = {}
        if not isinstance(tool_args, dict):
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": i18n.tr("参数错误: arguments 必须是 JSON 对象。")}],
                },
            }
        if readonly and tool_name not in READONLY_TOOL_NAMES:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "isError": True,
                    "content": [{
                        "type": "text",
                        "text": i18n.tr(f"安全策略拦截: 当前令牌或远程网关处于只读模式 (readonly)，禁止调用写操作工具 `{tool_name}`。"),
                    }],
                },
            }
        handler = _TOOL_HANDLERS.get(tool_name)
        if handler is None:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": i18n.tr(f"未知工具: {tool_name}")},
            }
        try:
            result_obj = handler(tool_args)
            image_blocks: list[dict[str, str]] = []
            if isinstance(result_obj, dict):
                svg_source = str(result_obj.get("text") or result_obj.get("display_text") or "")
                if not svg_source and isinstance(result_obj.get("turns"), list) and result_obj["turns"]:
                    last_turn = result_obj["turns"][-1]
                    if isinstance(last_turn, dict):
                        svg_source = str(last_turn.get("display_text") or last_turn.get("assistant_text") or last_turn.get("text") or "")
                if svg_source and ("<svg" in svg_source.lower() or "image/svg+xml" in svg_source.lower()):
                    try:
                        import svg_render as _sr

                        svg_items = _sr.render_svgs_for_return(svg_source)
                        if svg_items:
                            result_obj.setdefault(
                                "rendered_svgs",
                                [{k: v for k, v in it.items() if k != "png_base64"} for it in svg_items],
                            )
                            for it in svg_items:
                                if it.get("png_base64"):
                                    image_blocks.append(
                                        {
                                            "type": "image",
                                            "data": str(it["png_base64"]),
                                            "mimeType": "image/png",
                                        }
                                    )
                    except Exception:  # noqa: BLE001
                        image_blocks = []
            content_list: list[dict[str, Any]] = [
                {"type": "text", "text": json.dumps(result_obj, ensure_ascii=False, indent=2)},
                *image_blocks,
            ]
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "isError": False,
                    "content": content_list,
                    "structuredContent": result_obj,
                },
            }
        except Exception as exc:  # noqa: BLE001
            err_msg = _redact_diagnostic(f"{type(exc).__name__}: {exc}")
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": err_msg}],
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio() -> int:
    """运行标准 stdio JSON-RPC 2.0 MCP Server（严格保持 stdout 纯净）。"""
    _activate_mcp_runtime()
    _start_proactive_cdp_refresh_thread()
    try:
        for raw_line in sys.stdin:
            line = raw_line.lstrip("\ufeff").strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                _emit_jsonrpc({
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                })
                continue
            if isinstance(msg, list):
                for item in msg:
                    if isinstance(item, dict):
                        resp = _handle_jsonrpc_message(item)
                        if resp is not None:
                            _emit_jsonrpc(resp)
            elif isinstance(msg, dict):
                resp = _handle_jsonrpc_message(msg)
                if resp is not None:
                    _emit_jsonrpc(resp)
    finally:
        shutdown_mcp_runtime()
    return 0
