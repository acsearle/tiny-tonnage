// Moves a wheeled or tracked machine over the ground: rigid, articulated or towing.
//
//   follow(points, back)     take a path [[x, z], ...] that starts at `front` (or at `rear` when backing up)
//   extend(points)           add to its end
//   drive(dt, speed, ...)    one step along it: slows down for bends and for the end
//   retrace(dt, speed)       back up exactly the way it came, trailers and all
//   reverse(dt, speed, bend) back up freely;  pivot(dt, heading): turn on the spot (crawlers, transporters)
//   place(x, z, h, y), settle(dt)
//
// The leading axle is kept on the path and everything behind is dragged.  A machine whose leading wheels do not steer
// (a car backing up, a forklift going forwards) points along the path instead.
import * as THREE from 'three';
import { clamp, wrap } from './util.js';

const rad = Math.PI / 180;
const SIDEWAYS = 1.7;                 // m/s2 in a bend
const TRAIL = 160, GAP = 0.5;         // the way it came: so many poses, so many metres apart

export class Mover {
  constructor(actor) {
    this.actor = actor;
    this.speed = 0;                   // m/s along the path, now
    this.points = [];                 // the path: [x, z, metres from its start, speed limit]
    this.at = 0;                      // the leading axle is between points[at] and points[at + 1],
    this.s = 0;                       // this many metres from the start of the path
    this.back = false;
    const U = this.units = units(actor.model), { front, rear } = U[0];
    this.wheelbase = Math.max(0.5, front - rear);
    this.width = Math.min(actor.model.size.z, 9);
    this.nose = U[0].max - front;                   // bumper ahead of the front axle
    this.length = actor.model.size.x;
    this.rearLength = U.length > 1 ? U.at(-1).drag : 0;
    this.tail = U.length > 1 ? -U.at(-1).min - U.at(-1).drag : rear - U[0].min;      // body behind the last axle
    this.towing = U.some((u) => u.joint?.node.name.startsWith('hitch'));
    const { knuckles } = actor.model, x = (node) => { let d = 0; for (let n = node; n.parent; n = n.parent) d += n.position.x; return d; };
    this.steered = knuckles.map((node) => ({ node, x: x(node) }));
    this.rearSteer = knuckles.length > 0 && this.steered.every((k) => k.x < (front + rear) / 2);
    this.fixed = this.rearSteer ? front : rear;     // the axle that does not steer
    this.bend = 0;                    // radians per metre, now, smoothed
    this.turning = 0;                 // radians per second, on the spot
    this.sweep = null;                // [x, z, r]: the ground that it needs while it turns on the spot; others keep out of it (traffic.js)
    this.lift = null;                 // smoothed height and tilt
    this.deck = null;                 // (x, z) => height of a ramp of a building that it is on, or null: only who drives there knows of it (haul.js)
    this.trail = new Float32Array(TRAIL * (2 + U.length));
    this.place(actor.x, actor.z, actor.h, actor.y);
  }

  /** Stand at x, z facing h, everything in line.  `y`: about how high, on or under a bridge; without it as high as possible. */
  place(x, z, h, y = null) {
    const { actor } = this;
    actor.x = x; actor.z = z; actor.h = h; actor.y = y;
    this.stop();
    this.trailEnd = this.trailLength = 0;
    this.sinceTrail = 0;
    this.lift = null;
    for (const u of this.units) if (u.joint) u.joint.set(clamp(0, u.joint.min, u.joint.max));
    this.#chain();
    this.settle(1);
  }
  stop() { this.points = []; this.at = 0; this.s = 0; this.speed = this.turning = 0; this.sweep = null; }

  /** World position of the front axle, and of the last one. */
  get front() { const { actor } = this, f = this.units[0].front; return [actor.x + Math.cos(actor.h) * f, actor.z - Math.sin(actor.h) * f]; }
  get rear() {
    const { actor, units: U } = this, u = U.at(-1), r = U[0].rear;
    return u.joint ? [u.ax, u.az] : [actor.x + Math.cos(actor.h) * r, actor.z - Math.sin(actor.h) * r];
  }
  /** Heading of the last unit. */
  get rearHeading() { let h = this.actor.h; for (const u of this.units) if (u.joint) h += u.joint.value * rad; return h; }

