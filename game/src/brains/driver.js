// What all machines that drive share.  A behaviour is a generator, work(), that runs one step per yield and starts again when
// it ends; inside it `this.dt` is the length of the step.  Pieces to build it from, all used with yield*:
//
//   go(goal, options)         find a way to [x, z] and drive it; false if there is none or it gave up
//   follow(options)           drive along the path that the mover has; false if it gave up
//   back(metres, bend)        back up with the beeper on: the way it came if it remembers it, otherwise freely
//   toward(goal, options)     lay a way to [x, z], turning on the spot first if it has to and can;  spin(heading): only turn
//   wait(seconds)  pose({ joint: value })  search()  fail()
//
// When something is in the way: wait a moment; if two wait for each other one of them gives way; sound the horn, drive round
// the obstacle, back up and look for another way; if nothing has helped for most of a minute, squeeze out to any open place nearby;
// and at last appear somewhere else near home, but not before the eyes of the player if that can wait.
import { Vector3 } from 'three';
import { between, clamp, wrap } from '../util.js';
import { round as smooth, isWay, RAIL } from '../nav.js';
import { SEA } from '../world.js';

const SLOW = new Set(['digger', 'boom', 'crane', 'drill']);
const PATIENCE = 50;                  // seconds without getting anywhere before it hops

export class Driver {
  constructor(actor) {
    this.actor = actor;
    this.game = actor.game;
    this.mover = actor.mover;
    this.joints = actor.model.joints;
    this.cruise = actor.entry.speed * 0.62;
    this.home = [actor.obj.x, actor.obj.z];
    this.origin = this.home;          // where the player put it: home may shift a little, but never away from there
    this.sound = { engine: 0.2, beep: false };
    const { mover } = this;
    this.radius = Math.min(mover.width / 2 + 0.6, 5.2);
    this.turn = Math.max(actor.entry.radius ?? 8, mover.wheelbase * 1.3);
    this.crawls = !actor.model.wheels.length && !mover.towing;                       // on tracks: turns on the spot
    this.spins = !!actor.entry.spins && !mover.towing;                               // on wheels that all steer: does so too, with care, see spin()
    this.middle = (mover.units[0].min + mover.units[0].max) / 2;                     // of its body, ahead of the origin
    this.dizzy = 0;                   // no other try to turn on the spot before this time
    this.off = 0; this.arc = [];      // see route()
    this.rests = 0;                   // since the first of these failures
    this.taste = 'hard';
    this.reach = 110;
    this.blocker = null;              // the machine it waits for
    this.free = 0;                    // metres free ahead, when it last looked: up to `far` if nothing is there
    this.far = 0;
    this.stop = 0;                    // metres to where it has to stop next
    this.asked = 0;                   // until then somebody in front asks it to back up; it does that only while it `queues`
    this.queues = this.backing = false;
    this.look = 0;                    // steps until it looks again
    this.searched = 0;                // when it last looked for a way
    this.failures = 0;                // in a row
    this.stuck = 0;                   // seconds since it last got anywhere
    this.owes = 0;                    // metres that it has backed away from something since: to drive those again is to get nowhere
    this.anchor = [actor.x, actor.z];
    this.settles = true;              // it works round its home: when it has to leave there, home is where it goes
    this.version = 0;                 // of nav when it last made sure that it stands somewhere sensible
    this.hopped = -1e3; this.hops = 0;                                               // when it last did, and how often in a row
    this.again = false;               // lay out its place of work afresh
    this.poses = [];
    this.busy = false;                // something moved in this step
    this.run = null;
  }

  *work() { yield* this.wait(5); }

  /** The player put it somewhere. */
  moved() {
    this.home = this.origin = [this.actor.x, this.actor.z];
    this.version = this.hops = 0;
    this.reset();
  }
  reset() {
    this.mover.stop();
    this.run = null;
    this.blocker = null;
    this.waiting = this.escaping = this.backing = this.queues = false;
    this.stuck = this.owes = 0;
    this.anchor = [this.actor.x, this.actor.z];
    this.sound.beep = false;
  }

  step(dt) {
    this.dt = dt;
    this.busy = this.mover.lift.rest < 4;
    const { x, z, h } = this.actor, { nav } = this.game;
    if (this.version !== nav.version && !this.digging && (!nav.dirty || this.game.budget())) {        // the world has changed
      nav.refresh();
      this.version = nav.version;
      if (this.misplaced()) { this.reset(); this.run = this.rescue(); }
    }
    this.run ??= this.work();
    if (this.run.next().done) this.run = null;
    for (const j of this.poses) if (j.step(dt * (j.haste ?? 1))) this.busy = true;
    return this.busy || x !== this.actor.x || z !== this.actor.z || h !== this.actor.h;
  }

