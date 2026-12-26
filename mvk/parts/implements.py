"""Earthmoving implements: booms, sticks, buckets, grapples, loader arms, dozer blades, rippers, augers,
drill masts, cutter drums.

Conventions used throughout this module
  * Booms / sticks / arms: ORIGIN at the pin they hinge about, pin axis along Y, the member extends along +X
    in the XZ plane.  The straight line origin -> socket "tip" is the CHORD; assemblies pose members by
    rotating about Y (a member raised by `a` degrees has rot=(0,-a,0)).
  * For members that hang off an excavator-type front, local +Z is the OUTER side (away from the machine
    when the member hangs down), local -Z the inner / belly side.
  * Every pin has a socket (y = 0, on the centreline).  Where rams come in pairs the lateral offset is given
    in the docstring.
All pin positions are available as sockets so that mvk/assemblies/arms.py can solve the linkages.
"""
from math import sin, cos, radians, tan, degrees, atan2, sqrt, pi, asin
from mathutils import Vector
from mvk.core import part, STD, MeshBuf, local_matrix


# ----------------------------------------------------------------------------------------------
# private 2D helpers (points are (x, z) in the side-view plane)
# ----------------------------------------------------------------------------------------------
def _rot(p, a):
    c, s = cos(radians(a)), sin(radians(a))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def _add(p, q): return (p[0] + q[0], p[1] + q[1])
def _sub(p, q): return (p[0] - q[0], p[1] - q[1])
def _mul(p, k): return (p[0] * k, p[1] * k)
def _len(p): return sqrt(p[0] * p[0] + p[1] * p[1])


def _unit(p):
    L = _len(p) or 1.0
    return (p[0] / L, p[1] / L)


def _left(u): return (-u[1], u[0])
def _xz(p, y=0.0): return (p[0], y, p[1])
def _sc(pts, k): return [(x * k, z * k) for x, z in pts]


# -- rigging helpers, shared with mvk/assemblies/arms.py and mvk/vehicles/crawler.py --------------
def _cylinder(b, name, p0, p1, r, lengths, on0, on1, ys=(0.0,), mat="body"):
    """Hydraulic cylinder as two rigid objects that slide in each other: `<name>_barrel` pinned to object
    `on0` at p0 and `<name>_rod` pinned to `on1` at p1, each aimed at the other's pin.  `lengths` samples
    the pin-to-pin distance over the working range; ys = lateral positions (a pair moves as one)."""
    lo, hi = min(lengths), max(lengths)
    barrel = 0.90 * lo
    rod = min(hi - barrel + 0.08 * lo, 0.97 * lo)
    mb, mr = b.buf(), b.buf()
    for y in ys:
        mb.tube((0, y, 0), (barrel, y, 0), r, mat=mat)
        mb.tube((barrel - 0.08, y, 0), (barrel, y, 0), r * 1.2, mat="metal")
        mr.tube((0, y, 0), (rod, y, 0), r * 0.55, mat="metal")
        for m in (mb, mr):
            m.cyl(r * 1.25, r * 1.7, axis='Y', at=(0, y, 0), segs=8, mat="metal")
    b.aimed(name + "_barrel", mb, _xz(p0), _xz(p1), name + "_rod", parent=on0)
    b.aimed(name + "_rod", mr, _xz(p1), _xz(p0), name + "_barrel", parent=on1)


def _frame(b, name):
    """Fixed node at the item's origin.  Parent the moving parts of an item to it if the item may be placed scaled:
    rams and circles are solved in the space of their parent, so that has to carry the scale."""
    return b.rig(b.empty(name), name=name)


def _pin(b, name, at, parent):
    """Named point (x, z) or (x, y, z) in the space of `parent`, for others to aim at."""
    return b.rig(b.empty(name, at=at if len(at) == 3 else _xz(at), parent=parent), name=name)


def _plumb(b, name, joint, pin, parent):
    """Empty that rides on point `pin` (x, z) of a pitch joint without turning with it: hooks, grabs, level
    carriages.  It is the corner of a triangle whose other corners are the hinge and a point beside the pin."""
    jname = joint.name.split("joint.")[-1]
    L = _len(pin)
    r = min(2.0, 0.5 * L)
    _pin(b, name + "_ref", _add(pin, _mul(_left(_unit(pin)), r)), joint)
    at = local_matrix(parent).inverted() @ (local_matrix(joint) @ Vector(_xz(pin)))
    return b.rig(b.empty(name, at=at, parent=parent), name=name, circles=[[jname, L], [name + "_ref", r]], side=-1)


def _offset_path(path, t):
    """Offset an open polyline to its LEFT by t (negative = right), mitred."""
    out = []
    n = len(path)
    for i, p in enumerate(path):
        if i == 0:
            nrm = _left(_unit(_sub(path[1], p))); k = 1.0
        elif i == n - 1:
            nrm = _left(_unit(_sub(p, path[i - 1]))); k = 1.0
        else:
            a = _left(_unit(_sub(p, path[i - 1]))); c = _left(_unit(_sub(path[i + 1], p)))
            nrm = _unit(_add(a, c))
            k = min(2.0, 1.0 / max(0.3, nrm[0] * a[0] + nrm[1] * a[1]))
        out.append(_add(p, _mul(nrm, t * k)))
    return out


def _strip(path, t):
    """Closed polygon of a plate of thickness t following a polyline (plate lies to the left for t>0)."""
    return list(path) + list(reversed(_offset_path(path, t)))


def _clip(poly, mats, z, up=False):
    """The part of a polygon below height z (up: above it), and the materials of its edges."""
    out, s = [], -1 if up else 1
    for p, q, mat in zip(poly, poly[1:] + poly[:1], mats):
        dp, dq = s * (z - p[1]), s * (z - q[1])
        if dp >= 0:
            out.append((p, mat))
        if dp * dq < 0:
            out.append((_add(p, _mul(_sub(q, p), dp / (dp - dq))), mat))
    return [p for p, _ in out], [mat for _, mat in out]


# Ground-engaging steel is bare ("worn") where the ground slides: inside, floor, heel, lip and teeth.  The rest keeps its paint.
def _shell_mats(path, heel):
    """extrude() materials of a _strip(path) whose inner side is the offset one and whose path starts at the lip: bare
    inside and at the lip; outside bare over the first `heel` edges."""
    n = len(path) - 1
    return ["worn"] * heel + ["body"] * (n - heel) + ["body"] + ["worn"] * (n + 3)


def _cheek(m, poly, t, y, lead=(), z=None, up=False, T=None):
    """Side plate of a bucket centred on y, |y| the outside: bare inside and on the leading edges (indices `lead`), and
    outside too below z (up: above z)."""
    mats = ["worn" if i in lead else "body" for i in range(len(poly))]
    parts = [(poly, mats, "body")]
    if z is not None:
        parts = [(*_clip(poly, ["worn"] * len(poly), z, up), "worn"), (*_clip(poly, mats, z, not up), "body")]
    for p, edges, out in parts:
        m.extrude([T(q) for q in p] if T else p, t, plane='XZ', at=(0, y, 0), mat=edges + (["worn", out] if y > 0 else [out, "worn"]))


def _banana(L, Cm, d0, dm, d1, soft=0.08):
    """Side profile of a box-section boom with pins at (0,0) and (L,0), bent at Cm, depth d0 at the foot,
    dm at the bend and d1 at the tip.  Returns (polygon, u0, n0, u1, n1) - leg directions and normals."""
    C0, C1 = (0.0, 0.0), (L, 0.0)
    u0, u1 = _unit(_sub(Cm, C0)), _unit(_sub(C1, Cm))
    n0, n1 = _left(u0), _left(u1)
    k = soft * L
    nm = _unit(_add(n0, n1))
    top = [_add(_add(C0, _mul(n0, d0 / 2)), _mul(u0, -d0 * 0.35)),
           _add(_add(Cm, _mul(n0, dm / 2)), _mul(u0, -k)),
           _add(Cm, _mul(nm, dm / 2 * 1.04)),
           _add(_add(Cm, _mul(n1, dm / 2)), _mul(u1, k)),
           _add(_add(C1, _mul(n1, d1 / 2)), _mul(u1, d1 * 0.25)),
           _add(C1, _mul(u1, d1 * 0.62))]
    bot = [_add(_add(C1, _mul(n1, -d1 / 2)), _mul(u1, d1 * 0.25)),
           _add(_add(Cm, _mul(n1, -dm / 2)), _mul(u1, k * 1.6)),
           _add(Cm, _mul(nm, -dm / 2 * 0.92)),
           _add(_add(Cm, _mul(n0, -dm / 2)), _mul(u0, -k * 1.6)),
           _add(_add(C0, _mul(n0, -d0 / 2)), _mul(u0, -d0 * 0.35)),
           _add(C0, _mul(u0, -d0 * 0.62))]
    return top + bot, u0, n0, u1, n1


def nm_(n0, n1):
    return _unit(_add(n0, n1))


def _boss(m, p, r, w, mat="metal", y=0.0):
    """Pin boss: short cylinder across Y at 2D point p."""
    m.cyl(r, w, axis='Y', at=_xz(p, y), segs=10, mat=mat)


def _lug(m, base, pin, r, t, y=0.0, mat="body"):
    """Lug plate (thickness t across Y) from a point inside the parent to a pin, with a pin boss."""
    m.beam(_xz(base, y), _xz(pin, y), 2 * r, t, mat=mat, up=(0, 1, 0))
    m.cyl(r, t * 1.15, axis='Y', at=_xz(pin, y), segs=10, mat=mat)


def _tooth(m, root, d, l, th, y, wy, mat="worn"):
    """Wedge tooth: root at 2D point, pointing along unit 2D d, length l, root thickness th, width wy at y."""
    n = _left(d)
    a = _add(root, _mul(n, th / 2)); c = _add(root, _mul(n, -th / 2)); t = _add(root, _mul(d, l))
    v = [_xz(a, y - wy / 2), _xz(a, y + wy / 2), _xz(c, y + wy / 2), _xz(c, y - wy / 2),
         _xz(t, y - wy * 0.32), _xz(t, y + wy * 0.32)]
    m.raw(v, [(0, 1, 2, 3), (0, 4, 5, 1), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)], mat=mat)


def _merge_pin_frame(m, tmp, origin, ang):
    """Merge buffer `tmp` (built in a design frame) so that 2D point `origin` lands on (0,0) and the
    design frame is rotated by ang degrees (CCW in XZ seen from -Y)."""
    o = _rot(origin, ang)
    m.merge(tmp, at=(-o[0], 0, -o[1]), rot=(0, -ang, 0))


def _to_pin(p, origin, ang):
    return _rot(_sub(p, origin), ang)


