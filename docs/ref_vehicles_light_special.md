FAMILY light_special - revised after review. All four modules build without errors, final sheets are in /Users/antony/projects/modular-vehicles/out/previews/. Files I own and edited: /Users/antony/projects/modular-vehicles/mvk/parts/special.py, /Users/antony/projects/modular-vehicles/mvk/assemblies/spmt.py, /Users/antony/projects/modular-vehicles/mvk/vehicles/light.py, /Users/antony/projects/modular-vehicles/mvk/vehicles/special.py. No other file was touched. Registry names are unchanged; two parts were added (P.Cab.Light.Pickup, P.Cab.Light.Van).

NOT FIXED / CAVEATS
- V.Truck.Auger(config='8x4') is 8682 tris, over the 8000 road-vehicle budget (the 6x4 default is 7994). The excess is the fourth P.Axle.Truck (see upstream).
- V.SPMT with two 6-line modules is 19.2k-19.8k tris: under the 20k heavy-machine cap, but only just. lines is now restricted to 4 or 6 (ValueError otherwise), so lines=8 no longer exists.
- V.Truck.Auger auger_d is clamped to 0.4-0.8 (auger_d=1.2 builds as 0.8); P.Mast.Drill has no head offset for larger flights.
- V.Truck.Auger has one rear stabiliser beam only. I dropped the front one: it clashed with the driveline and cost tris.
- V.Truck.Auger stowed height is 4.12 m, not the reviewer's 4.0 m target.
- V.Truck.Lowbed: sockets load, deck_rear and trailer_rear follow the articulation; 'rear' stays at the straight-line tail.
- API change: V.Truck.Lowbed `sleeper` is now a bool (was a float).
- Viewed after the last edits: Auger (raised, stowed, 55 deg, 8x4), Van high roof, Pickup single cab, SPMT end+column, P.Cab.Light.Van, P.Crane.Loader lift, P.Outrigger gap, P.Load.Module. Viewed earlier in the revision, final re-render not re-viewed: Crane (stowed, lifting, work/slew 180/container), Water (both), Lowbed (straight, articulated), Pickup/Van/Ute defaults, SPMT split/vessel/module, A.SPMT.Module turn. Built and measured only, never viewed: Crane reach=12 and work/slew 90/container, SPMT default and transformer+cab, Ute crew cab and pod='none', and the standalone P.Load.Vessel, P.Load.Transformer, P.Load.BridgeBeam, P.Cab.Light.Pickup and default A.SPMT.Module sheets. So "three look-and-revise rounds per vehicle" was not met for every config.

REVIEW ISSUES - WHAT CHANGED
Major
1. Pickup/Ute read as sedan: new low-roof P.Cab.Light.Pickup, 0.80 m tyres, pickup now 5.28 L x 1.83 H.
2. Van read as pickup + box: new P.Cab.Light.Van (roof 2.19) with the body flush behind it, no wedge fairing; a 0.16 m roof step remains.
3. No rear mudguards on Auger/Crane: both now come from A.Truck.CabChassis.
4. Private `_truck()` removed: all four trucks build on A.Truck.CabChassis; `steer` on all four, `config` on Auger; hitch / fifth_wheel / body sockets used.
5. Crane boom through container: new load='lifting' (shown); container + work/reach within 60 deg of slew 180 switches to a 'lift' pose that clears it.
6. P.Crane.Loader stowed pose for long reach: boom lengths capped, extra reach is telescopic; reach=12 stowed is 1.61 m wide. Slew axis is 0.80 m behind the cab.
7. Water tank: ellipse 2.4 wide, fill hatch on centreline, pump box on the right frame side at z >= 0.46, side spray heads at the rear corners.
8. Tri budgets: see caveats.
Minor, done: BridgeBeam depth rule + bolster param; SPMT layout='split' (shown), single power pack for side layout + `powerpacks`, ValueErrors, front/deck_front separated; outrigger pads inside vehicle width, `stow_clear`, `gap`; Lowbed chain box out of the gooseneck swing, articulation clamped +-75; Ute stripes, call-sign plates, flag bracket, deck at y=0 + deck_free; A.SPMT.Module 'turn' steering about a common centre; P.Load.Module inner skid runners + pipe radius cap; P.Load.Vessel lashing chains; mast foot pad; docstrings updated to measured sizes.

REFERENCE (X front, Y left, Z up; metres; sizes measured from builds)

