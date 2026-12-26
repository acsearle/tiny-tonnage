// Big ships and barges.  Alongside a quay or in narrow water they lie moored and only breathe a little; put down in open water
// with plenty of room they cruise slowly along wide loops (barges without engines never do).  Container ships carry real boxes on top
// of the ones that are part of the model: a hold for cranes to work on (cargo.js).  Deck cranes beside an open hatch swing between the
// hold and the quay.
import { Boat } from './boat.js';
import { unpack } from '../cargo.js';
import { DEEP } from '../quay.js';
import { SEA } from '../world.js';
import { between, seeded } from '../util.js';

export class Ship extends Boat {
  constructor(actor) {
    super(actor);
    this.reach = 260;
    this.powered = !actor.spec.startsWith('V.Barge');
    this.hold = unpack(actor, DEEP, { afloat: true });
    if (this.hold) this.hold.fill(actor.obj.state?.boxes ?? this.#partLoad());
    this.anchor(!!actor.obj.state?.sails);
    this.off = this.game.on('statics', () => { this.look = true; });
  }

  /** Decide whether to lie still.  `sails`: it was cruising before, and goes on wherever it happens to pause. */
  anchor(sails = false) {
    this.look = false;
    const { ashore } = this.actor, moored = ashore || !this.powered || !sails && !this.open(this.length * 0.6 + 15);
    if (moored) this.halt(Infinity);
    if (moored !== this.moored) this.game.nav.dirty = true;       // an obstacle for others now, or no longer
    this.moored = moored;
    this.roams = !moored;
    this.lie = ashore ? 'ashore' : moored ? 'moored' : 'adrift';
    const { derrick } = this;                           // it carries on if nothing changed
    this.derrick = moored ? this.#derrick() : null;
    if (derrick && this.derrick?.slew === derrick.slew) this.derrick = derrick;
    else if (derrick) for (const j of [derrick.slew, derrick.hoist]) j.set(j.rest);
    this.still = ashore && !this.derrick;
  }

  /** The deck crane that stands luffed up over an open hold and can swing to the quay without passing over its neighbour. */
  #derrick() {
    const { game, actor } = this, { joints } = actor.model, c = Math.cos(actor.h), s = Math.sin(actor.h);
    for (const tag of ['', '2', '3', '4', '5']) {
      const slew = joints['slew' + tag], boom = joints['boom' + tag], hoist = joints['hoist' + tag];
      if (!slew || !boom || !hoist || boom.rest < 30) continue;
      const side = Math.sign(slew.rest), x = slew.node.position.x, z = -side * (this.beam / 2 + 9);
      const px = actor.x + c * x + s * z, pz = actor.z - s * x + c * z, quay = game.world.height(px, pz);
      if (quay > SEA + 0.5) return { slew, boom, hoist, tip: 'tip' + tag, side, quay, step: 0, timer: between(0, 8) };
    }
    return null;
  }
  #work(dt) {
    const d = this.derrick, { slew, hoist } = d;
    slew.step(dt); hoist.step(dt);
    if (Math.abs(slew.goal - slew.value) > 0.3 || Math.abs(hoist.goal - hoist.value) > 0.05 || (d.timer -= dt) > 0) return;
    // over the hold: down, up; swing; over the quay: down, up; swing back
    const down = (y) => hoist.aim(hoist.value - (this.actor.model.point(d.tip).y - y));
    if (d.step === 0) down(this.actor.y + this.actor.model.item.sockets.deck.at[1] + 0.5);
    else if (d.step === 3) down(d.quay + 2.2);
    else if (d.step === 1 || d.step === 4) hoist.aim(-4);
    else slew.aim(d.step === 2 ? 90 * d.side : slew.rest);
    if (d.step === 1 || d.step === 4) this.game.emit('clank', this.actor);
    d.timer = d.step === 0 || d.step === 3 ? between(3, 6) : 0.5;
    d.step = (d.step + 1) % 6;
  }

  moved() { super.moved(); this.anchor(); }

  step(dt) {
    if (this.look && this.roams) this.look = false;           // near the shore or a buoy for a moment: no reason to moor there
    if (this.look) this.anchor();
    if (this.roams) this.sail(dt);
    else if (this.derrick) this.#work(dt);
    if (!this.actor.ashore) this.float(dt);
  }

  /** The upper tiers with gaps in them, the same for every ship of a kind. */
  #partLoad() {
    const random = seeded(this.length * 100);
    let bay = null, less = 0;
    return this.hold.load.columns.map((c) => {
      if (c.bay !== bay) { bay = c.bay; less = random() < 0.5 ? 1 : 0; }
      return c.tints.slice(0, Math.max(0, c.tints.length - less - (random() < 0.35 ? 1 : 0) - (random() < 0.15 ? 1 : 0))).join('') || '-';
    }).join(' ');
  }

  state() { return this.hold || this.roams ? { ...(this.hold && { boxes: this.hold.pack() }), ...(this.roams && { sails: true }) } : undefined; }
  dispose() { super.dispose(); this.off(); this.actor.obj.state = this.state(); this.hold?.close(); }
}
