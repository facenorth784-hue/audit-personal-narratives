#!/usr/bin/env python3
"""Canonical runtime schema constants shared by all ledger validators."""

from __future__ import annotations

import re
from typing import Any


SCHEMA_VERSION = "0.2"
SKILL_VERSION = "0.5.3"
SOUL_CORE_VERSION = "0.2.2"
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

REQUIRED_RECORD_FIELDS = {
    "user_message": {
        "schema_version", "event_id", "message_id", "mode",
        "safety_sensitive", "content", "content_hash",
    },
    "revision": {
        "schema_version", "event_id", "revision_id", "message_id",
        "revision_scope", "action", "reason", "state_version",
    },
    "response": {
        "schema_version", "event_id", "response_id", "message_id",
        "state_version", "skill_version", "safety_state", "safety_sensitive",
        "diagnostic_visibility", "interaction_stage", "routing_load",
        "reference_versions", "asset_hashes", "content",
    },
    "developer_feedback": {
        "schema_version", "event_id", "feedback_id", "response_id",
        "source_message_id", "feedback_type", "safety_sensitive",
        "promotion_status", "content", "targets",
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
    "TOPIC_AUDIT", "DEVELOPER_MODE", "DEVELOPER_REVIEW", "OUT_OF_SCOPE",
    "IMMEDIATE_SAFETY", "EMOTIONAL_STABILIZATION", "SAFETY_CHECK",
}
SAFETY_STATES = {
    "none", "active", "safety_check_pending", "waiting_for_explicit_reentry",
    "reentered_by_user",
}
STAGES = {"COLLECTING", "STRUCTURED_MIRROR", "ANALYZING", "CONVERGED"}
EVIDENCE_STATUSES = {
    "provisional", "supported", "unresolved", "not_supported", "superseded",
}
DISPUTE_STATUSES = {"undisputed", "disputed"}
LAYERS = {"event", "impact", "pattern", "knowledge", "motive"}
JUDGMENT_REVISION_ACTIONS = {
    "CREATE", "SUPPORT", "DISPUTE", "DOWNGRADE", "RESOLVE", "SUPERSEDE",
}
CANDIDATE_STATUSES = {
    "candidate", "reviewed", "accepted", "rejected", "promoted", "rolled_back",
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
JOINT_CONVERGENCE_STATUSES = {"not_applicable", "candidate", "supported", "blocked"}
CAPTURE_MODES = {
    "verbatim_user_input",
    "imported_transcript",
    "developer_synthetic",
    "summary_only",
}

EVENT_STATE_REQUIRED_FIELDS = {
    "schema_version", "event_id", "state_version", "mode", "safety_state",
    "safety_mode", "safety_reentry_message_id", "safety_retention",
    "developer_mode_state", "developer_transition",
    "developer_transition_message_id", "diagnostic_visibility",
    "interaction_stage", "information_sufficiency", "information_delta",
    "active_reasoning_task", "no_material_change_streak", "next_action",
    "sufficiency_by_layer", "routing_load", "evidence", "judgments", "unknowns",
    "conflicts", "revision_history", "reasoning_fingerprints", "intake_decision",
}

RETROSPECTIVE_REQUIRED_FIELDS = {
    "schema_version", "session_id", "topic_id", "skill_version", "mode_history",
    "event_state_snapshot", "interaction_experience", "system_diagnosis",
    "candidates", "privacy_and_retention", "review_status",
}

REQUIRED_STATE_FIELDS = {
    "event_state": EVENT_STATE_REQUIRED_FIELDS,
    "session_retrospective": RETROSPECTIVE_REQUIRED_FIELDS,
}


def default_routing_load() -> dict[str, Any]:
    """Return the zero-load routing record used by a new topic ledger."""
    return {
        "catalog_access": "none",
        "reference_access": "none",
        "asset_load_policy": "none",
        "estimated_input_bytes": 0,
        "rationale": "No material has been submitted yet.",
    }


def default_safety_retention() -> dict[str, Any]:
    """Return the non-sensitive retention policy for a new topic ledger."""
    return {
        "safety_sensitive": False,
        "trace_policy": "complete_local",
        "developer_mode_access": "normal",
        "cross_topic_reuse": False,
        "retention_decision": "not_applicable",
        "export_policy": "exclude_safety_by_default",
    }


def default_intake_decision() -> dict[str, Any]:
    """Return the initial PASS_ONE decision before user material arrives."""
    return {
        "route": "topic_audit",
        "active_reasoning_task": None,
        "information_state": "NEEDS_ONE_QUESTION",
        "material_delta": "initial",
        "key_missing_condition": "a current focus",
        "single_question": "你现在最想先看清哪一部分？",
        "question_slot": "focus",
        "second_pass_required": False,
        "second_pass_load_profile": "none",
        "model_tier": "fast_low_cost",
        "soul_core_version": SOUL_CORE_VERSION,
    }


def default_interaction_pacing() -> dict[str, Any]:
    """Return the conservative first-contact pacing record."""
    return {
        "protocol_version": "0.1.0",
        "topic_map_maturity": "UNMAPPED",
        "interaction_route": "CLARIFY",
        "task_scope": "identify the current focus",
        "task_sufficiency": "insufficient",
        "response_depth": "question_only",
        "explicit_one_shot_request": False,
        "one_shot_basis": None,
        "visible_judgment_ids": [],
        "deferred_reasoning_tasks": [],
        "unresolved_dependencies": [],
        "next_shared_focus": None,
        "continuation_mode": "question",
        "voice_profile": "none",
        "expression_mode": "none",
        "voice_load_policy": "none",
        "voice_asset_ids": [],
    }


def default_conversation_space() -> dict[str, Any]:
    """Return the light-weight continuity map for a long-lived conversation."""
    return {
        "active_thread_id": None,
        "threads": [],
        "open_loops": [],
    }


def default_joint_convergence() -> dict[str, Any]:
    """Return the optional evidence-aggregation state for indirect-signal tasks."""
    return {
        "status": "not_applicable",
        "tool_reference_id": None,
        "profile_version": None,
        "shared_trend": None,
        "evidence_groups": [],
        "independence_assessment": None,
        "common_cause_candidates": [],
        "upgrade_ceiling": None,
        "reason": "not_an_indirect_evidence_task",
    }


def default_event_state(event_id: str = "evt_replace_me") -> dict[str, Any]:
    """Build a valid, zero-evidence event state for a fresh ledger."""
    return {
        "record_type": "event_state",
        "schema_version": SCHEMA_VERSION,
        "event_id": event_id,
        "state_version": 1,
        "turn_history": [],
        "conversation_space": default_conversation_space(),
        "joint_convergence": default_joint_convergence(),
        "task_history": [],
        "mode": "TOPIC_AUDIT",
        "safety_state": "none",
        "safety_mode": None,
        "safety_reentry_message_id": None,
        "safety_retention": default_safety_retention(),
        "developer_mode_state": "inactive",
        "developer_transition": "none",
        "developer_transition_message_id": None,
        "diagnostic_visibility": "standard",
        "intake_decision": default_intake_decision(),
        "interaction_pacing": default_interaction_pacing(),
        "interaction_stage": "COLLECTING",
        "information_sufficiency": "insufficient",
        "information_delta": {
            "classification": "initial",
            "labels": [],
            "affected_layers": [],
            "reasoning_task_changed": False,
        },
        "active_reasoning_task": None,
        "no_material_change_streak": 0,
        "next_action": "ask_one_question",
        "sufficiency_by_layer": {
            "event": "insufficient",
            "impact": "insufficient",
            "pattern": "insufficient",
            "knowledge": "insufficient",
            "motive": "insufficient",
        },
        "routing_load": default_routing_load(),
        "event_summary": "",
        "emotion_state": {
            "labels": [],
            "basis": "current_text",
            "status": "textual_observation",
        },
        "evidence": [],
        "user_inferences": [],
        "system_hypotheses": [],
        "judgments": [],
        "disputed_items": [],
        "unknowns": [],
        "conflicts": [],
        "missing_information": [],
        "revision_history": [],
        "reasoning_fingerprints": [],
        "selected_references": [],
    }
