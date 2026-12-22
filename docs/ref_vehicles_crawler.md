CRAWLER FAMILY — reference after review fixes

All four major review issues and all nine minor ones are addressed (three only partly, noted below). Every show config of the three modules builds and was re-rendered and inspected; the reviewer's collision probe, re-run on the changed machines, reports no hits.

Files:
- /Users/antony/projects/modular-vehicles/mvk/assemblies/upper.py
- /Users/antony/projects/modular-vehicles/mvk/parts/shovel_rope.py
- /Users/antony/projects/modular-vehicles/mvk/vehicles/crawler.py

## What changed against the review

| Review item | Status |
|---|---|
| Crane boom foot through cab (major) | Fixed. Cab is hung outboard of the boom foot on a braced bracket, y derived from new `boom_w` parameter. No hits at 15, 68 and 85 deg. |
| Rope shovel house proportions (major) | Fixed. House 12 x 12 x 6.5, tail swing 9.8, crawlers 12 x 11 over shoes, cab floor 8.47 m (eye about 10.1). House now overhangs the crawlers at sides and tail. |
| Rope shovel handle through cab (major) | Fixed. Cab module position is driven by `boom_rope_shovel_gauge()`; cab inner face is at y -3.62, handle end stop at -2.95. No hits at handle 0 / crowd 0, -10 / 0, 12 / 0.3. I did not add the crowd clamp: with 0.67 m of side clearance it is not needed. |
| Hydraulic shovel default pose (major) | Fixed. Default is now boom 30, stick -105, bucket 40: teeth at x 14.34, z 0.23. |
| Mining upper stairs / counterweight vs tracks | Fixed. New `stairs='down'|'up'|None`; vehicles use 'down' only at slew 0. Counterweight underside raised to -0.3 (2.25 m over 2.2 m tracks). |
| Dozer fenders hide tracks | Fixed. Fenders reach only to gauge/2; main frame ahead of the cab is body-coloured above the track line. Sprocket size itself is upstream. |
| Dozer D6 proportions | Fixed. Cab scale clamp 0.8, ROPS top 3.25 m. Blade group is instanced scaled down with dimensions scaled up, so push arms and cylinders are lighter. |
| Dozer origin moves with accessories | Fixed. Origin is the undercarriage centre for every variant; the blade-depth table is gone. |
| Excavator boom cylinder vs cab | Fixed (boom_y -0.20). The cab is still non-uniformly scaled; that needs an upstream width parameter. |
| Handler pedestal and pylon are glue | Fixed. New `A.Undercarriage.Pedestal` and `A.Pylon.Slew`, both with a P.Ladder; the vehicle now has no glue geometry. They live in upper.py because that is the assembly file I own. |
| Rope shovel crawler length vs brief | 12 m used, reason recorded in the docstring. Still needs confirming with the brief owner. |
| Docstring mismatches | Fixed (boom and dipper extents, 'heavy' wording, handle_angle range). The preview.py bounds over-report is upstream. |
| Crane proportions | Fixed. Tail swing 5.8, counterweight 5.0 wide x 3.0 high, tracks 9.0 x 7.1, back-stay expression simplified. |

One thing I fixed that the review did not list: the rope shovel's boarding stairs hung to ground level outboard of the crawlers and would cut through them when slewed. They now use the same hinged 'down' / 'up' logic as the mining upper.

Not checked: the dipper against the carbody front in tucked poses, and the handler grapple / magnet tool variants beyond the two show configs.

## Parts — mvk/parts/shovel_rope.py (geometry unchanged, docstrings corrected)

**P.Boom.RopeShovel** — `boom_rope_shovel(length=20.0, foot_w=5.0, tip_w=2.2)`
- Origin: centre of the foot pin line (axis Y), extends +X; +Z is the rope side. Pose with rot=(0, -45, 0).
- Extent: x -0.5..21.15, y ±3.13, z -1.25..1.88. 896 tris.
- Sockets: tip, shipper (8.4, 0, 0), stay, sheave_top, sheave_front.
- Helper `boom_rope_shovel_gauge(length, foot_w, tip_w)` gives the handle beam spacing (5.2 at defaults). Constants SHIPPER_FRAC, HANDLE_SEAT.

