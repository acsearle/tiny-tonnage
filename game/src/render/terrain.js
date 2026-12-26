// The land: a slab of ground with cut sides, and the water in it.
//
// Land, cut sides, water and grass (grass.js) share the shader functions of GROUND: the height of the ground, which kind of
// surface is where, and what each kind looks like.  All detail comes from the noise texture (noise.js), whose mip levels keep it
// quiet from afar.  Water is opaque to the renderer: its shader follows the refracted view ray down to the bed itself.
//
// `water` is drawn in the cells that are under water.  When a pit is dug through to it, or cut off, `flood` tells of the water that
// rises or sinks there for some seconds: a second sheet.  (That is only for show: for everybody else the water is there at once.)
import * as THREE from 'three';
import { CELL, SEA, SURFACES, splitsBack } from '../world.js';
import { shared } from '../kit.js';
import { noiseUniform } from './noise.js';
import { withGBuffer, overlayUniforms } from './pipeline.js';
import { skyUniforms } from './sky.js';
import { clamp, lerp } from '../util.js';

const BASE = -46;                     // underside of the slab
const S = (name) => SURFACES.indexOf(name);
const BUILT = ['concrete', 'asphalt', 'paving'].map(S);
const built = (k) => BUILT.map((b) => `${k} == ${b}`).join(' || ');

/** For vertex and fragment shaders; needs the uniforms of Terrain. */
export const GROUND = /* glsl */`
  uniform highp sampler2D tSurface, tHeight;
  uniform sampler2D tNoise, tWater;      // tWater: is there water in a cell, 0.5: while it rises or sinks; and is it wet or shore
  uniform float worldSize;
  /** 1 in the water and on its shores, 0 on dry land however low. */
  float shoreAt(vec2 p) { return textureLod(tWater, p / worldSize + 0.5, 0.0).g; }
  float hash2(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
  vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }
  float groundAt(vec2 p) {
    vec2 n = vec2(textureSize(tHeight, 0));
    return textureLod(tHeight, (p / worldSize + 0.5) * (1.0 - 1.0 / n) + 0.5 / n, 0.0).r;
  }
  /** Normal of the ground, and in w how much it bulges: + at the lip of an edge, - at its foot. */
  vec4 groundShape(vec2 p, float e) {
    float w = groundAt(p - vec2(e, 0)), o = groundAt(p + vec2(e, 0)), n = groundAt(p - vec2(0, e)), s = groundAt(p + vec2(0, e));
    return vec4(normalize(vec3(w - o, 2.0 * e, n - s)), groundAt(p) - 0.25 * (w + o + n + s));
  }
  /** The same of the ground as a cubic spline: natural slopes get their light from this, or the triangles would show as a quilt. */
  vec4 groundSpline(vec2 p) {
    ivec2 last = textureSize(tHeight, 0) - 1;
    vec2 uv = (p + 0.5 * worldSize) / ${CELL.toFixed(1)}, f = fract(uv), g = 1.0 - f;
    ivec2 at = ivec2(floor(uv));
    mat4x2 w = mat4x2(g * g * g, 4.0 - 6.0 * f * f + 3.0 * f * f * f, 4.0 - 6.0 * g * g + 3.0 * g * g * g, f * f * f) / 6.0;
    mat4x2 d = mat4x2(-0.5 * g * g, 1.5 * f * f - 2.0 * f, 2.0 * g - 1.5 * g * g, 0.5 * f * f);
    mat4x2 c = mat4x2(g, 3.0 * f - 2.0, 3.0 * g - 2.0, f);
    vec3 sum = vec3(0.0);              // slope, curvature
    for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) {
      sum += texelFetch(tHeight, clamp(at + ivec2(i - 1, j - 1), ivec2(0), last), 0).r * vec3(d[i].x * w[j].y, w[i].x * d[j].y, c[i].x * w[j].y + w[i].x * c[j].y);
    }
    return vec4(normalize(vec3(-sum.x, ${CELL.toFixed(1)}, -sum.y)), -0.15 * sum.z);
  }
  /** The kind of surface at p, the kind next to it and about how many metres it is to the border (at most 1).
   *  The nine cells round the point vote with the weights of a quadratic spline: smooth outlines from a coarse grid, also
   *  where it steps along a slanting edge.  Outlines between soft kinds wander; built surfaces keep straight edges. */
  void groundKind(vec2 p, out int first, out int second, out float edge) {
    ivec2 last = textureSize(tSurface, 0) - 1;
    bool hard = texelFetch(tSurface, clamp(ivec2((p + 0.5 * worldSize) / ${CELL.toFixed(1)}), ivec2(0), last), 0).g > 0.5;
    if (!hard) p += 1.7 * (textureLod(tNoise, p / 37.0, 0.0).ra - 0.5) + 0.5 * (textureLod(tNoise, p / 23.0, 0.0).gr - 0.5);
    vec2 uv = (p + 0.5 * worldSize) / ${CELL.toFixed(1)}, f = fract(uv);
    ivec2 at = ivec2(floor(uv));
    int k[9]; bool same = true;
    for (int c = 0; c < 9; c++) {
      k[c] = int(texelFetch(tSurface, clamp(at + ivec2(c % 3 - 1, c / 3 - 1), ivec2(0), last), 0).r * 255.0 + 0.5);
      same = same && k[c] == k[0];
    }
    first = second = k[4];
    edge = 1.0;
    if (same) return;
    vec3 wx = vec3(0.5 * (1.0 - f.x) * (1.0 - f.x), 0.75 - (f.x - 0.5) * (f.x - 0.5), 0.5 * f.x * f.x), wy = vec3(0.5 * (1.0 - f.y) * (1.0 - f.y), 0.75 - (f.y - 0.5) * (f.y - 0.5), 0.5 * f.y * f.y);
    int kind[9], n = 0; float w[9], w1 = 0.0, w2 = 0.0;
    for (int c = 0; c < 9; c++) {
      float v = wx[c % 3] * wy[c / 3];
      int i = 0;
      while (i < n && kind[i] != k[c]) i++;
      if (i == n) { kind[n] = k[c]; w[n++] = v; } else w[i] += v;
    }
    for (int i = 0; i < n; i++) {
      if (w[i] > w1) { w2 = w1; second = first; w1 = w[i]; first = kind[i]; }
      else if (w[i] > w2) { w2 = w[i]; second = kind[i]; }
    }
    edge = min(1.0, w1 - w2);
  }
  /** Colours of grass (meadow = 1: a meadow) at a place; the same for the ground and the blades on it. */
  vec3 grassColor(vec2 p, float meadow) {
    float big = textureLod(tNoise, p / 310.0, 0.0).r, mid = textureLod(tNoise, p / 83.0, 0.0).r;
    float t = smoothstep(0.25, 0.75, 0.6 * big + 0.4 * mid);
    // stripes left by the mower, here and there
    float stripe = smoothstep(-0.12, 0.12, sin((p.x * 0.42 + p.y + 5.0 * big) * 0.75)) - 0.5;
    vec3 lawn = mix(vec3(0.43, 0.59, 0.34), vec3(0.56, 0.68, 0.40), t) * (1.0 + 0.035 * stripe * smoothstep(0.58, 0.7, big));
    vec3 tall = mix(vec3(0.58, 0.66, 0.38), vec3(0.74, 0.74, 0.48), t);
    return lin(mix(lawn, tall, meadow));
  }`;

