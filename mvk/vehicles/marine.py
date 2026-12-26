"""mvk.vehicles.marine -- complete vessels: bulk carriers, container ships, coaster, river barges, tugs, push tow.

All vessels: ORIGIN at the KEEL (z=0) at midships on the centreline, bow +X.  Each exports a "waterline"
socket: to float a vessel put it at z = water level - sock(v, "waterline").z.

    A.Stack.Column   one column of stacked ISO boxes (instances of P.Container.ISO.Lite / .Tint)
    V.Ship.Bulk         handysize / handymax (geared) / panamax / capesize (gearless) bulk carrier
    V.Ship.Container    feeder / panamax / neopanamax (twin island) container ship
    V.Ship.Coaster      100 m general cargo coaster / mini-bulker
    V.Barge.Hopper      inland dry bulk barge        V.Barge.Deck   deck barge (optionally with containers)
    V.Barge.Tank        inland tank barge
    V.Tug               harbour tug                  V.Tug.Pusher   river push boat
    V.Tow.River         push boat + lashed barges
"""
from mathutils import Vector
from mvk.core import assembly, vehicle, STD, sock, dims, coll_bounds
from mvk.parts.marine import (hull_ship, superstructure_ship, funnel_ship, hatch_cover, crane_jib_rest,
                              mast_ship, bollard, winch_mooring, anchor_windlass, lashing_bridge,
                              container_stack_bay, hull_barge, hull_tug, wheelhouse_tug, ship_layout,
                              ship_deck_half_breadth, bulk_hatch_layout, container_bay_layout, barge_hold)
from mvk.parts.marine_extra import (hull_pusher, deckhouse_boat, winch_towing, deck_tank_trunk, container_iso_tint,
                                    hatch_cover_lite, hold_empty, wheelhouse_pilot, TINTS)
from mvk.parts.special import crane_deck_rigged
from mvk.parts.containers import container_iso_lite
from mvk.parts.bodies import load_heap

TRI_LIMIT = 60000           # giants: <= 60 k (README)
TRI_BUDGET = 56000          # what stacks='auto' aims to stay under
ROW_PITCH = 2.47            # container row pitch used by container_bay_layout()