  follow(points, back = false) {
    this.back = back;
    this.at = 0; this.s = 0;
    this.points = [];
    this.#add(back ? this.rear : this.front);
    for (const p of points) this.#add(p);
  }
  extend(points) {
    if (!this.points.length) return void this.follow(points);
    if (this.at > 150) { this.points.splice(0, this.at); this.at = 0; }
    for (const p of points) this.#add(p);
  }
  #add([x, z]) {
    const P = this.points, b = P.at(-1);
    if (!b) return void P.push([x, z, 0, 99]);
    const l = Math.hypot(x - b[0], z - b[1]);
    if (l < 0.05) return;
    P.push([x, z, b[2] + l, 99]);
    const a = P[P.length - 3];
    if (!a) return;
    const turn = Math.abs(wrap(Math.atan2(-(z - b[1]), x - b[0]) - Math.atan2(-(b[1] - a[1]), b[0] - a[0])));
    b[3] = Math.max(1.3, Math.sqrt(SIDEWAYS * Math.min(4, (l + b[2] - a[2]) / 2) / Math.max(turn, 1e-4)));
  }
  /** Forget the path beyond metre s. */
  cut(s) { while (this.points.length > this.at + 2 && this.points.at(-1)[2] > s + 0.01) this.points.pop(); }
  /** After backing up along the way it came: go on along the old path { points, s }. */
  resume({ points, s }) {
    const rest = points.filter((p) => p[2] > s + 1), [x, z] = this.front;
    this.back = false;
    this.at = 0;
    this.points = rest.length ? [[x, z, rest[0][2] - Math.hypot(rest[0][0] - x, rest[0][1] - z), 99], ...rest] : [];
    this.s = rest.length ? this.points[0][2] : 0;
  }
  /** Leave the path here and come back to it `join` metres from its start.  Returns how much longer it became. */
  detour(points, join) {
    const rest = this.points.filter((p) => p[2] > join + 0.5), old = rest[0]?.[2], s = this.s;
    this.points = [];
    this.at = 0;
    const [x, z] = this.front;
    this.points.push([x, z, s, 99]);
    for (const p of points) this.#add(p);
    const n = this.points.length;
    for (const p of rest) this.#add(p);
    return rest.length ? this.points[n][2] - old : 0;
  }

  /** Metres left on the path, counted up to `most`. */
  left(most = Infinity) { return this.points.length ? clamp(this.points.at(-1)[2] - this.s, 0, most) : 0; }
  get done() { return this.at >= this.points.length - 1; }

  /** Calls fn(x, z, d) for points on the path ahead of the leading axle; stops when it returns false. */
  ahead(from, to, step, fn) {
    const P = this.points;
    let want = Math.max(0, from);
    for (let i = this.at; i < P.length - 1; i++) {
      const a = P[i], b = P[i + 1], l = b[2] - a[2];
      while (this.s + want <= b[2]) {
        if (want > to) return;
        const k = (this.s + want - a[2]) / l;
        if (fn(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, want) === false) return;
        want += step;
      }
    }
  }

  /** One step along the path at up to `target` m/s.  Slows for bends and, unless `through`, for the end of the path.
   *  Returns the distance moved. */
  drive(dt, target, { through = false, acceleration = 1.6 } = {}) {
    if (this.done) { this.speed = 0; this.settle(dt); return 0; }
    const P = this.points, brake = 1.4 * acceleration, left = this.left();
    let v = target;
    for (let i = this.at + 1; i < P.length - 1; i++) {
      const d = P[i][2] - this.s;
      if (d > 2 + this.speed * this.speed / brake) break;
      v = Math.min(v, Math.sqrt(P[i][3] ** 2 + 2 * brake * d));
    }
    if (!through) v = Math.min(v, Math.sqrt(2 * brake * left) + 0.12);
    this.#accelerate(dt, v, acceleration);
    if (left < 1e-3) { this.at = P.length - 1; this.s = P.at(-1)[2]; }                // rounding: the last hair's breadth counts as driven
    const ds = Math.min(this.speed * dt, left);
    if (ds < 1e-6 || this.done) { this.settle(dt); return 0; }
    this.s += ds;
    while (!this.done && this.s >= P[this.at + 1][2]) this.at++;
    const a = P[Math.min(this.at, P.length - 2)], b = P[Math.min(this.at, P.length - 2) + 1], k = Math.min(1, (this.s - a[2]) / (b[2] - a[2]));
    const x = a[0] + (b[0] - a[0]) * k, z = a[1] + (b[1] - a[1]) * k, h = Math.atan2(-(b[1] - a[1]), b[0] - a[0]), before = this.actor.h;
    if (this.back) this.#rearTo(x, z, h, ds); else this.#frontTo(x, z, h, ds);
    this.#moved(this.back ? -ds : ds, before);
    this.settle(dt);
    return ds;
  }
  #accelerate(dt, v, a) { this.speed = Math.max(0, this.speed + clamp(v - this.speed, -3 * a * dt, a * dt)); }

  /** Back up `target` m/s (negative: creep forwards), turning by `bend` radians per metre.  Rear units slowly straighten. */
  reverse(dt, target, bend = 0) {
    const { actor } = this, before = actor.h, [rx, rz] = this.#point(this.fixed);
    this.speed += clamp(target - this.speed, -4 * dt, (target < 0 ? 4 : 1.2) * dt);
    const ds = this.speed * dt;
    actor.h = wrap(actor.h + bend * ds);
    this.#stand(this.fixed, rx - Math.cos(actor.h) * ds, rz + Math.sin(actor.h) * ds);
    for (const u of this.units) if (u.joint) u.joint.set(clamp(u.joint.value * (1 - 0.06 * ds), u.joint.min, u.joint.max));
    this.#chain();
    this.trailLength = 0;
    this.#moved(-ds, before);
    this.settle(dt);
    return ds;
  }

  /** Metres that retrace() can go back. */
  get past() { return this.trailLength * GAP; }

  /** Back up along the way it came.  Returns the distance moved: 0 at the end of the memory. */
  retrace(dt, target) {
    const { actor, units: U, trail: T } = this, n = 2 + U.length, before = actor.h;
    this.#accelerate(dt, Math.min(target, 0.3 + Math.sqrt(2 * this.past)), 1.2);
    let ds = this.speed * dt, x = actor.x, z = actor.z;
    if (!this.trailLength) { this.speed = 0; this.settle(dt); return 0; }
    const moved = ds;
    while (ds > 0 && this.trailLength) {
      const k = ((this.trailEnd - 1 + TRAIL) % TRAIL) * n, dx = T[k] - x, dz = T[k + 1] - z, l = Math.hypot(dx, dz), f = l > ds ? ds / l : 1;
      x += dx * f; z += dz * f;
      actor.h = wrap(actor.h + wrap(T[k + 2] - actor.h) * f);
      for (let i = 1; i < U.length; i++) U[i].joint.set(U[i].joint.value + (T[k + 2 + i] - U[i].joint.value) * f);
      ds -= l;
      if (f === 1) { this.trailEnd = (this.trailEnd - 1 + TRAIL) % TRAIL; this.trailLength--; }
    }
    actor.x = x; actor.z = z;
    this.#chain();
    this.sinceTrail = 0;
    this.#moved(-moved, before);
    this.settle(dt);
    return moved;
  }
  #remember(ds) {
    if ((this.sinceTrail += ds) < GAP) return;
    this.sinceTrail = 0;
    const { actor, units: U, trail: T } = this, k = this.trailEnd * (2 + U.length);
    T[k] = actor.x; T[k + 1] = actor.z; T[k + 2] = actor.h;
    for (let i = 1; i < U.length; i++) T[k + 2 + i] = U[i].joint.value;
    this.trailEnd = (this.trailEnd + 1) % TRAIL;
    this.trailLength = Math.min(TRAIL, this.trailLength + 1);
  }

  /** Turn on the spot, about the point `about` ahead of the origin, at up to `rate` (0: come to rest), gathering and losing speed by `ease` radians
   *  per second squared.  Returns whether it faces `heading`. */
  pivot(dt, heading, rate = 0.5, { about = 0, ease = 0.3 } = {}) {
    const { actor } = this, d = wrap(heading - actor.h), want = Math.sign(d) * Math.min(rate, Math.sqrt(2 * ease * Math.abs(d)) + 0.005), [x, z] = this.#point(about);
    const most = (Math.abs(want) < Math.abs(this.turning) ? 2 : 1) * ease * dt;
    this.turning += clamp(want - this.turning, -most, most);
    const step = this.turning * dt, there = Math.abs(d) < 0.004 || step * d > 0 && Math.abs(step) >= Math.abs(d);
    actor.h = wrap(actor.h + (there ? d : step));
    this.#stand(about, x, z);
    if (there) this.turning = 0;
    this.speed = 0;
    this.trailLength = 0;
    this.#chain();
    this.settle(dt);
    return there;
  }

  #point(x) { const { actor } = this; return [actor.x + Math.cos(actor.h) * x, actor.z - Math.sin(actor.h) * x]; }
  /** Put the point `x` ahead of the origin at px, pz. */
  #stand(x, px, pz) { const { actor } = this; actor.x = px - Math.cos(actor.h) * x; actor.z = pz + Math.sin(actor.h) * x; }

  #frontTo(x, z, heading, ds) {
    const { actor, units: U } = this, { front, rear } = U[0];
    if (this.rearSteer) actor.h = wrap(actor.h + wrap(heading - actor.h) * (1 - Math.exp(-ds / 1.5)));
    else { const [rx, rz] = this.#point(rear); actor.h = Math.atan2(-(z - rz), x - rx); }
    this.#stand(front, x, z);
    let px = actor.x, pz = actor.z, ph = actor.h;
    for (let i = 1; i < U.length; i++) {
      const u = U[i], hx = px + Math.cos(ph) * u.hitch, hz = pz - Math.sin(ph) * u.hitch;
      const value = clamp(wrap(Math.atan2(-(hz - u.az), hx - u.ax) - ph) / rad, u.joint.min, u.joint.max);
      u.joint.set(value);
      ph += value * rad;
      px = hx; pz = hz;
      u.ax = hx - Math.cos(ph) * u.drag; u.az = hz + Math.sin(ph) * u.drag;
    }
    this.#remember(ds);
  }

  #rearTo(x, z, heading, ds) {
    const { actor, units: U } = this, { front, rear } = U[0], u = U[1];
    this.trailLength = 0;
    if (u) {                                        // articulated steering: the rear unit leads, the front one is dragged
      let [hx, hz] = this.#point(u.hitch);
      const [fx, fz] = this.#point(front), rh = Math.atan2(-(hz - z), hx - x);
      hx = x + Math.cos(rh) * u.drag; hz = z - Math.sin(rh) * u.drag;
      actor.h = Math.atan2(-(fz - hz), fx - hx);
      const value = clamp(wrap(rh - actor.h) / rad, u.joint.min, u.joint.max);
      actor.h = wrap(rh - value * rad);
      u.joint.set(value);
      this.#stand(u.hitch, hx, hz);
      u.ax = x; u.az = z;
    } else if (this.rearSteer) {
      const [fx, fz] = this.#point(front);
      actor.h = Math.atan2(-(fz - z), fx - x);
      this.#stand(rear, x, z);
    } else {
      actor.h = wrap(actor.h + wrap(heading + Math.PI - actor.h) * (1 - Math.exp(-ds / 1.5)));
      this.#stand(rear, x, z);
    }
  }
  /** Work out where the axles of the rear units are from the joints. */
  #chain() {
    let px = this.actor.x, pz = this.actor.z, ph = this.actor.h;
    for (const u of this.units) {
      if (!u.joint) continue;
      px += Math.cos(ph) * u.hitch; pz -= Math.sin(ph) * u.hitch;
      ph += u.joint.value * rad;
      u.ax = px - Math.cos(ph) * u.drag; u.az = pz + Math.sin(ph) * u.drag;
    }
  }
  /** Turn the wheels.  ds: metres, negative backwards. */
  #moved(ds, before) {
    if (!ds) return;
    const { model } = this.actor, far = Math.abs(ds);
    for (const w of model.wheels) w.node.rotation.z -= ds / w.radius;
    for (const d of this.units.drums) d.joint.set((d.joint.value - ds / d.radius / rad) % 360);
    this.bend += (wrap(this.actor.h - before) / ds - this.bend) * (1 - Math.exp(-far / 0.7));
    for (const k of this.steered) k.node.rotation.y = clamp(Math.atan(this.bend * (k.x - this.fixed)), -0.75, 0.75);
  }

  /** Stand on the ground: height, pitch and roll from the ground under the wheels; trailers follow the slope by themselves. */
  settle(dt) {
    const { actor, units: U } = this, g = actor.game, now = this.lift;
    // standing still: look at the ground now and then only
    if (now && dt < 1 && this.speed === 0 && now.x === actor.x && now.z === actor.z && now.h === actor.h && (now.rest += 1) % 32) return;
    const { front, rear } = U[0], w = Math.min(this.width, 6) * 0.4, c = Math.cos(actor.h), s = Math.sin(actor.h), m = (front + rear) / 2;
    const ground = (x, z, near) => this.deck?.(x, z) ?? g.footing(x, z, near), at = (u, v) => ground(actor.x + c * u - s * v, actor.z - s * u - c * v, actor.y);
    const a = at(front, 0), b = at(rear, 0), l = at(m, w), r = at(m, -w);
    const pitch = Math.atan2(a - b, front - rear), roll = Math.atan2(l - r, 2 * w), y = a - Math.tan(pitch) * front;
    const k = !now || dt >= 1 ? 1 : 1 - Math.exp(-(6 + 4 * this.speed) * dt), t = this.lift ??= { y, pitch, roll, x: 0, z: 0, h: 0, rest: 0 };
    t.y += (y - t.y) * k; t.pitch += (pitch - t.pitch) * k; t.roll += (roll - t.roll) * k;
    t.x = actor.x; t.z = actor.z; t.h = actor.h;
    if (Math.abs(y - t.y) > 0.01) t.rest = -1;                                      // not there yet: go on in the next step
    actor.y = t.y; actor.pitch = t.pitch; actor.roll = t.roll;
    if (U.length < 2) return;
    let height = actor.y, slope = t.pitch, turned = 0;                    // of the unit in front
    for (let i = 1; i < U.length; i++) {
      const u = U[i], yaw = u.joint.value * rad;
      height += Math.sin(slope) * u.hitch;
      turned += yaw;
      const base = slope * Math.cos(yaw) + t.roll * Math.sin(turned), want = Math.atan2(height - ground(u.ax, u.az, height), u.drag);
      u.slope += (clamp(want - base, -0.2, 0.2) - u.slope) * k;
      u.joint.set(u.joint.value);
      u.joint.node.quaternion.multiply(tip.setFromAxisAngle(RIGHT, u.slope));
      slope = base + u.slope;
    }
  }

  /** Where the leading axle will be after `d` more metres, as far as the path goes; without a path straight on. */
  where(d, out) {
    const P = this.points, [x, z] = this.back ? this.rear : this.front, s = this.s + d;
    let i = this.at;
    while (i < P.length - 2 && P[i + 1][2] < s) i++;
    const a = P[i], b = P[i + 1];
    if (!b || this.done) { const h = this.actor.h; out[0] = x + Math.cos(h) * d; out[1] = z - Math.sin(h) * d; return out; }
    const k = clamp((s - a[2]) / (b[2] - a[2]), 0, 1);
    out[0] = a[0] + (b[0] - a[0]) * k; out[1] = a[1] + (b[1] - a[1]) * k;
    return out;
  }

  /** Circles that cover the machine, or its first `most` units, for other drivers: calls fn(x, z, r). */
  discs(fn, most = 9) {
    let px = this.actor.x, pz = this.actor.z, ph = this.actor.h;
    const r = this.width / 2;
    for (const u of this.units) {
      if (most-- <= 0) return;
      if (u.joint) { px += Math.cos(ph) * u.hitch; pz -= Math.sin(ph) * u.hitch; ph += u.joint.value * rad; }
      const a = u.min + r, b = u.max - r, n = Math.max(1, Math.ceil((b - a) / (r * 1.5))), c = Math.cos(ph), s = Math.sin(ph);
      if (b <= a) fn(px + c * (u.min + u.max) / 2, pz - s * (u.min + u.max) / 2, r);
      else for (let i = 0; i <= n; i++) { const d = a + (b - a) * i / n; fn(px + c * d, pz - s * d, r); }
    }
  }
}
const RIGHT = new THREE.Vector3(0, 0, 1), tip = new THREE.Quaternion(), box = new THREE.Box3();

