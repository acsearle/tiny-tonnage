CHASSIS FAMILY REFERENCE - /Users/antony/projects/modular-vehicles/mvk/parts/chassis.py (all 30 show-configs build, 96-1708 tris)

All review issues are addressed (blocker, 7 majors, 7 minors). Fit was checked with trial rigs and a mesh-overlap check against the current sibling parts: only intended contacts remain. Sibling modules changed while I worked (cabs, wheels, bodies), so the haul frame and truck rail ends follow their CURRENT state, not the review's.

Rig script: /private/tmp/claude-501/s/575435718679/scratchpad/cz/rig2.py; rig renders (Haul.png, HaulBare.png, SemiSkeletal.png, Semi20.png, Semi2x20.png, SemiLowbed.png, SemiFlat.png, Rigid.png, Wagons.png, SPMT.png) are in the same folder.

## Conventions
- TRUCK origin: centreline, x=0 at front axle, z=0 at rail top (mount at z=STD FRAME_TOP=1.02).
- TRAILER origin: kingpin, z=0 at the coupler plate underside (mount at z=STD FIFTH_WHEEL_Z=1.25), frame runs -X.
- SIDE-MOUNT (tanks, battery box, exhaust): y=0 at the outer face of the LEFT rail, z=0 at rail top, part hangs +Y; use scale=(1,-1,1) for the right side.
- Deck surfaces now use material "dark" (was "cargo").

