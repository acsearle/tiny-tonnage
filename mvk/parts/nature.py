"""Trees, bushes, flowers, grass and rocks (P.Nature.*).

Seen from a drone at 0.1 m per pixel and placed by the hundred, so everything is a few chunky faceted masses with a
clear silhouette and two or three colour blocks: trees 80-360 triangles, bushes about 100, single rocks 40.  Every mass is a
closed shell (the exporter culls back faces).

Conventions: origin on the ground at the trunk / centre of the patch; trunks, tufts and rocks go 0.3-0.6 m below ground
so that they sit well on slopes.  `seed` changes the shape, never the kind; `size` is a uniform scale.  No sockets.
Materials: 'leaf' in the shade and 'leaf2' where the light falls; 'bark', 'white' (birch), 'rock' (gum) for trunks.
"""
import random
from math import sin, cos, pi, sqrt
import bmesh
from mathutils import Vector, Matrix
from mvk.core import part

GOLDEN = pi * (3 - sqrt(5))


# ----------------------------------------------------------------------------------------------
# shapes
# ----------------------------------------------------------------------------------------------
def _hull(pts):
    """Convex hull of points: triangles as index triples."""
    bm = bmesh.new()
    for i, p in enumerate(pts):
        bm.verts.new(p).index = i
    bm.verts.index_update()
    bmesh.ops.convex_hull(bm, input=bm.verts)
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return faces


def _ball(n, rng):
    """n points spread evenly over the unit sphere, turned at random."""
    turn = rng.uniform(0, 2 * pi)
    out = []
    for i in range(n):
        z = 1 - (2 * i + 1) / n
        r = sqrt(1 - z * z)
        out.append(Vector((r * cos(i * GOLDEN + turn), r * sin(i * GOLDEN + turn), z)))
    return out


def _lump(m, rng, at, size, n=16, mat="leaf", top=None, line=0.35, rough=0.13, under=0.7):
    """Faceted foliage mass of 2n-4 triangles, half axes `size`, underside flattened by `under`.  Facets above `line`
    (-1 .. 1, ragged) take the material `top`."""
    unit = _ball(n, rng)
    faces = _hull(unit)
    at, (sx, sy, sz) = Vector(at), size
    pts = []
    for p in unit:
        k = 1 + rng.uniform(-rough, rough)
        pts.append(at + Vector((p.x * sx * k, p.y * sy * k, p.z * sz * k * (under if p.z < 0 else 1))))
    lit = [f for f in faces if top and sum(unit[i].z for i in f) / 3 > line]
    m.raw(pts, [f for f in faces if f not in lit], mat=mat)
    if lit:
        # share the vertices: the mass stays one closed shell
        base = len(m.verts) - len(pts)
        m.faces.extend((tuple(base + i for i in f), top, False) for f in lit)
    return m


def _limb(m, pts, radii, mat="bark", segs=6, turn=0.0):
    """Trunk or branch through points; the ends are left open (they are buried)."""
    pts = [Vector(p) for p in pts]
    rings = []
    for i, (p, r) in enumerate(zip(pts, radii)):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = d.cross(Vector((0, 1, 0))).normalized()
        up = side.cross(d)
        rings.append([p + side * (r * cos(turn + 2 * pi * k / segs)) + up * (r * sin(turn + 2 * pi * k / segs))
                      for k in range(segs)])
    return m.loft(rings, mat=mat, caps=False)


def _spindle(m, rng, at, rows, top, n=7, mat="leaf", tip=None, rough=0.1):
    """Upright pointed mass from `at`: rows [(z, r)] of n points, each turned half a step, tip at height `top`; the
    facets above the last row take the material `tip`.  2n * len(rows) triangles."""
    x, y, z0 = at
    v = []
    for i, (z, r) in enumerate(rows):
        t = 2 * pi * 0.5 * i / n + rng.uniform(-0.15, 0.15)
        for k in range(n):
            q = r * rng.uniform(1 - rough, 1 + rough)
            v.append((x + q * cos(t + 2 * pi * k / n), y + q * sin(t + 2 * pi * k / n), z0 + z + r * rng.uniform(-rough, rough)))
    e = len(v)
    v += [(x, y, z0 + rows[0][0] - 0.1), (x, y, z0 + top)]
    f = [(e, (k + 1) % n, k) for k in range(n)]
    for i in range(len(rows) - 1):
        for k in range(n):
            a, c = i * n + k, i * n + (k + 1) % n
            f += [(a, c, a + n), (c, c + n, a + n)]
    m.raw(v, f, mat=mat)
    base = len(m.verts) - len(v)
    m.faces.extend(((base + e - n + k, base + e - n + (k + 1) % n, base + e + 1), tip or mat, False) for k in range(n))
    return m


def _skirt(m, rng, z, r, h, droop, n=5, mat="leaf", x=0.0, y=0.0):
    """One tier of a conifer: a star-shaped cone, n points, tip at z + h; 4n triangles."""
    a0 = rng.uniform(0, 2 * pi)
    v = [(x, y, z + h), (x, y, z + h * 0.18)]
    for k in range(2 * n):
        a = a0 + pi * k / n + rng.uniform(-0.1, 0.1)
        out = k % 2 == 0
        rr = r * (rng.uniform(0.92, 1.08) if out else 0.66)
        v.append((x + rr * cos(a), y + rr * sin(a), z - (droop if out else -droop * 0.3)))
    f = []
    for k in range(2 * n):
        i, j = 2 + k, 2 + (k + 1) % (2 * n)
        f += [(0, i, j), (1, j, i)]
    return m.raw(v, f, mat=mat)


def _blade(m, at, h, w, lean, mat="leaf", yaw=0.0):
    """Grass blade: a three-sided spike from 0.2 m below ground, tip moved by `lean` (x, y)."""
    x, y = at
    v = [(x + w * cos(yaw + 2 * pi * k / 3), y + w * sin(yaw + 2 * pi * k / 3), -0.2) for k in range(3)]
    return m.raw(v + [(x + lean[0], y + lean[1], h)], [(0, 1, 3), (1, 2, 3), (2, 0, 3)], mat=mat)


