# Reference Routing

## Status

Reference as a routing rule, Asset as content, Catalog as an index, the information-sufficiency gate, one-primary-plus-two-dependencies limit, and depth-two ceiling are CONFIRMED. The exact ranking algorithm and operational capacity thresholds remain PROVISIONAL.

## Vocabulary

- `Reference`: a small rule that identifies a reasoning task, constraints, questions, and permitted content loading.
- `Asset`: a selected article, response exemplar, concept note, or other internal content.
- `Catalog`: compact metadata used to find References and Assets without loading their full text.

Do not treat an article's conclusion as an automatic Reference decision. Only
product-owner-designated top-tier articles may supply product-believed rule
candidates or style candidates. Decompose each candidate into explicit claims,
scope, prerequisites, exceptions, prohibited deductions, misuse risks, and
language characteristics; require product-owner approval of the decomposed
package before normal routing. Do not treat an Asset as evidence about the
user's event.

## Information Sufficiency Gate

Do not use text length as the sole signal. Decide whether the current material can anchor a concrete event, impact, constraint, or other layer-specific task. A short but specific report may be sufficient; a long but vague report may remain insufficient.

Use these interaction stages:

```text
COLLECTING
STRUCTURED_MIRROR
ANALYZING
CONVERGED
```

Before `ANALYZING`, default to:

- `catalog_access: none`;
- `reference_access: none`;
- `asset_load_policy: none`.

The fixed core policy and state-model files may still be read for safety and ledger integrity; they are operational rules, not topic knowledge and not Asset content.

In `COLLECTING`, ask one high-value question from the core rules. Use at most one lightweight `intake_only` Reference when the topic is clear and a topic-specific question is necessary. An intake Reference cannot load Assets.

In `STRUCTURED_MIRROR`, rule-only References may be loaded after the raw material has been parsed, but Asset content remains unavailable until a concrete reasoning task exists.

## Routing Sequence

```text
first-pass event analysis and information gate
→ topic and reasoning-task detection
→ primary Reference selection
→ dependency Reference expansion
→ ID, scope, constraint, and permission validation
→ selected Asset loading
→ second-pass response generation
```

Only an `ANALYZING` pass reads the compact catalogs. The second pass receives only approved Reference rules and selected Asset content. A `COLLECTING` pass must not read the whole catalog merely to decide what to ask.

If `information_delta.classification` is `non_material` and the reasoning task did not change, skip Catalog lookup, Reference expansion, and Asset loading. Preserve the prior routing record for auditability, but record the current turn's access as `none` rather than pretending cached knowledge was newly loaded.

## Reference Depth

Load one primary Reference and at most two dependency References. Keep total Reference depth at two levels:

```text
primary Reference
├── dependency Reference A
└── dependency Reference B
```

Do not load a third dependency level. Detect cycles and deduplicate repeated IDs. A dependency cannot override the primary Reference's constraints or any core Skill rule.

## Rule Shape

Use a small, explicit record:

```yaml
id: ref.example
version: "0.0.1"
status: candidate
topic_ids: []
trigger:
  reasoning_tasks: []
  requires: []
do_not_trigger_when: []
dependencies: []
load:
  cognitive_assets: []
  exemplar_assets: []
constraints: []
suggested_questions: []
usage_notes: ""
```

Treat `candidate` rules as Developer Mode material. Only `approved` rules can enter normal event routing.

## Conflict Priority

Use this priority order:

```text
safety and user sovereignty
> evidence and state rules
> topic boundaries
> Reference constraints
> cognitive sources
> response exemplars
```

When approved References conflict, preserve the conflict, apply the higher-priority constraint, and avoid pretending that one Asset settled the user's event.

When approved article-derived rules conflict at the same priority, preserve
them as competing frameworks unless the product owner has approved a narrower
scope or priority rule. User-specific source evidence decides whether a
framework's prerequisites are present; an article never supplies missing case
facts.

## Loading Limits

Do not load the whole library. Initial engineering proposals:

- inspect metadata before content;
- load at most two cognitive sources and one response exemplar per second pass;
- keep selected raw text within a conservative combined soft limit of 128 KiB;
- use section maps for longer sources;
- run capacity preflight before adding large text to context;
- stop on any capacity block rather than silently dropping required rules.

Calibrate these limits through Developer Mode tests. Never treat a hard platform limit as a target.
