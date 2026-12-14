#!/usr/bin/env python3
"""Multi-account pool configuration, per-account auth loader, and thread-safe cooldown tracker."""

from __future__ import annotations

import fcntl
import json
import os
import re
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

_POOL_MEM_LOCK = threading.RLock()
_POOL_FLOCK_DEPTH = 0
_COOLDOWN_LOCK = threading.RLock()
_COOLDOWNS: dict[str, dict[str, Any]] = {}

_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _resolve_base_dir(base_dir: Path | None = None) -> Path:
    if base_dir is not None:
        return Path(base_dir).expanduser().resolve()
    import agx_cli as ga

    return ga.BASE_DIR


def _atomic_write_secret(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    tmp_name = f".{path.name}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex[:8]}.tmp"
    tmp_path = path.parent / tmp_name
    try:
        fd = os.open(str(tmp_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, path)
        os.chmod(path, 0o600)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


@contextmanager
def _pool_flock(base_dir: Path | None = None) -> Iterator[None]:
    global _POOL_FLOCK_DEPTH
    root = _resolve_base_dir(base_dir)
    lock_path = root / ".accounts.lock"
    with _POOL_MEM_LOCK:
        fd: int | None = None
        if _POOL_FLOCK_DEPTH == 0:
            root.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(root, 0o700)
            except OSError:
                pass
            fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
            try:
                os.chmod(lock_path, 0o600)
            except OSError:
                pass
            fcntl.flock(fd, fcntl.LOCK_EX)
        _POOL_FLOCK_DEPTH += 1
        try:
            yield
        finally:
            _POOL_FLOCK_DEPTH -= 1
            if _POOL_FLOCK_DEPTH == 0 and fd is not None:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                finally:
                    os.close(fd)


def validate_account_name(name: str) -> str:
    clean = str(name or "").strip()
    if not clean or clean in (".", "..") or not _SAFE_NAME_RE.fullmatch(clean):
        raise ValueError(f"Invalid account name {name!r}: use only [A-Za-z0-9._-].")
    return clean


def get_pool_config_path(base_dir: Path | None = None) -> Path:
    return _resolve_base_dir(base_dir) / "accounts.json"


def get_account_dir(name: str, base_dir: Path | None = None) -> Path:
    clean = validate_account_name(name)
    return _resolve_base_dir(base_dir) / "accounts" / clean


def load_pool_config(base_dir: Path | None = None) -> dict[str, Any]:
    root = _resolve_base_dir(base_dir)
    cfg_path = root / "accounts.json"
    with _pool_flock(root):
        if not cfg_path.is_file():
            return {"active": "", "accounts": []}
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"active": "", "accounts": []}
        if not isinstance(raw, dict):
            return {"active": "", "accounts": []}
        active = str(raw.get("active") or "").strip()
        raw_accts = raw.get("accounts")
        accounts: list[dict[str, Any]] = []
        if isinstance(raw_accts, list):
            for item in raw_accts:
                if isinstance(item, dict) and str(item.get("name") or "").strip():
                    accounts.append(dict(item))
        return {"active": active, "accounts": accounts}


def save_pool_config(cfg: dict[str, Any], base_dir: Path | None = None) -> Path:
    root = _resolve_base_dir(base_dir)
    cfg_path = root / "accounts.json"
    clean_accounts: list[dict[str, Any]] = []
    for item in cfg.get("accounts") or []:
        if isinstance(item, dict) and str(item.get("name") or "").strip():
            entry = dict(item)
            entry["name"] = validate_account_name(str(entry["name"]))
            clean_accounts.append(entry)
    payload = {
        "active": str(cfg.get("active") or "").strip(),
        "accounts": clean_accounts,
    }
    with _pool_flock(root):
        _atomic_write_secret(cfg_path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return cfg_path


def load_account_auth(name: str, base_dir: Path | None = None) -> tuple[str, dict[str, Any]]:
    import agx_cli as ga

    acct_dir = get_account_dir(name, base_dir)
    cookie_file = acct_dir / "cookie.txt"
    state_file = acct_dir / "session_state.json"

    cookie_str = ""
    if cookie_file.is_file():
        try:
            cookie_str = ga.parse_cookie_input(cookie_file.read_text(encoding="utf-8"))
        except OSError:
            cookie_str = ""

    state: dict[str, Any] = {}
    if state_file.is_file():
        try:
            loaded = json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                state = loaded
        except (OSError, json.JSONDecodeError):
            state = {}

    state["_account_name"] = validate_account_name(name)
    state["_account_dir"] = str(acct_dir)
    state["_cookie_file"] = str(cookie_file)
    state["_state_file"] = str(state_file)
    return cookie_str, state


def mark_account_cooldown(name: str, reason: str, seconds: int = 300) -> None:
    clean = str(name or "").strip()
    if not clean:
        return
    dur = max(1, int(seconds))
    now_m = time.monotonic()
    with _COOLDOWN_LOCK:
        _COOLDOWNS[clean] = {
            "cooldown_until": now_m + dur,
            "cooldown_until_wall": time.time() + dur,
            "reason": str(reason or ""),
            "seconds": dur,
            "marked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }


def mark_account_healthy(name: str) -> None:
    clean = str(name or "").strip()
    if not clean:
        return
    with _COOLDOWN_LOCK:
        _COOLDOWNS.pop(clean, None)


def clear_all_cooldowns() -> None:
    with _COOLDOWN_LOCK:
        _COOLDOWNS.clear()


def get_cooldown_status() -> dict[str, dict[str, Any]]:
    now_m = time.monotonic()
    out: dict[str, dict[str, Any]] = {}
    with _COOLDOWN_LOCK:
        expired = [k for k, v in _COOLDOWNS.items() if float(v.get("cooldown_until") or 0.0) <= now_m]
        for k in expired:
            _COOLDOWNS.pop(k, None)
        for k, v in _COOLDOWNS.items():
            rem = max(0, int(round(float(v["cooldown_until"]) - now_m)))
            out[k] = {
                "reason": str(v.get("reason") or ""),
                "seconds": int(v.get("seconds") or 0),
                "remaining_seconds": rem,
                "marked_at": str(v.get("marked_at") or ""),
            }
    return out


def iter_candidate_accounts(
    preferred: str | None = None,
    base_dir: Path | None = None,
) -> list[dict[str, Any]]:
    cfg = load_pool_config(base_dir)
    enabled = [
        dict(a)
        for a in cfg.get("accounts") or []
        if isinstance(a, dict) and a.get("enabled", True) and str(a.get("name") or "").strip()
    ]
    if not enabled:
        return []

    pref_name = str(preferred or "").strip()
    active_name = str(cfg.get("active") or "").strip()
    by_name = {a["name"]: a for a in enabled}
    ordered: list[dict[str, Any]] = []
    seen: set[str] = set()
    for cand_name in (pref_name, active_name):
        if cand_name and cand_name in by_name and cand_name not in seen:
            ordered.append(by_name[cand_name])
            seen.add(cand_name)
    for a in enabled:
        if a["name"] not in seen:
            ordered.append(a)
            seen.add(a["name"])

    now_m = time.monotonic()
    with _COOLDOWN_LOCK:
        expired = [k for k, v in _COOLDOWNS.items() if float(v.get("cooldown_until") or 0.0) <= now_m]
        for k in expired:
            _COOLDOWNS.pop(k, None)
        healthy: list[dict[str, Any]] = []
        cooled: list[tuple[float, int, dict[str, Any]]] = []
        for idx, acct in enumerate(ordered):
            cd = _COOLDOWNS.get(acct["name"])
            if cd is None:
                healthy.append(acct)
            else:
                cooled.append((float(cd.get("cooldown_until") or 0.0), idx, acct))

    if healthy:
        return healthy
    cooled.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in cooled]


_MODEL_CATEGORY_ALIASES: dict[str, str] = {
    "ultra": "MODE_CATEGORY_ULTRA",
    "carbon": "MODE_CATEGORY_ULTRA",
    "4-carbon": "MODE_CATEGORY_ULTRA",
    "gemini-4-carbon": "MODE_CATEGORY_ULTRA",
    "gemini-ultra": "MODE_CATEGORY_ULTRA",
    "gemini-deep-think": "MODE_CATEGORY_ULTRA",
    "pro": "MODE_CATEGORY_PRO",
    "neon": "MODE_CATEGORY_PRO",
    "4-neon": "MODE_CATEGORY_PRO",
    "gemini-4-neon": "MODE_CATEGORY_PRO",
    "gemini-pro": "MODE_CATEGORY_PRO",
    "gemini-2.5-pro": "MODE_CATEGORY_PRO",
    "gemini-2.5-pro-preview": "MODE_CATEGORY_PRO",
    "gemini-3-pro": "MODE_CATEGORY_PRO",
    "gemini-3-pro-preview": "MODE_CATEGORY_PRO",
    "thinking": "MODE_CATEGORY_THINKING",
    "gemini-thinking": "MODE_CATEGORY_THINKING",
    "fast-dynamic": "MODE_CATEGORY_FAST_DYNAMIC_THINKING",
    "flash-plus": "MODE_CATEGORY_FLASH_PLUS",
    "gemini-flash-plus": "MODE_CATEGORY_FLASH_PLUS",
    "fast": "MODE_CATEGORY_FAST",
    "hydrogen": "MODE_CATEGORY_FAST",
    "4-hydrogen": "MODE_CATEGORY_FAST",
    "gemini-4-hydrogen": "MODE_CATEGORY_FAST",
    "gemini-flash": "MODE_CATEGORY_FAST",
    "gemini-2.5-flash": "MODE_CATEGORY_FAST",
    "gemini-2.5-flash-preview": "MODE_CATEGORY_FAST",
    "gemini-3-flash": "MODE_CATEGORY_FAST",
    "gemini-3-flash-preview": "MODE_CATEGORY_FAST",
    "flash-lite": "MODE_CATEGORY_FLASH_LITE",
    "gemini-flash-lite": "MODE_CATEGORY_FLASH_LITE",
    "gemini-2.5-flash-lite": "MODE_CATEGORY_FLASH_LITE",
}

_EFFORT_SUFFIXES = (
    "-deep-think",
    "-xhigh",
    "-max",
    "-extended",
    "-high",
    "-medium",
    "-minimal",
    "-standard",
    "-low",
)


def account_supports_model(state: dict[str, Any], raw_model: str) -> bool:
    avail = state.get("available_models")
    if not isinstance(avail, list) or not avail:
        return True
    cleaned = str(raw_model or "").strip()
    if "/models/" in cleaned:
        cleaned = cleaned.rsplit("/models/", 1)[1]
    elif cleaned.startswith("models/"):
        cleaned = cleaned[len("models/") :]
    low = re.sub(r"[\s_]+", "-", cleaned.lower()).strip("-")
    if not low or low in ("auto", "auto-best", "best", "gemini-auto"):
        return True
    for suf in _EFFORT_SUFFIXES:
        if low.endswith(suf) and len(low) > len(suf):
            low = low[: len(low) - len(suf)]
            break
    if low in ("auto", "auto-best", "best", "gemini-auto"):
        return True

    target_cat = _MODEL_CATEGORY_ALIASES.get(low)
    if not target_cat and low.startswith("gemini-"):
        target_cat = _MODEL_CATEGORY_ALIASES.get(low.removeprefix("gemini-"))
    if target_cat:
        return any(
            isinstance(m, dict) and str(m.get("mode_category") or "").strip() == target_cat
            for m in avail
        )

    for m in avail:
        if not isinstance(m, dict):
            continue
        mid = str(m.get("id") or "").strip().lower()
        title_slug = re.sub(r"[^a-z0-9]+", "-", str(m.get("title") or "").strip().lower()).strip("-")
        if low == mid or (title_slug and low in (title_slug, f"gemini-{title_slug}")):
            return True
    return True


def filter_candidates_for_model(
    candidates: list[dict[str, Any]],
    raw_model: str,
    base_dir: Path | None = None,
) -> list[dict[str, Any]]:
    if not candidates or not str(raw_model or "").strip():
        return candidates
    capable: list[dict[str, Any]] = []
    for cand in candidates:
        _, st = load_account_auth(str(cand["name"]), base_dir=base_dir)
        if account_supports_model(st, raw_model):
            capable.append(cand)
    return capable if capable else candidates


def merge_pool_available_models(
    base_state: dict[str, Any],
    base_dir: Path | None = None,
) -> dict[str, Any]:
    cfg = load_pool_config(base_dir)
    enabled = [
        a for a in (cfg.get("accounts") or [])
        if isinstance(a, dict) and a.get("enabled", True) and str(a.get("name") or "").strip()
    ]
    if not enabled:
        return base_state

    active_name = str(cfg.get("active") or "").strip()
    ordered = sorted(enabled, key=lambda a: (0 if a["name"] == active_name else 1))
    merged: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    any_logged_in = bool(base_state.get("logged_in"))

    def _ingest(st: dict[str, Any]) -> None:
        nonlocal any_logged_in
        if st.get("logged_in"):
            any_logged_in = True
        for rec in st.get("available_models") or []:
            if not isinstance(rec, dict):
                continue
            key = (str(rec.get("id") or "").strip(), str(rec.get("mode_category") or "").strip())
            if key not in seen:
                seen.add(key)
                merged.append(dict(rec))

    for acct in ordered:
        _, st = load_account_auth(str(acct["name"]), base_dir=base_dir)
        _ingest(st)
    _ingest(base_state)

    out = dict(base_state)
    if merged:
        out["available_models"] = merged
    if any_logged_in:
        out["logged_in"] = True
    return out


def is_failover_error(http_code: int) -> tuple[bool, int]:
    code = int(http_code)
    if code == 429:
        return True, 300
    if code in (401, 403):
        return True, 120
    if code in (502, 503, 504):
        return True, 60
    return False, 0


def classify_upstream_result(result: dict[str, Any]) -> tuple[int, str]:
    import agx_cli as ga

    if result.get("timed_out"):
        return 504, "Upstream Gemini Agent request timed out."
    if result.get("cancelled"):
        return 499, "Request was cancelled by client."

    summary = result.get("summary") or {}
    errors = summary.get("errors") or []
    if errors:
        first = errors[0] if isinstance(errors[0], dict) else {"message": str(errors[0])}
        code_str = ga.format_error_code(first)
        msg = str(first.get("message") or json.dumps(first, ensure_ascii=False))
        if code_str in ("1061", "7", "16", "401", "UNAUTHENTICATED"):
            return 401, f"BG3 error {code_str}: {msg}"
        if code_str in ("403", "PERMISSION_DENIED"):
            return 403, f"BG3 error {code_str}: {msg}"
        if code_str in ("429", "8", "1030", "1037", "1087", "RESOURCE_EXHAUSTED"):
            return 429, f"BG3 error {code_str}: {msg}"
        return 502, f"BG3 error {code_str}: {msg}"

    http_status = str(result.get("http_status") or "").strip()
    if http_status == "401":
        return 401, "Upstream HTTP 401"
    if http_status == "403":
        return 403, "Upstream HTTP 403"
    if http_status == "429":
        return 429, "Upstream HTTP 429"
    if http_status == "400":
        return 400, "Upstream HTTP 400"
    detail = str(result.get("stderr_text") or result.get("raw_preview") or "").strip()[:200]
    return 502, detail or f"Upstream HTTP {http_status or 'unknown'}"
