// Where things can go: two grids (land, sea) of 2 m cells with the distance to the nearest obstacle, and A* on them.
//
//   clearance(x, z)   built(x, z)   free(x, z, r)   sees(x0, z0, x1, z1, r)     look at one place or line
//   path(x0, z0, x1, z1, r, options)  somewhere(x, z, reach, r, options)  nearestFree(x, z, r)      search: only when game.budget()
//   joined(x0, z0, x1, z1)            is there any way at all between two places?
import { CELL, SEA, SURFACES, HARD } from './world.js';
import { clamp } from './util.js';
import { eachCell } from './footprint.js';

// What kind[] holds beside the indices of SURFACES.
export const ROAD = 253, RAIL = 254, HAUL = 255;       // HAUL: haul roads, for site traffic
/** Is this kind of cell made for others to drive along? */
export const isWay = (kind) => kind >= ROAD;
const STEEP = 0.34;                   // steepest drivable slope, rise over run
const DROP = 0.9;                     // metres from the edge of a road down to the land beside it that nobody drives over
const ROUGH = new Set(['dirt', 'gravel', 'coal', 'sand', 'rock'].map((s) => SURFACES.indexOf(s)));

export class Nav {
  constructor(game) {
    this.game = game;
    this.dirty = true;
    this.next = 0;
    let late = false;                 // changed under the brush: a few times per second is enough, and once at the end
    const touch = () => { this.dirty = true; }, brushing = () => !!game.tools?.brush?.from;
    for (const e of ['load', 'line', 'unline']) game.world.on(e, touch);
    game.world.on('land', () => { if (brushing()) late = true; else touch(); });
    game.on('frame', () => {
      if (!late || brushing() && performance.now() < this.next) return;
      late = false;
      touch();
      this.next = performance.now() + 250;
    });
    game.on('statics', touch);        // a thing that does not drive was put down, moved or removed
  }

