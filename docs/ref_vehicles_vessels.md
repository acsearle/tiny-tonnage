VESSELS family – revised. Files: /Users/antony/projects/modular-vehicles/mvk/vehicles/marine.py, /Users/antony/projects/modular-vehicles/mvk/parts/marine_extra.py. All 24 vehicle/assembly show configs and 13 part show configs build and were re-rendered to /Users/antony/projects/modular-vehicles/out/previews/; I looked at the sheets for every vehicle except the feeder, plus the non-default variants listed under "Checked variants" (scratch renders in /private/tmp/claude-501/s/575435718679/scratchpad/pv/).

ONE REGISTRY NAME CHANGED: my A.Stack.Container is now **A.Stack.Column**. mvk.vehicles.port registers the same key "A.Stack.Container" (a yard block with different parameters) and, importing later, owned the registry entry; both functions would also have shared cached collection names. Everything else keeps its name.

## What was fixed (by review item)
- **Neopanamax stacks (blocker)**: 'auto' now really resolves to 'hybrid': 42,956 tris, 421 real box columns (top tier of every row) on 39 P.ContainerStack.Bay blocks. Buried hatches use the new 24-tri P.HatchCover.Lite. The mode is chosen from real part tri counts before anything is added, and stored as `c["mvk_stack_mode"]`. Explicit neopanamax `stacks='lite'` raises ValueError (~128.8k tris); explicit 'hybrid' and 'block' are fine.
- **fill / seed**: `_column_heights` rewritten. fill=1 gives every row at the bay's full tier count; at 0.9 bays are full, some a tier short as a whole, some with one group of 2-4 adjacent rows a tier low; spread within a bay is at most 2. Block and hybrid modes now reproduce the same per-row heights (one block per run of equal rows, ragged=False).
- **Stowed jibs**: cranes stow slewed 8° alternately port/starboard with reach = pitch + 1, so each jib passes beside the next crane and its P.Crane.JibRest stands on the cross-deck (rotated with the slew), not on a hatch cover. `{}` (all stowed) added to the show list.
- **V.Barge.Deck**: load now runs between the end bollards, centred on x=0: 4 bays x 3 rows on 60 x 11, 5 x 4 on 76.5 x 11.4, 6 x 5 on 90 x 16. V.Barge.Tank trunk is L - 9 m.
- **Docstrings**: corrected for mode, fill semantics and the 0.7 x container ballast factor.
- **Tug**: winch 0.8 m behind the house (scaled to fit before the bitt), dark tow wire winch → H-bitt → staple, waterline socket = 0.85 x depth.
- **Pusher**: tiers clamped by length; new bare P.Wheelhouse.Pilot on top, twin stacks moved to the main deckhouse roof aft. I did not align the upper tiers' aft ends as suggested, because that would put the stacks inside tier 2; upper tiers are 0.72 x and stepped 1.2 m at the front instead.
- **Tow**: `pusher='auto'|'rhine'|'linehaul'` (auto picks the 45 x 14 boat above 4 barges); face wires start at the winch sockets; wire radius 0.08; `load=False` now also applies to 'mixed'. The rearmost row is turned end for end so short rakes meet inside the raft (smaller notch).
- **Coaster**: each hold has two folding cover sets, open panels about 4 m.
- **Empty open holds**: new P.Hold.Empty lining replaces the flat black plate.
- **Tint / TankTrunk**: Tint uses the containers module's envelope and socket helpers and gains `high_cube`; the pump house is a P.Deckhouse.Boat instance.
- **Dimensions**: handymax draft 11.0; handysize now 170 x 27 x 14, T 9.5, 5 hatches, 4 cranes; rows across 9 / 13 / 20 via the layout's `edge` parameter.

Not done: the block-part look below the top tier on the neopanamax (no tier lines), and the foremost stowed jib still reaches close to the foremast (it clears it, 3.3 m to the side).

## Reference – vehicles (mvk.vehicles.marine)
All: ORIGIN keel/bottom z=0 at midships on the centreline, bow +X; every one exports `waterline`.

