// Containers: who has which, where the next one can go, and handing them over.
//
// A HOLD is a set of COLUMNS that belong to one actor: the bays of a ship, a stack put down by the player, the ground under
// a crane.  A column holds boxes standing on each other, so the only box that can be taken is the top one and the only
// free place is on top of it: nothing floats and nothing is hidden inside a pile.
//
//   column  { hold, x, z, y, turn, length, cap, boxes }     x z: centre in the space of hold.node; y: underside of the lowest box;
//                                                           turn: heading; length: 20 or 40 feet; cap: most boxes
//   box     { length, tint, flip }                          drawn as a part of the model that has it
//
//   game.cargo.find(area, { length, full, room, claimer })  columns in a turned rectangle { x, z, h, x0, x1, z0, z1 }: x along the
//                                                           heading h, z to its right.  full: a box can be taken; room: one can be added
//   game.cargo.top(column, out)       world place of the top of a column: { x, y, z, h }: underside of the next box, roof of the last
//   game.cargo.ok(column)             still there and at rest (its ship may have been picked up or removed)
//   game.cargo.claim(column, actor)   others leave it alone for the next few minutes; release(column) when done
//   game.cargo.take(column, model, seat)       the top box goes over to `model`, at `seat`
//   game.cargo.put(column, box, model)         and back: `model` is the one that carries it now
//   game.cargo.seat(model, name)      seat of a machine: { node, position, quaternion } of the underside of a box, worked out from the
//                                     sample container that the kit hangs there (joint records `container`, `cargo`), which it hides
//   game.cargo.give(model, seat, length, tint)          a new box for a machine that starts loaded;  drop(box, model) destroys one
//
// Holds are made by brains: `new Hold(game, actor, columns, options)`; `loadOf(kit, spec)` reads the boxes that are modelled into an
// item, and `unpack(actor)` replaces them by real ones.  A hold saves itself as text, one word per column: pack() and fill().
import * as THREE from 'three';
import { footprint } from './footprint.js';
import { wrap } from './util.js';

export const TALL = 2.591, WIDE = 2.438, LONG = { 20: 6.058, 40: 12.192 };
export const TINTS = 6;
const UP = new THREE.Vector3(0, 1, 0), v = new THREE.Vector3(), q = new THREE.Quaternion(), m4 = new THREE.Matrix4();

export class Cargo {
  constructor(game) {
    this.game = game;
    this.holds = new Set();
    this.looks = {};                  // geometry of a box, by length and tint
    for (const length of [20, 40]) this.looks[length] = tinted(game.kit, `P.ContainerStack.Yard(length=${length},rows=1,tiers=1,tint=0)`);
  }

  // -------------------------------------------------------------- looking
  find({ x, z, h, x0, x1, z0, z1 }, { length, full = false, room = false, claimer = null } = {}) {
    const c = Math.cos(h), s = Math.sin(h), out = [], at = {};
    for (const hold of this.holds) {
      if (hold.actor.held) continue;
      if (hold.farFrom(x, z, h, x0, x1, z0, z1)) continue;
      if (full && hold.count <= hold.keep) continue;
      for (const column of hold.columns) {
        if (length && column.length !== length) continue;
        if (full && !column.boxes.length || room && column.boxes.length >= column.cap) continue;
        this.top(column, at);
        const dx = at.x - x, dz = at.z - z, u = c * dx - s * dz, w = s * dx + c * dz;
        if (u < x0 || u > x1 || w < z0 || w > z1) continue;
        if (claimer && this.claimed(column, claimer) || this.#covered(column, at)) continue;
        out.push(column);
      }
    }
    return out;
  }
  top(column, out = {}) {
    const e = column.hold.node.matrixWorld.elements, { x, z } = column, y = column.y + column.boxes.length * TALL;
    out.x = e[0] * x + e[4] * y + e[8] * z + e[12];
    out.y = e[1] * x + e[5] * y + e[9] * z + e[13];
    out.z = e[2] * x + e[6] * y + e[10] * z + e[14];
    out.h = Math.atan2(-e[2], e[0]) + column.turn;
    return out;
  }
  ok(column) { return this.holds.has(column.hold) && !column.hold.actor.held && column.hold.columns.includes(column); }

  /** Did the player stand something on it? */
  #covered(column, at) {
    for (const a of this.game.actors.values()) {
      if (a.obj.y !== undefined && a !== column.hold.actor && !a.held && a.y > at.y - 0.5 && Math.hypot(a.x - at.x, a.z - at.z) < 6) return true;
    }
    return false;
  }
  claimed(column, by) { const { claim } = column; return !!claim && claim.by !== by && claim.until > this.game.clock.world; }
  claim(column, by) { column.claim = { by, until: this.game.clock.world + 240 }; }
  release(column) { column.claim = null; }

