"""Check assignment-level activity in an isolated Board with real polling."""
import argparse
import json
from pathlib import Path
import sys
import uuid

import aim_ui_control as control
from verify_aim_ui import PlaywrightCli, isolated_state, require, utc_now

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from test_aim_activity import ActivityTests, seed
from aim_quality.progress import activity_target


def run(output, executable):
    output.mkdir(parents=True, exist_ok=False)
    case = ActivityTests()
    case.setUp()
    case.repo = case.repo.resolve()
    cli = PlaywrightCli(executable, output, "activity-" + uuid.uuid4().hex)
    try:
        statuses = seed(case)
        with isolated_state(case.repo / "instances"):
            server = control.start(case.repo, open_browser=False)
            try:
                cli.run("open", "open", server["url"], "--browser", "chromium", "--idle-timeout", "120000")
                cli.code("baseline", """
await page.setViewportSize({width:1440,height:960});
await page.waitForSelector('#story-board [data-story-id="US-0-0"]');
const cards = page.locator('#story-board [data-column="backlog"] [data-story-id]');
if (await cards.count() !== 36 || await page.locator('#story-board [data-column="in_progress"] [data-story-id]').count())
  throw Error('Expected 33 inactive cards and 3 unassigned Stories in Backlog');
const labels = {unknown:'Activity unknown', queued:'Queued', pending_rework:'Pending rework',
                failed:'Failed', blocked:'Blocked'};
const data = await (await page.request.get(new URL('/api/board', page.url()).href)).json();
const report = data.storyBoard.activityReport;
if(report.active.activities || report.registered.activities!==7 || report.registered.stories!==15 ||
   report.registered.deliveries!==5) throw Error('Bad API counts');
for(const [id,status] of Object.entries(expected.statuses)){
  const label = await page.locator('#story-board [data-story-id="'+id+'"] .story-priority').textContent();
  if(label !== labels[status] || report.stories[id].status!==status) throw Error(id+' '+label);
}
await page.screenshot({path:expected.path});
for (const [status,count] of Object.entries({pending_rework:8, failed:5, queued:4, blocked:1, unknown:15})) {
  await page.locator('#filter-'+status).click();
  if(await cards.count() !== count) throw Error('Filter '+status);
}
await page.locator('#filter-all').click();
await page.locator('#story-board [data-story-id="US-0-0"] summary').click();
return {phase:'baseline', cards:36};
""", dict(statuses=statuses, path=str(output/"baseline.png")))
                d = case.document["deliveries"][0]
                worker = activity_target(d, d["activityReceipts"][0])
                case.mutate("worker-event", dict(worker, operationId="live", event="heartbeat",
                                                 data=dict(observedAt=utc_now(), source="host", agentId="host/a")))
                cli.code("confirmed", """
await page.waitForFunction(()=>Array.from(document.querySelectorAll('#story-board .story-priority'))
  .filter(n=>n.textContent==='Working').length===11);
const text = await page.locator('#activity-counts').textContent();
if(!text.includes('1 agent') || !text.includes('1 activity') || !text.includes('11 stories') ||
   !text.includes('1 delivery')) throw Error(text);
const first = page.locator('#story-board [data-story-id="US-0-0"]');
if(await page.locator('#story-board [data-column="in_progress"] [data-story-id]').count()!==11) throw Error('Active cards missing');
if(!await first.locator('details').evaluate(el=>el.open)) throw Error('Details collapsed');
await first.locator('summary').click();
await page.locator('#filter-working').click();
await page.screenshot({path:expected.path});
return {phase:'confirmed', working:11};
""", dict(path=str(output/"confirmed.png")))
                cli.code("offline", """
await page.route('**/api/board?view=stories', route=>route.abort());
await page.waitForFunction(()=>document.querySelector('#activity-counts').textContent.includes('0 activities'));
if (await page.locator('#story-board [data-story-id]').count()) throw Error('Offline still working');
await page.locator('#filter-unknown').click();
if (await page.locator('#story-board [data-column="backlog"] [data-story-id]').count()!==15) throw Error('Stale filter');
await page.unroute('**/api/board?view=stories');
await page.waitForFunction(()=>document.querySelector('#activity-counts').textContent.includes('1 activity'));
await page.locator('#filter-working').click();
await page.setViewportSize({width:390,height:844});
await page.evaluate(()=>Promise.all(document.getAnimations().map(animation=>animation.finished.catch(()=>{}))));
if (await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1)) throw Error('Overflow');
const bounds = await page.locator('#story-board .story-card').first().boundingBox();
if (!bounds || bounds.x<0 || bounds.x+bounds.width>390) throw Error('Filtered work offscreen '+JSON.stringify(bounds));
await page.screenshot({path:expected.path});
return {phase:'offline', recovered:true};
""", dict(path=str(output/"mobile.png")))
                case.mutate("worker-event", dict(worker, operationId="stop", event="stopped",
                    data=dict(source="host", state="terminated", reason="Closed session", writerStopped=True)))
                cli.code("interrupted", """
await page.locator('#filter-interrupted').click();
if(await page.locator('#story-board [data-story-id]').count()!==11) throw Error('Missing interrupted work');
return {phase:'interrupted'};
""")
                case.mutate("activity", dict(deliveryId=d["id"], activityId=worker["activityId"],
                                             status="running", session="new-session"))
                retry = activity_target(d, case.document["deliveries"][0]["activityReceipts"][-1])
                require(retry["attempt"] == 2, "Missing new attempt")
                case.mutate("worker-event", dict(retry, operationId="retry-live", event="heartbeat",
                                                 data=dict(observedAt=utc_now(), source="worker")))
                cli.code("expiry", """
await page.locator('#filter-working').click();
if(!(await page.locator('#activity-counts').textContent()).includes('Agent count unknown')) throw Error('Inferred agent');
await page.clock.install();
await page.waitForTimeout(2600);
await page.clock.fastForward(301000);
await page.waitForFunction(()=>document.querySelector('#activity-counts').textContent.includes('0 activities'));
if (await page.locator('#story-board [data-story-id]').count()) throw Error('Expiry still working');
await page.locator('#filter-stale').click();
if (await page.locator('#story-board [data-story-id]').count()!==11) throw Error('Expiry not shown');
return {phase:'expiry',expired:true};
""")
            finally:
                require(control.stop(case.repo).get("stopped"), "Unconfirmed UI cleanup")
                cli.run("close", "close")
    finally:
        case.doCleanups()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--playwright-cli", default=str(Path.home()/".codex/skills/playwright/scripts/playwright_cli.sh"))
    args = parser.parse_args()
    run(args.output.resolve(), args.playwright_cli)
    print(json.dumps(dict(status="passed", output=str(args.output))))
