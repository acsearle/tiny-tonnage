// The document: everything that is saved.  No rendering and no behaviour here.
//
//   land     heights on a grid of corners, surface kind per cell, and which cells are springs: water comes from there
//   objects  things from the catalogue: { id, cat, x, z, h, paint, variant, y?, parked? }
//   lines    roads, rails and other things drawn as a stroke: { id, type, points: [[x, z, y], ...], closed }
//   settings time of day, camera, ... : a plain object that game.js fills in
//
// Change it only through `edit(label, fn)`, which makes one undo step.  Listeners: world.on('add' | 'remove' | 'change' |
// 'line' | 'unline' | 'land' | 'load', fn).  'land' has { i0, j0, i1, j1 } in corners and which of { heights, surface, water } changed;
// water may have changed anywhere.
//
// Ground below SEA is dry until water reaches it: cells with a corner below SEA are flooded if they hang together with a spring, over edges
// that dip below SEA.  So water never ends at a drop: its shores are always land.
import { clamp, Emitter } from './util.js';

export const CELL = 2;                // metres
export const SEA = -2;                // water level; the untouched land is at 0
const SHORE = 1.6;                    // metres above it that count as shore
export const FLOOR = -40, CEILING = 60;
export const SURFACES = ['grass', 'meadow', 'dirt', 'gravel', 'sand', 'concrete', 'asphalt', 'paving', 'coal', 'rock'];
export const HARD = new Set(['concrete', 'asphalt', 'paving', 'gravel'].map((s) => SURFACES.indexOf(s)));

/** A cell of land is two triangles, split along the diagonal from (0, 0) to (1, 1), or along the other one if that has less of a
 *  drop: then the rims of cliffs run straight. */
export const splitsBack = (h00, h10, h01, h11) => Math.abs(h00 - h11) > Math.abs(h10 - h01) + 1e-4;

/** The mean of fn(x, z) round a corner, weighted by nearness.  Faces of cuts are hardly wider than a cell: with samples at the corners
 *  only, one that runs askew to the grid gets a scalloped, quilted wall. */
export const evened = (fn) => (x, z) => {
  let sum = 0;
  for (let j = 0; j < 6; j++) for (let i = 0; i < 6; i++) sum += TENT[i] * TENT[j] * fn(x + (i - 2.5) * CELL / 3, z + (j - 2.5) * CELL / 3);
  return sum;
};
const TENT = [1, 3, 5, 5, 3, 1].map((w) => w / 18);

export class World extends Emitter {
  constructor(size = 512) {
    super();
    this.guard = (x, z, height) => height;       // network.js: keeps the land below roads
    this.reset(size);
  }

  reset(size) {
    this.size = size;                 // metres; the world spans -size/2 .. size/2
    this.n = size / CELL;             // cells
    this.heights = new Float32Array((this.n + 1) ** 2);
    this.surface = new Uint8Array(this.n ** 2);
    this.source = new Uint8Array(this.n ** 2);          // springs; ground that is raised above SEA stops being one
    this.water = new Uint8Array(this.n ** 2);           // 2: under water, 1: shore, 0: dry.  Follows from the rest
    this.depth = new Uint8Array(this.n ** 2);           // the same if there were water everywhere
    this.stack = new Int32Array(this.n ** 2);
    this.objects = new Map();
    this.lines = new Map();
    this.settings = {};
    this.nextId = 1;
    this.past = [];
    this.future = [];
    this.open = null;
  }

