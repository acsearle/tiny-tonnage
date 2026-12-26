// Checks the solvers against the kit's own poses:  npm test   (needs out/gltf/mvk.glb)
import * as THREE from 'three';
import { readFileSync } from 'node:fs';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { findRigs, Elbow, Cartesian, Train, Path } from './src/rig.js';
import { TRACK } from './src/motion.js';
import { Lamp, volumeGeometry, volumePoint } from './src/lamps.js';

const file = readFileSync(new URL('../out/gltf/mvk.glb', import.meta.url));
const { scene } = await new GLTFLoader().parseAsync(file.buffer.slice(file.byteOffset, file.byteOffset + file.length), '');
scene.updateMatrixWorld(true);
const items = [];
scene.traverse((n) => { if (n.userData.name?.startsWith('show:')) items.push(n); });
const show = (name) => {
  const n = items.find((i) => i.userData.name.startsWith('show:' + name));
  if (!n) throw new Error('no ' + name);
  return n;
};
let failed = 0;
function check(what, value, limit, unit = 'm') {
  const ok = value <= limit;
  failed += !ok;
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}: ${value.toPrecision(3)} ${unit} (limit ${limit})`);
}
const world = (n) => new THREE.Vector3().setFromMatrixPosition(n.matrixWorld);
function snapshot(root) {
  const out = [], inv = root.matrixWorld.clone().invert(), m = new THREE.Matrix4();
  root.traverse((n) => {
    if (!n.isMesh) return;
    n.geometry.computeBoundingBox();
    const { min, max } = n.geometry.boundingBox;
    m.multiplyMatrices(inv, n.matrixWorld);
    const key = (n.userData.name || n.parent.userData.name).split(':').pop();
    out.push([key, [min, max].map((p) => p.clone().applyMatrix4(m))]);
  });
  return out;
}
/** Largest movement of any mesh's bounding corners between two snapshots, matched by name. */
function difference(a, b) {
  if (a.length !== b.length) return Infinity;
  const rest = new Map();
  for (const [k, p] of b) rest.set(k, [...(rest.get(k) ?? []), p]);
  return Math.max(...a.map(([k, p]) => {
    const all = rest.get(k) ?? [];
    return Math.min(...all.map((q) => Math.max(p[0].distanceTo(q[0]), p[1].distanceTo(q[1]))));
  }));
}

// ---- followers reproduce the pose Blender exported
for (const name of ['V.Excavator.Tracked', 'V.Excavator.Tracked(', 'V.Excavator.Mining', 'V.Crane.STS']) {
  const node = show(name), before = snapshot(node);
  const [rig] = findRigs(node);
  rig.updateFollowers();
  check(`${node.userData.name}: exported pose unchanged`, difference(before, snapshot(node)), 0.002);
}

// ---- posing one configuration like another gives the same machine: JS rig = Python rig
{
  const a = show('V.Excavator.Tracked').clone(true), b = show('V.Excavator.Tracked(');
  const [ra] = findRigs(a), [rb] = findRigs(b);
  for (const n in ra.joints) ra.joints[n].set(rb.joints[n].value);
  ra.updateFollowers();
  check('excavator dig pose moved to carry pose, against Blender', difference(snapshot(a), snapshot(b)), 0.002);
}

// ---- excavators: teeth on target wherever the joints allow it, cylinders within their stroke
for (const name of ['V.Excavator.Tracked', 'V.Excavator.Mining']) {
  const node = show(name).clone(true), [rig] = findRigs(node), arm = new Elbow(rig);
  const scale = arm.boom.node.getWorldScale(new THREE.Vector3()).x;
  let worst = 0, hit = 0, total = 0, stroke = 0, link = 0;
  const range = {};
  for (let r = 4; r <= 11; r += 0.25) for (let h = -4; h <= 4; h += 0.5) for (const az of [0, 100, 215]) {
    const t = new THREE.Vector3(r * scale, h * scale, 0).applyAxisAngle(new THREE.Vector3(0, 1, 0), az * Math.PI / 180)
      .add(world(node));
    arm.solve(t, -120);
    for (const j of Object.values(rig.joints)) j.set(j.goal);
    rig.updateFollowers();
    total++;
    const { L1, L2, L3 } = arm;
    const foot = world(arm.boom.node);
    // strictly inside the limits means the target is reachable, so the error must vanish
    const free = [arm.boom, arm.stick, arm.bucket].every((j) => j.value > j.min + 1e-6 && j.value < j.max - 1e-6)
      && t.distanceTo(foot) < (L1 + L2 + L3) * scale;
    if (free) { hit++; worst = Math.max(worst, world(arm.tip).distanceTo(t)); }
    for (const ram of ['ram_boom', 'ram_stick', 'ram_bucket']) {
      const b = rig.node(ram + '_barrel'), rod = rig.node(ram + '_rod'), d = world(b).distanceTo(world(rod)) / scale;
      const len = (n) => { let x = 0; n.traverse((m) => { if (m.isMesh) { m.geometry.computeBoundingBox(); x = Math.max(x, m.geometry.boundingBox.max.x); } }); return x; };
      range[ram] = [Math.min(range[ram]?.[0] ?? 99, d), Math.max(range[ram]?.[1] ?? 0, d)];
      stroke = Math.max(stroke, d - len(b) - len(rod));      // > 0: rod has left the barrel
      stroke = Math.max(stroke, len(rod) - d - 0.15);        // > 0: rod sticks out behind the barrel
    }
    const knee = world(rig.node('knee')), li = JSON.parse(rig.node('knee').userData.mvk).circles;
    for (const [n, L] of li) link = Math.max(link, Math.abs(world(rig.node(n)).distanceTo(knee) / scale - L));
  }
  check(`${name}: teeth to target (${hit} reachable of ${total})`, worst, 0.001);
  check(`${name}: too few reachable targets`, Math.max(0, 200 - hit), 0, '');
  check(`${name}: linkage lengths`, link, 0.001);
  check(`${name}: cylinder out of stroke`, stroke, 0);
}

// ---- crane: load on target, ropes meet the spreader, load rides along
{
  const node = new THREE.Group().add(show("V.Crane.STS").clone(true)).children[0], [rig] = findRigs(node), home = -node.position.z;
  node.position.y = 0;                                     // rail level, instead of resting on its wheel flanges
  const crane = new Cartesian(rig, { min: home - 30, max: home + 30 });
  let load = 0, rope = 0;
  let container, cab, drift = 0;
  rig.node('trolley').traverse((n) => { if (n.userData.name === 'V.Crane.STS:cab') cab = n; });
  const seat = world(cab).sub(world(rig.node('trolley')));
  rig.node('spreader').traverse((n) => { if (n.userData.name?.endsWith(':container')) container = n; });
  for (const x of [-20, 0, 40, 65]) for (const y of [0, 12, 40]) for (const z of [-25, 0, 25]) {
    const t = new THREE.Vector3(x, y, z).add(world(node).setZ(-home).setY(0));
    crane.solve(t);
    for (const j of [crane.travel, crane.trolley, crane.hoist]) j.set(j.goal);
    rig.updateFollowers();
    load = Math.max(load, world(container).distanceTo(t));   // a container's origin is its underside
    drift = Math.max(drift, world(cab).sub(world(rig.node('trolley'))).distanceTo(seat));
    for (let i = 0; i < 8; i++) {
      const end = new THREE.Vector3(1, 0, 0).applyMatrix4(rig.node('rope_' + i).matrixWorld);
      rope = Math.max(rope, end.distanceTo(world(rig.node('rope_end_' + i))));
    }
  }
  check('crane: load to target', load, 0.001);
  check('crane: cab drift from trolley', drift, 0.001);
  check('crane: rope ends to spreader', rope, 0.001);
}

// ---- train
{
  const path = new Path(TRACK);
  const { x, z, heading } = path.end;
  check('track closes', Math.hypot(x, z) + Math.abs(heading - 2 * Math.PI), 1e-6);
  for (const name of ['V.Train', 'V.Train(']) {
    const node = new THREE.Group().add(show(name).clone(true)).children[0], train = new Train(node, findRigs(node), path);
    let off = 0, gap = 0, turn = 0, slide = 0;
    const rest = train.cars.map((c) => c.couplers.map((k) => Math.abs(k.node.position.x)));
    for (let s = 0; s < path.length; s += 1.7) {
      train.place(s);
      for (const [i, car] of train.cars.entries()) {
        for (const p of [car.front, car.rear]) {
          const w = p.getWorldPosition(new THREE.Vector3()), q = path.at(path.nearest(w.x, w.z));
          off = Math.max(off, Math.hypot(q.x - w.x, q.z - w.z));
          turn = Math.max(turn, Math.abs(p.rotation.y) * 180 / Math.PI);
        }
        if (i) gap = Math.max(gap, world(car.couplers[0].node).distanceTo(world(train.cars[i - 1].couplers[1].node)));
        car.couplers.forEach((k, j) => { slide = Math.max(slide, Math.abs(Math.hypot(k.node.position.x - k.striker, k.node.position.z) - k.shank)); });
      }
    }
    check(`${node.userData.name}: bogie pivots off the track`, off, 0.02);
    check(`${node.userData.name}: coupler faces apart`, gap, 0.001);
    check(`${node.userData.name}: coupler slides on its shank`, slide, 0.15);
    check(`${node.userData.name}: bogie turn`, turn, 10, 'deg');
  }
}

// ---- lights
{
  const lights = [];
  scene.traverse((n) => { if (n.isLight) lights.push(n); });
  const lamps = lights.map((l) => new Lamp(l));
  check('lights without a range', lamps.filter((l) => !(l.range > 0 && l.range <= 400)).length, 0, '');

  // the volume drawn for a lamp, and its culling sphere, contain everything the lamp can light
  const kinds = new Map(lamps.map((l) => [`${l.angle} ${l.range}`, l]));
  const { position, index } = volumeGeometry();
  let outside = 0, unseen = 0;
  const [a, b, c] = [0, 0, 0].map(() => new THREE.Vector3()), plane = new THREE.Plane(), p = new THREE.Vector3();
  for (const lamp of kinds.values()) {
    const at = (i, v) => v.fromArray(volumePoint(...position.subarray(3 * i, 3 * i + 3), lamp.angle, lamp.range));
    const planes = [];
    for (let i = 0; i < index.length; i += 3) {
      at(index[i], a); at(index[i + 1], b); at(index[i + 2], c);
      if (new THREE.Triangle(a, b, c).getArea() > 1e-6) planes.push(plane.setFromCoplanarPoints(a, b, c).clone());
    }
    const x = new THREE.Vector3(0, 1, 0).cross(lamp.direction).normalize();
    if (x.lengthSq() < 0.5) x.set(1, 0, 0);
    const y = lamp.direction.clone().cross(x);
    for (let polar = 0; polar <= 24; polar++) for (let turn = 0; turn < 48; turn++) {    // the far edge of the light
      const t = lamp.angle * polar / 24, s = 2 * Math.PI * turn / 48;
      p.set(Math.sin(t) * Math.cos(s), Math.sin(t) * Math.sin(s), Math.cos(t)).multiplyScalar(lamp.range);
      for (const q of planes) outside = Math.max(outside, q.distanceToPoint(p));
      const w = lamp.position.clone().addScaledVector(x, p.x).addScaledVector(y, p.y).addScaledVector(lamp.direction, p.z);
      unseen = Math.max(unseen, w.distanceTo(lamp.bounds.center) - lamp.bounds.radius);
    }
  }
  check(`light volumes: lit points outside (${kinds.size} shapes)`, outside, 1e-3);
  check('light bounds: lit points outside', unseen, 1e-3);

  // headlights point ahead and slightly down, from the front of the vehicle
  const truck = show('V.Truck.Mixer'), box = new THREE.Box3().setFromObject(truck);
  const heads = lights.filter((l) => l.userData.name.includes('light.head_') && box.distanceToPoint(world(l)) < 0.2)
    .map((l) => new Lamp(l));
  check('V.Truck.Mixer: headlights missing', Math.abs(heads.length - 2), 0, '');
  check('V.Truck.Mixer: headlight aim error', Math.max(...heads.map((l) => THREE.MathUtils.radToDeg(
    l.direction.angleTo(new THREE.Vector3(1, -Math.tan(4 * Math.PI / 180), 0))))), 0.01, 'deg');
  check('V.Truck.Mixer: headlights behind the bumper', Math.max(...heads.map((l) => box.max.x - l.position.x)), 0.1);

  // lights on moving parts move with them
  const crane = show('V.Crane.STS').clone(true), [rig] = findRigs(crane);
  let flood;
  crane.traverse((n) => { if (n.isLight && n.userData.name.includes('Trolley.Crane')) flood = n; });
  const before = world(flood);
  rig.joints.trolley.set(rig.joints.trolley.value - 10);
  crane.updateMatrixWorld(true);
  check('V.Crane.STS: trolley light left behind', Math.abs(before.distanceTo(world(flood)) - 10), 1e-3);
}
console.log(failed ? `${failed} failed` : 'all passed');
process.exit(failed ? 1 : 0);
