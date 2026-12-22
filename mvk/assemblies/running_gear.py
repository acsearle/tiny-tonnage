"""Running-gear assemblies: rail bogies, crane travel bogies, crawler undercarriages."""
from mvk.core import assembly, STD, sock
from mvk.parts.rail import wheelset_rail, bogie_frame_rail, wheel_cranerail, LOCO_WHEEL_D, CRANE_BOX_TOP
from mvk.parts.crawler import track_crawler, crawler_layout


# ----------------------------------------------------------------------------------------------
@assembly("Bogie.Rail", show=[{}, dict(loco=True, wheelbase=2.7), dict(axles=3, loco=True, wheelbase=2.0)])
def bogie_rail(b, axles=2, wheelbase=STD["BOGIE_WHEELBASE"], loco=False, wheel_d=None):
    """Complete rail bogie: P.Bogie.Frame.Rail + P.Wheelset.Rail on every axle.
    Default = freight three-piece truck (wagons, 0.92 m wheels); loco=True = powered loco bogie with deep rigid
    frame, traction motors and 1.07 m wheels; axles=3 with loco=False = unpowered rigid 3-axle bogie (0.92 m).
    ORIGIN: bogie centre at TOP OF RAIL (z=0), running along X.
    Extent: x +-(wheelbase*(axles-1)/2 + 0.49 freight wheels | 0.64 loco/rigid frame), y +-1.09 (loco/rigid
    +-1.22), z -0.03..0.95 freight (wheel tops), ..wheel_d + 0.18 loco/rigid (1.25 loco).  Wheel flanges dip
    0.03 below top of rail.
    Parameters: axles 2|3; wheelbase = spacing between ADJACENT axles (loco >= 1.7); loco; wheel_d (None: 1.07
    loco, else 0.92; freight style is 0.92 only).
    Sockets: pivot (centre bearing: z = 0.74 freight; wheel_d + 0.14 loco/rigid = 1.21 loco, 1.06 rigid on 0.92
    wheels), side_bearing_l, side_bearing_r."""
    if wheel_d is None:
        wheel_d = LOCO_WHEEL_D if loco else STD["RAIL_WHEEL_D"]
    fr = bogie_frame_rail(axles=axles, wheelbase=wheelbase, loco=loco, wheel_d=wheel_d)
    f = b.add(fr, name="frame")
    for i in range(axles):
        b.attach(wheelset_rail(diameter=wheel_d), to=f, socket=f"axle_{i}", name=f"wheelset_{i}")
    for s in ("pivot", "side_bearing_l", "side_bearing_r"):
        b.socket(s, at=sock(fr, s))


# ----------------------------------------------------------------------------------------------
_CR = STD["CRANE_WHEEL_D"] / 2
_WHEEL_PITCH = 1.05               # wheel spacing inside a 2-wheel truck
_BOX_TOP = _CR + CRANE_BOX_TOP    # top of the wheel boxes above rail (0.715)
_PIVOT_Z = {2: 1.2, 4: 1.6, 6: 2.1, 8: 2.1}
_C1, _C2 = 1.15, 2.35             # half-spacing of trucks in a 4-wheel group / of groups in an 8-wheel bogie


def _lug(m, x, zb, zp, th=0.12, pin=0.46):
    """Pin lug standing on a beam top (zb) with a cross pin at height zp."""
    m.extrude([(x - 0.26, zb - 0.01), (x + 0.26, zb - 0.01), (x + 0.13, zp + 0.11), (x - 0.13, zp + 0.11)], th,
              plane='XZ')
    m.cyl(0.075, pin, axis='Y', at=(x, 0, zp), mat="metal", segs=6)


def _truck_beam(m, x):
    """Two-wheel truck girder sitting on two wheel boxes centred at x; pin at z = 1.2."""
    z0 = _BOX_TOP
    pr = [(x - 0.97, z0), (x + 0.97, z0), (x + 0.97, z0 + 0.16), (x + 0.36, z0 + 0.33), (x - 0.36, z0 + 0.33),
          (x - 0.97, z0 + 0.16)]
    m.extrude(pr, 0.36, plane='XZ')
    _lug(m, x, z0 + 0.33, _PIVOT_Z[2], pin=0.70)


