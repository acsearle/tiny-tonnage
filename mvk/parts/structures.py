"""Structural steel, crane and access parts: lattice booms, box girders, portal legs, masts, machinery
houses, counterweights, slew rings, winches, sheaves, hook blocks, container spreaders, crane trolleys,
stairs, ladders, walkways.  The kit that bucket-wheel excavators, stacker-reclaimers, ship loaders,
ship-to-shore cranes, straddle carriers and rope shovels are assembled from.

These machines are 30-150 m long, so detail is deliberately coarse (0.3-0.5 m)."""
from math import sin, cos, pi, radians, hypot
from mvk.core import part, STD


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


# ----------------------------------------------------------------------------------------------
# booms / girders / legs / masts
# ----------------------------------------------------------------------------------------------
@part("Boom.Lattice", show=[{}, dict(length=45, w0=3.2, h0=3.6, w1=1.8, h1=1.8, align='bottom', tip='frame'),
                            dict(length=18, w0=1.6, h0=1.6, w1=0.8, h1=0.8, section='tri')])
def boom_lattice(b, length=30.0, w0=2.5, h0=2.5, w1=1.2, h1=1.2, section='box', deck=False,
                 align='centre', tip='lug'):
    """Lattice (truss) boom with foot lugs and a tip end.
    ORIGIN: foot pivot pin centre (pin axis along Y).  Extends +X to x=length.
    Extent: x 0..length, y +-(w0/2+0.2), z about +-h0/2.
    Params: length; w0 x h0 = section at the foot, w1 x h1 = section at the tip; section 'box' (4 chords)
      or 'tri' (2 bottom chords + 1 top chord); deck = floor plate between the bottom chords;
      align 'centre' (symmetric taper), 'bottom' (bottom chords straight and level at z=-h0/2) or 'top'
      (top chords straight at z=+h0/2);  tip 'lug' (chords converge to a head pin at x=length) or 'frame'
      (open rectangular / triangular end frame at x=length, e.g. for a conveyor running out of the end).
      Chords are clamp(0.08 h0, 0.18, 0.40) square, braces 0.65 of that (stout, so they read at game scale).
    Sockets: foot (origin), tip (head pin / centre of end frame), top_mid (stay attachment on the top chord
      at 55 % length), top_tip (top chord at the tip), top_foot, bottom_tip."""
    L = float(length)
    foot = min(max(1.0, 0.9 * h0), 0.2 * L)
    tipl = min(max(0.6, 0.8 * h1), 0.1 * L) if tip == 'lug' else 0.0

    def zc(h):
        return {'centre': 0.0, 'bottom': (h - h0) / 2, 'top': (h0 - h) / 2}[align]
    # members are deliberately stout (the giants' 0.3-0.5 m detail level) so the lattice reads at 0.1 m/px
    chord = _clamp(0.08 * h0, 0.18, 0.40)
    brace = max(0.12, 0.65 * chord)
    zt = zc(h1)
    m = b.buf()
    bays = max(2, int(round((L - tipl - foot) / max(0.8, 1.3 * (h0 + h1) / 2))))
    m.truss((foot, 0, 0), (L - tipl, 0, zt), w0, h0, w1, h1, chord=chord, brace=brace, section=section,
            deck=deck, bays=bays)
    # foot lugs: chords converge on the pivot pin
    if section == 'tri':
        fc = [(foot, -w0 / 2, -h0 / 2), (foot, w0 / 2, -h0 / 2), (foot, 0, h0 / 2), (foot, 0, h0 / 2)]
        tc = [(L - tipl, -w1 / 2, zt - h1 / 2), (L - tipl, w1 / 2, zt - h1 / 2), (L - tipl, 0, zt + h1 / 2),
              (L - tipl, 0, zt + h1 / 2)]
        sides = (-1, 1, -1, 1)
    else:
        fc = [(foot, sy * w0 / 2, sz * h0 / 2) for sy in (-1, 1) for sz in (-1, 1)]
        tc = [(L - tipl, sy * w1 / 2, zt + sz * h1 / 2) for sy in (-1, 1) for sz in (-1, 1)]
        sides = (-1, -1, 1, 1)
    for c, sy in zip(fc, sides):
        m.beam(c, (0, sy * w0 / 2, 0), chord * 1.1, chord * 1.4, up=(0, 1, 0))
    m.tube((0, -w0 / 2 - 0.2, 0), (0, w0 / 2 + 0.2, 0), chord * 0.7, mat="metal")
    for sy in (-1, 1):
        m.cyl(chord * 1.8, chord * 1.2, axis='Y', at=(0, sy * w0 / 2, 0), mat="body", segs=10)
    if tip == 'lug':
        for c, sy in zip(tc, sides):
            m.beam(c, (L, sy * w1 / 2, zt), chord * 1.0, chord * 1.2, up=(0, 1, 0))
        m.tube((L, -w1 / 2 - 0.15, zt), (L, w1 / 2 + 0.15, zt), chord * 0.6, mat="metal")
        m.cyl(max(0.3, h1 * 0.3), min(0.2, w1 * 0.2), axis='Y', at=(L, 0, zt), mat="metal", segs=12)
    else:
        # heavier closing frame
        if section == 'box':
            for k in range(4):
                p, q = tc[(0, 1, 3, 2)[k]], tc[(1, 3, 2, 0)[k]]
                m.beam(p, q, chord * 1.2, chord * 1.2, up=(1, 0, 0))
        else:
            for p, q in ((tc[0], tc[1]), (tc[1], tc[2]), (tc[2], tc[0])):
                m.beam(p, q, chord * 1.2, chord * 1.2, up=(1, 0, 0))
    b.commit("truss", m)
    hm = h0 + (h1 - h0) * 0.55
    b.socket("foot", at=(0, 0, 0))
    b.socket("tip", at=(L, 0, zt))
    b.socket("top_mid", at=(foot + (L - tipl - foot) * 0.55, 0, zc(hm) + hm / 2))
    b.socket("top_tip", at=(L - tipl, 0, zt + h1 / 2))
    b.socket("bottom_tip", at=(L - tipl, 0, zt - h1 / 2))
    b.socket("top_foot", at=(foot, 0, h0 / 2))


