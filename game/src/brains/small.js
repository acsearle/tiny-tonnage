// Small things that move a little: barriers that open for traffic, flags and windsocks in the wind, somebody who waves.
import { Glide } from './arm.js';
import { windFrom } from './spin.js';
import { between } from '../util.js';

const DEG = 180 / Math.PI;

/** Barriers arm, arm2 ..: up while a vehicle is close, down a while after it has gone. */
export class Gate {
  constructor(actor) {
    this.actor = actor;
    this.arms = Object.entries(actor.model.joints).filter(([name]) => /^arm\d*$/.test(name)).map(([, joint]) => ({ glide: new Glide(joint, joint.rate, 1.2), joint, open: 0, at: joint.node.getWorldPosition(joint.node.position.clone()) }));
    this.look = 0;
  }
  moved() { for (const a of this.arms) a.joint.node.getWorldPosition(a.at); }
  step(dt) {
    if ((this.look -= dt) <= 0) {
      this.look = 0.4;
      const { x, z, game } = this.actor, near = game.traffic.hit(x, z, 26, this.actor);
      for (const a of this.arms) if (near && game.traffic.hit(a.at.x, a.at.z, 16, this.actor)) a.open = 5;
    }
    let moving = false;
    for (const a of this.arms) { a.open -= dt; moving = !a.glide.step(dt, a.open > 0 ? a.joint.max : a.joint.min) || moving; }
    return moving;
  }
}

/** Turns downwind on the joint fan. */
export class Vane {
  constructor(actor) {
    this.actor = actor;
    this.joint = actor.model.joints.fan;
    this.phase = between(0, 6);
  }
  step() {
    const { actor, joint } = this, t = actor.game.clock.world;
    joint.set((windFrom(t) + Math.PI - actor.h) * DEG + 7 * Math.sin(t * 0.7 + this.phase) + 3 * Math.sin(t * 1.9 + this.phase));
  }
}

/** Waves the joint arm for a while, then rests it. */
export class Wave {
  constructor(actor) {
    this.actor = actor;
    this.joint = actor.model.joints.arm;
    this.t = between(0, 20);
  }
  step(dt) {
    this.t = (this.t + dt) % 20;
    if (this.t > 9) return false;
    const { min, max } = this.joint;
    this.joint.set((min + max) / 2 + (max - min) / 2 * Math.sin(this.t * Math.PI * 4 / 3));
  }
}
