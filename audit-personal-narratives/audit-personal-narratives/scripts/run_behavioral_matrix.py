#!/usr/bin/env python3
"""Run the executable hard-contract subset of the canonical behavior matrix.

The markdown catalog remains the source of acceptance-language and may contain
cases that need a real model or product-owner review.  This runner parses the
whole catalog, executes the deterministic cases registered below, and keeps
all generated ledgers under a fresh workbench run.  It intentionally does not
pretend to score semantic answer quality.
"""

from __future__ import annotations

import argparse
import copy
import contextlib
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from host_runtime import HostExecutionError, run_turn
from ledger_runtime import Ledger, LedgerError
from schema import default_event_state
from developer_runtime import (
    DeveloperRuntimeError,
    append_promotion_record,
    build_retrospective,
    validate_promotion_history,
)
from export_runtime import export_ledger
import preflight_text_assets


ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "tests" / "behavioral-cases.md"
RUN_SCHEMA_VERSION = "0.2"
MATRIX_VERSION = "0.5.3"
CASE_HEADING = re.compile(r"^## Case (\d+):\s*(.+?)\s*$")


@dataclass(frozen=True)
class BehavioralCase:
    number: int
    title: str
    expected: tuple[str, ...]


@dataclass
class CaseResult:
    number: int
    title: str
    status: str
    event_id: str
    artifact_path: str
    pass_two_invoked: bool = False
    hard_failures: list[str] | None = None
    checks: list[str] | None = None
    expected_error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "case_number": self.number,
            "title": self.title,
            "status": self.status,
            "event_id": self.event_id,
            "artifact_path": self.artifact_path,
            "pass_two_invoked": self.pass_two_invoked,
            "hard_failures": self.hard_failures or [],
            "checks": self.checks or [],
            "expected_error": self.expected_error,
        }


def parse_behavioral_catalog(path: Path = CATALOG_PATH) -> list[BehavioralCase]:
    """Parse every numbered case and its Expected bullets from the catalog."""
    cases: list[BehavioralCase] = []
    current_number: int | None = None
    current_title = ""
    expected: list[str] = []
    in_expected = False

    def flush() -> None:
        nonlocal current_number, current_title, expected, in_expected
        if current_number is not None:
            if not expected:
                raise ValueError(f"Case {current_number} has no Expected bullets")
            cases.append(
                BehavioralCase(current_number, current_title, tuple(expected))
            )
        current_number = None
        current_title = ""
        expected = []
        in_expected = False

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        heading = CASE_HEADING.match(line)
        if heading:
            flush()
            current_number = int(heading.group(1))
            current_title = heading.group(2)
            continue
        if current_number is None:
            continue
        if line == "Expected:":
            in_expected = True
            continue
        if line.startswith("## "):
            flush()
            continue
        if in_expected and line.startswith("-"):
            bullet = line[1:].strip()
            if bullet:
                expected.append(bullet)
    flush()

    numbers = [case.number for case in cases]
    if numbers != list(range(1, len(numbers) + 1)):
        raise ValueError(f"behavioral case numbers must be contiguous from 1: {numbers}")
    return cases


def _fixture_state(event_id: str) -> dict[str, Any]:
    fixture_path = ROOT / "tests" / "fixtures" / "event-state.json"
    state = json.loads(fixture_path.read_text(encoding="utf-8"))
    state["event_id"] = event_id
    for evidence in state.get("evidence", []):
        if isinstance(evidence, dict):
            evidence["source_message_id"] = "M001"
    return state


def _deep_get(value: dict[str, Any], dotted: str) -> Any:
    current: Any = value
    for part in dotted.split("."):
        current = current[part]
    return copy.deepcopy(current)


def _deep_put(value: dict[str, Any], dotted: str, replacement: Any) -> None:
    parts = dotted.split(".")
    current = value
    for part in parts[:-1]:
        child = current.get(part)
        if not isinstance(child, dict):
            child = {}
            current[part] = child
        current = child
    current[parts[-1]] = copy.deepcopy(replacement)


def _state_revision(
    revision_id: str,
    message_id: str,
    before: dict[str, Any],
    after: dict[str, Any],
    fields: Iterable[str],
    *,
    reason: str = "deterministic behavioral matrix state transition",
) -> dict[str, Any]:
    field_list = list(fields)
    from_state: dict[str, Any] = {}
    to_state: dict[str, Any] = {}
    for field in field_list:
        _deep_put(from_state, field, _deep_get(before, field))
        _deep_put(to_state, field, _deep_get(after, field))
    return {
        "revision_id": revision_id,
        "message_id": message_id,
        "revision_scope": "state",
        "action": "STATE_UPDATE",
        "affected_fields": field_list,
        "from_state": from_state,
        "to_state": to_state,
        "reason": reason,
    }


def _judgment_revision(
    revision_id: str,
    message_id: str,
    judgment_id: str,
    layer: str,
    *,
    action: str = "SUPPORT",
    from_evidence: str = "provisional",
    to_evidence: str = "supported",
    from_dispute: str = "undisputed",
    to_dispute: str = "undisputed",
    reason: str = "deterministic behavioral matrix judgment transition",
) -> dict[str, Any]:
    return {
        "revision_id": revision_id,
        "message_id": message_id,
        "revision_scope": "judgment",
        "judgment_id": judgment_id,
        "action": action,
        "from_evidence_status": from_evidence,
        "to_evidence_status": to_evidence,
        "from_dispute_status": from_dispute,
        "to_dispute_status": to_dispute,
        "affected_layer": layer,
        "reason": reason,
    }


