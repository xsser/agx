#!/usr/bin/env python3
from __future__ import annotations

import os
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import account_pool as ap  # noqa: E402


class AccountPoolTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="agx_pool_test_")
        self.base_dir = Path(self._tmp.name)
        os.chmod(self.base_dir, 0o700)
        ap.clear_all_cooldowns()

    def tearDown(self) -> None:
        ap.clear_all_cooldowns()
        self._tmp.cleanup()

    def test_missing_or_empty_pool_returns_empty_candidates(self) -> None:
        self.assertEqual(ap.load_pool_config(self.base_dir), {"active": "", "accounts": []})
        self.assertEqual(ap.iter_candidate_accounts(base_dir=self.base_dir), [])

    def test_save_and_load_pool_config_permissions(self) -> None:
        cfg = {
            "active": "acc1",
            "accounts": [
                {"name": "acc1", "email": "a@example.com", "browser": "browseros", "profile": "Default", "authuser": "0", "enabled": True},
                {"name": "acc2", "email": "b@example.com", "browser": "browseros", "profile": "Default", "authuser": "1", "enabled": True},
            ],
        }
        p = ap.save_pool_config(cfg, self.base_dir)
        self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600)
        loaded = ap.load_pool_config(self.base_dir)
        self.assertEqual(loaded["active"], "acc1")
        self.assertEqual([a["name"] for a in loaded["accounts"]], ["acc1", "acc2"])

    def test_get_account_dir_rejects_unsafe_names(self) -> None:
        for bad in ("", ".", "..", "../evil", "a/b", "a\\b", "bad name"):
            with self.assertRaises(ValueError):
                ap.get_account_dir(bad, self.base_dir)

    def test_load_account_auth_reads_files_and_attaches_paths(self) -> None:
        acct_dir = ap.get_account_dir("acc1", self.base_dir)
        acct_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(acct_dir, 0o700)
        (acct_dir / "cookie.txt").write_text("__Secure-1PSID=abc; SAPISID=xyz\n", encoding="utf-8")
        (acct_dir / "session_state.json").write_text('{"logged_in": true, "authuser": "1", "email": "a@example.com"}\n', encoding="utf-8")

        cookie_str, state = ap.load_account_auth("acc1", self.base_dir)
        self.assertIn("__Secure-1PSID=abc", cookie_str)
        self.assertEqual(state["authuser"], "1")
        self.assertEqual(state["_account_name"], "acc1")
        self.assertEqual(Path(state["_cookie_file"]), acct_dir / "cookie.txt")
        self.assertEqual(Path(state["_state_file"]), acct_dir / "session_state.json")

    def test_iter_candidate_accounts_ordering_and_cooldown_fallback(self) -> None:
        ap.save_pool_config(
            {
                "active": "acc2",
                "accounts": [
                    {"name": "acc1", "enabled": True},
                    {"name": "acc2", "enabled": True},
                    {"name": "acc3", "enabled": True},
                    {"name": "acc4", "enabled": False},
                ],
            },
            self.base_dir,
        )
        # Active account comes first, disabled skipped
        cands = ap.iter_candidate_accounts(base_dir=self.base_dir)
        self.assertEqual([c["name"] for c in cands], ["acc2", "acc1", "acc3"])

        # Preferred overrides active
        cands_pref = ap.iter_candidate_accounts(preferred="acc3", base_dir=self.base_dir)
        self.assertEqual([c["name"] for c in cands_pref], ["acc3", "acc2", "acc1"])

        # Cooled-down account is skipped while healthy ones remain
        ap.mark_account_cooldown("acc2", "429", seconds=300)
        cands_after = ap.iter_candidate_accounts(base_dir=self.base_dir)
        self.assertEqual([c["name"] for c in cands_after], ["acc1", "acc3"])

        # When ALL enabled accounts are in cooldown, return sorted by earliest cooldown_until
        ap.mark_account_cooldown("acc1", "429", seconds=120)
        ap.mark_account_cooldown("acc3", "502", seconds=30)
        cands_all_cool = ap.iter_candidate_accounts(base_dir=self.base_dir)
        self.assertEqual([c["name"] for c in cands_all_cool], ["acc3", "acc1", "acc2"])

        # Marking healthy restores account immediately
        ap.mark_account_healthy("acc2")
        cands_restored = ap.iter_candidate_accounts(base_dir=self.base_dir)
        self.assertEqual([c["name"] for c in cands_restored], ["acc2"])

    def test_cooldown_status_and_expiry(self) -> None:
        ap.mark_account_cooldown("acc1", "429", seconds=10)
        status = ap.get_cooldown_status()
        self.assertIn("acc1", status)
        self.assertEqual(status["acc1"]["reason"], "429")
        self.assertGreater(status["acc1"]["remaining_seconds"], 0)

    def test_is_failover_error(self) -> None:
        self.assertEqual(ap.is_failover_error(429), (True, 300))
        self.assertEqual(ap.is_failover_error(401), (True, 120))
        self.assertEqual(ap.is_failover_error(403), (True, 120))
        self.assertEqual(ap.is_failover_error(502), (True, 60))
        self.assertEqual(ap.is_failover_error(503), (True, 60))
        self.assertEqual(ap.is_failover_error(504), (True, 60))
        self.assertEqual(ap.is_failover_error(400), (False, 0))
        self.assertEqual(ap.is_failover_error(499), (False, 0))

    def test_concurrent_cooldown_updates(self) -> None:
        ap.save_pool_config(
            {
                "active": "a0",
                "accounts": [{"name": f"a{i}", "enabled": True} for i in range(5)],
            },
            self.base_dir,
        )
        errors: list[Exception] = []

        def _worker(idx: int) -> None:
            try:
                for j in range(30):
                    name = f"a{(idx + j) % 5}"
                    ap.mark_account_cooldown(name, "429", seconds=60)
                    _ = ap.iter_candidate_accounts(base_dir=self.base_dir)
                    _ = ap.get_cooldown_status()
                    if j % 3 == 0:
                        ap.mark_account_healthy(name)
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=_worker, args=(i,)) for i in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
