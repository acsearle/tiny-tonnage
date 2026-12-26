// Wakes and ripples: foam on the water behind everything that sails, and soft rings round hulls that lie still.
//
// One instanced mesh of flat quads on the sea.  A wake is a chain of segments, dropped at the bow as the vessel goes; a segment
// is written once, and its shader spreads and fades it by its age.  So a wake stays where the vessel was, bends with its way, and costs
// nothing.  The ripples of a hull are one quad that goes with it.
import * as THREE from 'three';
import { SEA } from '../world.js';
import { clamp } from '../util.js';
import { overlayUniforms, OVERLAY_GLSL } from '../render/pipeline.js';
import { noiseUniform } from '../render/noise.js';
import { air } from './particles.js';

const HULLS = 128, COUNT = 2048 + HULLS, STRIDE = 16, EPOCH = 4096;

export class Wakes {
  constructor(game) {
    this.game = game;
    this.data = new Float32Array(COUNT * STRIDE);
    this.next = HULLS;
    this.origin = 0;
    this.vessels = [];
    this.hulls = 0;                   // how many have ripples now
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([0, 0, -1, 1, 0, -1, 1, 0, 1, 0, 0, 1]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    const buffer = this.buffer = new THREE.InstancedInterleavedBuffer(this.data, STRIDE).setUsage(THREE.DynamicDrawUsage);
    ['aOld', 'aNew', 'aHull', 'aMore'].forEach((name, i) => g.setAttribute(name, new THREE.InterleavedBufferAttribute(buffer, 4, 4 * i)));
    g.instanceCount = COUNT;
    this.time = { value: 0 };
    const mesh = this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader: FRAGMENT, side: THREE.DoubleSide,
      uniforms: { ...overlayUniforms, tNoise: noiseUniform, time: this.time, times: air.times },
      transparent: true, depthTest: false, depthWrite: false, toneMapped: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor }));
    mesh.frustumCulled = false;
    game.pipeline.overlay.add(mesh);
  }

  /** The actors that float. */
  use(actors) {
    const known = new Map(this.vessels.map((v) => [v.actor, v]));
    this.vessels = actors.map((actor) => {
      const { min, max } = actor.model.item, size = actor.model.size;
      return known.get(actor) ?? { actor, half: size.x / 2, beam: size.z / 2, middle: (min[0] + max[0]) / 2, slot: -1, x: 0, z: 0, h: 0, birth: 0, force: 0, speed: 1, calm: 1, life: 14 + 3 * Math.sqrt(size.x) + 2 * size.x / (actor.brain?.cruise || 4) };
    });
  }

  /** Another world. */
  clear() { this.data.fill(0); this.#touch(0, COUNT); }

  update(now) {
    if (now - this.origin > EPOCH) {
      this.origin += EPOCH;
      for (let k = HULLS * STRIDE; k < this.data.length; k += STRIDE) { this.data[k + 3] -= EPOCH; this.data[k + 7] -= EPOCH; }
      for (const v of this.vessels) v.birth -= EPOCH;
      this.#touch(0, COUNT);
    }
    const t = this.time.value = now - this.origin;
    let hull = 0;
    for (const v of this.vessels) {
      const { actor } = v, wake = actor.held ? 0 : actor.brain?.wake ?? 0, c = Math.cos(actor.h), s = Math.sin(actor.h);
      const bow = v.middle + v.half * 0.96, x = actor.x + c * bow, z = actor.z - s * bow, way = Math.hypot(x - v.x, z - v.z), step = clamp(v.beam * 0.9, 1.2, 9);
      if (v.slot >= 0 && (way > Math.max(step * 3, 12) || wake < 0.03)) v.slot = -1;                      // it jumped, or lies still
      if (wake >= 0.03) {
        const force = Math.sqrt(wake) * clamp(0.45 + actor.brain.speed / 7, 0, 1);
        if (v.slot < 0) this.#begin(v, x, z, t, force);
        this.#head(v, x, z, t, force);
        if (way > step) this.#begin(v, x, z, t, force);
      }
      if (hull < HULLS && actor.entry.brain !== 'static' && !actor.held) {
        v.calm += (1 - Math.min(1, wake * 4) - v.calm) * 0.02;
        const k = hull++ * STRIDE, d = this.data, cx = actor.x + c * v.middle, cz = actor.z - s * v.middle;
        d[k] = cx; d[k + 1] = cz; d[k + 2] = actor.h; d[k + 8] = v.half * 0.97; d[k + 9] = v.beam * 0.9; d[k + 11] = -1; d[k + 12] = v.calm; d[k + 13] = actor.obj.id % 17;
      }
    }
    if (hull < this.hulls) this.data.fill(0, hull * STRIDE, this.hulls * STRIDE);       // one was taken up
    if (hull || this.hulls) this.#touch(0, Math.max(hull, this.hulls));
    this.hulls = hull;
  }

  /** A new segment that starts here. */
  #begin(v, x, z, t, force) {
    const h = v.actor.brain.course ?? v.actor.h;
    v.slot = this.next;
    this.next = this.next + 1 === COUNT ? HULLS : this.next + 1;
    Object.assign(v, { x, z, h, birth: t, force, speed: Math.max(0.3, v.actor.brain.speed) });
    this.data.fill(0, v.slot * STRIDE, v.slot * STRIDE + STRIDE);
  }
  #head(v, x, z, t, force) {
    const k = v.slot * STRIDE, d = this.data, { speed, course } = v.actor.brain;
    d[k] = v.x; d[k + 1] = v.z; d[k + 2] = v.h; d[k + 3] = v.birth;
    d[k + 4] = x; d[k + 5] = z; d[k + 6] = course ?? v.actor.h; d[k + 7] = t;
    d[k + 8] = v.half; d[k + 9] = v.beam; d[k + 11] = v.life;
    d[k + 12] = v.force; d[k + 13] = force; d[k + 14] = v.speed; d[k + 15] = Math.max(0.3, speed);
    this.#touch(v.slot, v.slot + 1);
  }
  #touch(from, to) { this.buffer.addUpdateRange(from * STRIDE, (to - from) * STRIDE); this.buffer.needsUpdate = true; }
}

