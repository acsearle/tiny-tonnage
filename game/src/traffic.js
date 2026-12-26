// Where the machines are right now, for each other: circles in a coarse grid, refilled every step.  And who may cross which
// junction: claim() before the stop line, release() behind it.
const SIZE = 12;

export class Traffic {
  constructor() {
    this.cells = new Map();
    this.used = [];
    this.claims = new Map();          // junction (a node of the network) -> [{ actor, path, width, since, in }]
    this.found = [];
  }

  /** Forget the junctions that are not in the graph any more. */
  prune(nodes) { for (const node of this.claims.keys()) if (!nodes.includes(node)) this.claims.delete(node); }

  update(actors) {
    for (const list of this.used) list.length = 0;
    this.used.length = 0;
    let self;
    const put = (x, z, r) => {
      const key = Math.floor(x / SIZE) * 4096 + Math.floor(z / SIZE);
      let list = this.cells.get(key);
      if (!list) this.cells.set(key, list = []);
      if (!list.length) this.used.push(list);
      list.push(x, z, r, self);
    };
    for (self of actors) {
      if (self.held) continue;
      if (self.mover) self.mover.discs(put); else self.brain?.discs?.(put);
      if (!self.mover?.sweep) continue;                                              // turns on the spot: a ring round it
      const [x, z, r] = self.mover.sweep, n = Math.ceil((r - 2) * 2);
      for (let i = 0; i < n; i++) { const a = 2 * Math.PI * i / n; put(x + Math.cos(a) * (r - 2), z + Math.sin(a) * (r - 2), 2); }
    }
  }

  /** The circles of machines other than `self` (and not on a bridge above or below it, or a boat beside a vehicle) that touch the circle x, z, r: a flat list [x, z, r, actor, ...], valid until the next call. */
  near(x, z, r, self) {
    const { found } = this, i0 = Math.floor((x - r - 5) / SIZE), i1 = Math.floor((x + r + 5) / SIZE), j0 = Math.floor((z - r - 5) / SIZE), j1 = Math.floor((z + r + 5) / SIZE);
    found.length = 0;
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) {
      const list = this.cells.get(i * 4096 + j);
      if (!list) continue;
      for (let k = 0; k < list.length; k += 4) {
        const other = list[k + 3];
        if (other !== self && Math.hypot(list[k] - x, list[k + 1] - z) < r + list[k + 2] && !(self && ((other.entry.on === 'water') !== (self.entry.on === 'water') || other.entry.on !== 'water' && Math.abs(other.y - self.y) > 4.5))) found.push(list[k], list[k + 1], list[k + 2], list[k + 3]);
      }
    }
    return found;
  }
  /** The machine other than `self` that touches the circle, or null. */
  hit(x, z, r, self) { return this.near(x, z, r, self)[3] ?? null; }

  /** May `actor` drive `path` ([[x, z], ...]) across the junction?  First come, first served, unless the paths keep apart. */
  claim(node, actor, path, width, now) {
    let list = this.claims.get(node);
    if (!list) this.claims.set(node, list = []);
    let mine = list.find((c) => c.actor === actor);
    if (mine?.gone) { mine.gone = false; mine.path = path; }
    if (!mine) list.push(mine = { node, actor, path, width, since: now, seen: now, in: false });
    mine.seen = now;
    if (mine.in) return true;
    const reach = node.reach ?? 12;
    for (let i = list.length - 1; i >= 0; i--) if (list[i].gone && !this.#within(list[i].actor, node, reach) || list[i].actor.held || !list[i].actor.model.parts.length || now - list[i].seen > 90) list.splice(i, 1);
    // those inside go first, then whoever has waited longest, as long as he still asks; but nobody waits for one who cannot go yet himself
    const shut = (c) => list.some((o) => o !== c && o.in && meet(o, c));
    if (shut(mine) || list.some((c) => c !== mine && c.since < mine.since && now - c.seen < 0.5 && meet(c, mine) && (now - c.since > 25 || !shut(c)))) return false;
    return mine.in = true;
  }
  /** Has crossed, or goes another way: then the junction stays closed until it is out of it. */
  release(node, actor) {
    const mine = this.claims.get(node)?.find((c) => c.actor === actor);
    if (mine?.in && this.#within(actor, node, node.reach ?? 12)) mine.gone = true; else if (mine) { const list = this.claims.get(node); list.splice(list.indexOf(mine), 1); }
    if (!this.claims.get(node)?.length) this.claims.delete(node);
  }
  #within(actor, node, reach) {
    let near = false;
    actor.mover.discs((x, z, r) => { near ||= Math.hypot(x - node.x, z - node.z) < reach * 0.8 + r; });
    return near;
  }
}

function meet(a, b) {
  if (Math.hypot(a.path[0][0] - b.path[0][0], a.path[0][1] - b.path[0][1]) < 1) return a.node.edges.length === 1;        // one behind the other, but round a turning circle one at a time
  const r = (a.width + b.width) / 2 + 0.7;
  return a.path.some((p) => b.path.some((q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < r));
}
