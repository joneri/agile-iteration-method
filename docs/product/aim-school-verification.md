# Preview and verify AIM School

AIM School teaches a beginner to build and test a local puzzle editor with a
coding agent. Its six project steps share one create–save–play journey. Browser
exercises explain the decisions without requiring an installed editor.

## Local preview

From the repository root, run:

```sh
python3 -m http.server 8766 --bind 127.0.0.1
```

Open <http://127.0.0.1:8766/school.html>. Keep the terminal running. This serves
a private loopback preview; it does not start AIM runtime or publish the site.
Use another free port if necessary.

## Retained browser check

With an existing Playwright CLI and its Chromium browser available, run:

```sh
python3 scripts/verify_aim_school.py
```

The script starts its own temporary loopback server and closes it afterwards.
It uses the same installed CLI/wrapper convention as the other AIM browser
checks. It neither installs software nor modifies AIM runtime. Use
`--playwright-cli /path/to/playwright-cli` to select an installed CLI, or
`--config /path/to/browser.json` for a supported Playwright CLI browser config
(for example, a locally available executable). `--output` chooses the evidence
folder; the default is `output/playwright/aim-school`.

To check an already running preview or the published school, pass its exact URL:

```sh
python3 scripts/verify_aim_school.py --url http://127.0.0.1:8766/school.html
```

The check traverses setup, all six lessons, finish and recovery on desktop and
mobile. It tries both choices and keyboard activation, both Harbor orders and
reset, preserves the two trial observations, checks rendered piece positions,
exercises setup tabs and deep links, verifies copy contents and destination,
forces clipboard denial to check selection recovery, and checks readable
no-JavaScript alternatives. JSON results, CLI logs and screenshots stay in the
output folder. A failed check exits nonzero.

It also measures effective text/background, selection, label, status and button
contrast in every copyable prompt, including nested `details`. Normal text must
reach 4.5:1; mobile prompts must be at least 15px and copy targets at least 44px.
Each button's exact text is checked through a real copy and keyboard paste.
Setup and terminal prompts also receive native pointer word selection and clipboard-denial
checks, with selected-text screenshots. These checks use the system clipboard.

For a focused check with an already available WebKit browser, use a Playwright
CLI configuration with `browser.browserName` set to `webkit`:

```sh
python3 scripts/verify_aim_school.py --copy-panels-only --config webkit.json
```

This mode opens the actual preparation path, then checks every prompt on desktop
and at 390px mobile width with touch enabled. It avoids Chromium-only clipboard
permissions. WebKit emulation and pointer selection do not establish physical
iPhone long-press handles, system copy menus or share-sheet behavior.

## Editorial and practical review

Automation does not establish that a beginner understands a lesson. Ask a reader
who has not seen the implementation to follow the page without spoken help.
They should know what to do in the project, what result to expect, why it matters
and how to continue. Try the actual agent prompts in a disposable project when
changing their workflow; distinguish this from browser-only checks.

For Harbor, require these observations together: correct saved puzzle, correct
visible title, previous one-push board still active, erroneous immediate win,
correct board after reload, and the explanation that reloading conceals the live
view failure. The simulation does not imply every learner-built editor has that
bug. A correct editor should pass both routes.

Review changed method claims against the canonical sources, refresh the School
page fingerprint and affected assessments in
`github-pages/assets/aim-guidance-review.json`, then run the documentation audit,
publication/guidance tests and required repository checks. Keep release version,
source evidence and owner acceptance truthful. Publication uses the existing
GitHub Pages workflow and its release-readiness gate.
