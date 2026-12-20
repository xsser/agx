#!/usr/bin/env python3
"""Unit tests for MCP in-process worker pool, HTTPS keep-alive, wait_seconds, and proactive CDP refresh."""

from __future__ import annotations

import datetime
import http.client
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import agx_cli as ga  # noqa: E402
import mcp_server as ms  # noqa: E402


class _FakeSock:
    def __init__(self) -> None:
        self.timeout: float | None = None
        self.closed = False

    def settimeout(self, t: float) -> None:
        self.timeout = t

    def close(self) -> None:
        self.closed = True


class _FakeResponse:
    def __init__(self, status: int, chunks: list[bytes], *, will_close: bool = False, fail_after_first: bool = False) -> None:
        self.status = status
        self._chunks = list(chunks)
        self.will_close = will_close
        self._fail_after_first = fail_after_first
        self._closed = False
        self._sent_count = 0

    def read1(self, _n: int = 65536) -> bytes:
        if self._fail_after_first and self._sent_count >= 1:
            raise http.client.RemoteDisconnected("stream dropped mid-body")
        if not self._chunks:
            return b""
        self._sent_count += 1
        return self._chunks.pop(0)

    def read(self, n: int = 65536) -> bytes:
        return self.read1(n)

    def close(self) -> None:
        self._closed = True

    def isclosed(self) -> bool:
        return self._closed


class _FakeHTTPSConnection:
    def __init__(self, host: str, port: int, timeout: float = 10.0, context: object = None, *, behaviors: list[object] | None = None) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.context = context
        self.sock = _FakeSock()
        self.requests = 0
        self.closed = False
        self._behaviors = behaviors if behaviors is not None else []

    def request(self, _method: str, _target: str, body: bytes | None = None, headers: dict[str, str] | None = None) -> None:
        self.requests += 1
        if self._behaviors and isinstance(self._behaviors[0], BaseException):
            raise self._behaviors.pop(0)

    def getresponse(self) -> _FakeResponse:
        if self._behaviors:
            item = self._behaviors.pop(0)
            if isinstance(item, BaseException):
                raise item
            return item  # type: ignore[return-value]
        return _FakeResponse(200, [b'[{"ok": true}]\n'])

    def close(self) -> None:
        self.closed = True
        if self.sock is not None:
            self.sock.close()
            self.sock = None