@part("Girder.Box", show=[{}, dict(length=40, w=1.6, h=2.4), dict(length=10, w=0.8, h=1.0, walkway=False, ends='lug')])
def girder_box(b, length=20.0, w=1.2, h=1.8, walkway=True, ribs=True, walk_side='left', ends='plain'):
    """Welded plate box girder with flanges, external diaphragm ribs and an optional walkway + handrail
    bracketed off one side level with the top flange.  Crane booms, portal beams, sill beams.
    ORIGIN: centre of the end face at x=0; extends +X to x=length.
    Extent: x 0..length (ends='lug': -0.45 h .. length), y +-w/2 (+1.0 m on the walkway side),
      z +-h/2 (+1.1 handrail).
    Params: length, w (width), h (depth), walkway, ribs, walk_side 'left' (+Y) | 'right' (-Y) (use one of
      each for the two girders of a twin-girder boom), ends 'plain' | 'lug' (twin hinge lugs + pin at the
      x=0 end, pin centre at (-0.25 h, 0, 0): STS boom hinge, luffing girders).
    Sockets: start, end (end-face centres), top_mid, top_start, top_end, bottom_mid, walk_start, walk_end
      (walkway deck centre at each end; only with walkway), hinge (pin centre; only with ends='lug')."""
    L = float(length)
    m = b.buf()
    m.box((L, w, h), at=(L / 2, 0, 0))
    fl = 0.07
    for sz in (-1, 1):
        m.box((L, w + 0.2, fl), at=(L / 2, 0, sz * (h / 2 + fl / 2 - 0.01)))
    for x in (0.06, L - 0.06):
        m.box((0.12, w + 0.2, h + 2 * fl), at=(x, 0, 0))
    if ribs:
        n = max(1, int(round(L / max(2.0, 1.3 * h))))
        for i in range(1, n):
            m.box((0.08, w + 0.16, h), at=(L * i / n, 0, 0))
    wy = w / 2 + 0.1
    sd = -1 if walk_side == 'right' else 1
    if ends == 'lug':
        px, lr = -0.25 * h, _clamp(0.2 * h, 0.2, 0.5)
        for s in (-1, 1):
            m.extrude([(0.0, -0.42 * h), (0.0, 0.42 * h), (px, lr), (px - lr, 0.0), (px, -lr)], 0.12, plane='XZ',
                      at=(0, s * (w / 2 - 0.06), 0))
        m.tube((px, -w / 2 - 0.12, 0), (px, w / 2 + 0.12, 0), lr * 0.45, mat="metal")
        b.socket("hinge", at=(px, 0, 0))
    if walkway:
        zt = h / 2 + fl
        m.box((L - 0.4, 0.85, 0.05), at=(L / 2, sd * (wy + 0.425), zt - 0.025), mat="metal")
        m.box((L - 0.4, 0.04, 0.15), at=(L / 2, sd * (wy + 0.85), zt + 0.05), mat="metal")
        n = max(1, int(round(L / 3.0)))
        zf = max(-h / 2, zt - 0.75)
        for i in range(n + 1):
            x = 0.3 + (L - 0.6) * i / n
            m.beam((x, sd * w / 2, zf), (x, sd * (wy + 0.82), zt - 0.06), 0.06, 0.08, up=(1, 0, 0))
        m.handrail([(0.2, sd * wy, zt), (0.2, sd * (wy + 0.85), zt), (L - 0.2, sd * (wy + 0.85), zt),
                    (L - 0.2, sd * wy, zt)], post_every=2.5)
        b.socket("walk_start", at=(0.2, sd * (wy + 0.425), zt))
        b.socket("walk_end", at=(L - 0.2, sd * (wy + 0.425), zt))
    b.commit("girder", m)
    b.socket("start", at=(0, 0, 0))
    b.socket("end", at=(L, 0, 0))
    b.socket("top_mid", at=(L / 2, 0, h / 2 + fl))
    b.socket("top_start", at=(0, 0, h / 2 + fl))
    b.socket("top_end", at=(L, 0, h / 2 + fl))
    b.socket("bottom_mid", at=(L / 2, 0, -h / 2 - fl))


CRANE_BOGIE_PIVOT_Z = {0: 0.0, 2: 1.2, 4: 1.6, 8: 2.1}     # = A.Bogie.CraneRail 'pivot' socket heights


@part("Leg.Portal", show=[{}, dict(height=30, spread=18, top_spread=5, w=1.6, bogie_wheels=8),
                          dict(height=12, spread=8, w=0.9, bogie_wheels=0, brace=False)])
def leg_portal(b, height=20.0, spread=14.0, w=1.4, top_spread=None, bogie_wheels=4, sill_z=None, brace=True):
    """Portal / gantry leg pair in the XZ plane: sill beam at the bottom with a pin lug under each end
    (bogies hang there), two box-section legs with diaphragm bands, cap beam on top.  Vertical legs by
    default; top_spread < spread gives an A-frame.
    ORIGIN: ground (= crane rail top), centre of the frame.  The sill beam runs along X.
    Extent: x +-(spread/2 + 1.1 w), y +-0.63 w, z pin height..height.
    Params: height (ground to top of cap beam), spread (leg centre distance at the sill = bogie pin
      distance), w (leg section), top_spread (leg centre distance at the cap; None = spread),
      bogie_wheels 0 | 2 | 4 | 8 (which A.Bogie.CraneRail goes under each end: sets the pin height to that
      bogie's 'pivot' socket, 1.2 / 1.6 / 2.1 m; 0 = no bogies, sill sits on the ground, no lugs),
      sill_z (underside of the sill beam above ground; None = pin height + 0.4, or 0 without bogies),
      brace (knee braces under the cap).
    Sockets: bogie_a (-X end) / bogie_b (+X end): the PIN CENTRE under the sill end - attach
      A.Bogie.CraneRail by its 'pivot' socket (at ground level when bogie_wheels=0); sill_mid (top of
      sill), cap (top centre), top_a (-X leg top), top_b (+X leg top), mid_a / mid_b (leg centres at half
      height)."""
    H = float(height)
    ts = spread if top_spread is None else top_spread
    zp = CRANE_BOGIE_PIVOT_Z[int(bogie_wheels)]
    if sill_z is None:
        sill_z = zp + 0.4 if bogie_wheels else 0.0
    sh = max(0.8, 1.1 * w)
    ch = max(0.7, 1.0 * w)
    m = b.buf()
    m.box((spread + 2.2 * w, 1.1 * w, sh), at=(0, 0, sill_z), origin='b')
    m.box((spread + 2.2 * w + 0.1, 1.1 * w + 0.16, 0.07), at=(0, 0, sill_z + sh), origin='b')
    m.box((spread + 2.2 * w + 0.1, 1.1 * w + 0.16, 0.07), at=(0, 0, sill_z - 0.02), origin='b')
    nr = max(2, int(round(spread / 3.5)))
    for i in range(nr + 1):
        m.box((0.08, 1.1 * w + 0.14, sh), at=(-spread / 2 + spread * i / nr, 0, sill_z), origin='b')
    for s in (-1, 1):                                  # sill end plates
        m.box((0.12, 1.1 * w + 0.16, sh + 0.1), at=(s * (spread / 2 + 1.1 * w - 0.06), 0, sill_z - 0.02), origin='b')
    m.box((ts + 1.6 * w, w, ch), at=(0, 0, H - ch), origin='b')
    m.box((ts + 1.6 * w + 0.1, w + 0.16, 0.07), at=(0, 0, H - 0.05), origin='b')
    z0, z1 = sill_z + sh, H - ch
    for s in (-1, 1):
        p0 = (s * spread / 2, 0, z0 - 0.3)
        p1 = (s * ts / 2, 0, z1 + 0.3)
        m.beam(p0, p1, w, 0.9 * w, up=(0, 1, 0))
        m.box((1.25 * w, 1.1 * w + 0.1, 0.12), at=(s * spread / 2, 0, z0), origin='b')
        # diaphragm bands up the leg, square to the leg axis
        dx, dz = s * (ts - spread) / 2, z1 - z0
        ln = hypot(dx, dz)
        ux, uz = dx / ln, dz / ln
        nb = max(1, int(round(dz / 6.0)))
        for i in range(1, nb + 1):
            t = i / (nb + 0.5)
            x, z = s * spread / 2 + dx * t, z0 + dz * t
            m.beam((x - ux * 0.05, 0, z - uz * 0.05), (x + ux * 0.05, 0, z + uz * 0.05), w + 0.12, 0.9 * w + 0.12,
                   up=(0, 1, 0))
        if brace:
            k = min(0.22 * (z1 - z0), 0.42 * ts)
            t = 1 - k / (z1 - z0)
            xl = s * (spread / 2 + (ts / 2 - spread / 2) * t)
            m.beam((xl, 0, z0 + (z1 - z0) * t), (s * (ts / 2 - k), 0, z1 + 0.1), 0.5 * w, 0.5 * w, up=(0, 1, 0))
        if bogie_wheels and sill_z - zp > 0.15:        # twin pin lugs under the sill end, straddling the bogie lug
            x = s * spread / 2
            for sy in (-1, 1):
                m.extrude([(x - 0.42, sill_z), (x + 0.42, sill_z), (x + 0.2, zp - 0.13), (x - 0.2, zp - 0.13)], 0.1,
                          plane='XZ', at=(0, sy * 0.2, 0))
            m.cyl(0.12, 0.62, axis='Y', at=(x, 0, zp), mat="metal", segs=8)
    b.commit("frame", m)
    b.socket("bogie_a", at=(-spread / 2, 0, zp if bogie_wheels else sill_z))
    b.socket("bogie_b", at=(spread / 2, 0, zp if bogie_wheels else sill_z))
    b.socket("sill_mid", at=(0, 0, sill_z + sh))
    b.socket("cap", at=(0, 0, H))
    b.socket("top_a", at=(-ts / 2, 0, H))
    b.socket("top_b", at=(ts / 2, 0, H))
    zm = (z0 + z1) / 2
    b.socket("mid_a", at=(-(spread + ts) / 4, 0, zm))
    b.socket("mid_b", at=((spread + ts) / 4, 0, zm))


