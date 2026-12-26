// Excavators, face shovels, rope shovels and material handlers.  They look for the steepest land within reach and nibble at
// it for ever: reach, dig along the ground, curl, lift while swinging, dump on a truck if one came to be loaded and else on a
// heap beside the machine, swing back.  Every few rounds they track a few metres along the face.
//
//   invite(truck)   for empty trucks (haul.js): a place to be loaded at, { from: [x, z], front: [x, z] }: its front axle comes from
//                   `from` to `front`; or null.  The place is kept for it as long as `guest` is that truck.  The truck says when
//                   it is there with `parked`, and gets every bucket through receive(share)
//
// A round is planned as a whole: each joint gets a curve (arm.js) through the poses of the round, so movements overlap and
// nothing jerks.  The teeth follow the real ground; the outline of the bucket is kept out of it.
import * as THREE from 'three';
import { Arm, Curve, baseRadius, Prop, heapFor, sector, surroundings, tailRadius } from './arm.js';
import { isWay } from '../nav.js';
import { between, clamp, lerp, wrap } from '../util.js';

const D = Math.PI / 180;
const CURVE = 0.32;                   // radians: smaller turns are made while tracking along, larger ones on the spot, which tears up the ground
// how each kind of front holds its bucket, degrees: at the first bite, at the end, while swinging, while dumping
const STYLES = {
  hoe: { carry: -188, dump: -65 },
  shovel: { carry: 32, dump: -62 },
  rope: { carry: 0, dump: 0 },
  grab: { carry: 0, dump: 0 },
};

export class Digger {
  constructor(actor) {
    this.actor = actor;
    this.game = actor.game;
    this.mover = actor.mover;
    this.arm = new Arm(actor.model);
    const { arm } = this, J = actor.model.joints;
    this.style = arm.kind === 'crowd' ? 'rope' : arm.kind === 'plumb' ? 'grab' : J.bucket.min < -90 ? 'hoe' : 'shovel';
    this.hold = STYLES[this.style];
    this.size = arm.kind === 'plumb' ? arm.width * 0.6 : Math.max(arm.L3 || 0, arm.width * 0.8);          // of the bucket, metres
    this.joints = { yaw: arm.yaw, ...arm.joints, ...(J.doors && { doors: J.doors }), ...(J.grab && { grab: J.grab }) };
    this.sound = { engine: 0.3, beep: false };
    this.bones = baseRadius(actor.model, arm.yaw);
    this.tail = Math.max(this.bones, tailRadius(actor.model, arm.yaw));
    if (this.mover) this.mover.discs = (fn) => fn(actor.x, actor.z, this.tail);
    this.inner = this.bones + 0.25 * this.size;
    this.contents = null;
    this.heap = null;
    this.moved();
    this.wait = between(0, 1.5);
  }

