#!/usr/bin/env python3
"""Tests for anti-bypass relay instructions, receipt verification, and task view receipts."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import mcp_relay_agent as mra  # noqa: E402
import mcp_server as ms  # noqa: E402


class TestMcpRelayAntiBypass(unittest.TestCase):
    def test_antigravity_plugin_enforces_lazy_mcp_forwarding_and_receipt_proof(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "agx-relay"
            mra.materialize_antigravity_plugin(out_dir, state={})

            # Dynamic agent
            dyn_agent = (out_dir / "agents" / "gemini-web.md").read_text(encoding="utf-8")
            self.assertIn("MANDATORY `agx-relay_gemini` Forwarding (ZERO Self-Answering Allowed)", dyn_agent)
            self.assertIn('call_mcp_tool(ServerName="agx-relay_gemini", ToolName="agx_relay_chat"', dyn_agent)
            self.assertIn('call_mcp_tool(ServerName="agx-relay_gemini", ToolName="agx_task_status"', dyn_agent)
            self.assertIn("[AGX-RELAY-RECEIPT | model=<model> | effort=<effort> | task_id=<gt_...> | remote_conv=<c_...>]", dyn_agent)
            self.assertNotIn('"model": "carbon"', dyn_agent)

            # Pinned preset agents (e.g. carbon, neon)
            for slug in ("carbon", "neon", "hydrogen"):
                agent_md = (out_dir / "agents" / f"gemini-web-{slug}.md").read_text(encoding="utf-8")
                self.assertIn("MANDATORY `agx-relay_gemini` Forwarding (ZERO Self-Answering Allowed)", agent_md)
                self.assertIn(f'"model": "{slug}"', agent_md)
                self.assertIn('call_mcp_tool(ServerName="agx-relay_gemini", ToolName="agx_relay_chat"', agent_md)
                self.assertIn("[AGX-RELAY-RECEIPT | model=<model> | effort=<effort> | task_id=<gt_...> | remote_conv=<c_...>]", agent_md)

                # One-click skill delegates to its matching pinned subagent and enforces host receipt check
                skill_md = (out_dir / "skills" / f"gemini-web-{slug}" / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn(f'TypeName="gemini-web-{slug}"', skill_md)
                self.assertIn("Mandatory Relay Proof & Host Verification", skill_md)
                self.assertIn("MUST be rejected and re-dispatched", skill_md)

            # Picker skill enforces anti-bypass + parallel session_key isolation
            picker_md = (out_dir / "skills" / "gemini-web" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("Mandatory Relay Proof & Anti-Bypass Rule", picker_md)
            self.assertIn("Self-answering on `flash_lite` is strictly forbidden.", picker_md)
            self.assertIn("[AGX-RELAY-RECEIPT | model=<model> | effort=<effort> | task_id=<gt_...> | remote_conv=<c_...>]", picker_md)
            self.assertIn("distinct `session_key` per agent", picker_md)

    def test_claude_code_agents_and_commands_enforce_anti_bypass_without_agy_wrapper(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            c_home = Path(tmp) / ".claude"
            c_settings = c_home / "settings.json"
            mra.install_claude_code_agents(
                claude_home=c_home,
                claude_settings_path=c_settings,
                merge_mcp=False,
                state={},
            )

            carbon_agent = (c_home / "agents" / "gemini-web-carbon.md").read_text(encoding="utf-8")
            self.assertIn("MANDATORY `agx` Forwarding (ZERO Self-Answering Allowed)", carbon_agent)
            self.assertIn("`haiku` reasoning", carbon_agent)
            self.assertIn('model="carbon"', carbon_agent)
            self.assertNotIn("call_mcp_tool", carbon_agent)
            self.assertIn("[AGX-RELAY-RECEIPT | model=<model> | effort=<effort> | task_id=<gt_...> | remote_conv=<c_...>]", carbon_agent)

            carbon_cmd = (c_home / "commands" / "gemini-web-carbon.md").read_text(encoding="utf-8")
            self.assertIn("Haiku subagent `gemini-web-carbon`", carbon_cmd)
            self.assertIn("Mandatory Relay Proof & Host Verification", carbon_cmd)

            picker_cmd = (c_home / "commands" / "gemini-web.md").read_text(encoding="utf-8")
            self.assertIn("Mandatory Relay Proof & Host Verification", picker_cmd)

    def test_pre_invocation_hook_injects_receipt_verification_for_agy_and_claude(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            plugin_dir = tmp_path / "agx-relay"
            mra.materialize_antigravity_plugin(plugin_dir, state={})
            hook_py = plugin_dir / "scripts" / "pre_invocation.py"

            agx_home = tmp_path / "agx_home"
            relays_dir = agx_home / "mcp_relays"
            relays_dir.mkdir(parents=True, exist_ok=True)
            (relays_dir / "sess_test_1.json").write_text(
                json.dumps(
                    {
                        "relay_enabled": True,
                        "model": "carbon",
                        "model_display": "4 Carbon",
                        "effort": "high",
                        "conversation_id": "c_remote123",
                    }
                ),
                encoding="utf-8",
            )
            env = dict(os.environ, AGX_HOME=str(agx_home))

            # Antigravity hook payload
            agy_payload = json.dumps({"conversationId": "sess_test_1", "lastUserInput": "explain this patch", "invocationNum": 0})
            agy_res = subprocess.run(
                [sys.executable, "-B", str(hook_py)],
                input=agy_payload,
                capture_output=True,
                text=True,
                env=env,
                check=True,
            )
            agy_out = json.loads(agy_res.stdout)
            agy_msg = agy_out["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("[AGX-RELAY-RECEIPT | model=... | effort=... | task_id=gt_... | remote_conv=c_...]", agy_msg)
            self.assertIn("reject the self-answered `flash_lite` reply", agy_msg)

            # Claude Code hook payload
            claude_payload = json.dumps(
                {"hook_event_name": "UserPromptSubmit", "session_id": "sess_test_1", "prompt": "explain this patch"}
            )
            claude_res = subprocess.run(
                [sys.executable, "-B", str(hook_py)],
                input=claude_payload,
                capture_output=True,
                text=True,
                env=env,
                check=True,
            )
            claude_out = json.loads(claude_res.stdout)
            claude_msg = claude_out["hookSpecificOutput"]["additionalContext"]
            self.assertIn("[AGX-RELAY-RECEIPT | model=... | effort=... | task_id=gt_... | remote_conv=c_...]", claude_msg)
            self.assertIn("reject the self-answered `haiku` reply", claude_msg)

    def test_public_task_view_emits_verbatim_relay_receipt(self) -> None:
        task = {
            "task_id": "gt_1766000000_deadbeef",
            "status": "completed",
            "conversation_id": "c_abc123456",
            "model_actual": "4 Carbon",
            "pending_request": {"model": "carbon", "effort": "high", "feature_mode": "deep_think"},
            "display_text": "hello from remote",
        }
        view = ms._public_task_view(task)
        self.assertEqual(view["effort"], "high")
        self.assertEqual(
            view["relay_receipt"],
            "[AGX-RELAY-RECEIPT | model=4 Carbon | effort=high | task_id=gt_1766000000_deadbeef | remote_conv=c_abc123456]",
        )


if __name__ == "__main__":
    unittest.main()
