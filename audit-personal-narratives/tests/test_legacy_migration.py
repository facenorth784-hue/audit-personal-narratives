#!/usr/bin/env python3
"""Legacy ledger handling must be explicit and non-destructive."""

from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from migrate_legacy_ledger import inspect  # noqa: E402


class LegacyMigrationTests(unittest.TestCase):
    def test_old_run_is_reported_as_needing_a_fresh_run(self) -> None:
        source = (
            ROOT.parent
            / "workbench/test-runs/a-hard-0.1.9-20260724/cases/a06-three-case-pattern"
        )
        message_path = source / "messages.jsonl"
        before = hashlib.sha256(message_path.read_bytes()).hexdigest()
        report = inspect(source)
        after = hashlib.sha256(message_path.read_bytes()).hexdigest()

        self.assertFalse(report["safe_to_copy"])
        self.assertTrue(report["requires_fresh_run"])
        self.assertTrue(report["blocking_issues"])
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
