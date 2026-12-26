// What machines that work on the spot share: curves to move joints along, the geometry of digging arms, the free part of
// the circle round a machine, and loose things (loads, heaps) that belong to a machine but do not hang on it.
//
// Arms are worked out in their own plane: x metres ahead of the slew axis, y metres above the slew ring, angles in degrees.
import * as THREE from 'three';
import { clamp } from '../util.js';
import { topAt } from '../footprint.js';
import { SURFACES } from '../world.js';

const D = Math.PI / 180, m4 = new THREE.Matrix4(), v3 = new THREE.Vector3();

// ---------------------------------------------------------------- curves
/** A value over time through given keys: smooth, never overshooting, at rest at both ends and wherever it turns back. */
export class Curve {
  constructor(value, time = 0) { this.t = [time]; this.v = [value]; this.m = null; }
  to(time, value) { this.t.push(Math.max(time, this.t.at(-1) + 0.01)); this.v.push(value); return this; }
  get end() { return this.t.at(-1); }
  get last() { return this.v.at(-1); }

  #tangents() {
    const { t, v } = this, n = t.length, m = this.m = new Array(n).fill(0);
    for (let i = 1; i < n - 1; i++) {
      const h0 = t[i] - t[i - 1], h1 = t[i + 1] - t[i], d0 = (v[i] - v[i - 1]) / h0, d1 = (v[i + 1] - v[i]) / h1;
      if (d0 * d1 > 0) m[i] = 3 * (h0 + h1) / ((2 * h1 + h0) / d0 + (h1 + 2 * h0) / d1);
    }
  }
  at(time) {
    const { t, v } = this, n = t.length;
    if (time <= t[0]) return v[0];
    if (time >= t[n - 1]) return v[n - 1];
    if (!this.m) this.#tangents();
    let i = 0;
    while (t[i + 1] < time) i++;
    const h = t[i + 1] - t[i], u = (time - t[i]) / h, w = 1 - u;
    return w * w * ((1 + 2 * u) * v[i] + u * h * this.m[i]) + u * u * ((3 - 2 * u) * v[i + 1] - w * h * this.m[i + 1]);
  }
}

/** Brings a joint to a goal at a steady speed, with a gentle start and stop. */
export class Glide {
  constructor(joint, speed, ease = 2) { this.joint = joint; this.speed = speed; this.pull = speed / ease; this.v = 0; }
  /** One step; true when it has arrived. */
  step(dt, goal, speed = this.speed) {
    const { joint } = this, error = clamp(goal, joint.min, joint.max) - joint.value;
    if (Math.abs(error) < 0.01 && Math.abs(this.v) < this.pull * 0.1 + 0.01) { this.v = 0; return true; }
    const want = Math.sign(error) * Math.min(speed, Math.sqrt(2 * this.pull * Math.abs(error)));
    this.v += clamp(want - this.v, -this.pull * dt * 1.5, this.pull * dt * 1.5);
    const move = this.v * dt;
    joint.set(clamp(joint.value + (Math.abs(move) > Math.abs(error) && move * error > 0 ? error : move), joint.min, joint.max));
    return false;
  }
}

// ---------------------------------------------------------------- arms
/** The front of an excavator, shovel or handler: boom + stick + bucket, or handle + crowd.  `solve` gives joint values. */
export class Arm {
  constructor(model) {
    const J = model.joints, P = model.points;
    this.model = model;
    this.yaw = J.slew ?? J.turret;
    this.kind = J.crowd ? 'crowd' : J.bucket && P.bucket !== undefined ? 'bucket' : 'plumb';
    this.joints = this.kind === 'crowd' ? { stick: J.stick, crowd: J.crowd } : { boom: J.boom, stick: J.stick, ...(J.bucket && { bucket: J.bucket }) };
    const tip = P.teeth ?? P.tip, all = [this.yaw, ...Object.values(this.joints)];
    // measure it stretched out flat
    const before = all.map((j) => j.value);
    for (const j of all) if (j.turns) j.set(0);
    model.rig.updateFollowers();
    const inverse = new THREE.Matrix4().copy(this.yaw.node.matrixWorld).invert();
    const at = (node) => { v3.setFromMatrixPosition(node.matrixWorld).applyMatrix4(inverse); return { x: v3.x, y: v3.y, z: v3.z }; };
    const tool = this.kind === 'bucket' ? J.bucket.node : this.kind === 'crowd' ? J.crowd.node : tip.parent;
    const p0 = at(this.kind === 'crowd' ? J.stick.node : J.boom.node), p1 = at(J.stick.node), p2 = at(tool), p3 = at(tip);
    this.foot = p0;
    this.side = p2.z;                 // the arm's plane lies beside the slew axis
    const link = (a, b) => [Math.hypot(b.x - a.x, b.y - a.y), Math.atan2(b.y - a.y, b.x - a.x) / D];
    [this.L1, this.a1] = link(p0, p1);
    [this.L2, this.a2] = link(p1, p2);
    [this.L3, this.a3] = link(p2, p3);
    this.end = [p3.x - p2.x, p3.y - p2.y];
    this.crowd0 = J.crowd?.value;
    this.handle = [p2.x - p1.x, p2.y - p1.y];
    this.tool = tool;
    this.width = 1;
    this.profile = this.#outline(tool, inverse, p2);
    this.reach = this.kind === 'crowd' ? p1.x + this.handle[0] + this.end[0] + J.crowd.max - J.crowd.value : p0.x + this.L1 + this.L2 + this.L3 * 0.6;
    this.deck = this.yaw.node.position.y;
    all.forEach((j, i) => j.set(before[i]));
  }

