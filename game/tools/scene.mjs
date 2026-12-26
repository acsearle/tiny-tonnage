// Builds the example dioramas: scenes/source/<name>.js -> scenes/<name>.json, a picture of it for the menu (.webp), and scenes/index.json.
//
//   node tools/scene.mjs name [name ...] [--shots DIR] [--minutes 2]
//
// A source file has `export const name, about, view` ({ x, z, mpp, azimuth, pitch, hour }) and `export function build(b)`, which
// runs in the page.  It may use nothing from outside the function.  b is the builder below.  With --shots there are pictures:
// the view, the plan from above, a night view and one after some minutes of simulated life.
import { readFile, writeFile, readdir } from 'node:fs/promises';
import { resolve, dirname, basename } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { play } from './play.mjs';

const dir = resolve(dirname(fileURLToPath(import.meta.url)), '../scenes');
const args = process.argv.slice(2), option = (name, otherwise) => { const i = args.indexOf('--' + name); return i < 0 ? otherwise : args.splice(i, 2)[1]; };
const shots = option('shots'), minutes = +option('minutes', 2);

/** In the page: tools for a build function.  Headings in degrees: 0 faces +x, 90 faces -z (north, away from the viewer's right). */
async function installBuilder() {
  const { snapToQuay } = await import('/src/quay.js');
  const { evened } = await import('/src/world.js');
  const { world, tools, catalog } = game, rad = Math.PI / 180;
  let seed = 1;
  const random = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const kinds = ['grass', 'meadow', 'dirt', 'gravel', 'sand', 'concrete', 'asphalt', 'paving', 'coal', 'rock'];
  window.builder = {
    world, random, evened,           // evened: for faces that run askew to the grid
    between: (a, b) => a + (b - a) * random(),
    pick: (list) => list[Math.floor(random() * list.length)],
    height: (x, z) => game.ground(x, z),
    /** Heights in a rectangle: fn(x, z, h) -> h, or a number.  Never makes water. */
    land(x0, z0, x1, z1, fn) { world.sculpt(x0, z0, x1, z1, typeof fn === 'number' ? () => fn : fn); },
    /** Water in a rectangle, where(x, z) permitting: digs down to height `depth` and lets the water in.  Land that is only low stays dry. */
    water(x0, z0, x1, z1, depth = -10, where = () => true) { world.sculpt(x0, z0, x1, z1, (x, z, h) => (where(x, z) ? Math.min(h, depth) : h), where); },
    /** Surface kind in a rectangle; where(x, z) limits it. */
    surface(x0, z0, x1, z1, kind, where = () => true) {
      const k = kinds.indexOf(kind);
      if (k < 0) throw new Error(`no surface ${kind}`);
      world.paint(x0, z0, x1, z1, (x, z, s) => (where(x, z) ? k : s));
    },
    /** Put down a catalogue item.  options: paint, variant, y (standing on something), parked: true (a machine that stays there and does nothing), level: flatten the ground under it first (a number: a round place of that radius).
     *  Small things put down on the floor of a building stand on it, not in it. */
    place(cat, x, z, degrees = 0, { level = false, ...options } = {}) {
      const entry = catalog.get(cat);
      if (!entry) throw new Error(`no catalogue item ${cat}`);
      const paint = options.paint ?? entry.paints?.[0];
      const obj = { cat, x, z, h: degrees * rad, ...(paint && { paint }), ...(entry.variants?.length && { variant: 1 + Math.floor(random() * entry.variants.length) }), ...options };
      if (level) {
        const { min, max } = level === true ? game.kit.item(entry.item) : { min: [0, 0, 0], max: [0, 0, 0] }, round = level === true ? 0 : level, c = Math.cos(obj.h), s = Math.sin(obj.h), y = game.ground(x, z), r = Math.hypot(max[0], max[2], min[0], min[2]) + round + (round ? 20 : 8);
        world.sculpt(x - r, z - r, x + r, z + r, (px, pz, h) => {
          const u = c * (px - x) - s * (pz - z), v = s * (px - x) + c * (pz - z);
          const d = Math.hypot(Math.max(min[0] - u, 0, u - max[0]), Math.max(min[2] - v, 0, v - max[2])), t = Math.min(1, Math.max(0, (d - round - 1.5) / (round ? 16 : 5.5)));
          return y + (h - y) * t * t * (3 - 2 * t);
        });
      }
      const up = !level && obj.y === undefined && (entry.group === 'yard' || entry.group === 'cargo') && !entry.speed ? game.floors.at(x, z) : 0;
      if (up > 0.03) obj.y = Math.round((world.height(x, z) + up) * 100) / 100;
      return world.add(obj);
    },
    /** Items in a row or grid: counts nx, nz and steps dx, dz along the item's own axes, starting at x, z. */
    grid(cat, x, z, degrees, nx, dx, nz = 1, dz = 0, options = {}) {
      const c = Math.cos(degrees * rad), s = Math.sin(degrees * rad), out = [];
      const list = Array.isArray(cat) ? cat : [cat];
      for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) out.push(this.place(this.pick(list), x + c * i * dx + s * j * dz, z - s * i * dx + c * j * dz, degrees, options));
      return out;
    },
    /** Scatter items (one id or a list) in a rectangle, at least `gap` apart, where(x, z) permitting and not in water, on anything or within 3 m of a road or railway. */
    scatter(cat, x0, z0, x1, z1, count, gap, where = () => true) {
      const list = Array.isArray(cat) ? cat : [cat], done = [];
      game.nav.dirty = true;
      const ways = (x, z) => game.network.ways.some((t) => t.around(x, z, 20) && t.nearest(x, z).d < t.type.width / 2 + 3) || game.network.deckAt(x, z) !== null;          // clear of roads and railways
      for (let tries = 0; done.length < count && tries < count * 30; tries++) {
        const x = this.between(x0, x1), z = this.between(z0, z1);
        if (!where(x, z) || game.nav.clearance(x, z) < gap * 0.35 || ways(x, z) || done.some(([a, b]) => Math.hypot(a - x, b - z) < gap)) continue;
        done.push([x, z]);
      }
      for (const [x, z] of done) this.place(this.pick(list), x, z, this.between(0, 360));
    },
    /** Draw a road, railway, conveyor...: points [[x, z], ...].  lift: metres above the usual height (conveyors: 11 m; -20 lies low). */
    line(type, points, closed = false, lift = 0) { return tools.build(type, points, closed, lift); },
    /** Embankment: fills the dry land under a road or railway (what `line` returned) up to it, with sides of 1 : slope, instead of a low bridge. */
    bank(line, slope = 1.8, where = () => true) {
      const t = game.network.tracks.get(line.id), [x0, z0, x1, z1] = t.box, half = t.type.width / 2 + 3, r = half + 40;
      world.sculpt(x0 - r, z0 - r, x1 + r, z1 + r, (x, z, h) => {
        if (world.wet(x, z) || !where(x, z)) return h;
        const { s, d } = t.nearest(x, z);
        return Math.max(h, t.at(s).y - 0.15 - Math.max(0, d - half) / slope);
      });
    },
    /** A train on a railway: its head at `s` metres from the start of the line, facing its end; cars: ids or [id, options], the first one leads. */
    train(line, s, cars) {
      const track = game.network.tracks.get(line.id);
      for (const car of cars) {
        const [cat, options] = Array.isArray(car) ? car : [car], { min, max } = game.kit.item(catalog.get(cat).item), p = track.at(s - max[0]);
        this.place(cat, p.x, p.z, p.h / rad, options);
        s -= max[0] - min[0] - 0.2;                                                // couplers interlock; gaps would add up and part the train
      }
    },
    /** Like place(), but a ship or quay crane goes where the hand would let it snap to: alongside the quay, crane over a bay. */
    moor(cat, x, z, degrees = 0, options = {}) {
      const at = snapToQuay(game, catalog.get(cat), x, z, degrees * rad);
      if (!at) throw new Error(`no berth for ${cat} at ${x}, ${z}`);
      return this.place(cat, at.x, at.z, at.h / rad, options);
    },
    /** Straight ways [[x, z], ...] with their corners rounded to radius r (or r of a corner: [x, z, r]), ready for line(). */
    bend(points, r, closed = false) {
      const n = points.length, out = [], add = (x, z) => { const p = out.at(-1); if (!p || Math.hypot(p[0] - x, p[1] - z) > 1) out.push([x, z]); };
      const run = (x, z) => { const p = out.at(-1); if (p) { const l = Math.hypot(x - p[0], z - p[1]), k = Math.floor(l / 24); for (let i = 1; i <= k; i++) if (l * (1 - i / (k + 1)) > 5) add(p[0] + (x - p[0]) * i / (k + 1), p[1] + (z - p[1]) * i / (k + 1)); } add(x, z); };
      points.forEach(([x, z, own], i) => {
        if (!closed && (!i || i === n - 1)) return run(x, z);
        const a = points[(i + n - 1) % n], b = points[(i + 1) % n], la = Math.hypot(a[0] - x, a[1] - z), lb = Math.hypot(b[0] - x, b[1] - z);
        const ux = (a[0] - x) / la, uz = (a[1] - z) / la, vx = (b[0] - x) / lb, vz = (b[1] - z) / lb, half = Math.acos(Math.max(-1, Math.min(1, ux * vx + uz * vz))) / 2;
        if (half > 1.5) return run(x, z);
        const R = own ?? r, t = R / Math.tan(half), k = R / Math.sin(half), m = Math.hypot(ux + vx, uz + vz), cx = x + (ux + vx) / m * k, cz = z + (uz + vz) / m * k;
        const from = Math.atan2(z + uz * t - cz, x + ux * t - cx), turn = Math.atan2(z + vz * t - cz, x + vx * t - cx) - from, d = Math.atan2(Math.sin(turn), Math.cos(turn)), steps = Math.max(2, Math.ceil(Math.abs(d) * R / 7));
        run(x + ux * t, z + uz * t);
        for (let j = 1; j <= steps; j++) add(cx + Math.cos(from + d * j / steps) * R, cz + Math.sin(from + d * j / steps) * R);
      });
      if (closed && out.length) { const [x, z] = out[0]; run(x, z); out.pop(); }
      return out;
    },
    /** Items beside a line that line() returned, every so many metres, `offset` metres to the right of its middle (negative: left), facing it
     *  if `turn` is 0; on both sides in turn with `both`.  where(x, z) limits it. */
    along(line, cat, every, offset, { from = 0, to = Infinity, turn = 0, both = false, where = () => true, ...options } = {}) {
      const track = game.network.tracks.get(line.id), out = [];
      let side = 1;
      for (let s = from; s <= to && (track.closed ? s === from || s < from + track.length - every / 2 : s <= track.length); s += every, side = both ? -side : 1) {
        const p = track.at(s), o = offset * side, x = p.x + Math.sin(p.h) * o, z = p.z + Math.cos(p.h) * o;
        if (where(x, z)) out.push(this.place(this.pick(Array.isArray(cat) ? cat : [cat]), x, z, p.h / rad + (o > 0 ? 90 : -90) + turn, options));
      }
      return out;
    },
  };
}

