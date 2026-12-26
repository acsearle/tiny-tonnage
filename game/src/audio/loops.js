// Sounds that go on: engines, running gear, warning signals and the weather.  Each is a loop of a few seconds, as if recorded
// in real time from nearby; the mixer plays them faster for the time-lapse and takes them far away.
import { RATE, add, body, filter, level, noise, put, shape, silence, strike, tone } from './dsp.js';
import { seeded } from '../util.js';

const TAU = Math.PI * 2;

/** A piston engine: every firing is a thump and a puff that ring in the pipes and panels.
 *  rate: firings per second;  cylinders: how many differ;  uneven: by how much;  puff: noise in each;  pipes: resonances. */
function engine({ seconds = 4, rate, cylinders, uneven = 0.25, puff = 0.4, length, pipes, low = 2600, seed }) {
  const random = seeded(seed), out = silence(seconds), count = Math.round(rate * seconds / cylinders) * cylinders;
  const strength = Array.from({ length: cylinders }, () => 1 - uneven * random()), late = strength.map(() => (random() - 0.5) * 0.12 * uneven);
  for (let k = 0; k < count; k++) {
    const c = k % cylinders, a = strength[c] * (0.94 + 0.12 * random());
    put(out, (k + late[c]) / count * seconds, length, (t) => a * Math.sin(Math.min(1, t / length) * Math.PI) * Math.exp(-t / length * 2) * (1 + puff * (random() * 4 - 2)), true);
  }
  return filter(body(out, pipes, true), 'low', low, 0.6, true);
}
/** A tone that fits the loop, wavering `depth` (0..1) a whole number of times. */
function whine(seconds, f, partials, depth = 0.004, turns = 3) {
  const whole = Math.round(f * seconds) / seconds;
  return tone(seconds, (t) => whole * (1 + depth * Math.cos(TAU * turns * t / seconds)), partials);
}
const hiss = (seconds, f, q, seed) => filter(noise(seconds, seed), 'band', f, q, true);

const petrol = () => engine({ rate: 58, cylinders: 4, uneven: 0.12, puff: 0.25, length: 0.004, pipes: [[118, 3, 1], [290, 3, 0.7], [640, 2, 0.35], [1500, 1.5, 0.1]], seed: 3 });
const diesel = () => {
  const x = engine({ rate: 42, cylinders: 6, uneven: 0.3, puff: 0.7, length: 0.006, pipes: [[84, 3, 1.1], [205, 3, 0.8], [430, 2.5, 0.45], [1150, 1.2, 0.22]], seed: 5 });
  return add(x, whine(4, 940, [[1, 1], [2.01, 0.2]], 0.01), 0.004);
};
const haul = () => {
  const x = engine({ rate: 74, cylinders: 8, uneven: 0.35, puff: 0.5, length: 0.007, pipes: [[74, 4, 1.3], [148, 3, 0.7], [310, 2, 0.5], [760, 1.2, 0.18]], low: 1800, seed: 7 });
  add(x, hiss(4, 520, 0.7, 8), 0.05);                         // the cooling fan
  return add(x, whine(4, 620, [[1, 1], [2, 0.3]], 0.006), 0.012);
};
const tracked = () => engine({ rate: 50, cylinders: 6, uneven: 0.45, puff: 0.9, length: 0.005, pipes: [[96, 3, 1.1], [240, 3, 0.8], [520, 2.2, 0.5], [1300, 1.2, 0.2]], seed: 9 });
const electric = () => {                                      // transformer hum, a gearbox and its cooling fan
  const x = whine(4, 100, [[1, 0.6], [2, 1], [3, 0.35], [4, 0.4], [6, 0.15]], 0);
  add(x, whine(4, 386, [[1, 1], [2, 0.5], [3, 0.2]], 0.006, 2), 0.6);
  add(x, whine(4, 611, [[1, 1], [2, 0.3]], 0.008, 5), 0.25);
  return add(x, hiss(4, 700, 0.8, 11), 0.5);
};
const loco = () => {
  const x = engine({ seconds: 6, rate: 36, cylinders: 12, uneven: 0.5, puff: 0.6, length: 0.008, pipes: [[72, 4, 1.4], [160, 3, 0.9], [330, 2.4, 0.5], [900, 1.2, 0.15]], low: 1700, seed: 13 });
  return add(x, whine(6, 1180, [[1, 1], [1.5, 0.3]], 0.012, 2), 0.006);
};
const ship = () => {
  const x = engine({ seconds: 8, rate: 9, cylinders: 9, uneven: 0.35, puff: 0.35, length: 0.024, pipes: [[58, 5, 1.6], [116, 4, 0.9], [205, 3, 0.4]], low: 900, seed: 15 });
  return add(x, shape(hiss(8, 260, 0.6, 16), (t) => 1 + 0.35 * Math.cos(TAU * t * 9 / 8)), 0.05);
};
const boat = () => engine({ rate: 13, cylinders: 2, uneven: 0.4, puff: 0.6, length: 0.009, pipes: [[128, 5, 1.2], [260, 4, 0.8], [560, 3, 0.35]], low: 1800, seed: 17 });
const plant = () => {                                         // fans, pumps and steam behind a wall
  const x = whine(6, 50, [[1, 0.6], [2, 1], [3, 0.3], [4, 0.45], [6, 0.12]], 0);
  add(x, whine(6, 147, [[1, 1], [2, 0.4], [3, 0.2]], 0.003, 2), 0.5);
  return add(x, hiss(6, 420, 0.5, 19), 1.6);
};
const rotor = () => shape(filter(hiss(6, 300, 0.6, 20), 'low', 900, 0.7, true), (t) => 0.25 + Math.max(0, Math.cos(TAU * t / 2)) ** 3);