const VERTEX = /* glsl */`
  attribute vec4 aOld, aNew;          // x, z, heading, time: where the bow was
  attribute vec4 aHull;               // half-length, half-beam, -, life; life < 0: ripples round a hull at aOld
  attribute vec4 aMore;               // force and speed at both ends; ripples: strength, seed
  uniform float time;
  varying vec2 vAt, vWater;           // metres to the side of the way (ripples: in the frame of the hull); x, z
  varying vec4 vWake;                 // half-width, age, metres behind the bow, force
  flat varying vec4 vHull;
  void main() {
    vHull = aHull;
    if (aHull.w < 0.0) {
      float reach = 5.0 + 0.5 * aHull.y, c = cos(aOld.z), s = sin(aOld.z);
      vAt = vec2(position.x * 2.0 - 1.0, position.z) * (aHull.xy + reach);
      vWake = vec4(reach, 0.0, aMore.y, aMore.x);
      vWater = aOld.xy + vec2(c * vAt.x + s * vAt.y, -s * vAt.x + c * vAt.y);
    } else {
      vec4 end = position.x < 0.5 ? aOld : aNew;
      float age = time - end.w;
      if (aHull.w == 0.0 || time - aNew.w > aHull.w) { gl_Position = vec4(0.0, 0.0, 2.0, 1.0); return; }
      float behind = age * (position.x < 0.5 ? aMore.z : aMore.w), wide = aHull.y * (1.0 - exp(-behind / (aHull.y * 1.3))) * 1.08 + 0.17 * behind * exp(-0.012 * behind) + 0.25;
      vAt = vec2(0.0, position.z * (wide + 1.0 + 0.1 * aHull.y + 0.02 * behind));            // the crest fades out before the edge
      vWake = vec4(wide, age, behind, position.x < 0.5 ? aMore.x : aMore.y);
      vWater = end.xy + vec2(sin(end.z), cos(end.z)) * vAt.y;
    }
    gl_Position = projectionMatrix * viewMatrix * vec4(vWater.x, ${SEA.toFixed(1)}, vWater.y, 1.0);
    gl_Position.z = 0.0;
  }`;