def _rnd(*keys):
    """Deterministic hash of small integers -> float in [0, 1)."""
    x = 0x9E3779B97F4A7C15
    for k in keys:
        x ^= (int(k) + 0x632BE59BD9B4E019) & 0xFFFFFFFFFFFFFFFF
        x = (x * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        x ^= x >> 29
        x = (x * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
        x ^= x >> 32
    return (x & 0xFFFFFF) / float(1 << 24)


def _tris(coll):
    return int(coll.get("mvk_tris", 0))


# ----------------------------------------------------------------------------------------------
# A.Stack.Column   (was "A.Stack.Container": renamed, that key is now the yard block of mvk.vehicles.port)
# ----------------------------------------------------------------------------------------------
N_STACK_VARIANTS = 10
_STACK_TINTS = ("body", "accent", "glass", "cargo", "metal", "accent", "glass", "cargo", "dark", "body")
assert set(_STACK_TINTS) <= set(TINTS) | {"body"}


@assembly("Stack.Column", show=[{}, dict(tiers=7, seed=3), dict(tiers=2, length=20, seed=5)])
def stack_column(b, tiers=4, length=40, seed=0):
    """One column of `tiers` stacked ISO containers for ship deck loads, barges and yard blocks: instances
    of P.Container.ISO.Lite ('body' tint) and P.Container.ISO.Tint (other tints), colours picked
    deterministically from `seed`, often in runs of two (boxes of one line stowed together).  36 tris / box.
    ORIGIN: centre of the bottom face of the lowest box, long axis X.
    Extent: x +-L/2 (STD CONT_L40 / CONT_L20), y +-STD CONT_W/2, z 0 .. tiers * STD CONT_H.
    Parameters: tiers, length (20 | 40 ft), seed (use seed % N_STACK_VARIANTS to limit the number of
    distinct columns in a big stack).
    Sockets: top (seat of the next box)."""
    z, pick = 0.0, "body"
    for k in range(int(tiers)):
        if k == 0 or _rnd(seed, k, 11) < 0.6:
            pick = _STACK_TINTS[int(_rnd(seed, k, 5) * len(_STACK_TINTS))]
        c = container_iso_lite(length=length) if pick == "body" else container_iso_tint(length=length, tint=pick)
        b.add(c, at=(0, 0, z), name=f"box.{k}")
        z += sock(c, "top").z
    b.socket("top", at=(0, 0, z))


# ----------------------------------------------------------------------------------------------
# shared ship outfit
# ----------------------------------------------------------------------------------------------
def _ship_outfit(b, hull, hi, form, mast_h=12.0, side_xs=(), stern_winches=True):
    """Foremast, anchor windlasses, mooring winches and bollards on a P.Hull.Ship instance at the origin.
    form = dict(length, beam, depth, draft, style, bow) of the hull."""
    b.attach(mast_ship(height=mast_h), to=hi, socket="mast_fore")
    w, h = sock(hull, "windlass"), sock(hull, "hawse_l")
    wl = anchor_windlass(chain=round(h.x - w.x, 2))
    b.add(wl, at=(w.x, h.y - 1.15, w.z), name="windlass.l")
    b.add(wl, at=(w.x, -(h.y - 1.15), w.z), scale=(1, -1, 1), name="windlass.r")
    bol = bollard()
    lay = ship_layout(**form)
    # forecastle bollards just forward of the break
    xb = lay["x_forecastle_break"] + 1.3
    yb = ship_deck_half_breadth(xb, **form) - 1.1
    if yb > h.y + 1.0:
        for sy in (1, -1):
            b.add(bol, at=(xb, sy * yb, lay["z_forecastle"]), name="bollard.fc")
    # stern mooring deck
    st = sock(hull, "stern")
    wm = winch_mooring(drums=1)
    hb = ship_deck_half_breadth(st.x, **form)
    yw = hb - 1.3 - dims(wm).y / 2
    if stern_winches and yw > 2.5:
        for sy in (1, -1):
            b.add(wm, at=(st.x, sy * yw, st.z), name="winch.stern")
    xs = st.x - 2.6
    ys = ship_deck_half_breadth(xs, **form) - 1.2
    if ys > 1.5:
        for sy in (1, -1):
            b.add(bol, at=(xs, sy * ys, st.z), name="bollard.stern")
    # main deck side bollards
    for x in side_xs:
        y = ship_deck_half_breadth(x, **form) - 1.0
        for sy in (1, -1):
            b.add(bol, at=(x, sy * y, st.z), name="bollard.side")


def _smoke(b, at, rate=1.0, n=1):
    name = "smoke" + (str(n) if n > 1 else "")
    b.rig(b.empty(name, at=at), name=name, rate=rate)


def _flag(b, at, h=3.0):
    """Ensign staff at the stern, raked aft."""
    x, y, z = at
    top = (x - 0.25 * h, y, z + h)
    m = b.buf()
    m.tube((x, y, z), top, 0.03 + 0.015 * h, mat="white", segs=6)
    b.commit("ensign_staff", m)
    b.rig(b.empty("flag", at=top), name="flag")


def _radar(b, at, k=1.0):
    """Turning radar scanner on a pedestal."""
    m, s = b.buf(), b.buf()
    m.lathe([(0.32 * k, 0), (0.2 * k, 0.25 * k), (0.2 * k, 1.1 * k), (0.34 * k, 1.15 * k), (0.34 * k, 1.45 * k)], axis='Z', at=at,
            mat="white", segs=8)
    s.box((0.3 * k, 3.4 * k, 0.36 * k), at=(0, 0, 0.2 * k), mat="white")
    s.box((0.32 * k, 3.0 * k, 0.1 * k), at=(0.01, 0, 0.2 * k), mat="red")
    b.commit("radar", m)
    b.commit("scanner", s, parent=b.joint("fan", "yaw", at=(at[0], at[1], at[2] + 1.45 * k), rate=120))


def _ship_sockets(b, hull, form, waterline_z):
    D, B = form["depth"], form["beam"]
    b.socket("waterline", at=(0, 0, waterline_z))
    b.socket("deck", at=(0, 0, D))
    b.socket("bow", at=tuple(sock(hull, "bow")))
    b.socket("stern", at=tuple(sock(hull, "stern")))
    b.socket("side_l", at=(0, B / 2, D))
    b.socket("side_r", at=(0, -B / 2, D))


# ----------------------------------------------------------------------------------------------
# V.Ship.Bulk / V.Ship.Coaster
# ----------------------------------------------------------------------------------------------
BULK_SIZES = dict(
    handysize=dict(L=170, B=27, D=14.0, T=9.5, hatches=5, geared=True, covers='folding',
                   house=dict(width=21, tiers=4, length=12, casing=6.0), funnel=dict(height=9, length=5.5, width=4)),
    handymax=dict(L=180, B=30, D=16.0, T=11.0, hatches=5, geared=True, covers='folding',
                  house=dict(width=24, tiers=5, length=14, casing=7.0), funnel=dict(height=10, length=6, width=4.5)),
    panamax=dict(L=229, B=32.26, D=20.0, T=14.0, hatches=7, geared=False, covers='side_rolling',
                 house=dict(width=26, tiers=5, length=14, casing=7.0), funnel=dict(height=10, length=6, width=4.5)),
    capesize=dict(L=290, B=45, D=24.5, T=18.0, hatches=9, geared=False, covers='side_rolling',
                  house=dict(width=32, tiers=6, length=16, casing=8.0), funnel=dict(height=12, length=8, width=6)),
)
STOW_SLEW = 8.0             # deg: stowed jibs lie this far off the centreline, alternately to port / starboard
COAMING_T = 0.3             # wall thickness of P.HatchCover coamings
SPLIT_GAP = 1.4             # cross-deck strip between the cover sets of one long hold (coaster)


def _open_order(n):
    """Which hatches are shown open first: 2nd, 4th, ... then the odd ones."""
    return [i for i in range(n) if i % 2 == 1] + [i for i in range(n) if i % 2 == 0]


def _bulk_ship(b, L, B, D, T, bow, hatches, geared, covers, house, funnel, lifeboat, open_hatches, cargo, laden,
               mast_h=12.0, crane_h=12.0, split=1):
    form = dict(length=L, beam=B, depth=D, draft=T, style='bulk', bow=bow)
    hull = hull_ship(**form)
    lay = ship_layout(**form)
    hi = b.add(hull, name="hull")
    ss = superstructure_ship(wing_span=B, lifeboat=lifeboat, **house)
    si = b.attach(ss, to=hi, socket="superstructure")
    fn = funnel_ship(**funnel)
    fi = b.attach(fn, to=si, socket="funnel")
    _smoke(b, fi.matrix_basis @ sock(fn, "top") + Vector((0, 0, 1.0)), 1.2)
    top, st = si.matrix_basis @ sock(ss, "bridge_top"), sock(hull, "stern")
    _radar(b, (top.x + 0.2 * house["length"], 0, top.z), 1.0 if L > 130 else 0.75)
    _flag(b, (-L / 2 + 0.8, 0, st.z), 4.0 if L > 130 else 3.0)
    hs, cranes = bulk_hatch_layout(L, B, D, T, bow, hatches=hatches, style=covers)
    n = len(hs)
    opened = set(_open_order(n)[:max(0, min(int(open_hatches), n))])
    coam = 1.5 if L >= 130 else 1.2
    ns = max(1, int(split))
    for i, (x, hl, hw) in enumerate(hs):
        op = 1.0 if i in opened else 0.0
        sl = round((hl - (ns - 1) * (2 * COAMING_T + SPLIT_GAP)) / ns, 2)      # length of one cover set
        kw = dict(max_half_breadth=round(B / 2 - 1.0, 2)) if covers == 'side_rolling' else {}
        hc = hatch_cover(length=sl, width=hw, style=covers, coaming=coam, open=op, **kw)
        hold = sock(hc, "hold")
        for k in range(ns):
            xs = x + (k - (ns - 1) / 2) * (sl + 2 * COAMING_T + SPLIT_GAP)
            tag = f"{i + 1}" + (f".{k + 1}" if ns > 1 else "")
            b.add(hc, at=(xs, 0, D), name=f"hatch.{tag}")
            if op and cargo:
                b.add(load_heap(length=round(sl - 0.1, 2), width=round(hw - 0.1, 2), height=round(coam - 0.6, 2),
                                skirt=0.3, seed=i * ns + k), at=(xs + hold.x, 0, D + hold.z + 0.42), name=f"cargo.{tag}")
            elif op:
                b.add(hold_empty(length=sl, width=hw, coaming=coam), at=(xs + hold.x, 0, D + hold.z),
                      name=f"hold.{tag}")
        b.socket(f"hold_{i + 1}", at=(x, 0, D))
    if geared:
        pitch = hs[1][0] - hs[0][0] if n > 1 else hs[0][1] + 7.0
        reach = round(pitch + 1.0, 1)                       # a stowed jib reaches past the next pedestal
        for k, x in enumerate(cranes):
            tag = str(k + 1) if k else ""
            if k in opened or (k + 1) in opened:            # a crane next to an open hatch is working it
                to_fwd = (k + 1) in opened
                c = crane_deck_rigged(reach=reach, height=crane_h, luff=48.0, slew=20.0 if to_fwd else -160.0, tag=tag)
                b.add(c, at=(x, 0, D), name=f"crane.{k + 1}")
                continue
            # stowed: jib level, slewed a little off the centreline so that it passes BESIDE the next crane
            # and its rest post stands on the cross-deck strip next to that crane (not on a hatch cover)
            sl = STOW_SLEW * (1 if k % 2 == 0 else -1)
            c = crane_deck_rigged(reach=reach, height=crane_h, slew=sl, tag=tag)
            b.add(c, at=(x, 0, D), name=f"crane.{k + 1}")
            r = sock(c, "jib_rest")
            zb = lay["z_forecastle"] if x + r.x > lay["x_forecastle_break"] - 0.7 else D
            b.add(crane_jib_rest(height=round(D + r.z - zb, 2)), at=(x + r.x, r.y, zb), rot=(0, 0, sl),
                  name=f"jibrest.{k + 1}")
    _ship_outfit(b, hull, hi, form, mast_h=mast_h, side_xs=cranes)
    _ship_sockets(b, hull, form, T if laden else round(0.55 * T, 2))
    b.socket("bridge_top", at=tuple(sock(hull, "superstructure") + sock(ss, "bridge_top")))
    return hull


@vehicle("Ship.Bulk", show=[{}, dict(open_hatches=2), dict(size='capesize', open_hatches=3)], tags=("marine",))
def ship_bulk(b, size='handymax', open_hatches=0, cargo=True, laden=True, lifeboat='freefall'):
    """Bulk carrier (export port: ore / coal / grain).  P.Hull.Ship(style='bulk') + aft P.Superstructure.Ship
    + P.Funnel.Ship + a row of P.HatchCover; the geared sizes carry P.Crane.Deck.Rigged pedestal cranes between
    the hatches, plus foremast, anchor windlasses, mooring winches and bollards.
      size        LOA x beam x depth, draft   hatches            gear
      handysize   170 x 27    x 14,   9.5     5 folding          4 cranes
      handymax    180 x 30    x 16,  11.0     5 folding          4 cranes      (default; Supramax-like)
      panamax     229 x 32.26 x 20,  14.0     7 side-rolling     gearless
      capesize    290 x 45    x 24.5, 18.0    9 side-rolling     gearless
    Stowed cranes point forward with the jib level, slewed STOW_SLEW (8 deg) alternately to port and
    starboard, so each jib passes beside the next crane and lies in a P.Crane.JibRest post standing on the
    cross-deck strip next to that crane (the foremost one just ahead of hatch 1 / on the forecastle).
    RIG: smoke, flag, fan (radar); geared ships slew / boom / hoist / tip, slew2 / boom2 ... counted from the stern.
    ORIGIN: keel (z=0) at midships on the centreline, bow +X.
    Extent: x +-LOA/2, y +-beam/2, z 0 .. ~depth + 21..29 (radar mast).
    Parameters: size; open_hatches (how many hatch covers are shown open: 2nd, 4th, ... first; on a geared
    ship the cranes next to an open hatch are luffed up over it); cargo (True = P.Load.Heap visible in the
    open holds, False = open holds empty: P.Hold.Empty); laden (only moves the "waterline" socket: full
    draft, or ballast draft 0.55 x); lifeboat ('freefall' | 'davit' | 'none', passed to the superstructure).
    Sockets: waterline, deck (midships, deck level), bow (stem head), stern (aft mooring deck), side_l /
    side_r (ship's side at deck level amidships: berth against a quay), bridge_top, hold_1..hold_N (hatch
    centres at deck level, aft -> fwd: targets for ship loaders / grabs)."""
    if size not in BULK_SIZES:
        raise ValueError(f"size must be one of {list(BULK_SIZES)}")
    s = BULK_SIZES[size]
    _bulk_ship(b, s["L"], s["B"], s["D"], s["T"], 'bulbous', s["hatches"], s["geared"], s["covers"], s["house"],
               s["funnel"], lifeboat, open_hatches, cargo, laden, crane_h=12.0)


@vehicle("Ship.Coaster", show=[{}, dict(open_hatches=1)], tags=("marine",))
def ship_coaster(b, length=100.0, open_hatches=0, cargo=True, laden=True):
    """Coaster / short-sea general cargo ship and mini-bulker (3 000-6 000 dwt, 90-110 m): low box-holded
    hull with raked bow (P.Hull.Ship), two long holds each closed by two folding cover sets end to end
    (4 x P.HatchCover, panels ~4 m), three-tier house, funnel and free-fall lifeboat right aft, foremast,
    windlasses, mooring fittings.  Gearless.
    ORIGIN: keel (z=0) at midships on the centreline, bow +X.
    Extent (default): 100 x 16 m, depth 8, draft 6; z 0 .. ~27.  beam / depth / draft scale with length.
    Parameters: length (90-110), open_hatches (0-2 holds shown open, both cover sets folded), cargo (True =
    heaps visible in the open holds, False = empty holds), laden (only moves the "waterline" socket: full
    or 0.55 x draft).
    Sockets: waterline, deck, bow, stern, side_l / side_r, bridge_top, hold_1, hold_2 (hold centres at deck
    level, aft -> fwd)."""
    L = float(length)
    k = L / 100.0
    B, D, T = round(16.0 * k, 1), round(8.0 * k, 1), round(6.0 * k, 1)
    _bulk_ship(b, L, B, D, T, 'raked', 2, False, 'folding',
               dict(width=round(B - 3.0, 1), tiers=3, length=9, casing=4.0), dict(height=7, length=4, width=3),
               'freefall', open_hatches, cargo, laden, mast_h=9.0, split=2)


# ----------------------------------------------------------------------------------------------
# V.Ship.Container
# ----------------------------------------------------------------------------------------------
# edge = clear deck between the outermost row and the ship's side (container_bay_layout): chosen to give
# the real number of rows across (feeder 9, panamax 13, neopanamax 20)
CONTAINER_SIZES = dict(
    feeder=dict(L=140, B=23.0, D=11.5, T=8.0, tiers=4, twin=False, edge=0.3,
                house=dict(tiers=5, length=10), funnel=dict(height=7, length=5, width=4, casing_h=9)),
    panamax=dict(L=294, B=32.2, D=21.5, T=12.5, tiers=6, twin=False, edge=0.05,
                 house=dict(tiers=7, length=12), funnel=dict(height=10, length=7, width=5, casing_h=16)),
    neopanamax=dict(L=366, B=51.0, D=30.0, T=15.5, tiers=8, twin=True, edge=0.6,
                    house=dict(tiers=10, length=12), funnel=dict(height=11, length=8, width=6, casing_h=22)),
)
OUTFIT_TRIS = 1600          # allowance for mast, windlasses, winches, bollards when estimating a ship


def _column_heights(bay_i, rows, tiers, fill, seed):
    """Deterministic stack heights (tiers per row) of one bay for a deck load of `fill` (0..1).
    fill = 1: every row at the full `tiers`.  Below that a bay is at round(tiers * (fill + 0.1)), now and
    then one tier short as a whole, and with probability ~2.5 * (1 - fill) one group of 2-4 adjacent rows
    is a tier low (rarely a second group); the spread inside a bay is never more than 2 tiers.  Lightly
    loaded decks (fill < 0.3) also get empty bays."""
    f = max(0.0, min(1.0, float(fill)))
    rows, tiers = int(rows), int(tiers)
    if f <= 0.0 or tiers <= 0:
        return [0] * rows
    if f >= 1.0:
        return [tiers] * rows
    p = 1.0 - f
    if _rnd(seed, bay_i, 907) < 0.6 - 2.0 * f:
        return [0] * rows
    base = max(1, min(tiers, int(round(tiers * (f + 0.1)))))
    if base > 1 and _rnd(seed, bay_i, 901) < min(0.5, 2.0 * p):
        base -= 1
    hs = [base] * rows
    if base > 1 and rows >= 3:
        for g in range(2):
            if _rnd(seed, bay_i, g, 17) < min(0.85, (2.5 if g == 0 else 1.2) * p):
                n = min(rows - 1, 2 + int(_rnd(seed, bay_i, g, 19) * 3))
                j0 = int(_rnd(seed, bay_i, g, 23) * (rows - n + 1))
                for j in range(j0, j0 + n):
                    hs[j] -= 1
    return [max(1, h) for h in hs]


def _runs(hs):
    """[(first row, number of rows, height)] for each run of neighbouring rows of equal height."""
    out, j = [], 0
    while j < len(hs):
        k = j
        while k < len(hs) and hs[k] == hs[j]:
            k += 1
        out.append((j, k - j, hs[j]))
        j = k
    return out


def _stack_cost(cols, mode):
    """Upper bound of the triangles of the deck stacks (36 per box, <= 36 per row of a block)."""
    n = 0
    for hs in cols:
        if mode == 'lite':
            n += 36 * sum(hs)
        elif mode == 'hybrid':
            n += 36 * sum(1 for h in hs if h > 0) + 36 * sum(1 for h in hs if h > 1)
        else:
            n += 36 * sum(1 for h in hs if h > 0)
    return n


@vehicle("Ship.Container", show=[{}, dict(size='feeder', fill=0.7, seed=2), dict(size='neopanamax')],
         tags=("marine",))
def ship_container(b, size='panamax', fill=0.9, seed=0, stacks='auto', laden=True):
    """Container ship with a deck load of 40 ft boxes.  P.Hull.Ship(style='container') + tall narrow
    P.Superstructure.Ship + cased P.Funnel.Ship, a pontoon hatch under every bay (P.HatchCover where the
    bay is empty, the 24-tri P.HatchCover.Lite where it is buried under boxes), P.Lashing.Bridge between
    the bays (not on the feeder), foremast, windlasses, mooring fittings, and the stacks on the bays from
    container_bay_layout().
      size         LOA x beam x depth, draft   rows  tiers  layout
      feeder       140 x 23   x 11.5,  8.0      9     4     house + funnel right aft
      panamax      294 x 32.2 x 21.5, 12.5     13     6     house three-quarters aft, 3 bays behind it (default)
      neopanamax   366 x 51   x 30,   15.5     20     8     twin island: house forward of midships, funnel aft
    Stack profile: full height amidships, stepping down 1 / 2 / 3 tiers over the three bays nearest the bow
    (bridge sight line) and by 2 where the hull narrows aft.
    ORIGIN: keel (z=0) at midships on the centreline, bow +X.
    Extent: x +-LOA/2, y +-beam/2, z 0 .. ~depth + 30..40 (house, mast).
    Parameters:
      fill   0..1 deck load.  1 = every row of every bay at the bay's full tier count (flat tops, only the
             bow step-down); 0.9 (default) = bays full, about one in five a tier short as a whole and one
             in four with a group of 2-4 adjacent rows one tier low; lower values lower the bays
             (~tiers * (fill + 0.1)) and make them more uneven (spread within a bay <= 2 tiers); 0 = empty
             deck (bare hatch covers).
      seed   varies which bays / rows are low and the box colours.
      stacks how the boxes are built:
             'lite'   every box an instance (A.Stack.Column columns of P.Container.ISO.Lite / .Tint,
                      36 tris per box);
             'hybrid' the TOP tier of every row is a real box instance, everything below is one
                      P.ContainerStack.Bay block per run of equal-height rows (<= 36 tris per row);
             'block'  P.ContainerStack.Bay blocks only (same heights, no box instances);
             'auto'   (default) the most detailed of the three that keeps the ship under ~56 k tris:
                      feeder and panamax -> 'lite', neopanamax -> 'hybrid'.
             An explicit mode that would exceed the 60 k giant budget raises ValueError (neopanamax
             'lite').  The mode actually used is stored on the collection as c["mvk_stack_mode"].
      laden  only moves the "waterline" socket: full draft or 0.7 x.
    Sockets: waterline, deck, bow, stern, side_l / side_r, bridge_top, load (top of the hatch covers
    amidships = seat of the first tier), bay_first / bay_last (centres of the aftmost / foremost bay at
    first-tier level: range for a quay crane)."""
    if size not in CONTAINER_SIZES:
        raise ValueError(f"size must be one of {list(CONTAINER_SIZES)}")
    if stacks not in ('auto', 'lite', 'hybrid', 'block'):
        raise ValueError("stacks must be 'auto', 'lite', 'hybrid' or 'block'")
    s = CONTAINER_SIZES[size]
    L, B, D, T, tiers = s["L"], s["B"], s["D"], s["T"], s["tiers"]
    form = dict(length=L, beam=B, depth=D, draft=T, style='container', bow='bulbous')
    hull = hull_ship(**form)
    bays = container_bay_layout(L, B, D, T, 'bulbous', tiers=tiers, edge=s["edge"])
    ss = superstructure_ship(width=round(B - 5.0, 1), wing_span=B, casing=0, lifeboat='none', **s["house"])
    fn = funnel_ship(**s["funnel"])
    xs = sock(hull, "superstructure")
    x_house = xs.x
    if s["twin"]:
        # house takes the place of one bay ~1/3 of the length from the bow; the aft slot keeps the funnel
        # and gets an extra bay where the house would have stood
        fwd = [k for k, bay in enumerate(bays) if bay["x"] > xs.x]
        kh = min(fwd, key=lambda k: abs(bays[k]["x"] - 0.17 * L))
        x_house = bays[kh]["x"]
        if kh > 0:
            bays[kh - 1]["lashing_x"] = None
        extra = dict(bays[fwd[0]])
        extra["x"] = xs.x + 1.5
        extra["lashing_x"] = None
        extra["tiers"] = tiers
        for k in fwd:                                   # the bays between the islands may be full height
            if bays[k]["x"] < x_house and bays[k]["rows"] >= 0.75 * B / ROW_PITCH:
                bays[k]["tiers"] = max(bays[k]["tiers"], tiers)
        bays = bays[:fwd[0]] + [extra] + [bays[k] for k in fwd if k != kh]
    # ---- plan the deck: hatches, lashing bridges, stack heights (nothing is added to the item yet) ----
    lash_t = 3 if tiers >= 6 else 0
    cols, deck = [], []
    for i, bay in enumerate(bays):
        hs = _column_heights(i, bay["rows"], bay["tiers"], fill, seed)
        cols.append(hs)
        hl, hw, hc = bay["hatch"]
        hw = round(min(hw, B - 1.0), 2)                     # the cover (hatch + 0.8) stays inside the ship's side
        cover = (hatch_cover_lite(length=hl, width=hw, coaming=hc) if any(hs) else
                 hatch_cover(length=hl, width=hw, style='pontoon', coaming=hc))
        deck.append((cover, (bay["x"], 0, D), f"hatch.{i + 1}"))
        if lash_t and bay["lashing_x"] is not None:
            lb = lashing_bridge(width=round(bay["rows"] * ROW_PITCH, 2), tiers=min(lash_t, max(1, bay["tiers"] - 2)))
            deck.append((lb, (bay["lashing_x"], 0, D), f"lashing.{i + 1}"))
    fixed = _tris(hull) + _tris(ss) + _tris(fn) + sum(_tris(c) for c, _, _ in deck) + OUTFIT_TRIS
    mode = stacks
    if mode == 'auto':
        mode = next((m_ for m_ in ('lite', 'hybrid') if fixed + _stack_cost(cols, m_) <= TRI_BUDGET), 'block')
    elif fixed + _stack_cost(cols, mode) > TRI_LIMIT:
        raise ValueError(f"V.Ship.Container(size='{size}', stacks='{mode}') would need ~"
                         f"{fixed + _stack_cost(cols, mode)} tris (limit {TRI_LIMIT}); use stacks='auto'")
    # ---- build ----
    hi = b.add(hull, name="hull")
    if s["twin"]:
        b.add(ss, at=(x_house, 0, D), name="house")
    else:
        b.attach(ss, to=hi, socket="superstructure")
    fi = b.attach(fn, to=hi, socket="funnel_aft")
    _smoke(b, fi.matrix_basis @ sock(fn, "top") + Vector((0, 0, 1.0)), 1.6)
    _radar(b, (x_house + sock(ss, "bridge_top").x + 0.2 * s["house"]["length"], 0, D + sock(ss, "bridge_top").z))
    _flag(b, (-L / 2 + 0.8, 0, sock(hull, "stern").z), 4.0)
    for c, at, nm in deck:
        b.add(c, at=at, name=nm)
    _ship_outfit(b, hull, hi, form, mast_h=10.0)
    Hc = STD["CONT_H"]
    for i, (bay, hs) in enumerate(zip(bays, cols)):
        ys = bay["ys"]
        for j0, n, h in _runs(hs):
            under = h if mode == 'block' else h - 1 if mode == 'hybrid' else 0     # tiers built as a block
            if under > 0:
                b.add(container_stack_bay(rows=n, tiers=under, seed=seed * 131 + i * 17 + j0, ragged=False),
                      at=(bay["x"], (ys[j0] + ys[j0 + n - 1]) / 2, bay["z"]), name=f"bay.{i + 1}.block.{j0 + 1}")
            if h > under:
                for j in range(j0, j0 + n):
                    v = int(_rnd(seed, i, j, 3) * N_STACK_VARIANTS)
                    b.add(stack_column(tiers=h - under, length=40, seed=v),
                          at=(bay["x"], ys[j], bay["z"] + under * Hc), name=f"bay.{i + 1}.row.{j + 1}")
    b.coll["mvk_stack_mode"] = mode
    _ship_sockets(b, hull, form, T if laden else round(0.7 * T, 2))
    b.socket("bridge_top", at=(x_house + sock(ss, "bridge_top").x, 0, D + sock(ss, "bridge_top").z))
    b.socket("load", at=(0, 0, bays[0]["z"]))
    b.socket("bay_first", at=(bays[0]["x"], 0, bays[0]["z"]))
    b.socket("bay_last", at=(bays[-1]["x"], 0, bays[-1]["z"]))


# ----------------------------------------------------------------------------------------------
# barges
# ----------------------------------------------------------------------------------------------
BARGE_END_CLEAR = 4.0       # deck kept clear at each end of a deck barge (bollards, coupling gear)
BARGE_LIGHT_DRAFT = 0.6


def _barge_sockets(b, hull, waterline_z):
    for nm in ("deck", "bow", "stern"):
        b.socket(nm, at=tuple(sock(hull, nm)))
    b.socket("waterline", at=(0, 0, waterline_z))


def _barge_marks(b, L, B, D, deck=False):
    """Sheer line and draught marks on the sides, chevrons on the bow headlog; deck: timber mat with a hazard border."""
    m, hd = b.buf(), min(0.9, 0.3 * D)
    for sy in (1, -1):
        m.box((L - 0.5, 0.03, 0.26), at=(0, sy * (B / 2 + 0.005), D - 0.74), origin='b', mat="trim")
        for x in (0.28 * L, -0.38 * L):
            for k in range(5):
                m.box((0.30 if k % 2 else 0.55, 0.03, 0.12), at=(x, sy * (B / 2 + 0.005), D - 1.2 - 0.4 * k), origin='b', mat="trim")
        for k in range(4):
            y = 0.6 + 1.2 * k
            if y + 0.95 < B / 2:
                m.extrude([(sy * u, v) for u, v in ((y, D - hd + 0.06), (y + 0.45, D - hd + 0.06), (y + 0.95, D - 0.06), (y + 0.5, D - 0.06))],
                          0.03, plane='YZ', at=(L / 2 + 0.11, 0, 0), mat="trim")
    if deck:
        hx, hy, n = L / 2 - 5.2, B / 2 - 1.3, 14
        for i in range(n):
            m.box((2 * hx / n - 0.08, 2 * hy, 0.06), at=(-hx + 2 * hx * (i + 0.5) / n, 0, D + 0.03), origin='b', mat="timber")
        for s in (1, -1):
            m.box((2 * hx, 0.18, 0.07), at=(0, s * (hy + 0.12), D + 0.03), origin='b', mat="accent")
            m.box((0.18, 2 * hy + 0.42, 0.07), at=(s * (hx + 0.09), 0, D + 0.03), origin='b', mat="accent")
    b.commit("marks", m)


@vehicle("Barge.Hopper", show=[{}, dict(load=False), dict(length=76.5, beam=11.4, fill=0.6, seed=4)],
         tags=("marine",))
def barge_hopper(b, length=60.0, beam=11.0, depth=4.0, load=True, fill=0.8, seed=0):
    """Inland dry bulk barge (open hopper barge: coal, ore, aggregates, grain; US jumbo hopper 59.4 x 10.7,
    Europa II push barge 76.5 x 11.4): P.Hull.Barge(style='hopper') with a P.Load.Heap in the hold.
    ORIGIN: bottom (z=0) at midships on the centreline, bow (long rake) +X.
    Extent: x +-length/2, y +-beam/2, z 0 .. depth + 1.1 (coaming); a full load heaps ~0.3 m above it.
    Parameters: length, beam, depth, load (True = loaded), fill (0..1 level of the load in the hold),
    seed (shape of the heap).
    Sockets: waterline (0.7*depth loaded, 0.6 m light), deck, bow / stern (deck level at the headlogs:
    coupling points), load (centre of the hold floor)."""
    hull = hull_barge(length=length, beam=beam, depth=depth, style='hopper')
    b.add(hull, name="hull")
    xc, hl, hw, hd, zf = barge_hold(length, beam, depth)
    if load and fill > 0:
        f = max(0.05, min(1.0, float(fill)))
        hh = round(min(0.3 * hw, 0.6 * hd, 0.25 + 0.55 * f * hd), 2)
        skirt = round(max(0.05, f * hd - 0.6 * hh), 2)
        b.add(load_heap(length=round(hl - 0.06, 2), width=round(hw - 0.06, 2), height=hh, skirt=skirt, seed=seed),
              at=(xc, 0, zf + skirt), name="cargo")
    _barge_sockets(b, hull, sock(hull, "waterline").z * (0.3 + 0.7 * min(1.0, fill)) if load and fill > 0
                   else BARGE_LIGHT_DRAFT)
    _barge_marks(b, length, beam, depth)
    b.socket("load", at=tuple(sock(hull, "hold")))


@vehicle("Barge.Deck", show=[{}, dict(load='none'), dict(length=76.5, beam=11.4, tiers=3, seed=2)], tags=("marine",))
def barge_deck(b, length=60.0, beam=11.0, depth=4.0, load='containers', tiers=2, fill=0.85, seed=0):
    """Flat deck barge (P.Hull.Barge(style='deck')), by default an inland container barge: bays of 40 ft
    boxes (A.Stack.Column columns) covering the deck from end bollards to end bollards, with narrow
    side walkways; deterministic, mostly level stack heights.
      length x beam    bays x rows   FEU per tier
      60   x 11.0      4 x 3         12          (default)
      76.5 x 11.4      5 x 4         20          (Europa II size, four abreast)
      90   x 16        6 x 5         30
    ORIGIN: bottom (z=0) at midships on the centreline, bow +X.
    Extent: x +-length/2, y +-beam/2, z 0 .. depth (+ 0.05 + tiers * 2.59 with containers).
    Parameters: length, beam, depth, load ('containers' | 'none'), tiers (max stack height), fill (0..1,
    as V.Ship.Container: 1 = every stack at `tiers`), seed.
    Sockets: waterline (0.7*depth loaded, 0.6 m light), deck, bow / stern (coupling points), load (deck
    centre = centre of the cargo area, seat of the first tier)."""
    if load not in ('containers', 'none'):
        raise ValueError("load must be 'containers' or 'none'")
    L, B = float(length), float(beam)
    hull = hull_barge(length=L, beam=B, depth=depth, style='deck')
    b.add(hull, name="hull")
    dk = sock(hull, "deck")
    z0 = dk.z + 0.05
    n_box = 0
    if load == 'containers':
        Lc, gap = STD["CONT_L40"], 0.5
        rows = max(1, int((B - 1.4) // ROW_PITCH))
        nb = max(1, int((L - 2 * BARGE_END_CLEAR + gap) // (Lc + gap)))
        for i in range(nb):
            x = (i - (nb - 1) / 2) * (Lc + gap)
            hs = _column_heights(i, rows, int(tiers), fill, seed + 50)
            for j, h in enumerate(hs):
                if h > 0:
                    v = int(_rnd(seed, i, j, 3) * N_STACK_VARIANTS)
                    b.add(stack_column(tiers=h, length=40, seed=v), at=(x, (j - (rows - 1) / 2) * ROW_PITCH, z0),
                          name=f"bay.{i + 1}.row.{j + 1}")
                    n_box += h
    _barge_sockets(b, hull, sock(hull, "waterline").z if n_box else BARGE_LIGHT_DRAFT)
    _barge_marks(b, L, B, depth, deck=load == 'none')
    b.socket("load", at=(0, 0, z0 + (0.04 if load == 'none' else 0)))


@vehicle("Barge.Tank", show=[{}], tags=("marine",))
def barge_tank(b, length=60.0, beam=11.0, depth=4.0, laden=True):
    """Inland tank barge (fuel / chemicals): P.Hull.Barge(style='deck') carrying a P.Deck.TankTrunk (raised
    trunk over nearly the whole deck, cargo lines, midships manifold, tank hatches, pump house aft).
    ORIGIN: bottom (z=0) at midships on the centreline, bow +X.
    Extent: x +-length/2, y +-beam/2, z 0 .. depth + ~4.3 (pump house vent).
    Parameters: length, beam, depth, laden (only moves the "waterline" socket: 0.7*depth or 0.6 m).
    Sockets: waterline, deck, bow / stern (coupling points), manifold_l / manifold_r (hose flanges)."""
    L, B = float(length), float(beam)
    hull = hull_barge(length=L, beam=B, depth=depth, style='deck')
    b.add(hull, name="hull")
    dk = sock(hull, "deck")
    tl = round(L - 2 * BARGE_END_CLEAR - 1.0, 1)             # trunk between the end bollards
    tr = deck_tank_trunk(length=tl, width=round(B - 2.6, 1), tanks=max(3, int(round(tl / 7.5))))
    b.add(tr, at=(0, 0, dk.z), name="trunk")
    _barge_marks(b, L, B, depth)
    _barge_sockets(b, hull, sock(hull, "waterline").z if laden else BARGE_LIGHT_DRAFT)
    for nm in ("manifold_l", "manifold_r"):
        p = sock(tr, nm)
        b.socket(nm, at=(p.x, p.y, dk.z + p.z))


# ----------------------------------------------------------------------------------------------
# tugs
# ----------------------------------------------------------------------------------------------
@vehicle("Tug", show=[{}, dict(length=22, beam=8)], tags=("marine",))
def tug(b, length=28.0, beam=10.0):
    """Harbour tug (ASD ship-handling tug, 22-32 m, 50-80 t bollard pull; 28 x 10 = Damen ASD 2810):
    P.Hull.Tug (fendered hull with bitts and fore winch) + P.Wheelhouse.Tug + a P.Winch.Towing on the aft
    deck 0.8 m behind the house, its tow wire led aft over the H-bitt to the towing staple.
    ORIGIN: keel (z=0) at midships on the centreline, bow +X.
    Extent (default): x -14 .. 14.5, y +-5.4, z 0 .. ~13.6 (mast); the house scales with the hull.
    Parameters: length, beam.
    Sockets: waterline (0.85 x hull depth: a tug floats deep, with little freeboard aft), deck, tow_aft
    (towing point on the aft bitt), winch (wire lead of the towing winch), staple (towing staple on the
    aft deck, where the stowed wire ends), bow_fender (push point at the stem), top (wheelhouse roof)."""
    L, B = float(length), float(beam)
    hull = hull_tug(length=L, beam=B)
    hi = b.add(hull, name="hull")
    wh = wheelhouse_tug(length=round(0.3 * L, 1), width=round(0.6 * B, 1))
    b.attach(wh, to=hi, socket="wheelhouse")
    dk, tow, seat = sock(hull, "deck"), sock(hull, "tow_aft"), sock(hull, "wheelhouse")
    house_aft = seat.x + coll_bounds(wh)[0].x
    tw = winch_towing()
    lead, (mn, mx) = sock(tw, "lead"), coll_bounds(tw)
    # the winch (designed for 28 m) is scaled to fit between the house (0.8 m clear) and the bitt (0.7 m)
    k = round(min(1.0, max(0.55, (house_aft - 0.8 - (tow.x + 0.7)) / (mx.x - mn.x))), 2)
    xw = house_aft - 0.8 - mx.x * k
    b.add(tw, at=(xw, 0, dk.z), scale=k, name="towing_winch")
    p_lead = (xw + lead.x * k, lead.y * k, dk.z + lead.z * k)
    # P.Hull.Tug has no socket for its towing staple (the dark block at -0.34 L on the aft deck)
    p_staple = (-0.34 * L, 0.0, dk.z + 0.55)
    m = b.buf()
    m.pipe([p_lead, (tow.x, 0.0, tow.z + 0.1), p_staple], 0.05, mat="dark", segs=5)
    m.cyl(0.22, 0.12, axis='Y', at=(p_staple[0], 0, p_staple[2] + 0.05), segs=8, mat="metal")       # staple eye
    b.commit("tow_wire", m)
    hx, hw, hz = 0.3 * round(0.3 * L, 1), 0.27 * round(0.6 * B, 1), 2.62 + 3.4                 # its twin funnels
    for n, sy in ((1, 1), (2, -1)):
        _smoke(b, (seat.x - hx - 0.4, seat.y + sy * hw, seat.z + hz + 0.6), 0.5, n)
    top = seat + sock(wh, "top")
    _radar(b, (top.x + 0.7, 0, top.z), 0.6)
    _flag(b, (-L / 2 + 0.9, 0, dk.z + 0.9), 2.2)
    b.socket("waterline", at=(0, 0, round(0.85 * dk.z, 2)))
    b.socket("deck", at=tuple(dk))
    b.socket("tow_aft", at=tuple(tow))
    b.socket("staple", at=p_staple)
    b.socket("bow_fender", at=tuple(sock(hull, "bow_fender")))
    b.socket("winch", at=p_lead)
    b.socket("top", at=tuple(seat + sock(wh, "top")))


def _pusher_tiers(length, tiers):
    """Deckhouse tiers a push boat of this length can carry: 1 below 30 m, <= 2 below 45 m, else <= 3."""
    return max(1, min(int(tiers), 1 if length < 30 else 2 if length < 45 else 3))


@vehicle("Tug.Pusher", show=[{}, dict(length=45, beam=14, tiers=2)], tags=("marine",))
def tug_pusher(b, length=32.0, beam=11.0, tiers=1):
    """River push boat / towboat (Rhine pusher ~32 x 11 m; length=45, beam=14, tiers=2 gives a Mississippi
    line-haul towboat): P.Hull.Pusher (box hull with push knees) + `tiers` P.Deckhouse.Boat tiers (the
    upper ones 0.72 x as long, stepped back 1.2 m at the front) + a P.Wheelhouse.Pilot on top at the
    front (raised on a trunk to see over the tow) + twin exhaust stacks (small P.Funnel.Ship) on the main
    deckhouse roof aft, over the engine room, + two coupling winches (P.Winch.Mooring) behind the knees.
    ORIGIN: keel (z=0) at midships on the centreline, bow +X.
    Extent (default): x -16 .. 16.3, y +-5.8, z 0 .. ~13.8 (mast); 45 x 14 two-tier: z 0 .. ~16.
    Parameters: length, beam, tiers (deckhouse tiers under the pilot house; clamped to what the hull can
    carry: 1 below 30 m, at most 2 below 45 m, at most 3 from 45 m).
    Sockets: waterline, deck, push (centreline between the knee faces at deck level: put it against a
    barge's "stern" socket), knee_l / knee_r, winch_l / winch_r (seats of the coupling winches: face
    wires start here), stern, top (pilot house roof)."""
    L, B = float(length), float(beam)
    nt = _pusher_tiers(L, tiers)
    hull = hull_pusher(length=L, beam=B, depth=round(3.0 + 0.03 * (L - 32.0), 2))
    hi = b.add(hull, name="hull")
    seat = sock(hull, "deckhouse")
    ln, wd = round(0.5 * L, 1), round(B - 3.4, 1)
    x, z = seat.x, seat.z
    aft, front, wd1 = x - ln / 2, x + ln / 2, wd
    z_roof1 = z
    for t in range(nt):
        dh = deckhouse_boat(length=ln, width=wd, rail=True)
        b.add(dh, at=(x, 0, z), name=f"deckhouse.{t + 1}")
        z += sock(dh, "top").z
        if t == 0:
            z_roof1 = z
        if t + 1 < nt:
            ln, wd = round(ln * 0.72, 1), round(wd - 1.6, 1)
            front -= 1.2
            x = front - ln / 2
    pl, pw = round(min(4.4, 0.5 * ln), 1), round(min(wd - 1.4, 0.46 * B), 1)
    ph = wheelhouse_pilot(length=pl, width=pw, base=1.6 if nt == 1 else 0.7)
    xp = front - 1.3 - pl / 2
    b.add(ph, at=(xp, 0, z), name="pilothouse")
    # exhaust stacks: on the roof of the main deckhouse aft, tall enough to clear the upper tiers
    fs = funnel_ship(height=round(3.4 + (z - z_roof1), 1), length=1.8, width=1.2, pipes=1)
    for sy, sn in ((1, "l"), (-1, "r")):
        b.add(fs, at=(aft + 2.0, sy * 0.27 * wd1, z_roof1), name="stack." + sn)
        t = sock(fs, "top")
        _smoke(b, (aft + 2.0 + t.x, sy * 0.27 * wd1, z_roof1 + t.z + 0.6), 0.5, 1 if sy > 0 else 2)
    _radar(b, (xp + 1.0, 0, z + sock(ph, "top").z), 0.6)
    _flag(b, (-L / 2 + 0.5, 0, sock(hull, "stern").z), 2.2)
    wm = winch_mooring(drums=1)
    for sn in ("l", "r"):
        b.attach(wm, to=hi, socket="winch_" + sn, name="winch." + sn)
    for nm in ("waterline", "deck", "push", "knee_l", "knee_r", "winch_l", "winch_r", "stern"):
        b.socket(nm, at=tuple(sock(hull, nm)))
    b.socket("top", at=(xp + sock(ph, "top").x, 0, z + sock(ph, "top").z))


# ----------------------------------------------------------------------------------------------
# V.Tow.River
# ----------------------------------------------------------------------------------------------
PUSHERS = dict(rhine=dict(length=32.0, beam=11.0, tiers=1), linehaul=dict(length=45.0, beam=14.0, tiers=2))
# bollards of P.Hull.Barge (it has no sockets for them): (fore, aft) x from midships, y inboard of the side
BARGE_BOLLARD_X = (lambda L: L / 2 - 1.6, lambda L: -L / 2 + 1.4)
BARGE_BOLLARD_IN = 0.9


@vehicle("Tow.River", show=[{}, dict(barges='mixed', long=3, seed=3)], tags=("marine",))
def tow_river(b, long=2, abreast=2, barges='hopper', load=True, barge_length=60.0, barge_beam=11.0, pusher='auto',
              seed=0):
    """River push tow: a V.Tug.Pusher shoving a raft of `long` x `abreast` barges lashed together with
    wires between their bollards (Rhine 2 x 2 convoy ~ 152 x 22 m by default).  With two or more rows the
    rearmost row is turned end for end, so that the long swim rakes are at both ends of the raft and the
    short ends meet inside it.
    ORIGIN: bottom of the deepest hull (z=0) at the centre of the whole consist, bow (lead barges) +X.
    Extent (default): x +-76.5, y +-11.15, z 0 .. ~14.6.
    Parameters: long (barges in line), abreast (barges side by side, 1-3), barges ('hopper' | 'container' |
    'tank' | 'mixed'), load (True: hopper / container barges loaded, tank barges laden - 'mixed' then
    has ~70 % of its barges loaded; False: every barge light), barge_length, barge_beam, pusher ('rhine'
    = 32 x 11 m, 'linehaul' = 45 x 14 m two-tier towboat, 'auto' = linehaul for more than 4 barges), seed.
    All hulls float on one waterline (loaded barges sit deeper than light ones).
    Sockets: waterline, pusher (origin of the push boat), bow (head of the tow, deck level), stern."""
    if barges not in ('hopper', 'container', 'tank', 'mixed'):
        raise ValueError("barges must be 'hopper', 'container', 'tank' or 'mixed'")
    if pusher not in ('auto', 'rhine', 'linehaul'):
        raise ValueError("pusher must be 'auto', 'rhine' or 'linehaul'")
    nl, na = max(1, int(long)), max(1, min(3, int(abreast)))
    Lb, Bb = float(barge_length), float(barge_beam)
    pu = tug_pusher(**PUSHERS[('linehaul' if nl * na > 4 else 'rhine') if pusher == 'auto' else pusher])
    gap_x, gap_y = 0.3, 0.1

    def pick(i, j):
        kind = barges
        ld = bool(load)
        if barges == 'mixed':
            r = _rnd(seed, i, j, 41)
            kind = 'hopper' if r < 0.5 else 'container' if r < 0.8 else 'tank'
            ld = ld and _rnd(seed, i, j, 43) < 0.7
        if kind == 'hopper':
            return barge_hopper(length=Lb, beam=Bb, load=ld, fill=round(0.65 + 0.3 * _rnd(seed, i, j, 7), 1),
                                seed=int(_rnd(seed, i, j, 9) * 6))
        if kind == 'container':
            return barge_deck(length=Lb, beam=Bb, load='containers' if ld else 'none', seed=int(_rnd(seed, i, j, 9) * 4))
        return barge_tank(length=Lb, beam=Bb, laden=ld)
    grid = [[pick(i, j) for j in range(na)] for i in range(nl)]
    raft = nl * Lb + (nl - 1) * gap_x
    push, pst = sock(pu, "push"), sock(pu, "stern")
    total = raft + gap_x + (push.x - pst.x)
    x_stern = -total / 2                                   # stern of the push boat
    x_pu = x_stern - pst.x
    x_raft = x_pu + push.x + gap_x                         # stern of the rear barges
    wls = [sock(c, "waterline").z for row in grid for c in row] + [sock(pu, "waterline").z]
    wl = max(wls)
    zp = wl - sock(pu, "waterline").z
    b.add(pu, at=(x_pu, 0, zp), name="pusher")
    m = b.buf()
    posts = {}                                             # (row, column, 'f'|'a', 'l'|'r') -> bollard top
    for i in range(nl):                                    # i = 0 rear row
        flip = i == 0 and nl >= 2
        sg = -1 if flip else 1
        for j in range(na):
            c = grid[i][j]
            x = x_raft + Lb / 2 + i * (Lb + gap_x)
            y = (j - (na - 1) / 2) * (Bb + gap_y)
            z = wl - sock(c, "waterline").z
            b.add(c, at=(x, y, z), rot=(0, 0, 180 if flip else 0), name=f"barge.{i + 1}.{j + 1}")
            dz = z + sock(c, "deck").z + 0.55
            for bx in (f(Lb) for f in BARGE_BOLLARD_X):
                for by in (Bb / 2 - BARGE_BOLLARD_IN, -(Bb / 2 - BARGE_BOLLARD_IN)):
                    posts[(i, j, "f" if sg * bx > 0 else "a", "l" if sg * by > 0 else "r")] = (x + sg * bx, y + sg * by, dz)
    r = 0.08

    def wire(p0, p1):
        m.tube(p0, p1, r, mat="dark", segs=4)
    for i in range(nl):
        for j in range(na):
            if j + 1 < na:                                 # breast wires between neighbours
                for kx in ("f", "a"):
                    wire(posts[(i, j, kx, "l")], posts[(i, j + 1, kx, "r")])
            if i + 1 < nl:                                 # fore-and-aft and cross wires between rows
                for ky in ("l", "r"):
                    wire(posts[(i, j, "f", ky)], posts[(i + 1, j, "a", ky)])
                wire(posts[(i, j, "f", "l")], posts[(i + 1, j, "a", "r")])
                wire(posts[(i, j, "f", "r")], posts[(i + 1, j, "a", "l")])
    # face wires from the push boat's coupling winches to the stern bollards of the rear barges
    zw = 0.6 * dims(winch_mooring(drums=1)).z
    for sn, j_out, j_in in (("l", na - 1, na // 2), ("r", 0, (na - 1) // 2)):
        w = sock(pu, "winch_" + sn)
        w0 = (x_pu + w.x, w.y, zp + w.z + zw)
        wire(w0, posts[(0, j_out, "a", sn)])
        wire(w0, posts[(0, j_in, "a", sn)])
    b.commit("lashings", m)
    b.socket("waterline", at=(0, 0, wl))
    b.socket("pusher", at=(x_pu, 0, zp))
    b.socket("bow", at=(total / 2, 0, wl + 1.2))
    b.socket("stern", at=(x_stern, 0, zp + pst.z))
