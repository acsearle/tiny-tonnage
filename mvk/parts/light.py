"""Light vehicles (van, pickup, service ute) as a modular family: one shared front (P.Cab.Light) and
interchangeable rears that mate flush with its rear cut face.

Shared section (every rear matches it): sill z=0.42, body half-width 0.975 up to the belt line z=1.22,
tumblehome to half-width 0.86 at z=1.85, roof shoulder half-width 0.72 at z=1.93.  Wheel-arch flares stand
0.025 proud of the body side (overall 2.00 over flares).
All items here have their origin ON THE GROUND.  Wheels: STD LIGHT tyre dia 0.74, track 1.68, axle z=0.37.
"""
from math import radians, cos, sin, asin, degrees
from mvk.core import part, STD
from mvk.parts.cabs import _Shell, _pane, _arc, _side_extrude, _mirrors, _srect

HW = STD["LIGHT_W"] / 2          # 0.975
SILL, BELT, GT, ROOF = 0.42, 1.22, 1.85, 1.93
HW_GT, HW_ROOF = 0.86, 0.72
AXZ = STD["LIGHT_AXLE_Z"]        # 0.37
R_ARCH = STD["LIGHT_TIRE_D"] / 2 + 0.10
A_ARCH = degrees(asin((SILL - AXZ) / R_ARCH))       # angle at which the arch meets the sill
DX_ARCH = R_ARCH * cos(radians(A_ARCH))             # half-length of the arch opening at the sill (0.467)
X_CUT, X_CUT_CREW = -1.85, -2.65
RAIL_Y, RAIL_Z0, RAIL_Z1 = 0.40, 0.30, 0.44         # light chassis rails visible under the sill
Z_BUMP = (0.45, 0.63)                               # bumper band
CAP = 0.90                                          # length of the van roof fairing over the cab roof


def _arch(xa):
    """Wheel-arch cut (x,z) points running from the rear sill corner over the wheel to the front sill."""
    return _arc(xa, AXZ, R_ARCH, 180 - A_ARCH, A_ARCH, 10)


def _arch_trim(m, xa, fill_hw=0.60):
    """Dark arch flares on both sides + the dark inner wheel-well block between the wheels (closes the
    see-through tunnel that the full-width arch cut leaves)."""
    band = _arc(xa, AXZ, R_ARCH + 0.06, A_ARCH, 180 - A_ARCH, 8) + _arc(xa, AXZ, R_ARCH, 180 - A_ARCH, A_ARCH, 8)
    for s in (1, -1):
        m.extrude(band, 0.06, plane='XZ', at=(0, s * (HW - 0.005), 0), mat="dark")
    m.box((2 * DX_ARCH + 0.04, 2 * fill_hw, AXZ + R_ARCH + 0.02 - SILL), at=(xa, 0, SILL), origin='b', mat="dark")


def _rails(m, x0, x1):
    """Chassis rails hanging under the sill between x0 and x1."""
    for s in (1, -1):
        m.box((abs(x1 - x0), 0.09, RAIL_Z1 - RAIL_Z0), at=((x0 + x1) / 2, s * RAIL_Y, RAIL_Z0), origin='b',
              mat="dark")


def _rear_axle(what, length, lmin, overhang, axle):
    """Rear axle x for a rear body; raises if the length / axle position cannot hold a wheel arch."""
    if length < lmin:
        raise ValueError(f"{what}: length must be >= {lmin} (got {length})")
    lo, hi = -(length - 0.55), -0.55
    if axle is None:                                    # default: given rear overhang, kept inside the body
        return max(lo, min(hi, -(length - overhang)))
    xa = axle
    if not (lo - 1e-6 <= xa <= hi + 1e-6):
        raise ValueError(f"{what}: axle x must be within {lo:.2f}..{hi:.2f} for length {length} (got {xa:.2f})")
    return xa