  moved() {
    this.curves = null;
    this.trip = null;
    this.stand = null;
    this.rounds = 0;
    this.wait = 0.3;
    this.home = [this.actor.obj.x, this.actor.obj.z];
    this.guest = null;
    this.#clear();
    this.#fill(0);
  }
  dispose() { this.guest = null; this.#clear(); }
  #clear() { this.heap?.dispose(); this.heap = null; this.filled = 0; if (this.curves) this.curves.pile = null; }

  step(dt) {
    const { mover } = this;
    this.sound.beep = false;
    const { guest } = this;
    if (guest && (guest.held || !guest.model.parts.length || this.game.clock.world > this.until)) this.guest = null;
    if (this.curves) this.#play(dt);
    if (this.trip) this.#travel(dt);
    else mover?.settle(dt);
    if (this.curves || this.trip) return;
    this.sound.engine = 0.2;
    if ((this.wait -= dt) > 0) return;
    if (!this.stand || this.game.nav.dirty || this.stand.version !== this.game.nav.version) { if (!this.game.budget()) return; this.#survey(); if (this.trip) return; }
    if (!this.guest && this.rounds > 0 && --this.rounds === 0 && this.#shuffle()) return;
    this.stand.range = this.#sector(this.stand.facing);                              // the neighbours move about too
    if (!this.#round()) { this.wait = between(3, 6); this.stand = null; this.guest = null; }
  }

  // -------------------------------------------------------------- playing the curves
  #play(dt) {
    const c = this.curves, { joints, sound } = this;
    c.time += dt;
    let speed = 0;
    for (const name in c.joint) {
      const j = joints[name], v = c.joint[name].at(c.time);
      speed = Math.max(speed, Math.abs(v - j.value) / dt / (j.turns ? 25 : 1.5));
      if (v !== j.value) j.set(v);
    }
    sound.engine += (clamp(0.35 + 0.4 * speed + (c.time > c.dig[0] && c.time < c.dig[1] ? 0.35 : 0), 0, 1) - sound.engine) * Math.min(1, 4 * dt);
    if (c.fill) this.#fill(c.fill.at(c.time));
    if (c.pile && this.heap) this.#pile(c.pile.at(c.time));
    while (c.events.length && c.time >= c.events[0][0]) { const [, name] = c.events.shift(); this.game.emit(name, this.actor); if (name === 'dump' && c.truck && c.truck === this.guest) this.#load(c.truck); }
    if (c.time >= c.end) this.curves = null;
  }

  /** A bucket has gone into the truck. */
  #load(truck) {
    truck.brain.receive(clamp(0.6 * this.size / truck.mover.width, 0.15, 0.4));
    this.until = this.game.clock.world + 90;
  }

  /** Starts new curves at the joints' present values. */
  #begin() {
    const joint = {};
    for (const [name, j] of Object.entries(this.joints)) joint[name] = new Curve(j.value);
    return this.curves = { time: 0, end: 0, joint, events: [], dig: [0, 0], fill: null, pile: null };
  }

  /** Seconds between two poses, from the speeds of the joints. */
  #seconds(a, b) {
    let t = 0.35;
    for (const name in this.arm.joints) { const j = this.joints[name]; t = Math.max(t, Math.abs(a[name] - b[name]) / Math.min(j.rate * 0.6, j.turns ? 24 : 1.2)); }
    return t;
  }

  // -------------------------------------------------------------- what it carries
  /** What it digs: the ground it stands on; a magnet lifts scrap, which is dark. */
  #stuff() { const magnet = this.style === 'grab' && !this.joints.grab; return heapFor(this.game, this.actor.x, this.actor.z, magnet ? 'coal' : undefined); }

  /** Material in the bucket, 0 .. 1. */
  #fill(k) {
    if (k <= 0.02 && !this.contents) return;
    const { actor, arm } = this, { model } = actor;
    if (!this.contents) {
      const spec = this.#stuff();
      if (!spec) return;
      const node = this.contents = new THREE.Object3D(), item = this.game.kit.item(spec);
      const g = item.nodes.find((n) => n.geo !== undefined).geo;
      arm.tool.add(node);
      model.parts.push({ node, geometry: g, id: model.kit.instance(g, model.scheme) });
      let x = 0, y = 0;
      for (const p of arm.profile) { x += p[0] / arm.profile.length; y += p[1] / arm.profile.length; }
      const scale = arm.tool.getWorldScale(v).x / model.root.getWorldScale(w).x, level = -this.hold.carry * D;
      if (this.style === 'rope') { x = 0.5 * arm.end[0]; y = 0.3 * arm.end[1]; }
      node.rotation.z = this.style === 'rope' ? 0.65 : level;
      const up = this.size * (this.style === 'grab' ? -0.05 : 0.02), c = Math.cos(node.rotation.z), s = Math.sin(node.rotation.z);
      node.position.set((x - s * up) / scale, (y + c * up) / scale, 0);
      this.contentsSize = new THREE.Vector3(this.size * 0.5 / 5.9, this.size * 0.36 / 4, arm.width * 0.42 / 6.3).divideScalar(scale);
    }
    this.contents.visible = k > 0.02;
    this.contents.scale.copy(this.contentsSize).multiplyScalar(Math.cbrt(Math.max(k, 0.01)));
  }

