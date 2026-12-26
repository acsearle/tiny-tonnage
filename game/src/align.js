// Where a building or a load would rather stand than right under the pointer: beside, in line with or on top of its neighbours, square
// with the road; and rows of the same thing.  All of it is a help for the hand: Alt leaves things where they are held.
import { clamp, wrap } from './util.js';

const QUARTER = Math.PI / 2;
const CHAIN = /deck|belt|galler|quay|wharf|jetty|dock-pier$|pontoon|crane-rail|barrier|breakwater|mine-pipe|gas-main|terrace|push-walls|berm/;       // made to be put end to end
const OVER = { rail: /^mine-loadout|^engine-shed$|^dock-train-unloader/, road: /^mine-loadout$|^works-gate-road|^terminal-gate/ };                        // stand astride a line along their x
const stands = (e) => !e.speed && e.on !== 'rail' && e.on !== 'water' && (!e.brain || ['static', 'spin', 'wave', 'vane'].includes(e.brain));
const load = (e) => e.group === 'cargo' && !e.id.includes('pile');

/** Is this put down in a row when the mouse is dragged? */
export const inRows = (entry) => stands(entry) && !entry.scatter;
/** Metres between two of a row; `side`: next to each other rather than end to end. */
const gapOf = (e, side) => (e.id === 'house-terrace' && side ? 9 : CHAIN.test(e.id) ? 0 : load(e) ? 0.35 : e.group === 'yard' ? 0.5 : e.id.includes('pile') ? 0 : 3);
/** Distance from one to the next along its length and across: enough for the largest of its looks. */
export function pitch(kit, entry) {
  const items = [entry.item, ...(entry.variants ?? [])].map((spec) => kit.item(spec)), size = (i) => Math.max(...items.map(({ min, max }) => max[i] - min[i]));
  return [size(0) + gapOf(entry, size(2) >= size(0)), size(2) + gapOf(entry, size(0) > size(2))];
}

/** Middle and half sizes of the ground plan of an item that stands at x, z, h. */
function plan({ min, max }, x, z, h) {
  const c = Math.cos(h), s = Math.sin(h), u = (min[0] + max[0]) / 2, v = (min[2] + max[2]) / 2;
  return { x: x + c * u + s * v, z: z - s * u + c * v, a: (max[0] - min[0]) / 2, b: (max[2] - min[2]) / 2, h };
}
/** Do two plans overlap by more than a hand's breadth? */
function overlap(p, q) {
  const dx = q.x - p.x, dz = q.z - p.z, c = Math.abs(Math.cos(q.h - p.h)), s = Math.abs(Math.sin(q.h - p.h)), slack = 0.15;
  const along = (h) => Math.abs(Math.cos(h) * dx - Math.sin(h) * dz), across = (h) => Math.abs(Math.sin(h) * dx + Math.cos(h) * dz);
  return along(p.h) < p.a + c * q.a + s * q.b - slack && across(p.h) < p.b + s * q.a + c * q.b - slack && along(q.h) < q.a + c * p.a + s * p.b - slack && across(q.h) < q.b + s * p.a + c * p.b - slack;
}

/** Heading in quarter turns from `base` that is nearest to h. */
const square = (h, base) => wrap(base + Math.round(wrap(h - base) / QUARTER) * QUARTER);

/** The free place beside, behind or on top of a neighbour of the same kind that is nearest to x, z: { x, z, h, square: true }, or null.
 *  `reach`: metres from which it pulls; things that would stand in each other are always moved apart. */
