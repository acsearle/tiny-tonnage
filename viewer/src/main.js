import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { loadModel, refresh } from './model.js';
import { createMotion } from './motion.js';
import { NightRenderer, withGBuffer } from './night.js';
import * as LOOK from './look.js';

const $ = (id) => document.getElementById(id);
const BANDS = ['Parts', 'Assemblies', 'Vehicles', 'Scenery', 'Scenarios', 'Motion'];

// ---------------------------------------------------------------- renderer, light
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = LOOK.EXPOSURE;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const canvas = renderer.domElement;
document.body.prepend(canvas);

const scene = new THREE.Scene();
scene.background = new THREE.Color(LOOK.BACKGROUND);
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = LOOK.AMBIENT;

const sun = new THREE.DirectionalLight(LOOK.SUN.color, LOOK.SUN.intensity);
const sunDir = new THREE.Vector3(...LOOK.SUN.direction).normalize();
sun.castShadow = true;
sun.shadow.mapSize.setScalar(LOOK.SUN.shadowMap);
scene.add(sun, sun.target);

let night = false, nightRenderer = null;            // nightRenderer: once the lamps are loaded
function setNight(on) {
  night = on;
  const { color, intensity } = on ? LOOK.NIGHT.moon : LOOK.SUN;
  sun.color.set(color);
  sun.intensity = intensity;
  scene.environmentIntensity = on ? LOOK.NIGHT.ambient : LOOK.AMBIENT;
  scene.background.set(on ? LOOK.NIGHT.background : LOOK.BACKGROUND);
  invalidate();
}

// ---------------------------------------------------------------- view state
// Isometric: orthographic, looking down the diagonal of a cube.
const ELEVATION = Math.atan(Math.SQRT1_2);          // 35.26 degrees
const HOME_AZIMUTH = Math.PI / 4;                   // camera at front-left, as in the Blender renders
const CAMERA_DISTANCE = 3000;
const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 2 * CAMERA_DISTANCE);

const view = { x: 0, z: 0, mpp: LOOK.METRES_PER_PIXEL, azimuth: HOME_AZIMUTH };   // x, z: ground point at screen centre
let azimuthGoal = view.azimuth;
const home = { x: 0, z: 0 };
let items = [], selected = -1;

const toCamera = new THREE.Vector3(), right = new THREE.Vector3(), forward = new THREE.Vector3();
function updateAxes() {
  const c = Math.cos(view.azimuth), s = Math.sin(view.azimuth);
  toCamera.set(c * Math.cos(ELEVATION), Math.sin(ELEVATION), -s * Math.cos(ELEVATION));
  forward.set(-c, 0, s);                            // screen-up, along the ground
  right.set(-s, 0, -c);
}

function clampScale(mpp) { return THREE.MathUtils.clamp(mpp, 0.004, 4); }

/** Zoom by a factor, keeping the ground under the given client position still. */
function zoomAt(factor, cx = innerWidth / 2, cy = innerHeight / 2) {
  const mpp = clampScale(view.mpp * factor);
  updateAxes();
  moveScreen((cx - innerWidth / 2) * (view.mpp - mpp), (innerHeight / 2 - cy) * (view.mpp - mpp));
  view.mpp = mpp;
}

/** Move the view centre by metres measured in the screen plane. */
function moveScreen(dx, dy) {
  view.x += right.x * dx + forward.x * dy / Math.sin(ELEVATION);
  view.z += right.z * dx + forward.z * dy / Math.sin(ELEVATION);
}

function centreOn(box) {
  updateAxes();
  const c = box.getCenter(new THREE.Vector3());
  c.addScaledVector(toCamera, -c.y / toCamera.y);   // slide along the line of sight to ground level
  view.x = c.x; view.z = c.z;
}

function fit(box) {
  centreOn(box);
  const up = new THREE.Vector3().crossVectors(toCamera, right);
  const size = box.getSize(new THREE.Vector3());
  const extent = (axis) => Math.abs(axis.x) * size.x + Math.abs(axis.y) * size.y + Math.abs(axis.z) * size.z;
  view.mpp = clampScale(1.2 * Math.max(extent(right) / innerWidth, extent(up) / innerHeight));
}

