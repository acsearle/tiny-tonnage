STRUCTURES FAMILY - REVIEW FIXES DONE. Reference for assemblers (all items build; 60 show-configs re-rendered and inspected, 29 extreme parameter sets stress-built without error).

Files: /Users/antony/projects/modular-vehicles/mvk/parts/structures.py, /Users/antony/projects/modular-vehicles/mvk/parts/bulk.py, /Users/antony/projects/modular-vehicles/mvk/assemblies/booms.py. Previews in /Users/antony/projects/modular-vehicles/out/previews/.

## Changes that affect callers (read first)
- P.Leg.Portal: new param `bogie_wheels=4` (0|2|4|8); `sill_z` now defaults to None (= pin height + 0.4). Sockets `bogie_a`/`bogie_b` MOVED from the sill underside to the bogie PIN CENTRE (z 1.2/1.6/2.1), so `b.attach(bogie_cranerail(wheels=4), to=leg, socket="bogie_a", child_socket="pivot")` fits exactly. With bogie_wheels=0 they are at ground level.
- P.Trolley.Crane / A.Trolley.Spreader: socket `cab` is now the cab FLOOR centre (attach P.Cab.Operator by its origin); new socket `cab_roof`; new param `cab_drop=3.0`. Rope sockets moved inward to x=+-0.775 (were +-1.1). Module constants TROLLEY_ROPE_X/Y removed. Trolley house height is now 2.6 (overall top z 4.61).
- A.Boom.BucketWheel: rebuilt. Walkway is now on -Y; wheel shaft runs through a plate boom head; boom depth h0 changed, so `tip`, `wheel_bottom`, `stay*` z values changed. New sockets `stay_head`, `gearbox`.
- P.BucketWheel: default width 0.15 d (was 0.2 d); -Y spokes removed by default (`open_side=True`).
- P.Hopper.Feed defaults now size=5.0, height=4.8, outlet_z=2.2 (were 4.0/3.5/1.2); new socket `feeder`.
- P.Chute.Transfer default w=2.1 (was 1.6).
- P.Conveyor: `height` is now belt-top height above ground at the LOWER end (matters only for negative incline); new params `drive`, `drive_offset`; new socket `drive`.
- P.Boom.Lattice members are thicker (chord clamp(0.08 h0, 0.18, 0.40), brace 0.65 of that) and bays longer.
- P.SlewRing: nothing above the `top` plane any more (overall height 1.03 H).
- P.House.Machinery below height 2.4 is an engine hood (no doors/windows).

## mvk/parts/structures.py
**P.Boom.Lattice** - `boom_lattice(length=30, w0=2.5, h0=2.5, w1=1.2, h1=1.2, section='box'|'tri', deck=False, align='centre'|'bottom'|'top', tip='lug'|'frame')`. Origin foot pivot pin (axis Y), extends +X to x=length; y +-(w0/2+0.2). align 'bottom' = bottom chords level at z=-h0/2. Sockets: foot, tip (L,0,zt), top_mid (55 % of the top chord), top_tip, bottom_tip, top_foot. 1060-1700 tris.

**P.Girder.Box** - `girder_box(length=20, w=1.2, h=1.8, walkway=True, ribs=True, walk_side='left'|'right', ends='plain'|'lug')`. Origin centre of the x=0 end face, extends +X; z +-h/2; walkway +1.0 m on the chosen side level with the top flange, handrail +1.1. ends='lug' adds hinge lugs at x=0, pin at (-0.25 h, 0, 0). Sockets: start, end, top_mid, top_start, top_end, bottom_mid; walk_start, walk_end (walkway only); hinge (lug only). 170-1000 tris.

**P.Leg.Portal** - `leg_portal(height=20, spread=14, w=1.4, top_spread=None, bogie_wheels=4, sill_z=None, brace=True)`. Origin ground (= crane rail top) at frame centre; frame in the XZ plane, sill along X. x +-(spread/2+1.1 w), y +-0.63 w. Sill underside = pin + 0.4 (2.0 for 4-wheel bogies). Sockets: bogie_a (-X), bogie_b (+X) at pin centres, sill_mid, cap (0,0,height), top_a, top_b, mid_a, mid_b. Caveat: passing an explicit sill_z below pin+0.15 omits the lugs. 220-620 tris. Also exports `CRANE_BOGIE_PIVOT_Z`.

**P.Mast.AFrame** - `mast_aframe(height=15, base=8, width=4, apex_x=0, w=0.5)`. Origin centre of the base rectangle (z=0 deck). Sockets: apex (apex_x, 0, height+0.25 w), stay_front, stay_rear, foot, foot_front (+base/2), foot_rear. Unchanged. ~400-500 tris.

**P.House.Machinery** - `house_machinery(length=8, width=4, height=3.2, platform=True)`. Origin centre of floor; x +-L/2, y +-W/2 (+0.95 platform on +Y), z 0..height plus stacks (~0.8; hood sizes <= 0.6). Sockets: floor, roof (0,0,height), front, rear, front_l, front_r; platform_front, platform_rear (platform only). 360-2000 tris.

