# Preview and verify AIM School

The primary lessons guide a coding agent through a real existing project or
an empty folder, then teach features with worked scenarios. The six optional
practice exercises work in a browser without installation. A visitor can
personalise and download a birthday invitation. Lesson 3 simulates a separate
faulty app and never sends or downloads a file.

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
mobile. It tries both choices and keyboard activation, the time change, faulty picture,
correction, reset and long name example. It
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

## Downloaded pictures

With Playwright available to Node and its Chromium and WebKit browsers
installed, keep the local preview running and run

```sh
node tests/school_invitation.cjs http://127.0.0.1:8766/school.html
```

Set `CHROMIUM_CHANNEL` or `WEBKIT_EXECUTABLE` for alternative installed browsers.
The script follows the new AIM School link from the homepage. It opens the
actual downloads, decodes the PNGs and compares all pixels to the preview. It checks an edit to just the time, invalid input, personal
details, a colour change and a second download after the practice exercise.
Inspect the exported examples under `output/invitations` for legibility.
Use only sample details. The checks run at desktop and mobile widths.

## Editorial and practical review

Automation does not establish that a beginner understands a lesson. Ask a reader
who has not seen the implementation to follow the page without spoken help.
They should know what to do in the project, what result to expect, why it matters
and how to continue. Try the actual agent prompts in a disposable project when
changing their workflow; distinguish this from browser-only checks.

Give a fresh reader the lesson 3 link. Ask what guests will see, why that
matters and how they would verify a correction. The editor should shift to
19:00, the guest’s picture should still read 18:00 and the corrected example
should show 19:00 in both places. The visitor’s real download must keep their
own details. The app their agent builds can be correct on the first attempt.

Review changed method claims against the canonical sources, refresh the School
page fingerprint and affected assessments in
`github-pages/assets/aim-guidance-review.json`, then run the documentation audit,
publication/guidance tests and required repository checks. Keep release version,
source evidence and owner acceptance truthful. Publication uses the existing
GitHub Pages workflow and its release-readiness gate.

## 2 January 2027: independent real-project onboarding observations (AIM 5.7.1)

Two fresh observers started at the rendered website, with no implementation
notes. They independently chose the existing and new project links. Both
reported initial confusion about where to enter prompts and how to invoke AIM
when a host lacks slash-command routing. Both re-opened the revised page and
confirmed the host-specific directions and plain-language fallback resolved
that gap. They explained the six new worked scenarios, not merely a screenshot.

- **New project:** The observer installed the publicly distributed project-scoped
  skill via the official CLI, checked manifest productVersion 5.7.1, and loaded
  the installed skill manually in the active coding agent. The installed route
  helper chose Direct for both requests. A real Chromium test failed before a
  basic browser to-do list was implemented, passed at 1280 and 375 px afterward,
  then a new persistence regression failed before adding local storage and
  passed afterward alongside the original test. Manually entered Buy milk and
  Call Alex, completed only Buy milk, removed it, and confirmed Call Alex alone
  was unfinished after reload. A separate application host with native slash
  recognition was not launched. No external API or paid model call was made.
- **Existing project:** The observer installed the same public 5.7.1 package
  in an isolated existing Python coffee kiosk. Original test passed; actual
  HTTP pickup for two cups returned SEK 11 instead of 7, and delivery returned
  the correct 11. Discuss left sources/state unchanged; AIM's installed route
  helper chose Direct. A new HTTP regression failed on the wrong total before
  the product edit. After the one-line fix all three tests passed; the actual
  pickup API returned SEK 7 and delivery SEK 11. Reflect returned read-only,
  no prior recorded findings, proof of no benefit yet. No original user
  repository was changed.
- Both installs used local Python 3.9.6, Node 26.7.0/npm 11.19.0. The CLI
  reported Socket gptAnomaly and three Snyk flags without technical details.
  The existing 5.7.1 security review already inventories these reports. The
  instructions now distinguish a scanner flag from a finding and preserve
  the user's ability to review installation risk. Host restart and actual
  native command registration remain unverified; so do external board writes,
  Native coordination, every feature's execution, and artistic quality in
  the game itself. These are not claims of broad benchmark superiority.

Browser regressions:

```sh
python3 -m unittest discover -s tests -p test_onboarding_journeys.py
# With the checkout served on loopback and Playwright installed:
node tests/onboarding_journeys.cjs http://127.0.0.1:8766/
```

The new browser test uses the real links, deep links, setup, prompt copy or
selection, BYOB, worked answers and showcase. Chromium passed at 1440, 390 and
320 px; the existing practice invitation download passed Chromium desktop and
mobile. WebKit could not start from the available cached browser and was not
counted as passed. This does not substitute for native-host/provider trials.

## 2 January 2027 desktop follow-up

Checked the steps against the [Claude Code desktop quickstart](https://code.claude.com/docs/en/desktop-quickstart),
[Codex quickstart](https://learn.chatgpt.com/docs/quickstart) and
[VS Code agent guide](https://code.visualstudio.com/docs/agents/quickstart).
These are documentation checks. We did not verify native slash registration,
desktop installation, permissions or session restart inside those apps.

The cached WebKit 2248 failed to create a page with the installed Playwright
client. With a matching WebKit 2412 in temporary storage, the onboarding
script passed in WebKit and Chromium at 320, 390 and 1440 CSS pixels. It
exercises the desktop-first tab and keyboard switch to Terminal, follows
both project paths, checks copy or selection and follows the two score
pages back to School. A screenshot exposed dark host names on the dark
install panel. We corrected the contrast and added a regression check.
The separate invitation download script passed on desktop and mobile
layouts in both engines. These are emulated widths, without a physical phone.

For the [two actual assignments and score observations](../../examples/score-cue/),
one session built each page and a separate reviewer played both. The
disposable replay checks Story state across processes with one simulated
decision. The [no-Git example](without-git.md) exercised ordinary files.
No Unity client, external Trello write or remote agent was tested here.

## 2 January 2027 first request and School links

A new visitor used **Copy prompt** on the rendered homepage. A separate
agent received just that request in an empty project and built the list.
The visitor opened the resulting app at 1366 × 800 and a simulated 390 × 844,
added Buy milk and Call Alex, completed only Buy milk and deleted it.
Call Alex remained unchecked. The visitor followed the link to the same
request in School. The builder included local saving on the first pass,
so the guide asks readers to check for it before requesting a second change.

Replay with Playwright and a fresh app that uses standard controls.

```sh
node tests/first_request.cjs http://127.0.0.1:8766/ /path/to/generated/index.html
node tests/onboarding_journeys.cjs http://127.0.0.1:8766/
```

The first command repeated the result in Chromium at 1280 and 375 px.
The second exercised the project links, setup, prompt, board guidance and
the transition from a real budget request to simulated credits in Chromium
and WebKit at 1440, 390 and 320 px. We supplied the app location for the
visitor check. This trial did not test installation, desktop chat handoff,
physical phones, external board writes or provider billing.
