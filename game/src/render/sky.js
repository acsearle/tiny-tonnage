// Sun, moon, sky light and backdrop for an hour of the day.
import * as THREE from 'three';
import { clamp, lerp, smooth } from '../util.js';
import { shared } from '../kit.js';
import { overlayUniforms, withGBuffer } from './pipeline.js';

// [height of the sun in degrees, sun (or moon) colour, its strength, sky light from above, from below, its strength, backdrop top, bottom]
const KEYS = [
  [-20, '#c2d4ff', 1.75, '#7f97d0', '#4e5a80', 1.5, '#1b3160', '#46669a'],
  [-7, '#c2d4ff', 1.6, '#8c9cd2', '#5c5c80', 1.75, '#34497f', '#9a8fb8'],
  [-1.5, '#ff9c86', 0, '#c6b6dc', '#94788a', 2.3, '#6a86c0', '#f6b4ae'],
  [3, '#ffa365', 3.6, '#b0b8dc', '#8e7672', 1.9, '#80a6d8', '#ffc9a0'],
  [11, '#ffc27c', 4.7, '#b4c8e6', '#988670', 1.4, '#8fbfe8', '#ffe3bd'],
  [28, '#ffedd2', 3.7, '#c0d5ee', '#a29c82', 1.25, '#92c6ef', '#dff0f8'],
  [60, '#fff8ea', 3.4, '#ccdcee', '#aca891', 1.25, '#8fc8f2', '#e3f3fa'],
];
const HANDOVER = -1.5;                // degrees: here neither sun nor moon shines, and the light changes sides
const TABLE = -78;                    // height of the plane that the slab casts its soft shadow on
/** The colours of the backdrop, for things that mirror it. */
export const skyUniforms = { skyTop: { value: new THREE.Color() }, skyHorizon: { value: new THREE.Color() } };
const parsed = KEYS.map((k) => k.map((v) => (typeof v === 'string' ? new THREE.Color(v) : v)));

/** How fast the hour runs: slowly (x0.4) round sunrise and sunset, which are worth watching, a little faster for the rest.  A day stays a day. */
export function pace(hour) {
  const off = Math.abs((hour % 12) - 6);                        // hours to the nearest sunrise or sunset
  return 1 / (0.7 + (off < 2 ? 1.8 * Math.cos(off * Math.PI / 4) ** 2 : 0));
}

export class Sky {
  constructor(scene, renderer) {
    this.sun = new THREE.DirectionalLight();
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(4096, 4096);
    this.sun.shadow.intensity = 0.86;
    this.sun.shadow.normalBias = 0.05;
    this.sun.shadow.bias = -0.0003;
    this.fill = new THREE.HemisphereLight();
    scene.add(this.sun, this.sun.target, this.fill);
    scene.environment = environment(renderer);
    this.slab = { value: 256 };
    const backdrop = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), withGBuffer(new THREE.ShaderMaterial({ depthTest: false, depthWrite: false,
      uniforms: { ...skyUniforms, slab: this.slab, night: shared.night, light: overlayUniforms.sunDirection }, vertexShader: BACKDROP_VERTEX, fragmentShader: BACKDROP })));
    backdrop.renderOrder = -1;
    backdrop.frustumCulled = false;
    scene.add(backdrop);
    this.scene = scene;
    this.direction = new THREE.Vector3(0, 1, 0);
    this.night = 0;                   // 0 .. 1
  }

  /** Light the world for `hour` (0 .. 24). */
  update(hour) {
    const t = (hour - 6) / 24 * 2 * Math.PI;                      // sunrise at 6, highest at 12
    const elevation = Math.asin(Math.sin(t) * 0.93) * 180 / Math.PI;
    let i = 1;
    while (i < parsed.length - 1 && parsed[i][0] < elevation) i++;
    const a = parsed[i - 1], b = parsed[i], k = clamp((elevation - a[0]) / (b[0] - a[0]), 0, 1);
    const color = (n, out) => out.copy(a[n]).lerp(b[n], k), value = (n) => lerp(a[n], b[n], k);
    const { sun, fill } = this;
    color(1, sun.color);
    sun.intensity = value(2);
    color(3, fill.color); color(4, fill.groundColor);
    fill.intensity = value(5);
    color(6, skyUniforms.skyTop.value); color(7, skyUniforms.skyHorizon.value);
    this.scene.environmentIntensity = lerp(0.07, 0.42, smooth(-6, 20, elevation));
    this.night = smooth(5, -4, elevation);
    shared.night.value = this.night;
    // towards the light: never too low, for the sake of the shadows.  The moon stands opposite the sun.
    const up = elevation > HANDOVER, swing = up ? t : t + Math.PI;
    const y = Math.max(0.36, Math.abs(Math.sin(t)) * 0.93);
    this.direction.set(Math.cos(swing) * 0.75 + 0.1, y, 0.55 * Math.max(0.35, 1 - y * 0.4)).normalize();
    overlayUniforms.sunColor.value.copy(sun.color).multiplyScalar(sun.intensity);
    overlayUniforms.sunDirection.value.copy(this.direction);
    overlayUniforms.skyColor.value.copy(fill.color).multiplyScalar(fill.intensity);
  }

  /** Fit the shadow map round what the view shows. */
  fitShadow(view) {
    const { x, y, z, mpp, pitch } = view.now, { sun, direction } = this;
    const half = Math.max(view.width, view.height / Math.sin(pitch)) * mpp / 2;
    const r = clamp(half * 1.18 + 12, 25, view.limit * 1.5), step = 2 * r / sun.shadow.mapSize.x;
    // move in whole texels, or edges crawl
    const c = sun.shadow.camera;
    m.lookAt(direction, origin, up);
    p.set(x, y, z).applyMatrix4(inverse.copy(m).invert());
    p.x = Math.round(p.x / step) * step; p.y = Math.round(p.y / step) * step;
    p.applyMatrix4(m);
    sun.target.position.copy(p);
    sun.position.copy(p).addScaledVector(direction, 700);
    if (Math.abs(c.right - r) > r * 0.001) { c.left = c.bottom = -r; c.right = c.top = r; }
    c.near = 100; c.far = 1500;
    c.updateProjectionMatrix();
    sun.shadow.radius = clamp(0.35 / step, 1, 3);
  }
}

