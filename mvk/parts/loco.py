"""Rail vehicle body parts used by mvk/vehicles/rail.py.

Locomotive: walkway frame (underframe with pilots, steps and belly fuel tank) and engine hoods.  Together
with P.Cab.Loco, A.Bogie.Rail(loco=True) and P.Coupler.Rail they make hood-unit diesels of any size.
All heights of P.Frame.Loco are above TOP OF RAIL (z=0); hoods have their origin on the deck.

Wagon: P.Body.Gondola.Rail (rotary-dump ore gondola tub) and P.Underframe.Well (double-stack well-car
underframe with short end platforms)."""
from mvk.core import part, STD
from mvk.parts.rail import LOCO_WHEEL_D

LOCO_PIVOT_Z = LOCO_WHEEL_D + 0.14      # 'pivot' socket height of A.Bogie.Rail(loco=True)
PILOT_Z = 0.62                          # bottom of the pilot (end) plate; the plough hangs below it


def _side(m, x0, x1, z0, z1, y, mat="dark", t=0.02):
    """Thin panel lying on a side wall at lateral position y (proud by t, outwards)."""
    s = 1 if y >= 0 else -1
    m.box((abs(x1 - x0), t, z1 - z0), at=((x0 + x1) / 2, y + s * t / 2, z0), origin='b', mat=mat)


def _end(m, y0, y1, z0, z1, x, s, mat="dark", t=0.02):
    """Thin panel lying on an end wall at x, facing s (+1 = towards +X)."""
    m.box((t, abs(y1 - y0), z1 - z0), at=(x + s * t / 2, (y0 + y1) / 2, z0), origin='b', mat=mat)


