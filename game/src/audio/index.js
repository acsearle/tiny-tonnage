// Sound.  A miniature world heard from a drone: thin, hollow, far away and quiet, sped up like the picture.  Everything is
// computed here, there are no recordings.
//   dsp.js  how to make arrays of samples      loops.js  engines, signals, weather      shots.js  horns, blows, birds, notes
//   mixer.js  the desk: buses, open air, limiter      machines.js  who gets a voice, and the murmur      ambience.js  the rest      music.js  a tune, if wanted
//
// It begins with the first click or key (browsers insist) and rests while the tab is hidden or the volume is 0.
//   game.audio.play('tick' | 'note' | 'pop' | ..., { gain, rate, delay })   a small sound of the interface, any name in shots.js
//   game.audio.step(n)      rate of the n-th note of the scale (0 = D5), for play('note', { rate })
//   game.audio.stats()      numbers for tests
//
// The time-lapse: a recording played n times faster is n times higher.  Strictly so at x8 would be gnats, so the pitch follows
// speed ** 0.6 unless settings.strictPitch is on.
import { clamp } from '../util.js';
import { Mixer, glide, prepare } from './mixer.js';
import { Machines } from './machines.js';
import { Ambience } from './ambience.js';
import { Music } from './music.js';

const TICK = 0.1;                     // seconds between looks at the world
const SCALE = [0, 2, 4, 7, 9];        // major pentatonic
const FALL = 0.34;                    // seconds something put down takes to land (tools.js)
const EARTH = { raise: ['earth', 1.1], lower: ['earth', 0.85], terrace: ['earth', 0.8], flatten: ['earth', 0.95], smooth: ['swish', 0.7], water: ['bloop', 1],
  grass: ['swish', 1.1], meadow: ['swish', 1.2], dirt: ['earth', 1], sand: ['swish', 0.85], gravel: ['stones', 1], coal: ['stones', 0.8], rock: ['stones', 0.65],
  concrete: ['earth', 1.3], asphalt: ['earth', 1.2], paving: ['stones', 1.25], erase: ['pop', 0.8] };

export const pitchOf = (speed, strict = false) => clamp(speed, 0.1, 30) ** (strict ? 1 : 0.6);
const step = (n) => 2 ** ((SCALE[((n % 5) + 5) % 5] + 12 * Math.floor(n / 5)) / 12);