def _tuft(m, rng, at, h, r, n, mats=("leaf2", "leaf", "leaf2")):
    """n blades fanning out of one spot."""
    for k in range(n):
        a = 2 * pi * k / n + rng.uniform(-0.4, 0.4)
        s = rng.uniform(0.15, 0.4) * r
        o = rng.uniform(0.7, 1.6) * r
        _blade(m, (at[0] + s * cos(a), at[1] + s * sin(a)), h * rng.uniform(0.7, 1.05), 0.12 + 0.08 * h,
               (o * cos(a), o * sin(a)), mats[k % len(mats)], a)
    return m


def _bloom(m, at, r, mat):
    """Flower head: a flat gem of 8 triangles."""
    x, y, z = at
    v = [(x + r, y, z), (x, y + r, z), (x - r, y, z), (x, y - r, z), (x, y, z + r * 0.7), (x, y, z - r * 0.7)]
    return m.raw(v, [f for i in range(4) for f in ((i, (i + 1) % 4, 4), ((i + 1) % 4, i, 5))], mat=mat)


def _stone(m, rng, at, size, n=13, rot=(0, 0, 0), flat=0.75, mat="rock"):
    """Boulder: hull of a buried foot, an uneven shoulder and a small worn top from `flat` of its height; half axes
    `size`, broadest at the ground point `at`."""
    turn, pts = rng.uniform(0, 2 * pi), []
    k = max(5, n // 2 - 1)
    for c, r0, r1, z0, z1, off in ((k, 0.9, 1.08, -0.62, -0.5, 0.0), (k, 0.74, 1.04, 0.2, 0.62, 0.5), (n - 2 * k, 0.3, 0.58, flat, flat + 0.25, 0.2)):
        for i in range(c):
            a, q = turn + 2 * pi * (i + off + rng.uniform(-0.28, 0.28)) / c, rng.uniform(r0, r1)
            pts.append(Vector((size[0] * q * cos(a), size[1] * q * sin(a), size[2] * rng.uniform(z0, z1))))
    faces = _hull(pts)
    used = sorted({i for f in faces for i in f})
    new = {i: j for j, i in enumerate(used)}
    return m.raw([pts[i] for i in used], [tuple(new[i] for i in f) for f in faces], at=at, rot=rot, mat=mat)


def _spot(rng, r):
    """Random point in a disc."""
    a, q = rng.uniform(0, 2 * pi), r * sqrt(rng.random())
    return q * cos(a), q * sin(a)


def _finish(b, m, size):
    if size != 1.0:
        m.verts = [v * size for v in m.verts]
    b.commit("mesh", m)


# ----------------------------------------------------------------------------------------------
# broadleaved trees
# ----------------------------------------------------------------------------------------------
def _round_tree(m, rng, h, spread, clear, lumps=5, mat="leaf", top="leaf2", bark="bark", r=0.26, ring=()):
    """Trunk with a crown of one big mass, a ring of smaller ones low down and a lit one on top.  `ring`: (mat, top) of
    the masses in the ring, in turn."""
    lean = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0))
    ch = h - clear
    mid = lean + Vector((0, 0, clear + ch * 0.5))
    _limb(m, [(0, 0, -0.5), (0, 0, 0.5), lean * 0.6 + Vector((0, 0, clear)), mid], [r * 1.6, r, r * 0.8, r * 0.4], bark)
    _lump(m, rng, mid, (spread * 0.36, spread * 0.36, ch * 0.42), 20, mat, top, 0.45)
    a0 = rng.uniform(0, 2 * pi)
    for k in range(lumps):
        a = a0 + 2 * pi * k / lumps + rng.uniform(-0.25, 0.25)
        q = spread * rng.uniform(0.24, 0.31)
        s = spread * rng.uniform(0.20, 0.26)
        z = clear + ch * rng.uniform(0.2, 0.45)
        _lump(m, rng, lean + Vector((q * cos(a), q * sin(a), z)), (s, s, s * 0.85), 14,
              *(ring[k % len(ring)] if ring else (mat, top)), 0.0 if ring else 0.5)
    a = rng.uniform(0, 2 * pi)
    q = spread * 0.09
    _lump(m, rng, lean + Vector((q * cos(a), q * sin(a), clear + ch * 0.77)), (spread * 0.25, spread * 0.25, ch * 0.23), 14,
          mat, top, -0.1)


@part("Nature.Broadleaf", show=[dict(seed=1), dict(seed=2), dict(seed=3), dict(seed=4)])
def broadleaf(b, seed=1, size=1.0):
    """Round-crowned park or field tree, 9-11 m tall and 7-8 m wide at size 1; size 0.65 is a young one.
    ORIGIN: foot of the trunk.  ~230 tris."""
    rng = random.Random(100 + seed)
    m = b.buf()
    _round_tree(m, rng, rng.uniform(9.0, 11.0), rng.uniform(7.0, 8.2), rng.uniform(1.9, 2.5), 5)
    _finish(b, m, size)