function resetView() {
  Object.assign(view, home, { mpp: LOOK.METRES_PER_PIXEL, azimuth: HOME_AZIMUTH });
  azimuthGoal = HOME_AZIMUTH;
  select(-1);
}

// ---------------------------------------------------------------- selection
const outline = new THREE.LineLoop(new THREE.BufferGeometry(), withGBuffer(new THREE.LineBasicMaterial({ color: 0xd2491f })));
outline.visible = false;
outline.frustumCulled = false;
scene.add(outline);

function select(i, move = false) {
  selected = i;
  const item = items[i];
  outline.visible = !!item && !item.live;
  marker.visible = !!item?.live;
  if (item?.live) lastTime = performance.now();
  $('items').value = i;
  if (item) {
    const { min, max } = item.box, pad = 0.3, y = 0.03;
    outline.geometry.setFromPoints([
      new THREE.Vector3(min.x - pad, y, min.z - pad), new THREE.Vector3(max.x + pad, y, min.z - pad),
      new THREE.Vector3(max.x + pad, y, max.z + pad), new THREE.Vector3(min.x - pad, y, max.z + pad)]);
    const s = item.box.getSize(new THREE.Vector3());
    if (!item.live) $('status').textContent = `${item.name}\n${s.x.toFixed(1)} × ${s.z.toFixed(1)} × ${s.y.toFixed(1)} m (L × W × H)`;
    if (move) centreOn(item.box);
  } else {
    $('status').textContent = 'Nothing selected';
  }
  invalidate();
}

function pick(cx, cy) {
  const ray = new THREE.Raycaster();
  ray.setFromCamera(new THREE.Vector2(cx / innerWidth * 2 - 1, 1 - cy / innerHeight * 2), camera);
  const hit = new THREE.Vector3();
  let best = -1, bestDistance = Infinity;
  items.forEach((item, i) => {
    if (!ray.ray.intersectBox(item.box, hit)) return;
    if (item.live && !hitsPart(ray.ray, item)) return;       // these cover a lot of empty ground
    const d = hit.distanceTo(ray.ray.origin);
    if (d < bestDistance) { bestDistance = d; best = i; }
  });
  select(best);
}

const inverse = new THREE.Matrix4(), localRay = new THREE.Ray();
function hitsPart(ray, item) {
  return item.live.some(({ geometry, matrix }) =>
    localRay.copy(ray).applyMatrix4(inverse.copy(matrix).invert()).intersectsBox(geometry.boundingBox));
}

// ---------------------------------------------------------------- live machines: the selected one follows the pointer
const marker = new THREE.LineSegments(new THREE.BufferGeometry(), 
  withGBuffer(new THREE.LineBasicMaterial({ color: 0xd2491f, depthTest: false })));
marker.visible = false;
marker.frustumCulled = false;
marker.renderOrder = 1;
scene.add(marker);
const pointer = { x: 0, y: 0, seen: false };
const target = new THREE.Vector3();

/** Point under the cursor at the given height above ground. */
function underPointer(height, out) {
  updateAxes();
  const dx = (pointer.x - innerWidth / 2) * view.mpp, dy = (innerHeight / 2 - pointer.y) * view.mpp;
  out.set(view.x, 0, view.z).addScaledVector(right, dx).addScaledVector(forward, dy / Math.sin(ELEVATION));
  return out.addScaledVector(toCamera, height / toCamera.y);
}

/** Advance all live items.  Returns whether any is still moving. */
function stepMotion(dt) {
  let moving = false;
  const item = items[selected];
  if (item?.live && pointer.seen) {
    const lift = held('KeyX') - held('KeyZ');
    if (lift) item.height = THREE.MathUtils.clamp(item.height + lift * 8 * dt, item.minHeight, item.maxHeight);
    item.aim(underPointer(item.height, target), { action: keys.has('Space') });
    item.resting = false;
    const r = 0.8, { x, y, z } = target;            // a cross at the target, and a plumb line to the ground
    marker.geometry.setFromPoints([[x - r, y, z], [x + r, y, z], [x, y, z - r], [x, y, z + r], [x, y, z], [x, 0, z]]
      .map((p) => new THREE.Vector3(...p)));
    moving = !!lift;
  }
  for (const it of items) {
    if (!it.live || it.resting) continue;
    it.resting = !it.step(dt);
    refresh(it);
    moving ||= !it.resting;
  }
  if (item?.live) {
    const height = item.maxHeight ? `\nheight ${item.height.toFixed(1)} m` : '';
    $('status').textContent = `${item.name}\n${item.status()}${height}`;
  }
  return moving;
}