export function beside(game, actor, x, z, h, reach) {
  const { entry, model: { item } } = actor;
  if (!stands(entry) || entry.scatter || entry.id.includes('pile')) return null;
  const goods = load(entry), near = [], me = plan(item, x, z, h), size = Math.hypot(me.a, me.b);
  for (const o of game.actors.values()) {
    if (o === actor || o.held || !(goods ? load(o.entry) : o.entry.id === entry.id)) continue;
    const p = plan(o.model.item, o.x, o.z, o.h);
    if (Math.hypot(p.x - me.x, p.z - me.z) < size + Math.hypot(p.a, p.b) + 14) near.push(Object.assign(p, { o }));
  }
  const gap = [gapOf(entry, me.b >= me.a), gapOf(entry, me.a > me.b)], spots = [];           // along its length, and across
  for (const p of near) {
    const to = square(h, p.h);
    if (Math.abs(wrap(to - h)) > 0.5) continue;                                       // held askew on purpose
    const turned = Math.abs(Math.sin(to - p.h)) > 0.5, a = turned ? me.b : me.a, b = turned ? me.a : me.b, [gu, gv] = turned ? [gap[1], gap[0]] : gap, crash = overlap(p, { ...me, h: to });
    const ends = Math.abs(p.a - a) > 0.1 ? [0, p.a - a, a - p.a] : [0], sides = Math.abs(p.b - b) > 0.1 ? [0, p.b - b, b - p.b] : [0], places = [];
    for (const k of [-1, 1]) { for (const u of ends) places.push([u, k * (p.b + b + gv)]); for (const v of sides) places.push([k * (p.a + a + gu), v]); }
    if (goods && !p.o.entry.id.includes('block') && a < p.a + 0.4 && b < p.b + 0.4) places.push([0, 0, true]);
    const c = Math.cos(p.h), s = Math.sin(p.h);
    for (const [u, v, top] of places) {
      const at = { x: p.x + c * u + s * v, z: p.z - s * u + c * v, a: me.a, b: me.b, h: to }, d = Math.hypot(at.x - me.x, at.z - me.z);
      if (d < (crash ? 2 * size + gu : reach)) spots.push({ ...at, d, top });
    }
  }
  const best = spots.sort((p, q) => p.d - q.d).find((at) => at.top || !near.some((p) => overlap(p, at)));
  if (!best) return null;
  const off = plan(item, 0, 0, best.h);                                                // from its middle back to its origin
  return { x: best.x - off.x, z: best.z - off.z, h: best.h, square: true };
}

/** Houses look at the road (`face`: unless the player has turned them).  Sheds and gates for a track or a road stand across it; street lamps at the kerb with the lamp over the road; other things that stand still are square with a road nearby. */
export function byRoad(game, { entry, model: { item } }, x, z, h, face = false) {
  const { network } = game;
  for (const kind of ['rail', 'road']) {
    const q = OVER[kind].test(entry.id) && network.nearest(x, z, kind, 14);
    if (!q) continue;
    const p = q.track.at(q.s);
    return { x: p.x, z: p.z, h: Math.cos(wrap(p.h - h)) >= 0 ? p.h : wrap(p.h + Math.PI), either: true };
  }
  if (/street-light/.test(entry.id)) {
    const q = network.nearest(x, z, 'road', 16);
    if (!q || q.d > q.track.type.width / 2 + 8) return null;
    const p = q.track.at(q.s), nx = -Math.sin(p.h), nz = -Math.cos(p.h), side = (x - p.x) * nx + (z - p.z) * nz >= 0 ? 1 : -1, off = side * (q.track.type.width / 2 + 1.4);
    const arm = Math.abs(item.max[0] + item.min[0]) > Math.abs(item.max[2] + item.min[2]) ? (item.max[0] + item.min[0] > 0 ? 0 : Math.PI) : item.max[2] + item.min[2] > 0 ? QUARTER : -QUARTER;
    return { x: p.x + nx * off, z: p.z + nz * off, h: wrap(p.h - side * QUARTER + arm) };
  }
  if (!stands(entry) || entry.scatter || entry.group === 'nature') return null;
  const deep = clamp(Math.max(item.max[0] - item.min[0], item.max[2] - item.min[2]) / 2, 2, 60), q = network.nearest(x, z, 'road', deep + 16);
  if (!q) return null;
  const p = q.track.at(q.s);
  if (face && /^house/.test(entry.id)) return { x, z, h: square(Math.atan2(z - p.z, p.x - x), p.h), square: true };
  const to = square(h, p.h);
  return Math.abs(wrap(to - h)) < 0.79 ? { x, z, h: to, square: true } : null;
}