const LAND = /* glsl */`
  varying vec3 vWorld;
  ${GROUND}
  /** Anti-aliased line of width w at every multiple of 1. */
  float grid1(float x, float w) { float d = abs(fract(x - 0.5) - 0.5), a = fwidth(x); return (1.0 - smoothstep(w, w + a, d)) * clamp(w * 2.0 / max(a, 1e-4), 0.0, 1.0); }
  // noise at this pixel, sampled once: patches of 200 m and 50 m, detail over 11 m and 3 m
  uniform float dots;
  vec4 nBig, nMid, nNear, nFine;
  void sampleNoise(vec2 p) {
    nBig = texture2D(tNoise, p / 197.0); nMid = texture2D(tNoise, p / 53.0); nNear = texture2D(tNoise, p / 11.0); nFine = texture2D(tNoise, p / 3.3);
  }
  /** Flowers as seen from too far away for grass.js: dots on the ground. */
  vec3 flowers(vec3 c, vec2 p, float amount) {
    vec2 q = p / 1.3, i = floor(q), f = fract(q) - 0.5;
    float h = hash2(i), a = length(fwidth(q));
    vec2 o = 0.6 * (vec2(hash2(i + 7.0), hash2(i + 19.0)) - 0.5);
    float dot1 = step(1.0 - amount * smoothstep(0.35, 0.7, nMid.r), h) * smoothstep(0.10 + a, 0.10, length(f - o)) * clamp(0.22 / a, 0.0, 1.0) * dots;
    float k = fract(h * 57.0);
    return mix(c, k < 0.4 ? vec3(0.95, 0.93, 0.85) : k < 0.7 ? vec3(0.95, 0.70, 0.10) : k < 0.85 ? vec3(0.85, 0.16, 0.12) : vec3(0.45, 0.35, 0.85), 0.85 * dot1);
  }
  /** Colour of a surface kind; rough: its roughness. */
  vec3 surfaceColor(int k, vec2 p, out float rough) {
    rough = 0.95;
    float big = nBig.r, mid = nMid.r, grain = nFine.g;
    if (k == ${S('grass')} || k == ${S('meadow')}) {
      float meadow = k == ${S('meadow')} ? 1.0 : 0.0;
      vec3 c = grassColor(p, meadow) * (1.0 + (0.30 + 0.12 * meadow) * (nNear.a - 0.5) + 0.22 * (nFine.a - 0.5) + 0.16 * (nMid.g - 0.5));
      return flowers(c, p, mix(0.012, 0.45, meadow));
    }
    if (k == ${S('dirt')}) return lin(mix(vec3(0.72, 0.575, 0.42), vec3(0.83, 0.70, 0.53), smoothstep(0.2, 0.8, mix(big, mid, 0.55))) * (0.93 + 0.08 * nNear.g + 0.05 * grain) * (1.0 - 0.13 * smoothstep(0.72, 0.9, nNear.b) * nFine.r));
    if (k == ${S('gravel')}) return lin(mix(vec3(0.76, 0.72, 0.65), vec3(0.83, 0.79, 0.71), mid) * (0.80 + 0.34 * nFine.b) * (0.96 + 0.08 * nNear.r));
    if (k == ${S('sand')}) return lin(mix(vec3(0.92, 0.84, 0.64), vec3(0.96, 0.89, 0.72), mid) * (0.955 + 0.045 * grain + 0.035 * sin((p.x * 0.5 + p.y) * 3.0 + 9.0 * nNear.r) * smoothstep(0.3, 0.1, fwidth(p.x) + fwidth(p.y))));
    if (k == ${S('concrete')}) { rough = 0.8; float j = max(grid1(p.x / 6.0, 0.007), grid1(p.y / 6.0, 0.007));
      return lin(vec3(0.835, 0.835, 0.82) * (0.975 + 0.035 * hash2(floor(p / 6.0 + 0.001)) + 0.02 * mid + 0.014 * (grain - 0.5)) * (1.0 - 0.20 * j)); }
    if (k == ${S('asphalt')}) { rough = 0.85; return lin(vec3(0.41, 0.43, 0.46) * (0.95 + 0.06 * mid + 0.07 * grain)); }
    if (k == ${S('paving')}) { rough = 0.75;
      vec2 q = p / vec2(1.6, 0.8); q.x += 0.5 * mod(floor(q.y), 2.0);           // laid in a bond
      float j = max(grid1(q.x, 0.02), grid1(q.y, 0.04));
      return lin(mix(vec3(0.84, 0.74, 0.64), vec3(0.92, 0.85, 0.76), hash2(floor(q))) * (0.97 + 0.05 * grain) * (1.0 - 0.18 * j)); }
    if (k == ${S('coal')}) { rough = 0.6; return lin(vec3(0.32, 0.33, 0.36) * (0.72 + 0.62 * nFine.b) * (0.9 + 0.2 * nNear.g)); }
    return lin(mix(vec3(0.70, 0.69, 0.66), vec3(0.79, 0.77, 0.73), mid) * (0.86 + 0.10 * nNear.b + 0.11 * nFine.r) * (0.96 + 0.07 * grain));
  }
  /** Cut ground: layers of rock and earth.  u: metres along the face; look: the surface kind on top gives the tint. */
  vec3 strata(float u, float y, vec2 p, int look) {
    float warp = nBig.r - 0.5;
    vec4 n = texture2D(tNoise, vec2(u, y * 2.2) / 17.0), f = texture2D(tNoise, vec2(u * 0.35, y) / 7.0);
    float v = y + 6.0 * warp + 0.6 * (n.r - 0.5), band = (v + 1.3 * sin(v * 0.55)) / 3.4, i = floor(band), t = fract(band), a = fwidth(band);
    float h = hash2(vec2(i, 5.0)), thin = hash2(vec2(floor(v / 0.62), 9.0));
    vec3 c = h < 0.2 ? vec3(0.91, 0.79, 0.59) : h < 0.4 ? vec3(0.84, 0.64, 0.43) : h < 0.6 ? vec3(0.79, 0.56, 0.40) : h < 0.8 ? vec3(0.88, 0.72, 0.51) : vec3(0.78, 0.70, 0.60);
    c = mix(c, vec3(0.84, 0.82, 0.78) + vec3(0.14, 0.14, 0.12) * (h - 0.5), smoothstep(-13.0, -20.0, v));                 // bedrock
    if (look == ${S('rock')} || look == ${S('gravel')}) c = mix(c, vec3(0.75, 0.74, 0.71) + 0.12 * (h - 0.5), 0.85);
    if (look == ${S('coal')}) c = mix(vec3(0.33, 0.34, 0.37), vec3(0.66, 0.62, 0.57), step(0.72, h));
    if (look == ${S('sand')}) c = mix(c, vec3(0.92, 0.83, 0.62), 0.7);
    c *= 1.0 + 0.09 * (thin - 0.5) * clamp(1.2 - 2.0 * fwidth(v / 0.62), 0.0, 1.0);
    c *= 1.0 - 0.13 * smoothstep(0.35, 0.65, hash2(vec2(i, 21.0)) + 0.5 * (n.r - 0.5)) * smoothstep(0.08 + a, 0.0, t) + 0.05 * smoothstep(0.85, 1.0, t);                  // a ledge between layers
    c *= 1.0 + 0.05 * (n.b - 0.5) + 0.10 * (n.g - 0.5) + 0.12 * (f.g - 0.5);
    return lin(c);
  }`;

