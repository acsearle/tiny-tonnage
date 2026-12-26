"""P.Mine.* -- buildings and plant of mines and quarries: headframes, crushing, screening, washing, stockpiles, conveyor
galleries, loadout bins, kilns, concrete and asphalt plants, and the small buildings around them.

Every item stands by itself on flat ground: origin at ground level in the centre of the footprint, front = +X, on a thin
concrete plinth that reaches 0.5 m below ground.  Belt levels are multiples of 3 m (P.Mine.Gallery, the gallery stubs of the
plants), so that pieces line up.  'body' = main colour, 'trim' = doors and frames.
Rig joints: wheel, wheel2 (sheaves, turning opposite ways), slew (radial stacker), drum (kiln, dryer, trommel), arm (thickener), fan, fan2.
"""
import random
from math import sin, cos, radians, degrees, atan2, hypot, pi, tan, sqrt
from mvk.core import part, MeshBuf
from mvk.parts.structures import stairs, ladder
from mvk.parts.crawler import track_crawler
from mvk.parts.scenery_plant import scenery_silo, scenery_screw, scenery_push_walls
from mvk.parts.scenery_mine import scenery_pump


# ----------------------------------------------------------------------------------------------
# helpers: all add to a MeshBuf m
# ----------------------------------------------------------------------------------------------
def _turn(x, y, yaw):
    a = radians(yaw)
    return x * cos(a) - y * sin(a), x * sin(a) + y * cos(a)


def _pad(m, L, W, x=0.0, y=0.0, h=0.15, mat='concrete'):
    m.box((L, W, h + 0.5), at=(x, y, -0.5), origin='b', mat=mat)


def _panel(m, face, x, y, z, w, h, mat, t=0.06):
    """Flat panel w x h on a wall: (x, y, z) = centre of its bottom edge on the wall plane; face '+x' | '-x' | '+y' | '-y'."""
    m.box((2 * t, w, h) if face[1] == 'x' else (w, 2 * t, h), at=(x, y, z), origin='b', mat=mat)


def _row(face, x, y, n, pitch):
    for i in range(n):
        d = (i - (n - 1) / 2) * pitch
        yield (x, y + d) if face[1] == 'x' else (x + d, y)


def _windows(m, face, x, y, z, w=1.4, h=1.2, n=1, pitch=3.0, frame='white'):
    for px, py in _row(face, x, y, n, pitch):
        _panel(m, face, px, py, z - 0.1, w + 0.2, h + 0.2, frame, 0.05)
        _panel(m, face, px, py, z, w, h, 'glass', 0.08)


def _door(m, face, x, y, z=0.15, w=1.1, h=2.2, mat='trim', n=1, pitch=5.0):
    for px, py in _row(face, x, y, n, pitch):
        _panel(m, face, px, py, z, w + 0.3, h + 0.15, 'white', 0.05)
        _panel(m, face, px, py, z, w, h, mat, 0.08)
        if w > 2.5:                                             # roller door: slat lines
            for k in range(1, int(h / 0.9)):
                _panel(m, face, px, py, z + 0.9 * k, w, 0.08, mat, 0.13)


def _lamp(b, m, face, x, y, z, light=True):
    """Bulkhead lamp on a wall, with its light."""
    s = 1 if face[0] == '+' else -1
    dx, dy = (s, 0) if face[1] == 'x' else (0, s)
    m.box((0.5, 0.5, 0.12), at=(x + dx * 0.25, y + dy * 0.25, z), origin='b', mat='trim')
    m.box((0.36, 0.36, 0.08), at=(x + dx * 0.25, y + dy * 0.25, z - 0.08), origin='b', mat='lens')
    if light:
        b.light(f"lamp{len(b.coll.objects)}", 'wall', at=(x + dx * 0.45, y + dy * 0.45, z - 0.1), pitch=-50,
                yaw=degrees(atan2(dy, dx)))


def _mast(b, m, x, y, h, yaw, z=0.0, light=True):
    """Slim lighting column with one floodlight aimed along yaw."""
    dx, dy = _turn(1, 0, yaw)
    m.tube((x, y, z), (x, y, z + h), 0.1, mat='metal', r2=0.07, segs=6)
    m.box((0.3, 0.7, 0.35), at=(x + dx * 0.25, y + dy * 0.25, z + h), rot=(0, 25, yaw), mat='trim')
    m.box((0.06, 0.6, 0.27), at=(x + dx * 0.4, y + dy * 0.4, z + h - 0.08), rot=(0, 25, yaw), mat='lens')
    if light:
        b.light(f"mast{len(b.coll.objects)}", 'flood', at=(x + dx * 0.5, y + dy * 0.5, z + h - 0.1), pitch=-50, yaw=yaw)


def _shed(m, L, W, H, x=0.0, y=0.0, z=0.15, yaw=0.0, rise=None, mat='body', roof='roof', band='trim', base='concrete',
          bay=4.0, over=0.4):
    """Clad building L x W, eaves at z + H, ridge along its length.  rise=0: flat roof with a parapet."""
    c = MeshBuf()
    rise = W * 0.12 if rise is None else rise
    if rise:
        c.extrude([(-W / 2, 0), (W / 2, 0), (W / 2, H), (0, H + rise), (-W / 2, H)], L, plane='YZ', mat=mat)
        k = rise / (W / 2)
        e = W / 2 + over
        c.extrude([(-e, H - over * k), (0, H + rise), (e, H - over * k), (e, H - over * k + 0.2), (0, H + rise + 0.2),
                   (-e, H - over * k + 0.2)], L + 2 * over, plane='YZ', mat=roof)
        c.box((L * 0.9, 0.7, 0.35), at=(0, 0, H + rise + 0.1), origin='b', mat=roof)
        for s in (-1, 1):
            c.box((L + 2 * over, 0.16, 0.2), at=(0, s * (e + 0.06), H - over * k), origin='b', mat='white')
    else:
        c.box((L, W, H), origin='b', mat=mat)
        c.box((L - 0.6, W - 0.6, 0.1), at=(0, 0, H - 0.04), origin='b', mat=roof)
        for s in (-1, 1):
            c.box((L + 0.1, 0.3, 0.6), at=(0, s * (W / 2 - 0.1), H), origin='b', mat='white')
            c.box((0.3, W + 0.1, 0.6), at=(s * (L / 2 - 0.1), 0, H), origin='b', mat='white')
    if band:
        h = min(0.6, H * 0.08)
        c.box((L + 0.08, W + 0.08, h), at=(0, 0, H - h - 0.25), origin='b', mat=band)
    if base:
        c.box((L + 0.12, W + 0.12, 0.6), origin='b', mat=base)
    if bay:                                                     # cladding ribs
        t = H - 0.25 - (min(0.6, H * 0.08) if band else 0)
        for i in range(1, max(2, int(round(L / bay)))):
            c.box((0.16, W + 0.12, t), at=(-L / 2 + L * i / max(2, int(round(L / bay))), 0, 0), origin='b', mat=mat)
        for i in range(1, max(2, int(round(W / bay)))):
            c.box((L + 0.12, 0.16, t), at=(0, -W / 2 + W * i / max(2, int(round(W / bay))), 0), origin='b', mat=mat)
    m.merge(c, at=(x, y, z), rot=(0, 0, yaw))


def _cabin(m, L, W, H, x, y, z, yaw=0.0, mat='white', roof='roof'):
    """Glazed control cabin."""
    c = MeshBuf()
    c.box((L, W, H), origin='b', mat=mat)
    c.box((L + 0.06, W + 0.06, H * 0.42), at=(0, 0, H * 0.4), origin='b', mat='glass')
    for sx in (-1, 1):
        for sy in (-1, 1):
            c.box((0.2, 0.2, H), at=(sx * (L / 2 - 0.03), sy * (W / 2 - 0.03), 0), origin='b', mat=mat)
    c.box((L + 0.6, W + 0.6, 0.16), at=(0, 0, H), origin='b', mat=roof)
    m.merge(c, at=(x, y, z), rot=(0, 0, yaw))


def _tower(m, x0, x1, y0, y1, zs, t=0.35, mat='body', brace=('x0', 'x1', 'y0', 'y1'), base=True, skip=()):
    """Braced four-post steel frame with horizontals at the levels zs (first = foot).  brace: faces that get diagonals;
    skip: faces with no horizontals below the second-last level."""
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    faces = dict(y0=(P[0], P[1]), x1=(P[1], P[2]), y1=(P[2], P[3]), x0=(P[3], P[0]))
    for x, y in P:
        m.box((t, t, zs[-1] - zs[0]), at=(x, y, zs[0]), origin='b', mat=mat)
        if base:
            m.box((t * 2.6, t * 2.6, 0.5), at=(x, y, zs[0]), origin='b', mat='concrete')
    for i, (za, zb) in enumerate(zip(zs[:-1], zs[1:])):
        for k, (p, q) in faces.items():
            if k not in skip:
                m.beam((*p, zb - t / 2), (*q, zb - t / 2), t * 0.7, t, mat=mat)
            if k in brace:
                a, c = (p, q) if i % 2 == 0 else (q, p)
                m.beam((*a, za + 0.2), (*c, zb - t), t * 0.5, t * 0.5, mat=mat)


def _bent(m, x, y, z, w=2.6, yaw=0.0, t=0.28, mat='metal'):
    """Two-legged trestle under a gallery that runs along yaw; z = underside of the gallery."""
    c = MeshBuf()
    sp = w / 2 + 0.09 * z
    n = max(1, int(round(z / 4.0)))
    Y = lambda f: w / 2 + (sp - w / 2) * (1 - f)
    for s in (-1, 1):
        c.beam((0, s * sp, 0), (0, s * w / 2, z), t, t, up=(1, 0, 0), mat=mat)
        c.box((1.0, 1.0, 0.8), at=(0, s * sp, -0.5), origin='b', mat='concrete')
    c.beam((0, -w / 2 - 0.2, z - t / 2), (0, w / 2 + 0.2, z - t / 2), t, t, up=(0, 0, 1), mat=mat)
    for i in range(n):
        f0, f1 = 0.08 + 0.9 * i / n, 0.08 + 0.9 * (i + 1) / n
        s = 1 if i % 2 else -1
        c.beam((0, s * Y(f0), z * f0), (0, -s * Y(f1), z * f1), t * 0.55, t * 0.55, up=(1, 0, 0), mat=mat)
        c.beam((0, -Y(f0), z * f0), (0, Y(f0), z * f0), t * 0.55, t * 0.55, up=(1, 0, 0), mat=mat)
    m.merge(c, at=(x, y, 0), rot=(0, 0, yaw))


def _run(m, c, p0, p1):
    """Place c, modelled along +X from 0 to the plan length of p0-p1, sheared so that its ends stay vertical."""
    L = hypot(p1[0] - p0[0], p1[1] - p0[1])
    for v in c.verts:
        v.z += (p1[2] - p0[2]) * v.x / L
    m.merge(c, at=p0, rot=(0, 0, degrees(atan2(p1[1] - p0[1], p1[0] - p0[0]))))


def _plan(p0, p1):
    return hypot(p1[0] - p0[0], p1[1] - p0[1])


def _belt(m, p0, p1, w=1.2, load='cargo', truss=0.0, walk=False, mat='body', drive=True):
    """Open belt conveyor between two belt-top points; truss = depth of the lattice below it."""
    L = _plan(p0, p1)
    c = MeshBuf()
    c.box((L, w, 0.05), at=(L / 2, 0, -0.025), mat='dark')
    c.box((L, w, 0.04), at=(L / 2, 0, -0.56), mat='dark')
    for s in (-1, 1):
        c.box((L + 0.5, 0.1, 0.3), at=(L / 2, s * (w / 2 + 0.1), -0.2), mat=mat)
        c.extrude([(s * w * 0.32, 0.0), (s * w * 0.5, 0.0), (s * w * 0.56, 0.2), (s * w * 0.5, 0.2)], L - 0.8, plane='YZ',
                  at=(L / 2, 0, 0), mat='dark')
    for x in (0.0, L):
        c.cyl(0.28, w + 0.1, at=(x, 0, -0.3), mat='metal', segs=10)
    n = max(2, int(L / 2.5))
    for i in range(n):
        x = L * (i + 0.5) / n
        c.box((0.12, w + 0.3, 0.12), at=(x, 0, -0.12), mat='metal')
        c.box((0.08, 0.08, 0.35), at=(x, w / 2 + 0.1, -0.5), mat=mat)
        c.box((0.08, 0.08, 0.35), at=(x, -w / 2 - 0.1, -0.5), mat=mat)
    if load:
        r = 0.36 * w
        c.loft([[(x, -r * k, 0.01), (x, r * k, 0.01), (x, r * 0.35 * k, 0.24 * w * k), (x, -r * 0.35 * k, 0.24 * w * k)]
                for x, k in ((0.5, 0.5), (1.3, 1.0), (L * 0.5, 0.9), (L - 0.2, 1.0))], mat=load)
    if truss:
        c.truss((0.4, 0, -0.35 - truss / 2), (L - 0.4, 0, -0.35 - truss / 2), w + 0.2, truss, chord=0.12, brace=0.07, mat=mat,
                bays=max(3, int(L / (truss * 1.5))))
    if drive:
        c.box((0.9, 0.6, 0.6), at=(L - 0.1, -w / 2 - 0.5, -0.3), mat='trim')
    if walk:
        y0 = w / 2 + 0.15
        c.box((L, 0.8, 0.06), at=(L / 2, y0 + 0.4, -0.35), mat='metal')
        c.handrail([(0, y0 + 0.8, -0.32), (L, y0 + 0.8, -0.32)], post_every=2.5)
    _run(m, c, p0, p1)


def _gallery(m, p0, p1, w=2.8, mat='body', roof='roof', pitch=3.0, caps=True):
    """Clad conveyor gallery between two belt-level points: floor 1.0 m below them, eaves 1.5 m above."""
    L = _plan(p0, p1)
    c = MeshBuf()
    c.extrude([(-w / 2, -1), (w / 2, -1), (w / 2, 1.5), (0, 1.95), (-w / 2, 1.5)], L, plane='YZ', at=(L / 2, 0, 0), mat=mat)
    e = w / 2 + 0.2
    c.extrude([(-e, 1.44), (0, 1.95), (e, 1.44), (e, 1.56), (0, 2.09), (-e, 1.56)], L, plane='YZ', at=(L / 2, 0, 0), mat=roof)
    for s in (-1, 1):
        c.box((L, 0.24, 0.5), at=(L / 2, s * (w / 2 - 0.02), -1.1), mat='trim')
    c.box((L, w, 0.12), at=(L / 2, 0, -1.06), mat='metal')
    n = max(1, int(round(L / pitch)))
    for i in range(n):
        for s in (-1, 1):
            c.box((L / n * 0.5, 0.1, 0.65), at=(L * (i + 0.5) / n, s * w / 2, 0.55), mat='glass')
        if i:
            c.box((0.14, w + 0.12, 2.3), at=(L * i / n, 0, 0.2), mat=mat)
    _run(m, c, p0, p1)


HEAP = [(0.0, 1.0), (0.1, 0.94), (0.45, 0.56), (0.75, 0.24), (1.0, 0.0)]      # section of a pile: (radius, height)


def _heap(m, spine, h, mat='cargo', repose=37.0, seed=0, segs=18, cut=False):
    """Pile at the angle of repose along a polyline of (x, y) crest points (one point: a cone).  cut: no cone at the first point,
    the pile ends there in an open vertical section."""
    rnd = random.Random(seed)
    R = h / tan(radians(repose))
    st = []
    n = len(spine)
    if n == 1:
        st = [(spine[0], 360.0 * i / segs) for i in range(segs)]
    else:
        dirs = [degrees(atan2(spine[min(i + 1, n - 1)][1] - spine[max(i - 1, 0)][1],
                              spine[min(i + 1, n - 1)][0] - spine[max(i - 1, 0)][0])) for i in range(n)]
        half = segs // 2
        st += [(p, d - 90) for p, d in zip(spine, dirs)]
        st += [(spine[-1], dirs[-1] - 90 + 180.0 * i / half) for i in range(1, half)]
        st += [(p, d + 90) for p, d in reversed(list(zip(spine, dirs)))]
        if not cut:
            st += [(spine[0], dirs[0] + 90 + 180.0 * i / half) for i in range(1, half)]
    prof = HEAP + [(1.0, -0.5 / h)]
    verts, faces = [], []
    for (x, y), a in st:
        j = rnd.uniform(-0.035, 0.035)
        ca, sa = cos(radians(a)), sin(radians(a))
        for f, z in prof:
            r = R * f * (1 + (j if 0.2 < f else 0))
            verts.append((x + r * ca, y + r * sa, h * z))
    k, N = len(prof), len(st)
    for i in range(N - cut):
        for q in range(k - 1):
            a, c = i * k + q, (i + 1) % N * k + q
            faces.append((a, a + 1, c + 1, c))
    m.raw(verts, faces, mat=mat)


def _vessel(m, r, h, x, y, z=0.15, mat='body', roof='cone', segs=20, bands=3, band='trim'):
    """Upright cylindrical tank or silo."""
    m.cyl(r, h, axis='Z', at=(x, y, z + h / 2), segs=segs, mat=mat)
    for i in range(bands):
        m.cyl(r + 0.07, 0.18, axis='Z', at=(x, y, z + h * (i + 1) / (bands + 1)), segs=segs, mat=mat)
    if band:
        m.cyl(r + 0.05, min(0.8, h * 0.1), axis='Z', at=(x, y, z + h * 0.93), segs=segs, mat=band)
    if roof == 'cone':
        m.lathe([(r + 0.12, 0), (r + 0.12, 0.1), (0.3, r * 0.3), (0, r * 0.3)], axis='Z', at=(x, y, z + h), segs=segs, mat='roof')
    elif roof == 'dome':
        m.lathe([(r * cos(a), r * 0.45 * sin(a)) for a in [radians(q) for q in (0, 25, 50, 72)]] + [(0, r * 0.45)], axis='Z',
                at=(x, y, z + h), segs=segs, mat=mat)


