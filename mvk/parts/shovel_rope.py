"""Electric rope shovel front-end parts (P&H 4100 / CAT 7495 class): the fixed box boom with shipper shaft
and point sheaves, and the dipper on its twin dipper handle.

Kinematics (see V.Shovel.Rope): the boom is pinned at its foot and held at ~45 deg by suspension ropes from
the gantry.  The dipper handle rides on the SHIPPER SHAFT part-way up the boom: it rotates about the shaft
and is racked in / out through the saddle blocks (crowd).  Hoist ropes run from the house over the boom
POINT SHEAVES down to the dipper bail.
"""
from mvk.core import part, sock, xform
from mvk.parts.implements import _cheek

SHIPPER_FRAC = 0.42          # shipper shaft position along the boom
HANDLE_SEAT = 0.62           # handle centreline above the shipper shaft axis (rack on the pinion), x boom scale


def _boom_w(length, foot_w, tip_w, x):
    """Boom width at distance x from the foot (linear taper, parallel over the last 12 %)."""
    f = min(1.0, x / (0.88 * length))
    return foot_w + (tip_w - foot_w) * f


@part("Boom.RopeShovel", show=[{}])
def boom_rope_shovel(b, length=20.0, foot_w=5.0, tip_w=2.2):
    """Rope shovel boom: welded box boom, wide at the two foot pins and tapering to the boom point, with the
    shipper shaft + crowd pinions at 42 % of the length (the saddle blocks swing with the dipper handle
    and belong to the machine), the crowd machinery deck on top of the lower section, and twin boom-point
    sheaves.
    ORIGIN: centre of the foot pin line (pin axis Y; the two feet are at y = +-foot_w/2).  Extends +X to
    the point sheave axis at x = length; +Z is the upper (rope) side.  Pose with rot=(0, -45, 0).
    Extent (default 20 m): x -0.5..21.15, y +-3.13 (foot bosses; shipper shaft ends +-3.13), z -1.25..+1.88.
      Everything but foot_w / tip_w scales with length/20.
    Parameters: length (foot pin to point sheave axis), foot_w, tip_w.
    Sockets: tip (point sheave axis), shipper (shipper shaft axis on the centreline; the dipper handle
      pivots here), stay (suspension rope anchor on top near the point), sheave_top / sheave_front (rope
      tangent points on the point sheaves: back towards the house / down to the dipper)."""
    s = length / 20.0
    xs = SHIPPER_FRAC * length
    m = b.buf()

    def ring(x, w, zt, zb):
        return [(x, -w / 2, zb), (x, w / 2, zb), (x, w / 2, zt), (x, -w / 2, zt)]
    stations = [(0.0, 0.45 * s, -0.45 * s), (0.2 * length, 0.75 * s, -0.95 * s), (xs, 0.85 * s, -1.25 * s),
                (0.7 * length, 0.7 * s, -0.9 * s), (length - 0.6 * s, 0.55 * s, -0.6 * s)]
    m.loft([ring(x, _boom_w(length, foot_w, tip_w, x), zt, zb) for x, zt, zb in stations])
    # band of the second paint colour along both flanks
    def edge(x, sy):
        i = next(i for i in range(1, len(stations)) if x <= stations[i][0] + 1e-6)
        (x0, t0, b0), (x1, t1, b1) = stations[i - 1], stations[i]
        f = (x - x0) / (x1 - x0)
        zt, zb = t0 + f * (t1 - t0), b0 + f * (b1 - b0)
        y = sy * _boom_w(length, foot_w, tip_w, x) / 2
        z0, z1 = zb + 0.36 * (zt - zb), zb + 0.68 * (zt - zb)
        return [(x, y - 0.04, z0), (x, y + 0.04, z0), (x, y + 0.04, z1), (x, y - 0.04, z1)]
    for sy in (-1, 1):
        m.loft([edge(f * length, sy) for f in (0.1, 0.2, SHIPPER_FRAC, 0.7, 0.88, 0.94)], mat="trim")
    # lightening recess between the two legs of the lower boom (dark panel top and bottom)
    wl = _boom_w(length, foot_w, tip_w, 0.12 * length)
    m.box((0.2 * length, wl - 2.0 * s, 0.04), at=(0.13 * length, 0, 0.62 * s), rot=(0, -4.5, 0), mat="dark")
    # foot bosses
    for sy in (-1, 1):
        m.cyl(0.5 * s, 0.7 * s, axis='Y', at=(0, sy * (foot_w / 2), 0), segs=12)
        m.cyl(0.22 * s, 0.9 * s, axis='Y', at=(0, sy * (foot_w / 2), 0), segs=8, mat="metal")
    # shipper shaft with crowd pinions and saddle blocks outside the boom
    ws = _boom_w(length, foot_w, tip_w, xs)
    m.cyl(0.26 * s, ws + 2.6 * s, axis='Y', at=(xs, 0, 0), segs=10, mat="metal")
    for sy in (-1, 1):
        m.cyl(0.42 * s, 0.5 * s, axis='Y', at=(xs, sy * (ws / 2 + 0.75 * s), 0), segs=12, mat="dark")
    # crowd machinery (motor + gearcase) on the boom top below the shipper shaft
    wc = _boom_w(length, foot_w, tip_w, xs - 2.2 * s)
    m.box((2.6 * s, 0.7 * wc, 1.0 * s), at=(xs - 2.3 * s, 0, 0.8 * s), origin='b', rot=(0, -1.5, 0))
    m.cyl(0.45 * s, 1.4 * s, axis='Y', at=(xs - 4.2 * s, 0, 1.2 * s), segs=10, mat="metal")
    m.handrail([(xs - 5.2 * s, 0.35 * wc, 0.78 * s), (xs - 0.9 * s, 0.35 * wc, 0.85 * s)], h=1.0, t=0.07, post_every=1.5)
    # boom point: cheek plates and twin sheaves
    rs = 1.15 * s
    for sy in (-1, 1):
        m.extrude([(length - 2.2 * s, -0.6 * s), (length - 2.2 * s, 0.55 * s), (length + 0.2 * s, 0.5 * s),
                   (length + 0.55 * s, 0), (length + 0.2 * s, -0.5 * s)], 0.14 * s, plane='XZ', at=(0, sy * (tip_w / 2), 0))
        m.lathe([(0.25 * s, -0.13 * s), (rs, -0.13 * s), (rs - 0.1 * s, -0.05 * s), (rs - 0.1 * s, 0.05 * s), (rs, 0.13 * s),
                 (0.25 * s, 0.13 * s)], axis='Y', at=(length, sy * 0.5 * s, 0), segs=16, mat="dark")
    m.cyl(0.2 * s, tip_w + 0.3 * s, axis='Y', at=(length, 0, 0), segs=8, mat="metal")
    # suspension rope anchor lugs
    for sy in (-1, 1):
        m.box((0.7 * s, 0.14 * s, 0.6 * s), at=(length - 1.6 * s, sy * 0.8 * s, 0.75 * s))
    b.commit("boom", m)
    b.socket("tip", at=(length, 0, 0))
    b.socket("shipper", at=(xs, 0, 0))
    b.socket("stay", at=(length - 1.6 * s, 0, 0.95 * s))
    b.socket("sheave_top", at=(length - 0.7 * rs, 0, 0.7 * rs))
    b.socket("sheave_front", at=(length + 0.7 * rs, 0, -0.7 * rs))


