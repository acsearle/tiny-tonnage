// Everything on land that slews and hoists: crawler, tower, harbour and lorry cranes (ships have their own: ship.js).  A crane remembers two or three places
// around it (free ground, or the deck of a ship) and moves a couple of loads between them, slowly: hook down, hook on, up,
// round, down, hook off.  Without room for that it just swings its hook about.
// A crane with a grab (joint `grab`) takes bulk goods out of a ship or from a heap to a hopper, another heap or the ground.
//
// The hook always hangs plumb under the jib head and lags behind it a little, as a pendulum.
import * as THREE from 'three';
import { Reach } from './reach.js';
import { Curve, Prop, baseRadius, sector, surroundings } from './arm.js';
import { topAt } from '../footprint.js';
import { HAUL, ROAD } from '../nav.js';
import { SURFACES } from '../world.js';
import { between, clamp, lerp, pick, wrap } from '../util.js';

const D = Math.PI / 180, v = new THREE.Vector3(), w = new THREE.Vector3(), q = new THREE.Quaternion(), m4 = new THREE.Matrix4();
const X = new THREE.Vector3(1, 0, 0), SAMPLES = 40;
const LOOSE = new Set(['dirt', 'gravel', 'sand', 'coal']);       // what a grab digs

export class Crane {
  constructor(actor) {
    const { model, obj } = actor, J = model.joints;
    this.actor = actor;
    this.game = actor.game;
    this.yaw = J.slew;
    this.hoist = J.hoist;
    this.boom = J.boom ?? J.trolley;
    this.grab = J.grab ?? null;
    this.sound = { engine: 0.2, beep: false };
    if (this.yaw && !this.hoist) return new Reach(actor);                    // ladders, concrete pumps: nothing to pick up with
    this.still = !this.yaw || !this.hoist;
    if (this.still) return;
    this.base = actor.mover ? baseRadius(model, this.yaw) : 0;                       // the others are in the clearance grid themselves
    if (J.stick) { J.stick.set(-15); for (const j of [J.extend, J.extend2]) j?.set(lerp(j.min, j.max, 0.8)); }      // a folding crane, unfolded
    this.#measure();
    const own = model.points.cargo, tip = model.points.tip ?? this.hoist.node;
    this.hookDrop = this.hoist.node.getWorldPosition(v).y - tip.getWorldPosition(w).y;
    this.own = own && this.#belongs(own, this.hoist.node) ? own : null;
    if (this.own) this.own.visible = false;
    this.swayX = this.swayZ = this.vx = this.vz = 0;
    this.loads = [];
    if (actor.mover) actor.mover.discs = (fn) => this.discs(fn);
    this.off = this.game.on('pick', (a) => { if (a === actor) for (const l of this.loads) l.prop.hide(); });
    this.fans = Object.entries(model.joints).filter(([n]) => /^fan/.test(n)).map(([, j]) => j);
    this.saved = obj.state?.loads ? obj.state : null;
    this.places = null;
    this.wait = between(0, 1);
    this.curves = null;
  }
  #belongs(node, ancestor) { for (let n = node; n; n = n.parent) if (n === ancestor) return true; return false; }

