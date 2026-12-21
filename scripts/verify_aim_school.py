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
import sys
from threading import Thread
import uuid

from verify_aim_ui import PlaywrightCli, VerificationError, utc_now

ROOT = Path(__file__).resolve().parents[1]

COPY_PANELS = r"""
await page.goto(expected.url);
const activate = async locator => expected.mobile ? locator.tap() : locator.click();
await activate(page.getByRole('link', {name: 'Prepare your project →', exact: true}));
await page.locator('#school-install-chat').waitFor({state: 'visible'});
const ids = await page.locator('[data-school-copy]').evaluateAll(buttons => buttons.map(button => button.dataset.schoolCopy));
const measurements = [];
for (const id of ids) {
  if (id !== 'school-install-chat') await page.goto(expected.url + '#' + id);
  const source = page.locator('#' + id);
  await source.scrollIntoViewIfNeeded();
  const measure = await source.evaluate(el => {
    const rgb = color => color.match(/[\d.]+/g).map(Number);
    function background(node) {
      for (; node; node = node.parentElement) {
        const color = rgb(getComputedStyle(node).backgroundColor);
        if (color.length === 3 || color[3] === 1) return color.slice(0, 3);
        if (color[3] !== 0) throw Error('Translucent background requires compositing');
      }
      return [255, 255, 255];
    }
    const luminance = color => color.slice(0, 3).map(value => {
      value /= 255;
      return value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4;
    }).reduce((sum, value, index) => sum + value * [.2126, .7152, .0722][index], 0);
    function contrast(text, surface) {
      const a = luminance(text), b = luminance(surface);
      return (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
    }
    const panel = el.closest('.school-command');
    const button = panel.querySelector('[data-school-copy]');
    const text = getComputedStyle(el);
    const selection = getComputedStyle(el, '::selection');
    const selectionColor = rgb(selection.color), selectionBackground = rgb(selection.backgroundColor);
    const rect = button.getBoundingClientRect();
    const label = panel.querySelector('.command-label');
    return {
      text: text.color, background: background(el), contrast: contrast(rgb(text.color), background(el)),
      selectionText: selection.color, selectionBackground: selection.backgroundColor,
      selectionContrast: selectionBackground.length === 4 && selectionBackground[3] !== 1
        ? 0 : contrast(selectionColor, selectionBackground),
      buttonContrast: contrast(rgb(getComputedStyle(button).color), background(button)),
      labelContrast: contrast(rgb(getComputedStyle(label).color), background(label)),
      statusContrast: contrast(rgb(getComputedStyle(panel.querySelector('.school-copy-status')).color), background(panel)),
      fontSize: parseFloat(text.fontSize), userSelect: text.webkitUserSelect || text.userSelect,
      buttonWidth: rect.width, buttonHeight: rect.height,
    };
  });
  for (const property of ['contrast', 'selectionContrast', 'buttonContrast', 'labelContrast', 'statusContrast']) {
    if (measure[property] < 4.5) throw Error(id + ' ' + property + ' below 4.5:1: ' + measure[property]);
  }
  if (measure.fontSize < 15 || measure.userSelect === 'none') throw Error(id + ' prompt is too small or cannot be selected');
  if (expected.mobile && (measure.buttonWidth < 44 || measure.buttonHeight < 44))
    throw Error(id + ' copy target is smaller than 44px');
  if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1))
    throw Error(id + ' produces horizontal overflow');
  const text = await source.textContent();
  const copy = page.locator('[data-school-copy="' + id + '"]');
  await activate(copy);
  await page.waitForFunction(id => document.querySelector('[data-school-copy="' + id + '"]')
    .parentElement.querySelector('.school-copy-status').textContent.startsWith('Copied.'), id);
  // Paste through a trusted keyboard action: WebKit restricts readText/permissions.
  await page.evaluate(() => {
    const input = document.createElement('textarea');
    input.id = 'verification-paste';
    input.style.position = 'fixed';
    input.style.left = '-10000px';
    document.body.append(input);
    input.focus();
  });
  try {
    await page.keyboard.press(expected.pasteShortcut);
    if (await page.locator('#verification-paste').inputValue() !== text)
      throw Error(id + ' copied text differs from visible source');
  } finally { await page.locator('#verification-paste').evaluate(el => el.remove()); }
  await source.scrollIntoViewIfNeeded();
  if (['school-install-chat', 'school-install'].includes(id))
    await source.locator('..').locator('..').screenshot({path: expected.output + '/' + id + '.png'});
  measurements.push({id, ...measure, exactCopy: true});
}
const selections = [];
for (const id of ['school-install-chat', 'school-install']) {
  await page.goto(expected.url + '#' + id);
  const source = page.locator('#' + id);
  await source.scrollIntoViewIfNeeded();
  const restoreClipboard = await page.evaluateHandle(() => {
    const original = Object.getOwnPropertyDescriptor(navigator.clipboard, 'writeText');
    Object.defineProperty(navigator.clipboard, 'writeText', {
      configurable: true, value: () => Promise.reject(new Error('Denied for verification')),
    });
    return () => {
      if (original) Object.defineProperty(navigator.clipboard, 'writeText', original);
      else delete navigator.clipboard.writeText;
    };
  });
  try {
    await activate(page.locator('[data-school-copy="' + id + '"]'));
    await page.waitForFunction(id => document.querySelector('[data-school-copy="' + id + '"]')
      .parentElement.querySelector('.school-copy-status').textContent.startsWith('Text selected'), id);
    if (await page.evaluate(() => getSelection().toString()) !== await source.textContent())
      throw Error(id + ' manual-copy fallback selects different text');
    await source.locator('..').locator('..').screenshot({path: expected.output + '/' + id + '-selected.png'});
    selections.push({id, exactSelection: true});
  } finally {
    await restoreClipboard.evaluate(restore => restore());
    await restoreClipboard.dispose();
  }
  // Use an action that waits for stable layout after scrolling/screenshots.
  // This is native pointer word selection, independently of scripted fallback.
  await source.dblclick({position: {x: 10, y: 9}});
  const selected = await page.evaluate(() => getSelection().toString());
  if (!selected.trim() || !(await source.textContent()).includes(selected))
    throw Error(id + ' rendered text cannot be manually selected');
  await source.locator('..').locator('..').screenshot({path: expected.output + '/' + id + '-manual-selection.png'});
  selections.push({id, pointerSelection: true, selectedCharacters: selected.length});
}
return {phase: expected.phase, browser: await page.context().browser().version(), measurements, selections};
"""