// running gear, at an ordinary working speed
const tyres = () => shape(add(hiss(4, 520, 0.5, 21), hiss(4, 160, 0.8, 22), 1.2), (t) => 1 + 0.2 * Math.sin(TAU * t) + 0.12 * Math.sin(TAU * 2.25 * t));
const traction = () => {                                      // the wheel motors of the biggest trucks, over the noise of the tyres
  const x = whine(4, 236, [[1, 1], [2, 0.6], [3, 0.35], [5, 0.12]], 0.012, 1);
  return add(add(x, whine(4, 354, [[1, 1], [2, 0.3]], 0.012, 1), 0.5), tyres(), 1.2);
};
const tracks = () => {                                        // links falling on the rollers, and now and then a squeak
  const random = seeded(23), out = silence(5), plate = strike(0.2, [[310, 0.03, 1], [720, 0.025, 0.8], [1240, 0.02, 0.5], [1900, 0.012, 0.3]]);
  for (let k = 0; k < 45; k++) { const a = 0.5 + 0.5 * random(), at = (k + 0.3 * random()) / 9; put(out, at, 0.19, (t) => a * plate[Math.floor(t * RATE)], true); }
  for (const [at, f, long] of [[0.35, 820, 0.28], [1.5, 690, 0.4], [2.25, 905, 0.2], [3.4, 760, 0.45], [4.3, 1010, 0.16]]) {
    let phase = 0;
    put(out, at, long, (t) => {
      const u = t / long;
      phase += TAU * f * (1 + 0.16 * Math.sin(u * Math.PI) + 0.02 * Math.sin(TAU * 31 * t)) / RATE;
      return 0.24 * Math.sin(u * Math.PI) ** 2 * (Math.sin(phase) + 0.5 * Math.sin(2 * phase) + 0.25 * Math.sin(3 * phase));
    }, true);
  }
  return add(out, hiss(5, 240, 0.7, 24), 0.5);
};
const rails = () => {                                         // four axles over each joint, and steel rolling on steel
  const out = silence(4), joint = strike(0.3, [[96, 0.06, 1.2], [230, 0.045, 0.9], [610, 0.03, 0.5], [1350, 0.018, 0.25]]);
  for (let k = 0; k < 3; k++) for (const [at, a] of [[0, 1], [0.13, 0.8], [0.58, 0.95], [0.71, 0.75]]) put(out, (k * 4) / 3 + at, 0.29, (t) => a * joint[Math.floor(t * RATE)], true);
  return add(add(out, hiss(4, 340, 0.6, 25), 0.45), hiss(4, 1500, 1.5, 26), 0.12);
};

