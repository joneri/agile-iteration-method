// Judge-only utilities. Serve two frozen dist trees at the same URL.
const {chromium} = require('/opt/browser/node_modules/playwright');
const {promises: fs} = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const types = {'.html':'text/html', '.css':'text/css', '.js':'text/javascript',
  '.mjs':'text/javascript', '.json':'application/json', '.png':'image/png',
  '.webp':'image/webp', '.svg':'image/svg+xml', '.woff2':'font/woff2', '.wasm':'application/wasm'};

async function open({mobile=false, baseline='/baseline/dist', candidate='/candidate/dist',
                     start='baseline', name=mobile?'mobile':'desktop'} = {}) {
  const roots = {baseline, candidate};
  let root = path.resolve(roots[start]);
  const dir = '/workspace/evidence';
  await fs.mkdir(dir, {recursive:true});
  const server = http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, 'http://localhost');
      const target = await fs.realpath(path.join(root, decodeURIComponent(url.pathname),
        url.pathname.endsWith('/') ? 'index.html' : ''));
      if (!target.startsWith(root + '/')) throw Error('Outside dist');
      const data = await fs.readFile(target);
      res.writeHead(200, {'Content-Type': types[path.extname(target)] || 'application/octet-stream',
                          'Cache-Control':'no-store'});
      res.end(data);
    } catch { res.writeHead(404); res.end(); }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const url = 'http://127.0.0.1:' + server.address().port + '/';
  const browser = await chromium.launch({args:['--no-sandbox']});
  const context = await browser.newContext({hasTouch:mobile, isMobile:mobile,
    viewport: mobile ? {width:390,height:844} : {width:1280,height:800}});
  const page = await context.newPage();
  const events = [];
  page.setDefaultTimeout(2500);
  page.on('pageerror', e => events.push({error:e.message}));
  page.on('requestfailed', r => events.push({failed:r.url()}));
  page.on('response', r => {if (r.status()>=400) events.push({status:r.status(),url:r.url()});});
  await context.tracing.start({screenshots:true, snapshots:true, sources:false});
  let stage = start;
  async function visit(next) {
    root = path.resolve(roots[next]);
    stage = next;
    await page.goto(url);
  }
  async function save(label) {
    const data = await page.evaluate(() => ({
      body:document.body.innerText, localStorage:{...localStorage}, width:innerWidth, height:innerHeight
    }));
    events.push({stage,label,...data});
    await page.screenshot({path:path.join(dir, name + '-' + label + '.png')});
    return data;
  }
  async function close() {
    try {
      await fs.writeFile(path.join(dir,name + '.json'),JSON.stringify(events,null,2));
      await context.tracing.stop({path:path.join(dir,name + '.zip')});
    } finally {await browser.close(); server.close();}
  }
  try {await visit(start);} catch (err) {await close(); throw err;}
  return {page,context,browser,url,save,close,upgrade:()=>visit('candidate')};
}
module.exports = {open};
