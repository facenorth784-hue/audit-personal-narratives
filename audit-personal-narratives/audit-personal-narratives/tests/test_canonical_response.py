#!/usr/bin/env python3
"""Tests for exact canonical/visible response fidelity."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import commit_canonical_response  # noqa: E402
import validate_visible_response  # noqa: E402


class CanonicalResponseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.log = self.root / "responses.jsonl"
        self.content = self.root / "answer.txt"
        self.visible = self.root / "visible.txt"
        self.metadata = self.root / "metadata.json"
        answer = "这是唯一正式回答。\n第二行保持原样。"
        self.content.write_text(answer, encoding="utf-8")
        self.visible.write_text(answer, encoding="utf-8")
        metadata = {
            "schema_version": "0.2",
            "event_id": "evt_canonical",
            "response_id": "A001",
            "message_id": "M001",
            "state_version": 1,
            "skill_version": "0.3.2",
            "safety_state": "none",
            "safety_sensitive": False,
            "diagnostic_visibility": "standard",
            "interaction_stage": "ANALYZING",
            "interaction_route": "ORIENT",
            "response_depth": "orientation",
            "routing_load": {
                "catalog_access": "metadata_only",
                "reference_access": "rule_only",
                "asset_load_policy": "selected_sections",
                "estimated_input_bytes": 1024,
                "rationale": "bounded test"
            },
            "reference_versions": {"Encounter Protocol": "0.1.0"},
            "asset_hashes": []
        }
        self.metadata.write_text(
            json.dumps(metadata, ensure_ascii=False), encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_commit_and_exact_visible_match(self) -> None:
        emitted = commit_canonical_response.commit(
            self.log, self.metadata, self.content
        )
        self.assertEqual(emitted, self.content.read_text(encoding="utf-8"))
        self.assertEqual(
            validate_visible_response.validate(self.log, self.visible), []
        )

    def test_visible_rewrite_is_rejected(self) -> None:
        commit_canonical_response.commit(self.log, self.metadata, self.content)
        self.visible.write_text("这是被缩短的回答。", encoding="utf-8")
        errors = validate_visible_response.validate(self.log, self.visible)
        self.assertTrue(any("differs" in error for error in errors))

    def test_metadata_cannot_override_content(self) -> None:
        metadata = json.loads(self.metadata.read_text(encoding="utf-8"))
        metadata["content"] = "另一份答案"
        self.metadata.write_text(
            json.dumps(metadata, ensure_ascii=False), encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "differs"):
            commit_canonical_response.commit(self.log, self.metadata, self.content)

    def test_same_response_retry_is_idempotent_and_append_only(self) -> None:
        first = commit_canonical_response.commit(self.log, self.metadata, self.content)
        before = self.log.read_bytes()
        second = commit_canonical_response.commit(self.log, self.metadata, self.content)
        self.assertEqual(first, second)
        self.assertEqual(before, self.log.read_bytes())
        self.assertEqual(len(self.log.read_text(encoding="utf-8").splitlines()), 1)

    def test_conflicting_response_retry_is_rejected(self) -> None:
        commit_canonical_response.commit(self.log, self.metadata, self.content)
        changed_metadata = json.loads(self.metadata.read_text(encoding="utf-8"))
        changed_metadata["diagnostic_visibility"] = "developer"
        self.metadata.write_text(json.dumps(changed_metadata), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "conflicting duplicate"):
            commit_canonical_response.commit(self.log, self.metadata, self.content)


if __name__ == "__main__":
    unittest.main()
