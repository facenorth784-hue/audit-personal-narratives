# Version History

## 0.3.0 - Transactional runtime implementation

- Added a standard-library local ledger adapter for PASS_ONE, LOCAL_COMMIT, and PASS_TWO.
- Added atomic state replacement, append-only record writes, pending-commit recovery, replay, and path-boundary checks.
- Centralized runtime schema constants and added a unified deterministic validation command.
- Added non-destructive legacy ledger inspection and clean-environment CI configuration.
- Added schema-generated runtime templates and drift checks.
- Added durable pending operations for all JSONL streams, partial-tail recovery, deterministic load plans, and host-side two-pass orchestration.
- Added full ledger CLI writes, Developer Mode retrospective generation, append-only promotion history, and a synthetic 0.3.0 E2E harness.
- Added an executable behavioral matrix runner that parses all 42 canonical cases and runs 21 deterministic hard-contract scenarios in fresh ledgers.
- Added cross-platform clean-install CI coverage for Ubuntu, macOS, and Windows.
- Added Developer Mode ledger prevalidation, runtime Skill/reference/Asset version binding, and locked promotion-history appends.

## 0.1.9 - Canonical testing and acceptance protocol

- Added four-layer release testing: deterministic contracts, scenario behavior, version replay, and human experience review.
- Defined hard failures for safety, evidence, routing, topic isolation, two-pass integrity, promotion, and rollback.
- Added relative cost checks, human review dimensions, a canonical test-record template, and an on-demand testing Reference.
- Kept all first-phase tests Codex-only with fresh local topic ledgers.

## 0.1.8 - Candidate promotion and rollback protocol

- Formalized candidate status transitions and promotion gates in Developer Mode.
- Required scope, counterexample, boundary, privacy, safety, misuse-risk, behavioral-test, version, and explicit approval checks.
- Added append-only rollback semantics that preserve prior records and response replay context.
- Updated promotion templates, open questions, and behavioral cases.

## 0.1.7 - Developer Mode transition and diagnostic protocol

- Required explicit Developer Mode entry and exit transitions with message IDs.
- Added mixed-input stream separation and one-question ambiguity handling.
- Defined concise Developer Mode diagnostics without private chain-of-thought exposure.
- Added Developer Mode state, visibility, feedback metadata, validation, and behavioral cases.

## 0.1.6 - Retention and export decisions

- Added explicit `retention_decision` values for safety-sensitive traces.
- Defaulted safety retention to `review_required` without claiming automatic time-based deletion.
- Excluded safety raw text from ordinary exports and required explicit user authorization to include it.
- Added retention fields to state, retrospective, validation, and behavioral-test records.

## 0.1.5 - Safety-sensitive local trace policy

- Preserved complete safety-mode inputs and responses locally for first-phase testing.
- Added `safety_sensitive` and `safety_retention` markers with explicit Developer Mode access and no cross-topic reuse.
- Added retention behavior to runtime templates, validators, and safety tests while leaving deletion, export, and duration open.

## 0.1.4 - Explicit safety re-entry lock

- Required explicit user re-entry after immediate-safety or emotional-stabilization routing.
- Prevented calm wording, subject changes, or continued detail from automatically resuming topic analysis.
- Disabled Catalog, topic Reference, Asset, and Developer Mode analysis while re-entry is pending.
- Added safety state, re-entry source tracking, validation, and behavioral cases.

## 0.1.3 - One-major-topic conversation boundary

- Changed the runtime scope from one concrete event to one major topic per conversation.
- Allowed multiple separately marked concrete incidents under the same topic for task-relevant pattern analysis.
- Added a distinct `TOPIC_AUDIT` mode label and preserved `event_id` as the compatible internal topic-ledger identifier.
- Changed product versioning to base-ten carry, so `0.0.9` is followed by `0.1.0`.

## 0.1.2 - Task-relative sufficiency and no-change stop rule

- Defined minimum `partial` and task-relative `sufficient` meanings for event, impact, pattern, knowledge, and motive.
- Allowed analysis when the active task's required layers are ready without requiring all five layers to be sufficient.
- Limited cross-turn accumulation to material changes and tracked non-material turns separately.
- Stopped repeated questions, inference expansion, and Asset reloads when neither material nor the reasoning task changes.
- Added runtime fields, validation rules, and behavioral cases for stage readiness and no-change handling.