  /** Does the ground plan of a box here touch a column that stands on the ground or in a stack?  `but`: a hold to ignore. */
  touches(x, z, h, length, but = null) {
    const at = {}, a = LONG[length] / 2, w = WIDE / 2, r = a + 8;
    for (const hold of this.holds) {
      if (hold === but || hold.afloat || hold.farFrom(x, z, h, -r, r, -r, r)) continue;
      for (const column of hold.columns) {
        this.top(column, at);
        const dx = at.x - x, dz = at.z - z, b = LONG[column.length] / 2, c = Math.abs(Math.cos(at.h - h)), s = Math.abs(Math.sin(at.h - h));
        // two turned rectangles are apart if they are along one of their sides
        const apart = (turn, p, q) => Math.abs(Math.cos(turn) * dx - Math.sin(turn) * dz) > p + c * q + s * w + 0.25 || Math.abs(Math.sin(turn) * dx + Math.cos(turn) * dz) > w + s * q + c * w + 0.25;
        if (!apart(h, a, b) && !apart(at.h, b, a)) return true;
      }
    }
    return false;
  }

  /** Is this patch of ground level, dry, off the roads and empty?  y: the height it should have.  `but`: a hold to ignore, and its crane. */
  clear(x, z, h, length, y, { but = null, margin = 0.6 } = {}) {
    const { game } = this, c = Math.cos(h), s = Math.sin(h), a = LONG[length] / 2 + margin, w = WIDE / 2 + margin;
    if (this.touches(x, z, h, length, but)) return false;
    const near = [...game.actors.values()].filter((o) => o !== but?.actor && !o.drives && !o.held && !o.brain?.roams && Math.hypot(o.x - x, o.z - z) < o.model.size.x / 2 + o.model.size.z / 2 + a);
    for (let i = -3; i <= 3; i++) for (const j of [-1, 0, 1]) {
      const px = x + c * a * i / 3 + s * w * j, pz = z - s * a * i / 3 + c * w * j;
      if (Math.abs(game.ground(px, pz) - y) > 0.3 || !game.world.inside(px, pz, 2)) return false;
      if (near.some((o) => solidAt(o, px, pz))) return false;
    }
    for (const kind of ['road', 'rail']) {
      const n = game.network.nearest(x, z, kind, 20);
      if (n && n.d < n.track.type.width / 2 + (Math.abs(Math.cos(wrap(n.track.at(n.s).h - h))) > 0.7 ? w : a) + 0.5) return false;
    }
    return true;
  }

  /** Points on the ground plans of the columns that cranes stand on the ground. */
  eachSpot(fn) {
    const at = {};
    for (const hold of this.holds) {
      if (!hold.fixed || !hold.node.visible) continue;
      for (const column of hold.columns) {
        this.top(column, at);
        const a = LONG[column.length] / 2, c = Math.cos(at.h), s = Math.sin(at.h);
        for (let d = -a; d <= a; d += a / 6) for (const e of [-0.8, 0.8]) fn(at.x + c * d + s * e, at.z - s * d + c * e);
      }
    }
  }

