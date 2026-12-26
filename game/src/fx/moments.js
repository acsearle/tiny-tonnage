// Answers to the hand: the soft outline under what is held, the landing with a puff, a ring and a small wobble, a splash in the
// water, leaves out of trees, the rush of water into a pit; and leaves that fall by themselves.  All in real time, whatever the world does.
import * as THREE from 'three';
import { between, clamp } from '../util.js';
import { SEA } from '../world.js';
import { PUFF, DUST, DROP, LEAF, HAND, REAL, AIR } from './particles.js';

const WOBBLE = 0.55;                  // seconds
const LEAVES = { 'tree-blossom': ['#ffc4d8', '#ffe3ec'], 'tree-autumn': ['#e8892e', '#d9562c', '#f0b83a'], 'tree-birch': ['#a9c65a', '#d8c94e'] }, GREENS = ['#6fa04c', '#8fbf58'];
const linear = (list) => list.map((c) => new THREE.Color(c).toArray());
const FALLING = Object.fromEntries(Object.entries(LEAVES).map(([k, v]) => [k, linear(v)])), GREEN = linear(GREENS);
const isTree = (entry) => entry.group === 'nature' && /^(tree-(?!stump)|bush|hedge)/.test(entry.id);

export class Moments {
  constructor(game, particles, sources) {
    Object.assign(this, { game, particles, sources });
    this.landings = [];               // { actor, time: -1 while it falls }
    this.glow = 0;
    this.trees = [];
    this.due = 0;
    for (const e of ['place', 'drop']) game.on(e, (actor) => { this.landings = this.landings.filter((l) => l.actor !== actor); this.landings.push({ actor, time: -1 }); });
    game.on('delete', (actor) => this.#puff(actor, 0.7));
    game.on('hop', (actor, from) => {                                                  // gone in a puff here, and let down with one there
      if (from) this.#puff({ ...from, entry: actor.entry, model: actor.model, game }, 0.6);
      this.landings = this.landings.filter((l) => l.actor !== actor);
      this.landings.push({ actor, time: 0 });
      this.#puff(actor, 0.8);
    });
    game.on('land', (tool, x, z) => this.#till(tool, x, z));
  }

  use(actors) { this.trees = actors.filter((a) => isTree(a.entry)); }

  /** dt: real seconds;  soft: seconds of the AIR clock. */
  update(dt, soft) {
    for (const l of this.landings) this.#land(l, dt);
    this.landings = this.landings.filter((l) => l.time < WOBBLE);
    this.#hold(dt);
    this.#rush(dt);
    if (this.trees.length && this.game.view.now.mpp < 0.16) {
      for (this.due += soft * 0.012 * Math.min(this.trees.length, 60); this.due > 0; this.due--) {
        const tree = this.trees[Math.floor(Math.random() * this.trees.length)];
        if (this.sources.inView(tree.x, tree.z, 5) && /blossom|autumn|birch|broad|oak/.test(tree.entry.id)) this.#shed(tree, tree.entry.id in FALLING ? 3 : 1, AIR);
      }
    }
  }

  // -------------------------------------------------------------- in the hand
  #hold(dt) {
    const { hand } = this.game.tools, { particles } = this;
    this.glow += ((hand && this.game.tools.at ? 1 : 0) - this.glow) * Math.min(1, 14 * dt);
    if (hand) {
      const { actor } = hand, { min, max } = actor.model.item, k = this.where = {};
      this.#box(actor, min, max, k);
      k.y = actor.entry.on === 'water' && !actor.ashore ? SEA : Math.max(this.game.world.waterAt(actor.x, actor.z), actor.y);
    }
    const k = this.where;
    if (k) particles.pin(0, HAND, k.x, k.y, k.z, k.h, k.a, k.b, k.corner, 1, 1, 1, this.glow > 0.02 ? this.glow * (0.66 + 0.06 * Math.sin(performance.now() / 260)) : 0);
  }

  /** The rectangle that a thing stands on. */
  #box(actor, min, max, out) {
    const u = (min[0] + max[0]) / 2, v = (min[2] + max[2]) / 2, c = Math.cos(actor.h), s = Math.sin(actor.h);
    out.x = actor.x + c * u + s * v; out.z = actor.z - s * u + c * v; out.h = actor.h;
    out.a = (max[0] - min[0]) / 2; out.b = (max[2] - min[2]) / 2;
    if (isTree(actor.entry)) out.a = out.b = 0.75 * Math.min(out.a, out.b);
    out.corner = Math.min(out.a, out.b) * (isTree(actor.entry) ? 1 : 0.4);
    return out;
  }