@part("Mast.AFrame", show=[{}, dict(height=24, base=9, width=6, apex_x=-2.0, w=0.7),
                           dict(height=7, base=5, width=2.4, w=0.3)])
def mast_aframe(b, height=15.0, base=8.0, width=4.0, apex_x=0.0, w=0.5):
    """A-frame / pylon mast: two side A-frames (front leg + back leg) leaning together to an apex sheave
    block, with cross ties and X-bracing between them.  Carries boom stays / hoist ropes on BWEs,
    stackers, rope shovels, STS crane apexes.
    ORIGIN: centre of the base rectangle (z=0 = the deck the feet stand on).
    Extent: x +-base/2, y +-(width/2 + w), z 0..height + sheave radius.
    Params: height (base to apex pin), base (front-to-back foot distance), width (left-right foot distance),
      apex_x (x offset of the apex; negative = leaning back), w (leg section).
    Sockets: apex (sheave pin centre), foot (origin), foot_front, foot_rear, stay_front / stay_rear (rope
      tangent points on the apex sheaves)."""
    H = float(height)
    wt = min(width, max(1.0, 0.3 * width))            # the two side frames converge towards the apex
    sd = _clamp(0.07 * H, 0.5, 1.6)                   # apex sheave diameter
    m = b.buf()
    apexes = {}
    for s in (-1, 1):
        ap = (apex_x, s * wt / 2, H)
        apexes[s] = ap
        for fx in (base / 2, -base / 2):
            m.beam((fx, s * width / 2, 0), ap, w, w, up=(0, 1, 0))
            m.box((1.8 * w, 1.8 * w, 0.12), at=(fx, s * width / 2, 0), origin='b')
        # A crossbar
        t = 0.45
        pf = (base / 2 + (apex_x - base / 2) * t, s * (width / 2 + (wt / 2 - width / 2) * t), H * t)
        pr = (-base / 2 + (apex_x + base / 2) * t, s * (width / 2 + (wt / 2 - width / 2) * t), H * t)
        m.beam(pf, pr, 0.6 * w, 0.6 * w)
    # ties between the two side frames
    def pt(fx, s, t):
        return (fx + (apex_x - fx) * t, s * (width / 2 + (wt / 2 - width / 2) * t), H * t)
    levels = [0.0, 0.45, 0.8] if H > 9 else [0.0, 0.6]
    for fx in (base / 2, -base / 2):
        for t in levels[1:]:
            m.beam(pt(fx, -1, t), pt(fx, 1, t), 0.5 * w, 0.5 * w)
    for a, c in zip(levels[:-1], levels[1:]):          # X-bracing on the rear leg pair
        m.beam(pt(-base / 2, -1, a), pt(-base / 2, 1, c), 0.3 * w, 0.3 * w)
        m.beam(pt(-base / 2, 1, a), pt(-base / 2, -1, c), 0.3 * w, 0.3 * w)
    # apex head: cross box + sheaves
    m.box((1.6 * w, wt + 1.2 * w, 1.4 * w), at=(apex_x, 0, H))
    ns = 2 if wt < 1.6 else 3
    for i in range(ns):
        y = (i - (ns - 1) / 2) * min(0.5, wt / ns)
        m.lathe([(sd / 2, -0.07), (sd / 2 * 0.9, 0), (sd / 2, 0.07)], axis='Y', at=(apex_x, y, H + 0.25 * w),
                mat="metal", segs=14)
    m.tube((apex_x, -wt / 2 - 0.7 * w, H + 0.25 * w), (apex_x, wt / 2 + 0.7 * w, H + 0.25 * w), 0.1, mat="metal")
    b.commit("mast", m)
    b.socket("apex", at=(apex_x, 0, H + 0.25 * w))
    b.socket("stay_front", at=(apex_x + sd / 2, 0, H + 0.25 * w))
    b.socket("stay_rear", at=(apex_x - sd / 2, 0, H + 0.25 * w))
    b.socket("foot", at=(0, 0, 0))
    b.socket("foot_front", at=(base / 2, 0, 0))
    b.socket("foot_rear", at=(-base / 2, 0, 0))


# ----------------------------------------------------------------------------------------------
# machinery house, counterweight, slew ring
# ----------------------------------------------------------------------------------------------
@part("House.Machinery", show=[{}, dict(length=4.5, width=2.8, height=1.6, platform=False),
                               dict(length=12, width=8, height=6)])
