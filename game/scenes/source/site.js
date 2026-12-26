// A dual carriageway on its way through green hills.  Finished on the right, a bare formation on the left, and a viaduct between them.
// Planned in the frame of the opening view: r metres to the right, f metres away from the viewer; +-362 at the corners of the slab.
export const name = 'New bypass';
export const about = 'An autumn morning: a road cut through the hills, a viaduct growing over the river, and a village looking on'
export const order = 6;
export const view = { x: -4, z: 0, mpp: 0.23, azimuth: 0.35, pitch: 0.38, hour: 7.6 };

export function build(b) {
  // -------------------------------------------------------------- frame, noise, curves
  const Q = Math.SQRT1_2, xz = (r, f) => [(r - f) * Q, -(r + f) * Q], rf = (x, z) => [(x - z) * Q, -(x + z) * Q];
  const clamp = (v, a, c) => Math.min(c, Math.max(a, v)), smooth = (a, c, v) => { const t = clamp((v - a) / (c - a), 0, 1); return t * t * (3 - 2 * t); }, mix = (a, c, t) => a + (c - a) * t;
  const hash = (i, j) => { const s = Math.sin(i * 127.1 + j * 311.7) * 43758.5453; return s - Math.floor(s); };
  const grain = (x, z) => { const i = Math.floor(x), j = Math.floor(z), u = smooth(0, 1, x - i), v = smooth(0, 1, z - j); return mix(mix(hash(i, j), hash(i + 1, j), u), mix(hash(i, j + 1), hash(i + 1, j + 1), u), v); };
  const noise = (r, f, size) => 0.65 * grain(r / size, f / size) + 0.35 * grain(r / size * 2.3 + 7, f / size * 2.3 + 3);
  const table = (list) => (v) => { let i = 0; while (i < list.length - 2 && v > list[i + 1][0]) i++; const [a, p] = list[i], [c, q] = list[i + 1]; return mix(p, q, smooth(a, c, v)); };
  const line = (r) => 16 * Math.sin(r / 95);                                        // the middle of the bypass
  const river = table([[-370, 78], [-250, 66], [-140, 46], [-50, 4], [40, -2], [130, -48], [270, -104], [380, -120]]);
  const wide = (f) => 17 + 5 * smooth(20, -200, f) + 2.5 * Math.sin(f / 31);        // half the width of the river
  const level = table([[-370, 5.5], [-150, 6], [-60, 9.4], [60, 9.4], [150, 4.6], [370, 4.6]]);     // height of the bypass
  const LEFT = -37, RIGHT = 36;                                                      // ends of the embankments at the river
  const bump = (r, f, r0, f0, a, c, h) => h * smooth(1, 0, Math.hypot((r - r0) / a, (f - f0) / c));
  const at = (cat, r, f, turn = 0, options) => b.place(cat, ...xz(r, f), turn + 45, options);        // turn: 0 to the right, 90 away
  const path = (points) => points.map(([r, f]) => xz(r, f));
  const R = 256, all = (fn) => b.land(-R, -R, R, R, (x, z, h) => fn(...rf(x, z), h));
  const paint = (kind, where) => b.surface(-R, -R, R, R, kind, (x, z) => where(...rf(x, z)));
  const rag = (r, f, size = 9, most = 5) => (noise(r + 400, f - 90, size) - 0.5) * 2 * most;
  const box = (r0, r1, f0, f1, soft = 5) => (r, f) => { const e = rag(r, f, 9, soft); return r > r0 + e && r < r1 - e && f > f0 + e && f < f1 - e; };

  // -------------------------------------------------------------- land
  all((r, f) => {
    let h = 3 + 2.4 * (noise(r, f, 60) - 0.5);
    h += bump(r, f, -205, 60, 128, 84, 29) + bump(r, f, -300, -52, 72, 62, 18);      // the hill that is cut
    h += bump(r, f, 8, 236, 90, 74, 24) + bump(r, f, 165, 215, 90, 70, 22) + bump(r, f, -170, 190, 80, 70, 20);
    h += bump(r, f, 122, -82, 66, 48, 9.5) + bump(r, f, -70, -258, 110, 62, 14) + bump(r, f, 168, -178, 80, 60, 11);
    h += 5 * (noise(r - 50, f, 38) - 0.45) * smooth(140, 230, Math.hypot(r, f));
    const town = Math.min(smooth(40, 62, r), smooth(262, 240, r), smooth(18, 30, f), smooth(124, 110, f));
    h = mix(h, 4.2, town);
    const camp = Math.min(smooth(-190, -172, r), smooth(20, 4, r), smooth(-166, -156, f), smooth(-18, -30, f));
    return mix(h, 3.4, camp);
  });
  all((r, f, h) => {                                                                  // the river
    const d = Math.abs(r - river(f)) * 0.93 - wide(f) + rag(r, f, 14, 1.5);
    return Math.min(h, d < -7 ? -7.5 : d < 2 ? mix(-7.5, -0.9, (d + 7) / 9) : -0.9 + (d - 2) * 0.42);
  });
  b.water(-R, -R, R, R, -7.5, (x, z) => { const [r, f] = rf(x, z); return Math.abs(r - river(f)) * 0.93 < wide(f) - 7; });

  // the lane over the hill is there first; the cutting goes under it
  const lane = [[-8, 80], [55, 76], [120, 78], [190, 76], [240, 58], [262, 14], [246, -44], [204, -98], [140, -146], [68, -166], [0, -170], [-75, -172], [-150, -168],
    [-206, -138], [-256, -88], [-284, -40], [-286, 14], [-262, 66], [-205, 100], [-140, 94], [-75, 84]];
  const loop = b.line('road', path(lane), true), dry = (x, z) => { const [r, f] = rf(x, z); return Math.abs(r - river(f)) * 0.93 > wide(f) + 9; };
  b.bank(loop, 1.8, dry);

  const NEAR = -19, FAR = (r) => mix(20, 27, smooth(-85, -125, r));
  const berm = (d) => { const n = Math.floor(d / 12), t = d - n * 12; return n * 5.5 + 5.5 * clamp(t / 4, 0, 1); };        // benches of the far face
  const cutting = b.evened((x, z) => { const [r, f] = rf(x, z), d = f - line(r); return level(r) + (d > FAR(r) ? berm(d - FAR(r)) : Math.max(0, NEAR - d) * 0.85); });
  b.land(-R, -R, R, R, (x, z, h) => {
    const [r, f] = rf(x, z), y = level(r), d = f - line(r), out = d > FAR(r) ? d - FAR(r) : d < NEAR ? NEAR - d : 0;
    const gap = r < 0 ? r - LEFT : RIGHT - r;                                        // over the river
    if (gap > 14) return h;
    const top = y - Math.max(0, gap) * 0.75;
    if (h < top) return Math.max(h, top - out / 1.7);
    return Math.min(h, cutting(x, z));
  });
  const shelf = b.evened((x, z) => { const [r, f] = rf(x, z), d = f - line(r) - 27; return level(r) + 11 + Math.max(0, -262 - r, 26 - d, d - 52) * 1.1; });
  b.land(-R, -R, R, R, (x, z, h) => {                                                 // a wide bench high up for the drill
    const [r, f] = rf(x, z);
    return h > level(r) + 11 && r < -90 && f < 130 ? Math.min(h, shelf(x, z)) : h;
  });

  // -------------------------------------------------------------- surfaces
  paint('meadow', (r, f) => noise(r + 90, f, 44) > 0.56);
  paint('sand', (r, f) => Math.abs(r - river(f)) * 0.93 < wide(f) + 3 + rag(r, f, 16, 3));
  const formation = (r, f, extra = 0) => { const d = f - line(r); return d > NEAR - extra && d < FAR(r) + extra; };
  paint('dirt', (r, f) => (r < LEFT + 6 || (r > RIGHT - 6 && r < 246)) && formation(r, f, 5 + rag(r, f)));
  paint('dirt', (r, f) => { const d = f - line(r) - 27; return r < -120 + rag(r, f) && r > -268 && d > 0 && d < 54 + rag(r, f); });
  paint('dirt', box(-258, -92, -104, -20, 6));
  paint('dirt', (r, f) => box(-78, -26, -66, -14, 5)(r, f) || box(28, 84, -62, -12, 5)(r, f));
  paint('gravel', (r, f) => box(-70, -34, -56, -24, 4)(r, f) || box(36, 74, -54, -24, 4)(r, f));
  paint('gravel', box(-178, -88, -158, -108, 4));
  paint('gravel', box(-70, 6, -158, -92, 4));
  paint('dirt', box(56, 110, 33, 70, 3));
  paint('gravel', box(62, 100, 40, 66, 3));
  paint('paving', (r, f) => r > 128 && r < 174 && f > 34 && f < 69);
  paint('gravel', (r, f) => r > RIGHT && r < 248 && Math.abs(f - line(r) + 10) < 8.2);
  paint('asphalt', (r, f) => r > 92 && r < 246 && Math.abs(f - line(r) + 10) < 7.2);

  // -------------------------------------------------------------- roads and railway
  const along = (r0, r1, off, step = 20) => { const out = [], n = Math.max(1, Math.round(Math.abs(r1 - r0) / step)); for (let i = 0; i <= n; i++) { const r = mix(r0, r1, i / n); out.push([r, line(r) + off]); } return out; };
  const open = b.line('street', path(along(-80, 262, 10)));                                        // the open carriageway
  b.bank(b.line('road', path([[-76, 84], [-79, 45], [-80, line(-80) + 10]])), 1.8, dry);
  b.line('road', path([[-80, line(-80) + 10], [-81, -30], [-80, -100], [-75, -172]]));
  b.line('road', path([[121, 78], [120, 50], [118, line(118) + 10]]));
  b.line('road', path([[184, 76], [183, 45], [182, line(182) + 10]]));
  const country = b.line('road', path([[121, 78], [122, 119], [104, 162], [48, 188], [-20, 188], [-72, 180], [-108, 156], [-114, 119], [-116, 90]]));
  const bend = (r0, f0, radius, from, to, n = 6) => Array.from({ length: n + 1 }, (_, i) => { const a = mix(from, to, i / n) * Math.PI / 180; return [r0 + radius * Math.cos(a), f0 + radius * Math.sin(a)]; });
  const rail = b.line('rail', path([...bend(90, 175, 56, -90, 45), ...bend(0, 265, 56, 45, 135, 4), ...bend(-90, 175, 56, 135, 270), [0, 119]]), true);
  b.line('haul', path([...along(-122, -222, -5, 25), [-246, -38], [-240, -70], [-205, -88], [-160, -88], [-122, -82], [-106, -52]]), true);

  // -------------------------------------------------------------- the viaduct: three spans of 24 m, one finished, one half cast, one to come
  const C = (r, d) => [r, line(r) + d], tilt = (r) => Math.atan(16 / 95 * Math.cos(r / 95)) * 180 / Math.PI, DECK = 9.4;      // on the bypass, and its direction
  all((r, f, h) => {                                                                  // the abutment it lands on
    const d = Math.abs(f - line(r) + 10) - 6.2, e = Math.max(d, r + 33.5, -52 - r) ;
    return f - line(r) > -2.5 || Math.abs(r + 42) > 22 ? h : Math.max(h, DECK + 0.05 - Math.max(0, r > -36 && r <= -33.5 ? 2.2 : 0) - Math.max(0, e) * (r < -52 ? 0.25 : 0.7));
  });
  const span = (cat, r) => at(cat, ...C(r, -10), tilt(0), { y: DECK - 11.05 });
  span('viaduct-deck', -24); span('viaduct-deck-new', 0); span('viaduct-pier', -12); span('viaduct-pier-new', 12);
  const trestle = (r0, r1, d) => { const pts = along(r0, r1, d, 12).map(([r, f]) => [...xz(r, f), DECK - 0.3]); b.world.addLine({ type: 'jetty', points: pts, heights: pts.map(() => DECK - 0.3) }); };
  for (const d of [-6.4, -13.6]) trestle(RIGHT + 3, 24, d);
  for (const [cat, r, d, t] of [['yard-worker-pointing', -9, -13, 20], ['yard-worker-clipboard', -10, -11, 60], ['yard-worker-standing', -4, -8, 0], ['yard-worker-radio', -18, -13.6, 10], ['yard-worker-standing', 29, -8, 190], ['yard-worker-pointing', 28, -12, 180]]) at(cat, ...C(r, d), t, { y: DECK });
  at('yard-gas-bottles', ...C(-14, -6.4), 0, { y: DECK });

  // -------------------------------------------------------------- the viaduct works
  at('crane-crawler-tall', -39, -43, 60, { paint: 'machine-red' });
  at('crane-crawler', 54, -34, 130, { paint: 'machine-yellow' });
  at('piling-rig', 66, -48, 160, { paint: 'machine-blue' });
  at('piling-rig', -38, -58, 20, { paint: 'machine-blue' });
  at('concrete-pump-working', 62, -20, 150, { paint: 'truck-red' });
  b.grid('cargo-bridge-beam', ...xz(-48, -66), 45, 1, 0, 3, 2.6);
  at('cargo-beams', 44, -52, 90); at('cargo-pipes-large', 80, -34, 90, { paint: 'machine-blue' });
  at('yard-light-tower', -70, -28, -30, { paint: 'machine-yellow' }); at('yard-light-tower', 80, -56, 150, { paint: 'machine-yellow' });
  at('yard-flood-mast', -30, -34, 180); at('yard-flood-mast', 40, -24, -60);
  at('yard-generator', -71, -36, 90, { paint: 'machine-green', level: 2 }); at('yard-skip', -70, -56, 0, { paint: 'machine-red' }); at('yard-toilet', 84, -48, 180, { paint: 'machine-blue' });
  for (const [cat, r, f, t] of [['yard-worker-radio', -58, -30, 0], ['yard-worker-pointing', -36, -46, 40], ['yard-worker-standing', -33, -49, 120], ['yard-worker-shovel', 72, -30, 0], ['yard-worker-standing', 56, -53, 90], ['yard-worker-walking', 74, -40, 0], ['yard-worker-walking', -62, -48, 0], ['yard-surveyor', 32, -44, 160]]) at(cat, r, f, t);

  // -------------------------------------------------------------- the cutting and the formation
  const foot = (r) => line(r) + 27;
  at('excavator-mining', -214, foot(-214) - 8, 90, { paint: 'machine-orange' });
  at('excavator-35t', -176, foot(-176) - 6, 90, { paint: 'machine-yellow' });
  at('excavator-35t', -142, foot(-142) - 6, 90, { paint: 'machine-yellow' });
  at('drill-rig', -232, foot(-232) + 40, 0, { paint: 'machine-white' });
  at('dozer-large', -190, foot(-190) + 40, 0, { paint: 'machine-yellow' });
  for (const [cat, r, d, paint] of [['dumper', -135, -5, 'machine-yellow'], ['dumper-empty', -165, -5, 'machine-yellow'], ['dumper', -200, -5, 'machine-yellow'], ['dumper-empty', -215, -5, 'machine-orange']]) at(cat, ...C(r, d - 5), tilt(r), { paint });
  at('dumper', -200, -93, 180, { paint: 'machine-yellow' }); at('dumper-empty', -150, -84, 180, { paint: 'machine-orange' });
  at('water-cart', -175, -82, 0, { paint: 'machine-white' });
  at('grader', ...C(-185, 0), 185, { paint: 'machine-yellow' });
  at('roller-soil', ...C(-108, 14), tilt(-108), { paint: 'machine-yellow' }); at('dozer-medium', ...C(-125, 15), 0, { paint: 'machine-yellow' });
  at('dozer-medium', -324, line(-324) - 6, 0, { paint: 'machine-yellow' }); at('excavator-35t', -310, line(-310) + 20, 90, { paint: 'machine-orange' });
  at('dozer-small', ...C(-55, -12), 0, { paint: 'machine-yellow' }); at('roller-soil', ...C(-58, -5), 0, { paint: 'machine-orange' });
  // crushing and stockpiles inside the haul loop
  at('mine-mobile-crusher', -212, -52, 0, { paint: 'machine-green' }); at('mine-mobile-screen', -188, -52, 0, { paint: 'machine-green' });
  at('cargo-pile-gravel-4', -144, -39, 30); at('cargo-pile-sand-4', -132, -66, 70); at('cargo-pile-gravel-4', -160, -68, 0);
  at('loader-large', -166, -48, 0, { paint: 'machine-yellow' });
  at('yard-light-tower', -125, -44, 160, { paint: 'machine-orange' }); at('yard-light-tower', ...C(-160, 20), -90, { paint: 'machine-orange' });

  // -------------------------------------------------------------- the paving train on the second carriageway
  at('truck-dump', -80, -120, 90, { paint: 'truck-orange' });
  at('roller-tandem', ...C(190, -12), tilt(190), { paint: 'machine-orange' }); at('roller-tandem', ...C(145, -8), tilt(145), { paint: 'machine-orange' });
  at('paver', ...C(106, -9), 180 + tilt(106), { paint: 'machine-orange' });
  at('roller-soil', -226, -64, 0, { paint: 'machine-yellow' });
  for (let r = 46; r < 246; r += 6.6) at('yard-barrier-concrete', ...C(r, 0.2), tilt(r) + 90);
  for (let r = 94; r < 246; r += 6.6) at('yard-barrier-plastic', ...C(r, -20.3), tilt(r) + 90);
  // the works are kept off the open roads
  for (let r = -70; r < -42; r += 6.4) at('yard-barrier-plastic', ...C(r, 0.6), tilt(r) + 90);
  for (const f of [-22, -28.4, -50, -56.4]) at('yard-barrier-plastic', -74.5, f, 0);
  for (const f of [16, 9.6, 3.2, -3.2, -9.6, -16, -46, -52.4]) at('yard-barrier-plastic', -86, f, 0);
  for (const [cat, r, d, t] of [['yard-worker-shovel', 92, -18.6, 60], ['yard-worker-shovel', 96, -18.8, 90], ['yard-worker-standing', 103, -19, 90], ['yard-worker-pointing', 106, -19.5, 100], ['yard-surveyor', 52, -22, 0], ['yard-worker-clipboard', 55, -22, 180], ['yard-flagger', -88, 4, 0]]) at(cat, ...C(r, d), t);
  at('yard-sign-arrow', ...C(249, -3), 180); at('yard-sign-hazard', ...C(-73, 0.5), 180);

  // -------------------------------------------------------------- compound and concrete plant
  at('site-office', -56, -106, -90, { paint: 'building-cream' }); at('site-office', -40, -106, -90, { paint: 'building-cream' });
  at('yard-offices', -24, -104, -90, { paint: 'building-blue' }); at('crib-room', -12, -106, -90, { paint: 'building-yellow' }); at('site-cabin', -2, -106, -90, { paint: 'building-white', level: true });
  at('yard-toilet', -66, -104, -90, { paint: 'machine-blue' }); at('yard-toilet', -66, -107.5, -90, { paint: 'machine-green' });
  at('yard-flag', -48, -120, 0, { paint: 'machine-blue' }); at('yard-flag', -44, -120, 0, { paint: 'machine-red' }); at('yard-flag', -40, -120, 0, { paint: 'machine-green' });
  at('yard-coffee-van', -20, -121, 90, { paint: 'truck-teal' }); at('yard-picnic-table', -26, -127, 20, { paint: 'machine-red' }); at('yard-picnic-table', -20, -128, 70, { paint: 'machine-blue' }); at('yard-picnic-table', -14, -126, 0, { paint: 'machine-green' });
  for (const [cat, r, f, t] of [['yard-worker-sitting', -24, -130, 90], ['yard-worker-standing', -18, -123, 100], ['yard-worker-standing', -20, -124, 60], ['yard-worker-walking', -34, -124, 0], ['yard-worker-walking', -52, -116, 0], ['yard-worker-clipboard', -57, -115, 0], ['yard-dog', -22, -132, 30]]) at(cat, r, f, t);
  at('yard-tool-shed', 2, -122, 180, { paint: 'building-red' }); at('yard-cable-drums', 0, -134, 0); at('yard-drums', -1, -128, 0); at('yard-pallets', -6, -142, 0); at('yard-pallets', -10, -142, 0);
  at('cargo-container-20', -30, -148, 0); at('cargo-container-20', -22, -148, 0); at('cargo-crates', -14, -149, 0); at('telehandler', -48, -128, 0, { paint: 'machine-orange' }); at('cargo-culvert', -60, -146, 0); at('cargo-culvert', -57, -146, 0); at('cargo-culvert', -54, -146, 0); at('cargo-pipes', -44, -151.5, 0);
  at('yard-flood-mast', -66, -114, 0); at('yard-flood-mast', 2, -114, 180); at('yard-flood-mast', -36, -154, 90);
  at('mine-concrete-plant', -132, -128, 0, { paint: 'building-white' }); at('mine-aggregate-bays', -168, -130, 0); at('loader-medium', -140, -58, 200, { paint: 'machine-green' });
  at('mine-washout-pit', -100, -148, 0);
  at('truck-mixer', -104, -116, 0, { paint: 'truck-teal' }); at('truck-mixer', -80, -110, 90, { paint: 'truck-yellow' }); at('truck-mixer-6x4', -92, -138, 0, { paint: 'truck-teal' });
  at('yard-flood-mast', -100, -110, 200); at('yard-flood-mast', -156, -112, -90);

  // -------------------------------------------------------------- the edge of the town
  at('tower-crane', 72, 56, -30, { paint: 'machine-yellow' }); at('office-tall', 90, 54, -90, { paint: 'building-white' });
  for (const [r, f, t] of [[84, 36.5, 0], [90, 36.5, 0], [96, 36.5, 0], [106.5, 48, 90], [106.5, 54, 90], [106.5, 60, 90]]) at('yard-scaffold', r, f, t, { paint: 'machine-yellow' });
  at('cargo-bricks', 62, 44, 0); at('cargo-bricks', 62, 47, 0); at('cargo-lumber', 66, 40, 0); at('yard-skip', 68, 68, 0, { paint: 'machine-yellow' }); at('truck-crane-working', 62, 66, 180, { paint: 'truck-yellow' }); at('yard-flood-mast', 58, 38, 45);
  at('office-block', 146, 52, -90, { paint: 'building-cream' }); at('canteen', 165, 44, -90, { paint: 'building-yellow' });
  at('fuel-station', 204, 50, -90, { paint: 'building-red' }); at('fire-station', 226, 43.5, -90, { paint: 'building-white' });
  at('canteen', 46, 95, -90, { paint: 'building-yellow' }); at('workshop-small', 74, 95, -90, { paint: 'building-green' }); at('office-small', 98, 97, -90, { paint: 'building-cream' });
  at('brick-mill', 150, 99, 0, { paint: 'building-cream' }); at('laboratory', 188, 101, -90, { paint: 'building-blue' }); at('water-tower', 214, 92, 0, { paint: 'building-white' });
  at('yard-bus-shelter', 60, 83, -90, { paint: 'building-green' }); at('yard-bus-shelter', 156, 83, -90, { paint: 'building-blue' });

  // -------------------------------------------------------------- traffic
  const drive = (cat, r, f, t, paint) => at(cat, r, f, t, { paint });
  drive('semi-container', ...C(20, 14), 180 + tilt(20), 'truck-blue'); drive('car-hatch', ...C(-10, 6), tilt(-10), 'truck-red'); drive('bus-coach', ...C(60, 6), tilt(60), 'truck-teal'); drive('car-estate', ...C(140, 14), 185, 'truck-green');
  drive('van', ...C(210, 6), -5, 'machine-white'); drive('bus-city', 90, 72, 0, 'machine-red'); drive('car-hatch', 160, 80, 180, 'truck-yellow'); drive('truck-box', 200, -100, 45, 'truck-green'); drive('car-estate', 100, -157, 20, 'truck-blue');
  drive('farm-tractor', -20, 190, 0, 'machine-green'); drive('pickup', -278, -40, 90, 'machine-red'); drive('van-high', -140, 94, 0, 'machine-blue'); drive('refuse-truck', 60, 188, 0, 'truck-green'); drive('car-hatch', -120, -172, 0, 'truck-orange'); drive('semi-lumber', -30, -168, 0, 'truck-purple');
  // -------------------------------------------------------------- the railway
  b.train(rail, game.network.tracks.get(rail.id).length - 22, [['loco-diesel', { paint: 'rail-red' }], ...Array(7).fill(['wagon-hopper', { paint: 'machine-green' }])]);

  // -------------------------------------------------------------- lights along the roads
  b.along(open, 'yard-street-light-double', 27, 9.6, { from: 125, to: 330, paint: 'plant-silver', turn: 90, where: (x, z) => rf(x, z)[0] < 172 || rf(x, z)[0] > 192 });
  b.along(loop, 'yard-street-light', 27, 5.6, { from: 75, to: 270, paint: 'plant-silver', where: (x, z) => Math.abs(rf(x, z)[0] - 121) > 12 && Math.abs(rf(x, z)[0] - 184) > 12 });

  // -------------------------------------------------------------- the country round about
  const { network } = game;
  const free = (x, z, margin = 4) => { const a = network.nearest(x, z, 'road', 22), c = network.nearest(x, z, 'rail', 9); return !c && !(a && a.d < a.track.type.width / 2 + margin) && !b.world.wet(x, z) && b.height(x, z) > 0.4; };
  const green = (x, z) => /^[01]$/.test(String(b.world.surfaceAt(x, z)));
  const wood = (cat, region, count, gap, size = 42, level = 0.5) => { let done = 0; const list = []; game.nav.dirty = true;
    for (let k = 0; k < count * 60 && done < count; k++) {
      const x = b.between(-250, 250), z = b.between(-250, 250), [r, f] = rf(x, z);
      if (!region(r, f) || game.nav.clearance(x, z) < 3 || !green(x, z) || !free(x, z) || noise(r - 200, f + 60, size) < level || list.some(([p, q]) => Math.hypot(p - x, q - z) < gap)) continue;
      list.push([x, z]); done++; b.place(b.pick(cat), x, z, b.between(0, 360));
    } };
  const near = (r0, f0, a, c = a) => (r, f) => Math.hypot((r - r0) / a, (f - f0) / c) < 1;
  // a village on the lane
  const { tracks } = network, lanes = tracks.get(loop.id), colours = ['building-white', 'building-cream', 'building-yellow', 'building-red', 'building-blue'];
  let homes = 0;
  for (let s = 0; s < lanes.length; s += 25) for (const side of [1, -1]) {
    const p = lanes.at(s), x = p.x + Math.sin(p.h) * 19 * side, z = p.z + Math.cos(p.h) * 19 * side, [r, f] = rf(x, z);
    if (f > -88 || r < 88 || r > 188 || (side < 0 && (r < 100 || r > 180))) continue;
    b.place(homes % 3 === 1 ? 'house-terrace' : 'house', x, z, p.h * 180 / Math.PI + 90 * side, { level: true, paint: colours[homes++ % 5] });
  }
  // orchard with a hedge, a picnic on the knoll
  for (let i = 0; i < 6; i++) for (let j = 0; j < 4; j++) at('tree-autumn', 158 + i * 9, -44 - j * 9.5, b.between(0, 360));
  b.line('hedge', path([[150, -35], [212, -35], [216, -78]])); b.line('hedge', path([[150, -35], [150, -80], [196, -82]]));
  at('yard-picnic-table', 118, -78, 30, { paint: 'machine-red' }); at('yard-picnic-table', 126, -82, 80, { paint: 'machine-blue' }); at('tree-oak', 110, -88, 40); at('tree-oak', 133, -74, 100); at('yard-bench', 112, -76, 150); at('yard-bicycle', 121, -86, 20, { paint: 'machine-red' }); at('yard-bicycle', 122, -87.5, 25, { paint: 'machine-blue' });
  at('yard-worker-walking', 121, -76, 0, { paint: 'machine-blue' }); at('yard-dog', 116, -83, 10);
  at('wind-turbine', -14, 246, -60, { level: 9 }); at('wind-turbine', 40, 236, -60, { level: 9 });
  at('shed-closed', 60, 160, 0, { paint: 'building-cream' }); at('silo-small', 34, 160, 0); at('log-pile', 40, 148, 0); at('log-pile', 47, 148, 0);
  at('launch', river(-110), -110, -70); at('fishing-boat', river(35), 35, 100);
  const hills = ['tree-spruce', 'tree-spruce', 'tree-pine', 'tree-autumn', 'tree-autumn'], leafy = ['tree-broadleaf', 'tree-oak', 'tree-birch', ...Array(5).fill('tree-autumn')];
  wood(hills, (r, f) => f > 200 || (f > 125 && Math.abs(r) > 125), 78, 6);
  wood(leafy, (r, f) => f > 128 && f < 205 && Math.abs(r) < 120, 26, 7);
  wood(hills, (r, f) => r < -130 && f > 55 && f < 150, 34, 6, 30, 0.45);
  wood(leafy, (r, f) => f < -178, 90, 6.5, 42, 0.44);
  wood(leafy, (r, f) => r > 85 && f < 0 && f > -170 && !near(180, -58, 42, 34)(r, f) && !near(118, -80, 16)(r, f), 36, 7);
  wood(leafy, (r, f) => r < -215 && f < -20, 22, 7);
  wood(leafy, (r, f) => r > -74 && r < 60 && f > 25 && f < 112, 16, 7, 25, 0.4);
  wood(['bush'], (r, f) => Math.abs(r) < 250 && Math.abs(f) < 190, 24, 6, 25, 0.5);
  for (let k = 0; k < 26; k++) { const f = b.between(-190, 240), side = b.pick([-1, 1]), r = river(f) + side * (wide(f) + 1.5) / 0.93; if (!network.nearest(...xz(r, f), 'road', 9) && Math.abs(f + 6) > 18) at('reeds', r, f, b.between(0, 360)); }

  // -------------------------------------------------------------- small things
  b.line('fence', path([[-72, -122], [-72, -98], [2, -98], [8, -112], [8, -150], [-4, -159], [-68, -159], [-72, -154], [-72, -138]]));
  b.line('fence', path([[-88, -108], [-92, -103], [-176, -103], [-184, -110], [-184, -150], [-176, -159.5], [-96, -161], [-88, -154]]));
  for (const f of [-125, -131.5, -137]) at('yard-barrier-plastic', -72, f, 0);
  at('yard-sign-board', -86, -124, -45); at('yard-billboard', -92, 22, -50, { paint: 'building-blue', level: 3 }); at('yard-sign-limit', -87, -44, -90);
  for (const [r, f] of [[-73.5, -80], [-88, -52], [-72, 40], [-87, 62]]) at('yard-street-light', r, f, r < -80 ? 0 : 180, { paint: 'plant-silver' });
  // crews in the cutting and by the haul road
  for (const [cat, r, d, t] of [['yard-surveyor', -118, 21, 200], ['yard-worker-standing', -121, 21, 0], ['yard-worker-radio', -158, 19, 90], ['yard-worker-clipboard', -160, 18, 40], ['yard-worker-pointing', -194, 20, 120], ['yard-flagger', -100, -2, 180], ['yard-surveyor', -205, 62, 180], ['yard-worker-standing', -209, 62, 0]]) at(cat, ...C(r, d), t);
  at('yard-toilet', ...C(-101, 21), -90, { paint: 'machine-red' }); at('site-cabin', ...C(-107, 23), -90, { paint: 'building-yellow', level: true }); at('yard-light-tower', ...C(-200, 20), -90, { paint: 'machine-yellow', level: 2 });
  // the halt on the old railway
  paint('paving', (r, f) => r > 4 && r < 37 && f > 109 && f < 116.4);
  at('yard-bus-shelter', 20, 111.5, 90, { paint: 'building-green' }); at('yard-bench', 11, 111, 90); at('yard-bench', 31, 111, 90); at('yard-planter-tree', 7, 111, 0); at('yard-planter-tree', 35, 111, 0);
  at('yard-worker-waving', 15, 114, 60, { paint: 'machine-blue' }); at('yard-worker-standing', 26, 113.5, 90, { paint: 'machine-yellow' }); at('yard-street-light', 27, 110.5, 90, { paint: 'plant-silver' });
  // town life
  for (const r of [133, 139, 145, 151]) at('yard-planter-tree', r, 38, 0);
  at('yard-bike-rack', 131, 44, 90); at('yard-bench', 131, 58, 0); at('yard-coffee-van', 170, 62, 180, { paint: 'truck-red' });
  for (const [cat, r, f] of [['yard-worker-walking', 134, 41], ['yard-worker-walking', 168, 58], ['yard-worker-walking', 156, 85.5], ['yard-worker-walking', 62, 85.5], ['yard-worker-walking', 80, 42]]) at(cat, r, f, b.between(0, 360), { paint: b.pick(['machine-blue', 'machine-red', 'machine-green']) });
  at('yard-worker-standing', 166, 62, 0); at('yard-worker-radio', 70, 46, 30); at('yard-worker-clipboard', 73, 45, 200);
  for (const r of [32, 60, 86, 112, 170, 206]) at('tree-autumn', r, 88, b.between(0, 360));
  for (const [cat, r, d, t] of [['yard-worker-shovel', 138, -18.5, 90], ['yard-worker-standing', 170, -19, 90], ['yard-worker-clipboard', 215, -19, 80], ['yard-surveyor', 219, -18.5, 180]]) at(cat, ...C(r, d), t);
  at('yard-light-tower', ...C(168, -21), 90, { paint: 'machine-orange' });
  // more on the roads
  drive('bus-city', 150, 72, 180, 'machine-green'); drive('car-hatch', ...C(100, 7), tilt(100), 'truck-white'); drive('car-estate', ...C(-40, 14), 180 + tilt(-40), 'truck-red'); drive('truck-reefer', ...C(165, 14), 180 + tilt(165), 'truck-teal');
  drive('car-hatch', -200, 100, 0, 'truck-green'); drive('truck-flatbed', 160, -132, 45, 'truck-orange'); drive('car-estate', 90, 174, 180, 'truck-white'); drive('log-truck', -110, 142, -90, 'truck-red');

  wood(leafy, near(92, -98, 30, 34), 11, 7, 30, 0); wood(leafy, near(104, -30, 26, 13), 5, 7, 30, 0); wood(leafy, near(64, -138, 14, 14), 4, 7, 30, 0);
  for (let i = 0; i < 9; i++) at('meadow', b.between(98, 142), b.between(-72, -50), b.between(0, 360));
  // the store of the compound
  at('cargo-container-40', -64, -128, 90); at('cargo-container-20', -60.5, -124, 90); at('yard-ibc', -4, -137, 0); at('yard-gas-bottles', 3, -139, 0); at('cargo-big-bags', 1, -145, 90, { paint: 'machine-blue' });
  at('yard-generator', -30, -106, -90, { paint: 'machine-yellow', level: 2 }); at('yard-planter', -48, -114, 90); at('yard-planter', -34, -114, 90); at('yard-worker-barrow', -44, -132, 0); at('yard-worker-shovel', -12, -138, 40);
}
