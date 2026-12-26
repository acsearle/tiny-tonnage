// Drives articulated machines from the rig records of the kit (DESIGN.md, "Rig records"; README, "Animation").
// Grown from viewer/src/rig.js.  Works on the node tree of a Model (model.js): node.userData.rec is the record.
//
// The brains set the joints; then updateFollowers() places what hangs on them: rams, linkages, ropes.
// All of it is closed form.  Nodes stay rigid, and only their local matrices change.
//
// Kit axes: x forward, y left, z up.  glTF axes: x forward, y up, z right.
import * as THREE from 'three';

const { degToRad, radToDeg, clamp } = THREE.MathUtils;
const UP = new THREE.Vector3(0, 1, 0), RIGHT = new THREE.Vector3(0, 0, 1), AHEAD = new THREE.Vector3(1, 0, 0);
const qr = new THREE.Quaternion();
const wrap = (degrees) => ((degrees + 180) % 360 + 360) % 360 - 180;

export const record = (node) => node.userData.rec;

// ---------------------------------------------------------------- one machine
export class Rig {
  constructor(scope, solvers = []) {
    this.scope = scope;               // the machine's root node
    this.solvers = Object.fromEntries(solvers.map((s) => [s.solver, s]));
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
    for (const joint of Object.values(this.joints)) if (joint.follow) this.joints[joint.follow].led.push(joint);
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
  constructor(node, { joint, min = -Infinity, max = Infinity, rate = Infinity, follow, ratio = 1 }) {
    Object.assign(this, { node, type: joint, min, max, rate, follow, ratio });
    this.led = [];                    // joints that copy this one: telescopic masts, spreaders that stay level
    this.turns = joint === 'yaw' || joint === 'pitch' || joint === 'roll';
    const q = node.quaternion;        // the exported pose is the starting value
    this.base = null;                 // roll keeps the direction of its axis
    this.value = { yaw: 2 * radToDeg(Math.atan2(q.y, q.w)), pitch: 2 * radToDeg(Math.atan2(q.z, q.w)), roll: 0,
      forward: node.position.x, up: node.position.y, left: -node.position.z }[joint];
    if (this.turns) this.value = wrap(this.value);
    this.goal = this.value;
    this.rest = this.value;
    if (joint === 'roll') this.base = node.quaternion.clone();
  }

  set(value) {
    this.value = value;
    const { node, type } = this;
    if (type === 'yaw') node.quaternion.setFromAxisAngle(UP, degToRad(value));
    else if (type === 'pitch') node.quaternion.setFromAxisAngle(RIGHT, degToRad(value));
    else if (type === 'roll') node.quaternion.copy(this.base).multiply(qr.setFromAxisAngle(AHEAD, degToRad(value)));
    else if (type === 'forward') node.position.x = value;
    else if (type === 'up') node.position.y = value;
    else node.position.z = -value;
    for (const joint of this.led) joint.set(clamp(value * joint.ratio, joint.min, joint.max));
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
function aimAt(node, target, stretch) {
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