const WATER = /* glsl */`
  uniform float time, night, level;      // level: of the water
  uniform vec3 skyTop, skyHorizon, sunColor, sunDirection;
  /** What is seen through the water from a point on (or in) it in direction d: the bed, dimmed and tinted by the way there. */
  vec3 throughWater(vec3 p, vec3 d) {
    float way = 0.0, above = level - p.y, step1 = 0.0, before = 0.0;
    vec3 q = p;
    for (int i = 0; i < 10; i++) {
      float gap = q.y - groundAt(q.xz);
      if (gap < 0.02) {
        if (i > 0) { way -= step1 * clamp(gap / (gap - before), 0.0, 1.0); q = p + d * way; }      // it went too far
        break;
      }
      before = gap;
      way += step1 = 0.7 * gap + 0.05;
      q = p + d * way;
    }
    float depth = max(0.0, level - q.y);
    vec4 shape = groundShape(q.xz, 1.0), n = texture2D(tNoise, q.xz / 41.0);
    vec3 bed = lin(mix(vec3(0.90, 0.82, 0.62), vec3(0.95, 0.88, 0.69), n.r)) * (0.93 + 0.14 * texture2D(tNoise, q.xz / 9.0).g);
    bed = mix(bed, lin(vec3(0.42, 0.55, 0.36)), 0.4 * smoothstep(0.55, 0.8, 0.5 * n.r + 0.5 * texture2D(tNoise, q.zx / 137.0).r + 0.1 * (n.g - 0.5)) * smoothstep(1.2, 3.5, depth));    // weed
    bool wall = texelFetch(tSurface, clamp(ivec2((q.xz + 0.5 * worldSize) / ${CELL.toFixed(1)}), ivec2(0), textureSize(tSurface, 0) - 1), 0).g > 0.5;
    if (wall) bed = mix(bed, lin(vec3(0.66, 0.70, 0.66)), smoothstep(0.2, 0.35, 1.0 - shape.y));
    bed *= 0.62 + 0.38 * smoothstep(0.1, 0.95, shape.y);
    // light gathered by the ripples: a moving net of bright lines
    float w = texture2D(tNoise, q.xz / 26.0 + vec2(time, 0.6 * time) * 0.004).r - texture2D(tNoise, q.xz / 23.0 - vec2(0.7 * time, time) * 0.0045).r;
    bed *= 1.0 + 0.55 * smoothstep(0.09, 0.0, abs(w)) * smoothstep(0.1, 1.2, depth) * exp(-0.22 * depth) * (1.0 - night) * smoothstep(0.35, 0.08, length(fwidth(q.xz)));
    vec3 clear = exp(-(way + 0.5 * depth + 0.3 * above) * vec3(0.27, 0.080, 0.056));
    vec3 body = lin(mix(vec3(0.27, 0.59, 0.73), vec3(0.17, 0.40, 0.62), smoothstep(2.0, 16.0, way + above)));
    return bed * clear + body * (1.0 - clear);
  }
  /** Sky mirrored in the water, with a few soft clouds. */
  vec3 mirrored(vec3 toEye, vec3 n, vec2 p) {
    vec3 r = reflect(-toEye, n);
    float f = 0.03 + 0.97 * pow(1.0 - clamp(dot(toEye, n), 0.0, 1.0), 5.0);
    vec3 sky = mix(skyHorizon, skyTop, smoothstep(0.1, 0.8, r.y));
    sky += 0.25 * skyHorizon * smoothstep(0.4, 0.8, texture2D(tNoise, (p + r.xz / max(r.y, 0.2) * 90.0) / 260.0 + time * 0.0006).r);
    return sky * min(1.0, 1.5 * f);
  }`;

