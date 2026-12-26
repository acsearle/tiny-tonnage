export const name = 'Bulk terminal';
export const about = 'Trains bring coal and ore, slow giants stack it and scoop it up again, and a long blue ship waits for all of it';
export const order = 3;
export const view = { x: -30, z: 30, mpp: 0.26, azimuth: 0.75 * Math.PI, pitch: 0.48, hour: 6.7 };

// Map.  North (-z): the balloon loop of the railway round a wooded hill and a palm grove, a village on the hill in the north-east corner, the unloading shed at its south-west.
// Middle: three rows of stockpiles (z 12, -42, -96) with two runs of stackers and reclaimers between them (z -15, -69), a ring road round it.
// Belts run west to east: shed -> towers at x -186 -> yard -> towers at x 20 -> over the basin -> ship loader on the jetty (z 100..134).
// East: a second ship at the quay (z 64) with grabs, salt, workshops, offices; the beach and the lighthouse in the south-east corner.
export function build(b) {
  const smooth = (a, c, v) => { const t = Math.min(1, Math.max(0, (v - a) / (c - a))); return t * t * (3 - 2 * t); };
  const lerp = (a, c, t) => a + (c - a) * t;
  const noise = (x, z) => Math.sin(x * 0.043 + 1.3) * Math.cos(z * 0.051 - 0.4) * 0.5 + Math.sin(x * 0.11 - z * 0.083) * 0.3 + Math.sin(x * 0.23 + z * 0.19 + 2) * 0.2;
  const bump = (x, z, cx, cz, rx, rz) => Math.max(0, 1 - ((x - cx) / rx) ** 2 - ((z - cz) / rz) ** 2);
  const inside = (x, z, x0, z0, x1, z1, ragged = 0) => x > x0 + noise(z * 3, x) * ragged && x < x1 + noise(z * 2.6 + 40, x) * ragged && z > z0 + noise(x * 3, z) * ragged && z < z1 + noise(x * 2.7 + 60, z) * ragged;

  // ---------------------------------------------------------------- land and sea
  const QUAY = 64, EAST = 222;
  const shoreX = (z) => {                              // the beach
    const P = [[64, 226], [84, 222], [110, 206], [140, 182], [170, 160], [200, 146], [228, 140], [256, 146]];
    let i = 0;
    while (i < P.length - 2 && P[i + 1][0] < z) i++;
    return lerp(P[i][1], P[i + 1][1], smooth(0, 1, (z - P[i][0]) / (P[i + 1][0] - P[i][0]))) + Math.sin(z * 0.09) * 2;
  };
  const jetty = (x, z) => x >= -238 && x <= 52 && z >= 100 && z <= 134;
  const sea = (x, z) => z > QUAY && !jetty(x, z) && (x < EAST ? true : z > QUAY + 1 && x < shoreX(z));
  b.land(-256, -256, 256, 256, (x, z) => {
    if (jetty(x, z)) return 0;
    if (z > QUAY && x < shoreX(z) + 60) {
      const d = x - shoreX(z);
      if (d < -34 || x < EAST - 6 && z < QUAY + 34 && d < -2) return -12;
      const beach = d < 0 ? -2 + d * 0.3 : -2 + d * 0.13 + smooth(16, 44, d) * 1.4 * (1 + noise(x * 2, z * 2));
      const head = 7.5 * bump(x, z, 172, 236, 34, 30) ** 0.7;                      // the headland with the lighthouse
      return Math.max(beach, head > 0.1 ? head - 1 : -99) ;
    }
    let y = 0.2;
    if (z > QUAY) y = -2 + 60 * 0.13 + 1.4 * (1 + noise(x * 2, z * 2));
    if (z > 40 && x > EAST + 4) y = Math.max(y, lerp(0.2, 4.6, smooth(40, 80, z) * smooth(EAST + 4, EAST + 26, x)));
    y += 1.3 * smooth(-118, -136, z);                                              // the railway lies a little higher
    y += 17 * bump(x, z, -98, -190, 100, 45) ** 1.25 * (1 + 0.22 * noise(x, z));   // wooded hill inside the loop
    y += 5 * bump(x, z, 62, -216, 30, 16);
    const far = Math.hypot((x - 238) / 1.05, (z + 226) / 1);                        // the hill in the north-east corner
    y += 33 * smooth(62, 4, far) * (1 + 0.12 * noise(x * 1.4, z * 1.4));
    y += 5 * smooth(-243, -254, x) * smooth(60, 20, z) * (1 + noise(x, z));         // banks along the edges
    y += 3.5 * smooth(-246, -255, z) * (1 + noise(x * 1.5, z));
    y += 4 * smooth(246, 255, x) * smooth(-10, -50, z) * (1 + noise(x, z * 1.5));
    return y;
  });
  b.water(-256, QUAY, 256, 256, 99, (x, z) => sea(x, z) && b.world.height(x, z) < -2);
  b.water(-10, -215, 60, -165, 99, () => false);
  // a pond inside the loop
  const pond = (x, z) => 1 - Math.hypot((x - 22) / 26, (z + 190) / 15) + 0.16 * noise(x * 3, z * 3);
  b.land(-20, -220, 64, -160, (x, z, h) => (pond(x, z) > 0 ? lerp(h, -4.5, smooth(0, 0.35, pond(x, z))) : h));
  b.water(-20, -220, 64, -160, 99, (x, z) => pond(x, z) > 0.1);

  // stockpiles heaped up out of the land itself, so that bulldozers can work on top
  const heap = (x0, x1, cz, half, top, ramp) => b.land(x0 - 6, cz - half - 6, x1 + 6, cz + half + 6, (x, z, h) => {
    const r = half + noise(x * 2, z * 2) * 2.2, u = Math.max(0, x0 + half - x, x - x1 + half), rim = (r - Math.hypot(u, z - cz)) * 0.74;
    const slope = ramp < 0 ? (x - x0) * 0.25 + Math.max(0, Math.abs(z - cz) - 5) * -0.6 : (x1 - x) * 0.25 + Math.max(0, Math.abs(z - cz) - 5) * -0.6;
    const lane = (ramp < 0 ? x < x0 + 30 : x > x1 - 30) && Math.abs(z - cz) < 9 ? Math.max(0, slope) : 0;
    return h + Math.max(lane > 0 ? Math.min(lane, top) : 0, Math.min(Math.max(0, lane > 0 ? Math.min(rim, slope + 0.2) : rim), top * (1 + 0.05 * noise(x * 3, z * 3) + 0.12 * Math.abs(Math.sin(x * 0.2)) * smooth(-108, -96, x))));
  });
  heap(-182, -134, -42, 14, 3.6, -1);                                              // coal, the foot of the great pile

  // ---------------------------------------------------------------- ground
  b.surface(-256, -256, 256, 256, 'meadow', (x, z) => noise(x * 0.8 + 9, z * 0.8) > 0.4 && z < 60);
  b.surface(-256, 60, 256, 256, 'sand', (x, z) => x > shoreX(z) - 40 && x < shoreX(z) + 30 + 8 * noise(x * 2, z * 2) && bump(x, z, 172, 236, 27, 23) <= 0);
  b.surface(-256, 60, 256, 256, 'rock', (x, z) => bump(x, z, 172, 236, 36, 32) > 0 && b.world.height(x, z) < 2.6 && x < 178);
  b.surface(-176, -114, 34, 30, 'gravel', (x, z) => inside(x, z, -172, -112, 32, 30, 4));
  for (const [x0, x1, cz, kind] of [[-160, 4, 12, 'dirt'], [-66, 12, -96, 'dirt'], [-150, -62, -96, 'sand']]) b.surface(x0 - 8, cz - 22, x1 + 8, cz + 22, kind, (x, z) => inside(x, z, x0, cz - 17, x1, cz + 17, 4));
  b.surface(-184, -66, -62, -18, 'coal', (x, z) => inside(x, z, -176, -59, -62, -22, 2.2));
  for (const cz of [-15, -69]) b.surface(-148, cz - 6, 14, cz + 6, 'concrete');       // the tracks of the giants
  b.surface(-238, 46, EAST, 64, 'concrete');                                         // quay
  b.surface(-238, 100, 52, 134, 'concrete');
  b.surface(52, -40, 146, 20, 'asphalt', (x, z) => Math.hypot(Math.max(0, Math.abs(x - 99) - 37), Math.max(0, Math.abs(z + 11) - 21)) < 8);       // salt
  b.surface(48, -112, 150, -58, 'gravel', (x, z) => inside(x, z, 50, -110, 146, -58, 3));       // workshops
  b.surface(154, -42, 226, 18, 'paving', (x, z) => inside(x, z, 158, -2, 224, 20));
  b.surface(160, -44, 206, -4, 'asphalt', (x, z) => x < 196 || z < -30);
  for (const [x0, z0, x1, z1] of [[158, -118, 178, -92], [190, -118, 218, -98], [160, -86, 196, -52], [110, -66, 144, -52]]) b.surface(x0, z0, x1, z1, 'asphalt');
  b.surface(-200, -240, 0, -140, 'rock', (x, z) => bump(x, z, -100, -191, 96, 40) > 0.3 && noise(x * 2.2, z * 2.2 + 30) > 0.52);
  b.surface(-206, -166, -166, -124, 'gravel', (x, z) => inside(x, z, -188, -160, -132, -124, 4));

  // ---------------------------------------------------------------- roads and rails
  const ring = b.line('road', [[40, 36], [-214, 36], [-230, 22], [-230, -58], [-214, -80], [-176, -102], [-140, -118], [-110, -120], [40, -120], [120, -120], [218, -120], [236, -104], [236, -50], [236, 16], [222, 30], [80, 30], [58, 34]], true);
  const middle = b.line('road', [[40, 36], [40, -120]]);
  const cross = b.line('road', [[40, -50], [236, -50]]);
  const pier = b.line('road', [[40, 36], [40, 106], [40, 116], [31, 126], [20, 127], [-20, 127], [-80, 127], [-140, 127], [-190, 127], [-206, 126], [-218, 119]]);
  const arc = (cx, cz, r, from, to, n) => Array.from({ length: n + 1 }, (_, i) => { const a = from + (to - from) * i / n; return [cx + r * Math.cos(a), cz + r * Math.sin(a)]; });
  const straight = (x0, x1, z, n) => Array.from({ length: n }, (_, i) => [lerp(x0, x1, (i + 1) / (n + 1)), z]);
  const P = Math.PI;
  const loop = b.line('rail', [...arc(-182, -190, 48, P / 2, P * 1.5, 32), ...straight(-182, 100, -238, 5), ...arc(100, -190, 48, -P / 2, P / 2, 32), ...straight(100, -182, -142, 5)], true);
  const hillRoad = b.line('road', [[172, -120], [170, -142], [174, -164], [184, -182], [192, -192]]);

  // ---------------------------------------------------------------- belts, then the towers they lead to
  b.place('dock-train-unloader', -156, -142, 180, { paint: 'building-blue' });
  b.line('conveyor', [[-160, -130], [-172, -100], [-185, -71]]);
  b.line('conveyor', [[-186, -69], [-186, -17]]);
  b.line('conveyor', [[-186, -15], [-158, -15]], false, -20);
  b.line('conveyor', [[-186, -69], [-150, -69]], false, -20);
  for (const z of [-15, -69]) { b.line('conveyor', [[-56, z], [-2, z]], false, -20); b.line('conveyor', [[-1, z], [20, z]], false, -4); }
  b.line('conveyor', [[20, -69], [20, -17]]);
  b.line('conveyor', [[20, -15], [20, 112]]);
  b.line('conveyor', [[20, 112], [7, 112]], false, -20);
  for (const [x, z, h, paint] of [[-186, -69, 0, 'building-blue'], [-186, -15, 0, 'building-blue'], [20, -69, 180, 'building-white'], [20, -15, 180, 'building-white'], [22, 112, 90, 'building-red']]) b.place('mine-transfer-tower', x, z, h, { paint });

  // ---------------------------------------------------------------- the stockyard
  b.place('cargo-pile-ore-long', -118, 12, 0);
  b.place('cargo-pile-ore-long', -36, 12, 180);
  b.place('cargo-pile-gravel-long', -26, -42, 0);
  b.place('cargo-pile-coal-long', -103, -42, 0);
  b.place('cargo-pile-sand-long', -104, -96, 0);
  b.place('cargo-pile-ore-long', -28, -96, 180);
  for (let x = -142; x <= 8; x += 12) { b.place('dock-crane-rail-9', x, -15, 0); b.place(x < -50 ? 'dock-crane-rail-8' : 'dock-crane-rail-9', x, -69, 0); }
  b.place('stacker-reclaimer', -80, -15, 0, { paint: 'machine-yellow' });
  b.place('reclaimer', -16, -15, 180, { paint: 'machine-blue' });
  b.place('stacker', -86, -69, 0, { paint: 'machine-green' });
  b.place('reclaimer', -14, -69, 180, { paint: 'machine-white' });
  b.place('dozer-large', -152, -42, 0);
  b.place('dozer-medium', -158, -90, 0);
  b.place('dozer-small', 10, 4, 90, { paint: 'machine-orange' });
  b.place('loader-large', -160, -6, 0);

  // ---------------------------------------------------------------- the jetty and its ship
  for (let x = -198; x <= 6; x += 12) b.place('dock-crane-rail-12', x, 112, 0);
  b.place('ship-loader', -76, 112, 180, { paint: 'machine-orange' });
  b.place('ship-bulk-panamax', -87, 134 + 1.9 + 16.1, 0, { paint: 'ship-blue' });
  for (let x = -206; x <= 34; x += 20) b.place('dock-bollard', x, 132.9, 0);

  // ---------------------------------------------------------------- the quay and the second ship
  b.place('coaster-open', 104, 64 + 1.9 + 8, 180, { paint: 'ship-green' });
  b.place('barge-hopper', 186, 64 + 1.9 + 5.5, 0);
  for (const [x, paint] of [[84, 'port-red'], [142, 'port-yellow'], [190, 'port-red']]) b.place('dock-portal-crane-grab', x, 54, -90, { paint });
  b.place('mine-feed-hopper', 164, 43, 0);
  b.place('mine-feed-hopper', 104, 50, 0);
  b.place('mine-feed-hopper', 206, 50, 0);
  b.line('conveyor', [[172, 43], [108, 43]]);
  b.place('cargo-pile-sand-14', 84, -8, 0);
  b.line('conveyor', [[106, 43], [86, -8]]);
  b.place('mine-transfer-tower', 106, 43, 90, { paint: 'building-yellow' });
  // general cargo behind the jetty
  b.place('coaster-open', -150, 64 + 1.9 + 8, 0, { paint: 'ship-red' });
  b.place('dock-portal-crane', -138, 54, -90, { paint: 'port-green' });
  for (const [cat, x, z, h, paint] of [['cargo-coil', -168, 52, 0], ['cargo-coil', -168, 55, 0], ['cargo-coil', -165, 52, 0], ['cargo-coil', -165, 55, 0], ['cargo-pipes-large', -182, 53, 0, 'machine-blue'], ['cargo-beams', -112, 50, 0], ['cargo-beams', -112, 54, 0],
    ['cargo-big-bags', -98, 50, 0], ['cargo-big-bags', -98, 53, 0], ['cargo-crates', -90, 51, 90], ['yard-cable-drums', -80, 50, 0], ['yard-cable-drums', -80, 53, 0], ['yard-generator', -200, 50, 90], ['crib-room', -210, 52, 0], ['yard-tyres', -226, 53, 0]]) b.place(cat, x, z, h, paint ? { paint } : {});
  b.place('telehandler', -92, 58, 180);
  for (const [cat, x, z, h, paint] of [['cargo-coil', -162, 52, 0], ['cargo-coil', -162, 55, 0], ['cargo-pipes-large', -66, 51, 0, 'machine-orange'], ['cargo-pipes-large', -66, 56, 0, 'machine-green'], ['cargo-lumber', -48, 51, 0], ['cargo-lumber', -48, 55, 0], ['cargo-lumber', -34, 51, 0], ['cargo-lumber', -34, 55, 0], ['cargo-vessel', -14, 52, 0, 'plant-white']]) b.place(cat, x, z, h, paint ? { paint } : {});
  b.place('dock-harbour-master', 12, 53, 0, { paint: 'building-white' });

  // ---------------------------------------------------------------- the railway
  const ore = ['rail-red', 'red', 'rail-red', 'rail-orange'];
  b.train(loop, 560, [['loco-diesel', { paint: 'rail-orange' }], ['loco-diesel', { paint: 'rail-orange' }], ...Array.from({ length: 22 }, () => ['wagon-ore'])]);
  b.train(loop, 180, [['loco-diesel', { paint: 'rail-blue' }], ...Array.from({ length: 8 }, () => ['wagon-hopper'])]);

  // ---------------------------------------------------------------- east: salt, workshops, offices
  b.place('loader-large', 62, 14, 0, { paint: 'machine-orange' });
  b.place('loader-medium', 128, 14, 180, { paint: 'machine-blue' });
  b.place('cargo-pile-salt-14', 124, -14, 90);
  b.place('cargo-pile-salt-8', 82, -84, 0);
  b.place('cargo-pile-coal-8', 62, -98, 40);
  b.place('cargo-pile-ore-4', 60, -74, 0);
  b.place('excavator-35t', 74, -68, 60, { paint: 'machine-orange' });
  b.place('dumper', 96, -66, 0, { paint: 'machine-white' });
  b.place('shed-closed', 126, -99, 0, { paint: 'building-blue' });
  b.place('workshop-crane', 128, -74, 0, { paint: 'building-cream' });
  b.place('fuel-canopy', 168, -106, 0, { paint: 'building-red' });
  b.place('truck-wash', 204, -106, 0, { paint: 'building-blue' });
  b.place('truck-depot', 178, -72, 90, { paint: 'building-grey' });
  b.place('water-tower', 212, -72, 0, { paint: 'building-white' });
  b.place('terminal-office', 172, 6, 90, { paint: 'building-cream' });
  b.place('headquarters', 206, 8, 90, { paint: 'building-white' });
  b.place('canteen', 214, -26, 180, { paint: 'building-yellow' });

  for (const [cat, x, z, h, paint] of [['yard-bus-shelter', 190, -43.2, -90], ['yard-bike-rack', 162, -14, 90], ['yard-bike-rack', 162, -20, 90], ['yard-coffee-van', 198, -20, 180, 'machine-red'], ['yard-picnic-table', 203, -14, 0], ['yard-picnic-table', 208, -11, 40], ['yard-planter-tree', 176, -10, 0], ['yard-planter-tree', 184, -10, 0], ['yard-planter', 180, -10, 90], ['yard-planter-tree', 172, -24, 0], ['yard-planter-tree', 180, -24, 0], ['yard-planter-tree', 188, -24, 0], ['yard-bench', 184, -25, 90], ['yard-bins', 176, -24, 0],
    ['yard-billboard', 153, -43, -45, 'machine-blue'], ['yard-dish', 220, -44, 200], ['yard-drums', 150, -96, 0], ['yard-pallets', 150, -92, 0], ['yard-pallets', 150, -88, 0], ['yard-skip', 112, -58, 90], ['yard-gas-bottles', 142, -60, 0], ['yard-ibc', 198, -80, 0], ['yard-skip-timber', 200, -62, 90], ['cargo-container-40', 152, -72, 90], ['cargo-container-20', 156, -70, 90], ['yard-windsock', -232, 106, 0], ['control-cabin', -233.2, 117.5, 0], ['yard-tool-shed', -212, 104, 0], ['cargo-container-20', -205, 103, 0],
    ['yard-offices', -128, -133.5, 0], ['yard-generator', -178, -128, 0], ['yard-sign-board', 30, 28, 0], ['yard-sign-hazard', -196, 31, 90]]) b.place(cat, x, z, h, { ...(paint && { paint }), level: cat === 'yard-offices' });
  for (const [x, z] of [[156, -30], [156, -20], [216, -10], [222, -38], [204, -38], [210, -40], [150, 0], [152, 12], [228, 0], [150, -28]]) b.place('tree-palm', x, z, b.between(0, 360));
  for (let x = 158; x < 230; x += 11) if (Math.abs(x - 168) > 12 && Math.abs(x - 204) > 16) b.place('tree-palm', x, -113, 60);
  b.line('hedge', [[158, 21], [181, 21]]); b.line('hedge', [[186, 23], [222, 23]]);

  // ---------------------------------------------------------------- the beach
  const beach = b.line('road', [[236, 10], [243, 34], [243, 90], [236, 132], [216, 162], [206, 190], [204, 212]]);
  b.place('dock-lighthouse', 172, 236, 180, { level: true });
  b.place('dock-marina', shoreX(152) - 14, 152, 180, { y: 0, paint: 'port-red' });
  b.place('dock-boathouses', 226, 106, 180, { paint: 'building-cream', level: true });
  for (const [x, z, h, paint] of [[134, 168, 30, 'ship-red'], [118, 150, 80, 'ship-blue']]) b.place('yacht-furled', x, z, h, { paint });
  const sandy = (x, z) => x > shoreX(z) + 12 && x < shoreX(z) + 34;
  b.scatter('tree-palm', 150, 70, 250, 226, 22, 6, sandy);
  b.scatter(['tree-palm', 'tree-palm', 'tree-broadleaf', 'tree-oak'], 190, 70, 254, 254, 20, 8, (x, z) => x > shoreX(z) + 46);
  b.scatter(['bush', 'bush-flowering', 'grass-tufts'], 150, 70, 254, 254, 16, 4, (x, z) => x > shoreX(z) + 14);
  for (const [cat, x, z, h] of [['yard-coffee-van', 196, 178, 160], ['yard-picnic-table', 190, 172, 20], ['yard-picnic-table', 185, 178, 70], ['yard-picnic-table', 189, 184, 0], ['yard-bench', 178, 168, 160], ['yard-picnic-table', 200, 150, 30], ['yard-picnic-table', 206, 140, 0], ['yard-picnic-table', 177, 186, 60], ['yard-dog', 181, 170, 200], ['yard-worker-sitting', 190, 170.6, 90], ['yard-worker-standing', 194.6, 176.4, 0], ['yard-worker-waving', 169, 172, 160], ['yard-bench', 181, 162, 150], ['yard-bins', 195, 185, 90], ['yard-bike-rack', 196, 170, 60], ['dock-life-ring', 172, 176, 150]]) b.place(cat, x, z, h, { level: { 'yard-coffee-van': 4, 'yard-bins': 2, 'yard-picnic-table': 2, 'yard-bike-rack': 2 }[cat] });
  for (const [x, z] of [[184, 170], [170, 188], [205, 120], [200, 132], [178, 174]]) b.place('yard-worker-walking', x, z, b.between(0, 360));

  // ---------------------------------------------------------------- the sea
  for (const [x, z] of [[-226, 188], [-140, 184], [-50, 184], [40, 186]]) b.place('dock-buoy-port', x, z);
  for (const [x, z] of [[-150, 236], [-60, 234], [30, 232], [96, 214]]) b.place('dock-buoy-starboard', x, z);
  b.place('dock-light-red', -233, 130); b.place('dock-light-green', 48, 131);
  b.place('tug', -10, 200, 20, { paint: 'ship-red' });
  b.place('tug', 84, 128, 120, { paint: 'ship-black' });
  b.place('tug-small', -60, 82, 0, { paint: 'ship-green' });
  b.place('fishing-boat', 80, 180, 200);
  b.place('launch', 110, 118, 45, { paint: 'machine-orange' });
  b.place('yacht', 60, 236, 140);
  b.place('yacht', -100, 210, 10, { paint: 'ship-red' });

  // ---------------------------------------------------------------- the village on the hill, the palm grove inside the loop
  for (const [s, side, paint] of [[24, 1, 'building-yellow'], [40, -1, 'building-blue'], [39, 1, 'building-white'], [56, -1, 'building-red'], [54, 1, 'building-green'], [70, 1, 'building-blue']]) b.along(hillRoad, 'house', 1e4, 16 * side, { from: s, paint, level: true });
  for (let i = 0; i < 8; i++) for (let j = 0; j < 8; j++) b.place('tree-palm', 66 + i * 9 + (j % 2) * 4.5, -224 + j * 9.4, b.between(0, 360));

  // ---------------------------------------------------------------- woods, pond
  const clear = (x, z) => { const q = game.network.nearest(x, z, 'road', 9) ?? game.network.nearest(x, z, 'rail', 7); return !q; };
  b.scatter(['tree-palm', 'tree-palm', 'tree-broadleaf', 'tree-broadleaf', 'tree-oak'], -196, -230, -4, -152, 90, 5.5, (x, z) => bump(x, z, -100, -191, 94, 38) > 0.1 && noise(x * 1.7, z * 1.7) > -0.3 && clear(x, z));
  b.scatter(['tree-palm', 'tree-palm', 'tree-broadleaf', 'tree-oak', 'bush-flowering'], 154, -252, 254, -130, 60, 6, (x, z) => noise(x * 1.6, z * 1.6) > -0.25 && clear(x, z));
  b.scatter(['tree-palm', 'tree-palm', 'tree-broadleaf', 'tree-broadleaf-small'], -254, -254, -238, 54, 20, 8, clear);
  b.scatter(['tree-palm', 'tree-palm', 'tree-broadleaf'], -230, -254, 130, -246, 16, 9, clear);
  b.scatter(['tree-palm', 'tree-palm', 'bush', 'bush-flowering'], -224, -62, -194, 26, 22, 5, clear);
  b.scatter('reeds', -8, -210, 52, -170, 16, 2.5, (x, z) => Math.abs(pond(x, z) - 0.06) < 0.09);
  for (const [x, z] of [[14, -188], [26, -194], [32, -187]]) b.place('lily-pads', x, z);
  for (const [x, z, h] of [[-60, -172, 20], [-128, -166, 200], [226, -190, 60], [-30, -196, 100]]) b.place('rock-outcrop', x, z, h);
  b.place('yard-picnic-table', 52, -182, 0); b.place('yard-bench', 48, -194, 180);

  // ---------------------------------------------------------------- traffic
  const go = (line, s, cat, back, options = {}) => { const p = game.network.tracks.get(line.id).at(s), side = 2; const h = p.h + (back ? Math.PI : 0); b.place(cat, p.x - Math.sin(h) * side, p.z - Math.cos(h) * side, h * 180 / Math.PI, options); };
  go(ring, 60, 'semi-tipper', 0, { paint: 'truck-red' }); go(ring, 250, 'truck-dump-8x4', 1); go(ring, 420, 'pickup', 0, { paint: 'truck-white' }); go(ring, 520, 'semi-tipper', 1, { paint: 'truck-blue' });
  go(ring, 640, 'truck-tanker', 0); go(ring, 760, 'bus-city', 1); go(ring, 860, 'road-train-tipper', 0, { paint: 'truck-orange' }); go(ring, 1000, 'car-hatch', 1);
  go(cross, 60, 'truck-dump', 0); go(cross, 130, 'car-estate', 1); go(middle, 50, 'sweeper', 0); go(ring, 700, 'truck-water', 0, { paint: 'truck-teal' }); go(middle, 110, 'semi-tipper', 1, { paint: 'truck-green' }); go(pier, 170, 'ute-service', 0); go(pier, 60, 'van', 1);
  go(beach, 60, 'car-hatch', 0, { paint: 'truck-yellow' }); go(beach, 160, 'bus-coach', 1); go(hillRoad, 60, 'car-hatch', 0, { paint: 'truck-teal' }); go(hillRoad, 20, 'pickup-single', 1);
  for (const [x, z, paint] of [[179, -13, 'truck-red'], [182.2, -13, 'truck-white'], [185.4, -13, 'truck-yellow'], [191.8, -13, 'truck-teal'], [174, -20, 'truck-blue'], [177.2, -20, 'truck-orange'], [186, -20, 'truck-white'], [189.2, -20, 'truck-red']]) b.place('car-hatch', x, z, 90, { paint, parked: true });

  // ---------------------------------------------------------------- people
  const crew = (x, z, ...cats) => cats.forEach((c, i) => { const a = i / cats.length * 6.28; b.place(c, x + 1.3 * Math.cos(a), z + 1.3 * Math.sin(a), 180 - a * 180 / Math.PI + 0 * i); });
  crew(-50, 104, 'yard-worker-clipboard', 'yard-worker-radio', 'yard-worker-standing');
  crew(104, 56, 'yard-worker-pointing', 'yard-worker-radio');
  crew(-120, 60, 'yard-worker-standing', 'yard-worker-clipboard');
  crew(-176, 26, 'yard-surveyor', 'yard-worker-standing');
  for (const [x, z] of [[-60, 122], [-190, 104], [30, 104], [70, 60], [146, 58], [-190, 56], [-60, 50], [190, -10], [170, -12], [200, -24], [118, -86], [150, -80], [54, -46]]) b.place('yard-worker-walking', x, z, b.between(0, 360));

  // ---------------------------------------------------------------- lights
  b.along(ring, 'yard-street-light', 56, 5.6);
  b.along(cross, 'yard-street-light', 56, 5.6, { from: 18, to: 180 });
  b.along(beach, 'yard-street-light', 40, 5.6, { from: 20, to: 230 });
  b.along(middle, 'yard-street-light', 56, -5.6, { from: 18, to: 150 });
  for (const x of [171, 189]) b.place('yard-street-light-double', x, -33, 0);
  for (let x = -214; x < 40; x += 44) b.place('yard-flood-mast', x, 102, -90);
  for (const [x, z, h] of [[-190, 47.5, -90], [-156, 47.5, -90], [-60, 47.5, -90], [-20, 47.5, -90], [66, 47.5, -90], [146, 47.5, -90], [192, 47.5, -90], [-150, 30, 90], [-78, 30, 90], [-2, 30, 90], [-66, -113.5, -90], [10, -113, -90], [-172, -42, 0], [142, -40, 180], [54, 20, 0], [146, -60, 180]]) b.place('yard-flood-mast', x, z, h);
}