class TestMcpPerfAndCdpRefresh(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="agx_mcp_perf_test_")
        self._orig_base = ga.BASE_DIR
        self._orig_cookie = ga.COOKIE_FILE
        self._orig_state = ga.STATE_FILE
        self._orig_env = ga.ENV_FILE
        ga.BASE_DIR = Path(self._tmp.name)
        ga.COOKIE_FILE = ga.BASE_DIR / "cookie.txt"
        ga.STATE_FILE = ga.BASE_DIR / "session_state.json"
        ga.ENV_FILE = ga.BASE_DIR / "session.env"
        ms.shutdown_mcp_runtime()
        ms._HTTP_POOL._stats = {"created": 0, "reused": 0, "retries": 0, "closed": 0}
        ms._SHUTDOWN_EVENT.clear()

    def tearDown(self) -> None:
        ms.shutdown_mcp_runtime()
        ga.BASE_DIR = self._orig_base
        ga.COOKIE_FILE = self._orig_cookie
        ga.STATE_FILE = self._orig_state
        ga.ENV_FILE = self._orig_env
        self._tmp.cleanup()

    def test_inproc_worker_event_wakeup_no_subprocess(self) -> None:
        task_id = "gt_1700000001_evt00001"
        tok = "tok_evt_1"
        with ms._task_flock(task_id):
            ms._write_task_unlocked(
                task_id,
                {
                    "task_id": task_id,
                    "status": "running",
                    "worker_pid": 0,
                    "worker_create_time": 0,
                    "worker_token": tok,
                    "round_started_ts": time.time(),
                    "pending_request": {"prompt": "hi"},
                },
            )

        def _fast_exec(tid: str, wtok: str, *, cancel_event: threading.Event | None = None) -> int:
            time.sleep(0.03)
            with ms._task_flock(tid):
                cur = ms._read_task_unlocked(tid) or {}
                cur["status"] = "completed"
                cur["display_text"] = "fast-ok"
                cur["worker_pid"] = 0
                cur["worker_token"] = wtok
                ms._write_task_unlocked(tid, cur)
            return 0

        with (
            mock.patch.object(ms, "_spawn_detached_subprocess", side_effect=AssertionError("must not spawn subprocess")),
            mock.patch.object(ms, "_execute_task_round", side_effect=_fast_exec),
        ):
            pid = ms._spawn_detached_worker(task_id, tok)
            self.assertEqual(pid, os.getpid())
            t0 = time.monotonic()
            res = ms._wait_task_briefly(task_id, 5.0)
            elapsed = time.monotonic() - t0

        self.assertEqual(res["status"], "completed")
        self.assertEqual(res["display_text"], "fast-ok")
        # Event wakeup returns well below the old 400ms file-polling cadence
        self.assertLess(elapsed, 0.25)

    def test_cancel_inproc_never_kills_self_pid(self) -> None:
        task_id = "gt_1700000002_can00001"
        tok = "tok_cancel_1"
        started = threading.Event()
        saw_cancel = threading.Event()

        with ms._task_flock(task_id):
            ms._write_task_unlocked(
                task_id,
                {
                    "task_id": task_id,
                    "status": "running",
                    "worker_pid": os.getpid(),
                    "worker_create_time": 0,
                    "worker_token": tok,
                    "round_started_ts": time.time(),
                    "pending_request": {"prompt": "slow"},
                },
            )

        def _slow_exec(_tid: str, _wtok: str, *, cancel_event: threading.Event | None = None) -> int:
            started.set()
            assert cancel_event is not None
            if cancel_event.wait(timeout=3.0):
                saw_cancel.set()
            return 0

        with (
            mock.patch.object(ms, "_execute_task_round", side_effect=_slow_exec),
            mock.patch.object(os, "kill", side_effect=AssertionError("must never os.kill self")),
        ):
            pid = ms._spawn_detached_worker(task_id, tok)
            with ms._task_flock(task_id):
                cur = ms._read_task_unlocked(task_id) or {}
                cur["worker_pid"] = pid
                ms._write_task_unlocked(task_id, cur)
            self.assertTrue(started.wait(timeout=2.0))
            out = ms._tool_task_cancel({"task_id": task_id})
            self.assertTrue(saw_cancel.wait(timeout=2.0))

        self.assertEqual(out["status"], "cancelled")
        self.assertTrue(out["signal_sent"])

    def test_http_pool_reuses_and_retries_once_on_stale_socket(self) -> None:
        created_conns: list[_FakeHTTPSConnection] = []
        behaviors_by_conn = [
            [_FakeResponse(200, [b'[{"id":1}]'])],  # conn 1, req 1 -> succeeds, released to pool
            [http.client.RemoteDisconnected("idle close")],  # conn 1, req 2 -> stale socket error
            [_FakeResponse(200, [b'[{"id":2}]'])],  # conn 2, retry -> succeeds
        ]

        def _conn_factory(host: str, port: int, timeout: float = 10.0, context: object = None) -> _FakeHTTPSConnection:
            # First conn gets behaviors 0 and 1 (reused then stale); second conn gets behavior 2
            if not created_conns:
                b = behaviors_by_conn[0] + behaviors_by_conn[1]
            else:
                b = list(behaviors_by_conn[2])
            c = _FakeHTTPSConnection(host, port, timeout=timeout, context=context, behaviors=b)
            created_conns.append(c)
            return c

        with (
            mock.patch.object(http.client, "HTTPSConnection", side_effect=_conn_factory),
            mock.patch.object(ga, "_get_configured_proxy", return_value=""),
            mock.patch.object(ms, "_ORIG_STREAM_HTTP_RAW_CALLBACK", None),
        ):
            r1 = ms._pooled_stream_http_raw_callback(
                "https://gemini.google.com/_/BardChatUi/graphql",
                ["Content-Type: application/json"],
                "{}",
                10,
            )
            r2 = ms._pooled_stream_http_raw_callback(
                "https://gemini.google.com/_/BardChatUi/graphql",
                ["Content-Type: application/json"],
                "{}",
                10,
            )

        self.assertEqual(r1[0], "200")
        self.assertEqual(r2[0], "200")
        self.assertEqual(len(created_conns), 2)
        stats = ms._HTTP_POOL.stats()
        self.assertEqual(stats["reused"], 1)
        self.assertEqual(stats["retries"], 1)
        self.assertEqual(stats["created"], 2)

    def test_http_pool_does_not_retry_after_streaming_starts(self) -> None:
        conns: list[_FakeHTTPSConnection] = []

        def _conn_factory(host: str, port: int, timeout: float = 10.0, context: object = None) -> _FakeHTTPSConnection:
            c = _FakeHTTPSConnection(
                host,
                port,
                timeout=timeout,
                context=context,
                behaviors=[_FakeResponse(200, [b'[{"partial":1}]'], fail_after_first=True)],
            )
            conns.append(c)
            return c

        with (
            mock.patch.object(http.client, "HTTPSConnection", side_effect=_conn_factory),
            mock.patch.object(ga, "_get_configured_proxy", return_value=""),
            mock.patch.object(ms, "_ORIG_STREAM_HTTP_RAW_CALLBACK", None),
        ):
            res = ms._pooled_stream_http_raw_callback(
                "https://gemini.google.com/_/BardChatUi/graphql",
                ["Content-Type: application/json"],
                "{}",
                10,
            )

        # Must not double-send the request after bytes were already received
        self.assertEqual(len(conns), 1)
        self.assertEqual(conns[0].requests, 1)
        self.assertEqual(res[0], "200")
        self.assertIn("RemoteDisconnected", res[4])

    def test_wait_seconds_limits_and_schema_preservation(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("AGX_MCP_MAX_WAIT_SECONDS", None)
            self.assertEqual(ms._get_max_wait_seconds(), 45.0)
        with mock.patch.dict(os.environ, {"AGX_MCP_MAX_WAIT_SECONDS": "85"}, clear=False):
            self.assertEqual(ms._get_max_wait_seconds(), 85.0)
        with mock.patch.dict(os.environ, {"AGX_MCP_MAX_WAIT_SECONDS": "999"}, clear=False):
            self.assertEqual(ms._get_max_wait_seconds(), 90.0)

        relay_tool = next(t for t in ms.TOOL_DEFINITIONS if t["name"] == "agx_relay_chat")
        schema = relay_tool["inputSchema"]
        self.assertEqual(schema["required"], ["prompt"])
        self.assertFalse(schema["additionalProperties"])
        ws = schema["properties"]["wait_seconds"]
        self.assertEqual(ws["type"], "number")
        self.assertEqual(ws["default"], 45)
        self.assertEqual(ws["maximum"], 90)

    def test_proactive_cdp_refresh_guards_and_error_safety(self) -> None:
        import cdp_cookie as _cdp

        stale_ts = (datetime.datetime.now() - datetime.timedelta(minutes=25)).strftime("%Y-%m-%d %H:%M:%S")
        fresh_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 1) Non-CDP mode skips
        with (
            mock.patch.object(ga, "load_state", return_value={"cookie_source": {"mode": "manual"}, "synced_at": stale_ts}),
            mock.patch.object(_cdp, "try_auto_refresh_from_cdp") as m_ref,
        ):
            self.assertFalse(ms._proactive_cdp_refresh_once())
            m_ref.assert_not_called()

        # 2) Recently synced skips
        with (
            mock.patch.object(ga, "load_state", return_value={"cookie_source": {"mode": "cdp"}, "synced_at": fresh_ts}),
            mock.patch.object(_cdp, "try_auto_refresh_from_cdp") as m_ref,
        ):
            self.assertFalse(ms._proactive_cdp_refresh_once())
            m_ref.assert_not_called()

        # 3) Active in-process task skips
        ev = threading.Event()
        with ms._INPROC_TASKS_LOCK:
            ms._INPROC_TASKS["gt_busy"] = {"token": "t", "done": ev, "cancel": threading.Event(), "future": None}
        try:
            with (
                mock.patch.object(ga, "load_state", return_value={"cookie_source": {"mode": "cdp"}, "synced_at": stale_ts}),
                mock.patch.object(_cdp, "try_auto_refresh_from_cdp") as m_ref,
            ):
                self.assertFalse(ms._proactive_cdp_refresh_once())
                m_ref.assert_not_called()
        finally:
            ev.set()
            with ms._INPROC_TASKS_LOCK:
                ms._INPROC_TASKS.pop("gt_busy", None)

        # 4) Lock contention skips without blocking or duplicating Chrome
        self.assertTrue(ms._AUTH_REFRESH_LOCK.acquire(blocking=False))
        try:
            with (
                mock.patch.object(ga, "load_state", return_value={"cookie_source": {"mode": "cdp"}, "synced_at": stale_ts}),
                mock.patch.object(_cdp, "try_auto_refresh_from_cdp") as m_ref,
            ):
                self.assertFalse(ms._proactive_cdp_refresh_once())
                m_ref.assert_not_called()
        finally:
            ms._AUTH_REFRESH_LOCK.release()

        # 5) Idle + stale + unlocked runs refresh cleanly
        with (
            mock.patch.object(ga, "load_state", return_value={"cookie_source": {"mode": "cdp"}, "synced_at": stale_ts}),
            mock.patch.object(_cdp, "try_auto_refresh_from_cdp", return_value=(True, "SID=1", {})) as m_ref,
        ):
            self.assertTrue(ms._proactive_cdp_refresh_once())
            m_ref.assert_called_once()

        # 6) Transient error is swallowed gracefully
        with (
            mock.patch.object(ga, "load_state", return_value={"cookie_source": {"mode": "cdp"}, "synced_at": stale_ts}),
            mock.patch.object(_cdp, "try_auto_refresh_from_cdp", side_effect=RuntimeError("chrome crash")),
        ):
            self.assertFalse(ms._proactive_cdp_refresh_once())

    def test_shutdown_stops_threads_and_closes_pool(self) -> None:
        ms._activate_mcp_runtime()
        self.assertIs(ga._stream_http_raw_callback, ms._pooled_stream_http_raw_callback)
        ms._get_worker_executor()
        fake_conn = _FakeHTTPSConnection("gemini.google.com", 443)
        ms._HTTP_POOL.release("gemini.google.com", 443, fake_conn)
        with mock.patch.dict(os.environ, {"AGX_MCP_CDP_REFRESH_INTERVAL_SECONDS": "60"}, clear=False):
            ms._start_proactive_cdp_refresh_thread()
            self.assertIsNotNone(ms._CDP_REFRESH_THREAD)
            assert ms._CDP_REFRESH_THREAD is not None
            self.assertTrue(ms._CDP_REFRESH_THREAD.is_alive())
            ms.shutdown_mcp_runtime(join_timeout=2.0)
        self.assertTrue(fake_conn.closed)
        self.assertIsNone(ms._WORKER_EXECUTOR)
        self.assertIsNone(ms._CDP_REFRESH_THREAD)
        self.assertIsNot(ga._stream_http_raw_callback, ms._pooled_stream_http_raw_callback)


if __name__ == "__main__":
    unittest.main()
