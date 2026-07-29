#!/usr/bin/env python3
"""Explicit, non-destructive exports for local topic ledgers."""

from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from ledger_runtime import Ledger, LedgerError


SENSITIVE_STATE_FIELDS = (
    "event_summary",
    "emotion_state",
    "evidence",
    "user_inferences",
    "system_hypotheses",
    "judgments",
    "disputed_items",
    "unknowns",
    "conflicts",
    "missing_information",
    "reasoning_fingerprints",
)


def _sensitive_present(replay: dict[str, Any]) -> bool:
    state = replay["state"]
    return bool(
        state.get("safety_retention", {}).get("safety_sensitive")
        or any(item.get("safety_sensitive") for item in replay["messages"])
        or any(item.get("safety_sensitive") for item in replay["responses"])
        or any(item.get("safety_sensitive") for item in replay["developer_feedback"])
    )


def _redact_state(state: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(state)
    for field in SENSITIVE_STATE_FIELDS:
        result.pop(field, None)
    result["sensitive_content_omitted"] = True
    return result


def _visible_records(
    records: list[dict[str, Any]],
    *,
    include_sensitive: bool,
    sensitive_message_ids: set[str],
) -> list[dict[str, Any]]:
    visible: list[dict[str, Any]] = []
    for record in records:
        if include_sensitive:
            visible.append(copy.deepcopy(record))
            continue
        if record.get("safety_sensitive"):
            continue
        if record.get("message_id") in sensitive_message_ids:
            continue
        if record.get("source_message_id") in sensitive_message_ids:
            continue
        visible.append(copy.deepcopy(record))
    return visible


def build_export(
    ledger: Ledger,
    *,
    include_sensitive: bool = False,
    explicit_authorization: bool = False,
) -> dict[str, Any]:
    if include_sensitive and not explicit_authorization:
        raise LedgerError("including safety-sensitive content requires explicit authorization")
    errors = ledger.validate()
    if errors:
        raise LedgerError("cannot export invalid ledger: " + "; ".join(errors))
    replay = ledger.replay()
    sensitive = _sensitive_present(replay)
    if include_sensitive and not sensitive:
        explicit_authorization = False
    sensitive_message_ids = {
        item["message_id"]
        for item in replay["messages"]
        if item.get("safety_sensitive") and isinstance(item.get("message_id"), str)
    }
    return {
        "record_type": "topic_export",
        "schema_version": "0.2",
        "event_id": replay["event_id"],
        "source_state_sha256": replay["state_sha256"],
        "safety_sensitive_present": sensitive,
        "safety_content_included": bool(include_sensitive and sensitive),
        "explicit_safety_authorization": bool(explicit_authorization and sensitive),
        "cross_topic_reuse": False,
        "retention_decision": replay["state"].get("safety_retention", {}).get(
            "retention_decision", "not_applicable"
        ),
        "state": copy.deepcopy(replay["state"])
        if include_sensitive
        else (_redact_state(replay["state"]) if sensitive else copy.deepcopy(replay["state"])),
        "messages": _visible_records(
            replay["messages"],
            include_sensitive=include_sensitive,
            sensitive_message_ids=sensitive_message_ids,
        ),
        "revisions": _visible_records(
            replay["revisions"],
            include_sensitive=include_sensitive,
            sensitive_message_ids=sensitive_message_ids,
        ),
        "responses": _visible_records(
            replay["responses"],
            include_sensitive=include_sensitive,
            sensitive_message_ids=sensitive_message_ids,
        ),
        "developer_feedback": _visible_records(
            replay["developer_feedback"],
            include_sensitive=include_sensitive,
            sensitive_message_ids=sensitive_message_ids,
        ),
    }


def write_export(path: Path, export: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(export, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(payload + b"\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def export_ledger(
    ledger: Ledger,
    output: Path,
    *,
    include_sensitive: bool = False,
    explicit_authorization: bool = False,
) -> dict[str, Any]:
    result = build_export(
        ledger,
        include_sensitive=include_sensitive,
        explicit_authorization=explicit_authorization,
    )
    write_export(output, result)
    return result