# ==============================================================================================
# hydraulic cylinder
# ==============================================================================================
@part("Ram.Hydraulic", show=[{}, dict(length=3.2, r=0.14, extend=0.9)])
def ram_hydraulic(b, length=2.0, r=0.09, extend=0.5):
    """Free-standing hydraulic cylinder for fixed-pose uses.
    ORIGIN: barrel-end pin (pin axis Y); extends along +X to the rod-end pin at x = length.
    Parameters: length = pin-to-pin distance (m); r = barrel radius; extend = 0..1 how far the rod is out
    (only changes where the barrel ends: barrel = length / (1 + 0.8*extend)).
    Extent: x -1.4r .. length+1.4r, y +-1.2r, z +-1.4r.   Sockets: "tip" (rod-end pin)."""
    barrel = length / (1.0 + 0.8 * max(0.0, min(1.0, extend)))
    m = b.buf()
    m.tube((0, 0, 0), (barrel, 0, 0), r, mat="body", segs=10)
    m.tube((barrel - 0.08, 0, 0), (barrel, 0, 0), r * 1.18, mat="metal", segs=10)
    m.tube((barrel, 0, 0), (length, 0, 0), r * 0.55, mat="metal")
    for x in (0.0, length):
        m.cyl(r * 1.4, r * 1.6, axis='Y', at=(x, 0, 0), segs=10, mat="metal")
    b.commit("ram", m)
    b.socket("tip", at=(length, 0, 0))


# ==============================================================================================
# backhoe excavator front
# ==============================================================================================
@part("Boom.Excavator", show=[{}, dict(length=7.0)])
def boom_excavator(b, length=5.7):
    """Banana (gooseneck) mono boom of a 20-35 t hydraulic excavator: welded box section, deepest at the
    bend, tapering to both pins.
    ORIGIN: foot pivot pin.  Chord runs along +X to the stick pivot at (length,0,0); the bend bulges to +Z
    (apex of the centreline at x=0.42*length, z=0.17*length).
    Parameter: length = foot pin to stick pin (5.7 m ~ 22 t machine, 6.5-7 m ~ 35-50 t); the cross-section
    scales with length/5.7.   Extent (5.7): x -0.26..5.96, y +-0.59, z -0.27..1.56 (all x length/5.7).
    Sockets: "tip" stick pivot; "ram_boom" boom-cylinder pin through the bend (a PAIR of rams sits at
    y = +-0.45*length/5.7); "ram_stick" stick-cylinder bracket pin standing on top of the front leg just ahead of the bend, at
    (0.528,0,0.257)*length, so that the cylinder runs clear above the boom."""
    L = length; s = L / 5.7; w = 0.62 * s
    Cm = (0.42 * L, 0.17 * L)
    poly, u0, n0, u1, n1 = _banana(L, Cm, 0.46 * s, 0.84 * s, 0.38 * s)
    m = b.buf()
    m.extrude(poly, w, plane='XZ')
    _boss(m, (0, 0), 0.2 * s, w + 0.14 * s)
    _boss(m, (L, 0), 0.17 * s, w + 0.10 * s)
    # fork cheeks at the tip
    ck = _add((L, 0), _mul(u1, -0.75 * s))
    for sy in (-1, 1):
        m.extrude([_add(ck, _mul(n1, 0.24 * s)), (L + 0.16 * s, 0.2 * s), (L + 0.26 * s, 0.0),
                   (L + 0.16 * s, -0.2 * s), _add(ck, _mul(n1, -0.24 * s))],
                  0.05 * s, plane='XZ', at=(0, sy * (w / 2 + 0.025 * s), 0))
    rb = _add(_add(Cm, _mul(u0, -0.10 * s)), _mul(n0, -0.16 * s))
    _boss(m, rb, 0.13 * s, w + 0.56 * s)
    m.cyl(0.24 * s, w + 0.06 * s, axis='Y', at=_xz(rb), segs=10)
    # stick-cylinder bracket on the front leg just ahead of the bend
    pin = _add(_add(Cm, _mul(u1, 0.45 * s)), _mul(n1, 0.65 * s))
    p0 = _add(_add(Cm, _mul(u1, 0.00 * s)), _mul(n1, 0.36 * s))
    p1 = _add(_add(Cm, _mul(u1, 1.05 * s)), _mul(n1, 0.32 * s))
    for sy in (-1, 1):
        m.extrude([p0, p1, _add(pin, _mul(u1, 0.1 * s)), _add(pin, _mul(n1, 0.1 * s)),
                   _add(pin, _mul(u1, -0.1 * s))], 0.05 * s, plane='XZ', at=(0, sy * 0.15 * s, 0))
    _boss(m, pin, 0.07 * s, 0.40 * s)
    # paint band along the flanks of the front leg
    for sy in (-1, 1):
        m.extrude([_add(_add(Cm, _mul(u1, 0.75 * s)), _mul(n1, 0.17 * s)), _add(_add(Cm, _mul(u1, 0.95 * s)), _mul(n1, -0.17 * s)),
                   _add((L, 0), _add(_mul(u1, -0.75 * s), _mul(n1, -0.09 * s))), _add((L, 0), _add(_mul(u1, -0.9 * s), _mul(n1, 0.09 * s)))],
                  0.02 * s, plane='XZ', at=(0, sy * (w / 2 + 0.005 * s), 0), mat="trim")
    # hose run along the top of the front leg
    q0 = _add(_add(Cm, _mul(u1, 0.9 * s)), _mul(n1, 0.40 * s))
    q1 = _add((L, 0), _add(_mul(u1, -0.6 * s), _mul(n1, 0.24 * s)))
    for sy in (-1, 1):
        m.tube(_xz(q0, sy * 0.23 * s), _xz(q1, sy * 0.23 * s), 0.035 * s, mat="dark", segs=6)
    b.commit("boom", m)
    b.socket("tip", at=(L, 0, 0))
    b.socket("ram_boom", at=_xz(rb))
    b.socket("ram_stick", at=_xz(pin))


@part("Stick.Excavator", show=[{}, dict(length=3.6)])
def stick_excavator(b, length=2.9):
    """Excavator dipper arm (stick): deep triangular box near the boom pivot tapering to the bucket pin,
    with the short lever end behind the pivot that the stick cylinder pushes.
    ORIGIN: boom-tip pivot pin.  Extends +X to the bucket pin at (length,0,0).  +Z is the outer face
    (carries the bucket cylinder), the bucket curls towards -Z.
    Parameter: length = pivot to bucket pin (2.9 m standard, 2.4 short, 3.6 long reach); section scales
    with length/2.9.   Extent (2.9): x -0.74..3.06, y +-0.32, z -0.31..0.84.
    Sockets: "tip" bucket hinge pin; "ram_stick" lever-end pin behind/above the pivot (stick cylinder rod);
    "ram_bucket" bucket-cylinder barrel lug on the outer face near the pivot; "link" idler-link pivot
    0.4 m short of the tip (idler links ~0.58 m and H-links ~0.60 m at default scale).  Half-width at the
    tip 0.23*s: bucket ears / links must sit outside that."""
    L = length; s = L / 2.9; w = 0.44 * s
    rs = (-0.58 * s, 0.42 * s)
    rbk = (0.42 * s, 0.74 * s)
    lk = (L - 0.40 * s, 0.08 * s)
    poly = [(-0.60 * s, 0.56 * s), (0.30 * s, 0.60 * s), (0.75 * s, 0.50 * s), (L - 0.1 * s, 0.17 * s),
            (L + 0.16 * s, 0.0), (L - 0.1 * s, -0.17 * s), (0.30 * s, -0.31 * s), (-0.22 * s, -0.24 * s),
            (-0.74 * s, 0.34 * s)]
    m = b.buf()
    m.extrude(poly, w, plane='XZ')
    _boss(m, (0, 0), 0.17 * s, w + 0.20 * s)
    _boss(m, (L, 0), 0.12 * s, w + 0.02 * s)
    _boss(m, rs, 0.09 * s, w + 0.10 * s)
    _boss(m, lk, 0.08 * s, w + 0.16 * s)
    for sy in (-1, 1):
        m.extrude([(0.10 * s, 0.56 * s), (0.72 * s, 0.50 * s), _add(rbk, (0.10 * s, 0.02 * s)),
                   _add(rbk, (0, 0.10 * s)), _add(rbk, (-0.10 * s, 0.02 * s))],
                  0.05 * s, plane='XZ', at=(0, sy * 0.12 * s, 0))
    _boss(m, rbk, 0.065 * s, 0.32 * s)
    b.commit("stick", m)
    b.socket("tip", at=(L, 0, 0))
    b.socket("ram_stick", at=_xz(rs))
    b.socket("ram_bucket", at=_xz(rbk))
    b.socket("link", at=_xz(lk))


# excavator bucket design frame: bucket sitting flat on the ground, machine towards -X, lip at (0,0).
_EXB_SHELL = [(0.0, 0.0), (0.70, 0.0), (1.00, 0.09), (1.20, 0.33), (1.26, 0.68), (1.13, 0.98), (0.86, 1.12),
              (0.36, 1.06)]
_EXB_HINGE = (0.75, 1.22)
_EXB_LINK = (1.16, 1.26)
_EXB_TIP = (-0.28, -0.05)


