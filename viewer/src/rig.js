// Drives articulated machines from the rig records the kit exports as node extras (README, "Animation").
//
// Every update has two steps:
//   1. a solver turns a target into joint values:  elbow (excavator), cartesian (gantry crane), rail (train);
//   2. followers are placed from the resulting pose:  rams, linkages, ropes.
// All of it is closed form.  Nodes stay rigid, and only their local matrices change.
//
// Kit axes: x forward, y left, z up.  glTF axes: x forward, y up, z right.
import * as THREE from 'three';

const { degToRad, radToDeg, clamp } = THREE.MathUtils;
const UP = new THREE.Vector3(0, 1, 0), RIGHT = new THREE.Vector3(0, 0, 1);
const wrap = (degrees) => ((degrees + 180) % 360 + 360) % 360 - 180;

export function record(node) {
  const text = node.userData.mvk;
  return text ? JSON.parse(text) : null;
}

/** All machines under `root`: one rig per solver record. */
export function findRigs(root) {
  root.updateWorldMatrix(true, true);
  const scopes = [];
  root.traverse((node) => { const r = record(node); if (r?.solver) scopes.push([node.parent, r]); });
  return scopes.map(([scope, solver]) => new Rig(scope, solver));
}

// ---------------------------------------------------------------- one machine
export class Rig {
  constructor(scope, solver) {
    this.scope = scope;               // the machine's root node
    this.solver = solver;
    this.nodes = {};
    this.joints = {};
    this.circles = [];
    this.aims = [];
    const mounts = [];
    scope.traverse((node) => {
      const r = record(node);
      if (!r) return;
      if (r.name) {
        if (this.nodes[r.name]) throw new Error(`rig ${scope.name}: two objects are called ${r.name}`);
        this.nodes[r.name] = node;
      }
      if (r.joint) this.joints[r.name] = new Joint(node, r);
      if (r.circles) this.circles.push({ node, ...r });
      if (r.aim) this.aims.push({ node, ...r });
      if (r.mount) mounts.push([node, r.mount]);
    });
    for (const [node, name] of mounts) this.node(name).attach(node);
    scope.updateMatrixWorld(true);
  }

  node(name) {
    if (!this.nodes[name]) throw new Error(`rig ${this.scope.name}: no object called ${name}`);
    return this.nodes[name];
  }

  /** Place everything that follows from the joint values.  Call after changing joints or moving the machine. */
  updateFollowers() {
    this.scope.updateMatrixWorld(true);
    for (const c of this.circles) placeAtCircles(c.node, ...c.circles.map(([name, r]) => [this.node(name), r]), c.side);
    for (const a of this.aims) aimAt(a.node, this.node(a.aim), a.stretch);
  }
}

class Joint {
  constructor(node, { joint, min = -Infinity, max = Infinity, rate = Infinity }) {
    Object.assign(this, { node, type: joint, min, max, rate });
    this.turns = joint === 'yaw' || joint === 'pitch';
    const q = node.quaternion;        // the exported pose is the starting value
    this.value = { yaw: 2 * radToDeg(Math.atan2(q.y, q.w)), pitch: 2 * radToDeg(Math.atan2(q.z, q.w)),
      forward: node.position.x, up: node.position.y, left: -node.position.z }[joint];
    if (this.turns) this.value = wrap(this.value);
    this.goal = this.value;
  }

  set(value) {
    this.value = value;
    const { node, type } = this;
    if (type === 'yaw') node.quaternion.setFromAxisAngle(UP, degToRad(value));
    else if (type === 'pitch') node.quaternion.setFromAxisAngle(RIGHT, degToRad(value));
    else if (type === 'forward') node.position.x = value;
    else if (type === 'up') node.position.y = value;
    else node.position.z = -value;
  }

  aim(value) { this.goal = clamp(value, this.min, this.max); }

  /** Move towards the goal at the joint's own speed, easing into it.  Returns whether it is still moving. */
  step(dt) {
    let error = this.goal - this.value;
    if (type360(this)) error = wrap(error);
    if (Math.abs(error) < 1e-4) return false;
    const move = clamp(error * (1 - Math.exp(-6 * dt)), -this.rate * dt, this.rate * dt);
    this.set(Math.abs(error) < 0.005 ? this.goal : this.value + move);
    return true;
  }
}
const type360 = (joint) => joint.type === 'yaw' && joint.min === -Infinity;

// ---------------------------------------------------------------- followers
const m4 = new THREE.Matrix4(), va = new THREE.Vector3(), vb = new THREE.Vector3();
const X = new THREE.Vector3(), Y = new THREE.Vector3(), Z = new THREE.Vector3();

/** Position of `node` in the local space of `frame`. */
function positionIn(frame, node, out) {
  return out.setFromMatrixPosition(node.matrixWorld).applyMatrix4(m4.copy(frame.matrixWorld).invert());
}

