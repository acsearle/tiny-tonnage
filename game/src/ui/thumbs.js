// Pictures of catalogue items, rendered from the kit when they are first wanted and kept in IndexedDB.
//
//   thumbs.image(entry, scheme)     <img> that fills itself in
//   thumbs.want([[entry, scheme]])  render these next
//
// One picture is made in slices of a few milliseconds between frames: decode the geometry piece by piece, draw, read back
// without waiting for the graphics card, encode off the main thread.  When nothing is asked for, the rest of the
// catalogue is rendered bit by bit, so that every column opens with its pictures ready.
import * as THREE from 'three';
import { SCHEMES, SLOTS } from '../palette.js';
import * as idb from './idb.js';

const W = 480, H = 360;               // rendered; stored at half that size
const LOOK = 3;                       // counts changes in how pictures look
const SLICE = 3;                      // ms per frame

export class Thumbs {
  constructor(game) {
    this.game = game;
    this.urls = new Map();            // key -> object URL
    this.waiting = new Map();         // key -> [img, ...]
    this.queue = [];                  // { key, spec, scheme }, most wanted last
    this.job = null;
    this.quiet = 0;                   // frames without a request
    this.busy = 0;                    // pictures on their way back from the graphics card
    this.idle = null;
    this.stats = { made: 0, slices: [] };
    this.studio = new Studio(game);
    Promise.all([this.#recall().catch(console.warn), this.studio.warmUp()]).then(() => game.on('frame', (dt) => this.#frame(dt)));
  }

  key(entry, scheme) { return `${entry.item}|${scheme ?? entry.paints?.[0] ?? ''}`; }
  image(entry, scheme) {
    const img = new Image(), key = this.key(entry, scheme);
    img.alt = '';
    img.draggable = false;
    if (this.urls.has(key)) img.src = this.urls.get(key);
    else {
      img.className = 'pending';
      if (this.waiting.has(key)) this.waiting.get(key).push(img);
      else { this.waiting.set(key, [img]); this.want([[entry, scheme]]); }
    }
    return img;
  }
  want(list) {
    for (const [entry, scheme] of list.toReversed()) {
      const key = this.key(entry, scheme);
      if (this.urls.has(key) || this.job?.key === key) continue;
      const at = this.queue.findIndex((q) => q.key === key);
      this.queue.push(at < 0 ? { key, spec: entry.item, scheme: scheme ?? entry.paints?.[0] } : this.queue.splice(at, 1)[0]);
    }
  }

  /** Pictures from earlier visits, if they show the same kit. */
  async #recall() {
    const version = fingerprint(this.game.kit);
    if (await idb.get('pictures', 'version') !== version) {
      await idb.clear('pictures');
      await idb.put('pictures', version, 'version');
      return;
    }
    const [names, blobs] = await Promise.all([idb.keys('pictures'), idb.all('pictures')]);
    names.forEach((key, i) => { if (key !== 'version') this.#arrive(key, blobs[i]); });
  }
  #arrive(key, blob) {
    if (this.urls.has(key)) return;
    const url = URL.createObjectURL(blob);
    this.urls.set(key, url);
    for (const img of this.waiting.get(key) ?? []) { img.src = url; img.classList.remove('pending'); }
    this.waiting.delete(key);
  }

  #frame(dt) {
    if (this.busy > 1) return;
    if (!this.job) {
      let next = this.queue.pop();
      while (next && this.urls.has(next.key)) next = this.queue.pop();
      if (next) this.quiet = 0;
      else if (++this.quiet > 12 && dt < 0.03 && this.game.actors.size) next = this.#spare();
      if (!next) return;
      this.job = { ...next, work: this.studio.photograph(next.spec, next.scheme) };
    }
    const start = performance.now();
    let state;
    do state = this.job.work.next(); while (!state.done && performance.now() - start < SLICE);
    this.stats.slices.push(performance.now() - start);
    if (!state.done) return;
    const { work, ...job } = this.job, { key } = job;
    this.job = null;
    this.busy++;
    state.value.then((blob) => {
      this.busy--;
      this.stats.made++;
      this.#arrive(key, blob);
      idb.put('pictures', blob, key).catch(() => {});                          // then it is made again next time
    }, () => setTimeout(() => { this.busy--; this.queue.unshift(job); }, 1000));       // the graphics card was taken away for a moment
  }
  /** Something from the catalogue that has no picture yet. */
  #spare() {
    this.idle ??= [...this.game.catalog.values()];
    this.quiet = 8;
    while (this.idle.length) {
      const entry = this.idle.shift(), key = this.key(entry);
      if (!this.urls.has(key)) return { key, spec: entry.item, scheme: entry.paints?.[0] };
    }
    return null;
  }
}

