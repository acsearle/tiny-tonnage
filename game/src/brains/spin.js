// Things that turn for ever: turbines, fans, radars, lighthouses, winding wheels, kilns, thickeners.  Joints without limits
// turn at a speed that suits their size; joints with limits go to and fro with pauses.
import { Glide } from './arm.js';
import { between, clamp } from '../util.js';

const DEG = 180 / Math.PI;

/** Where the wind comes from, radians; the same for the whole world, and it changes slowly. */
export const windFrom = (time) => 0.7 + 0.5 * Math.sin(time / 170) + 0.25 * Math.sin(time / 61 + 1);

export class Spin {
  constructor(actor) {
    this.actor = actor;
    this.turning = [];
    this.swinging = [];
    const { joints } = actor.model, wheels = [];
    for (const [name, j] of Object.entries(joints)) {
      if (name === 'mast') this.mast = new Glide(j, Math.min(j.rate, 2), 4);
      else if (j.turns && j.min === -Infinity) {
        const radius = this.#radius(j.node), speed = Number.isFinite(j.rate) ? Math.max(j.rate * 0.35, Math.min(j.rate, 2)) : clamp(1000 / radius, 24, 150);
        const t = { j, speed: speed * between(0.92, 1.08), v: speed };
        this.turning.push(t);
        if (name.startsWith('wheel') && j.type === 'pitch') wheels.push(t);
        j.set(between(0, 360));
      } else if (name === 'skip2') this.partner = j;
      else if (Number.isFinite(j.max - j.min)) this.swinging.push({ glide: new Glide(j, Math.min(j.rate, (j.max - j.min) / 6)), goal: between(j.min, j.max), wait: 0 });
    }
    if (wheels.length === 2) { this.winding = wheels; this.way = 1; this.wait = 0; this.run = between(5, 15); for (const w of wheels) w.speed = wheels[0].speed; }
    this.still = !this.turning.length && !this.swinging.length && !this.mast;
    this.sound = { engine: 0.4, beep: false };
    if (this.mast) this.mast.joint.set(this.#upwind());
  }

  /** Metres from the axle to the tip. */
  #radius(node) {
    const { model } = this.actor;
    let r = 0.5;
    for (const p of model.parts) {
      let inside = false;
      for (let n = p.node; n; n = n.parent) if (n === node) inside = true;
      if (inside) { const g = model.kit.records[p.geometry]; r = Math.max(r, Math.max(...g.max) - Math.min(...g.min)); }
    }
    return r / 2;
  }

  #upwind() {
    const { joint } = this.mast, want = (windFrom(this.actor.game.clock.world) - this.actor.h) * DEG;
    return joint.value + ((want - joint.value) % 360 + 540) % 360 - 180;
  }

  step(dt) {
    if (this.still) return;
    if (this.mast) this.mast.step(dt, this.#upwind());
    if (this.winding) {                                                            // a cage goes up, waits, and goes down again
      if (this.wait > 0) { if ((this.wait -= dt) <= 0) { this.way = -this.way; this.run = between(14, 26); } }
      else if ((this.run -= dt) <= 0) this.wait = between(6, 12);
    }
    for (const t of this.turning) {
      const want = this.winding?.includes(t) ? (this.wait > 0 ? 0 : this.way * t.speed) : t.speed;
      t.v += clamp(want - t.v, -t.speed * dt / 3, t.speed * dt / 3);
      t.j.set((t.j.value + t.v * dt) % 360);
    }
    for (const s of this.swinging) {
      if (s.wait > 0) s.wait -= dt;
      else if (s.glide.step(dt, s.goal)) { const { min, max } = s.glide.joint; s.goal = s.goal > (min + max) / 2 ? between(min, min + 0.2 * (max - min)) : between(max - 0.2 * (max - min), max); s.wait = between(2, 8); }
    }
    if (this.partner) { const { skip } = this.actor.model.joints; this.partner.set(skip.min + skip.max - skip.value); }      // one bucket up, one down
  }
}
