CABS + LIGHT-VEHICLE family: revised reference. Files: /Users/antony/projects/modular-vehicles/mvk/parts/cabs.py, /Users/antony/projects/modular-vehicles/mvk/parts/light.py.

Every major and minor review issue is fixed except the optional under-cab rail height (see P.Cab.Light). All 34 valid configs tested build as closed meshes (0 non-manifold edges, positive volume), 248-926 tris each. I looked at preview sheets for the changed items and at composites with the real P.Axle.Truck / P.Axle.Light (in /private/tmp/claude-501/s/575435718679/scratchpad/c2/). Not looked at individually: Cab.Operator excavator and loader styles, the cabover sleeper variant, the short loco.

One thing still weak: the crew-cab pickup still reads a bit sedan-like in the game-scale tile, though clearly better than before (higher sill, flared arches, steeper screen, daylight under it).

## Changes that affect assemblers
- **Light family section changed** (all four items together, they still mate): sill 0.30 → 0.42, belt 1.15 → 1.22. Roof stays 1.93.
- **P.Cab.Light `floor` socket** z is now 0.42 (was 0.30).
- **P.Cab.Operator / P.Cab.Haul `roof` socket** is now at (0, 0, H) for every style (was off-centre in x).
- **New socket** `front_top` on P.Cab.Operator.
- **New parameters**: `nose='ute'|'van'` on P.Cab.Light; `low=False` on P.Body.Van.Rear.
- **Van default roof** is now 2.35 m (was 1.93 flush); the old flush roof is `low=True`.
- **Van roof fairing** reaches 0.90 m forward of the van's origin, over the cab roof.
- **Rear bodies raise ValueError** for a length below the minimum or an explicit `axle` out of range. The default axle is still clamped into range.
- **Pickup default rear overhang** 1.05 → 1.0.
- **Conventional cab** is 0.16 m shorter in the nose (bumper front +1.22 → +1.06); sleeper is now mid-roof (+2.30) and 2.20 wide; stacks reach z +2.85 and stay inside 2.55 overall width.
- **Cabover** has a built-in rear wing and mud flap when the cab is too short to cover the tyre, so no separate guard is needed.
- **Loco cab** is rebuilt; overall x extent is now ±length/2 (no roof overhang).
- Registry names, origins and all other sockets are unchanged.

## mvk/parts/cabs.py
Truck cabs: ORIGIN on the centreline, z=0 at top of chassis rails (place at z = STD FRAME_TOP = 1.02), x=0 at the front axle. Steer axle goes at the `axle_front` socket (0, 0, -0.5); tyres dia 1.04 at y ±1.025.

**P.Cab.Truck.Conventional**: `cab_truck_conventional(sleeper=0.0, stacks=True)`
- Extent x: +1.06 (bumper) to -2.20 (day-cab rear wall), or -2.20-sleeper.
- Width: 2.44 over fenders and bumper, 2.55 over mirrors; stacks at y ±1.155 (day) or ±1.175 (sleeper), shields to ±1.255.
- Extent z: -0.62 (fender tips; bumper bottom -0.58) to +1.94 cab roof, +2.30 sleeper roof, +2.85 stack tops (3.87 m above ground).
- Stacks stand at x = rear wall + 0.12, with elbows running inboard to y ±0.45 at z -0.15.
- Cab-side fuel tanks: x -0.90 to -1.95, y ±0.55 to 1.17, z -0.55 to +0.07.
- Sockets: `back` (rear wall, 0, 0), `axle_front`, `roof` (-1.76, 0, 1.94; day-cab roof even with a sleeper).
- Shown: default, `sleeper=1.5`. Also tested 0.3 and 3.0.

**P.Cab.Truck.Cabover**: `cab_truck_cabover(sleeper=0.0, low=False)`
- Extent x: +1.38 front panel (bumper +1.45, visor +1.54) to -0.32-sleeper rear wall.
- Width 2.45 (low: 2.30), mirrors ±1.40 (low ±1.33).
- Extent z: -0.56 to +2.05 roof (low: +1.65, amber beacon bar to +1.76).
- Wheel arch radius 0.64 about (0, -0.5); a dark block fills between the wheels (y ±0.70, z -0.30 to +0.15).
- Rear wing: present when sleeper is under about 0.3. It extends to x = -0.70, with the mud flap down to z = -0.76. It stays below z = +0.15 and outboard of |y| 0.79, so bodies starting at `back` clear it. On the low cab the wing's outer edge is at ±1.19, proud of the 1.15 half-width body, because the tyres are wider than that cab.
- Air-intake stack: stands up to 0.17 m behind the rear wall at the left rear corner (y from hw-0.32 to hw-0.02, z 0.5 to roof). A body butted hard against `back` on the full width would touch it; leave 0.2 m or keep the body narrower there.
- Sockets: `back` (-0.32-sleeper, 0, 0), `axle_front`, `roof` (cab centre, 0, roof).
- Shown: default, `sleeper=0.6`, `low=True`.

**P.Cab.Operator**: `cab_operator(style='excavator'|'crane'|'loader')`
- ORIGIN centre of floor, operator faces +X, door on +Y with seam and amber grab rail.
- excavator and crane: 1.9 L × 1.3 W × 2.0 H. loader: 1.9 × 1.6 × 2.3 with mirrors to ±1.06.
- Roof visor reaches x +0.97 to +1.04. The crane floor window sits 0.02 below z=0.
- Sockets:
  - `roof` (0, 0, H)
  - `door` (0.3, hw, 0)
  - `front`, the front face at floor level: x 0.95 excavator, 0.90 loader, only 0.30 for crane because its lower front leans back
  - `front_top`, the front face at knee height: (0.95, 0, 1.0) excavator, (0.95, 0, 0.8) crane, (0.95, 0, 0.9) loader
