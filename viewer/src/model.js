// Loads the kit and flattens it for drawing.
//
// The .glb is a deep tree: band / show:<item> / nested instances, ~13k mesh nodes sharing ~1.9k meshes.
// Drawing those as separate objects is slow, so they become one BatchedMesh per material.  The tree is
// only used to work out the list of top-level items.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const MIRROR = new THREE.Matrix4().makeScale(-1, 1, 1);

// A mirrored instance reverses triangle winding, which a batch cannot express per instance.  So mirrored
// instances use a mirrored copy of the geometry and an unmirrored matrix.
function mirrored(geometry) {
  const g = geometry.clone().applyMatrix4(MIRROR);
  const index = g.index.array;
  for (let i = 0; i < index.length; i += 3) [index[i], index[i + 1]] = [index[i + 1], index[i]];
  return g;
}

export async function loadModel(url, onProgress) {
  const { scene } = await new GLTFLoader().loadAsync(url, onProgress);
  scene.updateMatrixWorld(true);

  const items = [];
  const perMaterial = new Map();      // material -> [{ geometry, matrix, flip }]
  let triangles = 0;
  const v = new THREE.Vector3();

  for (const band of scene.children) {
    const bandName = band.userData.name.replace('MVK.Showcase.', '');
    const bandItems = band.children.map((node) => {
      const box = new THREE.Box3();
      node.traverse((mesh) => {
        if (!mesh.isMesh) return;
        const { geometry, material, matrixWorld } = mesh;
        const position = geometry.attributes.position;      // exact: boxes of rotated boxes are too big
        for (let i = 0; i < position.count; i++) box.expandByPoint(v.fromBufferAttribute(position, i).applyMatrix4(matrixWorld));
        if (!perMaterial.has(material)) perMaterial.set(material, []);
        perMaterial.get(material).push({ geometry, matrix: matrixWorld, flip: matrixWorld.determinant() < 0 });
        triangles += geometry.index.count / 3;
      });
      return { name: node.userData.name.replace('show:', ''), band: bandName, box };
    });
    // Put them in the order they stand: row by row from the front, small to large.  A row shares its front line.
    bandItems.sort((a, b) => b.box.max.x - a.box.max.x);
    bandItems.forEach((item, i) => {
      const previous = bandItems[i - 1];
      item.row = !previous ? 0 : previous.row + (previous.box.max.x - item.box.max.x > 0.1);
    });
    bandItems.sort((a, b) => a.row - b.row || a.box.min.z - b.box.min.z);
    items.push(...bandItems);
  }

  const group = new THREE.Group();
  for (const [material, instances] of perMaterial) {
    const variants = new Map();       // geometry -> [plain, mirrored]
    let vertices = 0, indices = 0;
    for (const inst of instances) {
      if (!variants.has(inst.geometry)) variants.set(inst.geometry, [null, null]);
      const pair = variants.get(inst.geometry);
      if (!pair[+inst.flip]) {
        pair[+inst.flip] = { geometry: inst.flip ? mirrored(inst.geometry) : inst.geometry };
        vertices += inst.geometry.attributes.position.count;
        indices += inst.geometry.index.count;
      }
      inst.variant = pair[+inst.flip];
    }
    const batch = new THREE.BatchedMesh(instances.length, vertices, indices, material);
    batch.name = material.name;
    batch.sortObjects = false;
    batch.castShadow = batch.receiveShadow = true;
    const m = new THREE.Matrix4();
    for (const { variant, matrix, flip } of instances) {
      variant.id ??= batch.addGeometry(variant.geometry);
      m.copy(matrix);
      if (flip) m.multiply(MIRROR);
      batch.setMatrixAt(batch.addInstance(variant.id), m);
    }
    group.add(batch);
  }
  return { group, items, materials: [...perMaterial.keys()], triangles };
}
