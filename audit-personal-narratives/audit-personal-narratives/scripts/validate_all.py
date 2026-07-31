#!/usr/bin/env python3
"""Run every deterministic release/catalog/ledger check from one command."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import validate_release_candidate
import validate_soul_catalog
import validate_tool_catalog
import validate_topic_ledger
import validate_voice_catalog
import generate_runtime_templates


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--allow-incomplete", action="store_true")
    args = parser.parse_args()

    checks = [
        ("release", validate_release_candidate.validate()),
        ("soul-catalog", validate_soul_catalog.validate()),
        ("tool-catalog", validate_tool_catalog.validate()),
        ("voice-catalog", validate_voice_catalog.validate()),
        ("runtime-templates", generate_runtime_templates.check_templates()),
    ]
    if args.ledger:
        checks.append(
            (
                "ledger",
                validate_topic_ledger.validate_ledger(
                    args.ledger, allow_incomplete=args.allow_incomplete
                ),
            )
        )

    errors = 0
    for name, messages in checks:
        if messages:
            errors += len(messages)
            for message in messages:
                print(f"FAIL {name}: {message}")
        else:
            print(f"OK {name}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
