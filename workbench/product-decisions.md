# Product Decisions

Status legend:

- `CONFIRMED`: explicitly accepted as a product constraint.
- `PROVISIONAL`: accepted direction requiring testing or parameter calibration.
- `OPEN`: not decided; do not promote into a final product rule.
- `DEFERRED`: intentionally postponed.
- `ENGINEERING_PROPOSAL`: replaceable implementation proposal.

## Confirmed Baseline

### First-Phase Delivery

- `CONFIRMED` Deliver a pure Codex Skill first; do not require a separate application or external runtime.
- `CONFIRMED` Execute both analysis passes inside Codex, with a local ledger commit between them.
- `CONFIRMED` Do not call DeepSeek in the first phase.
- `CONFIRMED` Store topic ledgers locally under the project workbench, separate from the stable Skill package; one topic ledger may contain multiple separately marked incidents relevant to that topic.
- `CONFIRMED` Keep Developer Mode internal to the Skill.
- `CONFIRMED` Start at version `0.0.1`; increment the final numeric component by one for each later product, rule, structure, or behavior modification, carrying in base ten (`0.0.9` -> `0.1.0`).
- `CONFIRMED` Write the formal SKILL.md body in Chinese, keep structured enums and field names in English, and use a bilingual frontmatter description.
- `CONFIRMED` Keep SKILL.md concise through progressive disclosure without enforcing an absolute line-count limit.
- `CONFIRMED` Test releases through deterministic contracts, scenario behavior, version replay, and product-owner experience review.
- `CONFIRMED` Treat safety continuation, automatic safety re-entry, evidence/Asset contamination, premature pattern support, cross-topic evidence, second-pass mutation, same-session promotion, and destructive rollback as hard failures.
- `CONFIRMED` Use relative knowledge-loading cost checks until real runs establish an absolute baseline; do not save cost by dropping safety or evidence constraints.

### Product Vision

- `CONFIRMED` Address major topics that exceed the user's existing coping toolbox.
- `CONFIRMED` Provide a structured third-party mirror and container rather than an emotional companion or substitute other.
- `CONFIRMED` Help recover observation, interpretation, boundary, choice, and action space from relationships, events, or structures that have constrained them.
- `CONFIRMED` Offer competing narratives only when grounded; use language to correct narrative distortion without seizing interpretive authority.
- `CONFIRMED` Treat full life audit as a long-term vision; keep the first version to one major topic per conversation.

### Runtime Architecture

- `CONFIRMED` Use a two-pass design with programmatic validation and state commit between passes.
- `CONFIRMED` Let the first pass propose structured state updates and reference routing.
- `CONFIRMED` Let the second pass read committed state and generate the user response without changing the ledger.
- `CONFIRMED` Keep evidence source-linked, versioned, locally revisable, and distinct from repetition or model inference.
- `CONFIRMED` Separate event, impact, repeated pattern, knowledge, and motive judgments.
- `CONFIRMED` Add `knowledge` as a distinct judgment layer for what an actor was told, had an opportunity to know, or remains unknown; do not merge it with motive.
- `CONFIRMED` Permit brief, layer-by-layer questions while material is insufficient; ask at most one high-value question per turn by default.
- `CONFIRMED` Place an information-sufficiency gate before Catalog, Reference, and Asset loading; use semantic sufficiency rather than text length alone.
- `CONFIRMED` In `COLLECTING`, default to no Catalog, Reference, or Asset content; allow at most one lightweight `intake_only` Reference without Assets when a topic-specific question is necessary.
- `CONFIRMED` In `STRUCTURED_MIRROR`, permit rule-only Reference loading but no Asset content; load selected Asset sections only after a concrete reasoning task exists in `ANALYZING`.
- `CONFIRMED` Evaluate information sufficiency relative to the active reasoning task; do not require all judgment layers to be sufficient before analysis.
- `CONFIRMED` Use concrete reported behavior as the event anchor, reported consequences as impact material, the three-example rule for pattern sufficiency, concrete notice or opportunity-to-know material for knowledge, and only bounded working judgments for motive.
- `CONFIRMED` Accumulate sufficiency across turns only from new facts, corrections, grounded counterarguments, consequences, or constraints; repetition and stronger wording do not increase sufficiency.
- `CONFIRMED` Treat power asymmetry and real-world costs as conditional required checks when the event implicates dependency, authority, safety, resources, or exit capacity.
- `CONFIRMED` Stop expanding, repeating questions, and reloading Assets when no material change or new reasoning task exists; preserve the current limit without declaring the event resolved.
- `CONFIRMED` Expect large raw user inputs and parse them into source-linked semantic segments before requesting more information.
- `CONFIRMED` Include power asymmetry and real-world costs as core analysis variables.

### User Relationship

- `CONFIRMED` Avoid sycophancy, mechanical opposition, false balance, shame, diagnosis, and decision substitution.
- `CONFIRMED` Maintain humane language without claiming private feelings or dependency-forming companionship.
- `CONFIRMED` Treat self-transcendence as a possible direction, not a moral requirement.

### Developer Mode

