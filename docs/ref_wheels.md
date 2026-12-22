WHEELS FAMILY — compact reference (file: /Users/antony/projects/modular-vehicles/mvk/parts/wheels.py, module `mvk.parts.wheels`)

All 28 show configs plus 11 extra parameter sets build without errors; I looked at 18 of the contact sheets across two rounds (every item in at least one config). Not checked: fit against chassis/bodies/cabs, since no other module instances these parts yet. The last edit after the final build was docstring text only (syntax-checked, not re-rendered).

## Conventions
- Wheels: origin at wheel centre, axis Y, outboard face +Y (use `rot=(0,0,180)` on the right-hand side).
- Axles: origin at axle centre on the vehicle centreline, +X front; mount at z = tyre radius. Every axle has a `ground` socket at tyre contact level and `wheel_l` / `wheel_r` at the outermost wheel centres (at the steered position when steered).
- Steerable axles hang wheels, drums and steering arms on pivot empties `knuckle_l` / `knuckle_r`; `steer_angle` is in degrees, + = left turn.
- Out-of-range values are no longer clamped silently: a `MVK: WARN ...` line is printed and the sockets report what was built.

## Module constants and helpers (plain Python, no build needed)
- `ROAD_TRACK_DUAL = 1.88` — centre-to-centre of dual pairs (reads `STD["ROAD_TRACK_DUAL"]` if core ever gains it).
- `truck_axle_layout(dual=True, track=0.0, w=0.29)` → `(track, gap, overall)`: dual `(1.88, 0.33, 2.50)`, single `(2.05, 0, 2.34)`. A track that would exceed ROAD_W is reduced with a warning.
- `light_axle_layout(dual=False, track=0.0, w=0.24)` → single `(1.64, 0, 1.88)`, dual `(1.41, 0.27, 1.92)`.
- `haul_axle_layout(d=3.6, w=1.1, track=0.0, rear=False)` → front `(5.63, 0, 6.73)`, rear `(4.96, 1.54, 7.60)`; scales with d/3.6.
- `SPMT_DROP = 1.15`, `SPMT_UNIT_Y = 0.725`, `SPMT_TRAIL = 0.08`, `spmt_drop_range(d=0.78)` → `(0.90, 1.41)`.
- `mudguard_top_z(d=1.04, clearance=0.06, top_z=0.0)` → guard top above ground, 1.125 by default.

## Items

**P.Wheel.Road** — `wheel_road(d=1.04, w=0.29, rim=0.0, style="steer")`
- Road tyre and steel rim, 12 segments. `rim=0` means 0.60 d.
- Styles: `steer` (hub cap 0.03 proud; 216 tris), `drive` (deep dish, outer dual; 216), `car` (flush disc; 192), `inner` (132).
- `inner` is new: a cheap inboard dual wheel. Mount it flipped (+Y towards the vehicle centre); the faces towards the outer wheel are omitted, so do not use it where that side is visible.
- Extent x,z ±d/2, y ±w/2. Socket: `hub`.

**P.Wheel.EM** — `wheel_em(d=1.9, w=0.75, rim=0.0, style="planet")`
- Earthmover tyre with chevron lug bars; 16 segments (672 tris), 20 segments when d > 2.4 (880 tris at 3.6 × 1.1).
- `rim=0` means 0.40 d, or 0.45 d when d > 2.4. Styles: `planet`, `final`, `drive`, `inner` (560, mount flipped).
- Sockets: `hub`, and new `mount` at (0, −0.38 w, 0) on the flat inboard disc.

**P.Hub.EM** (new) — `hub_em(d=1.9, w=0.75, style="planet")`
- One EM wheel on a stub hub with bolting flange, for straddle-carrier legs, grader tandems, ADT bogie beams. 756 tris.
- Origin at wheel centre, outboard +Y. Extent y from −(w/2 + 0.25 k) to +w/2, k = d/1.9.
- Sockets: `mount` (flange face centre, (0, −0.62, 0) by default), `hub`, `ground`.

