// Container cranes: quay cranes (STS) and yard gantries (RTG, RMG).  They move boxes for ever: from any column they can reach
// to any other with room, both ways, so that ship and yard stay part full.  Boxes and columns are those of cargo.js.
//
// Frame of the crane: u along the trolley, w along the rails, both in metres from where the crane was put down (`home`).
//   quay crane   u = local x (+ = over the water), w = local z, boxes lie along w
//   yard gantry  u = local -z (the trolley joint), w = local x, boxes lie along w
// A crane keeps its own columns on the ground (a fixed hold), laid out where there is room.  It rolls along to other bays.
import * as THREE from 'three';
import { Hold, TALL, WIDE, LONG, solidAt } from '../cargo.js';
import { topAt } from '../footprint.js';
import { SEA } from '../world.js';
import { between, clamp, pick, wrap } from '../util.js';

const MARGIN = 1.1;                   // air under a moving box or spreader
const TRUCKS = 5;                     // height of what may drive about below
const REACH = 30;                     // how far a crane rolls from where it was put

/** Position with limited speed and acceleration. */
class Axis {
  constructor(x, speed, acceleration) { this.x = x; this.v = 0; this.speed = speed; this.acceleration = acceleration; }
  to(goal, dt) {
    const d = goal - this.x, far = Math.abs(d), a = this.acceleration;
    if (far < 0.004 && Math.abs(this.v) < 0.1) { this.x = goal; this.v = 0; return true; }
    const want = Math.sign(d) * Math.min(this.speed, Math.sqrt(1.7 * a * far), far / dt);
    this.v += clamp(want - this.v, -1.6 * a * dt, 1.6 * a * dt);
    const step = this.v * dt;
    if (Math.abs(step) >= far && step * d > 0) { this.x = goal; this.v = 0; return true; }
    this.x += step;
    return false;
  }
  /** Come to rest from any speed.  Returns whether it has. */
  stop(dt) {
    this.v -= clamp(this.v, -1.6 * this.acceleration * dt, 1.6 * this.acceleration * dt);
    this.x += this.v * dt;
    return this.v === 0;
  }
}

