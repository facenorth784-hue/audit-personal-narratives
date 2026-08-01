#!/usr/bin/env python3
"""Deterministic checks for Soul References, routing, and derived assets."""

from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_router():
    path = ROOT / "scripts" / "validate_soul_catalog.py"
    spec = importlib.util.spec_from_file_location("validate_soul_catalog", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class SoulContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.router = load_router()
        cls.soul_root = ROOT / "references" / "soul"
        cls.bodies = "\n".join(
            path.read_text(encoding="utf-8")
            for path in cls.soul_root.glob("*/body.md")
        )

    def test_01_catalog_validates(self) -> None:
        self.assertEqual(self.router.validate(), [])

    def test_02_five_soul_references_exist(self) -> None:
        routes = list(self.soul_root.glob("*/route.yaml"))
        bodies = list(self.soul_root.glob("*/body.md"))
        self.assertEqual(len(routes), 5)
        self.assertEqual(len(bodies), 5)

    def test_03_exact_deterministic_route(self) -> None:
        result = self.router.select(
            "judge_forgiveness",
            {"identified_relationship_or_interaction", "concrete_permission_or_responsibility_question"},
            set(),
            True,
        )
        self.assertEqual(result["primary"], "relationship-permission")

    def test_04_no_material_or_missing_requirement_loads_nothing(self) -> None:
        self.assertIsNone(
            self.router.select("judge_forgiveness", set(), set(), False)["primary"]
        )
        self.assertIsNone(
            self.router.select("judge_forgiveness", set(), set(), True)["primary"]
        )

    def test_05_asset_catalog_contains_19_derived_sources(self) -> None:
        path = ROOT / "assets" / "catalogs" / "soul-assets.yaml"
        catalog = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(catalog["assets"]), 19)
        self.assertFalse(catalog["raw_content_included"])
        self.assertFalse(catalog["identity_fields_included"])

    def test_06_soul_value_rules_are_present(self) -> None:
        phrases = [
            "成功与向外责任", "努力、能力与失败", "勇气", "职业责任",
            "友谊与代价", "宽恕", "给予、债务与拒绝", "爱与不方便的权利",
            "评价权的层级", "多种基本善", "快乐与游戏", "意义与完整性",
            "真实与严谨", "成熟", "保护性收益", "学习与具体使用",
            "极端表达与比例", "批判与替代的严肃性", "金钱与社会根基",
            "风险管理与集体归罪",
        ]
        for phrase in phrases:
            self.assertIn(phrase, self.bodies)

    def test_07_every_body_preserves_non_advice(self) -> None:
        for path in self.soul_root.glob("*/body.md"):
            body = path.read_text(encoding="utf-8")
            self.assertTrue(
                "普通模式" in body and ("不得" in body or "不转成" in body or "不把" in body),
                path.name,
            )

    def test_08_every_route_exposes_one_bounded_soul_imprint(self) -> None:
        _, routes = self.router.load_catalog()
        self.assertEqual(len(routes), 5)
        for route_id, route in routes.items():
            imprint = route["soul_imprint"]
            self.assertEqual(imprint["id"], f"imprint.{route_id}")
            self.assertEqual(imprint["visible_move_budget"], 1)
            self.assertTrue(imprint["core_distinction"])
            self.assertTrue(imprint["boundary"])


if __name__ == "__main__":
    unittest.main()
