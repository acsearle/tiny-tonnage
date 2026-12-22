PORT FAMILY: review fixes applied. All 4 major issues and 5 of the 6 minor ones are fixed (STS proportions only partly, and the container tint needs upstream); every show-config of both modules builds and was re-rendered and inspected.

Files: `/Users/antony/projects/modular-vehicles/mvk/parts/port.py`, `/Users/antony/projects/modular-vehicles/mvk/vehicles/port.py`. Previews are in `/Users/antony/projects/modular-vehicles/out/previews/`; edge-pose sheets are in `/private/tmp/claude-501/s/575435718679/scratchpad/p2/`.

Not checked: a tractor coupled to a real trailer (the clearance is from arithmetic only), and the yard gantries with a block placed on the `stack` socket (socket numbers only).

## What changed against the review

| Item | Severity | Outcome |
|---|---|---|
| V.Forklift.Heavy | major | With a container, lift is now clamped so the box clears the ground by 0.2 m (min lift 0.75 for a 9'6" box; bounds min z = -0.01). Docstring corrected to 0..16 m, 6-high. |
| V.ReachStacker | major | Stowed pose now measures 11.57 L x 4.15 W x 4.62 H on a 6.5 m wheelbase. `boom_angle` goes down to 0 and the stowed show-config uses it. |
| V.StraddleCarrier | major | Lift now reaches 9.1 m with a 9'6" box (3 high-cubes stack to 8.69). New `high_cube=True` param. Guided hoist frame added. Width over the wheel forks is 5.06 m. |
| V.Crane.STS trolley range | major | Trolley clamped to -(gauge + backreach - 4) .. outreach - 3, i.e. -46.5 .. +57. At the landside limit the cab stops inside the end tie. Range is in the docstring. |
| RTG / RMG | minor | Girders are now span + 4.0 with the end ties moved out; trolley clamped to +-(span/2 - 2.3). New `steer=0|90` on the RTG. With-container lengths are in the docstrings. |
| STS forestays | minor | Stays now fold 40/60, up and landward; by calculation the inner knuckle at 80 degrees sits near (x 6.8, z 92.9), about 19 m from the boom. `boom_angle=45` added to the show list. |
| STS proportions | minor | House is now 16 x 9 x 6 with a matching deck; girders deepened from 2.4 to 2.8 m; side diagonal thickened to 1.0 m. |
| V.Tractor.Terminal | minor | Rear rail removed; a 0.3 m step with kick plate stops 1.6 m ahead of the kingpin. Cab floor dropped to FRAME_TOP + 0.2, roof now 3.25 m. |
| P.Mast.LiftTruck | minor | Outer uprights 0.55 deep, inner stage offset forward, crosshead with two chain sheaves and chain runs. Side-on depth is now about 0.8 m of structure. |
| Stack / lane sockets | minor | Both lane positions now come from one helper in `parts/port.py`; a block on the RTG `stack` socket has its `lane` at 8.67, the same as the crane's. Tint still needs upstream. |

Where I departed from the reviewer:
- **Reach stacker boom length:** I kept it at 8.0 m, not 7.6. At 7.6 on the 6.5 m wheelbase a carried container would sit inside the front tyres and fenders. The boom now also auto-extends until a low-carried box clears the fender noses.
- **Reach stacker cab:** it sits 0.2 m down in a well in the frame (roof 3.41) rather than at 1.3 m, and the lift-ram trunnion moved from under the boom to its flanks so the boom can lie flat above the cab.
- **Straddle carrier height:** 13.7, not 14.2. The spreader headblock now nests up into the top frame, which gives the lift without the extra height; overall is 15.4 m against the brief's 15.5.
- **Straddle carrier width:** I used a 0.45 m tyre and a thinner strut instead of closing the tyre-to-strut gap, which would have had the strut touching the tyre. It is 5.06 over the forks, 5.24 over the wheel hubs.
- **Straddle carrier cab:** moved into the side-frame plane ahead of the front-left column. In the old position a fully lifted 40 ft box passed through the cab landing.
- **STS second diagonal:** the reviewer's member would run nearly parallel to the existing one from the same node. I added a horizontal upper strut between the legs at the diagonal's top node instead.
- **STS girder depth:** 2.8, not 3.0.

Side effects to know about:
- At `boom_angle=45` the outer forestay knuckle rises to 103 m, above the boom tip (90 m). That is inherent in a two-link stay of that length.
- Show-config names changed for four items, and I deleted the four stale PNGs: the stowed reach stacker, the lifted straddle carrier, the 16-wheel RTG and the short lift-truck frame.
- `P.Frame.LiftTruck` and `P.Boom.Telescopic` have new defaults and socket positions (listed below).

## Reference: mvk/parts/port.py

Constants and helpers: `PORT_TIRE_D`/`PORT_TIRE_W` (1.6 / 0.5), `STRADDLE_TIRE_W` (0.45), `STRADDLE_STRUT` (0.24), `YARD_ROW_PITCH` (2.84), `YARD_LANE_W` (3.5), `YARD_GAP` (0.7), `TOPLIFT_H` (1.6), `MAST_CARRIAGE_Z0` (1.3), `bogie_rtg_drop(d)`, `straddle_wheel_xs(d, wheels)`, `yard_lane_offset(rows, row_pitch)`, `yard_layout(clear, row_pitch)` returning (rows, stack_y, lane_y), `boom_telescopic_tip(length, extend, h)` returning (x, z).

- **P.Bogie.RTG**: `bogie_rtg(wheels=2|4, d=1.6, w=0.5, steer=0)`
  - Origin: centre of the top mount face; ground at z = -(d + 0.75).
  - Size: 3.66 x 1.35 x 2.36.
  - Sockets: mount, ground.
  - Reuses: P.Wheel.EM.
- **P.Reel.Cable**: `reel_cable(d=4.0, width=0.6)`
  - Origin: base plate centre.
  - Size: 4.0 x 1.9 x 4.5.
  - Sockets: axis, cable, base.
- **P.Frame.Straddle.Side**: `frame_straddle_side(length=9.2, height=13.7, col_spread=5.4, d=1.6, w=0.45, wheels=4, side=1)`
  - Origin: ground under the beam centre, y=0 is the wheel plane.
  - Size: 9.4 x 1.0 x 13.7.
  - Sockets: wheel_1..N, top, top_front, top_rear, beam, col_front, col_rear.
- **P.Frame.LiftTruck**: `frame_lifttruck(wheelbase=6.5, width=2.0, pivot_z=4.0, towers=True, d, w, rear_track=2.6, rear_overhang=0.85)`
  - Origin: ground, centreline, mid-wheelbase.
  - Size: 8.45 x 4.14, frame top 1.55, towers to 4.4.
  - Sockets: axle_front, axle_rear, hub_rl, hub_rr, cab, hood, counterweight, deck, front; with towers: boom_pivot, ram_l, ram_r.
  - Changed: wheelbase default was 6.0; `rear_overhang` is new; ram feet moved to 0.65 behind the front axle at y +-0.85.
- **P.Boom.Telescopic**: `boom_telescopic(length=8.0, extend=1.0, w=0.8, h=0.9, ram_y=0.85, ram_x=0.42)`
  - Origin: pivot pin, extends +X.
  - Size: x -0.55 .. length + extend + 1.0; nothing below z = -h/2 except the head fork.
  - Sockets: pivot, tip, ram_l, ram_r (now on the flanks at z = -h/2 + 0.2), top.
- **P.Spreader.TopLift**: `spreader_toplift(length=20|40|45)`
  - Origin: suspension pin; long axis X.
  - Size: z -1.6 .. +0.15.
  - Sockets: pin, bottom.
- **P.Mast.LiftTruck**: `mast_lifttruck(height=7.0, lift=0, width=2.6)`
  - Origin: foot pivot pin.
  - Size: x -0.65 .. +0.75, y +-1.45, z -0.3 .. height (sheaves to height + lift/2 + 0.42).
  - Sockets: foot, carriage (0.75, 0, 1.3 + lift), tilt_l, tilt_r, top.
- **P.Spreader.SideLift**: `spreader_sidelift(length=20|40|45)`
  - Origin: back face centre; long axis Y.
  - Sockets: back, load.
- **P.Leg.Gantry**: `leg_gantry(height=21, spread=6.4, w=1.0, sill_z=2.35, pin_z=0)`
  - Origin: ground at frame centre, sill along X.
  - Sockets: bogie_a, bogie_b, sill_mid, top_a, top_b, mid_a, mid_b.

## Reference: mvk/vehicles/port.py

- **A.Stack.Container**: `stack_container(rows=6, tiers=4, bays=1, length=40, lite=True, ragged=True, seed=1, row_pitch=2.84, bay_gap=0.6, high_cube=0.3)`
  - Origin: ground at block centre; containers along X.
  - Size (default): 12.2 x 16.6 x 11.0.
  - Sockets: top, row_first, row_last, lane (`yard_lane_offset` from the centre).
  - Reuses: P.Container.ISO.Lite / P.Container.ISO.
- **A.Boom.STS**: `boom_sts(length=60, girder_y=3.4, w=2.0, h=2.8)`
  - Origin: hinge pin at trolley rail level, extends +X.
  - Size: 60.3 x 10.75 x 4.1.
  - Sockets: hinge, tip, stay_inner_l/r, stay_outer_l/r, hoist_l/r.
  - Reuses: 2x P.Girder.Box.
- **V.Crane.STS**: `crane_sts(boom_angle=0, trolley=35, hoist=25, container=40, gauge=30.5, outreach=60, backreach=20, rail_z=48, leg_spread=18)`
  - Orientation: +X = WATERSIDE; rails run along Y.
  - Origin: ground between the rails.
  - Size: 116 x 27.2 x 77.9 (x -37.8 .. +78.3); rail level 48, 16 m clear under the portal; at 80 degrees x reaches +31.6 and the tip is at 107 m. 24.4k tris.
  - Sockets: rail_water, rail_land, trolley, spreader, boom_tip, apex, hinge, cab.
  - Reuses: 2x P.Leg.Portal, 4x A.Bogie.CraneRail(wheels=8), 8x P.Girder.Box, A.Boom.STS, P.Mast.AFrame, P.House.Machinery, A.Trolley.Spreader, P.Cab.Operator(crane), P.Reel.Cable, 2x P.Ladder, P.Container.ISO.
  - Show: default, boom_angle=80, boom_angle=45.
- **V.Crane.RTG**: `crane_rtg(span=23.5, tiers=5, wheels=8|16, trolley=-2, hoist=16, container=40, spread=6.4, steer=0|90)`
  - Orientation: travel along X, trolley along Y.
  - Origin: ground at span centre.
  - Size: 10.1 L over the bogies (12.7 with a 40 ft box) x 27.5 W x 26.8 H; rail level 22.15, 20.2 clear. 13k tris, 18k with 16 wheels.
  - Sockets: trolley, spreader, cab, stack (y -2.1), lane (y 8.67), wheel_l, wheel_r.
  - Reuses: 2x P.Leg.Gantry, 4x P.Bogie.RTG, 2x P.Girder.Box, A.Trolley.Spreader, P.Cab.Operator, 2x P.House.Machinery, P.Ladder, P.Container.ISO.
- **V.Crane.RMG**: `crane_rmg(span=30, tiers=5, trolley=6, hoist=12, container=40, spread=6.4)`
  - Size: 11.0 L (12.7 with a box) x 34.0 W x 26.8 H; 8 rows plus lane. 12k tris.
  - Sockets: as RTG (stack y -2.1, lane y 11.51).
  - Reuses: as RTG, but 4x A.Bogie.CraneRail(wheels=4) and P.Reel.Cable.
- **V.StraddleCarrier**: `straddle_carrier(lift=0.6, container=40, high_cube=True, height=13.7)`
  - Origin: ground at centre; +X is the cab end.
  - Size: 9.4 L over the wheel beams (10.7 over the cab, 12.7 with a 40 ft box) x 5.06 W over the forks (5.24 over hubs, 5.5 with the cab) x 15.4 H. Lift 0.2 .. 9.1. 11k tris.
  - Sockets: load, spreader, cab, top.
  - Reuses: 2x P.Frame.Straddle.Side, 8x P.Wheel.EM, P.Spreader.Container, P.Cab.Operator(crane), P.House.Machinery, 2x P.Winch.Drum, P.Ladder, P.Container.ISO.
- **V.ReachStacker**: `reach_stacker(boom_angle=24, extend=1.2, container=40)`
  - Origin: ground, mid-wheelbase (6.5); +X is the load end.
  - Size: chassis x -5.15 .. +4.2, 4.15 W; stowed 11.57 L x 4.62 H. boom_angle 0..62, extend 0..6.5; auto-raises and auto-extends with a load. 7k tris.
  - Sockets: load, boom_tip, boom_pivot, cab.
  - Reuses: P.Frame.LiftTruck, P.Axle.EM, 2x P.Wheel.EM, 2x P.Hub.EM, P.Counterweight(cast), P.House.Machinery, P.Cab.Operator(excavator), P.Boom.Telescopic, P.Spreader.TopLift, P.Container.ISO.
- **V.Forklift.Heavy**: `forklift_heavy(lift=1.5, tilt=2, container=40)`
  - Origin: ground, mid-wheelbase (4.5).
  - Size: x -5.0 .. +4.7 (+7.4 with a box) x 4.15 W x 10.3 H over the outer mast, 11.1 over the sheaves. Lift 0..16. 7.3k tris.
  - Sockets: load, carriage, cab.
  - Reuses: P.Frame.LiftTruck(towers=False), same running gear, P.Counterweight, P.House.Machinery, P.Cab.Operator(loader), P.Mast.LiftTruck, P.Spreader.SideLift, P.Container.ISO.
- **V.Tractor.Terminal**: `tractor_terminal(lift=0)`
  - Origin: ground at centre.
  - Size: 5.4 x 2.6 x 3.25 (exhaust tip 3.66); wheelbase 3.1. 3.8k tris.
  - Sockets: fifth_wheel (-1.35, 0, 1.25 + lift), hitch, cab.
  - Reuses: P.Chassis.Truck, 2x P.Axle.Truck, 2x P.Mudguard.Truck, P.Tank.Fuel, P.Exhaust.Stack, P.Cab.Operator(excavator), P.FifthWheel.

## UPSTREAM ISSUES

- **P.Container.ISO.Lite / P.Container.ISO (containers.py)**: no tint or colour-variation parameter, so A.Stack.Container is one uniform colour. Suggested: add `tint=0..n` (or a seed) that picks among a few clay tints; the stack would seed it per box.
- **P.Spreader.Container (structures.py)**: `flippers` accepts only 'up' or 'down' in the docstring, though any other value silently omits them. A documented 'none' would suit straddle-carrier spreaders. A low-headroom variant without the 0.8 m sheaved headblock (total 1.73 m) would also suit them; I worked around it by nesting the headblock into the top frame.
- **P.Trolley.Crane / A.Trolley.Spreader (structures.py, booms.py)**: the cab arm trails a fixed 3.9 m behind the trolley. That is too long for a yard gantry, so the RTG/RMG build their own hanger as glue, and it costs 4 m of landside travel on the STS. Suggested: a `cab_offset` parameter.
- **P.Chassis.Truck (chassis.py)**: the engine top reaches 0.38 m above the frame at the centreline, so an offset low cab (terminal tractor) has the engine poking 0.15 m into its floor (unseen). Suggested: `engine='low'` or an engine height parameter.
- **P.Cab.Operator (cabs.py)**: the door is always on +Y. A `door='left'|'right'|'rear'` option would let the straddle-carrier cab open onto its landing behind it. A wider low-profile terminal-tractor or reach-stacker style would also remove the cab-base glue in V.Tractor.Terminal.
- **P.Wheel.EM (wheels.py)**: the planetary hub stands about 0.2 m proud of the tyre sidewall, which adds 0.18 m to the straddle carrier's width (5.24 over hubs against 5.06 over forks). A flush `style` for hub-motor wheels would fix it.
- **P.Leg.Portal (structures.py)**: no socket at an intermediate leg height on the leg faces. The STS portal beams, diagonals and upper struts are placed with a hard-coded 0.45 w half-thickness. Suggested: export the leg section half-sizes, or a `face_a`/`face_b` socket pair.
- **P.House.Machinery (structures.py)**: below 2.4 m it is a plain hood with no size-appropriate detail for a genset; fine at game scale, noted only.
- **Import errors seen during my runs**: `mvk.vehicles.rail` and `mvk.vehicles.road` failed to import (other agents' modules, not investigated).