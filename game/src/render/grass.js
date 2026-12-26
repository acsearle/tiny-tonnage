// Grass: tufts of blades and flowers round the point the camera looks at, for close views.  Setting: `grass`.
//
// Two carpets of instances, a fine one for close-ups and a coarse one for the middle distance.  A carpet is a grid of
// SIDE x SIDE tufts that covers the ground round the view for ever by wrapping: nothing is computed per tuft in script.  The
// vertex shader puts each tuft at a random spot of its grid square, asks the ground for height, slope and kind, and shrinks
// it to nothing where grass has no business.  `bare` is a texture of places that are covered by roads, rails and things.
import * as THREE from 'three';
import { clamp, smooth } from '../util.js';
import { eachCell } from '../footprint.js';
import { SEA, SURFACES } from '../world.js';
import { withGBuffer } from './pipeline.js';
import { GROUND } from './terrain.js';
import { shared } from '../kit.js';

const SIDE = 230;
// spacing: metres between tufts; from .. to: metres per pixel between which it fades away; tall: size of the blades
const CARPETS = [
  { spacing: 0.36, from: 0.026, to: 0.044, tall: 1, blades: 5 },
  { spacing: 1.0, from: 0.075, to: 0.125, tall: 1.6, blades: 5 },
];

export function install(game) {
  const { terrain, world, view } = game, bare = { value: null };
  const carpets = CARPETS.map((c) => {
    const uniforms = { ...terrain.uniforms, ...shared, bare, middle: { value: new THREE.Vector2() }, pixel: { value: 1 }, spacing: { value: c.spacing }, tall: { value: c.tall }, amount: { value: 0 } };
    const mesh = new THREE.Mesh(tufts(c.blades), withGBuffer(material(uniforms)));
    mesh.frustumCulled = false;
    mesh.receiveShadow = true;
    mesh.visible = false;
    game.scene.add(mesh);
    return { ...c, mesh, uniforms };
  });

  let dirty = 1;
  const touch = () => { dirty = 3; };                          // a few frames later: strokes send many changes
  for (const e of ['statics', 'network', 'loaded']) game.on(e, touch);

  /** Mark what covers the ground, on a grid of 1 m. */
  const cover = () => {
    const n = world.size;
    if (bare.value?.image.width !== n) {
      bare.value?.dispose();
      bare.value = new THREE.DataTexture(new Uint8Array(n * n), n, n, THREE.RedFormat);
      bare.value.magFilter = bare.value.minFilter = THREE.LinearFilter;
    }
    const data = bare.value.image.data.fill(0), r = n / 2;
    game.floors.at(0, 0);
    game.floors.paved.forEach((is, k) => { if (is) data[k] = 255; });                 // slabs, also those under a roof
    const mark = (x, z) => { const i = Math.floor(x + r), j = Math.floor(z + r); if (i >= 0 && j >= 0 && i < n && j < n) data[j * n + i] = 255; };
    for (const track of game.network.tracks.values()) {
      const half = track.type.width / 2 + 0.7, p = {};
      for (let s = 0; s <= track.length; s += 0.7) {
        track.at(s, p);
        if (p.y - world.height(p.x, p.z) > 1) continue;        // under a bridge it grows on
        for (let o = -half; o <= half; o += 0.7) mark(p.x + Math.sin(p.h) * o, p.z + Math.cos(p.h) * o);
      }
    }
    for (const { x, z, reach, edges } of game.network.graphs.road.nodes) {        // turning circles and junctions
      if (edges.length !== 2) for (let i = -reach; i <= reach; i += 0.7) for (let j = -reach; j <= reach; j += 0.7) if (Math.hypot(i, j) < reach) mark(x + i, z + j);
    }
    for (const actor of game.actors.values()) {
      if (actor.drives || actor.held || actor.y - world.height(actor.x, actor.z) > 1) continue;
      const { x, z, h } = actor;                               // not .obj: cranes roll
      eachCell(actor.footprint, x, z, h, (px, pz, solid, top) => { if (solid || top < 0.5) mark(px, pz); });
    }
    bare.value.needsUpdate = true;
  };

  game.on('frame', () => {
    if (dirty && --dirty === 0) cover();
    const { mpp } = view.now, on = game.settings.grass;
    terrain.dots.value = on ? smooth(0.05, 0.125, mpp) : 1;
    for (const { mesh, uniforms: u, from, to } of carpets) {
      u.amount.value = on && bare.value ? clamp((to - mpp) / (to - from), 0, 1) : 0;
      mesh.visible = u.amount.value > 0;
      u.pixel.value = mpp;
      u.middle.value.set(clamp(view.now.x, -world.size / 2, world.size / 2), clamp(view.now.z, -world.size / 2, world.size / 2));
    }
  });
}

/** One tuft: blades (a triangle each), and a flower that most tufts fold away.  `blade`: which side, how far up, angle, kind (0 blade, 1 flower). */
function tufts(blades) {
  const blade = [], index = [];
  for (let b = 0; b < blades; b++) {
    const a = b / blades * 6.283 + 0.4 * b;
    blade.push(-1, 0, a, 0, 1, 0, a, 0, 0, 1 - 0.13 * (b % 3), a, 0);
    index.push(3 * b, 3 * b + 1, 3 * b + 2);
  }
  const f = blades * 3;
  for (let k = 0; k < 6; k++) blade.push(1, 1, k * 1.0472, 1);
  for (let k = 1; k < 5; k++) index.push(f, f + k, f + k + 1);
  const g = new THREE.InstancedBufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(blade.length / 4 * 3), 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(Array.from({ length: blade.length / 4 * 3 }, (_, i) => +(i % 3 === 1)), 3));
  g.setAttribute('blade', new THREE.Float32BufferAttribute(blade, 4));
  g.setIndex(index);
  g.instanceCount = SIDE * SIDE;
  return g;
}

