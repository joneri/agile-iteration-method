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
