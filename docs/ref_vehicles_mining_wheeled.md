MINING_WHEELED family: review fixes applied. All 14 show configs plus 9 extra configs (default and extreme poses) build without errors and were checked on their sheets; the worst case is 11 424 tris against the 20 000 budget.

Files: /Users/antony/projects/modular-vehicles/mvk/parts/artic.py, /Users/antony/projects/modular-vehicles/mvk/vehicles/mining.py. Sheets are in /Users/antony/projects/modular-vehicles/out/previews/. Registry names are unchanged; one part was added (P.Counterweight.Tail).

## What was done against the review

- **Grader blade position (major): fixed.** The circle now sits 3.07 s behind the front axle (vehicle sockets: blade x=2.07, axle_front x=5.10). Saddle and gooseneck apex moved with it, so the lift rams are vertical.
- **Grader ladders: not placed where the reviewer suggested.** xc0+0.4 is inside the front tandem tyre; they are just ahead of that tyre instead, starting at 0.75 s so the blade passes underneath.
- **Grader limits:** blade_angle is clamped to +-45 (not +-50) and steer to +-30.
- **Surface miner scale (major): rebuilt as 4200 SM class.** Deck 3.8, 15 m hull with a deep drum belly, 5.0 x 1.4 x 1.0 crawlers, about 1.15 m of column showing with sleeves capped above the deck, cab on a 0.6 plinth (roof 6.7).
- **Surface miner king post (major): fixed.** Slew axis is now 1.8 m behind the stern and the king post rides the slewing cradle behind the chute. Sheets at slew +90 / boom 25 and slew -90 / boom 5 show it clear of the hull.
- **Loader counterweight (major): fixed with a new part.** P.Counterweight has no colour parameter, so I added body-coloured P.Counterweight.Tail, width min(track, 2.0 s), under a hood that now runs back to the tail grille, with tail lights.
- **Reuse (major): mostly done.**
  - Ladders, exhaust stacks and side tanks in the loader-rear, ADT-front and grader frames are now P.Ladder / P.Exhaust.Stack / P.Tank.Fuel(rect) instances.
  - One shared `_hood()` replaces the three copies.
  - The miner uses P.Chute.Transfer, P.Mast.AFrame and 4 x P.Stay.Rope via `stay_between`.
  - ADT hoists are P.Ram.Hydraulic instances; the private `bodies._tele_ram` import is gone.
  - Still glue: air pre-cleaners, the miner's conveyor cradle, steering rams, grader lift/shift rams.
- **Wheel dozer class: fixed.** New `size` parameter: '834' (default, the old geometry) and '844' (11.06 L, cab roof 5.25, 3.0 m tyres, 5.4 x 2.1 blade).
- **Steer clearance:** loader and dozer are clamped to +-37; the rear platform's front corner is chamfered and the tank pulled back.
- **ADT:** full-width nose with cheek pods and headlights, 2.9 m chamfered bumper, 11.21 L, fat hoists (r=0.14), mud-flap brackets now attached to the rail tails.
- **777:** 10.38 x 6.45 x 5.20 empty. I also lowered the deck (3.85) and cab scale (0.86), because with the lower canopy the cab roof poked through.
- **966:** 1.75 x 0.67 tyres, cab sunk 0.3 s, shorter rear overhang: 9.12 x 3.33 x 3.55.
- **966 hood: not widened.** At 0.95 s it would cut into the rear tyres.
- **988 cab:** roof is now 4.15 (was about 4.6).
- **Grader details:** push block is 0.8 s x 0.6 s and dark. Lift now solves pitch and roll about the nose ball so both edge ends sit at `lift`; the 'blade' socket z equals lift.
- **Miner art direction:** conveyor cover, side grilles, walkway brackets, chamfered bow, track_y 1.85, ladders moved to the walkway front ends.
- **V.Scraper: not built** (optional in the brief).

Known leftovers:
- Grader at blade_angle 45 with shift 0.8: the blade heel overlaps the ladder in plan and clears it only vertically when lift is about 0.
- The 24 grader's ripper is still an instance scaled 1.4.
- Loader and dozer at steer 37: the rear platform corner and front fender heel look touching in top view.

## Reference

All vehicles: origin on the ground at the vehicle centre, +X front. Sizes are L x W x H in metres.

### Parts (mvk/parts/artic.py)

**P.Counterweight.Tail** — `counterweight_tail(length=0.8, width=2.0, height=0.9, lights=True)` (new)
- Origin: bottom-face centre; +X bolts to the machine.
- Sockets: top, front, rear (tow pin, rot 180). 88 tris.

**P.Frame.Articulated.Front** — `frame_articulated_front(scale=1.0, axle_x=1.65, tyre_d=1.9, tyre_w=0.75, track=2.4, pivot_z=None, fenders=True)` (unchanged)
- Origin: articulation axis on the ground, extends +X. 2.55 x 3.03 x 1.94 at defaults.
- Sockets: hitch, axle, arm_pivot, ram_lift_base_l/_r, ram_tilt_base, steer_l/_r, light_l/_r.