  // -------------------------------------------------------------- handing over
  take(column, model, seat) {
    const box = column.boxes.pop(), { hold } = column;
    const before = hold.node.getWorldQuaternion(new THREE.Quaternion()).multiply(box.part.node.quaternion);
    hold.changed();
    this.#move(box, hold.actor.model, model);
    seat.node.add(box.part.node);
    box.part.node.position.copy(seat.position);
    // the doors stay at the end where they are
    const facing = (o) => v.set(1, 0, 0).applyQuaternion(o), was = facing(before).clone();
    seat.node.updateWorldMatrix(true, false);
    const now = facing(seat.node.getWorldQuaternion(q).multiply(seat.quaternion));
    this.#turn(box, seat, now.dot(was) < 0);
    return box;
  }
  put(column, box, model) {
    const { hold } = column, node = box.part.node;
    node.updateWorldMatrix(true, false);
    const was = v.set(1, 0, 0).transformDirection(node.matrixWorld).clone();
    this.#move(box, model, hold.actor.model);
    hold.lay(column, box, false);
    if (v.set(1, 0, 0).applyQuaternion(node.getWorldQuaternion(q)).dot(was) < 0) { column.boxes.pop(); hold.lay(column, box, true); }
    hold.changed();
  }
  #turn(box, seat, flip) {
    box.flip = flip;
    box.part.node.quaternion.copy(seat.quaternion);
    if (flip) box.part.node.quaternion.multiply(q.setFromAxisAngle(UP, Math.PI));
    box.part.node.updateMatrix();
  }
  #move(box, from, to) {
    from.parts.splice(from.parts.indexOf(box.part), 1);
    to.parts.push(box.part);
    this.game.kit.paint(box.part.id, to.scheme, to.marked);
  }
  make(model, length, tint) {
    const geometry = this.looks[length][tint], node = new THREE.Object3D();
    node.matrixAutoUpdate = false;     // it hangs or stands still in its parent
    const part = { node, geometry, id: this.game.kit.instance(geometry, model.scheme) };
    model.parts.push(part);
    return { length, tint, flip: false, part };
  }
  drop(box, model) {
    model.parts.splice(model.parts.indexOf(box.part), 1);
    box.part.node.removeFromParent();
    this.game.kit.batch.deleteInstance(box.part.id);
  }
  give(model, seat, length, tint, flip = false) {
    const box = this.make(model, length, tint);
    seat.node.add(box.part.node);
    box.part.node.position.copy(seat.position);
    this.#turn(box, seat, flip);
    return box;
  }

  seat(model, name = model.points.container ? 'container' : 'cargo') {
    const sample = model.points[name];
    if (!sample) return null;
    const geos = model.parts.filter((p) => { for (let n = p.node; n; n = n.parent) if (n === sample) return true; return false; });
    if (!geos.length) return null;
    // the roof of the sample is where the roof of a real one goes
    model.root.updateMatrixWorld(true);
    const toLocal = m4.copy(sample.matrixWorld).invert(), all = new THREE.Box3(), one = new THREE.Box3(), rel = new THREE.Matrix4();
    for (const p of geos) all.union(one.copy(this.game.kit.geometry(p.geometry).boundingBox).applyMatrix4(rel.multiplyMatrices(toLocal, p.node.matrixWorld)));
    const size = all.getSize(new THREE.Vector3()), across = size.z > size.x, node = sample.parent;
    const quaternion = sample.quaternion.clone();
    const position = new THREE.Vector3((all.min.x + all.max.x) / 2, all.max.y - TALL, (all.min.z + all.max.z) / 2).multiply(sample.scale).applyQuaternion(quaternion).add(sample.position);
    if (across) quaternion.multiply(new THREE.Quaternion().setFromAxisAngle(UP, Math.PI / 2));
    sample.visible = false;
    return { node, position, quaternion, length: Math.max(size.x, size.z) > 9 ? 40 : 20 };
  }
}

/** Does something of an actor stand at this point, up to the height of a truck? */
export function solidAt(actor, px, pz) {
  const f = footprint(actor.game.kit, actor.spec), c = Math.cos(actor.h), s = Math.sin(actor.h), dx = px - actor.x, dz = pz - actor.z;
  const i = Math.floor(c * dx - s * dz) - f.x0, j = Math.floor(s * dx + c * dz) - f.z0;
  return i >= 0 && j >= 0 && i < f.w && j < f.d && !!f.solid[j * f.w + i];
}

export class Hold {
  /** `fixed`: stands on the ground by itself and stays when the actor moves.  `keep`: boxes nobody may take.  `afloat`: on a ship. */
  constructor(game, actor, columns = [], { fixed = false, keep = 0, afloat = false } = {}) {
    Object.assign(this, { game, actor, keep, afloat, fixed, version: 0 });
    this.node = fixed ? new THREE.Object3D() : actor.model.root;
    this.columns = [];
    for (const c of columns) this.add(c);
    if (!fixed) this.node.updateMatrixWorld(true);
    game.cargo.holds.add(this);
  }
  get count() { let n = 0; for (const c of this.columns) n += c.boxes.length; return n; }
  get room() { let n = 0; for (const c of this.columns) n += c.cap - c.boxes.length; return n; }

