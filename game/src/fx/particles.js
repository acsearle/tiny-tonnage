// Smoke, dust, water, sparks, flames, leaves and rings on the ground: one instanced mesh in the overlay.
//
// A particle is written once, when it is born; the vertex shader knows where it is at any later time.  So a particle costs no
// script while it lives, may be born in the past (a chimney that comes into view has its plume at once) or a little in the
// future (a burst that lasts).  The buffer is two rings, one for what is soon gone (water, flames) and one for smoke and dust: the
// newest takes the place of the oldest.  When that one is still alive in the second ring, `density` goes down, and all sources give less.
//
// Three clocks: WORLD (stands still when the game is paused, runs with the time-lapse), REAL (answers to the player's hand) and
// AIR (stops with the world, but runs only a little faster in the time-lapse: flames, falling water, wings).
import * as THREE from 'three';
import { overlayUniforms, OVERLAY_GLSL } from '../render/pipeline.js';
import { noiseUniform } from '../render/noise.js';
import { windFrom } from '../brains/spin.js';

export const PUFF = 0, DROP = 1, LEAF = 2, FLAME = 3, FLY = 4, DUST = 5, RING = 6, HAND = 7;
export const WORLD = 0, REAL = 1, AIR = 2;
const COUNT = 6000, STRIDE = 20, EPOCH = 2048;
const PINNED = 1;                     // the first slots are not part of a ring
const BRIEF = 3;                      // seconds of life that count as soon gone

/** The clocks and the wind, for all the effects; index.js keeps them.  `wind`: m/s, where it blows to. */
export const air = { times: { value: new THREE.Vector3() }, wind: { value: new THREE.Vector3(2, 0, 0) }, seconds: 0 };

export function blow(world) {
  const from = windFrom(world), v = 2.6 + 0.6 * Math.sin(world / 23);
  air.wind.value.set(-Math.cos(from) * v, 0, Math.sin(from) * v);
}