  /** Rebuild the grids if something changed. */
  refresh() {
    if (!this.dirty) return;
    this.dirty = false;
    const { world, actors } = this.game, { n, size, heights: H, surface: F, water: W } = world, r = size / 2, m = n + 1;
    this.n = n; this.r = r;
    const land = new Uint8Array(n * n), sea = new Uint8Array(n * n), kind = this.kind = F.slice();        // 1 = blocked
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const k = j * n + i, a = H[j * m + i], b = H[j * m + i + 1], c = H[(j + 1) * m + i], d = H[(j + 1) * m + i + 1];
      const lo = Math.min(a, b, c, d), hi = Math.max(a, b, c, d);
      land[k] = (W[k] && lo < SEA + 0.4) || hi - lo > STEEP * CELL * 1.4 ? 1 : 0;
      sea[k] = !W[k] || hi > SEA - 1.2 ? 1 : 0;
    }
    const deck = new Float32Array(n * n).fill(NaN);        // height of the surface of roads and rails; Infinity on and under bridges
    this.game.network?.eachCell((x, z, open, road, wall, haul, y) => {        // decks of bridges, road surfaces, rails, fences
      const k = this.index(x, z);
      if (k < 0) return;
      if (open && !(W[k] && y < SEA)) { land[k] = 0; if (!(deck[k] <= y)) deck[k] = y; } else if (y === Infinity) deck[k] = y;
      if (road) { if (kind[k] !== HAUL) kind[k] = haul ? HAUL : ROAD; } else if (open && !isWay(kind[k])) kind[k] = RAIL;
      if (wall & 1) land[k] = 1;
      if (wall & 2) sea[k] = 1;
    });
    for (let j = 1; j < n - 1; j++) for (let i = 1; i < n - 1; i++) {      // no driving down the wall beside a road, or up it
      const k = j * n + i, y = deck[k];
      if (!Number.isFinite(y)) continue;
      for (let e = 0; e < 8; e++) {
        const q = k + DJ[e] * n + DI[e], c = q + j + DJ[e];
        if (deck[q] !== Infinity && y - (Number.isNaN(deck[q]) ? (H[c] + H[c + 1] + H[c + m] + H[c + m + 1]) / 4 : deck[q]) > DROP) land[q] = 1;
      }
    }
    this.solid = new Uint8Array(size * size);          // things that stand about, in squares of 1 m
    for (const actor of actors.values()) {
      if (actor.drives || actor.held || actor.brain?.train || actor.brain?.roams) continue;
      const { x, z, h } = actor, tree = /^(tree|bush)/.test(actor.entry.id), vessel = actor.entry.group === 'ship';                  // wider above than at the keel
      eachCell(actor.footprint, x, z, h, (px, pz, solid) => {
        const k = this.index(px, pz);
        if (tree && k >= 0 && (kind[k] === ROAD || kind[k] === HAUL) && Math.hypot(px - x, pz - z) > 1.2) return;          // branches over a road give way
        if (k >= 0 && (solid || vessel)) { this.solid[Math.floor(pz + r) * size + Math.floor(px + r)] = 1; land[k] = 1; if (actor.y < SEA + 3) sea[k] = 1; }
      });
    }
    this.game.cargo.eachSpot((x, z) => { const k = this.index(x, z); if (k >= 0) land[k] = 1; });               // boxes under cranes
    // no slipping through between two blocked cells that only touch at a corner, like those of a slanting fence
    for (let j = 1; j < n; j++) for (let i = 1; i < n; i++) {
      const d = j * n + i, a = d - n - 1, b = d - n, c = d - 1;
      if (land[a] && land[d] && !land[b] && !land[c]) { if (!isWay(kind[b])) land[b] = 1; else if (!isWay(kind[c])) land[c] = 1; }
      else if (land[b] && land[c] && !land[a] && !land[d]) { if (!isWay(kind[a])) land[a] = 1; else if (!isWay(kind[d])) land[d] = 1; }
    }
    this.land = distances(land, n);
    this.sea = distances(sea, n);
    this.zones = {};
    this.plots = null;
    this.version = (this.version ?? 0) + 1;
  }

  index(x, z) {
    const i = Math.floor((x + this.r) / CELL), j = Math.floor((z + this.r) / CELL);
    return i < 0 || j < 0 || i >= this.n || j >= this.n ? -1 : j * this.n + i;
  }
  /** Metres to the nearest obstacle; 0 = blocked. */
  clearance(x, z, medium = 'land') {
    this.refresh();
    const k = this.index(x, z);
    return k < 0 ? 0 : this[medium][k];
  }
  /** Does a building or other thing stand right there?  Finer than clearance(), and blind to land and lines. */
  built(x, z) {
    this.refresh();
    const { size } = this.game.world, i = Math.floor(x + this.r), j = Math.floor(z + this.r);
    return i >= 0 && j >= 0 && i < size && j < size && this.solid[j * size + i] === 1;
  }
  free(x, z, radius, medium = 'land') { return this.clearance(x, z, medium) >= radius; }

  /** Is the straight line free for something of this radius? */
  sees(x0, z0, x1, z1, radius, medium = 'land', shut = 0) {
    this.refresh();
    const D = this[medium], d = Math.hypot(x1 - x0, z1 - z0), steps = Math.ceil(d / 1.5);
    for (let i = 1; i <= steps; i++) {
      const k = this.index(x0 + (x1 - x0) * i / steps, z0 + (z1 - z0) * i / steps);
      if (k < 0 || D[k] < radius || (shut && this.shut[k] === shut)) return false;
    }
    return true;
  }

  /** Number of the connected region that a place belongs to, 0 = blocked.  `radius`: for something as wide as this. */
  zone(x, z, medium = 'land', radius = 0) {
    this.refresh();
    const k = this.index(x, z);
    return k < 0 ? 0 : (this.zones[medium + radius] ??= regions(this[medium], this.n, radius)).label[k];
  }
  /** Number of the piece of land between roads, railways and obstacles, 0 = on one of them.  Haul roads do not divide the land. */
  plot(x, z) {
    this.refresh();
    const k = this.index(x, z);
    return k < 0 ? 0 : (this.plots ??= regions(this.land.map((d, i) => (this.kind[i] === ROAD || this.kind[i] === RAIL ? 0 : d)), this.n, 0).label)[k];
  }
  joined(x0, z0, x1, z1, medium = 'land', radius = 0) {
    const a = this.zone(x0, z0, medium, radius), b = this.zone(x1, z1, medium, radius);
    return !a || !b || a === b;                     // what stands in something may still get out
  }
  /** The zone for something of this radius that it gets into from x, z, also from a tight place beside it; 0 = unknown. */
  #outlet(x, z, medium, radius) {
    for (let d = 0; d <= 8; d += CELL) for (const [u, v] of d ? AROUND : [[0, 0]]) { const zone = this.zone(x + u * d, z + v * d, medium, radius); if (zone) return zone; }
    return 0;
  }
  /** The free place nearest to x, z, or null: not on a scrap of land that leads nowhere, if possible. */
  nearestFree(x, z, radius, reach = 90, medium = 'land', ok = null) {
    this.refresh();
    let small = null;
    for (let r = 0; r <= reach; r += CELL) for (let i = 0, n = Math.max(1, Math.ceil(r * 1.6)); i < n; i++) {
      const a = 2 * Math.PI * i / n, px = x + Math.cos(a) * r, pz = z + Math.sin(a) * r;
      if (!this.free(px, pz, radius, medium) || (ok && !ok(px, pz))) continue;
      const zone = this.zone(px, pz, medium);
      if (this.zones[medium + 0].size[zone] > 200) return [px, pz];
      small ??= [px, pz];
    }
    return small;
  }

  /** Path as [[x, z], ...] from start to goal, or null.  `taste`: 'hard' (roads, yards), 'rough' (open ground), 'yard' (anything but roads) or null.
   *  Smoothed: straight where it can be, corners rounded with radius `turn` where there is room; `turn` 0 keeps the corners.
   *  `avoid`: circles [x, z, r, x, z, r, ...] to keep out of, e.g. of a machine that is in the way. */
  path(x0, z0, x1, z1, radius, { medium = 'land', taste = null, limit = 40000, turn = 12, avoid = null } = {}) {
    this.refresh();
    const { n } = this, D = this[medium], K = this.kind;
    const start = this.index(x0, z0), goal = this.index(x1, z1);
    if (start < 0 || goal < 0 || D[goal] < radius || !this.joined(x0, z0, x1, z1, medium) || !this.joined(x0, z0, x1, z1, medium, radius)) return null;
    const shut = avoid ? this.#close(avoid, radius, start) : 0;
    if (shut && this.shut[goal] === shut) return null;
    if (!this.g || this.g.length !== n * n) { this.g = new Float32Array(n * n); this.from = new Int32Array(n * n); this.stamp = new Uint32Array(n * n); this.mark = 0; }
    const { g, from, stamp } = this, mark = ++this.mark, heap = new Heap(), gi = goal % n, gj = (goal / n) | 0;
    const guess = (k) => { const dx = Math.abs(k % n - gi), dz = Math.abs(((k / n) | 0) - gj); return Math.max(dx, dz) + 0.414 * Math.min(dx, dz); };
    g[start] = 0; from[start] = -1; stamp[start] = mark;
    heap.push(start, guess(start));
    let found = false;
    for (let steps = 0; heap.size && steps < limit; steps++) {
      const k = heap.pop();
      if (k === goal) { found = true; break; }
      const i = k % n, j = (k / n) | 0;
      for (let e = 0; e < 8; e++) {
        const ii = i + DI[e], jj = j + DJ[e];
        if (ii < 0 || jj < 0 || ii >= n || jj >= n) continue;
        const q = jj * n + ii;
        // a start inside something may leave it
        if ((D[q] < radius && D[q] <= D[k]) || (shut && this.shut[q] === shut)) continue;
        let cost = e < 4 ? 1 : 1.414;
        if (taste === 'hard') cost *= K[q] === RAIL ? 6 : isWay(K[q]) || HARD.has(K[q]) ? 1 : 3.5;
        else if (taste === 'yard') cost *= isWay(K[q]) ? 3 : 1;
        else if (taste === 'rough') cost *= K[q] === HAUL ? 0.8 : ROUGH.has(K[q]) ? 1 : isWay(K[q]) ? 6 : 2.5;
        if (D[q] < radius + 3) cost *= 1.5;
        const total = g[k] + cost;
        if (stamp[q] === mark && total >= g[q]) continue;
        g[q] = total; from[q] = k; stamp[q] = mark;
        heap.push(q, total + guess(q) * 1.05);
      }
    }
    if (!found) return null;
    const cells = [];
    for (let k = goal; k >= 0; k = from[k]) cells.push([(k % n + 0.5) * CELL - this.r, (((k / n) | 0) + 0.5) * CELL - this.r]);
    cells.reverse();
    cells[0] = [x0, z0];
    cells[cells.length - 1] = [x1, z1];
    // pull the string tight, but only where that does not leave the preferred ground for long
    const out = [cells[0]];
    for (let a = 0; a < cells.length - 1;) {
      let b = a + 1;
      const far = Math.min(cells.length - 1, a + (taste ? 10 : 40));
      for (let t = far; t > a + 1; t--) {               // with some room to spare unless the gap is narrow
        const room = Math.max(radius, Math.min(radius + 2.5, this.clearance(...cells[a], medium), this.clearance(...cells[t], medium)));
        if (this.sees(...cells[a], ...cells[t], room, medium, shut)) { b = t; break; }
      }
      out.push(cells[b]);
      a = b;
    }
    return turn ? round(out, turn, (ax, az, bx, bz) => this.sees(ax, az, bx, bz, radius, medium, shut)) : out;
  }
  /** Is there a road or railway within `r` metres? */
  #beside(x, z, r) {
    for (let d = r; d > 0; d -= 7) for (const [u, v] of AROUND) { const q = this.index(x + u * d, z + v * d); if (q >= 0 && isWay(this.kind[q])) return true; }
    return false;
  }
  /** Mark the cells of the circles [x, z, r, ...], given `radius` more.  A circle that the cell `start` is in ends short of it. */
  #close(circles, radius, start) {
    const { n } = this, r0 = this.r;
    if (this.shut?.length !== n * n) { this.shut = new Uint32Array(n * n); this.shutMark = 0; }
    const mark = ++this.shutMark;
    for (let c = 0; c < circles.length; c += 3) {
      const x = circles[c] + r0, z = circles[c + 1] + r0, r = Math.min(circles[c + 2] + radius, Math.hypot((start % n + 0.5) * CELL - x, (((start / n) | 0) + 0.5) * CELL - z) - 0.1);
      for (let j = Math.max(0, Math.floor((z - r) / CELL)); j <= Math.min(n - 1, Math.floor((z + r) / CELL)); j++) {
        for (let i = Math.max(0, Math.floor((x - r) / CELL)); i <= Math.min(n - 1, Math.floor((x + r) / CELL)); i++) {
          if (Math.hypot((i + 0.5) * CELL - x, (j + 0.5) * CELL - z) < r) this.shut[j * n + i] = mark;
        }
      }
    }
    return mark;
  }

  /** A random free point at most `reach` metres from x, z, or null.  `from`: [x, z] that it can be reached from.  `aside`: metres to keep
   *  from roads and rails.  `plot`: [x, z] that no road or railway should separate it from.  `strict`: nothing rather than ground that is not to
   *  its taste.  `like`: only ground of this kind.  `girth`: the radius that path() will be asked for. */
  somewhere(x, z, reach, radius, { medium = 'land', least = 0, taste = null, from = null, aside = 0, plot = null, strict = false, like = null, girth = radius, tries = 24 } = {}) {
    this.refresh();
    const zone = from ? this.zone(...from, medium) : 0, wide = from ? this.#outlet(...from, medium, girth) : 0, yard = plot ? this.plot(...plot) : 0;
    let best = null;
    for (let i = 0; i < tries; i++) {
      const a = Math.random() * 2 * Math.PI, d = least + (reach - least) * Math.sqrt(Math.random()), px = x + Math.cos(a) * d, pz = z + Math.sin(a) * d;
      const k = this.index(px, pz);
      if (k < 0 || this[medium][k] < radius + 1 || (zone && this.zone(px, pz, medium) !== zone) || (wide && this.zone(px, pz, medium, girth) !== wide)) continue;
      const kind = this.kind[k];
      if (kind === RAIL || (yard && this.plot(px, pz) !== yard) || (like !== null && kind !== like)) continue;             // do not stop on a railway
      if (aside && this.#beside(px, pz, aside)) continue;
      if (taste === 'hard' ? isWay(kind) || HARD.has(kind) : taste === 'rough' ? ROUGH.has(kind) || kind === HAUL : true) return [px, pz];
      if (!strict) best ??= [px, pz];
    }
    return best;
  }
}
const AROUND = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [0.7, 0.7], [0.7, -0.7], [-0.7, 0.7], [-0.7, -0.7]];
const DI = [1, -1, 0, 0, 1, 1, -1, -1], DJ = [0, 0, 1, -1, 1, -1, 1, -1];

