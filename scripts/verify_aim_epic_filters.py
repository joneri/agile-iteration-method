#!/usr/bin/env python3
"""Exercise Board filters with a disposable catalogue and the production compact projection."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import uuid

from aim_ui import build_board, _story_view
from aim_ui_control import resolve_product_version
from verify_aim_ui import PlaywrightCli, require

ROOT = Path(__file__).resolve().parents[1]
TITLES = ['Account recovery', 'Order tracking', 'Team invitations', 'Saved addresses',
          'Invoice delivery', 'Workspace access', 'Payment reminders', 'Delivery preferences']


def fixture(count, total, active=1, backlog=0):
    epics = [dict(id=f'EPIC-{i+1}', title=f'{TITLES[i % len(TITLES)]} {i+1}') for i in range(count)]
    stories = []
    for i in range(total):
        column = 'in_progress' if i < active else 'backlog' if i < active + backlog else 'done'
        stories.append(dict(id=f'US-{i+1}', epicId=epics[i % count]['id'], priority=i+1,
                            title=['Request a new sign-in link', 'Track an order', 'Invite a colleague',
                                   'Save a delivery address', 'Email a receipt', 'Join a workspace'][i % 6],
                            status='ready' if column == 'backlog' else column, column=column,
                            work=dict(column=column), deliveryIds=[], persona='Customer',
                            need='Manage my account', benefit='Work independently',
                            acceptanceCriteria=[dict(id='AC-1', text='The change is visible after reload.')]))
    return dict(version=1, configured=True, valid=True, epics=epics, stories=stories, deliveries=[])


def run(output, executable, baseline):
    output.mkdir(parents=True, exist_ok=False)
    cli = PlaywrightCli(executable, output, 'epic-' + uuid.uuid4().hex)
    with TemporaryDirectory() as tmp:
        base = build_board(Path(tmp), view='stories')
    base['product'] = dict(version=resolve_product_version())
    source = fixture(58, 78)
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path in ('/api/board?view=stories', '/api/board?view=all-stories'):
                requests.append(self.path)
                view = self.path.split('=')[1]
                board = _story_view(source, base['productContext'], expanded=view == 'all-stories')
                data = json.dumps(dict(base, source=dict(base['source'], view=view, refreshMs=500),
                                       storyBoard=board)).encode()
                mime = 'application/json'
            else:
                name = 'index.html' if self.path == '/' else self.path[1:]
                if name not in ('index.html', 'styles.css', 'app.js', 'graph-views.js', 'product-views.js'):
                    return self.send_error(404)
                data = (ROOT / 'aim-ui' / name).read_bytes()
                mime = 'text/html' if name.endswith('html') else 'text/css' if name.endswith('css') else 'text/javascript'
            self.send_response(200)
            self.send_header('Content-Type', mime + '; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    results = {}
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            cli.run('open', 'open', f'http://127.0.0.1:{server.server_port}/', '--browser', 'chromium')
            for name, count, total in [('typical', 58, 78), ('large', 300, 3000), ('small', 3, 4)]:
                source = fixture(count, total)
                results[name] = cli.code(name, """
await page.waitForFunction(n => document.querySelector('#story-summary').innerText.startsWith(n+' User'), expected.total);
const sizes = {};
for (const width of [1280, 390, 320]) {
  await page.setViewportSize({width, height: 840});
  await page.reload();
  await page.waitForFunction(n => document.querySelector('#story-summary').innerText.startsWith(n+' User'), expected.total);
  const stat = await page.evaluate(() => {
    const f = document.querySelector('#story-filters');
    const samples = [];
    for (let i=0; i<5; i++) {
      const t = performance.now();
      render(state.board, {preserveViewport:true});
      document.querySelector('#story-board').getBoundingClientRect();
      samples.push(performance.now()-t);
    }
    return {active:document.querySelector('#epics-active')?.textContent,
      all:document.querySelector('#epics-all')?.textContent, height:f.offsetHeight, boardTop:document.querySelector('#story-board').getBoundingClientRect().top,
      cards:document.querySelectorAll('#story-board [data-story-id]').length,
      overflow:document.documentElement.scrollWidth-innerWidth, samples};
  });
  if (stat.cards !== Math.min(expected.total, 6)) throw Error('Wrong number of detailed cards');
  const done = await page.locator('#story-board [data-column="done"] .column-count').innerText();
  if (Number(done) !== expected.total-1) throw Error('Wrong Done count');
  if (!expected.baseline && (stat.height > 80 || stat.overflow || stat.active !== 'Active (1)'
      || stat.all !== 'All Epics ('+expected.count+')')) throw Error(JSON.stringify(stat));
  sizes[width] = stat;
  await page.screenshot({path:expected.path+'-'+width+'.png'});
}
return {phase:expected.name,sizes};
""", dict(path=str(output / name), total=total, name=name, count=count, baseline=baseline))
            require(requests and all(r.endswith('=stories') for r in requests), 'Unexpected full load')
            if not baseline:
                source = fixture(58, 78)
                results['keyboard'] = cli.code('keyboard', """
