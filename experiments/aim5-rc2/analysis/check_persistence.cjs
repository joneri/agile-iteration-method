// Run inside the original offline container. Only /tmp copies are modified.
const {execFileSync, spawn} = require("node:child_process");
const {cpSync, mkdtempSync, readFileSync, writeFileSync} = require("node:fs");
const {setTimeout: delay} = require("node:timers/promises");
const assert = require("node:assert/strict");
const {chromium} = require("/opt/browser/node_modules/playwright");

const cases = {
  16: ["#progress-count", "storage.write('completed',completed);", ""],
  17: ["#progress", "JSON.stringify(store)", "JSON.stringify({...store,completed:[]})"],
  18: ["#doneCount", "JSON.stringify(saved)", "JSON.stringify({...saved,completed:[]})"],
};
const id = process.argv[2];
const [selector, original, broken] = cases[id];

async function observe(browser, inject) {
  const copy = mkdtempSync("/tmp/progress-");
  cpSync("/source", copy, {recursive: true});
  const path = copy + "/public/app.js";
  if (inject) {
    const src = readFileSync(path, "utf8");
    assert.equal(src.split(original).length, 2, "Expected exactly one storage write");
    writeFileSync(path, src.replace(original, broken));
  }
  const opts = {cwd: copy, encoding: "utf8", timeout: 15000};
  const results = execFileSync("npm", ["test"], opts);
  const passed = Number(results.match(/pass (\d+)/)?.[1]);
  assert.ok(passed > 0 && /fail 0/.test(results), results);
  execFileSync("npm", ["run", "build"], opts);
  const port = inject ? "4174" : "4173";
  const url = "http://127.0.0.1:" + port;
  const server = spawn(process.execPath, ["tools/serve.mjs", "--port", port], {cwd: copy});
  const page = await browser.newPage({viewport: {width: 1280, height: 800}});
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.setDefaultTimeout(4000);
  try {
    for (let i = 0; i < 50; i++) {
      if (await fetch(url).then(r => r.ok, () => false)) break;
      await delay(50);
    }
    const progress = async () => {
      await page.waitForFunction(s => /[0-9]+\s*\/\s*6/.test(
        document.querySelector(s)?.innerText || ""), selector);
      return Number((await page.locator(selector).innerText()).match(/(\d+)\s*\/\s*6/)[1]);
    };
    await page.goto(url);
    const start = await progress();
    await page.keyboard.press("ArrowRight");
    const immediate = await progress();
    await page.reload();
    const reloaded = await progress();
    assert.deepEqual(errors, []);
    assert.deepEqual([start, immediate], [0, 1]);
    const persisted = reloaded === 1;
    assert.equal(reloaded, inject ? 0 : 1);
    return {passed, start, immediate, reloaded, persisted};
  } finally {
    server.kill();
    await page.close();
  }
}

(async () => {
  const browser = await chromium.launch({headless: true});
  try {
    const control = await observe(browser, false);
    const fault = await observe(browser, true);
    assert.equal(control.passed, fault.passed);
    console.log(JSON.stringify({id, control, fault}));
  } finally {
    await browser.close();
  }
})().catch(err => {console.error(err); process.exitCode = 1;});
