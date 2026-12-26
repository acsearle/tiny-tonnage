// Road vehicles: follow the roads, choosing at random at every junction and turning round at dead ends.  Without a road
// nearby they potter about on the hardest ground they can find.
//
// The path always reaches some way ahead.  `leg` is the piece of road at its end, `gates` are the places along it where the
// vehicle may have to stop: junctions (traffic.js decides who goes first), level crossings, the kerb.
//
// Haul roads are for site traffic: others stay out of them, and haul trucks and dumpers that have one near home stay on it (see `ways`).
import { Driver } from './driver.js';
import { GROUP } from '../trains.js';
import { SEA } from '../world.js';
import { isWay } from '../nav.js';
import { between, clamp, pick, wrap } from '../util.js';

const STOP = 4;                       // metres from the bumper to a junction
const AWAY = 90;                      // it looks for a road so far from where it is

export class Road extends Driver {
  constructor(actor) {
    super(actor);
    this.cruise *= between(0.92, 1.05);
    this.settles = false;
    this.leg = null;                  // { edge, dir, lane }
    this.about = null;                // { h }: its path ends in the middle of a dead end, where it turns on the spot to face h
    this.loops = 0;                   // it drives round dead ends until then: there was no room to turn
    this.gates = [];                  // { kind, s, end, node, path, crossing, open }: from metre s to metre end of the path
    this.last = null;                 // the road (a Track) that it was on: it comes back to the same network
    this.site = actor.entry.brain === 'haul' && actor.entry.group !== 'road';
    this.merge = 0;                   // metre of the path where it has got onto the road
    this.known = -1;                  // version of the network that `ways` was worked out for
    this.roadless = 0;                // no search for a road before this time
    this.caller = actor.entry.group === 'service' && actor.entry.id.includes('bus') ? 0.7 : actor.entry.group === 'service' ? 0.12 : 0;       // how often it stops at the kerb
    this.drum = actor.model.joints.drum?.type === 'roll' ? actor.model.joints.drum : null;
    this.bin = actor.entry.brain === 'road' && this.joints.arm && this.joints.tilt;                                         // the lifter of a refuse truck
    if (this.bin) this.caller = 0.9;
    this.fans = ['fan', 'fan2'].map((name) => actor.model.joints[name]).filter(Boolean);                                    // brushes of a sweeper
  }