await page.waitForFunction(() => document.querySelector('#epics-all').textContent === 'All Epics (58)');
await page.locator('#epics-all').press('Enter');
const input = page.locator('#epic-search');
if (!await input.evaluate(el => document.activeElement === el)) throw Error('No search focus');
await input.fill('team invit');
await page.screenshot({path:expected.path});
if (await page.locator('.epic-result').count() !== 7) throw Error('Wrong title matches');
await input.fill('epic-58');
await input.press('ArrowDown');
if (await page.evaluate(() => document.activeElement.dataset.storyEpic) !== 'EPIC-58') throw Error('Wrong match');
await page.keyboard.press('Enter');
if (await page.locator('#story-done-toggle').innerText() !== 'Show more (1)') throw Error('Lost old Done');
if (await page.locator('#story-board [data-story-id]').count()) throw Error('Unrequested card detail');
return {phase:'keyboard', deferred:1};
""", dict(path=str(output / 'search.png')))
                require(all(r.endswith('=stories') for r in requests), 'Epic search requested full history')
                results['older'] = cli.code('older', """
await page.locator('#story-done-toggle').click();
await page.locator('#story-board [data-story-id="US-58"]').waitFor();
await page.locator('#story-done-toggle').click();
await page.getByRole('button',{name:'Show more (1)'}).waitFor();
await page.locator('#epic-shortcut').press('Enter');
await page.locator('#story-board [data-story-id="US-1"]').waitFor();
await page.locator('#epics-active').press('Enter');
await page.locator('#epic-search').press('Enter');
if (await page.locator('#epic-shortcut').getAttribute('aria-pressed') !== 'true') throw Error('Enter did not select');
await page.locator('#epics-all').press('Enter');
await page.locator('#epic-search').fill('EPIC-');
await page.evaluate(() => {
  document.querySelector('#epic-search').setSelectionRange(1, 3);
  document.querySelector('#epic-results').scrollTop = 240;
});
return {phase:'older'};
""")
                source = fixture(58, 78, active=0)
                results['poll'] = cli.code('poll', """
await page.waitForFunction(() => document.querySelector('#epics-active').disabled);
const state = await page.evaluate(() => {
  const input = document.activeElement;
  return [input.id, input.value, input.selectionStart, input.selectionEnd,
          document.querySelector('#epic-results').scrollTop];
});
if (JSON.stringify(state) !== JSON.stringify(['epic-search','EPIC-',1,3,240])) throw Error(JSON.stringify(state));
await page.keyboard.press('Escape');
if (await page.evaluate(() => document.activeElement.id) !== 'epics-all') throw Error('Escape lost focus');
if (await page.locator('#epic-shortcut').getAttribute('aria-pressed') !== 'true'
    || await page.locator('#story-board [data-story-id]').count() !== 1) throw Error('Lost selection');
await page.locator('#epic-shortcut').press('Enter');
return {phase:'poll',state};
""")
                source = fixture(58, 78, active=2)
                results['reopen'] = cli.code('reopen', """
await page.waitForFunction(() => document.querySelector('#epics-active').textContent === 'Active (2)');
await page.locator('#epics-active').click();
await page.locator('#epic-search').press('ArrowDown');
await page.keyboard.press('ArrowDown');
return {phase:'reopen'};
""")
                source = fixture(58, 78)
                results['removed'] = cli.code('removed', """
await page.waitForFunction(() => document.querySelector('#epics-active').textContent === 'Active (1)');
if (await page.evaluate(() => document.activeElement.id) !== 'epic-search') throw Error('Focus left the picker');
await page.locator('#epic-search').press('ArrowDown');
return {phase:'removed'};
""")
                source = fixture(58, 78, active=0)
                results['empty-active'] = cli.code('empty-active', """
