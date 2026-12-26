// What roads, rails, bridges, fences and the other lines look like, and what is shown while they are drawn: a ghost of the
// line, rings where it will join, the brush on the ground.
//
// Everything is one mesh, made again (all of it: a few milliseconds) when a line or the land under it changes.  It is swept
// along the tracks of network.js by a Soup.  Markings and grain come from the shader, by kind of surface.
import * as THREE from 'three';
import { CELL, SEA } from '../world.js';
import { shared } from '../kit.js';
import { DECK } from '../network.js';
import { clamp, lerp, seeded, wrap } from '../util.js';
import { withGBuffer, overlayUniforms, OVERLAY_GLSL } from './pipeline.js';
import { noiseUniform } from './noise.js';
import { Soup } from './soup.js';

// kinds of surface
const PLAIN = 0, ROAD = 1, STREET = 2, ASPHALT = 3, HAUL = 4, BERM = 5, BALLAST = 6, BELT = 7, NET = 8, LEAVES = 9, CONCRETE = 10, PLANKS = 11, METAL = 12, FLASH = 13, STRIPES = 14, ORE = 15;
const C = { asphalt: '#aab0b8', kerb: '#d9d8d0', concrete: '#dddcd4', steel: '#5f8fb0', truss: '#c9473a', rail: '#c3cbd0', sleeper: '#b08a62', white: '#f6f5f0', dark: '#3a3f45', yellow: '#f9bd1c',
  red: '#dd3127', grey: '#aeb6bb', gravel: '#d8c4a0', berm: '#cfb488', timber: '#d2a878', leaf: '#6a9f55', galvanised: '#b9c2c8', blue: '#2272c3', wire: '#4b555d', plank: '#d9b98c' };
const KERB = [[0.18, -0.8], [0.18, 0.1], [-0.12, 0.1], [-0.24, 0]];
const BANK = [[0.35, -0.9], [0, -0.05], [-0.9, 0.95], [-1.3, 1.08], [-1.7, 0.95], [-2.8, 0]];

export function install(game) {
  const { network, world, scene, pipeline, tools } = game;
  const uniforms = { tNoise: noiseUniform, night: shared.night, time: shared.time, left: { value: 1 } };
  const solid = new THREE.Mesh(new THREE.BufferGeometry(), material(uniforms)), nets = new THREE.Mesh(new THREE.BufferGeometry(), material(uniforms, 'net'));
  const ghost = new THREE.Mesh(new THREE.BufferGeometry(), material(uniforms, 'ghost')), marks = new Marks(game);
  solid.castShadow = solid.receiveShadow = nets.receiveShadow = true;
  const soup = new Soup(), net = new Soup();
  const bar = new Soup();
  bar.use(C.white, STRIPES).box({ x: 0, y: 0, z: 0, h: 0, c: 1, n: 0, s: 0 }, 0.5, 0, -0.09, 0.09, 1, 0.12);
  const lamp = new Soup();
  lamp.use('#ff4a30', FLASH).box({ x: 0, y: 0, z: 0, h: 0, c: 1, n: 0, s: 0 }, 0, 0, -0.16, 0.16, 0.12, 0.32);
  const sleepers = new Copies(scene, box(C.sleeper, 0.24, 2.5, 0.18), solid.material), arms = new Copies(scene, bar.fill(new THREE.BufferGeometry()), solid.material), lamps = new Copies(scene, lamp.fill(new THREE.BufferGeometry()), solid.material);
  for (const m of [solid, nets, ghost]) { m.frustumCulled = false; m.visible = false; scene.add(m); }
  ghost.position.y = 0.3;                                        // clear of the land that will be cut away
  pipeline.overlay.add(marks.mesh);
  game.aids.push(marks.mesh, ghost);

  let dirty = true, wait = 0, gates = [];
  const touch = () => { dirty = true; };
  game.on('network', () => { dirty = true; wait = 0; });
  game.on('loaded', touch);
  game.on('supports', touch);
  game.on('setting', (name) => { if (name === 'driveLeft') touch(); });
  world.on('land', ({ heights }) => { if (heights) dirty = true; });

  const rebuild = () => {
    network.refresh();
    soup.clear(); net.clear(); sleepers.clear();
    const draw = new Draw(game, soup, net, sleepers);
    for (const t of network.tracks.values()) draw.track(t);
    draw.nodes();
    gates = network.levels.map((l) => draw.crossing(l)).flat();
    soup.fill(solid.geometry); net.fill(nets.geometry); sleepers.done();
    solid.visible = soup.i > 0; nets.visible = net.i > 0;
    for (const g of gates) g.open = 1;
  };
  let sketched = null;
  const sketch = () => {                                         // the ghost of what is being drawn
    const { track } = tools.sketch ?? {};
    if (track === sketched) return;
    sketched = track;
    ghost.visible = !!track;
    if (!track) return;
    soup.clear(); net.clear();
    new Draw(game, soup, soup, null).track(track);
    soup.fill(ghost.geometry);
  };

  game.on('frame', (dt, step) => {
    uniforms.left.value = game.settings.driveLeft ? 1 : -1;
    if (dirty && (wait -= dt) <= 0) { dirty = false; wait = 0.12; rebuild(); }
    sketch();
    marks.update();
    if (!gates.length && !arms.count) return;
    arms.clear(); lamps.clear();
    for (const g of gates) {                                     // barriers come down when a train is near
      const shut = game.trains?.crossings.some((c) => c.closed && Math.hypot(c.x - g.level.x, c.z - g.level.z) < 2);
      g.open = clamp(g.open + (shut ? -1 : 1) * step / 3, 0, 1);
      const a = g.open * g.open * (3 - 2 * g.open) * 1.45;
      m4.makeRotationFromEuler(euler.set(0, g.h, a, 'YZX')).setPosition(g.x, g.y, g.z).scale(v3.set(g.length, 1, 1));
      arms.add(m4);
      if (shut) for (const side of [-0.32, 0.32]) {
        const x = g.x + Math.cos(g.face + Math.PI / 2) * side + Math.cos(g.face) * 0.2, z = g.z - Math.sin(g.face + Math.PI / 2) * side - Math.sin(g.face) * 0.2;
        lamps.add(m4.makeRotationY(g.face).setPosition(x, g.y + 1.75, z));
      }
    }
    arms.done(); lamps.done();
  });
}
const m4 = new THREE.Matrix4(), euler = new THREE.Euler(), v3 = new THREE.Vector3();

