// The weather, the water and whatever sings: chosen by what the view shows and the hour.  It keeps its own time: the
// time-lapse is for machines.
import { clamp, smooth } from '../util.js';
import { SURFACES } from '../world.js';

const GREEN = new Set(['grass', 'meadow'].map((s) => SURFACES.indexOf(s)));

export class Ambience {
  constructor(game, desk) {
    this.game = game;
    this.desk = desk;
    this.loops = Object.fromEntries(['wind', 'leaves', 'water', 'crickets'].map((name) => [name, desk.loop(name, desk.weather, { time: 1.2 })]));
    this.water = this.green = this.trees = this.near = 0;     // what the view shows, 0..1
    this.wait = { bird: 0.5, pigeon: 0.6, gull: 0.3, owl: 0.4 };      // to the next one, in times of the usual gap
  }

  look() {
    const { world, view, actors } = this.game, { x, z, mpp, azimuth: a, pitch } = view.now;
    const wide = view.width * mpp, deep = view.height * mpp / Math.sin(pitch), c = Math.cos(a), s = Math.sin(a);
    let wet = 0, green = 0, trees = 0;
    for (let j = -3; j <= 3; j++) for (let i = -4; i <= 4; i++) {
      const u = i / 9 * wide, v = j / 7 * deep, px = x + s * u + c * v, pz = z - c * u + s * v;
      if (world.wet(px, pz)) wet++; else if (GREEN.has(world.surfaceAt(px, pz))) green++;
    }
    for (const { entry, x: ax, z: az } of actors.values()) {
      if (entry.group !== 'nature' || !/tree|bush|hedge/.test(entry.id)) continue;
      const dx = ax - x, dz = az - z;
      if (Math.abs(dx * s - dz * c) < wide * 0.6 && Math.abs(dx * c + dz * s) < deep * 0.6) trees++;
    }
    this.water = wet / 63; this.green = green / 63;
    this.trees = 1 - Math.exp(-trees / 9);
    this.near = 1 / (1 + view.height * mpp / 260);
  }

  /** dt: real seconds. */
  update(dt) {
    this.look();
    const { hour } = this.game.clock, { loops, near, green, trees } = this;
    const day = smooth(5, 6.6, hour) * smooth(19.6, 18, hour), night = smooth(18.6, 20.5, hour) + smooth(5.4, 4, hour);
    const dawn = smooth(4.8, 5.8, hour) * smooth(9, 6.5, hour), wet = smooth(0, 0.35, this.water);
    loops.wind.set(0.26 + 0.3 * (1 - near), 0.92 + 0.16 * (1 - near));
    loops.leaves.set(0.26 * trees * near);
    loops.water.set(0.75 * wet * (0.25 + 0.75 * near));
    loops.crickets.set(0.55 * night * smooth(0.05, 0.5, green) * (0.3 + 0.7 * near));

    const life = smooth(0.05, 0.5, green) * (0.25 + 0.75 * trees), sing = (name, every, gain, rate) => {
      if ((this.wait[name] -= dt * every) > 0) return;
      this.wait[name] = 0.35 - Math.log(1 - Math.random() * 0.98);
      this.desk.shot(name, { out: 'weather', gain: 1.7 * gain * (0.35 + 0.65 * Math.random()) * (0.35 + 0.65 * near), rate, pan: Math.random() * 1.5 - 0.75, cutoff: 2200 + 5000 * near });
    };
    // the numbers: how many a second
    sing('bird', life * (0.34 * day + 0.5 * dawn), 0.5, 0.92 + Math.random() * 0.16);
    sing('pigeon', life * trees * 0.03 * day, 0.4, 0.95 + Math.random() * 0.1);
    sing('gull', wet * 0.09 * day, 0.42, 0.9 + Math.random() * 0.2);
    sing('owl', trees * clamp(night, 0, 1) * 0.035, 0.4, 0.94 + Math.random() * 0.1);
  }
}
