// Everything on rails: which vehicles hang together, where each train goes, and the level crossings.
//
//   game.trains.trains      list of Train: { cars, speed, powered, ... }
//   game.trains.crossings   level crossings: { x, z, y, rail: { track, s }, road: { track, s }, closed: a train is near }.
//                           The same flag is set on the records of game.network.levels
//   game.trains.danger(x, z, y)     will a train be here in the next few seconds?
//
// Every rail vehicle has a brain (brains/train.js), here called a car.  Whenever something changes (a vehicle is put down or
// taken away, a line is built) the cars concerned leave their trains and are gathered again from where they stand: cars that
// are close behind each other on the track become one train.  So nothing about trains has to be saved but the positions.
//
// A train drives along its route: a list of legs { edge, dir, start, length } of the rail graph, measured in metres that grow in
// the direction of travel.  `head` is the front coupler.  Turning back turns the route round.
import { between, clamp, pick, wrap } from './util.js';

const REACH = 5;                      // couplers this close join when a vehicle is put down
const BRAKE = 0.75, SIDE = 1.1;       // m/s2: braking; comfortable in a curve
const TURN = 0.75;                    // radians: the sharpest angle between two tracks that a train can take at a switch
const KEEP = 9;                       // metres kept to another train
export const GROUP = 22;              // crossings this close on one road, such as those of a double track, close together

export class Trains {
  constructor(game) {
    this.game = game;
    this.cars = new Set();
    this.trains = [];
    this.crossings = [];
    this.dirty = false;
    this.honked = -99;                // when a horn was last heard: not too often
    game.on('statics', () => { this.dirty = true; });
    game.on('network', () => {
      this.crossings = game.network.levels.map((level) => ({ x: level.x, z: level.z, y: level.y, rail: { track: level.rail, s: level.sr }, road: { track: level.road, s: level.s }, level, closed: false }));
      for (const c of this.crossings) c.group = this.crossings.filter((o) => o.road.track === c.road.track && Math.abs(o.road.s - c.road.s) < GROUP);
      for (const t of this.trains) t.broken = true;
      this.dirty = true;
    });
    game.on('frame', () => {                                                        // building goes on while time stands still
      if (!this.dirty || !game.clock.paused) return;
      this.#gather();
      for (const t of this.trains) t.settle();
      this.#guard();
    });
  }

  add(car) { this.cars.add(car); this.dirty = true; }
  remove(car) { this.cars.delete(car); this.release(car); }
  /** The car does not stand where its train thinks any more. */
  release(car) { if (car.train) car.train.broken = true; this.dirty = true; }

  step(dt) {
    if (!this.cars.size && !this.trains.length) return;
    if (this.dirty) this.#gather();
    for (const t of this.trains) t.step(dt);
    for (const t of this.trains) if (t.met) this.#join(t, t.met);
    this.#guard();
  }

  // -------------------------------------------------------------- making trains
  #gather() {
    this.dirty = false;
    const { game } = this;
    this.trains = this.trains.filter((t) => {
      if (!t.broken && t.cars.every((c) => !c.actor.held)) return true;
      for (const c of t.cars) c.train = null;
      return false;
    });
    const pool = [];
    for (const car of this.cars) {
      if (car.train) continue;
      const spot = car.actor.held ? null : this.locate(car);
      if (spot) pool.push({ car, spot }); else { car.leave(); if (car.on) { car.on = false; game.nav.dirty = true; } }
    }
    const covered = ({ car, spot }, by) => this.trains.some((t) => t !== by && t.covers(spot, car));
    const taken = (train) => {                                                      // let every car that can join do so
      for (let found = true; found;) {
        found = false;
        for (let i = pool.length - 1; i >= 0; i--) if (!covered(pool[i], train) && train.take(pool[i].car, pool[i].spot, REACH)) { pool.splice(i, 1); found = true; }
      }
    };
    for (const t of this.trains) if (pool.length) taken(t);
    while (pool.length) {
      const first = pool.shift(), { car, spot } = first;
      if (covered(first)) { this.#aside(car); continue; }
      const train = new Train(this, car, spot);
      taken(train);
      train.start();
      this.trains.push(train);
    }
    for (const car of this.cars) if (car.train && !car.on) { car.on = true; game.nav.dirty = true; }
  }

