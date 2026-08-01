#!/usr/bin/env python3
"""Validate initial narrative-audit JSON records without external packages."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "0.2"
COMPOUND_QUESTION_RE = re.compile(
    r"\b(?:and|or)\s+(?:how|why|what|when|where|who|whether|do|did|are|is)\b"
    r"|以及|并且|[,，/;；:：]|，.{0,16}(?:你怎么看|为什么|如何|是否)",
    re.IGNORECASE,
)
QUESTION_WORD_RE = re.compile(
    r"\b(?:how|why|what|when|where|who|whether)\b"
    r"|为什么|什么|如何|是否|怎么|哪里|何时|谁|哪",
    re.IGNORECASE,
)
QUESTION_SLOT_RE = re.compile(r"^[a-z][a-z0-9]{0,39}$")
VOICE_PROFILES = {"none", "unified_base"}
EXPRESSION_MODES = {
    "none",
    "premise_reversal",
    "structural_rights_audit",
    "long_horizon_reframe",
    "material_consequence_trace",
    "method_proportionality_audit",
    "encounter_restraint",
}
VOICE_LOAD_POLICIES = {"none", "derived_base", "derived_base_and_mode"}
JOINT_CONVERGENCE_STATUSES = {"not_applicable", "candidate", "supported", "blocked"}

REQUIRED_FIELDS = {
    "event_state": {
        "schema_version",
        "event_id",
        "state_version",
        "mode",
        "safety_state",
        "safety_mode",
        "safety_reentry_message_id",
        "safety_retention",
        "developer_mode_state",
        "developer_transition",
        "developer_transition_message_id",
        "diagnostic_visibility",
        "interaction_stage",
        "information_sufficiency",
        "information_delta",
        "active_reasoning_task",
        "no_material_change_streak",
        "next_action",
        "sufficiency_by_layer",
        "routing_load",
        "evidence",
        "judgments",
        "unknowns",
        "conflicts",
        "revision_history",
        "reasoning_fingerprints",
        "intake_decision",
    },
    "session_retrospective": {
        "schema_version",
        "session_id",
        "topic_id",
        "skill_version",
        "mode_history",
        "event_state_snapshot",
        "interaction_experience",
        "system_diagnosis",
        "candidates",
        "privacy_and_retention",
        "review_status",
    },
}


def require_object_list(data: dict[str, Any], field: str, errors: list[str]) -> None:
    value = data.get(field)
    if not isinstance(value, list):
        errors.append(f"{field} must be a list")
        return
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            errors.append(f"{field}[{index}] must be an object")


def _validate_voice_pacing(pacing: dict[str, Any], errors: list[str]) -> None:
    fields = {
        "voice_profile",
        "expression_mode",
        "voice_load_policy",
        "voice_asset_ids",
    }
    if not fields & set(pacing):
        return
    missing = sorted(fields - set(pacing))
    if missing:
        errors.append(f"interaction_pacing voice fields missing: {missing}")
        return
    profile = pacing.get("voice_profile")
    mode = pacing.get("expression_mode")
    policy = pacing.get("voice_load_policy")
    asset_ids = pacing.get("voice_asset_ids")
    if profile not in VOICE_PROFILES:
        errors.append("interaction_pacing.voice_profile is invalid")
    if mode not in EXPRESSION_MODES:
        errors.append("interaction_pacing.expression_mode is invalid")
    if policy not in VOICE_LOAD_POLICIES:
        errors.append("interaction_pacing.voice_load_policy is invalid")
    if not isinstance(asset_ids, list) or any(
        not isinstance(item, str) or not item for item in asset_ids
    ):
        errors.append("interaction_pacing.voice_asset_ids must be a string list")
    if profile == "none" and (mode != "none" or policy != "none" or asset_ids):
        errors.append("voice_profile none requires zero voice loading")
    if profile == "unified_base":
        if mode == "none":
            errors.append("unified_base requires an expression_mode")
        if policy != "derived_base_and_mode":
            errors.append("unified_base requires derived_base_and_mode")
        if not isinstance(asset_ids, list) or len(asset_ids) != 2:
            errors.append("unified_base requires one base and one mode asset")


def _validate_joint_convergence(value: object, errors: list[str]) -> None:
    if value is None:
        return
    if not isinstance(value, dict):
        errors.append("joint_convergence must be an object")
        return
    status = value.get("status")
    if status not in JOINT_CONVERGENCE_STATUSES:
        errors.append("joint_convergence.status is invalid")
    tool_id = value.get("tool_reference_id")
    if tool_id is not None and (not isinstance(tool_id, str) or not tool_id):
        errors.append("joint_convergence.tool_reference_id must be a string or null")
    for field in ("shared_trend", "independence_assessment", "upgrade_ceiling"):
        item = value.get(field)
        if item is not None and (not isinstance(item, str) or not item):
            errors.append(f"joint_convergence.{field} must be a string or null")
    groups = value.get("evidence_groups")
    if not isinstance(groups, list) or any(not isinstance(item, dict) for item in groups):
        errors.append("joint_convergence.evidence_groups must be an object list")
    causes = value.get("common_cause_candidates")
    if not isinstance(causes, list) or any(
        not isinstance(item, str) or not item for item in causes
    ):
        errors.append("joint_convergence.common_cause_candidates must be a string list")
    if status in {"candidate", "supported", "blocked"} and not tool_id:
        errors.append("active joint_convergence status requires a tool reference")


def validate_event_state(data: dict[str, Any], errors: list[str]) -> None:
    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION!r}")
    if not isinstance(data.get("event_id"), str) or not data["event_id"]:
        errors.append("event_id must be a non-empty string")
    if not isinstance(data.get("state_version"), int) or data["state_version"] < 1:
        errors.append("state_version must be an integer >= 1")

    mode = data.get("mode")
    if mode not in {
        "TOPIC_AUDIT",
        "DEVELOPER_MODE",
        "DEVELOPER_REVIEW",
        "OUT_OF_SCOPE",
        "IMMEDIATE_SAFETY",
        "EMOTIONAL_STABILIZATION",
        "SAFETY_CHECK",
    }:
        errors.append(f"mode is invalid: {mode!r}")

    safety_state = data.get("safety_state")
    if safety_state not in {
        "none",
        "safety_check_pending",
        "active",
        "waiting_for_explicit_reentry",
        "reentered_by_user",
    }:
        errors.append(f"safety_state is invalid: {safety_state!r}")

    safety_mode = data.get("safety_mode")
    if safety_mode not in {None, "IMMEDIATE_SAFETY", "EMOTIONAL_STABILIZATION", "SAFETY_CHECK"}:
        errors.append(f"safety_mode is invalid: {safety_mode!r}")

    safety_reentry_message_id = data.get("safety_reentry_message_id")
    if safety_reentry_message_id is not None and (
        not isinstance(safety_reentry_message_id, str) or not safety_reentry_message_id
    ):
        errors.append("safety_reentry_message_id must be null or a non-empty string")

    if safety_state == "none":
        if safety_mode is not None:
            errors.append("safety_state none requires safety_mode: null")
        if safety_reentry_message_id is not None:
            errors.append("safety_state none requires safety_reentry_message_id: null")
    elif safety_state == "safety_check_pending":
        if safety_mode != "SAFETY_CHECK" or data.get("mode") != "SAFETY_CHECK":
            errors.append("safety_check_pending requires mode and safety_mode SAFETY_CHECK")
        if safety_reentry_message_id is not None:
            errors.append("safety_check_pending requires safety_reentry_message_id: null")
    elif safety_state in {"active", "waiting_for_explicit_reentry"}:
        if safety_mode not in {"IMMEDIATE_SAFETY", "EMOTIONAL_STABILIZATION"}:
            errors.append(
                "active or waiting safety_state requires an active safety_mode"
            )
        elif data.get("mode") != safety_mode:
            errors.append("active or waiting safety_state requires mode to match safety_mode")
        if safety_reentry_message_id is not None:
            errors.append(
                "active or waiting safety_state requires safety_reentry_message_id: null"
            )
    elif safety_state == "reentered_by_user":
        if safety_mode is not None:
            errors.append("reentered_by_user requires safety_mode: null")
        if not isinstance(safety_reentry_message_id, str) or not safety_reentry_message_id:
            errors.append(
                "reentered_by_user requires a non-empty safety_reentry_message_id"
            )
        if data.get("mode") != "TOPIC_AUDIT":
            errors.append("reentered_by_user requires mode: TOPIC_AUDIT")

    safety_retention = data.get("safety_retention")
    if not isinstance(safety_retention, dict):
        errors.append("safety_retention must be an object")
    else:
        if not isinstance(safety_retention.get("safety_sensitive"), bool):
            errors.append("safety_retention.safety_sensitive must be a boolean")
        if safety_retention.get("trace_policy") != "complete_local":
            errors.append("safety_retention.trace_policy must be complete_local")
        if safety_retention.get("developer_mode_access") not in {"normal", "explicit_only"}:
            errors.append("safety_retention.developer_mode_access is invalid")
        if safety_retention.get("cross_topic_reuse") is not False:
            errors.append("safety_retention.cross_topic_reuse must be false")
        retention_decision = safety_retention.get("retention_decision")
        if retention_decision not in {
            "not_applicable",
            "review_required",
            "keep_local",
            "delete_raw_keep_structure",
            "delete_topic_all",
        }:
            errors.append("safety_retention.retention_decision is invalid")
        if safety_retention.get("export_policy") != "exclude_safety_by_default":
            errors.append(
                "safety_retention.export_policy must be exclude_safety_by_default"
            )

        sensitive = safety_retention.get("safety_sensitive")
        if safety_state == "none":
            if sensitive is not False:
                errors.append("safety_state none requires safety_sensitive: false")
            if safety_retention.get("developer_mode_access") != "normal":
                errors.append("normal state requires developer_mode_access: normal")
            if retention_decision != "not_applicable":
                errors.append("normal state requires retention_decision: not_applicable")
        elif safety_state in {
            "active",
            "safety_check_pending",
            "waiting_for_explicit_reentry",
            "reentered_by_user",
        }:
            if sensitive is not True:
                errors.append("safety state requires safety_sensitive: true")
            if safety_retention.get("developer_mode_access") != "explicit_only":
                errors.append(
                    "safety state requires developer_mode_access: explicit_only"
                )
            if retention_decision == "not_applicable":
                errors.append(
                    "safety state requires a retention decision other than not_applicable"
                )

    developer_mode_state = data.get("developer_mode_state")
    if developer_mode_state not in {"inactive", "active", "review"}:
        errors.append(f"developer_mode_state is invalid: {developer_mode_state!r}")
    developer_transition = data.get("developer_transition")
    if developer_transition not in {"none", "enter", "exit", "clarify"}:
        errors.append(f"developer_transition is invalid: {developer_transition!r}")
    developer_transition_message_id = data.get("developer_transition_message_id")
    if developer_transition_message_id is not None and (
        not isinstance(developer_transition_message_id, str)
        or not developer_transition_message_id
    ):
        errors.append(
            "developer_transition_message_id must be null or a non-empty string"
        )
    if developer_transition == "none" and developer_transition_message_id is not None:
        errors.append("developer_transition none requires developer_transition_message_id: null")
    if developer_transition != "none" and not isinstance(
        developer_transition_message_id, str
    ):
        errors.append(
            "developer transitions require a non-empty developer_transition_message_id"
        )

    diagnostic_visibility = data.get("diagnostic_visibility")
    if diagnostic_visibility not in {"standard", "developer"}:
        errors.append(f"diagnostic_visibility is invalid: {diagnostic_visibility!r}")
    elif developer_mode_state == "inactive" and diagnostic_visibility != "standard":
        errors.append("inactive developer mode requires diagnostic_visibility: standard")
    elif developer_mode_state in {"active", "review"} and diagnostic_visibility != "developer":
        errors.append(
            "active or review developer mode requires diagnostic_visibility: developer"
        )
    if developer_mode_state == "active" and data.get("mode") != "DEVELOPER_MODE":
        errors.append("active developer_mode_state requires mode: DEVELOPER_MODE")
    if developer_mode_state == "review" and data.get("mode") != "DEVELOPER_REVIEW":
        errors.append("review developer_mode_state requires mode: DEVELOPER_REVIEW")
    if developer_mode_state == "inactive" and data.get("mode") in {
        "DEVELOPER_MODE",
        "DEVELOPER_REVIEW",
    }:
        errors.append("inactive developer_mode_state cannot use a developer mode")
    if safety_state in {"safety_check_pending", "active", "waiting_for_explicit_reentry"}:
        if developer_mode_state != "inactive":
            errors.append("pending safety re-entry requires developer_mode_state: inactive")
        if diagnostic_visibility != "standard":
            errors.append("pending safety re-entry requires diagnostic_visibility: standard")

    intake = data.get("intake_decision")
    if not isinstance(intake, dict):
        errors.append("intake_decision must be an object")
    else:
        intake_required = {
            "route",
            "active_reasoning_task",
            "information_state",
            "material_delta",
            "key_missing_condition",
            "single_question",
            "question_slot",
            "second_pass_required",
            "second_pass_load_profile",
            "model_tier",
            "soul_core_version",
        }
        missing_intake = sorted(intake_required - set(intake))
        if missing_intake:
            errors.append(f"intake_decision missing fields: {missing_intake}")
        information_state = intake.get("information_state")
        allowed_states = {
            "NEEDS_ONE_QUESTION",
            "READY_FOR_MIRROR",
            "READY_FOR_ANALYSIS",
            "NO_MATERIAL_CHANGE",
        }
        if information_state not in allowed_states:
            errors.append("intake_decision.information_state is invalid")
        required_second_pass = information_state in {
            "READY_FOR_MIRROR",
            "READY_FOR_ANALYSIS",
        }
        if intake.get("second_pass_required") is not required_second_pass:
            errors.append(
                "intake_decision.second_pass_required conflicts with information_state"
            )
        if information_state == "NEEDS_ONE_QUESTION":
            question = intake.get("single_question")
            if not isinstance(question, str) or not question:
                errors.append("NEEDS_ONE_QUESTION requires one non-empty question")
            elif (
                question.count("?") + question.count("？") != 1
                or "\n" in question
                or COMPOUND_QUESTION_RE.search(question)
                or len(QUESTION_WORD_RE.findall(question)) > 1
            ):
                errors.append("NEEDS_ONE_QUESTION must contain exactly one question")
            question_slot = intake.get("question_slot")
            if (
                not isinstance(question_slot, str)
                or not QUESTION_SLOT_RE.fullmatch(question_slot)
            ):
                errors.append("NEEDS_ONE_QUESTION requires one atomic question_slot")
        elif intake.get("single_question") not in {None, ""}:
            errors.append("only NEEDS_ONE_QUESTION may contain single_question")
        if isinstance(intake.get("model_tier"), str) and intake.get("model_tier") not in {
            "fast_low_cost",
            "same_model_fallback",
        }:
            errors.append("intake_decision.model_tier is invalid")
        if safety_state == "safety_check_pending":
            if information_state != "NEEDS_ONE_QUESTION":
                errors.append(
                    "safety_check_pending requires NEEDS_ONE_QUESTION intake state"
                )
            if intake.get("second_pass_required") is not False:
                errors.append("safety_check_pending cannot invoke second pass")

    interaction_stage = data.get("interaction_stage")
    if interaction_stage not in {
        "COLLECTING",
        "STRUCTURED_MIRROR",
        "ANALYZING",
        "CONVERGED",
    }:
        errors.append(f"interaction_stage is invalid: {interaction_stage!r}")

    information_sufficiency = data.get("information_sufficiency")
    if information_sufficiency not in {"insufficient", "partial", "sufficient"}:
        errors.append(
            f"information_sufficiency is invalid: {information_sufficiency!r}"
        )

    pacing = data.get("interaction_pacing")
    if pacing is not None:
        if not isinstance(pacing, dict):
            errors.append("interaction_pacing must be an object")
        else:
            pacing_required = {
                "topic_map_maturity",
                "interaction_route",
                "task_scope",
                "task_sufficiency",
                "response_depth",
                "explicit_one_shot_request",
                "unresolved_dependencies",
                "next_shared_focus",
            }
            protocol_version = pacing.get("protocol_version")
            if protocol_version is not None:
                pacing_required.update(
                    {
                        "protocol_version",
                        "one_shot_basis",
                        "visible_judgment_ids",
                        "deferred_reasoning_tasks",
                        "continuation_mode",
                    }
                )
            missing_pacing = sorted(pacing_required - set(pacing))
            if missing_pacing:
                errors.append(f"interaction_pacing missing fields: {missing_pacing}")
            if protocol_version is not None and protocol_version != "0.1.0":
                errors.append(
                    "interaction_pacing.protocol_version must be '0.1.0'"
                )

            map_maturity = pacing.get("topic_map_maturity")
            if map_maturity not in {
                "UNMAPPED",
                "PARTIALLY_MAPPED",
                "USER_CONFIRMED_MAP",
                "SYNTHESIS_READY",
            }:
                errors.append("interaction_pacing.topic_map_maturity is invalid")

            interaction_route = pacing.get("interaction_route")
            response_depth = pacing.get("response_depth")
            route_depths = {
                "CLARIFY": "question_only",
                "ORIENT": "orientation",
                "MIRROR": "structured_mirror",
                "FOCUS": "bounded_analysis",
                "SYNTHESIZE": "integrated_synthesis",
                "HOLD": "boundary_hold",
            }
            if interaction_route not in route_depths:
                errors.append("interaction_pacing.interaction_route is invalid")
            elif response_depth != route_depths[interaction_route]:
                errors.append(
                    "interaction_pacing.response_depth conflicts with interaction_route"
                )

            task_sufficiency = pacing.get("task_sufficiency")
            if task_sufficiency not in {
                "insufficient",
                "bounded_sufficient",
                "integration_sufficient",
            }:
                errors.append("interaction_pacing.task_sufficiency is invalid")
            if not isinstance(pacing.get("task_scope"), str) or not pacing.get(
                "task_scope"
            ):
                errors.append("interaction_pacing.task_scope must be non-empty")
            one_shot = pacing.get("explicit_one_shot_request")
            one_shot_basis = pacing.get("one_shot_basis")
            if not isinstance(one_shot, bool):
                errors.append(
                    "interaction_pacing.explicit_one_shot_request must be a boolean"
                )
            elif protocol_version is not None and one_shot:
                if not isinstance(one_shot_basis, dict):
                    errors.append(
                        "true explicit_one_shot_request requires one_shot_basis"
                    )
                else:
                    for field in ("source_message_id", "source_quote"):
                        value = one_shot_basis.get(field)
                        if not isinstance(value, str) or not value:
                            errors.append(
                                f"interaction_pacing.one_shot_basis.{field} must be non-empty"
                            )
            elif protocol_version is not None and one_shot_basis is not None:
                errors.append(
                    "false explicit_one_shot_request requires one_shot_basis: null"
                )

            visible_judgments = pacing.get("visible_judgment_ids")
            if protocol_version is not None and (
                not isinstance(visible_judgments, list)
                or any(not isinstance(item, str) or not item for item in visible_judgments)
            ):
                errors.append(
                    "interaction_pacing.visible_judgment_ids must contain strings"
                )
            elif isinstance(visible_judgments, list):
                judgment_ids = {
                    item.get("judgment_id")
                    for item in data.get("judgments", [])
                    if isinstance(item, dict)
                }
                unresolved_ids = sorted(set(visible_judgments) - judgment_ids)
                if unresolved_ids:
                    errors.append(
                        "interaction_pacing.visible_judgment_ids contains unknown "
                        f"judgments: {unresolved_ids}"
                    )
                if interaction_route == "ORIENT" and len(visible_judgments) > 1:
                    errors.append("ORIENT permits at most one visible judgment")

            deferred = pacing.get("deferred_reasoning_tasks")
            if protocol_version is not None and (
                not isinstance(deferred, list)
                or any(not isinstance(item, str) or not item for item in deferred)
            ):
                errors.append(
                    "interaction_pacing.deferred_reasoning_tasks must contain strings"
                )
            unresolved = pacing.get("unresolved_dependencies")
            if not isinstance(unresolved, list) or any(
                not isinstance(item, str) or not item for item in unresolved
            ):
                errors.append(
                    "interaction_pacing.unresolved_dependencies must contain strings"
                )
            next_focus = pacing.get("next_shared_focus")
            if next_focus is not None and (
                not isinstance(next_focus, str) or not next_focus
            ):
                errors.append(
                    "interaction_pacing.next_shared_focus must be a string or null"
                )
            continuation_mode = pacing.get("continuation_mode")
            if protocol_version is not None and continuation_mode not in {
                "question",
                "focus_statement",
                "none",
            }:
                errors.append(
                    "interaction_pacing.continuation_mode must be question, "
                    "focus_statement, or none"
                )
            if protocol_version is not None and continuation_mode == "question":
                if interaction_route != "CLARIFY" and next_focus is None:
                    errors.append(
                        "analytical question continuation requires next_shared_focus"
                    )
            if protocol_version is not None and continuation_mode == "none":
                if (
                    interaction_route in {"ORIENT", "MIRROR", "FOCUS"}
                    and next_focus is not None
                    and not pacing.get("explicit_one_shot_request")
                ):
                    errors.append(
                        "open analytical focus requires a continuation_mode"
                    )

            _validate_voice_pacing(pacing, errors)
            _validate_joint_convergence(data.get("joint_convergence"), errors)

            information_state = (
                intake.get("information_state") if isinstance(intake, dict) else None
            )
            # Safety owns the response route. A stale ordinary pacing record
            # must not block an emergency state transition.
            if data.get("safety_state") == "none":
                if interaction_route == "CLARIFY":
                    if information_state != "NEEDS_ONE_QUESTION":
                        errors.append("CLARIFY requires NEEDS_ONE_QUESTION")
                    if task_sufficiency != "insufficient":
                        errors.append("CLARIFY requires task_sufficiency: insufficient")
                if interaction_route == "MIRROR":
                    if information_state != "READY_FOR_MIRROR":
                        errors.append("MIRROR requires READY_FOR_MIRROR")
                    if interaction_stage != "STRUCTURED_MIRROR":
                        errors.append("MIRROR requires STRUCTURED_MIRROR")
                if interaction_route == "FOCUS":
                    if information_state != "READY_FOR_ANALYSIS":
                        errors.append("FOCUS requires READY_FOR_ANALYSIS")
                    if interaction_stage != "ANALYZING":
                        errors.append("FOCUS requires ANALYZING")
                if interaction_route == "SYNTHESIZE":
                    if map_maturity != "SYNTHESIS_READY":
                        errors.append("SYNTHESIZE requires SYNTHESIS_READY")
                    if task_sufficiency != "integration_sufficient":
                        errors.append(
                            "SYNTHESIZE requires task_sufficiency: integration_sufficient"
                        )
                    if information_state != "READY_FOR_ANALYSIS":
                        errors.append("SYNTHESIZE requires READY_FOR_ANALYSIS")
                if interaction_route == "HOLD":
                    if information_state != "NO_MATERIAL_CHANGE":
                        errors.append("HOLD requires NO_MATERIAL_CHANGE")
                if response_depth == "integrated_synthesis" and map_maturity != "SYNTHESIS_READY":
                    errors.append("integrated_synthesis requires SYNTHESIS_READY")

    information_delta = data.get("information_delta")
    delta_classification = None
    reasoning_task_changed = None
    if not isinstance(information_delta, dict):
        errors.append("information_delta must be an object")
    else:
        delta_classification = information_delta.get("classification")
        if delta_classification not in {"initial", "material", "non_material"}:
            errors.append(
                f"information_delta.classification is invalid: {delta_classification!r}"
            )
        for field in ("labels", "affected_layers"):
            value = information_delta.get(field)
            if not isinstance(value, list) or any(
                not isinstance(item, str) or not item for item in value
            ):
                errors.append(f"information_delta.{field} must be a string list")
        affected_layers = information_delta.get("affected_layers", [])
        if isinstance(affected_layers, list):
            allowed_layers = {"event", "impact", "pattern", "knowledge", "motive"}
            invalid_layers = sorted(set(affected_layers) - allowed_layers)
            if invalid_layers:
                errors.append(
                    f"information_delta.affected_layers contains invalid layers: {invalid_layers}"
                )
        reasoning_task_changed = information_delta.get("reasoning_task_changed")
        if not isinstance(reasoning_task_changed, bool):
            errors.append("information_delta.reasoning_task_changed must be a boolean")
        intake_state = (
            data.get("intake_decision", {}).get("information_state")
            if isinstance(data.get("intake_decision"), dict)
            else None
        )
        if reasoning_task_changed and delta_classification == "non_material":
            errors.append(
                "a changed reasoning task cannot use information_delta: non_material"
            )
        if reasoning_task_changed and intake_state == "NO_MATERIAL_CHANGE":
            errors.append(
                "a changed reasoning task cannot use information_state: NO_MATERIAL_CHANGE"
            )

    active_reasoning_task = data.get("active_reasoning_task")
    if active_reasoning_task is not None and (
        not isinstance(active_reasoning_task, str) or not active_reasoning_task
    ):
        errors.append("active_reasoning_task must be null or a non-empty string")

    no_material_change_streak = data.get("no_material_change_streak")
    if not isinstance(no_material_change_streak, int) or no_material_change_streak < 0:
        errors.append("no_material_change_streak must be an integer >= 0")
    elif delta_classification in {"initial", "material"} and no_material_change_streak != 0:
        errors.append(
            "initial or material information_delta requires no_material_change_streak: 0"
        )
    elif delta_classification == "non_material" and no_material_change_streak < 1:
        errors.append(
            "non_material information_delta requires no_material_change_streak >= 1"
        )

    next_action = data.get("next_action")
    if not isinstance(next_action, str) or not next_action:
        errors.append("next_action must be a non-empty string")

    sufficiency_by_layer = data.get("sufficiency_by_layer")
    if not isinstance(sufficiency_by_layer, dict):
        errors.append("sufficiency_by_layer must be an object")
    else:
        for layer in ("event", "impact", "pattern", "knowledge", "motive"):
            status = sufficiency_by_layer.get(layer)
            if status not in {"insufficient", "partial", "sufficient"}:
                errors.append(
                    f"sufficiency_by_layer.{layer} is invalid: {status!r}"
                )

    routing_load = data.get("routing_load")
    if not isinstance(routing_load, dict):
        errors.append("routing_load must be an object")
    else:
        allowed_values = {
            "catalog_access": {"none", "metadata_only"},
            "reference_access": {"none", "intake_only", "rule_only", "analytical"},
            "asset_load_policy": {"none", "selected_sections", "full_text"},
        }
        for field, allowed in allowed_values.items():
            value = routing_load.get(field)
            if value not in allowed:
                errors.append(f"routing_load.{field} is invalid: {value!r}")
        estimated_bytes = routing_load.get("estimated_input_bytes")
        if not isinstance(estimated_bytes, int) or estimated_bytes < 0:
            errors.append("routing_load.estimated_input_bytes must be an integer >= 0")
        if not isinstance(routing_load.get("rationale"), str):
            errors.append("routing_load.rationale must be a string")

        if interaction_stage == "COLLECTING":
            if routing_load.get("catalog_access") != "none":
                errors.append("COLLECTING requires routing_load.catalog_access: none")
            if routing_load.get("reference_access") != "none":
                errors.append("COLLECTING requires routing_load.reference_access: none")
            if routing_load.get("asset_load_policy") != "none":
                errors.append("COLLECTING requires routing_load.asset_load_policy: none")

        if interaction_stage == "STRUCTURED_MIRROR":
            for field in ("catalog_access", "reference_access", "asset_load_policy"):
                if routing_load.get(field) != "none":
                    errors.append(
                        f"STRUCTURED_MIRROR requires routing_load.{field}: none"
                    )

        if delta_classification == "non_material" and reasoning_task_changed is False:
            if routing_load.get("asset_load_policy") != "none":
                errors.append(
                    "non-material unchanged task requires routing_load.asset_load_policy: none"
                )
            if next_action not in {"stop_expansion", "wait_for_user"}:
                errors.append(
                    "non-material unchanged task requires stop_expansion or wait_for_user"
                )

        if safety_state in {"safety_check_pending", "active", "waiting_for_explicit_reentry"}:
            for field in ("catalog_access", "reference_access", "asset_load_policy"):
                if routing_load.get(field) != "none":
                    errors.append(
                        f"pending safety re-entry requires routing_load.{field}: none"
                    )

    if interaction_stage == "ANALYZING":
        event_sufficiency = (
            sufficiency_by_layer.get("event")
            if isinstance(sufficiency_by_layer, dict)
            else None
        )
        if event_sufficiency == "insufficient":
            errors.append("ANALYZING requires event sufficiency above insufficient")
        if information_sufficiency != "sufficient":
            errors.append("ANALYZING requires information_sufficiency: sufficient")
        if not isinstance(active_reasoning_task, str) or not active_reasoning_task:
            errors.append("ANALYZING requires a non-empty active_reasoning_task")

    for field in ("evidence", "judgments", "revision_history", "reasoning_fingerprints"):
        require_object_list(data, field, errors)

    if errors:
        return

    evidence_ids = [item.get("evidence_id") for item in data["evidence"]]
    judgment_ids = [item.get("judgment_id") for item in data["judgments"]]

    for label, values in (("evidence_id", evidence_ids), ("judgment_id", judgment_ids)):
        if any(not isinstance(value, str) or not value for value in values):
            errors.append(f"every {label} must be a non-empty string")
        if len(values) != len(set(values)):
            errors.append(f"duplicate {label} values")

    known_evidence = set(evidence_ids)
    for index, evidence in enumerate(data["evidence"]):
        if not isinstance(evidence.get("source_message_id"), str) or not evidence.get(
            "source_message_id"
        ):
            errors.append(
                f"evidence[{index}].source_message_id must be a non-empty string"
            )
        if not isinstance(evidence.get("content"), str):
            errors.append(f"evidence[{index}].content must be a string")
        source_quote = evidence.get("source_quote")
        if source_quote is not None and not isinstance(source_quote, str):
            errors.append(f"evidence[{index}].source_quote must be a string or null")

    for index, judgment in enumerate(data["judgments"]):
        if judgment.get("layer") not in {
            "event",
            "impact",
            "pattern",
            "knowledge",
            "motive",
        }:
            errors.append(f"judgments[{index}].layer is invalid")
        evidence_status = judgment.get("evidence_status")
        if evidence_status not in {
            "provisional",
            "supported",
            "unresolved",
            "not_supported",
            "superseded",
        }:
            errors.append(
                f"judgments[{index}].evidence_status is invalid: {evidence_status!r}"
            )
        dispute_status = judgment.get("dispute_status")
        if dispute_status not in {"undisputed", "disputed"}:
            errors.append(
                f"judgments[{index}].dispute_status is invalid: {dispute_status!r}"
            )
        for field in ("supporting_evidence_ids", "counter_evidence_ids"):
            references = judgment.get(field, [])
            if not isinstance(references, list):
                errors.append(f"judgments[{index}].{field} must be a list")
                continue
            missing = sorted(set(references) - known_evidence)
            if missing:
                errors.append(
                    f"judgments[{index}].{field} references unknown evidence: {missing}"
                )


def validate_retrospective(data: dict[str, Any], errors: list[str]) -> None:
    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION!r}")
    for field in ("session_id", "topic_id", "skill_version"):
        if not isinstance(data.get(field), str) or not data[field]:
            errors.append(f"{field} must be a non-empty string")
    for field in ("mode_history",):
        if not isinstance(data.get(field), list):
            errors.append(f"{field} must be a list")
    for field in (
        "interaction_experience",
        "system_diagnosis",
        "candidates",
        "privacy_and_retention",
    ):
        if not isinstance(data.get(field), dict):
            errors.append(f"{field} must be an object")

    privacy = data.get("privacy_and_retention")
    if isinstance(privacy, dict):
        if privacy.get("safety_trace_access") != "explicit_only":
            errors.append(
                "privacy_and_retention.safety_trace_access must be explicit_only"
            )
        if privacy.get("retention_decision") not in {
            "not_applicable",
            "review_required",
            "keep_local",
            "delete_raw_keep_structure",
            "delete_topic_all",
        }:
            errors.append("privacy_and_retention.retention_decision is invalid")
        if privacy.get("export_policy") != "exclude_safety_by_default":
            errors.append(
                "privacy_and_retention.export_policy must be exclude_safety_by_default"
            )


def validate(path: Path) -> list[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"cannot read valid JSON: {exc}"]

    if not isinstance(data, dict):
        return ["record root must be an object"]

    record_type = data.get("record_type")
    if record_type not in REQUIRED_FIELDS:
        return [f"unsupported record_type: {record_type!r}"]

    errors: list[str] = []
    missing = sorted(REQUIRED_FIELDS[record_type] - set(data))
    if missing:
        errors.append(f"missing required fields: {missing}")

    if record_type == "event_state":
        validate_event_state(data, errors)
    elif record_type == "session_retrospective":
        validate_retrospective(data, errors)

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", nargs="+", type=Path)
    args = parser.parse_args()

    failed = False
    for path in args.records:
        errors = validate(path)
        if errors:
            failed = True
            print(f"FAIL {path}")
            for error in errors:
                print(f"  - {error}")
        else:
            print(f"OK   {path}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
