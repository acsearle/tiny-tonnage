MVK "bodies" family: review fixes done. Files: /Users/antony/projects/modular-vehicles/mvk/parts/containers.py and /Users/antony/projects/modular-vehicles/mvk/parts/bodies.py. Every show config plus 18 extra parameter sets build without errors; contact sheets are in /Users/antony/projects/modular-vehicles/out/previews/. I read the sheets for the reworked items (Heap, Dump, Rock, ADT, Tank.Rail, Flatbed, Box reefer, Mixer, ISO, 40 ft Tank container, covered Hopper); the rest were checked by build log only.

## Changes that affect vehicle authors
- **P.Body.Dump.Rock default length is now 12.8** (was 10.5), with scale unit s = length/11.3 (was /10.5). It is sized to fit P.Frame.Haul as built (wheelbase 5.9, hinge 0.95 behind the rear axle, hoist pins). Extent is now x -2.9 s .. +8.4 s. The 12.8 comes from my recollection of 793F dimensions, not a spec sheet I looked up.
- **P.Body.Box socket `rear` moved to z=0** (was 0.30); the old point is now `rear_sill`.
- **P.Body.Tank.Rail is 0.07 lower** (barrel bottom at z=0.08) and its `top` socket is at 0.08+d+0.26. d is clamped to 2.9.
- **P.Body.Hopper.Rail bay zone is now |x| < L/2-2.8** (was 2.5); bogie sockets unchanged.
- **P.Load.Heap default height is 0.7** (was 0.9) and height is clamped to 0.32*min(L,W).
- **P.Body.Flatbed headboard is 1.5 m** (was 1.1).
- **P.Body.Mixer drum datum is 0.08 higher**: `drum_front` z=1.08, overall H 2.90; `chute` socket at (-3.33, 0, 0.5).
- **Show-config names changed**: `P.Body.Box(length=13.6,height=2.8,reefer=True)`, `P.Body.Flatbed(length=12.4,headboard=False,containers=True)`, `P.Body.Dump(length=4.2,height=1.1,canopy=0)`, `P.Body.Dump.Rock(length=9.6,width=6)`, `P.Load.Heap(length=9,width=5.5,height=1.7)`, `P.Load.Heap(length=11,width=2.6,height=0.8,skirt=0.5)`.
- New parameters (old calls still work): Box `reefer`; Flatbed `containers`; Dump `canopy`, `headboard`; Rock `rams`, `canopy_rise`; ADT `rams`.
- New sockets: ISO `floor`, `twist40_*`/`stack40_*` (45 ft only); Box `rear_sill`, `kingpin`, `landing`, `bogie`; Flatbed `cont40`, `cont20_f`, `cont20_r`, `cont20`; Dump `canopy`; Rock/ADT `eye_l`, `eye_r`.

## Known clashes and limits
- **Rock canopy vs P.Cab.Haul**: canopy underside at the tip is 3.51 above the hinge, which is 6.29 above ground on P.Frame.Haul, but that frame's deck (4.3) plus cab (2.2) reaches 6.5. Lower the deck/cab, or pass `canopy_rise≈0.5`.
- **Rock rams look stubby when lowered**: closed length is about 1.5 m and leans about 36 deg, because P.Frame.Haul's hoist pins are high (1.95 above ground). They read well when tipped.
- **Dump canopy vs cab**: the default canopy overhangs +L/2 by 0.5 m with its underside at about z=1.70, which clears only the low cabover (roof +1.65, but its beacon bar is at +1.76). Use `headboard≈0.75` for a full cab (+2.05), or `canopy=0`.
- **Box `reefer=True`** overhangs +L/2 by 0.45 m at z ≥ H-1.9; intended for trailers.
- **Hopper end slopes are 39 deg** at the default height because of the narrower bay zone. Bogies with a wheelbase over 1.8 will foul the outer bays.
- **Tank.Rail handrail loop** only appears for d ≤ 2.66 (RAIL_H limit).
- **Container.Tank is 772 tris**, above the 650 the review asked for.
- All pose parameters (`tilt`) are baked at build time. If you rotate a 'pivot' empty yourself, pass `rams=False`.

## Review items not done as suggested
- Tank container: the intermediate hoop has posts, a bottom cross rail and top braces to the vessel, not a top cross rail (it would hit the manway).
- Tank.Rail: clamped at d=2.9 rather than 2.95, so the side ladders stay inside RAIL_W.
- Heap: clamp is 0.32*W rather than 0.38*W because the crest is rounded; the saddle dip is up to 28% rather than 15%.
- Road Tank: added the hose tube on the left only; no side under-run rails.

# Reference

Conventions: metres, +X front, +Y left, +Z up. ORIGIN is the centre of the bottom mounting face unless stated. Road bodies: z=0 sits on chassis rails (STD FRAME_TOP). Rail bodies: z=0 at wagon deck (STD RAIL_DECK_Z).

## mvk/parts/containers.py

All containers: exact STD envelope (W 2.438; H 2.591, or 2.896 high-cube; L 6.058 / 12.192 / 13.716). `length` is 20 | 40 | 45 in feet; anything else raises. Doors at -X.