## Changes to names, sockets and defaults
- **P.Chassis.Truck**: new params `rear_axles`, `cab_back`; new sockets `axle_rear_1/_2`; `body`, `exhaust_*` and `tank_*` sockets moved; rails stop 0.5 m short of `front_overhang`.
- **P.Chassis.Trailer.Skeletal**: new param `gooseneck`; non-gooseneck and 20 ft seat is raised 0.15 m; 20 ft bay is tail-aligned; new socket `deck_mid`; 20 ft show-config is now length=6.5.
- **P.Chassis.Trailer.Flat**: new param `headboard` (default True); landing socket moved from x=-2.5 to -2.7.
- **P.Chassis.Trailer.Lowbed**: defaults changed (length 14.5, well 5.7, well_z 0.60, rear_z 1.20); new param `axles`; new socket `deck_end`; `landing` socket moved and rotated 180 degrees.
- **P.Underframe.Wagon**: `pivot_z` default 0.9 -> 0.74.
- **P.Platform.SPMT**: axle sockets z -0.60 -> -0.35.
- **P.PowerPack.SPMT**: lowered (top +0.10).
- **P.Frame.Haul**: new param `hinge_z`; new sockets `strut_front_l/r`, `strut_rear_l/r`, `pivot`; deck now ends at x=0 so the `deck` socket x moved 0.47 -> 1.49; `body_rest` z 2.58 -> 2.71. `hinge` and `hoist_l/r` are unchanged, because the current P.Body.Dump.Rock is keyed to them (I did not apply the review's hoist move).

## Road truck

**P.Chassis.Truck** - `chassis_truck(length=8.0, front_overhang=1.4, wheelbase=None, engine=True, rear_axles=1, cab_back=-0.34)`
- Ladder frame with engine, gearbox and prop shaft. Truck origin.
- Nominal x from +front_overhang to front_overhang-length; rails and mount plate actually end at front_overhang-0.5 (0.90 by default).
- y ±0.43 (hangers ±0.50); z 0..-0.28 (sump -0.56, engine top +0.38, hidden in a cab).
- `wheelbase` None = length-front_overhang-1.9; clamped to 2.4..length-front_overhang-0.6.
- `rear_axles=2`: tandem at ±0.675 about the bogie centre, with trunnion bracket and inter-axle shaft.
- `cab_back` only positions sockets: -0.34 Cabover, -0.94 Cabover(sleeper=0.6), -2.2 Conventional.
- Sockets (defaults):
  - `cab` (0,0,0); `front` (1.4,0,0); `rear` (-6.6,0,0)
  - `axle_front` (0,0,-0.5); `axle_rear` (-wheelbase,0,-0.5), the bogie centre
  - `axle_rear_1` and, for tandem, `axle_rear_2`: the individual axles, front to rear
  - `fifth_wheel` (xr+0.3,0,0)
  - `body` (cab_back-0.60,0,0) = -0.94
  - `exhaust_l/r` (cab_back-0.30, ±0.43, 0)
  - `tank_l/r` (-1.64, ±0.43, 0): centre of a 1.2 m tank behind the front tyre and stack, or mid-gap if the gap is shorter
- Caveats:
  - The prop shaft ends at the P.Axle.Truck `input` socket (axle +0.38).
  - P.Cab.Truck.Conventional has its own stacks and side steps: skip P.Exhaust.Stack and the side tank, or use wheelbase ≥ 5.2 so they fit behind the cab.

**P.FifthWheel** - `fifth_wheel()` (unchanged)
- Origin: kingpin lock centre on the underside (sits on the rail top). x -0.50..0.46, y ±0.47, z 0..0.23.
- Socket `kingpin` (0,0,0.23).

**P.Tank.Fuel** - `tank_fuel(length=1.2, d=0.65, shape='round'|'rect', step=True)` (unchanged)
- Side-mount, x at mid length. y 0..d+0.2, z -0.02..-(d+0.03).

**P.Box.Battery** - `box_battery()` (unchanged)
- Side-mount. x ±0.38, y 0..0.78, z -0.04..-0.64.

**P.Tank.Air** - `tank_air(n=2, length=0.9, d=0.28)` (unchanged)
- Side-mount.

**P.Exhaust.Stack** - `exhaust_stack(height=2.6, shield=True)`
- Side-mount, stack centre at y=+0.24. x -0.18..0.25, y -0.10..0.42, z -0.40..height.
- The inlet now runs under the rail; the stay post has a foot plate on the rail web.

**P.Underrun.Rear** - `underrun_rear(width=2.4, drop=0.50, hanger_y=0.39, lights=True)` (unchanged)
- Origin: chassis `rear` socket; bar rear face at x=0.

**P.Bumper.Front** - `bumper_front(width=2.5)`
- Origin: chassis `front` socket. x -0.54..+0.16, z -0.64..-0.21.
- For cab-less or special chassis only: both truck cabs carry their own bumper.

## Semi-trailers

All have sockets `kingpin` (origin), `bogie` (bogie centre, z=-0.73: place P.Axle.Truck at ±0.675, or -1.35/0/+1.35 for a tridem), `landing`, `rear`.

**P.Chassis.Trailer.Skeletal** - `chassis_trailer_skeletal(length=12.4, kingpin_setback=0.8, rear_overhang=2.7, gooseneck=True)`
- `gooseneck=True` (only when length ≥ 12.3): neck stands +0.12 over the first 3.3 m, inside a 40 ft tunnel. Seat z=0 (1.25 above ground). Carries ONE 40 ft box.
- `gooseneck=False`, or any length < 12.3: straight frame, seat raised to z=+0.15 (1.40 above ground). At 12.4 it carries 2 x 20 ft or 1 x 40 ft.
- Bay is front-aligned at 12.4 and tail-aligned for 20 ft.
- y ±1.22, z down to -0.81.
- Sockets (default): `deck` (0.8,0,0), the container's front bottom edge; `deck_rear` (-11.39,0,0); `deck_mid` (-5.3,0,0), 40 ft only; `bogie` (-8.9,0,-0.73); `landing` (-3.05,0,-0.40); `rear`.
- For 2 x 20 ft: attach the front box by its `front` to `deck` and the rear box by its `rear` to `deck_rear`.
- 20 ft config `(length=6.5, kingpin_setback=0.5, rear_overhang=1.9)`: `deck` (0.06,0,0.15), `deck_rear` (-6.0,0,0.15), `bogie` (-4.1), `landing` (-2.35).
- Caveat: tractor frame must end ≤ 1.6 m behind its bogie centre.

**P.Chassis.Trailer.Flat** - `chassis_trailer_flat(length=13.6, deck=True, kingpin_setback=1.6, rear_overhang=4.3, side_guards=True, headboard=True)`
- Deck top z=+0.20 (STD TRAILER_DECK_Z). The 1.2 m headboard stands just ahead of the deck front, x up to kingpin_setback+0.16.
- Raves have stake pockets. y ±1.28.
- `deck=False`: bare frame (y ±0.59; underrun 2.4 wide), load plane at beam top z=+0.16.
- Sockets (default): `deck` = `body` (1.6,0,0.20); `deck_rear` (-12.0,0,0.20); `bogie` (-7.7,0,-0.73); `landing` (-2.7,0,-0.40); `rear`.
- Caveat: tractor frame ≤ 1.8 m behind its bogie centre.

**P.Chassis.Trailer.Lowbed** - `chassis_trailer_lowbed(length=14.5, well=5.7, kingpin_setback=1.0, well_z=0.60, rear_z=1.20, axles=3)`
- Layout along x: neck from +setback to -2.6 (underside flat to -2.3, top +0.42); well starts at -3.1; 0.5 m ramp; rear deck to the tail.
- Well is 0.22 deep with 0.38 m ground clearance, side beams with outrigger brackets; plate is 2.35 wide, 2.55 over the brackets.
- Tail has ramp stubs (+0.55), a light board and an underrun bar.
- `well` is clamped to length - setback - 3.6 - ((axles-1)·1.35 + 1.5), so the rear deck always covers the bogie.
- Sockets (default): `deck` (-3.1,0,-0.65), well front; `deck_end` (-8.8,0,-0.65); `deck_rear` (-9.3,0,-0.05); `bogie` (-11.4,0,-0.73); `landing` (-2.75,0,-0.40); `rear` (-13.5,0,-0.05).
- `landing` is rotated 180° about Z: use `b.attach` so P.LandingGear (default width 1.3) straddles the neck girders and braces forward to the gussets.
- Caveat: tractor frame ≤ 1.6 m behind its bogie centre.

**P.LandingGear** - `landing_gear(height=0.85, extended=True, width=1.3)` (unchanged)
- Origin: top mount on the centreline. Legs reach z=-height (extended) or -height+0.30.
- Use `extended=False` when coupled.

## Rail

**P.Underframe.Wagon** - `underframe_wagon(length=14.0, style='flat'|'spine'|'well', pivot_z=0.74, width=2.7)`
- Origin: wagon centre, z=0 at top of rail. x ±length/2.
- Sockets:
  - `bogie_front/rear` (±(length/2-1.9), 0, pivot_z): attach A.Bogie.Rail with child_socket `pivot`
  - `coupler_front/rear` (±length/2, 0, 0.88); rear is rotated 180°
  - `deck`, `deck_front`, `deck_rear`: the load plane
- `flat`: deck top 1.10, deck ends at ±length/2.
- `spine`: container seat 1.10 with twist-lock stubs at 20 ft pitch, `deck_front/rear` at ±6.096 for 14 m. Bolsters over the bogies are now shallow.
- `well`: floor top z=0.33, clear well length = length-7.2 (19.6 gives 40 ft, 14.0 gives 20 ft), `deck_front/rear` at the well ends. Width is forced ≥ 2.9. End bulkheads are vertical; there are corner locating stubs.
- Over the bogies nothing is below z=0.97 except the centre sill and bolster centre (|y|<0.72) and the side sills (|y|>1.2).

## SPMT

**P.Platform.SPMT** - `platform_spmt(lines=4)`
- Origin: centre of the deck top (mount at z=STD SPMT_DECK_Z=1.5). Length lines·1.4, width 2.43.
- Spine is 0.70 wide and 0.60 deep; cross beams and pads go only to -0.35.
- Sockets: `axle_<i>_l/r` (i=1..lines from the front) at (x, ±0.72, -0.35). A default P.Axle.SPMT (drop 1.15) attached by its origin gives a 1.50 m deck.
- `front` (+L/2,0,0); `rear` (-L/2,0,0), rotated 180°.

**P.PowerPack.SPMT** - `powerpack_spmt(cab=False)`
- Origin: coupling face centre at deck-top level; extends +X. Attach to the platform `front` or `rear`.
- x 0..3.5 (4.45 with cab), y ±1.18, z -1.15..+0.10 (exhaust +0.30, cab roof +0.60).

## Mining haul truck

**P.Frame.Haul** - `frame_haul(length=11.0, wheelbase=5.9, deck_w=7.0, deck_z=4.3, hinge_z=2.78)`
- Origin: centreline, x=0 at front axle, z=0 at GROUND. x +3.6..3.6-length, y ±deck_w/2, z up to deck_z+1.1.
- Operator deck now spans x 0..2.98 only; the body's front wall covers the rest.
- Rails bridge over the rear axle housing, with a pad top at 2.71 where the body stringers rest.
- The frame includes: front strut cross beam with caps, steering cross member, rear suspension cylinders, A-frame pivot tube, hoist brackets, mud flaps, and outboard tanks at y ±2.4.
- Sockets (default):
  - `axle_front` (0,0,1.8); `axle_rear` (-5.9,0,1.8)
  - `hinge` (-6.85,0,2.78): attach P.Body.Dump.Rock with child_socket `hinge`
  - `hoist_l/r` (-4.0, ±1.25, 1.95) = the body's `eye_l/r`
  - `strut_front_l/r` (0, ±1.78, 3.82); `strut_rear_l/r` (-6.54, ±0.72, 2.04); `pivot` (-3.31,0,1.9)
  - `cab` (1.55, 2.25, 4.3); `deck` (1.49,0,4.3); `body_rest` (-4.25,0,2.71)
- Works with P.Axle.Haul.Front `crossmember=True` or `False`.
- `wheelbase` is clamped to 3.5..length-5.1.
- Caveat (not chassis): P.Cab.Haul's roof (6.5) pokes about 0.1-0.45 m into the default P.Body.Dump.Rock canopy. Raise the body's `canopy_rise`, or have the cab and body owners agree.

## Not built
P.Frame.Articulated.Front / .Rear, the permitted skip.