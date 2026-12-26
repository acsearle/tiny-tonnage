// What gives off smoke, dust, water and fire: the points of the kit (DESIGN.md, "Records without a joint"), turning wheels on
// loose ground, and the 'dig' and 'dump' events of the machines.  Only what is near the view gives anything, and less the
// smaller it is on the screen.
import * as THREE from 'three';
import { between, clamp } from '../util.js';
import { SURFACES } from '../world.js';
import { PUFF, DUST as VEIL, DROP, FLAME, WORLD, AIR, air } from './particles.js';

const tone = (hex) => new THREE.Color(hex).toArray();
/** Colour of the dust of each kind of loose ground. */
export const DUST = Object.fromEntries(Object.entries({ dirt: '#fff0d6', gravel: '#f6f0e2', sand: '#fff7e2', coal: '#9a9ca3', rock: '#f4f3ee' }).map(([k, v]) => [SURFACES.indexOf(k), tone(v)]));
export const EARTH = DUST[SURFACES.indexOf('dirt')];
const STEAM = [0.96, 0.97, 0.98], EXHAUST = tone('#c6ccd1'), WATER = [0.86, 0.95, 0.98];

const local = new THREE.Vector3(), inverse = new THREE.Matrix4(), outlets = new Map();

/** Radius of the opening that a smoke point sits in: distance to the nearest edge at its height. */
function outlet(model, name, node) {
  const key = `${model.spec} ${name}`;
  if (outlets.has(key)) return outlets.get(key);
  let best = 30;
  for (const part of model.parts) {
    local.setFromMatrixPosition(node.matrixWorld).applyMatrix4(inverse.copy(part.node.matrixWorld).invert());
    const p = model.kit.geometry(part.geometry).attributes.position;
    for (let i = 0; i < p.count; i++) {
      if (Math.abs(p.getY(i) - local.y) > 0.6) continue;
      const d = Math.hypot(p.getX(i) - local.x, p.getZ(i) - local.z);
      if (d > 0.04 && d < best) best = d;
    }
  }
  const r = best === 30 ? 0.3 : best;
  outlets.set(key, r);
  return r;
}

/** One actor's sources, or null if it has none. */
export function sourcesOf(actor) {
  const { model, entry } = actor, list = [];
  for (const [name, node] of Object.entries(model.points)) {
    const kind = /^(smoke|spray|flame|spark|dust)\d*$/.exec(name)?.[1];
    if (kind) list.push({ kind, name, node, rate: node.userData.rec.rate ?? 1, due: Math.random(), x: 0, y: 0, z: 0, seen: false, radius: kind === 'smoke' ? outlet(model, name, node) : 0 });
  }
  const wheels = actor.mover && entry.brain !== 'walker';
  if (!list.length && !wheels) return null;
  const { min, max } = model.item;
  return { actor, list, wheels, size: Math.hypot(max[0] - min[0], max[1] - min[1], max[2] - min[2]) / 2, dust: null, look: 0, due: 0, idle: 0,
    lamps: model.lamps.filter((l) => list.some((s) => s.kind === 'flame' && l.position.distanceTo(local.setFromMatrixPosition(s.node.matrixWorld)) < 2.5)) };
}

export class Sources {
  constructor(game, particles) {
    this.game = game;
    this.particles = particles;
    this.records = [];
    game.on('dig', (actor) => this.burst(actor, false));
    game.on('dump', (actor) => this.burst(actor, true));
  }

  /** The colour of the dust at a spot, or null where the ground is firm. */
  dustAt(x, z, y) {
    const { network, world } = this.game;
    if (network.deckAt(x, z, y) !== null) return network.nearest(x, z, 'road', 14)?.track.line.type === 'haul' ? EARTH : null;
    return DUST[world.surfaceAt(x, z)] ?? null;
  }

  /** How many of the particles of `size` metres are worth drawing at this zoom. */
  share(size) {
    const px = size / this.game.view.now.mpp;
    return px < 1.5 ? 0 : clamp(px / 14, 0.2, 1) * this.particles.density;
  }

  inView(x, z, size) {
    const { view } = this.game, { now } = view;
    return Math.hypot(x - now.x, z - now.z) < Math.hypot(view.width, view.height / Math.sin(now.pitch)) * now.mpp / 2 + size * 2 + 15;
  }

