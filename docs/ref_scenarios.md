# port_container

REFERENCE: S.Port.Container (revised)
- Module: /Users/antony/projects/modular-vehicles/mvk/scenarios/port_container.py. I did not change /Users/antony/projects/modular-vehicles/mvk/parts/scenery_port.py.
- Footprint: 420 x 260 m (x -210..210, y -130..130, z -19..77.95). Origin is the footprint centre, z=0 at quay/yard ground, water surface at z=-4.5.
- Triangles: 418,908, under the 450k budget (it was 387k before).
- Registry name and sockets are unchanged: berth, gate (now at x 181.2), rail_end.
- Preview: /Users/antony/projects/modular-vehicles/out/previews/S.Port.Container.png. Close-ups and the overlap-check script are in /private/tmp/claude-501/s/575435718679/scratchpad/cu/ and /private/tmp/claude-501/s/575435718679/scratchpad/cu.py.
- I did five look-and-revise rounds: the full sheet twice, plus close-ups of the quay (iso and top), STS 1, the yard from the top, the empties block, the gate and the bow. I also ran an instance bounding-box overlap pass. The reviewer's script read unevaluated world matrices, so I fixed that in my copy. The only overlaps left are intended: cranes straddling stacks or wagons, tractor/trailer coupling, wagon couplers, and the side-lift's forks over the column it is topping.

FIXES (all blockers and majors, most minors)
- STS 1 over the deckhouse (major): fixed. All three STS are now placed on real bay centres, computed from the ship's bay_first/bay_last sockets (13.7 m pitch) through a bay_at() helper. Resulting x positions are about -124.2, -31.1 and +64.8.
  - STS 1 now works aft of the house (house is at world x -94.7..-80.8).
  - The cranes are spread along the hull, about 95 m between crane centres.
  - tt_1..tt_4 follow the cranes.
- Parked skeletal trailers inside the workshop wall (major): fixed. trailer_pool_1..3 moved to x=149, so their rear ends are at about x 160.75, short of the shed wall at 162.
- Gate truck hidden under the canopy (major): fixed.
  - truck_2 (40hc) now queues at the barrier outside the fence at (201.5, 62.25), yaw 180.
  - New truck_4 (40) has just been processed and is heading in at (158, 66.75), yaw 180.
  - The gatehouse moved to gx=181.2 to clear the queued truck.
- Side-lift hidden from the game camera (minor): fixed.
  - The empties area is now three bays: a plain A.Stack.Container in the middle, plus empties_block_b (west) and empties_block_c (east), each 1-bay _block with its near (+Y) column forced to 3 high.
  - The reach stacker tops the west bay and V.Forklift.Heavy(lift=8.6) tops the east bay, both from the camera-facing +Y side.
  - Pool tractors moved to x=156 and the parked van to (162, 28) to make room.
- RTG spreaders between bays (minor): fixed.
  - RTG 1 now sits on bay 5 of block 11 (x -130.8); tt_6 follows it.
  - RTG 2 sits on bay 2 of block 22 (x -84.2), with trolley=-6.36, exactly over row 2. That column is forced to 3 high so the box reads as just lifted.
- Hatch covers blank and on the apron road (minor): moved to y=-35.5 behind STS 2 and STS 3 (x of about -8 and +89), clear of the apron road (nearest marking 2.8 m away) and the land crane rail (2.3 m). They are still plain slabs; that is upstream.
- Empty east apron (minor): partly fixed. I added:
  - tt_7 (empty, queueing for STS 3), at STS 3 x + 36, quay lane 2.
  - tt_8 (40, import box going to the yard), yaw 180, at STS 3 x + 58, quay lane 5.
  - straddle_3, a StraddleCarrier(lift=3.2) running loaded at (112, -10), yaw 90.
  - A lashing-gang V.Pickup behind STS 3.
  The quay apron east of x=150 is still fairly open.