  // -------------------------------------------------------------- land
  /** Height of the ground at x, z (bilinear, the same as what is drawn to within the grid's triangles). */
  height(x, z) {
    const n = this.n, u = clamp((x + this.size / 2) / CELL, 0, n - 1e-6), v = clamp((z + this.size / 2) / CELL, 0, n - 1e-6);
    const i = Math.floor(u), j = Math.floor(v), a = u - i, b = v - j, H = this.heights, k = j * (n + 1) + i;
    if (splitsBack(H[k], H[k + 1], H[k + n + 1], H[k + n + 2])) {
      return a + b < 1 ? H[k] + a * (H[k + 1] - H[k]) + b * (H[k + n + 1] - H[k])
        : H[k + n + 2] + (1 - a) * (H[k + n + 1] - H[k + n + 2]) + (1 - b) * (H[k + 1] - H[k + n + 2]);
    }
    return a > b ? H[k] + a * (H[k + 1] - H[k]) + b * (H[k + n + 2] - H[k + 1])
      : H[k] + b * (H[k + n + 1] - H[k]) + a * (H[k + n + 2] - H[k + n + 1]);
  }
  surfaceAt(x, z) {
    const n = this.n, i = Math.floor((x + this.size / 2) / CELL), j = Math.floor((z + this.size / 2) / CELL);
    return i < 0 || j < 0 || i >= n || j >= n ? 0 : this.surface[j * n + i];
  }
  /** Level of the water at x, z or on the shore next to it, else -Infinity. */
  waterAt(x, z) {
    const n = this.n, i = clamp(Math.floor((x + this.size / 2) / CELL), 0, n - 1), j = clamp(Math.floor((z + this.size / 2) / CELL), 0, n - 1);
    return this.water[j * n + i] ? SEA : -Infinity;
  }
  wet(x, z) { return this.height(x, z) < this.waterAt(x, z); }
  /** Height of what one sees from above, ground or water. */
  top(x, z) { return Math.max(this.height(x, z), this.waterAt(x, z)); }
  inside(x, z, margin = 0) { const r = this.size / 2 - margin; return Math.abs(x) <= r && Math.abs(z) <= r; }

  /** Change heights in a rectangle of the world: fn(x, z, height) -> height.  spring(x, z): should water come out of the cell with this
   *  centre, if it is low enough then?  Inside edit(). */
  sculpt(x0, z0, x1, z1, fn, spring = null) {
    const { n, size, heights: H } = this, r = size / 2;
    const i0 = Math.max(0, Math.ceil((x0 + r) / CELL)), i1 = Math.min(n, Math.floor((x1 + r) / CELL));
    const j0 = Math.max(0, Math.ceil((z0 + r) / CELL)), j1 = Math.min(n, Math.floor((z1 + r) / CELL));
    if (i1 < i0 || j1 < j0) return;
    this.#keepLand();
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const k = j * (n + 1) + i;
      const x = i * CELL - r, z = j * CELL - r;
      H[k] = clamp(this.guard(x, z, fn(x, z, H[k])), FLOOR, CEILING);
    }
    if (spring) for (let j = Math.max(0, j0 - 1); j <= Math.min(n - 1, j1); j++) for (let i = Math.max(0, i0 - 1); i <= Math.min(n - 1, i1); i++) {
      if (spring((i + 0.5) * CELL - r, (j + 0.5) * CELL - r)) this.source[j * n + i] = 1;
    }
    this.emit('land', { i0, j0, i1, j1, heights: true, water: this.#flow(i0, j0, i1, j1, !!spring) });
  }

  /** Let the water find its way after the heights of these corners changed, or springs (`force`).  True if it went anywhere. */
  #flow(i0 = 0, j0 = 0, i1 = this.n, j1 = this.n, force = true) {
    const { n, heights: H, source, depth, stack, water: before } = this, m = n + 1;
    for (let j = Math.max(0, j0 - 1); j <= Math.min(n - 1, j1); j++) for (let i = Math.max(0, i0 - 1); i <= Math.min(n - 1, i1); i++) {
      const k = j * n + i, c = j * m + i, low = Math.min(H[c], H[c + 1], H[c + m], H[c + m + 1]), d = low < SEA ? 2 : low < SEA + SHORE ? 1 : 0;
      if (d < 2) source[k] = 0;
      if (d !== depth[k]) { depth[k] = d; force = true; }
    }
    if (!force) return false;
    const water = this.water = new Uint8Array(n * n);
    let top = 0;
    const wade = (k, d) => { if (depth[k] === d && !water[k]) { water[k] = d; stack[top++] = k; } };
    const spread = (d, level) => {                      // to the cells next door, where the edge between them is low enough
      while (top) {
        const k = stack[--top], i = k % n, c = k + (k - i) / n, a = H[c] < level, b = H[c + 1] < level, e = H[c + m] < level, f = H[c + m + 1] < level;
        if (i && (a || e)) wade(k - 1, d);
        if (i < n - 1 && (b || f)) wade(k + 1, d);
        if (k >= n && (a || b)) wade(k - n, d);
        if (k < n * n - n && (e || f)) wade(k + n, d);
      }
    };
    for (let k = 0; k < n * n; k++) if (source[k]) wade(k, 2);
    spread(2, SEA);
    for (let k = 0; k < n * n; k++) if (water[k]) stack[top++] = k;
    spread(1, SEA + SHORE);
    return water.some((w, k) => w !== before[k]);
  }