**P.Axle.Truck** — `axle_truck(dual=True, drive=True, steer=False, track=0.0, steer_angle=0.0, d=1.04, w=0.29)`

| Use | Arguments | Tris | Overall width |
|---|---|---|---|
| Drive axle | default | 952 | 2.50 |
| Trailer / tag axle | `drive=False` | 820 | 2.50 |
| Steer axle | `dual=False, drive=False, steer=True` | 632 | 2.34 |
| Super-single | `dual=False, drive=False` | 556 | 2.34 |

- `track=0` means 1.88 dual / 2.05 single. Steered wheels swing outside the 2.34 box.
- Sockets: `spring_l/r` at (0, ±0.41, +0.12) drive, +0.11 trailer; (0, ±0.43, −0.03) steer. `wheel_l/r` at (0, ±1.11, 0) dual, ±1.02 single. `input` at (0.38, 0, 0), drive only. `ground` at (0, 0, −0.52).
- `dual=True, steer=True` also works (steered duals).

**P.Axle.Light** — `axle_light(track=0.0, drive=True, steer=False, steer_angle=0.0, dual=False, d=0.74, w=0.24)`
- Rear live axle by default (616 tris); `steer=True` gives the front axle (656); `dual=True` gives a dually rear (1000; ignored with steer).
- Overall width 1.88 single, 1.92 dual. Front strut towers rise to z = +0.50.
- Sockets: `spring_l/r` — rear (0, ±0.52, 0.08), dual (0, ±0.33, 0.08), front strut tops (0, ±0.52, 0.50). `wheel_l/r` at y ±0.82 (dual ±0.84). `input` (0.21, 0, 0), drive only. `ground` (0, 0, −0.37).

**P.Axle.EM** — `axle_em(track=2.3, d=1.9, w=0.75)`
- Rigid planetary axle, 1744 tris. Overall width = track + w (3.05). Ground clearance under the bowl 0.50. k = d/1.9.
- Sockets: `mount_l/r` (0, ±0.25·track, 0.35 k) = (0, ±0.57, 0.35); `top` (0, 0, 0.45 k); `input` (0.79 k, 0, 0); `wheel_l/r`; `ground`.

**P.Axle.Haul.Front** — `axle_haul_front(track=0.0, d=3.6, w=1.1, steer_angle=0.0, crossmember=True)`
- Two single wheels on suspension struts with knuckles, tie rod and two steering rams. 2252 tris. Overall width 6.73 (k = d/3.6; d=2.7, w=0.8 gives 5.02).
- `crossmember=True` (new default) adds the frame cross-beam between the strut brackets and a drop bracket to the ram anchor, so the part is one connected unit.
- Use `crossmember=False` when the frame brings its own strut beam. P.Frame.Haul does: it has its own struts at y ±1.55 and a beam at z ≈ 3.35 above ground, which would overlap mine.
- Struts top at z = +0.56 d = 2.02 (3.82 above ground).
- Sockets: `strut_l/r` (0, ±1.78, 2.02); `beam` (0, 0, 1.90), only with crossmember; `steer_centre` (−0.30, 0, 0.05); `wheel_l/r` (0, ±2.82, 0); `ground` (0, 0, −1.8).

**P.Axle.Haul.Rear** — `axle_haul_rear(track=0.0, d=3.6, w=1.1, a_frame=True)`
- Cylindrical housing, differential bowl, duals each side, A-frame to x = +0.72 d. 3672 tris. Overall width 7.60 (5.64 at d=2.7, w=0.8).
- Sockets: `pivot` (2.59, 0, 0.10), only with a_frame; `strut_l/r` (−0.64, ±0.72, 0.24), now the pins of two-plate clevises; `top` (0, 0, 0.85); `wheel_l/r` (0, ±3.25, 0); `ground`.

