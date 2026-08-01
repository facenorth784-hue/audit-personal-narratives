#!/usr/bin/env python3
"""Integration tests for the local ledger transaction boundary."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ledger_runtime
from ledger_runtime import Ledger, LedgerError


class LedgerRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.state = json.loads(
            (ROOT / "tests" / "fixtures" / "event-state.json").read_text(
                encoding="utf-8"
            )
        )
        self.ledger = Ledger.create(self.root, "evt-runtime", self.state)
        self.ledger.append_user_message("M001", "用户完整原始输入")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def proposal(self) -> dict:
        proposal = copy.deepcopy(self.state)
        proposal["event_id"] = "evt-runtime"
        proposal["information_delta"] = {
            "classification": "material",
            "labels": ["NEW_EVIDENCE"],
            "affected_layers": ["event"],
            "reasoning_task_changed": True,
        }
        proposal["evidence"][0]["source_message_id"] = "M001"
        return proposal

    def revision(self) -> dict:
        return {
            "revision_id": "R002",
            "message_id": "M001",
            "revision_scope": "judgment",
            "judgment_id": "J001",
            "action": "SUPPORT",
            "from_evidence_status": "provisional",
            "to_evidence_status": "supported",
            "from_dispute_status": "undisputed",
            "to_dispute_status": "undisputed",
            "affected_layer": "event",
            "reason": "具体材料支持事件层工作判断",
        }

    def response(self) -> dict:
        return {
            "response_id": "A001",
            "message_id": "M001",
            "skill_version": "0.3.0",
            "safety_state": "none",
            "safety_sensitive": False,
            "diagnostic_visibility": "standard",
            "interaction_stage": "STRUCTURED_MIRROR",
            "routing_load": self.state["routing_load"],
            "reference_versions": {},
            "asset_hashes": [],
            "content": "第二轮完整用户可见回答",
        }

    def test_commit_and_response_preserve_contract(self) -> None:
        committed = self.ledger.commit_pass_one(self.proposal(), [self.revision()])
        self.assertEqual(committed["state_version"], 2)
        self.assertEqual(self.ledger.validate(allow_incomplete=True), [])

        before = self.ledger.state_hash()
        self.ledger.append_response(self.response())
        self.assertEqual(self.ledger.state_hash(), before)
        self.assertEqual(self.ledger.validate(), [])

    def test_invalid_response_is_not_appended(self) -> None:
        self.ledger.commit_pass_one(self.proposal(), [self.revision()])
        invalid = self.response()
        invalid["routing_load"] = {"asset_load_policy": "full_text"}
        before = self.ledger.state_hash()
        with self.assertRaises(LedgerError):
            self.ledger.append_response(invalid)
        self.assertFalse((self.ledger.path / "responses.jsonl").exists())
        self.assertEqual(self.ledger.state_hash(), before)

    def test_pending_commit_can_be_recovered(self) -> None:
        with mock.patch.object(
            self.ledger, "_apply_pending", side_effect=RuntimeError("simulated crash")
        ):
            with self.assertRaises(RuntimeError):
                self.ledger.commit_pass_one(self.proposal(), [self.revision()])
        self.assertTrue(self.ledger.pending_path.exists())
        self.assertTrue(self.ledger.recover())
        self.assertFalse(self.ledger.pending_path.exists())
        self.assertEqual(self.ledger.state()["state_version"], 2)
        self.assertEqual(self.ledger.validate(allow_incomplete=True), [])

    def test_recovery_handles_revision_written_before_state(self) -> None:
        def partial_apply(pending: dict) -> None:
            for revision in pending["revisions"]:
                self.ledger._append_unique("revisions", revision)
            raise RuntimeError("simulated crash after revision append")

        with mock.patch.object(self.ledger, "_apply_pending", side_effect=partial_apply):
            with self.assertRaises(RuntimeError):
                self.ledger.commit_pass_one(self.proposal(), [self.revision()])
        self.assertTrue(self.ledger.pending_path.exists())
        self.assertTrue(self.ledger.recover())
        self.assertEqual(self.ledger.state()["state_version"], 2)
        self.assertEqual(self.ledger.validate(allow_incomplete=True), [])

    def test_conflicting_duplicate_message_is_rejected(self) -> None:
        with self.assertRaises(LedgerError):
            self.ledger.append_user_message("M001", "不同的原始输入")

    def test_message_provenance_keeps_exact_text_and_marks_derived_input(self) -> None:
        original = self.ledger.messages()[0]
        self.assertEqual(original["capture_mode"], "verbatim_user_input")
        self.assertEqual(original["skill_version"], "0.5.3")
        imported = self.ledger.append_user_message(
            "M-imported",
            "这是对原始长文的摘要，不是原文。",
            capture_mode="summary_only",
            source_artifact_id="source-long-transcript-001",
        )
        self.assertEqual(imported["content"], "这是对原始长文的摘要，不是原文。")
        self.assertEqual(imported["capture_mode"], "summary_only")
        self.assertEqual(imported["source_artifact_id"], "source-long-transcript-001")
        self.assertEqual(self.ledger.validate(allow_incomplete=True), [])

    def test_turn_commit_is_idempotent(self) -> None:
        first = self.ledger.commit_pass_one(
            self.proposal(), [self.revision()], turn_id="turn-1"
        )
        second = self.ledger.commit_pass_one(
            self.proposal(), [self.revision()], turn_id="turn-1"
        )
        self.assertEqual(first["state_version"], 2)
        self.assertEqual(second["state_version"], 2)
        self.assertEqual(len(second["turn_history"]), 1)
        self.assertEqual(self.ledger.validate(allow_incomplete=True), [])

    def test_conflicting_turn_retry_is_rejected(self) -> None:
        self.ledger.commit_pass_one(
            self.proposal(), [self.revision()], turn_id="turn-1"
        )
        changed = self.proposal()
        changed["next_action"] = "wait_for_user"
        with self.assertRaises(LedgerError):
            self.ledger.commit_pass_one(changed, [self.revision()], turn_id="turn-1")

    def test_message_append_pending_operation_can_be_recovered(self) -> None:
        with mock.patch.object(
            self.ledger,
            "_apply_pending_operation",
            side_effect=RuntimeError("simulated message append crash"),
        ):
            with self.assertRaises(RuntimeError):
                self.ledger.append_user_message("M002", "中断中的用户输入")
        self.assertTrue(self.ledger.operation_pending_path.exists())
        self.assertTrue(self.ledger.recover())
        self.assertFalse(self.ledger.operation_pending_path.exists())
        self.assertEqual(len(self.ledger.replay()["messages"]), 2)

    def test_response_partial_tail_is_repaired_before_recovery(self) -> None:
        self.ledger.commit_pass_one(self.proposal(), [self.revision()])
        response = self.response()
        normalized = copy.deepcopy(response)
        normalized.update(
            record_type="response",
            schema_version="0.2",
            event_id="evt-runtime",
            state_version=2,
        )
        pending = {
            "operation": "append",
            "log": "responses",
            "record": normalized,
            "line_sha256": hashlib.sha256(
                ledger_runtime._json_bytes(normalized) + b"\n"
            ).hexdigest(),
        }
        ledger_runtime._atomic_write(
            self.ledger.operation_pending_path,
            ledger_runtime._json_bytes(pending) + b"\n",
        )
        line = ledger_runtime._json_bytes(normalized) + b"\n"
        (self.ledger.path / "responses.jsonl").write_bytes(line[:17])

        self.assertTrue(self.ledger.recover())
        self.assertFalse(self.ledger.operation_pending_path.exists())
        self.assertEqual(self.ledger.validate(), [])

    def test_feedback_append_pending_operation_can_be_recovered(self) -> None:
        self.ledger.commit_pass_one(self.proposal(), [self.revision()])
        self.ledger.append_response(self.response())
        feedback = {
            "feedback_id": "D001",
            "response_id": "A001",
            "source_message_id": "M001",
            "feedback_type": "system_diagnosis",
            "safety_sensitive": False,
            "promotion_status": "candidate",
            "content": "记录一条工程诊断",
            "targets": ["transaction-recovery"],
        }
        with mock.patch.object(
            self.ledger,
            "_apply_pending_operation",
            side_effect=RuntimeError("simulated feedback append crash"),
        ):
            with self.assertRaises(RuntimeError):
                self.ledger.append_feedback(feedback)
        self.assertTrue(self.ledger.operation_pending_path.exists())
        self.assertTrue(self.ledger.recover())
        self.assertFalse(self.ledger.operation_pending_path.exists())
        self.assertEqual(self.ledger.validate(), [])

    def test_replay_contains_committed_context(self) -> None:
        self.ledger.commit_pass_one(self.proposal(), [self.revision()])
        self.ledger.append_response(self.response())
        replay = self.ledger.replay()
        self.assertEqual(replay["event_id"], "evt-runtime")
        self.assertEqual(replay["state"]["state_version"], 2)
        self.assertEqual(len(replay["messages"]), 1)
        self.assertEqual(len(replay["responses"]), 1)

    def test_event_id_cannot_escape_root(self) -> None:
        with self.assertRaises(LedgerError):
            Ledger.create(self.root, "../outside", self.state)


if __name__ == "__main__":
    unittest.main()
