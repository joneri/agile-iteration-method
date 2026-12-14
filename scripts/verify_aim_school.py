#!/usr/bin/env python3
"""Exercise the real AIM School in desktop/mobile browsers; retain local proof.

Uses the installed Playwright CLI, like the existing AIM browser checks.
Serves this checkout on loopback by default; --url checks an existing preview.
Does not start or modify AIM runtime, install software, or accept product work.
"""
from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
from threading import Thread
import uuid

from verify_aim_ui import PlaywrightCli, VerificationError, utc_now

ROOT = Path(__file__).resolve().parents[1]

JOURNEY = r"""
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.goto(expected.url);
await page.getByRole('heading', {name: /Build a puzzle editor/}).waitFor();
await page.getByRole('link', {name: 'Prepare your project →', exact: true}).click();
await page.getByRole('tab', {name: 'New project', exact: true}).waitFor();
const newTab = page.getByRole('tab', {name: 'New project', exact: true});
await newTab.focus();
await page.keyboard.press('ArrowRight');
if (await page.getByRole('tab', {name: 'Already have a project?', exact: true}).getAttribute('aria-selected') !== 'true')
  throw Error('Setup keyboard navigation did not select existing project');
await page.keyboard.press('Home');
if (await newTab.getAttribute('aria-selected') !== 'true') throw Error('Setup Home failed');
await page.getByRole('link', {name: 'start lesson 1', exact: true}).click();
const choices = {
  1: ['button', 'journey'],
  2: ['reload', 'live'],
  4: ['expand', 'correct'],
  5: ['repeat', 'challenge'],
  6: ['accept', 'correct'],
};
const feedback = {};
const observations = [];
async function assertNoOverflow() {
  if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1))
    throw Error('Course requires horizontal scrolling');
}
for (let index = 1; index <= 6; index++) {
  const lesson = page.locator('#lesson-' + index);
  await lesson.getByRole('heading', {level: 2}).scrollIntoViewIfNeeded();
  if (!await lesson.locator('.lesson-goal').isVisible()) throw Error('Missing visible goal in lesson ' + index);
  if (await lesson.locator('.agent-application').getAttribute('open') === null)
    throw Error('In-project step is hidden in lesson ' + index);
  await assertNoOverflow();
  const answers = choices[index];
  if (answers) {
    feedback[index] = [];
    for (const answer of answers) {
      const button = lesson.locator('[data-answer="' + answer + '"]');
      await button.focus();
      await page.keyboard.press('Enter');
      if (await button.getAttribute('aria-pressed') !== 'true') throw Error('Choice not selected');
      const text = await lesson.locator('[data-feedback]').innerText();
      if (text.length < 60) throw Error('Choice has no explanatory feedback');
      feedback[index].push(text);
    }
    if (feedback[index][0] === feedback[index][1]) throw Error('Different choices received identical feedback');
  } else {
    // The title and stored board stay Harbor while the active old board differs.
    const saved = lesson.locator('.board-panel').first();
    const active = lesson.locator('#live-board');
    if (!await saved.innerText().then(text => text.includes('Harbor') && text.includes('3 pushes')))
      throw Error('Saved Harbor expectation missing');
    if (!await lesson.locator('.board-panel').last().innerText().then(text => text.includes('Open tab title: Harbor')))
      throw Error('Title no longer identifies Harbor');
    const positions = () => active.evaluate(el => [...el.querySelectorAll('i,b,em')]
      .map(piece => Number(getComputedStyle(piece).gridColumnStart)));
    if (JSON.stringify(await positions()) !== '[3,4,5]') throw Error('Initial old board is not one push from the goal');
    for (const order of [['now', 'reload'], ['reload', 'now']]) {
      await lesson.getByRole('button', {name: 'Reset both trials', exact: true}).click();
      if (await lesson.locator('#trial-takeaway').isVisible()) throw Error('Reset kept previous conclusion');
      if (!await lesson.locator('#result-now').innerText().then(text => text.includes('not tried')))
        throw Error('Reset kept an old trial result');
      for (const trial of order) {
        const button = lesson.locator('[data-trial="' + trial + '"]');
        await button.focus();
        await page.keyboard.press('Enter');
        const text = await lesson.locator('#observation').innerText();
        const result = await lesson.locator('#result-' + trial).innerText();
        const actual = await positions();
        if (trial === 'now') {
          if (JSON.stringify(actual) !== '[4,5,5]' || !result.includes('WRONG') || !text.includes('previous board'))
            throw Error('Immediate Play no longer exposes the wrong one-push Harbor win');
        } else if (JSON.stringify(actual) !== '[2,3,5]' || !result.includes('2 more') || !text.includes('replaced the old board')) {
          throw Error('Reload route does not show two remaining pushes or explain the hidden bug');
        }
        observations.push({trial, result, positions: actual, feedback: text});
      }
      if (!await lesson.locator('#trial-takeaway').isVisible()) throw Error('Both trials lost their shared explanation');
      if ((await lesson.locator('#observation').innerText()).includes('Now try'))
        throw Error('Feedback asks for an already completed trial');
      if (!await lesson.locator('#result-now').innerText().then(text => text.includes('WRONG')))
        throw Error('Reload erased the immediate-Play observation');
    }
    await lesson.locator('#final-state-check').screenshot({path: expected.output + '/harbor.png'});
  }
  await lesson.screenshot({path: expected.output + '/lesson-' + index + '.png'});
  await lesson.locator('.lesson-next a').click();
}
await page.locator('#course-finish').getByRole('heading', {level: 2}).waitFor();
await page.getByRole('link', {name: 'Try Harbor again', exact: true}).click();
await page.getByRole('button', {name: 'Reset both trials', exact: true}).click();
await page.goto(expected.url + '#school-install');
await page.locator('#school-install').waitFor({state: 'visible'});
// This deep link must reveal both the enclosing setup and terminal details.
await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
const copy = page.locator('[data-school-copy="school-install"]');
await copy.click();
await page.waitForFunction(() => document.querySelector('[data-school-copy="school-install"]').parentElement.querySelector('.school-copy-status').textContent.startsWith('Copied.'));
const copied = await page.evaluate(() => navigator.clipboard.readText());
if (copied !== await page.locator('#school-install').textContent()) throw Error('Copied terminal command differs from visible command');
if (!await copy.locator('..').innerText().then(text => text.includes('your project’s terminal')))
  throw Error('Terminal copy gives the wrong destination');
await page.goto(expected.url + '#lesson-1-prompt');
const agentCopy = page.locator('[data-school-copy="lesson-1-prompt"]');
await agentCopy.click();
await page.waitForFunction(() => document.querySelector('[data-school-copy="lesson-1-prompt"]').parentElement.querySelector('.school-copy-status').textContent.startsWith('Copied.'));
if (!await agentCopy.locator('..').innerText().then(text => text.includes('your coding agent’s chat')))
  throw Error('Agent copy gives the wrong destination');
const prompt = await page.locator('#lesson-1-prompt').textContent();
if (await page.evaluate(() => navigator.clipboard.readText()) !== prompt) throw Error('Agent clipboard lost prompt content');
// Denial must recover to an actual selectable prompt, with useful instructions.
await page.evaluate(() => Object.defineProperty(navigator.clipboard, 'writeText', {
  configurable: true, value: () => Promise.reject(new Error('Denied for verification')),
}));
await agentCopy.click();
await page.waitForFunction(() => document.querySelector('[data-school-copy="lesson-1-prompt"]').parentElement.querySelector('.school-copy-status').textContent.startsWith('Text selected'));
if (!await agentCopy.locator('..').innerText().then(text => text.includes('Text selected')))
  throw Error('Clipboard denial has no fallback');
if (await page.evaluate(() => getSelection().toString()) !== prompt) throw Error('Fallback did not select the actual prompt');
await page.goto(expected.url + '#existing-repo');
await page.locator('#existing-repo').waitFor({state:'visible'});
if (await page.getByRole('tab', {name:'Already have a project?', exact:true}).getAttribute('aria-selected') !== 'true')
  throw Error('Deep link failed to reveal existing-project tab');
await page.goto(expected.url + '#learning-from-mistakes');
for (const summary of await page.locator('#learning-from-mistakes summary').all()) {
  await summary.focus();
  await page.keyboard.press('Enter');
  if (!await summary.locator('..').evaluate(el => el.open)) throw Error('Help did not open by keyboard');
}
await assertNoOverflow();
await page.screenshot({path: expected.output + '/help.png'});
if (errors.length) throw Error('Browser errors: ' + errors.join('; '));
return {phase: expected.phase, feedback, observations, clipboardSuccessAndDenial: true,
  setupKeyboardAndDeepLinks: true, completeJourney: true, errors};
"""