  /** The tool from the side: its outermost points, relative to its hinge. */
  #outline(tool, inverse, hinge) {
    const { model } = this, points = [];
    let lo = Infinity, hi = -Infinity;
    for (const { node, geometry } of model.parts) {
      let inside = false;
      for (let n = node; n; n = n.parent) if (n === tool) inside = true;
      if (!inside) continue;
      const p = model.kit.geometry(geometry).attributes.position;
      m4.multiplyMatrices(inverse, node.matrixWorld);
      for (let i = 0; i < p.count; i++) {
        v3.fromBufferAttribute(p, i).applyMatrix4(m4);
        points.push([v3.x - hinge.x, v3.y - hinge.y]);
        lo = Math.min(lo, v3.z); hi = Math.max(hi, v3.z);
      }
    }
    if (points.length) this.width = hi - lo;
    const out = [];
    for (let k = 0; k < 20; k++) {
      const c = Math.cos(k * 18 * D), s = Math.sin(k * 18 * D);
      let best = null, far = -Infinity;
      for (const q of points) if (c * q[0] + s * q[1] > far) { far = c * q[0] + s * q[1]; best = q; }
      if (best && !out.includes(best)) out.push(best);
    }
    return out;
  }

  /** Joint values that bring the teeth to x, y with the bucket at `attack` degrees (hinge to teeth; 0 ahead, -90 down).
   *  `miss`: how far the joints are out of their range, 0 = it can be done. */
  solve(x, y, attack) {
    const J = this.joints, out = { attack, miss: 0 };
    const put = (name, value) => { const j = J[name], v = clamp(value, j.min, j.max); out.miss += Math.abs(v - value) * (j.turns ? 1 : 20); out[name] = v; };
    const px = x - this.foot.x, py = y - this.foot.y;
    if (this.kind === 'crowd') {
      const h = this.handle[1] + this.end[1], along = Math.sqrt(Math.max(0, px * px + py * py - h * h));
      put('crowd', this.crowd0 + along - this.handle[0] - this.end[0]);
      put('stick', (Math.atan2(py, px) - Math.atan2(h, along)) / D);
      out.attack = out.stick;
      return out;
    }
    const k = (attack + this.a3) * D, plumb = this.kind === 'plumb';
    const wx = px - (plumb ? this.end[0] : this.L3 * Math.cos(k)), wy = py - (plumb ? this.end[1] : this.L3 * Math.sin(k));
    const { L1, L2 } = this, d2 = wx * wx + wy * wy, cos = (d2 - L1 * L1 - L2 * L2) / (2 * L1 * L2);
    if (Math.abs(cos) > 1) out.miss += 50 * (Math.abs(cos) - 1) + 0.5;
    const e = -Math.acos(clamp(cos, -1, 1));
    const boom = (Math.atan2(wy, wx) - Math.atan2(L2 * Math.sin(e), L1 + L2 * Math.cos(e))) / D - this.a1;
    put('boom', boom);
    put('stick', e / D - this.a2 + this.a1);
    if (J.bucket) {
      const { min, max } = J.bucket, value = (plumb ? 0 : attack) - out.boom - out.stick, middle = Number.isFinite(min + max) ? (min + max) / 2 : 0;
      put('bucket', value - 360 * Math.round((value - middle) / 360));
    }
    return out;
  }

  /** The same with the nearest attack that works, up to `most` degrees away. */
  best(x, y, attack, most = 60) {
    let best = this.solve(x, y, attack);
    if (this.kind !== 'bucket') return best;
    for (let off = 5; off <= most && best.miss > 0.5; off += 5) {
      for (const s of [off, -off]) { const p = this.solve(x, y, attack + s); if (p.miss < best.miss - 0.5) best = p; }
    }
    return best;
  }

  /** Calls fn(x, y) for the outline of the tool in a pose whose teeth are at x, y. */
  outline(x, y, pose, fn) {
    const a = this.kind === 'plumb' ? 0 : (this.kind === 'crowd' ? pose.stick : pose.attack) * D, c = Math.cos(a), s = Math.sin(a), [ex, ey] = this.end;
    for (const [px, py] of this.profile) { const u = px - ex, w = py - ey; fn(x + c * u - s * w, y + s * u + c * w); }
  }

  /** World position of a point of the arm's plane with the slew at `yaw` degrees. */
  world(x, y, yaw, out = new THREE.Vector3()) {
    const c = Math.cos(yaw * D), s = Math.sin(yaw * D), z = this.side, { node } = this.yaw;
    return out.set(x * c + z * s, y, -x * s + z * c).add(node.position).applyMatrix4(node.parent.matrixWorld);
  }
  /** Height of the ground at x ahead with the slew at `yaw`, measured like y. */
  ground(game, x, yaw) {
    const p = this.world(x, 0, yaw, v3), k = this.yaw.node.parent.matrixWorld.elements[5];
    return (game.ground(p.x, p.z, p.y) - p.y) / k;
  }
  /** Slew angle and x, y of a point in the world. */
  locate(point) {
    const { node } = this.yaw, p = v3.copy(point).applyMatrix4(m4.copy(node.parent.matrixWorld).invert()).sub(node.position);
    const r = Math.max(Math.hypot(p.x, p.z), Math.abs(this.side) + 0.01);
    return { yaw: (Math.atan2(-p.z, p.x) + Math.asin(this.side / r)) / D, x: Math.sqrt(r * r - this.side * this.side), y: p.y };
  }
}