  /** Paint cells of a rectangle: fn(x, z, surface) -> surface index, at cell centres.  Inside edit(). */
  paint(x0, z0, x1, z1, fn) {
    const { n, size, surface: S } = this, r = size / 2;
    const i0 = Math.max(0, Math.floor((x0 + r) / CELL)), i1 = Math.min(n - 1, Math.floor((x1 + r) / CELL));
    const j0 = Math.max(0, Math.floor((z0 + r) / CELL)), j1 = Math.min(n - 1, Math.floor((z1 + r) / CELL));
    if (i1 < i0 || j1 < j0) return;
    this.#keepLand();
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const k = j * n + i;
      S[k] = fn((i + 0.5) * CELL - r, (j + 0.5) * CELL - r, S[k]);
    }
    this.emit('land', { i0, j0, i1: i1 + 1, j1: j1 + 1, surface: true });
  }

  // -------------------------------------------------------------- things.  All inside edit().
  add(object) {
    const o = { id: this.nextId++, h: 0, ...object };
    this.#record({ kind: 'object', id: o.id, before: null, after: o });
    this.objects.set(o.id, o);
    this.emit('add', o);
    return o;
  }
  remove(id) {
    const o = this.objects.get(id);
    if (!o) return;
    this.#record({ kind: 'object', id, before: o, after: null });
    this.objects.delete(id);
    this.emit('remove', o);
  }
  change(id, values) {
    const before = this.objects.get(id);
    if (!before) return;
    const o = { ...before, ...values };
    this.#record({ kind: 'object', id, before, after: o });
    this.objects.set(id, o);
    this.emit('change', o, before);
    return o;
  }
  addLine(line) {
    const l = { id: this.nextId++, ...line };
    this.#record({ kind: 'line', id: l.id, before: null, after: l });
    this.lines.set(l.id, l);
    this.emit('line', l);
    return l;
  }
  removeLine(id) {
    const l = this.lines.get(id);
    if (!l) return;
    this.#record({ kind: 'line', id, before: l, after: null });
    this.lines.delete(id);
    this.emit('unline', l);
  }

  // -------------------------------------------------------------- undo
  /** Everything fn does to the world becomes one undo step.  `merge`: join it to the previous step with the same label
   *  (a brush stroke is many edits). */
  edit(label, fn, merge = false) {
    if (this.open) return fn();
    const last = this.past.at(-1);
    const step = merge && last?.label === label && last.mergeable ? last : { label, changes: [], land: null, mergeable: merge };
    this.open = step;
    try { return fn(); } finally {
      this.open = null;
      if (step !== last) {
        if (step.land && ['heights', 'surface', 'source'].every((grid) => step.land[grid].every((v, i) => v === this[grid][i]))) step.land = null;
        if (step.changes.length || step.land) this.past.push(step);
        if (this.past.length > 60) this.past.shift();
      }
      if (step === this.past.at(-1)) {                     // else nothing was changed
        this.future.length = 0;
        this.emit('edit', label);
      }
    }
  }
  /** The next edit starts a new undo step even if it has the same label. */
  seal() { const last = this.past.at(-1); if (last) last.mergeable = false; }

  #record(change) {
    if (!this.open) throw new Error('world changes belong inside world.edit()');
    this.open.changes.push(change);
  }
  #keepLand() {
    if (!this.open) throw new Error('world changes belong inside world.edit()');
    this.open.land ??= { heights: this.heights.slice(), surface: this.surface.slice(), source: this.source.slice() };
  }
  #swapLand(step) {
    if (!step.land) return;
    const { heights, surface, source } = this, land = step.land;
    step.land = { heights, surface, source };
    Object.assign(this, land);
    this.emit('land', { i0: 0, j0: 0, i1: this.n, j1: this.n, heights: true, surface: true, water: this.#flow() });
  }
  #apply({ kind, id }, to, from) {
    const map = kind === 'object' ? this.objects : this.lines, [add, remove] = kind === 'object' ? ['add', 'remove'] : ['line', 'unline'];
    if (to) map.set(id, to); else map.delete(id);
    if (kind === 'object' && to && from) this.emit('change', to, from);
    else {
      if (from) this.emit(remove, from);
      if (to) this.emit(add, to);
    }
  }
  undo() {
    const step = this.past.pop();
    if (!step) return null;
    this.#swapLand(step);
    for (const c of step.changes.toReversed()) this.#apply(c, c.before, c.after);
    this.future.push(step);
    this.emit('edit', 'undo');
    return step.label;
  }
  redo() {
    const step = this.future.pop();
    if (!step) return null;
    this.#swapLand(step);
    for (const c of step.changes) this.#apply(c, c.after, c.before);
    this.past.push(step);
    this.emit('edit', 'redo');
    return step.label;
  }

  // -------------------------------------------------------------- saving
  /** Plain JSON.  Heights are stored in centimetres (what is below SEA stays below it), all grids run-length encoded. */
  save() {
    const num = (v) => Math.round(v * 100) / 100;
    const tidy = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, typeof v === 'number' && k !== 'id' ? Math.round(v * 1000) / 1000 : v]));
    return { game: 'tiny-tonnage', version: 1, size: this.size, heights: encode(this.heights, (h) => (h < SEA ? Math.min(Math.round(h * 100), SEA * 100 - 1) : Math.round(h * 100))),
      surface: encode(this.surface, (s) => s), source: encode(this.source, (s) => s),
      objects: [...this.objects.values()].map(tidy), lines: [...this.lines.values()].map((l) => ({ ...l, points: l.points.map((p) => p.map(num)) })),
      settings: this.settings };
  }
  load(data) {
    if (data?.game !== 'tiny-tonnage') throw new Error('This is not a Tiny Tonnage save');
    if (data.version > 1) throw new Error('This save comes from a newer version of the game');
    const { size } = data, n = size / CELL, finite = (...values) => values.every(Number.isFinite), known = (thing) => thing && Number.isInteger(thing.id);
    if (!Number.isInteger(n) || size < 32 || size > 4096) throw new Error('This save is damaged: it does not say how large the land is');
    const heights = decode(data.heights, new Float32Array((n + 1) ** 2), 0.01), surface = decode(data.surface, new Uint8Array(n ** 2), 1, SURFACES.length - 1);
    const source = data.source ? decode(data.source, new Uint8Array(n ** 2), 1, 1) : new Uint8Array(n ** 2).fill(1);          // once all low ground was under water
    const objects = [data.objects ?? []].flat().filter((o) => known(o) && finite(o.x, o.z, o.h ?? 0, o.y ?? 0, ...(o.live ?? [])));
    const lines = [data.lines ?? []].flat().filter((l) => known(l) && Array.isArray(l.points) && l.points.length > 1 && l.points.every((p) => Array.isArray(p) && p.length > 1 && finite(...p)));
    this.emit('unload');
    this.reset(size);
    Object.assign(this, { heights, surface, source });
    this.#flow();
    for (const o of objects) this.objects.set(o.id, o);
    for (const l of lines) this.lines.set(l.id, l);
    this.settings = data.settings ?? {};
    this.nextId = 1 + Math.max(0, ...this.objects.keys(), ...this.lines.keys());
    this.emit('load');
  }
}

/** "value*count,value,..." */
function encode(array, value) {
  const out = [];
  for (let i = 0; i < array.length;) {
    const v = value(array[i]);
    let n = 1;
    while (i + n < array.length && value(array[i + n]) === v) n++;
    out.push(n > 1 ? `${v}*${n}` : `${v}`);
    i += n;
  }
  return out.join();
}
function decode(text, array, scale, most = 1e6) {
  let i = 0;
  for (const run of String(text).split(',')) {
    const [v, n = 1] = run.split('*').map(Number);
    if (!(v <= most && v >= (scale < 1 ? -most : 0) && n > 0)) throw new Error('This save is damaged: its land cannot be read');
    array.fill(v * scale, i, i += n);
  }
  if (i !== array.length) throw new Error('This save is damaged: some of its land is missing');
  return array;
}
