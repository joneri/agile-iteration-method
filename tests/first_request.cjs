// node tests/first_request.cjs <preview-url> [generated-index.html]
// Give only the rendered entry to a new visitor, and only the clipboard
// to a fresh recipient. Optional replay for an app with standard controls.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

async function capture(browser, url, width) {
  const page = await browser.newPage({ viewport: { width, height: 850 } });
  try {
    page.setDefaultTimeout(5000);
    await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
    await page.goto(url);
    const card = page.locator('#method .example');
    const copy = card.getByRole('button', { name: 'Copy prompt', exact: true });
    const text = await card.locator('#first-prompt').innerText();
    await page.evaluate(() => navigator.clipboard.writeText(''));
    await copy.focus();
    await copy.press('Enter');
    await page.locator('#prompt-status').getByText(/agent.s chat/).waitFor();
    const clipboard = await page.evaluate(() => navigator.clipboard.readText());
    assert.equal(clipboard, text);
    assert.ok(clipboard.trim());
    assert.ok(await card.evaluate(node => node.scrollWidth <= node.clientWidth));
    return { entry: await card.innerText(), clipboard };
  } finally {
    await page.close();
  }
}

(async () => {
  const browser = await chromium.launch({ channel: process.env.CHROMIUM_CHANNEL || undefined });
  try {
    const url = process.argv[2] || 'http://127.0.0.1:8080/';
    const desktop = await capture(browser, url, 1280);
    assert.deepEqual(await capture(browser, url, 375), desktop);
    const response = await fetch(new URL('github-pages/assets/aim-guidance-review.json', url));
    assert.ok(response.ok);
    const review = await response.json();
    if (review.guidanceReviewVersion >= 2) {
      assert.equal(desktop.clipboard, review.firstUse.clipboard, 'Unreviewed recipient input');
    }
    if (process.argv[3]) {
      const app = require('node:url').pathToFileURL(process.argv[3]).href;
      for (const width of [1280, 375]) await tryResult(browser, app, width);
    }
    console.log(JSON.stringify(desktop, null, 2));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });

async function tryResult(browser, app, width) {
  const touch = width === 375;
  const page = await browser.newPage({ viewport: { width, height: 812 }, hasTouch: touch });
  const activate = element => touch ? element.tap() : element.click();
  page.setDefaultTimeout(5000);
  try {
    await page.goto(app);
    const rows = page.getByRole('listitem');
    const milk = rows.filter({ hasText: 'Buy milk' });
    const alex = rows.filter({ hasText: 'Call Alex' });
    for (const name of ['Buy milk', 'Call Alex']) {
      await page.getByRole('textbox').fill(name);
      await activate(page.getByRole('button', { name: 'Add', exact: true }));
    }
    assert.equal(await rows.count(), 2);
    assert.equal(await milk.getByRole('checkbox').isChecked(), false);
    await activate(milk.getByRole('checkbox'));
    assert.equal(await milk.getByRole('checkbox').isChecked(), true);
    assert.equal(await alex.getByRole('checkbox').isChecked(), false);
    await activate(milk.getByRole('button', { name: /remove/i }));
    assert.equal(await rows.count(), 1);
    assert.equal(await alex.getByRole('checkbox').isChecked(), false);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    console.error(width, 'Buy milk removed, Call Alex remains unchecked.');
  } finally {
    await page.close();
  }
}