/** Point the node's +X at the target's origin, keeping its Z on the lateral axis of its parent. */
export function aimAt(node, target, stretch) {
  X.copy(positionIn(node.parent, target, va)).sub(node.position);
  const length = X.length();
  if (length < 1e-6) return;
  X.divideScalar(length);
  Z.copy(RIGHT).addScaledVector(X, -X.z).normalize();
  Y.crossVectors(Z, X);
  node.quaternion.setFromRotationMatrix(m4.makeBasis(X, Y, Z));
  if (stretch) node.scale.x = length;
  node.updateWorldMatrix(false, true);
}

/** Four-bar knee: the point at distance ra from node a and rc from node c, in the parent's side plane. */
function placeAtCircles(node, [a, ra], [c, rc], side) {
  const p = positionIn(node.parent, a, va), q = positionIn(node.parent, c, vb);
  const dx = q.x - p.x, dy = q.y - p.y, L = Math.hypot(dx, dy) || 1e-6;
  const reach = clamp(L, Math.abs(ra - rc) + 1e-4, ra + rc - 1e-4);
  const along = (reach * reach + ra * ra - rc * rc) / (2 * reach);
  const across = Math.sqrt(Math.max(0, ra * ra - along * along)) * side;
  node.position.x = p.x + (dx * along - dy * across) / L;
  node.position.y = p.y + (dy * along + dx * across) / L;
  node.updateWorldMatrix(false, true);
}

// ---------------------------------------------------------------- solver: slew + boom + stick + bucket
export class Elbow {
  constructor(rig) {
    const { yaw, links, tip } = rig.solver;
    this.rig = rig;
    this.yaw = rig.joints[yaw];
    [this.boom, this.stick, this.bucket] = links.map((name) => rig.joints[name]);
    this.tip = rig.node(tip);
    this.L1 = this.stick.node.position.x;       // members lie along +X, pin to pin
    this.L2 = this.bucket.node.position.x;
    this.L3 = this.tip.position.x;
  }

  /** Teeth to `target` (world), bucket at `attack` degrees: the direction hinge -> teeth, 0 = forward, -90 = down. */
  solve(target, attack) {
    // slew: the arm's plane passes beside the slew axis, so allow for that offset
    const turret = this.yaw.node, foot = this.boom.node.parent;
    const t = target.clone().applyMatrix4(m4.copy(turret.parent.matrixWorld).invert()).sub(turret.position);
    const f = positionIn(turret, this.boom.node, new THREE.Vector3());
    const radius = Math.max(Math.hypot(t.x, t.z), Math.abs(f.z) + 1e-3);
    this.yaw.aim(radToDeg(Math.atan2(-t.z, t.x) + Math.asin(f.z / radius)));

    // the rest happens in the arm's side plane, measured from the boom foot in the arm's own scale
    const s = foot.getWorldScale(va).x / turret.getWorldScale(vb).x;
    const px = (Math.sqrt(radius * radius - f.z * f.z) - f.x) / s, py = (t.y - f.y) / s;
    const { L1, L2, L3, boom, stick, bucket } = this;
    const k = degToRad(attack);
    const wx = px - L3 * Math.cos(k), wy = py - L3 * Math.sin(k);        // bucket hinge
    const D = Math.hypot(wx, wy);
    const cos = (D * D - L1 * L1 - L2 * L2) / (2 * L1 * L2);
    stick.aim(-radToDeg(Math.acos(clamp(cos, -1, 1))));                  // elbow up
    const e = degToRad(stick.goal);
    boom.aim(radToDeg(Math.atan2(wy, wx) - Math.atan2(L2 * Math.sin(e), L1 + L2 * Math.cos(e))));
    bucket.aim(wrap(attack - boom.goal - stick.goal + 75) - 75);         // same turn as the -170..20 range
  }

  step(dt) { return [this.yaw, this.boom, this.stick, this.bucket].map((j) => j.step(dt)).some(Boolean); }
}

// ---------------------------------------------------------------- solver: travel + trolley + hoist
export class Cartesian {
  constructor(rig, travel) {
    const { trolley, hoist, travel_rate: rate } = rig.solver;
    this.rig = rig;
    this.trolley = rig.joints[trolley];
    this.hoist = rig.joints[hoist];
    // the whole machine runs along its rails, so this joint is the root node
    this.travel = new Joint(rig.scope, { joint: 'left', rate, ...travel });
  }

  /** Underside of the load to `target` (world).  The hoist never goes below the ground. */
  solve(target) {
    const { travel, trolley, hoist, rig } = this;
    const parent = travel.node.parent;
    const t = target.clone().applyMatrix4(m4.copy(parent.matrixWorld).invert());
    travel.aim(-t.z);
    const local = t.sub(travel.node.position);
    trolley.aim(local.x);
    hoist.aim(Math.max(local.y, 0) + rig.solver.load - trolley.node.position.y);
  }

  step(dt) { return [this.travel, this.trolley, this.hoist].map((j) => j.step(dt)).some(Boolean); }
}