  /** Is that on a road or a railway, where nobody works?  Unless the player wants it to work there. */
  astray(x, z) {
    const { nav } = this.game;
    nav.refresh();
    const way = (px, pz) => isWay(nav.kind[nav.index(px, pz)]);
    return way(x, z) && !way(...this.home);
  }
  /** Free metres from x, z in the direction h, up to `most`, for something `half` metres wide to each side.  Ends at a road. */
  room(x, z, h, most, half = this.mover.width / 2) {
    const { nav } = this.game, c = Math.cos(h), s = Math.sin(h);
    let d = 0;
    while (d < most && ![-1, 0, 1].some((k) => this.astray(x + c * (d + Math.min(half, 3)) - s * k * half, z - s * (d + Math.min(half, 3)) - c * k * half)) && nav.free(x + c * (d + 1), z - s * (d + 1), Math.min(half, 3)) && !nav.built(x + c * (d + 1) - s * half, z - s * (d + 1) - c * half) &&
      !nav.built(x + c * (d + 1) + s * half, z - s * (d + 1) + c * half)) d += 1;
    return d;
  }
  /** Value of a joint that brings the point `tip` nearest to `height` above the ground; `also(value)` sets joints that go with it. */
  level(joint, height, also = () => {}) {
    const { model } = this.actor, before = joint.value, at = new Vector3(), { min, max } = joint;
    let best = before, least = Infinity;
    for (let i = 0; i <= 60; i++) {
      const v = min + (max - min) * i / 60;
      joint.set(v); also(v);
      model.root.updateMatrixWorld(true);
      const miss = Math.abs(model.root.worldToLocal(model.point('tip', at)).y - height);
      if (miss < least) { least = miss; best = v; }
    }
    joint.set(before); also(before);
    return best;
  }

  // -------------------------------------------------------------- pieces
  *wait(seconds) {
    this.sound.engine = 0.15;
    this.queues = false;
    for (let t = 0; t < seconds; t += this.dt) { this.mover.speed = 0; this.mover.settle(this.dt); yield; }
  }
  /** Until this frame has time for a search.  Not too often: whoever finds nothing must not keep the others from looking. */
  *search() {
    const { clock } = this.game;
    while (clock.world < this.searched + 0.4 || !this.game.budget()) { this.mover.speed = 0; this.mover.settle(this.dt); yield; }
    this.searched = clock.world;
  }
  /** It did not work out here.  After a few times it moves away, but first it has a rest; several if nothing is wrong with where it stands. */
  *fail(most = 3) {
    if (!this.failures) this.rests = 0;
    yield* this.wait(between(0.5, 2));
    if (++this.failures <= most && this.stuck < PATIENCE) return;
    if (this.rests++ < (this.stuck < 5 && !this.misplaced() ? 6 : this.settles ? 1 : 0)) { this.failures = most; return yield* this.wait(between(6, 15)); }
    this.failures = 0;
    yield* this.hop();
  }

  /** Send joints to values; missing ones are ignored. */
  aim(values, haste = 1) {
    for (const name in values) {
      const j = this.joints[name];
      if (!j) continue;
      j.aim(values[name]);
      j.haste = haste;
      if (!this.poses.includes(j)) this.poses.push(j);
    }
  }
  get posing() { return this.poses.some((j) => Math.abs(j.goal - j.value) > 0.02 * (j.turns ? 20 : 1)); }
  *pose(values, haste = 1) {
    this.aim(values, haste);
    this.sound.engine = 0.65;
    while (this.posing) { this.mover.speed = 0; this.mover.settle(this.dt); yield; }
  }