def _tail_lights(m, x, z0, z1, y0=HW - 0.19, y1=HW - 0.07):
    for s in (1, -1):
        _pane(m, [(x, s * y0, z0), (x, s * y1, z0), (x, s * y1, z1), (x, s * y0, z1)], (-1, 0, 0), t=0.025,
              mat="accent")


@part("Cab.Light", show=[{}, dict(crew=True), dict(nose='van')])
def cab_light(b, crew=False, nose='ute'):
    """Front half of a van / pickup / light truck (Hilux / LandCruiser-79 / Sprinter class): bonnet, upright
    grille with glass headlights, bumper bar, raked windscreen, front doors (plus rear doors if crew=True),
    flared front wheel arches, side steps, rear window, mirrors, chassis rails under the sill.
    nose='ute' : long, high, nearly flat bonnet (pickup / service ute / light truck).
    nose='van' : short bonnet falling to a lower grille, windscreen further forward and more raked.
    ORIGIN: on the GROUND, centreline, x=0 at the FRONT AXLE.
    Extent: x +1.01 (bumper; van nose +0.86) .. -1.85 (rear cut face; crew: -2.65); width 1.95 (2.00 over
    arch flares, mirrors +-1.14); z 0.30 (rails; sill 0.42) .. 1.93.
    Wheel arches: radius 0.47 about (0, +-0.84, 0.37) for LIGHT tyres dia 0.74 at track 1.68; inner
    wheel-well block spans y +-0.60 (clears tyres steered to ~25 deg).
    Parameters: crew = four-door crew cab (0.8 m longer); nose = 'ute' | 'van'.
    Sockets: back (rear cut face on the GROUND: rear bodies have their origin there), floor (rear cut face
    at sill height z=0.42), axle_front (0, 0, 0.37), roof (centre of the roof panel)."""
    if nose not in ('ute', 'van'):
        raise ValueError("Cab.Light nose must be 'ute' or 'van'")
    m = b.buf()
    xc = X_CUT_CREW if crew else X_CUT
    xcd = X_CUT + 0.12 if not crew else -1.72          # rear edge of the front door glass / B-pillar
    if nose == 'ute':
        xf, zg1, xcowl, xgt, xrf = 0.95, 1.06, -0.32, -0.70, -0.84
        prof_f = [(xf - 0.03, 0.50), (xf, 0.64), (xf, zg1), (xf - 0.1, zg1 + 0.06)]
    else:
        xf, zg1, xcowl, xgt, xrf = 0.80, 0.92, 0.10, -0.60, -0.80
        prof_f = [(xf - 0.03, 0.50), (xf, 0.64), (xf, zg1), (xf - 0.12, zg1 + 0.07)]
    prof = [(xf - 0.2, SILL)] + prof_f + [(xcowl, BELT), (xc, BELT), (xc, SILL)] + _arch(0.0)
    _side_extrude(m, prof, HW, c=0.1, front_x=xf - 0.21)
    _arch_trim(m, 0.0)
    sh = _Shell([(BELT, xc, xcowl, HW, 0.1, 0.0),
                 (GT, xc, xgt, HW_GT, 0.1, 0.0),
                 (ROOF, xc, xrf, HW_ROOF, 0.1, 0.0)]).build(m)
    sh.front(m, BELT + 0.04, GT - 0.03, margin=0.02)
    sh.side(m, xcd + 0.06, ('f', 0.08), BELT + 0.05, GT - 0.06)
    if crew:
        sh.side(m, xc + 0.12, xcd - 0.06, BELT + 0.05, GT - 0.06)
    sh.rear(m, BELT + 0.1, GT - 0.12, half=0.62)
    # grille, headlights, bumper bar
    _pane(m, [(xf, -0.5, 0.68), (xf, 0.5, 0.68), (xf, 0.5, zg1 - 0.04), (xf, -0.5, zg1 - 0.04)], (1, 0, 0),
          mat="dark")
    for s in (1, -1):
        _pane(m, [(xf, s * 0.55, zg1 - 0.24), (xf, s * 0.85, zg1 - 0.24), (xf, s * 0.85, zg1 - 0.04),
                  (xf, s * 0.55, zg1 - 0.04)], (1, 0, 0), t=0.03, mat="glass")
        _pane(m, [(xf, s * (HW - 0.1), Z_BUMP[0]), (xf - 0.1, s * HW, Z_BUMP[0]), (xf - 0.1, s * HW, Z_BUMP[1]),
                  (xf, s * (HW - 0.1), Z_BUMP[1])], (1, s, 0), t=0.06, mat="dark")
    _pane(m, [(xf, -HW + 0.1, Z_BUMP[0]), (xf, HW - 0.1, Z_BUMP[0]), (xf, HW - 0.1, Z_BUMP[1]),
              (xf, -HW + 0.1, Z_BUMP[1])], (1, 0, 0), t=0.06, mat="dark")
    # door seams, handles, side steps
    xdf = min(-DX_ARCH - 0.08, xcowl - 0.1)            # front edge of the front door
    seams = [xdf, xcd] + ([xc + 0.06] if crew else [])
    for s in (1, -1):
        for x in seams:
            _srect(m, x, x + 0.025, SILL + 0.05, BELT, s * HW)
        _srect(m, xcd + 0.08, xcd + 0.24, BELT - 0.13, BELT - 0.09, s * HW, mat="metal", t=0.025)
        m.box((xdf - xc - 0.1, 0.13, 0.05), at=((xdf + xc) / 2 - 0.05, s * (HW - 0.03), SILL - 0.1), origin='b',
              mat="dark")
    _rails(m, xf - 0.35, xc)
    _mirrors(m, xcowl - 0.12, HW, BELT + 0.17, reach=0.1, h=0.22, w=0.13)
    b.commit("cab", m)
    for s, n in ((1, "l"), (-1, "r")):
        b.light("head_" + n, "head", at=(xf + 0.06, s * 0.7, zg1 - 0.14), pitch=-6)
    b.socket("back", at=(xc, 0, 0))
    b.socket("floor", at=(xc, 0, SILL))
    b.socket("axle_front", at=(0, 0, AXZ))
    b.socket("roof", at=((xc + xrf) / 2, 0, ROOF))


