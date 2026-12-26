// What the pointer does.  The user interface chooses a tool with game.tools.use(tool); this file does the rest.
//
//   null                                            hand: select, pick up and move, pan on empty ground and big things
//   { kind: 'place', entry, look, turn }            put down a catalogue item; keeps going until put away.  turn: a heading for these only.
//                                                   turned, askew: set by rotate(), so that align.js does not turn it back.
//                                                   Dragging the mouse puts down a row (see align.js), or many of what is scattered
//   { kind: 'land', mode, radius, shape }           mode: raise lower smooth flatten water terrace;  shape: round | box.
//                                                   Only `water` makes water; a pit is dry until it is dug through to some
//   { kind: 'paint', surface, radius, shape }       surface: name from world.js SURFACES
//   { kind: 'line', type, lift }                    type: name from network.js LINES; drag, or click from corner to corner; shift: steps of 15 degrees.
//                                                   lift: metres above the ground (raise() changes it)
//   { kind: 'erase' }                               remove things and lines
//
// For render/lines.js: `brush` (below), `sketch` (the line that would be built now), `knob` (a control point under the hand),
// `marked` (the track that the eraser points at).  For the ui: `grip`, the cursor that says what a press would do.
import * as THREE from 'three';
import { CELL, evened, SEA, FLOOR, SURFACES } from './world.js';
import { LINES, Track } from './network.js';
import { topAt } from './footprint.js';
import { floating, snapToQuay } from './quay.js';
import { beside, byRoad, inRows, pitch } from './align.js';
import { clamp, lerp, smooth, wrap } from './util.js';
import { Actor } from './actor.js';

const LIFT = 2.2;                     // how high the hand holds things, metres
const CLICK = 5;                      // pixels a press may move and still be a click
const BENCH = 5, LEDGE = 9, FACE = 0.38;     // terraces of a quarry: height, metres from one to the next, how much of that is the slope
const HOLD = 250;                     // ms on a thing until it is selected without letting go
const BIG = 0.22;                     // of the window: larger things are not lifted by a drag alone
const BUILDINGS = ['works', 'plant', 'mine'];
const EARTH = SURFACES.indexOf('dirt');

export class Tools {
  constructor(game) {
    this.game = game;
    this.tool = null;
    this.pointer = { x: 0, y: 0, over: false, down: null };
    this.at = null;                   // ground point under the pointer
    this.hand = null;                 // what is being held: { actor, fresh, from, dx, dz, h: heading it is held at, along: heading if it lies along a quay or rails }
    this.turn = 0;                    // heading for the next new thing
    this.paintChoice = {};            // entry id -> scheme used last
    this.lookChoice = null;           // variant for the next things of this kind; null: any
    this.stroke = null;               // points of the line being drawn, [x, z]
    this.trail = null;                // where the pointer went since the button was pressed
    this.sketch = null;               // { line, track, ends: [[x, z, joined], ...], closing } or null
    this.knob = null;                 // { track, index, x, y, z, points: while it is dragged }
    this.marked = null;
    this.grip = null;
    this.row = null;                  // a row being dragged: { x, z, h: where it began, axis: 0 along, 1 across, way, step: metres, k: next to put down, n: under the pointer }
    this.settling = [];               // things on their way down
    this.keys = new Set();
    this.brush = null;                // for the ui / effects: { x, z, radius, shape, kind } or null
  }

  use(tool) {
    this.#letGo(true);
    this.#spend();
    this.stroke = this.trail = this.sketch = this.knob = this.drawn = this.row = null;
    this.tool = tool;
    this.lookChoice = tool?.look ?? null;
    if (tool) this.game.select(null);
    this.game.emit('tool', tool);
    this.#hover();
  }