def _rail_ring(m, x, y, z, r, n=16, mat='accent'):
    m.handrail([(x + r * cos(2 * pi * i / n), y + r * sin(2 * pi * i / n), z) for i in range(n + 1)], post_every=3.0, mat=mat)


def _stairtower(b, m, x, y, h, yaw=0.0, name='stair', z=0.15):
    """Zig-zag stair in a light frame, 5.4 x 2.3 m in plan, up to z + h."""
    n = max(1, int(round(h / 3.0)))
    r = round(h / n, 2)
    fl = stairs(rise=r, run=3.4, width=0.9)
    c = MeshBuf()
    for sx in (-2.6, 2.6):
        for sy in (-1.1, 1.1):
            c.box((0.14, 0.14, h + 1.1), at=(sx, sy, 0), origin='b', mat='metal')
    for i in range(n):
        s = 1 if i % 2 == 0 else -1
        zt = r * (i + 1)
        px, py = _turn(-1.7 * s, -0.55 * s, yaw)
        b.add(fl, at=(x + px, y + py, z + r * i), rot=(0, 0, yaw + (0 if s > 0 else 180)), name=f"{name}{i}")
        c.box((0.95, 2.2, 0.08), at=(s * 2.15, 0, zt - 0.04), mat='metal')
        c.handrail([(s * 1.7, 1.1, zt), (s * 2.6, 1.1, zt), (s * 2.6, -1.1, zt), (s * 1.7, -1.1, zt)], post_every=2.2)
        for sy in (-1.1, 1.1):
            c.box((5.2, 0.1, 0.12), at=(0, sy, zt - 0.1), mat='metal')
    m.merge(c, at=(x, y, z), rot=(0, 0, yaw))


def _smoke(b, i, at, rate=0.5):
    b.rig(b.empty(f"smoke{i or ''}", at=at), name=f"smoke{i or ''}", rate=rate)


def _stack(m, x, y, z0, h, r, mat='white'):
    """Plain chimney with red top bands."""
    m.cyl(r, h, axis='Z', at=(x, y, z0 + h / 2), segs=14, mat=mat, r2=r * 0.85)
    for f in (0.97, 0.86):
        m.cyl(r * 0.92 + 0.03, h * 0.05, axis='Z', at=(x, y, z0 + h * f), segs=14, mat='red')
    m.cyl(r * 0.7, 0.04, axis='Z', at=(x, y, z0 + h + 0.01), segs=14, mat='dark')


# ----------------------------------------------------------------------------------------------
# headframes
# ----------------------------------------------------------------------------------------------
def _sheave(d, w=0.4):
    m = MeshBuf()
    r = d / 2
    m.lathe([(r - 0.32, -w * 0.35), (r, -w / 2), (r - 0.14, 0), (r, w / 2), (r - 0.32, w * 0.35), (r - 0.32, -w * 0.35)],
            segs=28, mat='red', caps=False)
    m.cyl(d * 0.09, w * 1.5, segs=10, mat='red')
    for i in range(8):
        a = pi * i / 4
        m.beam((0, 0, 0), ((r - 0.25) * cos(a), 0, (r - 0.25) * sin(a)), 0.13, 0.2, mat='red', up=(0, 1, 0))
    return m


@part("Mine.Headframe")
def mine_headframe(b, height=34.0):
    """Steel headframe over a shaft: braced tower with raking back legs, two winding sheaves on the sheave deck, collar
    house around the shaft and a brick winding house behind it, joined by the winding ropes.
    ORIGIN: ground, centre of the footprint; shaft at x=+15, winding house at the -X end.  Extent about 50 x 14 m.
    Params: height (sheave axles).  Joints: wheel, wheel2 (pitch, no limits)."""
    H = float(height)
    xs, r, zd = 11.5, 2.5, H - 1.3                              # sheave axle, radius, sheave deck
    m = b.buf()
    _pad(m, 16, 14, 15.5)
    _pad(m, 17, 14, -16)
    # tower and back legs
    zs = [0.15] + [round(0.15 + (zd - 0.15) * k / 5, 2) for k in range(1, 6)]
    _tower(m, 11.0, 18.0, -3.4, 3.4, zs, t=0.5, base=False)
    for s in (-1, 1):
        a, c = (10.2, s * 3.4, zd - 0.4), (-5.0, s * 5.2, 0.1)
        m.beam(a, c, 0.55, 0.7, mat='body')
        m.box((2.0, 2.0, 1.3), at=(c[0], c[1], -0.5), origin='b', mat='concrete')
        for k in range(1, 5):                                   # struts back to the tower
            f = k / 5
            z = zd * (1 - f)
            p = (a[0] + (c[0] - a[0]) * f, a[1] + (c[1] - a[1]) * f, a[2] + (c[2] - a[2]) * f)
            if k < 4:
                m.beam(p, (11.0, s * 3.4, zs[5 - k]), 0.26, 0.26, mat='body')
    for k in range(1, 5):
        f = k / 5
        q = lambda f, s: (10.2 - 15.2 * f, s * (3.4 + 1.8 * f), zd - 0.4 - (zd - 0.5) * f)
        m.beam(q(f, -1), q(f, 1), 0.3, 0.3, mat='body')
        m.beam(q(f, -1), q(f - 0.2, 1), 0.2, 0.2, mat='body')
    # sheave deck: open slot for the wheels
    for s in (-1, 1):
        m.box((10.6, 1.9, 0.25), at=(13.6, s * 3.35, zd), mat='metal')
        m.box((8.0, 0.35, 0.9), at=(12.4, s * 2.25, zd + 0.5), mat='body')
        m.box((1.0, 0.5, 0.7), at=(xs, s * 2.25, H - 0.05), mat='trim')
        m.beam((9.0, s * 3.6, zd), (9.0, s * 3.6, H + 4.2), 0.3, mat='body')
        m.beam((15.5, s * 3.6, zd), (15.5, s * 3.6, H + 4.2), 0.3, mat='body')
        m.box((7.4, 0.3, 0.45), at=(12.25, s * 3.6, H + 4.2), mat='body')
    m.box((0.9, 8.6, 0.25), at=(8.7, 0, zd), mat='metal')
    m.box((3.6, 4.9, 0.25), at=(17.1, 0, zd), mat='metal')
    m.box((0.5, 7.6, 0.5), at=(xs, 0, H + 4.5), mat='accent')   # service crane beam
    m.box((1.0, 0.8, 0.5), at=(xs, 0.9, H + 4.05), mat='metal')
    e = (8.3, 18.9, 4.25)
    m.handrail([(e[0], -e[2], zd + 0.12), (e[1], -e[2], zd + 0.12), (e[1], e[2], zd + 0.12), (e[0], e[2], zd + 0.12),
                (e[0], -e[2], zd + 0.12)], post_every=2.2)
    m.tube((xs, -2.4, H), (xs, 2.4, H), 0.16)
    # collar house: the tower rises through its roof
    _shed(m, 14, 12, 7.0, x=15.5, yaw=90 - 90, mat='white')
    _door(m, '+x', 22.5, 0, w=5, h=5)
    _windows(m, '+y', 15.5, 6, 3.0, n=3, pitch=4)
    _windows(m, '-y', 15.5, -6, 3.0, n=3, pitch=4)
    # winding house
    _shed(m, 14, 11, 8.5, x=-16.5, mat='brick', band='white', bay=0, rise=2.4)
    for f, y in (('+y', 5.5), ('-y', -5.5)):
        _windows(m, f, -16.5, y, 1.6, w=1.5, h=4.2, n=4, pitch=3.2)
    _door(m, '-x', -23.5, 0, w=3.4, h=4)
    # ropes: tangent from the winder to the top of each sheave, and down the shaft
    D = (-9.4, 6.0)
    dx, dz = xs - D[0], H - D[1]
    d = hypot(dx, dz)
    a = atan2(dz, dx) + atan2(r, sqrt(d * d - r * r))
    T = (xs - r * sin(a), H + r * cos(a))
    _panel(m, '+x', -9.5, 0, 4.6, 3.6, 2.6, 'white', 0.05)
    _panel(m, '+x', -9.5, 0, 4.8, 3.2, 2.2, 'dark', 0.08)
    for y in (-1.0, 1.0):
        m.tube((D[0], y, D[1]), (T[0], y, T[1]), 0.06, mat='dark', segs=5)
        m.tube((xs + r, y, H), (xs + r, y, 7.0), 0.06, mat='dark', segs=5)
    _lamp(b, m, '+x', 22.5, 0, 6.2)
    _lamp(b, m, '-x', -23.5, 0, 5.0)
    b.commit("headframe", m)
    b.light("deck", 'flood', at=(18.6, 0, zd - 0.6), pitch=-65, range=36)
    b.commit("sheave", _sheave(2 * r), parent=b.joint("wheel", 'pitch', at=(xs, 1.0, H), rate=60))
    b.commit("sheave2", _sheave(2 * r), parent=b.joint("wheel2", 'pitch', at=(xs, -1.0, H), rate=60))
    b.add(ladder(height=round(zs[-1] - 8, 1)), at=(18.25, 1.6, 8.0), name="ladder")


