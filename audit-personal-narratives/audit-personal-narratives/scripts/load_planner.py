#!/usr/bin/env python3
"""Build a deterministic, auditable Reference/Asset load plan for PASS_TWO."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Iterable

import validate_soul_catalog
import validate_tool_catalog
from schema import SHA256_RE, SKILL_VERSION
from structured_data import load_mapping


ROOT = Path(__file__).resolve().parents[1]
SOUL_CATALOG = ROOT / "references" / "soul" / "catalog.yaml"
TOOL_CATALOG = ROOT / "references" / "tools" / "catalog.yaml"
SOUL_ASSETS = ROOT / "assets" / "catalogs" / "soul-assets.yaml"
SAFETY_LOCKED = {
    "safety_check_pending",
    "active",
    "waiting_for_explicit_reentry",
}


def _safe_relative(root: Path, candidate: Path) -> Path:
    root = root.expanduser().resolve()
    resolved = candidate.expanduser().resolve(strict=True)
    if os.path.commonpath((str(root), str(resolved))) != str(root):
        raise ValueError(f"path escapes root: {candidate}")
    return resolved


def _read_json(path: Path) -> dict[str, Any]:
    return load_mapping(path)


def _route_matches(
    route: dict[str, Any],
    task: str,
    requirements: set[str],
    exclusions: set[str],
) -> bool:
    return (
        task in route.get("tasks", [])
        and set(route.get("requirements", [])).issubset(requirements)
        and not (set(route.get("exclusions", [])) & exclusions)
    )


def _body_record(
    root: Path,
    route: dict[str, Any],
    *,
    layer: str,
) -> tuple[dict[str, Any], str]:
    route_path = _safe_relative(root, Path(route["_path"]))
    body_path = _safe_relative(root, route_path.parent / route["body"])
    if not body_path.is_file():
        raise ValueError(f"Reference body is not a file: {body_path}")
    content = body_path.read_text(encoding="utf-8")
    content_bytes = content.encode("utf-8")
    return (
        {
            "id": route["id"],
            "version": route["version"],
            "layer": layer,
            "path": str(body_path.relative_to(root)),
            "bytes": len(content_bytes),
            "sha256": hashlib.sha256(content_bytes).hexdigest(),
            "content": content,
        },
        str(body_path.relative_to(root)),
    )


def _asset_records(
    asset_ids: Iterable[str],
    *,
    skill_root: Path,
    asset_policy: str,
) -> tuple[list[dict[str, Any]], list[str]]:
    requested = list(dict.fromkeys(asset_ids))
    if not requested:
        return [], []
    catalogs = []
    for path in (
        skill_root / "assets" / "catalogs" / "soul-assets.yaml",
        skill_root / "assets" / "catalogs" / "tool-assets.yaml",
    ):
        if path.is_file():
            catalog = _read_json(path)
            catalogs.extend(catalog.get("assets", []))
    by_id = {item.get("id"): item for item in catalogs if isinstance(item, dict)}
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for asset_id in requested:
        asset = by_id.get(asset_id)
        if asset is None:
            errors.append(f"unknown Asset ID: {asset_id}")
            continue
        record = {
            "id": asset_id,
            "sha256": asset.get("hash"),
            "sections": list(asset.get("sections", [])),
            "references": list(asset.get("references", [])),
            "load_policy": asset_policy,
            "content_path": asset.get("path"),
            "loaded_bytes": 0,
            "load_status": "metadata_only",
        }
        if not isinstance(record["sha256"], str) or not SHA256_RE.fullmatch(record["sha256"]):
            errors.append(f"Asset {asset_id} has an invalid SHA-256 hash")
        if asset_policy != "none":
            errors.append(
                f"Asset {asset_id} has no published content path; raw Asset loading is unavailable"
            )
        records.append(record)
    return records, errors


def build_load_plan(
    state: dict[str, Any],
    *,
    skill_root: Path = ROOT,
    task: str | None = None,
    requirements: Iterable[str] = (),
    exclusions: Iterable[str] = (),
    asset_ids: Iterable[str] = (),
    asset_policy: str = "none",
) -> dict[str, Any]:
    """Return a plan whose errors must be empty before PASS_TWO may run."""
    skill_root = skill_root.expanduser().resolve()
    intake = state.get("intake_decision", {})
    information_state = intake.get("information_state")
    stage = state.get("interaction_stage")
    safety_state = state.get("safety_state")
    base = {
        "plan_version": SKILL_VERSION,
        "allowed": True,
        "reason": "",
        "interaction_stage": stage,
        "information_state": information_state,
        "safety_state": safety_state,
        "catalog_access": "none",
        "reference_access": "none",
        "asset_load_policy": "none",
        "estimated_input_bytes": 0,
        "references": [],
        "assets": [],
        "reference_versions": {},
        "asset_hashes": [],
        "omitted": [],
        "errors": [],
    }

    if safety_state in SAFETY_LOCKED:
        base["reason"] = "safety_lock_disables_catalog_reference_and_asset_loading"
        base["omitted"].append("all knowledge and Asset content")
        return base
    if information_state == "NEEDS_ONE_QUESTION" or stage == "COLLECTING":
        base["reason"] = "intake_gate_requires_zero_knowledge_load"
        return base
    if information_state == "READY_FOR_MIRROR" or stage == "STRUCTURED_MIRROR":
        base["reason"] = "structured_mirror_uses_core_rules_only"
        return base
    if information_state == "NO_MATERIAL_CHANGE":
        base["reason"] = "unchanged_material_skips_knowledge_reload"
        return base
    if information_state != "READY_FOR_ANALYSIS" or stage != "ANALYZING":
        base["allowed"] = False
        base["reason"] = "analysis_load_requires_READY_FOR_ANALYSIS_and_ANALYZING"
        base["errors"].append(base["reason"])
        return base

    task = task or state.get("active_reasoning_task")
    routing_request = state.get("routing_request", {})
    requirements_set = set(requirements) or set(routing_request.get("requirements", []))
    exclusions_set = set(exclusions) or set(routing_request.get("exclusions", []))
    requested_assets = list(asset_ids) or list(routing_request.get("asset_ids", []))
    if asset_policy == "none":
        asset_policy = routing_request.get("asset_load_policy", "none")
    if not isinstance(task, str) or not task:
        base["allowed"] = False
        base["reason"] = "analysis_route_requires_a_reasoning_task"
        base["errors"].append(base["reason"])
        return base

    soul_errors = validate_soul_catalog.validate(SOUL_CATALOG)
    tool_errors = validate_tool_catalog.validate(TOOL_CATALOG)
    if soul_errors or tool_errors:
        base["allowed"] = False
        base["reason"] = "catalog_validation_failed"
        base["errors"].extend(soul_errors)
        base["errors"].extend(tool_errors)
        return base

    soul_catalog, soul_routes = validate_soul_catalog.load_catalog(SOUL_CATALOG)
    tool_catalog, tool_routes = validate_tool_catalog.load_catalog(TOOL_CATALOG)
    soul_eligible = [
        route
        for route in soul_routes.values()
        if _route_matches(route, task, requirements_set, exclusions_set)
    ]
    soul_eligible.sort(key=lambda item: (item["estimated_bytes"], len(item["tasks"]), item["id"]))
    selected_soul: list[dict[str, Any]] = soul_eligible[:1]
    if selected_soul:
        primary = selected_soul[0]
        for dependency in primary.get("dependencies", []):
            selected_soul.append(soul_routes[dependency])

    tool_eligible = [
        route
        for route in tool_routes.values()
        if _route_matches(route, task, requirements_set, exclusions_set)
    ]
    tool_eligible.sort(key=lambda item: (item["estimated_bytes"], len(item["tasks"]), item["id"]))
    selected_tools = tool_eligible[: tool_catalog["limits"]["tool_references_per_turn"]]

    reference_records: list[dict[str, Any]] = []
    for route in selected_soul:
        try:
            record, _ = _body_record(skill_root / "references" / "soul", route, layer="soul")
        except (KeyError, OSError, ValueError) as exc:
            base["errors"].append(str(exc))
            continue
        reference_records.append(record)
    for route in selected_tools:
        try:
            record, _ = _body_record(skill_root / "references" / "tools", route, layer="tool")
        except (KeyError, OSError, ValueError) as exc:
            base["errors"].append(str(exc))
            continue
        reference_records.append(record)

    soul_bytes = sum(item["bytes"] for item in reference_records if item["layer"] == "soul")
    tool_bytes = sum(item["bytes"] for item in reference_records if item["layer"] == "tool")
    if soul_bytes > soul_catalog["limits"]["combined_reference_soft_bytes"]:
        base["errors"].append("loaded Soul References exceed combined soft byte limit")
    if tool_bytes > tool_catalog["limits"]["combined_tool_reference_soft_bytes"]:
        base["errors"].append("loaded Tool References exceed combined soft byte limit")

    assets, asset_errors = _asset_records(
        requested_assets,
        skill_root=skill_root,
        asset_policy=asset_policy,
    )
    base["errors"].extend(asset_errors)
    base["references"] = reference_records
    base["assets"] = assets
    base["reference_versions"] = {
        item["id"]: item["version"] for item in reference_records
    }
    base["asset_hashes"] = [
        item["sha256"] for item in assets if isinstance(item.get("sha256"), str)
    ]
    base["catalog_access"] = "metadata_only"
    base["reference_access"] = "analytical"
    base["asset_load_policy"] = asset_policy if assets else "none"
    base["estimated_input_bytes"] = sum(item["bytes"] for item in reference_records)
    base["reason"] = "deterministic_exact_match" if reference_records else "no_qualifying_reference"
    if base["errors"]:
        base["allowed"] = False
    return base
