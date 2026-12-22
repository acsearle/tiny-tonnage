RAIL_CRAWLER family reference (after review fixes). All three modules build clean; every show config plus 12 extra configs was rendered and inspected.

Files:
- /Users/antony/projects/modular-vehicles/mvk/parts/rail.py
- /Users/antony/projects/modular-vehicles/mvk/parts/crawler.py
- /Users/antony/projects/modular-vehicles/mvk/assemblies/running_gear.py

## CHANGES THAT AFFECT VEHICLE AUTHORS (read first)
- **Loco bogie pivot moved**: loco-style `pivot` z is now **1.21** (was 1.09). Loco bogies now carry **1.07 m wheels** (axle z 0.535). Freight bogie unchanged (pivot 0.74). Always read it with `sock(bogie, "pivot")`.
- **Dozer `body` socket moved** to the assembly origin axis: (0, 0, 0.50*height) = (0,0,0.725) for the default. It used to sit on the equalizer saddle at x=+0.71, z=0.83. The old point is now socket `equalizer`.
- **Crane wheel box top** is 0.40 above the axle (was 0.385); `P.Wheel.CraneRail` `top` socket z = 0.40. Crane bogie pivot heights are unchanged.
- **`P.Track.Crawler` built size is now exact** (x ±length/2, z 0..height), so the `top` socket is true.
- New ValueErrors: crawler length < 1.8 x height (< 2.4 x for 'high'); loco bogie wheelbase < 1.7; rigid unpowered wheelbase < wheel_d + 0.25; freight wheelbase < 1.5; freight frame with wheel_d != 0.92; bogie axles not 2|3; crane bogie wheels not 2|4|6|8.
- New module constants: `rail.LOCO_WHEEL_D = 1.07`, `rail.CRANE_BOX_TOP = 0.40`.

## PARTS — mvk/parts/rail.py (rail items: z=0 is TOP OF RAIL unless stated)

**P.Wheelset.Rail** — `wheelset_rail(diameter=0.92, boxes=True)`
- Origin: axle centre on the centreline, axis Y. Mount at z = diameter/2.
- Extent: x,z ±(d/2 + 0.028 flange); y ±1.09. Axle boxes 0.26 x 0.22 x 0.26 at y ±0.98.
- Sockets: `box_l`, `box_r` (0, ±0.98, +0.13).
- 324 tris. Use diameter=1.07 for loco wheels.

**P.Bogie.Frame.Rail** — `bogie_frame_rail(axles=2, wheelbase=1.8, loco=False, wheel_d=None)`
- Origin: bogie centre at top of rail, along X. No wheelsets.
- Styles:
  - Freight (axles=2, loco=False): three-piece truck, 0.92 wheels only. 520 tris.
  - Loco (loco=True, 2 or 3 axles): deep drop-belly rigid frame arched over the axle boxes, horn guides, coils, equalizer bars, brake blocks at every wheel tread, traction motors, sand boxes. wheel_d defaults to 1.07. 848 / 1212 tris.
  - Rigid unpowered (axles=3, loco=False): the loco frame without motors or sand boxes, wheel_d defaults to 0.92.
- Extent: x ±(wheelbase*(axles-1)/2 + 0.30 freight | 0.64 loco/rigid); y ±1.09 freight, ±1.22 loco/rigid; top z 0.82 freight, wheel_d + 0.17 loco/rigid (1.24 loco).
- Sockets:
  - `pivot` (0,0,z): 0.74 freight; wheel_d + 0.14 loco/rigid (1.21 loco, 1.06 rigid on 0.92 wheels).
  - `side_bearing_l/r`: freight (0, ±0.63, 0.74); loco/rigid (0, ±0.96, wheel_d + 0.17).
  - `axle_0..axle_{n-1}`: rear to front, z = wheel_d/2.

**P.Coupler.Rail** — `coupler_rail()` (unchanged)
- Origin: centre of the pulling face, pointing +X. Mount at z = STD COUPLER_Z (0.88).
- Extent: x -0.95..+0.10, y ±0.30, z ±0.19. 116 tris.
- Sockets: `mount` (-0.95,0,0), `striker` (-0.55,0,0). Vehicle end sill near x = -0.55.

**P.Track.Rail** — `track_rail(length=12.0, sleepers=True, ballast=True)` (unchanged)
- Origin: panel centre on the GROUND. Top of rail exactly z = 0.18 (STD RAIL_TOP).
- Extent: x ±length/2; y ±1.30 (±1.75 with ballast). 340 tris at 12 m.
- Sockets: `top` (0,0,0.18), `end_front`, `end_rear` (rear rotated 180°).