**P.Dipper.RopeShovel** — `dipper_rope_shovel(width=4.6, depth=3.2, handle=11.0, gauge=5.2, bail_angle=0.0, door=0.0)`
- Origin: handle / dipper joint; handle towards -X, dipper on +X, lip +Z.
- Extent: x -11.2..3.66, y ±2.95, z -2.58..3.35 (bail to 4.9). 460 tris.
- Sockets: bail, bail_pivot, tip, heel, handle_end.

## Assemblies — mvk/assemblies/upper.py

All uppers: origin on the slew axis at the underside of the revolving frame, front +X.

**A.Upper.Excavator** — `upper_excavator(width=3.0, tail=3.4, front=1.45, house_h=1.45, cab_raise=0.0, riser=None, boom_x=0.40, boom_y=-0.20, boom_z=0.95, ram_dx=0.78, ram_dz=-0.55, ram_y=0.45)`
- Extent: x -3.4..1.45, y ±1.52, z 0..2.27; cab raised 2.4 m: z to 4.82. 1,160 / 1,400 tris.
- Sockets: slew, boom_pivot (0.4, -0.2, 0.95), cab, cab_roof, counterweight, house_roof, rear.
- Reuses P.House.Machinery, P.Counterweight (cast), P.Cab.Operator.

**A.Upper.Mining** — `upper_mining(width=7.6, tail=7.0, front=3.4, house_h=3.0, cab_z=3.3, boom_x=1.6, boom_z=1.75, ram_dx=1.56, ram_dz=-1.56, ram_y=1.24, boom_gap=1.25, stairs='down')`
- Extent: x -7.0..3.75, y -3.85..3.85 (stairs to +6.15, raised to about +7.1), z -0.3..5.85 (lowered stairs to -1.6). 2,164 tris.
- Sockets: slew, boom_pivot, cab, cab_roof, house_roof, counterweight, rear, stairs_top (new).
- Reuses P.House.Machinery, P.Counterweight, P.Cab.Operator, P.Stairs, P.Ladder.

**A.Upper.RopeShovel** — `upper_rope_shovel(length=12.0, width=12.0, house_h=6.5, cab_z=5.6, gantry_h=4.3, boom_foot_w=5.0, tail=9.8, handle_gauge=None, stairs='down')`
- Extent: x -9.8..5.9, y -6.14..6.97, z -0.4..11.86 (lowered stairs to -2.85). 3,076 tris.
- Sockets: slew, boom_pivot (5.0, 0, 2.0), gantry (-4.82, 0, 11.61), hoist_exit, cab (4.45, -4.8, 5.6), cab_roof, house_roof, rear, stairs_top.
- Changed defaults (were length 10, width 10.5, house_h 5.6, cab_z 6.4, gantry_h 5.0); new params tail, handle_gauge, stairs.
- Reuses P.House.Machinery (with platform), P.Counterweight (slab), P.Mast.AFrame, P.Cab.Operator, P.Stairs.

**A.Upper.Crane** — `upper_crane(width=3.4, tail=5.8, front=2.0, house_h=2.0, mast_h=5.5, boom_w=1.9)`
- Extent: x -5.8..2.04, y -2.57..2.66, z 0..6.14. 3,016 tris.
- Sockets: slew, boom_pivot (1.75, 0, 0.8), gantry (-3.69, 0, 5.9), winch, cab (1.0, 1.95, 0.4), counterweight (top, z 3.1), rear.
- Changed: tail default 5.0 to 5.8; new param boom_w; cab is now style 'crane'.
- Reuses P.House.Machinery x2, P.Cab.Operator, P.Winch.Drum x2, P.Counterweight (slab), P.Mast.AFrame.

