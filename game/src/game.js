// The running game: owns the parts and the clock.  Everything else gets at the rest through it.
//
//   game.kit, catalog (Map id -> entry), cargo (containers), world, network, nav, traffic, trains, actors (Map object id -> Actor)
//   game.renderer, scene (opaque things), pipeline (.overlay: transparent things), view, sky, terrain, tools
//   game.settings   what the player can set; saved in the browser.  Change through game.set(name, value)
//   game.clock      { world: seconds of world time, hour: 0..24, paused }
//
// Events (game.on): 'frame' (dt real, dt world), 'setting' (name, value), 'statics', 'network', 'loaded', 'supports' (of lines, moved),
//   'pick' / 'drop' / 'place' / 'delete' / 'paint' (actor), 'land' (tool name, x, z), 'flood' (x, z, terrain.flood),
//   'horn' / 'dump' / 'clank' / 'dig' / 'hop' (actor), 'select' (actor or null), 'tool' (tool), 'undo' / 'redo' (label), 'message' (text).
import * as THREE from 'three';
import { Emitter, store, stored } from './util.js';
import { World } from './world.js';
import { loadKit, shared } from './kit.js';
import { Pipeline, withGBuffer } from './render/pipeline.js';
import { Terrain } from './render/terrain.js';
import { View, ISO_PITCH } from './render/view.js';
import { Sky, pace } from './render/sky.js';
import { Network } from './network.js';
import { Nav } from './nav.js';
import { Cargo } from './cargo.js';
import { Traffic } from './traffic.js';
import { Trains } from './trains.js';
import { Actor } from './actor.js';
import { Tools } from './tools.js';
import { Floors } from './footprint.js';

export const DEFAULTS = {
  speed: 4,                           // world seconds per real second
  dayLength: 240,                     // real seconds per day (sky.js pace() divides them); 0 = the hour stands still
  fov: 14,                            // degrees; 1 = isometric
  tilt: 0.5, outline: 0.5, glow: 0.5, ao: true, shadows: 4096, samples: 4, scale: 1,        // picture
  clouds: true, grass: true,          // see render/clouds.js, render/grass.js
  volume: 0.7, engines: 0.8, ambience: 0.6, music: 0,
  strictPitch: false,                 // sound as much higher as the world is faster; see audio/index.js
  driveLeft: true,
  muted: false,
  showHelp: true,
};
const STEP = 1 / 20;                  // longest step of world time, seconds

export class Game extends Emitter {
  static async create(canvas, onProgress) {
    const catalogs = import.meta.glob('../catalog/*.json', { eager: true, import: 'default' });
    const kit = await loadKit(import.meta.env.BASE_URL, onProgress);
    return new Game(canvas, kit, Object.values(catalogs).flat());
  }