# ------------------------------------------------------------------------------------------------
@part("Frame.Loco", show=[{}, dict(length=12.9, width=3.0, deck_z=1.56, bogie_len=3.7, plough=False)])
def frame_loco(b, length=21.2, width=3.1, deck_z=1.72, bogie_centres=None, bogie_len=5.3,
               pivot_z=LOCO_PIVOT_Z, tank=True, plough=True):
    """Diesel locomotive platform frame: walkway deck on a deep side sill / centre underframe, bolster
    pads over the bogie pivots, pilot (end) plates with snow-plough pilots (plough=False: flat yard
    pilot plate with switchman's footboards either side of the coupler) and ditch lights, corner
    step wells with three treads, end-platform handrails with a centre gap, and a belly fuel tank
    with air reservoirs slung between the bogies.  Bogies, couplers, cab and hoods are separate.
    Default = heavy-haul 6-axle road unit (GE ES44 / EMD SD70: 21.2 m over pilots = 22.3 m over
    couplers); the second show config is the 4-axle switcher frame of V.Loco.Shunter.
    ORIGIN: frame centre on the centreline, z=0 at TOP OF RAIL.
    Extent: x +-length/2 (plough +0.28), y +-width/2, z 0.14 (plough; tank 0.24) .. deck_z (+1.05
    end handrails).
    Parameters: length (over pilot faces); width (walkway, 2.6+); deck_z (walkway top above rail;
    must be >= pivot_z + 0.3); bogie_centres (None = length - 7.6 for 3-axle-size bogies, i.e.
    bogie_len > 4.5, else length - 6.0); bogie_len (overall length of the bogie used = dims(bogie).x;
    sizes the fuel tank and is checked against the step wells); pivot_z (bogie centre-bearing height;
    default = A.Bogie.Rail(loco=True) 'pivot'); tank (belly fuel tank on/off); plough (True = road-unit
    snow-plough pilot, False = flat switcher pilot with footboards at z=0.30).
    The sill underside is at pivot_z + 0.07, which clears A.Bogie.Rail(loco=True) (top = pivot + 0.04).
    Sockets: bogie_front / bogie_rear (+-bogie_centres/2, 0, pivot_z; attach the bogie by its 'pivot'),
    coupler_front / coupler_rear (pilot face at STD COUPLER_Z; attach P.Coupler.Rail by its 'striker';
    rear rotated 180 deg), deck (0,0,deck_z), deck_front / deck_rear (+-length/2 at deck level; the end
    handrails stand 0.1 m inboard of them), tank (centre of the tank underside)."""
    L, W = length, width
    hx, hw = L / 2, W / 2
    c = bogie_centres if bogie_centres is not None else (L - 7.6 if bogie_len > 4.5 else L - 6.0)
    zs = pivot_z + 0.07                 # sill underside
    zt = deck_z - 0.06                  # underside of the deck plate
    if zt - zs < 0.17:
        raise ValueError("P.Frame.Loco: deck_z must be at least pivot_z + 0.3")
    if c / 2 + bogie_len / 2 > hx - 0.72:
        raise ValueError("P.Frame.Loco: bogies foul the corner steps (reduce bogie_centres)")
    if c < bogie_len + 0.4:
        raise ValueError("P.Frame.Loco: bogie_centres too small for the bogies")
    CZ = STD["COUPLER_Z"]
    m = b.buf()
    # deck, side sills, centre underframe
    m.box((L, W, 0.06), at=(0, 0, zt), origin='b', mat="dark")
    for sy in (1, -1):
        m.box((L - 0.2, 0.10, zt - zs), at=(0, sy * (hw - 0.05), zs), origin='b')
    m.box((L - 0.2, 1.5, zt - zs - 0.04), at=(0, 0, zs + 0.04), origin='b')
    for s in (1, -1):
        m.cyl(0.32, zs + 0.04 - pivot_z, axis='Z', at=(s * c / 2, 0, (zs + 0.04 + pivot_z) / 2), mat="metal", segs=10)
        m.box((0.6, W - 0.2, zt - zs - 0.08), at=(s * c / 2, 0, zs + 0.08), origin='b')      # body bolster
    # belly fuel tank with air reservoirs in its shoulder notches
    xt = c / 2 - bogie_len / 2 - 0.45
    z0 = 0.24
    if tank and xt > 0.5:
        ht = hw - 0.08
        prof = [(-ht + 0.32, zs), (ht - 0.32, zs), (ht - 0.32, zs - 0.28), (ht, zs - 0.28), (ht, z0 + 0.30),
                (ht - 0.28, z0), (-ht + 0.28, z0), (-ht, z0 + 0.30), (-ht, zs - 0.28), (-ht + 0.32, zs - 0.28)]
        m.extrude(prof, 2 * xt, plane='YZ')
        for sy in (1, -1):
            m.cyl(0.13, 2 * xt - 0.3, axis='X', at=(0, sy * (ht - 0.15), zs - 0.145), mat="metal", segs=8)
            for x in (-xt * 0.5, xt * 0.5):                                              # tank straps
                _side(m, x - 0.06, x + 0.06, z0 + 0.30, zs - 0.28, sy * ht, mat="dark")
            _side(m, xt - 0.5, xt - 0.2, zs - 0.75, zs - 0.45, sy * ht, mat="metal", t=0.05)   # filler / gauge
    # pilots, ploughs, ditch lights, step wells, end handrails
    for s in (1, -1):
        m.box((0.10, W, zt - PILOT_Z), at=(s * (hx - 0.05), 0, PILOT_Z), origin='b')
        m.box((0.5, 0.7, 0.44), at=(s * (hx - 0.30), 0, CZ), mat="dark")                 # draft gear housing
        m.box((0.16, W - 0.9, 0.09), at=(s * (hx + 0.04), 0, CZ + 0.33), mat="dark")     # anticlimber
        if plough:
            xp = hx - 0.06
            m.extrude([(s * xp, PILOT_Z + 0.04), (s * (xp + 0.07), PILOT_Z + 0.04), (s * (xp + 0.28), 0.14),
                       (s * (xp + 0.20), 0.14)], W - 0.25, plane='XZ')
        else:
            m.box((0.06, W - 0.2, PILOT_Z - 0.40), at=(s * (hx - 0.03), 0, 0.40), origin='b')   # deep pilot plate
            for sy in (1, -1):
                wf = hw - 0.60
                m.box((0.30, wf, 0.05), at=(s * (hx + 0.13), sy * (0.42 + wf / 2), 0.30), mat="dark")   # footboard
                for y in (0.46, 0.38 + wf):
                    m.box((0.05, 0.05, 0.14), at=(s * (hx + 0.02), sy * y, 0.28), origin='b')
        for sy in (1, -1):
            _end(m, sy * 0.72, sy * 0.98, zt - 0.34, zt - 0.16, s * hx, s, mat="glass", t=0.05)   # ditch light
            # step well: three treads between two stile plates
            xa, xb = hx - 0.10, hx - 0.68
            for i in range(3):
                z = 0.42 + i * (zt - 0.42) / 3
                m.box((xa - xb, 0.34, 0.04), at=(s * (xa + xb) / 2, sy * (hw - 0.17), z), mat="dark")
            for x in (xa - 0.02, xb + 0.02):
                m.box((0.04, 0.34, zt - 0.40), at=(s * x, sy * (hw - 0.17), 0.40), origin='b')
            # end handrail (gap in the middle for the gangway) and step grab iron
            xr = s * (hx - 0.10)
            m.handrail([(xr, sy * 0.38, deck_z), (xr, sy * (hw - 0.06), deck_z)], h=1.05, post_every=1.2)
            m.beam((s * (xb - 0.04), sy * (hw - 0.04), deck_z), (s * (xb - 0.04), sy * (hw - 0.04), deck_z + 1.05), 0.05,
                   mat="accent", up=(1, 0, 0))
    b.commit("frame", m)
    for s, e in ((1, "front"), (-1, "rear")):
        b.light("ditch_" + e, "head", at=(s * (hx + 0.12), 0, zt - 0.25), pitch=-5, yaw=0 if s > 0 else 180)
    b.socket("bogie_front", at=(c / 2, 0, pivot_z))
    b.socket("bogie_rear", at=(-c / 2, 0, pivot_z))
    b.socket("coupler_front", at=(hx, 0, CZ))
    b.socket("coupler_rear", at=(-hx, 0, CZ), rot=(0, 0, 180))
    b.socket("deck", at=(0, 0, deck_z))
    b.socket("deck_front", at=(hx, 0, deck_z))
    b.socket("deck_rear", at=(-hx, 0, deck_z))
    b.socket("tank", at=(0, 0, z0))