def house_machinery(b, length=8.0, width=4.0, height=3.2, platform=True, roof='metal'):
    """Machinery house: sheet-steel walls with louvre panels and doors, shallow pitched roof (ridge along
    X) with hatches and vent stacks, access platform with handrail along the +Y side.
    Below height 2.4 m it becomes an ENGINE HOOD: no personnel doors or windows, alternating louvre and
    access panels, radiator grille across the rear (-X), nearly flat roof with flush hatches, one slim
    exhaust stack (<= 0.6 m).
    Sized from an excavator engine house (4.5 x 2.8 x 1.6, platform=False) through a rope-shovel house
    (12 x 8 x 6) to crane / BWE machinery houses.
    ORIGIN: centre of the floor (z=0 = underside).
    Extent: x +-length/2, y +-width/2 (+0.95 m platform on +Y), z 0..height (+ stacks ~0.8 m; hood sizes + <= 0.6 m).
    Params: length, width, height (floor to ridge), platform, roof (material of the roof sheets).
    Sockets: floor (origin), roof (ridge centre), front (+X wall base), rear, front_l, front_r (front
      corners at floor level, for hanging a cab), platform_front (front end of the platform deck)."""
    L, W, H = float(length), float(width), float(height)
    low = H < 2.4                                     # engine-hood sized: no doors / windows / tall stacks
    rise = min(0.5, (0.03 if low else 0.07) * W)
    eave = H - rise
    m = b.buf()
    m.box((L + 0.08, W + 0.08, 0.14), at=(0, 0, 0), origin='b', mat="dark")
    m.extrude([(-W / 2, 0.1), (W / 2, 0.1), (W / 2, eave), (0, H - 0.02), (-W / 2, eave)], L, plane='YZ')
    ov = 0.06 if low else 0.14
    m.extrude([(-W / 2 - ov, eave - 0.03), (0, H - 0.01), (W / 2 + ov, eave - 0.03), (W / 2 + ov, eave + 0.05),
               (0, H + 0.07), (-W / 2 - ov, eave + 0.05)], L + 2 * ov, plane='YZ', mat=roof)
    # side wall bays
    n = max(2, int(round(L / (1.5 if low else 2.3))))
    bay = L / n
    lh = eave * 0.5 if low else min(1.2, eave * 0.42)
    dh = min(2.0, eave - 0.3)
    for s in (-1, 1):
        y = s * (W / 2 + 0.02)
        for i in range(n + 1):                       # wall stiffener posts / hood panel joints
            m.box((0.08, 0.05, eave - 0.12), at=(-L / 2 + bay * i - (0.04 if i == n else -0.04 if i == 0 else 0),
                                                 y, 0.12), origin='b')
        for i in range(n):
            xc = -L / 2 + bay * (i + 0.5)
            door = (i % 3 == (1 if s > 0 else 2)) and not low
            if door:
                m.box((0.9, 0.05, dh), at=(xc, y, 0.16), origin='b', mat="metal")
                m.box((0.35, 0.06, 0.3), at=(xc, y, 0.16 + dh * 0.72), origin='b', mat="glass")
            elif low and (i + (0 if s > 0 else 1)) % 2:      # plain access panel with a handle
                m.box((bay * 0.74, 0.03, eave * 0.62), at=(xc, y, eave * 0.52), mat="body")
                m.box((0.3, 0.05, 0.05), at=(xc, y + s * 0.015, eave * 0.3), mat="dark")
            else:
                lw = min(bay * 0.66, 1.8)
                zc = max(0.25 + lh / 2, eave * 0.56)
                m.box((lw, 0.04, lh), at=(xc, y, zc), mat="dark")
                ns = max(2, int(lh / 0.28))
                for k in range(ns):
                    m.box((lw + 0.06, 0.09, 0.05), at=(xc, y, zc - lh / 2 + lh * (k + 0.5) / ns), mat="body")
            if eave > 4.2 and not door:               # high houses get an upper row of windows
                m.box((min(1.4, bay * 0.5), 0.04, 0.7), at=(xc, y, eave - 0.9), mat="glass")
    # end walls
    xf = L / 2 + 0.02
    if not low:
        m.box((0.05, 0.9, dh), at=(xf, W * 0.22, 0.16), origin='b', mat="metal")
        m.box((0.04, min(1.4, W * 0.3), min(0.8, eave * 0.3)), at=(xf, -W * 0.2, eave * 0.62), mat="glass")
        fr = min(0.9, eave * 0.32, W * 0.3)
        m.cyl(fr, 0.08, axis='X', at=(-L / 2 - 0.03, 0, eave * 0.58), mat="dark", segs=12)
        m.box((0.06, 2.3 * fr, 2.3 * fr), at=(-L / 2 - 0.02, 0, eave * 0.58), mat="metal")
    else:
        # hood: plain front bulkhead, mesh radiator grille across the rear
        gh = eave * 0.62
        m.box((0.04, W * 0.8, gh), at=(-L / 2 - 0.02, 0, eave * 0.52), mat="dark")
        for k in range(1, 4):
            m.box((0.07, 0.05, gh), at=(-L / 2 - 0.03, -W * 0.4 + W * 0.2 * k, eave * 0.52), mat="body")
        m.box((0.07, W * 0.8 + 0.08, 0.05), at=(-L / 2 - 0.03, 0, eave * 0.52), mat="body")
    # roof furniture
    if low:
        nh = max(1, int(round(L / 2.4)))
        for i in range(nh):
            xc = -L / 2 + L * (i + 0.5) / nh
            hs = min(0.9, W * 0.3, L / nh * 0.6)
            m.box((hs, hs, 0.04), at=(xc, W * 0.2, eave + rise * 0.6 + 0.05), origin='b', rot=(-1.7, 0, 0))
            m.box((0.05, hs * 0.5, 0.04), at=(xc + hs * 0.3, W * 0.2, eave + rise * 0.6 + 0.09), origin='b', mat="dark")
        sr = _clamp(0.035 * W, 0.07, 0.1)
        hs_ = min(0.6, 0.35 * H)
        sx, sy = -L * 0.3, -W * 0.25
        m.cyl(sr, hs_ + 0.1, axis='Z', at=(sx, sy, eave + rise * 0.5 + hs_ / 2 - 0.05), mat="metal", segs=8)
        m.box((min(1.0, L * 0.25), min(0.7, W * 0.25), 0.12), at=(L * 0.2, -W * 0.22, eave + rise * 0.5), origin='b',
              mat="dark")                                                   # air intake / pre-cleaner box
    else:
        nh = max(1, int(round(L / 4.0)))
        for i in range(nh):
            xc = -L / 2 + L * (i + 0.5) / nh
            hs = min(1.4, W * 0.3)
            m.box((hs, hs, 0.22 + rise * hs / W), at=(xc + L / nh * 0.18, 0, H - rise * hs / W), origin='b')
            sr = _clamp(0.05 * W, 0.12, 0.3)
            sx, sy = xc - L / nh * 0.22, -W * 0.25
            zr = eave + rise * 0.5
            m.cyl(sr, 1.0, axis='Z', at=(sx, sy, zr + 0.4), mat="metal", segs=8)
            m.cyl(sr * 1.6, 0.12, axis='Z', at=(sx, sy, zr + 0.95), mat="metal", segs=8, r2=sr * 0.4)
    if platform:
        y0, y1 = W / 2 + 0.04, W / 2 + 0.95
        m.box((L, y1 - y0, 0.05), at=(0, (y0 + y1) / 2, 0.1), origin='b', mat="metal")
        m.box((L, 0.06, 0.14), at=(0, y1 - 0.03, 0.0), origin='b', mat="metal")
        m.handrail([(-L / 2, y0, 0.15), (-L / 2, y1, 0.15), (L / 2, y1, 0.15), (L / 2, y0, 0.15)], post_every=2.0)
        b.socket("platform_front", at=(L / 2, (y0 + y1) / 2, 0.15))
        b.socket("platform_rear", at=(-L / 2, (y0 + y1) / 2, 0.15))
    b.commit("house", m)
    b.socket("floor", at=(0, 0, 0))
    b.socket("roof", at=(0, 0, H))
    b.socket("front", at=(L / 2, 0, 0))
    b.socket("rear", at=(-L / 2, 0, 0))
    b.socket("front_l", at=(L / 2, W / 2, 0))
    b.socket("front_r", at=(L / 2, -W / 2, 0))


def _round_rect(lx, ly, r, z, n=3, inset=0.0):
    """Ring of points for a rounded rectangle lx x ly (corner radius r) at height z."""
    lx, ly, r = lx - 2 * inset, ly - 2 * inset, max(0.02, r - inset)
    pts = []
    for cx, cy, a0 in ((lx / 2 - r, ly / 2 - r, 0), (-lx / 2 + r, ly / 2 - r, 90),
                       (-lx / 2 + r, -ly / 2 + r, 180), (lx / 2 - r, -ly / 2 + r, 270)):
        for i in range(n + 1):
            a = radians(a0 + 90.0 * i / n)
            pts.append((cx + r * cos(a), cy + r * sin(a), z))
    return pts


@part("Counterweight", show=[{}, dict(style='cast'), dict(length=6, width=5, height=3.5)])
def counterweight(b, length=4.0, width=3.0, height=2.0, style='slab', mat='accent', band=None):
    """Counterweight.  style 'slab': stack of cast slabs with clamp bars and lifting lugs (cranes, BWE and
    stacker ballast boxes); 'cast': one rounded casting with chamfered edges (excavators, material
    handlers, wheel loaders).
    ORIGIN: centre of the bottom face.
    Extent: x +-length/2, y +-width/2, z 0..height (+0.15 lugs).
    Params: length, width, height, style, mat (material of the ballast), band = (z0, z1): 'trim' stripe round a cast one.
    Sockets: top (top centre), front (+X face centre, the face that bolts to the machine), bottom."""
    L, W, H = float(length), float(width), float(height)
    m = b.buf()
    if style == 'cast':
        r = min(0.3 * W, 0.45 * L)
        ch = min(0.2, 0.12 * H)
        m.loft([_round_rect(L, W, r, 0.0, inset=ch), _round_rect(L, W, r, ch), _round_rect(L, W, r, H - ch),
                _round_rect(L, W, r, H, inset=ch)], mat=mat)
        if band:
            m.loft([_round_rect(L + 0.05, W + 0.05, r + 0.025, z) for z in band], mat="trim")
        m.box((0.06, W * 0.7, H * 0.7), at=(L / 2, 0, H / 2), mat="dark")      # mounting face
        for s in (-1, 1):
            m.box((0.3, 0.08, 0.18), at=(0, s * W * 0.25, H), origin='b', mat="metal")
    else:
        n = max(2, int(round(H / 0.45)))
        hs = H / n
        for i in range(n):
            d = 0.1 if i % 2 else 0.0
            m.box((L - d, W - d, hs - 0.03), at=(0, 0, i * hs), origin='b', mat=mat)
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.box((0.14, 0.07, H + 0.1), at=(sx * L * 0.3, sy * (W / 2 + 0.03), 0), origin='b', mat="metal")
                m.box((0.3, 0.08, 0.16), at=(sx * L * 0.3, sy * W * 0.3, H - 0.03), origin='b', mat="metal")
    b.commit("weight", m)
    b.socket("top", at=(0, 0, H))
    b.socket("front", at=(L / 2, 0, H / 2))
    b.socket("bottom", at=(0, 0, 0))


