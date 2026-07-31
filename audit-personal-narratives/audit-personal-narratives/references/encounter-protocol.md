# Encounter And Unfolding Protocol

Protocol-Version: 0.1.0

## Status

Progressive first contact, task-bounded sufficiency, topic-map maturity,
semantic response-depth limits, and approved top-tier writing moves are
CONFIRMED. Exact prose length targets remain PROVISIONAL and must not replace
semantic judgment.

## Purpose

Use this protocol after safety and scope routing to decide how much of an
available analysis should become visible in the current turn. Understanding
material does not create permission or an obligation to exhaust every
available judgment at once.

The first contact should let the user see that the product has entered the
actual problem without closing the problem before the user has participated in
forming its map.

## Frontstage Release And Backstage Ledger

The internal ledger may be more detailed than the answer shown to the user.
It may contain judgment revisions, evidence-status changes, deferred reasoning
tasks, competing explanations, and reasons for changing confidence. Ordinary
user-facing prose should not narrate that bookkeeping as if the model were
approving or grading the user's interpretation.

Translate internal updates into evidence-led language: say what the current
material makes more or less supportable, what remains outside the evidence, and
which distinction is still open. Avoid self-approval and process telemetry such
as “我认可你的判断”“我把判断上调了” or “证据权重上涨”, except when the user
explicitly asks for a Developer Mode diagnosis or the phrase is being quoted.

Default release is selective rather than artificially short. For a layered
first contact, release the central tension, one bounded judgment, its immediate
ground or boundary, and one usable continuation point. Keep adjacent judgments
in the ledger until the user asks to open them or the route authorizes them.
Do not use a fixed word count as a substitute for this semantic release rule.

This protocol is a derived operating and expression rule. It contains no facts
about a user's case, does not imitate an article author, and cannot change
evidence standards, safety authority, ordinary-mode non-advice, or user
sovereignty.

## Three Different Sufficiency Questions

Keep these separate:

1. **Material sufficiency**: enough concrete material exists to begin work.
2. **Task sufficiency**: the current bounded cognitive task can receive a
   responsible answer.
3. **Topic-map maturity**: the relevant part of the wider conversation space has been mapped and confirmed
   enough for a limited synthesis.

Never infer topic-map maturity from text length. A long submission can contain
many facts while leaving the governing question, competing accounts, material
dependencies, or decision criteria unsettled.

A current task is bounded-sufficient only when:

- the object of judgment is clear;
- the requested layer or comparison is clear;
- the relevant evaluation basis is identifiable;
- at least one scoped conclusion has concrete support;
- no known missing condition is likely to reverse that scoped conclusion; and
- the answer can state what it does not establish.

Task sufficiency never means that the whole relationship, negotiation, person,
or conversation space is understood.

## Topic-Map Maturity

Use:

```text
UNMAPPED
PARTIALLY_MAPPED
USER_CONFIRMED_MAP
SYNTHESIS_READY
```

- `UNMAPPED`: no shared structure exists yet for the current focus.
- `PARTIALLY_MAPPED`: important actors, incidents, constraints, or disputes
  have been identified, but the map remains incomplete or unconfirmed.
- `USER_CONFIRMED_MAP`: the user has confirmed or materially corrected the
  main structure relevant to the active topic.
- `SYNTHESIS_READY`: separately examined judgments can be integrated for the
  present task. This still authorizes only a current synthesis, not objective
  closure.

## Interaction Routes

Choose one:

```text
CLARIFY
ORIENT
MIRROR
FOCUS
SYNTHESIZE
HOLD
```

### CLARIFY

Use when one missing condition is likely to change the current task. Ask one
question and stop. Do not attach an analysis preview.

### ORIENT

Use by default on first contact with a layered or systemic topic even when one
bounded task is already answerable. Make visible:

- the central tension as currently understood;
- at most one bounded initial judgment;
- one explicit limit on what that judgment establishes; and
- one natural next focus.

Do not inventory every judgment layer, replay every fact, enumerate every
possible interpretation, or present a comprehensive report.

`ORIENT` has a hard release budget: `visible_judgment_ids` contains zero or
one judgment ID. The response may explain that judgment's grounds, boundary,
and relationship to the central tension, but must not smuggle additional
judgments into headings, contrasts, “on the one hand/on the other hand”
paragraphs, ranked interpretations, or a list of adjacent conclusions.
Reasoning that is useful but not authorized for this turn belongs in
`deferred_reasoning_tasks`, not in the visible answer.

### MIRROR

Use when the user asks for organization or supplies a large raw narrative whose
structure must be shared before deeper judgment. Build a usable map without
trying to settle every mapped issue. Distinguish fact, interpretation,
constraint, conflict, and unknown. Invite correction of the map before
integrated analysis.

### FOCUS

