"""Posable arm assemblies built from mvk.parts.implements: backhoe front, face-shovel front, material
handler front, wheel-loader lift arms + bucket, dozer blade + push arms.

All poses are PARAMETERS.  Every linkage is solved in the XZ side plane from the parts' pin sockets, so the
rams (drawn as glue geometry) always span lug to lug; barrel lengths are constant over the pose range.
Angles are in degrees; positive = counter-clockwise seen from the machine's right side, i.e. "up" for a
member pointing forward.  Frame-side ram pins that belong to the carrier vehicle are exported as sockets
("ram_*_base*") - the vehicle should have its lugs there.
"""
from math import sin, cos, radians, degrees, atan2, sqrt, asin
from mvk.core import assembly, STD, sock
from mvk.parts.implements import (
    boom_excavator, stick_excavator, bucket_excavator, boom_shovel, stick_shovel, bucket_shovel,
    boom_material_handler, stick_material_handler, grapple_orange_peel, grapple_clamshell, magnet,
    bucket_loader, arm_loader, bellcrank_loader, blade_dozer, push_arm_dozer, _cylinder, _frame, _pin, _plumb)


# ----------------------------------------------------------------------------------------------
# private 2D helpers
# ----------------------------------------------------------------------------------------------
def _rot(p, a):
    c, s = cos(radians(a)), sin(radians(a))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def _add(p, q): return (p[0] + q[0], p[1] + q[1])
def _sub(p, q): return (p[0] - q[0], p[1] - q[1])
def _len(p): return sqrt(p[0] * p[0] + p[1] * p[1])
def _xz(p, y=0.0): return (p[0], y, p[1])
def _ang(p): return degrees(atan2(p[1], p[0]))
def _clamp(v, lo, hi): return max(lo, min(hi, v))


def _s2(coll, name):
    v = sock(coll, name)
    return (v.x, v.z)


def _circ(a, ra, c, rc, side=1):
    """Intersection of circle (a, ra) with circle (c, rc); side=+1 picks the point to the LEFT of a->c.
    Out-of-reach configurations are clamped (the links then just point at each other)."""
    d = _sub(c, a)
    L = _len(d) or 1e-6
    u = (d[0] / L, d[1] / L)
    Lc = _clamp(L, abs(ra - rc) + 1e-4, ra + rc - 1e-4)
    x = (Lc * Lc + ra * ra - rc * rc) / (2 * Lc)
    h = sqrt(max(0.0, ra * ra - x * x))
    return (a[0] + u[0] * x - u[1] * h * side, a[1] + u[1] * x + u[0] * h * side)


def _ram(m, p0, p1, r, barrel, y=0.0):
    """Hydraulic cylinder from 2D pin p0 (barrel end) to p1 (rod end) at lateral offset y, with pin eyes;
    `barrel` is the constant barrel length."""
    L = _len(_sub(p1, p0))
    if L < 1e-3:
        return
    m.ram(_xz(p0, y), _xz(p1, y), r, mat="body", frac=_clamp(barrel / L, 0.3, 0.93))
    k = _clamp(barrel / L, 0.3, 0.93)
    g0 = (p0[0] + (p1[0] - p0[0]) * (k - 0.08 / L), p0[1] + (p1[1] - p0[1]) * (k - 0.08 / L))
    g1 = (p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k)
    m.tube(_xz(g0, y), _xz(g1, y), r * 1.2, mat="metal")
    for p in (p0, p1):
        m.cyl(r * 1.25, r * 1.7, axis='Y', at=_xz(p, y), segs=8, mat="metal")


def _barrel(lengths):
    """Constant barrel length for a ram whose pin distance ranges over `lengths`."""
    return 0.90 * min(lengths)


def _frange(a, b, n=5):
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def _base_lug(m, p, y, r, s=1.0):
    """Small frame-side bracket drawn under a base pin so the ram does not start in thin air."""
    m.cyl(r * 1.5, r * 2.6, axis='Y', at=_xz(p, y), segs=8, mat="dark")


# ==============================================================================================
# excavator backhoe front
# ==============================================================================================
@assembly("Arm.Backhoe", show=[{}, dict(boom_angle=52, stick_angle=-140, bucket_angle=-120),
                               dict(boom_angle=22, stick_angle=-48, bucket_angle=-25),
                               dict(boom=7.0, stick=3.6, bucket_w=1.8, boom_angle=10, stick_angle=-95,
                                    bucket_angle=-95)])
