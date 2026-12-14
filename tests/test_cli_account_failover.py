#!/usr/bin/env python3
from __future__ import annotations

import io
import json
import os
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import account_pool as ap  # noqa: E402
import agx_cli as ga  # noqa: E402
import chrome_cookie as cc  # noqa: E402


class CliAccountFailoverTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="agx_cli_acct_")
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

    def tearDown(self) -> None:
        ap.clear_all_cooldowns()
        ga.BASE_DIR = self._orig_base_dir
        ga.COOKIE_FILE = self._orig_cookie_file
        ga.STATE_FILE = self._orig_state_file
        ga.STATE_LOCK_FILE = self._orig_lock_file
        ga.ENV_FILE = self._orig_env_file
        self._tmp.cleanup()

    def _fake_sync(
        self,
        cookie_file: Path | None = None,
        allow_unauth: bool = False,
        show_secrets: bool = False,
        authuser_override: str | None = None,
        palette: Any = None,
        quiet: bool = False,
        state_file: Path | None = None,
        write_env: bool = True,
    ) -> dict[str, Any]:
        au = str(authuser_override or "0")
        st = {
            "synced_at": "2026-12-14 22:10:00",
            "logged_in": True,
            "email": f"user{au}@example.com",
            "authuser": au,
            "rpc_prefix": f"/u/{au}/_/BardChatUi" if au != "0" else "/_/BardChatUi",
            "graphql_xsrf": f"xsrf_{au}",
            "available_models": [{"id": "gemini-4-hydrogen", "mode_category": "MODE_CATEGORY_PRO", "mode_id": "0123456789abcdef"}],
        }
        if state_file is not None:
            ga.save_state(st, state_file)
        return st

    def test_account_cli_add_list_use_remove(self) -> None:
        with mock.patch.object(ga, "perform_sync", side_effect=self._fake_sync):
            rc1 = ga.main(["account", "add", "u0", "--cookie-text", "__Secure-1PSID=p0; SAPISID=s0", "--authuser", "0"])
            rc2 = ga.main(["account", "add", "u1", "--cookie-text", "__Secure-1PSID=p1; SAPISID=s1", "--authuser", "1"])
        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)

        d0 = ap.get_account_dir("u0", self.base_dir)
        self.assertEqual(stat.S_IMODE(d0.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE((d0 / "cookie.txt").stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE((d0 / "session_state.json").stat().st_mode), 0o600)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_list = ga.main(["account", "list", "--json"])
        self.assertEqual(rc_list, 0)
        listed = json.loads(buf.getvalue())
        self.assertEqual(listed["active"], "u0")
        self.assertEqual([a["name"] for a in listed["accounts"]], ["u0", "u1"])

        rc_use = ga.main(["account", "use", "u1"])
        self.assertEqual(rc_use, 0)
        self.assertEqual(ap.load_pool_config(self.base_dir)["active"], "u1")

        rc_rm = ga.main(["account", "remove", "u0"])
        self.assertEqual(rc_rm, 0)
        self.assertFalse(d0.exists())
        self.assertEqual([a["name"] for a in ap.load_pool_config(self.base_dir)["accounts"]], ["u1"])

    def test_account_refresh_preserves_previous_jar_on_failure(self) -> None:
        with mock.patch.object(ga, "perform_sync", side_effect=self._fake_sync):
            ga.main(["account", "add", "u0", "--cookie-text", "__Secure-1PSID=old; SAPISID=old", "--authuser", "0"])
        d0 = ap.get_account_dir("u0", self.base_dir)
        cfg = ap.load_pool_config(self.base_dir)
        cfg["accounts"][0]["browser"] = "browseros"
        cfg["accounts"][0]["profile"] = "Default"
        ap.save_pool_config(cfg, self.base_dir)

        with mock.patch.object(cc, "scan_chrome_google_sessions", side_effect=RuntimeError("browser locked")):
            rc_fail = ga.main(["account", "refresh", "u0"])
        self.assertEqual(rc_fail, 1)
        self.assertIn("__Secure-1PSID=old", (d0 / "cookie.txt").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((d0 / "session_state.json").read_text(encoding="utf-8"))["graphql_xsrf"], "xsrf_0")

    def test_stream_gemini_turn_with_failover_and_media_reupload(self) -> None:
        with mock.patch.object(ga, "perform_sync", side_effect=self._fake_sync):
            ga.main(["account", "add", "u0", "--cookie-text", "__Secure-1PSID=p0; SAPISID=s0", "--authuser", "0"])
            ga.main(["account", "add", "u1", "--cookie-text", "__Secure-1PSID=p1; SAPISID=s1", "--authuser", "1"])

        upload_accts: list[str] = []
        stream_accts: list[str] = []

        def fake_upload(media_items: list[dict[str, Any]], state: dict[str, Any], cookie_str: str, **kwargs: Any) -> list[dict[str, Any]]:
            name = str(state.get("_account_name") or "")
            upload_accts.append(name)
            return [{"name": "img.png", "blob": {"fileType": "IMAGE", "mimeType": "image/png", "blobId": f"blob_{name}"}}]

        def fake_stream(prompt: str, state: dict[str, Any], cookie_str: str, **kwargs: Any) -> dict[str, Any]:
            name = str(state.get("_account_name") or "")
            stream_accts.append(name)
            if name == "u0":
                return {
                    "ok": False,
                    "http_status": "429",
                    "summary": {"errors": [{"code": 8, "message": "Quota exhausted"}], "phases": ["FAILED"]},
                }
            return {
                "ok": True,
                "http_status": "200",
                "summary": {"text": "OK_U1", "thoughts": [], "phases": ["COMPLETED"]},
            }

        media = [{"kind": "image", "mime_type": "image/png", "filename": "img.png", "data": b"png"}]
        with mock.patch.object(ga, "upload_media_attachments", side_effect=fake_upload), mock.patch.object(
            ga, "stream_gemini_turn", side_effect=fake_stream
        ):
            res = ga.stream_gemini_turn_with_failover("hello", {}, "", media_items=media)

        self.assertTrue(res["ok"])
        self.assertEqual(res["summary"]["text"], "OK_U1")
        self.assertEqual(res["account"], "u1")
        self.assertEqual(upload_accts, ["u0", "u1"])
        self.assertEqual(stream_accts, ["u0", "u1"])
        self.assertIn("u0", ap.get_cooldown_status())

    def test_stream_failover_stops_after_emitted_output_or_400(self) -> None:
        with mock.patch.object(ga, "perform_sync", side_effect=self._fake_sync):
            ga.main(["account", "add", "u0", "--cookie-text", "__Secure-1PSID=p0; SAPISID=s0", "--authuser", "0"])
            ga.main(["account", "add", "u1", "--cookie-text", "__Secure-1PSID=p1; SAPISID=s1", "--authuser", "1"])

        seen: list[str] = []

        def fake_stream_emitted(prompt: str, state: dict[str, Any], cookie_str: str, **kwargs: Any) -> dict[str, Any]:
            seen.append(str(state.get("_account_name") or ""))
            if kwargs.get("on_frame"):
                kwargs["on_frame"]({"text": "partial", "thoughts": [], "phase": "GENERATING"}, {})
            return {
                "ok": False,
                "http_status": "429",
                "summary": {"text": "partial", "errors": [{"code": 8, "message": "Mid-stream 429"}]},
            }

        with mock.patch.object(ga, "stream_gemini_turn", side_effect=fake_stream_emitted):
            res = ga.stream_gemini_turn_with_failover("hello", {}, "", on_frame=lambda _s, _r: None)
        self.assertFalse(res["ok"])
        self.assertEqual(seen, ["u0"])

        ap.clear_all_cooldowns()
        seen.clear()

        def fake_stream_400(prompt: str, state: dict[str, Any], cookie_str: str, **kwargs: Any) -> dict[str, Any]:
            seen.append(str(state.get("_account_name") or ""))
            return {"ok": False, "http_status": "400", "summary": {}}

        with mock.patch.object(ga, "stream_gemini_turn", side_effect=fake_stream_400):
            res400 = ga.stream_gemini_turn_with_failover("hello", {}, "")
        self.assertFalse(res400["ok"])
        self.assertEqual(seen, ["u0"])


if __name__ == "__main__":
    unittest.main()