/** The rigid units of a vehicle, front to back: { front, rear } axles of the first, { joint, hitch, drag } of the others,
 *  { min, max } extent along each unit's own x.  `drums`: roller drums, which turn like wheels. */
function units(model) {
  const chain = ['waist', 'hitch', 'hitch2', 'hitch3', 'hitch4', 'hitch5', 'hitch6'].map((n) => model.joints[n]).filter(Boolean);
  const nodes = [model.root, ...chain.map((j) => j.node)];
  const owner = (node) => { for (let n = node; n; n = n.parent) if (nodes.includes(n)) return n; };
  const inOwner = (node) => { let x = 0; for (let n = node; n && !nodes.includes(n); n = n.parent) x += n.position.x; return x; };     // no turns between them
  const drums = ['drum', 'drum2'].map((n) => model.joints[n]).filter((j) => j?.type === 'pitch').map((joint) => ({ joint, radius: joint.node.position.y }));
  const axles = [...model.wheels.map((w) => w.node), ...drums.map((d) => d.joint.node)];
  model.root.updateMatrixWorld(true);
  const list = nodes.map((node, i) => {
    const wheels = axles.filter((w) => owner(w) === node).map(inOwner);
    let min = Infinity, max = -Infinity;
    const inverse = node.matrixWorld.clone().invert();
    for (const { node: p, geometry } of model.parts) {
      if (owner(p) !== node) continue;
      const g = model.kit.records[geometry];
      box.min.fromArray(g.min); box.max.fromArray(g.max);
      box.applyMatrix4(p.matrixWorld).applyMatrix4(inverse);
      if (box.max.y - box.min.y < 0.02) continue;
      min = Math.min(min, box.min.x); max = Math.max(max, box.max.x);
    }
    return { node, wheels, min: Math.min(min, 0), max: Math.max(max, 0.5), joint: chain[i - 1], slope: 0 };
  });
  const first = list[0], L = model.size.x;
  if (!first.wheels.length) { first.front = L * 0.28; first.rear = list[1] ? list[1].node.position.x : -L * 0.28; }     // crawlers
  else {
    first.front = Math.max(...first.wheels);
    const rear = first.wheels.filter((x) => x < first.front - 1.2);
    first.rear = rear.length ? rear.reduce((a, b) => a + b) / rear.length : list[1] ? list[1].node.position.x : first.front - Math.max(1.5, L * 0.4);
  }
  for (const [i, u] of list.entries()) {
    if (!i) continue;
    u.hitch = u.node.position.x;
    u.drag = Math.max(0.8, u.wheels.length ? -u.wheels.reduce((a, b) => a + b) / u.wheels.length : -u.min * 0.7);
  }
  list.drums = drums;
  return list;
}