  /** Circles of the machines that work where they stand: the ground they need is theirs. */
  #giants() {
    const { actor, game } = this, out = [];
    for (const a of game.actors.values()) {
      if (a === actor || a.held || !SLOW.has(a.entry.brain) || Math.hypot(a.x - actor.x, a.z - actor.z) > 200) continue;
      (a.mover ?? a.brain)?.discs?.((x, z, r) => out.push(x, z, r));
    }
    return out.length ? out : null;
  }
  /** route(), round the working machines if there is a way round them. */
  way(goal, options = {}) {
    const avoid = options.avoid ?? this.#giants();
    return (avoid && this.route(goal, { ...options, avoid })) ?? this.route(goal, options);
  }
  /** way(), after a turn on the spot if it `spins` and does not get there with a gentle curve.  Where there is no room to turn it first rolls to where
   *  there is, straight ahead or back. */
  *toward(goal, options = {}) {
    let way = this.way(goal, options);
    for (let tries = 0; tries < 2 && typeof way === 'number' && this.spins; tries++) {
      if (!(yield* this.spin(this.actor.h + this.off)) && (tries || !(yield* this.#shift()))) break;
      yield* this.search();
      way = this.way(goal, options);
    }
    return typeof way === 'number' && this.spins ? this.way(goal, { ...options, spin: false }) : way;
  }
  #centre(d = 0) { const { x, z, h } = this.actor; return [x + Math.cos(h) * (this.middle + d), z - Math.sin(h) * (this.middle + d)]; }
  /** Would its body, about x, z and facing h, stand clear of buildings and on ground that it may stand on?  Traffic does not count. */
  #stands(x, z, h, y) {
    const { mover, game } = this, { nav } = game, { min, max } = mover.units[0], u = (max - min) / 2 + 0.2, v = mover.width / 2 + 0.2, c = Math.cos(h), s = Math.sin(h);
    const clear = (a, b) => {
      const px = x + c * a - s * b, pz = z - s * a - c * b, i = Math.floor(px / 2) * 2 + 0.5, j = Math.floor(pz / 2) * 2 + 0.5;
      if (nav.built(px, pz) || nav.kind[nav.index(px, pz)] === RAIL) return false;
      if (nav.clearance(px, pz) <= 0 && !(nav.built(i, j) || nav.built(i + 1, j) || nav.built(i, j + 1) || nav.built(i + 1, j + 1))) return false;       // not just a cell with a building in its other half
      return Math.abs(game.ground(px, pz, y) - y) < 0.8 + 0.15 * u;                  // nor over the edge of a bridge
    };
    for (let a = -u; a < u + 1; a += 1.5) if (!clear(Math.min(a, u), v) || !clear(Math.min(a, u), -v)) return false;
    for (let b = -v; b < v; b += 1.5) if (!clear(u, b) || !clear(-u, b)) return false;
    return true;
  }
  /** Is there room to turn by `turn` radians about x, z, from heading h?  Never on a level crossing. */
  swings(turn, x, z, h, y) {
    const { min, max } = this.mover.units[0], u = (max - min) / 2, n = Math.ceil(Math.abs(turn) * u / 1.2);
    if (this.game.trains.crossings.some((c) => Math.hypot(c.x - x, c.z - z) < u + 4)) return false;
    for (let k = 1; k <= n; k++) if (!this.#stands(x, z, h + turn * k / n, y)) return false;
    return true;
  }
  /** Roll straight to the nearest place where it can turn on the spot.  False if there is none, or if somebody is in the way. */
  *#shift() {
    const { mover, actor, game } = this, { h } = actor, shut = [false, false];
    if (game.clock.world < this.dizzy) return false;
    yield* this.search();
    for (let d = 2; d <= 26; d += 2) for (const back of [0, 1]) {
      const way = back ? -d : d, [x, z] = this.#centre(way), y = game.ground(x, z, actor.y);
      if (shut[back] ||= !this.#stands(x, z, h, y)) continue;
      if (!this.swings(2 * Math.PI, x, z, h, y)) continue;
      const [px, pz] = back ? mover.rear : mover.front;
      mover.follow([[px + Math.cos(h) * way, pz - Math.sin(h) * way]], !!back);
      this.look = 0;
      for (let waited = 0; !mover.done && waited < 6; yield) waited = this.drive() > this.dt * 0.1 ? 0 : waited + this.dt;
      const there = mover.done;
      mover.stop();
      this.look = 0;
      this.sound.beep = false;
      return there;
    }
    return false;
  }
  /** Who is in the way of the next `turn` radians?  `all`: also those who are coming. */
  #meets(turn, all) {
    const { mover, actor, game } = this, { min, max } = mover.units[0], u = (max - min) / 2, v = mover.width / 2, [x, z] = this.#centre(), r = Math.hypot(u, v), others = game.traffic.near(x, z, r + (all ? 14 : 0.5), actor);
    for (let k = 0; k < others.length; k += 4) {
      const dx = others[k] - x, dz = others[k + 1] - z, o = others[k + 3], m = o.mover;
      if (all && m?.speed > 0.4) { const [px, pz] = m.where(m.speed * 1.5, there); if (Math.hypot(px - x, pz - z) < r + m.width / 2) return o; }
      const gap = (a) => { const c = Math.cos(actor.h + a), s = Math.sin(actor.h + a); return Math.hypot(Math.max(0, Math.abs(dx * c - dz * s) - u), Math.max(0, Math.abs(dx * s + dz * c) - v)) - others[k + 2]; };
      const least = Math.min(0.3, gap(0) - 0.05);                                    // what is close already may stay so
      for (let i = 1, n = Math.ceil(Math.abs(turn) / 0.1); i <= n; i++) if (gap(turn * i / n) < least) return o;
    }
    return null;
  }
  /** Turn on the spot to `heading`, slowly, about the middle of the body: the short way or, if there is no room, the other.  False if neither
   *  is free, or if others stay in the way. */
  *spin(heading) {
    const { mover, actor, game } = this, { min, max } = mover.units[0], r = Math.hypot((max - min) / 2, mover.width / 2) + 0.4, d = wrap(heading - actor.h), [x, z] = this.#centre();
    if (Math.abs(d) < 0.02) return true;
    if (game.clock.world < this.dizzy) return false;
    const turn = [d, d - Math.sign(d) * 2 * Math.PI].find((a) => this.swings(a, x, z, actor.h, actor.y));
    if (turn === undefined) return false;
    yield* this.wait(0.8);
    const rate = 1.3 * this.cruise / r, how = { about: this.middle, ease: rate / 2.5 };
    let left = turn, look = 0, blocked = 0, hit = null;
    this.waiting = true;                                                             // whoever stands behind it is in a queue
    for (let there = false; !there; yield) {
      if (--look < 0) {
        look = 4;
        hit = this.blocker = mover.sweep ? this.#meets(clamp(left, -0.5, 0.5)) : this.#meets(left, true);
        if (!hit) mover.sweep ??= [x, z, r];
        else if (hit.brain?.queues) hit.brain.asked = game.clock.world + 1;
      }
      const h = actor.h;
      there = mover.pivot(this.dt, h + clamp(left, -3, 3), hit ? 0 : rate, how) && Math.abs(left) < 3;
      left -= wrap(actor.h - h);
      this.sound.engine = hit ? 0.15 : 0.55;
      if (!hit) blocked = 0; else if (mover.sweep || !hit.mover?.sweep) blocked += this.dt;               // another that turns will be done soon
      if (blocked > 25) break;
    }
    mover.sweep = this.blocker = null;
    mover.turning = 0;
    this.waiting = false;
    this.look = 0;
    if (blocked > 25) { this.dizzy = game.clock.world + 30; return false; }
    mover.stop();
    yield* this.wait(0.8);
    return true;
  }
  /** Drive to [x, z]. */
  *go(goal, options = {}) {
    const { mover, actor } = this;
    for (let tries = 0, wedged = 0; tries < 10 && wedged < 3; tries++) {
      yield* this.search();
      const plan = tries > 2 ? { ...options, radius: Math.min(options.radius ?? this.radius, mover.width / 2 + 0.1) } : options;          // at last it squeezes through
      const way = yield* this.toward(goal, plan), arc = this.arc;
      if (way === true) return yield* this.follow(options);
      if (way === null) return false;                                                // no way there at all
      if (this.crawls && tries < 2) {                                                // on the spot
        const to = actor.h + this.off;
        while (!mover.pivot(this.dt, to, 0.35)) { this.sound.engine = 0.6; yield; }
        continue;
      }
      // to and fro
      const [x, z] = mover.rear, far = () => Math.hypot(mover.rear[0] - x, mover.rear[1] - z);
      if (!(tries % 2 && arc.length > 3)) yield* this.back(between(6, 11) + mover.wheelbase, !tries && arc.length < 4 && mover.past > 5 ? 0 : way);      // boxed in: first out the way it came
      if (arc.length && far() < 2.5) { mover.follow(arc); yield* this.follow({ speed: this.cruise * 0.6 }); }
      if (far() < 0.5) { wedged++; const t = between(3, 6); this.stuck += t; yield* this.wait(t); }           // it can move neither way: maybe those round it can
    }
    return false;
  }

  /** Give the mover a path to the goal that it can begin from the way it faces.  Returns true, null (no way) or, if there is no
   *  room to turn towards it, the bend for backing up. */
  route(goal, { taste = this.taste, radius = this.radius, avoid = null, rest = [], spin = this.spins } = {}) {
    const { nav } = this.game, { mover, actor } = this, [x, z] = mover.front, R = this.turn;
    const path = nav.path(x, z, ...goal, radius, { taste, avoid, turn: 0 });
    if (!path || path.length < 2) return null;
    const start = nav.index(x, z), shut = avoid && nav.shut[start] !== nav.shutMark ? nav.shutMark : 0, sees = (ax, az, bx, bz) => nav.sees(ax, az, bx, bz, radius, 'land', shut);
    this.arc = [];                                                                   // the longest way round that is free
    const direct = (i, px, pz, h) => Math.abs(wrap(Math.atan2(-(path[i][1] - pz), path[i][0] - px) - h));
    const finish = (start, i) => {
      mover.follow([...start, ...smooth([start.at(-1) ?? [x, z], ...path.slice(i), ...rest], R, sees).slice(1)]);
      return true;
    };
    if (direct(1, x, z, actor.h) < 0.45) return finish([], 1);
    // turn on a circle, left or right, until it faces a later corner of the path
    const [cx, cz] = this.spins ? this.#centre() : [x, z], d = this.off = wrap(Math.atan2(-(path[1][1] - cz), path[1][0] - cx) - actor.h), side = Math.sign(d) || 1;
    for (const turn of [side, -side]) {
      let px = x, pz = z, h = actor.h;
      const arc = [];
      for (let a = 0; a < (spin ? 1.2 : 5.6); a += 0.17) {                             // no long way round for one that can turn on the spot
        h += turn * 0.17;
        const qx = px + Math.cos(h) * 0.17 * R, qz = pz - Math.sin(h) * 0.17 * R;
        if (!sees(px, pz, qx, qz)) break;
        px = qx; pz = qz;
        arc.push([px, pz]);
        for (let i = Math.min(path.length - 1, 4); i > 0; i--) {
          if (Math.hypot(path[i][0] - px, path[i][1] - pz) > 3 && direct(i, px, pz, h) < 0.15 && sees(px, pz, ...path[i])) return finish(arc, i);
        }
      }
      if (arc.length > this.arc.length + (turn === side ? 0 : 4)) this.arc = arc.slice(0, 14);
    }
    return clamp(d, -1, 1) / (R * 1.1);
  }

  /** Drive the mover's path to its end.  options.each: called before every step; returns the metres to the next stop, or false to end. */
  *follow(options = {}) {
    let waited = 0;
    this.anchor = [this.actor.x, this.actor.z];
    while (!this.mover.done) {
      if (options.each && (options.stop = options.each()) === false) return true;
      if (this.leg && this.free < 25 && this.blocker && SLOW.has(this.blocker.entry.brain) && !((this.early ?? 0) > this.game.clock.world) && this.game.budget()) {
        this.early = this.game.clock.world + 3;                                     // round a digger beside the road while there is room to swing out
        this.around(this.blocker);
      }
      const moved = this.drive(options);
      this.queues = !moved && !this.mover.back && !this.digging;
      if (this.asked > this.game.clock.world && this.queues) {
        this.asked = waited = 0;
        yield* this.back(9);
        yield* this.wait(3);
        continue;
      }
      waited = moved > this.dt * 0.1 ? 0 : waited + this.dt;
      if (waited > 20 && this.free >= 1.5 && !(options.stop < 1.5)) return false;    // nothing holds it, and yet it stands
      if (waited > 1.5 && this.free < 1.5) {
        const cleared = yield* this.resolve(waited);
        if (cleared === false) return false;
        if (cleared) waited = 0;
      }
      yield;
    }
    this.stuck = this.owes = 0;
    return true;
  }

  /** One step along the path, keeping clear of others.  Returns the distance moved. */
  drive({ speed = this.cruise, through = false, stop = Infinity } = {}) {
    const { mover, dt, actor } = this;
    if (--this.look < 0) this.#lookAhead();
    // brake for what is ahead: v2 = 2 a d
    this.stop = stop;
    const room = Math.min(this.free - 0.4, stop), v = Math.min(speed, room < 40 ? Math.sqrt(3.2 * Math.max(0, room)) : speed);
    const moved = mover.drive(dt, v, { through });
    this.free -= moved;
    this.sound.engine = clamp(0.22 + 0.6 * mover.speed / this.cruise, 0, 1);
    this.sound.beep = mover.back;
    if (Math.hypot(actor.x - this.anchor[0], actor.z - this.anchor[1]) > 5 + this.owes) { this.anchor = [actor.x, actor.z]; this.stuck = this.owes = 0; }
    return moved;
  }

  #lookAhead() {
    const { mover, actor, game } = this, w = mover.width / 2, reach = 5 + mover.speed * 0.5 + mover.speed * mover.speed / 2.8;
    const over = mover.back ? mover.tail : mover.nose, h = mover.back ? mover.rearHeading + Math.PI : actor.h, ux = Math.cos(h), uz = -Math.sin(h);
    const [fx, fz] = mover.back ? mover.rear : mover.front;
    this.look = mover.speed < 0.2 ? 4 : 2;
    this.blocker = null;
    this.free = Infinity;
    this.far = reach;
    const others = game.traffic.near(fx + ux * reach / 2, fz + uz * reach / 2, reach / 2 + w + over + (mover.speed > 1 ? 8 : 0), actor), moving = this.#movers(others, fx, fz, ux, uz);
    // not deeper into what it touches already
    mover.discs((x, z, r) => {
      for (let k = 0; k < others.length && this.free; k += 4) {
        const dx = others[k] - x, dz = others[k + 1] - z, gap = Math.hypot(dx, dz) - r - others[k + 2];
        if (gap < 0.5 && Math.hypot(dx - ux, dz - uz) - r - others[k + 2] < Math.min(-0.3, gap - 0.3) && this.#yields(others[k + 3])) { this.free = 0; this.blocker = others[k + 3]; }
      }
    }, 1);
    this.train = false;
    if (!this.free) return;
    const { nav, trains } = game;
    let rails = null;                                                                // metres to the railway that it comes to across country
    mover.ahead(Math.min(over * 0.5, 2), over + reach, 1.2, (x, z, d) => {
      // whoever will be there by then
      const t = Math.max(0, d - over) / Math.max(mover.speed, 2);
      for (let i = 0; i < moving.length && t < 3; i++) {
        const m = moving[i], k = m.k, dx = m.dx * t, dz = m.dz * t;
        if ((others[k] + dx - x) ** 2 + (others[k + 1] + dz - z) ** 2 > (w + others[k + 2]) ** 2) continue;
        this.free = Math.max(0, d - over - 1.5);
        this.blocker = others[k + 3];
        return false;
      }
      for (let k = 0; k < others.length; k += 4) {
        const ox = others[k], oz = others[k + 1];
        if ((ox - x) ** 2 + (oz - z) ** 2 > (w + 0.35 + others[k + 2]) ** 2 || (ox - fx) * ux + (oz - fz) * uz < 0.2) continue;
        this.free = Math.max(0, d - over - 0.8);
        this.blocker = others[k + 3];
        return false;
      }
      if (!this.digging && (this.leg ? game.nav.built(x, z) : game.nav.clearance(x, z) <= 0)) { this.free = Math.max(0, d - over - 1); return false; }
      if (this.leg || nav.kind[nav.index(x, z)] !== RAIL) return true;
      rails ??= d;
      if (rails > over && trains.danger(x, z, actor.y, w + 2.6)) { this.free = Math.max(0, rails - over - 2.5); this.train = true; return false; }
      return true;
    });
  }

  /** Of two that meet, who stops?  Whoever comes from beside the road, or else the younger; and nobody waits for one that stands. */
  #yields(other) {
    if (!(other.mover?.speed > 0.4)) return true;
    const mine = this.steady ? 1 : 0, his = other.brain?.steady ? 1 : 0;
    return mine === his ? this.actor.obj.id > other.obj.id : mine < his;
  }
  /** Those of the circles `others` that move across: [{ k: index of the circle, dx, dz: metres per second }].  Two on the road have their lanes, and
   *  junctions see to the rest. */
  #movers(others, fx, fz, ux, uz) {
    const out = [], { mover } = this;
    let last = null, v = null;
    for (let k = 0; k < others.length; k += 4) {
      const other = others[k + 3];
      if (other !== last) {
        last = other; v = null;
        const m = other.mover;
        if (m?.speed > 0.4 && !(this.steady && other.brain?.steady) && this.#yields(other)) {
          const [x, z] = m.back ? m.rear : m.front, to = m.where(m.speed * 2, there);
          v = [(to[0] - x) / 2, (to[1] - z) / 2];
        }
      }
      if (v && (others[k] - fx) * ux + (others[k + 1] - fz) * uz > -mover.length) out.push({ k, dx: v[0], dz: v[1] });
    }
    return out;
  }

  /** Something is in the way for `waited` seconds.  Returns true if there is a way on now, false to give up this path, undefined to
   *  wait.  May take many steps. */
  *resolve(waited) {
    const { game, actor, mover } = this;
    const other = this.blocker, kind = other ? this.#standoff() : this.train ? 'train' : 'wall';
    this.stuck += this.dt * (kind === 'train' ? 0.1 : kind === 'queue' ? 0.5 : 1);
    if (this.stuck > PATIENCE) { yield* this.hop(); return false; }
    if (kind === 'queue' || kind === 'train') return undefined;
    if (other) {
      if (waited < (kind === 'mine' ? 2 : this.leg ? 12 : 7)) return undefined;
      if (waited % 9 < this.dt) game.emit('horn', actor);
      if ((this.tried ??= 0) > game.clock.world) return undefined;                  // not again so soon
      this.tried = game.clock.world + between(4, 7);
    }
    yield* this.search();
    if (this.around(other)) { game.emit('horn', actor); return true; }
    if (mover.back) return false;
    const [x, z] = [actor.x, actor.z];
    yield* this.back(between(6, 12) + Math.max(mover.nose + mover.width, this.turn));       // room to turn off
    this.owes = Math.min(40, this.owes + Math.hypot(actor.x - x, actor.z - z));
    this.anchor = [actor.x, actor.z];
    if (kind === 'mine') yield* this.wait(between(5, 8));                            // after you
    yield* this.search();
    if (this.around(other)) return true;
    if (other && this.leg) return undefined;                                        // on a road: after a while it goes on
    if (this.recover && (yield* this.recover())) return true;
    if (this.leg && ++this.failures > 1) yield* this.hop();
    return false;
  }
  /** Who should move?  'train': the first of them waits at a level crossing; 'queue': the one ahead is only waiting itself; 'mine': some wait for each other in a ring and it is my turn to give
   *  way; 'idle': the one ahead just stands there. */
  #standoff() {
    if (this.halted || this.train) return 'train';
    const seen = [this.actor];
    for (let o = this.blocker; o; o = o.brain?.blocker) {
      if (o === this.actor) {
        const turn = seen.map((a) => a.obj.id).sort((a, b) => b - a)[Math.floor(this.game.clock.world / 9) % seen.length];
        return turn === this.actor.obj.id ? 'mine' : 'queue';
      }
      if (o.brain?.halted) return 'train';
      if (seen.includes(o) || o.mover?.speed > 0.3) return 'queue';
      seen.push(o);
    }
    return seen.length > 2 || this.blocker.brain?.waiting || this.leg && this.blocker.brain?.steady ? 'queue' : 'idle';     // no overtaking of others in their lane
  }
  /** Leave the path to pass what is in the way and come back to it behind.  Returns whether that is possible. */
  around(other, most = 70) {
    const { game, mover, actor } = this, w = mover.width / 2 + 0.4;
    if (mover.back || mover.done) return false;
    let join = null, clear = 0, seen = false;
    mover.ahead(2, Math.min(most, this.limit?.() ?? most), 2, (x, z, d) => {
      if (game.traffic.hit(x, z, w, actor) || game.nav.built(x, z)) { seen = true; clear = 0; return true; }
      if (seen && ++clear > 2) { join = [x, z, d]; return false; }
      return true;
    });
    if (!join) return false;
    const avoid = [];
    if (other) (other.mover ?? other.brain).discs?.((x, z, r) => avoid.push(x, z, r));
    const start = mover.s, rest = mover.points, at = mover.at, way = this.route([join[0], join[1]], { avoid, radius: Math.min(this.radius, w + 0.4), spin: false });
    const detour = mover.points, length = mover.left();
    let passes = way === true;
    if (passes) mover.ahead(1, length + 12, 1.5, (x, z, d) => {
      if (game.traffic.hit(x, z, w - 0.1, actor) && d < length) return passes = false;
      const near = this.leg ? game.traffic.near(x, z, w + 10, actor) : [];                          // nobody coming the other way
      for (let k = 3; k < near.length; k += 4) if (near[k] !== other && near[k].mover?.speed > 0.3) return passes = false;
      return true;
    });
    mover.points = rest; mover.at = at; mover.s = start;
    if (!passes || length > join[2] * 2.5 + 25) return false;
    this.shifted?.(mover.detour(detour.slice(1), start + join[2]));
    this.look = 0;
    return true;
  }

  /** Nobody backs onto a railway, not even at a level crossing: is there one at px, pz that is not reached yet at x, z? */
  #ontoRails(x, z, px, pz) {
    const { network } = this.game, q = network.nearest(px, pz, 'rail', this.mover.width / 2 + 1.6);
    return !!q && Math.abs(q.track.at(q.s).y - this.actor.y) < 3 && q.d < q.track.nearest(x, z).d;
  }
  *back(metres, bend = 0) {
    const { mover, actor, game } = this, w = mover.width / 2;
    if (mover.speed > 0.1) for (let v = mover.speed; v > 0.1; v = mover.speed) { this.drive({ speed: 0 }); yield; if (mover.done) break; }
    const own = bend === 0 && mover.past > 2 || mover.towing && mover.past > 0, path = { points: mover.points, s: mover.s };
    this.sound.beep = true;
    mover.speed = 0;
    let look = 0, done = 0, asked = 0;
    this.backing = true;
    for (let left = own ? Math.min(metres, mover.past) : metres, t = 0; left > 0.1 && t < 30; t += this.dt) {
      if (--look < 0) {
        look = 3;
        const [x, z] = mover.rear, h = mover.rearHeading, d = mover.tail + 1.5, px = x - Math.cos(h) * d, pz = z + Math.sin(h) * d;
        const hit = game.traffic.hit(px, pz, w, actor);
        if (hit && (hit.x - x) * Math.cos(h) - (hit.z - z) * Math.sin(h) < 0) {
          this.blocker = hit;
          const { brain } = hit;                                                     // one that queues behind it makes room, and so do those behind that one
          if (asked > 7 || !(brain instanceof Driver) || brain.backing || !brain.queues) break;
          brain.asked = game.clock.world + 1;
          mover.speed = 0;
          for (let w = 0; w < 0.5; w += this.dt) { mover.settle(this.dt); yield; }
          asked += 0.5;
          look = 0;
          continue;
        }
        if (!own && !game.nav.free(px, pz, Math.min(w, 2)) || this.#ontoRails(x, z, px, pz)) break;
      }
      this.sound.engine = 0.5;
      const v = Math.min(3, this.cruise, 0.4 + left), ds = own ? mover.retrace(this.dt, v) : mover.reverse(this.dt, v, mover.towing ? 0 : bend);
      left -= ds; done += ds;
      if (own && !mover.past) break;
      yield;
    }
    mover.stop();
    this.backing = false;
    if (path.points.length && !mover.back) mover.resume(path);
    this.look = 0;
    this.sound.beep = false;
    if (bend && done < 1 && mover.past > 2) yield* this.back(metres);              // no room to swing: out the way it came in
  }

  /** Is it standing where it cannot stay: in the water, on a cliff, inside a building? */
  misplaced() {
    const { nav } = this.game, { actor, mover } = this, [x, z] = mover.front;
    if (actor.sunk) return true;
    let inside = nav.built(actor.x, actor.z);                                         // a building was put on it, or on its trailer
    if (!this.leg) mover.discs((u, v) => { inside ||= nav.built(u, v); });            // but on the road a trailer may cut a corner
    return inside || !(nav.free(actor.x, actor.z, 1) && nav.free(x, z, 1)) && !this.onRoad?.();
  }
  *rescue() {
    yield* this.wait(1.2);
    this.game.emit('horn', this.actor);
    yield* this.hop(true);
  }

  /** Out of a tight corner to some open place nearby, past everybody that stands about.  Returns whether it got away. */
  *#escape() {
    const { game, actor, mover } = this, { nav } = game, { x, z } = actor, tight = mover.width / 2 + 0.1, far = () => Math.hypot(actor.x - x, actor.z - z), strict = !!this.leg;
    if (this.over != null) return false;                                             // a straddle carrier in a row of boxes
    this.quit?.();
    this.escaping = true;
    this.failures = 0;
    mover.stop();
    if (mover.past > 10 && !strict) yield* this.back(between(15, 40));                // the way it came in is a way out
    for (let n = 0; n < 3 && far() < 8; n++) {
      yield* this.search();
      const goal = nav.somewhere(x, z, 25 + 20 * n, this.radius + 1, { least: 12, taste: n < 2 || strict ? this.taste : null, strict, from: mover.front, girth: tight, aside: mover.length / 2, tries: 40 });
      if (!goal) continue;
      const avoid = [], near = game.traffic.near(x, z, 60, actor);
      for (let k = 0; k < near.length; k += 4) avoid.push(near[k], near[k + 1], near[k + 2]);
      this.stuck = PATIENCE - 15;                                                    // not for long
      yield* this.go(goal, { avoid, radius: tight, taste: null });
    }
    this.escaping = false;
    if (far() < 8) return false;
    this.stuck = this.owes = this.failures = 0;
    return true;
  }
  /** Would the player see it vanish?  From far above it is only a puff. */
  #watched() {
    const { view } = this.game, { actor } = this, size = Math.max(actor.model.size.x, actor.model.size.z);
    if (size / view.now.mpp < 45) return false;
    at.set(actor.x, actor.y, actor.z).project(view.camera);
    const edge = 1 + size / view.now.mpp / Math.min(view.width, view.height);
    return Math.abs(at.x) < edge && Math.abs(at.y) < edge;
  }

  /** The last resort: appear at a free place near home and start afresh.  When that does not help it goes further each time, and takes its time.  `must`: it
   *  cannot stay where it is. */
  *hop(must = false) {
    if (this.escaping) return;
    const { game, actor, mover } = this, { nav } = game, r = Math.min(this.radius + 1.5, 6), nose = mover.units[0].max, { sunk } = actor;
    for (const t = game.clock.world + 45; !must; ) {
      if (yield* this.#escape()) return;
      if (game.clock.world > t || !this.#watched()) break;
      yield* this.wait(between(4, 8));
    }
    if (!must) this.hops = game.clock.world - this.hopped < 60 + 20 * this.hops ? this.hops + 1 : 0;
    if (!must && this.hops > 2) yield* this.wait(between(15, 25));
    const { origin, settles } = this, a = between(0, 2 * Math.PI), far = settles ? Math.min(this.hops, 2) * 6 : Math.min(this.hops, 6) * 16, from = [origin[0] + Math.cos(a) * far, origin[1] + Math.sin(a) * far];
    for (let n = 0; ; n++) {
      yield* this.search();
      // never over a fence, or down from the heap that it works on
      const base = [origin, this.home, [actor.x, actor.z]].find((p) => nav.zone(...p)), level = game.ground(...origin);
      const near = (x, z) => must && n > 1 || (!base || nav.joined(...base, x, z)) && !isWay(nav.kind[nav.index(x, z)]) && !(settles && n < 2 && Math.abs(game.ground(x, z) - level) > 2);
      if (n > 3 && !must) { this.reset(); yield; }                                   // stay and try again
      const spot = this.berth?.(n) ?? (() => {
        const turn = between(0, 6.28), at = (h) => (x, z) => [0, 0.25, 0.5, 0.75, 1].every((k) => {
          const d = nose - k * mover.length, px = x + Math.cos(h) * d, pz = z - Math.sin(h) * d;
          return nav.free(px, pz, this.mover.width / 2 + 0.3) && near(px, pz) && !(sunk && n < 4 && game.ground(px, pz) < SEA) && !game.traffic.hit(px, pz, mover.width / 2 + 1, actor);
        });
        for (let i = 0; i < 6; i++) {
          const h = i ? turn + i * Math.PI / 6 : actor.h, p = nav.nearestFree(...from, r, settles ? 30 + 20 * n : 70 + 60 * n, 'land', at(h));
          if (p) return [...p, h];
        }
      })();
      // joined() counts the narrowest gap: is there a way for something as wide as this?
      if (spot && !must && base && !nav.path(...base, spot[0], spot[1], Math.min(mover.width / 2 + 0.2, 3.5), { turn: 0, limit: 90000 })) { yield* this.wait(1); continue; }
      if (spot) {
        const left = { x: actor.x, y: actor.y, z: actor.z, h: actor.h };
        mover.place(...spot);
        this.version = nav.version;
        this.look = 0;
        this.hopped = game.clock.world;
        if (this.settles) this.home = [actor.x, actor.z];
        this.reset();
        this.again = true;
        game.emit('hop', actor, left);
        yield;                                                                       // for ever: reset() has thrown this run away
      }
      yield* this.wait(8);
    }
  }
}
const there = [0, 0], at = new Vector3();
