"""Special-purpose parts: outriggers, truck loader crane, heavy-transport loads and two light-vehicle cab
varieties (P.Outrigger, P.Crane.Loader, P.Load.Vessel, P.Load.Transformer, P.Load.BridgeBeam, P.Load.Module,
P.Cab.Light.Pickup, P.Cab.Light.Van).

Loads have their ORIGIN at the centre of their bottom (support) face, so they drop straight onto a
'load' / 'deck' socket (SPMT deck, low-loader well, flat wagon)."""
from math import sin, cos, asin, degrees, radians
from mvk.core import part, STD
from mvk.parts.cabs import _Shell, _pane, _side_extrude, _mirrors, _srect
from mvk.parts import light as _lt       # shared light-vehicle section (sill / belt / half-width) and arch helpers

FRAME_BOTTOM = STD["FRAME_TOP"] - STD["FRAME_H"]      # underside of the truck chassis rails above ground


# ------------------------------------------------------------------------------------------------
# outrigger
# ------------------------------------------------------------------------------------------------
@part("Outrigger", show=[{}, dict(extend=0.0), dict(span=6.0, mount_z=1.3, width=2.5, section=0.34),
                         dict(extend=0.0, gap=0.9, pad=0.4)])
def outrigger(b, span=4.2, extend=1.0, mount_z=FRAME_BOTTOM, width=2.4, section=0.26, pad=0.5, stow_clear=0.25,
              gap=0.0):
    """H-type stabiliser (outrigger) beam for truck cranes, drill rigs, concrete pumps, loader cranes:
    a box housing across the vehicle under (or on) the chassis, two telescoping beams sliding out
    sideways and a vertical jack cylinder with a ground pad on each end.
    ORIGIN: centre of the TOP face of the housing (bolts to the underside of the chassis rails, or sits
    on a subframe), on the vehicle centreline; the beam runs along Y.  The ground is at z = -mount_z.
    Extent: x +-(section/2 + 0.02) (pads +-pad/2), y +-(span/2 + pad/2) extended / +-(width/2 - 0.02)
    stowed (pads and jacks stay INSIDE `width`), z -mount_z (pads down) .. +0.30 (jack barrel tops).
    Params: span = pad centre to pad centre when fully extended; extend 0..1 (0 = beams in, jacks
    retracted = travel; >0 = beams out by that fraction and pads on the ground); mount_z = height of the
    origin above ground (default = underside of a road truck frame, 0.74); width = overall stowed width
    over the pads; section = depth of the housing box; pad = pad plate size; stow_clear = ground
    clearance of the pads when stowed (clamped so that the pad never rises above the underside of the
    housing: pass a large value, e.g. 9, for 'fully retracted, pads tucked under the beam ends');
    gap = width of a clear gap in the middle of the housing (0 = one box; 0.9 = two half housings hung
    outboard of the chassis rails so that a prop shaft can pass between them).
    Sockets: mount (origin), pad_l / pad_r (centre of the pad underside)."""
    extend = max(0.0, min(1.0, extend))
    s = section
    m = b.buf()
    yj0 = width / 2 - max(pad / 2, 0.12) - 0.02           # stowed jack position: pad edge inside `width`
    yh = yj0 - 0.11                                       # housing half length (jack box closes its end)
    if gap > 0:
        g = min(gap, 2 * yh - 0.4) / 2
        for sgn in (1, -1):
            m.box((s + 0.04, yh - g, s), at=(0, sgn * (yh + g) / 2, -s), origin='b', mat="body")
            for x in (-1, 1):                                                           # hanger plates
                m.box((0.03, 0.26, s + 0.12), at=(x * (s / 2 + 0.03), sgn * (g + 0.13), -s), origin='b', mat="metal")
    else:
        m.box((s + 0.04, 2 * yh, s), at=(0, 0, -s), origin='b', mat="body")             # housing
        for x in (-1, 1):                                                               # mounting cheeks
            m.box((0.03, 0.9, s + 0.10), at=(x * (s / 2 + 0.03), 0, -s), origin='b', mat="metal")
    yj = yj0 + extend * max(0.0, span / 2 - yj0)
    zpad = -mount_z if extend > 0 else min(-mount_z + stow_clear, -s - 0.08)
    for sgn in (1, -1):
        # sliding beam (always shows a stub; reaches the jack)
        y0 = yh - 0.30
        m.box((s - 0.06, yj - y0, s - 0.07), at=(0, sgn * (y0 + yj) / 2, -s + 0.035), origin='b', mat="metal")
        # jack: barrel through the beam end, rod, pad
        m.box((s + 0.02, 0.22, s + 0.02), at=(0, sgn * yj, -s - 0.01), origin='b', mat="body")
        m.cyl(0.085, s + 0.30, axis='Z', at=(0, sgn * yj, (0.30 - s) / 2), mat="body", segs=6)
        rod = (-s) - (zpad + 0.05)
        if rod > 0.01:
            m.cyl(0.05, rod, axis='Z', at=(0, sgn * yj, (-s + zpad + 0.05) / 2), mat="metal", segs=5)
        m.box((pad, pad, 0.05), at=(0, sgn * yj, zpad), origin='b', mat="dark", taper=(0.8, 0.8))
        b.socket("pad_l" if sgn > 0 else "pad_r", at=(0, sgn * yj, zpad))
    b.commit("outrigger", m)
    b.socket("mount", at=(0, 0, 0))


