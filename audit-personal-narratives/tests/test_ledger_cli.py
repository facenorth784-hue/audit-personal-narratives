#!/usr/bin/env python3
"""Smoke tests for the complete local ledger CLI surface."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "ledger_cli.py"


class LedgerCliTests(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI), *args],
            cwd=ROOT.parent,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_create_append_validate_replay_and_plan(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            created = self.run_cli("create", str(root), "evt-cli")
            self.assertEqual(created.returncode, 0, created.stderr)

            ledger = root / "evt-cli"
            appended = self.run_cli(
                "append-message",
                str(ledger),
                "M001",
                "--content",
                "用户输入",
            )
            self.assertEqual(appended.returncode, 0, appended.stderr)
            self.assertEqual(json.loads(appended.stdout)["message_id"], "M001")

            validated = self.run_cli("validate", str(ledger), "--allow-incomplete")
            self.assertEqual(validated.returncode, 0, validated.stderr)

            plan = self.run_cli("plan-load", str(ledger))
            self.assertEqual(plan.returncode, 0, plan.stderr)
            self.assertEqual(json.loads(plan.stdout)["asset_load_policy"], "none")

            replay = self.run_cli("replay", str(ledger))
            self.assertEqual(replay.returncode, 0, replay.stderr)
            self.assertEqual(len(json.loads(replay.stdout)["messages"]), 1)

    def test_commit_response_and_feedback_commands(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "event-state.json").read_text(
                encoding="utf-8"
            )
        )
        fixture["event_id"] = "evt-cli-complete"
        proposal = json.loads(json.dumps(fixture))
        proposal["evidence"][0]["source_message_id"] = "M001"
        revision = {
            "revision_id": "R001",
            "message_id": "M001",
            "revision_scope": "judgment",
            "judgment_id": "J001",
            "action": "SUPPORT",
            "from_evidence_status": "provisional",
            "to_evidence_status": "supported",
            "from_dispute_status": "undisputed",
            "to_dispute_status": "undisputed",
            "affected_layer": "event",
            "reason": "CLI complete ledger test",
        }
        response = {
            "response_id": "A001",
            "message_id": "M001",
            "skill_version": "0.3.0",
            "safety_state": "none",
            "safety_sensitive": False,
            "diagnostic_visibility": "standard",
            "interaction_stage": "STRUCTURED_MIRROR",
            "routing_load": fixture["routing_load"],
            "reference_versions": {},
            "asset_hashes": [],
            "content": "CLI response",
        }
        feedback = {
            "feedback_id": "D001",
            "response_id": "A001",
            "source_message_id": "M001",
            "feedback_type": "system_diagnosis",
            "safety_sensitive": False,
            "promotion_status": "candidate",
            "content": "CLI feedback",
            "targets": ["cli"],
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_path = root / "state.json"
            proposal_path = root / "proposal.json"
            revisions_path = root / "revisions.json"
            response_path = root / "response.json"
            feedback_path = root / "feedback.json"
            for path, value in (
                (state_path, fixture),
                (proposal_path, proposal),
                (revisions_path, [revision]),
                (response_path, response),
                (feedback_path, feedback),
            ):
                path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

            self.assertEqual(
                self.run_cli(
                    "create", str(root), "evt-cli-complete", "--state", str(state_path)
                ).returncode,
                0,
            )
            ledger = root / "evt-cli-complete"
            self.assertEqual(
                self.run_cli(
                    "append-message", str(ledger), "M001", "--content", "输入"
                ).returncode,
                0,
            )
            self.assertEqual(
                self.run_cli(
                    "commit-pass-one", str(ledger), str(proposal_path), "--revisions", str(revisions_path)
                ).returncode,
                0,
            )
            self.assertEqual(
                self.run_cli("append-response", str(ledger), str(response_path)).returncode,
                0,
            )
            self.assertEqual(
                self.run_cli("append-feedback", str(ledger), str(feedback_path)).returncode,
                0,
            )
            validated = self.run_cli("validate", str(ledger))
            self.assertEqual(validated.returncode, 0, validated.stderr)
            export_path = root / "topic-export.json"
            exported = self.run_cli("export", str(ledger), str(export_path))
            self.assertEqual(exported.returncode, 0, exported.stderr)
            self.assertFalse(json.loads(exported.stdout)["safety_content_included"])
            self.assertEqual(json.loads(export_path.read_text(encoding="utf-8"))["event_id"], "evt-cli-complete")


if __name__ == "__main__":
    unittest.main()
