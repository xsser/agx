from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any, Callable
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import agx_cli as ga
import cdp_cookie as cdp
import chrome_cookie as cc
import user_config as uc

_WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def _ws_accept(sec_key: str) -> str:
    return base64.b64encode(hashlib.sha1((sec_key + _WS_GUID).encode("ascii")).digest()).decode("ascii")


def _build_server_frame(payload: bytes, *, opcode: int = 0x1, fin: bool = True) -> bytes:
    b0 = (0x80 if fin else 0x00) | (opcode & 0x0F)
    out = bytearray([b0])
    n = len(payload)
    if n < 126:
        out.append(n)
    elif n < 65536:
        out.append(126)
        out.extend(struct.pack(">H", n))
    else:
        out.append(127)
        out.extend(struct.pack(">Q", n))
    out.extend(payload)
    return bytes(out)


def _recv_exact(conn: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("peer closed")
        buf.extend(chunk)
    return bytes(buf)


def _read_client_frame(conn: socket.socket) -> tuple[bool, int, bool, bytes]:
    b1, b2 = _recv_exact(conn, 2)
    fin = bool(b1 & 0x80)
    opcode = b1 & 0x0F
    masked = bool(b2 & 0x80)
    length = b2 & 0x7F
    if length == 126:
        length = struct.unpack(">H", _recv_exact(conn, 2))[0]
    elif length == 127:
        length = struct.unpack(">Q", _recv_exact(conn, 8))[0]
    mask_key = _recv_exact(conn, 4) if masked else b""
    payload = _recv_exact(conn, length) if length > 0 else b""
    if masked:
        payload = bytes(b ^ mask_key[i & 3] for i, b in enumerate(payload))
    return fin, opcode, masked, payload


def _read_http_upgrade_key(conn: socket.socket) -> str:
    buf = bytearray()
    while b"\r\n\r\n" not in buf:
        chunk = conn.recv(4096)
        if not chunk:
            raise ConnectionError("handshake aborted")
        buf.extend(chunk)
    raw = bytes(buf).decode("latin-1")
    for line in raw.split("\r\n")[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            if k.strip().lower() == "sec-websocket-key":
                return v.strip()
    raise AssertionError("Missing Sec-WebSocket-Key")


class _LoopbackWsServer:
    """真实本地 127.0.0.1 Loopback Socket 服务器，用于契约测试 RFC 6455 握手与帧边界。"""

    def __init__(self, handler: Callable[[socket.socket], None]) -> None:
        self._handler = handler
        self._srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._srv.bind(("127.0.0.1", 0))
        self._srv.listen(4)
        self.port = int(self._srv.getsockname()[1])
        self.errors: list[BaseException] = []
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        try:
            self._srv.settimeout(5.0)
            conn, _ = self._srv.accept()
            with conn:
                conn.settimeout(5.0)
                self._handler(conn)
        except BaseException as exc:  # noqa: BLE001
            self.errors.append(exc)
        finally:
            try:
                self._srv.close()
            except OSError:
                pass

    def __enter__(self) -> _LoopbackWsServer:
        self._thread.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._thread.join(timeout=5.0)
        try:
            self._srv.close()
        except OSError:
            pass


class CdpWebSocketRfc6455Tests(unittest.TestCase):
    def test_url_whitelist_rejects_non_loopback_and_port_mismatch(self) -> None:
        for bad_url in (
            "ws://localhost:9222/devtools/page/1",
            "ws://evil.example.com:9222/devtools/page/1",
            "wss://127.0.0.1:9222/devtools/page/1",
            "http://127.0.0.1:9222/devtools/page/1",
            "ws://user@127.0.0.1:9222/devtools/page/1",
            "ws://127.0.0.1/devtools/page/1",
        ):
            with self.subTest(url=bad_url):
                with self.assertRaises(ValueError):
                    cdp._CdpWebSocket(bad_url, expected_port=9222)

        with self.assertRaises(ValueError):
            cdp._CdpWebSocket("ws://127.0.0.1:9223/devtools/page/1", expected_port=9222)

    def test_rejects_invalid_sec_websocket_accept_signature(self) -> None:
        def handler(conn: socket.socket) -> None:
            _read_http_upgrade_key(conn)
            bad_resp = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                "Sec-WebSocket-Accept: invalid_forged_signature==\r\n\r\n"
            )
            conn.sendall(bad_resp.encode("ascii"))

        with _LoopbackWsServer(handler) as srv:
            with self.assertRaisesRegex(RuntimeError, "Sec-WebSocket-Accept"):
                cdp._CdpWebSocket(f"ws://127.0.0.1:{srv.port}/devtools/page/t1", expected_port=srv.port)

    def test_rejects_non_101_and_oversized_handshake_headers(self) -> None:
        def non_101_handler(conn: socket.socket) -> None:
            _read_http_upgrade_key(conn)
            conn.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")

        with _LoopbackWsServer(non_101_handler) as srv:
            with self.assertRaisesRegex(RuntimeError, "101"):
                cdp._CdpWebSocket(f"ws://127.0.0.1:{srv.port}/devtools/page/t1", expected_port=srv.port)

        def huge_header_handler(conn: socket.socket) -> None:
            _read_http_upgrade_key(conn)
            blob = b"HTTP/1.1 101 Switching Protocols\r\nX-Pad: " + (b"A" * 17000) + b"\r\n\r\n"
            try:
                conn.sendall(blob)
            except OSError:
                pass

        with _LoopbackWsServer(huge_header_handler) as srv2:
            with self.assertRaisesRegex(RuntimeError, "16384"):
                cdp._CdpWebSocket(f"ws://127.0.0.1:{srv2.port}/devtools/page/t2", expected_port=srv2.port)

    def test_fragmentation_interleaved_ping_pong_masking_and_clean_close(self) -> None:
        recorded: dict[str, Any] = {}

        def handler(conn: socket.socket) -> None:
            sec_key = _read_http_upgrade_key(conn)
            resp = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {_ws_accept(sec_key)}\r\n\r\n"
            )
            conn.sendall(resp.encode("ascii"))

            # 读取客户端调用帧，必须带掩码
            fin, opcode, masked, req_bytes = _read_client_frame(conn)
            recorded["req_fin"] = fin
            recorded["req_opcode"] = opcode
            recorded["req_masked"] = masked
            req_obj = json.loads(req_bytes.decode("utf-8"))
            recorded["req_obj"] = req_obj

            full_json = json.dumps({"id": req_obj["id"], "result": {"ok": True, "msg": "fragmented-payload-ok"}}).encode(
                "utf-8"
            )
            p1, p2, p3 = full_json[:10], full_json[10:28], full_json[28:]

            # 发送首片 (opcode=0x1, FIN=0) -> 插入 Ping (0x9) -> 续接片 (0x0, FIN=0) -> 尾片 (0x0, FIN=1)
            conn.sendall(_build_server_frame(p1, opcode=0x1, fin=False))
            conn.sendall(_build_server_frame(b"hb-42", opcode=0x9, fin=True))

            pong_fin, pong_op, pong_masked, pong_payload = _read_client_frame(conn)
            recorded["pong"] = (pong_fin, pong_op, pong_masked, pong_payload)

            conn.sendall(_build_server_frame(p2, opcode=0x0, fin=False))
            conn.sendall(_build_server_frame(p3, opcode=0x0, fin=True))

            # 服务端主动发起 Close (0x8)
            conn.sendall(_build_server_frame(struct.pack(">H", 1000), opcode=0x8, fin=True))
            close_fin, close_op, close_masked, close_payload = _read_client_frame(conn)
            recorded["close_reply"] = (close_fin, close_op, close_masked, close_payload)

        with _LoopbackWsServer(handler) as srv:
            ws = cdp._CdpWebSocket(f"ws://127.0.0.1:{srv.port}/devtools/page/ok", expected_port=srv.port)
            res = ws.call("Runtime.evaluate", {"expression": "1+1"})
            self.assertEqual(res, {"ok": True, "msg": "fragmented-payload-ok"})
            self.assertIsNone(ws.recv_message(timeout=2.0))
            ws.close()

        self.assertEqual(srv.errors, [])
        self.assertTrue(recorded["req_masked"])
        self.assertEqual(recorded["req_opcode"], 0x1)
        self.assertEqual(recorded["pong"], (True, 0xA, True, b"hb-42"))
        self.assertEqual(recorded["close_reply"][0], True)
        self.assertEqual(recorded["close_reply"][1], 0x8)
        self.assertEqual(recorded["close_reply"][2], True)

    def test_oversized_single_frame_and_fragmented_message_intercepted(self) -> None:
        # 1) 单帧声明超过 4 MiB 时立即在头部阶段拦截，不读取超大负载
        def oversized_single_handler(conn: socket.socket) -> None:
            sec_key = _read_http_upgrade_key(conn)
            resp = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {_ws_accept(sec_key)}\r\n\r\n"
            )
            conn.sendall(resp.encode("ascii"))
            bad_len = cdp.MAX_WS_FRAME_BYTES + 1
            hdr = bytes([0x81, 127]) + struct.pack(">Q", bad_len)
            try:
                conn.sendall(hdr)
            except OSError:
                pass

        with _LoopbackWsServer(oversized_single_handler) as srv1:
            with cdp._CdpWebSocket(f"ws://127.0.0.1:{srv1.port}/devtools/page/big1", expected_port=srv1.port) as ws1:
                with self.assertRaisesRegex(RuntimeError, str(cdp.MAX_WS_FRAME_BYTES)):
                    ws1.recv_message(timeout=3.0)

        # 2) 分片单帧各自合法（2.5 MiB + 2.0 MiB），但累计超过 4 MiB 时立即拒绝
        def oversized_frag_handler(conn: socket.socket) -> None:
            sec_key = _read_http_upgrade_key(conn)
            resp = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {_ws_accept(sec_key)}\r\n\r\n"
            )
            conn.sendall(resp.encode("ascii"))
            chunk_a = b"a" * (2 * 1024 * 1024 + 512 * 1024)
            chunk_b = b"b" * (2 * 1024 * 1024)
            try:
                conn.sendall(_build_server_frame(chunk_a, opcode=0x1, fin=False))
                conn.sendall(_build_server_frame(chunk_b, opcode=0x0, fin=True))
            except OSError:
                pass

        with _LoopbackWsServer(oversized_frag_handler) as srv2:
            with cdp._CdpWebSocket(f"ws://127.0.0.1:{srv2.port}/devtools/page/big2", expected_port=srv2.port) as ws2:
                with self.assertRaisesRegex(RuntimeError, str(cdp.MAX_WS_MESSAGE_BYTES)):
                    ws2.recv_message(timeout=4.0)


