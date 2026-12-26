// Machines that carry containers about, and the telehandler with its pallets.
//
// Carrier: a yard of its own.  It lays out a few columns of boxes near the place where it was put (a fixed hold of cargo.js), so that
// there is always something to do, and also uses boxes of others that stand near: stacks put down by the player, the yards of cranes.
// Stacker: reach stackers and empty handlers come up to the long side of a box, square to it.
import * as THREE from 'three';
import { Driver } from './driver.js';
import { Prop } from './arm.js';
import { Hold, TALL, WIDE, LONG } from '../cargo.js';
import { RAIL } from '../nav.js';
import { between, clamp, pick, wrap } from '../util.js';

const D = Math.PI / 180, UP = new THREE.Vector3(0, 1, 0), v = new THREE.Vector3(), spot = {};

/** Moves a load straight up and down by whatever joints the machine has.  `at`: where the load is in the space of the machine. */
class Hoist {
  constructor(model, at) {
    const { boom, tilt, lift, extend, extend2 } = this.joints = model.joints;
    this.arms = [extend, extend2].filter(Boolean);
    const inRoot = (node) => { model.root.updateMatrixWorld(true); return model.root.worldToLocal(node.getWorldPosition(new THREE.Vector3())); };
    const load = () => { model.root.updateMatrixWorld(true); return model.root.worldToLocal(at(new THREE.Vector3())); };
    const now = load();
    tilt?.set(0);
    if (boom) {
      const values = [boom.value, ...this.arms.map((j) => j.value)];
      boom.set(0); for (const j of this.arms) j.set(0);
      const p = inRoot(boom.node), t = inRoot(tilt.node).sub(p), end = load();
      this.pivot = p; this.arm = t;
      this.end = end.sub(p).sub(t);                                                 // from the head of the boom to the load, always level
      this.x = Math.max(now.x, p.x + t.x + this.end.x + 0.6);
      boom.set(values[0]); this.arms.forEach((j, i) => j.set(values[i + 1]));
    } else {
      const was = lift.value;
      lift.set(lift.min); this.joints.lift2?.set(0);
      const low = load();
      this.zero = low.y - lift.min;
      this.x = low.x;
      if (low.y > 0) lift.min -= low.y;                                              // all the way down to the ground
      lift.set(was);
    }
    this.v = 0;
    this.set(now.y);
  }
  set(y) {
    const { joints } = this;
    this.y = y;
    if (!this.pivot) { joints.lift.set(y - this.zero); joints.lift2?.set((y - this.zero) / 2); return; }
    const { pivot, arm, end } = this, dx = this.x - end.x - pivot.x, dy = y - end.y - pivot.y;
    const reach = Math.sqrt(Math.max(0, dx * dx + dy * dy - arm.y * arm.y)), a = (Math.atan2(dy, dx) - Math.atan2(arm.y, reach)) / D;
    joints.boom.set(clamp(a, joints.boom.min, joints.boom.max));
    for (const j of this.arms) j.set(clamp((reach - arm.x) / this.arms.length, j.min, j.max));
    joints.tilt.set(-joints.boom.value);
  }
  /** One step towards height y; true when there. */
  step(dt, y, speed) {
    const d = y - this.y, want = Math.sign(d) * Math.min(speed, Math.sqrt(1.2 * Math.abs(d)));
    this.v += clamp(want - this.v, -1.2 * dt, 1.2 * dt);
    if (Math.abs(d) < 0.01 || Math.abs(this.v * dt) >= Math.abs(d) && this.v * d > 0) { this.v = 0; this.set(y); return true; }
    this.set(this.y + this.v * dt);
    return false;
  }
}

