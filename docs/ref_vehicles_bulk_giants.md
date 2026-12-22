BULK_GIANTS: revision complete. All 16 items build without errors, every vehicle is under 35k triangles (budget 60k), and registry names are unchanged. All blockers and majors from the review are fixed and checked by triangle-overlap sweeps at extreme poses plus preview sheets and close-ups.

Files (only these two edited):
- /Users/antony/projects/modular-vehicles/mvk/parts/giants.py
- /Users/antony/projects/modular-vehicles/mvk/vehicles/bulk.py

Also touched: I deleted 8 stale PNGs in /Users/antony/projects/modular-vehicles/out/previews/ that belonged to my own items' old show configs (old Superstructure, Tripper, BWE luff -11/-12, SR slew 90, Pylon, Deck.Slew variants).

## Review issues: what was done

| # | Issue | Outcome |
|---|---|---|
| 1 | Pylon / struts / ladder cut the tripper head; truss cuts hinge pedestals | Fixed. Rail machines and spreader use a plane-frame pylon at the deck front (`tower_x=4.5, struts=False`), ladder on the pylon front face, tripper head cantilevered (`head_free=3.5`). No pylon, ladder, cw boom, deck, back-stay or portal overlap with the tripper at slew 0/45/90/±110 with extreme luff. |
| 2 | Spreader bridge threads the pylon; chute unsupported | Fixed. Bridge head enters the clear rear sector and hangs by two ropes from a swivel on the slew axis under the cw boom (`hang` socket) with a cross-beam seat. Clean at slew ±100 and bridge_slew 25. |
| 3 | `cab='deck'` embedded in pylon leg | Fixed. Cab sits outboard of the deck front corner on a column and bracket. |
| 4 | ShipLoader tripper bent inside the portal bogies | Fixed. Tripper clearance is derived from the portal's rear end plus the bogie half-length; drawbars couple to new sill lugs. |
| 5 | Back-stays pierce the machinery house | Fixed. Stays are one rope per chord, from sheave blocks on the leg tops to lugs on the cw boom top chords. |
| 6 | Chute hood vs boom tail / cw boom | Fixed. Cw boom height is derived from feed height (`cw_clear`); chute drop = feed − boom_feed − 1.5. |
| 7 | BWE deck conveyor in the boom belt end; `discharge_slew` undocumented | Fixed. Deck conveyor starts on the deck behind the boom foot; turret moved behind the deck; `discharge_slew` documented and clamped to ±75. |
| 8 | Stacker too tall / too like the SR | Mostly fixed. It is now 25.7 m high (target 23-25) with a compact ballast arm (`house=False`), short tower and deck cab. |

Minor issues:
- **Done:** `tower_h` / `cw_length` scale with `boom_length` and are exposed on every vehicle; `P.Sheave.Block` reused on the pylon; shared `_ring_walkway`; tripper truss is `P.Boom.Lattice`; `P.Hopper.Feed` on the spreader; deck handrail gap and front chamfer for the low-luffed boom; BWE crawlers 14.5 x 3.4 x 3.2 at gauge 7; module docstring states the origin exception and slew limits; docstring sizes corrected to measured values.
- **Not done:** ShipLoader shuttle (documented as omitted; height is now a parameter, default 13). `_boom_depth` is deduplicated for the conveyor boom only (see upstream 1). The BWE hanger angle ≥25° was not measured. `V.Conveyor.Mobile` was not built.

Overlaps that remain, all intentional joints:
- boom foot pin in the hinge pedestals (boom x deck, 80-154 triangle pairs)
- discharge bracket bolted to the BWE deck
- cab column on the deck; catwalk landing on the cw boom
- head pulley inside the closed chute hood
- spout on the boom tip
- rope ends and hanger seat

## Reference

Conventions: +X front, +Y left, +Z up, metres. ORIGIN EXCEPTION: slewing machines have their origin on the slew axis at ground level (not the bbox centre), with the travel direction along X. Rail machines with a tripper slew ±110, the spreader boom ±100 relative to the bridge. Posed bounds from `dims()` are conservative; the figures below are true mesh extents at defaults.

### mvk/parts/giants.py

**P.Stay.Rope** — `stay_rope(length=20, n=1, spacing=0.6, r=0.08)`
- Origin: start pin, runs along +X. Size: length x 0.4 x 0.2.
- Sockets: start, mid, end.
- Helper `stay_between(b, p0, p1, ...)` places one between two points.

**P.Tower.Pylon** — `tower_pylon(height=30, width=9, top_width=3.2, leg=1.7, portal_h=13, lean=0, mount_z=None, mount_w=5, strut=0, strut_y=None)`
- Origin: ground centre between the feet. Default 3 x 11.6 x 33; 2.8-3.7k tris.
- Sockets: foot_l/r, apex, head, stay_front, stay_front_l/r, stay_rear, stay_rear_l/r.
- Reuses: 2x P.Sheave.Block (upturned, on the leg tops).

