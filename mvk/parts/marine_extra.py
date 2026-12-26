"""mvk.parts.marine_extra -- extra marine parts needed by the complete vessels in mvk.vehicles.marine.

    P.Hull.Pusher          river push boat (towboat) hull with push knees
    P.Deckhouse.Boat       one plain deckhouse tier (push boats, work boats, barge pump houses)
    P.Winch.Towing         tug towing winch (aft deck)
    P.Deck.TankTrunk       trunk deck / cargo piping of an inland tank barge (sits on P.Hull.Barge('deck'))
    P.Container.ISO.Tint   P.Container.ISO.Lite in one of the other clay tints (mixed ship / yard stacks)
    P.HatchCover.Lite      24-tri stand-in for a closed pontoon P.HatchCover hidden under a container bay
    P.Hold.Empty           dark hopper-sided lining that makes an open, empty P.HatchCover read as a deep hold
    P.Wheelhouse.Pilot     bare pilot house (all-round glass, roof, mast) for push boats / work boats

Hull ORIGIN convention as in mvk.parts.marine: midships on the centreline, z = 0 at the keel, bow +X.
"""
from mvk.core import part, STD
from mvk.parts.marine import bollard
from mvk.parts.containers import _env as _cont_env, _corner_sockets as _cont_sockets

TINTS = ("accent", "metal", "cargo", "dark", "glass")


# ----------------------------------------------------------------------------------------------
# P.Hull.Pusher
# ----------------------------------------------------------------------------------------------
def pusher_form(length=32.0, beam=11.0, depth=3.0):
    """Key numbers of P.Hull.Pusher: dict(rake_bow, rake_stern, knee_y, knee_h, x_push)."""
    L, B, D = float(length), float(beam), float(depth)
    return dict(rake_bow=min(0.16 * L, 2.0 * D), rake_stern=min(0.2 * L, 2.4 * D), knee_y=0.27 * B,
                knee_h=1.1 * D, x_push=L / 2 + 0.3)