@part("Nature.Oak", show=[dict(seed=1), dict(seed=2)])
def oak(b, seed=1, size=1.0):
    """Spreading old tree: short thick trunk, forked limbs, broad low crown; 11 m tall, 15 m wide.
    ORIGIN: foot of the trunk.  ~340 tris."""
    rng = random.Random(200 + seed)
    m = b.buf()
    _limb(m, [(0, 0, -0.6), (0, 0, 0.5), (0.1, 0, 2.6), (0, 0, 5.5)], [1.05, 0.62, 0.55, 0.3], segs=7)
    a0 = rng.uniform(0, 2 * pi)
    for k in range(6):
        a = a0 + 2 * pi * k / 6 + rng.uniform(-0.2, 0.2)
        q = rng.uniform(4.0, 4.9)
        z = rng.uniform(4.6, 5.8)
        if k % 2 == 0:
            _limb(m, [(0, 0, 2.0), (q * 0.45 * cos(a), q * 0.45 * sin(a), 3.6), (q * cos(a), q * sin(a), z)],
                  [0.36, 0.27, 0.15], segs=4)
        s = rng.uniform(2.3, 2.9)
        _lump(m, rng, (q * cos(a), q * sin(a), z), (s, s, s * 0.72), 14, "leaf", "leaf2", 0.5)
    _lump(m, rng, (0, 0, 7.0), (4.3, 4.3, 3.0), 20, "leaf", "leaf2", 0.6)
    for k in range(2):
        a = a0 + 0.6 + pi * k
        _lump(m, rng, (1.8 * cos(a), 1.8 * sin(a), 9.0), (2.4, 2.4, 1.7), 14, "leaf", "leaf2", 0.1)
    _finish(b, m, size)


@part("Nature.Birch", show=[dict(seed=1), dict(seed=2), dict(seed=3, stems=3)])
def birch(b, seed=1, stems=1, size=1.0):
    """Birch: slim white trunk with dark bands, light airy crown of upright masses; 11 m.  stems=3: a clump.
    ORIGIN: foot of the trunk.  160 tris (3 stems 360)."""
    rng = random.Random(300 + seed)
    m = b.buf()
    a0 = rng.uniform(0, 2 * pi)
    for i in range(int(stems)):
        many = stems > 1
        a = a0 + 2 * pi * i / stems
        d = Vector((cos(a), sin(a), 0)) if many else Vector((0, 0, 0))
        h = rng.uniform(9.0, 10.5) * (1.0 - 0.13 * i)
        foot, head = d * 0.35, d * 1.7 + Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), h * 0.82))
        at = lambda t: foot.lerp(head, t)
        cut = [0.0, 0.17, 0.2, 0.34, 0.37, 1.0]
        rad = lambda t: 0.19 - 0.13 * t
        _limb(m, [foot - Vector((0, 0, 0.5)), at(0.0)], [0.27, 0.2], "white", 5)
        for k in range(5):
            _limb(m, [at(cut[k]), at(cut[k + 1])], [rad(cut[k]), rad(cut[k + 1])], "dark" if k % 2 else "white", 5)
        masses = [(0.72, 1.3, 1.9, 0.25), (0.53, 1.15, 1.4, 0.45), (0.92, 0.85, 1.4, 0.0)] if many else \
                 [(0.67, 1.25, 2.5, 0.0), (0.45, 1.1, 1.25, 0.6), (0.52, 1.15, 1.35, 0.7), (0.68, 1.05, 1.35, 0.7), (0.93, 0.8, 1.5, 0.0)]
        for k, (t, r, z, off) in enumerate(masses):
            g = a + 2.3 * k
            _lump(m, rng, at(t) + Vector((off * cos(g), off * sin(g), 0)), (r, r, z), 12, "leaf", "leaf2", -0.1 if k % 2 else 0.3)
    _finish(b, m, size)


@part("Nature.Poplar", show=[dict(seed=1), dict(seed=2), dict(seed=1, kind="cypress")])
def poplar(b, seed=1, kind="poplar", size=1.0):
    """Column tree for avenues and windbreaks.  kind 'poplar': feathered, 16 m x 3.4 m; 'cypress': one dark, smooth
    spindle, 12 m x 2.4 m.  ORIGIN: foot of the trunk.  ~170 / ~90 tris."""
    rng = random.Random(400 + seed)
    m = b.buf()
    if kind == "cypress":
        _limb(m, [(0, 0, -0.5), (0, 0, 1.2)], [0.3, 0.2])
        _spindle(m, rng, (0, 0, 0), [(0.7, 0.45), (1.9, 1.0), (4.2, 1.2), (7.2, 1.0), (10.0, 0.52)], 12.0)
    else:
        _limb(m, [(0, 0, -0.5), (0, 0, 0.4), (0, 0, 3.0)], [0.5, 0.3, 0.22])
        _spindle(m, rng, (0, 0, 0), [(1.9, 0.6), (4.0, 1.15), (8.5, 1.3), (12.5, 0.85)], 16.0, 6, tip="leaf2")
        a0 = rng.uniform(0, 2 * pi)
        for k in range(5):
            a = a0 + 2 * pi * k * 0.4 + rng.uniform(-0.2, 0.2)
            _spindle(m, rng, (0.85 * cos(a), 0.85 * sin(a), 1.7 + 1.5 * k), [(0.0, 0.35), (1.6, 0.8 - 0.05 * k)], 5.4, 5, tip="leaf2")
    _finish(b, m, size)


@part("Nature.Young", show=[dict(seed=1), dict(seed=2)])
def young(b, seed=1, size=1.0):
    """Newly planted street tree, 4 m, tied to a timber stake, in a mulched ring.  ORIGIN: foot.  ~110 tris."""
    rng = random.Random(500 + seed)
    m = b.buf()
    m.cyl(0.62, 0.36, 'Z', at=(0, 0, -0.1), r2=0.42, mat="bark", segs=8, smooth=False)
    _limb(m, [(0, 0, 0), (0, 0, 2.4)], [0.07, 0.05], segs=4)
    m.box((0.09, 0.09, 2.0), at=(0.26, 0, 0), origin='b', mat="timber")
    m.box((0.36, 0.05, 0.09), at=(0.12, 0, 1.75), mat="dark")
    _lump(m, rng, (0, 0, 2.6), (0.95, 0.95, 1.0), 14, "leaf", "leaf2", 0.3)
    _lump(m, rng, (rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 3.35), (0.65, 0.65, 0.75), 11, "leaf2")
    _finish(b, m, size)


