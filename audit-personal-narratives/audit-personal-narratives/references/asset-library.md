# Asset Library

## Status

Preserve complete user-provided texts locally, keep the library out of the
normal prompt by default, and load only Reference-selected material after the
information-sufficiency gate. Curated tool sources and top-tier Soul/style
sources have separate permissions. The confirmed third-to-seventh curated
batches are represented in the stable package only by derived tool rules and
aggregate hashes; their raw texts never enter runtime.

The governing distinction, writing-transfer boundary, A-B-C review method,
and automatic closure loop are defined in
[curation-standards.md](curation-standards.md).

## Asset Classes

### Curated Tool Source

Use `curated_tool_source` for a product-owner-designated 精品文. After
decomposition and closure it may supply:

- analysis distinctions and variables;
- prerequisites, exceptions and prohibited deductions;
- competing explanations;
- evidence and misuse checks;
- approved tool References.

It may not supply Soul rules, controlled expression modes, author imitation,
user-case evidence, or unverified facts. A useful distinction in one article
does not approve the article's other claims.

### Cognitive Source

Use `cognitive_source` for a product-owner-designated top-tier article whose
approved Soul package supplies concepts, variables, mechanisms,
counterexamples, and alternative explanations. Top-tier status includes tool
eligibility but does not collapse tool, Soul, and style permissions.

Permit:

- internal understanding;
- accurate paraphrase and summary;
- extraction of reasoning constraints and questions.

Do not permit:

- treating its cases as user evidence;
- mapping its characters or conclusions onto the user;
- using it to fill missing facts.

### Response Exemplar

Use `response_exemplar` only for a product-owner-designated top-tier article
whose approved language package calibrates judgment posture, language,
argument progression, internal understanding, and paraphrase.

Default `style_only` permission:

```yaml
allow_internal_understanding: true
allow_paraphrase: true
allow_sentence_reuse: false
allow_paragraph_structure_reuse: false
```

Explicit `reference_asset` permission after a Reference trigger:

```yaml
allow_internal_understanding: true
allow_paraphrase: true
allow_sentence_reuse: true
allow_paragraph_structure_reuse: true
```

In both modes, do not apply the exemplar's people, events, facts, or conclusions to the user's event.

One preserved original text may support both roles through separate approved
derived packages linked by the same `content_hash`. Do not duplicate or rewrite
the original. Cognitive approval does not automatically approve the language
package, and language approval does not automatically approve the cognitive
rules.

Build one unified base voice from approved exemplars and only a small number of
controlled expression modes. Extract reasoning progression, sentence rhythm,
uncertainty language, competitive explanation, restraint, and closure. Do not
copy signature phrases or simulate an author's identity.

The promoted language package is stored separately under `references/voice/` and
`assets/controlled-expression-modes.md`. It is a derived package, not a raw
Asset. Normal runtime may load one base profile and one mode bundle during the
ordinary second pass; it must record their IDs and hashes and must not load them
during intake, safety, or unchanged-material routes.

## Physical Layout

Keep stable approved content separate from the workbench inbox:

```text
assets/
├── catalogs/soul-assets.yaml
├── catalogs/tool-assets.yaml
└── controlled-expression-modes.md

workbench/asset-inbox/
```

Preserve complete originals only in the local workbench. Stable and public
candidate packages contain derived rules, section maps, hashes, and permissions
but no raw article by default. A private deployment may add raw assets only
through an explicit publication and licensing decision.

Do not add author or source identity to promoted runtime metadata. Keep only the
internal asset ID, content hash, derived role, Reference mapping, section map,
and use permissions. This omission is a privacy measure, not a claim that the
source has no copyright.

## Catalog Entry

Use a compact entry such as:

```yaml
asset_id: asset.example
type: cognitive_source
title: ""
status: candidate
topics: []
reasoning_tasks: []
provides: []
limits: []
risks: []
usage_modes: []
sections: []
length_bytes: 0
content_hash: ""
```

Do not load an Asset merely because its title looks similar. Require a Reference trigger, a stated use, and a `READY_FOR_ANALYSIS` / `ANALYZING` state with a concrete reasoning task. `NEEDS_ONE_QUESTION`, `READY_FOR_MIRROR`, and `NO_MATERIAL_CHANGE` require `asset_load_policy: none`.

Use these runtime policies:

```text
none              no Asset content enters context
selected_sections load only sections named by the approved Reference
full_text         rare fallback for a short Asset when sections cannot preserve the needed constraint
```

Reading compact metadata is a Catalog operation (`catalog_access: metadata_only`), not Asset loading.

Do not reload an Asset when the current turn adds no material information and does not change the active reasoning task. Record `asset_load_policy: none` for that turn even when a prior response used the Asset.

## Import And Promotion

1. Place new content in `workbench/asset-inbox`.
2. Run `../scripts/preflight_text_assets.py` before adding the batch to context. Let Codex handle size calculation and safe batch splitting; require only plain-text input from the product owner.
3. Preserve the complete text and compute an internal content hash.
4. Record whether the product owner designates it as 精品文 or 精品中的精品.
5. 精品文进入工具规则候选；只有精品中的精品可另外分类为 `cognitive_source`、`response_exemplar` 或两者。
6. First review stage: produce only the asset manifest, designation status, preliminary roles, proposed title, topic, reasoning tasks, risks, usage modes, size, hash, and classification uncertainty.
7. Wait for product-owner approval or correction of the first-stage manifest.
8. Second review stage: create separate cognitive-rule and language-feature packages with concept summaries, section maps, scope, prerequisites, exceptions, prohibited deductions, limits, candidate Reference links, controlled-mode candidates, and test suggestions.
9. Review the derived material without rewriting the original.
10. Promote each package only after explicit product-owner approval.
11. Add or update Reference rules and behavioral tests before normal routing.

Never promote a whole directory into context. Select Assets by ID and section.

If a batch exceeds the preflight soft limit, split it into smaller internal batches while keeping each source file intact. If one file exceeds the single-item limit, process it by explicit sections rather than silently truncating it.

At runtime, use at most two raw articles, three relevant sections, and about
8 KiB of raw excerpts in one turn. These are soft review thresholds, not
permission to cut text invisibly. Prefer the approved derived Soul Reference
and record any omitted raw sections.
