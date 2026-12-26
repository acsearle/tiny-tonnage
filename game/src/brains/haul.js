// Haul trucks, dumpers and tipper lorries: follow a road for a while if there is one that is wide enough, drive off somewhere on
// the open ground, stop, tip the load, and go to a digger to be loaded again (digger.js: invite).  Without a digger that has time
// for them they fill up by themselves at the next stop.
//
// Where there is a crusher (a kit item with the sockets ramp_foot, ramp_head and tip) they tip there: line up outside, back up the ramp
// to the edge of the pocket, one at a time.
import { Road } from './road.js';
import { between, lerp } from '../util.js';

const docks = new WeakMap();          // crusher -> the truck that uses it

export class Haul extends Road {
  constructor(actor) {
    super(actor);
    this.lorry = actor.entry.group === 'road';
    this.taste = this.lorry ? 'hard' : 'rough';
    this.caller = 0;
    const { model } = actor;
    this.bodies = Object.keys(model.joints).filter((n) => /^tilt\d*$/.test(n));
    this.heaps = Object.keys(model.points).filter((n) => /^heap\d*$/.test(n)).map((n) => ({ node: model.points[n], full: model.points[n].scale.y }));
    this.full = actor.obj.state?.full ?? true;
    if (!this.full) this.#fill(0);
    this.host = null;                 // the brain of the digger that loads it
    this.parked = false;
    this.yardless = 0;                // it stays on the road until then
    this.dock = null;                 // the crusher it is at
    this.dockless = 0;                // no other try before this time
  }
  reset() { this.#leave(); super.reset(); }
  dispose() { this.#leave(); super.dispose(); }
  #leave() { if (this.host?.guest === this.actor) this.host.guest = null; this.host = null; this.parked = false; this.#undock(); }
  state() { return this.full ? undefined : { full: false }; }

  /** Tip and turn where it lives, not at the other end of the world. */
  leaves() { const [x, z] = this.mover.front; return this.game.clock.world > this.yardless && Math.hypot(x - this.home[0], z - this.home[1]) < Math.max(70, (this.beside ?? 0) + 30); }

  *work() {
    if (!this.full && this.heaps.length === 1 && this.bodies.length === 1 && (yield* this.fetch())) return;
    if (this.full && (yield* this.crusher())) return;
    if ((Math.random() < (this.lorry ? 0.9 : 0.6) || this.game.clock.world < this.yardless) && (yield* this.join())) yield* this.roll(between(120, this.lorry ? 900 : 450));
    yield* this.wait(between(0.2, 1));
    if (!(yield* this.roam())) {
      if (!this.onRoad()) return void (yield* this.wander());
      this.yardless = this.game.clock.world + 240;                                  // nowhere to go but the road
      return;
    }
    this.failures = 0;
    if (this.bodies.length && this.full) yield* this.tip();
    else if (!this.full) yield* this.load();
    else yield* this.wait(between(1, 4));
  }

  *tip() {
    yield* this.wait(1);
    const J = this.joints, to = (f) => Object.fromEntries(this.bodies.map((n) => [n, J[n].rest + f * ((Math.abs(J[n].max) > Math.abs(J[n].min) ? J[n].max : J[n].min) - J[n].rest) * 0.95]));
    this.aim(to(1));
    this.sound.engine = 0.8;
    const j = J[this.bodies[0]];
    let dumped = false;
    while (this.posing) {
      const f = Math.abs((j.value - j.rest) / (j.goal - j.rest || 1));
      if (f > 0.55) {
        if (!dumped) { dumped = true; this.game.emit('dump', this.actor); }
        this.#fill(Math.max(0, 1 - (f - 0.55) / 0.35));
      }
      yield;
    }
    this.full = false;
    this.#fill(0);
    yield* this.wait(1.5);
    this.game.emit('clank', this.actor);
    yield* this.pose(to(0));
  }
  // -------------------------------------------------------------- at a crusher
  #undock() {
    if (this.dock) { docks.delete(this.dock); this.digging = false; this.mover.deck = null; }
    this.dock = null;
  }
  /** Ways to back up the ramp of a crusher: { line: way of the last axle, up; front, from: where it lines up, coming from there }. */
  #ramps(a) {
    const { mover, game } = this, { ramp_foot: foot, ramp_head: head, tip } = a.model.item.sockets, c = Math.cos(a.h), s = Math.sin(a.h), half = mover.width / 2;
    const at = (u, v) => [a.x + c * u + s * v, a.z - s * u + c * v], dx = Math.cos(this.actor.h), dz = -Math.sin(this.actor.h), [rx, rz] = mover.rear;
    // the tyres of the last axle stop at the edge
    const last = Math.max(...this.actor.model.wheels.map(({ node, radius }) => { const m = node.matrixWorld.elements; return radius - (m[12] - rx) * dx - (m[14] - rz) * dz; }));
    const top = tip.at[0] - 0.7 - last, out = foot.at[0] - half - 1.5, R = Math.max(this.turn, 10), run = mover.length + 4, span = Math.hypot(mover.front[0] - rx, mover.front[1] - rz), ways = [];
    for (const [turn, side] of [[0, 1], [0.8, 1], [0.8, -1], [1.57, 1], [1.57, -1]]) for (const more of [0, 8]) {
      const line = [[top, 0], [out - more, 0]];
      for (let k = 1, n = Math.ceil(turn / 0.12); k <= n; k++) { const b = turn * k / n; line.push([out - more - R * Math.sin(b), side * R * (1 - Math.cos(b))]); }
      const [u, v] = line.at(-1), hu = -Math.cos(turn), hv = side * Math.sin(turn), front = at(u + hu * span, v + hv * span), from = at(u + hu * (span - run), v + hv * (span - run));
      const way = line.map((p) => at(...p)), stand = [...way.slice(1), front];
      if (!stand.every((p, i) => !i || game.nav.sees(...stand[i - 1], ...p, half + 0.3)) || !game.nav.sees(...from, ...front, half + 0.3)) continue;
      ways.push({ line: way.reverse(), front, from });
    }
    const height = (x, z) => {
      const u = c * (x - a.x) - s * (z - a.z), v = s * (x - a.x) + c * (z - a.z);
      if (Math.abs(v) > 8 || u < foot.at[0] || u > tip.at[0] + 3) return null;
      return a.y + foot.at[1] + (head.at[1] - foot.at[1]) * Math.min(1, (u - foot.at[0]) / (head.at[0] - foot.at[0]));
    };
    return { ways, height };
  }
  /** Take the load to a crusher nearby.  False if there is none, it is taken, or it did not work out. */
  *crusher() {
    const { game, actor, mover } = this, far = (a) => Math.hypot(a.x - actor.x, a.z - actor.z);
    if (mover.towing || this.bodies.length !== 1 || game.clock.world < this.dockless) return false;
    this.dockless = game.clock.world + between(15, 30);
    const a = [...game.actors.values()].filter((a) => !a.held && a.model.item.sockets.ramp_foot && far(a) < 260 && !docks.has(a)).sort((a, b) => far(a) - far(b))[0];
    if (!a || mover.width > 11) return false;
    yield* this.search();
    if (docks.has(a)) return false;
    const { ways, height } = this.#ramps(a);
    if (!ways.length) return false;
    docks.set(a, actor);
    this.dock = a;
    let way = null;
    for (const w of ways.slice(0, 4)) {
      if (!(yield* this.go(w.from, { rest: [w.front] }))) continue;
      if (Math.hypot(mover.front[0] - w.front[0], mover.front[1] - w.front[1]) < 3) { way = w; break; }
    }
    if (!way || !game.actors.has(a.obj.id)) { this.#undock(); return false; }
    yield* this.wait(0.6);
    this.digging = true;                                                            // the ramp is a building to everybody else
    mover.deck = height;
    mover.follow(way.line.slice(1), true);
    const up = yield* this.#creep(3.2);
    if (up) { this.failures = 0; yield* this.tip(); }
    const [x, z] = mover.front, end = way.line[0], away = Math.hypot(x - end[0], z - end[1]);
    mover.follow([...way.line.slice(0, -1).reverse().filter(([px, pz]) => Math.hypot(px - end[0], pz - end[1]) < away - 4), way.front]);
    yield* this.#creep(5);
    this.#undock();
    return up;
  }
  /** Along the mover's path at a walking pace, waiting for others but never going round them.  False if somebody will not move. */
  *#creep(speed) {
    for (let waited = 0; !this.mover.done; yield) {
      waited = this.drive({ speed: Math.min(speed, this.cruise) }) > this.dt * 0.1 ? 0 : waited + this.dt;
      if (waited > 25) return false;
    }
    this.sound.beep = false;
    return true;
  }

