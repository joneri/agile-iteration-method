// With Playwright WebKit and a preview server supporting HTTP ranges:
// node tests/film_playback.cjs http://127.0.0.1:8080/
const assert = require('node:assert/strict');
const { webkit, devices } = require('playwright');

async function check(browser, home, scenario) {
  const page = await browser.newPage(devices['iPhone 12 Mini']);
  page.setDefaultTimeout(10000);
  const stalled = scenario === 'startup stalled';
  const mediaBlocked = scenario === 'media requests denied';
  const inspect = stalled || mediaBlocked;
  const downloads = [];
  page.on('request', request => {
    if (request.resourceType() === 'fetch' && request.url().includes('aim-5-720p.mp4')) {
      downloads.push(request);
    }
  });
  const address = new URL(scenario === 'normal' ? '' : '#film', home);
  if (inspect) address.searchParams.set('filmcheck', '1');
  const target = address.href;
  const invalid = scenario === 'HTML response';
  const direct = invalid || scenario === 'both unavailable';
  const original = new URL('github-pages/assets/film/aim-5.mp4', home).href;
  let navigations = 0;
  const blocked = scenario === 'play rejected';
  if (mediaBlocked || direct || scenario === 'original unavailable') {
    await page.route(direct || mediaBlocked ? '**/aim-5*.mp4*' : '**/aim-5.mp4', route => {
      if (route.request().isNavigationRequest()) {
        navigations++;
        return route.continue();
      }
      if (navigations) return route.continue();
      if (route.request().resourceType() === 'fetch') {
        if (mediaBlocked) return route.continue();
        if (invalid) return route.fulfill({ contentType: 'text/html', body: '<html>Unavailable</html>' });
      }
      return route.fulfill({ status: mediaBlocked ? 416 : 503, body: 'Unavailable' });
    });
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
  const button = page.locator('#film .play-action');
  assert.equal(downloads.length, 0);
  await button.tap();
  if (direct) {
    await page.waitForURL(original, { waitUntil: 'commit' });
    assert.equal(downloads.length, 1);
    assert.equal(navigations, 1);
    await page.goBack();
    await button.waitFor();
    assert.equal(page.url(), target);
    assert.equal(navigations, 1);
    console.log('PASS', scenario, 'automatic original and Back');
    await page.close();
    return;
  }
  if (blocked) {
    await page.getByText('Try again', { exact: true }).waitFor();
    assert.match(await page.locator('#film-status').innerText(), /blocked/);
    await page.unrouteAll();
    await button.tap();
  }
  await page.waitForFunction(() => {
    const video = document.querySelector('#launch-film');
    return !video.paused && video.currentTime > 0.5 && window.framesSeen >= 5;
  });
  const fallback = stalled || scenario === 'original unavailable';
  const expected = fallback ? 'aim-5-720p.mp4' : 'aim-5.mp4';
  assert.equal(downloads.length, mediaBlocked ? 1 : 0);
  if (mediaBlocked) {
    assert.equal(downloads[0].headers().range, undefined);
    assert.ok(await film.evaluate(video => video.currentSrc.startsWith('blob:') && video.videoWidth === 1280));
  } else {
    assert.equal(await film.evaluate(video => video.currentSrc.split('/').pop()), expected);
  }
  assert.equal(page.url(), target);
  const details = page.locator('#film-status + small');
  assert.equal(await details.count(), inspect ? 1 : 0);
  if (mediaBlocked) assert.match(await details.innerText(), /Film check · 720p local · Playing/);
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
  assert.equal(downloads.length, mediaBlocked ? 1 : 0);
  console.log('PASS', scenario, mediaBlocked ? 'local 720p' : expected);
  await page.close();
}

async function checkSlowStartup(browser, home) {
  const page = await browser.newPage(devices['iPhone 12 Mini']);
  await page.clock.install();
  await page.route('**/aim-5*.mp4', () => {});
  await page.goto(new URL('#film', home).href);
  const film = page.locator('#launch-film');
  await page.locator('#film .play-action').tap();
  await film.evaluate(video => video.pause());
  await page.clock.fastForward(25000);
  assert.ok(await film.evaluate(video => video.paused && !video.hasAttribute('src')));
  await page.locator('.chapters [data-time="60"]').tap();
  await page.clock.fastForward(6500);
  assert.match(await film.evaluate(video => video.src), /aim-5-720p\.mp4$/);
  await page.clock.fastForward(15500);
  await page.getByText('Try again', { exact: true }).waitFor({ timeout: 2000 });
  await page.unrouteAll();
  await page.locator('#film .play-action').tap();
  await page.waitForFunction(() => {
    const video = document.querySelector('#launch-film');
    return !video.paused && video.currentTime > 60.2 && !video.hasAttribute('src');
  }, null, { timeout: 8000 });
  console.log('PASS pause, timeout and retry at chapter');
  await page.close();
}

async function checkReflection(browser, home) {
  const page = await browser.newPage(devices['iPhone 12 Mini']);
  page.setDefaultTimeout(10000);
  await page.goto(new URL('#project-learning', home).href);
  const clip = page.locator('#aim-reflect');
  assert.ok(await clip.evaluate(video => video.paused));
  await page.locator('#play-reflect').tap();
  await page.waitForFunction(() => {
    const video = document.querySelector('#aim-reflect');
    return video.currentTime > 0.5 && video.readyState >= 2 && video.videoWidth === 1280;
  });
  assert.equal(await clip.evaluate(video => Math.round(video.duration)), 28);
  // Decode the requested fix, then the remembered check and its outcome.
  for (const [time, cue] of [[13, 11], [21, 18], [26, 23]]) {
    await clip.evaluate((video, time) => {
      video.textTracks[0].mode = 'hidden';
      video.currentTime = time;
    }, time);
    await page.waitForFunction(([time, cue]) => {
      const video = document.querySelector('#aim-reflect');
      return !video.seeking && video.readyState >= 2 && video.currentTime >= time &&
        video.textTracks[0].activeCues?.[0]?.startTime === cue;
    }, [time, cue]);
  }
  await page.locator('#play-aimedit').tap();
  await page.waitForFunction(() => document.querySelector('#aim-reflect').paused);
  await page.route('**/aim-reflect.mp4*', route => route.fulfill({status: 404}));
  await page.reload();
  await page.locator('#play-reflect').tap();
  await page.locator('#reflect-status:not(:empty)').waitFor();
  await page.getByText('Read the film description', {exact: true}).tap();
  await page.getByText(/Fixed! Guests see 19:00/).waitFor();
  await page.getByText(/I remembered the bug/).waitFor();
  await page.locator('#project-learning a[href="school.html#lesson-3"]').tap();
  await page.waitForURL('**/school.html#lesson-3');
  console.log('PASS reflection playback, audio handoff and unavailable video');
  await page.close();
}

async function main() {
  const home = new URL(process.argv[2]);
  const browser = await webkit.launch({ executablePath: process.env.WEBKIT_EXECUTABLE_PATH });
  try {
    await checkReflection(browser, home);
    for (const scenario of [
      'normal', 'media requests denied', 'original unavailable', 'both unavailable',
      'HTML response', 'play rejected', 'startup stalled'
    ]) {
      await check(browser, home, scenario);
    }
    await checkSlowStartup(browser, home);
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
