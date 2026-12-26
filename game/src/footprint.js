// What a kit item occupies, on a 1 m grid in its own space: `solid` where something stands between bumper and cab-roof
// height (so a truck can drive under a portal crane), `top` the highest surface (so things can be put on it), `floor` a slab
// low enough to drive on, also under a roof (0: bare ground).
import * as THREE from 'three';

const LOW = 0.35, HIGH = 4.6;
const cache = new Map();
const m4 = new THREE.Matrix4(), v = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();

export function footprint(kit, spec) {
  if (cache.has(spec)) return cache.get(spec);
  const item = kit.item(spec);
  const x0 = Math.floor(item.min[0]), z0 = Math.floor(item.min[2]), w = Math.ceil(item.max[0]) - x0, d = Math.ceil(item.max[2]) - z0;
  const solid = new Uint8Array(w * d), top = new Float32Array(w * d).fill(-Infinity), floor = new Float32Array(w * d);
  const mark = (x, y0, y1, z) => {
    const i = Math.floor(x) - x0, j = Math.floor(z) - z0;
    if (i < 0 || j < 0 || i >= w || j >= d) return;
    const k = j * w + i;
    if (y1 > LOW && y0 < HIGH) solid[k] = 1;
    if (y1 > top[k]) top[k] = y1;
    if (y1 <= 0.3 && y1 > 0.005 && y1 - y0 < 0.02) floor[k] = Math.max(floor[k], y1);
  };
  const world = [], loose = [];         // barriers open for traffic: they are not in the way
  item.nodes.forEach((n, i) => {
    const m = new THREE.Matrix4().compose(v.fromArray(n.t), n.q ? q.fromArray(n.q) : q.identity(), n.s ? s.fromArray(n.s) : s.set(1, 1, 1));
    world[i] = n.parent === undefined ? m : m.premultiply(world[n.parent]);
    loose[i] = loose[n.parent] || (n.rec?.joint === 'pitch' && /^arm\d*$/.test(n.name) && n.rec.min === 0);
    if (n.geo === undefined || loose[i]) return;
    const g = kit.geometry(n.geo), p = g.attributes.position, index = g.index.array;
    m4.copy(world[i]);
    const at = new Float32Array(p.count * 3);
    for (let k = 0; k < p.count; k++) v.fromBufferAttribute(p, k).applyMatrix4(m4).toArray(at, 3 * k);
    for (let t = 0; t < index.length; t += 3) {
      const a = 3 * index[t], b = 3 * index[t + 1], c = 3 * index[t + 2];
      const lo = Math.min(at[a + 1], at[b + 1], at[c + 1]), hi = Math.max(at[a + 1], at[b + 1], at[c + 1]);
      // sample the triangle about every 0.7 m
      const reach = Math.max(Math.hypot(at[b] - at[a], at[b + 2] - at[a + 2]), Math.hypot(at[c] - at[a], at[c + 2] - at[a + 2]), Math.hypot(at[c] - at[b], at[c + 2] - at[b + 2]));
      const steps = Math.min(200, Math.ceil(reach / 0.7)) || 1, flat = hi - lo < 0.5;
      for (let u = 0; u <= steps; u++) for (let w2 = 0; w2 <= steps - u; w2++) {
        const f = u / steps, h = w2 / steps, e = 1 - f - h;
        const y = e * at[a + 1] + f * at[b + 1] + h * at[c + 1];
        mark(e * at[a] + f * at[b] + h * at[c], flat ? lo : y - 0.3, flat ? hi : y + 0.3, e * at[a + 2] + f * at[b + 2] + h * at[c + 2]);
      }
    }
  });
  const f = { x0, z0, w, d, solid, top, floor: floor.some((y) => y > 0) ? floor : null };
  cache.set(spec, f);
  return f;
}

/** Calls fn(x, z, solid, top) in world space for the 1 m cells of an item standing at x, z with heading h. */
export function eachCell(f, x, z, h, fn) {
  const c = Math.cos(h), n = Math.sin(h);
  for (let j = 0; j < f.d; j++) for (let i = 0; i < f.w; i++) {
    const k = j * f.w + i;
    if (f.top[k] === -Infinity) continue;
    const u = f.x0 + i + 0.5, v2 = f.z0 + j + 0.5;
    fn(x + c * u + n * v2, z - n * u + c * v2, f.solid[k], f.top[k]);
  }
}

/** Height of an item's surface above its origin at world point px, pz; -Infinity beside it. */
export function topAt(f, x, z, h, px, pz) {
  const c = Math.cos(h), n = Math.sin(h), dx = px - x, dz = pz - z;
  const i = Math.floor(c * dx - n * dz) - f.x0, j = Math.floor(n * dx + c * dz) - f.z0;
  return i < 0 || j < 0 || i >= f.w || j >= f.d ? -Infinity : f.top[j * f.w + i];
}

/** The floors of buildings that machines and people walk and drive on, 1 m squares: `at` is how high above the land one stands there. */
export class Floors {
  constructor(game) {
    this.game = game;
    this.data = null;
    this.dirty = true;
    for (const e of ['statics', 'loaded']) game.on(e, () => { this.dirty = true; });
    game.world.on('land', () => { this.dirty = true; });
  }

  #build() {
    const { world, actors } = this.game, n = world.size, r = n / 2;
    this.dirty = false;
    this.size = n;
    if (this.data?.length !== n * n) { this.data = new Float32Array(n * n); this.paved = new Uint8Array(n * n); } else { this.data.fill(0); this.paved.fill(0); }      // paved: no grass
    for (const { footprint: f, drives, held, brain, x, z, h, y } of actors.values()) {
      if (!f.floor || drives || held || brain?.train || brain?.roams || Math.abs(y - world.height(x, z)) > 1) continue;
      const c = Math.cos(h), s = Math.sin(h), xs = [], zs = [];
      for (const u of [f.x0, f.x0 + f.w]) for (const v of [f.z0, f.z0 + f.d]) { xs.push(x + c * u + s * v); zs.push(z - s * u + c * v); }
      for (let j = Math.max(0, Math.floor(Math.min(...zs) + r)); j < Math.min(n, Math.max(...zs) + r); j++) for (let i = Math.max(0, Math.floor(Math.min(...xs) + r)); i < Math.min(n, Math.max(...xs) + r); i++) {
        const px = i + 0.5 - r, pz = j + 0.5 - r, dx = px - x, dz = pz - z, a = Math.floor(c * dx - s * dz) - f.x0, b = Math.floor(s * dx + c * dz) - f.z0;
        if (a < 0 || b < 0 || a >= f.w || b >= f.d || !f.floor[b * f.w + a]) continue;
        this.paved[j * n + i] = 1;
        const up = y + f.floor[b * f.w + a] - world.height(px, pz);
        if (up > 0 && up < 0.6) this.data[j * n + i] = up;
      }
    }
  }

  /** Metres above the land; between squares it slopes, which is easy on the axles. */
  at(x, z) {
    if (this.dirty) this.#build();
    const { data, size: n } = this, u = x + n / 2 - 0.5, v = z + n / 2 - 0.5, i = Math.floor(u), j = Math.floor(v), k = j * n + i;
    if (i < 0 || j < 0 || i >= n - 1 || j >= n - 1) return 0;
    const a = data[k], b = data[k + 1], c = data[k + n], d = data[k + n + 1];
    if (!a && !b && !c && !d) return 0;
    const p = u - i, q = v - j;
    return (a * (1 - p) + b * p) * (1 - q) + (c * (1 - p) + d * p) * q;
  }
}
