import puppeteer from 'puppeteer-core';

const browser = await puppeteer.launch({
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: 'new',
  args: ['--no-sandbox', '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--window-size=1600,1000'],
});
const page = await browser.newPage();
await page.setViewport({ width: 1600, height: 1000 });
const errors = [];
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', (e) => errors.push('PAGEERROR: ' + e.message));

await page.goto('http://127.0.0.1:8765/index.html', { waitUntil: 'domcontentloaded' });
try {
  await page.waitForFunction(
    () => document.querySelector('#loading')?.hidden === true,
    { timeout: 240000, polling: 1000 },
  );
  console.log('loading hidden: OK');
} catch {
  console.log('loading hidden: TIMEOUT');
}
// 等幾個影格讓 WebGL 畫出內容
await new Promise((r) => setTimeout(r, 8000));
await page.screenshot({ path: '/tmp/phase-annex-browser.png' });
const stats = await page.evaluate(() => {
  const c = document.querySelector('canvas');
  return { canvas: !!c, w: c?.width, h: c?.height };
});
console.log('canvas:', JSON.stringify(stats));
console.log('console errors:', errors.length ? errors.slice(0, 5) : 'none');
await browser.close();
console.log('done');