@part("Nature.Gum", show=[dict(seed=1), dict(seed=2), dict(seed=3)])
def gum(b, seed=1, size=1.0):
    """Eucalyptus: pale smooth trunk forking into bare limbs, each with its own cloud of leaves; 14 m tall,
    10 m wide.  ORIGIN: foot of the trunk.  ~280 tris."""
    rng = random.Random(600 + seed)
    m = b.buf()
    bend = Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 0))
    fork = bend + Vector((0, 0, rng.uniform(4.6, 5.8)))
    _limb(m, [(0, 0, -0.5), (0, 0, 0.6), fork], [0.62, 0.4, 0.33], "white")
    a0 = rng.uniform(0, 2 * pi)
    n = 4
    for k in range(n):
        a = a0 + 2 * pi * k / n + rng.uniform(-0.3, 0.3)
        q, z = (rng.uniform(2.7, 3.4), rng.uniform(8.2, 9.8)) if k else (0.8, 11.9)
        end = Vector((q * cos(a), q * sin(a), z)) + bend
        knee = fork.lerp(end, 0.5) + Vector((0.3 * cos(a), 0.3 * sin(a), -0.4))
        _limb(m, [fork - Vector((0, 0, 0.3)), knee, end], [0.26, 0.18, 0.1], "white", 4)
        s = rng.uniform(2.2, 2.6)
        _lump(m, rng, end + Vector((0, 0, 0.3)), (s, s, s * 0.8), 14, "leaf", "leaf2", 0.45, 0.14, 0.65)
        c = a + rng.uniform(1.2, 1.8)
        _lump(m, rng, end + Vector((1.7 * cos(c), 1.7 * sin(c), -1.0)), (s * 0.75, s * 0.75, s * 0.55), 12,
              "leaf", "leaf2", 0.5, 0.16, 0.6)
    _finish(b, m, size)


@part("Nature.Palm", show=[dict(seed=1), dict(seed=2), dict(seed=3, size=0.7)])
def palm(b, seed=1, size=1.0):
    """Coconut palm: curved ringed trunk, crown of arching fronds; 9 m tall, 6.5 m wide.  ORIGIN: foot.  ~290 tris."""
    rng = random.Random(700 + seed)
    m = b.buf()
    a = rng.uniform(0, 2 * pi)
    lean = rng.uniform(0.7, 1.6)
    way = Vector((cos(a), sin(a), 0))
    at = lambda t: way * lean * t * t + Vector((0, 0, 8.0 * t))
    _limb(m, [(0, 0, -0.5), (0, 0, 0.3), at(0.33), at(0.66), at(1.0)], [0.45, 0.27, 0.2, 0.17, 0.17], "bark")
    head = at(1.0)
    _lump(m, rng, head + Vector((0, 0, 0.05)), (0.42, 0.42, 0.45), 8, "leaf2")
    n = 11
    for k in range(n):
        g = 2 * pi * k * 0.382 + rng.uniform(-0.12, 0.12)
        rise = 1.0 - k / n                               # the first are young and upright, the last hang
        L = rng.uniform(3.0, 3.5)
        d, side = Vector((cos(g), sin(g), 0)), Vector((-sin(g), cos(g), 0))
        spine = [(0.1, 0.1), (0.36, 0.3 + 0.75 * rise), (0.74, -0.25 + 1.25 * rise), (1.0, -1.7 + 1.9 * rise)]
        rings = []
        for (t, z), w in zip(spine, (0.12, 0.5, 0.42, 0.04)):
            p = head + d * (L * t) + Vector((0, 0, z))
            rings.append([p + Vector((0, 0, 0.1)), p + side * w - Vector((0, 0, w * 0.55)), p - side * w - Vector((0, 0, w * 0.55))])
        m.loft(rings, mat="leaf2" if rise > 0.62 else "leaf")
    _finish(b, m, size)


@part("Nature.Blossom", show=[dict(seed=1), dict(seed=2), dict(seed=3, color="white")])
def blossom(b, seed=1, color="flower", size=1.0):
    """Flowering cherry or apple: low forked trunk, wide crown in full bloom with a little green; 5.5 m tall, 6.5 m wide.
    color 'flower' (pink) or 'white'.  ORIGIN: foot of the trunk.  ~230 tris."""
    rng = random.Random(800 + seed)
    m = b.buf()
    _limb(m, [(0, 0, -0.4), (0, 0, 0.3), (0, 0, 1.3)], [0.36, 0.2, 0.17])
    a0 = rng.uniform(0, 2 * pi)
    for k in range(5):
        a = a0 + 2 * pi * k / 5 + rng.uniform(-0.2, 0.2)
        q, z = rng.uniform(1.6, 2.0), rng.uniform(2.6, 3.3)
        if k < 4:
            _limb(m, [(0, 0, 1.0), (q * cos(a), q * sin(a), z)], [0.14, 0.07], segs=4)
        s = rng.uniform(1.1, 1.4)
        _lump(m, rng, (q * cos(a), q * sin(a), z), (s, s, s * 0.75), 13, "leaf2" if k % 2 == 0 else color, color, -0.05)
    _lump(m, rng, (0, 0, 3.8), (1.9, 1.9, 1.3), 16, color)
    a = a0 + 0.6
    _lump(m, rng, (0.7 * cos(a), 0.7 * sin(a), 4.6), (1.05, 1.05, 0.8), 11, color)
    _lump(m, rng, (-1.2 * cos(a), -1.2 * sin(a), 4.2), (0.8, 0.8, 0.7), 10, color)
    _finish(b, m, size)


