// Straddle carriers: they drive over a row of containers with their legs on either side, pick one up and take it to another place in
// the row or in another one.  Rows are entered straight from an end; the load travels above everything it passes.
import { Carrier } from './lift.js';
import { TALL, LONG } from '../cargo.js';

const AIR = 0.5, TRAVEL = 0.9;        // over other boxes; over the ground
const OUT = 14;                       // free metres beyond the end of a row to line up in

export class Straddle extends Carrier {
  constructor(actor) {
    super(actor);
    this.radius = 3.6;
    this.pace = 1;
    this.#stands();
    this.goal = this.box ? TRAVEL : 3;
  }
  plans() {
    const step = LONG[this.length] + 0.7, n = this.length === 40 ? 3 : 4, row = (b, from) => Array.from({ length: n }, (_, i) => [from + i * step, b, 0]), from = 11 + step / 2;
    return [[...row(0, from), ...row(8, from)], [...row(0, from), ...row(-8, from)], row(0, from - 3)];
  }
  reset() { super.reset(); this.#stands(); }
  /** `over`: the heading of the row it stands over, or null. */
  #stands() { const { x, z, h } = this.actor; this.over = this.#columnAt(x, z, h) ? h : null; }
  misplaced() { return this.over === null && super.misplaced(); }

  /** Free on both sides of the line, for the legs? */
  #legs(x, z, h) {
    const { nav } = this.game, a = Math.sin(h) * 2.4, b = Math.cos(h) * 2.4;
    return !nav.built(x + a, z + b) && !nav.built(x - a, z - b);
  }
  /** Metres from x, z in the direction h to where the row ends and the whole machine has room, or null. */
  #end(x, z, h) {
    const { nav } = this.game, c = Math.cos(h), s = Math.sin(h);
    let clear = 0;
    for (let d = 0; d < 75; d += 1) {
      const px = x + c * d, pz = z - s * d;
      if (nav.free(px, pz, this.radius)) { if (++clear > OUT) return d - OUT; continue; }
      clear = 0;
      if (!this.#legs(px, pz, h) || !this.#columnAt(px, pz, h)) { if (nav.clearance(px, pz) < 1 && !this.#columnAt(px, pz, h, 4)) return null; }
    }
    return null;
  }
  #columnAt(x, z, h, more = 0) { return this.#row(x, z, h, -7 - more, 7 + more, 1).length > 0; }
  #row(x, z, h, x0, x1, side) { return this.game.cargo.find({ x, z, h, x0, x1, z0: -side, z1: side }); }

  /** Highest roof in the row between two points, above the machine. */
  #roof(x, z, h, to) {
    let y = 0;
    for (const c of this.#row(x, z, h, Math.min(0, to) - 13, Math.max(0, to) + 13, 1)) y = Math.max(y, this.game.cargo.top(c, {}).y - this.actor.y);
    return y;
  }

  reachable(p) {
    const { x, z } = p;
    for (const h of [p.h, p.h + Math.PI].sort(() => Math.random() - 0.5)) {
      const c = Math.cos(h), s = Math.sin(h), d = this.#end(x, z, h + Math.PI);
      if (d === null) continue;
      // no other row so near that the legs would touch it, and nothing too high to carry a box over
      const beside = this.game.cargo.find({ x, z, h, x0: -d - 6, x1: 6, z0: -4.4, z1: 4.4 }).some((o) => { const q = this.game.cargo.top(o, {}); return Math.abs(s * (q.x - x) + c * (q.z - z)) > 0.4 || Math.abs(Math.sin(q.h - h)) > 0.05; });
      if (!beside && this.#roof(x, z, h, -d) < 3 * TALL + 0.1) return { facing: h, entry: d };
    }
    return null;
  }

  *come({ x, z, facing, entry }, y) {
    const { actor, mover } = this, front = mover.units[0].front, load = this.box ? 0 : TALL;
    const dx = x - actor.x, dz = z - actor.z;
    if (this.over !== null) {
      const c = Math.cos(actor.h), s = Math.sin(actor.h), along = c * dx - s * dz, aside = s * dx + c * dz;
      if (Math.abs(aside) < 0.4 && Math.abs(Math.sin(actor.h - facing)) < 0.05 && Math.abs(along) < 45) {
        yield* this.raise(Math.max(y, this.#roof(actor.x, actor.z, actor.h, along) - load) + AIR);
        return yield* this.#shunt(x, z, along > 0);
      }
      if (!(yield* this.#exit(load))) return false;
    }
    const c = Math.cos(facing), s = Math.sin(facing), at = (d) => [x - c * d, z + s * d];
    this.goal = this.box ? TRAVEL : 2;
    if (!(yield* this.go(at(entry + OUT - 3), { rest: [at(entry + 3)] }))) return false;
    yield* this.raise(Math.max(y, this.#roof(x, z, facing, -entry) - load) + AIR);
    this.over = facing;
    return yield* this.creep(...at(-front), this.cruise * 0.6);
  }
  /** Along the row, forwards or backwards, until it stands over x, z. */
  *#shunt(x, z, forwards) {
    const { mover, actor } = this, { front, rear } = mover.units[0], d = forwards ? front : rear;
    if (Math.hypot(x - actor.x, z - actor.z) < 0.1) return true;
    this.digging = true;
    mover.follow([[x + Math.cos(this.over) * d, z - Math.sin(this.over) * d]], !forwards);
    const there = yield* this.follow({ speed: this.cruise * 0.6 });
    this.digging = false;
    return there;
  }
  /** Out of the row by the end that is nearer and free. */
  *#exit(load) {
    const { actor } = this, h = this.over = actor.h, ahead = this.#end(actor.x, actor.z, h), behind = this.#end(actor.x, actor.z, h + Math.PI);
    if (ahead === null && behind === null) { this.over = null; yield* this.hop(); return false; }
    const forwards = behind === null || ahead !== null && ahead <= behind + 8, d = (forwards ? ahead : -behind) + (forwards ? 8 : -8);
    yield* this.raise(this.#roof(actor.x, actor.z, h, d) - load + AIR);
    const there = yield* this.#shunt(actor.x + Math.cos(h) * d, actor.z - Math.sin(h) * d, forwards);
    if (there) this.over = null;
    return there;
  }
  /** Leave the row, if it can. */
  *out() {
    const { x, z, h } = this.actor;
    if (this.#end(x, z, h) !== null || this.#end(x, z, h + Math.PI) !== null) yield* this.#exit(this.box ? 0 : TALL);
  }
  *leave(y) { yield* this.raise(y + AIR); }
}
