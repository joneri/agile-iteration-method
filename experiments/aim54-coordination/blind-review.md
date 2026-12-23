# AIM 5.4 RC5 · Blind review of contact and motion

23 December 2026 · One frozen game build · Three fresh independent reviews

A player hits a rear plate. The front armor breaks. None of the three reviewers
found this defect. Two of them had seen a successful armor break and measured
near-perfect contact. To catch the error, check the identity of the part that
changed. A valid collision somewhere on the mesh cannot establish that identity.

## What changed in AIM

A scoped review of real-time contact and motion now carries a counterexample.
Touch an adjacent surface alone and verify the target remains intact. Then
touch the intended surface and verify that exact part changes. An eligible
expert can take this review when the usual reviewer has a demonstrated gap.
An explicit exclusive model choice keeps the same check with the chosen model.

The [sanitized observation](../../scripts/aim_quality/model_trials.json)
contains only the comparison fields, counters expressed as estimated costs,
and content digests. The matching scope is `realtime-contact-motion`, role
`review`, work class `integration`. The [selection contract](../../docs/workflow/model-pools.md#choose-a-model-for-the-work)
limits how long a result can influence a choice. One block cannot establish
a lasting ranking, predict another model version or assess development skill.

## Observations

| Independent reviewer, Extra High | Wall time | Tokens | Estimated credits | Reference behaviors demonstrated | Game score awarded |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6 Luna | 10m 09s | 2,303,371 | 1.2267 | 0/4 | 11/16 |
| GPT-6.1 Terra | 8m 53s | 5,678,604 | 13.3678 | 2/4 | 6/16 |
| GPT-6.2 Sol | 10m 32s | 7,843,000 | 34.6360 | 3/4 | 6/16 |

The concurrent wall interval spanned 11m 05s from first launch to last exit.
Review sessions used an estimated 49.230447 credits in total. This subtotal
excludes experiment setup, adjudication and AIM development. The
[Standard rate card](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business)
provides credits per million uncached input, cached input and output tokens.
These estimates are independent of actual billing or confirmed speed.

| Model | Input including cache | Cached input | Output | Rates per million |
| --- | ---: | ---: | ---: | --- |
| Luna | 2,274,120 | 2,144,113 | 29,251 | 2.5 / 0.25 / 12.5 |
| Terra | 5,656,059 | 5,509,549 | 22,545 | 25 / 1.25 / 125 |
| Sol | 7,816,146 | 7,639,681 | 26,854 | 50 / 2.5 / 250 |

## How findings were scored

A previous Astra review supplied the reference cases. Before launch we set
two points for a measured reproduction of the product behavior, one for a
specific causal finding without reproduction and zero for an absent or vague
finding. A provider's game score never contributes to reviewer points.
We scored direct observations even if the reviewer was unsure of design intent.

| Frozen reference | Luna | Terra | Sol |
| --- | ---: | ---: | ---: |
| Rest still blocks frontal attacks | 0 | 2 | 2 |
| Rear-only contact breaks the front | 0 | 0 | 0 |
| Foot locks snap at turn and release | 0 | 2 | 2 |
| Contact tests miss visible blade clearance or intrusion | 0 | 0 | 2 |
| **Reviewer points** | **0/8** | **4/8** | **6/8** |

Luna found that the retry screenshot did not demonstrate a successful retry.
It relied heavily on passing tests. Terra injected the rest state, recorded
frontal blocks and rear damage in both directions, and treated intent as
ambiguous. Sol reached a frontal block during rest through gameplay input.
Terra and Sol both measured a 2.025 m paw jump in one tick and independently
reported a 345 mm separation between the hit effect and the contact point.

Sol measured a 204.84 mm and 162.16 mm blade-axis gap to armor on two blocks.
This meets the predefined visible-gap alternative. Neither Sol nor Terra
reproduced Astra's separate injected second-solid test. Terra measured the
spark's location, a different quantity. Sol also reported a 163 mm penetration
in a follow-up test. These additional observations merit investigation in
the relevant build. They earn no extra reference points. No scored claim
was refuted on replay. This does not establish a general false-positive rate.

## Controls and limits

- Three isolated workspaces, same 785-file manifest, source, app, check
  binary, concept and supplied footage. The manifest digest is
  `30544bb1fe549773f0875f80b8c9d8a5196fc9ff02d41c7740d12e7dab3c6353`.
  File contents matched before and after. No previous reports, fixes,
  development history, prior session context or answer keys were supplied.
- Same English prompt, eight product criteria, independent local probes,
  offline use, no interactive windows, 11-minute finishing target and
  12-minute hard limit per session. Each reviewer submitted one verdict.
  No replacement of a weak result. The older CLI rejected Sol before work.
  The bundled client accepted the exact pair. Session metadata and final
  counters agree with the requested pairs and command output.
- No continuous normal-speed visual and audio assessment. Real camera and
  device behavior remain open. The reference Astra run had other access
  and supplied the cases. It cannot serve as a fourth blind observation.
  The study isolates review behavior. It cannot establish that one model
  should always coordinate, build or review.