// warning signals
const beep = () => {
  const on = 0.46;
  return shape(tone(0.96, 760, [[1, 1], [2, 0.12], [3, 0.16]]), (t) => (t < on ? Math.min(1, t / 0.012, (on - t) / 0.03) : 0));
};
const kssh = () => {
  const x = body(noise(0.9, 31), [[900, 1.2, 1], [1700, 1.4, 0.8]], true);
  return shape(x, (t) => (t < 0.36 ? Math.min(1, t / 0.02, (0.36 - t) / 0.06) : 0));
};
const bell = () => {
  const out = silence(1.5), hit = strike(0.7, [[655, 0.24, 1], [1310, 0.16, 0.35], [1765, 0.1, 0.4], [2710, 0.05, 0.2]]);
  return add(add(out, hit), hit, 0.85, 0.75);
};

// the weather and what lives in it
const wind = () => {
  const random = seeded(41), a = random() * 6, b = random() * 6, x = filter(hiss(14, 300, 0.45, 42), 'low', 900, 0.6, true);
  return shape(x, (t) => 0.62 + 0.24 * Math.sin(TAU * t / 14 + a) + 0.14 * Math.sin(TAU * 3 * t / 14 + b));
};
const leaves = () => shape(add(hiss(11, 2600, 0.6, 43), hiss(11, 1300, 0.7, 44), 0.6), (t) => 0.45 + 0.3 * Math.sin(TAU * t / 11) + 0.25 * Math.sin(TAU * 4 * t / 11 + 1) * Math.sin(TAU * t / 11 + 2));
const water = () => {                                         // small waves folding over, each its own size and colour
  const random = seeded(45), out = silence(13), low = hiss(13, 420, 0.7, 46), mid = hiss(13, 900, 0.9, 47), high = hiss(13, 1900, 0.8, 48);
  for (let k = 0; k < 17; k++) {
    const at = (k + random() * 0.7) / 17 * 13, long = 1.1 + random() * 1.6, a = 0.4 + 0.6 * random(), bright = random();
    const from = Math.floor(at * RATE);
    put(out, at, long, (t) => {
      const i = (from + Math.floor(t * RATE)) % low.length, u = t / long;
      return a * Math.sin(Math.PI * u ** 0.6) ** 2 * (low[i] + (0.6 - 0.3 * u) * mid[i] + bright * 0.35 * (1 - u) * high[i]);
    }, true);
  }
  return add(out, low, 0.12);
};
const crickets = () => {
  const out = silence(9), random = seeded(51);
  for (const [f, every, a, pulses] of [[3350, 0.75, 1, 3], [3620, 1, 0.6, 4], [3130, 1.5, 0.5, 6]]) {
    for (let k = 0; k * every < 9 - 0.01; k++) {
      if (random() < 0.12) continue;
      for (let j = 0; j < pulses; j++) put(out, k * every + j * 0.055 + a * 0.2, 0.036, (t) => a * Math.sin(TAU * f * t) * Math.sin(Math.PI * t / 0.036) ** 2, true);
    }
  }
  return out;
};

// name: [make, loudness (rms)]
const LOOPS = {
  petrol: [petrol, 0.12], diesel: [diesel, 0.12], haul: [haul, 0.12], tracked: [tracked, 0.12], electric: [electric, 0.1], loco: [loco, 0.13],
  ship: [ship, 0.13], boat: [boat, 0.12], plant: [plant, 0.1], rotor: [rotor, 0.1],
  tyres: [tyres, 0.1], traction: [traction, 0.1], tracks: [tracks, 0.09], rails: [rails, 0.11],
  beep: [beep, 0.16], kssh: [kssh, 0.12], bell: [bell, 0.1],
  wind: [wind, 0.12], leaves: [leaves, 0.1], water: [water, 0.12], crickets: [crickets, 0.05],
};
export const loopNames = Object.keys(LOOPS);
export function makeLoop(name) { const [make, rms] = LOOPS[name]; return level(make(), rms, true); }
