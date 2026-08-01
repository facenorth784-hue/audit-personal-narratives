#!/usr/bin/env python3
"""Validate and deterministically query the 0.2.2 Soul Reference catalog."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "references" / "soul" / "catalog.yaml"
REQUIRED_ROUTE_FIELDS = {
    "id", "version", "kind", "tasks", "requirements", "exclusions",
    "dependencies", "estimated_bytes", "asset_permissions", "body",
}
SOUL_IMPRINT_FIELDS = {
    "id", "version", "core_distinction", "preferred_entry",
    "decisive_relation", "boundary", "next_focus",
    "default_expression_mode", "visible_move_budget",
}
VALID_EXPRESSION_MODES = {
    "premise_reversal", "structural_rights_audit", "long_horizon_reframe",
    "material_consequence_trace", "method_proportionality_audit",
    "encounter_restraint",
}


def load_json_yaml(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: root must be an object")
    return value


def load_catalog(path: Path = CATALOG_PATH) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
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
        errors.append("catalog references must be a non-empty list")
    ids = [entry.get("id") for entry in entries if isinstance(entry, dict)]
    if len(ids) != len(set(ids)):
        errors.append("catalog contains duplicate Reference IDs")
    if set(ids) != set(routes):
        errors.append("catalog IDs do not match route IDs")
    limits = catalog.get("limits", {})
    if limits.get("primary_references") != 1:
        errors.append("primary_references must equal 1")
    if limits.get("dependency_references") != 2:
        errors.append("dependency_references must equal 2")
    if limits.get("max_dependency_depth") != 2:
        errors.append("max_dependency_depth must equal 2")

    for ref_id, route in routes.items():
        missing = REQUIRED_ROUTE_FIELDS - set(route)
        if missing:
            errors.append(f"{ref_id}: missing fields {sorted(missing)}")
        if route.get("id") != ref_id:
            errors.append(f"{ref_id}: route ID mismatch")
        for field in ("tasks", "requirements", "exclusions", "dependencies"):
            if not isinstance(route.get(field), list):
                errors.append(f"{ref_id}: {field} must be a list")
        body = route.get("body")
        route_path = route["_path"]
        if not isinstance(body, str) or not (route_path.parent / body).is_file():
            errors.append(f"{ref_id}: body file does not exist")
        if not isinstance(route.get("estimated_bytes"), int) or route.get("estimated_bytes", 0) <= 0:
            errors.append(f"{ref_id}: estimated_bytes must be positive")
        permissions = route.get("asset_permissions", {})
        expected = {"max_articles": 2, "max_sections": 3, "raw_excerpt_soft_bytes": 8192}
        if permissions != expected:
            errors.append(f"{ref_id}: asset permissions differ from 0.2.2 limits")
        imprint = route.get("soul_imprint")
        if not isinstance(imprint, dict):
            errors.append(f"{ref_id}: soul_imprint must be an object")
        else:
            missing_imprint = SOUL_IMPRINT_FIELDS - set(imprint)
            if missing_imprint:
                errors.append(
                    f"{ref_id}: soul_imprint missing fields {sorted(missing_imprint)}"
                )
            if imprint.get("id") != f"imprint.{ref_id}":
                errors.append(f"{ref_id}: soul_imprint ID must be imprint.{ref_id}")
            if imprint.get("default_expression_mode") not in VALID_EXPRESSION_MODES:
                errors.append(f"{ref_id}: soul_imprint default expression mode is invalid")
            if imprint.get("visible_move_budget") != 1:
                errors.append(f"{ref_id}: visible_move_budget must equal 1")
            for field in SOUL_IMPRINT_FIELDS - {"visible_move_budget", "default_expression_mode"}:
                if field in imprint and (
                    not isinstance(imprint[field], str) or not imprint[field].strip()
                ):
                    errors.append(f"{ref_id}: soul_imprint.{field} must be non-empty text")
        for dep in route.get("dependencies", []):
            if dep not in routes:
                errors.append(f"{ref_id}: missing dependency {dep}")

    def walk(ref_id: str, stack: tuple[str, ...]) -> int:
        if ref_id in stack:
            errors.append(f"dependency cycle: {' -> '.join(stack + (ref_id,))}")
            return 99
        depths = [walk(dep, stack + (ref_id,)) for dep in routes[ref_id].get("dependencies", [])]
        return 1 + max(depths, default=0)

    for ref_id in routes:
        if walk(ref_id, ()) > limits.get("max_dependency_depth", 2):
            errors.append(f"{ref_id}: dependency depth exceeds limit")
    return sorted(set(errors))


def select(task: str, requirements: set[str], exclusions: set[str], material: bool) -> dict[str, Any]:
    catalog, routes = load_catalog()
    eligible = []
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
    if not eligible:
        return {"primary": None, "dependencies": [], "reason": "no_qualifying_reference"}
    primary = eligible[0]
    dependencies = list(dict.fromkeys(primary["dependencies"]))
    limits = catalog["limits"]
    if len(dependencies) > limits["dependency_references"]:
        raise ValueError("dependency count exceeds limit")
    total = primary["estimated_bytes"] + sum(routes[item]["estimated_bytes"] for item in dependencies)
    if total > limits["combined_reference_soft_bytes"]:
        raise ValueError("combined Soul Reference soft budget exceeded")
    return {
        "primary": primary["id"],
        "dependencies": dependencies,
        "estimated_bytes": total,
        "reason": "deterministic_exact_match",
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
        print(json.dumps(select(args.task, set(args.requirement), set(args.exclude), args.material), ensure_ascii=False))
    else:
        print("OK Soul Reference catalog")
    return 0


if __name__ == "__main__":
    sys.exit(main())