@part("Bucket.Excavator", show=[{}, dict(width=0.6), dict(width=1.8)])
def bucket_excavator(b, width=1.2, radius=1.5):
    """Backhoe (digging) bucket: hollow shell with flat floor and curved back, side plates with side
    cutters, hinge ears and teeth (4 below 1 m width, 5 up to 1.6 m, then 6).
    ORIGIN: hinge pin (stick "tip").  The tooth tips lie on +X at (radius,0,0); the bowl bulges to +Z, the
    opening faces -Z/+X, so with rot 0 on an outstretched horizontal stick the bucket is fully open and
    curling is a NEGATIVE rotation angle.
    Parameters: width (0.45 trenching .. 1.2 general purpose .. 1.8 mass excavation); radius = hinge pin to
    tooth tip (1.5 m for a 22-30 t machine) - the side profile scales with it.
    Extent (1.2, 1.5): x -0.34..1.49, y +-0.67, z -0.19..0.83; hinge ears at y = +-0.265*radius/1.5.
    Sockets: "link" the second (H-link) pin on the ears; "tip" centre of the tooth tips."""
    k = radius / _len(_sub(_EXB_TIP, _EXB_HINGE))
    H = _mul(_EXB_HINGE, k)
    ang = -degrees(atan2(_EXB_TIP[1] - _EXB_HINGE[1], _EXB_TIP[0] - _EXB_HINGE[0]))
    t = MeshBuf()
    shell = _sc(_EXB_SHELL, k)
    t.extrude(_strip(shell, 0.05 * k), width, plane='XZ', mat=_shell_mats(shell, 3))
    side = shell + _sc([(0.22, 0.62)], k)
    for sy in (-1, 1):
        _cheek(t, side, 0.04 * k, sy * (width / 2 + 0.02 * k), lead=(7, 8), z=0.33 * k)
        # side cutter
        t.extrude(_sc([(0.0, 0.0), (0.05, 0.02), (0.24, 0.50), (0.16, 0.52), (-0.07, 0.08)], k), 0.035 * k,
                  plane='XZ', at=(0, sy * (width / 2 + 0.055 * k), 0), mat="worn")
    # lip plate + teeth
    t.box((0.16 * k, width + 0.08 * k, 0.045 * k), at=(0.06 * k, 0, 0.022 * k), mat="worn")
    n = 4 if width < 1.0 else (5 if width <= 1.6 else 6)
    d = _unit((-1.0, -0.17))
    for i in range(n):
        y = (i / (n - 1) - 0.5) * (width - 0.10 * k)
        _tooth(t, _mul((0.03, 0.02), k), d, 0.32 * k, 0.085 * k, y, 0.11 * k)
    # hinge ears
    ear = _sc([(0.42, 1.05), (0.66, 1.33), (0.80, 1.36), (1.14, 1.38), (1.28, 1.27), (1.22, 0.92), (0.86, 1.09)], k)
    ey = min(0.29 * k, width / 2 - 0.03 * k)
    for sy in (-1, 1):
        t.extrude(ear, 0.05 * k, plane='XZ', at=(0, sy * ey, 0))
    t.cyl(0.07 * k, 2 * ey + 0.12 * k, axis='Y', at=_xz(H), segs=10, mat="metal")
    t.cyl(0.07 * k, 2 * ey + 0.24 * k, axis='Y', at=_xz(_mul(_EXB_LINK, k)), segs=10, mat="metal")
    # wear strips under the floor
    for xx in (0.35, 0.78):
        t.box((0.10 * k, width, 0.03 * k), at=(xx * k, 0, -0.012 * k), mat="worn")
    m = b.buf()
    _merge_pin_frame(m, t, H, ang)
    b.commit("bucket", m)
    b.socket("link", at=_xz(_to_pin(_mul(_EXB_LINK, k), H, ang)))
    b.socket("tip", at=(radius, 0, 0))


# ==============================================================================================
# hydraulic face shovel front (mining size)
# ==============================================================================================
@part("Boom.Shovel", show=[{}])
def boom_shovel(b, length=7.0):
    """Short, heavy boom of a 250-400 t hydraulic FACE SHOVEL: wide welded box (webs with proud top and
    bottom flange plates), forked foot, side doublers around the slight bend, big cylinder bosses.
    ORIGIN: foot pivot pin.  Chord along +X to the stick pivot at (length,0,0); bend bulges to +Z.
    Parameter: length (7 m ~ PC4000 / EX3600 class); everything scales with length/7.
    Extent (7): x -0.58..7.52, y +-1.10, z -0.76..1.53.
    Sockets: "tip" stick pivot; "ram_boom" boom-cylinder pin under the bend (PAIR at y=+-0.95*length/7);
    "ram_stick" stick (crowd) cylinder pin under the rear leg (PAIR at y=+-0.4*length/7)."""
    L = length; s = L / 7.0; w = 1.45 * s; wb = w - 0.2 * s
    d0, dm, d1 = 0.95 * s, 1.5 * s, 0.85 * s
    Cm = (0.5 * L, 0.09 * L)
    poly, u0, n0, u1, n1 = _banana(L, Cm, d0, dm, d1)
    top, bot = poly[:6], poly[6:]
    nm = nm_(n0, n1)
    # forked foot: the box starts xc ahead of the pin, two cheeks carry the pin
    xc = 1.25 * s
    tt = (xc + 0.35 * d0) / (_len(Cm) - 0.08 * L + 0.35 * d0)
    hc = d0 / 2 + (dm - d0) / 2 * tt
    ct, cb = _add(_mul(u0, xc), _mul(n0, hc)), _add(_mul(u0, xc), _mul(n0, -hc))
    m = b.buf()
    m.extrude([ct] + top[1:] + bot[:4] + [cb], wb, plane='XZ')
    tc = (wb - 0.5 * s) / 2
    c2t, c2b = _add(ct, _mul(u0, 0.3 * s)), _add(cb, _mul(u0, 0.3 * s))
    for sy in (-1, 1):
        m.extrude([top[0], c2t, c2b, bot[4], bot[5]], tc, plane='XZ', at=(0, sy * (0.25 * s + tc / 2), 0))
        # side doubler around the bend
        m.extrude([_add(_add(Cm, _mul(u0, -1.7 * s)), _mul(n0, 0.40 * s)), _add(Cm, _mul(nm, 0.60 * s)),
                   _add(_add(Cm, _mul(u1, 1.7 * s)), _mul(n1, 0.36 * s)), _add(_add(Cm, _mul(u1, 1.3 * s)), _mul(n1, -0.50 * s)),
                   _add(Cm, _mul(nm, -0.58 * s)), _add(_add(Cm, _mul(u0, -1.3 * s)), _mul(n0, -0.50 * s))],
                  0.06 * s, plane='XZ', at=(0, sy * (wb / 2 + 0.03 * s), 0))
        # paint band along it
        mid = [_add(_add(Cm, _mul(u0, -1.45 * s)), _mul(n0, 0.18 * s)), _add(Cm, _mul(nm, 0.28 * s)),
               _add(_add(Cm, _mul(u1, 1.45 * s)), _mul(n1, 0.14 * s))]
        m.extrude(_strip(mid, -0.34 * s), 0.03 * s, plane='XZ', at=(0, sy * (wb / 2 + 0.07 * s), 0), mat="trim")
    # flange (cover) plates, 0.1 m proud of the webs each side
    m.extrude(_strip([ct] + top[1:5], -0.09 * s), w, plane='XZ')
    m.extrude(_strip(bot[:4] + [cb], -0.09 * s), w, plane='XZ')
    _boss(m, (0, 0), 0.38 * s, w + 0.2 * s)
    _boss(m, (L, 0), 0.34 * s, w + 0.2 * s)
    rb = (0.5 * L, 0.09 * L - 0.92 * s)
    rs = (0.2 * L, -0.62 * s)
    for sy in (-1, 1):
        m.extrude([_add(rb, (-0.8 * s, 0.45 * s)), _add(rb, (0.8 * s, 0.42 * s)), _add(rb, (0.25 * s, -0.22 * s)),
                   _add(rb, (-0.25 * s, -0.22 * s))], 0.12 * s, plane='XZ', at=(0, sy * (w / 2 - 0.06 * s), 0))
        m.cyl(0.30 * s, 0.16 * s, axis='Y', at=_xz(rb, sy * (w / 2 + 0.04 * s)), segs=12)
        m.extrude([_add(rs, (-0.55 * s, 0.50 * s)), _add(rs, (0.6 * s, 0.50 * s)), _add(rs, (0.16 * s, -0.14 * s)),
                   _add(rs, (-0.16 * s, -0.14 * s))], 0.1 * s, plane='XZ', at=(0, sy * 0.22 * s, 0))
    _boss(m, rb, 0.14 * s, w + 0.75 * s)
    _boss(m, rs, 0.12 * s, 1.1 * s)
    # hose bundles along the top
    a0 = _add(_mul(u0, 1.6 * s), _mul(n0, 0.66 * s)); a1 = _add(Cm, _mul(nm, 0.84 * s))
    a2 = _add(_add((L, 0), _mul(u1, -0.9 * s)), _mul(n1, 0.50 * s))
    for sy in (-1, 1):
        m.pipe([_xz(a0, sy * 0.35 * s), _xz(a1, sy * 0.35 * s), _xz(a2, sy * 0.35 * s)], 0.07 * s, mat="dark", segs=6)
    b.commit("boom", m)
    b.socket("tip", at=(L, 0, 0))
    b.socket("ram_boom", at=_xz(rb))
    b.socket("ram_stick", at=_xz(rs))


@part("Stick.Shovel", show=[{}])
def stick_shovel(b, length=4.5):
    """Stick of a hydraulic face shovel: stout box, deep at the boom pivot, with crowd-cylinder lugs on the
    inner (belly) face and bucket-cylinder lugs on the outer face.
    ORIGIN: boom-tip pivot pin.  Extends +X to the bucket hinge at (length,0,0); +Z = outer face.
    Parameter: length (4.5 m); section scales with length/4.5.
    Extent (4.5): x -0.60..4.67, y +-0.93, z -0.83..0.88.
    Sockets: "tip" bucket hinge; "ram_stick" crowd-cylinder pin on the belly at 0.36*length (PAIR at
    y=+-0.4*s); "ram_bucket" bucket-cylinder pin on the outer face near the pivot (PAIR at y=+-0.76*s);
    s = length/4.5."""
    L = length; s = L / 4.5; w = 1.15 * s
    rs = (0.36 * L, -0.68 * s)
    rbk = (0.50 * s, 0.74 * s)
    poly = [(-0.5 * s, 0.42 * s), (0.2 * s, 0.56 * s), (1.2 * s, 0.52 * s), (L - 0.2 * s, 0.30 * s), (L + 0.17 * s, 0),
            (L - 0.2 * s, -0.30 * s), (0.36 * L, -0.50 * s), (0.2 * s, -0.5 * s), (-0.5 * s, -0.36 * s),
            (-0.6 * s, 0.0)]
    m = b.buf()
    m.extrude(poly, w, plane='XZ')
    _boss(m, (0, 0), 0.34 * s, w + 0.45 * s)
    _boss(m, (L, 0), 0.17 * s, w + 0.3 * s)                          # (more would come through the heel of the bucket)
    for sy in (-1, 1):
        m.extrude([_add(rs, (-0.6 * s, 0.25 * s)), _add(rs, (0.6 * s, 0.25 * s)), _add(rs, (0.15 * s, -0.15 * s)),
                   _add(rs, (-0.15 * s, -0.15 * s))], 0.1 * s, plane='XZ', at=(0, sy * 0.22 * s, 0))
        m.extrude([_add(rbk, (-0.55 * s, -0.3 * s)), _add(rbk, (0.6 * s, -0.3 * s)), _add(rbk, (0.14 * s, 0.14 * s)),
                   _add(rbk, (-0.14 * s, 0.14 * s))], 0.1 * s, plane='XZ', at=(0, sy * (w / 2 - 0.06 * s), 0))
    _boss(m, rs, 0.12 * s, 1.1 * s)
    _boss(m, rbk, 0.11 * s, w + 0.7 * s)
    b.commit("stick", m)
    b.socket("tip", at=(L, 0, 0))
    b.socket("ram_stick", at=_xz(rs))
    b.socket("ram_bucket", at=_xz(rbk))