def arm_backhoe(b, boom=5.7, stick=2.9, bucket_w=1.2, boom_angle=35.0, stick_angle=-100.0, bucket_angle=-60.0):
    """Complete excavator backhoe front: P.Boom.Excavator + P.Stick.Excavator + P.Bucket.Excavator, a pair of
    boom cylinders, the stick cylinder, the bucket cylinder and the idler / H-link four-bar.
    ORIGIN: boom foot pin (centreline).  The arm reaches towards +X.
    Parameters: boom, stick = pin-to-pin lengths; bucket_w = bucket width (bucket radius scales with the
    stick); boom_angle = boom chord above horizontal (-18..65); stick_angle = stick relative to the boom
    chord (-150 tucked in .. -30 stretched out); bucket_angle = bucket relative to the stick (-170 fully
    curled .. +20 open).  Defaults = digging pose; show: dig / tucked carry / reach / deep dig (big).
    Out-of-range angles are clamped.  Cylinder pin-to-pin (default sizes): boom 1.80..3.06 (ratio 1.70),
    stick 2.53..3.74 (1.48); the stick cylinder runs above the boom from the bracket ahead of the bend.
    Extent (default pose): x -0.28..6.43, y +-0.67, z -0.70..4.11 (tucked carry: x ..4.38, z ..5.24;
    reach: x ..9.03, z ..2.90).
    Sockets: "ram_boom_base" frame pin of the boom cylinders, in front of and below the boom foot (PAIR at
    y=+-0.45*boom/5.7; also "ram_boom_base_l"/"_r"); "stick_pivot"; "bucket_pin"; "tip" tooth tips."""
    sb, ss = boom / 5.7, stick / 2.9
    A = _clamp(boom_angle, -18, 65)
    As = _clamp(stick_angle, -150, -30)
    Ak = _clamp(bucket_angle, -170, 20)
    bm = boom_excavator(length=boom)
    st = stick_excavator(length=stick)
    bk = bucket_excavator(width=bucket_w, radius=1.5 * ss)
    base = (0.78 * sb, -0.55 * sb)
    li, lh = 0.58 * ss, 0.60 * ss

    def solve(a, as_, ak):
        S, K = a + as_, a + as_ + ak
        P = {}
        P["piv"] = _rot(_s2(bm, "tip"), a)
        P["boom_lug"] = _rot(_s2(bm, "ram_boom"), a)
        P["stick_cyl"] = _rot(_s2(bm, "ram_stick"), a)
        P["lever"] = _add(P["piv"], _rot(_s2(st, "ram_stick"), S))
        P["bk_cyl"] = _add(P["piv"], _rot(_s2(st, "ram_bucket"), S))
        P["idler"] = _add(P["piv"], _rot(_s2(st, "link"), S))
        P["pin"] = _add(P["piv"], _rot(_s2(st, "tip"), S))
        P["hl"] = _add(P["pin"], _rot(_s2(bk, "link"), K))
        P["knee"] = _circ(P["idler"], li, P["hl"], lh, 1)
        P["tip"] = _add(P["pin"], _rot(_s2(bk, "tip"), K))
        return P
    P = solve(A, As, Ak)
    len_boom = [_len(_sub(solve(a, As, Ak)["boom_lug"], base)) for a in _frange(-18, 65, 10)]
    len_stick = [_len(_sub(q["lever"], q["stick_cyl"])) for q in (solve(A, a, Ak) for a in _frange(-150, -30, 10))]
    len_bk = [_len(_sub(q["knee"], q["bk_cyl"])) for q in (solve(A, As, a) for a in _frange(-170, 20, 12))]

    # the moving members form a chain; each one's origin is its hinge pin
    ob_boom = b.joint("boom", "pitch", rot=(0, -A, 0), min=-18, max=65, rate=35)
    ob_stick = b.joint("stick", "pitch", at=_xz(_s2(bm, "tip")), rot=(0, -As, 0), parent=ob_boom,
                       min=-150, max=-30, rate=50)
    ob_bucket = b.joint("bucket", "pitch", at=_xz(_s2(st, "tip")), rot=(0, -Ak, 0), parent=ob_stick,
                        min=-170, max=20, rate=90)
    b.add(bm, name="boom", parent=ob_boom)
    b.add(st, name="stick", parent=ob_stick)
    b.add(bk, name="bucket", parent=ob_bucket)
    b.rig(b.empty("teeth", at=_xz(_s2(bk, "tip")), parent=ob_bucket), name="teeth")

    # everything below follows from the pose
    yb = 0.45 * sb
    m = b.buf()
    for sy in (-1, 1):
        _base_lug(m, base, sy * yb, 0.10 * sb)
    b.commit("ram_lugs", m)
    m = b.buf()
    yi, yh = 0.255 * ss, 0.32 * ss          # idler links hug the stick, H-links run outside the bucket ears
    m.cyl(0.06 * ss, 2 * yh + 0.08 * ss, axis='Y', segs=8, mat="metal")
    knee = b.commit("knee", m, at=_xz(_rot(_sub(P["knee"], P["piv"]), -(A + As))), parent=ob_stick)
    b.rig(knee, name="knee", circles=[["idler", li], ["h_link", lh]], side=1)
    for name, pin, L, y, w, t, on in (("idler", "idler", li, yi, 0.12, 0.045, ob_stick),
                                      ("h_link", "hl", lh, yh, 0.13, 0.05, ob_bucket)):
        m = b.buf()
        for sy in (-1, 1):
            m.beam((0, sy * y, 0), (L, sy * y, 0), w * ss, t * ss, up=(0, 1, 0))
        b.aimed(name, m, _xz(P[pin]), _xz(P["knee"]), "knee", parent=on)
    _cylinder(b, "ram_boom", base, P["boom_lug"], 0.10 * sb, len_boom, None, ob_boom, ys=(-yb, yb))
    _cylinder(b, "ram_stick", P["stick_cyl"], P["lever"], 0.11 * sb, len_stick, ob_boom, ob_stick)
    _cylinder(b, "ram_bucket", P["bk_cyl"], P["knee"], 0.09 * ss, len_bk, ob_stick, knee)
    b.socket("ram_boom_base", at=_xz(base))
    b.socket("ram_boom_base_l", at=_xz(base, yb))
    b.socket("ram_boom_base_r", at=_xz(base, -yb))
    b.socket("stick_pivot", at=_xz(P["piv"]), rot=(0, -(A + As), 0))
    b.socket("bucket_pin", at=_xz(P["pin"]), rot=(0, -(A + As + Ak), 0))
    b.socket("tip", at=_xz(P["tip"]))