@part("SlewRing", show=[{}, dict(d=6.0, height=1.0), dict(d=1.4, height=0.35)])
def slew_ring(b, d=3.0, height=0.6):
    """Slewing ring / turntable: fixed pedestal drum, external-toothed gear ring, rotating upper race and
    top flange, with a slew pinion at the rear (-X) whose drive motor hangs DOWN beside the pedestal, so
    nothing rises above the 'top' socket plane (any deck can sit on it).
    ORIGIN: bottom centre (bolts to the undercarriage).  Slew axis = Z.
    Extent: radius d/2 (+ pinion ~0.15 d at -X), z 0..1.03 height.
    Params: d (gear ring outside diameter: 1.4 excavator, 3 big shovel, 6-12 BWE / stacker), height.
    Sockets: top (centre of the top flange: the superstructure sits here), bottom."""
    R, H = d / 2.0, float(height)
    m = b.buf()
    segs = int(_clamp(round(pi * d / 0.45), 16, 40))
    m.cyl(R * 0.82, H * 0.34, axis='Z', at=(0, 0, H * 0.17), segs=segs)
    nt = int(_clamp(round(pi * d / 0.45), 14, 40))
    td = _clamp(0.035 * d, 0.05, 0.16)
    prof = []
    for i in range(nt):
        a0 = 2 * pi * i / nt
        da = 2 * pi / nt
        for f, rr in ((0.0, R - td), (0.15, R), (0.5, R), (0.65, R - td)):
            a = a0 + da * f
            prof.append((rr * cos(a), rr * sin(a)))
    m.extrude(prof, H * 0.26, plane='XY', at=(0, 0, H * 0.45), mat="metal")
    m.cyl(R * 0.88, H * 0.2, axis='Z', at=(0, 0, H * 0.68), mat="dark", segs=segs)
    m.cyl(R * 0.97, H * 0.22, axis='Z', at=(0, 0, H * 0.89), segs=segs)
    m.cyl(R * 0.3, H * 0.06, axis='Z', at=(0, 0, H * 1.0), mat="metal", segs=12)
    # slew pinion and drive
    pr = _clamp(0.07 * d, 0.1, 0.4)
    px = -(R + pr * 0.8)
    m.cyl(pr, H * 0.3, axis='Z', at=(px, 0, H * 0.45), mat="metal", segs=10)
    m.cyl(pr * 0.85, H * 0.3, axis='Z', at=(px, 0, H * 0.17), mat="body", segs=10)
    m.box((px * -1 - R * 0.8 + pr, pr * 2.0, H * 0.1), at=((px - pr - R * 0.8) / 2, 0, H * 0.27))
    b.commit("ring", m)
    b.socket("top", at=(0, 0, H))
    b.socket("bottom", at=(0, 0, 0))


# ----------------------------------------------------------------------------------------------
# rope gear
# ----------------------------------------------------------------------------------------------
@part("Winch.Drum", show=[{}, dict(d=2.0, width=3.0), dict(d=0.6, width=0.8)])
def winch_drum(b, d=1.2, width=2.0):
    """Hoist winch: flanged rope drum on bearing pedestals, gearbox on the +Y end, motor and brake beside
    the drum, all on a base frame.  Rope leaves over the top of the drum.
    ORIGIN: centre of the underside of the base frame.  Drum axis along Y.
    Extent: x about -0.75 d .. +1.5 d, y -(width/2+0.5) .. +(width/2+0.3+0.55 d), z 0 .. 0.2+1.3 d.
    Params: d (drum barrel diameter), width (drum length between flanges).
    Sockets: drum (drum centre), rope (top of the drum, where the rope leaves), top."""
    R = d / 2.0
    bh = _clamp(0.18 * d, 0.12, 0.35)
    zc = bh + 0.72 * d
    m = b.buf()
    ye = width / 2 + 0.3
    gb = 0.45 * d                         # gearbox thickness in y
    x0, x1 = -0.75 * d, 1.5 * d
    for y in (-ye, ye):
        m.box((x1 - x0, 0.18, bh), at=((x0 + x1) / 2, y, 0), origin='b')
    for x in (x0 + 0.1, 0.0, x1 - 0.1):
        m.box((0.18, 2 * ye, bh * 0.8), at=(x, 0, 0), origin='b')
    # drum
    fw = 0.06
    m.lathe([(R * 0.3, -width / 2 - fw), (R * 1.28, -width / 2 - fw), (R * 1.28, -width / 2), (R, -width / 2),
             (R, width / 2), (R * 1.28, width / 2), (R * 1.28, width / 2 + fw), (R * 0.3, width / 2 + fw)],
            axis='Y', at=(0, 0, zc), segs=16)
    m.cyl(R * 1.1, width * 0.82, axis='Y', at=(0, -width * 0.06, zc), mat="dark", segs=16)
    m.tube((0, -ye - 0.12, zc), (0, ye + gb, zc), R * 0.22, mat="metal")
    for y in (-ye, ye):
        m.box((0.7 * d, 0.2, zc - bh), at=(0, y, bh), origin='b', taper=(0.5, 1.0))
        m.cyl(R * 0.36, 0.26, axis='Y', at=(0, y, zc), mat="metal", segs=10)
    # gearbox, motor, brake
    yg = ye + 0.12 + gb / 2
    m.box((1.75 * d, gb, 0.95 * d), at=(0.45 * d, yg, bh + 0.1), origin='b')
    m.box((1.75 * d + 0.08, gb * 0.3, 0.06), at=(0.45 * d, yg, bh + 0.1 + 0.5 * d), mat="metal")
    mr = 0.24 * d
    ml = min(0.9 * d, width * 0.6)
    zm = bh + 0.1 + 0.4 * d
    m.cyl(mr, ml, axis='Y', at=(1.05 * d, ye - 0.05 - ml / 2 - 0.25 * d, zm), mat="metal", segs=12)
    m.cyl(mr * 1.25, 0.08, axis='Y', at=(1.05 * d, ye - 0.12 * d, zm), mat="dark", segs=12)
    m.tube((1.05 * d, ye - 0.3 * d, zm), (1.05 * d, yg, zm), mr * 0.25, mat="metal")
    m.box((0.5 * d, ml * 0.8, zm - mr - bh + 0.02), at=(1.05 * d, ye - 0.05 - ml / 2 - 0.25 * d, bh), origin='b')
    b.commit("winch", m)
    b.socket("drum", at=(0, 0, zc))
    b.socket("rope", at=(0, 0, zc + R))
    b.socket("top", at=(0, 0, zc + R * 1.28))


def _sheaves(m, d, n, at, pitch=None, t=0.12):
    """n grooved sheaves on a common Y axis centred at `at`.  Returns half the overall width."""
    r = d / 2.0
    pitch = t + 0.08 if pitch is None else pitch
    for i in range(n):
        y = (i - (n - 1) / 2.0) * pitch
        m.lathe([(r * 0.25, -t / 2), (r, -t / 2), (r * 0.9, 0.0), (r, t / 2), (r * 0.25, t / 2)], axis='Y',
                at=(at[0], at[1] + y, at[2]), mat="metal", segs=10)
    hw = (n - 1) / 2.0 * pitch + t / 2
    m.tube((at[0], at[1] - hw - 0.1, at[2]), (at[0], at[1] + hw + 0.1, at[2]), max(0.04, r * 0.16), mat="metal",
           segs=6)
    return hw


