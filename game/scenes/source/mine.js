// Map (x to the right, z down in the plan):
//
//   NW   hill, 24 m        N    bucket wheel excavator and spreader on the overburden terrace      NE  waste dump, 12 m
//   W    magazine, woods   mid  the pit, centre -40 -15, 26 m deep, haul road down its N and W walls   E   ROM loop, crusher
//   SW   lake              S    office and workshop in a loop of road                               SE  stockyard, silos, ore train on a loop
export const name = 'Open-cut mine';
export const about = 'Lean over the rim of a deep, bright pit where shovels fill giant haul trucks, and follow the ore up the ramp, over the stockpiles and into the waiting train';
export const order = 2;
export const view = { x: -24, z: -30, mpp: 0.25, azimuth: Math.PI / 4, pitch: 0.47, hour: 16.6 };

export function build(b) {
  const { game } = window, { world, network } = game, RAD = Math.PI / 180;
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v)), lerp = (p, q, t) => p + (q - p) * t;
  const smooth = (e0, e1, v) => { const t = clamp((v - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t); };
  const wave = (x, z, k = 1) => Math.sin(x * 0.041 * k + 1.3) * Math.cos(z * 0.037 * k + 0.4) + 0.5 * Math.sin((x + z) * 0.071 * k + 2.1) + 0.35 * Math.cos((x - 1.4 * z) * 0.113 * k);
  const ALL = [-256, -256, 256, 256];

  // ================================================================ the pit
  const C = [-40, -15], FLOOR = -25, BENCH = 5, LEDGE = 9, FACE = 0.38, ROAD = 28;
  const polar = (x, z) => { const dx = x - C[0], dz = C[1] - z; let a = Math.atan2(dz, dx) / RAD; if (a < -100) a += 360; return [a, Math.hypot(dx, dz)]; };
  const at = (deg, r) => [C[0] + r * Math.cos(deg * RAD), C[1] - r * Math.sin(deg * RAD)];
  const floorEdge = (deg) => { const c = Math.cos(deg * RAD) / 84, s = Math.sin(deg * RAD) / 57; return 1 / Math.hypot(c, s) + 2.5 * Math.sin(3 * deg * RAD + 1) + 1.6 * Math.sin(5 * deg * RAD); };
  const keys = [[14, 1], [100, -10], [192, FLOOR]];
  const rampY = (deg) => { if (deg <= 14) return 1; for (let i = 1; i < keys.length; i++) if (deg <= keys[i][0]) return lerp(keys[i - 1][1], keys[i][1], (deg - keys[i - 1][0]) / (keys[i][0] - keys[i - 1][0])); return FLOOR; };
  const window2 = (deg, a, a1, z1, z) => smooth(a, a1, deg) * (1 - smooth(z1, z, deg));
  /** Level places in the wall at this bearing, from below: [height, width].  The haul road, the shovel's bench, the drill bench. */
  const flats = (deg) => {
    const list = [[rampY(deg), ROAD * (deg < 14 ? 0 : 1 - smooth(208, 245, deg))]];
    const shelf = 46 * window2(deg, 98, 114, 146, 172), drill = 38 * window2(deg, -62, -48, -22, -6);
    if (shelf > 0.5) list.push([-10, shelf]);
    if (drill > 0.5) list.push([-5, drill]);
    return list.sort((p, q) => p[0] - q[0]);
  };
  const benches = (d) => { const up = FLOOR / BENCH + d / LEDGE, k = Math.floor(up + 1e-6); return BENCH * (k + clamp((up - k) / FACE, 0, 1)); };
  const wall = (deg, r) => {
    const d = r - floorEdge(deg);
    if (d <= 0) return FLOOR;
    let off = 0, least = Infinity;
    for (const [y, w] of flats(deg)) {
      if (w <= 0) continue;
      const from = (y - FLOOR) / BENCH * LEDGE + off;
      if (d < from) return Math.min(benches(d - off), y, least);
      if (d <= from + w) return Math.min(y, least);
      least = Math.min(least, y + 1.35 * (d - from - w));
      off += w;
    }
    return Math.min(benches(d - off), least);
  };
  /** Radius of the middle of a level place. */
  const middle = (deg, which) => { let off = 0; for (const [y, w] of flats(deg)) { const from = floorEdge(deg) + (y - FLOOR) / BENCH * LEDGE + off; if (Math.abs(y - which(deg)) < 0.01) return from + w / 2; off += w; } };

  // ================================================================ the lie of the land
  const BWE = [-25, -206];
  const natural = (x, z) => {
    const nw = smooth(150, 330, Math.hypot(x - 90, (z - 140) * 1.0) - 60) * smooth(-20, -190, x) * smooth(10, -150, z);
    let y = 1 + 0.55 * wave(x, z);
    y += 25 * nw * (0.86 + 0.09 * wave(x, z, 1.4));
    y += 9 * smooth(-205, -250, z + 4 * wave(x, 0, 2)) * smooth(110, 30, x);                             // ridge along the north
    y += 5 * smooth(-205, -250, x) * smooth(120, 60, z) * smooth(-120, 0, z);                              // west
    y += 7 * smooth(225, 252, z + 3 * wave(x, 0, 2)) * smooth(-120, -40, x) * smooth(40, -10, x);        // south bank
    y += 6 * Math.exp(-(((x - 148) / 34) ** 2 + ((z - 192) / 20) ** 2));                                 // the lookout inside the loop
    y += 9 * Math.exp(-(((x + 84) / 22) ** 2 + ((z + 210) / 34) ** 2));                                    // a good high face for the wheel
    return y;
  };
  b.land(...ALL, natural);
  // cutting for the bucket wheel: a terrace whose west end is the arc that the wheel cuts
  const cutting = (x, z) => { const far = Math.hypot(x - BWE[0], z - BWE[1]) - 41; return Math.min(far, x < BWE[0] ? Infinity : Math.max(Math.abs(z - BWE[1]) - 33, x - 118)); };
  const cut = b.evened((x, z) => 2 + 1.5 * Math.max(0, cutting(x, z)));
  b.land(-120, -256, 160, -150, (x, z, h) => Math.min(h, cut(x, z)));
  // the waste dump
  const dump = (x, z) => Math.max(0, Math.hypot(Math.max(0, Math.abs(x - 194) - 30), Math.max(0, Math.abs(z + 178) - 30)) - 30 - 2.5 * wave(x, z, 2));
  b.land(90, -256, 256, -70, (x, z, h) => Math.max(h, 12 - 0.72 * dump(x, z)));
  // level ground where people build
  const flat = (x0, z0, x1, z1, y, soft = 14) => b.land(x0 - soft, z0 - soft, x1 + soft, z1 + soft, (x, z, h) => lerp(y, h, smooth(0, soft, Math.hypot(Math.max(x0 - x, 0, x - x1), Math.max(z0 - z, 0, z - z1)))));
  flat(128, -86, 240, 118, 1);
  flat(-160, 108, -5, 196, 1);
  flat(40, 118, 236, 136, 1);
  // the pit itself
  const before = world.heights.slice();
  const pit = b.evened((x, z) => wall(...polar(x, z)));
  b.land(...ALL, (x, z, h) => Math.min(h, pit(x, z)));
  const dug = (x, z) => { const i = Math.round((x + 256) / 2), j = Math.round((z + 256) / 2), k = clamp(j, 0, 256) * 257 + clamp(i, 0, 256); return before[k] - world.heights[k]; };

  // causeway: land under a haul road that climbs a dump
  const dumpRoad = [[140, -70, 1], [122, -92, 1.6], [115, -122, 4.6], [124, -151, 7.8], [146, -169, 10.6], [164, -174, 12]];
  b.land(80, -190, 190, -60, (x, z, h) => {
    let best = Infinity, y = 0;
    for (let i = 1; i < dumpRoad.length; i++) {
      const [ax, az, ay] = dumpRoad[i - 1], [bx, bz, by] = dumpRoad[i], ux = bx - ax, uz = bz - az, t = clamp(((x - ax) * ux + (z - az) * uz) / (ux * ux + uz * uz), 0, 1), d = Math.hypot(ax + ux * t - x, az + uz * t - z);
      if (d < best) { best = d; y = lerp(ay, by, t); }
    }
    return Math.max(h, y - 0.8 * Math.max(0, best - 15));
  });

  // the lake
  const lake = (x, z) => Math.hypot((x + 226) / 1.0, (z - 186) / 1.35) - 33 - 4 * wave(x, z, 2.2);
  b.land(-256, 120, -160, 256, (x, z, h) => { const d = lake(x, z); return d < 0 ? Math.max(-9, -1.2 + 0.3 * d) : lerp(-1.2, h, smooth(0, 18, d)); });
  b.water(-256, 120, -160, 256, -2.3, (x, z) => lake(x, z) < -4);

  // ================================================================ surfaces
  const edge = (x, z) => 3.5 * wave(x, z, 2.6);
  b.surface(...ALL, 'meadow', (x, z) => wave(x + 40, z - 90, 0.8) + 0.3 * wave(x, z, 3) > -0.15);
  b.surface(...ALL, 'dirt', (x, z) => {
    if (dug(x, z) > 0.15) return true;
    const [deg, r] = polar(x, z);
    return wall(deg, r - 9 - edge(x, z)) < before[clamp(Math.round((z + 256) / 2), 0, 256) * 257 + clamp(Math.round((x + 256) / 2), 0, 256)] - 0.5;
  });
  b.surface(-120, -256, 160, -150, 'dirt', (x, z) => cutting(x, z) < 11 + edge(x, z));
  b.surface(90, -256, 256, -70, 'dirt', (x, z) => dump(x, z) < 20 + edge(x, z));
  b.surface(100, -112, 250, 24, 'dirt', (x, z) => Math.hypot(Math.max(0, Math.abs(x - 181) - 48), Math.max(0, Math.abs(z + 45) - 28)) < 18 + edge(x, z));
  b.surface(134, 26, 240, 118, 'gravel', (x, z) => Math.hypot(Math.max(0, Math.abs(x - 187) - 40), Math.max(0, Math.abs(z - 72) - 34)) < 12 + 0.6 * edge(x, z));

  // ================================================================ ways
  const oval = (x, z, rx, rz, n = 12, k = 1) => Array.from({ length: n }, (_, i) => { const a = 2 * Math.PI * i / n, c = Math.cos(a), s = Math.sin(a); return [x + rx * Math.sign(c) * Math.abs(c) ** k, z + rz * Math.sign(s) * Math.abs(s) ** k]; });
  b.line('haul', oval(181, -47, 46, 27, 12, 0.8), true);                                                 // ROM pad
  b.line('haul', oval(194, -178, 31, 25, 10, 0.9), true);                                                // on the dump
  b.line('haul', oval(-34, 10, 38, 17, 10, 0.85), true);                                                  // on the pit floor
  const ramp = [];
  for (let deg = 22; deg <= 192; deg += 10) ramp.push(at(deg, middle(deg, rampY)));
  b.line('haul', [[135, -47], [115, -48], ...ramp, [-122, 28], [-98, 22], [-72, 10]]);
  b.line('haul', dumpRoad.map(([x, z]) => [x, z]));

  const rect = (x0, z0, x1, z1, r) => [[x0 + r, z0], [(x0 + x1) / 2, z0], [x1 - r, z0], [x1 - 0.3 * r, z0 + 0.3 * r], [x1, z0 + r], [x1, (z0 + z1) / 2], [x1, z1 - r], [x1 - 0.3 * r, z1 - 0.3 * r], [x1 - r, z1], [(x0 + x1) / 2, z1], [x0 + r, z1], [x0 + 0.3 * r, z1 - 0.3 * r], [x0, z1 - r], [x0, (z0 + z1) / 2], [x0, z0 + r], [x0 + 0.3 * r, z0 + 0.3 * r]];
  const rail = b.line('rail', rect(36, 126, 242, 246, 56), true);
  b.line('road', rect(-168, 104, 6, 202, 20), true);                                                      // round the office and the workshop
  b.line('road', [[-168, 124], [-196, 114], [-214, 94], [-218, 66]]);                                                    // to the magazine
  b.line('road', [[6, 124], [30, 110], [74, 103], [104, 95], [118, 82], [126, 60]]);        // to the stockyard
  b.line('road', [[6, 180], [36, 186], [70, 190], [104, 190]]);                                          // over the railway to the lookout

  // ================================================================ belts and wires
  const belt = (points, lift = -8) => game.tools.build('conveyor', points, false, lift);
  const things = {};
  things.crusher = b.place('mine-crusher', 176, 5, 0, { paint: 'machine-orange', level: false });
  for (let x = 164; x <= 224; x += 12) b.place('dock-crane-rail-8', x, 42, 0);
  for (let x = 188; x <= 224; x += 12) b.place('dock-crane-rail-9', x, 103, 0);
  b.place('stacker', 176, 42, 180, { paint: 'machine-blue' });
  b.place('cargo-pile-ore-long', 188, 74, 0);
  b.place('cargo-pile-ore-8', 143, 80, 40);
  b.place('reclaimer', 212, 103, 0, { paint: 'machine-orange' });
  b.place('mine-loadout-silos', 112, 126, 0, { paint: 'building-white' });
  belt([[210, 5], [226, 8], [238, 18], [241, 32], [234, 42]]);
  belt([[194, 112], [160, 117], [116, 125]]);

  // overburden: wheel -> belt -> spreader
  b.place('bwe', BWE[0] - 2, BWE[1], 180, { paint: 'machine-white' });
  b.place('spreader', 84, -194, -32, { paint: 'machine-yellow' });
  b.line('conveyor', [[29, -211], [46, -213]], false, -20);

  // ================================================================ the train
  const track = network.tracks.get(rail.id), length = (cat) => { const { min, max } = game.kit.item(game.catalog.get(cat).item); return [min[0], max[0]]; };
  let s = 40;
  const couple = (cat, paint) => { const [lo, hi] = length(cat); s -= hi; const p = track.at(s); b.place(cat, p.x, p.z, p.h / RAD, { paint }); s += lo - 0.05; };
  couple('loco-diesel', 'rail-orange'); couple('loco-diesel', 'rail-orange');
  for (let i = 0; i < 13; i++) couple(i < 7 ? 'wagon-ore' : 'wagon-ore-empty', 'rail-blue');

  // ================================================================ people, lamps and other small things
  const all = (list) => { for (const [cat, x, z, deg = 0, options = {}] of list) b.place(cat, x, z, deg, options); };
  const crew = (x, z, cats) => cats.forEach((cat, i) => { const a = i * 360 / cats.length + 20, r = 1.3 + 0.25 * cats.length; b.place(cat, x + r * Math.cos(a * RAD), z - r * Math.sin(a * RAD), a + 180); });
  const lamps = (list, cat = 'yard-flood-mast', options = {}) => { for (const [x, z, deg] of list) b.place(cat, x, z, deg, options); };

  // ================================================================ at work in the pit
  const shelf = (deg, off = 0) => at(deg, middle(deg, () => -10) + off), drill = (deg, off = 0) => at(deg, middle(deg, () => -5) + off), onRamp = (deg, off = 5) => at(deg, middle(deg, rampY) + off);
  all([
    // the floor
    ['shovel-rope', -66, -52, 90, { paint: 'machine-white' }],
    ['shovel-hydraulic', 8, -50, 80, { paint: 'machine-orange' }],
    ['haul-240-empty', -30, -40, 180], ['haul-240-empty', -40, -18, 0, { paint: 'machine-white' }], ['haul-240', -90, -28, 300],
    ['dozer-large', 18, -20, 60],
    ['mine-pump-station', 27, 4, 90, { paint: 'plant-green' }],
    ['yard-light-tower', -20, -58, 270], ['yard-light-tower', -98, -30, 0], ['yard-light-tower', 38, -22, 180],
    ['ute-service', -72, 6, 0, { paint: 'truck-white' }],
    // the shovel's bench
    ['excavator-mining', ...shelf(127, 8), 127, { paint: 'machine-orange' }],
    ['haul-100-empty', ...shelf(118, -6), 210, { paint: 'machine-orange' }], ['haul-100-empty', ...shelf(138, -8), 60], ['haul-100', ...shelf(108, -4), 200],
    ['dozer-medium', ...shelf(144, 6), 200],
    ['yard-light-tower', ...shelf(116, 18), 290], ['yard-light-tower', ...shelf(146, 14), 330],
    // the drill bench
    ['mine-drill-pattern', ...drill(-52, -2), 40], ['drill-rig', ...drill(-46, 12), 40, { paint: 'machine-yellow' }], ['drill-rig', ...drill(-22, 10), 60, { paint: 'machine-orange' }],
    ['drill-truck', ...drill(-34, 9), 40, { paint: 'truck-white' }],
    ['yard-light-tower', ...drill(-60, 14), 120], ['yard-sign-hazard', ...drill(-32, -12), 320],
    // up and down the ramp
    ['haul-240', ...onRamp(40), 130], ['haul-240', ...onRamp(75, -5), 345, { paint: 'machine-white' }], ['haul-240', ...onRamp(150), 240], ['haul-240', ...onRamp(118, -5), 28],
    ['water-cart', ...onRamp(100), 190, { paint: 'machine-white' }],
    ['grader-mining', ...onRamp(60), 150],
    ['ute-toolboxes', ...onRamp(170, -5), 80],
    // ROM pad
    ['haul-240', 150, -72, 30], ['haul-100', 190, -18, 180], ['loader-mining', 168, -46, 0],
    ['cargo-pile-ore-8', 196, -47, 0], ['cargo-pile-ore-4', 176, -56, 60], ['dozer-wheel', 240, -60, 90], ['water-cart', 214, -128, 20],
    // the dump
    ['haul-240', 200, -153, 180], ['haul-240-empty', 226, -180, 270, { paint: 'machine-orange' }], ['dozer-large', 236, -146, 330], ['dozer-large', 164, -140, 240], ['grader-mining', 170, -190, 60, { paint: 'machine-white' }],
    
    ['yard-light-tower', 194, -178, 200], ['yard-light-tower', 240, -168, 160],
    // round the bucket wheel
    ['dozer-medium', 36, -176, 180], ['pickup', 40, -186, 180, { paint: 'machine-red' }], ['yard-light-tower', -52, -178, 60], ['yard-light-tower', 40, -236, 250],
    ['crib-room', 4, -172, 270], ['yard-toilet', 12, -172, 270], ['yard-generator', 18, -172, 0], ['mine-berm', 20, -164, 0], ['mine-berm', 42, -165, 0], ['mine-berm', -4, -165, 0], ['mine-berm', 0, -206, 90], 
  ]);
  // loads tipped side by side along the edge of the dump
  for (let i = 0; i < 7; i++) for (let j = 0; j < 2; j++) if (i < 6 || !j) b.place(i < 5 ? 'cargo-pile-sand-4' : 'cargo-pile-ore-4', 172 + i * 11 + j * 4, -222 - j * 11, b.between(0, 360));
  crew(-4, -30, ['yard-worker-radio', 'yard-worker-pointing']);
  crew(...drill(-40, -8), ['yard-worker-clipboard', 'yard-surveyor', 'yard-worker-standing']);
  crew(-4, -180, ['yard-worker-sitting', 'yard-worker-standing', 'yard-worker-radio']);

  // ================================================================ crusher and stockyard
  all([
    ['control-building', 146, 52, 0, { paint: 'building-cream' }],
    ['loader-large', 152, 92, 60], ['loader-medium', 174, 98, 90, { paint: 'machine-green' }],
    ['yard-worker-waving', 128, 62, 200],
  ]);
  lamps([[136, 30, 270], [200, 30, 270], [236, 60, 180], [236, 98, 160], [138, 104, 45], [142, -14, 60], [214, -10, 60], [134, -84, 300], [226, -88, 240]]);
  crew(150, 30, ['yard-worker-clipboard', 'yard-worker-standing']);

  // ================================================================ the office and the workshop
  b.surface(-94, 114, -8, 192, 'concrete');
  b.surface(-130, 108, -98, 146, 'asphalt');
  b.surface(-158, 150, -130, 194, 'paving', (x, z) => x < -132 || z > 172);
  all([
    ['mine-office', -146, 132, 0, { paint: 'building-cream' }], ['canteen', -146, 162, 0, { paint: 'building-yellow' }], ['mine-bathhouse', -118, 184, 90, { paint: 'building-white' }],
    ['high-workshop', -52, 129, 0, { paint: 'building-white' }], ['workshop-crane', -28, 176, 0, { paint: 'building-red' }], ['water-tower', -18, 122, 0, { paint: 'building-blue' }],
    ['tank-dome', -84, 121, 0, { paint: 'machine-green' }],
    ['crane-crawler', -60, 170, 200, { paint: 'machine-red' }], ['surface-miner', -78, 160, 90, { paint: 'machine-white' }], ['telehandler', -40, 152, 180], ['cargo-crates', -78, 178, 90, { paint: 'machine-red' }], ['cargo-crates', -72, 180, 80, { paint: 'machine-blue' }],
    ['yard-tyres', -79, 140, 0], ['yard-tyres', -88, 138, 90], ['haul-240-empty', -22, 143, 0, { paint: 'machine-orange', parked: true }], ['yard-drums', -66, 187, 0], ['yard-gas-bottles', -62, 187, 0], ['cargo-pipes', -20, 156, 90], ['yard-skip', -13, 162, 90, { paint: 'machine-blue' }],
    ['yard-coffee-van', -140, 184, 90, { paint: 'truck-teal' }], ['yard-picnic-table', -148, 178, 0, { paint: 'machine-red' }], ['yard-picnic-table', -154, 184, 40, { paint: 'machine-yellow' }], ['yard-picnic-table', -150, 190, 80, { paint: 'machine-blue' }],
    ['yard-flag', -128, 114, 0, { paint: 'machine-blue' }], ['yard-flag', -128, 109.5, 0, { paint: 'machine-orange' }], ['yard-bike-rack', -132, 150, 90], ['yard-sign-board', -110, 111, 270],
    ['bus-city', -110, 104, 180, { paint: 'truck-teal' }], ['yard-bus-shelter', -100, 97.5, 270],
    ['car-hatch', -170, 116, 0, { paint: 'truck-red' }], ['pickup', 40, 107, 0, { paint: 'machine-blue' }],
    ['lowbed-dozer', -40, 104, 0], ['truck-tanker', -168, 160, 270, { paint: 'truck-red' }], ['truck-crane', -90, 202, 0, { paint: 'truck-yellow' }], ['refuse-truck', 6, 160, 90], ['fire-pumper', -206, 104, 50],
    ['substation', -56, 226, 0, { paint: 'building-grey' }], ['yard-phone-mast', 26, 226, 0],
    ['mine-magazine', -218, 42, 270, { level: true }], ['yard-sign-hazard', -208, 80, 270],
  ]);
  // the car park
  ['truck-red', 'truck-white', 'truck-yellow', 'truck-teal', 'truck-blue', 'truck-orange', 'truck-white'].forEach((paint, i) => { b.place(i % 3 ? 'car-hatch' : 'car-estate', -125, 113.5 + i * 4.4, 0, { paint, parked: true }); if (i % 4 !== 1) b.place(i % 2 ? 'pickup' : 'van', -103, 113.5 + i * 4.4, 180, { paint: ['machine-white', 'machine-orange', 'machine-blue'][i % 3], parked: true }); });
  // the sun does its share
  for (const [x, z] of [[196, 160], [196, 194]]) b.place('solar-field', x, z, 0, { level: true });
  crew(-140, 178, ['yard-worker-standing', 'yard-worker-waving', 'yard-worker-standing', 'yard-worker-radio']);
  crew(-46, 146, ['yard-worker-clipboard', 'yard-worker-standing', 'yard-worker-pointing']);
  all([['yard-worker-walking', -134, 140], ['yard-worker-walking', -60, 150], ['yard-worker-barrow', -36, 160], ['yard-worker-walking', 150, 34], ['yard-worker-walking', 30, -184], ['yard-dog', -145, 174, 60]]);
  lamps([[-92, 116, 300], [-10, 150, 180], [-92, 190, 45], [-10, 190, 135]]);

  // ================================================================ the lookout inside the loop
  all([
    ['yard-coffee-van', 118, 200, 120, { paint: 'truck-red', level: true }], ['yard-picnic-table', 130, 192, 0], ['yard-picnic-table', 138, 197, 30], ['yard-picnic-table', 146, 190, 60], ['yard-bench', 134, 183, 90], ['yard-bench', 142, 183, 90],
    ['yard-billboard', 112, 176, 200, { paint: 'building-blue' }], ['yard-flag', 150, 184, 0, { paint: 'machine-yellow' }], ['yard-flag', 154, 187, 0, { paint: 'machine-green' }],
    ['car-estate', 90, 186, 0, { paint: 'truck-green' }], ['bus-coach', 60, 188, 180, { paint: 'truck-orange' }],
    ['yard-worker-walking', 126, 188], ['yard-worker-walking', 136, 190], ['yard-dog', 133, 188, 30],
  ]);
  b.place('launch', -226, 180, 60, { paint: 'machine-orange' }); b.place('yard-bench', -186, 172, 180);
  crew(140, 187, ['yard-worker-standing', 'yard-worker-waving', 'yard-worker-pointing']);

  // street lights on the side of the road
  const lit = (x0, z0, x1, z1, n) => { for (let i = 0; i < n; i++) { const t = (i + 0.5) / n, x = lerp(x0, x1, t), z = lerp(z0, z1, t); b.place('yard-street-light', x, z, Math.atan2(-(x1 - x0), -(z1 - z0)) / RAD + 180, { paint: 'plant-silver' }); } };
  lit(-150, 98.6, -12, 98.6, 4); lit(-12, 207.6, -150, 207.6, 4);

  // ================================================================ wires, pipes, fences
  b.line('power', [[-90, 236], [-140, 246], [-190, 250], [-255, 250]]);
  b.line('pipeline', [[27, 24], [24, 60], [14, 92], [-70, 92], [-150, 92], [-172, 104], [-184, 126], [-198, 146]]);
  const square = (x0, z0, x1, z1) => [[x0 + 1, z0], [(x0 + x1) / 2, z0], [x1 - 1, z0], [x1, z0 + 1], [x1, (z0 + z1) / 2], [x1, z1 - 1], [x1 - 1, z1], [(x0 + x1) / 2, z1], [x0 + 1, z1], [x0, z1 - 1], [x0, (z0 + z1) / 2], [x0, z0 + 1]];
  b.line('fence', square(-82, 210, -30, 243), true);

  b.line('fence', square(-93, 115, -9, 191), true);                                 // the workshop yard keeps its giants
  b.line('hedge', [[-97, 112], [-97, 146], [-98, 147.5], [-114, 147.5], [-130, 147.5]]);
  b.line('fence', [at(-13, 128), at(-13, 170)]);                                                          // big trucks keep off the drill bench
  // the mine is fenced off from the public road
  b.line('fence', [[-184, 74], [-168, 92], [-140, 95], [-60, 95], [6, 97], [40, 100], [72, 97], [104, 84], [122, 66], [123, 44], [134, 19], [160, 17.6], [252, 17.6]]);

  // ================================================================ woods
  const green = (x, z) => world.surfaceAt(x, z) < 2 && lake(x, z) > 4 && !(Math.abs(x + 56) < 34 && Math.abs(z - 226) < 20) && !(x > 40 && x < 100 && z > 70 && z < 100);
  const grove = (x, z, r, n, gap = 5.5, cats = ['tree-gum', 'tree-gum', 'tree-gum', 'tree-gum', 'tree-broadleaf', 'bush']) => b.scatter(cats, x - r, z - r, x + r, z + r, n, gap, (px, pz) => Math.hypot(px - x, pz - z) < r * (0.8 + 0.25 * wave(px, pz, 3)) && green(px, pz));
  grove(-232, -220, 34, 22); grove(-160, -236, 34, 16); grove(-236, -140, 26, 14); grove(-240, -40, 24, 12); grove(-236, 10, 22, 9); grove(-240, 98, 18, 8);
  grove(-20, 232, 24, 11); grove(-130, 230, 26, 16); grove(20, 246, 16, 5); grove(-86, -210, 22, 9);
  grove(186, 224, 16, 6); grove(90, 226, 22, 9); grove(80, 156, 18, 7); grove(150, 222, 14, 6); grove(236, 236, 18, 5);
  grove(80, -120, 22, 11); grove(74, 88, 14, 4); grove(-186, 60, 16, 5); grove(-196, 236, 14, 5, 6, ['reeds', 'bush', 'tree-gum']); grove(248, 90, 10, 4);
  b.scatter(['bush', 'bush-flowering', 'grass-tufts'], -256, -256, 256, 256, 12, 9, green);
  b.scatter(['boulder', 'boulder-large', 'rock-cluster', 'boulder-small'], -170, -170, 130, 100, 12, 10, (x, z) => !green(x, z) && network.nearest(x, z, 'road', 17) === null);
  b.scatter('reeds', -256, 120, -170, 256, 10, 4, (x, z) => lake(x, z) > -3 && lake(x, z) < 1.5);
  all([['yard-planter-tree', -114, 116], ['yard-planter-tree', -114, 128], ['yard-planter-tree', -114, 140], ['tree-blossom', -122, 154], ['tree-blossom', -110, 158], ['tree-blossom', -100, 153], ['yard-bench', -116, 160, 90], ['yard-picnic-table', -106, 166, 20, { paint: 'machine-green' }]]);
  for (const [x, z] of [[-152, 114], [-134, 114], [-152, 150]]) b.place('tree-gum', x, z, 0);
}