/** Many copies of one small thing. */
class Copies {
  constructor(scene, geometry, material) { Object.assign(this, { scene, geometry, material, room: 0 }); this.#grow(64); this.clear(); this.done(); }
  #grow(n) {
    const old = this.mesh, mesh = this.mesh = new THREE.InstancedMesh(this.geometry, this.material, n);
    mesh.frustumCulled = false;
    mesh.castShadow = mesh.receiveShadow = true;
    if (old) { mesh.instanceMatrix.array.set(old.instanceMatrix.array); this.scene.remove(old); old.dispose(); }
    this.scene.add(mesh);
    this.room = n;
  }
  clear() { this.count = 0; }
  add(matrix) { if (this.count === this.room) this.#grow(this.room * 2); this.mesh.setMatrixAt(this.count++, matrix); }
  done() { this.mesh.count = this.count; this.mesh.visible = this.count > 0; this.mesh.instanceMatrix.needsUpdate = true; }
}
function box(color, l, w, height) {
  const s = new Soup();
  s.use(color).box({ x: 0, y: 0, z: 0, h: 0, c: 1, n: 0, s: 0 }, 0, 0, -height, 0, l, w);
  return s.fill(new THREE.BufferGeometry());
}

// ---------------------------------------------------------------- shapes
const facing = (f) => { f.c = Math.cos(f.h); f.n = Math.sin(f.h); return f; };
const beside = (f, o, along = 0, y = 0) => [f.x + f.c * along - f.n * o, f.y + y, f.z - f.n * along - f.c * o];
/** Rectangular tube as a profile. */
const tube = (o, y0, y1, w) => [[o + w / 2, y0], [o + w / 2, y1], [o - w / 2, y1], [o - w / 2, y0], [o + w / 2, y0]];
/** A smooth way between two places with a direction: frames. */
function bend(a, b, count = 9) {
  const k = Math.hypot(b.x - a.x, b.z - a.z), turn = Math.abs(wrap(b.h - a.h)), arm = k * lerp(0.34, 0.62, clamp(turn / Math.PI, 0, 1)), out = [];
  const x1 = a.x + a.c * arm, z1 = a.z - a.n * arm, x2 = b.x - b.c * arm, z2 = b.z + b.n * arm;
  let s = 0;
  for (let i = 0; i <= count; i++) {
    const t = i / count, u = 1 - t, p = u * u * u, q = 3 * u * u * t, r = 3 * u * t * t, w = t * t * t;
    const dx = u * u * (x1 - a.x) + 2 * u * t * (x2 - x1) + t * t * (b.x - x2), dz = u * u * (z1 - a.z) + 2 * u * t * (z2 - z1) + t * t * (b.z - z2);
    const f = facing({ x: p * a.x + q * x1 + r * x2 + w * b.x, y: lerp(a.y, b.y, t), z: p * a.z + q * z1 + r * z2 + w * b.z, h: i === 0 ? a.h : i === count ? b.h : Math.atan2(-dz, dx), s: 0, d0: 999, d1: 999 });
    if (i) s += Math.hypot(f.x - out[i - 1].x, f.z - out[i - 1].z);
    f.s = s;
    out.push(f);
  }
  return out;
}

class Draw {
  constructor(game, soup, net, sleepers) { Object.assign(this, { game, world: game.world, network: game.network, soup, net, sleepers }); }

  /** Frames of a track from s0 to s1, about `step` metres apart. */
  frames(t, s0, s1, step = 2, d0 = 999, d1 = 999) {
    const n = Math.max(1, Math.ceil((s1 - s0) / step)), out = [];
    for (let i = 0; i <= n; i++) { const f = facing(t.at(lerp(s0, s1, i / n))); f.s = lerp(s0, s1, i / n); f.d0 = d0 + f.s - s0; f.d1 = d1 + s1 - f.s; out.push(f); }
    return out;
  }
  land(x, z) { return this.world.height(x, z); }

  track(t) {
    const { type } = t.line;
    if (t.type.network === 'road') this.road(t);
    else this[type](t);
  }

  /** The pieces of s0 .. s1 on the ground and on bridges: fn(from, to, bridge). */
  pieces(t, s0, s1, fn) {
    let s = s0;
    const go = (to, bridge) => { if (to - s > 0.05) fn(s, to, bridge); s = Math.max(s, to); };
    for (const shift of t.closed ? [0, t.length] : [0]) for (const span of t.spans) {
      const a = Math.max(span.s0 + shift, s0), b = Math.min(span.s1 + shift, s1);
      if (b > a) { go(a, null); go(b, span); }
    }
    go(s1, null);
  }

  // -------------------------------------------------------------- roads
  road(t) {
    const edges = this.network.graphs.road.edges.filter((e) => e.track === t);
    if (!edges.length) edges.push({ track: t, s0: 0, s1: t.length, trims: [0, 0], nodes: null });       // a sketch
    for (const { s0, s1, trims, nodes } of edges) {
      const stop = (end) => {
        const legs = nodes?.[end].edges;
        if (t.line.type === 'haul') return legs && !(legs.length === 2 && legs.every((l) => l.edge.track.type === t.type)) ? 0 : 999;      // the wheel tracks end here
        return legs?.length > 2 && !this.through(nodes[end], t) ? 0 : 999;
      };
      const F = this.frames(t, s0 + trims[0], s1 - trims[1], 2, stop(0), stop(1));
      this.surface(F, t.type, t.line.type);
      this.pieces(t, s0 + trims[0], s1 - trims[1], (a, b, bridge) => {
        const G = this.frames(t, a, b);
        this.sides(G, t.type, t.line.type, bridge, new Set([t]));
      });
    }
    for (const span of t.spans) if (edges.some((e) => { const m = (span.s0 + span.s1) / 2; return [0, t.length].some((k) => m + k > e.s0 && m + k < e.s1); })) this.bridge(t, span);
  }
  /** Does traffic on this track have the right of way at a node?  The widest road that goes on, and only one. */
  through(node, track) {
    if (node.main === undefined) {
      const going = node.edges.map((l) => l.edge.track).filter((t, i, all) => all.indexOf(t) !== i);
      node.main = going.sort((a, b) => b.type.width - a.type.width)[0] ?? null;
    }
    return node.main === track;
  }
  surface(F, type, name) {
    const w = type.width / 2 - 0.2;
    this.soup.use(name === 'haul' ? C.gravel : C.asphalt, name === 'haul' ? HAUL : name === 'street' ? STREET : ROAD).sweep(F, [[w, 0], [-w, 0]]);
  }
  /** Kerbs, berms or parapets along both sides of a road. */
  sides(F, type, name, bridge, own, node) {
    const w = type.width / 2;
    this.edge(F, w, name, bridge, 1, own, node); this.edge(F, -w, name, bridge, -1, own, node);
  }
  /** One edge of a road; `side`: 1 if the outside is on the left. */
  edge(F, o, name, bridge, side, own, node = null) {
    const { soup } = this, along = (profile) => soup.sweep(F, side > 0 ? profile : profile.map(([a, y]) => [-a, y]).reverse(), o);
    const open = F.map((f) => { const [x, y, z] = beside(f, o); return !this.network.covered(x, z, y, own, node); });
    if (open.includes(false)) {                                  // it runs across another road or circle: only what is outside
      for (let i = 0, from = 0; i <= F.length; i++) if (!open[i]) { if (i - from > 1) this.edge(F.slice(from, i), o, name, bridge, side, own, node); from = i + 1; }
      return;
    }
    if (name === 'haul' && !bridge) return along.call(soup.use(C.berm, BERM), BANK);
    soup.use(C.kerb, CONCRETE);
    if (name === 'haul') return along([[0.3, -1], [0.3, 1.05], [-0.25, 1.05], [-0.5, 0]]);
    along(KERB);
    if (bridge) this.railing(F, o + side * 0.02);
  }
  railing(F, o, color = C.white, tall = 1.1) {
    const { soup } = this;
    soup.use(color);
    for (const y of [tall, tall * 0.55]) soup.sweep(F, tube(0, y - 0.05, y + 0.05, 0.1), o);
    this.every(F, 2.4, (f) => soup.box(f, 0, o, 0, tall, 0.1, 0.1));
  }
  /** Calls fn with frames at even distances along F, both ends included. */
  every(F, gap, fn) {
    const L = F.at(-1).s - F[0].s, n = Math.max(1, Math.round(L / gap));
    for (let i = 0, k = 0; i <= n; i++) {
      const s = F[0].s + L * i / n;
      while (k < F.length - 2 && F[k + 1].s < s) k++;
      const a = F[k], b = F[k + 1], u = clamp((s - a.s) / (b.s - a.s || 1), 0, 1);
      fn(facing({ x: lerp(a.x, b.x, u), y: lerp(a.y, b.y, u), z: lerp(a.z, b.z, u), h: a.h + wrap(b.h - a.h) * u, s }), i, n);
    }
  }

