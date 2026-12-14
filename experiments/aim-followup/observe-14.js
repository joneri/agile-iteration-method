// Playwright CLI run-code for the archived run-14 page in a fresh local session.
// Observe both sides of each transition without using the app's internal model.
async (entry) => {
  if (!entry.url().startsWith("http://127.0.0.1:")) {
    throw new Error("Open a local copy of the archived page");
  }
  const page = await entry.context().browser().newPage({viewport: {width: 1280, height: 800}});
  try {
    await page.goto(entry.url());
    return await observe();
  } finally {
    await page.close();
  }

  async function observe() {
    page.setDefaultTimeout(3000);
    const click = selector => page.locator(selector).click();
    const read = selector => page.locator(selector).innerText();
    const press = key => page.keyboard.press(key);
    const select = id => page.locator("#level-select").selectOption(id);
    const move = async keys => {
      for (const key of keys) {
        await press({L: "ArrowLeft", U: "ArrowUp", R: "ArrowRight", D: "ArrowDown"}[key]);
      }
    };

    await select("L3");
    await click("#level-title");
    await move("LUUDDRRUU");
    await click("#complete-record");
    await click("#complete-close");
    await click("#restart");
    await move("LUU");
    const before = await read("#move-count");
    await click("#replay-solution");
    await press("Shift+Tab");
    const focused = await page.evaluate(() => document.activeElement.id);
    await press("Enter");
    const modalOpen = await page.locator("#replay-overlay").isVisible();
    if (modalOpen) await click("#replay-close");
    const after = await read("#move-count");
    const keyboard = {before, focused, modalOpen, after};

    await select("L1");
    await click("#editor-toggle");
    await page.locator("#edit-width").fill("5");
    await page.locator("#edit-height").fill("5");
    await click("#resize");
    const paint = async (tile, x, y) => {
      await click('.brush[data-tile="' + tile + '"]');
      await page.locator("#edit-board .edit-cell").nth(5 * y + x).click();
    };
    await paint("$", 2, 2);
    await paint("@", 1, 2);
    await paint(".", 3, 2);
    await click("#save-level");
    await click("#play-level");
    await move("R");
    await click("#complete-record");
    await click("#complete-close");
    await click("#restart");
    const id = await page.locator("#level-select").inputValue();
    const recording = async () => ({
      enabled: await page.locator("#replay-solution").isEnabled(),
      feedback: await read("#solution-note"),
    });
    const original = await recording();
    await click("#editor-toggle");
    await paint(" ", 3, 2);
    await paint(".", 3, 1);
    await click("#save-level");
    await click("#back-game");
    const immediately = await recording();
    if (immediately.enabled) {
      await click("#replay-solution");
      if (await page.locator("#replay-overlay").isVisible()) {
        await click("#replay-step");
        immediately.result = await read("#replay-status");
        await click("#replay-close");
      }
    }
    await select("L1");
    await select(id);
    const afterReselect = await recording();
    await click("#level-title");
    await move("R");
    const placedOnEditedBoard = await read("#box-stat");
    return {keyboard, original, immediately, afterReselect, placedOnEditedBoard};
  }
}