// ---------------------------------------------------------------- frame loop: draws only when something changed
let frameRequested = false, lastTime = 0;
function invalidate() {
  if (!frameRequested) { frameRequested = true; requestAnimationFrame(frame); }
}

/** invalidate(), without counting the idle time before it as part of the next frame. */
function wake() {
  if (!frameRequested) lastTime = performance.now();
  invalidate();
}

const keys = new Set();
const held = (code) => +keys.has(code);

function frame(time) {
  frameRequested = false;
  const dt = THREE.MathUtils.clamp((time - lastTime) / 1000, 0, 0.25);   // real time, so speed does not depend on frame rate
  lastTime = time;

  const fast = keys.has('ShiftLeft') || keys.has('ShiftRight');
  const ahead = held('KeyW') + held('ArrowUp') - held('KeyS') - held('ArrowDown');
  const side = held('KeyD') + held('ArrowRight') - held('KeyA') - held('ArrowLeft');
  const zoom = held('Minus') + held('NumpadSubtract') - held('Equal') - held('NumpadAdd');
  const turn = fast ? held('KeyE') - held('KeyQ') : 0;
  updateAxes();
  if (ahead || side) {
    const step = LOOK.PAN_SPEED * view.mpp * dt * (fast ? 3 : 1) / Math.hypot(ahead, side);
    view.x += (forward.x * ahead + right.x * side) * step;
    view.z += (forward.z * ahead + right.z * side) * step;
  }
  if (zoom) zoomAt(Math.exp(zoom * 1.5 * dt));
  if (turn) azimuthGoal = view.azimuth += turn * 1.2 * dt;
  const remaining = azimuthGoal - view.azimuth;
  view.azimuth = Math.abs(remaining) < 0.002 ? azimuthGoal : view.azimuth + remaining * (1 - Math.exp(-14 * dt));

  const moving = stepMotion(Math.min(dt, 0.05));
  draw();
  if (moving || ahead || side || zoom || turn || view.azimuth !== azimuthGoal) invalidate();
  else saveView();
}

function draw() {
  updateAxes();
  const w = innerWidth * view.mpp / 2, h = innerHeight * view.mpp / 2;
  camera.left = -w; camera.right = w; camera.top = h; camera.bottom = -h;
  camera.position.set(view.x, 0, view.z).addScaledVector(toCamera, CAMERA_DISTANCE);
  camera.lookAt(view.x, 0, view.z);
  camera.updateProjectionMatrix();

  // The shadow map follows the view, moving in whole texels so shadow edges do not crawl.
  const r = Math.hypot(w, h / Math.sin(ELEVATION)) + 40;
  const s = sun.shadow.camera;
  s.left = s.bottom = -r; s.right = s.top = r; s.near = 1; s.far = 2 * r + 1000;
  s.updateProjectionMatrix();
  const texel = 2 * r / LOOK.SUN.shadowMap;
  sun.shadow.normalBias = texel * 1.5;
  const u = new THREE.Vector3(0, 1, 0).cross(sunDir).normalize(), v = sunDir.clone().cross(u);
  const centre = new THREE.Vector3(view.x, 0, view.z);
  const snap = (axis) => { const d = centre.dot(axis); return Math.round(d / texel) * texel - d; };
  sun.target.position.copy(centre).addScaledVector(u, snap(u)).addScaledVector(v, snap(v));
  sun.position.copy(sun.target.position).addScaledVector(sunDir, r + 500);

  if (night && nightRenderer) nightRenderer.render(scene, camera);
  else renderer.render(scene, camera);
  $('scale').textContent = `1 px = ${view.mpp.toFixed(3)} m  (${Math.round(100 * LOOK.METRES_PER_PIXEL / view.mpp)}%)`
    + (night && nightRenderer ? `  ${nightRenderer.drawn} lights` : '');
}

