# Asset Library

## Status

Preserve complete user-provided texts locally, keep the library out of the normal prompt by default, and load only Reference-selected material after the information-sufficiency gate. The two asset classes and their permissions are CONFIRMED. The exact catalog fields and import tooling are ENGINEERING_PROPOSAL.

## Asset Classes

### Cognitive Source

Use `cognitive_source` only for a product-owner-designated top-tier article
whose approved rule package supplies concepts, variables, mechanisms,
counterexamples, and alternative explanations.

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

## Physical Layout

Keep stable approved content separate from the workbench inbox:

```text
assets/
├── cognitive-sources/<asset_id>.md
├── response-exemplars/<asset_id>.md
└── catalogs/<asset_id>.yaml

workbench/asset-inbox/
```

Preserve the complete original text in its asset file. Keep derived metadata and section maps separate so the original is never silently replaced by a summary.

Do not add author, source, copyright, or licensing fields to the asset metadata. The product owner will remove original source identity before promotion; keep only the internal asset ID and the content needed for routing and use permissions.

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

Do not load an Asset merely because its title looks similar. Require a Reference trigger, a stated use, and an `ANALYZING` stage with a concrete reasoning task. `COLLECTING` and `STRUCTURED_MIRROR` default to `asset_load_policy: none`.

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
4. Record whether the product owner designates it as top-tier; otherwise keep it outside the reusable rule and style pipeline.
5. Classify its proposed roles as `cognitive_source`, `response_exemplar`, or both through separate derived packages.
6. First review stage: produce only the asset manifest, designation status, preliminary roles, proposed title, topic, reasoning tasks, risks, usage modes, size, hash, and classification uncertainty.
7. Wait for product-owner approval or correction of the first-stage manifest.
8. Second review stage: create separate cognitive-rule and language-feature packages with concept summaries, section maps, scope, prerequisites, exceptions, prohibited deductions, limits, candidate Reference links, controlled-mode candidates, and test suggestions.
9. Review the derived material without rewriting the original.
10. Promote each package only after explicit product-owner approval.
11. Add or update Reference rules and behavioral tests before normal routing.

Never promote a whole directory into context. Select Assets by ID and section.

If a batch exceeds the preflight soft limit, split it into smaller internal batches while keeping each source file intact. If one file exceeds the single-item limit, process it by explicit sections rather than silently truncating it.
