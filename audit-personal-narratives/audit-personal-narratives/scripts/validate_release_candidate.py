#!/usr/bin/env python3
"""Validate the local release candidate for structure and leakage."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import validate_soul_catalog
import validate_tool_catalog
import validate_voice_catalog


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
    if not version or f"版本：`{version}`" not in skill:
        errors.append("VERSION and SKILL.md do not agree")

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
    errors.extend(validate_tool_catalog.validate())
    errors.extend(validate_voice_catalog.validate())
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
    tool_asset_path = ROOT / "assets" / "catalogs" / "tool-assets.yaml"
    try:
        tool_assets = json.loads(tool_asset_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"invalid derived tool asset catalog: {exc}")
    else:
        if tool_assets.get("source_count") != 82:
            errors.append("derived tool catalog must account for 82 source articles")
        if tool_assets.get("portable_tool_units") != 80:
            errors.append("derived tool catalog must contain 80 portable tool units")
        if tool_assets.get("raw_content_included") is not False:
            errors.append("raw tool article content must be excluded")
        permissions = tool_assets.get("permissions", {})
        if permissions.get("supply_soul_rules") is not False:
            errors.append("curated tool articles must not supply Soul rules")
        if permissions.get("supply_language_style") is not False:
            errors.append("curated tool articles must not supply language style")

    voice_catalog_path = ROOT / "references" / "voice" / "catalog.yaml"
    try:
        voice_catalog = json.loads(voice_catalog_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"invalid derived voice catalog: {exc}")
    else:
        if voice_catalog.get("raw_content_included") is not False:
            errors.append("derived voice catalog must exclude raw article content")
        if voice_catalog.get("source_identity_fields_included") is not False:
            errors.append("derived voice catalog must exclude source identity fields")
        voice_permissions = voice_catalog.get("permissions", {})
        if voice_permissions.get("supply_language_style") is not True:
            errors.append("derived voice catalog must supply language style")
        if voice_permissions.get("allow_author_imitation") is not False:
            errors.append("derived voice catalog must forbid author imitation")
        if voice_permissions.get("allow_signature_phrase_reuse") is not False:
            errors.append("derived voice catalog must forbid signature phrase reuse")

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
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    print(f"OK {version} release candidate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
