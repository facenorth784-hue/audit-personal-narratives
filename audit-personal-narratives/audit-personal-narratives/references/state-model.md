# Event State Model

## 0.2.2 Intake Gate Addendum

Before detailed state mutation, `PASS_ONE` must commit one semantic information
state:

- `NEEDS_ONE_QUESTION`
- `READY_FOR_MIRROR`
- `READY_FOR_ANALYSIS`
- `NO_MATERIAL_CHANGE`

Only the middle two states authorize `PASS_TWO`. Store `active_reasoning_task`,
`material_delta`, `key_missing_condition`, `single_question`,
`question_slot`, `second_pass_required`, and `second_pass_load_profile` as explicit fields or in
an append-only intake decision record. Do not store a numeric confidence score.

Determine sufficiency against the user's explicit active reasoning task. Do not
silently downgrade that task to a lower layer merely because a mirror is
possible. Two bounded incidents plus an explicit pattern question therefore
remain `NEEDS_ONE_QUESTION`; they do not become `READY_FOR_MIRROR` unless the
user asked for a mirror or the agreed interaction stage itself requires one.

The compact topic state keeps the active topic and task, known facts, stated
feelings and goals, disputed explanations, bounded supported judgments,
unknowns, power/resources/exit conditions, previously asked questions, and
message/source pointers. It never replaces the original message log.

When `NEEDS_ONE_QUESTION`, save `response_stage: intake_gate`,
`second_pass_invoked: false`, the Soul Core version, the missing condition, why
it matters, and exactly one question. When `NO_MATERIAL_CHANGE`, do not raise
the state version merely because the input repeats a prior claim.

## 0.3.2 Interaction Pacing Addendum

Keep the four information states unchanged for backward compatibility. Add a
separate `interaction_pacing` object for new runs:

```yaml
interaction_pacing:
  protocol_version: "0.1.0"
  topic_map_maturity: UNMAPPED | PARTIALLY_MAPPED | USER_CONFIRMED_MAP | SYNTHESIS_READY
  interaction_route: CLARIFY | ORIENT | MIRROR | FOCUS | SYNTHESIZE | HOLD
  task_scope: non-empty bounded description
  task_sufficiency: insufficient | bounded_sufficient | integration_sufficient
  response_depth: question_only | orientation | structured_mirror | bounded_analysis | integrated_synthesis | boundary_hold
  explicit_one_shot_request: true | false
  one_shot_basis: {source_message_id, source_quote} | null
  visible_judgment_ids: []
  deferred_reasoning_tasks: []
  unresolved_dependencies: []
  next_shared_focus: string | null
  continuation_mode: question | focus_statement | none
```

The information state answers whether the current task can proceed. Interaction
pacing answers how much of the available reasoning should become visible now.
`READY_FOR_ANALYSIS` never implies `integrated_synthesis`.

Require `SYNTHESIS_READY` and `integration_sufficient` for
`SYNTHESIZE` / `integrated_synthesis`. An explicit one-shot request does not
override this gate. A complex first contact normally uses `ORIENT`, including
when a bounded task is already sufficient.

Under `ORIENT`, `visible_judgment_ids` has a hard maximum of one. Every ID must
resolve to a committed judgment. Store useful but withheld analytical work in
`deferred_reasoning_tasks`; do not convert it into additional visible
conclusions.

When `explicit_one_shot_request` is true, `one_shot_basis` must resolve to a
current-case source message and preserve an exact quote that explicitly asks
for no follow-up, a one-pass complete answer, a final answer, or an equivalent
interaction constraint. A bounded question alone does not satisfy this rule.

Treat this as an additive record for the existing `0.2` schema. Validate it
whenever present; permit its absence only when replaying a historical ledger.

## Status

Source separation, five judgment layers, task-relative information sufficiency, local revision, non-evidentiary repetition, local persistence, dual-axis judgment state, and revision history are CONFIRMED. Field names and record shapes are ENGINEERING_PROPOSAL. Exact judgment-support criteria remain OPEN.

## Contents

1. Status
2. Source objects
3. Judgment layers
4. Input classification
5. Material change
6. Context variables
7. Information sufficiency and routing load
8. Local persistence
9. Judgment states
10. Revision and convergence
11. Open protocol questions

## Source Objects

Track each material item with a stable ID, source message, verbatim quote when needed, normalized content, type, status, creation version, and review version.

Use source types such as:

```text
USER_REPORTED_OBSERVATION
USER_QUOTED_STATEMENT
USER_PROVIDED_MATERIAL
USER_CONFIRMED_SUMMARY
INDEPENDENT_EXAMPLE
USER_INFERENCE
SYSTEM_HYPOTHESIS
DISPUTED_HYPOTHESIS
UNKNOWN
CONFLICTING_REPORT
```

