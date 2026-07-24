#!/usr/bin/env python3
"""Validate append-only JSONL event logs without external packages."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


REQUIRED = {
    "user_message": {
        "message_id",
        "mode",
        "safety_sensitive",
        "content",
        "content_hash",
    },
    "revision": {
        "revision_id",
        "message_id",
        "judgment_id",
        "action",
        "from_evidence_status",
        "to_evidence_status",
        "from_dispute_status",
        "to_dispute_status",
        "affected_layer",
        "reason",
        "state_version",
    },
    "response": {
        "response_id",
        "message_id",
        "state_version",
        "skill_version",
        "safety_state",
        "safety_sensitive",
        "diagnostic_visibility",
        "interaction_stage",
        "routing_load",
        "reference_versions",
        "asset_hashes",
        "content",
    },
    "developer_feedback": {
        "feedback_id",
        "response_id",
        "source_message_id",
        "feedback_type",
        "safety_sensitive",
        "promotion_status",
        "content",
        "targets",
    },
}


def validate(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return [f"cannot read file: {exc}"]

    if not lines:
        return ["log must contain at least one JSON record"]

    seen_ids: set[str] = set()
    for line_number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {line_number}: invalid JSON: {exc}")
            continue
        if not isinstance(record, dict):
            errors.append(f"line {line_number}: record must be an object")
            continue

        record_type = record.get("record_type")
        if record_type not in REQUIRED:
            errors.append(f"line {line_number}: unsupported record_type {record_type!r}")
            continue

        missing = sorted(REQUIRED[record_type] - set(record))
        if missing:
            errors.append(f"line {line_number}: missing fields {missing}")

        identity_fields = {
            "user_message": "message_id",
            "revision": "revision_id",
            "response": "response_id",
            "developer_feedback": "feedback_id",
        }
        identity = record.get(identity_fields[record_type])
        if not isinstance(identity, str) or not identity:
            errors.append(f"line {line_number}: invalid record identity")
        elif identity in seen_ids:
            errors.append(f"line {line_number}: duplicate record identity {identity}")
        else:
            seen_ids.add(identity)

        if record_type == "response":
            if not isinstance(record.get("safety_sensitive"), bool):
                errors.append(f"line {line_number}: invalid response safety_sensitive")
            elif record.get("safety_state") != "none" and not record.get(
                "safety_sensitive"
            ):
                errors.append(
                    f"line {line_number}: safety response must be safety_sensitive"
                )
            if record.get("diagnostic_visibility") not in {"standard", "developer"}:
                errors.append(f"line {line_number}: invalid response diagnostic_visibility")
            if record.get("safety_state") not in {
                "none",
                "active",
                "waiting_for_explicit_reentry",
                "reentered_by_user",
            }:
                errors.append(f"line {line_number}: invalid response safety_state")
            if record.get("interaction_stage") not in {
                "COLLECTING",
                "STRUCTURED_MIRROR",
                "ANALYZING",
                "CONVERGED",
            }:
                errors.append(
                    f"line {line_number}: invalid response interaction_stage"
                )
            routing_load = record.get("routing_load")
            if not isinstance(routing_load, dict):
                errors.append(f"line {line_number}: response routing_load must be an object")
            else:
                if routing_load.get("catalog_access") not in {"none", "metadata_only"}:
                    errors.append(f"line {line_number}: invalid response catalog_access")
                if routing_load.get("reference_access") not in {
                    "none",
                    "intake_only",
                    "rule_only",
                    "analytical",
                }:
                    errors.append(f"line {line_number}: invalid response reference_access")
                if routing_load.get("asset_load_policy") not in {
                    "none",
                    "selected_sections",
                    "full_text",
                }:
                    errors.append(f"line {line_number}: invalid response asset_load_policy")

        if record_type == "user_message":
            if not isinstance(record.get("safety_sensitive"), bool):
                errors.append(f"line {line_number}: invalid user safety_sensitive")
            elif record.get("mode") in {
                "IMMEDIATE_SAFETY",
                "EMOTIONAL_STABILIZATION",
            } and not record.get("safety_sensitive"):
                errors.append(
                    f"line {line_number}: safety-mode user message must be safety_sensitive"
                )

        if record_type == "developer_feedback":
            if record.get("feedback_type") not in {
                "interaction_experience",
                "system_diagnosis",
                "product_decision",
                "insight_candidate",
                "asset_candidate",
                "test_candidate",
            }:
                errors.append(f"line {line_number}: invalid developer feedback_type")
            if not isinstance(record.get("safety_sensitive"), bool):
                errors.append(f"line {line_number}: invalid developer feedback safety_sensitive")
            if record.get("promotion_status") not in {
                "candidate",
                "reviewed",
                "approved",
                "rejected",
                "promoted",
            }:
                errors.append(f"line {line_number}: invalid developer promotion_status")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", type=Path)
    args = parser.parse_args()

    failed = False
    for path in args.logs:
        errors = validate(path)
        if errors:
            failed = True
            print(f"FAIL {path}")
            for error in errors:
                print(f"  - {error}")
        else:
            print(f"OK   {path}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