  /** Is no column in this rectangle?  A quick look, for the searches: true only when it is certain. */
  farFrom(x, z, h, x0, x1, z0, z1) {
    if (!this.columns.length) return true;
    const e = this.node.matrixWorld.elements, { cx, cz, r } = this.extent ??= this.#measure(), c = Math.cos(h), s = Math.sin(h);
    const dx = e[0] * cx + e[8] * cz + e[12] - x, dz = e[2] * cx + e[10] * cz + e[14] - z, u = c * dx - s * dz, w = s * dx + c * dz;
    return u < x0 - r || u > x1 + r || w < z0 - r || w > z1 + r;
  }
  /** A circle round the middles of the columns, a little wider for the roll of a ship. */
  #measure() {
    const xs = this.columns.map((o) => o.x), zs = this.columns.map((o) => o.z), cx = (Math.min(...xs) + Math.max(...xs)) / 2, cz = (Math.min(...zs) + Math.max(...zs)) / 2;
    return { cx, cz, r: Math.max(...this.columns.map((o) => Math.hypot(o.x - cx, o.z - cz))) + 3 };
  }

  add({ x, z, y = 0, turn = 0, length = 40, cap = 3 }) {
    const column = { hold: this, x, z, y, turn, length, cap, boxes: [], claim: null };
    this.columns.push(column);
    this.extent = null;
    return column;
  }
  /** Take columns away, with their boxes. */
  clear(columns = [...this.columns]) {
    for (const c of columns) for (const b of c.boxes) this.game.cargo.drop(b, this.actor.model);
    this.columns = this.columns.filter((c) => !columns.includes(c));
    this.extent = null;
    this.changed();
  }
  /** Stand a box on a column. */
  lay(column, box, flip = false) {
    const { node } = box.part;
    this.node.add(node);
    node.position.set(column.x, column.y + column.boxes.length * TALL, column.z);
    node.quaternion.setFromAxisAngle(UP, column.turn + (flip ? Math.PI : 0));
    node.updateMatrix();
    box.flip = flip;
    column.boxes.push(box);
  }
  stack(column, tint, flip = false) { this.lay(column, this.game.cargo.make(this.actor.model, column.length, tint), flip); }
  changed() { this.version++; if (this.fixed) this.node.updateMatrixWorld(true); }

  /** One word per column, bottom to top: 0..5 tint, a..f the same with the doors at the other end, - empty. */
  pack() { return this.columns.map((c) => c.boxes.map((b) => (b.flip ? 'abcdef'[b.tint] : b.tint)).join('') || '-').join(' '); }
  fill(text) {
    text.split(' ').forEach((word, i) => {
      const column = this.columns[i];
      if (!column || word === '-') return;
      for (const k of word.slice(0, column.cap)) { const flip = k >= 'a'; this.stack(column, flip ? 'abcdef'.indexOf(k) : +k, flip); }
    });
    this.changed();
  }
  close() { this.game.cargo.holds.delete(this); }
}

// ---------------------------------------------------------------- boxes that are modelled into an item
const loads = new Map();

const INSET = 0.03;                   // the roof panel lies a little below the top of the frame

/** The containers in the geometry of an item: { columns: [{ x, z, y, turn, length, cap, tints, bay }], bare: Map node index -> geometry without
 *  them, or null when nothing is left }, or null.  `deep`: how many tiers of each bay become real, from the highest down.  In one bay in five of a
 *  ship (deep < 99) all do, as pairs of 20-foot ones: a crane with a short spreader wants work too, and they may not stand on long ones.
 *  The kit leaves out faces that boxes hide from each other, so a column is known by the roof of its top box, and the colours below by the ends. */
