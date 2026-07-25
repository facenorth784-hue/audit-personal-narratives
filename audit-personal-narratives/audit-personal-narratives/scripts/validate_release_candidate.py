#!/usr/bin/env python3
"""Validate the local 0.2.2 release candidate for structure and leakage."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import validate_soul_catalog


ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".md", ".yaml", ".yml", ".json", ".py"}
FORBIDDEN_SUFFIXES = {".doc", ".docx", ".pdf", ".rtf"}
FORBIDDEN_PATTERNS = {
    r"[A-Za-z]:[\\/]": "local absolute path",
    r"F:[\\/]精品精品文": "source article directory",
    r"C:[\\/]Users[\\/]": "local user directory",
}


def validate() -> list[str]:
    errors: list[str] = []
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    if version != "0.2.2" or "版本：`0.2.2`" not in skill:
        errors.append("VERSION and SKILL.md do not agree on 0.2.2")

    soul_core = ROOT / "references" / "soul-core.md"
    if not 8192 <= soul_core.stat().st_size <= 16384:
        errors.append("Soul Core must remain within the confirmed 8-16 KiB band")
    body_paths = list((ROOT / "references" / "soul").glob("*/body.md"))
    if len(body_paths) != 5:
        errors.append("release must contain exactly five Soul Reference bodies")
    for body in body_paths:
        if body.stat().st_size < 3000:
            errors.append(f"{body.relative_to(ROOT)} is too compressed for a rich Reference")

    errors.extend(validate_soul_catalog.validate())
    asset_path = ROOT / "assets" / "catalogs" / "soul-assets.yaml"
    try:
        assets = json.loads(asset_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"invalid derived asset catalog: {exc}")
    else:
        if len(assets.get("assets", [])) != 19:
            errors.append("derived asset catalog must contain 19 approved assets")
        if assets.get("raw_content_included") is not False:
            errors.append("raw article content must be excluded")
        if assets.get("identity_fields_included") is not False:
            errors.append("source identity fields must be excluded")

    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() in FORBIDDEN_SUFFIXES:
            errors.append(f"forbidden raw document in release: {path.relative_to(ROOT)}")
        if "__pycache__" in path.parts or path.suffix.lower() == ".pyc":
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in {"VERSION"}:
            continue
        text = path.read_text(encoding="utf-8")
        for pattern, label in FORBIDDEN_PATTERNS.items():
            if re.search(pattern, text, flags=re.IGNORECASE):
                errors.append(f"{path.relative_to(ROOT)} contains {label}")
    return sorted(set(errors))


def main() -> int:
    errors = validate()
    if errors:
        for error in errors:
            print(f"FAIL {error}")
        return 1
    print("OK 0.2.2 release candidate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
