// Proving ground: live copies of three machines, in front of the parts, that follow the pointer.
import * as THREE from 'three';
import { findRigs, Elbow, Cartesian, Train, Path } from './rig.js';

// Closed loop: far side straight, near side with an S-bend.  [length] or [radius, degrees left]
export const TRACK = [[200], [80, 180], [100, 30], [100, -60], [100, 30], [80, 180]];
const TRAIN_SPEED = 14, TRAIN_ACCELERATION = 2.5;      // m/s, m/s2 (brisk: it is a demo)
const PANEL = 1.2;                                     // P.Track.Rail(length=1.2): short enough for any curve

/** Build the live items.  `find(prefix)` returns the exported node of a kit item. */
export function createMotion(find) {
  const band = new THREE.Group();
  band.name = 'Motion';
  const yard = new THREE.Group();
  yard.position.set(40, 0, -100);                      // far straight along world +Z, loop towards +X
  yard.rotation.y = -Math.PI / 2;
  band.add(yard);
  const machine = (name, parent, x, z, turn = 0) => {
    const node = find(name).clone(true);
    node.position.set(x, 0, z);
    node.rotation.y = turn;
    parent.add(node);
    band.updateMatrixWorld(true);
    return node;
  };

  // track
  const path = new Path(TRACK);
  const panels = Math.ceil(path.length / PANEL), panel = find('P.Track.Rail(length=1.2');
  for (let i = 0; i < panels; i++) {
    const p = path.at((i + 0.5) * path.length / panels), node = panel.clone(true);
    node.position.set(p.x, 0, p.z);
    node.rotation.y = p.heading;
    yard.add(node);
  }

  // The machines are children of `band`, which has kit axes; only the track is turned.
  const items = [];
  const add = (label, node, driver) => items.push({ name: `${label} (live)`, node, resting: true, ...driver });

  {
    const node = machine('V.Excavator.Tracked', band, 150, -125);
    const [rig] = findRigs(node), arm = new Elbow(rig);
    const goal = new THREE.Vector3();                  // set by aim() before the first step()
    let curl = false;
    add('V.Excavator.Tracked', node, {
      height: 0, minHeight: -5, maxHeight: 9,
      aim(target, { action }) { goal.copy(target); curl = action; },
      step(dt) {
        arm.solve(goal, curl ? -185 : -120);
        const moving = arm.step(dt);
        rig.updateFollowers();
        return moving;
      },
      status: () => `slew ${deg(arm.yaw)}  boom ${deg(arm.boom)}  stick ${deg(arm.stick)}  bucket ${deg(arm.bucket)}`,
    });
  }
  {
    const node = machine('V.Crane.STS', band, 104, -40);
    const [rig] = findRigs(node), crane = new Cartesian(rig, { min: 5, max: 75 });
    const goal = new THREE.Vector3();
    add('V.Crane.STS', node, {
      height: 12, minHeight: 0, maxHeight: 42,
      aim(target) { goal.copy(target); },
      step(dt) {
        crane.solve(goal);
        const moving = crane.step(dt);
        rig.updateFollowers();
        return moving;
      },
      status: () => `travel ${metres(crane.travel)}  trolley ${metres(crane.trolley)}  hoist ${metres(crane.hoist)}`,
    });
  }
  {
    const node = machine('V.Train', yard, 0, 0);
    node.position.y = 0.18;                            // top of rail
    const train = new Train(node, findRigs(node), path);
    let s = 60, goal = s, speed = 0;
    train.place(s);
    add('V.Train', node, {
      height: 0, minHeight: 0, maxHeight: 0,
      aim(target) {
        const p = yard.worldToLocal(target.clone());
        const L = path.length, d = path.nearest(p.x, p.z) - s;
        goal = s + d - L * Math.round(d / L);          // the short way round
      },
      step(dt) {
        const d = goal - s;
        // fastest speed that can still brake in the distance left
        const wanted = Math.sign(d) * Math.min(TRAIN_SPEED, Math.sqrt(2 * TRAIN_ACCELERATION * Math.abs(d)));
        const dv = TRAIN_ACCELERATION * dt;
        speed += THREE.MathUtils.clamp(wanted - speed, -dv, dv);
        s += speed * dt;
        const arrived = Math.abs(goal - s) < 0.05 && Math.abs(speed) < 0.6;
        if (arrived) speed = 0;
        train.place(s);
        return !arrived;
      },
      status: () => `${(speed * 3.6).toFixed(0)} km/h`,
    });
  }
  band.updateMatrixWorld(true);
  return { group: band, items };
}
const deg = (joint) => `${joint.value.toFixed(0)}°`;
const metres = (joint) => `${joint.value.toFixed(1)} m`;