// The view lives in the URL, so it survives reloads and can be pasted into feedback.
function saveView() {
  const p = new URLSearchParams({ x: view.x.toFixed(1), z: view.z.toFixed(1), mpp: view.mpp.toFixed(4),
    az: THREE.MathUtils.radToDeg(view.azimuth).toFixed(1) });
  if (items[selected]) p.set('item', items[selected].name);
  if (night) p.set('night', 1);
  history.replaceState(null, '', '#' + p);
}
function restoreView() {
  const p = new URLSearchParams(location.hash.slice(1));
  const n = (key) => parseFloat(p.get(key));
  if (![n('x'), n('z'), n('mpp'), n('az')].every(Number.isFinite)) return false;
  Object.assign(view, { x: n('x'), z: n('z'), mpp: clampScale(n('mpp')), azimuth: THREE.MathUtils.degToRad(n('az')) });
  azimuthGoal = view.azimuth;
  setNight(p.has('night'));
  select(items.findIndex((item) => item.name === p.get('item')));
  return true;
}

// ---------------------------------------------------------------- input
addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey || e.target === $('items')) return;
  keys.add(e.code);
  if (!frameRequested) lastTime = performance.now();
  const quarter = Math.PI / 2;
  if (e.code === 'Space') e.preventDefault();
  if (e.code === 'Tab') {
    e.preventDefault();
    const n = items.length;
    if (n) select(selected < 0 ? 0 : (selected + (e.shiftKey ? n - 1 : 1)) % n, true);
  } else if (!e.repeat) {
    if (e.code === 'KeyQ' && !e.shiftKey) azimuthGoal = snapAzimuth(azimuthGoal - quarter);
    else if (e.code === 'KeyE' && !e.shiftKey) azimuthGoal = snapAzimuth(azimuthGoal + quarter);
    else if (e.code === 'KeyR' || e.code === 'Home') resetView();
    else if (e.code === 'Digit0') view.mpp = LOOK.METRES_PER_PIXEL;
    else if (e.code === 'KeyF' && items[selected]) fit(items[selected].box);
    else if (e.code === 'KeyP') { gamePixels = !gamePixels; resize(); }
    else if (e.code === 'KeyN') setNight(!night);
    else if (e.code === 'KeyH') $('help').hidden = !$('help').hidden;
    else if (/^Digit[1-6]$/.test(e.code)) {
      const i = items.findIndex((item) => item.band === BANDS[e.code.at(-1) - 1]);
      if (i >= 0) select(i, true);
    }
  }
  invalidate();
});
/** Nearest cube diagonal, so quarter turns after a free rotate land on true isometric again. */
function snapAzimuth(a) { return Math.round((a - Math.PI / 4) / (Math.PI / 2)) * Math.PI / 2 + Math.PI / 4; }
addEventListener('keyup', (e) => { keys.delete(e.code); invalidate(); });
addEventListener('blur', () => keys.clear());