// ---------------------------------------------------------------- the surroundings
/** Radius of the part of a machine that does not turn with `joint`, about the slew axis. */
export function baseRadius(model, joint) {
  let r = 1;
  for (const { node, geometry } of model.parts) {
    let turns = false;
    for (let n = node; n; n = n.parent) if (n === joint.node) turns = true;
    if (turns) continue;
    const g = model.kit.records[geometry];
    r = Math.max(r, Math.abs(node.position.x + g.min[0]), Math.abs(node.position.x + g.max[0]));
  }
  return r;
}

/** Radius of the circle that the back of the slewing part sweeps: counterweight and corners of the house. */
export function tailRadius(model, joint) {
  let r = 0;
  model.root.updateMatrixWorld(true);
  const inverse = new THREE.Matrix4().copy(joint.node.matrixWorld).invert();
  for (const { node, geometry } of model.parts) {
    let turns = false;
    for (let n = node; n; n = n.parent) if (n === joint.node) turns = true;
    if (!turns) continue;
    const { min, max } = model.kit.records[geometry];
    m4.multiplyMatrices(inverse, node.matrixWorld);
    for (let i = 0; i < 8; i++) {
      v3.set(i & 1 ? max[0] : min[0], i & 2 ? max[1] : min[1], i & 4 ? max[2] : min[2]).applyMatrix4(m4);
      if (v3.x < 0) r = Math.max(r, Math.hypot(v3.x, v3.z));
    }
  }
  return r;
}

const SETTLED = new Set(['digger', 'crane', 'boom', 'drill', 'gantry']);

