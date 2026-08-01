# Reference Routing

## Status

Reference as a routing rule, Asset as content, Catalog as an index, the information-sufficiency gate, one-primary-plus-two-tool limit, depth-two ceiling, deterministic ranking, and 0.3.0 capacity thresholds are CONFIRMED.

## Vocabulary

- `Reference`: a small rule that identifies a reasoning task, constraints, questions, and permitted content loading.
- `Asset`: a selected article, response exemplar, concept note, or other internal content.
- `Catalog`: compact metadata used to find References and Assets without loading their full text.

Do not treat an article's conclusion as an automatic Reference decision.
Product-owner-designated curated articles may supply product-believed tool-rule
candidates. Only product-owner-designated top-tier articles may additionally
supply Soul-rule or style candidates. Decompose each candidate into explicit
claims, scope, prerequisites, exceptions, prohibited deductions, and misuse
risks. Language characteristics are extracted only from top-tier candidates.
Require the appropriate closed review before normal routing. Do not treat an
Asset as evidence about the user's event.

## Information Sufficiency Gate

Do not use text length as the sole signal. Decide whether the current material can anchor a concrete event, impact, constraint, or other layer-specific task. A short but specific report may be sufficient; a long but vague report may remain insufficient.

Task sufficiency does not establish whole-topic completeness. After the
information gate, use [encounter-protocol.md](encounter-protocol.md) to select
visible response depth before selecting topic knowledge.

Use these interaction stages:

```text
COLLECTING
STRUCTURED_MIRROR
ANALYZING
CONVERGED
```

The first-pass model never reads the Catalog. Before `ANALYZING`, use:

- `catalog_access: none`;
- `reference_access: none`;
- `asset_load_policy: none`.

The fixed core policy and state-model files may still be read for safety and ledger integrity; they are operational rules, not topic knowledge and not Asset content.

In `COLLECTING` / `NEEDS_ONE_QUESTION`, ask one high-value question from Soul
Core and stop. No intake Reference or Asset is allowed.

In `STRUCTURED_MIRROR` / `READY_FOR_MIRROR`, PASS_ONE uses Soul Core and generic
mirror rules only. After the local commit, PASS_TWO may load the derived base
voice and `encounter_restraint`; task Soul References, tools and raw Assets remain
unavailable.

## Routing Sequence

```text
first-pass semantic task and information gate (no Catalog)
→ committed task and routing hints
→ interaction pacing and response-depth decision
→ deterministic Catalog router
→ one primary Soul Reference selection
→ zero to two task-tool Reference selections
→ ID, scope, constraint, and permission validation
→ selected Asset loading
→ second-pass response generation
```

Only a `READY_FOR_ANALYSIS` / `ANALYZING` route lets the deterministic router
read compact catalogs. The second pass receives one approved primary Soul
Reference and at most two approved tool References. Selected raw Asset content
is a separate, exceptional permission.

The ordinary second pass also receives the promoted derived voice package: one
unified base voice and at most one controlled expression mode. This is a
separate lane from Soul and tool References. Intake, first-pass mirror,
unchanged-material, and all safety states must not load it; the host attaches it
only after the second-pass route is actually entered. Tool catalogs cannot
request or supply voice packages.

When a primary Soul Reference is selected, its route carries a compact
`soul_imprint`. The imprint is a frontstage translation of that Reference's core
distinction, preferred entry, decisive relation, boundary, and next focus. PASS_TWO
should make one of those distinctions perceptible in ordinary prose, usually within
the first two paragraphs, while keeping the full article and its identity backstage.
The imprint is a bounded expression obligation, not a keyword list or a fixed
template. If no Soul Reference qualifies, do not invent an imprint; use the unified
base voice alone and record `no_qualifying_soul_reference`.

`READY_FOR_ANALYSIS` authorizes knowledge selection for the bounded current
task; it does not require an exhaustive answer. A complex first contact can use
`ORIENT` with `READY_FOR_ANALYSIS`: select only knowledge that materially
changes its one initial judgment, then obey the orientation response limit.

The encounter protocol is a fixed operating and expression rule. It is not
counted as the primary Soul Reference, a tool Reference, or an Asset. It cannot
supply user-case facts.

Rank eligible References in this exact order:

1. exact semantic task match;
2. all prerequisites present;
3. no exclusion present;
4. the Reference would materially change analysis;
5. lower load cost;
6. narrower task scope.

If no Reference qualifies, do not load a merely similar one. A mirror can use
Soul Core alone; an analysis must remain bounded.

If `information_delta.classification` is `non_material` and the reasoning task did not change, skip Catalog lookup, Reference expansion, and Asset loading. Preserve the prior routing record for auditability, but record the current turn's access as `none` rather than pretending cached knowledge was newly loaded.

That shortcut applies only when the reasoning task is unchanged. A user may
reopen the same conversation space with a different question even when no new
fact was added; the local thread then remains open. For analytical tasks about
indirect signals, accumulated evidence, independence, common causes, or
competing motive explanations, the deterministic router should consider the
approved `evidence-inference` tool Reference. If no approved Reference
qualifies, record `catalog_access: metadata_only` with an explicit
`no_qualifying_reference` rationale rather than pretending the catalog was not
consulted.

## Reference Depth

Load one primary Soul Reference and at most two task-tool References. Keep total Reference depth at two levels:

```text
primary Soul Reference
├── tool Reference A
└── tool Reference B
```

Do not load a third tool or another dependency level. Detect cycles and
deduplicate repeated IDs. A tool Reference cannot override the primary Soul
Reference's constraints or any core Skill rule. The eight promoted tool
References derived from curated articles never promote those articles into the
Soul layer.

For the `evidence-inference` tool, the load plan may also carry an
`analysis_contract` and an optional `joint_convergence` record. This applies only
to indirect-evidence tasks. It requires the response to examine object
attribution, time structure, mechanism diversity, common causes, and
counterexamples before releasing a joint trend. The record is a pending
analytical state, not user-case evidence and not a numeric confidence score.

Voice loading is independent of this Reference depth: use one base profile and
one mode bundle, keep their combined derived text within the voice catalog's
soft limit, and record the selected IDs and hashes in `load_plan.voice`.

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
- load at most two raw articles and three relevant sections per second pass;
- keep raw excerpts within a combined soft limit of about 8 KiB;
- load one full primary Soul Reference and up to two task-exact tool References;
- keep combined tool Reference text within a soft limit of about 32 KiB;
- keep combined Soul Reference text within a soft limit of about 64 KiB;
- use section maps for longer sources;
- run capacity preflight before adding large text to context;
- prefer the derived rule package when raw text exceeds the soft limit;
- record omitted sections and never silently truncate an article.

Calibrate these limits through Developer Mode tests. Never treat a hard platform limit as a target.