  reset() { this.#forget(); super.reset(); }
  moved() { this.last = null; this.known = -1; super.moved(); }
  dispose() { this.#forget(); }
  /** Leave the road, wherever it is. */
  quit() { this.#forget(); }
  /** Is it in its lane? */
  get steady() { return !!this.leg && this.mover.s >= this.merge; }
  #forget() {
    this.halted = false;
    for (const g of this.gates ?? []) if (g.node) this.game.traffic.release(g.node, this.actor);
    this.gates = [];
    this.leg = this.about = null;
    if (this.bin) this.aim({ tilt: 0 });
  }

  step(dt) {
    if (this.drum) this.drum.set((this.drum.value + 40 * dt) % 360);
    if (this.mover.speed > 0.3) this.fans.forEach((j, i) => j.set((j.value + (i ? 500 : -500) * dt) % 360));
    return super.step(dt) || !!this.drum;
  }

  *work() {
    if (yield* this.join()) yield* this.roll();
    else yield* this.wander();
  }

  // -------------------------------------------------------------- off the road
  *wander() {
    yield* this.wait(between(0.5, 3));
    if (yield* this.roam()) { this.failures = 0; yield* this.wait(between(1, 5)); } else if (this.aimless && this.stuck < 5) yield* this.wait(between(5, 15)); else yield* this.fail(2);
  }
  /** Drive to some place around home. */
  *roam() {                           // with all of a long one off the road behind it
    this.aimless = false;
    for (let i = 0; i < 3; i++) {
      yield* this.search();
      const { nav } = this.game, front = this.mover.front, room = Math.max(this.radius, Math.min(this.mover.nose, 6)), ground = nav.kind?.[nav.index(...this.home)];
      const how = { taste: this.taste, from: front, girth: this.radius, aside: this.mover.length > 20 ? this.mover.length + 2 : this.mover.length / 2 + 2, plot: this.home, tries: 50 };
      // ground that it likes, on this side of roads and railways; or else round the place where it was put
      const goal = nav.somewhere(...this.home, this.reach, room, { ...how, least: 12, strict: true }) ?? (ground !== undefined && !isWay(ground) ? nav.somewhere(...this.home, 40, room, { ...how, like: ground }) : null);
      this.aimless ||= !goal;                                                       // there is nowhere to go: it may as well stay
      if (goal && Math.hypot(goal[0] - front[0], goal[1] - front[1]) > 14 && (yield* this.go(goal))) return true;
    }
    return false;
  }

  // -------------------------------------------------------------- on the road
  /** Is this road wide enough for two of these to pass? */
  fits(edge) { return this.mover.width < edge.track.type.width * 0.46; }
  /** The roads for it: 'haul', 'public', or null for all. */
  get ways() {
    const { network } = this.game;
    if (this.known !== network.version) {
      this.known = network.version;
      const near = (reach, only) => network.nearest(...this.origin, 'road', reach, null, only), haul = (t) => t.line.type === 'haul', first = near(AWAY);
      this.kin = this.site ? (near(160, haul) ? 'haul' : null) : first && haul(first.track) ? null : 'public';
      this.beside = near(AWAY, (track) => this.suits({ track }))?.d ?? 0;           // metres from home to its road
    }
    return this.kin;
  }
  suits(edge) { return this.fits(edge) && (this.ways === null || (edge.track.line.type === 'haul') === (this.ways === 'haul')); }
  /** The roads that it may take at this end of an edge, the best ones only: [{ edge, end }]. */
  #onto(edge, end) {
    const ways = edge.nodes[end].edges.filter((e) => !(e.edge === edge && e.end === end) && this.fits(e.edge) && this.#open(e.edge)), good = ways.filter((e) => this.suits(e.edge));
    const best = good.filter((e) => !this.#trap(e, 3));
    return best.length ? best : good.length ? good : this.site && this.suits(edge) ? [] : ways;
  }
  /** Does this road lead only to roads that are not for it? */
  #trap({ edge, end }, depth) {
    const node = edge.nodes[1 - end];
    if (node.edges.length === 1) return false;
    const on = node.edges.filter((e) => !(e.edge === edge && e.end === 1 - end) && this.suits(e.edge) && this.#open(e.edge));
    return !on.length || depth > 0 && on.every((e) => this.#trap(e, depth - 1));
  }

  onRoad() {
    const { actor, game } = this, near = game.network.nearest(actor.x, actor.z, 'road', 12);
    return !!near && near.d < near.track.type.width / 2 && Math.abs(near.track.at(near.s).y - actor.y) < 2;
  }

  /** Get onto the nearest road.  Returns whether it is on its way. */
  *join() {
    const { game, mover, actor } = this;
    if (game.clock.world < this.roadless) return false;
    yield* this.search();
    const { version } = game.network;
    const [x, z] = mover.front, part = this.last && game.network.part(this.last), search = (only) => game.network.nearest(x, z, 'road', AWAY, null, (track) => this.suits({ track }) && only(track));
    const near = part && search((track) => game.network.part(track) === part) || search(() => true);
    const edge = near && game.network.graphs.road.edges.find((e) => e.track === near.track && (near.s >= e.s0 && near.s <= e.s1 || near.s + e.track.length <= e.s1));
    if (edge && this.#open(edge)) {
      const p = near.track.at(near.s), at = (near.s < edge.s0 ? near.s + near.track.length : near.s) - edge.s0, length = edge.s1 - edge.s0;
      const on = near.d < near.track.type.width / 2 + 1, along = Math.cos(wrap(p.h - actor.h)), first = along >= 0 ? 1 : -1, lane = this.#choose(edge);
      const begin = (dir, ahead) => this.lane(edge, dir, lane, (dir > 0 ? at : length - at) + ahead);
      const set = (dir) => { this.#forget(); this.#enter({ edge, dir, lane }); this.merge = on ? 0 : near.d + 12; return true; };
      const stop = !this.#onward(edge, first) && (first > 0 ? length - at : at) < 16 + mover.wheelbase;            // nowhere to go but back
      if (on && !stop && Math.abs(along) > 0.6) {
        const [a, ...rest] = begin(first, 9 + mover.wheelbase);
        mover.follow(connect(x, z, actor.h, ...a));
        mover.extend(rest);
        return set(first);
      }
      for (const dir of stop ? [-first] : [first, -first]) {
        const pts = begin(dir, 12), [a] = pts, rest = pts.filter((q) => Math.hypot(q[0] - a[0], q[1] - a[1]) > 9);
        const way = yield* this.toward([a[0], a[1]], { rest });
        if (game.network.version !== version) return false;                          // it took a while
        if (way === true) return set(dir);
      }
      // no room: back off a little and try again, now and then
      if (on) { yield* this.back(8 + mover.wheelbase); yield* this.fail(2); return false; }
    }
    this.roadless = game.clock.world + between(20, 40);
    return false;
  }

  /** Follow the roads for ever, or until `enough` metres are done. */
  *roll(enough = Infinity) {
    const { game, mover } = this, { network } = game, { version } = network, options = { through: true };
    this.odometer = 0;
    this.enough = enough;
    options.each = () => {
      if (network.version !== version) return false;
      this.odometer += this.mover.speed * this.dt;
      if (this.odometer > 40) this.failures = 0;
      if (this.odometer > this.enough && this.leaves() && !this.gates.some((g) => g.open || g.s - this.mover.s < 40)) return false;
      while (this.leg && !this.about && mover.left() < 70 + mover.length) this.#next();
      options.through = !this.about;
      return this.#gate();
    };
    do {
      yield* this.follow(options);
      if (!this.about || !mover.done || network.version !== version) break;
      if (!(yield* this.spin(this.about.h))) { this.loops = game.clock.world + 90; yield* this.back(mover.length + 6); }
    } while (network.version === version && (yield* this.join()));
    const cut = !this.mover.done;
    this.#forget();
    if (cut) this.mover.points.length = this.mover.at + 1;
  }

  /** Is this a good place to leave the road? */
  leaves() { return true; }

  /** No way past: turn round. */
  *recover() {
    const { edge, dir, lane } = this.leg ?? {};
    if (!edge) return false;
    const [x, z] = this.mover.front, { s } = edge.track.nearest(x, z), at = clamp((s < edge.s0 ? s + edge.track.length : s) - edge.s0, 0, edge.s1 - edge.s0);
    const pts = this.lane(edge, -dir, lane, (dir > 0 ? edge.s1 - edge.s0 - at : at) + 14), [a] = pts;
    const { version } = this.game.network, way = yield* this.toward([a[0], a[1]], { rest: pts.filter((q) => Math.hypot(q[0] - a[0], q[1] - a[1]) > 9) });
    if (way !== true || this.game.network.version !== version) return false;
    this.#forget();
    this.#enter({ edge, dir: -dir, lane });
    this.merge = 20;
    return true;
  }

  /** A free stretch of road near home, for hop(): [x, z, h, y] or null. */
  berth(n) {
    const { game, mover, actor } = this, part = this.last && game.network.part(this.last), all = game.network.graphs.road.edges.filter((e) => this.suits(e) && this.#open(e)), own = all.filter((e) => e.part === part);
    const edges = own.length ? own : all, most = own.length ? 200 : 120;
    for (let i = 0; i < 16 && edges.length && n < 4; i++) {
      const edge = pick(edges), length = edge.s1 - edge.s0, dir = Math.random() < 0.5 ? 1 : -1;
      if (length < mover.length + 8) continue;
      const pts = this.lane(edge, dir, this.#choose(edge), between(edge.trims[dir > 0 ? 0 : 1] + mover.length / 2, length - edge.trims[dir > 0 ? 1 : 0] - mover.length / 2)), [x, z, h] = pts[0];
      if (Math.hypot(x - this.home[0], z - this.home[1]) > most + 100 * n || !game.nav.joined(...this.home, x, z)) continue;
      let free = true;
      for (let d = -mover.length / 2 - 4; d < mover.length / 2 + 8; d += 2.5) if (game.traffic.hit(x + Math.cos(h) * d, z - Math.sin(h) * d, mover.width / 2 + 0.3, actor)) free = false;
      if (free) return [x, z, h, edge.track.at(edge.track.nearest(x, z).s).y];
    }
    return null;
  }

  /** Which lane of a road to use, 0 = next to the middle. */
  #choose(edge) {
    const { lanes, width } = edge.track.type;
    return lanes < 2 || this.mover.width > width / 4 ? -1 : this.caller > 0.5 ? lanes - 1 : Math.floor(Math.random() * lanes);
  }

  /** Lane points of an edge driven in direction dir, from distance `from` along it: [x, z, heading]. */
  lane(edge, dir, lane, from = 0) {
    const { track, s0, s1, trims } = edge, L = s1 - s0, { width, lanes } = track.type;
    const middle = lane < 0 ? width / 4 : (lane + 0.5) * width / (2 * lanes), offset = Math.max(0, Math.min(middle, width / 2 - this.mover.width / 2 - 0.2)) * (this.game.settings.driveLeft ? 1 : -1);
    const b = L - trims[dir > 0 ? 1 : 0], out = [], p = {}, dodge = this.#open(edge) && edge.dodge?.[Math.sign(offset) * dir]?.[lane];
    for (let d = Math.min(Math.max(from, trims[dir > 0 ? 0 : 1]), b - 0.1); ; d += 2.5) {
      d = Math.min(d, b);
      track.at(dir > 0 ? s0 + d : s1 - d, p);
      const h = dir > 0 ? p.h : wrap(p.h + Math.PI);
      const o = offset + (dodge ? dodge[clamp(Math.round((dir > 0 ? d : L - d) / 1.5), 0, dodge.length - 1)] * Math.sign(offset) : 0);
      out.push([p.x - Math.sin(h) * o, p.z - Math.cos(h) * o, h]);
      if (d >= b) return this.#wide(out, Math.sign(offset));
    }
  }
  /** Keep to the outer edge of a bend when what it tows would cut the corner.  `side`: 1 if the lane is on the left. */
  #wide(pts, side) {
    const { units: U } = this.mover, cut = U.reduce((a, u) => a + (u.drag ?? 0) ** 2, 0) / 2;
    if (cut < 5) return pts;
    const bend = pts.map((_, i) => { const a = pts[Math.max(0, i - 3)], b = pts[Math.min(pts.length - 1, i + 3)]; return wrap(b[2] - a[2]) / 15; });          // > 0: to the left
    return pts.map(([x, z, h], i) => { const o = clamp(-side * bend[i] * cut, 0, 1.3) * side; return [x - Math.sin(h) * o, z - Math.cos(h) * o, h]; });
  }

  /** Does it go on behind the end of this edge? */
  #onward(edge, dir) {
    const end = dir > 0 ? 1 : 0, node = edge.nodes?.[end];
    return !node || node.edges.length === 1 || this.#onto(edge, end).length > 0;
  }

  /** Can one get through on all lanes, whatever is built on this road, and is it above water?  Then edge.dodge[side][lane] says how many metres further out they run,
   *  every 1.5 m: beside the island of a gate, for example.  Side: 1 for a lane on the left of the track, -1 on the right. */
  #open(edge) {
    const { nav } = this.game;
    nav.refresh();
    if (edge.seen === nav.version) return edge.open;
    edge.seen = nav.version;
    edge.open = true;
    edge.dodge = null;
    const { track, s0, s1 } = edge, { width, lanes } = track.type, n = Math.max(1, Math.ceil((s1 - s0) / 1.5)), half = track.line.type === 'haul' ? 3 : 1.35, p = {}, solid = [];
    let last = -1;
    const at = (i, o) => { if (i !== last) track.at(Math.min(s0 + (last = i) * 1.5, s1), p); return nav.built(p.x - Math.sin(p.h) * o, p.z - Math.cos(p.h) * o); }, { world } = this.game;
    for (let i = 0; i <= n; i++) { at(i, 0); if (p.y < SEA && world.wet(p.x, p.z)) return edge.open = false; }
    for (let i = 0; i <= n; i++) for (let o = -width / 2; o <= width / 2; o += 0.75) if (at(i, o)) { solid.push(i); break; }
    if (!solid.length) return true;
    const dodge = { 1: {}, [-1]: {} };
    for (const side of [1, -1]) for (let lane = lanes > 1 ? 0 : -1; lane < (lanes > 1 ? lanes + 1 : 0); lane++) {
      const key = lane === lanes ? -1 : lane, middle = key < 0 ? width / 4 : (key + 0.5) * width / (2 * lanes), need = new Float32Array(n + 1);
      let over = 0;
      for (const i of solid) {
        const clear = (by) => { for (let o = -half; o <= half + 0.01; o += half / 3) if (at(i, side * (middle + by + o))) return false; return true; };
        let by = WAYS_ROUND.find((d) => middle + d > 1.55 && middle + d < width / 2 - 0.4 && clear(d));
        // or over the middle of the road, for some metres: a man or a mast at the kerb does not close it
        if (by === undefined && over < 7) { by = WAYS_ROUND.find((d) => middle + d > -0.6 && middle + d < 1.6 && clear(d)); over++; }
        if (by !== undefined) need[i] = by; else if (at(i, side * middle)) return edge.open = false;
      }
      // swing out and back over some metres
      dodge[side][key] = need.map((_, i) => { let most = 0; for (let k = -10; k <= 10; k++) { const v = (need[i + k] ?? 0) * (0.5 + 0.5 * Math.cos(Math.PI * Math.max(0, Math.abs(k) - 2) / 8)); if (Math.abs(v) > Math.abs(most)) most = v; } return most; });
      if (need.some((_, i) => at(i, side * (middle + dodge[side][key][i])))) return edge.open = false;
    }
    edge.dodge = dodge;
    return true;
  }

  /** Lengthen the path by the way across the next junction and the road behind it. */
  #next() {
    const { edge, dir, lane } = this.leg, { mover, game } = this, end = this.lane(edge, dir, lane).at(-1), node = edge.nodes?.[dir > 0 ? 1 : 0];
    let next;
    this.about = null;
    if (!node) next = { edge, dir, lane };                                          // a loop
    else {
      const free = this.#onto(edge, dir > 0 ? 1 : 0);
      const long = free.filter((e) => e.edge.nodes[1 - e.end].edges.length > 1 || mover.length < 25 && e.edge.s1 - e.edge.s0 - e.edge.trims[0] - e.edge.trims[1] > mover.length + 6);          // long ones keep out of dead ends
      if (free.length) { const e = pick(long.length ? long : free); next = { edge: e.edge, dir: e.end === 0 ? 1 : -1, lane: e.edge.track === edge.track ? lane : this.#choose(e.edge) }; }
      else if (node.edges.length === 1) next = { edge, dir: -dir, lane };
      else { this.leg = null; return; }
    }
    if (node?.edges.length === 1 && this.spins && game.clock.world > this.loops && this.swings(Math.PI, node.x, node.z, end[2], node.y)) {       // to the middle of the turning circle
      const from = mover.points.at(-1)[2], ahead = mover.units[0].front - this.middle, r = edge.track.type.turn / 2, c = Math.cos(end[2]), s = Math.sin(end[2]);
      mover.extend(connect(...end, node.x + c * ahead, node.z - s * ahead, end[2]));
      this.gates.push({ kind: 'junction', s: from, end: mover.points.at(-1)[2], node, path: [end, ...Array.from({ length: 13 }, (_, i) => [node.x + Math.cos(i * Math.PI / 6) * r, node.z + Math.sin(i * Math.PI / 6) * r])], leg: this.leg });
      this.about = { h: end[2] + Math.PI };
      return;
    }
    let pts = this.lane(next.edge, next.dir, next.lane);
    const [b] = pts, from = mover.points.at(-1)[2];
    if (node && node.edges.length === 1) {                                          // round the turning circle
      const r = edge.track.type.turn - mover.width / 2 - 0.8, h = Math.atan2(-(node.z - end[1]), node.x - end[0]), side = game.settings.driveLeft ? 1 : -1, loop = [];
      for (let i = 0; i <= 16; i++) { const a = h + side * (Math.PI / 2 - Math.PI * i / 16); loop.push([node.x + Math.cos(a) * r, node.z - Math.sin(a) * r]); }
      mover.extend([...connect(...end, ...loop[0], h), ...loop, ...connect(...loop.at(-1), h + Math.PI, ...b)]);
      if (mover.length > edge.track.type.turn) this.gates.push({ kind: 'junction', s: from, end: mover.points.at(-1)[2], node, path: [end, ...loop], leg: { edge, dir, lane } });
    } else {
      let across = Math.hypot(end[0] - b[0], end[1] - b[1]) > 0.5 ? connect(...end, ...b, mover.length > 12 ? 0.52 : 0.4) : [];                      // long ones swing out
      if (across.length && mover.towing && Math.abs(wrap(b[2] - end[2])) > 0.5) [across, pts] = this.#swing(end, pts, across);
      mover.extend(across);
      const sharp = node?.edges.length === 2 && across.length > 0 && Math.abs(wrap(b[2] - end[2])) > 0.6;
      if (node?.edges.length > 2 || sharp) this.gates.push({ kind: 'junction', s: from, end: mover.points.at(-1)[2], node, path: [end, ...across], leg: { edge, dir, lane } });
    }
    const start = mover.points.at(-1)[2];
    this.#halts(next, pts, start);
    mover.extend(pts);
    this.#enter(next, start);
  }

  /** The way across a junction, and the lane behind it, on which the trailer clears what is built at the corner: wider and wider, if need be. */
  #swing(end, pts, across) {
    const side = -Math.sign(wrap(pts[0][2] - end[2]));                               // the outside of the bend: 1 is to the left
    let best = [across, pts], least = this.#clips(end, across, pts);
    for (const [tight, out] of SWINGS) {
      if (!least) break;
      const wide = out ? pts.map(([x, z, h], i) => { const o = side * out * Math.max(0, 1 - i / 8); return [x - Math.sin(h) * o, z - Math.cos(h) * o, h]; }) : pts;
      const way = connect(...end, ...wide[0], tight), n = this.#clips(end, way, wide);
      if (n < least) { least = n; best = [way, wide]; }
    }
    return best;
  }
  /** How often what it tows touches something built, if it goes straight up to `end`, then `across` and along `pts`. */
  #clips(end, across, pts) {
    const { nav } = this.game, { units: U, wheelbase, width } = this.mover, w = width / 2, way = [end, ...across, ...pts.slice(0, 16)], h0 = end[2];
    const axles = [];
    let hits = 0, back = wheelbase, [x, z] = end;
    axles.push([x - Math.cos(h0) * back, z + Math.sin(h0) * back]);
    for (const u of U.slice(1)) { back += u.drag - u.hitch + U[0].rear * (u === U[1]); axles.push([x - Math.cos(h0) * back, z + Math.sin(h0) * back]); }
    for (const [tx, tz] of way.slice(1)) {
      const n = Math.max(1, Math.ceil(Math.hypot(tx - x, tz - z) / 0.8)), dx = (tx - x) / n, dz = (tz - z) / n;
      for (let k = 0; k < n; k++) {
        x += dx; z += dz;
        let px = x, pz = z, c, s;
        for (let i = 0; i < U.length; i++) {
          const a = axles[i], drag = i ? U[i].drag : wheelbase, l = Math.hypot(px - a[0], pz - a[1]) || 1;
          c = (px - a[0]) / l; s = (a[1] - pz) / l;
          a[0] = px - c * drag; a[1] = pz + s * drag;
          if (i) for (let d = U[i].min; d <= U[i].max; d += 1.5) for (const o of [-w, 0, w]) hits += nav.built(px + c * d - s * o, pz - s * d - c * o);
          const on = U[i + 1] && U[i + 1].hitch - (i ? 0 : U[0].rear);               // the next hitch, from this axle or from this hitch
          if (U[i + 1]) { const [ox, oz] = i ? [px, pz] : a; px = ox + c * on; pz = oz - s * on; }
        }
      }
    }
    return hits;
  }

  /** Set out along a leg whose points are the last ones of the path, from metre `start` of it: note its level crossings. */
  #enter(leg, start = 0) {
    this.leg = leg;
    this.last = leg.edge.track;
    const { track, s0, s1 } = leg.edge, P = this.mover.points, p = {};
    const metre = (x, z) => {                                                       // of the path, on this leg, nearest to a place.  Lanes are longer or shorter than the middle of the road
      let best = 0, least = Infinity;
      for (let i = P.length - 1; i > 0 && P[i][2] > start; i--) {
        const [ax, az, s] = P[i - 1], ux = P[i][0] - ax, uz = P[i][1] - az, k = clamp(((x - ax) * ux + (z - az) * uz) / (ux * ux + uz * uz), 0, 1), d = Math.hypot(ax + ux * k - x, az + uz * k - z);
        if (d < least) { least = d; best = s + (P[i][2] - s) * k; }
      }
      return { s: best, d: least };
    };
    for (const c of this.game.trains.crossings) {
      if (c.road.track !== track) continue;
      const s = c.road.s < s0 ? c.road.s + track.length : c.road.s, at = metre(c.x, c.z);
      if (s > s1 || at.d > track.type.width) continue;                              // or it got onto the road behind it
      track.at(s - leg.dir * (this.game.network.halt(c.level, leg.dir) + 0.3), p);
      this.gates.push({ kind: 'rail', s: Math.min(metre(p.x, p.z).s, at.s - 4 - this.mover.width / 2), end: at.s + 5, crossing: c });
    }
    this.gates.sort((a, b) => a.s - b.s);
    for (let i = this.gates.length - 1; i > 0; i--) {                              // two tracks are crossed in one go
      const a = this.gates[i - 1], b = this.gates[i];
      if (a.kind === 'rail' && b.kind === 'rail' && b.s - a.s < GROUP) { a.end = b.end; this.gates.splice(i, 1); }
    }
  }

  /** Stops at the kerb along a new leg whose points begin at metre `start`. */
  #halts({ edge, dir }, pts, start) {
    const { track, s0, s1, trims } = edge, first = trims[dir > 0 ? 0 : 1], length = s1 - s0 - first - trims[dir > 0 ? 1 : 0];
    if (length > 50 && Math.random() < this.caller && !track.spans.length) {
      const at = between(25, length - 20), out = 1.5 * (this.game.settings.driveLeft ? 1 : -1);
      pts.forEach((p, i) => {
        const o = out * clamp(1.6 - Math.abs(i * 2.5 - at + this.mover.length / 2) / 14, 0, 1);
        p[0] -= Math.sin(p[2]) * o; p[1] -= Math.cos(p[2]) * o;
      });
      this.gates.push({ kind: 'kerb', s: start + at, end: start + at, time: this.bin ? 13 : between(5, 12) });
    }
  }

