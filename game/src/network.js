// Everything drawn as a line: roads and rails, which are joined into graphs that vehicles follow, and conveyors, pipes, fences...
//
// A line of the world has control points [x, z, y] and, unless it simply follows the ground, `heights`: its height at even
// distances from start to end.  A Track is its smooth curve, sampled every metre or so.  Ends that meet another line of the
// same network join it: at a node, tracks are cut into edges.
//
//   network.plan(type, points, closed, lift)   the line that a stroke would become; `lift`: metres above the ground.  A line with
//                                              `straight` runs straight from point to point, with rounded corners (`bend`)
//   network.lay(line)                          cuttings and embankments for a line that was just added.  Inside world.edit()
//   network.tracks                             line id -> Track, with what depends on the land: spans, posts, gaps (see #dress)
//   network.graphs.road / .rail                { nodes, edges }, see #graph
//   network.levels                             level crossings
//   network.version                            counts up with every line that is added or removed
//
// Land never pokes through a road: world.guard, which every change of the land goes through, keeps it below.
import { SEA } from './world.js';
import { clamp, lerp, smooth, wrap } from './util.js';
import { topAt } from './footprint.js';

/** group: 'way' for vehicles, 'line' for the rest.  cut: shapes the land.  follow: always lies on the land as it is now.
 *  lanes: per direction.  turn: radius of the turning circle at a dead end.  corner: radius of the kerb at junctions.
 *  bend: radius of the corners of a line that is clicked from point to point.  pier: metres between supports.  wall: machines cannot pass.  tall: metres, for pointing at it. */
export const LINES = {
  road:     { name: 'Road', group: 'way', network: 'road', width: 8, shoulder: 1.2, grade: 0.09, turn: 10.5, bend: 18, corner: 5, lanes: 1, pier: 17, cut: true, ease: 14 },
  street:   { name: 'Wide road', group: 'way', network: 'road', width: 14.4, shoulder: 1.5, grade: 0.08, turn: 13, bend: 26, corner: 6, lanes: 2, pier: 20, cut: true, ease: 18 },
  haul:     { name: 'Haul road', group: 'way', network: 'road', width: 22, shoulder: 2.5, grade: 0.11, turn: 18, bend: 32, corner: 10, lanes: 1, pier: 16, cut: true, ease: 14 },
  rail:     { name: 'Railway', group: 'way', network: 'rail', width: 3.4, shoulder: 1.6, grade: 0.035, turn: 0, corner: 0, pier: 18, cut: true, ease: 36 },
  conveyor: { name: 'Conveyor', group: 'line', network: 'none', bend: 9, width: 2.8, grade: 0.29, pier: 12, ease: 5, tall: 1.5 },
  pipeline: { name: 'Pipeline', group: 'line', network: 'none', bend: 3, width: 2.6, grade: 0.9, pier: 6, follow: 1, wall: true, tall: 0.5 },
  power:    { name: 'Power line', group: 'line', network: 'none', width: 9, pier: 46, follow: 0, tall: 22 },
  fence:    { name: 'Chain-link fence', group: 'line', network: 'none', bend: 0, width: 0.3, pier: 3, follow: 0, wall: true, tall: 2.2 },
  hedge:    { name: 'Hedge', group: 'line', network: 'none', bend: 2, width: 1.4, pier: 0, follow: 0, wall: true, tall: 1.6 },
  wall:     { name: 'Concrete wall', group: 'line', network: 'none', bend: 0, width: 0.5, pier: 4, follow: 0, wall: true, tall: 2.6 },
  jetty:    { name: 'Jetty', group: 'line', network: 'none', bend: 5, width: 7, grade: 0.08, pier: 7, ease: 10, tall: 0 },
};
const STEP = 1.5;                     // metres between samples
const SELF = 20;                      // a line meets itself only this far on
export const DECK = 1.6;              // a line this far above the ground is a bridge
export const UNDER = 5.4;             // a truck passes under a line this high
const STEEP = 0.2;                    // of a haul road that has to get down into a pit
const BED = 2.9;                      // the land is level this far beyond the edge of a road: a cell and its diagonal
const FILL = 2.2;                     // highest embankment; above it the bank falls back to the ground, under a bridge
const DROP = 0.15;                    // the land lies this far under the surface of a road; ballast is deeper
export const drop = (type) => (type.network === 'rail' ? 0.5 : DROP);

export class Track {
  constructor(line) {
    this.line = line;
    this.type = LINES[line.type];
    this.closed = !!line.closed;
    const points = line.points.map(([x, z, y = 0]) => [x, z, y]), P = line.straight && this.type.bend !== undefined ? legs(points, this.closed, this.type.bend) : curve(points, this.closed);
    if (this.type.corner) relax(P, this.closed, this.type.width / 2 + 4);
    this.x = Float32Array.from(P, (p) => p[0]);
    this.z = Float32Array.from(P, (p) => p[1]);
    this.y = Float32Array.from(P, (p) => p[2]);
    const n = this.n = P.length;
    this.s = new Float32Array(n);
    this.step = 0.1;                  // the longest piece
    for (let i = 1; i < n; i++) {
      const d = Math.hypot(this.x[i] - this.x[i - 1], this.z[i] - this.z[i - 1]);
      this.s[i] = this.s[i - 1] + d;
      this.step = Math.max(this.step, d);
    }
    this.length = this.s[n - 1];
    if (line.heights) this.raise(line.heights);
    this.box = [Infinity, Infinity, -Infinity, -Infinity];
    for (let i = 0; i < n; i++) {
      this.box[0] = Math.min(this.box[0], this.x[i]); this.box[1] = Math.min(this.box[1], this.z[i]);
      this.box[2] = Math.max(this.box[2], this.x[i]); this.box[3] = Math.max(this.box[3], this.z[i]);
    }
    this.spans = []; this.posts = []; this.gaps = [];
  }
  /** Heights at even distances. */
  raise(heights) {
    const m = heights.length - 1;
    for (let i = 0; i < this.n; i++) {
      const u = this.s[i] / (this.length || 1) * m, k = Math.min(m - 1, Math.floor(u));
      this.y[i] = lerp(heights[k], heights[k + 1], u - k);
    }
  }

