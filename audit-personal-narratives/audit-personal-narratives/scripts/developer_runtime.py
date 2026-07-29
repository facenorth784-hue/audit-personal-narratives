#!/usr/bin/env python3
"""Developer Mode retrospective and append-only promotion lifecycle helpers."""

from __future__ import annotations

import copy
import contextlib
import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from ledger_runtime import Ledger
from schema import CANDIDATE_STATUSES, SCHEMA_VERSION, SHA256_RE, SKILL_VERSION
import validate_records


PROMOTION_SCHEMA_VERSION = SCHEMA_VERSION
PROMOTION_STATUSES = CANDIDATE_STATUSES
PROMOTION_PENDING_SUFFIX = ".pending.json"
TRANSITIONS = {
    (None, "candidate"),
    ("candidate", "reviewed"),
    ("reviewed", "accepted"),
    ("reviewed", "rejected"),
    ("accepted", "promoted"),
    ("promoted", "rolled_back"),
}


class DeveloperRuntimeError(ValueError):
    """Raised when a retrospective or promotion record is unsafe or invalid."""


def _skill_sha256() -> str:
    skill_path = Path(__file__).resolve().parents[1] / "SKILL.md"
    try:
        return hashlib.sha256(skill_path.read_bytes()).hexdigest()
    except OSError as exc:
        raise DeveloperRuntimeError(f"cannot hash stable Skill: {exc}") from exc