| Registry name | Function | Parameters | Size (default) | Tris (show configs) | Sockets | Reuses |
|---|---|---|---|---|---|---|
| A.Stack.Column | `stack_column` | tiers=4, length=40, seed=0 | 12.19 x 2.44 x tiers*2.59; origin bottom centre | 72-252 | top | P.Container.ISO.Lite, P.Container.ISO.Tint |
| V.Ship.Bulk | `ship_bulk` | size='handymax' (handysize, handymax, panamax, capesize), open_hatches=0, cargo=True, laden=True, lifeboat='freefall' | 180 x 30 x 39.4 (capesize 290 x 45 x 50.7) | 10.9k-13.1k | waterline, deck, bow, stern, side_l, side_r, bridge_top, hold_1..N | P.Hull.Ship, P.Superstructure.Ship, P.Funnel.Ship, P.HatchCover, P.Crane.Deck, P.Crane.JibRest, P.Load.Heap, P.Hold.Empty, P.Mast.Ship, P.Anchor.Windlass, P.Winch.Mooring, P.Bollard |
| V.Ship.Coaster | `ship_coaster` | length=100, open_hatches=0 (0-2 holds), cargo=True, laden=True | 100 x 16 x 25.8 | 6.5k-7.6k | waterline, deck, bow, stern, side_l, side_r, bridge_top, hold_1, hold_2 | as bulk, no cranes |
| V.Ship.Container | `ship_container` | size='panamax' (feeder, panamax, neopanamax), fill=0.9, seed=0, stacks='auto' (lite, hybrid, block), laden=True | 294 x 32.2 x 50.5; feeder 140 x 23 x 34.9; neopanamax 366 x 51 x 67.4 | 51.3k / 8.7k / 43.0k | waterline, deck, bow, stern, side_l, side_r, bridge_top, load, bay_first, bay_last | P.Hull.Ship, P.Superstructure.Ship, P.Funnel.Ship, P.HatchCover, P.HatchCover.Lite, P.Lashing.Bridge, P.ContainerStack.Bay, A.Stack.Column, outfit parts |
| V.Barge.Hopper | `barge_hopper` | length=60, beam=11, depth=4, load=True, fill=0.8, seed=0 | 60.2 x 11.2 x 5.1 | 1.0k-1.8k | waterline, deck, bow, stern, load | P.Hull.Barge, P.Load.Heap |
| V.Barge.Deck | `barge_deck` | length=60, beam=11, depth=4, load='containers' ('none'), tiers=2, fill=0.85, seed=0 | 60.2 x 11.2 x 9.2 | 0.9k-2.7k | waterline, deck, bow, stern, load (now at x=0) | P.Hull.Barge, A.Stack.Column |
| V.Barge.Tank | `barge_tank` | length=60, beam=11, depth=4, laden=True | 60.2 x 11.2 x 8.3 | 3.0k | waterline, deck, bow, stern, manifold_l, manifold_r | P.Hull.Barge, P.Deck.TankTrunk |
| V.Tug | `tug` | length=28, beam=10 | 29.1 x 10.8 x 13.5 | 2.8k | waterline, deck, tow_aft, winch, staple (new), bow_fender, top | P.Hull.Tug, P.Wheelhouse.Tug, P.Winch.Towing + wire glue |
| V.Tug.Pusher | `tug_pusher` | length=32, beam=11, tiers=1 (clamped: 1 below 30 m, ≤2 below 45 m, ≤3 from 45 m) | 32.3 x 11.6 x 13.8; 45 x 14 two-tier 45.3 x 14.6 x 16.0 | 3.4k / 4.4k | waterline, deck, push, knee_l, knee_r, winch_l, winch_r (new), stern, top | P.Hull.Pusher, P.Deckhouse.Boat, P.Wheelhouse.Pilot, P.Funnel.Ship, P.Winch.Mooring |
| V.Tow.River | `tow_river` | long=2, abreast=2, barges='hopper' (container, tank, mixed), load=True, barge_length=60, barge_beam=11, pusher='auto' (rhine, linehaul), seed=0 | 153 x 22.3 x 14.6 | 9.9k / 17.0k | waterline, pusher, bow, stern | V.Tug.Pusher, V.Barge.Hopper / Deck / Tank + lashing glue |

Notes:
- Bulk `laden=False` puts the waterline at 0.55 x draft; container at 0.7 x.
- Barge waterline is 0.7 x depth loaded, 0.6 m light.
- Container `stacks`: 'lite' = every box an instance; 'hybrid' = top tier of every row real boxes over block cores; 'block' = blocks only; 'auto' = most detailed under ~56k (feeder and panamax lite, neopanamax hybrid).

