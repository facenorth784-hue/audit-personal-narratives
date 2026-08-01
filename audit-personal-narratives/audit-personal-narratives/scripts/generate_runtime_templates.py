#!/usr/bin/env python3
"""Generate and check workbench runtime templates from the canonical schema."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from schema import (  # noqa: E402
    SCHEMA_VERSION,
    SKILL_VERSION,
    default_event_state,
)


SKILL_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_TEMPLATE_ROOT = Path(__file__).resolve().parents[2] / "workbench" / "runtime"
PACKAGED_TEMPLATE_ROOT = SKILL_ROOT / "assets" / "runtime"
# Development checkouts keep mutable templates in workbench. A clean
# installed Skill has no workbench, so it uses the packaged deterministic
# templates instead.
TEMPLATE_ROOT = (
    REPOSITORY_TEMPLATE_ROOT
    if REPOSITORY_TEMPLATE_ROOT.exists()
    else PACKAGED_TEMPLATE_ROOT
)
STATE_TEMPLATE = TEMPLATE_ROOT / "event-state.template.json"
RESPONSE_TEMPLATE = TEMPLATE_ROOT / "responses.template.jsonl"


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def render_templates() -> dict[Path, str]:
    state = default_event_state()
    response = {
        "record_type": "response",
        "schema_version": SCHEMA_VERSION,
        "event_id": state["event_id"],
        "response_id": "A001",
        "message_id": "M001",
        "turn_id": "turn-M001",
        "state_version": state["state_version"],
        "skill_version": SKILL_VERSION,
        "safety_state": state["safety_state"],
        "safety_sensitive": False,
        "diagnostic_visibility": state["diagnostic_visibility"],
        "interaction_stage": state["interaction_stage"],
        "routing_load": state["routing_load"],
        "reference_versions": {},
        "asset_hashes": [],
        "voice_profile": "none",
        "expression_mode": "none",
        "voice_load_policy": "none",
        "voice_asset_ids": [],
        "voice_asset_hashes": [],
        "voice_versions": {},
        "soul_manifestation": {
            "status": "not_applicable",
            "reference_id": None,
            "imprint_id": None,
            "expression_mode": "none",
            "visible_move_budget": 0,
            "reason": "intake_gate",
        },
        "generation_contract": {
            "mode": "core_only_or_first_pass",
            "placement": "not_applicable",
            "max_visible_moves": 0,
        },
        "joint_convergence": {
            "status": "not_applicable",
            "tool_reference_id": None,
            "profile_version": None,
            "shared_trend": None,
            "evidence_groups": [],
            "independence_assessment": None,
            "common_cause_candidates": [],
            "upgrade_ceiling": None,
            "reason": "first_pass_or_no_load_plan",
        },
        "analysis_contract": {
            "mode": "none",
            "tool_reference_id": None,
        },
        "response_stage": "intake_gate",
        "information_state": state["intake_decision"]["information_state"],
        "active_reasoning_task": "topic intake",
        "key_missing_condition": state["intake_decision"]["key_missing_condition"],
        "question_rationale": "A concrete topic is required before analysis.",
        "question_slot": state["intake_decision"]["question_slot"],
        "single_question": state["intake_decision"]["single_question"],
        "soul_core_version": state["intake_decision"]["soul_core_version"],
        "second_pass_invoked": False,
        "continuation_mode": "question",
        "continuation_target": "focus",
        "continuation_text": state["intake_decision"]["single_question"],
        "content": state["intake_decision"]["single_question"],
    }
    return {
        STATE_TEMPLATE: _json(state),
        RESPONSE_TEMPLATE: json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n",
    }


def check_templates() -> list[str]:
    errors: list[str] = []
    for path, expected in render_templates().items():
        try:
            actual = path.read_text(encoding="utf-8")
        except OSError as exc:
            errors.append(f"{path}: {exc}")
            continue
        if actual != expected:
            errors.append(f"{path}: generated content differs")
    return errors


def write_templates() -> None:
    for path, content in render_templates().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        errors = check_templates()
        if errors:
            for error in errors:
                print(f"FAIL {error}")
            return 1
        print("OK runtime templates")
        return 0
    write_templates()
    print("WROTE runtime templates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
