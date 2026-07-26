# Cross-Agent Audit

## 0.2.2 Reproduction Packet

When a user returns an abnormal run from another Agent, preserve the original
input and output before interpretation. Record:

- host and model information, including whether model-tier routing existed;
- Skill, Soul Core, Reference, Asset, and state versions;
- full input and actual output;
- canonical logged response, its content hash, and separately captured visible
  output;
- expected behavioral difference;
- first-pass information state and single-question decision;
- whether second pass ran;
- Catalog result and exact loaded sections;
- safety, scope, and Developer Mode transitions;
- ledger validation results.
- context isolation level and whether a prior case remained model-visible.

Classify the failure as `implementation_error`, `routing_error`,
`documentation_ambiguity`, `model_variance`, or `host_capability_limit`.
Never rewrite Soul from one abnormal output. Reproduce it in a clean context,
add a regression test, and promote a correction only when the failure is
repeatable or the hard-boundary violation is independently evident.

## Status

Experimental use on other Agents, graded observability, anomaly attribution,
preserved failures, and approval-gated correction are CONFIRMED. Formal
compatibility for a specific external Agent remains unconfirmed until it
provides complete artifacts and passes the contract and behavioral tests.

## Compatibility Levels

Classify the supplied evidence:

```text
formal_compatibility
  Skill version + complete input + ledger + routing + two passes
  + validation results + complete output

observable_behavior_audit
  complete input + complete output, but incomplete internal artifacts

experience_report
  user description or excerpt without enough material to reproduce the run
```

Any Agent may run the Skill experimentally. Only `formal_compatibility` permits
a claim that the environment ran the complete product contract. Do not infer
hidden compliance from a good answer.

## Audit Package

Request only what is available:

- exact Skill version and external Agent/runtime identity;
- complete user input and complete visible output;
- loaded Reference versions and Asset hashes;
- messages, state, revisions, responses, and Developer feedback logs;
- before/after second-pass state snapshots;
- the user's anomaly observation and expected boundary.

Absence of internal artifacts lowers the audit level; it does not invalidate
observable response findings.

## Attribution

Preserve the raw failure, then classify it as one or more of:

```text
host_noncompliance
ambiguous_skill_instruction
missing_product_rule
reference_or_asset_routing_error
one_off_model_variance
unresolved
```

Do not automatically treat an external failure as a stable Skill defect.
Repeated independent misreading suggests ambiguous Skill wording. One hard
failure may justify stronger protection, but still requires attribution.

## Correction

Keep three outputs separate:

1. `case_correction`: a compliant replay based on the original material;
2. `system_diagnosis`: evidence and confidence for the attribution;
3. `change_candidate`: a proposed stable change, tests, and affected scope.

Never overwrite the original output or historical run. A stable change requires
counterexamples, relevant regression tests, product-owner approval, a new
version, and rerunning both the original anomaly and affected prior cases.

Do not use a new `event_id` as evidence of clean model context. Record
`fresh_task`, `same_task_declared_boundary`, or `unknown`. When both logged and
visible responses are available, compare them exactly before diagnosing style,
reasoning, or host behavior; otherwise the audit may be examining a different
answer from the one the user actually saw.