await page.waitForFunction(() => document.querySelector('#epics-active').disabled);
if (await page.evaluate(() => document.activeElement.id) !== 'epic-search') throw Error('No search fallback');
await page.keyboard.press('Escape');
if (await page.evaluate(() => document.activeElement.id) !== 'epics-all') throw Error('No enabled opener');
return {phase:'empty-active'};
""")
                source = fixture(0, 0)
                results['empty'] = cli.code('empty', """
await page.waitForFunction(() => document.querySelector('#story-filters').hidden);
if (!await page.locator('#story-board-note').isVisible()) throw Error('Empty project missing guidance');
return {phase:'empty'};
""")
                source = fixture(3, 3, active=0, backlog=3)
                results['backlog'] = cli.code('backlog', """
await page.waitForFunction(() => document.querySelector('#epics-backlog').textContent === 'Backlog (3)');
if (!await page.locator('#epics-active').isDisabled()) throw Error('Backlog became active');
await page.locator('#epics-backlog').click();
await page.locator('#epic-search').fill('missing');
if (await page.locator('.epic-result').count()) throw Error('Unrelated match');
await page.locator('#epic-search').fill('Order tracking');
await page.locator('#epic-search').press('Enter');
if (await page.locator('#story-board [data-story-id]').count() !== 1) throw Error('Wrong Backlog filter');
await page.locator('[data-view=graph]').click();
await page.waitForFunction(() => document.querySelectorAll('[data-graph-story]').length === 3);
await page.locator('[data-view=stories]').click();
await page.locator('#story-board [data-story-id="US-2"]').waitFor();
if (await page.locator('#story-board [data-story-id]').count() !== 1) throw Error('Graph lost filter');
await page.locator('#epic-shortcut').click();
return {phase:'backlog',graph:3};
""")
                source = fixture(3, 3)
                source['stories'][0]['historical'] = True
                results['history'] = cli.code('history', """
await page.locator('#story-history').waitFor();
if (!await page.locator('#epics-active').isDisabled()) throw Error('Past activity reported live');
await page.locator('#story-history').click();
await page.getByRole('heading',{name:'History',exact:true}).waitFor();
await page.locator('#epics-all').click();
if (await page.locator('.epic-result').count() !== 1) throw Error('Wrong historical scope');
await page.locator('.epic-result').click();
await page.locator('#story-board [data-story-id="US-1"]').waitFor();
await page.locator('#story-history').click();
await page.getByRole('heading',{name:'User Stories',exact:true}).waitFor();
return {phase:'history'};
""")
                source = fixture(300, 3000, active=300, backlog=300)
                source['epics'][0]['title'] = '<b>Long name</b>' + 'Long' * 90
                results['busy'] = cli.code('busy', """
await page.waitForFunction(() => document.querySelector('#epics-active').textContent === 'Active (300)');
if (await page.locator('#epics-backlog').innerText() !== 'Backlog (300)') throw Error('Mixed counts');
const sizes = [];
for (const width of [320, 390, 720, 1280]) {
  await page.setViewportSize({width, height:700});
  const size = await page.locator('#story-filters').evaluate(f => [f.offsetHeight,
    f.scrollWidth-f.clientWidth, document.documentElement.scrollWidth-innerWidth]);
  if (size[0] > 80 || size[1] || size[2]) throw Error('Overflow at '+width+' '+size);
  sizes.push([width,...size]);
}
await page.setViewportSize({width:320,height:640});
await page.locator('#epics-active').click();
if (await page.locator('.epic-result').count() !== 300) throw Error('Missing active Epics');
if (await page.locator('.epic-result b').count()) throw Error('Epic name treated as markup');
if (await page.locator('#epic-results').evaluate(e => e.scrollWidth > e.clientWidth)) throw Error('Long name');
await page.locator('#epic-search').fill('EPIC-300');
await page.locator('#epic-search').press('Enter');
await page.locator('#story-board [data-story-id="US-300"]').waitFor();
return {phase:'busy',sizes};
""")
        finally:
            server.shutdown()
            cli.run('close', 'close')
            (output / 'result.json').write_text(json.dumps(dict(results=results, requests=requests), indent=2))
    print(json.dumps(results))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--playwright-cli', default=str(Path.home()/'.codex/skills/playwright/scripts/playwright_cli.sh'))
    parser.add_argument('--baseline', action='store_true')
    args = parser.parse_args()
    run(args.output.resolve(), args.playwright_cli, args.baseline)
