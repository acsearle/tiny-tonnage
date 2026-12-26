// Loads the kit and flattens it for drawing.
//
// The .glb is a deep tree: band / show:<item> / nested instances, ~13k mesh nodes sharing ~1.9k meshes.
// Drawing those as separate objects is slow, so they become one BatchedMesh per material.  The tree is
// only used to work out the list of top-level items.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Lamp } from './lamps.js';

const MIRROR = new THREE.Matrix4().makeScale(-1, 1, 1);

// A mirrored instance reverses triangle winding, which a batch cannot express per instance.  So mirrored
// instances use a mirrored copy of the geometry and an unmirrored matrix.
function mirrored(geometry) {
  const g = geometry.clone().applyMatrix4(MIRROR);
  const index = g.index.array;
  for (let i = 0; i < index.length; i += 3) [index[i], index[i + 1]] = [index[i + 1], index[i]];
  return g;
}

/** `addMotion(find)` may add a band of machines that move: { group, items: [{ name, node, ... }] }. */
const scratch = new THREE.Matrix4(), scratchBox = new THREE.Box3();
function write({ batch, id, matrix, flip }) {
  scratch.copy(matrix);
  if (flip) scratch.multiply(MIRROR);
  batch.setMatrixAt(id, scratch);
}

/** Copy a live item's node matrices to its batch instances and lamps, after its nodes have moved. */
export function refresh(item) {
  item.box.makeEmpty();
  for (const lamp of item.lamps) lamp.update();
  for (const inst of item.live) {
    write(inst);
    if (!inst.geometry.boundingBox) inst.geometry.computeBoundingBox();
    item.box.union(scratchBox.copy(inst.geometry.boundingBox).applyMatrix4(inst.matrix));
  }
}

export async function loadModel(url, onProgress, addMotion) {
  const { scene } = await new GLTFLoader().loadAsync(url, onProgress);
  scene.updateMatrixWorld(true);

  const items = [];
  const perMaterial = new Map();      // material -> [{ geometry, matrix, flip }]
  let triangles = 0;
  const collect = (mesh) => {
    const { geometry, material, matrixWorld } = mesh;
    if (!perMaterial.has(material)) perMaterial.set(material, []);
    const inst = { mesh, geometry, matrix: matrixWorld, flip: matrixWorld.determinant() < 0 };
    perMaterial.get(material).push(inst);
    triangles += geometry.index.count / 3;
    return inst;
  };
  const v = new THREE.Vector3();
  const lamps = [];
  const addLamp = (light) => { const lamp = new Lamp(light); lamps.push(lamp); return lamp; };

  for (const band of scene.children) {
    const bandName = band.userData.name.replace('MVK.Showcase.', '');
    const bandItems = band.children.map((node) => {
      const box = new THREE.Box3();
      node.traverse((mesh) => {
        if (mesh.isLight) addLamp(mesh);
        if (!mesh.isMesh) return;
        const { geometry, matrixWorld } = mesh;
        const position = geometry.attributes.position;      // exact: boxes of rotated boxes are too big
        for (let i = 0; i < position.count; i++) box.expandByPoint(v.fromBufferAttribute(position, i).applyMatrix4(matrixWorld));
        collect(mesh);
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

  if (addMotion) {
    // any kit item in the file can be copied: by exact name first, else by the start of its name
    const find = (name) => {
      let best = null;
      scene.traverse((node) => {
        const own = node.userData.name ?? '';
        if (own === 'show:' + name) best = node;
        else if (!best && own.startsWith('show:' + name)) best = node;
      });
      if (!best) throw new Error(`no ${name} in ${url}: re-run build.py and export_gltf.py`);
      return best;
    };
    const motion = addMotion(find);
    motion.group.updateMatrixWorld(true);
    motion.group.traverse((mesh) => { if (mesh.isMesh) mesh.userData.instance = collect(mesh); });
    motion.group.traverse((node) => { if (node.isLight) node.userData.lamp = addLamp(node); });
    for (const item of motion.items) {
      const live = [], lit = [];
      item.node.traverse((node) => {
        if (node.isMesh) live.push(node.userData.instance);
        if (node.isLight) lit.push(node.userData.lamp);
      });
      items.push({ ...item, band: 'Motion', box: new THREE.Box3(), live, lamps: lit });
    }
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
    for (const inst of instances) {
      inst.variant.id ??= batch.addGeometry(inst.variant.geometry);
      inst.batch = batch;
      inst.id = batch.addInstance(inst.variant.id);
      write(inst);
    }
    group.add(batch);
  }
  for (const item of items) if (item.live) refresh(item);
  return { group, items, lamps, materials: [...perMaterial.keys()], triangles };
}