  // -------------------------------------------------------------- pointer events, in CSS pixels.  button: 0 left, 1 middle, 2 right
  down(x, y, button, mods = {}) {
    const p = this.pointer;
    Object.assign(p, { x, y, over: true, down: { x, y, button, moved: 0, mods, since: performance.now() } });
    if (button || mods.space) return;
    const { tool } = this, at = this.at = this.#point(x, y);
    this.shift = mods.shift; this.alt = mods.alt;
    if (!tool) {
      if (this.game.ui?.watching) return;
      p.down.actor = this.game.pickAt(x, y)?.actor ?? null;
      if (!p.down.actor && this.knob) p.down.knob = true;
    } else if (at && (tool.kind === 'land' || tool.kind === 'paint')) {
      this.game.world.seal();
      p.down.start = at.clone();
      p.down.level = this.game.world.height(at.x, at.z);
      if (tool.shape !== 'box') this.#brush(0.05);
    } else if (at && tool.kind === 'line') this.#linePoint(at);
    else if (tool.kind === 'erase') { this.game.world.seal(); this.#erase(x, y); }
    else if (at && tool.kind === 'place') { p.down.scattered = null; this.row = !mods.touch && this.hand && inRows(tool.entry) ? { ...this.#aim(), k: 0, n: 0 } : null; }
  }

  move(x, y, mods) {
    if (mods) { this.shift = mods.shift; this.alt = mods.alt; }
    const p = this.pointer, dx = x - p.x, dy = y - p.y, d = p.down;
    p.x = x; p.y = y; p.over = true;
    if (d && !d.spent) {
      d.moved = Math.max(d.moved, Math.hypot(x - d.x, y - d.y));
      if (d.button === 2) { this.game.view.goal.azimuth += dx * 0.006; this.game.view.goal.pitch += dy * 0.005; this.game.view.set({}); }
      else if (d.knob) this.#dragKnob();
      else if (d.button === 1 || (!this.tool && !d.actor) || d.mods.space) this.game.view.pan(dx, dy);
      else if (!this.tool && d.actor && !this.hand && d.moved > CLICK) {
        if (this.#lifts(d.actor)) this.#pickUp(d.actor, d);
        else { d.actor = null; this.game.view.pan(x - d.x, y - d.y); }
      }
      else if (this.tool?.kind === 'erase') this.#erase(x, y);
    }
    this.#hover();
  }

  up() {
    const p = this.pointer, d = p.down;
    p.down = null;
    if (!d) return;
    if (d.spent || d.button || d.mods.space) return this.#hover();
    const { tool, game } = this, click = d.moved <= (this.stroke?.length > 1 ? 4 * CLICK : CLICK);      // from corner to corner the hand may slip
    if (!tool) {
      if (this.hand) this.#putDown();
      else if (this.knob?.points) this.#dropKnob();
      else if (click) game.select(d.actor);
      this.#hover();
    } else if (tool.kind === 'place' && this.hand && !d.scattered) { this.#putDown(this.row?.k > 0); this.row = null; }
    else if ((tool.kind === 'land' || tool.kind === 'paint') && tool.shape === 'box' && d.start && this.at) this.#box(d.start, this.at, d.level);
    else if (tool.kind === 'line' && !click) this.finishLine();                      // drawn in one drag
  }

  leave() { this.pointer.over = false; this.#hover(); }
  /** What was begun with this press of the button is over: the rest of the drag does nothing. */
  #spend() { this.row = null; const { down } = this.pointer; if (down && !down.button) Object.assign(down, { spent: true, actor: null, knob: false, start: null }); }
  /** Escape or right click: put away one thing at a time. */
  cancel() {
    if (this.stroke) { if (this.stroke.length > 1) this.finishLine(false, false); else this.stroke = null; }
    else if (this.knob?.points) { this.knob = this.sketch = null; this.#spend(); }
    else if (this.hand && !this.hand.fresh) { this.#letGo(true); this.#spend(); }
    else if (this.tool) this.use(null);
    else this.game.select(null);
  }

  // -------------------------------------------------------------- every frame
  update(dt) {
    const { game, tool, pointer: p } = this, { network } = game;
    if ((tool?.kind === 'land' || tool?.kind === 'paint') && p.down?.button === 0 && tool.shape !== 'box' && p.down.start) this.#brush(dt);
    if (tool?.kind === 'line') this.#draw();
    if (p.down?.actor && !this.hand && performance.now() - p.down.since > HOLD) game.select(p.down.actor);       // held: now it can be lifted
    if (this.hand) this.#carry(dt);
    if (this.knob && !network.tracks.has(this.knob.track.line.id)) { this.knob = this.sketch = null; if (p.down?.knob) this.#spend(); }      // undone under the pointer
    if (this.marked && !network.tracks.has(this.marked.line.id)) this.marked = null;
    for (const s of this.settling) {                                                // drop with a small bounce
      s.v -= 38 * dt; s.actor.hover += s.v * dt;
      if (s.actor.hover <= 0) {
        s.actor.hover = 0;
        if (s.v < -3 && !s.bounced) { s.v *= -0.22; s.bounced = true; } else s.done = true;
      }
      if (!s.actor.model.parts.length) s.done = true; else s.actor.sync();
    }
    this.settling = this.settling.filter((s) => !s.done);
  }

  #hover() {
    const { game, tool, pointer: p } = this;
    this.at = p.over ? this.#point(p.x, p.y) : null;
    this.brush = this.at && (tool?.kind === 'land' || tool?.kind === 'paint') ? { x: this.at.x, z: this.at.z, radius: tool.radius ?? 10, shape: tool.shape ?? 'round', kind: tool.kind, from: p.down?.start } : null;
    if (tool?.kind === 'place') {
      if (this.at && !this.hand) this.#fresh();
      if (!this.at && this.hand?.fresh) this.#letGo(true);
    }
    if (!tool && !p.down) {
      const hit = p.over && !game.ui?.watching ? game.pickAt(p.x, p.y)?.actor : null;
      this.knob = this.at && !hit && !game.ui?.watching ? this.#findKnob() : null;
      this.grip = hit ? (this.#lifts(hit) ? 'grab' : 'pointer') : this.knob?.index >= 0 ? 'grab' : null;
    } else this.grip = !tool && (this.hand || p.down.moved > CLICK) ? 'grabbing' : tool ? null : this.grip;
    this.marked = tool?.kind === 'erase' && p.over && !game.pickAt(p.x, p.y) ? this.#lineAt(p.x, p.y)?.track : null;
  }
  /** What the pointer means: the land for tools that change the land, else bridges too. */
  #point(x, y) { return this.game.groundAt(x, y, true, !['land', 'paint'].includes(this.tool?.kind)); }

  // -------------------------------------------------------------- holding things
  /** Does a drag pick it up?  Not what fills much of the view: there a drag means the view.  First select that with a click, or hold still on it. */
  #lifts(actor) {
    const { x, y, z } = actor.model.size, { width, height, now } = this.game.view;
    return actor === this.game.selected || Math.hypot(x, y, z) / now.mpp < BIG * Math.min(width, height);
  }
  /** A new thing of the chosen kind in the hand.  It is not in the world yet. */
  #fresh() {
    const { entry } = this.tool, paint = this.paintChoice[entry.id] ?? entry.paints?.[0];
    const h = wild(entry) ? Math.random() * 6.28 : this.tool.turn ?? this.turn;
    const obj = { id: -1, cat: entry.id, x: this.at.x, z: this.at.z, h, ...(paint && { paint }),
      ...(entry.variants?.length > 0 && { variant: this.lookChoice ?? Math.floor(Math.random() * (entry.variants.length + 1)) }) };
    const actor = new Actor(this.game, obj);
    actor.held = true;
    actor.brain?.dispose?.();
    actor.brain = null;
    this.hand = { actor, fresh: true, dx: 0, dz: 0, h };
    actor.hover = LIFT;
    this.#carry(1);
  }

  #pickUp(actor, d) {
    const { game } = this, at = game.groundAt(d.x, d.y);
    this.hand = { actor, fresh: false, from: { x: actor.x, y: actor.y, z: actor.z, h: actor.h }, dx: at ? actor.x - at.x : 0, dz: at ? actor.z - at.z : 0, h: actor.h, above: this.resting(actor) };
    actor.held = true;
    if (!actor.drives) game.emit('statics');
    game.select(actor);
    game.emit('pick', actor);
  }

  /** Where the thing in the hand should stand for a pointer position: snapped to roads, rails and quay edges when close, unless Alt is down. */
  snap(entry, x, z, h) {
    const { network } = this.game;
    if (this.alt) return { x, z, h };
    if (entry.on === 'rail') {
      const q = network.nearest(x, z, 'rail', 12);
      if (q) { const p = q.track.at(q.s); return { x: p.x, z: p.z, h: Math.cos(wrap(p.h - h)) >= 0 ? p.h : wrap(p.h + Math.PI), either: true }; }
    } else if (entry.brain === 'road' || entry.group === 'road') {
      const q = network.nearest(x, z, 'road', 5);
      if (q) {
        const p = q.track.at(q.s), side = Math.sign((x - p.x) * -Math.sin(p.h) + (z - p.z) * -Math.cos(p.h)) || 1;      // left of the line?
        const with_ = (side > 0) === this.game.settings.driveLeft, o = side * q.track.type.width / 4;
        return { x: p.x - Math.sin(p.h) * o, z: p.z - Math.cos(p.h) * o, h: with_ ? p.h : wrap(p.h + Math.PI) };
      }
    }
    return snapToQuay(this.game, entry, x, z, h) ?? { x, z, h };
  }
  /** The same for what is in the hand, and also in line with its neighbours. */
  #settleFor(actor, x, z, h) {
    const { entry } = actor, { game } = this, to = this.snap(entry, x, z, h);
    if (this.alt || to.x !== x || to.z !== z) return to;
    const { tool, hand } = this, own = tool ?? hand, line = own?.askew ? null : byRoad(game, actor, x, z, h, !!tool && !tool.turned);
    if (line?.either || own?.askew) return line ?? to;
    return beside(game, actor, x, z, line?.h ?? h, clamp(16 * game.view.now.mpp, 1.2, 6)) ?? line ?? to;
  }

  /** Where the thing in the hand belongs for this pointer position.  What is seen of it lags behind. */
  #aim() {
    const { hand, at, game, row } = this, half = game.world.size / 2, on = hand.fresh ? this.#onTop(hand.actor) : null;
    const want = row?.way ? this.#place(row, row.k) : this.#settleFor(hand.actor, on?.x ?? at.x + hand.dx, on?.z ?? at.z + hand.dz, hand.h);
    hand.along = want.either ? want.h : null;
    hand.square = want.square ? want.h : null;
    want.x = clamp(want.x, -half, half);
    want.z = clamp(want.z, -half, half);
    return want;
  }

  /** Loads that are pointed at: what is held goes on top, or in front of the side that is seen. */
  #onTop({ entry, footprint: _, model: { item } }) {
    if (entry.group !== 'cargo' || entry.id.includes('pile') || this.alt) return null;
    const { game, pointer: p } = this, hit = game.pickAt(p.x, p.y);
    if (hit?.actor.entry.group !== 'cargo') return null;
    const { ray } = game.view.ray(p.x, p.y, raycaster), at = ray.at(hit.distance, seen), { actor: o } = hit;
    if (at.y > o.y + topAt(o.footprint, o.x, o.z, o.h, at.x, at.z) - 0.4) return { x: at.x, z: at.z };
    const l = Math.hypot(ray.direction.x, ray.direction.z) || 1, away = Math.min(item.max[0] - item.min[0], item.max[2] - item.min[2]) / 2;
    return { x: at.x - ray.direction.x / l * away, z: at.z - ray.direction.z / l * away };
  }
  /** The place number k of a row. */
  #place({ x, z, h, axis, way, step, square }, k) {
    const a = axis ? h - Math.PI / 2 : h, d = k * step * way;
    return { x: x + Math.cos(a) * d, z: z - Math.sin(a) * d, h, square };
  }
  /** A row grows towards the pointer; what is in the hand is its end. */
  #extend(actor) {
    const { row, at, game: { world } } = this;
    if (!row.way) {
      const dx = at.x - row.x, dz = at.z - row.z, c = Math.cos(row.h), s = Math.sin(row.h), off = [c * dx - s * dz, s * dx + c * dz], steps = pitch(this.game.kit, actor.entry);
      const axis = Math.abs(off[1]) > Math.abs(off[0]) ? 1 : 0;
      if (Math.abs(off[axis]) < 0.6 * steps[axis]) return;
      Object.assign(row, { axis, way: Math.sign(off[axis]), step: steps[axis] });
      world.seal();
    }
    const a = row.axis ? row.h - Math.PI / 2 : row.h, d = ((at.x - row.x) * Math.cos(a) - (at.z - row.z) * Math.sin(a)) * row.way, wet = world.wet(row.x, row.z);
    for (const n = Math.floor(d / row.step + 0.4); row.n < n; row.n++) {
      const next = this.#place(row, row.n + 1);
      if (!world.inside(next.x, next.z, row.step / 2) || world.wet(next.x, next.z) !== wet) break;
    }
    if (row.k < row.n) this.#putDown(true);
  }

  #carry(dt) {
    const { hand, at, game } = this, { actor } = hand;
    if (!at) return;
    const { entry } = actor, want = this.#aim();
    if (this.row && hand.fresh && this.pointer.down?.moved > CLICK) { this.#extend(actor); if (this.hand !== hand) return; }
    const k = 1 - Math.exp(-22 * dt), ox = actor.x;
    // lag behind the pointer a little and sway
    actor.x += (want.x - actor.x) * k; actor.z += (want.z - actor.z) * k;
    actor.h = wrap(actor.h + wrap(want.h - actor.h) * (1 - Math.exp(-14 * dt)));
    actor.hover += (LIFT - actor.hover) * (1 - Math.exp(-14 * dt));
    const y = this.standOn(actor, want.x, want.z);
    actor.y += (y - actor.y) * k;
    actor.pitch = actor.roll = 0;
    actor.sync();
    // dragging with a scatter tool paints many
    const d = this.pointer.down, scatter = entry.scatter;
    if (hand.fresh && scatter && d?.button === 0 && d.moved > CLICK) {
      if (!d.scattered) { game.world.seal(); d.scattered = []; }
      if (!this.#ashore(actor, want.x, want.z) && d.scattered.every(([a, b]) => Math.hypot(a - want.x, b - want.z) > scatter)) {
        d.scattered.push([want.x, want.z]);
        this.#putDown(true);
      }
    }
  }

  /** Height something would stand at: on the ground, the water, or on top of what is already there. */
  standOn(actor, x, z, most = Infinity) {
    const { game } = this, { entry } = actor;
    if (entry.on === 'water') return floating(game, entry, x, z);
    let y = game.ground(x, z);
    if (entry.on !== 'any') y = Math.max(y, game.world.waterAt(x, z));
    if (entry.group === 'cargo' || entry.stacks) {
      for (const other of game.actors.values()) {
        if (other === actor || other.moves || other.brain?.roams || other.held || plant(other.entry) || Math.abs(other.x - x) > 200) continue;
        const t = other.brain?.topAt?.(x, z) ?? topAt(other.footprint, other.x, other.z, other.h, x, z);
        if (other.y + t <= most) y = Math.max(y, other.y + t);
      }
    }
    return y;
  }
  /** What was put on top of a thing. */
  resting(actor) {
    return [...this.game.actors.values()].filter((o) => {
      if (o.obj.y === undefined || o === actor || o.held || Math.hypot(o.x - actor.x, o.z - actor.z) > 200) return false;
      const t = actor.brain?.topAt?.(o.x, o.z) ?? topAt(actor.footprint, actor.x, actor.z, actor.h, o.x, o.z);
      return Math.abs(actor.y + t - o.y) < 0.4;
    });
  }
  /** Their support has gone: down to the next thing below, and what is on them too.  Inside edit(). */
  #drop(list) {
    for (const o of list) {
      const y = this.standOn(o, o.x, o.z, o.y + 0.4), fall = o.y - y;
      if (fall < 0.01) continue;
      const above = this.resting(o), on = y > this.game.ground(o.x, o.z) + 0.2;
      this.game.world.change(o.obj.id, { y: on ? y : undefined });
      this.#settle(o, fall);
      this.#drop(above);
    }
  }
  /** Where something for the land goes that was let go over water: buildings stay and get an island (#level), the rest goes to the nearest shore. */
  #ashore(actor, x, z) {
    const { game } = this, { entry } = actor;
    if (entry.on === 'water' || entry.on === 'any' || !game.world.wet(x, z) || this.standOn(actor, x, z) > game.world.waterAt(x, z) + 0.2) return null;
    if (BUILDINGS.includes(entry.group)) return null;
    const { size } = actor.model;
    return game.nav.nearestFree(x, z, Math.min(9, Math.hypot(size.x, size.z) / 2), 160);
  }

  #putDown(scattering = false) {
    const { game, hand } = this, { world } = game, { actor } = hand, { entry } = actor;
    if (this.at) { const { x, z, h } = this.#aim(); Object.assign(actor, { x, z, h }); }      // exactly there, also right after a turn or a quick move
    if (this.row) this.row.k++;
    const shore = this.#ashore(actor, actor.x, actor.z);
    if (shore) { ({ x: actor.x, z: actor.z, h: actor.h } = this.snap(entry, ...shore, actor.h)); if (!scattering) game.emit('message', 'Put ashore'); }
    const { x, z, h } = actor, building = (BUILDINGS.includes(entry.group) || entry.group === 'cargo') && entry.on !== 'water', island = BUILDINGS.includes(entry.group) && world.wet(x, z), y = this.standOn(actor, x, z), stacked = !island && y > game.ground(x, z) + 0.2 && entry.on !== 'water';
    const place = { x, z, h, y: stacked ? y : undefined, ...(hand.paint && { paint: hand.paint }) };
    if (hand.fresh) {
      const { cat, paint, variant } = actor.obj, obj = { cat, ...(paint && { paint }), ...(variant && { variant }), x, z, h, ...(stacked && { y }) };
      this.hand = null;
      actor.dispose();
      const made = world.edit(`Place ${entry.name.toLowerCase()}`, () => { this.#level(entry, x, z, h, actor); if (building) this.#clear((o) => topAt(actor.footprint, x, z, h, o.x, o.z) > -Infinity); return world.add(obj); }, scattering);
      const fresh = game.actors.get(made.id);
      this.#settle(fresh);
      game.emit('place', fresh);
      this.#hover();
    } else {
      this.hand = null;
      actor.held = false;
      world.edit(`Move ${entry.name.toLowerCase()}`, () => { this.#level(entry, x, z, h, actor); if (building) this.#clear((o) => topAt(actor.footprint, x, z, h, o.x, o.z) > -Infinity); world.change(actor.obj.id, place); this.#drop(hand.above); });
      actor.moveTo(x, z, h);
      this.#settle(actor);
      if (!actor.drives) game.emit('statics');
      game.emit('drop', actor);
    }
  }
  #settle(actor, height = LIFT) { actor.hover = height; actor.sync(); this.settling = this.settling.filter((s) => s.actor !== actor).concat({ actor, v: 0 }); }

  /** Trees and plants make room for what is built.  gone(actor): is it in the way?  Inside edit(), so that undo brings them back. */
  #clear(gone) {
    const { game } = this;
    for (const o of [...game.actors.values()]) if (plant(o.entry) && !o.held && gone(o)) game.world.remove(o.obj.id);
  }
  /** Buildings level the ground they stand on; in water they make some. */
  #level(entry, x, z, h, actor) {
    if (!BUILDINGS.includes(entry.group) || entry.on !== 'land' && entry.on) return;
    const { min, max } = actor.model.item, { world } = this.game, c = Math.cos(h), s = Math.sin(h);
    const wet = world.wet(x, z);
    if (!wet && max[0] - min[0] < 5 && max[2] - min[2] < 5) return;
    const y = wet ? SEA + 2 : this.game.ground(x, z), r = Math.hypot(Math.max(-min[0], max[0]), Math.max(-min[2], max[2])) + 16;
    world.sculpt(x - r, z - r, x + r, z + r, (px, pz, height) => {
      const u = c * (px - x) - s * (pz - z), v = s * (px - x) + c * (pz - z);
      const d = Math.hypot(Math.max(min[0] - u, 0, u - max[0]), Math.max(min[2] - v, 0, v - max[2]));
      if (wet) return Math.max(height, lerp(y, -12, smooth(2, 15, d)));
      return height < world.waterAt(px, pz) + 0.4 && d > 0 ? height : lerp(y, height, smooth(1.5, 7, d));
    });
  }

  #letGo(undo) {
    const { hand, game } = this;
    this.hand = null;
    if (!hand) return;
    const { actor } = hand;
    if (hand.fresh) return actor.dispose();
    actor.held = false;
    actor.hover = 0;
    if (undo) actor.moveTo(hand.from.x, hand.from.z, hand.from.h, hand.from.y);
    if (hand.paint) actor.model.paint(actor.obj.paint);
    if (!actor.drives) game.emit('statics');
  }

  // -------------------------------------------------------------- commands from keys and buttons
  /** Turn what is in the hand, or the selection, to the next multiple of an angle. */
  rotate(angle) {
    const { hand, tool } = this, fine = Math.abs(angle) < 0.7;
    Object.assign(tool ?? hand ?? {}, { askew: fine, turned: true });               // a little: not square with the road any more
    if (hand && hand.square != null && !fine) { angle = Math.sign(angle) * Math.PI / 2; hand.h = hand.square; }
    const step = Math.abs(angle), next = (h) => wrap((angle > 0 ? Math.floor(h / step + 1.01) : Math.ceil(h / step - 1.01)) * step);
    if (hand && hand.square != null && !fine) {                                     // in line with something: a quarter turn
      hand.h = wrap(hand.h + angle);
      if (hand.fresh) { if (tool.turn === undefined) this.turn = hand.h; else tool.turn = hand.h; }
    } else if (hand && hand.along != null) {                                               // on rails or at a quay: the other way round
      hand.h = wrap(hand.along + Math.PI);
      if (hand.fresh) tool.turn = hand.h;
    } else if (hand) {
      hand.h = next(hand.h);
      if (hand.fresh && !wild(hand.actor.entry)) { if (tool.turn === undefined) this.turn = hand.h; else tool.turn = hand.h; }
    } else if (tool) { if (tool.turn === undefined) this.turn = next(this.turn); else tool.turn = next(tool.turn); }
    const a = this.game.selected;
    if (hand || tool || !a) return;
    const h = a.brain?.train ? wrap(a.h + Math.PI) : next(a.h);
    this.game.world.edit('Turn', () => this.game.world.change(a.obj.id, { x: a.x, z: a.z, h }), true);
    this.game.emit('drop', a);
  }
  recolor(scheme) {
    const { hand, game } = this;
    if (hand) {
      hand.actor.model.paint(scheme);
      if (hand.fresh) this.paintChoice[hand.actor.entry.id] = hand.actor.obj.paint = scheme; else hand.paint = scheme;       // the document changes when it is put down
      return;
    }
    const a = game.selected;
    if (!a) return;
    this.paintChoice[a.entry.id] = scheme;
    game.world.edit('Paint', () => game.world.change(a.obj.id, { paint: scheme }));
    a.model.paint(scheme, true);
    game.emit('paint', a);
  }
  /** Leave a machine standing where it is now, or let it go again. */
  park(a = this.game.selected) {
    if (!a || this.hand || !canPark(a.entry)) return;
    const { world } = this.game;
    world.edit(a.parked ? 'Drive off' : 'Park', () => world.change(a.obj.id, { x: a.x, z: a.z, h: a.h, parked: a.parked ? undefined : true }));
    this.game.emit('drop', this.game.actors.get(a.obj.id));
  }
  /** The next variant of what is in the hand or selected. */
  look() {
    const { hand, game } = this, actor = hand?.actor ?? game.selected, entry = actor?.entry ?? this.tool?.entry;
    if (!entry?.variants?.length) return;
    const next = ((actor?.obj.variant ?? this.lookChoice ?? 0) + 1) % (entry.variants.length + 1);
    if (this.tool) {
      this.lookChoice = next;
      if (hand) { this.#letGo(true); this.#hover(); }
    } else if (!hand) game.world.edit('Change look', () => game.world.change(actor.obj.id, { variant: next || undefined }));
  }
  remove(actor = this.game.selected) {
    if (!actor) return;
    const { game } = this;
    if (this.hand?.actor === actor) this.#letGo(true);
    game.emit('delete', actor);
    const sweep = this.tool?.kind === 'erase';                                      // one sweep is one undo step
    game.world.edit(`Remove ${sweep ? 'things' : actor.entry.name.toLowerCase()}`, () => { const above = this.resting(actor); game.world.remove(actor.obj.id); this.#drop(above); }, sweep);
  }
  /** Take a copy of a thing into the hand. */
  copy(actor = this.game.selected) {
    if (!actor) return;
    this.paintChoice[actor.entry.id] = actor.obj.paint;
    this.use({ kind: 'place', entry: actor.entry, look: actor.obj.variant ?? 0, ...(!actor.drives && { turn: actor.h, turned: true }) });
  }

  // -------------------------------------------------------------- land
  #brush(dt) {
    const { tool, at, game: { world }, pointer: { down } } = this, { mode } = tool, r = tool.radius ?? 10;
    if (!at) return;
    const x0 = at.x - r, z0 = at.z - r, x1 = at.x + r, z1 = at.z + r;
    if (tool.kind === 'paint') {
      const k = SURFACES.indexOf(tool.surface);
      world.edit('Paint ground', () => world.paint(x0, z0, x1, z1, (x, z, s) => (Math.hypot(x - at.x, z - at.z) < r ? k : s)), true);
    } else {
      const weight = (x, z) => smooth(r, r * 0.35, Math.hypot(x - at.x, z - at.z));
      if (mode === 'terrace') return this.#terrace(dt, at, r);
      const average = mode === 'smooth' ? this.#average(at.x, at.z, r) : 0;
      world.edit('Shape land', () => world.sculpt(x0, z0, x1, z1, (x, z, h) => {
        const w = weight(x, z);
        if (w <= 0) return h;
        if (mode === 'raise') return h + 9 * dt * w;
        if (mode === 'lower') return h - 9 * dt * w;
        if (mode === 'smooth') return lerp(h, average(x, z), Math.min(1, 7 * dt) * w);
        if (mode === 'flatten') return lerp(h, down.level, Math.min(1, 10 * dt * w));
        if (mode === 'water') {                                                         // a bowl with a bank that slopes, for a smooth shore
          const d = Math.hypot(x - at.x, z - at.z);
          return Math.min(h, Math.max(lerp(-9, SEA - 0.6, smooth(0.3, 0.9, d / r)), SEA + 2 + 1.5 * (d - r)));
        }
        return h;
      }, mode === 'water' ? (x, z) => Math.hypot(x - at.x, z - at.z) < 0.92 * r : null), true);
    }
    this.game.emit('land', tool.kind === 'paint' ? tool.surface : mode, at.x, at.z);
  }
  #average(cx, cz, r) {
    const { world } = this.game, m = world.n + 1, H = world.heights.slice(), i = (v) => Math.round((v + world.size / 2) / CELL);
    return (x, z) => { let s = 0, n = 0; for (let b = -1; b <= 1; b++) for (let a = -1; a <= 1; a++) { const u = i(x) + a, v = i(z) + b; if (u >= 0 && v >= 0 && u < m && v < m) { s += H[v * m + u]; n++; } } return s / n; };
  }
  /** An open cut: the brush is the floor of the pit, and round it benches rise to the land.  It goes down to the next bench and waits
   *  there: hold still to dig another, move on to make this one longer. */
  #terrace(dt, at, r) {
    const { down } = this.pointer;
    down.pit ??= { floor: down.level, bench: BENCH * Math.ceil(down.level / BENCH - 1.2), rest: 0, x: at.x, z: at.z };
    const { pit } = down;
    if (pit.floor > pit.bench) { pit.floor = Math.max(pit.bench, pit.floor - 9 * dt); pit.rest = 0; }
    else if ((pit.rest += dt) > 0.45 && pit.bench > FLOOR) pit.bench -= BENCH;
    if (Math.hypot(at.x - pit.x, at.z - pit.z) > 1.5) { pit.x = at.x; pit.z = at.z; pit.rest = 0; }
    this.#cut(pit.floor, (x, z) => Math.hypot(x - at.x, z - at.z) - r, at.x - r, at.z - r, at.x + r, at.z + r, true);
    this.game.emit('land', 'terrace', at.x, at.z);
  }
  /** Take away what is above a pit: level inside, where away(x, z) < 0, then a step of BENCH metres every LEDGE metres.  x0 .. z1: the floor. */
  #cut(floor, away, x0, z0, x1, z1, merge = false) {
    const { world } = this.game, reach = LEDGE * Math.ceil((world.heights.reduce((a, b) => Math.max(a, b)) - floor) / BENCH);
    const pit = (x, z) => {
      const d = away(x, z);
      if (d <= 0) return floor;
      const up = floor / BENCH + d / LEDGE, k = Math.floor(up + 1e-6);
      return clamp(BENCH * (k + clamp((up - k) / FACE, 0, 1)), floor, floor + d * BENCH / LEDGE / FACE);
    }, even = evened(pit);
    const area = [x0 - reach, z0 - reach, x1 + reach, z1 + reach];
    world.edit('Shape land', () => {
      world.paint(...area, (x, z, s) => (s < 2 && pit(x, z) < world.height(x, z) - 0.02 ? EARTH : s));      // no lawn in a quarry
      world.sculpt(...area, (x, z, h) => (pit(x, z) > h + BENCH ? h : Math.min(h, even(x, z))));
      this.#clear((o) => o.x > area[0] && o.z > area[1] && o.x < area[2] && o.z < area[3] && o.obj.y === undefined && world.height(o.x, o.z) < o.y - 0.4);
    }, merge);
  }
  #box(a, b, level) {
    const { tool, game: { world } } = this, x0 = Math.min(a.x, b.x), x1 = Math.max(a.x, b.x), z0 = Math.min(a.z, b.z), z1 = Math.max(a.z, b.z);
    if (x1 - x0 < CELL || z1 - z0 < CELL) return;
    if (tool.kind === 'paint') {
      const k = SURFACES.indexOf(tool.surface);
      world.edit('Paint ground', () => world.paint(x0, z0, x1, z1, (x, z, s) => (x > x0 && x < x1 && z > z0 && z < z1 ? k : s)));
    } else if (tool.mode === 'terrace') {                                             // the rectangle is the rim; benches lead down to a floor
      const steps = clamp(Math.floor(Math.min(x1 - x0, z1 - z0) * 0.32 / LEDGE), 1, 8), top = Math.ceil(level / BENCH - 0.2), floor = Math.max(FLOOR, BENCH * (top - steps)), e = LEDGE * (top - floor / BENCH);
      const [u0, v0, u1, v1] = [x0 + e, z0 + e, x1 - e, z1 - e];
      this.#cut(floor, (x, z) => Math.hypot(Math.max(u0 - x, 0, x - u1), Math.max(v0 - z, 0, z - v1)), u0, v0, u1, v1);
    } else {
      const water = tool.mode === 'water', to = { raise: level + 5, lower: level - 5, water: -10, flatten: level, smooth: level }[tool.mode];
      world.edit('Shape land', () => world.sculpt(x0, z0, x1, z1, water ? (x, z, h) => Math.min(h, to) : () => to, water ? () => true : null));
    }
    this.game.emit('land', tool.kind === 'paint' ? tool.surface : tool.mode, (x0 + x1) / 2, (z0 + z1) / 2);
  }

  // -------------------------------------------------------------- lines
  #linePoint(at) {
    const { stroke } = this, p = this.snapLine(at.x, at.z), last = stroke?.at(-1);
    if (!stroke) this.stroke = [p];
    else if (this.sketch?.closing) return this.finishLine();
    else if (Math.hypot(last[0] - p[0], last[1] - p[1]) < 4) return this.finishLine();             // second click on the last point
    else stroke.push(p);
    this.trail = [];
  }

  /** Take back the last point of the line being drawn. */
  unpoint() {
    this.stroke.pop();
    if (!this.stroke.length) this.stroke = null;
    this.trail = null;
  }

  /** Every frame with a line tool: collect the drag, and work out what would be built. */
  #draw() {
    const { at, pointer: p, trail, tool } = this, dragging = p.down?.button === 0 && p.down.moved > CLICK;
    if (dragging && at && this.stroke && trail && !this.shift) {
      const last = trail.at(-1) ?? this.stroke.at(-1);
      if (Math.hypot(at.x - last[0], at.z - last[1]) > 2.5) trail.push([at.x, at.z]);
    } else if (dragging && this.shift && trail) trail.length = Math.min(trail.length, 1);
    if (!p.down && this.trail?.length) this.trail = [];
    const state = [tool.type, tool.lift, this.stroke?.length, trail?.length, at?.x.toFixed(1), at?.z.toFixed(1), this.shift, this.game.network.version].join();
    if (state === this.drawn) return;
    this.drawn = state;
    this.sketch = this.#sketch();
  }

  /** The line through the clicked points, the drag and (if `live`) the pointer. */
  #sketch(live = true, closing = false) {
    const { stroke, trail, tool, at, game: { network } } = this, to = live && at && this.pointer.over ? this.snapLine(at.x, at.z) : null;
    if (!stroke) return to && { ends: [to] };
    const drag = trail?.length > 1, first = stroke[0], last = stroke.at(-1);
    let points = stroke.slice();
    if (drag) points.push(...simplify([last, ...trail, ...(to ? [to] : [])], tool.type === 'rail' ? 2.5 : LINES[tool.type].group === 'way' ? 1.6 : 0.8).slice(1));
    else if (to && Math.hypot(last[0] - to[0], last[1] - to[1]) > 4) points.push(to);
    if (points.length < 2) return { ends: [first] };
    const straight = !drag || stroke.length > 1;                                    // clicked from corner to corner; drawn in one go: as it was drawn
    if (LINES[tool.type].network === 'road' && points.length > 2 && !points.at(-1)[2]) {      // back onto itself
      const own = new Track({ type: tool.type, points, straight }), e = points.at(-1), { s, d } = own.nearest(e[0], e[1], own.length), p = own.at(s);
      if (d < LINES[tool.type].turn + 2 && s > 20) points[points.length - 1] = [p.x, p.z, true];
    }
    const end = points.at(-1), length = points.reduce((sum, q, i) => sum + (i && Math.hypot(q[0] - points[i - 1][0], q[1] - points[i - 1][1])), 0);
    if (live && points.length > 3 && length > 45 && Math.hypot(end[0] - first[0], end[1] - first[1]) < Math.max(9, 14 * this.game.view.now.mpp)) { points.pop(); closing = true; }
    const line = network.plan(tool.type, points, closing, tool.lift, null, straight);
    return { line, track: network.dress(new Track(line)), ends: closing ? [[...first.slice(0, 2), true]] : [first, end], closing };
  }

  /** Ends snap onto existing lines of the same network, or ends of the same kind.  [x, z, snapped]. */
  snapLine(x, z) {
    const { tool: { type }, game: { network, view } } = this, { network: kind, width } = LINES[type], reach = Math.max(clamp(12 * view.now.mpp, 3, 9), LINES[type].turn ?? 0), last = this.stroke?.at(-1);
    if (kind === 'road') for (const { x: ex, z: ez, reach: round, edges } of network.graphs.road.nodes) {
      if (edges.length === 1 && Math.hypot(ex - x, ez - z) < round * 1.2 + 2 && !(last && Math.hypot(ex - last[0], ez - last[1]) < 5)) return [ex, ez, true];      // carry on from a turning circle
    }
    const q = kind !== 'none' && network.nearest(x, z, kind, Math.max(reach, width * 0.6));
    if (q) {
      const t = q.track, near = Math.max(9, t.type.width * 0.7), s = q.s < near && !t.closed ? 0 : t.length - q.s < near && !t.closed ? t.length : q.s, p = t.at(s);
      if (last && kind === 'road' && s === q.s && !this.alt) {                          // square onto the road, if that is about where the pointer is
        const f = t.nearest(last[0], last[1]);
        if (t.apart(f.s, s) < reach && f.d > 8) { const e = t.at(f.s); return [e.x, e.z, true]; }
      }
      return [p.x, p.z, true];
    }
    if (kind === 'none') for (const t of network.tracks.values()) {
      if (t.line.type !== type || t.closed) continue;
      for (const s of [0, t.length]) { const p = t.at(s); if (Math.hypot(p.x - x, p.z - z) < reach) return [p.x, p.z, true]; }
    }
    if (type === 'conveyor' && last) {                                               // to the top of a silo or a building
      const hit = this.game.pickAt(this.pointer.x, this.pointer.y)?.actor;
      if (hit && !hit.drives && hit.model.size.y > 4) return [hit.x, hit.z, true];
    }
    if (this.shift && last) {                                                        // straight, in steps of 15 degrees
      const a = Math.round(Math.atan2(z - last[1], x - last[0]) / (Math.PI / 12)) * Math.PI / 12, d = (x - last[0]) * Math.cos(a) + (z - last[1]) * Math.sin(a);
      return [last[0] + Math.cos(a) * d, last[1] + Math.sin(a) * d];
    }
    return last && !this.alt && !(this.trail?.length > 1) ? this.#straighten(x, z) : [x, z];
  }
  /** From corner to corner: a leg that is nearly in line or square with the one before, with the road it starts from or with the map becomes so,
   *  and it stops where the next leg can go straight back to the beginning. */
  #straighten(x, z) {
    const { stroke, game: { network, view } } = this, last = stroke.at(-1), before = stroke.at(-2), dx = x - last[0], dz = z - last[1], length = Math.hypot(dx, dz);
    if (length < 8) return [x, z];
    const { network: kind } = LINES[this.tool.type], from = !before && last[2] && kind !== 'none' ? network.nearest(last[0], last[1], kind, 3) : null;
    const bases = [0, Math.PI / 4];
    if (before) bases.unshift(Math.atan2(last[1] - before[1], last[0] - before[0]));
    if (from) bases.unshift(-from.track.at(from.s).h);
    let best = null, least = Math.min(14 * view.now.mpp, length * 0.09);
    for (const base of bases) for (let k = 0; k < 4; k++) {
      const a = base + k * Math.PI / 2, c = Math.cos(a), s = Math.sin(a), off = Math.abs(dz * c - dx * s);
      if (dx * c + dz * s > 0 && off < least) { least = off; best = [c, s, dx * c + dz * s]; }
    }
    if (!best) return [x, z];
    let [c, s, d] = best;
    if (before) { const e = (stroke[0][0] - last[0]) * c + (stroke[0][1] - last[1]) * s; if (e > 4 && Math.abs(e - d) < 14 * view.now.mpp) d = e; }
    return [last[0] + c * d, last[1] + s * d];
  }
  /** Build what has been drawn.  `live`: up to where the pointer is. */
  finishLine(closed = false, live = true) {
    if (!this.stroke) return;
    const plan = this.#sketch(live, closed)?.line;
    if (!plan) return;
    this.stroke = this.trail = this.sketch = this.drawn = null;
    return this.#lay(plan);
  }
  /** Lay a line through points [[x, z], ...] and shape the ground to it. */
  build(type, points, closed = false, lift = 0) { return this.#lay(this.game.network.plan(type, points, closed, lift)); }

  #lay(line, before = null) {
    const { world, network } = this.game, name = LINES[line.type].name.toLowerCase();
    const made = world.edit(`${before ? 'Move' : 'Build'} ${name}`, () => {
      if (before) world.removeLine(before.id);
      const l = world.addLine(before ? { ...line, id: before.id } : line);
      network.lay(l);
      const t = network.tracks.get(l.id), half = t.type.width / 2 + 1.2;
      if (t.type.group === 'way') this.#clear((o) => {
        if (!t.around(o.x, o.z, half)) return false;
        const { s, d } = t.nearest(o.x, o.z);
        return d < half && t.at(s).y < o.y + o.model.size.y && t.at(s).y > o.y - 6;
      });
      return l;
    });
    this.game.emit('land', line.type, ...line.points.at(-1));
    return made;
  }
  /** Higher or lower: the line being drawn. */
  raise(metres) {
    const { tool } = this;
    if (tool?.kind !== 'line' || LINES[tool.type].follow !== undefined || tool.type === 'jetty') return;
    tool.lift = clamp((tool.lift ?? 0) + metres, -6, 24);
    this.game.emit('message', tool.lift ? `${tool.lift > 0 ? 'Raised' : 'Lowered'} ${Math.abs(tool.lift)} m` : 'On the ground');
  }

  /** The line under a CSS pixel: { track, s } or null. */
  #lineAt(x, y) { return this.game.network.pick(this.game.view.ray(x, y, raycaster).ray, Math.max(0.8, 6 * this.game.view.now.mpp)); }
  #erase(x, y) {
    const { game } = this, hit = game.pickAt(x, y);
    if (hit) return this.remove(hit.actor);
    if (!this.pointer.down || this.pointer.down.erased) return;
    const q = this.#lineAt(x, y);
    if (!q) return;
    this.pointer.down.erased = true;                                                 // one line per click: they are big
    const { x: px, z: pz } = q.track.at(q.s);
    game.world.edit(`Remove ${q.track.type.name.toLowerCase()}`, () => game.world.removeLine(q.track.line.id));
    this.marked = null;
    game.emit('land', 'erase', px, pz);
  }

  // -------------------------------------------------------------- moving a control point of a line with the hand
  #findKnob() {
    const { game, pointer: p } = this, q = this.#lineAt(p.x, p.y), reach = 13;
    if (!q) return null;
    let best = null, least = reach;
    q.track.line.points.forEach((_, index) => {
      const [x, z, y] = q.track.spot(index);
      const at = seen.set(x, y, z).project(game.view.camera), d = Math.hypot((at.x + 1) / 2 * game.view.width - p.x, (1 - at.y) / 2 * game.view.height - p.y);
      if (d < least) { least = d; best = { index, x, y, z }; }
    });
    return { track: q.track, index: -1, ...best };
  }
  #dragKnob() {
    const { knob, at, game: { network } } = this;
    if (!at || !knob || knob.index < 0) return void (this.pointer.down.knob = false);
    const { line, type } = knob.track, points = line.points.map(([x, z]) => [x, z]), end = !line.closed && (knob.index === 0 || knob.index === points.length - 1);
    const q = end && type.network !== 'none' && network.nearest(at.x, at.z, type.network, 9, line.id), p = q ? q.track.at(q.s) : { x: at.x + points[knob.index][0] - knob.x, z: at.z + points[knob.index][1] - knob.z };      // the corner itself is a little outside
    points[knob.index] = [p.x, p.z];
    knob.points = points;
    const plan = network.plan(line.type, points, line.closed, line.lift, line.id, line.straight);
    this.sketch = { line: plan, track: network.dress(new Track(plan)), ends: [[q ? p.x : at.x, q ? p.z : at.z, !!q]] };
  }
  #dropKnob() {
    const { knob, sketch } = this;
    this.knob = this.sketch = null;
    if (this.game.world.lines.get(knob.track.line.id) === knob.track.line) this.#lay(sketch.line, knob.track.line);
  }
}
/** Makes room for other things. */
const plant = (entry) => entry.group === 'nature' && entry.id !== 'log-pile';
/** Any way round will do. */
const wild = (entry) => entry.scatter && entry.group === 'nature';
/** Things that drive about on land. */
export const canPark = (entry) => !!entry.speed && entry.on !== 'water' && entry.on !== 'rail' && !['gantry', 'static', 'walker'].includes(entry.brain);
const raycaster = new THREE.Raycaster(), seen = new THREE.Vector3();