@part("Bucket.Shovel", show=[{}, dict(width=2.6, scale=0.8)])
def bucket_shovel(b, width=3.5, scale=1.0):
    """Face-shovel bucket (bottom dump / clam type, ~20 m3 at 3.5 m): tall back wall, flat floor running
    forward to a toothed lip, sloping side plates, clam hinge bosses and clam cylinders on the sides.
    ORIGIN: lower hinge pin at the heel (stick "tip").  The floor runs forward along +X 0.35*scale BELOW the
    pin, the back wall rises along +Z, the opening faces +X/+Z.  rot 0 = floor level.
    Parameters: width (3.5 m default; 2.6 for a 120 t machine); scale = scale of the side profile, hinge
    ears and cylinder lugs (1.0 = 2.8 m deep to the lip, 2.7 m tall, made for a 4.5 m P.Stick.Shovel; use
    scale = stick/4.5 so the ears straddle the stick - A.Arm.FaceShovel does this).
    Extent (3.5, 1.0): x -0.42..3.45, y +-2.00, z -0.44..2.38.
    Sockets: "ram_bucket" upper rear lug pin at (-0.25,0,1.6)*scale (PAIR of bucket cylinders at
    y=+-0.75*scale); "tip" tooth tips at (3.42,0,-0.4)*scale."""
    k = scale
    w = width / k                       # everything below is built at scale 1 and merged scaled by k
    shell = [(2.80, -0.35), (0.45, -0.35), (0.12, 0.0), (0.0, 2.3)]
    side = shell + [(0.95, 2.35), (1.60, 1.50), (2.55, 0.25)]
    lug = (-0.25, 1.6)
    m = MeshBuf()
    m.extrude(_strip(shell, -0.10), w, plane='XZ', mat=_shell_mats(shell, 2))
    for sy in (-1, 1):
        _cheek(m, side, 0.08, sy * (w / 2 + 0.04), lead=(4, 5, 6), z=0.25)
        # clam split band, clam hinge boss and clam cylinder
        m.beam((0.62, sy * (w / 2 + 0.10), 2.33), (0.95, sy * (w / 2 + 0.10), -0.35), 0.16, 0.05, up=(0, 1, 0))
        m.cyl(0.2, 0.14, axis='Y', at=(0.55, sy * (w / 2 + 0.12), 2.12), segs=10, mat="metal")
        m.ram((0.25, sy * (w / 2 + 0.16), 1.55), (1.75, sy * (w / 2 + 0.16), 0.55), 0.09)
        # wear plate at the lower front corner
        m.extrude([(2.80, -0.35), (2.55, 0.25), (2.30, 0.60), (2.20, -0.35)], 0.05, plane='XZ',
                  at=(0, sy * (w / 2 + 0.10), 0), mat="worn")
    # top rail of the back wall + ribs on the back
    m.box((0.22, w + 0.16, 0.16), at=(0.02, 0, 2.30))
    nr = max(3, int(round(width / 0.8)))
    for i in range(nr):
        y = (i / (nr - 1) - 0.5) * (w - 0.3)
        m.extrude([(0.02, 2.2), (-0.14, 2.0), (-0.16, 0.5), (0.10, -0.02)], 0.06, plane='XZ', at=(0, y, 0))
    # lip + teeth
    m.box((0.5, w + 0.16, 0.12), at=(2.72, 0, -0.34), mat="worn")
    n = max(4, int(round(width / 0.62)) + 1)
    for i in range(n):
        y = (i / (n - 1) - 0.5) * (w - 0.1)
        _tooth(m, (2.9, -0.34), (0.995, -0.1), 0.55, 0.2, y, 0.24)
    # hinge ears and upper lugs
    ye = min(0.78, w / 2 - 0.1)
    for sy in (-1, 1):
        m.extrude([(0.42, -0.43), (0.10, 0.28), (-0.2, 0.25), (-0.3, 0.0), (-0.18, -0.26)], 0.12, plane='XZ',
                  at=(0, sy * ye, 0))
        m.extrude([(0.05, 1.15), (0.05, 2.0), (-0.25, 1.82), (-0.42, 1.6), (-0.25, 1.4)], 0.12, plane='XZ',
                  at=(0, sy * (ye - 0.03), 0))
    m.cyl(0.14, 2 * ye + 0.19, axis='Y', at=(0, 0, 0), segs=10, mat="metal")
    m.cyl(0.11, 2 * ye + 0.14, axis='Y', at=_xz(lug), segs=10, mat="metal")
    mm = b.buf()
    mm.merge(m, scale=k)
    b.commit("bucket", mm)
    b.socket("ram_bucket", at=_xz(_mul(lug, k)))
    b.socket("tip", at=(3.42 * k, 0, -0.4 * k))


# ==============================================================================================
# material handler front
# ==============================================================================================
@part("Boom.MaterialHandler", show=[{}, dict(length=10.0)])
def boom_material_handler(b, length=8.0):
    """Long, slender, nearly straight box boom of a scrap / port material handler (Sennebogen, Liebherr LH).
    ORIGIN: foot pivot pin.  Chord along +X to the stick pivot at (length,0,0); slight bend bulging +Z.
    Parameter: length (8 m ~ 35-45 t machine, 10-12 m port handlers); section scales with sqrt(length/8).
    Extent (8): x -0.31..8.25, y +-0.53, z -0.27..0.94.
    Sockets: "tip" stick pivot; "ram_boom" boom-cylinder pin under the rear leg at 0.33*length (PAIR at
    y=+-0.42*s); "ram_stick" stick-cylinder barrel pin under the front leg at 0.56*length (single, y=0)."""
    L = length; s = sqrt(L / 8.0); w = 0.56 * s
    Cm = (0.45 * L, 0.06 * L)
    poly, u0, n0, u1, n1 = _banana(L, Cm, 0.50 * s, 0.78 * s, 0.40 * s)
    rb = _add(_mul(u0, 0.33 * L / u0[0]), _mul(n0, -0.42 * s))
    rs = _add(_add(Cm, _mul(u1, 0.11 * L)), _mul(n1, -0.52 * s))
    m = b.buf()
    m.extrude(poly, w, plane='XZ')
    _boss(m, (0, 0), 0.21 * s, w + 0.14 * s)
    _boss(m, (L, 0), 0.17 * s, w + 0.10 * s)
    for sy in (-1, 1):
        ck = _add((L, 0), _mul(u1, -0.8 * s))
        m.extrude([_add(ck, _mul(n1, 0.24 * s)), (L + 0.15 * s, 0.2 * s), (L + 0.25 * s, 0),
                   (L + 0.15 * s, -0.2 * s), _add(ck, _mul(n1, -0.24 * s))], 0.05 * s, plane='XZ',
                  at=(0, sy * (w / 2 + 0.025 * s), 0))
    m.cyl(0.22 * s, w + 0.06 * s, axis='Y', at=_xz(_add(rb, _mul(n0, 0.1 * s))), segs=10)
    _boss(m, rb, 0.12 * s, w + 0.5 * s)
    for sy in (-1, 1):
        m.extrude([_add(rs, _add(_mul(u1, -0.5 * s), _mul(n1, 0.3 * s))), _add(rs, _add(_mul(u1, 0.5 * s), _mul(n1, 0.3 * s))),
                   _add(rs, _add(_mul(u1, 0.1 * s), _mul(n1, -0.1 * s))), _add(rs, _add(_mul(u1, -0.1 * s), _mul(n1, -0.1 * s)))],
                  0.05 * s, plane='XZ', at=(0, sy * 0.13 * s, 0))
    _boss(m, rs, 0.07 * s, 0.36 * s)
    for sy in (-1, 1):
        m.tube(_xz(_add(_mul(u0, 0.5 * s), _mul(n0, 0.3 * s)), sy * 0.15 * s),
               _xz(_add(Cm, _mul(n0, 0.43 * s)), sy * 0.15 * s), 0.035 * s, mat="dark", segs=6)
        m.tube(_xz(_add(Cm, _mul(n1, 0.43 * s)), sy * 0.15 * s),
               _xz(_add((L - 0.6 * s, 0), _mul(n1, 0.25 * s)), sy * 0.15 * s), 0.035 * s, mat="dark", segs=6)
    b.commit("boom", m)
    b.socket("tip", at=(L, 0, 0))
    b.socket("ram_boom", at=_xz(rb))
    b.socket("ram_stick", at=_xz(rs))


@part("Stick.MaterialHandler", show=[{}, dict(length=8.0)])
def stick_material_handler(b, length=6.0):
    """Gooseneck ("banana") grab stick of a material handler: slender box, cranked near the boom pivot,
    with the stick-cylinder lug under the crank and a free-hanging tool link at the tip.
    ORIGIN: boom-tip pivot pin.  Extends +X to the tool suspension pin at (length,0,0); the crank bulges to
    +Z (outer side), the cylinder lug is on -Z (belly).
    Parameter: length (6 m; 8 m for port machines); section scales with sqrt(length/6).
    Extent (6): x -0.27..6.16, y +-0.31, z -0.28..0.81.
    Sockets: "tip" tool suspension pin (hang P.Grapple.* / P.Magnet here, unrotated); "ram_stick" cylinder
    rod pin on the belly at 0.17*length."""
    L = length; s = sqrt(L / 6.0); w = 0.42 * s
    Cm = (0.24 * L, 0.075 * L)
    poly, u0, n0, u1, n1 = _banana(L, Cm, 0.46 * s, 0.62 * s, 0.26 * s, soft=0.06)
    rs = _add(_mul(u0, 0.17 * L / u0[0]), _mul(n0, -0.50 * s))
    m = b.buf()
    m.extrude(poly, w, plane='XZ')
    _boss(m, (0, 0), 0.17 * s, w + 0.2 * s)
    _boss(m, (L, 0), 0.10 * s, w + 0.12 * s)
    for sy in (-1, 1):
        m.extrude([_add(rs, _add(_mul(u0, -0.5 * s), _mul(n0, 0.3 * s))), _add(rs, _add(_mul(u0, 0.55 * s), _mul(n0, 0.3 * s))),
                   _add(rs, _add(_mul(u0, 0.1 * s), _mul(n0, -0.1 * s))), _add(rs, _add(_mul(u0, -0.1 * s), _mul(n0, -0.1 * s)))],
                  0.05 * s, plane='XZ', at=(0, sy * 0.13 * s, 0))
    _boss(m, rs, 0.07 * s, 0.36 * s)
    for sy in (-1, 1):
        m.tube(_xz(_add(Cm, _mul(n1, 0.34 * s)), sy * 0.1 * s), _xz((L - 0.4 * s, 0.16 * s), sy * 0.1 * s),
               0.03 * s, mat="dark", segs=6)
    b.commit("stick", m)
    b.socket("tip", at=(L, 0, 0))
    b.socket("ram_stick", at=_xz(rs))