@part("Hull.Pusher", show=[{}, dict(length=45, beam=14, depth=3.4)], tags=("marine",))
def hull_pusher(b, length=32.0, beam=11.0, depth=3.0, draft=1.8):
    """River push boat / towboat hull (Rhine pusher 25-40 m, Mississippi towboat 40-60 m): shallow box
    hull, square raked bow carrying two tall PUSH KNEES with rubber faces, long rising stern over the
    propellers (two Kort nozzles + rudders), tyre fenders, rub rail, low handrail round the deck and
    four bollards (P.Bollard instances).  No house: see P.Deckhouse.Boat / P.Wheelhouse.Tug.
    ORIGIN: midships on the centreline at the keel (z=0), bow +X.
    Extent: x -length/2 .. length/2 + 0.3 (knee faces), y +-beam/2 (+0.3 fenders), z 0 .. depth + 1.1*depth
    (top of the knees).
    Parameters: length, beam, depth (keel to deck), draft.
    Sockets: deck (midships, deck level), deckhouse (deck, 0.06*length aft of midships: centre of the main
    deckhouse), waterline, push (centreline between the knee faces at deck level: put it against the
    "stern" socket of a barge), stern, winch_l / winch_r (deck behind each knee: coupling winches),
    knee_l / knee_r (knee faces at deck level)."""
    L, B, D, T = float(length), float(beam), float(depth), float(draft)
    F = pusher_form(L, B, D)
    rb, rs = F["rake_bow"], F["rake_stern"]
    m = b.buf()
    # stations: (x, half breadth, bottom z)
    st = [(-L / 2, 0.46 * B, D - 0.9), (-L / 2 + 0.15 * rs, B / 2, D - 1.0), (-L / 2 + rs, B / 2, 0.0),
          (L / 2 - rb, B / 2, 0.0), (L / 2 - 0.1 * rb, B / 2, D - 1.0), (L / 2, 0.47 * B, D - 0.8)]
    zw = min(T, D - 0.4)
    lower = [[(x, -y, zb), (x, y, zb), (x, y, max(zb, zw)), (x, -y, max(zb, zw))] for x, y, zb in st]
    upper = [[(x, -y, max(zb, zw)), (x, y, max(zb, zw)), (x, y, D), (x, -y, D)] for x, y, zb in st]
    m.loft(lower, mat="dark")
    m.loft(upper)
    # deck plate edge / rub rail
    for sy in (1, -1):
        m.box((L - 0.3 * rs - 0.2 * rb, 0.14, 0.3), at=((0.3 * rs - 0.2 * rb) / 2, sy * (B / 2 + 0.04), D - 0.45),
              origin='b', mat="dark")
    # push knees
    ky, kh = F["knee_y"], F["knee_h"]
    xk = L / 2
    prof = [(xk + 0.15, D - 0.9), (xk + 0.15, D + kh), (xk - 0.55, D + kh), (xk - 0.45 * kh - 0.9, D),
            (xk - 0.3, D), (xk - 0.3, D - 0.9)]
    for sy in (1, -1):
        m.extrude(prof, 0.9, plane='XZ', at=(0, sy * ky, 0))
        m.box((0.15, 1.05, kh + 0.9), at=(xk + 0.225, sy * ky, D - 0.9), origin='b', mat="dark")   # rubber face
        m.box((0.7, 0.2, 0.1), at=(xk - 0.25, sy * ky, D + kh), origin='b', mat="metal")
    m.box((0.3, 2 * ky - 0.9, 0.35), at=(xk - 0.35, 0, D + 0.55 * kh), mat="body")                 # knee tie beam
    # head log between / outside the knees
    m.box((0.18, 0.94 * B, 0.8), at=(L / 2 + 0.05, 0, D - 0.8), origin='b', mat="dark")
    # nozzles + rudders
    kt = min(0.5 * T, 0.11 * B)
    for sy in (1, -1):
        y = sy * 0.25 * B
        xn = -L / 2 + 0.5 * rs
        zn = kt * 1.2
        m.lathe([(kt, -0.5 * kt), (1.12 * kt, -0.3 * kt), (1.05 * kt, 0.5 * kt), (0.9 * kt, 0.5 * kt),
                 (0.92 * kt, -0.5 * kt)], axis='X', at=(xn, y, zn), segs=10, mat="metal", caps=False)
        m.cyl(0.22 * kt, 1.4 * kt, axis='X', at=(xn + 0.3 * kt, y, zn), segs=6, mat="metal")
        m.box((0.2, 0.3, max(D - 1.0 - zn, 0.2) * 0.55), at=(xn + 0.2, y, zn + kt), origin='b', mat="dark")
        m.box((0.9 * kt, 0.12, 1.9 * kt), at=(xn - 1.3 * kt, y, zn - 0.95 * kt), origin='b', mat="dark")   # rudder
    b.commit("hull", m)
    f = b.buf()
    n = max(3, int(round((L - rb - rs) / 5.0)))
    for i in range(n):
        x = -L / 2 + rs + (L - rb - rs) * (i + 0.5) / n
        for sy in (1, -1):
            f.lathe([(0.22, -0.13), (0.5, -0.1), (0.5, 0.1), (0.22, 0.13)], axis='Y',
                    at=(x, sy * (B / 2 + 0.17), D - 0.75), segs=6, mat="dark")
    # handrail round the aft deck and along the sides (open at the bow between the knees)
    hx0, hx1, hy = -L / 2 + 0.25, L / 2 - 0.45 * kh - 1.2, B / 2 - 0.15
    f.handrail([(hx1, hy, D), (-L / 2 + 0.15 * rs, hy, D), (hx0, 0.45 * B - 0.15, D), (hx0, -0.45 * B + 0.15, D),
                (-L / 2 + 0.15 * rs, -hy, D), (hx1, -hy, D)], h=1.0, t=0.06, post_every=2.5)
    b.commit("fittings", f)
    bol = bollard()
    for x, nm in ((L / 2 - 0.45 * kh - 2.2, "f"), (-L / 2 + 0.3 * rs + 1.0, "a")):
        for sy, sn in ((1, "l"), (-1, "r")):
            b.add(bol, at=(x, sy * (B / 2 - 0.8), D), name=f"bollard.{nm}{sn}")
    b.socket("deck", at=(0, 0, D))
    b.socket("deckhouse", at=(-0.06 * L, 0, D))
    b.socket("waterline", at=(0, 0, T))
    b.socket("push", at=(F["x_push"], 0, D))
    b.socket("stern", at=(-L / 2, 0, D))
    for sy, sn in ((1, "l"), (-1, "r")):
        b.socket("winch_" + sn, at=(xk - 0.45 * kh - 2.4, sy * ky, D))
        b.socket("knee_" + sn, at=(F["x_push"], sy * ky, D))


