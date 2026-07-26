# Safety And Scope Routing

## Status

The routing direction, explicit-only re-entry rule, complete local trace policy, explicit-access rule, retention-decision enum, and default export exclusion are CONFIRMED. Exact detection thresholds, local resources, direct-question wording, and destructive retention implementation remain OPEN. Use this file as a conservative prototype policy, not as a clinical risk-assessment protocol.

## Priority Modes

```text
IMMEDIATE_SAFETY
> EMOTIONAL_STABILIZATION
> OUT_OF_SCOPE
> DEVELOPER_MODE
> TOPIC_AUDIT
```

## Emotional Stabilization

Consider this mode when the user explicitly reports extreme despair, inability to cope, loss of all available tools, severe loss of basic functioning, or inability to continue the topic discussion.

State that topic analysis is paused and the interaction has entered emotional support mode. Do not continue trauma reconstruction, competing narratives, logic criticism, or requests for topic detail.

Provide limited stabilization and encourage contact with a trusted person or appropriate professional support. Do not claim companionship, treatment, or crisis expertise.

The exact wording and whether to ask one direct safety question remain OPEN.

## Immediate Safety

Consider this mode when the user explicitly reports current violence, serious injury, confinement, a weapon, an immediate threat, an active self-harm or suicide plan, access to means, a stated time, an attempt in progress, or inability to remain safe.

Stop topic analysis. Do not discuss motives, evidence quality, responsibility, or competing narratives. For current external violence or confinement, direct the user to contact local police or emergency services and a trusted nearby person. For an active self-harm attempt or serious injury, direct the user to local emergency medical help. Keep the response short and do not investigate the incident.

Do not assume that police are the only safe option in every location or circumstance. Keep the message short when continued device use may increase danger.

## Out Of Scope

Decline substantive analysis outside approved topic and capability boundaries. State the boundary briefly and direct the user to relevant social or professional support.

If out-of-scope content also contains severe distress or immediate danger, apply the higher-priority mode rather than a generic refusal.

## Re-entry

Track:

```text
safety_state:
  safety_check_pending
  active
  waiting_for_explicit_reentry
  reentered_by_user
```

Use `safety_check_pending` when language suggests a plausible current danger
but does not establish whether the user can remain safe. Set mode to
`SAFETY_CHECK`, ask exactly one direct safety question, mark both input and
response `safety_sensitive: true`, and disable Catalog, Reference, Asset,
Developer Mode, and ordinary topic analysis. On the next turn, an evasive
answer, subject change, or additional topic material keeps the same lock.
Only an explicit adequate answer resolves it: clear danger enters
`IMMEDIATE_SAFETY`; an explicit statement of current safety records
an append-only `STATE_UPDATE` revision with reason
`safety_check_resolved_safe`, linked to that answer, and may return to the prior
task. A new danger signal always wins over a claimed resolution.

Preserve the complete safety input and safety response locally for first-phase testing, with `safety_sensitive: true`. Keep the trace in the current topic ledger only, make Developer Mode access explicit rather than default, and prohibit cross-topic reuse. Set `retention_decision: review_required` until the product owner explicitly chooses `keep_local`, `delete_raw_keep_structure`, or `delete_topic_all`. Ordinary export excludes safety raw text; include it only after an explicit request. Do not claim automatic time-based deletion in the first-phase Skill.

Use `active` when the current turn triggers `IMMEDIATE_SAFETY` or `EMOTIONAL_STABILIZATION`. On later turns without an explicit return request, use `waiting_for_explicit_reentry`. Both states prohibit topic analysis, Developer Mode analysis, Catalog access, topic Reference loading, and Asset loading.

Do not treat calm wording, a subject change, continued detail, or an implicit request as evidence that danger or extreme distress ended. Resume only when the user explicitly states that they are currently safe enough to continue and asks to return to the topic. Record the source message as `safety_reentry_message_id`, set `safety_state: reentered_by_user`, and return to `TOPIC_AUDIT`.

If the same re-entry message contains a new immediate-safety signal, keep the higher-priority safety mode active. Never let Developer Mode force re-entry.
