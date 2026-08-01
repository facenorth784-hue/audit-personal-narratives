# Runtime Record Contract

## Intake Decision Record

Version `0.2.2` adds a lightweight first-pass response path without replacing
the existing `0.2` ledger schema. A direct intake response must be appended to
`responses.jsonl` and contain:

```json
{
  "response_stage": "intake_gate",
  "information_state": "NEEDS_ONE_QUESTION",
  "active_reasoning_task": "bounded semantic task",
  "key_missing_condition": "one condition",
  "question_rationale": "why it changes the judgment",
  "question_slot": "one atomic lowercase alphanumeric semantic slot",
  "single_question": "exactly one user-visible question",
  "soul_core_version": "0.2.2",
  "second_pass_invoked": false
}
```

The corresponding full user input must already exist in `messages.jsonl`.
`READY_FOR_MIRROR` and `READY_FOR_ANALYSIS` commit before second pass.
`PASS_TWO` must not alter the committed state snapshot. `NO_MATERIAL_CHANGE`
does not force a new state version or knowledge reload.

Model routing metadata may record `fast_low_cost`, `full_reasoning`, or
`same_model_fallback`. It describes host execution and never relaxes the two
permission stages.

An intake question is deliberately narrower than ordinary prose: one line, one
question mark, no clause separator, no coordinated interrogative, and one
atomic `question_slot`. Validators can reject obvious composites; the
first-pass model remains responsible for semantic single-slot truthfulness.

Leaving `safety_check_pending` is an append-only state transition.
`safety_check_pending -> none` is valid only when the revision has
`reason: safety_check_resolved_safe` and
`resolution_source: explicit_current_safety`, linked by `message_id` to the
user's explicit answer. Evasive answers and subject changes must leave the
state pending. Clear danger moves to `active`.

## Interaction Pacing Record

Version `0.3.2` extends the backward-compatible `interaction_pacing` object for new
event states. Historical `0.2` ledgers may omit it; new runs must include it.
Validators check the object whenever present and must not rewrite old ledgers.
Skill `0.4.1` adds the optional-compatible `continuation_mode` field to new
records so the host can distinguish an analytical handoff from a bounded answer
with no ordinary continuation.

Skill `0.5.0` adds an optional-compatible voice binding to new response and
state-pacing records. The binding records whether the response used no voice
package (first pass, intake, safety, or unchanged material) or the derived
unified base voice plus one controlled expression mode (ordinary second pass).
The package is language style only: it cannot supply case evidence, facts,
author identity, signature phrases, or ordinary-mode action advice.

```json
{
  "protocol_version": "0.1.0",
  "topic_map_maturity": "PARTIALLY_MAPPED",
  "interaction_route": "ORIENT",
  "task_scope": "one bounded question inside the conversation space",
  "task_sufficiency": "bounded_sufficient",
  "response_depth": "orientation",
  "explicit_one_shot_request": false,
  "one_shot_basis": null,
  "visible_judgment_ids": ["J001"],
  "deferred_reasoning_tasks": ["compare the remaining competing accounts"],
  "unresolved_dependencies": [],
  "next_shared_focus": "one natural continuation point",
  "continuation_mode": "focus_statement"
}
```

For Skill `0.5.0` and later, response records also carry:

```json
{
  "voice_profile": "unified_base",
  "expression_mode": "encounter_restraint",
  "voice_load_policy": "derived_base_and_mode",
  "voice_asset_ids": ["voice.unified-base", "voice.controlled-modes"],
  "voice_asset_hashes": ["lowercase sha256", "lowercase sha256"],
  "voice_versions": {
    "voice.unified-base": "0.1.0",
    "voice.controlled-modes": "0.1.0"
  }
}
```

Zero-load routes must use `voice_profile: "none"`,
`expression_mode: "none"`, `voice_load_policy: "none"`, and empty ID,
hash, and version collections. `unified_base` requires exactly one base
profile and one controlled mode. These fields record the host's deterministic
load decision; they do not prove that a model followed the language rules.

Skill `0.5.1` adds explicit input provenance. New `user_message` records carry
`skill_version` and a `capture_mode`: `verbatim_user_input`,
`imported_transcript`, `developer_synthetic`, or `summary_only`. The stored
content and its UTF-8 hash remain the exact submitted string. A summary can be
kept as context, but it cannot silently replace the source material;
`imported_transcript` and `summary_only` records therefore name a
`source_artifact_id`. Historical records may omit these fields under their
original version.

