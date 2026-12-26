"""P.House.* -- small dwellings for the edge of town.  Origin at ground level in the centre of the house, front door on +X."""
from mvk.core import part, MeshBuf
from mvk.parts.minesite import _panel, _windows, _door


def _gable(m, L, W, H, rise, roof, over=0.45, at=(0, 0, 0), yaw=0.0):
    """Walls L x W with a pitched roof, ridge along Y at yaw 0: eaves to the front (+X) and back."""
    c = MeshBuf()
    c.extrude([(-L / 2, 0), (L / 2, 0), (L / 2, H), (0, H + rise), (-L / 2, H)], W, plane='XZ', mat='body')
    k, e = rise / (L / 2), L / 2 + over
    c.extrude([(-e, H - over * k + 0.04), (0, H + rise + 0.04), (e, H - over * k + 0.04), (e, H - over * k + 0.24), (0, H + rise + 0.26), (-e, H - over * k + 0.24)],
              W + 2 * over, plane='XZ', mat=roof)
    for s in (-1, 1):
        c.box((0.14, W + 2 * over, 0.18), at=(s * (e + 0.05), 0, H - over * k), origin='b', mat='white')
    c.box((L + 0.12, W + 0.12, 0.75), at=(0, 0, -0.4), origin='b', mat='concrete')
    m.merge(c, at=at, rot=(0, 0, yaw))


def _chimney(m, x, y, z0, z1):
    m.box((0.75, 0.75, z1 - z0), at=(x, y, z0), origin='b', mat='brick')
    m.box((0.95, 0.95, 0.15), at=(x, y, z1), origin='b', mat='white')
    m.cyl(0.18, 0.4, axis='Z', at=(x, y, z1 + 0.3), segs=8, mat='brick')


def _shrubs(m, spots):
    for i, (x, y, r) in enumerate(spots):
        m.lathe([(0.0, 0.0), (r, r * 0.35), (r * 0.8, r * 1.0), (0.0, r * 1.35)], axis='Z', at=(x, y, 0), segs=8, mat='leaf2' if i % 3 == 1 else 'leaf', smooth=False)


@part("House.Detached", show=[{}, dict(style=1), dict(style=2)])
def house_detached(b, style=0):
    """Family house.  style 0: two storeys, eaves to the street, porch; 1: bungalow with a wing and a garage; 2: tall gable to the street
    with a bay window.  Extent about 11 x 14 m, z 0..8.5.  Point: smoke (chimney)."""
    m = b.buf()
    if style == 0:
        _gable(m, 8.0, 10.0, 5.4, 2.7, 'brick')
        _chimney(m, -1.0, 3.6, 6.4, 9.0)
        top = (-1.0, 3.6, 9.5)
        for f, x in (('+x', 4.0), ('-x', -4.0)):
            _windows(m, f, x, 0, 3.6, w=1.3, h=1.3, n=3, pitch=3.2)
        _windows(m, '+x', 4.0, -3.2, 1.0, w=1.7, h=1.4)
        _windows(m, '+x', 4.0, 3.2, 1.0, w=1.7, h=1.4)
        _windows(m, '-x', -4.0, 2.6, 1.0, w=2.2, h=1.4)
        for s, f in ((1, '+y'), (-1, '-y')):
            _windows(m, f, 0, s * 5.0, 1.0, w=1.2, h=1.3, n=2, pitch=3.6)
            _windows(m, f, 0, s * 5.0, 3.6, w=1.2, h=1.3, n=2, pitch=3.6)
        _door(m, '+x', 4.0, 0, z=0.3)
        m.box((1.7, 2.4, 0.18), at=(4.8, 0, 2.75), origin='b', mat='brick')
        for s in (-1, 1):
            m.box((0.14, 0.14, 2.6), at=(5.45, s * 1.0, 0.15), origin='b', mat='white')
        m.box((1.8, 2.4, 0.5), at=(4.85, 0, -0.3), origin='b', mat='concrete')
        lamp = (4.4, 0, 2.6)
        _shrubs(m, [(4.7, 2.4, 0.55), (4.7, 3.7, 0.65), (4.7, -2.5, 0.6), (4.7, -4.0, 0.5)])
    elif style == 1:
        _gable(m, 7.6, 12.0, 2.9, 2.2, 'roof', at=(-1.0, 1.0, 0))
        _gable(m, 5.0, 6.0, 2.9, 1.7, 'roof', at=(2.4, 4.0, 0), yaw=90)
        _chimney(m, -1.8, -1.6, 3.8, 6.4)
        top = (-1.8, -1.6, 6.9)
        _windows(m, '+x', 5.4, 4.0, 0.9, w=2.3, h=1.4)
        _windows(m, '+x', 2.8, -0.2, 0.9, w=1.6, h=1.4)
        _door(m, '+x', 2.8, -2.0, z=0.2)
        _door(m, '+x', 2.8, -3.95, z=0.1, w=2.0, h=2.2)
        _windows(m, '-x', -4.8, 1.0, 0.9, w=1.6, h=1.3, n=4, pitch=2.8)
        _windows(m, '-y', -1.0, -5.0, 0.9, w=1.2, h=1.2, n=2, pitch=3.2)
        _windows(m, '+y', -1.0, 7.0, 0.9, w=1.2, h=1.2, n=2, pitch=3.2)
        m.box((3.4, 2.8, 0.42), at=(4.6, -3.9, -0.35), origin='b', mat='concrete')
        lamp = (3.2, -2.9, 2.4)
        _shrubs(m, [(3.5, -0.2, 0.5), (5.9, 2.6, 0.5), (5.9, 5.4, 0.55)])
    else:
        _gable(m, 7.4, 9.4, 5.6, 3.6, 'brick', yaw=90)
        _chimney(m, -2.6, 1.9, 6.6, 9.8)
        top = (-2.6, 1.9, 10.3)
        f = 4.7
        m.box((1.1, 2.9, 2.5), at=(f + 0.4, -1.6, -0.1), origin='b', mat='body')
        m.box((1.14, 2.7, 1.4), at=(f + 0.42, -1.6, 0.8), origin='b', mat='glass')
        m.box((1.35, 3.2, 0.18), at=(f + 0.45, -1.6, 2.4), origin='b', mat='white')
        for y in (-2.95, -1.6, -0.25):
            m.box((1.18, 0.12, 1.5), at=(f + 0.42, y, 0.75), origin='b', mat='white')
        _door(m, '+x', f, 1.9, z=0.3)
        m.box((1.0, 1.9, 0.14), at=(f + 0.4, 1.9, 2.75), origin='b', mat='trim')
        m.box((1.2, 1.7, 0.5), at=(f + 0.5, 1.9, -0.3), origin='b', mat='concrete')
        _windows(m, '+x', f, 0, 3.6, w=1.3, h=1.4, n=2, pitch=3.2)
        _windows(m, '+x', f, 0, 6.5, w=1.0, h=1.1)
        _windows(m, '-x', -f, 0, 1.0, w=1.5, h=1.4, n=2, pitch=3.2)
        _windows(m, '-x', -f, 0, 3.6, w=1.3, h=1.4, n=2, pitch=3.2)
        for s, g in ((1, '+y'), (-1, '-y')):
            _windows(m, g, 0, s * 3.7, 1.0, w=1.2, h=1.3, n=2, pitch=4.2)
            _windows(m, g, 0, s * 3.7, 3.6, w=1.2, h=1.3, n=2, pitch=4.2)
        lamp = (f + 0.6, 2.6, 2.5)
        _shrubs(m, [(f + 0.7, 3.3, 0.5), (f + 1.6, -3.0, 0.5), (f + 1.7, -0.4, 0.4)])
    m.box((0.2, 0.2, 0.25), at=lamp, origin='b', mat='lens')
    b.light("porch", "wall", at=(lamp[0] + 0.3, lamp[1], lamp[2]), pitch=-60, cd=700)
    b.commit("house", m)
    b.rig(b.empty("smoke", at=top), name="smoke", rate=0.12)