  /** world, soft: seconds that the WORLD and the AIR clock moved on in this frame. */
  update(world, soft) {
    for (const s of this.records) {
      const { actor } = s;
      if (actor.parked || !this.inView(actor.x, actor.z, s.size) || actor.held) { for (const p of s.list) p.seen = false; s.due = 0; continue; }
      const speed = Math.abs(actor.mover?.speed ?? 0), load = actor.brain?.sound?.engine ?? null;
      s.idle = speed > 0.4 ? 0 : s.idle + world;
      for (const p of s.list) this.#point(s, p, world, soft, speed, load);
      if (s.wheels && speed > 0.5) this.#wheels(s, world, speed);
      for (const lamp of s.lamps) lamp.on = 0.82 + 0.12 * Math.sin(air.seconds * 11) + 0.1 * Math.sin(air.seconds * 17.3 + 1);
    }
  }

  #point(s, p, world, soft, speed, load) {
    const m = p.node.matrixWorld.elements, x = m[12], y = m[13], z = m[14], first = !p.seen;
    if (first) { p.x = x; p.y = y; p.z = z; p.seen = true; }
    const { actor } = s;
    if (p.kind === 'smoke') {
      if (p.radius < 0.4 && p.rate <= 0.6 && (actor.brain?.sound || actor.entry.group === 'yard')) this.#exhaust(p, x, y, z, world, load ?? 0.35);
      else this.#plume(p, x, y, z, world, first, speed);
    } else if (p.kind === 'flame') this.#flame(p, x, y, z, soft);
    else if (p.kind === 'spray') this.#spray(s, p, m, soft, speed, first);
    else if (p.kind === 'spark') this.#spark(p, x, y, z, soft);
    else if (!actor.brain || (actor.mover ? speed > 0.4 : (load ?? 0) > 0.42) || actor.brain.spin > 0.2) this.#haze(s, p, x, y, z, world, speed);
    p.x = x; p.y = y; p.z = z;
  }

  /** Chimneys and cooling towers: a plume.  When one comes into view all of it is there. */
  #plume(p, x, y, z, world, whole, speed) {
    const r = clamp(p.radius, 0.12, p.rate > 2 ? 18 : 0.4 + 1.1 * p.rate), big = Math.sqrt(r), rate = clamp(4.2 / Math.sqrt(r + 0.3), 1.3, 5) * Math.min(1, 0.5 + p.rate), life = 9 + 5 * Math.min(p.rate, 2.5) + 2 * big;
    const share = Math.max(this.share(3 * r + 1), r < 1 ? 0.75 * this.particles.density : 0), span = whole ? life : world;       // fewer small ones: beads on a string
    for (p.due += span * (rate + speed * 0.6) * share; p.due > 0; p.due--) {
      const f = Math.random(), age = f * span, back = whole ? 0 : f, a = between(0, 6.283), o = r * 0.45 * Math.sqrt(Math.random()), up = between(2.2, 3.2) + 0.5 * big;
      this.particles.add(PUFF, WORLD, age, life * between(0.75, 1.1), x + (p.x - x) * back + Math.cos(a) * o, y - 0.3 * r, z + (p.z - z) * back + Math.sin(a) * o, between(-0.2, 0.2), up, between(-0.2, 0.2),
        r * 0.9, 1 + r * 1.25 + 3 * p.rate ** 0.5, 0.5, 0.28, STEAM[0], STEAM[1], STEAM[2], 0.62, between(0.85, 1.1));
    }
  }

  #exhaust(p, x, y, z, world, load) {
    const work = clamp((load - 0.18) / 0.6, 0, 1), k = 0.45 + p.rate;
    for (p.due += world * (1.5 + 7.5 * work) * this.share(k * 1.2); p.due > 0; p.due--) {
      const f = Math.random();
      this.particles.add(PUFF, WORLD, f * world, between(3, 5), x + (p.x - x) * f, y + (p.y - y) * f, z + (p.z - z) * f, between(-0.2, 0.2), between(1.8, 3) * (0.6 + work), between(-0.2, 0.2),
        0.16 * k + p.radius, k * between(1.3, 2), 1.1, 0.4, EXHAUST[0], EXHAUST[1], EXHAUST[2], 0.34 + 0.4 * work, 0.9);
    }
  }

  #flame(p, x, y, z, soft) {
    const k = p.rate;
    for (p.due += soft * 26 * Math.max(0.4, this.share(2 * k)); p.due > 0; p.due--) {
      this.particles.add(FLAME, AIR, Math.random() * soft, between(0.5, 0.95), x + between(-0.2, 0.2) * k, y + 0.2 * k, z + between(-0.2, 0.2) * k, 0, between(3, 5) * k, 0, 0.95 * k, 0.35 * k, 0.6, 2, 3.2, 1.05, 0.14, 0.8, 0.45);
    }
  }

  #spark(p, x, y, z, soft) {
    if (Math.sin(air.seconds * 1.7 + x) < 0.1) return;                              // it works in spells
    for (p.due += soft * 45 * p.rate * this.share(0.6); p.due > 0; p.due--) {
      const a = between(0, 6.283), v = between(1, 4);
      this.particles.add(DROP, AIR, Math.random() * soft, between(0.3, 0.8), x, y, z, Math.cos(a) * v, between(0.5, 4), Math.sin(a) * v, 0.035, 0.02, 0.4, -9, 9, 5, 1.6, 1, 0);
    }
  }

  /** Water.  Lorries wet the road behind them while they drive; monitors and pipes throw a jet along their own axis. */
  #spray(s, p, m, soft, speed, first) {
    const { actor } = s, x = m[12], y = m[13], z = m[14];
    let ax = m[0], ay = m[1], az = m[2], v, drops, spread, mist, showers = false;
    const cannon = p.node.parent !== actor.model.root;
    if (actor.mover) {
      if (cannon) {
        if (actor.entry.group === 'service' && s.idle < 6 || Math.sin(air.seconds * 0.21 + actor.obj.id) < 0.35) return;
        v = 19; ay = 0.42; spread = 0.05; drops = 110; mist = 0.65;
      } else {
        if (speed < 1) return;
        const c = Math.cos(actor.h), n = Math.sin(actor.h);
        ax = -c; az = n; ay = 0.15; v = 3.6; spread = 0.75; drops = 80; mist = 0.5;
      }
    } else if (actor.entry.group === 'service') { const l = Math.hypot(ax, az) || 1; v = 17; ax /= l; az /= l; ay = 0.4; spread = 0.045; drops = 150; mist = 0.65; }                        // a fire engine at work
    else if (actor.model.size.y > 6 && y > 4) { ax = 0; az = 0; ay = -1; v = 1.2; spread = 0.4; drops = 90; mist = 0.6; showers = true; }       // showers inside
    else { ay = 0.05; v = 2.6; spread = 0.10; drops = 45; mist = 0.3; }                                                         // out of a pipe
    const fall = Math.max(0.2, y - this.game.ground(x, z, y - 1) - (ay > 0.1 ? 0 : 0.9)), n = Math.max(0.3, this.share(0.5));
    const wide = showers ? 2.2 : 0;
    if (showers && Math.random() < 9 * soft * n) {                                                                              // and their mist drifts out at both ends
      const way = Math.random() < 0.5 ? -1 : 1, k = between(3, 5.5);
      this.particles.add(PUFF, AIR, 0, between(2.5, 4), x, y * 0.3 + (y - fall) * 0.7, z, Math.cos(actor.h) * way * k, 0.3, -Math.sin(actor.h) * way * k, 0.7, between(1.5, 2.4), 0.35, 0.12, WATER[0], WATER[1], WATER[2], 0.4, 0.1);
    }
    const life = (v * ay + Math.sqrt(Math.max(0, v * ay) ** 2 + 19.6 * fall)) / 9.8, span = first ? life : soft;
    for (p.due += span * drops * n; p.due > 0; p.due--) {
      const f = Math.random(), k = v * between(0.9, 1.06), puff = Math.random() < mist, side = between(-wide, wide), h = actor.h;
      this.particles.add(puff ? PUFF : DROP, AIR, f * span, life * between(0.85, 1.05),
        x + (p.x - x) * (first ? 0 : f) + Math.sin(h) * side, y, z + (p.z - z) * (first ? 0 : f) + Math.cos(h) * side,
        (ax + between(-spread, spread)) * k, (ay + between(-spread, spread) * 0.6) * k, (az + between(-spread, spread)) * k,
        puff ? 0.1 : 0.035, puff ? 0.35 + 0.05 * v : 0.05, puff ? 0.12 : 0.02, puff ? -8.8 : -9.8, WATER[0], WATER[1], WATER[2], puff ? 0.45 : 0.7, 0.15);
    }
  }

  /** Fine dust in the air where something is being cut, drilled or swept. */
  #haze(s, p, x, y, z, world, speed) {
    const tint = this.dustAt(x, z, y) ?? EARTH, k = clamp(s.size / 14, 0.35, 1.7);
    for (p.due += world * 4 * this.share(k * 2); p.due > 0; p.due--) {
      this.particles.add(VEIL, WORLD, Math.random() * world, between(3, 5.5), x + between(-0.5, 0.5) * k, y, z + between(-0.5, 0.5) * k, between(-0.6, 0.6) * k, between(0.2, 0.9), between(-0.6, 0.6) * k,
        0.4 * k, 2.1 * k, 0.8, 0.05, tint[0], tint[1], tint[2], 0.36, 0.5);
    }
  }

  /** A light veil behind big wheels and tracks. */
  #wheels(s, world, speed) {
    const { actor } = s, { min, max } = actor.model.item, c = Math.cos(actor.h), n = Math.sin(actor.h), back = actor.mover.back ? max[0] * 0.7 : min[0] * 0.7;
    const x = actor.x + c * back, z = actor.z - n * back, wide = Math.min(actor.model.size.z, 9) * 0.42;
    if ((s.look -= world) < 0) { s.look = 0.4; s.dust = this.dustAt(x, z, actor.y); }
    if (!s.dust) return;
    const k = clamp(wide, 0.6, 3.4), go = clamp(speed / 9, 0.12, 1.2), t = s.dust;
    for (s.due += world * (6 + 16 * go) * this.share(k * 1.6); s.due > 0; s.due--) {
      const f = Math.random() * world, side = (Math.random() < 0.5 ? -1 : 1) * wide * between(0.6, 1.1), run = speed * f * (actor.mover.back ? 1 : -1);
      this.particles.add(VEIL, WORLD, f, between(3, 5.5) + k * 0.6, x + c * run + n * side, actor.y + 0.25 * k, z - n * run + c * side, c * speed * 0.25 + between(-0.5, 0.5), between(0.3, 0.9) * k * 0.7, -n * speed * 0.25 + between(-0.5, 0.5),
        0.35 * k, k * between(1.3, 2.3), 0.9, 0.06, t[0], t[1], t[2], 0.3 + 0.4 * go, 0.4);
    }
  }

  /** Something dug in or let go of its load. */
  burst(actor, dump) {
    const { min, max } = actor.model.item;
    if (!this.inView(actor.x, actor.z, max[0] - min[0])) return;
    const node = actor.model.points.tip, tips = !node && dump, k = clamp(actor.model.size.z / 4.2, 0.45, 2.1);
    let x, y, z;
    if (node) { const m = node.matrixWorld.elements; x = m[12]; y = m[13]; z = m[14]; }
    else { const back = dump ? min[0] - 0.4 : 0; x = actor.x + Math.cos(actor.h) * back; z = actor.z - Math.sin(actor.h) * back; y = actor.y + (dump ? 1.2 * k : 0.2); }
    const tint = this.dustAt(x, z, this.game.ground(x, z, y)) ?? (/earth|mining/.test(actor.entry.group) ? EARTH : null);        // what it carries
    if (!tint) return;
    const count = Math.round((tips ? 85 : dump ? 30 : 22) * Math.max(0.3, this.share(k * 2))), spell = tips ? 4 : dump ? 1.2 : 1.5, wide = tips ? actor.model.size.z * 0.35 : 0.6 * k;
    const floor = this.game.ground(x, z, y) + 0.3;
    for (let i = 0; i < count; i++) {
      const a = between(0, 6.283), v = between(0.4, 1.8) * k, o = between(-wide, wide);
      this.particles.add(VEIL, WORLD, -between(0, spell), between(3, 6), x + Math.sin(actor.h) * o, Math.max(floor, dump && !tips ? between(floor, y) : floor), z + Math.cos(actor.h) * o,
        Math.cos(a) * v, between(0.3, tips ? 2.6 : 1.2) * k, Math.sin(a) * v, 0.4 * k, between(1.6, 2.7) * k, 1, 0.05, tint[0], tint[1], tint[2], tips ? 0.75 : 0.5, 0.45);
    }
  }
}
