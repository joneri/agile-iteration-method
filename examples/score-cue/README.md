# How a score panel gets two specialists

[Play the score cue](../../github-pages/assets/score-cue/index.html) and
[compare the two reward speeds](../../github-pages/assets/score-cue/pace.html)
by opening these files in a browser from a local checkout. The pages run
offline. For a phone-sized test, set the viewport to 320 × 568. Collect once.
What did you earn, how much do you have and what remains? Play to the goal,
restart and try the two speeds. Which would you keep?

## Inspect the actual profiles

[Before](before.yaml) is the installer's complete project profile.
[After](after.yaml) is the complete output of the binding preview.
The developer gets [score-layout](skills/score-layout.md) to keep the gain
visible, label the numbers and size the controls. The reviewer gets
[score-review](skills/score-review.md) to play before reading the code,
test resets and report what they could see. Both instructions are small,
real project files supplied with this example. Neither requires an external
design service. Neither enables an audio tool or a Unity installation.

The role names and bundled engineering skills stay the same. The Product
Owner still decides which player outcome matters. The Technical Delivery
Owner still coordinates the two files and verifies the combined result.

AIM 5.7.1 already instructs the agent to inspect the project and match skills
during coordinated setup. The installer alone seeds the profile. For this
example the agent read [the request](requirements.md) and both skills, then
supplied the two matches to a read-only preview in a development checkout.
The released 5.7.1 CLI does not expose that preview option.
The preview validates the paths and generates the YAML. It does not decide
which design judgment is correct. The profile still says
`needs_calibration`. No general repository calibration took place.

## Try the profiles with your installed version

Use Python 3 in a trusted checkout containing this example. From its root run

```sh
python3 -B examples/score-cue/reproduce.py
diff -u examples/score-cue/before.yaml examples/score-cue/after.yaml
```

The comparison reports the eight added lines and exits with status 1 for
a difference. [The script](reproduce.py) creates a temporary project and
a separate installer home. It compares the installed profile with
`before.yaml`, loads the recorded `after.yaml` into the disposable project
and checks which skill AIM finds in each phase on both files. It then replays
the Story exercise below. The temporary files are removed on exit.

If the CLI advertises `--preview-binding`, the script also regenerates the
second profile, compares its bytes and checks the original digest before
writing. The script reports which path it took.

<details>
<summary>Original generation commands for a checkout with the preview option</summary>

The original configuration commands, with a fresh temporary directory, were

```sh
tmp=$(mktemp -d)
mkdir "$tmp/home" "$tmp/score-cue"
cp -R examples/score-cue/skills examples/score-cue/requirements.md "$tmp/score-cue/"
python3 scripts/aim_install.py --non-interactive --target "$tmp/score-cue" --home "$tmp/home" --adapter codex --dry-run
python3 scripts/aim_install.py --non-interactive --target "$tmp/score-cue" --home "$tmp/home" --adapter codex --apply
cp "$tmp/score-cue/aim.roles.yaml" "$tmp/before.yaml"
tool=skills/agile-iteration-method/scripts/aim_engineering.py
python3 "$tool" --repo "$tmp/score-cue" profiles --only roles \
  --preview-binding dev score-layout skills/score-layout.md \
  --preview-binding reviewer score-review skills/score-review.md > "$tmp/preview.json"
python3 - "$tmp" <<'PY'
import hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1])
result = json.loads((root / "preview.json").read_text())
profile = root / "score-cue/aim.roles.yaml"
proposed = result["preview"].encode("utf-8")
if not result["valid"] or proposed != pathlib.Path("examples/score-cue/after.yaml").read_bytes():
    raise SystemExit("Inspect the changed proposal before continuing.")
if hashlib.sha256(profile.read_bytes()).hexdigest() != result["originalSha256"]:
    raise SystemExit("Profile changed. Preview again.")
profile.write_bytes(proposed)
PY
python3 "$tool" --repo "$tmp/score-cue" profiles --only roles
python3 "$tool" --repo "$tmp/score-cue" focus --phase implementation --file index.html
python3 "$tool" --repo "$tmp/score-cue" focus --phase review --file index.html
```

</details>

## Try two independent decisions

The [two Stories](stories.json) started together on the local AIM board.
The coordinator assigned one real developer session to each file. Each
read the implementation skill. A third session read the reviewer skill
and tried both pages independently in Chromium with reduced motion and
keyboard input before inspecting the implementation.

| Story | What the reviewer saw at 320 × 568 |
| --- | --- |
| US-CUE | A gold star and +10 appeared immediately, with 10 total and 20 left. The gain persisted. Further input stopped at 30. Reset cleared the gain and stars. |
| US-PACE | Six +5 actions and three +10 actions reached the same goal. Resetting one round preserved the other. The final question required vertical scrolling. |

Both observations went to Review. The developer of US-CUE also caught and
fixed a button that moved after the first tap. We checked the links again
in the assembled site layout. No player preference or real acceptance is
inferred from these checks.

The replay checks the exact page digests before reusing those observations.
It calls the packaged Story CLI in fresh processes, simulates one owner
decision in a separate temporary board and reads the board and pending
decisions again. Expect `US-CUE` in `done` and only `US-PACE` in `review`.
The replay does not launch agents. The live exercise used host delegation
and AIM Story tracking. It did not run a complete Native delivery graph,
restart a desktop app or update an external board.

For a live exercise, ask “Build both score pages in this practice project.
Let me try and accept them separately. Have someone else play both pages.”
Check whether independent review was available. Try the combined
navigation and open the pending decisions. Accept only the result you
actually approve. Reopen the project in a fresh session and ask AIM which
decision remains. If no independent session is available, leave review open.