def _hanger(m, z1, r=0.2):
    """Suspension link + hydraulic rotator below the origin pin, down to z1."""
    m.cyl(0.07, 0.34, axis='Y', at=(0, 0, 0), segs=8, mat="metal")
    for sy in (-1, 1):
        m.extrude([(-0.09, 0.09), (0.09, 0.09), (0.11, -0.30), (-0.11, -0.30)], 0.04, plane='XZ', at=(0, sy * 0.12, 0))
    m.cyl(0.06, 0.34, axis='X', at=(0, 0, -0.26), segs=8, mat="metal")
    m.lathe([(r * 0.7, -0.22), (r, -0.30), (r, z1 + 0.06), (r * 1.25, z1 + 0.06), (r * 1.25, z1)], axis='Z', segs=12)


def _claws(b, root, claw, n, piv, swing, opening, ram, lug, r):
    """The n claws of a grapple round its axis, with a cylinder each.  claw(m, T) models a closed one about its pivot;
    T turns a point (radius, z) into the claw's own frame.  One joint `grab` works them all: a slide on the axis which
    every claw is aimed at.  0 = half open, max = closed, min = fully open.
    piv = pivot, ram = cylinder pin on the head, lug = cylinder pin on the claw from its pivot; swing in degrees."""
    top = piv[0] * tan(radians(swing / 2))
    dz = piv[0] * tan(radians(swing * (0.5 - opening)))
    a0 = 180.0 - swing / 2                               # direction pivot -> slide when closed

    def T(p):
        return _rot(p, -a0)

    def on(parent, name, buf, at, to, target):           # as Builder.aimed, but at and to in the parent's space
        ob = b.aimed(name, buf, at, to, target)
        ob.parent = parent
        return ob
    axis = b.rig(b.empty("grab_axis", at=(0, 0, piv[1]), parent=root), name="grab_axis")
    b.joint("grab", "up", at=(0, 0, dz), parent=axis, min=-round(top, 4), max=round(top, 4), rate=0.2)
    lens = [_len(_sub(_add(piv, _rot(lug, swing * i / 6)), ram)) for i in range(7)]
    lo, hi = min(lens), max(lens)
    mc, mb, mr = b.buf(), b.buf(), b.buf()
    claw(mc, T)
    mb.tube((0, 0, 0), (0.88 * lo, 0, 0), r)
    mr.tube((0, 0, 0), (min(hi - 0.8 * lo, 0.97 * lo), 0, 0), r * 0.55)
    q = _add(piv, _rot(lug, swing * opening))
    ram_in = _rot(_sub(ram, piv), -(a0 + swing * opening))
    for i in range(n):
        side = b.rig(b.empty(f"claw_side{i}", rot=(0, 0, 360.0 * i / n), parent=root), name=f"claw_side{i}")
        mc = on(side, f"claw{i}", mc, _xz(piv), (0, 0, piv[1] + dz), "grab")
        mb = on(side, f"claw_ram{i}", mb, _xz(ram), _xz(q), f"claw_rod{i}")
        mr = on(mc, f"claw_rod{i}", mr, _xz(T(lug)), _xz(ram_in), f"claw_ram{i}")


@part("Grapple.OrangePeel", show=[{}, dict(opening=0.0), dict(tines=4, opening=1.0)])
def grapple_orange_peel(b, tines=5, opening=0.6):
    """Free-hanging orange-peel (scrap) grapple, ~0.8 m3: suspension link, rotator, central column with a
    star head, 4-5 curved pointed tines each with its own cylinder.
    ORIGIN: top suspension pin (stick "tip"); the grapple hangs along -Z (do not rotate it with the stick).
    RIG: grab = slide that works all tines: +0.2146 closed, 0 half open, -0.2146 fully open.
    Parameters: tines = 4 or 5; opening = 0 closed (tips meet under the column) .. 1 fully open.
    Extent: closed d 2.2, z -2.48..0.09; default d 2.9, z -2.44; fully open d 3.4, z -2.16.   Sockets: "grab" centre of the claws."""
    root = _frame(b, "grab_frame")
    m = b.buf()
    _hanger(m, -0.62)
    m.lathe([(0.17, -0.62), (0.17, -1.55), (0.0, -1.62)], axis='Z', segs=10)
    m.lathe([(0.2, -0.66), (0.52, -0.78), (0.52, -0.92), (0.2, -0.98)], axis='Z', segs=tines * 2, smooth=False)
    b.commit("grapple", m, parent=root)
    path = [(0.0, 0.0), (0.40, -0.12), (0.62, -0.55), (0.55, -1.02), (0.20, -1.42), (-0.38, -1.62)]
    wid = [0.30, 0.56, 0.66, 0.54, 0.32, 0.05]
    inner = _offset_path(path, -0.06)
    inner[-1] = _add(path[-1], (0.0, 0.03))

    def tine(m, T):
        rings = [[_xz(T(o), -wd / 2), _xz(T(o), wd / 2), _xz(T(n), wd / 2), _xz(T(n), -wd / 2)]
                 for o, n, wd in zip(path, inner, wid)]
        m.loft(rings[:4], mat=["body", "body", "worn", "body", "body", "worn"])      # painted only outside, above the scrap
        m.loft(rings[3:], mat="worn")
        m.cyl(0.06, 0.4, axis='Y', segs=8, mat="metal")
        m.beam(_xz(T((0.42, -0.2))), _xz(T((0.67, -0.42))), 0.08, 0.1)
    _claws(b, root, tine, tines, (0.44, -0.86), 52.0, max(0.0, min(1.0, opening)), (0.30, -0.42), (0.60, -0.42), 0.065)
    b.socket("grab", at=(0, 0, -2.2))


@part("Grapple.Clamshell", show=[{}, dict(opening=1.0)])
def grapple_clamshell(b, width=1.3, opening=0.35):
    """Free-hanging hydraulic clamshell bucket for bulk material (~1.5 m3): suspension link, rotator, head
    beam, two hollow shells closing on a toothless lip, two cylinders.
    ORIGIN: top suspension pin; hangs along -Z; the shells open along +-X.
    RIG: grab = slide that works both shells: +0.1514 closed, 0 half open, -0.1514 fully open.
    Parameters: width (across Y, 1.3 m); opening 0 closed .. 1 fully open.
    Extent: default x +-1.26, y +-0.69, z -2.37..0.09; fully open x +-1.45, z -2.14.   Sockets: "grab"."""
    root = _frame(b, "grab_frame")
    m = b.buf()
    _hanger(m, -0.6)
    m.box((1.0, width * 0.6, 0.3), at=(0, 0, -0.75))
    piv = (0.34, -0.92)
    for sx in (1, -1):
        m.cyl(0.07, width * 0.7, axis='Y', at=(piv[0] * sx, 0, piv[1]), segs=8, mat="metal")
    b.commit("clamshell", m, parent=root)
    shell = [(-0.34, -1.40), (0.30, -1.22), (0.72, -0.80), (0.82, -0.30), (0.74, 0.0)]     # rel. pivot, +X half
    side = shell + [(0.0, 0.08), (-0.34, -0.55)]
    lug = (0.70, -0.12)

    def half(m, T):
        m.extrude([T(p) for p in _strip(shell, 0.05)], width, plane='XZ', mat=_shell_mats(shell, 1))
        for sy in (-1, 1):
            _cheek(m, side, 0.04, sy * (width / 2 + 0.02), lead=(6,), z=-1.0, T=T)
        a, c = T((-0.39, -1.38)), T((-0.29, -1.36))
        m.beam(_xz(a), _xz(c), width + 0.08, 0.05, mat="worn")
        r1 = T(lug)
        m.beam(_xz(r1, -width / 2), _xz(r1, width / 2), 0.12, 0.12)
    _claws(b, root, half, 2, piv, 48.0, max(0.0, min(1.0, opening)), (0.12, -0.66), lug, 0.07)
    b.socket("grab", at=(0, 0, -2.2))


@part("Magnet", show=[{}])
def magnet(b, d=1.5):
    """Scrap lifting electromagnet hanging on three chains.
    ORIGIN: top suspension pin / ring; hangs along -Z.   Parameter: d = disc diameter (1.2-1.8 m).
    Extent: d x d, z -1.75..0.07.   Sockets: "grab" centre of the pole face."""
    r = d / 2
    m = b.buf()
    m.cyl(0.07, 0.3, axis='Y', at=(0, 0, 0), segs=8, mat="metal")
    m.lathe([(0.05, -0.02), (0.14, -0.12), (0.14, -0.22), (0.05, -0.3)], axis='Z', segs=8, mat="metal")
    zt = -1.42
    for i in range(3):
        a = 2 * pi * i / 3 + pi / 6
        m.tube((0.06 * cos(a), 0.06 * sin(a), -0.26), (r * 0.66 * cos(a), r * 0.66 * sin(a), zt + 0.08), 0.03,
               mat="dark", segs=5)
        m.box((0.16, 0.06, 0.16), at=(r * 0.66 * cos(a), r * 0.66 * sin(a), zt + 0.05), rot=(0, 0, degrees(a)))
    m.lathe([(0.0, zt), (r * 0.9, zt), (r, zt - 0.08), (r, zt - 0.26), (r * 0.93, zt - 0.32), (0.0, zt - 0.32)],
            axis='Z', segs=20)
    m.lathe([(0.0, zt + 0.1), (0.3, zt + 0.1), (0.36, zt)], axis='Z', segs=10, mat="dark")
    m.lathe([(r * 0.93, zt - 0.325), (r * 0.80, zt - 0.335), (r * 0.80, zt - 0.325)], axis='Z', segs=20, mat="metal")
    b.commit("magnet", m)
    b.socket("grab", at=(0, 0, zt - 0.33))