# ==============================================================================================
# hydraulic face shovel front
# ==============================================================================================
@assembly("Arm.FaceShovel", show=[{}, dict(boom_angle=8, stick_angle=-70, bucket_angle=62),
                                  dict(boom_angle=55, stick_angle=-72, bucket_angle=8)])
def arm_face_shovel(b, boom=7.0, stick=4.5, bucket_w=3.5, boom_angle=40.0, stick_angle=-100.0, bucket_angle=60.0):
    """Mining hydraulic face-shovel front: P.Boom.Shovel + P.Stick.Shovel + P.Bucket.Shovel with pairs of
    boom, stick (crowd) and bucket cylinders.
    ORIGIN: boom foot pin (centreline); on a 250-400 t shovel that pin is ~3.3 m above ground and ~1 m
    ahead of the slew axis (the 'dig' show pose puts the bucket floor 3.35 m below the pin).  Reaches towards +X.
    Parameters: boom, stick lengths; bucket_w; boom_angle = boom chord above horizontal (0..60);
    stick_angle = stick relative to the boom chord (-130 pulled in .. -60 crowded out); bucket_angle =
    bucket floor relative to the stick (-10 dumped .. 62 rolled back; the floor is level when
    bucket_angle = -(boom_angle + stick_angle)).  Defaults = carry at mid height; show: carry / digging at
    floor level / raised and crowded out to dump.
    RIG: boom, stick, bucket (the same angles), tip.
    The bucket profile, ears and lugs scale with stick/4.5 so they always fit the stick.
    Extent (default): x -0.58..11.06, y +-2.00, z -1.49..5.14 (dig: x ..12.49, z -3.44..2.00; dump:
    x ..11.66, z ..6.78).
    Sockets: "ram_boom_base" frame pin of the boom cylinders, 1.2 m ahead of and 1.2 m below the foot
    (PAIR at y=+-0.95; also "_l"/"_r"); "stick_pivot"; "bucket_pin"; "tip" tooth tips."""
    sb, ss = boom / 7.0, stick / 4.5
    A = _clamp(boom_angle, 0, 60)
    As = _clamp(stick_angle, -130, -60)
    Ak = _clamp(bucket_angle, -10, 62)
    bm = boom_shovel(length=boom)
    st = stick_shovel(length=stick)
    bk = bucket_shovel(width=bucket_w, scale=ss)
    base = (1.2 * sb, -1.2 * sb)

    def solve(a, as_, ak):
        S, K = a + as_, a + as_ + ak
        P = {}
        P["piv"] = _rot(_s2(bm, "tip"), a)
        P["boom_lug"] = _rot(_s2(bm, "ram_boom"), a)
        P["stick_cyl"] = _rot(_s2(bm, "ram_stick"), a)
        P["stick_lug"] = _add(P["piv"], _rot(_s2(st, "ram_stick"), S))
        P["bk_cyl"] = _add(P["piv"], _rot(_s2(st, "ram_bucket"), S))
        P["pin"] = _add(P["piv"], _rot(_s2(st, "tip"), S))
        P["bk_lug"] = _add(P["pin"], _rot(_s2(bk, "ram_bucket"), K))
        P["tip"] = _add(P["pin"], _rot(_s2(bk, "tip"), K))
        return P
    P = solve(A, As, Ak)
    len_boom = [_len(_sub(solve(a, As, Ak)["boom_lug"], base)) for a in _frange(0, 60, 8)]
    len_stick = [_len(_sub(q["stick_lug"], q["stick_cyl"])) for q in (solve(A, a, Ak) for a in _frange(-130, -60, 8))]
    len_bk = [_len(_sub(q["bk_lug"], q["bk_cyl"])) for q in (solve(A, As, a) for a in _frange(-10, 62, 8))]

    root = _frame(b, "front")
    ob_boom = b.joint("boom", "pitch", rot=(0, -A, 0), parent=root, min=0, max=60, rate=12)
    ob_stick = b.joint("stick", "pitch", at=_xz(_s2(bm, "tip")), rot=(0, -As, 0), parent=ob_boom, min=-130, max=-60, rate=18)
    ob_bucket = b.joint("bucket", "pitch", at=_xz(_s2(st, "tip")), rot=(0, -Ak, 0), parent=ob_stick, min=-10, max=62, rate=30)
    b.add(bm, name="boom", parent=ob_boom)
    b.add(st, name="stick", parent=ob_stick)
    b.add(bk, name="bucket", parent=ob_bucket)
    _pin(b, "tip", _s2(bk, "tip"), ob_bucket)
    m = b.buf()
    for sy in (-1, 1):
        _base_lug(m, base, sy * 0.95 * sb, 0.19 * sb)
    b.commit("ram_lugs", m, parent=root)
    for name, p0, p1, r, lens, on0, on1, y in (
            ("ram_boom", base, P["boom_lug"], 0.19 * sb, len_boom, root, ob_boom, 0.95 * sb),
            ("ram_stick", P["stick_cyl"], P["stick_lug"], 0.15 * sb, len_stick, ob_boom, ob_stick, 0.40 * sb),
            ("ram_bucket", P["bk_cyl"], P["bk_lug"], 0.13 * ss, len_bk, ob_stick, ob_bucket, 0.76 * ss)):
        _cylinder(b, name, p0, p1, r, lens, on0, on1, ys=(-y, y))
    b.socket("ram_boom_base", at=_xz(base))
    b.socket("ram_boom_base_l", at=_xz(base, 0.95 * sb))
    b.socket("ram_boom_base_r", at=_xz(base, -0.95 * sb))
    b.socket("stick_pivot", at=_xz(P["piv"]), rot=(0, -(A + As), 0))
    b.socket("bucket_pin", at=_xz(P["pin"]), rot=(0, -(A + As + Ak), 0))
    b.socket("tip", at=_xz(P["tip"]))


