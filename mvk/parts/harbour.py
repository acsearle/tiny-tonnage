"""P.Dock.*: harbour structures for the diorama game.

Quay level is z=0, the water surface z=WATER, the seabed about z=-10: anything standing in the sea has its deck at
z=0 and its piles or walls run down to z=BED.  Things that float (buoys, floating dock) have their origin on the
waterline instead.  Tileable strips run along X and repeat every 12 m; berths and quay faces look to -Y.
Buildings face +X."""
import random
from math import pi, sin, cos, radians, degrees, hypot, atan2, sqrt
from mathutils import Vector
from mvk.core import part, STD, MeshBuf, sock

WATER, BED = -2.0, -11.0
GREEN = "leaf"          # the kit has no fixed green paint


# ----------------------------------------------------------------------------------------------
# shared details
# ----------------------------------------------------------------------------------------------
def _plinth(m, L, W, x=0.0, y=0.0, mat="concrete"):
    m.box((L, W, 0.65), at=(x, y, -0.5), origin='b', mat=mat)


def _pile(m, x, y, top, d=0.6, mat="metal", cap=None, segs=8, x2=None, y2=None):
    """Pile from the seabed to z=top, optionally raked: (x2, y2) is its foot."""
    m.tube((x if x2 is None else x2, y if y2 is None else y2, BED), (x, y, top), d / 2, mat=mat, segs=segs)
    if cap:
        m.lathe([(d * 0.6, 0), (d * 0.6, 0.12), (0, 0.4)], axis='Z', at=(x, y, top - 0.1), segs=segs, mat=cap)


def _ladder(m, x, y, z0, z1, side=-1, w=0.5, mat="accent", step=0.45):
    """Ladder against a face whose outside is towards side*Y."""
    y += side * 0.12
    for s in (-1, 1):
        m.box((0.07, 0.1, z1 - z0), at=(x + s * w / 2, y, z0), origin='b', mat=mat)
    for i in range(1, int((z1 - z0) / step)):
        m.box((w, 0.06, 0.06), at=(x, y, z0 + i * step), mat=mat)


def _bollard(m, x, y, z, mat="accent"):
    m.box((0.85, 0.85, 0.08), at=(x, y, z), origin='b', mat="metal")
    m.lathe([(0.27, 0), (0.2, 0.25), (0.22, 0.42), (0.38, 0.5), (0.38, 0.62), (0.2, 0.72)], axis='Z',
            at=(x, y, z + 0.08), segs=10, mat=mat)


def _ring(m, at, r=0.38, t=0.1, axis='X', n=8):
    """Life ring in red and white quarters, lying in the plane square to `axis`."""
    ax = {'X': lambda u, v: (0, u, v), 'Y': lambda u, v: (u, 0, v)}[axis]
    up = {'X': (1, 0, 0), 'Y': (0, 1, 0)}[axis]
    at = Vector(at)
    for i in range(n):
        a, c = 2 * pi * i / n, 2 * pi * (i + 1) / n
        m.beam(at + Vector(ax(r * cos(a), r * sin(a))), at + Vector(ax(r * cos(c), r * sin(c))), t, t * 1.3,
               mat="red" if i % 2 else "white", up=up)


def _lamp_post(m, x, y, z, h=4.5, side=(0, -1), mat="white"):
    """Lamp post with an arm of 0.9 m towards `side`; returns the lamp position."""
    m.tube((x, y, z), (x, y, z + h), 0.08, mat=mat, r2=0.055, segs=6)
    lx, ly = x + side[0] * 0.9, y + side[1] * 0.9
    m.beam((x, y, z + h - 0.05), (lx, ly, z + h + 0.1), 0.07, mat=mat)
    m.box((0.5, 0.5, 0.12), at=(lx, ly, z + h + 0.14), mat=mat)
    m.box((0.36, 0.36, 0.05), at=(lx, ly, z + h + 0.06), mat="lens")
    return lx, ly, z + h


def _window(m, at, w, h, face, frame="white", sill=True):
    """Framed window on a wall; face '+X' '-X' '+Y' '-Y'; `at` = centre on the wall plane."""
    s = 1 if face[0] == '+' else -1
    x, y, z = at

    def box(u, v, t, off, dz=0.0, mat="glass"):
        if face[1] == 'X':
            m.box((t, u, v), at=(x + s * (off + t / 2), y, z + dz), mat=mat)
        else:
            m.box((u, t, v), at=(x, y + s * (off + t / 2), z + dz), mat=mat)
    box(w + 0.24, h + 0.24, 0.05, 0.0, mat=frame)
    box(w, h, 0.03, 0.05)
    if w > 0.9:
        box(0.08, h, 0.03, 0.07, mat=frame)
    if sill:
        box(w + 0.4, 0.1, 0.16, 0.0, dz=-h / 2 - 0.14, mat=frame)


def _gable(m, L, W, z0, eave, rise, wall="body", roof="roof", over=0.4, t=0.2, at=(0, 0), axis='X'):
    """Gabled house: ridge along `axis`, L along it."""
    prof = [(-W / 2, z0), (W / 2, z0), (W / 2, eave), (0, eave + rise), (-W / 2, eave)]
    k = rise / (W / 2)
    e = W / 2 + over
    rf = [(-e, eave - over * k), (0, eave + rise), (e, eave - over * k), (e, eave - over * k + t), (0, eave + rise + t),
          (-e, eave - over * k + t)]
    a = (at[0], at[1], 0)
    r = (0, 0, 0) if axis == 'X' else (0, 0, 90)
    m.extrude(prof, L, plane='YZ', at=a, rot=r, mat=wall)
    m.extrude(rf, L + 2 * over, plane='YZ', at=a, rot=r, mat=roof)


def _rock(m, rnd, at, s, mat="rock"):
    """Boulder: a flattish, uneven five-sided block, narrower on top."""
    v = [(s * q * rnd.uniform(.5, .78) * cos(a), s * q * rnd.uniform(.5, .78) * sin(a), z * s * rnd.uniform(.26, .44))
         for z, q in ((-1, 1.0), (1, 0.72)) for a in [2 * pi * (i + rnd.uniform(-.22, .22)) / 5 for i in range(5)]]
    m.raw(v, [(4, 3, 2, 1, 0), (5, 6, 7), (5, 7, 8), (5, 8, 9)] + [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)], at=at,
          rot=(rnd.uniform(-35, 35), rnd.uniform(-35, 35), rnd.uniform(0, 360)), mat=mat)


def _hull(m, L, B, D, at=(0, 0, 0), mat="body", bottom="red", deck="timber", sheer=0.12, rot=(0, 0, 0)):
    """Small round-bilged boat, bow +X, keel at z=0, depth D amidships."""
    t = MeshBuf()
    ts = [0, .12, .3, .5, .7, .85, .95, 1.0]
    wd = [.72, .86, .97, 1.0, .86, .58, .28, .03]
    secs, xs = [], []
    for u, w in zip(ts, wd):
        x, h = -L / 2 + L * u, B / 2 * w
        top = D * (1 + sheer * (2 * u - .7) ** 2 * 3 * (1 if u > .35 else .3))
        k = max(0.0, (u - .85) / .15) * D * .55
        rake = max(0.0, u - .7) * L * .12
        secs.append([(x, 0, k), (x, h * .62, k + D * .12), (x + rake * .4, h * .9, max(D * .42, k + D * .15)),
                     (x + rake, h, top), (x + rake, -h, top), (x + rake * .4, -h * .9, max(D * .42, k + D * .15)),
                     (x, -h * .62, k + D * .12)])
        xs.append((x + rake, h, top))
    for i, (a, c) in enumerate(zip(secs[:-1], secs[1:])):
        for p in range(7):
            q = (p + 1) % 7
            if p == 3:
                continue
            t.raw([a[p], a[q], c[q], c[p]], [(0, 1, 2, 3)], mat=mat if p in (2, 4) else bottom)
        lo = 0.14 * D
        t.raw([(a[3][0], a[3][1], a[3][2] - lo), (a[4][0], a[4][1], a[4][2] - lo), (c[4][0], c[4][1], c[4][2] - lo),
               (c[3][0], c[3][1], c[3][2] - lo)], [(0, 1, 2, 3)], mat=deck)
        for s in (-1, 1):
            t.beam((a[3][0], s * a[3][1], a[3][2]), (c[3][0], s * c[3][1], c[3][2]), 0.12, 0.1, mat="white")
    a = secs[0]
    t.raw(a, [(0, 1, 2, 5, 6)], mat=bottom)
    t.raw(a, [(2, 3, 4, 5)], mat=mat)
    m.merge(t, at=at, rot=rot)
    return xs


# ----------------------------------------------------------------------------------------------
# quays, piers, moorings
# ----------------------------------------------------------------------------------------------
@part("Dock.Quay", show=[{}, dict(ladder=False)])
def dock_quay(b, length=12.0, ladder=True):
    """Quay wall strip: sheet-piled face with a concrete coping, two fenders, two bollards and a ladder.
    Tileable along X every `length`.  WATER SIDE -Y, land +Y.
    ORIGIN: quay level (z=0) on the face line (y=0).  Extent: y -0.95 (fenders)..+2.4, z -11..0.95.  Sockets: none."""
    L = float(length)
    m = b.buf()
    m.box((L, 2.4, 0.1 - BED), at=(0, 1.2, BED), origin='b', mat="concrete")
    m.box((L, 0.75, 1.0), at=(0, 0.125, -0.9), origin='b', mat="concrete")
    m.box((L, 0.5, 0.16), at=(0, 0.05, 0.1), origin='b', mat="accent")
    n = int(round(L / 1.0))
    for i in range(n):                                          # sheet piles
        m.box((0.5, 0.2, -0.9 - BED), at=(-L / 2 + (i + 0.5) * L / n, -0.1, BED), origin='b', mat="metal")
    for s in (-1, 1):
        x = s * L / 4
        m.cyl(0.5, 0.45, axis='Y', at=(x, -0.42, -1.55), segs=10, mat="dark")
        m.box((1.5, 0.2, 2.5), at=(x, -0.74, -1.55), mat="metal")
        m.box((1.4, 0.08, 2.4), at=(x, -0.88, -1.55), mat="dark")
        _bollard(m, x + L / 8, 1.0, 0.1)
    if ladder:
        _ladder(m, 0, -0.25, -3.6, 0.1)
        for s in (-1, 1):
            m.pipe([(s * 0.25, -0.3, 0.1), (s * 0.25, -0.2, 0.95), (s * 0.25, 0.55, 0.95), (s * 0.25, 0.55, 0.1)], 0.04,
                   mat="accent", segs=6)
    b.commit("quay", m)


@part("Dock.Wharf", show=[{}, dict(length=24.0, width=10.0, both=True)])
def dock_wharf(b, length=60.0, width=24.0, both=False):
    """Concrete wharf on piles, tileable along X: slab with expansion joints and a painted safety line, yellow kerb,
    bollards, fenders and ladders along the -Y berth (and +Y if `both`), lamp posts on the other edge.
    ORIGIN: centre at quay level.  Extent: y +-(width/2 + 0.9), z -11..9.3.  Sockets: none."""
    L, W = float(length), float(width)
    n = max(1, int(round(L / 12)))
    p = L / n
    m = b.buf()
    m.box((L, W, 0.55), at=(0, 0, -0.55), origin='b', mat="concrete")
    for s in (-1, 1):
        m.box((L, 0.7, 1.3), at=(0, s * (W / 2 - 0.35), -1.35), origin='b', mat="concrete")
    rows = max(2, int(round(W / 6)))
    for i in range(n * 2):                                      # pile bents
        x = -L / 2 + (i + 0.5) * p / 2
        m.box((1.0, W - 0.6, 0.7), at=(x, 0, -1.2), origin='b', mat="concrete")
        for k in range(rows):
            _pile(m, x, -W / 2 + 1.2 + k * (W - 2.4) / (rows - 1), -1.1, 0.8)
    for i in range(1, n):
        m.box((0.12, W - 1.0, 0.012), at=(-L / 2 + i * p, 0, 0), origin='b', mat="dark")
    lamps = []
    for s in ((-1, 1) if both else (-1,)):
        y = s * W / 2
        m.box((L, 0.35, 0.22), at=(0, y - s * 0.175, 0), origin='b', mat="accent")
        if not both:
            m.box((L, 0.16, 0.014), at=(0, y - s * 3.0, 0), origin='b', mat="accent")
        for i in range(n):
            x = -L / 2 + (i + 0.5) * p
            _bollard(m, x - p / 4, y - s * 0.95, 0)
            m.cyl(0.5, 0.45, axis='Y', at=(x, y + s * 0.2, -1.0), segs=10, mat="dark")
            m.box((2.0, 0.2, 2.6), at=(x, y + s * 0.5, -1.4), mat="metal")
            m.box((1.9, 0.1, 2.5), at=(x, y + s * 0.65, -1.4), mat="dark")
            for e in (-1, 1):                                   # white rubbing strips on the fender
                m.box((0.16, 0.03, 2.5), at=(x + e * 0.7, y + s * 0.71, -1.4), mat="white")
            if i % 2 == 0:
                xl = x + p * 0.3
                _ladder(m, xl, y, -3.4, 0.2, side=s)
                for e in (-1, 1):
                    m.pipe([(xl + e * 0.25, y + s * 0.12, 0.1), (xl + e * 0.25, y + s * 0.05, 1.0), (xl + e * 0.25, y - s * 0.7, 1.0),
                            (xl + e * 0.25, y - s * 0.7, 0)], 0.04, mat="accent", segs=6)
                m.box((0.12, 0.12, 1.5), at=(xl + 0.9, y - s * 0.6, 0), origin='b', mat="white")
                _ring(m, (xl + 0.9, y - s * 0.72, 1.15), axis='Y')
    if not both:
        m.box((L, 0.35, 0.22), at=(0, W / 2 - 0.175, 0), origin='b', mat="white")
    for i in range(0, n, 2):
        x, y = -L / 2 + (i + (0.5 if n % 2 else 1.0)) * p, W / 2 - (0.75 if not both else 0.95)
        m.box((0.7, 0.7, 0.6), at=(x, y, 0), origin='b', mat="concrete")
        lamps.append(_lamp_post(m, x, y, 0.5, h=8.5 if W > 12 else 5.0))
    b.commit("wharf", m)
    for i, at in enumerate(lamps):
        b.light(f"lamp_{i}", "wall", at=at, pitch=-80, cd=9000 if W > 12 else 3500, range=24 if W > 12 else 15)


@part("Dock.Pier", show=[{}, dict(end=True)])
def dock_pier(b, length=12.0, width=5.0, end=False):
    """Timber finger pier on piles, tileable along X every `length`; end=True is the head (+X) with a ladder, bench and
    life ring.
    ORIGIN: centre at quay level (deck top z=0.12).  Extent: y +-(width/2 + 0.45), z -11..4.7.  Sockets: none."""
    L, W = float(length), float(width)
    m = b.buf()
    n = int(round(L / 0.4))
    for i in range(n):
        m.box((0.35, W, 0.12), at=(-L / 2 + (i + 0.5) * L / n, 0, 0), origin='b', mat="timber")
    for y in (-W / 2 + 0.5, 0, W / 2 - 0.5):
        m.box((L, 0.25, 0.4), at=(0, y, -0.4), origin='b', mat="timber")
    for s in (-1, 1):
        m.box((L, 0.2, 0.18), at=(0, s * (W / 2 - 0.12), 0.18), origin='b', mat="timber")
        for i in range(4):
            m.box((0.3, 0.2, 0.08), at=(-L / 2 + (i + 0.5) * L / 4, s * (W / 2 - 0.12), 0.1), origin='b', mat="timber")
    for x in (-L / 4, L / 4):
        m.box((0.35, W + 0.5, 0.35), at=(x, 0, -0.75), origin='b', mat="timber")
        for s in (-1, 1):
            _pile(m, x, s * (W / 2 + 0.22), 1.1, 0.42, mat="timber", cap="white")
            _pile(m, x, s * 0.9, -0.7, 0.36, mat="timber", y2=s * 1.8)
    lamp = _lamp_post(m, -L / 4 + 0.6, W / 2 - 0.35, 0.12)
    for s in (-1, 1):                                           # cleats
        m.box((0.6, 0.12, 0.1), at=(0, s * (W / 2 - 0.5), 0.27), mat="metal")
        m.box((0.2, 0.14, 0.12), at=(0, s * (W / 2 - 0.5), 0.12), origin='b', mat="metal")
    if end:
        m.box((0.2, W, 0.18), at=(L / 2 - 0.12, 0, 0.18), origin='b', mat="timber")
        for s in (-1, 1):
            _pile(m, L / 2 + 0.2, s * (W / 2 - 0.3), 1.1, 0.42, mat="timber", cap="white")
        t = b.buf()
        _ladder(t, 0, 0, -3.4, 1.0)
        m.merge(t, at=(L / 2, 0, 0), rot=(0, 0, 90))
        m.box((0.12, 0.12, 1.5), at=(L / 2 - 0.5, 1.6, 0.12), origin='b', mat="white")
        _ring(m, (L / 2 - 0.6, 1.6, 1.25))
        m.box((0.5, 1.8, 0.08), at=(L / 2 - 1.6, -1.2, 0.55), mat="timber")
        m.box((0.08, 1.8, 0.4), at=(L / 2 - 1.86, -1.2, 0.85), mat="timber")
        for y in (-1.9, -0.5):
            m.box((0.45, 0.1, 0.42), at=(L / 2 - 1.6, y, 0.12), origin='b', mat="metal")
    b.commit("pier", m)
    b.light("lamp", "wall", at=lamp, pitch=-90)


