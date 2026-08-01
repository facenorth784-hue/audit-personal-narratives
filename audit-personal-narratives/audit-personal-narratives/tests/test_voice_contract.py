#!/usr/bin/env python3
"""Regression tests for the derived voice package and frontstage contract."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_voice_catalog  # noqa: E402


class VoiceContractTests(unittest.TestCase):
    def test_catalog_is_derived_and_permission_limited(self) -> None:
        self.assertEqual(validate_voice_catalog.validate(), [])
        catalog = json.loads(
            (ROOT / "references" / "voice" / "catalog.yaml").read_text(
                encoding="utf-8"
            )
        )
        self.assertFalse(catalog["raw_content_included"])
        self.assertFalse(catalog["source_identity_fields_included"])
        self.assertTrue(catalog["permissions"]["supply_language_style"])
        self.assertFalse(catalog["permissions"]["supply_user_case_evidence"])
        self.assertFalse(catalog["permissions"]["allow_author_imitation"])
        self.assertFalse(catalog["permissions"]["allow_signature_phrase_reuse"])

    def test_base_voice_contains_positive_frontstage_rules(self) -> None:
        text = (ROOT / "references" / "voice" / "base-voice.md").read_text(
            encoding="utf-8"
        )
        for marker in (
            "对事可以锋利，对人保持尊重",
            "进入用户真正的问题",
            "只释放这",
            "个判断及其直接依据",
            "自然的未决焦点",
            "作者的身份",
        ):
            self.assertIn(marker, text)

    def test_mode_bundle_is_not_a_persona_catalog(self) -> None:
        text = (ROOT / "assets" / "controlled-expression-modes.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("模式不是角色扮演", text)
        self.assertIn("encounter_restraint", text)
        self.assertIn("个案事实", text)
        self.assertIn("does not tell the", text)
        self.assertIn("what action to take", text)

    def test_base_voice_requires_one_bounded_visible_soul_distinction(self) -> None:
        text = (ROOT / "references" / "voice" / "base-voice.md").read_text(
            encoding="utf-8"
        )
        for marker in (
            "soul_imprint.core_distinction",
            "前一到两段",
            "一个主要 Soul 区分",
            "我认可你的判断",
            "不能为了“体现灵魂”扩写成完整报告",
        ):
            self.assertIn(marker, text)


if __name__ == "__main__":
    unittest.main()