# ----------------------------------------------------------------------------------------------
# P.Deckhouse.Boat
# ----------------------------------------------------------------------------------------------
@part("Deckhouse.Boat", show=[{}, dict(length=9, width=6, rail=True), dict(length=3.5, width=3, windows=False)],
      tags=("marine",))
def deckhouse_boat(b, length=16.0, width=7.6, height=2.6, rail=False, windows=True):
    """One tier of a boat's deckhouse: plain steel house with chamfered front corners, overhanging roof /
    deck slab, a strip of windows along the sides and front, doors, optionally a handrail round the roof
    (when the roof is a walk-on deck carrying the next tier).  Stack tiers via the "top" socket.
    ORIGIN: centre of the base, front +X.  Extent: x +-length/2 (+0.2 roof), y +-width/2 (+0.2),
    z -0.3 .. height + 0.12 (+1.0 rail); the walls continue 0.3 m below the origin as a skirt.
    Parameters: length, width, height, rail, windows (False = blind store / pump house).
    Sockets: top (roof centre)."""
    Ld, Wd, H = float(length), float(width), float(height)
    c = min(0.9, 0.18 * Wd)
    plan = [(-Ld / 2, -Wd / 2), (Ld / 2 - c, -Wd / 2), (Ld / 2, -Wd / 2 + c), (Ld / 2, Wd / 2 - c),
            (Ld / 2 - c, Wd / 2), (-Ld / 2, Wd / 2)]
    m = b.buf()
    m.extrude(plan, H + 0.3, plane='XY', center=False, at=(0, 0, -0.3))
    ov = 0.2
    m.extrude([(x + (ov if x > 0 else -ov), y + (ov if y > 0 else -ov)) for x, y in plan], 0.12, plane='XY',
              center=False, at=(0, 0, H))
    zw, hw = H - 1.35, 0.7
    for sy in (1, -1):
        if windows:
            m.box((Ld * 0.62, 0.06, hw), at=(0.06 * Ld, sy * (Wd / 2 + 0.02), zw), origin='b', mat="glass")
        m.box((0.8, 0.06, min(2.0, H - 0.3)), at=(-Ld / 2 + 1.0, sy * (Wd / 2 + 0.02), 0.05), origin='b', mat="dark")
    if windows:
        m.box((0.06, Wd - 2 * c - 0.5, hw), at=(Ld / 2 + 0.02, 0, zw), origin='b', mat="glass")
    if rail:
        x0, x1, y1 = -Ld / 2 - ov + 0.08, Ld / 2 + ov - 0.08, Wd / 2 + ov - 0.08
        z = H + 0.12
        m.handrail([(x0, y1, z), (x1 - c, y1, z), (x1, y1 - c, z), (x1, -y1 + c, z), (x1 - c, -y1, z), (x0, -y1, z),
                    (x0, y1, z)], h=1.0, t=0.06, post_every=2.5)
    b.commit("house", m)
    b.socket("top", at=(0, 0, H + 0.12))


