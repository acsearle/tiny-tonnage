// A growing mesh for things that are generated in code: roads, bridges, fences.  Vertices carry
//   look  colour (square root of linear) and kind of surface: see KINDS in lines.js
//   at    s, o: metres along and to the left of a line;  d0, d1: metres to the junction at either end
//
// A frame is a place on a line: { x, y, z, h, s, d0, d1 } with c = cos h, n = sin h.  A profile is a list of [o, y]: what is swept
// along the frames.  Seen in the direction of travel, going from left to right gives a face that looks up.
import * as THREE from 'three';

const colors = new Map();
const linear = (hex) => {
  if (!colors.has(hex)) { const c = new THREE.Color(hex); colors.set(hex, [c.r, c.g, c.b].map((v) => Math.round(Math.sqrt(v) * 255))); }
  return colors.get(hex);
};

export class Soup {
  constructor() {
    this.size = 4096; this.room = 8192;
    this.position = new Float32Array(this.size * 3); this.normal = new Int8Array(this.size * 4);
    this.look = new Uint8Array(this.size * 4); this.at = new Float32Array(this.size * 4); this.index = new Uint32Array(this.room);
    this.clear();
  }
  clear() { this.v = 0; this.i = 0; this.use('#ffffff'); return this; }
  /** Colour and kind of what follows. */
  use(hex, kind = 0) { this.color = linear(hex); this.kind = kind; return this; }

