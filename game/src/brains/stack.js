// A container stack put down by the player: its boxes are real ones that cranes, stackers and carriers may shuffle.
// The last box always stays, so that there is something left to pick up.
import { unpack, TALL, LONG, WIDE } from '../cargo.js';

export class Stack {
  constructor(actor) {
    this.actor = actor;
    this.still = true;
    this.hold = unpack(actor, 99, { keep: 1 });
    if (!this.hold) return;
    for (const c of this.hold.columns) { c.y = 0; c.cap = Math.max(c.cap, 3); }
    const { state } = actor.obj;                        // not that of another look
    this.hold.fill(state?.spec === actor.spec ? state.boxes : this.hold.load.columns.map((c) => c.tints.join('')).join(' '));
  }
  static fits(actor) { return /^P\.ContainerStack\.Yard(?!.*reefer)/.test(actor.spec); }

  step() {}
  state() { return this.hold ? { boxes: this.hold.pack(), spec: this.actor.spec } : undefined; }
  dispose() { if (!this.hold) return; this.actor.obj.state = this.state(); this.hold.close(); }

  /** Height of the pile at a point in the world, above the actor; undefined without real boxes. */
  topAt(x, z) {
    if (!this.hold) return undefined;
    const { actor } = this, c = Math.cos(actor.h), s = Math.sin(actor.h), dx = x - actor.x, dz = z - actor.z, u = c * dx - s * dz, w = s * dx + c * dz;
    const under = this.hold.columns.find((o) => Math.abs(o.x - u) < LONG[o.length] / 2 && Math.abs(o.z - w) < WIDE / 2 + 0.1);
    return under ? under.y + under.boxes.length * TALL : -Infinity;
  }
}