**A.Pylon.Slew** (new) — `pylon_slew(d=1.9, height=1.1, ladder_drop=0.0)`
- Column with base flange, P.SlewRing on top, P.Ladder on the +Y side.
- Origin: centre of the base underside. Extent: radius d/2 (ladder to d/2+0.3; ring motor outside at -X), z 0..height.
- ladder_drop = how far below the base the ladder starts; negative = no ladder.
- Sockets: top = slew, bottom. 804 tris (1,028 at d=3, height=2.5).

**A.Undercarriage.Pedestal** (new) — `undercarriage_pedestal(span=6.5, height=1.0, slew_d=1.9, pylon=1.1)`
- Four box legs with jack pads round a centre can, carrying A.Pylon.Slew with a ladder from the ground.
- Origin: ground at centre. Extent: ±span/2, z 0..height+pylon (2.11 default).
- Sockets: slew (0, 0, 2.1), base_top. 1,058 tris.

## Vehicles — mvk/vehicles/crawler.py

Slewing machines: origin on the ground on the slew axis; the upper and front end hang under a turret empty rotated by `slew` (degrees, + left).

**V.Excavator.Tracked** — `excavator_tracked(boom=6.5, stick=3.2, bucket_w=1.5, boom_angle=22, stick_angle=-100, bucket_angle=-60, slew=0)`
- CAT 336 class. Undercarriage 5.0 x 3.2, tail swing 3.4, cab roof 3.3; 11.2 m long in the default pose. 5,496 tris.
- Sockets: slew, boom_pivot, cab, tip, bucket_pin.
- Reuses A.Undercarriage.Crawler, A.Upper.Excavator, A.Arm.Backhoe.

**V.Shovel.Hydraulic** — `shovel_hydraulic(boom_angle=30, stick_angle=-105, bucket_angle=40, slew=0)`
- CAT 6060 FS class. Undercarriage 9.5 x 7.6, tail swing 7.0, cab roof 8.4; 21.4 m long in the default pose. 6,804 tris.
- Sockets: slew (z 2.55), boom_pivot, cab, tip, bucket_pin.
- Reuses A.Undercarriage.Crawler, A.Upper.Mining, A.Arm.FaceShovel at scale 1.3.

**V.Excavator.Mining** — `excavator_mining(boom_angle=15, stick_angle=-100, bucket_angle=-60, slew=0)`
- Same machine with A.Arm.Backhoe at scale 1.7; about 19.6 m long. 6,192 tris. Same sockets.

**V.Shovel.Rope** — `shovel_rope(handle_angle=56, crowd=0.7, slew=0, door=0, boom_angle=45)`
- 4100XPC / 7495 class. Crawlers 12 x 11 x 2.4, house 12 x 12 (13.1 with platform, roof 10.4 m), tail swing 9.8, gantry apex 14.5, boom point 19.0 high and 19.1 ahead; 30.6 m long. 7,332 tris.
- handle_angle is clamped to -10..78; crowd 0..1 is pulled back automatically to keep the dipper above ground.
- Sockets: slew (z 2.87), boom_pivot, cab, boom_tip, shipper, dipper, tip, bail.
- Reuses A.Undercarriage.Crawler, A.Upper.RopeShovel, P.Boom.RopeShovel, P.Dipper.RopeShovel; glue is saddle blocks and ropes.

**V.MaterialHandler** — `material_handler(undercarriage='crawler'|'pedestal', boom=9.0, stick=7.5, boom_angle=52, stick_angle=-112, tool='grapple'|'clamshell'|'magnet'|'none', opening=0.6, cab_raise=2.4, pylon=1.1, slew=0)`
- Crawler 5.6 x 4.2 or pedestal 6.5 x 6.5; tail swing 3.7; cab roof about 7.2 m; 14.8 m long. 6,934 / 4,102 tris.
- Sockets: slew (z 2.36 crawler, 2.1 pedestal), boom_pivot, cab, tool, grab.
- Reuses A.Undercarriage.Crawler + A.Pylon.Slew, or A.Undercarriage.Pedestal; A.Upper.Excavator with riser; A.Arm.MaterialHandler.

