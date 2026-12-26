"""Small props for yards and sites (P.Yard.*), loads and stockpiles, and P.ContainerStack.Yard.

Common to all: ORIGIN at ground level in the centre of the footprint, front = +X.  Poles and plinths reach
below ground so that they sit well on uneven terrain.  Colour accents first: bold shapes, few triangles.
"""
from math import sin, cos, pi, radians, tan, hypot
from mvk.core import part, STD, MeshBuf
from mvk.parts.wheels import wheel_road
from mvk.parts.containers import container_flatrack
from mvk.parts.scenery_plant import scenery_weighbridge, load_coil
from mvk.parts.scenery_site import scenery_culvert


def _pad(m, L, W, at=(0, 0), h=0.15):
    m.box((L, W, h + 0.5), at=(*at, -0.5), origin='b', mat="concrete")


def _hash(*k):
    v = sin(sum((i + 1) * 12.9898 * (float(a) + 0.37) for i, a in enumerate(k))) * 43758.5453
    return v - int(v) if v >= 0 else v - int(v) + 1


def _ring(m, r, r0, w, axis='Y', at=(0, 0, 0), rot=(0, 0, 0), mat="dark", segs=12, smooth=True):
    """Flat ring (wheel, tyre, pipe) of outer radius r, inner radius r0, width w; no loose edges."""
    ax = {'X': lambda u, v, t: (t, u, v), 'Y': lambda u, v, t: (u, t, v), 'Z': lambda u, v, t: (u, v, t)}[axis]
    v, f = [], []
    for i in range(segs):
        c, s = cos(2 * pi * i / segs), sin(2 * pi * i / segs)
        v += [ax(q * c, q * s, t) for q, t in ((r, -w / 2), (r, w / 2), (r0, w / 2), (r0, -w / 2))]
        j = (i + 1) % segs
        f += [(4 * i + k, 4 * j + k, 4 * j + (k + 1) % 4, 4 * i + (k + 1) % 4) for k in range(4)]
    m.raw(v, f, at, rot, mat, smooth)


