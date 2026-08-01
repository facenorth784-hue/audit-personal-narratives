#!/usr/bin/env python3
"""Validate the derived top-tier language-feature catalog."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "references" / "voice" / "catalog.yaml"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
EXPECTED_MODES = {
    "premise_reversal",
    "structural_rights_audit",
    "long_horizon_reframe",
    "material_consequence_trace",
    "method_proportionality_audit",
    "encounter_restraint",
}


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: root must be an object")
    return value


def _validate_entry(root: Path, entry: object, label: str, errors: list[str]) -> None:
    if not isinstance(entry, dict):
        errors.append(f"{label} must be an object")
        return
    required = {"id", "version", "kind", "path", "content_hash", "estimated_bytes", "permissions"}
    missing = sorted(required - set(entry))
    if missing:
        errors.append(f"{label} missing fields: {missing}")
        return
    if not isinstance(entry["id"], str) or not entry["id"]:
        errors.append(f"{label}.id must be non-empty")
    if not isinstance(entry["version"], str) or not entry["version"]:
        errors.append(f"{label}.version must be non-empty")
    if not isinstance(entry["path"], str):
        errors.append(f"{label}.path must be a string")
        return
    path = (root / entry["path"]).resolve()
    if root.resolve() not in path.parents and path != root.resolve():
        errors.append(f"{label}.path escapes Skill root")
        return
    if not path.is_file():
        errors.append(f"{label}.path does not exist")
        return
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if entry.get("content_hash") != digest:
        errors.append(f"{label}.content_hash does not match file")
    if not isinstance(entry.get("estimated_bytes"), int) or entry["estimated_bytes"] <= 0:
        errors.append(f"{label}.estimated_bytes must be positive")
    permissions = entry.get("permissions")
    if not isinstance(permissions, dict):
        errors.append(f"{label}.permissions must be an object")
    else:
        if permissions.get("allow_author_imitation") is not False:
            errors.append(f"{label} must forbid author imitation")
        if permissions.get("allow_signature_phrase_reuse") is not False and label == "base_profiles[0]":
            errors.append(f"{label} must forbid signature phrase reuse")
        if permissions.get("allow_source_case_transfer") is not False:
            errors.append(f"{label} must forbid source case transfer")


def validate(path: Path = CATALOG_PATH) -> list[str]:
    errors: list[str] = []
    try:
        catalog = _load(path)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return [str(exc)]
    if catalog.get("schema_version") != "0.1.0":
        errors.append("voice catalog schema_version must be 0.1.0")
    if catalog.get("kind") != "derived_voice_catalog":
        errors.append("voice catalog kind is invalid")
    if catalog.get("raw_content_included") is not False:
        errors.append("voice catalog must exclude raw content")
    if catalog.get("source_identity_fields_included") is not False:
        errors.append("voice catalog must exclude source identity fields")
    permissions = catalog.get("permissions", {})
    if permissions.get("supply_language_style") is not True:
        errors.append("voice catalog must supply language style")
    for field in ("supply_user_case_evidence", "supply_unverified_facts", "allow_author_imitation", "allow_signature_phrase_reuse"):
        if permissions.get(field) is not False:
            errors.append(f"voice catalog permission {field} must be false")
    limits = catalog.get("limits", {})
    if limits.get("base_profiles_per_turn") != 1:
        errors.append("base_profiles_per_turn must equal 1")
    if limits.get("controlled_modes_per_turn") != 1:
        errors.append("controlled_modes_per_turn must equal 1")
    if limits.get("combined_voice_soft_bytes") != 16384:
        errors.append("combined_voice_soft_bytes must equal 16384")

    bases = catalog.get("base_profiles")
    if not isinstance(bases, list) or len(bases) != 1:
        errors.append("voice catalog must contain exactly one base profile")
    else:
        _validate_entry(ROOT, bases[0], "base_profiles[0]", errors)
        if isinstance(bases[0], dict):
            sources = bases[0].get("source_asset_ids")
            if not isinstance(sources, list) or len(sources) != 19:
                errors.append("base profile must account for 19 approved top-tier assets")

    modes = catalog.get("controlled_modes")
    if not isinstance(modes, list) or len(modes) != 1:
        errors.append("voice catalog must contain exactly one controlled-mode bundle")
    else:
        _validate_entry(ROOT, modes[0], "controlled_modes[0]", errors)
        if isinstance(modes[0], dict) and set(modes[0].get("mode_ids", [])) != EXPECTED_MODES:
            errors.append("controlled-mode bundle does not contain the approved mode set")
    return sorted(set(errors))


if __name__ == "__main__":
    errors = validate()
    if errors:
        for error in errors:
            print(f"FAIL {error}")
        raise SystemExit(1)
    print("OK voice catalog")
