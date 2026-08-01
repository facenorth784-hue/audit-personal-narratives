#!/usr/bin/env python3
"""Validate one canonical 0.2 topic-ledger directory as a coherent unit."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import validate_event_logs
import validate_records


LOG_FILES = {
    "messages.jsonl": "messages",
    "revisions.jsonl": "revisions",
    "responses.jsonl": "responses",
    "developer-feedback.jsonl": "developer_feedback",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_state(path: Path) -> tuple[dict[str, Any] | None, list[str]]:
    errors = validate_records.validate(path)
    if errors:
        return None, [f"state.json: {error}" for error in errors]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"state.json: cannot read valid JSON: {exc}"]
    return data, []


def _versions_nondecreasing(
    records: list[dict[str, Any]], label: str, errors: list[str]
) -> None:
    versions = [record.get("state_version") for record in records]
    if all(isinstance(version, int) for version in versions) and versions != sorted(
        versions
    ):
        errors.append(f"{label}: state_version values must be nondecreasing")


def _read_field(data: dict[str, Any], dotted_field: str) -> object:
    value: object = data
    for part in dotted_field.split("."):
        if not isinstance(value, dict) or part not in value:
            return _MISSING
        value = value[part]
    return value


_MISSING = object()


def _state_snapshot_matches(recorded: object, committed: object) -> bool:
    """Compare a possibly partial revision snapshot with committed state."""
    if isinstance(recorded, dict):
        if not isinstance(committed, dict):
            return False
        for key, value in recorded.items():
            # Rationale is explanatory prose, not an operational state invariant.
            if key == "rationale":
                continue
            if key not in committed or not _state_snapshot_matches(
                value, committed[key]
            ):
                return False
        return True
    return recorded == committed


def validate_ledger(
    ledger: Path,
    *,
    allow_incomplete: bool = False,
    pre_state: Path | None = None,
    post_state: Path | None = None,
) -> list[str]:
    errors: list[str] = []
    if not ledger.is_dir():
        return [f"not a directory: {ledger}"]

    state_path = ledger / "state.json"
    messages_path = ledger / "messages.jsonl"
    required = [state_path, messages_path]
    if not allow_incomplete:
        required.extend([ledger / "revisions.jsonl", ledger / "responses.jsonl"])
    for path in required:
        if not path.is_file():
            errors.append(f"missing required file: {path.name}")
    if errors:
        return errors

    state, state_errors = _load_state(state_path)
    errors.extend(state_errors)
    if state is None:
        return errors

    streams: dict[str, list[dict[str, Any]]] = {}
    for filename, key in LOG_FILES.items():
        path = ledger / filename
        if not path.exists():
            streams[key] = []
            continue
        records, record_errors = validate_event_logs.read_records(path)
        streams[key] = records
        errors.extend(f"{filename}: {error}" for error in record_errors)

    expected_event_id = state.get("event_id")
    for key, records in streams.items():
        for index, record in enumerate(records, 1):
            if record.get("event_id") != expected_event_id:
                errors.append(
                    f"{key}[{index}]: event_id does not match state.json"
                )

    messages = streams["messages"]
    revisions = streams["revisions"]
    responses = streams["responses"]
    feedback = streams["developer_feedback"]
    message_by_id = {
        record.get("message_id"): record
        for record in messages
        if isinstance(record.get("message_id"), str)
    }
    messages_by_turn: dict[str, list[dict[str, Any]]] = {}
    for message in messages:
        turn_id = message.get("turn_id")
        if isinstance(turn_id, str):
            messages_by_turn.setdefault(turn_id, []).append(message)
    response_ids = {
        record.get("response_id")
        for record in responses
        if isinstance(record.get("response_id"), str)
    }
    responses_by_turn: dict[str, list[dict[str, Any]]] = {}
    for response in responses:
        turn_id = response.get("turn_id")
        if isinstance(turn_id, str):
            responses_by_turn.setdefault(turn_id, []).append(response)
    turn_metadata_present = bool(messages_by_turn or responses_by_turn)
    for turn_id, turn_messages in messages_by_turn.items():
        if len(turn_messages) > 1:
            errors.append(f"turn_id {turn_id!r}: multiple user messages are bound to one turn")
    for turn_id, turn_responses in responses_by_turn.items():
        if len(turn_responses) > 1:
            errors.append(f"turn_id {turn_id!r}: multiple responses are bound to one turn")
        turn_messages = messages_by_turn.get(turn_id, [])
        if len(turn_messages) != 1:
            errors.append(f"turn_id {turn_id!r}: response has no unique user message")
        elif turn_responses[0].get("message_id") != turn_messages[0].get("message_id"):
            errors.append(f"turn_id {turn_id!r}: response message_id does not match input")

    evidence = state.get("evidence", [])
    if isinstance(evidence, list):
        for index, item in enumerate(evidence):
            if not isinstance(item, dict):
                continue
            source_id = item.get("source_message_id")
            source = message_by_id.get(source_id)
            if source is None:
                errors.append(
                    f"state.evidence[{index}]: unknown source_message_id {source_id!r}"
                )
                continue
            quote = item.get("source_quote")
            if isinstance(quote, str) and quote and quote not in source.get("content", ""):
                errors.append(
                    f"state.evidence[{index}]: source_quote is absent from source content"
                )

    judgment_ids = {
        item.get("judgment_id")
        for item in state.get("judgments", [])
        if isinstance(item, dict) and isinstance(item.get("judgment_id"), str)
    }
    current_state_version = state.get("state_version")

    turn_history = state.get("turn_history", [])
    if isinstance(turn_history, list):
        seen_turns: set[str] = set()
        for index, turn in enumerate(turn_history, 1):
            if not isinstance(turn, dict):
                continue
            turn_id = turn.get("turn_id")
            message_id = turn.get("message_id")
            if not isinstance(turn_id, str) or not isinstance(message_id, str):
                continue
            if turn_id in seen_turns:
                errors.append(f"state.turn_history[{index}]: duplicate turn_id {turn_id!r}")
            seen_turns.add(turn_id)
            message = message_by_id.get(message_id)
            if message is None:
                errors.append(
                    f"state.turn_history[{index}]: unknown message_id {message_id!r}"
                )
                continue
            if message.get("turn_id") != turn_id:
                errors.append(
                    f"state.turn_history[{index}]: message turn_id does not match"
                )
            if turn.get("content_hash") not in {None, message.get("content_hash")}:
                errors.append(
                    f"state.turn_history[{index}]: content_hash does not match input"
                )

    last_state_values: dict[str, object] = {}
    last_state_versions: dict[str, int] = {}
    for index, record in enumerate(revisions, 1):
        message_id = record.get("message_id")
        if message_id not in message_by_id:
            errors.append(
                f"revisions[{index}]: unknown source message_id {message_id!r}"
            )
        if record.get("revision_scope") == "judgment":
            judgment_id = record.get("judgment_id")
            if judgment_id not in judgment_ids:
                errors.append(
                    f"revisions[{index}]: judgment_id {judgment_id!r} is absent from state"
                )
        elif record.get("revision_scope") == "state":
            affected_fields = record.get("affected_fields", [])
            from_state = record.get("from_state", {})
            to_state = record.get("to_state", {})
            if (
                isinstance(affected_fields, list)
                and isinstance(from_state, dict)
                and isinstance(to_state, dict)
            ):
                for field in affected_fields:
                    if not isinstance(field, str):
                        continue
                    if (
                        field in last_state_values
                        and _read_field(from_state, field) != last_state_values[field]
                    ):
                        errors.append(
                            f"revisions[{index}]: from_state.{field} does not continue "
                            "the prior state revision"
                        )
                    to_value = _read_field(to_state, field)
                    if to_value is not _MISSING:
                        last_state_values[field] = to_value
                        if isinstance(record.get("state_version"), int):
                            last_state_versions[field] = record["state_version"]
        turn_id = record.get("turn_id")
        if isinstance(turn_id, str):
            turn_messages = messages_by_turn.get(turn_id, [])
            if len(turn_messages) != 1 or turn_messages[0].get("message_id") != message_id:
                errors.append(
                    f"revisions[{index}]: turn_id does not resolve to message_id"
                )
        version = record.get("state_version")
        if isinstance(version, int) and isinstance(current_state_version, int):
            if version > current_state_version:
                errors.append(
                    f"revisions[{index}]: state_version exceeds committed state"
                )

    for index, record in enumerate(responses, 1):
        message_id = record.get("message_id")
        if message_id not in message_by_id:
            errors.append(
                f"responses[{index}]: unknown source message_id {message_id!r}"
            )
        version = record.get("state_version")
        if isinstance(version, int) and isinstance(current_state_version, int):
            if version > current_state_version:
                errors.append(
                    f"responses[{index}]: state_version exceeds committed state"
                )
            if version == current_state_version:
                for field in ("safety_state", "interaction_stage", "routing_load"):
                    if record.get(field) != state.get(field):
                        errors.append(
                            f"responses[{index}]: {field} differs from same-version state"
                        )
        turn_id = record.get("turn_id")
        if isinstance(turn_id, str):
            turn_messages = messages_by_turn.get(turn_id, [])
            if len(turn_messages) != 1 or turn_messages[0].get("message_id") != message_id:
                errors.append(
                    f"responses[{index}]: turn_id does not resolve to message_id"
                )

    if turn_metadata_present and not allow_incomplete:
        for turn_id in messages_by_turn:
            if not responses_by_turn.get(turn_id):
                errors.append(f"turn_id {turn_id!r}: completed ledger has no response")

    for index, record in enumerate(feedback, 1):
        response_id = record.get("response_id")
        if response_id is not None and response_id not in response_ids:
            errors.append(
                f"developer_feedback[{index}]: unknown response_id {response_id!r}"
            )

    _versions_nondecreasing(revisions, "revisions.jsonl", errors)
    _versions_nondecreasing(responses, "responses.jsonl", errors)

    if isinstance(current_state_version, int):
        for field, value in last_state_values.items():
            if last_state_versions.get(field) != current_state_version:
                continue
            committed_value = _read_field(state, field)
            if committed_value is _MISSING:
                errors.append(
                    f"state revision affects unknown committed field {field!r}"
                )
            elif not _state_snapshot_matches(value, committed_value):
                errors.append(
                    f"latest state revision for {field!r} differs from committed state"
                )

    if pre_state is not None or post_state is not None:
        if pre_state is None or post_state is None:
            errors.append("--pre-state and --post-state must be provided together")
        else:
            for label, path in (("pre-state", pre_state), ("post-state", post_state)):
                if not path.is_file():
                    errors.append(f"{label} snapshot does not exist: {path}")
            if pre_state.is_file() and post_state.is_file():
                if _sha256(pre_state) != _sha256(post_state):
                    errors.append("second-pass immutability check failed: state hashes differ")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--allow-incomplete", action="store_true")
    parser.add_argument("--pre-state", type=Path)
    parser.add_argument("--post-state", type=Path)
    args = parser.parse_args()

    errors = validate_ledger(
        args.ledger,
        allow_incomplete=args.allow_incomplete,
        pre_state=args.pre_state,
        post_state=args.post_state,
    )
    if errors:
        print(f"FAIL {args.ledger}")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(f"OK   {args.ledger}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
