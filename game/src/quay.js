// Straight quay walls: where ships lie alongside and quay cranes stand.
import { SEA } from './world.js';
import { topAt } from './footprint.js';
import { loadOf } from './cargo.js';
import { wrap } from './util.js';

const GAP = 1.9;                      // between ship and wall: room for the fenders and the foot of the wall
const RAIL = 3.5;                     // from the edge to the water-side rail of a crane

/** The straight shore nearest to x, z, seen from the water (or from the land): { x, z: nearest point of the edge, nx, nz: unit vector
 *  from here across it, d: distance }, or null.  `half`: metres to either side that it should be straight for. */
export function shore(game, x, z, reach, half, fromLand = false) {
  const { world } = game, r = reach + half;
  const docks = [...game.actors.values()].filter((a) => !a.held && a.entry.on === 'any' && a.entry.group === 'dock' && Math.hypot(a.x - x, a.z - z) < r + a.model.size.x);
  const dry = (px, pz) => world.height(px, pz) > world.waterAt(px, pz) - 0.3 || docks.some((a) => a.y + topAt(a.footprint, a.x, a.z, a.h, px, pz) > SEA + 0.5);
  const cast = (ox, oz, nx, nz, most) => {
    if (dry(ox, oz) !== fromLand) return null;
    for (let d = 2; d <= most; d += 2) {
      if (dry(ox + nx * d, oz + nz * d) === fromLand) continue;
      let a = d - 2, b = d;
      while (b - a > 0.05) { const m = (a + b) / 2; if (dry(ox + nx * m, oz + nz * m) === fromLand) a = m; else b = m; }
      return world.inside(ox + nx * b, oz + nz * b, 3) ? b : null;
    }
    return null;
  };
  let best = null;
  for (let i = 0; i < 24; i++) {
    const a = i * Math.PI / 12, d = cast(x, z, Math.cos(a), Math.sin(a), best ? best.d : reach);
    if (d !== null && d < (best?.d ?? Infinity)) best = { d, a };
  }
  if (!best) return null;
  let { a, d } = best;
  for (let pass = 0; pass < 3; pass++) {
    // distance to the edge as a straight line over the length of the wall, without outliers
    const nx = Math.cos(a), nz = Math.sin(a), hits = [], n = 12;
    for (let i = -n; i <= n; i++) {
      const t = i / n * half, e = cast(x - nz * t, z + nx * t, nx, nz, d + 14);
      if (e !== null) hits.push([t, e]);
    }
    let use = hits, k = 0, c = d;
    for (let j = 0; j < 4; j++) {
      if (use.length < 7) return null;
      let st = 0, se = 0, tt = 0, te = 0;
      for (const [t, e] of use) { st += t; se += e; tt += t * t; te += t * e; }
      const m = use.length;
      k = (m * te - st * se) / (m * tt - st * st); c = (se - k * st) / m;
      const worst = [2.5, 1.5, 1, 1][j];
      use = hits.filter(([t, e]) => Math.abs(e - c - k * t) < worst);
    }
    if (use.length < 0.55 * (2 * n + 1)) return null;
    a = wrap(a - Math.atan(k)); d = c * Math.cos(Math.atan(k));
  }
  const nx = Math.cos(a), nz = Math.sin(a);
  return { x: x + nx * d, z: z + nz * d, nx, nz, d };
}

/** The same wherever it is held, over land, over water or right on the edge: always as seen `fromLand` or not, and the point of the edge that is
 *  nearest to x, z. */
function wall(game, x, z, reach, half, fromLand) {
  const look = (px, pz) => {
    const s = shore(game, px, pz, reach, half, fromLand);
    if (s) return s;
    const other = shore(game, px, pz, reach, half, !fromLand);
    return other && { ...other, nx: -other.nx, nz: -other.nz };
  };
  const wet = game.world.wet(x, z), round = Array.from({ length: 8 }, (_, i) => [x + 8 * Math.cos(i * Math.PI / 4), z + 8 * Math.sin(i * Math.PI / 4)]);
  let s = look(x, z);
  if (!s && round.some(([px, pz]) => game.world.wet(px, pz) !== wet)) for (const [px, pz] of round) if ((s = look(px, pz))) break;      // too near to see where the edge runs
  if (!s) return null;
  const t = (z - s.z) * s.nx - (x - s.x) * s.nz;
  return { ...s, x: s.x - s.nz * t, z: s.z + s.nx * t };
}

/** Height at which something floats at x, z; on land it stands on its keel. */
export function floating(game, entry, x, z) {
  const { sockets, min } = game.kit.item(entry.item), land = game.world.height(x, z), level = game.world.waterAt(x, z);
  return land >= level && !(entry.brain === 'crane' && level === SEA) ? land - min[1] : SEA - (sockets.waterline?.at[1] ?? 0);
}

/** Where ships and quay cranes would rather stand than at x, z, h; null: right there.  `either`: could lie the other way round as well. */
export function snapToQuay(game, entry, x, z, h) {
  if (entry.brain === 'ship') return snapShip(game, entry, x, z, h);
  const rail = entry.brain === 'gantry' && game.kit.item(entry.item).sockets.rail_water;
  return rail ? snapCrane(game, entry, x, z, 2 * rail.at[0]) : null;
}

export const DEEP = 3;                // tiers of a ship's load that cranes can work on
/** Bays of a container ship for boxes of this length: x of the columns, in its own space. */
const bays = (game, spec, length) => [...new Set((loadOf(game.kit, spec, DEEP)?.columns ?? []).filter((c) => c.length === length).map((c) => Math.round(c.x * 100) / 100))];

