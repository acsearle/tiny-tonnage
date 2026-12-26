// What the machines sound like.  The dozen or so that matter most to the view have a voice of their own; all others, and the
// voiced ones more and more as the view draws back, are a murmur: one loop for each family of engines.
import { clamp, smooth } from '../util.js';

const VOICES = 14;
const HOLD = 1.35;                    // how much louder a newcomer must be to take a voice

// loop: the engine;  run: sound of moving, at `pace` m/s;  size: length in metres of a machine that sounds like the recording;
// loud: relative loudness;  idle: loudness standing still;  signal: warning when reversing (always: whenever it travels);  horn
const FAMILIES = {
  petrol: { loop: 'petrol', run: 'tyres', pace: 12, size: 5.5, loud: 0.5, idle: 0.25, signal: 'beep', horn: 'hornCar' },
  diesel: { loop: 'diesel', run: 'tyres', pace: 12, size: 14, loud: 0.8, idle: 0.35, signal: 'beep', horn: 'hornLorry' },
  haul: { loop: 'haul', run: 'traction', pace: 8, size: 14, loud: 1.25, idle: 0.4, signal: 'beep', horn: 'hornBig' },
  tracked: { loop: 'tracked', run: 'tracks', pace: 1.2, size: 9, loud: 1, idle: 0.4, signal: 'beep', horn: 'hornBig' },
  plough: { loop: 'diesel', run: 'tyres', pace: 5, size: 11, loud: 0.95, idle: 0.35, signal: 'beep', horn: 'hornBig' },
  electric: { loop: 'electric', run: 'rails', pace: 1.5, size: 30, loud: 0.7, idle: 0.12, signal: 'bell', always: true, horn: 'hornBig' },
  loco: { loop: 'loco', run: 'rails', pace: 14, size: 19, loud: 1.3, idle: 0.45, signal: null, horn: 'hornTrain' },
  wagon: { loop: null, run: 'rails', pace: 14, size: 16, loud: 0.5, idle: 0, signal: null, horn: 'hornTrain' },
  ship: { loop: 'ship', run: null, pace: 5, size: 120, loud: 1.1, idle: 0.45, signal: null, horn: 'hornShip' },
  boat: { loop: 'boat', run: null, pace: 4, size: 14, loud: 0.7, idle: 0.35, signal: null, horn: 'hornBoat' },
  sail: { loop: null, run: null, pace: 1, size: 12, loud: 0, idle: 0, signal: null, horn: 'hornBoat' },      // and barges
  plant: { loop: 'plant', run: null, pace: 1, size: 30, loud: 0.4, idle: 0.7, signal: null, horn: 'hornShip' },
  rotor: { loop: 'rotor', run: null, pace: 1, size: 60, loud: 0.45, idle: 0.8, signal: null, horn: null },
  person: { loop: null, run: null, pace: 1, size: 2, loud: 0, idle: 0, signal: null, horn: 'whistle' },
};

/** The family of a catalogue entry, or null if it makes no sound. */
export function familyOf({ id, group, name, item, brain, on, speed }) {
  const text = `${id} ${name}`.toLowerCase(), says = (...words) => words.some((w) => text.includes(w));
  switch (brain) {
    case 'walker': return 'person';
    case 'road': return /^(car|van|ute|pickup|taxi)\b/.test(id) ? 'petrol' : 'diesel';
    case 'haul': return group === 'mining' ? 'haul' : group === 'earth' ? 'plough' : 'diesel';
    case 'dozer': return says('wheel') ? 'plough' : 'tracked';
    case 'digger': return says('rope', 'dragline', 'portal') ? 'electric' : 'tracked';
    case 'loader': case 'grader': case 'roller': case 'paver': case 'lift': case 'straddle': return 'plough';
    case 'drill': return says('truck') ? 'diesel' : 'tracked';
    case 'crane': return says('tower', 'dock', 'portal', 'jib') ? 'electric' : says('crawler') ? 'tracked' : 'diesel';
    case 'gantry': case 'boom': return says('surface miner') ? 'tracked' : 'electric';
    case 'train': return /wagon|coach|carriage/i.test(item) ? 'wagon' : 'loco';               // the rule of brains/train.js
    case 'boat': return says('sailing') ? 'sail' : 'boat';
    case 'ship': return id.startsWith('tow') ? 'boat' : says('barge') ? 'sail' : 'ship';
    case 'spin': return says('wind turbine') ? 'rotor' : says('lighthouse', 'tower', 'office') ? null : 'plant';
  }
  if (on === 'rail') return 'wagon';
  if (on === 'water' && speed) return group === 'ship' ? 'ship' : 'boat';
  const hums = { plant: ['boiler', 'turbine', 'furnace', 'filter', 'cooling', 'flare'], mine: ['crusher', 'plant', 'screen'], works: ['melt', 'mill', 'power'] }[group];
  return hums && says(...hums) ? 'plant' : null;
}