  // -------------------------------------------------------------- on the ground
  #land(l, dt) {
    const { actor } = l, { root, size } = actor.model;
    if (actor.held || !actor.model.parts.length) { l.time = WOBBLE; root.scale.set(1, 1, 1); return; }
    if (l.time < 0) {
      if (actor.hover > 0.02) return;
      l.time = 0;
      this.#puff(actor, 1);
    }
    l.time += dt;
    // a quick squash and a smaller stretch: a car gives more than a factory
    const amount = clamp(0.42 / Math.sqrt(Math.max(size.x, size.y, size.z)), 0.012, 0.16), t = l.time / WOBBLE, wave = t >= 1 ? 0 : -amount * Math.cos(t * 11) * (1 - t) ** 2;
    root.scale.set(1 - wave * 0.4, 1 + wave, 1 - wave * 0.4);
    actor.sync();
  }

  #puff(actor, force) {
    const { particles, game } = this, { entry, model } = actor, k = this.#box(actor, model.item.min, model.item.max, box), big = Math.hypot(k.a, k.b);
    if (!this.sources.inView(actor.x, actor.z, big)) return;
    if (entry.on === 'water' ? !actor.ashore : actor.y < game.world.waterAt(actor.x, actor.z) - 0.1) return this.#splash(k, big, force);
    if (isTree(entry)) this.#shed(actor, Math.round(clamp(6 + 2.5 * model.size.y, 6, 34) * force), REAL);
    const tint = this.sources.dustAt(actor.x, actor.z, actor.y) ?? [0.93, 0.92, 0.86], s = clamp(0.35 * Math.sqrt(big), 0.25, 2.2), y = actor.y + 0.1;
    particles.ring(k.x, actor.y, k.z, k.h, k.a, k.b, k.corner, clamp(0.5 * big, 1.1, 9), clamp(0.08 * big, 0.3, 1.4), 0.55 + 0.06 * Math.sqrt(big), 1, 1, 0.97, 0.55 * force);
    // puffs all along the edge, blown outwards
    const c = Math.cos(k.h), n = Math.sin(k.h), round = 4 * (k.a + k.b), count = clamp(Math.round(round / s * 1.8), 14, 110) * force;
    for (let i = 0; i < count; i++) {
      let w = Math.random() * round, u, v, du = 0, dv = 0;
      if (w < 2 * k.a) { u = w - k.a; v = k.b; dv = 1; } else if ((w -= 2 * k.a) < 2 * k.b) { u = k.a; v = w - k.b; du = 1; }
      else if ((w -= 2 * k.b) < 2 * k.a) { u = w - k.a; v = -k.b; dv = -1; } else { u = -k.a; v = w - 2 * k.a - k.b; du = -1; }
      du += between(-0.3, 0.3); dv += between(-0.3, 0.3);
      const speed = s * between(2.2, 4.2);
      particles.add(DUST, REAL, -between(0, 0.04), between(0.55, 1.05) * (1 + 0.2 * s), k.x + c * u + n * v, y, k.z - n * u + c * v, (c * du + n * dv) * speed, between(0.3, 1.1) * s, (-n * du + c * dv) * speed,
        0.45 * s, between(1.2, 2.4) * s, 3.2, 0.2, tint[0], tint[1], tint[2], 0.5, 0.12);
    }
  }

  #splash(k, big, force) {
    const { particles } = this, s = clamp(0.5 * Math.sqrt(big), 0.4, 2.6), c = Math.cos(k.h), n = Math.sin(k.h);
    for (let i = 0; i < 3; i++) particles.ring(k.x, SEA, k.z, k.h, k.a * 0.85, k.b * 0.85, k.corner, clamp(0.7 * big, 2, 12) * (1 - 0.18 * i), clamp(0.035 * big, 0.2, 0.7), 1.5 + 0.2 * i, 1, 1, 1, 0.6 * force / (1 + 0.4 * i), 0.22 * i);
    const count = clamp(16 * s + 8, 14, 60) * force;
    for (let i = 0; i < count; i++) {
      const a = Math.random() * 6.283, u = Math.cos(a) * k.a * 0.95, v = Math.sin(a) * k.b * 0.95, x = k.x + c * u + n * v, z = k.z - n * u + c * v, out = between(0.6, 2) * s;
      const du = Math.cos(a) * k.b, dv = Math.sin(a) * k.a, l = Math.hypot(du, dv) || 1, vx = (c * du + n * dv) / l * out, vz = (-n * du + c * dv) / l * out, up = between(2.5, 5) * Math.sqrt(s);
      particles.add(DROP, REAL, 0, up / 4.9, x, SEA, z, vx, up, vz, 0.05 * Math.sqrt(s), 0.04, 0.02, -9.8, 0.9, 0.97, 1, 0.8, 0);
      if (i % 2) particles.add(PUFF, REAL, 0, between(0.6, 1.1), x, SEA + 0.1, z, vx, up * 0.55, vz, 0.2 * s, 0.75 * s, 1.5, -4, 0.95, 0.98, 1, 0.5, 0.1);
    }
  }

  /** Leaves out of the crown. */
  #shed(actor, count, clock) {
    const tints = FALLING[actor.entry.id] ?? GREEN, { size } = actor.model, r = Math.max(0.4, Math.min(size.x, size.z) * 0.38);
    for (let i = 0; i < count; i++) {
      const c = tints[i % tints.length], h = size.y * between(0.4, 0.85), a = between(0, 6.283), o = r * Math.sqrt(Math.random()), k = clock === REAL ? between(0.5, 2) : 0.2;
      this.particles.add(LEAF, clock, 0, 0.5 + h / 1.5, actor.x + Math.cos(a) * o, actor.y + h, actor.z + Math.sin(a) * o, Math.cos(a) * k, between(-0.2, 0.8), Math.sin(a) * k,
        between(0.14, 0.22), 0.14, 1.2, -1.75, c[0], c[1], c[2], 1, 0.35);
    }
  }

  /** Water falls into a pit that was dug through to it. */
  #rush(dt) {
    const { game: { terrain: { flood, level }, world }, particles } = this;
    if (flood !== this.flood) { this.flood = flood; this.spray = 0; if (flood) this.game.emit('flood', ...flood.gaps[0] ?? [0, 0], flood); }
    if (!flood?.gaps.length) return;
    const { gaps } = flood;
    for (this.spray += dt * Math.min(160, 50 + 12 * gaps.length) * (1 - flood.done); this.spray > 0; this.spray--) {
      const [gx, gz] = gaps[Math.floor(Math.random() * gaps.length)], x = gx + between(-1.5, 1.5), z = gz + between(-1.5, 1.5), y = Math.max(world.height(x, z), level.value), a = Math.random() * 6.283, v = between(1, 4);
      particles.add(DROP, REAL, 0, between(0.5, 0.9), x, y + 0.3, z, Math.cos(a) * v, between(2, 5), Math.sin(a) * v, 0.12, 0.07, 0.02, -9.8, 0.9, 0.97, 1, 0.8, 0);
      particles.add(PUFF, REAL, 0, between(0.7, 1.4), x, y + 0.2, z, Math.cos(a) * v * 0.6, between(0.8, 2.2), Math.sin(a) * v * 0.6, 0.6, between(1.6, 3), 1.2, -2, 0.95, 0.98, 1, 0.5, 0.1);
    }
  }

  /** The brushes for land and water. */
  #till(tool, x, z) {
    const now = performance.now();
    if (now - (this.tilled ?? 0) < 45 || !['raise', 'lower', 'smooth', 'flatten', 'terrace', 'water'].includes(tool)) return;
    this.tilled = now;
    const { world, tools } = this.game, r = tools.tool?.radius ?? 8, a = Math.random() * 6.283, o = r * Math.sqrt(Math.random()), px = x + Math.cos(a) * o, pz = z + Math.sin(a) * o, y = world.height(px, pz);
    const tint = this.sources.dustAt(px, pz, y) ?? [0.9, 0.85, 0.72], s = clamp(r * 0.12, 0.6, 2);
    if (world.wet(px, pz)) this.particles.ring(px, SEA, pz, 0, 0.2, 0.2, 0.2, s * 2.5, 0.25, 1, 1, 1, 1, 0.45);
    else this.particles.add(DUST, REAL, 0, between(0.7, 1.2), px, y + 0.1, pz, between(-0.5, 0.5), between(0.6, 1.2), between(-0.5, 0.5), 0.3 * s, 1.3 * s, 1.5, 0.1, tint[0], tint[1], tint[2], 0.5, 0.2);
  }
}
const box = {};
