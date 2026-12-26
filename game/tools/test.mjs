// npm test: the game in a headless browser, checked where it would hurt most.  A minute at most.
import { play } from './play.mjs';

const checks = {
  'pits are dry until they are dug through to water': () => {
    const { world } = game, dig = (x0, z0, x1, z1, y, spring) => world.edit('dig', () => world.sculpt(x0, z0, x1, z1, () => y, spring));
    dig(-60, -20, -20, 20, -40);
    is(world.height(-40, 0), -40, 'depth'); is(world.wet(-40, 0), false, 'pit'); is(world.waterAt(-40, 0), -Infinity, 'level in the pit');
    is(game.nav.clearance(-40, 0) > 10, true, 'floor can be driven on');
    dig(20, -20, 60, 20, -10, () => true);
    is(world.wet(40, 0), true, 'pond'); is(world.waterAt(40, 0), -2, 'level of the pond'); is(world.wet(-40, 0), false, 'pit beside a pond');
    is(game.nav.clearance(40, 0, 'sea') > 10, true, 'pond can be sailed on'); is(game.nav.clearance(40, 0), 0, 'nobody drives in the pond');
    dig(-24, -2, 14, 2, -4); is(world.wet(-40, 0), false, 'nearly through');
    dig(12, -2, 24, 2, -4);
    is(world.wet(-40, 0), true, 'flooded'); is(game.terrain.flood?.rises, true, 'it is seen to rise');
    world.undo(); is(world.wet(-40, 0), false, 'undo'); world.redo(); is(world.wet(-40, 0), true, 'redo');
    dig(0, -20, 4, 20, 0); is(world.wet(-40, 0), false, 'dammed off'); is(world.wet(40, 0), true, 'the pond stays');
    dig(6, -20, 60, 20, 0); dig(20, -20, 60, 20, -10); is(world.wet(40, 0), false, 'filled in and dug again');
  },
  'a wall one corner wide holds water back': () => {
    const { world } = game;
    world.edit('dig', () => { world.sculpt(2, -20, 40, 20, () => -10, () => true); world.sculpt(-40, -20, -2, 20, () => -30); });
    is(world.wet(20, 0), true, 'pond'); is(world.wet(-20, 0), false, 'pit');
  },
  'water ends only at land, whatever is done to it': () => {
    const { world } = game, { n } = world, random = seeded(5), at = () => (random() - 0.5) * 440;
    const states = [], look = () => [world.heights, world.water, world.source, world.surface].map((a) => a.join()).join('|');
    for (let i = 0; i < 40; i++) {
      const before = look(), steps = world.past.length;
      const x = at(), z = at(), r = 8 + 30 * random(), y = [-25, -9, -4, -2.004, -1.996, 0, 6][i % 7], spring = i % 3 === 1 ? () => true : null;
      world.edit('dig', () => world.sculpt(x - r, z - r, x + r, z + r, (px, pz, h) => (Math.hypot(px - x, pz - z) < r ? y : h), spring));
      const changed = look() !== before;
      is(world.past.length - steps, +changed, 'an undo step for a change, and only then');
      if (changed) states.push(before);
      const { heights: H, water: W, source } = world, m = n + 1;
      for (let j = 0; j < n; j++) for (let q = 0; q < n; q++) {
        const k = j * n + q, c = j * m + q, wet = W[k] === 2, low = Math.min(H[c], H[c + 1], H[c + m], H[c + m + 1]) < -2;
        if ((wet || source[k]) && !low) throw new Error(`water on high land after ${i}`);
        if (q < n - 1 && wet !== (W[k + 1] === 2) && Math.min(H[c + 1], H[c + m + 1]) < -2 || j < n - 1 && wet !== (W[k + n] === 2) && Math.min(H[c + m], H[c + m + 1]) < -2) throw new Error(`water ends at a drop after ${i}`);
      }
    }
    const last = look(), wet = world.water.slice(), saved = JSON.parse(JSON.stringify(game.save()));
    for (const s of states.toReversed()) { world.undo(); is(look() === s, true, 'undo'); }
    for (const _ of states) world.redo();
    is(look() === last, true, 'redo');
    game.load(saved);
    is(world.water.every((w, k) => (w === 2) === (wet[k] === 2)), true, 'the same water after loading');
    is(JSON.stringify(game.save().source), JSON.stringify(saved.source), 'springs');
    delete saved.source; game.load(saved);
    is([...world.depth].every((d, k) => (d === 2) === (world.water[k] === 2)), true, 'in old saves all low land is under water');
  },
  'things and lines survive saving': () => {
    const { world, tools, catalog } = game;
    tools.build('road', [[-100, 0], [0, 40], [100, 0]]); tools.build('rail', [[-100, 80], [100, 90]]);
    world.edit('Place', () => { let x = -100; for (const cat of [...catalog.keys()].slice(0, 12)) world.add({ cat, x: x += 15, z: -60, h: 1 }); });
    const a = JSON.stringify(game.save()); game.load(JSON.parse(a)); const b = JSON.stringify(game.save());
    is(b, a, 'saved twice'); is(game.actors.size, 12, 'things'); is(game.network.tracks.size, 2, 'lines');
  },
  'a lorry drives round and round': () => {
    const { world, tools, catalog } = game, ring = Array.from({ length: 12 }, (_, i) => [70 * Math.cos(i * Math.PI / 6), 70 * Math.sin(i * Math.PI / 6)]);
    tools.build('road', ring, true);
    const { id } = world.edit('Place', () => world.add({ cat: [...catalog.values()].find((e) => e.brain === 'road').id, x: 70, z: 0, h: Math.PI / 2 })), actor = game.actors.get(id);
    let turned = 0, last = Math.atan2(actor.z, actor.x);
    for (let i = 0; i < 500; i++) {
      run(0.4);
      const a = Math.atan2(actor.z, actor.x), d = Math.atan2(Math.sin(a - last), Math.cos(a - last)), r = Math.hypot(actor.x, actor.z);
      turned += d; last = a;
      if (Math.abs(r - 70) > 12) throw new Error(`off the road: ${r.toFixed(1)} m from the middle`);
    }
    if (Math.abs(turned) < 2 * Math.PI) throw new Error(`only ${(turned * 57.3).toFixed(0)} degrees in 200 s`);
  },
  'a transporter turns on the spot, but not into a wall or a van': () => {
    const { world, tools, catalog } = game, put = (cat, x, z, h = 0) => game.actors.get(world.edit('Place', () => world.add({ cat, x, z, h })).id);
    const turn = (a) => { let done; a.brain.run = (function* (brain) { done = yield* brain.spin(a.h + Math.PI); for (;;) yield; })(a.brain); return () => done; };
    for (const [i, { id }] of [...catalog.values()].filter((e) => e.spins).entries()) {
      const a = put(id, 0, i * 45 - 90), { min, max } = a.mover.units[0], middle = () => [a.x + Math.cos(a.h) * (min + max) / 2, a.z - Math.sin(a.h) * (min + max) / 2], [x, z] = middle(), done = turn(a);
      let off = 0;
      for (let k = 0; k < 200 && !done(); k++) { run(0.4); const [u, v] = middle(); off = Math.max(off, Math.hypot(u - x, v - z)); }
      is(done(), true, id); is(Math.cos(a.h) < -0.999, true, `${id} faces the other way`); is(off < 0.01, true, `${id} stays where it is`);
    }
    is(game.actors.size > 3, true, 'transporters'); empty();
    tools.build('fence', [[-20, -4], [20, -4]]); let a = put('spmt', 0, 0), done = turn(a); run(4); is(done(), false, 'beside a fence'); is(a.h, 0, 'heading');
    empty(); a = put('spmt', 0, 0); const van = put('van', 0, 5); van.brain.run = (function* () { for (;;) yield; })(); done = turn(a); run(40); is(done(), false, 'beside a van'); is(a.h, 0, 'heading');
  },
  'a path is driven to its very end': () => {
    const { mover } = game.actors.get(game.world.edit('Place', () => game.world.add({ cat: 'van', x: 0, z: 0, h: 0 })).id);
    mover.follow([[60, 0]]); mover.s = mover.points.at(-1)[2] - 5e-7;                // what rounding may leave
    for (let i = 0; i < 20; i++) mover.drive(0.1, 5);
    is(mover.done, true, 'done');
  },
  'under a bridge it stays under the bridge': () => {
    const { world, tools } = game, at = { x: 0, z: 2.5, h: 0 };
    tools.build('road', [[-100, 0], [100, 0]]); tools.build('road', [[0, -200], [0, 200]], false, 8);
    const [low, high] = [game.ground(0, 2.5, 0), game.ground(0, 2.5)];
    is(high - low > 4, true, 'a bridge');
    const { id } = world.edit('Place', () => world.add({ cat: 'van', x: -60, z: 2.5, h: 0 })), van = () => game.actors.get(id), level = (what) => is(Math.abs(van().y - low) < 1, true, what);
    van().moveTo(at.x, at.z, at.h, low); level('put there');
    tools.park(van()); level('parked'); world.undo(); level('undone');
    van().moveTo(at.x, at.z, at.h, low); game.load(JSON.parse(JSON.stringify(game.save()))); level('loaded');
  },
  'vehicles wait clear of the train, also where the road bends': () => {
    const { world, tools } = game;
    tools.build('road', Array.from({ length: 12 }, (_, i) => [55 * Math.cos(i * Math.PI / 6), 55 * Math.sin(i * Math.PI / 6)]), true);
    tools.build('rail', [[-250, 30], [250, 30]]);
    world.edit('Place', () => {
      for (let i = 0; i < 6; i++) world.add({ cat: i % 2 ? 'van' : 'semi-container', x: 55 * Math.cos(i), z: 55 * Math.sin(i), h: -i - Math.PI / 2 });
      world.add({ cat: 'loco-diesel', x: -150, z: 30, h: 0 });
      for (let i = 1; i < 5; i++) world.add({ cat: 'wagon-container', x: -150 - 18 * i, z: 30, h: 0 });
    });
    let nearest = Infinity;                                                          // corner of a bumper to the middle of the railway
    for (let i = 0; i < 900; i++) {
      run(0.4);
      for (const a of game.actors.values()) if (a.entry.brain === 'road') {
        if (a.brain.halted && a.mover.speed < 0.1) {
          const [, z] = a.mover.front, { nose, width } = a.mover;
          for (const side of [-0.5, 0.5]) nearest = Math.min(nearest, Math.abs(z - Math.sin(a.h) * nose - Math.cos(a.h) * side * width - 30));
        }
        for (const { cars } of game.trains.trains) for (const { actor } of cars) if (Math.abs(actor.x - a.x) < 40) a.mover.discs((x, z, r) => actor.mover?.discs((u, v, q) => { if (Math.hypot(u - x, v - z) < r + q - 0.5) throw new Error(`${a.entry.id} in ${actor.entry.id} at ${x.toFixed()}, ${z.toFixed()}`); }));
      }
    }
    if (!(nearest > 3 && nearest < 12)) throw new Error(`waits ${nearest.toFixed(1)} m from the railway`);
  },
  'a flooded pit is left': () => {
    const { world } = game;
    world.edit('dig', () => { world.sculpt(-60, -40, 10, 40, () => -12); world.sculpt(20, -40, 60, 40, () => -10, () => true); });
    world.edit('Place', () => { for (const [i, cat] of ['haul-100', 'excavator-mining', 'dozer-large'].entries()) world.add({ cat, x: -45 + 22 * i, z: 0, h: 0 }); });
    run(2); world.edit('dig', () => world.sculpt(0, -4, 30, 4, () => -6)); run(60);
    for (const a of game.actors.values()) is(a.y > -2.5, true, `${a.entry.id} on dry land`);
  },
  'everything in the catalogue can be put down and left alone for a minute': () => {
    const { world, tools, catalog, kit } = game, EDGE = 250, sizes = new Map();
    for (const e of catalog.values()) { const { min, max } = kit.item(e.item); sizes.set(e, Math.max(8, 2 * Math.hypot(Math.max(-min[0], max[0]), Math.max(-min[2], max[2])))); }
    let placed = 0;
    for (const on of ['land', 'water', 'rail']) {
      const left = [...catalog.values()].filter((e) => (e.on === 'water' || e.on === 'rail' ? e.on : 'land') === on).sort((a, b) => sizes.get(a) - sizes.get(b));
      while (left.length) {                                 // a world full of them, in rows
        empty();
        if (on === 'water') world.edit('Sea', () => world.sculpt(-256, -256, 256, 256, () => -14, () => true));
        let x = -EDGE, z = -EDGE, deep = 0;
        for (const e of left.slice()) {
          const s = on === 'rail' ? Math.max(12, sizes.get(e)) : sizes.get(e);
          if (x + s > EDGE) { x = -EDGE; z += deep; deep = 0; }
          if (z + (on === 'rail' ? 12 : s) > EDGE && x + z > -2 * EDGE) break;
          if (on === 'rail' && x === -EDGE) tools.build('rail', [[-EDGE, z + 6], [EDGE, z + 6]]);
          const spot = { x: x + s / 2, z: z + (on === 'rail' ? 6 : s / 2), h: 0 };
          try { world.edit('Place', () => world.add({ cat: e.id, ...spot })); } catch (error) { throw new Error(`placing ${e.id}: ${error.stack}`); }
          x += s; deep = Math.max(deep, on === 'rail' ? 12 : s);
          left.shift(); placed++;
        }
        run(60);
        for (const a of game.actors.values()) if (![a.x, a.y, a.z, a.h].every(Number.isFinite)) throw new Error(`${a.entry.id} is nowhere`);
      }
    }
    is(placed, catalog.size, 'placed');
  },

  'the land stays under the hand': () => {
    const { world, view, tools } = game, on = (p) => { p = p.clone().project(view.camera); return [(p.x + 1) / 2 * view.width, (1 - p.y) / 2 * view.height]; };
    world.edit('hill', () => world.sculpt(-60, -60, 60, 60, (x, z) => 15 * Math.max(0, 1 - Math.hypot(x, z) / 50)));
    for (const azimuth of [0.8, 2.4, 4.5]) {
      view.set({ x: 30, z: 20, mpp: 0.5, azimuth }); run(4);
      let p = game.groundAt(100, 60);
      tools.down(100, 60, 0); for (let i = 1; i <= 5; i++) tools.move(100 + 20 * i, 60 + 10 * i); tools.up(); run(8);
      let [x, y] = on(p);
      if (Math.hypot(x - 200, y - 110) > 12) throw new Error(`dragged to 200, 110 but is at ${x.toFixed()}, ${y.toFixed()}`);
      p = game.groundAt(80, 140); view.zoom(0.4, p); run(8); [x, y] = on(p);
      if (Math.hypot(x - 80, y - 140) > 8) throw new Error(`zoomed at 80, 140 but is at ${x.toFixed()}, ${y.toFixed()}`);
    }
  },
  'a thing is put down exactly as it is held, also right after a turn': () => {
    const { view, tools, catalog } = game;
    view.set({ x: 0, z: 0, mpp: 0.2 }); run(4);
    tools.use({ kind: 'place', entry: catalog.get('warehouse') });
    tools.move(200, 150); game.frame(1 / 60); tools.rotate(Math.PI / 4); tools.rotate(Math.PI / 4); tools.down(200, 150, 0); tools.up();
    tools.use(null);
    is([...game.actors.values()][0].h.toFixed(3), '1.571', 'heading');
  },
  'rows, straight roads, and trees that make room': () => {
    const { world, view, tools, catalog } = game, v = view.camera.position.clone();
    view.set({ x: 0, z: 0, mpp: 0.2 }); run(4);
    const at = (x, z) => { v.set(x, 0, z).project(view.camera); return [(v.x + 1) / 2 * view.width, (1 - v.y) / 2 * view.height]; };
    const press = (...points) => { points.forEach((p, i) => { tools.move(...at(...p), {}); game.frame(1 / 60); if (!i) tools.down(...at(...p), 0, {}); }); tools.up(); };
    const things = (re) => [...world.objects.values()].filter((o) => re.test(o.cat));
    world.edit('Plant', () => { for (const x of [-40, 0, 40]) world.add({ cat: 'tree-birch', x, z: 40 }); });
    tools.use({ kind: 'line', type: 'road' });
    for (const p of [[-60, 40], [60, 41], [59, -30]]) press(p);
    tools.finishLine(); tools.use(null);
    const [road] = world.lines.values(), track = game.network.tracks.get(road.id);
    is(road.points.map((p) => p.slice(0, 2).map(Math.round).join()).join(' '), '-60,40 60,40 60,-30', 'corners'); is(track.nearest(0, 40).d < 0.01, true, 'straight');
    is(things(/tree/).length, 0, 'trees on the road'); world.undo(); is(things(/tree/).length, 3, 'undo');
    tools.use({ kind: 'place', entry: catalog.get('cargo-container-40'), turn: 0 });
    press([0, 0], [0, 6], [0, 11.3]);
    const row = things(/container/).map((o) => o.z).sort((a, b) => a - b);
    is(row.length, 5, 'containers in a row'); is(row.every((z, i) => !i || Math.abs(z - row[i - 1] - 2.8) < 0.2), true, 'evenly');
    press([20, 1]); press([20.5, 3]);                                                // the second would stand in the first
    const [a, b] = things(/container/).slice(-2);
    is(Math.abs(b.z - a.z) > 2.4 || (b.y ?? 0) > 2.4, true, 'beside or on top'); is(b.x.toFixed(2), a.x.toFixed(2), 'in line');
    tools.use(null); world.undo(); world.undo(); world.undo(); is(things(/container/).length, 0, 'a row is one step to undo');
  },
  'a line that is moved to and fro keeps its height': () => {
    const { world, view, tools, network } = game, v = view.camera.position.clone();
    const at = (x, y, z) => { v.set(x, y, z).project(view.camera); return [(v.x + 1) / 2 * view.width, (1 - v.y) / 2 * view.height]; };
    for (const [type, lift] of [['road', 0], ['rail', 0], ['road', 1.5]]) {
      empty(); view.set({ x: 0, z: 0, mpp: 0.6 }); run(1);
      tools.build(type, [[-70, 0], [0, 10], [70, 0]], false, lift);
      const middle = () => { const [t] = network.tracks.values(); return t.at(t.length / 2).y; }, before = middle();
      for (let i = 0; i < 6; i++) {
        const [t] = network.tracks.values(), [x, z, y] = t.spot(t.line.points.length - 1), p = at(x, y, z), q = at(x + (i % 2 ? -8 : 8), y, z);
        tools.move(...p, {}); game.frame(1 / 60); tools.down(...p, 0, {}); tools.move(...q, {}); game.frame(1 / 60); tools.move(...q, {}); tools.up(); run(0.4);
        is(network.tracks.values().next().value !== t, true, 'moved');
      }
      if (Math.abs(middle() - before) > 0.1) throw new Error(`${type}, lift ${lift}: from ${before} to ${middle()}`);
    }
  },
  'nobody backs onto a railway': () => {
    const { world, tools } = game;
    tools.build('rail', [[-100, 20], [100, 20]]);
    const { id } = world.edit('Place', () => world.add({ cat: 'loader-medium', x: 0, z: 0, h: Math.PI / 2 })), a = game.actors.get(id);
    a.brain.run = (function* (brain) { yield* brain.back(40); for (;;) yield; })(a.brain); run(20);
    is(a.z > 3 && a.z < 16, true, `backed to ${a.z.toFixed(1)}`);
  },
  'what stands on something comes down with it': () => {
    const { world, tools } = game, y = (o) => +game.actors.get(o.id).y.toFixed(1);
    const [a, b, c] = [0, 2.6, 5.2].map((up) => world.edit('Place', () => world.add({ cat: 'cargo-container-40', x: 0, z: 0, h: 0, ...(up && { y: up }) })));
    world.edit('dig', () => world.sculpt(-20, -20, 20, 20, () => -1)); run(1); is(y(c), 4.2, 'on dug land');
    world.undo(); run(1); is(y(c), 5.2, 'undone');
    tools.remove(game.actors.get(a.id)); is(y(b), 0, 'second'); is(y(c), 2.6, 'third');
    world.undo(); is(y(b), 2.6, 'second again'); is(y(c), 5.2, 'third again');
    for (const o of [b, c]) { game.select(game.actors.get(o.id)); tools.rotate(Math.PI / 4); }
    world.undo(); is(game.actors.get(b.id).h > 0.7, true, 'one undo turns back one thing');
    world.undo(); world.edit('Paint ground', () => world.paint(0, 0, 9, 9, (x, z, s) => s)); is(world.future.length, 2, 'redo after an edit without effect');
  },
  'ships and quay cranes find the quay from both sides': () => {
    const { world, tools, catalog } = game;
    world.edit('Sea', () => world.sculpt(-256, 34, 256, 256, () => -13, () => true));
    for (const id of ['sts', 'ship-container-feeder']) {
      const places = [20, 30, 33, 34, 35, 40, 55].map((z) => [0, 1.6].map((h) => { const s = tools.snap(catalog.get(id), 0, z, h); return `${Math.round(s.z)} ${id === 'sts' ? Math.round(s.h * 57.3) : Math.abs(Math.sin(s.h)) < 0.05}`; })).flat();
      is(new Set(places).size, 1, `${id}: ${places}`);
    }
  },
  'damaged saves leave the scene alone': () => {
    const { world } = game, good = JSON.parse(JSON.stringify(game.save()));
    world.edit('Place', () => world.add({ cat: 'van', x: 0, z: 0, h: 0 }));
    for (const wrong of [{ size: undefined }, { heights: 'x*9' }, { surface: '0*7' }, { version: 9 }]) {
      let refused = false;
      try { game.load({ ...good, ...wrong }); } catch { refused = true; }
      is(refused, true, JSON.stringify(wrong)); is(game.actors.size, 1, 'things');
    }
    game.load({ ...good, objects: [{ id: 1, cat: 'van', x: null, z: 0 }, { id: 2, cat: 'van', x: 5, z: 0, h: 0 }], lines: undefined });
    is(game.actors.size, 1, 'the good one of two');
  },
  'fences, gates and parking': () => {
    const { world, tools } = game;
    tools.build('fence', [[-15, -15], [15, -15], [15, 15], [-15, 15], [-15, -15]]);
    tools.build('road', [[-90, 40], [90, 40]]);
    for (const x of [-90, 90]) tools.build('road', [[x, 0], [x, 90]]);
    let inside, parked, lorry;
    world.edit('Place', () => {
      inside = world.add({ cat: 'pickup', x: 0, z: 0, h: 0 }).id;
      parked = world.add({ cat: 'van', x: 40, z: 0, h: 1, parked: true }).id;
      lorry = world.add({ cat: 'semi-container', x: -50, z: 38, h: 0 }).id;
      world.add({ cat: 'terminal-gate', x: 0, z: 40, h: 0 });
    });
    let through = 0, last = -50;
    for (let i = 0; i < 100; i++) {
      run(6);
      const { x, z } = game.actors.get(lorry), p = game.actors.get(inside);
      if (Math.sign(x) !== Math.sign(last)) through++;
      last = x;
      if (Math.max(Math.abs(p.x), Math.abs(p.z)) > 22) throw new Error('the pickup left its yard');
    }
    is(game.actors.get(parked).x, 40, 'the parked van');
    is(through > 0, true, 'a lorry through the gate');
    tools.park(game.actors.get(parked));
    run(60);
    is(game.actors.get(parked).x !== 40, true, 'the van drives on');
  },

  'the search finds what people mean': async () => {
    const { find } = await import('/src/ui/search.js'), choices = [...game.ui.bar.choices.values()], names = (q) => find(q, choices).map((c) => c.name);
    const house = names('house');
    is(house[0], 'House', 'first for house');
    for (const c of choices) if (/house/i.test(c.name)) is(house.includes(c.name), true, `house finds ${c.name}`);
    for (const [typed, wanted] of [['houses', 'Brick warehouses'], ['hosue', 'House'], ['wharehouse', 'Logistics warehouse'], ['digger', 'Mini excavator, 5 t'], ['the big crane', 'Tower crane, 40 m'], ['tree', 'Oak'], ['railway', 'Railway'], ['water', 'Water']]) is(names(typed).includes(wanted), true, `${typed} finds ${wanted}`);
    is(names('xyzzy').length, 0, 'nonsense');
  },
};

