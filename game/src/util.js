export const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
/** Angle folded into -pi .. pi. */
export const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
export const pick = (list, random = Math.random) => list[Math.floor(random() * list.length)];
export const between = (a, b, random = Math.random) => a + (b - a) * random();

/** Repeatable random numbers. */
export function seeded(seed) {
  let s = seed >>> 0;
  return () => { s = (s + 0x6d2b79f5) >>> 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

/** Kept in the browser between visits; where that is not allowed, or what is there is damaged: nothing. */
export const store = (key, value) => { try { localStorage.setItem(`tiny-tonnage.${key}`, JSON.stringify(value)); } catch { /* full or forbidden */ } };
export const stored = (key) => { try { return JSON.parse(localStorage.getItem(`tiny-tonnage.${key}`)); } catch { return null; } };

export class Emitter {
  #listeners = {};
  on(type, fn) { (this.#listeners[type] ??= []).push(fn); return () => { this.#listeners[type] = this.#listeners[type].filter((f) => f !== fn); }; }
  emit(type, ...args) { for (const fn of this.#listeners[type] ?? []) fn(...args); }
}