# ------------------------------------------------------------------------------------------------
# truck loader crane (knuckle boom)
# ------------------------------------------------------------------------------------------------
def _pt(p, a, d):
    """Point d along direction a (degrees above +X) from p, in the XZ plane."""
    return (p[0] + d * cos(radians(a)), p[2] + d * sin(radians(a)))


CRANE_POSES = ('stowed', 'work', 'reach', 'lift')


@part("Crane.Loader", show=[{}, dict(pose='work'), dict(pose='reach', slew=90), dict(pose='lift', reach=12.0)])
def crane_loader(b, pose='stowed', slew=0.0, reach=8.0, column=2.1):
    """Truck loader crane (knuckle-boom 'Hiab' / Palfinger class, ~20 tm): base with slew housing,
    column, main boom, knuckle (outer) boom with telescopic extensions and a hook; lift and knuckle
    cylinders.  Mounted across the chassis behind the cab or at the tail of a flatbed truck.
    As on the real cranes, a longer `reach` comes from more telescopic extension, not from longer main
    booms (main 2.3 m, outer 2.1 m at reach >= 8; shorter below), so the folded crane always stays
    inside a 2.55 m wide truck.
    ORIGIN: centre of the base underside (sits on the chassis rails / subframe), slew axis = Z.
    Poses: 'stowed' = folded for travel in an inverted V ACROSS the vehicle (column top, main boom
    to one side, outer boom folded back up beside it): x -0.45..+0.3, y -0.55..+1.15, z 0..column+0.25;
    'work' = main boom 40 deg up, knuckle 60 deg down, extensions ~45 % out (hook ~0.6*reach out);
    'reach' = main boom 25 deg up, outer boom nearly straight, extensions fully out to `reach`;
    'lift' = main boom 65 deg up, outer boom just above horizontal, extensions ~45 % out: the hook is
    high (column + 2.9 above the base at reach 8) for lifting tall loads on and off the deck.
    Working poses point along +X at slew=0 (slew in degrees, + = towards the left).
    Params: pose, slew, reach (max horizontal hook radius, 6-12 m), column (base to boom pivot).
    Sockets: mount (origin), hook (hook position, in the slewed frame), top (boom pivot)."""
    if pose not in CRANE_POSES:
        raise ValueError("Crane.Loader pose must be one of %s" % (CRANE_POSES,))
    reach = max(6.0, min(12.0, float(reach)))
    k = min(1.0, reach / 8.0)
    m = b.buf()
    # fixed base: cross beam on the frame + slew housing
    m.box((0.50, 1.10, 0.30), at=(0, 0, 0), origin='b', mat="body")
    m.cyl(0.26, 0.30, axis='Z', at=(0, 0, 0.45), mat="metal", segs=10)
    m.cyl(0.10, 0.9, axis='Y', at=(0.12, 0, 0.42), mat="dark", segs=6)                  # slew rack cylinder
    b.commit("base", m)
    piv = b.empty("slew", at=(0, 0, 0), rot=(0, 0, slew + (90 if pose == 'stowed' else 0)))
    c = b.buf()
    c.box((0.34, 0.34, column - 0.45), at=(0, 0, 0.55), origin='b', mat="body", taper=(0.8, 0.9))
    P = (0.0, 0.0, column + 0.10)                                                        # boom pivot
    c.cyl(0.11, 0.50, axis='Y', at=P, mat="metal", segs=8)
    L1 = 2.3 * k                                                                         # main boom
    L2 = 2.1 * k                                                                         # outer boom (retracted)
    # full telescopic extension: what is missing to `reach` with the booms in the 'reach' pose
    e_full = max(0.5, (reach - (L1 * cos(radians(25)) + L2 * cos(radians(8)))) / cos(radians(8)))
    if pose == 'stowed':
        a1 = -degrees(asin(max(0.3, min(0.95, column / L1))))
        a2, ext = a1 + 173.0, 0.0
        L2 = min(L2, L1 - 0.15)
    elif pose == 'work':
        a1, a2, ext = 40.0, -20.0, 0.45
    elif pose == 'lift':
        a1, a2, ext = 65.0, 6.0, 0.45
    else:
        a1, a2, ext = 25.0, 8.0, 1.0
    K = _pt(P, a1, L1)
    kx, kz = K
    c.beam(P, (kx, 0, kz), 0.26, 0.34, mat="body", up=(0, 1, 0))
    c.cyl(0.10, 0.44, axis='Y', at=(kx, 0, kz), mat="metal", segs=8)
    # outer boom is offset sideways when folded so that it lies beside the main boom
    yo = 0.30 if pose == 'stowed' else 0.0
    T = _pt((kx, 0, kz), a2, L2)
    c.beam((kx, yo, kz), (T[0], yo, T[1]), 0.22, 0.28, mat="body", up=(0, 1, 0))
    tip = T
    if ext > 0:
        e_len = e_full * ext
        fr = (0.55, 1.0) if e_len < 4.5 else (0.4, 0.72, 1.0)       # telescopic stages drawn
        q = (T[0], 0, T[1])
        for i, f1 in enumerate(fr):
            E = _pt((T[0], 0, T[1]), a2, e_len * f1)
            c.beam(q, (E[0], 0, E[1]), 0.18 - 0.035 * i, 0.23 - 0.04 * i, mat="metal", up=(0, 1, 0))
            q = (E[0], 0, E[1])
        tip = (q[0], q[2])
        # hook on a short fall
        hz = tip[1] - 0.9
        c.tube((tip[0], 0, tip[1]), (tip[0], 0, hz + 0.2), 0.025, mat="dark", segs=5)
        c.box((0.16, 0.10, 0.28), at=(tip[0], 0, hz), origin='b', mat="accent")
        hook = (tip[0], 0, hz)
    else:
        hook = (tip[0], yo, tip[1])
    # cylinders
    c.ram((0.18, 0, 0.85), tuple(q for q in (P[0] + 0.45 * L1 * cos(radians(a1)), 0,
                                              P[2] + 0.45 * L1 * sin(radians(a1)) - 0.12)), 0.08)
    if pose != 'stowed':
        r0 = _pt(P, a1, 0.35 * L1)
        r1 = _pt((kx, 0, kz), a2, 0.40 * L2)
        c.ram((r0[0], 0, r0[1] + 0.22), (r1[0], 0, r1[1] + 0.20), 0.07)
    b.commit("crane", c, parent=piv)
    b.socket("mount", at=(0, 0, 0))
    b.socket("top", at=P)
    b.socket("hook", at=hook, parent=piv)