**P.Axle.SPMT** — `axle_spmt(drop=1.15, steer_angle=0.0, d=0.78, w=0.25)`
- One pendulum unit: slew ring, forked post, swing arm, ram, two tyres. 672 tris.
- Origin at the centre of the slew ring's top face (the pad under the platform). Tyres touch ground at z = −drop.
- **Use `drop=0.90` on P.Platform.SPMT sockets** (pad 0.60 below the deck top, deck at 1.5). The default 1.15 is for a 0.35-deep pad, as in the brief.
- Valid drop 0.90–1.41; outside it the nearest limit is built with a warning and `ground` gives the drop actually built.
- Extent: y ±0.37, slew ring dia 0.70, x −0.47 to +0.52 at most. Swept radius when slewing is 0.60; tyres alone reach 0.47 sideways at a 90° crab.
- Everything below the fixed ring hangs on the pivot empty `slew` (now at the origin).
- Sockets: `mount` (origin), `ground` (0, 0, −drop), `axle` (−0.08, 0, −(drop − 0.39)) in the steered frame.

**P.Mudguard.Truck** — `mudguard_truck(tandem=False, dual=True, side="both", track=0.0, spacing=1.35, d=1.04, w=0.29, clearance=0.06, flap=True, top_z=0.0)`
- Sheet guard on tubular stays with a rear mud flap. 240 tris for a pair, 256 tandem, 120 single side.
- Same origin as the axle it covers (tandem: midway between the two axles); same dual / track / d / w arguments as P.Axle.Truck.
- Top at z = +0.605, i.e. **1.125 above ground**. A full-width body floor over the wheels must be at ≥ 1.13, or pass `top_z` to cut the crown flat (minimum d/2 + 0.035; `top_z=0.58` gives 1.10 above ground).
- Extent: y ±1.27 (dual), x ±0.58 single / ±1.25 tandem, flap down to 0.20 above ground.
- Sockets: `top_l` / `top_r` at (0, ±track/2, top) = (0, ±0.94, 0.605).

## Changes that affect other modules
- **Light track**: default is now 1.64, not STD LIGHT_TRACK 1.68, so wheel centres are at y ±0.82 instead of ±0.84 (tyres 35 mm inside LIGHT_W). Pass `track=STD["LIGHT_TRACK"]` for the old value.
- **Haul front**: `crossmember=True` is the new default and adds a `beam` socket.
- **SPMT**: axle trail is now 0.08 (was 0.24), drop range is 0.90–1.41 (was 0.89–1.51), and the `slew` empty moved from z = −0.07 to the origin.
- **Mudguard**: default clearance is 0.06 (was 0.10), the single guard is asymmetric (front end 15° above horizontal, rear at axle height plus flap), and the bounds now include the flap.
- **Socket values moved**: EM `mount_l/r` z 0.29 → 0.35, `top` 0.36 → 0.45, `input` x 0.63 → 0.79; haul rear `top` 0.78 → 0.85 and `strut_l/r` by about 2 cm. No socket was renamed.

## Caveats
- **core.STD not edited** (not my file): its ROAD_TRACK comment still says 2.05 applies to dual pairs. Recommend adding `ROAD_TRACK_DUAL=1.88`; my module picks it up automatically.
- **STD has no body-floor height**: bare tyre top is 1.04 and guard top 1.125, both above FRAME_TOP 1.02. Clearance to FIFTH_WHEEL_Z / SKELETAL_DECK_Z (1.25) is 0.125.
- **Triangle targets slightly missed**: drive axle 952 against the reviewer's 900, trailer axle 820 against 800, haul rear 3672 against about 3400. A tractor plus tri-axle trailer now spends about 5,000 tris on running gear, down from about 6,860.
- **Bowl-to-arm joint** on EM and haul axles is cleaner but still a faceted intersection line in close-up; it is not visible at game scale.
- **SPMT crab**: at a 90° crab at the lowest ride height, the post nose reaches y = 0.72 + 0.52 = 1.24, 2.5 cm past the deck edge (1.215). Tyres stay inside.
- **SPMT ram** slightly intersects the post at the highest ride heights.
- **Open meshes**: tyres and rims are not watertight; the rim barrel and the hidden faces of `inner` wheels are omitted.
- Road wheels remain 12-sided, which shows in close-up but not at 10 px/m.