  /** Buckets lying in the heap beside the machine. */
  #pile(n) {
    if (n === this.heap.n) return;
    this.heap.n = n;
    const r = this.size * 0.62 * Math.cbrt(n), { node } = this.heap;
    if (n < 0.03) return this.heap.hide();
    node.scale.set(r / 5.9, r * 0.5 / 4, r / 5.9);
    node.position.y = this.game.world.height(node.position.x, node.position.z) - 0.05;
    this.heap.sync();
  }

  // -------------------------------------------------------------- where to dig
  /** Look for a face, and go there if it is a little out of reach, or back off if it is too close. */
  #survey() {
    const { game, actor, arm, inner } = this, { world, nav } = game, reach = arm.reach;
    nav.refresh();
    const g0 = world.height(actor.x, actor.z);
    let best = null;
    for (let i = 0; i < 24; i++) {
      const h = actor.h + i * Math.PI / 12, c = Math.cos(h), s = Math.sin(h);
      let before = g0;
      for (let d = inner; d < reach + 14; d += 1) {
        const x = actor.x + c * (d + 3), z = actor.z - s * (d + 3), g = world.height(actor.x + c * d, actor.z - s * d), rise = world.height(x, z) - g;
        if (Math.abs(g - before) > 1.5 && d > inner) break;                         // cannot get past that anyway
        before = g;
        const edge = rise < -1.4 && this.style === 'hoe' && !world.wet(actor.x + c * d, actor.z - s * d);
        if (!world.inside(x, z, 6) || !(rise > 1.3 || edge)) continue;
        const top = world.height(actor.x + c * (d + 7), actor.z - s * (d + 7)) - g0;
        const score = clamp(Math.abs(top), 0, 8) - d * 0.35 + 2 * Math.cos(h - actor.h) - (edge ? 3 : 0) + Math.random() * 0.5;
        if (score > (best?.score ?? -Infinity)) best = { score, d, h };
        break;
      }
    }
    this.face = best ? { h: best.h } : null;
    if (best && this.mover && !this.guest) {
      const ahead = best.d - lerp(inner, reach, 0.45), c = Math.cos(best.h), s = Math.sin(best.h);
      if (Math.abs(ahead) > 2.5 && this.#go(actor.x + c * ahead, actor.z - s * ahead)) return;
    }
    this.#settleIn();
  }

  /** The free sector here, and where to put things. */
  #settleIn() {
    const { game, actor, arm } = this;
    const facing = this.face ? wrap(this.face.h - actor.h) / D : this.stand ? 0 : clamp(arm.yaw.value % 360, -60, 60);
    actor.sync();
    this.stand = { facing, range: this.#sector(facing), version: game.nav.version, spot: this.#keep(facing) };
    this.rounds = Math.round(between(4, 8));
  }
  /** After something changed round about: the old heap, if it is not in the way now. */
  #keep(facing) {
    const { heap, arm, game } = this;
    if (!heap) return null;
    const { spot } = heap, off = Math.abs(wrap((spot.yaw - facing) * D)) / D, p = heap.node.position;
    if (off < 40 || game.nav.clearance(p.x, p.z) <= 0) { this.#clear(); return null; }
    spot.y = arm.ground(game, spot.x, spot.yaw);
    heap.n = null;                                                                  // so that it is put on the ground again
    this.#pile(this.filled);
    return spot;
  }
  #sector(facing) {
    const { game, actor, arm, inner } = this, reach = arm.reach, half = arm.width / 2 + 0.3, top = surroundings(actor, reach + 4), p = v;
    return sector(arm.yaw, facing, (yaw) => {
      for (let x = inner; x < reach; x += Math.min(1.5, reach / 6)) for (const side of [-1, 0, 1]) { arm.world(x, 0, yaw + side * Math.atan(half / x) / D, p); if (top(p.x, p.z) > game.world.height(p.x, p.z) + 0.15) return true; }
      return false;
    });
  }

  /** The surface ahead as [x, y] points every half metre or so, only where the teeth can get. */
  #surface(yaw) {
    const { arm, game, inner, size } = this, all = [], runs = [], highest = arm.foot.y + (this.style === 'rope' ? 6 : arm.L1 * 0.9);
    const step = arm.reach / 45;
    let px = inner, py = arm.ground(game, px, yaw);
    for (let x = inner; x < arm.reach * 1.02; x += step) {
      const y = arm.ground(game, x, yaw), n = Math.max(1, Math.ceil(Math.abs(y - py) / step));
      for (let k = 1; k <= n; k++) all.push([lerp(px, x, k / n), lerp(py, y, k / n)]);
      px = x; py = y;
    }
    let run = null;
    for (const [i, q] of all.entries()) {
      const a = all[Math.max(0, i - 1)], b = all[Math.min(all.length - 1, i + 1)], slope = Math.atan2(b[1] - a[1], b[0] - a[0]) / D;
      const attack = this.style === 'hoe' ? slope - 180 + 50 : slope * 0.5;
      // the teeth of a rope shovel do not come down to the floor: its dipper skims over it
      let y = q[1];
      if (this.style === 'rope') while (y < q[1] + size && arm.solve(q[0], y, 0).miss > 1) y += 0.25;
      if (arm.best(q[0], y, attack, 40).miss < 1 && y < highest) { if (!run) runs.push(run = []); run.push([q[0], y, slope]); } else run = null;
    }
    return runs.sort((a, b) => b.length - a.length)[0] ?? null;
  }

  /** Poses of one pass through the ground, or null. */
  #dig(yaw) {
    const { arm, game, style, size } = this, run = this.#surface(yaw);
    if (!run || run.length < 4) return null;
    if (style === 'grab') {
      const q = run[Math.floor(between(0.45, 0.95) * (run.length - 1))];
      return { poses: [this.#at(q[0], q[1] - 0.12 * size, 0)], from: q, to: q, metres: 0 };
    }
    const hoe = style === 'hoe', step = arm.reach / 45, n = run.length - 1;
    const most = Math.round((hoe ? 0.5 : 0.62) * between(0.85, 1.15) * (arm.kind === 'crowd' ? arm.reach * 0.75 : arm.L1 + arm.L2) / step);
    // hoes pull from far (or high) to near, shovels push from near to far and up
    const first = hoe ? Math.round(n * between(0.82, 0.98)) : Math.round(n * between(0, 0.08)), last = hoe ? Math.max(0, first - most) : Math.min(n, first + most);
    const poses = [], N = 9;
    for (let i = 0; i < N; i++) {
      const u = i / (N - 1), k = lerp(first, last, u * u * (3 - 2 * u)), a = run[Math.floor(k)], b = run[Math.min(n, Math.floor(k) + 1)], f = k - Math.floor(k);
      const slope = lerp(a[2], b[2], f), nx = -Math.sin(slope * D), ny = Math.cos(slope * D);
      const attack = hoe ? slope - 180 + lerp(72, 18, u) : clamp(slope * 0.55, -25, 40) - 6 + 30 * u * u, bite = size * 0.13 * Math.sin(Math.PI * Math.min(1, u * 1.1));
      let x = lerp(a[0], b[0], f), y = lerp(a[1], b[1], f), pose;
      for (let pass = 0; pass < 4; pass++) {
        pose = arm.best(x, y, attack, 40);
        let deep = -Infinity;
        arm.outline(x, y, pose, (px, py) => { deep = Math.max(deep, (arm.ground(game, px, yaw) - py) * ny); });
        const push = deep - bite;
        if (Math.abs(push) < 0.04) break;
        x += nx * push; y += ny * push;
      }
      pose.x = x; pose.y = y;
      poses.push(pose);
    }
    return { poses, from: run[first], to: run[last], metres: Math.abs(first - last) * step };
  }

  #at(x, y, attack) { const p = this.arm.best(x, y, attack, 30); p.x = x; p.y = y; return p; }

  /** Pose with the bucket's lowest point at height `low`; comes nearer if it cannot reach that far, sinks if not so high. */
  #over(x, low, attack) {
    let best = null;
    for (let sink = 0; sink <= 3; sink += 0.5) for (let k = 0; k < 7; k++) {
      const px = lerp(x, this.inner + this.size, k / 8), p = this.#at(px, low, attack);
      let min = Infinity;
      this.arm.outline(px, 0, p, (_, y) => { min = Math.min(min, y); });
      const q = this.#at(px, low - min - sink, attack);
      if (q.miss < 0.8) return q;
      if (!best || q.miss < best.miss) best = q;
    }
    return best;
  }

  /** The truck that came to be loaded: { yaw, x, y } of the middle of its body, or null. */
  #truck() {
    const { arm, stand, guest } = this;
    if (!guest?.brain.parked) return null;
    v.setFromMatrixPosition(guest.model.points.heap.matrixWorld);
    v.y = guest.y + guest.model.size.y * 0.8;
    const at = arm.locate(v);
    at.yaw = this.#into(at.yaw, stand.range);
    if (at.yaw !== null && at.x > this.inner && at.x < arm.reach * 1.05) return { ...at, x: Math.min(at.x, arm.reach * 0.93), truck: guest };
    this.guest = null;                                                              // it cannot be reached there
    return null;
  }

  /** Can it hold the bucket right there, with its lowest point at height `low`? */
  #clears(x, low) {
    const p = this.#at(x, low, this.hold.carry);
    let min = Infinity;
    this.arm.outline(x, 0, p, (_, y) => { min = Math.min(min, y); });
    return this.#at(x, low - min, this.hold.carry).miss < 0.8;
  }

  invite(truck) {
    const { actor, arm, game, stand } = this, { nav, traffic } = game, { mover } = truck, half = mover.width / 2;
    if (this.guest || this.trip || !stand || !this.curves) return null;
    if (0.6 * this.size / mover.width < 0.14) return null;                            // that would take all day
    // as close as the bucket still gets over the side
    let x = Math.max(this.tail + half + 0.6, arm.reach * 0.5);
    while (x < arm.reach * 0.92 && !this.#clears(x, truck.model.size.y * 0.8 - arm.deck + 0.35 * this.size)) x += 0.5;
    if (x >= arm.reach * 0.92) return null;
    const [fx, fz] = mover.front, body = v.setFromMatrixPosition(truck.model.points.heap.matrixWorld), behind = (fx - body.x) * Math.cos(truck.h) - (fz - body.z) * Math.sin(truck.h), run = mover.length + 6;
    const first = stand.spot && wrap((stand.spot.yaw - stand.facing) * D) > 0 ? -1 : 1;
    for (const side of [first, -first]) for (const off of [90, 75, 105, 60, 120]) {
      const yaw = this.#into(stand.facing + side * off, stand.range);
      if (yaw === null) continue;
      const p = arm.world(x, 0, yaw, w), bx = p.x, bz = p.z, k = nav.index(bx, bz);
      if (k < 0 || isWay(nav.kind[k]) || Math.abs(game.ground(bx, bz) - actor.y) > 1.5 || traffic.hit(bx, bz, half, truck)) continue;
      for (const turn of [90, -90]) {
        const h = actor.h + (yaw + turn) * D, c = Math.cos(h), s = Math.sin(h), front = [bx + c * behind, bz - s * behind], from = [front[0] - c * run, front[1] + s * run];
        if (!nav.sees(...from, ...front, half + 0.5) || !nav.free(...from, half + 0.5) || traffic.hit(...from, half, truck)) continue;
        if (this.heap && Math.hypot(this.heap.node.position.x - bx, this.heap.node.position.z - bz) < half + 3) { this.#clear(); stand.spot = null; }
        this.guest = truck;
        this.until = game.clock.world + 120;
        return { from, front };
      }
    }
    return null;
  }

  /** The same direction inside a range, or null. */
  #into(yaw, [lo, hi]) { const y = lo + ((yaw - lo) % 360 + 360) % 360; return y <= hi ? y : null; }

  /** Somewhere beside the machine to drop things. */
  #spot(dig) {
    const { arm, game, stand } = this, [lo, hi] = stand.range;
    let best = null;
    for (let i = 0; i < 14; i++) {
      const yaw = dig + (i % 2 ? 1 : -1) * between(55, 125), x = lerp(this.inner + this.size, arm.reach, between(0.35, 0.75));
      if (yaw < lo || yaw > hi) continue;
      const y = arm.ground(game, x, yaw), p = arm.world(x, y, yaw, v), k = game.nav.index(p.x, p.z);
      const score = Math.random() - Math.abs(y - arm.ground(game, this.inner, yaw)) - (k < 0 ? 9 : isWay(game.nav.kind[k]) ? 4 : 0) - Math.abs(Math.abs(yaw - dig) - 85) * 0.01;
      if (score > (best?.score ?? -Infinity)) best = { yaw, x, y, score };
    }
    if (!best) {                                                                    // hemmed in: whichever end is farther away
      const yaw = dig - lo > hi - dig ? lo : hi, x = lerp(this.inner + this.size, arm.reach, 0.5);
      best = { yaw, x, y: arm.ground(game, x, yaw) };
    }
    return best;
  }

  // -------------------------------------------------------------- one round
  #round() {
    const { arm, game, stand, hold, size, style } = this, [lo, hi] = stand.range, room = hi - lo;
    const now = this.#into(arm.yaw.value, [lo, lo + 360]);
    arm.yaw.set(now);
    const sway = Math.min(14, room * 0.12), dig = clamp(stand.facing + between(-sway, sway), lo, hi), pass = this.#dig(dig);
    if (!pass) return false;
    const target = this.#truck() ?? (stand.spot ??= this.#spot(stand.facing));
    if (!target.truck && !this.heap) {
      const spec = this.#stuff();
      if (spec) {
        this.heap = Prop.item(game.kit, spec, this.actor.model.scheme);
        this.heap.spot = target;
        arm.world(target.x, target.y, target.yaw, this.heap.node.position);
        this.heap.node.rotation.y = between(0, 6);
        this.filled = 0;
        this.#pile(0);
      }
    }
    const { poses } = pass, last = poses.at(-1), c = this.#begin(), J = c.joint, keep = this.joints;
    c.truck = target.truck;
    const pose = (t, p) => { for (const name in arm.joints) J[name].to(t, p[name]); };
    const present = Object.fromEntries(Object.entries(keep).map(([n, j]) => [n, j.value]));
    const turn = (from, to) => Math.max(1.2, Math.abs(to - from) / Math.min(18, arm.yaw.rate * 0.55) + 0.8);

    // swing back over the start of the cut, opening the bucket on the way
    const above = this.#at(poses[0].x, poses[0].y + 0.8 * size, poses[0].attack), back = Math.max(turn(now, dig), this.#seconds(present, above));
    J.yaw.to(back * 0.95, dig);
    // over the high ground in between
    let hill = -Infinity;
    for (let k = 0; k <= 6; k++) hill = Math.max(hill, arm.ground(game, lerp(poses[0].x, target.x, k / 6), lerp(dig, target.yaw, k / 6)));
    pose(back, above);
    if (J.doors) J.doors.to(back * 0.5, 0);
    let t = back + this.#seconds(above, poses[0]) * 0.9;
    pose(t, poses[0]);
    c.dig[0] = t;
    c.events.push([t + 0.15, 'dig']);

    // through the ground
    if (style === 'grab') {
      if (J.grab) { J.grab.to(t, this.open); J.grab.to(t += 1.4, this.shut); } else t += 1;
    } else {
      const seconds = Math.max(pass.metres / (0.75 + 0.05 * size), poses.slice(1).reduce((s, p, i) => s + this.#seconds(poses[i], p) * 0.4, 0));
      for (let i = 1; i < poses.length; i++) pose(t + seconds * i / (poses.length - 1), poses[i]);
      t += seconds;
    }
    c.dig[1] = t;
    c.fill = new Curve(0).to(c.dig[0] + (t - c.dig[0]) * 0.35, 0).to(t, 1);

    // lift while turning, and hold it over the target
    const heapTop = target.truck ? 0 : this.heap ? this.heap.node.scale.y * 4 : 0;
    const margin = target.truck ? 0.35 * size : 0.45 * size, low = Math.max(target.y + heapTop + margin, target.truck ? -Infinity : hill + 0.3 * size);
    const lift = this.#at(last.x + (style === 'hoe' ? 0.3 : -0.35) * size, last.y + 0.9 * size, style === 'rope' ? 0 : lerp(last.attack, hold.carry, 0.85));
    const over = this.#over(target.x, low, hold.carry), up = this.#seconds(last, lift);
    pose(t + up, lift);
    J.yaw.to(t + up * 0.55, dig);
    const swing = Math.max(turn(dig, target.yaw), this.#seconds(lift, over));
    pose(t + up + swing * 0.8, over);
    J.yaw.to(t + up * 0.55 + swing, target.yaw);
    t += up * 0.55 + swing;

    // tip it out
    const tip = style === 'hoe' || style === 'shovel' ? this.#tipped(over) : over, out = Math.max(1, this.#seconds(over, tip));
    pose(t - 0.25 * out, over);
    pose(t + 0.75 * out, tip);
    if (J.doors) { J.doors.to(t - 0.2, 0); J.doors.to(t + 0.7, keep.doors.min); J.doors.to(t + 2.2, keep.doors.min); }
    if (J.grab) { J.grab.to(t - 0.1, this.shut); J.grab.to(t + 1.1, this.open); }
    c.events.push([t + 0.3 * out, 'dump']);
    c.fill.to(t + 0.15 * out, 1).to(t + 0.6 * out, 0);
    if (!target.truck && this.heap) { const n = this.filled; this.filled = Math.min(n + 1, 9); c.pile = new Curve(n).to(t + 0.35 * out, n).to(t + out + 0.4, this.filled); }
    c.end = t + out + between(0.2, 0.9);
    return true;
  }

  /** The bucket turned over without moving its hinge. */
  #tipped(over) {
    const { bucket } = this.arm.joints, turn = clamp(over.bucket + this.hold.dump - this.hold.carry, bucket.min, bucket.max);
    return { ...over, boom: over.boom + 2, bucket: turn };
  }
  /** Which way the joint of a grab goes: the exported pose is half open. */
  get shut() { return this.joints.grab.max * 0.9; }
  get open() { return this.joints.grab.min * 0.9; }

  // -------------------------------------------------------------- moving on
  #shuffle() {
    const { actor, stand } = this;
    if (!this.mover) { this.#settleIn(); return false; }
    const h = actor.h + stand.facing * D;
    for (let i = 0; i < 6; i++) {
      const side = (i % 2 ? 1 : -1) * (this.side ?? 1), a = h + side * Math.PI / 2 + between(-0.35, 0.35), d = between(0.2, 0.45) * this.arm.reach;
      const x = actor.x + Math.cos(a) * d, z = actor.z - Math.sin(a) * d;
      if (Math.hypot(x - this.home[0], z - this.home[1]) > this.arm.reach * 1.3) continue;
      if (this.#go(x, z)) { this.side = side; return true; }
    }
    this.#settleIn();
    return false;
  }

  /** How much of the machine would stand on roads and railways there? */
  #onWay(x, z) {
    const { nav } = this.game, r = this.tail + 1.5;
    let n = 0;
    for (let i = 0; i < 24; i++) { const a = i * Math.PI / 6, d = i < 12 ? r : r * 0.55; if (isWay(nav.kind[nav.index(x + Math.cos(a) * d, z + Math.sin(a) * d)])) n++; }
    return n;
  }
  /** Track to x, z, forwards or backwards, whichever is less of a turn. */
  #go(x, z) {
    const { actor, game, mover, arm } = this, r = this.bones * 0.8;
    if (!game.nav.free(x, z, r) || !game.nav.sees(actor.x, actor.z, x, z, r) || game.traffic.hit(x, z, r, actor)) return false;
    if (this.#onWay(x, z) > this.#onWay(...this.home)) return false;                 // never further into a road than where it was put
    let h = Math.atan2(-(z - actor.z), x - actor.x), back = false;
    if (Math.abs(wrap(h - actor.h)) > Math.PI / 2) { h = wrap(h + Math.PI); back = true; }
    this.trip = { x, z, h, back, left: Math.hypot(x - actor.x, z - actor.z), stage: Math.abs(wrap(h - actor.h)) < CURVE ? 'drive' : 'turn', time: 0 };
    mover.stop();
    // tuck the arm in
    const c = this.#begin(), x0 = lerp(this.inner + this.size, arm.reach, 0.4), high = this.#over(x0, arm.ground(game, x0, arm.yaw.value) + 1.2 * this.size, this.hold.carry);
    const t = Math.max(2, this.#seconds(Object.fromEntries(Object.entries(this.joints).map(([n, j]) => [n, j.value])), high));
    for (const name in arm.joints) c.joint[name].to(t, high[name]);
    if (c.joint.doors) c.joint.doors.to(t, 0);
    delete c.joint.yaw;
    c.end = t;
    if (this.heap) { c.pile = new Curve(this.filled).to(Math.max(t, 6), 0); c.end = Math.max(t, 6); }
    return true;
  }

  #travel(dt) {
    const { trip, mover, actor, game, arm } = this, before = actor.h;
    trip.time += dt;
    this.sound.engine = 0.7;
    if (trip.stage === 'turn') {
      if (mover.pivot(dt, trip.h, 0.12)) trip.stage = 'drive';
    } else {
      const sign = trip.back ? -1 : 1, r = this.bones, x = actor.x + Math.cos(actor.h) * sign * r, z = actor.z - Math.sin(actor.h) * sign * r;
      const stop = game.traffic.hit(x, z, r * 0.8, actor) || trip.time > 60;
      const v0 = Math.min(actor.entry.speed * 0.7, 0.25 + trip.left * 0.6);
      const to = Math.atan2(-(trip.z - actor.z), trip.x - actor.x) + (trip.back ? Math.PI : 0), bend = trip.left > 0.5 ? 2 * Math.sin(clamp(wrap(to - actor.h), -CURVE, CURVE)) / trip.left : 0;       // the arc that leads there
      if (trip.back) { this.sound.beep = true; trip.left -= mover.reverse(dt, stop ? 0 : v0, bend); } else trip.left -= this.#forward(dt, stop ? 0 : v0, bend);
      if (trip.left < 0.1 || stop && Math.abs(mover.speed) < 0.05) trip.stage = 'done';
    }
    arm.yaw.set(arm.yaw.value - wrap(actor.h - before) / D);                        // the upper works keep looking the same way
    if (trip.stage !== 'done') return;
    mover.stop();
    this.trip = null;
    this.#clear();
    this.#settleIn();
  }
  /** Straight ahead: reverse() with the sign turned round. */
  #forward(dt, target, bend) { return -this.mover.reverse(dt, -target, -bend); }
}
const v = new THREE.Vector3(), w = new THREE.Vector3();
