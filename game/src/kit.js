// The kit as the game uses it: geometry pool and one big batch.
//
// Every surface in the game that comes from the kit is drawn by one BatchedMesh with one material: a vertex knows its
// slot (what it is made of), an instance knows its colour scheme.  A Model (model.js) is a tree of nodes whose
// geometries are instances in that batch.
import * as THREE from 'three';
import { SLOTS, SCHEMES } from './palette.js';

const pack = (hex) => parseInt(hex.slice(1), 16);
const schemes = new Map(Object.entries(SCHEMES).map(([k, v]) => [k, v.map(pack)]));
const v4 = new THREE.Vector4();

export async function loadKit(base, onProgress = () => {}) {
  const get = async (name) => {
    const r = await fetch(base + name);
    if (!r.ok) throw new Error(`${name}: ${r.status}.  Run export_game.py (see README.md)`);
    return r;
  };
  const json = await (await get('kit.json')).json();
  const response = await get(import.meta.env.PROD ? 'kit.pack' : 'kit.bin');
  const total = +response.headers.get('content-length') || 0;
  const chunks = [];
  let got = 0;
  for (const reader = response.body.getReader(); ;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    got += value.length;
    onProgress(total ? Math.min(1, got / total) : 0);
  }
  const bytes = new Uint8Array(got);
  let at = 0;
  for (const c of chunks) { bytes.set(c, at); at += c.length; }
  const packed = bytes[0] === 0x1f && bytes[1] === 0x8b;                // the build ships it gzipped (vite.config.js)
  const buffer = packed ? await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : bytes.buffer;
  return new Kit(json, buffer);
}

export class Kit {
  constructor(json, buffer) {
    this.items = json.items;
    this.slots = json.slots;
    this.records = json.geometries;
    this.buffer = buffer;
    this.geometries = [];             // decoded, by index
    this.ids = [];                    // geometry id in the batch, by index
    this.material = kitMaterial(this.slots);
    this.free = { v: 400000, i: 1200000, n: 4096 };
    const batch = this.batch = new THREE.BatchedMesh(this.free.n, this.free.v, this.free.i, this.material);
    batch.sortObjects = false;
    batch.castShadow = batch.receiveShadow = true;
    batch.frustumCulled = false;
    batch.customDepthMaterial = undefined;
    batch.setColorAt = undefined;
    batch._initColorsTexture();
    this.size = { ...this.free };
  }

  /** BufferGeometry of one node. */
  geometry(index) {
    if (this.geometries[index]) return this.geometries[index];
    const { at, v, i, scale, offset } = this.records[index];
    const p = new Int16Array(this.buffer, at, v * 6), b = new Int8Array(this.buffer, at, v * 12);
    const position = new Float32Array(v * 3), normal = new Int8Array(v * 4), slot = new Uint8Array(v * 4);
    for (let k = 0; k < v; k++) {
      for (let a = 0; a < 3; a++) {
        position[3 * k + a] = p[6 * k + a] * scale + offset[a];
        normal[4 * k + a] = b[12 * k + 8 + a];
      }
      slot[4 * k] = b[12 * k + 11];
    }
    const start = at + v * 12;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(position, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(normal, 4, true));
    g.setAttribute('slot', new THREE.BufferAttribute(slot, 4));
    g.setIndex(new THREE.BufferAttribute(Uint32Array.from(v < 65536 ? new Uint16Array(this.buffer, start, i) : new Uint32Array(this.buffer, start, i)), 1));
    this.#panes(position, slot, g.index.array);
    g.computeBoundingBox();
    g.computeBoundingSphere();
    return this.geometries[index] = g;
  }