## Reference – parts (mvk.parts.marine_extra)
| Registry name | Function | Parameters | Origin / extent | Sockets | Tris |
|---|---|---|---|---|---|
| P.Hull.Pusher | `hull_pusher` | length=32, beam=11, depth=3, draft=1.8 | keel at midships; x to L/2+0.3 at the knee faces | deck, deckhouse, waterline, push, stern, winch_l/r, knee_l/r | 1.9k-2.2k |
| P.Deckhouse.Boat | `deckhouse_boat` | length=16, width=7.6, height=2.6, rail=False, windows=True | base centre; z -0.3 .. height+0.12 | top | 64-460 |
| P.Winch.Towing | `winch_towing` | none | bed plate centre; 3.0 x 3.4 x 2.2 | lead | 356 |
| P.Deck.TankTrunk | `deck_tank_trunk` | length=44, width=8.6, height=0.9, tanks=6 | trunk footprint centre at deck level | top, manifold_l, manifold_r | 1.9k |
| P.Container.ISO.Tint | `container_iso_tint` | length=40, high_cube=False (new), tint='accent' | bottom centre | top, front, rear, twist_*, stack_* | 36 |
| P.HatchCover.Lite (new) | `hatch_cover_lite` | length=12.6, width=30, coaming=1.2 | hatch centre at deck; same envelope as the pontoon P.HatchCover | top, hold | 24 |
| P.Hold.Empty (new) | `hold_empty` | length=18, width=16, coaming=1.5 | hatch centre at deck; z 0.12 .. coaming-0.1 | floor | 82 |
| P.Wheelhouse.Pilot (new) | `wheelhouse_pilot` | length=4.2, width=5.0, height=2.5, base=0 (trunk height) | base centre; 5.3 x 5.9 x 6.5 (+base) | top, floor | 266-318 |

## Checked variants
- V.Ship.Container: neopanamax at fill 1.0 / 0.5 / 0.0 and stacks='block'; panamax at fill 1.0 and stacks 'hybrid' / 'block'; feeder at fill 0.3. Instance counts and tri counts were read from the built collections (panamax lite 51.3k-53.0k, neopanamax hybrid 39.5k-43.0k, block 27.8k).
- V.Ship.Bulk(open_hatches=5, cargo=False), V.Ship.Bulk(size=handysize, open_hatches=1), V.Ship.Coaster(open_hatches=2, cargo=False), V.Tow.River(long=3, abreast=3, barges=container), V.Barge.Deck(length=90, beam=16, tiers=3).

## UPSTREAM ISSUES
- **mvk.vehicles.port – A.Stack.Container**: same registry key as my former assembly; I renamed mine to A.Stack.Column. Suggest core.py raise on duplicate keys registered from different modules.
- **P.Container.ISO.Lite (containers.py)**: no `tint` parameter, so P.Container.ISO.Tint still repeats its three box calls (it now shares `_env` / `_corner_sockets`, which are private names). Suggest `tint=` on Lite, then delete Tint.
- **P.HatchCover (marine.py)**: an empty open hold is a flat dark plate at deck level, and the pontoon cover costs ~660 tris. Suggest a recessed or lined hold and a cheap closed pontoon mode; P.Hold.Empty and P.HatchCover.Lite are my stand-ins.
- **P.ContainerStack.Bay**: no per-row height input and no tier lines within a colour segment. I place one block per run of equal-height rows; a `heights=[...]` parameter would be cleaner.
- **container_bay_layout**: default `edge=0.6` gives 8 rows on 23 m and 12 on 32.2 m (real 9 and 13); I pass edge 0.3 and 0.05. The hatch width it returns can exceed the beam at small edge values (I clamp to beam - 1.0). Suggest rows = int((B - 0.8) / 2.47) and clamping the hatch.
- **P.Crane.Deck / P.Crane.JibRest**: on the handymax the rest foot ends up about 0.15 m into the coaming stays of the hatch aft of it. A `rest_inboard` parameter on the crane's jib_rest socket would let it be placed exactly.
- **P.Hull.Ship**: the bulb still shows as a knob on the blunt bulk bow; the neopanamax funnel island is a bare casing with no deckhouse.
- **P.Hull.Barge**: no sockets for its bollards (the tow hard-codes L/2-1.6, -L/2+1.4, B/2-0.9); no flat-deck extent helper for style='deck'; no box-end option (`rake='both'|'bow'|'none'`), so rows of a tow still meet rake to rake. The midships bollards overlap a four-row stack on 11.4 m beam by about 0.12 m (hidden).
- **P.Hull.Tug**: no socket for the towing staple (I use -0.34 L, as modelled); tow_aft (-0.2 L) leaves little room for the winch, which I scale to 0.55-1.0. Default draft 0.118 L is shallow for an ASD tug; I only moved the vehicle's waterline socket.
- **P.Wheelhouse.Tug**: always carries its own deckhouse and funnels, which is why the pusher needed P.Wheelhouse.Pilot. A `funnels=False` / `deckhouse=False` option would let the two share geometry.
- **P.Winch.Mooring**: no wire-lead socket; face wires start at 0.6 x its height above the seat.
- **preview.py**: only the last `--module` argument is honoured.