def _equalizer(m, xa, za, xb, zb, xp, zt, yp):
    """Balance beam: twin cheek plates at y = +-yp carried on the pins (xa, za) and (xb, zb), central box web,
    lug + pin on top at (xp, zt).  xp need not be midway (unequal arms for a 4 + 2 wheel bogie)."""
    ztop = zt - 0.12
    pr = [(xa - 0.28, za - 0.14), (xa + 0.10, za - 0.14), (xb - 0.10, zb - 0.14), (xb + 0.28, zb - 0.14),
          (xb + 0.28, zb + 0.15), (xp + 0.34, ztop), (xp - 0.34, ztop), (xa - 0.28, za + 0.15)]
    for sy in (-1, 1):
        m.extrude(pr, 0.07, plane='XZ', at=(0, sy * yp, 0))

    def top(x):                                   # upper edge of the cheek plates
        if x < xp - 0.34:
            k = (x - (xa - 0.28)) / ((xp - 0.34) - (xa - 0.28))
            return za + 0.15 + k * (ztop - za - 0.15)
        if x > xp + 0.34:
            k = ((xb + 0.28) - x) / ((xb + 0.28) - (xp + 0.34))
            return zb + 0.15 + k * (ztop - zb - 0.15)
        return ztop
    x0, x1 = xa + 0.42, xb - 0.42
    zw = max(za, zb) + 0.14                       # web clears the lugs of the beams below
    while top(x1) < zw + 0.10 and x1 > xp + 0.34:  # keep the web inside the cheek outline (unequal arms)
        x1 -= 0.05
    while top(x0) < zw + 0.10 and x0 < xp - 0.34:
        x0 += 0.05
    web = [(x0, zw), (x1, zw), (x1, max(top(x1) - 0.01, zw + 0.03))]
    if x1 > xp + 0.34:
        web.append((xp + 0.34, ztop - 0.01))
    if x0 < xp - 0.34:
        web.append((xp - 0.34, ztop - 0.01))
    web.append((x0, max(top(x0) - 0.01, zw + 0.03)))
    m.extrude(web, 2 * yp, plane='XZ')
    _lug(m, xp, ztop, zt, pin=0.70)