class BrowserDiscoveryAndCdpHarvestTests(unittest.TestCase):
    def test_find_chromium_binary_windows_macos_and_which_no_cwd_hijack(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            # Windows 标准环境变量探测（含 BrowserOS）与相对路径防御
            win_local = td_p / "LocalAppData"
            bos_exe = win_local / "BrowserOS" / "Application" / "browseros.exe"
            bos_exe.parent.mkdir(parents=True, exist_ok=True)
            bos_exe.write_bytes(b"MZ")

            # 在相对目录放同名文件，验证相对环境变量不会被误信（防 CWE-426）
            rel_trap = td_p / "rel_trap" / "Google" / "Chrome" / "Application" / "chrome.exe"
            rel_trap.parent.mkdir(parents=True, exist_ok=True)
            rel_trap.write_bytes(b"MZ")

            with (
                mock.patch.object(sys, "platform", "win32"),
                mock.patch.dict(
                    os.environ,
                    {
                        "PROGRAMFILES": "rel_trap",
                        "PROGRAMFILES(X86)": "",
                        "LOCALAPPDATA": str(win_local),
                    },
                    clear=False,
                ),
                mock.patch("shutil.which", return_value=None),
            ):
                exe_path, detected = cdp.find_chromium_binary("auto")
                self.assertEqual(detected, "browseros")
                self.assertEqual(Path(exe_path), bos_exe)

            # macOS ~/Applications 探测 BrowserOS.app
            fake_home = td_p / "mac_home"
            mac_bos = fake_home / "Applications" / "BrowserOS.app" / "Contents" / "MacOS" / "BrowserOS"
            mac_bos.parent.mkdir(parents=True, exist_ok=True)
            mac_bos.write_bytes(b"\xcf\xfa\xed\xfe")

            with (
                mock.patch.object(sys, "platform", "darwin"),
                mock.patch.object(Path, "home", return_value=fake_home),
                mock.patch("shutil.which", return_value=None),
            ):
                exe_mac, det_mac = cdp.find_chromium_binary("browseros")
                self.assertEqual(det_mac, "browseros")
                self.assertEqual(Path(exe_mac), mac_bos)

            # Linux 严格调用 shutil.which，不扫描空 PATH 段当前目录
            linux_bin = td_p / "usr_bin" / "google-chrome"
            linux_bin.parent.mkdir(parents=True, exist_ok=True)
            linux_bin.write_text("#!/bin/sh\n", encoding="utf-8")
            with (
                mock.patch.object(sys, "platform", "linux"),
                mock.patch("shutil.which", side_effect=lambda name: str(linux_bin) if name == "google-chrome" else None) as m_which,
            ):
                exe_lin, det_lin = cdp.find_chromium_binary("")
                self.assertEqual((exe_lin, det_lin), (str(linux_bin), "chrome"))
                m_which.assert_called_with("google-chrome")

    def test_devtools_active_port_parser(self) -> None:
        port, ws_path = cdp._parse_devtools_active_port("54321\n/devtools/browser/abc-123\n")
        self.assertEqual(port, 54321)
        self.assertEqual(ws_path, "/devtools/browser/abc-123")

        for bad in ("", "54321\n", "notaport\n/devtools/browser/1", "70000\n/devtools/browser/1", "9222\nrelative/path"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    cdp._parse_devtools_active_port(bad)

    def test_filter_google_cookies_whitelist_domain_expiry_and_injection(self) -> None:
        future_ts = time.time() + 3600
        past_ts = time.time() - 60
        raw = [
            {"name": "__Secure-1PSID", "value": "psid_val", "domain": ".google.com", "expires": future_ts},
            {"name": "SAPISID", "value": "sapisid_val", "domain": ".google.com", "expires": future_ts},
            {"name": "OSID", "value": "osid_val", "domain": "gemini.google.com", "expires": 0},
            {"name": "__Secure-1PSIDTS", "value": "expired_ts", "domain": ".google.com", "expires": past_ts},
            {"name": "_ga", "value": "non_whitelisted", "domain": ".google.com", "expires": future_ts},
            {"name": "__Secure-1PSID", "value": "stolen", "domain": ".evil-google.com", "expires": future_ts},
            {"name": "SID", "value": "bad;injected=1", "domain": ".google.com", "expires": future_ts},
        ]
        jar = cdp._filter_google_cookies(raw)
        self.assertEqual(
            jar,
            {
                "__Secure-1PSID": "psid_val",
                "SAPISID": "sapisid_val",
                "OSID": "osid_val",
            },
        )

    def test_terminate_browser_process_posix_kill_and_windows_taskkill_tree(self) -> None:
        # 1) POSIX: terminate 超时后调用 proc.kill() + proc.wait(timeout=2)
        fake_ws = mock.MagicMock()
        fake_proc_posix = mock.MagicMock()
        fake_proc_posix.pid = 43210
        fake_proc_posix.poll.return_value = None
        fake_proc_posix.wait.side_effect = [subprocess.TimeoutExpired(cmd="chrome", timeout=3), 0]

        with mock.patch.object(sys, "platform", "darwin"):
            cdp._terminate_browser_process(fake_proc_posix, ws=fake_ws)

        fake_ws.call.assert_called_once_with("Browser.close", {}, timeout=1.5)
        fake_ws.close.assert_called_once()
        fake_proc_posix.terminate.assert_called_once()
        fake_proc_posix.kill.assert_called_once()
        self.assertEqual(fake_proc_posix.wait.call_count, 2)

        # 2) Windows: terminate 超时后调用 taskkill /F /T /PID <pid>
        fake_proc_win = mock.MagicMock()
        fake_proc_win.pid = 98765
        fake_proc_win.poll.return_value = None
        fake_proc_win.wait.side_effect = [subprocess.TimeoutExpired(cmd="chrome.exe", timeout=3), 0]

        with (
            mock.patch.object(sys, "platform", "win32"),
            mock.patch.object(subprocess, "run") as m_run,
        ):
            cdp._terminate_browser_process(fake_proc_win, ws=None)

        fake_proc_win.terminate.assert_called_once()
        m_run.assert_called_once_with(
            ["taskkill", "/F", "/T", "/PID", "98765"],
            capture_output=True,
            timeout=5,
            check=False,
        )

    def test_end_to_end_harvest_via_devtools_active_port_and_cleanup_on_exception(self) -> None:
        # 单端口同时服务 /json/list (或 /json/new) 与 /devtools/page/1 WebSocket Upgrade（与真实 Chromium 完全一致）
        cdp_calls: list[tuple[str, dict[str, Any]]] = []
        get_cookies_count = 0
        single_srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        single_srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        single_srv.bind(("127.0.0.1", 0))
        single_srv.listen(8)
        devtools_port = int(single_srv.getsockname()[1])
        stop_evt = threading.Event()

        def unified_devtools_server() -> None:
            nonlocal get_cookies_count
            single_srv.settimeout(0.2)
            while not stop_evt.is_set():
                try:
                    conn, _ = single_srv.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                with conn:
                    conn.settimeout(5.0)
                    buf = bytearray()
                    while b"\r\n\r\n" not in buf:
                        chunk = conn.recv(4096)
                        if not chunk:
                            break
                        buf.extend(chunk)
                    if not buf:
                        continue
                    head_str = bytes(buf).decode("latin-1")
                    req_line = head_str.split("\r\n", 1)[0]
                    if " /json/list " in req_line:
                        body = json.dumps(
                            [
                                {
                                    "id": "p1",
                                    "type": "page",
                                    "url": "https://gemini.google.com/app",
                                    "webSocketDebuggerUrl": f"ws://127.0.0.1:{devtools_port}/devtools/page/p1",
                                }
                            ]
                        ).encode("utf-8")
                        http_resp = (
                            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                            + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode("ascii")
                            + body
                        )
                        conn.sendall(http_resp)
                        continue

                    sec_key = ""
                    for ln in head_str.split("\r\n")[1:]:
                        if ":" in ln:
                            k, v = ln.split(":", 1)
                            if k.strip().lower() == "sec-websocket-key":
                                sec_key = v.strip()
                    conn.sendall(
                        (
                            "HTTP/1.1 101 Switching Protocols\r\n"
                            "Upgrade: websocket\r\n"
                            "Connection: Upgrade\r\n"
                            f"Sec-WebSocket-Accept: {_ws_accept(sec_key)}\r\n\r\n"
                        ).encode("ascii")
                    )
                    while not stop_evt.is_set():
                        try:
                            _fin, opcode, masked, payload = _read_client_frame(conn)
                        except (ConnectionError, OSError):
                            break
                        if opcode == 0x8:
                            break
                        assert masked
                        req = json.loads(payload.decode("utf-8"))
                        method = req["method"]
                        params = req.get("params") or {}
                        cdp_calls.append((method, params))
                        if method == "Network.getCookies":
                            get_cookies_count += 1
                            cookies = [
                                {"name": "__Secure-1PSID", "value": "psid_live", "domain": ".google.com", "expires": 0},
                                {"name": "SAPISID", "value": "sap_live", "domain": ".google.com", "expires": 0},
                                {"name": "non_google", "value": "drop_me", "domain": ".github.com", "expires": 0},
                            ]
                            if get_cookies_count >= 2:
                                cookies.append(
                                    {
                                        "name": "__Secure-1PSIDTS",
                                        "value": "rotated_ts_fresh",
                                        "domain": ".google.com",
                                        "expires": 0,
                                    }
                                )
                            reply = {"id": req["id"], "result": {"cookies": cookies}}
                        elif method == "Runtime.evaluate":
                            reply = {"id": req["id"], "result": {"result": {"type": "string", "value": "complete"}}}
                        elif method == "Browser.close":
                            reply = {"id": req["id"], "result": {}}
                            conn.sendall(_build_server_frame(json.dumps(reply).encode("utf-8")))
                            break
                        else:
                            reply = {"id": req["id"], "result": {}}
                        conn.sendall(_build_server_frame(json.dumps(reply).encode("utf-8")))

        srv_thread = threading.Thread(target=unified_devtools_server, daemon=True)
        srv_thread.start()
        try:
            with tempfile.TemporaryDirectory() as td:
                prof_dir = Path(td) / "acct_cdp_prof"
                prof_dir.mkdir(parents=True)
                # 预置旧的脏 DevToolsActivePort，验证启动前必定被清理
                stale_port_file = prof_dir / "DevToolsActivePort"
                stale_port_file.write_text("1\n/devtools/browser/stale\n", encoding="utf-8")

                fake_bin = Path(td) / "fake_chrome"
                fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")
                fake_proc = mock.MagicMock()
                fake_proc.pid = 55555
                fake_proc.poll.return_value = None
                fake_proc.wait.return_value = 0

                def fake_popen(cmd: list[str], **kwargs: Any) -> Any:
                    # 启动时旧文件必须已被删除
                    self.assertFalse(stale_port_file.exists())
                    self.assertIn("--remote-debugging-port=0", cmd)
                    self.assertIn("--remote-debugging-address=127.0.0.1", cmd)
                    self.assertIn("--headless=new", cmd)
                    stale_port_file.write_text(
                        f"{devtools_port}\n/devtools/browser/live-uuid\n",
                        encoding="utf-8",
                    )
                    return fake_proc

                with (
                    mock.patch.object(cdp, "_HEADLESS_SETTLE_SEC", 0.05),
                    mock.patch.object(ga, "_tighten_win32_user_acl") as m_acl,
                    mock.patch.object(subprocess, "Popen", side_effect=fake_popen),
                ):
                    ck_str, det_name, eff_prof = cdp._harvest_cdp_session(
                        browser_hint=str(fake_bin),
                        profile_dir=prof_dir,
                        headless=True,
                        timeout=10,
                    )

                m_acl.assert_called_once_with(prof_dir)
                self.assertIn("__Secure-1PSID=psid_live", ck_str)
                self.assertIn("SAPISID=sap_live", ck_str)
                self.assertIn("__Secure-1PSIDTS=rotated_ts_fresh", ck_str)
                self.assertNotIn("drop_me", ck_str)
                self.assertEqual(eff_prof, prof_dir)
                fake_proc.terminate.assert_called_once()

                called_methods = [m for m, _ in cdp_calls]
                self.assertIn("Network.getCookies", called_methods)
                self.assertIn("Runtime.evaluate", called_methods)
                self.assertIn("Browser.close", called_methods)
                self.assertNotIn("Storage.getCookies", called_methods)
                for m, p in cdp_calls:
                    if m == "Network.getCookies":
                        self.assertEqual(p.get("urls"), list(cdp.CDP_GOOGLE_COOKIE_URLS))

                # 验证异常中断时进程树依然 100% 被清理
                err_proc = mock.MagicMock()
                err_proc.pid = 66666
                err_proc.poll.return_value = None
                err_proc.wait.return_value = 0
                with (
                    mock.patch.object(subprocess, "Popen", return_value=err_proc),
                    mock.patch.object(cdp, "_wait_for_devtools_active_port", side_effect=RuntimeError("boom")),
                ):
                    with self.assertRaisesRegex(RuntimeError, "boom"):
                        cdp._harvest_cdp_session(
                            browser_hint=str(fake_bin),
                            profile_dir=prof_dir,
                            headless=True,
                            timeout=5,
                        )
                err_proc.terminate.assert_called_once()
        finally:
            stop_evt.set()
            try:
                single_srv.close()
            except OSError:
                pass
            srv_thread.join(timeout=3.0)


class TargetedRollbackAndIsolationTests(unittest.TestCase):
    def test_cdp_targeted_sync_and_lossless_rollback_on_email_mismatch_or_unauth(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            global_cf = td_p / "global_cookie.txt"
            global_sf = td_p / "global_state.json"
            global_ef = td_p / "global_session.env"
            global_cf_bytes = b"__Secure-1PSID=global_keep; SAPISID=global_sap\n"
            global_sf_bytes = b'{\n  "email": "global@example.com",\n  "logged_in": true\n}\n'
            global_cf.write_bytes(global_cf_bytes)
            global_sf.write_bytes(global_sf_bytes)

            acct_cf = td_p / "accounts" / "work" / "cookie.txt"
            acct_sf = td_p / "accounts" / "work" / "session_state.json"
            acct_prof = td_p / "accounts" / "work" / "cdp-profile"
            acct_cf.parent.mkdir(parents=True, exist_ok=True)
            # 使用特殊 CRLF 与自定义空白格式验证字节级 100% 无损恢复
            orig_acct_cookie = b"__Secure-1PSID=old_work_valid; SAPISID=old_work_sap\r\n"
            orig_acct_state = b'{\r\n  "logged_in": true,\r\n  "email": "work@company.com"\r\n}\r\n'
            acct_cf.write_bytes(orig_acct_cookie)
            acct_sf.write_bytes(orig_acct_state)

            with (
                mock.patch.object(ga, "COOKIE_FILE", global_cf),
                mock.patch.object(ga, "STATE_FILE", global_sf),
                mock.patch.object(ga, "STATE_LOCK_FILE", td_p / ".global.lock"),
                mock.patch.object(ga, "ENV_FILE", global_ef),
                mock.patch.object(
                    cdp,
                    "_harvest_cdp_session",
                    return_value=("__Secure-1PSID=wrong_acct; SAPISID=wrong_sap", "edge", acct_prof),
                ),
            ):
                # 1) expected_email 不匹配（串号）-> 必须回滚原字节并返回 (False, "", {})
                def fake_sync_wrong_email(**kwargs: Any) -> dict[str, Any]:
                    # 模拟真实 perform_sync 已经把错误的 state 落盘到了被重定向的 STATE_FILE
                    ga.STATE_FILE.write_text(
                        json.dumps({"logged_in": True, "email": "personal@gmail.com"}),
                        encoding="utf-8",
                    )
                    return {"logged_in": True, "email": "personal@gmail.com"}

                with mock.patch.object(ga, "perform_sync", side_effect=fake_sync_wrong_email):
                    res_mismatch = cdp.refresh_from_cdp(
                        profile_dir=acct_prof,
                        cookie_file=acct_cf,
                        state_file=acct_sf,
                        expected_email="WORK@company.com",
                        quiet=True,
                    )
                self.assertEqual(res_mismatch, (False, "", {}))
                self.assertEqual(acct_cf.read_bytes(), orig_acct_cookie)
                self.assertEqual(acct_sf.read_bytes(), orig_acct_state)
                self.assertEqual(global_cf.read_bytes(), global_cf_bytes)
                self.assertEqual(global_sf.read_bytes(), global_sf_bytes)
                self.assertFalse(global_ef.exists())

                # 2) logged_in=False -> 同样无损回滚
                with mock.patch.object(ga, "perform_sync", return_value={"logged_in": False, "email": ""}):
                    res_unauth = cdp.refresh_from_cdp(
                        profile_dir=acct_prof,
                        cookie_file=acct_cf,
                        state_file=acct_sf,
                        quiet=True,
                    )
                self.assertEqual(res_unauth, (False, "", {}))
                self.assertEqual(acct_cf.read_bytes(), orig_acct_cookie)
                self.assertEqual(acct_sf.read_bytes(), orig_acct_state)

                # 3) expected_email 匹配（忽略大小写）-> 定向写入成功且记录规范 cookie_source，不污染全局文件
                with mock.patch.object(
                    cdp,
                    "_harvest_cdp_session",
                    return_value=("__Secure-1PSID=new_work; SAPISID=new_sap", "edge", acct_prof),
                ), mock.patch.object(
                    ga,
                    "perform_sync",
                    return_value={"logged_in": True, "email": "Work@Company.com", "graphql_xsrf": "xsrf_ok"},
                ):
                    ok, new_ck, new_st = cdp.refresh_from_cdp(
                        profile_dir=acct_prof,
                        cookie_file=acct_cf,
                        state_file=acct_sf,
                        expected_email="work@company.com",
                        quiet=True,
                    )
                self.assertTrue(ok)
                self.assertEqual(new_ck, "__Secure-1PSID=new_work; SAPISID=new_sap")
                self.assertEqual(
                    new_st["cookie_source"],
                    {"mode": "cdp", "browser": "edge", "profile_dir": str(acct_prof)},
                )
                saved_acct_st = json.loads(acct_sf.read_text(encoding="utf-8"))
                self.assertEqual(
                    saved_acct_st["cookie_source"],
                    {"mode": "cdp", "browser": "edge", "profile_dir": str(acct_prof)},
                )
                self.assertEqual(global_cf.read_bytes(), global_cf_bytes)
                self.assertEqual(global_sf.read_bytes(), global_sf_bytes)

                # 4) interactive_cdp_login 与 try_auto_refresh_from_cdp 公开接口契约验证
                cdp._LAST_AUTO_REFRESH_BY_TARGET.clear()
                with mock.patch.object(
                    cdp,
                    "_harvest_cdp_session",
                    return_value=("__Secure-1PSID=inter_ck; SAPISID=inter_sap", "browseros", acct_prof),
                ), mock.patch.object(
                    ga,
                    "perform_sync",
                    return_value={"logged_in": True, "email": "work@company.com"},
                ):
                    ok_i, ck_i, st_i = cdp.interactive_cdp_login(
                        browser_hint="browseros",
                        profile_dir=acct_prof,
                        cookie_file=acct_cf,
                        state_file=acct_sf,
                        quiet=True,
                    )
                self.assertTrue(ok_i)
                self.assertEqual(ck_i, "__Secure-1PSID=inter_ck; SAPISID=inter_sap")
                self.assertEqual(
                    st_i["cookie_source"],
                    {"mode": "cdp", "browser": "browseros", "profile_dir": str(acct_prof)},
                )

                cdp._LAST_AUTO_REFRESH_BY_TARGET.clear()
                with mock.patch.object(
                    cdp,
                    "_harvest_cdp_session",
                    return_value=("__Secure-1PSID=auto_ck; SAPISID=auto_sap", "browseros", acct_prof),
                ), mock.patch.object(
                    ga,
                    "perform_sync",
                    return_value={"logged_in": True, "email": "work@company.com"},
                ):
                    ok_a, ck_a, st_a = cdp.try_auto_refresh_from_cdp(
                        st_i,
                        cookie_file=acct_cf,
                        state_file=acct_sf,
                        profile_dir=acct_prof,
                    )
                self.assertTrue(ok_a)
                self.assertEqual(ck_a, "__Secure-1PSID=auto_ck; SAPISID=auto_sap")
                self.assertEqual(st_a["cookie_source"]["mode"], "cdp")

    def test_has_cdp_profile(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "cdp-profile"
            self.assertFalse(cdp.has_cdp_profile(p))
            p.mkdir(parents=True)
            self.assertFalse(cdp.has_cdp_profile(p))
            (p / "Default").mkdir()
            self.assertTrue(cdp.has_cdp_profile(p))

    def test_chrome_cookie_targeted_rollback_on_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            global_cf = td_p / "g_cookie.txt"
            global_sf = td_p / "g_state.json"
            global_cf.write_bytes(b"GLOBAL_CK\n")
            global_sf.write_bytes(b'{"email":"g@example.com"}\n')

            acct_cf = td_p / "acct_cookie.txt"
            acct_sf = td_p / "acct_state.json"
            orig_ck = b"__Secure-1PSID=prev_valid; SAPISID=prev_sap\r\n"
            orig_st = b'{"logged_in": true, "email": "alice@example.com", "cookie_source": {"mode": "chrome", "browser": "browseros", "profile_id": "Default"}}\r\n'
            acct_cf.write_bytes(orig_ck)
            acct_sf.write_bytes(orig_st)

            fake_sessions = [
                {
                    "browser": "browseros",
                    "profile_id": "Default",
                    "display_name": "Default",
                    "user_name": "bob@example.com",
                    "cookie_str": "__Secure-1PSID=bob_ck; SAPISID=bob_sap",
                    "key_count": 2,
                }
            ]
            state_in = json.loads(orig_st.decode("utf-8"))
            cc._LAST_AUTO_REFRESH_BY_TARGET.clear()

            with (
                mock.patch.object(cc, "is_supported_platform", return_value=True),
                mock.patch.object(cc, "scan_chrome_google_sessions", return_value=fake_sessions),
                mock.patch.object(ga, "COOKIE_FILE", global_cf),
                mock.patch.object(ga, "STATE_FILE", global_sf),
                mock.patch.object(ga, "STATE_LOCK_FILE", td_p / ".glock"),
                mock.patch.object(ga, "ENV_FILE", td_p / "g.env"),
                mock.patch.object(ga, "perform_sync", return_value={"logged_in": True, "email": "bob@example.com"}),
            ):
                res = cc.try_auto_refresh_from_chrome(
                    state_in,
                    cookie_file=acct_cf,
                    state_file=acct_sf,
                    expected_email="alice@example.com",
                )
                self.assertEqual(res, (False, "", {}))
                self.assertEqual(acct_cf.read_bytes(), orig_ck)
                self.assertEqual(acct_sf.read_bytes(), orig_st)
                self.assertEqual(global_cf.read_bytes(), b"GLOBAL_CK\n")

                res_boot = cc.bootstrap_chrome_login(
                    browser="browseros",
                    quiet=True,
                    cookie_file=acct_cf,
                    state_file=acct_sf,
                    expected_email="alice@example.com",
                )
                self.assertEqual(res_boot, (False, "", {}))
                self.assertEqual(acct_cf.read_bytes(), orig_ck)
                self.assertEqual(acct_sf.read_bytes(), orig_st)


class BrowserOsAndUserConfigTests(unittest.TestCase):
    def test_chrome_cookie_browseros_mappings_and_macos_keychain_fallback(self) -> None:
        self.assertIn("browseros", cc.MACOS_BROWSERS)
        self.assertEqual(cc.MACOS_BROWSERS["browseros"][0], "~/Library/Application Support/BrowserOS")
        self.assertEqual(
            cc.MACOS_BROWSERS["browseros"][1:],
            ("BrowserClaw Safe Storage", "BrowserClaw"),
        )
        self.assertIn("browseros", cc.LINUX_BROWSERS)
        self.assertEqual(cc.LINUX_BROWSERS["browseros"], ("~/.config/browseros", "browseros"))

        # 验证 macOS 优先尝试 ("BrowserClaw Safe Storage", "BrowserClaw")，未找到时自动回退 ("BrowserOS Safe Storage", "BrowserOS")
        kc_calls: list[tuple[str, str]] = []

        def fake_keychain(service: str, account: str) -> str:
            kc_calls.append((service, account))
            if service == "BrowserClaw Safe Storage":
                raise RuntimeError("The specified item could not be found in the keychain.")
            if service == "BrowserOS Safe Storage" and account == "BrowserOS":
                return "browseros-secret-pw"
            raise AssertionError(f"Unexpected keychain lookup: {(service, account)}")

        with (
            mock.patch.object(sys, "platform", "darwin"),
            mock.patch.object(cc, "_get_macos_keychain_secret", side_effect=fake_keychain),
        ):
            keys = cc._derive_browser_keys("browseros")

        self.assertEqual(
            kc_calls,
            [
                ("BrowserClaw Safe Storage", "BrowserClaw"),
                ("BrowserOS Safe Storage", "BrowserOS"),
            ],
        )
        expected_k10 = hashlib.pbkdf2_hmac("sha1", b"browseros-secret-pw", b"saltysalt", 1003, dklen=16)
        self.assertEqual(keys, {"v10": expected_k10})

    def test_user_config_accepts_browseros_and_cdp(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"AGX_HOME": td}, clear=False):
                _, val1 = uc.set_config_value("auth.browser", "BrowserOS")
                self.assertEqual(val1, "browseros")
                self.assertEqual(uc.load_effective_config(include_env=False)["auth"]["browser"], "browseros")

                _, val2 = uc.set_config_value("auth.browser", "CDP")
                self.assertEqual(val2, "cdp")
                self.assertEqual(uc.load_effective_config(include_env=False)["auth"]["browser"], "cdp")

                with self.assertRaises(ValueError):
                    uc.set_config_value("auth.browser", "firefox")

    def test_linux_sandbox_crash_auto_retries_with_no_sandbox_and_killpg_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            prof_dir = Path(td) / "linux_cdp_prof"
            prof_dir.mkdir(parents=True)
            fake_bin = Path(td) / "chromium"
            fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")

            launched_cmds: list[list[str]] = []

            def fake_popen(cmd: list[str], **kwargs: Any) -> Any:
                launched_cmds.append(list(cmd))
                p = mock.MagicMock()
                p.pid = 77700 + len(launched_cmds)
                p.wait.return_value = 0
                if len(launched_cmds) == 1:
                    # First attempt (without --no-sandbox) fails immediately with Debian/Ubuntu AppArmor error
                    err_fd = kwargs.get("stderr")
                    if isinstance(err_fd, int):
                        os.write(
                            err_fd,
                            b"[1:1:ERROR:zygote_host_impl_linux.cc(130)] No usable sandbox! Try using --no-sandbox.\n",
                        )
                    p.returncode = 1
                    p.poll.return_value = 1
                else:
                    p.returncode = None
                    p.poll.return_value = None
                    (prof_dir / "DevToolsActivePort").write_text("45678\n/devtools/browser/retry-ok\n", encoding="utf-8")
                return p

            fake_ws = mock.MagicMock()
            with (
                mock.patch.object(sys, "platform", "linux"),
                mock.patch.object(cdp, "_linux_needs_no_sandbox_upfront", return_value=False),
                mock.patch.object(subprocess, "Popen", side_effect=fake_popen),
                mock.patch.object(cdp, "_discover_page_ws_url", return_value="ws://127.0.0.1:45678/devtools/page/1"),
                mock.patch.object(cdp, "_CdpWebSocket", return_value=fake_ws),
                mock.patch.object(
                    cdp,
                    "_poll_cookies_until_ready",
                    return_value=({"__Secure-1PSID": "lin_ck", "SAPISID": "lin_sap"}, fake_ws),
                ),
            ):
                ck_str, det, _ = cdp._harvest_cdp_session(
                    browser_hint=str(fake_bin),
                    profile_dir=prof_dir,
                    headless=True,
                    timeout=10,
                )

            self.assertEqual(det, "chromium")
            self.assertIn("__Secure-1PSID=lin_ck", ck_str)
            self.assertEqual(len(launched_cmds), 2)
            self.assertNotIn("--no-sandbox", launched_cmds[0])
            self.assertIn("--disable-dev-shm-usage", launched_cmds[0])
            self.assertIn("--no-sandbox", launched_cmds[1])

            # Verify POSIX process-group SIGKILL fallback & stderr temp-file cleanup when wait() times out
            err_log = prof_dir / ".cdp_stderr.log"
            err_log.write_text("temp stderr\n", encoding="utf-8")
            stuck_proc = mock.MagicMock()
            stuck_proc.pid = 88899
            stuck_proc._agx_own_pgrp = True
            stuck_proc._agx_stderr_file = err_log
            stuck_proc.poll.return_value = None
            stuck_proc.wait.side_effect = [subprocess.TimeoutExpired(cmd="chromium", timeout=3), 0]

            with (
                mock.patch.object(sys, "platform", "linux"),
                mock.patch("os.killpg", create=True) as m_killpg,
            ):
                cdp._terminate_browser_process(stuck_proc, ws=None)

            m_killpg.assert_called_once()
            self.assertEqual(m_killpg.call_args.args[0], 88899)
            self.assertFalse(err_log.exists())

            # Verify real subprocess.Popen waits briefly after Browser.close so SQLite CookieStore flushes cleanly
            real_subproc = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(0.08)"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            ws_closing = mock.MagicMock()
            with mock.patch.object(real_subproc, "terminate", wraps=real_subproc.terminate) as spy_term:
                cdp._terminate_browser_process(real_subproc, ws=ws_closing)
            self.assertEqual(real_subproc.returncode, 0)
            spy_term.assert_not_called()

    def test_win32_real_popen_tree_kill_before_terminate_and_stderr_unlock_retry(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            err_f = Path(td) / ".cdp_stderr.log"
            err_f.write_bytes(b"locked\r\n")
            real_sub = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(5)"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            setattr(real_sub, "_agx_stderr_file", err_f)
            call_seq: list[str] = []

            def _fake_taskkill(cmd: list[str], **kw: Any) -> Any:
                call_seq.append(f"taskkill:{cmd[-1]}")
                real_sub.kill()
                real_sub.wait(timeout=2)
                return subprocess.CompletedProcess(cmd, 0, b"", b"")

            orig_unlink = Path.unlink
            unlink_attempts = 0

            def _flaky_unlink(p: Path, *a: Any, **kw: Any) -> None:
                nonlocal unlink_attempts
                if p == err_f and unlink_attempts < 2:
                    unlink_attempts += 1
                    raise PermissionError(13, "WinError 32 simulated")
                return orig_unlink(p, *a, **kw)

            try:
                with (
                    mock.patch.object(sys, "platform", "win32"),
                    mock.patch.object(subprocess, "run", side_effect=_fake_taskkill),
                    mock.patch.object(Path, "unlink", _flaky_unlink),
                ):
                    cdp._terminate_browser_process(real_sub, ws=None)
            finally:
                if real_sub.poll() is None:
                    real_sub.kill()
                    real_sub.wait(timeout=2)

            self.assertEqual(call_seq, [f"taskkill:{real_sub.pid}"])
            self.assertEqual(unlink_attempts, 2)
            self.assertFalse(err_f.exists())

    def test_tighten_win32_user_acl_qualifies_userdomain(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "cdp-profile"
            d.mkdir()
            f = Path(td) / "cookie.txt"
            f.write_text("x", encoding="utf-8")
            calls: list[list[str]] = []

            def _fake_run(cmd: list[str], **kw: Any) -> Any:
                calls.append(cmd)
                return subprocess.CompletedProcess(cmd, 0, b"", b"")

            with (
                mock.patch.object(sys, "platform", "win32"),
                mock.patch.object(subprocess, "run", side_effect=_fake_run),
            ):
                with mock.patch.dict(os.environ, {"USERNAME": "monet", "USERDOMAIN": "MONET"}, clear=False):
                    ga._tighten_win32_user_acl(d)
                    ga._tighten_win32_user_acl(f)
                with mock.patch.dict(os.environ, {"USERNAME": "monet", "USERDOMAIN": ""}, clear=False):
                    ga._tighten_win32_user_acl(f)
                with mock.patch.dict(os.environ, {"USERNAME": r"CORP\alice", "USERDOMAIN": "MONET"}, clear=False):
                    ga._tighten_win32_user_acl(f)

            self.assertEqual(
                [c[-1] for c in calls],
                [r"MONET\monet:(OI)(CI)F", r"MONET\monet:F", "monet:F", r"CORP\alice:F"],
            )


if __name__ == "__main__":
    unittest.main()
