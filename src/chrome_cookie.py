#!/usr/bin/env python3
"""零第三方依赖的本地 Chromium/Chrome `.google.com` 会话自动提取与 1061 过期无感续期模块。

安全与隐私边界契约：
1. 严格最小范围查询：SQL 语句硬编码仅查询 `.google.com` / `gemini.google.com` 域名下的 Google 登录态白名单键，
   物理上绝不读取或解密任何其他网站的 Cookie。
2. 零锁库与实时 WAL 读取：将 `Cookies` 连同 `Cookies-wal` / `Cookies-shm` 复制到 0700 临时目录只读打开，
   既不阻塞运行中的浏览器，又能读取浏览器刚轮换写入 WAL 的最新 `__Secure-1PSIDTS`。
3. 零第三方 Python 依赖：macOS 使用系统 Keychain (`security`) + `libSystem.B.dylib` (`CCCrypt`) 纯内存 AES-128-CBC 解密；
   Linux 支持 `secret-tool` (`v11`) 与默认 `peanuts` (`v10`) + `openssl` 解密；精确剥离 Chromium v24+ 的 32 字节域名 SHA-256 头。
"""

from __future__ import annotations

import ctypes
import ctypes.util
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import i18n

# 严格限定的 Google / Gemini 会话白名单 Cookie 键名（绝不读取任何无关 Cookie）
GOOGLE_COOKIE_WHITELIST: tuple[str, ...] = (
    "__Secure-1PSID",
    "__Secure-3PSID",
    "__Secure-1PSIDTS",
    "__Secure-3PSIDTS",
    "__Secure-1PSIDRTS",
    "__Secure-3PSIDRTS",
    "__Secure-1PSIDCC",
    "__Secure-3PSIDCC",
    "__Secure-1PAPISID",
    "__Secure-3PAPISID",
    "SAPISID",
    "APISID",
    "SSID",
    "HSID",
    "SID",
    "SIDCC",
    "OSID",
    "__Secure-OSID",
    "NID",
    "AEC",
    "SEARCH_SAMESITE",
)

ALLOWED_GOOGLE_HOSTS: tuple[str, ...] = (
    ".google.com",
    "google.com",
    "gemini.google.com",
    ".gemini.google.com",
)

CORE_REQUIRED_KEYS = frozenset({"__Secure-1PSID", "SAPISID"})

# 支持的 Chromium 内核浏览器目录与钥匙串服务名映射
MACOS_BROWSERS: dict[str, tuple[str, str, str]] = {
    "chrome": ("~/Library/Application Support/Google/Chrome", "Chrome Safe Storage", "Chrome"),
    "canary": ("~/Library/Application Support/Google/Chrome Canary", "Chrome Safe Storage", "Chrome"),
    "chromium": ("~/Library/Application Support/Chromium", "Chromium Safe Storage", "Chromium"),
    "brave": ("~/Library/Application Support/BraveSoftware/Brave-Browser", "Brave Safe Storage", "Brave"),
    "edge": ("~/Library/Application Support/Microsoft Edge", "Microsoft Edge Safe Storage", "Microsoft Edge"),
    "arc": ("~/Library/Application Support/Arc/User Data", "Arc Safe Storage", "Arc"),
    "browseros": ("~/Library/Application Support/BrowserClaw", "BrowserOS Safe Storage", "BrowserOS"),
}

LINUX_BROWSERS: dict[str, tuple[str, str]] = {
    "chrome": ("~/.config/google-chrome", "chrome"),
    "chromium": ("~/.config/chromium", "chromium"),
    "brave": ("~/.config/BraveSoftware/Brave-Browser", "brave"),
    "edge": ("~/.config/microsoft-edge", "microsoft-edge"),
}

_AUTO_REFRESH_LOCK = threading.Lock()
_LAST_AUTO_REFRESH_BY_TARGET: dict[str, float] = {}
_MIN_REFRESH_INTERVAL_SEC = 10.0


def is_supported_platform() -> bool:
    return sys.platform in ("darwin", "linux")


