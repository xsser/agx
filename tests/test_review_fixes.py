#!/usr/bin/env python3
from __future__ import annotations

import io
import json
import os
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
import interactive_support as isup  # noqa: E402
import mcp_server as ms  # noqa: E402


class ReviewFixesTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="agx_revfix_")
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

        # Root auth present & logged in
        ga.write_secret_file(ga.COOKIE_FILE, "__Secure-1PSID=root; SAPISID=rootsig\n")
        ga.write_secret_file(
            ga.STATE_FILE,
            json.dumps(
                {
                    "logged_in": True,
                    "email": "root@example.com",
                    "authuser": "0",
                    "rpc_prefix": "/_/BardChatUi",
                    "graphql_xsrf": "root_xsrf",
                    "available_models": [
                        {"id": "8c46e95b1a07cecc", "mode_category": "MODE_CATEGORY_FLASH_LITE", "title": "Auto"}
                    ],
                }
            ),
        )

    def tearDown(self) -> None:
        ap.clear_all_cooldowns()
        ga.BASE_DIR = self._orig_base_dir
        ga.COOKIE_FILE = self._orig_cookie_file
        ga.STATE_FILE = self._orig_state_file
        ga.STATE_LOCK_FILE = self._orig_lock_file
        ga.ENV_FILE = self._orig_env_file
        self._tmp.cleanup()

    def _write_pool_account(self, name: str, authuser: str, models: list[dict[str, Any]]) -> Path:
        d = ap.get_account_dir(name)
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)
        (d / "cookie.txt").write_text(f"__Secure-1PSID=psid_{name}; SAPISID=sapisid_{name}\n", encoding="utf-8")
        (d / "session_state.json").write_text(
            json.dumps(
                {
                    "logged_in": True,
                    "synced_at": "2026-12-14 22:30:00",
                    "email": f"{name}@example.com",
                    "authuser": authuser,
                    "rpc_prefix": f"/u/{authuser}/_/BardChatUi" if authuser != "0" else "/_/BardChatUi",
                    "graphql_xsrf": f"xsrf_{name}",
                    "available_models": models,
                }
            ),
            encoding="utf-8",
        )
        return d

    def test_load_initial_auth_prefers_active_pool_account_and_merges_models(self) -> None:
        plus_models = [
            {"id": "8c46e95b1a07cecc", "mode_category": "MODE_CATEGORY_FLASH_LITE", "title": "Auto"},
            {"id": "56fdd199312815e2", "mode_category": "MODE_CATEGORY_FAST", "title": "4 Hydrogen"},
        ]
        pro_models = plus_models + [
            {"id": "e6fa609c3fa255c0", "mode_category": "MODE_CATEGORY_PRO", "title": "Neon"},
        ]
        self._write_pool_account("acc-plus", "0", plus_models)
        self._write_pool_account("acc-pro", "1", pro_models)
        ap.save_pool_config(
            {
                "active": "acc-plus",
                "accounts": [
                    {"name": "acc-plus", "enabled": True},
                    {"name": "acc-pro", "enabled": True},
                ],
            }
        )
        ck, st = ga._load_initial_auth_with_pool()
        self.assertIn("psid_acc-plus", ck)
        self.assertEqual(st.get("_account_name"), "acc-plus")
        cats = {m.get("mode_category") for m in st.get("available_models", [])}
        self.assertIn("MODE_CATEGORY_PRO", cats)
        self.assertIn("MODE_CATEGORY_FLASH_LITE", cats)

    def test_hydrate_summary_persists_to_account_state_file_only(self) -> None:
        acct_dir = self._write_pool_account("acc1", "1", [])
        ck, st = ap.load_account_auth("acc1")
        root_before = ga.STATE_FILE.read_text(encoding="utf-8")
        # Trigger persist path without network hydration: needs_card_hydration false, but monkeypatch needs_card_hydration True
        summary = {"conversationId": "c_abc", "requestId": "r_1", "responseId": "resp_1", "text": "hi"}
        with mock.patch.object(isup, "needs_card_hydration", return_value=True), mock.patch.object(
            isup, "fetch_conversation_turns", return_value=[{"assistant_text": "hi", "requestId": "r_1", "responseId": "resp_1"}]
        ):
            isup.hydrate_summary_interactive_prompts(summary, st, ck, persist_conversation=True, wait_for_completion_seconds=0)
        self.assertEqual(ga.STATE_FILE.read_text(encoding="utf-8"), root_before)
        saved_acct = json.loads((acct_dir / "session_state.json").read_text(encoding="utf-8"))
        self.assertEqual(saved_acct.get("last_conversation", {}).get("conversationId"), "c_abc")

    def test_fetch_account_conversations_uses_account_state_and_cookie_paths(self) -> None:
        acct_dir = self._write_pool_account("acc1", "1", [])
        ck, st = ap.load_account_auth("acc1")
        captured: dict[str, Any] = {}

        def fake_sync(**kwargs: Any) -> dict[str, Any]:
            captured.update(kwargs)
            return {"logged_in": True, "snlm0e": "new_snlm0e"}

        with mock.patch.object(ga, "perform_sync", side_effect=fake_sync), mock.patch.object(
            ga, "call_batchexecute", return_value=("200", [])
        ):
            isup.fetch_account_conversations(st, ck, limit=10, include_all=False, timeout=5)
        self.assertEqual(Path(captured.get("cookie_file")), acct_dir / "cookie.txt")
        self.assertEqual(Path(captured.get("state_file")), acct_dir / "session_state.json")

    def test_mcp_auth_status_uses_pool_account(self) -> None:
        models = [{"id": "e6fa609c3fa255c0", "mode_category": "MODE_CATEGORY_PRO", "title": "Neon"}]
        self._write_pool_account("acc-pro", "1", models)
        ap.save_pool_config({"active": "acc-pro", "accounts": [{"name": "acc-pro", "enabled": True}]})
        res = ms._tool_auth_status({})
        self.assertTrue(res.get("logged_in"))
        self.assertEqual(res.get("authuser"), "1")
        self.assertTrue(any(m["category"] == "MODE_CATEGORY_PRO" for m in res.get("available_models", [])))

    def test_try_auto_refresh_restores_cookie_and_state_on_all_failures(self) -> None:
        acct_dir = self._write_pool_account("acc1", "1", [])
        ga.write_secret_file(acct_dir / "cookie.txt", "__Secure-1PSID=good_old; SAPISID=goods\n")
        (acct_dir / "session_state.json").write_text(
            json.dumps({"logged_in": True, "authuser": "1", "cookie_source": {"mode": "chrome", "browser": "browseros", "profile_id": "Default"}}),
            encoding="utf-8",
        )
        ck, st = ap.load_account_auth("acc1")
        old_cookie_text = (acct_dir / "cookie.txt").read_text(encoding="utf-8")
        old_state_text = (acct_dir / "session_state.json").read_text(encoding="utf-8")

        def fake_perform_sync(**kwargs: Any) -> dict[str, Any]:
            # Simulate perform_sync overwriting state file with failed login
            sf = kwargs.get("state_file")
            if sf:
                Path(sf).write_text(json.dumps({"logged_in": False}), encoding="utf-8")
            return {"logged_in": False}

        with mock.patch.object(
            cc, "scan_chrome_google_sessions", return_value=[{"cookie_str": "__Secure-1PSID=bad; SAPISID=bad", "browser": "browseros", "profile_id": "Default"}]
        ), mock.patch.object(ga, "perform_sync", side_effect=fake_perform_sync):
            ok, new_ck, _ = cc.try_auto_refresh_from_chrome(st)
        self.assertFalse(ok)
        self.assertEqual((acct_dir / "cookie.txt").read_text(encoding="utf-8"), old_cookie_text)
        self.assertEqual((acct_dir / "session_state.json").read_text(encoding="utf-8"), old_state_text)


if __name__ == "__main__":
    unittest.main()