- `CONFIRMED` Implement Developer Mode as an outer control layer.
- `CONFIRMED` Enter and exit Developer Mode only through explicit product-control language; do not infer transitions from tone or criticism.
- `CONFIRMED` Segment mixed topic/product messages, ask one clarification question when stream ownership is ambiguous, and keep ambiguous text out of settled evidence.
- `CONFIRMED` Show concise diagnostics in Developer Mode without exposing private chain-of-thought; keep ordinary responses at standard diagnostic visibility.
- `CONFIRMED` Require scope, counterexample, boundary, privacy, safety, misuse-risk, behavioral-test, target-version, and explicit product-owner review before promoting a candidate.
- `CONFIRMED` Keep rejected and superseded candidates in history; perform rollback by appending a record that disables the promoted version without rewriting prior records or response version context.
- `CONFIRMED` Separate topic exploration, interaction experience, system diagnosis, product decisions, and research candidates.
- `CONFIRMED` Generate a retrospective draft after tests; do not promote it automatically.
- `CONFIRMED` Require abstraction, counterexample review, privacy treatment, and product-owner approval before cross-topic reuse.
- `CONFIRMED` Maintain topic dossiers for approved research topics.
- `CONFIRMED` Keep the stable Skill separate from the development workbench and personal event data.
- `CONFIRMED` Let safety routing override Developer Mode.

### Reference And Asset Library

- `CONFIRMED` Treat Reference as a routing rule, Asset as content, and Catalog as an index.
- `CONFIRMED` Load one primary Reference and at most two dependency References.
- `CONFIRMED` Keep total Reference recursion depth at two levels.
- `CONFIRMED` Let精品中的精品 assets inform internal understanding, judgment posture, language, argument progression, and paraphrase in both usage modes.
- `CONFIRMED` Permit sentence and paragraph-structure reuse only when an explicitly triggered `reference_asset` permission allows it.
- `CONFIRMED` Never apply Asset cases, people, facts, or conclusions to the user's event.
- `CONFIRMED` Do not add original source, author, copyright, or licensing fields to Asset metadata.
- `PROVISIONAL` Load at most two cognitive sources and one response exemplar per second pass, with a combined raw-text soft limit of 128 KiB.
- `CONFIRMED` Use the global Skill version for product-wide changes, independent Reference versions for routing-rule changes, and content hashes rather than Asset sub-versions for original text identity.
- `CONFIRMED` Let Codex handle capacity preflight and safe splitting for product-owner plain-text batches.
- `CONFIRMED` Use a two-stage Asset review: first manifest and classification, then deeper summaries, section maps, and Reference candidates after approval.
- `CONFIRMED` Persist complete first-phase user inputs and second-pass responses locally for source verification, replay, and testing.
- `CONFIRMED` Separate raw topic messages, current state, revisions, responses, and Developer Mode feedback into distinct topic-local files.
- `CONFIRMED` Keep local topic traces outside the stable Skill and prohibit cross-topic reuse.
- `CONFIRMED` Preserve complete safety inputs and safety responses locally for first-phase testing, mark them `safety_sensitive`, restrict Developer Mode access to explicit requests, and prohibit cross-topic reuse.
- `CONFIRMED` Default safety retention to `review_required`; support explicit `keep_local`, `delete_raw_keep_structure`, and `delete_topic_all` decisions.
- `CONFIRMED` Exclude safety raw text from ordinary exports; include it only after an explicit user request.
- `CONFIRMED` Do not claim or simulate automatic time-based deletion in the first-phase Skill.
- `CONFIRMED` Store evidential support and user dispute as independent judgment axes.
- `CONFIRMED` Keep `disputed` outside the evidence-status enum and allow supported judgments to remain disputed.
- `CONFIRMED` Treat `DOWNGRADE` as a revision action that transitions to another evidence status, not as a current judgment status.
- `CONFIRMED` Require at least three relatively independent concrete examples to support a pattern-layer judgment.
- `CONFIRMED` Require each pattern example to differ by time, setting, or consequence, reject repeated retellings of one event, and require all examples to indicate the same behavior pattern.
- `PROVISIONAL` Use `none`, `selected_sections`, and rare `full_text` as Asset loading policies; calibrate stage thresholds and token budgets through Developer Mode tests.

### Safety Direction

- `CONFIRMED` Add a distinct emotional support mode for extreme low mood or inability to continue ordinary analysis.
- `CONFIRMED` Stop ordinary analysis when the user reports immediate danger, violence, or severe harm.
- `CONFIRMED` Do not automatically return from `IMMEDIATE_SAFETY` or `EMOTIONAL_STABILIZATION`; require an explicit user statement of current safety and intent to resume the topic.
- `CONFIRMED` Keep Catalog, topic Reference, Asset, and Developer Mode analysis disabled while safety re-entry is pending.
- `CONFIRMED` Decline substantive analysis outside approved boundaries and direct the user toward social or professional support.
- `PROVISIONAL` Use a conservative limited safety-routing implementation during personal testing.

## Source Baseline

- `source-materials/handoff-v0.2.md` is the primary historical handoff.
- `source-materials/handoff-v0.1.md` supplements confirmed product philosophy and constraints omitted from v0.2.
- When the two versions conflict, review the conflict with the product owner rather than silently merging it.