/** In the page: what the checks use. */
function installTools() {
  const { world } = game;
  Object.assign(game.settings, { speed: 4, dayLength: 0 });
  game.manual = true;
  Object.assign(window, {
    is(value, wanted, what) { if (value !== wanted) throw new Error(`${what}: ${String(value).slice(0, 80)}, not ${String(wanted).slice(0, 80)}`); },
    seeded: (s) => () => (s = (s * 16807) % 2147483647) / 2147483647,
    empty() { world.emit('unload'); world.reset(512); world.emit('load'); },
    /** Seconds of world time. */
    run(seconds) { for (let t = 0; t < seconds - 1e-6; t += 0.4) game.frame(0.1); },
  });
}

let failed = 0;
const errors = await play(async ({ evaluate }) => {
  await evaluate(installTools);
  for (const [name, check] of Object.entries(checks)) {
    const start = Date.now();
    const error = await evaluate(async (source) => { empty(); try { await (0, eval)(`(${source})`)(); } catch (e) { return e.stack; } }, check.toString());
    console.log(`${error ? 'FAILED' : 'ok    '} ${name} (${((Date.now() - start) / 1000).toFixed(1)} s)${error ? `\n${error}` : ''}`);
    if (error) failed++;
  }
}, { size: '320x200' });
for (const e of errors) { console.log(e); if (!e.startsWith('warn')) failed++; }
process.exit(failed ? 1 : 0);
