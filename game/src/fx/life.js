// Birds and butterflies.  Gulls keep to the water, small dark birds to the trees; a flock wanders from place to place, comes
// down on the water or on a roof for a while, goes to sleep there at night, and flies up when something is put down near it.
// Butterflies flutter over the grass by day in close views.  One instanced mesh for all; the wings beat in the vertex shader.
import * as THREE from 'three';
import { between, clamp, pick, wrap } from '../util.js';
import { SEA, SURFACES } from '../world.js';
import { topAt } from '../footprint.js';
import { withGBuffer } from '../render/pipeline.js';
import { FLY, AIR } from './particles.js';

const MOST = 96, BUTTERFLIES = 10;
const GREEN = new Set(['grass', 'meadow'].map((s) => SURFACES.indexOf(s)));
const KINDS = {
  gull: { count: 9, size: 1.9, speed: 9, high: [13, 26], colour: '#ffffff', spread: 11 },
  bird: { count: 8, size: 1.15, speed: 8, high: [9, 17], colour: '#5b6270', spread: 6 },
};
const WINGS = ['#fff3b8', '#ffb347', '#8fc7ff', '#ffffff', '#ff9db5'];

export class Life {
  constructor(game, particles) {
    this.game = game;
    this.particles = particles;
    this.flocks = [];
    this.butterflies = Array.from({ length: BUTTERFLIES }, (_, i) => ({ x: 1e6, y: 0, z: 0, h: 0, turn: 0, phase: i, colour: new THREE.Color(WINGS[i % WINGS.length]) }));
    this.fireflies = 0;
    const g = shape();
    this.wing = new THREE.InstancedBufferAttribute(new Float32Array(MOST * 3), 3).setUsage(THREE.DynamicDrawUsage);     // beat, its height, folded
    g.setAttribute('aWing', this.wing);
    const material = new THREE.MeshStandardMaterial({ name: 'bird', roughness: 0.8, side: THREE.DoubleSide, vertexColors: true, flatShading: true });
    material.onBeforeCompile = (shader) => {
      shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 aWing, aButterfly;')
        .replace('#include <begin_vertex>', `
          vec3 transformed = aWing.z < 0.0 ? aButterfly : position;
          float span = max(0.0, abs(position.z) - 0.05), beat = sin(aWing.x - 1.6 * span) * aWing.y + 0.10;
          if (aWing.z < 0.0) transformed = vec3(transformed.x, abs(transformed.z) * sin(0.65 + 0.75 * sin(aWing.x)), transformed.z * cos(0.65 + 0.75 * sin(aWing.x)));
          else {
          transformed.y += span * beat * (1.0 - aWing.z);
          transformed.z = mix(position.z * (1.0 - 0.25 * abs(beat)), sign(position.z) * min(abs(position.z), 0.09), aWing.z);
          transformed.x -= 0.35 * span * aWing.z;
          }`);
    };
    const mesh = this.mesh = new THREE.InstancedMesh(g, withGBuffer(material), MOST);
    mesh.setColorAt(0, new THREE.Color());
    mesh.castShadow = true;
    mesh.frustumCulled = false;
    game.scene.add(mesh);
    for (const e of ['place', 'drop', 'pick', 'delete']) game.on(e, (a) => this.scare(a.x, a.z, 14 + Math.max(a.model.size.x, a.model.size.z)));
    game.on('horn', (a) => this.scare(a.x, a.z, 26));
    game.on('land', (tool, x, z) => this.scare(x, z, 24));
    for (const e of ['change', 'remove']) game.world.on(e, (o) => {                 // undone under their feet
      for (const f of this.flocks) if (f.down?.[0].actor?.obj.id === o.id) this.#leave(f);
    });
    game.on('loaded', () => { this.flocks.length = 0; this.look(); });
  }