**P.Frame.Articulated.Rear** — `frame_articulated_rear(scale=1.0, axle_x=1.65, tyre_d=1.9, tyre_w=0.75, track=2.4, overhang=2.2, cab_z=None)`
- Origin: articulation axis on the ground, extends -X. 4.19 x 3.15 x 3.09 at defaults; 6.95 x 4.75 x 5.19 at scale 1.6.
- cab_z None: sunk 0.3 s at scale 1; 1.85 at scale 1.3; 3.26 at scale 1.6.
- Sockets: hitch, axle, cab, steer_l/_r, hood, exhaust (stack tip), rear (tow pin on the counterweight, rot 180).
- Reuses: P.Counterweight.Tail, P.Exhaust.Stack, 2 x P.Tank.Fuel(rect), 2 x P.Ladder.

**P.Frame.ADT.Front** — `frame_adt_front(axle_x=1.6, nose=3.45, tyre_d=1.9, tyre_w=0.75, track=2.65)`
- Origin: articulation axis on the ground, extends +X. 5.30 x 3.40 x 3.19 (z 0.45..3.64).
- Sockets: hitch (z 1.2), axle, cab (z 1.5), steer_l/_r, front, exhaust, hood.
- Reuses: P.Exhaust.Stack, 2 x P.Tank.Fuel, 2 x P.Ladder.

**P.Frame.ADT.Rear** — `frame_adt_rear(axle_mid=2.85, axle_spacing=1.9, hinge_x=None, hinge_z=1.83, hoist_y=1.34, tyre_d=1.9, tyre_w=0.75, track=2.65)`
- Origin: articulation axis on the ground, extends -X. 6.09 x 3.30 x 1.45.
- Sockets: hitch, axle_mid, axle_rear, hinge, hoist_l/_r, steer_l/_r, rear.

**P.Frame.SurfaceMiner** — `frame_surface_miner(length=15.0, drum_w=4.2, drum_d=1.8, deck_z=3.8, track_x=4.5, track_y=1.85, track_h=1.4, slew_z=1.3, chute_w=1.7, chute_drop=1.3)`
- Origin: ground under the drum axis. 17.81 x 6.58 x 4.63 (x -10.25..7.56).
- Sockets:
  - drum, leg_fl / leg_fr / leg_rl / leg_rr (ground points), deck
  - cab (plinth top, z 4.4), house (-2.2, 0, 3.86; room for 6.0 x 2.9)
  - slew (-9.3, 0, 1.3)
  - chute (inlet of a P.Chute.Transfer(w=chute_w, drop=chute_drop), rot 180; its outlet lands on the slew axis at slew_z+1.8)
  - walk_l / walk_r (rear ends of the walkways)
  - ladder_l / ladder_r (walkway front ends at z 0.5, facing +X)
- 1 872 tris.

**P.Frame.Grader** — `frame_grader(scale=1.0, wheelbase=7.0, tandem=1.85, tyre_d=1.6, tyre_w=0.6, width=3.1, blade_base=None)`
- blade_base = front axle to circle; None = 3.07 s.
- Origin: ground at the tandem centre. 10.0 x 2.84 x 2.71.
- Sockets: wheel_l1 / l2 / r1 / r2 / fl / fr (hub flange faces), cab, drawbar (ball), circle, lift_l/_r, ripper, front, exhaust.
- Reuses: P.Exhaust.Stack, 2 x P.Tank.Fuel, 2 x P.Ladder.

**P.Blade.Grader** — `blade_grader(width=4.9, scale=1.0, drawbar=2.72, drop=1.38, angle=25.0, shift=0.0)`
- Origin: drawbar ball joint; runs -X.
- Sockets: lift_l/_r, circle, edge, edge_l, edge_r (new), shift.

### Vehicles (mvk/vehicles/mining.py)

**V.HaulTruck** — `haul_truck(size="793", tilt=0, load=0, steer=0)`
- '793': 13.84 x 7.60 x 6.93. '777': 10.38 x 6.45 x 5.20.
- Sockets: load, canopy, hinge, cab_roof, axle_front, axle_rear, tail, front.
- Reuses: P.Frame.Haul, P.Axle.Haul.Front / .Rear, P.Cab.Haul, P.Body.Dump.Rock, P.Load.Heap.

**V.Loader.Wheel** — `loader_wheel(size="992", lift=0, tilt=0, steer=0)`
- '966': 9.12 x 3.33 x 3.55. '988': 12.33 x 4.17 x 4.50 (cab roof 4.15). '992': 15.63 x 5.01 x 5.65.
- steer +-37.
- Sockets: hitch, bucket, bucket_pin, cab_roof, rear, axle_front, axle_rear.
- Reuses: P.Frame.Articulated.Front / .Rear, 2 x P.Axle.EM, P.Cab.Operator(loader), A.Arm.Loader.