  /** No room left on the track where it was put: it stands beside it. */
  #aside(car) {
    const { game } = this, { actor } = car, { x, z, h } = actor;
    for (const o of [5, -5, 9, -9, 13, -13, 17, -17, 21]) {
      actor.x = x + Math.sin(h) * o; actor.z = z + Math.cos(h) * o;
      if (!game.network.nearest(actor.x, actor.z, 'rail', 4.6) && ![...this.cars].some((c) => c !== car && Math.hypot(c.actor.x - actor.x, c.actor.z - actor.z) < 4 + (c.train ? 0 : 6))) break;
    }
    actor.y = game.ground(actor.x, actor.z);
    car.on = false;
    game.nav.dirty = true;
    car.leave();
  }

  /** The piece of track a car stands on: { edge, s: metres from its start, along: 1 facing its end, -1 facing its start }. */
  locate({ actor }) {
    const { x, y, z, h } = actor, p = {};
    let best = null, least = 4;
    for (const edge of this.game.network.graphs.rail.edges) {
      const { track, s0, s1 } = edge, q = track.nearest(x, z);
      if (q.d > 4) continue;
      const s = q.s >= s0 - 0.01 ? q.s : q.s + track.length;
      if (s < s0 - 0.01 || s > s1 + 0.01) continue;
      track.at(s, p);
      const cos = Math.cos(wrap(p.h - h)), cost = q.d + Math.abs(p.y - y) * 0.4 + 2 * (1 - Math.abs(cos));
      if (cost < least) { least = cost; best = { edge, s: s - s0, along: cos >= 0 ? 1 : -1 }; }
    }
    return best;
  }

  /** A train has run gently up to standing wagons: take them along. */
  #join(train, other) {
    train.met = null;
    if (!this.trains.includes(other) || !this.trains.includes(train)) return;
    this.trains.splice(this.trains.indexOf(other), 1);
    const cars = other.cars.map((car) => ({ car, spot: this.locate(car) })).filter((c) => c.spot);
    for (const { car } of cars) car.train = null;
    for (let left = cars.length; cars.length && left--;) {
      const i = cars.findIndex(({ car, spot }) => train.take(car, spot, REACH));
      if (i >= 0) cars.splice(i, 1);
    }
    if (cars.length) this.dirty = true;                                             // too long for the track: leave them
    train.pause(between(5, 9), true);
    this.game.emit('clank', train.leader.actor);
  }

  // -------------------------------------------------------------- for others
  #guard() {
    const { crossings } = this;
    for (const c of crossings) c.shut = false;
    if (crossings.length) for (const t of this.trains) t.guard(crossings);
    for (const c of crossings) c.closed = c.level.closed = c.group.some((o) => o.shut);
  }

  danger(x, z, y, margin = 2.6) {
    for (const t of this.trains) {
      if (t.speed < 0.2 || Math.hypot(x - t.x, z - t.z) > t.radius + t.speed * 7 + 10) continue;
      for (const c of t.cars) if (Math.abs(c.actor.y - y) < 4 && beside(x, z, c) < margin) return true;
      for (let i = 0; i < t.scan; i += 3) if (Math.hypot(t.ahead[i] - x, t.ahead[i + 1] - z) < margin + 0.8 && Math.abs(t.ahead[i + 2] - y) < 4) return true;
    }
    return false;
  }
}