  /** What carries a road over a gap. */
  bridge(t, { s0, s1, piers }) {
    const { soup } = this, w = t.type.width / 2, F = this.frames(t, s0, s1), beams = w > 9 ? [-7.5, -2.5, 2.5, 7.5] : w > 6 ? [-4.8, 0, 4.8] : [-2.3, 2.3], deep = t.line.type === 'haul' ? 1.9 : 1.5;
    soup.use(C.concrete, CONCRETE).sweep(F, [[-w, -0.7], [w, -0.7]]);
    soup.use(C.steel);
    for (const o of beams) soup.sweep(F, [[-0.3, -0.7], [-0.3, -deep], [0.3, -deep], [0.3, -0.7]], o);
    for (const s of piers) this.pier(facing(t.at(s)), w, deep);
    for (const [s, way] of [[s0, 1], [s1, -1]]) this.abutment(facing(t.at(s)), w, way, deep);
  }
  pier(f, w, deep) {
    const { soup } = this, wet = this.world.wet(f.x, f.z);
    soup.use(C.concrete, CONCRETE).box(f, 0, 0, -deep - 1, -deep, 1.5, w * 1.7);
    for (const o of w > 9 ? [-w * 0.6, 0, w * 0.6] : w > 2.5 ? [-w * 0.55, w * 0.55] : [0]) {
      const [x, y, z] = beside(f, o), r = w > 6 ? 0.75 : 0.6;
      soup.column(x, this.land(x, z) - 1, y - deep - 1, z, r, 12);
      if (wet) soup.column(x, SEA - 1, SEA + 0.7, z, r + 0.6, 12);
    }
  }
  /** Block at the end of a bridge that holds back the ground. */
  abutment(f, w, way, deep) {
    const low = Math.min(...[[0, 0], [2, w], [2, -w], [4, 0]].map(([a, o]) => { const p = beside(f, o, way * a); return this.land(p[0], p[2]); }));
    const bank = beside(f, 0, -way * 3);
    if (this.land(bank[0], bank[2]) < f.y - 3.5) return void this.pier(f, w, deep);      // it ends in mid-air
    if (f.y - low < 1) return;
    this.soup.use(C.concrete, CONCRETE).box(f, -way * 0.6, 0, low - f.y - 1, -0.7, 2.4, w * 2 + 0.3);
    for (const o of [w + 0.12, -w - 0.12]) this.soup.box(f, -way * 2.2, o, low - f.y - 1, -0.05, 4.6, 0.5);
    this.soup.use(C.concrete, CONCRETE).box(f, way * 0.9, 0, low - f.y - 1, -deep, 1, w * 2);
  }

  nodes() {
    for (const q of this.network.graphs.road.nodes) if (q.edges.length) this.junction(q);
    for (const q of this.network.graphs.rail.nodes) {
      if (q.edges.length === 1) this.buffer(q);
      else if (q.edges.length > 2) this.points(q);
    }
  }

  /** Junctions, bends between two roads, and turning circles. */
  junction(q) {
    const { soup } = this, legs = q.edges, name = (l) => l.edge.track.line.type;
    // mouths: where each road begins, looking away from the node
    const M = legs.map((leg) => {
      const { edge, end, trim } = leg, f = edge.track.at(end ? edge.s1 - trim : edge.s0 + trim);
      if (end) f.h = wrap(f.h + Math.PI);
      f.s = 0; f.d0 = f.d1 = 999;
      return facing(f);
    });
    const back = (f) => facing({ ...f, h: wrap(f.h + Math.PI) });
    const widest = legs.reduce((a, b) => (b.edge.track.type.width > a.edge.track.type.width ? b : a)), { type } = widest.edge.track, kind = name(widest);
    const ground = this.land(q.x, q.z), bridge = q.y - ground > DECK;
    if (legs.length === 2 && name(legs[0]) === name(legs[1])) {
      const F = bend(back(M[0]), M[1], 12);
      this.surface(F, type, kind);
      this.sides(F, type, kind, bridge, q.tracks, q);
      if (bridge && !legs.some((l) => l.edge.track.spans.length)) this.slab(F, type.width / 2);
      return;
    }
    const outline = [], curves = [];
    if (legs.length === 1) {                                     // in on one side, round, and out on the other
      const f = M[0], h = f.h + Math.PI, r = type.turn, w = type.width / 2, at = (a) => facing({ x: q.x + Math.cos(a) * r, y: q.y, z: q.z - Math.sin(a) * r, h: a - Math.PI / 2, s: 0, d0: 999, d1: 999 });
      const from = 2.3, arc = Array.from({ length: 25 }, (_, i) => at(h + from * (1 - i / 12)));
      const enter = this.beside(back(f), w), leave = this.beside(f, w);
      const F = [...bend(enter, arc[0], 7).slice(0, -1), ...arc, ...bend(arc.at(-1), leave, 7).slice(1)];
      F.forEach((g, i) => { g.s = i ? F[i - 1].s + Math.hypot(g.x - F[i - 1].x, g.z - F[i - 1].z) : 0; });
      curves.push(F);
    } else for (let i = legs.length - 1; i >= 0; i--) {          // clockwise: from the right side of one road to the left of its neighbour
      const j = (i + 1) % legs.length, w = (k) => legs[k].edge.track.type.width / 2;
      curves.push(bend(this.beside(back(M[j]), w(j)), this.beside(M[i], w(i))));
    }
    // the surface follows the roads: its height is theirs, the nearer the road the more
    const height = (x, z) => this.network.surface(q, x, z);
    if (legs.length > 1) for (const F of curves) F.forEach((f, i) => { f.y = lerp(f.y, height(f.x, f.z), Math.sin(Math.PI * i / (F.length - 1))); });
    const plain = kind === 'haul' ? [C.gravel, BERM] : [C.asphalt, ASPHALT];
    const mouth = (a, b) => { const n = Math.ceil(Math.hypot(b.x - a.x, b.z - a.z) / 3); for (let k = 1; k < n; k++) outline.push({ x: lerp(a.x, b.x, k / n), y: lerp(a.y, b.y, k / n), z: lerp(a.z, b.z, k / n) }); };
    for (const F of curves) {
      this.edge(F, 0, kind === 'haul' && legs.some((l) => name(l) !== 'haul') && legs.length > 1 ? 'haul' : kind, bridge, 1, q.tracks, q);
      const inner = F.map((f) => this.beside(f, -0.2)), last = outline.at(-1);
      if (last) mouth(last, inner[0]);
      outline.push(...inner);
    }
    mouth(outline.at(-1), outline[0]);
    soup.use(...plain);
    const middle = soup.vertex(q.x, q.y, q.z, 0, 1, 0), rings = Math.ceil(q.reach / 3);
    const spokes = outline.map((f) => Array.from({ length: rings }, (_, k) => {
      const u = (k + 1) / rings, x = lerp(q.x, f.x, u), z = lerp(q.z, f.z, u);
      return soup.vertex(x, k === rings - 1 ? f.y : height(x, z), z, 0, 1, 0);
    }));
    spokes.forEach((a, i) => {
      const b = spokes[(i + spokes.length - 1) % spokes.length];
      soup.triangle(middle, a[0], b[0]);
      for (let k = 1; k < rings; k++) soup.quad(b[k - 1], a[k - 1], a[k], b[k]);
    });
    if (bridge) {                                                // the deck below, on one stout pier
      soup.use(C.concrete, CONCRETE);
      const m = soup.vertex(q.x, q.y - 0.8, q.z, 0, -1, 0), ring = outline.map((f) => soup.vertex(f.x, f.y - 0.8, f.z, 0, -1, 0));
      ring.forEach((v, i) => soup.triangle(m, ring[(i + ring.length - 1) % ring.length], v));
      soup.column(q.x, q.y - 3.2, q.y - 0.8, q.z, 1.3, 16, Math.min(q.reach * 0.6, 5));
      soup.column(q.x, ground - 1, q.y - 3.2, q.z, 1.3, 16);
    }
  }
  beside(f, o) { const [x, y, z] = beside(f, o); return { ...f, x, y, z }; }
  slab(F, w) { this.soup.use(C.concrete, CONCRETE).sweep(F, [[-w, -0.7], [w, -0.7]]); }