# ==============================================================================================
# material handler front
# ==============================================================================================
@assembly("Arm.MaterialHandler", show=[{}, dict(boom_angle=62, stick_angle=-135, tool='magnet'),
                                       dict(boom_angle=25, stick_angle=-55, tool='clamshell')])
def arm_material_handler(b, boom=8.0, stick=6.0, boom_angle=45.0, stick_angle=-100.0, tool='grapple', opening=0.6):
    """Material handler front: P.Boom.MaterialHandler + P.Stick.MaterialHandler, a pair of boom cylinders,
    one stick cylinder under the boom, and a free-hanging tool (always plumb) on the stick tip.
    ORIGIN: boom foot pin (centreline).  Reaches towards +X.
    Parameters: boom, stick lengths; boom_angle = boom chord above horizontal (0..72); stick_angle = stick
    relative to the boom chord (-140 folded in .. -30 stretched out); tool = 'grapple' (orange peel) |
    'clamshell' | 'magnet' | 'none'; opening = tool opening 0..1.  Show: mid reach with grapple / high and
    close with magnet / long low reach with clamshell.
    RIG: boom, stick (the same angles); the tool hangs plumb by itself (`hang`); grab opens a grapple or
    clamshell; tip = working point of the tool.
    Extent (default): x -0.30..10.54, y +-1.45, z -1.70..5.94 (magnet pose: x ..6.26, z -0.85..7.33; long
    reach clamshell: x ..13.80, z -1.95..3.64).
    Sockets: "ram_boom_base" frame pin of the boom cylinders, 0.9 m ahead of and 0.7 m below the foot (PAIR at
    y=+-0.42; also "_l"/"_r"); "stick_pivot"; "tool" (stick tip, unrotated); "grab" working point of the tool."""
    sb = sqrt(boom / 8.0)
    A = _clamp(boom_angle, 0, 72)
    As = _clamp(stick_angle, -140, -30)
    bm = boom_material_handler(length=boom)
    st = stick_material_handler(length=stick)
    base = (0.9 * sb, -0.7 * sb)

    def solve(a, as_):
        S = a + as_
        P = {}
        P["piv"] = _rot(_s2(bm, "tip"), a)
        P["boom_lug"] = _rot(_s2(bm, "ram_boom"), a)
        P["stick_cyl"] = _rot(_s2(bm, "ram_stick"), a)
        P["stick_lug"] = _add(P["piv"], _rot(_s2(st, "ram_stick"), S))
        P["tip"] = _add(P["piv"], _rot(_s2(st, "tip"), S))
        return P
    P = solve(A, As)
    len_boom = [_len(_sub(solve(a, As)["boom_lug"], base)) for a in _frange(0, 72, 8)]
    len_stick = [_len(_sub(q["stick_lug"], q["stick_cyl"])) for q in (solve(A, a) for a in _frange(-140, -30, 10))]
    root = _frame(b, "front")
    ob_boom = b.joint("boom", "pitch", rot=(0, -A, 0), parent=root, min=0, max=72, rate=14)
    ob_stick = b.joint("stick", "pitch", at=_xz(_s2(bm, "tip")), rot=(0, -As, 0), parent=ob_boom, min=-140, max=-30, rate=20)
    hang = _plumb(b, "hang", ob_stick, _s2(st, "tip"), root)
    b.add(bm, name="boom", parent=ob_boom)
    b.add(st, name="stick", parent=ob_stick)
    m = b.buf()
    for sy in (-1, 1):
        _base_lug(m, base, sy * 0.42 * sb, 0.10 * sb)
    b.commit("ram_lugs", m, parent=root)
    _cylinder(b, "ram_boom", base, P["boom_lug"], 0.10 * sb, len_boom, root, ob_boom, ys=(-0.42 * sb, 0.42 * sb))
    _cylinder(b, "ram_stick", P["stick_cyl"], P["stick_lug"], 0.10 * sb, len_stick, ob_boom, ob_stick)
    grab = P["tip"]
    tc = {'grapple': lambda: grapple_orange_peel(opening=opening), 'clamshell': lambda: grapple_clamshell(opening=opening),
          'magnet': lambda: magnet()}.get(tool)
    if tc is not None:
        t = tc()
        b.add(t, name="tool", parent=hang)
        grab = _add(P["tip"], _s2(t, "grab"))
    _pin(b, "tip", _sub(grab, P["tip"]), hang)
    b.socket("ram_boom_base", at=_xz(base))
    b.socket("ram_boom_base_l", at=_xz(base, 0.42 * sb))
    b.socket("ram_boom_base_r", at=_xz(base, -0.42 * sb))
    b.socket("stick_pivot", at=_xz(P["piv"]), rot=(0, -(A + As), 0))
    b.socket("tool", at=_xz(P["tip"]))
    b.socket("grab", at=_xz(grab))