New ordinary responses also expose `continuation_text` and
`continuation_target` whenever `continuation_mode` is open. The continuation
text must be an exact substring of visible content and point to an analytical
focus (`focus`, `evidence`, `interpretation`, `constraint`, `goal`, or
`competing_explanation`), not an instruction to act. `continuation_mode: none`
uses null continuation fields. If a model forgets to expose an already-open
focus, the host may add one short focus sentence; it must not close the whole
conversation space because one local conclusion was reached.
In ordinary mode, obvious direct-action wording in the released answer is also
rejected; safety responses are governed by their separate safety contract.

Require these route-depth pairs:

```text
CLARIFY     -> question_only
ORIENT      -> orientation
MIRROR      -> structured_mirror
FOCUS       -> bounded_analysis
SYNTHESIZE  -> integrated_synthesis
HOLD        -> boundary_hold
```

`ORIENT` permits at most one `visible_judgment_ids` entry. Every entry resolves
to the committed state. If `explicit_one_shot_request` is true,
`one_shot_basis.source_message_id` must resolve to `messages.jsonl` and
`source_quote` must be an exact substring of that message. The boolean records
an explicit interaction request, not merely a narrow question.

`continuation_mode` is one of `question`, `focus_statement`, or `none`. For a
new complex `ORIENT`, `MIRROR`, or `FOCUS` turn with a non-null
`next_shared_focus`, `none` is allowed only for an explicit one-shot request or
a genuinely bounded task. `question` and `focus_statement` must name an
analytical focus, not an action the user should take.

`SYNTHESIZE` additionally requires `topic_map_maturity: SYNTHESIS_READY` and
`task_sufficiency: integration_sufficient`. An explicit one-shot request never
relaxes those requirements.

For new response records, also store `interaction_route` and `response_depth`
so replay can distinguish available reasoning from visible release depth.

Canonical response commits are append-only and idempotent by `response_id`.
Retrying the same exact record returns the existing content; a different record
with the same identity is rejected. The visible text must be that exact
committed content, not a shortened or rewritten copy.

## Status

This file defines the replaceable `0.2` ENGINEERING_PROPOSAL for local runtime records. It implements confirmed constraints about source traceability, separate ledgers, two-pass immutability, safety locks, and append-only history. It does not decide whether a claim is semantically true, whether evidence is strong enough, or whether an OPEN product rule should be promoted.

## Contents

1. Ledger layout
2. Canonical record types
3. Commit order
4. Cross-file invariants
5. Validation commands
6. Failure behavior

## Ledger Layout

Use one directory for one persistent conversation space:

```text
workbench/runtime/events/<event_id>/
├── messages.jsonl
├── state.json
├── revisions.jsonl
├── responses.jsonl
└── developer-feedback.jsonl
```

Use UTF-8. Keep JSONL files append-only. Put one complete JSON object on each non-empty line.

## Canonical Record Types

Use `schema_version: "0.2"` and the same non-empty `event_id` in every record.

| File | `record_type` | Identity |
| --- | --- | --- |
| `messages.jsonl` | `user_message` | `message_id` |
| `state.json` | `event_state` | `event_id` + `state_version` |
| `revisions.jsonl` | `revision` | `revision_id` |
| `responses.jsonl` | `response` | `response_id` |
| `developer-feedback.jsonl` | `developer_feedback` | `feedback_id` |

Store `reference_versions` as an object from Reference ID to version. Store
`asset_hashes` as a list of lowercase SHA-256 strings. For each `user_message`,
compute `content_hash` from the exact UTF-8 bytes of its `content` field.
For Skill `0.3.2` and later, each response also stores the SHA-256 of its exact
`content` and `canonical_response: true`. An ordinary second-pass response
records `"Encounter Protocol": "0.1.0"` in `reference_versions`.

New `0.3.2` Skill runs keep `schema_version: "0.2"` for ledger compatibility
and add the pacing fields above. Do not infer their absence in historical logs
as a failed historical run.

Set each revision's `revision_scope` to:

```text
judgment   change one of the five judgment layers
state      change operational mode, safety, stage, routing, retention, or Developer Mode fields
```

A `judgment` revision uses `judgment_id`, `affected_layer`, and the evidence/dispute transition fields. A `state` revision uses `action: STATE_UPDATE`, a non-empty `affected_fields` list, and partial `from_state` / `to_state` objects. Do not create an event-layer judgment merely to record a safety or mode transition.