Require every quotation to exist in the source input. Do not multiply evidence by storing the same event, restatement, or interpretation as separate independent items.

## Judgment Layers

Maintain separate judgments for:

1. Event: whether a specific behavior was reported.
2. Impact: what feeling, loss, constraint, or consequence the user reports.
3. Pattern: whether relatively independent examples support repetition.
4. Knowledge: what the actor was told, had a reasonable opportunity to know, or remains unable to know from current material.
5. Motive: what the actor intended or wanted.

Keep `knowledge` separate from `motive`: evidence that an actor knew a boundary or consequence does not by itself establish intent, and an unknown motive does not erase a supported knowledge judgment. Permit asymmetric states. Strong support for behavior, impact, repetition, or knowledge does not establish a unique motive.

Responsibility and explanation are important product dimensions, but their formal objects and transition rules remain OPEN. Until approved, express them only as scoped hypotheses tied to specific choices, constraints, and causal contributions. Do not assign global moral responsibility.

## Input Classification

Split a message into segments and apply multiple labels when needed:

```text
NEW_EVIDENCE
FACT_CORRECTION
GROUNDED_COUNTERARGUMENT
USER_CONFIRMATION
DISPUTE_WITHOUT_SUPPORT
REPETITION
AMBIGUOUS_RESPONSE
USER_REFUSAL
NEW_INCIDENT_CANDIDATE
NEW_TOPIC_CANDIDATE
EXPLICIT_SAFETY_REENTRY
RESTATEMENT_REQUEST
DEVELOPER_FEEDBACK
INSIGHT_CANDIDATE
ASSET_CANDIDATE
```

Never place `DEVELOPER_FEEDBACK`, `INSIGHT_CANDIDATE`, or `ASSET_CANDIDATE` into the topic ledger as topic evidence. Treat `NEW_INCIDENT_CANDIDATE` as eligible material only after locating it in the current conversation space; a `NEW_TOPIC_CANDIDATE` may open an internal thread in that same space rather than forcing a new user conversation.

## Material Change

Allow these inputs to change the current topic state:

- a new concrete event, detail, quotation, record, or relatively independent example;
- an explicit factual correction;
- a grounded counterexample;
- a new consequence, constraint, cost, or result;
- confirmation or denial of a key premise.

Do not treat repetition, stronger language, a demand for belief, a model association, a similar asset, or a rewritten answer as new evidence.

Track mention count separately from independent evidence count.

## Context Variables

Track these variables when the material makes them relevant:

- boundary existence and how it was communicated;
- actor opportunity to know the boundary;
- behavior before and after boundary communication;
- relative independence of repeated examples;
- power asymmetry, dependency, authority, and resource control;
- emotional, relational, material, and safety costs;
- constraints on the user's available choices.

For a pattern-layer judgment, require at least three relatively independent concrete examples before setting `evidence_status` to `supported`. Each example must differ by at least one of time, setting, or consequence; must not be a repeated telling of the same event; and must point to the same behavior pattern. Fewer than three examples can support incident-level judgments but cannot verify a supported pattern.

Do not infer an asymmetry from identity categories alone. Tie it to the reported relationship, resources, authority, dependency, consequences, or capacity to exit.

When the user sends a large raw narrative, parse the full input before asking for more. Preserve source fragments, merge semantic duplicates, and identify the single missing variable most likely to change the current judgment.

## Information Sufficiency And Routing Load

Treat `safety_state` as an override of interaction stage and information sufficiency. Use `none`, `active`, `waiting_for_explicit_reentry`, or `reentered_by_user`; pair `active` and `waiting_for_explicit_reentry` with `safety_mode` set to `IMMEDIATE_SAFETY` or `EMOTIONAL_STABILIZATION`. Require `safety_reentry_message_id` only for `reentered_by_user`.

While safety state is `active` or `waiting_for_explicit_reentry`, require all routing access to be `none` and do not update ordinary topic judgments from the safety response. Resume topic analysis only from an `EXPLICIT_SAFETY_REENTRY` source message and only when that message contains no higher-priority safety signal.

While safety re-entry is pending, set `developer_mode_state: inactive` and `diagnostic_visibility: standard`; entering Developer Mode again requires a new explicit request after safety re-entry.

Track semantic sufficiency separately for `event`, `impact`, `pattern`, `knowledge`, and `motive` using `insufficient`, `partial`, or `sufficient`. These values control what the system can responsibly analyze; they are not confidence scores and do not require every layer to become sufficient.

Apply these minimum meanings:

