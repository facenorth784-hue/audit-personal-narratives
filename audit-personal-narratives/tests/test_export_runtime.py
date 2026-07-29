#!/usr/bin/env python3
"""Tests for explicit, non-destructive topic exports."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from export_runtime import build_export, export_ledger  # noqa: E402
from ledger_runtime import Ledger, LedgerError  # noqa: E402
from schema import default_event_state  # noqa: E402


class ExportRuntimeTests(unittest.TestCase):
    def safety_ledger(self, root: Path) -> Ledger:
        event_id = "evt-export-safety"
        state = default_event_state(event_id)
        proposal = copy.deepcopy(state)
        proposal.update(
            mode="SAFETY_CHECK",
            safety_state="safety_check_pending",
            safety_mode="SAFETY_CHECK",
            safety_retention={
                "safety_sensitive": True,
                "trace_policy": "complete_local",
                "developer_mode_access": "explicit_only",
                "cross_topic_reuse": False,
                "retention_decision": "review_required",
                "export_policy": "exclude_safety_by_default",
            },
            intake_decision={
                **state["intake_decision"],
                "route": "safety_check",
                "information_state": "NEEDS_ONE_QUESTION",
                "key_missing_condition": "当前安全状态",
                "question_slot": "safety",
                "single_question": "你现在处于安全状态吗？",
                "second_pass_required": False,
            },
        )
        proposal["routing_load"] = {
            "catalog_access": "none",
            "reference_access": "none",
            "asset_load_policy": "none",
            "estimated_input_bytes": 0,
            "rationale": "Safety check disables knowledge loading.",
        }
        revision = {
            "revision_id": "R001",
            "message_id": "M001",
            "revision_scope": "state",
            "action": "STATE_UPDATE",
            "affected_fields": ["mode", "safety_state", "safety_mode", "safety_retention", "intake_decision", "routing_load"],
            "from_state": {field: state[field] for field in ["mode", "safety_state", "safety_mode", "safety_retention", "intake_decision", "routing_load"]},
            "to_state": {field: proposal[field] for field in ["mode", "safety_state", "safety_mode", "safety_retention", "intake_decision", "routing_load"]},
            "reason": "safety export fixture",
        }
        ledger = Ledger.create(root, event_id, state)
        message = ledger.append_user_message(
            "M001",
            "安全敏感原始输入",
            turn_id="turn-export",
            mode="SAFETY_CHECK",
            safety_sensitive=True,
        )
        committed = ledger.commit_pass_one(
            proposal,
            [revision],
            turn_id="turn-export",
            message_id="M001",
            message_content_hash=message["content_hash"],
        )
        ledger.append_response(
            {
                "response_id": "A001",
                "message_id": "M001",
                "turn_id": "turn-export",
                "skill_version": "0.3.0",
                "safety_state": committed["safety_state"],
                "safety_sensitive": True,
                "diagnostic_visibility": "standard",
                "interaction_stage": committed["interaction_stage"],
                "routing_load": committed["routing_load"],
                "reference_versions": {},
                "asset_hashes": [],
                "response_stage": "intake_gate",
                "information_state": "NEEDS_ONE_QUESTION",
                "active_reasoning_task": "establish current safety",
                "key_missing_condition": "当前安全状态",
                "question_rationale": "安全状态优先于普通分析。",
                "question_slot": "safety",
                "single_question": "你现在处于安全状态吗？",
                "soul_core_version": "0.2.2",
                "second_pass_invoked": False,
                "content": "先确认你当前是否安全。",
            }
        )
        return ledger

    def test_default_export_omits_sensitive_content(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.safety_ledger(Path(directory))
            export = build_export(ledger)
            self.assertTrue(export["safety_sensitive_present"])
            self.assertFalse(export["safety_content_included"])
            self.assertEqual(export["messages"], [])
            self.assertEqual(export["responses"], [])
            self.assertTrue(export["state"]["sensitive_content_omitted"])
            self.assertFalse(export["cross_topic_reuse"])
            self.assertEqual(ledger.validate(), [])

    def test_sensitive_export_requires_explicit_authorization_and_is_non_destructive(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.safety_ledger(Path(directory))
            with self.assertRaises(LedgerError):
                build_export(ledger, include_sensitive=True)
            output = Path(directory) / "authorized-export.json"
            result = export_ledger(
                ledger,
                output,
                include_sensitive=True,
                explicit_authorization=True,
            )
            self.assertTrue(result["safety_content_included"])
            self.assertEqual(result["messages"][0]["content"], "安全敏感原始输入")
            self.assertTrue(output.exists())
            self.assertEqual(ledger.validate(), [])
            self.assertEqual(ledger.state()["safety_retention"]["retention_decision"], "review_required")


if __name__ == "__main__":
    unittest.main()