PARTS - mvk/parts/special.py
- P.Outrigger - outrigger(span=4.2, extend=1.0, mount_z=0.74, width=2.4, section=0.26, pad=0.5, stow_clear=0.25, gap=0.0). Stabiliser beam with two jack legs. ORIGIN: beam centre, top of housing at mount (z=0 = mount height above ground mount_z). extend 0..1; stowed pads stay inside `width`; stow_clear = pad lift when stowed (9 = fully up); gap>0 = two half housings. Size: 0.5 x 4.7 x 1.04 extended, 2.36 wide stowed. Sockets: mount, pad_l, pad_r. 180-216 tris.
- P.Crane.Loader - crane_loader(pose='stowed', slew=0.0, reach=8.0, column=2.1). Knuckle-boom loader crane. ORIGIN: slew-ring base centre. pose 'stowed'|'work'|'reach'|'lift'; reach clamped 6-12. Stowed 0.70 x 1.61 x 2.31. Sockets: mount, top, hook. 216-324 tris.
- P.Load.Vessel - load_vessel(length=12.0, d=3.2, style='drum'|'column'). Pressure vessel on two saddles with lashing chains. ORIGIN: underside of saddles at centre. 12.3 x 3.8 x 4.08. Sockets: top, front, rear, saddle_f, saddle_r. 1108-1328 tris.
- P.Load.Transformer - load_transformer(length=6.0, width=2.6, height=3.4, radiators=True). ORIGIN: base centre. 6.45 x 4.04 x 5.28 with bushings. Socket: top. 1512-1680 tris.
- P.Load.BridgeBeam - load_bridge_beam(length=24.0, depth=0.0, n=1, spacing=1.6, bolster=0.45). Girder(s) on two bolsters; depth 0 = clamp(L/18, 0.9, 2.2). ORIGIN: underside of bolsters at centre. 24 x 2.5 x 1.93. Sockets: top, bolster_f, bolster_r. 236-352 tris.
- P.Load.Module - load_module(length=10.0, width=4.5, height=5.0, levels=2). Pipe-rack process module on skid. ORIGIN: base centre. 10.6 x 4.5 x 6.16. Socket: top. 892-1328 tris.
- P.Cab.Light.Pickup - cab_light_pickup(crew=True). Low-roof pickup cab. ORIGIN: front axle centre line on ground plane of the cab (same convention as P.Cab.Light). 3.53 (crew) / 2.88 x 2.28 (mirrors) x roof 1.75. Sockets: back, floor, axle_front, roof. 724 / 652 tris. Uses private helpers of mvk.parts.cabs and mvk.parts.light.
- P.Cab.Light.Van - cab_light_van(). Van cab, roof 2.19. Same origin and sockets. 2.73 x 2.28 x 2.19. 668 tris.

ASSEMBLY - mvk/assemblies/spmt.py
- A.SPMT.Module - spmt_module(lines=4, steer_angle=0.0, steer='crab'|'turn', deck_z=1.5). P.Platform.SPMT + 2 x lines P.Axle.SPMT. ORIGIN: ground, deck centre. 4 lines 5.74 x 2.43 x 1.51 (6000 tris); 6 lines 8.54 long (8904 tris). Sockets: deck, front, rear, side_l, side_r, axle_first, axle_last.

VEHICLES - mvk/vehicles/light.py (origin: ground, vehicle centre)
- V.Van - van(length=3.0, high_roof=False, roof_rack=False, steer=0.0). P.Cab.Light.Van + glue body, P.Wheel axles. 5.89 x 2.28 x 2.35 (2556 tris); high roof length 3.6: 6.49 L x 3.00 H. Sockets: hitch, roof, cab_roof, load, door_rear.
- V.Pickup - pickup(crew=True, bed=1.5, sports_bar=True, bullbar=False, ride=0.08, steer=0.0). P.Cab.Light.Pickup + bed. 5.28 x 2.28 x 1.83 (2644 tris); single cab bed 2.3: 5.52 L. Sockets: hitch, bed, roof.
- V.Ute.Service - ute_service(crew=False, tray=2.4, pod='service'|'toolboxes'|'none', flag=True, ride=0.08, steer=0.0). Mine service ute on P.Cab.Light. 5.54 x 2.28, roof 2.01, flag 4.5 (3212 tris). Sockets: hitch, deck, deck_free, roof, beacon.
- V.SPMT - spmt(lines=6, modules=1, layout='side'|'end'|'split', powerpack=True, powerpacks=1, load=None|'vessel'|'column'|'transformer'|'bridge_beam'|'module', load_length=0.0, steer_angle=0.0, cab=False). A.SPMT.Module x1-2 + power pack(s) + P.Load.*. 'split' needs modules=2 and a beam/column/vessel load. Default 11.97 x 2.43 x 1.80 (9180 tris); split bridge beam 30.6 L (12788 tris). Sockets: load, front, rear, deck_front, deck_rear, load_top (with a load).

