// The camera: a drone looking down at a point on the ground.  Everything eases towards its goal.
import * as THREE from 'three';
import { clamp, wrap } from '../util.js';

export const ISO_PITCH = Math.asin(1 / Math.sqrt(3));          // down the cube diagonal
const EASE = 9;                       // per second

export class View {
  constructor() {
    this.camera = new THREE.PerspectiveCamera(14, 1, 1, 5000);
    // x, z: ground point in the middle of the screen; mpp: metres per CSS pixel there; angles in radians
    this.now = { x: 0, y: 0, z: 0, mpp: 0.12, azimuth: Math.PI / 4, pitch: ISO_PITCH, fov: 14 };
    this.goal = { ...this.now };
    this.width = this.height = 1;
    this.limit = 256;
    this.sliding = false;             // moved by hand: the goal slides along the line of sight to the ground, which leaves the picture as it is
  }

  resize(width, height) { this.width = width; this.height = height; }

  /** Jump there without easing. */
  set(values) { Object.assign(this.goal, values); this.#limit(); Object.assign(this.now, this.goal); }

  #limit() {
    const g = this.goal;
    g.x = clamp(g.x, -this.limit, this.limit);
    g.z = clamp(g.z, -this.limit, this.limit);
    g.mpp = clamp(g.mpp, 0.012, 1.4);
    g.pitch = clamp(g.pitch, 0.18, 1.45);
    g.fov = clamp(g.fov, 1, 50);      // 1 = isometric for all practical purposes
  }

  /** Move by CSS pixels, as if dragging the ground. */
  pan(dx, dy) {
    const { azimuth: a, pitch, mpp } = this.now, k = dy / Math.sin(pitch);
    this.goal.x += (-dx * Math.sin(a) - k * Math.cos(a)) * mpp;
    this.goal.z += (dx * Math.cos(a) - k * Math.sin(a)) * mpp;
    this.sliding = true;
    this.#limit();
  }

  /** Zoom about a point on the ground (or the middle). */
  zoom(factor, about) {
    const before = this.goal.mpp;
    this.goal.mpp *= factor;
    this.#limit();
    const k = 1 - this.goal.mpp / before;
    if (about) { for (const key of ['x', 'y', 'z']) this.goal[key] += (about[key] - this.goal[key]) * k; this.sliding = true; }
    this.#limit();
  }

  /** ground(x, z): height of what is seen there. */
  update(dt, ground) {
    const { now, goal, camera } = this, k = 1 - Math.exp(-EASE * dt), level = (x, z) => clamp(ground(x, z), -30, 40);
    if (this.sliding) {
      this.sliding = false;
      const { x, y, z } = goal, flat = 1 / Math.tan(goal.pitch), u = Math.cos(goal.azimuth) * flat, v = Math.sin(goal.azimuth) * flat;
      const over = (t) => y + t - level(x + u * t, z + v * t);
      let t = Math.max(y, 40) - y;                                                   // height along the line of sight: down to what is seen first
      while (y + t > -30 && over(t) > 0) t--;
      t += 1 - over(t + 1) / (over(t + 1) - over(t) || 1);
      goal.x += u * t; goal.z += v * t;
      goal.mpp -= t / Math.sin(goal.pitch) * 2 * Math.tan(THREE.MathUtils.degToRad(goal.fov) / 2) / this.height;      // the drone stays where it is
      this.#limit();
    }
    goal.y = level(goal.x, goal.z);
    for (const key of ['x', 'y', 'z', 'pitch', 'fov']) now[key] += (goal[key] - now[key]) * k;
    now.mpp *= (goal.mpp / now.mpp) ** k;
    now.azimuth += wrap(goal.azimuth - now.azimuth) * k;
    const tall = now.mpp * this.height, distance = tall / 2 / Math.tan(THREE.MathUtils.degToRad(now.fov) / 2);
    this.distance = distance;
    const { azimuth: a, pitch: p } = now;
    camera.fov = now.fov;
    camera.aspect = this.width / this.height;
    camera.position.set(now.x + distance * Math.cos(p) * Math.cos(a), now.y + distance * Math.sin(p), now.z + distance * Math.cos(p) * Math.sin(a));
    camera.lookAt(now.x, now.y, now.z);
    const reach = 260 + tall * 1.6;
    camera.near = Math.max(0.5, distance - reach);
    camera.far = distance + reach * 2 + this.limit * 2;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld(true);
  }

  /** Ray through a CSS pixel. */
  ray(x, y, raycaster) {
    raycaster.setFromCamera(ndc.set(x / this.width * 2 - 1, 1 - y / this.height * 2), this.camera);
    return raycaster;
  }
}
const ndc = new THREE.Vector2();