**P.Track.CraneRail** — `track_cranerail(length=12.0, gauge=0.0)`
- gauge=0: one rail on the centreline; gauge>0: two rails at y ±gauge/2, each in a 0.90 m concrete strip.
- Origin: panel centre on the GROUND. Rail head top z = 0.02; concrete (cargo tint) 0.010; slot floor 0.004; clip plates 0.015.
- Extent: x ±length/2; y ±(gauge/2 + 0.45). 480 tris for two rails at 12 m.
- Sockets: `top` (0,0,0.02), `rail_l`, `rail_r`, new `end_front`, `end_rear`.

**P.Wheel.CraneRail** — `wheel_cranerail(motor=False, side=1)`
- Double-flanged 0.63 m wheel in a wheel box. `side`=+1|-1 picks which side the drive sticks out on (replaces negative instance scale).
- Origin: wheel axle centre, axis Y; rail top at z = -0.315.
- Extent: x ±0.46, y ±0.23 (to side*0.95 with motor), z -0.355..+0.40. 208 tris (248 with motor).
- Sockets: `top` (0,0,0.40), `rail` (0,0,-0.315).

## PARTS — mvk/parts/crawler.py

**P.Track.Crawler** — `track_crawler(length=4.5, height=0.95, width=0.6, sprocket='rear', pads=None, grouser=None, heavy=None)`
- One track unit, symmetric about y=0 (same unit serves left and right).
- Origin: centre of the unit on the GROUND, along X. Extent exact: x ±length/2, y ±width/2, z 0..height.
- Parameters:
  - `sprocket`: 'rear' | 'front' (flat oval) | 'high' (elevated sprocket, triangular dozer layout with front and rear idlers).
  - `pads`: a hint. None gives pitch about 0.22 x height, max 60 shoes. Any value is raised to the minimum that keeps pitch ≤ 0.9 x the smallest wheel radius.
  - `grouser`: saw-tooth bar per shoe. None means only for 'high'.
  - `heavy`: rope-shovel / BWE style (deep side frame, slide rail instead of carrier rollers, small rollers, wide lugged tumbler). None means height ≥ 1.8; ignored for 'high'.
- Belt thickness t = clamp(0.10*height, 0.05, 0.30): shoe plate plus an inner link band.
- Sizes: excavator 4.5 x 0.95 x 0.6; mining shovel 9.5 x 2.2 x 1.6; BWE 14 x 3 x 3; dozer 4.4 x 1.45 x 0.61 with 'high'. 'high' looks best at length 2.8–3.5 x height.
- Sockets: `mount` (track-frame centre; x=0 for flat layouts), `frame_top` (0,0,frame top), `top` (0,0,height), `sprocket`, `idler`, plus `rear_idler` for 'high'.
- Built values:

| Config | frame_top z | sprocket (x,z) | idler (x,z) | tris |
|---|---|---|---|---|
| default | 0.66 | (-1.79, 0.49) | (1.81, 0.51) | 1126 |
| 9.5 x 2.2 x 1.6 | 1.76 | (-3.69, 1.14) | (3.72, 1.17) | 1086 |
| 4.4 x 1.45 x 0.61 'high' | 0.47 | (-0.88, 0.86) | (±1.64, 0.59) | ~1100 |
| 14 x 3 x 3 | 2.40 | (-5.55, 1.55) | (5.60, 1.60) | 1166 |

- Worst cases tested: 6 x 0.6 x 0.5 = 1482 tris; 6 x 1.2 x 0.9 'high' = 1464.
- Helper `crawler_layout(length, height, width, sprocket='rear', grouser=None, heavy=None)` returns a dict: t, ts, g, e, rr, frame_z0, frame_z1, frame_w (0.56*width), frame_x0/x1, roll_x0/x1, sprocket (x,z,r), idler (x,z,r), rear_idler, heavy, grouser.

## ASSEMBLIES — mvk/assemblies/running_gear.py

**A.Bogie.Rail** — `bogie_rail(axles=2, wheelbase=1.8, loco=False, wheel_d=None)`
- Frame plus a wheelset of matching diameter on every axle. Origin: bogie centre at top of rail.
- Extent: x ±(wheelbase*(axles-1)/2 + 0.49 freight | 0.64 loco/rigid); y ±1.09 (loco/rigid ±1.22); z -0.03..0.95 freight, ..1.24 loco.
- Sockets: `pivot`, `side_bearing_l`, `side_bearing_r` (same values as the frame).
- Tris: freight 1168; loco 2-axle 1496; loco 3-axle 2184.
- Typical: wagons `bogie_rail()`; B-B loco `bogie_rail(loco=True, wheelbase=2.7)`; C-C loco `bogie_rail(axles=3, loco=True, wheelbase=2.0)`.

