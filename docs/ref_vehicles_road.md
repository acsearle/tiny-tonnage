ROAD FAMILY — revised reference

All 5 major review issues are fixed and all the minor ones except the 5 mm flatbed rave width (upstream part). Every show config of the three road modules builds with no errors or swing warnings, and every show config is inside its triangle budget. I rendered and read about 25 sheets over three rounds; the final docstring-only edits were build-checked but not re-rendered.

One thing outside my assigned files: I created `/Users/antony/projects/modular-vehicles/mvk/parts/road.py`, because the review asked for the road-specific parts to live in `mvk/parts`. `mvk/assemblies/road.py` re-exports `load_pipes`, `load_lumber` and `chassis_dolly`, so `mvk/vehicles/rail.py` still imports unchanged.

Two budget overruns remain, both on non-default combinations:
- **4-trailer road trains:** tipper 21,282, tank 22,682, flatbed with pipes 23,866 (budget 20,000). The default 3-tipper train is 16,720 and 4 container trailers are 19,498.
- **6x4 low-cab tractor + dual-tyre tipper trailer:** 8,254 (budget 8,000).

## What changed against the review
- **Flatbed headboard vs stack:** every trailer now stays inside a 2.05 m front swing radius (`TRAILER_SWING`) and every tractor keeps 2.15 m clear ahead of the fifth wheel (`CAB_CLEAR`). The chassis stack is dropped automatically on tractors where it would stand inside that circle (sleeper cabover); day and low cabovers keep it. `V.Truck.Articulated` and `V.Truck.RoadTrain` print `MVK: WARN` if a combination does not clear; none of the 40-odd combinations I built does.
- **`articulation` sign:** flipped. Positive is a left turn (tail swings to +Y), same sign as `steer`.
- **Road train:** `snake` is replaced by `bend` (degrees per trailer, cumulative arc, split half at the drawbar eye and half at the dolly fifth wheel) plus a true alternating `snake`. Bent or articulated vehicles are re-centred in y as well as x.
- **Triangles:** new `P.Axle.Trailer` (348 tris, against 820 for the trailer `P.Axle.Truck`) is used on all trailer and dolly axles. Articulated show configs are now 6,396–7,598.
- **Length:** new `fifth_wheel_lead` (0.6 on 4x2 cabover tractors, bumper to kingpin 4.55 m). Box trailer uses kingpin setback 1.6 with the underrun flush, so kingpin to rear is 12.00 m. Cabover combinations measured from the sun visor (0.09 ahead of the bumper): container 16.39, box/reefer 16.64, flatbed 16.66.
- **Deflector:** new `P.Deflector.Roof`, fitted automatically on full-height cabovers in front of box, reefer, container and tall flatbed loads. EU box height is now 2.59 (4.00 m overall); the conventional combination keeps 2.7 (4.11 m).
- **Cabover tipper:** canopy underside is 0.12 above the roof and the canopy is 0.75 long. The headboard is still about 0.8 above the tray sides; that is inherent with a 1.4 m tray behind a 3.07 m cab.
- **Bogies:** tank trailer rear overhang 3.1 / 2.4; 2-axle skeletal 2.0.
- **Pipes:** 2.44 m wide, chocks inside the footprint.
- **Hygiene:** parts moved to `mvk/parts/road.py`; `tray_load` is public; the rigid reefer nose is `P.Reefer.Unit`; the lamp bar is one helper, `lamp_bar()`.

## mvk/parts/road.py
| Item | Function and parameters | Origin | Size / tris | Sockets |
|---|---|---|---|---|
| `P.Axle.Trailer` | `axle_trailer(dual=True, track=0.0, d=1.04, w=0.29)`; super-single is `dual=False, w=0.385` | axle centre, mount at z=0.52 | 2.50 wide dual, 2.49 super-single; 348 | `spring_l/r`, `wheel_l/r`, `ground` |
| `P.Chassis.Dolly` | `chassis_dolly(axles=2, drawbar=2.3)` | bogie centre at rail top | x -1.43..+3.62; 324 | `fifth_wheel`, `bogie`, `eye`, `rear` |
| `P.Deflector.Roof` | `deflector_roof(width=2.1, length=1.25, height=0.85)` | rear edge centre at roof level, runs +X | 48 | `top` |
| `P.Reefer.Unit` | `reefer_unit(width=1.8, height=1.0, depth=0.42)` | top-centre of mounting face, hangs down, projects +X | 60 | none |
| `P.Load.Pipes` | `load_pipes(length=12.0, width=2.4, d=0.6, rows=2)` | footprint centre on deck | 12.0 x 2.44 x 1.24; 892 | `top` |
| `P.Load.Lumber` | `load_lumber(length=12.0, width=2.4, tiers=3, pack_l=4.0)` | footprint centre on deck | 11.9 x 2.38 x 1.87; 756 | `top` |

Helper: `lamp_bar(m, x, z=-0.19, width)`.