  /** Go to the nearest digger that has time and wait for its buckets.  False if there is none, or it did not work out. */
  *fetch() {
    const { game, actor, mover } = this, far = (a) => Math.hypot(a.x - actor.x, a.z - actor.z);
    yield* this.search();
    let bay = null;
    for (const a of [...game.actors.values()].filter((a) => a.brain?.invite && !a.held && far(a) < 160).sort((a, b) => far(a) - far(b))) if ((bay = a.brain.invite(actor))) { this.host = a.brain; break; }
    if (!bay) return false;
    const { host } = this, avoid = [];
    host.mover?.discs((x, z, r) => avoid.push(x, z, r + 1));
    const [x, z] = bay.front, there = (yield* this.go(bay.from, { rest: [bay.front], avoid })) && Math.hypot(mover.front[0] - x, mover.front[1] - z) < 3;
    this.parked = there;
    this.level = 0;
    let shown = 0;
    while (there && shown < 0.99 && host.guest === actor) {
      if (shown < this.level) { shown = Math.min(this.level, shown + 0.4 * this.dt); this.#fill(shown); this.busy = true; }
      this.sound.engine = 0.15;
      mover.speed = 0;
      mover.settle(this.dt);
      yield;
    }
    if (shown > 0.3) { this.full = true; yield* this.wait(2); }
    this.#leave();
    return this.full;
  }
  /** A bucket full, as a share of the whole load. */
  receive(share) { this.level = Math.min(1, this.level + share); }

  *load() {
    yield* this.wait(between(1, 3));
    for (let t = 0; t < 6; t += this.dt) { this.#fill(t / 6); this.busy = true; yield; }
    this.full = true;
    this.#fill(1);
    yield* this.wait(between(1, 3));
  }
  #fill(k) { for (const { node, full } of this.heaps) { node.visible = k > 0.02; node.scale.y = lerp(0.1, 1, k) * full; } }
}