# ----------------------------------------------------------------------------------------------
# P.Winch.Towing
# ----------------------------------------------------------------------------------------------
@part("Winch.Towing", show=[{}], tags=("marine",))
def winch_towing(b):
    """Tug towing winch for the aft deck: big single wire drum between two A-shaped side frames on a bed
    plate, gearbox / motor on the port side, brake band, spooling gear (level wind) on the aft side; the
    tow wire pays out aft (-X).
    ORIGIN: centre of the bed plate at deck level, shaft along Y.  Extent: x -1.6 .. 1.3, y +-1.7,
    z 0 .. 2.3 m.  Scale the instance for other tug sizes (designed for a 28 m tug).
    Sockets: lead (where the wire leaves the spooling gear, aft)."""
    m = b.buf()
    m.box((2.6, 3.4, 0.2), origin='b', mat="dark")
    zc, r = 1.25, 0.95
    m.lathe([(r, -0.85), (r, -0.75), (0.5, -0.75), (0.5, 0.75), (r, 0.75), (r, 0.85)], axis='Y', at=(0, -0.2, zc),
            segs=12, mat="metal")
    m.cyl(0.74, 1.46, axis='Y', at=(0, -0.2, zc), segs=12, mat="dark")                 # wire on the drum
    for y in (-1.2, 0.8):
        m.extrude([(-1.1, 0.2), (1.1, 0.2), (0.35, zc + 0.45), (-0.35, zc + 0.45)], 0.16, plane='XZ', at=(0, y, 0))
    m.box((1.5, 0.75, 1.3), at=(0.1, 1.3, 0.2), origin='b')                            # gearbox
    m.cyl(0.38, 0.9, axis='X', at=(1.0, 1.3, 1.0), segs=8, mat="metal")                # motor
    m.tube((0, -1.3, zc), (0, 1.0, zc), 0.16, segs=6)
    # spooling gear
    for y in (-1.2, 0.8):
        m.box((0.14, 0.14, 1.5), at=(-1.45, y, 0.2), origin='b')
    m.tube((-1.45, -1.2, 1.6), (-1.45, 0.8, 1.6), 0.07, segs=6)
    m.tube((-1.45, -1.2, 1.2), (-1.45, 0.8, 1.2), 0.07, segs=6)
    m.box((0.25, 0.4, 0.6), at=(-1.45, -0.2, 1.1), origin='b', mat="accent")
    b.commit("winch", m)
    b.socket("lead", at=(-1.6, -0.2, 1.4))