@part("Nature.Autumn", show=[dict(seed=1), dict(seed=2, color="hivis"), dict(seed=3, color="red")])
def autumn(b, seed=1, color="accent", size=1.0):
    """Tree in autumn colour, 8-9 m: gold ('accent'), orange ('hivis') or maple red ('red'), lighter or warmer here and
    there and still green low down.  ORIGIN: foot of the trunk.  ~230 tris."""
    rng = random.Random(900 + seed)
    m = b.buf()
    top = {"accent": "accent", "hivis": "accent", "red": "hivis"}.get(color, color)
    warm = {"accent": "hivis", "hivis": "red", "red": "hivis"}.get(color, color)
    _round_tree(m, rng, rng.uniform(8.0, 9.0), rng.uniform(6.2, 7.0), 1.9, 5, mat=color, top=top,
                ring=((color, color), ("leaf2", color), (warm, color), (color, top), ("leaf2", color)))
    _finish(b, m, size)


# ----------------------------------------------------------------------------------------------
# conifers
# ----------------------------------------------------------------------------------------------
@part("Nature.Pine", show=[dict(seed=1), dict(seed=2), dict(seed=3)])
def pine(b, seed=1, size=1.0):
    """Old pine: tall bare, slightly crooked trunk with flat clouds of needles at the top; 13 m tall, 7 m wide.
    ORIGIN: foot of the trunk.  ~210 tris."""
    rng = random.Random(1000 + seed)
    m = b.buf()
    bend = [Vector((rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), z)) for z in (4.5, 8.2, 11.2)]
    _limb(m, [(0, 0, -0.5), (0, 0, 0.5), *bend], [0.55, 0.36, 0.29, 0.22, 0.12])
    a = rng.uniform(0, 2 * pi)
    for z, q, s in ((7.0, 2.1, 1.6), (8.3, 1.9, 1.9), (9.6, 1.6, 2.1), (10.4, 1.3, 1.8)):
        a += 2.2 + rng.uniform(-0.3, 0.3)
        i = 0 if z < 8 else 1
        c = bend[i].lerp(bend[i + 1], (z - bend[i].z) / (bend[i + 1].z - bend[i].z))
        p = c + Vector((q * cos(a), q * sin(a), 0))
        _limb(m, [c - Vector((0, 0, 0.9)), p], [0.15, 0.08], segs=4)
        _lump(m, rng, p, (s, s, s * 0.5), 13, "leaf", "leaf2", 0.6, 0.14, 0.5)
    _lump(m, rng, bend[2] + Vector((0, 0, 0.6)), (2.1, 2.1, 1.3), 15, "leaf", "leaf2", 0.5, 0.14, 0.5)
    _finish(b, m, size)


@part("Nature.Spruce", show=[dict(seed=1), dict(seed=2), dict(seed=3, size=0.6)])
def spruce(b, seed=1, size=1.0):
    """Spruce or fir: tiers of drooping branches down to the ground; 13-15 m tall, 5.5 m wide.  size 0.4 is a
    Christmas tree.  ORIGIN: foot of the trunk.  ~160 tris."""
    rng = random.Random(1100 + seed)
    m = b.buf()
    H, R, n = rng.uniform(13.0, 15.0), rng.uniform(2.6, 3.0), 7
    _limb(m, [(0, 0, -0.5), (0, 0, 2.6)], [0.42, 0.24])
    for k in range(n):
        t = k / n
        z = 1.3 + (H - 1.3) * (t ** 0.93) * 0.96
        r = R * (1 - t) ** 0.85 + 0.12
        h = min(H - z, (H / n) * 1.75)
        _skirt(m, rng, z, r, h, 0.22 + 0.18 * r, 6 if k < 3 else 5, "leaf" if k < 5 else "leaf2")
    _finish(b, m, size)


@part("Nature.PlantationPine", show=[dict(seed=1), dict(seed=2)])
def plantation_pine(b, seed=1, size=1.0):
    """Forestry pine: dead-straight pole, pruned to half its height, narrow pointed crown; 18 m tall, 3.6 m wide.
    Plant in rows 3-4 m apart.  ORIGIN: foot of the trunk.  ~150 tris."""
    rng = random.Random(1200 + seed)
    m = b.buf()
    _limb(m, [(0, 0, -0.5), (0, 0, 0.4), (0, 0, 15.0)], [0.36, 0.24, 0.1])
    for k, (z, r, h) in enumerate(((7.6, 1.6, 3.4), (9.6, 1.75, 3.4), (11.6, 1.5, 3.2), (13.5, 1.15, 2.9), (15.4, 0.75, 2.7))):
        _skirt(m, rng, z, r * rng.uniform(0.94, 1.06), h, -0.25, 5, "leaf2" if k == 4 else "leaf")
    _finish(b, m, size)


# ----------------------------------------------------------------------------------------------
# bushes, hedges, flowers, grass
# ----------------------------------------------------------------------------------------------
@part("Nature.Bush", show=[dict(seed=1), dict(seed=2), dict(seed=3, size=0.6)])
def bush(b, seed=1, size=1.0):
    """Round shrub of five masses, 1.6 m tall, 2.6 m wide.  ORIGIN: centre on the ground.  ~85 tris."""
    rng = random.Random(1300 + seed)
    m = b.buf()
    a = rng.uniform(0, 2 * pi)
    _lump(m, rng, (0, 0, 0.55), (0.85, 0.85, 1.0), 13, "leaf", "leaf2", 0.3, 0.1)
    for k in range(4):
        s = (0.72, 0.56, 0.66, 0.5)[k] * rng.uniform(0.93, 1.07)
        _lump(m, rng, (0.68 * cos(a), 0.68 * sin(a), s * 0.6), (s, s, s * 0.95), 10, "leaf", "leaf2", 0.0 if k == 1 else 0.4, 0.09)
        a += 2 * pi / 4 + rng.uniform(-0.25, 0.25)
    _finish(b, m, size)