# ------------------------------------------------------------------------------------------------
@part("Hood.Loco", show=[{}, dict(length=8.6, height=2.15, width=1.9, deck_w=3.0, blister=False, wings=False),
                         dict(style='short', length=2.4)])
def hood_loco(b, length=14.0, style='long', height=None, width=None, deck_w=3.1, rails=True, blister=True,
              wings=True):
    """Diesel locomotive hood, to stand on the walkway deck of P.Frame.Loco.
    style 'long' : engine hood with chamfered roof.  From the cab end (+X) to the far end (-X): wider
                   auxiliary / electrical cabinet, dynamic-brake blister (flared grille box with a roof fan;
                   blister=False omits it), engine compartment with a row of tall access doors, roof hatch
                   and exhaust stack, then the radiator section with side intake grilles and roof fans.
                   wings=True gives the overhanging GE-style radiator 'wings'; wings=False a flush radiator
                   with a grille on the end face (switchers, EMD style).  Twin headlight on the far end.
    style 'short': low wide nose / short hood (GE / EMD wide-cab nose proportions) with a sloped front top, nose door, twin headlight, sand filler
                   hatches and a handbrake wheel.  The cab end is -X, the nose points +X.
    ORIGIN: centre of the bottom face (deck level).  A road loco uses a 'short' hood in front of the cab and a
    'long' hood behind it without rotating either; rotate 180 deg for other layouts.
    Extent: x +-length/2; y +-width/2 (aux cabinet +0.12, blister +0.18, wings to +-min(deck_w/2 - 0.05,
    width/2 + 0.45), handrails at +-(deck_w/2 - 0.06)); z 0..height (+0.2 fans / stack / wings).
    Parameters: length; style; height (None = 2.65 long, 1.50 short); width (None = 2.1 long, 2.5 short);
    deck_w (walkway width of the frame: positions the handrails); rails (walkway handrails along both
    deck edges on/off); blister; wings.
    The show configs are exactly the hoods of V.Loco.Diesel (default long + 2.4 m nose) and V.Loco.Shunter.
    Sockets: front (+length/2, 0, 0), back (-length/2, 0, 0), top (0, 0, height)."""
    if style not in ('long', 'short'):
        raise ValueError("P.Hood.Loco: style must be 'long' or 'short'")
    long_ = style == 'long'
    L = length
    H = height if height is not None else (2.65 if long_ else 1.50)
    Wd = width if width is not None else (2.1 if long_ else 2.5)
    hl, hw = L / 2, Wd / 2
    m = b.buf()
    if long_:
        ch = min(0.24, H * 0.1)
        m.extrude([(-hw, 0), (hw, 0), (hw, H - ch), (hw - ch, H), (-hw + ch, H), (-hw, H - ch)], L, plane='YZ')
        la = min(2.0, max(0.9, 0.13 * L))                     # auxiliary cabinet at the cab end
        lb = min(1.8, max(1.0, 0.12 * L)) if blister else 0.0
        lr = min(3.4, max(1.5, 0.22 * L))                     # radiator section at the far end
        m.box((la, Wd + 0.24, H - 0.02), at=(hl - la / 2, 0, 0), origin='b')
        for sy in (1, -1):
            for x in (hl - la * 0.5,):
                _side(m, x - 0.015, x + 0.015, 0.12, H - 0.45, sy * (hw + 0.12))
        if blister:
            xb = hl - la - lb / 2 - 0.05
            m.box((lb, Wd + 0.36, 0.80), at=(xb, 0, H - 0.72), origin='b', taper=(0.96, 0.86))
            for sy in (1, -1):
                _side(m, xb - lb / 2 + 0.12, xb + lb / 2 - 0.12, H - 0.62, H - 0.22, sy * (hw + 0.17), t=0.03)
            m.cyl(min(0.5, lb * 0.4), 0.10, axis='Z', at=(xb, 0, H + 0.12), mat="dark", segs=12)
        # radiator
        xr = -hl + lr / 2
        if wings:
            ww = min(deck_w / 2 - 0.05, hw + 0.45)
            m.extrude([(-ww, H + 0.08), (ww, H + 0.08), (ww, H - 0.24), (hw, H - 0.62), (-hw, H - 0.62),
                       (-ww, H - 0.24)], lr, plane='YZ', at=(xr, 0, 0))
            zf, rf = H + 0.08, min(0.72, hw * 0.66)
            for sy in (1, -1):
                _side(m, xr - lr / 2 + 0.1, xr + lr / 2 - 0.1, H - 0.22, H + 0.02, sy * ww, t=0.015)
        else:
            zf, rf = H, min(0.62, hw * 0.62)
            _end(m, -hw + 0.18, hw - 0.18, 0.35, H - 0.55, -hl, -1, t=0.03)                # end grille
        for sy in (1, -1):
            _side(m, xr - lr / 2 + 0.2, xr + lr / 2 - 0.15, 0.45, H - (0.72 if wings else 0.40), sy * hw, t=0.03)
        nf = 2 if lr > 4.2 * rf else 1
        for i in range(nf):
            xf = xr + (i - (nf - 1) / 2) * (lr / nf)
            m.cyl(rf + 0.05, 0.06, axis='Z', at=(xf, 0, zf + 0.03), mat="metal", segs=12)
            m.cyl(rf, 0.05, axis='Z', at=(xf, 0, zf + 0.08), mat="dark", segs=12)
        # engine compartment: doors, roof hatch, exhaust stack
        x0, x1 = -hl + lr + 0.12, hl - la - lb - (0.17 if blister else 0.08)
        if x1 - x0 > 1.0:
            nd = max(2, int(round((x1 - x0) / 0.85)))
            zd = min(H - ch - 0.30, 2.0)
            for sy in (1, -1):
                for i in range(nd + 1):
                    x = x0 + (x1 - x0) * i / nd
                    _side(m, x - 0.015, x + 0.015, 0.12, zd, sy * hw)
                _side(m, x0, x1, zd, zd + 0.03, sy * hw)
                _side(m, x0, x1, 0.09, 0.12, sy * hw)
            m.box((x1 - x0 - 0.2, Wd - 2 * ch - 0.16, 0.06), at=((x0 + x1) / 2, 0, H), origin='b')
            xs = x0 + (x1 - x0) * 0.40
            m.box((0.85, 0.50, 0.22), at=(xs, 0, H + 0.05), origin='b', mat="metal", taper=(0.8, 0.8))
            m.box((0.50, 0.26, 0.03), at=(xs, 0, H + 0.27), origin='b', mat="dark")
        # far end: twin headlight, door
        _end(m, -0.20, 0.20, H - 0.36, H - 0.18, -hl, -1, mat="glass", t=0.04)
        if wings:
            _end(m, -0.32, 0.32, 0.10, min(1.95, H - 0.75), -hl, -1, mat="dark", t=0.015)
    else:
        sl = min(0.45, L * 0.3)
        m.extrude([(-hl, 0), (hl, 0), (hl, H - 0.26), (hl - sl, H), (-hl, H)], Wd, plane='XZ')
        _end(m, -0.34, 0.34, 0.08, H - 0.42, hl, 1, mat="dark", t=0.015)                   # nose door
        _end(m, -0.22, 0.22, H - 0.36, H - 0.30 + 0.12, hl, 1, mat="glass", t=0.05)        # twin headlight
        for sy in (1, -1):
            _side(m, hl - sl - 0.55, hl - sl - 0.20, H - 0.42, H - 0.12, sy * hw, t=0.03)  # sand filler
            if L > 2.6:
                nd = max(2, int(round((L - sl - 0.9) / 0.85)))
                for i in range(nd + 1):
                    x = -hl + 0.15 + (L - sl - 0.9) * i / nd
                    _side(m, x - 0.015, x + 0.015, 0.12, H - 0.25, sy * hw)
        m.tube((-hl + 0.45, hw - 0.02, H * 0.62), (-hl + 0.45, hw + 0.06, H * 0.62), 0.22, mat="dark", segs=10)
    if rails and deck_w / 2 - 0.06 > hw + 0.25:
        yr = deck_w / 2 - 0.06
        for sy in (1, -1):
            m.handrail([(-hl, sy * yr, 0), (hl, sy * yr, 0)], h=1.05, post_every=1.8)
    b.commit("hood", m)
    s = -1 if style == 'long' else 1
    b.light("head", "beam", at=(s * (hl + 0.1), 0, H - 0.27), pitch=-7, yaw=0 if s > 0 else 180)
    b.socket("front", at=(hl, 0, 0))
    b.socket("back", at=(-hl, 0, 0))
    b.socket("top", at=(0, 0, H))