# ----------------------------------------------------------------------------------------------
# P.Deck.TankTrunk
# ----------------------------------------------------------------------------------------------
@part("Deck.TankTrunk", show=[{}], tags=("marine",))
def deck_tank_trunk(b, length=44.0, width=8.6, height=0.9, tanks=6):
    """Topside of an inland tank barge / small tanker, to be put on a flat deck (P.Hull.Barge(style=
    'deck')): raised expansion trunk, centreline catwalk with handrail, two cargo lines along the trunk
    on low supports, a transverse loading manifold amidships with risers / valves at both sides, one
    domed tank hatch and a vent post per cargo tank (two rows), a small pump / store house at the aft end
    (a blind P.Deckhouse.Boat instance).
    ORIGIN: centre of the trunk footprint at deck level, bow +X.
    Extent: x +-length/2, y +-width/2 (manifold ends +0.5), z 0 .. height + ~2.7 (pump house).
    Parameters: length, width, height (of the trunk), tanks (cargo tanks per side).
    Sockets: top (trunk top centre), manifold_l / manifold_r (hose connection flanges)."""
    L, W, H = float(length), float(width), float(height)
    n = max(2, int(tanks))
    m = b.buf()
    m.box((L, W, H), origin='b', taper=(1 - 0.6 / L, 1 - 0.8 / W))
    for i in range(1, n):                                                   # tank bulkhead ribs on the trunk
        m.box((0.12, W - 0.5, 0.08), at=(-L / 2 + L * i / n, 0, H), origin='b', mat="metal")
    # catwalk
    zc = H + 0.55
    xa, xf = -L / 2 + 4.2, L / 2 - 0.8
    m.box((xf - xa, 0.9, 0.08), at=((xa + xf) / 2, 0, zc), origin='b', mat="metal")
    for k in range(int((xf - xa) / 4.0) + 1):
        m.box((0.1, 0.8, zc - H), at=(xa + 0.3 + 4.0 * k, 0, H), origin='b', mat="metal")
    for sy in (1, -1):
        m.handrail([(xa, sy * 0.42, zc + 0.08), (xf, sy * 0.42, zc + 0.08)], h=1.0, t=0.05, post_every=4.0)
    # cargo lines
    for sy in (1, -1):
        y = sy * 1.15
        m.pipe([(xa - 0.6, y, H + 0.4), (xf - 1.0, y, H + 0.4)], 0.16, mat="metal", segs=6)
        for k in range(int((xf - xa) / 6.0) + 1):
            m.box((0.3, 0.5, 0.26), at=(xa + 1.0 + 6.0 * k, y, H), origin='b', mat="dark")
    # manifold
    ym = W / 2 + 0.3
    m.pipe([(0.0, -ym, H + 0.75), (0.0, ym, H + 0.75)], 0.2, mat="metal", segs=6)
    m.pipe([(1.2, -ym, H + 0.75), (1.2, ym, H + 0.75)], 0.14, mat="metal", segs=6)
    for sy in (1, -1):
        for x in (0.0, 1.2):
            m.cyl(0.32, 0.12, axis='Y', at=(x, sy * (ym + 0.06), H + 0.75), segs=8, mat="accent")
            m.box((0.25, 0.25, 0.75), at=(x, sy * (W / 2 - 0.5), H), origin='b', mat="dark")
        m.box((2.4, 1.0, 0.1), at=(0.6, sy * (W / 2 - 0.2), H + 0.3), mat="dark")     # drip tray
    # tank hatches + vents
    for i in range(n):
        x = -L / 2 + L * (i + 0.5) / n
        if x < xa - 0.5:
            continue
        for sy in (1, -1):
            y = sy * W * 0.31
            m.lathe([(0.55, 0.0), (0.55, 0.35), (0.35, 0.5), (0.0, 0.55)], axis='Z', at=(x - 1.0, y, H), segs=8)
            m.tube((x + 1.2, y, H), (x + 1.2, y, H + 1.7), 0.07, segs=5)
            m.cyl(0.16, 0.25, axis='Z', at=(x + 1.2, y, H + 1.75), segs=6, mat="dark")
    # vent mast of the pump house
    xp, wp = -L / 2 + 2.1, round(min(4.2, W * 0.55), 2)
    m.tube((xp - 0.9, 1.2, H + 2.4), (xp - 0.9, 1.2, H + 3.4), 0.12, segs=6, mat="dark")
    b.commit("trunk", m)
    b.add(deckhouse_boat(length=3.2, width=wp, height=2.3, windows=False), at=(xp, 0, H), name="pump_house")
    b.socket("top", at=(0, 0, H))
    b.socket("manifold_l", at=(0, ym + 0.12, H + 0.75))
    b.socket("manifold_r", at=(0, -ym - 0.12, H + 0.75))


# ----------------------------------------------------------------------------------------------
# P.Container.ISO.Tint
# ----------------------------------------------------------------------------------------------
@part("Container.ISO.Tint", show=[dict(length=40), dict(length=20, tint="glass")])
def container_iso_tint(b, length=40, high_cube=False, tint="accent"):
    """P.Container.ISO.Lite in another clay tint, so that deck / yard stacks made of instanced boxes are
    not uniformly 'body' coloured: plain box with slightly proud end frames (36 tris).  Envelope and
    sockets come from the same helpers as P.Container.ISO(.Lite) in mvk.parts.containers, so the two
    stack on each other.
    ORIGIN: centre of the bottom face, long axis X (as P.Container.ISO).
    Extent: x +-L/2, y +-STD CONT_W/2, z 0 .. STD CONT_H (2.59; 2.90 high cube).
    Parameters: length (20 | 40 | 45 ft), high_cube, tint (one of marine_extra.TINTS: accent, metal,
    cargo, dark, glass).
    Sockets: top (centre of the top face: seat of the next box), front, rear, twist_*, stack_* (as
    P.Container.ISO)."""
    if tint not in TINTS:
        raise ValueError(f"tint must be one of {TINTS}")
    L, W, H = _cont_env(length, high_cube)
    m = b.buf()
    m.box((L - 0.02, W - 0.07, H - 0.06), at=(0, 0, 0.03), origin='b', mat=tint)
    for sx in (1, -1):
        m.box((0.17, W, H), at=(sx * (L / 2 - 0.085), 0, 0), origin='b', mat=tint)
    b.commit("box", m)
    _cont_sockets(b, L, W, H)


