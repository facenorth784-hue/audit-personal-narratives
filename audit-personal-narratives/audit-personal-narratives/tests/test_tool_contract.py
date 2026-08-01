#!/usr/bin/env python3
"""Deterministic checks for curated-article tool References."""

from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_validator():
    path = ROOT / "scripts" / "validate_tool_catalog.py"
    spec = importlib.util.spec_from_file_location("validate_tool_catalog", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ToolContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.validator = load_validator()
        cls.tool_root = ROOT / "references" / "tools"
        cls.bodies = list(cls.tool_root.glob("*/body.md"))

    def test_01_catalog_validates(self) -> None:
        self.assertEqual(self.validator.validate(), [])

    def test_02_eight_tool_references_exist(self) -> None:
        self.assertEqual(len(list(self.tool_root.glob("*/route.yaml"))), 8)
        self.assertEqual(len(self.bodies), 8)

    def test_03_exact_task_route(self) -> None:
        result = self.validator.select(
            "audit_consent",
            {"identified_interaction", "concrete_permission_or_boundary_question"},
            set(),
            True,
        )
        self.assertEqual(result["tools"], ["consent-boundaries-privacy"])

    def test_04_insufficient_or_non_material_loads_nothing(self) -> None:
        self.assertEqual(
            self.validator.select("audit_consent", set(), set(), True)["tools"],
            [],
        )
        self.assertEqual(
            self.validator.select(
                "audit_consent",
                {"identified_interaction", "concrete_permission_or_boundary_question"},
                set(),
                False,
            )["tools"],
            [],
        )

    def test_05_safety_exclusion_blocks_tool(self) -> None:
        result = self.validator.select(
            "audit_risk",
            {"identified_risk_or_harm_question", "ordinary_analysis_permitted"},
            {"immediate_safety"},
            True,
        )
        self.assertEqual(result["tools"], [])

    def test_06_tool_assets_are_derived_and_identity_free(self) -> None:
        path = ROOT / "assets" / "catalogs" / "tool-assets.yaml"
        catalog = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(catalog["source_count"], 82)
        self.assertEqual(catalog["portable_tool_units"], 80)
        self.assertEqual(catalog["counterexample_only_sources"], 2)
        self.assertFalse(catalog["raw_content_included"])
        self.assertFalse(catalog["identity_fields_included"])
        self.assertFalse(catalog["runtime_raw_article_loading"])

    def test_07_tools_cannot_change_soul_or_style(self) -> None:
        path = ROOT / "assets" / "catalogs" / "tool-assets.yaml"
        permissions = json.loads(path.read_text(encoding="utf-8"))["permissions"]
        self.assertTrue(permissions["supply_tool_rules"])
        self.assertFalse(permissions["supply_soul_rules"])
        self.assertFalse(permissions["supply_language_style"])
        self.assertFalse(permissions["supply_user_case_evidence"])

    def test_08_every_tool_preserves_non_advice(self) -> None:
        for body_path in self.bodies:
            body = body_path.read_text(encoding="utf-8")
            self.assertIn("不得", body, body_path.name)
            self.assertTrue(
                "建议" in body or "行动" in body or "处方" in body,
                body_path.name,
            )

    def test_09_evidence_inference_declares_joint_aggregation_contract(self) -> None:
        routes = self.validator.load_catalog(self.tool_root / "catalog.yaml")[1]
        route = routes["evidence-inference"]
        profile = route["aggregation_profile"]
        self.assertTrue(profile["supports_joint_convergence"])
        self.assertEqual(
            profile["required_checks"],
            [
                "object_attribution",
                "temporal_structure",
                "mechanism_diversity",
                "common_cause",
                "counterexamples",
            ],
        )
        self.assertEqual(profile["output_order"][0], "shared_trend")
        self.assertIn("primary_emotional_focus", profile["forbidden_upgrades"])
        body = (self.tool_root / "evidence-inference" / "body.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("联合证据与累积判断", body)
        self.assertIn("共同原因", body)
        self.assertIn("反例", body)


if __name__ == "__main__":
    unittest.main()