| Layer | `partial` | `sufficient` for the current task |
| --- | --- | --- |
| `event` | A concrete behavior is reported but important anchoring detail remains unclear. | The reported actor or relationship and behavior bound one event well enough to examine it; exact time or setting may remain unknown when it does not change the task. |
| `impact` | At least one feeling, loss, constraint, or consequence is reported. | The effect and its relevant current consequence are clear enough for the active task. |
| `pattern` | One or two plausibly related examples exist. | At least three relatively independent examples vary by time, setting, or consequence and indicate the same behavior pattern. |
| `knowledge` | A communication, boundary, cue, or opportunity-to-know clue exists. | Current material contains a concrete report of notice, acknowledgment, repeated communication, or another task-relevant basis for knowledge. |
| `motive` | The user states a motive inference or limited indirect clues exist. | Current material permits only a bounded working judgment after alternatives are considered; never represent it as externally verified private intent. |

Treat sufficiency as task-relative. Require a bounded event, an explicit `active_reasoning_task`, and sufficient material for the layers that task actually depends on before entering `ANALYZING`. Do not require pattern sufficiency for an event-level task. Do require the three-example threshold when the active task asks whether a repeated pattern is supported.

Do not use `information_sufficiency: sufficient` as a claim that the whole
major topic is complete. It means only that the committed `active_reasoning_task`
has enough material for a bounded answer.

Set overall `information_sufficiency` and stage as follows:

- `insufficient` / `COLLECTING`: no concrete event anchor exists for the current task; ask one high-value question.
- `partial` / `STRUCTURED_MIRROR`: a bounded event and preliminary impact or constraint can be mirrored, while one or more task-relevant variables remain open.
- `sufficient` / `ANALYZING`: the event is bounded, `active_reasoning_task` is explicit, and the layers required by that task meet their minimum condition.
- `CONVERGED`: the current task has received its bounded answer and further expansion would require new material or a new task. Do not use this stage merely because the system is stuck.

Treat power asymmetry and real-world costs as conditional required checks rather than judgment layers. When employment, housing, money, caregiving, authority, safety, or exit capacity is implicated, inspect the relevant constraint before offering action-oriented analysis. Otherwise leave the variable unknown without forcing another question.

Track the current interaction stage as one of:

```text
COLLECTING
STRUCTURED_MIRROR
ANALYZING
CONVERGED
```

Track topic-map maturity and response depth separately through
`interaction_pacing`. `CONVERGED` means that the current bounded task has
received its answer. It never means that the whole conversation space,
relationship, negotiation, or person has been fully resolved.

Choose interaction routes as follows:

- `CLARIFY`: one material missing condition; use `question_only`.
- `ORIENT`: first contact with a layered or systemic topic; use `orientation`.
- `MIRROR`: shared structure must precede deeper judgment; use
  `structured_mirror`.
- `FOCUS`: one bounded task is sufficient; use `bounded_analysis`.
- `SYNTHESIZE`: the map is `SYNTHESIS_READY` and integration is sufficient;
  use `integrated_synthesis`.
- `HOLD`: no material or task change; use `boundary_hold`.

Store unresolved conditions that affect the wider topic in
`unresolved_dependencies` even when they do not block the current bounded task.
Use `next_shared_focus` to preserve one natural analytical continuation point
without turning the response into a questionnaire or an instruction about what
the user should do. `continuation_mode` records whether that point is handed
back as one analytical question, a focus statement, or no ordinary continuation.
It does not authorize action advice and does not mean that the wider topic is
closed when the current task is answered.

For every topic state and append-only message/response record, store a `safety_retention` or `safety_sensitive` marker. A safety trace uses `trace_policy: complete_local`, `developer_mode_access: explicit_only`, and `cross_topic_reuse: false`. A normal trace uses the same complete local policy with `developer_mode_access: normal`; it never inherits safety content from another topic.

Use `retention_decision` values `not_applicable`, `review_required`, `keep_local`, `delete_raw_keep_structure`, or `delete_topic_all`. Safety traces default to `review_required`. Ordinary exports use `export_policy: exclude_safety_by_default`; including safety raw text requires an explicit user request. Do not claim automatic time-based deletion in the first-phase Skill.

Record each knowledge-loading decision in `routing_load` with `catalog_access`, `reference_access`, `asset_load_policy`, `estimated_input_bytes`, and `rationale`. In `COLLECTING`, require no Catalog, Reference, or Asset access. In `STRUCTURED_MIRROR`, use only Soul Core and generic mirror rules: no Catalog, Soul Reference, or Asset access. Do not infer sufficiency from text length alone.

The fixed encounter protocol is an operating and expression rule, not a topic
Reference or Asset. It may be read for `ORIENT` and `MIRROR` while Catalog,
Soul Reference, and Asset access remain `none`.

