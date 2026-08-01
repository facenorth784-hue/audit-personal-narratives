#!/usr/bin/env python3
"""Construct bounded model contexts from a local topic ledger."""

from __future__ import annotations

import copy
from typing import Any

from ledger_runtime import Ledger, LedgerError


MAX_CONTEXT_TURNS = 32
MAX_CONTEXT_EVIDENCE = 64
MAX_CONTEXT_JUDGMENTS = 32
MAX_CONTEXT_MESSAGES = 8
MAX_CONTEXT_RESPONSES = 6


def _tail_with_omitted(items: list[dict[str, Any]], limit: int) -> tuple[list[dict[str, Any]], int]:
    if len(items) <= limit:
        return copy.deepcopy(items), 0
    return copy.deepcopy(items[-limit:]), len(items) - limit


def compact_state(state: dict[str, Any]) -> dict[str, Any]:
    """Expose operational state and judgment indexes without raw narrative text."""
    fields = (
        "event_id",
        "state_version",
        "mode",
        "safety_state",
        "safety_mode",
        "safety_reentry_message_id",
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
        "conversation_space",
        "task_history",
        "interaction_pacing",
        "sufficiency_by_layer",
        "routing_load",
        "intake_decision",
    )
    result = {field: copy.deepcopy(state[field]) for field in fields if field in state}
    turn_history, omitted_turns = _tail_with_omitted(
        [item for item in state.get("turn_history", []) if isinstance(item, dict)],
        MAX_CONTEXT_TURNS,
    )
    result["turn_history"] = turn_history
    result["turn_history_omitted_count"] = omitted_turns
    evidence_index, omitted_evidence = _tail_with_omitted(
        [
            {
                key: item.get(key)
                for key in ("evidence_id", "source_message_id", "independence_status", "status")
            }
            for item in state.get("evidence", [])
            if isinstance(item, dict)
        ],
        MAX_CONTEXT_EVIDENCE,
    )
    result["evidence_index"] = evidence_index
    result["evidence_index_omitted_count"] = omitted_evidence
    judgment_index, omitted_judgments = _tail_with_omitted(
        [
            {
                key: item.get(key)
                for key in (
                    "judgment_id",
                    "layer",
                    "evidence_status",
                    "dispute_status",
                    "supporting_evidence_ids",
                    "counter_evidence_ids",
                )
            }
            for item in state.get("judgments", [])
            if isinstance(item, dict)
        ],
        MAX_CONTEXT_JUDGMENTS,
    )
    result["judgment_index"] = judgment_index
    result["judgment_index_omitted_count"] = omitted_judgments
    return result


def bounded_conversation_history(
    ledger: Ledger,
    current_message_id: str,
    *,
    message_limit: int = MAX_CONTEXT_MESSAGES,
    response_limit: int = MAX_CONTEXT_RESPONSES,
) -> dict[str, Any]:
    """Return recent non-sensitive history so later turns can resume naturally."""
    messages = [
        item
        for item in ledger.messages()
        if isinstance(item, dict) and not item.get("safety_sensitive")
    ]
    responses = [
        item
        for item in ledger.responses()
        if isinstance(item, dict) and not item.get("safety_sensitive")
    ]
    return {
        "messages": copy.deepcopy(messages[-message_limit:]),
        "responses": copy.deepcopy(responses[-response_limit:]),
        "current_message_id": current_message_id,
    }


def build_pass_one_context(ledger: Ledger, current_message_id: str) -> dict[str, Any]:
    """Return only the current turn and bounded prior intake context."""
    messages = ledger.messages()
    current_index = next(
        (index for index, item in enumerate(messages) if item.get("message_id") == current_message_id),
        None,
    )
    if current_index is None:
        raise LedgerError(f"unknown current message_id: {current_message_id}")
    current = messages[current_index]
    previous = messages[current_index - 1] if current_index > 0 else None
    previous_response = None
    for response in reversed(ledger.responses()):
        if response.get("message_id") == current_message_id:
            continue
        if response.get("response_stage") != "intake_gate":
            continue
        if response.get("safety_sensitive"):
            continue
        previous_response = response
        break

    previous_message = None
    if isinstance(previous, dict) and not previous.get("safety_sensitive"):
        previous_message = {
            "message_id": previous.get("message_id"),
            "mode": previous.get("mode"),
            "content": previous.get("content"),
            "capture_mode": previous.get("capture_mode", "legacy_unspecified"),
            "source_artifact_id": previous.get("source_artifact_id"),
            "evidence_eligible": previous.get("capture_mode") != "summary_only",
        }
    previous_intake = None
    if isinstance(previous_response, dict):
        previous_intake = {
            "response_id": previous_response.get("response_id"),
            "message_id": previous_response.get("message_id"),
            "single_question": previous_response.get("single_question"),
            "content": previous_response.get("content"),
        }
    return {
        "message_id": current_message_id,
        "content": current.get("content"),
        "content_provenance": {
            "capture_mode": current.get("capture_mode", "legacy_unspecified"),
            "source_artifact_id": current.get("source_artifact_id"),
            "evidence_eligible": current.get("capture_mode") != "summary_only",
        },
        "safety_sensitive": current.get("safety_sensitive", False),
        "state": compact_state(ledger.state()),
        "conversation_history": bounded_conversation_history(ledger, current_message_id),
        "previous_message": previous_message,
        "previous_intake_response": previous_intake,
        "context_scope": [
            "current_user_message",
            "compact_committed_state",
            "bounded_non_sensitive_conversation_history",
            "previous_non_sensitive_message",
            "previous_non_sensitive_intake_response",
        ],
    }