# ==============================================================================================
# wheel loader front
# ==============================================================================================
@part("Bucket.Loader", show=[{}, dict(width=3.6, teeth=False), dict(width=2.5)])
def bucket_loader(b, width=3.0, teeth=True, pin_spacing=1.2, scale=1.0):
    """Wheel-loader general purpose bucket (~4 m3 at 3.0 m): flat floor, curved back, spill guard, side
    plates, bolt-on cutting edge and optional teeth, rear hinge brackets.
    ORIGIN: centre of the LOWER hinge pin line (lift-arm "tip").  The bucket extends +X; rot 0 = floor level
    with the floor underside 0.36*scale below the pin (so the pins sit ~0.4 m above ground when digging).
    Parameters: width (2.5 small / 3.0 medium / 3.6 large loader); teeth; pin_spacing = y distance between
    the two lift-arm brackets (match P.Arm.Loader spacing); scale = scale of the side profile and of the
    hinge geometry (1.0 for a 3.2 m lift arm; A.Arm.Loader passes arm_length/3.2).
    Extent (3.0, scale 1): x -0.17..1.82 (1.62 without teeth), y +-1.56, z -0.37..1.21.
    Sockets: "link" upper (tilt-link) pin on the centreline at (-0.07,0,0.45)*scale; "tip" cutting edge."""
    k = scale
    w = width / k
    ps = pin_spacing / k
    shell = [(1.50, -0.32), (0.44, -0.32), (0.22, -0.21), (0.13, 0.05), (0.15, 0.50), (0.29, 0.85), (0.50, 1.02),
             (0.66, 1.05)]
    m = MeshBuf()
    m.extrude(_strip(shell, -0.045), w, plane='XZ', mat=_shell_mats(shell, 2))
    side = shell + [(1.02, 0.40)]
    for sy in (-1, 1):
        _cheek(m, side, 0.04, sy * (w / 2 + 0.02), lead=(7, 8))
        m.extrude([(1.52, -0.33), (1.05, 0.40), (0.95, 0.40), (1.25, -0.33)], 0.03, plane='XZ',
                  at=(0, sy * (w / 2 + 0.05), 0), mat="worn")
    # spill guard
    m.extrude(_strip([(0.60, 1.04), (0.80, 1.19)], 0.03), w * 0.94, plane='XZ', mat=["worn"] + ["body"] * 5)
    # cutting edge
    m.box((0.34, w + 0.08, 0.05), at=(1.45, 0, -0.335), mat="worn")
    if teeth:
        n = max(5, int(round(width / 0.4)) + 1)
        for i in range(n):
            y = (i / (n - 1) - 0.5) * (w - 0.08)
            _tooth(m, (1.56, -0.325), (0.995, -0.08), 0.26, 0.09, y, 0.11)
    # rear stiffening box + hinge brackets
    m.extrude([(0.14, 0.30), (0.02, 0.36), (0.02, 0.62), (0.2, 0.70)], w * 0.9, plane='XZ')
    for sy in (-1, 1):
        for dy in (-0.11, 0.11):
            m.extrude([(0.40, -0.345), (0.24, -0.24), (0.15, 0.05), (0.16, 0.32), (-0.10, 0.10), (-0.13, -0.04), (-0.04, -0.14)], 0.05,
                      plane='XZ', at=(0, sy * ps / 2 + dy, 0))
        m.cyl(0.07, 0.34, axis='Y', at=(0, sy * ps / 2, 0), segs=8, mat="metal")
    lk = (-0.07, 0.45)
    for dy in (-0.10, 0.10):
        m.extrude([(0.15, 0.20), (0.22, 0.70), (-0.07, 0.57), (-0.17, 0.45), (-0.07, 0.33)], 0.05, plane='XZ', at=(0, dy, 0))
    m.cyl(0.06, 0.32, axis='Y', at=_xz(lk), segs=8, mat="metal")
    mm = b.buf()
    mm.merge(m, scale=k)
    b.commit("bucket", mm)
    b.socket("link", at=_xz(_mul(lk, k)))
    b.socket("tip", at=(1.62 * k, 0, -0.34 * k))


@part("Arm.Loader", show=[{}, dict(length=4.2)])
def arm_loader(b, length=3.2, spacing=1.2):
    """Pair of wheel-loader lift arms (Z-bar linkage): two cranked plate arms joined at the crank by a cross
    tube, which is also the bellcrank pivot.  The bellcrank itself is the separate part P.Bellcrank.Loader
    (it has to rotate) and the tilt link is drawn by A.Arm.Loader.
    ORIGIN: frame pivot pin line, on the centreline.  Chord along +X to the bucket pins at (length,+-spacing/2,0);
    the crank bulges to +Z.  On a medium loader the chord swings from -40 deg (bucket on the ground) to +36.
    Parameters: length = pivot to bucket pin (3.2 m medium loader, 4.2 large); spacing = y distance between
    the arm centres (1.2).  Section scales with length/3.2.
    Extent (3.2): x -0.21..3.38, y +-0.73, z -0.25..0.71.
    Sockets: "tip" bucket pin line (centre); "ram" lift-cylinder pin on the lugs under the front leg at
    (0.625,0,-0.036)*length (PAIR of rams at y=+-spacing/2); "crank" bellcrank pivot = cross-tube axis at
    (0.478,0,0.144)*length (centre)."""
    L = length; s = L / 3.2; t = 0.11 * s
    Cm = (0.45 * L, 0.14 * L)
    poly, u0, n0, u1, n1 = _banana(L, Cm, 0.36 * s, 0.50 * s, 0.30 * s, soft=0.07)
    rx = 0.625 * L
    ram = (rx, Cm[1] * (L - rx) / (L - Cm[0]) - 0.42 * s)
    crank = (0.478 * L, 0.144 * L)
    m = b.buf()
    for sy in (-1, 1):
        y = sy * spacing / 2
        m.extrude(poly, t, plane='XZ', at=(0, y, 0))
        _boss(m, (0, 0), 0.15 * s, t + 0.10 * s, y=y)
        _boss(m, (L, 0), 0.12 * s, t + 0.10 * s, y=y)
        m.extrude([_add(ram, _add(_mul(u1, -0.42 * s), _mul(n1, 0.34 * s))), _add(ram, _add(_mul(u1, 0.42 * s), _mul(n1, 0.34 * s))),
                   _add(ram, _add(_mul(u1, 0.11 * s), _mul(n1, -0.11 * s))), _add(ram, _add(_mul(u1, -0.11 * s), _mul(n1, -0.11 * s)))],
                  t, plane='XZ', at=(0, y, 0))
        _boss(m, ram, 0.075 * s, t + 0.14 * s, y=y)
    m.cyl(0.13 * s, spacing, axis='Y', at=_xz(crank), segs=10)
    m.cyl(0.19 * s, 0.42 * s, axis='Y', at=_xz(crank), segs=10, mat="metal")
    b.commit("arms", m)
    b.socket("tip", at=(L, 0, 0))
    b.socket("ram", at=_xz(ram))
    b.socket("crank", at=_xz(crank))


@part("Bellcrank.Loader", show=[{}])
def bellcrank_loader(b, size=1.0):
    """Z-bar bellcrank (tilt lever) of a wheel loader: a pair of boomerang-shaped plates on a hub.
    ORIGIN: its pivot (P.Arm.Loader "crank").  The upper arm runs along +X to the tilt-cylinder pin at
    (0.80*size,0,0); the lower arm points back and down to the tilt-link pin 0.90*size away at
    (-0.856,0,-0.278)*size (162 deg from the upper arm).
    Parameter: size (1.0 for a 3.2 m lift arm; = arm length / 3.2).
    Extent: x -0.96..0.91, y +-0.19, z -0.37..0.24.
    Sockets: "ram" tilt-cylinder rod pin; "link" tilt-link pin."""
    s = size
    ramp = (0.80 * s, 0.0)
    lk = _rot((-0.90 * s, 0.0), 18.0)
    m = b.buf()
    ul = _unit(lk); n = _left(ul)
    poly = [(0.0, 0.24 * s), (ramp[0], 0.10 * s), (ramp[0] + 0.11 * s, 0.0), (ramp[0], -0.10 * s), (0.10 * s, -0.22 * s),
            _add(lk, _mul(n, 0.10 * s)), _add(lk, _mul(ul, 0.11 * s)), _add(lk, _mul(n, -0.10 * s)), (-0.16 * s, 0.20 * s)]
    for dy in (-0.15 * s, 0.15 * s):
        m.extrude(poly, 0.05 * s, plane='XZ', at=(0, dy, 0))
    _boss(m, (0, 0), 0.20 * s, 0.38 * s)
    for p in (ramp, lk):
        _boss(m, p, 0.065 * s, 0.38 * s)
    b.commit("crank", m)
    b.socket("ram", at=_xz(ramp))
    b.socket("link", at=_xz(lk))


