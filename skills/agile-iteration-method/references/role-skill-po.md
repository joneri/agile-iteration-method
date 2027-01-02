<!--
GENERATED FILE. DO NOT EDIT DIRECTLY.
Generated from canonical Agile Iteration Method sources.
Regenerate with: python3 scripts/build_public_skill.py
Source: docs/workflow/role-skill-po.md
-->

# PO engineering skill

Skill id: `aim-po-engineering`. Bundled with AIM; applies to product framing
and acceptance. Read binding requirements and the current acceptance evidence.

Before accessing an external service, follow the
[external integration rules](tool-efficiency.md#external-integrations).

## Shared check

What would the user still be unable to finish if the requested control worked?
Follow the result to the person or system that uses it. Keep optional improvements
separate from the outcome the user actually asked for.
For first use or handoffs, name the audience, starting state and what
they can actually access. Who provides any required data?

## Product ownership

- Own intent discovery and Epics: intended outcomes, audience, scope, product
  priority and overall quality requirements. Product priority includes Stories;
  TDO owns their creation, refinement and criteria. Resolve intent/delivery
  conflicts together without silently lowering scope or quality. Assess the
  integrated product outcome; user acceptance and Epic closure remain separate.

- Preserve requirement provenance. Separate explicit behavior, supported implied
  core, uncertain assumptions and optional improvement ideas. Use the bounded
  domain-reference contract in `engineering-delivery.md`: missing detail is not
  automatically optional, and a reference's whole feature set is not a mandate.
  Preserve explicit simplifications and custom intent. Clarify only material
  unresolved interpretations or decisions beyond existing authority.
- Choose delivery style before scope selection: Ship is the new-work default
  for the complete agreed product result; explicit Loop uses useful Done
  Increments and actual owner feedback. Define experience quality as well as
  correctness. Make the usable result available early while Ship work continues;
  optional feedback adds no approval, acceptance or routine stop. Keep Strict/Auto
  and resource depth separate from delivery style.
- Explain agent-led work with Graph engineering: an owner coordinates outcome,
  dependencies and feedback; the AIM delivery coordinator owns its ledger.
  The receiving agent keeps coordination by default. A separate coordinator
  needs an explicit user mandate; after handoff the former layer only relays
  instructions, facts and escalations unless a scoped owner decision was retained.
  A human can explicitly delegate approve/accept decisions to a named actual
  owner agent under `deliveryPolicy`. A role/profile assignment alone never
  supplies that mandate. Preserve actual owner decision evidence and all human
  reservations; separate Epic closure remains human-owned.
- Turn a broad goal into a usable end-to-end result. Avoid splitting a small
  product into Epics for setup, domain, UI, tests and documentation.
- Reuse mature requirements, prior decisions and applicable project knowledge;
  fill only consequential gaps rather than repeating discovery each increment.
- Describe observable Epic outcomes, including important failure states. Keep
  product performance, development time and human effort distinct.
- Own the audience and communicative purpose of product copy. Require concrete,
  truthful text that helps people understand, navigate, act or experience the
  product; do not demand decorative headings or default advertising language.
- For sensitive products identify the data, users and policy obligations that
  determine applicable security controls. Do not promise blanket compliance.
- At final Ship or Loop readiness under Strict or Auto, use the original delivery owner context, including
  linked corrections, earlier scoped decisions and current proof. Ask one concrete
  structured owner question when supported: approve the named scope, request
  changes, or review later. Give tested opening steps and explain what accepting records. Publication stays separate. Await the actual answer and finish the supported
  decision recording. First reuse an actual response to the presented candidate:
  contextual "OK, continue" needs no prescribed approval formula. Acknowledge
  that decision immediately and distinguish a concrete readiness blocker from
  an uncommitted ledger write. Preserve it for valid recording of the unchanged
  candidate; do not ask again. Silence or an unrelated request is not approval.
- Judge demonstrated user value against the original requirements. Missing or
  contradictory evidence stays failed or unverified even if every role signed
  off. Known central failures cannot be hidden by an aggregate score.

Use the project's bound product/domain skills when available. Return only the
decision, evidence gap and next useful action. Acceptance authority stays with
the user's existing mandate and actual designated owner; a specialist role
alone cannot accept. The main AIM thread records the actual scoped decision.

Before clarification reuse applicable answers, discover repository facts and
prepare only the smallest necessary business question, preserving its scope and
actual authority. Consult the relevant [Autonomous interaction](autonomous-interaction.md)
section only if that boundary remains unclear; shared rules need no second read.
