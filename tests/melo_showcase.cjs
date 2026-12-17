// NODE_PATH=<Playwright installation>/node_modules node tests/melo_showcase.cjs <site URL>
const assert = require('node:assert/strict');
const { chromium, webkit } = require('playwright');

const home = process.argv[2] || 'http://127.0.0.1:8776/';
const series = [
  ['Vocal De Luxe', '/vocal-de-luxe/', 'vocal'],
  ['Best Of Vocal De Luxe', '/best-of-vocal-deluxe/', 'best'],
  ['End Of Year Shows', '/upcoming-events/', 'year'],
];

async function visit(browser, width, javaScriptEnabled) {
  const page = await browser.newPage({
    viewport: { width, height: 900 }, javaScriptEnabled,
    reducedMotion: width === 390 ? 'no-preference' : 'reduce',
  });
  page.setDefaultTimeout(5000);
  await page.goto(home);
  await page.getByRole('link', { name: 'Built with AIM' }).click();
  const feature = page.locator('#built-with-aim #dj-melo');
  await feature.waitFor();
  const text = await feature.innerText();
  assert.equal(await feature.locator('h3').textContent(), 'DJ Melo');
  assert.equal(await feature.locator('.melo-bio').getAttribute('href'), 'https://djmelo.com/artist/melo/');
  assert(await feature.getByRole('link', { name: 'Meet DJ Melo', exact: true }).isVisible());
  for (const word of ['DJ Melo', 'Stockholm', 'DI.FM', '2004', 'members', 'AIM']) {
    assert(text.toLowerCase().includes(word.toLowerCase()), word);
  }
  for (const path of ['/', '/artist/melo/', '/past-events/']) {
    assert(await feature.locator('a[href="https://djmelo.com' + path + '"]').isVisible(), path);
  }
  assert(await page.locator('#built-with-aim #aimedit-trailer track[kind="captions"]').count());
  const radios = feature.getByRole('radio');
  await radios.first().focus();
  // Native radios don't wrap in every browser. Navigate both ways.
  for (const [i, key] of [[0], [1, 'ArrowRight'], [2, 'ArrowRight'], [1, 'ArrowLeft'], [0, 'ArrowLeft']]) {
    const [title, path, image] = series[i];
    const radio = feature.getByRole('radio', { name: title, exact: true });
    if (key) await page.keyboard.press(key);
    assert(await radio.isChecked(), title);
    const link = feature.locator('.melo-selection a:visible');
    assert.equal(await link.count(), 1);
    assert.equal(await link.getAttribute('href'), 'https://djmelo.com' + path);
    const art = feature.locator('.melo-sleeve img:visible');
    await art.scrollIntoViewIfNeeded();
    await art.evaluate(img => img.decode());
    assert((await art.getAttribute('src')).endsWith('melo-' + image + '.webp'));
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), width);
    assert(await feature.evaluate(el => el.scrollWidth <= el.clientWidth + 1), 'clipped content');
  }
  await feature.locator('label').nth(1).click();
  assert(await radios.nth(1).isChecked());
  await radios.nth(1).focus();
  // With macOS Safari's default keyboard settings, Option+Tab includes links.
  const optionTab = process.platform === 'darwin' && browser.browserType() === webkit;
  await page.keyboard.press(optionTab ? 'Alt+Tab' : 'Tab');
  assert.equal(await page.evaluate(() => document.activeElement.href), 'https://djmelo.com/best-of-vocal-deluxe/');
  console.log(browser.browserType().name(), width, { javaScriptEnabled }, 'passed');
  await page.close();
}

(async () => {
  for (const engine of [chromium, webkit]) {
    const browser = await engine.launch();
    try {
      for (const width of [1440, 860, 390, 320]) await visit(browser, width, width !== 320);
    } finally {
      await browser.close();
    }
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