/** Round the corners of a line of points with radius R, less where `clear(ax, az, bx, bz)` says that cutting the corner would hit something. */
export function round(points, R = 12, clear = null) {
  const out = [points[0]];
  for (let i = 1; i < points.length - 1; i++) {
    const [ax, az] = points[i - 1], [bx, bz] = points[i], [cx, cz] = points[i + 1];
    const la = Math.hypot(bx - ax, bz - az), lc = Math.hypot(cx - bx, cz - bz);
    const turn = la && lc ? Math.acos(clamp(((bx - ax) * (cx - bx) + (bz - az) * (cz - bz)) / (la * lc), -1, 1)) : 0;
    if (turn < 0.05) { out.push(points[i]); continue; }
    let arc = null;
    for (let t = Math.min(R * Math.tan(Math.min(turn, 2.6) / 2), la / 2, lc / 2), tries = 0; tries < 4 && !arc; t *= 0.6, tries++) {
      const px = bx + (ax - bx) * t / la, pz = bz + (az - bz) * t / la, qx = bx + (cx - bx) * t / lc, qz = bz + (cz - bz) * t / lc, n = Math.ceil(turn / 0.16);
      arc = [];
      for (let k = 0; k <= n; k++) { const f = k / n, e = 1 - f; arc.push([e * e * px + 2 * e * f * bx + f * f * qx, e * e * pz + 2 * e * f * bz + f * f * qz]); }
      if (clear && arc.some((p, k) => k && !clear(...arc[k - 1], ...p))) arc = null;
    }
    out.push(...(arc ?? [points[i]]));
  }
  out.push(points.at(-1));
  return out;
}

