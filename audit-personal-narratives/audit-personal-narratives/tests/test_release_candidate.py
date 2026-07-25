#!/usr/bin/env python3
"""Release-candidate scan remains part of the regression suite."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_release_candidate  # noqa: E402


class ReleaseCandidateTests(unittest.TestCase):
    def test_release_candidate_has_no_structural_or_leakage_errors(self) -> None:
        self.assertEqual(validate_release_candidate.validate(), [])


if __name__ == "__main__":
    unittest.main()