  // -------------------------------------------------------------- railways
  rail(t) {
    const { soup, sleepers } = this;
    this.pieces(t, 0, t.length, (a, b, bridge) => {
      const F = this.frames(t, a, b);
      if (!bridge) {
        const bed = [[2.7, -0.8], [1.75, -0.2], [-1.75, -0.2], [-2.7, -0.8]];
        soup.use('#c9c4b8', BALLAST).sweep(F, bed);
        soup.cap(F[0], bed, false); soup.cap(F.at(-1), bed, true);
      }
    });
    for (const side of [-0.755, 0.755]) soup.use(C.rail, METAL).sweep(this.frames(t, 0, t.length, 1.5), [[0.1, -0.16], [0.055, -0.03], [0.055, 0.02], [-0.055, 0.02], [-0.055, -0.03], [-0.1, -0.16]], side);
    if (sleepers) {
      const others = this.network.ways.filter((u) => u !== t && u.type.network === 'rail'), n = Math.round(t.length / 0.7);
      for (let i = 0; i < n; i++) {
        const f = t.at((i + 0.5) / n * t.length);
        // where two railways run together one set of sleepers is enough
        const near = others.some((u) => u.line.id < t.line.id && u.around(f.x, f.z, 1.2) && u.nearest(f.x, f.z).d < 1.1);
        if (!near) sleepers.add(m4.makeRotationY(f.h).setPosition(f.x, f.y - 0.13 - (others.length ? 0.012 * (t.line.id % 3) : 0), f.z));
      }
    } else {
      soup.use(C.sleeper);
      this.every(this.frames(t, 0, t.length), 0.7, (f) => soup.box(f, 0, 0, -0.3, -0.12, 0.24, 2.5));
    }
    for (const span of t.spans) this.truss(t, span);
  }
  /** A low steel truss on either side of the track. */
  truss(t, { s0, s1, piers }) {
    const { soup } = this, F = this.frames(t, s0, s1), o = 2.45, low = -0.95, high = 1.55;
    soup.use(C.dark).sweep(F, [[2.2, -0.34], [-2.2, -0.34]]);
    soup.sweep(F, [[-2.2, -0.45], [2.2, -0.45]]);
    soup.use(C.truss);
    for (const side of [-o, o]) {
      soup.sweep(F, tube(0, low, low + 0.36, 0.34), side);
      soup.sweep(F, tube(0, high - 0.3, high, 0.34), side);
      let last = null;
      this.every(F, 3, (f, i) => {
        soup.box(f, 0, side, low, high - 0.1, 0.2, 0.22);
        if (last) { const up = i % 2; soup.bar(beside(last, side, 0, up ? low + 0.2 : high - 0.15), beside(f, side, 0, up ? high - 0.15 : low + 0.2), 0.2); }
        last = f;
      });
    }
    this.every(F, 3, (f) => soup.box(f, 0, 0, low, -0.45, 0.3, o * 2));
    for (const s of piers) this.pier(facing(t.at(s)), 2.6, 0.95);
    for (const [s, way] of [[s0, 1], [s1, -1]]) this.abutment(facing(t.at(s)), 2.7, way, 0.95);
  }
  /** Buffer stop at the end of a track. */
  buffer(q) {
    const { soup } = this, [{ edge, end }] = q.edges, f = edge.track.at(end ? edge.s1 : edge.s0);
    if (!end) f.h = wrap(f.h + Math.PI);
    facing(f);
    soup.use(C.red).box(f, -0.35, 0, 0.75, 1.3, 0.35, 2.5);
    soup.use(C.white).box(f, -0.36, 0, 0.92, 1.13, 0.37, 2.52);
    soup.use(C.dark);
    for (const o of [-0.755, 0.755]) {
      soup.bar(beside(f, o, -0.3, 0), beside(f, o, -0.3, 1.2), 0.2);
      soup.bar(beside(f, o, -0.3, 1.1), beside(f, o, 1.5, -0.1), 0.18);
      soup.bar(beside(f, o, -0.3, 0.9), beside(f, o, -2.2, 0), 0.16);
      soup.use(C.yellow).box(f, -0.6, o, 0.82, 1.22, 0.25, 0.4); soup.use(C.dark);
    }
  }
  /** Lever and rods where tracks part. */
  points(q) {
    const { soup } = this, { edge, end } = q.edges[0], f = facing(edge.track.at(end ? edge.s1 : edge.s0));
    let side = 1;
    for (const l of q.edges) { const p = l.edge.track.at(l.end ? l.edge.s1 - 14 : l.edge.s0 + 14); if ((p.x - f.x) * -f.n + (p.z - f.z) * -f.c > 1) side = -1; }
    soup.use(C.dark); soup.box(f, 0, side * 1.5, -0.12, -0.02, 0.14, 2.6); soup.box(f, 0.7, side * 1.5, -0.12, -0.02, 0.14, 2.6);
    soup.use(C.yellow).box(f, 0.35, side * 2.75, -0.5, 0.45, 1.2, 0.7);
    soup.use(C.white); soup.bar(beside(f, side * 2.75, 0.35, 0.4), beside(f, side * 2.95, 0.75, 1.35), 0.09);
    soup.use(C.red).box(f, 0.8, side * 2.98, 1.3, 1.55, 0.2, 0.2);
  }

  /** Panels between the rails, and gates: returns [{ x, y, z, h, face, length, level }]. */
  crossing(level) {
    const { soup } = this, { rail, sr, road, s } = level, w = road.type.width / 2, slant = Math.max(0.35, Math.abs(Math.sin(wrap(level.hr - level.h))));
    const reach = Math.min(w / slant + 0.8, 24), F = this.frames(rail, Math.max(0, sr - reach), Math.min(rail.length, sr + reach), 1.5), surface = [];
    for (const f of F) { const y = this.network.deckAt(f.x, f.z, level.y); surface.push({ ...f, y: Math.max(f.y, y ?? f.y) }); }
    soup.use('#8d959c', CONCRETE);
    for (const [o, wide] of [[0, 1.26], [1.32, 0.95], [-1.32, 0.95]]) soup.sweep(surface, [[wide / 2, -0.3], [wide / 2, 0.012], [-wide / 2, 0.012], [-wide / 2, -0.3]], o);
    const side = this.game.settings.driveLeft ? 1 : -1, out = [];
    for (const way of [1, -1]) {                                 // seen by the traffic that comes from this side
      const gap = this.network.halt(level, way), at = s - way * gap;
      if (!road.closed && (at < 0 || at > road.length)) continue;
      // one gate for several tracks, and none in a junction
      if (this.network.levels.some((l) => l !== level && l.road === road && (s - l.s) * way > -1e-6 && Math.abs(s - l.s) < 22)) continue;
      if (this.network.graphs.road.nodes.some((q) => q.edges.length !== 2 && Math.hypot(q.x - level.x, q.z - level.z) < q.reach + gap - 3)) continue;
      const f = road.at(at);
      if (way < 0) f.h = wrap(f.h + Math.PI);
      facing(f);
      const o = side * (w + 0.75), mid = side * w / 2;
      soup.use(C.white).box(f, -0.6, mid, 0.004, 0.016, 0.35, w - 0.7);
      soup.use(C.concrete, CONCRETE).box(f, 0, o, -0.8, 0.14, 1, 0.9);
      soup.use(C.white).box(f, 0, o, 0.1, 1.35, 0.5, 0.5);
      soup.use(C.galvanised).box(f, 0, o, 1.3, 3.1, 0.12, 0.12);
      soup.use(C.dark).box(f, -0.1, o, 1.5, 2, 0.14, 1.1);
      soup.use('#7a2a26'); for (const k of [-0.32, 0.32]) soup.box(f, -0.18, o + k, 1.6, 1.9, 0.08, 0.3);
      for (const k of [-1, 1]) { soup.use(C.white); soup.bar(beside(f, o - 0.6, -0.12, 2.75 - 0.3 * k), beside(f, o + 0.6, -0.12, 2.75 + 0.3 * k), 0.17); }
      const [x, y, z] = beside(f, o - side * 0.3, 0.1, 1.05);
      out.push({ x, y, z, h: wrap(f.h - side * Math.PI / 2), face: wrap(f.h + Math.PI), length: w + 0.3, level });
    }
    return out;
  }