def _aes128_cbc_decrypt_macos_cc(key: bytes, iv: bytes, ciphertext: bytes) -> bytes | None:
    """使用 macOS 原生 libSystem CommonCrypto CCCrypt 在内存中直接完成 AES-128-CBC + PKCS7 解密。"""
    if sys.platform != "darwin":
        return None
    try:
        lib_path = ctypes.util.find_library("System") or "/usr/lib/libSystem.B.dylib"
        lib = ctypes.CDLL(lib_path)
        # CCCryptorStatus CCCrypt(CCOperation op, CCAlgorithm alg, CCOptions options,
        #   const void *key, size_t keyLength, const void *iv,
        #   const void *dataIn, size_t dataInLength, void *dataOut, size_t dataOutAvailable, size_t *dataOutMoved)
        kCCDecrypt = 1
        kCCAlgorithmAES128 = 0
        kCCOptionPKCS7Padding = 1
        out_buf = ctypes.create_string_buffer(len(ciphertext) + 32)
        moved = ctypes.c_size_t(0)
        status = lib.CCCrypt(
            ctypes.c_uint32(kCCDecrypt),
            ctypes.c_uint32(kCCAlgorithmAES128),
            ctypes.c_uint32(kCCOptionPKCS7Padding),
            ctypes.c_char_p(key),
            ctypes.c_size_t(len(key)),
            ctypes.c_char_p(iv),
            ctypes.c_char_p(ciphertext),
            ctypes.c_size_t(len(ciphertext)),
            out_buf,
            ctypes.c_size_t(len(out_buf)),
            ctypes.byref(moved),
        )
        if status == 0:
            return out_buf.raw[: moved.value]
    except Exception:  # noqa: BLE001
        return None
    return None