export class Machines {
  /** pace(): how much faster than life recordings are played now;  hear(x, z, out): fills { gain, pan, cutoff } */
  constructor(game, desk, hear) {
    this.game = game;
    this.desk = desk;
    this.hear = hear;
    this.known = new Map();           // actor -> Ear
    this.voices = [];
    this.murmur = new Map();          // engine loop -> { place, loop, power, pan }
    this.list = [];
    this.shipHorn = 25;
    this.beeps = 0;
  }

  family(actor) { return FAMILIES[familyOf(actor.entry)] ?? null; }

  /** dt: real seconds, world: world seconds since the last call;  rate: playback rate of the time-lapse. */
  update(dt, world, rate) {
    const { game, known, list } = this, { view } = game;
    const tall = view.now.mpp * view.height, melt = smooth(90, 800, tall) * 0.8;    // the part of a voiced machine that is murmur
    for (const m of this.murmur.values()) { m.power = 0; m.side = 0; }
    list.length = 0;
    let power = 0;
    for (const actor of game.actors.values()) {
      let ear = known.get(actor);
      if (!ear) known.set(actor, ear = new Ear(actor, this.family(actor)));
      if (!ear.family?.loud) continue;
      ear.listen(this.hear, dt, world);
      if (ear.gain > 1e-4) list.push(ear); else if (ear.voice) { ear.voice.end(); ear.voice = null; }
      power += ear.gain * ear.gain;
    }
    for (const [actor, ear] of known) if (game.actors.get(actor.obj.id) !== actor) { ear.voice?.end(); known.delete(actor); }

    list.sort((a, b) => b.score - a.score);
    for (let i = VOICES; i < list.length; i++) { list[i].voice?.end(); list[i].voice = null; }
    this.voices = list.slice(0, VOICES);
    const crowd = (1 + power / 0.35) ** -0.3;                    // two hundred engines are not ten times as loud as two
    const signals = 1 / Math.sqrt(1 + this.beeps);
    this.beeps = 0;
    for (let i = 0; i < list.length; i++) {
      const ear = list[i], { family } = ear;
      if (i < VOICES) {
        ear.voice ??= new Voice(this.desk, family, ear.tune);
        if (ear.voice.update(ear, crowd * (1 - melt), rate, dt, signals)) this.beeps++;
      }
      const share = (i < VOICES ? melt : 1) * ear.gain, name = family.loop ?? family.run;
      if (share < 1e-4) continue;
      let m = this.murmur.get(name);
      if (!m) {
        const place = this.desk.place(this.desk.engines);
        // two copies a little apart in pitch: more than one engine
        this.murmur.set(name, m = { place, loops: [0.93, 1.06].map((detune) => ({ detune, loop: this.desk.loop(name, place.input, { time: 0.6 }) })), power: 0, side: 0 });
      }
      m.power += share * share;
      m.side += share * share * ear.pan;
    }
    for (const m of this.murmur.values()) {
      const gain = 0.85 * crowd * Math.sqrt(m.power);
      m.place.set(1, m.power ? m.side / m.power * 0.6 : 0, 420 + 700 / (1 + tall / 300), 0.6);
      for (const { detune, loop } of m.loops) loop.set(gain, detune * rate);
    }
  }

  /** Let go of everything: paused, or another world. */
  release() {
    for (const ear of this.known.values()) ear.voice?.end();
    this.known.clear();
    this.voices = [];
    this.beeps = 0;
    for (const m of this.murmur.values()) for (const { loop } of m.loops) loop.set(0);
  }

