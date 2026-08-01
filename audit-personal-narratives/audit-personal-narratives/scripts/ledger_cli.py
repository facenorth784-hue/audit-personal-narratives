#!/usr/bin/env python3
"""Command-line access to the transactional local ledger runtime."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ledger_runtime import Ledger, LedgerError
from export_runtime import export_ledger
from load_planner import build_load_plan
from schema import default_event_state


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_object(path: Path) -> dict[str, Any]:
    value = _load(path)
    if not isinstance(value, dict):
        raise LedgerError(f"{path} must contain a JSON object")
    return value


def _load_list(path: Path) -> list[dict[str, Any]]:
    value = _load(path)
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise LedgerError(f"{path} must contain a JSON object list")
    return value


def _content(args: argparse.Namespace) -> str:
    if args.content is not None:
        return args.content
    if args.content_file is not None:
        return args.content_file.read_text(encoding="utf-8")
    raise LedgerError("one of --content or --content-file is required")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create")
    create.add_argument("root", type=Path)
    create.add_argument("event_id")
    create.add_argument("--state", type=Path)

    append_message = subparsers.add_parser("append-message")
    append_message.add_argument("ledger", type=Path)
    append_message.add_argument("message_id")
    message_content = append_message.add_mutually_exclusive_group()
    message_content.add_argument("--content")
    message_content.add_argument("--content-file", type=Path)
    append_message.add_argument("--mode", default="TOPIC_AUDIT")
    append_message.add_argument("--safety-sensitive", action="store_true")
    append_message.add_argument(
        "--capture-mode",
        choices=("verbatim_user_input", "imported_transcript", "developer_synthetic", "summary_only"),
        default="verbatim_user_input",
    )
    append_message.add_argument("--source-artifact-id")

    commit = subparsers.add_parser("commit-pass-one")
    commit.add_argument("ledger", type=Path)
    commit.add_argument("proposal", type=Path)
    commit.add_argument("--revisions", type=Path)

    append_response = subparsers.add_parser("append-response")
    append_response.add_argument("ledger", type=Path)
    append_response.add_argument("response", type=Path)

    append_feedback = subparsers.add_parser("append-feedback")
    append_feedback.add_argument("ledger", type=Path)
    append_feedback.add_argument("feedback", type=Path)

    plan_load = subparsers.add_parser("plan-load")
    plan_load.add_argument("ledger", type=Path)
    plan_load.add_argument("--output", type=Path)

    validate = subparsers.add_parser("validate")
    validate.add_argument("ledger", type=Path)
    validate.add_argument("--allow-incomplete", action="store_true")

    replay = subparsers.add_parser("replay")
    replay.add_argument("ledger", type=Path)
    replay.add_argument("--output", type=Path)

    recover = subparsers.add_parser("recover")
    recover.add_argument("ledger", type=Path)

    export = subparsers.add_parser("export")
    export.add_argument("ledger", type=Path)
    export.add_argument("output", type=Path)
    export.add_argument("--include-sensitive", action="store_true")
    export.add_argument("--authorize-sensitive", action="store_true")

    args = parser.parse_args()
    try:
        if args.command == "create":
            state = _load_object(args.state) if args.state else default_event_state(args.event_id)
            ledger = Ledger.create(args.root, args.event_id, state)
            print(f"CREATED {ledger.path}")
            return 0

        ledger = Ledger(args.ledger)
        if args.command == "append-message":
            record = ledger.append_user_message(
                args.message_id,
                _content(args),
                mode=args.mode,
                safety_sensitive=args.safety_sensitive,
                capture_mode=args.capture_mode,
                source_artifact_id=args.source_artifact_id,
            )
            print(json.dumps(record, ensure_ascii=False))
            return 0
        if args.command == "commit-pass-one":
            proposal = _load_object(args.proposal)
            revisions = _load_list(args.revisions) if args.revisions else []
            committed = ledger.commit_pass_one(proposal, revisions)
            print(json.dumps(committed, ensure_ascii=False))
            return 0
        if args.command == "append-response":
            response = _load_object(args.response)
            state_hash = ledger.append_response(response)
            print(json.dumps({"state_sha256": state_hash}, ensure_ascii=False))
            return 0
        if args.command == "append-feedback":
            feedback = _load_object(args.feedback)
            ledger.append_feedback(feedback)
            print("APPENDED developer-feedback")
            return 0
        if args.command == "plan-load":
            plan = build_load_plan(ledger.state())
            payload = json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
            if args.output:
                args.output.write_text(payload, encoding="utf-8")
            else:
                print(payload, end="")
            return 0 if plan["allowed"] and not plan["errors"] else 1
        if args.command == "validate":
            errors = ledger.validate(allow_incomplete=args.allow_incomplete)
            if errors:
                for error in errors:
                    print(f"FAIL {error}")
                return 1
            print(f"OK {args.ledger}")
            return 0
        if args.command == "replay":
            payload = json.dumps(ledger.replay(), ensure_ascii=False, indent=2) + "\n"
            if args.output:
                args.output.write_text(payload, encoding="utf-8")
            else:
                print(payload, end="")
            return 0
        if args.command == "recover":
            print("RECOVERED" if ledger.recover() else "NO_PENDING_COMMIT")
            return 0
        if args.command == "export":
            result = export_ledger(
                ledger,
                args.output,
                include_sensitive=args.include_sensitive,
                explicit_authorization=args.authorize_sensitive,
            )
            print(json.dumps({
                "output": str(args.output),
                "safety_content_included": result["safety_content_included"],
            }, ensure_ascii=False))
            return 0
    except (LedgerError, OSError, json.JSONDecodeError) as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
