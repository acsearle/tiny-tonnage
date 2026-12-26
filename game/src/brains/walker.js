// People.  They stroll about near the place they were put, stop, look at a machine that is at work, have a chat with somebody
// who stands about, like the edge of the water, wait for trains and step out of the way of trucks.  Who falls into the water
// swims ashore.
//
// They are cheap: a straight walk needs no search, and all of them are moved once per frame, not once per step.
import { isWay } from '../nav.js';
import { between, clamp, pick, wrap } from '../util.js';

const DRAUGHT = 1.25;                 // of a swimmer: head and shoulders are dry

const crowds = new WeakMap();         // game -> what the people share

class Crowd {
  constructor(game) {
    this.game = game;
    this.people = new Set();
    this.frame = 0;
    this.rolling = [];                // machines on the move, looked up four times a second
    this.sights = [];                 // machines worth looking at
    this.next = 0;
    game.on('frame', () => { this.frame++; });
  }
  look() {
    const { clock, actors } = this.game;
    if (clock.world < this.next && clock.world > this.next - 1) return;
    this.next = clock.world + 0.25;
    this.rolling.length = this.sights.length = 0;
    for (const a of actors.values()) {
      if (a.held || !a.brain || a.entry.brain === 'walker') continue;
      if (a.mover?.speed > 0.6) this.rolling.push(a);
      if (!a.brain.still && a.model.size.x > 3) this.sights.push(a);
    }
  }
}

export class Walker {
  constructor(actor) {
    const { game, model, obj, entry } = actor, { leg_l, leg_r, arm_l, arm_r } = model.joints;
    this.actor = actor;
    this.game = game;
    if (!crowds.has(game)) crowds.set(game, new Crowd(game));
    this.crowd = crowds.get(game);
    this.crowd.people.add(this);
    this.roams = true;
    this.still = false;
    this.home = [obj.x, obj.z];
    this.fixed = obj.y !== undefined;                                               // put on top of something: stays there
    this.legs = [leg_l, leg_r]; this.arms = [arm_l, arm_r];
    this.wide = Math.max(0.5, model.item.max[0] * 0.8);                             // a wheelbarrow needs more room
    this.pace = entry.speed * between(0.85, 1.1);
    this.tall = between(0.95, 1.05);                                                // nobody is quite the same
    model.root.scale.setScalar(this.tall);
    this.speed = 0;
    this.phase = between(0, 6);
    this.swing = 0;                   // how much the limbs swing, 0..1
    this.path = [];
    this.face = null;                 // what to look at while standing: { x, z }
    this.timer = between(0, 4);
    this.debt = 0;                    // world time not yet lived through
    this.frame = -1;
    this.check = between(0, 0.4);
    this.hold = 0;                    // seconds spent waiting for something in the way
    this.shown = 0;                   // seconds that machines have been waiting for us
    this.raise = 0;                   // right arm, degrees: pointing or waving
    this.#tread(actor.y);
    this.seen = [actor.x, actor.z];   // where `ground` was measured
  }