/** Metres to go along the wall to the nearest free berth: 0 if this one is free, null if there is none within `reach`.  The thing stands at
 *  x, z, reaches from lo to hi along the heading h and from left to right across it; `gap`: to `others`; ok(t): may it go t metres? */
function berth(game, x, z, h, { lo, hi, left, right, gap, reach, others, ok }) {
  const c = Math.cos(h), s = Math.sin(h), edge = game.world.size / 2, taken = [];
  for (const a of others) {
    const { min, max } = a.model.item, co = Math.cos(a.h), si = Math.sin(a.h), u = [], w = [];
    for (const p of [min[0], max[0]]) for (const q of [min[2], max[2]]) {
      const dx = a.x + co * p + si * q - x, dz = a.z - si * p + co * q - z;
      u.push(c * dx - s * dz); w.push(s * dx + c * dz);
    }
    if (Math.min(...w) < right && Math.max(...w) > left) taken.push([Math.min(...u) - hi - gap, Math.max(...u) - lo + gap]);
  }
  // both ends inside the world
  for (const [at, k] of [[x, c], [z, -s]]) if (Math.abs(k) > 0.05) {
    const [a, b] = [-edge, edge].map((e) => (e - at) / k).sort((p, q) => p - q);
    taken.push([-Infinity, a - lo], [b - hi, Infinity]);
  }
  const free = [0, ...taken.flat()].filter((t) => Math.abs(t) <= reach && taken.every(([a, b]) => t <= a || t >= b) && (!t || ok(t)));
  return free.length ? free.reduce((a, b) => (Math.abs(b) < Math.abs(a) ? b : a)) : null;
}

/** A ship near a quay lies alongside, facing more or less the way it was held, with a bay under the nearest crane, bow to stern with those that are there. */
function snapShip(game, entry, x, z, h) {
  const { min, max } = game.kit.item(entry.item), half = max[2], length = max[0] - min[0];
  const s = wall(game, x, z, half + 24, Math.min(length * 0.42, 70), false);
  if (!s) return null;
  const along = Math.atan2(-s.nx, -s.nz), to = Math.cos(wrap(along - h)) >= 0 ? along : wrap(along + Math.PI);      // the wall runs along (-nz, nx)
  const out = { x: s.x - s.nx * (half + GAP), z: s.z - s.nz * (half + GAP) };
  const c = Math.cos(to), n = Math.sin(to);
  let shift = 0, least = 6.95;
  for (const a of game.actors.values()) {
    if (!a.brain?.quayside || Math.hypot(a.x - out.x, a.z - out.z) > length / 2 + 60) continue;
    const dx = a.x - out.x, dz = a.z - out.z, u = c * dx - n * dz;
    for (const b of bays(game, entry.item, a.brain.length)) if (Math.abs(u - b) < least) { shift = u - b; least = Math.abs(shift); }
  }
  out.x += c * shift; out.z -= n * shift;
  const wet = (px, pz) => game.world.wet(px, pz), back = half + GAP + 4;
  const t = berth(game, out.x, out.z, to, { lo: min[0], hi: max[0], left: -half, right: half, gap: 7, reach: length * 0.6 + 30,
    others: [...game.actors.values()].filter((a) => !a.held && a.entry.brain === 'ship' && !a.brain.roams),
    ok: (d) => { const px = out.x + c * d, pz = out.z - n * d; return !wet(px + s.nx * back, pz + s.nz * back) && [min[0], max[0]].every((e) => wet(px + c * e, pz - n * e)); } });
  return t === null ? null : { x: out.x + c * t, z: out.z - n * t, h: to, either: true };
}

/** A quay crane near the water stands on the edge with its boom over it, and over a bay if there is a ship. */
function snapCrane(game, entry, x, z, gauge) {
  const s = wall(game, x, z, gauge / 2 + 32, 22, true);
  if (!s) return null;
  const back = gauge / 2 + RAIL, h = Math.atan2(-s.nz, s.nx), out = { x: s.x - s.nx * back, z: s.z - s.nz * back, h };
  let shift = 0, least = 6.95;
  for (const a of game.actors.values()) {
    if (a.held || !a.brain?.hold?.afloat || Math.abs(Math.cos(a.h - h)) > 0.05) continue;
    const c = Math.cos(a.h), n = Math.sin(a.h);
    for (const b of bays(game, a.spec, entry.item.includes('container=20') ? 20 : 40)) {
      const dx = a.x + c * b - out.x, dz = a.z - n * b - out.z, over = dx * s.nx + dz * s.nz, w = -dx * s.nz + dz * s.nx;
      if (over > 0 && over < 90 && Math.abs(w) < least) { shift = w; least = Math.abs(w); }
    }
  }
  out.x -= s.nz * shift; out.z += s.nx * shift;
  // the quay runs along (-nz, nx), the water is to its left
  const { min, max } = game.kit.item(entry.item), along = Math.atan2(-s.nx, -s.nz);
  const t = berth(game, out.x, out.z, along, { lo: min[2], hi: max[2], left: -gauge / 2, right: gauge / 2, gap: 1.5, reach: 45,
    others: [...game.actors.values()].filter((a) => !a.held && a.brain?.quayside),
    ok: (d) => !game.world.wet(out.x - s.nz * d, out.z + s.nx * d) });
  return t === null ? null : { x: out.x - s.nz * t, z: out.z + s.nx * t, h };
}
