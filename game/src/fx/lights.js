// Lamps seen from afar: a small glow on every lamp of the pipeline at night, on beacons while they flash, and moths that circle
// the lamps in close views.  One instanced mesh of sprites, refilled each frame with what is in view.
import * as THREE from 'three';
import { smooth } from '../util.js';
import { shared } from '../kit.js';
import { overlayUniforms, OVERLAY_GLSL } from '../render/pipeline.js';

const MOST = 3000, STRIDE = 12, MOTHS = 4;
const found = new Map();

/** Beacons of a kit geometry: the middle of each lump of vertices in the slot `beacon`. */
function beaconsIn(kit, geometry) {
  if (found.has(geometry)) return found.get(geometry);
  const { position: p, slot } = kit.geometry(geometry).attributes, beacon = kit.slots.indexOf('beacon'), lumps = [];
  for (let i = 0; i < p.count; i++) {
    if (slot.getX(i) !== beacon) continue;
    let lump = lumps.find((l) => Math.hypot(l.x / l.n - p.getX(i), l.y / l.n - p.getY(i), l.z / l.n - p.getZ(i)) < 1.2);
    if (!lump) lumps.push(lump = { x: 0, y: 0, z: 0, n: 0 });
    lump.x += p.getX(i); lump.y += p.getY(i); lump.z += p.getZ(i); lump.n++;
  }
  const out = lumps.map((l) => new THREE.Vector3(l.x / l.n, l.y / l.n, l.z / l.n));
  found.set(geometry, out);
  return out;
}

export class Lights {
  constructor(game) {
    this.game = game;
    this.beacons = [];                // { node, at, tall, phase }
    this.data = new Float32Array(MOST * STRIDE);
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    this.buffer = new THREE.InstancedInterleavedBuffer(this.data, STRIDE).setUsage(THREE.DynamicDrawUsage);
    ['aAt', 'aColor', 'aMore'].forEach((name, i) => g.setAttribute(name, new THREE.InterleavedBufferAttribute(this.buffer, 4, 4 * i)));
    const mesh = this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader: FRAGMENT,
      uniforms: { ...overlayUniforms, real: shared.real }, transparent: true, depthTest: false, depthWrite: false, toneMapped: false, blending: THREE.AdditiveBlending }));
    mesh.frustumCulled = false;
    mesh.renderOrder = 6;
    game.pipeline.overlay.add(mesh);
  }

  use(actors) {
    this.beacons.length = 0;
    for (const { model } of actors) for (const { node, geometry, id } of model.parts) for (const at of beaconsIn(model.kit, geometry)) {
      this.beacons.push({ node, at, tall: model.tall, phase: (id * 0.618034) % 1 });
    }
  }

  update() {
    const { game, data } = this, { view, sky, pipeline } = game, { night } = sky, { mpp } = view.now;
    let n = 0;
    const put = (x, y, z, size, r, g, b, k, moth = 0, seed = 0) => {
      if (n === MOST) return;
      const i = n++ * STRIDE;
      data[i] = x; data[i + 1] = y; data[i + 2] = z; data[i + 3] = size;
      data[i + 4] = r * k; data[i + 5] = g * k; data[i + 6] = b * k; data[i + 7] = 1;
      data[i + 8] = moth; data[i + 9] = seed;
    };
    frustum.setFromProjectionMatrix(matrix.multiplyMatrices(view.camera.projectionMatrix, view.camera.matrixWorldInverse));
    const t = shared.real.value, dusk = smooth(0.15, 0.8, night);
    if (dusk > 0) {
      const eye = view.camera.position, near = smooth(0.09, 0.05, mpp), blink = 0.75 * dusk;
      for (const lamp of pipeline.lamps) {
        const p = lamp.position;
        if (!(lamp.on > 0) || !frustum.containsPoint(p)) continue;
        const [r, g, b] = lamp.color, top = Math.max(r, g, b) || 1, d = lamp.direction, away = Math.hypot(eye.x - p.x, eye.y - p.y, eye.z - p.z);
        const facing = lamp.cosOuter < -1 ? 0.7 : 0.35 + 0.65 * Math.max(0, (d.x * (eye.x - p.x) + d.y * (eye.y - p.y) + d.z * (eye.z - p.z)) / away);
        const size = Math.max(0.26 + 0.07 * Math.log2(1 + top / 100), 4.5 * mpp);
        put(p.x, p.y, p.z, size, r / top, g / top, b / top, blink * facing * lamp.on * 2.6);
        if (near > 0 && d.y < -0.3 && p.y - lamp.range < 40 && top > 300) for (let m = 0; m < MOTHS; m++) put(p.x, p.y - 0.25, p.z, Math.max(0.045, 1.4 * mpp), 1, 0.92, 0.75, 1.8 * near * dusk, 1, m * 1.7 + p.x);
      }
    }
    for (const { node, at, tall, phase } of this.beacons) {
      const wave = tall ? smooth(0.1, 0.8, Math.sin(t * 3 + phase)) : smooth(0.6, 0.95, Math.sin(t * 6 + 6.2832 * phase)), k = wave * (tall ? 0.10 + 0.9 * dusk : 0.22 + 0.78 * dusk);
      if (k < 0.02) continue;
      v.copy(at).applyMatrix4(node.matrixWorld);
      if (!frustum.containsPoint(v)) continue;
      put(v.x, v.y, v.z, Math.max(tall ? 1.3 : 0.75, 5 * mpp), 1, tall ? 0.09 : 0.42, tall ? 0.05 : 0.04, 1.5 * k);
    }
    this.mesh.visible = n > 0;
    this.mesh.geometry.instanceCount = n;
    if (n) { this.buffer.clearUpdateRanges(); this.buffer.addUpdateRange(0, n * STRIDE); this.buffer.needsUpdate = true; }
  }
}
const frustum = new THREE.Frustum(), matrix = new THREE.Matrix4(), v = new THREE.Vector3();

const VERTEX = /* glsl */`
  attribute vec4 aAt, aColor, aMore;   // place, size; colour; moth or not, seed
  uniform float real;
  varying vec2 vUv;
  varying vec3 vWorld;
  flat varying vec4 vColor;
  flat varying float vMoth;
  void main() {
    vec3 p = aAt.xyz;
    vUv = position.xy; vColor = aColor; vMoth = aMore.x;
    vec3 right = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]), up = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
    if (vMoth > 0.5) {
      float t = real * (1.6 + 0.4 * sin(aMore.y)) + aMore.y * 9.0;
      p += vec3(sin(t) + 0.4 * sin(2.7 * t), 0.5 * sin(1.7 * t + aMore.y), cos(1.1 * t) + 0.4 * sin(3.1 * t)) * (0.3 + 0.12 * sin(0.7 * t));
    } else p += normalize(cameraPosition - p) * 0.35;                      // out of its own housing
    vWorld = p;
    gl_Position = projectionMatrix * viewMatrix * vec4(p + (right * position.x + up * position.y) * aAt.w, 1.0);
    gl_Position.z = 0.0;
  }`;
const FRAGMENT = /* glsl */`
  ${OVERLAY_GLSL}
  varying vec2 vUv;
  varying vec3 vWorld;
  flat varying vec4 vColor;
  flat varying float vMoth;
  void main() {
    float r = length(vUv);
    if (r >= 1.0) discard;
    float glow = vMoth > 0.5 ? smoothstep(1.0, 0.2, r) : (1.0 - r) * (1.0 - r) * (0.4 + 2.8 * exp(-r * r * 20.0));
    gl_FragColor = vec4(vColor.rgb * glow * visibility(vWorld, 0.25), 1.0);
  }`;
