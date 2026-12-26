// Wheel loaders: drive to a stockpile or a steep face close by (or just to a spot in front of them), push the bucket in, curl it,
// back away, turn, lift, tip it out to the side, and come back for more.
import { Driver } from './driver.js';
import { isWay } from '../nav.js';
import { between, clamp, pick, wrap } from '../util.js';

const CURL = 44, DUMP = -44;          // degrees of the bucket's floor

export class Loader extends Driver {
  constructor(actor) {
    super(actor);
    const { lift, tilt } = this.joints, { model } = actor;
    this.cruise = actor.entry.speed * 0.75;
    this.taste = null;
    this.floor = this.level(lift, 0.04, (v) => tilt.set(clamp(-v, tilt.min, tilt.max)));
    model.root.updateMatrixWorld(true);
    // the bucket on the ground: how far its edge is ahead of the front axle
    const was = [lift.value, tilt.value];
    lift.set(this.floor); tilt.set(-this.floor);
    model.root.updateMatrixWorld(true);
    this.edge = model.root.worldToLocal(model.point('tip')).x - this.mover.units[0].front;
    lift.set(was[0]); tilt.set(was[1]);
    this.top = lift.min + (lift.max - lift.min) * 0.93;
    this.heap = model.points.heap ?? null;
    this.full = !!this.heap;
    this.site = null;
  }

  /** Arm at `k` between ground and top, bucket floor at `angle` degrees. */
  pose2(k, angle) {
    const { tilt } = this.joints, lift = this.floor + (this.top - this.floor) * k;
    return { lift, tilt: clamp(angle - lift, tilt.min, tilt.max) };
  }
  #fill(full) { this.full = full; if (this.heap) this.heap.visible = full; }
  reset() { super.reset(); this.site = null; this.digging = false; }

  *work() {
    if (!this.site || this.site.version !== this.game.nav.version || this.site.turns-- <= 0) {
      yield* this.search();
      this.site = this.#survey();
      if (!this.site) { this.aim(this.pose2(0.12, CURL)); yield* this.wait(6); return void (yield* this.fail()); }
    }
    const { site } = this;
    if (!this.full) {
      if (!(yield* this.#dig(site))) return void (yield* this.#lost());
    }
    yield* this.#dump(site);
  }
  /** Something went wrong: try another place, and in the end move away. */
  *#lost() {
    this.site = null;
    yield* this.fail(4);
  }

  *#dig({ x, z, h }) {
    // to a place in front of the face, then straight at it with the bucket on the ground
    const aside = between(-1.2, 1.2), fx = x + Math.sin(h) * aside, fz = z + Math.cos(h) * aside, c = Math.cos(h), s = Math.sin(h);
    const at = (d) => [fx - c * d, fz + s * d], stand = this.edge + 6;
    this.aim(this.pose2(0.12, 10));
    const each = () => { if (this.mover.left() < 7) this.aim(this.pose2(0, 0)); return Infinity; };
    if (!(yield* this.go(at(stand), { rest: [at(this.edge + 1.2)], each }))) return false;
    yield* this.pose(this.pose2(0, 0));
    this.digging = true;
    this.mover.follow([at(this.edge - 0.4 * this.actor.model.size.y)]);
    let bite = false;
    yield* this.follow({ speed: 1.1, each: () => {
      this.sound.engine = 0.95;
      if (!bite && this.mover.left() < 1.2) { bite = true; this.game.emit('dig', this.actor); this.aim(this.pose2(0.07, 25), 1.2); }
      return Infinity;
    } });
    yield* this.pose(this.pose2(0.14, CURL), 1.3);
    this.#fill(true);
    this.digging = false;
    return true;
  }