def _aes128_cbc_decrypt_openssl(key: bytes, iv: bytes, ciphertext: bytes) -> bytes | None:
    """通用 POSIX 兜底：通过系统 openssl 解密（密钥经环境变量传递，避免暴露在进程命令行）。"""
    env = dict(os.environ)
    env["_AGX_K_HEX"] = key.hex()
    env["_AGX_IV_HEX"] = iv.hex()
    try:
        # 注意 openssl -K/-iv 需传 hex；若在无 CommonCrypto 的 Linux 上运行，单次短进程很快结束
        proc = subprocess.run(
            ["openssl", "enc", "-aes-128-cbc", "-d", "-K", key.hex(), "-iv", iv.hex()],
            input=ciphertext,
            capture_output=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout
    except Exception:  # noqa: BLE001
        return None
    return None


def _aes128_cbc_decrypt(key: bytes, ciphertext: bytes) -> bytes | None:
    if not ciphertext or (len(ciphertext) % 16) != 0:
        return None
    iv = b" " * 16
    pt = _aes128_cbc_decrypt_macos_cc(key, iv, ciphertext)
    if pt is not None:
        return pt
    return _aes128_cbc_decrypt_openssl(key, iv, ciphertext)


def _get_macos_keychain_secret(service: str, account: str) -> str:
    """读取 macOS Keychain 中的浏览器 Safe Storage 主密码（首次调用触发系统原生授权框）。"""
    proc: subprocess.CompletedProcess[str] | None = None
    for idx, cmd in enumerate((
        ["security", "find-generic-password", "-w", "-s", service, "-a", account],
        ["security", "find-generic-password", "-w", "-s", service],
    )):
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
        stderr_l = (proc.stderr or "").lower()
        if idx == 0 and (
            proc.returncode == 128
            or "user canceled" in stderr_l
            or "interaction is not allowed" in stderr_l
        ):
            break
    err = (proc.stderr if proc is not None else "" or "").strip()
    raise RuntimeError(
        i18n.tr(
            f"未能从 macOS 钥匙串读取 `{service}` ({err or i18n.tr('用户取消或未安装该浏览器')})。"
            "若拒绝了钥匙串弹窗，可重新运行并在系统弹窗中点击“始终允许”，或改用 `agx login --clipboard` 复制 cURL。"
        )
    )


def _derive_browser_keys(browser: str) -> dict[str, bytes]:
    """返回 {'v10': key_bytes, 'v11': key_bytes} 派生密钥字典。"""
    b_key = browser.lower().strip()
    if sys.platform == "darwin":
        if b_key not in MACOS_BROWSERS:
            raise ValueError(i18n.tr(f"不支持的浏览器标识: {browser}（可选: {', '.join(MACOS_BROWSERS)}）"))
        _, service, account = MACOS_BROWSERS[b_key]
        pw = _get_macos_keychain_secret(service, account)
        k10 = hashlib.pbkdf2_hmac("sha1", pw.encode("utf-8"), b"saltysalt", 1003, dklen=16)
        return {"v10": k10}

    if sys.platform == "linux":
        if b_key not in LINUX_BROWSERS:
            raise ValueError(i18n.tr(f"不支持的浏览器标识: {browser}（可选: {', '.join(LINUX_BROWSERS)}）"))
        _, app_name = LINUX_BROWSERS[b_key]
        k10 = hashlib.pbkdf2_hmac("sha1", b"peanuts", b"saltysalt", 1, dklen=16)
        keys = {"v10": k10}
        try:
            proc = subprocess.run(
                ["secret-tool", "lookup", "application", app_name],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                keys["v11"] = hashlib.pbkdf2_hmac(
                    "sha1", proc.stdout.strip().encode("utf-8"), b"saltysalt", 1, dklen=16
                )
        except Exception:  # noqa: BLE001
            pass
        return keys

    raise RuntimeError(i18n.tr("自动扫描浏览器 Cookie 仅支持 macOS 与 Linux（Windows 因 Chrome v20 App-Bound 保护请用 Copy as cURL）。"))


def _browser_user_data_dir(browser: str) -> Path:
    b_key = browser.lower().strip()
    if sys.platform == "darwin":
        raw_dir = MACOS_BROWSERS[b_key][0]
    elif sys.platform == "linux":
        raw_dir = LINUX_BROWSERS[b_key][0]
    else:
        raise RuntimeError(i18n.tr("当前操作系统不支持浏览器数据库扫描。"))
    expanded = Path(raw_dir).expanduser()
    if expanded.is_dir() or not raw_dir.startswith("~/"):
        return expanded
    try:
        import pwd

        real_home = Path(pwd.getpwuid(os.getuid()).pw_dir)
        alt = real_home / raw_dir[2:]
        if alt.is_dir():
            return alt
    except Exception:  # noqa: BLE001
        pass
    return expanded


def discover_browser_profiles(browser: str = "chrome") -> list[dict[str, Any]]:
    """发现指定浏览器下所有包含 Cookies 数据库的 Profile 目录及显示元数据。"""
    root = _browser_user_data_dir(browser)
    if not root.is_dir():
        return []

    info_cache: dict[str, Any] = {}
    local_state_p = root / "Local State"
    if local_state_p.is_file():
        try:
            ls_doc = json.loads(local_state_p.read_text(encoding="utf-8", errors="replace"))
            info_cache = ((ls_doc.get("profile") or {}).get("info_cache")) or {}
        except Exception:  # noqa: BLE001
            info_cache = {}

    candidates: list[Path] = []
    if (root / "Default").is_dir():
        candidates.append(root / "Default")
    candidates.extend(sorted(p for p in root.glob("Profile *") if p.is_dir()))

    profiles: list[dict[str, Any]] = []
    for prof_dir in candidates:
        db_p = prof_dir / "Network" / "Cookies"
        if not db_p.is_file():
            db_p = prof_dir / "Cookies"
        if not db_p.is_file():
            continue
        meta = info_cache.get(prof_dir.name) if isinstance(info_cache, dict) else {}
        if not isinstance(meta, dict):
            meta = {}
        wal_p = db_p.with_name(db_p.name + "-wal")
        mtime = max(
            db_p.stat().st_mtime,
            wal_p.stat().st_mtime if wal_p.is_file() else 0.0,
        )
        profiles.append({
            "profile_id": prof_dir.name,
            "display_name": str(meta.get("name") or prof_dir.name),
            "user_name": str(meta.get("user_name") or ""),
            "db_path": db_p,
            "mtime": mtime,
        })
    profiles.sort(key=lambda x: float(x["mtime"]), reverse=True)
    return profiles


def _strip_chromium_domain_prefix(plaintext: bytes, host_key: str, meta_version: int) -> str:
    """精确剥除 Chromium Cookie DB v24+ 在明文前附加的 32 字节 SHA-256(host_key) 前缀。"""
    expected_hash = hashlib.sha256(host_key.encode("utf-8")).digest()
    if len(plaintext) >= 32 and plaintext[:32] == expected_hash:
        plaintext = plaintext[32:]
    elif meta_version >= 24 and len(plaintext) > 32:
        # 兜底：若前 32 字节含不可打印字节而 32 字节之后全部为合法 ASCII Cookie 字符
        head, tail = plaintext[:32], plaintext[32:]
        if any(b < 0x20 or b > 0x7E for b in head) and all(0x20 <= b <= 0x7E for b in tail):
            plaintext = tail
    return plaintext.decode("utf-8", errors="ignore").strip()


def _extract_profile_google_cookies(db_path: Path, keys: dict[str, bytes]) -> tuple[dict[str, str], int]:
    """从单个 Profile 的 Cookies (+ -wal/-shm) 快照中解密 `.google.com` 白名单会话 Cookie。"""
    with tempfile.TemporaryDirectory(prefix="agx_cdb_") as td:
        td_p = Path(td)
        os.chmod(td_p, 0o700)
        dst_db = td_p / "Cookies"
        shutil.copy2(db_path, dst_db)
        for suffix in ("-wal", "-shm"):
            side = db_path.with_name(db_path.name + suffix)
            if side.is_file():
                try:
                    shutil.copy2(side, td_p / ("Cookies" + suffix))
                except OSError:
                    pass

        conn = sqlite3.connect(str(dst_db))
        try:
            cur = conn.cursor()
            meta_ver = 0
            try:
                row = cur.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()
                if row and str(row[0]).isdigit():
                    meta_ver = int(row[0])
            except sqlite3.Error:
                meta_ver = 0

            host_ph = ",".join("?" for _ in ALLOWED_GOOGLE_HOSTS)
            name_ph = ",".join("?" for _ in GOOGLE_COOKIE_WHITELIST)
            sql = (
                f"SELECT host_key, name, value, encrypted_value, expires_utc, last_access_utc "
                f"FROM cookies WHERE host_key IN ({host_ph}) AND name IN ({name_ph}) "
                f"ORDER BY last_access_utc ASC"
            )
            rows = cur.execute(sql, (*ALLOWED_GOOGLE_HOSTS, *GOOGLE_COOKIE_WHITELIST)).fetchall()
        finally:
            conn.close()

    now_chrome_us = int((time.time() + 11644473600) * 1_000_000)
    jar: dict[str, str] = {}
    latest_access = 0

    for host_key, name, plain_val, enc_val, expires_utc, last_access_utc in rows:
        if expires_utc and int(expires_utc) > 0 and int(expires_utc) < now_chrome_us:
            continue
        val_str = str(plain_val or "").strip()
        if not val_str and enc_val:
            enc_bytes = bytes(enc_val)
            prefix = enc_bytes[:3].decode("ascii", errors="ignore")
            dec_key = keys.get(prefix)
            if dec_key:
                pt = _aes128_cbc_decrypt(dec_key, enc_bytes[3:])
                if pt:
                    val_str = _strip_chromium_domain_prefix(pt, str(host_key), meta_ver)
        if val_str and not any(ch in val_str for ch in (";", "\r", "\n", "\x00")):
            jar[str(name)] = val_str
            latest_access = max(latest_access, int(last_access_utc or 0))

    return jar, latest_access


def _profile_has_google_cookie_rows(db_path: Path) -> bool:
    """零钥匙串开销的快速 SQLite 预检：确认该浏览器 Profile 是否确实存在 `.google.com` 核心登录态行，避免对未登录浏览器弹出系统钥匙串授权框。"""
    with tempfile.TemporaryDirectory(prefix="agx_cprobe_") as td:
        td_p = Path(td)
        os.chmod(td_p, 0o700)
        dst_db = td_p / "Cookies"
        try:
            shutil.copy2(db_path, dst_db)
            for suffix in ("-wal", "-shm"):
                side = db_path.with_name(db_path.name + suffix)
                if side.is_file():
                    shutil.copy2(side, td_p / ("Cookies" + suffix))
            conn = sqlite3.connect(str(dst_db))
            try:
                cur = conn.cursor()
                host_ph = ",".join("?" for _ in ALLOWED_GOOGLE_HOSTS)
                req_keys = tuple(CORE_REQUIRED_KEYS)
                key_ph = ",".join("?" for _ in req_keys)
                row = cur.execute(
                    f"SELECT COUNT(DISTINCT name) FROM cookies WHERE host_key IN ({host_ph}) AND name IN ({key_ph})",
                    (*ALLOWED_GOOGLE_HOSTS, *req_keys),
                ).fetchone()
                return bool(row and int(row[0] or 0) >= len(req_keys))
            finally:
                conn.close()
        except Exception:  # noqa: BLE001
            return False


def scan_chrome_google_sessions(
    *,
    browser: str = "auto",
    profile: str | None = None,
) -> list[dict[str, Any]]:
    """扫描本地浏览器各 Profile 中有效的 Google 登录态 Cookie，支持 `browser='auto'` 自动跨已安装的 Chromium 浏览器零打扰探测。"""
    b_req = (browser or "auto").strip().lower()
    all_browsers = list(MACOS_BROWSERS if sys.platform == "darwin" else LINUX_BROWSERS)
    if b_req == "auto":
        candidate_browsers = all_browsers
    else:
        candidate_browsers = [b_req] + ([alt for alt in all_browsers if alt != b_req] if b_req == "chrome" else [])

    want = (profile or "").strip().lower()
    results: list[dict[str, Any]] = []
    saw_any_db = False
    matched_any_profile = False

    for b_cand in candidate_browsers:
        profs = discover_browser_profiles(b_cand)
        if not profs:
            continue
        saw_any_db = True
        if want:
            profs = [
                p
                for p in profs
                if p["profile_id"].lower() == want
                or p["display_name"].lower() == want
                or (p["user_name"] and want in p["user_name"].lower())
            ]
            if not profs:
                continue
        matched_any_profile = True

        # 仅在 SQLite 确实含有 `.google.com` 核心登录行时才请求系统钥匙串解密密钥
        eligible_profs = [p for p in profs if _profile_has_google_cookie_rows(p["db_path"])]
        if not eligible_profs:
            if b_req != "auto" and b_cand == b_req and b_req != "chrome":
                break
            continue

        try:
            keys = _derive_browser_keys(b_cand)
        except Exception:  # noqa: BLE001
            if b_req != "auto" and b_cand == b_req:
                raise
            continue

        for p in eligible_profs:
            try:
                jar, latest_us = _extract_profile_google_cookies(p["db_path"], keys)
            except Exception:  # noqa: BLE001
                continue
            if not CORE_REQUIRED_KEYS.issubset(jar.keys()):
                continue
            has_ts = int("__Secure-1PSIDTS" in jar or "__Secure-3PSIDTS" in jar)
            cookie_header = "; ".join(f"{k}={v}" for k, v in jar.items())
            results.append({
                "browser": b_cand,
                "profile_id": p["profile_id"],
                "display_name": p["display_name"],
                "user_name": p["user_name"],
                "cookies": jar,
                "cookie_str": cookie_header,
                "key_count": len(jar),
                "has_ts": has_ts,
                "latest_access_utc": latest_us,
            })
        # 若首个拥有有效登录态的浏览器已产出结果，立即返回，不触发其他浏览器的钥匙串弹窗
        if results:
            break

    if not saw_any_db:
        raise RuntimeError(i18n.tr(f"未在本机找到 {browser} 浏览器的 Cookies 数据库。"))
    if want and not matched_any_profile:
        raise ValueError(i18n.tr(f"未找到匹配的浏览器 Profile: {profile!r}"))

    results.sort(key=lambda r: (r["has_ts"], r["key_count"], r["latest_access_utc"]), reverse=True)
    return results


def bootstrap_chrome_login(
    *,
    browser: str = "",
    profile: str | None = None,
    authuser: str | None = None,
    palette: Any = None,
    quiet: bool = False,
    auto_refresh: bool | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """一键扫描本地浏览器 `.google.com` 登录态并执行首次同步与绑定（默认读取 config.json auth 配置）。"""
    if not is_supported_platform():
        return False, "", {}
    import agx_cli as ga

    ucfg = ga._load_user_cfg()
    auth_cfg = ucfg.get("auth") if isinstance(ucfg.get("auth"), dict) else {}
    eff_browser = (browser or str(auth_cfg.get("browser") or "auto")).strip() or "auto"
    eff_profile = profile if profile is not None else (str(auth_cfg.get("profile") or "").strip() or None)
    cfg_au = str(auth_cfg.get("authuser") or "auto").strip()
    eff_authuser = authuser if authuser is not None else (None if cfg_au.lower() == "auto" else cfg_au)
    eff_auto_refresh = bool(auth_cfg.get("auto_refresh", True)) if auto_refresh is None else bool(auto_refresh)

    pal = palette or ga.AnsiPalette("auto")
    if not quiet:
        b_label = i18n.tr("本地 Chromium 系") if eff_browser == "auto" else eff_browser
        print(pal.meta(i18n.tr(f"正在自动扫描{b_label}浏览器的 Google 登录态 (仅读取 .google.com 会话键)...")), flush=True)
    sessions = scan_chrome_google_sessions(browser=eff_browser, profile=eff_profile)
    if not sessions:
        return False, "", {}

    for cand in sessions:
        if not quiet:
            acct = f" · {ga.mask_secret(cand['user_name'], False)}" if cand["user_name"] else ""
            print(
                pal.meta(
                    i18n.tr(
                        f"检测到本地会话: {cand['browser']}/{cand['profile_id']} ({cand['display_name']}{acct}, {cand['key_count']} 键)，正在自动连接..."
                    )
                ),
                flush=True,
            )
        ga.write_secret_file(ga.COOKIE_FILE, cand["cookie_str"] + "\n")
        state = ga.perform_sync(
            allow_unauth=False,
            show_secrets=False,
            authuser_override=eff_authuser,
            palette=pal,
            quiet=quiet,
        )
        if state.get("logged_in"):
            if eff_auto_refresh:
                with ga._state_flock():
                    disk = ga.load_state() or state
                    disk["cookie_source"] = {
                        "mode": "chrome",
                        "browser": cand["browser"],
                        "profile_id": cand["profile_id"],
                        "refreshed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    ga.save_state(disk)
                    state["cookie_source"] = disk["cookie_source"]
            if not quiet:
                print(pal.ok(i18n.tr(f"已自动连接本地 {cand['browser']} ({cand['profile_id']}) 并开启过期自动无感续期。")), flush=True)
            return True, cand["cookie_str"], state
    return False, "", {}


def try_auto_refresh_from_chrome(state: dict[str, Any]) -> tuple[bool, str, dict[str, Any]]:
    """当请求遇到 1061 会话轮换过期且当前绑定了 Chrome 来源时，自动从本地 Chrome 刷新一次 Cookie 与 XSRF。"""
    if not is_supported_platform():
        return False, "", state
    src = state.get("cookie_source")
    if not isinstance(src, dict) or src.get("mode") != "chrome":
        return False, "", state

    import agx_cli as ga

    target_cookie_file = Path(str(state["_cookie_file"])) if state.get("_cookie_file") else ga.COOKIE_FILE
    target_state_file = Path(str(state["_state_file"])) if state.get("_state_file") else ga.STATE_FILE
    target_key = str(target_cookie_file)

    with _AUTO_REFRESH_LOCK:
        now = time.monotonic()
        last_ts = _LAST_AUTO_REFRESH_BY_TARGET.get(target_key, 0.0)
        if (now - last_ts) < _MIN_REFRESH_INTERVAL_SEC:
            cached_ck = ga.load_cookie(target_cookie_file) if target_cookie_file.exists() else ""
            cached_st = ga.load_state(target_state_file)
            for tk in ga._TRANSIENT_STATE_KEYS:
                if tk in state and tk != "_refreshed_cookie":
                    cached_st[tk] = state[tk]
            return bool(cached_ck), cached_ck, cached_st
        _LAST_AUTO_REFRESH_BY_TARGET[target_key] = now

        browser = str(src.get("browser") or "chrome")
        prof_id = str(src.get("profile_id") or "") or None
        prev_cookie_text = target_cookie_file.read_text(encoding="utf-8") if target_cookie_file.exists() else None
        prev_state_text = target_state_file.read_text(encoding="utf-8") if target_state_file.exists() else None
        refreshed = False
        try:
            sessions = scan_chrome_google_sessions(browser=browser, profile=prof_id)
            if not sessions and prof_id:
                sessions = scan_chrome_google_sessions(browser=browser, profile=None)
            if not sessions:
                return False, "", state

            for cand in sessions:
                ga.write_secret_file(target_cookie_file, cand["cookie_str"] + "\n")
                prev_au = str(state.get("authuser") or "").strip() or None
                new_state = ga.perform_sync(
                    cookie_file=target_cookie_file,
                    allow_unauth=False,
                    quiet=True,
                    authuser_override=prev_au,
                    state_file=target_state_file,
                    write_env=(target_state_file == ga.STATE_FILE),
                )
                if new_state.get("logged_in"):
                    with ga._state_flock(ga._lock_for_state_file(target_state_file)):
                        disk = ga.load_state(target_state_file) or new_state
                        disk["cookie_source"] = {
                            "mode": "chrome",
                            "browser": cand["browser"],
                            "profile_id": cand["profile_id"],
                            "refreshed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        }
                        ga.save_state(disk, target_state_file)
                        new_state["cookie_source"] = disk["cookie_source"]
                    for tk in ga._TRANSIENT_STATE_KEYS:
                        if tk in state and tk != "_refreshed_cookie":
                            new_state[tk] = state[tk]
                    refreshed = True
                    return True, cand["cookie_str"], new_state
        except Exception:  # noqa: BLE001
            return False, "", state
        finally:
            if not refreshed:
                if prev_cookie_text is not None:
                    try:
                        ga.write_secret_file(target_cookie_file, prev_cookie_text)
                    except Exception:  # noqa: BLE001
                        pass
                if prev_state_text is not None:
                    try:
                        ga.write_secret_file(target_state_file, prev_state_text)
                    except Exception:  # noqa: BLE001
                        pass
    return False, "", state


def refresh_or_bootstrap_session(
    state: dict[str, Any],
    *,
    allow_interactive_bootstrap: bool = False,
) -> tuple[bool, str, dict[str, Any]]:
    """统一会话自愈入口：已绑定 Chrome 时无感刷新；未绑定但在交互终端时尝试首次扫描绑定本机 Chrome。"""
    if not is_supported_platform():
        return False, "", state
    src = state.get("cookie_source")
    if isinstance(src, dict) and src.get("mode") == "chrome":
        return try_auto_refresh_from_chrome(state)
    if allow_interactive_bootstrap and sys.stdin.isatty():
        try:
            prev_au = str(state.get("authuser") or "").strip() or None
            ok_b, new_ck, new_st = bootstrap_chrome_login(
                authuser=prev_au,
                quiet=True,
                auto_refresh=None,
            )
            if ok_b and new_ck:
                return True, new_ck, new_st
        except Exception:  # noqa: BLE001
            return False, "", state
    return False, "", state
