#!/usr/bin/env python3
from __future__ import annotations

import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import account_pool as ap  # noqa: E402
import agx_cli as ga  # noqa: E402
import vertex_gateway as vg  # noqa: E402


def _make_account(base_dir: Path, name: str, authuser: str) -> None:
    d = ap.get_account_dir(name, base_dir)
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    (d / "cookie.txt").write_text(f"__Secure-1PSID=psid_{name}; SAPISID=sapisid_{name}\n", encoding="utf-8")
    (d / "session_state.json").write_text(
        json.dumps(
            {
                "logged_in": True,
                "email": f"{name}@example.com",
                "authuser": authuser,
                "rpc_prefix": f"/u/{authuser}/_/BardChatUi" if authuser != "0" else "/_/BardChatUi",
                "graphql_xsrf": f"xsrf_{name}",
                "available_models": [
                    {
                        "id": "gemini-4-hydrogen",
                        "mode_category": "MODE_CATEGORY_PRO",
                        "mode_id": "0123456789abcdef",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


class GatewayFailoverTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="agx_gw_failover_")
        self.base_dir = Path(self._tmp.name)
        os.chmod(self.base_dir, 0o700)
        self._orig_base_dir = ga.BASE_DIR
        self._orig_cookie_file = ga.COOKIE_FILE
        self._orig_state_file = ga.STATE_FILE
        self._orig_lock_file = ga.STATE_LOCK_FILE
        self._orig_env_file = ga.ENV_FILE
        ga.BASE_DIR = self.base_dir
        ga.COOKIE_FILE = self.base_dir / "cookie.txt"
        ga.STATE_FILE = self.base_dir / "session_state.json"
        ga.STATE_LOCK_FILE = self.base_dir / ".session_state.lock"
        ga.ENV_FILE = self.base_dir / "session.env"
        ap.clear_all_cooldowns()

        _make_account(self.base_dir, "acc1", "0")
        _make_account(self.base_dir, "acc2", "1")
        ap.save_pool_config(
            {
                "active": "acc1",
                "accounts": [
                    {"name": "acc1", "email": "acc1@example.com", "authuser": "0", "enabled": True},
                    {"name": "acc2", "email": "acc2@example.com", "authuser": "1", "enabled": True},
                ],
            },
            self.base_dir,
        )

        self.api_key = "AQ.test_gateway_key"
        cfg = {
            "host": "127.0.0.1",
            "port": 0,
            "project": "agx-local",
            "location": "global",
            "api_version": "v1beta1",
            "keys": [{"id": "k1", "name": "test", "key": self.api_key, "enabled": True}],
        }
        store = vg._LiveRuntimeStore(cfg)
        self.server = vg.VertexThreadingHTTPServer(("127.0.0.1", 0), store)
        self.port = int(self.server.server_port)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2.0)
        ap.clear_all_cooldowns()
        ga.BASE_DIR = self._orig_base_dir
        ga.COOKIE_FILE = self._orig_cookie_file
        ga.STATE_FILE = self._orig_state_file
        ga.STATE_LOCK_FILE = self._orig_lock_file
        ga.ENV_FILE = self._orig_env_file
        self._tmp.cleanup()

    def _post(self, path: str, payload: dict[str, Any]) -> tuple[int, bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(
                "POST",
                path,
                body=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                },
            )
            resp = conn.getresponse()
            return resp.status, resp.read()
        finally:
            conn.close()

    def _get(self, path: str) -> tuple[int, dict[str, Any]]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request("GET", path, headers={"Authorization": f"Bearer {self.api_key}"})
            resp = conn.getresponse()
            return resp.status, json.loads(resp.read().decode("utf-8"))
        finally:
            conn.close()

    def test_health_reports_pool_accounts(self) -> None:
        status, data = self._get("/health")
        self.assertEqual(status, 200)
        self.assertEqual(data.get("accounts"), 2)
        self.assertTrue(data.get("loggedIn"))

    def test_openai_chat_failover_on_429_and_marks_cooldown(self) -> None:
        seen_accounts: list[str] = []

        def fake_stream(prompt: str, state: dict[str, Any], cookie_str: str, **kwargs: Any) -> dict[str, Any]:
            seen_accounts.append(str(state.get("_account_name") or ""))
            if state.get("_account_name") == "acc1":
                return {
                    "ok": False,
                    "http_status": "429",
                    "summary": {"errors": [{"code": 8, "message": "Resource has been exhausted"}], "phases": ["FAILED"]},
                }
            return {
                "ok": True,
                "http_status": "200",
                "summary": {"text": "OK_FROM_ACC2", "thoughts": [], "phases": ["COMPLETED"], "responseId": "r2"},
            }

        with mock.patch.object(ga, "stream_gemini_turn", side_effect=fake_stream):
            status, raw = self._post(
                "/v1/chat/completions",
                {"model": "gemini-4-hydrogen", "messages": [{"role": "user", "content": "hi"}], "stream": False},
            )
        self.assertEqual(status, 200)
        body = json.loads(raw.decode("utf-8"))
        self.assertEqual(body["choices"][0]["message"]["content"], "OK_FROM_ACC2")
        self.assertEqual(seen_accounts, ["acc1", "acc2"])
        cd = ap.get_cooldown_status()
        self.assertIn("acc1", cd)
        self.assertNotIn("acc2", cd)

    def test_streaming_pre_header_429_fails_over_cleanly(self) -> None:
        seen_accounts: list[str] = []

        def fake_stream(prompt: str, state: dict[str, Any], cookie_str: str, **kwargs: Any) -> dict[str, Any]:
            seen_accounts.append(str(state.get("_account_name") or ""))
            on_frame = kwargs.get("on_frame")
            if state.get("_account_name") == "acc1":
                return {
                    "ok": False,
                    "http_status": "429",
                    "summary": {"errors": [{"code": 8, "message": "Quota exceeded"}], "phases": ["FAILED"]},
                }
            if on_frame:
                on_frame({"text": "STREAM_OK", "thoughts": [], "phase": "COMPLETED", "responseId": "r2"}, {})
            return {
                "ok": True,
                "http_status": "200",
                "summary": {"text": "STREAM_OK", "thoughts": [], "phases": ["COMPLETED"], "responseId": "r2"},
            }

        with mock.patch.object(ga, "stream_gemini_turn", side_effect=fake_stream):
            status, raw = self._post(
                "/v1/chat/completions",
                {"model": "gemini-4-hydrogen", "messages": [{"role": "user", "content": "hi"}], "stream": True},
            )
        self.assertEqual(status, 200)
        text = raw.decode("utf-8")
        self.assertIn("STREAM_OK", text)
        self.assertEqual(seen_accounts, ["acc1", "acc2"])

    def test_streaming_mid_flight_failure_after_headers_committed_does_not_fail_over(self) -> None:
        seen_accounts: list[str] = []

        def fake_stream(prompt: str, state: dict[str, Any], cookie_str: str, **kwargs: Any) -> dict[str, Any]:
            seen_accounts.append(str(state.get("_account_name") or ""))
            on_frame = kwargs.get("on_frame")
            if on_frame:
                on_frame({"text": "PARTIAL", "thoughts": [], "phase": "GENERATING", "responseId": "r1"}, {})
            return {
                "ok": False,
                "http_status": "429",
                "summary": {"text": "PARTIAL", "errors": [{"code": 8, "message": "Mid-stream quota"}], "phases": ["FAILED"]},
            }

        with mock.patch.object(ga, "stream_gemini_turn", side_effect=fake_stream):
            status, raw = self._post(
                "/v1/chat/completions",
                {"model": "gemini-4-hydrogen", "messages": [{"role": "user", "content": "hi"}], "stream": True},
            )
        self.assertEqual(status, 200)
        self.assertIn("PARTIAL", raw.decode("utf-8"))
        self.assertEqual(seen_accounts, ["acc1"])

    def test_400_client_error_does_not_fail_over(self) -> None:
        seen_accounts: list[str] = []

        def fake_stream(*args: Any, **kwargs: Any) -> dict[str, Any]:
            seen_accounts.append("called")
            return {"ok": True, "http_status": "200", "summary": {"text": "SHOULD_NOT_RUN"}}

        with mock.patch.object(ga, "stream_gemini_turn", side_effect=fake_stream):
            status, _ = self._post(
                "/v1/chat/completions",
                {"model": "gemini-4-hydrogen", "messages": [], "stream": False},
            )
        self.assertEqual(status, 400)
        self.assertEqual(seen_accounts, [])
        self.assertEqual(ap.get_cooldown_status(), {})

    def test_scotty_upload_401_fails_over_to_next_account(self) -> None:
        upload_accounts: list[str] = []
        stream_accounts: list[str] = []

        def fake_upload(media_items: list[dict[str, Any]], state: dict[str, Any], cookie_str: str, **kwargs: Any) -> list[dict[str, Any]]:
            upload_accounts.append(str(state.get("_account_name") or ""))
            if state.get("_account_name") == "acc1":
                raise ga.ScottyUploadError(401, "Unauthorized upload")
            return [{"name": "img.png", "blob": {"fileType": "IMAGE", "mimeType": "image/png", "blobId": "b2"}}]

        def fake_stream(prompt: str, state: dict[str, Any], cookie_str: str, **kwargs: Any) -> dict[str, Any]:
            stream_accounts.append(str(state.get("_account_name") or ""))
            return {
                "ok": True,
                "http_status": "200",
                "summary": {"text": "IMG_OK", "thoughts": [], "phases": ["COMPLETED"], "responseId": "r2"},
            }

        tiny_png_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aK3cAAAAASUVORK5CYII="
        with mock.patch.object(ga, "upload_media_attachments", side_effect=fake_upload), mock.patch.object(
            ga, "stream_gemini_turn", side_effect=fake_stream
        ):
            status, raw = self._post(
                "/v1/responses",
                {
                    "model": "gemini-4-hydrogen",
                    "input": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "input_text", "text": "color?"},
                                {"type": "input_image", "image_url": f"data:image/png;base64,{tiny_png_b64}"},
                            ],
                        }
                    ],
                    "stream": False,
                },
            )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw.decode("utf-8"))["output_text"], "IMG_OK")
        self.assertEqual(upload_accounts, ["acc1", "acc2"])
        self.assertEqual(stream_accounts, ["acc2"])

    def test_vertex_and_anthropic_endpoints_fail_over(self) -> None:
        def fake_stream(prompt: str, state: dict[str, Any], cookie_str: str, **kwargs: Any) -> dict[str, Any]:
            if state.get("_account_name") == "acc1":
                return {
                    "ok": False,
                    "http_status": "502",
                    "summary": {"errors": [{"code": 14, "message": "Unavailable"}], "phases": ["FAILED"]},
                }
            return {
                "ok": True,
                "http_status": "200",
                "summary": {"text": "OK_MULTI", "thoughts": [], "phases": ["COMPLETED"], "responseId": "r2"},
            }

        with mock.patch.object(ga, "stream_gemini_turn", side_effect=fake_stream):
            st_v, raw_v = self._post(
                "/v1beta1/models/gemini-4-hydrogen:generateContent",
                {"contents": [{"role": "user", "parts": [{"text": "hi"}]}]},
            )
            ap.clear_all_cooldowns()
            st_a, raw_a = self._post(
                "/v1/messages",
                {"model": "gemini-4-hydrogen", "max_tokens": 64, "messages": [{"role": "user", "content": "hi"}]},
            )
        self.assertEqual(st_v, 200)
        self.assertIn("OK_MULTI", raw_v.decode("utf-8"))
        self.assertEqual(st_a, 200)
        self.assertIn("OK_MULTI", raw_a.decode("utf-8"))

    def test_vertex_stream_and_all_cooldown_fallback(self) -> None:
        ap.mark_account_cooldown("acc1", "429", seconds=120)
        ap.mark_account_cooldown("acc2", "429", seconds=30)
        seen: list[str] = []

        def fake_stream(prompt: str, state: dict[str, Any], cookie_str: str, **kwargs: Any) -> dict[str, Any]:
            name = str(state.get("_account_name") or "")
            seen.append(name)
            if name == "acc2":
                return {
                    "ok": False,
                    "http_status": "429",
                    "summary": {"errors": [{"code": 8, "message": "Still exhausted"}], "phases": ["FAILED"]},
                }
            on_frame = kwargs.get("on_frame")
            if on_frame:
                on_frame({"text": "VERTEX_SSE_OK", "thoughts": [], "phase": "COMPLETED", "responseId": "r1"}, {})
            return {
                "ok": True,
                "http_status": "200",
                "summary": {"text": "VERTEX_SSE_OK", "thoughts": [], "phases": ["COMPLETED"], "responseId": "r1"},
            }

        with mock.patch.object(ga, "stream_gemini_turn", side_effect=fake_stream):
            st, raw = self._post(
                "/v1beta1/models/gemini-4-hydrogen:streamGenerateContent?alt=sse",
                {"contents": [{"role": "user", "parts": [{"text": "hi"}]}]},
            )
        self.assertEqual(st, 200)
        self.assertIn("VERTEX_SSE_OK", raw.decode("utf-8"))
        self.assertEqual(seen, ["acc2", "acc1"])

    def test_pro_model_skips_plus_account_and_models_endpoint_merges_pool(self) -> None:
        plus_models = [
            {"id": "8c46e95b1a07cecc", "mode_category": "MODE_CATEGORY_FLASH_LITE", "title": "Auto"},
            {"id": "56fdd199312815e2", "mode_category": "MODE_CATEGORY_FAST", "title": "4 Hydrogen"},
        ]
        pro_models = plus_models + [
            {"id": "e6fa609c3fa255c0", "mode_category": "MODE_CATEGORY_PRO", "title": "Neon"},
        ]
        for nm, au, mods in (("acc1", "0", plus_models), ("acc2", "1", pro_models)):
            d = ap.get_account_dir(nm, self.base_dir)
            (d / "session_state.json").write_text(
                json.dumps({"logged_in": True, "email": f"{nm}@example.com", "authuser": au, "available_models": mods}),
                encoding="utf-8",
            )

        st_m, raw_m = self._get("/v1/models")
        self.assertEqual(st_m, 200)
        ids = {item["id"] for item in raw_m.get("data", [])}
        self.assertIn("gemini-4-neon-xhigh", ids)

        seen: list[str] = []

        def fake_stream(prompt: str, state: dict[str, Any], cookie_str: str, **kwargs: Any) -> dict[str, Any]:
            seen.append(str(state.get("_account_name") or ""))
            return {
                "ok": True,
                "http_status": "200",
                "summary": {"text": "PRO_ONLY_OK", "thoughts": [], "phases": ["COMPLETED"], "responseId": "r1"},
            }

        with mock.patch.object(ga, "stream_gemini_turn", side_effect=fake_stream):
            st, raw = self._post(
                "/v1/chat/completions",
                {"model": "gemini-4-neon-xhigh", "messages": [{"role": "user", "content": "hi"}], "stream": False},
            )
        self.assertEqual(st, 200)
        self.assertEqual(seen, ["acc2"])


if __name__ == "__main__":
    unittest.main()