@part("Mine.Headframe.Tower")
def mine_headframe_tower(b, height=52.0):
    """Concrete tower headframe with the winders in the clad head of the tower, over a low collar building.
    ORIGIN: ground, centre of the footprint; doors on +X.  Extent about 34 x 24 m.  Params: height."""
    H = float(height)
    m = b.buf()
    _pad(m, 34, 24)
    zh = H - 14
    m.box((13, 11, zh), at=(-4, 0, 0.15), origin='b', mat='concrete')
    for s, f in ((1, '+y'), (-1, '-y')):                         # painted panels between the pilasters, with a window slot
        _panel(m, f, -4, s * 5.5, 8.75, 10.2, zh - 11.75, 'body', 0.12)
        _panel(m, f, -4, s * 5.5, 8.75, 1.9, zh - 11.75, 'trim', 0.18)
        for k in range(int((zh - 14) / 4)):
            _panel(m, f, -4, s * 5.5, 10 + 4 * k, 1.3, 3.2, 'glass', 0.24)
    for s in (-1, 1):                                           # slip-formed pilasters and stair window strips
        for x in (-10.0, 2.0):
            m.box((1.4, 0.9, zh), at=(x, s * 5.6, 0.15), origin='b', mat='white')
        for k in range(int((zh - 14) / 4)):
            _panel(m, '+x' if s > 0 else '-x', -4 + s * 6.5, 0, 14 + 4 * k, 1.2, 2.6, 'glass', 0.08)
    m.loft([[(-4 + sx * lx, sy * ly, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for lx, ly, z in ((6.4, 5.4, zh - 3), (8.5, 7.5, zh))], mat='concrete')
    _shed(m, 17, 15, 14, x=-4, z=zh, rise=0, base='trim', bay=2.8)
    for f, x, y, n in (('+x', 4.5, 0, 4), ('-x', -12.5, 0, 4), ('+y', -4, 7.5, 5), ('-y', -4, -7.5, 5)):
        _windows(m, f, x, y, zh + 2.0, w=2.0, h=2.4, n=n, pitch=2.8)
        _windows(m, f, x, y, zh + 8.0, w=2.0, h=1.2, n=n, pitch=2.8)
    m.box((5, 5, 3), at=(-6, 0, H), origin='b', mat='white')
    m.box((5.4, 5.4, 0.2), at=(-6, 0, H + 3), origin='b', mat='roof')
    m.box((2.2, 1.6, 1.3), at=(1.0, 3, H), origin='b', mat='metal')
    m.box((2.2, 1.6, 1.3), at=(1.0, -3, H), origin='b', mat='metal')
    m.tube((-6, 0, H + 3), (-6, 0, H + 8), 0.08, mat='metal', segs=5)
    m.box((0.35, 0.35, 0.35), at=(-6, 0, H + 8), mat='beacon')
    _shed(m, 30, 20, 8.5, rise=0, bay=5)
    _door(m, '+x', 15, 0, w=4.6, h=5.2, n=2, pitch=7)
    m.box((2.6, 13.5, 0.25), at=(16.2, 0, 5.8), origin='b', mat='trim')
    for s, f in ((1, '+y'), (-1, '-y')):
        _windows(m, f, 0, s * 10, 4.6, w=3.4, h=1.4, n=5, pitch=5.6)
    _lamp(b, m, '+x', 15, 0, 5.6)
    _lamp(b, m, '-y', 0, -10, 7.0)
    b.commit("tower", m)
    b.light("top", 'flood', at=(6.0, 0, zh - 0.5), pitch=-65, range=45)


# ----------------------------------------------------------------------------------------------
# crushing, screening, washing
# ----------------------------------------------------------------------------------------------
@part("Mine.Crusher")
def mine_crusher(b, level=6.5):
    """Primary crusher station: haul trucks climb the ramp at the -X end and back up to the tip pocket on the pad; the
    crushed rock leaves on a belt at the +X end, 6 m up.  Ramp and pad stand between their own retaining walls.
    ORIGIN: ground, centre of the footprint.  Extent x +-33, y +-10.  Params: level (pad above ground).
    Sockets: tip (pocket edge at pad level), ramp_foot, ramp_head."""
    Z = float(level)
    m = b.buf()
    xa, xb, xc = -33.0, -8.0, 4.0                               # foot and head of the ramp, pocket edge
    m.extrude([(xa, -0.5), (xc, -0.5), (xc, Z), (xb, Z), (xa, 0.02)], 18, mat='concrete')
    m.extrude([(xa, 0.02), (xb, Z), (xc, Z), (xc, Z + 0.12), (xb, Z + 0.12), (xa, 0.12)], 15.6, mat='rock')
    prof = lambda dz, h: [(xa + 1, 0.3 + dz), (xb, Z + dz), (xc, Z + dz), (xc, Z + dz + h), (xb, Z + dz + h), (xa + 1, 0.3 + dz + h)]
    for s in (-1, 1):
        m.extrude(prof(-0.1, 1.2), 1.0, at=(0, s * 8.4, 0), mat='white')
        m.extrude(prof(1.1, 0.16), 1.1, at=(0, s * 8.4, 0), mat='accent')
        for k in range(1, 10):                                  # wall buttresses
            x = xa + 6 + 3.4 * (k - 1)
            zt = Z if x > xb else Z * (x - xa) / (xb - xa)
            m.box((0.5, 0.7, zt + 0.5), at=(x, s * 9.1, -0.5), origin='b', mat='concrete')
    # pocket: open box with sloping liners, wheel stop on the tipping side
    x0, x1, w = xc, 15.0, 6.6
    _pad(m, 13.5, 16, 10.2)
    for s in (-1, 1):
        m.box((x1 - x0, 1.2, Z), at=((x0 + x1) / 2, s * w, 0), origin='b', mat='concrete')
        m.box((x1 - x0, 0.3, 2.6), at=((x0 + x1) / 2, s * (w + 0.2), Z), origin='b', mat='body')
        for k in range(4):
            m.box((0.25, 0.5, 2.6), at=(x0 + 0.2 + k * (x1 - x0 - 0.4) / 3, s * (w + 0.5), Z), origin='b', mat='body')
        m.box((x1 - x0 + 0.2, 0.45, 0.2), at=((x0 + x1) / 2, s * (w + 0.2), Z + 2.6), origin='b', mat='trim')
        m.raw([(x0, s * w, Z), (x1, s * w, Z), (x1 - 3, s * 2, Z - 4), (x0 + 3, s * 2, Z - 4)], [(0, 1, 2, 3)], mat='metal')
        m.box((0.8, 4.2, 0.9), at=(x0 - 0.2, s * 2.9, Z + 0.1), origin='b', mat='accent')
    m.box((1.2, 2 * w, Z), at=(x1 - 0.6, 0, 0), origin='b', mat='concrete')
    m.box((0.3, 2 * w + 0.7, 2.6), at=(x1 - 0.1, 0, Z), origin='b', mat='body')
    m.box((0.45, 2 * w + 0.8, 0.2), at=(x1 - 0.1, 0, Z + 2.6), origin='b', mat='trim')
    m.raw([(x0, -w, Z), (x0, w, Z), (x0 + 3, 2, Z - 4), (x0 + 3, -2, Z - 4)], [(0, 1, 2, 3)], mat='metal')
    m.raw([(x1, -w, Z), (x1, w, Z), (x1 - 3, 2, Z - 4), (x1 - 3, -2, Z - 4)], [(0, 1, 2, 3)], mat='metal')
    _heap(m, [(9.5, 0)], 1.9, mat='rock', seed=2, segs=10)
    for v in m.verts[-60:]:
        v.z += Z - 3.4
    # crusher house below the pocket wall, belt out, control cabin and rock breaker above it
    _shed(m, 6, 11, 5.0, x=18, rise=0, bay=3)
    _door(m, '+y', 18, 5.5, w=3.0, h=3.4)
    _windows(m, '-y', 18, -5.5, 2.4, n=2, pitch=2.6)
    _panel(m, '+x', 21, 0, 1.6, 2.6, 2.4, 'dark', 0.06)
    _belt(m, (20, 0, 2.6), (33, 0, 6.0), w=1.4, load='rock', truss=0.9, walk=True)
    _bent(m, 31.5, 0, 4.2, w=1.6)
    _bent(m, 26, 0, 2.9, w=1.6)
    m.box((3.6, 3.6, 3.0), at=(17.8, 4.4, 5.15), origin='b', mat='white')
    _cabin(m, 3.8, 3.8, 2.9, 17.8, 4.4, 8.1)
    m.cyl(0.6, 1.6, axis='Z', at=(17.5, -3.6, 5.9), mat='metal')
    for p, q, t in (((17.5, -3.6, 6.7), (15.8, -2.6, 10.2), 0.6), ((15.8, -2.6, 10.2), (12.0, -0.8, 9.6), 0.45),
                    ((12.0, -0.8, 9.6), (11.4, -0.5, 6.6), 0.35)):
        m.beam(p, q, t, t * 1.2, mat='accent')
    _stairtower(b, m, 18, 8.9, 5.0)
    m.box((1.0, 2.6, 0.08), at=(15.85, 6.7, 5.1), mat='metal')
    _mast(b, m, 3.2, 7.4, 6, -150, z=Z)
    _mast(b, m, 3.2, -7.4, 6, 150, z=Z, light=False)
    _lamp(b, m, '+x', 21, -3.8, 4.2)
    b.commit("crusher", m)
    b.socket("tip", at=(xc, 0, Z + 0.12))
    b.socket("ramp_foot", at=(xa, 0, 0.12))                     # the game's haul trucks back up from here to `tip`
    b.socket("ramp_head", at=(xb, 0, Z + 0.12))


@part("Mine.Screening")
def mine_screening(b):
    """Screening house: clad house on a steel frame, fed by a gallery at the 9 m level (-X end), dropping three grades of
    stone onto belts that each build a cone.
    ORIGIN: ground, centre of the footprint; house at x=-6.  Extent about 50 x 56 m."""
    m = b.buf()
    X = -6.0
    _pad(m, 17, 15, X)
    _tower(m, X - 6.5, X + 6.5, -5.5, 5.5, [0.15, 6.2], t=0.5, brace=('x0',))
    _shed(m, 14, 12, 11, x=X, z=6.2, base='trim', bay=2.8)
    for s, f in ((1, '+y'), (-1, '-y')):
        _windows(m, f, X, s * 6, 12.2, w=2.2, h=1.6, n=4, pitch=3.1)
    _windows(m, '+x', X + 7, 0, 12.2, w=2.2, h=1.6, n=3, pitch=3.4)
    for x, y in ((X - 3, 0), (X + 3, 0), (X, 3), (X, -3)):       # chutes onto the belts
        m.box((2.4, 2.4, 3.2), at=(x, y, 3.2), origin='b', mat='metal', taper=(1.5, 1.5))
    m.box((9.0, 7.5, 0.4), at=(X, 0, 5.8), origin='b', mat='metal')
    for p, q, c, h, mt, sd in (((X, 2, 2.6), (X, 19.5, 8.2), (X, 20.6), 6.6, 'rock', 1),
                               ((X, -2, 2.6), (X, -19.5, 8.2), (X, -20.6), 6.6, 'cargo', 2),
                               ((X + 2, 0, 2.6), (15.5, 0, 7.4), (16.6, 0), 5.8, 'concrete', 3)):
        _belt(m, p, q, w=1.1, load=mt, truss=0.8, walk=True)
        _heap(m, [c], h, mat=mt, seed=sd)
        f = 0.55
        yaw = degrees(atan2(q[1] - p[1], q[0] - p[0]))
        _bent(m, p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, p[2] + (q[2] - p[2]) * f - 1.2, w=1.3, yaw=yaw)
    _gallery(m, (-25, 0, 9), (X - 6.8, 0, 12))
    _bent(m, -24.4, 0, 7.8)
    _stairtower(b, m, X + 5, -8.2, 6.0)
    m.box((1.3, 1.4, 0.1), at=(X + 2.85, -6.6, 6.1), mat='metal')
    _door(m, '-y', X + 2.85, -6, z=6.3)
    m.box((3, 3, 1.5), at=(X + 3.5, 0, 18.3), origin='b', mat='metal')
    _lamp(b, m, '+x', X + 7, -4.8, 8.6)
    _lamp(b, m, '-y', X - 4, -6, 8.6)
    b.commit("house", m)


@part("Mine.WashPlant")
def mine_wash_plant(b):
    """Coal washing plant: tall stepped clad building with ribbon windows, slurry tanks and pipes along one side, raw coal
    gallery coming in at the 9 m level (-X), clean coal belt leaving at 6 m (+X).
    ORIGIN: ground, centre of the footprint.  Extent about 66 x 34 m."""
    m = b.buf()
    _pad(m, 46, 32)
    _shed(m, 26, 18, 25, x=-6, y=3, rise=0, bay=3.2)
    _shed(m, 14, 18, 16, x=14, y=3, rise=0, bay=3.2, mat='white')
    _shed(m, 6, 6, 30, x=4.5, y=-8, rise=0, bay=0, mat='white')   # stair and lift tower
    for k in range(6):
        _panel(m, '-y', 4.5, -11, 3.4 + 4.2 * k, 1.6, 2.6, 'glass', 0.08)
    for z in (6.5, 13.0, 19.5):
        _panel(m, '-y', -10, -6, z - 0.12, 13.4, 1.74, 'trim', 0.09)
        _panel(m, '-y', -10, -6, z, 13, 1.5, 'glass', 0.14)
        _panel(m, '+y', -6, 12, z - 0.12, 20.4, 1.74, 'trim', 0.09)
        _panel(m, '+y', -6, 12, z, 20, 1.5, 'glass', 0.14)
    _panel(m, '+x', 21, 3, 11.88, 12.4, 1.74, 'trim', 0.09)
    _panel(m, '+x', 21, 3, 12.0, 12, 1.5, 'glass', 0.14)
    _door(m, '+x', 21, 9, w=4, h=4.6)
    _door(m, '-y', 4.5, -11, w=1.6, h=2.4)
    _door(m, '+y', 14, 12, w=4, h=4.6)
    for x, y, z in ((-14, 0, 25.2), (-8, 6, 25.2), (11, 6, 16.2), (17, 0, 16.2)):
        m.box((3.4, 2.6, 1.6), at=(x, y, z), origin='b', mat='metal')
        m.cyl(0.8, 0.5, axis='Z', at=(x, y, z + 1.8), mat='white', segs=12)
    # slurry tanks and pipework on the -Y side
    for i, x in enumerate((-17.0, -9.0)):
        _vessel(m, 3.2, 8.5, x, -10.8, roof='cone', mat='body')
        m.pipe([(x + 1.5, -10.8 + 2.6, 8), (x + 1.5, -7.2, 8), (x + 1.5, -7.2, 17), (x + 1.5, -5.9, 17)], 0.28, mat='metal')
    m.pipe([(-13.0, -10.8, 0.9), (-1, -10.8, 0.9), (-1, -5.9, 0.9)], 0.3, mat='metal')
    m.tube((-15, -10.8, 9.4), (-11, -10.8, 9.4), 0.15)
    _gallery(m, (-33, 3, 9), (-18.9, 3, 12.5))
    _bent(m, -32.4, 3, 7.8)
    _gallery(m, (21, 1, 9), (33, 1, 6))
    _bent(m, 32.4, 1, 4.9)
    _smoke(b, 0, (-14, 0, 27.4), 0.4)
    for f, x, y, z in (('+x', 21, 9, 5.8), ('-y', 4.5, -11, 3.1), ('+y', 14, 12, 5.8)):
        _lamp(b, m, f, x, y, z)
    b.commit("plant", m)


# ----------------------------------------------------------------------------------------------
# stockpiles and loadout
# ----------------------------------------------------------------------------------------------
@part("Mine.RadialStacker", show=[{}, dict(mat='dark')])
def mine_radial_stacker(b, mat='rock'):
    """Radial stacker: a truss conveyor on wheels that swings about its tail and builds a kidney-shaped stockpile.  A feed
    hopper stands at the pivot.
    ORIGIN: ground, centre of the footprint; pivot at x=-18.  Extent x -21..24, y +-28.
    Params: mat (material of the pile: rock, cargo, dark, terrain).  Joint: slew (yaw, +-32)."""
    X, R = -18.0, 29.0
    m = b.buf()
    _pad(m, 6.5, 6.5, X)
    m.cyl(1.3, 0.5, axis='Z', at=(X, 0, 0.4), mat='metal', segs=16)
    for sx in (-1.7, 1.7):
        for sy in (-1.7, 1.7):
            m.beam((X + sx, sy, 0.15), (X + sx, sy, 3.6), 0.25, mat='body')
    m.box((2.2, 2.2, 1.7), at=(X, 0, 2.5), origin='b', mat='body', taper=(1.9, 1.9))
    m.box((4.4, 4.4, 0.5), at=(X, 0, 4.2), origin='b', mat='trim')
    m.box((3.9, 3.9, 0.06), at=(X, 0, 4.7), origin='b', mat=mat)
    _heap(m, [(X + R * cos(radians(a)), R * sin(radians(a))) for a in range(-32, 33, 8)], 8.4, mat=mat, seed=4, segs=16)
    b.commit("base", m)
    j = b.joint("slew", 'yaw', at=(X, 0, 0), min=-32, max=32, rate=3)
    a = b.buf()
    z = lambda x: 1.9 + (10.4 - 1.9) * x / R
    _belt(a, (0, 0, z(0)), (R, 0, z(R)), w=1.1, load=mat, truss=1.3, walk=True)
    a.box((1.2, 1.6, 1.0), at=(R + 0.3, 0, z(R) - 0.7), origin='b', mat='trim')
    for x, zt in ((13.2, 0.5),):                                # undercarriage: tangential wheels
        for s in (-1, 1):
            a.beam((x, s * 2.6, 0.9), (x - 2.5, s * 0.75, z(x - 2.5) - 1.6), 0.24, mat='body')
            a.beam((x, s * 2.6, 0.9), (x + 2.8, s * 0.75, z(x + 2.8) - 1.6), 0.24, mat='body')
            a.cyl(0.6, 0.45, axis='X', at=(x, s * 2.6, 0.6), mat='dark', segs=16)
            a.cyl(0.3, 0.5, axis='X', at=(x, s * 2.6, 0.6), mat='white', segs=10)
        a.beam((x, -2.6, 1.0), (x, 2.6, 1.0), 0.3, mat='body')
    for s in (-1, 1):                                           # king post and stays over the boom
        a.beam((15, s * 0.7, z(15)), (15, s * 0.7, z(15) + 2.4), 0.16, mat='body')
        a.tube((15, s * 0.7, z(15) + 2.4), (3, s * 0.7, z(3)), 0.05, segs=5)
        a.tube((15, s * 0.7, z(15) + 2.4), (R - 2, s * 0.7, z(R - 2)), 0.05, segs=5)
    b.commit("boom", a, parent=j)
    b.light("head", 'flood', at=(R - 1.5, 0, z(R) - 2.0), pitch=-70, parent=j, range=22)
    b.rig(b.empty("tip", at=(R + 0.6, 0, z(R) - 0.6), parent=j), name="tip")


@part("Mine.Stockpile", show=[{}, dict(mat='dark')])
def mine_stockpile(b, height=13.0, mat='rock'):
    """Conical stockpile built through a central stacking tube: gallery in at the 9 m level (-X), head house on the
    tube, reclaim tunnel under the pile with its belt coming out at +X, 6 m up.
    ORIGIN: ground, centre of the footprint; tube at x=-3.  Params: height, mat (rock, cargo, dark, terrain)."""
    H = float(height)
    X, R = -3.0, H / tan(radians(37))
    zb = H + 4.0
    m = b.buf()
    _heap(m, [(X, 0)], H, mat=mat, seed=7, segs=24)
    m.cyl(1.7, H + 2.6, axis='Z', at=(X, 0, (H + 2.6) / 2), mat='concrete', segs=16)
    for k in range(4):                                          # discharge windows of the tube
        x, y = _turn(1.62, 0, 90 * k + 45)
        m.box((0.3, 1.1, 1.3), at=(X + x, y, H + 0.8), rot=(0, 0, 90 * k + 45), mat='dark')
    _shed(m, 7, 6, 5.2, x=X, z=H + 2.6, base='trim', bay=2.4)
    _windows(m, '+x', X + 3.5, 0, H + 5, w=2.4, h=1.2)
    for s, f in ((1, '+y'), (-1, '-y')):
        _windows(m, f, X, s * 3, H + 5, n=2, pitch=2.8)
    x0 = X - 3.4 - (zb - 9) * 4                                 # 1 in 4
    _gallery(m, (x0, 0, 9), (X - 3.4, 0, zb))
    _bent(m, x0 + 0.6, 0, 7.8)
    f = 0.5
    _bent(m, x0 + (X - 3.4 - x0) * f, 0, 9 + (zb - 9) * f - 1.1)
    xe = X + R                                                  # tunnel mouth at the toe
    _pad(m, 7, 8, xe + 2.4)
    m.box((9, 5, 4), at=(xe - 3.5, 0, 0.1), origin='b', mat='concrete')
    for s in (-1, 1):
        m.extrude([(xe + 1, 0), (xe + 5.5, 0), (xe + 5.5, 0.9), (xe + 1, 4.1)], 0.5, at=(0, s * 2.3, 0), mat='concrete')
    _panel(m, '+x', xe + 1, 0, 0.15, 3.4, 3.0, 'dark', 0.06)
    m.box((0.5, 5.4, 0.5), at=(xe + 1.05, 0, 4.0), origin='b', mat='trim')
    _belt(m, (xe - 0.5, 0, 1.5), (xe + 17.5, 0, 6.0), w=1.3, load=mat, truss=0.9, walk=True)
    _bent(m, xe + 16, 0, 4.2, w=1.5)
    _bent(m, xe + 9.5, 0, 2.6, w=1.5)
    _lamp(b, m, '+x', xe + 1.1, 1.8, 3.8)
    b.commit("pile", m)
    b.light("head", 'flood', at=(X + 4.0, 0, H + 3.6), pitch=-50, range=30)


def _loadout_gear(b, m, half, clear, z1):
    """Chute, signals and a control cabin beside the lane."""
    m.box((3.0, 2.6, 2.4), at=(0, 0, clear - 0.3), origin='b', mat='metal', taper=(1.5, 1.5))
    m.box((2.4, 2.0, 0.3), at=(0, 0, clear - 0.45), origin='b', mat='accent')
    for s in (-1, 1):
        m.box((0.3, 0.3, 1.1), at=(s * half, 2.95 * s, clear - 1.3), origin='b', mat='trim')
        m.box((0.34, 0.2, 0.2), at=(s * half, 2.95 * s, clear - 0.55), mat='red')
        m.box((0.34, 0.2, 0.2), at=(s * half, 2.95 * s, clear - 0.95), mat='leaf2')


@part("Mine.Loadout")
def mine_loadout(b, clear=5.8):
    """Loadout bin over a road or a railway along X: clad bin on a braced frame with 5.8 m of headroom and 6.4 m between
    the legs, control cabin beside the lane, feed gallery at the 12 m level from -Y.
    ORIGIN: ground, centre of the lane.  Extent x +-6, y -26..8.  Params: clear (headroom)."""
    C = float(clear)
    m = b.buf()
    for s in (-1, 1):
        _pad(m, 11, 2.4, 0, s * 3.9)
    _tower(m, -4, 4, -3.9, 3.9, [0.15, C + 0.4], t=0.6, brace=('y0', 'y1'))
    m.box((8.8, 8.6, 0.6), at=(0, 0, C + 0.4), origin='b', mat='body')
    m.loft([[(sx * l, sy * w, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for l, w, z in ((2.4, 2.2, C + 1.0), (4.6, 4.5, C + 4.0))], mat='metal')
    _tower(m, -4.3, 4.3, -4.2, 4.2, [C + 0.9, C + 4.0], t=0.35, brace=(), base=False)
    _shed(m, 9.6, 9.4, 9.0, z=C + 4.0, base='trim', bay=2.4)
    zt = C + 4.0
    for f, x, y in (('+x', 4.8, 0), ('-x', -4.8, 0)):
        _windows(m, f, x, y, zt + 6.2, n=3, pitch=2.6)
    _loadout_gear(b, m, 4.4, C, zt)
    _gallery(m, (0, -26, 12), (0, -4.6, 15.4))
    _bent(m, 0, -25.4, 10.8, yaw=90)
    _bent(m, 0, -15, 12.6, yaw=90)
    m.box((2.6, 2.4, 3.0), at=(-1.4, 6.3, 0.0), origin='b', mat='white')
    _pad(m, 7, 3.2, 0, 6.6)
    _cabin(m, 3.4, 2.8, 2.6, -1.4, 6.3, 3.0)
    b.add(stairs(rise=2.9, run=3.4), at=(3.9, 6.3, 0.1), rot=(0, 0, 180), name="stairs")
    b.add(ladder(height=round(C + 3.0, 1)), at=(-4.35, 4.0, 1.0), rot=(0, 0, 180), name="ladder")
    m.box((8.0, 0.5, 0.4), at=(0, 3.3, C - 0.1), origin='b', mat='accent')
    m.box((8.0, 0.5, 0.4), at=(0, -3.3, C - 0.1), origin='b', mat='accent')
    for s in (-1, 1):
        m.box((0.5, 1.0, 0.1), at=(s * 4.0, 0, C + 0.32), mat='lens')
    b.commit("bin", m)
    b.light("lane", 'wall', at=(3.6, 0, C + 0.2), pitch=-75, range=14)
    b.light("lane2", 'wall', at=(-3.6, 0, C + 0.2), pitch=-75, yaw=180, range=14)


@part("Mine.Loadout.Silo", show=[{}, dict(silos=2)])
def mine_loadout_silo(b, silos=1, height=30.0, d=13.0):
    """Concrete train loadout silo standing astride a track along X (6.2 m clear between the piers, 6 m high), with a
    clad head house; silos=2 puts two in line, joined at the top by a gallery.
    ORIGIN: ground, centre of the track.  Params: silos (1 or 2), height (barrel top), d."""
    H, R, C = float(height), d / 2, 6.0
    m = b.buf()
    xs = [0.0] if silos == 1 else [-(R + 3), R + 3]
    a0 = degrees(atan2(3.1, sqrt(R * R - 3.1 ** 2)))
    for k, x in enumerate(xs):
        for s in (-1, 1):
            arc = [(R * cos(radians(a)), s * R * sin(radians(a))) for a in [a0 + (180 - 2 * a0) * i / 10 for i in range(11)]]
            m.extrude(arc, C + 0.5, plane='XY', center=False, at=(x, 0, -0.5), mat='concrete')
            m.extrude([(p[0] * 1.08, p[1] * 1.08 if abs(p[1]) > 3.2 else p[1]) for p in arc], 0.65, plane='XY', center=False,
                      at=(x, 0, -0.5), mat='concrete')
        m.cyl(R + 0.15, 0.9, axis='Z', at=(x, 0, C + 0.45), segs=28, mat='trim')
        m.cyl(R, H - C, axis='Z', at=(x, 0, (H + C) / 2), segs=28, mat='body')
        for z in (C + 7, C + 13, C + 19):
            m.cyl(R + 0.06, 0.25, axis='Z', at=(x, 0, z), segs=28, mat='body')
        m.cyl(R + 0.25, 0.5, axis='Z', at=(x, 0, H), segs=28, mat='white')
        _rail_ring(m, x, 0, H + 0.25, R, 14)
        _shed(m, 7, 7, 5.5, x=x, z=H + 0.2, base='trim', bay=2.4)
        _windows(m, '+y', x, 3.5, H + 2.4, n=2, pitch=3)
        _windows(m, '-y', x, -3.5, H + 2.4, n=2, pitch=3)
        c = MeshBuf()
        _loadout_gear(b, c, R - 0.8, C, H)
        m.merge(c, at=(x, 0, 0))
        b.light(f"lane{k}", 'wall', at=(x + 3.0, 0, C - 0.2), pitch=-75, range=14)
    if silos == 2:
        _gallery(m, (xs[0] + 3.4, 0, H + 2.0), (xs[1] - 3.4, 0, H + 2.0))
    x = xs[-1]
    _pad(m, 5, 4.2, x + 1.2, R + 1.6)
    m.box((3.0, 2.8, 3.0), at=(x + 0.6, R + 1.2, 0.0), origin='b', mat='white')
    _cabin(m, 3.4, 3.0, 2.6, x + 0.6, R + 1.3, 3.0)
    _door(m, '+x', x + 2.1, R + 1.3, w=1.0)
    x = xs[0]
    lad = ladder(height=round(H - 0.2, 1))
    b.add(lad, at=(x, -R, 0.2), rot=(0, 0, -90), name="ladder")
    _lamp(b, m, '+x', xs[-1] + 2.3, R + 1.3, 2.9)
    b.commit("silo", m)


# ----------------------------------------------------------------------------------------------
# conveyor galleries
# ----------------------------------------------------------------------------------------------
@part("Mine.Gallery", show=[{}, dict(z=3, rise=3), dict(z=9)])
def mine_gallery(b, z=6.0, rise=0.0, length=12.0):
    """Clad conveyor gallery, tileable along X: belt level z at the -X end, z + rise at the +X end, one trestle in the
    middle and a walkway along +Y.
    ORIGIN: ground under the middle.  Extent: x +-length/2, y +-2.3.  Sockets: start, end (belt level)."""
    L, z = float(length), float(z)
    m = b.buf()
    p0, p1 = (-L / 2, 0, z), (L / 2, 0, z + rise)
    _gallery(m, p0, p1)
    _bent(m, 0, 0, z + rise / 2 - 1.1)
    c = MeshBuf()
    c.box((L, 0.8, 0.08), at=(L / 2, 1.85, -0.95), mat='metal')
    c.handrail([(0, 2.22, -0.92), (L, 2.22, -0.92)], post_every=3.0)
    for i in range(4):
        c.beam((L * (i + 0.5) / 4, 1.4, -1.3), (L * (i + 0.5) / 4, 2.2, -1.0), 0.1, mat='metal', up=(1, 0, 0))
    _run(m, c, p0, p1)
    b.commit("gallery", m)
    b.socket("start", at=p0)
    b.socket("end", at=p1)


@part("Mine.Belt", show=[{}, dict(z=3, rise=3)])
def mine_belt(b, z=1.5, rise=0.0, length=12.0, mat='rock'):
    """Open belt conveyor with a walkway, tileable along X: belt level z at the -X end, z + rise at the +X end.
    ORIGIN: ground under the middle.  Extent: x +-length/2, y +-1.9.  Params: mat (load, None for an empty belt).
    Sockets: start, end (belt level)."""
    L, z = float(length), float(z)
    m = b.buf()
    p0, p1 = (-L / 2, 0, z), (L / 2, 0, z + rise)
    tr = 0.8 if z + rise / 2 > 2.4 else 0.0
    _belt(m, p0, p1, w=1.2, load=mat, truss=tr, walk=True, drive=False)
    for x in ((0.0,) if tr else (-L / 3, 0.0, L / 3)):
        _bent(m, x, 0, z + rise * (x / L + 0.5) - (1.2 if tr else 0.4), w=1.4, t=0.28 if tr else 0.18)
    b.commit("belt", m)
    b.socket("start", at=p0)
    b.socket("end", at=p1)


@part("Mine.TransferTower")
def mine_transfer_tower(b, height=16.0):
    """Conveyor transfer tower: clad house on a braced frame; galleries enter any side at the 6, 9 or 12 m level.  Stair
    tower on -Y.
    ORIGIN: ground, centre of the house.  Extent x +-5, y -8..5.  Params: height (eaves)."""
    H = float(height)
    m = b.buf()
    _pad(m, 11, 14, 0, -2)
    _tower(m, -4.0, 4.0, -4.0, 4.0, [0.15, 4.4], t=0.45)
    _shed(m, 9, 9, H - 4.4, z=4.4, base='trim', bay=2.3)
    for f, x, y in (('+x', 4.5, 0), ('-x', -4.5, 0), ('+y', 0, 4.5)):
        _windows(m, f, x, y, H - 2.6, n=3, pitch=2.6, w=1.3, h=1.0)
    m.box((3.2, 3.2, 3.4), at=(0, 0, 1.4), origin='b', mat='metal', taper=(1.6, 1.6))
    _stairtower(b, m, 0, -6.6, H - 7)
    n = max(1, int(round((H - 7) / 3.0)))
    s = 1 if n % 2 else -1
    m.box((1.0, 1.4, 0.08), at=(s * 2.15, -5.0, H - 6.9), mat='metal')
    _door(m, '-y', s * 2.15, -4.5, z=H - 6.8)
    _lamp(b, m, '-y', s * 2.15, -4.5, H - 4.0)
    _lamp(b, m, '+x', 4.5, 0, 5.4)
    b.commit("tower", m)


# ----------------------------------------------------------------------------------------------
# mobile plant
# ----------------------------------------------------------------------------------------------
def _tracks(b, m, x=0.0, L=4.6):
    for s in (-1, 1):
        b.add(track_crawler(length=L, height=1.0, width=0.55), at=(x, s * 1.3, 0), name=f"track{s}")
        m.box((L * 0.6, 0.5, 0.5), at=(x, s * 0.95, 0.8), mat='dark')


def _hopper(m, x, z0, z1, L, W, load='rock', mat='body', seed=0):
    """Open feed hopper with a rounded load."""
    q = lambda l, w, z: [(x - l / 2, -w / 2, z), (x + l / 2, -w / 2, z), (x + l / 2, w / 2, z), (x - l / 2, w / 2, z)]
    m.loft([q(L * 0.6, W * 0.45, z0), q(L, W, z1 - 0.3), q(L, W, z1), q(L - 0.2, W - 0.2, z1), q(L - 0.2, W - 0.2, z1 - 0.35)],
           mat=mat)
    for s in (-1, 1):
        for k in range(4):
            xx = x - L / 2 + 0.1 + k * (L - 0.2) / 3
            m.beam((xx, s * (W / 2 + 0.03), z1), (x + (xx - x) * 0.6, s * (W * 0.225 + 0.03), z0), 0.1, 0.12, mat=mat, up=(1, 0, 0))
    if load:
        c = MeshBuf()
        _heap(c, [(-L * 0.22, 0), (L * 0.22, 0)], 0.75, mat=load, repose=36, seed=seed, segs=8)
        for v in c.verts:
            v.y *= (W - 0.25) / 2.06
            v.x *= min(1.0, (L - 0.25) / (L * 0.44 + 2.06))
            v.z = max(v.z, -0.1)
        m.merge(c, at=(x, 0, z1 - 0.35))


@part("Mine.MobileCrusher")
def mine_mobile_crusher(b, mat='rock'):
    """Tracked jaw crusher: feed hopper at -X, crusher with its flywheel, engine house, discharge belt out to +X.
    ORIGIN: ground, centre of the tracks.  Extent x -7..10.5, y +-2.  Params: mat (rock on the belt)."""
    m = b.buf()
    _tracks(b, m, -0.3)
    for s in (-1, 1):
        m.box((10.8, 0.28, 0.45), at=(-1.2, s * 0.85, 1.35), mat='body')
        m.beam((-5.6, s * 0.85, 1.5), (-5.6, s * 0.85, 2.1), 0.25, mat='body')
    _hopper(m, -4.9, 2.0, 3.7, 4.0, 3.2, load=mat, seed=1)
    m.box((2.2, 1.9, 2.5), at=(-1.4, 0, 1.5), origin='b', mat='body')
    m.box((1.7, 2.1, 0.5), at=(-1.4, 0, 4.0), origin='b', mat='trim', taper=(0.8, 0.8))
    m.cyl(0.85, 0.24, at=(-1.4, 1.2, 2.9), mat='accent', segs=18)
    m.cyl(0.85, 0.24, at=(-1.4, -1.2, 2.9), mat='accent', segs=18)
    m.box((3.6, 2.5, 1.7), at=(2.0, 0, 2.05), origin='b', mat='body')
    m.box((3.66, 2.56, 0.3), at=(2.0, 0, 2.5), origin='b', mat='trim')
    for s in (-1, 1):
        m.box((1.1, 0.06, 0.6), at=(2.8, s * 1.28, 3.0), origin='b', mat='dark')
        m.box((3.6, 0.7, 0.06), at=(1.9, s * 1.6, 2.0), mat='metal')
        m.handrail([(0.1, s * 1.93, 2.03), (3.7, s * 1.93, 2.03)], post_every=1.8)
    m.tube((1.0, 0.7, 3.7), (1.0, 0.7, 4.7), 0.11, segs=8)
    _belt(m, (0.4, 0, 0.75), (10.3, 0, 4.2), w=0.95, load=mat, truss=0)
    for s in (-1, 1):
        m.beam((3.7, s * 0.6, 3.6), (7.0, s * 0.6, 3.0), 0.12, mat='body')
        m.beam((3.6, s * 0.8, 1.4), (6.2, s * 0.6, 2.5), 0.14, mat='body')
    m.box((0.2, 1.4, 0.18), at=(3.9, 0, 3.55), mat='lens')
    b.commit("crusher", m)
    b.light("work", 'work', at=(4.1, 0, 3.6), pitch=-25)
    _smoke(b, 0, (1.0, 0.7, 4.75), 0.2)


@part("Mine.MobileScreen")
def mine_mobile_screen(b, piles=True):
    """Tracked screening plant: hopper at -X, lift belt to the screen box, and three folding belts, each with its pile.
    ORIGIN: ground, centre of the tracks.  Extent x -8..16, y +-12 with the piles.  Params: piles."""
    m = b.buf()
    _tracks(b, m, -0.5)
    for s in (-1, 1):
        m.box((11.5, 0.28, 0.45), at=(-1.2, s * 0.85, 1.35), mat='body')
    _hopper(m, -5.6, 1.7, 3.3, 3.6, 3.0, load='rock', seed=3)
    for x in (-6.6, -4.6):
        for s in (-1, 1):
            m.beam((x, s * 0.85, 1.4), (x, s * 0.95, 2.2), 0.2, mat='body')
    _belt(m, (-4.6, 0, 1.75), (1.4, 0, 5.3), w=0.9, load='rock')
    for x in (0.6, 4.2):
        for s in (-1, 1):
            m.beam((x, s * 0.85, 1.4), (x, s * 0.9, 4.0), 0.22, mat='body')
    c = MeshBuf()                                               # screen box, tilted down to +X
    for s in (-1, 1):
        c.box((4.6, 0.12, 1.1), at=(0, s * 0.95, 0), mat='body')
        c.box((4.6, 0.16, 0.14), at=(0, s * 0.95, 0.5), mat='trim')
        c.cyl(0.36, 0.2, at=(0, s * 1.1, 0), mat='accent', segs=14)
    c.box((4.5, 1.8, 0.06), at=(0, 0, 0.25), mat='metal')
    c.box((4.5, 1.8, 0.06), at=(0, 0, -0.35), mat='metal')
    for k in range(5):
        c.box((0.12, 1.8, 0.14), at=(-1.9 + 0.95 * k, 0, 0.3), mat='dark')
    m.merge(c, at=(2.6, 0, 4.45), rot=(0, 14, 0))
    m.box((2.4, 1.6, 1.3), at=(-1.7, 0, 1.55), origin='b', mat='trim')   # engine, under the lift belt
    m.box((0.9, 1.66, 0.7), at=(-1.7, 0, 1.8), origin='b', mat='dark')
    m.tube((-2.6, 0.95, 1.6), (-2.6, 0.95, 3.4), 0.1)
    m.box((3.6, 1.5, 1.2), at=(2.4, 0, 2.3), origin='b', mat='body', taper=(1.15, 1.2))
    P = (((1.6, 0.5, 2.0), (1.6, 7.6, 4.4), (1.6, 8.3), 3.4, 'cargo'), ((3.2, -0.5, 2.0), (3.2, -7.6, 4.4), (3.2, -8.3), 3.4, 'concrete'),
         ((4.4, 0, 2.6), (11.2, 0, 4.4), (11.9, 0), 3.4, 'rock'))
    for i, (p, q, c, h, mt) in enumerate(P):
        _belt(m, p, q, w=0.75, load=mt, mat='body')
        f = lambda t: tuple(p[k] + (q[k] - p[k]) * t for k in range(3))
        a, e = f(0.6), f(0.05)
        m.beam((e[0], e[1], 1.5), (a[0], a[1], a[2] - 0.5), 0.12, mat='body')
        if piles:
            _heap(m, [c], h, mat=mt, seed=10 + i, segs=14)
    b.commit("screen", m)
    b.light("work", 'work', at=(-2.4, 0, 4.6), pitch=-35, yaw=180)
    _smoke(b, 0, (-2.6, 0.95, 3.45), 0.2)


@part("Mine.Trommel")
def mine_trommel(b):
    """Gravel washing plant: hopper and belt feed a turning trommel drum on a steel frame; the fines run down two sluices
    into a settling basin (+Y), the washed stone goes out on a belt to a pile (+X).
    ORIGIN: ground, centre of the footprint.  Extent about 36 x 18 m.  Joints: drum (roll, no limits)."""
    m = b.buf()
    _hopper(m, -14.6, 1.4, 3.4, 4.2, 3.6, load='cargo', seed=5)
    for x in (-16.3, -12.9):
        for s in (-1, 1):
            m.beam((x, s * 1.5, 0), (x, s * 1.5, 3.0), 0.22, mat='body')
            m.box((0.7, 0.7, 0.6), at=(x, s * 1.5, -0.45), origin='b', mat='concrete')
    _belt(m, (-15.6, 0, 1.2), (-5.2, 0, 6.3), w=0.95, load='cargo', truss=0.7)
    _bent(m, -9.0, 0, 3.2, w=1.1)
    _pad(m, 13, 6, 0.3)
    _tower(m, -5.4, 5.6, -1.9, 1.9, [0.15, 2.9], t=0.28, brace=('x0', 'x1'))
    for s in (-1, 1):
        m.beam((0.1, s * 1.9, 0.15), (0.1, s * 1.9, 2.9), 0.24, mat='body')
        m.box((11.8, 0.9, 0.08), at=(0.1, s * 2.4, 2.95), mat='metal')
        m.handrail([(-5.8, s * 2.82, 3.0), (6.0, s * 2.82, 3.0)], post_every=2.4)
        for x in (-3.2, 3.4):                                   # drum rollers
            m.cyl(0.25, 0.4, axis='X', at=(x, s * 0.75, 3.35 - x * 0.07), mat='dark', segs=10)
            m.box((0.6, 0.35, 0.5), at=(x, s * 0.75, 2.85), origin='b', mat='trim')
    m.box((9.0, 2.2, 0.9), at=(0, 0, 1.95), origin='b', mat='metal', taper=(1.0, 1.3))
    m.box((1.1, 2.2, 2.3), at=(-5.4, 0, 3.7), origin='b', mat='body')           # feed box
    m.box((1.2, 2.5, 2.7), at=(5.5, 0, 2.4), origin='b', mat='body')            # discharge hood
    m.tube((-5.0, 0, 6.35), (5.3, 0, 5.8), 0.09)
    for y in (-0.9, 0.9):                                       # sluices, falling towards +Y
        x = y * 2.2
        c = MeshBuf()
        c.box((7.0, 1.1, 0.1), at=(3.5, 0, 0), mat='timber')
        c.box((7.0, 0.8, 0.05), at=(3.5, 0, 0.12), mat='water')
        for s in (-1, 1):
            c.box((7.0, 0.1, 0.5), at=(3.5, s * 0.55, 0.2), mat='timber')
        for k in range(6):
            c.box((0.12, 1.0, 0.1), at=(0.8 + k * 1.1, 0, 0.12), mat='timber')
        _run(m, c, (x, 0.9, 1.9), (x, 7.9, 0.9))
        for yy in (3.6, 6.6):
            m.box((1.3, 0.16, 0.16), at=(x, yy, 1.9 - (yy - 0.9) / 7.0 - 0.13), mat='timber')
            for s in (-1, 1):
                m.beam((x + s * 0.55, yy, -0.3), (x + s * 0.55, yy, 1.8 - (yy - 0.9) / 7.0), 0.14, mat='timber')
    # settling basin
    for s in (-1, 1):
        m.box((11, 0.4, 1.3), at=(0, 9.4 + s * 2.6, -0.5), origin='b', mat='concrete')
        m.box((0.4, 5.6, 1.3), at=(s * 5.3, 9.4, -0.5), origin='b', mat='concrete')
    m.box((10.6, 5.2, 0.8), at=(0, 9.4, -0.3), origin='b', mat='water')
    _belt(m, (5.4, 0, 2.2), (14.4, 0, 5.0), w=0.8, load='rock', truss=0.6)
    _bent(m, 11.0, 0, 2.9, w=1.0)
    _heap(m, [(15.4, 0)], 4.0, mat='rock', seed=6, segs=16)
    b.commit("plant", m)
    j = b.joint("drum", 'roll', at=(0, 0, 4.55), rot=(0, 4, 0), rate=60)
    d = b.buf()
    d.cyl(1.0, 9.4, axis='X', mat='metal', segs=16, smooth=False)
    for x in (-3.2, 3.4):
        d.cyl(1.13, 0.35, axis='X', at=(x, 0, 0), mat='trim', segs=20)
    for k in range(8):
        a = 2 * pi * k / 8
        d.box((8.8, 0.14, 0.16), at=(0, 1.0 * cos(a), 1.0 * sin(a)), rot=(degrees(a), 0, 0), mat='body')
    for x in (-1.4, 0.2, 1.8):
        d.cyl(1.07, 0.12, axis='X', at=(x, 0, 0), mat='body', segs=16)
    b.commit("trommel", d, parent=j)
    b.rig(b.empty("spray", at=(0, 0, 5.8)), name="spray")


# ----------------------------------------------------------------------------------------------
# asphalt, concrete, lime, cement
# ----------------------------------------------------------------------------------------------
@part("Mine.AsphaltPlant")
def mine_asphalt_plant(b):
    """Asphalt plant: four cold feed bins, belt to the turning dryer drum, hot elevator, mixing tower and storage silos over
    a truck lane (along Y, 4.8 m clear), bag filter with stack, bitumen tanks in a bund, control cabin.
    ORIGIN: ground, centre of the footprint.  Extent about 58 x 28 m.  Joints: drum (roll, no limits)."""
    m = b.buf()
    _pad(m, 20, 7, -18.5)
    _pad(m, 37, 26, 10, -1)
    for i, mt in enumerate(('rock', 'cargo', 'concrete', 'terrain')):
        x = -25.0 + 4.1 * i
        _hopper(m, x, 1.7, 4.3, 3.8, 3.6, load=mt, seed=i)
        for sx in (-1.6, 1.6):
            for s in (-1, 1):
                m.beam((x + sx, s * 1.6, 0.15), (x + sx, s * 1.6, 3.9), 0.22, mat='trim')
    _belt(m, (-27, 0, 1.2), (-10.6, 0, 1.2), w=0.9, load='cargo')
    for x in range(-26, -10, 4):
        m.box((0.2, 1.1, 0.8), at=(x, 0, 0.1), origin='b', mat='body')
    _belt(m, (-11.6, 0, 1.0), (-3.0, 0, 3.9), w=0.9, load='cargo', truss=0.5)
    # dryer frame, burner, elevator
    for x in (-1.4, 4.6):
        for s in (-1, 1):
            m.box((0.6, 0.6, 1.6), at=(x, s * 1.3, 0.1), origin='b', mat='trim')
            m.cyl(0.35, 0.6, axis='X', at=(x, s * 0.95, 1.95), mat='dark', segs=12)
    m.box((10.5, 0.35, 0.5), at=(2, 1.3, 1.2), mat='trim')
    m.box((10.5, 0.35, 0.5), at=(2, -1.3, 1.2), mat='trim')
    m.box((1.5, 3.0, 3.4), at=(-3.6, 0, 1.7), origin='b', mat='body')
    m.box((1.4, 3.0, 3.4), at=(7.6, 0, 1.2), origin='b', mat='body')
    m.cyl(0.7, 1.6, axis='X', at=(9.0, -0.6, 3.2), mat='accent', segs=14, r2=0.5)
    m.box((1.5, 1.2, 18.4), at=(8.9, 1.6, 0.15), origin='b', mat='trim')
    m.beam((9.2, 1.4, 17.6), (12.0, 0.6, 16.4), 0.9, mat='metal')
    # mixing tower over the lane, storage silos beside it
    _tower(m, 11.2, 17.0, -3.2, 3.2, [0.15, 5.4], t=0.45, brace=('x0', 'x1'))
    _shed(m, 7, 7.6, 9.5, x=14.1, z=5.4, rise=0, base='trim', bay=2.4)
    _shed(m, 5, 5.4, 4.0, x=13.6, z=14.9, base=None, bay=0, mat='white')
    _windows(m, '-y', 14.1, -3.8, 11.0, n=2, pitch=2.6)
    _windows(m, '+x', 17.6, 0, 11.0, n=2, pitch=2.8)
    m.box((1.8, 1.8, 0.6), at=(14.1, 0, 5.25), mat='metal')
    _tower(m, 18.6, 26.6, -2.2, 2.2, [0.15, 6.0], t=0.4, brace=('x0', 'x1'))
    for x in (20.6, 24.6):
        m.cyl(1.75, 7.5, axis='Z', at=(x, 0, 10.5), mat='body', segs=18)
        m.lathe([(0.5, 5.0), (1.75, 6.9)], axis='Z', at=(x, 0, 0), mat='metal', segs=18)
        m.cyl(1.82, 0.5, axis='Z', at=(x, 0, 13.7), mat='trim', segs=18)
    m.box((8.6, 4.8, 0.2), at=(22.6, 0, 14.3), mat='metal')
    m.handrail([(18.4, -2.4, 14.4), (26.9, -2.4, 14.4), (26.9, 2.4, 14.4), (18.4, 2.4, 14.4)])
    m.box((8.6, 1.4, 1.5), at=(20.8, 0, 14.9), origin='b', mat='trim')
    # filter and stack
    _tower(m, -4.4, 5.6, 6.2, 9.6, [0.15, 3.6], t=0.3, brace=('x0', 'x1'))
    m.box((10.6, 4.0, 4.6), at=(0.6, 7.9, 3.6), origin='b', mat='body')
    m.box((10.8, 4.2, 0.4), at=(0.6, 7.9, 8.2), origin='b', mat='trim')
    for x in (-2.2, 0.6, 3.4):
        m.box((2.5, 3.2, 1.9), at=(x, 7.9, 1.7), origin='b', mat='metal', taper=(1.0, 1.0))
        m.box((2.4, 0.1, 3.0), at=(x, 5.88, 4.4), origin='b', mat='white')
    m.pipe([(-3.6, 0, 5.0), (-3.6, 0, 6.6), (-3.6, 3.4, 7.2), (-3.6, 6.0, 7.2)], 0.5, mat='metal', segs=10)
    m.pipe([(5.8, 7.9, 6.0), (8.4, 7.9, 6.0), (8.4, 7.9, 2.0)], 0.5, mat='metal', segs=10)
    m.box((2.4, 1.8, 1.8), at=(9.0, 7.9, 0.15), origin='b', mat='trim')
    _stack(m, 11.0, 7.9, 0.15, 21, 0.75)
    b.add(ladder(height=8.2), at=(-4.75, 7.9, 0.15), rot=(0, 0, 180), name="ladder")
    # bitumen tanks
    for s, y in ((-1, -7.6), (1, -11.0)):
        m.lathe([(0, -5.5), (1.0, -5.4), (1.4, -5.0), (1.4, 5.0), (1.0, 5.4), (0, 5.5)], axis='X', at=(-1, y, 2.1), mat='white', segs=16)
        for x in (-4.6, 2.6):
            m.box((0.5, 2.2, 1.2), at=(x, y, 0.1), origin='b', mat='concrete')
        for x in (-3.2, 1.2):
            m.cyl(1.44, 0.18, axis='X', at=(x, y, 2.1), mat='trim', segs=16)
        m.box((1.0, 0.7, 0.3), at=(-1, y, 3.5), mat='metal')
    for y in (-5.6, -13.0):
        m.box((14.4, 0.3, 0.8), at=(-1, y, 0.1), origin='b', mat='concrete')
    for x in (-8.1, 6.1):
        m.box((0.3, 7.6, 0.8), at=(x, -9.3, 0.1), origin='b', mat='concrete')
    # control cabin
    for sx in (-1.6, 1.6):
        for s in (-1.2, 1.2):
            m.box((0.25, 0.25, 2.8), at=(10.6 + sx, -8.6 + s, 0.15), origin='b', mat='metal')
    _cabin(m, 4.4, 3.2, 2.7, 10.6, -8.6, 2.9)
    b.add(stairs(rise=2.8, run=3.2), at=(16.2, -8.6, 0.15), rot=(0, 0, 180), name="stairs")
    b.commit("plant", m)
    j = b.joint("drum", 'roll', at=(2.0, 0, 3.3), rot=(0, 3, 0), rate=45)
    d = b.buf()
    d.cyl(1.25, 10.4, axis='X', mat='body', segs=20)
    for x in (-3.4, 2.6):
        d.cyl(1.42, 0.4, axis='X', at=(x, 0, 0), mat='metal', segs=24)
    d.cyl(1.55, 0.3, axis='X', at=(-0.4, 0, 0), mat='dark', segs=24)
    for k in range(6):
        a = 60 * k
        d.box((1.6, 0.5, 0.12), at=(-1.9 + 0.75 * k, 1.24 * cos(radians(a)), 1.24 * sin(radians(a))), rot=(a - 90, 0, 0), mat='trim')
    b.commit("dryer", d, parent=j)
    _smoke(b, 0, (11.0, 7.9, 21.3), 1.0)
    b.light("lane", 'wall', at=(14.1, -3.4, 5.0), pitch=-60, yaw=-90, range=14)
    b.light("lane2", 'wall', at=(22.6, -2.4, 5.4), pitch=-60, yaw=-90, range=14)


@part("Mine.ConcretePlant")
def mine_concrete_plant(b, silos=3):
    """Concrete batching plant: aggregate bins (+X end) feed a covered belt up to the mixer house, which stands over the
    truck lane (along Y, 4.8 m clear); cement silos with screw conveyors behind it, control cabin beside the lane.
    ORIGIN: ground, centre of the footprint.  Extent about 48 x 20 m.  Params: silos (1..3)."""
    m = b.buf()
    X = -9.5
    _pad(m, 48, 17)
    _tower(m, X - 3.6, X + 3.6, -3.2, 3.2, [0.15, 5.6], t=0.5, brace=('x0', 'x1'))
    _shed(m, 8.4, 7.6, 6.6, x=X, z=5.6, base='trim', bay=2.4, rise=1.2)
    _windows(m, '-y', X, -3.8, 8.6, n=2, pitch=3)
    _windows(m, '+y', X, 3.8, 8.6, n=2, pitch=3)
    m.lathe([(0.45, 5.05), (1.2, 5.8)], axis='Z', at=(X, 0, 0), mat='metal', segs=14)
    m.cyl(0.55, 0.3, axis='Z', at=(X, 0, 5.1), mat='accent', segs=14)
    _gallery(m, (13.5, 0, 2.2), (X + 4.2, 0, 9.0), w=2.4)
    _bent(m, 4, 0, 4.0, w=2.0)
    for i, mt in enumerate(('rock', 'cargo', 'concrete')):
        x = 13.2 + 4.1 * i
        _hopper(m, x, 1.9, 4.6, 3.9, 4.0, load=mt, seed=20 + i)
        for sx in (-1.7, 1.7):
            for s in (-1, 1):
                m.beam((x + sx, s * 1.8, 0.15), (x + sx, s * 1.8, 4.2), 0.24, mat='trim')
    _belt(m, (22.8, 0, 1.3), (13.0, 0, 1.3), w=1.0, load='cargo')
    # loading ramp for the wheel loader on the -Y side of the bins
    m.extrude([(-8.2, 0), (-2.1, 0), (-2.1, 2.4), (-3.4, 2.4)], 12.4, plane='YZ', at=(17.3, 0, 0), mat='concrete')
    ys = {1: [0], 2: [-2.6, 2.6], 3: [-5.0, 0, 5.0]}[silos]
    for i, y in enumerate(ys):
        x = X - 9.0
        b.add(scenery_silo(fill_side=180.0), at=(x, y, 0.1), name=f"silo{i}")
        p, q = (x, y, 4.3), (X - 3.4, y * 0.42, 10.6)
        d = _plan(p, q)
        inc = degrees(atan2(q[2] - p[2], d))
        b.add(scenery_screw(length=round(hypot(d, q[2] - p[2]), 1)), at=p, rot=(0, -inc, degrees(atan2(q[1] - p[1], d))), name=f"screw{i}")
    m.box((3.4, 2.8, 2.9), at=(X + 6.6, 6.3, 0.1), origin='b', mat='white')
    _cabin(m, 4.0, 3.2, 2.7, X + 6.6, 6.3, 3.0)
    b.add(stairs(rise=2.9, run=3.4), at=(X + 12.0, 6.3, 0.15), rot=(0, 0, 180), name="stairs")
    m.cyl(1.3, 3.6, axis='Z', at=(X + 7, -6, 1.95), mat='white', segs=16)      # water tank
    m.cyl(1.36, 0.3, axis='Z', at=(X + 7, -6, 3.2), mat='trim', segs=16)
    m.pipe([(X + 6, -6, 0.6), (X + 3.8, -6, 0.6), (X + 3.8, -3.6, 0.6), (X + 3.8, -3.6, 7)], 0.12)
    b.commit("plant", m)
    b.light("lane", 'wall', at=(X, -3.4, 5.2), pitch=-60, yaw=-90, range=14)
    b.light("lane2", 'wall', at=(X, 3.4, 5.2), pitch=-60, yaw=90, range=14)


@part("Mine.RotaryKiln")
def mine_rotary_kiln(b):
    """Rotary kiln (lime or cement): a 40 m drum turning slowly on three concrete piers, cyclone preheater tower and chimney
    at the feed end (-X), firing hood and cooler building at the hot end (+X).
    ORIGIN: ground, centre of the footprint.  Extent about 76 x 16 m.  Joints: drum (roll, no limits)."""
    m = b.buf()
    k = tan(radians(2.0))
    zc = lambda x: 10.4 - k * x
    _pad(m, 16, 15, -29)
    _pad(m, 17, 13, 28)
    for x in (-14.0, 0.0, 14.0):
        h = zc(x) - 3.55
        m.box((4.0, 7.0, 1.0), at=(x, 0, -0.5), origin='b', mat='concrete')
        m.box((2.6, 5.2, h), at=(x, 0, 0), origin='b', mat='concrete')
        m.box((3.6, 6.2, 0.4), at=(x, 0, h), origin='b', mat='concrete')
        for s in (-1, 1):
            m.cyl(0.65, 0.9, axis='X', at=(x, s * 1.58, zc(x) - 2.72), mat='dark', segs=14)
            for sx in (-0.75, 0.75):
                m.box((0.35, 0.9, 0.9), at=(x + sx, s * 1.58, h + 0.35), origin='b', mat='trim')
        e = [(x - 1.75, -3.05), (x + 1.75, -3.05), (x + 1.75, 3.05), (x - 1.75, 3.05), (x - 1.75, -3.05)]
        m.handrail([(px, py, h + 0.4) for px, py in e])
        b.add(ladder(height=round(h - 0.1, 1), cage=False), at=(x + 1.3, 1.6, 0.45), name=f"ladder{int(x)}")
    # drive beside the middle pier
    m.box((2.4, 2.6, zc(3) - 3.6), at=(3.0, 4.3, -0.2), origin='b', mat='concrete')
    m.box((1.9, 1.3, 1.1), at=(3.0, 4.2, zc(3) - 3.8), origin='b', mat='trim')
    m.cyl(0.5, 1.0, axis='X', at=(3.0, 3.1, zc(3) - 2.2), mat='metal', segs=12)
    # preheater tower with cyclones
    top = 34.0
    _tower(m, -35, -22.6, -5, 5, [0.15, 7.0, 13.8, 20.6, 27.4, top], t=0.6, mat='white', brace=('y0', 'y1'))
    for z in (13.8, 20.6, 27.4, top):
        m.box((13.4, 11.0, 0.25), at=(-28.8, 0, z - 0.2), origin='b', mat='metal')
        m.handrail([(-35.4, -5.4, z + 0.05), (-22.2, -5.4, z + 0.05), (-22.2, 5.4, z + 0.05), (-35.4, 5.4, z + 0.05), (-35.4, -5.4, z + 0.05)], post_every=3.4)
    for i, z in enumerate((7.6, 14.4, 21.2, 28.0)):
        for s in ((-1, 1) if i == 3 else (1,) if i % 2 else (-1,)):
            x, y, rr = -28.8, s * 2.1, 1.7 if i == 3 else 2.2
            m.lathe([(0.35, 0), (rr, 3.2), (rr, 5.6), (rr * 0.5, 6.2)], axis='Z', at=(x, y, z), mat='body', segs=18)
            if i == 3:
                m.pipe([(x, y, z + 6.0), (x, y, z + 7.2), (x - 3.2, 0, z + 7.6)], 0.6, mat='metal', segs=10)
                continue
            m.pipe([(x, y, z + 6.0), (x, y, z + 6.5), (x + 3.8, 0, z + 6.7), (x + 3.8, 0, z + 11.2)], 0.6, mat='metal', segs=10)
            for y2 in ((-1.6, 1.6) if i == 2 else (-y,)):       # riser into the cyclone above
                m.tube((x + 3.8, 0, z + 11.2), (x, y2, z + 11.2), 0.6, mat='metal', segs=10)
    m.pipe([(-32.0, 0, 35.6), (-37.3, 0, 35.6), (-37.3, 0, 7.5)], 0.75, mat='metal', segs=10)
    m.box((4.4, 5.2, 6.4), at=(-21.4, 0, zc(-21) - 3.4), origin='b', mat='body')  # smoke chamber
    m.box((3.0, 4.0, zc(-21) - 3.4), at=(-21.4, 0, 0), origin='b', mat='concrete')
    _pad(m, 5, 5, -40)
    m.box((4.6, 2.0, 2.0), at=(-38.0, 0, 6.5), origin='b', mat='trim')
    m.box((1.2, 1.2, 6.5), at=(-37.3, 0, 0), origin='b', mat='concrete')
    _stack(m, -40.4, 0, 0.1, 48, 1.6)
    _stairtower(b, m, -28.8, 6.4, 27.2)
    # firing hood, cooler, burner
    _shed(m, 15, 9, 6.0, x=28.5, rise=0, bay=3)
    _door(m, '+x', 36, 0, w=4, h=4.4)
    _windows(m, '-y', 28.5, -4.5, 2.6, n=4, pitch=3.2)
    _windows(m, '+y', 28.5, 4.5, 2.6, n=4, pitch=3.2)
    m.box((4.0, 5.6, 7.0), at=(21.8, 0, 6.2), origin='b', mat='body')
    m.box((4.1, 5.7, 0.4), at=(21.8, 0, 12.4), origin='b', mat='trim')
    m.box((3.4, 5.0, 6.4), at=(21.6, 0, 0), origin='b', mat='concrete')
    m.tube((23.6, 0, zc(22)), (31.0, 0, zc(22) + 0.6), 0.32, mat='accent', segs=10)
    m.box((1.8, 1.6, 3.6), at=(30.4, 0, 6.3), origin='b', mat='trim')
    m.handrail([(24.2, -4.3, 6.8), (35.8, -4.3, 6.8), (35.8, 4.3, 6.8), (24.2, 4.3, 6.8)])
    _lamp(b, m, '+x', 36, 0, 5.3)
    _lamp(b, m, '-y', 28.5, -4.5, 5.0)
    b.commit("plant", m)
    j = b.joint("drum", 'roll', at=(0, 0, zc(0)), rot=(0, 2.0, 0), rate=12)
    d = b.buf()
    d.cyl(2.0, 40.5, axis='X', mat='body', segs=24)
    for x in (-14.0, 0.0, 14.0):
        d.cyl(2.12, 1.8, axis='X', at=(x, 0, 0), mat='body', segs=24)
        d.cyl(2.5, 0.7, axis='X', at=(x, 0, 0), mat='metal', segs=28)
    d.cyl(2.75, 0.5, axis='X', at=(3.0, 0, 0), mat='metal', segs=28)
    for i in range(14):
        a = 2 * pi * i / 14
        d.box((0.5, 0.3, 0.3), at=(3.0, 2.8 * cos(a), 2.8 * sin(a)), rot=(degrees(a), 0, 0), mat='metal')
    for i in range(24):                                         # shell plates: they make the turning visible
        a = 137.5 * i
        x = -18.5 + 1.6 * i
        if min(abs(x - q) for q in (-14, 0, 3, 14)) > 1.4:
            d.box((1.0, 0.8, 0.12), at=(x, 2.0 * cos(radians(a)), 2.0 * sin(radians(a))), rot=(a - 90, 0, 0), mat='trim' if i % 3 else 'white')
    b.commit("drum", d, parent=j)
    _smoke(b, 0, (-40.4, 0, 48.6), 1.5)
    b.light("tower", 'flood', at=(-22.0, 0, 27.0), pitch=-60)


@part("Mine.LimeKiln")
def mine_lime_kiln(b):
    """Pair of vertical shaft kilns for lime: steel shells on a concrete base, linked at the top by a charging house that an
    inclined skip hoist serves; lime silo beside them.
    ORIGIN: ground, centre of the footprint.  Extent about 34 x 17 m."""
    m = b.buf()
    X = 3.0
    _pad(m, 16, 17, X)
    _shed(m, 9, 14, 5.6, x=X, rise=0, bay=3, mat='concrete')
    _door(m, '+x', X + 4.5, -4.2, w=3.6, h=4)
    for y in (-3.6, 3.6):
        m.lathe([(2.0, 5.6), (2.9, 8.0), (2.9, 18.6), (2.3, 20.2), (2.3, 22.0)], axis='Z', at=(X, y, 0), mat='body', segs=22)
        for z in (9.6, 12.2, 14.8, 17.4):
            m.cyl(2.98, 0.24, axis='Z', at=(X, y, z), mat='body', segs=22)
        for z in (11.0, 16.2):                                  # firing platforms
            m.lathe([(2.95, 0), (3.95, 0), (3.95, 0.14), (2.95, 0.14), (2.95, 0)], axis='Z', at=(X, y, z), mat='metal', segs=22, caps=False)
            m.handrail([(X + 3.85 * cos(a), y + 3.85 * sin(a), z + 0.14) for a in
                        [(-0.5 if y < 0 else 0.5) * pi + pi * (i - 6) / 7.2 for i in range(13)]], post_every=3.0)
        for a in range(0, 360, 45):
            m.box((0.5, 0.35, 0.35), at=(X + 2.95 * cos(radians(a)), y + 2.95 * sin(radians(a)), 12.9 if a % 90 else 13.2),
                  rot=(0, 0, a), mat='trim')
    m.tube((X, -1.0, 9.6), (X, 1.0, 9.6), 1.0, mat='body', segs=14)
    _shed(m, 7.4, 13.6, 4.6, x=X, z=21.6, base='trim', bay=2.6, rise=0)
    _windows(m, '+x', X + 3.7, 0, 23.4, n=4, pitch=3)
    _stack(m, X + 1.6, -2.4, 26.2, 7, 0.6)
    _stack(m, X + 1.6, 2.4, 26.2, 7, 0.6)
    # skip hoist
    a, c = (-16.0, 0.4), (X - 3.4, 23.4)
    for s in (-1, 1):
        m.beam((a[0], s * 0.9, a[1]), (c[0], s * 0.9, c[1]), 0.22, 0.45, mat='trim')
    f = lambda t: (a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t)
    for i in range(11):
        x, z = f(i / 10.5)
        m.beam((x, -0.9, z), (x, 0.9, z), 0.14, mat='trim')
        if i < 10:
            x2, z2 = f((i + 1) / 10.5)
            m.beam((x, -0.9, z), (x2, 0.9, z2), 0.1, mat='trim')
    _bent(m, *[f(0.45)[0], 0, f(0.45)[1] - 0.2], w=2.0)
    ang = degrees(atan2(c[1] - a[1], c[0] - a[0]))
    x, z = f(0.3)
    m.box((2.2, 1.5, 1.3), at=(x - 0.7, 0, z + 0.75), rot=(0, -ang, 0), mat='accent')
    _pad(m, 4.5, 5.0, -15.2)
    m.box((3.0, 0.4, 1.6), at=(-15.0, 1.9, 0.1), origin='b', mat='concrete')
    m.box((3.0, 0.4, 1.6), at=(-15.0, -1.9, 0.1), origin='b', mat='concrete')
    _heap(m, [(-13.5, 6.0)], 2.6, mat='concrete', seed=8, segs=14)
    _pad(m, 6, 6, 14)                                           # lime silo with its own loading chute
    _tower(m, 12.0, 16.0, -2.0, 2.0, [0.15, 5.0], t=0.35, brace=('x0', 'x1'))
    m.lathe([(0.4, 4.4), (2.5, 6.8), (2.5, 15.0), (0.4, 16.0), (0, 16.0)], axis='Z', at=(14, 0, 0), mat='white', segs=20)
    m.cyl(2.56, 0.6, axis='Z', at=(14, 0, 14.0), mat='trim', segs=20)
    m.beam((X + 4.5, 0, 3.6), (12.6, 0, 15.8), 0.9, 0.9, mat='metal')
    m.box((1.4, 1.4, 1.0), at=(13.2, 0, 16.2), mat='metal')
    b.add(ladder(height=15.8), at=(X, -3.6 - 2.95, 5.8), rot=(0, 0, -90), name="ladder")
    _lamp(b, m, '+x', X + 4.5, -4.2, 4.9)
    b.commit("kilns", m)
    _smoke(b, 0, (X + 1.6, -2.4, 33.4), 0.6)
    _smoke(b, 2, (X + 1.6, 2.4, 33.4), 0.6)
    b.light("top", 'flood', at=(X + 4.4, 0, 21.4), pitch=-65)


# ----------------------------------------------------------------------------------------------
# water and tailings
# ----------------------------------------------------------------------------------------------
@part("Mine.Thickener")
def mine_thickener(b, d=25.0):
    """Tailings thickener: round concrete tank full of water with a bridge that creeps round on the rim, driving the rakes; feed
    launder on trestles to the centre well, underflow pump house, stair to the rim walkway.
    ORIGIN: ground, centre of the tank.  Extent x -24..14, y +-16.  Params: d (inside).  Joint: arm (yaw, no limits)."""
    R, H = d / 2, 3.0
    m = b.buf()
    m.lathe([(R + 0.45, -0.5), (R + 0.45, H), (R, H), (R, -0.5), (R + 0.45, -0.5)], axis='Z', segs=40, mat='concrete', caps=False)
    m.lathe([(R - 0.9, H - 0.9), (R - 0.9, H - 0.25), (R - 1.1, H - 0.25), (R - 1.1, H - 0.9), (R - 0.9, H - 0.9)], axis='Z', segs=40,
            mat='white', caps=False)                            # overflow weir
    m.cyl(R + 0.1, 0.1, axis='Z', at=(0, 0, H - 0.6), segs=40, mat='water')
    m.lathe([(R + 0.4, H - 0.12), (R + 1.4, H - 0.12), (R + 1.4, H), (R + 0.4, H), (R + 0.4, H - 0.12)], axis='Z', segs=40, mat='metal', caps=False)
    _rail_ring(m, 0, 0, H, R + 1.35, 40)
    for i in range(20):                                         # wall buttresses carry the walkway
        a = 18.0 * i
        x, y = _turn(R + 0.75, 0, a)
        m.box((0.7, 0.35, H + 0.38), at=(x, y, -0.5), rot=(0, 0, a), origin='b', mat='concrete')
    m.cyl(0.9, H + 0.3, axis='Z', at=(0, 0, (H + 0.3) / 2), mat='concrete', segs=16)
    # feed launder, well above the turning bridge
    _pad(m, 4, 5, -21.5)
    zf = H + 4.0
    c = MeshBuf()
    c.extrude([(-0.55, -0.6), (0.55, -0.6), (0.55, 0.25), (0.4, 0.25), (0.4, -0.45), (-0.4, -0.45), (-0.4, 0.25), (-0.55, 0.25)], 22.5,
              plane='YZ', at=(11.25, 0, 0), mat='body')
    c.box((22.4, 0.8, 0.06), at=(11.2, 0, 0), mat='water')
    c.box((22.4, 0.8, 0.08), at=(11.2, 1.0, 0.1), mat='metal')
    c.handrail([(0, 1.4, 0.14), (22.4, 1.4, 0.14)], post_every=2.8)
    c.truss((0.2, 0, -1.0), (22.2, 0, -1.0), 1.0, 0.8, chord=0.12, brace=0.07, bays=16)
    m.merge(c, at=(-22, 0, zf))
    _bent(m, -21.4, 0, zf - 1.4, w=1.6)
    _bent(m, -R - 2.4, 0, zf - 1.4, w=1.6)
    m.cyl(0.4, 1.7, axis='Z', at=(0, 0, zf - 1.3), mat='metal', segs=12)
    m.box((1.4, 1.5, 0.9), at=(0.2, 0, zf - 0.4), mat='trim')
    # underflow pumps, overflow pipe, stair
    _pad(m, 7, 6, -R - 3.6, 9.2)
    _shed(m, 5, 4, 3.0, x=-R - 3.6, y=9.2, bay=0)
    _door(m, '+y', -R - 3.6, 11.2)
    _windows(m, '-x', -R - 6.1, 9.2, 1.4)
    m.pipe([(-8.0, 6.5, 0.6), (-R - 2.0, 9.2, 0.6)], 0.25)
    m.pipe([(R * 0.7, -R * 0.7 - 0.2, 2.2), (R * 0.7 + 1.6, -R * 0.7 - 1.8, 2.2), (R * 0.7 + 1.6, -R * 0.7 - 1.8, -0.4)], 0.35)
    st = stairs(rise=2.9, run=3.4, width=0.9)
    b.add(st, at=(2.2, R + 1.9, 0.1), rot=(0, 0, 180), name="stairs")
    m.box((1.2, 1.1, 0.1), at=(-1.8, R + 1.75, H - 0.05), mat='metal')
    _pad(m, 2.0, 2.0, 2.6, R + 1.9, h=0.08)
    _lamp(b, m, '+y', -R - 3.6, 11.2, 2.7)
    b.commit("tank", m)
    j = b.joint("arm", 'yaw', at=(0, 0, H + 0.35), rate=2)
    a = b.buf()
    a.cyl(1.3, 0.35, axis='Z', at=(0, 0, 0.12), mat='trim', segs=20)
    a.lathe([(2.4, -1.5), (2.4, -0.05), (2.25, -0.05), (2.25, -1.5), (2.4, -1.5)], axis='Z', mat='body', segs=22, caps=False)
    L = R + 0.2
    for s in (-1, 1):
        a.box((L, 0.18, 0.7), at=(L / 2, s * 0.75, 0.35), mat='body')
        a.handrail([(0, s * 0.8, 0.72), (L + 0.2, s * 0.8, 0.72)], post_every=2.4)
        a.box((0.2, 0.18, 0.5), at=(-2.2, s * 0.75, 0.2), mat='body')
        a.box((2.3, 0.18, 0.3), at=(-1.15, s * 0.75, 0.3), mat='body')
    a.box((L, 1.4, 0.08), at=(L / 2, 0, 0.68), mat='metal')
    for i in range(5):                                          # rake hangers reaching into the water
        x = 3.2 + 1.9 * i
        a.beam((x, 0, 0.1), (x, 0, -1.4), 0.14, mat='metal', up=(1, 0, 0))
        if i < 4:
            a.beam((x, 0, 0.1), (x + 1.9, 0, -0.8), 0.1, mat='metal')
    a.box((1.1, 1.2, 1.1), at=(R - 0.6, 0, 1.25), mat='trim')
    for s in (-1, 1):
        a.cyl(0.36, 0.25, axis='X', at=(R + 0.22, s * 0.95, 0.02), mat='dark', segs=12)
    b.commit("bridge", a, parent=j)


@part("Mine.PumpStation")
def mine_pump_station(b):
    """Mine water station: two dewatering pumps on a slab feeding a manifold, the pipeline from the pit (-X) and a round
    storage tank with a gauge board.
    ORIGIN: ground, centre of the footprint.  Extent about 34 x 11 m."""
    m = b.buf()
    _pad(m, 11, 10, -4)
    for i, y in enumerate((-2.6, 2.6)):
        b.add(scenery_pump(), at=(-5.4, y, 0.15), rot=(0, 0, 180), name=f"pump{i}")
        m.pipe([(-7.25, y, 2.4), (-7.25, y, 3.0), (-2.2, y, 3.0), (-2.2, y, 0.9)], 0.22, mat='metal', segs=10)
        m.cyl(0.42, 0.25, axis='Z', at=(-2.2, y, 1.7), mat='trim', segs=12)
        m.cyl(0.3, 0.08, axis='X', at=(-1.85, y, 1.9), mat='red', segs=12)
        m.pipe([(-8.9, y, 0.5), (-10.6, y, 0.5), (-11.8, 0, 0.5)], 0.26, mat='dark', segs=10)
    m.pipe([(-11.8, 0, 0.5), (-17.0, 0, 0.5)], 0.32, mat='dark', segs=10)
    m.pipe([(-2.2, -3.2, 0.75), (-2.2, 3.2, 0.75)], 0.34, mat='metal', segs=10)
    m.pipe([(-2.2, 0, 0.75), (2.6, 0, 0.75), (2.6, 0, 3.6), (4.6, 0, 3.6)], 0.3, mat='metal', segs=10)
    for x in (-15.0, -12.4, 0.2):
        m.box((0.4, 1.1, 0.7), at=(x, 0, -0.3), origin='b', mat='concrete')
    r = 5.0
    _pad(m, 11, 11, 9.2)
    m.lathe([(r, 0.1), (r, 3.4), (r - 0.12, 3.4), (r - 0.12, 0.1)], axis='Z', at=(9.2, 0, 0), segs=32, mat='body', caps=False)
    for z in (0.9, 1.7, 2.5):
        m.lathe([(r, z - 0.06), (r + 0.08, z - 0.06), (r + 0.08, z + 0.06), (r, z + 0.06)], axis='Z', at=(9.2, 0, 0), segs=32, mat='body', caps=False)
    m.lathe([(r - 0.2, 3.35), (r + 0.12, 3.35), (r + 0.12, 3.55), (r - 0.2, 3.55), (r - 0.2, 3.35)], axis='Z', at=(9.2, 0, 0), segs=32, mat='trim', caps=False)
    m.cyl(r - 0.1, 0.1, axis='Z', at=(9.2, 0, 2.9), segs=32, mat='water')
    b.add(ladder(height=3.4, cage=False), at=(9.2 + r + 0.05, 0, 0.15), name="ladder")
    m.box((0.12, 0.7, 2.6), at=(4.1, -1.8, 0.6), origin='b', mat='white')
    for k in range(5):
        m.box((0.14, 0.72, 0.1), at=(4.1, -1.8, 0.9 + 0.5 * k), mat='red')
    m.box((1.6, 0.6, 1.9), at=(-4.0, 0, 0.15), origin='b', mat='trim')            # switchgear
    m.box((1.8, 0.8, 0.1), at=(-4.0, 0, 2.05), origin='b', mat='white')
    _mast(b, m, 0.6, -4.2, 6, 150, z=0.1)
    b.commit("station", m)
    b.rig(b.empty("spray", at=(5.0, 0, 3.5)), name="spray")


# ----------------------------------------------------------------------------------------------
# small buildings
# ----------------------------------------------------------------------------------------------
@part("Mine.FanHouse")
def mine_fan_house(b):
    """Main ventilation fans: capped upcast shaft (-X), clad fan drift, motor house and two flared evase stacks blowing upwards, each with
    its rotor in sight.
    ORIGIN: ground, centre of the footprint.  Extent about 34 x 17 m.  Joints: fan, fan2 (yaw, no limits)."""
    m = b.buf()
    _pad(m, 32, 16)
    m.cyl(4.2, 4.0, axis='Z', at=(-11, 0, 2.1), mat='concrete', segs=24)
    m.lathe([(4.4, 4.0), (4.4, 4.4), (2.4, 6.0), (0, 6.0)], axis='Z', at=(-11, 0, 0), mat='body', segs=24)
    m.cyl(1.0, 0.5, axis='Z', at=(-11, 0, 6.2), mat='accent', segs=14)
    m.loft([[(-8.5, -2, 0.1), (-8.5, 2, 0.1), (-8.5, 2, 4.0), (-8.5, -2, 4.0)], [(-2, -5.4, 0.1), (-2, 5.4, 0.1), (-2, 5.4, 4.6), (-2, -5.4, 4.6)]],
           mat='concrete')
    q = lambda w, z, y, x=1.0: [(x - w, y - w, z), (x + w, y - w, z), (x + w, y + w, z), (x - w, y + w, z)]
    for i, y in enumerate((-3.7, 3.7)):
        m.box((6.2, 5.4, 4.8), at=(1.0, y, 0.1), origin='b', mat='body')
        m.box((6.3, 5.5, 0.4), at=(1.0, y, 4.7), origin='b', mat='trim')
        m.loft([q(1.9, 5.0, y), q(1.9, 6.6, y), q(3.0, 11.4, y), q(3.0, 11.8, y), q(2.85, 11.8, y), q(1.75, 6.6, y), q(1.75, 5.2, y)],
               mat='white', caps=False)
        m.box((3.6, 3.6, 0.1), at=(1.0, y, 8.2), mat='metal')
        m.box((5.0, 5.0, 0.1), at=(1.0, y, 10.0), mat='dark')
        for s in (-1, 1):                                       # stiffeners
            m.beam((1.0 + s * 1.95, y, 5.0), (1.0 + s * 3.05, y, 11.6), 0.2, 0.2, mat='trim', up=(0, 1, 0))
        j = b.joint("fan" + ("2" if i else ""), 'yaw', at=(1.0, y, 11.0), rate=240)
        f = b.buf()
        f.lathe([(0.75, -0.7), (0.75, 0.2), (0.45, 0.65), (0, 0.8)], axis='Z', mat='accent', segs=14)
        for k in range(8):
            a = 45 * k
            x2, y2 = _turn(1.6, 0, a)
            f.box((1.8, 0.7, 0.08), at=(x2, y2, 0), rot=(28, 0, a), mat='metal')
        b.commit(f"rotor{i}", f, parent=j)
    _shed(m, 9, 13, 5.6, x=9.6, rise=1.4, bay=3)
    _door(m, '+x', 14.1, 0, w=3.6, h=4)
    _windows(m, '+x', 14.1, -4.2, 2.0, w=1.6, h=1.6)
    _windows(m, '+x', 14.1, 4.2, 2.0, w=1.6, h=1.6)
    for f, y in (('+y', 6.5), ('-y', -6.5)):
        _windows(m, f, 9.6, y, 2.0, w=1.6, h=1.6, n=2, pitch=3)
    m.box((3, 1.6, 2.0), at=(-8, 6.4, 0.1), origin='b', mat='trim')               # transformer
    for x in (-8.9, -8, -7.1):
        m.cyl(0.16, 0.7, axis='Z', at=(x, 6.4, 2.4), mat='white', segs=8)
    _lamp(b, m, '+x', 14.1, 0, 4.9)
    _lamp(b, m, '-y', -1.0, -6.4, 4.0)
    b.commit("house", m)


@part("Mine.Magazine")
def mine_magazine(b):
    """Explosives magazine: small windowless concrete store with red doors behind a grassed earth bund on three sides,
    lightning masts at the corners and a fence with a gate across the front (+X).
    ORIGIN: ground, centre of the footprint.  Extent about 25 x 23 m."""
    m = b.buf()
    _heap(m, [(6.6, -7.4), (-5.0, -7.4), (-7.6, -4.8), (-7.6, 4.8), (-5.0, 7.4), (6.6, 7.4)], 3.0, mat='leaf', repose=38, seed=9, segs=12)
    _pad(m, 13, 7.4, 3.0)
    _shed(m, 7.5, 5.6, 3.2, x=0.6, mat='concrete', base=None, bay=0, band='red', rise=0.6)
    _door(m, '+x', 4.35, 0, w=2.2, h=2.5, mat='red')
    m.box((0.12, 0.9, 0.9), at=(4.42, 1.95, 2.0), rot=(45, 0, 0), mat='accent')
    for y in (-1.8, 1.8):
        m.box((0.6, 0.6, 0.5), at=(0.6, y, 3.8), origin='b', mat='metal')
    for x in (-3.6, 4.6):
        for y in (-3.4, 3.4):
            m.tube((x, y, 0), (x, y, 8.0), 0.09, r2=0.04, segs=6)
            m.box((0.5, 0.5, 0.6), at=(x, y, -0.4), origin='b', mat='concrete')
    x = 10.6                                                    # fence
    for i in range(9):
        y = -10 + 2.5 * i
        m.box((0.1, 0.1, 2.4), at=(x, y, -0.2), origin='b', mat='metal')
    for z in (0.3, 1.2, 2.1):
        for s in (-1, 1):
            m.box((0.06, 7.5, 0.06), at=(x, s * 6.25, z), mat='metal')
    for s in (-1, 1):
        for z in (0.35, 1.2, 2.05):
            m.box((0.08, 2.3, 0.1), at=(x, s * 1.2, z), mat='red')
        m.box((0.12, 0.7, 0.7), at=(x, s * 4.0, 1.5), mat='white')
        m.box((0.16, 0.4, 0.4), at=(x, s * 4.0, 1.5), mat='red')
    _lamp(b, m, '+x', 4.35, -1.9, 3.0)
    b.commit("magazine", m)


@part("Mine.Office")
def mine_office(b):
    """Mine office: two-storey block with ribbon windows, glazed entrance under a canopy (+X), planted beds and a flagpole.
    ORIGIN: ground, centre of the footprint.  Extent about 21 x 29 m."""
    m = b.buf()
    _pad(m, 20, 28)
    X = -2.5
    _shed(m, 12, 25, 7.4, x=X, rise=0, bay=0)
    for z in (1.4, 5.0):
        for f, x, y, w, n, p in (('+x', X + 6, 0, 2.0, 9, 2.7), ('-x', X - 6, 0, 2.0, 9, 2.7), ('+y', X, 12.5, 2.0, 4, 2.7), ('-y', X, -12.5, 2.0, 4, 2.7)):
            _windows(m, f, x, y, z, w=w, h=1.5, n=n, pitch=p)
    m.box((12.1, 25.1, 0.35), at=(X, 0, 3.65), mat='white')
    m.box((1.2, 5.6, 8.6), at=(X + 6.1, 0, 0.15), origin='b', mat='white')        # entrance bay
    _panel(m, '+x', X + 6.7, 0, 0.5, 4.4, 7.4, 'glass', 0.08)
    for y in (-1.1, 0, 1.1):
        _panel(m, '+x', X + 6.7, y, 0.5, 0.12, 7.4, 'trim', 0.12)
    _panel(m, '+x', X + 6.7, 0, 2.9, 4.4, 0.25, 'trim', 0.12)
    m.box((3.4, 6.4, 0.25), at=(X + 8.3, 0, 3.2), mat='trim')
    for y in (-2.9, 2.9):
        m.box((0.2, 0.2, 3.0), at=(X + 9.7, y, 0.15), origin='b', mat='white')
    for y in (-8.2, 8.2):
        m.box((1.4, 8.0, 0.35), at=(X + 7.2, y, 0.1), origin='b', mat='white')
        m.box((1.1, 7.7, 0.95), at=(X + 7.2, y, 0.1), origin='b', mat='leaf')
        for k in range(4):
            m.box((0.5, 0.5, 0.2), at=(X + 7.2, y - 2.7 + 1.8 * k, 1.05), origin='b', mat='flower')
    for x, y in ((X - 2, -6), (X + 1.5, 4)):
        m.box((3, 2.2, 1.3), at=(x, y, 7.6), origin='b', mat='metal')
    m.tube((7.4, 11.5, 0), (7.4, 11.5, 10.5), 0.08, r2=0.05, segs=6, mat='white')
    m.box((0.2, 0.2, 0.2), at=(7.4, 11.5, 10.5), mat='accent')
    b.rig(b.empty("flag", at=(7.4, 11.5, 10.2)), name="flag")
    b.commit("office", m)
    b.light("door", 'wall', at=(X + 8.6, 0, 3.0), pitch=-70, range=14)


@part("Mine.Bathhouse")
def mine_bathhouse(b):
    """Bathhouse row (change rooms and lamp room): long brick building with roof ventilators, high windows, three doors and a boiler house
    with its chimney at the -Y end.
    ORIGIN: ground, centre of the footprint.  Extent about 15 x 46 m."""
    m = b.buf()
    _pad(m, 14.5, 46)
    _shed(m, 36, 10, 4.8, y=3.5, yaw=90, mat='brick', band='white', bay=0, rise=2.0)
    _windows(m, '-x', -5.0, 3.5, 2.5, w=1.8, h=1.3, n=12, pitch=2.85)
    for y0 in (-11.5, 3.5, 18.5):
        _door(m, '+x', 5.0, y0, w=1.8, h=2.5)
        m.box((1.6, 3.0, 0.16), at=(5.8, y0, 3.0), mat='trim')
        _lamp(b, m, '+x', 5.0, y0 + 2.0, 2.9, light=y0 != 3.5)
    for y0 in (-4.0, 11.0):
        _windows(m, '+x', 5.0, y0, 2.1, w=1.8, h=1.7, n=4, pitch=2.9)
    _windows(m, '+y', 0, 21.5, 2.1, w=1.8, h=1.7, n=2, pitch=3.6)
    for k in range(5):                                          # ridge ventilators
        y = 3.5 + (k - 2) * 6.6
        m.box((1.5, 1.9, 1.5), at=(0, y, 6.6), origin='b', mat='white')
        m.extrude([(-1.1, 0), (1.1, 0), (0, 0.6)], 2.3, at=(0, y, 8.1), mat='roof')
        for s in (-1, 1):
            m.box((0.06, 1.4, 0.8), at=(s * 0.76, y, 7.2), origin='b', mat='trim')
    _shed(m, 8, 6.6, 6.0, y=-18.4, mat='brick', band='white', bay=0, rise=1.4)
    _door(m, '+x', 4, -18.4, w=2.8, h=3.2)
    m.box((1.8, 1.8, 1.2), at=(-2.0, -20.0, 5.6), origin='b', mat='white')
    _stack(m, -2.0, -20.0, 6.0, 12, 0.65, mat='brick')
    b.commit("row", m)
    _smoke(b, 0, (-2.0, -20.0, 18.3), 0.4)


@part("Mine.Portal")
def mine_portal(b):
    """Decline portal: arched concrete tunnel mouth (6 m wide, 5.5 m high) in the rock face of a grassed hill, with wing walls, vent
    duct and lamps.
    ORIGIN: ground, centre of the footprint; the mouth faces +X.  Extent x -17..17, y +-13."""
    m = b.buf()
    xr, H = 6.0, 10.5                                           # rock face, crest
    R = H / tan(radians(42))
    _heap(m, [(xr, 0), (2.0, 0), (-1.5, 0.8), (-5.0, 0)], H, mat='leaf', repose=42, seed=12, segs=18, cut=True)
    rnd = random.Random(5)
    for k in range(14):                                         # outcrops
        a, f = rnd.uniform(95, 265), rnd.uniform(0.35, 0.9)
        x, y = _turn(R * f, 0, a)
        s = rnd.uniform(0.9, 2.0)
        m.box((1.6 * s, 1.2 * s, s), at=(x - 4.5, y, H * (1 - f)), rot=(rnd.uniform(-20, 20), rnd.uniform(-20, 20), rnd.uniform(0, 90)),
              mat='rock', taper=(0.7, 0.65))
    arc = lambda r: [(r * cos(radians(a)), 2.5 + r * sin(radians(a))) for a in range(0, 181, 20)]
    side = [(R * f * 1.04, H * z + 0.2) for f, z in reversed(HEAP)]
    face = [(side[0][0], -0.5)] + side + [(-y, z) for y, z in reversed(side[:-1])] + [(-side[0][0], -0.5), (-3.5, -0.5)] + arc(3.5)[::-1] + [(3.5, -0.5)]
    m.extrude(face, 1.0, plane='YZ', at=(xr, 0, 0), mat='rock')
    for k in range(9):                                          # broken ledges on the face
        y = -8 + 2 * k
        z = 5.6 if abs(y) < 4.5 else 1.6 + 0.4 * (k % 3)
        m.box((1.5, 2.4, 1.2 + 0.3 * (k % 2)), at=(xr + 0.2, y, z + 0.5 * (k % 2) + (1.4 if abs(y) < 2.5 else 0)), rot=(8 * (k % 3) - 8, 6, 5 * (k % 4) - 8),
              mat='rock')
    ring = [(4.1, 0)] + arc(4.1) + [(-4.1, 0), (-3.0, 0)] + arc(3.0)[::-1] + [(3.0, 0)]
    _pad(m, 11, 13, xr + 5.2)
    _pad(m, 6, 7, xr - 3.0)
    m.extrude(ring, 8.0, plane='YZ', at=(xr - 1.4, 0, 0), mat='concrete')
    m.extrude(ring, 0.5, plane='YZ', at=(xr + 2.8, 0, 0), mat='white')
    m.extrude([(3.0, 0.05)] + arc(3.0) + [(-3.0, 0.05)], 0.1, plane='YZ', at=(xr - 5.3, 0, 0), mat='dark')
    for x in (xr - 4.0, xr - 1.4, xr + 1.2):                    # tunnel lamps
        m.box((0.9, 0.35, 0.12), at=(x, 0, 5.36), mat='lens')
    for s in (-1, 1):
        m.extrude([(xr, -0.5), (xr + 7.6, -0.5), (xr + 7.6, 0.9), (xr + 2.4, 4.4), (xr, 4.4)], 0.6, at=(0, s * 4.7, 0), mat='concrete')
        m.beam((xr + 2.4, s * 4.7, 4.5), (xr + 7.6, s * 4.7, 1.0), 0.7, 0.2, mat='white')
        m.box((0.2, 0.2, 1.0), at=(xr + 8.4, s * 3.6, 0.15), origin='b', mat='accent')
    m.cyl(0.55, 9.6, axis='X', at=(xr - 0.4, -1.75, 4.05), mat='accent', segs=12)   # vent duct with its fan
    m.cyl(0.75, 1.8, axis='X', at=(xr + 5.0, -1.75, 4.05), mat='trim', segs=14)
    for y in (-2.05, -1.45):
        m.box((0.2, 0.2, 3.4), at=(xr + 5.0, y, 0.1), origin='b', mat='metal')
    _mast(b, m, xr + 7.2, 5.7, 6, -120, light=False)
    b.commit("portal", m)
    b.light("tunnel", 'wall', at=(xr - 3.0, 0, 5.2), pitch=-60, range=14)
    b.light("mouth", 'wall', at=(xr + 3.2, 0, 6.2), pitch=-55, range=16)


@part("Mine.AggregateBays")
def mine_aggregate_bays(b, bays=4, filled=True):
    """Aggregate storage bays: P.Scenery.PushWalls on a slab, each bay holding a different stone or sand.  Open to +X.
    ORIGIN: ground, centre of the footprint.  Extent x +-8, y +-(4 bays + 1).  Params: bays (2..4), filled."""
    W, D = 8.0, 10.0
    m = b.buf()
    _pad(m, D + 6, bays * W + 2.4, h=0.12)
    b.add(scenery_push_walls(bays=bays, bay_w=W, depth=D, height=3.4), at=(4.5, 0, 0.1), rot=(0, 0, -90), name="walls")
    for i in range(bays if filled else 0):
        y = (i - (bays - 1) / 2) * W
        _heap(m, [(-2.3, y), (-0.6 + (i * 7 % 3) * 0.8, y)], 2.6, mat=('rock', 'cargo', 'concrete', 'terrain')[i], repose=38, seed=30 + i, segs=14)
    for i in range(bays + 1):                                   # painted wall ends
        m.box((0.24, 0.8, 1.9), at=(4.55, (i - bays / 2) * W, 0.1), origin='b', mat='accent')
    b.commit("heaps", m)


# ----------------------------------------------------------------------------------------------
# small pieces between the plants
# ----------------------------------------------------------------------------------------------
@part("Mine.BatchTower")
def mine_batch_tower(b):
    """Vertical concrete batching plant: octagonal aggregate bin over the mixing floor, on legs over a truck lane along X
    (6 m wide, 4 m high); bucket elevator with ground hopper on the -Y side, two cement silos on the +Y side.
    ORIGIN: ground, centre of the footprint; lane on the X axis.  Extent about 14 x 21 m, 25 m high."""
    m = b.buf()
    _pad(m, 14, 21.4, 0, -0.2)
    _tower(m, -4.4, 4.4, -3.7, 3.7, [0.15, 5.0], t=0.5, brace=('y0', 'y1'))
    _shed(m, 10.4, 9, 4.6, z=5.0, rise=0, base='trim', bay=0)
    for f, x, y, w in (('+x', 5.2, 0, 6.6), ('-y', 3.4, -4.5, 2.6), ('+y', 0, 4.5, 8)):
        _panel(m, f, x, y, 6.7, w + 0.4, 1.7, 'white', 0.05)
        _panel(m, f, x, y, 6.9, w, 1.3, 'glass', 0.1)
    m.box((1.8, 1.8, 0.8), at=(0, 0, 4.6), mat='metal', taper=(1.4, 1.4))
    m.cyl(0.45, 0.8, axis='Z', at=(0, 0, 4.4), mat='accent', segs=10)
    # aggregate bin
    A = lambda r, z: [(r * cos(radians(45 * k + 22.5)), r * sin(radians(45 * k + 22.5)), z) for k in range(8)]
    m.loft([A(3.0, 9.6), A(4.9, 11.6)], mat='metal')
    m.loft([A(4.9, 11.6), A(4.9, 19.6)], mat='body')
    m.loft([A(5.0, 11.6), A(5.0, 12.2)], mat='trim')
    m.loft([A(5.0, 18.4), A(5.0, 19.2)], mat='trim')
    m.loft([A(5.05, 19.6), A(5.05, 19.8)], mat='white')
    for x, y, _ in A(4.92, 0):
        m.box((0.24, 0.24, 6.2), at=(x, y, 12.2), origin='b', mat='white')
        m.beam((x * 0.98, y * 0.98, 9.6), (x * 0.98, y * 0.98, 11.7), 0.3, mat='body')
    m.handrail([(x, y, 19.8) for x, y, _ in A(4.8, 0) + A(4.8, 0)[:1]], post_every=2)
    _shed(m, 5.6, 4.6, 3.4, x=-0.8, z=19.8, mat='white', base=None, bay=0)
    _windows(m, '+x', 2.0, 0, 21.0, w=2.2, h=1.2)
    _windows(m, '-y', -0.8, -2.3, 21.0, n=2, pitch=2.4)
    # bucket elevator and its hopper
    m.box((1.5, 1.3, 23.4), at=(-3.2, -5.5, 0.15), origin='b', mat='trim')
    m.box((1.8, 1.6, 1.0), at=(-3.2, -5.5, 23.4), origin='b', mat='white')
    m.beam((-3.2, -5.2, 23.6), (-2.0, -2.2, 22.2), 0.8, mat='metal')
    for z in (12, 17):
        m.box((0.3, 1.8, 0.3), at=(-3.2, -4.4, z), mat='metal')
    c = MeshBuf()
    _hopper(c, 0, 1.6, 3.6, 3.4, 3.2, load='rock', seed=8)
    for sx in (-1.4, 1.4):
        for y in (-1.4, 1.4):
            c.beam((sx, y, 0.15), (sx, y, 3.2), 0.24, mat='body')
    c.beam((0, 0, 1.7), (0, 2.6, 0.8), 1.0, 0.6, mat='metal')
    m.merge(c, at=(-3.2, -8.7, 0))
    # cement silos
    for x in (-2.5, 2.5):
        _tower(m, x - 1.2, x + 1.2, 6.6, 9.0, [0.15, 5.6], t=0.24, mat='white')
        m.cyl(1.8, 11, axis='Z', at=(x, 7.8, 12.0), segs=18, mat='body')
        for z, mt in ((6.7, 'trim'), (10.2, 'body'), (13.8, 'body'), (17.0, 'trim')):
            m.cyl(1.86, 0.7 if mt == 'trim' else 0.18, axis='Z', at=(x, 7.8, z), segs=18, mat=mt)
        m.lathe([(0.3, 4.3), (1.8, 6.5)], axis='Z', at=(x, 7.8, 0), segs=18, mat='metal')
        m.lathe([(1.9, 17.5), (0.5, 18.1), (0, 18.1)], axis='Z', at=(x, 7.8, 0), segs=18, mat='roof')
        m.box((1.0, 1.0, 1.1), at=(x, 7.8, 17.9), origin='b', mat='metal')
        m.tube((x, 7.8, 4.4), (x * 0.5, 4.3, 8.4), 0.24, mat='metal', segs=8)
        m.tube((x + 1.95, 7.8, 1.0), (x + 1.95, 7.8, 17.4), 0.09, segs=6)
    _rail_ring(m, -2.5, 7.8, 17.5, 1.75, n=8)
    _rail_ring(m, 2.5, 7.8, 17.5, 1.75, n=8)
    _stairtower(b, m, 3.0, -6.4, 5.0)
    m.box((1.1, 1.0, 0.08), at=(0.85, -4.9, 5.1), mat='metal')
    _door(m, '-y', 0.85, -4.5, z=5.2, h=2.1)
    _lamp(b, m, '+x', 5.2, 0, 5.8)
    b.commit("tower", m)
    b.light("lane", 'wall', at=(0, -3.0, 4.6), pitch=-65, yaw=90, range=12)


@part("Mine.SampleStation")
def mine_sample_station(b):
    """Sampling station: house on legs around a conveyor gallery (belt level 9 m, passes along X like P.Mine.Gallery(z=9)),
    sample chute down to a small laboratory on the -Y side.
    ORIGIN: ground under the belt, middle.  Extent x +-6, y -12..6.4.  Sockets: start, end (belt level)."""
    m = b.buf()
    _pad(m, 11, 18.6, 0, -2.9)
    _tower(m, -3.4, 3.4, -2.9, 2.9, [0.15, 6.9], t=0.4)
    _shed(m, 8, 7, 5.6, z=6.9, base='trim', bay=2.7)
    for s, f in ((1, '+y'), (-1, '-y')):
        _windows(m, f, 0, s * 3.5, 9.2, w=1.8, h=1.4, n=2, pitch=2.7)
    _gallery(m, (-6, 0, 9), (6, 0, 9))
    _shed(m, 8.4, 5.4, 3.5, y=-8.6, mat='white', bay=0)          # laboratory
    _windows(m, '+x', 4.2, -8.6, 1.4, w=1.6, h=1.3, n=2, pitch=2.4)
    _windows(m, '-y', 1.2, -11.3, 1.4, w=1.8, h=1.3, n=2, pitch=2.8)
    _door(m, '-y', -2.8, -11.3)
    m.tube((1.8, -2.6, 7.2), (1.8, -7.0, 3.9), 0.4, mat='accent', segs=10)
    m.box((1.4, 1.4, 1.0), at=(1.8, -7.2, 3.6), origin='b', mat='metal')
    m.cyl(0.35, 0.9, axis='Z', at=(-2.4, -8.6, 4.5), mat='metal', segs=10)
    _stairtower(b, m, 1.0, 5.0, 6.8, yaw=180)
    m.box((1.0, 1.2, 0.08), at=(3.15, 4.0, 6.9), mat='metal')
    _door(m, '+y', 3.15, 3.5, z=7.0, h=2.0, w=1.0)
    _lamp(b, m, '-y', -2.8, -11.3, 3.0)
    _lamp(b, m, '+x', 4, -2.6, 8.4, light=False)
    b.commit("house", m)
    b.socket("start", at=(-6, 0, 9))
    b.socket("end", at=(6, 0, 9))


@part("Mine.BeltPortal")
def mine_belt_portal(b, mat='rock'):
    """Conveyor tunnel mouth: a concrete portal in a grassed mound, with a belt coming out to the 1.5 m level at +X, where
    P.Mine.Belt continues.
    ORIGIN: ground, centre of the footprint.  Extent x +-9, y +-6.  Sockets: end (belt level)."""
    m = b.buf()
    H, xw = 4.4, 0.6                                            # mound, face of the head wall
    _heap(m, [(xw - 0.4, 0), (-3.0, 0)], H, mat='leaf', repose=38, seed=9, segs=16, cut=True)
    R = H / tan(radians(38))
    m.extrude([(-R - 0.3, -0.5), (R + 0.3, -0.5), (R + 0.3, 0.3), (R * 0.45, H * 0.6 + 0.3), (0.8, H + 0.4), (-0.8, H + 0.4),
               (-R * 0.45, H * 0.6 + 0.3), (-R - 0.3, 0.3)], 0.6, plane='YZ', at=(xw - 0.3, 0, 0), mat='concrete')
    _pad(m, 8.4, 6.4, xw + 4.2)
    _panel(m, '+x', xw, 0, 0.15, 3.6, 2.9, 'white', 0.12)
    _panel(m, '+x', xw, 0, 0.15, 3.0, 2.6, 'dark', 0.16)
    for s in (-1, 1):
        m.extrude([(xw, 0), (xw + 4.2, 0), (xw + 4.2, 0.8), (xw, 3.0)], 0.4, at=(0, s * 2.4, 0), mat='concrete')
        m.extrude([(xw, 3.0), (xw + 4.2, 0.8), (xw + 4.2, 1.0), (xw, 3.2)], 0.5, at=(0, s * 2.4, 0), mat='accent')
    _belt(m, (xw - 0.2, 0, 0.95), (9.0, 0, 1.5), w=1.2, load=mat, walk=True, drive=False)
    for x in (3.0, 7.0):
        for s in (-1, 1):
            m.box((0.2, 0.2, 1.1), at=(x, s * 0.72, 0.1), origin='b', mat='body')
    _lamp(b, m, '+x', xw, 0, 3.5)
    b.commit("portal", m)
    b.socket("end", at=(9.0, 0, 1.5))


@part("Mine.Trestle")
def mine_trestle(b, z=6.0):
    """Free-standing trestle to go under a conveyor gallery or belt whose belt level is z.
    ORIGIN: ground, centre; the conveyor runs along X.  Params: z (belt level, m)."""
    m = b.buf()
    _bent(m, 0, 0, z - 1.2, mat='body', t=0.32)
    m.box((0.7, 3.4, 0.14), at=(0, 0, z - 1.17), mat='trim')
    b.commit("trestle", m)


@part("Mine.CementSilo")
def mine_cement_silo(b):
    """Cement silo on four legs over its screw feeder, with roof filter, caged ladder and filling pipe.
    ORIGIN: ground, centre of the footprint.  Extent 7 x 7 m, 23 m high."""
    m = b.buf()
    _pad(m, 7, 7)
    _tower(m, -1.7, 1.7, -1.7, 1.7, [0.15, 3.0, 5.8], t=0.32, mat='white')
    m.cyl(2.3, 13.4, axis='Z', at=(0, 0, 12.7), segs=20, mat='body')
    for z, h, mt in ((6.5, 1.0, 'trim'), (9.6, 0.2, 'body'), (12.8, 0.2, 'body'), (16.0, 0.2, 'body'), (18.4, 1.0, 'trim')):
        m.cyl(2.37, h, axis='Z', at=(0, 0, z), segs=20, mat=mt)
    m.lathe([(0.35, 2.9), (2.3, 6.0)], axis='Z', segs=20, mat='metal')
    m.lathe([(2.4, 19.4), (2.4, 19.55), (0.6, 20.3), (0, 20.3)], axis='Z', segs=20, mat='roof')
    m.box((1.3, 1.3, 1.6), at=(0.3, 0, 20.0), origin='b', mat='white')
    m.box((1.5, 1.5, 0.2), at=(0.3, 0, 21.6), origin='b', mat='trim')
    _rail_ring(m, 0, 0, 19.5, 2.3, n=12)
    m.pipe([(2.9, 1.2, 1.1), (2.55, 1.2, 1.1), (2.55, 1.2, 19.9), (0.9, 0.4, 20.4)], 0.11, mat='metal')
    m.box((0.3, 0.5, 0.5), at=(2.9, 1.2, 1.1), mat='red')
    m.tube((0, 0, 2.7), (0, -3.2, 3.8), 0.28, mat='metal', segs=8)
    m.box((0.7, 0.8, 0.7), at=(0, -3.2, 3.8), mat='trim')
    m.box((0.2, 0.2, 3.3), at=(0, -3.1, 0.15), origin='b', mat='white')
    m.box((1.1, 0.8, 1.4), at=(-2.6, 2.2, 0.15), origin='b', mat='trim')
    b.commit("silo", m)
    b.add(ladder(height=19.0), at=(-2.45, 0, 0.6), rot=(0, 0, 180), name="ladder")


@part("Mine.WaterPipe")
def mine_water_pipe(b, length=20.0):
    """Flanged water pipe on concrete sleepers, tileable along X, pipe axis 0.6 m up.
    ORIGIN: ground, centre.  Extent x +-length/2.  Sockets: start, end."""
    L = float(length)
    m = b.buf()
    m.tube((-L / 2, 0, 0.6), (L / 2, 0, 0.6), 0.3, mat='body', segs=12)
    n = max(1, int(round(L / 5)))
    for i in range(n):
        x = -L / 2 + L * (i + 0.5) / n
        m.cyl(0.42, 0.24, axis='X', at=(x, 0, 0.6), mat='trim', segs=12)
        m.box((0.5, 1.3, 0.75), at=(x + 1.2, 0, -0.4), origin='b', mat='concrete')
    b.commit("pipe", m)
    b.socket("start", at=(-L / 2, 0, 0.6))
    b.socket("end", at=(L / 2, 0, 0.6))


@part("Mine.WaterPond")
def mine_water_pond(b):
    """Mine water pond: lined basin inside an earth bank, with a floating pump on a pontoon and an inflow pipe.
    ORIGIN: ground, centre of the footprint.  Extent about 34 x 22 m, bank 1.5 m high.  Point: spray (inflow)."""
    m = b.buf()
    n = 28

    def ring(ax, ay, z):
        out = []
        for i in range(n):
            c, s = cos(2 * pi * i / n), sin(2 * pi * i / n)
            out.append((ax * abs(c) ** 0.7 * (1 if c > 0 else -1), ay * abs(s) ** 0.7 * (1 if s > 0 else -1), z))
        return out
    rings = [(17, 11, -0.5, 0), (16.4, 10.4, 0.0, 'terrain'), (13.6, 7.8, 1.5, 'terrain'), (12.6, 6.8, 1.5, 'rock')]
    for p, q in zip(rings, rings[1:]):
        m.raw(ring(*p[:3]) + ring(*q[:3]), [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat=q[3])
    # lining and water are closed bodies: the kit turns the faces of those outwards, but a lone sheet may end up facing down
    wedge = [(12.6, 6.8, 1.5), (11.2, 5.4, 0.4), (12.6, 6.8, 0.4)]
    m.raw([v for p in wedge for v in ring(*p)], [(k * n + i, k * n + (i + 1) % n, (k + 1) % 3 * n + (i + 1) % n, (k + 1) % 3 * n + i)
                                                for k in range(3) for i in range(n)], mat='concrete')
    m.raw(ring(11.9, 6.1, 0.9) + ring(11.9, 6.1, 0.3), [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] +
          [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], mat='water')
    # pontoon with pump, hose to the bank
    for s in (-1, 1):
        m.cyl(0.45, 4.2, axis='X', at=(3.5, s * 1.1, 1.0), mat='hivis', segs=10)
    m.box((3.6, 3.0, 0.12), at=(3.5, 0, 1.45), mat='metal')
    m.box((1.9, 1.2, 1.0), at=(3.1, 0, 1.5), origin='b', mat='accent')
    m.cyl(0.45, 0.5, axis='X', at=(4.4, 0, 1.95), mat='white', segs=12)
    m.handrail([(1.8, -1.45, 1.5), (5.2, -1.45, 1.5), (5.2, 1.45, 1.5), (1.8, 1.45, 1.5), (1.8, -1.45, 1.5)], post_every=1.8)
    m.pipe([(4.8, 0, 1.95), (12.4, 0, 1.9), (13.8, 0, 1.75), (16.9, 0, 0.2)], 0.17, mat='dark', segs=8)
    m.pipe([(-16.8, 1.5, 0.35), (-13.6, 1.5, 1.95), (-10.6, 1.5, 1.95)], 0.35, mat='white', segs=10)
    m.box((0.8, 1.4, 0.6), at=(-13.1, 1.5, 1.3), origin='b', mat='concrete')
    for x, y in ((8.5, -7.6), (-8.5, 7.6)):                      # life rings on posts
        m.box((0.14, 0.14, 1.5), at=(x, y, 1.4), origin='b', mat='white')
        m.cyl(0.42, 0.16, axis='Y', at=(x, y, 2.7), mat='red', segs=12)
        m.cyl(0.2, 0.2, axis='Y', at=(x, y, 2.7), mat='white', segs=8)
    b.commit("pond", m)
    b.rig(b.empty("spray", at=(-10.4, 1.5, 1.5)), name="spray", rate=0.5)


@part("Mine.SafetyBerm")
def mine_safety_berm(b, length=20.0):
    """Safety berm along a haul road: a low earth bank with reflector posts.
    ORIGIN: ground, centre.  Extent x +-length/2, y +-2.5.  Params: length."""
    L, H = float(length), 1.8
    R = H / tan(radians(37))
    m = b.buf()
    n = max(2, int(L / 4))
    e = L / 2 - R
    _heap(m, [(-e + 2 * e * i / n, 0.12 * (-1) ** i) for i in range(n + 1)], H, mat='terrain', seed=int(L), segs=14)
    k = max(2, int(L / 6))
    for i in range(k):
        x = -e + 2 * e * i / (k - 1)
        m.box((0.2, 0.2, 1.3), at=(x, 0, H - 0.25), origin='b', mat='white')
        m.box((0.22, 0.22, 0.35), at=(x, 0, H + 0.6), origin='b', mat='hivis')
    b.commit("berm", m)


@part("Mine.BlastPattern")
def mine_blast_pattern(b, rows=3, cols=6):
    """Charged blast holes: drill cuttings around each collar, marker flags, the yellow surface lines that link the holes,
    and the firing box at the end.
    ORIGIN: ground, centre of the pattern; rows along X.  Params: rows, cols."""
    sx, sy = 5.0, 5.0
    m = b.buf()
    row = []
    for r in range(rows):
        pts = [((c - (cols - 1) / 2) * sx + (r % 2) * sx / 2 - sx / 4, (r - (rows - 1) / 2) * sy) for c in range(cols)]
        for x, y in pts:
            m.lathe([(1.0, -0.3), (0.85, 0.05), (0.35, 0.5), (0.2, 0.5), (0.2, 0.3)], axis='Z', at=(x, y, 0), segs=9, mat='rock')
            m.cyl(0.2, 0.05, axis='Z', at=(x, y, 0.36), mat='dark', segs=8)
            m.box((0.07, 0.07, 1.7), at=(x + 0.55, y + 0.55, -0.1), origin='b', mat='white')
            m.box((0.65, 0.05, 0.42), at=(x + 0.9, y + 0.55, 1.15), origin='b', mat='hivis')
        m.box((pts[-1][0] - pts[0][0], 0.13, 0.12), at=((pts[0][0] + pts[-1][0]) / 2, pts[0][1] - 1.0, 0.03), mat='accent')
        row.append(pts)
        for x, y in pts:
            m.box((0.13, 1.0, 0.12), at=(x, y - 0.5, 0.03), mat='accent')
    x1 = row[0][-1][0] + 2.6 + sx / 2
    for pts in row:
        m.beam((pts[-1][0], pts[0][1] - 1.0, 0.03), (x1, pts[0][1] - 1.0, 0.03), 0.13, 0.12, mat='accent')
    ya, yb = row[0][0][1] - 1.0, row[-1][0][1] - 1.0
    m.box((0.13, yb - ya, 0.12), at=(x1, (ya + yb) / 2, 0.03), mat='accent')
    m.box((0.9, 0.6, 0.55), at=(x1, (ya + yb) / 2, 0), origin='b', mat='red')
    m.box((0.5, 0.35, 0.14), at=(x1, (ya + yb) / 2, 0.55), origin='b', mat='white')
    b.commit("pattern", m)