VEHICLES - mvk/vehicles/special.py (origin: ground, middle of bare truck; all on A.Truck.CabChassis; all export front, rear, hitch, cab_roof)
- V.Truck.Auger - truck_auger(mast_angle=90.0, depth=-0.3, mast=9.0, auger_d=0.6, auger_len=5.0, outriggers=None, config='6x4'|'8x4', steer=0.0). Reuses P.Body.Flatbed, P.Mast.Drill, P.Auger, P.Outrigger. Drilling 10.29 L, 5.0 over pads, mast top 9.62; travel 9.53 x 2.65 (mirrors) x 4.12. Extra sockets: drill, auger_tip, mast_top, mast_pivot, deck.
- V.Truck.Crane - truck_crane(pose='stowed', slew=0.0, load=None|'container'|'lifting', reach=8.0, steer=0.0). Reuses P.Body.Flatbed, P.Crane.Loader, P.Outrigger, a container part. 9.56 x 2.80 (mirrors) x 3.69; 5820-6464 tris. Extra sockets: deck, crane, hook.
- V.Truck.Water - truck_water(length=5.6, d=2.4, cannon=True, cannon_yaw=0.0, spray=False, steer=0.0). Glue ellipse tank, pump, spray bar, cannon. 8.60 x 2.80 x 3.66 (stack; tank top 3.0); 6184 tris. Extra sockets: fill, spray_bar, pump, cannon.
- V.Truck.Lowbed - truck_lowbed(articulation=0.0, length=14.5, well=5.7, axles=3, sleeper=False, steer=0.0). Conventional tractor + glue low-loader on the fifth_wheel socket, P.Axle.Truck trailer axles. 19.08 x 2.55 x 3.87; 7706 tris. Extra sockets: load, deck_rear, kingpin, trailer_rear, hitch_front.

UPSTREAM ISSUES
- P.Cab.Light (mvk/parts/light.py): glasshouse too tall for a pickup and no roof-height / belt-line / crew-length params. I added P.Cab.Light.Pickup and P.Cab.Light.Van in my file using its private helpers (`_Shell`, `_pane`, `_side_extrude`, `_mirrors`, `_srect`) - fragile. Suggest folding them into P.Cab.Light as params or making the helpers public.
- P.Body.Van.Rear: fairing only 0.9 m and keyed to a 1.93 cab roof, so it cannot make a flush van. Suggest a cab-roof-height param.
- P.Axle.Truck: 952 tris each (steer 632). Puts V.Truck.Auger 8x4 over 8000 and Lowbed at 7706. Suggest about 500.
- P.Axle.SPMT: 672 tris each; 24 of them are 16.1k of a 2 x 6-line SPMT. Suggest 350-400.
- P.Auger: tri count jumps with its segment rule (802 at d=0.6 x 6 m). Suggest a segs cap.
- P.Mast.Drill: no head-offset param (limits auger_d to 0.8), no carrier / pivot socket, crown sheave hangs below the mast axis. Suggest an offset param and a pivot socket.
- A.Truck.CabChassis: no control over fuel tank / battery / air tank placement and no socket for the free frame-side stretch. I read object names (tank_fuel, battery, air_tanks, guard_rear) to find space - fragile. Suggest sockets `side_free_l` / `side_free_r` or a placement param.
- core `b.socket`: records the matrix at creation, so sockets parented to an empty that is moved later are stale. I defer socket creation; suggest resolving at commit.
- docs/ref_wheels.md: says drop=0.90 for P.Platform.SPMT; the real value is 1.15. Suggest deriving it from the socket.
- README: says Van and Pickup are built from P.Cab.Light; they now use the two new cab parts.
- mvk/vehicles/road.py `_Rig` helper is private, so I wrote my own `_Truck` in vehicles/special.py. Suggest one shared public helper.
- preview.py: string params with digits must be quoted in the spec (`config='8x4'`); bare `8x4` is a SyntaxError.