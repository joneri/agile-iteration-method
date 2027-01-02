// With Playwright installed, pass the preview URL and a screenshot directory.
const {chromium, webkit} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const base = process.argv[2] || 'http://127.0.0.1:8766/';
const output = process.argv[3] || 'output/school-tables';

function measure(table) {
  function luminance(value) {
    const rgb = value.match(/[\d.]+/g).slice(0, 3).map(channel => {
      const c = channel / 255;
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return rgb[0]*0.2126 + rgb[1]*0.7152 + rgb[2]*0.0722;
  }
  function contrast(cell) {
    let bg = 'white';
    for (let node = cell; node; node = node.parentElement) {
      bg = getComputedStyle(node).backgroundColor;
      if (bg !== 'rgba(0, 0, 0, 0)') break;
    }
    const a = luminance(getComputedStyle(cell).color);
    const b = bg === 'rgba(0, 0, 0, 0)' ? 1 : luminance(bg);
    return +((Math.max(a,b)+0.05)/(Math.min(a,b)+0.05)).toFixed(2);
  }
  const cells = [...table.querySelectorAll('th,td')];
  const headers = [...table.tHead.rows[0].cells];
  const rows = [...table.tBodies[0].rows];
  const mobile = innerWidth <= 700;
  const labels = [...table.querySelectorAll('.project-label')];
  const labelsMatch = !mobile || rows.every(row =>
    row.cells[0].offsetWidth >= row.clientWidth-2 &&
    [...row.cells].slice(1).every((cell,i) => {
      const label = cell.querySelector('.project-label');
      return label && label.offsetWidth > 0 && label.textContent === headers[i+1].textContent;
    }));
  return {
    available: table.parentElement.clientWidth,
    width: table.parentElement.scrollWidth,
    columns: headers.map(contrast),
    roles: rows.map(row=>contrast(row.cells[0])),
    labelsMatch,
    minContrast: Math.min(...cells.concat(mobile ? labels : []).map(contrast)),
    aligned: cells.every(cell=>getComputedStyle(cell).textAlign==='left'),
    sticky: cells.some(cell=>getComputedStyle(cell).position==='sticky'),
    clipped: cells.some(cell=>cell.scrollWidth>cell.clientWidth+1)
  };
}

async function check(browser, width) {
  const page = await browser.newPage({viewport:{width,height:960}, isMobile:width<500,
    hasTouch:width<500, reducedMotion:'reduce'});
  const prefix = path.join(output, browser.browserType().name()+'-'+width);
  const shot = (item, name) => item.screenshot({path:prefix+'-'+name+'.png'});
  await page.route('**/*', route => route.request().resourceType()==='media'
    ? route.abort() : route.continue());
  await page.goto(new URL('school.html#project-roles',base).href);
  await page.evaluate(()=>document.fonts.ready);
  const table = page.locator('#project-roles .role-table');
  await shot(page, 'landing');
  await shot(table.locator('..'), 'roles');
  const result = await table.evaluate(measure);
  console.log(path.basename(prefix), JSON.stringify(result));
  for (const [role,n] of [['columnheader',3],['rowheader',4],['cell',8]]) {
    assert.equal(await table.getByRole(role).count(),n);
  }
  await page.goto(new URL('index.html#evidence',base).href);
  await page.evaluate(()=>document.fonts.ready);
  const charts = page.locator('.results-table-wrap');
  assert.equal(await charts.count(),3);
  for (const [i,chart] of (await charts.all()).entries()) {
    await chart.evaluate(el=>{const details=el.closest('details'); if(details) details.open=true;});
    await shot(chart,'results-'+i);
    assert.equal(await chart.locator('td').first().evaluate(el=>getComputedStyle(el).textAlign),'right');
    assert.equal(await chart.locator('thead th').last().evaluate(el=>getComputedStyle(el).color),'rgb(195, 212, 235)');
  }
  await page.close();
  return result;
}

(async()=>{
  await fs.mkdir(output,{recursive:true});
  const results=[];
  for (const engine of [chromium,webkit]) {
    const browser = await engine.launch();
    try {
      for (const width of [320,390,1440,1920]) results.push(await check(browser,width));
    } finally { await browser.close(); }
  }
  for (const r of results) {
    assert.ok(r.minContrast>=4.5 && r.aligned && r.labelsMatch && !r.sticky && !r.clipped && r.width<=r.available+1,JSON.stringify(r));
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