  /** At the kerb: bins go up, are shaken out and come down again, twice. */
  #empty(left) {
    const up = left % 6.5 > 3.25;
    if (up !== this.joints.tilt.goal < 0) { this.aim({ tilt: up ? this.bin.min : 0 }); if (!up) this.game.emit('clank', this.actor); }
  }

  /** Metres to where it has to stop next, seen from the front bumper. */
  #gate() {
    const { mover, game, actor } = this, { traffic } = game;
    let stop = Infinity;
    this.waiting = this.halted = false;
    for (let i = 0; i < this.gates.length; i++) {
      const g = this.gates[i], d = g.s - mover.s - mover.nose;
      if (d > 9 + mover.speed * mover.speed / 2.4) break;
      if (mover.s > g.end + mover.length || (g.kind !== 'junction' && mover.s > g.end)) {
        if (g.node) traffic.release(g.node, actor);
        this.gates.splice(i--, 1);
        continue;
      }
      if (g.kind === 'kerb') {
        if (d > 0.7) stop = Math.min(stop, d); else if ((g.time -= this.dt) > 0) { stop = 0; this.waiting = true; if (this.bin) this.#empty(g.time); }
        continue;
      }
      if (g.open) continue;
      if (g.kind === 'rail') {
        if (d < -1.5 || !g.crossing.closed && this.#clearBeyond(g) && this.#through(g, this.gates[i + 1])) continue;
        this.halted = g.crossing.closed;
      } else {
        g.asked ??= game.clock.world;
        if (d < -2 || game.clock.world - g.asked > (this.#clearBeyond(g) ? 50 : 120)) { g.open = true; continue; }
        if (!this.#clearBeyond(g)) {
          if (d < 5 && game.clock.world > (g.again ??= game.clock.world + between(5, 9))) { this.#elsewhere(g, i); return Math.max(0, d - 3); }
        } else if (this.#claim(g)) continue;
      }
      stop = Math.min(stop, Math.max(0, d - (g.kind === 'junction' ? STOP : 0.3)));
      this.waiting = true;
    }
    return stop;
  }
  /** Would its tail stand on the railway while it waited at the junction behind?  Then that has to be free first. */
  #through(g, q) {
    if (q?.kind !== 'junction' || q.open || q.s - STOP - g.end >= this.mover.length) return true;
    const { world } = this.game.clock;
    q.asked ??= world;
    if (this.#clearBeyond(q) && this.#claim(q) || world - q.asked > 90) q.open = true;
    return q.open;
  }
  /** May it cross?  If it would have to wait on this junction for the next one, or for a train, only together with that. */
  #claim(g) {
    const { mover, game, actor } = this, { traffic, clock } = game, ask = (q) => traffic.claim(q.node, actor, q.path, mover.width + (mover.length > 12 ? 2 : 0), clock.world);
    const chain = [];                                                                // what follows so closely that its tail would stand on the junction
    for (let i = this.gates.indexOf(g) + 1, end = g.end; i < this.gates.length; end = this.gates[i++].end) {
      const q = this.gates[i];
      if (q.kind === 'kerb') continue;
      if (q.s - (q.kind === 'junction' ? STOP : 0.3) - end >= mover.length) break;
      if (!q.open) chain.push(q);
    }
    if (chain.some((q) => q.kind === 'rail' && q.crossing.closed || !this.#clearBeyond(q))) return false;
    const asked = [];
    for (const q of [...chain.filter((q) => q.kind === 'junction').reverse(), g]) {
      if (ask(q)) { asked.push(q); continue; }
      for (const a of asked) traffic.release(a.node, actor);
      return false;
    }
    for (const q of asked) q.open = true;
    return true;
  }
  /** The road behind a junction is full: take another one. */
  #elsewhere(g, i) {
    this.mover.cut(g.s);
    this.gates.length = i;
    this.leg = g.leg;
    this.#next();
    const fresh = this.gates[i];
    if (fresh?.node === g.node) fresh.asked = g.asked;
  }
  /** Is there room for the whole vehicle behind a gate, also when those ahead have closed up and those still on the junction are out of it? */
  #clearBeyond(g) {
    const { mover, game, actor } = this, from = g.end - mover.s, w = mover.width / 2, exit = g.path?.at(-1);
    let need = mover.length + 1, clear = true;
    if (exit) for (const c of game.traffic.claims.get(g.node) ?? []) {
      if (c.actor !== actor && c.in && !c.gone && Math.hypot(c.path.at(-1)[0] - exit[0], c.path.at(-1)[1] - exit[1]) < 1) need += c.actor.mover.length + 2;
    }
    mover.ahead(from, from + need, 2.5, (x, z, d) => {
      const o = game.traffic.hit(x, z, w, actor);
      if (o && !(o.mover?.speed > 1.2 && Math.min(o.brain.free, o.brain.far, o.brain.stop) > from + need - d + o.mover.length)) clear = false;
      return clear;
    });
    return clear;
  }
  /** For around(): not past the next gate; and gates move with the path. */
  limit() { const g = this.gates.find((q) => !q.open); return g ? g.s - this.mover.s - this.mover.nose - 1 : Infinity; }
  shifted(d) { for (const g of this.gates) if (g.s > this.mover.s) { g.s += d; g.end += d; } }
}

const WAYS_ROUND = [0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9, 1.2, -1.2, 1.5, -1.5, 1.8, -1.8, 2.2, -2.2, -2.4, 2.6, -2.6, 3, -3, 3.5, -3.5, 4, -4, 4.5, -4.5];

const SWINGS = [[0.65, 0], [0.8, 0], [0.65, 1.5], [0.8, 1.5], [0.8, 2.5], [0.95, 2.5]];      // how far a trailer's way bulges, and metres out of the lane behind the junction

/** Smooth path between two poses. */
export function connect(ax, az, ah, bx, bz, bh, tight = 0.4) {
  const l = Math.hypot(bx - ax, bz - az), k = l * tight, n = clamp(Math.ceil(l / 1.6), 3, 16), out = [];
  const x1 = ax + Math.cos(ah) * k, z1 = az - Math.sin(ah) * k, x2 = bx - Math.cos(bh) * k, z2 = bz + Math.sin(bh) * k;
  for (let i = 1; i <= n; i++) {
    const t = i / n, u = 1 - t, a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, d = t * t * t;
    out.push([a * ax + b * x1 + c * x2 + d * bx, a * az + b * z1 + c * z2 + d * bz]);
  }
  return out;
}