# ------------------------------------------------------------------------------------------------
# loads
# ------------------------------------------------------------------------------------------------
def _saddle(m, x, R, zc, w, depth=0.45, mat="accent"):
    """Transport saddle cradling a horizontal cylinder (radius R, axis at height zc) at station x."""
    a0 = 58
    prof = [(-w / 2, 0.14), (w / 2, 0.14), (w / 2, 0.30)]
    n = 6
    for i in range(n + 1):
        a = radians(a0 - 2 * a0 * i / n)
        prof.append((R * sin(a), zc - R * cos(a)))
    prof.append((-w / 2, 0.30))
    m.extrude(prof, depth, plane='YZ', at=(x, 0, 0), mat=mat)
    m.box((depth + 0.5, w + 0.2, 0.14), at=(x, 0, 0), origin='b', mat="cargo")       # timber / grillage beam


@part("Load.Vessel", show=[{}, dict(length=18.0, d=4.2, style='column')])
def load_vessel(b, length=12.0, d=3.2, style='drum'):
    """Process vessel as an abnormal load: horizontal pressure vessel with dished heads, lagging bands,
    nozzles with flanges, a manway and lifting trunnions, lashed onto two transport saddles on timber
    grillage beams.  style='drum' = storage bullet / reactor drum; style='column' = a distillation
    column travelling on its side: its base skirt with base ring at the rear (-X) end, tray-support
    rings and a riser pipe along the top.
    ORIGIN: centre of the underside of the saddles' grillage (drops onto a deck 'load' socket).
    Extent: x +-length/2, y +-(d/2 + 0.3) (trunnions), z 0 .. d + 0.45 + 0.5 (nozzles).
    Params: length (overall, 6-40), d (shell diameter 2-6), style 'drum' | 'column'.
    Sockets: top (crown of the shell at mid length), front, rear (ends, at z=0), saddle_f, saddle_r."""
    if style not in ('drum', 'column'):
        raise ValueError("Load.Vessel style must be 'drum' or 'column'")
    L, R = float(length), d / 2.0
    zc = R + 0.45
    head = 0.25 * d
    col = style == 'column'
    skirt = 0.55 * d if col else 0.0
    xa, xb = -L / 2 + skirt, L / 2                  # tangent-to-tangent incl. heads
    prof = []
    for i in range(4):
        a = radians(90 * i / 4)
        prof.append((R * sin(a), xa + head * (1 - cos(a))))
    prof += [(R, xa + head), (R, xb - head)]
    for i in range(3, -1, -1):
        a = radians(90 * i / 4)
        prof.append((R * sin(a), xb - head * (1 - cos(a))))
    m = b.buf()
    m.lathe(prof, axis='X', at=(0, 0, zc), segs=16, mat="body")
    if col:
        m.cyl(R, skirt + head, axis='X', at=(-L / 2 + (skirt + head) / 2, 0, zc), segs=16, mat="body")
        m.cyl(R + 0.18, 0.10, axis='X', at=(-L / 2 + 0.05, 0, zc), segs=16, mat="metal")
    xs = 0.30 * L
    sx = [xs + (skirt * 0.5 if col else 0), -xs + (skirt * 0.5 if col else 0)]
    for x in sx:
        _saddle(m, x, R, zc, 0.86 * d)
        m.cyl(R + 0.025, 0.14, axis='X', at=(x, 0, zc), segs=16, mat="dark")           # lashing band
        for q in (1, -1):                                  # lashing chains: band -> ends of the grillage beam
            m.tube((x, q * (R + 0.02), zc + 0.1), (x, q * (0.43 * d + 0.06), 0.10), 0.03, mat="dark", segs=4)
    # lagging / stiffener rings
    nr = max(2, int(round((xb - xa - 2 * head) / (1.2 * d if col else 2.2 * d)))) + 1
    for i in range(nr):
        x = xa + head + (xb - xa - 2 * head) * (i + 0.5) / nr
        if min(abs(x - s) for s in sx) > 0.5:
            m.cyl(R + 0.04, 0.10, axis='X', at=(x, 0, zc), segs=16, mat="metal")
    # nozzles on the crown, manway on the left flank, end nozzle
    for f, r in ((0.36, 0.22), (0.08, 0.30), (-0.22, 0.16)):
        x = f * L
        m.cyl(r, 0.42, axis='Z', at=(x, 0, zc + R + 0.16), segs=8, mat="body")
        m.cyl(r + 0.09, 0.06, axis='Z', at=(x, 0, zc + R + 0.40), segs=8, mat="metal")
    m.cyl(0.38, 0.40, axis='Y', at=(-0.08 * L, R + 0.05, zc + 0.1), segs=10, mat="body")
    m.cyl(0.46, 0.07, axis='Y', at=(-0.08 * L, R + 0.27, zc + 0.1), segs=10, mat="metal")
    m.cyl(0.20, 0.36, axis='X', at=(xb + 0.10, 0, zc), segs=8, mat="body")
    m.cyl(0.30, 0.06, axis='X', at=(xb + 0.30, 0, zc), segs=8, mat="metal")
    # lifting trunnions
    for x in (0.40 * L, -0.34 * L):
        for s in (1, -1):
            m.cyl(0.20, 0.30, axis='Y', at=(x, s * (R + 0.12), zc), segs=8, mat="metal")
            m.cyl(0.27, 0.04, axis='Y', at=(x, s * (R + 0.28), zc), segs=8, mat="metal")
    if col:
        m.pipe([(xb - head, 0.45 * R, zc + R * 0.95), (xa + head + 0.5, 0.45 * R, zc + R * 0.95),
                (xa + head + 0.5, 0.75 * R, zc + R * 0.72)], 0.13, mat="metal", segs=6)
    b.commit("vessel", m)
    b.socket("top", at=(0, 0, zc + R))
    b.socket("front", at=(L / 2, 0, 0))
    b.socket("rear", at=(-L / 2, 0, 0))
    b.socket("saddle_f", at=(sx[0], 0, 0))
    b.socket("saddle_r", at=(sx[1], 0, 0))