  /** Where flocks can go, and how many there are. */
  look() {
    const { world, actors } = this.game, r = world.size / 2 - 12;
    this.water = [];
    for (let i = 0; i < 500 && this.water.length < 80; i++) {
      const x = between(-r, r), z = between(-r, r);
      if (world.height(x, z) < world.waterAt(x, z) - 0.8) this.water.push([x, z]);
    }
    this.trees = []; this.roofs = [];
    for (const a of actors.values()) {
      if (a.held) continue;
      if (a.entry.group === 'nature') { if (a.model.size.y > 4) this.trees.push([a.x, a.z]); }
      else if (!a.brain && !a.drives && a.entry.on !== 'water' && a.model.size.y > 2.5 && a.model.size.y < 30 && Math.max(a.model.size.x, a.model.size.z) > 5) this.roofs.push(a);
    }
    for (const f of this.flocks) if (f.down?.some((p) => !p.actor && Math.abs(p.y - (p.wet ? SEA - 0.05 : world.height(p.x, p.z))) > 0.2 || p.wet && world.height(p.x, p.z) > world.waterAt(p.x, p.z) - 0.3)) this.#leave(f);
    const want = { gull: this.water.length > 6 ? this.water.length > 40 ? 3 : 2 : 0, bird: this.trees.length > 5 ? 2 : 1 };
    for (const [kind, n] of Object.entries(want)) {
      const have = this.flocks.filter((f) => f.kind === kind);
      for (const f of have.slice(n)) this.flocks.splice(this.flocks.indexOf(f), 1);
      for (let i = have.length; i < n; i++) this.#hatch(kind);
    }
  }