function material(uniforms) {
  const m = new THREE.MeshStandardMaterial({ name: 'grass', roughness: 0.95, side: THREE.DoubleSide });
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
        attribute vec4 blade;
        uniform sampler2D bare;
        uniform vec2 middle;
        uniform float spacing, tall, amount, time, pixel;
        varying vec3 vTint;
        ${GROUND}
        const float SIDE = ${SIDE}.0;`)
      .replace('#include <begin_vertex>', `
        vec3 transformed = vec3(0.0, -1000.0, 0.0);
        vTint = vec3(0.0);
        vec2 cell = vec2(gl_InstanceID % ${SIDE}, gl_InstanceID / ${SIDE});
        cell += SIDE * floor(middle / spacing / SIDE - cell / SIDE + 0.5);                // the copy of this square nearest to the middle
        float h = hash2(cell), h2 = fract(h * 57.31), h3 = fract(h * 913.7);
        vec2 p = (cell + vec2(h, h2)) * spacing;
        float away = length(p - middle) / (0.5 * SIDE * spacing);
        float size = smoothstep(0.0, 0.25, amount * 1.25 - h3) * smoothstep(1.0, 0.8, away + 0.15 * h2);
        vec4 seen = projectionMatrix * viewMatrix * vec4(p.x, groundAt(p), p.y, 1.0);
        if (size > 0.0 && all(lessThan(abs(p), vec2(0.5 * worldSize - 0.05))) && all(lessThan(abs(seen.xy), vec2(1.06 * seen.w)))) {
          int first, second; float border;
          groundKind(p, first, second, border);
          float meadow = first == ${SURFACES.indexOf('meadow')} ? 1.0 : 0.0, y = groundAt(p);
          vec4 shape = groundShape(p, 0.9);
          vNormal = normalMatrix * shape.xyz;
          size *= first == ${SURFACES.indexOf('grass')} || meadow > 0.0 ? 1.0 : 0.0;
          size *= smoothstep(0.28, 0.20, 1.0 - shape.y) * max(1.0 - shoreAt(p), smoothstep(${(SEA + 1.1).toFixed(2)}, ${(SEA + 1.5).toFixed(2)}, y));
          size *= 1.0 - smoothstep(0.1, 0.5, textureLod(bare, p / worldSize + 0.5, 0.0).r);
          float patches = textureLod(tNoise, p / 53.0, 0.0).r, clump = textureLod(tNoise, p / 7.0, 0.0).r;
          size *= mix(0.55 + 0.75 * clump, 0.9 + 0.6 * clump, meadow);
          if (size > 0.05) {
            // a verge is mown: meadows are lower beside roads and buildings
            float near = 0.0;
            if (meadow > 0.0) for (int i = 0; i < 4; i++) near = max(near, textureLod(bare, (p + 2.6 * vec2(i < 2 ? float(i * 2 - 1) : 0.0, i < 2 ? 0.0 : float(i * 2 - 5))) / worldSize + 0.5, 0.0).r);
            float high = tall * size * mix(0.24, mix(0.40, 0.20, near), meadow) * (0.75 + 0.5 * h2), a = blade.z + 6.283 * h;
            vec2 out2 = vec2(cos(a), sin(a)), wind = vec2(0.9, 0.35) * (textureLod(tNoise, p / 60.0 - time * vec2(0.010, 0.004), 0.0).r - 0.42 + 0.05 * sin(time * 1.4 + 9.0 * h));
            vec3 ground = grassColor(p, meadow);
            if (blade.w < 0.5) {
              float up = blade.y, thick = mix(0.036, 0.040, meadow) * tall * tall;
              transformed = vec3(p.x, y, p.y);
              transformed.xz += out2 * (0.02 + 0.05 * tall) * h2 + vec2(-out2.y, out2.x) * blade.x * thick + up * high * (0.55 * out2 * (0.3 + h3) + 1.1 * wind);
              transformed.y += up * high - 0.02;
              vTint = ground * mix(0.80, 1.36 + 0.40 * (h2 - 0.5) + 0.10 * meadow, up);
            } else if (h3 < mix(0.006, 0.16, meadow) * smoothstep(0.38, 0.62, patches) * 2.0) {
              float k = fract(h * 331.0), wide = clamp(1.7 * pixel, 0.045, 0.12) * (0.8 + 0.5 * h2);
              transformed = vec3(p.x, y + high * mix(0.8, 1.25, h2), p.y);
              // a small round head that looks half up, half at the camera
              vec3 look = normalize(normalize(cameraPosition - transformed) + vec3(0.0, 0.8, 0.0)), sideways = normalize(vec3(look.z, 0.0, -look.x));
              transformed += wide * (cos(blade.z) * sideways + sin(blade.z) * cross(look, sideways));
              transformed.xz += high * 1.1 * wind;
              vTint = k < 0.4 ? vec3(0.95, 0.93, 0.87) : k < 0.7 ? vec3(0.95, 0.68, 0.06) : k < 0.85 ? vec3(0.86, 0.12, 0.09) : vec3(0.40, 0.32, 0.88);
            }
          }
        }`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vTint;')
      .replace('#include <color_fragment>', 'diffuseColor.rgb = vTint;')
      .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\nnormal = normalize(vNormal);');          // like the ground, on both sides
  };
  m.customProgramCacheKey = () => 'grass';
  return m;
}