@part("Body.Van.Rear", show=[{}, dict(length=3.6, high_roof=True), dict(low=True)])
def body_van_rear(b, length=3.0, high_roof=False, low=False, axle=None):
    """Cargo-van rear body that mates flush with P.Cab.Light's rear cut face: same lower section, flared rear
    wheel arches, sliding-door seams and track on both sides, twin rear doors with windows, tail lights,
    rear bumper.  The standard roof is 2.35 m, high_roof=True 2.65 m; both come with a sloped roof
    fairing that reaches 0.90 m FORWARD of the cut face, lying on the cab roof down to the windscreen header
    (so cab + body read as one van body).  low=True keeps the roof flush with the cab (1.93 m, no fairing).
    ORIGIN: on the GROUND at the centre of its FRONT cut face; the body extends to x = -length.
    Extent: x 0 (roof fairing to +0.90 above z=1.88) ..-length (-0.07 bumper); width 1.95 (2.00 over arch
    flares); z 0.42..2.35 (high 2.65, low 1.93).
    Parameters: length (>= 1.3; 2.4..4.3 typical), high_roof, low (wins over high_roof), axle = rear axle x
    (default -(length-1.15), i.e. 1.15 m rear overhang; must lie within -(length-0.55)..-0.55).
    Raises ValueError for a too-short length or an out-of-range axle.
    Sockets: axle_rear (axle x, 0, 0.37), back (rear face on the ground), roof (centre of the roof)."""
    m = b.buf()
    L = length
    xa = _rear_axle("Body.Van.Rear", L, 1.3, 1.15, axle)
    prof = [(0, SILL), (0, BELT), (-L, BELT), (-L, SILL + 0.04), (-L + 0.05, SILL)] + _arch(xa)
    _side_extrude(m, prof, HW, c=0.05, rear_x=-L + 0.06)
    _arch_trim(m, xa)
    if low:
        lv = [(BELT, -L, 0, HW, 0, 0.05), (GT, -L + 0.03, 0, HW_GT, 0, 0.05),
              (ROOF, -L + 0.1, 0, HW_ROOF, 0, 0.08)]
    else:
        zr = 2.65 if high_roof else 2.35
        hws = (HW_GT - 0.01, HW_GT - 0.05, HW_GT - 0.22)
        lv = [(BELT, -L, 0, HW, 0, 0.05), (GT, -L + 0.03, 0, HW_GT, 0, 0.05),
              (ROOF, -L + 0.035, 0, hws[0], 0, 0.05),
              (zr - 0.09, -L + 0.06, 0, hws[1], 0, 0.06),
              (zr, -L + 0.14, 0, hws[2], 0, 0.08)]
        # roof cap: fairing that runs forward over the cab roof down to the windscreen header
        zc = ROOF - 0.05
        m.loft([[(0, -hws[0], zc), (0, hws[0], zc), (0, hws[1], zr - 0.09), (0, hws[2], zr),
                 (0, -hws[2], zr), (0, -hws[1], zr - 0.09)],
                [(CAP, -0.70, zc), (CAP, 0.70, zc), (CAP, 0.68, ROOF + 0.02), (CAP, 0.6, ROOF + 0.04),
                 (CAP, -0.6, ROOF + 0.04), (CAP, -0.68, ROOF + 0.02)]])
    sh = _Shell(lv).build(m)
    sh.rear(m, BELT + 0.12, GT - 0.1, n=2, gap=0.12, margin=0.1)
    _pane(m, [(-L, -0.02, SILL + 0.12), (-L, 0.02, SILL + 0.12), (-L, 0.02, BELT), (-L, -0.02, BELT)],
          (-1, 0, 0), mat="dark")                                               # door split
    m.box((0.1, 2 * HW - 0.12, Z_BUMP[1] - Z_BUMP[0]), at=(-L - 0.02, 0, Z_BUMP[0]), origin='b', mat="dark")
    _tail_lights(m, -L, BELT - 0.4, BELT - 0.04)
    # sliding door: seams below and above the belt, track along the belt
    xs0 = -0.14
    xs1 = max(xs0 - 1.1, -L + 0.35)
    for s in (1, -1):
        for x in (xs0, xs1):
            _srect(m, x - 0.025, x, SILL + 0.08, BELT, s * HW)
            sh.side(m, x - 0.025, x, BELT, GT, sides=(s,), mat="dark", t=0.012)
        _srect(m, max(xs1 - 1.0, -L + 0.2), xs0, BELT - 0.07, BELT - 0.04, s * HW)
        _srect(m, xs0 - 0.2, xs0 - 0.06, BELT - 0.2, BELT - 0.16, s * HW, mat="metal", t=0.025)
    b.commit("body", m)
    b.socket("axle_rear", at=(xa, 0, AXZ))
    b.socket("back", at=(-L, 0, 0))
    b.socket("roof", at=(-L / 2, 0, lv[-1][0]))