  /** Point at distance s: { x, y, z, h (heading towards larger s) }. */
  at(s, out = {}) {
    if (this.closed) s = ((s % this.length) + this.length) % this.length;
    s = clamp(s, 0, this.length);
    let a = 0, b = this.n - 1;
    while (b - a > 1) { const c = (a + b) >> 1; if (this.s[c] <= s) a = c; else b = c; }
    const t = (s - this.s[a]) / (this.s[b] - this.s[a] || 1);
    out.x = lerp(this.x[a], this.x[b], t); out.y = lerp(this.y[a], this.y[b], t); out.z = lerp(this.z[a], this.z[b], t);
    const h0 = this.heading(a), h1 = this.heading(b);
    out.h = h0 + wrap(h1 - h0) * t;
    return out;
  }
  heading(i) {
    const n = this.n;
    let a = i - 1, b = i + 1;
    if (this.closed) { if (a < 0) a = n - 2; if (b > n - 1) b = 1; }
    a = Math.max(a, 0); b = Math.min(b, n - 1);
    return Math.atan2(-(this.z[b] - this.z[a]), this.x[b] - this.x[a]);
  }
  /** Where the control point i lies on the curve, which cuts the corners of straight lines: [x, z, y]. */
  spot(i) {
    const { line: { points, straight } } = this, [x, z, y] = points[i];
    if (!straight) return [x, z, y];
    const p = this.at(this.nearest(x, z).s);
    return [p.x, p.z, p.y];
  }
  /** Is x, z in the bounding box, give or take `margin`? */
  around(x, z, margin) { const b = this.box; return x > b[0] - margin && z > b[1] - margin && x < b[2] + margin && z < b[3] + margin; }
  /** Metres between two places, along the track. */
  apart(a, b) { const d = Math.abs(a - b); return this.closed ? Math.min(d, this.length - d) : d; }
  /** Nearest place: { s, d (metres away) }.  `not`: leave out what is close to this distance along the track. */
  nearest(x, z, not = null) {
    let best = Infinity, s = 0;
    for (let i = 0; i < this.n - 1;) {
      if (not !== null && this.apart(this.s[i], not) < SELF) { i++; continue; }
      const ax = this.x[i], az = this.z[i], away = Math.hypot(x - ax, z - az);
      if (away - this.step > best) { i += Math.max(1, Math.floor((away - best) / this.step)); continue; }      // too far to matter
      const bx = this.x[i + 1] - ax, bz = this.z[i + 1] - az;
      const t = clamp(((x - ax) * bx + (z - az) * bz) / (bx * bx + bz * bz || 1), 0, 1), d = Math.hypot(ax + bx * t - x, az + bz * t - z);
      if (d < best) { best = d; s = lerp(this.s[i], this.s[i + 1], t); }
      i++;
    }
    return { s, d: best };
  }
}

/** Centripetal Catmull-Rom through the points, resampled at STEP. */
function curve(points, closed) {
  const n = points.length;
  if (n < 2) return [points[0], points[0]];
  const get = (i) => closed ? points[(i + n) % n] : i < 0 ? mirror(points[0], points[1]) : i >= n ? mirror(points[n - 1], points[n - 2]) : points[i];
  const raw = [];
  for (let i = 0; i < (closed ? n : n - 1); i++) {
    const p = [get(i - 1), get(i), get(i + 1), get(i + 2)];
    const k = [0];
    for (let j = 0; j < 3; j++) k.push(k[j] + Math.sqrt(Math.max(0.01, Math.hypot(p[j + 1][0] - p[j][0], p[j + 1][1] - p[j][1]))));
    const steps = Math.max(2, Math.ceil(Math.hypot(p[2][0] - p[1][0], p[2][1] - p[1][1]) / STEP));
    for (let j = 0; j < steps; j++) {
      const t = lerp(k[1], k[2], j / steps), mix = (a, b, ta, tb) => a.map((v, c) => ((tb - t) * v + (t - ta) * b[c]) / (tb - ta));
      const a1 = mix(p[0], p[1], k[0], k[1]), a2 = mix(p[1], p[2], k[1], k[2]), a3 = mix(p[2], p[3], k[2], k[3]);
      raw.push(mix(mix(a1, a2, k[0], k[2]), mix(a2, a3, k[1], k[3]), k[1], k[2]));
    }
  }
  raw.push(closed ? raw[0].slice() : points[n - 1].slice());
  return raw;
}
/** Straight from point to point, with arcs of the radius `bend` for corners; slight bends are drawn out as long as there is room. */
function legs(P, closed, bend) {
  const n = P.length, out = [];
  if (n < 2) return [P[0], P[0]];
  const add = (x, z, y) => {
    const [a, b, c] = out.at(-1) ?? [x, z, y], d = Math.hypot(x - a, z - b), k = Math.ceil(d / STEP);
    if (!out.length) return void out.push([x, z, y]);
    if (d > 0.01) for (let i = 1; i <= k; i++) out.push([lerp(a, x, i / k), lerp(b, z, i / k), lerp(c, y, i / k)]);
  };
  for (let i = 0; i < n; i++) {
    const p = P[i], a = P[(i + n - 1) % n], b = P[(i + 1) % n], [x, z, y] = p;
    if (!closed && (i === 0 || i === n - 1)) { add(...p); continue; }
    const l = Math.hypot(x - a[0], z - a[1]) || 1, m = Math.hypot(b[0] - x, b[1] - z) || 1, ux = (x - a[0]) / l, uz = (z - a[1]) / l, vx = (b[0] - x) / m, vz = (b[1] - z) / m;
    const turn = Math.acos(clamp(ux * vx + uz * vz, -1, 1));
    if (!bend || turn < 0.01 || turn > 3) { add(...p); continue; }
    const room = Math.min(l * (closed || i > 1 ? 0.5 : 0.9), m * (closed || i < n - 2 ? 0.5 : 0.9)), t = Math.min(room, lerp(bend * 3, bend * Math.tan(turn / 2), smooth(0.35, 0.9, turn))), r = t / Math.tan(turn / 2);
    const nx = (vx - ux * Math.cos(turn)) / Math.sin(turn), nz = (vz - uz * Math.cos(turn)) / Math.sin(turn), k = Math.max(3, Math.ceil(r * turn / STEP));
    for (let j = 0; j <= k; j++) { const f = turn * j / k; add(x - ux * t + r * (ux * Math.sin(f) + nx * (1 - Math.cos(f))), z - uz * t + r * (uz * Math.sin(f) + nz * (1 - Math.cos(f))), y); }
  }
  if (closed) add(...out[0]);
  return out;
}
const mirror = (a, b) => a.map((v, i) => 2 * v - b[i]);

/** Rounds the corners that are tighter than `radius`, in place: every sample there moves towards its neighbours. */
function relax(P, closed, radius) {
  const n = P.length - 1, at = (i) => (closed ? P[(i + n) % n] : P[clamp(i, 0, n)]), first = closed ? 0 : 1;
  for (let pass = 0; pass < 150; pass++) {
    const tight = new Set();
    for (let i = first; i < n; i++) {
      const [ax, az] = at(i - 2), [bx, bz] = P[i], [cx, cz] = at(i + 2), ux = bx - ax, uz = bz - az, vx = cx - bx, vz = cz - bz;
      if (Math.abs(Math.atan2(ux * vz - uz * vx, ux * vx + uz * vz)) * radius * 2 > Math.hypot(ux, uz) + Math.hypot(vx, vz)) for (let k = i - 3; k <= i + 3; k++) tight.add(closed ? (k + n) % n : k);
    }
    if (!tight.size) break;
    const moved = [...tight].filter((i) => i >= first && i < n).map((i) => [i, at(i - 1).map((v, c) => (v + 2 * P[i][c] + at(i + 1)[c]) / 4)]);
    for (const [i, p] of moved) P[i] = p;
  }
  if (closed) P[n] = P[0].slice();
}