Accumulate sufficiency across turns when `information_delta.classification` is `material` or when the active reasoning task changes. Treat new facts, corrections, grounded counterarguments, consequences, constraints, new questions, and explicit requests to revisit a judgment as meaningful continuation; treat repetition, stronger wording, and unsupported dispute as `non_material`. Reset `no_material_change_streak` when the task changes or material is added.

When no material change and no new reasoning task exist, preserve the committed state, do not ask the same question again, and do not reload Asset content. This is an internal pause, not a user-visible closure. A new reasoning task reopens the relevant thread even when it adds no new fact. Move to `CONVERGED` only when the current task has been answered; it never resolves the conversation space.

## Local Persistence

Store one persistent conversation-space ledger under `workbench/runtime/events/<event_id>/` with separate files. Keep `event_id` as the first-phase internal ledger identifier for compatibility; the ledger may contain multiple internal threads and separately marked concrete incidents:

- `messages.jsonl`: complete user inputs in topic mode, including message IDs and content hashes;
- `state.json`: the currently committed topic state;
- `revisions.jsonl`: append-only judgment and state revisions;
- `responses.jsonl`: complete second-pass responses with the versions and assets used;
- `developer-feedback.jsonl`: product feedback and interaction-experience notes that are not topic evidence.

Append raw input before first-pass analysis. Require every evidence quotation and source message ID to resolve to `messages.jsonl`.

Write product feedback only to `developer-feedback.jsonl`. Never let it change topic evidence unless the user explicitly returns to topic mode and provides an incident correction.

After local commit, write the second-pass response to `responses.jsonl` with
`skill_version`, `state_version`, `interaction_stage`, `interaction_route`,
`response_depth`, `routing_load`, `reference_versions`, `asset_hashes`,
`content_hash`, and `canonical_response: true`. Emit that canonical content
unchanged as the visible answer so Developer Mode can reproduce both the
reasoning context and the actual product experience.

Keep all topic-ledger files local. Do not package them into the stable Skill and do not read them across major topics.

## Judgment States

Store evidence and dispute on separate axes.

Use these `evidence_status` values without inventing numeric confidence:

- `provisional`: a concrete basis exists, but important premises or alternatives remain open.
- `supported`: the current layer has enough material to serve as a stable working judgment.
- `unresolved`: conflict or missing information currently prevents resolution.
- `superseded`: a more precise judgment replaces the earlier wording while preserving history.
- `not_supported`: current material does not support the proposition; this does not prove it false.

Use these `dispute_status` values:

- `undisputed`: no active user dispute is recorded.
- `disputed`: the user contests the judgment or its wording.

A judgment can be both `supported` and `disputed`. Dispute alone does not change evidential support.

Use revision actions rather than additional current states:

```text
CREATE
SUPPORT
DISPUTE
DOWNGRADE
RESOLVE
SUPERSEDE
```

`DOWNGRADE` must transition the evidence axis to a valid current state such as `provisional`, `unresolved`, or `not_supported`; never store `downgraded` as the current value.

The exact layer-specific transition criteria remain OPEN. In the first version, Codex validates the first-pass proposal and commits it locally under `workbench/runtime/events/<event_id>/state.json`; do not require a separate program layer. Treat the committed JSON as the current topic state, not as externally verified truth. Use [runtime-contract.md](runtime-contract.md) for the replaceable `0.2` record shapes, commit order, and cross-file checks.

Use `../scripts/validate_records.py` to check initial JSON event-state and retrospective records. Treat the validator as an engineering aid, not as the authority that decides semantic truth or judgment strength. Run it before a permitted second pass.

## Revision And Convergence

Apply a correction only to affected layers. Preserve the prior state, reason, source IDs, affected layer, and version.

If a user disputes a judgment without a concrete basis, set `dispute_status` to `disputed`, preserve `evidence_status`, identify the layer of disagreement, ask for one specific correction or source, and avoid repeatedly defending the system.

Store a reasoning fingerprint:

```json
{
  "premises": [],
  "inferences": [],
  "conclusions": [],
  "uncertainties": [],
  "next_question": null
}
```

Stop expanding when no new premise, event material, correction, grounded objection, consequence, constraint, or reasoning task changes the analysis. Do not repeat a question the user declined or cannot answer. Do not blame the user for repetition.

## Open Protocol Questions

- Define exact transition criteria for all judgment states.
- Define how independent examples are detected and reviewed.
- Define responsibility and explanation objects.
- Define finer-grained event completion and thread reopening only if real runs show that the lighter conversation-space model is insufficient.
- Evaluate and revise the `0.2` engineering contract for Codex validation and local commit without treating it as a product decision.
- Decide whether any nonnumeric strength labels are needed.
- Calibrate ambiguous edge cases between `partial` and `sufficient` through Developer Mode tests without changing the confirmed minimum meanings silently.
