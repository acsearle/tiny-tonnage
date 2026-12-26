// Flags on the 'flag' points of the kit: instanced cloth that waves in the vertex shader, out along the wind.  Poles that carry
// their own cloth or a windsock (joint 'fan' without a behaviour) are turned with the wind.
import * as THREE from 'three';
import { SCHEMES } from '../palette.js';
import { withGBuffer } from '../render/pipeline.js';
import { windFrom } from '../brains/spin.js';
import { shared } from '../kit.js';
import { air } from './particles.js';

const MOST = 256;

export class Flags {
  constructor(game) {
    this.game = game;
    this.list = [];
    this.vanes = [];
    const cloth = new THREE.PlaneGeometry(1, 1, 14, 4).translate(0.5, 0, 0);
    this.look = new THREE.InstancedBufferAttribute(new Float32Array(MOST * 4), 4);         // second colour, pattern
    cloth.setAttribute('aLook', this.look);
    const material = new THREE.MeshStandardMaterial({ name: 'flag', roughness: 0.75, side: THREE.DoubleSide });
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, { times: air.times, night: shared.night });
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>
          attribute vec4 aLook;
          uniform vec3 times;
          varying vec2 vCloth;
          flat varying vec4 vLook;
          vec2 fold(float x, float seed) {          // sideways, and its slope
            float a = 7.5 * x - times.z * 5.5 + seed, b = 13.0 * x - times.z * 8.3 + 2.0 * seed, k = 0.13 * sqrt(x);
            return vec2(k * sin(a) + 0.3 * k * sin(b), k * 7.5 * cos(a) + 0.3 * k * 13.0 * cos(b));
          }`)
        .replace('#include <beginnormal_vertex>', `
          float seed = instanceMatrix[3].x + instanceMatrix[3].z;
          vec2 folded = fold(position.x, seed + 1.2 * position.y);
          vec3 objectNormal = normalize(vec3(-folded.y * 0.8, 0.0, 1.0));`)
        .replace('#include <begin_vertex>', `
          vec3 transformed = vec3(position.x * 0.97, position.y - 0.16 * position.x * position.x + 0.03 * sin(times.z * 3.0 + 5.0 * position.x), folded.x);
          vCloth = uv; vLook = aLook;`);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', '#include <common>\nvarying vec2 vCloth;\nflat varying vec4 vLook;')
        .replace('#include <color_fragment>', `#include <color_fragment>
          vec2 c = vCloth - 0.5;
          float w = 0.02, mark = vLook.w < 0.5 ? smoothstep(0.17 + w, 0.17, abs(c.y))                         // a band,
            : vLook.w < 1.5 ? smoothstep(0.30 + w, 0.30, abs(c.x) * 1.5 + abs(c.y))                              // a diamond,
            : vLook.w < 2.5 ? smoothstep(0.24 + w, 0.24, length(c * vec2(1.6, 1.0)))                              // a disc,
            : smoothstep(w, 0.0, vCloth.x * 1.2 - 0.5 + abs(c.y));                                                 // a wedge at the hoist
          diffuseColor.rgb = mix(diffuseColor.rgb, vLook.rgb, mark);`);
    };
    const mesh = this.mesh = new THREE.InstancedMesh(cloth, withGBuffer(material), MOST);
    mesh.setColorAt(0, white);
    mesh.count = 0;
    mesh.frustumCulled = false;
    mesh.castShadow = mesh.receiveShadow = true;
    game.scene.add(mesh);
  }

  use(actors) {
    this.list.length = this.vanes.length = 0;
    for (const actor of actors) {
      const { model } = actor, fan = model.joints.fan;
      if (fan && fan.type === 'yaw' && !actor.brain) this.vanes.push({ actor, fan });
      for (const [name, node] of Object.entries(model.points)) {
        if (!/^flag\d*$/.test(name) || node.parent.userData.rec?.joint || this.list.length === MOST) continue;
        const afloat = actor.entry.on === 'water', length = afloat ? THREE.MathUtils.clamp(0.7 + model.size.x * 0.011, 0.8, 3.2) : 2.6;
        this.list.push({ actor, node, length, number: +name.slice(4) || 0 });
      }
    }
    this.#dye();
  }

  update() {
    const { list, mesh, game } = this, h = windFrom(game.clock.world) + Math.PI, t = air.seconds;
    for (const { actor, fan } of this.vanes) {
      fan.set((h - actor.h) * 180 / Math.PI + 7 * Math.sin(t * 1.1 + actor.x) + 3 * Math.sin(t * 2.7 + actor.z));
      actor.sync();
    }
    mesh.count = list.length;
    list.forEach((f, i) => {
      at.position.setFromMatrixPosition(f.node.matrixWorld);
      at.position.y -= f.length * 0.32;
      at.rotation.y = h + 0.12 * Math.sin(t * 0.8 + i);
      at.scale.set(f.length, f.length * 0.62, f.length);
      at.updateMatrix();
      mesh.setMatrixAt(i, at.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
  }

  /** House colours: from the paint of what the flag stands on. */
  #dye() {
    this.list.forEach((f, i) => {
      const [paint, body, , trim] = SCHEMES[f.actor.model.scheme] ?? SCHEMES['truck-blue'];
      const strong = [paint, trim, body].map((c) => new THREE.Color(c)).sort((a, b) => b.getHSL(hsl).s * (1 - Math.abs(2 * hsl.l - 1)) - a.getHSL(hsl).s * (1 - Math.abs(2 * hsl.l - 1)))[0];
      this.mesh.setColorAt(i, strong);
      this.look.setXYZW(i, 0.92, 0.91, 0.88, (f.actor.obj.id + f.number) % 4);
    });
    this.mesh.instanceColor.needsUpdate = true;
    this.look.needsUpdate = true;
  }
}
const at = new THREE.Object3D(), white = new THREE.Color(1, 1, 1), hsl = {};
