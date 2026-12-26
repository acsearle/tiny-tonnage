// Effects and ambient life.  Each part looks at the actors once when they change (`use`) and then moves by itself:
//
//   particles.js  one buffer for smoke, dust, water, sparks, leaves, rings;  the clocks and the wind
//   sources.js    what gives off smoke, dust, water and fire
//   moments.js    answers to the hand: landing, splash, leaves, the outline under what is held
//   water.js      wakes and ripples            lights.js   glows, beacons, moths
//   beams.js      beams of lighthouses in the haze
//   flags.js      flags and windsocks          life.js     birds, butterflies, fireflies
import { clamp } from '../util.js';
import { Particles, air, blow } from './particles.js';
import { Sources, sourcesOf } from './sources.js';
import { Moments } from './moments.js';
import { Wakes } from './water.js';
import { Lights } from './lights.js';
import { Beams } from './beams.js';
import { Flags } from './flags.js';
import { Life } from './life.js';

export function install(game) {
  const { world, clock } = game;
  const particles = new Particles(game.pipeline.overlay), sources = new Sources(game, particles), moments = new Moments(game, particles, sources);
  const wakes = new Wakes(game), lights = new Lights(game), beams = new Beams(game), flags = new Flags(game), life = new Life(game, particles);
  game.fx = { particles, sources, moments, wakes, lights, beams, flags, life, ms: 0 };

  let changed = true, look = 0, real = 0;
  for (const e of ['add', 'remove', 'change', 'load']) world.on(e, () => { changed = true; });
  for (const e of ['statics', 'network']) game.on(e, () => { look ||= 2; });
  world.on('land', () => { look ||= 2; });
  world.on('unload', () => { particles.clear(); wakes.clear(); });
  life.look();

  const known = new WeakMap();        // actor -> its sources
  const gather = () => {
    const actors = [...game.actors.values()];
    for (const a of actors) if (!known.has(a)) known.set(a, sourcesOf(a));
    sources.records = actors.map((a) => known.get(a)).filter(Boolean);
    moments.use(actors);
    wakes.use(actors.filter((a) => a.entry.on === 'water'));
    lights.use(actors);
    flags.use(actors);
  };

  game.on('frame', (dt, step) => {
    const start = performance.now();
    if (changed) { changed = false; gather(); }
    if (look && (look -= dt) <= 0) { look = 0; life.look(); }
    const soft = dt > 0 ? step / dt : 0, flow = step > 0 ? dt * clamp(Math.sqrt(soft), 0.7, 2.2) : 0;           // see AIR in particles.js
    real += dt;
    air.seconds += flow;
    blow(clock.world);
    particles.begin(clock.world, real, dt);
    if (step > 0) sources.update(step, flow);
    moments.update(dt, flow);
    life.update(flow);
    particles.end();
    wakes.update(clock.world);
    flags.update();
    lights.update();
    beams.update();
    game.fx.ms += (performance.now() - start - game.fx.ms) * 0.05;
  });
}