# ==============================================================================================
# wheel loader front (Z-bar)
# ==============================================================================================
_LOADER_SWING = (-40.0, 36.0)          # lift-arm chord angle at lift = 0 / 1
# (lift, tilt) corners of the working envelope that size the tilt cylinder
_LOADER_ENV = [(0, -5), (0, 40), (0.15, 0), (0.15, 45), (0.5, -45), (0.5, 30), (0.8, -45), (1, -45), (1, 15)]


@assembly("Arm.Loader", show=[{}, dict(lift=0.15, tilt=42), dict(lift=1.0, tilt=-45), dict(lift=1.0, tilt=0, width=3.6)])
def arm_loader_assy(b, width=3.0, length=3.2, lift=0.0, tilt=0.0, teeth=True):
    """Wheel-loader front end with Z-bar linkage: P.Arm.Loader lift arms, P.Bucket.Loader, P.Bellcrank.Loader
    (pivoting on the arms' cross tube), the tilt link, two lift cylinders and the single tilt cylinder.
    ORIGIN: lift-arm frame pivot line, on the centreline (on a medium loader ~2.45 m above ground, on the
    loader tower just in front of the cab).  Reaches towards +X.  s = length/3.2 below.
    Parameters: width = bucket width; length = lift-arm length (3.2 medium, 4.2 large; bucket profile, pin
    spacing and rams scale with it); lift = 0 (bucket on the ground, arm chord at -40 deg) .. 1 (full
    height, +36 deg, hinge pin 4.3 m above ground); tilt = bucket floor angle in degrees (0 level, + racked
    back, - dumped); it is limited to the bucket stops and the tilt cylinder's stroke at that lift (-60..+40
    on the ground, -60..+50 at carry and mid height, -45..+50 at full height); teeth.
    Show: dig / carry / raised dump / raised level (wide bucket).
    Cylinder pin-to-pin lengths: lift 1.55..2.57*s (ratio 1.66), tilt 1.25..2.01*s (ratio 1.61).
    Extent (dig): x -0.22..4.27, y +-1.56, z -2.43..0.27; carry: x ..4.39, z -1.69..0.39; full lift:
    x ..4.41, z -0.99..3.26.  Nothing reaches behind
    x = -0.22*s in any pose (the tilt cylinder stands almost vertically over its base pin at full-height dump).
    Sockets (the vehicle must provide lugs here): "ram_lift_base" frame pin of the lift cylinders at
    (0,0,-0.85)*s, straight below the pivot (PAIR at y=+-0.6*s; also "_l"/"_r"); "ram_tilt_base" frame pin
    of the tilt cylinder on the tower at (0.15,0,0.10)*s (centreline);
    "bucket_pin" (rotated with the bucket); "tip" cutting edge; "ground" - where the ground is when
    lift=0, tilt=0 (z = -(0.643*length+0.38*s))."""
    s = length / 3.2
    spacing = 1.2 * s
    lift = _clamp(lift, 0.0, 1.0)
    ar = arm_loader(length=length, spacing=spacing)
    bk = bucket_loader(width=width, teeth=teeth, pin_spacing=spacing, scale=s)
    ck = bellcrank_loader(size=s)
    f_lift = (0.0, -0.85 * s)
    f_tilt = (0.15 * s, 0.10 * s)
    l3 = 1.28 * s
    ck_link, ck_ram = _s2(ck, "link"), _s2(ck, "ram")
    rl = _len(ck_link)
    a0, a1 = _LOADER_SWING

    def solve(lf, tl):
        a = a0 + (a1 - a0) * lf
        P = {"a": a}
        P["pin"] = _rot(_s2(ar, "tip"), a)
        P["lift_lug"] = _rot(_s2(ar, "ram"), a)
        P["K"] = _rot(_s2(ar, "crank"), a)
        P["U"] = _add(P["pin"], _rot(_s2(bk, "link"), tl))
        d = _len(_sub(P["U"], P["K"]))
        P["ok"] = abs(rl - l3) + 0.03 * s < d < rl + l3 - 0.03 * s
        P["E"] = _circ(P["K"], rl, P["U"], l3, -1)
        P["phi"] = _ang(_sub(P["E"], P["K"])) - _ang(ck_link)
        P["G"] = _add(P["K"], _rot(ck_ram, P["phi"]))
        P["tilt_len"] = _len(_sub(P["G"], f_tilt))
        P["tip"] = _add(P["pin"], _rot(_s2(bk, "tip"), tl))
        return P
    env = [solve(lf, t)["tilt_len"] for lf, t in _LOADER_ENV]
    t_min, t_max = min(env), max(env)

    def feasible(t):
        # mechanical stops (bucket against the arms: +-85 deg from the arm chord; +50 / -60 absolute),
        # then the stroke of the tilt cylinder
        q = solve(lift, t)
        return (max(-60.0, q["a"] - 85.0) <= t <= min(50.0, q["a"] + 85.0) and q["ok"]
                and t_min - 1e-4 <= q["tilt_len"] <= t_max + 1e-4)
    tl = float(tilt)
    if not feasible(tl):                       # nearest bucket angle the linkage can actually reach
        cands = [t for t in range(-60, 51) if feasible(t)]
        tl = float(min(cands, key=lambda t: abs(t - tilt))) if cands else 0.0
    P = solve(lift, tl)
    bar_lift = _barrel([_len(_sub(solve(x, 0)["lift_lug"], f_lift)) for x in _frange(0, 1, 8)])
    bar_tilt = 0.90 * t_min

    b.add(ar, rot=(0, -P["a"], 0), name="arms")
    b.add(bk, at=_xz(P["pin"]), rot=(0, -tl, 0), name="bucket")
    b.add(ck, at=_xz(P["K"]), rot=(0, -P["phi"], 0), name="bellcrank")
    m = b.buf()
    for sy in (-1, 1):
        _ram(m, f_lift, P["lift_lug"], 0.09 * s, bar_lift, y=sy * spacing / 2)
        _base_lug(m, f_lift, sy * spacing / 2, 0.09 * s)
    m.beam(_xz(P["E"]), _xz(P["U"]), 0.14 * s, 0.10 * s, up=(0, 1, 0))          # tilt link
    _ram(m, f_tilt, P["G"], 0.11 * s, bar_tilt)
    _base_lug(m, f_tilt, 0.0, 0.11 * s)
    b.commit("rams", m)
    b.socket("ram_lift_base", at=_xz(f_lift))
    b.socket("ram_lift_base_l", at=_xz(f_lift, spacing / 2))
    b.socket("ram_lift_base_r", at=_xz(f_lift, -spacing / 2))
    b.socket("ram_tilt_base", at=_xz(f_tilt))
    b.socket("bucket_pin", at=_xz(P["pin"]), rot=(0, -tl, 0))
    b.socket("tip", at=_xz(P["tip"]))
    b.socket("ground", at=(0, 0, -(length * sin(radians(-a0)) + 0.38 * s)))