def _tub(m, size, taper, t, depth, mat, at=(0, 0, 0)):
    """Open box: size at the rim, taper = bottom / rim, wall t, inside floor `depth` below the rim (left open)."""
    (L, W, H), (tx, ty) = size, taper

    def r(l, w, z):
        return [(sx * l / 2, sy * w / 2, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    k = 1 - (1 - tx) * depth / H, 1 - (1 - ty) * depth / H
    m.loft([r(L * tx, W * ty, 0), r(L, W, H), r(L - 2 * t, W - 2 * t, H),
            r(L * k[0] - 2 * t, W * k[1] - 2 * t, H - depth)], at=at, mat=mat)


def _wave(m, x0, x1, z0, z1, amp, mat, n=6, t=0.03, droop=0.0):
    """Cloth: a rippling sheet along X between two heights."""
    p = [(x0 + (x1 - x0) * i / n, amp * (i / n) ** 0.5 * sin(2.1 * pi * i / n)) for i in range(n + 1)]
    rings = [[(x, y - t / 2, z0 - droop * (x / x1)), (x, y + t / 2, z0 - droop * (x / x1)),
              (x, y + t / 2, z1 - droop * (x / x1)), (x, y - t / 2, z1 - droop * (x / x1))] for x, y in p]
    m.loft(rings, mat=mat)


# ----------------------------------------------------------------------------------------------
# people
# ----------------------------------------------------------------------------------------------
HIP = 0.86


def _arm(m, s, e, h):
    m.beam(s, e, 0.13, mat="hivis", up=(0, 1, 0))
    m.beam(e, h, 0.105, mat="hivis", up=(0, 1, 0))
    m.box((0.11, 0.09, 0.12), at=h, mat="skin")


def _leg(m, y=0.0, z=0.0, x=0.0):
    """Hanging from the hip at (x, y, z)."""
    m.box((0.17, 0.15, 0.76), at=(x, y, z - 0.76), origin='b', mat="roof", taper=(1.2, 1.15))
    m.box((0.3, 0.16, 0.13), at=(x + 0.05, y, z - HIP), origin='b', mat="dark", taper=(0.8, 0.9))


def _upper(m, at=(0, 0, HIP), rot=(0, 0, 0), hat="body"):
    """Hips, vest, head and hard hat; z = 0 at the hip joints."""
    u = MeshBuf()
    u.box((0.24, 0.35, 0.16), at=(0, 0, -0.04), origin='b', mat="roof")
    u.box((0.25, 0.38, 0.5), at=(0, 0, 0.08), origin='b', mat="hivis", taper=(1.0, 1.16))
    u.box((0.28, 0.43, 0.07), at=(0, 0, 0.2), origin='b', mat="white")
    for y in (-0.13, 0.13):
        u.box((0.27, 0.06, 0.32), at=(0, y, 0.265), origin='b', mat="white")
    u.box((0.12, 0.13, 0.08), at=(0, 0, 0.57), origin='b', mat="skin")
    u.box((0.2, 0.19, 0.18), at=(0.02, 0, 0.63), origin='b', mat="skin")
    u.lathe([(0.155, 0), (0.145, 0.08), (0.08, 0.15), (0, 0.16)], axis='Z', at=(0.01, 0, 0.78), segs=8, mat=hat)
    u.box((0.14, 0.22, 0.03), at=(0.17, 0, 0.78), origin='b', mat=hat)
    m.merge(u, at=at, rot=rot)


def _stand(m, step=0.0, hat="body"):
    _upper(m, hat=hat)
    for s in (1, -1):
        _leg(m, 0.1 * s, HIP, 0.12 * step * s)


SHO = (0, 0.27, 1.38)      # left shoulder


def _side(s, *p):
    return [(x, s * y, z) for x, y, z in p]


@part("Yard.Person.Walk")
def person_walk(b):
    """Worker 1.8 m tall in hi-vis vest and hard hat, made to walk.  Extent x +-0.2, y +-0.33.
    Joints (pitch, + = swings forward): leg_l, leg_r at the hips, arm_l, arm_r at the shoulders."""
    m = b.buf()
    _upper(m)
    b.commit("body", m)
    leg, arm = b.buf(), b.buf()
    _leg(leg)
    _arm(arm, (0, 0, 0.05), (0, 0, -0.27), (0.07, 0, -0.53))
    for n, s in (("l", 1), ("r", -1)):
        b.commit("leg_" + n, leg, parent=b.joint("leg_" + n, "pitch", at=(0, 0.1 * s, HIP), min=-45, max=45, rate=120))
        b.commit("arm_" + n, arm, parent=b.joint("arm_" + n, "pitch", at=(0, 0.28 * s, 1.36), min=-60, max=170, rate=150))


@part("Yard.Person.Stand", show=[{}, dict(pose="clipboard"), dict(pose="radio"), dict(pose="point"), dict(pose="shovel")])
def person_stand(b, pose="hips"):
    """Standing worker.  pose 'hips' (hands on hips) | 'clipboard' | 'radio' | 'point' | 'shovel'.
    Extent about x -0.25..0.7, y +-0.5, z 0..1.8."""
    m = b.buf()
    _stand(m, step=0 if pose in ("hips", "clipboard") else 1)
    l, r = [_side(s, SHO, (-0.05, 0.47, 1.16), (0.06, 0.25, 0.98)) for s in (1, -1)]
    if pose == "clipboard":
        l = [SHO, (0.05, 0.3, 1.1), (0.33, 0.14, 1.14)]
        r = _side(-1, SHO, (0.0, 0.33, 1.1), (0.3, 0.1, 1.24))
        m.box((0.05, 0.3, 0.38), at=(0.36, 0.05, 1.22), rot=(0, -60, 0), mat="timber")
        m.box((0.03, 0.24, 0.3), at=(0.34, 0.05, 1.25), rot=(0, -60, 0), mat="white")
    elif pose == "radio":
        r = _side(-1, SHO, (0.16, 0.36, 1.16), (0.2, 0.17, 1.46))
        m.box((0.07, 0.08, 0.2), at=(0.24, -0.15, 1.52), mat="dark")
        m.box((0.03, 0.03, 0.2), at=(0.24, -0.16, 1.7), mat="dark")
    elif pose == "point":
        r = _side(-1, SHO, (0.3, 0.3, 1.42), (0.62, 0.3, 1.5))
    elif pose == "shovel":
        l = [SHO, (0.16, 0.38, 1.14), (0.36, 0.2, 1.08)]
        r = _side(-1, SHO, (0.1, 0.36, 1.12), (0.33, 0.0, 1.27))
        m.beam((0.42, 0.33, 0.3), (0.34, -0.02, 1.36), 0.05, mat="timber")
        m.box((0.05, 0.26, 0.36), at=(0.43, 0.38, 0.0), rot=(18, 0, 0), origin='b', mat="metal")
    _arm(m, *l)
    _arm(m, *r)
    b.commit("figure", m)


@part("Yard.Person.Wave")
def person_wave(b):
    """Worker waving.  Joint: arm (roll at the right shoulder; the raised arm swings sideways, 0 = as modelled,
    + = outwards, away from the head; -25 .. 20)."""
    m = b.buf()
    _stand(m)
    _arm(m, *_side(1, SHO, (-0.03, 0.34, 1.1), (0.05, 0.3, 0.84)))
    b.commit("figure", m)
    a = b.buf()
    _arm(a, (0, 0.04, -0.02), (0.02, -0.17, 0.22), (0.05, -0.16, 0.52))
    b.commit("arm", a, parent=b.joint("arm", "roll", at=(0, -0.27, 1.38), min=-25, max=20, rate=120))


@part("Yard.Person.Sit")
def person_sit(b):
    """Worker having a break on a timber crate, mug in hand.  Extent x -0.35..0.6, y +-0.4, z 0..1.47."""
    m = b.buf()
    _crate(m, (0.62, 0.8, 0.46), at=(-0.05, 0, 0), t=0.05)
    _upper(m, at=(0, 0, 0.54))
    for s in (1, -1):
        m.beam((0, 0.11 * s, 0.56), (0.42, 0.12 * s, 0.54), 0.17, mat="roof")
        m.beam((0.4, 0.12 * s, 0.6), (0.44, 0.12 * s, 0.1), 0.15, mat="roof")
        m.box((0.3, 0.16, 0.13), at=(0.5, 0.12 * s, 0), origin='b', mat="dark", taper=(0.8, 0.9))
    _arm(m, (0, 0.27, 1.06), (0.06, 0.34, 0.8), (0.33, 0.16, 0.7))
    _arm(m, (0, -0.27, 1.06), (0.12, -0.36, 0.82), (0.34, -0.14, 0.98))
    m.cyl(0.055, 0.13, axis='Z', at=(0.42, -0.12, 1.02), segs=6, mat="white")
    b.commit("figure", m)


@part("Yard.Person.Surveyor")
def person_surveyor(b):
    """Surveyor looking through a total station on a tripod.  Extent x -0.5..1.0, y +-0.45, z 0..1.8."""
    m = b.buf()
    f = b.buf()
    _stand(f, step=0.6)
    _arm(f, SHO, (0.16, 0.36, 1.16), (0.42, 0.14, 1.34))
    _arm(f, *_side(-1, SHO, (0.1, 0.38, 1.14), (0.4, 0.14, 1.3)))
    m.merge(f, at=(-0.3, 0, 0))
    for a in (60, 180, 300):
        m.beam((0.42 + 0.08 * cos(radians(a)), 0.08 * sin(radians(a)), 1.28),
               (0.42 + 0.5 * cos(radians(a)), 0.5 * sin(radians(a)), 0), 0.055, mat="accent")
    m.cyl(0.14, 0.06, axis='Z', at=(0.42, 0, 1.3), segs=8, mat="metal")
    m.box((0.2, 0.24, 0.32), at=(0.42, 0, 1.33), origin='b', mat="accent")
    m.cyl(0.07, 0.34, axis='X', at=(0.42, 0, 1.52), segs=6, mat="dark")
    b.commit("figure", m)


@part("Yard.Person.Flagger")
def person_flagger(b):
    """Traffic controller holding a red-and-white disc on a pole.  Extent x -0.25..0.5, y -0.75..0.4, z 0..2.3."""
    m = b.buf()
    _stand(m)
    _arm(m, *_side(1, SHO, (-0.05, 0.47, 1.16), (0.06, 0.25, 0.98)))
    _arm(m, *_side(-1, SHO, (0.1, 0.42, 1.12), (0.32, 0.44, 1.2)))
    m.beam((0.36, -0.44, 0.0), (0.36, -0.44, 2.0), 0.045, mat="white")
    m.cyl(0.32, 0.04, axis='X', at=(0.36, -0.44, 2.05), segs=8, mat="red")
    m.box((0.08, 0.44, 0.13), at=(0.36, -0.44, 2.05), mat="white")
    b.commit("figure", m)


@part("Yard.Person.Barrow")
def person_barrow(b):
    """Worker walking behind a loaded wheelbarrow.  Extent x -0.5..1.5, y +-0.35.
    Joints: leg_l, leg_r (pitch, + = swings forward)."""
    m = b.buf()
    x = -0.3
    _upper(m, at=(x, 0, HIP))
    leg = b.buf()
    _leg(leg)
    for n, s in (("l", 1), ("r", -1)):
        _arm(m, (x, 0.27 * s, 1.38), (x + 0.02, 0.33 * s, 1.06), (x + 0.3, 0.3 * s, 0.82))
        m.beam((x + 0.2, 0.3 * s, 0.8), (1.2, 0.09 * s, 0.24), 0.05, mat="metal")
        m.beam((0.45, 0.22 * s, 0.56), (0.42, 0.24 * s, 0.12), 0.05, mat="metal")
        b.commit("leg_" + n, leg, parent=b.joint("leg_" + n, "pitch", at=(x, 0.1 * s, HIP), min=-45, max=45, rate=120))
    _tub(m, (0.95, 0.66, 0.34), (0.6, 0.65), 0.04, 0.1, "body", at=(0.72, 0, 0.48))
    m.box((0.84, 0.56, 0.24), at=(0.72, 0, 0.7), origin='b', mat="terrain", taper=(0.3, 0.3))
    m.cyl(0.2, 0.09, at=(1.2, 0, 0.2), segs=10, mat="dark")
    m.cyl(0.1, 0.12, at=(1.2, 0, 0.2), segs=6, mat="white")
    b.commit("figure", m)


@part("Yard.Dog", show=[{}, dict(coat="dark")])
def dog(b, coat="timber"):
    """The yard dog, sitting.  coat 'timber' (golden) | 'dark' | 'white'.  Extent x +-0.4, y +-0.17, z 0..0.86."""
    m = b.buf()
    chest = "white" if coat != "white" else "timber"
    m.loft([[(-0.34, -0.15, 0.02), (-0.34, 0.15, 0.02), (-0.27, 0.12, 0.3), (-0.27, -0.12, 0.3)],
            [(-0.02, -0.16, 0.02), (-0.02, 0.16, 0.02), (-0.08, 0.13, 0.46), (-0.08, -0.13, 0.46)],
            [(0.14, -0.1, 0.24), (0.14, 0.1, 0.24), (0.08, 0.09, 0.62), (0.08, -0.09, 0.62)]], mat=coat)
    m.box((0.05, 0.16, 0.26), at=(0.13, 0, 0.42), rot=(0, -8, 0), mat=chest)
    for s in (1, -1):
        m.box((0.08, 0.08, 0.36), at=(0.1, 0.08 * s, 0), origin='b', mat=coat, taper=(1.3, 1.2))
        m.box((0.14, 0.08, 0.06), at=(0.14, 0.08 * s, 0), origin='b', mat=chest)
        m.box((0.24, 0.09, 0.2), at=(-0.12, 0.14 * s, 0.02), origin='b', mat=coat, taper=(0.7, 0.8))
        m.box((0.05, 0.05, 0.17), at=(0.08, 0.13 * s, 0.72), rot=(-14 * s, 0, 0), mat="bark" if coat == "timber" else coat)
    m.beam((0.04, 0, 0.5), (0.09, 0, 0.66), 0.17, mat=coat)
    m.box((0.2, 0.21, 0.07), at=(0.07, 0, 0.59), rot=(0, 15, 0), mat="red")
    m.box((0.23, 0.22, 0.2), at=(0.12, 0, 0.64), origin='b', mat=coat, taper=(0.85, 0.85))
    m.box((0.16, 0.12, 0.1), at=(0.28, 0, 0.66), origin='b', mat=coat, taper=(0.85, 0.8))
    m.box((0.04, 0.07, 0.05), at=(0.36, 0, 0.72), origin='b', mat="dark")
    for s in (1, -1):
        m.box((0.03, 0.04, 0.04), at=(0.235, 0.06 * s, 0.77), origin='b', mat="dark" if coat != "dark" else "white")
    m.beam((-0.3, 0, 0.06), (-0.48, 0.14, 0.08), 0.08, mat=coat)
    b.commit("dog", m)


# ----------------------------------------------------------------------------------------------
# traffic: cones, barriers, signs
# ----------------------------------------------------------------------------------------------
@part("Yard.Cone")
def cone(b):
    """Traffic cone, 0.9 m, slightly larger than life so that it reads.  Extent +-0.26."""
    m = b.buf()
    m.box((0.52, 0.52, 0.06), origin='b', mat="hivis")
    m.lathe([(0.2, 0.06), (0.145, 0.34)], axis='Z', segs=8, mat="hivis")
    m.lathe([(0.15, 0.34), (0.105, 0.6)], axis='Z', segs=8, mat="white")
    m.lathe([(0.1, 0.6), (0.05, 0.9)], axis='Z', segs=8, mat="hivis")
    b.commit("cone", m)


_JERSEY = [(-0.30, 0.0), (0.30, 0.0), (0.30, 0.10), (0.16, 0.36), (0.10, 0.85), (-0.10, 0.85), (-0.16, 0.36), (-0.30, 0.10)]


@part("Yard.Barrier.Concrete")
def barrier_concrete(b, units=2):
    """Concrete safety barrier, 3 m units end to end along Y, with a painted band.  Extent x +-0.3, y +-1.5 units."""
    m = b.buf()
    for i in range(int(units)):
        y = (i - (units - 1) / 2) * 3.0
        m.extrude(_JERSEY, 2.94, at=(0, y, 0), mat="concrete")
        for k in range(3):
            m.box((0.32, 0.49, 0.2), at=(0, y + (k - 1) * 0.98, 0.58), origin='b', mat="accent", taper=(0.8, 1))
    b.commit("barrier", m)


@part("Yard.Barrier.Plastic")
def barrier_plastic(b, units=4):
    """Water-filled plastic barriers, alternately red and white, 1.5 m each along Y.  Extent x +-0.28."""
    m = b.buf()
    for i in range(int(units)):
        y, mat = (i - (units - 1) / 2) * 1.5, ("red", "white")[i % 2]
        for s in (-1, 1):
            m.box((0.5, 0.42, 0.16), at=(0, y + 0.5 * s, 0), origin='b', mat=mat)
        m.box((0.42, 1.42, 0.8), at=(0, y, 0.16), origin='b', mat=mat, taper=(0.4, 1))
        m.box((0.34, 0.7, 0.18), at=(0, y, 0.48), origin='b', mat=("white", "red")[i % 2], taper=(0.85, 1))
    b.commit("barrier", m)


@part("Yard.Bollard")
def bollard(b, n=3):
    """Row of n steel bollards along Y, 1.5 m apart, yellow with dark bands.  1.1 m high."""
    m = b.buf()
    for i in range(int(n)):
        y = (i - (n - 1) / 2) * 1.5
        m.lathe([(0.12, -0.3), (0.12, 1.0), (0.07, 1.1), (0, 1.1)], axis='Z', at=(0, y, 0), segs=8, mat="accent")
        for z in (0.45, 0.8):
            m.cyl(0.135, 0.14, axis='Z', at=(0, y, z), segs=8, mat="dark")
    b.commit("bollards", m)


def _poly(n, r, a0=90.0):
    return [(r * cos(radians(a0 + 360 * i / n)), r * sin(radians(a0 + 360 * i / n))) for i in range(n)]


@part("Yard.Sign", show=[dict(kind=k) for k in ("giveway", "limit", "arrow", "noentry", "hazard", "chevron", "board")])
def sign(b, kind="giveway"):
    """Road sign without text, facing +X.  kind 'giveway' | 'limit' (height) | 'arrow' | 'noentry' | 'hazard' | 'chevron'
    (one 0.09 m post, about 2.9 m high) | 'board' (3.6 x 1.8 m direction board on two posts, 3.6 m high)."""
    m = b.buf()
    zc = 2.4

    def face(poly, x, mat, z=zc, t=0.04, y=0.0, k=1.0):
        m.extrude([(y + u * k, z + v * k) for u, v in poly], t, plane='YZ', at=(x, 0, 0), mat=mat)
    arrow = [(-0.07, -0.3), (0.07, -0.3), (0.07, 0.02), (0.22, 0.02), (0, 0.32), (-0.22, 0.02), (-0.07, 0.02)]
    top = 2.8
    if kind == "giveway":
        face(_poly(3, 0.62, -90), 0.07, "red", z=2.45); face(_poly(3, 0.36, -90), 0.1, "white", z=2.45)
    elif kind == "hazard":
        face(_poly(3, 0.62), 0.07, "red", z=2.25); face(_poly(3, 0.4), 0.1, "white", z=2.25)
        m.box((0.04, 0.08, 0.26), at=(0.12, 0, 2.21), origin='b', mat="dark")
        m.box((0.04, 0.08, 0.08), at=(0.12, 0, 2.09), origin='b', mat="dark")
    elif kind == "limit":
        face(_poly(12, 0.45), 0.07, "red"); face(_poly(12, 0.35), 0.1, "white")
        for v in (1, -1):                               # height limit: two triangles, tip to tip
            face([(-0.15, 0.24 * v), (0.15, 0.24 * v), (0, 0.05 * v)], 0.125, "dark")
    elif kind == "arrow":
        face(_poly(12, 0.45), 0.07, "trim"); face([(v, -u) for u, v in arrow], 0.1, "white")
    elif kind == "noentry":
        face(_poly(12, 0.45), 0.07, "red"); m.box((0.05, 0.62, 0.17), at=(0.1, 0, zc), mat="white")
    elif kind == "chevron":
        top = 1.5
        m.box((0.05, 1.5, 0.7), at=(0.07, 0, 1.15), mat="dark")
        for i in range(3):
            y = 0.42 - 0.44 * i
            face([(y - 0.12, -0.28), (y + 0.08, -0.28), (y - 0.12, 0), (y + 0.08, 0.28), (y - 0.12, 0.28), (y - 0.32, 0)],
                 0.1, "accent", z=1.15)
    elif kind == "board":
        top = 3.4
        m.box((0.06, 3.6, 1.8), at=(0.09, 0, 2.6), mat="white")
        m.box((0.06, 3.44, 1.64), at=(0.11, 0, 2.6), mat="trim")
        m.box((0.04, 1.3, 0.16), at=(0.14, 0.75, 2.95), mat="white")
        m.box((0.04, 0.9, 0.16), at=(0.14, 0.95, 2.6), mat="white")
        m.box((0.04, 1.3, 0.16), at=(0.14, 0.75, 2.25), mat="accent")
        face(arrow, 0.14, "white", y=-0.95, z=2.6, k=2.0)
    else:
        raise ValueError(kind)
    for y in ((-1.2, 1.2) if kind == "board" else (-0.55, 0.55) if kind == "chevron" else (0,)):
        m.box((0.09, 0.09, top + 0.4), at=(0, y, -0.4), origin='b', mat="metal")
    b.commit("sign", m)


@part("Yard.Billboard")
def billboard(b):
    """Billboard with a bold geometric picture (no text), 9 x 4.5 m, facing +X, 7.3 m high, lit from below.
    Extent x -1.0..1.2, y +-4.6."""
    m = b.buf()
    for y in (-2.8, 2.8):
        m.box((0.7, 0.7, 0.65), at=(-0.35, y, -0.5), origin='b', mat="concrete")
        m.box((0.3, 0.3, 6.6), at=(-0.35, y, 0.1), origin='b', mat="metal")
    for z in (3.4, 4.95, 6.5):
        m.box((0.12, 9.0, 0.2), at=(-0.18, 0, z), mat="metal")
    m.box((0.3, 9.2, 4.7), at=(0, 0, 4.95), mat="white")
    m.box((0.1, 9.0, 4.5), at=(0.13, 0, 4.95), mat="body")

    def face(p, x, mat):
        m.extrude(p, 0.04, plane='YZ', at=(x, 0, 0), mat=mat)
    c = [(-2.2 + 1.5 * cos(2 * pi * i / 20), 5.35 + 1.5 * sin(2 * pi * i / 20)) for i in range(20)]
    face(c, 0.19, "accent")
    face([(-4.5, 2.7), (0.9, 2.7), (-1.8, 5.2), (-4.5, 3.6)], 0.215, "leaf")
    face([(-1.2, 2.7), (4.5, 2.7), (4.5, 4.6), (2.0, 6.4)], 0.24, "white")
    face([(2.0, 6.4), (4.5, 4.6), (4.5, 2.7), (2.6, 2.7)], 0.265, "red")
    m.box((0.9, 7.0, 0.08), at=(0.55, 0, 2.45), mat="metal")
    for y in (-2.4, 0, 2.4):
        m.box((0.3, 0.7, 0.2), at=(1.0, y, 2.6), rot=(0, -40, 0), mat="dark")
        m.box((0.24, 0.6, 0.04), at=(0.94, y, 2.7), rot=(0, -40, 0), mat="lens")
    b.commit("board", m)
    for i, y in enumerate((-2.2, 2.2)):
        b.light(f"up{i}", "wall", at=(1.4, y, 2.7), pitch=55, yaw=180, range=8)


# ----------------------------------------------------------------------------------------------
# poles: lights, flags, masts
# ----------------------------------------------------------------------------------------------
@part("Yard.StreetLight", show=[{}, dict(double=True)])
def street_light(b, double=False, height=8.0):
    """Street light, arm reaching 1.6 m towards +X (double: also -X)."""
    m = b.buf()
    m.cyl(0.28, 0.5, axis='Z', at=(0, 0, -0.1), segs=8, mat="concrete")
    m.tube((0, 0, 0), (0, 0, height - 0.5), 0.13, r2=0.08, mat="body", segs=8)
    for i, s in enumerate((1, -1) if double else (1,)):
        m.beam((0, 0, height - 0.55), (0.9 * s, 0, height), 0.1, mat="body")
        m.beam((0.85 * s, 0, height), (1.7 * s, 0, height + 0.08), 0.32, 0.13, mat="body")
        m.box((0.6, 0.24, 0.05), at=(1.35 * s, 0, height - 0.05), mat="lens")
        b.light(f"lamp{i}", "mast", at=(1.35 * s, 0, height - 0.15), pitch=-90, cd=8000, range=17, angle=65)
    b.commit("pole", m)


@part("Yard.FloodMast")
def flood_mast(b, height=12.0):
    """Floodlight mast, four lamps aimed at the ground on the +X side.  Extent y +-1.3."""
    m = b.buf()
    m.box((0.9, 0.9, 0.7), at=(0, 0, -0.5), origin='b', mat="concrete")
    m.tube((0, 0, 0.1), (0, 0, height), 0.2, r2=0.11, mat="body", segs=8)
    m.box((0.35, 0.3, 0.8), at=(0.3, 0, 0.9), origin='b', mat="trim")
    m.box((0.14, 2.6, 0.14), at=(0, 0, height), mat="metal")
    m.box((0.14, 1.6, 0.14), at=(0, 0, height - 0.75), mat="metal")
    for y, z in ((-0.95, height), (0, height + 0.12), (0.95, height), (-0.5, height - 0.8), (0.5, height - 0.8)):
        m.box((0.25, 0.62, 0.5), at=(0.2, y, z), rot=(0, 40, 0), mat="body")
        m.box((0.05, 0.52, 0.4), at=(0.2 + 0.14 * cos(radians(40)), y, z - 0.14 * sin(radians(40))), rot=(0, 40, 0), mat="lens")
    b.commit("mast", m)
    b.light("flood", "flood", at=(0.5, 0, height - 0.3), pitch=-52, cd=16000)


@part("Yard.Flag", show=[{}, dict(height=6.0)])
def flag(b, height=10.0):
    """Flagpole with a waving house flag (white diamond on the paint colour), 2.7 x 1.6 m on a 10 m pole.  Joint: fan (yaw about the pole: the wind)."""
    k = height / 10
    m = b.buf()
    m.box((0.9, 0.9, 0.65), at=(0, 0, -0.5), origin='b', mat="concrete")
    m.tube((0, 0, 0.1), (0, 0, height), 0.09, r2=0.05, mat="white", segs=6)
    m.lathe([(0, -0.12), (0.12, 0), (0, 0.12)], axis='Z', at=(0, 0, height + 0.08), segs=6, mat="accent")
    b.commit("pole", m)
    j = b.joint("fan", "yaw", at=(0, 0, height - 1.8 * k), rate=30)
    c = b.buf()
    n, L, H, dr = 8, 2.7 * k, 1.6 * k, 0.2 * k
    _wave(c, 0.08, L, 0, H, 0.24 * k, "body", n=n, droop=dr)
    rings = []                                          # white diamond, on both faces, riding the same waves
    for i in range(2, 7):
        q, h = i / n, 0.02 + 0.52 * k * (1 - abs(i - 4) / 2)
        x, y, z = 0.08 + (L - 0.08) * q, 0.24 * k * q ** 0.5 * sin(2.1 * pi * q), H / 2
        z -= dr * x / L
        rings.append([(x, y - 0.03, z - h), (x, y + 0.03, z - h), (x, y + 0.03, z + h), (x, y - 0.03, z + h)])
    c.loft(rings, mat="white")
    b.commit("cloth", c, parent=j)
    b.rig(b.empty("flag", parent=j), name="flag")


@part("Yard.WindSock")
def wind_sock(b, height=6.0):
    """Windsock on a pole.  Joint: fan (yaw: the wind; the sock points along +X at 0)."""
    m = b.buf()
    m.box((0.7, 0.7, 0.65), at=(0, 0, -0.5), origin='b', mat="concrete")
    m.tube((0, 0, 0.1), (0, 0, height + 0.3), 0.08, r2=0.06, mat="white", segs=6)
    b.commit("pole", m)
    j = b.joint("fan", "yaw", at=(0, 0, height), rate=30)
    c = b.buf()
    for i in range(5):
        x0, x1 = 0.1 + 0.55 * i, 0.1 + 0.55 * (i + 1)
        r = [0.4 - 0.04 * i, 0.4 - 0.04 * (i + 1)]
        c.tube((x0, 0, -0.06 * i), (x1, 0, -0.06 * (i + 1)), r[0], r2=r[1], mat=("hivis", "white")[i % 2], segs=8)
    b.commit("sock", c, parent=j)


@part("Yard.PhoneMast")
def phone_mast(b, height=24.0):
    """Mobile phone mast: three-legged lattice tower with panel antennas and dishes, equipment cabinets.
    Extent x +-2.2, y +-1.6."""
    m = b.buf()
    _pad(m, 4.4, 3.2, at=(0.7, 0))
    m.truss((0, 0, 0.1), (0, 0, height), 1.9, 1.7, 0.7, 0.6, section='tri', bays=9, chord=0.14, brace=0.08, mat="body")
    m.tube((0, 0, height - 0.6), (0, 0, height + 2.2), 0.07, mat="metal", segs=6)
    m.box((0.2, 0.2, 0.25), at=(0, 0, height + 2.2), origin='b', mat="beacon")
    for a in (0, 120, 240):
        c, s = cos(radians(a)), sin(radians(a))
        for d in (-0.4, 0.4):
            m.box((0.18, 0.36, 2.0), at=(1.0 * c - d * s, 1.0 * s + d * c, height - 1.3), rot=(0, 0, a), mat="white")
        for z in (height - 0.7, height - 1.9):
            m.beam((0, 0, z), (0.95 * c, 0.95 * s, z), 0.08, mat="metal")
            m.beam((0.92 * c + 0.6 * s, 0.92 * s - 0.6 * c, z), (0.92 * c - 0.6 * s, 0.92 * s + 0.6 * c, z), 0.08, mat="metal")
    for z, a in ((height - 4.5, 30), (height - 6.5, 200)):
        c, s = cos(radians(a)), sin(radians(a))
        m.cyl(0.55, 0.35, axis='X', at=(0.75 * c, 0.75 * s, z), rot=(0, 0, a), segs=10, mat="white")
    m.box((0.9, 1.9, 1.8), at=(2.2, 0, 0.15), origin='b', mat="white")
    m.box((1.0, 2.0, 0.08), at=(2.2, 0, 1.95), origin='b', mat="trim")
    for y in (-0.45, 0.45):
        m.box((0.04, 0.8, 1.5), at=(2.66, y, 0.3), origin='b', mat="trim")
    b.commit("mast", m, at=(-0.7, 0, 0))


@part("Yard.CCTV")
def cctv(b, height=5.5):
    """Camera pole: two bullet cameras and a dome.  Extent x -0.5..0.8, y +-0.6."""
    m = b.buf()
    m.box((0.5, 0.5, 0.6), at=(0, 0, -0.5), origin='b', mat="concrete")
    m.box((0.16, 0.16, height), at=(0, 0, 0.05), origin='b', mat="white")
    m.box((0.3, 0.3, 0.7), at=(0.12, 0, 1.0), origin='b', mat="trim")
    m.box((0.12, 1.1, 0.12), at=(0, 0, height), mat="white")
    for y, a in ((0.5, 20), (-0.5, -30)):
        c, s = cos(radians(a)), sin(radians(a))
        m.box((0.6, 0.22, 0.22), at=(0.18 * c, y + 0.18 * s, height + 0.18), rot=(0, 14, a), mat="white")
        m.box((0.06, 0.15, 0.15), at=(0.49 * c, y + 0.49 * s, height + 0.1), rot=(0, 14, a), mat="dark")
    m.lathe([(0.2, 0.1), (0.2, 0), (0.13, -0.13), (0, -0.18)], axis='Z', at=(0.4, 0, height - 0.45), segs=8, mat="dark")
    m.beam((0, 0, height - 0.32), (0.5, 0, height - 0.32), 0.1, mat="white")
    b.commit("pole", m)


@part("Yard.Dish")
def dish(b, d=4.0):
    """Satellite dish on a pedestal, looking up along +X.  Extent x -1.6..1.9, y +-d/2, z 0..4.7."""
    m = b.buf()
    _pad(m, 2.6, 2.6)
    m.cyl(0.35, 1.7, axis='Z', at=(0, 0, 1.0), segs=8, r2=0.25, mat="body")
    m.box((0.8, 0.9, 0.7), at=(-0.05, 0, 1.75), origin='b', mat="body")
    q = b.buf()
    R, h = d / 2, d * 0.17
    front = [(R * t, h * t * t) for t in (0, 0.45, 0.8, 1.0)]
    q.lathe(front + [(R, h - 0.08), (R * 0.75, h * 0.5 - 0.12), (R * 0.3, -0.18), (0, -0.18)], axis='X', segs=16, mat="white")
    q.box((0.5, 0.5, 0.5), at=(-0.3, 0, 0), mat="metal")
    f = d * 0.42
    for a in (90, 210, 330):
        q.beam((h * 0.8, R * 0.88 * cos(radians(a)), R * 0.88 * sin(radians(a))), (f, 0, 0), 0.07, mat="metal")
    q.cyl(0.17, 0.4, axis='X', at=(f, 0, 0), segs=8, mat="trim")
    m.merge(q, at=(0.45, 0, 2.55), rot=(0, -38, 0))
    b.commit("dish", m)


# ----------------------------------------------------------------------------------------------
# site furniture
# ----------------------------------------------------------------------------------------------
@part("Yard.Toilet")
def toilet(b):
    """Portable site toilet, door on +X.  1.2 x 1.2 x 2.45 m."""
    m = b.buf()
    m.box((1.24, 1.24, 0.45), at=(0, 0, -0.3), origin='b', mat="dark")
    m.box((1.12, 1.12, 2.05), at=(0, 0, 0.15), origin='b', mat="body")
    for s in (-1, 1):
        for t in (-1, 1):
            m.box((0.12, 0.12, 2.05), at=(0.54 * s, 0.54 * t, 0.15), origin='b', mat="trim")
    m.box((1.26, 1.26, 0.22), at=(0, 0, 2.2), origin='b', mat="white", taper=(0.75, 0.75))
    m.box((0.05, 0.78, 1.8), at=(0.57, 0, 0.2), origin='b', mat="white")
    m.box((0.05, 0.1, 0.1), at=(0.6, -0.26, 1.1), mat="red")
    m.box((0.04, 0.5, 0.1), at=(0.59, 0, 1.8), mat="dark")
    m.cyl(0.05, 0.7, axis='Z', at=(-0.45, 0.45, 2.3), segs=6, mat="white")
    b.commit("cabin", m)


@part("Yard.Skip", show=[{}, dict(load="timber")])
def skip(b, load="cargo"):
    """Builder's skip, 3.7 x 1.8 x 1.3 m, with a load ('cargo' rubble | 'timber' offcuts)."""
    m = b.buf()
    _tub(m, (3.6, 1.75, 1.25), (0.58, 0.88), 0.06, 0.4, "body", at=(0, 0, 0.08))
    for s in (-1, 1):
        m.box((3.7, 0.1, 0.12), at=(0, 0.88 * s, 1.27), mat="body")
        m.box((0.1, 1.8, 0.12), at=(1.8 * s, 0, 1.27), mat="body")
        m.box((1.8, 0.12, 0.08), at=(0, 0.6 * s, 0), origin='b', mat="dark")
        for x in (-0.55, 0.55):
            m.box((0.12, 0.1, 1.15), at=(x, 0.83 * s, 0.1), rot=(-4 * s, 0, 0), origin='b', mat="body")
            m.cyl(0.09, 0.2, at=(x * 1.9, 0.95 * s, 0.95), segs=6, mat="metal")
    m.box((3.06, 1.52, 0.42), at=(0, 0, 0.9), origin='b', mat="concrete" if load == "cargo" else "timber", taper=(0.35, 0.3))
    for i in range(22 if load == "cargo" else 14):
        x, y, a = 2.6 * (_hash(i, 1) - 0.5), 1.2 * (_hash(i, 2) - 0.5), 180 * _hash(i, 3)
        z = 0.92 + 0.42 * min(1, 1.55 * (1 - max(abs(x) / 1.53, abs(y) / 0.76)))
        if load == "cargo":
            q = 0.7 + 0.6 * _hash(i, 5)
            m.box((0.42 * q, 0.32 * q, 0.24 * q), at=(x, y, z), rot=(20, 15, a), mat=("brick", "concrete", "white", "brick", "rock")[i % 5])
        else:
            m.box((1.5, 0.18, 0.07), at=(x * 0.55, y * 0.8, 1.2 + 0.025 * i), rot=(0, 14 * (_hash(i, 4) - 0.5), a / 3 - 30),
                  mat=("timber", "timber", "white", "timber", "trim")[i % 5])
    if load != "cargo":
        for x, y in ((-0.5, 0.25), (-0.15, 0.0), (0.2, 0.3)):   # long ones leaning out over the end
            m.beam((x, y, 0.95), (x + 1.7, y * 1.2, 1.75), 0.18, 0.07, mat="timber")
    b.commit("skip", m)


def _pallet(m, at=(0, 0, 0), L=1.2, W=1.0, mat="timber", slats=False):
    """slats: separate deck boards, for pallets seen from above."""
    x, y, z = at
    for s in (-1, 0, 1):
        m.box((L, 0.1, 0.1), at=(x, y + s * (W / 2 - 0.05), z), origin='b', mat=mat)
    n = 5 if slats else 1
    for i in range(n):
        m.box((L / n - (0.07 if slats else 0), W, 0.045), at=(x + (i - (n - 1) / 2) * L / n, y, z + 0.1), origin='b', mat=mat)


@part("Yard.Pallets")
def pallets(b):
    """Two stacks of empty pallets, one of them leaning a spare.  Extent x +-1.4, y +-0.7, z 0..1.6."""
    m = b.buf()
    for x, n in ((-0.72, 10), (0.72, 6)):
        for i in range(n):
            j, k = 0.08 * (_hash(i, x) - 0.5), 0.08 * (_hash(i, x, 5) - 0.5)
            _pallet(m, (x + j, k, i * 0.155), mat="trim" if i in (3, 7) and x < 0 else "timber", slats=i == n - 1)
    q = MeshBuf()
    _pallet(q, slats=True)
    m.merge(q, at=(1.42, 0, 0.55), rot=(0, 72, 0))
    b.commit("pallets", m)


def _drum(m, x, y, z, mat, band="white"):
    m.lathe([(0.29, 0), (0.29, 0.88), (0.25, 0.86), (0, 0.86)], axis='Z', at=(x, y, z), segs=10, mat=mat)
    m.cyl(0.302, 0.1, axis='Z', at=(x, y, z + 0.45), segs=10, mat=band)


@part("Yard.Drums")
def drums(b):
    """Oil drums on two pallets and one on its own.  Extent x +-1.4, y +-1.1, z 0..1.1."""
    m = b.buf()
    for x0, mats in ((-0.7, ("body", "body", "trim", "body")), (0.65, ("red", "trim", "trim", None))):
        _pallet(m, (x0, 0.2, 0), 1.24, 1.24)
        for i, mat in enumerate(mats):
            if mat:
                _drum(m, x0 + (0.305 if i % 2 else -0.305), 0.2 + (0.305 if i > 1 else -0.305), 0.145, mat)
    _drum(m, 1.0, -0.85, 0, "accent", "dark")
    b.commit("drums", m)


@part("Yard.GasBottles")
def gas_bottles(b):
    """Rack of tall gas cylinders in a caged stand, open to +X.  Extent x +-0.55, y +-1.35, z 0..2.2."""
    m = b.buf()
    m.box((1.1, 2.7, 0.12), at=(0, 0, 0.0), origin='b', mat="metal")
    for s in (-1, 1):
        for x in (-0.5, 0.5):
            m.box((0.08, 0.08, 2.0), at=(x, 1.3 * s, 0.1), origin='b', mat="accent")
        m.box((1.0, 0.05, 0.08), at=(0, 1.3 * s, 1.0), mat="accent")
    for x, z in ((-0.5, 1.0), (0.5, 0.75), (-0.5, 1.6)):
        m.box((0.06, 2.6, 0.08), at=(x, 0, z), mat="accent")
    m.box((1.25, 2.8, 0.07), at=(0, 0, 2.13), rot=(0, 5, 0), mat="roof")
    col = ("red", "red", "trim", "trim", "trim", "white", "white", "accent")
    for i in range(8):
        for x in (0.22, -0.18):
            m.lathe([(0.13, 0.12), (0.13, 1.3), (0.05, 1.45), (0.05, 1.58), (0, 1.58)], axis='Z', at=(x, -1.08 + 0.308 * i, 0), segs=6, mat=col[i])
    b.commit("rack", m)


@part("Yard.IBC", show=[{}, dict(n=1)])
def ibc(b, n=4):
    """Intermediate bulk containers: white 1000 l tanks in metal cages on pallets.  n = 1 | 4 (3 + 1 on top)."""
    m = b.buf()
    spots = [(0, 0, 0)] if n == 1 else [(0, -1.25, 0), (0, 0, 0), (0, 1.25, 0), (0, -0.6, 1.18)]
    for i, (x, y, z) in enumerate(spots):
        _pallet(m, (x, y, z), 1.2, 1.0, mat=("trim", "timber")[i % 2])
        m.box((1.08, 0.9, 0.98), at=(x, y, z + 0.145), origin='b', mat="white")
        m.cyl(0.13, 0.08, axis='Z', at=(x, y, z + 1.13), segs=6, mat="red")
        for k in (0.2, 0.5, 0.8, 1.05):
            m.box((1.17, 0.99, 0.045), at=(x, y, z + k), mat="metal")
        for s in (-1, 1):
            for t in (-0.36, 0, 0.36):
                m.box((0.045, 0.045, 0.9), at=(x + 0.575 * s, y + t, z + 0.16), origin='b', mat="metal")
                m.box((0.045, 0.045, 0.9), at=(x + t * 1.3, y + 0.485 * s, z + 0.16), origin='b', mat="metal")
        m.box((0.05, 0.36, 0.25), at=(x + 0.6, y + 0.1, z + 0.62), mat="body")
    b.commit("tanks", m)


def _reel(m, x, y, r, w, cable, rot=(0, 0, 0)):
    q = MeshBuf()
    for s in (-1, 1):
        q.cyl(r, 0.08, at=(0, s * w / 2, r), segs=14, mat="timber")
        q.cyl(r * 0.22, 0.05, at=(0, s * (w / 2 + 0.05), r), segs=6, mat="metal")
    q.cyl(r * 0.76, w - 0.08, at=(0, 0, r), segs=14, mat=cable)
    m.merge(q, at=(x, y, 0), rot=rot)


@part("Yard.CableDrums")
def cable_drums(b):
    """Three cable drums (2.4, 1.8 and 1.4 m) with coloured cable.  Extent x +-2.1, y +-1.2."""
    m = b.buf()
    _reel(m, -0.85, 0.1, 1.2, 1.2, "body")
    _reel(m, 1.25, 0.4, 0.9, 0.9, "red", rot=(0, 0, 8))
    _reel(m, 1.35, -0.85, 0.7, 0.75, "trim", rot=(0, 0, -20))
    for x, s in ((-1.88, 1), (0.18, -1)):
        m.box((0.4, 0.9, 0.18), at=(x + 0.35 * s, 0.1, 0), origin='b', mat="timber", taper=(0.4, 1))
    b.commit("drums", m)


@part("Yard.Tyres")
def tyres(b, d=3.6, w=1.1):
    """Haul truck tyres: a stack of three, a stack of two and one leaning.  Extent x +-3.8, y +-2.6, z 0..3.4."""
    q = b.buf()
    _ring(q, d / 2 - 0.14, d * 0.27, w, axis='Z', segs=14)
    _ring(q, d / 2, d * 0.44, w * 0.72, axis='Z', segs=14, smooth=False)
    for s in (-1, 1):
        for i in range(14):
            a = 360 / 14 * (i + (0.5 if s > 0 else 0))
            q.box((0.16, 0.44, w * 0.3), at=((d / 2 + 0.02) * cos(radians(a)), (d / 2 + 0.02) * sin(radians(a)), s * w * 0.2),
                  rot=(0, 0, a), mat="dark")
    _ring(q, d * 0.33, d * 0.29, w + 0.05, axis='Z', segs=14, mat="white")
    m = b.buf()
    for x, y, n in ((-1.95, 0.4, 3), (1.85, 0.7, 2)):
        for i in range(n):
            m.merge(q, at=(x + 0.12 * (_hash(i, n) - 0.5), y, w * (i + 0.5) + 0.02 * i), rot=(0, 0, 7 * i))
    m.merge(q, at=(-0.1, -2.05, 1.9), rot=(72, 0, 0))
    b.commit("tyres", m)


@part("Yard.ToolShed")
def tool_shed(b):
    """Timber tool shed with a pitched roof, double doors on +X, tools leaning outside.  3.2 x 2.6 x 2.9 m."""
    m = b.buf()
    _pad(m, 3.2, 3.0)
    m.extrude([(-1.2, 0.15), (1.2, 0.15), (1.2, 2.1), (0, 2.75), (-1.2, 2.1)], 2.6, plane='YZ', mat="body")
    for s in (-1, 1):
        m.beam((-1.5, 0.72 * s, 2.44), (1.5, 0.72 * s, 2.44), 1.64, 0.09, mat="roof", up=(0, 0.48 * s, 0.88))
        m.box((0.05, 0.62, 1.75), at=(1.32, 0.33 * s, 0.2), origin='b', mat="white")
        m.beam((1.36, 0.08 * s, 0.3), (1.36, 0.6 * s, 1.85), 0.08, 0.03, mat="trim", up=(1, 0, 0))
        m.box((0.7, 0.05, 0.6), at=(0.1, 1.22 * s, 1.35), mat="glass")
        m.box((0.05, 0.06, 0.2), at=(1.36, 0.1 * s, 1.0), mat="dark")
    m.beam((1.55, 1.0, 0.15), (1.36, 1.05, 1.7), 0.05, mat="timber")
    m.box((0.05, 0.26, 0.34), at=(1.55, 1.0, 0.15), origin='b', mat="metal")
    m.beam((1.6, -0.9, 0.15), (1.36, -1.05, 1.7), 0.05, mat="timber")
    m.box((0.08, 0.5, 0.07), at=(1.6, -0.9, 0.18), mat="red")
    b.commit("shed", m)
    b.light("door", "wall", at=(1.45, 0, 2.3), pitch=-60, range=8)


@part("Yard.Generator")
def generator(b):
    """Skid-mounted silenced generator, 3.2 x 1.3 x 2 m.  Rig point: smoke (exhaust)."""
    m = b.buf()
    for s in (-1, 1):
        m.box((3.2, 0.16, 0.22), at=(0, 0.5 * s, 0), origin='b', mat="dark")
        m.box((0.7, 0.04, 0.8), at=(0.95, 0.63 * s, 0.75), origin='b', mat="dark")
        for i in range(4):
            m.box((0.7, 0.07, 0.05), at=(0.95, 0.64 * s, 0.86 + 0.19 * i), mat="body")
        m.box((3.02, 0.03, 0.14), at=(0, 0.625 * s, 0.38), origin='b', mat="white")
        for x in (-1.0, -0.2):
            m.box((0.7, 0.04, 1.0), at=(x, 0.63 * s, 0.62), origin='b', mat="trim")
            m.box((0.05, 0.05, 0.16), at=(x + 0.26, 0.66 * s, 1.1), mat="metal")
    m.box((3.0, 1.24, 1.5), at=(0, 0, 0.22), origin='b', mat="body")
    m.box((3.0, 1.24, 0.12), at=(0, 0, 1.72), origin='b', mat="body", taper=(0.95, 0.85))
    m.box((0.05, 0.6, 0.5), at=(-1.52, 0, 1.2), mat="white")
    m.box((0.05, 0.36, 0.2), at=(-1.55, 0, 1.28), mat="glass")
    m.cyl(0.09, 0.45, axis='Z', at=(1.0, 0.25, 2.0), segs=8, mat="metal")
    m.beam((-0.4, 0, 1.92), (0.4, 0, 1.92), 0.1, mat="accent")
    b.commit("set", m)
    b.rig(b.empty("smoke", at=(1.0, 0.25, 2.25)), name="smoke", rate=0.2)


@part("Yard.Scaffold")
def scaffold(b, lifts=3):
    """Scaffolding tower: 3 x 1.6 m frames, 2 m lifts, planked decks, guard rails and ladder."""
    m = b.buf()
    L, W, H = 1.5, 0.8, 2.0 * lifts
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((0.3, 0.3, 0.06), at=(sx * L, sy * W, -0.02), origin='b', mat="timber")
            m.beam((sx * L, sy * W, 0), (sx * L, sy * W, H + 1.1), 0.08, mat="metal")
    for i in range(int(lifts) + 1):
        z = 2.0 * i if i else 0.3
        for s in (-1, 1):
            m.beam((-L, s * W, z), (L, s * W, z), 0.07, mat="metal")
            m.beam((s * L, -W, z), (s * L, W, z), 0.07, mat="metal")
            if i:
                for h in (0.55, 1.05) if i == lifts else (1.0,):
                    m.beam((-L, s * W, z + h), (L, s * W, z + h), 0.06, mat="accent")
                    m.beam((s * L, -W, z + h), (s * L, W, z + h), 0.06, mat="accent")
        if i:
            for k in range(4):
                if k < 3 or i == lifts:
                    m.box((2 * L + 0.2, 0.36, 0.06), at=(0, -0.57 + 0.38 * k, z + 0.06), mat="timber")
            a, c = (-1, 1) if i % 2 else (1, -1)
            for s in (-1, 1):
                m.beam((a * L, s * (W + 0.05), z - 2.0 if i > 1 else 0.3), (c * L, s * (W + 0.05), z), 0.06, mat="metal")
    for y in (0.42, 0.78):
        m.beam((L + 0.55, y, 0), (L + 0.08, y, H + 0.9), 0.05, mat="trim")
    for i in range(int(H / 0.4)):
        m.box((0.05, 0.36, 0.05), at=(L + 0.55 - 0.47 * (0.3 + 0.4 * i) / (H + 0.9), 0.6, 0.3 + 0.4 * i), mat="trim")
    b.commit("tower", m)


@part("Yard.Offices")
def offices(b):
    """Site office: 2 x 2 stacked cabins, doors on +X, gallery and outside stairs.
    Extent x -3.0..2.8, y +-6.3, z 0..6."""
    m = b.buf()
    _pad(m, 5.4, 12.6, at=(1.1, 0))
    for k in (0, 1):
        z = 0.15 + 2.85 * k
        for s in (-1, 1):
            y = 3.04 * s
            m.box((3.0, 6.0, 2.75), at=(0, y, z), origin='b', mat="body")
            m.box((3.08, 6.06, 0.16), at=(0, y, z), origin='b', mat="trim")
            m.box((3.08, 6.06, 0.16), at=(0, y, z + 2.62), origin='b', mat="white")
            m.box((0.06, 0.95, 2.05), at=(1.51, y + 1.9 * s, z + 0.16), origin='b', mat="trim")
            m.box((0.05, 0.5, 0.6), at=(1.54, y + 1.9 * s, z + 1.35), origin='b', mat="glass")
            for dy in (0.4, -1.5):
                m.box((0.05, 1.5, 1.1), at=(1.51, y + dy * s, z + 1.0), origin='b', mat="white")
                m.box((0.05, 1.3, 0.9), at=(1.535, y + dy * s, z + 1.1), origin='b', mat="glass")
                m.box((0.05, 1.3, 0.9), at=(-1.515, y + dy * s, z + 1.1), origin='b', mat="glass")
            m.box((1.4, 0.05, 0.9), at=(0, 6.055 * s, z + 1.1), origin='b', mat="glass")
        for s in (-1, 1):
            m.box((0.5, 0.9, 0.65), at=(-1.76, 5.1 * s, z + 1.6), origin='b', mat="white")
            m.box((0.04, 0.6, 0.42), at=(-2.02, 5.1 * s, z + 1.72), origin='b', mat="roof")
    zd = 3.05
    m.box((1.25, 12.1, 0.1), at=(2.17, 0, zd - 0.1), origin='b', mat="metal")
    for y in (-5.9, -2.0, 2.0, 5.9):
        m.box((0.12, 0.12, zd - 0.2), at=(2.72, y, 0.1), origin='b', mat="metal")
    m.handrail([(2.75, 4.7, zd), (2.75, -6.0, zd), (1.6, -6.0, zd)], post_every=2.6, t=0.06)
    m.handrail([(1.6, 6.0, zd), (2.8, 6.0, zd), (3.75, 6.0, zd), (3.75, 4.7, zd)], post_every=1.5, t=0.06)
    m.box((1.0, 1.35, 0.1), at=(3.27, 5.35, zd - 0.1), origin='b', mat="metal")
    m.box((0.12, 0.12, zd - 0.2), at=(3.68, 5.9, 0.1), origin='b', mat="metal")
    y0, y1, n = 4.7, 0.9, 12
    for x in (2.84, 3.74):
        m.beam((x, y0, zd - 0.12), (x, y1, 0.2), 0.06, 0.26, mat="trim")
    for i in range(n):
        t = (i + 0.5) / n
        m.box((0.86, 0.3, 0.05), at=(3.29, y0 + (y1 - y0) * t, zd - 0.05 + (0.15 - zd) * t), mat="metal")
    m.handrail([(3.75, y0, zd), (3.75, y1, 0.2)], post_every=2.4, t=0.06)
    b.commit("cabins", m, at=(-1, 0, 0))
    for i, (y, z) in enumerate(((4.94, 2.6), (-4.94, 2.6), (0, 5.6))):
        b.light(f"door{i}", "wall", at=(0.75, y, z), pitch=-55, range=10)


@part("Yard.Weighbridge")
def weighbridge(b):
    """Truck weighbridge along X with its hut, display board and a traffic light at each end.
    Extent x +-11.8, y -4.0..4.0, z 0..3.9.  Bridge deck on y = -1.8.  Socket: deck."""
    m = b.buf()
    yb = -1.8
    b.add(scenery_weighbridge(), at=(0, yb, 0))
    m.box((18, 4.0, 0.5), at=(0, yb, -0.5), origin='b', mat="concrete")
    _pad(m, 5.6, 3.3, at=(0, 2.35))
    x, y, L, W, z = -0.6, 2.6, 3.8, 2.4, 0.15
    m.box((L, W, 2.6), at=(x, y, z), origin='b', mat="body")
    m.box((L + 0.08, W + 0.08, 0.3), at=(x, y, z), origin='b', mat="trim")
    m.box((L + 0.7, W + 0.7, 0.18), at=(x, y - 0.1, z + 2.6), origin='b', mat="white")
    m.box((L + 0.1, W + 0.1, 0.12), at=(x, y - 0.1, z + 2.78), origin='b', mat="roof")
    for s in (-1, 1):
        m.box((L - 0.6, 0.05, 1.15), at=(x, y + s * W / 2, z + 1.05), origin='b', mat="white")
        m.box((L - 0.8, 0.06, 0.95), at=(x, y + s * (W / 2 + 0.01), z + 1.15), origin='b', mat="glass")
    m.box((0.05, 1.3, 1.0), at=(x - L / 2, y, z + 1.1), origin='b', mat="glass")
    m.box((0.06, 0.95, 2.05), at=(x + L / 2, y + 0.3, z), origin='b', mat="trim")
    m.box((0.05, 0.6, 0.7), at=(x + L / 2 + 0.03, y + 0.3, z + 1.15), origin='b', mat="glass")
    m.box((0.8, 0.8, 0.6), at=(x - 0.8, y + 0.3, z + 2.85), origin='b', mat="white")
    # display board, tilted neither way: seen from the cab on both approaches
    m.box((0.12, 0.12, 3.0), at=(2.2, 1.1, 0), origin='b', mat="metal")
    m.box((0.3, 1.5, 0.8), at=(2.2, 1.1, 2.9), origin='b', mat="dark")
    for s in (-1, 1):
        for k in range(4):
            m.box((0.05, 0.2, 0.42), at=(2.2 + 0.15 * s, 1.1 + 0.3 * (k - 1.5), 3.09), origin='b', mat="lens")
        px = s * 9.6                                    # traffic lights
        m.box((0.4, 0.4, 0.6), at=(px, 0.85, -0.45), origin='b', mat="concrete")
        m.box((0.1, 0.1, 2.6), at=(px, 0.85, 0.1), origin='b', mat="metal")
        m.box((0.24, 0.36, 0.85), at=(px, 0.85, 2.1), origin='b', mat="dark")
        for zz, mat in ((2.76, "red"), (2.32, "leaf")):
            m.cyl(0.13, 0.05, axis='X', at=(px + 0.13 * s, 0.85, zz), segs=8, mat=mat)
    b.commit("hut", m)
    b.light("window", "wall", at=(x, y - W / 2 - 0.35, 2.7), pitch=-60, yaw=-90, range=9)
    b.socket("deck", at=(0, yb, 0.3))


@part("Yard.PicnicTable")
def picnic_table(b, parasol=True):
    """Picnic table with benches, long axis Y, under a striped parasol.  Extent x +-1.4, y +-1.4, z 0..2.8."""
    m = b.buf()
    m.box((0.8, 2.0, 0.07), at=(0, 0, 0.72), origin='b', mat="timber")
    for s in (-1, 1):
        m.box((0.32, 2.0, 0.06), at=(0.78 * s, 0, 0.42), origin='b', mat="timber")
        m.box((1.8, 0.08, 0.1), at=(0, 0.65 * s, 0.34), origin='b', mat="timber")
        for t in (-1, 1):
            m.beam((0.25 * t, 0.65 * s, 0.74), (0.7 * t, 0.65 * s, 0), 0.1, 0.08, mat="timber")
    if parasol:
        m.tube((0, 0, 0), (0, 0, 2.7), 0.035, mat="white", segs=5)
        for i in range(8):
            a, c = radians(45 * i), radians(45 * (i + 1))
            m.raw([(0, 0, 2.75), (1.4 * cos(a), 1.4 * sin(a), 2.15), (1.4 * cos(c), 1.4 * sin(c), 2.15), (0, 0, 2.68),
                   (1.4 * cos(a), 1.4 * sin(a), 2.05), (1.4 * cos(c), 1.4 * sin(c), 2.05)],
                  [(0, 1, 2), (3, 5, 4), (1, 4, 5, 2), (0, 3, 4, 1), (0, 2, 5, 3)], mat=("body", "white")[i % 2])
    b.commit("table", m)


@part("Yard.Bench")
def bench(b):
    """Park bench, 1.9 m along Y, facing +X."""
    m = b.buf()
    for s in (-1, 1):
        m.box((0.55, 0.09, 0.42), at=(0, 0.75 * s, 0), origin='b', mat="dark", taper=(0.9, 1))
        m.beam((-0.22, 0.75 * s, 0.3), (-0.34, 0.75 * s, 0.95), 0.08, mat="dark")
    for x in (-0.16, 0.04, 0.24):
        m.box((0.17, 1.9, 0.06), at=(x, 0, 0.42), origin='b', mat="timber")
    for x, z in ((-0.27, 0.62), (-0.31, 0.84)):
        m.box((0.05, 1.9, 0.17), at=(x + 0.04, 0, z), rot=(0, -10, 0), mat="timber")
    b.commit("bench", m)


@part("Yard.Bins")
def bins(b):
    """Three wheeled bins with coloured lids.  Extent x +-0.4, y +-1.1, z 0..1.15."""
    m = b.buf()
    for y, mat, lid in ((-0.72, "leaf", "leaf"), (0, "trim", "accent"), (0.72, "roof", "red")):
        m.box((0.56, 0.5, 0.98), at=(0.02, y, 0.08), origin='b', mat=mat, taper=(1.2, 1.16))
        m.box((0.76, 0.64, 0.1), at=(0.02, y, 1.06), origin='b', mat=lid, taper=(0.85, 0.85))
        m.cyl(0.13, 0.54, at=(-0.27, y, 0.13), segs=8, mat="dark")
        m.box((0.05, 0.5, 0.05), at=(-0.4, y, 1.04), mat="dark")
    b.commit("bins", m)


@part("Yard.Bicycle", show=[{}, dict(color="red")])
def bicycle(b, color="body"):
    """Bicycle, 1.75 m long, upright.  Extent x +-0.88, y +-0.27, z 0..1.05."""
    m = b.buf()
    for x in (-0.53, 0.53):
        _ring(m, 0.34, 0.27, 0.05, at=(x, 0, 0.34), segs=10)
        m.cyl(0.05, 0.12, at=(x, 0, 0.34), segs=5, mat="metal")
    bb, seat, head = (-0.08, 0, 0.3), (-0.24, 0, 0.84), (0.34, 0, 0.8)
    for p, q in ((bb, seat), (bb, head), ((-0.21, 0, 0.74), head), (bb, (-0.53, 0, 0.34)), ((-0.21, 0, 0.74), (-0.53, 0, 0.34)),
                 ((0.31, 0, 0.94), (0.53, 0, 0.34))):
        m.beam(p, q, 0.05, mat=color)
    m.box((0.26, 0.14, 0.06), at=(-0.25, 0, 0.88), mat="dark")
    m.box((0.05, 0.52, 0.05), at=(0.31, 0, 0.97), mat="dark")
    m.cyl(0.09, 0.05, at=(-0.08, -0.03, 0.3), segs=6, mat="metal")
    b.commit("bike", m)


@part("Yard.BikeRack")
def bike_rack(b):
    """Rack of hoops along Y with four bicycles.  Extent x +-0.95, y +-1.7."""
    m = b.buf()
    for i in range(5):
        y = (i - 2) * 0.75
        for x in (-0.35, 0.35):
            m.beam((x, y, -0.2), (x, y, 0.8), 0.06, mat="metal")
        m.beam((-0.38, y, 0.8), (0.38, y, 0.8), 0.06, mat="metal")
    b.commit("rack", m)
    for i, (y, c) in enumerate(((-1.35, "red"), (-0.6, "trim"), (0.15, "white"), (1.65, "accent"))):
        b.add(bicycle(color=c), at=(0.06 * (-1) ** i, y, 0), rot=(5, 0, 180 * (i == 2)), name=f"bike{i}")


@part("Yard.BusShelter")
def bus_shelter(b):
    """Glazed bus shelter open to +X, with bench, lit poster panel (a picture, no text) and stop pole.
    Extent x -0.95..1.4, y +-2.75, z 0..2.9."""
    m = b.buf()
    _pad(m, 2.4, 5.4, at=(0.25, 0))
    for y in (-2.0, 0, 2.0):
        m.box((0.1, 0.1, 2.35), at=(-0.7, y, 0.15), origin='b', mat="trim")
        if y:
            m.box((0.1, 0.1, 2.35), at=(0.6, y, 0.15), origin='b', mat="trim")
    for y in (-1.0, 1.0):
        m.box((0.05, 1.8, 1.7), at=(-0.7, y, 0.5), origin='b', mat="glass")
    m.box((1.1, 0.05, 1.7), at=(-0.05, 2.0, 0.5), origin='b', mat="glass")
    m.box((1.2, 0.18, 2.0), at=(-0.05, -2.0, 0.3), origin='b', mat="white")
    m.box((1.0, 0.03, 1.7), at=(-0.05, -1.9, 0.45), origin='b', mat="lens")
    m.cyl(0.36, 0.03, at=(-0.05, -1.87, 1.5), segs=10, mat="red")
    m.box((1.0, 0.03, 0.5), at=(-0.05, -1.87, 0.45), origin='b', mat="trim")
    m.box((1.9, 4.5, 0.14), at=(0.05, 0, 2.5), origin='b', mat="body")
    m.box((1.5, 4.1, 0.1), at=(0.0, 0, 2.64), origin='b', mat="white")
    m.box((0.4, 2.4, 0.07), at=(-0.4, 0.4, 0.6), origin='b', mat="timber")
    for y in (-0.5, 1.3):
        m.box((0.3, 0.08, 0.46), at=(-0.42, y, 0.15), origin='b', mat="metal")
    m.box((0.08, 0.08, 3.0), at=(1.1, 2.45, -0.1), origin='b', mat="metal")
    m.box((0.08, 0.6, 0.6), at=(1.1, 2.45, 2.6), mat="body")
    m.box((0.12, 0.36, 0.2), at=(1.1, 2.45, 2.6), mat="white")
    b.commit("shelter", m)
    b.light("roof", "wall", at=(0.1, 0, 2.4), pitch=-90, range=7, cd=700)


@part("Yard.CoffeeVan")
def coffee_van(b):
    """Little coffee van, hatch and striped awning on its right side (-Y), stools and menu board beside it.
    Extent x +-2.2, y -2.7..1.0, z 0..2.6."""
    m = b.buf()
    side = [(-1.95, 0.32), (1.95, 0.32), (2.12, 0.5), (2.1, 1.12), (1.78, 1.98), (1.5, 2.2), (-1.85, 2.2), (-2.03, 2.05), (-2.08, 0.5)]
    m.extrude(side, 1.8, mat="white")
    m.extrude([(-1.96, 0.3), (1.97, 0.3), (2.15, 0.5), (2.13, 1.1), (-2.1, 1.1), (-2.11, 0.5)], 1.86, mat="body")
    m.beam((2.09, 0, 1.2), (1.8, 0, 1.95), 1.5, 0.05, mat="glass", up=(1, 0, 0.36))
    for s in (-1, 1):
        m.extrude([(1.0, 1.22), (1.88, 1.22), (1.64, 1.88), (1.0, 1.88)], 0.05, at=(0, 0.9 * s, 0), mat="glass")
        m.cyl(0.14, 0.06, axis='X', at=(2.14, 0.6 * s, 0.82), segs=8, mat="lens")
        m.box((0.1, 0.3, 0.14), at=(2.14, 0.6 * s, 0.5), mat="hivis")
        m.box((0.05, 0.16, 0.3), at=(-2.1, 0.75 * s, 0.85), mat="red")
        for x in (-1.2, 1.25):
            m.extrude([(x + 0.46 * cos(radians(a)), 0.37 + 0.46 * sin(radians(a))) for a in range(-6, 187, 32)], 0.04,
                      at=(0, 0.92 * s, 0), mat="dark")
            b.add(wheel_road(d=0.74, w=0.24, rim=0.46, style="car"), at=(x, 0.84 * s, 0.37), scale=(1, s, 1))
    m.box((0.12, 1.7, 0.16), at=(2.12, 0, 0.36), mat="white")
    m.box((0.05, 1.2, 0.6), at=(-2.06, 0, 1.55), mat="glass")
    # hatch: warm interior, counter, awning
    m.box((2.2, 0.05, 0.75), at=(-0.45, -0.9, 1.18), origin='b', mat="lens")
    m.box((0.5, 0.08, 0.45), at=(-0.95, -0.92, 1.2), origin='b', mat="metal")
    m.box((0.12, 0.08, 0.3), at=(-0.2, -0.92, 1.2), origin='b', mat="red")
    m.box((2.4, 0.42, 0.07), at=(-0.45, -1.1, 1.1), origin='b', mat="timber")
    for i in range(6):
        m.beam((-1.45 + 0.4 * i, -0.9, 2.14), (-1.45 + 0.4 * i, -2.0, 1.86), 0.4, 0.05, mat=("red", "white")[i % 2])
        m.box((0.4, 0.04, 0.16), at=(-1.45 + 0.4 * i, -2.0, 1.78), mat=("red", "white")[i % 2])
    m.cyl(0.2, 0.3, axis='Z', at=(-1.2, 0.3, 2.33), segs=8, mat="metal")
    for x, y in ((-1.1, -1.9), (0.1, -2.1)):
        m.cyl(0.2, 0.06, axis='Z', at=(x, y, 0.72), segs=8, mat="trim")
        m.cyl(0.04, 0.72, axis='Z', at=(x, y, 0.36), segs=5, mat="metal")
        m.cyl(0.2, 0.04, axis='Z', at=(x, y, 0.02), segs=8, mat="metal")
    for s in (-1, 1):
        m.box((0.6, 0.05, 1.0), at=(1.3, -1.9 + 0.17 * s, 0), rot=(14 * s, 0, 0), origin='b', mat="timber")
        m.box((0.48, 0.05, 0.7), at=(1.3, -1.9 + 0.17 * s - 0.0, 0.18), rot=(14 * s, 0, 0), origin='b', mat="dark")
    b.commit("van", m)
    b.light("hatch", "wall", at=(-0.45, -1.3, 1.8), pitch=-60, yaw=-90, range=8)


@part("Yard.Vending")
def vending(b):
    """Two vending machines under a small canopy, facing +X.  Extent x +-0.75, y +-1.2, z 0..2.6."""
    m = b.buf()
    _pad(m, 1.6, 2.5)
    for y, mat in ((-0.55, "red"), (0.55, "body")):
        m.box((0.8, 1.0, 1.9), at=(-0.1, y, 0.15), origin='b', mat=mat)
        m.box((0.05, 0.62, 1.2), at=(0.31, y - 0.12, 0.7), origin='b', mat="lens")
        for k in range(3):
            for j in range(4):
                m.box((0.05, 0.1, 0.22), at=(0.33, y - 0.35 + 0.15 * j, 0.78 + 0.38 * k), origin='b',
                      mat=("trim", "accent", "red", "leaf")[(j + k) % 4])
        m.box((0.05, 0.2, 0.5), at=(0.32, y + 0.34, 1.2), origin='b', mat="dark")
        m.box((0.05, 0.62, 0.2), at=(0.32, y - 0.12, 0.35), origin='b', mat="dark")
    for y in (-1.15, 1.15):
        m.box((0.09, 0.09, 2.3), at=(-0.5, y, 0.1), origin='b', mat="white")
    m.box((1.5, 2.5, 0.1), at=(0, 0, 2.4), rot=(0, -5, 0), mat="roof")
    b.commit("machines", m)
    b.light("glow", "wall", at=(0.45, 0, 1.8), pitch=-35, range=6, cd=500)


@part("Yard.Planter", show=[{}, dict(tree=True)])
def planter(b, tree=False):
    """Concrete planter with shrubs and flowers, or a small round tree.  2 x 0.9 m (tree: 1.4 x 1.4, 3.5 m high)."""
    m = b.buf()
    if tree:
        _tub(m, (1.4, 1.4, 0.7), (0.85, 0.85), 0.12, 0.12, "concrete")
        m.box((1.2, 1.2, 0.1), at=(0, 0, 0.54), origin='b', mat="leaf2")
        m.tube((0, 0, 0.5), (0, 0, 2.0), 0.08, mat="bark", segs=6)
        m.lathe([(0, -0.95), (0.6, -0.75), (0.95, -0.1), (0.7, 0.6), (0, 0.95)], axis='Z', at=(0, 0, 2.6), segs=8, mat="leaf", smooth=False)
        n = 8
    else:
        _tub(m, (0.9, 2.0, 0.6), (0.85, 0.93), 0.1, 0.12, "concrete")
        m.box((0.72, 1.82, 0.1), at=(0, 0, 0.45), origin='b', mat="leaf2")
        for y, r, mat in ((-0.55, 0.36, "leaf"), (0.05, 0.42, "leaf2"), (0.6, 0.34, "leaf")):
            m.lathe([(r * 0.8, 0), (r, r * 0.5), (r * 0.6, r * 1.2), (0, r * 1.4)], axis='Z', at=(0, y, 0.5), segs=7, mat=mat, smooth=False)
        n = 14
    for i in range(n):                                  # tufts of flowers on a green bed
        a = 2 * pi * i / n + 0.3
        x, y, z = (0.4 * cos(a), 0.4 * sin(a), 0.63) if tree else (0.27 * (-1) ** i, -0.8 + 1.6 * (i // 2) / (n / 2 - 1), 0.54)
        m.lathe([(0.13, 0), (0.14, 0.07), (0, 0.16)], axis='Z', at=(x, y, z), segs=5, mat=("flower", "white", "accent")[(i if tree else i // 2 + i % 2) % 3], smooth=False)
    b.commit("planter", m)


# ----------------------------------------------------------------------------------------------
# loads and stockpiles
# ----------------------------------------------------------------------------------------------
def _crate(m, size, at=(0, 0, 0), t=0.1, brace=False):
    """Timber crate: panels with proud battens."""
    L, W, H = size
    x, y, z = at
    m.box((L - t, W - t, H - 0.01), at=(x, y, z), origin='b', mat="timber")
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((t * 1.6, t * 1.6, H), at=(x + sx * (L / 2 - 0.8 * t), y + sy * (W / 2 - 0.8 * t), z), origin='b', mat="timber")
    for k in (0, H - 1.5 * t):
        for s in (-1, 1):
            m.box((L - 0.02, t * 0.6, t * 1.5), at=(x, y + s * (W / 2 - 0.3 * t - 0.01), z + k), origin='b', mat="timber")
            m.box((t * 0.6, W - 0.02, t * 1.5), at=(x + s * (L / 2 - 0.3 * t - 0.01), y, z + k), origin='b', mat="timber")
    if brace:
        n = max(1, round(L / H))
        for s in (-1, 1):
            for i in range(n):
                x0, x1 = x - L / 2 + L * i / n + t, x - L / 2 + L * (i + 1) / n - t
                m.beam((x0, y + s * (W / 2 - 0.02), z + t), (x1, y + s * (W / 2 - 0.02), z + H - t), t * 0.4, t * 1.4, mat="timber")
            m.beam((x + s * (L / 2 - 0.02), y - W / 2 + t, z + t), (x + s * (L / 2 - 0.02), y + W / 2 - t, z + H - t), t * 0.4, t * 1.4,
                   mat="timber")


@part("Yard.Crates")
def crates(b):
    """Machinery crates on skids: 4.2 x 2.2 x 2.2 m and two smaller ones.  Extent x +-3.1, y +-1.3, z 0..2.4."""
    m = b.buf()
    for x, y, s in ((-0.95, 0, (4.2, 2.2, 2.2)), (2.2, -0.35, (1.7, 1.7, 1.4))):
        for k in (-1, 1):
            m.box((s[0], 0.2, 0.18), at=(x, y + k * (s[1] / 2 - 0.3), 0), origin='b', mat="bark")
        _crate(m, s, at=(x, y, 0.18), t=0.13, brace=True)
        for k in (-0.3, 0.3):
            m.box((0.1, s[1] + 0.05, s[2] + 0.04), at=(x + k * s[0], y, 0.17), origin='b', mat="trim")
    _crate(m, (1.0, 0.9, 0.8), at=(2.3, -0.3, 1.6), t=0.1)
    b.commit("crates", m)


@part("Yard.FlatRack")
def flat_rack_loaded(b):
    """40 ft flat rack carrying crates and two steel coils, lashed down.  Extent x +-6.1, y +-1.3, z 0..3.1."""
    b.add(container_flatrack())
    m = b.buf()
    zd = 0.66
    m.box((11.6, 2.2, 0.05), at=(0, 0, 0.61), origin='b', mat="timber")
    for x, s in ((-3.7, (3.4, 1.9, 1.9)), (-1.0, (1.6, 1.6, 1.3))):
        for k in (-1, 1):
            m.box((s[0], 0.2, 0.14), at=(x, k * (s[1] / 2 - 0.25), zd), origin='b', mat="bark")
        _crate(m, s, at=(x, 0, zd + 0.14), t=0.12, brace=True)
        for k in (-0.28, 0.28):
            m.box((0.1, s[1] + 0.05, s[2] + 0.04), at=(x + k * s[0], 0, zd + 0.13), origin='b', mat="accent")
    b.commit("cargo", m)
    for i, x in enumerate((1.75, 4.1)):
        b.add(load_coil(d=1.7, cradle=True), at=(x, 0, zd), name=f"coil{i}")


@part("Yard.LinePipe")
def line_pipe(b, length=12.0, n=4, rows=3, d=1.0):
    """Pyramid of coated line pipe with bare ends on timbers, along X.  Extent y +-n*d/2, z 0..2.9."""
    m = b.buf()
    for x in (-0.32, 0.32):
        m.box((0.25, n * d + 0.3, 0.15), at=(x * length, 0, 0), origin='b', mat="timber")
        for s in (-1, 1):
            m.extrude([(0, 0), (0.3 * s, 0), (0.3 * s, 0.1), (0, 0.32)], 0.25, plane='YZ', at=(x * length, s * (n * d / 2 - 0.13), 0.15), mat="timber")
    for k in range(int(rows)):
        for i in range(int(n) - k):
            y, z, j = (i - (n - 1 - k) / 2) * d, 0.15 + d / 2 + k * d * 0.866, 0.3 * (_hash(i, k) - 0.5)
            _ring(m, d / 2 - 0.004, d / 2 - 0.06, length - 0.7, axis='X', at=(j, y, z), segs=12, mat="body")
            _ring(m, d / 2 - 0.03, d / 2 - 0.075, length, axis='X', at=(j, y, z), segs=12, mat="metal")
    b.commit("pipes", m)


@part("Yard.ConcretePipes", show=[{}, dict(box=True)])
def concrete_pipes(b, box=False):
    """Concrete pipes stacked two on three (box=True: box culverts, one on two), bores along X, on timbers.
    Extent x +-1.25, y +-2.4 (2.1), z 0..3.0 (2.7)."""
    c = scenery_culvert(d=1.0, box=True) if box else scenery_culvert()
    w, h = (1.36, 1.24) if box else (1.56, 1.35)
    m = b.buf()
    n = 2 if box else 3
    for x in (-0.75, 0.6):
        m.box((0.2, n * w, 0.14), at=(x, 0, 0), origin='b', mat="timber")
        if box:
            m.box((0.2, w, 0.1), at=(x, 0, 0.14 + h), origin='b', mat="timber")
        else:
            for s in (-1, 1):
                m.extrude([(0, 0), (0.35 * s, 0), (0.35 * s, 0.12), (0, 0.42)], 0.2, plane='YZ', at=(x, s * (n * w / 2 - 0.22), 0.14), mat="timber")
    b.commit("timbers", m)
    for k in range(2):
        for i in range(n - k):
            b.add(c, at=(0.12 * (_hash(i, k) - 0.5), (i - (n - 1 - k) / 2) * w, 0.14 + k * (h + 0.1 * box)), name=f"pipe{k}{i}")


@part("Yard.Logs", show=[{}, dict(rows=4, cols=6)])
def logs(b, length=6.0, cols=9, rows=6):
    """Log stack between steel stakes; logs along X.  Extent x +-length/2, y +-(cols*0.25+0.3), z 0..rows*0.45."""
    m = b.buf()
    p, n = 0.5, 7
    for k in range(int(rows)):
        for i in range(int(cols) - k % 2):
            r = 0.22 + 0.035 * _hash(i, k)
            y, z = (i - (cols - 1 - k % 2) / 2) * p, 0.4 + k * 0.43
            j = 0.35 * (_hash(i, k, 3) - 0.5)
            v = [(j + sx * length / 2, y + r * cos(2 * pi * (q + 0.3 * i) / n), z + r * sin(2 * pi * (q + 0.3 * i) / n)) for sx in (-1, 1) for q in range(n)]
            base = len(m.verts)
            m.raw(v, [(q, (q + 1) % n, n + (q + 1) % n, n + q) for q in range(n)], mat="bark", smooth=True)
            m.faces += [(tuple(base + q for q in range(n)), "timber", False), (tuple(base + n + q for q in range(n)), "timber", False)]
    hw = cols * p / 2 + 0.06
    for x in (-length * 0.3, length * 0.3):
        m.box((0.2, 2 * hw + 0.2, 0.16), at=(x, 0, 0), origin='b', mat="metal")
        for s in (-1, 1):
            m.box((0.12, 0.12, rows * 0.43 + 0.3), at=(x, s * (hw + 0.04), 0), origin='b', mat="accent")
    b.commit("logs", m)


@part("Yard.BigBags")
def big_bags(b, cols=5, rows=2, top=3):
    """Rows of white bulk bags with coloured lifting loops, a few on top.  Extent x +-cols*0.52, y +-rows*0.52."""
    m = b.buf()

    def bag(x, y, z, a):
        def ring(h, c, z):                              # square of half-width h with the corners cut by c
            return [(h, -h + c, z), (h, h - c, z), (h - c, h, z), (-h + c, h, z), (-h, h - c, z), (-h, -h + c, z), (-h + c, -h, z), (h - c, -h, z)]
        q = MeshBuf()
        q.loft([ring(0.42, 0.06, 0), ring(0.49, 0.13, 0.2), ring(0.5, 0.14, 0.55), ring(0.44, 0.13, 0.82), ring(0.15, 0.06, 0.93),
                ring(0.09, 0.04, 0.99), ring(0.14, 0.06, 1.04)], mat="white")
        for sx in (-1, 1):
            q.box((0.03, 0.42, 0.32), at=(sx * 0.49, 0, 0.27), origin='b', mat="body")
            for sy in (-1, 1):                          # lifting loops
                q.beam((sx * 0.43, sy * 0.43, 0.42), (sx * 0.38, sy * 0.38, 0.86), 0.1, 0.05, mat="body", up=(sx, sy, 0))
                q.beam((sx * 0.38, sy * 0.38, 0.85), (sx * 0.27, sy * 0.27, 0.97), 0.1, 0.04, mat="body", up=(sx, sy, 0))
        m.merge(q, at=(x, y, z), rot=(0, 0, a))
    for i in range(int(cols)):
        for j in range(int(rows)):
            bag((i - (cols - 1) / 2) * 1.04, (j - (rows - 1) / 2) * 1.04, 0, 6 * (_hash(i, j) - 0.5))
    for i in range(int(top)):
        bag((i - (cols - 1) / 2 + 0.5) * 1.06, 0.1 * (_hash(i, 9) - 0.5), 0.92, 10 * (_hash(i, 8) - 0.5))
    b.commit("bags", m)


@part("Yard.Bricks", show=[{}, dict(mat="concrete")])
def bricks(b, cols=3, rows=2, mat="brick"):
    """Strapped brick packs on pallets, one pack doubled up.  mat 'brick' | 'concrete' (blocks) | 'white'."""
    m = b.buf()
    for i in range(int(cols)):
        for j in range(int(rows)):
            x, y = (i - (cols - 1) / 2) * 1.45, (j - (rows - 1) / 2) * 1.3
            for k in range(2 if (i, j) == (0, 0) else 1):
                z = 1.06 * k
                _pallet(m, (x, y, z), 1.2, 1.0)
                for c in range(5):                      # courses, alternately set back a little
                    d = 0.0 if c % 2 else 0.06
                    m.box((1.16 - d, 0.98 - d, 0.18), at=(x, y, z + 0.145 + 0.18 * c), origin='b', mat=mat)
                for s in (-0.3, 0.3):
                    m.box((0.07, 1.01, 0.915), at=(x + s, y, z + 0.145), origin='b', mat="white" if mat != "white" else "trim")
    b.commit("bricks", m)


@part("Yard.SheetSteel")
def sheet_steel(b):
    """Stacks of steel sheet on timbers: 6 x 2 m plates and a stack of 3 x 1.5 m ones.  Extent x +-4.8, y +-1.1."""
    m = b.buf()
    for x0, L, W, n in ((-1.7, 6.0, 2.1, 5), (3.2, 3.0, 1.5, 7)):
        for i in range(3):
            m.box((0.15, W + 0.1, 0.15), at=(x0 + (i - 1) * L * 0.36, 0, 0), origin='b', mat="timber")
        for i in range(n):
            j, k = 0.12 * (_hash(i, L) - 0.5), 0.12 * (_hash(i, L, 3) - 0.5)
            m.box((L, W, 0.13), at=(x0 + j, k, 0.15 + 0.135 * i), origin='b', mat=("body", "metal", "body", "white")[(n - 1 - i) % 4])
        z = 0.15 + 0.135 * n
        for s in (-0.3, 0.3):
            m.box((0.09, W + 0.16, 0.05), at=(x0 + s * L, 0, z - 0.02), origin='b', mat="accent")
            for t in (-1, 1):
                m.box((0.09, 0.04, z - 0.1), at=(x0 + s * L, t * (W / 2 + 0.07), 0.1), origin='b', mat="accent")
    b.commit("sheets", m)


@part("Yard.Beams")
def beams(b, length=12.0, cols=4, rows=3, mat="brick"):
    """Stack of primed I-beams (0.6 x 0.3 m) on timbers, along X.  mat 'brick' (red primer) | 'metal' | 'body'."""
    m = b.buf()
    h, w, t, tw = 0.6, 0.3, 0.06, 0.05
    prof = [(-w / 2, 0), (w / 2, 0), (w / 2, t), (tw / 2, t), (tw / 2, h - t), (w / 2, h - t), (w / 2, h), (-w / 2, h), (-w / 2, h - t),
            (-tw / 2, h - t), (-tw / 2, t), (-w / 2, t)]
    for k in range(int(rows)):
        z = 0.15 + k * (h + 0.12)
        for x in (-length * 0.33, 0, length * 0.33):
            m.box((0.16, cols * 0.42, 0.13 if k else 0.15), at=(x, 0, z - (0.12 if k else 0.15)), origin='b', mat="timber")
        n = cols - (1 if k == rows - 1 else 0)
        for i in range(int(n)):
            m.extrude(prof, length - 1.2 * _hash(i, k) * (k == rows - 1), plane='YZ', at=(0.3 * (_hash(i, k, 2) - 0.5), (i - (n - 1) / 2) * 0.4, z), mat=mat)
    b.commit("beams", m)


@part("Yard.Rails")
def rails(b, length=15.0, cols=8, rows=4):
    """Stack of railway rails with timbers between the layers, along X.  Extent y +-cols*0.13, z 0..rows*0.27."""
    m = b.buf()
    prof = [(-0.08, 0), (0.08, 0), (0.025, 0.04), (0.025, 0.12), (0.04, 0.17), (-0.04, 0.17), (-0.025, 0.12), (-0.025, 0.04)]
    for k in range(int(rows)):
        z = 0.12 + k * 0.27
        for x in (-0.38, -0.13, 0.13, 0.38):
            m.box((0.14, cols * 0.25 + 0.1, 0.11), at=(x * length, 0, z - 0.11), origin='b', mat="timber")
        for i in range(int(cols)):
            m.extrude(prof, length, plane='YZ', at=(0.25 * (_hash(i, k) - 0.5), (i - (cols - 1) / 2) * 0.25, z), mat="metal")
    b.commit("rails", m)


@part("Yard.Segments")
def segments(b, stacks=3, tiers=4):
    """Precast tunnel lining segments stacked hollow side up on timbers.  Extent x +-stacks*0.95, y +-1.75."""
    m = b.buf()
    R, t, hw = 3.0, 0.32, 33
    a = [radians(-90 - hw + 2 * hw * i / 6) for i in range(7)]
    prof = [((R + t) * cos(q), (R + t) * sin(q)) for q in a] + [(R * cos(q), R * sin(q)) for q in reversed(a)]
    for s in range(int(stacks)):
        x = (s - (stacks - 1) / 2) * 1.9
        for k in range(int(tiers) - (s == stacks - 1)):
            z = 0.12 + k * 0.44
            m.extrude(prof, 1.5, plane='YZ', at=(x, 0, R + t + z), mat="concrete")
            for y in (-0.8, 0.8):
                dz = R + t - (((R + t) ** 2 - y * y) ** 0.5)
                m.box((1.5, 0.16, 0.14 + (dz if k == 0 else 0)), at=(x, y, z + dz - 0.13 - (dz if k == 0 else 0)), origin='b', mat="timber")
            m.box((0.3, 0.06, 0.12), at=(x, -1.76, z + 0.72), rot=(hw, 0, 0), mat="accent")
    b.commit("segments", m)


@part("Yard.Blade")
def turbine_blade(b, length=40.0):
    """Wind turbine blade on two transport stands, root at -X, trailing edge up.  Extent x +-length/2, y +-1.45,
    z 0..3.75."""
    m = b.buf()
    n = 12

    def ring(x, chord, thick, lead):
        """lead = distance of the leading edge below the axis; blends from the round root to an aerofoil."""
        k = max(0.0, 1 - thick / chord)
        out = []
        for i in range(n):
            a = 2 * pi * i / n
            z = -cos(a) * chord / 2 + chord / 2 - lead
            taper = 1 - k * 0.75 * (0.5 - 0.5 * cos(a))
            out.append((x * length - length / 2, sin(a) * thick / 2 * taper, z))
        return out
    secs = [(0, 2.0, 2.0, 1.0), (0.05, 2.0, 1.95, 1.0), (0.12, 2.5, 1.5, 1.0), (0.2, 3.0, 1.0, 0.95), (0.35, 2.55, 0.65, 0.8),
            (0.55, 1.9, 0.42, 0.62), (0.74, 1.35, 0.28, 0.46)]
    zc = 1.7
    m.loft([ring(*s) for s in secs], at=(0, 0, zc), mat="white", smooth=True)
    tip = [(0.74, 1.35, 0.28, 0.46), (0.83, 1.12, 0.23, 0.39), (0.91, 0.9, 0.18, 0.32), (0.975, 0.55, 0.13, 0.22), (1.0, 0.15, 0.05, 0.08)]
    for i, mat in enumerate(("red", "white", "red", "red")):
        m.loft([ring(*tip[i]), ring(*tip[i + 1])], at=(0, 0, zc), mat=mat, smooth=True)
    x0 = -length / 2
    m.cyl(1.04, 0.16, axis='X', at=(x0, 0, zc), segs=12, mat="metal")
    m.cyl(0.85, 0.05, axis='X', at=(x0 - 0.09, 0, zc), segs=12, mat="dark")
    for x, w, low in ((x0 + 1.0, 1.25, 1.0), (x0 + 0.66 * length, 0.8, 0.53)):
        m.box((1.2, 2 * w + 0.4, 0.16), at=(x, 0, 0), origin='b', mat="body")
        for s in (-1, 1):
            for dx in (-0.45, 0.45):
                m.beam((x + dx, s * w, 0.1), (x + dx * 0.6, s * (w - 0.05), 2.3), 0.13, mat="body")
            m.box((0.7, 0.13, 0.13), at=(x, s * (w - 0.05), 2.3), mat="body")
        m.box((0.7, 2 * w, zc - low - 0.1), at=(x, 0, 0.12), origin='b', mat="body", taper=(0.7, 0.5))
        m.box((0.6, 0.9, 0.12), at=(x, 0, zc - low - 0.08), mat="dark")
    b.commit("blade", m)


@part("Yard.Pile", show=[dict(mat=k, height=h) for k, h in (("dark", 4.0), ("terrain", 8.0), ("concrete", 4.0), ("brick", 4.0), ("white", 4.0))]
      + [dict(mat="dark", height=9.0, length=60.0)])
def pile(b, mat="terrain", height=8.0, seed=0, length=0.0):
    """Stockpile at the angle of repose (36 degrees), facetted, with a wandering foot and some spill; reaches 0.5 m
    below ground.  A cone, or with length > 0 a windrow with that length of ridge along X.
    mat: 'dark' coal | 'terrain' sand | 'concrete' gravel | 'brick' ore | 'white' salt | 'cargo' ...
    Extent x +-(1.38 height + length/2), y +-1.38 height, z 0..height.  Socket: top."""
    m = b.buf()
    H, n, half = float(height), 18, length / 2
    R = H / tan(radians(36))
    k = max(0, round(length / (0.6 * H)) - 1)
    end = [(half, 180 * i / (n // 2) - 90) for i in range(n // 2 + 1)]              # (centre x, bearing) round the foot
    side = [(half - length * (i + 1) / (k + 1), 90) for i in range(k)]
    spots = end + side + [(-c, a + 180) for c, a in end + side]
    N = len(spots)
    lobes = [(q, 0.03 * _hash(q, seed, 1) + 0.012, 2 * pi * _hash(q, seed, 2)) for q in (2, 3, 5)]

    def foot(u, r):
        """Point at u places round the ring that lies r out from the ridge."""
        i, f = int(u) % N, u - int(u)
        (c0, a0), (c1, a1) = spots[i], spots[(i + 1) % N]
        c, a = c0 + (c1 - c0) * f, radians(a0 + ((a1 - a0) % 360) * f)
        r *= 1 + sum(w * cos(q * (a + 0.11 * c) + p) for q, w, p in lobes)
        return c + r * cos(a), r * sin(a)
    v, f = [(*foot(i, R + 0.6), -0.5) for i in range(N)], []
    ts = (0.0, 0.2, 0.43, 0.68, 0.9)
    for q, t in enumerate(ts):                          # rings staggered by half a step: triangular facets
        for i in range(N):
            z = t + 0.035 * (_hash(i, q, seed) - 0.5) * (q > 0)
            v.append((*foot(i + 0.5 * (q % 2) + 0.3 * (_hash(i, q, seed, 1) - 0.5) + 0.25, R * (1 - z) * (1 + 0.05 * (_hash(i, q, seed, 2) - 0.5) * (q > 0))), H * z))
        a, c = N * q, N * (q + 1)
        for i in range(N):
            j = (i + 1) % N
            f += [(a + i, a + j, c + i), (a + j, c + j, c + i)] if q % 2 == 0 else [(a + i, a + j, c + j), (a + i, c + j, c + i)]
    a, crest = N * len(ts), len(v)
    v += [(half - length * i / (k + 1), 0, H * (1 - 0.04 * _hash(i, seed, 7) * (length > 0))) for i in range(k + 2)]

    def nearest(i):
        return crest + (min(range(k + 2), key=lambda q: abs(v[crest + q][0] - v[a + i][0])) if k or length else 0)
    for i in range(N):
        j = (i + 1) % N
        p, q = nearest(i), nearest(j)
        f.append((a + i, a + j, p))
        if p != q:
            f.append((a + j, q, p))
    if not length:
        v = v[:crest + 1]
    m.raw(v, f, mat=mat)
    for i in range(10 + k):                             # lumps rolled to the foot
        x, y = foot(N * _hash(i, seed, 4), R * (1.0 + 0.07 * _hash(i, seed, 5)))
        q = (0.25 + 0.4 * _hash(i, seed, 6)) * (H / 8) ** 0.4
        m.box((1.2 * q, q, 0.8 * q), at=(x, y, 0.12 * q), rot=(25, 15, 90 * _hash(i, 3)), mat=mat)
    b.commit("pile", m)
    b.socket("top", at=(0, 0, H))


@part("ContainerStack.Yard", show=[{}, dict(rows=4, tiers=3, bays=2, length=20), dict(rows=1, tiers=1, length=20, tint=2)])
def container_stack_yard(b, rows=2, tiers=2, bays=1, length=40, seed=0, tint=-1, ragged=False, reefer=False):
    """Yard block of ISO boxes in the six container colours: corrugated walls, posts, doors at -X on exposed faces only.
    rows across Y (2.6 m pitch), tiers high, bays along X; ragged = the top tier is incomplete; tint 0..5 = all in
    that colour.  With rows = tiers = bays = 1 it is a single coloured container.  reefer: smooth-sided high-cube
    boxes with a cooling unit at +X, white unless tinted.
    ORIGIN: centre of the bottom.  Socket: top.  100-250 tris per box."""
    mats = ("body", "accent", "metal", "cargo", "dark", "glass")        # recoloured by the exporter: box0 .. box5
    Lc, W, H = STD["CONT_L40"] if int(length) == 40 else STD["CONT_L20"], STD["CONT_W"], STD["CONT_H_HC" if reefer else "CONT_H"]
    if reefer and tint < 0:
        tint = 2
    px, py = Lc + 0.35, 2.6
    m = b.buf()
    full = {}
    for i in range(int(bays)):
        for j in range(int(rows)):
            full[i, j] = tiers - (1 if ragged and tiers > 1 and _hash(i, j, seed, 4) < 0.45 else 0)
    last, used = None, {}
    for (i, j), n in full.items():
        for k in range(int(n)):
            t = int(_hash(i, j, k, seed) * 6) % 6
            while tint < 0 and t in (used.get((i, j, k - 1)), used.get((i, j - 1, k))):
                t = (t + 1) % 6
            used[i, j, k] = t
            mat = mats[t if tint < 0 else int(tint) % 6]
            x, y, z = (i - (bays - 1) / 2) * px, (j - (rows - 1) / 2) * py, k * H
            m.box((Lc - 0.16, W - 0.14, H - 0.1), at=(x, y, z + 0.05), origin='b', mat=mat)
            front = full.get((i + 1, j), 0) <= k
            if front:                                       # +X end: frame around a corrugated wall or the cooling unit
                xf = x + Lc / 2
                for s in (-1, 1):
                    m.box((0.17, 0.15, H - 0.004), at=(xf - 0.085, y + s * (W / 2 - 0.075), z), origin='b', mat=mat)
                for h, d in ((0.0, 0.17), (H - 0.134, 0.13)):
                    m.box((0.17, W - 0.2, d), at=(xf - 0.085, y, z + h), origin='b', mat=mat)
                if reefer:
                    m.box((0.1, W - 0.3, H - 0.3), at=(xf - 0.1, y, z + 0.17), origin='b', mat="white")
                    m.box((0.06, W - 0.6, 0.85), at=(xf - 0.05, y, z + H - 1.15), origin='b', mat="roof")
                    m.cyl(0.36, 0.05, axis='X', at=(xf - 0.02, y + 0.4, z + H - 0.72), segs=10, mat="white")
                    m.box((0.06, 0.8, 0.85), at=(xf - 0.05, y - 0.52, z + 0.45), origin='b', mat="roof")
                    m.box((0.06, 0.7, 0.5), at=(xf - 0.05, y + 0.5, z + 0.8), origin='b', mat="trim")
                else:
                    v, f = [], []
                    for q in range(15):
                        v += [(xf - (0.075 if q % 2 else 0.012), y + (q / 7 - 1) * (W / 2 - 0.15), z + h) for h in (0.15, H - 0.12)]
                        if q:
                            f.append((2 * q - 2, 2 * q, 2 * q + 1, 2 * q - 1))
                    m.raw(v, f, mat=mat)
            if k == n - 1 and not reefer:                   # roof corrugation
                c = round(Lc / 0.9)
                for q in range(c):
                    m.box((0.4, W - 0.5, 0.035), at=(x + ((q + 0.5) / c - 0.5) * (Lc - 0.5), y, z + H - 0.05), origin='b', mat=mat)
            for s in (-1, 1):                               # end frames, side rails
                if s < 0 or not front:
                    m.box((0.17, W, H - 0.004), at=(x + s * (Lc / 2 - 0.085), y, z), origin='b', mat=mat)
                open_side = full.get((i, j + s), 0) <= k
                if open_side and reefer:
                    m.box((Lc - 0.3, 0.06, H - 0.02), at=(x, y + s * (W / 2 - 0.045), z + 0.01), origin='b', mat=mat)
                elif open_side:
                    c = max(4, round(Lc / 0.55))
                    v, f = [], []
                    for q in range(2 * c + 1):
                        o = W / 2 - (0.062 if q % 2 else 0.008)
                        v += [(x + (q / c - 1) * (Lc / 2 - 0.17), y + s * o, z + h) for h in (0.15, H - 0.12)]
                        if q:
                            f.append((2 * q - 2, 2 * q, 2 * q + 1, 2 * q - 1))
                    m.raw(v, f, mat=mat)
                    for h, d in ((0.0, 0.16), (H - 0.13, 0.126)):
                        m.box((Lc - 0.3, 0.06, d), at=(x, y + s * (W / 2 - 0.032), z + h), origin='b', mat=mat)
            for s in (-1, 1):                               # locking bars and the split between the doors
                for d in (0.28, 0.85):
                    m.box((0.05, 0.05, H - 0.3), at=(x - Lc / 2 - 0.01, y + s * d, z + 0.15), origin='b', mat="roof")
            m.box((0.03, 0.05, H - 0.3), at=(x - Lc / 2, y, z + 0.15), origin='b', mat="roof")
            for sx in (-1, 1):                              # corner castings
                for sy in (-1, 1):
                    for h in (0, H - 0.13):
                        if h == 0 or k == n - 1:
                            m.box((0.2, 0.18, 0.13), at=(x + sx * (Lc / 2 - 0.09), y + sy * (W / 2 - 0.08), z + h), origin='b', mat="roof")
    b.commit("stack", m)
    b.socket("top", at=(0, 0, tiers * H))