export class Particles {
  constructor(overlay) {
    this.data = new Float32Array(COUNT * STRIDE);
    for (let i = 0; i < COUNT; i++) this.data[i * STRIDE + 3] = -1e9;
    this.rings = [[PINNED, 2000], [2000, COUNT]].map(([from, to]) => ({ from, to, next: from, first: from }));       // first: not yet sent to the GPU
    this.density = 1;
    this.origin = [0, 0, 0];          // the zero of each clock moves on, or the numbers would grow too coarse
    this.now = [0, 0, 0];
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    const buffer = this.buffer = new THREE.InstancedInterleavedBuffer(this.data, STRIDE).setUsage(THREE.DynamicDrawUsage);
    ['aBirth', 'aMove', 'aShape', 'aColor', 'aKind'].forEach((name, i) => g.setAttribute(name, new THREE.InterleavedBufferAttribute(buffer, 4, 4 * i)));
    g.instanceCount = COUNT;
    const mesh = this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader: FRAGMENT,
      uniforms: { ...overlayUniforms, tNoise: noiseUniform, times: air.times, wind: air.wind },
      transparent: true, depthTest: false, depthWrite: false, toneMapped: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor }));
    mesh.frustumCulled = false;
    mesh.renderOrder = 5;
    overlay.add(mesh);
  }

  /** Another world: nothing of the old one hangs in the air. */
  clear() {
    for (let i = 0; i < COUNT; i++) this.data[i * STRIDE + 3] = -1e9;
    this.density = 1;
    this.#touch(0, COUNT);
  }

  /** Before anything is born in this frame.  Clocks in seconds. */
  begin(world, real, dt) {
    const { now, origin, data } = this, clocks = [world, real, air.seconds];
    for (let c = 0; c < 3; c++) {
      if (clocks[c] - origin[c] > EPOCH) {
        origin[c] += EPOCH;
        for (let i = 0; i < COUNT; i++) if (data[i * STRIDE + 19] === c) data[i * STRIDE + 3] -= EPOCH;
        this.buffer.addUpdateRange(0, data.length);
        this.buffer.needsUpdate = true;
      }
      now[c] = clocks[c] - origin[c];
    }
    air.times.value.fromArray(now);
    this.density = Math.min(1, this.density + 0.06 * dt);
  }

  /** drag: per second;  lift: m/s2 upwards;  colour linear, above 1 it shines;  windy: how much it goes with the wind;
   *  age: seconds since its birth, negative: later. */
  add(kind, clock, age, life, x, y, z, vx, vy, vz, size0, size1, drag, lift, r, g, b, alpha, windy) {
    const ring = this.rings[life < BRIEF ? 0 : 1], k = ring.next * STRIDE, d = this.data;
    if (life >= BRIEF && d[k + 3] + d[k + 7] > this.now[d[k + 19]]) this.density = Math.max(0.15, this.density - 0.002);
    this.#write(k, kind, clock, age, life, x, y, z, vx, vy, vz, size0, size1, drag, lift, r, g, b, alpha, windy);
    if (++ring.next === ring.to) { this.#touch(ring.first, ring.to); ring.next = ring.first = ring.from; }
  }

  /** A mark on the ground, a box like in ring(), in a slot of its own; it stays until it is written again. */
  pin(slot, kind, x, y, z, h, a, b, corner, r, g, bl, alpha) {
    this.#write(slot * STRIDE, kind, REAL, 0, alpha > 0 ? 1e6 : 0, x, y, z, a, b, h, 0, 1.6, 1, corner, r, g, bl, alpha, 0);
    this.data[slot * STRIDE + 3] = 0;
    this.#touch(slot, slot + 1);
  }

  /** A soft line on the ground round a box of half-lengths a, b turned by h with round corners, that grows by `reach` metres and fades. */
  ring(x, y, z, h, a, b, corner, reach, thick, life, r, g, bl, alpha, delay = 0) {
    this.add(RING, REAL, -delay, life, x, y, z, a, b, h, thick, reach, 1, corner, r, g, bl, alpha, 0);
  }

  #write(k, kind, clock, age, life, x, y, z, vx, vy, vz, size0, size1, drag, lift, r, g, b, alpha, windy) {
    const d = this.data;
    d[k] = x; d[k + 1] = y; d[k + 2] = z; d[k + 3] = this.now[clock] - age;
    d[k + 4] = vx; d[k + 5] = vy; d[k + 6] = vz; d[k + 7] = life;
    d[k + 8] = size0; d[k + 9] = size1; d[k + 10] = Math.max(0.01, drag); d[k + 11] = lift;
    d[k + 12] = r; d[k + 13] = g; d[k + 14] = b; d[k + 15] = alpha;
    d[k + 16] = kind; d[k + 17] = Math.random(); d[k + 18] = windy; d[k + 19] = clock;
  }
  #touch(from, to) {
    if (to <= from) return;
    this.buffer.addUpdateRange(from * STRIDE, (to - from) * STRIDE);
    this.buffer.needsUpdate = true;
  }

  /** After everything was born. */
  end() { for (const ring of this.rings) { this.#touch(ring.first, ring.next); ring.first = ring.next; } }

  get alive() {
    let n = 0;
    for (let k = 0; k < this.data.length; k += STRIDE) { const age = this.now[this.data[k + 19]] - this.data[k + 3]; if (age >= 0 && age < this.data[k + 7]) n++; }
    return n;
  }
}

const VERTEX = /* glsl */`
  attribute vec4 aBirth, aMove, aShape, aColor, aKind;
  uniform vec3 times, wind;
  varying vec2 vUv;
  varying vec3 vWorld;
  flat varying vec4 vColor, vBox;     // vBox: decals only: half-lengths, heading, how far out of it the line is
  flat varying vec3 vCentre, vAxis;   // centre; size, seed, age 0..1
  flat varying int vKind;
  void main() {
    int kind = int(aKind.x + 0.5), clock = int(aKind.w + 0.5);
    float age = times[clock] - aBirth.w, t = age / aMove.w, seed = aKind.y;
    if (age < 0.0 || age >= aMove.w || aColor.a <= 0.0) { gl_Position = vec4(0.0, 0.0, 2.0, 1.0); return; }
    vec3 right = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]), up = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
    vec3 p = aBirth.xyz;
    vec2 q = position.xy;
    float size, alpha = aColor.a;
    vKind = kind; vUv = q; vColor = aColor; vBox = vec4(0.0);
    if (kind >= ${RING}) {                                  // lies on the ground: aMove is a box
      float far = kind == ${RING} ? aShape.y * (1.0 - pow(1.0 - t, 2.5)) : 0.0;
      size = length(aMove.xy) + aShape.y * 1.2 + 0.5;
      vBox = vec4(aMove.xy - aShape.w, aMove.z, far + aShape.w);
      if (kind == ${RING}) alpha *= pow(1.0 - t, 1.5) * smoothstep(0.0, 0.08, t);
      vAxis = vec3(aShape.x, seed, t);
      p += (right * q.x + up * q.y) * size;
    } else {
      float k = aShape.z, e = (1.0 - exp(-k * age)) / k, late = age - e;
      vec3 v = aMove.xyz * exp(-k * age) + (wind * aKind.z + vec3(0.0, aShape.w / k, 0.0)) * (1.0 - exp(-k * age));
      p += aMove.xyz * e + wind * (aKind.z * late) + vec3(0.0, aShape.w / k * late, 0.0);
      size = mix(aShape.x, aShape.y, 1.0 - pow(1.0 - t, 1.7));
      vec4 r = fract(seed * vec4(17.3, 41.7, 93.1, 7.7)) * 6.2832;
      float shown = size * projectionMatrix[1][1] / -(viewMatrix * vec4(p, 1.0)).z;         // 1: from the middle to the edge of the screen
      if (kind == ${PUFF} || kind == ${DUST}) {
        p += 0.35 * size * t * vec3(sin(age * 0.9 + r.x), 0.5 * sin(age * 0.7 + r.y), cos(age * 0.8 + r.z));
        alpha *= smoothstep(0.0, 0.07, t) * pow(1.0 - t, 1.25);
        alpha *= mix(1.0, 0.3, smoothstep(0.3, 1.0, shown));                                 // a plume right before the eye is only a haze
      } else if (kind == ${DROP}) {                         // drawn out along its way
        vec2 way = vec2(dot(v, right), dot(v, up));
        float l = length(way);
        way = l > 0.01 ? way / l : vec2(0.0, 1.0);
        q = way * q.x * (1.0 + min(l * 0.035 / size, 6.0)) + vec2(-way.y, way.x) * q.y;
        alpha *= smoothstep(0.0, 0.05, t) * smoothstep(1.0, 0.75, t) * (1.0 - 0.85 * smoothstep(0.008, 0.02, shown));
      } else if (kind == ${LEAF}) {
        p += vec3(sin(age * 1.7 + r.x), 0.25 * sin(age * 3.4 + r.x), cos(age * 1.3 + r.y)) * 0.5;
        float a = age * 2.0 + r.z;
        q = mat2(cos(a), sin(a), -sin(a), cos(a)) * vec2(q.x, q.y * (0.25 + 0.6 * abs(sin(age * 2.6 + r.w))));
        alpha *= smoothstep(0.0, 0.05, t) * smoothstep(1.0, 0.8, t);
      } else if (kind == ${FLAME}) {
        p.xz += 0.35 * aShape.x * vec2(sin(age * 9.0 + r.x), cos(age * 8.0 + r.y)) * t;
        q.y *= 1.35;
        alpha *= smoothstep(0.0, 0.12, t) * (1.0 - t);
      } else {                                              // firefly
        p += vec3(sin(age * 0.9 + r.x) + 0.5 * sin(age * 2.1 + r.y), 0.4 * sin(age * 1.3 + r.z), cos(age * 0.8 + r.w) + 0.5 * cos(age * 1.9 + r.x)) * 0.9;
        alpha *= pow(max(0.0, sin(age * 2.2 + r.y)), 3.0) * smoothstep(0.0, 0.1, t) * smoothstep(1.0, 0.9, t);
      }
      vAxis = vec3(size, seed, t);
      p += (right * q.x + up * q.y) * size;
    }
    vColor.a = alpha;
    vCentre = aBirth.xyz;
    vWorld = p;
    gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
    gl_Position.z = 0.0;              // no depth test: never clip
  }`;

const FRAGMENT = /* glsl */`
  ${OVERLAY_GLSL}
  uniform sampler2D tNoise;
  varying vec2 vUv;
  varying vec3 vWorld;
  flat varying vec4 vColor, vBox;
  flat varying vec3 vCentre, vAxis;
  flat varying int vKind;
  void main() {
    float r = length(vUv), size = vAxis.x, seed = vAxis.y, t = vAxis.z;
    vec3 sun = sunColor / 3.14159, sky = skyColor / 3.14159;
    if (vKind >= ${RING}) {
      vec3 p = behind(), d = p - vCentre;
      if (abs(d.y) > (vKind == ${RING} ? 0.9 : 1.6)) discard;
      float c = cos(vBox.z), s = sin(vBox.z);
      vec2 q = abs(vec2(c * d.x - s * d.z, s * d.x + c * d.z)) - vBox.xy;
      float out2 = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - vBox.w, a;
      if (vKind == ${RING}) {
        float x = out2 / size, n = texture2D(tNoise, p.xz / 7.0 + seed).r;
        a = exp(-x * x * (x > 0.0 ? 3.0 : 0.6)) * (0.65 + 0.7 * n);
      } else {
        float px = fwidth(out2);
        a = 0.5 * smoothstep(1.6, 0.0, out2) * step(0.0, out2) + 0.10 * step(out2, 0.0) + smoothstep(0.10 + px, 0.10, abs(out2 - 0.35));
        a *= smoothstep(1.6, 0.6, abs(d.y));
      }
      a *= vColor.a;
      if (a < 0.003) discard;
      gl_FragColor = vec4(vColor.rgb * (sun * sunDirection.y + sky) * a, a);
      return;
    }
    if (r >= 1.0) discard;
    float a = vColor.a;
    vec3 colour = vColor.rgb;
    if (vKind == ${PUFF} || vKind == ${DUST}) {
      vec2 turn = vec2(cos(seed * 6.28), sin(seed * 6.28));
      vec2 q = vec2(vUv.x * turn.x - vUv.y * turn.y, vUv.x * turn.y + vUv.y * turn.x);
      vec2 at = q * 0.13 + seed * 7.0 + 0.06 * t, light = (viewMatrix * vec4(sunDirection, 0.0)).xy;
      light = vec2(light.x * turn.x - light.y * turn.y, light.x * turn.y + light.y * turn.x);
      float n = texture2D(tNoise, at).r, n2 = texture2D(tNoise, at + light * 0.022).r, ball = sqrt(1.0 - r * r);
      a *= smoothstep(0.08, vKind == ${DUST} ? 1.3 : mix(1.25, 0.62, smoothstep(0.3, 1.4, size)), (1.0 - r) * 1.35 + (n - 0.5) * 1.1 * smoothstep(1.0, 0.7, r));
      // a lump of cotton wool: brighter on the side of the sun, with billows, and light comes through
      float lit = dot(vec3(vUv, ball), (viewMatrix * vec4(sunDirection, 0.0)).xyz) + 2.4 * (n - n2), top = dot(vec3(vUv, ball), viewMatrix[1].xyz);
      colour *= sun * (0.16 + 0.66 * smoothstep(-0.8, 1.1, lit)) + sky * (0.85 + 0.45 * top);
      a *= visibility(vWorld, max(0.1, size * 0.6));
    } else if (vKind == ${FLAME}) {
      float n = texture2D(tNoise, vUv * 0.06 + vec2(seed * 5.0, -t * 0.12)).r;
      float body = smoothstep(0.0, 0.65, (1.0 - r) + (n - 0.5) * 0.7);
      colour = mix(colour, vec3(5.0, 3.2, 1.0), smoothstep(0.55, 1.0, body) * (1.0 - t));
      a *= body * visibility(vWorld, 0.2);
      gl_FragColor = vec4(colour * a, a * 0.35);
      return;
    } else {
      if (vKind == ${LEAF}) { a *= step(abs(vUv.y), 0.75 * (1.0 - vUv.x * vUv.x)); colour *= sun * 0.8 + sky; }
      else {
        a *= smoothstep(1.0, 0.3, r);
        if (vKind == ${FLY}) { gl_FragColor = vec4(colour * a * visibility(vWorld, 0.1), 0.0); return; }
        if (max(colour.r, colour.g) <= 1.0) colour *= sun + sky;
      }
      a *= visibility(vWorld, 0.08);
    }
    if (a < 0.002) discard;
    gl_FragColor = vec4(colour * a, a);
  }`;