# ------------------------------------------------------------------------------------------------
# wagon bodies / underframes
# ------------------------------------------------------------------------------------------------
@part("Body.Gondola.Rail", show=[{}, dict(length=12.0, height=2.0, width=3.0)])
def body_gondola_rail(b, length=9.4, width=3.2, height=2.6):
    """Rotary-dump ore gondola body ("ore car" of Pilbara / heavy-haul iron-ore railways; longer and lower =
    coal gondola): a plain rectangular open tub nearly the full length of the wagon with vertical ends, side
    sheets with exterior posts and a heavy top chord, a floor that is flat over the bogies and drops into a
    trough ("bathtub") between them, straight side sills, centre sill, bolsters and headstocks, short end
    sills with a handbrake wheel at the rear.  No discharge doors, bays or end platforms (it is emptied by
    being turned over in a rotary dumper).  Hollow, open top.  Bogies and couplers are separate.
    ORIGIN: bottom centre at wagon DECK level (place at z = STD RAIL_DECK_Z above rail), like
    P.Body.Hopper.Rail.
    EXTENT: x +-length/2 (tub +-(length/2 - 0.30)), y +-width/2, z -0.60 (trough keel; corner steps -0.68) .. height.
    Parameters: length (over headstocks; default 9.4 = 10.5 m over coupler faces); width; height (rim above
    deck level; default 2.6 = 3.7 m above rail).  The trough needs length >= 7.
    Bogie centres are 1.45 m in from each end; the floor over the bogies is at z=+0.05 and the trough
    (z=-0.45) occupies |x| < length/2 - 3.0, clear of the wheels of a STD freight bogie.
    SOCKETS: bogie_f / bogie_r (underside of the bolster centre = A.Bogie.Rail 'pivot' height when the body
    is at RAIL_DECK_Z), coupler_f / coupler_r (headstock face at STD COUPLER_Z relative to rail; rear rotated
    180), load (centre of the trough floor), top (rim centre; inside the rim the tub is
    (length - 0.72) x (width - 0.28) - e.g. P.Load.Heap(length - 0.8, width - 0.3, 0.8, skirt=0.1) at
    top - 0.3 reads as a wagon heaped to the rim)."""
    L, W, H = length, width, height
    hx, hw = L / 2, W / 2
    t = 0.06
    xe = hx - 0.30                           # outer face of the end sheets
    yw = hw - 0.08                           # outer face of the side sheets
    zf = 0.05                                # floor top over the bogies
    trough = hx - 3.0 > 0.5
    xs0, xs1, zt = (hx - 2.5, hx - 3.0, -0.45) if trough else (0.2, 0.1, zf)
    pz = STD["RAIL_DECK_Z"] - 0.74           # bolster centre below deck level (freight bogie pivot)
    m = b.buf()

    def zb(x):                               # underside of the tub at x
        ax = abs(x)
        if ax >= xs0:
            return zf - 0.05
        if ax <= xs1:
            return zt - 0.05
        return zt - 0.05 + (zf - zt) * (ax - xs1) / (xs0 - xs1)
    under = [(xe, zf - 0.05), (xs0, zf - 0.05), (xs1, zt - 0.05), (-xs1, zt - 0.05), (-xs0, zf - 0.05),
             (-xe, zf - 0.05)]
    for sy in (1, -1):
        m.extrude([(-xe, H), (xe, H)] + under, t, plane='XZ', at=(0, sy * (yw - t / 2), 0))        # side sheet
        m.box((2 * xe + 0.08, 0.16, 0.15), at=(0, sy * (hw - 0.08), H - 0.15), origin='b')          # top chord
        m.box((L, 0.12, 0.30), at=(0, sy * (hw - 0.06), -0.30), origin='b')                         # side sill
    m.extrude([(-xe, zf), (-xs0, zf), (-xs1, zt), (xs1, zt), (xs0, zf), (xe, zf)] + under, 2 * (yw - t), plane='XZ',
              mat="dark")                                                                           # floor
    npost = max(5, int(round(2 * xe / 1.25)))
    for i in range(npost + 1):
        x = -xe + 0.06 + (2 * xe - 0.12) * i / npost
        z0 = zb(x)
        for sy in (1, -1):
            m.box((0.12, 0.08, H - 0.15 - z0), at=(x, sy * (hw - 0.04), z0), origin='b')            # side posts
    for s in (1, -1):
        m.box((t, 2 * yw, H - zf + 0.05), at=(s * (xe - t / 2), 0, zf - 0.05), origin='b')          # end sheet
        m.box((0.14, W, 0.15), at=(s * (xe - 0.03), 0, H - 0.15), origin='b')                       # end top chord
        for y in (-0.62, 0.62):
            m.box((0.08, 0.12, H - 0.15), at=(s * (xe + 0.04), y, 0), origin='b')                   # end posts
        m.box((0.07, 2 * yw, 0.10), at=(s * (xe + 0.035), 0, H * 0.45), origin='b')                 # end stiffener
        m.box((0.16, W, 0.30), at=(s * (hx - 0.08), 0, -0.30), origin='b')                          # headstock
        m.box((hx - xe + 0.1, W - 0.2, 0.05), at=(s * (hx + xe - 0.1) / 2, 0, -0.05), origin='b', mat="dark")
        m.box((0.50, 0.42, 0.30), at=(s * (hx - 0.25), 0, STD["COUPLER_Z"] - STD["RAIL_DECK_Z"]), mat="metal")
        xb = s * (hx - 1.45)
        m.box((0.5, W - 0.1, 0.13), at=(xb, 0, -0.13), origin='b')                                  # body bolster
        m.box((0.5, 1.4, pz - 0.13), at=(xb, 0, -pz), origin='b')
        m.cyl(0.22, 0.05, axis='Z', at=(xb, 0, -pz + 0.025), mat="metal", segs=10)                  # centre plate
        for sy in (1, -1):                                                                          # corner steps
            m.box((0.06, 0.34, 0.04), at=(s * (hx - 0.10), sy * (hw - 0.22), -0.66), mat="dark")
            for dy in (0.07, 0.37):
                m.box((0.04, 0.04, 0.36), at=(s * (hx - 0.10), sy * (hw - dy), -0.66), origin='b', mat="dark")
    if trough:                                                                                      # centre sill
        for s in (1, -1):
            m.box((hx - 0.05 - xs0, 0.5, 0.30), at=(s * (hx - 0.05 + xs0) / 2, 0, -0.30), origin='b')
        m.box((2 * xs1, 0.5, 0.10), at=(0, 0, zt - 0.15), origin='b')
    else:
        m.box((L - 0.1, 0.5, 0.30), at=(0, 0, -0.30), origin='b')
    # handbrake wheel + air reservoir at the rear end
    m.tube((-xe - 0.08, 0.95, H * 0.30), (-xe - 0.14, 0.95, H * 0.30), 0.22, mat="dark", segs=10)
    m.box((0.05, 0.08, H * 0.30), at=(-xe - 0.05, 0.95, 0), origin='b', mat="dark")
    b.commit("gondola", m)
    cz = STD["COUPLER_Z"] - STD["RAIL_DECK_Z"]
    b.socket("bogie_f", at=(hx - 1.45, 0, -pz))
    b.socket("bogie_r", at=(-hx + 1.45, 0, -pz))
    b.socket("coupler_f", at=(hx, 0, cz))
    b.socket("coupler_r", at=(-hx, 0, cz), rot=(0, 0, 180))
    b.socket("load", at=(0, 0, zt))
    b.socket("top", at=(0, 0, H))