@contextlib.contextmanager
def _history_lock(path: Path):
    """Serialize read/validate/append cycles across host processes."""
    lock_path = path.with_name(path.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+") as handle:
        try:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            unlock = lambda: fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except ImportError:  # pragma: no cover - exercised on Windows CI
            import msvcrt

            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write("0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            unlock = lambda: (
                handle.seek(0),
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1),
            )
        try:
            yield
        finally:
            unlock()


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(_json_bytes(value) + b"\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def _sanitize_state(state: dict[str, Any], *, sensitive: bool) -> dict[str, Any]:
    snapshot = copy.deepcopy(state)
    if sensitive:
        for field in (
            "event_summary",
            "emotion_state",
            "evidence",
            "user_inferences",
            "system_hypotheses",
            "judgments",
            "disputed_items",
            "unknowns",
            "conflicts",
            "missing_information",
            "reasoning_fingerprints",
        ):
            snapshot.pop(field, None)
        snapshot["sensitive_content_omitted"] = True
    return snapshot


def build_retrospective(
    ledger: Ledger,
    *,
    session_id: str,
    topic_id: str,
    interaction_experience: dict[str, Any] | None = None,
    system_diagnosis: dict[str, Any] | None = None,
    candidates: dict[str, Any] | None = None,
    unresolved_questions: list[str] | None = None,
) -> dict[str, Any]:
    ledger_errors = ledger.validate(allow_incomplete=True)
    if ledger_errors:
        raise DeveloperRuntimeError(
            "cannot build retrospective from invalid ledger: "
            + "; ".join(ledger_errors)
        )
    replay = ledger.replay()
    state = replay["state"]
    sensitive = bool(
        state.get("safety_retention", {}).get("safety_sensitive")
        or any(item.get("safety_sensitive") for item in replay["messages"])
        or any(item.get("safety_sensitive") for item in replay["responses"])
        or any(item.get("safety_sensitive") for item in replay["developer_feedback"])
    )
    mode_history: list[str] = []
    for item in replay["messages"]:
        mode = item.get("mode")
        if isinstance(mode, str) and mode not in mode_history:
            mode_history.append(mode)
    if state.get("mode") not in mode_history:
        mode_history.append(state.get("mode", "TOPIC_AUDIT"))
    return {
        "record_type": "session_retrospective",
        "schema_version": SCHEMA_VERSION,
        "session_id": session_id,
        "topic_id": topic_id,
        "skill_version": SKILL_VERSION,
        "skill_sha256": _skill_sha256(),
        "mode_history": mode_history,
        "event_state_snapshot": _sanitize_state(state, sensitive=sensitive),
        "reference_versions": {
            key: value
            for response in replay["responses"]
            for key, value in response.get("reference_versions", {}).items()
        },
        "asset_hashes": sorted(
            {
                asset_hash
                for response in replay["responses"]
                for asset_hash in response.get("asset_hashes", [])
            }
        ),
        "interaction_experience": interaction_experience or {},
        "system_diagnosis": system_diagnosis or {},
        "candidates": candidates or {"insights": [], "rules": [], "references": [], "assets": [], "tests": []},
        "privacy_and_retention": {
            "retain_raw_transcript": False,
            "deidentification_required": True,
            "safety_sensitive_present": sensitive,
            "safety_trace_access": "explicit_only",
            "retention_decision": "review_required" if sensitive else "not_applicable",
            "export_policy": "exclude_safety_by_default",
        },
        "unresolved_questions": unresolved_questions or [],
        "review_status": "draft",
    }


def write_retrospective(path: Path, retrospective: dict[str, Any]) -> None:
    errors: list[str] = []
    validate_records.validate_retrospective(retrospective, errors)
    if errors:
        raise DeveloperRuntimeError("invalid retrospective: " + "; ".join(errors))
    _atomic_json(path, retrospective)


def _read_history(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DeveloperRuntimeError(f"promotion history line {line_number}: {exc}") from exc
        if not isinstance(value, dict):
            raise DeveloperRuntimeError(f"promotion history line {line_number}: expected object")
        records.append(value)
    return records


def _pending_history_path(path: Path) -> Path:
    return path.with_name(path.name + PROMOTION_PENDING_SUFFIX)


def _history_line(record: dict[str, Any]) -> bytes:
    return _json_bytes(record) + b"\n"


def _append_history_line(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab") as handle:
        handle.write(_history_line(record))
        handle.flush()
        os.fsync(handle.fileno())


def _repair_history_tail(path: Path, record: dict[str, Any]) -> None:
    if not path.exists() or path.stat().st_size == 0:
        return
    raw = path.read_bytes()
    if raw.endswith(b"\n"):
        return
    line = _history_line(record)
    separator = raw.rfind(b"\n")
    tail = raw[separator + 1 :]
    if tail == line[:-1]:
        with path.open("ab") as handle:
            handle.write(b"\n")
            handle.flush()
            os.fsync(handle.fileno())
        return
    if tail and line.startswith(tail):
        with path.open("r+b") as handle:
            handle.truncate(separator + 1)
            handle.flush()
            os.fsync(handle.fileno())
        return
    raise DeveloperRuntimeError("cannot recover incomplete promotion history tail")


def _apply_pending_history(path: Path, pending: dict[str, Any]) -> None:
    record = pending.get("record")
    expected_hash = pending.get("line_sha256")
    if not isinstance(record, dict) or not isinstance(expected_hash, str):
        raise DeveloperRuntimeError("invalid pending promotion operation")
    actual_hash = hashlib.sha256(_history_line(record)).hexdigest()
    if expected_hash != actual_hash:
        raise DeveloperRuntimeError("pending promotion line hash does not match record")
    _repair_history_tail(path, record)
    history = _read_history(path)
    for item in history:
        if item.get("promotion_id") != record.get("promotion_id"):
            continue
        if item != record:
            raise DeveloperRuntimeError("conflicting completed promotion operation")
        _pending_history_path(path).unlink(missing_ok=True)
        return
    _append_history_line(path, record)
    persisted = _read_history(path)
    if not any(item == record for item in persisted):
        raise DeveloperRuntimeError("pending promotion record was not persisted")
    _pending_history_path(path).unlink(missing_ok=True)


def recover_promotion_history(path: Path) -> bool:
    """Recover one interrupted append without changing existing history."""
    with _history_lock(path):
        pending_path = _pending_history_path(path)
        if not pending_path.exists():
            return False
        pending = json.loads(pending_path.read_text(encoding="utf-8"))
        if not isinstance(pending, dict):
            raise DeveloperRuntimeError("pending promotion operation must be an object")
        _apply_pending_history(path, pending)
        return True


def validate_promotion_record(
    record: dict[str, Any], history: list[dict[str, Any]] | None = None
) -> list[str]:
    history = history or []
    errors: list[str] = []
    required = {
        "schema_version", "promotion_id", "candidate_id", "from_status", "to_status",
        "target_path", "reason", "scope_reviewed", "counterexample_reviewed",
        "privacy_reviewed", "safety_reviewed", "misuse_risk_reviewed",
        "behavioral_tests_added", "approved_by", "target_version", "runtime_effect",
        "rollback_target", "rollback_reason", "skill_version", "skill_sha256",
        "reference_versions", "asset_hashes", "origin_session_id",
        "review_session_id", "source_session_closed",
    }
    missing = sorted(required - set(record))
    if missing:
        errors.append(f"missing fields: {missing}")
        return errors
    if record["schema_version"] != PROMOTION_SCHEMA_VERSION:
        errors.append(f"schema_version must be {PROMOTION_SCHEMA_VERSION!r}")
    if not isinstance(record["promotion_id"], str) or not record["promotion_id"]:
        errors.append("promotion_id must be non-empty")
    if not isinstance(record["candidate_id"], str) or not record["candidate_id"]:
        errors.append("candidate_id must be non-empty")
    from_status = record["from_status"]
    to_status = record["to_status"]
    if from_status is not None and from_status not in PROMOTION_STATUSES:
        errors.append("invalid from_status")
    if to_status not in PROMOTION_STATUSES:
        errors.append("invalid to_status")
    if (from_status, to_status) not in TRANSITIONS:
        errors.append(f"invalid lifecycle transition: {from_status!r} -> {to_status!r}")
    if not isinstance(record["target_path"], str):
        errors.append("target_path must be a string")
    if not isinstance(record["skill_version"], str) or not record["skill_version"]:
        errors.append("skill_version must be non-empty")
    if not isinstance(record["skill_sha256"], str) or not SHA256_RE.fullmatch(
        record["skill_sha256"]
    ):
        errors.append("skill_sha256 must be a SHA-256 value")
    if not isinstance(record["reference_versions"], dict) or any(
        not isinstance(key, str)
        or not key
        or not isinstance(value, str)
        or not value
        for key, value in record["reference_versions"].items()
    ):
        errors.append("reference_versions must map non-empty IDs to versions")
    if not isinstance(record["asset_hashes"], list) or any(
        not isinstance(value, str) or not SHA256_RE.fullmatch(value)
        for value in record["asset_hashes"]
    ):
        errors.append("asset_hashes must contain SHA-256 values")
    if not isinstance(record["origin_session_id"], str) or not record["origin_session_id"]:
        errors.append("origin_session_id must be non-empty")
    if not isinstance(record["review_session_id"], str):
        errors.append("review_session_id must be a string")
    if not isinstance(record["source_session_closed"], bool):
        errors.append("source_session_closed must be boolean")
    for field in (
        "scope_reviewed", "counterexample_reviewed", "privacy_reviewed",
        "safety_reviewed", "misuse_risk_reviewed",
    ):
        if not isinstance(record[field], bool):
            errors.append(f"{field} must be boolean")
    if not isinstance(record["behavioral_tests_added"], list):
        errors.append("behavioral_tests_added must be a list")
    if record["runtime_effect"] not in {"candidate", "active", "disabled"}:
        errors.append("invalid runtime_effect")
    if to_status == "promoted":
        if not record["approved_by"] or not record["target_version"]:
            errors.append("promotion requires approved_by and target_version")
        for field in (
            "scope_reviewed", "counterexample_reviewed", "privacy_reviewed",
            "safety_reviewed", "misuse_risk_reviewed",
        ):
            if record[field] is not True:
                errors.append(f"promotion requires {field}: true")
        if not record["behavioral_tests_added"]:
            errors.append("promotion requires at least one behavioral test")
        if record["runtime_effect"] != "active":
            errors.append("promotion requires runtime_effect: active")
        if not record["source_session_closed"]:
            errors.append("promotion requires the origin session to be closed")
        if not record["review_session_id"]:
            errors.append("promotion requires review_session_id")
        elif record["review_session_id"] == record["origin_session_id"]:
            errors.append("promotion review_session_id must differ from origin_session_id")
    if to_status == "rolled_back":
        if not record["rollback_target"] or not record["rollback_reason"]:
            errors.append("rollback requires rollback_target and rollback_reason")
        if record["runtime_effect"] != "disabled":
            errors.append("rollback requires runtime_effect: disabled")
    if any(item.get("promotion_id") == record["promotion_id"] for item in history):
        errors.append("duplicate promotion_id")
    return errors


def append_promotion_record(path: Path, record: dict[str, Any]) -> None:
    candidate_record = copy.deepcopy(record)
    candidate_record.setdefault("skill_version", SKILL_VERSION)
    candidate_record.setdefault("skill_sha256", _skill_sha256())
    candidate_record.setdefault("reference_versions", {})
    candidate_record.setdefault("asset_hashes", [])
    candidate_record.setdefault("origin_session_id", "")
    candidate_record.setdefault("review_session_id", "")
    candidate_record.setdefault("source_session_closed", False)
    with _history_lock(path):
        pending_path = _pending_history_path(path)
        if pending_path.exists():
            pending = json.loads(pending_path.read_text(encoding="utf-8"))
            if not isinstance(pending, dict):
                raise DeveloperRuntimeError("pending promotion operation must be an object")
            _apply_pending_history(path, pending)
        history = _read_history(path)
        errors = validate_promotion_record(candidate_record, history)
        if errors:
            raise DeveloperRuntimeError("invalid promotion record: " + "; ".join(errors))
        statuses = [
            item.get("to_status")
            for item in history
            if item.get("candidate_id") == candidate_record.get("candidate_id")
        ]
        expected_from = statuses[-1] if statuses else None
        if candidate_record.get("from_status") != expected_from:
            raise DeveloperRuntimeError(
                f"candidate history expects from_status {expected_from!r}, got {candidate_record.get('from_status')!r}"
            )
        pending = {
            "operation": "append",
            "record": candidate_record,
            "line_sha256": hashlib.sha256(_history_line(candidate_record)).hexdigest(),
        }
        _atomic_json(_pending_history_path(path), pending)
        _apply_pending_history(path, pending)


def validate_promotion_history(path: Path) -> list[str]:
    with _history_lock(path):
        if _pending_history_path(path).exists():
            return ["pending promotion operation exists; call recover_promotion_history first"]
        try:
            history = _read_history(path)
        except DeveloperRuntimeError as exc:
            return [str(exc)]
        errors: list[str] = []
        prior: list[dict[str, Any]] = []
        for record in history:
            errors.extend(validate_promotion_record(record, prior))
            candidate = record.get("candidate_id")
            statuses = [item.get("to_status") for item in prior if item.get("candidate_id") == candidate]
            expected_from = statuses[-1] if statuses else None
            if record.get("from_status") != expected_from:
                errors.append(
                    f"candidate {candidate!r}: expected from_status {expected_from!r}"
                )
            prior.append(record)
        return sorted(set(errors))
