"""P.Viaduct.* -- a road viaduct in pieces: concrete piers and a box-girder deck, finished or under construction.

Both stand on the ground at their origin and line up along X every 24 m: the deck rests on the bearings of piers of the same `height`."""
from mvk.core import part


def _scaffold(m, x0, x1, y0, y1, z1, lift=2.0):
    """Tube scaffold round a rectangle, with boards and yellow rails."""
    n = int(z1 / lift)
    ys = [y0 + (y1 - y0) * i / 3 for i in range(4)]
    for x in (x0, x1):
        for y in ys:
            m.tube((x, y, 0), (x, y, z1 + 1.1), 0.05, mat='metal', segs=5)
        for k in range(1, n + 1):
            s = 1 if x == x1 else -1
            m.box((0.8, y1 - y0 + 0.4, 0.07), at=(x - s * 0.4, (y0 + y1) / 2, k * lift), mat='timber')
            m.beam((x, y0, k * lift + 1.0), (x, y1, k * lift + 1.0), 0.05, mat='accent')
        m.beam((x, ys[0], 0.1), (x, ys[1], z1), 0.05, mat='metal')
        m.beam((x, ys[3], 0.1), (x, ys[2], z1), 0.05, mat='metal')
    for y in (y0, y1):
        for k in range(1, n + 1):
            m.beam((x0, y, k * lift + 1.0), (x1, y, k * lift + 1.0), 0.05, mat='accent')


@part("Viaduct.Pier", show=[{}, dict(finished=False)])
def viaduct_pier(b, height=9.0, finished=True):
    """Concrete hammerhead pier: footing, rounded column, cross-head 8.4 m wide with two bearings (their tops at z = height).
    finished=False: the column stands in its formwork and scaffolding, starter bars on top, no cross-head yet.
    ORIGIN: ground, centre.  Extent: x +-2.6, y +-4.2, z 0..height.  Traffic passes beside it."""
    H = float(height)
    m = b.buf()
    m.box((4.4, 5.6, 0.75), at=(0, 0, -0.5), origin='b', mat='concrete')
    top = H - 2.3 if finished else H - 2.9
    for s in (-1, 1):
        m.cyl(0.85, top, axis='Z', at=(0, s * 0.9, top / 2), segs=16, mat='concrete')
    m.box((1.7, 1.8, top), origin='b', mat='concrete')
    if finished:
        z0, z1 = H - 2.3, H - 0.3
        m.extrude([(-1.75, z0), (1.75, z0), (4.2, z1 - 0.8), (4.2, z1), (-4.2, z1), (-4.2, z1 - 0.8)], 2.1, plane='YZ', mat='concrete')
        for s in (-1, 1):
            m.box((0.9, 0.9, 0.18), at=(0, s * 1.9, z1), origin='b', mat='concrete')
            m.box((0.7, 0.7, 0.12), at=(0, s * 1.9, z1 + 0.18), origin='b', mat='dark')
    else:
        for s in (-1, 1):                                       # climbing formwork round the upper part
            m.box((0.14, 4.0, 2.6), at=(s * 0.98, 0, top - 2.5), origin='b', mat='accent')
            m.box((2.1, 0.14, 2.6), at=(0, s * 1.93, top - 2.5), origin='b', mat='accent')
            for k in range(3):
                m.box((0.12, 4.2, 0.16), at=(s * 1.1, 0, top - 2.1 + 0.9 * k), mat='red')
                m.box((2.3, 0.12, 0.16), at=(0, s * 2.05, top - 2.1 + 0.9 * k), mat='red')
        for i in range(8):                                      # starter bars
            for s in (-1, 1):
                m.tube((s * 0.6, -1.4 + 0.4 * i, top - 0.1), (s * 0.6, -1.4 + 0.4 * i, top + 1.5), 0.035, mat='metal', segs=4)
        for z in (0.5, 1.1):
            m.box((1.3, 2.95, 0.05), at=(0, 0, top + z), mat='metal')
        _scaffold(m, -2.3, 2.3, -2.9, 2.9, 2.0 * int((top - 0.6) / 2))
    b.commit("pier", m)
    b.socket("top", at=(0, 0, H))