  // -------------------------------------------------------------- the other lines
  jetty(t) {
    const { soup } = this, w = t.type.width / 2, F = this.frames(t, 0, t.length), plan = [[w, -0.5], [w, 0], [-w, 0], [-w, -0.5]];
    soup.use(C.plank, PLANKS).sweep(F, plan.slice(1, 3));
    soup.use(C.timber); soup.sweep(F, plan.slice(0, 2)); soup.sweep(F, plan.slice(2)); soup.sweep(F, [[-w, -0.5], [w, -0.5]]);
    if (!t.closed) { soup.cap(F[0], plan, false); soup.cap(F.at(-1), plan, true); }
    for (const { s0, s1, piers } of t.spans) {
      this.every(this.frames(t, s0, s1), 9, (f, i) => {
        for (const o of [w - 0.45, 0.45 - w]) {                  // bollards and fenders
          const [x, y, z] = beside(f, o);
          soup.use(C.dark); soup.column(x, y, y + 0.55, z, 0.2, 8); soup.column(x, y + 0.55, y + 0.75, z, 0.34, 8);
          if (i % 2) soup.use('#33373c').box(f, 0, o + Math.sign(o) * 0.62, -1.3, -0.1, 0.9, 0.35);
        }
      });
      for (const s of [s0 + 0.8, ...piers, s1 - 0.8]) {
        const f = facing(t.at(s));
        soup.use(C.timber).box(f, 0, 0, -0.95, -0.5, 0.45, w * 2 - 0.2);
        for (const o of [w - 0.6, 0, 0.6 - w]) { const [x, y, z] = beside(f, o); soup.column(x, this.land(x, z) - 1, y - 0.5, z, 0.26, 8); }
      }
    }
  }

  conveyor(t) {
    const { soup } = this, F = this.frames(t, 0, t.length), L = t.length, last = F.at(-1);
    soup.use(C.dark, BELT).sweep(F, [[0.72, 0.2], [0.4, 0], [-0.4, 0], [-0.72, 0.2]]);
    soup.use('#8b7a66', ORE).sweep(F, [[0.55, 0.1], [0.2, 0.34], [-0.2, 0.34], [-0.55, 0.1]]);
    soup.use(C.dark).sweep(F, [[-0.7, -0.45], [0.7, -0.45]]);                        // the belt on its way back
    soup.use(C.yellow);
    for (const o of [-1.1, 1.1]) for (const [y0, y1] of [[-1, -0.78], [0.1, 0.3]]) soup.sweep(F, tube(0, y0, y1, 0.18), o);
    let before = null;
    this.every(F, 3, (f, i) => {
      for (const o of [-1.1, 1.1]) {
        soup.box(f, 0, o, -1, 0.2, 0.14, 0.14);
        if (before) soup.bar(beside(before, o, 0, i % 2 ? -0.9 : 0.2), beside(f, o, 0, i % 2 ? 0.2 : -0.9), 0.12);
      }
      soup.box(f, 0, 0, -0.95, -0.82, 0.14, 2.2);
      before = f;
    });
    // hoods, with gaps to see the belt run
    const hood = Array.from({ length: 9 }, (_, i) => { const a = Math.PI * i / 8; return [Math.cos(a) * 1.22, 0.3 + Math.sin(a) * 1.15]; });
    for (let s = 5; s < L - 6; s += 10.5) {
      const G = this.frames(t, s, Math.min(s + 7.5, L - 4));
      soup.use(C.white).sweep(G, hood);
      soup.sweep(G, hood.map(([o, y]) => [o * 0.96, y - 0.05]).reverse());
    }
    // walkway
    soup.use(C.galvanised); soup.sweep(F, [[-1.2, -0.7], [-2, -0.7]]); soup.sweep(F, [[-2, -0.78], [-1.2, -0.78]]);
    this.railing(F.map((f) => ({ ...f, y: f.y - 0.72 })), -1.98, C.galvanised, 1);
    for (const s of t.posts) {
      const f = facing(t.at(s)), low = this.land(f.x, f.z), tall = f.y - 1 - low;
      if (tall < 0.6) continue;
      const wide = 1.1 + 0.11 * tall, foot = (o) => { const p = beside(f, o); p[1] = this.land(p[0], p[2]) - 0.3; return p; };
      soup.use(C.yellow);
      for (const side of [-1, 1]) {
        const top = beside(f, side * 1.1, 0, -1), base = foot(side * wide);
        soup.bar(base, top, 0.26);
        soup.use(C.concrete, CONCRETE).column(base[0], base[1] - 0.5, base[1] + 0.55, base[2], 0.55, 8); soup.use(C.yellow);
      }
      const n = Math.max(1, Math.round(tall / 4)), o = (k) => lerp(wide, 1.1, k / n), y = (k) => lerp(-tall - 1, -1, k / n);
      for (let k = 0; k < n; k++) {
        soup.bar(beside(f, o(k), 0, y(k) + 0.3), beside(f, -o(k + 1), 0, y(k + 1)), 0.13);
        soup.bar(beside(f, -o(k), 0, y(k) + 0.3), beside(f, o(k + 1), 0, y(k + 1)), 0.13);
        if (k) soup.bar(beside(f, o(k), 0, y(k)), beside(f, -o(k), 0, y(k)), 0.14);
      }
    }
    // feed hopper, drums, drive and chute
    const first = F[0];
    soup.use(C.blue).box(first, 1.2, 0, 0.45, 1.9, 1.4, 1.2, 1.7);
    soup.use(C.dark);
    for (const [f, along] of [[first, 0], [last, 0]]) soup.bar(beside(f, 0.85, along, -0.2), beside(f, -0.85, along, -0.2), 0.62);
    soup.use(C.white).box(last, 0.35, 0, -1.5, 0.95, 1.5, 1.9);
    soup.use(C.blue); soup.box(last, 0.35, 0, -2.1, -1.5, 0.9, 1.1); soup.box(last, -1, 1.5, -0.5, 0.2, 1.1, 0.7);
  }

  pipeline(t) {
    const { soup } = this, F = this.frames(t, 0, t.length, 1.5), pipes = [[-0.78, 0.4, C.grey, METAL], [0.12, 0.28, C.white, PLAIN], [0.8, 0.22, C.yellow, PLAIN]];
    for (const [o, r, color, kind] of pipes) {
      soup.use(color, kind).pipe(F, o, r - 0.4, r, r > 0.3 ? 12 : 9);
      this.every(F, 12, (f) => soup.pipe([-0.09, -0.09, 0.09, 0.09].map((a, i) => { const [x, y, z] = beside(f, 0, a); return { ...f, x, y, z, big: i }; }), o, r - 0.4, r * 1.25, 10));
    }
    for (const s of t.posts) {
      const f = facing(t.at(s)), tall = f.y - this.land(f.x, f.z);
      soup.use(C.galvanised).box(f, 0, 0, -0.62, -0.4, 0.3, 2.9);
      if (tall < 1.8) soup.use(C.concrete, CONCRETE).box(f, 0, 0, -tall - 0.5, -0.62, 0.7, 2.2);
      else for (const o of [-1.2, 1.2]) {
        const p = beside(f, o), base = this.land(p[0], p[2]);
        soup.use(C.galvanised).box(f, 0, o, base - f.y - 0.5, -0.6, 0.3, 0.3);
        soup.use(C.concrete, CONCRETE).box(f, 0, o, base - f.y - 0.5, base - f.y + 0.25, 0.8, 0.8);
      }
    }
    if (!t.closed) for (const [f, way] of [[F[0], -1], [F.at(-1), 1]]) {
      const low = this.land(f.x, f.z) - f.y;
      soup.use(C.concrete, CONCRETE).box(f, way * 0.5, 0, low - 0.5, low + 0.25, 2.2, 3.2);
      soup.use('#e8ebea').box(f, way * 0.6, 0, low + 0.2, 0.75, 1.4, 2.8);
      soup.use(C.red); const [x, y, z] = beside(f, 0, way * 0.6, 0.75); soup.column(x, y, y + 0.5, z, 0.07, 6); soup.column(x, y + 0.5, y + 0.58, z, 0.42, 12);
    }
  }

