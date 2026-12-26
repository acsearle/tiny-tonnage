// Small tools for making sounds as arrays of samples.  Loops are treated as circles: what rings past the end comes in
// again at the start, so they repeat without a seam.
import { seeded } from '../util.js';

export const RATE = 24000;            // samples per second of every generated sound: the world is far away and has no treble
const TAU = Math.PI * 2;

export const silence = (seconds) => new Float32Array(Math.round(seconds * RATE));

export function noise(seconds, seed = 1) {
  const out = silence(seconds), random = seeded(seed);
  for (let i = 0; i < out.length; i++) out[i] = random() * 2 - 1;
  return out;
}

/** Second-order filter, in place.  type: low high band;  round: the array is a loop. */
export function filter(x, type, f, q = 0.707, round = false) {
  const w = TAU * Math.min(f, RATE * 0.45) / RATE, c = Math.cos(w), alpha = Math.sin(w) / (2 * q), a0 = 1 + alpha;
  const b1 = (type === 'low' ? 1 - c : type === 'high' ? -1 - c : 0) / a0;
  const b0 = type === 'band' ? alpha / a0 : Math.abs(b1) / 2, b2 = type === 'band' ? -b0 : b0, a1 = -2 * c / a0, a2 = (1 - alpha) / a0;
  let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
  const run = (from, keep) => {
    for (let i = from; i < x.length; i++) {
      const v = x[i], y = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2;
      x2 = x1; x1 = v; y2 = y1; y1 = y;
      if (keep) x[i] = y;
    }
  };
  if (round) run(Math.max(0, x.length - RATE), false);        // the last second warms the filter up
  run(0, true);
  return x;
}

/** Sum of resonances [[frequency, q, gain], ...] of x: the hollow body a sound comes out of. */
export function body(x, modes, round = false) {
  const out = new Float32Array(x.length);
  for (const [f, q, gain] of modes) add(out, filter(x.slice(), 'band', f, q, round), gain);
  return out;
}

export function add(out, x, gain = 1, at = 0) {
  const n = out.length, from = Math.round(at * RATE);
  for (let i = 0; i < x.length && from + i < n; i++) out[from + i] += x[i] * gain;
  return out;
}

/** Add samples fn(seconds since `at`) for `length` seconds; in a loop they wrap round. */
export function put(out, at, length, fn, round = false) {
  const n = out.length, start = at * RATE, first = Math.ceil(start), count = Math.floor(length * RATE);
  for (let k = 0; k < count; k++) {
    const i = first + k;
    if (i >= n && !round) return out;
    out[((i % n) + n) % n] += fn((i - start) / RATE);
  }
  return out;
}

export function shape(x, fn) { for (let i = 0; i < x.length; i++) x[i] *= fn(i / RATE); return x; }

/** A tone with overtones: partials [[ratio, gain], ...], or a number of them for a brassy sawtooth-like sound.
 *  frequency and gain may be functions of time. */
export function tone(seconds, frequency, partials = [[1, 1]], gain = 1) {
  const out = silence(seconds), list = typeof partials === 'number' ? Array.from({ length: partials }, (_, k) => [k + 1, 1 / (k + 1)]) : partials;
  const f = typeof frequency === 'number' ? () => frequency : frequency, g = typeof gain === 'number' ? () => gain : gain;
  let phase = 0;
  for (let i = 0; i < out.length; i++) {
    const t = i / RATE, hz = f(t);
    phase += TAU * hz / RATE;
    let s = 0;
    for (const [ratio, a] of list) if (hz * ratio < RATE * 0.4) s += a * Math.sin(phase * ratio);
    out[i] = s * g(t);
  }
  return out;
}

/** Struck metal, wood or glass: [[frequency, seconds to fade, gain], ...]. */
export function strike(seconds, modes) {
  const out = silence(seconds);
  for (const [f, decay, gain] of modes) {
    const w = TAU * f / RATE, k = Math.exp(-1 / (decay * RATE));
    let a = gain;
    for (let i = 0; i < out.length; i++) { out[i] += a * Math.sin(w * i); a *= k; }
  }
  return out;
}

/** Rises over `attack` seconds and dies away at the end over `release`. */
export const swell = (seconds, attack, release) => (t) => {
  const a = Math.min(1, t / attack), b = Math.min(1, Math.max(0, (seconds - t) / release));
  return a * a * (3 - 2 * a) * b * b * (3 - 2 * b);
};

/** To a loudness (rms), without letting peaks pass 0.95; one-shots start and end at zero. */
export function level(x, rms, round = false) {
  let sum = 0, peak = 0, mean = 0;
  for (const v of x) mean += v;
  mean /= x.length;
  for (let i = 0; i < x.length; i++) { x[i] -= mean; sum += x[i] * x[i]; peak = Math.max(peak, Math.abs(x[i])); }
  const gain = Math.min(rms / Math.sqrt(sum / x.length), 0.95 / peak);
  const edge = round ? 0 : Math.min(120, x.length >> 2);
  for (let i = 0; i < x.length; i++) x[i] *= gain;
  for (let i = 0; i < edge; i++) { x[i] *= Math.min(1, i / 24); x[x.length - 1 - i] *= i / edge; }
  return x;
}
