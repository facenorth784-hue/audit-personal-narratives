#!/usr/bin/env python3
"""Transactional local ledger primitives for the 0.4.0 Skill host contract.

This module deliberately does not call a model.  The host supplies PASS_ONE
proposals and PASS_TWO responses; this code only enforces persistence,
validation, replay, and the read-only boundary between them.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

try:
    import fcntl
except ImportError:  # pragma: no cover - exercised on Windows CI
    fcntl = None  # type: ignore[assignment]

import validate_event_logs
import validate_records
import validate_topic_ledger


LOG_FILES = {
    "messages": "messages.jsonl",
    "revisions": "revisions.jsonl",
    "responses": "responses.jsonl",
    "developer_feedback": "developer-feedback.jsonl",
}
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class LedgerError(RuntimeError):
    """Raised when a ledger operation would violate the runtime contract."""


def _json_bytes(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        .encode("utf-8")
    )


def _event_path(root: Path, event_id: str) -> Path:
    if not SAFE_ID_RE.fullmatch(event_id):
        raise LedgerError("event_id must contain only letters, numbers, dot, underscore, or hyphen")
    root = root.expanduser().resolve()
    path = (root / event_id).resolve()
    if os.path.commonpath((str(root), str(path))) != str(root) or path.parent != root:
        raise LedgerError("event_id escapes the ledger root")
    return path


def _atomic_write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="wb", dir=path.parent, prefix=f".{path.name}.", delete=False
    ) as handle:
        temporary = Path(handle.name)
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)
    # POSIX permits opening a directory and fsyncing it to make the rename
    # durable. Windows does not expose directories through os.open in the
    # same way, so the directory-fsync step must be skipped there; the file
    # itself has already been flushed before os.replace.
    if os.name != "nt":
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = _json_bytes(record) + b"\n"
    with path.open("ab") as handle:
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(path, 0o600)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LedgerError(f"cannot read {path.name}: {exc}") from exc
    if not isinstance(value, dict):
        raise LedgerError(f"{path.name} must contain a JSON object")
    return value


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise LedgerError(f"{path.name}:{line_number}: invalid JSON: {exc}") from exc
        if not isinstance(value, dict):
            raise LedgerError(f"{path.name}:{line_number}: record must be an object")
        records.append(value)
    return records


class Ledger:
    """A single major-topic ledger with append-only streams and atomic state."""

    def __init__(self, path: Path):
        self.path = path.expanduser().resolve()
        if not self.path.is_dir():
            raise LedgerError(f"ledger directory does not exist: {self.path}")
        self.state_path = self.path / "state.json"
        self.pending_path = self.path / ".pending-commit.json"
        self.operation_pending_path = self.path / ".pending-operation.json"
        self.lock_path = self.path / ".ledger.lock"

    @classmethod
    def create(cls, root: Path, event_id: str, state: dict[str, Any]) -> "Ledger":
        path = _event_path(root, event_id)
        if path.exists():
            raise LedgerError(f"ledger already exists: {path}")
        candidate = copy.deepcopy(state)
        candidate.update(
            record_type="event_state",
            schema_version="0.2",
            event_id=event_id,
            state_version=1,
        )
        errors: list[str] = []
        validate_records.validate_event_state(candidate, errors)
        if errors:
            raise LedgerError("invalid initial state: " + "; ".join(errors))
        path.mkdir(parents=True, mode=0o700)
        ledger = cls(path)
        _atomic_write(ledger.state_path, _json_bytes(candidate) + b"\n")
        return ledger

    @contextmanager
    def _exclusive(self) -> Iterator[None]:
        self.lock_path.touch(mode=0o600, exist_ok=True)
        with self.lock_path.open("r+") as handle:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            else:
                import msvcrt

                handle.seek(0)
                if handle.read(1) == "":
                    handle.seek(0)
                    handle.write("0")
                    handle.flush()
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                if fcntl is not None:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                else:
                    import msvcrt

                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)

    def state(self) -> dict[str, Any]:
        return _read_json(self.state_path)

    def state_hash(self) -> str:
        return hashlib.sha256(self.state_path.read_bytes()).hexdigest()

    def snapshot(self) -> tuple[dict[str, Any], str]:
        return copy.deepcopy(self.state()), self.state_hash()

    def turn_commit(self, turn_id: str) -> dict[str, Any] | None:
        """Return the committed turn metadata, if this ledger has seen it."""
        if not turn_id:
            raise LedgerError("turn_id must be a non-empty string")
        history = self.state().get("turn_history", [])
        if not isinstance(history, list):
            raise LedgerError("state.json turn_history must be a list")
        for item in history:
            if isinstance(item, dict) and item.get("turn_id") == turn_id:
                return copy.deepcopy(item)
        return None

    def turn_message(self, turn_id: str) -> dict[str, Any] | None:
        """Return the input bound to a turn, if a new-format message exists."""
        if not turn_id:
            raise LedgerError("turn_id must be a non-empty string")
        matches = [
            item for item in self.messages() if item.get("turn_id") == turn_id
        ]
        if len(matches) > 1:
            raise LedgerError(f"multiple user messages are bound to turn_id: {turn_id}")
        return copy.deepcopy(matches[0]) if matches else None

    def _event_id(self) -> str:
        event_id = self.state().get("event_id")
        if not isinstance(event_id, str) or not event_id:
            raise LedgerError("state.json has no valid event_id")
        return event_id

    def _records(self, name: str) -> list[dict[str, Any]]:
        return _read_jsonl(self.path / LOG_FILES[name])

    def messages(self) -> list[dict[str, Any]]:
        return self._records("messages")

    def responses(self) -> list[dict[str, Any]]:
        return self._records("responses")

    def _append_unique(self, name: str, record: dict[str, Any]) -> None:
        identity = {
            "messages": "message_id",
            "revisions": "revision_id",
            "responses": "response_id",
            "developer_feedback": "feedback_id",
        }[name]
        for item in self._records(name):
            if item.get(identity) != record.get(identity):
                continue
            if item != record:
                raise LedgerError(
                    f"conflicting duplicate {name} record: {record.get(identity)}"
                )
            return
        _append_jsonl(self.path / LOG_FILES[name], record)

    def _operation_line(self, record: dict[str, Any]) -> bytes:
        return _json_bytes(record) + b"\n"

    def _repair_pending_tail(self, name: str, record: dict[str, Any]) -> None:
        """Remove only a non-record tail left by an interrupted JSONL append."""
        path = self.path / LOG_FILES[name]
        if not path.exists() or path.stat().st_size == 0:
            return
        raw = path.read_bytes()
        if raw.endswith(b"\n"):
            return
        line = self._operation_line(record)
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
        raise LedgerError(
            f"cannot recover incomplete {name} log tail; pending record does not match"
        )

    def _apply_pending_operation(self, pending: dict[str, Any]) -> None:
        name = pending.get("log")
        record = pending.get("record")
        if name not in LOG_FILES or not isinstance(record, dict):
            raise LedgerError("invalid pending operation")
        expected_line_hash = pending.get("line_sha256")
        actual_line_hash = hashlib.sha256(self._operation_line(record)).hexdigest()
        if expected_line_hash != actual_line_hash:
            raise LedgerError("pending operation line hash does not match record")
        self._repair_pending_tail(name, record)
        identity = {
            "messages": "message_id",
            "revisions": "revision_id",
            "responses": "response_id",
            "developer_feedback": "feedback_id",
        }[name]
        existing = self._records(name)
        for item in existing:
            if item.get(identity) != record.get(identity):
                continue
            if item != record:
                raise LedgerError(
                    f"conflicting duplicate {name} record: {record.get(identity)}"
                )
            self.operation_pending_path.unlink(missing_ok=True)
            return
        _append_jsonl(self.path / LOG_FILES[name], record)
        persisted = self._records(name)
        if not any(item == record for item in persisted):
            raise LedgerError(f"pending {name} record was not persisted")
        self.operation_pending_path.unlink(missing_ok=True)

    def _append_durable(self, name: str, record: dict[str, Any]) -> None:
        if self.operation_pending_path.exists():
            raise LedgerError("pending operation exists; call recover() first")
        identity = {
            "messages": "message_id",
            "revisions": "revision_id",
            "responses": "response_id",
            "developer_feedback": "feedback_id",
        }[name]
        for item in self._records(name):
            if item.get(identity) != record.get(identity):
                continue
            if item != record:
                raise LedgerError(
                    f"conflicting duplicate {name} record: {record.get(identity)}"
                )
            return
        pending = {
            "operation": "append",
            "log": name,
            "record": record,
            "line_sha256": hashlib.sha256(self._operation_line(record)).hexdigest(),
        }
        _atomic_write(self.operation_pending_path, _json_bytes(pending) + b"\n")
        self._apply_pending_operation(pending)

    def append_user_message(
        self,
        message_id: str,
        content: str,
        *,
        turn_id: str | None = None,
        mode: str = "TOPIC_AUDIT",
        safety_sensitive: bool = False,
        capture_mode: str = "verbatim_user_input",
        source_artifact_id: str | None = None,
    ) -> dict[str, Any]:
        if not message_id or not isinstance(content, str):
            raise LedgerError("message_id and content are required")
        turn_id = turn_id or message_id
        record = {
            "record_type": "user_message",
            "schema_version": "0.2",
            "event_id": self._event_id(),
            "message_id": message_id,
            "skill_version": validate_event_logs.CURRENT_SKILL_VERSION,
            "mode": mode,
            "safety_sensitive": safety_sensitive,
            "capture_mode": capture_mode,
            "content": content,
            "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        }
        if source_artifact_id is not None:
            if not source_artifact_id:
                raise LedgerError("source_artifact_id must be a non-empty string")
            record["source_artifact_id"] = source_artifact_id
        if not turn_id:
            raise LedgerError("turn_id must be a non-empty string")
        record["turn_id"] = turn_id
        errors: list[str] = []
        validate_event_logs.validate_record(
            record, 1, errors, expected_type="user_message", seen_ids=set()
        )
        if errors:
            raise LedgerError("invalid user message: " + "; ".join(errors))
        with self._exclusive():
            for existing in self._records("messages"):
                if existing.get("turn_id") != turn_id:
                    continue
                if existing.get("message_id") != message_id:
                    raise LedgerError(
                        f"conflicting message_id for turn_id: {turn_id}"
                    )
            self._append_durable("messages", record)
        return record

    def _validate_candidate_ledger(
        self,
        state: dict[str, Any],
        revisions: list[dict[str, Any]],
        *,
        response: dict[str, Any] | None = None,
        feedback: dict[str, Any] | None = None,
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="ledger-validate-") as directory:
            candidate = Path(directory) / self.path.name
            # The lock belongs to the live ledger and may be held by this
            # process. It is not part of the JSONL candidate being validated
            # and cannot be copied reliably on Windows.
            shutil.copytree(
                self.path,
                candidate,
                ignore=shutil.ignore_patterns(
                    ".ledger.lock", ".pending-commit.json", ".pending-operation.json"
                ),
            )
            _atomic_write(candidate / "state.json", _json_bytes(state) + b"\n")
            for revision in revisions:
                _append_jsonl(candidate / LOG_FILES["revisions"], revision)
            if response is not None:
                _append_jsonl(candidate / LOG_FILES["responses"], response)
            if feedback is not None:
                _append_jsonl(candidate / LOG_FILES["developer_feedback"], feedback)
            errors = validate_topic_ledger.validate_ledger(
                candidate,
                allow_incomplete=response is None and feedback is None,
            )
            if errors:
                raise LedgerError("candidate ledger is invalid: " + "; ".join(errors))

    def _apply_pending(self, pending: dict[str, Any]) -> None:
        state = pending["state"]
        revisions = pending.get("revisions", [])
        existing_ids = {
            item.get("revision_id") for item in self._records("revisions")
        }
        missing_revisions = [
            revision
            for revision in revisions
            if revision.get("revision_id") not in existing_ids
        ]
        self._validate_candidate_ledger(state, missing_revisions)
        for revision in missing_revisions:
            self._append_unique("revisions", revision)
        _atomic_write(self.state_path, _json_bytes(state) + b"\n")
        self.pending_path.unlink(missing_ok=True)

    def recover(self) -> bool:
        with self._exclusive():
            recovered = False
            if not self.pending_path.exists():
                pending = None
            else:
                pending = _read_json(self.pending_path)
                self._apply_pending(pending)
                recovered = True
            if self.operation_pending_path.exists():
                operation = _read_json(self.operation_pending_path)
                self._apply_pending_operation(operation)
                recovered = True
            return recovered

    def commit_pass_one(
        self,
        proposal: dict[str, Any],
        revisions: list[dict[str, Any]],
        *,
        turn_id: str | None = None,
        message_id: str | None = None,
        message_content_hash: str | None = None,
    ) -> dict[str, Any]:
        with self._exclusive():
            if self.pending_path.exists():
                raise LedgerError("pending commit exists; call recover() first")
            current = self.state()
            turn_fingerprint = hashlib.sha256(
                _json_bytes({"proposal": proposal, "revisions": revisions})
            ).hexdigest()
            turn_history = current.get("turn_history", [])
            if not isinstance(turn_history, list):
                raise LedgerError("state.json turn_history must be a list")
            if turn_id is not None:
                if not turn_id:
                    raise LedgerError("turn_id must be a non-empty string")
                for item in turn_history:
                    if not isinstance(item, dict) or item.get("turn_id") != turn_id:
                        continue
                    if item.get("fingerprint") != turn_fingerprint:
                        raise LedgerError(f"conflicting retry for turn_id: {turn_id}")
                    if message_id is not None and item.get("message_id") not in {
                        None,
                        message_id,
                    }:
                        raise LedgerError(f"conflicting message_id for turn_id: {turn_id}")
                    if message_content_hash is not None and item.get("content_hash") not in {
                        None,
                        message_content_hash,
                    }:
                        raise LedgerError(f"conflicting input for turn_id: {turn_id}")
                    if item.get("state_version") != current.get("state_version"):
                        raise LedgerError(
                            f"turn_id {turn_id} was committed before a later turn"
                        )
                    return copy.deepcopy(current)
            candidate = copy.deepcopy(proposal)
            candidate.update(
                record_type="event_state",
                schema_version="0.2",
                event_id=current["event_id"],
                state_version=current["state_version"] + 1,
            )
            if turn_id is not None:
                candidate["turn_history"] = [
                    *turn_history,
                    {
                        "turn_id": turn_id,
                        "fingerprint": turn_fingerprint,
                        "state_version": candidate["state_version"],
                        **({"message_id": message_id} if message_id is not None else {}),
                        **(
                            {"content_hash": message_content_hash}
                            if message_content_hash is not None
                            else {}
                        ),
                    },
                ]
            normalized_revisions = []
            for revision in revisions:
                item = copy.deepcopy(revision)
                item.update(
                    record_type="revision",
                    schema_version="0.2",
                    event_id=current["event_id"],
                    state_version=candidate["state_version"],
                )
                if turn_id is not None and message_id is not None:
                    item["turn_id"] = turn_id
                normalized_revisions.append(item)
            self._validate_candidate_ledger(candidate, normalized_revisions)
            pending = {"state": candidate, "revisions": normalized_revisions}
            _atomic_write(self.pending_path, _json_bytes(pending) + b"\n")
            self._apply_pending(pending)
            return copy.deepcopy(candidate)

    def append_response(self, response: dict[str, Any]) -> str:
        with self._exclusive():
            state_before = self.state_hash()
            record = copy.deepcopy(response)
            record.update(
                record_type="response",
                schema_version="0.2",
                event_id=self._event_id(),
                state_version=self.state()["state_version"],
            )
            existing = {
                item.get("response_id"): item for item in self._records("responses")
            }
            if record.get("response_id") in existing:
                if existing[record["response_id"]] != record:
                    raise LedgerError(
                        f"conflicting duplicate responses record: {record['response_id']}"
                    )
                return state_before
            self._validate_candidate_ledger(self.state(), [], response=record)
            self._append_durable("responses", record)
            if self.state_hash() != state_before:
                raise LedgerError("PASS_TWO mutated state.json")
            return state_before

    def append_feedback(self, feedback: dict[str, Any]) -> None:
        with self._exclusive():
            record = copy.deepcopy(feedback)
            record.update(
                record_type="developer_feedback",
                schema_version="0.2",
                event_id=self._event_id(),
            )
            existing = {
                item.get("feedback_id"): item
                for item in self._records("developer_feedback")
            }
            if record.get("feedback_id") in existing:
                if existing[record["feedback_id"]] != record:
                    raise LedgerError(
                        "conflicting duplicate developer_feedback record: "
                        f"{record['feedback_id']}"
                    )
                return
            self._validate_candidate_ledger(self.state(), [], feedback=record)
            self._append_durable("developer_feedback", record)

    def validate(self, *, allow_incomplete: bool = False) -> list[str]:
        return validate_topic_ledger.validate_ledger(
            self.path, allow_incomplete=allow_incomplete
        )

    def replay(self) -> dict[str, Any]:
        return {
            "event_id": self._event_id(),
            "state_sha256": self.state_hash(),
            "state": self.state(),
            "messages": self._records("messages"),
            "revisions": self._records("revisions"),
            "responses": self._records("responses"),
            "developer_feedback": self._records("developer_feedback"),
        }
