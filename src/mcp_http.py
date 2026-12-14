#!/usr/bin/env python3
"""零外部依赖的加固型公网远程 HTTP MCP 网关（兼容 Tailscale Funnel HTTPS 443 h2 / Caddy 无缓冲流）。

同时支持：
1. MCP Streamable HTTP (2025-06-18 / 2025-03-26): POST / GET / DELETE `/<path_secret>/mcp`
2. MCP Legacy HTTP+SSE (2024-11-05): GET `/<path_secret>/sse` + POST `/<path_secret>/messages`

八层纵深安全防御（防止公网扫描器发现、爆破、跨站劫持与未授权连接）：
- 防线 1: 192-bit 隐藏能力路径前缀 (`/<path_secret>/...`)，错误路径静默返回零特征空体 404（防 CT 日志扫描器探测）。
- 防线 2: 256-bit 主密钥 (`agk_...`) + 无状态 HMAC-SHA256 限时/限权/限 IP 子令牌 (`agt1.<payload>.<sig>`)。
- 防线 3: URL 查询参数 `?token=` 默认禁用；显式开启时架构级强制仅接受带过期时间的短命子令牌 `agt1.`，严禁传永久主密钥。
- 防线 4: IP 滑动窗口自动封禁（Fail2Ban：5 分钟累计 5 次错误路径或鉴权失败自动封禁 15 分钟，仅采信本地回环反代 XFF）。
- 防线 5: 严格 Host 与浏览器 Origin 白名单校验（默认拦截一切跨域浏览器 Origin，免疫 DNS Rebinding 与 CSRF）。
- 防线 6: 连接读超时 (15s)、请求体硬上限 (512 KB)、最大活跃会话 (64) 与最大并发 SSE 流 (16) 配额保护。
- 防线 7: 会话令牌指纹强绑定 (`Mcp-Session-Id` 不可跨令牌混用) + `readonly` 令牌级工具沙盒 + 零本地 Shell 通道。
- 防线 8: 空闲自动熔断关停看门狗 (`--idle-timeout`) + 0600 脱敏安全审计日志。
"""

from __future__ import annotations

import argparse
import base64
import datetime
try:
    import fcntl
except ImportError:  # Windows: POSIX-only module
    import agx_fcntl_win as fcntl  # type: ignore[no-redef]
import hashlib
import hmac
import http.server
import ipaddress
import json
import os
import queue
import re
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

import agx_cli as ga
import i18n
import mcp_server as ms

DEFAULT_MCP_HTTP_HOST = "127.0.0.1"
DEFAULT_MCP_HTTP_PORT = 18088
DEFAULT_IDLE_TIMEOUT_MINUTES = 60
MAX_BODY_BYTES = 512 * 1024
MAX_SESSIONS = 64
SESSION_TTL_SECONDS = 2 * 3600
MAX_SSE_STREAMS = 16
SSE_KEEPALIVE_SECONDS = 15.0
SOCKET_READ_TIMEOUT_SECONDS = 15.0

FAIL2BAN_WINDOW_SECONDS = 300.0
FAIL2BAN_MAX_FAILURES = 5
FAIL2BAN_BAN_SECONDS = 900.0
FAIL2BAN_MAX_TRACKED_IPS = 4096

_CFG_THREAD_LOCK = threading.RLock()
_CFG_FLOCK_DEPTH = 0


def _cfg_file() -> Path:
    return ga.BASE_DIR / "mcp_http_config.json"


def _cfg_lock_file() -> Path:
    return ga.BASE_DIR / ".mcp_http_config.lock"


def _pid_file() -> Path:
    return ga.BASE_DIR / "mcp_http.pid"


def _log_file() -> Path:
    return ga.BASE_DIR / "mcp_http.log"


def _audit_file() -> Path:
    return ga.BASE_DIR / "mcp_http_audit.log"


@contextmanager
def _cfg_flock() -> Iterator[None]:
    global _CFG_FLOCK_DEPTH
    with _CFG_THREAD_LOCK:
        fd: int | None = None
        if _CFG_FLOCK_DEPTH == 0:
            lp = _cfg_lock_file()
            lp.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(lp), os.O_CREAT | os.O_RDWR, 0o600)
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


