// Graders: long slow passes with the blade down at an angle, a turn at the end and back beside the last pass.  On a haul road they
// smooth the road instead.  Rollers and pavers work up and down a strip without turning.
import { Road, connect } from './road.js';
import { Driver } from './driver.js';
import { between, wrap } from '../util.js';

/** The longest clear strip through home: { x, z: middle, h, length } or null.  `h`: preferred direction. */
function strip(brain, h, most, half) {
  const { home, mover } = brain, margin = mover.nose + mover.wheelbase / 2 + 1;
  let best = null;
  for (let i = 0; i < 8; i++) {
    const a = h + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * Math.PI / 8, ahead = brain.room(...home, a, most / 2 + margin, half), behind = brain.room(...home, a + Math.PI, most / 2 + margin, half);
    const length = ahead + behind - 2 * margin, off = (ahead - behind) / 2;
    if (length > (best?.length ?? 6) + 5) best = { h: a, length, x: home[0] + Math.cos(a) * off, z: home[1] - Math.sin(a) * off };
  }
  return best;
}

export class Grader extends Road {
  constructor(actor) {
    super(actor);
    const { lift } = this.joints;
    this.settles = true;
    this.cruise = actor.entry.speed;
    this.taste = null;
    this.down = this.level(lift, 0);
    this.up = Math.abs(lift.max - this.down) > Math.abs(lift.min - this.down) ? lift.max : lift.min;
    this.angle = this.joints.blade?.rest ?? 0;
    this.plan = null;
    this.pass = 0;
  }
  reset() { super.reset(); this.plan = null; }

  *work() {
    const { game } = this, road = game.network.nearest(...this.home, 'road', 14);
    if (road && road.track.line.type === 'haul' && (yield* this.join())) {
      this.aim({ lift: this.down, blade: this.angle });
      yield* this.roll();
      this.aim({ lift: this.up });
      return;
    }
    if (!this.plan || this.plan.version !== game.nav.version) {
      yield* this.search();
      this.plan = strip(this, this.actor.h, 64, this.mover.width / 2 + 1);
      if (!this.plan) { this.aim({ lift: this.up }); return void (yield* this.wander()); }
      this.plan.version = game.nav.version;
    }
    const { x, z, h, length } = this.plan, n = this.pass % 4, side = [-0.5, 0.5, -1.4, 1.4][n] * Math.max(this.mover.width * 0.8, this.turn * 0.5), way = n % 2 ? -1 : 1;
    const at = (d) => [x + Math.cos(h) * d * way - Math.sin(h) * side, z - Math.sin(h) * d * way - Math.cos(h) * side];
    this.aim({ lift: this.up });
    const { nav } = game, [sx, sz] = at(-length / 2), [ex, ez] = at(length / 2);
    this.pass++;
    if (!nav.sees(sx, sz, ex, ez, this.radius)) { if (this.pass % 4 === 0) this.plan = null; yield* this.wait(0.3); return; }
    if (!(yield* this.go([sx, sz], { rest: [at(-length / 2 + 12)] }))) { this.plan = null; yield* this.back(between(5, 10)); return void (yield* this.fail()); }
    this.failures = 0;
    yield* this.pose({ lift: this.down, blade: this.angle * (this.pass % 3 ? 1 : -1) });
    game.emit('dig', this.actor);
    this.mover.follow([[ex, ez]]);
    yield* this.follow({ speed: this.cruise * 0.6 });
    yield* this.pose({ lift: this.up });
    if (this.pass > 12) { this.pass = 0; this.plan = null; }
  }
}

/** Rollers and pavers. */
export class Roller extends Driver {
  constructor(actor) {
    super(actor);
    this.paver = actor.entry.brain === 'paver';
    this.cruise = actor.entry.speed * (this.paver ? 1 : 0.8);
    this.plan = null;
    this.lane = 0;
    if (this.joints.lift) [this.down, this.up] = [this.joints.lift.max, this.joints.lift.min];
  }
  reset() { super.reset(); this.plan = null; }

  *work() {
    const { mover, game, actor } = this;
    if (!this.plan || this.plan.version !== game.nav.version) {
      yield* this.search();
      this.plan = strip(this, actor.h, this.paver ? 26 : 34, mover.width / 2);
      if (!this.plan) { yield* this.wait(6); return void (yield* this.hop()); }
      this.plan.version = game.nav.version;
      this.plan.wide = Math.min(this.room(this.plan.x, this.plan.z, this.plan.h + Math.PI / 2, 9, 1), this.room(this.plan.x, this.plan.z, this.plan.h - Math.PI / 2, 9, 1)) - mover.width / 2;
    }
    const { x, z, h, length, wide } = this.plan, step = mover.width * 0.85, lanes = Math.max(0, Math.min(2, Math.floor(wide / step)));
    const at = (d, side) => [x + Math.cos(h) * d - Math.sin(h) * side, z - Math.sin(h) * d - Math.cos(h) * side];
    const side = lanes ? (this.lane % (2 * lanes + 1) - lanes) * step : 0, [fx, fz] = mover.front, a = at(-length / 2, side);
    if (Math.hypot(a[0] - fx, a[1] - fz) > 4 || Math.abs(wrap(actor.h - h)) > 0.35) {
      this.aim({ lift: this.up });
      if (!(yield* this.go(a, { speed: Math.max(this.cruise, 1.2), rest: [at(-length / 2 + 5, side)] }))) { this.plan = null; yield* this.back(between(4, 7)); return void (yield* this.fail()); }
    }
    this.failures = 0;
    yield* this.pose({ lift: this.down });
    mover.follow([at(length / 2, side)]);
    yield* this.follow();
    yield* this.pose({ lift: this.up });
    yield* this.wait(between(0.4, 1.2));
    this.lane++;
    const next = lanes ? (this.lane % (2 * lanes + 1) - lanes) * step : 0, [rx, rz] = mover.rear;
    mover.follow(connect(rx, rz, mover.rearHeading + Math.PI, ...at(-length / 2 - mover.wheelbase - mover.rearLength, next), h + Math.PI), true);
    yield* this.follow({ speed: this.paver ? 1.6 : this.cruise });
    yield* this.wait(between(0.4, 1.2));
  }
}