/** Changes when the kit does. */
function fingerprint(kit) {
  const words = new Uint32Array(kit.buffer, 0, kit.buffer.byteLength >> 2);
  let hash = 2166136261;
  for (let i = 0; i < words.length; i += 97) hash = Math.imul(hash ^ words[i], 16777619);
  return `${LOOK}-${words.length}-${Object.keys(kit.items).length}-${hash >>> 0}`;
}

/** A white table under the noon sun of the game. */
class Studio {
  constructor(game) {
    this.kit = game.kit;
    this.renderer = game.renderer;
    this.scene = new THREE.Scene();
    this.scene.environment = game.scene.environment;
    this.scene.environmentIntensity = 0.5;
    this.scheme = { value: [0, 1, 2, 3].map(() => new THREE.Color()) };
    this.material = studioMaterial(this.kit.slots, this.scheme);
    this.sun = new THREE.DirectionalLight('#fff4e0', 3.3);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(1024, 1024);
    this.sun.shadow.radius = 2.5;
    this.scene.add(this.sun, this.sun.target, new THREE.HemisphereLight('#c4e0fa', '#b9b39c', 1.35));
    this.table = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({ color: '#17324a', opacity: 0.26 }));
    this.table.receiveShadow = true;
    this.scene.add(this.table);
    this.camera = new THREE.OrthographicCamera();
    this.target = new THREE.WebGLRenderTarget(W, H, { samples: 4 });
    this.big = new OffscreenCanvas(W, H);
    this.small = new OffscreenCanvas(W / 2, H / 2);
  }

  /** Have the shaders compiled in the background: no hitch at the first picture. */
  warmUp() {
    const mesh = new THREE.Mesh(this.kit.geometry(0), this.material);
    mesh.castShadow = mesh.receiveShadow = true;
    this.scene.add(mesh);
    this.renderer.setRenderTarget(this.target);                   // decides the colour space of the shaders
    const compiled = this.renderer.compileAsync(this.scene, this.camera);
    this.renderer.setRenderTarget(null);
    this.scene.remove(mesh);
    return compiled;
  }

  /** Works in steps: yields often, returns a promise of the picture. */
  *photograph(spec, scheme) {
    const { kit, scene, camera, sun, table, renderer } = this, item = kit.item(spec), root = new THREE.Group();
    const nodes = item.nodes.map((n) => {
      const node = n.geo === undefined ? new THREE.Object3D() : new THREE.Mesh(undefined, this.material);
      node.castShadow = node.receiveShadow = true;
      node.position.fromArray(n.t);
      if (n.q) node.quaternion.fromArray(n.q);
      if (n.s) node.scale.fromArray(n.s);
      return node;
    });
    item.nodes.forEach((n, i) => (n.parent === undefined ? root : nodes[n.parent]).add(nodes[i]));
    root.updateMatrixWorld(true);
    yield;
    for (const [i, n] of item.nodes.entries()) if (n.geo !== undefined) { nodes[i].geometry = kit.geometry(n.geo); yield; }

    // frame it: extent of all parts across the picture
    const box = new THREE.Box3().makeEmpty(), whole = new THREE.Box3().makeEmpty();
    camera.position.set(1, Math.SQRT2 * Math.tan(ELEVATION), 1);
    camera.lookAt(0, 0, 0);
    camera.updateMatrixWorld(true);
    for (const node of nodes) if (node.geometry) {
      const { min, max } = node.geometry.boundingBox;
      for (let k = 0; k < 8; k++) {
        p.set(k & 1 ? max.x : min.x, k & 2 ? max.y : min.y, k & 4 ? max.z : min.z).applyMatrix4(node.matrixWorld);
        whole.expandByPoint(p);
        box.expandByPoint(p.applyMatrix4(camera.matrixWorldInverse));
      }
    }
    const size = whole.getSize(new THREE.Vector3()), radius = size.length() / 2, middle = whole.getCenter(new THREE.Vector3());
    const small = 0.80 + 0.17 * THREE.MathUtils.clamp((Math.log10(radius) + 0.3) / 1.6, 0, 1);       // little things look a little smaller
    const half = Math.max((box.max.x - box.min.x) / 2, (box.max.y - box.min.y) / 2 * W / H, 0.2) / small, x = (box.min.x + box.max.x) / 2, y = (box.min.y + box.max.y) / 2;
    Object.assign(camera, { left: x - half, right: x + half, top: y + half * H / W, bottom: y - half * H / W, near: -4 * radius - 500, far: 4 * radius + 500 });
    camera.updateProjectionMatrix();
    table.position.set(middle.x, Math.min(whole.min.y, 0), middle.z);
    table.scale.setScalar(radius * 6);
    sun.target.position.copy(middle);
    sun.position.set(0.32, 0.86, 0.62).normalize().multiplyScalar(radius * 3).add(middle);
    const c = sun.shadow.camera;
    Object.assign(c, { left: -radius * 1.05, right: radius * 1.05, top: radius * 1.05, bottom: -radius * 1.05, near: radius, far: radius * 6 });
    c.updateProjectionMatrix();
    sun.shadow.normalBias = radius * 0.004;
    const colors = SCHEMES[scheme] ?? SCHEMES['building-white'];
    this.scheme.value.forEach((color, i) => color.set(colors[i]));
    yield;

    scene.add(root);
    renderer.setRenderTarget(this.target);
    renderer.getClearColor(clearColor);
    const alpha = renderer.getClearAlpha();
    renderer.setClearColor(0, 0);
    renderer.clear();
    renderer.render(scene, camera);
    renderer.setClearColor(clearColor, alpha);
    renderer.setRenderTarget(null);
    scene.remove(root);
    for (const node of nodes) node.geometry?.dispose();           // off the graphics card; the decoded arrays stay
    return this.#develop();
  }

  async #develop() {
    const pixels = new Uint8ClampedArray(W * H * 4), image = new ImageData(W, H), from = new Uint32Array(pixels.buffer), to = new Uint32Array(image.data.buffer);
    await this.renderer.readRenderTargetPixelsAsync(this.target, 0, 0, W, H, pixels);
    for (let y = 0; y < H; y++) {
      const row = (H - 1 - y) * W, out = y * W;
      for (let i = 0; i < W; i++) {
        const v = from[row + i], a = v >>> 24;
        if (a === 255 || !a) { to[out + i] = v; continue; }
        const k = 255 / a;                                        // was multiplied by its opacity
        to[out + i] = Math.min(255, (v & 255) * k) | Math.min(255, (v >> 8 & 255) * k) << 8 | Math.min(255, (v >> 16 & 255) * k) << 16 | a << 24;
      }
    }
    this.big.getContext('2d').putImageData(image, 0, 0);
    const context = this.small.getContext('2d');
    context.clearRect(0, 0, W / 2, H / 2);
    context.imageSmoothingQuality = 'high';
    context.drawImage(this.big, 0, 0, W / 2, H / 2);
    return this.small.convertToBlob({ type: 'image/webp', quality: 0.92 });
  }
}
const ELEVATION = Math.asin(1 / Math.sqrt(3)), p = new THREE.Vector3(), clearColor = new THREE.Color();