export class Gantry {
  constructor(actor) {
    const { game, model, entry, obj } = this.#base(actor), { joints } = model;
    this.trolley = joints.trolley;
    this.hoist = joints.spreader ?? joints.hoist;
    this.boom = joints.boom ?? null;
    this.quayside = this.trolley.type === 'forward';
    this.rail = this.trolley.node.position.y;
    this.seat = game.cargo.seat(model);
    this.length = this.seat?.length ?? 40;
    this.wheels = model.wheels;
    this.gauge = 2 * Math.abs(model.item.sockets.rail_water?.at[0] ?? model.item.sockets.wheel_l?.at[2] ?? 12);
    this.u = new Axis(this.trolley.value, this.quayside ? 4.5 : 2.4, this.quayside ? 0.9 : 0.6);
    this.H = new Axis(this.rail + this.hoist.value, this.quayside ? 3 : 1.8, 0.9);
    this.w = new Axis(0, Math.max(entry.speed ?? 1, 1), 0.25);
    this.highest = this.rail + this.hoist.max;
    this.self = outline(model);
    this.stations = 0;
    this.sound = { engine: 0.2, beep: false };
    this.still = false;
    this.box = null;
    this.job = null;                  // { column, put }
    this.timer = between(0, 3);
    this.station = 0;                 // w of the bay it works on
    this.turns = Math.round(between(5, 12));                                       // boxes until it moves on
    this.hold = this.seat ? new Hold(game, actor, [], { fixed: true }) : null;
    const { state } = obj;
    if (state) { this.w.x = state.w ?? 0; this.station = state.station ?? this.w.x; }
    this.#stand();
    this.waiting = state ? { state } : { fresh: true };                              // the yard is laid out on the first step: all neighbours exist then
    this.events = [game.on('pick', (a) => { if (a === actor && this.hold) this.hold.node.visible = false; }),
      ...['statics', 'network', 'land'].map((e) => game.on(e, () => { this.check = 1; }))];
    if (state?.box !== undefined && this.seat) this.box = game.cargo.give(model, this.seat, this.length, state.box % 6, state.box > 5);
  }
  #base(actor) {
    this.actor = actor; this.game = actor.game;
    this.home = { x: actor.x, z: actor.z, h: actor.h };
    this.base = actor.y;
    return actor;
  }

  // -------------------------------------------------------------- places
  /** World position of a point of the crane's frame. */
  place(u, w, out = {}) {
    const { home, quayside } = this, c = Math.cos(home.h), s = Math.sin(home.h), a = quayside ? u : w, b = quayside ? w : -u;
    out.x = home.x + c * a + s * b; out.z = home.z - s * a + c * b;
    return out;
  }
  /** Where a column is: u, w, height of its top above the rails, and the turn of its boxes against the crane's. */
  locate(column, out = {}) {
    const p = this.game.cargo.top(column, spot), { home, quayside } = this, c = Math.cos(home.h), s = Math.sin(home.h);
    const dx = p.x - home.x, dz = p.z - home.z, a = c * dx - s * dz, b = s * dx + c * dz;
    out.u = quayside ? a : -b; out.w = quayside ? b : a; out.top = p.y - this.base;
    out.askew = Math.abs(Math.sin(p.h - this.heading));
    return out;
  }
  /** Is a place in the world in the yard of this crane: under its trolley, as far as it rolls? */
  spans(x, z) {
    const { home, quayside } = this, c = Math.cos(home.h), s = Math.sin(home.h), dx = x - home.x, dz = z - home.z, a = c * dx - s * dz, b = s * dx + c * dz;
    return Math.abs(quayside ? b : a) < REACH + 8 && Math.abs(quayside ? a : b) < this.gauge / 2 + 2;
  }
  /** Heading of the boxes. */
  get heading() { return this.home.h + (this.quayside ? Math.PI / 2 : 0); }

  #stand() {
    const p = this.place(0, this.w.x, spot);
    this.actor.x = p.x; this.actor.z = p.z;
  }

  // -------------------------------------------------------------- the player
  moved() {
    const { actor } = this, now = this.place(0, this.w.x);
    if (this.hold) this.hold.node.visible = true;
    if (Math.hypot(actor.x - now.x, actor.z - now.z) < 0.01 && Math.abs(wrap(actor.h - this.home.h)) < 0.001) return;      // put back
    this.home = { x: actor.x, z: actor.z, h: actor.h };
    this.base = actor.y;
    Object.assign(this.w, { x: 0, v: 0 });
    this.station = 0;
    this.#cancel();
    if (this.hold && !this.waiting) this.waiting = { again: true };
  }

  state() {
    if (!this.hold) return undefined;
    const r = (n) => Math.round(n * 100) / 100, { box, hold } = this;
    if (this.waiting?.fresh) return undefined;
    if (this.waiting?.state) return this.waiting.state;
    return { w: r(this.w.x), station: r(this.station), yard: hold.columns.map((c) => [r(c.x), r(c.z), r(c.y)]), boxes: hold.pack(), ...(box && { box: box.tint + (box.flip ? 6 : 0) }) };
  }
  dispose() {
    this.#cancel();
    this.actor.obj.state = this.state();
    for (const off of this.events) off();
    this.hold?.close();
  }

  // -------------------------------------------------------------- the yard below
  /** Ground columns for the bay at w: [u, w]. */
  #plots(w) {
    const { gauge } = this, { min, max } = this.trolley, list = [];
    if (this.quayside) {
      for (let u = -gauge / 2 - 4.4; u > min + 0.2 && list.length < 4; u -= 2.9) list.push([u, w]);
      for (let k = 0; k < 2; k++) list.push([-gauge / 2 + 4.4 + 2.9 * k, w]);
      return list;
    }
    const { stack, lane } = this.actor.model.item.sockets, middle = -stack.at[2], rows = Math.max(1, Math.round((2 * (Math.abs(lane.at[2] - stack.at[2]) - 2.45) - WIDE) / 2.84) + 1);
    for (const bay of [0, 1, -1]) for (let r = 0; r < rows; r++) list.push([middle + (r - (rows - 1) / 2) * 2.84, w + bay * (LONG[this.length] + 0.6)]);
    return list.filter(([u]) => u >= min && u <= max);
  }
  /** Add the ground columns for this bay that have room.  Returns whether any were added. */
  #layOut(w) {
    const { hold, game } = this, own = hold.columns.map((c) => this.locate(c)), before = hold.columns.length;
    for (const [u, pw] of this.#plots(w)) {
      if (own.some((o) => Math.abs(o.u - u) < WIDE + 0.2 && Math.abs(o.w - pw) < LONG[this.length] + 0.2)) continue;
      const p = this.place(u, pw);
      if (!game.cargo.clear(p.x, p.z, this.heading, this.length, this.base, { but: hold, margin: 0.35 })) continue;
      const y = game.ground(p.x, p.z);
      hold.add({ ...this.#inHold(u, pw), y: y - this.base, turn: this.quayside ? Math.PI / 2 : 0, length: this.length, cap: this.quayside ? 3 : 4 });
    }
    hold.changed();
    return hold.columns.length > before;
  }
  #inHold(u, w) { return this.quayside ? { x: u, z: w } : { x: w, z: -u }; }
  #anchorHold() {
    const { node } = this.hold;
    node.position.set(this.home.x, this.base, this.home.z);
    node.rotation.y = this.home.h;
    node.updateMatrixWorld(true);
  }

  #settleIn({ state, fresh }) {
    const { hold, game } = this;
    if (state) {
      this.#anchorHold();
      for (const [x, z, y] of state.yard ?? []) hold.add({ x, z, y, turn: this.quayside ? Math.PI / 2 : 0, length: this.length, cap: this.quayside ? 3 : 4 });
      hold.fill(state.boxes ?? '');
    } else {
      const text = hold.pack();
      hold.clear();
      this.#anchorHold();
      this.station = this.#bays()[0] ?? 0;                                         // over a ship's bay, or over what the player put here
      this.#layOut(this.station);
      const boxes = fresh ? null : [...text.replace(/[ -]/g, '')];
      if (!boxes) hold.fill(hold.columns.map(() => Array.from({ length: Math.floor(between(0, this.quayside ? 3 : 4)) }, () => Math.floor(Math.random() * 6)).join('') || '-').join(' '));
      else {
        const words = hold.columns.map(() => '');
        for (let i = 0; boxes.length && words.some((o) => o.length < hold.columns[0].cap); i = (i + 1) % words.length) if (words[i].length < hold.columns[i].cap) words[i] += boxes.shift();
        hold.fill(words.map((o) => o || '-').join(' '));
      }
    }
    this.solid = hold.columns.length;
    if (this.solid) game.emit('statics');
    this.check = 0;
  }

  /** Something was built or moved: is the yard still free? */
  #inspect() {
    const { hold, game } = this, cargo = game.cargo, bad = hold.columns.filter((c) => {
      const p = cargo.top(c, {});
      return !cargo.clear(p.x, p.z, this.heading, this.length, this.base, { but: hold, margin: 0.1 });
    });
    if (!bad.length) return;
    const lost = bad.flatMap((c) => c.boxes.map((b) => b.tint));
    if (this.job && bad.includes(this.job.column)) this.#cancel();
    hold.clear(bad);
    for (const c of hold.columns) while (lost.length && c.boxes.length < c.cap) hold.stack(c, lost.pop());
    hold.changed();
    game.emit('statics');
  }

  // -------------------------------------------------------------- choosing
  /** Columns within reach, with their places: [{ column, u, w, top, ship }]. */
  #columns(options, boomUp = this.boom?.goal > 1) {
    const { home, quayside } = this, { min, max } = this.trolley, limit = boomUp ? this.gauge / 2 - 6 : max, wide = REACH + 1;
    const area = { ...home, x0: quayside ? min : -wide, x1: quayside ? limit : wide, z0: quayside ? -wide : -max, z1: quayside ? wide : -min };
    return this.game.cargo.find(area, { length: this.length, claimer: this.actor, ...options })
      .map((column) => ({ column, ship: !!column.hold.afloat, ...this.locate(column) })).filter((o) => o.askew < 0.035);
  }
  /** w of the bays that have columns, nearest first: those of the ship for a quay crane. */
  #bays() {
    const list = [];
    for (const { ship, w } of this.#columns({}, false)) if (ship === this.quayside && !list.some((o) => Math.abs(o - w) < 1)) list.push(w);
    return list.sort((a, b) => Math.abs(a) - Math.abs(b));
  }

  /** Can the crane roll to w?  Level ground, and nothing in the way of its legs, nor a road that they would block (one that they stand on already may be left). */
  #passable(w) {
    const { actor, game } = this, now = this.w.x, cells = this.legs ??= legs(actor);
    if (Math.abs(w) > REACH) return false;
    const half = this.actor.model.size.length() / 2, mine = this.quayside ? [actor.model.item.min[2], actor.model.item.max[2]] : [actor.model.item.min[0], actor.model.item.max[0]];
    const near = [...game.actors.values()].filter((a) => a !== actor && !a.drives && !a.held && a.entry.on !== 'water' && Math.hypot(a.x - actor.x, a.z - actor.z) < half + REACH + a.model.size.x / 2);
    for (const a of near) {
      const b = a.brain;
      if (!(b instanceof Gantry)) continue;
      // stay clear of where a neighbour is and of where it is going
      for (const other of [b.w.x, b.station]) {
        const p = b.place(0, other), dx = p.x - this.home.x, dz = p.z - this.home.z, c = Math.cos(this.home.h), s = Math.sin(this.home.h);
        const e = c * dx - s * dz, f = s * dx + c * dz, along = this.quayside ? f : e, across = this.quayside ? e : f;
        const gap = (mine[1] - mine[0]) / 2 + (b.quayside ? b.actor.model.size.z : b.actor.model.size.x) / 2 + 1.5;
        if (Math.abs(across) < this.gauge && (Math.abs(w - along) < gap || (along - now) * (along - w) < 0)) return false;
      }
    }
    const piles = [...game.cargo.holds].filter((o) => o.fixed && o !== this.hold).flatMap((o) => o.columns.map((k) => game.cargo.top(k, {}))).filter((o) => Math.hypot(o.x - actor.x, o.z - actor.z) < half + REACH);
    const solid = near.filter((a) => !(a.brain instanceof Gantry)), c = Math.cos(this.home.h), s = Math.sin(this.home.h), steps = Math.ceil(Math.abs(w - now) / 2);
    const inRoad = (p) => cells.reduce((n, [x, z]) => n + game.network.onRoad(p.x + c * x + s * z, p.z - s * x + c * z), 0), already = inRoad(this.place(0, now));
    for (let i = 1; i <= steps; i++) {
      const p = this.place(0, now + (w - now) * i / steps);
      for (const [x, z] of cells) {
        const px = p.x + c * x + s * z, pz = p.z - s * x + c * z;
        if (Math.abs(game.ground(px, pz) - this.base) > 0.4 || solid.some((a) => solidAt(a, px, pz)) || piles.some((o) => Math.hypot(o.x - px, o.z - pz) < 2)) return false;
      }
      if (inRoad(p) > already) return false;
    }
    return true;
  }

  /** The next box to take, or the next place for the one that hangs there. */
  #choose() {
    const put = !!this.box, all = this.#columns(put ? { room: true } : { full: true });
    const bay = (o) => Math.abs(o.w - this.station) < 0.6, fits = (o) => o.top + TALL + 0.6 < this.highest && this.#clearWay(o);
    const from = this.from;
    let list = all.filter((o) => bay(o) && o.column !== from?.column);
    if (put && from) {                                  // over to the other side, if there is one
      const other = list.filter((o) => o.ship !== from.ship || !this.quayside && Math.abs(o.u - from.u) > 4);
      if (other.length) list = other;
    } else if (!put && from) {                          // work both ways: take where the last box went, or near it
      const same = list.filter((o) => o.ship === from.ship);
      if (same.length && Math.random() < 0.7) list = same;
    }
    // level the piles: high ones first when taking, low ones first when putting
    list.sort((a, b) => (put ? a.top - b.top : b.top - a.top) + (Math.random() - 0.5) * 6);
    let best = list.find(fits);
    if (!best) {
      const far = all.filter((o) => !bay(o) && o.column !== from?.column).sort((a, b) => Math.abs(a.w - this.w.x) - Math.abs(b.w - this.w.x));
      best = far.slice(0, 12).find((o) => fits(o) && this.#passable(o.w));
    }
    if (!best && put) best = all.find((o) => bay(o) && fits(o));
    return best ?? null;
  }

  /** Now and then the crane rolls on to another bay. */
  #moveOn() {
    this.turns = Math.round(between(6, 14));
    const options = this.#bays().filter((w) => Math.abs(w - this.station) > 1 && Math.abs(w - this.station) < 30 && this.#passable(w));
    if (!options.length) return;
    this.station = pick(options);
    if (this.quayside && this.#layOut(this.station)) { this.check = 0; this.game.emit('statics'); }
  }

  #cancel() {
    if (this.job) this.game.cargo.release(this.job.column);
    this.job = null;
    this.map = null;
  }

  // -------------------------------------------------------------- moving
  /** Heights below the trolley's way, per metre of u, for w between two places. */
  #survey(w) {
    const { trolley, game, actor } = this, lo = Math.floor(trolley.min) - 3, n = Math.ceil(trolley.max) + 4 - lo, map = new Float32Array(n);
    const half = LONG[this.length] / 2 + 0.3, a = Math.min(w, this.w.x) - half, b = Math.max(w, this.w.x) + half, count = Math.ceil((b - a) / 2), mid = this.place((trolley.min + trolley.max) / 2, (a + b) / 2);
    const far = (trolley.max - trolley.min + b - a) / 2;
    const near = [...game.actors.values()].filter((o) => o !== actor && !o.held && !o.drives && !o.brain?.roams && !(o.brain instanceof Gantry) && Math.hypot(o.x - mid.x, o.z - mid.z) < far + Math.hypot(o.model.size.x, o.model.size.z) / 2);
    for (let i = 0; i < n; i++) {
      const u = lo + i + 0.5;
      let top = this.self.get(lo + i) ?? -99;
      for (let j = 0; j <= count; j++) {
        const p = this.place(u, a + (b - a) * j / count, spot), ground = game.world.height(p.x, p.z);
        top = Math.max(top, game.world.wet(p.x, p.z) ? SEA - this.base + 2 : ground - this.base + TRUCKS);
        for (const o of near) {
          const t = topAt(o.footprint, o.x, o.z, o.h, p.x, p.z);
          if (t > -Infinity) top = Math.max(top, t + o.y - this.base);
        }
      }
      map[i] = top;
    }
    const { home, quayside } = this;
    const area = quayside ? { ...home, x0: lo, x1: lo + n, z0: a - half, z1: b + half } : { ...home, x0: a - half, x1: b + half, z0: -lo - n, z1: -lo };
    for (const c of game.cargo.find(area)) {
      const o = this.locate(c, {}), r = o.askew < 0.5 ? WIDE / 2 : LONG[c.length] / 2;
      for (let i = Math.max(0, Math.floor(o.u - r) - lo); i <= Math.floor(o.u + r) - lo && i < n; i++) map[i] = Math.max(map[i], o.top);
    }
    return { map, lo };
  }
  /** Highest thing under a box that goes from u to v. */
  #over(u, v, { map, lo } = this.map) {
    let top = -99;
    for (let i = Math.max(0, Math.floor(Math.min(u, v) - 1.35) - lo), to = Math.min(map.length - 1, Math.floor(Math.max(u, v) + 1.35) - lo); i <= to; i++) top = Math.max(top, map[i]);
    return top;
  }
  #clearWay(o) { return this.#over(this.u.x, o.u, this.#survey(o.w)) + (this.box ? TALL : 0) + MARGIN <= this.highest; }

  /** Has the ship been moved from under the crane? */
  #strayed() { const at = this.locate(this.job.column, target); return Math.abs(at.u - this.job.u) > 0.8 || Math.abs(at.w - this.job.w) > 0.8; }

  /** Move spreader and crane towards the job.  True when the spreader sits on the box, or the box on its place. */
  #go(dt) {
    const { u, w, H, job } = this, at = this.locate(job.column, target), hang = this.box ? TALL : 0;
    const contact = at.top + hang;
    this.map ??= this.#survey(at.w);
    const off = Math.abs(w.x - at.w);
    if (off > (this.rolling ? 0.004 : 0.1) || w.v) {       // small ones are the ship breathing
      this.rolling = true;
      const safe = Math.min(this.highest, this.#over(u.x, at.u) + hang + MARGIN);
      const up = H.x >= safe - 0.05;
      H.to(up ? H.x : safe, dt);
      if (up) { w.to(at.w, dt); u.to(at.u, dt); }
      this.sound.beep = up && Math.abs(w.v) > 0.1;
      return false;
    }
    if (this.rolling) { this.rolling = false; this.sound.beep = false; this.game.emit('statics'); }                  // trucks go round the legs where they are now
    const there = Math.abs(u.x - at.u) < 0.06;
    H.to(there ? contact : Math.min(this.highest, Math.max(this.#over(u.x, at.u) + hang + MARGIN, contact + 0.5)), dt);
    // as far towards it as the present height allows
    const direction = Math.sign(at.u - u.x);
    let free = u.x;
    if (this.#over(u.x, u.x) + hang + MARGIN * 0.6 <= H.x || there) {
      free = at.u;
      if (!there) for (let v = u.x; (at.u - v) * direction > 0; v += direction * 0.5) if (this.#over(v, v) + hang + MARGIN * 0.6 > H.x) { free = v - direction * 0.8; break; }
    }
    u.to(free, dt);
    return there && Math.abs(H.x - contact) < 0.012;
  }

  step(dt) {
    const { game, actor } = this, before = this.w.x;
    if (this.waiting) {
      if (this.hold) this.#settleIn(this.waiting);
      this.waiting = null;
    }
    if (this.check && (this.check += dt) > 2) {
      this.check = 0;
      if (this.hold) { this.#inspect(); if (this.boom) this.shipThere = this.#bays().length > 0; }
    }
    if (this.boom) this.#luff(dt);
    this.#work(dt);
    this.trolley.set(this.u.x);
    this.hoist.set(this.H.x - this.rail);
    if (this.w.x !== before) {
      this.#stand();
      for (const wheel of this.wheels) wheel.node.rotation.z -= (this.w.x - before) / wheel.radius;
    }
    this.sound.engine = clamp(0.15 + (Math.abs(this.H.v) / this.H.speed + Math.abs(this.u.v) / this.u.speed) * 0.35, 0, 1);
  }

  /** Without a ship the boom goes up, and the crane sorts boxes ashore. */
  #luff(dt) {
    const { boom } = this;
    this.shipThere ??= this.#bays().length > 0;
    const inside = this.u.x < this.gauge / 2 - 5.8;
    this.lonely = this.shipThere ? 0 : (this.lonely ?? 0) + dt;
    if (this.shipThere) boom.aim(0);
    else if (inside && this.lonely > 6) boom.aim(80);
    const d = boom.goal - boom.value;
    if (Math.abs(d) > 0.01) boom.set(boom.value + clamp(d, -1.6 * dt, 1.6 * dt));
  }
  get boomReady() { return !this.boom || this.boom.value < 0.02 || this.boom.goal > 1; }

  #work(dt) {
    const { game } = this, { cargo } = game;
    if (this.job) {
      if (!cargo.ok(this.job.column) || this.#strayed() || !this.job.put && !this.job.column.boxes.length || this.job.put && this.job.column.boxes.length >= this.job.column.cap) return this.#cancel();
      if (!this.#go(dt)) {
        if ((this.job.time += dt) > 150) this.#cancel();
        return;
      }
      const { column, put } = this.job;
      if (!put) this.box = cargo.take(column, this.actor.model, this.seat);
      else { cargo.put(column, this.box, this.actor.model); this.box = null; this.turns--; }
      this.H.v = 0;
      this.from = { column, ship: !!column.hold.afloat, u: this.u.x };
      game.emit('clank', this.actor);
      this.#cancel();
      this.timer = between(0.8, 1.6);
      return;
    }
    if (!this.goal && [this.u.stop(dt), this.w.stop(dt), this.H.stop(dt)].includes(false)) return;      // the job vanished under way
    if ((this.timer -= dt) > 0) return void this.#walk(dt);
    if (!this.boomReady) return;
    if (this.seat && !this.box && this.turns <= 0) this.#moveOn();
    const next = this.seat ? this.#choose() : null;
    if (!next) { this.timer = between(5, 12); this.#stroll(); return; }
    this.goal = null;
    this.job = { column: next.column, u: next.u, w: next.w, put: !!this.box, time: 0 };
    cargo.claim(next.column, this.actor);
    this.map = null;
  }

  /** Nothing to carry, or nowhere to put it: the trolley goes for a walk ashore, high up. */
  #stroll() {
    const { min, max } = this.trolley;
    this.goal = { u: between(min, this.boom ? this.gauge / 2 - 6 : max), H: this.highest - between(0, 0.12) * this.rail };
  }
  #walk(dt) {
    if (!this.goal) return;
    this.H.to(this.goal.H, dt);
    if (this.H.x > this.goal.H - 1) this.u.to(this.goal.u, dt);
  }
}
const spot = {}, target = {};

/** What the crane's own frame has below the trolley's way (portal ties, sills): u in whole metres -> height. */
function outline(model) {
  const { trolley, boom } = model.joints, quayside = trolley.type === 'forward', out = new Map(), v = new THREE.Vector3(), low = trolley.node.position.y - 4;
  const moving = (node) => { for (let n = node; n; n = n.parent) if (n === trolley.node || n === boom?.node) return true; return false; };
  model.root.updateMatrixWorld(true);
  const back = model.root.matrixWorld.clone().invert(), m = new THREE.Matrix4();
  for (const { node, geometry } of model.parts) {
    if (moving(node)) continue;
    const g = model.kit.geometry(geometry), p = g.attributes.position, index = g.index.array, at = new Float32Array(p.count * 3);
    m.multiplyMatrices(back, node.matrixWorld);
    for (let i = 0; i < p.count; i++) v.fromBufferAttribute(p, i).applyMatrix4(m).toArray(at, 3 * i);
    for (let t = 0; t < index.length; t += 3) {
      let u0 = 1e9, u1 = -1e9, w0 = 1e9, w1 = -1e9, top = -1e9;
      for (let k = 0; k < 3; k++) {
        const i = 3 * index[t + k], u = quayside ? at[i] : -at[i + 2], w = quayside ? at[i + 2] : at[i];
        u0 = Math.min(u0, u); u1 = Math.max(u1, u); w0 = Math.min(w0, w); w1 = Math.max(w1, w); top = Math.max(top, at[i + 1]);
      }
      if (top > low || top < 0.5 || w0 > 6.3 || w1 < -6.3) continue;
      for (let i = Math.floor(u0); i <= u1; i++) if (!(out.get(i) >= top)) out.set(i, top);
    }
  }
  return out;
}

/** Local x, z of the crane's feet, about every metre and a half. */
function legs(actor) {
  const f = actor.footprint, out = [];
  for (let j = 0; j < f.d; j++) for (let i = 0; i < f.w; i++) if (f.solid[j * f.w + i] && (i + j) % 2 === 0) out.push([f.x0 + i + 0.5, f.z0 + j + 0.5]);
  return out;
}