# ----------------------------------------------------------------------------------------------
# P.HatchCover.Lite / P.Hold.Empty
# ----------------------------------------------------------------------------------------------
@part("HatchCover.Lite", show=[{}], tags=("marine",))
def hatch_cover_lite(b, length=12.6, width=30.0, coaming=1.2):
    """Cheapest possible closed pontoon hatch (24 tris): a coaming block and a cover slab with the same
    envelope and sockets as P.HatchCover(style='pontoon').  For the hatches of a container ship that are
    buried under a loaded bay, where only the edge of the cover shows below the first tier (P.HatchCover
    costs ~660 tris each); use the real P.HatchCover wherever the cover top is visible.
    ORIGIN: centre of the hatch at deck level, long axis X.
    Extent: x +-(length/2 + 0.4), y +-(width/2 + 0.4), z 0 .. coaming + 0.6.
    Parameters: length, width (clear opening), coaming (height).
    Sockets: top (container seat level = coaming + 0.6), hold (centre of the opening at deck level)."""
    Lh, Wh, ch = float(length), float(width), float(coaming)
    m = b.buf()
    m.box((Lh + 0.6, Wh + 0.6, ch), origin='b')
    m.box((Lh + 0.8, Wh + 0.8, 0.6), at=(0, 0, ch), origin='b')
    b.commit("hatch", m)
    b.socket("top", at=(0, 0, ch + 0.6))
    b.socket("hold", at=(0, 0, 0))


@part("Hold.Empty", show=[{}], tags=("marine",))
def hold_empty(b, length=18.0, width=16.0, coaming=1.5):
    """View into an EMPTY cargo hold, to drop into the coaming of an open P.HatchCover(length, width,
    coaming) whose own empty state is just a flat dark plate at deck level: dark side / end plating falling
    steeply from just under the coaming top to a smaller, lighter tank-top rectangle with hopper-slope
    lines, so that flat shading gives the opening the look of a deep pit.  (A real recess below the deck is
    impossible without cutting the hull, so the depth is faked inside the coaming height.)
    ORIGIN: centre of the hatch at deck level (same as P.HatchCover), long axis X.
    Extent: x +-length/2, y +-width/2, z 0.12 .. coaming - 0.1.
    Parameters: length, width (clear opening of the hatch), coaming (its height).
    Sockets: floor (centre of the tank top)."""
    Lh, Wh, ch = float(length) - 0.02, float(width) - 0.02, float(coaming)
    z1, z0 = ch - 0.1, 0.13
    ix, iy = min(0.22 * Wh, 0.12 * Lh), 0.24 * Wh              # how far the plating leans in: ends / sides
    a, c = Lh / 2, Wh / 2
    top = [(-a, -c, z1), (a, -c, z1), (a, c, z1), (-a, c, z1)]
    bot = [(-a + ix, -c + iy, z0), (a - ix, -c + iy, z0), (a - ix, c - iy, z0), (-a + ix, c - iy, z0)]
    m = b.buf()
    m.raw(top + bot, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat="dark")
    m.raw(bot, [(0, 1, 2, 3)], mat="metal")
    # frames on the side plating and the corrugated-bulkhead stools at the ends
    n = max(2, int(round(Lh / 4.5)))
    for i in range(1, n):
        x = -a + ix + (Lh - 2 * ix) * i / n
        for sy in (1, -1):
            m.beam((x, sy * (c - 0.04), z1 - 0.05), (x, sy * (c - iy), z0 + 0.03), 0.14, 0.1, up=(0, sy, 1),
                   mat="metal")
    b.commit("hold", m)
    b.socket("floor", at=(0, 0, z0))