/** The kit's material (kit.js) for plain meshes, with the tone curve of the game's last pass built in. */
function studioMaterial(slots, scheme) {
  const material = new THREE.MeshStandardMaterial({ name: 'studio' }), f = (x) => x.toFixed(4), S = (name) => slots.indexOf(name);
  const table = slots.map((s) => SLOTS[s] ?? SLOTS.white), linear = (hex) => new THREE.Color(hex).toArray().map(f);
  material.onBeforeCompile = (shader) => {
    shader.uniforms.scheme = scheme;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 slot; flat varying int vSlot;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvSlot = int(slot.x + 0.5);');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
        flat varying int vSlot;
        uniform vec3 scheme[4];
        const vec4 SLOT[${slots.length}] = vec4[${slots.length}](${table.map(([c, r]) => `vec4(${linear(c)}, ${f(r)})`).join(', ')});
        const float METAL[${slots.length}] = float[${slots.length}](${table.map(([, , m]) => f(m)).join(', ')});
        vec3 neutral(vec3 c) {
          float x = min(c.r, min(c.g, c.b)), d = 0.24;
          c -= x < 0.08 ? x - 6.25 * x * x : 0.04;
          float peak = max(c.r, max(c.g, c.b));
          if (peak < 0.76) return c;
          float q = 1.0 - d * d / (peak + d - 0.76);
          return mix(c * q / peak, vec3(q), 1.0 - 1.0 / (0.15 * (peak - q) + 1.0));
        }`)
      .replace('#include <color_fragment>', `diffuseColor.rgb = vSlot == ${S('paint')} ? scheme[0] : vSlot == ${S('body')} ? scheme[1] : vSlot == ${S('frame')} ? scheme[2] : vSlot == ${S('trim')} ? scheme[3] : SLOT[vSlot].rgb;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = SLOT[vSlot].a;')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = METAL[vSlot];')
      .replace('#include <opaque_fragment>', `#include <opaque_fragment>
        float grey = dot(gl_FragColor.rgb, vec3(0.2126, 0.7152, 0.0722));
        gl_FragColor.rgb = sRGBTransferOETF(vec4(neutral(max(vec3(0.0), mix(vec3(grey), gl_FragColor.rgb, 1.12))), 1.0)).rgb;`);
  };
  return material;
}