@part("Body.Pickup.Bed", show=[{}, dict(length=2.3)])
def body_pickup_bed(b, length=1.6, axle=None):
    """Pickup load bed (open box) that mates with P.Cab.Light: double-skinned sides with flared wheel
    arches, front bulkhead, hollow inner wheel tubs (0.16 m of room over the tyre), tailgate, tail lights,
    rear step bumper, chassis rails underneath.
    ORIGIN: on the GROUND at the centre of its FRONT face; extends to x = -length.
    Extent: x 0..-length (-0.14 bumper); width 1.95 (2.00 over flares); z 0.30 (rails) ..1.22 (bed floor at
    z=0.80, bed rail = cab belt line 1.22; tubs to 1.02).
    Parameters: length (>= 1.2; 1.5 crew-cab bed .. 2.4 single-cab long bed), axle = rear axle x (default
    -(length-1.0); must lie within -(length-0.55)..-0.55).  Raises ValueError outside those ranges.
    Sockets: axle_rear (axle x, 0, 0.37), back (rear face on the ground), bed (centre of the load floor)."""
    m = b.buf()
    L = length
    xa = _rear_axle("Body.Pickup.Bed", L, 1.2, 1.0, axle)
    zf, t, yt, xt = 0.80, 0.07, 0.68, 0.52
    prof = [(0, SILL), (0, BELT), (-L, BELT), (-L, SILL + 0.1), (-L + 0.06, SILL)] + _arch(xa)
    a_t = degrees(asin((zf - 0.06 - AXZ) / R_ARCH))
    tub = ([(xa - xt, zf - 0.06), (xa - xt, 1.02), (xa + xt, 1.02), (xa + xt, zf - 0.06)]
           + _arc(xa, AXZ, R_ARCH, a_t, 180 - a_t, 6))
    yi = HW - t                                         # inner face of the side skins
    for s in (1, -1):
        m.extrude(prof, t, plane='XZ', at=(0, s * (HW - t / 2), 0))
        m.extrude(tub, yi - yt, plane='XZ', at=(0, s * (yi + yt) / 2, 0))                  # hollow wheel tub
        m.box((2 * xt, 0.04, 1.02 - zf + 0.06), at=(xa, s * (yt - 0.02), zf - 0.06), origin='b')
        for x0, x1 in ((xa + xt, 0.0), (-L, xa - xt)):                                    # floor beside tubs
            if x1 - x0 > 0.02:
                m.box((x1 - x0, yi - yt + 0.04, 0.06), at=((x0 + x1) / 2, s * (yi + yt - 0.04) / 2, zf - 0.06),
                      origin='b')
    m.box((L, 2 * yt - 0.04, 0.06), at=(-L / 2, 0, zf - 0.06), origin='b')                     # centre floor
    m.box((L - 0.1, 1.1, zf - 0.06 - 0.5), at=(-L / 2, 0, 0.5), origin='b', mat="dark")        # underbody
    m.box((0.06, 2 * HW - 0.02, BELT - zf + 0.03), at=(-0.03, 0, zf), origin='b')              # bulkhead
    m.box((0.06, 2 * yi, BELT - zf - 0.01), at=(-L + 0.03, 0, zf), origin='b')                 # tailgate
    m.box((0.16, 2 * HW - 0.1, 0.13), at=(-L - 0.06, 0, 0.5), origin='b', mat="metal")         # step bumper
    _tail_lights(m, -L, BELT - 0.42, BELT - 0.06, y0=HW - 0.07, y1=HW)
    for s in (1, -1):                                                                          # flares
        band = (_arc(xa, AXZ, R_ARCH + 0.06, A_ARCH, 180 - A_ARCH, 8)
                + _arc(xa, AXZ, R_ARCH, 180 - A_ARCH, A_ARCH, 8))
        m.extrude(band, 0.06, plane='XZ', at=(0, s * (HW - 0.005), 0), mat="dark")
    _rails(m, 0.0, -L + 0.05)
    b.commit("bed", m)
    b.socket("axle_rear", at=(xa, 0, AXZ))
    b.socket("back", at=(-L, 0, 0))
    b.socket("bed", at=(-L / 2, 0, zf))


