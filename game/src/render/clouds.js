// Clouds: their shadows drift over the land (made in the pipeline's compose pass), and a few small puffs hang in the
// sky behind the slab.  Those on the camera's side shrink away, so that they never come between it and the scene.  Setting: `clouds`.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { seeded, smooth } from '../util.js';
import { withGBuffer } from './pipeline.js';

const COUNT = 13;

export function install(game) {
  const random = seeded(5), puffs = new THREE.InstancedMesh(puff(), withGBuffer(new THREE.MeshStandardMaterial({ name: 'cloud', roughness: 1, flatShading: true, emissive: '#8fa9c4', emissiveIntensity: 0.25 })), COUNT);
  puffs.frustumCulled = false;
  const list = Array.from({ length: COUNT }, (_, i) => ({ angle: (i + 0.7 * random()) / COUNT * 6.283, away: 40 + 80 * random(), y: 20 + 38 * random(), size: 13 + 13 * random(), turn: 6.283 * random() }));
  const at = new THREE.Object3D(), ahead = new THREE.Vector3();
  game.scene.add(puffs);
  game.on('frame', () => {
    const { clouds } = game.settings, day = 1 - game.sky.night;
    puffs.visible = clouds;
    game.pipeline.settings.clouds = clouds ? 0.2 + 0.55 * smooth(0, 1, day) : 0;
    if (!clouds) return;
    puffs.material.emissiveIntensity = 0.04 + 0.22 * day;
    game.view.camera.getWorldDirection(ahead).setY(0).normalize();
    list.forEach((c, i) => {
      const a = c.angle + game.clock.world * 0.0011, x = Math.cos(a), z = Math.sin(a);
      const r = (game.world.size / 2 + c.away) / (x ** 6 + z ** 6) ** (1 / 6);          // a rounded square round the slab
      at.position.set(x * r, c.y, z * r);
      at.rotation.y = c.turn - a;
      at.scale.set(1.25, 0.8, 1).multiplyScalar(c.size * smooth(0.05, 0.45, x * ahead.x + z * ahead.z) + 1e-4);
      at.updateMatrix();
      puffs.setMatrixAt(i, at.matrix);
    });
    puffs.instanceMatrix.needsUpdate = true;
  });
}

/** A heap of balls with a flat underside. */
function puff() {
  const balls = [[0, 0.35, 0, 1], [1.05, 0.1, 0.15, 0.72], [-1.0, 0.12, -0.1, 0.78], [0.4, 0.15, 0.7, 0.66], [-0.45, 0.1, 0.62, 0.6], [0.35, 0.2, -0.68, 0.62], [1.75, -0.1, 0.05, 0.42], [-1.7, -0.05, 0.1, 0.46]];
  const g = mergeGeometries(balls.map(([x, y, z, r]) => new THREE.IcosahedronGeometry(r, 2).rotateY(x * 9).translate(x, y, z)));
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) if (p.getY(i) < -0.25) p.setY(i, -0.25 + 0.12 * (p.getY(i) + 0.25));
  g.computeVertexNormals();
  return g;
}