/** What the lifting machines share: the hoist, and putting away their things while the player holds them. */
class Lifter extends Driver {
  constructor(actor, at) {
    super(actor);
    this.taste = 'yard';
    this.hoist = new Hoist(actor.model, at);
    this.goal = null;                 // height the load goes to while it drives
    this.pace = 0.8;                  // m/s up and down
    this.frame = null;                // { x, z, y, h }: where its yard was laid out
    this.last = [actor.x, actor.z, actor.h];
    this.unhook = this.game.on('pick', (a) => { if (a === actor) this.show(false); });
  }
  step(dt) {
    if (this.goal !== null) { this.busyHoist = true; if (this.hoist.step(dt, this.goal, this.pace)) this.goal = null; }
    const out = super.step(dt) || this.busyHoist;
    this.busyHoist = false;
    this.last = [this.actor.x, this.actor.z, this.actor.h];
    return out;
  }
  moved() {
    const { actor, last } = this;
    this.show(true);
    this.digging = false;
    if (Math.hypot(actor.x - last[0], actor.z - last[1]) < 0.01 && Math.abs(wrap(actor.h - last[2])) < 0.001) return void this.reset();       // put back
    super.moved();
    this.again = this.bare = true;
  }
  *raise(y) {
    this.goal = y;
    this.sound.engine = 0.75;
    while (this.goal !== null) { this.mover.speed = 0; this.mover.settle(this.dt); yield; }
  }
  /** Slowly straight on to the point where the front axle has to be. */
  *creep(x, z, speed = 1) {
    this.digging = true;
    this.mover.follow([[x, z]]);
    const there = yield* this.follow({ speed });
    this.digging = false;
    return there;
  }
  /** World position of a point in the frame of the yard: metres ahead and to the right. */
  at(a, b, { x, z, h } = this.frame) { return [x + Math.cos(h) * a + Math.sin(h) * b, z - Math.sin(h) * a + Math.cos(h) * b]; }
}

export class Carrier extends Lifter {
  constructor(actor) {
    const seat = actor.game.cargo.seat(actor.model);
    super(actor, (out) => seat.node.localToWorld(out.copy(seat.position)));
    this.seat = seat;
    this.length = seat.length;
    this.settles = false;             // its yard stays where it is
    this.hold = new Hold(this.game, actor, [], { fixed: true });
    this.box = null;
    this.shy = new Map();             // columns that it could not get to: when to try again
    const { state } = actor.obj;
    this.bare = !state;               // needs a yard
    if (state) this.#restore(state);
  }

