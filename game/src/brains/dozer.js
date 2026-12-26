// Bulldozers: push a strip with the blade down, lift it, back up beeping to the start of the next strip, and so on across a patch
// around home.  Now and then one that has a ripper tears the ground up first.
import { Driver } from './driver.js';
import { connect } from './road.js';
import { between, wrap } from '../util.js';

export class Dozer extends Driver {
  constructor(actor) {
    super(actor);
    const { lift, ripper } = this.joints;
    this.cruise = actor.entry.speed * 0.8;
    this.down = this.level(lift, -0.02);
    this.up = lift.min + (lift.max - lift.min) * 0.8;
    this.ripper = ripper ? [ripper.rest, Math.abs(ripper.min - ripper.rest) > Math.abs(ripper.max - ripper.rest) ? ripper.min : ripper.max] : null;
    this.patch = null;
    this.shun = [];                   // headings of patches that it could not get to
    this.strip = 0;
  }
  reset() { super.reset(); this.patch = null; this.digging = false; }

  *work() {
    if (!this.patch || this.patch.version !== this.game.nav.version || this.patch.left-- <= 0) {
      yield* this.search();
      this.patch = this.#survey();
      if (!this.patch) { this.shun = []; return void (yield* this.fail()); }
    }
    const { x, z, h, length, wide } = this.patch, c = Math.cos(h), s = Math.sin(h), at = (d, side) => [x + c * d - s * side, z - s * d - c * side];
    const side = wide * ((this.strip * 0.8) % 2 - 0.8), rip = this.ripper && this.strip % 4 === 3;
    // get to the start of the strip
    const start = at(0, side), [fx, fz] = this.mover.front;
    if (Math.hypot(start[0] - fx, start[1] - fz) > 3.5 || Math.abs(wrap(this.actor.h - h)) > 0.35) {
      this.aim({ lift: this.up });
      if (!(yield* this.go(at(-2, side), { rest: [at(this.mover.wheelbase + 3, side)] }))) { this.shun.push(h); this.patch = null; yield* this.back(between(4, 8)); return void (yield* this.fail()); }
    }
    // push
    if (rip) this.aim({ ripper: this.ripper[1] }); else yield* this.pose({ lift: this.down });
    this.game.emit('dig', this.actor);
    this.mover.follow([at(length, side)]);
    const pushed = yield* this.follow({ speed: this.cruise * (rip ? 0.6 : 0.85), each: () => {
      this.sound.engine = 0.95;
      if (!rip && this.mover.left() < 2.5) this.aim({ lift: this.down + (this.up - this.down) * 0.45 }, 0.6);
      return Infinity;
    } });
    yield* this.pose({ lift: this.up, ...(rip && { ripper: this.ripper[0] }) });
    if (!pushed) { this.patch = null; return void (yield* this.fail()); }
    this.failures = 0;
    this.shun = [];
    if (!rip) this.game.emit('clank', this.actor);
    // and back, over to the next strip
    this.strip++;
    const next = wide * ((this.strip * 0.8) % 2 - 0.8), back = this.mover.wheelbase, [rx, rz] = this.mover.rear, to = at(-back, next);
    const path = connect(rx, rz, this.mover.rearHeading + Math.PI, ...to, h + Math.PI), { nav } = this.game, half = this.mover.width / 2;
    if (path.every(([px, pz], i) => nav.sees(...(path[i - 1] ?? [rx, rz]), px, pz, half))) {
      this.mover.follow(path, true);
      yield* this.follow({ speed: this.cruise * 1.25 });
    } else yield* this.back(length);                                                // the bend would lead over an edge: the way it came
    this.sound.beep = false;
    yield* this.wait(0.6);
  }

  /** A patch of ground: x, z: start of the middle strip, h, length; wide: metres to either side. */
  #survey() {
    const { home, mover, actor } = this, { nav } = this.game, half = mover.width / 2, first = this.patch?.h ?? actor.h;
    const start = ({ x, z, h }, side) => nav.free(x - Math.cos(h) * 2 - Math.sin(h) * side, z + Math.sin(h) * 2 - Math.cos(h) * side, this.radius);
    let best = null;
    for (let i = 0; i < 8; i++) {
      const h = first + i * Math.PI / 4;
      if (this.shun.some((k) => Math.abs(wrap(k - h)) < 0.3)) continue;
      const ahead = this.room(...home, h, 16), behind = this.room(...home, h + Math.PI, 14);
      const length = ahead + behind - mover.nose - mover.tail - mover.wheelbase - 2;
      const patch = { h, length: Math.min(length, 20), x: home[0] - Math.cos(h) * (behind - mover.tail - mover.wheelbase - 1), z: home[1] + Math.sin(h) * (behind - mover.tail - mover.wheelbase - 1) };
      if (length > (best?.length ?? 0) + 3 && start(patch, 0)) best = patch;
    }
    if (!best || best.length < 4) return null;
    const { x, z, h, length } = best, mx = x + Math.cos(h) * length / 2, mz = z - Math.sin(h) * length / 2;
    const sides = Math.min(this.room(mx, mz, h + Math.PI / 2, 8 + half, 1), this.room(mx, mz, h - Math.PI / 2, 8 + half, 1)) - half;
    let wide = Math.max(0, Math.min(sides, half * 1.6));
    while (wide > 0 && !(start(best, wide * 0.8) && start(best, wide * -0.8))) wide = Math.max(0, wide - 0.5);
    return { ...best, wide, left: 14, version: nav.version };
  }
}
