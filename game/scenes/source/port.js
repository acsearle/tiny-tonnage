export const name = 'Container port';
export const about = 'Quay cranes unload a giant of a ship while lorries, trains and tugs come and go around a village green';
export const order = 1;
export const view = { x: 2, z: -40, mpp: 0.25, azimuth: 1.25 * Math.PI, pitch: 0.5, hour: 10 };

// The plan.  x to the right, z towards the viewer; numbers in metres.
//   z < -96            sea; the big ship lies along the quay z = -96, a feeder along the quay x = 130
//   -92 .. -48         quay cranes, wide road between their legs, boxes just landed behind them
//   -38, 7, 50         terminal roads; between them rubber-tyred gantries, a depot with stackers, straddle carriers
//   68                 the lorries' road: gate, along the terminal, gate; then round through the green and across the railway twice
//   80 .. 200          railway: a loop with rail gantries on its straight side, round a hill with trees
//   x > 75, z > 80     offices, ferry, village green, marina, headland with breakwater and lighthouse
export function build(b) {
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v)), smooth = (a, c, v) => { const t = clamp((v - a) / (c - a), 0, 1); return t * t * (3 - 2 * t); };
  const hash = (i, j) => { const v = Math.sin(i * 127.1 + j * 311.7) * 43758.5453; return v - Math.floor(v); };
  const lump = (x, z) => { const i = Math.floor(x), j = Math.floor(z), u = smooth(0, 1, x - i), v = smooth(0, 1, z - j); return (hash(i, j) * (1 - u) + hash(i + 1, j) * u) * (1 - v) + (hash(i, j + 1) * (1 - u) + hash(i + 1, j + 1) * u) * v; };
  const wave = (x, z, size = 22) => 3.4 * (0.65 * lump(x / size, z / size) + 0.35 * lump(x / size * 2.3 + 9, z / size * 2.3 + 5) - 0.5);                      // about -1.5 .. 1.5, irregular
  const near = (x, z, list) => {                                                   // distance to a chain of points, and on which side: > 0 to the right of its direction
    let best = Infinity, side = 1;
    for (let i = 1; i < list.length; i++) {
      const [ax, az] = list[i - 1], [bx, bz] = list[i], dx = bx - ax, dz = bz - az, t = clamp(((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz), 0, 1), d = Math.hypot(x - ax - t * dx, z - az - t * dz);
      if (d < best - 1e-6) { best = d; side = Math.sign(dx * (z - az) - dz * (x - ax)) || 1; }
    }
    return best * side;
  };
  const E = 130, N = -96;                                                          // the two quays

  // ------------------------------------------------------------------ land and water
  const coast = [[E, 126], [123, 135], [113, 150], [109, 168], [113, 186], [128, 199], [154, 206], [182, 204], [204, 196], [224, 196], [238, 210], [246, 232], [248, 262]];
  const sea = (x, z) => (z < 126 ? (x > E ? x - E : 0) : -near(x, z, coast));      // metres from the shore, > 0 in the water
  b.water(-256, -256, 256, N - 2, -21);
  b.water(E + 2, N - 2, 256, 126, -21);
  b.world.sculpt(100, 126, 256, 256, (x, z, h) => {
    const d = sea(x, z);
    return d > 0 ? -Math.min(12, 0.5 + 0.33 * d) : Math.min(1.2 * smooth(136, 160, x), -d * 0.12 - 0.4);
  }, (x, z) => sea(x, z) > 1);
  b.land(E + 2, 40, 256, 126, (x, z, h) => h + (Math.max(-12, -0.5 - 0.33 * (x - E + (126 - z) * 0.5)) - h) * smooth(44, 118, z));
  // an islet in the far corner
  b.land(-256, -256, -170, -172, (x, z, h) => { const d = Math.hypot((x + 226) * 0.8, z + 224) + 2 * wave(x, z), top = 7 - 0.02 * d * d; return Math.max(h, d < 19 ? top : top - (d - 19) * 0.35); });
  // the headland
  b.land(130, 196, 256, 256, (x, z, h) => (h > -1 ? h + 12 * Math.exp(-(((x - 204) / 30) ** 2) - ((z - 236) / 17) ** 2) + 0.4 * wave(x, z) * smooth(0, 14, -sea(x, z)) : h));
  // hill in the railway loop, and rolling country behind it
  b.land(-190, 146, 20, 198, (x, z, h) => h + smooth(195, 184, z) * smooth(152, 166, z) * (8 * Math.exp(-(((x + 62) / 36) ** 2) - ((z - 175) / 15) ** 2) + 4 * Math.exp(-(((x + 138) / 26) ** 2) - ((z - 176) / 14) ** 2)));
  b.land(-256, 200, 140, 256, (x, z, h) => h + smooth(210, 244, z) * (4.5 + 2.6 * wave(x, z) + 7 * Math.exp(-(((x + 150) / 50) ** 2))) * smooth(135, 95, x));
  b.land(-256, 110, -236, 256, (x, z, h) => h + smooth(-242, -254, x) * smooth(110, 135, z) * 3);

  // ------------------------------------------------------------------ surfaces
  b.surface(-256, 74, 256, 256, 'meadow', (x, z) => wave(x + 40, z, 30) > 0.42);
  b.surface(-256, N - 2, E, 62, 'concrete');
  b.surface(94, 58, E, 126, 'concrete');
  b.surface(-256, 60, 94, 76, 'concrete', (x, z) => z < 73.5 + wave(x, z, 9));
  b.surface(-172, 72, 4, 112, 'concrete', (x, z) => z < 109 + 1.4 * wave(x, z, 8) && x > -169 + wave(x, z, 6) && x < 1 + wave(x, z, 6));
  b.surface(-222, -30, 72, 2, 'paving');
  b.surface(-222, 12, -92, 42, 'paving');
    b.surface(58, 72, 128, 128, 'paving', (x, z) => x > 98 || x > 63 + 2 * wave(x, z, 8) && z < 114 + 2 * wave(x, z, 8));
  b.surface(100, 126, 256, 256, 'sand', (x, z) => { const d = sea(x, z); return d > -6 - 2.4 * wave(x, z, 14) && x + z > 292; });
  b.surface(86, 126, 152, 200, 'paving', (x, z) => { const d = sea(x, z); return d > -24 - wave(x, z, 9) && d < 1 && z < 186 + wave(x, z, 7); });
  b.surface(206, 190, 256, 256, 'rock', (x, z) => sea(x, z) > -5 - 2 * wave(x, z, 9));
  b.surface(-256, -256, -170, -172, 'sand', (x, z) => b.height(x, z) < 1.2);
  // a footpath over the green
  const path = [[98, 150], [84, 154], [72, 150], [62, 158], [66, 172], [80, 183], [96, 182]];
  b.surface(56, 140, 100, 192, 'gravel', (x, z) => Math.abs(near(x, z, path)) < 1.7);

  // ------------------------------------------------------------------ roads and rails
  const quayRoad = b.line('street', b.bend([[-236, -80], [115.5, -80], [115.5, 50], [-236, 50]], 22, true), true);
  const back = b.line('street', b.bend([[-236, -38], [80, -38]], 0));
  const middle = b.line('road', b.bend([[-236, 7], [80, 7]], 0));
  const cross = b.line('street', b.bend([[80, -38], [80, 50]], 0));
  const lorry = b.line('road', b.bend([[-198, 68], [97, 68], [97, 122], [58, 130], [6, 136], [-60, 150], [-120, 138], [-172, 150], [-198, 124]], 17, true), true);
  const rail = b.line('rail', b.bend([[-240, 79.5], [56, 79.5], [56, 199.5], [-240, 199.5]], 59.5, true), true);
  const siding = b.line('rail', [[2, 199.5], [-14, 200.6], [-32, 205], [-48, 206.6], [-70, 207], [-110, 207], [-134, 206.6], [-150, 205], [-168, 200.6], [-184, 199.5]]);

  // ------------------------------------------------------------------ ships and quay cranes
  const box = b.moor('ship-container-neopanamax', -64, -124, 0, { paint: 'ship-blue' });
  for (const x of [-172, -104, -36, 40]) b.moor('sts', x, -77, 90, { paint: 'port-red' });
  b.moor('ship-container-feeder', 143, -14, 90, { paint: 'ship-red' });
  for (const z of [-36, 14]) b.moor('sts-panamax', 115, z, 0, { paint: 'port-white' });

  for (let x = -246; x < 126; x += 12) b.place('dock-crane-rail-wide', x, -77.2, 0);
  for (let x = -248; x < 126; x += 22) b.place('dock-bollard', x, -95.2, 90);
  for (let z = -86; z < 126; z += 20) if (Math.abs(z - 88) > 9) b.place('dock-bollard', E - 1.2, z, 0);
  for (const [x, z, h] of [[-90, -94.6, 90], [10, -94.6, 90], [E - 1.4, -50, 0], [E - 1.4, 64, 0], [E - 1.4, 104, 0]]) b.place('dock-life-ring', x, z, h);

  // ------------------------------------------------------------------ the yard
  const bay = 12.8;
  for (let i = 0; i < 22; i++) {
    const x = -212 + i * bay + Math.floor(i / 6) * 5;
    if (x > 66) break;
    if (![4, 13].includes(i)) b.place([8, 9, 10, 18, 19, 20].includes(i) ? 'cargo-block-20' : i % 6 === 2 || i % 6 === 3 ? 'cargo-block-high' : 'cargo-block-40', x, -12.9, i % 2 * 180);
  }
  for (const [k, x] of [-186.4, -109.4 + 12.8, -26, 34].entries()) b.place(k % 2 ? 'rtg-16' : 'rtg', x, -15, 0, { paint: 'port-yellow' });
  for (let i = 0; i < 9; i++) b.place(i === 2 || i === 6 ? 'cargo-block-high' : 'cargo-block-40', -212 + i * bay, 29.1, i % 2 * 180);
  for (const x of [-186.4, -135.2]) b.place('rtg', x, 27, 0, { paint: 'port-yellow' });
  b.place('reach-stacker', -70, 27, 0, { paint: 'port-red' });
  b.place('empty-handler', -42, 27, 180, { paint: 'port-green' });
  b.place('straddle', 20, 18, 0, { paint: 'port-blue' });
  b.place('straddle', 20, 34, 0, { paint: 'port-blue' });
  b.place('dock-reefer-rack', -16, 35, 0, { paint: 'port-white' });
  for (const x of [-82, -69]) b.place('cargo-stack-40', x, 39.4, 0);
  for (const [x, z] of [[61, 19.5], [61, 34.5]]) b.place(z > 30 ? 'cargo-block-40' : 'cargo-block-20', x, z, 0);
  b.grid('terminal-tractor', -8, -54.5, 90, 1, 0, 6, 5, { paint: 'port-yellow', parked: true });
  // barriers keep the stackers out of the gantries' blocks
  for (const [x0, x1, z] of [[-118, 38, -29.9], [-118, 38, 0], [-118, 68, 12.4], [-118, 68, 41.6]]) for (let x = x0 + 3.1; x < x1; x += 6.2) b.place('yard-barrier-concrete', x, z, 90);
  for (let z = 15.5; z < 42; z += 6.2) b.place('yard-barrier-concrete', -91, z, 0);
  for (let z = 15.5; z < 42; z += 6.2) b.place('yard-barrier-concrete', 69, z, 0);
  // awkward loads wait for their ship
  b.place('cargo-blade', -250, 4, 90, { paint: 'machine-yellow' });
  b.place('cargo-blade', -253.5, 4, 90, { paint: 'machine-yellow' });
  b.place('cargo-pipes-large', -251, -30, 90, { paint: 'machine-green' });
  b.place('cargo-pipes-large', -251, -44, 90, { paint: 'machine-blue' });
  b.place('cargo-transformer', 119, 65, 0, { paint: 'machine-green' });
  b.place('cargo-vessel', 108, 65.5, 0, { paint: 'plant-white' });
  b.place('cargo-crates', 126, 64.6, 90, { paint: 'machine-blue' });
  // rail gantries over the straight
  for (let i = 0; i < 11; i++) b.place(i % 4 === 1 ? 'cargo-block-high' : 'cargo-block-40', -154 + i * bay + Math.floor(i / 6) * 6, 93.1, i % 2 * 180);
  for (const x of [-128.4, -45.2]) b.place('rmg', x, 91, 0, { paint: 'port-blue' });

  // ------------------------------------------------------------------ trains
  const train = (cars, x, z, turn = 0) => { const way = turn ? -1 : 1; let at = x; for (const [id, front, back, options] of cars) { at -= way * front; b.place(id, at, z, turn, options); at -= way * (back + 0.1); } };
  const wagon = (id, paint) => [id, 7.7, 7.6, { paint }];
  train([['loco-diesel', 11.3, 11.2, { paint: 'rail-red' }], ...['wagon-container', 'wagon-container-2x20', 'wagon-container', 'wagon-container-tanks', 'wagon-container-empty', 'wagon-container', 'wagon-container-2x20', 'wagon-container'].map((w) => wagon(w, 'rail-grey'))], -8, 79.5);
  train([['loco-shunter', 7.1, 7.1, { paint: 'rail-orange' }], ...['wagon-flat', 'wagon-pipes', 'wagon-container'].map((w) => wagon(w, 'rail-blue'))], -118, 207, 180);

  // ------------------------------------------------------------------ traffic
  const crossings = [[-198, 79.5], [51, 131]], clear = (x, z) => crossings.every(([a, c]) => Math.hypot(x - a, z - c) > 17) && !(Math.abs(z - 68) < 8 && (Math.abs(x - 62) < 36 || Math.abs(x + 166) < 36));
  const go = (line, list, every, offset, from = 20) => list.forEach((o, i) => {              // spread over the line, both ways, not on a crossing or in a gate
    const [id, paint] = [].concat(o);
    for (let s = from + i * every; !b.along(line, id, 1e4, i % 2 ? -offset : offset, { from: s, turn: -90, where: clear, ...(paint && { paint }) }).length; s += 7);
  });
  go(quayRoad, [['terminal-40', 'port-white'], ['terminal-empty', 'port-yellow'], ['terminal-2x20', 'port-white'], ['terminal-20', 'port-yellow'], ['terminal-40', 'port-white'], ['terminal-empty', 'port-white'], ['terminal-40', 'port-yellow'], ['terminal-2x20', 'port-white'], ['ute-service', 'truck-yellow'], ['terminal-40', 'port-yellow'], ['terminal-empty', 'port-white'], ['terminal-tractor', 'port-yellow']], 74, 5.4, 44);
  go(back, [['terminal-40', 'port-white'], ['van', 'machine-white'], ['terminal-empty', 'port-yellow']], 100, 5.4, 60);
  go(middle, [['terminal-20', 'port-white'], ['pickup', 'machine-orange']], 130, 2, 60);
  go(lorry, [['semi-container', 'truck-blue'], ['semi-container-2x20', 'truck-orange'], ['car-hatch', 'truck-red'], ['semi-skeletal', 'truck-teal'], ['semi-reefer-container', 'truck-green'], ['bus-city', 'machine-red'], ['semi-container', 'truck-red'], ['car-estate', 'truck-white'], ['semi-tank-container', 'truck-yellow'], ['semi-container', 'truck-purple'], ['van-high', 'machine-blue'], ['semi-container-2x20', 'truck-white']], 55, 2, 34);

  // ------------------------------------------------------------------ gates and buildings
  b.place('terminal-gate-small', 62, 68, 0, { paint: 'building-blue' });
  b.place('terminal-gate-small', -166, 68, 180, { paint: 'building-blue' });
  b.place('terminal-office', 114, 98, 180, { paint: 'building-white' });
  b.place('dock-warehouse', 79, 98, 0, { paint: 'building-green' });
  b.place('truck-depot', 18, 115, -90, { paint: 'building-blue' });
  b.place('warehouse-small', -100, 116, -90, { paint: 'building-white' });
  b.place('workshop-crane', -46, 123, -90, { paint: 'building-yellow' });
  b.place('fuel-station', -146, 121, 0, { paint: 'building-red' });
  b.place('water-tower', -182, 114, 0, { paint: 'building-white' });
  b.line('fence', [[-250, 59.6], [-100, 59.6], [20, 59.6], [92, 59.6]]);

  // a street of houses, a car before some of the doors
  const paints = ['building-cream', 'building-blue', 'building-white', 'building-yellow', 'building-red', 'building-green'], cars = ['truck-red', 'truck-teal', 'truck-yellow'];
  for (let s = 330, n = 0; s < 700;) {
    const row = n % 4 === 2, room = row ? 14 : 8;                                  // half its width and a bit of garden
    const [home] = b.along(lorry, row ? 'house-terrace' : 'house', 1e4, -17.5, { from: s + room, level: true, paint: paints[n % 6], where: (x, z) => x > -52 && x < 34 && z > 142 });
    if (!home) { s += 2; continue; }
    if (n % 2) b.along(lorry, 'car-hatch', 1e4, -10, { from: s + room, turn: 90, paint: cars[n % 3], parked: true });
    s += 2 * room; n++;
  }
  // the wind blows over the hills
  for (const [x, z] of [[-222, 230], [-136, 236], [-46, 232]]) b.place('wind-turbine', x, z, -25, { paint: 'plant-white', level: 9 });

  // ------------------------------------------------------------------ ferry, village green, marina, lighthouse
  b.place('dock-linkspan', E + 13, 88, 0, { y: 0, paint: 'port-blue' });
  b.place('ferry', E + 28 + 34.7, 88, 0, { paint: 'ship-white' });
  b.place('dock-harbour-master', 107, 138, 0, { level: true, paint: 'building-white' });
  b.place('dock-fish-market', 97, 162, 0, { level: true, paint: 'building-cream' });
  b.place('dock-boathouses', 105, 190, 10, { level: true, paint: 'building-cream' });
  b.place('canteen', 70, 144, -90, { paint: 'building-yellow', level: true });
  b.place('dock-marina', 125, 168, 0, { y: 0, paint: 'port-blue' });
  b.place('dock-pontoon', 125, 145, 20, { y: 0 });
  for (let i = 0; i < 4; i++) b.place('dock-breakwater', 222, 192 - 12 * i, 90, { y: 0 });
  b.place('dock-breakwater-head', 222, 144, 90, { y: 0 });
  b.land(208, 122, 236, 150, (x, z, h) => Math.max(h, 0.9 - 0.9 * Math.max(0, Math.hypot(x - 222, z - 136) - 6)));
  b.surface(208, 122, 236, 150, 'rock');
  b.place('dock-lighthouse', 222, 136, 90, { y: 0.9, paint: 'building-white' });
  b.place('dock-lighthouse-small', -214, -218, 0, { level: 5 });

  // ------------------------------------------------------------------ afloat
  b.place('tug', -110, -190, 20, { paint: 'ship-red' });
  b.place('tug', 150, -190, 200, { paint: 'ship-green' });
  b.place('tug-small', 20, -200, 180, { paint: 'ship-blue' });
  b.place('launch', 60, -180, 0, { paint: 'machine-orange' });
  b.place('ferry', 190, -170, 100, { paint: 'ship-blue' });
  b.place('fishing-boat', 180, 130, 60, { paint: 'ship-blue' });
  b.place('fishing-boat', 200, 40, 90, { paint: 'ship-red' });
  b.place('yacht', 190, 160, 30, { paint: 'ship-white' });
  b.place('yacht', 205, 10, 90, { paint: 'ship-blue' });
  b.place('yacht', 100, -230, 90, { paint: 'ship-red' });
  b.place('launch', 170, 175, 90, { paint: 'ship-white' });
  for (const [x, z] of [[-60, -240], [60, -240], [160, -240]]) b.place('dock-buoy-port', x, z, 0);
  for (const [x, z] of [[244, -120], [244, -40], [244, 40]]) b.place('dock-buoy-starboard', x, z, 0);
  b.place('dock-buoy-north', -180, -240, 0);
  b.place('dock-buoy-special', 244, 112, 0);

  // ------------------------------------------------------------------ light
  for (const x of [-228, -170, -118, -60, 0, 52]) b.place('yard-flood-mast', x, 58.5, 90);
  for (const x of [-226, -160, -70, 5, 70]) b.place('yard-flood-mast', x, -29.4, 90);
  b.along(lorry, 'yard-street-light', 27, 5.6, { from: 12, both: true, where: (x, z) => !(z < 74 && (Math.abs(x - 62) < 16 || Math.abs(x + 166) < 16)) && Math.abs(near(x, z, [[-240, 79.5], [0, 79.5], [40, 100], [56, 139]])) > 5 });
  for (const [x, z, h] of [[108, 152, 180], [106, 174, 180], [84, 158, 90], [68, 168, 0], [126, 108, 180], [126, 74, 180], [90, 90, 180]]) b.place('yard-street-light', x, z, h);

  // plants keep off the ways
  const ways = [[lorry, 9.5], [rail, 6], [siding, 6]].map(([line, d]) => [line.points.map(([x, z]) => [x, z]).concat(line.closed ? [line.points[0]] : []), d]);
  const off = (where) => (x, z) => where(x, z) && ways.every(([chain, d]) => Math.abs(near(x, z, chain)) > d);

  // ------------------------------------------------------------------ the green
  b.water(66, 154, 92, 180, -5, (x, z) => Math.hypot((x - 77) / 1.15, z - 166) < 7.6 + wave(x, z, 7));
  b.land(60, 150, 96, 184, (x, z, h) => { const d = Math.hypot((x - 77) / 1.15, z - 166); return h < -1 || d > 13.5 ? h : Math.min(h, -1.7 + 0.32 * Math.max(0, d - 7.5)); });
  for (const [x, z] of [[72, 163], [79, 170], [82, 164]]) b.place('lily-pads', x, z, b.between(0, 360));
  for (let i = 0; i < 13; i++) { const a = i * 0.483 + 0.3 * b.random(); b.place(i % 3 ? 'reeds' : 'pond-rocks', 77 + Math.cos(a) * 10, 166 + Math.sin(a) * 8.6, b.between(0, 360)); }
  for (const [x, z, h, paint] of [[61, 176, 20, 'machine-red'], [58, 186, 50, 'machine-blue'], [70, 187, 10, 'machine-yellow'], [79, 189, 40, 'machine-red'], [89, 171.5, 70, 'machine-green'], [214, 236, 30, 'machine-red']]) b.place('yard-picnic-table', x, z, h, { paint });
  for (const [x, z, h] of [[77, 153.2, -90], [89, 160, 180], [64, 175, 20], [116, 152, 0], [115, 160, 0], [196, 226, 90]]) b.place('yard-bench', x, z, h);
  b.place('yard-coffee-van', 121, 122.4, 180, { paint: 'truck-teal' });
  b.place('yard-bus-shelter', 83, 132.6, 98, { paint: 'building-red' });
  for (const [i, paint] of ['machine-blue', 'machine-red', 'machine-green', 'machine-yellow'].entries()) b.place('yard-flag', 103, 82 + i * 9, 0, { paint });
  for (const [x, z] of [[101, 78], [101, 118], [126, 72], [127, 118], [112, 122.5], [116, 124]]) b.place('yard-planter-tree', x, z, 0);
  for (const [x, z, h] of [[106, 80.5, 90], [112, 80.5, 90], [118, 80.5, 90], [126.5, 98, 0], [126.5, 112, 0]]) b.place('yard-planter', x, z, h);
  b.place('yard-bike-rack', 108, 118.5, 90);
  b.place('yard-sign-board', 107, 74, -30);
  b.place('yard-bins', 82.5, 148, 0);
  b.place('dock-fishing-gear', 106.5, 172, 20, { paint: 'port-blue' });
  b.place('dock-fishing-gear', 106.5, 148.5, 100, { paint: 'port-red' });
  b.place('yard-pallets', 113.4, 184, 90);
  b.place('yard-windsock', 232, 200, 0);
  b.along(lorry, 'hedge', 4, 7.2, { from: 420, to: 500, turn: 90, where: (x, z) => z > 125 && x < 40 && x > -30 });
  b.scatter(['tree-blossom', 'tree-blossom', 'tree-broadleaf-small', 'tree-oak'], 56, 144, 102, 204, 17, 8, off((x, z) => Math.hypot(x - 77, z - 166) > 13 && Math.abs(near(x, z, path)) > 4 && x + z < 296 && Math.hypot(x - 86, z - 147) > 9 && Math.hypot(x - 89, z - 172) > 6 && Math.hypot(x, z - 139.5) > 61));
  b.scatter(['flowers', 'bush-flowering'], 54, 144, 104, 206, 14, 4, off((x, z) => Math.hypot(x - 77, z - 166) > 12 && Math.abs(near(x, z, path)) > 3));

  // ------------------------------------------------------------------ people
  const folk = (list) => { for (const [id, x, z, h, paint] of list) b.place('yard-' + id, x, z, h, { ...(paint && { paint }) }); };
  folk([['worker-walking', 70, 152, 0], ['worker-walking', 92, 178, 90], ['worker-walking', 112, 162, 90], ['worker-walking', 110, 112, 0], ['worker-walking', 122, 116, 0], ['worker-walking', 64, 184, 0], ['worker-walking', 190, 215, 0], ['worker-walking', 128, 191, 0],
    ['worker-waving', E - 2.4, 101, 0], ['worker-standing', E - 2.8, 102.4, 20], ['dog', 121, 156, 10], ['worker-standing', 121.4, 118.4, -90], ['worker-walking', 86, 148, 0], ['worker-sitting', 73.6, 152.4, -80], ['worker-pointing', 118.5, 141, -20], ['worker-clipboard', 119.8, 142.6, 120],
    ['worker-radio', 74.5, 60, 200], ['worker-clipboard', E - 4, 58, 40], ['worker-standing', E - 5.4, 57, -50], ['worker-walking', -20, 112, 0], ['worker-barrow', -58, 112, 0], ['worker-clipboard', 4, 129.4, 60], ['worker-walking', -120, 152, 0], ['worker-radio', -2.4, -94.4, 120], ['worker-pointing', -4, -94, 60]]);
  b.place('yard-dog', 63, 154, 30);

  // ------------------------------------------------------------------ trees
  const slope = (x, z) => x > -186 && x < 24 && z > 160 && z < 192;
  b.scatter(['tree-oak', 'tree-broadleaf', 'tree-broadleaf', 'tree-birch'], -130, 160, -8, 193, 46, 7.5, off((x, z) => slope(x, z) && Math.hypot((x + 62) / 40, (z - 178) / 14) < 1.05 && wave(x, z, 18) > -0.75));
  b.scatter(['tree-spruce', 'tree-pine', 'tree-broadleaf'], -178, 160, -112, 193, 20, 7, off((x, z) => slope(x, z) && wave(x, z, 16) > 0));
  b.scatter(['tree-pine', 'tree-spruce', 'tree-spruce', 'tree-broadleaf'], -252, 208, 60, 254, 190, 5.5, off((x, z) => wave(x, z, 30) > -0.35 && !(x > -190 && x < 10 && z < 213)));
  b.scatter(['tree-broadleaf', 'tree-birch', 'tree-oak'], 0, 212, 130, 252, 26, 8, off((x, z) => wave(x + 11, z, 24) > 0.1));
  b.scatter(['tree-pine', 'tree-pine', 'tree-birch'], 168, 214, 236, 250, 44, 5.5, off((x, z) => sea(x, z) < -9 && Math.hypot(x - 214, z - 236) > 7));
  b.scatter(['tree-spruce', 'tree-birch', 'tree-pine'], -246, -246, -200, -200, 12, 5.5, off((x, z) => b.height(x, z) > 2.5 && Math.hypot(x + 214, z + 218) > 7));
  b.scatter(['bush', 'bush-flowering', 'bush'], -180, 112, 60, 250, 46, 6, off((x, z) => wave(x + 5, z, 12) > 0.45));
  b.scatter(['tree-poplar', 'tree-birch'], -236, 84, -204, 200, 10, 8, off((x, z) => Math.abs(near(x, z, [[-180, 79.5], [-222, 97], [-239, 139], [-222, 182], [-180, 199.5]])) > 6));
  b.scatter(['tree-broadleaf', 'tree-birch', 'tree-broadleaf-small'], -180, 126, 40, 160, 22, 9, off((x, z) => wave(x, z, 14) > -0.2));
  b.scatter(['rock-cluster', 'boulder-large', 'boulder'], 206, 192, 252, 254, 16, 4, off((x, z) => sea(x, z) > -7));
  b.scatter(['boulder', 'rock-cluster', 'grass-tufts'], 110, 186, 210, 212, 14, 6, off((x, z) => sea(x, z) > -14 && sea(x, z) < -7));
}
