// Run with Playwright available to Node. Check the image a guest actually receives.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium, webkit } = require('playwright');

const url = process.argv[2] || 'http://127.0.0.1:8766/school.html';
const output = path.resolve(process.argv[3] || 'output/invitations');

async function visit(browser, mobile) {
  const page = await browser.newPage({
    viewport: mobile ? {width: 375, height: 812} : {width: 1440, height: 900},
    isMobile: mobile, hasTouch: mobile, acceptDownloads: true,
  });
  const errors = [];
  const label = browser.browserType().name() + (mobile ? '-mobile' : '-desktop');
  const activate = locator => mobile ? locator.tap() : locator.click();
  const shot = name => page.screenshot({path: path.join(output, label + '-' + name + '.png')});
  page.setDefaultTimeout(6000);
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(new URL('.', url).href);
  const school = page.locator('.nav-links').getByRole('link', {name: 'AIM School', exact: true});
  await school.waitFor();
  await page.evaluate(() => document.fonts.ready);
  await shot('homepage');
  await activate(school);
  await page.waitForURL(url);
  await activate(page.getByRole('link', {name: 'Try the simulated invitation lab'}));
  await page.waitForURL('**/school.html#maker');
  await page.getByRole('heading', {name: /birthday invitation/i, level: 2}).waitFor();
  await page.evaluate(() => document.fonts.ready);
  await shot('start');

  const card = page.locator('#invitation');
  const download = async (button, name) => {
    const [file] = await Promise.all([page.waitForEvent('download'), activate(button)]);
    assert.match(file.suggestedFilename(), /[.]png$/i);
    const target = path.join(output, label + '-' + name + '.png');
    await file.saveAs(target);
    const bytes = await fs.readFile(target);
    assert.equal(bytes.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
    const matches = await card.evaluate(async (canvas, base64) => {
      const image = new Image();
      image.src = 'data:image/png;base64,' + base64;
      await image.decode();
      const decoded = document.createElement('canvas');
      decoded.width = image.naturalWidth;
      decoded.height = image.naturalHeight;
      if (decoded.width !== 1200 || decoded.height !== 1440) return false;
      const ctx = decoded.getContext('2d');
      ctx.drawImage(image, 0, 0);
      const pixels = c => c.getImageData(0, 0, decoded.width, decoded.height).data;
      const expected = pixels(canvas.getContext('2d'));
      return pixels(ctx).every((v, i) => v === expected[i]);
    }, bytes.toString('base64'));
    assert.ok(matches, 'Downloaded pixels differ from the current invitation');
    return bytes;
  };
  const top = page.locator('#maker [data-download]');
  const visitorsDownloads = [];
  page.on('download', file => visitorsDownloads.push(file.suggestedFilename()));
  const original = await download(top, 'original');
  await page.getByLabel('Start time').fill('19:00');
  const changed = await download(top, 'later');
  assert.ok(!original.equals(changed), 'Time edit left the downloaded image unchanged');
  assert.match(await card.getAttribute('aria-label'), /19:00/);
  const name = page.getByLabel('Name on card');
  await name.fill('   ');
  await activate(top);
  assert.ok(await name.evaluate(el => !el.validity.valid));
  await name.fill('Zoë María Alexandra Fernández Lindström');
  await page.getByLabel('Party date').fill('Sunday, 2 August');
  const place = page.getByLabel('Location', {exact: true});
  const address = 'Sankt Eriksgatan 101, stora samlingssalen på översta våningen, Stockholm';
  await place.fill(address);
  assert.equal(await place.inputValue(), address, 'Location was silently truncated');
  await download(top, 'long-address');
  await place.fill(address.repeat(3));
  assert.equal(await place.inputValue(), address.repeat(3));
  assert.ok(await place.evaluate(el => !el.validity.valid));
  assert.ok(await page.locator('#card-error').isVisible());
  await place.fill('Café Sol, Malmö');
  assert.ok(!await page.locator('#card-error').isVisible());
  await activate(page.getByText('Berry', {exact: true}));
  const personal = await download(top, 'personal');
  assert.ok(!personal.equals(changed));
  assert.match(await card.getAttribute('aria-label'), /Zoë.*Lindström.*2 August.*19:00.*Malmö/);
  assert.equal(visitorsDownloads.length, 4, 'Invalid fields must prevent export');
  await activate(page.locator('#maker').getByRole('link', {name: 'six lessons', exact: true}));
  await page.waitForURL('**#lesson-1');
  await activate(page.locator('#lesson-1 .lesson-next a'));
  await activate(page.locator('#lesson-2 .lesson-next a'));
  await page.waitForURL('**#lesson-3');
  const next = page.locator('#trial-action');
  assert.equal(await next.innerText(), '/aim reflect');
  await activate(next);
  assert.equal(await next.innerText(), 'Fix it.');
  assert.equal(await page.locator('#editor-time').innerText(), '19:00');
  assert.equal(await page.locator('#picture-result').innerText(), 'Fail');
  await shot('compare');
  assert.equal(await page.locator('#guest-time').innerText(), '18:00');
  await activate(next);
  assert.equal(await page.locator('#guest-time').innerText(), '19:00');
  assert.equal(await page.locator('#picture-result').innerText(), 'Pass');
  assert.equal(await next.innerText(), 'Move it to the park.');
  await activate(next);
  assert.equal(await page.locator('#guest-place').innerText(), 'Home');
  assert.equal(await page.locator('#place-result').innerText(), 'Fail');
  assert.equal(await page.locator('#picture-result').innerText(), 'Pass');
  await page.waitForFunction(() => document.querySelector('#place-result').textContent === 'Pass');
  assert.equal(await page.locator('#guest-place').innerText(), 'The park');
  assert.equal(await page.locator('#guest-time').innerText(), '19:00');
  await activate(next);
  assert.equal(await next.innerText(), '/aim reflect');
  assert.equal(await page.locator('#place-result').textContent(), '');
  assert.equal(visitorsDownloads.length, 4, 'Practice must never download a faulty card');
  const end = page.locator('#lesson-6');
  assert.match(await end.innerText(), /Zoë.*Lindström/);
  assert.ok(personal.equals(await download(end.locator('[data-download]'), 'final')),
    'The lesson changed the visitor’s own invitation');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  assert.deepEqual(errors, []);
  await page.close();
  console.log(label, 'passed');
}

(async () => {
  await fs.mkdir(output, {recursive: true});
  for (const engine of [chromium, webkit]) {
    const options = engine === chromium ? {channel: process.env.CHROMIUM_CHANNEL}
      : {executablePath: process.env.WEBKIT_EXECUTABLE};
    const browser = await engine.launch(options);
    try {
      for (const mobile of [false, true]) await visit(browser, mobile);
    } finally { await browser.close(); }
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