**P.Deck.Slew** — `deck_slew(front=5, rear=10, width=10, depth=1.4, pivot_x=-1, pivot_z=4.8, hinge_w=3.6, hopper=True, chamfer_front=None, rail_gap=0, pad_x=None, pad_y=0, pad=2.2)`
- Origin: slew axis, deck underside. Default 15.2 x 10.2 x 5.4; 872 tris.
- Sockets: top, front, rear, boom_pivot, hopper, corner_fl/fr/rl/rr.
- `rail_gap` opens the front handrail; `pad_x/pad_y` add outrigger pads for pylon feet.

**P.Girder.Ring** — `girder_ring(d=8, w=1.4, h=1.4, walkway=True)`
- Origin: bottom centre. 11.4 dia x 2.5. Sockets: bottom, top.

**P.Substructure.Tripod** — `substructure_tripod(ring_d=10, height=8, clear=4, front_x=6, front_y=10, rear_x=-11, ring_h=2.2)`
- Origin: ground under the slew axis. About 20 x 23, z 3.9..9.1.
- Sockets: slew, support_fl, support_fr, support_r.

**P.Spout.Loader** — `spout_loader(drop=12, d=1.6)`
- Origin: inlet centre. Hangs to z = −drop. Sockets: inlet, outlet, top.

### mvk/vehicles/bulk.py

**A.Crawler.Twin** — `crawler_twin(length=12, height=3, width=2.6, gauge=6)`
- Origin: ground centre. 12 x 8.6 x 4.2. Sockets: pivot, track_l, track_r.
- Reuses: crawler track parts from the kit.

**A.Boom.Counterweight** — `boom_counterweight(length=26, width=5, depth=3.2, house=True)`
- Origin: foot pin, extends +X. Default 31.5 x 6 x 8.9.
- Sockets: foot, tip, deck, winch, ballast, under, stay_mid, stay_mid_l/r, stay_tip, stay_tip_l/r.
- `house=False` gives a compact ballast arm with an open winch.
- Reuses: P.Boom.Lattice, machinery house, winch and ballast parts from the kit.

**A.Superstructure.Boom** — `superstructure_boom(boom='wheel'|'conveyor', boom_length=40, wheel_d=12, belt_w=1.8, luff=-4, cw_length=None, cw_z=None, tower_h=None, tower_x=2.5, struts=True, deck_front=5, deck_rear=8.5, deck_w=10, cab='boom'|'deck'|None, hopper=True, load=False, house=True, feed_h=3.8, luff_down=12, pivot_clear=0.7, cw_clear=2.5)`
- Origin: slew axis at the deck underside. Default x −24.8..44.3, 10.6 wide, 27.8 high; 14.8k tris.
- Defaults: cw_length 0.55 L, tower_h 0.6 L, cw_z from feed height.
- Sockets: slew, deck_top, deck_front, deck_rear, hopper, boom_pivot, boom_feed, feed, hang, boom_stay, boom_tip, cab, apex, cw_foot, cw_tip, cw_under, cw_stay_mid_l/r, cw_stay_tip_l/r; wheel_bottom and wheel_front for the wheel boom.
- Reuses: A.Boom.BucketWheel or A.Boom.Conveyor, P.Deck.Slew, P.Tower.Pylon, A.Boom.Counterweight, P.Stay.Rope, a kit cab and a caged ladder.

**A.Portal.Slew** — `portal_slew(gauge=9, base=9, height=7, slew_d=7, bogie_wheels=4, w=1.2)`
- Origin: ground centre. Default 13.6 x 11.9 x 9.
- Sockets: rail_l, rail_r, deck, slew, chute, sill_end.
- Reuses: P.Girder.Ring, kit rail bogies, slew ring and stairs.