  /** Ships greet each other now and then.  dt: world seconds. */
  greet(dt) {
    if ((this.shipHorn -= dt) > 0) return;
    this.shipHorn = 240 + Math.random() * 420;
    const ships = [...this.game.actors.values()].filter((a) => !a.held && familyOf(a.entry) === 'ship');
    if (ships.length) this.game.emit('horn', ships[Math.floor(Math.random() * ships.length)]);
  }
}

/** What there is to hear of one machine. */
class Ear {
  constructor(actor, family) {
    this.actor = actor;
    this.family = family;
    this.voice = null;
    this.x = actor.x; this.z = actor.z;
    this.speed = 0;                   // m/s of world time
    this.load = 0;
    this.gain = 0; this.pan = 0; this.cutoff = 1000; this.score = 0;
    if (!family) return;
    // small machines rev higher, and no two are alike
    const { size } = actor.model, long = Math.max(size.x, size.z, size.y * 0.6);
    this.tune = clamp((family.size / long) ** 0.35, 0.75, 1.35) * (0.95 + 0.1 * ((actor.obj.id * 0.618034) % 1));
    this.loud = family.loud * clamp((long / family.size) ** 0.5, 0.7, 1.4);
  }

  listen(hear, dt, world) {
    const { actor, family } = this, { brain } = actor, moved = Math.hypot(actor.x - this.x, actor.z - this.z);
    this.x = actor.x; this.z = actor.z;
    if (world > 0) { const v = moved / world; if (v < 40) this.speed += (v - this.speed) * Math.min(1, dt * 5); }      // else it jumped
    const load = brain?.sound?.engine ?? clamp(this.speed / family.pace * 0.7, 0, 1);
    this.load += (clamp(load, 0, 1) - this.load) * Math.min(1, dt * 4);
    hear(actor.x, actor.z, this);
    this.gain = actor.held || actor.parked ? 0 : this.gain * this.loud * (family.idle + (1 - family.idle) * this.load);
    // a long train must not take every voice
    this.score = this.gain * (this.voice ? HOLD : 1) * (brain?.sound?.beep ? 1.5 : 1) * (family.loop ? 1 : 0.6);
  }
}

class Voice {
  constructor(desk, family, tune) {
    this.family = family;
    this.tune = tune;
    this.desk = desk;
    this.place = desk.place(desk.engines);
    this.engine = family.loop && desk.loop(family.loop, this.place.input);
    this.run = family.run && desk.loop(family.run, this.place.input);
    // one in three reversing alarms is the kind that hisses
    this.sort = family.signal === 'beep' && (tune * 1000 | 0) % 3 === 0 ? 'kssh' : family.signal;
    this.signal = this.sort && desk.loop(this.sort, this.place.input, { linger: 0.4, cue: true, time: 0.03 });
    this.patience = 1;                // for the alarm: it fades when it goes on and on
  }

  /** Returns true while the warning signal sounds. */
  update(ear, share, rate, dt, signals) {
    const { family, tune } = this, { load, speed } = ear, moving = clamp(speed / family.pace, 0, 1.4);
    this.place.set(ear.gain * share, ear.pan, ear.cutoff * (0.6 + 0.5 * load));
    this.engine?.set(1, rate * tune * (0.8 + 0.42 * load));
    this.run?.set(moving < 0.03 ? 0 : (family.loop ? 0.75 : 1) * Math.sqrt(moving), rate * tune * (0.45 + 0.6 * moving));
    const { brain } = ear.actor, on = !!this.signal && (!!brain?.sound?.beep || !!family.always && speed > 0.06);
    this.patience = clamp(this.patience + (on ? -dt / 9 : dt / 12), 0.35, 1);
    // an alarm is as loud whatever the engine does
    this.signal?.set(on ? 0.8 * signals * this.patience * ear.loud / Math.max(0.2, family.idle + (1 - family.idle) * load) : 0, rate * (0.93 + 0.14 * ((tune * 97) % 1)));
    return on;
  }

  end() {
    const now = this.desk.ctx.currentTime;
    this.place.level.gain.setTargetAtTime(0, now, 0.15);
    const parts = [this.engine, this.run, this.signal].filter((p) => p?.source);
    if (parts.length) parts[0].source.addEventListener('ended', () => this.place.disconnect());
    else this.place.disconnect();
    for (const p of parts) p.end(1.1);
  }
}