export function loadOf(kit, name, deep = 99) {
  const key = `${name}/${deep}`;
  if (loads.has(key)) return loads.get(key);
  const { geo } = kit.item(name).nodes[0];           // only what is fixed to the item: not a box on a hook
  const faces = geo === undefined ? [] : boxFaces(kit, geo), columns = [];
  for (const f of faces) {
    const dx = f.x1 - f.x0, dz = f.z1 - f.z0, long = Math.max(dx, dz), wide = Math.min(dx, dz), x = (f.x0 + f.x1) / 2, z = (f.z0 + f.z1) / 2, roof = f.y1 + INSET;
    // half of a roof: as long and wide as a container, facing up
    if (!f.up || wide < 2.2 || wide > 2.5 || !(Math.abs(long - 6) < 0.25 || Math.abs(long - 12.1) < 0.25)) continue;
    const length = long > 9 ? 40 : 20, c = columns.find((o) => Math.abs(o.x - x) < 0.3 && Math.abs(o.z - z) < 0.3 && o.length === length);
    if (!c) columns.push({ x, z, turn: dz > dx ? Math.PI / 2 : 0, length, roof, bay: Math.round(x), tint: f.tint });
    else if (roof > c.roof) Object.assign(c, { roof, tint: f.tint });
  }
  let load = null;
  if (columns.length) {
    const at = regions(columns), base = new Map(), high = new Map(), bays = [...new Set(columns.map((c) => c.bay))].sort((a, b) => a - b);
    for (const c of columns) { c.ends = []; high.set(c.bay, Math.max(high.get(c.bay) ?? -99, c.roof)); }
    for (const f of faces) for (const { c } of at((f.x0 + f.x1) / 2, (f.z0 + f.z1) / 2)) {
      base.set(c.bay, Math.min(base.get(c.bay) ?? 99, f.y0));
      if ((c.turn ? f.z1 - f.z0 : f.x1 - f.x0) < 0.3) c.ends.push(f);
    }
    for (const c of columns) {
      const bottom = base.get(c.bay), highest = high.get(c.bay), whole = (from) => Math.round((c.roof - from) / TALL);
      c.pair = deep < 99 && c.length === 40 && bays.length > 4 && bays.indexOf(c.bay) % 5 === 2;
      const n = Math.max(0, whole(c.pair ? bottom : Math.max(bottom, highest - deep * TALL)));
      c.y = c.roof - n * TALL;
      c.cap = Math.round((highest - c.y) / TALL);
      const tint = (y) => c.ends.filter((f) => f.y0 < y && f.y1 > y).sort((f, g) => size(g) - size(f))[0]?.tint ?? Math.abs(Math.round(7 * c.x + 3 * c.z + y)) % TINTS;
      c.tints = Array.from({ length: n }, (_, i) => (i === n - 1 ? c.tint : tint(c.y + (i + 0.5) * TALL)));
      c.lid = whole(bottom) > n && n ? tint(c.y - TALL / 2) : null;                             // what is left below needs a roof of its own
    }
    const bare = new Map([[0, strip(kit, geo, columns)]]), aside = (LONG[40] - LONG[20]) / 2;
    load = { columns: columns.flatMap((c) => (c.pair ? [-1, 1].map((e) => ({ ...c, length: 20, x: c.x + e * aside, tints: e < 0 ? c.tints : c.tints.toReversed() })) : [c])), bare };
  }
  loads.set(key, load);
  return load;
}
const size = (f) => (f.x1 - f.x0 + f.z1 - f.z0) * (f.y1 - f.y0);

/** The triangles of a geometry that have the colour of a container: extent, tint, and whether they lie flat and face up. */
function boxFaces(kit, geo) {
  const g = kit.geometry(geo), p = g.attributes.position.array, normal = g.attributes.normal.array, slot = g.attributes.slot.array, index = g.index.array, first = kit.slots.indexOf('box0'), out = [];
  for (let t = 0; t < index.length; t += 3) {
    const [i, j, k] = [index[t], index[t + 1], index[t + 2]], tint = slot[4 * i] - first;
    if (tint < 0 || tint >= TINTS) continue;
    const lo = (e) => Math.min(p[3 * i + e], p[3 * j + e], p[3 * k + e]), hi = (e) => Math.max(p[3 * i + e], p[3 * j + e], p[3 * k + e]);
    out.push({ tint, x0: lo(0), x1: hi(0), y0: lo(1), y1: hi(1), z0: lo(2), z1: hi(2), up: normal[4 * i + 1] > 120 });
  }
  return out;
}

/** (x, z) -> the columns whose ground plan it lies in or near: [{ c, a, b: half the size }]. */
function regions(columns) {
  const grid = new Map();
  for (const c of columns) {
    const a = (c.turn ? WIDE : LONG[c.length]) / 2 + 0.08, b = (c.turn ? LONG[c.length] : WIDE) / 2 + 0.03, r = { c, a, b };
    for (let i = Math.floor(c.x - a); i <= c.x + a; i++) for (let j = Math.floor(c.z - b); j <= c.z + b; j++) {
      const key = i * 4096 + j;
      if (grid.has(key)) grid.get(key).push(r); else grid.set(key, [r]);
    }
  }
  return (x, z) => (grid.get(Math.floor(x) * 4096 + Math.floor(z)) ?? []).filter((r) => Math.abs(x - r.c.x) <= r.a && Math.abs(z - r.c.z) <= r.b);
}

