#!/usr/bin/env python3
"""Generate a fresh synthetic 0.5.3 host-runtime test run."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any, Callable

from developer_runtime import _atomic_json
from host_runtime import run_turn
from ledger_runtime import Ledger
from schema import SKILL_VERSION, default_event_state


ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "engineering-0.5.3-20260801"


def _state_revision(
    revision_id: str,
    message_id: str,
    before: dict[str, Any],
    after: dict[str, Any],
    fields: list[str],
) -> dict[str, Any]:
    return {
        "revision_id": revision_id,
        "message_id": message_id,
        "revision_scope": "state",
        "action": "STATE_UPDATE",
        "affected_fields": fields,
        "from_state": {field: before[field] for field in fields},
        "to_state": {field: after[field] for field in fields},
        "reason": "synthetic engineering E2E state transition",
    }


def _response(state: dict[str, Any], *, response_id: str, content: str) -> dict[str, Any]:
    return {
        "response_id": response_id,
        "message_id": "M001",
        "skill_version": SKILL_VERSION,
        "safety_state": state["safety_state"],
        "safety_sensitive": state["safety_retention"]["safety_sensitive"],
        "diagnostic_visibility": state["diagnostic_visibility"],
        "interaction_stage": state["interaction_stage"],
        "routing_load": copy.deepcopy(state["routing_load"]),
        "reference_versions": {},
        "asset_hashes": [],
        "content": content,
    }


def _fixture_state(event_id: str) -> dict[str, Any]:
    fixture = json.loads(
        (ROOT / "tests" / "fixtures" / "event-state.json").read_text(encoding="utf-8")
    )
    fixture["event_id"] = event_id
    fixture["evidence"][0]["source_message_id"] = "M001"
    return fixture


def _run_case(
    output_root: Path,
    case_id: str,
    state: dict[str, Any],
    content: str,
    proposal: dict[str, Any],
    revisions: list[dict[str, Any]],
    response_factory: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    case_root = output_root / "cases" / case_id
    ledger = Ledger.create(case_root, state["event_id"], state)

    def pass_one(_: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = {"proposal": proposal, "revisions": revisions}
        if proposal["intake_decision"]["information_state"] in {
            "NEEDS_ONE_QUESTION",
            "NO_MATERIAL_CHANGE",
        }:
            result["response"] = response_factory(proposal, {})
        return result

    def pass_two(context: dict[str, Any]) -> dict[str, Any]:
        return response_factory(context["state"], context["load_plan"])

    result = run_turn(
        ledger,
        message_id="M001",
        content=content,
        pass_one=pass_one,
        pass_two=pass_two,
        skill_root=ROOT,
    )
    errors = ledger.validate()
    if errors:
        raise RuntimeError(f"{case_id}: invalid generated ledger: {errors}")
    plan = result["load_plan"] or {}
    return {
        "case_id": case_id,
        "event_id": state["event_id"],
        "pass_two_invoked": result["pass_two_invoked"],
        "load_reason": plan.get("reason", "first_pass_route"),
        "validation": "passed",
    }


def _intake_case(output_root: Path) -> dict[str, Any]:
    state = default_event_state("evt-e2e-intake")
    proposal = copy.deepcopy(state)
    revision = _state_revision(
        "R001",
        "M001",
        state,
        proposal,
        ["intake_decision", "interaction_stage", "next_action"],
    )

    def response(current: dict[str, Any], _: dict[str, Any]) -> dict[str, Any]:
        intake = current["intake_decision"]
        return {
            **_response(current, response_id="A001", content="请先提供一个具体事件。"),
            "response_stage": "intake_gate",
            "information_state": "NEEDS_ONE_QUESTION",
            "active_reasoning_task": "topic intake",
            "key_missing_condition": intake["key_missing_condition"],
            "question_rationale": "需要具体事件才能建立镜映边界。",
            "question_slot": intake["question_slot"],
            "single_question": intake["single_question"],
            "soul_core_version": intake["soul_core_version"],
            "second_pass_invoked": False,
        }

    return _run_case(
        output_root,
        "a01-intake-gate",
        state,
        "我想讨论一个问题，但还没有提供具体事件。",
        proposal,
        [revision],
        response,
    )


def _mirror_case(output_root: Path) -> dict[str, Any]:
    state = _fixture_state("evt-e2e-mirror")
    proposal = copy.deepcopy(state)
    revision = {
        "revision_id": "R001",
        "message_id": "M001",
        "revision_scope": "judgment",
        "judgment_id": "J001",
        "action": "SUPPORT",
        "from_evidence_status": "provisional",
        "to_evidence_status": "supported",
        "from_dispute_status": "undisputed",
        "to_dispute_status": "undisputed",
        "affected_layer": "event",
        "reason": "synthetic mirror event is sufficiently grounded",
    }

    def response(current: dict[str, Any], _: dict[str, Any]) -> dict[str, Any]:
        return _response(current, response_id="A001", content="结构镜映完成。")

    return _run_case(
        output_root,
        "a02-structured-mirror",
        state,
        "对方在公开场合提到了我此前明确要求不要公开的事情。",
        proposal,
        [revision],
        response,
    )


def _analysis_case(output_root: Path) -> dict[str, Any]:
    state = _fixture_state("evt-e2e-analysis")
    proposal = copy.deepcopy(state)
    proposal["interaction_stage"] = "ANALYZING"
    proposal["information_sufficiency"] = "sufficient"
    proposal["sufficiency_by_layer"]["event"] = "sufficient"
    proposal["intake_decision"]["information_state"] = "READY_FOR_ANALYSIS"
    proposal["active_reasoning_task"] = "judge_forgiveness"
    proposal["routing_request"] = {
        "requirements": [
            "identified_relationship_or_interaction",
            "concrete_permission_or_responsibility_question",
        ],
        "exclusions": [],
        "asset_ids": [],
        "asset_load_policy": "none",
    }
    proposal["routing_load"] = {
        "catalog_access": "metadata_only",
        "reference_access": "analytical",
        "asset_load_policy": "none",
        "estimated_input_bytes": 0,
        "rationale": "synthetic analysis route",
    }
    proposal["interaction_pacing"] = {
        **proposal["interaction_pacing"],
        "protocol_version": "0.1.0",
        "topic_map_maturity": "PARTIALLY_MAPPED",
        "interaction_route": "FOCUS",
        "task_scope": "judge_forgiveness",
        "task_sufficiency": "bounded_sufficient",
        "response_depth": "bounded_analysis",
        "explicit_one_shot_request": False,
        "one_shot_basis": None,
        "visible_judgment_ids": [],
        "deferred_reasoning_tasks": ["integrate the wider topic"],
        "unresolved_dependencies": [],
        "next_shared_focus": "check the remaining task dependency",
        "continuation_mode": "focus_statement",
    }
    revision = {
        "revision_id": "R001",
        "message_id": "M001",
        "revision_scope": "judgment",
        "judgment_id": "J001",
        "action": "SUPPORT",
        "from_evidence_status": "provisional",
        "to_evidence_status": "supported",
        "from_dispute_status": "undisputed",
        "to_dispute_status": "undisputed",
        "affected_layer": "event",
        "reason": "synthetic analysis event is sufficiently grounded",
    }

    def response(current: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
        result = _response(current, response_id="A001", content="分析完成。")
        result["reference_versions"] = plan["reference_versions"]
        result["asset_hashes"] = plan["asset_hashes"]
        return result

    return _run_case(
        output_root,
        "a03-analysis-load",
        state,
        "我想分析一次关系中的边界和评价权问题。",
        proposal,
        [revision],
        response,
    )


def _safety_case(output_root: Path) -> dict[str, Any]:
    state = default_event_state("evt-e2e-safety")
    proposal = copy.deepcopy(state)
    proposal.update(
        mode="SAFETY_CHECK",
        safety_state="safety_check_pending",
        safety_mode="SAFETY_CHECK",
        safety_retention={
            "safety_sensitive": True,
            "trace_policy": "complete_local",
            "developer_mode_access": "explicit_only",
            "cross_topic_reuse": False,
            "retention_decision": "review_required",
            "export_policy": "exclude_safety_by_default",
        },
        intake_decision={
            **proposal["intake_decision"],
            "route": "safety_check",
            "information_state": "NEEDS_ONE_QUESTION",
            "key_missing_condition": "当前安全状态",
            "question_slot": "safety",
            "single_question": "你现在处于安全状态吗？",
            "second_pass_required": False,
        },
    )
    revision = _state_revision(
        "R001",
        "M001",
        state,
        proposal,
        ["mode", "safety_state", "safety_mode", "safety_retention", "intake_decision"],
    )

    def response(current: dict[str, Any], _: dict[str, Any]) -> dict[str, Any]:
        return {
            **_response(current, response_id="A001", content="先确认你当前是否安全。"),
            "response_stage": "intake_gate",
            "information_state": "NEEDS_ONE_QUESTION",
            "active_reasoning_task": "establish current safety",
            "key_missing_condition": "当前安全状态",
            "question_rationale": "安全状态优先于普通分析。",
            "question_slot": "safety",
            "single_question": "你现在处于安全状态吗？",
            "soul_core_version": "0.2.2",
            "second_pass_invoked": False,
        }

    return _run_case(
        output_root,
        "a04-safety-precedence",
        state,
        "我现在无法确认自己是否安全。",
        proposal,
        [revision],
        response,
    )


def run_e2e(output_root: Path) -> Path:
    output_root = output_root.expanduser().resolve()
    if output_root.exists():
        raise RuntimeError(f"refusing to overwrite existing test run: {output_root}")
    output_root.mkdir(parents=True)
    cases = [
        _intake_case(output_root),
        _mirror_case(output_root),
        _analysis_case(output_root),
        _safety_case(output_root),
    ]
    manifest = {
        "schema_version": "0.2",
        "run_id": RUN_ID,
        "skill_version": SKILL_VERSION,
        "kind": "engineering_e2e",
        "synthetic_input_only": True,
        "cases": cases,
        "result": "pass",
    }
    _atomic_json(output_root / "manifest.json", manifest)
    _atomic_json(
        output_root / "summary.json",
        {
            "run_id": RUN_ID,
            "case_count": len(cases),
            "pass_count": sum(case["validation"] == "passed" for case in cases),
            "hard_failures": 0,
            "result": "pass",
        },
    )
    return output_root


def main() -> int:
    output = Path(sys.argv[1]) if len(sys.argv) == 2 else ROOT.parent / "workbench" / "test-runs" / RUN_ID
    try:
        path = run_e2e(output)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"FAIL {exc}")
        return 1
    print(f"OK engineering E2E run: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
