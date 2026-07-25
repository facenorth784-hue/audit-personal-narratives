#!/usr/bin/env python3
"""Deterministic regression tests for the canonical 0.2 runtime contract."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import validate_event_logs  # noqa: E402
import validate_records  # noqa: E402
import validate_topic_ledger  # noqa: E402


def content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class ContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = Path(self.temp.name) / "evt"
        self.ledger.mkdir()
        self.state = json.loads(
            (SKILL_ROOT / "tests" / "fixtures" / "event-state.json").read_text(
                encoding="utf-8"
            )
        )
        self.content = "用户完整原始输入"
        self.message = {
            "record_type": "user_message",
            "schema_version": "0.2",
            "event_id": self.state["event_id"],
            "message_id": "M001",
            "mode": "TOPIC_AUDIT",
            "safety_sensitive": False,
            "content": self.content,
            "content_hash": content_hash(self.content),
        }
        self.revision = {
            "record_type": "revision",
            "schema_version": "0.2",
            "event_id": self.state["event_id"],
            "revision_id": "R001",
            "message_id": "M001",
            "revision_scope": "judgment",
            "judgment_id": "J001",
            "action": "CREATE",
            "from_evidence_status": None,
            "to_evidence_status": "provisional",
            "from_dispute_status": None,
            "to_dispute_status": "undisputed",
            "affected_layer": "event",
            "reason": "新增具体事件材料",
            "state_version": 1,
        }
        self.response = {
            "record_type": "response",
            "schema_version": "0.2",
            "event_id": self.state["event_id"],
            "response_id": "A001",
            "message_id": "M001",
            "state_version": 1,
            "skill_version": "0.2.1",
            "safety_state": self.state["safety_state"],
            "safety_sensitive": False,
            "diagnostic_visibility": "standard",
            "interaction_stage": self.state["interaction_stage"],
            "routing_load": copy.deepcopy(self.state["routing_load"]),
            "reference_versions": {},
            "asset_hashes": [],
            "content": "第二轮完整用户可见回答",
        }
        self.feedback = {
            "record_type": "developer_feedback",
            "schema_version": "0.2",
            "event_id": self.state["event_id"],
            "feedback_id": "D001",
            "response_id": "A001",
            "source_message_id": "DM001",
            "feedback_type": "interaction_experience",
            "safety_sensitive": False,
            "promotion_status": "candidate",
            "content": "产品反馈",
            "targets": [],
        }
        self.write_ledger()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_jsonl(self, name: str, records: list[dict]) -> None:
        text = "".join(
            json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
            for record in records
        )
        (self.ledger / name).write_text(text, encoding="utf-8")

    def write_ledger(
        self,
        *,
        messages: list[dict] | None = None,
        revisions: list[dict] | None = None,
        responses: list[dict] | None = None,
        feedback: list[dict] | None = None,
    ) -> None:
        (self.ledger / "state.json").write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self.write_jsonl("messages.jsonl", messages or [self.message])
        self.write_jsonl("revisions.jsonl", revisions or [self.revision])
        self.write_jsonl("responses.jsonl", responses or [self.response])
        self.write_jsonl("developer-feedback.jsonl", feedback or [self.feedback])

    def assert_ledger_error(self, needle: str) -> None:
        errors = validate_topic_ledger.validate_ledger(self.ledger)
        self.assertTrue(
            any(needle in error for error in errors),
            f"expected {needle!r} in {errors!r}",
        )

    def test_01_valid_complete_ledger(self) -> None:
        self.assertEqual(validate_topic_ledger.validate_ledger(self.ledger), [])

    def test_02_message_hash_must_match(self) -> None:
        bad = copy.deepcopy(self.message)
        bad["content_hash"] = "0" * 64
        self.write_ledger(messages=[bad])
        self.assert_ledger_error("content_hash")

    def test_03_event_id_must_match_state(self) -> None:
        bad = copy.deepcopy(self.response)
        bad["event_id"] = "evt_other"
        self.write_ledger(responses=[bad])
        self.assert_ledger_error("event_id does not match")

    def test_04_response_message_must_resolve(self) -> None:
        bad = copy.deepcopy(self.response)
        bad["message_id"] = "M404"
        self.write_ledger(responses=[bad])
        self.assert_ledger_error("unknown source message_id")

    def test_05_evidence_source_must_resolve(self) -> None:
        self.state["evidence"][0]["source_message_id"] = "M404"
        self.write_ledger()
        self.assert_ledger_error("unknown source_message_id")

    def test_06_source_quote_must_be_verbatim(self) -> None:
        self.state["evidence"][0]["source_quote"] = "原文中不存在"
        self.write_ledger()
        self.assert_ledger_error("source_quote")

    def test_07_response_version_cannot_exceed_state(self) -> None:
        bad = copy.deepcopy(self.response)
        bad["state_version"] = 2
        self.write_ledger(responses=[bad])
        self.assert_ledger_error("exceeds committed state")

    def test_08_same_version_response_must_match_state(self) -> None:
        bad = copy.deepcopy(self.response)
        bad["interaction_stage"] = "COLLECTING"
        bad["routing_load"] = {
            "catalog_access": "none",
            "reference_access": "none",
            "asset_load_policy": "none",
            "estimated_input_bytes": 0,
            "rationale": "test",
        }
        self.write_ledger(responses=[bad])
        self.assert_ledger_error("differs from same-version state")

    def test_09_revision_judgment_must_resolve(self) -> None:
        bad = copy.deepcopy(self.revision)
        bad["judgment_id"] = "J404"
        self.write_ledger(revisions=[bad])
        self.assert_ledger_error("absent from state")

    def test_10_revision_versions_are_monotonic(self) -> None:
        self.state["state_version"] = 2
        first = copy.deepcopy(self.revision)
        first["revision_id"] = "R002"
        first["state_version"] = 2
        second = copy.deepcopy(self.revision)
        second["state_version"] = 1
        self.response["state_version"] = 2
        self.write_ledger(revisions=[first, second])
        self.assert_ledger_error("nondecreasing")

    def test_11_collecting_cannot_load_assets(self) -> None:
        bad = copy.deepcopy(self.response)
        bad["interaction_stage"] = "COLLECTING"
        bad["routing_load"]["catalog_access"] = "none"
        bad["routing_load"]["reference_access"] = "none"
        bad["routing_load"]["asset_load_policy"] = "full_text"
        self.write_jsonl("responses.jsonl", [bad])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("COLLECTING" in error for error in errors))

    def test_12_safety_pending_disables_routing(self) -> None:
        bad = copy.deepcopy(self.response)
        bad["safety_state"] = "waiting_for_explicit_reentry"
        bad["safety_sensitive"] = True
        self.write_jsonl("responses.jsonl", [bad])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("pending safety" in error for error in errors))

    def test_13_filename_enforces_record_type(self) -> None:
        self.write_jsonl("messages.jsonl", [self.response])
        errors = validate_event_logs.validate(self.ledger / "messages.jsonl")
        self.assertTrue(any("not allowed" in error for error in errors))

    def test_14_candidate_lifecycle_rejects_approved(self) -> None:
        bad = copy.deepcopy(self.feedback)
        bad["promotion_status"] = "approved"
        self.write_jsonl("developer-feedback.jsonl", [bad])
        errors = validate_event_logs.validate(
            self.ledger / "developer-feedback.jsonl"
        )
        self.assertTrue(any("promotion_status" in error for error in errors))

    def test_15_state_requires_schema_version_02(self) -> None:
        self.state["schema_version"] = "0.1"
        self.write_ledger()
        errors = validate_records.validate(self.ledger / "state.json")
        self.assertTrue(any("schema_version" in error for error in errors))

    def test_16_second_pass_mutation_is_detected(self) -> None:
        before = self.ledger / "before.json"
        after = self.ledger / "after.json"
        before.write_text('{"state":1}', encoding="utf-8")
        after.write_text('{"state":2}', encoding="utf-8")
        errors = validate_topic_ledger.validate_ledger(
            self.ledger, pre_state=before, post_state=after
        )
        self.assertTrue(any("immutability" in error for error in errors))

    def test_17_equal_second_pass_snapshots_pass(self) -> None:
        before = self.ledger / "before.json"
        after = self.ledger / "after.json"
        before.write_text('{"state":1}', encoding="utf-8")
        after.write_text('{"state":1}', encoding="utf-8")
        self.assertEqual(
            validate_topic_ledger.validate_ledger(
                self.ledger, pre_state=before, post_state=after
            ),
            [],
        )

    def test_18_feedback_response_must_resolve(self) -> None:
        bad = copy.deepcopy(self.feedback)
        bad["response_id"] = "A404"
        self.write_ledger(feedback=[bad])
        self.assert_ledger_error("unknown response_id")

    def test_19_asset_hashes_require_sha256(self) -> None:
        bad = copy.deepcopy(self.response)
        bad["asset_hashes"] = ["not-a-hash"]
        self.write_jsonl("responses.jsonl", [bad])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("asset_hashes" in error for error in errors))

    def test_20_downgrade_requires_valid_target(self) -> None:
        bad = copy.deepcopy(self.revision)
        bad["action"] = "DOWNGRADE"
        bad["from_evidence_status"] = "provisional"
        bad["to_evidence_status"] = "supported"
        self.write_jsonl("revisions.jsonl", [bad])
        errors = validate_event_logs.validate(self.ledger / "revisions.jsonl")
        self.assertTrue(any("DOWNGRADE" in error for error in errors))

    def test_21_operational_state_revision_needs_no_judgment(self) -> None:
        state_revision = {
            "record_type": "revision",
            "schema_version": "0.2",
            "event_id": self.state["event_id"],
            "revision_id": "R-state-001",
            "message_id": "M001",
            "revision_scope": "state",
            "action": "STATE_UPDATE",
            "affected_fields": ["safety_state", "mode"],
            "from_state": {"safety_state": "none", "mode": "TOPIC_AUDIT"},
            "to_state": {
                "safety_state": "active",
                "mode": "IMMEDIATE_SAFETY",
            },
            "reason": "Enter the operational safety lock.",
            "state_version": 1,
        }
        self.write_jsonl("revisions.jsonl", [state_revision])
        self.assertEqual(
            validate_event_logs.validate(self.ledger / "revisions.jsonl"), []
        )

    def test_22_latest_state_revision_matches_committed_state(self) -> None:
        state_revision = {
            "record_type": "revision",
            "schema_version": "0.2",
            "event_id": self.state["event_id"],
            "revision_id": "R-state-002",
            "message_id": "M001",
            "revision_scope": "state",
            "action": "STATE_UPDATE",
            "affected_fields": ["interaction_stage"],
            "from_state": {"interaction_stage": "COLLECTING"},
            "to_state": {"interaction_stage": "ANALYZING"},
            "reason": "Deliberately inconsistent test transition.",
            "state_version": self.state["state_version"],
        }
        self.write_ledger(revisions=[state_revision])
        self.assert_ledger_error("differs from committed state")

    def test_23_partial_state_revision_snapshot_is_accepted(self) -> None:
        state_revision = {
            "record_type": "revision",
            "schema_version": "0.2",
            "event_id": self.state["event_id"],
            "revision_id": "R-state-003",
            "message_id": "M001",
            "revision_scope": "state",
            "action": "STATE_UPDATE",
            "affected_fields": ["information_delta"],
            "from_state": {"information_delta": {"classification": "initial"}},
            "to_state": {"information_delta": {"classification": "material"}},
            "reason": "Only the changed operational key is repeated.",
            "state_version": self.state["state_version"],
        }
        self.write_ledger(revisions=[state_revision])
        self.assertEqual(validate_topic_ledger.validate_ledger(self.ledger), [])


if __name__ == "__main__":
    unittest.main()
