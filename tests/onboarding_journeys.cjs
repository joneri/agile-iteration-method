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
        await page.waitForURL('**/school.html#project-byob');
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
        console.log(`${label} ${width}px: both project paths, setup, copy, BYOB and page errors PASS`);
        await page.close();
      }
    } finally { await browser.close(); }
  }
})().catch(error=>{console.error(error);process.exit(1);});
