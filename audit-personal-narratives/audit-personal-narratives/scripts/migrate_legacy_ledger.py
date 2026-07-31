#!/usr/bin/env python3
"""Inspect legacy topic ledgers and copy only already-canonical ledgers.

Historical runs are never rewritten in place.  Semantic migrations are refused
when fields such as judgment scope or source identity cannot be recovered
without inventing evidence; the report becomes the explicit handoff for a
fresh 0.4.0 run.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import validate_event_logs
import validate_records
import validate_topic_ledger


LOG_FILES = {
    "messages.jsonl": "messages",
    "revisions.jsonl": "revisions",
    "responses.jsonl": "responses",
    "developer-feedback.jsonl": "developer_feedback",
}


def _records(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not path.exists():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            value = json.loads(line)
            if isinstance(value, dict):
                records.append(value)
    return records


def inspect(source: Path) -> dict[str, Any]:
    report: dict[str, Any] = {
        "source": str(source.resolve()),
        "target_schema_version": "0.2",
        "safe_to_copy": False,
        "files": {},
        "blocking_issues": [],
    }
    state_path = source / "state.json"
    if not state_path.is_file():
        report["blocking_issues"].append("missing state.json")
        return report

    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        report["blocking_issues"].append(f"invalid state.json: {exc}")
        return report
    if not isinstance(state, dict):
        report["blocking_issues"].append("state.json must contain an object")
        return report
    report["state_schema_version"] = state.get("schema_version")
    report["event_id"] = state.get("event_id")
    state_errors = validate_records.validate(state_path)
    if state_errors:
        report["blocking_issues"].extend(f"state.json: {error}" for error in state_errors)

    for filename, key in LOG_FILES.items():
        path = source / filename
        records = _records(path)
        record_types = sorted({record.get("record_type") for record in records})
        file_report = {
            "record_count": len(records),
            "record_types": record_types,
            "exists": path.exists(),
        }
        if path.exists():
            errors = validate_event_logs.validate(path)
            file_report["validation_errors"] = errors
            if errors:
                report["blocking_issues"].extend(f"{filename}: {error}" for error in errors)
        else:
            file_report["validation_errors"] = []
        report["files"][key] = file_report

    if not report["blocking_issues"]:
        report["safe_to_copy"] = True
        report["ledger_validation"] = validate_topic_ledger.validate_ledger(source)
        if report["ledger_validation"]:
            report["safe_to_copy"] = False
            report["blocking_issues"].extend(report["ledger_validation"])
    report["requires_fresh_run"] = bool(report["blocking_issues"])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    report = inspect(args.source)
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")

    if args.output:
        if not report["safe_to_copy"]:
            print("FAIL refusing to copy a non-canonical ledger", file=sys.stderr)
            return 1
        destination = args.output.resolve()
        if destination.exists():
            print(f"FAIL destination already exists: {destination}", file=sys.stderr)
            return 1
        shutil.copytree(args.source, destination)
    return 0 if report["safe_to_copy"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