const names = args.length ? args : (await readdir(resolve(dir, 'source'))).filter((f) => f.endsWith('.js')).map((f) => basename(f, '.js'));
let failed = false;
for (const name of names) {
  const source = await import(pathToFileURL(resolve(dir, 'source', `${name}.js`)));
  const errors = await play(async ({ evaluate, frames, shot }) => {
    await evaluate(installBuilder);
    await evaluate(() => { game.pipeline.settings.tilt = 0; });          // the pictures are small: keep them crisp
    const { data, count, missing, tilted } = await evaluate((build, title, view) => {
      game.manual = true;
      const { hour, ...rest } = view;
      game.world.emit('unload'); game.world.reset(512); game.world.emit('load');
      game.world.edit('Build', () => new Function(`return (${build})`)()(window.builder));
      game.clock.hour = hour ?? 10;
      game.view.set(rest);
      game.world.settings.name = title;
      const saved = game.save();
      game.load(saved);
      return { data: game.save(), count: game.actors.size, missing: game.world.objects.size - game.actors.size,
        tilted: [...game.actors.values()].filter((a) => Math.hypot(a.pitch, a.roll) > 0.3).map((a) => `${a.entry.id} at ${a.x.toFixed()}, ${a.z.toFixed()}`) };
    }, source.build.toString().replace(/^build\(/, 'function build('), source.name, source.view);
    await writeFile(resolve(dir, `${name}.json`), JSON.stringify(data));
    console.log(`${name}: ${count} things, ${(JSON.stringify(data).length / 1024).toFixed(0)} kB${missing ? `, ${missing} MISSING FROM THE CATALOGUE` : ''}`);
    if (tilted.length) console.log(`  on a slope or over an edge: ${tilted.join('; ')}`);
    await frames(20);
    const picture = await evaluate(async () => {
      const big = await createImageBitmap(await game.screenshot(1)), small = new OffscreenCanvas(480, 300), c = small.getContext('2d');
      c.imageSmoothingQuality = 'high';
      c.drawImage(big, 0, 0, 480, 300);
      return [...new Uint8Array(await (await small.convertToBlob({ type: 'image/webp', quality: 0.85 })).arrayBuffer())];
    });
    await writeFile(resolve(dir, `${name}.webp`), Uint8Array.from(picture));
    if (!shots) return;
    await evaluate(() => { game.settings.dayLength = 0; document.getElementById('ui').style.display = 'none'; });
    await frames(20); await shot(resolve(shots, `${name}-view.png`));
    await evaluate(() => { window.keep = { ...game.view.goal }; game.view.set({ x: 0, z: 0, mpp: 0.62, azimuth: Math.PI / 2, pitch: 1.45 }); });
    await frames(3); await shot(resolve(shots, `${name}-plan.png`));
    await evaluate(() => { game.view.set(window.keep); game.clock.hour = 21.5; });
    await frames(3); await shot(resolve(shots, `${name}-night.png`));
    await evaluate(() => { game.clock.hour = 14; });
    await frames(Math.round(minutes * 60 * 10 / 4), 0.1); await shot(resolve(shots, `${name}-later.png`));
  });
  for (const e of errors) { console.log(e); if (!e.startsWith('warn') && !e.includes('404')) failed = true; }
}
const index = [];
for (const f of (await readdir(resolve(dir, 'source'))).filter((n) => n.endsWith('.js')).sort()) {
  const { name, about, order = 9 } = await import(pathToFileURL(resolve(dir, 'source', f)));
  try { await readFile(resolve(dir, `${basename(f, '.js')}.json`)); index.push({ file: `${basename(f, '.js')}.json`, name, about, order }); } catch { /* not built yet */ }
}
await writeFile(resolve(dir, 'index.json'), JSON.stringify(index.sort((a, b) => a.order - b.order), null, 2) + '\n');
process.exit(failed ? 1 : 0);
