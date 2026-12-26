# Tiny Tonnage: design

A browser toy: build dioramas of industry, mining and ports out of the `mvk` kit, then lean back and watch the
little world work.  Tiny Glade for the commanding heights of the economy.

## What it should feel like

* **Clean, bright, fresh.** Shiny paint on clean machines, green grass, clear turquoise water, white concrete, blue
  sky.  The opposite of grimdark.  No rust, grime, soot stains or mud.
* **Earnest.** Not a kid's game and not ironic: it indulges the inner child who loves big trucks.  Real machines, real
  proportions, real names of machine types (never brand names, logos or recognisable trademarks).
* **No goals, no budget, no failure.** Nothing is ever refused with an error.  Every action is undoable and has a
  small satisfying response (settle, puff of dust, sound).
* **Tiny and time-lapsed.** The world runs at a small multiple of real time (default x4), which reads as small and cute
  and hides small physical simplifications.  Drone's-eye view: nearly isometric with a little perspective.
* **Busy, not simulated.** Machines do the minimum to look busy.  No logistics, no jobs, no requests.  Trucks drive
  around at random, cranes shuffle containers back and forth, excavators nibble at an unchanging face.
  A stuck machine may simply reappear somewhere else.

## Units and axes

Metres, seconds, radians in code unless a name says otherwise (joint values are degrees, as in the kit).
three.js axes: y up.  A model faces local +X; its left is -Z.  Heading h: forward = (cos h, 0, -sin h),
`object.rotation.y = h`.  (Kit / Blender axes: x forward, y left, z up.  The exporter converts.)

## Water

Water is where the player put it.  The water tool (and the presets, and `b.water` in tools/scene.mjs) digs and marks cells as springs; all
other digging is dry, down to `FLOOR` (-40 m).  A cell with a corner below `SEA` (-2 m) is flooded if it hangs together with a spring over
edges that dip below `SEA`.  So dig a pit through to the sea and it fills; dam the gap and it is dry again; ground that is filled in is no spring
any more.  Never compare a height with `SEA` to find out if something is wet: ask `world.wet(x, z)`, `world.waterAt(x, z)` (`SEA` in the
water and on the shore beside it, else -Infinity) or `world.top(x, z)` (what one sees from above).  The rise and fall in a pit is only for
show (`terrain.flood`): the world changes at once.

What belongs on land but is let go over water goes to the nearest shore; a building stays and gets a small island.

Quarry terraces: the brush is the floor of the pit, benches of 5 m rise round it.  Hold still to go a bench deeper, move on to make it
longer; as a rectangle it is the rim.  A haul road drawn down into it cuts its own ramp.