JOURNEY = r"""
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.goto(new URL('index.html#project-learning', expected.url).href);
const learning = page.locator('#project-learning');
await assertNoOverflow();
await learning.screenshot({path: expected.output + '/project-learning.png'});
await learning.getByRole('link', {name: /AIM School/}).click();
await page.waitForURL('**/school.html#lesson-3');
const question = page.locator('#reflect-prompt');
if (!(await question.isVisible()) || (await question.innerText()) !== '/aim reflect')
  throw Error('Project learning must lead straight to the reflection command');
await page.goto(expected.url);
await page.getByRole('heading', {name: /birthday invitation/i}).waitFor();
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
  2: ['preview', 'file'],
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
  const optional = lesson.locator('.agent-application');
  if (!await optional.evaluate(el => el.open)) await optional.locator('summary').click();
  if (!await optional.locator('#lesson-' + index + '-prompt').isVisible())
    throw Error('Missing project prompt in lesson ' + index);
  await optional.locator('summary').click();
  if (index === 5) {
    await lesson.locator('#try-name').click();
    if (!await lesson.locator('#review-example').isVisible()) throw Error('Long name example unavailable');
  }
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
    const action = lesson.locator('#trial-action');
    const checks = lesson.locator('#trial-checks');
    const observe = async (editor, guest, explanation) => {
      const shown = await lesson.locator('#editor-time').innerText();
      const received = await lesson.locator('#guest-time').innerText();
      const feedback = await lesson.locator('#observation').innerText();
      if (shown !== editor || received !== guest || !feedback.includes(explanation))
        throw Error('Unexpected invitation trial: ' + JSON.stringify({shown, received, feedback}));
      observations.push({shown, received, feedback});
    };
    const advance = async () => {
      await action.focus();
      await page.keyboard.press('Enter');
    };
    const checkStart = async () => {
      await observe('19:00', '—', 'reports');
      if (await action.innerText() !== '/aim reflect' || await checks.isVisible())
        throw Error('The review must start without stale findings');
    };
    await checkStart();
    await advance();
    await observe('19:00', '18:00', 'hour early');
    if (await action.innerText() !== 'Fix it.')
      throw Error('Let the learner ask for the fix in plain language');
    if (!(await checks.isVisible()) || await checks.locator('#editor-result').innerText() !== 'Pass' ||
        await checks.locator('#picture-result').innerText() !== 'Fail')
      throw Error('The new check must catch the stale picture while the old check passes');
    await assertNoOverflow();
    await lesson.locator('#final-state-check').screenshot({path: expected.output + '/wrong-time.png'});
    await advance();
    await observe('19:00', '19:00', 'match');
    if (!(await checks.isVisible()) || await checks.locator('#picture-result').innerText() !== 'Pass')
      throw Error('The same check must pass after the correction');
    if (await action.innerText() !== 'Move it to the park.')
      throw Error('The next request must be a plain venue change');
    await advance();
    await observe('19:00', '19:00', 'remembered');
    if (await lesson.locator('#editor-place').innerText() !== 'The park' ||
        await lesson.locator('#guest-place').innerText() !== 'Home' ||
        await checks.locator('#place-result').innerText() !== 'Fail' ||
        await checks.locator('#picture-result').innerText() !== 'Pass')
      throw Error('A stale venue must fail even while both times pass');
    await lesson.locator('#final-state-check').screenshot({path: expected.output + '/caught-place.png'});
    await page.waitForFunction(() => document.querySelector('#place-result').textContent === 'Pass');
    await observe('19:00', '19:00', 'Home');
    if (await lesson.locator('#guest-place').innerText() !== 'The park' ||
        await action.innerText() !== 'Try again')
      throw Error('AIM must check and fix the invitation without a second prompt');
    await assertNoOverflow();
    await lesson.locator('#final-state-check').screenshot({path: expected.output + '/park.png'});
    await advance();
    await checkStart();
    if (await checks.isVisible()) throw Error('Stale check results after replay');
    await advance();
    await lesson.locator('#reset-trial').click();
    await checkStart();
  }
  await lesson.screenshot({path: expected.output + '/lesson-' + index + '.png'});
  await lesson.locator('.lesson-next a').click();
}
await page.locator('#course-finish').getByRole('heading', {level: 2}).waitFor();
await page.getByRole('link', {name: 'Try the time change again', exact: true}).click();
await page.getByRole('button', {name: '/aim reflect', exact: true}).click();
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
  if (await plain.locator('[data-answer]:visible, #trial-action:visible, [data-download]:visible, #try-name:visible, [data-school-copy]:visible').count())
    throw Error('Nonfunctional JavaScript buttons are visible without JavaScript');
  const lesson = plain.locator('#lesson-3');
  if (!await lesson.innerText().then(text => text.includes('19:00') && text.includes('18:00') && text.includes('hour early') &&
      text.includes('Move it to the park.') && text.includes('Home')))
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
                result['checks'][name + '-copy-panels'] = cli.code(name + '-copy-panels', COPY_PANELS, {
                    'phase': name + '-copy-panels', 'url': url, 'output': str(directory),
                    'mobile': name == 'mobile',
                    'pasteShortcut': 'Meta+V' if sys.platform == 'darwin' else 'Control+V',
                })
                if getattr(args, 'copy_panels_only', False):
                    continue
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
    parser.add_argument('--copy-panels-only', action='store_true',
                        help='Check prompt contrast, selection, touch/copy and wrapping only; supports WebKit configs.')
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
