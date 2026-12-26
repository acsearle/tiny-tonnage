// Everything that moves on water: tugs, pilot boats, ferries, fishing boats, yachts.  They roam: pick a place, go there in wide
// turns, drift a while, go somewhere else.  Ships (ship.js) are the same with more inertia.
//
//   brain.wake     0..1 how much water it stirs up: speed over cruising speed.  Read by the effects.
//   brain.speed    m/s through the water
//   brain.roams    true: it is not where the document says, and no fixed obstacle for others
//   brain.lie      'under way' | 'adrift' | 'moored' | 'ashore'
import { SEA } from '../world.js';
import { between, clamp, wrap } from '../util.js';

const HORIZON = 24;                   // seconds it looks ahead

export class Boat {
  constructor(actor) {
    this.actor = actor;
    this.game = actor.game;
    const { min, max } = actor.model.item, { entry } = actor;
    this.length = max[0] - min[0];
    this.beam = max[2] - min[2];
    this.middle = (min[0] + max[0]) / 2;
    this.rings = Math.max(1, Math.ceil(this.length / this.beam / 0.8));               // circles that cover the hull
    this.cruise = (entry.speed ?? 4) * 0.8;
    this.turn = Math.max(entry.radius ?? 20, this.length * 0.6);
    this.berth = this.beam / 2 + clamp(this.length * 0.35, 3, 30);                 // room it wants on either side
    this.reach = 170;
    this.time = between(0, 100);
    this.sound = { engine: 0.15, beep: false };
    this.radars = Object.entries(actor.model.joints).filter(([name, j]) => /^(radar|wheel|fan)\d*$/.test(name) && j.turns).map(([, j]) => j);
    this.fails = 0;                   // plans in a row that led nowhere
    this.water = actor.y;
    this.home = [actor.x, actor.z];
    this.halt(between(0.5, 4));
  }

  moved() { delete this.actor.obj.live; this.water = this.actor.y; this.home = [this.actor.x, this.actor.z]; this.halt(between(1.5, 4)); }
  /** Undoing a removal puts it back where it was. */
  dispose() { const { x, z, h, obj } = this.actor; obj.live = [x, z, h]; }

  /** Lose all way and wait for `seconds`. */
  halt(seconds) {
    this.path = null;
    this.next = 0;
    this.speed = 0; this.rate = 0;
    this.course = this.actor.h;                         // where it is going, a little behind where it points
    this.heel = 0; this.trim = 0;
    this.pause = seconds;
    this.stuck = 0;
    this.astern = 0;                                    // metres to back away from something
    this.watch = 0; this.helm = 0; this.ease = 1;       // see #lookout
    this.escape = false; this.tight = false;
    this.wake = 0;
    this.still = this.actor.ashore;                     // on dry land it just stands there
    this.roams = !this.still;
    this.lie = this.still ? 'ashore' : 'adrift';
    this.sound.engine = this.still ? 0 : 0.12;
  }

  step(dt) {
    if (this.still) return;
    this.sail(dt);
    this.float(dt);
  }

  /** Ride the swell. */
  float(dt) {
    const { actor } = this, t = this.time += dt, k = clamp(12 / this.length, 0.05, 0.6), w = 0.9 * Math.sqrt(clamp(20 / this.length, 0.25, 1.5));
    actor.y = this.water + k * 0.28 * Math.sin(t * w) + k * 0.1 * Math.sin(t * w * 1.7 + 1);
    actor.roll = this.heel + k * 0.045 * Math.sin(t * w * 0.8 + 2);
    actor.pitch = this.trim + k * 0.02 * Math.sin(t * w * 1.1 + 4);
    for (const j of this.radars) j.set((j.value + 130 * dt) % 360);
  }

