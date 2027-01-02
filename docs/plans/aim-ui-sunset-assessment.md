# AIM UI sunset assessment (proposal, not a removal)

Goal: the public first-use journey should not require AIM UI. Prefer the
host's existing backlog (Universal BYOB when connected) or the project chat.
Keep the local ledger, provenance, scope, verification, actual acceptance and
recovery contracts independent of the UI.

## What BYOB can and cannot replace today

Universal BYOB links a Story to a remote item, reads its current requirements,
previews a state transition or report, has the host write within its actual
permissions, then verifies the remote result. It does not create a resident
worker, a universal board view, a dependency graph, or an approval mechanism.
A remote close cannot establish owner acceptance. A read-only adapter can
still support local work; write capabilities and concurrency protection vary.
Jira depends on host support; documented tested examples in the 5.7.1 school
include GitHub Issues, Trello, Asana and ChatGPT Plans.

Today `/aim status`, `/aim graph`, `/aim approvals`, `/aim continue`, and the
Story operations provide chat/CLI paths to many of the same underlying
contracts. But the UI also exposes the older Portfolio/Increment/People
views, exact review handoffs, current activity and Story filters. It is
packaged in native/adaptive/public-skill installations and covered by
regression tests. Removing five frontend files is not sufficient. In
particular, local-only users and existing active work must not lose control.

## Retirement criteria

1. Teach BYOB or chat first. Keep the existing UI as an optional view with
   stable documentation and existing links during the transition.
2. Run an actual user journey with each supported board and a local-only
   checkout: discover a task, start it alongside independent work, pause,
   resume in another session, inspect dependencies, request review, accept
   selected Stories, and see an accurate report. Include stale changes,
   rejected writes, lost responses and simultaneous edits. Preserve the
   exact local ledger and prior role/owner decisions.
3. Check that the chat/CLI path can answer the questions the UI answered:
   what is running, what is blocked and why, what evidence covers the current
   revision, which decision is pending, and how to continue without duplicate
   work. Verify old state as well as an empty repo. Do not equate an external
   board transition with acceptance.
4. Once the alternatives are verified, plan a versioned deprecation/upgrade
   path, preserving legacy state and a clear way to reach prior history.
   Remove the launcher, UI-only code and packaging/docs together, retain
   meaningful runtime/API/ledger security and behavior tests, and replace
   browser tests with actual equivalent entry-point regressions. Confirm
   release ownership and compatibility before shipping the removal.

No runtime, installed skill, active Story, or external board is modified by
this proposal. The website preview merely stops presenting AIM UI as required.