def _utc_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * ((4 - (len(text) % 4)) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def _generate_path_secret() -> str:
    return f"agx_{secrets.token_urlsafe(24)}"


def _generate_master_key() -> str:
    return f"agk_{secrets.token_urlsafe(32)}"


def _generate_signing_secret() -> str:
    return secrets.token_urlsafe(32)


def detect_tailscale_dns_name(timeout: float = 2.0) -> str:
    """只读动态探测本机 Tailscale MagicDNS 域名（如 my-device.tailnet.ts.net，未启用返回空串）。"""
    try:
        proc = subprocess.run(
            ["tailscale", "status", "--json"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout:
            return ""
        doc = json.loads(proc.stdout)
        dns = str(((doc.get("Self") or {}).get("DNSName")) or "").strip().rstrip(".")
        if dns and re.fullmatch(r"[A-Za-z0-9._-]+\.ts\.net", dns, re.I):
            return dns.lower()
    except Exception:  # noqa: BLE001
        return ""
    return ""


def _default_mcp_http_host() -> str:
    cfg = ga._load_user_cfg()
    return str(((cfg.get("mcp_http") or {}).get("host")) or DEFAULT_MCP_HTTP_HOST).strip() or DEFAULT_MCP_HTTP_HOST


def _default_mcp_http_port() -> int:
    cfg = ga._load_user_cfg()
    p = ((cfg.get("mcp_http") or {}).get("port"))
    return int(p) if isinstance(p, int) and 1 <= p <= 65535 else DEFAULT_MCP_HTTP_PORT


def _default_mcp_http_idle_minutes() -> int:
    cfg = ga._load_user_cfg()
    val = ((cfg.get("mcp_http") or {}).get("idle_timeout_minutes"))
    return max(0, int(val)) if isinstance(val, int) else DEFAULT_IDLE_TIMEOUT_MINUTES


def _configured_reverse_proxy_upstream(cfg: dict[str, Any] | None = None) -> str:
    if isinstance(cfg, dict) and str(cfg.get("reverse_proxy_upstream") or "").strip():
        return str(cfg["reverse_proxy_upstream"]).strip()
    ucfg = ga._load_user_cfg()
    return str(((ucfg.get("mcp_http") or {}).get("reverse_proxy_upstream")) or "").strip()


def load_mcp_http_config() -> dict[str, Any]:
    with _cfg_flock():
        p = _cfg_file()
        if not p.is_file():
            return {}
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:  # noqa: BLE001
            return {}


def save_mcp_http_config(cfg: dict[str, Any]) -> None:
    with _cfg_flock():
        ga.write_secret_file(_cfg_file(), json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")


def ensure_mcp_http_config(
    *,
    host: str | None = None,
    port: int | None = None,
    read_only: bool | None = None,
    allow_query_token: bool | None = None,
    idle_timeout_minutes: int | None = None,
    allowed_hosts: list[str] | None = None,
    allowed_origins: list[str] | None = None,
) -> tuple[dict[str, Any], bool]:
    """确保 0600 配置文件已初始化，返回 (cfg, created_new)。"""
    with _cfg_flock():
        cfg = load_mcp_http_config()
        created = not bool(cfg)
        changed = created

        if not cfg.get("path_secret"):
            cfg["path_secret"] = _generate_path_secret()
            changed = True
        if not cfg.get("master_key"):
            cfg["master_key"] = _generate_master_key()
            changed = True
        if not cfg.get("signing_secret"):
            cfg["signing_secret"] = _generate_signing_secret()
            changed = True
        def_host = _default_mcp_http_host()
        def_port = _default_mcp_http_port()
        def_idle = _default_mcp_http_idle_minutes()
        if "host" not in cfg or host is not None:
            cfg["host"] = (host or cfg.get("host") or def_host).strip() or def_host
            changed = True
        if "port" not in cfg or port is not None:
            cfg["port"] = int(port if port is not None else (cfg.get("port") or def_port))
            changed = True
        if "read_only" not in cfg or read_only is not None:
            cfg["read_only"] = bool(read_only if read_only is not None else cfg.get("read_only", False))
            changed = True
        if "allow_query_token" not in cfg or allow_query_token is not None:
            cfg["allow_query_token"] = bool(
                allow_query_token if allow_query_token is not None else cfg.get("allow_query_token", False)
            )
            changed = True
        if "idle_timeout_minutes" not in cfg or idle_timeout_minutes is not None:
            cfg["idle_timeout_minutes"] = max(
                0,
                int(
                    idle_timeout_minutes
                    if idle_timeout_minutes is not None
                    else cfg.get("idle_timeout_minutes", def_idle)
                ),
            )
            changed = True
        if "allowed_hosts" not in cfg or allowed_hosts is not None:
            raw_hosts = allowed_hosts if allowed_hosts is not None else (cfg.get("allowed_hosts") or [])
            cfg["allowed_hosts"] = sorted({str(h).strip().lower() for h in raw_hosts if str(h).strip()})
            changed = True
        if "allowed_origins" not in cfg or allowed_origins is not None:
            raw_origins = allowed_origins if allowed_origins is not None else (cfg.get("allowed_origins") or [])
            cfg["allowed_origins"] = sorted({str(o).strip().rstrip("/") for o in raw_origins if str(o).strip()})
            changed = True
        if "revoked_jtis" not in cfg or not isinstance(cfg.get("revoked_jtis"), list):
            cfg["revoked_jtis"] = []
            changed = True
        if "created_at" not in cfg:
            cfg["created_at"] = _utc_iso()
            changed = True
        if changed:
            cfg["updated_at"] = _utc_iso()
            save_mcp_http_config(cfg)
        return cfg, created


def rotate_mcp_http_secrets(*, rotate_path: bool = False) -> dict[str, Any]:
    """一键轮换主密钥与 HMAC 子令牌签发种子（所有旧子令牌立即作废），可选同时轮换隐藏能力路径。"""
    with _cfg_flock():
        cfg, _ = ensure_mcp_http_config()
        cfg["master_key"] = _generate_master_key()
        cfg["signing_secret"] = _generate_signing_secret()
        cfg["revoked_jtis"] = []
        if rotate_path:
            cfg["path_secret"] = _generate_path_secret()
        cfg["updated_at"] = _utc_iso()
        save_mcp_http_config(cfg)
        return cfg


def parse_ttl_string(raw_ttl: str) -> int:
    """解析形如 '30m', '2h', '900s', '1d', '1800' 的有效期字符串为秒数（范围 60s ~ 30d）。"""
    s = str(raw_ttl or "30m").strip().lower()
    m = re.fullmatch(r"(\d+)\s*([smhd]?)", s)
    if not m:
        raise ValueError(i18n.tr(f"无效的 TTL 格式: {raw_ttl!r}（示例: 15m, 2h, 1d, 600s）"))
    num = int(m.group(1))
    unit = m.group(2) or "s"
    mult = {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]
    sec = num * mult
    if not (60 <= sec <= 30 * 86400):
        raise ValueError(i18n.tr("令牌有效期必须在 60 秒（1m）至 30 天（30d）之间。"))
    return sec


def issue_ephemeral_token(
    cfg: dict[str, Any],
    *,
    ttl_seconds: int = 1800,
    scope: str = "full",
    cidr: str = "",
) -> dict[str, Any]:
    """签发无状态 HMAC-SHA256 防篡改限时子令牌 (`agt1.<payload>.<sig>`)。"""
    if scope not in ("readonly", "full"):
        raise ValueError(i18n.tr("scope 仅支持 'readonly' 或 'full'。"))
    norm_cidr = ""
    if cidr and cidr.strip():
        net = ipaddress.ip_network(cidr.strip(), strict=False)
        norm_cidr = str(net)
    signing_secret = str(cfg.get("signing_secret") or "")
    if not signing_secret:
        raise RuntimeError(i18n.tr("配置缺少 signing_secret，请先运行 `agx mcp-http init`。"))

    now = int(time.time())
    exp = now + int(ttl_seconds)
    jti = secrets.token_hex(6)
    payload_obj: dict[str, Any] = {
        "v": 1,
        "jti": jti,
        "iat": now,
        "exp": exp,
        "s": scope,
    }
    if norm_cidr:
        payload_obj["ip"] = norm_cidr

    payload_bytes = json.dumps(payload_obj, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = _b64u_encode(payload_bytes)
    sig = hmac.new(signing_secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = _b64u_encode(sig)
    token = f"agt1.{payload_b64}.{sig_b64}"
    exp_iso = datetime.datetime.fromtimestamp(exp, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "token": token,
        "jti": jti,
        "scope": scope,
        "cidr": norm_cidr,
        "issued_at": now,
        "expires_at": exp,
        "expires_at_utc": exp_iso,
        "ttl_seconds": int(ttl_seconds),
    }


def revoke_token_jti(jti: str) -> dict[str, Any]:
    clean = str(jti or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{6,32}", clean):
        raise ValueError(i18n.tr("无效的令牌 JTI（应为 6-32 位十六进制字符串）。"))
    with _cfg_flock():
        cfg, _ = ensure_mcp_http_config()
        rev = [str(x).lower() for x in (cfg.get("revoked_jtis") or []) if str(x)]
        if clean not in rev:
            rev.append(clean)
        cfg["revoked_jtis"] = rev[-500:]
        cfg["updated_at"] = _utc_iso()
        save_mcp_http_config(cfg)
        return cfg


def verify_access_token(
    raw_token: str,
    cfg: dict[str, Any],
    client_ip: str,
    *,
    via_query: bool = False,
) -> tuple[bool, str, str, str]:
    """常量时间校验主密钥或限时子令牌。返回 (ok, reason, effective_scope, token_fingerprint)。"""
    tok = str(raw_token or "").strip()
    master = str(cfg.get("master_key") or "")
    signing = str(cfg.get("signing_secret") or "")
    gw_ro = bool(cfg.get("read_only", False))

    if not tok or not master or not signing:
        hmac.compare_digest(b"dummy_a", b"dummy_b")
        return False, "missing_token", "readonly", ""

    # 分支 1：永久主密钥 agk_...
    if tok.startswith("agk_"):
        if via_query:
            # 架构铁律：URL 查询参数严禁传永久主密钥，防止 URL 日志泄漏
            hmac.compare_digest(tok.encode("utf-8"), master.encode("utf-8"))
            return False, "master_key_forbidden_in_url", "readonly", ""
        matched = hmac.compare_digest(tok.encode("utf-8"), master.encode("utf-8"))
        if not matched:
            return False, "invalid_master_key", "readonly", ""
        fp = "master:" + hashlib.sha256(tok.encode("utf-8")).hexdigest()[:12]
        eff_scope = "readonly" if gw_ro else "full"
        return True, "ok", eff_scope, fp

    # 分支 2：无状态 HMAC-SHA256 限时子令牌 agt1.<payload>.<sig>
    if tok.startswith("agt1."):
        parts = tok.split(".")
        if len(parts) != 3 or not parts[1] or not parts[2]:
            hmac.compare_digest(b"dummy_a", b"dummy_b")
            return False, "malformed_ephemeral_token", "readonly", ""
        _, payload_b64, sig_b64 = parts
        expected_sig = _b64u_encode(
            hmac.new(signing.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(sig_b64.encode("ascii"), expected_sig.encode("ascii")):
            return False, "invalid_token_signature", "readonly", ""
        try:
            payload = json.loads(_b64u_decode(payload_b64).decode("utf-8"))
        except Exception:  # noqa: BLE001
            return False, "corrupt_token_payload", "readonly", ""
        if not isinstance(payload, dict) or payload.get("v") != 1:
            return False, "unsupported_token_version", "readonly", ""

        now = int(time.time())
        exp = int(payload.get("exp") or 0)
        if now > exp:
            return False, "token_expired", "readonly", ""

        jti = str(payload.get("jti") or "").lower()
        revoked = {str(x).lower() for x in (cfg.get("revoked_jtis") or [])}
        if not jti or jti in revoked:
            return False, "token_revoked", "readonly", ""

        allowed_cidr = str(payload.get("ip") or "").strip()
        if allowed_cidr:
            try:
                ip_obj = ipaddress.ip_address(client_ip.split("%", 1)[0])
                # IPv4-mapped IPv6 归一化
                if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped:
                    ip_obj = ip_obj.ipv4_mapped
                net_obj = ipaddress.ip_network(allowed_cidr, strict=False)
                if ip_obj not in net_obj:
                    return False, "ip_not_in_token_cidr", "readonly", ""
            except ValueError:
                return False, "invalid_client_ip_for_cidr", "readonly", ""

        tok_scope = "readonly" if (gw_ro or payload.get("s") != "full") else "full"
        return True, "ok", tok_scope, f"ephemeral:{jti}"

    hmac.compare_digest(tok.encode("utf-8"), master.encode("utf-8"))
    return False, "unknown_token_prefix", "readonly", ""


class Fail2BanLimiter:
    """线程安全、内存有界的来源 IP 滑动窗口失败封禁器。"""

    def __init__(
        self,
        *,
        window_sec: float = FAIL2BAN_WINDOW_SECONDS,
        max_failures: int = FAIL2BAN_MAX_FAILURES,
        ban_sec: float = FAIL2BAN_BAN_SECONDS,
        max_ips: int = FAIL2BAN_MAX_TRACKED_IPS,
    ) -> None:
        self.window_sec = window_sec
        self.max_failures = max_failures
        self.ban_sec = ban_sec
        self.max_ips = max_ips
        self._lock = threading.Lock()
        # ip -> {"fails": list[float], "banned_until": float}
        self._table: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self.total_banned_events = 0
        self.total_rejected_requests = 0

    def is_banned(self, ip: str) -> bool:
        now = time.monotonic()
        with self._lock:
            rec = self._table.get(ip)
            if not rec:
                return False
            if rec["banned_until"] > now:
                self.total_rejected_requests += 1
                return True
            return False

    def record_failure(self, ip: str) -> bool:
        """记录一次错误路径或鉴权失败；返回本次是否新触发了封禁。"""
        now = time.monotonic()
        newly_banned = False
        with self._lock:
            self.total_rejected_requests += 1
            rec = self._table.get(ip)
            if rec is None:
                while len(self._table) >= self.max_ips:
                    self._table.popitem(last=False)
                rec = {"fails": [], "banned_until": 0.0}
                self._table[ip] = rec
            else:
                self._table.move_to_end(ip)
            cutoff = now - self.window_sec
            fails = [ts for ts in rec["fails"] if ts >= cutoff]
            fails.append(now)
            rec["fails"] = fails
            if len(fails) >= self.max_failures and rec["banned_until"] <= now:
                rec["banned_until"] = now + self.ban_sec
                rec["fails"] = []
                self.total_banned_events += 1
                newly_banned = True
        return newly_banned

    def record_success(self, ip: str) -> None:
        with self._lock:
            rec = self._table.get(ip)
            if rec and rec["banned_until"] <= time.monotonic():
                rec["fails"] = []

    def active_ban_count(self) -> int:
        now = time.monotonic()
        with self._lock:
            return sum(1 for r in self._table.values() if r["banned_until"] > now)


class McpSessionStore:
    """强绑定令牌指纹与权限 Scope 的有界 MCP 会话状态表。"""

    def __init__(self, max_sessions: int = MAX_SESSIONS, ttl_sec: float = SESSION_TTL_SECONDS) -> None:
        self.max_sessions = max_sessions
        self.ttl_sec = ttl_sec
        self._lock = threading.Lock()
        self._sessions: OrderedDict[str, dict[str, Any]] = OrderedDict()

    def _evict_expired_unlocked(self, now: float) -> None:
        expired = [sid for sid, s in self._sessions.items() if (now - s["updated_ts"]) > self.ttl_sec]
        for sid in expired:
            s = self._sessions.pop(sid, None)
            if s and s.get("sse_queue") is not None:
                try:
                    s["sse_queue"].put_nowait(None)
                except Exception:  # noqa: BLE001
                    pass

    def create(self, *, token_fp: str, scope: str, transport: str) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            self._evict_expired_unlocked(now)
            if len(self._sessions) >= self.max_sessions:
                raise OverflowError(i18n.tr("活跃 MCP 会话数已达安全上限。"))
            sid = secrets.token_urlsafe(24)
            sess = {
                "session_id": sid,
                "token_fp": token_fp,
                "scope": scope,
                "transport": transport,
                "created_ts": now,
                "updated_ts": now,
                "sse_queue": queue.Queue(maxsize=256),
            }
            self._sessions[sid] = sess
            return sess

    def get_verified(self, sid: str, *, token_fp: str) -> dict[str, Any] | None:
        if not sid:
            return None
        now = time.monotonic()
        with self._lock:
            self._evict_expired_unlocked(now)
            sess = self._sessions.get(sid)
            if sess is None:
                return None
            if not hmac.compare_digest(sess["token_fp"].encode("utf-8"), token_fp.encode("utf-8")):
                return None
            sess["updated_ts"] = now
            self._sessions.move_to_end(sid)
            return sess

    def delete(self, sid: str, *, token_fp: str) -> bool:
        with self._lock:
            sess = self._sessions.get(sid)
            if sess is None:
                return False
            if not hmac.compare_digest(sess["token_fp"].encode("utf-8"), token_fp.encode("utf-8")):
                return False
            self._sessions.pop(sid, None)
            if sess.get("sse_queue") is not None:
                try:
                    sess["sse_queue"].put_nowait(None)
                except Exception:  # noqa: BLE001
                    pass
            return True

    def close_all(self) -> None:
        with self._lock:
            for sess in self._sessions.values():
                if sess.get("sse_queue") is not None:
                    try:
                        sess["sse_queue"].put_nowait(None)
                    except Exception:  # noqa: BLE001
                        pass
            self._sessions.clear()

    def count(self) -> int:
        with self._lock:
            self._evict_expired_unlocked(time.monotonic())
            return len(self._sessions)


class HardenedMcpHttpServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        handler_cls: type[http.server.BaseHTTPRequestHandler],
        *,
        on_log: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(server_address, handler_cls)
        self.limiter = Fail2BanLimiter()
        self.sessions = McpSessionStore()
        self.active_sse_lock = threading.Lock()
        self.active_sse_streams = 0
        self.total_valid_requests = 0
        self.started_at_iso = _utc_iso()
        self.last_valid_activity_ts = time.monotonic()
        self.shutting_down = threading.Event()
        self.on_log = on_log
        self._cfg_cache: dict[str, Any] = {}
        self._cfg_mtime_ns: int = -1
        self._ts_dns_name: str = detect_tailscale_dns_name()
        self._audit_lock = threading.Lock()
        self.reload_config_if_needed()

    def reload_config_if_needed(self) -> dict[str, Any]:
        p = _cfg_file()
        try:
            st = p.stat()
            if st.st_mtime_ns != self._cfg_mtime_ns or not self._cfg_cache:
                self._cfg_cache = load_mcp_http_config()
                self._cfg_mtime_ns = st.st_mtime_ns
        except OSError:
            if not self._cfg_cache:
                self._cfg_cache, _ = ensure_mcp_http_config()
        return self._cfg_cache

    def write_audit(self, event: str, *, ip: str, detail: str = "", token_fp: str = "") -> None:
        rec = {
            "ts": _utc_iso(),
            "event": event,
            "ip": ip,
            "token": token_fp,
            "detail": ms._redact_diagnostic(detail)[:300],
        }
        line = json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n"
        with self._audit_lock:
            try:
                ap = _audit_file()
                ap.parent.mkdir(parents=True, exist_ok=True)
                fd = os.open(str(ap), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
                try:
                    os.write(fd, line.encode("utf-8"))
                finally:
                    os.close(fd)
                os.chmod(ap, 0o600)
            except OSError:
                pass
        if self.on_log is not None:
            try:
                self.on_log(f"[{rec['ts']}] {event} ip={ip} {rec['detail']}".strip())
            except Exception:  # noqa: BLE001
                pass


class HardenedMcpRequestHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "httpd"
    sys_version = ""

    def version_string(self) -> str:
        return "httpd"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # 禁用默认明文 URL 访问日志（防止 ?token= 被打印到终端），统一走脱敏审计日志
        return

    def setup(self) -> None:
        super().setup()
        try:
            self.connection.settimeout(SOCKET_READ_TIMEOUT_SECONDS)
        except Exception:  # noqa: BLE001
            pass

    @property
    def srv(self) -> HardenedMcpHttpServer:
        return self.server  # type: ignore[return-value]

    def _extract_client_ip(self) -> str:
        peer_ip = str(self.client_address[0] or "").strip()
        # 仅当直接连接来自本机受信任回环代理（Tailscale Funnel / 本地 Caddy）时，采信 X-Forwarded-For 首跳 IP
        if peer_ip in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
            xff = str(self.headers.get("X-Forwarded-For") or "").strip()
            if xff:
                first_hop = xff.split(",", 1)[0].strip()
                try:
                    ipaddress.ip_address(first_hop.split("%", 1)[0])
                    return first_hop
                except ValueError:
                    pass
            xri = str(self.headers.get("X-Real-IP") or "").strip()
            if xri:
                try:
                    ipaddress.ip_address(xri.split("%", 1)[0])
                    return xri
                except ValueError:
                    pass
        return peer_ip or "0.0.0.0"

    def _send_security_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")

    def _send_stealth_404(self) -> None:
        """零指纹特征空体 404（不向公网扫描器暴露背后是 MCP 还是普通空目录）。"""
        self.send_response(404)
        self._send_security_headers()
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def _send_json(self, status: int, obj: Any, *, extra_headers: dict[str, str] | None = None) -> None:
        body = (json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        self.send_response(status)
        self._send_security_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()

    def _send_empty(self, status: int, *, extra_headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self._send_security_headers()
        self.send_header("Content-Length", "0")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.flush()

    def _validate_host_and_origin(self, cfg: dict[str, Any], client_ip: str) -> bool:
        raw_host = str(self.headers.get("Host") or "").strip().lower()
        if not raw_host:
            self.srv.write_audit("missing_host", ip=client_ip)
            return False
        # 剥离端口（兼容 IPv6 [::1]:18088 与 domain:443）
        if raw_host.startswith("["):
            host_only = raw_host.split("]", 1)[0] + "]"
        else:
            host_only = raw_host.split(":", 1)[0]

        allowed_hosts = {"127.0.0.1", "localhost", "[::1]"}
        if self.srv._ts_dns_name:
            allowed_hosts.add(self.srv._ts_dns_name.lower())
        for h in cfg.get("allowed_hosts") or []:
            if h:
                allowed_hosts.add(str(h).strip().lower())

        host_ok = host_only in allowed_hosts
        if not host_ok and host_only.endswith(".ts.net"):
            # 若启动后才打开 Tailscale，实时刷新一次本机节点域名再比对（仅放行本机自身的 ts.net 域名）
            refreshed_dns = detect_tailscale_dns_name(timeout=1.0)
            if refreshed_dns:
                self.srv._ts_dns_name = refreshed_dns
                host_ok = host_only == refreshed_dns.lower()

        if not host_ok:
            newly = self.srv.limiter.record_failure(client_ip)
            self.srv.write_audit("host_rejected" + ("_banned" if newly else ""), ip=client_ip, detail=f"host={host_only}")
            self._send_stealth_404()
            return False

        origin = str(self.headers.get("Origin") or "").strip().rstrip("/")
        if origin:
            allowed_origins = {str(o).strip().rstrip("/") for o in (cfg.get("allowed_origins") or []) if str(o).strip()}
            if origin not in allowed_origins:
                newly = self.srv.limiter.record_failure(client_ip)
                self.srv.write_audit("origin_blocked" + ("_banned" if newly else ""), ip=client_ip, detail=f"origin={origin}")
                self._send_json(403, {"error": "Origin not allowed"})
                return False
        return True

    def _authenticate_and_route(self) -> tuple[dict[str, Any], str, str, str, str, urllib.parse.ParseResult] | None:
        """执行前 4 层纵深安全校验；返回 (cfg, route_subpath, scope, token_fp, client_ip, parsed_url) 或 None。"""
        client_ip = self._extract_client_ip()
        if self.srv.limiter.is_banned(client_ip):
            self._send_stealth_404()
            return None

        cfg = self.srv.reload_config_if_needed()
        if not self._validate_host_and_origin(cfg, client_ip):
            return None

        parsed = urllib.parse.urlparse(self.path)
        clean_path = parsed.path.rstrip("/") or "/"
        parts = [seg for seg in clean_path.split("/") if seg]
        expected_secret = str(cfg.get("path_secret") or "")

        if len(parts) != 2 or not expected_secret or not hmac.compare_digest(parts[0].encode("utf-8"), expected_secret.encode("utf-8")):
            newly = self.srv.limiter.record_failure(client_ip)
            self.srv.write_audit("stealth_path_miss" + ("_banned" if newly else ""), ip=client_ip)
            self._send_stealth_404()
            return None

        sub_route = parts[1]
        if sub_route not in ("mcp", "sse", "messages", "health"):
            newly = self.srv.limiter.record_failure(client_ip)
            self.srv.write_audit("unknown_subroute" + ("_banned" if newly else ""), ip=client_ip, detail=sub_route)
            self._send_stealth_404()
            return None

        # 提取令牌（优先 Header，仅在 allow_query_token=True 时允许短期子令牌走 ?token=）
        raw_token = ""
        via_query = False
        auth_hdr = str(self.headers.get("Authorization") or "").strip()
        if auth_hdr.lower().startswith("bearer "):
            raw_token = auth_hdr[7:].strip()
        if not raw_token:
            raw_token = str(self.headers.get("X-MCP-Key") or "").strip()
        if not raw_token and bool(cfg.get("allow_query_token", False)):
            qs = urllib.parse.parse_qs(parsed.query)
            q_toks = qs.get("token") or qs.get("access_token") or []
            if q_toks:
                raw_token = str(q_toks[0]).strip()
                via_query = True

        ok, reason, eff_scope, tok_fp = verify_access_token(raw_token, cfg, client_ip, via_query=via_query)
        if not ok:
            newly = self.srv.limiter.record_failure(client_ip)
            self.srv.write_audit(
                "auth_failed" + ("_banned" if newly else ""),
                ip=client_ip,
                detail=reason,
            )
            self._send_json(401, {"error": "Unauthorized", "reason": reason})
            return None

        self.srv.limiter.record_success(client_ip)
        self.srv.total_valid_requests += 1
        self.srv.last_valid_activity_ts = time.monotonic()
        return cfg, sub_route, eff_scope, tok_fp, client_ip, parsed

    def _read_bounded_json(self) -> tuple[Any, str]:
        cl_raw = self.headers.get("Content-Length")
        if cl_raw is None:
            return None, "missing_content_length"
        try:
            length = int(cl_raw)
        except ValueError:
            return None, "invalid_content_length"
        if length < 0:
            return None, "invalid_content_length"
        if length > MAX_BODY_BYTES:
            return None, "payload_too_large"
        raw_bytes = self.rfile.read(length) if length > 0 else b""
        if len(raw_bytes) != length:
            return None, "incomplete_body"
        try:
            return json.loads(raw_bytes.decode("utf-8")), ""
        except Exception:  # noqa: BLE001
            return None, "invalid_json"

    def _stream_sse_loop(self, sess: dict[str, Any], *, initial_frames: list[bytes] | None = None) -> None:
        with self.srv.active_sse_lock:
            if self.srv.active_sse_streams >= MAX_SSE_STREAMS:
                self._send_json(429, {"error": "Too many concurrent SSE streams"})
                return
            self.srv.active_sse_streams += 1

        try:
            # SSE 长连接期间切为非阻塞等待队列心跳，防止读超时误杀空闲 SSE 流
            try:
                self.connection.settimeout(SSE_KEEPALIVE_SECONDS + 10.0)
            except Exception:  # noqa: BLE001
                pass
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-transform")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Mcp-Session-Id", sess["session_id"])
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            if initial_frames:
                for frame in initial_frames:
                    self.wfile.write(frame)
            else:
                self.wfile.write(b": connected\n\n")
            self.wfile.flush()

            q: queue.Queue[Any] = sess["sse_queue"]
            while not self.srv.shutting_down.is_set():
                try:
                    item = q.get(timeout=SSE_KEEPALIVE_SECONDS)
                    if item is None:
                        break
                    payload = json.dumps(item, ensure_ascii=False, separators=(",", ":"))
                    self.wfile.write(f"event: message\ndata: {payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, TimeoutError, OSError):
            pass
        finally:
            with self.srv.active_sse_lock:
                self.srv.active_sse_streams = max(0, self.srv.active_sse_streams - 1)
            self.close_connection = True

    def do_GET(self) -> None:  # noqa: N802
        ctx = self._authenticate_and_route()
        if ctx is None:
            return
        cfg, sub_route, eff_scope, tok_fp, client_ip, parsed = ctx

        if sub_route == "health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "server": ms.SERVER_NAME,
                    "version": ms.SERVER_VERSION,
                    "scope": eff_scope,
                    "active_sessions": self.srv.sessions.count(),
                    "active_bans": self.srv.limiter.active_ban_count(),
                    "started_at": self.srv.started_at_iso,
                },
            )
            return

        if sub_route == "mcp":
            sid = str(self.headers.get("Mcp-Session-Id") or "").strip()
            sess = self.srv.sessions.get_verified(sid, token_fp=tok_fp)
            if sess is None:
                self._send_json(400, {"error": "Valid Mcp-Session-Id header required for GET /mcp SSE stream"})
                return
            self.srv.write_audit("sse_mcp_open", ip=client_ip, token_fp=tok_fp)
            self._stream_sse_loop(sess)
            return

        if sub_route == "sse":
            # Legacy HTTP+SSE (2024-11-05): 创建会话并首帧下发 messages POST 端点（若使用 query token 则自动透传）
            try:
                sess = self.srv.sessions.create(token_fp=tok_fp, scope=eff_scope, transport="legacy_sse")
            except OverflowError as exc:
                self._send_json(429, {"error": str(exc)})
                return
            qs_extra = ""
            if bool(cfg.get("allow_query_token", False)):
                in_qs = urllib.parse.parse_qs(parsed.query)
                if in_qs.get("token"):
                    qs_extra = "&token=" + urllib.parse.quote(str(in_qs["token"][0]), safe="")
            msg_endpoint = f"/{cfg['path_secret']}/messages?session_id={urllib.parse.quote(sess['session_id'], safe='')}{qs_extra}"
            init_frame = f"event: endpoint\ndata: {msg_endpoint}\n\n".encode("utf-8")
            self.srv.write_audit("legacy_sse_open", ip=client_ip, token_fp=tok_fp)
            self._stream_sse_loop(sess, initial_frames=[init_frame])
            return

        self._send_stealth_404()

    def do_DELETE(self) -> None:  # noqa: N802
        ctx = self._authenticate_and_route()
        if ctx is None:
            return
        _cfg, sub_route, _eff_scope, tok_fp, client_ip, _parsed = ctx
        if sub_route != "mcp":
            self._send_stealth_404()
            return
        sid = str(self.headers.get("Mcp-Session-Id") or "").strip()
        if not sid or not self.srv.sessions.delete(sid, token_fp=tok_fp):
            self._send_json(404, {"error": "Session not found"})
            return
        self.srv.write_audit("session_closed", ip=client_ip, token_fp=tok_fp)
        self._send_empty(200)

    def do_POST(self) -> None:  # noqa: N802
        ctx = self._authenticate_and_route()
        if ctx is None:
            return
        _cfg, sub_route, eff_scope, tok_fp, client_ip, parsed = ctx
        if sub_route not in ("mcp", "messages"):
            self._send_stealth_404()
            return

        msg_body, err_code = self._read_bounded_json()
        if err_code == "payload_too_large":
            self._send_json(413, {"error": f"Payload exceeds {MAX_BODY_BYTES} bytes limit"})
            return
        if err_code:
            self._send_json(
                400,
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {err_code}"}},
            )
            return

        items = msg_body if isinstance(msg_body, list) else [msg_body]
        if not items or not all(isinstance(x, dict) for x in items):
            self._send_json(
                400,
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid JSON-RPC payload"}},
            )
            return

        # Legacy HTTP+SSE POST /<path_secret>/messages?session_id=...
        if sub_route == "messages":
            qs = urllib.parse.parse_qs(parsed.query)
            sid = str((qs.get("session_id") or [""])[0]).strip()
            sess = self.srv.sessions.get_verified(sid, token_fp=tok_fp)
            if sess is None:
                self._send_json(403, {"error": "Invalid or unauthorized session_id"})
                return
            is_ro = sess["scope"] == "readonly" or eff_scope == "readonly"
            responses: list[dict[str, Any]] = []
            for item in items:
                m_name = str(item.get("method") or "")
                t_name = str(((item.get("params") or {}) if isinstance(item.get("params"), dict) else {}).get("name") or "")
                self.srv.write_audit("rpc_call", ip=client_ip, token_fp=tok_fp, detail=f"{m_name}:{t_name}".rstrip(":"))
                resp = ms._handle_jsonrpc_message(item, readonly=is_ro)
                if resp is not None:
                    responses.append(resp)
                    try:
                        sess["sse_queue"].put_nowait(resp)
                    except queue.Full:
                        pass
            self._send_empty(202)
            return

        # Modern Streamable HTTP POST /<path_secret>/mcp
        has_init = any(str(x.get("method") or "") == "initialize" for x in items)
        sid_hdr = str(self.headers.get("Mcp-Session-Id") or "").strip()
        sess: dict[str, Any] | None = None

        if has_init:
            try:
                sess = self.srv.sessions.create(token_fp=tok_fp, scope=eff_scope, transport="streamable_http")
            except OverflowError as exc:
                self._send_json(429, {"error": str(exc)})
                return
            active_sid = sess["session_id"]
            is_ro = eff_scope == "readonly"
        else:
            if sid_hdr:
                sess = self.srv.sessions.get_verified(sid_hdr, token_fp=tok_fp)
                if sess is None:
                    self._send_json(404, {"error": "Invalid, expired, or token-mismatched Mcp-Session-Id"})
                    return
                active_sid = sess["session_id"]
                is_ro = sess["scope"] == "readonly" or eff_scope == "readonly"
            else:
                # 兼容无状态单次 JSON-RPC 客户端（未携带 Mcp-Session-Id 直接调 tools/list 或 tools/call）
                active_sid = ""
                is_ro = eff_scope == "readonly"

        responses = []
        for item in items:
            m_name = str(item.get("method") or "")
            t_name = str(((item.get("params") or {}) if isinstance(item.get("params"), dict) else {}).get("name") or "")
            self.srv.write_audit("rpc_call", ip=client_ip, token_fp=tok_fp, detail=f"{m_name}:{t_name}".rstrip(":"))
            resp = ms._handle_jsonrpc_message(item, readonly=is_ro)
            if resp is not None:
                responses.append(resp)

        extra_hdrs = {"Mcp-Session-Id": active_sid} if active_sid else {}

        # 纯 Notification / Response 投递按规范返回 202 Accepted 空体
        if not responses:
            self._send_empty(202, extra_headers=extra_hdrs)
            return

        accept_hdr = str(self.headers.get("Accept") or "").lower()
        wants_sse_only = ("text/event-stream" in accept_hdr) and ("application/json" not in accept_hdr)
        if wants_sse_only:
            # 无缓冲 SSE 流式响应（穿透 Tailscale Funnel HTTPS 443 h2 与 Caddy flush_interval -1）
            chunks = b"".join(
                f"event: message\ndata: {json.dumps(r, ensure_ascii=False, separators=(',', ':'))}\n\n".encode("utf-8")
                for r in responses
            )
            self.send_response(200)
            self._send_security_headers()
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-transform")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Content-Length", str(len(chunks)))
            for k, v in extra_hdrs.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(chunks)
            self.wfile.flush()
            return

        out_payload: Any = responses if isinstance(msg_body, list) else responses[0]
        self._send_json(200, out_payload, extra_headers=extra_hdrs)


# ---------------------------------------------------------------------------
# 守护进程与生命周期控制
# ---------------------------------------------------------------------------

def _read_daemon_pid() -> int:
    p = _pid_file()
    if not p.is_file():
        return 0
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        pid = int(raw.get("pid") or 0) if isinstance(raw, dict) else int(str(raw).strip())
    except Exception:  # noqa: BLE001
        return 0
    return pid if pid > 1 else 0


def _is_mcp_http_pid_alive(pid: int) -> bool:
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
                if not get_exit(handle, ctypes.byref(exit_code)):
                    return False
                return int(exit_code.value) == 259
            finally:
                close_h(handle)
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:
        proc = subprocess.run(
            ["ps", "-p", str(pid), "-o", "command="],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        cmd = (proc.stdout or "").strip()
        return ("mcp-http" in cmd) or ("mcp-serve" in cmd)
    except Exception:  # noqa: BLE001
        return False


def probe_mcp_http_health(cfg: dict[str, Any], *, port_override: int | None = None, timeout: float = 0.6) -> dict[str, Any] | None:
    host = str(cfg.get("host") or DEFAULT_MCP_HTTP_HOST).strip() or DEFAULT_MCP_HTTP_HOST
    connect_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    port = int(port_override if port_override is not None else (cfg.get("port") or DEFAULT_MCP_HTTP_PORT))
    secret = str(cfg.get("path_secret") or "")
    master = str(cfg.get("master_key") or "")
    if not secret or not master or port <= 0:
        return None
    url = f"http://{connect_host}:{port}/{secret}/health"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {master}", "Host": f"127.0.0.1:{port}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None
    return None


def build_endpoint_urls(cfg: dict[str, Any], *, ts_dns: str | None = None) -> dict[str, str]:
    host = str(cfg.get("host") or DEFAULT_MCP_HTTP_HOST)
    port = int(cfg.get("port") or DEFAULT_MCP_HTTP_PORT)
    sec = str(cfg.get("path_secret") or "")
    dns = ts_dns if ts_dns is not None else detect_tailscale_dns_name()
    local_base = f"http://{host}:{port}/{sec}"
    public_base = f"https://{dns}/{sec}" if dns else f"https://<your-device.tailnet.ts.net>/{sec}"
    return {
        "local_mcp": f"{local_base}/mcp",
        "local_sse": f"{local_base}/sse",
        "local_health": f"{local_base}/health",
        "public_mcp": f"{public_base}/mcp",
        "public_sse": f"{public_base}/sse",
        "tailscale_dns": dns,
        "path_prefix": f"/{sec}",
        "local_target": f"http://127.0.0.1:{port}/{sec}",
    }


def render_caddy_snippet(cfg: dict[str, Any]) -> str:
    port = int(cfg.get("port") or _default_mcp_http_port())
    sec = str(cfg.get("path_secret") or "")
    upstream_note = _configured_reverse_proxy_upstream(cfg)
    hdr_note = i18n.tr(f"（与本地反向代理 {upstream_note} 共享入口）") if upstream_note else i18n.tr("（可嵌入任意现有 Caddyfile 站点块）")
    comment_line = i18n.tr(f"# 将此无缓冲路由块加入你的 Caddyfile{hdr_note}")
    return (
        f"{comment_line}\n"
        f"handle /{sec}/* {{\n"
        f"    reverse_proxy 127.0.0.1:{port} {{\n"
        f"        flush_interval -1\n"
        f"        header_up Host {{host}}\n"
        f"        header_up X-Forwarded-For {{remote_host}}\n"
        f"    }}\n"
        f"}}\n"
    )


def render_funnel_commands(cfg: dict[str, Any]) -> dict[str, str]:
    port = int(cfg.get("port") or _default_mcp_http_port())
    sec = str(cfg.get("path_secret") or "")
    upstream = _configured_reverse_proxy_upstream(cfg)
    out = {
        "funnel_path_on": f"tailscale funnel --bg --https=443 --set-path /{sec} http://127.0.0.1:{port}/{sec}",
        "funnel_8443_standalone_on": f"tailscale funnel --bg --https=8443 http://127.0.0.1:{port}",
        "funnel_path_off": f"tailscale funnel --https=443 --set-path /{sec} off",
        "funnel_all_off": "tailscale funnel off",
    }
    if upstream:
        out["funnel_root_upstream_on"] = f"tailscale funnel --bg --https=443 {upstream}"
    return out


def run_foreground_server(
    cfg: dict[str, Any],
    *,
    write_pid: bool = True,
    quiet: bool = False,
    pal: Any = None,
) -> int:
    host = str(cfg.get("host") or DEFAULT_MCP_HTTP_HOST)
    port = int(cfg.get("port") or DEFAULT_MCP_HTTP_PORT)
    idle_min = int(cfg.get("idle_timeout_minutes") or 0)

    def _print_log(msg: str) -> None:
        if not quiet:
            print(msg, file=sys.stderr, flush=True)

    srv = HardenedMcpHttpServer((host, port), HardenedMcpRequestHandler, on_log=_print_log)
    actual_port = int(srv.server_port)
    if actual_port != port:
        cfg = dict(cfg)
        cfg["port"] = actual_port

    if write_pid:
        ga.write_secret_file(
            _pid_file(),
            json.dumps({"pid": os.getpid(), "port": actual_port, "started_at": srv.started_at_iso}) + "\n",
        )

    stop_once = threading.Event()

    def _trigger_shutdown(reason: str) -> None:
        if stop_once.is_set():
            return
        stop_once.set()
        srv.shutting_down.set()
        srv.write_audit("server_stopping", ip="127.0.0.1", detail=reason)
        srv.sessions.close_all()
        threading.Thread(target=srv.shutdown, daemon=True).start()

    def _sig_handler(signum: int, _frame: Any) -> None:
        _trigger_shutdown(f"signal_{signum}")

    signal.signal(signal.SIGTERM, _sig_handler)
    signal.signal(signal.SIGINT, _sig_handler)

    if idle_min > 0:
        idle_sec = idle_min * 60.0

        def _idle_watchdog() -> None:
            while not srv.shutting_down.wait(timeout=10.0):
                if (time.monotonic() - srv.last_valid_activity_ts) >= idle_sec:
                    _trigger_shutdown(f"idle_timeout_{idle_min}m")
                    break

        threading.Thread(target=_idle_watchdog, daemon=True).start()

    urls = build_endpoint_urls(cfg, ts_dns=srv._ts_dns_name)
    srv.write_audit(
        "server_started",
        ip=host,
        detail=f"listen={host}:{actual_port} readonly={cfg.get('read_only')} idle_min={idle_min}",
    )
    if not quiet:
        p = pal or ga.AnsiPalette("auto")
        if host not in ("127.0.0.1", "::1", "localhost"):
            print(p.warn(f"安全警告: 当前监听非回环地址 {host}:{actual_port}，建议仅监听 127.0.0.1 并经 Tailscale Funnel 暴露 HTTPS。"))
        print(p.ok(f"加固型远程 HTTP MCP 网关已启动 ({host}:{actual_port})"))
        print(i18n.tr(f"本地 Streamable HTTP: {p.model(urls['local_mcp'])}"))
        print(i18n.tr(f"公网 Tailscale 端点:  {p.model(urls['public_mcp'])}"))
        idle_disp = idle_min or i18n.tr("关闭")
        print(
            i18n.tr(
                f"安全防线: 192-bit 隐藏路径 | HMAC 限时令牌 | Fail2Ban({FAIL2BAN_MAX_FAILURES}次/{int(FAIL2BAN_BAN_SECONDS//60)}m封禁) | "
                f"Origin 隔离 | 只读={cfg.get('read_only')} | 空闲熔断={idle_disp}m"
            )
        )
        print(p.meta("提示: 在另一终端运行 `agx mcp-http token --ttl 30m` 签发短期云端接入令牌；按 Ctrl+C 停止。"), flush=True)

    try:
        srv.serve_forever(poll_interval=0.5)
    finally:
        srv.shutting_down.set()
        srv.sessions.close_all()
        srv.server_close()
        if write_pid and _read_daemon_pid() == os.getpid():
            try:
                _pid_file().unlink(missing_ok=True)
            except OSError:
                pass
    return 0


# ---------------------------------------------------------------------------
# CLI 子命令实现 (`agx mcp-http ...`)
# ---------------------------------------------------------------------------

def _print_status_card(cfg: dict[str, Any], *, show_secrets: bool, pal: Any) -> None:
    pid = _read_daemon_pid()
    pid_alive = _is_mcp_http_pid_alive(pid)
    health = probe_mcp_http_health(cfg)
    running = bool(health is not None or pid_alive)
    urls = build_endpoint_urls(cfg)
    f_cmds = render_funnel_commands(cfg)

    sec_disp = cfg["path_secret"] if show_secrets else ga.mask_secret(cfg["path_secret"], False)
    key_disp = cfg["master_key"] if show_secrets else ga.mask_secret(cfg["master_key"], False)
    display_urls = urls if show_secrets else {
        k: v.replace(cfg["path_secret"], sec_disp) for k, v in urls.items()
    }

    print(pal.header("agx 加固型远程 HTTP MCP 网关状态"))
    pid_disp = pid or i18n.tr("外部")
    badge = pal.ok(f"运行中 (PID={pid_disp})") if running else pal.warn("未启动")
    ro_disp = i18n.tr("开启") if cfg.get("read_only") else i18n.tr("关闭")
    qt_disp = i18n.tr("仅限短期子令牌") if cfg.get("allow_query_token") else i18n.tr("禁用(仅Header)")
    idle_s = cfg.get("idle_timeout_minutes") or i18n.tr("关闭")
    print(i18n.tr(f"运行状态:     {badge} | 绑定={cfg['host']}:{cfg['port']}"))
    print(i18n.tr(f"安全策略:     只读模式={ro_disp} | URL传参={qt_disp} | 空闲熔断={idle_s} 分钟"))
    print(i18n.tr(f"隐藏路径前缀: /{sec_disp}"))
    print(i18n.tr(f"主 Bearer Key:{key_disp}  (建议仅本机管理用，给云端请用 `agx mcp-http token --ttl 30m` 签发短期令牌)"))
    print(i18n.tr(f"本地 MCP URL: {pal.model(display_urls['local_mcp'])}"))
    print(i18n.tr(f"公网 MCP URL: {pal.model(display_urls['public_mcp'])}"))
    if health:
        print(i18n.tr(f"实时会话/封禁: 活跃会话={health.get('active_sessions', 0)} | 当前封禁IP={health.get('active_bans', 0)}"))
    print(pal.meta("Tailscale Funnel 受控路径挂载（独立子路径映射，不影响本机其他端口服务）:"))
    cmd_Preview = f_cmds["funnel_path_on"] if show_secrets else f_cmds["funnel_path_on"].replace(cfg["path_secret"], sec_disp)
    print(i18n.tr(f"  开启: {cmd_Preview}"))
    print(i18n.tr(f"  关闭: {f_cmds['funnel_all_off']}"))
    if not show_secrets:
        print(pal.meta("（追加 --show-secrets 查看完整隐藏路径与主密钥，或直接运行 `agx mcp-http token` 生成完整云端连接串）"))


def cmd_mcp_http(args: argparse.Namespace) -> int:
    pal = ga.get_palette(args)
    action = getattr(args, "mcp_http_action", None) or "status"

    if action == "init":
        cfg, created = ensure_mcp_http_config(
            host=args.host,
            port=args.port,
            read_only=True if args.read_only else (False if args.read_write else None),
            allow_query_token=True if args.allow_query_token else (False if args.no_query_token else None),
            idle_timeout_minutes=args.idle_timeout,
            allowed_hosts=args.allow_host,
            allowed_origins=args.allow_origin,
        )
        verb = "已初始化" if created else "已更新"
        print(pal.ok(f"{verb}加固型远程 HTTP MCP 配置 ({_cfg_file()}, 权限 0600)"))
        _print_status_card(cfg, show_secrets=bool(args.show_secrets), pal=pal)
        return 0

    if action == "start":
        cfg, _ = ensure_mcp_http_config(
            host=args.host,
            port=args.port,
            read_only=True if args.read_only else (False if args.read_write else None),
            allow_query_token=True if args.allow_query_token else (False if args.no_query_token else None),
            idle_timeout_minutes=args.idle_timeout,
            allowed_hosts=args.allow_host,
            allowed_origins=args.allow_origin,
        )
        existing_pid = _read_daemon_pid()
        if (existing_pid and _is_mcp_http_pid_alive(existing_pid)) or probe_mcp_http_health(cfg) is not None:
            print(pal.warn(f"远程 HTTP MCP 网关已在运行中 ({cfg['host']}:{cfg['port']})。"))
            _print_status_card(cfg, show_secrets=bool(args.show_secrets), pal=pal)
            return 0

        if not args.daemon:
            return run_foreground_server(cfg, write_pid=True, quiet=False, pal=pal)

        cmd = [
            sys.executable,
            str(ga.get_self_entrypoint_path()),
            "mcp-http",
            "start",
            "--host",
            str(cfg["host"]),
            "--port",
            str(cfg["port"]),
            "--idle-timeout",
            str(cfg.get("idle_timeout_minutes", DEFAULT_IDLE_TIMEOUT_MINUTES)),
        ]
        if cfg.get("read_only"):
            cmd.append("--read-only")
        if cfg.get("allow_query_token"):
            cmd.append("--allow-query-token")

        lp = _log_file()
        lp.parent.mkdir(parents=True, exist_ok=True)
        log_fd = os.open(str(lp), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.chmod(lp, 0o600)
        except OSError:
            pass
        if sys.platform == "win32":
            with os.fdopen(log_fd, "ab") as log_fh:
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=log_fh,
                    stderr=log_fh,
                    creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200),
                    close_fds=True,
                    env={**os.environ, "AGX_HOME": str(ga.BASE_DIR)},
                )
        else:
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=log_fd,
                    stderr=log_fd,
                    start_new_session=True,
                    close_fds=True,
                    env={**os.environ, "AGX_HOME": str(ga.BASE_DIR)},
                )
            finally:
                os.close(log_fd)

        deadline = time.monotonic() + 5.0
        ready = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            if probe_mcp_http_health(cfg, timeout=0.3) is not None:
                ready = True
                break
            time.sleep(0.1)
        if not ready:
            tail = lp.read_text(encoding="utf-8", errors="replace")[-500:] if lp.is_file() else ""
            print(pal.error(f"守护进程启动失败: {tail}"), file=sys.stderr)
            return 1
        print(pal.ok(f"加固型远程 HTTP MCP 网关已在后台启动 (PID={proc.pid})"))
        _print_status_card(cfg, show_secrets=bool(args.show_secrets), pal=pal)
        return 0

    if action == "stop":
        pid = _read_daemon_pid()
        if not pid or not _is_mcp_http_pid_alive(pid):
            _pid_file().unlink(missing_ok=True)
            print(pal.warn("当前没有正在运行的后台 HTTP MCP 守护进程。"))
            return 0
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError as exc:
            print(pal.error(f"发送停止信号失败: {exc}"), file=sys.stderr)
            return 1
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and _is_mcp_http_pid_alive(pid):
            time.sleep(0.1)
        _pid_file().unlink(missing_ok=True)
        print(pal.ok(f"已优雅停止后台 HTTP MCP 网关 (PID={pid})。"))
        return 0

    if action == "token":
        cfg, _ = ensure_mcp_http_config()
        ttl_sec = parse_ttl_string(args.ttl)
        scope = "readonly" if (args.scope == "readonly" or cfg.get("read_only")) else "full"
        tok_info = issue_ephemeral_token(cfg, ttl_seconds=ttl_sec, scope=scope, cidr=args.cidr or "")
        urls = build_endpoint_urls(cfg)
        pub_mcp = urls["public_mcp"]
        loc_mcp = urls["local_mcp"]
        query_url = f"{pub_mcp}?token={tok_info['token']}" if cfg.get("allow_query_token") else ""

        if getattr(args, "json", False):
            out = {
                **tok_info,
                "public_mcp_url": pub_mcp,
                "local_mcp_url": loc_mcp,
                "public_mcp_url_with_query_token": query_url,
                "authorization_header": f"Authorization: Bearer {tok_info['token']}",
            }
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0

        print(pal.header("已签发限时受控 MCP 接入令牌（发给云端使用，到期自动失效）"))
        print(i18n.tr(f"令牌 ID (JTI): {pal.meta(tok_info['jti'])}  (可随时用 `agx mcp-http revoke {tok_info['jti']}` 提前吊销)"))
        print(i18n.tr(f"权限范围:      {pal.model(tok_info['scope'])} | 过期时间(UTC): {pal.warn(tok_info['expires_at_utc'])} (TTL={args.ttl})"))
        if tok_info["cidr"]:
            print(i18n.tr(f"绑定来源网段:  {pal.model(tok_info['cidr'])}"))
        print(f"Streamable MCP:{pal.model(pub_mcp)}")
        print(f"Legacy SSE:    {pal.model(urls['public_sse'])}")
        print(f"Bearer Token:  {pal.ok(tok_info['token'])}")
        if query_url:
            print(i18n.tr(f"单 URL 接入串: {pal.model(query_url)}"))
        print(pal.meta("\n云端/远程 curl 连通性实测命令:"))
        print(
            f"curl -sS -X POST '{pub_mcp}' \\\n"
            f"  -H 'Content-Type: application/json' \\\n"
            f"  -H 'Authorization: Bearer {tok_info['token']}' \\\n"
            f"  -d '{{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}}'"
        )
        return 0

    if action == "revoke":
        revoke_token_jti(args.jti)
        print(pal.ok(f"已吊销子令牌 JTI={args.jti}（实时热生效）。"))
        return 0

    if action == "rotate":
        cfg = rotate_mcp_http_secrets(rotate_path=bool(args.rotate_path))
        extra = "及 192-bit 隐藏能力路径前缀" if args.rotate_path else ""
        print(pal.ok(f"已轮换 256-bit 主密钥、HMAC 签发种子{extra}（所有历史子令牌均已立即作废）。"))
        _print_status_card(cfg, show_secrets=True, pal=pal)
        return 0

    if action == "caddy-snippet":
        cfg, _ = ensure_mcp_http_config()
        print(render_caddy_snippet(cfg), end="")
        return 0

    if action == "funnel":
        cfg, _ = ensure_mcp_http_config()
        sub_f = args.funnel_action
        cmds = render_funnel_commands(cfg)
        if sub_f == "cmd":
            print(pal.header("Tailscale Funnel 受控暴露命令（按需执行，平时不用随时 off）"))
            print(i18n.tr(f"# 1. 挂载隐藏 MCP 子路径到 127.0.0.1:{cfg['port']}（与其他本地服务零端口冲突）:"))
            print(cmds["funnel_path_on"])
            if cmds.get("funnel_root_upstream_on"):
                print(i18n.tr(f"\n# 2. 可选：将根路径 / 指向已配置的本地反向代理 ({_configured_reverse_proxy_upstream(cfg)}):"))
                print(cmds["funnel_root_upstream_on"])
                print(i18n.tr("\n# 3. 联调结束后一键关闭全部公网暴露（域名永久保留）:"))
            else:
                print(i18n.tr("\n# 2. 联调结束后一键关闭全部公网暴露（域名永久保留）:"))
            print(cmds["funnel_all_off"])
            return 0
        if sub_f == "status":
            proc = subprocess.run(["tailscale", "funnel", "status"], check=False)
            return proc.returncode
        if sub_f == "on":
            proc = subprocess.run(
                [
                    "tailscale",
                    "funnel",
                    "--bg",
                    f"--https={args.https_port}",
                    "--set-path",
                    f"/{cfg['path_secret']}",
                    f"http://127.0.0.1:{cfg['port']}/{cfg['path_secret']}",
                ],
                check=False,
            )
            return proc.returncode
        if sub_f == "off":
            if args.all:
                proc = subprocess.run(["tailscale", "funnel", "off"], check=False)
            else:
                proc = subprocess.run(
                    ["tailscale", "funnel", f"--https={args.https_port}", "--set-path", f"/{cfg['path_secret']}", "off"],
                    check=False,
                )
            return proc.returncode

    if action == "audit":
        ap = _audit_file()
        if not ap.is_file():
            print(pal.meta("尚无远程 HTTP MCP 审计日志。"))
            return 0
        lines = ap.read_text(encoding="utf-8", errors="replace").splitlines()
        for ln in lines[-max(1, int(args.tail)) :]:
            print(ln)
        return 0

    # status
    cfg, _ = ensure_mcp_http_config()
    _print_status_card(cfg, show_secrets=bool(getattr(args, "show_secrets", False)), pal=pal)
    return 0


def register_mcp_http_subparser(subparsers: Any, add_color_fn: Callable[[argparse.ArgumentParser], None]) -> None:
    p_root = subparsers.add_parser(
        "mcp-http",
        help="管理加固型公网远程 HTTP/SSE MCP 网关（兼容 Tailscale Funnel HTTPS 443 h2 与 Caddy 反代）",
    )
    add_color_fn(p_root)
    p_root.add_argument("--show-secrets", action="store_true", help="显示完整隐藏路径与主密钥")
    sub = p_root.add_subparsers(dest="mcp_http_action", required=False)

    def _add_cfg_flags(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--host", default=None, help=f"监听地址（默认 {DEFAULT_MCP_HTTP_HOST} 仅本地回环）")
        sp.add_argument("--port", type=int, default=None, help=f"监听端口（默认 {_default_mcp_http_port()}，可通过 `agx config set mcp_http.port` 修改）")
        grp_ro = sp.add_mutually_exclusive_group()
        grp_ro.add_argument("--read-only", action="store_true", help="全局强制只读模式（仅暴露只读 MCP 工具）")
        grp_ro.add_argument("--read-write", action="store_true", help="允许通过权限校验的令牌调用异步任务工具")
        grp_q = sp.add_mutually_exclusive_group()
        grp_q.add_argument("--allow-query-token", action="store_true", help="允许短期子令牌通过 ?token= 传参（主密钥仍严禁上 URL）")
        grp_q.add_argument("--no-query-token", action="store_true", help="仅允许 HTTP Header 传递令牌（默认）")
        sp.add_argument("--idle-timeout", type=int, default=None, help="连续无合法请求自动熔断关停分钟数（默认 60，0 为不自动关停）")
        sp.add_argument("--allow-host", action="append", default=None, help="额外允许的 Host 头域名（本机 *.ts.net 自动放行）")
        sp.add_argument("--allow-origin", action="append", default=None, help="允许的浏览器 Origin 白名单（默认全部拦截）")
        sp.add_argument("--show-secrets", action="store_true", help="输出完整隐藏路径与主密钥")
        add_color_fn(sp)

    p_init = sub.add_parser("init", help="初始化或更新 0600 远程 MCP 安全配置")
    _add_cfg_flags(p_init)

    p_start = sub.add_parser("start", help="启动加固型远程 HTTP/SSE MCP 网关（支持 --daemon 后台守护）")
    p_start.add_argument("--daemon", "-d", action="store_true", help="以独立后台守护进程运行")
    _add_cfg_flags(p_start)

    p_stop = sub.add_parser("stop", help="优雅停止后台 HTTP MCP 网关守护进程")
    add_color_fn(p_stop)

    p_status = sub.add_parser("status", help="查看网关运行状态、安全策略、拦截统计与 Tailscale Funnel 接入命令")
    p_status.add_argument("--show-secrets", action="store_true", help="显示完整隐藏路径与主密钥")
    add_color_fn(p_status)

    p_tok = sub.add_parser("token", help="签发发给云端使用的 HMAC-SHA256 限时/限权/限 IP 短期接入令牌")
    p_tok.add_argument("--ttl", default="30m", help="令牌有效期（默认 30m，支持 15m / 2h / 1d / 900s）")
    p_tok.add_argument("--scope", choices=("full", "readonly"), default="full", help="令牌权限范围：readonly(仅只读工具) / full(默认)")
    p_tok.add_argument("--cidr", default="", help="可选：绑定允许调用的云端来源 IP 或 CIDR 网段（如 203.0.113.10/32）")
    p_tok.add_argument("--json", action="store_true", help="以纯 JSON 输出令牌与完整接入 URL")
    add_color_fn(p_tok)

    p_rev = sub.add_parser("revoke", help="按 JTI 立即吊销某个未过期的子令牌")
    p_rev.add_argument("jti", help="子令牌 ID（12 位十六进制 JTI）")
    add_color_fn(p_rev)

    p_rot = sub.add_parser("rotate", help="轮换 256-bit 主密钥与签发种子（所有历史子令牌立即失效）")
    p_rot.add_argument("--rotate-path", action="store_true", help="同时重新生成 192-bit 隐藏能力路径前缀")
    add_color_fn(p_rot)

    p_caddy = sub.add_parser("caddy-snippet", help="输出供本地 Caddyfile 使用的无缓冲反向代理配置块")
    add_color_fn(p_caddy)

    p_fun = sub.add_parser("funnel", help="查看或切换 Tailscale Funnel 对该隐藏 MCP 路径的受控公网映射")
    p_fun.add_argument("funnel_action", nargs="?", choices=("cmd", "status", "on", "off"), default="cmd", help="cmd(打印命令) / status / on / off")
    p_fun.add_argument("--https-port", type=int, choices=(443, 8443, 10000), default=443, help="Tailscale Funnel 公网 HTTPS 端口（默认 443）")
    p_fun.add_argument("--all", action="store_true", help="配合 off 关闭整机全部 Tailscale Funnel 暴露")
    add_color_fn(p_fun)

    p_aud = sub.add_parser("audit", help="查看最近的脱敏远程安全审计日志")
    p_aud.add_argument("--tail", type=int, default=30, help="显示最近行数（默认 30）")
    add_color_fn(p_aud)

    p_root.set_defaults(func=cmd_mcp_http)