@part("Nature.FloweringBush", show=[dict(seed=1), dict(seed=2, color="white"), dict(seed=3, color="accent")])
def flowering_bush(b, seed=1, color="flower", size=1.0):
    """Rhododendron or gorse: a round shrub covered in domes of blossom; 1.5 m tall, 2.2 m wide.
    color: 'flower', 'white', 'accent'.  ORIGIN: centre on the ground.  ~100 tris."""
    rng = random.Random(1400 + seed)
    m = b.buf()
    _lump(m, rng, (0, 0, 0.5), (1.0, 1.0, 0.95), 13, "leaf", rough=0.06, under=0.8)
    a = rng.uniform(0, 2 * pi)
    _lump(m, rng, (0.6 * cos(a), 0.6 * sin(a), 0.35), (0.68, 0.68, 0.68), 9, "leaf2", rough=0.06, under=0.8)
    for p in [q for q in _ball(14, rng) if q.z > 0.0]:  # domes of blossom sitting in the green
        s = rng.uniform(0.32, 0.44)
        _lump(m, rng, (p.x * 0.8, p.y * 0.8, 0.45 + p.z * 0.78), (s, s, s * 0.85), 7, color, rough=0.12)
    _finish(b, m, size)


@part("Nature.Hedge", show=[dict(seed=1), dict(seed=2, length=2.0)])
def hedge(b, seed=1, length=4.0, height=1.5):
    """Clipped hedge along X, 1.1 m thick, slightly uneven, lighter on top.  The ends have the same section whatever
    the seed: lay them end to end every `length`.  ORIGIN: centre on the ground.  ~60 tris."""
    rng = random.Random(1500 + seed)
    m = b.buf()
    L, H = float(length), float(height)
    sec = [(-0.5, -0.4), (-0.58, 0.45), (-0.5, H - 0.16), (-0.3, H), (0.3, H), (0.5, H - 0.16), (0.58, 0.45), (0.5, -0.4)]
    n = max(1, int(round(L / 0.9)))
    rings = []
    for i in range(n + 1):
        j = 0.0 if i in (0, n) else 0.09
        rings.append([(-L / 2 + L * i / n + rng.uniform(-j, j), y + rng.uniform(-j, j), z + (rng.uniform(-j, j) if z > 0 else 0))
                      for y, z in sec])
    v = [p for r in rings for p in r]
    k = len(sec)
    side, lit = [], []
    for i in range(n):
        for s in range(k - 1):                           # no underside
            a, c = i * k + s, i * k + s + 1
            q = [(a, c, a + k), (c, c + k, a + k)] if (i + s) % 2 else [(a, c, c + k), (a, c + k, a + k)]
            (lit if s == 3 else side).extend(q)
    ends = [tuple(range(k)), tuple(n * k + s for s in reversed(range(k)))]
    m.raw(v, side + ends, mat="leaf")
    m.faces.extend((f, "leaf2", False) for f in lit)
    b.commit("mesh", m)


@part("Nature.Reeds", show=[dict(seed=1), dict(seed=2)])
def reeds(b, seed=1, size=1.0):
    """Bulrushes for the water's edge: a 2.4 m clump of upright blades with brown heads, 1.4-2 m tall.
    ORIGIN: centre, at ground or water level.  ~170 tris."""
    rng = random.Random(1600 + seed)
    m = b.buf()
    for k in range(26):
        x, y = _spot(rng, 1.1)
        h = rng.uniform(1.0, 1.8) * (1.1 - 0.25 * sqrt(x * x + y * y))
        _blade(m, (x, y), h, 0.085, (0.1 * x + rng.uniform(-0.2, 0.2), 0.1 * y + rng.uniform(-0.2, 0.2)),
               "leaf2" if k % 3 == 0 else "leaf", rng.uniform(0, 2))
    for k in range(5):
        x, y = _spot(rng, 0.85)
        h = rng.uniform(1.65, 2.05)
        _limb(m, [(x, y, -0.2), (x, y, h)], [0.025, 0.025], "leaf2", 3)
        m.tube((x, y, h - 0.28), (x, y, h + 0.08), 0.06, mat="bark", segs=5, r2=0.045, smooth=False)
    _finish(b, m, size)


@part("Nature.Grass", show=[dict(seed=1), dict(seed=2), dict(seed=3)])
def grass(b, seed=1, size=1.0):
    """Group of five long-grass tufts, 0.4-0.8 m tall, over about 2 m.  ORIGIN: centre on the ground.  ~95 tris."""
    rng = random.Random(1700 + seed)
    m = b.buf()
    a = rng.uniform(0, 2 * pi)
    for k in range(5):
        q = 0.0 if k == 0 else rng.uniform(0.55, 0.95)
        _tuft(m, rng, (q * cos(a), q * sin(a)), 0.8 if k == 0 else rng.uniform(0.4, 0.65), 0.45 if k == 0 else 0.32,
              8 if k == 0 else 6)
        a += 2 * pi / 4 + rng.uniform(-0.3, 0.3)
    _finish(b, m, size)


@part("Nature.Flowers", show=[dict(seed=1), dict(seed=2, colors="flower"), dict(seed=3, colors="accent")])
def flowers(b, seed=1, colors="mixed", size=1.0):
    """Flower bed: low cushions of green covered in blooms, 2.6 m across, 0.45 m tall.
    colors: 'mixed' or one of 'flower', 'white', 'accent', 'red'.  ORIGIN: centre on the ground.  ~240 tris."""
    rng = random.Random(1800 + seed)
    m = b.buf()
    pal = ["flower", "white", "accent"] if colors == "mixed" else [colors]
    a = rng.uniform(0, 2 * pi)
    for k in range(5):
        q = 0.0 if k == 0 else 0.78
        s = 0.62 if k == 0 else rng.uniform(0.45, 0.58)
        x, y = q * cos(a), q * sin(a)
        _lump(m, rng, (x, y, 0.08), (s * 1.12, s * 1.12, 0.26), 11, "leaf" if k % 2 else "leaf2", rough=0.05, under=1.2)
        for j in range(5 if k == 0 else 4):
            g = 2 * pi * j / 4 + a
            r = 0.0 if j == 4 else s * 0.6
            _bloom(m, (x + r * cos(g), y + r * sin(g), (0.38 if j == 4 else 0.31)), rng.uniform(0.15, 0.2), pal[k % len(pal)])
        a += 2 * pi / 4
    _finish(b, m, size)