  #hatch(kind) {
    const K = KINDS[kind], flock = { kind, K, birds: [], x: 0, z: 0, time: 0, down: null };
    [flock.x, flock.z] = this.#somewhere(kind);
    const y = this.#floor(flock.x, flock.z) + between(...K.high);
    for (let i = 0; i < K.count; i++) {
      const h = between(-3, 3), a = between(0, 6.283);
      flock.birds.push({ x: flock.x + between(-1, 1) * K.spread, y: y + between(-3, 3), z: flock.z + between(-1, 1) * K.spread, h, climb: 0, bank: 0, speed: K.speed,
        a, away: K.spread * Math.sqrt(between(0.05, 1)), lift: between(-2.5, 2.5), way: between(0.12, 0.3) * (Math.random() < 0.5 ? -1 : 1), phase: a, beat: 1, folded: 0, glide: between(0, 4), perch: null, sits: false, panic: 0 });
    }
    this.#leave(flock);
    this.flocks.push(flock);
  }

  /** A spot this kind likes; more often than not one that the player can see. */
  #somewhere(kind) {
    const list = kind === 'gull' ? this.water : this.trees, r = this.game.world.size / 2 - 30, { x, z } = this.game.view.now;
    const any = () => (list.length ? pick(list) : [between(-r, r), between(-r, r)]);
    if (Math.random() < 0.35) return any();
    return Array.from({ length: 6 }, any).reduce((a, b) => (Math.hypot(a[0] - x, a[1] - z) < Math.hypot(b[0] - x, b[1] - z) ? a : b));
  }
  #floor(x, z) { return this.game.world.top(x, z); }

  #leave(flock, x = null, z = null) {
    flock.down = null;
    [flock.tx, flock.tz] = x === null ? this.#somewhere(flock.kind) : [x, z];
    flock.time = between(9, 22);
    for (const b of flock.birds) { b.perch = null; b.sits = false; }
  }

  /** Find each bird a place to sit near where the flock is. */
  #settle(flock) {
    const { world, traffic } = this.game, roof = this.roofs.filter((a) => Math.hypot(a.x - flock.x, a.z - flock.z) < 70), spots = [];
    if (roof.length && Math.random() < 0.6) {
      const a = pick(roof), f = a.footprint;
      for (let i = 0, level = null; i < 150 && spots.length < flock.birds.length; i++) {
        const u = between(0.5, f.w - 0.5) + f.x0, v = between(0.5, f.d - 0.5) + f.z0, c = Math.cos(a.h), s = Math.sin(a.h), x = a.x + c * u + s * v, z = a.z - s * u + c * v;
        const top = topAt(f, a.x, a.z, a.h, x, z);
        if (top < 2 || level !== null && Math.abs(top - level) > 0.8 || spots.some((p) => Math.hypot(p.x - x, p.z - z) < 1.1)) continue;
        level ??= top;
        spots.push({ x, y: a.y + top, z, actor: a });
      }
    } else for (let i = 0; i < 80 && spots.length < flock.birds.length; i++) {
      const x = flock.x + between(-9, 9), z = flock.z + between(-9, 9), y = world.height(x, z), wet = y < world.waterAt(x, z) - 0.3;
      if (!world.inside(x, z, 4) || wet !== (flock.kind === 'gull') || traffic.hit(x, z, 3, null) || !wet && !GREEN.has(world.surfaceAt(x, z))
        || !wet && this.game.nav.clearance(x, z) < 2 || spots.some((p) => Math.hypot(p.x - x, p.z - z) < 1.4)) continue;
      spots.push({ x, y: wet ? SEA - 0.05 : y, z, wet });
    }
    if (spots.length < flock.birds.length) return this.#leave(flock);
    flock.down = spots;
    flock.birds.forEach((b, i) => { b.perch = spots[i]; });
    flock.time = this.game.sky.night > 0.5 ? 60 : between(12, 40);
  }

  scare(x, z, r) {
    for (const f of this.flocks) {
      const near = f.birds.some((b) => Math.hypot(b.x - x, b.z - z) < r && b.y < this.#floor(b.x, b.z) + 30);
      if (!near) continue;
      const a = Math.atan2(f.z - z, f.x - x) + between(-0.6, 0.6);
      this.#leave(f, f.x + Math.cos(a) * 60, f.z + Math.sin(a) * 60);
      for (const b of f.birds) { b.panic = between(1.5, 3); b.h = wrap(Math.atan2(-(b.z - z), b.x - x) + between(-0.5, 0.5)); }
    }
  }

  /** dt: seconds of the AIR clock. */
  update(dt) {
    const { game } = this, night = game.sky.night > 0.6;
    for (const f of this.flocks) {
      f.time -= dt;
      if (f.down) {
        if (f.time < 0 && !night) this.#leave(f);
        else if (dt && !f.down[0].actor && Math.random() < 0.1) for (const p of f.down) if (game.traffic.hit(p.x, p.z, 5, null)) { this.scare(p.x, p.z, 12); break; }
      } else {
        const dx = f.tx - f.x, dz = f.tz - f.z, d = Math.hypot(dx, dz), go = Math.min(d, f.K.speed * 0.62 * dt);
        if (d > 0.1) { f.x += dx / d * go; f.z += dz / d * go; }
        if (f.time < 0 && d < 5) { if (night || Math.random() < 0.45) this.#settle(f); else this.#leave(f); }
      }
      for (const b of f.birds) this.#fly(f, b, dt);
    }
    this.#flutter(dt);
    this.#glimmer(dt);
    this.#draw();
  }

  #fly(f, b, dt) {
    const { K } = f, p = b.perch;
    if (b.sits) {
      b.folded += (1 - b.folded) * Math.min(1, 5 * dt);
      b.beat = 0; b.bank = 0; b.climb = 0;
      if (p.wet) b.y = p.y + 0.06 * Math.sin(b.phase + this.particles.now[AIR] * 1.6);
      if (Math.random() < 0.12 * dt) b.h += between(-1, 1);
      return;
    }
    b.folded *= Math.max(0, 1 - 6 * dt);
    b.a += b.way * dt;
    let x = f.x + Math.cos(b.a) * b.away, z = f.z + Math.sin(b.a) * b.away, y = this.#floor(f.x, f.z) + (K.high[0] + K.high[1]) / 2 + b.lift + 3 * Math.sin(b.a * 0.7), speed = K.speed;
    if (p) { x = p.x; y = p.y; z = p.z; }
    if (b.panic > 0) { b.panic -= dt; speed *= 1.5; y += 6; }
    const dx = x - b.x, dy = y - b.y, dz = z - b.z, d = Math.hypot(dx, dz);
    if (p) {
      speed = clamp(d * 0.9, 1.2, K.speed);
      if (d < 0.5 && Math.abs(dy) < 0.5) { b.sits = true; b.x = x; b.y = y; b.z = z; return; }
      if (d > 6) y += d * 0.25;
    }
    if (dt <= 0) return;
    const turn = clamp(wrap(Math.atan2(-dz, dx) - b.h) * (b.panic > 0 ? 0.3 : p && d < 12 ? 4 : 1.1), -2.4, 2.4) * (d < 2 && !p ? 0.2 : 1);
    b.h = wrap(b.h + turn * dt);
    b.speed += (speed * (p ? 1 : clamp(0.8 + d * 0.02, 0.8, 1.25)) - b.speed) * Math.min(1, 1.5 * dt);
    const climb = clamp((y - b.y) * 0.7, -3.5, 3.5);
    b.climb += (climb - b.climb) * Math.min(1, 2 * dt);
    b.bank += (clamp(turn * 0.45, -0.8, 0.8) - b.bank) * Math.min(1, 4 * dt);
    b.x += Math.cos(b.h) * b.speed * dt; b.z -= Math.sin(b.h) * b.speed * dt; b.y += b.climb * dt;
    b.y = Math.max(b.y, this.#floor(b.x, b.z) + (p ? 0 : 3));
    b.glide -= dt;
    if (b.glide < -4) b.glide = between(1, f.kind === 'gull' ? 6 : 1.5);
    const beat = b.panic > 0 || b.climb > 0.8 || p && d < 8 ? 1 : b.glide > 0 ? 0.04 : 0.7;
    b.beat += (beat - b.beat) * Math.min(1, 5 * dt);
    b.phase += dt * (f.kind === 'gull' ? 11 : 17) * (b.panic > 0 ? 1.5 : 1);
  }

  #flutter(dt) {
    const { game } = this, { view, world, network } = game, { x, z, mpp } = view.now, day = game.sky.night < 0.2 && mpp < 0.07, reach = Math.max(6, view.height * mpp * 0.7);
    this.flying = 0;
    if (!day) return;
    for (const b of this.butterflies) {
      if (Math.hypot(b.x - x, b.z - z) > reach * 1.4 || !GREEN.has(world.surfaceAt(b.x, b.z)) || world.wet(b.x, b.z)) {
        b.x = x + between(-reach, reach); b.z = z + between(-reach, reach);
        b.ok = GREEN.has(world.surfaceAt(b.x, b.z)) && world.height(b.x, b.z) > world.waterAt(b.x, b.z) + 0.2 && network.deckAt(b.x, b.z) === null && game.nav.clearance(b.x, b.z) > 0.5;
        b.y = world.height(b.x, b.z) + 1;
      }
      if (!b.ok) { b.x = 1e6; continue; }
      if (Math.random() < 1.5 * dt) b.turn = between(-2.5, 2.5);
      b.phase += dt * 15;
      b.h += b.turn * dt;
      b.x += Math.cos(b.h) * 1.1 * dt; b.z -= Math.sin(b.h) * 1.1 * dt;
      b.y += (world.height(b.x, b.z) + 0.95 + 0.35 * Math.sin(b.phase * 0.13) + 0.12 * Math.sin(b.phase * 0.5) - b.y) * Math.min(1, 5 * dt);
      this.flying++;
    }
  }

  /** Fireflies over the grass at night, seen from close by. */
  #glimmer(dt) {
    const { game, particles } = this, { view, world, network } = game, { x, z, mpp } = view.now;
    if (game.sky.night < 0.8 || mpp > 0.1) return;
    const reach = view.height * mpp * 0.9, size = Math.max(0.1, 2.6 * mpp);
    for (this.fireflies += dt * 5; this.fireflies > 0; this.fireflies--) {
      const px = x + between(-reach, reach), pz = z + between(-reach, reach), y = world.height(px, pz);
      if (!GREEN.has(world.surfaceAt(px, pz)) || world.wet(px, pz) || network.deckAt(px, pz) !== null) continue;
      particles.add(FLY, AIR, 0, between(8, 14), px, y + between(0.5, 1.8), pz, between(-0.2, 0.2), 0, between(-0.2, 0.2), size, size, 0.01, 0, 1.9, 2.6, 0.5, 1, 0);
    }
  }

  #draw() {
    const { mesh, wing, game } = this, bigger = clamp(game.view.now.mpp / 0.16, 1, 1.7);          // still seen from afar
    let n = 0;
    const put = (b, sx, sy, sz, beat, folded, colour) => {
      at.position.set(b.x, b.y, b.z);
      at.rotation.set(b.bank ?? 0, b.h, clamp((b.climb ?? 0) * 0.07, -0.3, 0.3), 'YZX');
      at.scale.set(sx, sy, sz);
      at.updateMatrix();
      mesh.setMatrixAt(n, at.matrix);
      wing.setXYZ(n, b.phase, beat, folded);
      mesh.setColorAt(n, colour);
      n++;
    };
    for (const { K, birds } of this.flocks) { const s = K.size * bigger; tint.set(K.colour); for (const b of birds) put(b, s, s, s, b.beat * 0.75, b.folded, tint); }
    if (this.flying) for (const b of this.butterflies) if (b.ok) { const s = clamp(4.5 * game.view.now.mpp, 0.08, 0.17); put(b, s, s, s, 0, -1, b.colour); }
    mesh.count = n;
    mesh.instanceMatrix.needsUpdate = wing.needsUpdate = mesh.instanceColor.needsUpdate = true;
  }
}
const at = new THREE.Object3D(), tint = new THREE.Color();

