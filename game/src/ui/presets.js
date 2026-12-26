// New land to build on.  Each preset shapes and paints an untouched world; undo starts after it.
import { SURFACES } from '../world.js';
import { clamp, lerp, seeded, smooth } from '../util.js';

const SIZE = 512;
const S = Object.fromEntries(SURFACES.map((s, i) => [s, i]));

/** Smooth random hills between 0 and 1. */
function hills(seed) {
  const random = seeded(seed), table = Float32Array.from({ length: 4096 }, random);
  const at = (i, j) => table[(Math.imul(i, 73) + Math.imul(j, 1951)) & 4095];
  const noise = (x, z) => {
    const i = Math.floor(x), j = Math.floor(z), a = smooth(0, 1, x - i), b = smooth(0, 1, z - j);
    return lerp(lerp(at(i, j), at(i + 1, j), a), lerp(at(i, j + 1), at(i + 1, j + 1), a), b);
  };
  return (x, z, scale) => 0.6 * noise(x / scale, z / scale) + 0.27 * noise(x / scale * 2.1 + 9, z / scale * 2.1) + 0.13 * noise(x / scale * 4.3, z / scale * 4.3 + 5);
}

// land: height; ground: surface where the height is h; trees: how likely, 0 .. 1; view: where to look first
export const PRESETS = {
  land: { name: 'Open land', about: 'Flat and green, room for everything', make: (n) => ({
    land: (x, z) => 5 * smooth(0.45, 0.9, n(x, z, 90)) * smooth(130, 250, Math.hypot(x, z)),
    ground: (x, z) => (n(x + 300, z, 46) > 0.6 ? S.meadow : S.grass),
    trees: () => 0, view: { mpp: 0.2 } }) },
  coast: { name: 'Coast', about: 'A long quay, a beach and deep water', make: (n) => {
    const shore = (x) => 34 + 46 * smooth(-50, -150, x) * (0.35 + n(x, 0, 60));
    const quay = (x) => x > -58, deeper = (x, z, h) => (z > 34 ? lerp(h, -13, smooth(-150, -58, x)) : h);
    return {
      land: (x, z) => (quay(x) ? (z > 34 ? -13 : 0) : deeper(x, z, lerp(0.4, -11, smooth(-26, 46, z - shore(x))))) + (z < -90 ? 13 * smooth(-90, -230, z) * n(x, z, 70) : 0),
      ground: (x, z, h) => (quay(x) && z < 34 && z > -24 ? S.concrete : h < 0 && !quay(x) ? S.sand : h < -4 ? S.sand : n(x + 300, z, 46) > 0.6 ? S.meadow : S.grass),
      trees: (x, z, h) => (h >= 0 && z < -50 ? smooth(0.5, 0.75, n(x - 90, z, 50)) : 0), view: { x: 20, z: 12, mpp: 0.2 } };
  } },
  island: { name: 'Island', about: 'Water all round, one hill, sandy shores', make: (n) => ({
    land: (x, z) => {
      const d = Math.hypot(x, z * 1.15) - 132 - 60 * (n(x, z, 80) - 0.5);
      return lerp(0.4, -14, smooth(-14, 48, d)) + 22 * smooth(95, 15, Math.hypot(x + 70, z + 60)) * (0.6 + 0.6 * n(x, z, 34));
    },
    ground: (x, z, h) => (h < -0.1 ? S.sand : h > 12 ? S.rock : n(x + 300, z, 46) > 0.6 ? S.meadow : S.grass),
    trees: (x, z, h) => (h > 0.3 && h < 12 && Math.hypot(x - 20, z - 20) > 70 ? smooth(0.5, 0.75, n(x - 90, z, 40)) : 0), view: { mpp: 0.26 } }) },
  valley: { name: 'Valley', about: 'Hills to dig into and a winding river', make: (n) => {
    const river = (x) => 34 * Math.sin(x / 62) + 26 * Math.sin(x / 31 + 2) * 0.4 + 18;
    return {
      land: (x, z) => {
        const d = z - river(x), far = smooth(62, 190, Math.abs(d + 14));
        return 36 * far * (0.45 + 0.75 * n(x, z, 85)) - 7.5 * smooth(17, 7, Math.abs(d));
      },
      ground: (x, z, h) => (h < -0.6 ? S.sand : h > 31 ? S.rock : n(x + 300, z, 46) > 0.58 ? S.meadow : S.grass),
      trees: (x, z, h) => (h > 3 && h < 26 ? smooth(0.42, 0.7, n(x - 90, z, 50)) : 0), view: { x: 0, z: 0, mpp: 0.26 } };
  } },
};

export function makeLand(game, id) {
  const { world } = game, r = SIZE / 2, seed = Math.floor(Math.random() * 1e6), random = seeded(seed), { land, ground, trees, view } = PRESETS[id].make(hills(seed));
  game.load({ game: 'tiny-tonnage', version: 1, size: SIZE, heights: `0*${(SIZE / 2 + 1) ** 2}`, surface: `0*${(SIZE / 2) ** 2}`, objects: [], lines: [], settings: { hour: 10, view } });
  const kinds = [...game.catalog.values()].filter((e) => e.group === 'nature' && /broadleaf|oak|birch|pine|spruce/.test(e.id));
  world.edit('New land', () => {
    world.sculpt(-r, -r, r, r, (x, z) => land(x, z), () => true);
    world.paint(-r, -r, r, r, (x, z) => ground(x, z, world.height(x, z)));
    const placed = [];
    for (let i = 0; i < 2600 && placed.length < 190 && kinds.length; i++) {
      const x = (random() - 0.5) * (SIZE - 12), z = (random() - 0.5) * (SIZE - 12);
      if (world.height(x, z) < world.waterAt(x, z) + 1 || random() > trees(x, z, world.height(x, z)) || placed.some(([a, b]) => Math.hypot(a - x, b - z) < 6.5)) continue;
      const entry = kinds[Math.floor(clamp(random() * 0.6 + 0.4 * (0.5 + 0.5 * Math.sin(x / 40 + z / 55)), 0, 0.999) * kinds.length)];
      placed.push([x, z]);
      world.add({ cat: entry.id, x, z, h: random() * 6.28, ...(entry.variants?.length && { variant: 1 + Math.floor(random() * entry.variants.length) }) });
    }
  });
  world.past.length = 0;
  world.emit('edit', 'new');
}