  moved() {
    this.home = [this.actor.x, this.actor.z];
    this.fixed = this.actor.obj.y !== undefined;
    this.path = [];
    this.face = null;
    this.speed = 0;
    this.timer = between(1, 4);
    this.#tread(this.actor.y);
  }
  dispose() { this.crowd.people.delete(this); }
  /** Stand on the ground at height y, or swim over it. */
  #tread(y) {
    const { actor, game } = this, float = game.world.waterAt(actor.x, actor.z) - DRAUGHT;
    this.swims = y <= float;
    this.ground = Math.max(y, float);
  }

  step(dt) {
    this.debt += dt;
    if (this.frame === this.crowd.frame) return false;
    this.frame = this.crowd.frame;
    dt = Math.min(this.debt, 0.4);
    this.debt = 0;
    const { actor } = this, { y } = actor;
    if ((this.check -= dt) <= 0) { this.check = 0.35; this.#mind(); }
    if (this.path.length) this.#walk(dt);
    else {
      this.speed = 0;
      if (this.face) this.#turnTo(Math.atan2(-(this.face.z - actor.z), this.face.x - actor.x), dt * 2.2);
      if ((this.timer -= dt) <= 0) this.#decide();
    }
    this.#animate(dt);
    // standing quite still: nothing to draw
    return actor.y !== y || this.speed > 0 || this.swing > 0.01 || this.turning || this.raise > 0.5;
  }

  // -------------------------------------------------------------- what to do next
  #decide() {
    const { actor, crowd, game } = this, { nav } = game, { x, z } = actor;
    this.raise = this.goal = 0;
    this.face = null;
    if (this.swims) return this.#ashore();
    crowd.look();
    const on = isWay(nav.kind?.[nav.index(x, z)]), dice = on ? 1 : Math.random();                          // do not hang about on a road or a railway
    if (dice < 0.3) {                                                               // watch a machine
      const near = crowd.sights.filter((a) => Math.hypot(a.x - x, a.z - z) < 45);
      if (near.length) {
        this.face = pick(near);
        this.goal = Math.random() < 0.25 && this.arms[1] ? between(75, 95) : 0;     // point at it
        this.timer = between(5, 14);
        return;
      }
    } else if (dice < 0.4 || this.fixed) {                                          // look around
      const a = actor.h + between(-1.6, 1.6);
      this.face = { x: x + Math.cos(a) * 10, z: z - Math.sin(a) * 10 };
      this.timer = between(3, 8);
      return;
    }
    if (nav.dirty && !game.budget()) { this.timer = 0.3; return; }
    if (dice < 0.6) {                                                               // join somebody who is standing about
      const other = [...crowd.people].find((p) => p !== this && !p.path.length && !p.fixed && Math.hypot(p.actor.x - x, p.actor.z - z) < 25
        && Math.hypot(p.actor.x - this.home[0], p.actor.z - this.home[1]) < 30);
      if (other) {
        const a = Math.atan2(z - other.actor.z, x - other.actor.x), r = 0.5 + this.wide + between(0.4, 0.8);
        const gx = other.actor.x + Math.cos(a) * r, gz = other.actor.z + Math.sin(a) * r;
        if (this.#go(gx, gz)) {
          this.friend = other;
          other.timer = Math.max(other.timer, 12);
          other.goal = 0;
          return;
        }
      }
    }
    let best = null, most = -1;
    for (let i = 0; i < 7; i++) {
      const a = Math.random() * 6.283, d = 4 + 20 * Math.sqrt(Math.random()), gx = this.home[0] + Math.cos(a) * d, gz = this.home[1] + Math.sin(a) * d;
      const k = nav.index(gx, gz);
      if (k < 0 || nav.clearance(gx, gz) < this.wide + 1 || isWay(nav.kind[k])) continue;           // not on a road or a railway
      let worth = Math.random();
      for (const [dx, dz] of SHORE) if (game.world.wet(gx + dx, gz + dz)) { worth += 0.8; break; }
      if (worth > most) { most = worth; best = [gx, gz]; }
    }
    if (!best || !this.#go(...best)) this.timer = between(0.5, 3);
  }

  #ashore() {
    const { actor, game } = this, to = game.budget() && game.nav.nearestFree(actor.x, actor.z, 1.5, 200);
    this.timer = 3;
    if (to) { this.path = [to]; this.home = to; }
  }

  #go(x, z) {
    const { actor, game } = this, { nav } = game;
    this.friend = null;
    if (nav.sees(actor.x, actor.z, x, z, this.wide)) { this.path = [[x, z]]; return true; }
    if (!game.budget()) return false;
    const path = nav.path(actor.x, actor.z, x, z, this.wide, { limit: 3000 });
    if (!path) return false;
    this.path = path.slice(1);
    return true;
  }

  // -------------------------------------------------------------- walking
  #walk(dt) {
    const { actor } = this, [x, z] = this.path[0], dx = x - actor.x, dz = z - actor.z, d = Math.hypot(dx, dz);
    if (d < 0.25) {
      this.path.shift();
      if (!this.path.length) this.#arrive();
      return;
    }
    const turned = this.#turnTo(Math.atan2(-dz, dx), dt * 5), want = this.hold > 0 ? 0 : (this.swims ? 0.7 : this.hurry ? 2.3 : 1) * this.pace * clamp(1.2 - Math.abs(turned), 0, 1);
    this.speed += clamp(want - this.speed, -5 * dt, 4 * dt);
    const s = Math.min(d, this.speed * dt);
    actor.x += dx / d * s; actor.z += dz / d * s;
    this.phase += s / this.tall * 4.3;                                              // radians per metre: two steps are 1.46 m
    this.#stand();
  }
  #stand() {
    const { actor } = this, { nav, world } = this.game, k = nav.kind ? nav.index(actor.x, actor.z) : -1;
    if (k >= 0 && !isWay(nav.kind[k])) this.#tread(world.height(actor.x, actor.z) + this.game.floors.at(actor.x, actor.z));
    else if (Math.hypot(actor.x - this.seen[0], actor.z - this.seen[1]) > 0.4) {
      this.#tread(this.game.footing(actor.x, actor.z, actor.y));
      this.seen[0] = actor.x; this.seen[1] = actor.z;
    }
  }
  #arrive() {
    this.speed = 0;
    this.timer = between(2, 9);
    const { friend } = this;
    if (friend && !friend.path.length) {
      this.face = friend.actor;
      friend.face = this.actor;
      this.timer = between(8, 20);
      friend.timer = this.timer + between(-2, 3);
    }
    this.friend = null;
  }

  #turnTo(h, most) {
    const d = wrap(h - this.actor.h);
    this.actor.h = wrap(this.actor.h + clamp(d, -most, most));
    this.turning = Math.abs(d) > 0.01;
    return d;
  }

  /** A few times a second: trains, trucks and what else is in the way. */
  #mind() {
    const { actor, crowd, game } = this, { x, z } = actor;
    crowd.look();
    if (this.fixed) return;
    if (!this.path.length) this.#stand();                                           // the land may have changed
    if (this.swims) return;
    const inside = game.trains.danger(x, z, actor.y);
    this.hurry = inside;
    if (inside && !this.path.length) return this.#step(x, z, actor.h + (Math.random() < 0.5 ? 1.57 : -1.57), 5);
    // a truck is coming: out of its way
    let near = false;
    for (const a of crowd.rolling) {
      const rx = x - a.x, rz = z - a.z, reach = a.mover.length / 2 + 4 + a.mover.speed * 2.2;
      if (Math.abs(rx) > reach + 20 || Math.abs(rz) > reach + 20) continue;
      const c = Math.cos(a.h), s = Math.sin(a.h), along = c * rx - s * rz, side = s * rx + c * rz, half = a.mover.width / 2;
      if (along < -a.mover.length || along > reach || Math.abs(side) > half + 1.6) continue;
      near = true;
      if (Math.abs(side) > half + 0.9 && !this.path.length) continue;
      this.hurry = true;
      const way = side >= 0 ? 1 : -1;
      if (!this.#step(x, z, a.h - way * Math.PI / 2, half + 2.2 - Math.abs(side))) this.#step(x, z, a.h + way * Math.PI / 2, half + 2.2 + Math.abs(side));
      break;
    }
    this.shown = near ? this.shown + 0.35 : Math.max(0, this.shown - 0.35);
    if (!this.path.length) return;
    const [px, pz] = this.path[0], d = Math.hypot(px - x, pz - z) || 1, r = 1.2 + this.wide, ax = x + (px - x) / d * r, az = z + (pz - z) / d * r;
    if (!inside && !this.hurry && game.trains.danger(ax, az, actor.y)) this.hold += 0.35;                           // let the train pass
    else if (!this.hurry && game.traffic.hit(ax, az, 0.6, actor)) {
      if ((this.hold += 0.35) > 2.5) { this.path = []; this.hold = 0; this.timer = 0.2; }
    } else this.hold = 0;
  }
  /** Step aside. */
  #step(x, z, h, metres) {
    const gx = x + Math.cos(h) * metres, gz = z - Math.sin(h) * metres;
    if (!this.game.nav.free(gx, gz, 0.5)) return false;
    this.path = [[gx, gz]];
    this.friend = null;
    this.hold = 0;
    return true;
  }

  // -------------------------------------------------------------- the figure
  #animate(dt) {
    const { actor, legs, arms } = this, go = clamp(this.speed / 1.1, 0, 1.25);
    this.swing += (go - this.swing) * Math.min(1, 8 * dt);
    if (!go && this.swing < 0.02) this.swing = 0;
    this.raise += ((this.path.length ? 0 : this.goal ?? 0) - this.raise) * Math.min(1, 4 * dt);
    const a = Math.sin(this.phase) * this.swing;
    if (legs[0]) { legs[0].set(27 * a); legs[1].set(-27 * a); }
    if (this.swims) {
      const t = this.game.clock.world * 2.4 + this.pace * 40;
      arms[0]?.set(50 + 40 * Math.sin(t)); arms[1]?.set(50 - 40 * Math.sin(t));
      actor.y = this.ground + 0.09 * Math.sin(t);
      return;
    }
    if (arms[0]) { arms[0].set(-22 * a); arms[1].set(22 * a + this.raise); }
    actor.y = this.ground + (legs[0] ? -0.045 : 0.05) * this.swing * Math.abs(a ? Math.sin(this.phase) : 0) * this.tall;
  }

  /** Machines see somebody in front of them, but not for ever: then it is up to us. */
  discs(put) { if (this.shown > 0 && this.shown < 5) put(this.actor.x, this.actor.z, 0.4); }
}
const SHORE = [[6, 0], [-6, 0], [0, 6], [0, -6]];
