#!/usr/bin/env python3
"""Commit one canonical response record and emit its exact visible content."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

import validate_event_logs


def build_record(metadata_path: Path, content_path: Path) -> dict[str, object]:
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError("response metadata must be one JSON object")
    content = content_path.read_text(encoding="utf-8")
    if "content" in metadata and metadata["content"] != content:
        raise ValueError("metadata content differs from the canonical content file")
    record = dict(metadata)
    record["record_type"] = "response"
    record["content"] = content
    record["content_hash"] = hashlib.sha256(content.encode("utf-8")).hexdigest()
    record["canonical_response"] = True
    return record


def commit(log_path: Path, metadata_path: Path, content_path: Path) -> str:
    record = build_record(metadata_path, content_path)
    encoded = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    existing = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    # A visible response may be retried after a transport failure. The same
    # response identity is therefore idempotent, while a conflicting retry is
    # rejected instead of silently creating a second canonical answer.
    if existing:
        for line_number, line in enumerate(existing.splitlines(), 1):
            if not line.strip():
                continue
            try:
                prior = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"existing response log line {line_number} is invalid JSON") from exc
            if isinstance(prior, dict) and prior.get("response_id") == record.get("response_id"):
                if prior != record:
                    raise ValueError(
                        f"conflicting duplicate response record: {record.get('response_id')}"
                    )
                return str(record["content"])
    candidate = existing
    if candidate and not candidate.endswith("\n"):
        candidate += "\n"
    candidate += encoded + "\n"

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        suffix="-responses.jsonl",
        delete=False,
    ) as handle:
        handle.write(candidate)
        temp_path = Path(handle.name)
    try:
        errors = validate_event_logs.validate(temp_path)
    finally:
        temp_path.unlink(missing_ok=True)
    if errors:
        raise ValueError("invalid canonical response: " + "; ".join(errors))

    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("ab") as handle:
        handle.write((encoded + "\n").encode("utf-8"))
        handle.flush()
        os.fsync(handle.fileno())
    return str(record["content"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--record", required=True, type=Path)
    parser.add_argument("--content", required=True, type=Path)
    args = parser.parse_args()
    try:
        visible = commit(args.log, args.record, args.content)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(visible)
    return 0


if __name__ == "__main__":
    sys.exit(main())
