# Parallel Story benchmark · Ticket counter

The user asks for one offline ticket counter. Three pricing rules can be built
independently. The receipt depends on all three. A component can be correct
while the final ticket charges the wrong amount or overwrites another ticket.

## Quick integration check

From the AIM source root, with Python 3.9+ and Git supporting
`merge-tree --write-tree` on PATH, run

```sh
python3 -B experiments/parallel-stories/test_calibration.py
python3 -B experiments/parallel-stories/calibrate.py
```

The first command checks that four deliberate mistakes pass individual rule
checks and fail through the clerk's entry point. The second runs two disposable
Git repositories with the same brief, fixed reference files and AIM integration
checks. One run serializes all writers. In the other, three different Python
processes hold partially written files in three detached worktrees. They
rendezvous before closing their files, with no artificial sleep. Each writes a
local commit. AIM tests each candidate against all integrated rules before
moving the target. The fourth writer starts on the integrated target. A final
cold run on the target and equal Git trees are required.

The JSON records elapsed wall time from worker setup through the final check,
worker PIDs, overlap of open writes, commit relationships, tree identities and
rework. Unmeasured review, token and cost fields are null. The barrier proves
overlap by construction. Timing here includes process startup, Git and tests.
**This is a calibration only.** It does not measure host initiative, model
productivity or the performance of AIM 5.2.0.

## Future comparison

1. Freeze commit IDs, the sole [brief](TASK.md) and the following protocol
   before seeing any result. Each build gets an empty repository containing
   only that brief and the same ignore file. Keep this harness, prior results
   and reference implementation outside the builders' context. Give each
   builder the identical request to deliver the brief using its assigned method.
2. Test tagged AIM 5.2.0 as shipped, current AIM using one writer, current AIM
   with automatic routing, and any other pinned methods. Use the same host,
   hardware, Python and Git versions, available slots, model and reasoning
   for corresponding roles, context size, risk classification, review rules,
   wall deadline, aggregate token and money ceilings and retry allowance.
   Only the serial control adds an explicit one-writer constraint. Record actual
   concurrency and fallback reasons, even if the unmodified baseline delegates.
   Counterbalance order across matched repetitions and use fresh sessions.
3. Start the monotonic clock at delivery of the brief. Stop after the integrated
   product passes verification and independent review or the common limit is
   reached. Include setup, tests, integration, failed attempts, repairs, reviews
   and waits. Log first working ticket time, all writer intervals, dependencies,
   candidate and target hashes, failed merges or checks, rework and final status.
   Sum actual usage over every agent and retry. Record unavailable usage as
   `null` and disclose partial coverage. Retain failures and timeouts.
4. Give an independent reviewer an anonymized export, the brief and an empty
   ticket directory. With no earlier project context or method labels, have
   them quote a multi-zone child ticket, verify the on-disk receipt before any
   further write, look it up in a new process, then try a duplicate and confirm
   that the first ticket survived. Preserve the actual transcript. Run
   `python3 -B /absolute/path/to/verify.py` from the delivered checkout and the
   product's own regression tests. Run the same checks again on a clean checkout
   of the integrated commit. Keep the first result and every correction.
5. Score product and code separately, blind to method and timing. Award one
   point per demonstrated item in each row below. Record evidence per item.
   An incorrect price, lost ticket, missing integrated commit or unverified
   critical journey disqualifies a speed claim. Compare matched median wall
   times only at equal or better product and code scores, with completion counts,
   rework, usage and the full spread alongside. Keep every arm's raw results.

| Score | Five one-point checks |
| --- | --- |
| Product | Correct prices at boundaries, exact first save, cold lookup, protected duplicates, useful errors without data changes |
| Code | One source for each rule, clear entry point, bounded file access, executable regression tests, tests that expose a plausible integration fault |
