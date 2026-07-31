# Developer Mode

## 0.2.2 Soul Correction Rule

External Agent anomalies enter Developer Mode as immutable reproduction
packets, not as immediate Soul edits. First reproduce the behavior, then
separate implementation, routing, documentation, model-variance, and host
capability causes. Every accepted correction requires a regression test.

Ordinary engineering repairs that preserve an already confirmed rule may be
implemented without a new product decision. Any change to value direction,
ordinary-mode advice authority, safety authority, product scope, Soul/tool
membership, or publication permissions returns to the product owner.

## Status

The separation of interaction streams, explicit entry and exit, concise diagnostic visibility, post-test retrospective drafts, human-reviewed promotion, workbench isolation, internal execution, and safety override is CONFIRMED. Example commands, exact retrospective record fields, and their automation remain ENGINEERING_PROPOSAL.

## Contents

1. Status
2. Purpose
3. Interaction streams
4. Session workflow
5. Retrospective package
6. Knowledge promotion
7. Invariants
8. Cross-Agent review

## Purpose

Use Developer Mode when the product owner explores a real topic while also evaluating and evolving the product. Treat it as an internal control layer of the Skill that exposes diagnostics and accepts product annotations; do not treat it as a second personality or an external application.

## Interaction Streams

Keep these streams distinct:

- Topic exploration: the user's actual major topic and current topic state.
- Interaction experience: where the user felt accurately mirrored, pressured, misunderstood, opened, defended, stabilized, or deprived of agency.
- System diagnosis: classifications, judgment proposals, reference routing, mode transitions, and response failures.
- Product decisions: confirmed changes to rules, schemas, prompts, or scope.
- Research candidates: topic insights, assets, exemplars, and behavioral tests that require review.

Persist topic-mode user input and user-visible answers in the topic's local logs for first-phase testing. Persist interaction experience and product feedback separately in `developer-feedback.jsonl`; do not merge the two logs during retrospective generation.

Treat records marked `safety_sensitive: true` as explicit-access material. An ordinary retrospective may record that safety routing and state transitions occurred, but must not quote or display the sensitive raw input or response unless the product owner explicitly requests safety-trace review. Explicit access never permits cross-topic reuse, promotion into an Asset, or packaging into the stable Skill.

### Entry And Exit

Enter only after an explicit product-control request such as `进入开发者模式`, `这只是产品反馈`, or `我们讨论 Skill 规则`. Set `developer_mode_state: active`, `mode: DEVELOPER_MODE`, `diagnostic_visibility: developer`, and record the transition message ID.

Exit only after an explicit request such as `退出开发者模式` or `回到议题探索`. Set `developer_mode_state: inactive`, `mode: TOPIC_AUDIT`, and `diagnostic_visibility: standard`. Do not infer entry or exit from a user's tone, criticism, or a single mention of the product.

When one message mixes topic material and product feedback, segment it and route each segment separately. When the intended stream is genuinely ambiguous, set `developer_transition: clarify` and ask one short clarification question; do not put the ambiguous text into either ledger as settled evidence.

In Developer Mode, expose concise diagnostics rather than private chain-of-thought: current mode and Skill version, input classification, information delta, affected judgment layers, safety state, routing/load decision, and candidate status. Keep ordinary user responses at `diagnostic_visibility: standard`.

When reviewing an ordinary answer, diagnose frontstage release separately from
backstage reasoning. Record whether internal judgment updates leaked into
approval or process language, whether the answer released more than the route
allowed, and whether a non-action `next_shared_focus` was handed back. Do not
turn these observations into a stable rule change in the same exploration turn.

Accept explicit natural-language transitions such as:

```text
进入开发者模式
回到议题探索
进入交互复盘
这只是产品反馈，不属于当前议题
把这一点记为议题洞见候选
把这段转成测试案例候选
```

When intent is ambiguous, ask whether the statement belongs to the current topic, is an independent new topic, or is product review before changing state.

## Session Workflow

1. Select or create one topic dossier.
2. Record the exploration objective and current Skill version.
3. Run one conversation-space exploration without changing stable rules mid-session.
4. Capture topic state, interaction experience, and system diagnosis separately.
5. End or pause the topic exploration before beginning product review.
6. Generate a retrospective package.
7. Create candidates for rules, references, assets, insights, and tests.
8. Review candidates separately and record approval or rejection.
9. Record an explicit retention decision for any safety-sensitive trace; do not infer deletion or preservation from session completion.
10. Apply approved changes in a new version and rerun relevant tests.

For the first Codex-only version, execute both passes in the same Skill invocation and write the local topic ledger between them. Do not call another model as a hidden substitute for either pass.

## Retrospective Package

Include:

- session and topic identifiers;
- Skill and reference versions;
- topic-state snapshot;
- interaction experience observations;
- system successes and failures;
- mode and routing issues;
- frontstage release, backstage leakage, and continuation quality;
- candidate insights and counterexamples;
- proposed product changes;
- candidate tests;
- privacy or retention decisions;
- unresolved questions.

Treat the retrospective as a draft. Do not automatically promote its contents.

Use the workbench templates as starting structures when they are available. Use `../scripts/validate_records.py` for JSON runtime records; keep YAML workbench templates human-reviewable until their schemas are formally approved.

## Knowledge Promotion

Use this lifecycle:

```text
raw_observation
-> candidate
-> reviewed
-> accepted | rejected
-> promoted
```

Require each candidate to state:

- source and provenance;
- proposed claim or change;
- topic and scope;
- what it explains;
- what it cannot establish;
- counterexamples and boundary conditions;
- misuse risk;
- privacy treatment;
- target destination;
- product-owner decision.

### Promotion Gate And Rollback

Do not promote a candidate from the same exploration turn in which it was created. Before `promoted`, require:

- a bounded scope and target destination;
- counterexamples and boundary conditions;
- privacy/de-identification review;
- safety and misuse-risk review;
- at least one relevant behavioral test for a rule, Reference, Asset, prompt, or schema change;
- explicit product-owner approval and the target Skill/Reference/content version.

Use the global Skill version for core behavior, the independent Reference version for routing-rule changes, and `asset_id + content_hash` for Asset identity. A promotion must state which versioning path it uses.

Use `promotion-record.yaml` for each status transition. A rejection remains in history and is not silently deleted. Rollback appends a new record with `to_status: rolled_back`, identifies the disabled version and rollback target, and leaves prior records and response version context unchanged. Normal runtime loads only the currently promoted, non-rolled-back target.

Permit promotion targets:

```text
core policy
topic reference
asset
style exemplar
prompt rule
state schema
behavioral test
open question
```

Never use one personal topic or incident as automatic cross-topic doctrine. Abstract and de-identify approved material before promotion.

## Invariants

- Let safety routing override Developer Mode.
- Do not let product feedback alter the topic evidence state.
- Do not let topic emotion alter product-rule status.
- Do not modify stable rules during the same exploration session.
- Preserve rejected and superseded decisions in the promotion history.
- Keep raw sessions and personal data outside the publishable Skill.
- Keep safety-sensitive traces out of default Developer Mode inspection and all cross-topic reuse.
- Load only promoted knowledge during normal runtime.

## Cross-Agent Review

When the product owner returns an output from another Agent, read
[cross-agent-audit.md](cross-agent-audit.md). Grade the audit from the artifacts
actually supplied, preserve the original output, and keep case correction,
system attribution, and stable change candidates separate. Do not describe
input/output-only review as full compatibility, and do not change stable rules
from one anomaly without the normal approval and regression gates.