@part("Sheave.Block", show=[{}, dict(d=1.6, n=4)])
def sheave_block(b, d=0.9, n=2):
    """Fixed sheave block: n grooved rope sheaves on one pin between cheek plates hanging from a mounting
    crosshead (boom heads, mast apexes, trolleys).
    ORIGIN: sheave pin centre.  Pin axis along Y; mounts from above.
    Extent: x +-0.55 d, y +-(n*0.1+0.1), z -d/2 .. +0.8 d.
    Params: d (sheave diameter), n (number of sheaves).
    Sockets: pin (origin), mount (top of the crosshead), rope (bottom of the sheaves)."""
    m = b.buf()
    hw = _sheaves(m, d, n, (0, 0, 0))
    prof = [(-0.2 * d, -0.22 * d), (0.2 * d, -0.22 * d), (0.34 * d, 0.7 * d), (-0.34 * d, 0.7 * d)]
    for s in (-1, 1):
        m.extrude(prof, 0.04, plane='XZ', at=(0, s * (hw + 0.05), 0))
    m.box((0.8 * d, 2 * hw + 0.3, 0.12 * d), at=(0, 0, 0.7 * d), origin='b')
    b.commit("block", m)
    b.socket("pin", at=(0, 0, 0))
    b.socket("mount", at=(0, 0, 0.82 * d))
    b.socket("rope", at=(0, 0, -d / 2))


@part("HookBlock", show=[{}, dict(d=1.2, n=4)])
def hook_block(b, d=0.8, n=2):
    """Crane hook block (bottom block): n rope sheaves between weighted cheek plates with a swivelling
    ramshorn-less single hook below.
    ORIGIN: sheave pin centre.  Pin axis along Y, hook opening faces -X.
    Extent: x +-0.65 d, y +-(n*0.1+0.12), z -2.3 d .. +0.5 d.
    Params: d (sheave diameter), n (number of sheaves = half the number of rope falls).
    Sockets: rope (top of the sheaves, ropes rise from here), pin, hook (saddle of the hook, load hangs here)."""
    m = b.buf()
    hw = _sheaves(m, d, n, (0, 0, 0))
    prof = [(-0.62 * d, 0.3 * d), (0.62 * d, 0.3 * d), (0.62 * d, -0.35 * d), (0.22 * d, -0.95 * d),
            (-0.22 * d, -0.95 * d), (-0.62 * d, -0.35 * d)]
    for s in (-1, 1):
        m.extrude(prof, 0.07, plane='XZ', at=(0, s * (hw + 0.07), 0), mat="accent")
    m.box((0.4 * d, 2 * hw + 0.1, 0.25 * d), at=(0, 0, -0.85 * d), mat="accent")
    rh = 0.3 * d
    rt = 0.085 * d
    zc = -1.15 * d - 1.75 * rh
    pts = [(0, 0, -0.95 * d), (0.15 * rh, 0, zc + 1.5 * rh)]
    for a in (35, -25, -90, -155, -205):
        pts.append((rh * cos(radians(a)), 0, zc + rh * sin(radians(a))))
    for i, (p, q) in enumerate(zip(pts[:-1], pts[1:])):          # square-section hook, tapering to the point
        k0 = 1.0 if i < 4 else 0.8
        k1 = 1.0 if i < 3 else (0.8 if i == 3 else 0.35)
        m.tube(p, q, rt * 1.2 * k0, r2=rt * 1.2 * k1, mat="metal", segs=4, smooth=False)
    m.cyl(0.16 * d, 0.14 * d, axis='Z', at=(0, 0, -1.02 * d), mat="metal", segs=6)
    b.commit("block", m)
    b.socket("rope", at=(0, 0, d / 2))
    b.socket("pin", at=(0, 0, 0))
    b.socket("hook", at=(0, 0, zc - rh + rt))


# ----------------------------------------------------------------------------------------------
# container crane gear
# ----------------------------------------------------------------------------------------------
_SPREADER_L = {20: STD["CONT_L20"], 40: STD["CONT_L40"], 45: STD["CONT_L45"]}
SPREADER_ROPE_X, SPREADER_ROPE_Y = 1.7, 0.72        # headblock sheave positions (spreader frame)


@part("Spreader.Container", show=[{}, dict(length=20), dict(length=40, flippers='down')])
def spreader_container(b, length=40, flippers='up'):
    """Telescopic container spreader: central main frame with telescoping beams out to the end beams,
    twistlock corner housings, flipper guides at the corners, headblock with four rope sheaves on top.
    ORIGIN: centre of the UNDERSIDE (z=0 lands on the container roof / corner castings).  Long axis X.
    Extent: x +-(container length/2 + 0.05), y +-CONT_W/2 (flippers +0.3), z 0..1.75 (flippers 'down' reach
      z=-0.45 outside the container).
    Params: length 20 | 40 | 45 (feet; sets the telescoped length), flippers 'up' | 'down'.
    Sockets: head (top centre of the headblock, rope attachment), rope_fl, rope_fr, rope_rl, rope_rr (tops of
      the four headblock sheaves at x=+-1.7, y=+-0.72), bottom (origin; put a container's top here)."""
    Lc = _SPREADER_L[int(length)]
    W = STD["CONT_W"]
    m = b.buf()
    xe = Lc / 2
    ybm = 0.55
    Lm = min(5.6, Lc - 0.9)
    # telescoping beams + end beams
    for s in (-1, 1):
        m.box((Lc - 0.5, 0.26, 0.3), at=(0, s * ybm, 0.14), origin='b', mat="metal")
        m.box((Lm, 0.4, 0.46), at=(0, s * ybm, 0.08), origin='b', mat="accent")
        m.box((0.36, W - 0.5, 0.4), at=(s * (xe - 0.18), 0, 0.06), origin='b', mat="accent")
        for sy in (-1, 1):
            m.box((0.42, 0.32, 0.5), at=(s * (xe - 0.19), sy * (W / 2 - 0.16), 0), origin='b', mat="dark")
            m.cyl(0.07, 0.1, axis='Z', at=(s * (xe - 0.19), sy * (W / 2 - 0.16), 0.02), mat="metal", segs=6)
            if flippers in ('up', 'down'):
                zs = 1 if flippers == 'up' else -1
                zh = 0.42 if flippers == 'up' else 0.12
                xo, yo = s * (xe + 0.03), sy * (W / 2 + 0.03)
                # end-face flipper and side flipper, splayed outward
                m.beam((xo, sy * (W / 2 - 0.22), zh), (xo + s * 0.22, sy * (W / 2 - 0.22), zh + zs * 0.55),
                       0.36, 0.05, mat="accent", up=(s, 0, 0))
                m.beam((s * (xe - 0.25), yo, zh), (s * (xe - 0.25), yo + sy * 0.22, zh + zs * 0.55),
                       0.36, 0.05, mat="accent", up=(0, sy, 0))
    # main frame cross members, deck and power pack
    for x in (-Lm / 2 + 0.15, 0.0, Lm / 2 - 0.15):
        m.box((0.3, 2 * ybm, 0.4), at=(x, 0, 0.1), origin='b', mat="accent")
    m.box((1.5, 0.8, 0.45), at=(-0.4, 0, 0.5), origin='b', mat="body")
    m.cyl(0.2, 0.7, axis='X', at=(0.85, 0, 0.72), mat="metal", segs=8)
    # headblock: frame on four posts with a sheave at each corner
    hz = 0.95
    rx, ry = SPREADER_ROPE_X, SPREADER_ROPE_Y
    for sy in (-1, 1):
        m.box((2 * rx + 1.0, 0.2, 0.28), at=(0, sy * ry, hz), origin='b', mat="accent")
    for sx in (-1, 1):
        m.box((0.22, 2 * ry, 0.24), at=(sx * (rx + 0.38), 0, hz), origin='b', mat="accent")
        m.box((0.22, 2 * ry, 0.24), at=(sx * 0.5, 0, hz), origin='b', mat="accent")
        for sy in (-1, 1):
            m.box((0.24, 0.24, hz - 0.5), at=(sx * 1.0, sy * ybm, 0.52), origin='b', mat="metal")
            m.lathe([(0.12, -0.07), (0.36, -0.07), (0.32, 0.0), (0.36, 0.07), (0.12, 0.07)], axis='Y',
                    at=(sx * rx, sy * ry, hz + 0.42), mat="metal", segs=12)
            for dy in (-0.12, 0.12):
                m.box((0.3, 0.03, 0.5), at=(sx * rx, sy * ry + dy, hz + 0.24), origin='b', mat="accent",
                      taper=(0.5, 1.0))
    b.commit("spreader", m)
    top = hz + 0.42 + 0.36
    b.socket("head", at=(0, 0, top))
    b.socket("bottom", at=(0, 0, 0))
    b.socket("rope_fl", at=(rx, ry, top))
    b.socket("rope_fr", at=(rx, -ry, top))
    b.socket("rope_rl", at=(-rx, ry, top))
    b.socket("rope_rr", at=(-rx, -ry, top))