/** Calls fn(sA, sB, x, z) wherever two tracks cross on the map, or one crosses itself. */
function cross(A, B, fn) {
  if (A.box[0] > B.box[2] || B.box[0] > A.box[2] || A.box[1] > B.box[3] || B.box[1] > A.box[3]) return;
  const reach = A.step + B.step;
  for (let i = 0; i < A.n - 1; i++) for (let j = A === B ? i + 2 : 0; j < B.n - 1;) {
    const dx = B.x[j] - A.x[i], dz = B.z[j] - A.z[i], away = Math.hypot(dx, dz);
    if (away > reach) { j += Math.max(1, Math.floor((away - reach) / B.step)); continue; }
    const ax = A.x[i + 1] - A.x[i], az = A.z[i + 1] - A.z[i], bx = B.x[j + 1] - B.x[j], bz = B.z[j + 1] - B.z[j], det = ax * bz - az * bx;
    const t = (dx * bz - dz * bx) / det, u = (dx * az - dz * ax) / det;
    if (Math.abs(det) > 1e-6 && t >= 0 && t < 1 && u >= 0 && u < 1 && (A !== B || A.apart(A.s[i], A.s[j]) > SELF)) fn(lerp(A.s[i], A.s[i + 1], t), lerp(B.s[j], B.s[j + 1], u), A.x[i] + ax * t, A.z[i] + az * t);
    j++;
  }
}

const GRID = 8, key = (x, z) => Math.floor(x / GRID) * 4096 + Math.floor(z / GRID);
const JOIN = { road: 5, rail: 2.5 };  // ends this close to another line are joined to it

