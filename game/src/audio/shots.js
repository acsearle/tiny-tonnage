// Sounds that happen once: horns, blows, birds, and the small notes that answer the player's hand.  See loops.js.
// The notes of the interface are one wooden bar on D; index.js plays it at other pitches of the same five-note scale.
import { RATE, add, body, filter, level, noise, put, shape, silence, strike, swell, tone } from './dsp.js';
import { seeded } from '../util.js';

const TAU = Math.PI * 2;

/** Air horn: a chord of brassy reeds.  blasts: [[start, length, [frequencies]], ...] */
function horn(seconds, blasts, { overtones = 14, attack = 0.05, release = 0.14, pipe = [[420, 1.2, 1], [900, 1.4, 0.8], [1700, 1.5, 0.35]], air = 0.02, bass = 0.4, seed = 1 } = {}) {
  const out = silence(seconds);
  for (const [at, long, chord] of blasts) for (const [i, f] of chord.entries()) {
    const env = swell(long, attack, release);
    const sag = (t) => f * (1 + i * 0.0015) * (1 - 0.03 * Math.exp(-t / attack) - 0.02 * Math.max(0, 1 - (long - t) / release) ** 2);
    add(out, tone(long, sag, overtones, env), 1, at);
    add(out, shape(noise(long, seed + i), env), air, at);
  }
  return add(body(out, pipe), out, bass);
}
const clang = (modes, blow, seed) => {
  const x = strike(0.9, modes);
  return add(add(x, shape(filter(noise(0.12, seed), 'low', 900), (t) => Math.exp(-t / 0.02)), 1.6), strike(0.3, [[blow, 0.07, 1.6]]));
};
/** Many small stones: grains per second and loudness follow env(u), u = 0..1. */
function rubble(seconds, grains, low, high, env, seed) {
  const random = seeded(seed), out = silence(seconds);
  for (let k = 0; k < grains; k++) {
    const u = random();
    if (random() > env(u)) continue;
    const f = low * (high / low) ** random(), a = random() ** 2 * (low / f) ** 0.4, d = 0.004 + 6 / f, from = u * (seconds - 0.1);
    put(out, from, d * 5, (t) => a * Math.sin(TAU * f * t) * Math.exp(-t / d));
  }
  return out;
}
/** Bird: syllables [start, length, from Hz, to Hz, loudness, trill Hz, trill depth]. */
function bird(seconds, syllables, second = 0.08) {
  const out = silence(seconds);
  for (const [at, long, a, b, gain = 1, trill = 0, depth = 0] of syllables) {
    add(out, tone(long, (t) => a * (b / a) ** (t / long) * (1 + depth * Math.sin(TAU * trill * t)), [[1, 1], [2, second]], (t) => gain * Math.sin(Math.PI * t / long) ** 1.3), 1, at);
  }
  return out;
}
const warble = (seed) => {                                    // a blackbird making it up as it goes
  const random = seeded(seed), notes = [];
  let at = 0.02;
  for (let k = 0; k < 5 + random() * 4; k++) {
    const f = 1700 + random() * 1100, long = 0.09 + random() * 0.2;
    notes.push([at, long, f, f * (0.8 + random() * 0.45), 0.6 + 0.4 * random(), 18 + random() * 20, random() < 0.3 ? 0.05 : 0.01]);
    at += long + 0.02 + random() * 0.09;
  }
  return bird(at + 0.1, notes);
};
const gull = (cries, seed) => {
  const random = seeded(seed), out = silence(cries * 0.42 + 0.4);
  for (let k = 0; k < cries; k++) {
    const f = 900 + random() * 160 - k * 18, long = 0.36;
    add(out, tone(long, (t) => f * (1 + 0.34 * Math.sin(Math.PI * Math.min(1, t / long * 1.25)) ** 0.8) * (1 + 0.015 * Math.sin(TAU * 42 * t)), [[1, 0.7], [2, 1], [3, 0.45], [4, 0.15]],
      (t) => Math.sin(Math.PI * t / long) * (1 - k / cries * 0.5)), 1, k * 0.42);
  }
  return filter(out, 'low', 3000);
};
const hoot = (notes, f) => {
  const out = silence(notes.at(-1)[0] + notes.at(-1)[1] + 0.1);
  for (const [at, long, a, k = 1] of notes) add(out, tone(long, (t) => f * k * (1 + 0.04 * Math.sin(Math.PI * t / long)), [[1, 1], [2, 0.18], [3, 0.05]], (t) => a * Math.sin(Math.PI * t / long) ** 0.8), 1, at);
  return out;
};
const earth = (seed, low, high) => {
  const x = rubble(0.32, 260, low, high, (u) => Math.exp(-u * 3.5), seed);
  return add(x, shape(filter(noise(0.3, seed + 1), 'band', 260, 0.8), (t) => Math.exp(-t / 0.05) * Math.min(1, t / 0.008)), 2.2);
};
const drop = (seconds, f, up) => tone(seconds, (t) => f * (1 + up * (t / seconds) ** 1.5), [[1, 1], [2, 0.1]], (t) => Math.exp(-t / seconds * 4) * Math.min(1, t / 0.004));