@part("Dock.Dolphin", show=[{}, dict(walkway=0.0)])
def dock_dolphin(b, walkway=12.0):
    """Mooring dolphin: concrete cap on raked steel piles with a fender on its -Y face, a mooring bollard and a light;
    `walkway` metres of footbridge lead off to +X (0 = none; it ends on its own pile bent).
    ORIGIN: centre of the cap at quay level.  Extent: cap 4.6 x 4.6, walkway to x = 2.3 + walkway, z -11..3.9."""
    m = b.buf()
    for sx in (-1, 1):
        for sy in (-1, 1):
            _pile(m, sx * 1.4, sy * 1.4, -1.0, 0.9, x2=sx * 3.0, y2=sy * 3.0, segs=10)
    m.box((4.6, 4.6, 1.2), at=(0, 0, -1.05), origin='b', mat="concrete")
    m.box((4.7, 4.7, 0.2), at=(0, 0, -0.1), origin='b', mat="accent")
    m.box((4.4, 4.4, 0.06), at=(0, 0, 0.1), origin='b', mat="concrete")
    for x in (-1.1, 1.1):
        m.cyl(0.45, 0.6, axis='Y', at=(x, -2.55, -1.0), segs=10, mat="dark")
    m.box((3.6, 0.25, 3.0), at=(0, -2.95, -1.3), mat="metal")
    m.box((3.5, 0.1, 2.9), at=(0, -3.1, -1.3), mat="dark")
    _bollard(m, 0, -0.9, 0.16)
    m.handrail([(1.0, 2.2, 0.16), (-2.2, 2.2, 0.16), (-2.2, -1.2, 0.16)], h=1.0, t=0.06, mat="white")
    m.tube((-1.7, 1.7, 0.16), (-1.7, 1.7, 3.2), 0.09, mat="white", segs=6)
    m.lathe([(0.2, 0), (0.2, 0.35), (0.28, 0.4), (0, 0.6)], axis='Z', at=(-1.7, 1.7, 3.2), segs=8, mat="accent")
    m.cyl(0.215, 0.22, axis='Z', at=(-1.7, 1.7, 3.38), segs=8, mat="lens")
    if walkway > 0:
        x0, x1 = 2.0, 2.3 + walkway
        for y in (-0.6, 0.6):
            m.truss((x0, y, 0.55), (x1, y, 0.55), 0.06, 1.1, bays=int(walkway / 1.2), chord=0.09, brace=0.06, mat="white")
        m.box((x1 - x0, 1.2, 0.08), at=((x0 + x1) / 2, 0, 0.18), mat="metal")
        for y in (-0.6, 0.6):
            _pile(m, x1 - 0.5, y, -0.2, 0.4, y2=y * 2.2)
        m.box((0.6, 1.9, 0.3), at=(x1 - 0.5, 0, -0.3), origin='b', mat="concrete")
    b.commit("dolphin", m)
    b.light("lamp", "arc", at=(-1.7, 1.7, 3.6), cd=500, range=9, color=(1.0, 0.8, 0.4))


@part("Dock.Pontoon")
def dock_pontoon(b, length=16.0):
    """Floating landing stage held by two guide piles, reached by a hinged gangway from the quay on its -X side.
    ORIGIN: quay level at the centre of the footprint; the shore end of the gangway is at x=-6.5, z=0.  The pontoon lies
    along Y at x 2.5..6.1 with its deck at z=-1.35.  Extent: y +-(length/2 + 0.9), z -11..2.6."""
    L, xc, w, zd = float(length), 4.3, 3.6, WATER + 0.65
    m = b.buf()
    m.box((w, L, 0.95), at=(xc, 0, zd - 1.0), origin='b', mat="white")
    m.box((w + 0.16, L + 0.16, 0.22), at=(xc, 0, zd - 0.35), origin='b', mat="dark")
    m.box((w - 0.1, L - 0.1, 0.06), at=(xc, 0, zd - 0.05), origin='b', mat="timber")
    for s in (-1, 1):
        m.box((0.18, L, 0.14), at=(xc + s * (w / 2 - 0.1), 0, zd), origin='b', mat="accent")
        _pile(m, xc, s * (L / 2 + 0.5), 2.2, 0.6, mat="metal", cap="white", segs=10)
        m.box((1.1, 1.1, 0.25), at=(xc, s * (L / 2 + 0.45), zd - 0.05), mat="metal")
        for y in (-0.3, 0.3):
            m.box((0.12, 0.55, 0.1), at=(xc + 1.45, s * L / 4 + y * 0, zd + 0.2), mat="metal")
        m.box((0.14, 0.2, 0.2), at=(xc + 1.45, s * L / 4, zd), origin='b', mat="metal")
        m.box((0.24, 0.24, 1.1), at=(xc + 0.2, s * (L / 2 - 1.2), zd), origin='b', mat="white")      # service bollards
        m.box((0.26, 0.26, 0.2), at=(xc + 0.2, s * (L / 2 - 1.2), zd + 0.85), origin='b', mat="lens")
    m.box((0.1, 0.1, 1.4), at=(xc + 0.4, 1.6, zd), origin='b', mat="white")
    _ring(m, (xc + 0.5, 1.6, zd + 1.15))
    # shore abutment and gangway
    m.box((1.2, 2.6, 0.7), at=(-6.1, 0, -0.6), origin='b', mat="concrete")
    for y in (-0.8, 0.8):
        _pile(m, -6.1, y, -0.5, 0.45)
        m.truss((-5.6, y, 0.65), (3.9, y, zd + 0.7), 0.06, 1.1, bays=9, chord=0.1, brace=0.06, mat="white")
        m.box((0.3, 0.12, 0.3), at=(3.9, y, zd + 0.05), mat="dark")
        m.box((0.1, 0.1, 1.2), at=(-6.3, y * 1.4, 0.1), origin='b', mat="accent")
    m.beam((-5.6, 0, 0.1), (3.9, 0, zd + 0.15), 1.6, 0.08, mat="metal")
    b.commit("stage", m)
    for s in (-1, 1):
        b.light("lamp_" + "ab"[s > 0], "arc", at=(xc + 0.2, s * (L / 2 - 1.2), zd + 1.3), cd=250, range=7, color=(1.0, 0.82, 0.58))


