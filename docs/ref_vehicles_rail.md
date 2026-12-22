RAIL family reference (after review fixes). Both modules build clean; all 17 vehicle show configs and 9 part show configs were re-rendered and inspected, plus 30-odd extra parameter sets built for range, coupling and instance-name checks.

Files:
- /Users/antony/projects/modular-vehicles/mvk/parts/loco.py
- /Users/antony/projects/modular-vehicles/mvk/vehicles/rail.py

## WHAT CHANGED vs THE REVIEW
- **V.Wagon.Ore (blocker): fixed.** New part `P.Body.Gondola.Rail` (in loco.py, the only parts file I own). It is a plain rectangular tub with vertical ends and a trough floor, no bays or end platforms. The default V.Train is now four of these.
- **Double-stack well wagon (major): fixed with a different length than the reviewer asked for.** New part `P.Underframe.Well` with a platform-length parameter, 3.1 m width and corner container guides. I used 3.0 m platforms (19.5 m over couplers), not 2.3 m (18.1 m):
  - Trinity's 40 ft stand-alone well car is listed at 64'-2" = 19.56 m (web search).
  - A STD freight bogie is 2.78 m long, so it does not fit between headstock and bulkhead in less than 3.0 m; the part raises below that.
- **Heap through hopper end sheets (major): fixed.** Heap is now 0.3 below the rim with a 0.1 skirt; side views show no cargo below the slope.
- **Duplicate collections from float noise (major): fixed.** V.Loco.Diesel instances plain `P.Frame.Loco`, plain `P.Hood.Loco` and `P.Hood.Loco(length=2.4,style=short)`. V.Loco.Shunter instances exactly the second show configs of frame and hood. Checked by dumping instance names.
- **Shunter (minor):**
  - (a) Length is validated as 11.5..17 with a V.Loco.Shunter error message.
  - (b) `plough=False` now gives a flat yard pilot with footboards (added to P.Frame.Loco).
  - (c) Bogies are wheelbase 2.4, so the tank is 2.3 m.
  - (d) Deck height left as is.
  - (e) End-cab hood raised to 2.15; the centre-cab keeps 1.85 / 1.55.