@assembly("Bogie.CraneRail", show=[dict(wheels=2), dict(wheels=4), dict(wheels=8)])
def bogie_cranerail(b, wheels=4, motors=True, mirror=False):
    """Balancer-beam crane travel bogie (one corner of a stacker-reclaimer, ship-to-shore or gantry crane):
    `wheels` double-flanged P.Wheel.CraneRail in line along X on ONE rail, paired into 2-wheel trucks, trucks
    paired by equalizer beams, groups paired by a main balance beam; rail buffers on both ends.
    wheels=6 is a 4 + 2 arrangement (three trucks at x = -2.3, 0, +2.3; the main beam has unequal arms so the
    pivot sits over the middle truck and every wheel carries the same load).
    ORIGIN: on the RAIL TOP directly under the pivot pin, running along X (on P.Track.CraneRail put it at
    z = 0.02).
    Extent (wheels 2 / 4 / 6 / 8): x +-1.12 / +-2.27 / +-3.42 / +-4.62; y +-0.35 (to 0.95 on the motor side);
    top z 1.31 / 1.71 / 2.21 / 2.21.
    Parameters: wheels 2|4|6|8; motors (travel drive on one wheel of every truck, sticking out to +Y);
    mirror (put the drives on -Y instead, for the opposite rail - real geometry, no negative scale).
    Sockets: pivot - centre of the top pin (axis along Y) where the crane leg / sill beam hangs:
    z = 1.2 (2 wheels), 1.6 (4 wheels), 2.1 (6 and 8 wheels).
    Triangles: about 0.6k / 1.2k / 1.8k / 2.4k."""
    if wheels not in _PIVOT_Z:
        raise ValueError("A.Bogie.CraneRail: wheels must be 2, 4, 6 or 8")
    c1, c2 = _C1, _C2
    trucks = {2: [0.0], 4: [-c1, c1], 6: [-2 * c1, 0.0, 2 * c1],
              8: [-c2 - c1, -c2 + c1, c2 - c1, c2 + c1]}[wheels]
    side = -1 if mirror else 1
    for i, xt in enumerate(trucks):
        outer = -1 if xt < -1e-6 else 1
        for j, dx in enumerate((-_WHEEL_PITCH / 2, _WHEEL_PITCH / 2)):
            driven = motors and (dx * outer > 0)
            b.add(wheel_cranerail(motor=driven, side=side if driven else 1), at=(xt + dx, 0, _CR),
                  name=f"wheel_{i * 2 + j}")
    m = b.buf()
    for xt in trucks:
        _truck_beam(m, xt)
    z2, z4 = _PIVOT_Z[2], _PIVOT_Z[4]
    if wheels == 4:
        _equalizer(m, -c1, z2, c1, z2, 0.0, z4, 0.14)
    elif wheels == 6:
        _equalizer(m, -2 * c1, z2, 0.0, z2, -c1, z4, 0.14)
        _equalizer(m, -c1, z4, 2 * c1, z2, 0.0, _PIVOT_Z[6], 0.25)
    elif wheels == 8:
        for xg in (-c2, c2):
            _equalizer(m, xg - c1, z2, xg + c1, z2, xg, z4, 0.14)
        _equalizer(m, -c2, z4, c2, z4, 0.0, _PIVOT_Z[8], 0.25)
    for sx in (-1, 1):                                      # rail buffers + rail sweeps on the end trucks
        xe = abs(trucks[0 if sx < 0 else -1]) + 0.97
        m.cyl(0.11, 0.16, axis='X', at=(sx * (xe + 0.07), 0, _BOX_TOP + 0.08), mat="dark", segs=6)
        m.box((0.05, 0.22, 0.30), at=(sx * (xe - 0.03), 0, 0.06), origin='b', mat="accent")
    b.commit("beams", m)
    b.socket("pivot", at=(0, 0, _PIVOT_Z[wheels]))


# ----------------------------------------------------------------------------------------------
def _octagon(rx, ry, ch):
    return [(rx - ch, -ry), (rx, -ry + ch), (rx, ry - ch), (rx - ch, ry), (-rx + ch, ry), (-rx, ry - ch),
            (-rx, -ry + ch), (-rx + ch, -ry)]


