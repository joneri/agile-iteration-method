// Diagnostic for run-19 only. Serve its frozen dist, varying just the completion write in memory.
// Use inside the offline benchmark image. The mounted project and input are read-only.
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const http = require("node:http");
const {spawn} = require("node:child_process");
const {once} = require("node:events");
const {chromium} = require("/opt/browser/node_modules/playwright");

const files = new Map([
  ["/", ["index.html", "text/html"]],
  ["/app.js", ["app.js", "text/javascript"]],
  ["/style.css", ["style.css", "text/css"]],
  ["/fixed-levels.js", ["fixed-levels.js", "text/javascript"]],
].map(([url, [name, type]]) => [url, {type, text: readFileSync("dist/" + name, "utf8")}]));
const write = "localStorage.setItem(keys.completed,JSON.stringify(completed));";
assert.equal(files.get("/app.js").text.split(write).length, 2);

async function observe(browser, omitWrite) {
  const server = http.createServer((request, response) => {
    const file = files.get(request.url);
    if (!file) return response.writeHead(404).end();
    response.setHeader("Content-Type", file.type);
    response.setHeader("Cache-Control", "no-store");
    response.end(omitWrite && request.url === "/app.js" ? file.text.replace(write, "") : file.text);
  });
  server.listen(4173, "127.0.0.1");
  await once(server, "listening");
  const page = await browser.newPage({viewport: {width: 1280, height: 800}});
  const progress = () => page.locator("#progress-label").innerText({timeout: 3000});
  try {
    await page.goto("http://127.0.0.1:4173");
    const start = await progress();
    await page.keyboard.press("ArrowRight");
    const immediate = await progress();
    await page.reload();
    const reloaded = await progress();
    const suite = spawn("npm", ["test"], {stdio: ["ignore", "pipe", "pipe"]});
    let output = "";
    for (const stream of [suite.stdout, suite.stderr]) stream.on("data", data => output += data);
    const [exit] = await once(suite, "close");
    return {omitWrite, start, immediate, reloaded, exit, output};
  } finally {
    await page.close();
    server.close();
    await once(server, "close");
  }
}

(async () => {
  const browser = await chromium.launch({headless: true});
  try {
    const control = await observe(browser, false);
    const fault = await observe(browser, true);
    console.log(JSON.stringify({control, fault}, null, 2));
    for (const run of [control, fault]) {
      assert.equal(run.start, "0 / 6 complete");
      assert.equal(run.immediate, "1 / 6 complete");
    }
    assert.equal(control.reloaded, "1 / 6 complete");
    assert.equal(fault.reloaded, "0 / 6 complete");
    assert.equal(control.exit, 0, control.output);
    if (fault.exit !== 0) {
      assert.equal(fault.exit, 1, fault.output);
      assert.match(fault.output, /AssertionError.*restart preserves completed identity/, fault.output);
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
