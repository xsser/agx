#!/usr/bin/env python3
"""Deterministic, privacy-clean single-file bundler for agx.

Outputs:
1. bin/agx    — Standalone executable binary archive (PEP 441 zipapp, chmod +x).
2. bin/agx.sh — Self-contained pure-ASCII single-file Bash command script (chmod +x).

All local file timestamps, UID/GID extra headers, and host path metadata are stripped
so builds are 100% reproducible and leak zero build-machine fingerprints.
"""

from __future__ import annotations

import base64
import hashlib
import io
import os
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
BIN_DIR = REPO_ROOT / "bin"

FIXED_ZIP_DT = (2026, 1, 1, 0, 0, 0)
MODULES = (
    "__main__.py",
    "account_pool.py",
    "agx_cli.py",
    "agx_fcntl_win.py",
    "cdp_cookie.py",
    "chrome_cookie.py",
    "i18n.py",
    "i18n_catalog.py",
    "image_gen.py",
    "interactive_support.py",
    "mcp_http.py",
    "mcp_relay_agent.py",
    "mcp_server.py",
    "model_bridge.py",
    "svg_render.py",
    "tui_app.py",
    "user_config.py",
    "vertex_gateway.py",
    "widget_math_render.py",
)

BASH_TEMPLATE = """#!/usr/bin/env bash
# agx — Self-contained single-file Bash executable command
# Checksum (SHA-256): __SHA256__
set -euo pipefail

if ! command -v python3 >/dev/null 2>&1; then
  echo "agx: python3 is required (>= 3.10)." >&2
  exit 1
fi

ARCHIVE_SHA256="__SHA256__"
SHORT_HASH="__SHORT_HASH__"
CACHE_ROOT="${XDG_CACHE_HOME:-$HOME/.cache}/agx"
CACHE_BIN="${CACHE_ROOT}/agx-${SHORT_HASH}.pyz"

_needs_extract=1
if [ -f "${CACHE_BIN}" ] && [ -x "${CACHE_BIN}" ]; then
  _cur_sha="$(python3 -c 'import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "${CACHE_BIN}" 2>/dev/null || true)"
  if [ "${_cur_sha}" = "${ARCHIVE_SHA256}" ]; then
    _needs_extract=0
  fi
fi

if [ "${_needs_extract}" -eq 1 ]; then
  mkdir -p "${CACHE_ROOT}"
  chmod 700 "${CACHE_ROOT}" 2>/dev/null || true
  _tmp_bin="${CACHE_BIN}.tmp.$$"
  python3 - "${_tmp_bin}" "${ARCHIVE_SHA256}" <<'__AGX_PAYLOAD_EOF__'
import base64, hashlib, os, sys
target, expected = sys.argv[1], sys.argv[2]
B64_DATA = \"\"\"
__BASE64_PAYLOAD__
\"\"\"
raw = b"#!/usr/bin/env python3\\n" + base64.b64decode(B64_DATA)
actual = hashlib.sha256(raw).hexdigest()
if actual != expected:
    raise SystemExit(f"agx integrity check failed: expected {expected}, got {actual}")
fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o700)
try:
    os.write(fd, raw)
    os.fsync(fd)
finally:
    os.close(fd)
os.chmod(target, 0o700)
__AGX_PAYLOAD_EOF__
  mv -f "${_tmp_bin}" "${CACHE_BIN}"
fi

exec python3 "${CACHE_BIN}" "$@"
"""


def build_deterministic_zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name in MODULES:
            src_file = SRC_DIR / name
            if not src_file.is_file():
                raise FileNotFoundError(f"Missing required source module: {src_file}")
            content = src_file.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")
            zi = zipfile.ZipInfo(filename=name, date_time=FIXED_ZIP_DT)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.create_system = 3  # Unix
            zi.external_attr = (0o100644 & 0xFFFF) << 16
            zi.extra = b""
            zi.comment = b""
            zf.writestr(zi, content)
    return buf.getvalue()


def main() -> int:
    BIN_DIR.mkdir(parents=True, exist_ok=True)
    zip_bytes = build_deterministic_zip_bytes()
    binary_bytes = b"#!/usr/bin/env python3\n" + zip_bytes
    sha256_hex = hashlib.sha256(binary_bytes).hexdigest()
    short_hash = sha256_hex[:12]

    out_bin = BIN_DIR / "agx"
    out_bin.write_bytes(binary_bytes)
    os.chmod(out_bin, 0o755)

    b64_lines = base64.encodebytes(zip_bytes).decode("ascii").strip()
    bash_script = (
        BASH_TEMPLATE.replace("__SHA256__", sha256_hex)
        .replace("__SHORT_HASH__", short_hash)
        .replace("__BASE64_PAYLOAD__", b64_lines)
    )
    out_sh = BIN_DIR / "agx.sh"
    out_sh.write_bytes(bash_script.encode("utf-8"))
    os.chmod(out_sh, 0o755)

    print(f"Built standalone binary : {out_bin.relative_to(REPO_ROOT)} ({len(binary_bytes):,} bytes, sha256={short_hash}...)")
    print(f"Built standalone bash   : {out_sh.relative_to(REPO_ROOT)} ({len(bash_script):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