- Tug not doing anything (minor): partly fixed. It is now made fast alongside the outboard bow shoulder at (SHIP_X+118, -117.8), yaw 0, with its fender on the hull. The reviewer's perpendicular push position would leave the footprint (tug is 29 m long, only 18 m of water outboard), so it lies parallel. It is hidden behind the hull from the game iso camera and visible in the top view.
- STS 2 landing height (minor): fixed, hoist changed from 6.6 to 4.6.
- Docstring rewritten to match. New layout constants: SHIP_X and RTG_ROW_DY.

KIT ITEMS AND PARAMETERS
- Ship and tug: V.Ship.Container(size=panamax, fill=0.9, seed=3) and V.Tug.
- STS cranes, all with outreach=50:
  - STS 1: trolley over the far row, hoist=34, container=40.
  - STS 2: trolley over lane 3, hoist=4.6, container=40.
  - STS 3: trolley over the near row, hoist=21.5, container=0.
- RTG cranes:
  - RTG 1: trolley=8.6, hoist=6.2, container=40.
  - RTG 2: trolley=-6.36, hoist=17.5, container=40.
- V.Crane.RMG: trolley=11.5, hoist=7.5, container=40.
- Straddle carriers: V.StraddleCarrier x3, lift=6.2, 0.6 and 3.2.
- Empties handlers: V.ReachStacker(boom_angle=45, extend=4) and V.Forklift.Heavy(lift=8.6).
- Terminal tractors: V.Tractor.Terminal x12, eight of them coupled to A.Trailer.Skeletal. Three more A.Trailer.Skeletal(coupled=False) are parked.
- Road and light vehicles: V.Truck.Articulated x4, V.Pickup x3, V.Van x2.
- Rail: V.Loco.Shunter and V.Wagon.Container x5.
- Stacks: A.Stack.Column (yard blocks) and A.Stack.Container (middle empties bay).
- Other parts: P.HatchCover.Lite x2, P.Track.CraneRail, P.Track.Rail, P.Pylon.Light.
- Scenery: P.Scenery.Port.Quay / Apron / Water / Marking / Fence / Gatehouse / Office / Shed / BufferStop. No new P.Scenery parts this round.

UPSTREAM ISSUES
- V.Ship.Container exposes only bay_first and bay_last, no per-bay sockets and no house extent socket. I had to infer the 13.7 m bay pitch and the house slot from the instance layout. Please export bay_1..N (x centre, stack-top z) and a house socket with its x extent.
- P.HatchCover.Lite renders as a blank slab with no panel or coaming lines, so landed covers read poorly.
- The reviewer's overlap script (out/previews/review_port_container/closeups.py) uses o.matrix_world on an unlinked collection, which is not evaluated. Every instance comes out at the origin and the overlap report is all false positives. My copy composes the parent and basis matrices manually.

---

# mine_opencut

S.Mine.OpenCut has been revised. Every major issue from the review is fixed, and most of the minor ones. I checked the changes on the preview sheet and in five sets of close-up renders: dump, BWE, excavator, shovel, sump/pump, both ramps, loader, service bay and go-line. The latest close-ups (iso and top views) are in /private/tmp/claude-501/s/575435718679/scratchpad/z/.

**Reference**
- Registry name: S.Mine.OpenCut (unchanged).
- Modules: /Users/antony/projects/modular-vehicles/mvk/scenarios/mine_opencut.py. Registration is still done from /Users/antony/projects/modular-vehicles/mvk/parts/scenery_mine.py.
- Footprint: x -190..170, y -150..150, so 360 x 300 m. I trimmed X1 from 190 to 170 to shrink the empty foreground.
- Origin: centre of the footprint, z=0 on the top bench. The middle bench is at -13, the floor at -26, the rim at +13 and the underside at -30.
- Size: 224,169 tris; the BWE apex is at 43.6 m.