## Pipeline

    mvk/**.py  --export_game.py-->  out/game/kit.json + kit.bin  --vite-->  game/
    game/catalog/*.json   which items the game has, how they are grouped, painted and driven

`export_game.py -- --check game/catalog/x.json` builds one catalogue file and reports mistakes without writing.

## Catalogue entry  (game/catalog/<family>.json is a list of these)

    { "id": "haul-240", "group": "mining", "name": "Haul truck, 240 t", "item": "V.HaulTruck(load=1)",
      "brain": "haul", "speed": 11, "radius": 14, "paints": ["machine-yellow", "machine-white"] }

| field | |
|---|---|
| `id` | unique, short, stable: saves refer to it |
| `group` | tray it appears in, see below |
| `name` | what the player reads: sentence case, short, no brand names |
| `item` | kit item spec, as for preview.py.  Only literals and bare words as arguments |
| `uses` | optional extra kit items that the behaviour needs (e.g. a load) |
| `on` | `land` (default), `water`, `rail`, `any` |
| `brain` | behaviour, see below; default `static` |
| `speed`, `radius` | real cruising speed in m/s and turning radius in m, for things that drive |
| `spins` | true for wheeled machines whose axles all steer (transporters): they turn on the spot where there is room.  Tracked ones do so anyway |
| `paints` | names of colour schemes from game/src/palette.js; the first is the default |
| `variants` | optional list of further item specs that look different; one is picked at random when placed (trees, rocks) |
| `scatter` | optional metres: dragging places many, about this far apart (trees, rocks, cones) |

Groups, in bar order: `road` (lorries), `service` (vans, cars, buses, special trucks), `earth` (earthmoving),
`mining`, `crane`, `port` (container and terminal machines), `bulk` (stackers, ship loaders, bucket wheels), `rail`,
`ship`, `works` (factories, workshops, offices), `plant` (process plant, tanks, silos, power), `mine` (mine and
quarry buildings), `dock` (harbour structures), `cargo` (containers, loads, stockpiles), `yard` (small props, people, signs, lights),
`nature`.  The tools for land, water, roads, rails and fences are not catalogue items.

## Colour

The kit has flat material slots, no textures.  A model instance has a scheme of four colours:

* `paint`  cabs, hoods, machine bodies, walls of buildings (kit material `body` by default)
* `body`   what a vehicle carries or works with: tipper bodies, tanks, box bodies, drums
* `frame`  road chassis, axles, crawler frames, bogies
* `trim`   kit material `trim`: doors, stripes, window frames

The part that owns the geometry decides between the first three (ZONES in export_game.py).  All other kit materials
(`glass accent dark metal white red brick roof timber leaf leaf2 flower bark rock concrete terrain water cargo hivis
skin lens beacon`) have fixed colours in the game.  `lens` glows at night, `beacon` flashes, building `glass` lights
up at night.  So author buildings with `body` walls, `trim` details, `white`, `roof`, `glass`.

## Rig records  (what the game can move)

A joint is an empty made with `b.joint(name, kind, at=, rot=, parent=, min=, max=, rate=)`; geometry and instances are
parented to it.  Kinds: `yaw` `pitch` `roll` (degrees) and `forward` `left` `up` (metres).  Rams use the two-part
`b.aimed(...)` like `arms._cylinder`; ropes `b.aimed(..., stretch=True)`.  Joints may be nested and may be made inside
sub-assemblies; the game flattens an item into one tree, so **names must be unique in the finished machine**.
Wheels (`P.Wheel.*` instances) and steering knuckles (`knuckle_*` empties) are found automatically; do not rig them.
A rigged item in its default pose must look exactly as it did before it was rigged.

The behaviours look joints up **by these names**.  Use them exactly; leave out what the machine does not have:

| joint | kind | machine |
|---|---|---|
| `slew` | yaw | cranes, shovels, handlers, stackers, bucket wheels (existing backhoes call it `turret`: keep) |
| `boom`, `stick`, `bucket` | pitch | excavators (`elbow` solver: keep), hydraulic and rope shovels, handlers, cranes (`boom` = luffing) |
| `crowd` | forward | rope shovel handle |
| `extend` | forward | telescopic booms (moving sections; may be `extend`, `extend2`) |
| `hoist` | up | hook block, grab or spreader hanging on ropes; ropes are `aimed(stretch=True)` |
| `trolley` | forward | gantry cranes |
| `lift` | pitch, or up on forklift and straddle | loader arms, dozer / grader blade, forklift carriage |
| `tilt` | pitch | loader bucket, tipping body (hinge at the rear; + raises the front of the body: use whichever sign `pitch` gives and state min / max so that the working range is right) |
| `waist` | yaw | articulated steer: everything in front of the hinge is under the root, the rear unit under `waist` |
| `hitch`, `hitch2`, `hitch3` | yaw | trailers, counted from the front; each at its coupling point |
| `drum` | roll or pitch | concrete mixer drum, roller drums (no limits) |
| `wheel` | pitch | bucket wheel, turbine rotor (no limits; along its axle) |
| `blade` | yaw | grader blade |
| `mast` | pitch or yaw | drill mast, turbine nacelle |
| `drill` | up | drill string |
| `ripper` | pitch | dozer |
| `doors`, `ramp`, `fan`, `arm`, `cannon` | any | anything else worth moving; keep to one word |

Records without a joint: `b.rig(b.empty("tip", ...), name="tip")` marks a point the behaviour needs:
`tip` (bucket teeth, blade edge, crane hook seat, end of a stacker boom), `load` (where a carried load sits), `smoke`
(outlet of a stack, chimney, cooling tower or exhaust; add `rate=` 0.2 small exhaust .. 3 cooling tower),
`spark`, `flame`, `spray`, `dust` (particles there), `flag`.  Several of one kind: smoke, smoke2, smoke3 ...

Something a machine carries that can be put down (container on a spreader, bale on forks) is an instance rigged with
`b.rig(b.add(...), name="cargo")` under the joint that lifts it.  The game hides and shows it.  Heaps in tipping bodies:
name the object `heap` in the same way.

## Behaviours ("brain")

`road` lorries, vans, cars, buses: follow roads, otherwise wander on hard ground.  `haul` haul trucks, dumpers: wander
on open ground, stop and tip now and then.  Haul roads are for site traffic: public vehicles keep off them, and site vehicles
keep to them while there is one near home; nobody crosses a road or railway to wander.  `loader`, `dozer`, `grader`, `roller` / `paver`: short work cycles near where they
were put.  `digger` excavators, shovels, material handlers: dig, swing, dump, shuffle.  `lift` forklifts, reach stackers: a small yard of their own, and boxes nearby;
`straddle`; `gantry` STS / RTG / RMG; `crane` anything that slews and hoists; `boom` stackers, reclaimers, bucket wheels,
ship loaders; `drill`; `train`; `boat` small craft that roam; `ship` big ships, mostly moored; `walker` people;
`spin` turns limitless joints for ever and
moves limited ones to and fro; `stack` (never named in the catalogue: `makeBrain` picks it) container stacks whose boxes
cranes may shuffle; `gate` barriers; `vane` flags and windsocks; `wave`; `static`.

## The code  (game/src)

Vanilla ES modules, three.js, no other runtime dependency.  Read the header comment of a file before using it.

| File | Holds |
|---|---|
| `game.js` | `Game`: owns everything, the clock, picking, save/load, screenshot; list of events and settings at the top |
| `world.js` | the document: land, water, objects, lines, undo.  Change it only through `world.edit(label, fn)`; `evened(fn)` antialiases cuts that run askew to the grid |
| `cargo.js` | containers that are really there: holds of ships, yards and stacks as columns of boxes, which cranes and carriers move |
| `quay.js` | straight quay walls, and where ships and quay cranes snap to |
| `tools.js` | what the pointer does: place, pick up, shape land, paint, draw lines, erase |
| `align.js` | where still things would rather stand: beside or on top of their like, square with a road, across a track; rows |
| `input.js` | mouse, touch, keys |
| `actor.js` | one object in the world: `obj` (document), `entry` (catalogue), `model`, `brain`, `mover`, x y z h pitch roll |
| `model.js`, `rig.js`, `kit.js` | an item's nodes, joints, points, lamps; joints (`set aim step reach at`); one BatchedMesh for all geometry |
| `palette.js`, `util.js` | the colour schemes; small helpers, `Emitter`, what is kept in localStorage |
| `footprint.js` | 1 m occupancy grid and top heights of an item; `Floors`: how high low slabs lie above the land (`game.footing` is what wheels and feet stand on) |
| `nav.js` | clearance grids for land and sea, `kind` (surface, or ROAD, RAIL, HAUL), zones (for any radius) and plots, A*, `somewhere()`; rebuilt at most four times a second under a brush |
| `network.js` | roads, rails and all other lines: `Track` (curve), graphs of nodes and edges, laying a line into the land |
| `mover.js` | rolls a wheeled or tracked machine along a path: steering, articulation, trailers, slopes, reversing |
| `trains.js` | coupling, driving and routes of trains; level crossings (`game.trains.crossings`, `closed`) |
| `traffic.js` | where machines are, for each other |
| `brains/*` | behaviours, registered in `brains/index.js` |
| `render/pipeline.js` | the renderer: g-buffer, AO, outline at steps in depth (`outline`, 0 to 1), lamps, overlay, bloom (`glow`: threshold falls at night), tone, tilt shift |
| `render/terrain.js`, `sky.js`, `view.js` | land and water; sun, moon, backdrop and how fast the hour runs (slower at dawn and dusk); camera |
| `render/noise.js`, `grass.js`, `clouds.js` | the noise texture behind all ground detail; tufts and flowers in close views; cloud shadows, and puffs above and behind the slab, never below it |
| `render/lines.js` | what roads, rails and bridges look like, previews of strokes and brushes |
| `render/soup.js` | a growing mesh for things generated in code: profiles swept along a line, boxes, bars, pipes |
| `ui/`, `audio/`, `fx/` | each has an `index.js` that exports `install(game)`, called once at the start |

Rendering rules
- Opaque things go into `game.scene`.  Their material must go through `withGBuffer(material)` once.  Things made from the
  kit use `kit.instance(geometry, scheme)`; many small things of one kind use one InstancedMesh.
- Transparent things (smoke, ghosts, outlines, wakes) go into `game.pipeline.overlay`.  There is no depth buffer there:
  their shaders include `OVERLAY_GLSL` and `overlayUniforms` and fade with `visibility(position, soft)`.
- Colours are linear in shaders; the last pass does tone mapping and sRGB.
- Budget: 60 fps at 2560 x 1600 on an M1 with 300 machines and 1000 props: 4 ms of script per frame, and under 60 draw calls.
  No allocation per actor per frame that can be avoided.

Rules for brains
- World time only: `step(dt)`, never `performance.now()` or timers.  Steps are at most 0.05 s.
- Set `brain.still = true` when nothing will change without an outside event, false otherwise.
- Never throw, and never get stuck for more than a minute: jumping somewhere else is allowed as a last resort.  A machine that has
  nothing to do, or cannot get at its work just now, waits where it is and tries something else; it does not hop for that.
- `actor.y` says on which level it is: pass it on to `game.ground(x, z, y)` and `mover.place(x, z, h, y)`, or it ends up on top of the bridge.
- Who gives way: whoever comes from beside the road, else the younger (`#yields` in driver.js).  On a road stop at the gates of
  road.js; across country ask `game.trains.danger()` before a railway.
- Searches (`nav.path`, `nav.somewhere`) only when `game.budget()` is true.
- An object with `parked: true` (K, or the card) has no brain and stays where it is; scene scripts pass it to `place()`.
- State that must survive a save: `brain.state()` returns small plain JSON, saved as `obj.state`; the constructor reads
  `actor.obj.state` back.  Poses of movers are saved without this.
- Emit `game.emit('dump' | 'dig' | 'clank' | 'horn', actor)` at the right moments; audio and fx listen.

Trying things
- `npm test` (tools/test.mjs, some seconds): water, undo, saving, damaged saves, driving, bridges, level crossings, a flooded pit, rows and lines, stacking, quays, fences, gates, parking, a minute with everything in the catalogue.
- `node tools/play.mjs script.mjs` (from game/) runs the game headless with the current files and takes screenshots.  Read its
  header.  Put your scripts and pictures in the scratch directory, not in the project, unless a script is worth keeping as a test.
- `node tools/scene.mjs name` (from game/) builds an example diorama from `scenes/source/name.js`; `--shots DIR` adds pictures by day, by night, from above and after some minutes.
- `blender -b --factory-startup -P export_game.py` (from the root) writes the kit to `out/game`; only the owner of the kit runs it.

## Notes from the kit engineers for whoever writes or tests a brain

- Joint records may carry `follow: name, ratio: k`: that joint's value is always k x the value of the named joint (rig.js does it).
  `turret` is an alias of `slew`.  Gantries call the hoist joint `spreader` and the box `container`; yard gantries' trolleys
  are of kind `left`; the solver key `travel` says which way a gantry runs (`left` for STS, `forward` for RTG / RMG).
- STS: while `boom` is raised by more than 1 degree keep `trolley` <= gauge / 2 - 6.
- A `horizon` helper node without geometry lies 10-20 km ahead of some cranes: leave nodes without geometry out of all bounds.
- Limitless joints named fan, fan2.., wheel, wheel2, drum, arm turn for ever at the record's `rate` whatever their kind (wind
  turbines are `roll`, along +X); `wheel2` turns opposite to `wheel` on the headframe.  Sweepers' brooms too, while driving.
  The `fan` of yard-flag and yard-windsock is the wind direction: sway it, do not spin it.
- Barriers (works-gate, terminal-gate*): arm, arm2.. pitch, 0 down, 80 open.  Trucks should find them open.  works-gate-open stays at 0.
- workshop-crane has trolley + hoist without travel; dock-linkspan `ramp` (-3.5..5) and dock-slipway `trolley` (0..17) move slowly
  to and fro; blast-furnace `skip` and `skip2` run in opposition (8..48.3 m, sum 56.3, 3 m/s with a pause at the ends).
- dock-drydock's crane has no boom and a short hoist range.  fire-ladder-working needs extend, extend2, extend3 equal;
  concrete-pump-working has no hoist; both stay parked while they work.
- An item with the sockets ramp_foot, ramp_head and tip (mine-crusher) is where haul trucks nearby tip: they need about 35 m of free
  ground before or beside the foot of the ramp.  A crane with a joint `grab` (min open, max closed; `cargo` = what it holds) works from
  open holds (faces of the material `cargo`) or heaps to things with `hopper` or `pile` in their id.  A ship's own cranes block its way.
- Backhoe loader: raise the arms before dumping.  Telehandler: raise the boom before extending or tilting forward.
- `lift` sign differs per machine: read min / max / rest.  `heap` may be absent.  The rest value of a blade is "down".
- Material handlers have no bucket (joint `grab`, or nothing on the magnet); rope shovels have stick + crowd + doors.  Keep `tip`
  above the ground by sampling it: joint limits alone do not.
- Drill (blasthole): lower `jacks` to -0.4, `drill` 0..-7 and back, `jacks` to 0 before driving.  The truck auger's range is 1.2..7.9.
- water-cart has points spray, spray2, spray3 and a `cannon` yaw joint to use while driving.
- Workers: arm_l and arm_r may be absent (barrow).  Waving worker: `arm` between -25 and 20.
- Flags: only poles are modelled; the game draws cloth at the points flag, flag2, flag3.  Pylons: wires between points wire1..wire6,
  substations wire1..wire3.
