#!/usr/bin/env python3
"""Tests for Developer Mode retrospectives and promotion history."""

from __future__ import annotations

import json
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from developer_runtime import (  # noqa: E402
    DeveloperRuntimeError,
    append_promotion_record,
    build_retrospective,
    recover_promotion_history,
    validate_promotion_history,
    write_retrospective,
)
from ledger_runtime import Ledger  # noqa: E402
from schema import default_event_state  # noqa: E402
import validate_records  # noqa: E402


class DeveloperRuntimeTests(unittest.TestCase):
    def make_record(self, from_status, to_status, **overrides):
        record = {
            "schema_version": "0.2",
            "promotion_id": f"p-{to_status}-{len(overrides)}",
            "candidate_id": "candidate-1",
            "from_status": from_status,
            "to_status": to_status,
            "target_path": "references/tools/example",
            "reason": "工程生命周期测试",
            "scope_reviewed": True,
            "counterexample_reviewed": True,
            "privacy_reviewed": True,
            "safety_reviewed": True,
            "misuse_risk_reviewed": True,
            "behavioral_tests_added": ["test-example"],
            "approved_by": "owner" if to_status == "promoted" else "",
            "approved_at": "2026-07-28T00:00:00Z",
            "target_version": "0.3.1" if to_status == "promoted" else "",
            "runtime_effect": "active" if to_status == "promoted" else "candidate",
            "origin_session_id": "exploration-session",
            "review_session_id": "review-session" if to_status in {"promoted", "rolled_back"} else "",
            "source_session_closed": to_status in {"reviewed", "accepted", "promoted", "rolled_back"},
            "rollback_target": None,
            "rollback_reason": "",
        }
        record.update(overrides)
        return record

    def test_retrospective_omits_sensitive_state_content_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger.create(Path(directory), "evt-dev", default_event_state("evt-dev"))
            ledger.append_user_message(
                "M001",
                "安全敏感原始输入",
                mode="IMMEDIATE_SAFETY",
                safety_sensitive=True,
            )
            retrospective = build_retrospective(
                ledger,
                session_id="session-1",
                topic_id="topic-1",
            )
            self.assertTrue(retrospective["privacy_and_retention"]["safety_sensitive_present"])
            self.assertTrue(retrospective["event_state_snapshot"]["sensitive_content_omitted"])
            self.assertEqual(retrospective["skill_version"], "0.5.3")
            self.assertEqual(len(retrospective["skill_sha256"]), 64)
            self.assertNotIn("evidence", retrospective["event_state_snapshot"])
            errors: list[str] = []
            validate_records.validate_retrospective(retrospective, errors)
            self.assertEqual(errors, [])
            output = Path(directory) / "retrospective.json"
            write_retrospective(output, retrospective)
            self.assertTrue(output.exists())

    def test_promotion_history_is_append_only_and_requires_explicit_gates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            history = Path(directory) / "promotion-history.jsonl"
            append_promotion_record(history, self.make_record(None, "candidate"))
            append_promotion_record(history, self.make_record("candidate", "reviewed", promotion_id="p-reviewed"))
            append_promotion_record(history, self.make_record("reviewed", "accepted", promotion_id="p-accepted"))
            append_promotion_record(history, self.make_record("accepted", "promoted", promotion_id="p-promoted"))
            append_promotion_record(
                history,
                self.make_record(
                    "promoted",
                    "rolled_back",
                    promotion_id="p-rollback",
                    runtime_effect="disabled",
                    rollback_target="0.3.0",
                    rollback_reason="回归测试发现硬失败",
                ),
            )
            self.assertEqual(validate_promotion_history(history), [])
            self.assertEqual(len(history.read_text(encoding="utf-8").splitlines()), 5)
            persisted = json.loads(history.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(persisted["skill_version"], "0.5.3")
            self.assertEqual(len(persisted["skill_sha256"]), 64)
            self.assertEqual(persisted["reference_versions"], {})
            self.assertEqual(persisted["asset_hashes"], [])
            self.assertTrue(history.with_name(history.name + ".lock").exists())

    def test_same_session_promotion_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            history = Path(directory) / "promotion-history.jsonl"
            append_promotion_record(history, self.make_record(None, "candidate"))
            append_promotion_record(history, self.make_record("candidate", "reviewed", promotion_id="p-reviewed"))
            append_promotion_record(history, self.make_record("reviewed", "accepted", promotion_id="p-accepted"))
            same_session = self.make_record(
                "accepted",
                "promoted",
                promotion_id="p-same-session",
                review_session_id="exploration-session",
            )
            with self.assertRaises(DeveloperRuntimeError):
                append_promotion_record(history, same_session)

    def test_promotion_history_pending_append_recovers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            history = Path(directory) / "promotion-history.jsonl"
            record = self.make_record(None, "candidate")
            with mock.patch(
                "developer_runtime._append_history_line",
                side_effect=RuntimeError("simulated promotion append crash"),
            ):
                with self.assertRaises(RuntimeError):
                    append_promotion_record(history, record)
            self.assertTrue(history.with_name(history.name + ".pending.json").exists())
            self.assertTrue(recover_promotion_history(history))
            self.assertFalse(history.with_name(history.name + ".pending.json").exists())
            self.assertEqual(validate_promotion_history(history), [])
            self.assertEqual(len(history.read_text(encoding="utf-8").splitlines()), 1)

    def test_promotion_without_approval_or_tests_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            history = Path(directory) / "promotion-history.jsonl"
            append_promotion_record(history, self.make_record(None, "candidate"))
            bad = self.make_record(
                "candidate",
                "reviewed",
                promotion_id="p-reviewed",
            )
            append_promotion_record(history, bad)
            invalid = self.make_record(
                "reviewed",
                "promoted",
                promotion_id="p-bad",
                approved_by="",
                target_version="",
                behavioral_tests_added=[],
            )
            with self.assertRaises(DeveloperRuntimeError):
                append_promotion_record(history, invalid)
            self.assertEqual(validate_promotion_history(history), [])

    def test_retrospective_rejects_invalid_ledger_before_reading_content(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger.create(Path(directory), "evt-invalid", default_event_state("evt-invalid"))
            ledger.state_path.write_text("{}\n", encoding="utf-8")
            with self.assertRaises(DeveloperRuntimeError):
                build_retrospective(
                    ledger,
                    session_id="session-invalid",
                    topic_id="topic-invalid",
                )


if __name__ == "__main__":
    unittest.main()