@part("Trolley.Crane", show=[{}, dict(width=4.0, length=4.0, machinery=False, cab_mount=False)])
def trolley_crane(b, width=6.0, length=5.0, machinery=True, cab_mount=True, cab_drop=3.0):
    """Crane trolley that runs along a boom / girder pair on four rail wheels: welded frame, four hoist
    rope sheaves, deck with handrail, optional machinery house on top, optional cab hanger at the rear:
    an arm behind the trolley with a hanger frame dropping BETWEEN the two boom girders so the operator
    cab hangs clear below them.
    ORIGIN: centre of the trolley at RAIL LEVEL (z=0 = wheel treads).  Travels along X; rails at
      y=+-width/2.
    Extent: x +-(length/2+0.2) (to -(length/2+2.5) with cab arm), y +-(width/2+0.3), z 0..1.2 frame (2.2 handrail,
      3.7 with house); the cab hanger reaches down to z=-cab_drop.
    Params: width (rail gauge), length (wheelbase + 1 m), machinery (machinery house on deck),
      cab_mount (rear hanger + 'cab' sockets), cab_drop (rail level down to the cab ROOF; must exceed the
      depth of the girders the trolley runs on: default 3.0 clears a 2.4 m girder).
    Sockets: ropes (centre under the frame), rope_fl, rope_fr, rope_rl, rope_rr (bottom of the four rope
      sheaves at x=+-rx, y=+-0.35 width; rx = 0.78 at the default size), top (deck centre);
      with cab_mount: cab (cab FLOOR centre, STD OPCAB_H below the hanger: attach P.Cab.Operator by its
      origin) and cab_roof (underside of the hanger, z=-cab_drop: attach a cab by its 'roof' socket)."""
    W, L = float(width), float(length)
    wr = STD["CRANE_WHEEL_D"] / 2
    m = b.buf()
    for sy in (-1, 1):
        y = sy * W / 2
        m.box((L, 0.36, 0.5), at=(0, y, 0.5), origin='b')
        for sx in (-1, 1):
            x = sx * (L / 2 - 0.55)
            m.lathe([(wr * 0.5, -0.09), (wr * 1.12, -0.09), (wr * 1.12, -0.06), (wr, -0.06), (wr, 0.09),
                     (wr * 0.5, 0.09)], axis='Y', at=(x, y, wr), mat="metal", segs=10)
            m.box((0.5, 0.5, 0.3), at=(x, y, wr + 0.02), origin='b', mat="dark")
            m.box((0.2, 0.3, 0.3), at=(sx * (L / 2 + 0.1), y, 0.45), origin='b', mat="accent")   # buffer
    xg = min(L / 2 - 0.9, 1.5)
    for sx in (-1, 1):
        m.box((0.55, W, 0.62), at=(sx * xg, 0, 0.48), origin='b')
    dz = 1.1
    m.box((2 * xg + 1.2, W * 0.8, 0.06), at=(0, 0, dz - 0.06), origin='b', mat="metal")
    hx, hy = xg + 0.6, W * 0.4
    m.handrail([(-hx, -hy, dz), (hx, -hy, dz), (hx, hy, dz), (-hx, hy, dz), (-hx, -hy, dz)], post_every=2.0)
    # rope sheaves hang between the two cross girders (clear of them)
    sr = _clamp((xg - 0.325) / 2 - 0.02, 0.22, 0.4)
    rx, ry = max(sr + 0.02, xg - 0.275 - sr - 0.05), W * 0.35
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.lathe([(sr * 0.3, -0.07), (sr, -0.07), (sr * 0.9, 0.0), (sr, 0.07), (sr * 0.3, 0.07)], axis='Y',
                    at=(sx * rx, sy * ry, 0.22 + sr), mat="metal", segs=8)
            for dy in (-0.13, 0.13):
                m.box((sr, 0.04, 0.95 - sr - 0.22), at=(sx * rx, sy * ry + dy, 0.22 + sr), origin='b')
    for sy in (-1, 1):                                  # sheave carrier beams between the cross girders
        m.box((2 * xg, 0.34, 0.14), at=(0, sy * ry, 0.95), origin='b')
    if cab_mount:
        cd = max(0.6, float(cab_drop))
        xa = -L / 2 - 2.6
        x1, x2 = xa + 0.2, -L / 2 - 0.4                 # hanger posts (rear, front)
        for sy in (-1, 1):
            m.beam((-xg, sy * 0.7, 0.85), (xa, sy * 0.7, 0.85), 0.2, 0.3)
            for x in (x1, x2):
                m.beam((x, sy * 0.7, 0.8), (x, sy * 0.7, -cd), 0.16, 0.16, up=(1, 0, 0))
            m.beam((x1, sy * 0.7, -cd + 0.07), (x2, sy * 0.7, -cd + 0.07), 0.14, 0.14)
            if cd > 1.6:                                # sway brace in each side frame
                m.beam((x1, sy * 0.7, 0.7), (x2, sy * 0.7, -cd + 0.15), 0.1, 0.1)
        for x in (x1, x2):
            m.beam((x, -0.7, -cd + 0.07), (x, 0.7, -cd + 0.07), 0.14, 0.14)
            if cd > 1.6:
                m.beam((x, -0.7, -cd * 0.4), (x, 0.7, -cd * 0.4), 0.1, 0.1)
        xc = (x1 + x2) / 2
        b.socket("cab_roof", at=(xc, 0, -cd))
        b.socket("cab", at=(xc, 0, -cd - STD["OPCAB_H"]))
    b.commit("frame", m)
    b.light("flood", "flood", at=(0, 0, 0.3), pitch=-90, cd=18000, range=38, angle=40)
    if machinery:
        hl = min(2 * xg + 0.6, 3.4)
        b.add(house_machinery(length=round(hl, 2), width=round(min(W * 0.5, 3.0), 2), height=2.6, platform=False),
              at=(0, 0, dz), name="house")
    b.socket("ropes", at=(0, 0, 0.22))
    b.socket("rope_fl", at=(rx, ry, 0.22))
    b.socket("rope_fr", at=(rx, -ry, 0.22))
    b.socket("rope_rl", at=(-rx, ry, 0.22))
    b.socket("rope_rr", at=(-rx, -ry, 0.22))
    b.socket("top", at=(0, 0, dz))


