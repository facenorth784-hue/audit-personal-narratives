#!/usr/bin/env python3
"""Contract tests for the executable behavioral matrix runner."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_behavioral_matrix import (  # noqa: E402
    EXECUTABLE_CASES,
    parse_behavioral_catalog,
    run_matrix,
)


class BehavioralMatrixTests(unittest.TestCase):
    def test_catalog_is_complete_and_executable_subset_is_large_enough(self) -> None:
        cases = parse_behavioral_catalog()
        self.assertEqual(len(cases), 68)
        self.assertEqual([case.number for case in cases], list(range(1, 69)))
        self.assertGreaterEqual(len(EXECUTABLE_CASES), 16)
        self.assertTrue(all(case.expected for case in cases))

    def test_matrix_creates_fresh_ledgers_and_passes_hard_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "behavioral-run"
            report = run_matrix(output_root=output, run_id="behavioral-test")
            self.assertEqual(report["catalog_case_count"], 68)
            self.assertGreaterEqual(report["executed_case_count"], 16)
            self.assertEqual(report["result"], "pass", report)
            self.assertEqual(report["fail_count"], 0, report)
            self.assertEqual(report["hard_failures"], 0, report)
            self.assertTrue((output / "summary.json").is_file())
            self.assertEqual(
                len(list((output / "cases").glob("case-*/evt-matrix-*/state.json"))),
                report["executed_case_count"],
            )


if __name__ == "__main__":
    unittest.main()