def boom_rope_shovel_gauge(length=20.0, foot_w=5.0, tip_w=2.2):
    """Centre-to-centre distance of the twin dipper-handle beams that fit P.Boom.RopeShovel's saddle blocks."""
    s = length / 20.0
    return _boom_w(length, foot_w, tip_w, SHIPPER_FRAC * length) + 1.54 * s


@part("Bail.RopeShovel", show=[{}])
def bail_rope_shovel(b, width=4.6):
    """Bail of P.Dipper.RopeShovel: yoke that hangs the dipper on the hoist ropes, with the equalizer at its end.
    ORIGIN: its trunnions on the dipper sides (axis Y); extends +X to the equalizer.
    Extent (default): x -0.3..4.3, y +-2.85, z +-0.5.   Parameter: width of the dipper.   Sockets: rope (equalizer pin)."""
    k = width / 4.6
    bl, yb = 3.7 * k, width / 2 + 0.4 * k
    g = b.buf()
    for sy in (-1, 1):
        g.beam((0, sy * yb, 0), (bl - 0.5 * k, sy * (yb - 0.25 * k), 0), 0.26 * k, 0.4 * k, up=(0, 1, 0))
        g.cyl(0.3 * k, 0.3 * k, axis='Y', at=(0, sy * yb, 0), segs=10, mat="metal")
    g.box((0.6 * k, 2 * yb + 0.1 * k, 0.6 * k), at=(bl - 0.4 * k, 0, 0))
    g.cyl(0.5 * k, 1.2 * k, axis='Y', at=(bl + 0.1 * k, 0, 0), segs=12, mat="dark")
    b.commit("bail", g)
    b.socket("rope", at=(bl + 0.1 * k, 0, 0))