**Fixes against the review**
- **Haul route (major):** Ramp 2 now climbs toward +Y like ramp 1. Its foot is at y -12 on the middle bench and its head at y 118, with a landing to y 150 and the cut end at the diorama edge. A 26 m dump pad runs from the ramp head west to the tipping line at x≈-122, y 132, and the grader stands on it.
  - The 777 now drives straight north from the excavator into ramp 2. Floor trucks make one hairpin, on the 74 m-wide middle bench.
  - The crest windrows now stop 6 m short of each ramp head (y≈112 on the top bench, ≈119 on the middle bench), so there is no unprotected drop beside a ramp.
- **Road tint (major):** Mine.Road and the Ramp running surfaces now use 'cargo', a warm dirt tone a little lighter than 'terrain', and no longer use 'concrete'. They also get two darker 'terrain' wheel-path bands per lane (`ruts=True`).
- **Empty foreground (major):**
  - A field service bay on a gravel pad: a 793 with its body raised for maintenance and a truck crane slewed to it, plus a fuel tanker beside a parked spare dozer and a parked wheel dozer.
  - The sump is now dug in at the low corner by the foot of ramp 1, with a pump and a pipe up the ramp batter.
  - The go-line and the stockpile group have moved into the foreground.
- **Forked scenery parts (major):** I removed P.Scenery.Mine.Ground, LightPlant, Hut and Pond. The scenario now uses P.Scenery.Ground (with its hole parameters for the sump), P.Scenery.Hut and P.Scenery.LightTower. No other module referenced the removed parts. I kept Mine.Road: P.Scenery.Road(sealed=False) only has 0.35 m verge windrows, not 1.8 m safety berms.
- **Light-pole shadow streaks:** all six light towers are now stowed (`deployed=False`), which suits a daytime scene and removes the long shadow lines.
- **Wheel loader:** it now works in a V pattern. The pile (34 m) is to the south, the articulated dump truck is parallel to it at yaw 0, and the loader is at yaw 55 with its bucket socket over the truck's load socket.
- **Paddock dump:** moved to y 66..150 so the BWE has unworked face ahead of it. There are four rows with deterministic jitter (±2 m position, ±25° yaw, length 7-10 m, height 2.2-3.4). The oldest row is half-buried in the dozed-flat old lift. The tipping truck's fresh heap sits at the end of the newest row, and the dozer is spreading the end of the middle row.
- **BWE tail swing:** discharge_slew went from 65 to 50. The hopper is now at x≈-93, so the conveyor runs about 7 m outside the counterweight tail (which reaches -100.4).
- **Dig faces:** the rim bench has a crescent cut (`cut=(-128,-76,4.5)`) and the wheel sits inside it. Each muck pile is now three heaps with a lower, set-back middle heap, which leaves a visible bite in front of the shovel and the excavator.
- **Sump:** it is dug in. The water is 2 m below the floor, with 32° batters and a bund on the +Y side only. There is a skid pump, a suction pipe into the water, and a 0.45 m poly main that goes up the ramp-1 batter and leaves at y 150.
- **Standing-off truck:** renamed to `truck_standoff`. It is at the dipper position + (22, 30), yaw 15, nose away, ready to reverse in.
- **Drill story:** I added an explosives truck (V.Truck.Tanker stand-in) and a shot-firer's ute at the drilled end of the pattern. The rig itself is still V.Truck.Auger.

**Vehicles and parameters**
- **Top bench:**
  - V.BucketWheelExcavator(luff=-9, discharge_slew=50, discharge_luff=-5) at (-134,-100), yaw 180.
  - V.HaulTruck(tilt=45) tipping at the dump.
  - V.Bulldozer(blade_lift=0.2) on the dump.
  - V.Grader(blade_angle=30) on the pad.
- **Middle bench:**
  - V.Excavator.Mining(boom 45, stick -75, bucket -10, slew -90) loading V.HaulTruck(size=777, load=0.5), which faces yaw 90 toward ramp 2.
  - V.Truck.Auger(depth=2.5) on the drill pattern.
  - V.Truck.Tanker(length=5, d=2) as the explosives truck.
  - V.Ute.Service(crew=True) for the shot-firer.
