// Stackers, reclaimers, bucket wheel excavators, ship loaders, spreaders, radial stackers and surface miners: the slow giants.
// The boom sweeps to and fro through the free part of its circle, luffs a little at each end so that the wheel just skims what
// lies under it (or the belt end stays clear), and now and then the whole machine crawls or rolls a few metres along its axis.
import * as THREE from 'three';
import { Glide, baseRadius, sector, surroundings } from './arm.js';
import { between, clamp } from '../util.js';

const D = Math.PI / 180, v = new THREE.Vector3(), m4 = new THREE.Matrix4();
const SWEEP = 80;                     // widest sweep, degrees
const BITE = 0.35;                    // metres that a digging wheel goes into what lies there

export class Boom {
  constructor(actor) {
    const { joints: J, points } = actor.model;
    this.actor = actor;
    this.game = actor.game;
    this.mover = actor.mover;
    this.sound = { engine: 0.4, beep: false };
    this.slew = J.slew && new Glide(J.slew, Math.min(J.slew.rate * 0.8, 1.2), 3);
    this.luff = J.boom && new Glide(J.boom, Math.min(J.boom.rate, 0.6), 3);
    this.wheels = ['wheel', 'drum'].map((n) => J[n]).filter(Boolean);
    this.digs = !!J.wheel;
    this.miner = !!J.drum;
    this.turn = 0;
    // slow extras: discharge boom, spout
    this.extras = ['arm', 'spout'].filter((n) => J[n]).map((n) => ({ joint: J[n], glide: new Glide(J[n], Math.min(J[n].rate, 0.5), 3), goal: J[n].value, wait: between(2, 20) }));
    this.half = J.spout && J.spout2;                                                // the middle section of a telescopic spout
    this.rest = { slew: J.slew?.value ?? 0, luff: J.boom?.value ?? 0 };
    this.base = J.slew ? baseRadius(actor.model, J.slew) : 5;
    if (this.mover) {
      const r = this.mover.width * 0.6, n = Math.ceil(this.base / r);
      this.mover.discs = (fn) => { for (let i = -n; i <= n; i++) fn(actor.x + Math.cos(actor.h) * i * this.base / n * 0.8, actor.z - Math.sin(actor.h) * i * this.base / n * 0.8, r); };
    }
    if (this.slew) this.#measure(points);
    this.moved();
  }

  moved() {
    const { x, z, h, obj } = this.actor;
    this.range = null;
    this.offset = (x - obj.x) * Math.cos(h) - (z - obj.z) * Math.sin(h);            // metres travelled from home along the axis
    this.travel = null;
    this.goal = this.rest.slew;
    this.high = this.rest.luff;
    this.wait = between(0, 2);
    this.strokes = Math.round(between(1, 3));
    this.turned = 0;
  }