const BACKDROP_VERTEX = /* glsl */`
  varying float y;
  varying vec3 ray;
  void main() {
    y = position.y * 0.5 + 0.5;
    ray = transpose(mat3(viewMatrix)) * vec3(position.x / projectionMatrix[0][0], position.y / projectionMatrix[1][1], -1.0);
    gl_Position = vec4(position.xy, 1.0, 1.0);
  }`;
const BACKDROP = /* glsl */`
  uniform vec3 skyTop, skyHorizon, light;
  uniform float slab, night;
  varying float y;
  varying vec3 ray;
  float hash2(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
  void main() {
    vec3 c = mix(skyHorizon, skyTop, smoothstep(0.0, 1.0, y)), d = normalize(ray);
    if (night > 0.0) {                          // a few stars, fixed to the directions of the sky
      vec2 q = vec2(atan(d.z, d.x) * 60.0, asin(d.y) * 60.0), i = floor(q);
      float h = hash2(i), r = length(fract(q) - 0.2 - 0.6 * vec2(fract(h * 71.0), fract(h * 37.0)));
      c += night * step(0.90, h) * (0.15 + 0.6 * fract(h * 211.0)) * smoothstep(0.045, 0.015, r) * vec3(0.8, 0.9, 1.0) * smoothstep(0.25, 0.7, y);
    }
    if (ray.y < -0.01) {                        // the slab is a model on a table: a wide soft shadow under it
      vec2 at = cameraPosition.xz + ray.xz * (${TABLE.toFixed(1)} - cameraPosition.y) / ray.y;
      vec2 q = abs(at + light.xz * 30.0) - slab;
      float outside = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
      c *= mix(vec3(1.0), vec3(0.66, 0.75, 0.87), smoothstep(110.0, -70.0, outside));
    }
    gl_FragColor = vec4(c, 1.0);
  }`;

const m = new THREE.Matrix4(), inverse = new THREE.Matrix4(), p = new THREE.Vector3(), origin = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);

/** Soft sky to reflect in glass, water and steel. */
function environment(renderer) {
  const scene = new THREE.Scene();
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), new THREE.ShaderMaterial({ side: THREE.BackSide,
    vertexShader: 'varying vec3 d; void main() { d = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying vec3 d;
      void main() {
        vec3 n = normalize(d);
        vec3 c = mix(vec3(0.98, 0.98, 0.98), vec3(0.36, 0.55, 0.80), smoothstep(0.0, 0.7, n.y));
        c = mix(vec3(0.42, 0.46, 0.38), c, smoothstep(-0.08, 0.05, n.y));
        c += vec3(0.7) * smoothstep(0.55, 0.9, sin(n.x * 5.0 + 1.0) * sin(n.z * 4.0)) * smoothstep(0.1, 0.4, n.y);
        gl_FragColor = vec4(c, 1.0);
      }` })));
  const generator = new THREE.PMREMGenerator(renderer);
  const { texture } = generator.fromScene(scene, 0.02);
  generator.dispose();
  return texture;
}