/** One container in all colours. */
function tinted(kit, name) {
  const { geo } = kit.item(name).nodes[0], g = kit.geometry(geo), first = kit.slots.indexOf('box0');
  return Array.from({ length: TINTS }, (_, t) => {
    if (!t) return geo;
    const out = g.clone(), slot = out.attributes.slot.array;
    for (let i = 0; i < slot.length; i += 4) if (slot[i] === first) slot[i] = first + t;
    return add(kit, out, geo);
  });
}
/** Put a new geometry into the kit; `like`: the one it was made from. */
function add(kit, geometry, like) {
  kit.records.push(kit.records[like]);
  kit.geometries[kit.records.length - 1] = geometry;
  return kit.records.length - 1;
}

/** A copy of a geometry without the boxes that become real; null if nothing is left. */
function strip(kit, geo, columns) {
  const g = kit.geometry(geo), p = g.attributes.position.array, normal = g.attributes.normal.array, index = g.index.array, first = kit.slots.indexOf('box0'), at = regions(columns);
  const order = [], from = [], known = new Map();
  // a corner of the copy: a corner of the original, perhaps at another height and in another colour
  const corner = (k, y = null, tint = null) => {
    const key = `${k}/${y}/${tint}`;
    if (!known.has(key)) { known.set(key, from.length); from.push({ k, y, tint }); }
    order.push(known.get(key));
  };
  for (let t = 0; t < index.length; t += 3) {
    const corners = [index[t], index[t + 1], index[t + 2]], ys = corners.map((k) => p[3 * k + 1]), middle = (e) => (p[3 * corners[0] + e] + p[3 * corners[1] + e] + p[3 * corners[2] + e]) / 3;
    const r = at(middle(0), middle(2)).find(({ c, a, b }) => corners.every((k) => Math.abs(p[3 * k] - c.x) <= a && Math.abs(p[3 * k + 2] - c.z) <= b)), top = r && r.c.y;
    if (!r || Math.max(...ys) < top + 0.02) for (const k of corners) corner(k);
    else if (Math.min(...ys) < top - 0.04) for (const k of corners) corner(k, p[3 * k + 1] > top ? top : null);                                // the side of several boxes in one
    else if (r.c.lid !== null && normal[4 * corners[0] + 1] > 120 && Math.min(...ys) > r.c.roof - INSET - 0.01 && spans(corners)) for (const k of corners) corner(k, top - INSET, first + r.c.lid);
  }
  function spans(corners) { return [0, 2].every((e) => { const v = corners.map((k) => p[3 * k + e]); return Math.max(...v) - Math.min(...v) > 2.2; }); }
  if (!order.length) return null;
  const out = new THREE.BufferGeometry();
  for (const [name, { itemSize, normalized, array }] of Object.entries(g.attributes)) {
    const copy = new array.constructor(from.length * itemSize);
    from.forEach(({ k }, i) => { for (let s = 0; s < itemSize; s++) copy[i * itemSize + s] = array[k * itemSize + s]; });
    out.setAttribute(name, new THREE.BufferAttribute(copy, itemSize, normalized));
  }
  from.forEach(({ y, tint }, i) => {
    if (y !== null) out.attributes.position.array[3 * i + 1] = y;
    if (tint !== null) out.attributes.slot.array[4 * i] = tint;
  });
  out.setIndex(new THREE.BufferAttribute(new Uint32Array(order), 1));
  out.computeBoundingBox();
  out.computeBoundingSphere();
  return add(kit, out, geo);
}

/** Swap the modelled boxes of an actor for real ones and return its hold, still empty, or null if it has none. */
export function unpack(actor, deep, options) {
  const { game, model } = actor, load = loadOf(game.kit, actor.spec, deep);
  if (!load) return null;
  for (const [i, bare] of load.bare) {
    const k = model.parts.findIndex((p) => p.node === model.nodes[i]);
    game.kit.batch.deleteInstance(model.parts[k].id);
    if (bare === null) model.parts.splice(k, 1);
    else model.parts[k] = { node: model.nodes[i], geometry: bare, id: game.kit.instance(bare, model.scheme) };
  }
  const hold = new Hold(game, actor, load.columns, options);
  hold.load = load;
  return hold;
}
