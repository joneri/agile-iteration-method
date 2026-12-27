// node tests/home_news.cjs <local preview URL>
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

(async () => {
  const url = process.argv[2] || 'http://127.0.0.1:8080/';
  const browser = await chromium.launch({ channel: process.env.CHROMIUM_CHANNEL || undefined });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(3500);
    await page.clock.install({ time: new Date('2026-01-01T00:00:00Z') });
    await page.goto(url);
    await page.evaluate(() => document.fonts.ready);
    const news = page.locator('.benchmark-news');
    const cards = news.locator('.news-card');
    const count = await cards.count();
    assert.ok(count === 5 || count === 6, 'Curate five or six highlights');
    const picks = news.locator('.news-pick');
    const toggle = news.locator('.news-toggle');
    const link = news.getByRole('link');
    const urls = await cards.locator('a').evaluateAll(links => links.map(a => a.href));
    assert.equal(new Set(urls).size, count);
    const target = await browser.newPage();
    for (const href of urls) {
      await target.goto(href);
      const section = target.locator(new URL(href).hash);
      await section.waitFor();
      if (await section.evaluate(el => el.tagName === 'DETAILS')) {
        await target.locator(new URL(href).hash + '[open]').waitFor();
      }
    }
    await target.close();
    await page.bringToFront();
    async function selected(i) {
      assert.equal(await link.count(), 1);
      assert.equal(await link.evaluate(el => el.href), urls[i]);
      assert.deepEqual(await picks.evaluateAll(nodes => nodes.map(n => n.ariaCurrent === 'true')),
        Array.from({ length: count }, (_, j) => j === i));
    }
    await selected(0);
    await news.hover();
    await page.clock.fastForward(10000);
    await selected(0);
    await page.mouse.move(0, 0);
    for (let i = 0; i < count; i++) {
      await page.clock.fastForward(8100);
      await selected((i + 1) % count);
      const motion = await cards.nth(i).evaluate(el => {
        const [animation] = el.getAnimations();
        animation.pause();
        animation.currentTime = animation.effect.getTiming().duration / 2;
        const ratio = new DOMMatrix(getComputedStyle(el).transform).m42 / el.offsetHeight;
        animation.finish();
        return ratio;
      });
      assert.ok(motion < 0 && motion > -1, 'The top card slides up');
    }
    await toggle.click();
    await page.mouse.move(0, 0);
    await page.clock.fastForward(10000);
    await selected(0);
    await toggle.click();
    await page.mouse.move(0, 0);
    await page.clock.fastForward(8100);
    await selected(1);
    await link.focus();
    await page.clock.fastForward(10000);
    await selected(1);
    await picks.nth(1).press('ArrowRight');
    await selected(2);
    await picks.nth(2).press('Home');
    await selected(0);
    await picks.nth(count - 1).click();
    await picks.nth(1).click();
    await page.mouse.move(0, 0);
    await page.clock.fastForward(10000);
    await selected(1);
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.reload();
    await page.evaluate(() => document.fonts.ready);
    await page.clock.fastForward(10000);
    await selected(0);
    const heights = {};
    for (const width of [320, 375, 430, 451, 768, 921, 1280, 1440]) {
      await page.setViewportSize({ width, height: 800 });
      const initial = await news.boundingBox();
      heights[width] = initial.height;
      for (let i = 0; i < count; i++) {
        await picks.nth(i).click();
        await selected(i);
        assert.deepEqual(await news.boundingBox(), initial);
        assert.ok(await cards.nth(i).evaluate(el => {
          const box = el.getBoundingClientRect();
          const controls = document.querySelector('.news-controls').getBoundingClientRect();
          return !el.getAnimations().length && [...el.querySelectorAll('p, a')].every(node => {
            const b = node.getBoundingClientRect();
            return b.left >= box.left - 1 && b.right <= box.right + 1 &&
              b.top >= box.top && b.bottom <= box.bottom && node.scrollWidth <= node.clientWidth + 1 &&
              (b.right <= controls.left || b.left >= controls.right ||
               b.bottom <= controls.top || b.top >= controls.bottom);
          });
        }), 'Check layout at ' + width + ' px, card ' + i);
      }
    }
    // Tapping the departing headline link must not activate the covered link.
    for (const width of [375, 1280]) {
      const touch = await browser.newPage({ hasTouch: true, viewport: { width, height: 800 } });
      await touch.clock.install();
      await touch.goto(url);
      await touch.evaluate(() => document.fonts.ready);
      await touch.clock.fastForward(8005);
      const firstCard = touch.locator('.news-card').first();
      const point = await firstCard.evaluate(card => {
        const [lift] = card.getAnimations();
        lift.pause();
        lift.currentTime = 85;
        const box = card.querySelector('a').getBoundingClientRect();
        return [box.left + 24, box.top + box.height / 2];
      });
      assert.ok(await touch.evaluate(([x, y]) => !document.elementFromPoint(x, y).closest('a'), point),
        'A covered story must not receive taps');
      await touch.touchscreen.tap(...point);
      assert.equal(touch.url(), url);
      const buttons = touch.locator('.news-pick');
      await buttons.nth(2).tap();
      await buttons.nth(1).tap();
      await touch.locator('.benchmark-news').getByRole('link').tap({ timeout: 3000 });
      await touch.waitForURL(urls[1], { timeout: 3000 });
      await touch.close();
    }
    const plain = await browser.newPage({ javaScriptEnabled: false });
    await plain.goto(url);
    const first = plain.locator('.benchmark-news').getByRole('link');
    assert.equal(await first.count(), 1);
    assert.equal(await first.evaluate(el => el.href), urls[0]);
    console.log(JSON.stringify({ count, heights, urls, rotation:true, manual:true, links:true, stable:true, fallback:true }));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