@part("Nature.Meadow", show=[dict(seed=1), dict(seed=2)])
def meadow(b, seed=1, size=1.0):
    """Wild meadow: thin grass with poppies, daisies and buttercups standing in it, 5 m across, 0.3-0.6 m tall.
    Overlap several for a field.  ORIGIN: centre on the ground.  ~370 tris."""
    rng = random.Random(1900 + seed)
    m = b.buf()
    for k in range(12):
        r = 2.3 * sqrt((k + 0.4) / 12)
        a = k * GOLDEN + seed
        _tuft(m, rng, (r * cos(a), r * sin(a)), rng.uniform(0.3, 0.55), 0.34, 4)
    for k in range(18):                                  # flowers in drifts of one colour
        r = 2.4 * sqrt((k + 0.5) / 18)
        a = k * GOLDEN + 1.3 * seed + 2
        x, y, z = r * cos(a), r * sin(a), rng.uniform(0.3, 0.52)
        _blade(m, (x, y), z, 0.06, (0, 0), "leaf2")
        _bloom(m, (x, y, z), rng.uniform(0.14, 0.2), ("red", "white", "accent", "flower")[int((a % (2 * pi)) / (2 * pi) * 4)])
    _finish(b, m, size)


@part("Nature.LilyPads", show=[dict(seed=1), dict(seed=2)])
def lily_pads(b, seed=1, size=1.0):
    """Water lilies: floating round leaves with a few flowers, 3 m across.  ORIGIN: centre, at water level.  ~280 tris."""
    rng = random.Random(2000 + seed)
    m = b.buf()
    for k in range(9):
        r = 1.35 * sqrt((k + 0.4) / 9)
        a = k * GOLDEN + seed
        x, y, s, z = r * cos(a), r * sin(a), rng.uniform(0.26, 0.4), 0.05 + 0.012 * (k % 3)
        n = 6
        rim = [(x + s * cos(a + 0.3 + (2 * pi - 0.6) * i / n), y + s * sin(a + 0.3 + (2 * pi - 0.6) * i / n)) for i in range(n + 1)]
        m.extrude([(x, y), *rim], z + 0.06, 'XY', at=(0, 0, -0.06), center=False, mat="leaf2" if k % 3 == 1 else "leaf")
        if k in (1, 4, 8):
            _bloom(m, (x, y, z + 0.09), 0.22, "flower" if k == 4 else "white")
    _finish(b, m, size)


# ----------------------------------------------------------------------------------------------
# rocks and logs
# ----------------------------------------------------------------------------------------------
@part("Nature.Boulder", show=[dict(seed=1, size=0.6), dict(seed=2, size=1.3), dict(seed=3, size=2.4)])
def boulder(b, seed=1, size=1.3):
    """One boulder with a small stone beside it; `size` = roughly its width in metres (0.6, 1.3, 2.4).
    ORIGIN: centre on the ground, a third buried.  ~40 tris."""
    rng = random.Random(2100 + seed)
    m = b.buf()
    _stone(m, rng, (0, 0, 0), (0.55, 0.45, 0.42), 15, (rng.uniform(-8, 8), rng.uniform(-8, 8), rng.uniform(0, 360)))
    a = rng.uniform(0, 2 * pi)
    _stone(m, rng, (0.56 * cos(a), 0.56 * sin(a), 0), (0.2, 0.17, 0.16), 9, (0, 0, rng.uniform(0, 360)))
    _finish(b, m, size)


@part("Nature.RockCluster", show=[dict(seed=1), dict(seed=2)])
def rock_cluster(b, seed=1, size=1.0):
    """Six field stones of different sizes with grass between them, 3.5 m across, 1 m tall.
    ORIGIN: centre on the ground.  ~150 tris."""
    rng = random.Random(2200 + seed)
    m = b.buf()
    a = rng.uniform(0, 2 * pi)
    for k, (q, s) in enumerate(((0.2, 1.0), (1.05, 0.65), (1.1, 0.5), (1.2, 0.42), (1.35, 0.3), (1.45, 0.24))):
        _stone(m, rng, (q * cos(a), q * sin(a), 0), (s, s * 0.82, s * 0.75), 14 if k < 3 else 10, (0, 0, rng.uniform(0, 360)))
        a += 2.4 + rng.uniform(-0.2, 0.2)
    for k in range(3):
        g = a + 0.7 + 2.1 * k
        _tuft(m, rng, (1.25 * cos(g), 1.25 * sin(g)), 0.5, 0.25, 5)
    _finish(b, m, size)