export class Terrain {
  constructor(world) {
    this.world = world;
    this.group = new THREE.Group();
    this.dots = { value: 1 };           // flowers painted on the ground: grass.js turns them down where it grows real ones
    const { sunColor, sunDirection } = overlayUniforms;
    this.uniforms = { tSurface: { value: null }, tHeight: { value: null }, tWater: { value: null }, level: { value: SEA }, worldSize: { value: 0 }, tNoise: noiseUniform, dots: this.dots, ...skyUniforms, sunColor, sunDirection };
    this.landMaterial = withGBuffer(landMaterial(this.uniforms));
    this.sideMaterial = withGBuffer(sideMaterial(this.uniforms));
    this.waterMaterial = withGBuffer(waterMaterial(this.uniforms));
    this.level = { value: SEA };        // of the second sheet
    this.floodMaterial = withGBuffer(waterMaterial({ ...this.uniforms, level: this.level }));
    this.flood = null;                  // { cells, rises, bed, time, long, gaps: [[x, z], ...] where it comes in }
    this.build();
    world.on('land', (r) => this.update(r));
    world.on('load', () => this.build());
  }

  build() {
    const { n, size } = this.world, m = n + 1, r = size / 2;
    this.flood = null;
    for (const o of [this.land, this.sides, this.water, this.sheet]) if (o) { o.geometry.dispose(); this.group.remove(o); }
    this.uniforms.tSurface.value?.dispose();
    this.uniforms.tHeight.value?.dispose();
    this.uniforms.tWater.value?.dispose();
    const surface = new THREE.DataTexture(new Uint8Array(n * n * 2), n, n, THREE.RGFormat);
    surface.minFilter = surface.magFilter = THREE.NearestFilter;
    surface.unpackAlignment = 1;
    const height = new THREE.DataTexture(new Uint16Array(m * m), m, m, THREE.RedFormat, THREE.HalfFloatType);
    height.minFilter = height.magFilter = THREE.LinearFilter;
    const water = new THREE.DataTexture(new Uint8Array(n * n * 2), n, n, THREE.RGFormat);
    water.minFilter = water.magFilter = THREE.LinearFilter;
    water.unpackAlignment = 1;
    this.wet = new Uint8Array(n * n);     // world.water as it is drawn
    this.uniforms.tWater.value = water;
    this.uniforms.tSurface.value = surface;
    this.uniforms.tHeight.value = height;
    this.uniforms.worldSize.value = size;

    const g = new THREE.BufferGeometry(), position = new Float32Array(m * m * 3);
    for (let j = 0; j < m; j++) for (let i = 0; i < m; i++) {
      position[3 * (j * m + i)] = i * CELL - r;
      position[3 * (j * m + i) + 2] = j * CELL - r;
    }
    g.setAttribute('position', new THREE.BufferAttribute(position, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(m * m * 3), 3).setUsage(THREE.DynamicDrawUsage));
    g.setIndex(new THREE.BufferAttribute(new Uint32Array(n * n * 6), 1).setUsage(THREE.DynamicDrawUsage));
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), size);
    this.land = new THREE.Mesh(g, this.landMaterial);
    this.land.receiveShadow = this.land.castShadow = true;

    // sides: each border cell is cut in two where the shore crosses it; each half has a quad of soil and one of water
    const s = new THREE.BufferGeometry(), quads = 4 * n * 2 * 2;
    s.setAttribute('position', new THREE.BufferAttribute(new Float32Array(quads * 12), 3));
    s.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(quads * 12), 3));
    s.setAttribute('wet', new THREE.BufferAttribute(Float32Array.from({ length: quads * 4 }, (_, v) => (v >> 2) & 1), 1));
    s.setIndex(Array.from({ length: quads * 6 }, (_, v) => 4 * Math.floor(v / 6) + [0, 2, 1, 1, 2, 3][v % 6]));
    s.boundingSphere = new THREE.Sphere(new THREE.Vector3(), size);
    this.sides = new THREE.Mesh(s, this.sideMaterial);

    const w = new THREE.PlaneGeometry(size, size).rotateX(-Math.PI / 2);
    this.water = new THREE.Mesh(w, this.waterMaterial);
    this.water.position.y = SEA;
    this.sheet = new THREE.Mesh(w, this.floodMaterial);
    this.sheet.visible = false;
    this.water.receiveShadow = this.sheet.receiveShadow = true;
    this.group.add(this.land, this.sides, this.water, this.sheet);
    this.update({ i0: 0, j0: 0, i1: n, j1: n, heights: true, surface: true, water: true });
  }

  update({ i0, j0, i1, j1, heights, surface, water }) {
    const { world } = this, { n, heights: H, surface: F } = world, m = n + 1;
    if (surface) {                    // the second channel says: something built is here or next to here
      const out = this.uniforms.tSurface.value.image.data;
      for (let j = Math.max(0, j0 - 1); j < Math.min(n, j1 + 1); j++) for (let i = Math.max(0, i0 - 1); i < Math.min(n, i1 + 1); i++) {
        const k = j * n + i;
        let hard = 0;
        for (let b = Math.max(0, j - 1); b <= Math.min(n - 1, j + 1); b++) for (let a = Math.max(0, i - 1); a <= Math.min(n - 1, i + 1); a++) if (BUILT.includes(F[b * n + a])) hard = 255;
        out[2 * k] = F[k];
        out[2 * k + 1] = hard;
      }
      this.uniforms.tSurface.value.needsUpdate = true;
    }
    if (water) this.#updateWater(i0, j0, i1, j1);
    if (!heights) return;
    const { position: p, normal: q } = this.land.geometry.attributes, { index } = this.land.geometry, tex = this.uniforms.tHeight.value.image.data;
    const h = (i, j) => H[Math.min(n, Math.max(0, j)) * m + Math.min(n, Math.max(0, i))];
    const a0 = Math.max(0, j0 - 1), a1 = Math.min(n, j1 + 1);
    for (let j = a0; j <= a1; j++) for (let i = Math.max(0, i0 - 1); i <= Math.min(n, i1 + 1); i++) {
      const k = j * m + i;
      p.array[3 * k + 1] = H[k];
      tex[k] = THREE.DataUtils.toHalfFloat(H[k]);
      const x = h(i - 1, j) - h(i + 1, j), z = h(i, j - 1) - h(i, j + 1), y = 2 * CELL, l = 1 / Math.hypot(x, y, z);
      q.array[3 * k] = x * l; q.array[3 * k + 1] = y * l; q.array[3 * k + 2] = z * l;
      if (i === n || j === n) continue;
      const t = 6 * (j * n + i), I = index.array;
      I[t] = k; I[t + 5] = k + m + 1;
      if (splitsBack(H[k], H[k + 1], H[k + m], H[k + m + 1])) { I[t + 1] = I[t + 4] = k + m; I[t + 2] = I[t + 3] = k + 1; }
      else { I[t + 1] = k + m + 1; I[t + 2] = k + 1; I[t + 3] = k; I[t + 4] = k + m; }
    }
    for (const [a, row] of [[p, 3 * m], [q, 3 * m], [index, 6 * n]]) {
      a.addUpdateRange(a0 * row, Math.min(a.array.length, (a1 + 1) * row) - a0 * row);
      a.needsUpdate = true;
    }
    this.uniforms.tHeight.value.needsUpdate = true;
    if (water || i0 <= 1 || j0 <= 1 || i1 >= n - 1 || j1 >= n - 1) this.#updateSides();
  }

  /** The water changed after land between these corners did.  Where that lets it into a pit further off, or out of one, it takes a while. */
  #updateWater(i0, j0, i1, j1) {
    const { world: { n, size, heights: H, water: W }, wet } = this, m = n + 1, cells = [], gaps = [];
    let bed = SEA, far = false;
    for (let k = 0; k < n * n; k++) if ((W[k] === 2) !== (wet[k] === 2)) {
      const i = k % n, j = (k - i) / n, c = j * m + i;
      const low = Math.min(H[c], H[c + 1], H[c + m], H[c + m + 1]), here = i >= i0 - 1 && j >= j0 - 1 && i <= i1 && j <= j1;
      if (here && low > SEA - 3.5) { wet[k] = W[k]; continue; }                      // the cut itself: at once
      cells.push(k);
      bed = Math.min(bed, low);
      far ||= !here;
    }
    for (const k of cells) {
      const i = k % n, j = (k - i) / n;
      if (W[k] === 2 && [i && k - 1, i < n - 1 && k + 1, j && k - n, j < n - 1 && k + n].some((q) => q && wet[q] === 2)) gaps.push([(i + 0.5) * CELL - size / 2, (j + 0.5) * CELL - size / 2]);
    }
    if (far && bed < SEA - 1.5) this.flood = { cells, rises: W[cells[0]] === 2, bed, time: 0, long: clamp((SEA - bed) / 9, 0.9, 3.2), gaps };
    else if (this.flood) this.flood.cells = this.flood.cells.filter((k) => (W[k] === 2) === this.flood.rises);
    wet.set(W);
    if (this.flood) this.tick(0); else this.#wash();
  }
  #wash() {
    const { wet, flood } = this, { value: texture } = this.uniforms.tWater, out = texture.image.data;
    wet.forEach((w, k) => { out[2 * k] = w === 2 ? 255 : 0; out[2 * k + 1] = w ? 255 : 0; });
    if (flood) for (const k of flood.cells) { out[2 * k] = 128; out[2 * k + 1] = 255 * (flood.rises ? flood.done : 1 - flood.done) ** 4; }
    texture.needsUpdate = true;
  }

  /** Every frame; dt: real seconds. */
  tick(dt) {
    const { flood } = this;
    this.sheet.visible = !!flood;
    if (!flood) return;
    flood.time += dt;
    const t = flood.done = Math.min(1, flood.time / flood.long), k = 1 - (1 - t) ** 1.7;
    this.sheet.position.y = this.level.value = lerp(flood.bed, SEA - 0.01, flood.rises ? k : 1 - t * t);
    if (t === 1) { this.flood = null; this.sheet.visible = false; }
    this.#wash();
    this.#updateSides();
  }

  #updateSides() {
    const { world: { n, size, heights: H, water: W }, flood } = this, m = n + 1, r = size / 2, changing = new Set(flood?.cells);
    const { position: p, normal: q } = this.sides.geometry.attributes;
    // each edge runs so that its outside is on the right-hand side
    const edges = [[(k) => k, () => n, 0, 1], [() => n, (k) => n - k, 1, 0], [(k) => n - k, () => 0, 0, -1], [() => 0, (k) => k, -1, 0]];
    let at = 0;
    const quad = (x0, z0, x1, z1, lo0, lo1, hi0, hi1, nx, nz) => {
      for (const [x, y, z] of [[x0, lo0, z0], [x0, hi0, z0], [x1, lo1, z1], [x1, hi1, z1]]) { p.setXYZ(at, x, y, z); q.setXYZ(at++, nx, 0, nz); }
    };
    for (const [fi, fj, nx, nz] of edges) for (let k = 0; k < n; k++) {
      const h0 = H[fj(k) * m + fi(k)], h1 = H[fj(k + 1) * m + fi(k + 1)], cell = Math.min(n - 1, fj(k), fj(k + 1)) * n + Math.min(n - 1, fi(k), fi(k + 1));
      const top = changing.has(cell) ? this.level.value : W[cell] === 2 ? SEA : -Infinity, shore = (h0 - top) * (h1 - top) < 0 ? (top - h0) / (h1 - h0) : 1;
      const x = (t) => (fi(k) + (fi(k + 1) - fi(k)) * t) * CELL - r, z = (t) => (fj(k) + (fj(k + 1) - fj(k)) * t) * CELL - r, h = (t) => h0 + (h1 - h0) * t;
      for (const [a, b] of [[0, shore], [shore, 1]]) {
        const wet = (h(a) + h(b)) / 2 < top;
        quad(x(a), z(a), x(b), z(b), BASE, BASE, h(a), h(b), nx, nz);
        quad(x(a), z(a), x(b), z(b), h(a), h(b), wet ? top : h(a), wet ? top : h(b), nx, nz);
      }
    }
    p.needsUpdate = q.needsUpdate = true;
  }

  /** Where a world-space ray meets the land or the water surface, or null.  `water`: false = look through the water. */
  raycast(ray, water = true, out = new THREE.Vector3()) {
    const { world } = this, r = world.size / 2;
    const { origin: o, direction: d } = ray;
    if (d.y > -1e-3) return null;
    // march down from the highest possible point, then bisect
    const height = (t) => {
      const x = o.x + d.x * t, z = o.z + d.z * t;
      return o.y + d.y * t - (Math.abs(x) > r || Math.abs(z) > r ? -Infinity : water ? world.top(x, z) : world.height(x, z));
    };
    let t = Math.max(0, (60 - o.y) / d.y);
    const end = (BASE - o.y) / d.y, step = 1.0;
    let previous = t;
    for (; t < end; previous = t, t += step) {
      if (height(t) > 0) continue;
      let a = previous, b = t;
      for (let i = 0; i < 12; i++) { const c = (a + b) / 2; if (height(c) > 0) a = c; else b = c; }
      return ray.at(b, out);
    }
    return null;
  }
}