/** Distance from x, z to the middle line of a car. */
function beside(x, z, { ax, az, bx, bz }) {
  const dx = bx - ax, dz = bz - az, t = clamp(((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1), 0, 1);
  return Math.hypot(ax + dx * t - x, az + dz * t - z);
}

// ---------------------------------------------------------------- one train
class Train {
  constructor(trains, car, spot) {
    this.trains = trains;
    this.game = trains.game;
    this.cars = [car];                // the one in front first
    car.train = this; car.facing = 1; car.slack = 0;
    const { edge, along, s } = spot, L = edge.s1 - edge.s0;
    this.legs = [{ edge, dir: along, start: 0, length: L }];
    this.head = (along > 0 ? s : L - s) + car.front;
    this.speed = 0;
    this.state = 'run';
    this.timer = 0;
    this.blocked = 0;
    this.patience = between(8, 20);
    this.ghost = 0;                   // seconds of ignoring what stands on the track
    this.nudged = false;              // did so, and still has not got away
    this.met = null;                  // standing wagons that this train has just touched
    this.still = false;
    this.honked = -99;
    this.ahead = new Float32Array(384);                                             // points of the route in front, every 3 m: x, z, y, ...
    this.scan = 0;                    // how many numbers of it are in use
    this.#layout();
  }

  get tail() { return this.head - this.length; }
  /** Where the first and the last car really are while the train closes up. */
  get front() { return this.head + this.cars[0].slack; }
  get rear() { return this.tail + this.cars.at(-1).slack; }
  get end() { const l = this.legs.at(-1); return l.start + l.length; }
  /** The car that decides: the first locomotive, or the first car. */
  get leader() { return this.cars.find((c) => c.powered) ?? this.cars[0]; }

  /** Once all cars are there: go on the way they were going. */
  start() {
    const lead = this.cars.reduce((a, b) => (Number(b.powered) - Number(a.powered) || Math.abs(b.v) - Math.abs(a.v)) > 0 ? b : a);
    if (lead.run * lead.facing < 0) this.#turn();
    this.speed = Math.abs(lead.v);
    if (this.speed < 0.5) this.pause(between(2, 5));
    this.#place(0);
  }

  /** Close up at once and show it: nobody else does while the cars stand still. */
  settle() {
    for (const c of this.cars) c.slack = 0;
    this.#place(0);
    for (const c of this.cars) c.actor.sync();
  }

  pause(seconds, back = false) { this.state = 'wait'; this.timer = seconds; this.back = back; this.speed = 0; }

  #layout() {
    let o = 0, power = 0;
    this.cruise = Infinity;
    for (const c of this.cars) {
      const [lead, trail] = c.facing > 0 ? [c.front, c.back] : [c.back, c.front];
      c.offset = o + lead;                                                          // from the head to the car's origin
      o += lead + trail;
      if (c.powered) { power++; this.cruise = Math.min(this.cruise, c.actor.entry.speed * 0.8); }
    }
    this.length = o;
    this.room = o + 2;                // a route may come back to the same place after so many metres, not sooner
    this.powered = power > 0;
    if (!power) this.cruise = 0;
    this.pull = clamp(1.1 * power / (1 + 0.12 * (this.cars.length - power)), 0.35, 0.9);
  }

  // -------------------------------------------------------------- the route
  /** Tracks that go on from the end of a leg: [{ edge, dir, turn }]. */
  #options({ edge, dir }) {
    const node = edge.nodes?.[dir > 0 ? 1 : 0], out = [];
    if (!edge.nodes) return [{ edge, dir, turn: 0 }];
    const here = dir > 0 ? 1 : 0, h = course(edge, dir, true);
    for (const e of node.edges) {
      if (e.edge === edge && e.end === here) continue;
      const d = e.end === 0 ? 1 : -1, turn = Math.abs(wrap(course(e.edge, d, false) - h));
      if (turn < TURN) out.push({ edge: e.edge, dir: d, turn });
    }
    return out;
  }
  /** Is the train itself still on the switch between legs i - 1 and i when it gets there again?  i = 0: the start, number of legs: the end. */
  #bites(i, from = 0, to = this.legs.length) {
    const { legs } = this, node = (k) => { const l = legs[Math.min(k, legs.length - 1)]; return l.edge.nodes?.[(l.dir > 0) === (k < legs.length) ? 0 : 1]; };
    const metre = (k) => (k < legs.length ? legs[k].start : this.end), here = node(i);
    for (let k = from; here && k <= to; k++) if (k !== i && node(k) === here && Math.abs(metre(k) - metre(i)) < this.room) return true;
    return false;
  }
  /** Make the route reach at least to `d`.  Returns false where the track ends. */
  #extend(d, prefer = null) {
    while (this.end < d) {
      const options = this.#options(this.legs.at(-1));
      if (!options.length || this.#bites(this.legs.length)) return false;
      let free = options.filter((o) => o.edge === prefer);
      if (!free.length) free = options.filter((o) => !this.trains.trains.some((t) => t !== this && t.stands(o.edge)));
      const { edge, dir } = pick(free.length ? free : options);
      this.legs.push({ edge, dir, start: this.end, length: edge.s1 - edge.s0 });
    }
    return true;
  }
  /** Forget the route beyond both ends of the train. */
  #trim() {
    while (this.legs.length > 1 && this.legs.at(-1).start >= Math.max(this.head, this.front)) this.legs.pop();
    while (this.legs.length > 1 && this.legs[0].start + this.legs[0].length <= Math.min(this.tail, this.rear)) this.legs.shift();
  }
  /** The same backwards: the straightest way. */
  #extendBack(d, prefer = null) {
    while (this.legs[0].start > d) {
      const { edge, dir, start } = this.legs[0], options = this.#options({ edge, dir: -dir });
      if (!options.length || this.#bites(0)) return false;
      const o = options.find((q) => q.edge === prefer) ?? options.reduce((a, b) => (b.turn < a.turn ? b : a)), length = o.edge.s1 - o.edge.s0;
      this.legs.unshift({ edge: o.edge, dir: -o.dir, start: start - length, length });
    }
    return true;
  }
  /** Does it stand on this edge, or will it be there soon? */
  stands(edge) { return this.legs.some((l) => l.edge === edge && l.start < this.head + 20 && l.start + l.length > this.tail); }

  /** Point of the route: { x, y, z, h: direction of travel }. */
  at(d, out) {
    const { legs } = this;
    let i = legs.length - 1;
    while (i > 0 && legs[i].start > d) i--;
    const { edge, dir, start, length } = legs[i], s = clamp(d - start, 0, length);
    edge.track.at(dir > 0 ? edge.s0 + s : edge.s1 - s, out);
    if (dir < 0) out.h += Math.PI;
    return out;
  }

  /** Drive back the way it came. */
  #turn() {
    const end = this.end, { tail } = this;
    this.legs = this.legs.reverse().map(({ edge, dir, start, length }) => ({ edge, dir: -dir, start: end - start - length, length }));
    this.head = end - tail;
    this.cars.reverse();
    for (const c of this.cars) { c.facing = -c.facing; c.slack = -c.slack; }
    this.#layout();
    this.blocked = 0;
  }

  /** Add a car that stands at `spot`, if that is on this train's track and at most `reach` metres from its ends. */
  take(car, spot, reach) {
    const { edge } = this.legs[0], long = car.front + car.back, size = long + reach + 1;
    if (!this.#fits(long)) return false;
    // metres between it and the car next to it, where that stands now: gaps between the others do not add up
    const gap = (o) => (o ? Math.max(o.d - (o.facing > 0 ? car.back : car.front) - this.front, this.rear - o.d - (o.facing > 0 ? car.front : car.back)) : Infinity);
    let at = this.#find(spot);
    if (gap(at) > reach) {                                                          // look down the other branch of a switch, and past the seam of a loop
      this.#trim();
      this.#extend(this.front + size, spot.edge);
      this.#extendBack(this.rear - size, spot.edge);
      at = this.#find(spot);
    }
    if (gap(at) > reach) return false;
    const { d, facing } = at, [lead, trail] = facing > 0 ? [car.front, car.back] : [car.back, car.front];
    this.#trim();
    this.room = this.length + long + 2;
    const looped = edge.nodes && this.legs.some((_, i) => i && this.#bites(i, 1, this.legs.length - 1));
    if (looped || (![this.#extend(this.head + long), this.#extendBack(this.tail - long)].some(Boolean) && this.end - this.legs[0].start < this.length + long)) {
      this.room = this.length + 2;
      return false;
    }
    const now = new Map(this.cars.map((c) => [c, this.head - c.offset + c.slack]));
    now.set(car, d);
    car.train = this; car.facing = facing; car.slack = 0;
    const i = this.cars.findIndex((c) => now.get(c) < d);
    this.cars.splice(i < 0 ? this.cars.length : i, 0, car);
    if (i === 0) this.head += lead + trail;
    this.#layout();
    if (!this.#extendBack(this.tail)) this.head += this.legs[0].start - this.tail;       // no room behind: move up
    else if (this.#taken(this.tail, long) && this.#extend(this.head + long) && !this.#taken(this.head, long)) this.head += long;
    this.#trim();
    this.#extend(this.head);
    for (const c of this.cars) c.slack = now.get(c) - (this.head - c.offset);
    this.still = false;
    return true;
  }
  /** Is another train on the route between d and d + length? */
  #taken(d, length) {
    for (let o = 0; o <= length; o += 3) {
      const p = this.at(d + o, P);
      if (this.trains.trains.some((t) => t !== this && t.cars.some((c) => Math.abs(c.actor.y - p.y) < 4 && beside(p.x, p.z, c) < 2.5))) return true;
    }
    return false;
  }
  /** Does a car at `spot` stand inside this train? */
  covers(spot, { front, back }) {
    const at = this.#find(spot);
    if (!at) return false;
    const [lead, trail] = at.facing > 0 ? [front, back] : [back, front];
    return Math.min(Math.max(this.head, this.front), at.d + lead) - Math.max(Math.min(this.tail, this.rear), at.d - trail) > 0.6;
  }
  /** Where a spot is on the route: { d, facing }, the place nearest to the train. */
  #find({ edge, s, along }) {
    let best = null, least = Infinity;
    const middle = (this.head + this.tail) / 2;
    for (const l of this.legs) {
      if (l.edge !== edge) continue;
      const d = l.start + (l.dir > 0 ? s : l.length - s);
      if (Math.abs(d - middle) < least) { least = Math.abs(d - middle); best = { d, facing: l.dir * along }; }
    }
    return best;
  }

  // -------------------------------------------------------------- driving
  step(dt) {
    if (this.still) return;
    let target = 0;
    if (this.state === 'wait') {
      if ((this.timer -= dt) <= 0 && this.powered) {
        if (this.back) this.#turn();
        this.state = 'run';
        this.patience = between(8, 20);
        if (Math.random() < 0.4) this.#horn(60);
      }
    } else if (this.powered) target = this.#pace(dt);
    const more = target - this.speed;
    this.speed = Math.max(0, this.speed + clamp(more, -1.6 * BRAKE * dt, this.pull * dt));
    const ds = this.speed * dt;
    this.head += ds;
    while (this.legs.length > 1 && this.legs[0].start + this.legs[0].length < Math.min(this.tail, this.rear) - 15) this.legs.shift();
    let loose = false;
    for (const c of this.cars) {
      if (!c.slack) continue;
      c.slack -= clamp(c.slack * (1 - Math.exp(-2 * dt)), -4 * dt, 4 * dt);
      loose = true;
      if (Math.abs(c.slack) < 0.02) { c.slack = 0; this.game.emit('clank', c.actor); }
    }
    this.#place(ds);
    const still = !this.powered && !this.speed && !loose;
    if (still) this.settle();
    this.still = still;
    const effort = this.speed ? clamp(0.35 + 0.4 * this.speed / this.cruise + (more > 0.3 ? 0.25 : 0), 0, 1) : 0.15;
    for (const c of this.cars) {
      c.still = this.still;
      c.run = c.facing;
      c.v = this.speed;
      if (c.sound) c.sound.engine += (effort - c.sound.engine) * Math.min(1, 2 * dt);
    }
  }

  /** Speed that is right just now. */
  #pace(dt) {
    const { speed, head } = this, room = speed * speed / (2 * BRAKE), look = room + 25;
    const open = this.#extend(head + Math.max(look, speed * 9));
    let v = this.cruise;
    for (let d = this.tail; d < head + room + 6; d += 6) {                          // curves, under the train and in front of it
      const w = this.#bend(d);
      v = Math.min(v, d > head ? Math.sqrt(w * w + 2 * BRAKE * (d - head)) : w);
    }
    if (!open) {
      const last = this.legs.at(-1), node = last.edge.nodes[last.dir > 0 ? 1 : 0], gap = this.end - (node.edges.length > 1 ? 8 : 4) - head;
      v = Math.min(v, Math.sqrt(2 * BRAKE * Math.max(0, gap)));
      if (gap < 0.3) { this.pause(between(12, 30), true); return 0; }
    }
    if (this.ghost > 0) this.ghost -= dt;
    const seen = this.#watch(Math.max(look, speed * 7));
    if (seen) {
      const { gap, train, actor, beyond } = seen;
      if (train && !train.powered && !train.speed && seen.square && this.#fits(train.length)) {                     // wagons to pick up
        v = Math.min(v, Math.max(0.9, Math.sqrt(2 * BRAKE * Math.max(0, gap - 5))));
        if (this.#touches(train)) { this.met = train; return 0; }
      } else {
        const meet = train && train.speed > 0.3 && Math.cos(wrap(seen.h - train.course)) < 0;
        v = Math.min(v, Math.sqrt(2 * BRAKE * Math.max(0, gap - (actor ? 4 : KEEP)) * (meet ? 0.4 : 1)));
        if (speed < 0.1 && v < 0.5) {
          const follow = train && train.speed > 0.3 && !meet;
          if ((this.blocked += follow || (actor && !beyond) ? dt * 0.3 : dt) > this.patience) {
            this.blocked = 0;
            if (actor && !beyond && !this.nudged) { this.#horn(0); this.ghost = 9; this.nudged = true; }             // somebody is asleep on the track
            else if (Math.random() < 0.5 || !this.#detour(head + gap)) this.pause(between(1, 6), true);
          }
          return 0;
        }
      }
    }
    if (speed > 1) { this.blocked = 0; this.nudged = false; }
    return v;
  }

  /** The nearest thing in the way within `reach`: { gap, h: our course there, train or actor } or null.  `beyond`: a train stands behind that actor,
   *  so that there is no use in waiting for it to go.  Our own tail does not count:
   *  it moves on as we do. */
  #watch(reach) {
    const { trains } = this.trains, { traffic } = this.game, me = this.leader.actor, most = Math.min(reach, this.end - this.head);
    let found = null;
    this.scan = 0;
    others.length = 0;
    for (const t of trains) if (t !== this && Math.hypot(t.x - this.fx, t.z - this.fz) < t.radius + reach + t.scan + 8) others.push(t);
    for (let d = 3; d < most; d += 3) {
      const p = this.at(this.head + d, P);
      if (this.scan < this.ahead.length) { this.ahead[this.scan++] = p.x; this.ahead[this.scan++] = p.z; this.ahead[this.scan++] = p.y; }
      if (found?.actor && !found.beyond) found.beyond = others.some((t) => t.speed < 0.1 && t.cars.some((c) => Math.abs(c.actor.y - p.y) < 4 && beside(p.x, p.z, c) < 3.3));
      if (found) continue;
      for (const t of others) for (const c of t.cars) {
        if (found || Math.abs(c.actor.y - p.y) > 4 || beside(p.x, p.z, c) > 3.3) continue;
        const q = this.at(this.head + d + 4, Q);
        found = { gap: d - 3, h: p.h, train: t, square: beside(q.x, q.z, c) < 0.8 };                      // square: on this very track
      }
      for (const t of others) if (!found && t.reaches(p, d, this)) found = { gap: d - 3, h: p.h, train: t };
      if (found || this.ghost > 0 || d > 45) continue;
      const actor = traffic.hit(p.x, p.z, 1.7, me);
      if (actor && actor.entry.on !== 'rail' && actor.entry.brain !== 'walker') found = { gap: d - 3, h: p.h, actor };
    }
    return found;
  }
  /** Will this train be at p before the other one, which has d metres to go? */
  reaches(p, d, other) {
    if (this.speed < 0.3) return false;
    for (let i = 0; i < this.scan && i + 3 <= d; i += 3) {                          // i + 3: metres that this one has to go
      if (Math.abs(this.ahead[i] - p.x) < 3 && Math.abs(this.ahead[i + 1] - p.z) < 3 && Math.abs(this.ahead[i + 2] - p.y) < 4 && (i + 3 < d || this.fx > other.fx)) return true;
    }
    return false;
  }
  /** Is there room for so many metres more on a plain loop?  Elsewhere the route tells, see #bites. */
  #fits(length) { const { edge } = this.legs[0]; return !!edge.nodes || this.length + length < edge.track.length - 12; }
  #touches(train) {
    const { fx, fz } = this;
    return train.cars.some((c) => Math.min(Math.hypot(c.ax - fx, c.az - fz), Math.hypot(c.bx - fx, c.bz - fz)) < 0.6);
  }

  /** Take another branch at a switch before `limit`, if there is one. */
  #detour(limit) {
    for (let i = this.legs.length - 2; i >= 0; i--) {
      const l = this.legs[i], end = l.start + l.length;
      if (end < this.head + 1) return false;
      if (end > limit) continue;
      const next = this.legs[i + 1], other = this.#options(l).filter((o) => (o.edge !== next.edge || o.dir !== next.dir));
      if (!other.length) continue;
      const { edge, dir } = pick(other);
      this.legs.length = i + 1;
      this.legs.push({ edge, dir, start: end, length: edge.s1 - edge.s0 });
      return true;
    }
    return false;
  }

  /** Speed for the curve at d. */
  #bend(d) {
    let i = this.legs.length - 1;
    while (i > 0 && this.legs[i].start > d) i--;
    const { edge, dir, start, length } = this.legs[i];
    edge.bends ??= bends(edge);
    const s = clamp(d - start, 0, length);
    return edge.bends[Math.floor((dir > 0 ? s : length - s) / 6)] ?? Infinity;
  }

  #horn(rest) {
    const now = this.game.clock.world;
    if (now - this.honked < rest || (rest && Math.abs(now - this.trains.honked) < 25)) return;
    this.honked = this.trains.honked = now;
    this.game.emit('horn', this.leader.actor);
  }

  /** Close the crossings that this train is on, or will be soon. */
  guard(crossings) {
    const { speed, head, tail } = this, from = tail - 5, to = head + (speed > 0.1 ? Math.max(28, speed * 11) : 5);
    for (const { edge, dir, start, length } of this.legs) {
      if (start > to || start + length < from) continue;
      for (const c of crossings) {
        if (c.rail.track !== edge.track) continue;
        const s = c.rail.s >= edge.s0 ? c.rail.s : c.rail.s + edge.track.length;
        if (s > edge.s1) continue;
        const d = start + (dir > 0 ? s - edge.s0 : edge.s1 - s);
        if (d < from || d > to) continue;
        c.shut = true;
        if (!c.level.closed && d > head) this.#horn(90);
      }
    }
  }

  // -------------------------------------------------------------- standing on the rails
  #place(ds) {
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    for (const c of this.cars) {
      const d = this.head - c.offset + c.slack;
      c.place(this.at(d + c.facing * c.pivots[0], P), this.at(d + c.facing * c.pivots[1], Q), ds);
      x0 = Math.min(x0, c.ax, c.bx); x1 = Math.max(x1, c.ax, c.bx); z0 = Math.min(z0, c.az, c.bz); z1 = Math.max(z1, c.az, c.bz);
    }
    this.x = (x0 + x1) / 2; this.z = (z0 + z1) / 2; this.radius = Math.hypot(x1 - x0, z1 - z0) / 2;
    const first = this.cars[0];
    [this.fx, this.fz] = first.facing > 0 ? [first.ax, first.az] : [first.bx, first.bz];
    this.course = first.actor.h + (first.facing > 0 ? 0 : Math.PI);
    let last = null;
    for (const c of this.cars) {
      if (last) couple(last, last.facing > 0 ? 1 : 0, c, c.facing > 0 ? 0 : 1); else c.uncouple(c.facing > 0 ? 0 : 1);
      last = c;
    }
    last.uncouple(last.facing > 0 ? 1 : 0);
  }
}
const P = {}, Q = {}, others = [];