Common sockets: `top` (0,0,H), `front` (L/2,0,0), `rear` (-L/2,0,0), `twist_fl/fr/rl/rr` at (±(L/2-0.1015), ±1.1295, 0), `stack_fl/fr/rl/rr` the same at z=H.

**P.Container.ISO** — `container_iso(length=20, high_cube=False, style='dry')`
- style: 'dry' (corrugated, roofed) | 'open_top' (hollow, roof bows) | 'reefer' (smooth walls, machinery face on +X).
- Recessed doors with four 0.05 lock bars and handle bands; fork pockets on 20 ft; 45 ft has extra castings at the 40 ft positions.
- Extra sockets: `floor` (0,0,0.175); 45 ft only: `twist40_*` / `stack40_*` at x=±5.9945.
- Tris: 488 (20 dry), 640 (40 HC), 608 (20 open_top), 360 (40 reefer), 784 (45).

**P.Container.ISO.Lite** — `container_iso_lite(length=20, high_cube=False)`
- 36 tris; plain box with proud end frames, for ship and yard stacks. Common sockets only.

**P.Container.Tank** — `container_tank(length=20)`
- 2.26 m dia vessel in an open frame with end diagonals, saddles, manway, walkway, ladder at -X/+Y. Lengths over 20 ft get a mid-length frame hoop.
- Common sockets only. 772 tris (20), 880 (40).

**P.Container.FlatRack** — `container_flatrack(length=40)` (unchanged)
- 0.62 m girder base, fixed end walls. Extra socket `deck` (0,0,0.62). 456 / 396 tris.

## mvk/parts/bodies.py

**P.Body.Box** — `body_box(length=7.2, height=2.6, width=2.55, reefer=False)`
- Extent x ±L/2, y ±W/2, z 0..height (overall; cargo floor at 0.30). `reefer=True` adds a nose unit 1.9 W × 1.75 H × 0.45 D on +X.
- Sockets: `top` (0,0,H), `front` (L/2,0,0), `rear` (-L/2,0,0), `rear_sill` (-L/2,0,0.30), `floor` (0,0,0.30), `kingpin` (L/2-1.2,0,0), `landing` (L/2-3.6,0,0), `bogie` (-L/2+2.7,0,0).
- Tris 384–672.

**P.Body.Flatbed** — `body_flatbed(length=7.2, headboard=True, stakes=False, width=2.55, containers=False)`
- Deck top z=0.28; headboard to z=1.78; stake sides 0.8 m. Side raves have stake pockets every 0.6 m; rear bolster with lights.
- `containers=True` adds twist-lock nubs (0.05 high) at the casting positions of every box that fits.
- Sockets: `deck` (0,0,0.28), `deck_front` (L/2, or L/2-0.1 with headboard), `deck_rear`, `front`, `rear` (z=0).
- Container seat sockets (place the container origin there, z=0.28), present whenever the box fits, regardless of `containers`. Usable deck = L, less 0.1 with a headboard; xc = -0.05 with a headboard, else 0.
  - usable ≥ 12.19: `cont40` (xc), `cont20_f` (xc+3.067), `cont20_r` (xc-3.067)
  - usable ≥ 6.06: `cont20` (xc)
- Tris 612–1128.

**P.Body.Tank** — `body_tank(length=7.0, d=2.2, section='round', compartments=3)`
- section 'round' | 'ellipse' (d wide × 0.72 d high). Shell top = 0.24 + d (round) or 0.24 + 0.72 d (ellipse).
- Extent x ±L/2 exactly, y ±(d/2+0.02), z 0..shell top + 0.47 (handrail, left side). Rear cabinet 0.45 long; manifold on the right; hose tube on the left; ladder rear-left.
- Sockets: `top` (0,0,shell top), `front`, `rear` (z=0), `outlet` (-L/2+0.225, -min(d/2,0.95), 0.25).
- Tris 680–1672.

**P.Body.Mixer** — `body_mixer(tilt=13.0)`
- Origin: subframe bottom centre; front at +X, discharge at -X.
- Extent x -3.47..+2.75 (subframe ±2.75; chute overhangs the rear, drawn folded for transit), y -1.17..+1.20, z 0..2.90 (3.12 at tilt=16). Drum 2.24 dia × 4.3 long.
- Sockets: `front` (2.75,0,0), `rear` (-2.75,0,0), `chute` (-3.33,0,0.5), `hopper` (-2.23,0,2.83), `drum_front` (2.0,0,1.08; rotated by tilt), `drum_mouth` (-2.19,0,2.05).
- 1370 tris.

**P.Body.Dump** — `body_dump(length=5.5, width=2.4, height=1.4, tilt=0.0, canopy=0.9, headboard=0.35)`
- Front wall at x=L/2-0.4; the hoist sits in the 0.4 m well ahead of it. `canopy` = plate length forward of the front wall (0 = none). `headboard` = front wall rise above the tray sides.
- Extent (tilt 0): x -L/2 .. L/2 + canopy - 0.4, y ±W/2, z 0 .. height + headboard + 0.09*canopy (1.86 default).
- Objects: `subframe` and `hoist` (static, multi-stage telescopic ram recomputed for tilt); `pivot` empty at the hinge carrying `tray` and `tailgate`. tilt 0..50.
- Sockets: `hinge` (-L/2+0.5,0,0.2; static), `load` (tray floor centre, tilts; (-0.15,0,0.27) at tilt 0 for the default), `top` (0,0,height), `front`, `rear` (z=0), `canopy` (tip underside, tilts; only if canopy > 0).
- Tris 448–692.