function standard(name, uniforms, vertex, fragment, options = {}) {
  const material = new THREE.MeshStandardMaterial({ name, roughness: 0.95, ...options });
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms, shared);
    vertex(shader);
    fragment(shader);
  };
  material.customProgramCacheKey = () => name;
  return material;
}
const worldVarying = (shader) => {
  shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWorld;')
    .replace('#include <project_vertex>', '#include <project_vertex>\nvWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;');
};

function landMaterial(uniforms) {
  return standard('land', uniforms, worldVarying, (shader) => {
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nuniform vec3 sunDirection;\n${LAND}`)
      .replace('#include <color_fragment>', `
        vec2 p = vWorld.xz;
        sampleNoise(p);
        int first, second; float border, landRough, rough2;
        groundKind(p, first, second, border);
        bool built1 = ${built('first')}, built2 = ${built('second')};
        vec3 ground = surfaceColor(first, p, landRough);
        if (first != second) {
          float px = max(fwidth(p.x), fwidth(p.y));
          if (built1 != built2) {                         // a kerb
            float kerb = smoothstep(0.24 + px, 0.24, border) * clamp(0.4 / px, 0.0, 1.0);
            if (built1) ground = mix(ground, lin(vec3(0.80, 0.80, 0.78)) * (1.0 - 0.3 * smoothstep(0.05, 0.0, border)), kerb);
            else ground *= 1.0 - 0.22 * smoothstep(0.3, 0.0, border);
          } else if (!built1) {                           // the two kinds mingle along a ragged edge
            float ragged = border + 0.30 * (nFine.a - 0.5) + 0.25 * (nFine.b - 0.5);
            ground = mix(surfaceColor(second, p, rough2), ground, clamp(ragged / max(px, 0.12) * 0.5 + 0.5, 0.0, 1.0));
          } else ground *= 1.0 - 0.15 * smoothstep(0.1 + px, 0.05, border);
        }
        vec4 shape = groundShape(p, 0.9);
        float steep = 1.0 - shape.y, shore = shoreAt(p);
        float tall = 1.0;                                  // is this a face, or only a little step in a lawn?
        if (!built1 && steep > 0.03) {
          vec3 wide = groundShape(p, 3.5).xyz;
          tall = smoothstep(0.02, 0.05, 1.0 - wide.y);
          shape.xz = normalize(wide.xz * 4.0 + shape.xz * 0.4 + 1e-5) * sqrt(1.0 - shape.y * shape.y);      // or the grid shows as flutes
        }
        if (first == ${S('coal')}) ground *= clamp(1.0 + 1.5 * dot(shape.xz, normalize(sunDirection.xz + 1e-4)), 0.45, 2.0);      // or a black heap looks flat
        bool alongX = abs(shape.z) > abs(shape.x);
        bool wallHere = built1;
        if (!built1 && steep > 0.4) {                      // the wall below paving, where the paving itself ends at its lip
          int above, beside; float inside;
          groundKind(p - 2.5 * normalize(shape.xz), above, beside, inside);
          wallHere = ${built('above')};
        }
        if (!wallHere && steep > 0.02) {
          shape = groundSpline(p);
          steep = 1.0 - shape.y;
        }
        if (wallHere) {                                    // a quay or retaining wall
          float u = alongX ? p.x : p.y, seams = max(grid1(u / 8.0, 0.008), grid1((vWorld.y - 0.6) / 2.4, 0.02));
          vec3 wall = lin(vec3(0.76, 0.77, 0.75) * (0.95 + 0.07 * nNear.r) * (1.0 - 0.13 * seams));
          wall = mix(wall, lin(vec3(0.88, 0.88, 0.86)), smoothstep(-0.75, -0.6, vWorld.y) * step(vWorld.y, 0.6));       // cope stone
          wall = mix(wall, lin(vec3(0.50, 0.60, 0.50)), 0.7 * shore * smoothstep(${(SEA + 0.55).toFixed(2)}, ${(SEA + 0.25).toFixed(2)}, vWorld.y + 0.3 * nNear.g));  // tide mark
          ground = mix(ground, wall, smoothstep(0.2, 0.3, steep));
        } else {
          bool green = first == ${S('grass')} || first == ${S('meadow')};
          float from = green ? 0.31 : 0.15, rock = smoothstep(from, from + 0.05, steep + 0.07 * (nMid.r - 0.5) + 0.04 * (nNear.g - 0.5));
          if (green) rock *= tall;
          if (rock > 0.0) {
            // the surface on the steepest part of the face gives the tint from its lip to its foot: a face is only a few cells wide,
            // and with the kind right here the outlines of cells at its edges would show as teeth
            vec2 downhill = normalize(shape.xz + 1e-5);
            float h[7], best = 0.0, off = 0.0;
            for (int i = 0; i < 7; i++) h[i] = groundAt(p + downhill * float(i - 3));
            for (int i = 1; i < 6; i++) { float s = (h[i - 1] - h[i + 1]) * (1.0 - 0.04 * abs(float(i - 3))); if (s > best) { best = s; off = float(i - 3); } }
            int face, other; float far;
            groundKind(p + downhill * off, face, other, far);
            vec3 cut = strata(alongX ? p.x : p.y, vWorld.y, p, face);
            cut *= 1.0 + 0.22 * clamp(shape.w * 2.5, -1.0, 1.0);                   // light lip, dark foot
            ground = mix(ground, cut, rock);
          }
          float beach = vWorld.y - 0.5 * (nNear.r - 0.5) - 0.8 * (nMid.r - 0.5), wet = shore * smoothstep(${(SEA + 0.42).toFixed(2)}, ${(SEA + 0.1).toFixed(2)}, vWorld.y + 0.2 * (nNear.r - 0.5));
          ground = mix(ground, surfaceColor(${S('sand')}, p, rough2) * (1.0 - 0.28 * wet), shore * smoothstep(${(SEA + 0.95).toFixed(2)}, ${(SEA + 0.75).toFixed(2)}, beach) * (1.0 - 0.8 * rock));
          landRough = mix(landRough, 0.5, wet);
        }
        diffuseColor.rgb = ground;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = landRough;')
      .replace('#include <normal_fragment_maps>', `
        // finer than the vertex normals, so that the edges of benches are crisp
        normal = normalize((viewMatrix * vec4(mix(normalize(inverseTransformDirection(normal, viewMatrix)), shape.xyz, smoothstep(0.03, 0.12, steep)), 0.0)).xyz);`);
  });
}