**V.Bulldozer** — `bulldozer(length=5.6, track_h=1.85, track_w=0.71, gauge=2.9, blade_w=5.6, blade_h=2.4, blade='U'|'S'|'SU', blade_lift=0.0, ripper=1|0|3, ripper_lift=1.0)`
- Origin: ground at the undercarriage centre. Default overhangs: blade front +5.25, ripper rear -5.05, tractor rear face -2.95.
- Default (D10/D11): 10.3 L x 5.7 W (3.6 over tracks) x 4.85 (ROPS 4.5). 5,180 tris.
- D6 show config: 6.47 x 3.38 x 3.25. 5,340 tris.
- Sockets: blade (rotated with the blade), cab, drawbar, ripper_tip (if fitted), undercarriage (origin).
- Reuses A.Undercarriage.Dozer, A.Blade.Dozer, P.Ripper.Dozer, P.Cab.Operator (loader), P.House.Machinery as hood.

**V.Crane.Crawler** — `crane_crawler(boom=42.0, boom_angle=68.0, hook=12.0, slew=0)`
- LR 1250-1300 class. Undercarriage 9.0 x 7.1, tail swing 5.8, boom head about 41 m. 9,336 tris.
- boom_angle clamped to 15..85.
- Sockets: slew (z 1.51), boom_pivot, cab, boom_tip, hook.
- Reuses A.Undercarriage.Crawler, A.Upper.Crane, P.Boom.Lattice, P.Sheave.Block, P.HookBlock; glue is the ropes and head stub.

## UPSTREAM ISSUES

1. **preview.py / core.coll_bounds** — bounds of posed vehicles are over-reported because rotated instance boxes are boxed again (V.Excavator.Tracked prints min z -0.46, true 0.00). Fix: evaluate real instance geometry.
2. **P.Cab.Operator** — no width or size parameter. A.Upper.Excavator squashes it to 0.75 in y, and the mining and rope uppers scale it 1.25 to 1.5, distorting the glazing. Fix: add `width` and `scale` (or a 'mining' style).
3. **P.Track.Crawler sprocket='high' / A.Undercarriage.Dozer** — the elevated sprocket is small and the apex low, so the D10/D11 triangle is shallow. Fix: larger sprocket with the apex at about 1.15 x idler height, or a `sprocket_d` parameter.
4. **A.Blade.Dozer / P.PushArm.Dozer** — member sections are fixed for a D8-size machine. I work around it by instancing the whole group scaled; a `section` parameter would be cleaner. A.Blade.Dozer also lacks a front-extent socket (blade depth depends on style).
5. **P.Ladder** — stiles always run 1 m past the landing, so it cannot end under an overhang. A.Pylon.Slew squashes the instance in z to compensate. Fix: add `overrun=1.0`.
6. **P.Stairs** — no hinged or raised state. My uppers rotate the whole instance for the 'up' position, which tilts the treads. Low priority.
7. **P.House.Machinery** — always has a dark 0.14 m base plinth, which shows as a dark band under the dozer hood. Fix: `plinth=True` parameter. The platform also exists only on +Y (`platform='left'|'right'|'both'` would let the rope shovel house have walkways on both sides, as the real 14.4 m overall width implies).
8. **P.SlewRing** — the motor hangs outside the ring radius at -X below the top plane, which constrains where pylon ladders and carbody details can go. Document or add a `motor` on/off parameter.
9. **mvk/vehicles/road.py** — currently fails to import during discovery (traceback at line 13). Not my module; noted only because it prints on every preview run.
10. **Brief owner** — V.Shovel.Rope uses 12 m crawlers against the brief's "~15 m"; the real 4100XPC is about 11.6 m. Needs confirming.