- **Floor:**
  - V.Shovel.Rope(handle 5, crowd 0.6, slew -80, door 40) loading V.HaulTruck(load=0.6).
  - V.HaulTruck standing off, empty.
  - V.HaulTruck(load=1) climbing ramp 1, pitched to the 5.7° grade.
  - V.HaulTruck(load=1) heading to the crusher.
  - V.Bulldozer cleaning spillage.
  - V.Truck.Water(spray=True) on the road.
  - V.Ute.Service x4 at the go-line.
  - V.Loader.Wheel(988, lift 1, tilt -40) loading V.DumpTruck.Articulated(load=0.6).
- **Service bay:**
  - V.HaulTruck(tilt=55) under maintenance.
  - V.Truck.Crane(pose=work, slew=-90).
  - V.Bulldozer and V.Dozer.Wheel(834), parked.
  - V.Truck.Tanker as the fuel truck.
- **Existing parts:** P.Conveyor, P.Hopper.Feed, P.Stockpile, P.Load.Heap, P.Scenery.Ground, P.Scenery.Hut, P.Scenery.LightTower x6.

**Scenery parts in scenery_mine.py**
- Changed:
  - P.Scenery.Mine.Bench gains the `cut` parameter for the crescent recess.
  - P.Scenery.Mine.Ramp now uses the 'cargo' surface with wheel paths.
  - P.Scenery.Mine.Road now uses the 'cargo' surface and gains `ruts`.
- New:
  - P.Scenery.Mine.Sump: a dug-in sump meant to go into a P.Scenery.Ground hole. Sockets: water, edge_*, suction.
  - P.Scenery.Mine.Pump: a skid-mounted dewatering pump. Sockets: suction, discharge.
  - P.Scenery.Mine.Pipe: an HDPE polyline pipe with collars. Sockets: start, end.
- Unchanged: Mine.Berm and Mine.DrillPattern.

**UPSTREAM ISSUES**
1. P.Scenery.LightTower (scenery_site.py): when deployed, the thin mast casts a shadow line much longer than its 8.5 m height should give in Workbench. I worked around it by stowing every tower.
2. core MATS has no gravel/road tint between 'terrain' and 'cargo'. The roads are now quite subtle and the wheel-path bands are barely visible. A 'gravel' tint about 10 % lighter than terrain would help.
3. The kit has no crawler blast-hole drill (crawler plus a 10-15 m mast) and no explosives/MPU truck. V.Truck.Auger and V.Truck.Tanker are stand-ins.
4. P.Scenery.Road and P.Scenery.Fence are still registered twice, in scenery_plant.py and scenery_site.py.

---

# bulk_port

S.Port.Bulk is revised. The blocker and both major issues are fixed, and so are all the minor ones. I checked the result on the preview sheet and in 17 close-up renders.

**Reference**
- **Registry name:** S.Port.Bulk (`@scenario("Port.Bulk")`; the name is unchanged).
- **Files:**
  - /Users/antony/projects/modular-vehicles/mvk/scenarios/bulk_port.py
  - /Users/antony/projects/modular-vehicles/mvk/parts/scenery_bulk.py
- **Footprint:** 520 x 300 m, x -260..260, y -150..150, height 55.7 m. Origin is at the footprint centre; z=0 is ground and wharf deck level, and the water surface is at z=-4.
- **Triangles:** 277,734.
- **Preview:** /Users/antony/projects/modular-vehicles/out/previews/S.Port.Bulk.png
- **Close-up script:** /private/tmp/claude-501/s/575435718679/scratchpad/cu.py writes its images to /private/tmp/claude-501/s/575435718679/scratchpad/cu/.

**Vehicles and parameters**
- **V.ShipLoader**(boom_length=30, luff=8, slew=-90, spout_drop=20), spout over hold 4.
- **V.Ship.Bulk**(size='panamax', open_hatches=3, laden=True), sunk to its waterline.
- **V.StackerReclaimer**(luff=-8, slew=-26), placed with rot=180.
- **V.Loco.Diesel** x3.
- **V.Wagon.Ore**, loaded, plus load=False for the wagons past the pit.
- **V.Wagon.Hopper**(load=False).
- **V.Loader.Wheel**(size='988', lift=0.9, tilt=-10).
- **V.Truck.Dump**(config='6x4', load=0.5) — new in this scene.
- **V.Bulldozer**, **V.Barge.Hopper**(load=True), **V.Tug.Pusher**, **V.Ute.Service**.