  *#dump({ dump, h }) {
    const { mover, actor } = this, [dx, dz] = dump, [x, z] = mover.front;
    // back out, already turning the tail so that the nose comes round towards the heap
    this.aim(this.pose2(0.14, CURL));
    const d = wrap(Math.atan2(-(dz - z), dx - x) - actor.h), facing = Math.abs(d) < 0.5;
    if (!facing || this.room(x, z, actor.h, 3) < 2) yield* this.back(this.turn * 1.1 + 2, clamp(d, -1, 1) / this.turn);
    const [ax, az] = mover.front, a = Math.atan2(-(dz - az), dx - ax), reach = this.edge * 0.72;
    const each = () => { if (mover.left() < 6) this.aim(this.pose2(1, CURL)); return Infinity; };
    if (!(yield* this.go([dx - Math.cos(a) * (reach + 0.5), dz + Math.sin(a) * (reach + 0.5)], { each }))) {
      // cannot get there: here, if there is room in front of it, or else somewhere else next time
      const [nx, nz] = mover.front;
      if (this.room(nx, nz, actor.h, this.edge + 2) < this.edge + 1) return void (yield* this.#lost());
      this.site = null;
    }
    yield* this.pose(this.pose2(1, CURL));
    this.aim(this.pose2(1, DUMP), 1.2);
    let out = false;
    while (this.posing) {
      if (!out && this.joints.tilt.value + this.joints.lift.value < -8) { out = true; this.game.emit('dump', actor); this.#fill(false); }
      yield;
    }
    this.#fill(false);
    this.game.emit('clank', actor);
    yield* this.wait(0.8);
    this.aim(this.pose2(0.5, 0));
    const e = wrap(h - actor.h);
    this.failures = 0;
    yield* this.back(this.turn * 0.9 + 1, clamp(e, -1, 1) / this.turn);
    this.aim(this.pose2(0.1, 5));
  }

  /** Where to dig ({ x, z } on the face, h: direction into it) and where to tip. */
  #survey() {
    const { game, home } = this, { nav, world } = game, faces = [], need = this.edge + 6, half = this.mover.width / 2 + 0.3;
    const taken = [...game.actors.values()].filter((a) => a !== this.actor && a.brain instanceof Loader && a.brain.site).map((a) => a.brain.site);
    const add = (x, z, h, good) => {
      if (taken.some((o) => Math.hypot(o.x - x, o.z - z) < 11 || Math.hypot(o.dump[0] - x, o.dump[1] - z) < 7)) return;         // another one digs there
      const c = Math.cos(h), s = Math.sin(h);
      for (let d = this.edge; d <= need + 3; d += 1.5) if (!nav.free(x - c * d, z + s * d, Math.min(half, d - this.edge + 1.5))) return;
      if (this.astray(x - c * need, z + s * need) || this.astray(x - c * (need + this.turn), z + s * (need + this.turn))) return;      // room to turn, not on a railway
      faces.push({ x, z, h, score: good - Math.hypot(x - home[0], z - home[1]) / 12 + Math.random() * 1.5 });
    };
    for (const a of game.actors.values()) {                                         // stockpiles
      if (a.held || a.drives || !/pile|heap/.test(a.entry.id)) continue;
      const size = Math.max(a.model.size.x, a.model.size.z) / 2;
      if (Math.hypot(a.x - home[0], a.z - home[1]) > 45 + size) continue;
      for (let i = 0; i < 24; i++) {
        const t = i / 24 * 2 * Math.PI, u = Math.cos(t), v = -Math.sin(t);
        let d = size + 3;
        while (d > 1 && !nav.built(a.x + u * d, a.z + v * d)) d -= 0.5;
        if (d > 1) add(a.x + u * d, a.z + v * d, wrap(t + Math.PI), 6);
      }
    }
    for (let i = 0; i < 32; i++) {                                                   // banks and faces
      const h = i / 32 * 2 * Math.PI, c = Math.cos(h), s = Math.sin(h);
      for (let d = 4; d < 45; d += 1.5) {
        const x = home[0] + c * d, z = home[1] - s * d, y = world.height(x, z);
        if (nav.built(x, z) || !world.inside(x, z, 6) || y < -1) break;
        if (world.height(x + 2.5 * c, z - 2.5 * s) - y < 1.4) continue;
        const gx = world.height(x + 1.5, z) - world.height(x - 1.5, z), gz = world.height(x, z + 1.5) - world.height(x, z - 1.5);        // straight up the slope
        add(x, z, Math.atan2(-gz, gx), 4);
        break;
      }
    }
    if (!faces.length) for (let i = 0; i < 12; i++) {                                // nothing there: scrape the ground
      const h = this.actor.h + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * Math.PI / 6;
      add(home[0] + Math.cos(h) * (need + 1), home[1] - Math.sin(h) * (need + 1), h, 2 - i / 6);
    }
    faces.sort((a, b) => b.score - a.score);
    for (const f of faces.slice(0, 5)) {
      const c = Math.cos(f.h), s = Math.sin(f.h), bx = f.x - c * (need + this.turn * 0.6), bz = f.z + s * (need + this.turn * 0.6), side = pick([1, -1]);
      for (const turn of [side * 1.9, side * -1.9, side * 1.4, side * -1.4, side * 2.4, side * -2.4]) {
        const a = f.h + turn, far = this.turn + this.edge + 3, x = bx + Math.cos(a) * far, z = bz - Math.sin(a) * far;
        const near = this.edge * 0.72 + 0.5;                                        // that is where it stands to tip
        if (nav.free(x, z, 2) && nav.free(x - Math.cos(a) * near, z + Math.sin(a) * near, this.radius) && !isWay(nav.kind[nav.index(x, z)]) && nav.sees(bx, bz, x, z, half)) return { ...f, dump: [x, z], turns: 6 + Math.floor(Math.random() * 5), version: nav.version };
      }
    }
    return null;
  }
}