/** A hand-drawn trail made smooth, with only as many points as it needs (Douglas-Peucker). */
function simplify(points, tolerance) {
  for (let pass = 0; pass < 3; pass++) points = points.map((p, i) => (i && i < points.length - 1 ? [0, 1].map((k) => (points[i - 1][k] + 2 * p[k] + points[i + 1][k]) / 4) : p));
  const keep = (a, b) => {
    const [ax, az] = points[a], [bx, bz] = points[b], l = Math.hypot(bx - ax, bz - az) || 1;
    let far = tolerance, at = -1;
    for (let i = a + 1; i < b; i++) {
      const d = l < 2 ? Math.hypot(points[i][0] - ax, points[i][1] - az) : Math.abs((points[i][0] - ax) * (bz - az) - (points[i][1] - az) * (bx - ax)) / l;
      if (d > far) { far = d; at = i; }
    }
    return at < 0 ? [a] : [...keep(a, at), ...keep(at, b)];
  };
  const out = [...keep(0, points.length - 1), points.length - 1].map((i) => points[i]);
  return out.filter((p, i) => !i || i === out.length - 1 || (Math.hypot(p[0] - out[i - 1][0], p[1] - out[i - 1][1]) > 5 && Math.hypot(p[0] - out.at(-1)[0], p[1] - out.at(-1)[1]) > 5));
}