const FRAGMENT = /* glsl */`
  ${OVERLAY_GLSL}
  uniform sampler2D tNoise;
  uniform float time;
  uniform vec3 times;
  varying vec2 vAt, vWater;
  varying vec4 vWake;
  flat varying vec4 vHull;
  void main() {
    if (abs(behind().y - ${SEA.toFixed(1)}) > 0.07) discard;           // only on the water itself
    float a;
    vec4 n = texture2D(tNoise, vWater / 9.0), m = texture2D(tNoise, vWater / 31.0 + 0.003 * time);
    n.b = mix(texture2D(tNoise, (vWater + 1.6 * (m.rg - 0.5) + 0.9 * (n.gr - 0.5)) / 9.0).b, texture2D(tNoise, vWater.yx / 3.1 + n.rg * 0.12).r, 0.55);       // froth, not paving
    float lace = 0.5 * n.b + 0.5 * n.r;
    if (vHull.w < 0.0) {
      vec2 q = abs(vAt) - vec2(vHull.x - vHull.y, 0.0);                  // round ends
      float d = length(vec2(max(q.x, 0.0), q.y)) - vHull.y, near = 1.0 - clamp(d / vWake.x, 0.0, 1.0);
      if (d < -1.5) discard;
      float wave = sin(d * 3.2 - times.z * 1.5 + 5.0 * m.r + vWake.z);
      a = vWake.w * near * near * (0.17 * smoothstep(0.55, 1.0, wave) + 0.22 * smoothstep(0.5, 0.0, d) * smoothstep(0.35, 0.65, lace)) * smoothstep(-1.5, 0.0, d);
    } else {
      float wide = vWake.x, age = vWake.y, back = vWake.z, life = vHull.w, beam = vHull.y, old = clamp(age / life, 0.0, 1.0), side = abs(vAt.y);
      // the two arms: crisp at the bow, broken further out
      float arm = side - wide, thick = 0.22 + 0.08 * beam + 0.012 * back;
      float crest = exp(-arm * arm / (thick * thick) * (arm > 0.0 ? 5.0 : 1.4));
      crest *= mix(1.0, smoothstep(0.30, 0.62, lace + 0.12 * m.r), smoothstep(0.0, beam * 3.0 + 4.0, back)) * exp(-back / (14.0 + 5.0 * beam));
      // waves between them, across the way
      float cross2 = smoothstep(0.65, 1.0, sin(back * 1.6 / (0.8 + 0.12 * beam) + side * 0.8 + 3.0 * m.r)) * smoothstep(wide, wide * 0.6, side) * 0.13 * smoothstep(vHull.x * 2.0, vHull.x * 2.0 + 6.0, back);
      // the churned water behind the screw
      float stern = back - vHull.x * 1.9, wash = smoothstep(0.0, 2.0, stern) * smoothstep(beam * (0.75 + 0.012 * stern) + 0.3, beam * 0.25, side);
      wash *= smoothstep(0.25 + 0.35 * old, 0.75, lace + 0.45 * exp(-stern / (5.0 + 3.0 * beam)));
      a = vWake.w * pow(1.0 - old, 1.4) * max(max(crest, cross2), 0.9 * wash);
    }
    if (a < 0.004) discard;
    gl_FragColor = vec4(vec3(0.95, 0.98, 1.0) * (sunColor * max(0.35, sunDirection.y) + skyColor) / 3.14159 * a, a);
  }`;
