"""V.Scraper -- wheel tractor-scraper: the tractor of the articulated dump truck in front of a scraper bowl on a gooseneck."""
from math import radians, sin, cos
from mvk.core import vehicle, STD, sock, local_matrix
from mvk.parts.artic import frame_adt_front
from mvk.parts.wheels import axle_em
from mvk.parts.cabs import cab_operator
from mvk.parts.implements import _cheek
from mvk.vehicles.mining import _halves, _roof, _exhaust


@vehicle("Scraper", show=[{}, dict(steer=25.0, load=False)])
def scraper(b, steer=0.0, load=True):
    """Twin-engined motor scraper, 25 m3 class: 16.4 L x 3.6 W x 3.9 H, two axles.  The bowl hangs between the draft arms of the
    gooseneck and the rear axle; its cutting edge goes down into the ground to scrape, the apron closes it in front.
    ORIGIN: ground, centre of the overall length, centreline.  Params: steer (degrees, + = left), load (heaped earth).
    RIG: waist, lift (bowl about its rear pins: 0 = carried 0.4 m above ground, -5 = cutting), tip (cutting edge), heap, smoke, smoke2."""
    d, w, track, limit = STD["EM_TIRE_D"], STD["EM_TIRE_W"], 2.65, 40.0
    steer = max(-limit, min(limit, steer))
    fr = frame_adt_front(tyre_d=d, tyre_w=w, track=track)
    axle, cab = axle_em(track=track, d=d, w=w), cab_operator(style='loader')
    x_front, x_tail, x_axle = sock(fr, "front").x, -11.4, -9.0
    x0 = -(x_front + x_tail) / 2
    fe, re, bend = _halves(b, x0, limit, steer, share=1.0)
    b.add(fr, parent=fe)
    b.add(axle, at=sock(fr, "axle"), parent=fe, name="axle_front")
    b.add(cab, at=sock(fr, "cab"), parent=fe)
    _roof(b, sock(fr, "cab"), fe)
    _exhaust(b, sock(fr, "exhaust"), fe)

    # gooseneck: hitch post, neck over the front wheels' swing, cross tube, draft arms down to the bowl's sides
    m = b.buf()
    m.cyl(0.34, 1.7, axis='Z', at=(0, 0, 1.45), segs=14, mat="metal")
    m.extrude([(-0.55, 0.75), (0.42, 0.75), (0.42, 2.15), (-0.3, 2.95), (-2.5, 3.1), (-2.5, 2.45), (-0.95, 2.3), (-0.55, 1.9)], 0.75, plane='XZ')
    m.tube((-2.3, -1.98, 2.75), (-2.3, 1.98, 2.75), 0.34, mat="body", segs=12)
    for s in (-1, 1):
        m.extrude([(-1.95, 3.0), (-2.6, 3.05), (-5.6, 1.85), (-5.6, 1.4), (-5.1, 1.4), (-2.0, 2.45)], 0.22, plane='XZ', at=(0, s * 1.92, 0))
        m.cyl(0.24, 0.34, axis='Y', at=(-5.35, s * 1.92, 1.62), segs=12, mat="metal")
        m.box((0.34, 0.3, 0.6), at=(-2.3, s * 1.35, 2.9), origin='b')
    # rear frame: push block, engine over the axle
    m.box((2.4, 1.5, 0.75), at=(x_axle, 0, 1.15), origin='b')
    m.loft([[(x, -y, z0), (x, y, z0), (x, y, z1 - 0.15), (x, y - 0.18, z1), (x, -y + 0.18, z1), (x, -y, z1 - 0.15)]
            for x, y, z0, z1 in ((-10.85, 0.95, 1.55, 2.75), (-8.75, 0.95, 1.75, 2.95))])
    m.box((0.06, 1.5, 0.85), at=(-10.88, 0, 1.75), origin='b', mat="dark")
    for s in (-1, 1):
        m.box((1.5, 0.05, 0.6), at=(-9.7, s * 0.96, 1.95), origin='b', mat="dark")
        m.extrude([(-10.1, 1.75), (-9.7, 2.1), (-8.3, 2.1), (-7.9, 1.75), (-7.9, 1.85), (-8.25, 2.2), (-9.75, 2.2), (-10.1, 1.85)], 0.85, plane='XZ',
                  at=(0, s * 1.33, 0.08), mat="trim")
        m.box((0.1, 0.3, 0.18), at=(-11.02, s * 1.25, 1.35), mat="red")
        m.beam((-10.7, s * 0.6, 1.3), (-10.95, s * 1.4, 1.35), 0.12)
    m.box((0.5, 1.3, 0.7), at=(-11.1, 0, 0.85), origin='b', mat="accent")
    m.box((0.12, 1.5, 0.9), at=(-11.36, 0, 0.75), origin='b', mat="metal")
    m.tube((-9.2, 0.55, 2.9), (-9.2, 0.55, 3.5), 0.08, mat="metal", segs=8)
    b.commit("gooseneck", m, parent=re)
    b.add(axle, at=(x_axle, 0, d / 2), parent=re, name="axle_rear")
    b.rig(b.empty("smoke2", at=(-9.2, 0.55, 3.55), parent=re), name="smoke2", rate=0.2)

    # the bowl, in the frame of its rear pins
    px, pz = -7.7, 1.25
    j = b.joint("lift", "pitch", at=(px, 0, pz), parent=re, min=-6, max=2, rate=5)
    T = lambda x, z: (x - px, z - pz)
    m = b.buf()
    floor = [T(-3.3, 0.4), T(-7.35, 0.5), T(-7.75, 1.0), T(-7.75, 2.35), T(-7.95, 2.35), T(-7.95, 0.9), T(-7.45, 0.35), T(-3.3, 0.28)]
    m.extrude(floor, 3.4, plane='XZ', mat=["worn"] * 3 + ["body"] * 3 + ["worn"] * 4)            # bare inside and underneath
    for s in (-1, 1):
        _cheek(m, [T(-3.0, 0.4), T(-7.45, 0.36), T(-7.95, 0.9), T(-7.95, 2.35), T(-7.2, 2.6), T(-4.2, 2.6), T(-3.4, 1.9)], 0.12, s * 1.7, lead=(6,))
        m.beam((*T(-7.2, 0)[:1], s * 1.72, T(0, 2.6)[1]), (T(-4.2, 0)[0], s * 1.72, T(0, 2.6)[1]), 0.2, 0.18, mat="trim")
        for x in (-6.6, -5.9, -4.6):
            m.box((0.12, 0.1, 1.8), at=(T(x, 0)[0], s * 1.79, T(0, 0.6)[1]), origin='b')
        # lift cylinders up to the cross tube are short links here
        m.box((0.3, 0.2, 0.3), at=(T(-3.9, 0)[0], s * 1.35, T(0, 2.3)[1]), mat="metal")
    m.box((0.35, 3.5, 0.05), at=(T(-3.2, 0)[0], 0, T(0, 0.33)[1]), rot=(0, 8, 0), mat="worn")
    arc = [(-3.35 + 1.15 * sin(radians(a)), 1.35 - 1.0 * cos(radians(a))) for a in range(0, 100, 14)]      # apron
    inner = [(x - 0.09, z + 0.05) for x, z in reversed(arc)]
    m.extrude([T(*p) for p in arc + inner], 3.24, plane='XZ', mat=["body"] * len(arc) + ["worn"] * (len(arc) + 2))
    for s in (-1, 1):
        m.beam((T(-2.3, 0)[0], s * 1.5, T(0, 1.4)[1]), (T(-4.6, 0)[0], s * 1.5, T(0, 2.3)[1]), 0.14, 0.2)
    b.commit("bowl", m, parent=j)
    b.rig(b.empty("tip", at=(T(-3.1, 0)[0], 0, T(0, 0.33)[1]), parent=j), name="tip")
    if load:
        h = b.buf()
        rows = [(-7.7, 0.0), (-6.9, 0.45), (-5.6, 0.75), (-4.4, 0.55), (-2.75, -0.75)]
        for (xa, za), (xb, zb) in zip(rows, rows[1:]):
            h.loft([[(x + 5.5, -1.62, -0.9), (x + 5.5, 1.62, -0.9), (x + 5.5, 1.62, min(0, z)), (x + 5.5, 0.8, z * 0.9 + 0.02), (x + 5.5, -0.7, z + 0.04), (x + 5.5, -1.62, min(0, z))]
                    for x, z in ((xa, za), (xb, zb))], mat="terrain", caps=False)
        b.rig(b.commit("heap", h, at=(T(-5.5, 0)[0], 0, T(0, 2.25)[1]), parent=j), name="heap")
    bend()
    b.socket("front", at=local_matrix(fe) @ sock(fr, "front"), rot=(0, 0, steer))