  /** Reach and height of the jib head (in the frame of the slew joint) against the boom or trolley. */
  #measure() {
    const { yaw, hoist, boom, actor } = this, { rig } = actor.model, table = this.table = [];
    const read = (value) => {
      rig.updateFollowers();
      v.setFromMatrixPosition(hoist.node.matrixWorld).applyMatrix4(m4.copy(yaw.node.matrixWorld).invert());
      table.push({ value, r: v.x, z: v.z, y: v.y - hoist.value });
    };
    if (!boom) read(0);
    else {
      const { rest } = boom, turns = boom.turns;
      const lo = turns ? Math.max(boom.min, rest - 24, 0) : boom.min, hi = turns ? Math.min(boom.max, Math.max(rest + 18, 70)) : boom.max;
      for (let i = 0; i <= SAMPLES; i++) { boom.set(lerp(lo, hi, i / SAMPLES)); read(boom.value); }
      boom.set(rest);
      rig.updateFollowers();
      table.sort((a, b) => a.r - b.r);
    }
    this.near = table[0].r;
    this.far = table.at(-1).r;
    this.top = Math.min(...table.map((t) => t.y));
  }
  #head(r) {
    const { table } = this;
    if (table.length === 1) return table[0];
    let i = 0;
    while (i < table.length - 2 && table[i + 1].r < r) i++;
    const a = table[i], b = table[i + 1], k = clamp((r - a.r) / (b.r - a.r || 1), 0, 1);
    return { value: lerp(a.value, b.value, k), r: lerp(a.r, b.r, k), z: lerp(a.z, b.z, k), y: lerp(a.y, b.y, k) };
  }

  moved() {
    if (this.still) return;
    this.#clear();
    this.saved = null;
    this.places = null;
    this.curves = null;
    this.wait = 0.4;
  }
  dispose() { if (this.still) return; this.actor.obj.state = this.state(); this.off(); this.#clear(); }
  #clear() { for (const l of this.loads) l.prop.dispose(); this.loads = []; this.held = null; }

  /** Kept with the scene: what lies where. */
  state() {
    if (this.still) return undefined;
    if (!this.places && this.saved) return this.saved;                    // it has not even looked round yet
    if (!this.loads.length) return undefined;
    const round = (x) => Math.round(x * 100) / 100;
    return { loads: this.loads.map((l) => ({ item: l.item, paint: l.paint, x: round((l.place ?? l.target).x), z: round((l.place ?? l.target).z), h: round((l.place ?? l.target).h) })),
      free: (this.places ?? []).filter((p) => !p.load).map((p) => [p.x, p.z, p.h].map(round)) };
  }

  discs(fn) {
    if (this.still) return;
    if (this.base) fn(this.actor.x, this.actor.z, this.base * 0.85);
    for (const l of this.loads) if (l !== this.held) fn(l.x, l.z, l.size);
  }

  // -------------------------------------------------------------- loads
  #load({ item, paint } = {}) {
    const { kit, catalog } = this.game, { model } = this.actor;
    let prop, slings = null;
    if (this.own && !item) {
      const parts = [], frame = new THREE.Matrix4().copy(this.hoist.node.matrixWorld).invert();
      for (const { node, geometry } of model.parts) if (this.#belongs(node, this.own)) parts.push({ geometry, matrix: new THREE.Matrix4().multiplyMatrices(frame, node.matrixWorld) });
      prop = new Prop(kit, parts, model.scheme);
      const down = prop.min.y;
      for (const p of prop.parts) p.matrix.premultiply(m4.makeTranslation(0, -down, 0));
      prop.drop = -down;                                                            // hoist joint above the load's underside
    } else {
      if (!item) {
        const most = clamp(this.far * 0.32, 2.2, 12.5);
        const entry = pick([...catalog.values()].filter((e) => {
          const it = kit.items[e.item];
          return e.group === 'cargo' && !e.id.includes('pile') && Math.max(it.max[0] - it.min[0], it.max[2] - it.min[2]) < most && it.max[1] < Math.min(3.4, most * 0.9);
        }));
        if (!entry) return null;
        item = entry.item; paint = entry.paints && pick(entry.paints);
      } else if (!kit.items[item]) return null;
      prop = Prop.item(kit, item, paint);
      slings = this.#slings(prop);
      prop.drop = prop.max.y + slings.height + this.hookDrop;
    }
    const long = prop.max.x - prop.min.x, wide = prop.max.z - prop.min.z;
    return { prop, slings, item, paint, size: Math.max(long, wide) / 2, x: 0, z: 0, y: 0, h: 0, place: null };
  }

  /** Four ropes from the hook to the corners of the load. */
  #slings(prop) {
    const { kit } = this.game, { model } = this.actor, { min, max } = prop;
    const height = 0.35 * Math.max(max.x - min.x, max.z - min.z) + 0.4;
    let rope = null, thin = Infinity;
    for (const { node, geometry } of model.parts) {
      const g = kit.records[geometry], t = g.max[2] - g.min[2];
      if (node.userData.rec?.stretch && t < thin) { rope = geometry; thin = t; }
    }
    if (rope === null) return { height, hide() {}, sync() {}, dispose() {} };
    const parts = [], apex = new THREE.Vector3(0, max.y + height, 0);
    for (const a of [-1, 1]) for (const b of [-1, 1]) {
      const to = new THREE.Vector3(a > 0 ? max.x * 0.8 : min.x * 0.8, max.y * 0.95, b > 0 ? max.z * 0.8 : min.z * 0.8).sub(apex), length = to.length();
      parts.push({ geometry: rope, matrix: new THREE.Matrix4().compose(apex, new THREE.Quaternion().setFromUnitVectors(X, to.divideScalar(length)), new THREE.Vector3(length, 1, 1)) });
    }
    const slings = new Prop(kit, parts, model.scheme);
    slings.height = height;
    slings.hide();
    // they go wherever the load goes
    slings.node = prop.node;
    const { dispose } = prop;
    prop.dispose = () => { slings.dispose(); dispose.call(prop); };
    return slings;
  }

  #put(load) {
    load.prop.node.position.set(load.x, load.y, load.z);
    load.prop.node.rotation.y = load.h;
    load.prop.sync();
  }

  // -------------------------------------------------------------- places
  /** Height of what a load would stand on at x, z, or null where it cannot. */
  #floor(x, z, size) {
    const { game } = this, { nav, world } = game;
    if (!world.inside(x, z, size + 2)) return null;
    for (const a of game.actors.values()) {                                          // on a ship that lies still
      if (a.entry.on !== 'water' || a === this.actor || a.held) continue;
      const f = a.footprint, at = (dx, dz) => topAt(f, a.x, a.z, a.h, x + dx, z + dz), y = at(0, 0);
      if (y === -Infinity) continue;
      const k = size * 0.6, ys = [at(k, 0), at(-k, 0), at(0, k), at(0, -k), y];
      return Math.max(...ys) - Math.min(...ys) < 1 ? { y: a.y + Math.max(...ys), ship: a } : null;
    }
    const k = nav.index(x, z);
    if (k < 0 || nav.kind[k] === HAUL || nav.kind[k] === ROAD || nav.land[k] < size + 1) return null;
    for (const kind of ['road', 'rail']) {                                          // room for what drives past
      const way = game.network.nearest(x, z, kind, size + 14);
      if (way && way.d < way.track.type.width / 2 + size + (kind === 'rail' ? 1 : 0.5)) return null;
    }
    const y = game.ground(x, z);
    return Math.abs(game.ground(x + size * 0.7, z) - y) + Math.abs(game.ground(x, z + size * 0.7) - y) < 0.8 ? { y, ship: null } : null;
  }

  /** Does a machine work there that stays where it is?  `polite`: or one that drives about on a yard of its own. */
  #taken(x, z, r, polite) {
    let hit = false;
    for (const a of this.game.actors.values()) {
      if (a === this.actor || a.held || !a.mover || !a.brain || Math.hypot(a.x - x, a.z - z) > 60) continue;
      const { settles, home } = a.brain;                                             // of a driver (driver.js)
      if (settles === undefined) a.mover.discs((px, pz, pr) => { hit ||= Math.hypot(px - x, pz - z) < pr + r; });
      else if (polite && settles) hit ||= Math.hypot(home[0] - x, home[1] - z) < 13 + r;
    }
    return hit;
  }

  #survey() {
    const { game, yaw, actor, near, far, top } = this, tops = surroundings(actor, far + 6);
    game.nav.refresh();
    actor.sync();
    const deck = yaw.node.position.y, scene = (x, z) => Math.max(game.ground(x, z), tops(x, z));
    this.scene = scene;
    this.about = tops.near;
    this.facing ??= actor.h + yaw.value * D;
    this.version = game.nav.version;
    const low = Math.min(this.base + 1, near);
    this.range = sector(yaw, yaw.value, (a) => {
      for (let r = low; r < far * 0.95; r += 2) { this.#world(r, 0, a, v); if (scene(v.x, v.z) > actor.y + deck + this.top * (0.15 + 0.6 * r / far)) return true; }
      return false;
    });
    this.places = [];
    this.#clear();
    if (this.grab) return this.#heaps();
    const saved = this.saved;
    this.saved = null;
    for (const s of saved?.loads ?? [null, null]) { const l = this.#load(s ?? undefined); if (l) this.loads.push(l); }
    const size = this.loads.reduce((m, l) => Math.max(m, l.size), 0);
    if (!this.loads.length) return;
    const add = (r, a, h, polite = false) => {
      this.#world(r, 0, a, v);
      const { x, z } = v, floor = this.#floor(x, z, size);
      if (!floor || !floor.ship && this.#taken(x, z, size + 0.5, polite) || this.places.some((p) => Math.hypot(p.x - x, p.z - z) < 2 * size + 1.5)) return null;
      for (const other of game.actors.values()) for (const p of other.brain?.places ?? []) if (other !== actor && Math.hypot(p.x - x, p.z - z) < 2 * size + 3) return null;
      if (actor.y + deck + this.#head(r).y + this.hoist.max - Math.min(3, 0.1 * far) < floor.y + Math.max(...this.loads.map((l) => l.prop.drop))) return null;
      const place = { x, z, y: floor.y, ship: floor.ship, sx: floor.ship?.x, sz: floor.ship?.z, h, load: null, yaw: a, r };
      this.places.push(place);
      return place;
    };
    for (const [i, s] of (saved?.loads ?? []).entries()) {
      const { yaw: a, r } = this.#locate(s.x, s.z), p = add(r, a, s.h);
      if (p && this.loads[i]) this.#stow(this.loads[i], p);
    }
    for (const [x, z, h] of saved?.free ?? []) { const { yaw: a, r } = this.#locate(x, z); add(r, a, h); }
    const [lo, hi] = this.range, r0 = Math.max(near, this.base && this.base + size + 1), turned = pick([0, Math.PI / 2]) + actor.h;
    let ships = 0;
    for (let i = 0; i < 160 && this.places.length < 3; i++) {
      const r = lerp(Math.min(r0, far), far * 0.97, Math.random()), a = between(lo, hi);
      const p = add(r, a, turned + between(-0.05, 0.05), i < 120);
      if (p?.ship && ++ships > 1) this.places.pop();
    }
    this.places.sort((a, b) => !!b.ship - !!a.ship);
    this.loads.length > this.places.length - 1 && this.loads.splice(Math.max(0, this.places.length - 1)).forEach((l) => { if (l.place) l.place.load = null; l.prop.dispose(); });
    for (const l of this.loads) if (!l.place) this.#stow(l, this.places.find((p) => !p.load));
  }
  /** Where a grab digs and where it lets go. */
  #heaps() {
    const { game, actor, near, far } = this, [lo, hi] = this.range, deck = actor.y + this.yaw.node.position.y, dig = [], drop = [];
    // places to try: the middle of hoppers, the cargo in ships, heaps, and anywhere
    const spots = [];
    for (const { a: o } of this.about) {
      const { id, on } = o.entry, c = Math.cos(o.h), s = Math.sin(o.h), add = (u, w2, hold) => spots.push([o.x + c * u + s * w2, o.z - s * u + c * w2, hold]);
      if (on === 'water') for (const [u, w2] of cargoOf(game.kit, o.spec)) add(u, w2, true);
      else if (id.includes('hopper')) add(0, 0);
      else if (id.includes('pile')) for (let i = 0; i < 12; i++) add(o.model.size.x * between(-0.3, 0.3), o.model.size.z * between(-0.3, 0.3));
    }
    for (let i = 0; i < 120 + spots.length; i++) {
      const spot = spots[i - 120], at = spot && { ...this.#locate(spot[0], spot[1]), hold: spot[2] }, r = at ? at.r : lerp(near, far * 0.97, Math.sqrt(Math.random())), a = at ? at.yaw : between(lo, hi);
      this.#world(r, 0, a, v);
      if (at && (a > hi || Math.hypot(v.x - spot[0], v.z - spot[1]) > 1)) continue;             // out of reach
      const { x, z } = v, top = this.scene(x, z), under = this.about.find((n) => n.f && topAt(n.f, n.x, n.z, n.h, x, z) > 0.3)?.a;
      if (!game.world.inside(x, z, 3) || deck + this.#head(r).y + this.hoist.max - 2 < top + this.hookDrop) continue;
      const place = { x, z, y: top, r, yaw: a, ship: null };
      if (under?.entry.on === 'water') {
        if (at?.hold && !under.brain?.roams) dig.push({ ...place, ship: under, sx: under.x, sz: under.z, score: 100 - Math.max(...[[2.5, 0], [-2.5, 0], [0, 2.5], [0, -2.5]].map(([dx, dz]) => Math.abs(this.scene(x + dx, z + dz) - top))) });
      } else if (under?.entry.id.includes('hopper')) drop.push({ ...place, score: 100 - 0.1 * r });
      else if (under?.entry.id.includes('pile')) { dig.push({ ...place, score: 40 }); drop.push({ ...place, score: 40 }); }
      else if (!under && this.#floor(x, z, 2.5)) { if (LOOSE.has(SURFACES[game.nav.kind[game.nav.index(x, z)]])) dig.push({ ...place, score: 0 }); drop.push({ ...place, score: 0 }); }
    }
    const best = (list, from) => list.filter((p) => !from || Math.hypot(p.x - from.x, p.z - from.z) > 7).sort((a, b) => b.score - a.score)[0];
    const from = best(dig), to = from && best(drop, from);
    if (to) this.places = [from, to];
  }
  /** One grab full. */
  #scoop(c) {
    const { actor, grab } = this, [from, to] = this.places, spread = (p, d) => this.#locate(p.x + between(-d, d), p.z + between(-d, d)), { hookDrop: under } = this;
    const say = (name, full) => () => { if (this.own) this.own.visible = full; this.game.emit(name, actor); };
    this.#carry(c, spread(from, from.ship ? 1.2 : 0.8), from.y + under - 0.5, under);
    c.grab.to(c.end, grab.min).to(c.end + 2, grab.max);
    c.events.push([c.end + 1.2, say('dig', true)]);
    c.end += 2.3;
    c.y.to(c.end, c.y.last);
    this.#carry(c, spread(to, 0.2), to.y + under + 1.4, under);
    c.grab.to(c.end, grab.max).to(c.end + 1.4, grab.min);
    c.events.push([c.end + 0.5, say('dump', false)]);
    c.end += 2.2;
    c.y.to(c.end, c.y.last);
  }
  #stow(load, place) {
    Object.assign(load, { x: place.x, y: place.y, z: place.z, h: place.h, place });
    place.load = load;
    load.slings?.hide();
    this.#put(load);
  }

  /** World position of a point r ahead of the slew axis and y above the slew joint. */
  #world(r, y, yaw, out) {
    const { node } = this.yaw, z = this.table[0].z, c = Math.cos(yaw * D), s = Math.sin(yaw * D);
    return out.set(r * c + z * s, y, -r * s + z * c).add(node.position).applyMatrix4(node.parent.matrixWorld);
  }
  /** Slew angle (within the range) and reach of a point in the world. */
  #locate(x, z) {
    const { node } = this.yaw, p = w.set(x, 0, z).applyMatrix4(m4.copy(node.parent.matrixWorld).invert()).sub(node.position), side = this.table[0].z;
    const R = Math.max(Math.hypot(p.x, p.z), Math.abs(side) + 0.01), a = (Math.atan2(-p.z, p.x) + Math.asin(side / R)) / D, [lo] = this.range;
    return { yaw: lo + ((a - lo) % 360 + 360) % 360, r: clamp(Math.sqrt(R * R - side * side), this.near, this.far) };
  }

  // -------------------------------------------------------------- the work
  /** Everything as curves: yaw, reach, and height of the hoist joint in the world. */
  #begin() {
    const h = this.hook ?? this.#present();
    return this.curves = { time: 0, end: 0, yaw: new Curve(h.yaw), r: new Curve(h.r), y: new Curve(h.y), face: new Curve(this.facing), grab: this.grab && new Curve(this.grab.value), events: [] };
  }
  #present() {
    const { yaw, boom, table, hoist } = this, value = boom?.value ?? 0;
    const row = table.reduce((a, b) => Math.abs(b.value - value) < Math.abs(a.value - value) ? b : a);
    const [lo] = this.range;
    return this.hook = { yaw: lo + ((yaw.value - lo) % 360 + 360) % 360, r: row.r, y: this.#world(row.r, row.y + hoist.value, yaw.value, v).y };
  }

  /** Adds: up from the present height, round to yaw and r, down to y.  Returns nothing; c.end moves on.
   *  `under`: how far the load hangs below the hoist joint. */
  #carry(c, to, y, under) {
    const from = { yaw: c.yaw.last, r: c.r.last, y: c.y.last }, turn = to.yaw - from.yaw;
    let high = Math.max(from.y, y) + 1.5, head = Infinity;
    for (let k = 0; k <= 16; k++) { this.#world(lerp(from.r, to.r, k / 16), 0, lerp(from.yaw, to.yaw, k / 16), v); high = Math.max(high, this.scene(v.x, v.z) + under + 2.5, this.#over(v.x, v.z) + under); head = Math.min(head, this.#head(lerp(from.r, to.r, k / 16)).y); }
    const level = this.actor.y + this.yaw.node.position.y;
    high = Math.min(high, level + head + this.hoist.max);
    high = Math.max(high, y);                       // (the jib may be too low for all that)
    const lift = 0.7 * Math.min(this.hoist.rate, 1.8), up = 1.2 + Math.abs(high - from.y) / lift, down = 1.8 + Math.abs(high - y) / lift;
    const reach = Math.max(from.r, to.r), t = c.end;
    const across = 1.5 + Math.max(Math.abs(turn) / Math.min(this.yaw.rate * 0.5, 1.7 / reach / D), Math.abs(to.r - from.r) / 0.9);
    const go = t + up * (high - from.y > 2 ? 0.55 : 0.2);
    if (Math.abs(turn) > 0.05) c.yaw.to(go, from.yaw).to(go + across, to.yaw);
    if (Math.abs(to.r - from.r) > 0.02) c.r.to(go, from.r).to(go + across, to.r);
    c.y.to(t, from.y).to(t + up, high);
    const land = Math.max(go + across * 0.93, t + up + 0.1);
    c.y.to(land, high).to(land + down * 0.8, y + Math.min(0.6, (high - y) * 0.2)).to(land + down * 0.8 + 1.4, y);
    c.end = Math.max(land + down * 0.8 + 1.4, go + across);
  }

  /** Top of the loads that lie about near x, z. */
  #over(x, z) {
    let y = -Infinity;
    for (const l of this.loads) if (l !== this.last && Math.hypot(l.x - x, l.z - z) < 2.2 * l.size + 1) y = Math.max(y, l.y + l.prop.max.y - Math.min(0, l.prop.min.y) + 1);
    return y;
  }

  #plan() {
    const { places, loads, actor } = this, c = this.#begin();
    if (this.grab && places.length > 1) return this.#scoop(c);
    const free = places.filter((p) => !p.load), load = loads.length && free.length ? pick(loads.length > 1 ? loads.filter((l) => l !== this.last) : loads) : null;
    if (!load) {                                                                    // nothing to do: look busy
      const [lo, hi] = this.range, r = between(this.near, this.far), yaw = clamp(c.yaw.last + between(-90, 90), lo, hi), ground = this.#world(r, 0, yaw, v);
      const head = actor.y + this.yaw.node.position.y + Math.min(this.#head(r).y, this.#head(c.r.last).y), most = head + this.hoist.max, low = Math.max(this.scene(ground.x, ground.z) + this.hookDrop + 2, head + this.hoist.min);
      this.#carry(c, { yaw, r }, Math.min(most, lerp(low, most, between(0.3, 0.8))), this.hookDrop);
      c.end += between(3, 8);
      return;
    }
    this.last = load;
    const place = pick(free), from = load.place, a = this.#locate(load.x, load.z), b = this.#locate(place.x, place.z), under = load.prop.drop;
    this.#carry(c, a, load.y + under, this.hookDrop);
    // the hook turns to suit the load, and the load to lie straight at its new place
    const face = load.h + Math.PI * Math.round((this.facing - load.h) / Math.PI);
    c.face.to(c.end * 0.8, face);
    c.end += between(1.5, 3);
    c.events.push([c.end, () => { this.held = load; from.load = null; load.place = null; load.target = place; place.load = load; this.game.emit('clank', actor); }]);
    c.end += 0.3;
    c.y.to(c.end, load.y + under);
    const start = c.end;
    this.#carry(c, b, place.y + under, under);
    c.face.to(start + 2, face).to(c.end - 3, face + wrap(place.h - load.h));
    load.extra = load.h - face;
    c.end += 0.4;
    c.events.push([c.end, () => { this.held = null; load.place = place; load.slings?.hide(); this.game.emit('clank', actor); }]);
    c.end += between(1, 2.5);
    c.yaw.to(c.end, c.yaw.last); c.y.to(c.end, c.y.last);
    c.end += between(0.5, 4);
  }

  step(dt) {
    if (this.still) return;
    this.actor.mover?.settle(dt);
    for (const f of this.fans) f.set((f.value + 140 * dt) % 360);
    if (this.curves && !this.places.every((p) => this.#there(p))) this.curves = null;        // the ship has gone from under it
    if (!this.places || !this.curves && (this.game.nav.dirty || this.version !== this.game.nav.version)) {
      if ((this.wait -= dt) > 0 || !this.game.budget()) return;
      if (this.places && this.#fine()) this.version = this.game.nav.version;
      else { if (this.places) this.saved = this.state() ?? null; this.#survey(); this.hook = null; }
    }
    if (!this.curves) this.#plan();
    const c = this.curves, { hook, held, sound } = this;
    c.time += dt;
    while (c.events.length && c.time >= c.events[0][0]) c.events.shift()[1]();
    const before = hook.yaw, y = hook.y;
    hook.yaw = c.yaw.at(c.time); hook.r = c.r.at(c.time); hook.y = c.y.at(c.time);
    this.facing = c.face.at(c.time);
    this.grab?.set(c.grab.at(c.time));
    this.#pose(dt);
    if (held && held === this.held) {
      held.h = this.facing + held.extra;
      held.x = this.at.x; held.z = this.at.z; held.y = this.at.y - held.prop.drop;
      this.#put(held);
      held.slings?.sync();
    }
    const work = Math.abs(hook.yaw - before) / dt / 4 + Math.abs(hook.y - y) / dt / 2;
    sound.engine += (clamp(0.2 + 0.5 * work, 0, 1) - sound.engine) * Math.min(1, 2 * dt);
    if (c.time >= c.end) this.curves = null;
  }

  /** Is the ship that this place is on still there? */
  #there({ ship, sx, sz }) { return !ship || !ship.held && Math.hypot(ship.x - sx, ship.z - sz) < 0.5 && this.game.actors.has(ship.obj.id); }

  /** Are the places still free after something was built, and the ships still there? */
  #fine() {
    this.game.nav.refresh();
    return this.places.length > 1 && this.places.every((p) => {
      if (!this.#there(p)) return false;
      if (this.grab) return true;
      const f = this.#floor(p.x, p.z, this.loads[0]?.size ?? 2);
      return f && Math.abs(f.y - p.y) < 0.3;
    });
  }

  /** Joints from the hook's wanted position, and the hook as a pendulum under the jib head. */
  #pose(dt) {
    const { hook, yaw, boom, hoist } = this, head = this.#head(hook.r), { node } = hoist;
    yaw.set(hook.yaw);
    boom?.set(head.value);
    const pivot = this.#world(head.r, head.y, hook.yaw, v), length = Math.max(1, pivot.y - hook.y);
    // sway: the bob is left behind when the head speeds up, and comes back
    if (this.at) {
      const ax = (pivot.x - this.px) / dt, az = (pivot.z - this.pz) / dt, slack = this.held || length > 6 ? 1 : 0.6;
      const pull = 9.8 / Math.max(length, 5), damp = 0.55;
      this.vx += (-(ax - this.ux) * slack / dt - pull * this.swayX - damp * this.vx) * dt;
      this.vz += (-(az - this.uz) * slack / dt - pull * this.swayZ - damp * this.vz) * dt;
      this.swayX = clamp(this.swayX + this.vx * dt, -0.12 * length, 0.12 * length);
      this.swayZ = clamp(this.swayZ + this.vz * dt, -0.12 * length, 0.12 * length);
      this.ux = ax; this.uz = az;
      const calm = Math.exp(-dt * (this.curves.end - this.curves.time < 5 ? 1.5 : 0));
      this.swayX *= calm; this.swayZ *= calm; this.vx *= calm; this.vz *= calm;
    } else { this.at = new THREE.Vector3(); this.ux = this.uz = 0; }
    this.px = pivot.x; this.pz = pivot.z;
    this.at.set(pivot.x + this.swayX, Math.min(hook.y, pivot.y + hoist.max), pivot.z + this.swayZ);
    // into the frame of the head, whose axes are those of the slewing part
    w.copy(this.at).sub(pivot).applyQuaternion(yaw.node.getWorldQuaternion(q).invert());
    hoist.value = w.y;
    node.position.set(w.x + (this.lead ??= node.position.x), w.y, w.z);
    node.rotation.set(0, this.facing - this.actor.h - hook.yaw * D, 0);
  }
}

const holds = new Map();
/** Places [x, z] in the space of a ship where bulk cargo lies open, spread evenly over the faces of the material `cargo` that look up. */
function cargoOf(kit, spec) {
  if (holds.has(spec)) return holds.get(spec);
  let area = 0;
  const out = [], faces = [], world = [], cargo = kit.slots.indexOf('cargo'), p = [v, w, new THREE.Vector3()];
  kit.item(spec).nodes.forEach((n, i) => {
    const m = new THREE.Matrix4().compose(new THREE.Vector3(...n.t), n.q ? new THREE.Quaternion(...n.q) : new THREE.Quaternion(), n.s ? new THREE.Vector3(...n.s) : new THREE.Vector3(1, 1, 1));
    world[i] = n.parent === undefined ? m : m.premultiply(world[n.parent]);
    if (n.geo === undefined) return;
    const { attributes: { position, slot }, index: { array } } = kit.geometry(n.geo);
    for (let t = 0; t < array.length; t += 3) {
      if (slot.getX(array[t]) !== cargo) continue;
      for (let k = 0; k < 3; k++) p[k].fromBufferAttribute(position, array[t + k]).applyMatrix4(world[i]);
      const [a, b, c] = p, up = ((b.z - a.z) * (c.x - a.x) - (b.x - a.x) * (c.z - a.z)) / 2;             // its area seen from above
      if (up > 0.02) { area += up; faces.push([area, (a.x + b.x + c.x) / 3, (a.z + b.z + c.z) / 3]); }
    }
  });
  if (area > 20) for (let i = 0; i < 60; i++) { const at = (i + 0.5) / 60 * area; out.push(faces.find((f) => f[0] >= at).slice(1)); }
  holds.set(spec, out);
  return out;
}
