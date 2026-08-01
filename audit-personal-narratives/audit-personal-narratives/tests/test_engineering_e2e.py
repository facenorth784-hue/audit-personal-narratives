#!/usr/bin/env python3
"""Smoke test for fresh synthetic 0.5.3 E2E run generation."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_engineering_e2e import run_e2e  # noqa: E402


class EngineeringE2ETests(unittest.TestCase):
    def test_fresh_run_has_four_valid_cases(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = run_e2e(Path(directory) / "run")
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["skill_version"], "0.5.3")
            self.assertTrue(manifest["synthetic_input_only"])
            self.assertEqual(len(manifest["cases"]), 4)
            self.assertEqual(summary["hard_failures"], 0)
            self.assertEqual(summary["result"], "pass")
            for case in manifest["cases"]:
                self.assertEqual(case["validation"], "passed")


if __name__ == "__main__":
    unittest.main()