function sideMaterial(uniforms) {
  return standard('side', uniforms, (shader) => {
    worldVarying(shader);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nattribute float wet;\nvarying float vWet;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvWet = wet;');
  }, (shader) => {
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying float vWet;\n${LAND}\n${WATER}`)
      .replace('#include <color_fragment>', `
        vec2 p = vWorld.xz;
        sampleNoise(p);
        vec3 outward = normalize(cross(dFdx(vWorld), dFdy(vWorld))), toEye = normalize(cameraPosition - vWorld), shine = vec3(0.0);
        float py = fwidth(vWorld.y), u = p.x + p.y;
        if (vWet > 0.5) {
          diffuseColor.rgb = throughWater(vWorld, refract(-toEye, outward, 0.75));
          shine = mirrored(toEye, outward, vec2(u, vWorld.y)) * 0.2 + diffuseColor.rgb * skyHorizon * 0.45 + skyHorizon * ( 0.35 * smoothstep(1.5 * py + 0.1, 0.0, level - vWorld.y));
        } else {
          int first, second; float border;
          groundKind(p - outward.xz * 0.5, first, second, border);
          float down = groundAt(p) - vWorld.y, ragged = 0.35 * (nNear.a - 0.5) + 0.5 * (nMid.g - 0.5);
          vec4 n = texture2D(tNoise, vec2(u, vWorld.y) / 13.0);
          vec3 soil = strata(u, vWorld.y, p, ${S('dirt')});
          if (groundAt(p) < ${(SEA + 0.8).toFixed(1)} && shoreAt(p) > 0.5) soil = mix(soil, lin(vec3(0.90, 0.81, 0.61)), smoothstep(0.1, 0.0, down - 1.2 - ragged));
          else if (first == ${S('grass')} || first == ${S('meadow')}) {
            soil = mix(soil, lin(vec3(0.47, 0.34, 0.23) * (0.85 + 0.3 * n.b)), smoothstep(0.12, 0.0, down - 1.5 - ragged));
            soil = mix(soil, grassColor(p, first == ${S('meadow')} ? 1.0 : 0.0) * 0.86, smoothstep(0.1, 0.0, down - 0.42 - 0.7 * ragged));
          } else soil = mix(soil, surfaceColor(first, vec2(u, vWorld.y), border) * 0.9, smoothstep(0.1, 0.0, down - 0.7 - 0.3 * ragged));
          diffuseColor.rgb = soil * (1.0 - 0.25 * smoothstep(${BASE + 2}.0, ${BASE}.0, vWorld.y));
        }`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vWet > 0.5 ? 0.3 : 0.95;')
      .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance = shine;');
  });
}

function waterMaterial(uniforms) {
  return standard('water', uniforms, worldVarying, (shader) => {
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${LAND}\n${WATER}
        float swell(vec2 p) {
          vec2 q = vec2(0.45 * dot(p, vec2(0.6, -0.8)), dot(p, vec2(0.8, 0.6)));          // crests lie across the wind
          return texture2D(tNoise, q / 47.0 + vec2(0.3 * time, time) * 0.0026).r + 0.32 * texture2D(tNoise, q.yx / 19.0 - vec2(time, -0.4 * time) * 0.0060).r;
        }`)
      .replace('#include <color_fragment>', `
        vec2 p = vWorld.xz;
        float here = texelFetch(tWater, clamp(ivec2((p + 0.5 * worldSize) / ${CELL.toFixed(1)}), ivec2(0), textureSize(tWater, 0) - 1), 0).r;
        if (level < ${SEA.toFixed(1)} ? abs(here - 0.5) > 0.1 : here < 0.9) discard;
        vec3 toEye = normalize(cameraPosition - vWorld);
        float px = length(fwidth(p)), e = max(0.6, 0.7 * px), s0 = swell(p);
        vec2 slope = vec2(s0 - swell(p + vec2(e, 0.0)), s0 - swell(p + vec2(0.0, e))) / e * 1.5 / (1.0 + 0.9 * px);
        vec3 ripple = normalize(vec3(slope.x, 1.0, slope.y));
        vec4 shape = groundShape(p, 1.0), n = texture2D(tNoise, p / 13.0 + 0.002 * time), l = texture2D(tNoise, p / 5.0 - 0.003 * time);
        float depth = level - groundAt(p), rise = length(shape.xz) / shape.y, off = depth / max(rise, 0.05);     // off: metres to the shore
        vec3 sea = throughWater(vWorld, refract(-toEye, normalize(ripple * vec3(0.7, 1.0, 0.7)), 0.75));
        // foam: a line that breathes along every edge, and small waves that run up the beaches
        float lace = 0.55 * l.b + 0.45 * n.g, breath = 0.5 + 0.5 * sin(0.45 * time + 14.0 * nMidAt(p));
        float foam = smoothstep(0.35 + 0.45 * breath, 0.05, off - 0.9 * (lace - 0.4));
        float run = fract(0.035 * time + 0.8 * nMidAt(p + 90.0)), crest = off - 6.5 * (1.0 - run) + 1.6 * (n.r - 0.5);
        foam = max(foam, smoothstep(0.55, 0.0, abs(crest)) * smoothstep(0.35, 0.6, lace + 0.25 * run) * smoothstep(0.0, 0.35, run) * smoothstep(1.0, 0.8, run) * smoothstep(0.55, 0.3, rise) * 0.8);
        if (level < ${SEA.toFixed(1)}) foam = max(foam, 0.8 * smoothstep(0.5, 0.8, lace + 0.2 * l.r + 0.9 * (texture2D(tNoise, p / 37.0 + 0.05 * time).r - 0.5)));             // it comes in with a rush
        foam *= 0.9;
        diffuseColor.rgb = mix(sea, vec3(0.88, 0.92, 0.92), foam);
        vec3 shine = mirrored(toEye, ripple, p) * (1.0 - foam);
        // glints: sparks that come and go, about the same size on the screen at every zoom
        float cell = exp2(ceil(log2(px * 4.0)));
        vec2 q = p / cell, i = floor(q);
        float h = hash2(i), spark = smoothstep(0.985, 1.0, sin(time * (0.5 + h) + 40.0 * h)) * step(0.62, texture2D(tNoise, p / 71.0 + 0.0015 * time).r + 0.35 * (h - 0.5));
        shine += sunColor * 0.4 * spark * smoothstep(0.85 * px / cell, 0.25 * px / cell, length(fract(q) - 0.3 - 0.4 * vec2(h, fract(h * 31.0)))) * smoothstep(1.0, 4.0, off) * (1.0 - 0.6 * night);`)
      .replace('float swell', 'float nMidAt(vec2 p) { return texture2D(tNoise, p / 120.0).r; }\n        float swell')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix(0.16, 0.8, foam);')
      .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance = shine;')
      .replace('#include <normal_fragment_maps>', 'normal = normalize((viewMatrix * vec4(ripple, 0.0)).xyz);')
      .replace('#include <lights_fragment_maps>', '#include <lights_fragment_maps>\n        radiance = vec3(0.0);                 // it mirrors the real sky instead')
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
        // the path of light under a low sun or moon: bright, but not a white sheet that hides the waves
        vec3 glare = reflectedLight.directSpecular;
        float most = mix(0.5 + 0.5 * night, 4.0, smoothstep(0.55, 0.8, sunDirection.y));
        reflectedLight.directSpecular = glare / (1.0 + max(glare.r, max(glare.g, glare.b)) / most);`);
  });
}