NO_JS = r"""
const context = await page.context().browser().newContext({javaScriptEnabled: false,
  viewport: {width: 390, height: 844}});
try {
  const plain = await context.newPage();
  await plain.goto(expected.url);
  if (await plain.locator('[data-answer]:visible, [data-trial]:visible, [data-school-copy]:visible').count())
    throw Error('Nonfunctional JavaScript buttons are visible without JavaScript');
  const lesson = plain.locator('#lesson-3');
  if (!await lesson.innerText().then(text => text.includes('one push reaches the goal') && text.includes('two more to win')))
    throw Error('No-JavaScript learner cannot understand both outcomes');
  await plain.locator('#lesson-6 .lesson-next a').click();
  await plain.locator('#course-finish').getByRole('heading', {level:2}).waitFor();
  await plain.screenshot({path: expected.output + '/no-js.png'});
} finally { await context.close(); }
return {phase: 'no-js', readableAlternatives: true, finishReachable: true};
"""


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def run(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    executable = args.playwright_cli or shutil.which('playwright-cli')
    if not executable:
        wrapper = Path.home() / '.codex/skills/playwright/scripts/playwright_cli.sh'
        if wrapper.is_file():
            executable = str(wrapper)
    if not executable:
        raise VerificationError('An installed Playwright CLI is required; see the preview guide.')
    server = None
    if args.url:
        url = args.url
    else:
        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
        Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/school.html'
    result = {'status': 'failed', 'startedAt': utc_now(), 'url': url, 'checks': {}}
    base_config = json.loads(args.config.read_text()) if args.config else {}
    try:
        for name, viewport in [('desktop', (1440, 1000)), ('mobile', (390, 844))]:
            directory = output / name
            directory.mkdir(exist_ok=True)
            config = json.loads(json.dumps(base_config))
            browser = config.setdefault('browser', {})
            browser.setdefault('browserName', 'chromium')
            browser.setdefault('launchOptions', {'channel': 'chromium', 'headless': True})
            browser.setdefault('contextOptions', {}).update({
                'viewport': dict(zip(('width', 'height'), viewport)),
                'isMobile': name == 'mobile', 'hasTouch': name == 'mobile',
            })
            config_path = directory / 'browser.json'
            config_path.write_text(json.dumps(config))
            cli = PlaywrightCli(executable, directory, 'aim-school-' + uuid.uuid4().hex[:12])
            try:
                cli.run('open', 'open', url, '--config', str(config_path))
                cli.run('snapshot', 'snapshot')
                result['checks'][name] = cli.code(name, JOURNEY, {
                    'phase': name, 'url': url, 'output': str(directory),
                })
                if name == 'mobile':
                    result['checks']['no-js'] = cli.code('no-js', NO_JS, {
                        'url': url, 'output': str(directory),
                    })
            finally:
                cli.run('close', 'close')
        result['status'] = 'passed'
    except Exception as error:
        result['error'] = str(error)
    finally:
        if server:
            server.shutdown()
            server.server_close()
        result['finishedAt'] = utc_now()
        (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', help='Existing preview or public school.html URL; default serves this checkout.')
    parser.add_argument('--output', type=Path, default=Path('output/playwright/aim-school'))
    parser.add_argument('--config', type=Path, help='Optional Playwright CLI browser configuration.')
    parser.add_argument('--playwright-cli', help='Path to an installed Playwright CLI or wrapper.')
    args = parser.parse_args()
    try:
        result = run(args)
    except VerificationError as error:
        parser.exit(1, str(error) + '\n')
    print(f"AIM School verification {result['status']}: {args.output.resolve() / 'result.json'}")
    if result.get('error'):
        print(result['error'])
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