**P.Body.Dump.Rock** — `body_dump_rock(length=12.8, width=7.6, tilt=0.0, rams=True, canopy_rise=0.25)`
- Origin: on the body hinge pin line, y=0 (attach to the P.Frame.Haul `hinge` socket). s = length/11.3 (1.133 default); width is independent.
- Extent (tilt 0): x -2.9 s .. +8.4 s (-3.29..+9.52), y ±W/2, z -0.25 s .. about 3.4 s (3.86); rams reach z=-0.99.
- Floor top at the sides: 0.3 s at x=5 s, 0.95 s at x=0.9 s, 1.85 s at the tail; centreline 0.2 s lower. Side rails at 2.9 s; front wall top at x=6.3 s; canopy x 6.2 s..8.4 s, tip underside (2.85+canopy_rise) s.
- Stringers at y=±0.69 s (0.78, on the frame rails), bottom z=-0.06 s.
- Works at 9.6×6.0 and 7.5×5.0.
- Sockets: `hinge` (0,0,0), `hoist_l/r` (3.6 s, ±1.1 s, 0.1 s) = (4.08, ±1.25, 0.11) (tilt), `eye_l/r` (2.5 s, ±1.1 s, -0.73 s) = (2.83, ±1.25, -0.83) (static, only with rams=True; equals P.Frame.Haul hoist_l/r relative to its hinge), `load` (2.6 s, 0, 0.6 s) (tilts), `canopy` (8.4 s, 0, about 3.25 s) (tilts).
- Everything except `hoist` is under `pivot`. Tris 876 (708 without rams).

**P.Body.Dump.ADT** — `body_dump_adt(length=6.2, width=3.3, tilt=0.0, rams=True)`
- Origin: hinge pin line. s = length/6.2.
- Extent x -0.21 L .. +0.79 L, y ±W/2, z -0.12 s .. 1.95 s; rams reach -0.55 s. Floor top 0.2 s above the hinge, 0.74 W wide. tilt 0..65.
- Sockets: `hinge`, `hoist_l/r` (3.3 s, ±(0.37 W + 0.12 s), 0.55 s) (tilt), `eye_l/r` (1.7 s, same y, -0.45 s) (static, with rams), `load` (2.0 s, 0, 0.2 s) (tilts).
- Tris 548 (380 without rams).

**P.Body.Hopper.Rail** — `body_hopper_rail(length=12.5, height=2.4, width=2.95, bays=0, covered=False)`
- Origin: bottom centre at deck level. Extent x ±L/2, y ±W/2, z -0.78 (bay doors) .. height (+0.45 roof if covered). Sills hang to -0.3.
- bays=0 means automatic (3 if L > 11, else 2).
- Sockets: `bogie_f/r` (±(L/2-1.45), 0, -0.3), `coupler_f/r` (±L/2, 0, -0.22; rear rotated 180), `load` (0,0,0), `top`.
- Loading: a P.Load.Heap(L-1.2, W-0.3, 0.9, skirt=0.4) placed at z=height-0.5 reads as filled to the rim.
- Tris 868–1468.

**P.Body.Tank.Rail** — `body_tank_rail(length=13.0, d=2.9, walkway=True)`
- Origin: deck level. Extent x ±L/2, y ±max(d+0.1, 2.6)/2 (3.00 at d=2.9), z -0.3 .. 0.08+d+0.26 (3.24; 4.34 above rail). With d ≤ 2.66 a 0.5 m handrail loop takes it to 0.08+d+0.55.
- Curved side ladders at x=0 on both sides to a 1.5×1.5 dome platform; end ladders; end platforms with handrails.
- Sockets: `bogie_f/r` (±(L/2-1.6), 0, -0.3), `coupler_f/r` (±L/2, 0, -0.22), `top` (0,0,0.08+d+0.26), `outlet` (0,0,-0.25).
- Tris 1856–1932.

**P.Load.Heap** — `load_heap(length=4.0, width=2.2, height=0.7, skirt=0.0, seed=0)`
- Material 'cargo'. Repose-angle mound (about 37 deg flanks, rounded crest, smooth shaded); long piles get a wandering crest with peaks about one width apart.
- skirt=0: free-standing, footprint corners rounded at 0.25*min(L,W). skirt>0: full rectangular footprint with vertical sides down to z=-skirt (put the origin at the container rim).
- Origin: footprint centre at z=0. Extent x ±L/2, y ±W/2, z -skirt .. min(height, 0.32*min(L,W)). Works with W > L.
- No sockets. About 300–570 tris.

Private helpers in bodies.py, not registered: `_tray`, `_plate`, `_tele_ram`, `_hoist_pair`, `_ladder`, `_subframe`, `_hollow_frustum`.