Kit parts used: P.Conveyor, P.Chute.Transfer (two), P.Stockpile, P.Track.Rail, P.Track.CraneRail, P.Pylon.Light.

**New scenery part:** P.Scenery.Bulk.BeltPortal(width, length, height, wall). It is a concrete tunnel mouth for a belt coming up from underground, with sockets `mouth` and `belt`, and 108 triangles. All the other P.Scenery.Bulk.* parts are unchanged.

**Fixes against the review**
1. **Uphill reclaim flow (blocker):** fixed differently from the reviewer's suggestion.
   - The reviewer wanted the belt to rise from x=-160, but then the tripper tail could not pass -160. The machine could not get west of about -91 and could only reach to about -128.
   - Instead the stacker-reclaimer now stands turned 180°, with its tripper trailing east. It can travel right up to the foot of the rise at x=-158 and reach about x=-190, so the west pile ends are workable.
   - The yard belt is loaded from the machine west to -158. A new covered section, "yard_belt.incline", then rises at about 8° to z of about 7.8 at the junction house. There "yard_chute" (P.Chute.Transfer) tips onto the outbound belt, whose tail is now directly under it at y=30, z=4.49.
   - The belt is empty east of the machine, and nothing is drawn under the tripper.
   - The wheel now bites the east end cone of pile B1; the pile ends are computed from the wheel socket. B2 and B3 are re-spaced, and A3 and B3 end at x of about 200 to stay within the eastern reach.
2. **Ship loader reach (major):** the berth is now x -210..+80.
   - The ship's position is derived so that the loader's westmost position (tripper tail 5 m from the outbound chute) reaches hold 1. The loader sits at the hold 4 position, x of about -50.6.
   - The loaded wharf belt ends at the tripper tail, and the empty belt starts 2 m east of the loader.
3. **Hidden bulldozer (major):** it now pushes spillage back up the west end cone of A1, at about (-181, 3), facing +X. That spot is clear of the machine's mast and counterweight in the game iso view.
4. **Minor issues:**
   - **Wheel loader:** it now loads a V.Truck.Dump in the A2/A3 gap, bucket raised over the tray.
   - **Mooring lines:** bollards are chosen by lead direction (bow and stern lines at least 20 m out, springs at least 15 m), and the rope radius is 0.12. The longer berth covers the stern, so no mooring dolphin was needed.
   - **Wharf access:** a 6 m road runs down the trestle and a 5 m road along the landward side of the berth. The shore road is extended to meet it, and the berth now has three light masts.
   - **Ute:** parked at the control building's front door, with its position taken from the door socket.
   - **Crossover:** shortened to about 7° and stopped about 1.6 m short of both straight tracks, so the rails do not cross. It is also clear of the parked hopper rake.
   - **Inbound belt:** it now emerges from a BeltPortal just outside the unloader's south wall; the pit feeder is described as underground.
   - **Barge and tug:** moved east to (175, -95), clear of the bow and the wharf end.
   - The docstring is rewritten to describe the new flow, the poses and the kit list.

**UPSTREAM ISSUES**
- **V.StackerReclaimer:** the 69 m tripper trails one way only. In this layout that forced the 180° turn to get both a rise into the junction house and reach to the west pile ends. A tripper-direction or shorter-tripper parameter would help other yard layouts.
- **V.ShipLoader:** the 74 m tripper also trails one way, so berths must be about 75 m longer than the ship's span of holds.
- **mvk/parts/scenery_mine.py:** while testing, an import error appeared from mvk/scenarios/mine_opencut.py: "cannot import name 'scenery_ground'". This belongs to another agent's files and did not affect S.Port.Bulk.

---

# earthmoving

