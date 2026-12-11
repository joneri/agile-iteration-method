# Product requirements and administrative continuity

Introduced in AIM 4.8.20, 2026-12-07. Upgrade the complete skill to use these
controls. The change addresses three observed mechanisms in a native editor
delivery: continuing review changed a hash-bound evidence file, a contextual
owner decision was denied while readiness bookkeeping remained, and narrow
component checks displaced the original shared editing workflow.

Native activity assignments now include frozen Intent/Epic context, shared
requirements and plan evidence before Dev and Reviewer dispatch. The final
`review` receipt also carries `reviewContext`. New plans activate a brief
`outcomeAssessment` in the existing review report; `gap` or `unproven` blocks
readiness even if component checks pass and findings are labelled advisory.
The report binds the preserved original requirements. Its assessment remains
the reviewer's judgment, not a machine proof of semantic correctness. Historical
approved scopes retain their original contract without migration.

`review-record --save` returns an immutable content-addressed evidence reference.
Continuing the logical review writes a new version while retaining old references;
this also applies to early Markdown evidence. Identical retries reuse the saved
version. No old hashes or evidence bytes are refreshed to make a gate pass.

When evidence is complete, `validate` may include the existing acceptance input:

```json
{"deliveryId":"DI-EXAMPLE","evidence":[{"path":".aim/review-<hash>.json","sha256":"<hash>"}],
 "acceptance":{"evidence":[{"path":".aim/result.json","sha256":"<hash>"}],
               "criteriaFrom":{"path":".aim/result.json","sha256":"<hash>"}}}
```

This performs validation and acceptance preparation in one CAS operation. Review,
quality, criterion coverage and both incoming/outgoing correction requirements
remain enforced. Any failure leaves the ledger unchanged. The result still
awaits the actual scoped owner decision; no automatic acceptance is introduced.

The instructions distinguish receiving an owner's actual contextual response
from committing its record. Reuse an applicable decision for the unchanged
candidate and disclosed limitations, acknowledge it promptly, and describe any
concrete remaining readiness blocker separately. A material new limitation or
changed candidate still needs the applicable owner decision.

Regression coverage uses the real CLI and ledger paths, including original
context before dispatch, a shared-workflow gap despite green checks, a sufficient
controlled observation without a physical GUI gate, immutable versions, historical
compatibility, scope-bound coverage, changed correction targets and rollback.
These establish detection of the exercised cases; they do not establish lower
cost, faster future deliveries or universal prevention of agent mistakes.

## Final-review completion and proof recovery

AIM 4.8.21 closes the earlier boundary missed by immutable formal report saving.
The incident involved a coordinator completing the Native final review while the
reviewer was still adding to its raw JSON. Integrity detection correctly refused
changed bytes. Delivery-wide rework then invalidated current product work and
could exceed the remaining attempts merely to register review text. Premature
completion was an application error; missing narrow recovery and protection at
that earlier boundary were method/runtime defects.

Every new supported final-review completion now consumes a finalized immutable
`review-handoff` bound to the exact running activity, source bytes, original
requirements and declared participants. Reviewers send that final reference before
the coordinator records completion. Negative finished reviews can be registered
but still block readiness. Raw and explicitly unfinished drafts are rejected.

For older premature bindings, `repair-review` retains the exact terminal receipt
and expected/observed anomaly while appending its replacement proof. Unchanged
product, current prerequisites, current generation, actual scoped authority and
no live work are required. No product/model start, campaign generation or allowance
changes. Existing owner blocks remain; unrelated stale evidence still blocks.
A second correction can retire its predecessor through the same explicit journal,
without rewriting either receipt or anomaly. Normal readiness can then consume
existing proof and the genuine owner decision for the unchanged candidate.
See [the supported requests](../workflow/user-stories.md#recover-a-prematurely-bound-final-review).

Regression cases exercise the real CLI and CAS consumer: exhausted-budget recovery
through acceptance and next planning; raw/unfinished rejection; negative-review
blocking; exact receipt/scope/session/product checks; source/proof races including
missing-file reappearance; successive corrections; idempotency; preserved unrelated
owner blocks; and historical graphs without Native activation using actual scoped
human repair authority. The controls apply across updated complete installations,
including already frozen plans. They cannot authenticate reviewer finality or
honesty, stop arbitrary external file writers, or govern unsupported ledger edits.