- **Diesel nose (minor):** now 2.4 L x 2.5 W x 1.5 H (the new P.Hood.Loco 'short' defaults). `length`, `cab_height` and `hood_height` raise outside their ranges.
- **Hygiene (minor):** unused `parts` argument removed; V.Train raises on non-integer or negative counts; new `rear_locos` parameter places reversed banking locos at the tail.
- **V.Wagon.Flat (minor):** new `load=None|'pipes'|'lumber'`, reusing P.Load.Pipes / P.Load.Lumber. 'coils' and '20+20' were not added (containers are V.Wagon.Container's job).
- **Changed defaults to be aware of:** P.Hood.Loco default length is 14.0 (was 14.2); 'short' defaults are width 2.5 / height 1.5 (were 2.2 / 1.30). Registry names are unchanged; two parts were added.

## PARTS — mvk/parts/loco.py

**P.Frame.Loco** — `frame_loco(length=21.2, width=3.1, deck_z=1.72, bogie_centres=None, bogie_len=5.3, pivot_z=1.21, tank=True, plough=True)`
- Loco platform frame: deck, sills, bolster pads, pilots, step wells, end handrails, belly fuel tank.
- `plough=True` is the road-unit snow plough; `plough=False` is a flat pilot plate with footboards at z=0.30.
- `bogie_centres=None` means length - 7.6 when bogie_len > 4.5, else length - 6.0.
- Origin: frame centre, z=0 at top of rail. Extent: x ±length/2 (plough/footboards +0.28), y ±width/2, z 0.14..deck_z (+1.05 handrails).
- Sockets: `bogie_front`, `bogie_rear` (z = pivot_z), `coupler_front`, `coupler_rear` (pilot face at COUPLER_Z, rear rotated 180), `deck`, `deck_front`, `deck_rear`, `tank`.
- Show: default (932 tris); switcher frame `(length=12.9, width=3.0, deck_z=1.56, bogie_len=3.7, plough=False)` (1076 tris).

**P.Hood.Loco** — `hood_loco(length=14.0, style='long'|'short', height=None, width=None, deck_w=3.1, rails=True, blister=True, wings=True)`
- 'long': engine hood with aux cabinet, dynamic-brake blister, doors, exhaust, radiator (winged or flush), roof fans. Defaults 2.65 high, 2.1 wide.
- 'short': wide low nose. Defaults 1.50 high, 2.5 wide.
- Origin: centre of the bottom face (deck level). Extent: x ±length/2, handrails at ±(deck_w/2 - 0.06), z 0..height (+0.3).
- Sockets: `front`, `back`, `top`.
- Show: default (968 tris); shunter hood `(length=8.6, height=2.15, width=1.9, deck_w=3.0, blister=False, wings=False)` (636); nose `(style='short', length=2.4)` (100).

**P.Body.Gondola.Rail** (new) — `body_gondola_rail(length=9.4, width=3.2, height=2.6)`
- Rotary-dump ore gondola tub: vertical ends, side posts, top chord, floor flat over the bogies (z=+0.05) dropping to a trough (z=-0.45) for |x| < length/2 - 3.0. Hollow, open top.
- Origin: bottom centre at wagon deck level (place at RAIL_DECK_Z), as P.Body.Hopper.Rail.
- Extent: x ±length/2 (tub ±(length/2 - 0.30)), y ±width/2, z -0.60 (steps -0.68)..height.
- Sockets: `bogie_f`, `bogie_r` (±(length/2 - 1.45), z=-0.36, exactly the freight bogie pivot, so no packer), `coupler_f`, `coupler_r`, `load` (trough floor), `top` (rim).
- 880 tris. Show: default; `(length=12, height=2.0, width=3.0)` coal gondola.

**P.Underframe.Well** (new) — `underframe_well(length=18.4, end=3.0, width=3.1, pivot_z=0.74)`
- Stand-alone double-stack well-car underframe: deep side sills, well floor, bulkheads, locating stubs, four corner container guides, short end platforms.
- Clear well = length - 2*end (12.4 m default; length=12.2 gives a 20 ft well). Raises if end < 3.0 or width < 2.9.
- Origin: wagon centre, z=0 at top of rail. Extent: x ±length/2, y ±width/2, z 0.20..1.10 (guides to 1.40).
- Sockets (same names as P.Underframe.Wagon): `bogie_front`, `bogie_rear` (±(length/2 - 1.45), pivot_z), `coupler_front`, `coupler_rear`, `deck` (well floor top, z=0.33), `deck_front`, `deck_rear`.
- 916 tris. Show: default; `(length=12.2, width=2.9)`.

Constants: `LOCO_PIVOT_Z = 1.21`, `PILOT_Z = 0.62`.

## VEHICLES — mvk/vehicles/rail.py
All have origin at top of rail, vehicle centre, +X front, flanges at z=-0.03. All export `coupler_front` / `coupler_rear` at the pulling faces (z 0.88, rear rotated 180). Chain with `b.attach(next, to=prev, socket="coupler_rear", child_socket="coupler_front")`.

| Item | Function and parameters | Size L x W x H (L over coupler faces) | Tris | Extra sockets | Reuses |
|---|---|---|---|---|---|
| V.Loco.Diesel | `loco_diesel(length=22.3 [18..25], cab_height=2.75 [2.4..2.85], hood_height=2.65 [2.2..cab_height])` | 22.3 x 3.1 x 4.67; bogie centres 13.6; deck 1.72 | 7212 | cab_roof, hood_top, deck | P.Frame.Loco, 2 x A.Bogie.Rail(axles=3, loco=True, wheelbase=2), P.Hood.Loco short + long, P.Cab.Loco(height=2.75), 2 x P.Coupler.Rail |
| V.Loco.Shunter | `loco_shunter(length=14.0 [11.5..17], cab='end'\|'centre')` | 14.0 x 3.0 x 4.43; deck 1.56 | 5548 / 5720 | cab_roof, deck | P.Frame.Loco(plough=False), 2 x A.Bogie.Rail(loco=True, wheelbase=2.4), P.Hood.Loco, P.Cab.Loco(2.9 x 2.6 x 2.7), couplers |
| V.Wagon.Flat | `wagon_flat(length=14.0, load=None\|'pipes'\|'lumber')` | 15.1 x 2.7 x 1.10 (2.35 pipes, 2.97 lumber) | 3500-4676 | deck, deck_front, deck_rear, load, top | P.Underframe.Wagon('flat'), 2 x A.Bogie.Rail, couplers, P.Load.Pipes / P.Load.Lumber |
| V.Wagon.Container (spine) | `wagon_container(load='40'\|'40hc'\|'20+20'\|'20'\|'tanks'\|None)` | 15.1 x 2.44 x 3.69 | 3816-4272 | deck, top | P.Underframe.Wagon('spine'), bogies, couplers, P.Container.ISO / P.Container.Tank |
| V.Wagon.Container (well) | `wagon_container(load='2x40'\|'well')` | 19.5 x 3.1 x 5.82 | 4484 | deck, top | P.Underframe.Well, bogies, couplers, P.Container.ISO 40 + 40 HC reefer |
| V.Wagon.Tank | `wagon_tank(length=13.0, d=2.9)` | 14.1 x 3.0 x 4.34 | 4520 | top, outlet | P.Body.Tank.Rail, bogies, couplers, 96-tri bolster packer |
| V.Wagon.Hopper | `wagon_hopper(covered=False, load=True, length=12.5, height=2.7)` | 13.6 x 2.95 x 3.8 (heap 4.25; covered 4.28) | 3700-4244 | top, load | P.Body.Hopper.Rail, P.Load.Heap, bogies, couplers, packer |
| V.Wagon.Ore | `wagon_ore(load=True)` | 10.5 x 3.2 x 3.7 (ore crest 4.1) | 3966 / 3448 | top, load | P.Body.Gondola.Rail, P.Load.Heap(8.6 x 2.9 x 0.7, skirt 0.1), bogies, couplers |
| V.Train | `train(kind='ore', wagons=4, locos=1, loco='diesel'\|'shunter', rear_locos=0)` | default 64.3 m; mixed + shunter show config 87.0 m | 23-27k | — | the V.* above |

V.Train notes:
- `kind`: 'ore' | 'hopper' | 'grain' | 'tank' | 'container' | 'doublestack' | 'flat' | 'mixed'.
- 'flat' and 'mixed' now use loaded flats so they read in the tile.
- Adjacent coupler faces coincide (0.0000 m measured on a 2 + 3 + 1-rear consist).
- Triangle counts exceed 20k only because the train is a composite; with two front locos plus a rear one it reaches 33.5k.

## UPSTREAM ISSUES
1. **P.Body.Hopper.Rail / P.Body.Tank.Rail (bodies.py)**: the `bogie_f/r` sockets sit 0.06 m above the A.Bogie.Rail pivot (0.80 vs 0.74 above rail), and the hopper bolster dips 2 cm into the bogie side-frame tops. Rail wagons fill the gap with a small packer. Fix: put the sockets and bolster centre at z = 0.74 - RAIL_DECK_Z = -0.36, with the bolster shallow outboard of |y| 0.72.
2. **P.Body.Hopper.Rail docstring (bodies.py)**: its heap recipe (L-1.2, skirt 0.4 at height-0.5) pokes cargo through the sloped end sheets. Suggest documenting skirt=0.1 at height-0.3.
3. **P.Underframe.Wagon(style='well') (chassis.py)**: fixed 3.6 m platforms and 2.9 m width make a depressed-centre flat, 20.7 m over couplers. Superseded for rail vehicles by P.Underframe.Well; either add `end=` and `width=3.1` and guides there, or drop the style and move P.Underframe.Well into chassis.py.
4. **P.Body.Gondola.Rail and P.Underframe.Well live in loco.py** only because that is the parts file I own. They belong in bodies.py and chassis.py; rail.py and the registry names would not change.
5. **P.Cab.Loco (cabs.py)**: no sill / belt-height parameter (belt fixed at 1.08). On the diesel the lower 0.3 m of windscreen is hidden behind the 1.5 m nose, and on the end-cab shunter the 2.15 m hood covers the centre of the windscreen (realistic, but the glass is not split into side lights). Suggest `belt=1.08` (use 1.35 for wide-nose road units) and an option for two narrow outer windscreens.
6. **P.Cab.Loco end handrail (cabs.py)**: the rail at x = ±(length/2 + 0.05), z 0.98 ends up inside any hood butted against the cab. Suggest `end_rails=True`.
7. **A.Bogie.Rail(loco=True) (running_gear.py / rail.py)**: frame top is 1.24 above rail, which forces a switcher deck of 1.56 (real about 1.40). A low-profile 2-axle loco bogie (0.92-1.0 m wheels, top about 1.08) would let the shunter sit lower.
8. **P.Load.Pipes / P.Load.Lumber are registered in mvk/assemblies/road.py**, so rail.py has to import a road assemblies module for deck loads. Suggest moving them to a parts module.
9. **STD (core.py)**: `RAIL_W=3.0`, `RAIL_H=4.4` are tighter than the heavy-haul stock here (loco 3.1 x 4.67, ore car 3.2, double-stack 5.82). Suggest adding `RAIL_W_HEAVY=3.2`, `RAIL_H_LOCO=4.75`, `RAIL_H_DOUBLESTACK=6.15` so structures (portals, loaders, dumpers) clear them.
10. **preview.py**: with two `--module` options only the last one is rendered.

Sources for the two dimensions checked by web search:
- [Trinity 40' stand-alone well car](https://www.trinityrail.com/railcars/flat-intermodal/40-well-car/) — 64'-2" length.
- [Mount Newman railway (Wikipedia)](https://en.wikipedia.com/wiki/Mount_Newman_railway) — 268-car trains 2.89 km long, which works out to about 10.5 m per ore car.