@part("Body.Light.Tray", show=[{}, dict(length=3.0)])
def body_light_tray(b, length=2.4, axle=None, toolbox=True):
    """Flat aluminium ute tray / chassis-cab flatbed (mine-site service ute): chassis rails (continuing
    P.Cab.Light's) kicking up to bearers under the deck, tubular headboard with mesh bars behind the cab,
    low drop sides, mudguards, rear light bar, optional under-tray toolboxes.
    ORIGIN: on the GROUND at the centre of its FRONT face (mates with P.Cab.Light 'back'); extends to -length.
    Extent: x 0 (rails; deck from -0.04)..-length; width 1.95; z 0.30 (rails) .. deck top z=0.98, drop sides
    to 1.24, headboard to 1.92.
    Parameters: length (>= 1.4; 1.8..3.4 typical), axle = rear axle x (default -(length-1.1); must lie within
    -(length-0.55)..-0.55), toolbox.  Raises ValueError outside those ranges.
    Sockets: axle_rear (axle x, 0, 0.37), back (rear on the ground), deck (centre of the deck top)."""
    m = b.buf()
    L = length
    xa = _rear_axle("Body.Light.Tray", L, 1.4, 1.1, axle)
    zd, x0 = 0.98, -0.04
    m.box((L + x0, 2 * HW, 0.07), at=((x0 - L) / 2, 0, zd - 0.07), origin='b', mat="metal")    # deck
    f = b.buf()
    f.box((L - 0.1, 0.09, 0.32), at=(-(L - 0.1) / 2, RAIL_Y, RAIL_Z0), origin='b', mat="dark")   # chassis rail
    f.box((L + x0, 0.07, zd - 0.14 - 0.62), at=((x0 - L) / 2, RAIL_Y, 0.62), origin='b', mat="metal")   # bearer
    f.box((L + x0 - 0.1, 0.035, 0.26), at=((x0 - L) / 2, HW - 0.02, zd), origin='b', mat="metal")   # drop side
    # mudguard over the wheel
    g = _arc(xa, AXZ, R_ARCH + 0.05, 10, 170, 8) + _arc(xa, AXZ, R_ARCH, 170, 10, 8)
    f.extrude(g, 0.32, plane='XZ', at=(0, HW - 0.16, 0), mat="dark")
    f.box((0.5, 0.05, zd - 0.07 - AXZ - R_ARCH), at=(xa, HW - 0.3, AXZ + R_ARCH), origin='b', mat="dark")
    # headboard post
    f.beam((x0 - 0.03, HW - 0.04, zd), (x0 - 0.03, HW - 0.04, 1.92), 0.06, mat="metal")
    f.mirrored('Y')
    m.merge(f)
    xh = x0 - 0.03
    m.beam((xh, -HW + 0.04, 1.89), (xh, HW - 0.04, 1.89), 0.06, mat="metal")
    m.beam((xh, -HW + 0.04, 1.42), (xh, HW - 0.04, 1.42), 0.04, mat="metal")
    m.box((0.03, 2 * HW - 0.1, 0.44), at=(xh, 0, zd), origin='b', mat="metal")                 # lower plate
    for i in range(1, 6):
        y = -HW + 0.04 + (2 * HW - 0.08) * i / 6
        m.beam((xh, y, 1.42), (xh, y, 1.89), 0.03, mat="metal")
    m.box((0.035, 2 * HW, 0.26), at=(-L + 0.02, 0, zd), origin='b', mat="metal")               # tail board
    for xc in [x0 - 0.2 - i * (L + x0 - 0.4) / max(1, round(L / 0.7)) for i in range(round(L / 0.7) + 1)]:
        m.box((0.06, 2 * HW - 0.1, 0.07), at=(xc, 0, zd - 0.14), origin='b', mat="dark")       # cross-members
    m.box((0.08, 2 * HW - 0.1, 0.12), at=(-L + 0.04, 0, 0.66), origin='b', mat="dark")         # light bar
    _tail_lights(m, -L, 0.68, 0.76, y0=HW - 0.32, y1=HW - 0.08)
    gap = (xa + R_ARCH + 0.08) - x0                    # free length between cab and wheel (negative number)
    if toolbox and -gap >= 0.6:
        w = min(0.9, -gap - 0.12)
        for s in (1, -1):
            m.box((w, 0.42, 0.38), at=(x0 + gap / 2, s * (HW - 0.22), zd - 0.45), origin='b', mat="metal")
    b.commit("tray", m)
    b.socket("axle_rear", at=(xa, 0, AXZ))
    b.socket("back", at=(-L, 0, 0))
    b.socket("deck", at=((x0 - L) / 2, 0, zd))