export function install(game) {
  const { settings, clock, view } = game;
  let desk = null, machines = null, ambience = null, music = null, since = 0, world = 0, slow = 0, melody = 2;
  let touched = -1e9;                 // when a key or button was last pressed, ms
  const last = {};                    // when a kind of sound was last made, to keep crowds from chattering
  const honked = new WeakMap();       // actor -> when it sounded its horn
  let honk = -99, calm = 0;           // when anybody last did unasked, and how long the others then keep quiet
  let loudest = 0, loudAt = 0;        // of the clanks lately

  /** How something at x, z sounds from the drone. */
  const hear = (x, z, out = {}) => {
    const { now, width, height } = view, dx = x - now.x, dz = z - now.z, tall = now.mpp * height;
    const far = Math.hypot(dx, dz, tall * 0.8);
    out.gain = 1 / (1 + far / 45);
    out.pan = clamp((dx * Math.sin(now.azimuth) - dz * Math.cos(now.azimuth)) / (now.mpp * width / 2), -1, 1) * 0.6;
    out.cutoff = 600 + 6000 / (1 + far / 90);
    return out;
  };
  const pitch = () => pitchOf(settings.speed, settings.strictPitch);

  const audible = () => !document.hidden && settings.volume > 0 && !settings.muted;
  const levels = () => {
    if (!desk) return;
    const now = desk.ctx.currentTime, on = audible();
    glide(desk.master.gain, on ? settings.volume ** 2 * 2 : 0, now, 0.05);
    glide(desk.engines.gain, clock.paused ? 0 : 0.8 * settings.engines ** 2, now, 0.35);
    glide(desk.weather.gain, settings.ambience ** 2, now, 0.3);
    glide(desk.tune.gain, settings.music ** 2 * 2.5, now, 0.3);
    if (on) { if (desk.ctx.state !== 'running') desk.ctx.resume(); } else setTimeout(() => { if (!audible()) desk.ctx.suspend(); }, 250);
  };
  const start = () => {
    if (desk) { if (desk.ctx.state !== 'running') levels(); return; }
    const ctx = new AudioContext({ latencyHint: 'interactive' });
    desk = new Mixer(ctx);
    machines = new Machines(game, desk, hear);
    ambience = new Ambience(game, desk);
    music = new Music(desk, step);
    levels();
  };
  for (const type of ['pointerdown', 'pointerup', 'keydown']) addEventListener(type, start, { capture: true });
  for (const type of ['click', 'keydown']) addEventListener(type, (e) => {
    touched = performance.now();
    if (type === 'click' && e.target.closest?.('button') && due('tick', 0.05)) play('tick', { gain: 0.25 });
  }, { capture: true });
  document.addEventListener('visibilitychange', levels);

  /** False if the same kind was made less than `gap` seconds ago. */
  const due = (kind, gap) => { const now = desk?.ctx.currentTime; if (!desk || now - (last[kind] ?? -9) < gap) return false; last[kind] = now; return true; };
  const play = (name, { gain = 1, rate = 1, delay = 0, pan = 0 } = {}) => desk?.shot(name, { out: 'hand', gain, rate, delay, pan });

  // ---------------------------------------------------------------- the machines
  const heard = {};
  /** A sound out there, at the pitch of the time-lapse.  True if it was made. */
  const there = (name, actor, gain, gap, tune = 1, carry = 1, kind = name) => {
    if (!desk || !actor) return false;
    hear(actor.x, actor.z, heard);
    gain *= heard.gain ** carry * settings.engines ** 2;
    if (gain < 0.004 || !due(kind, gap)) return false;
    desk.shot(name, { gain, rate: pitch() * tune * (0.95 + Math.random() * 0.1), pan: heard.pan, cutoff: heard.cutoff });
    return true;
  };
  const heft = (actor) => { const { x, y, z } = actor.model.size; return clamp((Math.log10(x * y * z + 0.01) + 1) / 5, 0, 1); };     // 0 a bollard .. 1 a ship
  game.on('horn', (actor) => {
    const family = actor && machines?.family(actor);
    if (!desk || !family?.horn) return;
    // one the player sounds is always heard, but not on top of itself; in a traffic jam not everybody is, nor one of them on and on
    const now = desk.ctx.currentTime, mine = actor === game.selected && performance.now() - touched < 60;
    if (!mine && (now - (honked.get(actor) ?? -99) < 45 || now - honk < (/ship|train/.test(family.horn.toLowerCase()) ? 8 : calm))) return;
    const tune = clamp((family.size / Math.max(actor.model.size.x, actor.model.size.z)) ** 0.25, 0.8, 1.2);
    if (!there(family.horn, actor, mine ? 1.7 : 1, mine ? 0.7 * desk.length(family.horn) / pitch() / tune : 0, tune, 0.65, mine ? 'mine' : 'horn')) return;
    honked.set(actor, now);
    if (!mine) { honk = now; calm = 12 + 18 * Math.random(); }
  });
  // a busy port would rattle without a break: only now and then one, of the nearer cranes
  game.on('clank', (actor) => {
    if (!desk || !actor) return;
    const now = desk.ctx.currentTime, { gain } = hear(actor.x, actor.z, heard);
    if (gain > loudest || now - loudAt > 2) { loudest = gain; loudAt = now; }
    if (gain > loudest / 2) there('clank', actor, 0.45 + 0.65 * Math.random(), 0.7 + 0.8 * Math.random());
  });
  // a drill grinds away at one hole for minutes: only a hint of it
  game.on('dig', (actor) => actor?.entry.brain === 'drill' ? there('dig', actor, 0.45, 2.5, 0.7, 1, 'drill') : there('dig', actor, 1.2, 0.12, 1.25 - 0.5 * heft(actor)));
  game.on('dump', (actor) => there('dump', actor, 1.6, 0.12, 1.25 - 0.5 * heft(actor)));

  // ---------------------------------------------------------------- the hand
  const land = (actor, loud) => {
    const w = heft(actor), { entry } = actor, falls = actor.hover > 1, delay = FALL, side = { pan: hear(actor.x, actor.z).pan * 0.5 };
    const soft = entry.group === 'nature' && !/rock|boulder|stone/.test(entry.id), wet = entry.on === 'water' || actor.y < game.world.waterAt(actor.x, actor.z) - 0.2;
    if (!falls) play('swish', { ...side, gain: loud * 0.25, rate: 1.4 - 0.6 * w });               // only turned round
    else if (wet) play('splash', { ...side, gain: loud * (0.35 + 0.5 * w), rate: 1.35 - 0.7 * w, delay });
    else {
      play('thud', { ...side, gain: loud * (soft ? 0.25 : 0.3 + 0.6 * w), rate: 1.6 - 0.95 * w, delay });
      play('thud', { ...side, gain: loud * (0.06 + 0.12 * w), rate: 1.75 - 0.95 * w, delay: delay + 0.15 });
      if (soft) play('rustle', { ...side, gain: loud * 0.6, rate: 1.3 - 0.6 * w, delay });
      if (/container/i.test(entry.name)) play('clank', { ...side, gain: loud * 0.3, rate: 1.1, delay });
    }
  };
  game.on('pick', (actor) => { if (due('pick', 0.05)) { play('note', { gain: 0.3, rate: step(3) }); play('swish', { gain: 0.14, rate: 1.5 - 0.7 * heft(actor) }); } });
  game.on('drop', (actor) => { if (due('drop', 0.06)) land(actor, 0.8); });
  game.on('place', (actor) => {
    if (!due('place', 0.06)) return;
    land(actor, 0.8);
    melody = clamp(melody + [-2, -1, 1, 1, 2][Math.floor(Math.random() * 5)], -2, 6);        // building hums a tune of its own
    play('note', { gain: 0.26, rate: step(melody), delay: FALL });
  });
  game.on('delete', () => { if (due('delete', 0.05)) { play('pop', { gain: 0.5 }); play('note', { gain: 0.12, rate: step(-2) }); } });
  game.on('paint', () => { if (due('paint', 0.05)) { play('swish', { gain: 0.45, rate: 1.2 }); play('note', { gain: 0.16, rate: step(4), delay: 0.1 }); } });
  game.on('undo', () => { if (due('undo', 0.05)) { play('note', { gain: 0.22, rate: step(2) }); play('note', { gain: 0.2, rate: step(0), delay: 0.075 }); } });
  game.on('redo', () => { if (due('undo', 0.05)) { play('note', { gain: 0.2, rate: step(0) }); play('note', { gain: 0.22, rate: step(2), delay: 0.075 }); } });
  game.on('select', (actor) => { if (actor && due('tick', 0.05)) play('tick', { gain: 0.35 }); });
  game.on('tool', () => { if (due('tick', 0.05)) play('tick', { gain: 0.25, rate: step(1) }); });
  game.on('flood', (x, z, { long }) => {
    const { pan } = hear(x, z);
    for (let t = 0; t < long; t += 0.45) play('splash', { gain: 0.7 * (1 - 0.6 * t / long), rate: 0.55 + 0.35 * t / long, pan: pan * 0.5, delay: t });
  });
  game.on('land', (tool, x, z) => {
    const [name, tune] = EARTH[tool] ?? ['earth', 1];
    if (!due('land', 0.11)) return;
    const line = !(tool in EARTH);                            // a road or a rail has been laid
    play(name, { gain: line ? 0.7 : 0.32, rate: tune * (0.88 + Math.random() * 0.24), pan: hear(x, z).pan * 0.5 });
    if (line) play('note', { gain: 0.24, rate: step(0), delay: 0.05 });
    if (line) play('note', { gain: 0.24, rate: step(3), delay: 0.14 });
  });

  // ---------------------------------------------------------------- every frame
  game.on('setting', (name) => { levels(); if (name === 'volume' && due('volume', 0.12)) play('note', { gain: 0.25 }); });
  game.on('loaded', () => machines?.release());
  game.on('frame', (dt, worldDt) => {
    if (!desk) return;
    since += dt; world += worldDt;
    if (since < TICK) return;
    if (desk.ctx.state === 'running') {
      levels();
      const tall = view.now.mpp * view.height, now = desk.ctx.currentTime;
      glide(desk.far.frequency, 1500 + 3600 / (1 + tall / 220), now, 0.4);
      glide(desk.dry.gain, 0.45 + 0.4 / (1 + tall / 200), now, 0.4);
      glide(desk.wet.gain, 0.6 - 0.3 / (1 + tall / 200), now, 0.4);
      // paused: the voices hold for a second while the tape runs down, then let go
      desk.retune(pitch());
      desk.thin(pitch());
      if (clock.paused && !slow) desk.hush();
      slow = clock.paused ? slow + since : 0;
      if (slow < 1.2) machines.update(since, world, pitch() * (clock.paused ? 0.35 : 1)); else machines.release();
      if (!clock.paused) machines.greet(world);
      ambience.update(since);
      if (settings.music > 0) music.update(since);
    }
    since = world = 0;
  });
  prepare();

  game.audio = { play, step, start, hear, get desk() { return desk; }, get machines() { return machines; }, get ambience() { return ambience; },
    stats: () => desk && ({ state: desk.ctx.state, sources: desk.sources, shots: desk.shots, voices: machines.voices.filter((e) => e.voice).length,
      signals: machines.beeps, murmur: [...machines.murmur.keys()], squeeze: desk.limiter.reduction }) };
}
