// Long arms without a hook, at work on the spot: turntable ladders, concrete pumps.  Every so often they swing a little and
// change their posture, one smooth movement at a time, within the limits of their joints and the free space round them.
import { Glide, sector, surroundings } from './arm.js';
import { between, clamp } from '../util.js';

export class Reach {
  constructor(actor) {
    this.actor = actor;
    this.sound = { engine: 0.3, beep: false };
    const { slew, ...rest } = actor.model.joints;
    this.slew = new Glide(slew, Math.min(slew.rate * 0.6, 7), 2);
    this.parts = Object.values(rest).filter((j) => Number.isFinite(j.max - j.min)).map((j) => ({ glide: new Glide(j, j.turns ? Math.min(j.rate * 0.35, 3.5) : j.rate * 0.5, 2), goal: j.value }));
    this.moved();
  }

  moved() { this.range = null; this.wait = between(0.3, 2); this.goal = this.slew.joint.value; }

  step(dt) {
    const { game, model } = this.actor;
    this.actor.mover?.settle(dt);
    if (this.wait > 0) { this.sound.engine = 0.2; this.wait -= dt; return false; }
    if (!this.range || game.nav.dirty || this.version !== game.nav.version) {
      if (!game.budget()) return false;
      game.nav.refresh();
      this.version = game.nav.version;
      this.#survey(model);
    }
    let still = this.slew.step(dt, this.goal);
    for (const p of this.parts) if (!p.glide.step(dt, p.goal)) still = false;
    this.sound.engine = 0.5;
    if (still) { this.#choose(); this.wait = between(2, 9); }
  }

  /** Free directions: nothing higher than half the arm under it. */
  #survey(model) {
    const { actor } = this, joint = this.slew.joint, reach = Math.max(...model.item.max.map(Math.abs), ...model.item.min.map(Math.abs)), top = surroundings(actor, reach);
    const high = actor.y + joint.node.position.y;
    this.range = sector(joint, joint.value, (yaw) => {
      const a = actor.h + yaw * Math.PI / 180;
      for (let r = 5; r < reach; r += 2) if (top(actor.x + joint.node.position.x * Math.cos(actor.h) + Math.cos(a) * r, actor.z - joint.node.position.x * Math.sin(actor.h) - Math.sin(a) * r) > high) return true;
      return false;
    });
    this.goal = clamp(this.goal, ...this.range);
  }

  #choose() {
    const [lo, hi] = this.range;
    this.goal = clamp(this.slew.joint.value + between(-50, 50), lo, hi);
    for (const p of this.parts) {
      const { min, max, rest } = p.glide.joint, span = max - min;
      p.goal = clamp(rest + between(-0.2, 0.2) * Math.min(span, 90), min + 0.05 * span, max);
    }
  }
}
