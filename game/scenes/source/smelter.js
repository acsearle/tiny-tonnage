// A steelworks, west to east (x) and north to south (z):
//
//   hills with wind turbines | power station: cooling towers, boiler house, turbine hall  | stockyard for ore and coal | quay
//                            | melt shop, blast furnace                                   | gas and by-products        | river
//                            | rolling mills and billet yard inside the works railway     |                            |
//                            | scrap yard, rotary kiln, workshops, water treatment        |                            |
//   fields and a farm        | the main line, the boulevard, head office and the park with its pond                    | beach
//
// Ore and coal come over the quay into the stockyard, by belt to the furnace, as iron to the melt shop, as billets to the mills, and
// leave by train.
export const name = 'Steelworks and power';
export const about = 'Dusk at a gleaming works by the river: lights come on, steam turns pink, and the trains keep rolling'
export const order = 4;
export const view = { x: 20, z: -82, mpp: 0.31, azimuth: 0.72, pitch: 0.37, hour: 17.9 };

export function build(b) {
  const { PI, hypot, min, max, sin, cos, sqrt } = Math, rad = PI / 180;
  const smooth = (a, c, v) => { const t = min(1, max(0, (v - a) / (c - a))); return t * t * (3 - 2 * t); };
  const wobble = (x, z) => sin(x * 0.043 + z * 0.021) + sin(z * 0.057 - x * 0.017) + 0.6 * sin(x * 0.11 + 1.3) * sin(z * 0.13);      // about -2.6 .. 2.6
  /** Points of a polyline with round corners. */
  const round = (pts, r, closed = true) => {
    const out = [], n = pts.length;
    pts.forEach((p, i) => {
      if (!closed && (i === 0 || i === n - 1)) { out.push(p); return; }
      const a = pts[(i + n - 1) % n], c = pts[(i + 1) % n], la = hypot(a[0] - p[0], a[1] - p[1]), lc = hypot(c[0] - p[0], c[1] - p[1]), k = min(r, la * 0.45, lc * 0.45);
      const s = [p[0] + (a[0] - p[0]) * k / la, p[1] + (a[1] - p[1]) * k / la], e = [p[0] + (c[0] - p[0]) * k / lc, p[1] + (c[1] - p[1]) * k / lc];
      if (la > 3 * r) out.push([s[0] + (a[0] - p[0]) * r * 0.5 / la, s[1] + (a[1] - p[1]) * r * 0.5 / la]);
      for (const t of [0, 0.25, 0.5, 0.75, 1]) out.push([0, 1].map((q) => (1 - t) ** 2 * s[q] + 2 * t * (1 - t) * p[q] + t * t * e[q]));
      if (lc > 3 * r) out.push([e[0] + (c[0] - p[0]) * r * 0.5 / lc, e[1] + (c[1] - p[1]) * r * 0.5 / lc]);
    });
    return out;
  };
  const P = b.place.bind(b), put = (cat, list, options) => list.forEach(([x, z, h = 0, paint]) => P(cat, x, z, h, { ...options, ...(paint && { paint }) }));
  /** Something every so often along a straight line, turned to face `h`. */
  const row = (cat, x0, z0, x1, z1, gap, h, options, skip = () => false) => {
    const l = hypot(x1 - x0, z1 - z0), n = Math.round(l / gap);
    for (let i = 0; i <= n; i++) { const x = x0 + (x1 - x0) * i / n, z = z0 + (z1 - z0) * i / n; if (!skip(x, z)) P(cat, x, z, h, options); }
  };

  // ---------------------------------------------------------------- land
  b.land(-256, -256, 256, 256, (x, z) => {
    const west = smooth(-218, -266, x + 1.5 * wobble(x, z)) * (20 + 5 * sin(z * 0.026 + 2.2) + wobble(x, z)) * smooth(190, 105, z);
    const back = smooth(-236, -256, z) * smooth(-120, -230, x) * 6;
    const hq = 1.6 * smooth(34, 18, hypot(x - 4, (z - 190) * 0.8));                                         // the head office stands on a low rise
    const knoll = 6 * smooth(34, 4, hypot((x - 226) * 1.1, z - 222)) + 9 * smooth(62, 6, hypot(x + 236, z - 246));
    return max(0, west) + back + hq + knoll;
  });
  // the river, with a quay in the north and a beach in the south
  const shore = (z) => 206 + max(0, z - 74) * 0.42 + (z > 74 ? 3 * sin(z * 0.08) * smooth(74, 100, z) : 0);
  b.water(206, -256, 256, 74, -13);
  b.land(195, 74, 256, 180, (x, z, h) => { const d = x - shore(z), k = smooth(74, 135, z); return d > -14 ? min(h, max(-13 + 8 * k, 0.8 - (d + 14) * (0.2 + 0.7 * (1 - k) * smooth(0, 8, d)))) : h; });
  b.water(195, 74, 256, 180, -3.2, (x, z) => x - shore(z) > 6);
  // the pond in the park
  const pond = (x, z) => hypot((x - 112) / 34, (z - 188) / 19) + 0.05 * sin(5 * Math.atan2(z - 188, x - 112)) + 0.05 * sin(3 * Math.atan2(z - 188, x - 112) + 1);
  b.land(60, 150, 165, 226, (x, z, h) => min(h, max(-4, (pond(x, z) - 1.12) * 14)));
  b.water(60, 150, 165, 226, -4, (x, z) => pond(x, z) < 0.86);

  // ---------------------------------------------------------------- surfaces
  const soft = (x0, z0, x1, z1, kind, edge = 3) => b.surface(x0 - 6, z0 - 6, x1 + 6, z1 + 6, kind, (x, z) => min(x - x0, x1 - x, z - z0, z1 - z) > edge * 0.6 * wobble(x * 2.3, z * 2.3) - 1);
  b.surface(-256, -256, 256, 256, 'meadow', (x, z) => (x < -200 && wobble(x, z) > 0.5) || (z > 150 && x < -76 && wobble(x + 40, z) > 0.9));
  soft(-172, -236, 60, -170, 'gravel');
  soft(-140, -122, -54, -64, 'concrete', 1); soft(-30, -132, 62, -62, 'concrete', 1);
  b.surface(-142, -30, 34, 32, 'concrete');
  soft(-168, 64, -56, 108, 'dirt');
  soft(-32, 66, 60, 108, 'gravel');
  soft(79, -106, 146, 44, 'gravel');
  soft(76, -238, 158, -126, 'dirt');
  soft(80, 64, 146, 106, 'asphalt', 1);
  b.surface(171, -256, 206, 74, 'concrete');
  b.surface(184, 60, 256, 180, 'sand', (x, z) => x - shore(z) > -18 + 3 * wobble(x * 2, z * 2) && z > 74);
  b.surface(-18, 164, 34, 216, 'paving'); b.surface(34, 186, 46, 194, 'paving');

  // ---------------------------------------------------------------- railways: the works circle, and the main line round everything
  b.line('rail', [[-165, -50], [54, -50], [54, 40], [-165, 40]], true);
  b.line('rail', [[-195, -247], [166, -247], [166, 118], [-195, 118]], true);
  b.line('rail', [[-200, -252], [171, -252], [171, 123], [-200, 123]], true);

  // ---------------------------------------------------------------- roads
  b.line('road', round([[-180, -160], [70, -160], [70, 55], [-180, 55]], 18), true);
  b.line('street', round([[-62, 140], [200, 140], [200, 236], [-62, 236]], 26), true);
  b.line('road', [[-43, -160], [-43, 55]]);                                                                   // between melt shop and furnace
  b.line('road', [[-43, 55], [-43, 140]]);                                                                    // main gate
  b.line('road', [[70, 55], [70, 140]]);
  b.line('road', [[70, -118], [136, -118], [150, -115], [155, -100], [155, 38], [150, 51], [136, 55], [70, 55]]);        // round the gas works
  b.line('road', [[200, 158], [192, 120], [184, 92], [181, 70], [181, -204]]);             // quay
  b.line('fence', [[173.4, -192], [173.4, -60], [173.4, 60], [170.2, 90], [158.4, 110.4], [139, 122.4], [122, 126.6], [79, 126.6]]);     // between quay and railway
  // a country lane into the hills and down to the power station
  b.line('road', [[-62, 170], [-90, 165], [-120, 152], [-160, 146], [-196, 142], [-212, 126], [-215, 90], [-211, 50], [-213, 10], [-215, -30], [-212, -70], [-212, -104], [-203, -126], [-180, -134]]);

  // ---------------------------------------------------------------- power station
  P('cooling-tower', -146, -204, 0, { paint: 'plant-white' });
  P('cooling-tower', -74, -206, 0, { paint: 'plant-white' });
  P('boiler-house', 14, -205, 0, { paint: 'building-cream' });
  P('turbine-hall', -100, -132, 0, { paint: 'building-blue' });
  P('substation', -153, -128, 180, { paint: 'building-white' });
  b.line('power', [[-170, -112], [-204, -84], [-250, -52]]);
  

  // ---------------------------------------------------------------- iron and steel
  P('blast-furnace', 17, -96, 0, { paint: 'building-red' });
  P('melt-shop', -98, -84, 0, { paint: 'building-yellow' });
  P('chimney', -152, -92, 0, { paint: 'building-white' });
  P('chimney', -152, -68, 0, { paint: 'building-white' });
  P('rolling-mill', -96, -10, 0, { paint: 'building-blue' });
  P('sawtooth-hall', -8, -13, 0, { paint: 'building-green' }); P('workshop-small', 24, -14, 0, { paint: 'building-cream' });
  P('chimney-pair', -138, -12, 0, { paint: 'building-grey' });

  // ---------------------------------------------------------------- gas works and by-products
  P('gas-sphere', 97, -88, 0, { paint: 'building-yellow' });
  P('gas-sphere', 128, -88, 0, { paint: 'plant-white' });
  P('columns', 100, -46, 0, { paint: 'plant-silver' });
  P('gas-bullets', 124, -18, 0, { paint: 'plant-white' });
  P('tank-dome', 94, -14, 90, { paint: 'machine-green' });
  P('cooling-cells-2', 100, 22, 0, { paint: 'plant-white' });
  P('flare', 136, -50, 0, { paint: 'plant-white' });
  // furnace gas crosses the road, passes the columns and joins the pipe rack
  for (let x = 66; x < 118; x += 12) P('gas-main', x, -60, 0, { paint: 'building-yellow' });
  for (const z of [-70, -46]) P('gas-main', 119, z, 90, { paint: 'building-yellow' });
  for (let x = 92; x < 142; x += 12) P('pipe-rack', x, -33.3, 0, { paint: 'plant-white' });
  P('tank-cone', 90, 3, 0, { paint: 'building-blue' }); P('tank-cone', 103, 3, 0, { paint: 'plant-white' });

  // ---------------------------------------------------------------- stockyard and quay
  for (let x = 80; x <= 152; x += 12) P('dock-crane-rail-9', x, -187, 0);
  P('reclaimer', 116, -187, 0, { paint: 'machine-blue' });
  P('cargo-pile-ore-long', 116, -222, 0);
  P('cargo-pile-coal-long', 116, -152, 0);
  P('loader-medium', 140, -174, 270); P('loader-large', 90, -200, 80, { paint: 'machine-yellow' }); P('dozer-medium', 136, -131, 0);
  b.line('conveyor', [[188, -222], [152, -222]]);
  b.line('conveyor', [[188, -153], [152, -153]]);
  put('mine-feed-hopper', [[191, -222, 0, 'machine-blue'], [191, -153, 0, 'machine-blue']]);
  b.line('conveyor', [[82, -140], [52, -143], [4, -142], [-14, -135], [-20, -118], [-19, -103]]);
  put('mine-feed-hopper', [[84, -139, 0, 'machine-yellow']]);
  // three places each, told beforehand: left to themselves the cranes also put things down on the railway
  const places = (item, paint, list) => ({ state: { loads: list.map(([x, z, h = 0]) => ({ item, ...(paint && { paint }), x, z, h: h * rad })) } });
  P('dock-portal-crane', 198, -178, 0, { paint: 'port-blue', ...places('P.Yard.Crates', 'machine-blue', [[219, -201, 90], [194, -196, 90], [189, -166, 0]]) });
  P('dock-portal-crane', 198, -128, 0, { paint: 'port-yellow', ...places('P.Yard.BigBags', 'machine-red', [[221, -115, 90], [190, -112, 90], [189, -143, 0]]) });
  P('dock-portal-crane', 198, -10, 0, { paint: 'port-blue', ...places('P.Yard.BigBags', 'machine-green', [[215, -12, 90], [190, 6, 90], [190, -27, 0]]) });
  P('ship-bulk-handysize', 222, -150, 90, { paint: 'ship-red' });
  P('coaster-open', 216, 8, 90, { paint: 'ship-blue' });

  // ---------------------------------------------------------------- scrap, kiln, workshops
  P('mine-rotary-kiln', 14, 84, 0, { paint: 'building-cream' });
  P('water-tower', 48, 96, 0, { paint: 'building-white' });
  b.grid('cargo-big-bags', -24, 98, 0, 5, 5.5, 2, 4.5, { paint: 'machine-blue' }); P('shed-open', 18, 102.5, 0, { paint: 'building-blue' }); P('telehandler', 5, 99.5, 0, { paint: 'machine-orange' });
  P('truck-depot', 96, 84, 90, { paint: 'building-green' });
  P('workshop-crane', 134, 88, 0, { paint: 'building-blue' });
  P('material-handler-magnet', -132, 83, 300, { paint: 'machine-orange' });
  P('material-handler', -74, 86, 260, { paint: 'machine-green' });
  P('excavator-35t', -92, 82, 100, { paint: 'machine-yellow' });
  put('cargo-container-open', [[-120, 100, 0], [-112, 100, 0], [-120, 95, 0], [-112, 95, 0]]); put('cargo-beams', [[-98, 99, 0], [-98, 95, 0]]); P('cargo-rails', -98, 103, 0);
  P('cargo-pile-ore-4', -73, 100); P('cargo-pile-coal-4', -84, 101); put('yard-tyres', [[-134, 102, 0]]); put('yard-drums', [[-128, 101, 0], [-128, 97, 30]]);
  P('dumper-empty', -110, 72, 0); P('dumper', -84, 72, 180, { paint: 'machine-orange' });
  put('yard-skip', [[-148, 72, 90], [-143, 72, 90, 'machine-blue'], [-138, 72, 90, 'machine-red']]);
  P('mine-push-walls', -154, 90, 0); put('cargo-pile-gravel-4', [[-155, 90]]);
  P('yard-offices', -62, 70, 180, { paint: 'building-white' });

  // ---------------------------------------------------------------- billets, coils and beams beside the mills
  const steel = { paint: 'plant-silver' };
  b.grid('cargo-billets', -132, 27, 0, 3, 8, 2, 4.5, steel);
  b.grid('cargo-coil', -102, 24, 90, 2, 4, 6, 3.4, steel);
  b.grid('cargo-rails', -72, 26, 0, 1, 1, 2, 4);
  b.grid('cargo-coil', -29, 24, 90, 3, 3.6, 5, 3.2, steel);
  b.grid('cargo-beams', 8, 24, 0, 2, 14, 2, 4.5);
  P('cargo-sheet', 30, 14, 90, { paint: 'plant-silver' });
  P('truck-crane-working', -108, 17, 0, { paint: 'truck-yellow' });
  P('telehandler', -76, 18, 0, { paint: 'machine-orange' });
  P('crane-crawler', -6, 17, 200, { paint: 'machine-red', ...places('P.Load.Billets(length=6.0)', 'plant-silver', [[-26, 12, 0], [15, 14, 0], [-12, 31, 0]]) }); b.line('fence', [[-36, 34.8], [28, 34.8]]);
  P('telehandler', 24, 19, 180, { paint: 'machine-yellow' });
  P('spmt-vessel', -43, -80, 90); P('spmt-module', 70, -20, 90);

  // ---------------------------------------------------------------- head office and park
  P('headquarters', 2, 190, 0, { paint: 'building-white' });

  // ---------------------------------------------------------------- hills
  put('wind-turbine', [[-238, -128, 40], [-236, -20, 40], [-240, 66, 40]], { level: 9 });

  // ---------------------------------------------------------------- trains
  const train = (cars, x, z, h, gap = 0.1) => {
    let at = 0;
    for (const [cat, half, paint] of cars) { at -= half; P(cat, x + at * cos(h * rad), z - at * sin(h * rad), h, paint ? { paint } : {}); at -= half + gap; }
  };
  train([['loco-diesel', 11.25, 'rail-blue'], ...Array(8).fill(['wagon-ore', 5.35, 'rail-blue'])], 120, 118, 0);
  train([['loco-shunter', 7.1, 'rail-orange'], ['wagon-flat', 7.65, 'rail-orange'], ['wagon-pipes', 7.65, 'rail-orange'], ['wagon-flat', 7.65, 'rail-orange']], 20, 40, 0);
  train([['loco-diesel', 11.25, 'rail-red'], ...Array(6).fill(['wagon-grain', 6.9, 'machine-white']), ...Array(3).fill(['wagon-tank', 7.15, 'machine-blue'])], -60, -252, 180);

  // ---------------------------------------------------------------- farm, sun and biogas in the south-west
  for (const [x, z] of [[-118, 186], [-118, 222], [-168, 222]]) P('solar-field', x, z, 0, { level: true });
  P('biogas', -178, 174, 0, { paint: 'machine-green' });
  P('vault-single', -222, 168, 0, { paint: 'building-red', level: true });
  b.surface(-256, 184, -196, 250, 'dirt', (x, z) => x < -200 + 2 * wobble(x, z) && z > 188 + wobble(x, z) && ((z / 4) & 1) === 0);

  // ---------------------------------------------------------------- traffic
  const lorry = (list) => list.forEach(([cat, x, z, h, paint]) => P(cat, x, z, h, paint ? { paint } : {}));
  lorry([
    ['bus-city', 60, 144, 0, 'machine-red'], ['bus-city', 110, 232, 180, 'machine-green'], ['bus-city', -20, 57, 0, 'machine-blue'], ['bus-coach', 196, 190, 270, 'truck-teal'],
    ['car-hatch', 20, 144, 0, 'truck-yellow'], ['car-hatch', 150, 136, 180, 'truck-red'], ['car-hatch', -120, 154, 200, 'truck-teal'], ['car-estate', 30, 240, 0, 'truck-white'],
    ['car-estate', -66, 200, 90, 'truck-blue'], ['van', 80, 144, 0, 'machine-orange'], ['van-high', 72, 20, 90, 'machine-green'], ['pickup', -182, 0, 270, 'machine-red'],
    ['pickup', 157, -40, 90, 'machine-white'], ['ute-service', -100, -162, 180], ['sweeper', -140, 57, 0], ['refuse-truck', 100, 57, 0], ['fire-pumper', 40, -158, 0],
    ['semi-pipes', -100, 57, 0, 'truck-yellow'], ['semi-pipes', 72, -100, 90, 'truck-blue'], ['semi-container', -41, 20, 90, 'truck-blue'], ['semi-container-2x20', 120, 136, 180, 'truck-green'],
    ['semi-tank', 100, -116, 0, 'truck-teal'], ['truck-tanker', 157, -10, 90, 'truck-white'], ['truck-tanker-8x4', -182, -80, 270, 'truck-orange'], ['truck-box', 0, 57, 0, 'truck-purple'],
    ['semi-lumber', 10, -158, 0, 'truck-orange'], ['truck-mixer', -45, -30, 270, 'truck-yellow'], ['lowbed-dozer', 0, -162, 180, 'truck-red'],
    ['semi-tipper', 180, 30, 90, 'truck-green'], ['semi-tipper', 178.5, -80, 270, 'truck-orange'], ['truck-dump-8x4', 180, -140, 90, 'truck-yellow'], ['truck-flatbed-stakes', 72, -60, 90, 'truck-red'],
    ['farm-tractor', -216, 90, 90, 'machine-green'], ['farm-tractor-solo', -212, 10, 270, 'machine-red'],
  ]);
  P('tug', 240, 40, 90, { paint: 'ship-red' }); P('launch', 238, 92, 200, { paint: 'machine-orange' }); P('yacht', 248, 150, 60, { paint: 'ship-white' });

  // ---------------------------------------------------------------- works buildings, gates, fence
  P('works-gate', -43, 98, 90, { paint: 'building-white' });
  P('canteen', 56, 178, 0, { paint: 'building-yellow' });
  P('control-building', 137, 14, 0, { paint: 'building-blue' });
  b.line('fence', [[-160, 126.6], [-53, 126.6]]); b.line('fence', [[-33, 126.6], [61, 126.6]]);
  P('yard-phone-mast', 146, 60, 0); P('mine-pump-station', 118, 36, 0, { paint: 'plant-white' });

  // ---------------------------------------------------------------- head office, beach
  put('yard-flag', [[24, 172, 0, 'machine-blue'], [24, 178, 0, 'machine-yellow'], [24, 184, 0, 'machine-red'], [24, 190, 0, 'machine-green']]);
  P('yard-coffee-van', 30, 208, 100, { paint: 'truck-teal' });
  put('yard-picnic-table', [[24, 203, 20, 'machine-red'], [22, 209, 60, 'machine-yellow'], [28, 214, 10, 'machine-blue'], [152, 172, 30, 'machine-green'], [157, 178, 70, 'machine-orange'], [70, 173, 0, 'machine-blue'], [70, 180, 40, 'machine-yellow']]);
  put('yard-bench', [[78, 176, 200], [80, 204, 150], [112, 164, 270], [128, 212, 90], [150, 196, 180]]);
  put('yard-planter-tree', [[18, 166], [30, 168], [34, 180], [36, 192], [34, 202]]);
  put('yard-bike-rack', [[-14, 172, 180], [-14, 178, 180]]); put('yard-bus-shelter', [[40, 151, 270], [120, 225, 90, 'building-blue'], [-20, 46.5, 90, 'building-red']]);
  P('yard-billboard', -86, 137, 270, { paint: 'building-blue' }); put('yard-sign-board', [[-50.5, 152, 0], [82, 152, 0]]);
  P('dock-lighthouse', 214, 98, 0, { paint: 'building-red', level: true }); P('dock-boathouses-3', 214, 132, 0, { paint: 'building-blue' });
  put('dock-bollard', [-230, -205, -110, -75, -45, -20, 25, 55].map((z) => [203, z]));

  // ---------------------------------------------------------------- people
  put('yard-worker-standing', [[26, 206, 40, 'machine-blue'], [-60, 24, 200, 'machine-yellow'], [22, -48, 0], [150, 176, 40, 'machine-green'], [184, -30, 0], [-138, 78, 90]]);
  put('yard-worker-walking', [[20, 196, 0], [76, 190, 0, 'machine-red'], [120, 214, 0, 'machine-blue'], [146, 184, 0, 'machine-yellow'], [40, -64, 0], [-60, -62, 0], [-54, 14, 0], [20, 16, 0], [184, 40, 0], [184, -100, 0], [110, 66, 0], [210, 118, 0, 'machine-red'], [90, -66, 0], [74, 176, 0], [-6, 200, 0, 'machine-green']]);
  put('yard-worker-sitting', [[70, 171.6, 90], [152, 170.6, 0]]);
  put('yard-worker-clipboard', [[-58, 22, 20], [182, -28, 180], [108, 66, 90]]); put('yard-worker-pointing', [[24, -50, 180], [-98, 14, 0]]); put('yard-worker-radio', [[-2, 32, 45], [186, -150, 0]]);
  put('yard-worker-waving', [[-30, 112, 270], [208, 90, 0]]); P('yard-dog', 80, 192, 30); P('yard-worker-barrow', 120, 66, 0);
  put('yard-pallets', [[116, 98, 0], [119, 98, 0], [32, 30, 0]]); put('yard-drums', [[122, 72, 0], [146, 98, 20]]); P('yard-gas-bottles', 118, 70, 0); P('yard-cable-drums', 88, 70, 0);

  // ---------------------------------------------------------------- light
  const lamp = { paint: 'building-white' }, near = (...at) => (x, z) => at.some(([a, c]) => hypot(a - x, c - z) < 13);
  row('yard-street-light', -160, -153.5, 52, -153.5, 34, 90, lamp, near([-43, -160]));
  row('yard-street-light', -160, 48.5, 48, 48.5, 34, 90, lamp, near([-43, 55]));
  row('yard-street-light', -173.5, -110, -173.5, 30, 34, 180, lamp);
  row('yard-street-light', 63.5, -142, 63.5, 36, 34, 0, lamp, near([64, -60]));
  row('yard-street-light', -36.5, -142, -36.5, 34, 32, 180, lamp, near([-36, -50], [-36, 40]));
  row('yard-street-light', 148.5, -92, 148.5, 34, 32, 0, lamp);
  row('yard-street-light', 90, 48.5, 134, 48.5, 32, 90, lamp); row('yard-street-light', 90, -111.5, 134, -111.5, 32, 270, lamp);
  row('yard-street-light', -30, 149.5, 180, 149.5, 38, 90, lamp); row('yard-street-light', -30, 226.5, 180, 226.5, 38, 270, lamp);
  row('yard-street-light', 63.5, 74, 63.5, 106, 30, 0, lamp); row('yard-street-light', 186.6, 50, 186.6, -190, 48, 180, lamp);
  put('yard-flood-mast', [[84, -168], [152, -172], [84, -204], [152, -204], [-136, 16], [-56, 32], [38, 30], [-30, -66], [58, -118], [-134, -62], [-166, 72], [-60, 102], [142, 30], [190, -100], [190, 60], [136, 102], [-30, 102], [-10, -160]].slice(0, 17));

  // ---------------------------------------------------------------- green
  const leafy = ['tree-broadleaf', 'tree-oak', 'tree-birch', 'tree-broadleaf-small'], dry = (x, z) => pond(x, z) > 1.12;
  row('tree-broadleaf-small', -34, 129.2, 148, 129.2, 14, 40, {}, near([-43, 128], [70, 128]));
  row('tree-poplar', -158, 130, -58, 130, 9, 0, {});
  row('tree-broadleaf', -48, 153, -48, 222, 14, 0, {}, near([-56, 168]));
  row('tree-birch', 186, 158, 186, 222, 13, 0, {});
  row('tree-poplar', -187.5, -98, -187.5, 60, 11, 0, {});
  row('tree-birch', -143, 47.5, 31, 47.5, 34, 0, {}, near([-43, 48])); row('tree-birch', -173.5, -93, -173.5, 13, 34, 0, {});
  row('tree-blossom', -36, -126, -36, -62, 16, 0, {}); row('tree-broadleaf-small', 63.5, -125, 63.5, 19, 34, 0, {}, near([64, -60]));
   b.scatter(['tree-birch', 'tree-broadleaf-small'], -160, 243, 180, 252, 12, 14);
  b.scatter(leafy, 46, 156, 182, 220, 26, 7, (x, z) => dry(x, z) && wobble(x * 1.4, z * 1.4) > -0.2);
  b.scatter(['tree-blossom'], 44, 156, 182, 220, 7, 9, dry);
  b.scatter(['bush-flowering', 'flowers', 'flowers'], 44, 156, 182, 220, 14, 6, (x, z) => dry(x, z) && pond(x, z) < 1.7);
  b.scatter(['tree-pine', 'tree-spruce', 'tree-pine', 'tree-birch'], -254, -150, -204, 120, 48, 7, (x, z) => x < -219 && wobble(x * 1.3, z * 1.3) > 0);
  b.scatter(['tree-spruce', 'tree-pine'], -254, -254, -196, -160, 18, 7);
  b.scatter(['tree-oak', 'tree-birch', 'tree-oak'], -254, 212, -196, 254, 9, 8, (x, z) => hypot(x + 236, z - 246) < 30);
  b.scatter(['tree-pine', 'tree-birch', 'bush'], 208, 182, 254, 254, 18, 6);
  b.scatter(['tree-oak', 'tree-blossom', 'tree-birch'], -40, 158, -20, 224, 8, 9);
  b.scatter(leafy, -92, 160, -72, 250, 9, 8);
  b.scatter(['tree-birch', 'tree-broadleaf-small', 'bush'], -170, -46, -146, 36, 8, 7, (x) => x < -148); b.scatter(['tree-birch', 'tree-broadleaf-small'], 40, -40, 52, 34, 5, 7, (x, z) => hypot(x - 54, z + 30) > 14);
  put('reeds', [[80, 184], [81, 188], [92, 172], [140, 200], [143, 196], [128, 205], [88, 201]]); put('lily-pads', [[96, 196], [101, 199], [128, 180], [124, 177]]); put('pond-rocks', [[146, 184], [100, 171]]);
}
