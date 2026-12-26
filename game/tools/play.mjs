// Runs the game in a headless Chrome with a throw-away profile: screenshots, console errors, timing, scripted play.
//
//   node tools/play.mjs [--url URL] [--size 1280x800] [--scale 1] [--start] script.mjs
//
// The script exports default async ({ page, evaluate, shot, wait, frames }) => {}.
//   evaluate(fn, ...args)   run a function in the page; `game` is global there
//   frames(n, dt = 1/30)    advance the game n frames by hand (the page's own loop is stopped): fast and repeatable
//   shot(path)              PNG of the window
// The world starts empty; with --start as for a player: last diorama or first example.
// Without --url it starts its own dev server on a free port (hot reload off).  Exits with 1 on page errors.
import { createServer } from 'vite';
import puppeteer from 'puppeteer-core';
import { resolve, dirname } from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';

const CHROME = process.env.CHROME ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const args = process.argv.slice(2), option = (name, otherwise) => { const i = args.indexOf('--' + name); return i < 0 ? otherwise : args.splice(i, 2)[1]; };

export async function play(script, { url, size = '1280x800', scale = 1, start = false } = {}) {
  let server;
  if (!url) {
    process.env.NO_HMR = '1';
    const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
    server = await createServer({ root, configFile: resolve(root, 'vite.config.js'), logLevel: 'error', cacheDir: resolve(root, `node_modules/.vite-play-${process.pid}`), server: { port: 5300 + process.pid % 500, hmr: false } });
    await server.listen();
    url = server.resolvedUrls.local[0];
  }
  const [width, height] = size.split('x').map(Number);
  const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, protocolTimeout: 120000,
    args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--no-first-run', '--mute-audio', '--autoplay-policy=no-user-gesture-required'] });
  const errors = [];
  try {
    const page = await browser.newPage();
    await page.setViewport({ width, height, deviceScaleFactor: +scale });
    page.on('pageerror', (e) => errors.push(`page error: ${e?.stack ?? e?.message ?? e}`));
    page.on('console', (m) => { if (['error', 'warn'].includes(m.type())) errors.push(`${m.type()}: ${m.text()}`); else console.log('page:', m.text()); });
    await page.goto(start ? url : `${url}?empty`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.body.dataset.ready, { timeout: 60000 });
    const evaluate = (fn, ...a) => page.evaluate(fn, ...a);
    await script({ page, evaluate, wait: (ms) => new Promise((r) => setTimeout(r, ms)),
      frames: (n, dt = 1 / 30) => evaluate((k, d) => { game.manual = true; for (let i = 0; i < k; i++) game.frame(d); }, n, dt),
      shot: async (path) => { await page.screenshot({ path }); console.log('wrote', path); } });
  } finally {
    await browser.close();
    if (server) { await server.close(); const { rm } = await import('node:fs/promises'); await rm(server.config.cacheDir, { recursive: true, force: true }); }
  }
  return [...new Set(errors)];
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const start = args.includes('--start') && !!args.splice(args.indexOf('--start'), 1);
  const options = { start, url: option('url'), size: option('size', '1280x800'), scale: option('scale', 1) };
  const { default: script } = await import(pathToFileURL(resolve(args[0])));
  const errors = await play(script, options);
  for (const e of errors) console.log(e);
  process.exit(errors.some((e) => !e.startsWith('warn')) ? 1 : 0);
}
