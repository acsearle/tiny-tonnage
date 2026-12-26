// One placed copy of a kit item: a tree of nodes, drawn as instances in the kit's batch.
import * as THREE from 'three';
import { Rig } from './rig.js';

const HIDDEN = new THREE.Matrix4().makeScale(0, 0, 0);
const hiddenNodes = (node) => { for (let n = node; n; n = n.parent) if (!n.visible) return true; return false; };

export class Model {
  /** `spec`: a kit item, e.g. "V.HaulTruck(load=1)".  Its nodes are Object3Ds; `root` is where it stands. */
  constructor(kit, spec, scheme) {
    this.kit = kit;
    this.spec = spec;
    this.scheme = scheme;
    const item = this.item = kit.item(spec);
    this.nodes = item.nodes.map((n) => {
      const node = new THREE.Object3D();
      node.name = n.name;
      node.matrixAutoUpdate = true;
      node.position.fromArray(n.t);
      if (n.q) node.quaternion.fromArray(n.q);
      if (n.s) node.scale.fromArray(n.s);
      if (n.rec) node.userData.rec = n.rec;
      return node;
    });
    item.nodes.forEach((n, i) => { if (n.parent !== undefined) this.nodes[n.parent].add(this.nodes[i]); });
    this.root = this.nodes[0];
    this.wheels = [];                 // { node, radius }
    this.knuckles = [];
    item.nodes.forEach((n, i) => {
      if (n.kind === 'wheel') this.wheels.push({ node: this.nodes[i], radius: n.radius });
      if (n.kind === 'steer') this.knuckles.push(this.nodes[i]);
    });
    this.rig = item.nodes.length > 1 ? new Rig(this.root, item.nodes[0].rec?.solvers) : null;
    this.joints = this.rig?.joints ?? {};
    this.points = this.rig?.nodes ?? {};              // rigged nodes by name, joints included
    this.parts = [];                                  // { node, geometry, id }
    item.nodes.forEach((n, i) => {
      if (n.geo !== undefined) this.parts.push({ node: this.nodes[i], geometry: n.geo, id: kit.instance(n.geo, scheme) });
    });
    this.lamps = item.lights.map((l) => new Lamp(l, this.nodes[l.node]));
    this.size = new THREE.Vector3().subVectors(new THREE.Vector3(...item.max), new THREE.Vector3(...item.min));
    this.marked = false;
    this.tall = item.max[1] > 25.5;                   // its beacons are obstruction lights: red
    if (this.tall) this.paint(scheme);
  }

  /** Copy the pose of the nodes to the batch.  Call after moving anything.  `followers`: rams, ropes and links too. */
  sync(followers = true) {
    if (followers && this.rig && (this.rig.circles.length || this.rig.aims.length)) this.rig.updateFollowers();
    this.root.updateMatrixWorld(true);
    const { batch } = this.kit;
    for (const { node, id } of this.parts) batch.setMatrixAt(id, hiddenNodes(node) ? HIDDEN : node.matrixWorld);
    for (const lamp of this.lamps) lamp.update();
  }

  paint(scheme, mark = this.marked) {
    this.scheme = scheme;
    this.marked = mark;
    for (const { id } of this.parts) this.kit.paint(id, scheme, mark, this.tall);
  }

  mark(on) { if (on !== this.marked) this.paint(this.scheme, on); }

  dispose() {
    for (const { id } of this.parts) this.kit.batch.deleteInstance(id);
    this.parts = [];
    this.lamps = [];
  }

  /** World position of a rigged point, e.g. 'tip' or 'smoke'. */
  point(name, out = new THREE.Vector3()) {
    const node = this.points[name];
    return node ? out.setFromMatrixPosition(node.matrixWorld) : null;
  }

  /** Nearest hit of a world-space ray, as a distance, or Infinity. */
  raycast(raycaster) {
    let best = Infinity;
    for (const { node, geometry } of this.parts) {
      if (hiddenNodes(node)) continue;
      const g = this.kit.geometry(geometry);
      inverse.copy(node.matrixWorld).invert();
      ray.copy(raycaster.ray).applyMatrix4(inverse);          // direction keeps its scale: t is a world distance
      const { x, y, z } = ray.direction, k = Math.hypot(x, y, z);
      ray.direction.divideScalar(k);
      if (!ray.intersectBox(g.boundingBox, hit)) continue;
      const p = g.attributes.position, index = g.index.array;
      for (let i = 0; i < index.length; i += 3) {
        a.fromBufferAttribute(p, index[i]); b.fromBufferAttribute(p, index[i + 1]); c.fromBufferAttribute(p, index[i + 2]);
        if (ray.intersectTriangle(a, b, c, true, hit)) best = Math.min(best, hit.distanceTo(ray.origin) / k);
      }
    }
    return best;
  }
}
const inverse = new THREE.Matrix4(), ray = new THREE.Ray(), hit = new THREE.Vector3();
const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();

/** A light of the kit, in the form that render/pipeline.js draws. */
export class Lamp {
  constructor(light, node) {
    this.node = node;
    this.local = new THREE.Vector3(...light.at);
    this.localDirection = new THREE.Vector3(...(light.dir ?? [0, -1, 0]));
    this.range = light.range;
    this.angle = light.angle ?? Math.PI;
    this.cosOuter = light.angle ? Math.cos(light.angle) : -2;                      // -2, -1: always inside the cone
    this.cosInner = light.angle ? Math.cos(light.core) : -1;
    this.color = light.color.map((x) => x * light.cd);
    this.position = new THREE.Vector3();
    this.direction = new THREE.Vector3();
    this.center = new THREE.Vector3();
    const cos = Math.cos(this.angle), r = this.range;                              // smallest sphere round the cone
    [this.offset, this.radius] = this.angle >= Math.PI / 2 ? [0, r] : cos > Math.SQRT1_2 ? [r / (2 * cos), r / (2 * cos)] : [r * cos, r * Math.sin(this.angle)];
    this.on = 1;                      // brightness factor, for flicker
  }

  update() {
    const m = this.node.matrixWorld;
    this.position.copy(this.local).applyMatrix4(m);
    this.direction.copy(this.localDirection).transformDirection(m);
    this.center.copy(this.position).addScaledVector(this.direction, this.offset);
  }
}