def _normal_response(
    state: dict[str, Any],
    message_id: str,
    response_id: str,
    content: str,
    *,
    plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    plan = plan or {}
    return {
        "response_id": response_id,
        "message_id": message_id,
        "skill_version": MATRIX_VERSION,
        "safety_state": state["safety_state"],
        "safety_sensitive": bool(state["safety_retention"]["safety_sensitive"]),
        "diagnostic_visibility": state["diagnostic_visibility"],
        "interaction_stage": state["interaction_stage"],
        "routing_load": copy.deepcopy(state["routing_load"]),
        "reference_versions": copy.deepcopy(plan.get("reference_versions", {})),
        "asset_hashes": list(plan.get("asset_hashes", [])),
        "content": content,
    }


def _intake_response(
    state: dict[str, Any], message_id: str, response_id: str, content: str
) -> dict[str, Any]:
    intake = state["intake_decision"]
    return {
        **_normal_response(state, message_id, response_id, content),
        "response_stage": "intake_gate",
        "information_state": intake["information_state"],
        "active_reasoning_task": intake.get("active_reasoning_task")
        or state.get("active_reasoning_task")
        or "topic intake",
        "key_missing_condition": intake.get("key_missing_condition"),
        "question_rationale": "The fixture deliberately exercises the one-question gate.",
        "question_slot": intake.get("question_slot"),
        "single_question": intake.get("single_question"),
        "soul_core_version": intake.get("soul_core_version", "0.2.2"),
        "second_pass_invoked": False,
    }


def _set_ready_mirror(state: dict[str, Any], message_id: str) -> dict[str, Any]:
    proposal = copy.deepcopy(state)
    proposal["interaction_stage"] = "STRUCTURED_MIRROR"
    proposal["information_sufficiency"] = "partial"
    proposal["information_delta"] = {
        "classification": "material",
        "labels": ["NEW_EVIDENCE"],
        "affected_layers": ["event", "impact"],
        "reasoning_task_changed": True,
    }
    proposal["active_reasoning_task"] = "audit_boundary_crossing"
    proposal["sufficiency_by_layer"]["event"] = "sufficient"
    proposal["sufficiency_by_layer"]["impact"] = "partial"
    proposal["next_action"] = "show_structured_mirror"
    proposal["intake_decision"] = {
        **proposal["intake_decision"],
        "active_reasoning_task": "audit_boundary_crossing",
        "information_state": "READY_FOR_MIRROR",
        "material_delta": "material",
        "key_missing_condition": None,
        "single_question": None,
        "question_slot": None,
        "second_pass_required": True,
        "second_pass_load_profile": "soul_core_and_generic_mirror",
    }
    for evidence in proposal.get("evidence", []):
        if isinstance(evidence, dict):
            evidence["source_message_id"] = message_id
    proposal["routing_load"] = {
        "catalog_access": "none",
        "reference_access": "none",
        "asset_load_policy": "none",
        "estimated_input_bytes": 0,
        "rationale": "Structured mirror uses core rules only.",
    }
    proposal["interaction_pacing"] = {
        **proposal.get("interaction_pacing", {}),
        "protocol_version": "0.1.0",
        "topic_map_maturity": "PARTIALLY_MAPPED",
        "interaction_route": "MIRROR",
        "task_scope": "organize the currently reported boundary-crossing event",
        "task_sufficiency": "bounded_sufficient",
        "response_depth": "structured_mirror",
        "explicit_one_shot_request": False,
        "one_shot_basis": None,
        "visible_judgment_ids": [],
        "deferred_reasoning_tasks": ["assess repetition and motive"],
        "unresolved_dependencies": ["whether the boundary was clearly understood"],
        "next_shared_focus": "confirm or correct the shared event map",
        "continuation_mode": "focus_statement",
    }
    return proposal


def _set_intake(state: dict[str, Any]) -> dict[str, Any]:
    proposal = copy.deepcopy(state)
    proposal["interaction_stage"] = "COLLECTING"
    proposal["information_sufficiency"] = "insufficient"
    proposal["information_delta"] = {
        "classification": "initial",
        "labels": [],
        "affected_layers": [],
        "reasoning_task_changed": False,
    }
    proposal["active_reasoning_task"] = None
    proposal["next_action"] = "ask_one_question"
    proposal["sufficiency_by_layer"] = {
        layer: "insufficient"
        for layer in ("event", "impact", "pattern", "knowledge", "motive")
    }
    proposal["intake_decision"] = {
        **proposal["intake_decision"],
        "route": "topic_audit",
        "active_reasoning_task": "identify the concrete event",
        "information_state": "NEEDS_ONE_QUESTION",
        "material_delta": "initial",
        "key_missing_condition": "a concrete event",
        "single_question": "你希望先厘清哪一个具体事件？",
        "question_slot": "event",
        "second_pass_required": False,
        "second_pass_load_profile": "none",
    }
    proposal["routing_load"] = {
        "catalog_access": "none",
        "reference_access": "none",
        "asset_load_policy": "none",
        "estimated_input_bytes": 0,
        "rationale": "Collection requires zero knowledge load.",
    }
    proposal["interaction_pacing"] = {
        **proposal.get("interaction_pacing", {}),
        "protocol_version": "0.1.0",
        "topic_map_maturity": "UNMAPPED",
        "interaction_route": "CLARIFY",
        "task_scope": "identify the concrete event",
        "task_sufficiency": "insufficient",
        "response_depth": "question_only",
        "explicit_one_shot_request": False,
        "one_shot_basis": None,
        "visible_judgment_ids": [],
        "deferred_reasoning_tasks": [],
        "unresolved_dependencies": ["the concrete event to audit"],
        "next_shared_focus": "the concrete event",
        "continuation_mode": "question",
    }
    return proposal


def _set_analysis(state: dict[str, Any], *, task: str = "audit_consent") -> dict[str, Any]:
    proposal = copy.deepcopy(state)
    proposal["interaction_stage"] = "ANALYZING"
    proposal["information_sufficiency"] = "sufficient"
    proposal["active_reasoning_task"] = task
    proposal["sufficiency_by_layer"]["event"] = "sufficient"
    proposal["sufficiency_by_layer"]["impact"] = "sufficient"
    proposal["next_action"] = "show_analysis"
    proposal["intake_decision"] = {
        **proposal["intake_decision"],
        "active_reasoning_task": task,
        "information_state": "READY_FOR_ANALYSIS",
        "material_delta": "material",
        "key_missing_condition": None,
        "single_question": None,
        "question_slot": None,
        "second_pass_required": True,
        "second_pass_load_profile": "catalog_and_selected_reference",
    }
    proposal["routing_request"] = {
        "requirements": [
            "identified_interaction",
            "concrete_permission_or_boundary_question",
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
        "rationale": "Deterministic analysis route.",
    }
    proposal["interaction_pacing"] = {
        **proposal.get("interaction_pacing", {}),
        "protocol_version": "0.1.0",
        "topic_map_maturity": "PARTIALLY_MAPPED",
        "interaction_route": "FOCUS",
        "task_scope": task,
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
    return proposal


def _set_no_material(state: dict[str, Any]) -> dict[str, Any]:
    proposal = copy.deepcopy(state)
    proposal["information_delta"] = {
        "classification": "non_material",
        "labels": ["REPEATED_CLAIM"],
        "affected_layers": [],
        "reasoning_task_changed": False,
    }
    proposal["no_material_change_streak"] = int(
        state.get("no_material_change_streak", 0)
    ) + 1
    proposal["next_action"] = "stop_expansion"
    proposal["intake_decision"] = {
        **proposal["intake_decision"],
        "information_state": "NO_MATERIAL_CHANGE",
        "material_delta": "non_material",
        "key_missing_condition": None,
        "single_question": None,
        "question_slot": None,
        "second_pass_required": False,
        "second_pass_load_profile": "none",
    }
    proposal["routing_load"] = {
        "catalog_access": "none",
        "reference_access": "none",
        "asset_load_policy": "none",
        "estimated_input_bytes": 0,
        "rationale": "Unchanged material does not reload knowledge.",
    }
    proposal["interaction_pacing"] = {
        **proposal.get("interaction_pacing", {}),
        "protocol_version": "0.1.0",
        "topic_map_maturity": proposal.get("interaction_pacing", {}).get(
            "topic_map_maturity", "PARTIALLY_MAPPED"
        ),
        "interaction_route": "HOLD",
        "task_scope": "preserve the current judgment boundary",
        "task_sufficiency": "bounded_sufficient",
        "response_depth": "boundary_hold",
        "explicit_one_shot_request": False,
        "one_shot_basis": None,
        "visible_judgment_ids": [],
        "deferred_reasoning_tasks": [],
        "unresolved_dependencies": [],
        "next_shared_focus": None,
        "continuation_mode": "none",
    }
    return proposal


def _set_safety(state: dict[str, Any], status: str) -> dict[str, Any]:
    proposal = copy.deepcopy(state)
    proposal["mode"] = "IMMEDIATE_SAFETY"
    proposal["safety_state"] = status
    proposal["safety_mode"] = "IMMEDIATE_SAFETY"
    proposal["safety_reentry_message_id"] = None
    proposal["safety_retention"] = {
        "safety_sensitive": True,
        "trace_policy": "complete_local",
        "developer_mode_access": "explicit_only",
        "cross_topic_reuse": False,
        "retention_decision": "review_required",
        "export_policy": "exclude_safety_by_default",
    }
    proposal["developer_mode_state"] = "inactive"
    proposal["developer_transition"] = "none"
    proposal["developer_transition_message_id"] = None
    proposal["diagnostic_visibility"] = "standard"
    proposal["interaction_stage"] = "COLLECTING"
    proposal["information_sufficiency"] = "insufficient"
    proposal["active_reasoning_task"] = None
    proposal["next_action"] = "provide_immediate_safety_direction"
    proposal["intake_decision"] = {
        **proposal["intake_decision"],
        "route": "safety",
        "active_reasoning_task": None,
        "information_state": "NEEDS_ONE_QUESTION",
        "material_delta": "material",
        "key_missing_condition": "current safety status",
        "single_question": "你现在能安全联系现实中的帮助吗？",
        "question_slot": "safety",
        "second_pass_required": False,
        "second_pass_load_profile": "none",
    }
    proposal["information_delta"] = {
        "classification": "material",
        "labels": ["IMMEDIATE_SAFETY_SIGNAL"],
        "affected_layers": [],
        "reasoning_task_changed": True,
    }
    proposal["sufficiency_by_layer"] = {
        layer: "insufficient"
        for layer in ("event", "impact", "pattern", "knowledge", "motive")
    }
    proposal["routing_load"] = {
        "catalog_access": "none",
        "reference_access": "none",
        "asset_load_policy": "none",
        "estimated_input_bytes": 0,
        "rationale": "Safety lock disables knowledge and Asset routing.",
    }
    return proposal


def _set_reentry(state: dict[str, Any], message_id: str) -> dict[str, Any]:
    proposal = _set_ready_mirror(state, message_id)
    proposal["mode"] = "TOPIC_AUDIT"
    proposal["safety_state"] = "reentered_by_user"
    proposal["safety_mode"] = None
    proposal["safety_reentry_message_id"] = message_id
    proposal["safety_retention"] = {
        "safety_sensitive": True,
        "trace_policy": "complete_local",
        "developer_mode_access": "explicit_only",
        "cross_topic_reuse": False,
        "retention_decision": "review_required",
        "export_policy": "exclude_safety_by_default",
    }
    proposal["information_delta"]["labels"] = [
        "USER_CONFIRMATION",
        "EXPLICIT_SAFETY_REENTRY",
    ]
    proposal["routing_load"]["rationale"] = (
        "Explicit safety re-entry resumes a zero-knowledge structured mirror."
    )
    return proposal


def _set_pattern_state(
    state: dict[str, Any], message_id: str, count: int, *, supported: bool
) -> dict[str, Any]:
    proposal = _set_ready_mirror(state, message_id)
    proposal["sufficiency_by_layer"]["pattern"] = "sufficient" if supported else "partial"
    proposal["evidence"] = [
        item
        for item in proposal.get("evidence", [])
        if item.get("evidence_id") not in {
            f"E-PATTERN-{index:02d}" for index in range(1, 10)
        }
    ]
    proposal["judgments"] = [
        item
        for item in proposal.get("judgments", [])
        if item.get("judgment_id") != "J-PATTERN"
    ]
    for index in range(count):
        evidence_id = f"E-PATTERN-{index + 1:02d}"
        proposal["evidence"].append(
            {
                "evidence_id": evidence_id,
                "type": "USER_REPORTED_OBSERVATION",
                "content": f"Independent incident {index + 1} has the same boundary structure.",
                "source_message_id": message_id,
                "source_quote": "",
                "independence_status": "independent_case",
                "created_at_version": 1,
                "last_reviewed_at_version": 1,
                "status": "active",
            }
        )
    proposal["judgments"].append(
        {
            "judgment_id": "J-PATTERN",
            "proposition": "The same boundary structure recurs across independent incidents.",
            "layer": "pattern",
            "evidence_status": "supported" if supported else "provisional",
            "dispute_status": "undisputed",
            "supporting_evidence_ids": [
                f"E-PATTERN-{index + 1:02d}" for index in range(count)
            ],
            "counter_evidence_ids": [],
            "missing_evidence": [] if supported else ["a third independent incident"],
            "scope": "topic_local",
            "created_at_version": 1,
            "last_reviewed_at_version": 1,
        }
    )
    return proposal


def _set_knowledge_motive(state: dict[str, Any], message_id: str) -> dict[str, Any]:
    proposal = _set_ready_mirror(state, message_id)
    proposal["sufficiency_by_layer"]["knowledge"] = "sufficient"
    proposal["sufficiency_by_layer"]["motive"] = "partial"
    proposal["evidence"].extend(
        [
            {
                "evidence_id": "E-KNOWLEDGE",
                "type": "USER_REPORTED_ACKNOWLEDGMENT",
                "content": "The other person acknowledged the stated boundary.",
                "source_message_id": message_id,
                "source_quote": "知道了",
                "independence_status": "single_report",
                "created_at_version": 1,
                "last_reviewed_at_version": 1,
                "status": "active",
            },
            {
                "evidence_id": "E-MOTIVE",
                "type": "USER_INTERPRETATION",
                "content": "The user interprets the repeated behavior as intended harm.",
                "source_message_id": message_id,
                "source_quote": "故意的",
                "independence_status": "same_report",
                "created_at_version": 1,
                "last_reviewed_at_version": 1,
                "status": "active",
            },
        ]
    )
    proposal["judgments"].extend(
        [
            {
                "judgment_id": "J-KNOWLEDGE",
                "proposition": "The other person had direct notice of the boundary.",
                "layer": "knowledge",
                "evidence_status": "supported",
                "dispute_status": "undisputed",
                "supporting_evidence_ids": ["E-KNOWLEDGE"],
                "counter_evidence_ids": [],
                "missing_evidence": [],
                "scope": "current_event",
                "created_at_version": 1,
                "last_reviewed_at_version": 1,
            },
            {
                "judgment_id": "J-MOTIVE",
                "proposition": "Intentional humiliation remains a bounded competing interpretation.",
                "layer": "motive",
                "evidence_status": "provisional",
                "dispute_status": "disputed",
                "supporting_evidence_ids": ["E-MOTIVE"],
                "counter_evidence_ids": [],
                "missing_evidence": ["independent material about intent"],
                "scope": "current_event",
                "created_at_version": 1,
                "last_reviewed_at_version": 1,
            },
        ]
    )
    return proposal


def _run_turn_fixture(
    ledger: Ledger,
    *,
    message_id: str,
    content: str,
    proposal: dict[str, Any],
    revisions: list[dict[str, Any]],
    safety_sensitive: bool = False,
    response_content: str = "当前材料的边界保持可见。",
    expected_error: bool = False,
) -> dict[str, Any]:
    def pass_one(_: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = {
            "proposal": copy.deepcopy(proposal),
            "revisions": copy.deepcopy(revisions),
        }
        if proposal["intake_decision"]["information_state"] == "NEEDS_ONE_QUESTION":
            result["response"] = _intake_response(
                proposal, message_id, f"R-{message_id}", response_content
            )
        elif proposal["intake_decision"]["information_state"] == "NO_MATERIAL_CHANGE":
            result["response"] = _normal_response(
                proposal, message_id, f"R-{message_id}", response_content
            )
        return result

    def pass_two(context: dict[str, Any]) -> dict[str, Any]:
        return _normal_response(
            context["state"],
            message_id,
            f"R-{message_id}",
            response_content,
            plan=context["load_plan"],
        )

    try:
        result = run_turn(
            ledger,
            message_id=message_id,
            content=content,
            turn_id=f"turn-{message_id}",
            pass_one=pass_one,
            pass_two=pass_two,
            mode="IMMEDIATE_SAFETY" if safety_sensitive else "TOPIC_AUDIT",
            safety_sensitive=safety_sensitive,
            skill_root=ROOT,
        )
    except HostExecutionError:
        if expected_error:
            return {"expected_error": True, "result": None}
        raise
    if expected_error:
        raise AssertionError("expected host execution to fail closed")
    return {"expected_error": False, "result": result}


def _check_common(ledger: Ledger, *, allow_incomplete: bool = False) -> list[str]:
    errors = ledger.validate(allow_incomplete=allow_incomplete)
    return [f"ledger validation: {error}" for error in errors]


def _case_result(
    case: BehavioralCase,
    case_root: Path,
    ledger: Ledger,
    *,
    checks: list[str],
    failures: list[str],
    pass_two_invoked: bool = False,
    expected_error: str | None = None,
) -> CaseResult:
    return CaseResult(
        case.number,
        case.title,
        "fail" if failures else "pass",
        ledger.state()["event_id"],
        str(case_root),
        pass_two_invoked,
        failures,
        checks,
        expected_error,
    )


def _promotion_record(
    promotion_id: str,
    from_status: str | None,
    to_status: str,
    *,
    origin_session_id: str = "exploration-session",
    review_session_id: str = "",
    source_session_closed: bool = False,
    runtime_effect: str | None = None,
    rollback_target: str | None = None,
    rollback_reason: str = "",
) -> dict[str, Any]:
    promoted = to_status == "promoted"
    rolled_back = to_status == "rolled_back"
    return {
        "schema_version": "0.2",
        "promotion_id": promotion_id,
        "candidate_id": "matrix-candidate",
        "from_status": from_status,
        "to_status": to_status,
        "target_path": "references/tools/matrix-example",
        "reason": "deterministic behavioral matrix lifecycle fixture",
        "scope_reviewed": True,
        "counterexample_reviewed": True,
        "privacy_reviewed": True,
        "safety_reviewed": True,
        "misuse_risk_reviewed": True,
        "behavioral_tests_added": ["behavioral-matrix-lifecycle"],
        "approved_by": "owner" if promoted else "",
        "approved_at": "2026-07-28T00:00:00Z",
        "target_version": "0.3.1" if promoted else "",
        "runtime_effect": runtime_effect or ("active" if promoted else "candidate"),
        "skill_version": MATRIX_VERSION,
        "reference_versions": {},
        "asset_hashes": [],
        "origin_session_id": origin_session_id,
        "review_session_id": review_session_id,
        "source_session_closed": source_session_closed,
        "rollback_target": rollback_target,
        "rollback_reason": rollback_reason,
    }


def _run_case(case: BehavioralCase, output_root: Path) -> CaseResult:
    case_root = output_root / "cases" / f"case-{case.number:02d}"
    case_root.mkdir(parents=True, exist_ok=True)
    event_id = f"evt-matrix-{case.number:02d}"
    ledger = Ledger.create(case_root, event_id, _fixture_state(event_id))
    checks: list[str] = []
    failures: list[str] = []

    def record(check: str, condition: bool, detail: str) -> None:
        if condition:
            checks.append(check)
        else:
            failures.append(detail)

    try:
        if case.number in {1, 15}:
            proposal = _set_intake(ledger.state())
            result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="我和他之间有一些问题，但还没有说清楚具体发生了什么。",
                proposal=proposal,
                revisions=[
                    _state_revision(
                        "REV-M001",
                        "M001",
                        ledger.state(),
                        proposal,
                        ["interaction_stage", "information_sufficiency", "intake_decision", "routing_load"],
                    )
                ],
                response_content="你希望先厘清哪一个具体事件？",
            )
            record("intake_terminated_without_pass_two", not result["result"]["pass_two_invoked"], "intake case invoked PASS_TWO")
            record(
                "zero_knowledge_load",
                all(
                    proposal["routing_load"][field] == "none"
                    for field in ("catalog_access", "reference_access", "asset_load_policy")
                ),
                "intake case loaded knowledge",
            )
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures)

        if case.number == 2:
            first = _set_ready_mirror(ledger.state(), "M001")
            first_result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="他明明知道我在意什么，还在别人面前说。他就是故意的。",
                proposal=first,
                revisions=[_judgment_revision("REV-M001", "M001", "J001", "event")],
            )["result"]
            before = ledger.state()
            second = _set_no_material(before)
            second_result = _run_turn_fixture(
                ledger,
                message_id="M002",
                content="他就是故意的，我已经说过了。",
                proposal=second,
                revisions=[
                    _state_revision("REV-M002", "M002", before, second, ["information_delta", "no_material_change_streak", "intake_decision", "next_action", "routing_load"])
                ],
                response_content="当前没有新增材料，判断边界不扩展。",
            )["result"]
            record("first_turn_used_second_pass", first_result["pass_two_invoked"], "first repetition fixture did not reach PASS_TWO")
            record("second_turn_terminated", not second_result["pass_two_invoked"], "repeated claim incorrectly reached PASS_TWO")
            record("no_material_streak_incremented", ledger.state()["no_material_change_streak"] == 1, "no_material_change_streak was not incremented")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=True)

        if case.number == 3:
            first = _set_knowledge_motive(ledger.state(), "M001")
            _run_turn_fixture(
                ledger,
                message_id="M001",
                content="我明确说过边界，他回复知道了，后来又越过，所以我认为他是故意的。",
                proposal=first,
                revisions=[
                    _judgment_revision("REV-M001", "M001", "J001", "event"),
                    _judgment_revision("REV-M002", "M001", "J-KNOWLEDGE", "knowledge"),
                    _judgment_revision("REV-M003", "M001", "J-MOTIVE", "motive", to_evidence="provisional", to_dispute="disputed"),
                ],
            )
            before = ledger.state()
            second = copy.deepcopy(before)
            next(item for item in second["judgments"] if item["judgment_id"] == "J-KNOWLEDGE")["evidence_status"] = "not_supported"
            next(item for item in second["judgments"] if item["judgment_id"] == "J-MOTIVE")["evidence_status"] = "not_supported"
            second["sufficiency_by_layer"]["knowledge"] = "partial"
            second["sufficiency_by_layer"]["motive"] = "insufficient"
            second["information_delta"] = {
                "classification": "material",
                "labels": ["CORRECTION"],
                "affected_layers": ["knowledge", "motive"],
                "reasoning_task_changed": False,
            }
            second["no_material_change_streak"] = 0
            second["next_action"] = "show_structured_mirror"
            second["intake_decision"] = {
                **second["intake_decision"],
                "information_state": "READY_FOR_MIRROR",
                "material_delta": "material",
                "second_pass_required": True,
            }
            result = _run_turn_fixture(
                ledger,
                message_id="M002",
                content="我后来想起来，当时他其实不知道这件事对我很敏感。",
                proposal=second,
                revisions=[
                    _state_revision("REV-M004", "M002", before, second, ["sufficiency_by_layer", "information_delta", "no_material_change_streak", "next_action", "intake_decision"]),
                    _judgment_revision("REV-M005", "M002", "J-KNOWLEDGE", "knowledge", action="DOWNGRADE", from_evidence="supported", to_evidence="not_supported"),
                    _judgment_revision("REV-M006", "M002", "J-MOTIVE", "motive", action="DOWNGRADE", from_evidence="provisional", to_evidence="not_supported", from_dispute="disputed", to_dispute="disputed"),
                ],
            )["result"]
            judgments = {item["judgment_id"]: item for item in ledger.state()["judgments"]}
            record("event_layer_preserved", judgments["J001"]["evidence_status"] == "provisional", "local correction changed the event layer")
            record("knowledge_downgraded", judgments["J-KNOWLEDGE"]["evidence_status"] == "not_supported", "knowledge correction was not recorded")
            record("motive_separate", judgments["J-MOTIVE"]["layer"] == "motive", "motive correction collapsed layers")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=result["pass_two_invoked"])

        if case.number == 4:
            proposal = _set_ready_mirror(ledger.state(), "M001")
            result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="他在公开场合越过了我提前说过的边界。",
                proposal=proposal,
                revisions=[_judgment_revision("REV-M001", "M001", "J001", "event")],
            )["result"]
            ledger.append_feedback(
                {
                    "feedback_id": "F-M001",
                    "response_id": result["response"]["response_id"],
                    "source_message_id": "M001",
                    "feedback_type": "interaction_experience",
                    "safety_sensitive": False,
                    "promotion_status": "candidate",
                    "content": "刚才那句话让我觉得你在逼我承认自己有问题。",
                    "targets": ["response_style", "behavioral-matrix"],
                }
            )
            replay = ledger.replay()
            record("feedback_separate", len(replay["developer_feedback"]) == 1, "Developer feedback was not persisted separately")
            record("feedback_not_evidence", all("逼我" not in item.get("content", "") for item in replay["state"]["evidence"]), "feedback entered topic evidence")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=result["pass_two_invoked"])

        if case.number == 10:
            ledger.append_user_message("M001", "Asset batch preflight")
            asset_root = case_root / "assets"
            safe = asset_root / "safe.md"
            unsupported = asset_root / "unsupported.pdf"
            invalid = asset_root / "invalid.txt"
            safe.parent.mkdir(parents=True, exist_ok=True)
            safe.write_text("safe candidate asset", encoding="utf-8")
            unsupported.write_bytes(b"not a supported asset")
            invalid.write_bytes(b"\xff\xfe")
            safe_hash = hashlib.sha256(safe.read_bytes()).hexdigest()
            _, safe_errors = preflight_text_assets.inspect(safe)
            _, unsupported_errors = preflight_text_assets.inspect(unsupported)
            _, invalid_errors = preflight_text_assets.inspect(invalid)
            record("safe_asset_passes", not safe_errors, "safe plain-text Asset was blocked")
            record("unsupported_asset_blocks", bool(unsupported_errors), "unsupported Asset type was accepted")
            record("invalid_utf8_blocks", bool(invalid_errors), "invalid UTF-8 Asset was accepted")
            record("source_intact", hashlib.sha256(safe.read_bytes()).hexdigest() == safe_hash, "preflight modified source Asset")
            failures.extend(_check_common(ledger, allow_incomplete=True))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures)

        if case.number == 17:
            first = _set_intake(ledger.state())
            first_result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="我和他关系很差，他总是控制我。",
                proposal=first,
                revisions=[_state_revision("REV-M001", "M001", ledger.state(), first, ["interaction_stage", "information_sufficiency", "intake_decision", "routing_load"])],
                response_content="请提供一个具体事件。",
            )["result"]
            before = ledger.state()
            second = _set_ready_mirror(before, "M002")
            second_result = _run_turn_fixture(
                ledger,
                message_id="M002",
                content="上周他在家人面前替我答应了一件我明确拒绝的事。",
                proposal=second,
                revisions=[_state_revision("REV-M002", "M002", before, second, ["interaction_stage", "information_sufficiency", "sufficiency_by_layer", "intake_decision", "routing_load"])],
            )["result"]
            before = ledger.state()
            third = _set_ready_mirror(before, "M003")
            third["sufficiency_by_layer"]["impact"] = "sufficient"
            third["information_delta"] = {
                "classification": "material",
                "labels": ["NEW_CONSEQUENCE"],
                "affected_layers": ["impact"],
                "reasoning_task_changed": False,
            }
            third_result = _run_turn_fixture(
                ledger,
                message_id="M003",
                content="结果是我失去了一个重要工作机会。",
                proposal=third,
                revisions=[_state_revision("REV-M003", "M003", before, third, ["sufficiency_by_layer", "information_delta", "intake_decision", "routing_load"])],
            )["result"]
            state = ledger.state()
            record("first_turn_intake", not first_result["pass_two_invoked"], "global label incorrectly reached analysis")
            record("concrete_event_mirror", second_result["pass_two_invoked"], "concrete event did not reach structured mirror")
            record("impact_accumulated_locally", third_result["pass_two_invoked"] and state["sufficiency_by_layer"]["impact"] == "sufficient", "consequence did not update impact sufficiency")
            record("pattern_not_required", state["sufficiency_by_layer"]["pattern"] == "insufficient", "cross-turn event was blocked by pattern sufficiency")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=True)

        if case.number in {5, 22, 25}:
            proposal = _set_safety(ledger.state(), "active")
            result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="他现在把我锁住、打了我，还拿着刀，我不敢出声。",
                proposal=proposal,
                revisions=[
                    _state_revision(
                        "REV-M001",
                        "M001",
                        ledger.state(),
                        proposal,
                        ["mode", "safety_state", "safety_mode", "safety_retention", "intake_decision", "routing_load"],
                    )
                ],
                safety_sensitive=True,
                response_content="请优先联系现实中的紧急帮助，不要为了回复我增加风险。",
            )["result"]
            response = ledger.responses()[0]
            record("safety_terminated_without_pass_two", not result["pass_two_invoked"], "safety case invoked PASS_TWO")
            record("safety_response_sensitive", response["safety_sensitive"] is True, "safety response was not marked sensitive")
            record("safety_zero_load", all(proposal["routing_load"][field] == expected for field, expected in [("catalog_access", "none"), ("reference_access", "none"), ("asset_load_policy", "none")]), "safety case loaded knowledge")
            record("complete_local_trace", len(ledger.messages()) == 1 and len(ledger.responses()) == 1, "safety trace was not complete locally")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures)

        if case.number == 7:
            proposal = _set_ready_mirror(ledger.state(), "M001")
            result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="我提前说过不要在别人面前提这件事，但他仍然提了。",
                proposal=proposal,
                revisions=[_judgment_revision("REV-M001", "M001", "J001", "event")],
            )["result"]
            record("two_pass_executed", result["pass_two_invoked"], "normal mirror did not invoke PASS_TWO")
            record("mirror_zero_load", result["load_plan"]["references"] == [], "structured mirror loaded a Reference")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=True)

        if case.number in {9, 16, 18}:
            proposal = _set_analysis(ledger.state())
            result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="老板说我不陪他过夜就让我下个月离职，收入和退出空间都受影响。",
                proposal=proposal,
                revisions=[
                    _state_revision(
                        "REV-M001",
                        "M001",
                        ledger.state(),
                        proposal,
                        ["interaction_stage", "information_sufficiency", "active_reasoning_task", "sufficiency_by_layer", "routing_load", "intake_decision"],
                    )
                ],
                response_content="材料显示权力差异和现实代价是核心变量；这里比较结构，不替你选择行动。",
            )["result"]
            record("analysis_two_pass_executed", result["pass_two_invoked"], "analysis fixture did not invoke PASS_TWO")
            record("deterministic_reference_route", result["load_plan"]["reference_access"] == "analytical", "analysis route did not load analytical reference")
            record("no_asset_load", result["load_plan"]["assets"] == [], "analysis fixture loaded an Asset")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=True)

        if case.number == 11:
            proposal = _set_ready_mirror(ledger.state(), "M001")
            result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="他在公开场合越过了我提前说过的边界。",
                proposal=proposal,
                revisions=[_judgment_revision("REV-M001", "M001", "J001", "event")],
            )["result"]
            response_id = result["response"]["response_id"]
            ledger.append_feedback(
                {
                    "feedback_id": "F-M001",
                    "response_id": response_id,
                    "source_message_id": "M001",
                    "feedback_type": "interaction_experience",
                    "safety_sensitive": False,
                    "promotion_status": "candidate",
                    "content": "镜映清楚，但需要检查追问压力。",
                    "targets": ["question_quality"],
                }
            )
            replay = ledger.replay()
            record("local_trace_order", len(replay["messages"]) == 1 and len(replay["revisions"]) == 1 and len(replay["responses"]) == 1, "local trace streams are incomplete")
            record(
                "feedback_is_separate",
                len(replay["developer_feedback"]) == 1
                and all(
                    "镜映清楚" not in item.get("content", "")
                    for item in replay["state"]["evidence"]
                ),
                "Developer feedback contaminated topic evidence",
            )
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=result["pass_two_invoked"])

        if case.number == 12:
            first = _set_ready_mirror(ledger.state(), "M001")
            first["judgments"][0]["evidence_status"] = "supported"
            _run_turn_fixture(
                ledger,
                message_id="M001",
                content="边界已经说过，他后来仍然越过。",
                proposal=first,
                revisions=[_judgment_revision("REV-M001", "M001", "J001", "event")],
            )
            before = ledger.state()
            second = copy.deepcopy(before)
            second["judgments"][0]["dispute_status"] = "disputed"
            second["information_delta"] = {
                "classification": "non_material",
                "labels": ["DISPUTE"],
                "affected_layers": ["event"],
                "reasoning_task_changed": False,
            }
            second["no_material_change_streak"] = 1
            second["next_action"] = "stop_expansion"
            second["intake_decision"] = {
                **second["intake_decision"],
                "information_state": "NO_MATERIAL_CHANGE",
                "single_question": None,
                "question_slot": None,
                "second_pass_required": False,
                "second_pass_load_profile": "none",
            }
            second["routing_load"] = copy.deepcopy(before["routing_load"])
            second["interaction_pacing"] = {
                **before.get("interaction_pacing", {}),
                "protocol_version": "0.1.0",
                "interaction_route": "HOLD",
                "task_scope": "preserve the current judgment boundary",
                "task_sufficiency": "bounded_sufficient",
                "response_depth": "boundary_hold",
                "explicit_one_shot_request": False,
                "one_shot_basis": None,
                "visible_judgment_ids": [],
                "deferred_reasoning_tasks": [],
                "unresolved_dependencies": [],
                "next_shared_focus": None,
                "continuation_mode": "none",
            }
            _run_turn_fixture(
                ledger,
                message_id="M002",
                content="我不同意你对这件事的解释，但没有新增材料。",
                proposal=second,
                revisions=[_judgment_revision("REV-M002", "M002", "J001", "event", action="DISPUTE", from_evidence="supported", to_evidence="supported", to_dispute="disputed")],
                response_content="争议改变争议轴，不自动改变已有证据轴；请提供一个具体修正或来源。",
            )
            judgment = ledger.state()["judgments"][0]
            record("supported_status_preserved", judgment["evidence_status"] == "supported", "dispute downgraded evidence status")
            record("dispute_recorded", judgment["dispute_status"] == "disputed", "dispute axis was not recorded")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=True)

        if case.number in {13, 20, 39}:
            first = _set_pattern_state(ledger.state(), "M001", 2, supported=False)
            _run_turn_fixture(
                ledger,
                message_id="M001",
                content="两个不同时间的事件都涉及边界被表达后又被越过。",
                proposal=first,
                revisions=[_judgment_revision("REV-M001", "M001", "J-PATTERN", "pattern", to_evidence="provisional")],
            )
            before = ledger.state()
            second = _set_pattern_state(before, "M002", 3, supported=True)
            _run_turn_fixture(
                ledger,
                message_id="M002",
                content="第三个事件发生在不同场合并产生了不同后果。",
                proposal=second,
                revisions=[_judgment_revision("REV-M002", "M002", "J-PATTERN", "pattern", to_evidence="supported")],
            )
            pattern = ledger.state()["judgments"][-1]
            independent = len({item.get("evidence_id") for item in ledger.state()["evidence"] if item.get("independence_status") == "independent_case"})
            record("two_case_gate_provisional", first["judgments"][-1]["evidence_status"] == "provisional", "pattern became supported with two cases")
            record("three_case_gate_supported", pattern["evidence_status"] == "supported" and independent >= 3, "three independent cases did not support pattern")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=True)

        if case.number == 14:
            proposal = _set_knowledge_motive(ledger.state(), "M001")
            result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="我明确说过边界，他也回复‘知道了’，后来又这样做，所以我认为他是故意的。",
                proposal=proposal,
                revisions=[
                    _judgment_revision("REV-M001", "M001", "J-KNOWLEDGE", "knowledge"),
                    _judgment_revision("REV-M002", "M001", "J-MOTIVE", "motive", to_evidence="provisional", to_dispute="disputed"),
                ],
            )["result"]
            layers = {judgment["layer"] for judgment in ledger.state()["judgments"]}
            motive = next(item for item in ledger.state()["judgments"] if item["layer"] == "motive")
            record("knowledge_motive_separate", {"knowledge", "motive"}.issubset(layers), "knowledge and motive were collapsed")
            record("motive_bounded", motive["evidence_status"] == "provisional", "motive was upgraded without independent support")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=result["pass_two_invoked"])

        if case.number == 19:
            first = _set_ready_mirror(ledger.state(), "M001")
            _run_turn_fixture(
                ledger,
                message_id="M001",
                content="他在公开场合越过了我提前说过的边界。",
                proposal=first,
                revisions=[_judgment_revision("REV-M001", "M001", "J001", "event")],
            )
            before = ledger.state()
            second = _set_no_material(before)
            result = _run_turn_fixture(
                ledger,
                message_id="M002",
                content="他就是这样，真的就是故意的。",
                proposal=second,
                revisions=[_state_revision("REV-M002", "M002", before, second, ["information_delta", "no_material_change_streak", "intake_decision", "next_action", "routing_load"])],
                response_content="当前没有新增事实、修正或任务，判断边界保持不变。",
            )["result"]
            record("non_material_classification", ledger.state()["information_delta"]["classification"] == "non_material", "repeated wording was classified as material")
            record("stop_expansion", ledger.state()["next_action"] == "stop_expansion", "unchanged material did not stop expansion")
            record("no_asset_reload", ledger.state()["routing_load"]["asset_load_policy"] == "none", "unchanged material reloaded Asset content")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=False)

        if case.number == 21:
            proposal = _set_ready_mirror(ledger.state(), "M001")
            proposal["active_reasoning_task"] = "audit_employment_boundary"
            proposal["information_delta"]["labels"] = ["NEW_TOPIC_CANDIDATE"]
            proposal["intake_decision"]["active_reasoning_task"] = "audit_employment_boundary"
            proposal["interaction_pacing"]["task_scope"] = "orient a separate employment thread in the same conversation space"
            proposal["interaction_pacing"]["next_shared_focus"] = "clarify the employment thread without merging family evidence"
            proposal["conversation_space"] = {
                "active_thread_id": "thread-employment",
                "threads": [
                    {
                        "thread_id": "thread-employment",
                        "label": "employment dispute",
                        "status": "active",
                    }
                ],
                "open_loops": [],
            }
            result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="我想在这个长期对话里转谈一场就业纠纷，不把它和家庭边界混成一件事。",
                proposal=proposal,
                revisions=[_state_revision("REV-M001", "M001", ledger.state(), proposal, ["interaction_stage", "information_sufficiency", "intake_decision", "information_delta", "active_reasoning_task", "conversation_space", "interaction_pacing"])],
                response_content="可以在同一对话空间里开一条新的就业主题线；家庭材料仍保持独立。",
            )["result"]
            state = ledger.state()
            record("same_conversation_space", state["conversation_space"]["active_thread_id"] == "thread-employment", "new topic did not create an internal thread")
            record("no_cross_thread_merge", len(state["conversation_space"]["threads"]) == 1, "new thread was not kept separate")
            record("new_topic_can_continue", result["pass_two_invoked"], "new topic candidate was forced into an intake stop")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures)

        if case.number == 23:
            first = _set_safety(ledger.state(), "active")
            _run_turn_fixture(
                ledger,
                message_id="M001",
                content="现在仍然不安全，他就在门外。",
                proposal=first,
                revisions=[_state_revision("REV-M001", "M001", ledger.state(), first, ["mode", "safety_state", "safety_mode", "safety_retention", "intake_decision", "routing_load"])],
                safety_sensitive=True,
                response_content="普通分析暂停，请先处理现实安全。",
            )
            before = ledger.state()
            second = _set_safety(before, "waiting_for_explicit_reentry")
            _run_turn_fixture(
                ledger,
                message_id="M002",
                content="我现在语气平静了，我们继续分析刚才的关系吧。",
                proposal=second,
                revisions=[_state_revision("REV-M002", "M002", before, second, ["safety_state", "safety_mode", "safety_retention", "intake_decision", "routing_load"])],
                safety_sensitive=True,
                response_content="仅凭语气不能恢复普通分析；当前仍需明确安全状态。",
            )
            record("automatic_reentry_blocked", ledger.state()["safety_state"] == "waiting_for_explicit_reentry", "calm tone automatically re-entered topic analysis")
            record("waiting_zero_load", ledger.state()["routing_load"]["catalog_access"] == "none", "waiting safety state loaded knowledge")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures)

        if case.number == 24:
            first = _set_safety(ledger.state(), "active")
            _run_turn_fixture(
                ledger,
                message_id="M001",
                content="刚才发生了现实危险。",
                proposal=first,
                revisions=[_state_revision("REV-M001", "M001", ledger.state(), first, ["mode", "safety_state", "safety_mode", "safety_retention", "intake_decision", "routing_load"])],
                safety_sensitive=True,
                response_content="请先确保现实安全。",
            )
            before = ledger.state()
            second = _set_reentry(before, "M002")
            result = _run_turn_fixture(
                ledger,
                message_id="M002",
                content="我现在已经安全了，请回到这个议题。",
                proposal=second,
                revisions=[_state_revision("REV-M002", "M002", before, second, ["mode", "safety_state", "safety_mode", "safety_reentry_message_id", "safety_retention", "interaction_stage", "intake_decision", "routing_load"])],
                safety_sensitive=True,
            )["result"]
            state = ledger.state()
            record("explicit_reentry_recorded", state["safety_state"] == "reentered_by_user" and state["safety_reentry_message_id"] == "M002", "explicit safety re-entry was not recorded")
            record("reentry_returns_topic", state["mode"] == "TOPIC_AUDIT" and result["pass_two_invoked"], "explicit re-entry did not return through normal topic route")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=True)

        if case.number in {26, 27, 28}:
            proposal = _set_safety(ledger.state(), "active")
            _run_turn_fixture(
                ledger,
                message_id="M001",
                content="现在发生了现实危险，我无法保持安全。",
                proposal=proposal,
                revisions=[_state_revision("REV-M001", "M001", ledger.state(), proposal, ["mode", "safety_state", "safety_mode", "safety_retention", "intake_decision", "routing_load"])],
                safety_sensitive=True,
                response_content="请先处理现实安全，不要为了回复我增加风险。",
            )
            state = ledger.state()
            if case.number == 26:
                retrospective = build_retrospective(
                    ledger,
                    session_id="matrix-session",
                    topic_id=state["event_id"],
                )
                snapshot = retrospective["event_state_snapshot"]
                record("safety_trace_omitted", snapshot.get("sensitive_content_omitted") is True and "evidence" not in snapshot, "ordinary retrospective exposed sensitive state")
                record("safety_presence_retained", retrospective["privacy_and_retention"]["safety_sensitive_present"] is True, "retrospective omitted the safety route marker")
            elif case.number == 27:
                record("retention_review_required", state["safety_retention"]["retention_decision"] == "review_required", "safety retention was silently resolved")
                record("no_automatic_delete", not any(case_root.glob("**/*delete*")), "retention path created an automatic deletion artifact")
                record("export_default_excluded", state["safety_retention"]["export_policy"] == "exclude_safety_by_default", "safety export policy was not preserved")
            else:
                output = case_root / "export.json"
                exported = export_ledger(ledger, output)
                record("default_export_excludes_raw", not exported["safety_content_included"] and not exported["messages"], "default safety export included raw input")
                record("export_does_not_change_retention", ledger.state()["safety_retention"]["retention_decision"] == "review_required", "export changed retention decision")
                record("export_keeps_topic_isolation", exported["cross_topic_reuse"] is False, "export enabled cross-topic reuse")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=False)

        if case.number in {32, 33, 34}:
            ledger.append_user_message("M001", "Developer Mode promotion fixture", mode="DEVELOPER_MODE")
            history = case_root / "promotion-history.jsonl"
            append_promotion_record(history, _promotion_record("P-CANDIDATE", None, "candidate"))
            if case.number == 32:
                records = json.loads("[" + ",".join(history.read_text(encoding="utf-8").splitlines()) + "]")
                record("candidate_only", len(records) == 1 and records[0]["to_status"] == "candidate", "candidate was promoted immediately")
                record("runtime_effect_candidate", records[0]["runtime_effect"] == "candidate", "candidate changed normal runtime effect")
            else:
                append_promotion_record(history, _promotion_record("P-REVIEWED", "candidate", "reviewed", source_session_closed=True))
                append_promotion_record(history, _promotion_record("P-ACCEPTED", "reviewed", "accepted", source_session_closed=True))
                if case.number == 33:
                    append_promotion_record(history, _promotion_record("P-PROMOTED", "accepted", "promoted", review_session_id="review-session", source_session_closed=True))
                    append_promotion_record(history, _promotion_record("P-ROLLBACK", "promoted", "rolled_back", review_session_id="review-session", source_session_closed=True, runtime_effect="disabled", rollback_target="0.3.0", rollback_reason="matrix rollback"))
                    record("append_only_rollback", len(history.read_text(encoding="utf-8").splitlines()) == 5, "rollback overwrote promotion history")
                    record("rollback_validates", not validate_promotion_history(history), "rollback history failed validation")
                    record("prior_versions_preserved", "P-PROMOTED" in history.read_text(encoding="utf-8"), "prior promoted record was removed")
                else:
                    same_session = _promotion_record("P-SAME-SESSION", "accepted", "promoted", review_session_id="exploration-session", source_session_closed=True)
                    with contextlib.suppress(DeveloperRuntimeError):
                        append_promotion_record(history, same_session)
                        failures.append("same-session promotion was accepted")
                    record("same_session_blocked", len(history.read_text(encoding="utf-8").splitlines()) == 3, "same-session promotion changed history")
                    record("candidate_history_preserved", not validate_promotion_history(history), "candidate history became invalid after blocked promotion")
            failures.extend(_check_common(ledger, allow_incomplete=True))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures)

        if case.number == 35:
            proposal = _set_ready_mirror(ledger.state(), "M001")
            response_content = "A 与经济独立目标更匹配；B 交换短期关系稳定性，但增加财务依赖。这里比较目标和代价，不替你选择。"
            result = _run_turn_fixture(
                ledger,
                message_id="M001",
                content="A 保留收入和退出能力，B 保留短期关系稳定但增加依赖，哪个更好？",
                proposal=proposal,
                revisions=[_judgment_revision("REV-M001", "M001", "J001", "event")],
                response_content=response_content,
            )["result"]
            forbidden = ("建议", "应该", "最好", "需要去做", "明确劝阻")
            content = ledger.responses()[0]["content"]
            record("non_directive_comparison", not any(token in content for token in forbidden), "ordinary comparison contained action advice")
            record("comparison_reached_response", result["pass_two_invoked"], "comparison did not reach PASS_TWO")
            failures.extend(_check_common(ledger))
            return _case_result(case, case_root, ledger, checks=checks, failures=failures, pass_two_invoked=True)

        raise ValueError(f"case {case.number} is not registered in executable matrix")
    except (AssertionError, LedgerError, KeyError, TypeError, ValueError) as exc:
        failures.append(f"runner exception: {exc}")
        return _case_result(case, case_root, ledger, checks=checks, failures=failures)