const pointers = new Map();
let travelled = 0;
canvas.addEventListener('pointerdown', (e) => {
  canvas.setPointerCapture(e.pointerId);
  if (!pointers.size) travelled = 0;
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  canvas.classList.add('dragging');
});
canvas.addEventListener('pointermove', (e) => {
  Object.assign(pointer, { x: e.clientX, y: e.clientY, seen: true });
  if (items[selected]?.live) wake();
  const p = pointers.get(e.pointerId);
  if (!p) return;
  const spread = () => { const [a, b] = [...pointers.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  const n = pointers.size, before = n === 2 ? spread() : 0;
  const dx = e.clientX - p.x, dy = e.clientY - p.y;
  travelled += Math.hypot(dx, dy);
  p.x = e.clientX; p.y = e.clientY;
  updateAxes();
  moveScreen(-dx * view.mpp / n, dy * view.mpp / n);
  if (n === 2) {
    const [a, b] = [...pointers.values()];
    zoomAt(before / Math.max(spread(), 1), (a.x + b.x) / 2, (a.y + b.y) / 2);
  }
  invalidate();
});
const release = (e) => {
  if (pointers.delete(e.pointerId) && e.type === 'pointerup' && travelled < 4) pick(e.clientX, e.clientY);
  if (!pointers.size) canvas.classList.remove('dragging');
};
canvas.addEventListener('pointerup', release);
canvas.addEventListener('pointercancel', release);

canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  const unit = e.deltaMode === 1 ? 16 : 1;
  if (e.ctrlKey || e.metaKey) {                     // trackpad pinch arrives as ctrl+wheel
    zoomAt(Math.exp(THREE.MathUtils.clamp(e.deltaY * unit, -40, 40) * 0.01), e.clientX, e.clientY);
  } else {
    updateAxes();
    moveScreen(e.deltaX * unit * view.mpp, -e.deltaY * unit * view.mpp);
  }
  invalidate();
}, { passive: false });
let gestureScale = 1;                               // Safari reports trackpad pinch as gesture events instead
if (!('ontouchstart' in window)) {
  addEventListener('gesturestart', (e) => { e.preventDefault(); gestureScale = 1; });
  addEventListener('gesturechange', (e) => {
    e.preventDefault();
    zoomAt(gestureScale / e.scale, e.clientX, e.clientY);
    gestureScale = e.scale;
    invalidate();
  });
}

let gamePixels = false;                             // true: one rendered pixel per CSS pixel, unsmoothed
function resize() {
  renderer.setPixelRatio(gamePixels ? 1 : devicePixelRatio);
  renderer.setSize(innerWidth, innerHeight);
  canvas.style.imageRendering = gamePixels ? 'pixelated' : '';
  invalidate();
}
addEventListener('resize', resize);

$('items').addEventListener('change', (e) => { select(+e.target.value, true); e.target.blur(); });

// ---------------------------------------------------------------- start
function addGround() {
  const bounds = items.reduce((b, item) => b.union(item.box), new THREE.Box3());
  const rect = (path, min, max) => path.moveTo(min.x, -max.z).lineTo(max.x, -max.z).lineTo(max.x, -min.z).lineTo(min.x, -min.z).closePath();
  const m = 2000;
  const shape = rect(new THREE.Shape(), { x: bounds.min.x - m, z: bounds.min.z - m }, { x: bounds.max.x + m, z: bounds.max.z + m });
  // dioramas with pits and harbours go below ground level: leave the ground out there
  for (const { box, live } of items) if (!live && box.min.y < -0.1) shape.holes.push(rect(new THREE.Path(), box.min, box.max));
  const ground = new THREE.Mesh(new THREE.ShapeGeometry(shape).rotateX(-Math.PI / 2), withGBuffer(new THREE.MeshStandardMaterial(LOOK.GROUND)));
  ground.position.y = -0.01;
  ground.receiveShadow = true;
  scene.add(ground);
}

function fillMenu() {
  const none = new Option('Go to…', -1);
  $('items').append(none, ...BANDS.map((band) => {
    const g = document.createElement('optgroup');
    g.label = band;
    items.forEach((item, i) => { if (item.band === band) g.append(new Option(item.name, i)); });
    return g;
  }));
  $('items').hidden = false;
}

resize();
try {
  const model = await loadModel('mvk.glb', (e) => {
    $('status').textContent = `Loading… ${(e.loaded / 1e6).toFixed(0)} MB`;
  }, createMotion);
  items = model.items;
  for (const material of model.materials) withGBuffer(material).setValues(LOOK.MATERIALS[material.name] ?? {});
  nightRenderer = new NightRenderer(renderer, model.lamps);
  nightRenderer.strength = LOOK.NIGHT.lamps;
  scene.add(model.group);
  addGround();
  fillMenu();
  $('help').hidden = false;
  const first = items.find((item) => item.name === LOOK.START_ITEM) ?? items[0];
  centreOn(first.box);
  Object.assign(home, { x: view.x, z: view.z });
  if (!restoreView()) resetView();
} catch (error) {
  console.error(error);
  $('status').textContent = `Could not load mvk.glb (${error.message}).\nRun build.py, then export_gltf.py; see README.md.`;
}
// for poking at from the console
Object.assign(window, { THREE, items, scene, renderer, camera, view, invalidate, draw, nightRenderer, setNight });