  show(on) { this.hold.node.visible = on; }
  reset() { super.reset(); this.#drop(); }
  #drop() { for (const c of this.claims ?? []) this.game.cargo.release(c); this.claims = []; }
  /** Among boxes is where it has to be, so only what is on top of it counts. */
  misplaced() { return this.actor.sunk || this.game.nav.built(this.actor.x, this.actor.z); }
  /** Keep others away from a column until the job is done. */
  claim(column) { this.game.cargo.claim(column, this.actor); (this.claims ??= []).push(column); }

  state() {
    const r = (n) => Math.round(n * 100) / 100, { box, hold, frame } = this;
    if (!frame) return undefined;
    return { frame: [frame.x, frame.y, frame.z, frame.h].map(r), yard: hold.columns.map((c) => [c.x, c.y, c.z, c.turn].map(r)), boxes: hold.pack(), ...(box && { box: box.tint + (box.flip ? 6 : 0) }) };
  }
  #restore({ frame: [x, y, z, h], yard, boxes, box }) {
    this.#place({ x, y, z, h });
    for (const [cx, cy, cz, turn] of yard) this.hold.add({ x: cx, y: cy, z: cz, turn, length: this.length, cap: 3 });
    this.hold.fill(boxes);
    if (box !== undefined) this.box = this.game.cargo.give(this.actor.model, this.seat, this.length, box % 6, box > 5);
  }
  dispose() {
    this.#drop();
    this.actor.obj.state = this.state();
    this.unhook();
    this.hold.close();
  }
  #place(frame) {
    this.frame = frame;
    this.hold.node.position.set(frame.x, frame.y, frame.z);
    this.hold.node.rotation.y = frame.h;
    this.hold.node.updateMatrixWorld(true);
  }

  *work() {
    const { game, hold } = this;
    if (this.bare || this.checked !== game.nav.version) {
      yield* this.search();
      if (this.bare || this.#blocked()) this.#layOut();
      this.checked = game.nav.version;
    }
    this.#drop();
    yield* this.search();
    const done = this.box ? yield* this.deliver() : yield* this.collect();
    if (done) { this.failures = this.rests = 0; return void (yield* this.wait(between(0.3, 1.5))); }
    yield* this.wait(between(2, 4));
    if (done === null) {                                                             // nothing that it could do now
      if (this.rests++ % 12 === 0 && !hold.columns.some((c) => !this.shy.has(c))) this.bare = true;                                  // not even at home: another yard
      yield* this.#stroll();
    } else if (++this.failures % 12 === 0) yield* this.hop();
    if (this.over == null && [...game.actors.values()].some((a) => a.brain?.blocker === this.actor)) {               // idle, and in somebody's way
      yield* this.search();
      const spot = game.nav.somewhere(...this.home, 45, this.radius + 1, { least: 12, from: this.mover.front, aside: this.mover.length / 2 });
      if (spot) yield* this.go(spot);
    } else if (this.failures % 2 === 0 && this.over === undefined) yield* this.back(between(5, 10));
    hold.changed();
  }

  /** Nothing to carry just now: go and stand somewhere else, and see to the spreader on the way. */
  *#stroll() {
    if (this.over != null) yield* this.out();                                        // a straddle carrier leaves its row first
    if (this.over == null) {
      yield* this.search();
      const spot = this.game.nav.somewhere(...this.home, 45, this.radius + 1, { least: 8, from: this.mover.front, girth: this.radius, aside: this.mover.length / 2 });
      if (spot) yield* this.go(spot);
      yield* this.raise(between(1.5, 5));
    }
    yield* this.wait(between(3, 8));
  }

  /** Has something been built on the yard? */
  #blocked() {
    const { hold, game } = this;
    return hold.columns.some((c) => {
      const p = game.cargo.top(c, {});
      return !game.cargo.clear(p.x, p.z, p.h, this.length, this.frame.y + c.y, { but: hold, margin: 0.1 });
    });
  }
  /** The container cranes near home. */
  #yards() { return [...this.game.actors.values()].filter((a) => a.brain?.spans && !a.held && Math.hypot(a.x - this.home[0], a.z - this.home[1]) < 140).map((a) => a.brain); }
  /** Could it get at a box of its own that stood there? */
  suits() { return true; }
  /** Find room for the yard round home and stand the boxes there. */
  #layOut() {
    const { hold, game, actor } = this, first = !this.frame, words = hold.pack().replace(/[ -]/g, ''), [x, z] = this.home, yards = this.#yards();
    hold.clear();
    this.shy.clear();
    this.#drop();
    this.bare = false;
    let best = [];
    for (const turn of [0, 0.5, -0.5, 1]) for (const plan of this.plans()) {
      const frame = { x, z, y: game.ground(x, z), h: wrap((first ? actor.h : hold.node.rotation.y) + turn * Math.PI) }, list = [];
      for (const [a, b, along] of plan) {
        const [px, pz] = this.at(a, b, frame), y = game.ground(px, pz);
        if (Math.hypot(px - actor.x, pz - actor.z) < this.length / 5 + 6) continue;
        if (yards.some((g) => g.spans(px, pz)) || [-0.4, 0, 0.4].some((k) => game.traffic.hit(px + Math.cos(frame.h + along) * k * this.length * 0.3, pz - Math.sin(frame.h + along) * k * this.length * 0.3, 3, null))) continue;
        if (game.cargo.clear(px, pz, frame.h + along, this.length, y, { but: hold, margin: 0.5 }) && this.suits({ x: px, y, z: pz, h: frame.h + along })) list.push({ x: a, z: b, y: y - frame.y, turn: along, length: this.length, cap: 3 });
      }
      if (list.length > best.length) { best = list; best.frame = frame; }
    }
    this.#place(best.frame ?? { x, z, y: actor.y, h: actor.h });
    for (const c of best) hold.add(c);
    const boxes = first ? Array.from({ length: Math.round(best.length * 1.5) }, () => Math.floor(Math.random() * 6)) : [...words];
    const piles = best.map(() => '');
    for (let i = 0; boxes.length && piles.some((p) => p.length < 3); i++) if (piles[i % piles.length].length < 3 && (!first || Math.random() < 0.7)) piles[i % piles.length] += boxes.shift();
    if (best.length) hold.fill(piles.map((p) => p || '-').join(' '));
    game.emit('statics');
    game.nav.refresh();
    this.busyHoist = true;
  }

  /** come(), and if that fails this column is left alone for a while. */
  *#visit(job, y) {
    if (yield* this.come(job, y)) return this.game.cargo.ok(job.column);
    this.shy.set(job.column, this.game.clock.world + 200);
    return false;
  }
  /** Columns that it can get at, best first: [{ column, ...this.reachable() }]. */
  choices(options) {
    const { game } = this, [x, z] = this.home, r = 60, list = [], yards = this.#yards().filter((g) => !g.quayside);
    const across = (p) => { const n = Math.ceil(Math.hypot(p.x - x, p.z - z) / 3); for (let i = 1; i < n; i++) if (game.network.onRoad(x + (p.x - x) * i / n, z + (p.z - z) * i / n)) return true; return false; };
    for (const column of game.cargo.find({ x, z, h: 0, x0: -r, x1: r, z0: -r, z1: r }, { length: this.length, claimer: this.actor, ...options })) {
      if (column.hold.afloat || column.hold.actor.mover && column.hold !== this.hold) continue;
      const p = game.cargo.top(column, {});
      if (yards.some((g) => g.spans(p.x, p.z))) continue;                           // a gantry crane sees to those, and rolls over whoever comes in
      if (this.shy.get(column) > game.clock.world) continue;
      const way = this.reachable(p, column);
      if (way) list.push({ column, ...p, ...way, score: Math.random() * 40 + Math.hypot(p.x - this.actor.x, p.z - this.actor.z) * 0.4 - (column.hold === this.hold ? 0 : 15) + (across(p) ? 60 : 0) });
    }
    return list.sort((a, b) => a.score - b.score);
  }
  *collect() {
    const [job] = this.choices({ full: true }), { game, actor } = this;
    if (!job) return null;
    this.claim(job.column);
    if (!(yield* this.#visit(job, job.y - actor.y - TALL)) || !job.column.boxes.length) return false;
    yield* this.raise(job.y - actor.y - TALL);
    this.box = game.cargo.take(job.column, actor.model, this.seat);
    game.emit('clank', actor);
    this.from = job.column;
    yield* this.wait(0.6);
    yield* this.leave(job.y - actor.y - TALL);
    return true;
  }
  *deliver() {
    const { game, actor } = this, job = this.choices({ room: true }).find((o) => o.column !== this.from);
    if (!job) { this.from = null; return null; }
    this.claim(job.column);
    if (!(yield* this.#visit(job, job.y - actor.y)) || job.column.boxes.length >= job.column.cap) return false;
    yield* this.raise(job.y - actor.y);
    game.cargo.put(job.column, this.box, actor.model);
    this.box = null;
    game.emit('clank', actor);
    yield* this.wait(0.6);
    yield* this.leave(job.y - actor.y);
    return true;
  }
}

const CARRY = 1.2, STAGE = 9, NEAR = 3.3;

export class Stacker extends Carrier {
  constructor(actor) {
    super(actor);
    this.ahead = this.hoist.x - this.mover.units[0].front;                           // of the box before the front axle
    this.goal = CARRY;
  }
  plans() {
    const step = LONG[this.length] + 1.2, far = this.length === 40 ? [18, 15] : [15, 13], a = Math.PI / 2;
    return far.map((d) => [[d, 0, a], [d, step, a], [d, -step, a], [-d, 0, a]]);
  }
  suits(p) { return !!this.reachable(p, { hold: this.hold }); }
  /** Would it stand on a road or railway while it picks up a box?  c, s: the direction it faces. */
  #inTheWay(p, c, s, far) {
    const { nav, network } = this.game;
    for (let d = 2; d <= far; d += 2) {
      const x = p.x - c * d, z = p.z + s * d;
      if (network.onRoad(x, z, this.mover.width / 2) || nav.kind[nav.index(x, z)] === RAIL) return true;
    }
    return false;
  }
  /** From which side can it come?  Returns the direction it faces then, or null. */
  reachable(p, column) {
    const { nav, cargo } = this.game, [fx, fz] = this.mover.front, wide = LONG[this.length] / 2, stage = this.ahead + STAGE, own = column.hold === this.hold ? 0 : this.mover.wheelbase + this.mover.tail;            // at home its tail may stick out for a moment
    if (p.y - this.actor.y > 9) return null;
    for (const h of [p.h + Math.PI / 2, p.h - Math.PI / 2].sort(() => Math.random() - 0.5)) {
      const c = Math.cos(h), s = Math.sin(h);
      if (!nav.free(p.x - c * stage, p.z + s * stage, this.radius) || !nav.joined(fx, fz, p.x - c * stage, p.z + s * stage, 'land', this.radius) || this.#inTheWay(p, c, s, stage + own)) continue;
      let open = true;
      for (let d = WIDE / 2 + 1.8; open && d < stage; d += 1) for (let b = -wide; b <= wide; b += 2) if (nav.built(p.x - c * d - s * b, p.z + s * d - c * b)) { open = false; break; }
      const between = open && cargo.find({ x: p.x, z: p.z, h, x0: -stage, x1: -1, z0: -wide - 1, z1: wide + 1 }).some((o) => o !== column);
      if (open && !between) return { facing: h };
    }
    return null;
  }
  *come({ x, z, facing }, y) {
    const c = Math.cos(facing), s = Math.sin(facing), at = (d) => [x - c * (this.ahead + d), z + s * (this.ahead + d)];
    this.goal = CARRY;
    if (!(yield* this.go(at(STAGE), { rest: [at(NEAR)] }))) return false;
    yield* this.raise(y + 0.5);
    return yield* this.creep(...at(0));
  }
  *leave(y) {
    yield* this.raise(y + 0.5);
    yield* this.back(NEAR + 1.5);
    this.goal = CARRY;
    yield* this.back(this.turn * 0.6);
  }
}

/** Takes pallets from one spot to another, sometimes one on top of the other. */
export class Handler extends Lifter {
  constructor(actor) {
    const { cargo } = actor.model.points, { kit } = actor.game;
    super(actor, (out) => cargo.getWorldPosition(out));
    actor.model.root.updateMatrixWorld(true);
    const inverse = cargo.matrixWorld.clone().invert(), parts = [];
    for (const { node, geometry } of actor.model.parts) for (let n = node; n; n = n.parent) if (n === cargo) parts.push({ geometry, matrix: new THREE.Matrix4().multiplyMatrices(inverse, node.matrixWorld) });
    this.load = cargo;
    this.props = [0, 1].map(() => new Prop(kit, parts, actor.model.scheme));
    this.loose = [...this.props];     // those that are neither on the ground nor on the forks: hidden
    const { min, max } = this.props[0];
    this.foot = -min.y; this.tall = max.y - min.y;
    this.middle = (min.x + max.x) / 2;
    this.ahead = this.hoist.x - this.mover.units[0].front;
    this.spots = [];
    this.again = true;
    this.goal = this.foot + 0.45;
    const own = this.mover.discs.bind(this.mover);
    this.mover.discs = (fn, most) => { own(fn, most); if (!most && !this.actor.held) for (const o of this.spots) if (o.pile.length) fn(o.x, o.z, 0.9); };
    const { state } = actor.obj;
    if (state) {
      this.again = false;
      this.load.visible = state.load;
      this.spots = state.spots.map(([x, z, h]) => ({ x, z, h, pile: [] }));
      state.spots.forEach(([, , , n], i) => { for (let k = 0; k < n; k++) this.#stand(this.spots[i]); });
    }
    this.show(true);
  }
  state() { return this.spots.length ? { load: this.load.visible, spots: this.spots.map((o) => [...[o.x, o.z, o.h].map((n) => Math.round(n * 100) / 100), o.pile.length]) } : undefined; }
  show(on) { for (const p of this.props) if (on && !this.loose.includes(p)) p.sync(); else p.hide(); }
  dispose() { this.actor.obj.state = this.state(); this.unhook(); for (const p of this.props) p.dispose(); }

  *work() {
    const { game } = this;
    if (this.again || this.checked !== game.nav.version || this.spots.some((o) => !this.#fits(o))) {              // a crane may have put something there
      yield* this.search();
      if (this.again || this.spots.some((o) => !this.#fits(o))) this.#layOut();
      this.checked = game.nav.version;
      if (this.spots.length < 2) { yield* this.wait(5); this.again = true; return void (yield* this.hop()); }
    }
    const full = this.load.visible, o = pick(this.spots.filter((a) => a !== this.from && (full ? a.pile.length < 2 : a.pile.length)));
    if (!o) { this.from = null; return void (yield* this.wait(2)); }
    const c = Math.cos(o.h), s = Math.sin(o.h), at = (d) => [o.x - c * (this.ahead + d), o.z + s * (this.ahead + d)];
    this.goal = this.foot + 0.45;
    if (!(yield* this.go(at(7), { rest: [at(2.6)] }))) { this.again = true; yield* this.back(between(3, 6)); return void (yield* this.fail()); }
    this.failures = 0;
    const y = game.ground(o.x, o.z) - this.actor.y + this.foot + (o.pile.length - (full ? 0 : 1)) * this.tall;
    yield* this.raise(full ? y + 0.3 : y);
    if (!(yield* this.creep(...at(0), 0.8))) return;
    yield* this.raise(y);
    if (full) this.#set(o); else { const p = o.pile.pop(); p.hide(); this.loose.push(p); this.load.visible = true; }
    game.emit('clank', this.actor);
    this.from = o;
    yield* this.wait(0.5);
    if (!full) yield* this.raise(y + 0.35);
    yield* this.back(3.2);
    this.goal = this.foot + 0.45;
    yield* this.back(between(2, 4));
  }
  /** Stand one of the loose ones on a pile. */
  #stand(o) {
    const p = this.loose.pop();
    p.node.position.set(o.x, this.game.ground(o.x, o.z) + this.foot + o.pile.length * this.tall, o.z);
    p.node.quaternion.setFromAxisAngle(UP, o.h);
    p.sync();
    o.pile.push(p);
  }
  /** The load stays where it is. */
  #set(o) {
    const p = this.loose.pop();
    this.load.updateWorldMatrix(true, false);
    p.node.position.setFromMatrixPosition(this.load.matrixWorld);
    p.node.quaternion.setFromAxisAngle(UP, this.actor.h);
    p.sync();
    o.pile.push(p);
    this.load.visible = false;
  }
  #fits({ x, z, h }) {
    const { nav, network } = this.game, d = this.ahead + 7, sx = x - Math.cos(h) * d, sz = z + Math.sin(h) * d, road = network.nearest(x, z, 'road', 12);
    // nor among the loads of a crane
    for (const a of this.game.actors.values()) for (const p of a.brain?.places ?? []) {
      const k = clamp(((p.x - x) * (sx - x) + (p.z - z) * (sz - z)) / (d * d), 0, 1), size = Math.max(1, ...a.brain.loads.map((l) => l.size));
      if (Math.hypot(x + (sx - x) * k - p.x, z + (sz - z) * k - p.z) < size + 1.2 + (this.radius - 1.2) * k) return false;
    }
    return nav.free(x, z, 1) && nav.free(sx, sz, this.radius) && nav.sees(sx, sz, x, z, 1) && !network.nearest(x, z, 'rail', 4.5) && !(road && road.d < road.track.type.width / 2 + 1.5);
  }
  #layOut() {
    for (const o of this.spots) for (const p of o.pile) { p.hide(); this.loose.push(p); }
    this.spots = [];
    this.again = false;
    this.from = null;
    const start = this.actor.h;
    for (let i = 0; i < 16 && this.spots.length < 3; i++) {
      const h = wrap(start + i * Math.PI / 8 * 5), d = this.ahead + 8, o = { x: this.home[0] + Math.cos(h) * d, z: this.home[1] - Math.sin(h) * d, h, pile: [] };
      if (this.#fits(o) && this.spots.every((a) => Math.hypot(a.x - o.x, a.z - o.z) > 5)) this.spots.push(o);
    }
    // one waits on the ground, the other is on the forks
    const o = this.spots[0];
    if (o && this.loose.length > (this.load.visible ? 1 : 0)) this.#stand(o);
    if (!this.load.visible && this.loose.length) this.load.visible = true;
  }
}

/** The right one for a machine of the lift group. */
export function Lift(actor) { return actor.model.points.cargo && actor.model.joints.extend2 ? new Handler(actor) : new Stacker(actor); }