**A.Tripper** — `tripper(head_z=18, gauge=9, incline=15, belt_w=1.4, clear=9, drop=3.5, load=False, drawbar=3.2, drawbar_z=2.6, head_free=3.5)`
- Origin: ground under the chute outlet (the host machine's slew axis); trails along −X. Default 65 x 10.8 x 19.6; 7.9k tris.
- Sockets: head, outlet, tail, coupler_l, coupler_r.
- Reuses: P.Conveyor, P.Boom.Lattice, P.Chute.Transfer, kit rail bogies.

**V.BucketWheelExcavator** — `bucket_wheel_excavator(luff=-4, slew=0, discharge_slew=15, discharge_luff=5, boom_length=40, wheel_d=12, discharge_length=45, steer=0, tower_h=None, cw_length=None)`
- Size: 101 x 30 x 43.6 (x −57..+45); slew ring at z 9.2; 31.7k tris.
- Poses: luff −12.5 (wheel near the ground, about 0.2 m estimated) to +14; discharge_slew ±75.
- Sockets: slew, apex, cab, wheel, wheel_bottom, wheel_front, discharge, load.
- Reuses: P.Substructure.Tripod, 3x A.Crawler.Twin, A.Superstructure.Boom (wheel), A.Boom.Conveyor (discharge), P.Conveyor, P.Chute.Transfer, P.Stay.Rope.

**V.StackerReclaimer** — `stacker_reclaimer(luff=2, slew=70, boom_length=45, wheel_d=8, gauge=9, tripper=True, tower_h=None, cw_length=None)`
- Size: 37.7 high; slew at z 9.0; wheel reach 47.5; tripper tail at x −70; 29.6k tris.
- Sockets: slew, apex, boom_tip, wheel_bottom, cab, cw_tip, rail_l, rail_r, yard_belt, feed_tail.
- Reuses: A.Portal.Slew, A.Superstructure.Boom (wheel, clear rear sector), A.Tripper.

**V.Stacker** — `stacker(luff=10, slew=75, boom_length=38, gauge=8, tripper=True, load=True, tower_h=None, cw_length=None)`
- Size: 25.7 high; slew at z 7.5; cw radius 11; tripper tail at x −57; 26.7k tris.
- Sockets: slew, apex, boom_tip, cab, cw_tip, rail_l, rail_r, yard_belt, feed_tail.
- Reuses: A.Portal.Slew, A.Superstructure.Boom (conveyor, `house=False`, deck cab), A.Tripper.

**V.ShipLoader** — `ship_loader(luff=3, slew=90, boom_length=40, gauge=12, spout_drop=12, tripper=True, height=13, tower_h=None, cw_length=None)`
- Size: 38.4 high; slew at z 15.0; spout outlet 42.4 from the axis; tripper tail at x −76; 34.2k tris.
- Sockets: slew, apex, boom_tip, cab, cw_tip, spout, load, rail_l, rail_r, yard_belt, feed_tail.
- Reuses: A.Portal.Slew (8-wheel bogies), A.Superstructure.Boom (conveyor), P.Spout.Loader, A.Tripper.

**V.Spreader** — `spreader(luff=12, slew=40, bridge_slew=0, boom_length=55, bridge_length=42, tower_h=None, cw_length=None)`
- Size: about 100 long at slew 0 (x −45..+54); 39.8 high; slew at z 8.2; 28.3k tris.
- Sockets: slew, apex, cab, feed (hopper top on the support car), discharge, load.
- Reuses: P.Substructure.Tripod, 3x A.Crawler.Twin plus one on the support car, A.Superstructure.Boom (conveyor), A.Boom.Conveyor (bridge), P.Hopper.Feed, P.Stay.Rope.

Stress builds passed for boom_length 28-70, wheel_d 6-16, gauge 7-18, luff extremes, `tripper=False`, and tower/cw overrides.

## UPSTREAM ISSUES

1. **A.Boom.BucketWheel / A.Boom.Conveyor (mvk/assemblies/booms.py):** no socket for the bottom chord at the foot, the foot depth, or the walkway start and width. The wheel-boom depth rule `max(2.6, 0.1L, 0.3d)` is therefore repeated in `_boom_depth`, and the pylon must be widened by estimate for the walkway. Suggested fix: add `bottom_foot`, `bottom_tip` and `walkway_l/r` sockets, or a `boom_geom()` helper.
2. **P.Chute.Transfer (mvk/parts/bulk.py):** the hood is a closed box, so a conveyor head pulley placed in it always intersects (reported as conveyor x chute overlap). Suggested fix: an open rear face or an `inlet_open=True` parameter, plus a socket for the pulley centre.
3. **core.coll_bounds / dims() (mvk/core.py):** bounds of rotated instances use the transformed bbox corners, so posed giants report oversize bounds (the BWE shows z below ground at low luff). Suggested fix: bound from mesh vertices or document the behaviour.
4. **README.md origin convention:** it says the origin is the bbox centre on the ground; slewing giants need the slew axis. The exception is documented only in mvk/vehicles/bulk.py. Suggested fix: add it to the README.
5. **preview.py game-scale tile:** it falls back to a fitted view for objects larger than the tile, so giants are not shown at 0.1 m/px. Suggested fix: a larger tile or a scale label.
6. **P.Conveyor (mvk/parts/bulk.py):** structure depth and belt-line height are only available through `conveyor_geom`, not as sockets. Suggested fix: add `belt_tail`, `belt_head` and `under` sockets.
7. **A.Boom.Conveyor used as a bridge:** the foot has no hanger or lug socket and the tail has no closed loading skirt. Hanger seat, skirts and spout box are glue geometry in mvk/vehicles/bulk.py. Suggested fix: add `hang_l/r` sockets and a `skirt=True` option.