## mvk/assemblies/road.py
Helpers: `truck_cab(style)`, `cab_back_x`, `body_front_x`, `default_fifth_wheel_lead(config, cab)`, `default_wheelbase(config, tractor, cab, fifth_wheel_lead)`, `trailer_axle(singles)`, `tray_load(b, body, bi, load, tray_l, tray_w, height)`. Constants: `TRAILER_SWING=2.05`, `CAB_CLEAR=2.15`, `UNDERRUN=0.15`, `SKELETAL_LOADS`, `FLATBED_LOADS`.

Cab styles: `cabover`, `cabover_sleeper`, `low`, `conventional`, `conventional_sleeper`.

**A.Chassis.Truck** — `chassis_truck_rolling(config='6x4', wheelbase=0, rear_overhang=0, tractor=False, cab='cabover', exhaust=True, steer=0, fifth_wheel_lead=-1)`
- Origin: front axle, on the ground.
- config `4x2` | `6x4` | `8x4`. Default tractor wheelbase: 3.7 (4x2 cabover), 4.04 (6x4 cabover), 4.65 / 4.7 (conventional 4x2 / 6x4).
- Sockets: `cab`, `body`, `fifth_wheel` (tractor only), `rear`, `hitch`, `axle_rear`, `front`.
- Reuses: P.Chassis.Truck, P.Axle.Truck, P.Mudguard.Truck, P.Tank.Fuel, P.Box.Battery, P.Tank.Air, P.Exhaust.Stack, P.FifthWheel or P.Underrun.Rear.
- 3,296–4,984 tris.

**A.Truck.CabChassis** — `truck_cab_chassis(config='4x2', cab='cabover', wheelbase=0, rear_overhang=0, tractor=False, exhaust=True, steer=0, fifth_wheel_lead=-1, deflector=0.0)`
- Origin as above. Adds P.Cab.Truck.* and optionally P.Deflector.Roof.
- Sockets: those of A.Chassis.Truck plus `cab_back`, `roof`.
- 4,048–5,756 tris.

**Trailers** — origin at the kingpin, z=0 at the coupler plate (1.25 above ground), running to -X. All have sockets `kingpin`, `ground`, `bogie`, `rear`, `hitch` (at the underrun bar, 0.85 above ground). All run on P.Axle.Trailer, P.Mudguard.Truck (not the skeletal) and P.LandingGear.

| Item | Function and parameters | Extent x | Extra sockets | Reuses | Tris |
|---|---|---|---|---|---|
| `A.Trailer.Skeletal` | `trailer_skeletal(length=40, axles=2, load='none', coupled=True)`; load `none`, `40`, `40hc`, `40reefer`, `2x20`, `20`, `20tank` | +0.88..-11.75 (40 ft), +0.60..-6.15 (20 ft) | `deck`, `deck_rear`, `top` | P.Chassis.Trailer.Skeletal, P.Container.ISO / Tank | 1,708–2,608 |
| `A.Trailer.Flatbed` | `trailer_flatbed(length=13.6, axles=3, load='none', coupled=True, singles=True)`; `length` is overall, headboard to underrun; load `none`, `40`, `2x20`, `20`, `pipes`, `lumber` | +1.58..-12.02 | `deck`, `deck_rear`, `load` | P.Chassis.Trailer.Flat, loads | 2,896–3,788 |
| `A.Trailer.Box` | `trailer_box(length=13.6, axles=3, reefer=False, coupled=True, singles=True, height=2.59)`; reefer body is 0.25 shorter so its nose unit stays in the swing circle | +1.6..-12.0 (reefer unit to +1.80) | `top`, `rear_sill` | P.Chassis.Trailer.Flat(deck=False), P.Body.Box | 2,788 / 2,860 |
| `A.Trailer.Tank` | `trailer_tank(length=11.0, axles=3, d=2.5, section='ellipse', coupled=True, singles=True)` | +1.18..-10.05 | `top`, `outlet` | P.Body.Tank | 3,492 |
| `A.Trailer.Tipper` | `trailer_tipper(length=9.2, axles=3, tilt=0, load=0, coupled=True, singles=False, height=1.7)` | +1.18..-8.25 | `load`, `hinge` | P.Body.Dump, P.Load.Heap | 2,624 |

**A.Dolly.Converter** — `dolly_converter(axles=2, drawbar=2.3)`
- Origin: ground, under the fifth wheel. x -1.43..+3.62, 1.25 high, 1,420 tris.
- Sockets: `fifth_wheel`, `eye`, `rear`.
- Reuses: P.Chassis.Dolly, P.FifthWheel, P.Axle.Trailer, P.Mudguard.Truck.

## mvk/vehicles/road.py
Every vehicle has its origin on the ground at the middle of its length, +X front, and sockets `front`, `rear`, `cab_roof`, `hitch`. `cab` is `cabover` | `low` | `conventional`.