**V.DumpTruck.Articulated** — `dump_truck_articulated(tilt=0, load=0, steer=0)`
- 11.21 x 3.40 x 3.86. tilt 0..60, steer +-45.
- Sockets: hitch, load, hinge, tail, cab_roof, front, axle_front / axle_mid / axle_rear.
- Reuses: P.Frame.ADT.Front / .Rear, 3 x P.Axle.EM, P.Cab.Operator, P.Body.Dump.ADT, P.Load.Heap, 2 x P.Ram.Hydraulic.

**V.SurfaceMiner** — `surface_miner(boom=13.0, boom_angle=20.0, slew=0, steer=0, load=False)`
- 28.93 x 6.58 x 7.31 (cab roof 6.7). boom_angle 5..25, slew +-90, steer +-25.
- Sockets: drum, discharge, slew, cab_roof, front.
- Reuses: P.Frame.SurfaceMiner, 4 x P.Track.Crawler(5.0 x 1.4 x 1.0), P.Drum.Cutter(4.2, 1.8), P.House.Machinery(6 x 2.9 x 2.2), P.Cab.Operator, 2 x P.Walkway, 2 x P.Ladder, P.Chute.Transfer, P.SlewRing, P.Conveyor, P.Mast.AFrame, 4 x P.Stay.Rope.

**V.Grader** — `grader(size="16", blade_angle=28.0, lift=0, shift=0, steer=0, ripper=True)`
- '16': 11.73 x 3.1 over tyres (4.47 with the angled blade) x 3.90. '24': 16.65 x 4.3 over tyres x 4.5.
- blade_angle +-45, lift 0..0.5, steer +-30.
- Sockets: blade, circle (new), cab_roof, front, rear, axle_front, tandem.
- Reuses: P.Frame.Grader, 6 x P.Hub.EM, P.Cab.Operator, P.Blade.Grader, P.Ripper.Dozer.

**V.Dozer.Wheel** — `dozer_wheel(size="834", lift=0, steer=0, blade_w=None)`
- '834': 10.48 x 5.30 x 4.53 (cab roof 4.15). '844': 11.06 x 5.50 x 5.46 (cab roof 5.25).
- lift -0.3..1.0, steer +-37. blade_w None = the size's standard blade.
- Sockets: hitch, blade, cab_roof, rear, axle_front, axle_rear.
- Reuses: P.Frame.Articulated.Front / .Rear, 2 x P.Axle.EM, P.Cab.Operator, A.Blade.Dozer.

## UPSTREAM ISSUES

- **P.Counterweight** (structures.py): 'cast' style is hard-coded accent yellow. Add `mat="accent"`; P.Counterweight.Tail could then fold back into it.
- **P.Ram.Hydraulic** (implements.py): `extend=0` raises "zero length member" because the rod tube has zero length. Guard it. A `ram_between(b, p0, p1)` helper like `giants.stay_between` would also help; I have a private `_ram_between` in mining.py.
- **bodies._tele_ram** (bodies.py): private, but vehicles need it. Publish it or make a P.Ram.Telescopic; I used P.Ram.Hydraulic for the ADT hoists instead.
- **P.Frame.Haul / P.Axle.Haul.*** (chassis.py, wheels.py): no size or tyre parameter. The 777 is a 0.75-scaled instance, so its handrails and ladder rungs are miniature.
- **P.Cab.Operator(style='loader')** (cabs.py): fixed 2.3 m height. A height or scale parameter would help the 966 and the miner.
- **A.Arm.Loader** (arms.py): the frame pivot height is tied to arm length ('ground' socket), which keeps the loaders slightly long. Add a lift-base or pivot-height parameter.
- **P.Ripper.Dozer** (implements.py): no size parameter; instance-scaled 1.4 on the 24 grader.
- **P.Mast.AFrame** (structures.py): the side frames always converge to max(1.0, 0.3 x width) at the apex, so it cannot straddle a conveyor without a tall, wide mast (4.6 high x 3.2 wide here). A `top_width` parameter would fix that.
- **P.Exhaust.Stack / P.Tank.Fuel** (chassis.py): truck-rail origins only. Hood-top and box-side mounting needs manual offsets (stack centre y+0.24, muffler base z+0.30). A 'base' socket on the stack and a `mat` parameter on the tank would help.
- **P.Ladder** (structures.py): the docstring gives extent y +-0.38 but the stiles are at +-0.22 without a cage.
- **core.coll_bounds**: uses instance bounding-box corners, so rotated instances over-report size (for example min z -0.24 on the 24 grader with an angled blade, although nothing is below ground).
- **mvk.vehicles.rail and mvk.vehicles.road**: currently fail to import ("MVK: ERROR import"). Not my modules.