@part("House.Terrace", show=[{}])
def house_terrace(b, n=4, width=5.4):
    """Row of n terraced houses, front doors on +X, dormers, chimneys on the party walls.  Extent: x +-5.6, y +-(n width / 2 + 0.5), z 0..9.
    Point: smoke."""
    m = b.buf()
    W = n * width
    _gable(m, 8.4, W, 5.6, 3.0, 'brick')
    for i in range(n):
        y = (i - (n - 1) / 2) * width
        s = 1 if i % 2 else -1
        if i % 2:                                               # every other front is painted white
            m.box((0.1, width - 0.02, 5.55), at=(4.22, y, 0.1), origin='b', mat='white')
        x = 4.27 if i % 2 else 4.2
        _door(m, '+x', x, y + s * 1.6, z=0.3, w=1.0)
        m.box((0.8, 1.5, 0.12), at=(4.6, y + s * 1.6, 2.7), origin='b', mat='trim')
        m.box((0.9, 1.4, 0.5), at=(4.7, y + s * 1.6, -0.3), origin='b', mat='concrete')
        _windows(m, '+x', x, y - s * 0.9, 1.0, w=1.9, h=1.5)
        _windows(m, '+x', x, y, 3.7, w=1.2, h=1.4, n=2, pitch=2.5)
        _windows(m, '-x', -4.2, y, 1.0, w=1.3, h=1.4, n=2, pitch=2.5)
        _windows(m, '-x', -4.2, y, 3.7, w=1.3, h=1.4, n=2, pitch=2.5)
        m.box((1.8, 1.7, 1.5), at=(2.55, y, 6.2), origin='b', mat='white')                                   # dormer
        _panel(m, '+x', 3.45, y, 6.55, 1.2, 0.95, 'glass', 0.05)
        m.box((2.3, 2.1, 0.16), at=(2.45, y, 7.7), origin='b', mat='roof')
        m.box((0.12, 1.7, 0.9), at=(5.55, y - s * 0.9, 0), origin='b', mat='leaf')                           # hedge in front
    for i in range(n + 1):
        if i in (1, 3):
            _chimney(m, -0.6, (i - n / 2) * width, 7.6, 10.0)
    b.commit("terrace", m)
    b.rig(b.empty("smoke", at=(-0.6, (1 - n / 2) * width, 10.5)), name="smoke", rate=0.12)