| Item | Function and parameters | Default size (L x W x H) | Extra sockets | Body / trailer reused | Tris (show configs) |
|---|---|---|---|---|---|
| `V.Truck.Tractor` | `truck_tractor(cab='conventional', config='6x4', sleeper=False, steer=0, deflector=0.0)` | 7.28 x 2.55 x 3.87; cabover 4x2 sleeper 6.21 x 2.80 x 3.07 | `fifth_wheel` | — | 4,286 / 3,652 |
| `V.Truck.Box` | `truck_box(config='4x2', cab='cabover', length=7.2, height=2.6, reefer=False, steer=0)` | 9.83 x 2.80 x 3.66 | `load`, `top`, `rear_sill` | P.Body.Box, P.Reefer.Unit | 4,516 / 4,806 |
| `V.Truck.Flatbed` | `truck_flatbed(config='6x4', cab='cabover', length=7.6, stakes=False, load='lumber', steer=0)`; load `none`, `lumber`, `pipes`, `20`, `20tank` | 10.23 x 2.80 x 3.66 | `load` | P.Body.Flatbed, loads, containers | 4,014–6,276 |
| `V.Truck.Tanker` | `truck_tanker(config='6x4', cab='conventional', length=6.2, d=2.2, section='round', steer=0)` | 9.88 x 2.55 x 3.93 | `top`, `outlet` | P.Body.Tank | 5,418 / 7,128 |
| `V.Truck.Mixer` | `truck_mixer(config='8x4', cab='low', drum_tilt=13, steer=0)` | 8.69 x 2.65 x 3.92 | `hopper`, `chute`, `drum_mouth` | P.Body.Mixer | 7,126 / 5,648 |
| `V.Truck.Dump` | `truck_dump(config='6x4', cab='conventional', length=0, height=1.4, tilt=0, load=0.7, steer=0)` | 8.58 x 2.55 x 3.87 | `load`, `hinge`, `top` | P.Body.Dump, P.Load.Heap | 4,858–6,316 |
| `V.Truck.Articulated` | `truck_articulated(trailer='container', cab='cabover', load='default', config='auto', sleeper=True, axles=0, articulation=0, tilt=0, steer=0, deflector=True)`; trailer `container`, `box`, `reefer`, `tank`, `flatbed`, `tipper` | 16.39 x 2.80 x 3.84 | `fifth_wheel`, `top`, `rear_hitch` | any A.Trailer.* | 6,396–7,598 |
| `V.Truck.RoadTrain` | `truck_road_train(trailers=3, trailer='tipper', load='default', bend=0, snake=0)` | 38.75 x 2.55 x 3.87 (2 trailers 26.98, 4 trailers 50.53) | `fifth_wheel`, `rear_hitch` | A.Trailer.*, A.Dolly.Converter | 16,720 / 12,858 |

Other articulated lengths: cabover tank 14.69, tipper 12.89; conventional day cab box 17.45 x 4.11, container 17.20, tank 15.51, tipper 13.70 (sleeper adds 1.5).

Show configs changed: `V.Truck.RoadTrain` now shows `{}` and `(trailers=2, trailer='tank', bend=8)`. In `preview.py` specs, quote values such as `load='2x20'` or `config='4x2'`.

## UPSTREAM ISSUES
- **P.Chassis.Trailer.Flat (chassis.py):** raves and stake pockets reach ±1.28, so the deck is 2.56 wide against ROAD_W 2.55. Fix: put pockets and raves at `W/2 - 0.035`.
- **P.Chassis.Trailer.* / P.Underrun.Rear (chassis.py):** `_underrun` puts the bar 0.12–0.15 behind the `rear` socket, while the docstrings say the rear face is flush. I shorten the frames by 0.15 to compensate. Fix: make the bar flush, or add a `rear_bumper` socket.
- **P.Axle.Truck (wheels.py):** no low-detail option. `P.Axle.Trailer` could move into wheels.py as `P.Axle.Truck(lod='low')`; a 2-ring groove between the duals would cost about 96 tris.
- **P.Cab.Truck.Cabover (cabs.py):** the air-intake snorkel stands 0.14 behind the rear wall up to roof height, which limits the tipper cab-protector canopy to 0.75 m. There is no `high_roof` option either. Fix: move the snorkel onto the side wall, and add `high_roof` (+0.5 m).
- **P.Body.Box(reefer=True) (bodies.py):** the nose unit is fixed at 1.75 high, hanging down to height-1.9, so a rigid truck cannot use it. Fix: add a `reefer_drop` or unit-height parameter and reuse `P.Reefer.Unit`.
- **P.Body.Dump (bodies.py):** the canopy gussets always run to 0.8 of the canopy length at full headboard height. A `gusset` parameter would let the canopy reach further over a full-height cab.
- **mvk/vehicles/rail.py:** imports `load_pipes` and `load_lumber` from `mvk.assemblies.road`; it should import from `mvk.parts.road`. The re-export keeps it working.
- **mvk/vehicles/special.py `V.Truck.Lowbed(articulation=...)`:** by its bounds (y -6.05..+1.61 at articulation=25) it still uses the old sign, where positive swings the tail to -Y. It should match `V.Truck.Articulated`, where positive is a left turn with the tail to +Y.
- **docs/ref_*.md and README:** they do not list `mvk/parts/road.py` or the new parts.