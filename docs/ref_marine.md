MARINE FAMILY - compact reference (module `mvk.parts.marine`, file /Users/antony/projects/modular-vehicles/mvk/parts/marine.py)

All review majors are fixed and most minors; the changes were checked in re-rendered previews and in scratch assemblies of a 180 m geared bulker, a 229 m side-rolling bulker, a 100 m coaster, a 300 m container ship and two tugs. The 33 show configs build without error. Not done: the stowed-jib support is a separate part you must place (not built into the crane), and the empty hold is still a dark floor at deck level (a floor below deck would be hidden by the hull's deck face).

## Changes that affect assemblers
- **Bulk house moved forward**: `superstructure` socket is now `-L/2 + clamp(0.14*L, 17, 34)` (was 0.10*L). `cargo_aft` moved with it.
- **`funnel_aft` moved**: bulk `x_ss - 10.5`, container `x_ss - 11` (was -11 / -14).
- **`windlass` socket moved aft**; new `hawse_l` / `hawse_r` sockets on the hull.
- **`P.Superstructure.Ship` defaults changed**: `width` 24 (was 28); `wing_span` default `width + min(6, width/4)` (was width+3); casing height now `casing_tiers`, default `tiers-2` (was fixed 2 tiers).
- **`P.Hull.Tug`**: `depth` / `draft` default to None and scale with length. Sheer now starts forward of the house. `wheelhouse` socket z is about depth+0.05 (was depth+0.19).
- **`P.Wheelhouse.Tug`** has a 0.5 m skirt below its origin (bounds z from -0.5).
- **`P.HatchCover`**: the default show config for side_rolling is now `width=12.5`.
- **New sockets**: hull `hawse_l` / `hawse_r`; superstructure `boat_deck`; funnel `base`; crane `jib_rest`.
- **New parameters**: `casing_tiers` (superstructure); `casing_h` / `casing_l` / `casing_w` (funnel); `cargo` / `max_half_breadth` (hatch cover); `chain` (windlass); `style` (`bulk_hatch_layout`).
- **New parts**: `P.Crane.JibRest`, `P.ContainerStack.Bay`, `P.CellGuide.Bay`.
- No registry names were renamed.

## Plain helper functions (no Blender needed)
- `ship_layout(length=180, beam=30, depth=16, draft=10, style='bulk', bow='bulbous')` returns a dict: `x_superstructure, x_funnel, x_cargo_aft, x_cargo_fwd, x_cargo2_aft, x_cargo2_fwd` (the last two are None unless container and L>=200), `x_forecastle_break, x_midbody_aft, x_midbody_fwd, z_deck, z_forecastle, z_waterline, z_top`.
- `ship_deck_half_breadth(x, length, beam, depth, draft, style, bow)` returns the main-deck half breadth at x.
- `bulk_hatch_layout(length=180, beam=30, depth=16, draft=10, bow='bulbous', hatches=None, gap=7.0, style='folding')` returns `([(x, hatch_len, hatch_width)...] aft to fwd, [crane_x...])`.
  - Pitch is about 27 m (about 20 m below 130 m LOA); hatch length is at most 24 m.
  - Width is 0.55*B for B>=26, else 0.68*B. For `style='side_rolling'` it is capped at 0.45*B-1.
  - 180x30: 5 hatches of 18.9 x 16.5 (12.5 side-rolling), cranes at x = -29.3, -3.4, 22.6, 48.5.
  - 229x32.26: 6 hatches of 20.5 x 17.7 (13.5 side-rolling).
  - 100x16: 3 hatches of 16 x 10.
- `container_bay_layout(length=300, beam=45, depth=24, draft=13, bow='bulbous', tiers=6, bay_pitch=13.7, row_pitch=2.47, base=1.8, edge=0.6)` returns a list of bays aft to fwd. Each bay is a dict:
  - `x`: centre of the 40 ft boxes; `rows`; `ys`; `z` = depth+1.8 (bottom of first tier).
  - `tiers`: steps down by 1, 2 and 3 over the three bays nearest the bow.
  - `hatch` = (12.6, rows*2.47-0.6, 1.2), for `P.HatchCover(style='pontoon')`.
  - `lashing_x`: exact centre of the 1.5 m gap forward of the bay, or None for the last bay of a group.
  - 300 m ship: 17 bays (3 aft of the house at x = -135.9, -122.2, -108.5; 14 forward from -68.9 to 109.2), 14-17 rows.
  - Pass a smaller `tiers` for feeders (e.g. 3-4 for a 120x20 hull).
- `barge_hold(length=60, beam=11, depth=4)` returns `(x_centre, hold_len, hold_width, hold_depth, floor_z)`; the default is (-1.46, 44.9, 9.2, 4.6, 0.5).

## Parts

### P.Hull.Ship
`hull_ship(length=180, beam=30, depth=16, draft=10, style='bulk'|'container', bow='bulbous'|'raked')`
- **Origin**: midships, centreline, keel z=0, bow +X.
- **Extent**: x ±L/2, y ±B/2, z 0 .. depth + forecastle (2.2-3.8) + bulwark 1.2. About 1,300 tris.
- **Range**: built for 100-300 m. Raises ValueError below 50 x 6 x 3.5. Forecastle and bulwark scale down below 100 m.
- **Sockets**, all at deck level unless noted:
  - `deck` (0,0,D); `waterline` (0,0,T).
  - `superstructure`: 180 m bulk -64.8; 100 m -33; 229 m -82.4; 300 m container -84.
  - `funnel_aft`: on a bulk hull it lies under the default house casing, so use the house's own `funnel` socket instead. On a container hull it is the seat of the cased funnel.
  - `cargo_aft`, `cargo_fwd`; `cargo2_aft`, `cargo2_fwd` (container, L>=200 only).
  - `forecastle`, `mast_fore`, `windlass` (x of the windlass shafts, on the centreline), `hawse_l` / `hawse_r` — all at forecastle-deck level.
  - `bow` (stem head); `stern` (-L/2+5).
- **Show configs**: default; 300x45x24x13 container; 100x16x8x6 raked.

### P.Superstructure.Ship
`superstructure_ship(width=24, tiers=5, length=14, tier_h=2.8, wing_span=None, casing=7.0, lifeboat='davit'|'freefall'|'none', casing_tiers=None)`
- **Origin**: centre of the base of the accommodation block, front +X.
- **Extent**: x from -length/2-casing to +length/2; a free-fall boat adds about 0.9*boat length (6-8.5 m) aft. y ±max(width, wing_span)/2. z to (tiers+1)*tier_h + about 6.5.
- **Set `wing_span` to the ship's beam.**
- `casing` is the casing length; `casing_tiers` defaults to tiers-2.
- `'davit'`: open boat deck on top of the 2nd tier, with the upper tiers inset 13% of width (max 3.2 m) per side; meant for width >= 20. With tiers=2 the boats sit under the bridge wings.
- `'freefall'`: boat on the centreline aft of the casing.
- **Sockets**: `funnel` (casing top; default (-10.5, 0, 8.58); with casing=0 it is at deck level 5 m aft of the block), `bridge_top`, `mast`, `wing_l`, `wing_r`, `boat_deck`.
- **Stern clearance with a free-fall boat**: 2.4 m on the 180 m hull (14 m house + 7 m casing), 2.2 m on the 100 m hull (width 13, tiers 3, length 9, casing 4), 9.3 m on the 229 m hull.
- 740-1,040 tris.

### P.Funnel.Ship
`funnel_ship(height=10, length=6.0, width=4.5, pipes=3, casing_h=0.0, casing_l=None, casing_w=None)`
- **Origin**: base centre (of the casing tower when `casing_h` > 0).
- `casing_l` defaults to length+1.5, `casing_w` to width+4.
- **Sockets**: `top`, `base` (top of casing).
- 134-230 tris.

### P.HatchCover
`hatch_cover(length=18, width=16, style='folding'|'side_rolling'|'pontoon', coaming=1.5, open=0.0, cargo=0.0, max_half_breadth=None)`
- **Origin**: hatch centre at deck level, long axis X.
- **Extent**: x ±(length/2+0.3), y ±(width/2+0.3), z to coaming + 0.5-0.8.
- `side_rolling` rails and open panels reach y = ±(width+0.6). Keep width <= beam/2 - 1.6, or pass `max_half_breadth` to clip them.
- Folding panels stand about 4.5 m above the coaming when open.
- `cargo` 0..1 draws a cargo heap inside the coaming.
- **Sockets**: `top` (cover top; pontoon = container seat at coaming+0.6), `hold`.
- 290-720 tris.

### P.Crane.Deck
`crane_deck(reach=24, height=12, luff=5.0, slew=0.0, hook_drop=None)`
- **Origin**: pedestal base centre; jib points +X at slew 0.
- Jib length is reach-2.2, from a pivot 2.2 m forward of the slew axis and 1.1 m above the slew ring.
- **Objects**: pedestal / slew empty → house, ropes / jib_pivot empty → jib.
- **Sockets**: `slew`, `jib_pivot`, `jib_tip`, `hook`, `jib_rest` (jib underside 3 m inboard of the tip; default (20.97, 0, 14.32)).
- 484 tris.

### P.Crane.JibRest (new)
`crane_jib_rest(height=14.4)`
- Post with a U cradle; cradle axis along X. **Origin**: base centre. **Socket**: `top`. 84 tris.
- Use `height` = crane `jib_rest` z, placed at (crane_x + jib_rest.x, 0, deck).

### P.Mast.Ship
`mast_ship(height=12.0)` — origin base centre; socket `top`. 144 tris.

### P.Bollard
`bollard()` — 1.7 x 0.6 x 0.85, origin base centre, no sockets.

### P.Winch.Mooring
`winch_mooring(drums=1)` — 2.2 x (1.5*drums+2.2) x 1.9, shaft along Y, no sockets.

### P.Anchor.Windlass
`anchor_windlass(chain=4.4)`
- **Origin**: bed plate centre. **Extent**: x -1.1 .. chain+0.5, y ±1.85.
- Chain and hawse are at local y = +1.15. `chain` is clamped to 2.4-8.
- **Socket**: `hawse` (chain, 1.15, 0).

### P.Lashing.Bridge
`lashing_bridge(width=42.0, tiers=3, tier_h=2.6, row_pitch=2.47)`
- **Origin**: base centre on deck, spans Y, x ±0.5. Fits the 1.5 m bay gap. **Socket**: `top`.

### P.ContainerStack.Bay (new)
`container_stack_bay(rows=16, tiers=6, length=40, row_pitch=2.47, seed=0, ragged=True)`
- Low-poly block of stacked boxes for one bay: 1-3 tinted segments per row, ragged heights, at most 36 tris per row.
- **Origin**: bottom centre, boxes along X. **Socket**: `top`.
- Use this instead of instancing containers: a full 300 m deck load is about 9k tris.

### P.CellGuide.Bay (new)
`cellguide_bay(rows=16, tiers=4, row_pitch=2.47, length=40)`
- Empty-bay guide frame; same placement as the stack. **Socket**: `top`. 480 tris.

### P.Hull.Barge (unchanged)
`hull_barge(length=60, beam=11, depth=4, style='hopper'|'deck', cargo=0.0)`
- **Origin**: midships at the bottom, bow +X. z to depth (+1.1 coaming for hopper).
- **Sockets**: `deck`, `hold` (hopper only, floor z 0.5), `waterline` (0.7*depth), `bow`, `stern`.
- Instances `P.Bollard`. About 900-1,100 tris.

### P.Hull.Tug
`hull_tug(length=28, beam=10, depth=None, draft=None)`
- `depth` defaults to 0.157*L, `draft` to 0.118*L.
- **Origin**: midships at the keel, bow +X. **Extent**: x ±L/2 (+0.5 fender), y ±B/2 (+0.4), z to depth + 0.06*L + 1.2.
- **Sockets**: `wheelhouse` (0.1*L, 0, about depth+0.05), `deck`, `waterline`, `tow_aft`, `bow_fender`.
- 1,914 tris (was 2,506).

### P.Wheelhouse.Tug
`wheelhouse_tug(length=9.0, width=6.0)`
- **Origin**: deckhouse base centre. z -0.5 .. 9.1. **Socket**: `top`. 510 tris.
- Scale with the hull: length=0.32*L, width=0.6*B (show config 7 x 4.8 suits the 22x8 tug).

## Assembly recipes (as tested)

**Geared bulker, 180x30x16x10 — 8.9k tris**
1. Hull.
2. `superstructure_ship(width=24, wing_span=30, lifeboat='freefall')` on `superstructure`.
3. `funnel_ship()` at the hull's superstructure position plus the house's `funnel` socket.
4. From `bulk_hatch_layout`: `hatch_cover(length, width)` at (x, 0, depth) for each hatch.
5. `crane_deck()` at each crane x, plus `crane_jib_rest`.
6. `mast_ship()` on `mast_fore`.
7. Windlasses (below).

**Windlasses**
- With `w = sock(hull, "windlass")` and `h = sock(hull, "hawse_l")`, build `wl = anchor_windlass(chain=h.x - w.x)`.
- Port: `b.add(wl, at=(w.x, h.y - 1.15, w.z))`.
- Starboard: `b.add(wl, at=(w.x, -(h.y - 1.15), w.z), scale=(1, -1, 1))`.

**Gearless panamax, 229x32.26x20x14**
- Same, with `bulk_hatch_layout(..., style='side_rolling')`, `hatch_cover(style='side_rolling')` and no cranes.

**Coaster, 100x16x8x6, bow='raked' — 4.7k tris**
- `superstructure_ship(width=13, tiers=3, length=9, wing_span=16, casing=4, lifeboat='freefall')`.
- `funnel_ship(height=7, length=4, width=3)`.
- 3 folding hatches.

**Container ship, 300x45x24x13, style='container' — 28.6k tris**
1. `superstructure_ship(width=40, tiers=8, length=12, wing_span=45, casing=0, lifeboat='none')` on `superstructure`.
2. `funnel_ship(height=11, length=8, width=6, casing_h=20)` on `funnel_aft`. Its top is at deck+31, above 6 tiers of boxes.
3. For each bay from `container_bay_layout`:
   - `hatch_cover(12.6, bay.hatch[1], style='pontoon', coaming=1.2)` at (x, 0, depth).
   - `container_stack_bay(rows, tiers, seed=i)` at (x, 0, bay.z).
   - `lashing_bridge(width=rows*2.47, tiers=3)` at (lashing_x, 0, depth) where not None.

**Tug**
- `b.attach(wheelhouse_tug(...), to=hull_instance, socket="wheelhouse")`.

## Caveats
- The bulb is a round-nosed cylinder buried in the forefoot. It still shows as a knob on the blunt bulk bow in iso view.
- On hulls with a forecastle shorter than about 9 m, the anchor pockets sit further forward so a windlass fits; `chain` comes out at about 2-3 m.
- `P.ContainerStack.Bay` has no tier lines inside a single-colour segment. It reads fine at game scale but not close up.

Test renders:
- /private/tmp/claude-501/s/575435718679/scratchpad/mar2/T.Bulker.png
- /private/tmp/claude-501/s/575435718679/scratchpad/mar2/T.BulkerSR.png
- /private/tmp/claude-501/s/575435718679/scratchpad/mar2/T.BulkerDavit.png
- /private/tmp/claude-501/s/575435718679/scratchpad/mar2/T.Coaster.png
- /private/tmp/claude-501/s/575435718679/scratchpad/mar2/T.CShip.png
- /private/tmp/claude-501/s/575435718679/scratchpad/mar2/T.Tug.png
- /private/tmp/claude-501/s/575435718679/scratchpad/mar2/T.Tug22.png
- The assembly script is /private/tmp/claude-501/s/575435718679/scratchpad/mar2/asm.py.
- Per-part sheets are in /Users/antony/projects/modular-vehicles/out/previews/.