**A.Bogie.CraneRail** — `bogie_cranerail(wheels=4, motors=True, mirror=False)`
- Balancer-beam travel bogie on ONE rail, wheels in line along X. wheels 2|4|6|8.
- wheels=6 is new: a 4+2 arrangement, trucks at x = -2.3, 0, +2.3, unequal-arm main beam, pivot over the middle truck.
- `mirror=True` puts the drives on -Y with real geometry (no negative scale).
- Origin: on the RAIL TOP directly under the pivot pin. On P.Track.CraneRail place at z = 0.02.

| wheels | x extent | top z | pivot z | tris |
|---|---|---|---|---|
| 2 | ±1.12 | 1.31 | 1.2 | 572 |
| 4 | ±2.27 | 1.71 | 1.6 | 1188 |
| 6 | ±3.42 | 2.21 | 2.1 | 1804 |
| 8 | ±4.62 | 2.21 | 2.1 | 2420 |

- y extent ±0.35, to 0.95 on the motor side. Socket: `pivot` (0,0,z), pin axis along Y.

**A.Undercarriage.Crawler** — `undercarriage_crawler(length=4.5, height=0.95, width=0.6, gauge=2.4, slew_d=1.4, sprocket='rear', heavy=None)`
- Two tracks, an octagonal carbody with four diagonal X-pattern legs (not a literal H), slew ring on top.
- Origin: ground at the centre (slew axis), sprockets at the rear.
- Extent: x ±length/2; y ±(gauge/2 + width/2); z 0..slew top.
- Carbody underside (ground clearance) = 0.48*height. Deck zt = 1.02*height; if slew_d/2 > gauge/2 - width/2, zt = max(1.02*height, height + 0.06) so the ring clears the shoes.
- Sockets:
  - `slew` (0,0, zt + max(0.10, 0.07*slew_d)): 1.07 default; 2.54 for 9.5/2.2/1.6/6.4/4.2; 3.41 for 14/3/3/9/5.
  - `track_l`, `track_r` (0, ±gauge/2, 0).
  - `blade` = `carbody_front` (0.55*slew_d, 0, carbody mid height); `carbody_rear` (-0.55*slew_d, 0, mid), rotated 180°.
- Tris about 2400–2560.

**A.Undercarriage.Dozer** — `undercarriage_dozer(length=4.4, height=1.45, width=0.61, gauge=2.25, sprocket='high')`
- Two tracks (always with grousers), rear pivot shaft, front equalizer bar with saddle, final-drive housing between the sprockets, push-arm trunnions. No slew ring.
- Origin: ground at the centre, front = +X.
- Extent: x ±length/2; y ±(gauge/2 + width/2 + 0.12); z 0..height.
- Sockets (default values in brackets):
  - `body` (0, 0, 0.50*height) [0.725]: underside of the tractor main frame. The frame must fit between the tracks (≤ gauge - width - 0.1 wide).
  - `equalizer` (xe, 0, same z) [x 0.66].
  - `pivot_shaft` [(-0.88, 0, 0.40)].
  - `sprocket_axis` [(-0.88, 0, 0.86)]. The final-drive case rises about 0.30*height above it.
  - `push_arm_l/r` [(-0.22, ±1.55, 0.40)].
  - `track_l/r` (0, ±gauge/2, 0).
- Second show config (3.3 x 1.0 x 0.56, gauge 1.9, 'rear'): body z 0.50, sprocket_axis (-1.17, 0, 0.52).
- Tris 2344 default.

## Caveats
- Reviewer triangle targets not fully met (all still inside the README budgets): crawler default is 1126 against a 900 target; freight bogie 1168 against 1100; 3-axle loco bogie 2184 against 1900; 8-wheel crane bogie 2420 against 2400.
- The freight frame's small side-bearing blocks were removed to save triangles; the `side_bearing_l/r` sockets remain at z 0.74, 4 cm above the bolster top.
- The crawler link band has no outer face (hidden under the shoes), so the belt mesh is not a closed solid.
- Rail wheels are 12-sided and crane wheels 10-sided: fine at game scale, visibly faceted in close-ups.
- 'high' sprocket diameter is 0.52*height (0.75 m on the D9-size default, real is about 0.9 m); it is limited by the roller frame passing under it.
- Old preview PNGs with superseded names or geometry remain in out/previews (for example the 3 x 1.6 'high' crawler, which now raises).