/** Things that stand about within `reach` metres: returns a function (x, z) -> height of their tops, or -Infinity. */
export function surroundings(actor, reach) {
  const { game } = actor, near = [];
  for (const a of game.actors.values()) {
    if (a === actor || a.held) continue;
    const { min, max } = a.model.item, size = Math.hypot(Math.max(-min[0], max[0]), Math.max(-min[2], max[2]));
    if (Math.hypot(a.x - actor.x, a.z - actor.z) > reach + size) continue;
    if (!a.drives) near.push({ a, f: a.footprint, x: a.x, z: a.z, h: a.h, y: a.y });
    else if (SETTLED.has(a.entry.brain)) near.push({ a, x: a.x, z: a.z, y: a.y + a.model.size.y, r: a.mover.width * 0.9 });
  }
  const top = (x, z) => {
    let y = -Infinity;
    for (const n of near) y = Math.max(y, n.f ? n.y + topAt(n.f, n.x, n.z, n.h, x, z) : Math.hypot(x - n.x, z - n.z) < n.r ? n.y : -Infinity);
    return y;
  };
  top.near = near;
  return top;
}

const BINS = 72;
/** The free part of the circle round a slewing machine, as [from, to] in degrees of its slew joint, nearest to `about`.
 *  blocked(yaw) tells whether the arm would touch something there. */
export function sector(joint, about, blocked) {
  const free = Array.from({ length: BINS }, (_, i) => !blocked(i * 360 / BINS)), at = (d) => free[((Math.round(d / 5) % BINS) + BINS) % BINS];
  const limit = (d) => d >= joint.min && d <= joint.max;
  if (free.every(Boolean) && joint.min === -Infinity) return [about - 180, about + 180];
  let start = null;
  for (let off = 0; off <= 180 && start === null; off += 5) for (const s of [off, -off]) if (start === null && limit(about + s) && at(about + s)) start = about + s;
  if (start === null) return [Math.max(joint.min, about - 15), Math.min(joint.max, about + 15)];                  // hemmed in: just a nudge
  let lo = start, hi = start;
  while (hi - lo < 360 && at(hi + 5) && limit(hi + 5)) hi += 5;
  while (hi - lo < 360 && at(lo - 5) && limit(lo - 5)) lo -= 5;
  return [lo, hi];
}

// ---------------------------------------------------------------- loose things
/** Geometry of the kit placed in the world by hand: `node` is an Object3D of its own.  Call sync() after moving it. */
export class Prop {
  /** `parts`: [{ geometry, matrix }], matrices relative to `node`. */
  constructor(kit, parts, scheme) {
    this.kit = kit;
    this.node = new THREE.Object3D();
    this.parts = parts.map(({ geometry, matrix }) => ({ id: kit.instance(geometry, scheme), matrix }));
    this.min = new THREE.Vector3(Infinity, Infinity, Infinity);
    this.max = new THREE.Vector3(-Infinity, -Infinity, -Infinity);
    const box = new THREE.Box3();
    for (const { geometry, matrix } of parts) { box.copy(kit.geometry(geometry).boundingBox).applyMatrix4(matrix); this.min.min(box.min); this.max.max(box.max); }
  }
  /** A whole kit item. */
  static item(kit, spec, scheme) {
    const world = [], parts = [];
    kit.item(spec).nodes.forEach((n, i) => {
      const m = new THREE.Matrix4().compose(new THREE.Vector3(...n.t), new THREE.Quaternion(...(n.q ?? [0, 0, 0, 1])), new THREE.Vector3(...(n.s ?? [1, 1, 1])));
      world[i] = n.parent === undefined ? m.identity() : m.premultiply(world[n.parent]);
      if (n.geo !== undefined) parts.push({ geometry: n.geo, matrix: world[i] });
    });
    return new Prop(kit, parts, scheme);
  }
  sync() {
    this.node.updateMatrixWorld(true);
    for (const { id, matrix } of this.parts) this.kit.batch.setMatrixAt(id, m4.multiplyMatrices(this.node.matrixWorld, matrix));
  }
  hide() { m4.makeScale(0, 0, 0); for (const { id } of this.parts) this.kit.batch.setMatrixAt(id, m4); }
  dispose() { for (const { id } of this.parts) this.kit.batch.deleteInstance(id); this.parts = []; }
}

/** Kit item that looks like a heap of whatever the ground is made of, or null. */
export function heapFor(game, x, z, kind = SURFACES[game.world.surfaceAt(x, z)]) {
  const { catalog } = game;
  const name = { coal: 'coal', sand: 'sand', gravel: 'gravel', rock: 'gravel', concrete: 'gravel', paving: 'sand' }[kind] ?? 'sand';
  return (catalog.get(`cargo-pile-${name}-4`) ?? [...catalog.values()].find((e) => e.id.startsWith('cargo-pile')))?.item ?? null;
}