@part("Load.Transformer", show=[{}, dict(length=8.0, width=3.0, height=4.2)])
def load_transformer(b, length=6.0, width=2.6, height=3.4, radiators=True):
    """Large power transformer (100-400 MVA class) as a heavy load: ribbed oil tank on a skid base,
    bolted lid, three tall ribbed HV bushings and three short LV bushings, conservator (expansion
    tank) on brackets above the lid, control cabinet on the front end and detachable radiator banks
    along both long sides.
    ORIGIN: centre of the underside of the skid.
    Extent: x +-length/2 (+0.3 cabinet), y +-width/2 (+0.75 each side with radiators), z 0 .. height
    (tank lid) + 1.9 (HV bushing tips).
    Params: length, width, height (of the TANK incl. skid, i.e. lid level), radiators (False = stripped
    for transport: bare ribbed tank with blanked header stubs).
    Sockets: top (lid centre)."""
    L, W, H = float(length), float(width), float(height)
    m = b.buf()
    for s in (1, -1):
        m.box((L + 0.3, 0.26, 0.30), at=(0, s * (W / 2 - 0.35), 0), origin='b', mat="dark")
    for x in (-L / 2 + 0.3, 0, L / 2 - 0.3):
        m.box((0.24, W + 0.1, 0.22), at=(x, 0, 0.04), origin='b', mat="dark")
    m.box((L, W, H - 0.30), at=(0, 0, 0.30), origin='b', mat="body")
    m.box((L + 0.12, W + 0.12, 0.09), at=(0, 0, H - 0.09), origin='b', mat="metal")
    n = max(3, int(round(L / 0.85)))
    for i in range(n + 1):                                       # tank stiffener ribs
        x = -L / 2 + 0.12 + (L - 0.24) * i / n
        for s in (1, -1):
            m.box((0.09, 0.10, H - 0.55), at=(x, s * (W / 2 + 0.05), 0.38), origin='b', mat="body")
    for s in (1, -1):                                            # end ribs
        for y in (-W / 4, W / 4):
            m.box((0.10, 0.09, H - 0.55), at=(s * (L / 2 + 0.05), y, 0.38), origin='b', mat="body")
    # radiator banks
    rl = 0.62 * L
    zr0, zr1 = 0.55, H - 0.35
    for s in (1, -1):
        for z in (zr0 + 0.15, zr1 - 0.15):
            m.tube((-rl / 2, s * (W / 2 + 0.1), z), (rl / 2, s * (W / 2 + 0.1), z), 0.09, mat="metal", segs=6)
        if radiators:
            nf = max(4, int(round(rl / 0.24)))
            for i in range(nf):
                x = -rl / 2 + rl * (i + 0.5) / nf
                m.box((0.05, 0.50, zr1 - zr0), at=(x, s * (W / 2 + 0.47), zr0), origin='b', mat="metal")
            for z in (zr0 + 0.15, zr1 - 0.15):
                m.box((rl, 0.10, 0.12), at=(0, s * (W / 2 + 0.47), z - 0.06), origin='b', mat="dark")
    # bushings
    hv = [(0.16, 0.0), (0.24, 0.10), (0.15, 0.45), (0.22, 0.55), (0.13, 0.95), (0.19, 1.05), (0.10, 1.50),
          (0.05, 1.85), (0.0, 1.90)]
    lv = [(0.12, 0.0), (0.17, 0.08), (0.10, 0.32), (0.14, 0.40), (0.05, 0.70), (0.0, 0.72)]
    for i in (-1, 0, 1):
        m.lathe(hv, axis='Z', at=(i * 0.22 * L + 0.08 * L, -W * 0.22, H), rot=(8, 0, 0), segs=8, mat="cargo")
        m.lathe(lv, axis='Z', at=(i * 0.13 * L + 0.12 * L, W * 0.30, H), segs=6, mat="cargo")
    # conservator on brackets, pipe to the lid
    cr, cl = 0.16 * W, 0.50 * L
    cz = H + 0.85 + cr
    cx = -0.20 * L
    m.cyl(cr, cl, axis='X', at=(cx, W * 0.18, cz), segs=12, mat="body")
    for x in (cx - cl * 0.35, cx + cl * 0.35):
        m.beam((x, W * 0.18, H), (x, W * 0.18, cz - cr * 0.8), 0.10, 0.34, mat="metal", up=(1, 0, 0))
    m.pipe([(cx + cl / 2 - 0.2, W * 0.18, cz - cr), (cx + cl / 2 + 0.25, W * 0.18, cz - cr - 0.3),
            (cx + cl / 2 + 0.25, W * 0.05, H)], 0.05, mat="metal", segs=5)
    # control cabinet + tap changer drive
    m.box((0.30, 0.9, 1.2), at=(L / 2 + 0.15, -W * 0.18, 0.9), origin='b', mat="metal")
    m.box((0.5, 0.5, 0.35), at=(L / 2 - 0.5, W * 0.05, H), origin='b', mat="metal")
    b.commit("transformer", m)
    b.socket("top", at=(0, 0, H))