# ==============================================================================================
# bulldozer blade, push arms, ripper
# ==============================================================================================
@part("Blade.Dozer", show=[{}, dict(style='S'), dict(style='U', width=4.3, height=1.9)])
def blade_dozer(b, width=3.9, height=1.6, style='SU', push_spacing=None, lift_y=0.6):
    """Bulldozer blade: curved moldboard (concave towards +X) boxed at the back, bolt-on cutting edge and
    end bits, end plates, rear stiffeners, push-arm / tilt / lift lugs.
    ORIGIN: centre of the REAR face at push-arm pin height, i.e. 0.5 m above the cutting edge (the blade
    spans z = -0.5 .. height-0.5).  The blade faces +X.
    Parameters: width (D6 3.3, D8 3.9, D10 4.9); height (1.3 / 1.6 / 2.1); style 'S' straight, 'SU'
    semi-universal (short wings angled forward 25 deg) or 'U' universal (long wings).
    Extent (3.9 x 1.6): x -0.16..0.84 (S 0.60; U 4.3 x 1.9: 1.20), y +-2.00, z -0.54..1.10.
    push_spacing = y distance between the two push-arm lug pairs (default width-0.8 - must equal the
    P.PushArm.Dozer spacing); lift_y = lateral position of the lift-cylinder lugs (0.6).
    Sockets: "push_l"/"push_r" push-arm pins at y=+-push_spacing/2, z=0; "tilt_l"/"tilt_r" tilt-brace pins
    above them at z=0.5*height; "lift_l"/"lift_r" lift-cylinder pins at y=+-lift_y, z=0.25*height-0.1."""
    w, h = width, height
    k = h / 1.6
    zs = [0.0, 0.12, 0.30, 0.50, 0.70, 0.88, 1.0]
    xs = [0.50, 0.36, 0.25, 0.21, 0.25, 0.37, 0.54]
    front = [(x * k, -0.5 + z * h) for x, z in zip(xs, zs)]
    prof = front + [(0.36 * k, h - 0.5), (0.0, 0.5 * h - 0.5), (0.0, -0.34), (0.22 * k, -0.5)]
    ww = {'S': 0.0, 'SU': 0.13 * w, 'U': 0.24 * w}[style]
    fwd = ww * 0.47
    if ww > 0:
        st = [(-w / 2, fwd), (-w / 2 + ww, 0.0), (w / 2 - ww, 0.0), (w / 2, fwd)]
    else:
        st = [(-w / 2, 0.0), (w / 2, 0.0)]
    m = b.buf()
    m.loft([[(x + dx, y, z) for x, z in prof] for y, dx in st],            # the face the earth rolls up is bare, the back painted
           mat=["worn"] * (len(front) - 1) + ["body"] * 4 + ["worn"] + ["body"] * 2)
    # end plates (project forward of the moldboard)
    plate = front + [(0.36 * k, h - 0.5), (0.0, 0.5 * h - 0.5), (0.0, -0.34), (0.22 * k, -0.5)]
    plate = [front[0], (0.60 * k, -0.2), (0.58 * k, h - 0.52), front[-1]] + plate[len(front):]
    for sy in (-1, 1):
        _cheek(m, plate, 0.05, sy * (w / 2 + 0.025), lead=(0, 1), z=-0.2, T=lambda p: (p[0] + fwd, p[1]))
    # cutting edge + end bits
    lo, up = front[0], front[1]
    tdir = _unit(_sub(up, lo)); nf = (tdir[1], -tdir[0])
    mid = _add(_add(lo, _mul(tdir, 0.09)), _mul(nf, 0.03))
    for (y0, d0), (y1, d1) in zip(st[:-1], st[1:]):
        m.beam((mid[0] + d0, y0, mid[1]), (mid[0] + d1, y1, mid[1]), 0.30, 0.045, mat="worn", up=(nf[0], 0, nf[1]))
    # rear structure: top rail, horizontal stiffener
    m.box((0.14, w - 2 * ww, 0.14), at=(0.30 * k, 0, h - 0.5 - 0.09))
    m.box((0.12, w - 2 * ww, 0.3), at=(-0.05, 0, -0.1))
    py = (w - 0.8 if push_spacing is None else push_spacing) / 2
    for sy in (-1, 1):
        for dy in (-0.11, 0.11):
            m.extrude([(0.05, -0.3), (0.05, 0.25), (-0.1, 0.12), (-0.16, 0.0), (-0.1, -0.12)], 0.05, plane='XZ',
                      at=(0, sy * py + dy, 0))
            m.extrude([(0.1, 0.5 * h - 0.2), (0.1, 0.5 * h + 0.2), (-0.03, 0.5 * h + 0.1), (-0.08, 0.5 * h),
                       (-0.03, 0.5 * h - 0.1)], 0.05, plane='XZ', at=(0, sy * py + dy, 0))
            m.extrude([(0.05, 0.25 * h - 0.3), (0.05, 0.25 * h + 0.1), (-0.06, 0.25 * h), (-0.1, 0.25 * h - 0.1),
                       (-0.06, 0.25 * h - 0.2)], 0.05, plane='XZ', at=(0, sy * lift_y + dy, 0))
        b.socket("push_l" if sy > 0 else "push_r", at=(0, sy * py, 0))
        b.socket("tilt_l" if sy > 0 else "tilt_r", at=(0, sy * py, 0.5 * h))
        b.socket("lift_l" if sy > 0 else "lift_r", at=(0, sy * lift_y, 0.25 * h - 0.1))
    b.commit("blade", m)


@part("PushArm.Dozer", show=[{}])
def push_arm_dozer(b, length=3.2, spacing=3.1):
    """Pair of bulldozer push arms: box beams from the trunnions on the track frames to the blade.
    ORIGIN: centre of the trunnion line (axis Y).  Arms extend +X to the blade pins at (length,+-spacing/2,0).
    Parameters: length = trunnion to blade pin (3.2 m D8); spacing = y distance between the arms
    (= blade width - 0.8; must clear the tracks, D8 over-track width is 2.65 m).
    Extent: x -0.22..3.30, y +-1.72, z -0.20..0.38.
    Sockets: "tip" centre of the blade pin line; "tip_l"/"tip_r"; "brace_l"/"brace_r" tilt-cylinder /
    brace lug on top of each arm at 0.55*length."""
    L = length
    m = b.buf()
    for sy in (-1, 1):
        y = sy * spacing / 2
        m.extrude([(-0.1, 0.2), (L * 0.55, 0.2), (L - 0.12, 0.12), (L + 0.1, 0.0), (L - 0.12, -0.12),
                   (L * 0.5, -0.19), (-0.1, -0.19), (-0.22, 0.0)], 0.2, plane='XZ', at=(0, y, 0))
        m.cyl(0.2, 0.34, axis='Y', at=(0, y, 0), segs=12, mat="metal")
        m.cyl(0.1, 0.28, axis='Y', at=(L, y, 0), segs=8, mat="metal")
        m.extrude([(L * 0.55 - 0.3, 0.18), (L * 0.55 + 0.3, 0.18), (L * 0.55 + 0.08, 0.38), (L * 0.55 - 0.08, 0.38)],
                  0.14, plane='XZ', at=(0, y, 0))
        b.socket("tip_l" if sy > 0 else "tip_r", at=(L, y, 0))
        b.socket("brace_l" if sy > 0 else "brace_r", at=(L * 0.55, y, 0.3))
    b.commit("arms", m)
    b.socket("tip", at=(L, 0, 0))


@part("Ripper.Dozer", show=[{}, dict(shanks=3, lift=0.2)])
def ripper_dozer(b, shanks=1, lift=1.0):
    """Rear parallelogram ripper for a bulldozer: mounting bracket, lower links, upper links, diagonal lift
    cylinders, tool beam (carriage) and 1 (deep, single-shank) or 3 curved shanks with replaceable tips.
    ORIGIN: centre of the mounting face on the tractor rear, at the LOWER link pin line; mount it 0.8 m
    above ground.  NOTE: it extends towards -X (rearwards).
    Parameters: shanks = 1 or 3; lift = 0 (ripping: links 20 deg down, tip 0.52 m (1 shank) / 0.47 m (3)
    below ground with the mount at 0.8 m) .. 1 (raised: links 32 deg up, tip 0.48 / 0.53 m above ground,
    lowest point of the shank 0.41 / 0.46 m above ground).
    Extent (1 shank, lift 1): x -1.65..0.10, y +-0.70 (3 shanks +-1.20), z -0.39..1.81;
    lift 0: x -1.75..0.10, z -1.40..1.07.
    RIG: ripper = lower links: -32 raised .. +20 in the ground; the carriage stays level.
    Sockets: "tip" point of the centre shank."""
    phi = -20.0 + 52.0 * max(0.0, min(1.0, lift))
    ll = 1.15; hh = 0.85
    bw = 2.4 if shanks >= 3 else 1.3
    ly = 0.5
    root = _frame(b, "ripper_frame")
    links = b.joint("ripper", "pitch", rot=(0, phi, 0), parent=root, min=-32, max=20, rate=12)
    tool = _plumb(b, "ripper_tool", links, (-ll, 0), root)
    m, lk, tb, up = b.buf(), b.buf(), b.buf(), b.buf()
    for sy in (-1, 1):
        y = sy * ly
        # mounting bracket on the tractor
        m.extrude([(0.06, -0.22), (0.06, hh + 0.22), (-0.08, hh + 0.16), (-0.16, hh), (-0.08, hh - 0.2),
                   (-0.08, 0.2), (-0.16, 0.0), (-0.08, -0.18)], 0.34, plane='XZ', at=(0, y, 0))
        lk.beam((0, y, 0), (-ll, y, 0), 0.26, 0.16, up=(0, 1, 0))
        up.beam((0, y, 0), (ll, y, 0), 0.18, 0.14, up=(0, 1, 0))
        for z in (0, hh):
            m.cyl(0.1, 0.4, axis='Y', at=(0, y, z), segs=8, mat="metal")
            tb.cyl(0.1, 0.3, axis='Y', at=(0, y, z), segs=8, mat="metal")
    m.box((0.1, 2 * ly, hh * 0.7), at=(0.02, 0, hh / 2))
    b.commit("mount", m, parent=root)
    b.commit("links", lk, parent=links)
    # carriage (tool beam) with the shanks
    tb.extrude([(0.16, -0.2), (0.14, hh + 0.16), (-0.16, hh + 0.16), (-0.62, 0.42), (-0.66, -0.2)], 2 * ly - 0.2, plane='XZ')
    tb.box((0.62, bw, 0.5), at=(-0.36, 0, 0.06))
    big = 1.0 if shanks >= 3 else 1.05
    shank = [(-0.20, 1.05), (0.14, 1.05), (0.14, -0.25), (0.20, -0.62), (0.52, -0.92), (0.50, -1.02), (0.12, -0.98),
             (-0.12, -0.72), (-0.20, -0.30)]
    ys = [0.0] if shanks < 3 else [-(bw / 2 - 0.2), 0.0, bw / 2 - 0.2]
    cx, cz = -0.40, 0.1
    for y in ys:
        tb.extrude([(cx + x * big, cz + z * big) for x, z in shank], 0.1 * big, plane='XZ', at=(0, y, 0), mat="worn")
        tb.extrude([(cx + x * big, cz + z * big) for x, z in [(0.26, -0.70), (0.56, -0.92), (0.52, -1.05), (0.2, -0.98)]],
                   0.13 * big, plane='XZ', at=(0, y, 0), mat="worn")
    b.commit("carriage", tb, parent=tool)
    # upper links and lift cylinders
    lo = _rot((-ll, 0), -phi)
    _pin(b, "ripper_pin", (0, hh), tool)
    b.aimed("ripper_upper", up, (0, 0, hh), _xz(_add(lo, (0, hh))), "ripper_pin", parent=root)
    r0, r1 = (-0.02, hh + 0.05), (0.08, 0.12)
    _cylinder(b, "ripper_ram", r0, _add(lo, r1), 0.085,
              [_len(_sub(_add(_rot((-ll, 0), 20.0 - 52.0 * i / 8), r1), r0)) for i in range(9)], root, tool, ys=(-0.2, 0.2), mat="metal")
    b.socket("tip", at=(lo[0] + cx + 0.54 * big, 0, lo[1] + cz - 0.98 * big))


# ==============================================================================================
# auger, drill mast, cutter drum
# ==============================================================================================
def _helix(m, r0, r1, z0, z1, pitch, t=0.03, segs=12, mat="metal", phase=0.0):
    """Helical flighting about the Z axis between radii r0 (stem) and r1, from z0 down to z1 (z1 < z0),
    as a swept strip of thickness t (closed solid)."""
    n = max(2, int(round(abs(z0 - z1) / pitch * segs)))
    v, f = [], []
    for i in range(n + 1):
        a = phase + 2 * pi * i / segs
        z = z0 + (z1 - z0) * i / n
        c, s = cos(a), sin(a)
        v += [(r0 * c, r0 * s, z + t / 2), (r1 * c, r1 * s, z + t / 2), (r1 * c, r1 * s, z - t / 2), (r0 * c, r0 * s, z - t / 2)]
    for i in range(n):
        a, c = 4 * i, 4 * (i + 1)
        f += [(a, a + 1, c + 1, c), (a + 1, a + 2, c + 2, c + 1), (a + 2, a + 3, c + 3, c + 2)]
    f += [(0, 1, 2, 3), (4 * n, 4 * n + 1, 4 * n + 2, 4 * n + 3)]
    m.raw(v, f, mat=mat)


