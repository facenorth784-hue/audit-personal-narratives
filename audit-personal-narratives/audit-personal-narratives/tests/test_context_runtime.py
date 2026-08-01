#!/usr/bin/env python3
"""Tests for bounded PASS_ONE context construction and continuity."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from context_runtime import (  # noqa: E402
    MAX_CONTEXT_EVIDENCE,
    MAX_CONTEXT_JUDGMENTS,
    MAX_CONTEXT_TURNS,
    build_pass_one_context,
    compact_state,
)
from ledger_runtime import Ledger  # noqa: E402
from schema import default_event_state  # noqa: E402


class ContextRuntimeTests(unittest.TestCase):
    def test_context_excludes_full_history_and_sensitive_prior_input(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger.create(Path(directory), "evt-context", default_event_state("evt-context"))
            ledger.append_user_message("M001", "普通历史输入")
            ledger.append_user_message(
                "M002",
                "安全敏感历史输入",
                mode="IMMEDIATE_SAFETY",
                safety_sensitive=True,
            )
            ledger.append_user_message("M003", "当前输入")
            context = build_pass_one_context(ledger, "M003")
            self.assertEqual(context["content"], "当前输入")
            self.assertIsNone(context["previous_message"])
            history_messages = context["conversation_history"]["messages"]
            self.assertEqual([item["message_id"] for item in history_messages], ["M001", "M003"])
            self.assertNotIn("M002", {item["message_id"] for item in history_messages})
            self.assertIn("compact_committed_state", context["context_scope"])
            self.assertIn("bounded_non_sensitive_conversation_history", context["context_scope"])
            self.assertNotIn("event_summary", context["state"])
            self.assertNotIn("content", context["state"])

    def test_context_marks_summary_as_non_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger.create(Path(directory), "evt-context", default_event_state("evt-context"))
            ledger.append_user_message(
                "M-summary",
                "摘要文本",
                capture_mode="summary_only",
                source_artifact_id="source-001",
            )
            context = build_pass_one_context(ledger, "M-summary")
            self.assertEqual(context["content_provenance"]["capture_mode"], "summary_only")
            self.assertFalse(context["content_provenance"]["evidence_eligible"])

    def test_context_preserves_operational_judgment_indexes(self) -> None:
        state = json.loads(
            (ROOT / "tests" / "fixtures" / "event-state.json").read_text(encoding="utf-8")
        )
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger.create(Path(directory), "evt-context", state)
            ledger.append_user_message("M001", "当前事件")
            context = build_pass_one_context(ledger, "M001")
            self.assertEqual(context["state"]["event_id"], "evt-context")
            self.assertEqual(context["state"]["evidence_index"][0]["evidence_id"], "E001")
            self.assertEqual(context["state"]["judgment_index"][0]["layer"], "event")

    def test_compact_state_exposes_continuity_map_when_present(self) -> None:
        state = default_event_state("evt-continuity")
        state["conversation_space"]["active_thread_id"] = "thread-work"
        state["conversation_space"]["open_loops"] = ["revisit the employment constraint"]
        state["task_history"] = [{"task": "audit housing dependency", "status": "paused"}]
        compact = compact_state(state)
        self.assertEqual(compact["conversation_space"]["active_thread_id"], "thread-work")
        self.assertEqual(compact["conversation_space"]["open_loops"], ["revisit the employment constraint"])
        self.assertEqual(compact["task_history"][0]["status"], "paused")
        self.assertIn("interaction_pacing", compact)

    def test_compact_state_bounds_longitudinal_indexes(self) -> None:
        state = {
            "turn_history": [
                {"turn_id": f"turn-{index}", "state_version": index + 1}
                for index in range(MAX_CONTEXT_TURNS + 20)
            ],
            "evidence": [
                {"evidence_id": f"E{index:03d}", "source_message_id": "M001"}
                for index in range(MAX_CONTEXT_EVIDENCE + 20)
            ],
            "judgments": [
                {"judgment_id": f"J{index:03d}", "layer": "event"}
                for index in range(MAX_CONTEXT_JUDGMENTS + 20)
            ],
        }
        compact = compact_state(state)
        self.assertEqual(len(compact["turn_history"]), MAX_CONTEXT_TURNS)
        self.assertEqual(compact["turn_history_omitted_count"], 20)
        self.assertEqual(len(compact["evidence_index"]), MAX_CONTEXT_EVIDENCE)
        self.assertEqual(compact["evidence_index_omitted_count"], 20)
        self.assertEqual(len(compact["judgment_index"]), MAX_CONTEXT_JUDGMENTS)
        self.assertEqual(compact["judgment_index_omitted_count"], 20)
        self.assertEqual(compact["turn_history"][0]["turn_id"], "turn-20")


if __name__ == "__main__":
    unittest.main()