  /** The outer end of the boom from the side: points in the frame of the luffing (or slewing) joint. */
  #measure(points) {
    const { model } = this.actor, node = (this.luff ?? this.slew).joint.node, all = [];
    model.rig.updateFollowers();
    const inverse = new THREE.Matrix4().copy(node.matrixWorld).invert();
    for (const part of model.parts) {
      let inside = false;
      for (let n = part.node; n; n = n.parent) if (n === node) inside = true;
      if (!inside) continue;
      const p = model.kit.geometry(part.geometry).attributes.position;
      m4.multiplyMatrices(inverse, part.node.matrixWorld);
      for (let i = 0; i < p.count; i += 3) { v.fromBufferAttribute(p, i).applyMatrix4(m4); all.push([v.x, v.y, v.z]); }
    }
    this.reach = all.reduce((m, p) => Math.max(m, p[0]), 0);
    // lowest point in each of a few slices along the outer half
    this.belly = [];
    for (let k = 0; k < 8; k++) {
      const x0 = this.reach * (0.3 + k * 0.0875), x1 = x0 + this.reach * 0.0875;
      let low = null;
      for (const p of all) if (p[0] >= x0 && p[0] <= x1 && (!low || p[1] < low[1])) low = p;
      if (low) this.belly.push(low);
    }
  }

  /** How much too low the boom would be at this slew and luff, metres (negative: clear). */
  #sinks(yaw, luff, top) {
    const slew = this.slew.joint.node, foot = this.luff?.joint.node, c = Math.cos(luff * D), s = Math.sin(luff * D), cy = Math.cos(yaw * D), sy = Math.sin(yaw * D);
    let worst = -Infinity;
    for (const [x, y, z] of this.belly) {
      const u = foot ? foot.position.x + c * x - s * y : x, h = foot ? foot.position.y + s * x + c * y : y;
      v.set(u * cy + z * sy, h, -u * sy + z * cy).add(slew.position).applyMatrix4(slew.parent.matrixWorld);
      worst = Math.max(worst, Math.max(foot ? this.game.ground(v.x, v.z) : -Infinity, top(v.x, v.z)) - v.y - (this.digs && x < this.reach * 0.85 ? 1 : 0));         // without luffing it may roll on wheels; the chute behind a wheel may dip in
    }
    return worst;
  }

  /** Height of what lies under the wheel at this slew. */
  #surface(yaw, x = this.actor.x, z = this.actor.z) {
    const a = this.actor.h + yaw * D, r = this.reach - 1 + this.slew.joint.node.position.x, u = x + Math.cos(a) * r, v = z - Math.sin(a) * r;
    return Math.max(this.game.ground(u, v), this.top(u, v));
  }
  /** A digging wheel follows the surface: the luff at which it bites here and a little further on. */
  #follow() {
    const { luff, slew } = this, { min, max } = luff.joint, now = slew.joint.value, way = Math.sign(this.goal - now);
    const deep = (k) => Math.max(this.#sinks(now, k, this.top), this.#sinks(now + way * 3, k, this.top)) > BITE;
    let k = this.high;
    while (k < max && deep(k)) k += 0.25;
    while (k > min && !deep(k - 0.25)) k -= 0.25;
    this.high = clamp(k, min, max);
  }

  #survey() {
    const { slew, luff, rest } = this;
    this.top = surroundings(this.actor, this.reach + 8);
    this.version = this.game.nav.version;
    // it may raise the boom over things, but not all the way
    const most = luff ? Math.min(luff.joint.max, rest.luff + 7) : 0, least = this.digs ? -0.5 : 1;
    this.range = sector(slew.joint, rest.slew, (yaw) => this.#sinks(yaw, most, this.top) > -least);
    if (this.digs) {                                                                 // only where there is something to dig
      const [lo, hi] = this.range, foot = this.game.ground(this.actor.x, this.actor.z, this.actor.y);
      const good = ([a, b]) => Math.min(b - a, SWEEP) - Math.abs(clamp(rest.slew, a, b) - rest.slew) / 2;               // much of it, and near
      let from = null, best = [0, 0];
      for (let yaw = lo; yaw <= hi + 2; yaw += 2) {
        if (yaw <= hi && this.#surface(yaw) > foot + 1) from ??= yaw;
        else if (from !== null) { if (best[1] === best[0] || good([from, yaw - 2]) > good(best)) best = [from, yaw - 2]; from = null; }
      }
      if (best[1] - best[0] > 6) this.range = best;
    }
    if (this.range[1] - this.range[0] > SWEEP) { const a = clamp(rest.slew, this.range[0] + SWEEP / 2, this.range[1] - SWEEP / 2); this.range = [a - SWEEP / 2, a + SWEEP / 2]; }
  }

  /** The next sweep: the other end of the range, with the boom as low as it may be on the way (diggers) or a little higher. */
  #plan() {
    const { slew, luff, rest } = this, [lo, hi] = this.range, now = slew.joint.value, span = hi - lo;
    this.goal = now > (lo + hi) / 2 ? lo + between(0, 0.25) * span : hi - between(0, 0.25) * span;
    if (!luff) return;
    if (this.digs) return this.#follow();
    const least = 1.8, { min, max } = luff.joint;
    let need = Math.max(min, rest.luff - 4);
    for (let k = 0; k <= 8; k++) { const yaw = now + (this.goal - now) * k / 8; while (need < max && this.#sinks(yaw, need, this.top) > -least) need += 0.5; }
    this.high = Math.min(max, need + between(0, 5));
  }

  step(dt) {
    const { slew, luff, sound, mover } = this;
    this.turn += ((this.busy ? 1 : 0.35) - this.turn) * Math.min(1, dt / 3);
    for (const j of this.wheels) j.set((j.value + dt * this.turn * (Number.isFinite(j.rate) ? j.rate * 0.6 : 70)) % 360);
    for (const e of this.extras) {
      if (e.wait > 0) e.wait -= dt;
      else if (e.glide.step(dt, e.goal)) { const { min, max, rest } = e.joint, k = Math.min(15, (max - min) * 0.35); e.goal = clamp(rest + between(-k, k), min, max); e.wait = between(4, 20); }
    }
    if (this.half) this.half.set(this.half.rest + (this.extras.at(-1).joint.value - this.extras.at(-1).joint.rest) / 2);
    sound.engine = 0.3 + 0.4 * this.turn;
    sound.beep = false;
    if (this.travel) this.#roll(dt); else mover?.settle(dt);
    if (!slew) return;
    if (!this.range || (this.game.nav.dirty || this.version !== this.game.nav.version) && !this.travel) {
      if (!this.game.budget()) return;
      this.game.nav.refresh();
      this.actor.sync();
      this.#survey();
      this.#plan();
    }
    this.busy = false;
    if (this.wait > 0) { this.wait -= dt; return; }
    if (this.digs && luff && (this.look = (this.look ?? 0) - dt) < 0) { this.look = 0.3; this.#follow(); }
    // up before sideways, sideways before down
    const swung = !(luff && this.high > luff.joint.value + (this.digs ? 0.8 : 1.5)) && slew.step(dt, this.goal);
    const luffed = !luff || (this.digs || this.high > luff.joint.value || swung) && luff.step(dt, this.high);
    this.busy = !swung;
    if (!swung || !luffed || this.travel) return;
    this.wait = between(1, 5);
    if (this.mover && (this.miner || --this.strokes <= 0)) { this.strokes = Math.round(between(1, 3)); this.#depart(); }
    this.#plan();
  }

  // -------------------------------------------------------------- moving along its axis
  /** The line it runs on: a rail track beside or under it, or its own axis for a short way. */
  #depart() {
    const { actor, game } = this, rail = game.network.nearest?.(actor.x, actor.z, 'rail', 5);
    const along = rail && Math.abs(Math.sin(rail.track.at(rail.s).h - actor.h)) < 0.17, most = along ? 60 : this.miner ? 45 : 14;
    let way = this.offset > most * 0.5 ? -1 : this.offset < -most * 0.5 ? 1 : this.way ?? (Math.random() < 0.5 ? 1 : -1);
    for (let i = 0; i < 2; i++, way = -way) {
      let far = 0;
      const d = this.miner ? between(20, 45) : between(3, 8);
      while (far < d && Math.abs(this.offset + way * (far + 1)) <= most && this.#clear(way * (this.base + far + 1), way * (far + 1)) && this.#faces(way * (far + 1))) far += 1;
      if (far >= 2) { this.travel = { way, left: far }; this.way = this.miner ? -way : way; return; }
    }
  }
  /** Would a digging wheel still have something to dig after `shift` metres along the axis?  At least most of what it had at home. */
  #faces(shift) {
    if (!this.digs || !this.reach) return true;
    const { actor, game } = this, c = Math.cos(actor.h), s = Math.sin(actor.h), y = game.ground(actor.x, actor.z, actor.y);
    const count = (move) => {
      const x0 = actor.x + c * move, z0 = actor.z - s * move;
      let n = 0;
      for (let yaw = this.range[0]; yaw <= this.range[1]; yaw += 4) {
        if (this.#surface(yaw, x0, z0) > y + 1) n++;
      }
      return n;
    };
    const home = count(-this.offset);
    return !home || count(shift) >= Math.max(1, home * 0.7);
  }
  /** Is there level, empty ground at `d` metres along the axis? */
  #clear(d, shift) {
    const { actor, game, top } = this, c = Math.cos(actor.h), s = Math.sin(actor.h), w = Math.min(this.mover.width / 2, 6), g0 = game.ground(actor.x, actor.z, actor.y);
    if (!game.world.inside(actor.x + c * shift, actor.z - s * shift, this.base + 4)) return false;
    for (const side of [-w, 0, w]) {
      const x = actor.x + c * d - s * side, z = actor.z - s * d - c * side;
      if (Math.abs(game.ground(x, z, actor.y) - g0) > (this.miner ? 2.5 : 0.8) || top(x, z) > g0 + 0.6 || game.traffic.hit(x, z, 1, actor)) return false;
    }
    return true;
  }
  #roll(dt) {
    const { travel, mover, actor } = this, speed = Math.min(actor.entry.speed * (this.miner ? 0.7 : 1), 0.05 + travel.left * 0.3);
    this.busy = true;
    const ahead = travel.way * (this.base + 1);
    const stop = !this.miner && this.game.traffic.hit(actor.x + Math.cos(actor.h) * ahead, actor.z - Math.sin(actor.h) * ahead, 2, actor);
    const ds = -mover.reverse(dt, stop ? 0 : -travel.way * speed);
    this.offset += ds;
    travel.left -= Math.abs(ds);
    if (travel.way < 0) this.sound.beep = true;
    if (travel.left > 0.05 && !stop) return;
    mover.stop();
    this.travel = null;
    this.range = null;
  }
}