  constructor(canvas, kit, entries) {
    super();
    this.kit = kit;
    this.catalog = new Map(entries.filter((e) => kit.items[e.item]).map((e) => [e.id, e]));
    this.settings = { ...DEFAULTS, ...stored('settings') };
    this.clock = { world: 0, hour: 10, paused: false };
    const renderer = this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', preserveDrawingBuffer: false });
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.info.autoReset = false;
    this.scene = new THREE.Scene();
    this.pipeline = new Pipeline(renderer);
    this.view = new View();
    this.sky = new Sky(this.scene, renderer);
    this.world = new World();
    this.terrain = new Terrain(this.world);
    this.scene.add(this.terrain.group);
    withGBuffer(kit.material);
    this.scene.add(kit.batch);
    this.actors = new Map();
    this.aids = [];                     // meshes that guide the hand; not in photos
    this.network = new Network(this);
    this.cargo = new Cargo(this);
    this.nav = new Nav(this);
    this.traffic = new Traffic();
    this.floors = new Floors(this);
    this.trains = new Trains(this);
    this.tools = new Tools(this);
    this.selected = null;
    this.paths = 0;

    const { world } = this;
    world.on('add', (o) => this.#spawn(o));
    world.on('remove', (o) => this.#despawn(o.id));
    world.on('change', (o, before) => this.#changed(o, before));
    world.on('unload', () => { this.tools.use(null); for (const id of [...this.actors.keys()]) this.#despawn(id); });
    world.on('load', () => {
      for (const o of world.objects.values()) this.#spawn(o);
      const { hour, view } = world.settings;
      if (Number.isFinite(hour)) this.clock.hour = hour;
      this.view.limit = this.sky.slab.value = world.size / 2;
      this.view.set({ x: 0, z: 0, mpp: 0.2, azimuth: Math.PI / 4, pitch: ISO_PITCH, ...finite(view), fov: this.settings.fov });
      this.emit('loaded');
    });
    let regroundIn = 0;
    const reground = () => { regroundIn = 2; };
    world.on('land', reground); world.on('line', reground); world.on('unline', reground);
    this.on('frame', () => { if (regroundIn && --regroundIn === 0) this.#reground(); });
    for (const [k, v] of Object.entries(this.settings)) this.#apply(k, v);
    this.view.set({ fov: this.settings.fov });
  }

  // -------------------------------------------------------------- settings
  set(name, value) {
    this.settings[name] = value;
    this.#apply(name, value);
    store('settings', this.settings);
    this.emit('setting', name, value);
  }
  #apply(name, value) {
    const s = this.pipeline.settings;
    if (name === 'fov') this.view.goal.fov = value;
    else if (name === 'tilt' || name === 'outline') s[name] = value;
    else if (name === 'glow') s.bloom = value ** 1.5;
    else if (name === 'ao') s.ao = value ? 1 : 0;
    else if (name === 'samples') s.samples = value;
    else if (name === 'scale') this.resize();
    else if (name === 'shadows') {
      const { shadow } = this.sky.sun;
      this.sky.sun.castShadow = value > 0;
      if (value) { shadow.mapSize.set(value, value); shadow.map?.dispose(); shadow.map = null; }
    }
  }
  resize(width = window.innerWidth, height = window.innerHeight) {
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2) * this.settings.scale);
    this.renderer.setSize(width, height);
    this.view.resize(width, height);
  }

  // -------------------------------------------------------------- the world
  #spawn(obj) {
    if (!this.catalog.has(obj.cat)) return void console.warn(`the catalogue has no ${obj.cat}`);
    const actor = new Actor(this, obj);
    this.actors.set(obj.id, actor);
    if (!actor.drives) this.emit('statics');
    return actor;
  }
  #despawn(id) {
    const actor = this.actors.get(id);
    if (!actor) return;
    if (this.selected === actor) this.select(null);
    this.actors.delete(id);
    const { tools } = this, { down } = tools.pointer;                 // undone while it was carried
    if (tools.hand?.actor === actor) tools.hand = null;
    if (down?.actor === actor) { down.actor = null; down.spent = true; }
    actor.dispose();
    if (!actor.drives) this.emit('statics');
  }
  #changed(obj, before) {
    const actor = this.actors.get(obj.id);
    if (!actor) return;
    if (obj.variant !== before.variant || obj.cat !== before.cat || !obj.parked !== !before.parked) {
      const selected = this.selected === actor;
      this.#despawn(obj.id);
      obj.live = actor.obj.live;
      const fresh = this.#spawn(obj);
      if (selected) this.select(fresh);
      return;
    }
    actor.obj = obj;
    if (obj.paint !== before.paint) actor.model.paint(obj.paint);
    if (obj.x !== before.x || obj.z !== before.z || obj.h !== before.h || obj.y !== before.y) {
      actor.moveTo(obj.x, obj.z, obj.h, Math.hypot(obj.x - actor.x, obj.z - actor.z) < 0.1 ? actor.y : null);         // turned under a bridge: it stays there
      if (!actor.drives) this.emit('statics');
    }
  }
  /** After the land changed: things that stand on it. */
  #reground() {
    for (const actor of this.actors.values()) {
      if (actor.held) continue;
      const y = actor.y;
      if (actor.entry.on === 'water') {                                              // the water went, or it is afloat again
        if (actor.ashore || !this.world.wet(actor.x, actor.z)) actor.moveTo(actor.x, actor.z, actor.h);
        continue;
      }
      if (actor.drives || actor.obj.y !== undefined) continue;
      actor.ground();
      const dy = actor.y - y;
      if (Math.abs(dy) > 0.001) { actor.y = y; this.#raise(actor, dy); }
    }
  }
  /** Up or down with all that stands on it. */
  #raise(actor, dy) {
    const above = this.tools.resting(actor);
    actor.y += dy;
    if (actor.obj.y !== undefined) actor.obj.y += dy;
    actor.sync();
    for (const o of above) this.#raise(o, dy);
  }

  /** Height of what a wheel stands on: road, bridge deck or land.  `near`: the height it is at now, to stay under a bridge. */
  ground(x, z, near) {
    const land = this.world.height(x, z);
    const deck = this.network.deckAt(x, z, near);
    return deck === null ? land : Math.max(deck, land);
  }

  /** The same for those who drive and walk: also up on the floors of buildings. */
  footing(x, z, near) {
    const y = this.ground(x, z, near), up = this.floors.at(x, z);
    return up ? Math.max(y, this.world.height(x, z) + up) : y;
  }

  /** True a few times per frame: ask before an expensive search. */
  budget() { return this.paths-- > 0; }

  select(actor) {
    if (this.selected === actor) return;
    this.world.seal();                // turning another thing is another step to undo
    this.selected?.model.mark(false);
    this.selected = actor;
    actor?.model.mark(true);
    this.emit('select', actor);
  }

