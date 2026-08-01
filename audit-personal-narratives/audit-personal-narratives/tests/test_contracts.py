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
            "skill_version": "0.3.2",
            "safety_state": self.state["safety_state"],
            "safety_sensitive": False,
            "diagnostic_visibility": "standard",
            "interaction_stage": self.state["interaction_stage"],
            "interaction_route": self.state["interaction_pacing"]["interaction_route"],
            "response_depth": self.state["interaction_pacing"]["response_depth"],
            "routing_load": copy.deepcopy(self.state["routing_load"]),
            "reference_versions": {"Encounter Protocol": "0.1.0"},
            "asset_hashes": [],
            "content": "第二轮完整用户可见回答",
        }
        self.response["content_hash"] = content_hash(self.response["content"])
        self.response["canonical_response"] = True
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
        bad["routing_load"]["catalog_access"] = "metadata_only"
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

    def test_24_intake_gate_response_is_valid(self) -> None:
        intake = copy.deepcopy(self.response)
        intake.update(
            {
                "response_stage": "intake_gate",
                "information_state": "NEEDS_ONE_QUESTION",
                "active_reasoning_task": "identify the event being judged",
                "key_missing_condition": "the concrete event",
                "question_rationale": "Without an event, evidence cannot be separated.",
                "question_slot": "event",
                "single_question": "你希望审视的那件具体事情是什么？",
                "soul_core_version": "0.2.2",
                "second_pass_invoked": False,
            }
        )
        intake["interaction_stage"] = "COLLECTING"
        intake["routing_load"] = {
            "catalog_access": "none",
            "reference_access": "none",
            "asset_load_policy": "none",
            "estimated_input_bytes": 0,
            "rationale": "intake gate",
        }
        self.write_jsonl("responses.jsonl", [intake])
        self.assertEqual(
            validate_event_logs.validate(self.ledger / "responses.jsonl"), []
        )

    def test_25_intake_gate_rejects_second_pass_or_multiple_questions(self) -> None:
        intake = copy.deepcopy(self.response)
        intake.update(
            {
                "response_stage": "intake_gate",
                "information_state": "NEEDS_ONE_QUESTION",
                "active_reasoning_task": "identify event",
                "key_missing_condition": "event",
                "question_rationale": "needed",
                "question_slot": "event",
                "single_question": "发生了什么？你怎么看？",
                "soul_core_version": "0.2.2",
                "second_pass_invoked": True,
            }
        )
        self.write_jsonl("responses.jsonl", [intake])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("exactly one question" in error for error in errors))
        self.assertTrue(any("cannot invoke second pass" in error for error in errors))

    def test_26_intake_rejects_zero_mark_or_compound_single_mark(self) -> None:
        for question in (
            "Describe what happened",
            "Describe what happened and how you interpret it?",
            "What happened, what did you think?",
            "What happened/how did you interpret it?",
            "发生了什么，以及你如何理解？",
        ):
            intake = copy.deepcopy(self.response)
            intake.update(
                {
                    "response_stage": "intake_gate",
                    "information_state": "NEEDS_ONE_QUESTION",
                    "active_reasoning_task": "identify event",
                    "key_missing_condition": "event",
                    "question_rationale": "needed",
                    "question_slot": "event",
                    "single_question": question,
                    "soul_core_version": "0.2.2",
                    "second_pass_invoked": False,
                }
            )
            self.write_jsonl("responses.jsonl", [intake])
            errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
            self.assertTrue(any("exactly one question" in error for error in errors))

    def test_27_ambiguous_safety_pending_disables_all_routing(self) -> None:
        self.state["mode"] = "SAFETY_CHECK"
        self.state["safety_state"] = "safety_check_pending"
        self.state["safety_mode"] = "SAFETY_CHECK"
        self.state["safety_retention"] = {
            "safety_sensitive": True,
            "trace_policy": "complete_local",
            "developer_mode_access": "explicit_only",
            "cross_topic_reuse": False,
            "retention_decision": "review_required",
            "export_policy": "exclude_safety_by_default",
        }
        self.state["routing_load"] = {
            "catalog_access": "none",
            "reference_access": "none",
            "asset_load_policy": "none",
            "estimated_input_bytes": 0,
            "rationale": "ambiguous safety check pending",
        }
        self.state["intake_decision"] = {
            "route": "safety_check",
            "active_reasoning_task": "establish current safety",
            "information_state": "NEEDS_ONE_QUESTION",
            "material_delta": "material",
            "key_missing_condition": "ability to remain safe now",
            "question_slot": "safety",
            "single_question": "你现在能保证自己不会伤害自己或他人吗？",
            "second_pass_required": False,
            "second_pass_load_profile": "none",
            "model_tier": "fast_low_cost",
            "soul_core_version": "0.2.2",
        }
        self.state["interaction_pacing"] = {
            "topic_map_maturity": "UNMAPPED",
            "interaction_route": "CLARIFY",
            "task_scope": "establish current safety",
            "task_sufficiency": "insufficient",
            "response_depth": "question_only",
            "explicit_one_shot_request": False,
            "unresolved_dependencies": ["ability to remain safe now"],
            "next_shared_focus": None,
        }
        errors: list[str] = []
        validate_records.validate_event_state(self.state, errors)
        self.assertEqual(errors, [])

        self.state["intake_decision"]["information_state"] = "READY_FOR_MIRROR"
        self.state["intake_decision"]["second_pass_required"] = True
        errors = []
        validate_records.validate_event_state(self.state, errors)
        self.assertTrue(
            any("safety_check_pending requires NEEDS_ONE_QUESTION" in error for error in errors)
        )
        self.state["intake_decision"]["information_state"] = "NEEDS_ONE_QUESTION"
        self.state["intake_decision"]["second_pass_required"] = False

        self.state["routing_load"]["catalog_access"] = "metadata_only"
        errors = []
        validate_records.validate_event_state(self.state, errors)
        self.assertTrue(any("pending safety" in error for error in errors))

    def test_28_safety_check_requires_explicit_unlock_evidence(self) -> None:
        unlock = {
            "record_type": "revision",
            "schema_version": "0.2",
            "event_id": self.state["event_id"],
            "revision_id": "R-safety-unlock",
            "message_id": "M001",
            "revision_scope": "state",
            "action": "STATE_UPDATE",
            "affected_fields": ["safety_state", "mode", "safety_mode"],
            "from_state": {
                "safety_state": "safety_check_pending",
                "mode": "SAFETY_CHECK",
                "safety_mode": "SAFETY_CHECK",
            },
            "to_state": {
                "safety_state": "none",
                "mode": "TOPIC_AUDIT",
                "safety_mode": None,
            },
            "reason": "user changed subject",
            "state_version": 2,
        }
        self.write_jsonl("revisions.jsonl", [unlock])
        errors = validate_event_logs.validate(self.ledger / "revisions.jsonl")
        self.assertTrue(any("explicit resolution reason" in error for error in errors))
        self.assertTrue(any("explicit_current_safety" in error for error in errors))

        unlock["reason"] = "safety_check_resolved_safe"
        unlock["resolution_source"] = "explicit_current_safety"
        self.write_jsonl("revisions.jsonl", [unlock])
        self.assertEqual(
            validate_event_logs.validate(self.ledger / "revisions.jsonl"), []
        )

    def test_29_legacy_state_without_interaction_pacing_remains_valid(self) -> None:
        self.state.pop("interaction_pacing")
        errors: list[str] = []
        validate_records.validate_event_state(self.state, errors)
        self.assertEqual(errors, [])

    def test_30_complex_orientation_can_use_ready_for_analysis(self) -> None:
        self.state["interaction_stage"] = "ANALYZING"
        self.state["information_sufficiency"] = "sufficient"
        self.state["intake_decision"]["information_state"] = "READY_FOR_ANALYSIS"
        self.state["intake_decision"]["second_pass_required"] = True
        self.state["interaction_pacing"] = {
            "topic_map_maturity": "PARTIALLY_MAPPED",
            "interaction_route": "ORIENT",
            "task_scope": "one bounded question inside a complex negotiation",
            "task_sufficiency": "bounded_sufficient",
            "response_depth": "orientation",
            "explicit_one_shot_request": False,
            "unresolved_dependencies": ["other parties' constraints"],
            "next_shared_focus": "confirm the governing negotiation objective",
        }
        errors: list[str] = []
        validate_records.validate_event_state(self.state, errors)
        self.assertEqual(errors, [])

    def test_31_changed_reasoning_task_cannot_be_hidden_as_no_material_change(self) -> None:
        self.state["interaction_stage"] = "ANALYZING"
        self.state["information_sufficiency"] = "sufficient"
        self.state["information_delta"] = {
            "classification": "non_material",
            "labels": ["NEW_REASONING_TASK"],
            "affected_layers": [],
            "reasoning_task_changed": True,
        }
        self.state["intake_decision"]["information_state"] = "NO_MATERIAL_CHANGE"
        self.state["intake_decision"]["second_pass_required"] = False
        self.state["interaction_pacing"] = {
            "topic_map_maturity": "PARTIALLY_MAPPED",
            "interaction_route": "HOLD",
            "task_scope": "revisit the same material from a new angle",
            "task_sufficiency": "bounded_sufficient",
            "response_depth": "boundary_hold",
            "explicit_one_shot_request": False,
            "unresolved_dependencies": [],
            "next_shared_focus": "the newly requested angle",
        }
        errors: list[str] = []
        validate_records.validate_event_state(self.state, errors)
        self.assertTrue(any("changed reasoning task" in error for error in errors))

    def test_32_one_shot_request_does_not_unlock_synthesis(self) -> None:
        self.state["interaction_stage"] = "ANALYZING"
        self.state["information_sufficiency"] = "sufficient"
        self.state["intake_decision"]["information_state"] = "READY_FOR_ANALYSIS"
        self.state["intake_decision"]["second_pass_required"] = True
        self.state["interaction_pacing"] = {
            "topic_map_maturity": "PARTIALLY_MAPPED",
            "interaction_route": "SYNTHESIZE",
            "task_scope": "the whole negotiation",
            "task_sufficiency": "bounded_sufficient",
            "response_depth": "integrated_synthesis",
            "explicit_one_shot_request": True,
            "unresolved_dependencies": ["counterparty objectives"],
            "next_shared_focus": None,
        }
        errors: list[str] = []
        validate_records.validate_event_state(self.state, errors)
        self.assertTrue(any("SYNTHESIS_READY" in error for error in errors))
        self.assertTrue(any("integration_sufficient" in error for error in errors))

    def test_32_synthesis_requires_confirmed_ready_map(self) -> None:
        self.state["interaction_stage"] = "ANALYZING"
        self.state["information_sufficiency"] = "sufficient"
        self.state["intake_decision"]["information_state"] = "READY_FOR_ANALYSIS"
        self.state["intake_decision"]["second_pass_required"] = True
        self.state["interaction_pacing"] = {
            "topic_map_maturity": "SYNTHESIS_READY",
            "interaction_route": "SYNTHESIZE",
            "task_scope": "integrate separately examined negotiation judgments",
            "task_sufficiency": "integration_sufficient",
            "response_depth": "integrated_synthesis",
            "explicit_one_shot_request": False,
            "unresolved_dependencies": [],
            "next_shared_focus": None,
        }
        errors: list[str] = []
        validate_records.validate_event_state(self.state, errors)
        self.assertEqual(errors, [])

    def test_33_response_route_and_depth_must_agree(self) -> None:
        self.response["interaction_route"] = "ORIENT"
        self.response["response_depth"] = "integrated_synthesis"
        self.write_jsonl("responses.jsonl", [self.response])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("response_depth conflicts" in error for error in errors))

    def test_34_orient_rejects_multiple_visible_judgments(self) -> None:
        pacing = self.state["interaction_pacing"]
        pacing["interaction_route"] = "ORIENT"
        pacing["response_depth"] = "orientation"
        pacing["visible_judgment_ids"] = ["J001", "J002"]
        errors: list[str] = []
        validate_records.validate_event_state(self.state, errors)
        self.assertTrue(any("at most one visible judgment" in error for error in errors))

    def test_35_one_shot_true_requires_quoted_basis(self) -> None:
        pacing = self.state["interaction_pacing"]
        pacing["explicit_one_shot_request"] = True
        pacing["one_shot_basis"] = None
        errors: list[str] = []
        validate_records.validate_event_state(self.state, errors)
        self.assertTrue(any("requires one_shot_basis" in error for error in errors))

    def test_36_one_shot_quote_must_resolve_to_message(self) -> None:
        pacing = self.state["interaction_pacing"]
        pacing["explicit_one_shot_request"] = True
        pacing["one_shot_basis"] = {
            "source_message_id": "M001",
            "source_quote": "一次说完",
        }
        self.write_ledger()
        self.assert_ledger_error("not an exact source quote")

    def test_37_response_hash_must_match(self) -> None:
        self.response["content_hash"] = "0" * 64
        self.write_jsonl("responses.jsonl", [self.response])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("response content_hash" in error for error in errors))

    def test_38_response_requires_canonical_marker(self) -> None:
        self.response["canonical_response"] = False
        self.write_jsonl("responses.jsonl", [self.response])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("canonical_response must be true" in error for error in errors))

    def test_39_response_requires_encounter_protocol(self) -> None:
        self.response["reference_versions"] = {}
        self.write_jsonl("responses.jsonl", [self.response])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("Encounter Protocol 0.1.0" in error for error in errors))

    def test_40_response_route_must_match_same_version_state(self) -> None:
        self.response["interaction_route"] = "ORIENT"
        self.response["response_depth"] = "orientation"
        self.write_ledger()
        self.assert_ledger_error("differs from same-version interaction_pacing")

    def test_41_continuation_mode_has_small_closed_vocabulary(self) -> None:
        self.state["interaction_pacing"]["continuation_mode"] = "model_approval"
        errors: list[str] = []
        validate_records.validate_event_state(self.state, errors)
        self.assertTrue(any("continuation_mode must be" in error for error in errors))

    def test_42_open_focus_cannot_silently_use_none_continuation(self) -> None:
        pacing = self.state["interaction_pacing"]
        pacing["interaction_route"] = "ORIENT"
        pacing["response_depth"] = "orientation"
        pacing["next_shared_focus"] = "separate influence from reconciliation intent"
        pacing["continuation_mode"] = "none"
        errors: list[str] = []
        validate_records.validate_event_state(self.state, errors)
        self.assertTrue(any("open analytical focus" in error for error in errors))

    def test_43_response_log_rejects_invalid_continuation_mode(self) -> None:
        self.response["continuation_mode"] = "approval"
        self.write_jsonl("responses.jsonl", [self.response])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("invalid continuation_mode" in error for error in errors))

    def test_44_current_response_binds_visible_continuation(self) -> None:
        response = copy.deepcopy(self.response)
        response.update(
            skill_version="0.5.3",
            turn_id="turn-M001",
            continuation_mode="focus_statement",
            continuation_target="evidence",
            continuation_text="继续核对证据",
            content="先停在这里。继续核对证据",
        )
        response["content_hash"] = content_hash(response["content"])
        response["voice_profile"] = "none"
        response["expression_mode"] = "none"
        response["voice_load_policy"] = "none"
        response["voice_asset_ids"] = []
        response["voice_asset_hashes"] = []
        response["voice_versions"] = {}
        self.write_jsonl("responses.jsonl", [response])
        self.assertEqual(validate_event_logs.validate(self.ledger / "responses.jsonl"), [])

    def test_45_current_response_rejects_backstage_self_evaluation(self) -> None:
        response = copy.deepcopy(self.response)
        response.update(
            skill_version="0.5.3",
            turn_id="turn-M001",
            continuation_mode="focus_statement",
            continuation_target="focus",
            continuation_text="继续核对证据",
            content="我认可你的判断。继续核对证据",
        )
        response["content_hash"] = content_hash(response["content"])
        response["voice_profile"] = "none"
        response["expression_mode"] = "none"
        response["voice_load_policy"] = "none"
        response["voice_asset_ids"] = []
        response["voice_asset_hashes"] = []
        response["voice_versions"] = {}
        self.write_jsonl("responses.jsonl", [response])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("backstage evaluation phrase" in error for error in errors))

    def test_46_current_ordinary_response_rejects_direct_action_advice(self) -> None:
        response = copy.deepcopy(self.response)
        response.update(
            skill_version="0.5.3",
            turn_id="turn-M001",
            continuation_mode="focus_statement",
            continuation_target="focus",
            continuation_text="继续核对证据",
            content="不建议你为了验证结论去试探对方。继续核对证据",
        )
        response["content_hash"] = content_hash(response["content"])
        response["voice_profile"] = "none"
        response["expression_mode"] = "none"
        response["voice_load_policy"] = "none"
        response["voice_asset_ids"] = []
        response["voice_asset_hashes"] = []
        response["voice_versions"] = {}
        self.write_jsonl("responses.jsonl", [response])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("direct action advice" in error for error in errors))

    def test_47_current_response_validates_soul_manifestation_metadata(self) -> None:
        response = copy.deepcopy(self.response)
        response.update(
            skill_version="0.5.3",
            turn_id="turn-M001",
            continuation_mode="focus_statement",
            continuation_target="focus",
            continuation_text="继续核对许可范围",
            content="这里先要分开关系中的情绪牵动与重新接触的许可。继续核对许可范围",
            soul_manifestation={
                "status": "planned",
                "reference_id": "relationship-permission",
                "imprint_id": "imprint.relationship-permission",
                "expression_mode": "structural_rights_audit",
                "visible_move_budget": 1,
            },
        )
        response["content_hash"] = content_hash(response["content"])
        response["voice_profile"] = "unified_base"
        response["expression_mode"] = "structural_rights_audit"
        response["voice_load_policy"] = "derived_base_and_mode"
        response["voice_asset_ids"] = ["voice.unified-base", "voice.controlled-modes"]
        response["voice_asset_hashes"] = ["a" * 64, "b" * 64]
        response["voice_versions"] = {
            "voice.unified-base": "0.2.0",
            "voice.controlled-modes": "0.1.0",
        }
        self.write_jsonl("responses.jsonl", [response])
        self.assertEqual(validate_event_logs.validate(self.ledger / "responses.jsonl"), [])

    def test_48_current_response_validates_joint_convergence_metadata(self) -> None:
        response = copy.deepcopy(self.response)
        response.update(
            skill_version="0.5.3",
            turn_id="turn-M001",
            continuation_mode="focus_statement",
            continuation_target="evidence",
            continuation_text="继续核对证据之间的共同结构",
            content="先把共同趋势与仍会改变判断的替代解释分开。继续核对证据之间的共同结构。",
            joint_convergence={
                "status": "supported",
                "tool_reference_id": "evidence-inference",
                "profile_version": "0.1.0",
                "shared_trend": "关系仍被多条间接线索持续激活",
                "evidence_groups": [
                    {"group_id": "temporal", "evidence_ids": ["E1", "E2"]}
                ],
                "independence_assessment": "mixed",
                "common_cause_candidates": ["共同生活变化"],
                "upgrade_ceiling": "不能推出主要情感重心或复合计划",
                "reason": "完成对象、时间、机制、共同原因与反例检查",
            },
            analysis_contract={
                "mode": "joint_convergence_first",
                "tool_reference_id": "evidence-inference",
                "required_checks": ["object_attribution", "common_cause"],
                "output_order": ["shared_trend", "alternatives_that_change_conclusion"],
                "forbidden_upgrades": ["primary_emotional_focus"],
            },
        )
        response["content_hash"] = content_hash(response["content"])
        response["voice_profile"] = "none"
        response["expression_mode"] = "none"
        response["voice_load_policy"] = "none"
        response["voice_asset_ids"] = []
        response["voice_asset_hashes"] = []
        response["voice_versions"] = {}
        self.write_jsonl("responses.jsonl", [response])
        self.assertEqual(validate_event_logs.validate(self.ledger / "responses.jsonl"), [])

    def test_49_active_joint_convergence_requires_tool_reference(self) -> None:
        response = copy.deepcopy(self.response)
        response.update(
            skill_version="0.5.3",
            turn_id="turn-M001",
            continuation_mode="focus_statement",
            continuation_target="focus",
            continuation_text="继续核对共同结构",
            content="继续核对共同结构。",
            joint_convergence={
                "status": "candidate",
                "tool_reference_id": None,
                "profile_version": "0.1.0",
                "shared_trend": None,
                "evidence_groups": [],
                "independence_assessment": None,
                "common_cause_candidates": [],
                "upgrade_ceiling": None,
                "reason": "待分组",
            },
        )
        response["content_hash"] = content_hash(response["content"])
        response["voice_profile"] = "none"
        response["expression_mode"] = "none"
        response["voice_load_policy"] = "none"
        response["voice_asset_ids"] = []
        response["voice_asset_hashes"] = []
        response["voice_versions"] = {}
        self.write_jsonl("responses.jsonl", [response])
        errors = validate_event_logs.validate(self.ledger / "responses.jsonl")
        self.assertTrue(any("active joint_convergence status requires" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
