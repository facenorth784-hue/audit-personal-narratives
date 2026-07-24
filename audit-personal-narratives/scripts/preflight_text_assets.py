#!/usr/bin/env python3
"""Preflight a batch of plain-text assets before loading them into context."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


ALLOWED_SUFFIXES = {".md", ".markdown", ".txt"}
SINGLE_FILE_LIMIT = 262_144
BATCH_SOFT_LIMIT = 2_097_152


def inspect(path: Path) -> tuple[dict[str, object], list[str]]:
    errors: list[str] = []
    if not path.is_file():
        return {"path": str(path)}, ["not a regular file"]
    if path.suffix.lower() not in ALLOWED_SUFFIXES:
        errors.append(f"unsupported suffix: {path.suffix or '<none>'}")

    content = path.read_bytes()
    size = len(content)
    if size > SINGLE_FILE_LIMIT:
        errors.append(
            f"file exceeds {SINGLE_FILE_LIMIT} byte single-item limit; process by sections"
        )

    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        errors.append("file is not valid UTF-8 plain text")

    return (
        {
            "path": str(path),
            "bytes": size,
            "sha256": hashlib.sha256(content).hexdigest(),
        },
        errors,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    items: list[dict[str, object]] = []
    problems: list[dict[str, object]] = []
    for path in args.files:
        item, errors = inspect(path)
        items.append(item)
        if errors:
            problems.append({"path": str(path), "errors": errors})

    total_bytes = sum(int(item.get("bytes", 0)) for item in items)
    if total_bytes > BATCH_SOFT_LIMIT:
        problems.append(
            {
                "path": "<batch>",
                "errors": [
                    f"batch exceeds {BATCH_SOFT_LIMIT} byte soft limit; split the batch"
                ],
            }
        )

    result = {
        "status": "BLOCK" if problems else "SAFE",
        "total_bytes": total_bytes,
        "single_file_limit": SINGLE_FILE_LIMIT,
        "batch_soft_limit": BATCH_SOFT_LIMIT,
        "items": items,
        "problems": problems,
    }

    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{result['status']} total_bytes={total_bytes} files={len(items)}")
        for problem in problems:
            for error in problem["errors"]:
                print(f"  {problem['path']}: {error}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