@part("Dock.Marina")
def dock_marina(b, boats=6, seed=2):
    """Sailing-club jetty: floating spine with finger berths, small yachts moored on both sides and a gangway at -X.
    ORIGIN: quay level at the centre of the footprint; shore end of the gangway at x=-15.5, z=0; decks at z=-1.5.
    Extent: x -16..18, y +-9.5, z -11..8.8."""
    rnd = random.Random(seed)
    zd = WATER + 0.5
    m = b.buf()
    m.box((24.0, 2.2, 0.6), at=(6.0, 0, zd - 0.7), origin='b', mat="white")
    m.box((24.1, 2.3, 0.1), at=(6.0, 0, zd - 0.1), origin='b', mat="timber")
    xs = [-3.5, 3.5, 10.5]
    for x in xs + [17.5]:
        for s in (-1, 1):
            m.box((0.9, 8.0, 0.55), at=(x - 0.5, s * 5.1, zd - 0.7), origin='b', mat="white")
            m.box((1.0, 8.1, 0.1), at=(x - 0.5, s * 5.1, zd - 0.12), origin='b', mat="timber")
            _pile(m, x - 0.5, s * 9.3, 1.0, 0.32, mat="metal", cap="white")
        m.box((0.2, 0.2, 0.9), at=(x - 0.5, 0.7, zd), origin='b', mat="white")
        m.box((0.24, 0.24, 0.14), at=(x - 0.5, 0.7, zd + 0.7), origin='b', mat="lens")
    m.box((1.0, 2.2, 0.7), at=(-15.5, 0, -0.6), origin='b', mat="concrete")
    for y in (-0.6, 0.6):
        _pile(m, -15.5, y, -0.5, 0.4)
        m.truss((-15.1, y, 0.6), (-5.0, y, zd + 0.6), 0.06, 1.0, bays=9, chord=0.09, brace=0.06, mat="white")
    m.beam((-15.1, 0, 0.08), (-5.0, 0, zd + 0.1), 1.2, 0.08, mat="metal")
    b.commit("jetty", m)
    m = b.buf()
    paints = ["white", "body", "white", "trim", "white", "red"]
    covers = ["trim", "white", "red", "white", "body", "white"]
    for i in range(int(boats)):
        x, s = xs[i // 2] + 3.0, 1 if i % 2 else -1
        L = rnd.uniform(6.6, 7.8)
        t = b.buf()
        _hull(t, L, 2.5, 1.35, mat=paints[i % 6], bottom="dark", deck="timber" if i % 3 else "white")
        t.box((2.6, 1.5, 0.5), at=(0.5, 0, 1.2), origin='b', mat="white", taper=(0.75, 0.8))
        t.box((1.7, 1.52, 0.2), at=(0.45, 0, 1.36), origin='b', mat="glass", taper=(0.95, 0.94))
        h = L * 1.2
        t.tube((0.9, 0, 1.2), (0.9, 0, 1.2 + h), 0.07, mat="white", segs=6)
        t.beam((0.9, 0, 2.3), (-2.2, 0, 2.3), 0.09, mat="white")
        t.tube((0.8, 0, 2.45), (-2.1, 0, 2.42), 0.17, r2=0.1, mat=covers[i % 6], segs=6)
        t.beam((0.9, -0.7, 1.2 + h * 0.55), (0.9, 0.7, 1.2 + h * 0.55), 0.06, mat="white")
        for p in ((L / 2 + 0.2, 0, 1.6), (-L / 2, 0, 1.45), (0.8, 1.1, 1.4), (0.8, -1.1, 1.4)):
            t.beam((0.9, 0, 1.15 + h), p, 0.03, mat="metal")
        m.merge(t, at=(x, s * 5.4, WATER - 0.75), rot=(0, 0, -s * 90))
    b.commit("yachts", m)
    b.light("lamp", "arc", at=(6.5, 0, zd + 2.5), cd=350, range=10, color=(1.0, 0.82, 0.58))


@part("Dock.Bollard", show=[{}, dict(style='bitts')])
def dock_bollard(b, style='tee'):
    """Mooring bollard on a small concrete pad: 'tee' head, or a pair of 'bitts' with a hawser round it.
    ORIGIN: ground, centre.  Extent: 1.4 x 1.4 (bitts 2.4 x 1.2), z 0..1.1."""
    m = b.buf()
    if style == 'tee':
        _plinth(m, 1.4, 1.4)
        _bollard(m, 0, 0, 0.15)
        m.box((1.0, 0.16, 0.14), at=(0, 0, 0.74), mat="accent")
    else:
        _plinth(m, 2.4, 1.2)
        m.box((2.0, 0.8, 0.08), at=(0, 0, 0.15), origin='b', mat="metal")
        for s in (-1, 1):
            m.lathe([(0.24, 0), (0.24, 0.62), (0.32, 0.66), (0.32, 0.8), (0.2, 0.86)], axis='Z', at=(s * 0.55, 0, 0.23), segs=10,
                    mat="accent")
            for k in range(3):
                m.cyl(0.29, 0.07, axis='Z', at=(s * 0.55, 0, 0.36 + 0.1 * k), segs=10, mat="white")
    b.commit("bollard", m)


@part("Dock.LifeRing")
def dock_life_ring(b):
    """Life-ring post: white board with a red and white ring and a throwing line, facing +X.
    ORIGIN: ground, centre.  Extent: 0.6 x 0.9, z 0..2.2."""
    m = b.buf()
    _plinth(m, 0.6, 0.6)
    m.box((0.12, 0.12, 2.0), at=(-0.06, 0, 0.15), origin='b', mat="white")
    m.box((0.06, 0.95, 1.1), at=(0.03, 0, 1.45), mat="white")
    m.box((0.3, 1.05, 0.08), at=(0.05, 0, 2.08), rot=(0, 12, 0), mat="red")
    _ring(m, (0.13, 0, 1.45), r=0.34, t=0.12)
    m.box((0.12, 0.4, 0.2), at=(0.1, 0, 0.78), mat="accent")
    b.commit("post", m)


@part("Dock.FishingGear")
def dock_fishing_gear(b, seed=4):
    """Fishing gear laid out on the quay: stacked lobster pots, a heap of net with floats, fish boxes and marker flags.
    ORIGIN: ground, centre.  Extent: about 6 x 4.4, z 0..2.6."""
    rnd = random.Random(seed)
    m = b.buf()
    for tier, n in enumerate((3, 3, 2)):
        for i in range(n):
            for y in (0.75, 1.75):
                x, z = -2.4 + i * 0.85 + (0.3 if tier == 2 else 0), 0.02 + tier * 0.46
                m.box((0.76, 0.9, 0.06), at=(x, y, z), origin='b', mat="timber")
                for dy in (-0.4, 0, 0.4):
                    m.pipe([(x - 0.35, y + dy, z), (x - 0.3, y + dy, z + 0.33), (x, y + dy, z + 0.44), (x + 0.3, y + dy, z + 0.33),
                            (x + 0.35, y + dy, z)], 0.03, mat="timber", segs=4)
                m.box((0.5, 0.78, 0.3), at=(x, y, z + 0.06), origin='b', mat=("body", "accent", "leaf2")[(i + tier) % 3], taper=(0.7, 1))
    n = 10                                                      # net: a slumped, folded heap
    rings = [[(1.35 + r * (1 + rnd.uniform(-.16, .16)) * cos(2 * pi * i / n), 1.15 + 0.85 * r * (1 + rnd.uniform(-.16, .16)) * sin(2 * pi * i / n),
               z + (rnd.uniform(-.1, .12) if z else 0)) for i in range(n)] for r, z in ((1.35, 0), (1.15, 0.3), (0.75, 0.5), (0.25, 0.55))]
    m.loft(rings, mat="hivis")
    for i in range(1, 12):
        x, y, z = rings[1 + i % 2][(i * 3) % n]
        m.lathe([(0, -0.13), (0.13, 0), (0, 0.13)], axis='Z', at=(x, y, z + 0.05), segs=6, mat="white")
    for i, (x, y, n) in enumerate(((-1.8, -1.3, 4), (-0.8, -1.3, 3), (0.2, -1.3, 2), (-1.3, -0.4, 2), (1.6, -1.2, 5))):
        for k in range(n):
            z = k * 0.27
            m.box((0.86, 0.55, 0.24), at=(x + rnd.uniform(-.03, .03), y, z), origin='b', mat=("body", "accent", "white")[(i + k) % 3], taper=(1.05, 1.08))
        m.box((0.74, 0.42, 0.05), at=(x, y, n * 0.27 - 0.06), origin='b', mat="white" if i % 2 else "metal")
    for k, y in enumerate((-0.3, 0.0, 0.3)):
        m.tube((2.6, y - 0.3, 0), (2.75, y - 0.3, 2.3), 0.03, mat="timber", segs=5)
        m.box((0.5, 0.03, 0.35), at=(2.5, y - 0.3, 2.1), mat=("red", "accent", "hivis")[k])
        m.cyl(0.13, 0.3, axis='Z', at=(2.65, y - 0.3, 0.8), segs=6, mat="white")
    b.commit("gear", m)


# ----------------------------------------------------------------------------------------------
# lights and marks
# ----------------------------------------------------------------------------------------------
@part("Dock.Lighthouse", show=[{}, dict(height=14.0, cottage=False)])
def dock_lighthouse(b, height=22.0, cottage=True):
    """Lighthouse: tapered white tower with red bands, gallery, lantern with a turning optic, keeper's cottage to -Y.
    ORIGIN: ground at the tower axis.  Extent: tower radius 0.13 x height at the foot, z 0..height + 5.2; cottage to y=-12.
    Params: height (ground to gallery deck), cottage.  Rig: `wheel` yaw, no limits (the optic with its two beams)."""
    H = float(height)
    r0, r1 = 0.125 * H, 0.075 * H
    z0 = 0.8

    def r(z):
        t = (z - z0) / (H - z0)
        return r0 + (r1 - r0) * (1 - (1 - t) ** 1.35)
    m = b.buf()
    m.lathe([(r0 + 1.6, -0.5), (r0 + 1.6, 0.2)], axis='Z', segs=16, mat="concrete")
    m.lathe([(r0 + 0.5, 0.2), (r0 + 0.35, z0)], axis='Z', segs=16, mat="concrete")
    bands = 5
    for i in range(bands):
        za, zb = z0 + (H - z0) * i / bands, z0 + (H - z0) * (i + 1) / bands
        zm = (za + zb) / 2
        m.lathe([(r(za), za), (r(zm), zm), (r(zb), zb)], axis='Z', segs=16, mat="red" if i % 2 else "white")
    m.box((0.6, 1.5, 2.5), at=(r0 - 0.05, 0, z0), origin='b', mat="white")
    m.box((0.1, 1.0, 2.1), at=(r0 + 0.27, 0, z0), origin='b', mat="trim")
    m.box((1.0, 1.8, 0.6), at=(r0 + 0.4, 0, 0.2), origin='b', mat="concrete")
    m.box((0.5, 1.8, 0.3), at=(r0 + 1.1, 0, 0.2), origin='b', mat="concrete")
    for i in range(1, bands):                                   # stair windows spiralling up
        z, a = z0 + (H - z0) * (i + 0.45) / bands, i * 1.25 + 0.2
        m.box((0.3, 0.6, 1.1), at=((r(z) - 0.05) * cos(a), (r(z) - 0.05) * sin(a), z), rot=(0, 0, degrees(a)), mat="white")
        m.box((0.36, 0.36, 0.85), at=((r(z) - 0.05) * cos(a), (r(z) - 0.05) * sin(a), z), rot=(0, 0, degrees(a)), mat="glass")
    # gallery
    rg = r1 + 0.9
    m.lathe([(r1, H - 0.7), (rg, H - 0.15), (rg, H + 0.1)], axis='Z', segs=16, mat="white")
    ring = [(rg * 0.96 * cos(2 * pi * i / 12), rg * 0.96 * sin(2 * pi * i / 12), H + 0.1) for i in range(13)]
    m.handrail(ring, h=1.05, t=0.06, mat="red", post_every=5)
    # lantern
    rl, zl = r1 * 0.82, H + 0.1
    m.lathe([(rl, zl), (rl, zl + 0.9)], axis='Z', segs=12, mat="white")
    for i in range(12):
        a = 2 * pi * i / 12
        m.box((0.08, 0.08, 1.9), at=(rl * 0.97 * cos(a), rl * 0.97 * sin(a), zl + 0.9), rot=(0, 0, degrees(a)), origin='b', mat="red")
    m.lathe([(rl + 0.3, zl + 2.8), (rl + 0.25, zl + 3.0), (rl * 0.8, zl + 3.6), (rl * 0.3, zl + 4.0), (0.12, zl + 4.05), (0.12, zl + 4.25),
             (0.28, zl + 4.4), (0.12, zl + 4.6), (0.03, zl + 5.1)], axis='Z', segs=12, mat="red")
    if cottage:
        _plinth(m, 7.6, 9.0, 0, -r0 - 5.2)
        _gable(m, 8.0, 6.0, 0.1, 3.1, 2.1, wall="body", at=(0, -r0 - 5.0), axis='Y')
        y0 = -r0 - 5.0
        for y in (-2.6, 2.4):
            _window(m, (3.0, y0 + y, 1.9), 1.1, 1.2, '+X')
            _window(m, (-3.0, y0 + y, 1.9), 1.1, 1.2, '-X')
        m.box((0.1, 1.2, 2.3), at=(3.04, y0, 0.15), origin='b', mat="white")
        m.box((0.1, 0.95, 2.1), at=(3.09, y0, 0.15), origin='b', mat="trim")
        m.box((0.9, 0.7, 1.6), at=(-0.9, y0 - 3.2, 4.6), origin='b', mat="white")
        m.box((1.05, 0.85, 0.15), at=(-0.9, y0 - 3.2, 6.2), origin='b', mat="brick")
        _window(m, (0, y0 - 4.0, 2.0), 1.2, 1.2, '-Y')
    b.commit("tower", m)
    j = b.joint("wheel", "yaw", at=(0, 0, zl + 0.9), rate=60)
    m = b.buf()
    m.cyl(rl * 0.45, 0.25, axis='Z', at=(0, 0, 0.12), segs=10, mat="metal")
    m.box((rl * 0.5, rl * 0.9, 1.3), at=(0, 0, 0.25), origin='b', mat="accent")
    for s in (-1, 1):
        m.lathe([(rl * 0.5, 0), (rl * 0.42, 0.14), (rl * 0.2, 0.22), (0, 0.24)], axis='X', at=(s * rl * 0.24, 0, 0.9),
                rot=(0, 0, 0 if s > 0 else 180), segs=12, mat="lens")
        b.light("beam_" + "ab"[s < 0], "beam", at=(s * (rl + 0.2), 0, 0.9), yaw=0 if s > 0 else 180, pitch=-5 if H > 18 else -4,
                range=16 * H, angle=10, core=3, cd=9000 * H * H, parent=j)        # the beam comes down to the ground some 4 to 14 heights away
    b.commit("optic", m, parent=j)
    if cottage:
        b.light("door", "wall", at=(3.4, -r0 - 5.0, 2.7), pitch=-70)


COLOUR = {"red": ("red", (1.0, 0.12, 0.06)), "green": (GREEN, (0.1, 1.0, 0.35)), "yellow": ("accent", (1.0, 0.75, 0.15)),
          "white": ("dark", (1.0, 0.95, 0.85))}


@part("Dock.HarbourLight", show=[{}, dict(colour="green")])
def dock_harbour_light(b, colour="red", height=7.0):
    """Harbour entrance light for a pier head: small tapered iron tower in one colour (red | green) with a white band,
    gallery and lantern.
    ORIGIN: ground, centre.  Extent: 3.2 m round base, z 0..height + 2.4."""
    c, rgb = COLOUR[colour]
    H = float(height)
    m = b.buf()
    m.lathe([(1.6, -0.5), (1.6, 0.15)], axis='Z', segs=12, mat="concrete")
    m.lathe([(1.25, 0.15), (1.15, 0.7)], axis='Z', segs=12, mat="concrete")
    m.lathe([(0.95, 0.7), (0.76, H * 0.45)], axis='Z', segs=12, mat=c)
    m.lathe([(0.76, H * 0.45), (0.68, H * 0.65)], axis='Z', segs=12, mat="white")
    m.lathe([(0.68, H * 0.65), (0.58, H - 0.5), (1.15, H - 0.1), (1.15, H + 0.08)], axis='Z', segs=12, mat=c)
    m.handrail([(1.08 * cos(2 * pi * i / 8), 1.08 * sin(2 * pi * i / 8), H + 0.08) for i in range(9)], h=0.95, t=0.05, mat="white",
               post_every=3)
    m.cyl(0.42, 0.4, axis='Z', at=(0, 0, H + 0.28), segs=10, mat="white")
    m.cyl(0.36, 0.75, axis='Z', at=(0, 0, H + 0.86), segs=10, mat="lens")
    m.lathe([(0.55, H + 1.24), (0.5, H + 1.34), (0, H + 1.75)], axis='Z', segs=10, mat=c)
    m.tube((0, 0, H + 1.7), (0, 0, H + 2.4), 0.03, mat="metal", segs=5)
    m.box((0.12, 0.75, 1.8), at=(0.9, 0, 0.7), rot=(0, -3, 0), origin='b', mat="white")
    m.box((0.2, 0.34, 0.6), at=(0.72, 0, H * 0.55), mat="glass")
    b.commit("light", m)
    b.light("lamp", "arc", at=(0, 0, H + 0.9), cd=1500, range=16, color=rgb)


@part("Dock.Buoy", show=[{}, dict(kind="starboard"), dict(kind="north"), dict(kind="south"), dict(kind="special")])
def dock_buoy(b, kind="port"):
    """Navigation buoy (IALA region A): 'port' red with a can topmark, 'starboard' green with a cone, cardinal 'north' /
    'south' in black and yellow with two cones, 'special' yellow with a cross.  It floats.
    ORIGIN: on the WATERLINE.  Extent: 2.8 m diameter, z -1.1..5.6."""
    c, rgb = COLOUR[{"port": "red", "starboard": "green", "special": "yellow"}.get(kind, "white")]
    lo, hi = {"north": ("accent", "dark"), "south": ("dark", "accent")}.get(kind, (c, c))
    m = b.buf()
    m.lathe([(0.7, -1.1), (1.3, -0.5), (1.4, 0.1), (1.4, 0.45), (1.1, 0.65)], axis='Z', segs=12, mat=lo)
    m.lathe([(1.43, 0.05), (1.43, 0.3)], axis='Z', segs=12, mat="dark")
    m.lathe([(0.75, 0.65), (0.6, 1.7)], axis='Z', segs=8, mat=lo)
    m.lathe([(0.6, 1.7), (0.4, 3.0)], axis='Z', segs=8, mat=hi)
    for i in range(4):                                          # lifting eyes and radar-reflector fins
        a = pi / 4 + i * pi / 2
        m.box((0.22, 0.1, 0.3), at=(1.05 * cos(a), 1.05 * sin(a), 0.7), rot=(0, 0, degrees(a)), mat="metal")
        m.box((0.5, 0.05, 0.8), at=(0.55 * cos(a), 0.55 * sin(a), 2.45), rot=(0, 0, degrees(a)), mat=hi)
    m.cyl(0.62, 0.08, axis='Z', at=(0, 0, 3.02), segs=8, mat="metal")
    m.cyl(0.2, 0.42, axis='Z', at=(0, 0, 3.27), segs=8, mat="lens")
    m.cyl(0.24, 0.08, axis='Z', at=(0, 0, 3.52), segs=8, mat="metal")
    m.tube((0, 0, 3.5), (0, 0, 5.3 if kind in ("north", "south") else 4.3), 0.05, mat="metal", segs=5)
    if kind == "port":
        m.cyl(0.4, 0.75, axis='Z', at=(0, 0, 4.35), segs=10, mat=c)
    elif kind == "starboard":
        m.lathe([(0.45, 3.95), (0, 4.75)], axis='Z', segs=10, mat=c)
    elif kind == "special":
        for s in (-1, 1):
            m.box((0.18, 0.18, 1.2), at=(0, 0, 4.4), rot=(s * 45, 0, 0), mat=c)
    else:
        for z in (3.85, 4.75):
            m.lathe([(0.4, z), (0, z + 0.7)] if kind == "north" else [(0, z), (0.4, z + 0.7)], axis='Z', segs=10, mat="dark")
    b.commit("buoy", m)
    b.light("lamp", "arc", at=(0, 0, 3.3), cd=700, range=11, color=rgb)


def _tetrapod(m, at, s, rot):
    t = MeshBuf()
    for d in ((0, 0, 1), (0.943, 0, -0.333), (-0.471, 0.816, -0.333), (-0.471, -0.816, -0.333)):
        t.tube((0, 0, 0), Vector(d) * s * 0.62, s * 0.27, r2=s * 0.17, segs=6, mat="concrete", smooth=False)
    m.merge(t, at=at, rot=rot)


@part("Dock.Breakwater", show=[{}, dict(head=True), dict(armour='tetrapod')])
def dock_breakwater(b, length=12.0, head=False, armour='rock', seed=1):
    """Breakwater: mound of armour stone ('rock' or concrete 'tetrapod') from the seabed with a concrete crest road and a
    wave wall on the -Y (sea) side.  Tileable along X every `length`; head=True rounds off the +X end.
    ORIGIN: quay level, centre of the crest (road at z=0.9).  Extent: y +-9 above z=-5 (core +-11 at the seabed);
    the head reaches x=length/2 + 8.5."""
    rnd = random.Random(seed)
    L, top, hw = float(length), 0.9, 2.4
    m = b.buf()
    core = [(-11.0, BED), (11.0, BED), (7.0, -5.0), (hw, top - 0.7), (-hw, top - 0.7), (-7.0, -5.0)]
    m.extrude(core, L, plane='YZ', mat="rock")
    m.box((L, 2 * hw, 0.9), at=(0, 0, top - 0.9), origin='b', mat="concrete")
    m.box((L, 0.7, 1.1), at=(0, -hw + 0.35, top), origin='b', mat="concrete")
    if head:
        hp = [(11.0, BED), (7.0, -5.0), (hw, top - 0.7)]
        m.lathe([(r, z) for r, z in hp], axis='Z', at=(L / 2, 0, 0), segs=16, mat="rock", smooth=False)
        m.lathe([(hw, top - 0.9), (hw, top - 0.003)], axis='Z', at=(L / 2, 0, 0), segs=16, mat="concrete")
    s = 1.75 if armour == 'rock' else 2.1

    def stone(x, y, z):
        if armour == 'rock':
            _rock(m, rnd, (x, y, z), s * rnd.uniform(0.85, 1.2))
        else:
            _tetrapod(m, (x, y, z), s, [rnd.uniform(-40, 40), rnd.uniform(-40, 40), rnd.uniform(0, 360)])
    rows = 6
    pitch = L / round(L / (s * 0.88))
    for sd in (-1, 1):
        for k in range(rows):
            u = k / (rows - 1)
            y, z = hw + 0.7 + u * 5.3, top - 0.55 - u * 5.4
            n = int(round(L / pitch))
            for i in range(n):
                x = -L / 2 + (i + 0.5 * (k % 2) + 0.25) * pitch
                stone(x + rnd.uniform(-.12, .12), sd * (y + rnd.uniform(-.2, .2)), z + rnd.uniform(-.2, .2))
    if head:
        for k in range(rows):
            u = k / (rows - 1)
            r, z = hw + 0.7 + u * 5.3, top - 0.55 - u * 5.4
            n = max(5, int(round(pi * r / (s * 0.9))))
            for i in range(n):
                a = -pi / 2 + pi * (i + 0.5) / n
                stone(L / 2 + r * cos(a), r * sin(a), z + rnd.uniform(-.2, .2))
    b.commit("mound", m)


# ----------------------------------------------------------------------------------------------
# ro-ro, dry dock, shipyard
# ----------------------------------------------------------------------------------------------
@part("Dock.Linkspan", show=[{}])
def dock_linkspan(b, pitch=-2.0, width=8.0):
    """Ro-ro linkspan: hinged roadway from the quay (-X) to a ship's ramp (+X), its seaward end hung on two rams in a
    lifting gantry that stands on piles.
    ORIGIN: quay level at the centre of the footprint; the hinge is at x=-13.  Extent: x -15..15.5, y +-(width/2 + 1.9), z -11..11.7.
    Rig: `ramp` pitch, min -3.5 (flaps just over the water) max 5; the rams follow."""
    W, xh, Lr = float(width), -13.0, 24.0
    xg = xh + 19.0
    m = b.buf()
    m.box((2.0, W + 1.6, 1.4), at=(xh - 1.0, 0, -1.3), origin='b', mat="concrete")
    for y in (-W / 2, 0, W / 2):
        _pile(m, xh - 1.0, y, -1.2, 0.7)
    yt = W / 2 + 1.1
    for s in (-1, 1):
        for x in (xg - 1.4, xg + 1.4):
            _pile(m, x, s * yt, -0.6, 0.8, segs=10)
            m.beam((x, s * yt, 0.1), (xg + (x - xg) * 0.35, s * yt, 8.2), 0.45, mat="body")
        m.box((4.0, 1.5, 0.7), at=(xg, s * yt, -0.6), origin='b', mat="concrete")
        m.beam((xg - 1.0, s * yt, 3.2), (xg + 1.0, s * yt, 3.2), 0.3, mat="body")
        m.box((1.6, 1.1, 0.8), at=(xg, s * yt, 8.1), origin='b', mat="body")
        m.box((0.9, 0.7, 1.2), at=(xg - 2.0 + 0.6, s * (yt + 0.1), 0.1), origin='b', mat="white")
        t = b.buf()
        _ladder(t, 0, 0, 0.1, 8.6)
        m.merge(t, at=(xg, s * (yt + 0.45), 0), rot=(0, 0, 0 if s < 0 else 180))
    m.box((1.0, 2 * yt + 0.8, 0.9), at=(xg, 0, 8.4), origin='b', mat="body")
    m.box((1.1, W - 1.0, 0.35), at=(xg, 0, 8.7), origin='b', mat="accent")
    for s in (-1, 1):
        m.box((0.15, 0.6, 0.4), at=(xg - 0.62, s * W / 4, 8.3), mat="dark")
        m.box((0.06, 0.5, 0.3), at=(xg - 0.72, s * W / 4, 8.3), mat="lens")
    m.box((2.2, 2.8, 2.2), at=(xg, 0, 9.3), origin='b', mat="white")                       # control cabin
    m.box((2.26, 2.4, 1.0), at=(xg, 0, 10.2), origin='b', mat="glass")
    m.box((1.8, 2.86, 1.0), at=(xg, 0, 10.2), origin='b', mat="glass")
    m.box((2.7, 3.3, 0.2), at=(xg, 0, 11.5), origin='b', mat="trim")
    for s in (-1, 1):                                           # walkway along the beam
        m.handrail([(xg + s * 0.45, y, 9.3) for y in (-yt, -1.5)], t=0.06, mat="accent")
        m.handrail([(xg + s * 0.45, y, 9.3) for y in (1.5, yt)], t=0.06, mat="accent")
    # lights and barrier at the shore end
    for s in (-1, 1):
        m.tube((xh - 1.4, s * (W / 2 + 0.4), 0.1), (xh - 1.4, s * (W / 2 + 0.4), 3.0), 0.08, mat="white", segs=6)
        m.box((0.3, 0.4, 1.0), at=(xh - 1.45, s * (W / 2 + 0.4), 3.2), mat="dark")
        for k, c in enumerate(("red", GREEN)):
            m.box((0.05, 0.26, 0.26), at=(xh - 1.62, s * (W / 2 + 0.4), 3.45 - 0.45 * k), mat=c)
    b.commit("gantry", m)
    j = b.joint("ramp", "pitch", at=(xh, 0, 0), rot=(0, -pitch, 0), min=-3.5, max=5, rate=1.5)
    m = b.buf()
    m.box((Lr, W, 0.28), at=(Lr / 2, 0, -0.16), origin='b', mat="metal")
    for x in range(1, 12):
        m.box((0.3, W - 0.4, 0.5), at=(x * 2.0, 0, -0.62), origin='b', mat="body")
    for s in (-1, 1):
        prof = [(0, -0.5), (3, -0.9), (Lr - 3, -0.9), (Lr, -0.3), (Lr, 0.35), (Lr - 2, 1.0), (2, 1.0), (0, 0.4)]
        m.extrude(prof, 0.35, plane='XZ', at=(0, s * (W / 2 + 0.05), 0), mat="body")
        m.box((Lr - 4, 0.45, 0.12), at=(Lr / 2, s * (W / 2 + 0.05), 1.0), origin='b', mat="white")
        m.box((1.0, 1.0, 0.3), at=(19.0, s * (W / 2 + 0.6), 0.2), mat="body")
    for x in range(1, 12, 2):
        m.box((1.6, 0.16, 0.02), at=(x * 2.0, 0, 0.12), origin='b', mat="white")
    n = 6
    for i in range(n):                                          # flaps that rest on the ship
        y = -W / 2 + W * (i + 0.5) / n
        m.box((3.6, W / n - 0.1, 0.12), at=(Lr + 1.7, y, -0.02), rot=(0, 3, 0), mat="accent" if i % 2 else "dark")
    b.commit("deck", m, parent=j)
    for s in (-1, 1):
        n = "lr"[s < 0]
        top, a = (xg, s * (W / 2 + 0.85), 8.0), radians(pitch)
        eye = (xh + 19.0 * cos(a) - 0.3 * sin(a), s * (W / 2 + 0.85), 19.0 * sin(a) + 0.3 * cos(a))
        b.rig(b.empty(f"eye_{n}", at=(19.0, s * (W / 2 + 0.85), 0.3), parent=j), name=f"eye_{n}")
        b.rig(b.empty(f"pin_{n}", at=top), name=f"pin_{n}")
        bar, rod = b.buf(), b.buf()
        bar.tube((0, 0, 0), (5.2, 0, 0), 0.3, mat="accent", segs=10)
        bar.tube((5.1, 0, 0), (5.4, 0, 0), 0.34, mat="metal", segs=10)
        rod.tube((0, 0, 0), (5.6, 0, 0), 0.17, mat="metal", segs=8)
        b.aimed(f"ram_{n}", bar, top, eye, f"eye_{n}")
        b.aimed(f"rod_{n}", rod, eye, top, f"pin_{n}", parent=j)
    b.light("deck", "flood", at=(xg - 0.8, 0, 8.3), pitch=-55, yaw=180, cd=6000, range=24)
    b.light("bow", "flood", at=(xg + 0.8, 0, 8.3), pitch=-50, cd=6000, range=24)


@part("Dock.DryDock", show=[{}, dict(ship=False)])
def dock_drydock(b, length=66.0, beam=27.0, ship=True):
    """Floating dry dock, pumped out, with a tug on the blocks; a travelling jib crane on the port wing wall.
    ORIGIN: WATERLINE at the centre; long axis X, stern sill at -X.  It floats: place on water.
    Extent: x +-length/2 (+-2 aprons), y +-beam/2 (crane jib may overhang), z -3..26.
    Rig: `slew` yaw (no limits), `hoist` up -3.9..1.7 (at the lowest the hook still clears the tug, the walls and their rails), record `tip`."""
    L, B = float(length), float(beam)
    tw, zp, zt = 3.6, 1.0, 12.5
    m = b.buf()
    m.box((L, B, 3.3), at=(0, 0, -3.0), origin='b', mat="red")
    m.box((L + 0.02, B + 0.02, 0.4), at=(0, 0, 0.3), origin='b', mat="body")
    m.box((L - 0.4, B - 2 * tw - 0.2, 0.3), at=(0, 0, zp - 0.3), origin='b', mat="concrete")
    n = 6
    for s in (-1, 1):
        y = s * (B / 2 - tw / 2)
        m.box((L, tw, zt - 0.7), at=(0, y, 0.7), origin='b', mat="body")
        m.box((L + 0.06, tw + 0.06, 0.6), at=(0, y, zt - 2.4), origin='b', mat="white")
        m.box((L, tw + 0.5, 0.25), at=(0, y, zt), origin='b', mat="metal")
        for i in range(n):                                      # portholes and pump-room doors
            x = -L / 2 + L * (i + 0.5) / n
            m.box((1.1, tw + 0.1, 0.7), at=(x, y, 8.4), mat="glass")
            m.box((0.35, tw + 0.16, 9.0), at=(x + L / n / 2 - 0.3, y, 0.9), origin='b', mat="body")
            m.cyl(0.6, 0.5, axis='Y', at=(x, s * (B / 2 + 0.2), 0.6), segs=10, mat="dark")
            m.box((1.2, 0.08, 2.1), at=(x, s * (B / 2 - tw - 0.02), zp), origin='b', mat="white" if i % 2 else "accent")
        for yy in (-1, 1):
            m.handrail([(-L / 2 + 0.2, y + yy * (tw / 2 + 0.15), zt + 0.25), (L / 2 - 0.2, y + yy * (tw / 2 + 0.15), zt + 0.25)],
                       h=1.1, t=0.08, mat="white", post_every=3.3)
        for x in (-L / 2 + 1.0, L / 2 - 1.0):                   # flood lamps on the ends
            m.tube((x, y, zt + 0.2), (x, y, zt + 4.0), 0.1, mat="white", segs=6)
            m.box((0.5, 0.9, 0.4), at=(x, y, zt + 4.0), mat="white")
            m.box((0.52, 0.7, 0.25), at=(x - 0.03 * (1 if x > 0 else -1), y, zt + 4.0), mat="lens")
        t = b.buf()
        _ladder(t, 0, 0, zp, zt)
        m.merge(t, at=(L / 2 - 4.0, s * (B / 2 - tw), 0), rot=(0, 0, 0 if s > 0 else 180))
    for s in (-1, 1):                                           # apron flaps
        m.box((2.2, B - 2 * tw - 1.0, 0.4), at=(s * (L / 2 + 1.0), 0, 0.5), mat="accent")
    for i in range(int(L / 2.2) - 2):                           # keel blocks
        x = -L / 2 + 3.0 + i * 2.2
        m.box((1.0, 1.6, 0.8), at=(x, 0, zp), origin='b', mat="concrete")
        m.box((1.0, 1.4, 0.35), at=(x, 0, zp + 0.8), origin='b', mat="timber")
    if ship:
        for x in (-7, 0, 7):                                    # bilge shores
            for s in (-1, 1):
                m.box((1.2, 1.2, 2.0), at=(x, s * 3.3, zp), origin='b', mat="timber", taper=(0.7, 0.7))
                m.beam((x, s * (B / 2 - tw), 5.4), (x, s * 5.0, 5.0), 0.3, mat="timber")
    # control house on the starboard wing
    ys = -(B / 2 - tw / 2)
    m.box((7.0, tw - 0.2, 3.0), at=(-L / 2 + 9.0, ys, zt + 0.25), origin='b', mat="white")
    m.box((7.08, tw - 1.0, 1.1), at=(-L / 2 + 9.0, ys, zt + 1.6), origin='b', mat="glass")
    m.box((6.2, tw - 0.12, 1.1), at=(-L / 2 + 9.0, ys, zt + 1.6), origin='b', mat="glass")
    m.box((7.6, tw + 0.4, 0.25), at=(-L / 2 + 9.0, ys, zt + 3.25), origin='b', mat="roof")
    m.tube((-L / 2 + 7.0, ys, zt + 3.4), (-L / 2 + 7.0, ys, zt + 7.0), 0.07, mat="white", segs=6)
    for x in (-L / 6, 0, L / 6, L / 3):                         # winches and bitts along the other wing
        m.box((1.6, 1.3, 0.8), at=(x + 2, ys, zt + 0.25), origin='b', mat="trim")
        m.cyl(0.55, 1.6, axis='Y', at=(x + 3.4, ys, zt + 0.95), segs=10, mat="metal")
    # crane portal on the port wing
    yc, xc = B / 2 - tw / 2, L / 6
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.beam((xc + sx * 1.8, yc + sy * 1.5, zt + 0.7), (xc + sx * 0.9, yc + sy * 0.9, zt + 6.7), 0.3, mat="accent")
            m.cyl(0.35, 0.3, axis='Y', at=(xc + sx * 1.8, yc + sy * 1.5, zt + 0.6), segs=8, mat="dark")
    m.cyl(1.3, 0.8, axis='Z', at=(xc, yc, zt + 7.0), segs=12, mat="accent")
    for sx in (-1, 1):
        m.beam((xc + sx * 1.45, yc - 1.25, zt + 3.2), (xc + sx * 1.45, yc + 1.25, zt + 3.2), 0.2, mat="accent")
    for sy in (-1, 1):
        m.beam((xc - 1.45, yc + sy * 1.25, zt + 3.2), (xc + 1.45, yc + sy * 1.25, zt + 3.2), 0.2, mat="accent")
    b.commit("dock", m)
    if ship:
        from mvk.vehicles.marine import tug
        b.add(tug(), at=(0, 0, zp + 1.15), name="tug")
    zs, R = zt + 7.4, 15.0
    j = b.joint("slew", "yaw", at=(xc, yc, zs), rot=(0, 0, -115), rate=20)
    m = b.buf()
    m.box((3.0, 2.2, 0.3), at=(-0.3, 0, 0), origin='b', mat="metal")
    m.box((1.4, 1.3, 4.6), at=(0, 0, 0.3), origin='b', mat="accent", taper=(0.7, 0.7))
    m.box((1.5, 1.2, 1.7), at=(1.3, 1.0, 0.4), origin='b', mat="white")
    m.box((1.56, 1.26, 0.8), at=(1.3, 1.0, 1.1), origin='b', mat="glass")
    m.box((0.9, 1.0, 0.8), at=(0, 0, 4.9), origin='b', mat="accent", taper=(0.3, 0.6))
    m.truss((0.3, 0, 4.4), (R + 0.3, 0, 4.6), 1.0, 1.0, 0.7, 0.6, chord=0.13, brace=0.08, mat="accent")
    m.truss((-0.3, 0, 4.4), (-5.4, 0, 4.4), 1.0, 0.9, chord=0.13, brace=0.08, mat="accent")
    m.box((1.8, 1.8, 1.5), at=(-4.6, 0, 3.2), origin='b', mat="concrete")
    m.beam((0, 0, 5.6), (R * 0.75, 0, 4.9), 0.08, mat="metal")
    m.beam((0, 0, 5.6), (-5.0, 0, 4.8), 0.08, mat="metal")
    b.commit("jib", m, parent=j)
    _hook(b, j, (xc, yc, zs), -115, (R, 0, 4.2), -6.5, -8.1, -2.5)
    for s in (-1, 1):
        b.light("end_" + "ab"[s > 0], "flood", at=(s * (L / 2 - 1.2), s * (B / 2 - tw / 2), zt + 4.0), pitch=-35, yaw=180 if s > 0 else 0,
                cd=20000, range=45)


def _hook(b, slew, at, yaw, head, hoist, lo, hi, falls=0.18):
    """Hook block hanging `hoist` below `head` (slew space) on two stretching ropes, with its rig."""
    h = b.joint("hoist", "up", at=(head[0], head[1], head[2] + hoist), parent=slew, min=head[2] + lo, max=head[2] + hi, rate=1.5)
    _hook_block(b, h)
    M = [Vector(at), radians(yaw)]

    def world(p):
        c, s = cos(M[1]), sin(M[1])
        return M[0] + Vector((c * p[0] - s * p[1], s * p[0] + c * p[1], p[2]))
    rope = b.buf()
    rope.beam((0, 0, 0), (1, 0, 0), 0.07, mat="dark")
    for i, d in enumerate((-falls, falls)):
        b.rig(b.empty(f"rope_end_{i}", at=(0, d, 0.3), parent=h), name=f"rope_end_{i}")
        rope = b.aimed(f"rope_{i}", rope, world((head[0], head[1] + d, head[2])), world((head[0], head[1] + d, head[2] + hoist + 0.3)),
                       f"rope_end_{i}", parent=slew, stretch=True)


def _hook_block(b, parent, s=1.0):
    """Small crane hook block; its joint origin is the block, the hook seat is 1.1 s below."""
    m = b.buf()
    m.extrude([(-0.35 * s, 0.35 * s), (0.35 * s, 0.35 * s), (0.45 * s, -0.1 * s), (0.15 * s, -0.5 * s), (-0.15 * s, -0.5 * s), (-0.45 * s, -0.1 * s)],
              0.5 * s, plane='XZ', mat="accent")
    m.pipe([(0, 0, -0.5 * s), (0, 0, -0.75 * s), (0.2 * s, 0, -0.9 * s), (0.14 * s, 0, -1.12 * s), (-0.08 * s, 0, -1.15 * s), (-0.2 * s, 0, -0.98 * s)],
           0.07 * s, mat="metal", segs=6)
    b.commit("hook", m, parent=parent)
    b.rig(b.empty("tip", at=(0, 0, -1.1 * s), parent=parent), name="tip")


@part("Dock.BuildingHall", show=[{}])
def dock_building_hall(b, length=60.0, width=34.0, height=26.0):
    """Shipyard building hall: big clad shed with a barrel roof and rooflights, tall sliding doors on +X standing half open
    with a ship's bow inside, workshop annex along +Y.
    ORIGIN: ground at the centre of the hall.  Extent: x -length/2-1 .. length/2+4, y -width/2-1 .. width/2+9, z 0..height + 5."""
    L, W, H = float(length), float(width), float(height)
    rise, t = 4.0, 0.5
    m = b.buf()
    _plinth(m, L + 2.0, W + 1.6)
    m.box((7.0, W - 3.0, 0.65), at=(L / 2 + 3.0, 0, -0.5), origin='b', mat="concrete")

    def arc(y, dz=0.0):
        return H + rise * (1 - (y / (W / 2)) ** 2) + dz
    ys = [-W / 2 + W * i / 10 for i in range(11)]
    dw, dh = 25.0, 21.0
    for s in (-1, 1):
        m.box((L, t, H - 0.15), at=(0, s * (W / 2 - t / 2), 0.15), origin='b', mat="body")
        m.box((L + 0.1, 0.1, 1.6), at=(0, s * (W / 2 + 0.02), 0.15), origin='b', mat="concrete")
        m.box((L - 2, 0.1, 2.0), at=(0, s * (W / 2 + 0.02), H - 4.0), origin='b', mat="glass")
        for i in range(9):
            m.box((0.45, 0.35, H - 0.3), at=(-L / 2 + 1.2 + i * (L - 2.4) / 8, s * (W / 2 + 0.12), 0.15), origin='b', mat="trim")
    # rear and front gables (front with the doorway cut out)
    m.extrude([(-W / 2, 0.15), (W / 2, 0.15)] + [(y, arc(y)) for y in reversed(ys)], t, plane='YZ', at=(-L / 2 + t / 2, 0, 0), mat="body")
    m.extrude([(-W / 2, 0.15), (-dw / 2, 0.15), (-dw / 2, dh), (dw / 2, dh), (dw / 2, 0.15), (W / 2, 0.15)] + [(y, arc(y)) for y in reversed(ys)],
              t, plane='YZ', at=(L / 2 - t / 2, 0, 0), mat="body")
    xr = -L / 2
    m.box((0.1, W, 1.0), at=(xr - 0.02, 0, H - 5.4), origin='b', mat="trim")
    for y in (-10.5, 0, 10.5):
        m.box((0.08, 7.0, 3.0), at=(xr - 0.02, y, H - 9.4), origin='b', mat="glass")
        m.box((0.12, 0.25, 3.0), at=(xr - 0.02, y, H - 9.4), origin='b', mat="white")
    m.box((0.12, 9.0, 8.6), at=(xr - 0.02, 5.0, 0.15), origin='b', mat="trim")           # roller door
    m.box((0.16, 8.2, 8.2), at=(xr - 0.04, 5.0, 0.15), origin='b', mat="white")
    for z in range(1, 8):
        m.box((0.2, 8.2, 0.1), at=(xr - 0.04, 5.0, 0.15 + z), mat="metal")
    m.box((0.12, 1.3, 2.4), at=(xr - 0.02, -5.0, 0.15), origin='b', mat="trim")
    for s in (-1, 1):
        m.box((L + 0.04, 0.08, 1.2), at=(0, s * (W / 2 + 0.02), H - 7.0), origin='b', mat="white")
    e = W / 2 + 0.6
    yr = [-e + 2 * e * i / 10 for i in range(11)]
    m.extrude([(y, arc(y, -0.02)) for y in yr] + [(y, arc(y, 0.35)) for y in reversed(yr)], L + 1.4, plane='YZ', mat="roof")
    for i in range(6):                                          # rooflights lie on the curve
        x = -L / 2 + (i + 0.5) * L / 6
        for s in (-1, 1):
            yy = [s * W * (0.1 + 0.1 * k) for k in range(4)]
            m.extrude([(y, arc(y, 0.2)) for y in yy] + [(y, arc(y, 0.5)) for y in reversed(yy)], 2.6, plane='YZ', at=(x, 0, 0), mat="glass")
        if i < 5:
            m.box((1.8, 1.8, 0.8), at=(x + L / 12, 0, H + rise + 0.25), origin='b', mat="white")
    # door head box and leaves: four leaves, two slid aside to either side
    m.box((2.2, W - 2.0, 1.4), at=(L / 2 + 0.7, 0, dh), origin='b', mat="trim")
    lw = dw / 4
    for k, y in enumerate((-dw / 2 + lw / 2 + 0.2, -dw / 2 + lw / 2 + 0.6, dw / 2 - lw / 2 - 0.6, dw / 2 - lw / 2 - 0.2)):
        x = L / 2 + (0.45 if k in (0, 3) else 1.15)
        m.box((0.4, lw, dh - 0.2), at=(x, y, 0.15), origin='b', mat="white")
        for z in (5.0, 10.0, 15.0):
            m.box((0.5, lw, 0.35), at=(x, y, z), mat="trim")
        m.box((0.46, lw * 0.7, 1.6), at=(x, y, 17.0), origin='b', mat="glass")
    # the ship inside
    hull = b.buf()
    hw, xb = 7.6, L / 2 - 3.0
    secs = []
    for x, w, r in ((-26, 1.0, 0), (0, 1.0, 0), (14, .9, 0), (21, .55, .8), (25, .03, 2.4)):
        x += xb - 26
        secs.append([(x, 0, 1.6 + r), (x, hw * w * .85, 1.8 + r), (x + r * .3, hw * w, 3.6 + r), (x + r * 1.2, hw * min(1, w * 1.3), 8.6), (x + r * 1.6, hw * min(1, w * 1.6), 14.5),
                     (x + r * 1.6, -hw * min(1, w * 1.6), 14.5), (x + r * 1.2, -hw * min(1, w * 1.3), 8.6), (x + r * .3, -hw * w, 3.6 + r), (x, -hw * w * .85, 1.8 + r)])
    lower = [[p for p in (q[0], q[1], q[2], q[3], q[6], q[7], q[8])] for q in secs]
    upper = [[q[3], q[4], q[5], q[6]] for q in secs]
    hull.loft(lower, mat="red")
    hull.loft(upper, mat="trim")
    for i in range(12):
        hull.box((1.0, 2.0, 1.6), at=(xb - 50 + i * 4.0, 0, 0.15), origin='b', mat="timber")
    for s in (-1, 1):                                           # staging beside the bow
        hull.truss((xb - 20, s * 9.8, 7.0), (xb - 4, s * 9.8, 7.0), 1.6, 1.4, bays=6, chord=0.14, brace=0.08, mat="accent", deck=True)
        for x in (xb - 20, xb - 12, xb - 4):
            hull.beam((x, s * 9.8, 0.15), (x, s * 9.8, 6.4), 0.25, mat="accent")
    b.commit("hull", hull)
    # annex
    ya = W / 2 + 4.2
    _plinth(m, L * 0.62, 9.0, -4, ya)
    m.box((L * 0.6, 8.0, 7.2), at=(-4, ya, 0.15), origin='b', mat="white")
    m.box((L * 0.6 + 0.5, 8.4, 0.35), at=(-4, ya, 7.35), origin='b', mat="roof")
    for i in range(8):
        x = -4 - L * 0.3 + (i + 0.5) * L * 0.6 / 8
        _window(m, (x, ya + 4.0, 5.4), 2.4, 1.3, '+Y', frame="trim", sill=False)
        if i % 3 == 1:
            m.box((3.2, 0.1, 3.2), at=(x, ya + 4.02, 0.15), origin='b', mat="trim")
        else:
            _window(m, (x, ya + 4.0, 2.2), 2.4, 1.3, '+Y', frame="trim", sill=False)
    for s in (-1, 1):
        m.box((0.6, 1.4, 0.5), at=(L / 2 + 1.9, s * 8.0, dh + 0.5), mat="metal")
        m.box((0.08, 1.2, 0.36), at=(L / 2 + 2.24, s * 8.0, dh + 0.45), mat="lens")
        b.light("door_" + "ab"[s > 0], "flood", at=(L / 2 + 2.3, s * 8.0, dh + 0.4), pitch=-55, cd=22000, range=42)
    b.commit("hall", m)
    b.light("inside", "flood", at=(L / 2 - 6.0, 0, dh + 2.0), pitch=-70, yaw=180, cd=20000, range=36, color=(1.0, 0.86, 0.66))


@part("Dock.Slipway", show=[{}, dict(boat=False)])
def dock_slipway(b, boat=True):
    """Slipway: concrete ramp with two rails from the hard (-X) into the water (+X), a wheeled cradle carrying a fishing
    boat on it and the hauling winch in its hut at the top.
    ORIGIN: quay level where the slope crosses z=0.  The slip is raised above ground behind the origin and runs down to
    z=-4 in front of it: put the origin on the shoreline.  Extent: x -23..25, y +-4.5, z -11..11.
    Rig: `trolley` forward (cradle and boat along the slope), 0 at rest, max 17 (keel in the water)."""
    g = 0.155
    ang = -degrees(atan2(g, 1))
    xa, xb = -17.0, 25.0

    def z(x):
        return -g * x
    m = b.buf()
    m.extrude([(xa, -0.5), (0.0, -0.5), (0.0, BED), (xb, BED), (xb, z(xb)), (xa, z(xa))], 7.0, plane='XZ', mat="concrete")
    for s in (-1, 1):
        m.beam((xa, s * 1.7, z(xa) + 0.1), (xb, s * 1.7, z(xb) + 0.1), 0.22, 0.2, mat="metal")
        m.beam((xa, s * 1.7, z(xa) + 0.02), (xb, s * 1.7, z(xb) + 0.02), 0.7, 0.1, mat="timber")
        m.beam((xa, s * 3.35, z(xa) + 0.12), (xb, s * 3.35, z(xb) + 0.12), 0.35, 0.3, mat="accent")
    for i in range(8):                                          # side bollards
        x = xa + 1.5 + i * 3.0
        if x < 5:
            for s in (-1, 1):
                m.cyl(0.16, 0.8, axis='Z', at=(x, s * 3.35, z(x) + 0.5), segs=6, mat="white")
    # winch house on a level pad
    zt = z(xa)
    m.box((6.0, 7.0, zt + 0.5), at=(xa - 3.0, 0, -0.5), origin='b', mat="concrete")
    _gable(m, 4.0, 4.6, zt, zt + 2.7, 1.2, wall="white", roof="roof", at=(xa - 3.4, 0), over=0.35)
    m.box((0.1, 2.6, 1.9), at=(xa - 1.42, 0, zt), origin='b', mat="dark")
    m.box((0.2, 2.9, 0.25), at=(xa - 1.38, 0, zt + 1.9), origin='b', mat="trim")
    m.cyl(0.55, 1.6, axis='Y', at=(xa - 0.4, 0, zt + 0.7), segs=12, mat="trim")
    for s in (-1, 1):
        m.box((1.2, 0.2, 1.1), at=(xa - 0.4, s * 0.95, zt), origin='b', mat="accent")
        _window(m, (xa - 3.4, s * 2.3, zt + 1.6), 1.2, 1.0, '+Y' if s > 0 else '-Y', frame="trim")
    lamp = _lamp_post(m, xa - 0.6, 3.1, zt, h=5.5, side=(0, -1))
    b.commit("slip", m)
    b.light("lamp", "flood", at=lamp, pitch=-55, yaw=-20, cd=5000, range=24)
    # cradle: moves in the frame of the slope
    x0 = -6.5
    plane = b.rig(b.empty("slope", at=(x0, 0, z(x0) + 0.2), rot=(0, -ang, 0)), name="slope")
    j = b.joint("trolley", "forward", parent=plane, min=0, max=17, rate=0.8)
    b.rig(b.empty("cradle_eye", at=(-6.4, 0, 0.7), parent=j), name="cradle_eye")
    rope = b.buf()
    rope.beam((0, 0, 0), (1, 0, 0), 0.08, mat="dark")
    a = radians(ang)
    eye = Vector((x0 + -6.4 * cos(a) - 0.7 * sin(a), 0, z(x0) + 0.2 + -6.4 * sin(a) + 0.7 * cos(a)))
    b.aimed("rope", rope, (xa + 0.1, 0, zt + 0.95), eye, "cradle_eye", stretch=True)
    m = b.buf()
    for s in (-1, 1):
        m.box((12.8, 0.35, 0.45), at=(0, s * 1.7, 0.75), mat="body")
        for x in (-5.2, -1.8, 1.8, 5.2):
            m.cyl(0.35, 0.2, axis='Y', at=(x, s * 1.7, 0.35), segs=10, mat="dark")
    for x in (-5.8, -2.0, 2.0, 5.8):
        m.box((0.4, 4.6, 0.4), at=(x, 0, 0.95), mat="body")
        m.box((0.5, 0.5, 0.4), at=(x, 0, 1.3), mat="timber")
        for s in (-1, 1):
            m.beam((x, s * 2.2, 1.0), (x, s * 2.55, 3.7), 0.28, mat="body")
            m.beam((x, s * 1.0, 1.1), (x, s * 2.4, 2.4), 0.2, mat="body")
            if abs(x) < 5:
                m.box((1.0, 0.25, 1.0), at=(x, s * 2.3, 2.7), rot=(s * -10, 0, 0), mat="timber")
    b.commit("cradle", m, parent=j)
    if boat:
        m = b.buf()
        _hull(m, 14.0, 4.4, 2.4, at=(0, 0, 1.5), mat="trim", bottom="red")
        t = b.buf()                                             # wheelhouse forward, gallows aft
        t.box((3.0, 2.6, 2.1), at=(1.6, 0, 0), origin='b', mat="white", taper=(0.88, 0.9))
        t.box((2.9, 2.62, 0.8), at=(1.6, 0, 1.0), origin='b', mat="glass", taper=(0.95, 0.95))
        t.box((3.0, 2.7, 0.15), at=(1.6, 0, 2.1), origin='b', mat="trim")
        t.tube((0.6, 0, 2.2), (0.6, 0, 6.2), 0.09, mat="white", segs=6)
        t.beam((0.6, 0, 3.2), (-3.6, 0, 4.6), 0.1, mat="accent")
        for s in (-1, 1):
            t.beam((-5.6, s * 1.2, 0), (-5.6, s * 1.0, 2.6), 0.16, mat="accent")
        t.beam((-5.6, -1.1, 2.6), (-5.6, 1.1, 2.6), 0.18, mat="accent")
        t.cyl(0.45, 1.4, axis='Y', at=(-0.9, 0, 0.6), segs=10, mat="metal")
        t.box((1.6, 1.5, 0.5), at=(-3.0, 0, 0), origin='b', mat="timber")
        m.merge(t, at=(0, 0, 1.5 + 2.05))
        m.lathe([(0.1, -0.05), (0.55, 0), (0.1, 0.05)], axis='X', at=(-7.1, 0, 2.1), segs=8, mat="accent")
        m.box((0.7, 0.1, 1.3), at=(-7.5, 0, 2.3), mat="red")
        b.commit("boat", m, parent=j)


# ----------------------------------------------------------------------------------------------
# buildings
# ----------------------------------------------------------------------------------------------
@part("Dock.HarbourMaster", show=[{}])
def dock_harbourmaster(b, height=17.0):
    """Harbour master's office: two-storey building with a control tower, raked wrap-around windows, radar and flag mast.
    ORIGIN: ground, centre of the footprint.  Extent: 18 x 11, z 0..height + 9.5.
    Rig: `wheel` yaw, no limits (radar scanner); record `flag` at the truck of the mast."""
    H = float(height)
    m = b.buf()
    _plinth(m, 19.0, 11.5)
    m.box((17.0, 9.0, 6.6), at=(0, 0, 0.15), origin='b', mat="body")
    m.box((17.4, 9.4, 0.5), at=(0, 0, 6.75), origin='b', mat="white")
    m.box((16.6, 8.6, 0.05), at=(0, 0, 7.25), origin='b', mat="roof")
    m.box((17.08, 9.08, 0.3), at=(0, 0, 3.35), origin='b', mat="trim")
    for z in (1.95, 5.25):
        for i in range(6):
            x = -7.1 + i * 2.84
            for s in (-1, 1):
                if not (s > 0 and i in (0, 1)):
                    _window(m, (x, s * 4.5, z), 1.7, 1.4, '+Y' if s > 0 else '-Y', sill=False)
        for y in (-2.8, 2.8) if z < 3 else (-2.8, 0, 2.8):
            _window(m, (8.5, y, z), 1.7, 1.4, '+X', sill=False)
            _window(m, (-8.5, y, z), 1.7, 1.4, '-X', sill=False)
    m.box((0.1, 1.8, 2.4), at=(8.52, 0, 0.15), origin='b', mat="glass")
    m.box((1.8, 3.2, 0.2), at=(9.3, 0, 2.85), origin='b', mat="trim")
    # tower
    tx, ty = -5.4, 3.0
    m.box((4.6, 4.6, H - 0.15), at=(tx, ty, 0.15), origin='b', mat="white")
    m.box((4.66, 1.0, H - 3.0), at=(tx, ty, 1.5), origin='b', mat="trim")
    for k in range(int((H - 9) / 3) + 1):
        for f, p in (('+Y', (tx, ty + 2.3)), ('-Y', (tx, ty - 2.3))):
            _window(m, (*p, 9.2 + 3 * k), 1.2, 1.3, f, sill=False)

    def octo(r, z):
        return [(tx + r * cos(pi / 8 + i * pi / 4), ty + r * sin(pi / 8 + i * pi / 4), z) for i in range(8)]
    m.loft([octo(2.6, H - 0.8), octo(4.4, H), octo(4.4, H + 0.3)], mat="white")
    ring = octo(4.25, H + 0.3)
    m.handrail(ring + ring[:1], h=1.05, t=0.07, mat="white", post_every=1.8)
    m.loft([octo(3.0, H + 0.3), octo(3.05, H + 1.1)], mat="trim")
    m.loft([octo(3.05, H + 1.1), octo(3.55, H + 2.9)], mat="glass")
    for p, q in zip(octo(3.08, H + 1.1), octo(3.6, H + 2.9)):
        m.beam(p, q, 0.14, mat="white")
    m.loft([octo(4.1, H + 2.9), octo(4.1, H + 3.2), octo(3.2, H + 3.6)], mat="white")
    m.tube((tx, ty, H + 3.5), (tx, ty, H + 5.2), 0.16, mat="white", segs=8)
    mx, my = tx - 1.9, ty + 0.8
    m.tube((mx, my, H + 3.3), (mx, my, H + 9.3), 0.09, mat="white", segs=6, r2=0.05)
    m.beam((mx, my - 1.4, H + 6.8), (mx, my + 1.4, H + 6.8), 0.08, mat="white")
    for dy in (-1.2, 1.1):
        m.tube((tx + 1.6, ty + dy, H + 3.4), (tx + 1.6, ty + dy, H + 6.0), 0.03, mat="metal", segs=5)
    m.box((1.6, 1.2, 1.0), at=(4.5, 1.8, 7.28), origin='b', mat="metal")
    m.box((1.6, 1.2, 1.0), at=(2.0, 1.8, 7.28), origin='b', mat="metal")
    b.commit("office", m)
    j = b.joint("wheel", "yaw", at=(tx, ty, H + 5.2), rate=140)
    m = b.buf()
    m.box((0.6, 0.6, 0.35), at=(0, 0, 0), origin='b', mat="metal")
    m.box((0.3, 3.4, 0.4), at=(0.05, 0, 0.35), origin='b', mat="white")
    m.box((0.32, 3.1, 0.1), at=(0.06, 0, 0.5), origin='b', mat="red")
    b.commit("scanner", m, parent=j)
    b.rig(b.empty("flag", at=(mx, my, H + 9.1)), name="flag")
    b.light("entrance", "wall", at=(9.6, 0, 2.75), pitch=-85)
    b.light("control", "arc", at=(tx, ty, H + 3.8), cd=500, range=12, color=(1.0, 0.9, 0.7))


DOORS = ("red", "accent", "trim", "leaf2", "hivis", "white")


@part("Dock.Boathouses", show=[{}, dict(n=3)])
def dock_boathouses(b, n=5, depth=9.0):
    """Row of gabled boathouses side by side, each with double doors in its own colour, facing +X.
    ORIGIN: ground, centre of the footprint.  Extent: depth + 2 along X, n * 4.6 along Y, z 0..6."""
    w = 4.6
    m = b.buf()
    _plinth(m, depth + 2.4, n * w + 0.6, 0.6, 0)
    for i in range(n):
        y = (i - (n - 1) / 2) * w
        eave = 3.3 + 0.25 * (i % 2)
        wall = ("body", "white", "timber")[i % 3]
        c = DOORS[i % len(DOORS)] if not (wall == "white" and DOORS[i % len(DOORS)] == "white") else "trim"
        _gable(m, depth, w - 0.25, 0.15, eave, 1.9, wall=wall, roof="roof", over=0.22, at=(0, y))
        x = depth / 2
        m.box((0.08, 3.3, 2.95), at=(x + 0.04, y, 0.15), origin='b', mat="white" if wall != "white" else "trim")
        for s in (-1, 1):
            m.box((0.08, 1.46, 2.75), at=(x + 0.1, y + s * 0.76, 0.15), origin='b', mat=c)
            m.beam((x + 0.16, y + s * 0.12, 0.4), (x + 0.16, y + s * 1.4, 2.7), 0.05, 0.16, mat="white")
            for z in (0.4, 2.7):
                m.box((0.06, 1.4, 0.16), at=(x + 0.16, y + s * 0.76, z), mat="white")
            k = 1.9 / (w / 2 - 0.12)                            # barge boards
            m.beam((x + 0.25, y, eave + 1.95), (x + 0.25, y + s * (w / 2), eave + 1.95 - k * w / 2), 0.08, 0.28, mat="white")
        _window(m, (x, y, eave + 0.45), 0.7, 0.7, '+X', sill=False)
        if i in (0, n - 1):
            s = -1 if i == 0 else 1
            for xw in (-2.2, 1.6):
                _window(m, (xw, y + s * (w / 2 - 0.125), 1.9), 1.0, 1.0, '+Y' if s > 0 else '-Y')
        m.box((0.3, 0.24, 0.3), at=(x + 0.2, y - w / 2 + 0.3, 2.7), mat="metal")
        m.box((0.2, 0.18, 0.08), at=(x + 0.24, y - w / 2 + 0.3, 2.52), mat="lens")
    b.commit("row", m)
    for i in range(0, n, 2):
        b.light(f"door_{i}", "wall", at=(depth / 2 + 0.6, (i - (n - 1) / 2) * w - w / 2 + 0.3, 2.5), pitch=-70)


@part("Dock.FishMarket", show=[{}])
def dock_fish_market(b, length=26.0, depth=11.0):
    """Fish market hall: long low building, front (+X) open under a red and white awning, with iced fish on the slabs,
    boxes on the quay and a clock turret.
    ORIGIN: ground, centre of the footprint.  Extent: x -depth/2-0.5 .. depth/2+4.2, y +-(length/2 + 0.5), z 0..10.6."""
    L, D, E = float(length), float(depth), 4.6
    x1 = D / 2
    m = b.buf()
    _plinth(m, D + 5.0, L + 1.2, 1.8, 0)
    # back part closed, front bay open
    xb = -D / 2 + 5.6
    m.box((5.6, L, E - 0.15), at=(-D / 2 + 2.8, 0, 0.15), origin='b', mat="body")
    for s in (-1, 1):
        m.box((D - 5.6, 0.35, E - 0.15), at=(xb + (D - 5.6) / 2, s * (L / 2 - 0.18), 0.15), origin='b', mat="body")
        m.box((D + 0.02, 0.1, 1.2), at=(0, s * L / 2, 0.15), origin='b', mat="trim")
        for x in (-D / 2 + 1.6, -D / 2 + 4.0):
            _window(m, (x, s * L / 2, 2.7), 1.1, 1.3, '+Y' if s > 0 else '-Y', frame="trim")
    m.box((0.1, L + 0.1, 1.2), at=(-D / 2, 0, 0.15), origin='b', mat="trim")
    m.box((0.06, L - 0.8, E - 0.2), at=(xb + 0.0, 0, 0.15), origin='b', mat="white")
    bays = 6
    for i in range(bays + 1):
        y = -L / 2 + 0.25 + i * (L - 0.5) / bays
        m.box((0.4, 0.4, E), at=(x1 - 0.2, y, 0.15), origin='b', mat="body")
    _gable(m, L, D, E - 0.02, E + 0.5, 2.4, wall="body", roof="roof", over=0.5, axis='Y')
    for i in range(bays):
        y = -L / 2 + 0.25 + (i + 0.5) * (L - 0.5) / bays
        _window(m, (-D / 2, y, 2.6), 1.8, 1.4, '-X', frame="trim")
        m.box((0.06, 1.7, 2.3), at=(xb + 0.03, y, 0.15), origin='b', mat="trim" if i % 2 else "glass")
        # slab with ice and fish
        m.box((1.3, 3.2, 0.8), at=(x1 - 1.6, y, 0.15), origin='b', mat="trim")
        m.box((1.4, 3.3, 0.12), at=(x1 - 1.6, y, 0.95), rot=(0, 5, 0), origin='b', mat="white")
        for k in range(6):
            m.lathe([(0, -0.33), (0.1, -0.1), (0.08, 0.15), (0.02, 0.27), (0.1, 0.36)], axis='X', at=(x1 - 1.55, y - 1.3 + k * 0.52, 1.12), segs=5,
                    mat=("metal", "hivis", "flower")[(i + k) % 3])
        # awning in stripes
        sw = (L - 0.5) / bays / 4
        for k in range(4):
            yy = y + (k - 1.5) * sw
            c = "red" if k % 2 else "white"
            m.beam((x1 - 0.05, yy, E - 0.5), (x1 + 2.8, yy, E - 1.5), sw, 0.08, mat=c)
            m.box((0.08, sw, 0.4), at=(x1 + 2.78, yy, E - 1.72), mat=c)
    for y in (-L / 2 + 0.4, 0, L / 2 - 0.4):
        m.tube((x1 + 2.7, y, 0.15), (x1 + 2.7, y, E - 1.5), 0.06, mat="white", segs=6)
    for i, (y, n) in enumerate(((-10, 4), (-9, 3), (-3.6, 2), (2.6, 5), (3.6, 3), (9.6, 4))):
        for k in range(n):
            m.box((0.6, 0.86, 0.26), at=(x1 + 1.7 + 0.1 * (i % 2), y, 0.15 + k * 0.28), origin='b', mat=("accent", "trim", "white")[(i + k) % 3], taper=(1.06, 1.04))
    # clock turret on the ridge
    zr = E + 2.7
    m.box((1.7, 1.7, 1.9), at=(0, 0, zr), origin='b', mat="white")
    m.lathe([(1.45, zr + 1.9), (0, zr + 3.2)], axis='Z', segs=4, rot=(0, 0, 45), mat="trim", smooth=False)
    for s in (-1, 1):
        m.cyl(0.55, 0.06, axis='X', at=(s * 0.87, 0, zr + 1.05), segs=12, mat="lens")
        m.box((0.05, 0.08, 0.42), at=(s * 0.92, 0, zr + 1.2), mat="dark")
        m.box((0.05, 0.32, 0.08), at=(s * 0.92, 0.12, zr + 1.05), mat="dark")
    b.commit("hall", m)
    for y in (-L / 3, 0, L / 3):
        b.light(f"bay_{int(y)}", "wall", at=(x1 - 1.0, y, E - 0.4), pitch=-80, cd=2200, range=14)


@part("Dock.Warehouse", show=[{}, dict(bays=1, storeys=5)])
def dock_warehouse(b, bays=3, storeys=4, depth=16.0, bay_w=9.0):
    """Row of brick dockside warehouses: one gable per bay to the quay (+X) with a column of loading doors under a hoist
    beam, arched windows and pale stone bands.
    ORIGIN: ground, centre of the footprint.  Extent: x +-depth/2 (+2.2 hoists), y +-bays * bay_w / 2, z 0..3.6 storeys + 6.
    Rows of the same depth can be put side by side."""
    D, w, sh = float(depth), float(bay_w), 3.6
    W, eave = bays * w, 0.15 + storeys * sh
    rise = 4.2
    m = b.buf()
    _plinth(m, D + 3.0, W + 0.4, 0.5)
    m.box((D, W, 0.7), at=(0, 0, 0.15), origin='b', mat="concrete")
    for i in range(bays):
        y0 = (i - (bays - 1) / 2) * w
        _gable(m, D, w, 0.8, eave, rise, wall="brick", roof="roof", over=0.0, t=0.22, at=(0, y0))
        k = rise / (w / 2)
        for sx in (-1, 1):
            f = '+X' if sx > 0 else '-X'
            x = sx * D / 2
            for s in (-1, 1):                                   # stone-capped gable parapet
                m.beam((x - sx * 0.1, y0, eave + rise + 0.32), (x - sx * 0.1, y0 + s * w / 2, eave + 0.32), 0.45, 0.22, mat="white")
                m.box((0.35, 0.5, eave - 0.3), at=(x + sx * 0.05, y0 + s * (w / 2 - 0.25), 0.8), origin='b', mat="brick")
            for q in range(1, storeys + 1):
                m.box((0.16, w - 1.0, 0.22), at=(x + sx * 0.03, y0, 0.15 + q * sh - 0.2), mat="white")
            m.cyl(0.7, 0.1, axis='X', at=(x + sx * 0.02, y0, eave + 1.9), segs=12, mat="white")
            m.cyl(0.52, 0.1, axis='X', at=(x + sx * 0.06, y0, eave + 1.9), segs=12, mat="glass")
            for q in range(storeys):
                z = 0.15 + q * sh + 1.75
                for s in (-1, 1):
                    _window(m, (x, y0 + s * 2.9, z), 1.2, 1.5, f)
                    m.cyl(0.72, 0.09, axis='X', at=(x + sx * 0.02, y0 + s * 2.9, z + 0.78), segs=12, mat="white")
                    m.cyl(0.58, 0.09, axis='X', at=(x + sx * 0.055, y0 + s * 2.9, z + 0.78), segs=12, mat="glass")
                if sx > 0:                                      # loading doors
                    m.box((0.12, 2.5, 2.8), at=(x + 0.02, y0, 0.15 + q * sh + 0.2), origin='b', mat="white")
                    for s in (-1, 1):
                        m.box((0.1, 1.02, 2.5), at=(x + 0.08, y0 + s * 0.54, 0.15 + q * sh + 0.25), origin='b', mat="body")
                    m.box((0.7, 2.6, 0.14), at=(x + 0.35, y0, 0.15 + q * sh + 0.12), origin='b', mat="timber")
                else:
                    _window(m, (x, y0, z), 1.2, 1.5, f)
        # hoist house and beam
        zc = eave + 0.35
        m.box((1.7, 1.8, 1.0), at=(D / 2 + 0.75, y0, zc), origin='b', mat="body")
        m.extrude([(-1.1, zc + 1.0), (1.1, zc + 1.0), (0, zc + 1.7)], 2.0, plane='YZ', at=(D / 2 + 0.8, y0, 0), mat="roof")
        m.beam((D / 2 - 0.2, y0, zc - 0.05), (D / 2 + 2.2, y0, zc - 0.05), 0.24, 0.3, mat="dark")
        for s in (-1, 1):
            m.beam((D / 2 + 0.1, y0 + s * 0.8, zc - 1.0), (D / 2 + 1.5, y0 + s * 0.8, zc), 0.16, mat="body")
        drop = sh * (1.3 + (i % 3) * 0.7)
        m.beam((D / 2 + 1.9, y0, zc - 0.2), (D / 2 + 1.9, y0, zc - drop), 0.05, mat="dark")
        if i % 2 == 0:
            m.box((0.9, 1.0, 0.8), at=(D / 2 + 1.9, y0, zc - drop - 1.4), origin='b', mat="timber")
            for s in (-1, 1):
                m.beam((D / 2 + 1.9, y0, zc - drop), (D / 2 + 1.9, y0 + s * 0.5, zc - drop - 0.6), 0.05, mat="dark")
        else:
            m.box((0.2, 0.2, 0.3), at=(D / 2 + 1.9, y0, zc - drop - 0.1), mat="accent")
        m.box((0.3, 0.3, 0.3), at=(D / 2 + 0.3, y0 + 1.7, 3.3), mat="metal")
        m.box((0.2, 0.22, 0.08), at=(D / 2 + 0.34, y0 + 1.7, 3.12), mat="lens")
        b.light(f"door_{i}", "wall", at=(D / 2 + 0.5, y0 + 1.7, 3.1), pitch=-70)
    for s in (-1, 1):                                           # end walls
        for q in range(storeys):
            for x in (-D / 4 - 1, 0, D / 4 + 1):
                _window(m, (x, s * W / 2, 0.15 + q * sh + 1.75), 1.2, 1.5, '+Y' if s > 0 else '-Y')
        m.box((D - 0.4, 0.1, 0.22), at=(0, s * W / 2, eave - 0.2), mat="white")
    b.commit("row", m)


# ----------------------------------------------------------------------------------------------
# terminals
# ----------------------------------------------------------------------------------------------
@part("Dock.LoadingArms", show=[{}])
def dock_loading_arms(b, arms=3):
    """Tanker jetty head: concrete platform on piles with marine loading arms reaching out over the -Y berth, manifold,
    gangway tower and a pipe trestle back to the shore (+Y).
    ORIGIN: quay level at the centre of the platform.  Extent: x +-11, y -15 (arms) .. +19 (trestle), z -11..18."""
    m = b.buf()
    m.box((22.0, 13.0, 1.0), at=(0, 0, -0.9), origin='b', mat="concrete")
    m.box((22.2, 13.2, 0.2), at=(0, 0, -0.2), origin='b', mat="concrete")
    for x in (-9.0, -3.0, 3.0, 9.0):
        for y in (-5.0, 0.0, 5.0):
            _pile(m, x, y, -0.8, 0.8)
    for x in (-8.0, 8.0):
        m.cyl(0.55, 0.8, axis='Y', at=(x, -6.8, -1.2), segs=10, mat="dark")
        m.box((3.0, 0.25, 3.2), at=(x, -7.3, -1.4), mat="metal")
        m.box((2.9, 0.1, 3.1), at=(x, -7.47, -1.4), mat="dark")
        _bollard(m, x + (1.8 if x > 0 else -1.8), -5.5, 0.1)
    m.box((5.0, 12.0, 0.6), at=(-7.0, 12.5, -0.5), origin='b', mat="concrete")               # trestle
    for y in (12.0, 18.0):
        for x in (-8.6, -5.4):
            _pile(m, x, y, -0.4, 0.6)
    for k, c in enumerate(("white", "body", "trim", "accent")):
        x = -5.2 - 0.55 * k
        m.pipe([(x, 18.5, 0.75), (x, 3.0 - 0.7 * k, 0.75), (7.0, 3.0 - 0.7 * k, 0.75)], 0.18, mat=c, segs=8)
    for y in (17.0, 13.0, 9.0):
        m.box((2.4, 0.25, 0.45), at=(-6.0, y, 0.1), origin='b', mat="metal")
    for x in (-3, 1.5, 6):
        m.box((0.25, 2.9, 0.45), at=(x, 2.0, 0.1), origin='b', mat="metal")
    m.handrail([(-4.6, 18.4, 0.1), (-4.6, 6.5, 0.1), (10.9, 6.4, 0.1), (10.9, -5.8, 0.1)], t=0.06, mat="accent", post_every=2.5)
    m.handrail([(-9.4, 18.4, 0.1), (-9.4, 6.5, 0.1), (-10.9, 6.4, 0.1), (-10.9, -5.8, 0.1)], t=0.06, mat="accent", post_every=2.5)
    for i in range(int(arms)):
        x = (i - (arms - 1) / 2) * 3.6 - 1.0
        dz = (0.6, 0.0, 0.9)[i % 3]
        base, elbow, head = Vector((x, -3.4, 6.4)), Vector((x, -6.8, 15.2 + dz)), Vector((x, -13.2, 5.2 + dz))
        m.tube((x, -3.4, 0.1), base, 0.38, mat="white", segs=10)
        m.box((1.3, 1.3, 0.3), at=(x, -3.4, 0.1), origin='b', mat="metal")
        m.pipe([(x, -3.4, 0.9), (x, 0.6, 0.9)], 0.22, mat="body")
        m.cyl(0.6, 1.0, axis='X', at=base, segs=12, mat="metal")
        u = (elbow - base).normalized()
        off = Vector((0.35, 0, 0))
        m.tube(base + off, elbow + off, 0.26, mat="body", segs=8)
        m.beam(base - off * 0.4 - u * 4.2, elbow - off * 0.4, 0.22, 0.34, mat="body", up=(1, 0, 0))
        m.box((0.9, 1.1, 1.5), at=base - off * 0.4 - u * 4.2 + Vector((0, 0.2, 0)), mat="accent")
        m.cyl(0.65, 0.3, axis='X', at=elbow - off * 0.4, segs=12, mat="white")
        m.cyl(0.65, 0.3, axis='X', at=base - off * 0.4 + Vector((-0.25, 0, 0)), segs=12, mat="white")
        m.beam(base + Vector((-0.4, 0.6, 0.2)), elbow + Vector((-0.2, 0.55, 0.25)), 0.05, mat="dark")
        m.tube(elbow + off, head + off, 0.2, mat="body", segs=8)
        m.pipe([head + off, head + off + Vector((0, -0.5, -0.5)), head + off + Vector((0, -1.0, -0.4))], 0.2, mat="body")
        m.cyl(0.36, 0.3, axis='Y', at=head + off + Vector((0, -1.15, -0.4)), segs=10, mat="red")
    # gangway tower at +X and the operator's cabin at -X
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.beam((8.0 + sx * 1.2, -2.2 + sy * 1.2, 0.1), (8.0 + sx * 1.2, -2.2 + sy * 1.2, 9.0), 0.22, mat="white")
    for z in (3.0, 6.0, 9.0):
        m.box((2.9, 2.9, 0.12), at=(8.0, -2.2, z), mat="metal")
        for p, q in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            m.beam((8 + 1.2 * p[0], -2.2 + 1.2 * p[1], z - 2.9), (8 + 1.2 * q[0], -2.2 + 1.2 * q[1], z - 0.1), 0.1, mat="white")
    c = [(8 - 1.35, -2.2 - 1.35, 9.06), (8 - 1.35, -2.2 + 1.35, 9.06), (8 + 1.35, -2.2 + 1.35, 9.06), (8 + 1.35, -2.2 - 1.35, 9.06)]
    m.handrail(c, t=0.06, mat="white")
    for s in (-1, 1):
        m.truss((8.0 + s * 0.5, -3.6, 6.7), (8.0 + s * 0.5, -11.5, 5.7), 0.06, 1.0, bays=7, chord=0.09, brace=0.05, mat="white")
    m.beam((8.0, -3.6, 6.2), (8.0, -11.5, 5.2), 1.0, 0.08, mat="metal")
    m.box((3.4, 2.6, 2.7), at=(-8.0, -1.5, 0.1), origin='b', mat="white")
    m.box((3.46, 2.1, 1.1), at=(-8.0, -1.5, 1.2), origin='b', mat="glass")
    m.box((2.9, 2.66, 1.1), at=(-8.0, -1.5, 1.2), origin='b', mat="glass")
    m.box((3.8, 3.0, 0.18), at=(-8.0, -1.5, 2.8), origin='b', mat="trim")
    for x in (-10.4, 10.4):
        m.tube((x, 5.9, 0.1), (x, 5.9, 11.0), 0.13, r2=0.09, mat="white", segs=8)
        m.box((0.9, 0.5, 0.4), at=(x, 5.7, 11.0), mat="white")
        m.box((0.75, 0.06, 0.28), at=(x, 5.43, 10.95), mat="lens")
        b.light("mast_" + "ab"[x > 0], "flood", at=(x, 5.3, 10.9), pitch=-50, yaw=-90, cd=16000, range=34)
    for x in (-4.0, 4.0):                                       # fire monitors
        m.tube((x, 5.2, 0.1), (x, 5.2, 2.2), 0.14, mat="red", segs=8)
        m.tube((x, 5.2, 2.2), (x, 4.2, 2.8), 0.12, r2=0.08, mat="red", segs=8)
    b.commit("jetty", m)


@part("Dock.TrainUnloader")
def dock_train_unloader(b):
    """Train unloading shed (P.Scenery.Bulk.Unloader) finished for the quay: sheet roof with rooflights, coloured bands,
    glazing along the sides, ridge vents and lamps over the portals.  Lay a railway through it along X.
    ORIGIN: ground on the track centreline.  Extent: x +-18.8, y -9..12.6, z -0.5..16.3."""
    from mvk.parts.scenery_bulk import scenery_shed_unloader
    L, W, H, rise = 36.0, 16.0, 13.0, 2.24
    b.add(scenery_shed_unloader(), name="shed")
    m = b.buf()
    m.box((L + 1.6, W + 1.8, 0.51), at=(0, 0, -0.5), origin='b', mat="concrete")
    for s in (-1, 1):
        def at(y, d=0.0):                                       # on the roof slope
            return s * y, H + rise + 0.2 - (rise + 0.15) * y / (W / 2 + 0.8) + d
        a, c = at(0.0, 0.02), at(W / 2 + 0.95, 0.02)
        m.beam((0, *a), (0, *c), L + 1.4, 0.12, mat="roof", up=(0, 0, 1))
        for i in range(6):                                      # rooflights between the frames
            m.beam((-15 + i * 6, *at(2.4, 0.1)), (-15 + i * 6, *at(6.6, 0.1)), 2.0, 0.1, mat="glass", up=(0, 0, 1))
        y = s * (W / 2 + 0.44)
        m.box((L + 0.7, 0.06, 0.9), at=(0, y, 6.5), origin='b', mat="trim")
        m.box((L - 2, 0.06, 1.6), at=(0, y, 9.6), origin='b', mat="glass")
        for i in range(7):
            m.box((0.3, 0.14, H - 6.5), at=(-18 + i * 6, y, 6.5), origin='b', mat="white")
        x = s * (L / 2 + 0.38)
        m.box((0.06, W + 0.8, 0.9), at=(x, 0, 6.5), origin='b', mat="trim")
        m.box((0.06, 7.0, 1.6), at=(x, 0, 9.6), origin='b', mat="glass")
        for e in (-1, 1):                                       # hazard-yellow portal posts
            m.box((0.62, 0.72, 2.2), at=(s * L / 2, e * W / 2, 0.4), origin='b', mat="accent")
        m.box((0.5, 1.2, 0.3), at=(x + s * 0.25, 0, 7.8), mat="metal")
        m.box((0.4, 1.0, 0.06), at=(x + s * 0.25, 0, 7.62), mat="lens")
        b.light("portal_" + "ab"[s > 0], "flood", at=(x + s * 0.3, 0, 7.5), pitch=-60, yaw=0 if s > 0 else 180, cd=6000, range=22)
    for i in range(3):
        m.box((3.0, 1.2, 0.9), at=(-12 + i * 12, 0, H + rise + 0.1), origin='b', mat="white")
    b.commit("trim", m)


@part("Dock.CraneRail", show=[{}, dict(gauge=8.0), dict(gauge=30.5)])
def dock_crane_rail(b, length=12.0, gauge=10.5):
    """Pair of crane rails on concrete beams let into the quay, tileable along X every `length`.
    ORIGIN: quay level midway between the rails (rail top z=0.08).  Extent: y +-(gauge/2 + 0.8).
    gauge 10.5 fits P.Dock.PortalCrane, 30.5 the ship-to-shore crane, 8 V.Stacker, 9 V.StackerReclaimer, 12 V.ShipLoader."""
    L = float(length)
    m = b.buf()
    for s in (-1, 1):
        y = s * gauge / 2
        m.box((L, 1.6, 0.54), at=(0, y, -0.5), origin='b', mat="concrete")
        m.box((L, 0.3, 0.012), at=(0, y, 0.04), origin='b', mat="dark")
        m.box((L, 0.12, 0.04), at=(0, y, 0.04), origin='b', mat="metal")
        for e in (-1, 1):
            m.box((L, 0.14, 0.015), at=(0, y + e * 0.7, 0.04), origin='b', mat="accent")
        for i in range(int(L / 1.5)):
            m.box((0.3, 0.5, 0.025), at=(-L / 2 + 0.75 + i * 1.5, y, 0.04), origin='b', mat="metal")
    b.commit("rails", m)


@part("Dock.SlingLoad", show=[{}])
def dock_sling_load(b):
    """Two timber cases on a pallet in chain slings.  ORIGIN: the ring of the slings (hangs on a crane hook).
    Extent: 2.8 x 1.9, z -3.9..0."""
    m = b.buf()
    m.box((2.8, 1.9, 0.18), at=(0, 0, -3.9), origin='b', mat="timber")
    for x, l, h, c in ((-0.72, 1.25, 1.35, "timber"), (0.65, 1.35, 1.1, "body")):
        m.box((l, 1.7, h), at=(x, 0, -3.72), origin='b', mat=c)
        for z in (0.12, h - 0.12):
            m.box((l + 0.08, 1.78, 0.14), at=(x, 0, -3.72 + z), mat="white" if c == "body" else "timber")
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.beam((0, 0, 0), (sx * 1.3, sy * 0.95, -3.75), 0.05, mat="dark")
    m.cyl(0.12, 0.08, axis='Y', at=(0, 0, 0), segs=8, mat="metal")
    b.commit("load", m)


# double-link level-luffing jib: with these lengths the hook path stays level within 0.4 m from 42 to 78 degrees
_JIB, _FLY, _REAR, _TIE = 29.0, 13.0, 4.8, 24.3
_FOOT, _HEAD = (2.2, 1.7), (-3.0, 11.9)


def _luff(a):
    """(jib head, fly-jib rear pin, fly-jib tip) in the slewing frame for a jib angle in degrees."""
    a = radians(a)
    j = (_FOOT[0] + _JIB * cos(a), _FOOT[1] + _JIB * sin(a))
    dx, dz = _HEAD[0] - j[0], _HEAD[1] - j[1]
    d = hypot(dx, dz)
    u = (d * d + _REAR ** 2 - _TIE ** 2) / (2 * d)
    h = -sqrt(max(0, _REAR ** 2 - u * u))
    k = (j[0] + (dx * u - dz * h) / d, j[1] + (dz * u + dx * h) / d)
    f = _FLY / _REAR
    return j, k, (j[0] + (j[0] - k[0]) * f, j[1] + (j[1] - k[1]) * f)


def _taper(m, pts, mat="body"):
    """Box girder along X through (x, half width, z bottom, z top)."""
    m.loft([[(x, -w, a), (x, w, a), (x, w, c), (x, -w, c)] for x, w, a, c in pts], mat=mat)


@part("Dock.PortalCrane", show=[{}, dict(luff=74.0), dict(grab=True)])
def dock_portal_crane(b, luff=56.0, slew=20.0, drop=13.0, cargo=True, grab=False):
    """Level-luffing harbour jib crane on a four-legged rail portal that a lorry can drive under (8.5 m wide, 5.8 m high,
    along Y).  Double-link jib: the fly jib is held by a tie from the A-frame, so the hook travels level as it luffs.
    ORIGIN: ground (rail top) on the slew axis.  The rails run along Y, 10.5 m apart: P.Dock.CraneRail turned by 90 deg.
    Extent: portal 12 x 13.5; jib radius 13.5..36.5 m, z 0..45.
    Rig: `slew` yaw (no limits); `boom` pitch 42..78, working value = jib angle; `hoist` up -22..-4 (hook block below
    the fly-jib tip, at the lowest the load is just off the ground); records `tip`, `cargo`.  grab=True: a clamshell for bulk
    goods in place of the hook, joint `grab` (max = closed), `cargo` is what it holds.  The fly jib, its tie, the luffing rams and the ropes follow."""
    from mvk.assemblies.running_gear import bogie_cranerail
    from mvk.parts.structures import slew_ring
    from mvk.parts.cabs import cab_operator
    zr, zs = 9.4, 10.3
    m = b.buf()
    for sx in (-1, 1):
        x = sx * 5.25
        m.box((0.9, 10.4, 0.9), at=(x, 0, 1.95), origin='b', mat="body")
        m.box((0.94, 7.4, 0.3), at=(x, 0, 2.25), origin='b', mat="white")
        for sy in (-1, 1):
            b.add(bogie_cranerail(wheels=4, mirror=sx < 0), at=(x, sy * 4.2, 0), rot=(0, 0, -90), name=f"bogie_{sx}{sy}")
            m.box((0.6, 0.7, 0.6), at=(x, sy * 4.2, 1.5), origin='b', mat="body")
            foot, top = (x, sy * 3.7), (sx * 2.0, sy * 1.9)
            m.loft([[(foot[0] + dx * .42, foot[1] + dy * .42, 2.8) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                    [(top[0] + dx * .55, top[1] + dy * .55, zr - 0.6) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]], mat="body")
    m.box((5.4, 5.2, 0.9), at=(0, 0, zr - 0.9), origin='b', mat="body")
    m.box((6.4, 6.2, 0.1), at=(0, 0, zr - 0.05), origin='b', mat="metal")
    t = b.buf()
    _ladder(t, 0, 0, 0.4, 3.9)
    m.merge(t, at=(5.7, -1.4, 0), rot=(0, 0, 90))
    c = [(3.1, 3.0), (-3.1, 3.0), (-3.1, -3.0), (3.1, -3.0), (3.1, 3.0)]
    m.handrail([(x, y, zr + 0.05) for x, y in c], t=0.07, mat="accent")
    m.box((2.8, 1.1, 0.1), at=(4.4, 3.55, zr - 0.1), origin='b', mat="metal")
    m.handrail([(3.1, 4.05, zr), (5.75, 4.05, zr), (5.75, 3.05, zr)], t=0.06, mat="accent")
    m.beam((2.4, 2.4, zr - 0.8), (4.9, 3.5, zr - 0.15), 0.2, mat="body")
    for s in (-1, 1):                                           # lamps under the portal
        m.box((0.4, 0.7, 0.2), at=(0, s * 2.8, zr - 1.0), mat="metal")
        m.box((0.3, 0.55, 0.06), at=(0, s * 2.8, zr - 1.12), mat="lens")
        b.light("portal_" + "ab"[s > 0], "flood", at=(0, s * 2.8, zr - 1.2), pitch=-75, yaw=s * 90, cd=5000, range=18)
    b.commit("portal", m)
    from mvk.parts.structures import stairs
    b.add(stairs(rise=6.4, run=6.2), at=(5.25, -3.1, 2.85), rot=(0, 0, 90), name="stairs")
    b.add(slew_ring(d=4.4, height=0.85), at=(0, 0, zr), name="ring")

    j = b.joint("slew", "yaw", at=(0, 0, zs), rot=(0, 0, slew), rate=9)
    m = b.buf()
    m.box((10.2, 5.0, 0.45), at=(-1.8, 0, 0), origin='b', mat="body")
    m.box((6.4, 4.2, 3.5), at=(-3.4, 0, 0.45), origin='b', mat="body")
    m.box((6.44, 4.24, 0.5), at=(-3.4, 0, 2.95), origin='b', mat="white")
    m.box((6.8, 4.6, 0.2), at=(-3.4, 0, 3.95), origin='b', mat="roof")
    for s in (-1, 1):
        for x in (-5.6, -4.0, -2.4):
            m.box((1.1, 0.06, 0.9), at=(x, s * 2.13, 1.5), origin='b', mat="glass" if x > -5 else "dark")
        m.beam((1.6, s * 2.35, 0.45), (_HEAD[0] + 0.5, s * 0.75, _HEAD[1]), 0.42, 0.55, mat="body")     # A-frame
        m.beam((-6.0, s * 2.35, 0.45), (_HEAD[0] - 0.3, s * 0.75, _HEAD[1]), 0.34, 0.42, mat="body")
        m.beam((0.05, s * 1.95, 4.4), (-4.95, s * 1.95, 4.4), 0.2, mat="body")
        m.box((0.7, 0.25, 1.7), at=(_FOOT[0], s * 1.35, 0.45), origin='b', mat="body", taper=(0.6, 1))
    m.box((1.4, 1.9, 0.7), at=(_HEAD[0], 0, _HEAD[1]), mat="body")
    m.cyl(0.55, 1.7, axis='Y', at=(_HEAD[0], 0, _HEAD[1] + 0.4), segs=12, mat="metal")
    m.beam((-0.95, -1.35, 7.6), (-0.95, 1.35, 7.6), 0.35, mat="body")
    m.box((1.9, 4.6, 2.0), at=(-7.2, 0, -0.4), origin='b', mat="concrete")
    m.box((2.4, 1.7, 0.2), at=(2.6, 3.2, 0.25), origin='b', mat="metal")
    m.box((3.2, 0.3, 0.3), at=(1.6, 2.5, 0.15), origin='b', mat="metal")
    m.handrail([(-1.5, 2.45, 0.45), (1.3, 2.45, 0.45)], t=0.06, mat="accent")
    m.handrail([(3.2, -2.4, 0.45), (-0.1, -2.4, 0.45)], t=0.06, mat="accent")
    b.commit("house", m, parent=j)
    b.add(cab_operator(), at=(2.7, 3.2, 0.45), name="cab", parent=j)
    b.light("work", "flood", at=(3.4, 0, 1.0), pitch=-35, cd=9000, range=34, parent=j)

    # jib
    jib, knee, tip = _luff(luff)
    boom = b.joint("boom", "pitch", at=(_FOOT[0], 0, _FOOT[1]), rot=(0, -luff, 0), parent=j, min=42, max=78, rate=5)
    m = b.buf()
    for s in (-1, 1):
        m.loft([[(x, s * y - s * .16, a), (x, s * y + s * .16, a), (x, s * y + s * .16, c), (x, s * y - s * .16, c)]
                for x, y, a, c in ((-0.3, .95, -.3, .3), (6.5, .62, -.55, .6))], mat="body")
    _taper(m, [(6.3, .8, -.55, .6), (11.0, .75, -.6, .75), (23.0, .5, -.45, .5), (_JIB + 0.2, .38, -.3, .3)])
    _taper(m, [(24.5, .5, -.44, .49), (27.5, .45, -.37, .4)], mat="white")
    m.cyl(0.32, 2.5, axis='Y', segs=10, mat="metal")
    m.box((1.0, 0.7, 0.8), at=(10.0, 0, 1.0), mat="body")
    m.cyl(0.45, 1.3, axis='Y', at=(_JIB, 0, 0), segs=12, mat="metal")
    for x in (3.4,):
        m.box((0.4, 1.6, 0.5), at=(x, 0, 0), mat="body")
    m.handrail([(11.5, 0.72, 0.72), (24.0, 0.45, 0.48)], h=0.9, t=0.05, mat="accent", post_every=2.5)
    b.commit("jib", m, parent=boom)
    b.rig(b.empty("jib_head", at=(_JIB, 0, 0), parent=boom), name="jib_head")
    b.rig(b.empty("tower_head", at=(_HEAD[0], 0, _HEAD[1]), parent=j), name="tower_head")
    b.rig(b.empty("knee", at=(knee[0], 0, knee[1]), parent=j), name="knee", circles=[["jib_head", _REAR], ["tower_head", _TIE]], side=-1)
    cs, sn = cos(radians(slew)), sin(radians(slew))

    def item(p, y=0.0):                                         # slewing frame -> item space
        return Vector((cs * p[0] - sn * y, sn * p[0] + cs * y, zs + p[1]))
    lateral = Vector((-sn, cs, 0))

    def aimed(name, buf, p, q, target, parent, stretch=False, y=0.0):
        """b.aimed for a plane that has been slewed: the lateral axis is the crane's, not the item's."""
        ob = b.aimed(name, buf, item(p, y), item(q, y), target, parent=parent, stretch=stretch)
        from mvk.core import local_matrix
        from mathutils import Matrix
        x = (item(q, y) - item(p, y)).normalized()
        M = Matrix.Translation(item(p, y)) @ Matrix((x, lateral, x.cross(lateral))).transposed().to_4x4()
        if stretch:
            M = M @ Matrix.Diagonal(((item(q, y) - item(p, y)).length, 1, 1, 1))
        ob.matrix_basis = local_matrix(parent).inverted() @ M
        return ob
    m = b.buf()                                                 # tie: a pair of pipes and the hoist ropes above them
    for s in (-1, 1):
        m.tube((0, s * 0.62, 0), (_TIE, s * 0.62, 0), 0.13, mat="body", segs=6)
        m.beam((0, s * 0.2, 0.5), (_TIE, s * 0.2, 0.42), 0.06, mat="dark")
    for x in (_TIE * 0.33, _TIE * 0.66):
        m.box((0.2, 1.3, 0.16), at=(x, 0, 0), mat="body")
    aimed("tie", m, _HEAD, knee, "knee", j)
    m = b.buf()                                                 # fly jib, modelled upside down: +X to the rear pin
    f = b.buf()
    _taper(f, [(-_REAR - 0.3, .5, -.25, .3), (-1.0, .55, -.55, .75), (0.6, .55, -.55, .75), (_FLY + 0.3, .28, -.22, .22)])
    f.cyl(0.45, 1.4, axis='Y', at=(-_REAR, 0, 0.0), segs=12, mat="metal")
    f.cyl(0.55, 0.9, axis='Y', at=(_FLY, 0, 0), segs=12, mat="metal")
    f.box((3.0, 0.62, 0.5), at=(_FLY - 2.6, 0, 0), mat="white")
    f.beam((-0.2, 0, 0.7), (-0.2, 0, 1.7), 0.3, mat="body")
    for s in (-1, 1):
        f.pipe([(-_REAR, s * 0.2, 0.45), (-0.2, s * 0.2, 1.75), (_FLY, s * 0.2, 0.55)], 0.03, mat="dark", segs=4)
    m.merge(f, rot=(0, 180, 0))
    fly = aimed("fly", m, jib, knee, "knee", boom)
    # The hoist must hang plumb whatever the fly jib does: its frame keeps pointing at a mark on the horizon.
    b.rig(b.empty("horizon", at=(20000, 0, tip[1]), parent=j), name="horizon")
    m = b.buf()
    m.box((0.5, 0.7, 0.5), at=(0, 0, -0.7), mat="metal")
    plumb = aimed("plumb", m, tip, (20000, tip[1]), "horizon", fly)
    h = b.joint("hoist", "up", at=(0, 0, -drop), parent=plumb, min=-22.0, max=-4.0, rate=2.0)
    if grab:
        from mvk.parts.implements import grapple_clamshell
        k = 2.3
        b.add(grapple_clamshell(width=1.5, opening=0.0), at=(0, 0, -0.2), scale=k, name="clamshell", parent=h)
        m = b.buf()                                             # sheave block that the four ropes run into
        m.box((1.3, 1.0, 0.7), at=(0, 0, 0.1), mat="accent")
        m.cyl(0.42, 1.1, axis='Y', at=(0, 0, 0.25), segs=12, mat="metal")
        b.commit("grab_head", m, parent=h)
        b.rig(b.empty("tip", at=(0, 0, -0.2 - 2.37 * k), parent=h), name="tip")
        if cargo:
            m = b.buf()
            m.box((1.25 * k, 1.42 * k, 0.42 * k), at=(0, 0, -1.55 * k), origin='b', mat="cargo", taper=(0.45, 0.6))
            m.box((1.1 * k, 1.4 * k, 0.5 * k), at=(0, 0, -2.05 * k), origin='b', mat="cargo")
            b.rig(b.commit("bulk", m, parent=h), name="cargo")
    else:
        _hook_block(b, h, 1.4)
    rope = b.buf()
    rope.beam((0, 0, 0), (1, 0, 0), 0.07, mat="dark")
    for i, y in enumerate((-0.25, 0.25)):
        b.rig(b.empty(f"rope_end_{i}", at=(0, y, 0.4), parent=h), name=f"rope_end_{i}")
        rope = aimed(f"rope_{i}", rope, (tip[0], tip[1] - 0.4), (tip[0], tip[1] - drop + 0.4), f"rope_end_{i}", plumb, stretch=True, y=y)
    if cargo and not grab:
        b.rig(b.add(dock_sling_load(), at=(0, 0, -1.55), name="cargo", parent=h), name="cargo")
    # luffing rams from the A-frame cross beam to the jib
    p0, pr = (-0.95, 7.6), (10.0, 1.2)

    def lug(a):
        a = radians(a)
        return _FOOT[0] + pr[0] * cos(a) - pr[1] * sin(a), _FOOT[1] + pr[0] * sin(a) + pr[1] * cos(a)
    len_ = [hypot(lug(a)[0] - p0[0], lug(a)[1] - p0[1]) for a in range(42, 79, 3)]
    lo, hi = min(len_), max(len_)
    b.rig(b.empty("luff_pin", at=(p0[0], 0, p0[1]), parent=j), name="luff_pin")
    b.rig(b.empty("luff_lug", at=(pr[0], 0, pr[1]), parent=boom), name="luff_lug")
    bar, rod = b.buf(), b.buf()
    bar.tube((0, 0, 0), (0.9 * lo, 0, 0), 0.26, mat="accent", segs=8)
    rod.tube((0, 0, 0), (min(hi - 0.86 * lo, 0.97 * lo), 0, 0), 0.15, mat="metal", segs=8)
    aimed("luff_barrel", bar, p0, lug(luff), "luff_lug", j)
    aimed("luff_rod", rod, lug(luff), p0, "luff_pin", boom)


@part("Dock.ReeferRack", show=[{}])
def dock_reefer_rack(b, rows=4, tiers=3, seed=3):
    """Reefer rack: refrigerated 40 ft boxes stacked against a steel gantry with walkways, power sockets and stairs.
    ORIGIN: ground, centre of the footprint.  Boxes lie along X with their machinery ends on the gantry at -X.
    Extent: about 17 x (rows * 2.75 + 3), z 0..tiers * 2.9 + 1.5."""
    from mvk.parts.containers import container_iso
    from mvk.parts.structures import stairs
    rnd = random.Random(seed)
    pw, H = 2.75, STD["CONT_H_HC"]
    W = rows * pw
    xg = -7.0
    m = b.buf()
    _plinth(m, 17.2, W + 3.4, 0, -0.8)
    box = container_iso(length=40, high_cube=True, style="reefer")
    tops = [tiers - (1 if rnd.random() < 0.4 else 0) for _ in range(rows)]
    for r in range(rows):
        y = (r - (rows - 1) / 2) * pw
        for t in range(tops[r]):
            b.add(box, at=(1.9, y, 0.15 + t * H), rot=(0, 0, 180), name=f"box_{r}_{t}")
        for t in range(tiers):                                  # sockets with a pilot lamp
            z = 0.15 + t * H
            m.box((0.3, 0.6, 0.9), at=(xg + 1.45, y + 0.9, z + 0.6), origin='b', mat="trim")
            m.box((0.05, 0.2, 0.2), at=(xg + 1.28, y + 0.9, z + 1.2), mat="lens")
    for i in range(rows + 1):
        y = (i - rows / 2) * pw
        for x in (xg + 0.1, xg + 1.5):
            m.box((0.22, 0.22, tiers * H + 1.0), at=(x, y, 0.15), origin='b', mat="body")
        for t in range(1, tiers + 1):
            m.box((1.6, 0.16, 0.2), at=(xg + 0.8, y, t * H - 0.05), mat="body")
    for t in range(1, tiers + 1):
        z = 0.15 + t * H
        m.box((1.5, W + 1.6, 0.1), at=(xg + 0.75, -0.7, z - 0.15), origin='b', mat="metal")
        m.handrail([(xg, W / 2, z - 0.05), (xg, -W / 2 - 1.4, z - 0.05)], t=0.06, mat="accent", post_every=2.75)
        # flights zigzag beside the stack; every second one ends on a landing with a gangway back to the gantry
        ys, x0, x1 = -W / 2 - 1.0, xg + 1.5, xg + 4.9
        b.add(stairs(rise=H, run=3.4, width=0.8), at=(x1 if t % 2 else x0, ys, z - H - 0.05), rot=(0, 0, 180 if t % 2 else 0), name=f"stair_{t}")
        if t % 2 == 0:
            m.box((0.9, 1.8, 0.1), at=(x1 + 0.45, ys - 0.45, z - 0.15), origin='b', mat="metal")
            m.box((x1 - xg, 0.85, 0.1), at=((x1 + xg) / 2, ys - 0.92, z - 0.15), origin='b', mat="metal")
            m.handrail([(xg, ys - 1.3, z - 0.05), (x1 + 0.85, ys - 1.3, z - 0.05), (x1 + 0.85, ys + 0.4, z - 0.05)], t=0.06, mat="accent")
            m.beam((x1 + 0.6, ys - 1.0, 0.15), (x1 + 0.6, ys - 1.0, z - 0.15), 0.2, mat="body")
    b.commit("rack", m)
    for s in (-1, 1):
        b.light("bay_" + "ab"[s > 0], "wall", at=(xg - 0.2, s * W / 3, tiers * H), pitch=-60, yaw=180, range=14)