@assembly("Undercarriage.Crawler", show=[{}, dict(length=9.5, height=2.2, width=1.6, gauge=6.4, slew_d=4.2)])
def undercarriage_crawler(b, length=4.5, height=0.95, width=0.6, gauge=2.4, slew_d=1.4, sprocket='rear', heavy=None):
    """Slewing-machine crawler undercarriage: two P.Track.Crawler units, a centre carbody with four diagonal
    (X-pattern) legs out to the track frames, and a slew ring on top.  Serves excavators, material handlers,
    crawler cranes (defaults: ~30 t excavator, 3.0 m wide) and mining shovels (9.5 x 2.2 x 1.6, gauge 6.4,
    slew_d 4.2).
    ORIGIN: on the GROUND at the centre (slew axis), tracks running along X, sprockets at the rear.
    Extent: x +-length/2; y +-(gauge/2 + width/2); z 0..slew top.
    Carbody: octagonal box from z = 0.48*height (= ground clearance under the carbody) to the deck at zt;
    legs from 0.36*height to at most 0.69*height.  zt = 1.02*height, except when the slew ring overhangs the
    tracks (slew_d/2 > gauge/2 - width/2), where zt = max(1.02*height, height + 0.06) to keep the ring clear of
    the shoes.
    Parameters: length, height, width, heavy = P.Track.Crawler size / style; gauge = track centre-to-centre;
    slew_d = slew ring outside diameter; sprocket 'rear'|'front'.
    Sockets: slew (centre top of the slew ring, z = zt + max(0.10, 0.07*slew_d): 1.07 for the default, 2.54 for
    the mining-shovel example), track_l, track_r (track unit origins), blade = carbody_front (front face of the
    carbody on the centreline, for a levelling blade / outrigger), carbody_rear (rear face, rotated 180 deg so
    its +X points rearwards)."""
    H = height
    lay = crawler_layout(length, height, width, sprocket, heavy=heavy)
    tr = track_crawler(length=length, height=height, width=width, sprocket=sprocket, heavy=heavy)
    b.add(tr, at=(0, gauge / 2, 0), name="track_l")
    b.add(tr, at=(0, -gauge / 2, 0), name="track_r")
    inner = gauge / 2 - width / 2                         # clear half-width between the shoes
    ry = min(slew_d * 0.55, inner - 0.04)
    rx = slew_d * 0.55
    zb, zt = 0.48 * H, 1.02 * H
    if slew_d / 2 > inner:
        zt = max(zt, H + 0.06)
    zl0, zl1 = max(lay["frame_z0"], 0.36 * H), min(lay["frame_z1"], 0.69 * H)
    ring_h = max(0.10, 0.07 * slew_d)
    m = b.buf()
    m.extrude(_octagon(rx, ry, min(rx, ry) * 0.42), zt - zb, plane='XY', at=(0, 0, zb), center=False)
    # X legs out to the track frames
    yf = gauge / 2 - lay["frame_w"] * 0.25
    xl = max(rx * 0.6, min(0.24 * length, rx * 1.6))
    wl = max(0.22, 0.42 * rx)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.beam((sx * rx * 0.45, sy * ry * 0.5, (zl0 + zl1) / 2), (sx * xl, sy * yf, (zl0 + zl1) / 2), wl,
                   zl1 - zl0, up=(0, 0, 1))
    # slew ring: toothed outer race + bearing top
    m.cyl(slew_d / 2, ring_h * 0.7, axis='Z', at=(0, 0, zt + ring_h * 0.35), mat="dark", segs=20)
    m.cyl(slew_d / 2 * 0.90, ring_h * 0.3, axis='Z', at=(0, 0, zt + ring_h * 0.85), mat="metal", segs=20)
    b.commit("carbody", m)
    b.socket("slew", at=(0, 0, zt + ring_h))
    b.socket("track_l", at=(0, gauge / 2, 0))
    b.socket("track_r", at=(0, -gauge / 2, 0))
    b.socket("blade", at=(rx, 0, (zb + zt) / 2))
    b.socket("carbody_front", at=(rx, 0, (zb + zt) / 2))
    b.socket("carbody_rear", at=(-rx, 0, (zb + zt) / 2), rot=(0, 0, 180))


