#!/usr/bin/env python3
"""Compare captured user-visible text with a committed canonical response."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import sys
from pathlib import Path
from typing import Any


def select_response(path: Path, response_id: str | None) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            value = json.loads(line)
            if isinstance(value, dict) and value.get("record_type") == "response":
                records.append(value)
    if response_id is not None:
        records = [item for item in records if item.get("response_id") == response_id]
    if not records:
        raise ValueError("canonical response not found")
    if response_id is not None and len(records) != 1:
        raise ValueError("response_id is not unique")
    return records[-1]


def validate(path: Path, visible_path: Path, response_id: str | None = None) -> list[str]:
    try:
        record = select_response(path, response_id)
        visible = visible_path.read_text(encoding="utf-8")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return [str(exc)]
    canonical = record.get("content")
    if not isinstance(canonical, str):
        return ["canonical content is not a string"]
    expected_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    errors: list[str] = []
    if record.get("canonical_response") is not True:
        errors.append("canonical_response is not true")
    if record.get("content_hash") != expected_hash:
        errors.append("canonical content_hash does not match")
    if visible != canonical:
        diff = "".join(
            difflib.unified_diff(
                canonical.splitlines(keepends=True),
                visible.splitlines(keepends=True),
                fromfile="canonical",
                tofile="visible",
                n=2,
            )
        )
        errors.append("visible response differs from canonical response")
        if diff:
            errors.append(diff)
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("responses", type=Path)
    parser.add_argument("visible", type=Path)
    parser.add_argument("--response-id")
    args = parser.parse_args()
    errors = validate(args.responses, args.visible, args.response_id)
    if errors:
        print("FAIL")
        for error in errors:
            print(error)
        return 1
    print("OK exact visible response match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