S.Site.Earthmoving has been revised. All five major review issues and nine of the minor ones are fixed; the crane hook height was left as is, as the reviewer suggested. I checked the result with re-renders (full sheet plus close-ups of the cut, abutment, lot, compound, trench and stockpile) and a re-run of the reviewer's convex-hull overlap probe. The probe now reports only overlaps that are meant to be there: bucket over tray, a heap at a tipping tail, the auger over its pile, culverts in the trench, the dozer on the low-loader, stacked offices, and fence corners.

REFERENCE
- Registry name: S.Site.Earthmoving (unchanged)
- Modules: /Users/antony/projects/modular-vehicles/mvk/scenarios/earthmoving.py and /Users/antony/projects/modular-vehicles/mvk/parts/scenery_site.py
- Footprint: 260 x 180 m, z -2.40..9.82. Origin is the slab centre, z=0 at natural ground.
- Size: 307,678 tris (budget 450k).
- Preview: /Users/antony/projects/modular-vehicles/out/previews/S.Site.Earthmoving.png
- Zones: zone.ground, zone.highway (sealed road, traffic, boundary fence, topsoil windrows), zone.roads (new: all unsealed tracks and spurs), zone.cut, zone.embankment (now includes the abutment), zone.ready_line, zone.lot, zone.stockpile, zone.trench, zone.compound, zone.laydown.

FIXES
- **Steel pipes:** moved to y +10.5 from the trench, so they no longer run into the crane truck. The trench barrier is shortened to 10 m, which clears the crane's outriggers.
- **Compound light tower:** moved to (100.5, 56), in the gap between the offices and the crib hut, off the office stair.
- **Upper site offices:** now sit corner on corner over office_1 and office_2 (x 82.0 and 88.3); the stair top meets office_up_1.
- **Lot pad access:** the pad has an 8 m ramp at its east end, and a new lot_spur track joins it to the access road at y -68.
- **Lot fill story:** the tipping rigid truck now faces east and backs to the advancing west front; the heaps, spread layer and wheel dozer were mirrored to match.
- **heap_fresh:** kept inside the embankment crest, with a new heap_toe spilled at the toe. The tipping ADT moved 2 m west.
- **Parked excavators:** the reviewer's boom -2 still left the bucket 0.28 m below ground. I used boom 2 / stick -150 / bucket -150 (min z -0.004), shared as EXC_PARKED.
- **dump_leaving:** moved to the right-hand lane, x = ACCESS_X + 2.25.
- **Cut hill:**
  - The lower bench now has long natural flanks (run 12). The +X cut face of both benches is steep (2.5 m run) and rock-toned ('cargo'), using the new mat_px parameter.
  - A default-size V.Bulldozer (ripper=1, blade_lift=0.3) rips on the lower bench (dozer_ripping).
  - A second face_spill_2 heap was added.
- **Windrow gaps:** P.Scenery.Road has a new gaps parameter, and track() accepts gaps. The windrows are now open at the stockpile loading bay (so the loader no longer stands across one) and at every junction: haul road/access road, haul link, compound spur, laydown spur and lot spur.
- **Empty ground / action density:**
  - The ready line moved east to start at x -22.
  - A V.Truck.Tanker (fuel_truck) refuels the spare excavator.
  - A laden ADT (adt_to_lot) runs east on the haul road, on the right-hand side.
  - The pipes now fill part of the band between the windrows and the trench.
- **Abutment vignette:**
  - A concrete working platform with a new P.Scenery.PileRow: 4 piles, 2 cast with starter bars and 2 open.
  - The auger truck is positioned by its drill socket over pile_4.
  - The mixer pours pile_3 from alongside, on its west side so it does not hide the piles from the iso camera.
  - bore_spoil is on the platform.
- **Highway traffic:** box_semi moved to x -72 on the westbound lane, so the compound is no longer blocked.
- **Docstring:** the zone list (including ready_line and roads), the story text and the kit-item list are updated.