@part("Load.BridgeBeam", show=[{}, dict(length=30.0, n=2)])
def load_bridge_beam(b, length=24.0, depth=0.0, n=1, spacing=1.6, bolster=0.45):
    """Precast prestressed concrete bridge girder (bulb-T / I-girder) as a long load: I-section with
    solid end blocks and lifting loops, standing upright on two timber bolster stacks and held by
    steel A-frame props.  n > 1 = several girders side by side (spacing centre to centre).
    ORIGIN: centre of the underside of the bolsters.
    Extent: x +-length/2, y +-max(1.25, (n-1)*spacing/2 + 0.75), z 0 .. bolster + depth (+0.15 loops).
    Params: length (12-40), depth (girder depth; 0 = length/18 clamped to 0.9 .. 2.2, the usual
    span/depth ratio), n, spacing, bolster (height of the timber bolster stacks = clearance under the
    girder soffit; 0.45 clears a P.PowerPack.SPMT exhaust by 0.15).
    Sockets: top (top flange centre), bolster_f, bolster_r (bolster centres at z=0)."""
    L = float(length)
    D = float(depth) if depth else max(0.9, min(2.2, L / 18.0))
    n = max(1, int(n))
    zb = max(0.15, float(bolster))
    wb, wt, tw = 0.70, 1.05, 0.20
    prof = [(-wb / 2, 0), (wb / 2, 0), (wb / 2, 0.20), (tw / 2, 0.42), (tw / 2, D - 0.30), (wt / 2, D - 0.14),
            (wt / 2, D), (-wt / 2, D), (-wt / 2, D - 0.14), (-tw / 2, D - 0.30), (-tw / 2, 0.42), (-wb / 2, 0.20)]
    half = max(1.25, (n - 1) * spacing / 2 + 0.75)
    xbol = 0.30 * L
    m = b.buf()
    for i in range(n):
        y = (i - (n - 1) / 2) * spacing
        m.extrude(prof, L - 1.6, plane='YZ', at=(0, y, zb), mat="cargo")
        for s in (1, -1):
            m.box((0.8, wb, D - 0.14), at=(s * (L / 2 - 0.4), y, zb), origin='b', mat="cargo")      # end block
            m.box((0.8, wt, 0.14), at=(s * (L / 2 - 0.4), y, zb + D - 0.14), origin='b', mat="cargo")
            m.box((0.30, 0.05, 0.15), at=(s * (L / 2 - 2.0), y, zb + D), origin='b', mat="metal")   # lifting loop
    for s in (1, -1):
        x = s * xbol
        m.box((0.34, 2 * half, zb / 2), at=(x, 0, 0), origin='b', mat="dark")
        m.box((0.26, 2 * half, zb / 2), at=(x, 0, zb / 2), origin='b', mat="cargo")
        # A-frame props to the outermost webs
        yo = (n - 1) / 2 * spacing
        for q in (1, -1):
            m.beam((x, q * (half - 0.08), zb), (x, q * (yo + tw / 2 + 0.04), zb + D - 0.40), 0.10, mat="accent",
                   up=(1, 0, 0))
        m.box((0.12, 2 * (yo + wt / 2) + 0.1, 0.08), at=(x, 0, zb + D), origin='b', mat="accent")   # top clamp
    b.commit("beam", m)
    b.socket("top", at=(0, 0, zb + D))
    b.socket("bolster_f", at=(xbol, 0, 0))
    b.socket("bolster_r", at=(-xbol, 0, 0))