@part("Viaduct.Deck", show=[{}, dict(finished=False)])
def viaduct_deck(b, length=24.0, height=9.0, finished=True):
    """One span of a road viaduct: box girder on piers of the same `height`, cantilevered slab 10.4 m wide, parapets.
    finished=False: the +X half is still reinforcement and formwork on a hanging platform.
    ORIGIN: ground below the middle of the span.  Extent: x +-length/2, y +-5.4, z height .. height + 3.2."""
    L, z = float(length), float(height)
    D = 1.9
    m = b.buf()
    x0, x1 = -L / 2, (L / 2 if finished else 0.0)
    n, xm = x1 - x0, (x0 + x1) / 2
    m.extrude([(-2.4, z), (2.4, z), (3.0, z + D - 0.35), (5.2, z + D - 0.15), (5.2, z + D + 0.1), (-5.2, z + D + 0.1), (-5.2, z + D - 0.15), (-3.0, z + D - 0.35)],
              n, plane='YZ', at=(xm, 0, 0), mat='concrete')
    t = z + D + 0.1
    if finished:
        m.box((n, 9.2, 0.08), at=(xm, 0, t), origin='b', mat='roof')
        for k in range(int(L / 6)):
            m.box((2.6, 0.16, 0.03), at=(x0 + 3 + 6 * k, 0, t + 0.08), origin='b', mat='white')
    for s in (-1, 1):
        m.box((n, 0.35, 0.85), at=(xm, s * 5.0, t), origin='b', mat='concrete')
        m.box((n, 0.1, 0.1), at=(xm, s * 5.0, t + 1.12), mat='metal')
        for k in range(int(n / 3)):
            m.box((0.1, 0.1, 0.3), at=(x0 + 1.5 + 3 * k, s * 5.0, t + 0.82), origin='b', mat='metal')
    if not finished:
        for i in range(14):                                     # reinforcement of the next segment
            y = -4.9 + 9.8 * i / 13
            m.tube((x1 - 0.2, y, t - 0.12), (x1 + 4.6, y, t - 0.12), 0.04, mat='metal', segs=4)
        for k in range(5):
            m.box((0.05, 9.9, 0.05), at=(x1 + 0.6 + 0.9 * k, 0, t - 0.07), mat='metal')
        # formwork traveller: tray under the new segment, hung from two trusses that stand on the finished deck
        m.box((5.4, 10.8, 0.25), at=(x1 + 2.7, 0, z + D - 0.75), mat='timber')
        m.box((5.4, 5.2, 0.3), at=(x1 + 2.7, 0, z - 0.25), mat='accent')
        for s in (-1, 1):
            m.truss((x1 - 5.5, s * 3.2, t + 1.8), (x1 + 5.4, s * 3.2, t + 1.8), 0.6, 1.4, mat='accent')
            for x in (x1 - 5.2, x1 - 0.8):
                m.box((0.4, 0.8, 1.1), at=(x, s * 3.2, t), origin='b', mat='accent')
            for x in (x1 + 0.6, x1 + 5.1):
                m.beam((x, s * 3.2, t + 1.2), (x, s * 3.2, z + D - 0.8), 0.1, mat='metal')
                m.beam((x, s * 2.4, z + D - 0.8), (x, s * 2.4, z - 0.2), 0.1, mat='metal')
            m.handrail([(x1 + 0.1, s * 5.3, z + D - 0.62), (x1 + 5.3, s * 5.3, z + D - 0.62)], mat='accent')
        m.handrail([(x1 + 5.3, -5.3, z + D - 0.62), (x1 + 5.3, 5.3, z + D - 0.62)], mat='accent')
        for x in (x1 + 0.6, x1 + 5.1):
            m.beam((x, -3.4, t + 2.6), (x, 3.4, t + 2.6), 0.25, mat='accent')
    b.commit("deck", m)