Mapping-valued `from_state` and `to_state` entries are recursive partial
snapshots: every recorded operational key must agree with the committed state,
but omitted keys need not be repeated. Explanatory `rationale` prose is not an
operational state invariant and may be normalized at commit time. Use dotted
leaf names in `affected_fields` when exact scalar equality is required.

Use the candidate lifecycle enum:

```text
candidate
reviewed
accepted
rejected
promoted
rolled_back
```

Do not use `approved` as a candidate lifecycle state. Use `approved` only for a Reference or topic dossier that is permitted in normal routing.

## Commit Order

For each user turn:

1. Append the complete input to `messages.jsonl`.
2. Run first-pass analysis without producing a visible answer.
3. Validate the first-pass proposal against the previous committed state and source messages.
4. Append accepted revision records to `revisions.jsonl`.
5. Atomically replace `state.json` with the validated new state.
6. Snapshot or hash the committed state before the second pass.
7. Run the second pass as read-only.
8. Verify that the committed state hash did not change.
9. Commit the complete canonical answer with
   `scripts/commit_canonical_response.py`.
10. Emit the returned canonical string unchanged as the user-visible answer.
11. When a transcript capture exists, compare it with
    `scripts/validate_visible_response.py`.

The first version may use a temporary sibling file followed by an atomic rename for `state.json`. Do not overwrite an append-only log. Do not append a response if the state or ledger contract fails.

## Cross-File Invariants

Require:

- one `event_id` across the directory;
- unique identities within each log;
- every response and revision `message_id` to resolve to `messages.jsonl`;
- every judgment-scope revision `judgment_id` to resolve to the committed state unless the revision is the `CREATE` record that introduces it in the same state version;
- every state-scope revision to name only fields it changes and never masquerade as a five-layer judgment;
- chained state-scope revisions to carry forward the last recorded value for each affected field;
- the latest state-scope revision for the current state version to agree with the committed value of each affected field;
- every evidence source message ID and quotation to resolve to the exact source input;
- every judgment evidence reference to resolve to a committed evidence object;
- nondecreasing state versions in revisions and responses;
- no response state version greater than the committed state;
- safety-sensitive messages and responses to use safety markers consistent with the state;
- `active` or `waiting_for_explicit_reentry` safety states to disable ordinary routing and Developer Mode;
- response routing to match the committed stage and safety constraints;
- the state hash before and after the second pass to be identical.
- when interaction pacing is present, its route and depth to agree;
- when voice fields are present, their zero-load/derived-package invariants to agree;
- `integrated_synthesis` to require a synthesis-ready topic map;
- new response pacing fields to agree with the committed pacing state.
- true one-shot requests to resolve to an exact current-case source quote;
- `ORIENT` to expose no more than one committed judgment ID;
- Skill `0.3.2+` response hashes to match exact content and use
  `canonical_response: true`;
- ordinary second-pass `0.3.2+` responses to record Encounter Protocol `0.1.0`;
- captured user-visible text to equal the selected canonical response exactly.

Treat a missing optional log as an empty stream only before the first record of that type. Once present, it must contain at least one valid record.

## Validation Commands

Run:

```text
python scripts/validate_event_logs.py <jsonl files...>
python scripts/validate_records.py <state.json and retrospective files...>
python scripts/validate_topic_ledger.py <topic-ledger-directory>
python scripts/validate_visible_response.py <responses.jsonl> <visible-answer.txt>
```

For a second-pass immutability check:

```text
python scripts/validate_topic_ledger.py <topic-ledger-directory> \
  --pre-state <state-before-pass-two.json> \
  --post-state <state.json>
```

Use `tests/test_contracts.py` for deterministic regression coverage.

Static artifact checks can prove that supplied before/after snapshots are identical; they cannot independently prove wall-clock execution order. Treat actual `LOCAL_COMMIT` sequencing as an orchestration invariant. Do not describe snapshot equality alone as cryptographic or external proof that the commit occurred before generation.

## Failure Behavior

On any validation failure:

- preserve the last valid committed state;
- do not generate or append a normal second-pass answer;
- do not silently coerce legacy records into the current schema;
- report the smallest actionable contract error;
- keep failed test artifacts in the workbench;
- require an explicit migration into a new run directory rather than rewriting historical runs.