## 0.1.1 - Information-sufficiency and staged knowledge loading

- Added semantic information-sufficiency and interaction-stage gates before Catalog, Reference, and Asset loading.
- Defaulted sparse `COLLECTING` turns to no knowledge loading, with at most one lightweight intake Reference when necessary.
- Restricted Asset content to concrete reasoning tasks in `ANALYZING`, with section-first loading and explicit load rationale logging.
- Updated routing, Asset policy, runtime templates, product decisions, and behavioral acceptance cases.

## 0.1.0 - Knowledge judgment layer

- Added `knowledge` as a fifth judgment layer between repeated pattern and motive.
- Separated what an actor was told or had an opportunity to know from what the actor intended.
- Kept power asymmetry and real-world costs as independent context variables.
- Updated the formal Skill, state model, topic dossier, fixture, and behavioral acceptance case.

## 0.0.9 - Three-example pattern threshold

- Required at least three relatively independent concrete examples for a supported pattern judgment.
- Required variation by time, setting, or consequence.
- Excluded repeated retellings of one event and examples that do not indicate the same behavior pattern.
- Added the topic-dossier threshold and behavioral test.

## 0.0.8 - Dual-axis judgment state

- Split judgment state into `evidence_status` and `dispute_status`.
- Allowed a judgment to remain evidentially supported while actively disputed.
- Converted `DOWNGRADE` from a current state into a revision action.
- Updated event fixtures, revision templates, validators, and behavioral tests.

## 0.0.7 - Local event trace and replayability

- Confirmed local persistence of complete first-phase user inputs and second-pass responses.
- Separated source messages, current state, revisions, responses, and Developer Mode feedback.
- Added append-only JSONL templates and a deterministic log validator.
- Preserved event isolation and excluded personal traces from the stable Skill.

## 0.0.6 - Chinese SKILL.md and progressive disclosure

- Rewrote the formal SKILL.md body in Chinese.
- Kept structured enums, IDs, and schema fields in English.
- Added a bilingual trigger description.
- Consolidated core routing in SKILL.md while keeping detailed policies in on-demand Reference files.
- Kept concision as a design goal without an absolute line-count limit.

## 0.0.5 - Automatic text preflight and two-stage Asset review

- Added automatic UTF-8 plain-text, per-file, batch-size, and hash preflight.
- Made Codex responsible for capacity handling and safe internal batch splitting.
- Confirmed first-stage manifest review before deeper summaries, section maps, and Reference candidates.

## 0.0.4 - Version scope separation

- Confirmed global Skill versioning for product-wide behavior changes.
- Confirmed independent Reference versions for routing-rule changes.
- Confirmed content hashes as the identity mechanism for original Assets without Asset sub-versions.

## 0.0.3 - Reference routing and Asset library protocol

- Defined Reference, Asset, and Catalog as separate layers.
- Limited routing to one primary Reference plus at most two dependencies at total depth two.
- Extended response exemplars to internal understanding and paraphrase in both usage modes.
- Kept sentence and paragraph reuse restricted to explicitly triggered `reference_asset` permission.
- Removed original-source, author, copyright, and licensing fields from Asset metadata.
- Added routing, library, and metadata templates without importing long content.

## 0.0.2 - Layered intake and context variables

- Added brief, layer-by-layer questioning while information is insufficient.
- Added full parsing of large raw user narratives before further questions.
- Added power asymmetry and real-world costs as core analysis variables.
- Added provisional first-topic dossier and related behavioral tests.

## 0.0.1 - Initial Codex-only development baseline

- Established pure Codex execution for both internal passes.
- Deferred DeepSeek and external container integration.
- Established local per-event ledger storage in the workbench.
- Established Developer Mode as an internal Skill mode.
- Added initial safety routing, topic-dossier, retrospective, and promotion scaffolding.

Future product, rule, structure, or behavior modifications must increment the version by `0.0.1` and record the reason and affected files here.