/** Direction of travel over the last (`leaving`) or first 8 m of an edge. */
function course(edge, dir, leaving) {
  const L = edge.s1 - edge.s0, r = Math.min(8, L), point = (d) => edge.track.at(dir > 0 ? edge.s0 + d : edge.s1 - d);
  const a = point(leaving ? L - r : 0), b = point(leaving ? L : r);
  return Math.atan2(-(b.z - a.z), b.x - a.x);
}

/** Speed allowed by the curves of an edge, every 6 m. */
function bends(edge) {
  const L = edge.s1 - edge.s0, n = Math.floor(L / 6) + 1, out = new Float32Array(n), a = {}, b = {}, { track, s0 } = edge;
  for (let i = 0; i < n; i++) {
    track.at(s0 + i * 6 - 6, a); track.at(s0 + i * 6 + 6, b);
    out[i] = Math.max(3.2, Math.sqrt(SIDE * 12 / Math.max(1e-4, Math.abs(wrap(b.h - a.h)))));
  }
  return out;
}

/** Swing the couplers of two neighbours on their shanks so that they meet half-way. */
function couple(a, i, b, j) {
  const p = a.striker(i, P), q = b.striker(j, Q), far = Math.hypot(p.x - q.x, p.z - q.z);
  if (far > 2.6) { a.uncouple(i); b.uncouple(j); return; }
  const x = (p.x + q.x) / 2, z = (p.z + q.z) / 2;
  a.swing(i, x, z); b.swing(j, x, z);
}