// ---------------------------------------------------------------- solver: vehicles on a path
/** Consist of rail vehicles.  At rest it stands along local +X of `root`; x there is distance along the path. */
export class Train {
  constructor(root, rigs, path) {
    this.root = root;
    this.path = path;                 // in the space of root.parent
    root.updateWorldMatrix(true, true);
    const x = (node) => positionIn(root, node, va).x;
    this.cars = rigs.map((rig) => {
      const nodes = rig.solver.pivots.map((n) => rig.node(n));
      const couplers = rig.solver.couplers.map((n) => ({ node: rig.node(n), shank: record(rig.node(n)).shank,
        striker: rig.node(n).position.x - Math.sign(rig.node(n).position.x) * record(rig.node(n)).shank }));
      // leading end first, also for vehicles that stand the other way round
      if (x(nodes[0]) < x(nodes[1])) nodes.reverse();
      if (x(couplers[0].node) < x(couplers[1].node)) couplers.reverse();
      const facing = Math.sign(nodes[0].position.x - nodes[1].position.x);
      return { rig, facing, front: nodes[0], rear: nodes[1], couplers, x: x(nodes[0]),
        wheelbase: x(nodes[0]) - x(nodes[1]) };
    }).sort((a, b) => b.x - a.x);
    root.position.set(0, root.position.y, 0);
    root.quaternion.identity();
  }

  /** Put the train's rest origin at distance s along the path. */
  place(s) {
    const a = {}, b = {};
    for (const { rig, facing, front, rear, x, wheelbase } of this.cars) {
      const sf = s + x, sr = this.path.behind(sf, wheelbase);
      this.path.at(sf, a); this.path.at(sr, b);
      const heading = Math.atan2(-(a.z - b.z), a.x - b.x);       // the body is the chord between its pivots
      const node = rig.scope;
      node.rotation.set(0, heading + (facing < 0 ? Math.PI : 0), 0);
      node.position.x = a.x - Math.cos(heading) * facing * front.position.x;
      node.position.z = a.z + Math.sin(heading) * facing * front.position.x;
      front.rotation.set(0, turnBetween(heading, a.heading), 0);
      rear.rotation.set(0, turnBetween(heading, b.heading), 0);
    }
    this.root.updateMatrixWorld(true);
    // couplers swing on their shanks to meet half-way
    for (let i = 1; i < this.cars.length; i++) {
      const p = this.cars[i - 1].couplers[1], q = this.cars[i].couplers[0];
      const mid = strikerOf(p, new THREE.Vector3()).add(strikerOf(q, new THREE.Vector3())).multiplyScalar(0.5);
      for (const c of [p, q]) {
        const face = mid.clone().applyMatrix4(m4.copy(c.node.parent.matrixWorld).invert());
        c.node.position.x = face.x; c.node.position.z = face.z;
        c.node.rotation.set(0, Math.atan2(-face.z, face.x - c.striker), 0);
        c.node.updateMatrixWorld(true);
      }
    }
  }
}
const turnBetween = (from, to) => Math.atan2(Math.sin(to - from), Math.cos(to - from));
function strikerOf({ node, striker }, out) {
  return out.set(striker, node.position.y, 0).applyMatrix4(node.parent.matrixWorld);
}

/** Closed track from [length] straights and [radius, degrees] curves (+ = left), starting at x, z along +X. */
export class Path {
  constructor(segments, x = 0, z = 0, heading = 0) {
    this.segments = [];
    this.length = 0;
    for (const [size, degrees] of segments) {
      const k = degrees ? Math.sign(degrees) / size : 0;                 // curvature
      const length = degrees ? size * degToRad(Math.abs(degrees)) : size;
      const seg = { s: this.length, x, z, heading, k, length };
      this.segments.push(seg);
      const end = this.#along(seg, length, {});
      ({ x, z, heading } = end);
      this.length += length;
    }
    this.end = { x, z, heading };
  }

  #along({ x, z, heading, k }, d, out) {
    const h = heading + k * d;
    if (k) { out.x = x + (Math.sin(h) - Math.sin(heading)) / k; out.z = z + (Math.cos(h) - Math.cos(heading)) / k; }
    else { out.x = x + Math.cos(h) * d; out.z = z - Math.sin(h) * d; }
    out.heading = h;
    return out;
  }

  /** Point and heading at distance s, wrapping round. */
  at(s, out = {}) {
    s = ((s % this.length) + this.length) % this.length;
    let i = this.segments.length - 1;
    while (i > 0 && this.segments[i].s > s) i--;
    return this.#along(this.segments[i], s - this.segments[i].s, out);
  }

  /** Distance along the path of the point `chord` metres (straight line) behind s. */
  behind(s, chord) {
    const a = this.at(s);
    let r = s - chord;
    for (let i = 0; i < 4; i++) { const b = this.at(r); r -= chord - Math.hypot(a.x - b.x, a.z - b.z); }
    return r;
  }

  /** Distance along the path of the point nearest to x, z. */
  nearest(x, z) {
    const p = {}, d2 = (s) => { this.at(s, p); return (p.x - x) ** 2 + (p.z - z) ** 2; };
    let best = 0, step = 4;
    for (let s = 0; s < this.length; s += step) if (d2(s) < d2(best)) best = s;
    for (; step > 0.01; step /= 2) for (const s of [best - step, best + step]) if (d2(s) < d2(best)) best = s;
    return best;
  }
}
