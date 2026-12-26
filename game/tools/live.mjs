// node tools/live.mjs URL PICTURE.png: opens a built copy of the game, waits for a diorama, reports errors and takes a picture.
import puppeteer from 'puppeteer-core';
const [url, picture] = process.argv.slice(2);
const browser = await puppeteer.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--window-size=1440,900'], defaultViewport: { width: 1440, height: 900 } });
const page = await browser.newPage(), faults = [];
page.on('pageerror', (e) => faults.push(`page: ${e.message}`));
page.on('console', (m) => { if (m.type() === 'error') faults.push(`console: ${m.text()}`); });
page.on('requestfailed', (r) => faults.push(`request: ${r.url()}`));
page.on('response', (r) => { if (r.status() >= 400) faults.push(`${r.status()} ${r.url()}`); });
const start = Date.now();
await page.goto(url);
await page.waitForFunction(() => !document.querySelector('#loading') || document.querySelector('#loading').classList.contains('gone'), { timeout: 90000 });
console.log('loaded in', ((Date.now() - start) / 1000).toFixed(1), 's');
await new Promise((r) => setTimeout(r, 6000));
if (picture) await page.screenshot({ path: picture });
console.log(faults.length ? faults.join('\n') : 'no errors');
await browser.close();
process.exit(faults.length ? 1 : 0);
