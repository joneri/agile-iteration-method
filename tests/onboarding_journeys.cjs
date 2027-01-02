// Run with Playwright available to Node and a local checkout served over HTTP.
const assert = require('node:assert/strict');
const { chromium, webkit } = require('playwright');
const url = process.argv[2] || 'http://127.0.0.1:8766/';
const path = require('node:path');
const fs = require('node:fs/promises');
const output = process.argv[3] || '/tmp/aim-onboarding-proof';

(async () => {
  await fs.mkdir(output, {recursive:true});
  for (const [engine, label] of [[chromium,'chromium'], [webkit,'webkit']]) {
    if (process.env.AIM_BROWSER && process.env.AIM_BROWSER !== label) continue;
    const options = engine === chromium ? {channel: process.env.CHROMIUM_CHANNEL, executablePath: process.env.CHROMIUM_EXECUTABLE}
      : {executablePath: process.env.WEBKIT_EXECUTABLE};
    const browser = await engine.launch({...options, timeout:15000});
    try {
      for (const width of [1440,390,320]) {
        const page = await browser.newPage({viewport:{width,height:900},isMobile:width<500,hasTouch:width<500});
        const errors = [];
        page.on('pageerror', e => errors.push(e.message));
        async function landed(anchor) {
          await page.waitForURL('**/school.html#'+anchor);
          await page.waitForFunction(id => {
            const box = document.getElementById(id).getBoundingClientRect();
            return box.height > 0 && box.top >= -2 && box.top < innerHeight;
          }, anchor, {timeout:5000});
          assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
        }
        for (const from of ['.hero-copy .actions', '#get-started']) {
          for (const target of ['improve-project', 'build-project']) {
            await page.goto(url);
            await page.locator(from+' a[href="school.html#'+target+'"]').click();
            await landed(target);
          }
        }
        await page.goto(url);
        await page.locator('.hero-copy a[href="#method"]').click();
        await page.locator('#first-prompt').scrollIntoViewIfNeeded();
        await page.screenshot({path:path.join(output,`${label}-${width}-method.png`)});
        const first = await page.locator('#first-prompt').textContent();
        await page.locator('#method a[href="school.html#build-project"]').click();
        await landed('build-project');
        assert.equal(await page.locator('#project-build').textContent(),first);
        await page.locator('#build-project a[href="#try-list"]').click();
        await landed('try-list');
        await page.goto(new URL('school.html',url).href);
        await page.screenshot({path:path.join(output,`${label}-${width}-school.png`)});
        await page.locator('.setup-link').click();
        await landed('real-projects');
        await page.goto(new URL('index.html#model-choice',url).href);
        await page.locator('#model-choice summary').click();
        await page.locator('#model-choice a[href="school.html#project-budget"]').click();
        await landed('project-budget');
        assert.match(await page.locator('#project-budget').innerText(), /expected cost/);
        await page.locator('#project-budget a[href="#budget-lab"]').click();
        await landed('budget-lab');
        await page.locator('#desktop-setup summary').filter({hasText:'Prefer a terminal?'}).click();
        await page.locator('#desktop-setup a[href="index.html#start"]').click();
        await page.waitForURL('**/index.html#start');
        await page.locator('#agent-tab').waitFor({state:'visible'});
        assert.ok(await page.locator('#agent-install').isVisible());
        assert.ok(await page.locator('#terminal-install').isHidden());
        const labels = page.locator('#start strong');
        assert.equal(await labels.count(),2);
        assert.ok(await labels.evaluateAll(nodes => nodes.every(el =>
          getComputedStyle(el).color !== getComputedStyle(el.closest('#start')).backgroundColor)));
        await page.locator('#agent-tab').press('ArrowRight');
        assert.ok(await page.locator('#terminal-install').isVisible());
        await page.locator('#terminal-tab').press('ArrowLeft');
        await page.locator('#agent-tab').scrollIntoViewIfNeeded();
        await page.screenshot({path:path.join(output,`${label}-${width}-desktop.png`)});
        await page.locator('#score-bindings summary').click();
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
        await page.getByRole('link',{name:'Play the score demo'}).click();
        await page.locator('#collect').click();
        assert.equal(await page.locator('#remaining').textContent(),'20');
        await page.getByText('Compare pacing').click();
        await page.getByText('← Score cue').click();
        await page.getByText('AIM School').click();
        await page.waitForURL('**/school.html#project-roles');
        for (const [anchor, name, prompt] of [['improve-project','Improve my project','project-improve'], ['build-project','Build something new','project-build']]) {
          await page.goto(url);
          await page.screenshot({path:path.join(output,`${label}-${width}-homepage.png`)});
          await page.locator('#journey-choices').scrollIntoViewIfNeeded();
          await page.screenshot({path:path.join(output,`${label}-${width}-choices.png`)});
          await page.getByRole('link', {name: new RegExp(name)}).click();
          await page.waitForURL('**/school.html#'+anchor);
          await page.locator('#'+anchor).waitFor({state:'visible'});
          assert.ok(await page.locator('#'+anchor+' a[href="#real-projects"]').isVisible(), 'setup escape missing');
          await page.locator('#'+anchor+' a[href="#real-projects"]').click();
          await page.waitForURL('**/school.html#real-projects');
          await page.locator('#project-install').waitFor({state:'visible'});
          assert.ok((await page.locator('#project-install').textContent()).includes('npx skills add'));
          await page.goto(new URL('school.html#'+anchor,url).href);
          await page.locator('[data-school-copy="'+prompt+'"]').click();
          await page.waitForFunction(id => /Copied|Text selected/.test(document.querySelector('[data-school-copy="'+id+'"]').parentElement.querySelector('.school-copy-status').textContent),prompt);
          const expected = await page.locator('#'+prompt).textContent();
          const status = await page.locator('[data-school-copy="'+prompt+'"]').locator('..').locator('.school-copy-status').textContent();
          if (status.startsWith('Text selected')) {
            assert.equal(await page.evaluate(() => getSelection().toString()), expected);
          } else {
            await page.evaluate(() => {
              const field = document.createElement('textarea');
              field.id = 'onboarding-copy-check';
              document.body.append(field); field.focus();
            });
            await page.keyboard.press(process.platform === 'darwin' ? 'Meta+v' : 'Control+v');
            assert.equal(await page.locator('#onboarding-copy-check').inputValue(),expected);
            await page.locator('#onboarding-copy-check').evaluate(el=>el.remove());
          }
          assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
          await page.screenshot({path:path.join(output,`${label}-${width}-${anchor}.png`)});
        }
        await page.goto(url);
        await page.getByRole('link', {name:/Keep your board with BYOB/}).click();
        await landed('project-byob');
        assert.match(await page.locator('#project-byob-prompt').innerText(), /Don’t change anything yet/);
        assert.ok((await page.locator('#project-byob').textContent()).includes('does not approve'));
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
        await page.screenshot({path:path.join(output,`${label}-${width}-byob.png`)});
        await page.goto(new URL('school.html#check-understanding',url).href);
        const selfCheck = page.locator('#check-understanding');
        const question = selfCheck.getByText('One broken button, or three dependent features?', {exact:true});
        await question.click();
        assert.ok(await selfCheck.getByText(/One broken button:/).isVisible());
        await page.goto(new URL('index.html#djmelo-kanban',url).href);
        const showcase = page.locator('#djmelo-kanban');
        await showcase.waitFor({state:'visible'});
        assert.ok((await showcase.textContent()).includes('still to be demonstrated'));
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
        await page.screenshot({path:path.join(output,`${label}-${width}-djmelo.png`)});
        assert.deepEqual(errors,[]);
        console.log(`${label} ${width}px: CTAs, matching first request, budget, desktop tabs, score links, both project paths, setup, copy, BYOB and page errors PASS`);
        await page.close();
      }
    } finally { await browser.close(); }
  }
})().catch(error=>{console.error(error);process.exit(1);});
