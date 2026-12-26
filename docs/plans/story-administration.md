# Simpler Story administration

## Outcome

A team can start in GitHub Copilot, resume in Codex and finish in Claude
using the same project. Moving a card leaves its requirements, checks,
decisions and remaining work intact. One decision can cover one result
across several cards. A stopped worker leaves no false impression of progress.

## Implementation order

1. Reproduce the failure with fresh CLI processes and a shared checkout.
2. Give Stories their own placement and scoped decisions in the existing
   product backlog. Keep frozen plans intact. Reuse reviewed results and
   guard real writes, changed results and human decisions.
3. Use Backlog, In Progress, Review and Done in the Story view. Show
   blockers and technical activity on the relevant card. Make batch moves
   available through the existing local handoff.
4. Let a new host resume inactive work. Teach the three adapters to use
   the same board, carry notes forward and ask about a product outcome once.
5. Exercise partial acceptance, shared evidence, stale writes, changed
   requirements, active workers, older ledgers and host changes. Refresh
   the public skill and test the installed entry points and browser.

Existing project data stays in place. No migration job, cleanup mode,
periodic agent or additional approval gate is needed.

## Measurements in 5.5.1

In a controlled replay, one client selected three named cards to pause.
A second client changed a fourth card between the read and the write. Both
versions used an isolated copy of the same 75-card backlog with 61 deliveries.

| First client | CLI calls | Response bytes |
| --- | ---: | ---: |
| 5.5.0, read all, attempt, reload, retry | 4 | 45,630 |
| 5.5.1, read selected cards, move | 2 | 2,114 |

The byte count includes UTF-8 standard output and error output from the first
client. The reduction combines a narrower read with avoiding the retry.
Without a concurrent change, both versions normally needed two calls.
All 61 delivery records and the other client's change survived in both runs.

A separate test used the portable package in fresh Python processes with
two selected Stories and a draft from the StoryDeliveryTests fixture. With
an approved plan, pausing the two Stories loaded 34 Python files in 5.5.0
and 10 in 5.5.1. Named functions or methods ran in 21 and 6 files respectively,
as observed with Python's sys.setprofile. The canonical scripts directory
still has 109 Python files. It grew from 1,926,965 to 1,935,540 bytes.
The portable package contains 74 Python files.

The helper still reads and atomically replaces the shared JSON file. Moves
check the affected cards. Delivery validation can detect earlier problems
that a move leaves untouched. These tests do not establish savings in model
tokens, human effort or end-to-end delivery time.

To exercise concurrent moves and stale selections in a checkout, run
`python3 -m unittest discover -s tests -p test_aim_story_work.py`.
