// A rail vehicle.  It only knows how to stand on two points of the track; src/trains.js makes trains of these and drives them.
import * as THREE from 'three';
import { wrap } from '../util.js';

const turn = new THREE.Quaternion(), UP = new THREE.Vector3(0, 1, 0);

export class TrainCar {
  constructor(actor) {
    const { model, game, entry, obj } = actor, { points, item } = model, solver = model.rig?.solvers.rail;
    this.actor = actor;
    this.trains = game.trains;
    this.powered = !/wagon|coach|carriage/i.test(entry.item);
    this.roams = true;                // it is saved where it is, not where it was put
    this.still = true;
    if (this.powered) this.sound = { engine: 0.15, beep: false };
    this.bogies = (solver?.pivots ?? []).map((name) => ({ node: points[name], rest: points[name].quaternion.clone(), yaw: null }));
    this.pivots = this.bogies.length === 2 ? this.bogies.map((b) => b.node.position.x) : [item.max[0] * 0.65, item.min[0] * 0.65];     // front, rear
    this.couplers = (solver?.couplers ?? []).map((name) => {
      const node = points[name], x = node.position.x;
      return { node, x, z: node.position.z, rest: node.quaternion.clone(), striker: x - Math.sign(x) * node.userData.rec.shank };
    });
    [this.front, this.back] = this.couplers.length === 2 ? [this.couplers[0].x, -this.couplers[1].x] : [item.max[0] + 0.3, 0.3 - item.min[0]];
    this.wheels = model.wheels.map(({ node, radius }) => {
      const bogie = this.bogies.find((b) => b.node === node.parent);
      return { node, k: (bogie && Math.abs(bogie.rest.y) > 0.7 ? -1 : 1) / radius };         // a bogie may be built in backwards
    });
    // set by the train
    this.train = null;
    this.on = false;                  // on the track at all
    this.facing = 1;                  // 1: travels forwards, -1: backwards
    this.offset = 0;
    this.slack = 0;                   // metres in front of its place in the train, while it closes up
    this.ax = this.az = this.bx = this.bz = 0;                                      // front and rear coupler in the world
    // remembered for when trains are made up again
    const { run = 1, v = 0, y } = obj.state ?? {};
    this.run = run; this.v = v;
    if (y !== undefined) actor.y = y;
    this.trains.add(this);
  }

  step() {}                           // see Trains.step
  moved() { this.run = 1; this.v = 0; this.trains.release(this); }
  dispose() { this.actor.obj.state = this.state(); this.trains.remove(this); }
  state() { return this.train ? { run: this.run, v: Math.round(this.v * 10) / 10, y: Math.round(this.actor.y * 100) / 100 } : undefined; }

  /** Not on a track: a model on the ground. */
  leave() {
    this.still = true;
    this.v = 0;
    for (const b of this.bogies) { b.node.quaternion.copy(b.rest); b.yaw = null; }
    this.uncouple(0); this.uncouple(1);
    this.actor.pitch = 0;
    this.actor.sync();
  }

  /** Stand with the bogies on two points of the track; the train moved ds. */
  place(a, b, ds) {
    const { actor, facing } = this, [pa, pb] = this.pivots, flat = Math.hypot(a.x - b.x, a.z - b.z);
    const h = Math.atan2(-(a.z - b.z), a.x - b.x), pitch = Math.atan2(a.y - b.y, flat), c = Math.cos(h), s = Math.sin(h), m = (pa + pb) / 2 * Math.cos(pitch);
    actor.h = h; actor.pitch = pitch; actor.roll = 0;
    actor.x = (a.x + b.x) / 2 - c * m; actor.z = (a.z + b.z) / 2 + s * m;
    actor.y = (a.y + b.y) / 2 - Math.sin(pitch) * (pa + pb) / 2;
    this.ax = actor.x + c * this.front; this.az = actor.z - s * this.front;
    this.bx = actor.x - c * this.back; this.bz = actor.z + s * this.back;
    this.bogies.forEach((bogie, i) => {
      const want = wrap((i ? b : a).h + (facing > 0 ? 0 : Math.PI) - h);
      bogie.yaw = bogie.yaw === null ? want : bogie.yaw + wrap(want - bogie.yaw) * Math.min(1, 0.02 + ds);        // eases over a switch
      bogie.node.quaternion.copy(turn.setFromAxisAngle(UP, bogie.yaw)).multiply(bogie.rest);
    });
    if (ds) for (const w of this.wheels) w.node.rotation.z -= facing * ds * w.k;
  }

  /** World position of the root of coupler i (0 front, 1 rear). */
  striker(i, out) {
    const { x, z, h } = this.actor, u = this.couplers[i]?.striker ?? (i ? -this.back : this.front);
    out.x = x + Math.cos(h) * u; out.z = z - Math.sin(h) * u;
    return out;
  }
  /** Turn coupler i towards a point where it meets the other one. */
  swing(i, x, z) {
    const k = this.couplers[i];
    if (!k) return;
    const { actor } = this, dx = x - actor.x, dz = z - actor.z, c = Math.cos(actor.h), s = Math.sin(actor.h), u = c * dx - s * dz, w = s * dx + c * dz;
    k.node.position.x = u; k.node.position.z = w;
    k.node.rotation.set(0, Math.atan2(-w, u - k.striker), 0);
  }
  uncouple(i) {
    const k = this.couplers[i];
    if (!k) return;
    k.node.position.x = k.x; k.node.position.z = k.z;
    k.node.quaternion.copy(k.rest);
  }

  /** What road vehicles see. */
  discs(put) {
    if (!this.train) return;
    const n = Math.ceil((this.front + this.back) / 2.6);
    for (let i = 0; i <= n; i++) { const t = (i + 0.5) / (n + 1); put(this.ax + (this.bx - this.ax) * t, this.az + (this.bz - this.az) * t, 1.7); }
  }
}
