#!/usr/bin/env python3
"""Tests for deterministic Reference/Asset load planning."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from load_planner import build_load_plan  # noqa: E402


class LoadPlannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "event-state.json").read_text(
                encoding="utf-8"
            )
        )

    def analysis_state(self) -> dict:
        state = copy.deepcopy(self.fixture)
        state["interaction_stage"] = "ANALYZING"
        state["information_sufficiency"] = "sufficient"
        state["intake_decision"]["information_state"] = "READY_FOR_ANALYSIS"
        state["active_reasoning_task"] = "judge_forgiveness"
        state["sufficiency_by_layer"]["event"] = "sufficient"
        return state

    def test_mirror_uses_voice_only_and_intake_has_zero_load(self) -> None:
        mirror = build_load_plan(self.fixture)
        self.assertTrue(mirror["allowed"])
        self.assertEqual(mirror["references"], [])
        self.assertEqual(mirror["asset_load_policy"], "none")
        self.assertEqual(mirror["voice"]["profile"], "unified_base")
        self.assertEqual(mirror["voice"]["expression_mode"], "encounter_restraint")
        self.assertEqual(mirror["voice"]["load_policy"], "derived_base_and_mode")
        self.assertEqual(
            mirror["voice"]["asset_ids"],
            ["voice.unified-base", "voice.controlled-modes"],
        )
        self.assertEqual(len(mirror["voice"]["records"]), 2)
        self.assertGreater(mirror["voice"]["estimated_bytes"], 0)

        intake = copy.deepcopy(self.fixture)
        intake["interaction_stage"] = "COLLECTING"
        intake["intake_decision"]["information_state"] = "NEEDS_ONE_QUESTION"
        intake_plan = build_load_plan(intake)
        self.assertEqual(intake_plan["references"], [])
        self.assertEqual(intake_plan["catalog_access"], "none")
        self.assertEqual(intake_plan["voice"]["profile"], "none")
        self.assertEqual(intake_plan["voice"]["load_policy"], "none")
        self.assertEqual(intake_plan["voice"]["records"], [])

    def test_safety_lock_has_zero_voice_load(self) -> None:
        state = copy.deepcopy(self.fixture)
        state["safety_state"] = "active"
        plan = build_load_plan(state)
        self.assertTrue(plan["allowed"])
        self.assertEqual(plan["voice"]["profile"], "none")
        self.assertEqual(plan["voice"]["expression_mode"], "none")
        self.assertEqual(plan["voice"]["asset_ids"], [])
        self.assertEqual(plan["voice_asset_hashes"], [])

    def test_analysis_loads_real_soul_reference_body(self) -> None:
        plan = build_load_plan(
            self.analysis_state(),
            task="judge_forgiveness",
            requirements={
                "identified_relationship_or_interaction",
                "concrete_permission_or_responsibility_question",
            },
        )
        self.assertTrue(plan["allowed"], plan["errors"])
        self.assertEqual(plan["references"][0]["id"], "relationship-permission")
        self.assertEqual(plan["references"][0]["layer"], "soul")
        self.assertGreater(plan["references"][0]["bytes"], 0)
        self.assertEqual(len(plan["references"][0]["sha256"]), 64)
        self.assertEqual(
            plan["reference_versions"]["relationship-permission"], "0.2.2"
        )
        self.assertIn("普通模式不得给出行动建议", plan["references"][0]["content"])
        imprint = plan["soul_manifestation"]
        self.assertEqual(imprint["reference_id"], "relationship-permission")
        self.assertEqual(imprint["imprint_id"], "imprint.relationship-permission")
        self.assertEqual(imprint["status"], "planned")
        self.assertEqual(imprint["visible_move_budget"], 1)
        self.assertEqual(imprint["expression_mode"], "structural_rights_audit")
        self.assertEqual(
            plan["voice"]["expression_mode"], "structural_rights_audit"
        )

    def test_analysis_loads_real_tool_reference_body(self) -> None:
        state = self.analysis_state()
        state["active_reasoning_task"] = "audit_consent"
        plan = build_load_plan(
            state,
            task="audit_consent",
            requirements={
                "identified_interaction",
                "concrete_permission_or_boundary_question",
            },
        )
        self.assertTrue(plan["allowed"], plan["errors"])
        self.assertEqual(plan["references"][0]["id"], "consent-boundaries-privacy")
        self.assertEqual(plan["references"][0]["layer"], "tool")
        self.assertEqual(plan["reference_access"], "analytical")

    def test_indirect_evidence_alias_selects_evidence_reference(self) -> None:
        state = self.analysis_state()
        state["active_reasoning_task"] = "analyze_relationship_signals"
        plan = build_load_plan(
            state,
            task="analyze_relationship_signals",
            requirements={
                "concrete_claim_or_interpretation",
                "identified_evidence_question",
            },
        )
        self.assertTrue(plan["allowed"], plan["errors"])
        self.assertIn("evidence-inference", [item["id"] for item in plan["references"]])
        self.assertEqual(plan["catalog_access"], "metadata_only")
        evidence = next(
            item for item in plan["references"] if item["id"] == "evidence-inference"
        )
        self.assertEqual(evidence["version"], "0.4.0")
        self.assertEqual(plan["joint_convergence"]["status"], "candidate")
        self.assertEqual(
            plan["joint_convergence"]["tool_reference_id"], "evidence-inference"
        )
        self.assertEqual(plan["analysis_contract"]["mode"], "joint_convergence_first")
        self.assertEqual(plan["analysis_contract"]["output_order"][0], "shared_trend")
        self.assertIn("common_cause", plan["analysis_contract"]["required_checks"])

    def test_analysis_without_a_matching_reference_is_explicitly_metadata_only(self) -> None:
        state = self.analysis_state()
        state["active_reasoning_task"] = "unlisted_reasoning_task"
        plan = build_load_plan(
            state,
            task="unlisted_reasoning_task",
            requirements={"some_requirement"},
        )
        self.assertTrue(plan["allowed"], plan["errors"])
        self.assertEqual(plan["references"], [])
        self.assertEqual(plan["catalog_access"], "metadata_only")
        self.assertEqual(plan["reason"], "no_qualifying_reference")
        self.assertEqual(plan["soul_manifestation"]["status"], "not_applicable")
        self.assertEqual(
            plan["soul_manifestation"]["reason"],
            "no_qualifying_soul_reference",
        )
        self.assertEqual(plan["voice"]["expression_mode"], "encounter_restraint")
        self.assertEqual(plan["joint_convergence"]["status"], "not_applicable")
        self.assertEqual(plan["analysis_contract"]["mode"], "none")

    def test_safety_lock_blocks_load(self) -> None:
        state = self.analysis_state()
        state["safety_state"] = "active"
        plan = build_load_plan(state)
        self.assertTrue(plan["allowed"])
        self.assertEqual(plan["references"], [])
        self.assertEqual(plan["reason"], "safety_lock_disables_catalog_reference_and_asset_loading")

    def test_unavailable_asset_content_fails_closed(self) -> None:
        plan = build_load_plan(
            self.analysis_state(),
            task="judge_forgiveness",
            requirements={
                "identified_relationship_or_interaction",
                "concrete_permission_or_responsibility_question",
            },
            asset_ids=["asset.batch01.004"],
            asset_policy="selected_sections",
        )
        self.assertFalse(plan["allowed"])
        self.assertTrue(any("no published content path" in error for error in plan["errors"]))


if __name__ == "__main__":
    unittest.main()