# ----------------------------------------------------------------------------------------------
# access
# ----------------------------------------------------------------------------------------------
@part("Stairs", show=[{}, dict(rise=6.0, run=6.0, width=1.0)])
def stairs(b, rise=3.0, run=4.0, width=0.8):
    """Open steel stair flight: two stringers, grating treads, handrails both sides.
    ORIGIN: centre of the foot of the flight (bottom nosing, z=0); climbs towards +X.
    Extent: x 0..run, y +-width/2, z 0..rise (+1.1 handrail).
    Params: rise, run, width.
    Sockets: bottom (origin), top (run, 0, rise)."""
    m = b.buf()
    n = max(2, int(round(rise / 0.25)))
    for s in (-1, 1):
        m.beam((0, s * width / 2, -0.02), (run, s * width / 2, rise - 0.02), 0.05, 0.26, mat="metal")
    for i in range(n):
        m.box((run / n * 0.85, width, 0.04), at=(run * (i + 0.5) / n, 0, rise * (i + 1) / n - 0.02), mat="metal")
    for s in (-1, 1):
        m.handrail([(0, s * width / 2, 0), (run, s * width / 2, rise)], post_every=1.6)
    b.commit("stairs", m)
    b.socket("bottom", at=(0, 0, 0))
    b.socket("top", at=(run, 0, rise))


@part("Ladder", show=[{}, dict(height=12.0), dict(height=2.5, cage=False)])
def ladder(b, height=6.0, cage=True):
    """Vertical access ladder with safety cage (hoops from 2.3 m up) and stand-off brackets.  Deliberately
    very cheap (about 100 + 17 triangles per metre): rungs are single quads, the cage is flat strap quads.
    ORIGIN: foot of the ladder ON THE WALL PLANE (x=0 is the surface it is fixed to); the ladder stands
      0.18 m off the wall on +X and the cage bulges to x=0.95.
    Extent: x 0..0.95, y +-0.38, z 0..height+1.0 (stiles run 1 m past the landing).
    Params: height (foot to landing level), cage.
    Sockets: bottom (origin), top (0, 0, height)."""
    H = float(height)
    xs, ys = 0.18, 0.22
    m = b.buf()
    for s in (-1, 1):
        m.beam((xs, s * ys, 0), (xs, s * ys, H + 1.0), 0.08, 0.06, mat="accent", up=(1, 0, 0))
    n = max(2, int(round(H / 0.4)))
    v, f = [], []
    for i in range(1, n + 1):                           # rungs: one horizontal quad each
        z = H * i / n
        k = len(v)
        v += [(xs - 0.03, -ys, z), (xs + 0.03, -ys, z), (xs + 0.03, ys, z), (xs - 0.03, ys, z)]
        f.append((k, k + 1, k + 2, k + 3))
    nb = max(2, int(round(H / 3.0)) + 1)
    for i in range(nb):                                 # stand-off brackets: one vertical plate per level
        z = 0.3 + (H - 0.3) * i / (nb - 1)
        for s in (-1, 1):
            k = len(v)
            v += [(0, s * ys, z - 0.04), (xs, s * ys, z - 0.04), (xs, s * ys, z + 0.04), (0, s * ys, z + 0.04)]
            f.append((k, k + 1, k + 2, k + 3))
    if cage and H > 3.0:
        z0, z1 = 2.3, H + 1.0
        rc = 0.36
        ring = [(xs, -rc), (xs + 0.5, -rc), (xs + 0.76, 0.0), (xs + 0.5, rc), (xs, rc)]
        nh = max(2, int(round((z1 - z0) / 1.5)) + 1)
        for i in range(nh):                             # hoops: 4 flat strap quads
            z = z0 + (z1 - z0) * i / (nh - 1)
            for p, q in zip(ring[:-1], ring[1:]):
                k = len(v)
                v += [(p[0], p[1], z - 0.04), (q[0], q[1], z - 0.04), (q[0], q[1], z + 0.04), (p[0], p[1], z + 0.04)]
                f.append((k, k + 1, k + 2, k + 3))
        for (px, py), (dx, dy) in ((ring[1], (0.035, 0)), (ring[2], (0, 0.035)), (ring[3], (0.035, 0))):
            k = len(v)                                  # vertical cage straps
            v += [(px - dx, py - dy, z0), (px + dx, py + dy, z0), (px + dx, py + dy, z1), (px - dx, py - dy, z1)]
            f.append((k, k + 1, k + 2, k + 3))
    m.raw(v, f, mat="accent")
    b.commit("ladder", m)
    b.socket("bottom", at=(0, 0, 0))
    b.socket("top", at=(0, 0, H))


@part("Walkway", show=[{}, dict(length=12.0, width=1.0, rails='left')])
def walkway(b, length=6.0, width=0.8, rails='both'):
    """Grating walkway deck on two stringers with handrails and kick plates.
    ORIGIN: centre of the deck's end edge at x=0, at DECK TOP level; extends +X.
    Extent: x 0..length, y +-width/2, z -0.18..+1.1.
    Params: length, width, rails 'both' | 'left' (+Y only) | 'right' (-Y only) | 'none'.
    Sockets: start (origin), end (length, 0, 0)."""
    L = float(length)
    m = b.buf()
    m.box((L, width, 0.04), at=(L / 2, 0, -0.02), mat="metal")
    for s in (-1, 1):
        m.box((L, 0.06, 0.16), at=(L / 2, s * (width / 2 - 0.03), -0.1), mat="metal")
        if rails == 'both' or (rails == 'left' and s > 0) or (rails == 'right' and s < 0):
            m.handrail([(0.03, s * (width / 2 - 0.03), 0), (L - 0.03, s * (width / 2 - 0.03), 0)], post_every=2.0)
            m.box((L, 0.02, 0.1), at=(L / 2, s * (width / 2 - 0.01), 0.05), mat="accent")
    b.commit("walkway", m)
    b.socket("start", at=(0, 0, 0))
    b.socket("end", at=(L, 0, 0))


@part("Pylon.Light", show=[{}, dict(height=40.0)])
def pylon_light(b, height=25.0):
    """High-mast yard lighting pylon: tapering triangular lattice mast on a plinth with a head platform and
    a bank of floodlights facing +X.
    ORIGIN: ground, mast centre.
    Extent: x,y about +-(0.03 height + 0.3) (head frame +-1.6 in y), z 0..height.
    Params: height.
    Sockets: top (0, 0, height), foot."""
    H = float(height)
    w0 = _clamp(0.06 * H, 1.0, 2.6)
    m = b.buf()
    m.box((w0 + 0.6, w0 + 0.6, 0.4), at=(0, 0, 0), origin='b', mat="metal")
    m.truss((0, 0, 0.4), (0, 0, H - 1.6), w0, w0, 0.6, 0.6, section='tri', chord=0.1, brace=0.05,
            bays=max(4, int(H / 3.0)))
    m.box((1.4, 3.2, 0.06), at=(0, 0, H - 1.6), origin='b', mat="metal")
    m.handrail([(-0.7, -1.6, H - 1.54), (0.7, -1.6, H - 1.54), (0.7, 1.6, H - 1.54), (-0.7, 1.6, H - 1.54),
                (-0.7, -1.6, H - 1.54)], post_every=1.6)
    for z in (H - 0.9, H - 0.25):
        m.beam((0.5, -1.5, z), (0.5, 1.5, z), 0.08, 0.08, mat="metal")
        for i in range(4):
            m.box((0.22, 0.5, 0.42), at=(0.72, -1.125 + 0.75 * i, z - 0.05), rot=(0, 25, 0), mat="dark")
            m.box((0.02, 0.44, 0.36), at=(0.84, -1.125 + 0.75 * i, z - 0.1), rot=(0, 25, 0), mat="glass")
    for y in (-1.5, 1.5):
        m.beam((0.5, y, H - 1.54), (0.5, y, H), 0.08, 0.08, mat="metal", up=(1, 0, 0))
    b.commit("pylon", m)
    for s, n in ((1, "l"), (-1, "r")):                  # one light per four lamps, fanned out
        b.light("bank_" + n, "mast", at=(0.9, s * 0.75, H - 0.6), pitch=-48, yaw=s * 32,
                cd=round(80 * H * H), range=round(2.2 * H))
    b.socket("top", at=(0, 0, H))
    b.socket("foot", at=(0, 0, 0))