  /** Number the panes of glass (slot.y, 1..255), so that a window is lit as a whole at night.  Panes close together share a number,
   *  a cab has one for all.  0: a long ribbon, which the shader divides into rooms. */
  #panes(position, slot, index) {
    const glass = this.slots.indexOf('glass'), parent = new Map(), seen = new Map(), all = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
    const find = (v) => { while (parent.get(v) !== v) v = parent.get(v); return v; };
    const grow = (box, v) => { for (let a = 0; a < 3; a++) { const x = position[3 * v + a]; box[a] = Math.min(box[a], x); box[a + 3] = Math.max(box[a + 3], x); } };
    for (let v = 0; v < slot.length / 4; v++) {
      if (slot[4 * v] !== glass) continue;
      const key = `${Math.round(position[3 * v] * 200)},${Math.round(position[3 * v + 1] * 200)},${Math.round(position[3 * v + 2] * 200)}`;
      if (!seen.has(key)) seen.set(key, v);
      parent.set(v, seen.get(key));
      grow(all, v);
    }
    if (!parent.size) return;
    for (let t = 0; t < index.length; t += 3) {
      if (slot[4 * index[t]] !== glass) continue;
      const a = find(index[t]);
      parent.set(find(index[t + 1]), a); parent.set(find(index[t + 2]), a);
    }
    const boxes = new Map(), long = (b) => Math.max(b[3] - b[0], b[5] - b[2]);
    for (const v of parent.keys()) {
      const top = find(v);
      if (!boxes.has(top)) boxes.set(top, [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]);
      grow(boxes.get(top), v);
    }
    const cab = long(all) < 4.5 && all[4] - all[1] < 3.2;
    for (const v of parent.keys()) {
      const b = boxes.get(find(v)), at = (a, size) => Math.floor((b[a] + b[a + 3]) / 2 / size) + 64;
      slot[4 * v + 1] = cab ? 1 : long(b) > 7 ? 0 : 1 + (at(0, 3.1) * 73 + at(1, 2.9) * 151 + at(2, 3.1) * 199) % 255;
    }
  }

  /** Add an instance of geometry `index` to the batch; returns its id. */
  instance(index, scheme) {
    const { batch, size, free } = this;
    if (this.ids[index] === undefined) {
      const g = this.geometry(index), v = g.attributes.position.count, i = g.index.count;
      if (free.v < v || free.i < i) {
        const add = { v: Math.max(size.v, v), i: Math.max(size.i, i) };
        size.v += add.v; size.i += add.i; free.v += add.v; free.i += add.i;
        batch.setGeometrySize(size.v, size.i);
      }
      this.ids[index] = batch.addGeometry(g);
      free.v -= v; free.i -= i;
    }
    if (batch.instanceCount >= size.n) {
      size.n *= 2;
      batch.setInstanceCount(size.n);
    }
    const id = batch.addInstance(this.ids[index]);
    this.paint(id, scheme);
    return id;
  }

  /** Give an instance a colour scheme.  `mark`: lighten it (hovered, selected).  `tall`: its beacons are red. */
  paint(id, scheme, mark = false, tall = false) {
    const c = schemes.get(scheme) ?? schemes.get('building-white');
    v4.set(c[0], c[1], c[2], c[3]);
    if (mark) v4.x = -1 - v4.x;
    if (tall) v4.z = -1 - v4.z;
    const t = this.batch._colorsTexture;
    v4.toArray(t.image.data, id * 4);
    t.needsUpdate = true;
  }

  item(spec) {
    const it = this.items[spec];
    if (!it) throw new Error(`the kit has no ${spec}: re-run export_game.py`);
    return it;
  }
}

// ---------------------------------------------------------------- the material
/** Shared by everything that writes the g-buffer: see render/pipeline.js. */
export const shared = {
  night: { value: 0 },                // 0 day .. 1 night: windows and lenses glow
  time: { value: 0 },                 // world seconds
  real: { value: 0 },                 // real seconds: lamps that flash
};

const linear = (hex) => { const c = new THREE.Color(hex); return [c.r, c.g, c.b]; };