@part("Underframe.Well", show=[{}, dict(length=12.2, width=2.9)])
def underframe_well(b, length=18.4, end=3.0, width=3.1, pivot_z=0.74):
    """Double-stack WELL-car underframe (stand-alone 40 ft well car, Trinity / Gunderson / Thrall type:
    64 ft = 19.5 m over coupler faces): deep side sills with a heavy top chord, a low floor between the
    bogies with vertical end bulkheads, corner locating stubs and flared container guides at the four well
    corners, and SHORT end platforms that only just cover the bogies (centre sill, bolster, headstock with
    draft-gear pocket, corner steps, handbrake wheel).  Bogies and couplers are separate parts.
    Unlike P.Underframe.Wagon(style='well') (fixed 3.6 m platforms, bogie 1.9 m in) the platform length is
    a parameter and the bogies sit 1.45 m from the headstocks.
    ORIGIN: centre of the wagon, z=0 at TOP OF RAIL.
    EXTENT: x +-length/2, y +-width/2, z 0.20 (cross bearers; well floor underside 0.28) .. STD RAIL_DECK_Z
    (1.10; container guides +0.30).
    Parameters: length (over headstocks); end (platform length per end, >= 3.0 for a STD freight bogie;
    clear well = length - 2 * end: default 12.4 m = 40 ft, length=12.2 -> 6.2 m = 20 ft); width (>= 2.9;
    clear inside = width - 0.32); pivot_z (bogie centre-pivot height = A.Bogie.Rail 'pivot').
    SOCKETS (same names as P.Underframe.Wagon): bogie_front / bogie_rear (x = +-(length/2 - 1.45), z =
    pivot_z), coupler_front / coupler_rear (headstock face at STD COUPLER_Z; rear rotated 180), deck (centre
    of the well floor top, z=0.33), deck_front / deck_rear (well ends at floor level)."""
    if end < 3.0 - 1e-6:
        raise ValueError("P.Underframe.Well: end must be >= 3.0 (bogie between headstock and well bulkhead)")
    if width < 2.9 - 1e-6:
        raise ValueError("P.Underframe.Well: width must be >= 2.9 (an ISO container must fit the well)")
    L, W = length, width
    hx, hw = L / 2, W / 2
    wx = hx - end                            # half length of the clear well
    if wx < 1.0:
        raise ValueError("P.Underframe.Well: length must be >= 2 * end + 2")
    xb = hx - 1.45
    DZ, CZ = STD["RAIL_DECK_Z"], STD["COUPLER_Z"]
    T = DZ - 0.05
    fz, ft = 0.28, 0.33
    zl = 0.70                                # underside of the side sills over the bogies
    m = b.buf()
    sl = min(0.8, end - 2.0)
    for s in (1, -1):
        m.extrude([(hx, DZ), (-hx, DZ), (-hx, zl), (-wx - 0.1 - sl, zl), (-wx - 0.1, fz), (wx + 0.1, fz),
                   (wx + 0.1 + sl, zl), (hx, zl)], 0.14, plane='XZ', at=(0, s * (hw - 0.09), 0))     # side sill
        m.box((L, 0.24, 0.09), at=(0, s * (hw - 0.12), DZ - 0.09), origin='b')                       # top chord
        m.box((2 * wx + 0.2, 0.20, 0.10), at=(0, s * (hw - 0.10), fz), origin='b')                   # bottom chord
        for x in _seq(-wx, wx, 2.0):                                                                 # side posts
            m.box((0.10, 0.04, DZ - fz - 0.19), at=(x, s * (hw - 0.02), fz + 0.10), origin='b')
    m.box((2 * wx, W - 0.2, 0.05), at=(0, 0, fz), origin='b', mat="dark")                            # well floor
    for x in _seq(-wx, wx, 1.5):
        m.box((0.10, W - 0.2, 0.10), at=(x, 0, fz - 0.08), origin='b')                               # cross bearers
    pzc = min(pivot_z, T - 0.10)
    bol = [(-hw + 0.1, T), (hw - 0.1, T), (hw - 0.1, 0.97), (0.80, 0.97), (0.72, pzc), (-0.72, pzc), (-0.80, 0.97),
           (-hw + 0.1, 0.97)]
    for s in (1, -1):
        m.box((0.10, W - 0.3, DZ - fz), at=(s * (wx + 0.05), 0, fz), origin='b')                     # well bulkhead
        m.box((end - 0.10, W - 0.2, 0.06), at=(s * (hx + wx + 0.10) / 2, 0, T - 0.01), origin='b', mat="dark")
        m.box((end - 0.2, 0.5, T - pzc), at=(s * (hx + wx) / 2, 0, pzc), origin='b')                 # centre sill
        m.extrude(bol, 0.55, plane='YZ', at=(s * xb, 0, 0))                                          # bolster
        m.cyl(0.22, 0.06, axis='Z', at=(s * xb, 0, pzc + 0.03), mat="metal", segs=10)
        m.box((0.12, W, T - zl), at=(s * (hx - 0.06), 0, zl), origin='b')                            # headstock
        m.box((0.50, 0.42, 0.30), at=(s * (hx - 0.25), 0, CZ), mat="metal")                          # draft gear
        for sy in (1, -1):
            m.box((0.06, 0.34, 0.04), at=(s * (hx - 0.10), sy * (hw - 0.22), 0.42), mat="dark")      # corner step
            for dy in (0.07, 0.37):
                m.box((0.04, 0.04, zl - 0.40), at=(s * (hx - 0.10), sy * (hw - dy), 0.42), origin='b', mat="dark")
            # flared container guide at the well corner
            m.box((0.55, 0.16, 0.30), at=(s * (wx - 0.32), sy * (hw - 0.08), DZ), origin='b', mat="accent",
                  taper=(0.8, 0.5))
    cw = STD["CONT_W"]
    fit = [l for l in (STD["CONT_L40"], STD["CONT_L20"]) if l <= 2 * wx - 0.1]
    if fit:
        for sx in (1, -1):
            for sy in (1, -1):
                m.box((0.10, 0.10, 0.06), at=(sx * (fit[0] / 2 - 0.10), sy * (cw / 2 - 0.085), ft), origin='b',
                      mat="metal")
    m.tube((-hx + 0.02, hw - 0.5, 0.80), (-hx - 0.06, hw - 0.5, 0.80), 0.18, mat="dark", segs=10)   # handbrake
    b.commit("underframe", m)
    b.socket("bogie_front", at=(xb, 0, pivot_z))
    b.socket("bogie_rear", at=(-xb, 0, pivot_z))
    b.socket("coupler_front", at=(hx, 0, CZ))
    b.socket("coupler_rear", at=(-hx, 0, CZ), rot=(0, 0, 180))
    b.socket("deck", at=(0, 0, ft))
    b.socket("deck_front", at=(wx, 0, ft))
    b.socket("deck_rear", at=(-wx, 0, ft))


def _seq(a, c, step):
    """Evenly spaced positions from a to c inclusive, about `step` apart."""
    n = max(1, int(round((c - a) / step)))
    return [a + (c - a) * i / n for i in range(n + 1)]
