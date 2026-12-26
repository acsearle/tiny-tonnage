"""Special-purpose parts: outriggers, truck loader crane, heavy-transport loads and two light-vehicle cab
varieties (P.Outrigger, P.Crane.Loader, P.Mast.Auger, P.Crane.Deck.Rigged, P.Load.Vessel, P.Load.Transformer, P.Load.BridgeBeam, P.Load.Module,
P.Cab.Light.Pickup, P.Cab.Light.Van).

Loads have their ORIGIN at the centre of their bottom (support) face, so they drop straight onto a
'load' / 'deck' socket (SPMT deck, low-loader well, flat wagon)."""
from math import sin, cos, asin, degrees, radians, hypot, ceil, floor
from mathutils import Vector
from mvk.core import part, STD, local_matrix
from mvk.parts.implements import auger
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
def _ram(b, name, p0, p1, r, lengths, on0, on1):
    """Hydraulic cylinder between a pin p0 on object on0 and p1 on on1 (item space): barrel and rod aimed at each other,
    with a stretched middle stage when the stroke is longer than a plain cylinder allows."""
    lo, hi = min(lengths), max(lengths)
    barrel = 0.9 * lo
    rod = min(hi - barrel + 0.08 * lo, 0.95 * lo)
    mb, mr = b.buf(), b.buf()
    mb.tube((0, 0, 0), (barrel, 0, 0), r, mat="metal")
    mr.tube((0, 0, 0), (rod, 0, 0), r * 0.55, mat="metal")
    b.aimed(name + "_barrel", mb, p0, p1, name + "_rod", parent=on0)
    if barrel + rod < hi:
        ms = b.buf()
        ms.tube((0, 0, 0), (1 - 0.8 * rod / hi, 0, 0), r * 0.8, mat="metal")
        b.aimed(name + "_sleeve", ms, p0, p1, name + "_rod", parent=on0, stretch=True)
    b.aimed(name + "_rod", mr, p1, p0, name + "_barrel", parent=on1)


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
    RIG: slew (yaw, no limits; the stowed pose stands at +90), boom (-5..75), stick (outer boom relative to the main boom,
    -110..0; 173 = folded), extend, extend2 .. (0 = in), hoist (hook below the boom tip, -6 .. -0.45), tip.
    Sockets: mount (origin), hook, top (boom pivot)."""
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
    stowed = pose == 'stowed'
    piv = b.joint("slew", "yaw", rot=(0, 0, slew + (90 if stowed else 0)), rate=10)
    c = b.buf()
    c.box((0.34, 0.34, column - 0.45), at=(0, 0, 0.55), origin='b', mat="body", taper=(0.8, 0.9))
    P = (0.0, 0.0, column + 0.10)                                                        # boom pivot
    c.cyl(0.11, 0.50, axis='Y', at=P, mat="metal", segs=8)
    b.commit("column", c, parent=piv)
    L1 = 2.3 * k                                                                         # main boom
    L2 = 2.1 * k                                                                         # outer boom (retracted)
    # full telescopic extension: what is missing to `reach` with the booms in the 'reach' pose
    e_full = max(0.5, (reach - (L1 * cos(radians(25)) + L2 * cos(radians(8)))) / cos(radians(8)))
    if stowed:
        a1 = -degrees(asin(max(0.3, min(0.95, column / L1))))
        a2, ext = a1 + 173.0, 0.0
        L2 = min(L2, L1 - 0.15)
    elif pose == 'work':
        a1, a2, ext = 40.0, -20.0, 0.45
    elif pose == 'lift':
        a1, a2, ext = 65.0, 6.0, 0.45
    else:
        a1, a2, ext = 25.0, 8.0, 1.0
    bj = b.joint("boom", "pitch", at=P, rot=(0, -a1, 0), parent=piv, min=min(floor(a1), -5), max=75, rate=12)
    c = b.buf()
    c.box((L1, 0.26, 0.34), at=(L1 / 2, 0, 0), mat="body")
    c.cyl(0.10, 0.44, axis='Y', at=(L1, 0, 0), mat="metal", segs=8)
    b.commit("boom", c, parent=bj)
    # outer boom is offset sideways when folded so that it lies beside the main boom
    yo = 0.30 if stowed else 0.0
    sj = b.joint("stick", "pitch", at=(L1, 0, 0), rot=(0, a1 - a2, 0), parent=bj, min=-110, max=173 if stowed else 0, rate=18)
    b.box("stick", (L2, 0.22, 0.28), at=(L2 / 2, yo, 0), parent=sj)
    # telescopic stages, each sliding in the one before; 0 = retracted
    n = max(1, min(4, ceil(e_full / (L2 - 0.1) - 0.03)))
    par, Ls = sj, e_full / n + 0.05
    for i in range(n):
        par = b.joint("extend" + (str(i + 1) if i else ""), "forward", at=(e_full * ext / n, 0, 0), parent=par, min=0,
                      max=round(e_full / n, 2), rate=0.5)
        b.box(f"stage_{i + 1}", (Ls, 0.18 - 0.034 * i, 0.23 - 0.045 * i), at=(L2 + 0.03 * (i + 1) - Ls / 2, yo, 0),
              mat="metal", parent=par)
    x_tip = L2 + 0.03 * n - 0.06
    # the hook hangs plumb: `jib` rides on the boom tip without turning with it
    b.rig(b.empty("jib_pin", at=(x_tip, yo, 0), parent=par), name="jib_pin")
    b.rig(b.empty("jib_ref", at=(x_tip - 1.0, yo, 0), parent=par), name="jib_ref")
    to_piv = local_matrix(piv).inverted() @ local_matrix(par)
    jib = b.rig(b.empty("jib", at=to_piv @ Vector((x_tip, yo, 0)), parent=piv), name="jib",
                circles=[["jib_pin", 0.0], ["jib_ref", 1.0]], side=-1)
    drop = 0.45 if stowed else 0.9
    hj = b.joint("hoist", "up", at=(0, 0, -drop), parent=jib, min=-6, max=-0.45, rate=0.6)
    b.box("hook", (0.16, 0.10, 0.28), at=(0, 0, 0), origin='b', mat="accent", parent=hj)
    b.rig(b.empty("tip", parent=hj), name="tip")
    b.rig(b.empty("hook_eye", at=(0, 0, 0.25), parent=hj), name="hook_eye")
    t = local_matrix(jib).translation
    rope = b.buf()
    rope.tube((0, 0, 0), (1, 0, 0), 0.025, mat="dark", segs=5)
    b.aimed("rope", rope, t, t - Vector((0, 0, drop - 0.25)), "hook_eye", parent=jib, stretch=True)
    # cylinders: base -> main boom, main boom -> outer boom
    J = local_matrix(piv)
    lug = Vector((0.45 * L1, 0, -0.12))

    def reach_of(a):
        q = (P[0] + lug.x * cos(radians(a)) - lug.z * sin(radians(a)), P[2] + lug.x * sin(radians(a)) + lug.z * cos(radians(a)))
        return hypot(q[0] - 0.18, q[1] - 0.85)
    _ram(b, "ram_boom", J @ Vector((0.18, 0, 0.85)), local_matrix(bj) @ lug, 0.08, [reach_of(a) for a in range(min(floor(a1), -5), 76, 5)],
         piv, bj)
    if not stowed:
        u, v = Vector((0.35 * L1 - L1, 0, 0.22)), Vector((0.40 * L2, 0, 0.20))

        def reach_of2(a):
            return hypot(v.x * cos(radians(a)) - v.z * sin(radians(a)) - u.x, v.x * sin(radians(a)) + v.z * cos(radians(a)) - u.z)
        _ram(b, "ram_stick", local_matrix(bj) @ (u + Vector((L1, 0, 0))), local_matrix(sj) @ v, 0.07,
             [reach_of2(a) for a in range(-110, 1, 5)], bj, sj)
    b.socket("mount", at=(0, 0, 0))
    b.socket("top", at=P)
    b.socket("hook", parent=hj)


@part("Mast.Auger")
def mast_auger(b, height=9.0, section=0.6, head=5.0, auger_d=0.6, auger_len=5.0, tool=True):
    """Drill mast of the auger truck with a rotary head that slides: P.Mast.Drill, but only the fixed parts, plus the
    head carriage and (tool=True) the P.Auger on the rig joints `drill` and `spin`.
    ORIGIN, axes: as P.Mast.Drill (foot pin; mast along +X, working face +Z).  head = distance of the head from the foot.
    RIG: drill (up, = distance of the head from the foot along the mast; lower = deeper), spin (yaw, no limits).
    Sockets: tool (under the spindle), top."""
    H, sw, k = height, section, section / 0.8
    m = b.buf()
    x1, zt = 0.9 * k, sw / 2
    for sy in (-1, 1):
        m.extrude([(-0.25 * k, -0.2 * k), (0.0, -0.3 * k), (x1, -sw / 2), (x1, sw / 2), (0.0, 0.3 * k), (-0.25 * k, 0.2 * k)],
                  0.08 * k, plane='XZ', at=(0, sy * (sw / 2 - 0.04 * k), 0))
        m.beam((x1 - 0.1 * k, sy * 0.3 * k, zt + 0.05 * k), (H - 0.1 * k, sy * 0.3 * k, zt + 0.05 * k), 0.08 * k, 0.1 * k,
               mat="metal")                                                               # guide rails
        m.cyl(0.33 * k, 0.1 * k, axis='Y', at=(H + 0.1 * k, sy * 0.18 * k, sy * zt + 0.07 * k), segs=12, mat="metal")
    m.cyl(0.11 * k, sw + 0.2 * k, axis='Y', segs=8, mat="metal")
    m.truss((x1 - 0.1 * k, 0, 0), (H - 0.1 * k, 0, 0), sw, sw, chord=0.11 * k, brace=0.06 * k,
            bays=max(3, int(round((H - x1) / max(1.0, H / 10.0)))))
    m.box((0.4 * k, sw + 0.1 * k, sw + 0.1 * k), at=(H + 0.1 * k, 0, 0.0))
    m.tube((x1, -(sw / 2 + 0.14 * k), 0), (0.55 * H, -(sw / 2 + 0.14 * k), 0), 0.08 * k, mat="metal")       # feed cylinder
    b.commit("mast", m)
    along = b.rig(b.empty("mast_axis", rot=(0, 90, 0)), name="mast_axis")               # its +Z runs up the mast
    lo, hi = round(1.6 * k, 2), round(0.88 * H, 2)
    dj = b.joint("drill", "up", at=(0, 0, max(lo, min(hi, head))), parent=along, min=lo, max=hi, rate=0.5)
    # carriage in mast axes, head at x = 0:  +X of the mast = +Z of the joint
    h = b.buf()
    h.box((0.9 * k, 0.9 * k, 0.16 * k), at=(0, 0, zt + 0.16 * k))
    h.box((0.8 * k, 0.7 * k, 0.62 * k), at=(-0.05 * k, 0, zt + 0.52 * k), mat="accent")
    h.cyl(0.2 * k, 0.5 * k, axis='Y', at=(0.12 * k, 0.55 * k, zt + 0.55 * k), segs=10, mat="metal")
    h.cyl(0.14 * k, 0.3 * k, axis='X', at=(-0.55 * k, 0, zt + 0.55 * k), segs=8, mat="metal")
    b.commit("head", h, rot=(0, -90, 0), parent=dj)
    b.rig(b.empty("head_eye", at=(-zt - 0.6 * k, 0.18 * k, 0.4 * k), parent=dj), name="head_eye")
    rope = b.buf()
    rope.tube((0, 0, 0), (1, 0, 0), 0.02, mat="dark", segs=4)
    hx = dj.matrix_basis.translation.z
    b.aimed("rope", rope, (H + 0.1 * k, 0.18 * k, zt + 0.43 * k), (hx + 0.4 * k, 0.18 * k, zt + 0.6 * k), "head_eye", stretch=True)
    if tool:
        a = auger(length=auger_len, d=auger_d)
        b.add(a, name="auger", parent=b.joint("spin", "yaw", at=(-zt - 0.55 * k, 0, -0.7 * k), parent=dj, rate=240))
        b.rig(b.empty("tip", at=(-zt - 0.55 * k, 0, -0.7 * k - auger_len), parent=dj), name="tip")
    b.socket("tool", at=(hx - 0.7 * k, 0, zt + 0.55 * k), rot=(0, 90, 0))
    b.socket("top", at=(H + 0.3 * k, 0, 0))


@part("Crane.Deck.Rigged", show=[{}, dict(luff=48, slew=20)], tags=("marine",))
def crane_deck_rigged(b, reach=24.0, height=12.0, luff=5.0, slew=0.0, hook_drop=None, tag=""):
    """P.Crane.Deck (ship's pedestal crane) that moves; same origin, size, parameters and sockets.
    RIG, each with the suffix `tag`: slew, boom (0..75), hoist (hook below the jib head), tip (hook).
    The hoist rope passes over the jib head, so the hook stays plumb."""
    R, H, la = float(reach), float(height), max(0.0, min(75.0, float(luff)))
    J, jp = max(R - 2.2, 4.0), Vector((2.2, 0.0, 1.1))
    m = b.buf()
    m.lathe([(1.5, 0.0), (1.3, H - 0.6), (1.75, H - 0.5), (1.75, H)], axis='Z', segs=14)
    m.box((3.6, 3.6, 0.25), origin='b')
    b.commit("pedestal", m)
    piv = b.joint("slew" + tag, "yaw", at=(0, 0, H), rot=(0, 0, slew), rate=5)
    h = b.buf()
    h.box((4.2, 3.6, 4.4), at=(-0.5, 0, 0.1), origin='b', taper=(0.85, 0.9))
    h.box((2.6, 2.6, 1.0), at=(-1.2, 0, 4.5), origin='b', taper=(0.7, 0.8))
    for sy in (1, -1):
        h.beam((-1.8, sy * 1.0, 4.4), (-0.6, sy * 0.5, 6.4), 0.3)
        h.beam((0.6, sy * 1.0, 4.4), (-0.6, sy * 0.5, 6.4), 0.25)
        h.box((1.4, 0.3, 1.4), at=(1.9, sy * 1.25, 0.1), origin='b', taper=(0.5, 1))                # jib foot brackets
    h.cyl(0.4, 1.3, axis='Y', at=(-0.6, 0, 6.4), segs=10, mat="metal")
    h.box((1.9, 1.5, 2.1), at=(1.6, 1.55, 2.0), origin='b')                                          # cab
    h.box((0.08, 1.3, 1.2), at=(2.57, 1.55, 2.7), origin='b', mat="glass")
    for y in (2.32, 0.78):
        h.box((1.5, 0.08, 1.0), at=(1.7, y, 2.85), origin='b', mat="glass")
    h.box((0.08, 1.6, 2.0), at=(-2.493, 0, 1.0), rot=(0, -4, 0), origin='b', mat="dark")             # louvre door
    b.commit("house", h, parent=piv)
    b.light("work", "flood", at=(2.7, 1.55, 2.5), pitch=-35, parent=piv)
    jj = b.joint("boom" + tag, "pitch", at=jp, rot=(0, -la, 0), parent=piv, min=0, max=75, rate=5)
    j = b.buf()
    j.loft([[(f * J, sy * w / 2, z * hh) for sy, z in ((-1, -0.45), (1, -0.45), (1, 0.55), (-1, 0.55))]
            for f, w, hh in ((0.0, 2.2, 0.9), (0.12, 2.2, 1.7), (0.55, 1.8, 1.5), (1.0, 1.1, 0.7))])
    j.cyl(0.45, 1.5, axis='Y', at=(J - 0.2, 0, 0.1), segs=10, mat="metal")
    j.cyl(0.35, 2.5, axis='Y', segs=10, mat="metal")
    b.commit("jib", j, parent=jj)

    def named(name, at, parent, **rec):
        return b.rig(b.empty(name + tag, at=at, parent=parent), name=name + tag, **rec)
    named("jib_luff", (J - 0.3, 0, 0.35), jj)
    named("jib_ref", (J - 2.0, 0, 0), jj)
    tip = jp + Vector((J * cos(radians(la)), 0, J * sin(radians(la))))
    head = named("jib", tip, piv, circles=[["jib_pin" + tag, 0.0], ["jib_ref" + tag, 2.0]], side=-1)
    named("jib_pin", (J, 0, 0), jj)
    drop = float(hook_drop) if hook_drop is not None else max(2.5, 0.5 * (H + tip.z))
    hj = b.joint("hoist" + tag, "up", at=(0, 0, -drop), parent=head, min=-30, max=-2.5, rate=1.5)
    r = b.buf()
    r.box((0.5, 0.7, 0.9), at=(0, 0, 0.5), mat="accent", taper=(0.7, 0.7))
    r.box((0.2, 0.2, 0.5), at=(0, 0, -0.15), mat="metal")
    b.commit("hook", r, parent=hj)
    named("hook_eye", (0, 0, 0.9), hj)
    named("tip", (0, 0, -0.4), hj)
    one, two = b.buf(), b.buf()
    one.tube((0, 0, 0), (1, 0, 0), 0.07, mat="dark", segs=5)
    for sy in (1, -1):
        two.tube((0, sy * 0.45, 0), (1, sy * 0.45, 0), 0.06, mat="dark", segs=5)
    Mp = local_matrix(piv)
    b.aimed("rope" + tag, one, Mp @ tip, Mp @ (tip - Vector((0, 0, drop - 0.9))), "hook_eye" + tag, parent=head, stretch=True)
    b.aimed("luff_rope" + tag, two, Mp @ Vector((-0.6, 0, 6.4)), local_matrix(jj) @ Vector((J - 0.3, 0, 0.35)),
            "jib_luff" + tag, parent=piv, stretch=True)
    b.socket("slew", at=(0, 0, H))
    b.socket("jib_pivot", at=jp, parent=piv)
    b.socket("jib_tip", at=tip, parent=piv)
    b.socket("hook", at=(0, 0, -0.4), parent=hj)
    dr = max(J - 3.0, 1.0)
    hr = 0.7 + 0.8 * min(1.0, (J - dr) / (0.45 * J))                         # jib section depth there
    b.socket("jib_rest", at=(dr, 0, -0.45 * hr), rot=(0, la, 0), parent=jj)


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
        m.extrude(prof, L - 1.6, plane='YZ', at=(0, y, zb), mat="concrete")
        for s in (1, -1):
            m.box((0.8, wb, D - 0.14), at=(s * (L / 2 - 0.4), y, zb), origin='b', mat="concrete")      # end block
            m.box((0.8, wt, 0.14), at=(s * (L / 2 - 0.4), y, zb + D - 0.14), origin='b', mat="concrete")
            m.box((0.30, 0.05, 0.15), at=(s * (L / 2 - 2.0), y, zb + D), origin='b', mat="metal")   # lifting loop
    for s in (1, -1):
        x = s * xbol
        m.box((0.34, 2 * half, zb / 2), at=(x, 0, 0), origin='b', mat="dark")
        m.box((0.26, 2 * half, zb / 2), at=(x, 0, zb / 2), origin='b', mat="timber")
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
                  (xf, s * 0.55, zg1 - 0.04)], (1, 0, 0), t=0.03, mat="lens")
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