function kitMaterial(slots) {
  const material = new THREE.MeshStandardMaterial({ name: 'kit' });
  const f = (x) => x.toFixed(4);
  const table = slots.map((s) => SLOTS[s] ?? SLOTS.white);
  const n = slots.length, S = (name) => slots.indexOf(name);
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, shared);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
        attribute vec4 slot;
        flat varying int vSlot;
        flat varying float vPane;       // which pane of glass, 0: a ribbon of them
        flat varying vec3 vPaint;
        flat varying float vMark;
        flat varying vec2 vOne;         // a random number for each instance; are its beacons red?
        varying vec3 vLocal;
        vec3 unpackColor(float p) {
          vec3 c = floor(mod(vec3(p / 65536.0, p / 256.0, p), 256.0)) / 255.0;
          return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c));
        }`)
      .replace('#include <color_vertex>', '')
      .replace('#include <project_vertex>', `#include <project_vertex>
        vSlot = int(slot.x + 0.5);
        vPane = slot.y;
        vMark = 0.0;
        vPaint = vec3(1.0);
        vOne = vec2(0.0);
        #ifdef USE_BATCHING_COLOR
          int bi = int(getIndirectIndex(gl_DrawID)), bw = textureSize(batchingColorTexture, 0).x;
          vec4 packed4 = texelFetch(batchingColorTexture, ivec2(bi % bw, bi / bw), 0);
          if (packed4.x < 0.0) { packed4.x = -1.0 - packed4.x; vMark = 1.0; }
          if (packed4.z < 0.0) { packed4.z = -1.0 - packed4.z; vOne.y = 1.0; }
          vOne.x = fract(float(bi) * 0.618034);
          vPaint = unpackColor(vSlot == ${S('body')} ? packed4.y : vSlot == ${S('frame')} ? packed4.z : vSlot == ${S('trim')} ? packed4.w : packed4.x);
        #endif
        vLocal = transformed;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
        flat varying int vSlot;
        flat varying float vPane;       // which pane of glass, 0: a ribbon of them
        flat varying vec3 vPaint;
        flat varying float vMark;
        flat varying vec2 vOne;
        varying vec3 vLocal;
        uniform float night, real;
        const vec4 SLOT[${n}] = vec4[${n}](${table.map(([c, r]) => `vec4(${linear(c).map(f)}, ${f(r)})`).join(', ')});
        const float METAL[${n}] = float[${n}](${table.map(([, , m]) => f(m)).join(', ')});
        float hash3(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }`)
      .replace('#include <color_fragment>', `
        bool painted = vSlot <= ${S('frame')} || vSlot == ${S('trim')};
        diffuseColor.rgb = painted ? vPaint : SLOT[vSlot].rgb;
        if (vSlot == ${S('beacon')} && vOne.y > 0.5) diffuseColor.rgb = vec3(0.72, 0.03, 0.02);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(1.0), 0.05 * vMark);`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = SLOT[vSlot].a;')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = METAL[vSlot];')
      .replace('#include <emissivemap_fragment>', `
        totalEmissiveRadiance = diffuseColor.rgb * 0.10 * vMark;
        if (vSlot == ${S('lens')}) totalEmissiveRadiance += vec3(3.4, 2.7, 1.7) * night;
        if (vSlot == ${S('beacon')}) totalEmissiveRadiance = vOne.y > 0.5       // the same flashes as in fx/lights.js
          ? vec3(6.0, 0.35, 0.2) * (0.12 + 0.88 * night) * smoothstep(0.1, 0.8, sin(real * 3.0 + vOne.x))
          : vec3(5.0, 1.6, 0.15) * (0.25 + 0.75 * night) * smoothstep(0.6, 0.95, sin(real * 6.0 + 6.2832 * vOne.x));
        if (vSlot == ${S('glass')}) {                  // lit rooms, warm: each goes on at its own moment of the dusk, and off and on again
          float pane = hash3((vPane > 0.5 ? vec3(vPane, 3.0, 5.0) : floor(vLocal / vec3(3.1, 2.9, 3.1)) + 7.0) + floor(97.0 * vOne.x));
          float lit = smoothstep(0.0, 0.06, night - 0.05 - 0.8 * fract(pane * 31.0)) * step(fract(pane * 57.0 + real / 300.0), 0.56);
          totalEmissiveRadiance += mix(vec3(1.5, 0.95, 0.42), vec3(1.15, 1.05, 0.85), step(0.8, fract(pane * 13.0))) * lit * (0.35 + 0.65 * fract(pane * 17.0));
        }`);
    material.userData.gbuffer?.(shader);
  };
  return material;
}