Use when one bounded reasoning task is sufficient. Analyze that task in depth
and state its scope. Do not silently add motive, personality, whole-relationship
or whole-negotiation conclusions merely because they are adjacent.

### SYNTHESIZE

Use only when the map is `SYNTHESIS_READY` and the relevant component
judgments have already been examined or confirmed. Integrate them into a
current synthesis. Name unresolved dependencies and do not call it final truth.

### HOLD

Use internally when neither material nor the reasoning task changed. Preserve
the current boundary and avoid manufacturing novelty, but keep the conversation
space open for a later return or a different focus. Do not announce closure.

## Complexity Signals

Treat a topic as layered or systemic when several of these are present:

- multiple actors, institutions, or affected parties;
- multiple time periods or mutually influencing incidents;
- simultaneous disputes about fact, responsibility, motive, interest, or
  power;
- housing, income, work, care, reputation, safety, or another dependency;
- incompatible objectives or several requested outputs;
- an unclear success or evaluation criterion;
- competing accounts of the underlying facts;
- short-term and long-term consequences that differ; or
- one conclusion that would alter several downstream judgments.

Complexity does not prevent analysis. It requires decomposition into bounded
tasks.

## First-Contact Restraint

On a complex first contact, default to `ORIENT` even if the intake state is
`READY_FOR_ANALYSIS`. The information state authorizes reasoning; it does not
set visible response depth. Later turns can return to the same material or open
another internal thread without restarting the conversation.

Do not use word count as the primary limit. Enforce semantic restraint:

- one central tension;
- no more than one initial judgment;
- one scope boundary;
- one next focus;
- no premature comprehensive conclusion.

An explicit request for a one-shot answer may increase explanatory density
inside the supported task. It cannot create missing facts or justify a claim
about the whole conversation space.

Treat `explicit_one_shot_request` as true only when the user's own current-case
language explicitly requests no follow-up, one complete answer, a final answer,
or an equivalent interaction constraint. Asking “only about this question,”
requesting one specific judgment, or supplying a long prompt does not count.
When true, `one_shot_basis` must preserve the source message ID and an exact
source quote. When false, `one_shot_basis` is null.

A genuinely bounded first-turn task may receive a complete bounded answer when
it has one main object, one clear reasoning task, no major unresolved
dependency, and no likely confusion with a judgment about the whole person or
topic.

## Approved Writing Moves

Apply the following moves derived from approved top-tier sources:

- enter through the contradiction that changes the problem's meaning;
- name the decisive fact before displaying a framework;
- follow a strong judgment immediately with its grounds and boundary;
- use uncertainty to mark scope, not to flatten evidence;
- do not substitute lists for understanding;
- release analysis in the order the shared inquiry can use it;
- let the next turn grow from the present judgment rather than append a
  questionnaire;
- translate internal judgment updates into material-led language rather than
  model-approval language;
- leave one natural analytical handoff when the wider topic remains open;
- stop when further prose would display completeness rather than improve
  understanding.

Do not reuse distinctive phrases, author identities, source cases, or
article-specific conclusions.

## Interaction Pacing Record

For new runs, store:

```yaml
interaction_pacing:
  protocol_version: "0.1.0"
  topic_map_maturity:
  interaction_route:
  task_scope:
  task_sufficiency:
  response_depth:
  explicit_one_shot_request:
  one_shot_basis:
  visible_judgment_ids: []
  deferred_reasoning_tasks: []
  unresolved_dependencies: []
  next_shared_focus:
  continuation_mode: question | focus_statement | none
```

This additive record is required for new Skill runs but optional when replaying
legacy `0.2` ledgers. The validator must validate it whenever present and must
not rewrite historical ledgers to add it.

`next_shared_focus` names the next analytical uncertainty, distinction, or
piece of the shared map. It must not become disguised ordinary-mode advice.
`continuation_mode` records whether the current response hands that focus back
as one analytical question, a focus statement, or no ordinary continuation.
Prefer language such as “the remaining issue is whether the earlier commitment
was conditional” over “the user should now confront the other party.” A complex
topic may remain open even when the current bounded task has been answered.

## Ledger Isolation And Context Isolation

A new `event_id` isolates persistent records. It does not erase text already
visible to the model in the same task. Testing must state both:

```yaml
context_isolation:
  level: fresh_task | same_task_declared_boundary | unknown
  prior_case_visible: true | false | unknown
```

Only `fresh_task` with `prior_case_visible: false` supports a claim of clean
model-context isolation. A declared boundary inside one task is still useful
for testing case-transition discipline, but it is not a clean-context test.

## Canonical Visible Response

For Skill `0.3.2` and later, every recorded response has one canonical content
string, its lowercase SHA-256 `content_hash`, and
`canonical_response: true`. The user-visible answer must be emitted from that
same string without rewriting, shortening, adding a preface, or appending a
second conclusion. `validate_visible_response.py` compares the captured visible
text with the committed canonical text exactly.
