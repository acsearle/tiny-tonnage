// A limestone quarry in a hillside (north-west), crushing and screening beside it, two concrete plants inside a ring road, a yard of
// precast parts, a quay on a small river and a country road with a bridge.  x to the right, z towards the viewer; metres.
export const name = 'Quarry and concrete works';
export const about = 'White limestone round a turquoise pool, down through crusher and kiln to the concrete works, the village and the barges'
export const order = 5;
export const view = { x: -14, z: -76, mpp: 0.255, azimuth: 0.62, pitch: 0.43, hour: 10.4 };

export function build(b) {
  const { world } = b, clamp = (v, a, c) => Math.min(c, Math.max(a, v)), lerp = (p, q, t) => p + (q - p) * t;
  const smooth = (a, c, v) => { const t = clamp((v - a) / (c - a), 0, 1); return t * t * (3 - 2 * t); };
  // ------------------------------------------------------------------ land
  const hash = (i, j) => { const s = Math.sin(i * 127.1 + j * 311.7) * 43758.5453; return s - Math.floor(s); };
  const noise = (x, z, size) => {
    x /= size; z /= size;
    const i = Math.floor(x), j = Math.floor(z), u = smooth(0, 1, x - i), v = smooth(0, 1, z - j);
    return lerp(lerp(hash(i, j), hash(i + 1, j), u), lerp(hash(i, j + 1), hash(i + 1, j + 1), u), v);
  };
  const box = (x, z, x0, z0, x1, z1, r = 0) => {                                    // metres outside a rectangle with round corners
    const u = Math.max(x0 + r - x, x - x1 + r), v = Math.max(z0 + r - z, z - z1 + r);
    return Math.hypot(Math.max(u, 0), Math.max(v, 0)) + Math.min(Math.max(u, v), 0) - r;
  };
  const wob = (x, z) => 5 * (noise(x, z, 26) - 0.5) + 2.5 * (noise(x, z, 9) - 0.5);
  const middle = (z) => 172 + 24 * smooth(-80, -235, z) - 44 * smooth(82, 235, z);
  const quay = (z) => Math.abs(z) < 78;
  const river = (x, z) => Math.abs(x - middle(z)) - 22 - (quay(z) && x < 172 ? 0 : 3 * (noise(x + 40, z, 22) - 0.5));      // < 0 in the water
  const pond = (x, z) => Math.hypot((x + 214) / 1.15, z - 190) - 13 - 5 * (noise(x, z, 14) - 0.5);
  const pit = (x, z) => box(x, z, -186, -162, 90, -30, 26) - wob(x, z);
  const FACES = [[0, 10], [40, 18], [64, 26], [88, 34]];                            // from this distance the ground goes up to this height
  const benches = (d) => { let h = 1; for (const [from, y] of FACES) if (d > from) h = lerp(h, y, clamp((d - from) / 3.4, 0, 1)); return h; };
  const walls = b.evened((x, z) => benches(pit(x, z)));
  const hill = (x, z) => {
    const q = -x * 0.55 - z * 0.83;
    return (33 + 7 * (noise(x, z, 60) - 0.4)) * smooth(96, 232, q + 26 * (noise(x, z, 70) - 0.5));
  };
  const lake = (x, z) => Math.hypot((x + 109) / 38, (z + 91) / 19) + 0.22 * (noise(x, z, 17) - 0.5);                 // the old sump in the middle of the pit: < 1
  const works = (x, z) => smooth(4, 40, Math.min(box(x, z, -44, -180, 256, 172, 10), box(x, z, -190, -165, 0, -20, 10)));      // 0 on the flat site
  b.land(-256, -256, 256, 256, (x, z) => {
    let h = 7 * noise(x, z, 75) * works(x, z) + hill(x, z) * smooth(0, 26, box(x, z, -14, -184, 190, 40, 20) + wob(x, z));
    h += 9 * smooth(20, 80, x) * smooth(-172, -250, z) * noise(x + 90, z, 50);
    if (x > 200) h += 5 * smooth(206, 256, x) * noise(x, z, 60);
    h = Math.min(h, walls(x, z));
    if (lake(x, z) < 1.22) h = Math.min(h, lerp(-9, 1, smooth(0.62, 1.22, lake(x, z))));
    const p = pond(x, z);
    h = lerp(-6, lerp(-0.4, h, smooth(0, 26, p)), smooth(-9, 1, p));
    const r = river(x, z);
    if (quay(z) && x < 172) return x <= 150 ? h * smooth(150, 120, x) : -9;
    return r > 0 ? lerp(-0.3, h, smooth(2, 30, r)) : lerp(-0.3, -8.5, smooth(0, -13, r));
  });
  b.water(90, -256, 256, 256, 60, (x, z) => river(x, z) < 0);
  b.water(-160, -120, -60, -60, 60, (x, z) => lake(x, z) < 0.94);
  b.water(-245, 160, -180, 220, 60, (x, z) => pond(x, z) < 0);

  // ------------------------------------------------------------------ ground
  const edge = (x, z, k = 1) => k * (5 * (noise(x, z, 13) - 0.5) + 3 * (noise(x, z, 5) - 0.5));
  const all = (kind, where) => b.surface(-256, -256, 256, 256, kind, where), zone = (kind, x0, z0, x1, z1, r = 8, k = 1) => all(kind, (x, z) => box(x, z, x0, z0, x1, z1, r) + edge(x, z, k) < 0);
  all('meadow', (x, z) => noise(x + 300, z, 46) > 0.57);
  all('sand', (x, z) => { const r = river(x, z); return r < 2.5 + 2 * noise(x, z, 9) || pond(x, z) < 1.5; });
  const cut = (x, z) => hill(x, z) > benches(pit(x, z)) - 0.5;
  const stone = (x, z) => x < -34 + edge(x, z) && pit(x, z) < 0 || (pit(x, z) < 92 && cut(x, z));             // white limestone, a little loam on it
  all('gravel', stone); all('dirt', (x, z) => stone(x, z) && pit(x, z) > 34 && noise(x + 20, z * 1.6, 38) > 0.68);
  zone('gravel', -40, -182, 146, -48, 14);
  all('sand', (x, z) => lake(x, z) < 1.1 && x < -60);
  zone('concrete', 4, -46, 123, 62, 28, 0);
  zone('concrete', -42, 74, 56, 168, 6, 0.4);
  zone('asphalt', 64, 72, 122, 126, 5, 0);
  zone('gravel', 70, -40, 120, 29, 12, 0.8);
  zone('asphalt', -119, 150, -81, 184, 4, 0);
  zone('dirt', -52, -110, -24, -78, 12, 1.6);
  zone('gravel', 84, -194, 140, -150, 12);
  all('grass', (x, z) => box(x, z, -34, -84, 30, -44, 12) + edge(x, z, 2.2) < 0 && x < 8 && z > -72 || box(x, z, 92, -76, 132, -44, 12) + edge(x, z, 1.4) < 0 && x < 116);
  all('concrete', (x, z) => x > 128 && x < 156 && Math.abs(z) < 77);

  const crops = (x0, z0, x1, z1) => b.surface(x0, z0, x1, z1, 'dirt', (x) => Math.floor((x - x0) / 2) % 3 === 0);
  crops(210, -86, 252, -18); crops(210, -10, 252, 58);

  // ------------------------------------------------------------------ roads
  const ring = b.line('road', [[4, 40], [4, -20], [18, -42], [60, -46], [106, -42], [122, -22], [122, 34], [108, 58], [62, 62], [20, 60]], true);
  b.line('road', [[-190, 160], [-216, 148], [-240, 166], [-244, 200], [-224, 230], [-192, 226], [-178, 196]], true);
  b.line('road', [[200, 156], [206, 122], [228, 108], [242, 130], [243, 176], [232, 212], [208, 218], [196, 192]], true);
  b.line('road', [[-178, 196], [-120, 186], [-45, 182], [30, 181], [80, 178], [118, 166], [170, 156], [200, 156]]);
  b.line('road', [[62, 62], [61, 100], [60, 180]]);
  b.line('road', [[4, 6], [38, 7], [57, 20], [62, 40], [62, 62]]);
  b.line('road', [[4, 6], [-45, 10], [-100, 14], [-150, 28], [-196, 62], [-222, 105], [-216, 148]]);
  b.line('road', [[-46, 10], [-50, 60], [-50, 120], [-46, 182]]);
  b.line('haul', [[-62, -62], [-110, -52], [-154, -62], [-170, -90], [-154, -120], [-108, -132], [-66, -122], [-48, -92]], true);
  b.line('haul', [[-156, -63], [-186, -58], [-206, -84], [-210, -130], [-198, -166], [-165, -180], [-120, -181], [-72, -180]]);
  b.line('road', [[-100, 14], [-102, -14]]);

  const steep = (x, z, y) => Math.max(Math.abs(b.height(x + 2, z) - b.height(x - 2, z)), Math.abs(b.height(x, z + 2) - b.height(x, z - 2))) > y;                // the roads have changed the faces a little
  all('rock', (x, z) => { const d = pit(x, z); return x < 4 && d > -6 && d < 100 && steep(x, z, 1.5) && b.world.surfaceAt(x, z) !== 5; });

  // ------------------------------------------------------------------ crushing and screening
  const P = b.place.bind(b);
  P('mine-crusher', 2, -96, 0, { paint: 'machine-orange' });
  P('mine-screening', 90, -98, 0, { paint: 'building-green' });
  P('mine-radial-stacker', 28, -148, 180, { paint: 'machine-yellow' });
  b.line('conveyor', [[36, -95.5], [68, -98]]);
  b.line('conveyor', [[80, -124], [66, -140], [50, -148]]);
  P('barge-hopper', 158, -36, 90, { paint: 'ship-red' });
  b.line('conveyor', [[112, -90], [126, -72], [138, -50], [146, -44], [153.6, -44]]);
  P('mine-mobile-crusher', -38, -146, 0, { paint: 'machine-orange' });
  P('mine-mobile-screen', -14, -146, 0, { paint: 'machine-green' });
  P('mine-lime-kiln', 112, -178, 0, { paint: 'plant-white', level: true });
  P('mine-pump', -80, -92, 0, { y: -2, paint: 'machine-yellow' });
  P('cargo-pile-gravel-8', 130, -108, 0); P('cargo-pile-sand-8', 118, -146, 30); P('cargo-pile-gravel-4', 88, -150, 0); P('cargo-pile-salt-4', 128, -84, 0); P('cargo-pile-salt-4', 62, -62, 0);
  P('loader-large', 104, -130, 0); P('loader-medium', 68, -156, 90);

  // ------------------------------------------------------------------ concrete plants
  P('mine-concrete-plant', 38, -16, 0, { paint: 'building-white' });
  P('cargo-pile-sand-8', 100, -18, 20); P('cargo-pile-gravel-8', 100, 12, 80); P('cargo-pile-sand-4', 86, -33, 0);
  P('loader-large', 78, -6, 0); P('loader-medium', 80, 14, 90, { paint: 'machine-orange' });
  P('mine-batch-tower', 30, 34, 0, { paint: 'building-yellow' });
  for (const z of [22, 31, 40]) P('mine-cement-silo', 16, z, 180, { paint: 'building-blue' });
  P('mine-washout-pit', 47, 49, 0);
  P('mine-aggregate-bays', 92, 42, 90);

  // ------------------------------------------------------------------ quay
  P('barge-deck', 158, 34, 90, { paint: 'ship-blue' });
  P('crane-crawler', 139, 32, 0, { paint: 'machine-red' });
  P('cargo-pipes-large', 133, 56, 90, { paint: 'machine-blue' }); P('cargo-pipes-large', 139, 56, 90, { paint: 'machine-green' });
  P('cargo-culvert-box', 133, 12, 90); P('cargo-culvert-box', 138, 12, 90);
  for (const z of [-66, -40, -14, 12, 38, 64]) P('dock-bollard', 148.6, z, 0);

  // ------------------------------------------------------------------ precast yard
  P('vault-hall', -22, 96, 0, { paint: 'building-cream' });
  P('tower-crane-low', 26, 122, 90, { paint: 'machine-red' });
  b.grid('cargo-culvert', -34, 126, 0, 3, 6, 2, 7);
  b.grid('cargo-segments', -4, 126, 0, 2, 9, 3, 7);
  b.grid('cargo-blocks', -36, 148, 0, 4, 6, 2, 5); b.grid(['cargo-container-20', 'cargo-container-open'], -30, 162, 0, 3, 7);
  b.grid('cargo-culvert-box', 22, 152, 0, 4, 5, 2, 6);
  b.grid('cargo-bridge-beam', 28, 82, 0, 1, 0, 3, 4);
  P('concrete-pump-working', 6, 146, 30, { paint: 'truck-red' }); P('cargo-sheet', 38, 128, 0, { paint: 'machine-blue' }); P('cargo-lumber', 38, 133, 0); P('cargo-lumber', 38, 137, 0);
  P('telehandler', 8, 112, 0); P('telehandler', 16, 134, 90, { paint: 'machine-yellow' });

  // ------------------------------------------------------------------ gate and office
  P('office-small', 92, 84, -90, { paint: 'building-cream' });
  P('works-gate-open', 71.4, 150, 90, { paint: 'building-blue' });
  P('truck-wash', 82, 116, 0);

  // ------------------------------------------------------------------ in the quarry
  P('shovel-hydraulic', -104, -150, 90, { paint: 'machine-orange' });
  P('excavator-mining', -157, -195, 0, { paint: 'machine-yellow' });
  P('excavator-35t', -60, -146, 90); P('excavator-35t', -178, -112, 180, { paint: 'machine-orange' });
  P('drill-rig', -130, -218, 0, { paint: 'machine-red' });
  P('dozer-large', -60, -40, 180); P('dozer-medium', -160, -36, 0, { paint: 'machine-orange' });
  P('haul-100', -110, -50, 180); P('haul-100', -165, -80, 90, { paint: 'machine-white' }); P('haul-100-empty', -108, -130, 0); P('haul-100-empty', -205, -100, 90);
  P('dumper', -60, -65, 0); P('dumper-empty', -50, -92, 90); P('dumper', -120, -181, 180, { paint: 'machine-orange' });
  P('water-cart', -66, -122, 0, { paint: 'machine-blue' }); P('grader', -150, -62, 0);

  P('mine-drill-pattern', -92, -217, 0);
  P('mine-magazine', 8, -218, 0, { level: true });
  P('yard-offices', -122, -14, 90, { level: true, paint: 'building-blue' }); P('site-cabin', -82, -14, 180, { level: true, paint: 'building-yellow' }); P('yard-toilet', -82, -21, 180, { paint: 'machine-green' });
  P('yard-sign-hazard', -92, -30, -90); P('yard-sign-limit', -110, -30, -90); P('yard-windsock', -72, -26, 0);
  P('yard-light-tower', -152, -92, 20, { level: 2 }); P('yard-light-tower', -106, -67, 130, { level: 2 }); P('yard-light-tower', -90, -146, -100, { paint: 'machine-orange' }); P('yard-light-tower', -96, -195, 180);
  for (const [x, z, h] of [[-176, -140, -30], [-65.5, -93, 160], [-150, -206, -90]]) P('yard-flood-mast', x, z, h);

  // ------------------------------------------------------------------ light
  for (const [x, z, h] of [[12, 13, 0], [60, -38, -70], [110, -31, -150], [115, 30, 150], [70, 32, 90], [40, 55, 60], [-20, -70, -40], [58, -84, -90], [62, -122, 150], [140, -130, 180], [8, -170, 0], [130, -66, 0], [130, 0, 0], [130, 68, 40]]) P('yard-flood-mast', x, z, h, { paint: 'plant-white' });
  for (const [x, z, h] of [[-38, 118, 0], [-6, 164, 90], [50, 164, 135], [50, 78, -135]]) P('yard-flood-mast', x, z, h, { paint: 'machine-yellow' });
  const lamps = (points, h) => { for (const [x, z] of points) P('yard-street-light', x, z, h); };
  lamps([[-150, 197.5], [-108, 191], [-72, 189.5], [-20, 187.5], [16, 187.5], [48, 187], [86, 183.5]], 90);
  lamps([[66.5, 82], [66.5, 112], [66.5, 136]], 180); lamps([[-56, 70], [-56, 100], [-56, 134]], 0); lamps([[-24, 15.5], [-72, 18.5], [-128, 27]], 90);
  lamps([[210, 118], [199, 168]], 180); lamps([[249, 140], [250, 178]], 180); lamps([[220, 226]], 90); lamps([[-190, 150], [-223, 239]], -90); lamps([[-252, 182]], 0);

  // ------------------------------------------------------------------ gate, office, car park
  b.line('fence', [[-44, 72], [-44, 171], [20, 172], [55, 172]]);
  b.line('fence', [[68, 167], [100, 157], [120, 148], [126, 128], [126, 84]]);
  b.line('hedge', [[70, 71], [104, 71]]);
  P('yard-sign-board', 75, 171, -82); P('yard-billboard', -26, 175, -90, { paint: 'building-blue' });
  for (const [i, paint] of ['machine-blue', 'machine-yellow', 'machine-green'].entries()) P('yard-flag', 77 + i * 6, 161 - i * 1.8, 0, { paint });
  P('yard-weighbridge', 71.4, 133, 90, { paint: 'building-white' });
  P('yard-bike-rack', 74, 98, 90); P('yard-bicycle', 77, 98, 90, { paint: 'machine-red' }); P('yard-bicycle', 71.5, 98.5, 80, { paint: 'machine-blue' });
  for (const [x, z] of [[84, 100], [92, 100.5], [100, 100]]) P('yard-planter-tree', x, z, 0);
  for (const z of [109, 121]) { b.surface(98, z - 1, 121, z + 1, 'grass'); }
  for (const x of [101, 108, 115]) P('tree-young', x, 121, x); P('tree-young', 101, 109, 0);
  P('yard-vending', 104, 102, 0, { paint: 'machine-orange' });
  P('yard-coffee-van', 110, 103, 0, { paint: 'truck-red' }); P('yard-picnic-table', 105, 114, 20, { paint: 'machine-red' }); P('yard-picnic-table', 111, 115, 70, { paint: 'machine-yellow' }); P('yard-picnic-table', 117, 113, 10, { paint: 'machine-blue' });
  P('yard-bench', 116, 98, 180); P('yard-bins', 116, 94, 180); P('yard-dish', 118, 78, 45);
  P('yard-bus-shelter', 28, 175, -90, { paint: 'building-red' });

  // ------------------------------------------------------------------ small things about the works
  P('yard-tool-shed', 47, 104, 180, { paint: 'building-red' }); P('yard-pallets', 46, 110, 0); P('yard-pallets', 43, 111, 90); P('yard-skip', 46, 116, 90, { paint: 'machine-blue' }); P('yard-ibc', 47, 122, 0);
  P('site-office', 48, 92, 180, { paint: 'building-white' }); P('cargo-pipes', 30, 100, 0); P('cargo-beams', 30, 105, 0); P('cargo-bricks', -30, 119, 0); P('cargo-bricks', -24, 119, 0); P('cargo-big-bags', -14, 119, 0, { paint: 'machine-blue' });
  P('yard-generator', 48, 26, 0, { paint: 'machine-green' }); P('control-cabin', 71, -29, 0, { paint: 'building-white' }); P('yard-drums', 47, 31, 0); P('yard-skip', 45, 36, 0, { paint: 'machine-red' });
  P('crib-room', -14, -62, -90, { paint: 'building-yellow' }); P('yard-picnic-table', -5, -60, 0, { paint: 'machine-green' }); P('yard-tyres', -28, -76, 0); P('tank-cone', 44, -62, 0, { paint: 'building-blue' });
  P('yard-offices', 134, -14, 180, { paint: 'building-green' }); P('dock-life-ring', 147.5, -2, 0); P('dock-life-ring', 147.5, -58, 0); P('yard-cable-drums', 133, -26, 0, { paint: 'machine-orange' });
  P('yard-barrier-plastic', 132, 70, 90); P('yard-barrier-plastic', 138, 70, 90); P('yard-barrier-plastic', 144, 70, 90);
  for (const [x, z] of [[-52, -36], [-120, -34], [42, 42], [46, 42]]) P('yard-cone', x, z, 0);

  // ------------------------------------------------------------------ people
  const talk = (x, z, ...who) => who.forEach((w, i) => { const a = i / who.length * 2 * Math.PI + x; P(`yard-worker-${w}`, x + 1.1 * Math.cos(a), z - 1.1 * Math.sin(a), a * 180 / Math.PI + 180, { paint: b.pick(['machine-white', 'machine-yellow', 'machine-blue', 'machine-red']) }); });
  talk(-86, -7, 'clipboard', 'standing', 'radio'); talk(68, 18, 'pointing', 'clipboard'); talk(144, 46, 'radio', 'standing', 'pointing'); talk(143, -30, 'standing', 'clipboard'); talk(36, 112, 'pointing', 'standing', 'clipboard'); talk(24, 142, 'shovel', 'radio', 'pointing');
  talk(-14, -56, 'standing', 'radio', 'standing'); talk(112, 107.4, 'standing', 'standing', 'clipboard'); talk(75, 146, 'radio', 'standing'); talk(-119, -5, 'pointing', 'standing');
  for (const [x, z] of [[40, 88], [2, 120], [92, 106], [136, 44], [74, 24], [4, -78], [-114, -24], [86, 146], [208, 170], [220, 190], [-200, 176], [146, -10]]) P('yard-worker-walking', x, z, b.between(0, 360), { paint: b.pick(['machine-white', 'machine-yellow', 'machine-blue', 'machine-red']) });
  P('yard-worker-barrow', 10, 96, 0); P('yard-worker-barrow', 30, 53, 0); P('yard-worker-waving', 148, 66, 0); P('yard-surveyor', -130, -26, 60); P('yard-worker-shovel', 72, 44, 0); P('yard-flagger', -34, -46, 180);

  // ------------------------------------------------------------------ the village on the south road
  for (const [i, x] of [-58, -34, -8, 18, 44, 70, 96].entries()) {
    const z = 182 - Math.max(0, x - 40) * 0.09 + 20;
    P(i % 3 === 1 ? 'house-terrace' : 'house', x, z, 90, { level: true, paint: ['building-white', 'building-cream', 'building-yellow', 'building-red', 'building-blue', 'building-white', 'building-cream'][i] });
    P(b.pick(['tree-blossom', 'tree-broadleaf-small']), x + 12.5, z + 3, 40); P('tree-blossom', x - 4, z + 13, 90);
  }
  for (const [x, z, paint] of [[-140, 214, 'building-yellow'], [-160, 212, 'building-white']]) P('house', x, z, 80, { level: true, paint });
  b.line('hedge', [[-66, 222], [20, 222], [104, 217]]);

  // ------------------------------------------------------------------ countryside: east bank
  P('canteen', 220, 150, 180, { paint: 'building-yellow', level: true });
  P('yard-coffee-van', 210, 184, 100, { paint: 'truck-teal' }); for (const [x, z, h, paint] of [[204, 176, 0, 'machine-red'], [214, 175, 40, 'machine-blue'], [213, 192, 80, 'machine-yellow'], [216, 134, 20, 'machine-green']]) P('yard-picnic-table', x, z, h, { paint });
  P('yard-dog', 207, 180, 30); P('yard-flag', 212, 164, 0, { paint: 'machine-red' }); P('yard-bench', 226, 176, 180); P('yard-bicycle', 224, 136, 60, { paint: 'machine-yellow' }); P('yard-bicycle', 226, 134.5, 70, { paint: 'machine-green' });
  b.line('jetty', [[166, 194], [139, 194]]);
  P('shed-half', 226, 78, 180, { paint: 'building-red', level: true });
  b.line('hedge', [[206, 62], [206, -12]]); b.line('hedge', [[206, -16], [206, -88]]); b.line('hedge', [[208, -14], [254, -14]]);

  // ------------------------------------------------------------------ countryside: west
  P('solar-field', -88, 60, 0, { level: true }); P('solar-field', -88, 98, 0, { level: true });
  b.grid('tree-blossom', -172, 92, 0, 5, 10, 7, 11);
  P('fuel-station', -100, 164, 90, { paint: 'building-red', level: true });
  P('yard-picnic-table', -200, 200, 0, { paint: 'machine-red' }); P('yard-bench', -196, 184, 0);
  b.line('hedge', [[-120, 40], [-120, 112]]);
  P('yard-phone-mast', -236, -238, 0, { level: true });

  // ------------------------------------------------------------------ boats
  P('tug-small', 176, -150, 90, { paint: 'ship-green' }); P('launch', 176, 60, -90, { paint: 'ship-white' }); P('launch', 126, 226, -80, { paint: 'machine-orange' }); P('yacht-furled', 144, 199.8, 0, { paint: 'ship-blue' });
  P('dock-buoy-port', 188, -100, 0); P('dock-buoy-starboard', 178, 84, 0);

  // ------------------------------------------------------------------ traffic
  const go = (cat, x, z, h, paint) => P(cat, x, z, h, { paint });
  go('truck-mixer', 2, 20, 90, 'truck-yellow'); go('truck-mixer', 59, 120, 90, 'truck-teal'); go('truck-mixer', 124, 0, 90, 'truck-red'); go('truck-mixer', -48, 90, 90, 'truck-orange');
  go('truck-mixer-6x4', 100, 173, 10, 'truck-blue'); go('truck-mixer-6x4', 80, 60, 180, 'truck-purple'); go('truck-mixer', 60, -48, 180, 'truck-green');
  go('semi-tank', -90, 187, 0, 'truck-white'); go('semi-pipes', 25, 179, 180, 'truck-teal'); go('truck-flatbed', -100, 184, 0, 'truck-red'); go('semi-tipper', -140, 26, 30, 'truck-green'); go('truck-dump', -20, 6, 0, 'truck-red'); go('truck-dump-8x4', 86, 28, 0, 'truck-orange');
  go('bus-city', -212, 232, 180, 'machine-red'); go('car-hatch', 243, 150, 90, 'truck-yellow'); go('car-estate', 206, 124, 45, 'truck-blue'); go('car-hatch', -243, 180, -90, 'truck-red'); go('van', -60, 12, 180, 'machine-white'); go('pickup', -104, -4, 90, 'machine-red'); go('ute-service', 90, -46, 0, 'truck-white'); go('farm-tractor', 230, 212, 0, 'machine-green');

  // ------------------------------------------------------------------ trees
  const wild = (x, z) => river(x, z) > 6 && pond(x, z) > 5 && !game.network.nearest(x, z, 'road', 9), cluster = (x, z, size, k) => noise(x + 70, z - 40, size) > k;
  const wood = (list, x0, z0, x1, z1, count, gap, where = () => true) => b.scatter(list, x0, z0, x1, z1, count, gap, (x, z) => wild(x, z) && where(x, z));
  const pines = ['tree-pine', 'tree-spruce'], birches = ['tree-birch', 'tree-birch', 'tree-birch', 'tree-broadleaf-small'];
  wood(pines, 42, -253, 180, -188, 48, 7, (x, z) => z < -192 + 12 * noise(x, z, 20) && cluster(x, z, 40, 0.36));
  wood(pines, -44, -253, 40, -186, 26, 6.5, (x, z) => pit(x, z) > 66 || x > -20);
  wood(pines, -249, -249, -50, -232, 26, 7, (x, z) => pit(x, z) > 92);
  wood(birches, 212, -250, 250, -96, 42, 5, (x, z) => cluster(x, z, 30, 0.52));
  wood(birches, -46, 192, 96, 252, 40, 5, (x, z) => cluster(x, z, 34, 0.56) && z > 226);
  wood(birches, -250, 30, -205, 130, 26, 6.5, (x, z) => x < -212 - (z < 60 ? -20 : 0));
  wood([...birches, 'tree-oak'], -165, 204, -60, 250, 22, 6.5, (x, z) => cluster(x, z, 38, 0.56));
  wood(['tree-oak', 'tree-broadleaf'], -48, 20, -2, 64, 5, 14); P('tree-oak', 230, 168, 40); P('tree-oak', 214, 205, 100); P('tree-birch', 226, 194, 0); P('tree-birch', 231, 190, 50); P('tree-broadleaf-small', 228, 200, 0);
  wood(['tree-broadleaf', 'tree-birch'], -186, -26, -126, 10, 9, 9); wood(['tree-broadleaf', 'tree-birch'], -90, -26, -20, 4, 8, 9, (x) => x > -68);
  wood(pines, 92, -72, 118, -52, 7, 6); wood(['tree-birch', 'bush-flowering'], -30, -70, 6, -50, 7, 7);
  wood(['tree-birch', 'tree-broadleaf-small'], 126, 84, 140, 150, 8, 7);
  wood(['bush', 'bush-flowering', 'flowers'], -250, 60, 130, 252, 26, 10, (x, z) => b.world.surfaceAt(x, z) < 2);
  wood(['bush', 'bush-flowering', 'flowers'], 198, -250, 252, 250, 14, 10, (x, z) => b.world.surfaceAt(x, z) < 2);
  wood(['boulder-large', 'rock-cluster', 'boulder'], -230, -232, -30, -30, 30, 9, (x, z) => { const d = pit(x, z); return [0, 40, 64].some((f) => d > f - 5 && d < f - 1) && !game.network.nearest(x, z, 'road', 23); });
  for (let i = 0; i < 9; i++) { const a = i * 0.7 + 0.2; for (let r = 8; r < 30; r += 0.5) { const x = -214 + r * Math.cos(a), z = 190 + r * Math.sin(a); if (pond(x, z) > -1.2) { P(i % 3 ? 'reeds' : 'pond-rocks', x, z, i * 40); break; } } }
  P('tree-birch', -228, 174, 0); P('tree-birch', -224, 171, 60); P('tree-blossom', -198, 214, 0); P('tree-broadleaf', -233, 205, 0);
  P('lily-pads', -210, 188, 0); P('lily-pads', -217, 193, 90);
}
