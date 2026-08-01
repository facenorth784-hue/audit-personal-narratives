#!/usr/bin/env python3
"""Validate canonical 0.2 JSONL topic-ledger records without external packages."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "0.2"
CURRENT_SKILL_VERSION = "0.5.3"
CAPTURE_MODES = {
    "verbatim_user_input",
    "imported_transcript",
    "developer_synthetic",
    "summary_only",
}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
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

REQUIRED = {
    "user_message": {
        "schema_version",
        "event_id",
        "message_id",
        "mode",
        "safety_sensitive",
        "content",
        "content_hash",
    },
    "revision": {
        "schema_version",
        "event_id",
        "revision_id",
        "message_id",
        "revision_scope",
        "action",
        "reason",
        "state_version",
    },
    "response": {
        "schema_version",
        "event_id",
        "response_id",
        "message_id",
        "state_version",
        "skill_version",
        "safety_state",
        "safety_sensitive",
        "diagnostic_visibility",
        "interaction_stage",
        "routing_load",
        "reference_versions",
        "asset_hashes",
        "content",
    },
    "developer_feedback": {
        "schema_version",
        "event_id",
        "feedback_id",
        "response_id",
        "source_message_id",
        "feedback_type",
        "safety_sensitive",
        "promotion_status",
        "content",
        "targets",
    },
}

IDENTITY_FIELDS = {
    "user_message": "message_id",
    "revision": "revision_id",
    "response": "response_id",
    "developer_feedback": "feedback_id",
}

EXPECTED_BY_FILENAME = {
    "messages": "user_message",
    "revisions": "revision",
    "responses": "response",
    "developer-feedback": "developer_feedback",
}

MODES = {
    "TOPIC_AUDIT",
    "DEVELOPER_MODE",
    "DEVELOPER_REVIEW",
    "OUT_OF_SCOPE",
    "IMMEDIATE_SAFETY",
    "EMOTIONAL_STABILIZATION",
    "SAFETY_CHECK",
}
SAFETY_STATES = {
    "none",
    "active",
    "safety_check_pending",
    "waiting_for_explicit_reentry",
    "reentered_by_user",
}
STAGES = {"COLLECTING", "STRUCTURED_MIRROR", "ANALYZING", "CONVERGED"}
EVIDENCE_STATUSES = {
    "provisional",
    "supported",
    "unresolved",
    "not_supported",
    "superseded",
}
DISPUTE_STATUSES = {"undisputed", "disputed"}
LAYERS = {"event", "impact", "pattern", "knowledge", "motive"}
JUDGMENT_REVISION_ACTIONS = {
    "CREATE",
    "SUPPORT",
    "DISPUTE",
    "DOWNGRADE",
    "RESOLVE",
    "SUPERSEDE",
}
CANDIDATE_STATUSES = {
    "candidate",
    "reviewed",
    "accepted",
    "rejected",
    "promoted",
    "rolled_back",
}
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
CONTINUATION_TARGETS = {
    "focus",
    "evidence",
    "interpretation",
    "constraint",
    "goal",
    "competing_explanation",
}
FRONTSTAGE_PROCESS_PATTERNS = (
    "我认可你的判断",
    "我部分认可",
    "我把判断上调",
    "证据权重上涨",
    "最准确的结论是",
    "这次更准确的结论是",
    "按你提供的材料，可以从几个维度判断",
)
ORDINARY_ACTION_ADVICE_RE = re.compile(
    r"(?:^|[。！？!؟?\n])\s*(?:你应该|你需要(?:去|先|立即)?|建议你|不建议你|最好(?:先|去|做)|明确劝阻)"
)


def _version_at_least(value: object, minimum: tuple[int, int, int]) -> bool:
    if not isinstance(value, str):
        return False
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", value)
    return bool(match) and tuple(int(part) for part in match.groups()) >= minimum


def _expected_type(path: Path) -> str | None:
    stem = path.name.lower()
    for prefix, record_type in EXPECTED_BY_FILENAME.items():
        if stem.startswith(prefix):
            return record_type
    return None


def _is_nonempty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def _validate_routing(
    routing: object,
    line_number: int,
    errors: list[str],
    *,
    stage: object,
    safety_state: object,
) -> None:
    prefix = f"line {line_number}"
    if not isinstance(routing, dict):
        errors.append(f"{prefix}: routing_load must be an object")
        return

    allowed_values = {
        "catalog_access": {"none", "metadata_only"},
        "reference_access": {"none", "intake_only", "rule_only", "analytical"},
        "asset_load_policy": {"none", "selected_sections", "full_text"},
    }
    for field, allowed in allowed_values.items():
        if routing.get(field) not in allowed:
            errors.append(f"{prefix}: invalid routing_load.{field}")
    if not isinstance(routing.get("estimated_input_bytes"), int) or routing.get(
        "estimated_input_bytes", -1
    ) < 0:
        errors.append(f"{prefix}: invalid routing_load.estimated_input_bytes")
    if not isinstance(routing.get("rationale"), str):
        errors.append(f"{prefix}: routing_load.rationale must be a string")

    if stage == "COLLECTING":
        if routing.get("catalog_access") != "none":
            errors.append(f"{prefix}: COLLECTING requires catalog_access none")
        if routing.get("reference_access") != "none":
            errors.append(f"{prefix}: COLLECTING requires reference_access none")
        if routing.get("asset_load_policy") != "none":
            errors.append(f"{prefix}: COLLECTING requires asset_load_policy none")
    if stage == "STRUCTURED_MIRROR":
        for field in ("catalog_access", "reference_access", "asset_load_policy"):
            if routing.get(field) != "none":
                errors.append(f"{prefix}: STRUCTURED_MIRROR requires {field} none")
    if safety_state in {"safety_check_pending", "active", "waiting_for_explicit_reentry"}:
        for field in ("catalog_access", "reference_access", "asset_load_policy"):
            if routing.get(field) != "none":
                    errors.append(f"{prefix}: pending safety requires {field} none")


def _validate_voice_fields(
    record: dict[str, Any],
    prefix: str,
    errors: list[str],
    *,
    require_for_current_version: bool,
) -> None:
    fields = {
        "voice_profile",
        "expression_mode",
        "voice_load_policy",
        "voice_asset_ids",
        "voice_asset_hashes",
        "voice_versions",
    }
    present = fields & set(record)
    if not present and not require_for_current_version:
        return
    missing = sorted(fields - set(record))
    if missing:
        errors.append(f"{prefix}: voice fields missing {missing}")
        return
    profile = record.get("voice_profile")
    mode = record.get("expression_mode")
    policy = record.get("voice_load_policy")
    if profile not in VOICE_PROFILES:
        errors.append(f"{prefix}: invalid voice_profile")
    if mode not in EXPRESSION_MODES:
        errors.append(f"{prefix}: invalid expression_mode")
    if policy not in VOICE_LOAD_POLICIES:
        errors.append(f"{prefix}: invalid voice_load_policy")
    ids = record.get("voice_asset_ids")
    if not isinstance(ids, list) or any(not _is_nonempty_string(value) for value in ids):
        errors.append(f"{prefix}: voice_asset_ids must be a string list")
    hashes = record.get("voice_asset_hashes")
    if not isinstance(hashes, list) or any(
        not isinstance(value, str) or not SHA256_RE.fullmatch(value) for value in hashes
    ):
        errors.append(f"{prefix}: voice_asset_hashes must contain lowercase SHA-256 strings")
    versions = record.get("voice_versions")
    if not isinstance(versions, dict) or any(
        not _is_nonempty_string(key) or not _is_nonempty_string(value)
        for key, value in versions.items()
    ):
        errors.append(f"{prefix}: voice_versions must map string IDs to versions")
    if profile == "none":
        if mode != "none" or policy != "none" or ids or hashes or versions:
            errors.append(f"{prefix}: voice_profile none requires zero voice loading")
    elif profile == "unified_base":
        if mode == "none":
            errors.append(f"{prefix}: unified_base requires an expression_mode")
        if policy != "derived_base_and_mode":
            errors.append(f"{prefix}: unified_base requires derived_base_and_mode")
        if (
            not isinstance(ids, list)
            or not isinstance(hashes, list)
            or not isinstance(versions, dict)
            or len(ids) != 2
            or len(hashes) != 2
            or len(versions) != 2
        ):
            errors.append(f"{prefix}: unified_base requires one base and one mode package")


def _validate_frontstage_language(
    record: dict[str, Any], prefix: str, errors: list[str]
) -> None:
    """Keep model self-evaluation in the ledger, not in ordinary user text."""
    if record.get("safety_state") != "none":
        return
    if record.get("diagnostic_visibility") != "standard":
        return
    if not _version_at_least(record.get("skill_version"), (0, 5, 1)):
        return
    content = record.get("content")
    if not isinstance(content, str):
        return
    for phrase in FRONTSTAGE_PROCESS_PATTERNS:
        if phrase in content:
            errors.append(
                f"{prefix}: ordinary frontstage text exposes backstage evaluation phrase {phrase!r}"
            )
    if record.get("response_stage") != "intake_gate" and ORDINARY_ACTION_ADVICE_RE.search(content):
        errors.append(
            f"{prefix}: ordinary frontstage text contains direct action advice"
        )


def _validate_soul_manifestation(
    record: dict[str, Any], prefix: str, errors: list[str]
) -> None:
    manifestation = record.get("soul_manifestation")
    if manifestation is None:
        return
    if not isinstance(manifestation, dict):
        errors.append(f"{prefix}: soul_manifestation must be an object")
        return
    status = manifestation.get("status")
    if status not in {"not_applicable", "planned", "present", "deferred"}:
        errors.append(f"{prefix}: invalid soul_manifestation.status")
    reference_id = manifestation.get("reference_id")
    imprint_id = manifestation.get("imprint_id")
    if reference_id is not None and not _is_nonempty_string(reference_id):
        errors.append(f"{prefix}: soul_manifestation.reference_id must be a string or null")
    if imprint_id is not None and not _is_nonempty_string(imprint_id):
        errors.append(f"{prefix}: soul_manifestation.imprint_id must be a string or null")
    mode = manifestation.get("expression_mode")
    if mode not in EXPRESSION_MODES:
        errors.append(f"{prefix}: soul_manifestation.expression_mode is invalid")
    budget = manifestation.get("visible_move_budget")
    if not isinstance(budget, int) or budget not in {0, 1}:
        errors.append(f"{prefix}: soul_manifestation.visible_move_budget must be 0 or 1")
    if status == "not_applicable" and (reference_id is not None or budget != 0):
        errors.append(
            f"{prefix}: not_applicable Soul manifestation requires no reference and zero budget"
        )
    if status in {"planned", "present"} and (
        not reference_id or not imprint_id or budget != 1
    ):
        errors.append(
            f"{prefix}: planned/present Soul manifestation requires a reference, imprint, and one-move budget"
        )


def _validate_joint_convergence(
    record: dict[str, Any], prefix: str, errors: list[str]
) -> None:
    value = record.get("joint_convergence")
    if value is None:
        return
    if not isinstance(value, dict):
        errors.append(f"{prefix}: joint_convergence must be an object")
        return
    status = value.get("status")
    if status not in {"not_applicable", "candidate", "supported", "blocked"}:
        errors.append(f"{prefix}: invalid joint_convergence.status")
    tool_id = value.get("tool_reference_id")
    if tool_id is not None and not _is_nonempty_string(tool_id):
        errors.append(f"{prefix}: joint_convergence.tool_reference_id must be a string or null")
    profile_version = value.get("profile_version")
    if profile_version is not None and not _is_nonempty_string(profile_version):
        errors.append(f"{prefix}: joint_convergence.profile_version must be a string or null")
    for field in ("shared_trend", "independence_assessment", "upgrade_ceiling"):
        item = value.get(field)
        if item is not None and not _is_nonempty_string(item):
            errors.append(f"{prefix}: joint_convergence.{field} must be a string or null")
    groups = value.get("evidence_groups")
    if not isinstance(groups, list) or any(not isinstance(item, dict) for item in groups):
        errors.append(f"{prefix}: joint_convergence.evidence_groups must be an object list")
    causes = value.get("common_cause_candidates")
    if not isinstance(causes, list) or any(
        not _is_nonempty_string(item) for item in causes
    ):
        errors.append(
            f"{prefix}: joint_convergence.common_cause_candidates must be a string list"
        )
    if status in {"candidate", "supported", "blocked"} and not tool_id:
        errors.append(
            f"{prefix}: active joint_convergence status requires a tool reference"
        )


def _validate_analysis_contract(
    record: dict[str, Any], prefix: str, errors: list[str]
) -> None:
    value = record.get("analysis_contract")
    if value is None:
        return
    if not isinstance(value, dict):
        errors.append(f"{prefix}: analysis_contract must be an object")
        return
    mode = value.get("mode")
    if mode not in {"none", "joint_convergence_first"}:
        errors.append(f"{prefix}: analysis_contract.mode is invalid")
    tool_id = value.get("tool_reference_id")
    if tool_id is not None and not _is_nonempty_string(tool_id):
        errors.append(f"{prefix}: analysis_contract.tool_reference_id must be a string or null")
    for field in ("required_checks", "output_order", "forbidden_upgrades"):
        if field in value and (
            not isinstance(value[field], list)
            or any(not _is_nonempty_string(item) for item in value[field])
        ):
            errors.append(f"{prefix}: analysis_contract.{field} must be a string list")
    if mode == "joint_convergence_first" and tool_id != "evidence-inference":
        errors.append(
            f"{prefix}: joint_convergence_first requires evidence-inference"
        )


def validate_record(
    record: dict[str, Any],
    line_number: int,
    errors: list[str],
    *,
    expected_type: str | None,
    seen_ids: set[str],
) -> None:
    prefix = f"line {line_number}"
    record_type = record.get("record_type")
    if record_type not in REQUIRED:
        errors.append(f"{prefix}: unsupported record_type {record_type!r}")
        return
    if expected_type is not None and record_type != expected_type:
        errors.append(
            f"{prefix}: {record_type!r} is not allowed in a {expected_type!r} log"
        )

    missing = sorted(REQUIRED[record_type] - set(record))
    if missing:
        errors.append(f"{prefix}: missing fields {missing}")

    if record.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"{prefix}: schema_version must be {SCHEMA_VERSION!r}")
    if not _is_nonempty_string(record.get("event_id")):
        errors.append(f"{prefix}: event_id must be a non-empty string")

    identity = record.get(IDENTITY_FIELDS[record_type])
    if not _is_nonempty_string(identity):
        errors.append(f"{prefix}: invalid record identity")
    elif identity in seen_ids:
        errors.append(f"{prefix}: duplicate record identity {identity}")
    else:
        seen_ids.add(identity)

    if record_type == "user_message":
        mode = record.get("mode")
        if mode not in MODES:
            errors.append(f"{prefix}: invalid user-message mode")
        if not isinstance(record.get("safety_sensitive"), bool):
            errors.append(f"{prefix}: safety_sensitive must be a boolean")
        elif mode in {"IMMEDIATE_SAFETY", "EMOTIONAL_STABILIZATION"} and not record.get(
            "safety_sensitive"
        ):
            errors.append(f"{prefix}: safety-mode input must be safety_sensitive")
        content = record.get("content")
        if not isinstance(content, str):
            errors.append(f"{prefix}: content must be a string")
        else:
            expected_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
            if record.get("content_hash") != expected_hash:
                errors.append(f"{prefix}: content_hash does not match exact UTF-8 content")
        # Historical ledgers predate provenance fields. New records must state
        # whether the stored text is the user's exact input or a derived import.
        if "capture_mode" in record and not _version_at_least(
            record.get("skill_version"), (0, 5, 1)
        ):
            errors.append(f"{prefix}: capture provenance requires Skill 0.5.3 or later")
        if _version_at_least(record.get("skill_version"), (0, 5, 1)):
            if not _is_nonempty_string(record.get("turn_id")):
                errors.append(f"{prefix}: current user message requires turn_id")
            if record.get("capture_mode") not in CAPTURE_MODES:
                errors.append(f"{prefix}: invalid capture_mode")
            if record.get("capture_mode") == "imported_transcript" and not _is_nonempty_string(
                record.get("source_artifact_id")
            ):
                errors.append(
                    f"{prefix}: imported_transcript requires source_artifact_id"
                )
            if record.get("capture_mode") == "summary_only":
                if not _is_nonempty_string(record.get("source_artifact_id")):
                    errors.append(
                        f"{prefix}: summary_only requires source_artifact_id pointing to the original material"
                    )

    elif record_type == "revision":
        if not isinstance(record.get("state_version"), int) or record.get(
            "state_version", 0
        ) < 1:
            errors.append(f"{prefix}: state_version must be an integer >= 1")
        if not _is_nonempty_string(record.get("message_id")):
            errors.append(f"{prefix}: message_id must be a non-empty string")
        if not _is_nonempty_string(record.get("reason")):
            errors.append(f"{prefix}: reason must be a non-empty string")
        revision_scope = record.get("revision_scope")
        if revision_scope == "judgment":
            judgment_required = {
                "judgment_id",
                "from_evidence_status",
                "to_evidence_status",
                "from_dispute_status",
                "to_dispute_status",
                "affected_layer",
            }
            missing_judgment = sorted(judgment_required - set(record))
            if missing_judgment:
                errors.append(f"{prefix}: missing judgment revision fields {missing_judgment}")
            if record.get("action") not in JUDGMENT_REVISION_ACTIONS:
                errors.append(f"{prefix}: invalid judgment revision action")
            if record.get("affected_layer") not in LAYERS:
                errors.append(f"{prefix}: invalid affected_layer")
            if not _is_nonempty_string(record.get("judgment_id")):
                errors.append(f"{prefix}: judgment_id must be a non-empty string")

            from_evidence = record.get("from_evidence_status")
            to_evidence = record.get("to_evidence_status")
            from_dispute = record.get("from_dispute_status")
            to_dispute = record.get("to_dispute_status")
            if from_evidence is not None and from_evidence not in EVIDENCE_STATUSES:
                errors.append(f"{prefix}: invalid from_evidence_status")
            if to_evidence is not None and to_evidence not in EVIDENCE_STATUSES:
                errors.append(f"{prefix}: invalid to_evidence_status")
            if from_dispute is not None and from_dispute not in DISPUTE_STATUSES:
                errors.append(f"{prefix}: invalid from_dispute_status")
            if to_dispute is not None and to_dispute not in DISPUTE_STATUSES:
                errors.append(f"{prefix}: invalid to_dispute_status")
            if record.get("action") == "CREATE" and (
                from_evidence is not None or to_evidence is None
            ):
                errors.append(
                    f"{prefix}: CREATE requires null source and non-null target evidence"
                )
            if record.get("action") == "DOWNGRADE" and to_evidence not in {
                "provisional",
                "unresolved",
                "not_supported",
            }:
                errors.append(f"{prefix}: DOWNGRADE requires a valid lower current status")
        elif revision_scope == "state":
            if record.get("action") != "STATE_UPDATE":
                errors.append(f"{prefix}: state revision requires action STATE_UPDATE")
            affected_fields = record.get("affected_fields")
            if not isinstance(affected_fields, list) or not affected_fields or any(
                not _is_nonempty_string(field) for field in affected_fields
            ):
                errors.append(f"{prefix}: state revision requires affected_fields")
            from_state = record.get("from_state")
            to_state = record.get("to_state")
            if not isinstance(from_state, dict) or not isinstance(to_state, dict):
                errors.append(
                    f"{prefix}: state revision requires from_state and to_state objects"
                )
            elif isinstance(affected_fields, list):
                missing_state_fields = [
                    field
                    for field in affected_fields
                    if field not in from_state or field not in to_state
                ]
                if missing_state_fields:
                    errors.append(
                        f"{prefix}: state snapshots omit affected fields {missing_state_fields}"
                    )
                from_safety = from_state.get("safety_state")
                to_safety = to_state.get("safety_state")
                if from_safety == "safety_check_pending":
                    if to_safety not in {
                        "safety_check_pending",
                        "active",
                        "none",
                    }:
                        errors.append(
                            f"{prefix}: invalid transition from safety_check_pending"
                        )
                    if to_safety == "none":
                        if record.get("reason") != "safety_check_resolved_safe":
                            errors.append(
                                f"{prefix}: safety check unlock requires explicit resolution reason"
                            )
                        if record.get("resolution_source") != "explicit_current_safety":
                            errors.append(
                                f"{prefix}: safety check unlock requires explicit_current_safety source"
                            )
        else:
            errors.append(f"{prefix}: revision_scope must be judgment or state")

    elif record_type == "response":
        state_version = record.get("state_version")
        if not isinstance(state_version, int) or state_version < 1:
            errors.append(f"{prefix}: state_version must be an integer >= 1")
        if not _is_nonempty_string(record.get("message_id")):
            errors.append(f"{prefix}: message_id must be a non-empty string")
        if not _is_nonempty_string(record.get("skill_version")):
            errors.append(f"{prefix}: skill_version must be a non-empty string")
        content = record.get("content")
        if not isinstance(content, str):
            errors.append(f"{prefix}: content must be a string")
        is_032 = _version_at_least(record.get("skill_version"), (0, 3, 2))
        if is_032:
            expected_hash = (
                hashlib.sha256(content.encode("utf-8")).hexdigest()
                if isinstance(content, str)
                else None
            )
            if record.get("content_hash") != expected_hash:
                errors.append(
                    f"{prefix}: response content_hash does not match exact UTF-8 content"
                )
            if record.get("canonical_response") is not True:
                errors.append(f"{prefix}: canonical_response must be true")
        safety_state = record.get("safety_state")
        if safety_state not in SAFETY_STATES:
            errors.append(f"{prefix}: invalid safety_state")
        if not isinstance(record.get("safety_sensitive"), bool):
            errors.append(f"{prefix}: safety_sensitive must be a boolean")
        elif safety_state != "none" and not record.get("safety_sensitive"):
            errors.append(f"{prefix}: safety response must be safety_sensitive")
        if record.get("diagnostic_visibility") not in {"standard", "developer"}:
            errors.append(f"{prefix}: invalid diagnostic_visibility")
        stage = record.get("interaction_stage")
        if stage not in STAGES:
            errors.append(f"{prefix}: invalid interaction_stage")
        _validate_routing(
            record.get("routing_load"),
            line_number,
            errors,
            stage=stage,
            safety_state=safety_state,
        )

        interaction_route = record.get("interaction_route")
        response_depth = record.get("response_depth")
        if interaction_route is not None or response_depth is not None:
            route_depths = {
                "CLARIFY": "question_only",
                "ORIENT": "orientation",
                "MIRROR": "structured_mirror",
                "FOCUS": "bounded_analysis",
                "SYNTHESIZE": "integrated_synthesis",
                "HOLD": "boundary_hold",
            }
            if interaction_route not in route_depths:
                errors.append(f"{prefix}: invalid interaction_route")
            elif response_depth != route_depths[interaction_route]:
                errors.append(
                    f"{prefix}: response_depth conflicts with interaction_route"
                )
        if is_032 and (
            interaction_route is None or response_depth is None
        ):
            errors.append(
                f"{prefix}: Skill 0.3.2+ response requires interaction_route and response_depth"
            )
        continuation_mode = record.get("continuation_mode")
        if continuation_mode is not None and continuation_mode not in {
            "question",
            "focus_statement",
            "none",
        }:
            errors.append(f"{prefix}: invalid continuation_mode")
        if continuation_mode == "question" and interaction_route == "HOLD":
            errors.append(f"{prefix}: HOLD cannot expose question continuation")
        is_051 = _version_at_least(record.get("skill_version"), (0, 5, 1))
        if is_051 and not _is_nonempty_string(record.get("turn_id")):
            errors.append(f"{prefix}: current response requires turn_id")
        if is_051:
            continuation_text = record.get("continuation_text")
            continuation_target = record.get("continuation_target")
            if continuation_mode == "none":
                if continuation_text is not None or continuation_target is not None:
                    errors.append(
                        f"{prefix}: continuation_mode none requires null continuation fields"
                    )
            else:
                if not _is_nonempty_string(continuation_text):
                    errors.append(
                        f"{prefix}: open continuation requires continuation_text"
                    )
                elif isinstance(content, str) and continuation_text not in content:
                    errors.append(
                        f"{prefix}: continuation_text must be an exact substring of content"
                    )
                if continuation_target not in CONTINUATION_TARGETS:
                    errors.append(f"{prefix}: invalid continuation_target")
                if continuation_target in {"goal"} and safety_state == "none":
                    errors.append(
                        f"{prefix}: ordinary continuation cannot direct a user toward an action goal"
                    )

        _validate_voice_fields(
            record,
            prefix,
            errors,
            require_for_current_version=is_032 and _version_at_least(record.get("skill_version"), (0, 5, 0)),
        )
        _validate_soul_manifestation(record, prefix, errors)
        _validate_joint_convergence(record, prefix, errors)
        _validate_analysis_contract(record, prefix, errors)
        _validate_frontstage_language(record, prefix, errors)

        reference_versions = record.get("reference_versions")
        if not isinstance(reference_versions, dict) or any(
            not _is_nonempty_string(key) or not _is_nonempty_string(value)
            for key, value in reference_versions.items()
        ):
            errors.append(f"{prefix}: reference_versions must map string IDs to versions")
        elif (
            is_032
            and record.get("response_stage") != "intake_gate"
            and safety_state == "none"
            and reference_versions.get("Encounter Protocol") != "0.1.0"
        ):
            errors.append(
                f"{prefix}: ordinary second-pass response requires Encounter Protocol 0.1.0"
            )
        asset_hashes = record.get("asset_hashes")
        if not isinstance(asset_hashes, list) or any(
            not isinstance(value, str) or not SHA256_RE.fullmatch(value)
            for value in asset_hashes
        ):
            errors.append(f"{prefix}: asset_hashes must contain lowercase SHA-256 strings")

        if record.get("response_stage") == "intake_gate":
            intake_required = {
                "information_state",
                "active_reasoning_task",
                "key_missing_condition",
                "question_rationale",
                "question_slot",
                "single_question",
                "soul_core_version",
                "second_pass_invoked",
            }
            missing_intake = sorted(intake_required - set(record))
            if missing_intake:
                errors.append(f"{prefix}: missing intake fields {missing_intake}")
            if record.get("information_state") != "NEEDS_ONE_QUESTION":
                errors.append(
                    f"{prefix}: intake_gate response requires NEEDS_ONE_QUESTION"
                )
            question = record.get("single_question")
            if not _is_nonempty_string(question):
                errors.append(f"{prefix}: single_question must be non-empty")
            elif (
                question.count("?") + question.count("？") != 1
                or "\n" in question
                or COMPOUND_QUESTION_RE.search(question)
                or len(QUESTION_WORD_RE.findall(question)) > 1
            ):
                errors.append(f"{prefix}: intake_gate must contain exactly one question")
            if record.get("second_pass_invoked") is not False:
                errors.append(f"{prefix}: intake_gate cannot invoke second pass")
            routing = record.get("routing_load")
            if isinstance(routing, dict):
                for field in ("catalog_access", "reference_access", "asset_load_policy"):
                    if routing.get(field) != "none":
                        errors.append(f"{prefix}: intake_gate requires {field} none")
            question_slot = record.get("question_slot")
            if (
                not isinstance(question_slot, str)
                or not QUESTION_SLOT_RE.fullmatch(question_slot)
            ):
                errors.append(
                    f"{prefix}: intake_gate requires one atomic question_slot"
                )

    elif record_type == "developer_feedback":
        if record.get("feedback_type") not in {
            "interaction_experience",
            "system_diagnosis",
            "product_decision",
            "insight_candidate",
            "asset_candidate",
            "test_candidate",
        }:
            errors.append(f"{prefix}: invalid feedback_type")
        if not isinstance(record.get("safety_sensitive"), bool):
            errors.append(f"{prefix}: safety_sensitive must be a boolean")
        if record.get("promotion_status") not in CANDIDATE_STATUSES:
            errors.append(f"{prefix}: invalid promotion_status")
        if not isinstance(record.get("content"), str):
            errors.append(f"{prefix}: content must be a string")
        targets = record.get("targets")
        if not isinstance(targets, list) or any(
            not _is_nonempty_string(value) for value in targets
        ):
            errors.append(f"{prefix}: targets must be a string list")


def read_records(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    errors: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return [], [f"cannot read file: {exc}"]

    if not lines:
        return [], ["log must contain at least one JSON record"]

    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    expected_type = _expected_type(path)
    for line_number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {line_number}: invalid JSON: {exc}")
            continue
        if not isinstance(record, dict):
            errors.append(f"line {line_number}: record must be an object")
            continue
        records.append(record)
        validate_record(
            record,
            line_number,
            errors,
            expected_type=expected_type,
            seen_ids=seen_ids,
        )
    if not records:
        errors.append("log must contain at least one non-empty JSON object")
    return records, errors


def validate(path: Path) -> list[str]:
    return read_records(path)[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", type=Path)
    args = parser.parse_args()

    failed = False
    for path in args.logs:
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