/** A bird a metre and a bit across, facing +X: body, tail, and wings in two parts with dark tips.  aButterfly: the same triangles as a
 *  butterfly, the dark ones for its body. */
function shape() {
  const position = [], color = [];
  const tri = (a, b, c, k) => { for (const p of [a, b, c]) { position.push(...p); color.push(k, k, k * 1.02); } };
  const nose = [0.34, 0.02, 0], tail = [-0.42, 0.02, 0], ring = [[0.08, 0.08, 0], [0.06, 0, 0.075], [0.04, -0.07, 0], [0.06, 0, -0.075]];
  ring.forEach((p, i) => { const q = ring[(i + 1) % 4], k = i === 1 || i === 2 ? 0.85 : 1; tri(nose, q, p, k); tri(p, q, tail, k); });
  tri([-0.22, 0.03, 0], [-0.46, 0.03, 0.09], [-0.46, 0.03, -0.09], 0.95);
  for (const s of [1, -1]) {
    const a = [0.17, 0.03, 0.05 * s], b = [-0.10, 0.03, 0.05 * s], c = [0.22, 0.03, 0.33 * s], d = [-0.05, 0.03, 0.33 * s], e = [0.02, 0.03, 0.72 * s];
    tri(a, c, b, 0.80); tri(b, c, d, 0.80); tri(c, e, d, 0.42);
  }
  const other = new Float32Array(position.length);
  const put = (i, ...points) => other.set(points.flat(), 9 * i);
  [1, -1].forEach((s, i) => {
    put(4 * i, [0.10, 0, 0], [0.62, 0, 0.62 * s], [0.12, 0, 0.88 * s]); put(4 * i + 1, [0.10, 0, 0], [0.12, 0, 0.88 * s], [-0.10, 0, 0.45 * s]);
    put(4 * i + 2, [0.05, 0, 0], [-0.10, 0, 0.5 * s], [-0.55, 0, 0.5 * s]); put(4 * i + 3, [0.05, 0, 0], [-0.55, 0, 0.5 * s], [-0.45, 0, 0.12 * s]);
    put(11 + 3 * i, [0.45, 0, 0], [-0.35, 0, 0.06 * s], [-0.35, 0, 0]);
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('aButterfly', new THREE.BufferAttribute(other, 3));
  g.setAttribute('position', new THREE.Float32BufferAttribute(position, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(color, 3));
  g.computeVertexNormals();
  return g;
}