  /** The thing under a CSS pixel: { actor, distance } or null. */
  pickAt(x, y) {
    const caster = this.view.ray(x, y, raycaster);
    let best = null;
    for (const actor of this.actors.values()) {
      if (actor.held) continue;
      const { min, max } = actor.model.item;
      sphere.center.set((min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2).applyMatrix4(actor.model.root.matrixWorld);
      sphere.radius = Math.hypot(max[0] - min[0], max[1] - min[1], max[2] - min[2]) / 2 * 1.3;
      if (!caster.ray.intersectsSphere(sphere)) continue;
      const distance = actor.model.raycast(caster);
      if (distance < (best?.distance ?? Infinity)) best = { actor, distance };
    }
    return best;
  }
  /** The ground (or water) under a CSS pixel, or null. */
  groundAt(x, y, water = true, decks = false) {
    const { ray } = this.view.ray(x, y, raycaster), at = this.terrain.raycast(ray, water, new THREE.Vector3());
    const deck = decks ? this.network.raycast(ray) : Infinity;                      // a bridge in front of it
    return deck < (at ? ray.origin.distanceTo(at) : Infinity) ? ray.at(deck, new THREE.Vector3()) : at;
  }

  // -------------------------------------------------------------- saving
  save() {
    const { world, view, clock } = this;
    const { x, z, mpp, azimuth, pitch } = view.goal;
    world.settings = { ...world.settings, hour: clock.hour, view: { x, z, mpp, azimuth, pitch } };
    const data = world.save();
    for (const o of data.objects) {
      const a = this.actors.get(o.id);
      if (a?.mover || a?.brain?.roams || a?.brain?.lie) o.live = [a.x, a.z, a.h, a.y].map((v) => Math.round(v * 100) / 100);
      if (typeof a?.brain?.state === 'function') o.state = a.brain.state();
    }
    return data;
  }
  load(data) { this.world.load(data); }

  // -------------------------------------------------------------- the clock
  /** One frame; dt: real seconds. */
  frame(dt) {
    dt = Math.min(dt, 0.1);
    const { clock, settings, view, sky, pipeline } = this;
    const world = clock.paused ? 0 : dt * settings.speed;
    if (!clock.paused && settings.dayLength) clock.hour = (clock.hour + dt * pace(clock.hour) * 24 / settings.dayLength) % 24;
    this.paths = 2;
    const steps = Math.ceil(world / STEP - 1e-6);
    for (let i = 0; i < steps; i++) {
      clock.world += world / steps;
      this.traffic.update(this.actors.values());
      this.trains.step(world / steps);
      for (const actor of this.actors.values()) actor.step(world / steps);
    }
    shared.time.value = clock.world;
    shared.real.value += dt;
    this.tools.update(dt);
    this.terrain.tick(dt);
    this.emit('frame', dt, world);
    view.update(dt, (x, z) => this.world.top(x, z));
    sky.update(clock.hour);
    sky.fitShadow(view);
    pipeline.settings.lamps = 0.034 * sky.night;
    pipeline.settings.bloomThreshold = 1.1 - 0.6 * sky.night;                      // by day only glints; at night every lit window
    pipeline.settings.saturation = 1.12 - 0.17 * sky.night;
    this.renderer.info.reset();
    pipeline.render(this.scene, view.camera, view.now.mpp);
  }

  /** The current view as a PNG blob, `scale` times the size of the window. */
  async screenshot(scale = 2) {
    const { renderer, view, pipeline } = this, w = Math.round(view.width * scale), h = Math.round(view.height * scale);
    const target = new THREE.WebGLRenderTarget(w, h, { depthBuffer: false }), aids = this.aids.filter((mesh) => mesh.visible);
    for (const mesh of aids) mesh.visible = false;
    pipeline.render(this.scene, view.camera, view.now.mpp, target);
    for (const mesh of aids) mesh.visible = true;
    const pixels = new Uint8ClampedArray(w * h * 4), image = new ImageData(w, h);
    await renderer.readRenderTargetPixelsAsync(target, 0, 0, w, h, pixels);
    target.dispose();
    for (let y = 0; y < h; y++) image.data.set(pixels.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4);
    for (let i = 3; i < image.data.length; i += 4) image.data[i] = 255;
    const canvas = new OffscreenCanvas(w, h);
    canvas.getContext('2d').putImageData(image, 0, 0);
    return canvas.convertToBlob({ type: 'image/png' });
  }
}
const finite = (o) => Object.fromEntries(Object.entries(o ?? {}).filter(([, v]) => Number.isFinite(v)));
const raycaster = new THREE.Raycaster(), sphere = new THREE.Sphere();
