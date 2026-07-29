#!/usr/bin/env python3
"""Regression tests for schema-owned workbench runtime templates."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import generate_runtime_templates  # noqa: E402
import validate_records  # noqa: E402
from schema import SCHEMA_VERSION, SKILL_VERSION, default_event_state  # noqa: E402


class TemplateGenerationTests(unittest.TestCase):
    def test_generated_templates_are_current(self) -> None:
        self.assertEqual(generate_runtime_templates.check_templates(), [])

    def test_default_state_is_contract_valid(self) -> None:
        errors: list[str] = []
        validate_records.validate_event_state(default_event_state(), errors)
        self.assertEqual(errors, [])

    def test_templates_use_canonical_versions(self) -> None:
        state = json.loads(
            generate_runtime_templates.STATE_TEMPLATE.read_text(encoding="utf-8")
        )
        response = json.loads(
            generate_runtime_templates.RESPONSE_TEMPLATE.read_text(encoding="utf-8")
        )
        self.assertEqual(state["schema_version"], SCHEMA_VERSION)
        self.assertEqual(response["schema_version"], SCHEMA_VERSION)
        self.assertEqual(response["skill_version"], SKILL_VERSION)
        self.assertNotIn("0.1.9", generate_runtime_templates.RESPONSE_TEMPLATE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
