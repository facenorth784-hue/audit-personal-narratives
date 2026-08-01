#!/usr/bin/env python3
"""Host-side two-pass orchestration around the transactional ledger runtime."""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path
from typing import Any, Callable

from context_runtime import bounded_conversation_history, build_pass_one_context
from ledger_runtime import Ledger, LedgerError
from load_planner import build_load_plan
from schema import SKILL_VERSION


PassOne = Callable[[dict[str, Any]], dict[str, Any]]
PassTwo = Callable[[dict[str, Any]], dict[str, Any]]


class HostExecutionError(LedgerError):
    """Raised when host orchestration cannot safely continue to PASS_TWO."""


def _routing_matches_plan(state: dict[str, Any], plan: dict[str, Any]) -> bool:
    routing = state.get("routing_load", {})
    return all(
        routing.get(field) == plan.get(field)
        for field in ("catalog_access", "reference_access", "asset_load_policy")
    )


def _response_for_first_pass(
    value: dict[str, Any] | None,
    *,
    information_state: str,
) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise HostExecutionError(
            f"{information_state} requires a first-pass user-visible response"
        )
    response = copy.deepcopy(value)
    if information_state == "NEEDS_ONE_QUESTION":
        response.setdefault("response_stage", "intake_gate")
    return response


def _canonicalize_response(
    response: dict[str, Any],
    state: dict[str, Any],
    *,
    information_state: str,
    load_plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Bind the exact visible response to the committed pacing decision."""
    result = copy.deepcopy(response)
    content = result.get("content")
    if not isinstance(content, str):
        raise HostExecutionError("response content must be a string")
    pacing = state.get("interaction_pacing", {})
    if not isinstance(pacing, dict):
        raise HostExecutionError("committed interaction_pacing must be an object")
    route = pacing.get("interaction_route")
    depth = pacing.get("response_depth")
    if not isinstance(route, str) or not isinstance(depth, str):
        raise HostExecutionError("committed interaction_pacing must bind route and depth")
    result["interaction_route"] = route
    result["response_depth"] = depth
    continuation_mode = pacing.get("continuation_mode", "none")
    result["continuation_mode"] = continuation_mode
    focus = pacing.get("next_shared_focus")
    if information_state == "NEEDS_ONE_QUESTION" and not isinstance(focus, str):
        focus = result.get("single_question")
    if continuation_mode != "none":
        if not isinstance(focus, str) or not focus.strip():
            raise HostExecutionError(
                "an open continuation requires interaction_pacing.next_shared_focus"
            )
        continuation_text = result.get("continuation_text")
        if not isinstance(continuation_text, str) or not continuation_text.strip():
            if information_state == "NEEDS_ONE_QUESTION" and isinstance(
                result.get("single_question"), str
            ):
                continuation_text = result["single_question"]
            else:
                continuation_text = f"可以继续核对：{focus}"
        continuation_text = continuation_text.strip()
        if continuation_text not in content:
            content = content.rstrip() + "\n\n" + continuation_text
            result["content"] = content
        result["continuation_text"] = continuation_text
        target = result.get("continuation_target") or "focus"
        result["continuation_target"] = target
    else:
        result["continuation_text"] = None
        result["continuation_target"] = None
    voice = load_plan.get("voice") if isinstance(load_plan, dict) else None
    soul_manifestation = (
        load_plan.get("soul_manifestation")
        if isinstance(load_plan, dict)
        else None
    )
    if isinstance(soul_manifestation, dict):
        result["soul_manifestation"] = copy.deepcopy(soul_manifestation)
        if isinstance(load_plan, dict) and isinstance(
            load_plan.get("generation_contract"), dict
        ):
            result["generation_contract"] = copy.deepcopy(
                load_plan["generation_contract"]
            )
    else:
        result["soul_manifestation"] = {
            "status": "not_applicable",
            "reference_id": None,
            "imprint_id": None,
            "expression_mode": "none",
            "visible_move_budget": 0,
            "reason": "no_load_plan",
        }
        result["generation_contract"] = {
            "mode": "core_only_or_first_pass",
            "placement": "not_applicable",
            "max_visible_moves": 0,
        }
    if isinstance(load_plan, dict):
        result["joint_convergence"] = copy.deepcopy(
            load_plan.get(
                "joint_convergence",
                {
                    "status": "not_applicable",
                    "tool_reference_id": None,
                    "profile_version": None,
                    "shared_trend": None,
                    "evidence_groups": [],
                    "independence_assessment": None,
                    "common_cause_candidates": [],
                    "upgrade_ceiling": None,
                    "reason": "no_joint_convergence_plan",
                },
            )
        )
        result["analysis_contract"] = copy.deepcopy(
            load_plan.get(
                "analysis_contract",
                {"mode": "none", "tool_reference_id": None},
            )
        )
    else:
        result["joint_convergence"] = {
            "status": "not_applicable",
            "tool_reference_id": None,
            "profile_version": None,
            "shared_trend": None,
            "evidence_groups": [],
            "independence_assessment": None,
            "common_cause_candidates": [],
            "upgrade_ceiling": None,
            "reason": "first_pass_or_no_load_plan",
        }
        result["analysis_contract"] = {
            "mode": "none",
            "tool_reference_id": None,
        }
    if isinstance(voice, dict) and voice.get("load_policy") != "none":
        result["voice_profile"] = voice.get("profile")
        result["expression_mode"] = voice.get("expression_mode")
        result["voice_load_policy"] = voice.get("load_policy")
        result["voice_asset_ids"] = copy.deepcopy(voice.get("asset_ids", []))
        result["voice_asset_hashes"] = copy.deepcopy(
            load_plan.get("voice_asset_hashes", [])
        )
        result["voice_versions"] = copy.deepcopy(load_plan.get("voice_versions", {}))
    else:
        result["voice_profile"] = pacing.get("voice_profile", "none")
        result["expression_mode"] = pacing.get("expression_mode", "none")
        result["voice_load_policy"] = pacing.get("voice_load_policy", "none")
        result["voice_asset_ids"] = copy.deepcopy(pacing.get("voice_asset_ids", []))
        result["voice_asset_hashes"] = []
        result["voice_versions"] = {}
    result["skill_version"] = SKILL_VERSION
    result["content_hash"] = hashlib.sha256(content.encode("utf-8")).hexdigest()
    result["canonical_response"] = True
    versions = result.get("reference_versions", {})
    if not isinstance(versions, dict):
        versions = {}
    else:
        versions = copy.deepcopy(versions)
    if information_state != "NEEDS_ONE_QUESTION":
        versions.setdefault("Encounter Protocol", "0.1.0")
    result["reference_versions"] = versions
    return result


def run_turn(
    ledger: Ledger,
    *,
    message_id: str,
    content: str,
    turn_id: str | None = None,
    pass_one: PassOne,
    pass_two: PassTwo | None = None,
    mode: str = "TOPIC_AUDIT",
    safety_sensitive: bool = False,
    capture_mode: str = "verbatim_user_input",
    source_artifact_id: str | None = None,
    skill_root: Path | None = None,
) -> dict[str, Any]:
    """Execute one host turn and return committed state plus replay metadata.

    The callbacks receive structured context only. They do not receive a
    mutable ledger object, so PASS_TWO cannot update state through this API.
    """
    ledger.recover()
    turn_id = turn_id or message_id
    existing_response = next(
        (
            item
            for item in ledger.replay()["responses"]
            if item.get("turn_id") == turn_id
        ),
        None,
    )
    if existing_response is not None:
        bound_message = next(
            (
                item
                for item in ledger.replay()["messages"]
                if item.get("message_id") == existing_response.get("message_id")
            ),
            None,
        )
        if (
            existing_response.get("message_id") != message_id
            or not isinstance(bound_message, dict)
            or bound_message.get("content") != content
        ):
            raise HostExecutionError(
                f"conflicting retry input for completed turn_id: {turn_id}"
            )
        return {
            "pass_two_invoked": existing_response.get("response_stage") != "intake_gate",
            "state": ledger.state(),
            "response": existing_response,
            "load_plan": None,
            "replayed": True,
        }
    bound_message = ledger.turn_message(turn_id)
    if bound_message is not None and bound_message.get("message_id") != message_id:
        raise HostExecutionError(f"conflicting retry message for turn_id: {turn_id}")
    ledger.append_user_message(
        message_id,
        content,
        turn_id=turn_id,
        mode=mode,
        safety_sensitive=safety_sensitive,
        capture_mode=capture_mode,
        source_artifact_id=source_artifact_id,
    )
    first_context = build_pass_one_context(ledger, message_id)
    first_result = pass_one(first_context)
    if not isinstance(first_result, dict):
        raise HostExecutionError("PASS_ONE must return an object")
    proposal = first_result.get("proposal")
    revisions = first_result.get("revisions", [])
    if not isinstance(proposal, dict) or not isinstance(revisions, list):
        raise HostExecutionError("PASS_ONE must return proposal and revisions")
    message_record = next(
        item for item in ledger.messages() if item.get("message_id") == message_id
    )
    committed = ledger.commit_pass_one(
        proposal,
        revisions,
        turn_id=turn_id,
        message_id=message_id,
        message_content_hash=message_record["content_hash"],
    )
    information_state = committed["intake_decision"]["information_state"]

    if information_state in {"NEEDS_ONE_QUESTION", "NO_MATERIAL_CHANGE"}:
        response = _response_for_first_pass(
            first_result.get("response"),
            information_state=information_state,
        )
        response = _canonicalize_response(
            response,
            committed,
            information_state=information_state,
        )
        response["turn_id"] = turn_id
        ledger.append_response(response)
        return {
            "pass_two_invoked": False,
            "state": committed,
            "response": response,
            "load_plan": None,
        }

    if information_state not in {"READY_FOR_MIRROR", "READY_FOR_ANALYSIS"}:
        raise HostExecutionError(f"unsupported information_state: {information_state}")
    if pass_two is None:
        raise HostExecutionError("PASS_TWO callback is required for this route")

    plan = build_load_plan(committed, skill_root=skill_root or Path(__file__).resolve().parents[1])
    if not plan["allowed"] or plan["errors"]:
        raise HostExecutionError(
            "load plan rejected: " + "; ".join(str(error) for error in plan["errors"])
        )
    if not _routing_matches_plan(committed, plan):
        raise HostExecutionError("committed routing_load differs from deterministic load plan")

    state_before = ledger.state_hash()
    second_context = {
        "message_id": message_id,
        "content": content,
        "state": copy.deepcopy(committed),
        "conversation_history": bounded_conversation_history(ledger, message_id),
        "load_plan": copy.deepcopy(plan),
    }
    response = pass_two(second_context)
    if not isinstance(response, dict):
        raise HostExecutionError("PASS_TWO must return a response object")
    if ledger.state_hash() != state_before:
        raise HostExecutionError("PASS_TWO changed the committed state")
    response = _canonicalize_response(
        response,
        committed,
        information_state=information_state,
        load_plan=plan,
    )
    response["turn_id"] = turn_id
    ledger.append_response(response)
    if ledger.state_hash() != state_before:
        raise HostExecutionError("response append changed the committed state")
    return {
        "pass_two_invoked": True,
        "state": committed,
        "response": response,
        "load_plan": plan,
    }