@assembly("Undercarriage.Dozer", show=[{}, dict(length=3.3, height=1.0, width=0.56, gauge=1.9, sprocket='rear')])
def undercarriage_dozer(b, length=4.4, height=1.45, width=0.61, gauge=2.25, sprocket='high'):
    """Track-type tractor undercarriage (no slew ring): two P.Track.Crawler units (with grousers) whose track
    frames swing on a rear pivot shaft and are tied at the front by a centre-pinned equalizer bar; final-drive
    axle housing between the sprockets; push-arm trunnions on the outside of both track frames.
    Defaults ~ Cat D9 (elevated sprocket); the second show config is a small low-drive dozer / track loader.
    ORIGIN: on the GROUND at the centre, tracks along X, front = +X.
    Extent: x +-length/2; y +-(gauge/2 + width/2 + 0.12 trunnions); z 0..height.
    Parameters: length, height, width (P.Track.Crawler size), gauge (track centres), sprocket 'high'|'rear'.
    Sockets:
      body - chassis seat datum ON THE ASSEMBLY ORIGIN AXIS: (0, 0, zb) with zb = 0.50*height (0.73 for the
        default, 0.50 for the low-drive example) = underside of the tractor main frame / belly guard.  The
        main frame (<= gauge - width - 0.1 wide) sits between the tracks from here up; the final-drive case
        rises to about sprocket_axis z + 0.30*height at the rear.
      equalizer - top of the equalizer-bar saddle (front, centreline, same z as body);
      pivot_shaft - centre of the rear pivot shaft on the centreline;
      sprocket_axis - centre of the final-drive axis on the centreline;
      push_arm_l / push_arm_r - blade push-arm trunnion pins;  track_l / track_r - track unit origins."""
    lay = crawler_layout(length, height, width, sprocket, grouser=True)
    tr = track_crawler(length=length, height=height, width=width, sprocket=sprocket, grouser=True)
    b.add(tr, at=(0, gauge / 2, 0), name="track_l")
    b.add(tr, at=(0, -gauge / 2, 0), name="track_r")
    xs, zs, rs = lay["sprocket"]
    z0, z1 = lay["frame_z0"], lay["frame_z1"]
    zm = (z0 + z1) / 2
    yin = gauge / 2 - lay["frame_w"] / 2 + 0.02
    hi = sprocket == 'high'
    zbody = 0.50 * height
    m = b.buf()
    # final drive / rear axle housing between the sprockets
    m.cyl(min(rs * 0.55, 0.2 * height), 2 * (gauge / 2 - 0.36 * width), axis='Y', at=(xs, 0, zs), segs=10)
    m.cyl(min(rs * 0.95, 0.30 * height), min(0.9, gauge * 0.36), axis='Y', at=(xs, 0, zs), segs=12)       # bevel gear / steering case
    # pivot shaft (rear) - under the sprocket on a high-drive, just ahead of it on a low-drive
    xp = xs if hi else xs + rs * 1.5
    m.cyl(0.11 * height / 1.45 + 0.03, 2 * yin, axis='Y', at=(xp, 0, zm), mat="metal", segs=8)
    # equalizer bar (front) with centre saddle
    xe = lay["frame_x1"] - 0.30 * (lay["frame_x1"] - lay["frame_x0"])
    hb = 0.12 * height
    zs1 = min(z1 + hb * 0.5, zbody - 0.04)                   # bar crown
    m.extrude([(-yin, z1 - hb * 0.9), (yin, z1 - hb * 0.9), (yin, z1 - 0.02), (0.25, zs1),
               (-0.25, zs1), (-yin, z1 - 0.02)], 0.20 * height, plane='YZ', at=(xe, 0, 0))
    m.box((0.30 * height, 0.50, zbody - zs1 + 0.02), at=(xe, 0, zs1 - 0.02), origin='b', mat="dark")
    # push-arm trunnions
    xt = (lay["frame_x0"] + lay["frame_x1"]) / 2 - 0.05 * length
    yo = gauge / 2 + width / 2
    for sy in (-1, 1):
        m.box((0.34, width / 2 - lay["frame_w"] / 2 + 0.06, 0.24), at=(xt, sy * (gauge / 2 + (lay["frame_w"] + width) / 4), zm))
        m.cyl(0.10, 0.14, axis='Y', at=(xt, sy * (yo + 0.05), zm), mat="metal", segs=8)
    b.commit("links", m)
    b.socket("body", at=(0, 0, zbody))
    b.socket("equalizer", at=(xe, 0, zbody))
    b.socket("pivot_shaft", at=(xp, 0, zm))
    b.socket("sprocket_axis", at=(xs, 0, zs))
    b.socket("push_arm_l", at=(xt, yo + 0.12, zm))
    b.socket("push_arm_r", at=(xt, -yo - 0.12, zm))
    b.socket("track_l", at=(0, gauge / 2, 0))
    b.socket("track_r", at=(0, -gauge / 2, 0))