  power(t) {
    const { soup } = this, tall = 23, arms = [[14.5, 3.9], [17.6, 4.5], [20.7, 3.4]], at = (y) => (y < 13.5 ? lerp(1.9, 0.62, y / 13.5) : lerp(0.62, 0.3, (y - 13.5) / (tall - 13.5)));
    const towers = t.posts.map((s) => {
      const f = facing(t.at(s));
      f.y = Math.max(this.land(f.x, f.z), this.world.waterAt(f.x, f.z) - 6) - 0.2;
      return f;
    });
    const corners = [[1, 1], [1, -1], [-1, -1], [-1, 1]], levels = [0, 4, 7.6, 10.8, 13.5, 16, 18.4, 20.7, tall];
    for (const f of towers) {
      soup.use(C.concrete, CONCRETE);
      for (const [a, b] of corners) { const p = beside(f, b * at(0), a * at(0)); soup.column(p[0], this.land(p[0], p[2]) - 0.6, f.y + 0.6, p[2], 0.42, 8); }
      soup.use(C.galvanised);
      const node = ([a, b], y) => beside(f, b * at(y), a * at(y), y);
      levels.slice(1).forEach((y1, i) => {
        const y0 = levels[i];
        corners.forEach((c, k) => {
          const next = corners[(k + 1) % 4];
          soup.bar(node(c, y0), node(c, y1), 0.17);
          soup.bar(node((i + k) % 2 ? c : next, y0), node((i + k) % 2 ? next : c, y1), 0.09);
          if (i % 2) soup.bar(node(c, y1), node(next, y1), 0.09);
        });
      });
      for (const [y, reach] of arms) for (const side of [-1, 1]) {
        const tip = beside(f, side * reach, 0, y + 0.15);
        for (const a of [-1, 1]) { soup.use(C.galvanised); soup.bar(beside(f, side * at(y), a * at(y), y), tip, 0.12); soup.bar(beside(f, side * at(y + 1), a * at(y + 1), y + 1), tip, 0.09); }
        soup.use('#7fb7a4').column(tip[0], tip[1] - 1.1, tip[1], tip[2], 0.13, 6);
      }
    }
    const lines = [...arms.flatMap(([y, r]) => [[r, y - 0.95], [-r, y - 0.95]]), [0, tall]];
    soup.use(C.wire);
    towers.forEach((a, i) => {
      const b = towers[i + 1] ?? (t.closed && towers.length > 2 ? towers[0] : null);
      if (!b) return;
      for (const [o, y] of lines) {
        const p = beside(a, o, 0, y), q = beside(b, o, 0, y), d = Math.hypot(q[0] - p[0], q[2] - p[2]), sag = d * (o ? 0.035 : 0.02), h = Math.atan2(-(q[2] - p[2]), q[0] - p[0]);
        soup.pipe(Array.from({ length: 11 }, (_, k) => { const u = k / 10; return facing({ x: lerp(p[0], q[0], u), y: lerp(p[1], q[1], u) - 4 * sag * u * (1 - u), z: lerp(p[2], q[2], u), h, s: 0 }); }), 0, 0, 0.05, 4);
      }
    });
  }