// name: [make, loudness (rms), ...more ways to make it: one is picked each time]
const SHOTS = {
  hornCar: [0.11, () => horn(0.5, [[0, 0.17, [415, 523]], [0.26, 0.2, [415, 523]]], { attack: 0.012, release: 0.03, overtones: 8 })],
  hornLorry: [0.13, () => horn(1.1, [[0, 1.05, [185, 233, 277]]]), () => horn(1.3, [[0, 0.3, [175, 220, 262]], [0.42, 0.85, [175, 220, 262]]])],
  hornBig: [0.13, () => horn(1.7, [[0, 0.5, [124, 165]], [0.68, 0.95, [124, 165]]], { overtones: 18, pipe: [[300, 1.2, 1], [700, 1.4, 0.7], [1300, 1.5, 0.3]] })],
  hornTrain: [0.13, () => horn(2, [[0, 0.75, [370, 466]], [0.75, 1.2, [311, 392]]], { attack: 0.06, release: 0.12 }), () => horn(1.8, [[0, 0.7, [311, 392]], [0.72, 1, [370, 466]]], { attack: 0.06, release: 0.12 })],
  hornShip: [0.15, () => horn(5.4, [[0, 5.2, [62, 78]]], { overtones: 26, attack: 0.35, release: 0.7, pipe: [[130, 1.5, 1], [270, 1.5, 0.9], [540, 1.5, 0.4]], air: 0.05, bass: 0.7 })],
  hornBoat: [0.12, () => horn(1.5, [[0, 1.4, [208]]], { overtones: 12, attack: 0.05, release: 0.2 })],
  whistle: [0.08, () => bird(0.8, [[0, 0.24, 1500, 2200, 1], [0.3, 0.42, 2300, 1350, 1]], 0.03)],

  clank: [0.09, () => clang([[173, 0.09, 1], [412, 0.14, 0.8], [655, 0.17, 0.5], [983, 0.1, 0.35], [1530, 0.06, 0.2]], 88, 61),
    () => clang([[196, 0.09, 1], [371, 0.12, 0.8], [742, 0.15, 0.45], [1120, 0.09, 0.3]], 80, 62),
    () => clang([[158, 0.1, 1], [455, 0.1, 0.7], [603, 0.16, 0.5], [1290, 0.07, 0.25]], 92, 63)],
  dig: [0.09, ...[71, 72, 73].map((seed) => () => {
    const x = rubble(1.1, 900, 300, 2200, (u) => Math.sin(Math.PI * u ** 0.7), seed);
    return add(x, shape(body(noise(1.1, seed + 9), [[520, 2, 1], [1250, 2.5, 0.4]]), (t) => Math.sin(Math.PI * (t / 1.1) ** 0.7) ** 2 * (0.7 + 0.3 * Math.sin(TAU * 13 * t))), 1.2);
  })],
  dump: [0.12, ...[81, 82].map((seed) => () => {
    const env = (u) => Math.min(1, u * 7) * (1 - u) ** 1.2, x = rubble(2.8, 2600, 90, 1300, env, seed);
    return add(x, shape(filter(noise(2.8, seed + 9), 'band', 150, 0.6), (t) => env(t / 2.8)), 1.8);
  })],

  bird: [0.07, () => warble(101), () => warble(102), () => warble(103), () => warble(104),
    () => bird(1.6, [0, 1, 2, 3].flatMap((k) => [[k * 0.38, 0.12, 3500, 3400, 1], [k * 0.38 + 0.16, 0.15, 2750, 2700, 0.8]])),                                     // tit
    () => bird(1.5, [...Array.from({ length: 9 }, (_, k) => [k * 0.115 - k * k * 0.003, 0.08, 3700 - k * 130, 2900 - k * 90, 0.4 + k * 0.06]), [0.92, 0.3, 2100, 3300, 1, 26, 0.06]]),   // finch
    () => bird(0.7, [[0, 0.07, 3300, 2500], [0.17, 0.07, 3200, 2500, 0.8], [0.42, 0.08, 3400, 2500, 0.7]])],                                                      // sparrow
  pigeon: [0.07, () => hoot([[0, 0.28, 0.7], [0.34, 0.55, 1, 1.12], [0.96, 0.42, 0.8, 1.04], [1.5, 0.26, 0.6], [1.84, 0.3, 0.6]], 430)],
  owl: [0.07, () => hoot([[0, 0.42, 1], [1.5, 0.14, 0.5], [1.74, 0.9, 1, 1.03]], 370)],
  gull: [0.07, () => gull(3, 111), () => gull(5, 112), () => gull(1, 113)],

  note: [0.1, () => shape(strike(0.9, [[587.3, 0.16, 1], [1174.7, 0.07, 0.16], [2310, 0.03, 0.22], [293.7, 0.1, 0.18]]), (t) => Math.min(1, t / 0.002))],
  pad: [0.05, () => { const x = silence(9); for (const f of [292.8, 293.7, 294.9]) add(x, tone(9, f, [[1, 1], [2, 0.25], [3, 0.08]], swell(9, 2.6, 5)), 1); return x; }],
  tick: [0.05, () => strike(0.09, [[1174.7, 0.012, 1], [2349, 0.007, 0.4], [587.3, 0.02, 0.5]])],
  thud: [0.16, () => add(tone(0.45, (t) => 92 + 70 * Math.exp(-t / 0.025), [[1, 1], [2, 0.3]], (t) => Math.exp(-t / 0.085) * Math.min(1, t / 0.003)), shape(filter(noise(0.45, 121), 'low', 420), (t) => Math.exp(-t / 0.03)), 1.2)],
  rustle: [0.07, () => shape(add(filter(noise(0.5, 122), 'band', 2300, 0.8), rubble(0.5, 200, 1500, 4000, (u) => 1 - u, 123), 0.6), (t) => Math.exp(-t / 0.12) * Math.min(1, t / 0.02) * (0.7 + 0.3 * Math.sin(TAU * 17 * t)))],
  splash: [0.1, () => {
    const x = shape(body(noise(0.9, 124), [[500, 0.8, 1], [1400, 0.9, 0.6]]), (t) => Math.min(1, t / 0.03) * Math.exp(-t / 0.18));
    return add(add(add(x, drop(0.16, 330, 0.9), 0.5, 0.12), drop(0.12, 470, 1), 0.35, 0.3), drop(0.1, 410, 1.1), 0.25, 0.46);
  }],
  pop: [0.09, () => add(drop(0.13, 294, 1.2), shape(filter(noise(0.13, 125), 'band', 900, 0.9), (t) => Math.exp(-t / 0.02)), 0.35)],
  swish: [0.07, () => shape(add(filter(noise(0.42, 126), 'band', 1500, 0.9), filter(noise(0.42, 127), 'band', 2900, 1), 0.5), (t) => Math.sin(Math.PI * (t / 0.42) ** 0.6) ** 2)],
  earth: [0.09, () => earth(131, 180, 1100), () => earth(133, 160, 900), () => earth(135, 200, 1300), () => earth(137, 170, 1000)],
  stones: [0.08, () => earth(141, 500, 3000), () => earth(143, 450, 2600), () => earth(145, 550, 3200)],
  bloop: [0.09, () => drop(0.16, 260, 1.2), () => drop(0.14, 330, 1), () => add(drop(0.2, 230, 1.4), drop(0.1, 420, 1), 0.5, 0.07)],
};
export const shotNames = Object.keys(SHOTS);
/** All the ways this sound can be. */
export function makeShot(name) { const [rms, ...ways] = SHOTS[name]; return ways.map((make) => level(make(), rms)); }

/** What the open air answers: a few faint early echoes from far walls, then a long soft tail that loses its treble.  Two channels. */
export function openAir(seconds = 2.6) {
  return [201, 202].map((seed) => {
    const random = seeded(seed), out = silence(seconds), tail = filter(noise(seconds, seed), 'high', 160);
    let y = 0;
    for (let i = 0; i < out.length; i++) {
      const t = i / RATE, k = 0.5 * Math.exp(-t * 1.6) + 0.05;
      y += k * (tail[i] - y);
      out[i] = y * Math.exp(-t / 0.42) * Math.min(1, t / 0.09) * 0.9;
    }
    for (const at of [0.031, 0.053, 0.079, 0.117, 0.171, 0.246]) put(out, at * (0.94 + 0.12 * random()), 0.004, (t) => 0.55 * Math.exp(-at * 7) * Math.sin(Math.PI * t / 0.004));
    let sum = 0;
    for (const v of out) sum += v * v;
    return out.map((v) => v / Math.sqrt(sum));
  });
}
