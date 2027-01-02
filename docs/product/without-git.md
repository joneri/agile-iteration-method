# Use AIM without Git

Keep your existing workspace and check-in process, including Unity Version
Control. You can [start in an existing project](existing-repositories.md)
without initializing Git or migrating history. Try a small change first.

> /aim start "In our current game, change the first upgrade price from 10 to
> 12 coins. Keep later prices unchanged. Use our existing tests and show me
> the price and remaining balance in a playable build. Leave check-in and
> release to me."

The agent can check the price at 11 and 12 coins, then ask a separate
reviewer to try the purchase on the same build. If the agent cannot run the
game, it should tell you which checks remain open. You can still decide
whether the new pace feels right after playing.

## Choose a safe way to work

| Situation | What to do |
| --- | --- |
| One bounded edit | Let one author use Direct. Compare changed paths, inspect the actual changes in your normal tools and run the project checks. |
| Independent tasks | Give each writer exclusive paths. For example, one edits the balance table while another edits a server test. Include related metadata and generated files in the plan. Run in parallel only if the builds and tests can coexist. |
| Shared scene, output directory, port or test database | Give it one writer at a time, or provide separate resources through your existing tools. If isolation is required and unavailable, pause that part. |
| Separate workspaces | Use your version-control tools to bring changes together in the intended target. Keep one authoritative backlog. Have the coordinator inspect the combined changes, rerun checks there and arrange independent review before acceptance. |

AIM's [worktree commands](../workflow/native-orchestration.md#choose-the-checkout-and-integrate)
`prepare` and `integrate` require Git and a suitable clean target. They cannot
merge arbitrary Unity Version Control branches. File comparison provides no
locking, backup, rollback or automatic check-in.

## What the agent can see

With no `.git` entry at the project root, [write-scope checks](../workflow/native-orchestration.md#check-actual-writes)
compare ordinary files across the workspace. The list of intended paths
defines what counts as outside the assignment. It does **not** limit the
scan. The file scan skips the root `.aim/` and directories named `.git`
or `__pycache__`. It does **not** apply `.gitignore` or your version-control
ignore rules. If a Git checkout exists but Git fails, resolve the failure
before relying on the comparison.

For Direct, ask the agent to capture a baseline before editing, then check
the same paths against it. Native captures a baseline for new coordinated
writers and accounts for concurrent assignments. Paths alone cannot identify who changed a file.
Preserve unexpected edits and check them with the owner.
A file edited and restored between snapshots can go undetected.

**Large projects can include caches and binary assets in the scan.** Keep
disposable output outside the project where practical. AIM 5.7.1 limits
the saved baseline JSON to 1,000,000 bytes. If it cannot be saved, report
the missing check. Use a suitable clean workspace or your existing change
view for manual inspection. Keep required checks open until satisfied.

## Reproduce the file check

From the root of a trusted AIM source checkout, run this [small example](../../examples/without-git/check_scope.py)
with Python 3.

```sh
python3 -B examples/without-git/check_scope.py
```

The example runs the packaged `aim_orchestrate.py scope` command in a
temporary folder with no Git on the command search path. It declares only
`Assets/Balance.json`, then checks the same baseline after each edit.
These are the observed `outside` lists.

```text
Only the intended edit []
Another file changed ["Assets/Audio.json"]
Generated file added ["Assets/Audio.json", "Library/cache.bin"]
```

The command still succeeds when it reports unexpected files. Read the list
before handing work over. This exercise uses sample files only. It does not
run Unity, contact a server or test a Unity Version Control integration.