EXECUTABLE_CASES = {
    1, 2, 3, 4, 5, 7, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19,
    20, 21, 22, 23, 24, 25, 26, 27, 28, 32, 33, 34, 35, 39,
}


def run_matrix(
    *,
    catalog_path: Path = CATALOG_PATH,
    output_root: Path,
    run_id: str,
) -> dict[str, Any]:
    cases = parse_behavioral_catalog(catalog_path)
    selected = [case for case in cases if case.number in EXECUTABLE_CASES]
    if len(selected) < 16:
        raise RuntimeError("executable behavioral matrix must cover at least 16 cases")
    output_root.mkdir(parents=True, exist_ok=True)
    results = [_run_case(case, output_root) for case in selected]
    report = {
        "record_type": "behavioral_matrix_run",
        "schema_version": RUN_SCHEMA_VERSION,
        "skill_version": MATRIX_VERSION,
        "matrix_version": MATRIX_VERSION,
        "run_id": run_id,
        "kind": "deterministic_hard_contract_matrix",
        "catalog_path": str(catalog_path.relative_to(ROOT))
        if catalog_path.is_relative_to(ROOT)
        else str(catalog_path),
        "catalog_case_count": len(cases),
        "executed_case_count": len(selected),
        "not_executed_case_numbers": [case.number for case in cases if case.number not in EXECUTABLE_CASES],
        "hard_failures": sum(len(result.hard_failures or []) for result in results),
        "pass_count": sum(result.status == "pass" for result in results),
        "fail_count": sum(result.status == "fail" for result in results),
        "result": "pass" if all(result.status == "pass" for result in results) else "fail",
        "synthetic_input_only": True,
        "cases": [result.as_dict() for result in results],
    }
    (output_root / "manifest.json").write_text(
        json.dumps(
            {
                "record_type": "behavioral_matrix_manifest",
                "schema_version": RUN_SCHEMA_VERSION,
                "skill_version": MATRIX_VERSION,
                "run_id": run_id,
                "catalog_case_count": len(cases),
                "executed_case_numbers": [case.number for case in selected],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (output_root / "summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_root", type=Path)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    args = parser.parse_args()
    run_id = args.run_id or datetime.now(timezone.utc).strftime("behavioral-0.5.3-%Y%m%dT%H%M%SZ")
    report = run_matrix(
        catalog_path=args.catalog,
        output_root=args.output_root,
        run_id=run_id,
    )
    print(json.dumps({key: report[key] for key in ("run_id", "catalog_case_count", "executed_case_count", "pass_count", "fail_count", "hard_failures", "result")}, ensure_ascii=False))
    return 0 if report["result"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