  sail(dt) {
    const { actor, game } = this;
    if (!this.path) {
      this.lie = 'adrift';
      this.sound.engine = 0.12;
      if (!(this.astern > 0) && (this.pause -= dt) < 0 && game.budget()) this.#plan();
    }
    const { path } = this;
    let want = 0, turn = 0;
    if (this.astern > 0) {
      this.lie = 'under way';
      want = -Math.min(1.6, 0.3 + this.astern * 0.3);
      turn = this.swing / this.turn;
      this.astern += Math.min(0, this.speed) * dt - 0.02 * dt;
    } else if (path) {
      this.lie = 'under way';
      const ahead = clamp(this.turn * 0.55, 6, 60);
      while (this.next < path.length - 1 && Math.hypot(path[this.next][0] - actor.x, path[this.next][1] - actor.z) < ahead) this.next++;
      // a place inside its turning circle would be circled for ever: let it go
      while (this.next < path.length - 1 && this.#abeam(path[this.next])) this.next++;
      const [gx, gz] = path[this.next], d = Math.hypot(gx - actor.x, gz - actor.z), last = this.next === path.length - 1;
      const error = wrap(Math.atan2(-(gz - actor.z), gx - actor.x) - actor.h);
      want = this.cruise * (1 - 0.6 * clamp(Math.abs(error), 0, 1));
      if (last) want = Math.min(want, 0.4 + Math.sqrt(0.5 * d));
      turn = error * 0.5;
      if (last && (d < Math.max(5, this.length * 0.35) || this.#abeam(path[this.next]))) { this.path = null; this.pause = between(6, 26); }
      if ((this.watch -= dt) < 0) { this.watch = 0.4; this.#lookout(); }
      if (this.helm) { want *= this.ease; turn = this.helm; }                      // keep clear
      this.stuck = this.speed < 0.25 ? this.stuck + dt : 0;
      if (this.stuck > 14) { this.path = null; this.pause = between(1, 8); this.stuck = 0; }
      this.sound.engine = clamp(0.25 + want / this.cruise * 0.6, 0, 1);
    }
    this.speed += clamp(want - this.speed, -0.6 * dt, 0.35 * dt);
    // the rudder needs way on; a little turning on the spot is left to thrusters and tugs
    const most = Math.max(Math.abs(this.speed) / this.turn, path || this.astern > 0 ? 1.5 / this.length : 0);
    this.rate += (clamp(turn, -most, most) - this.rate) * (1 - Math.exp(-dt / 1.6));
    const h = wrap(actor.h + this.rate * dt);
    this.course = wrap(this.course + wrap(h - this.course) * (1 - Math.exp(-dt * 0.8)));
    if (this.speed < 0.05) this.course = h;                                         // astern, or pivoting
    const x = actor.x + Math.cos(this.course) * this.speed * dt, z = actor.z - Math.sin(this.course) * this.speed * dt;
    if (this.#fits(x, z, h)) { actor.x = x; actor.z = z; actor.h = h; }
    else if (this.#fits(x, z, actor.h)) { actor.x = x; actor.z = z; this.rate = 0; }
    else if (this.#fits(actor.x, actor.z, h)) { actor.h = h; this.speed *= 1 - dt; }
    else {
      this.astern = this.speed > 0 || !this.astern ? this.length * between(0.6, 1.1) : 0;
      this.swing = Math.random() < 0.5 ? -3 : 3;
      this.speed = 0; this.rate = 0;
      this.path = null; this.pause = between(1, 4);
    }
    if (this.tight) this.#edge(dt);
    const v = Math.max(0, this.speed) / this.cruise;
    this.wake = clamp(v, 0, 1);
    this.heel += (this.rate * this.speed * 0.09 - this.heel) * (1 - Math.exp(-dt));               // leans out of the turn
    this.trim += (0.028 * v * v * clamp(25 / this.length, 0.1, 1) - this.trim) * (1 - Math.exp(-dt));
  }

  /** Sideways, away from what it touches. */
  #edge(dt) {
    const { actor, game: { nav } } = this, s = Math.sin(actor.h), c = Math.cos(actor.h);
    let right = 0;
    for (let i = 0; i < this.rings; i++) {
      const d = this.ring(i), x = actor.x + c * d, z = actor.z - s * d;
      right += nav.clearance(x + s * this.beam, z + c * this.beam, 'sea') - nav.clearance(x - s * this.beam, z - c * this.beam, 'sea');
    }
    const by = Math.sign(right) * 0.35 * dt, x = actor.x + s * by, z = actor.z + c * by;
    if (this.#fits(x, z, actor.h)) { actor.x = x; actor.z = z; }
  }

  /** Metres from its origin to the middle of the i-th circle of the hull. */
  ring(i) { return this.middle + this.length * ((i + 0.5) / this.rings - 0.5); }
  /** Is there water here, from stern to bow, and no other vessel, or at least more room than now? */
  #fits(x, z, h) {
    const { nav, world } = this.game, { actor } = this, r = this.beam / 2 + 0.5;
    let less = false, gain = 0, tight = false;
    for (let i = 0; i < this.rings; i++) {
      const d = this.ring(i), now = Math.min(r, nav.clearance(actor.x + Math.cos(actor.h) * d, actor.z - Math.sin(actor.h) * d, 'sea'));
      const then = Math.min(r, nav.clearance(x + Math.cos(h) * d, z - Math.sin(h) * d, 'sea'));
      if (then < now) less = true;
      if (now < r) tight = true;
      gain += then - now;
    }
    // out of a corner, or of a hull or a jetty that it was put into: one end may lose what the others gain
    if (less && !(this.escape && gain >= 0) || this.escape && !world.wet(x, z)) return false;
    this.tight = tight;
    this.escape &&= tight;
    const deep = this.#touch(x, z, h);
    return deep <= 0 || deep <= this.#touch(actor.x, actor.z, actor.h);
  }
  /** How deep it would lie in another vessel under way, in metres. */
  #touch(x, z, h) {
    const { actor, game } = this, n = this.rings, r = this.beam / 2;
    let deep = 0;
    for (let i = 0; i < n; i++) {
      const d = this.ring(i), px = x + Math.cos(h) * d, pz = z - Math.sin(h) * d, near = game.traffic.near(px, pz, r, actor);
      for (let k = 0; k < near.length; k += 4) if (near[k + 3].brain.roams) deep = Math.max(deep, r + near[k + 2] - Math.hypot(near[k] - px, near[k + 1] - pz));
    }
    return deep;
  }

  #abeam([x, z]) {
    const { actor } = this, d = Math.hypot(x - actor.x, z - actor.z);
    return d < this.turn * 1.3 && Math.abs(wrap(Math.atan2(-(z - actor.z), x - actor.x) - actor.h)) > 1.1;
  }

  /** Will it meet another vessel in the next half minute, if both go on like this?  Sets `helm`: 1 port, -1 starboard, 0 nothing in the way, and
   *  `ease`: 0..1 how fast it may go. */
  #lookout() {
    const { actor, game } = this, c = Math.cos(actor.h), s = Math.sin(actor.h), v = Math.max(this.speed, this.cruise * 0.5), bow = this.middle + this.length * 0.4;
    let soon = HORIZON;
    this.helm = 0; this.ease = 1;
    for (const other of game.actors.values()) {
      const o = other.brain;
      if (other === actor || !(o instanceof Boat) || !o.roams || other.held) continue;
      const dx = other.x - actor.x, dz = other.z - actor.z, far = (this.length + o.length) / 2;
      if (Math.hypot(dx, dz) > far + (v + o.speed) * HORIZON) continue;
      const co = Math.cos(other.h), so = Math.sin(other.h), keep = (this.beam + o.beam) / 2 + 3;
      for (let t = 0; t < soon; t += 1.5) {
        // from its middle to the nearest point of the other, a line from bow to stern
        let least = Infinity;
        for (const e of [bow, this.middle]) {
          const px = c * (e + v * t) - dx - co * o.speed * t, pz = -s * (e + v * t) - dz + so * o.speed * t, along = clamp(co * px - so * pz, o.middle - o.length / 2, o.middle + o.length / 2);
          least = Math.min(least, Math.hypot(px - co * along, pz + so * along));
        }
        if (least > keep) continue;
        const right = s * dx + c * dz, same = co * c + so * s, drift = s * co - c * so;               // where it lies and which way it goes, seen from here
        if (c * dx - s * dz < -far * 0.5) break;                                    // behind: its business
        soon = t;
        this.helm = o.speed < 0.3 || same > 0.7 ? (right > 0 ? 1 : -1) : same < -0.7 ? -1 : drift > 0 ? 1 : -1;       // round it; both to starboard; behind its stern
        const first = this.length > o.length || this.length === o.length && actor.obj.id < other.obj.id;             // the big one has right of way
        this.ease = clamp(first ? (t + 1) / 6 : (t - 2) / 14, 0, 1);
        break;
      }
    }
    if (this.helm || this.escape) return;
    // something fixed ahead that its path did not reckon with, because it turns so wide: over to the side with more room
    const room = (a) => { const d = this.length / 2 + clamp(this.turn * 0.4, 6, 40); return game.nav.clearance(actor.x + Math.cos(actor.h + a) * d, actor.z - Math.sin(actor.h + a) * d, 'sea'); };
    if (room(0) < this.beam / 2 + 1.5) { this.helm = room(0.5) >= room(-0.5) ? 1 : -1; this.ease = 0.35; }
  }

  /** Circles round vessels that lie in the way, for the search. */
  #others() {
    const { actor, game } = this, out = [];
    for (const other of game.actors.values()) {
      const o = other.brain;
      if (other !== actor && o instanceof Boat && o.roams && !other.held && o.speed < 0.3 && Math.hypot(other.x - actor.x, other.z - actor.z) < 250) o.discs((x, z, r) => { out.push(x, z, r + 1); });
    }
    return out;
  }

  #plan() {
    const { actor, game } = this, { nav } = game, avoid = this.#others();
    this.pause = between(4, 10);
    for (const berth of [this.berth, this.berth, this.beam / 2 + 2]) {
      const goal = nav.somewhere(...this.home, this.reach, berth, { medium: 'sea' }), room = this.length / 2 + 8;
      if (!goal || Math.hypot(goal[0] - actor.x, goal[1] - actor.z) < this.length || this.#taken(goal, room)) continue;
      // out of a tight corner first
      const start = nav.free(actor.x, actor.z, berth, 'sea') ? [actor.x, actor.z] : nav.nearestFree(actor.x, actor.z, berth, 60, 'sea');
      const path = start && nav.path(...start, ...goal, berth, { medium: 'sea', avoid });
      if (!path) continue;
      this.path = [[actor.x, actor.z], ...path]; this.next = 1; this.stuck = 0;
      this.escape = this.fails > 0;
      if (Math.hypot(actor.x - (this.last?.[0] ?? 1e9), actor.z - this.last?.[1]) > 5) this.fails = 0;
      this.last = [actor.x, actor.z];
      if (++this.fails < 5) return;
    }
    // shut in: turn up in open water
    const [x, z] = nav.somewhere(...this.home, this.reach, this.berth, { medium: 'sea' }) ?? [];
    if (++this.fails > (nav.free(actor.x, actor.z, this.beam / 2, 'sea') ? 20 : 6) && x !== undefined && !this.#taken([x, z], this.length / 2 + 3)) { this.fails = 0; Object.assign(actor, { x, z }); this.halt(between(1, 4)); }
  }
  /** Is another vessel there, or on its way there? */
  #taken([x, z], room) {
    for (const other of this.game.actors.values()) {
      const o = other.brain;
      if (other === this.actor || !(o instanceof Boat) || !o.roams) continue;
      const [gx, gz] = o.path?.at(-1) ?? [other.x, other.z];
      if (Math.hypot(gx - x, gz - z) < room + o.length / 2 || Math.hypot(other.x - x, other.z - z) < room + o.length / 2) return true;
    }
    return false;
  }

  /** For the lookout of others. */
  discs(put) {
    const { actor, rings: n } = this, r = this.beam / 2;
    for (let i = 0; i < n; i++) {
      const d = this.ring(i);
      put(actor.x + Math.cos(actor.h) * d, actor.z - Math.sin(actor.h) * d, r);
    }
  }

  /** Is there open water all round, out to r metres?  Reads the land itself, so that it does not see its own hull. */
  open(r) {
    const { actor, game } = this;
    for (let a = 0; a < 24; a++) for (let d = 10; d <= r; d += 10) {
      const x = actor.x + Math.cos(a * Math.PI / 12) * d, z = actor.z + Math.sin(a * Math.PI / 12) * d;
      if (!game.world.inside(x, z, 6) || game.world.height(x, z) > game.world.waterAt(x, z) - 1.2) return false;
    }
    for (const o of game.actors.values()) {
      if (o !== actor && !o.drives && !o.brain?.roams && o.y < SEA + 3 && Math.hypot(o.x - actor.x, o.z - actor.z) < r + Math.min(o.model.size.x, 60) / 2) return false;
    }
    return true;
  }
}