@part("Dipper.RopeShovel", show=[{}, dict(bail_angle=-35, door=40)])
def dipper_rope_shovel(b, width=4.6, depth=3.2, handle=11.0, gauge=5.2, bail_angle=0.0, door=0.0):
    """Rope shovel dipper (~40 m3) on its twin dipper handle: two rack beams joined by a yoke at the dipper,
    the dipper body (open at the lip end, bottom-dump door at the other end), tooth row, pitch braces, and
    the bail + equalizer that the hoist ropes pull on.
    ORIGIN: centre of the handle / dipper joint (yoke), handle centreline.  The HANDLE runs towards -X
    (x -handle..0); the dipper body is on +X (x 0..depth); the LIP with the teeth points +Z and the door
    closes the -Z end.  (Handle horizontal = dipper mouth up = dump position; handle hanging down = teeth
    forward = digging.)  In a machine, parent it to a pivot at the boom's shipper shaft and slide it along
    its own X for the crowd.
    Extent (default): x -11.2..3.66, y +-2.95, z -2.58 (door latch)..3.35 (tooth tips; bail to 4.9).
    RIG: doors = 0 closed .. -80 dumped.
    Parameters: width (inside width of the dipper), depth (front-to-back), handle (length of the handle
      beams), gauge (centre distance of the two handle beams = boom_rope_shovel_gauge()), bail_angle (bail
      swing in degrees about its trunnions, positive leans towards -X / the boom point side; None = without
      the bail, for a machine that adds P.Bail.RopeShovel itself to let it follow the ropes), door (door
      opening angle, 0 closed .. 80 dumped).
    Sockets: bail (equalizer rope pin on top of the bail), bail_pivot (bail trunnion axis), tip (tooth
      tips, centre), heel (door-end lower front corner: the lowest point when digging), handle_end
      (-handle, 0, 0)."""
    k = width / 4.6
    hb, wb = 0.75 * k, 0.5 * k                    # handle beam depth / width
    hy = gauge / 2
    m = b.buf()
    for sy in (-1, 1):
        m.box((handle + 0.3, wb, hb), at=(-handle / 2 + 0.15, sy * hy, 0))
        m.box((handle - 1.2, wb * 0.7, 0.12 * k), at=(-handle / 2 - 0.3, sy * hy, -hb / 2 - 0.05 * k), mat="dark")   # rack
        m.box((0.3 * k, wb + 0.2 * k, hb + 0.3 * k), at=(-handle - 0.05, sy * hy, 0), mat="dark")                # end stop
    # yoke / torsion tube tying the handle beams to the dipper back
    yw = max(gauge + wb, width + 0.3)
    m.box((0.7 * k, yw, 1.0 * k), at=(-0.1 * k, 0, 0))
    m.cyl(0.3 * k, gauge - wb, axis='Y', at=(-handle * 0.45, 0, 0), segs=8)
    # dipper body: back wall (x=0), front wall with the lip (x=depth), two side walls
    zl, zb_, zd = 2.6 * k, 1.5 * k, -2.0 * k       # lip height, back-wall top, door plane
    tw = 0.22 * k
    side = [(0, zd), (depth, zd + 0.15 * k), (depth + 0.25 * k, zl), (depth * 0.55, zl - 0.5 * k), (0, zb_)]
    for sy in (-1, 1):
        _cheek(m, side, tw, sy * (width / 2 + tw / 2), lead=(1,), z=0.9 * k, up=True)                      # bare inside and round the lip
    m.box((tw, width, zb_ - zd), at=(tw / 2, 0, (zb_ + zd) / 2), mat=["body"] * 3 + ["worn"] + ["body"] * 2)
    m.raw([(depth - tw, -width / 2, zd + 0.15 * k), (depth, -width / 2, zd + 0.15 * k), (depth + 0.25 * k, -width / 2, zl),
           (depth + 0.25 * k - tw, -width / 2, zl), (depth - tw, width / 2, zd + 0.15 * k), (depth, width / 2, zd + 0.15 * k),
           (depth + 0.25 * k, width / 2, zl), (depth + 0.25 * k - tw, width / 2, zl)],
          [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], mat="worn")
    # lip band and teeth
    m.box((0.5 * k, width + 2 * tw + 0.1 * k, 0.35 * k), at=(depth + 0.2 * k, 0, zl - 0.1 * k), rot=(0, -5, 0), mat="worn")
    n = max(5, int(round(width / 0.62)))
    for i in range(n):
        y = -width / 2 + (i + 0.5) * width / n
        m.raw([(depth + 0.0 * k, y - 0.13 * k, zl), (depth + 0.42 * k, y - 0.13 * k, zl), (depth + 0.42 * k, y + 0.13 * k, zl),
               (depth + 0.0 * k, y + 0.13 * k, zl), (depth + 0.36 * k, y - 0.05 * k, zl + 0.75 * k), (depth + 0.36 * k, y + 0.05 * k, zl + 0.75 * k)],
              [(0, 1, 2, 3), (0, 4, 1), (1, 4, 5, 2), (2, 5, 3), (3, 5, 4, 0)], mat="worn")
    # pitch braces: handle beams down to the dipper back near the door
    for sy in (-1, 1):
        y = sy * min(hy, width / 2 - 0.3 * k)
        m.beam((-2.6 * k, y, -hb / 2), (0.1 * k, y, zd + 0.5 * k), 0.3 * k, 0.3 * k, up=(0, 1, 0))
    b.commit("dipper", m)

    # door (hinged at the back wall's lower edge, swings down / back)
    d = b.buf()
    d.box((depth + 0.1 * k, width + 2 * tw, 0.2 * k), at=((depth + 0.1 * k) / 2, 0, -0.1 * k), mat=["dark", "worn"] + ["dark"] * 4)
    for sy in (-1, 1):
        d.box((depth * 0.9, 0.25 * k, 0.3 * k), at=(depth * 0.45, sy * width * 0.3, -0.3 * k))
    d.box((0.5 * k, 0.5 * k, 0.45 * k), at=(depth, 0, -0.35 * k), mat="metal")          # latch
    b.commit("door", d, parent=b.joint("doors", "pitch", at=(0, 0, zd), rot=(0, max(0.0, min(80.0, door)), 0),
                                       min=-80, max=0, rate=70))

    bx, bz = depth * 0.5, 0.6 * k
    if bail_angle is not None:
        bc = bail_rope_shovel(width=width)
        rot = (0, -90 - bail_angle, 0)
        b.add(bc, at=(bx, 0, bz), rot=rot, name="bail")
        b.socket("bail", at=xform((bx, 0, bz), rot) @ sock(bc, "rope"))
    b.socket("bail_pivot", at=(bx, 0, bz))
    b.socket("tip", at=(depth + 0.36 * k, 0, zl + 0.75 * k))
    b.socket("heel", at=(depth, 0, zd))
    b.socket("handle_end", at=(-handle, 0, 0))