  vertex(x, y, z, nx, ny, nz, s = 0, o = 0, d0 = 999, d1 = 999) {
    if (this.v === this.size) {
      this.size *= 2;
      for (const [k, n] of [['position', 3], ['normal', 4], ['look', 4], ['at', 4]]) { const old = this[k]; this[k] = new old.constructor(this.size * n); this[k].set(old); }
    }
    const v = this.v++, p = 3 * v, q = 4 * v, { position: P, normal: N, look: L, at: A, color: c } = this;
    P[p] = x; P[p + 1] = y; P[p + 2] = z;
    N[q] = nx * 127; N[q + 1] = ny * 127; N[q + 2] = nz * 127;
    L[q] = c[0]; L[q + 1] = c[1]; L[q + 2] = c[2]; L[q + 3] = this.kind;
    A[q] = s; A[q + 1] = o; A[q + 2] = d0; A[q + 3] = d1;
    return v;
  }
  triangle(a, b, c) {
    if (this.i + 3 > this.room) { this.room *= 2; const old = this.index; this.index = new Uint32Array(this.room); this.index.set(old); }
    this.index[this.i++] = a; this.index[this.i++] = b; this.index[this.i++] = c;
  }
  quad(a, b, c, d) { this.triangle(a, b, c); this.triangle(a, c, d); }
  /** Flat polygon with corners [x, y, z] counter-clockwise. */
  face(...P) {
    const [a, b, c] = P, ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2];
    let x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
    const l = Math.hypot(x, y, z) || 1;
    x /= l; y /= l; z /= l;
    const first = this.v;
    for (const p of P) this.vertex(p[0], p[1], p[2], x, y, z, p[0] + p[2], p[1]);
    for (let i = 2; i < P.length; i++) this.triangle(first, first + i - 1, first + i);
  }

  /** A profile along frames, flat across each of its pieces. */
  sweep(F, profile, shift = 0) {
    for (let k = 0; k < profile.length - 1; k++) {
      const [o0, y0] = profile[k], [o1, y1] = profile[k + 1], l = Math.hypot(o1 - o0, y1 - y0) || 1, no = (y1 - y0) / l, ny = -(o1 - o0) / l;
      for (let i = 0; i < F.length; i++) {
        const f = F[i], a = o0 + shift, b = o1 + shift;
        const v = this.vertex(f.x - f.n * a, f.y + y0, f.z - f.c * a, -f.n * no, ny, -f.c * no, f.s, a, f.d0, f.d1);
        this.vertex(f.x - f.n * b, f.y + y1, f.z - f.c * b, -f.n * no, ny, -f.c * no, f.s, b, f.d0, f.d1);
        if (i) this.quad(v - 2, v - 1, v + 1, v);
      }
    }
  }
  /** Close the end of a sweep: a flat face over the profile, looking forwards (or backwards). */
  cap(f, profile, forwards, shift = 0) {
    const P = profile.map(([o, y]) => [f.x - f.n * (o + shift), f.y + y, f.z - f.c * (o + shift)]);
    this.face(...(forwards ? P : P.reverse()));
  }
  /** Round pipe along frames, o metres to the left and y up. */
  pipe(F, o, y, r, sides = 8, squash = 1) {
    const row = sides + 1;
    F.forEach((f, i) => {
      const a = F[Math.max(0, i - 1)], b = F[Math.min(F.length - 1, i + 1)], run = Math.hypot(b.x - a.x, b.z - a.z) || 1, rise = b.y - a.y, l = Math.hypot(run, rise), sp = rise / l, cp = run / l;
      for (let k = 0; k <= sides; k++) {
        const t = k / sides * 2 * Math.PI, u = Math.cos(t), v = Math.sin(t), nx = -f.n * u - f.c * sp * v, nz = -f.c * u + f.n * sp * v, ny = cp * v;
        const q = this.vertex(f.x - f.n * o + nx * r, f.y + y + ny * r * squash, f.z - f.c * o + nz * r, nx, ny, nz, f.s, o);
        if (i && k) this.quad(q - row - 1, q - row, q, q - 1);
      }
    });
  }
  /** Box standing at a frame: middle `along` ahead and `o` to the left, from y0 to y1, l long, w wide; `top`: scale of the upper face. */
  box(f, along, o, y0, y1, l, w, top = 1) {
    const p = (a, b, y) => { const u = along + a, v = o + b; return [f.x + f.c * u - f.n * v, f.y + y, f.z - f.n * u - f.c * v]; };
    const L = l / 2, W = w / 2, M = L * top, V = W * top;
    const a = p(-L, W, y0), b = p(-L, -W, y0), c = p(L, -W, y0), d = p(L, W, y0), A = p(-M, V, y1), B = p(-M, -V, y1), C = p(M, -V, y1), D = p(M, V, y1);
    this.face(A, B, C, D); this.face(d, c, b, a);
    this.face(a, b, B, A); this.face(c, d, D, C); this.face(b, c, C, B); this.face(d, a, A, D);
  }
  /** Square bar between two points [x, y, z]. */
  bar(a, b, w) {
    const x = b[0] - a[0], y = b[1] - a[1], z = b[2] - a[2], l = Math.hypot(x, y, z) || 1, up = Math.abs(y) / l > 0.95;
    // two directions across
    let ux = up ? 1 : -z, uz = up ? 0 : x;
    const m = Math.hypot(ux, uz) || 1;
    ux *= w / 2 / m; uz *= w / 2 / m;
    let vx = (y * uz) / l, vy = (z * ux - x * uz) / l, vz = (-y * ux) / l;
    const at = (p, i, j) => [p[0] + ux * i + vx * j, p[1] + vy * j, p[2] + uz * i + vz * j], C = [[1, 1], [-1, 1], [-1, -1], [1, -1]];
    for (let k = 0; k < 4; k++) { const [i, j] = C[k], [p, q] = C[(k + 1) % 4]; this.face(at(a, i, j), at(a, p, q), at(b, p, q), at(b, i, j)); }
    this.face(...C.map(([i, j]) => at(b, i, j))); this.face(...C.toReversed().map(([i, j]) => at(a, i, j)));
  }
  /** Upright round column. */
  column(x, y0, y1, z, r, sides = 10, top = r) {
    const row = sides + 1, ring = [];
    for (let k = 0; k <= sides; k++) {
      const t = k / sides * 2 * Math.PI, c = Math.cos(t), s = Math.sin(t), v = this.vertex(x + c * r, y0, z - s * r, c, 0, -s);
      this.vertex(x + c * top, y1, z - s * top, c, 0, -s);
      if (k) this.quad(v - 2, v, v + 1, v - 1);
      if (k) ring.push([x + c * top, y1, z - s * top]);
    }
    this.face(...ring);
  }

  /** Copy into the buffers of a geometry (made here the first time). */
  fill(geometry) {
    const set = (name, array, size, normalized) => {
      const old = geometry.attributes[name], n = this.v * size;
      if (old && old.array.length >= n) { old.array.set(array.subarray(0, n)); old.clearUpdateRanges(); old.addUpdateRange(0, n); old.needsUpdate = true; return; }
      if (old) geometry.dispose();
      geometry.setAttribute(name, new THREE.BufferAttribute(array.slice(0, Math.ceil(this.v * 1.3) * size), size, normalized));
    };
    set('position', this.position, 3, false); set('normal', this.normal, 4, true); set('look', this.look, 4, false); set('at', this.at, 4, false);
    const old = geometry.index;
    if (old && old.array.length >= this.i) { old.array.set(this.index.subarray(0, this.i)); old.clearUpdateRanges(); old.addUpdateRange(0, this.i); old.needsUpdate = true; }
    else geometry.setIndex(new THREE.BufferAttribute(this.index.slice(0, Math.ceil(this.i * 1.3)), 1));
    geometry.setDrawRange(0, this.i);
    geometry.boundingSphere ??= new THREE.Sphere(new THREE.Vector3(), 1e4);
    return geometry;
  }
}
