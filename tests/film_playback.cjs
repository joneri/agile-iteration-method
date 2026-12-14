// With Playwright WebKit and a preview server supporting HTTP ranges:
// node tests/film_playback.cjs http://127.0.0.1:8080/
const assert = require('node:assert/strict');
const { webkit, devices } = require('playwright');

async function check(browser, home, scenario) {
  const page = await browser.newPage(devices['iPhone 12 Mini']);
  page.setDefaultTimeout(10000);
  const stalled = scenario === 'startup stalled';
  const address = new URL(scenario === 'normal' ? '' : '#film', home);
  if (stalled) address.searchParams.set('filmcheck', '1');
  const target = address.href;
  const retry = scenario === 'both unavailable';
  const blocked = scenario === 'play rejected';
  if (retry || scenario === 'original unavailable') {
    await page.route(retry ? '**/aim-5*.mp4' : '**/aim-5.mp4', route =>
      route.fulfill({ status: 503, body: 'Unavailable' }));
  }
  if (stalled) {
    // No HTTP error or rejection for the first source. Only the player can recover.
    await page.route('**/aim-5.mp4', () => {});
  }
  await page.goto(target);
  const film = page.locator('#launch-film');
  await film.evaluate(video => {
    window.framesSeen = 0;
    function frame() {
      if (++window.framesSeen < 30) video.requestVideoFrameCallback(frame);
    }
    video.requestVideoFrameCallback(frame);
  });
  if (blocked) {
    await film.evaluate(video => {
      video.play = () => {
        delete video.play;
        return Promise.reject(new DOMException('Gesture required', 'NotAllowedError'));
      };
    });
  }
  const button = page.locator('.play-action');
  await button.tap();
  if (retry || blocked) {
    await page.getByText('Try again', { exact: true }).waitFor();
    assert.match(await page.locator('#film-status').innerText(), blocked ? /blocked/ : /couldn’t load/);
    await page.unrouteAll();
    await button.tap();
  }
  await page.waitForFunction(() => {
    const video = document.querySelector('#launch-film');
    return !video.paused && video.currentTime > 0.5 && window.framesSeen >= 5;
  });
  const fallback = stalled || scenario === 'original unavailable';
  const expected = fallback ? 'aim-5-720p.mp4' : 'aim-5.mp4';
  assert.equal(await film.evaluate(video => video.currentSrc.split('/').pop()), expected);
  assert.equal(page.url(), target);
  const details = page.locator('#film-status + small');
  assert.equal(await details.count(), stalled ? 1 : 0);
  if (stalled) assert.match(await details.innerText(), /Film check · 720p · Playing/);
  assert.equal(await button.isVisible(), false);
  assert.equal(await page.locator('#film-status').innerText(), '');
  await film.evaluate(video => { video.textTracks[0].mode = 'showing'; });
  await page.locator('.chapters [data-time="60"]').tap();
  await page.waitForFunction(() => {
    const video = document.querySelector('#launch-film');
    return !video.paused && !video.seeking && video.currentTime > 60.2 &&
      video.currentTime < 65 && video.textTracks[0].activeCues?.length > 0;
  });
  console.log('PASS', scenario, expected);
  await page.close();
}

async function checkSlowStartup(browser) {
  const page = await browser.newPage(devices['iPhone 12 Mini']);
  await page.clock.install();
  await page.route('**/aim-5*.mp4', () => {});
  await page.goto(new URL('#film', process.argv[2]).href);
  const film = page.locator('#launch-film');
  await page.locator('.play-action').tap();
  await film.evaluate(video => video.pause());
  await page.clock.fastForward(25000);
  assert.ok(await film.evaluate(video => video.paused && !video.hasAttribute('src')));
  await page.locator('.chapters [data-time="60"]').tap();
  await page.clock.fastForward(6500);
  assert.match(await film.evaluate(video => video.src), /aim-5-720p\.mp4$/);
  await page.clock.fastForward(15500);
  await page.getByText('Try again', { exact: true }).waitFor({ timeout: 2000 });
  await page.unrouteAll();
  await page.locator('.play-action').tap();
  await page.waitForFunction(() => {
    const video = document.querySelector('#launch-film');
    return !video.paused && video.currentTime > 60.2 && !video.hasAttribute('src');
  }, null, { timeout: 8000 });
  console.log('PASS pause, timeout and retry at chapter');
  await page.close();
}

async function main() {
  const home = new URL(process.argv[2]);
  const browser = await webkit.launch({ executablePath: process.env.WEBKIT_EXECUTABLE_PATH });
  try {
    for (const scenario of ['normal', 'original unavailable', 'both unavailable', 'play rejected', 'startup stalled']) {
      await check(browser, home, scenario);
    }
    await checkSlowStartup(browser);
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