# ----------------------------------------------------------------------------------------------
# P.Wheelhouse.Pilot
# ----------------------------------------------------------------------------------------------
@part("Wheelhouse.Pilot", show=[{}, dict(base=1.6)], tags=("marine",))
def wheelhouse_pilot(b, length=4.2, width=5.0, height=2.5, base=0.0):
    """Bare pilot house for push boats, towboats and work boats (no deckhouse, no funnels - unlike
    P.Wheelhouse.Tug): octagonal house with a low steel dado, all-round glass leaning outwards (anti-glare),
    overhanging roof with two searchlights, light mast with radar scanner and cross-tree; optionally
    raised on a narrower trunk (`base`) like the elevated wheelhouses of Rhine pushers.
    ORIGIN: centre of the base (of the trunk if base > 0), front +X.
    Extent: x +-(length/2 + 0.55), y +-(width/2 + 0.45), z 0 .. base + height + 0.2 (roof) + 3.6 (mast).
    Parameters: length, width (at floor level), height (floor to roof underside), base (trunk height).
    Sockets: top (roof centre), floor (centre of the pilot house floor)."""
    Lp, Wp, H, zb = float(length), float(width), float(height), max(0.0, float(base))

    def oct_(l, w, cc, dx=0.0):
        return [(dx - l / 2 + cc, -w / 2), (dx + l / 2 - cc, -w / 2), (dx + l / 2, -w / 2 + cc), (dx + l / 2, w / 2 - cc),
                (dx + l / 2 - cc, w / 2), (dx - l / 2 + cc, w / 2), (dx - l / 2, w / 2 - cc), (dx - l / 2, -w / 2 + cc)]
    m, g = b.buf(), b.buf()
    if zb > 0:
        m.box((Lp * 0.62, Wp * 0.55, zb), at=(-0.1 * Lp, 0, 0), origin='b')
        m.extrude(oct_(Lp + 0.3, Wp + 0.3, 0.75), 0.12, plane='XY', center=False, at=(0, 0, zb - 0.12))
        m.box((0.05, 0.7, min(1.9, zb - 0.15)), at=(-0.41 * Lp - 0.03, 0, 0.05), origin='b', mat="dark")
    cc = min(0.7, 0.16 * Wp)
    lo = oct_(Lp, Wp, cc)
    up = oct_(Lp + 0.5, Wp + 0.3, cc + 0.05, 0.1)
    hd = 0.42 * H
    r0 = [(x, y, zb) for x, y in lo]
    r1 = [(x, y, zb + hd) for x, y in lo]
    r2 = [(x, y, zb + H) for x, y in up]
    m.loft([r0, r1], caps=False)
    m.raw(r0, [tuple(range(8))])
    g.loft([r1, r2], mat="glass")
    for i in range(8):
        m.beam(r1[i], r2[i], 0.16, 0.16)
    m.extrude(oct_(Lp + 1.1, Wp + 0.9, cc + 0.2, 0.12), 0.2, plane='XY', center=False, at=(0, 0, zb + H))
    zr = zb + H + 0.2
    m.tube((-0.6, 0, zr), (-0.9, 0, zr + 3.6), 0.16, r2=0.09, mat="body", segs=6)
    m.box((0.12, 2.6, 0.12), at=(-0.8, 0, zr + 2.5))
    m.box((0.9, 1.0, 0.08), at=(-0.3, 0, zr + 1.4))
    m.box((0.18, 1.8, 0.2), at=(-0.2, 0, zr + 1.62), rot=(0, 0, 20), mat="metal")
    m.box((0.25, 0.25, 0.3), at=(-0.9, 0, zr + 3.6), mat="accent")
    for sy in (1, -1):
        m.box((0.5, 0.5, 0.5), at=(0.5, sy * (Wp / 2 - 0.4), zr), origin='b', mat="accent")
    b.commit("house", m)
    b.commit("windows", g)
    b.light("search", "beam", at=(0.85, 0, zr + 0.3), pitch=-14)
    b.socket("top", at=(0, 0, zr))
    b.socket("floor", at=(0, 0, zb))