export class Network {
  constructor(game) {
    this.game = game;
    this.tracks = new Map();          // line id -> Track
    this.graphs = { road: { nodes: [], edges: [] }, rail: { nodes: [], edges: [] } };
    this.levels = [];
    this.version = 0;
    const { world } = game;
    const rebuild = () => { this.#build(); game.traffic?.prune(this.graphs.road.nodes); game.emit('network'); };
    for (const e of ['line', 'unline', 'load']) world.on(e, rebuild);
    world.on('land', ({ heights }) => { if (heights) this.stale = true; });
    world.guard = (x, z, h) => this.#guard(x, z, h);
    let look = false;
    game.on('statics', () => { look = true; });
    game.on('frame', () => { if (look) { look = false; this.#berths(); } });
    this.#build();
  }

  #build() {
    this.version++;
    const old = this.tracks;
    this.tracks = new Map();
    for (const line of this.game.world.lines.values()) if (LINES[line.type]) this.tracks.set(line.id, old.get(line.id)?.line === line ? old.get(line.id) : new Track(line));
    this.ways = [...this.tracks.values()].filter((t) => t.type.group === 'way');
    for (const kind of ['road', 'rail']) this.graphs[kind] = this.#graph(this.ways.filter((t) => t.type.network === kind), kind);
    this.levels = [];
    for (const rail of this.ways) if (rail.type.network === 'rail') for (const road of this.ways) {
      if (road.type.network === 'road') cross(rail, road, (sr, s, x, z) => {
        const a = rail.at(sr), b = road.at(s);
        if (Math.abs(a.y - b.y) < 1.2) this.levels.push({ x, z, y: b.y, rail, sr, hr: a.h, road, s, h: b.h });
      });
    }
    this.#index();
    this.stale = true;
  }

  // -------------------------------------------------------------- the graph
  /** nodes: { x, y, z, width, edges: [{ edge, end: 0 | 1 }] };
   *  edges: { track, s0, s1, nodes: [a, b] or null on a plain loop, trims: [a, b] }.
   *  Between trims[0] and trims[1] from its ends an edge is plain road; the rest belongs to the junction or turning circle. */
  #graph(tracks, kind) {
    const nodes = [], cuts = new Map(tracks.map((t) => [t, []]));                   // track -> [{ s, node }]
    const node = (x, y, z, reach) => {
      let best = null, d = reach;
      for (const q of nodes) { const e = Math.hypot(q.x - x, q.z - z); if (e <= d && Math.abs(q.y - y) < 4) { best = q; d = e; } }
      if (!best) nodes.push(best = { x, y, z, edges: [] });
      return best;
    };
    const near = JOIN[kind], known = (t, s, q) => cuts.get(t).some((c) => c.node === q && t.apart(c.s, s) < SELF);
    for (const t of tracks) {
      if (t.closed) continue;
      for (const s of [0, t.length]) {
        const p = t.at(s), q = node(p.x, p.y, p.z, near);
        cuts.get(t).push({ s, node: q });
      }
    }
    for (const q of [...nodes]) for (const t of tracks) {                             // an end in the middle of another line
      if (!t.around(q.x, q.z, near)) continue;
      const own = kind === 'road' && cuts.get(t).find((c) => c.node === q), { s, d } = t.nearest(q.x, q.z, own ? own.s : null);
      if (d > near || Math.abs(t.at(s).y - q.y) > 4 || known(t, s, q)) continue;
      cuts.get(t).push({ s, node: q });
    }
    if (kind === 'road') for (let a = 0; a < tracks.length; a++) for (let b = a; b < tracks.length; b++) {      // crossroads, also of a road with itself
      cross(tracks[a], tracks[b], (sa, sb, x, z) => {
        const ya = tracks[a].at(sa).y;
        if (Math.abs(ya - tracks[b].at(sb).y) > 1.5) return;
        const q = node(x, ya, z, 6), add = (T, s) => { if (!known(T, s, q)) cuts.get(T).push({ s, node: q }); };
        add(tracks[a], sa); add(tracks[b], sb);
      });
    }
    const edges = [];
    for (const [t, list] of cuts) {
      list.sort((a, b) => a.s - b.s);
      if (!list.length) { edges.push({ track: t, s0: 0, s1: t.length, nodes: null, trims: [0, 0] }); continue; }
      const add = (a, b, s1) => {
        if (s1 - a.s < 0.5) return;
        const edge = { track: t, s0: a.s, s1, nodes: [a.node, b.node], trims: [0, 0] };
        edges.push(edge);
        a.node.edges.push({ edge, end: 0 });
        b.node.edges.push({ edge, end: 1 });
      };
      for (let i = 1; i < list.length; i++) add(list[i - 1], list[i], list[i].s);
      if (t.closed) add(list.at(-1), list[0], t.length + list[0].s);
    }
    if (kind === 'road') for (const q of nodes) {                                    // a stub that sticks out of a junction: no room to turn
      const [leg] = q.edges;
      if (q.edges.length !== 1 || leg.edge.nodes[1 - leg.end].edges.length < 3) continue;
      const { edge } = leg, other = edge.nodes[1 - leg.end];
      if (edge.s1 - edge.s0 > edge.track.type.turn + Math.max(...other.edges.map((e) => e.edge.track.type.width)) / 2) continue;
      edges.splice(edges.indexOf(edge), 1);
      q.edges = [];
      other.edges = other.edges.filter((e) => e.edge !== edge);
    }
    for (const q of nodes) {
      q.tracks = new Set(q.edges.map((e) => e.edge.track));
      q.width = Math.max(0, ...q.edges.map((e) => e.edge.track.type.width));
      if (kind === 'road' && q.edges.length) this.#trim(q);
    }
    let part = 0;
    for (const first of edges) {                                                     // which of them hang together
      if (first.part) continue;
      first.part = ++part;
      const todo = [first];                                                          // grows while it is walked through
      for (const e of todo) for (const q of e.nodes ?? []) for (const { edge } of q.edges) if (!edge.part) { edge.part = part; todo.push(edge); }
    }
    return { nodes: nodes.filter((q) => q.edges.length), edges };
  }
  /** Number of the road network that a track belongs to; 0: not a road, or gone. */
  part(track) { return this.graphs.road.edges.find((e) => e.track === track)?.part ?? 0; }

  /** How much of each road the junction at a node takes: enough for round kerbs between neighbouring roads. */
  #trim(q) {
    const legs = q.edges;
    for (const leg of legs) {
      const { edge, end } = leg, L = edge.s1 - edge.s0, d = Math.min(12, L * 0.45), p = edge.track.at(end ? edge.s1 - d : edge.s0 + d);
      const o = edge.track.at(end ? edge.s1 : edge.s0);
      leg.angle = Math.atan2(-(p.z - o.z), p.x - o.x);
      const dead = legs.length === 1, other = edge.nodes[1 - end].edges.length === 1, circle = Math.min(L * 0.6, edge.track.type.turn * 0.7 + 8);
      leg.most = Math.min(dead === other ? L * 0.46 : dead ? circle : (L - circle) * 0.95, 40);           // a turning circle needs its room
      leg.trim = 1;
    }
    legs.sort((a, b) => a.angle - b.angle);
    if (legs.length === 1) {
      const [{ edge, most }] = legs;
      legs[0].trim = Math.min(most, edge.track.type.turn * 0.7 + 8);
    } else if (legs.length === 2) {
      const [a, b] = legs, bend = Math.abs(wrap(a.angle - b.angle + Math.PI)), w = q.width / 2 + 7;
      a.trim = b.trim = 1.5 + w * Math.tan(Math.min(bend, 2.3) / 2) + Math.abs(a.edge.track.type.width - b.edge.track.type.width) * 0.6;
    } else legs.forEach((a, i) => {
      const b = legs[(i + 1) % legs.length], wide = (l) => l.edge.track.type.width / 2, u = wide(a), v = wide(b);
      const angle = (b.angle - a.angle + 2 * Math.PI) % (2 * Math.PI);
      if (angle > 2.97) return;
      const t = Math.max(angle, 0.2), r = Math.min(a.edge.track.type.corner, b.edge.track.type.corner), round = Math.min(r / Math.tan(t / 2), 2 * r);
      a.trim = Math.max(a.trim, (v + u * Math.cos(t)) / Math.sin(t) + round);
      b.trim = Math.max(b.trim, (u + v * Math.cos(t)) / Math.sin(t) + round);
    });
    for (const leg of legs) leg.edge.trims[leg.end] = leg.trim = Math.min(leg.trim, leg.most);
    q.reach = legs.length === 1 ? legs[0].edge.track.type.turn : Math.max(0, ...legs.map((l) => l.trim));
  }

  // -------------------------------------------------------------- finding things
  /** Pieces of ways by grid cell, for the questions that are asked all the time. */
  #index() {
    this.cells = new Map();
    this.rounds = new Map();
    const put = (map, x0, z0, x1, z1, ...values) => {
      for (let i = Math.floor(x0 / GRID); i <= Math.floor(x1 / GRID); i++) for (let j = Math.floor(z0 / GRID); j <= Math.floor(z1 / GRID); j++) {
        const k = i * 4096 + j;
        let list = map.get(k);
        if (!list) map.set(k, list = []);
        list.push(...values);
      }
    };
    for (const t of this.tracks.values()) {
      if (t.type.group !== 'way' && t.line.type !== 'jetty') continue;
      const r = t.type.width / 2 + BED + 4;
      for (let i = 0; i < t.n - 1; i++) {
        put(this.cells, Math.min(t.x[i], t.x[i + 1]) - r, Math.min(t.z[i], t.z[i + 1]) - r, Math.max(t.x[i], t.x[i + 1]) + r, Math.max(t.z[i], t.z[i + 1]) + r, t, i);
      }
    }
    for (const q of this.graphs.road.nodes) {
      const r = q.reach + BED;
      if (q.edges.length !== 2) put(this.rounds, q.x - r, q.z - r, q.x + r, q.z + r, q);
    }
  }
  /** Calls fn(track, d, y, i: number of the sample) with the nearest place of every way close to x, z. */
  #close(x, z, fn) {
    const list = this.cells.get(key(x, z));
    if (!list) return;
    for (let k = 0; k < list.length;) {
      const t = list[k];
      let best = Infinity, y = 0, at = 0;
      for (; list[k] === t; k += 2) {
        const i = list[k + 1], ax = t.x[i], az = t.z[i], bx = t.x[i + 1] - ax, bz = t.z[i + 1] - az;
        const u = clamp(((x - ax) * bx + (z - az) * bz) / (bx * bx + bz * bz || 1), 0, 1), dx = ax + bx * u - x, dz = az + bz * u - z, d = dx * dx + dz * dz;
        if (d < best) { best = d; at = i; y = t.y[i] + (t.y[i + 1] - t.y[i]) * u; }
      }
      fn(t, Math.sqrt(best), y, at);
    }
  }

  /** Height of a road, rail or bridge deck at x, z, or null.  `near`: only if it is within 3 m of this height; and then what
   *  hangs over the edge of a bridge, such as the rear of a trailer in a bend, still counts as on it. */
  deckAt(x, z, near = null) {
    let best = null, over = null;
    const take = (y) => { if ((near === null || Math.abs(y - near) <= 3) && (best === null || y > best)) best = y; };
    const { world } = this.game;
    this.#close(x, z, (t, d, y, i) => {
      if (d <= t.type.width / 2 + 0.3) take(y);
      else if (near !== null && d < t.type.width / 2 + 5 && Math.abs(y - near) < 2 && t.y[i] - world.height(t.x[i], t.z[i]) > DECK) over = y;
    });
    for (const q of this.rounds.get(key(x, z)) ?? []) {
      if (Math.hypot(q.x - x, q.z - z) >= q.reach) { if (near !== null && Math.abs(q.y - near) < 2 && q.y - world.height(q.x, q.z) > DECK) over = q.y; continue; }
      if (q.edges.length === 1) { if (best === null) take(q.y); continue; }
      const y = this.surface(q, x, z);
      if (best === null) take(y); else if (Math.abs(best - y) < 1.5) best = y;
    }
    return best ?? (over !== null && world.height(x, z) < over - 1.5 ? over : null);
  }
  /** Is this the surface of a road, junction or turning circle?  Exact; nav.kind only knows squares of 2 m. */
  onRoad(x, z, margin = 0) {
    let hit = false;
    this.#close(x, z, (t, d) => { if (t.type.network === 'road' && d < t.type.width / 2 + margin) hit = true; });
    return hit || (this.rounds.get(key(x, z)) ?? []).some((q) => Math.hypot(q.x - x, q.z - z) < q.reach + margin);
  }
  /** Height of the surface of a junction: that of its roads, the nearer the road the more. */
  surface(q, x, z) {
    let sum = 0, weight = 0;
    this.#close(x, z, (t, d, y) => { if (q.tracks.has(t)) { const w = 1 / (d * d + 0.5); sum += w * y; weight += w; } });
    return weight ? sum / weight : q.y;
  }
  /** Does a turning circle, a railway or a road, other than those in `own`, have its surface here?  Then there is no kerb. */
  covered(x, z, y, own, node = null) {
    for (const q of this.rounds.get(key(x, z)) ?? []) if (q !== node && q.edges.length === 1 && Math.abs(q.y - y) < 0.8 && Math.hypot(q.x - x, q.z - z) < q.reach - 0.2) return true;
    let hit = false;
    this.#close(x, z, (t, d, yt) => { if (t.line.type !== 'jetty' && !own.has(t) && d < t.type.width / 2 - (t.type.network === 'rail' ? 0 : 0.3) && Math.abs(yt - y) < 0.8) hit = true; });
    return hit;
  }

  /** The land at x, z may not be higher than this. */
  #guard(x, z, h) {
    let round = false;
    for (const q of this.rounds.get(key(x, z)) ?? []) {
      const d = Math.hypot(q.x - x, q.z - z) - BED;
      if (d > q.reach) continue;
      if (q.edges.length === 1) h = Math.min(h, q.y - DROP);
      else { round = true; h = Math.min(h, this.surface(q, x, z) - 2 * DROP); }                       // its mesh is coarser
    }
    this.#close(x, z, (t, d, y) => { if (t.type.cut && d < t.type.width / 2 + BED + (round ? 3 : 0)) h = Math.min(h, y - drop(t.type)); });
    return h;
  }

  /** Metres from the middle of a level crossing to the barrier for traffic that comes along the road in direction `way` (1 or -1):
   *  as near as the whole barrier is clear of all rails. */
  halt({ road, s, x, z, y }, way) {
    const side = this.game.settings.driveLeft ? 1 : -1, wide = road.type.width / 2 + 0.75, p = {}, rails = this.ways.filter((t) => t.type.network === 'rail' && t.around(x, z, 40));
    for (let gap = 5.6; gap < 26; gap += 0.8) {
      road.at(s - way * gap, p);
      const clear = [0, 0.5, 1].every((k) => { const o = way * side * wide * k, px = p.x - Math.sin(p.h) * o, pz = p.z - Math.cos(p.h) * o; return rails.every((t) => { const q = t.nearest(px, pz); return q.d > 3.2 || Math.abs(t.at(q.s).y - y) > 3; }); });
      if (clear) return gap;
    }
    return 5.6;
  }

  /** Nearest road or rail within `reach`: { track, s, d }.  `without`: id of a line to leave out.  `only`: which tracks. */
  nearest(x, z, kind, reach = Infinity, without = null, only = null) {
    let best = null;
    for (const track of this.tracks.values()) {
      const most = best?.d ?? reach;
      if (track.type.network !== kind || track.line.id === without || !track.around(x, z, most) || (only && !only(track))) continue;
      const q = track.nearest(x, z);
      if (q.d < most) best = { track, ...q };
    }
    return best;
  }

  /** Where a ray meets a deck that is clear of the land: distance along the ray, or Infinity. */
  raycast({ origin: o, direction: v }) {
    let best = Infinity;
    for (const t of this.tracks.values()) for (const { a, b } of t.spans) for (let i = a; i < b; i++) {
      const k = (t.y[i] - o.y) / v.y, x = o.x + v.x * k - t.x[i], z = o.z + v.z * k - t.z[i];
      const bx = t.x[i + 1] - t.x[i], bz = t.z[i + 1] - t.z[i], l = Math.hypot(bx, bz) || 1, along = (x * bx + z * bz) / l;
      if (k > 0 && k < best && along > -0.2 && along < l + 0.2 && Math.abs(x * bz - z * bx) / l < t.type.width / 2) best = k;
    }
    return best;
  }

  /** The line nearest to a ray, within `slack` metres of its surface: { track, s } or null. */
  pick({ origin: o, direction: v }, slack = 1) {
    let best = null, least = slack;
    for (const track of this.tracks.values()) {
      const { tall = 0, width } = track.type, half = Math.min(width / 2, tall > 10 ? 2 : 99);
      for (let i = 0; i < track.n; i++) for (const up of tall > 10 ? POLE : tall ? HALF : FLAT) {
        const x = track.x[i] - o.x, y = track.y[i] + tall * up - o.y, z = track.z[i] - o.z, k = x * v.x + y * v.y + z * v.z;
        const d = Math.hypot(x - v.x * k, y - v.y * k, z - v.z * k) - half;
        if (d < least) { least = Math.max(d, -half * 0.5) - 1e-4; best = { track, s: track.s[i] }; }
      }
    }
    return best;
  }

  /** For nav.js: fn(x, z, open, road, wall, haul, y) about every metre over all lines.  wall: 1 = blocks machines, 2 = boats.  haul: a haul road.
   *  y: height of the surface, Infinity on a bridge. */
  eachCell(fn) {
    this.refresh();
    const { world } = this.game, p = {};
    const strip = (t, s0, s1, half, each) => {
      for (let s = s0; s <= s1; s += 1) {
        t.at(s, p);
        const nx = Math.sin(p.h), nz = Math.cos(p.h);
        for (let o = -half; o <= half; o += 1) each(p.x + nx * o, p.z + nz * o, o);
      }
    };
    for (const q of this.graphs.road.nodes) {
      if (q.edges.length !== 1) continue;
      for (let i = -q.reach; i <= q.reach; i++) for (let j = -q.reach; j <= q.reach; j++) if (Math.hypot(i, j) < q.reach) fn(q.x + i, q.z + j, true, true, 0, q.edges[0].edge.track.line.type === 'haul', q.y);
    }
    for (const t of this.tracks.values()) {
      const { type } = t, road = type.network === 'road', jetty = t.line.type === 'jetty';
      if (type.group === 'way' || jetty) strip(t, 0, t.length, type.width / 2, (x, z) => fn(x, z, road || jetty || p.y - world.height(p.x, p.z) < DECK, road, 0, t.line.type === 'haul', p.y));
    }
    for (const t of this.tracks.values()) {
      const { type } = t, half = type.width / 2, deck = type.network === 'road' || t.line.type === 'jetty';
      for (const { s0, s1, piers } of t.spans) {
        strip(t, s0, s1, half, (x, z, o) => {
          const low = p.y - SEA < 6;
          fn(x, z, false, false, (deck ? Math.abs(o) > half - 1 : p.y - world.height(x, z) < UNDER) ? low ? 3 : 1 : low ? 2 : 0, false, Infinity);
        });
        for (const s of piers) { t.at(s, p); fn(p.x, p.z, false, false, deck ? 2 : 3); }
      }
      if (type.wall) strip(t, 0, t.length, half, (x, z) => {
        const s = t.nearest(p.x, p.z).s;
        if (!t.gaps.some(([a, b]) => s > a && s < b) && p.y - world.height(p.x, p.z) < UNDER) fn(x, z, false, false, p.y > SEA - 1 ? 3 : 1);
      });
      if (!type.wall && type.group === 'line' && !deck) for (const s of t.posts) {
        t.at(s, p);
        for (const o of t.line.type === 'power' ? [-1.5, 0, 1.5] : [-1, 1]) fn(p.x + Math.sin(p.h) * o, p.z + Math.cos(p.h) * o, false, false, 3);
      }
    }
  }

  // -------------------------------------------------------------- what depends on the land
  /** Bring spans, posts and the lines that follow the ground up to date.  Cheap if nothing changed. */
  refresh() {
    if (!this.stale) return;
    this.stale = false;
    for (const t of this.tracks.values()) this.dress(t);
  }

  /** t.spans: bridges, [{ a, b (samples), s0, s1, piers: [s, ...] }];  t.posts: distances of poles, trestles, pipe rests;
   *  t.gaps: [[s0, s1], ...] where a road goes through a fence. */
  dress(t) {
    const { world } = this.game, { type } = t, jetty = t.line.type === 'jetty';
    t.spans = []; t.posts = []; t.gaps = [];
    if (type.follow !== undefined) this.#follow(t);
    if (type.group === 'way' || jetty) {
      const clear = jetty ? 0.7 : DECK, over = (i) => t.y[i] - world.height(t.x[i], t.z[i]) > clear;
      let from = -1, last = -9;
      const close = () => {
        if (from >= 0 && last - from > 2) {
          const s0 = t.s[from], s1 = t.s[last], n = Math.ceil((s1 - s0) / type.pier - 0.35);
          t.spans.push({ a: from, b: last, s0, s1, piers: this.#stand(t, Array.from({ length: Math.max(0, n - 1) }, (_, i) => lerp(s0, s1, (i + 1) / n))) });
        }
        from = -1;
      };
      for (let i = 0; i < t.n; i++) {
        if (over(i)) { if (from < 0) from = i; last = i; } else if (from >= 0 && t.s[i] - t.s[last] > 4) close();
      }
      close();
    } else if (t.line.type === 'power' || t.line.type === 'conveyor' || t.line.type === 'pipeline') {
      const n = Math.max(1, Math.round(t.length / type.pier)), inset = t.line.type === 'conveyor' ? Math.min(3, t.length / 4) : 0;
      t.posts = this.#stand(t, Array.from({ length: t.closed ? n : n + 1 }, (_, i) => lerp(inset, t.length - inset, i / n)));
    }
    if (type.wall && t.line.type !== 'pipeline') {
      let from = null;
      const way = (s) => {
        const p = t.at(s);
        let hit = false;
        this.#close(p.x, p.z, (u, d, y) => { if (u !== t && u.type.group === 'way' && d < u.type.width / 2 + 0.9 && Math.abs(y - p.y) < 3) hit = true; });
        for (const q of this.rounds.get(key(p.x, p.z)) ?? []) if (q.edges.length === 1 && Math.hypot(q.x - p.x, q.z - p.z) < q.reach + 0.6 && Math.abs(q.y - p.y) < 3) hit = true;
        return hit;
      };
      for (let s = 0; s <= t.length; s += 0.5) {
        const hit = way(s);
        if (hit && from === null) from = s;
        if (!hit && from !== null) { t.gaps.push([from, s]); from = null; }
      }
      if (from !== null) t.gaps.push([from, t.length]);
    }
    return t;
  }

  /** Height of things that lie on the land.  Pipes climb over roads. */
  #follow(t) {
    const { world } = this.game, base = t.type.follow, pipe = t.line.type === 'pipeline', H = new Float32Array(t.n);
    for (let i = 0; i < t.n; i++) {
      let y = Math.max(world.height(t.x[i], t.z[i]), world.waterAt(t.x[i], t.z[i]) + (pipe ? 0.6 : -0.4));
      if (pipe) for (const [dx, dz] of AROUND) y = Math.max(y, world.height(t.x[i] + dx, t.z[i] + dz));
      if (!pipe) this.#close(t.x[i], t.z[i], (u, d, yu) => { if (u !== t && d < u.type.width / 2 && Math.abs(yu - y) < 1) y = Math.max(y, yu); });
      y += base;
      if (pipe) this.#close(t.x[i], t.z[i], (u, d, yu) => { if (d < u.type.width / 2 + 1.5 && yu - y < 2) y = Math.max(y, yu + UNDER + 0.6); });
      H[i] = y;
    }
    if (pipe) for (let pass = t.closed ? 2 : 1; pass--;) {
      if (t.closed) H[0] = H[t.n - 1] = Math.max(H[0], H[t.n - 1]);
      for (let i = 1; i < t.n; i++) H[i] = Math.max(H[i], H[i - 1] - (t.s[i] - t.s[i - 1]) * t.type.grade);
      for (let i = t.n - 2; i >= 0; i--) H[i] = Math.max(H[i], H[i + 1] - (t.s[i + 1] - t.s[i]) * t.type.grade);
    }
    t.y.set(H);
  }

  /** Vessels that lie still under a belt, pipe or wire: no support may stand in them.  When they come or go the supports are set out again. */
  #berths() {
    const { game } = this, lines = [...this.tracks.values()].filter((t) => STANDS.has(t.line.type));
    const under = lines.length ? [...game.actors.values()].filter((a) => a.entry.on === 'water' && !a.held && !a.ashore && !a.brain?.roams && lines.some((t) => t.around(a.x, a.z, a.model.size.length() / 2 + 6))) : [];
    const now = under.map((a) => [a.obj.id, a.x.toFixed(1), a.z.toFixed(1), a.h.toFixed(2)].join()).join(';');
    if (now === (this.berthed ?? '')) return;
    this.berthed = now;
    this.vessels = under;
    this.stale = game.nav.dirty = true;
    game.emit('supports');
  }

  /** Move supports along the line until they stand clear of what passes below; leave out those that cannot. */
  #stand(t, places) {
    const p = {}, free = (s) => {
      t.at(s, p);
      let ok = true;
      this.#close(p.x, p.z, (u, d, y) => { if (u !== t && d < u.type.width / 2 + 1.6 && (y < p.y - 2.5 || t.type.group === 'line')) ok = false; });
      if (ok && this.vessels?.length && STANDS.has(t.line.type)) for (const a of this.vessels) for (const o of [-3, 0, 3]) if (topAt(a.footprint, a.x, a.z, a.h, p.x + Math.sin(p.h) * o, p.z + Math.cos(p.h) * o) > -Infinity) ok = false;
      return ok;
    };
    const reach = Math.min(t.type.pier * 0.45, 14);
    return places.map((s) => {
      for (let k = 0; k <= reach; k += 1) for (const q of k ? [s - k, s + k] : [s]) if ((t.closed || (q >= 0 && q <= t.length)) && free(q)) return q;
      return null;
    }).filter((s) => s !== null);
  }

  // -------------------------------------------------------------- from a stroke to a line
  /** What a stroke [[x, z], ...] would become: a line for world.addLine().  `without`: id of the line that it replaces. */
  plan(type, points, closed = false, lift = 0, without = null, straight = false) {
    const T = LINES[type];
    const room = this.game.world.size / 2 - (T.network === 'road' ? T.turn + 1 : 0);                 // turning circles do not hang over the edge
    let P = points.map(([x, z]) => [clamp(x, -room, room), clamp(z, -room, room)]);
    if (T.network === 'rail') P = this.#ease(P, closed, without);
    const line = { type, points: P, ...(closed && { closed: true }), ...(lift && { lift }), ...(straight && T.bend !== undefined && { straight: true }) }, t = new Track(line);
    if (T.follow === undefined) t.raise(line.heights = this.#profile(t, lift, this.ways.filter((u) => u.line.id !== without), this.tracks.get(without))); else this.#follow(t);
    line.points = P.map(([x, z]) => [x, z, round(t.at(t.nearest(x, z).s).y)]);
    return line;
  }

  /** Railways: wide curves instead of corners, and ends that swing into the line they join. */
  #ease(P, closed, without) {
    const out = [], n = P.length, unit = (a, b) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [(b[0] - a[0]) / l, (b[1] - a[1]) / l, l]; };
    const arc = (a, m, b, list) => { for (const t of [0, 0.15, 0.32, 0.5, 0.68, 0.85, 1]) list.push([0, 1].map((k) => (1 - t) ** 2 * a[k] + 2 * t * (1 - t) * m[k] + t * t * b[k])); };
    const join = (end, before) => {                                                 // points to put in place of the end
      const q = this.nearest(...end, 'rail', JOIN.rail, without), [ux, uz, l] = unit(before, end);
      if (!q) return [end];
      const { track, s } = q, p = track.at(s), way = Math.cos(p.h) * ux - Math.sin(p.h) * uz >= 0 ? 1 : -1;
      const tx = way * Math.cos(p.h), tz = -way * Math.sin(p.h), angle = Math.acos(clamp(tx * ux + tz * uz, -1, 1));
      const list = [];
      if (!track.closed && (s < 1 || s > track.length - 1)) {                       // carry on from the end of another railway
        const k = Math.min(l * 0.4, 30), out = s < 1 ? 1 : -1, ex = Math.cos(p.h) * out, ez = -Math.sin(p.h) * out;
        if (ex * ux + ez * uz > -0.5) list.push([p.x - ex * k, p.z - ez * k], [p.x - ex * k * 0.4, p.z - ez * k * 0.4]);
        return [...list, [p.x, p.z]];
      }
      const shift = Math.min(70 * Math.tan(angle / 2), l * 0.8, 60);
      const to = track.at(clamp(s + way * shift, 0, track.closed ? Infinity : track.length));
      arc([p.x - ux * shift, p.z - uz * shift], [p.x, p.z], [to.x, to.z], list);
      return list;
    };
    const head = closed ? [] : join(P[0], P[1]).reverse(), tail = closed ? [] : join(P[n - 1], P[n - 2]);
    for (let i = 0; i < n; i++) {
      if (!closed && i === 0) { out.push(...head); continue; }
      if (!closed && i === n - 1) { out.push(...tail); continue; }
      const a = P[(i + n - 1) % n], b = P[i], c = P[(i + 1) % n], [ux, uz, l] = unit(a, b), [vx, vz, m] = unit(b, c), angle = Math.acos(clamp(ux * vx + uz * vz, -1, 1));
      if (angle < 0.12) { out.push(b); continue; }
      const k = Math.min(60 * Math.tan(angle / 2), l * 0.46, m * 0.46);
      arc([b[0] - ux * k, b[1] - uz * k], b, [b[0] + vx * k, b[1] + vz * k], out);
    }
    const far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) > 2, kept = [];
    for (const p of out) if (!kept.length || far(p, kept.at(-1))) kept.push(p);       // compared with the last one kept: many short steps are a long way
    if (closed) while (kept.length > 3 && !far(kept[0], kept.at(-1))) kept.pop();
    else if (kept.at(-1) !== out.at(-1)) { if (kept.length > 1) kept.pop(); kept.push(out.at(-1)); }
    return kept;
  }

  /** Heights at even distances: follows the ground smoothly, no steeper than allowed; level with what it joins and crosses.
   *  `old`: the track that it replaces, whose bed lies a little below it and has its lift already:
   *  otherwise a line would sink or climb each time it is moved. */
  #profile(t, lift, ways, old = null) {
    const { world } = this.game, { type } = t, kind = t.line.type, belt = kind === 'conveyor', jetty = kind === 'jetty';
    let { grade } = type;
    const m = Math.max(3, Math.ceil(t.length / 3)), ds = t.length / m || 1, n = t.closed ? m : m + 1, p = {};
    const land = [], sea = [], laid = [], pins = new Array(n).fill(null), at = (s) => clamp(Math.round(s / ds), 0, n - 1);
    for (let i = 0; i < n; i++) {
      t.at(i * ds, p);
      const y = world.height(p.x, p.z), q = old?.type.cut && old.nearest(p.x, p.z), was = q && q.d < old.type.width / 2 ? old.at(q.s).y : y;
      laid[i] = was !== y && Math.abs(was - y) < drop(type) + 0.05;
      land.push(laid[i] ? was : y); sea.push(world.waterAt(p.x, p.z));
    }
    const over = land.map((y, i) => y < sea[i] + (jetty ? 0.8 : 1.2)), known = [...land.keys()].filter((i) => !over[i]), bank = (i) => Math.max(land[i], SEA + (jetty ? 0.8 : 1.2));
    let h = land.map((y, i) => {
      if (belt) return Math.max(y, sea[i]);
      if (!over[i]) return jetty ? Math.max(y, sea[i] + 1.7) + 0.12 : y;
      const a = known.findLast((k) => k < i), b = known.find((k) => k > i);         // over water: from bank to bank, a little arched
      if (a === undefined && b === undefined) return jetty ? SEA + 1.9 : SEA + 4;
      if (a === undefined || b === undefined) return Math.max(land[a ?? b], SEA + 1.7) + (jetty ? 0.12 : 0);
      const u = (i - a) / (b - a), D = (b - a) * ds;
      return lerp(bank(a), bank(b), u) + (jetty ? 0.12 : Math.min(6, 0.22 * grade * D) * Math.sin(Math.PI * u));
    });
    const blur = (list, metres, fixed) => {
      for (let k = Math.ceil((metres / ds) ** 2 / 4); k-- > 0;) {
        const o = list.slice();
        for (let i = 0; i < n; i++) if (!fixed || pins[i] === null) list[i] = (o[t.closed ? (i + n - 1) % n : Math.max(0, i - 1)] + 2 * o[i] + o[t.closed ? (i + 1) % n : Math.min(n - 1, i + 1)]) / 4;
      }
    };
    blur(h, type.ease);
    const ground = h.slice(), top = Math.max(...h);
    if (belt) h = h.map(() => top + Math.max(2.5, 11 + lift)); else if (!jetty) h = h.map((y, i) => (laid[i] ? y : y + lift));

    const loose = [];
    if (!t.closed) {
      const ends = [[0, t.at(0)], [n - 1, t.at(t.length)]];
      if (belt) {
        const y = ends.map(([i, e], k) => this.#beltEnd(t, e, k) ?? (k ? null : Math.max(land[0], sea[0]) + 1.6));
        pins[0] = y[0];
        if (y[1] !== null) grade = clamp(1.1 * Math.abs(y[1] - y[0]) / t.length, grade, 0.55);            // as steep as it must be to get up there
        if (y[1] !== null) pins[n - 1] = clamp(y[1], y[0] - grade * t.length, y[0] + grade * t.length);
      } else for (const [i, e] of ends) {
        const u = !jetty && ways.find((u) => u.type.network === type.network && u.around(e.x, e.z, 5) && u.nearest(e.x, e.z).d <= JOIN[type.network]);
        if (u) pins[i] = u.at(u.nearest(e.x, e.z).s).y;
        else if (type.network === 'road') loose.push(i); else if (lift) pins[i] ??= ground[i];
      }
    }
    // what it crosses: on the level, or over it if it is meant to be high and there is room to climb
    const meets = [];
    if (!jetty) for (const u of ways) cross(t, u, (s, su, x, z) => meets.push({ s, u, y: u.at(su).y, land: world.top(x, z) }));
    const away = ({ s }) => (t.closed ? 0 : Math.min(s, t.length - s));
    for (const { s, u, y, land: low } of meets.sort((a, b) => away(a) - away(b))) {
      const wide = u.type.width / 2, i0 = at(s - wide - 2), i1 = at(s + wide + 2), clear = belt ? UNDER + 0.8 : UNDER + 1.4;
      const reach = Math.min(...pins.map((p, i) => (p === null && !loose.includes(i) ? Infinity : (p ?? ground[i]) + grade * ds * Math.min(Math.abs(i - i0), Math.abs(i - i1)))));
      if (belt || (lift >= 3 && reach > y + clear)) for (let i = i0; i <= i1; i++) h[i] = Math.max(h[i], y + clear);
      else if (y - low < UNDER) {
        const r = u.type.network === 'rail' || type.network === 'rail' ? 2.6 : wide;
        for (let i = at(s - r); i <= at(s + r); i++) pins[i] ??= y;
      }
    }
    if (type.group === 'way') for (const u of ways) {                          // ends of other lines that this one passes
      if (u.type !== type && u.type.network !== type.network || u.closed) continue;
      for (const s of [0, u.length]) {
        const e = u.at(s), q = t.around(e.x, e.z, 5) && t.nearest(e.x, e.z);
        if (q && q.d < JOIN[type.network] && lift < 3) pins[at(q.s)] ??= e.y;
      }
    }

    if (type.network === 'road') {                                                  // where it meets itself: on the level
      const own = [];
      cross(t, t, (a, b) => own.push([a, b]));
      for (const i of [...loose]) {
        const s = i ? t.length : 0, e = t.at(s), q = t.nearest(e.x, e.z, s);
        if (q.d < JOIN.road) { own.push([s, q.s]); loose.splice(loose.indexOf(i), 1); }
      }
      for (const [a, b] of own) {
        const y = pins[at(a)] ?? pins[at(b)] ?? (h[at(a)] + h[at(b)]) / 2, r = type.width / 2;
        for (const s of [a, b]) for (let i = at(s - r); i <= at(s + r); i++) pins[i] ??= y;
      }
    }
    const site = kind === 'haul', foot = (i) => { const dry = land.map((y, j) => (over[j] ? Math.max(y, SEA + 1.7) : y)), e = i ? dry.slice(-3) : dry.slice(0, 3); return e.reduce((a, b) => a + b) / e.length; };
    if (site && !t.closed) {                                                         // down into a pit or up on a bench: as steep as it must be to get there
      const [a, b] = [0, n - 1].map((i) => pins[i] ?? foot(i)), flat = loose.length * (type.turn + 2);
      grade = clamp(1.15 * Math.abs(a - b) / Math.max(1, t.length - flat), grade, STEEP);
    }
    for (const i of loose) {                                                        // turning circles are level
      const k = Math.min(Math.round((type.turn + 2) / ds), (n - 1) >> 2), flat = i ? ground.slice(-k - 1) : ground.slice(0, k + 1), inner = i ? i - k : k;
      let y = site ? foot(i) : flat.reduce((a, b) => a + b) / flat.length;
      pins.forEach((p, j) => { if (p !== null) y = clamp(y, p - grade * ds * Math.abs(j - inner), p + grade * ds * Math.abs(j - inner)); });
      for (let j = 0; j <= k; j++) pins[i ? i - j : j] ??= y;
    }

    // between the lowest and the highest line that keep the grade, inside the reach of the pins
    const k = grade * ds, spread = (list, pick, step) => {
      for (let pass = t.closed ? 2 : 1; pass--;) {
        if (t.closed) list[0] = pick(list[0], list[n - 1] + step);
        for (let i = 1; i < n; i++) list[i] = pick(list[i], list[i - 1] + step);
        if (t.closed) list[n - 1] = pick(list[n - 1], list[0] + step);
        for (let i = n - 2; i >= 0; i--) list[i] = pick(list[i], list[i + 1] + step);
      }
      return list;
    };
    const most = spread(pins.map((y) => y ?? Infinity), Math.min, k), least = spread(pins.map((y) => y ?? -Infinity), Math.max, -k);
    h = h.map((y, i) => (least[i] > most[i] ? (least[i] + most[i]) / 2 : clamp(y, least[i], most[i])));
    const low = spread(h.slice(), Math.min, k), high = spread(h.slice(), Math.max, -k);
    h = belt || lift >= 3 ? high : h.map((_, i) => (low[i] + high[i]) / 2);
    pins.forEach((y, i) => { if (y !== null) h[i] = y; });
    blur(h, type.ease * 0.6, true);
    if (t.closed) h.push(h[0]);
    return h.map(round);
  }

  /** Conveyors end on top of tall things, and hand over to each other. */
  #beltEnd(t, e, end) {
    for (const u of this.tracks.values()) {
      if (u.line.type !== 'conveyor' || u.closed) continue;
      const q = u.at(end ? 0 : u.length);
      if (Math.hypot(q.x - e.x, q.z - e.z) < 5) return q.y + (end ? 2.4 : -2.4);
    }
    if (!end) return null;
    let top = -Infinity;
    for (const a of this.game.actors.values()) {
      if (a.moves || a.held || Math.hypot(a.x - e.x, a.z - e.z) > 60) continue;
      top = Math.max(top, a.y + topAt(a.footprint, a.x, a.z, a.h, e.x, e.z));
    }
    return top > this.game.world.height(e.x, e.z) + 3 ? top + 1.2 : null;
  }

  /** Shape the ground to a line that was just added.  Inside world.edit(). */
  lay(line) {
    const { world } = this.game, t = this.tracks.get(line.id), { type } = t;
    if (!type.cut) return;
    const blend = 12, half = type.width / 2 + BED, box = t.box, r = Math.max(half, type.turn + BED) + blend, p = {};
    const ends = this.graphs.road.nodes.filter((q) => q.edges.length === 1 && q.edges[0].edge.track === t);
    const near = new Set();                                                         // grid cells within reach: the box of a long diagonal is mostly empty
    for (let i = 0; i < t.n; i += 4) for (let x = t.x[i] - r - GRID; x <= t.x[i] + r + GRID; x += GRID) for (let z = t.z[i] - r - GRID; z <= t.z[i] + r + GRID; z += GRID) near.add(key(x, z));
    world.sculpt(box[0] - r, box[1] - r, box[2] + r, box[3] + r, (x, z, h) => {
      if (!near.has(key(x, z))) return h;
      const { s, d } = t.nearest(x, z);
      let over = d - half, y = t.at(s, p).y;
      for (const q of ends) { const e = Math.hypot(q.x - x, q.z - z) - q.reach - BED; if (e < over) { over = e; y = q.y; } }
      y -= drop(type);
      if (over > blend || h < world.waterAt(x, z)) return h;                                         // beside it, or under water
      if (y - h > FILL) y = h + FILL * smooth(FILL * 2, FILL, y - h);
      return lerp(y, h, smooth(0, clamp(Math.abs(y - h) * 2.6, 1.5, blend), over));
    });
  }
}
const STANDS = new Set(['conveyor', 'pipeline', 'power']);
const POLE = [0, 0.3, 0.6, 0.9], HALF = [0, 0.5, 1], FLAT = [0], AROUND = [[1.3, 0], [-1.3, 0], [0, 1.3], [0, -1.3]];
const round = (y) => Math.round(y * 1000) / 1000;