@part("Nature.Outcrop", show=[dict(seed=1), dict(seed=2)])
def outcrop(b, seed=1, size=1.0):
    """Rock outcrop: tilted beds of stone breaking out of the turf, green on the ledges; 9.5 x 6.5 m, 3.4 m tall.
    ORIGIN: centre on the ground.  ~280 tris."""
    rng = random.Random(2300 + seed)
    m = b.buf()
    hand = 1 if seed % 2 else -1
    # beds dipping towards -X, their broken edges one above the other at +X; (x, y, z), half sizes, turf on top
    for (x, y, z), (sx, sy, sz), green in (((0.2, 0.0, 0.1), (3.8, 2.4, 0.95), 1), ((1.0, 0.4, 1.55), (2.6, 1.75, 0.65), 1),
                                           ((1.5, 0.0, 2.6), (1.5, 1.1, 0.5), 1), ((-2.3, -1.9, -0.25), (1.7, 1.1, 0.7), 0),
                                           ((1.9, -2.1, 0.0), (1.6, 1.0, 0.8), 1), ((4.5, 1.2, -0.05), (0.75, 0.9, 0.55), 0)):
        x, y = x + rng.uniform(-0.3, 0.3), (y + rng.uniform(-0.3, 0.3)) * hand
        n, t = rng.choice((6, 7)), rng.uniform(0, 2 * pi)
        rim = []
        for k in range(n):                               # between an ellipse and a rectangle: blocky, not round
            a, q = t + 2 * pi * k / n + rng.uniform(-0.25, 0.25), rng.uniform(0.92, 1.08)
            rim.append([sx * q * abs(cos(a)) ** 0.7 * (1 if cos(a) > 0 else -1), sy * q * abs(sin(a)) ** 0.7 * (1 if sin(a) > 0 else -1)])
        pts = [Vector((u * w, v * w, zz)) for u, v in rim for zz, w in ((-sz, 1.05), (sz, rng.uniform(0.86, 0.98)))]
        pose = dict(at=(x, y, z), rot=(rng.uniform(1, 5), rng.uniform(-11, -7), rng.uniform(-10, 10)))
        m.raw(pts, _hull(pts), mat="rock", **pose)
        if green:                                        # a cushion of turf, bare rock left around it
            top = [Vector((p.x * 0.8 - sx * 0.1, p.y * 0.8, p.z)) for p in pts[1::2]]
            top = [p + Vector((0, 0, -0.1)) for p in top] + [Vector((p.x * 0.93, p.y * 0.93, p.z + 0.1)) for p in top]
            m.raw(top, _hull(top), mat="leaf2" if sx < 2 else "leaf", **pose)
    for k in range(4):
        a = 0.9 + pi / 2 * k + rng.uniform(-0.3, 0.3)
        _tuft(m, rng, (4.7 * cos(a), 3.3 * sin(a)), 0.7, 0.35, 5)
    _finish(b, m, size)


@part("Nature.PondRocks", show=[dict(seed=1), dict(seed=2)])
def pond_rocks(b, seed=1, size=1.0):
    """Low, rounded stones for a shore or a pond edge, 2.4 m across, 0.35 m above the water.
    ORIGIN: centre, at ground or water level; they reach 0.4 m below.  ~120 tris."""
    rng = random.Random(2400 + seed)
    m = b.buf()
    a = rng.uniform(0, 2 * pi)
    for k, s in enumerate((0.6, 0.46, 0.42, 0.34, 0.28, 0.22)):
        q = 0.3 if k == 0 else rng.uniform(0.75, 1.1)
        at = (q * cos(a), q * sin(a), 0.0)
        _lump(m, rng, at, (s, s * 0.8, s * 0.55), 14 if k < 3 else 10, "rock", rough=0.05, under=1.0)
        a += 2 * pi / 5
    _finish(b, m, size)


@part("Nature.LogPile", show=[{}, dict(rows=2, length=4.0, seed=2)])
def log_pile(b, seed=1, length=5.0, rows=4):
    """Felled logs stacked along X between four stakes: `rows` layers, the lowest of rows + 1 logs of 0.5 m; 5 x 2.6 x 2 m.
    ORIGIN: centre on the ground.  ~400 tris."""
    rng = random.Random(2500 + seed)
    m = b.buf()
    R, n, L, rows = 0.27, 7, float(length), int(rows)
    for x in (-L * 0.32, L * 0.32):                      # bearers
        m.box((0.2, 2 * R * (rows + 1.6), 0.55), at=(x, 0, -0.4), origin='b', mat="timber")
    for k in range(rows):
        for i in range(rows + 1 - k):
            y, z = (i - (rows - k) / 2) * 2 * R, 0.15 + R + k * R * 1.74
            r, dx, t = R * rng.uniform(0.92, 1.0), rng.uniform(-0.18, 0.18), rng.uniform(0, 1)
            ends = [[(s * L / 2 + dx, y + r * cos(t + 2 * pi * j / n), z + r * sin(t + 2 * pi * j / n)) for j in range(n)]
                    for s in (-1, 1)]
            m.loft(ends, mat="bark", caps=False)
            c = len(m.verts) - 2 * n
            m.faces += [(tuple(range(c, c + n)), "timber", False), (tuple(range(c + n, c + 2 * n)), "timber", False)]
    y = R * (rows + 1) + 0.09
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((0.12, 0.12, 1.75), at=(sx * L * 0.32, sy * y, -0.4), origin='b', mat="timber")
    b.commit("mesh", m)


@part("Nature.Stump", show=[dict(seed=1), dict(seed=2)])
def stump(b, seed=1, size=1.0):
    """Clean-cut tree stump with spreading roots, 0.9 m across the cut, 0.6 m tall, a tuft of grass at its foot.
    ORIGIN: centre on the ground.  ~120 tris."""
    rng = random.Random(2600 + seed)
    m = b.buf()
    n = 10
    t = rng.uniform(0, 2 * pi)
    ring = lambda r0, r1, z: [((r1 if k % 2 else r0) * cos(t + 2 * pi * k / n), (r1 if k % 2 else r0) * sin(t + 2 * pi * k / n), z)
                              for k in range(n)]
    m.loft([ring(0.6, 1.05, -0.25), ring(0.5, 0.62, 0.2), ring(0.45, 0.45, 0.6)], mat="bark", caps=False)
    c = len(m.verts) - n
    m.faces.append((tuple(range(c, c + n)), "timber", False))
    m.cyl(0.2, 0.02, 'Z', at=(0.03, 0.02, 0.605), mat="bark", segs=8, smooth=False)
    m.cyl(0.13, 0.02, 'Z', at=(0.03, 0.02, 0.615), mat="timber", segs=8, smooth=False)
    _tuft(m, rng, (0.75 * cos(t), 0.75 * sin(t)), 0.45, 0.25, 6)
    _finish(b, m, size)
