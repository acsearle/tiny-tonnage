// A thing in the world: the document object plus its model and, for machines, its brain.
import { Model } from './model.js';
import { footprint } from './footprint.js';
import { Mover } from './mover.js';
import { floating } from './quay.js';
import { makeBrain } from './brains/index.js';
import { SEA } from './world.js';

export class Actor {
  constructor(game, obj) {
    this.game = game;
    this.obj = obj;                   // what is saved; for things that move, their home
    this.entry = game.catalog.get(obj.cat);
    this.spec = obj.variant ? this.entry.variants[(obj.variant - 1) % this.entry.variants.length] : this.entry.item;
    this.model = new Model(game.kit, this.spec, obj.paint ?? this.entry.paints?.[0]);
    [this.x, this.z, this.h, this.y = null] = obj.live ?? [obj.x, obj.z, obj.h];     // y null: not known yet, then the highest there
    this.pitch = 0; this.roll = 0;
    this.held = false;
    this.ashore = false;              // a vessel on dry land
    this.hover = 0;                   // lifted by the hand, metres
    this.brain = null;
    this.parked = !!obj.parked;       // stands where it is and does nothing, until the player says so
    if (!this.parked) for (const lamp of this.model.lamps) game.pipeline.lamps.add(lamp);
    const drives = !!this.entry.speed && this.entry.on !== 'water' && this.entry.on !== 'rail' && !['gantry', 'static'].includes(this.entry.brain);
    this.drives = drives && !this.parked;                                            // is not always where it was put
    this.ground();
    this.mover = drives && this.entry.brain !== 'walker' ? new Mover(this) : null;
    if (this.parked) this.ground();
    this.brain = this.parked ? null : makeBrain(this);
    this.sync();
  }

  get footprint() { return footprint(this.game.kit, this.spec); }
  get moves() { return !!this.brain && !this.brain.still; }

  /** Height to stand at: near where it is now, if that is known, so that nothing jumps up through a bridge. */
  ground() {
    const { game, entry, obj } = this;
    if (obj.y !== undefined) { this.y = obj.y; if (this.parked) this.pitch = this.roll = 0; }
    else if (this.parked && this.mover) { this.mover.place(this.x, this.z, this.h, this.y); }              // on all its wheels
    else if (entry.on === 'water') { this.y = floating(game, entry, this.x, this.z); this.ashore = !game.world.wet(this.x, this.z); }
    else this.y = game.ground(this.x, this.z, this.y);
  }

  /** Put it somewhere: the hand, or a brain giving up.  `y`: about how high, if there is a bridge. */
  moveTo(x, z, h, y = null) {
    this.x = x; this.z = z; this.h = h;
    delete this.obj.live;
    this.y = y;
    this.ground();
    if (this.mover) { this.mover.place(x, z, h, this.y); if (this.parked) this.ground(); }
    this.brain?.moved?.();
    this.sync();
  }

  /** Is it a machine under water? */
  get sunk() { return !!this.mover && this.y < SEA - 0.3 && this.game.world.wet(this.x, this.z); }

  /** dt: world seconds. */
  step(dt) {
    if (this.held || !this.brain) return;
    if (this.mover && !this.brain.rescue && this.sunk && this.game.budget()) {         // those who drive see to it themselves (driver.js)
      const spot = this.game.nav.nearestFree(this.x, this.z, Math.min(this.mover.width / 2 + 2, 6), 300);
      if (spot) { this.moveTo(...spot, this.h); this.game.emit('hop', this); }
    }
    if (this.brain.step(dt) !== false && !this.brain.still) this.sync();
  }

  sync() {
    const { root } = this.model;
    root.position.set(this.x, this.y + this.hover, this.z);
    root.rotation.set(this.roll, this.h, this.pitch, 'YZX');
    this.model.sync();
  }

  dispose() {
    if (this.mover || this.brain?.roams) this.obj.live = [this.x, this.z, this.h, this.y];      // if this is undone it comes back there
    this.brain?.dispose?.();
    for (const lamp of this.model.lamps) this.game.pipeline.lamps.delete(lamp);
    this.model.dispose();
  }
}