  /** Pieces of a fence, wall or hedge between the gaps that roads make: fn(frames). */
  runs(t, step, fn) {
    let s = 0;
    for (const [a, b] of [...t.gaps, [t.length, t.length]]) { if (a - s > 0.8) fn(this.frames(t, s, a, step)); s = b; }
  }
  fence(t) {
    const { soup, net } = this, tall = 2.2;
    this.runs(t, 1.5, (F) => {
      net.use(C.galvanised, NET).sweep(F, [[0, 0.05], [0, tall]]);
      soup.use(C.galvanised); soup.sweep(F, tube(0, tall - 0.03, tall + 0.04, 0.07));
      this.every(F, 3, (f, i, n) => {
        const end = (i === 0 && F[0].s > 0) || (i === n && F.at(-1).s < t.length - 0.1);
        if (end) { soup.use(C.yellow).box(f, 0, 0, -0.4, tall + 0.4, 0.22, 0.22); soup.use(C.galvanised); } else soup.box(f, 0, 0, -0.4, tall + 0.08, 0.09, 0.09);
      });
    });
  }
  wall(t) {
    const { soup } = this, body = [[0.17, -0.8], [0.17, 2.35], [-0.17, 2.35], [-0.17, -0.8]], cap = [[0.27, 2.3], [0.27, 2.5], [-0.27, 2.5], [-0.27, 2.3], [0.27, 2.3]];
    this.runs(t, 2, (F) => {
      soup.use('#e4e2d9', CONCRETE).sweep(F, body);
      soup.use(C.white).sweep(F, cap);
      this.every(F, 4, (f) => { soup.use('#d6d4ca', CONCRETE).box(f, 0, 0, -0.8, 2.6, 0.5, 0.55); });
    });
  }
  hedge(t) {
    const { soup } = this, random = seeded(t.line.id ?? 1), shape = [[0.62, -0.3], [0.72, 0.5], [0.66, 1.1], [0.42, 1.5], [0, 1.62], [-0.42, 1.5], [-0.66, 1.1], [-0.72, 0.5], [-0.62, -0.3]];
    this.runs(t, 0.8, (F) => {
      soup.use(C.leaf, LEAVES);
      const row = shape.length, start = soup.v;
      F.forEach((f, i) => {
        const end = i === 0 || i === F.length - 1;
        shape.forEach(([o, y], k) => {
          const big = (end ? 0.75 : 1) * (0.9 + 0.2 * random()), a = Math.atan2(y - 0.6, o), out = Math.max(0.15, Math.abs(Math.cos(a))) * Math.sign(o || 0.001);
          const p = beside(f, o * big, (random() - 0.5) * 0.3, y > 0 ? y * (0.94 + 0.12 * random()) * (end ? 0.88 : 1) : y);
          const v = soup.vertex(...p, -f.n * out, Math.max(0, Math.sin(a)), -f.c * out, f.s, o);
          if (i && k) soup.quad(v - row - 1, v - row, v, v - 1);
        });
      });
      for (const [first, flip] of [[start, true], [soup.v - row, false]]) for (let k = 1; k < row - 1; k++) { if (flip) soup.triangle(first, first + k + 1, first + k); else soup.triangle(first, first + k, first + k + 1); }
    });
  }
}

// ---------------------------------------------------------------- the material
function material(uniforms, use = 'solid') {
  const m = new THREE.MeshStandardMaterial({ name: 'lines', side: use === 'net' ? THREE.DoubleSide : THREE.FrontSide, alphaToCoverage: use === 'net' });
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
        attribute vec4 look, at;
        varying vec3 vColor3, vPlace;
        varying vec4 vAt;
        flat varying int vKind;`)
      .replace('#include <project_vertex>', `#include <project_vertex>
        vColor3 = look.rgb * look.rgb / 65025.0;
        vKind = int(look.a + 0.5);
        vAt = at;
        vec4 place = vec4(transformed, 1.0);
        #ifdef USE_INSTANCING
          place = instanceMatrix * place;
        #endif
        vPlace = (modelMatrix * place).xyz;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
        uniform sampler2D tNoise;
        uniform float night, time, left;
        varying vec3 vColor3, vPlace;
        varying vec4 vAt;
        flat varying int vKind;
        /** How much of a pixel at x (a wide) a stripe covers: centre c, half its width w. */
        float stripe(float x, float c, float w) { float a = 0.5 * fwidth(x) + 1e-5; return clamp((min(c + w, x + a) - max(c - w, x - a)) / (2.0 * a), 0.0, 1.0); }
        /** Stripes repeated every p metres. */
        float dashes(float x, float p, float w) { return mix(stripe(abs(mod(x, p) - 0.5 * p), 0.0, w), 2.0 * w / p, smoothstep(0.3, 0.8, fwidth(x) / p)); }
        vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }`)
      .replace('#include <color_fragment>', `
        vec2 p = vPlace.xz;
        vec4 fine = texture2D(tNoise, p / 9.0), wide = texture2D(tNoise, p / 61.0);
        vec3 c = vColor3;
        float rough = 0.55, metal = 0.0, s = vAt.x, o = vAt.y, side = abs(o);
        if (vKind == ${ROAD} || vKind == ${STREET} || vKind == ${ASPHALT}) {
          rough = 0.85;
          c = lin(vec3(0.42, 0.44, 0.475) * (0.95 + 0.06 * wide.r + 0.07 * fine.g));
          float end = min(vAt.z, vAt.w), paint = 0.0;
          if (vKind == ${ROAD}) {
            c *= 1.0 - 0.05 * smoothstep(0.75, 0.2, abs(side - 2.0));                              // where the wheels go
            paint = max(stripe(side, 3.5, 0.075), stripe(o, 0.0, 0.075) * (end < 13.0 ? 1.0 : dashes(s, 7.0, 1.4)));
          } else if (vKind == ${STREET}) {
            c *= 1.0 - 0.04 * smoothstep(1.2, 0.4, abs(abs(side - 3.55) - 1.75));
            paint = max(max(stripe(side, 6.7, 0.075), stripe(side, 0.16, 0.07)), stripe(side, 3.55, 0.07) * (end < 16.0 ? 1.0 : dashes(s, 7.0, 1.4)));
          }
          if (vKind != ${ASPHALT}) {                                                                // stop lines, for those who come
            float half_ = vKind == ${ROAD} ? 3.5 : 6.7, mine = max(o * left > 0.0 ? stripe(vAt.w, 0.9, 0.2) : 0.0, o * left < 0.0 ? stripe(vAt.z, 0.9, 0.2) : 0.0);
            paint = max(paint, mine * step(side, half_));
            if (end < 1.1) paint = max(mine * step(side, half_), stripe(side, half_, 0.075));
          }
          c = mix(c, vec3(0.90, 0.90, 0.87), paint * (0.93 + 0.07 * fine.g));
          rough = mix(rough, 0.6, paint);
        } else if (vKind == ${HAUL} || vKind == ${BERM}) {
          rough = 0.95;
          c = mix(lin(vec3(0.79, 0.67, 0.49)), lin(vec3(0.86, 0.76, 0.58)), wide.r) * (0.89 + 0.12 * texture2D(tNoise, p / 3.7).b + 0.06 * fine.g);
          if (vKind == ${HAUL}) {
            float track = smoothstep(1.7, 0.5, abs(abs(side - 4.4) - 2.0) + 0.7 * (wide.g - 0.5));
            c = mix(c, lin(vec3(0.90, 0.82, 0.67)) * (0.95 + 0.06 * fine.g), 0.65 * track * smoothstep(0.0, 14.0, min(vAt.z, vAt.w)));
          }
        } else if (vKind == ${BALLAST}) {
          rough = 0.95;
          vec4 stones = texture2D(tNoise, (p + vPlace.y * vec2(0.6, 0.8)) / 5.0);
          c *= 0.62 + 0.55 * stones.b;
        } else if (vKind == ${BELT}) {
          rough = 0.8;
          c *= 0.9 + 0.25 * dashes(s - time * 2.2, 1.6, 0.06);
        } else if (vKind == ${ORE}) {
          rough = 0.95;
          vec4 lumps = texture2D(tNoise, vec2(s - time * 2.2, o * 1.3) / 5.0), heaps = texture2D(tNoise, vec2(s - time * 2.2, 3.0) / 37.0);
          c = mix(c * (0.55 + 0.9 * lumps.b), lin(vec3(0.25, 0.27, 0.30)), smoothstep(0.42 + 0.2 * heaps.r, 0.5 + 0.2 * heaps.r, side));
        } else if (vKind == ${NET}) {
          vec2 q = vec2(s + vPlace.y, s - vPlace.y) / 0.13;
          vec2 a = fwidth(q);
          float wires = max(stripe(abs(fract(q.x) - 0.5), 0.0, 0.10), stripe(abs(fract(q.y) - 0.5), 0.0, 0.10));
          diffuseColor.a = mix(wires, 0.34, smoothstep(0.25, 0.7, max(a.x, a.y)));
          if (diffuseColor.a < 0.02) discard;
          metal = 0.3;
        } else if (vKind == ${LEAVES}) {
          rough = 0.9;
          vec2 q = vec2(s, o + 1.2 * vPlace.y);                // over the top and down the sides
          vec4 leaf = texture2D(tNoise, q / 2.6), tuft = texture2D(tNoise, q / 17.0);
          c = mix(c, lin(vec3(0.62, 0.76, 0.42)), 0.55 * leaf.a * tuft.r) * (0.62 + 0.42 * leaf.a + 0.16 * leaf.g);
        } else if (vKind == ${CONCRETE}) {
          rough = 0.8;
          c *= (0.97 + 0.05 * wide.r + 0.03 * fine.g) * (1.0 - 0.18 * dashes(s, 4.0, 0.025));
        } else if (vKind == ${PLANKS}) {
          rough = 0.8;
          float plank = floor(s / 0.28);
          c *= (0.88 + 0.2 * fract(sin(plank * 12.9898) * 43758.5)) * (1.0 - 0.45 * dashes(s + 0.14, 0.28, 0.016)) * (0.95 + 0.08 * fine.a);
        } else if (vKind == ${METAL}) { rough = 0.3; metal = 0.15; }
        else if (vKind == ${STRIPES}) c = mix(vec3(0.91), lin(vec3(0.87, 0.19, 0.15)), step(0.5, fract(vAt.x * 3.5)));
        diffuseColor.rgb = c;
        ${use === 'ghost' ? 'diffuseColor.rgb = mix(c, vec3(0.62, 0.84, 1.0), 0.35);' : ''}`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = rough;')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = metal;')
      .replace('#include <emissivemap_fragment>', `
        ${use === 'ghost' ? 'totalEmissiveRadiance = vec3(0.05, 0.12, 0.18);' : ''}
        if (vKind == ${FLASH}) totalEmissiveRadiance += vec3(5.0, 0.35, 0.2) * step(0.0, sin(time * 2.2));`);
  };
  m.customProgramCacheKey = () => `lines-${use}`;
  return withGBuffer(m);
}

// ---------------------------------------------------------------- marks on the ground: brush, joints, knobs
const SEGMENTS = 72, BLUE = [0.35, 0.80, 1.0], WHITE = [1, 1, 1], WARN = [1.0, 0.36, 0.25];

class Marks {
  constructor(game) {
    this.game = game;
    this.room = 0;
    this.mesh = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.ShaderMaterial({
      uniforms: overlayUniforms, transparent: true, depthTest: false, depthWrite: false, toneMapped: false, side: THREE.DoubleSide,
      vertexShader: `attribute vec4 tint; varying vec4 vTint; varying vec3 vWorld;
        void main() { vTint = tint; vWorld = position; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0); }`,
      fragmentShader: `varying vec4 vTint; varying vec3 vWorld; ${OVERLAY_GLSL}
        void main() { gl_FragColor = vec4(vTint.rgb, vTint.a * mix(0.28, 1.0, visibility(vWorld, 0.15))); }` }));
    this.mesh.frustumCulled = false;
    this.mesh.visible = false;
    this.P = []; this.T = []; this.I = [];
  }

  update() {
    const { game: { tools, view, selected } } = this, { brush, sketch, knob, marked } = tools;
    const show = !this.game.ui?.watching && (brush || sketch || knob || marked || selected);
    this.mesh.visible = !!show;
    if (!show) return;
    this.P.length = this.T.length = this.I.length = 0;
    const px = view.now.mpp;
    if (brush) this.brush(brush, px);
    if (sketch?.track) this.ribbon(sketch.track, BLUE, 0.22, px);
    for (const [x, z, joined] of sketch?.ends ?? []) {
      this.ring(x, z, joined ? Math.max(3, 11 * px) : Math.max(1, 5 * px), joined ? BLUE : WHITE, joined ? 3.5 * px : 2.5 * px, 0.95);
      if (joined) this.disc(x, z, Math.max(3, 11 * px), BLUE, 0.3);
    }
    if (knob?.track && !sketch) {
      this.ribbon(knob.track, WHITE, 0.10, px);
      knob.track.line.points.forEach((_, i) => { const [x, z, y] = knob.track.spot(i), hot = i === knob.index; this.ring(x, z, (hot ? 8 : 5) * px, hot ? BLUE : WHITE, 2.5 * px, 0.95, y); if (hot) this.disc(x, z, 8 * px, BLUE, 0.4, y); });
    }
    if (marked) this.ribbon(marked, WARN, 0.42, px);
    if (selected) this.outline(selected, px);
    this.#fill();
  }

  height(x, z, near) {
    const { game } = this, land = game.world.top(x, z);
    return near !== undefined ? near + 0.25 : Math.max(land, game.network.deckAt(x, z, land + 1) ?? land) + 0.2;
  }
  #push(x, y, z, color, alpha) { this.P.push(x, y, z); this.T.push(...color, alpha); return this.P.length / 3 - 1; }
  /** Strip through rows of [x, z, y?] pairs with an alpha for each side. */
  strip(points, color, a0, a1, closed = false) {
    let last = null, first = null;
    const join = (a, b) => this.I.push(a[0], a[1], b[1], a[0], b[1], b[0]);
    for (const [x0, z0, y0, x1, z1, y1] of points) {
      const v = [this.#push(x0, y0, z0, color, a0), this.#push(x1, y1, z1, color, a1)];
      if (last) join(last, v);
      first ??= v; last = v;
    }
    if (closed && last) join(last, first);
  }
  ring(x, z, r, color, width, alpha, near) {
    const at = (a, d) => { const u = x + Math.cos(a) * d, v = z + Math.sin(a) * d; return [u, v, this.height(u, v, near)]; };
    this.strip(Array.from({ length: SEGMENTS }, (_, i) => { const a = i / SEGMENTS * 2 * Math.PI; return [...at(a, Math.max(0, r - width / 2)), ...at(a, r + width / 2)]; }), color, alpha, alpha, true);
  }
  disc(x, z, r, color, alpha, near, inner = 0) {
    const y = this.height(x, z, near), at = (a, d) => { const u = x + Math.cos(a) * d, v = z + Math.sin(a) * d; return [u, v, r > 6 ? this.height(u, v, near) : y]; };
    this.strip(Array.from({ length: SEGMENTS }, (_, i) => { const a = i / SEGMENTS * 2 * Math.PI; return [...at(a, r * inner), ...at(a, r)]; }), color, inner ? 0 : alpha, alpha, true);
  }

  brush({ x, z, radius, shape, from }, px) {
    const color = WHITE;
    if (shape !== 'box') {
      this.ring(x, z, radius, color, 2.5 * px, 0.9);
      this.disc(x, z, radius, color, 0.16, undefined, 0.35);
      return;
    }
    const x0 = from ? Math.min(from.x, x) : x - 1, x1 = from ? Math.max(from.x, x) : x + 1, z0 = from ? Math.min(from.z, z) : z - 1, z1 = from ? Math.max(from.z, z) : z + 1, w = 2.5 * px, line = [];
    for (const [ax, az, bx, bz] of [[x0, z0, x1, z0], [x1, z0, x1, z1], [x1, z1, x0, z1], [x0, z1, x0, z0]]) {
      const n = Math.max(1, Math.ceil(Math.hypot(bx - ax, bz - az) / 2));
      for (let i = 0; i < n; i++) line.push([lerp(ax, bx, i / n), lerp(az, bz, i / n)]);
    }
    const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2, k = 1 + 2 * w / Math.max(x1 - x0, 2), m = 1 + 2 * w / Math.max(z1 - z0, 2);
    this.strip(line.map(([u, v]) => { const y = this.height(u, v); return [u, v, y, cx + (u - cx) * k, cz + (v - cz) * m, y]; }), color, 0.95, 0.95, true);
    if (!from) return;
    const step = CELL * Math.ceil(Math.max(x1 - x0, z1 - z0) / 160), cuts = (a, b) => { const out = [a]; for (let q = (Math.floor(a / step) + 1) * step; q < b; q += step) out.push(q); return [...out, b]; };
    const us = cuts(x0, x1), vs = cuts(z0, z1);                    // a veil over the area, along the grid of the land
    for (let i = 1; i < us.length; i++) this.strip(vs.map((v) => [us[i - 1], v, this.height(us[i - 1], v), us[i], v, this.height(us[i], v)]), color, 0.16, 0.16);
  }

  /** A rounded frame on the ground, road or deck round the selected thing. */
  outline({ x, y, z, h, model: { item: { min, max } } }, px) {
    const gap = Math.max(0.5, 5 * px), w = 3 * px, r = Math.max(1, 9 * px), c = Math.cos(h), s = Math.sin(h), rows = [];
    const { world, network } = this.game, on = (u, v) => { const land = world.top(u, v); return Math.max(land, network.deckAt(u, v, y) ?? land) + 0.2; };
    for (const [u, v, turn] of [[max[0], max[2], 0], [min[0], max[2], 1], [min[0], min[2], 2], [max[0], min[2], 3]]) for (let i = 0; i <= 8; i++) {
      const a = (turn + i / 8) * Math.PI / 2, ca = Math.cos(a), sa = Math.sin(a);
      const at = (d) => { const p = u + (turn % 3 ? -1 : 1) * (gap - r) + ca * d, q = v + (turn < 2 ? 1 : -1) * (gap - r) + sa * d; return [x + c * p + s * q, z - s * p + c * q]; };
      const inner = at(r), outer = at(r + w);
      rows.push([...inner, on(...inner), ...outer, on(...outer)]);
    }
    this.strip(rows, WHITE, 0.95, 0.95, true);
  }

  /** The course of a track, with drop lines where it is high above the ground. */
  ribbon(t, color, alpha, px) {
    const w = Math.max(t.type.width / 2 + 0.4, 3 * px), p = {}, n = Math.max(2, Math.ceil(t.length / 2)), rows = [], land = (x, z) => this.game.world.top(x, z);
    for (let i = 0; i <= n; i++) {
      t.at(i / n * t.length, p);
      const c = Math.cos(p.h), s = Math.sin(p.h);
      rows.push([p.x - s * w, p.z - c * w, p.y + 0.3, p.x + s * w, p.z + c * w, p.y + 0.3]);
    }
    this.strip(rows, color, alpha, alpha);
    const thin = 1.1 * px;
    for (const k of [0, 3]) this.strip(rows.map((r) => { const dx = r[3] - r[0], dz = r[4] - r[1], l = Math.hypot(dx, dz) || 1, m = k ? -1 : 1; return [r[k], r[k + 1], r[k + 2], r[k] + dx / l * m * thin * 1.6, r[k + 1] + dz / l * m * thin * 1.6, r[k + 2]]; }), color, Math.min(1, alpha * 3), Math.min(1, alpha * 3));
    for (let i = 0; i <= n; i += 4) {
      const r = rows[i], x = (r[0] + r[3]) / 2, z = (r[1] + r[4]) / 2, low = land(x, z);
      if (r[2] - low < DECK + 0.4) continue;
      const { azimuth: a } = this.game.view.now, dx = -Math.sin(a) * thin, dz = Math.cos(a) * thin;
      this.strip([[x - dx, z - dz, r[2], x + dx, z + dz, r[2]], [x - dx, z - dz, low, x + dx, z + dz, low]], color, 0.6, 0.6);
    }
  }

  #fill() {
    const { geometry: g } = this.mesh, n = this.P.length / 3, m = this.I.length;
    if (n > this.room || m > this.room * 6) {
      this.room = Math.ceil(Math.max(n, m / 6) * 1.5);
      g.dispose();
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(this.room * 3), 3).setUsage(THREE.DynamicDrawUsage));
      g.setAttribute('tint', new THREE.BufferAttribute(new Float32Array(this.room * 4), 4).setUsage(THREE.DynamicDrawUsage));
      g.setIndex(new THREE.BufferAttribute(new Uint32Array(this.room * 6), 1).setUsage(THREE.DynamicDrawUsage));
    }
    g.attributes.position.array.set(this.P); g.attributes.tint.array.set(this.T); g.index.array.set(this.I);
    g.attributes.position.needsUpdate = g.attributes.tint.needsUpdate = g.index.needsUpdate = true;
    g.setDrawRange(0, m);
  }
}