**P.Counterweight** - `counterweight(length=4, width=3, height=2, style='slab'|'cast')`. Origin centre bottom. Sockets: top, front (+X face centre), bottom. Unchanged.

**P.SlewRing** - `slew_ring(d=3, height=0.6)`. Origin bottom centre, slew axis Z; radius d/2, pinion + hanging motor protrude ~0.15 d at -X below the top plane. Sockets: top (0,0,height), bottom. 530-1490 tris.

**P.Winch.Drum** - `winch_drum(d=1.2, width=2.0)`. Origin centre of base-frame underside, drum axis Y; x -0.75 d..1.5 d. Sockets: drum, rope (top of drum), top. Unchanged, 648 tris.

**P.Sheave.Block** - `sheave_block(d=0.9, n=2)`. Origin sheave pin centre (axis Y). Sockets: pin, mount (0,0,0.82 d), rope (0,0,-d/2). 248 / 440 tris.

**P.HookBlock** - `hook_block(d=0.8, n=2)`. Origin sheave pin centre; z -2.05 d..+0.5 d. Sockets: rope (0,0,d/2), pin, hook (saddle, about z=-1.9 d). 356 / 548 tris (n=4 is slightly over the reviewer's 500 target).

**P.Spreader.Container** - `spreader_container(length=40|20|45, flippers='up'|'down')`. Origin centre of the UNDERSIDE, long axis X; z 0..1.73. Sockets: head (0,0,1.73), bottom, rope_fl/fr/rl/rr at (+-1.7, +-0.72, 1.73). Unchanged, 1052 tris. Exports SPREADER_ROPE_X, SPREADER_ROPE_Y.

**P.Trolley.Crane** - `trolley_crane(width=6, length=5, machinery=True, cab_mount=True, cab_drop=3.0)`. Origin trolley centre at RAIL LEVEL, travels along X, rails at y=+-width/2. x +-(length/2+0.2), cab arm to -(length/2+2.6); z up to 4.61 with house; hanger down to -cab_drop between the girders. Sockets: ropes (0,0,0.22), rope_fl/fr/rl/rr (+-0.775, +-0.35 width, 0.22 at defaults), top (0,0,1.1); with cab_mount: cab_roof (-3.9, 0, -cab_drop), cab (-3.9, 0, -cab_drop-2.0). cab_drop must exceed the girder depth it runs on. 1280-1910 tris.

**P.Stairs** - `stairs(rise=3, run=4, width=0.8)`. Origin foot of flight, climbs +X. Sockets: bottom, top (run,0,rise). Unchanged.

**P.Ladder** - `ladder(height=6, cage=True)`. Origin foot ON THE WALL PLANE (x=0), ladder 0.18 m off the wall on +X, cage to x=0.94, z 0..height+1. Sockets: bottom, top (0,0,height). Now 104 tris at 6 m, 174 at 12 m, 384 at 30 m. Caveat: rungs, brackets and cage straps are single-sided quads (fine in Blender; a back-face-culling engine would drop half).

**P.Walkway** - `walkway(length=6, width=0.8, rails='both'|'left'|'right'|'none')`. Origin centre of the x=0 deck edge at deck-top level, extends +X. Sockets: start, end. Unchanged.

**P.Pylon.Light** - `pylon_light(height=25)`. Origin ground, mast centre; floodlights face +X. Sockets: top, foot. Unchanged.

## mvk/parts/bulk.py
**P.BucketWheel** - `bucket_wheel(d=12, buckets=10, width=None (0.15 d), shaft=None (0.5 width+0.1 d), open_side=True)`. Origin wheel centre, axis Y. Radius d/2; y -(shaft+0.14 d)..+width/2. Disc on +Y, gearbox + motor on -Y, the +X side moves UP. Sockets: axis, drive (gearbox centre), inner (0,-0.275 width,0), discharge (-0.2 d, -0.275 width, 0.22 d), front (d/2,0,0), bottom (0,0,-d/2). 1010-1850 tris (d=4 to 21.6). Helper `bucket_wheel_geom(d, buckets, width)`.

**P.Conveyor** - `conveyor(length=20, belt_w=1.4, incline=0, legs=True, covered=False, load=False, height=1.5, walkway=False, drive='right'|'left'|'none', drive_offset=0.0)`. Origin on the centreline at the BELT TOP above the tail pulley axle; runs +X rising at `incline` degrees. Ground z = -height (incline >= 0) or -(height + length*sin(-incline)). y +-(belt_w/2+0.3); drive to -(belt_w/2+1.1+drive_offset); walkway to +(belt_w/2+1.1). Sockets: tail (origin), head (just past the head pulley at belt level), head_pulley, mid, ground, drive (not with 'none'). 850-3300 tris; 3288 at 120-200 m fully optioned. Helper `conveyor_geom(belt_w)`.

**P.Chute.Transfer** - `chute_transfer(w=2.1, drop=3.0)`. Origin = inlet = the delivering conveyor's `head` socket. w = delivering belt width + 0.7. x -0.45 w..+0.85 w, z -drop..+0.75 w. Sockets: inlet, outlet (0.2 w, 0, -drop), top. 152 tris. Caveat: the hood is a closed solid; the head pulley is simply buried in it.

**P.Hopper.Feed** - `hopper_feed(size=5.0, height=4.8, outlet_z=2.2, grizzly=True)`. Origin ground at hopper centre; x,y +-(size/2+0.1), z to height+0.12 size with grizzly. Trucks tip from -X; +X face is open below the hopper for the belt. Sockets: outlet (0,0,outlet_z), feeder (0,0,outlet_z-0.3: put a P.Conveyor(height=outlet_z-0.3) `tail` here, running +X), top, dump (-size/2, 0, height). 350-580 tris.

**P.Stockpile** - `stockpile(length=40, height=8, repose=37)`. Origin ground centre, long axis X, material 'cargo'. Sockets: crest_a, crest_b, top. Unchanged, 176 tris.

## mvk/assemblies/booms.py
**A.Boom.Conveyor** - `boom_conveyor(length=30, belt_w=1.4, load=False)`. Origin foot pivot pin (axis Y), extends +X; material runs foot -> tip. Boom width belt_w+1.3, depth h0 = clamp(0.085 length, 2.2, 5.0), bottom chords level at z=-h0/2. Walkway on +Y; belt drive on a bracket outside the truss on -Y at the tip. x 0..length+0.9, y -(belt_w/2+1.9)..+(belt_w/2+1.6). Sockets: foot, tip (belt discharge point; default (30.83, 0, -0.19)), tail (0.75, 0, belt top), stay (top chord 55 %), stay_tip, bottom_tip. 1900-4200 tris.

**A.Boom.BucketWheel** - `boom_bucket_wheel(length=25, wheel_d=10, belt_w=1.4, buckets=None)`. Origin foot pivot pin, extends +X. length = foot pin to 0.6 m beyond the wheel shaft. Boom depth h0 = max(2.6, 0.1 length, 0.3 wheel_d); head depth h1 = about 0.22 wheel_d; wheel centre at (length-0.6, belt_w/2+0.95+0.075 wheel_d, -h0/2+h1/2). Wheel on +Y, gearbox and walkway on -Y (walkway stops 0.45 d + 0.4 behind the shaft), belt drive on +Y at the foot, belt runs head -> foot. Wheel hangs 0.37-0.39 d below the boom underside at d=6/10/16. Sockets (default values): foot, tip = wheel centre (24.4, 2.4, -0.45), wheel_bottom (24.4, 2.4, -5.45), wheel_front (29.4, 2.4, -0.45), discharge (1.02, 0, -0.42), stay (11.34, 0, 1.0), stay_tip (18.4, 0, 0.6: where the plate head starts), stay_head (22.4, 0, 0.22), gearbox (24.4, -2.5, -0.45). 3600-5500 tris.
Caveats: the lattice ends 0.6 d before the shaft (min(0.6 d, 0.4 length)), so very short booms with big wheels are mostly plate head; at d=6 the side chute slope is only about 26 degrees; the belt discharge at the foot is 0.4 m below and 1 m ahead of the foot pin tube.

**A.Trolley.Spreader** - `trolley_spreader(drop=10, length=40, machinery=True, cab_mount=True, flippers='up', cab_drop=3.0)`. Origin trolley centre at RAIL LEVEL (rails y=+-3.0), trolley travels X, spreader/container long axis along Y. drop = rail level to spreader underside (min 3.0). z -drop..+4.61. Ropes are now 0.09 m. Sockets: spreader_bottom (0,0,-drop, rotated 90 deg so a container attached by its top centre lies along Y), spreader_top (0,0,-drop+1.73, same rotation), ropes, top (0,0,1.1); with cab_mount: cab (-3.9, 0, -cab_drop-2.0, cab floor), cab_roof (-3.9, 0, -cab_drop). 2430-3040 tris.

## Review items: status
All blocker and major items fixed (walkway through the bucket sweep; wheel height / shaft through the head; trolley cab socket; ladder budget). All minor items fixed, with these deviations:
- Chute vs wheel/truss: solved by replacing the last 0.6 d of lattice with an open-topped plate head, so the chute crosses no truss member; the stationary ring chute is glue geometry in the assembly, not in P.BucketWheel.
- Leg.Portal: used the bogie's actual `pivot` socket heights (1.2/1.6/2.1) rather than the reviewer's quoted bogie top heights (1.31/1.71).
- SlewRing: motor hangs down beside the pedestal, so it now occupies space outside the ring radius at -X below gear level - check against the undercarriage deck.
- Not visually tested: a Leg.Portal with real bogies attached, and a cab hung on the trolley (both verified by socket numbers only).