# ==============================================================================================
# dozer blade
# ==============================================================================================
@assembly("Blade.Dozer", show=[{}, dict(lift=1.0), dict(style='U', width=4.3, height=1.9, lift=0.35)])
def blade_dozer_assy(b, width=3.9, height=1.6, lift=0.0, style='SU', arm_length=3.2, trunnion_z=0.6,
                     spacing=None, lift_base_x=None, lift_base_y=0.6, lift_base_z=1.9):
    """Bulldozer blade group: P.Blade.Dozer on P.PushArm.Dozer with two trunnion-mounted lift cylinders
    (the barrel pivots in a yoke part-way along its length, so its top end sticks up above the yoke - the
    twin 'horns' over a dozer's hood), a tilt cylinder (right) and a tilt brace (left).  The blade is
    rigidly braced to the push arms, so it pitches back as it is raised, like the real thing.
    ORIGIN: centre of the push-arm trunnion line (on the track roller frames, `trunnion_z` above ground).
    Parameters: width, height, style -> P.Blade.Dozer; lift = height of the cutting edge above ground in
    metres (-0.5 dug in .. 1.1 raised); arm_length = trunnion to blade pin (3.2 m D8); trunnion_z = height
    of the trunnions above ground (0.6); spacing = y distance between the push arms (default width-0.8 =
    3.1, which matches A.Undercarriage.Dozer's push_arm_l/r sockets at its defaults - pass the real socket
    spacing for other gauges); lift_base_x/_y/_z = position of the lift-cylinder yokes on the tractor's
    radiator guard, relative to the origin (default x = arm_length-1.3, y = +-0.6, z = 1.9).
    RIG: lift = push arms above horizontal, blade and braces with them; tip = middle of the cutting edge.
    Extent (default): x -0.22..4.04, y +-2.00, z -0.64..2.39 (lift 1: z -0.21..2.28; lift -0.5: x ..4.12,
    z -1.26..2.42); the lift-cylinder barrel tops stay between z 2.28 and 2.42, i.e. ~3.0 m above ground,
    0.1-0.4 m behind the yokes.
    Sockets: "ram_lift_base_l"/"_r" lift-cylinder yokes (trunnions) at (lift_base_x, +-lift_base_y,
    lift_base_z) - the tractor should have its radiator guard / hood corners there; "blade" blade origin
    (rotated with the blade); "ground" (0,0,-trunnion_z)."""
    L = arm_length
    lift = _clamp(lift, -0.5, 1.1)
    sp = width - 0.8 if spacing is None else spacing
    bl = blade_dozer(width=width, height=height, style=style, push_spacing=sp, lift_y=lift_base_y)
    pa = push_arm_dozer(length=L, spacing=sp)

    def ang(lf):
        return degrees(asin(_clamp((lf + 0.5 - trunnion_z) / L, -0.9, 0.9)))
    a0, a = ang(0.0), ang(lift)
    f_lift = (L - 1.3 if lift_base_x is None else lift_base_x, lift_base_z)

    def lug(lf, name):
        aa = ang(lf)
        v = sock(bl, name)
        return _add(_rot((L, 0), aa), _rot((v.x, v.z), aa - a0))
    dd = [_len(_sub(lug(x, "lift_l"), f_lift)) for x in _frange(-0.5, 1.1, 9)]
    below = max(0.3, min(dd) - 0.16)                    # barrel length from the yoke towards the blade
    barrel = max(below + 0.35, max(dd) - min(dd) + 0.25)
    rod = max(dd) - below + 0.15
    tip = _rot((L, 0), a)
    root = _frame(b, "blade_frame")
    arms = b.joint("lift", "pitch", rot=(0, -a, 0), parent=root, min=round(ang(-0.5), 2), max=round(ang(1.1), 2), rate=7)
    b.add(pa, parent=arms, name="push_arms")
    b.add(bl, at=(L, 0, 0), rot=(0, a0, 0), parent=arms, name="blade")
    _pin(b, "tip", _add((L, 0), _rot((0.5 * height / 1.6, -0.5), -a0)), arms)

    def fixed(p):                                       # point of the blade in the frame of the arms
        return _rot(p, -a)
    # trunnion-mounted lift cylinders (a pair)
    m, mb, mr = b.buf(), b.buf(), b.buf()
    for sy in (-1, 1):
        yl = sy * lift_base_y
        m.cyl(0.15, 0.40, axis='Y', at=_xz(f_lift, yl), segs=10, mat="dark")       # yoke / trunnion
        mb.tube((below - barrel, yl, 0), (below, yl, 0), 0.095, mat="body")
        mb.tube((below - 0.08, yl, 0), (below, yl, 0), 0.115, mat="metal")
        mr.tube((0, yl, 0), (rod, yl, 0), 0.05, mat="metal")
        mr.cyl(0.09, 0.16, axis='Y', at=(0, yl, 0), segs=8, mat="metal")
    b.commit("yokes", m, parent=root)
    p1 = lug(lift, "lift_l")
    b.aimed("ram_lift_barrel", mb, _xz(f_lift), _xz(p1), "ram_lift_rod", parent=root)
    b.aimed("ram_lift_rod", mr, _xz(p1), _xz(f_lift), "ram_lift_barrel", parent=arms)
    # tilt cylinder and brace: rigid with arms and blade
    m = b.buf()
    for sy, side in ((1, "l"), (-1, "r")):
        v = sock(pa, "brace_" + side)
        p0, p1 = (v.x, v.z), fixed(lug(lift, "tilt_" + side))
        y = sy * sp / 2
        if sy < 0:
            _ram(m, p0, p1, 0.075, 0.6 * _len(_sub(p1, p0)), y=y)
        else:
            m.tube(_xz(p0, y), _xz(p1, y), 0.06, mat="body")
            for p in (p0, p1):
                m.cyl(0.09, 0.13, axis='Y', at=_xz(p, y), segs=8, mat="metal")
        b.socket("ram_lift_base_" + side, at=_xz(f_lift, sy * lift_base_y))
    b.commit("braces", m, parent=arms)
    b.socket("blade", at=_xz(tip), rot=(0, -(a - a0), 0))
    b.socket("ground", at=(0, 0, -trunnion_z))