- Bad style raises ValueError.

**P.Cab.Haul**: `cab_haul()`
- ORIGIN centre of floor.
- Extent x: -1.14 (roof overhang; walls -1.10) to +1.10, visor to +1.28. y ±1.00, mirrors ±1.45. z 0 to 2.20.
- Has a dark kick band round the base and door seams and grab rails on +Y.
- Sockets: `roof` (0, 0, 2.2), `door` (0.25, 1.0, 0), `front` (1.04, 0, 0).

**P.Cab.Loco**: `cab_loco(width=3.0, length=2.8, height=2.5, ends=2)`
- ORIGIN centre of floor, +X is the front (no.1) end.
- Walls are vertical to z 1.08, then the windscreen ends rake back 0.15 m. Low three-facet roof.
- Each windscreen end has paired screens, a visor, a headlight box standing 0.12 proud above them, and an amber handrail.
- Each side wall has an entry door with window and grab rails at the rear, with sliding windows ahead of it.
- `ends=1`: the rear wall is vertical with a door and window instead of screens.
- Extent x: ±length/2 (handrail +0.07). y ±width/2 (walls at width/2 - 0.03). z 0 to height, plus about 0.17 for horns and A/C.
- Sockets: `roof` (0, 0, height), `front` (length/2, 0, 0), `back` (-length/2, 0, 0).
- Tested: 3.0 × 2.8 × 2.5, `width=2.7, ends=1`, 2.4 × 1.6 × 2.0, `length=5`.

## mvk/parts/light.py
All origins are on the ground. Shared section: sill 0.42, half-width 0.975 to belt 1.22, 0.86 at z 1.85, 0.72 at roof 1.93. Arch flares make 2.00 overall width. Wheels: P.Axle.Light at z 0.37 (tyre dia 0.74, track 1.68). Wheel-arch radius 0.47, with a dark inner block spanning y ±0.60.

**P.Cab.Light**: `cab_light(crew=False, nose='ute')`
- ORIGIN: centreline, x=0 at the front axle.
- `nose='ute'`: long, high bonnet (pickup or service ute); bumper at +1.01.
- `nose='van'`: short falling bonnet, screen further forward; bumper at +0.86.
- Rear cut face at x -1.85 (crew: -2.65). Mirrors ±1.14.
- Extent z: 0.30 (chassis rails at y ±0.40, z 0.30 to 0.44, plus side steps) to 1.93.
- Sockets: `back` (xcut, 0, 0), where rear bodies attach by their origin; `floor` (xcut, 0, 0.42); `axle_front` (0, 0, 0.37); `roof`.
- Shown: default, `crew=True`, `nose='van'`.
- The reviewer suggested rails at z 0.42 to 0.56; I put them at 0.30 to 0.44, because at the suggested height they would be hidden inside the body.

**P.Body.Van.Rear**: `body_van_rear(length=3.0, high_roof=False, low=False, axle=None)`
- ORIGIN: centre of the front cut face; body runs to x = -length (bumper -0.07).
- Roof 2.35 by default, 2.65 with `high_roof`, 1.93 flush with `low` (which wins over `high_roof`).
- Unless `low`, the roof fairing reaches x = +0.90 above z 1.88, lying on the cab roof. It fits both the single and crew cab and looks best with `nose='van'`.
- Has sliding-door seams, rear doors with windows, tail lights.
- `length` at least 1.3. `axle` defaults to -(length-1.15) and must lie within -(length-0.55) to -0.55.
- Sockets: `axle_rear` (xa, 0, 0.37), `back` (-length, 0, 0), `roof` (-length/2, 0, roof z).
- Shown: default, `length=3.6, high_roof=True`, `low=True`.

**P.Body.Pickup.Bed**: `body_pickup_bed(length=1.6, axle=None)`
- ORIGIN: centre of the front face; runs to -length (step bumper -0.14).
- Bed floor z 0.80, bed rail 1.22 (bulkhead lip 1.25), hollow wheel tubs to 1.02 with 0.10 m of room over the tyre.
- Has tail lights and chassis rails underneath.
- `length` at least 1.2. `axle` defaults to -(length-1.0).
- Sockets: `axle_rear`, `back`, `bed` (-length/2, 0, 0.80).
- Shown: default, `length=2.3`.

**P.Body.Light.Tray**: `body_light_tray(length=2.4, axle=None, toolbox=True)`
- ORIGIN: centre of the front face; deck starts at x -0.04.
- Deck top z 0.98, drop sides to 1.24, headboard to 1.92, width 1.95.
- Chassis rails at y ±0.40, z 0.30 to 0.62, with bearers above.
- Has mudguards, a light bar, and under-tray toolboxes when there is room ahead of the wheel.
- `length` at least 1.4. `axle` defaults to -(length-1.1).
- Sockets: `axle_rear`, `back`, `deck` (centre of deck top, z 0.98).
- Shown: default, `length=3.0`.

## Typical assembly
```python
cab = b.add(cab_light(crew=True))
b.add(axle_light(steer=True, drive=False), at=(0, 0, 0.37))
r = b.attach(body_pickup_bed(), to=cab, socket="back")
b.attach(axle_light(), to=r, socket="axle_rear")
```
- Van: `cab_light(nose='van')` + `body_van_rear()` is 5.9 m long with a 3.70 wheelbase.
- Crew pickup is 5.3 m long with a 3.25 wheelbase.
- Trucks: `b.add(cab, at=(0, 0, STD["FRAME_TOP"]))` with the steer axle at (0, 0, STD["ROAD_AXLE_Z"]).

Private helpers that light.py imports from cabs.py: `_Shell`, `_pane`, `_arc`, `_side_extrude`, `_mirrors`, `_srect` (new).