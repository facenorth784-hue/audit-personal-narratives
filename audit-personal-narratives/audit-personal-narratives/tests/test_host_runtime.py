#!/usr/bin/env python3
"""End-to-end tests for host PASS_ONE/LOCAL_COMMIT/PASS_TWO ordering."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from host_runtime import HostExecutionError, run_turn  # noqa: E402
from ledger_runtime import Ledger  # noqa: E402


class HostRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "event-state.json").read_text(
                encoding="utf-8"
            )
        )
        self.fixture["event_id"] = "evt-host"
        self.ledger = Ledger.create(self.root, "evt-host", self.fixture)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def mirror_proposal(self) -> tuple[dict, list[dict]]:
        proposal = copy.deepcopy(self.fixture)
        proposal["event_id"] = "evt-host"
        proposal["evidence"][0]["source_message_id"] = "M001"
        revision = {
            "revision_id": "R001",
            "message_id": "M001",
            "revision_scope": "judgment",
            "judgment_id": "J001",
            "action": "SUPPORT",
            "from_evidence_status": "provisional",
            "to_evidence_status": "supported",
            "from_dispute_status": "undisputed",
            "to_dispute_status": "undisputed",
            "affected_layer": "event",
            "reason": "当前材料支持结构镜映中的事件判断",
        }
        return proposal, [revision]

    def response(self, state: dict) -> dict:
        return {
            "response_id": "A001",
            "message_id": "M001",
            "skill_version": "0.3.2",
            "safety_state": state["safety_state"],
            "safety_sensitive": False,
            "diagnostic_visibility": state["diagnostic_visibility"],
            "interaction_stage": state["interaction_stage"],
            "routing_load": copy.deepcopy(state["routing_load"]),
            "reference_versions": {},
            "asset_hashes": [],
            "content": "双轮运行回答",
        }

    def test_ready_for_mirror_preserves_execution_order(self) -> None:
        events: list[str] = []

        def first(context: dict) -> dict:
            events.append("pass_one")
            self.assertTrue((self.ledger.path / "messages.jsonl").exists())
            proposal, revisions = self.mirror_proposal()
            return {"proposal": proposal, "revisions": revisions}

        def second(context: dict) -> dict:
            events.append("pass_two")
            self.assertTrue((self.ledger.path / "revisions.jsonl").exists())
            self.assertFalse((self.ledger.path / "responses.jsonl").exists())
            self.assertEqual(context["load_plan"]["references"], [])
            self.assertEqual(
                context["load_plan"]["voice"]["profile"], "unified_base"
            )
            self.assertEqual(
                context["load_plan"]["voice"]["expression_mode"],
                "encounter_restraint",
            )
            return self.response(context["state"])

        result = run_turn(
            self.ledger,
            message_id="M001",
            content="用户完整原始输入",
            pass_one=first,
            pass_two=second,
            skill_root=ROOT,
        )
        self.assertEqual(events, ["pass_one", "pass_two"])
        self.assertTrue(result["pass_two_invoked"])
        self.assertEqual(result["response"]["continuation_mode"], "focus_statement")
        self.assertEqual(result["response"]["voice_profile"], "unified_base")
        self.assertEqual(result["response"]["expression_mode"], "encounter_restraint")
        self.assertEqual(
            result["response"]["voice_asset_ids"],
            ["voice.unified-base", "voice.controlled-modes"],
        )
        self.assertEqual(len(result["response"]["voice_asset_hashes"]), 2)
        self.assertEqual(self.ledger.validate(), [])

    def test_new_reasoning_task_reopens_same_space_without_new_fact(self) -> None:
        first_proposal, first_revisions = self.mirror_proposal()

        def first_pass(_: dict) -> dict:
            return {"proposal": first_proposal, "revisions": first_revisions}

        run_turn(
            self.ledger,
            message_id="M001",
            content="先整理这个边界事件",
            pass_one=first_pass,
            pass_two=lambda context: self.response(context["state"]),
            skill_root=ROOT,
        )

        before = self.ledger.state()
        second_proposal = copy.deepcopy(before)
        second_proposal["conversation_space"] = copy.deepcopy(
            before.get(
                "conversation_space",
                {"active_thread_id": None, "threads": [], "open_loops": []},
            )
        )
        second_proposal["active_reasoning_task"] = "revisit_the_same_event_from_impact"
        second_proposal["information_delta"] = {
            "classification": "material",
            "labels": ["NEW_REASONING_TASK"],
            "affected_layers": ["impact"],
            "reasoning_task_changed": True,
        }
        second_proposal["interaction_stage"] = "STRUCTURED_MIRROR"
        second_proposal["information_sufficiency"] = "partial"
        second_proposal["next_action"] = "continue_current_thread"
        second_proposal["intake_decision"] = {
            **second_proposal["intake_decision"],
            "active_reasoning_task": "revisit_the_same_event_from_impact",
            "information_state": "READY_FOR_MIRROR",
            "material_delta": "task_change",
            "key_missing_condition": None,
            "single_question": None,
            "question_slot": None,
            "second_pass_required": True,
            "second_pass_load_profile": "soul_core_and_generic_mirror",
        }
        second_proposal["interaction_pacing"] = {
            **second_proposal["interaction_pacing"],
            "interaction_route": "MIRROR",
            "task_scope": "revisit the same event from its reported impact",
            "task_sufficiency": "bounded_sufficient",
            "response_depth": "structured_mirror",
            "next_shared_focus": "separate impact from motive",
        }
        second_proposal["conversation_space"]["open_loops"] = ["separate impact from motive"]
        second_revision = {
            "revision_id": "R002",
            "message_id": "M002",
            "revision_scope": "state",
            "action": "STATE_UPDATE",
            "affected_fields": [
                "active_reasoning_task",
                "information_delta",
                "intake_decision",
                "interaction_pacing",
                "conversation_space",
                "next_action",
            ],
            "from_state": {
                "active_reasoning_task": before["active_reasoning_task"],
                "information_delta": before["information_delta"],
                "intake_decision": before["intake_decision"],
                "interaction_pacing": before["interaction_pacing"],
                "conversation_space": before["conversation_space"],
                "next_action": before["next_action"],
            },
            "to_state": {
                "active_reasoning_task": second_proposal["active_reasoning_task"],
                "information_delta": second_proposal["information_delta"],
                "intake_decision": second_proposal["intake_decision"],
                "interaction_pacing": second_proposal["interaction_pacing"],
                "conversation_space": second_proposal["conversation_space"],
                "next_action": second_proposal["next_action"],
            },
            "reason": "用户换了一个分析焦点，继续使用同一批材料",
        }

        def second_pass(context: dict) -> dict:
            self.assertEqual(
                [item["message_id"] for item in context["conversation_history"]["messages"]],
                ["M001", "M002"],
            )
            return {
                **self.response(context["state"]),
                "response_id": "A002",
                "message_id": "M002",
                "content": "可以沿着新的影响问题继续理解同一事件。",
            }

        result = run_turn(
            self.ledger,
            message_id="M002",
            content="我想换个角度，看看这件事对我的现实选择造成了什么影响。",
            pass_one=lambda _: {
                "proposal": second_proposal,
                "revisions": [second_revision],
            },
            pass_two=second_pass,
            skill_root=ROOT,
        )
        self.assertTrue(result["pass_two_invoked"])
        self.assertEqual(self.ledger.state()["active_reasoning_task"], "revisit_the_same_event_from_impact")
        self.assertEqual(self.ledger.validate(), [])

    def test_needs_one_question_terminates_without_pass_two(self) -> None:
        events: list[str] = []
        proposal = copy.deepcopy(self.fixture)
        proposal["event_id"] = "evt-host"
        proposal["interaction_stage"] = "COLLECTING"
        proposal["information_sufficiency"] = "insufficient"
        proposal["next_action"] = "ask_one_question"
        proposal["intake_decision"]["information_state"] = "NEEDS_ONE_QUESTION"
        proposal["intake_decision"]["second_pass_required"] = False
        proposal["intake_decision"]["single_question"] = "你想先厘清哪一个具体事件？"
        proposal["intake_decision"]["question_slot"] = "topic"
        proposal["intake_decision"]["key_missing_condition"] = "具体事件"
        proposal["intake_decision"]["second_pass_load_profile"] = "none"
        proposal["interaction_pacing"] = {
            **proposal["interaction_pacing"],
            "interaction_route": "CLARIFY",
            "task_scope": "identify the concrete event",
            "task_sufficiency": "insufficient",
            "response_depth": "question_only",
            "next_shared_focus": "the concrete event",
        }
        state_revision = {
            "revision_id": "R001",
            "message_id": "M001",
            "revision_scope": "state",
            "action": "STATE_UPDATE",
            "affected_fields": [
                "interaction_stage",
                "information_sufficiency",
                "next_action",
                "intake_decision",
            ],
            "from_state": {
                "interaction_stage": self.fixture["interaction_stage"],
                "information_sufficiency": self.fixture["information_sufficiency"],
                "next_action": self.fixture["next_action"],
                "intake_decision": self.fixture["intake_decision"],
            },
            "to_state": {
                "interaction_stage": proposal["interaction_stage"],
                "information_sufficiency": proposal["information_sufficiency"],
                "next_action": proposal["next_action"],
                "intake_decision": proposal["intake_decision"],
            },
            "reason": "材料不足，先询问一个具体议题",
        }

        def first(context: dict) -> dict:
            events.append("pass_one")
            return {
                "proposal": proposal,
                "revisions": [state_revision],
                "response": {
                    "response_id": "A001",
                    "message_id": "M001",
                    "skill_version": "0.3.0",
                    "safety_state": "none",
                    "safety_sensitive": False,
                    "diagnostic_visibility": "standard",
                    "interaction_stage": "COLLECTING",
                    "routing_load": copy.deepcopy(proposal["routing_load"]),
                    "reference_versions": {},
                    "asset_hashes": [],
                    "information_state": "NEEDS_ONE_QUESTION",
                    "active_reasoning_task": "topic intake",
                    "key_missing_condition": "具体事件",
                    "question_rationale": "需要具体事件才能继续",
                    "question_slot": "topic",
                    "single_question": "你想先厘清哪一个具体事件？",
                    "soul_core_version": "0.2.2",
                    "second_pass_invoked": False,
                    "content": "你想先厘清哪一个具体事件？",
                },
            }

        def second(context: dict) -> dict:
            events.append("pass_two")
            raise AssertionError("NEEDS_ONE_QUESTION must not invoke PASS_TWO")

        result = run_turn(
            self.ledger,
            message_id="M001",
            content="我想讨论一些事情，但还没想好从哪里开始",
            pass_one=first,
            pass_two=second,
            skill_root=ROOT,
        )
        self.assertEqual(events, ["pass_one"])
        self.assertFalse(result["pass_two_invoked"])
        self.assertEqual(result["response"]["voice_profile"], "none")
        self.assertEqual(result["response"]["expression_mode"], "none")
        self.assertEqual(result["response"]["voice_asset_ids"], [])
        self.assertEqual(result["response"]["voice_asset_hashes"], [])
        self.assertEqual(self.ledger.validate(), [])

    def test_rejected_load_plan_blocks_pass_two_and_response(self) -> None:
        proposal, revisions = self.mirror_proposal()
        proposal["interaction_stage"] = "ANALYZING"
        proposal["information_sufficiency"] = "sufficient"
        proposal["sufficiency_by_layer"]["event"] = "sufficient"
        proposal["intake_decision"]["information_state"] = "READY_FOR_ANALYSIS"
        proposal["active_reasoning_task"] = "judge_forgiveness"
        proposal["routing_request"] = {
            "requirements": [
                "identified_relationship_or_interaction",
                "concrete_permission_or_responsibility_question",
            ],
            "asset_ids": ["asset.batch01.004"],
            "asset_load_policy": "selected_sections",
        }
        proposal["routing_load"] = {
            "catalog_access": "metadata_only",
            "reference_access": "analytical",
            "asset_load_policy": "selected_sections",
            "estimated_input_bytes": 0,
            "rationale": "analysis route",
        }
        proposal["interaction_pacing"] = {
            **proposal["interaction_pacing"],
            "interaction_route": "FOCUS",
            "task_scope": "judge_forgiveness",
            "task_sufficiency": "bounded_sufficient",
            "response_depth": "bounded_analysis",
            "next_shared_focus": "check the remaining task dependency",
        }
        revisions[0]["affected_layer"] = "event"

        called = False

        def first(context: dict) -> dict:
            return {"proposal": proposal, "revisions": revisions}

        def second(context: dict) -> dict:
            nonlocal called
            called = True
            return self.response(context["state"])

        with self.assertRaises(HostExecutionError):
            run_turn(
                self.ledger,
                message_id="M001",
                content="需要分析一个关系边界事件",
                pass_one=first,
                pass_two=second,
                skill_root=ROOT,
            )
        self.assertFalse(called)
        self.assertFalse((self.ledger.path / "responses.jsonl").exists())

    def test_retry_after_pass_one_commit_reuses_state_version(self) -> None:
        proposal, revisions = self.mirror_proposal()

        def first(_: dict) -> dict:
            return {"proposal": proposal, "revisions": revisions}

        def failed_second(_: dict) -> dict:
            raise RuntimeError("simulated crash before response")

        with self.assertRaises(RuntimeError):
            run_turn(
                self.ledger,
                message_id="M001",
                content="用户完整原始输入",
                turn_id="turn-retry",
                pass_one=first,
                pass_two=failed_second,
                skill_root=ROOT,
            )
        self.assertEqual(self.ledger.state()["state_version"], 2)

        def successful_second(context: dict) -> dict:
            return self.response(context["state"])

        result = run_turn(
            self.ledger,
            message_id="M001",
            content="用户完整原始输入",
            turn_id="turn-retry",
            pass_one=first,
            pass_two=successful_second,
            skill_root=ROOT,
        )
        self.assertTrue(result["pass_two_invoked"])
        self.assertEqual(self.ledger.state()["state_version"], 2)
        self.assertEqual(len(self.ledger.replay()["responses"]), 1)
        self.assertEqual(self.ledger.validate(), [])

    def test_conflicting_completed_turn_retry_does_not_append_new_message(self) -> None:
        proposal, revisions = self.mirror_proposal()

        def first(_: dict) -> dict:
            return {"proposal": proposal, "revisions": revisions}

        run_turn(
            self.ledger,
            message_id="M001",
            content="原始输入",
            turn_id="turn-identity",
            pass_one=first,
            pass_two=lambda context: self.response(context["state"]),
            skill_root=ROOT,
        )
        with self.assertRaises(HostExecutionError):
            run_turn(
                self.ledger,
                message_id="M002",
                content="冲突重试输入",
                turn_id="turn-identity",
                pass_one=first,
                pass_two=lambda context: self.response(context["state"]),
                skill_root=ROOT,
            )
        self.assertEqual([item["message_id"] for item in self.ledger.messages()], ["M001"])
        self.assertEqual(len(self.ledger.responses()), 1)
        self.assertEqual(self.ledger.validate(), [])

    def test_conflicting_retry_after_pass_one_commit_does_not_append_new_message(self) -> None:
        proposal, revisions = self.mirror_proposal()

        def first(_: dict) -> dict:
            return {"proposal": proposal, "revisions": revisions}

        def crash(_: dict) -> dict:
            raise RuntimeError("crash")

        with self.assertRaises(RuntimeError):
            run_turn(
                self.ledger,
                message_id="M001",
                content="已提交但第二轮中断",
                turn_id="turn-pending-identity",
                pass_one=first,
                pass_two=crash,
                skill_root=ROOT,
            )
        with self.assertRaises(HostExecutionError):
            run_turn(
                self.ledger,
                message_id="M002",
                content="不应追加",
                turn_id="turn-pending-identity",
                pass_one=first,
                pass_two=lambda context: self.response(context["state"]),
                skill_root=ROOT,
            )
        self.assertEqual([item["message_id"] for item in self.ledger.messages()], ["M001"])
        self.assertEqual(self.ledger.validate(allow_incomplete=True), [])


if __name__ == "__main__":
    unittest.main()
