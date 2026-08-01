#!/usr/bin/env python3
"""Validate and deterministically query the 0.4.0 tool Reference catalog."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "references" / "tools" / "catalog.yaml"
REQUIRED_ROUTE_FIELDS = {
    "id", "version", "kind", "tasks", "requirements", "exclusions",
    "estimated_bytes", "body",
}
AGGREGATION_PROFILE_FIELDS = {
    "supports_joint_convergence",
    "profile_version",
    "required_checks",
    "output_order",
    "forbidden_upgrades",
}
AGGREGATION_CHECKS = {
    "object_attribution",
    "temporal_structure",
    "mechanism_diversity",
    "common_cause",
    "counterexamples",
}
AGGREGATION_OUTPUT_ORDER = {
    "shared_trend",
    "decisive_grounds",
    "alternatives_that_change_conclusion",
    "upgrade_ceiling",
    "next_focus",
}


def load_json_yaml(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: root must be an object")
    return value


def load_catalog(
    path: Path = CATALOG_PATH,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    catalog = load_json_yaml(path)
    routes: dict[str, dict[str, Any]] = {}
    for entry in catalog.get("references", []):
        route_path = path.parent / entry["path"]
        route = load_json_yaml(route_path)
        route["_path"] = route_path
        routes[route["id"]] = route
    return catalog, routes


def validate(path: Path = CATALOG_PATH) -> list[str]:
    errors: list[str] = []
    try:
        catalog, routes = load_catalog(path)
    except (OSError, KeyError, json.JSONDecodeError, ValueError) as exc:
        return [str(exc)]
    entries = catalog.get("references")
    if not isinstance(entries, list) or not entries:
        errors.append("tool catalog references must be a non-empty list")
    ids = [entry.get("id") for entry in entries if isinstance(entry, dict)]
    if len(ids) != len(set(ids)):
        errors.append("tool catalog contains duplicate IDs")
    if set(ids) != set(routes):
        errors.append("tool catalog IDs do not match route IDs")
    limits = catalog.get("limits", {})
    if limits.get("tool_references_per_turn") != 2:
        errors.append("tool_references_per_turn must equal 2")
    if limits.get("combined_tool_reference_soft_bytes") != 32768:
        errors.append("combined tool Reference soft limit must equal 32768")
    if limits.get("raw_articles_per_turn") != 0:
        errors.append("promoted tool routes must not load raw articles")

    for ref_id, route in routes.items():
        missing = REQUIRED_ROUTE_FIELDS - set(route)
        if missing:
            errors.append(f"{ref_id}: missing fields {sorted(missing)}")
        if route.get("id") != ref_id:
            errors.append(f"{ref_id}: route ID mismatch")
        if route.get("kind") != "tool_reference":
            errors.append(f"{ref_id}: kind must be tool_reference")
        for field in ("tasks", "requirements", "exclusions"):
            if not isinstance(route.get(field), list) or not route.get(field):
                errors.append(f"{ref_id}: {field} must be a non-empty list")
        body = route.get("body")
        route_path = route["_path"]
        body_path = route_path.parent / body if isinstance(body, str) else None
        if body_path is None or not body_path.is_file():
            errors.append(f"{ref_id}: body file does not exist")
        elif body_path.stat().st_size < 3000:
            errors.append(f"{ref_id}: body is too compressed")
        if not isinstance(route.get("estimated_bytes"), int) or route.get("estimated_bytes", 0) <= 0:
            errors.append(f"{ref_id}: estimated_bytes must be positive")
        if ref_id == "evidence-inference":
            profile = route.get("aggregation_profile")
            if not isinstance(profile, dict):
                errors.append("evidence-inference: aggregation_profile must be an object")
            else:
                missing_profile = AGGREGATION_PROFILE_FIELDS - set(profile)
                if missing_profile:
                    errors.append(
                        "evidence-inference: aggregation_profile missing fields "
                        f"{sorted(missing_profile)}"
                    )
                if profile.get("supports_joint_convergence") is not True:
                    errors.append(
                        "evidence-inference: aggregation_profile must support joint convergence"
                    )
                if not isinstance(profile.get("required_checks"), list) or set(
                    profile.get("required_checks", [])
                ) != AGGREGATION_CHECKS:
                    errors.append(
                        "evidence-inference: aggregation_profile required_checks are invalid"
                    )
                if not isinstance(profile.get("output_order"), list) or set(
                    profile.get("output_order", [])
                ) != AGGREGATION_OUTPUT_ORDER:
                    errors.append(
                        "evidence-inference: aggregation_profile output_order is invalid"
                    )
                if not isinstance(profile.get("forbidden_upgrades"), list) or any(
                    not isinstance(item, str) or not item
                    for item in profile.get("forbidden_upgrades", [])
                ):
                    errors.append(
                        "evidence-inference: aggregation_profile forbidden_upgrades must be non-empty strings"
                    )
    return sorted(set(errors))


def select(
    task: str,
    requirements: set[str],
    exclusions: set[str],
    material: bool,
) -> dict[str, Any]:
    catalog, routes = load_catalog()
    eligible: list[dict[str, Any]] = []
    if material:
        for route in routes.values():
            if task not in route["tasks"]:
                continue
            if not set(route["requirements"]).issubset(requirements):
                continue
            if set(route["exclusions"]) & exclusions:
                continue
            eligible.append(route)
    eligible.sort(key=lambda item: (item["estimated_bytes"], len(item["tasks"]), item["id"]))
    selected = eligible[:catalog["limits"]["tool_references_per_turn"]]
    total = sum(item["estimated_bytes"] for item in selected)
    budget = catalog["limits"]["combined_tool_reference_soft_bytes"]
    while selected and total > budget:
        selected.pop()
        total = sum(item["estimated_bytes"] for item in selected)
    return {
        "tools": [item["id"] for item in selected],
        "estimated_bytes": total,
        "reason": "deterministic_exact_match" if selected else "no_qualifying_tool",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    parser.add_argument("--task")
    parser.add_argument("--requirement", action="append", default=[])
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--material", action="store_true")
    args = parser.parse_args()
    errors = validate(args.catalog)
    if errors:
        for error in errors:
            print(f"FAIL {error}")
        return 1
    if args.task:
        print(json.dumps(
            select(args.task, set(args.requirement), set(args.exclude), args.material),
            ensure_ascii=False,
        ))
    else:
        print("OK tool Reference catalog")
    return 0


if __name__ == "__main__":
    sys.exit(main())