@part("Load.Module", show=[{}, dict(length=16.0, width=6.0, height=7.0, levels=3)])
def load_module(b, length=10.0, width=4.5, height=5.0, levels=2):
    """Pre-assembled pipe-rack / process module (the classic SPMT cargo on a plant construction site):
    braced steel frame on a skid base, pipe runs of mixed diameters on every level, an expansion loop
    standing above the top level, a horizontal drum in the bottom tier and a grated walkway with
    handrail along one top edge.  Besides the two side skid beams there are two inner skid runners at
    y = +-min(width/2 - 0.15, 1.1), so that the module visibly bears on a 2.43 m wide transporter deck;
    the largest pipe radius is capped at 0.07 * width.
    ORIGIN: centre of the underside of the skid beams.
    Extent: x +-length/2 (pipes +0.3), y +-width/2, z 0 .. height (+1.1 handrail / loop).
    Params: length, width, height (top steel), levels (pipe levels above the skid, 1-4).
    Sockets: top (centre at top-steel level)."""
    L, W, H = float(length), float(width), float(height)
    levels = max(1, min(4, int(levels)))
    nb = max(2, int(round(L / 4.0)))
    xs = [-L / 2 + 0.15 + (L - 0.3) * i / nb for i in range(nb + 1)]
    yc = W / 2 - 0.15
    z0 = 0.40
    zl = [z0 + (H - z0) * k / levels for k in range(1, levels + 1)]
    m = b.buf()
    f = b.buf()
    f.box((L, 0.30, z0), at=(0, yc, 0), origin='b', mat="body")                       # skid beam
    yi = min(yc, 1.1)
    if yc - yi > 0.3:
        f.box((L, 0.24, z0 - 0.05), at=(0, yi, 0), origin='b', mat="dark")             # inner skid runner
    for x in xs:
        f.beam((x, yc, z0), (x, yc, H), 0.28, mat="body", up=(1, 0, 0))                # column
    for z in zl:
        f.box((L, 0.20, 0.26), at=(0, yc, z - 0.26), origin='b', mat="body")           # longitudinal
    zz = [z0] + zl
    for k in range(levels):                                                           # side bracing
        for i in range(nb):
            if (i + k) % 2 == 0:
                a, c = (xs[i], zz[k]), (xs[i + 1], zz[k + 1] - 0.26)
                if i % 2:
                    a, c = (xs[i], zz[k + 1] - 0.26), (xs[i + 1], zz[k])
                f.beam((a[0], yc, a[1]), (c[0], yc, c[1]), 0.12, mat="body", up=(0, 1, 0))
    f.mirrored('Y')
    m.merge(f)
    for x in xs:
        m.box((0.26, W - 0.3, 0.30), at=(x, 0, 0.05), origin='b', mat="body")
        for z in zl:
            m.box((0.22, W - 0.3, 0.26), at=(x, 0, z - 0.26), origin='b', mat="body")
    # pipes: (radius, material) laid across the width on each level
    sets = [[(0.30, "metal"), (0.14, "body"), (0.14, "metal"), (0.42, "body"), (0.20, "metal")],
            [(0.18, "metal"), (0.36, "metal"), (0.12, "body"), (0.24, "body"), (0.12, "metal"), (0.16, "body")],
            [(0.45, "body"), (0.15, "metal"), (0.25, "metal"), (0.15, "body")]]
    looped = False
    for k, z in enumerate(zl):
        ps = sets[k % len(sets)]
        if k == levels - 1:
            ps = ps[:-1]                                   # leave the walkway strip free on the top level
        span = W - 1.0 - (0.9 if k == levels - 1 else 0.0)
        ps = [(min(r, 0.07 * W), mat) for r, mat in ps]
        tot = sum(2 * r for r, _ in ps)
        gap = max(0.05, (span - tot) / max(1, len(ps) - 1))
        y = -W / 2 + 0.5
        for j, (r, mat) in enumerate(ps):
            y += r
            if y + r > W / 2 - 0.4:
                break
            over = 0.30 if (j + k) % 2 == 0 else 0.12
            m.tube((-L / 2 - over, y, z + r), (L / 2 + over, y, z + r), r, mat=mat, segs=8)
            if k == levels - 1 and not looped and r <= 0.2:     # expansion loop above the top level
                looped = True
                xl = xs[len(xs) // 2] - 0.9
                m.pipe([(xl, y, z + r), (xl, y, z + 1.0), (xl + 1.8, y, z + 1.0), (xl + 1.8, y, z + r)], r,
                       mat=mat, segs=6)
            y += r + gap
    # drum in the bottom tier (first bay), on two saddles
    dr = min(0.75, (zl[0] - 0.26 - z0) * 0.42, W * 0.22)
    if dr > 0.35 and xs[1] - xs[0] > 2.0:
        dx = (xs[0] + xs[1]) / 2
        dl = (xs[1] - xs[0]) - 0.9
        dp = [(0.0, -dl / 2), (dr * 0.7, -dl / 2 + 0.12), (dr, -dl / 2 + 0.32), (dr, dl / 2 - 0.32),
              (dr * 0.7, dl / 2 - 0.12), (0.0, dl / 2)]
        m.lathe(dp, axis='X', at=(dx, -W * 0.12, z0 + 0.22 + dr), segs=12, mat="metal")
        for s in (1, -1):
            m.box((0.2, dr * 1.5, 0.30), at=(dx + s * dl * 0.3, -W * 0.12, z0), origin='b', mat="dark")
        m.box((dl + 0.6, 0.25, 0.20), at=(dx, -W * 0.12, 0.22), origin='b', mat="body")
    # walkway + handrail along the +Y top edge
    yw = W / 2 - 0.55
    m.box((L - 0.2, 0.8, 0.05), at=(0, yw, H), origin='b', mat="dark")
    m.handrail([(-L / 2 + 0.1, W / 2 - 0.12, H), (L / 2 - 0.1, W / 2 - 0.12, H)], post_every=2.5)
    b.commit("module", m)
    b.socket("top", at=(0, 0, H))


# ------------------------------------------------------------------------------------------------
# light-vehicle cab varieties (same lower body and rear cut face as P.Cab.Light, other glasshouses)
# ------------------------------------------------------------------------------------------------
def _light_cab(b, crew, xc, xcd, nose, gt, roof, hw_gt, hw_roof, mid=None, glass_top=None):
    """Front half of a light vehicle with P.Cab.Light's lower body (sill, belt line, half width, arches,
    rails, bumper) and a glasshouse described by gt / roof (heights of the glass top and the roof) and
    their half widths.  nose = (xf, zg1, xcowl, xgt, xrf).  mid = optional extra shell level (z, hw)
    between gt and roof.  Sockets as P.Cab.Light."""
    HW, SILL, BELT = _lt.HW, _lt.SILL, _lt.BELT
    xf, zg1, xcowl, xgt, xrf = nose
    m = b.buf()
    prof = ([(xf - 0.2, SILL), (xf - 0.03, 0.50), (xf, 0.64), (xf, zg1), (xf - 0.11, zg1 + 0.065), (xcowl, BELT),
             (xc, BELT), (xc, SILL)] + _lt._arch(0.0))
    _side_extrude(m, prof, HW, c=0.1, front_x=xf - 0.21)
    _lt._arch_trim(m, 0.0)
    lv = [(BELT, xc, xcowl, HW, 0.1, 0.0), (gt, xc, xgt, hw_gt, 0.1, 0.0)]
    if mid:
        t = (mid[0] - gt) / (roof - gt)
        lv.append((mid[0], xc, xgt + (xrf - xgt) * t, mid[1], 0.1, 0.0))
    lv.append((roof, xc, xrf, hw_roof, 0.1, 0.0))
    sh = _Shell(lv).build(m)
    zs1 = (gt - 0.06) if glass_top is None else glass_top
    sh.front(m, BELT + 0.04, gt - 0.03, margin=0.02)
    sh.side(m, xcd + 0.06, ('f', 0.08), BELT + 0.05, zs1)
    if crew:
        sh.side(m, xc + 0.12, xcd - 0.06, BELT + 0.05, zs1)
    sh.rear(m, BELT + 0.1, min(gt - 0.10, BELT + 0.50), half=0.62)
    # grille, headlights, bumper bar
    zb = _lt.Z_BUMP
    _pane(m, [(xf, -0.5, 0.68), (xf, 0.5, 0.68), (xf, 0.5, zg1 - 0.04), (xf, -0.5, zg1 - 0.04)], (1, 0, 0),
          mat="dark")
    for s in (1, -1):
        _pane(m, [(xf, s * 0.55, zg1 - 0.24), (xf, s * 0.85, zg1 - 0.24), (xf, s * 0.85, zg1 - 0.04),
                  (xf, s * 0.55, zg1 - 0.04)], (1, 0, 0), t=0.03, mat="glass")
        _pane(m, [(xf, s * (HW - 0.1), zb[0]), (xf - 0.1, s * HW, zb[0]), (xf - 0.1, s * HW, zb[1]),
                  (xf, s * (HW - 0.1), zb[1])], (1, s, 0), t=0.06, mat="dark")
    _pane(m, [(xf, -HW + 0.1, zb[0]), (xf, HW - 0.1, zb[0]), (xf, HW - 0.1, zb[1]), (xf, -HW + 0.1, zb[1])],
          (1, 0, 0), t=0.06, mat="dark")
    # door seams, handles, side steps
    xdf = min(-_lt.DX_ARCH - 0.08, xcowl - 0.1)
    seams = [xdf, xcd] + ([xc + 0.06] if crew else [])
    for s in (1, -1):
        for x in seams:
            _srect(m, x, x + 0.025, SILL + 0.05, BELT, s * HW)
        _srect(m, xcd + 0.08, xcd + 0.24, BELT - 0.13, BELT - 0.09, s * HW, mat="metal", t=0.025)
        if crew:
            _srect(m, xc + 0.14, xc + 0.30, BELT - 0.13, BELT - 0.09, s * HW, mat="metal", t=0.025)
        m.box((xdf - xc - 0.1, 0.13, 0.05), at=((xdf + xc) / 2 - 0.05, s * (HW - 0.03), SILL - 0.1), origin='b',
              mat="dark")
    _lt._rails(m, xf - 0.35, xc)
    _mirrors(m, xcowl - 0.12, HW, BELT + 0.17, reach=0.1, h=0.22, w=0.13)
    b.commit("cab", m)
    for s, n in ((1, "l"), (-1, "r")):
        b.light("head_" + n, "head", at=(xf + 0.06, s * 0.7, zg1 - 0.14), pitch=-6)
    b.socket("back", at=(xc, 0, 0))
    b.socket("floor", at=(xc, 0, SILL))
    b.socket("axle_front", at=(0, 0, _lt.AXZ))
    b.socket("roof", at=((xc + xrf) / 2, 0, roof))


@part("Cab.Light.Pickup", show=[{}, dict(crew=False)])
def cab_light_pickup(b, crew=True):
    """Modern pickup cab (Hilux / Ranger / D-Max class): the low-roof variety of P.Cab.Light.  Same
    lower body, nose, wheel arches and rear cut-face section up to the belt line (so P.Body.Pickup.Bed
    and P.Body.Light.Tray mate with it), but a shallow glasshouse - belt 1.22, roof 1.75, glass band
    0.38 m - with a faster windscreen, and a 0.15 m shorter crew cab.  Meant to be mounted with 0.08 m
    of extra ride height (4x4 stance: belt 1.30, roof 1.83).
    ORIGIN: on the GROUND, centreline, x=0 at the FRONT AXLE.
    Extent: x +1.01 (bumper) .. -2.50 (rear cut face; crew=False: -1.85); width 1.95 (2.00 over arch
    flares, mirrors +-1.14); z 0.30 (rails; sill 0.42) .. 1.75.
    Params: crew (four-door double cab; False = two-door single cab).
    Sockets (as P.Cab.Light): back (rear cut face on the GROUND), floor (cut face at sill height 0.42),
    axle_front (0, 0, 0.37), roof (centre of the roof panel)."""
    xc = -2.50 if crew else _lt.X_CUT
    xcd = -1.66 if crew else _lt.X_CUT + 0.12
    _light_cab(b, crew, xc, xcd, (0.95, 1.06, -0.32, -0.68, -0.80), gt=1.67, roof=1.75,
               hw_gt=0.885, hw_roof=0.75)


@part("Cab.Light.Van", show=[{}])
def cab_light_van(b):
    """Integral panel-van front (Sprinter / Transit / Crafter class): the tall-roof variety of
    P.Cab.Light(nose='van').  Same lower body, short falling bonnet and rear cut face up to the belt
    line, but a van-height cab: big raked windscreen 0.85 m tall to a header at 2.07, roof at 2.19
    (P.Cab.Light: 1.93), so that the roof runs almost flat into P.Body.Van.Rear (2.35; the body's own
    roof fairing then only shows as a 0.16 m step; 0.46 m to the 2.65 high roof).  The side section at
    the cut face matches P.Body.Van.Rear (half width 0.835 at z=2.07).
    ORIGIN: on the GROUND, centreline, x=0 at the FRONT AXLE.
    Extent: x +0.86 (bumper) .. -1.85 (rear cut face); width 1.95 (2.00 over flares, mirrors +-1.14);
    z 0.30 (rails; sill 0.42) .. 2.19.
    Sockets (as P.Cab.Light): back, floor, axle_front, roof."""
    _light_cab(b, False, _lt.X_CUT, _lt.X_CUT + 0.12, (0.80, 0.92, 0.10, -0.48, -0.62), gt=2.07, roof=2.19,
               hw_gt=0.835, hw_roof=0.66, mid=(2.13, 0.815), glass_top=1.86)