KIT ITEMS AND PARAMETERS ADDED OR CHANGED
- V.Truck.Tanker() at default parameters.
- V.Bulldozer(ripper=1, blade_lift=0.3), default size.
- A second V.DumpTruck.Articulated(load=1.0).
- V.Excavator.Tracked parked pose: boom_angle=2, stick_angle=-150, bucket_angle=-150.
- V.Truck.Auger() and V.Truck.Mixer() keep their defaults; only their positions changed.
- All other items and parameters are as in the previous draft.

NEW / CHANGED P.Scenery PARTS (mvk/parts/scenery_site.py)
- **P.Scenery.PileRow (new):** `scenery_pile_row(n=4, spacing=3.0, d=0.9, stickup=0.6, cast=2, bars=1.2)`. A row of bored-pile casings: the first `cast` are concreted with starter bars, the rest are open bores. Sockets pile_1..pile_n and next. 608 tris at defaults.
- **P.Scenery.Earthwork:** new `mat_px` parameter, a separate material for the +X batter (the cut face).
- **P.Scenery.Road:** new `gaps` parameter, windrow openings given as (x0, x1[, side]) in road-local x. Unsealed roads only.

UPSTREAM ISSUES
- Collection names over 63 characters: the registry name is built from every non-default parameter, so roads with gaps get names longer than Blender's 63-character limit. They are truncated, and items built with identical parameters are not cached (each build makes a new ".001" copy). The result is still correct, but core could shorten or hash long parameter strings.
- V.Truck.Crane, pose='work': the hook is only about 2.5 m above ground and there is no hoist / hook_h parameter, so it cannot show a lift off the stock pile (already reported).
- V.Excavator.Tracked: there is no "rest bucket on ground" pose. boom_angle values below about 2 with stick -150 push the bucket below z=0.
- P.Container.ISO: has no style='office' variant (door and windows), so the stacked site offices read as storage boxes (reviewer's suggestion).
- Not in the kit: a roller / compactor vehicle, so the scene has none.

---

# plants

I fixed all of the reviewer's blocker, major and minor items in both plant scenarios except the dark shed wall, which can't be fixed from these files. Both scenarios rebuild without errors and stay well under the triangle budget. I checked the full preview sheets and about a dozen close-up renders over four rounds of changes. I checked for collisions with the world-space bounds of every instance; the last product-slab fix was not re-rendered (see below).

**Registry names (unchanged)**
- **S.Plant.Concrete** (`mvk/scenarios/concrete_plant.py`): 140 x 110 m footprint, now exactly inside the edge. 88,354 tris.
- **S.Plant.Smelter** (`mvk/scenarios/smelter.py`): 300 x 220 m footprint, 227,724 tris.

**New scenery parts** (in `mvk/parts/scenery_plant.py`)
- **P.Scenery.ConveyorBent**(height, width, leg): a lattice trestle you can place anywhere, for conveyors built with `legs=False`.
- **P.Scenery.ConveyorTruss**(length, depth, width, panel): an open truss span for a conveyor. Origin is the top-chord start; you tilt the instance to the belt angle.
- **P.Scenery.Sling**(span, drop, legs 2 or 4): wire-rope legs that hang a load from a crane hook socket.
- **P.Scenery.BatchTower** has a new option `open_xp` (default False). It drops the bracing on the tower's +X face so the truck in the loading bay can be seen.

**Concrete plant: what changed**
- **Mixer under the chute is now visible.** The tower uses `open_xp=True`. The trucks now drive through heading +Y and stop with the hopper under the chute, so the loading truck's cab sticks out towards the camera.
  - The truck flow is now: in on the west road (renamed `road.west`) past the washout, queue at the south end of the lane, drive through, and leave north up the lane.
  - Mixers: one loading, one queued behind it, one turning in from the west road (`steer=-12`), and a conventional-cab 6x4 pulling away north.
- **Conveyor no longer blocks the view.** The inclined belt now has `legs=False`. A 15 m truss span bridges from the tower face to a heavy bent at x = -6, and lighter bents carry it from there every 8 m.
- **Three aggregate bins instead of one.** Three `P.Hopper.Feed(size 4, height 3, outlet 2)` bins sit over a horizontal 15 m collecting belt, which drops onto the inclined belt's tail.
  - The bins are turned so they are filled from +Y. The 966 loader (bucket raised, `lift=1`, `tilt=-35`) tips into the middle bin.
  - The sand stockpile and a small spill heap are directly behind the loader.
- **Smaller fixes:**
  - A new `road.apron` runs along the bay mouths, so the tipping dump truck is now on a road.
  - The weighbridge cabin moved to the yard side, rotated 180°.
  - The weighing tipper's height now comes from the weighbridge's `deck` socket instead of a hard-coded value.
  - The fence now runs all four sides, with gaps at the east and west road entries.

**Smelter: what changed**
- **Grapple handler has scrap to work.** A charging stock heap (`ScrapHeap(14, 10, 4, debris=10, seed=41)`) sits at (-121, -39). The bucket and handler moved 1 m so the handler sits fully on the slab.
- **Magnet handler has somewhere to put scrap.** A low unloading heap (`seed=42`) sits right behind its slew circle, with the main heap (34 x 16) beyond it.
  - A third heap was added, plus `P.Scenery.PushWalls(bays=3, bay_w=14, depth=16)` with a graded heap in each bay.
  - The road dump truck now tips into the east bay.
- **Scrap siding fixed.** It now runs in from the west edge (8 x 14 m rails) through a fence gap and ends at a buffer stop at x = -38.
- **Product slab rebuilt** (84 x 54, edge-to-edge with the works slab, no kerb, so no more overlapping coplanar faces):
  - 3 x 12 coil rows, two 4 x 14 ingot blocks with an aisle between them, and three groups of billet bundles stacked two high.
  - An articulated flatbed (conventional cab) is parked alongside the coil rows. A **V.Truck.Crane(pose='lift', slew=-90)** stands between them and hangs a coil on a sling about 1.2 m above the trailer deck.
  - A third **V.MaterialHandler(tool='magnet', boom 40°, stick -80°, cab_raise 2.2)** swings a billet bundle onto the rigid flatbed, beside the bundle already on its deck.
  - The heavy forklift now faces the ingot blocks squarely (yaw 180).
- **SPMT:** now `spmt(lines=6, modules=2, layout='side')`, 4.88 m wide, so the ladle no longer overhangs. It is coming out of door2 (the casting bay) at yaw 90, on the shop-road axis, with its rear still inside the shed.
- **Lifted duct:** now hangs on a 1.6 m sling with its bottom about 0.7 m above the bag-house roof.
- **Slag road:** a 21 m link road joins it to the main road, and it now leaves through a fence gate.
- **Fence:** now runs all four sides, with gaps for the rail siding, the main road, the slag road and the scrap siding.
- The module docstring and the list of kit items used are updated in both files.

**Not done**
- The 150 m shed wall facing the camera still renders very dark. It already uses the lightest material (`body`), and every +Y face in the kit renders darker under the workbench lighting. The fix belongs in `render.setup_workbench` or the shared materials, which I'm not allowed to edit.
- My last change (spreading the two billet bundles on the flatbed deck to ±0.62 m apart to remove a 0.06 m overlap) was checked by arithmetic only, not re-rendered.

**UPSTREAM ISSUES**
- **P.Conveyor:** its built-in supports are always evenly spaced and can't be skipped or chosen, so I had to use `legs=False` with my own bents and truss. A `leg_positions=` or `skip_legs=` option would help.
- **V.Forklift.Heavy:** only comes with a container spreader. There's no fork or coil-ram tool for steel-yard work, so it can only stand by.
- **V.Truck.Crane:** the `'work'` pose puts the hook only about 2.8 m above the ground, too low to lift anything over a trailer deck; `'lift'` works.
- **Kit-wide:** surfaces facing +Y render very dark under the workbench preview lighting (see above).
- **Not mine:** `core.discover()` still logs import errors for `scenery_mine` / `mine_opencut`. They don't affect either plant scenario.