/** Number the connected regions of cells with this much room: { label per cell, size per label }. */
function regions(D, n, radius) {
  const label = new Uint16Array(n * n), size = [0], stack = [], free = (d) => d > 0 && d >= radius;
  for (let start = 0; start < D.length; start++) {
    if (label[start] || !free(D[start])) continue;
    const id = Math.min(size.length, 65535);
    size[id] = 0;
    label[start] = id;
    stack.push(start);
    while (stack.length) {
      const k = stack.pop(), i = k % n, j = (k / n) | 0;
      size[id]++;
      for (let e = 0; e < 8; e++) {
        const ii = i + DI[e], jj = j + DJ[e], q = jj * n + ii;
        if (ii < 0 || jj < 0 || ii >= n || jj >= n || label[q] || !free(D[q])) continue;
        label[q] = id;
        stack.push(q);
      }
    }
  }
  return { label, size };
}

/** Metres from each cell's centre to the nearest blocked cell or the edge of the world (two chamfer passes). */
function distances(blocked, n) {
  const D = new Float32Array(n * n), a = CELL, b = CELL * 1.414;
  for (let k = 0; k < D.length; k++) D[k] = blocked[k] ? 0 : 1e6;
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
    const k = j * n + i;
    if (i === 0 || j === 0 || i === n - 1 || j === n - 1) D[k] = Math.min(D[k], a);
    if (i > 0) D[k] = Math.min(D[k], D[k - 1] + a);
    if (j > 0) { D[k] = Math.min(D[k], D[k - n] + a); if (i > 0) D[k] = Math.min(D[k], D[k - n - 1] + b); if (i < n - 1) D[k] = Math.min(D[k], D[k - n + 1] + b); }
  }
  for (let j = n - 1; j >= 0; j--) for (let i = n - 1; i >= 0; i--) {
    const k = j * n + i;
    if (i < n - 1) D[k] = Math.min(D[k], D[k + 1] + a);
    if (j < n - 1) { D[k] = Math.min(D[k], D[k + n] + a); if (i < n - 1) D[k] = Math.min(D[k], D[k + n + 1] + b); if (i > 0) D[k] = Math.min(D[k], D[k + n - 1] + b); }
  }
  return D;
}

class Heap {
  constructor() { this.keys = []; this.costs = []; }
  get size() { return this.keys.length; }
  push(key, cost) {
    const { keys, costs } = this;
    let i = keys.length;
    while (i > 0) { const p = (i - 1) >> 1; if (costs[p] <= cost) break; keys[i] = keys[p]; costs[i] = costs[p]; i = p; }
    keys[i] = key; costs[i] = cost;
  }
  pop() {
    const { keys, costs } = this, top = keys[0], key = keys.pop(), cost = costs.pop(), n = keys.length;
    if (n) {
      let i = 0;
      for (;;) {
        let c = 2 * i + 1;
        if (c >= n) break;
        if (c + 1 < n && costs[c + 1] < costs[c]) c++;
        if (costs[c] >= cost) break;
        keys[i] = keys[c]; costs[i] = costs[c]; i = c;
      }
      keys[i] = key; costs[i] = cost;
    }
    return top;
  }
}