@part("Auger", show=[{}, dict(length=3.0, d=1.2)])
def auger(b, length=6.0, d=0.8):
    """Continuous-flight auger: helical flighting on a tubular stem, cutting head with pilot bit, square
    drive stub on top.
    ORIGIN: top of the drive stub (where the rotary head grips it), on the axis; the auger extends along -Z
    to the pilot bit tip at z = -length.
    Parameters: length (overall, 3-12 m); d = flight diameter (0.4-1.5 m); pitch = 0.9*d.
    Extent: d x d x length.   Sockets: "tip" pilot bit point."""
    r = d / 2
    rs = max(0.06, min(0.11, r * 0.28))
    m = b.buf()
    m.box((rs * 1.7, rs * 1.7, 0.35), at=(0, 0, -0.175), mat="metal")
    m.cyl(rs * 1.5, 0.08, axis='Z', at=(0, 0, -0.36), segs=8, mat="metal")
    m.cyl(rs, length - 0.55, axis='Z', at=(0, 0, -0.35 - (length - 0.55) / 2), segs=8, mat="worn")
    _helix(m, rs * 0.9, r, -0.55, -(length - 0.3), 0.9 * d, t=max(0.03, 0.03 * d), mat="worn",
           segs=12 if length / d < 12 else 8)
    # cutting head: two blades + pilot bit
    zb = -(length - 0.24)
    for sgn in (-1, 1):
        m.box((r * 0.95, 0.06, 0.16), at=(sgn * r * 0.52, 0, zb), rot=(sgn * 25, 0, 0), mat="worn")
    m.lathe([(rs * 1.1, -(length - 0.3)), (rs * 0.9, -(length - 0.12)), (0.0, -length)], axis='Z', segs=6, mat="worn",
            smooth=False)
    b.commit("auger", m)
    b.socket("tip", at=(0, 0, -length))


@part("Mast.Drill", show=[{}, dict(height=7.0, style='box'), dict(height=16.0, section=1.5)])
def mast_drill(b, height=10.0, style='lattice', head=0.88, section=0.8):
    """Drill / auger mast for a truck- or crawler-mounted drill rig: lattice (or box) leader with crown
    sheaves, guide rails on the working face and a sliding rotary head.
    ORIGIN: foot pivot pin (axis Y).  Follows the boom convention: the mast extends along +X (its travel
    position, lying forward over the carrier); raise it with rot=(0,-90,0) and its working face (local +Z,
    carrying the rotary head and the tool) then faces the REAR (-X).  Local -Z is the belly where the
    raising cylinder pushes.
    Parameters: height = foot pin to crown (10 m); style 'lattice' | 'box'; head = position of the rotary
    head as a fraction of the height (0.88 = tool fully retracted); section = side of the square mast
    section (0.8 auger truck, 1.4-1.6 crawler blasthole drill) - the head carriage, crown and foot scale
    with section/0.8.  Lattice bay length = max(1.0, 1.25*section, height/10), so <= ~1600 tris at any height.
    Extent (10, 0.8): x -0.25..10.43, y -0.62..0.80, z -0.68..1.23.  (16, 1.5): x -0.47..16.81, y -1.16..1.50,
    z -1.27..2.31.
    Sockets: "tool" under the rotary head spindle, rotated so that a tool modelled along -Z (P.Auger) hangs
    along the mast towards the foot - b.attach(auger(), to=mast, socket="tool"); "ram" raising-cylinder pin
    on the belly at 0.3*height; "top" crown."""
    H = height
    sw = section
    k = sw / 0.8
    m = b.buf()
    # foot
    x1 = 0.9 * k
    for sy in (-1, 1):
        m.extrude([(-0.25 * k, -0.2 * k), (0.0, -0.3 * k), (x1, -sw / 2), (x1, sw / 2), (0.0, 0.3 * k), (-0.25 * k, 0.2 * k)],
                  0.08 * k, plane='XZ', at=(0, sy * (sw / 2 - 0.04 * k), 0))
    m.cyl(0.11 * k, sw + 0.2 * k, axis='Y', at=(0, 0, 0), segs=8, mat="metal")
    if style == 'box':
        m.box((H - 0.7 * k, sw * 0.8, sw * 0.8), at=(0.7 * k + (H - 0.7 * k) / 2, 0, 0))
    else:
        Lt = H - 0.1 * k - (x1 - 0.1 * k)
        bay = max(1.0, 1.25 * sw, H / 10.0)
        m.truss((x1 - 0.1 * k, 0, 0), (H - 0.1 * k, 0, 0), sw, sw, chord=0.11 * k, brace=0.06 * k,
                bays=max(3, int(round(Lt / bay))))
    # guide rails on the working face (+Z)
    for sy in (-1, 1):
        m.beam((x1 - 0.1 * k, sy * 0.3 * k, sw / 2 + 0.05 * k), (H - 0.1 * k, sy * 0.3 * k, sw / 2 + 0.05 * k),
               0.08 * k, 0.1 * k, mat="metal")
    # crown: box + sheaves
    m.box((0.4 * k, sw + 0.1 * k, sw + 0.1 * k), at=(H + 0.1 * k, 0, 0.0))
    m.cyl(0.33 * k, 0.1 * k, axis='Y', at=(H + 0.1 * k, 0.18 * k, sw / 2 + 0.1 * k), segs=12, mat="metal")
    m.cyl(0.33 * k, 0.1 * k, axis='Y', at=(H + 0.1 * k, -0.18 * k, -sw / 2 + 0.05 * k), segs=12, mat="metal")
    # rotary head carriage
    hx = max(1.6 * k, min(H - 0.8 * k, head * H))
    zt = sw / 2
    m.box((0.9 * k, 0.9 * k, 0.16 * k), at=(hx, 0, zt + 0.16 * k))
    m.box((0.8 * k, 0.7 * k, 0.62 * k), at=(hx - 0.05 * k, 0, zt + 0.52 * k), mat="accent")
    m.cyl(0.2 * k, 0.5 * k, axis='Y', at=(hx + 0.12 * k, 0.55 * k, zt + 0.55 * k), segs=10, mat="metal")
    m.cyl(0.14 * k, 0.3 * k, axis='X', at=(hx - 0.55 * k, 0, zt + 0.55 * k), segs=8, mat="metal")
    # hoist rope from the crown to the head, feed cylinder along the side
    m.tube((H + 0.1 * k, 0.18 * k, zt + 0.43 * k), (hx + 0.4 * k, 0.18 * k, zt + 0.6 * k), 0.02 * k, mat="dark", segs=5)
    m.ram((1.0 * k, -(sw / 2 + 0.14 * k), 0.0), (min(H - 0.5 * k, hx + 0.2 * k), -(sw / 2 + 0.14 * k), 0.0), 0.08 * k)
    # belly lug
    rp = (0.3 * H, -(sw / 2 + 0.14 * k))
    for dy in (-0.12 * k, 0.12 * k):
        m.extrude([(rp[0] - 0.4 * k, -sw / 2 + 0.05 * k), (rp[0] + 0.4 * k, -sw / 2 + 0.05 * k), (rp[0] + 0.1 * k, rp[1] - 0.1 * k),
                   (rp[0] - 0.1 * k, rp[1] - 0.1 * k)], 0.05 * k, plane='XZ', at=(0, dy, 0))
    m.cyl(0.06 * k, 0.34 * k, axis='Y', at=_xz(rp), segs=8, mat="metal")
    b.commit("mast", m)
    b.socket("tool", at=(hx - 0.7 * k, 0, zt + 0.55 * k), rot=(0, 90, 0))
    b.socket("ram", at=_xz(rp))
    b.socket("top", at=(H + 0.3 * k, 0, 0))


@part("Drum.Cutter", show=[{}, dict(width=4.2, d=1.8)])
def drum_cutter(b, width=2.5, d=1.4):
    """Cutting drum of a surface miner / cold planer: steel drum with chevron (double-helix) rows of
    point-attack picks on tool holders, end rings and shaft stubs.
    ORIGIN: drum centre; rotation axis along Y.
    Parameters: width (2.2-2.5 road planer / small surface miner, 3.8-4.2 Wirtgen 4200 SM class);
    d = cutting diameter over the pick tips (1.1-1.9 m).
    Extent: d x (width+0.3) x d.   Sockets: "axle_l"/"axle_r" shaft ends."""
    R = d / 2
    r = R - 0.13
    m = b.buf()
    m.lathe([(0.12, -width / 2 - 0.15), (0.12, -width / 2), (r + 0.03, -width / 2), (r + 0.03, -width / 2 + 0.06),
             (r, -width / 2 + 0.06), (r, width / 2 - 0.06), (r + 0.03, width / 2 - 0.06), (r + 0.03, width / 2),
             (0.12, width / 2), (0.12, width / 2 + 0.15)], axis='Y', segs=24, mat="worn")
    starts = 3
    per = max(6, int(round((width / 2) / 0.105)))
    lead = 2 * pi / starts * 1.6
    bs = 0.055
    for side in (-1, 1):
        for st in range(starts):
            for i in range(per):
                u = (i + 0.5) / per
                y = side * (width / 2 - 0.08) * (1.0 - u * 0.98)
                a = 2 * pi * st / starts + lead * u + (0.3 if side > 0 else 0.0)
                a2 = a + 0.5 * 0.13 / r                    # tip leads in the cutting direction
                cr, sr = cos(a), sin(a)
                tx, tz = -sr, cr                            # tangent
                base = [((r - 0.02) * cr + tx * sx * bs, y + sy * bs, (r - 0.02) * sr + tz * sx * bs)
                        for sx, sy in ((-1.6, -1), (1.6, -1), (1.6, 1), (-1.6, 1))]
                mid = [((r + 0.07) * cos(a2) + tx * sx * bs * 0.7, y + sy * bs * 0.7,
                        (r + 0.07) * sin(a2) + tz * sx * bs * 0.7) for sx, sy in ((-1, -1), (1.2, -1), (1.2, 1), (-1, 1))]
                a3 = a + 1.0 * 0.13 / r
                tip = (R * cos(a3), y, R * sin(a3))
                m.raw(base + mid + [tip], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
                                           (4, 5, 8), (5, 6, 8), (6, 7, 8), (7, 4, 8)], mat="worn")
    b.commit("drum", m)
    b.socket("axle_l", at=(0, width / 2 + 0.15, 0))
    b.socket("axle_r", at=(0, -width / 2 - 0.15, 0))
