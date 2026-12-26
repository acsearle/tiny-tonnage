// Drill rigs: stand, drill down, come up, move on a few metres, and leave a neat grid of holes with a ring of spoil round each.
import { Curve, Prop, heapFor } from './arm.js';
import { Driver } from './driver.js';
import { between, clamp } from '../util.js';

const HOLES = 8;                      // heaps of spoil that stay

export class Drill extends Driver {
  constructor(actor) {
    super(actor);
    const { joints: J, points } = actor.model;
    this.feed = J.drill;
    this.bit = J.spin ?? J.auger;
    this.tip = points.tip;
    this.spin = 0;
    this.heaps ??= [];
    this.scale = clamp(actor.model.size.y / 12, 0.6, 1.6);
    this.along = 0;                   // holes in this row
    this.rows = 0;
    if (J.mast) J.mast.set(J.mast.min > 45 ? J.mast.max : J.mast.min);              // upright
  }

  reset() { super.reset(); this.#clear(); this.along = 0; }
  dispose() { this.#clear(); }
  #clear() { for (const h of this.heaps ?? []) h.dispose(); this.heaps = []; }

  /** Height of the feed at which the bit hangs `clear` metres above the ground. */
  #above(clear) {
    const p = this.actor.model.point('tip');
    return clamp(this.feed.value + this.game.ground(p.x, p.z, this.actor.y) + clear - p.y, this.feed.min, this.feed.max);
  }

  *work() {
    if (!this.feed) return yield* this.wait(60);
    yield* this.wait(between(0.4, 2));
    const { jacks } = this.joints;
    if (jacks) yield* this.pose({ jacks: jacks.min });
    yield* this.#hole();
    if (jacks) yield* this.pose({ jacks: jacks.max });
    yield* this.#onwards();
  }

  /** A few metres on; at the end of a row back to its beginning, a little to one side. */
  *#onwards() {
    const { mover, game, actor } = this, step = 4.5 * this.scale, [x, z] = mover.front, c = Math.cos(actor.h), s = Math.sin(actor.h), gap = mover.nose + step + 1;
    if (this.along < 3 && game.nav.sees(x, z, x + c * gap, z - s * gap, this.radius * 0.7)) {
      this.along++;
      mover.follow([[x + c * step, z - s * step]]);
      yield* this.follow({ speed: Math.min(1.6, this.cruise) });
    } else {
      const metres = Math.max(1, this.along) * step + between(-1, 1);
      this.along = 0;
      yield* this.back(metres, between(0.2, 0.35) / metres * (this.rows++ % 2 ? 1 : -1));
    }
  }

  *#hole() {
    this.#start();
    const { mover, game, actor, feed, sound, curve } = this;
    for (let time = 0, dust = this.first; time < curve.end; time += this.dt) {
      const turning = time < curve.end - 1 && curve.at(time) < this.up + 0.05 && time > this.first - 1;
      this.spin += ((turning ? 1 : 0) - this.spin) * Math.min(1, 1.5 * this.dt);
      if (this.bit) this.bit.set((this.bit.value - 200 * this.spin * this.dt) % 360);
      feed.set(curve.at(time));
      sound.engine = 0.35 + 0.5 * this.spin;
      if (time < this.deepest) {
        if (this.heaps.length) this.#grow(this.heaps.at(-1), time / this.deepest);
        if (time >= dust) { dust += 2.5; game.emit('dig', actor); }
      }
      mover.speed = 0;
      mover.settle(this.dt);
      this.busy = true;
      yield;
    }
  }

  #start() {
    const { feed, game, actor } = this, slow = Math.min(feed.rate, 0.5), up = this.up = this.#above(0.35), c = this.curve = new Curve(feed.value);
    let t = 1 + Math.abs(feed.value - up) / slow;
    c.to(t, up);
    const depth = Math.min(up - feed.min, 5 * this.scale) * between(0.8, 1);
    // down in two bites, lifting in between to clear the hole
    c.to(t += 1 + 0.6 * depth / slow / 0.6, up - 0.6 * depth).to(t += 2.5, up - 0.35 * depth).to(t += 1 + 0.65 * depth / slow / 0.6, up - depth);
    this.deepest = t;
    c.to(t + 1, up - depth).to(t + 2 + depth / slow, up);
    this.first = 1 + Math.abs(c.v[0] - up) / slow;
    const spec = heapFor(game, actor.x, actor.z);
    if (!spec) return;
    if (this.heaps.length >= HOLES) this.heaps.shift().dispose();
    const heap = Prop.item(game.kit, spec, actor.model.scheme), p = actor.model.point('tip');
    heap.node.position.set(p.x, game.world.height(p.x, p.z) - 0.02, p.z);
    heap.node.rotation.y = between(0, 6);
    heap.hide();
    this.heaps.push(heap);
  }
  #grow(heap, k) {
    const r = 0.95 * this.scale * Math.cbrt(clamp(k * 1.4 - 0.35, 0.001, 1));
    heap.node.scale.set(r / 5.9, r * 0.4 / 4, r / 5.9);
    heap.sync();
  }
}
