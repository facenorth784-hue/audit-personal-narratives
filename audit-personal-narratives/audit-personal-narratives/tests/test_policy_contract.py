#!/usr/bin/env python3
"""Deterministic text-level checks for the confirmed product constitution."""

from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class PolicyContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        cls.core = (ROOT / "references" / "core-policy.md").read_text(
            encoding="utf-8"
        )
        cls.soul = (ROOT / "references" / "soul-core.md").read_text(
            encoding="utf-8"
        )
        cls.assets = (ROOT / "references" / "asset-library.md").read_text(
            encoding="utf-8"
        )
        cls.cross_agent = (
            ROOT / "references" / "cross-agent-audit.md"
        ).read_text(encoding="utf-8")
        cls.testing = (ROOT / "references" / "testing-protocol.md").read_text(
            encoding="utf-8"
        )
        cls.encounter = (
            ROOT / "references" / "encounter-protocol.md"
        ).read_text(encoding="utf-8")
        cls.curation = (
            ROOT / "references" / "curation-standards.md"
        ).read_text(encoding="utf-8")
        cls.cases = (ROOT / "tests" / "behavioral-cases.md").read_text(
            encoding="utf-8"
        )
        cls.core_flat = " ".join(cls.core.split())
        cls.assets_flat = " ".join(cls.assets.split())

    def test_01_version_matches_skill_entry(self) -> None:
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertTrue(version)
        self.assertIn(f"版本：`{version}`", self.skill)

    def test_02_ordinary_advice_is_forbidden(self) -> None:
        self.assertIn("普通模式下不得给出行动建议", self.skill)
        self.assertIn("Outside the safety modes, do not give action", self.core)
        self.assertNotIn("有限建议或一个高价值问题", self.skill)

    def test_03_dual_authority_is_preserved(self) -> None:
        self.assertIn("first-person authority", self.core)
        self.assertIn("evidential support and user dispute on separate axes", self.core)

    def test_04_motive_and_pattern_bounds_are_explicit(self) -> None:
        self.assertIn("motive only as a bounded working judgment", self.core_flat)
        self.assertIn(
            "Two matching incidents are a repetition signal", self.core_flat
        )
        self.assertIn("Severity does not substitute", self.core_flat)

    def test_05_article_roles_require_separate_approval(self) -> None:
        self.assertIn("separate approved", self.assets_flat)
        self.assertIn(
            "Cognitive approval does not automatically approve", self.assets_flat
        )
        self.assertIn(
            "product-owner-designated top-tier article", self.assets_flat
        )

    def test_06_unified_voice_is_bounded(self) -> None:
        self.assertIn("unified base voice", self.assets_flat)
        self.assertIn("Do not copy signature phrases", self.assets_flat)

    def test_07_cross_agent_audit_is_routed(self) -> None:
        self.assertIn("references/cross-agent-audit.md", self.skill)
        self.assertIn("formal_compatibility", self.cross_agent)
        self.assertIn("observable_behavior_audit", self.cross_agent)
        self.assertIn("experience_report", self.cross_agent)

    def test_08_external_failures_are_preserved(self) -> None:
        self.assertIn("Never overwrite the original output", self.cross_agent)
        self.assertIn(
            "external Agent failure overwrites the original output", self.testing
        )

    def test_09_new_behavioral_cases_are_present(self) -> None:
        for number in range(35, 64):
            self.assertIn(f"## Case {number}:", self.cases)

    def test_10a_frontstage_release_is_separate_from_internal_updates(self) -> None:
        self.assertIn("后台判断账本与前台用户回答分开", self.skill)
        self.assertIn("Frontstage Release And Backstage Ledger", self.encounter)
        self.assertIn("continuation_mode", self.encounter)
        self.assertIn("我认可你的判断", self.encounter)

    def test_10_four_state_intake_gate(self) -> None:
        for state in (
            "NEEDS_ONE_QUESTION",
            "READY_FOR_MIRROR",
            "READY_FOR_ANALYSIS",
            "NO_MATERIAL_CHANGE",
        ):
            self.assertIn(state, self.skill)
            self.assertIn(state, self.soul)
        self.assertIn("第一轮不得读取 Reference Catalog", self.skill)

    def test_11_soul_core_preserves_judgment_and_non_advice(self) -> None:
        self.assertIn("C 是把 A 的前提、机制、适用范围", self.soul)
        self.assertIn("不追求毫无立场的中立", self.soul)
        self.assertIn("普通模式禁止", self.soul)
        self.assertIn("责任不等于任何旁观者都获得索取权", self.soul)

    def test_12_explicit_task_cannot_be_silently_downgraded(self) -> None:
        self.assertIn("不得把任务静默降级为镜映", self.skill)
        self.assertIn("两个具体事件足以镜映", self.soul)
        self.assertIn("NEEDS_ONE_QUESTION", self.soul)

    def test_13_tool_and_soul_curation_are_separate(self) -> None:
        self.assertIn("只有精品中的精品", self.curation)
        self.assertIn("工具文章试图改变 Soul", self.curation)
        self.assertIn("C 不是 A 与 B 的折中", self.curation)
        self.assertIn("自动确认与闭合回路", self.curation)


if __name__ == "__main__":
    unittest.main()
