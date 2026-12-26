"""Parts for the municipal, building-site and small-craft extras (mvk.vehicles.extra): crew cab, car and bus bodies,
refuse body, aerial-ladder sections, smooth drums, small-boat hulls."""
from math import sin, cos, radians, asin, degrees, pi
from mvk.core import part, STD
from mvk.parts.cabs import _Shell, _pane, _arc, _side_extrude, _srect, _mirrors
from mvk.parts.marine import _strip

FT = STD["FRAME_TOP"]
ROAD_R = STD["ROAD_TIRE_D"] / 2


# ------------------------------------------------------------------------------------------------
# helpers (also used by mvk.vehicles.extra)
# ------------------------------------------------------------------------------------------------
def lower_body(m, top, z0, hw, arches=(), c=0.0, fx=None, rx=None, mat="body", well=0.42):
    """Full-width lower body: side silhouette `top` (points from the front sill over the top to the rear sill, both at
    z0) with wheel arches (xa, za, r) cut out of the sill; dark wells close the tunnels between the wheels."""
    prof = list(top)
    for xa, za, r in sorted(arches):
        a = degrees(asin(max(-1, min(1, (z0 - za) / r))))
        prof += _arc(xa, za, r, 180 - a, a, 10)
        m.box((2 * r + 0.02, 2 * (hw - well), za + r + 0.01 - z0), at=(xa, 0, z0), origin='b', mat="dark")
    _side_extrude(m, prof, hw, c=c, front_x=fx, rear_x=rx, mat=mat)


def arch_trim(m, xa, za, r, hw, a0=0.0, w=0.06, t=0.05, mat="dark"):
    band = _arc(xa, za, r + w, a0, 180 - a0, 9) + _arc(xa, za, r, 180 - a0, a0, 9)
    for s in (1, -1):
        m.extrude(band, t, plane='XZ', at=(0, s * hw, 0), mat=mat)


def side_rect(m, x0, x1, z0, z1, hw, mat="dark", t=0.015, sides=(1, -1)):
    for s in sides:
        _srect(m, x0, x1, z0, z1, s * hw, mat=mat, t=t)


def end_rect(m, x, y0, y1, z0, z1, mat="dark", t=0.02, both=True):
    """Raised rectangle on a front (t > 0) or rear (t < 0) face; both = mirrored too."""
    for s in ((1, -1) if both else (1,)):
        m.box((abs(t) * 2, abs(y1 - y0), z1 - z0), at=(x, s * (y0 + y1) / 2, (z0 + z1) / 2), mat=mat)


def shutter(m, x0, x1, z0, z1, hw, sides=(1, -1), mat="metal"):
    """Roller-shutter locker door."""
    side_rect(m, x0, x1, z0, z1, hw, mat=mat, t=0.025, sides=sides)
    n = max(2, int(round((z1 - z0) / 0.3)))
    for i in range(1, n):
        z = z0 + (z1 - z0) * i / n
        side_rect(m, x0 + 0.03, x1 - 0.03, z - 0.012, z + 0.012, hw, t=0.032, sides=sides)
    side_rect(m, (x0 + x1) / 2 - 0.2, (x0 + x1) / 2 + 0.2, z0 + 0.03, z0 + 0.09, hw, t=0.05, sides=sides)


def beacon_bar(m, x, z, w=1.6, mat="beacon"):
    m.box((0.26, w, 0.05), at=(x, 0, z), origin='b', mat="dark")
    for s in (1, -1):
        m.box((0.24, w * 0.36, 0.13), at=(x, s * w * 0.31, z + 0.05), origin='b', mat=mat, taper=(0.8, 0.95))
    m.box((0.2, w * 0.2, 0.1), at=(x, 0, z + 0.05), origin='b', mat="white")


def tail_lamps(m, x, y0, y1, z0, z1):
    end_rect(m, x, y0, y1, z0, (z0 + z1) / 2, mat="red", t=-0.03)
    end_rect(m, x, y0, y1, (z0 + z1) / 2, z1, mat="accent", t=-0.03)


# ------------------------------------------------------------------------------------------------
@part("Cab.Crew", show=[{}])
def cab_crew(b, back=-1.95, stripe="white"):
    """Four-door crew cab of a fire engine: flat front, big windscreen, low roof with a beacon bar.
    ORIGIN as P.Cab.Truck.*: z=0 at the top of the chassis rails, x=0 at the front axle.
    Extent: x +1.52 .. back, width 2.5 (mirrors 2.8), z -0.6 .. +1.85 roof (+2.03 beacons).
    Sockets: back, roof."""
    m = b.buf()
    xf, xb, hw, zb = 1.45, back, 1.24, -0.58
    belt, gt, roof = 0.72, 1.55, 1.85
    lower_body(m, [(xf - 0.04, zb), (xf, zb + 0.1), (xf, belt), (xb, belt), (xb, zb)], zb, hw,
               [(0, ROAD_R - FT, ROAD_R + 0.12)], c=0.14, fx=xf - 0.05)
    sh = _Shell([(belt, xb, xf, hw, 0.14, 0.03), (gt, xb, xf - 0.14, hw - 0.05, 0.14, 0.03),
                 (roof - 0.08, xb, xf - 0.24, hw - 0.1, 0.14, 0.05), (roof, xb + 0.1, xf - 0.5, hw - 0.35, 0.14, 0.1)]).build(m)
    sh.front(m, belt + 0.02, gt - 0.02, margin=0.02)
    sh.corner(m, belt + 0.02, gt - 0.02, inset=0.1)
    sh.side(m, 0.42, ('f', 0.08), belt + 0.05, gt - 0.05)
    sh.side(m, -0.62, 0.28, belt + 0.05, gt - 0.05)
    sh.side(m, xb + 0.12, -0.76, belt + 0.05, gt - 0.05)
    for x in (1.3, 0.35, -0.69, xb + 0.06):                                          # door seams
        side_rect(m, x - 0.015, x + 0.015, (0.16 if x > -0.65 else -0.35), belt, hw)
    for x in (0.45, -0.95):
        side_rect(m, x, x + 0.2, belt - 0.12, belt - 0.07, hw, mat="metal", t=0.03)
    for s in (1, -1):                                                                # rails beside the doors
        for x in (0.31, xb + 0.02):
            m.tube((x, s * (hw + 0.06), 0.1), (x, s * (hw + 0.02), gt - 0.1), 0.02, mat="metal", segs=4)
    side_rect(m, xb, xf - 0.14, 0.24, 0.42, hw, mat=stripe, t=0.018)
    side_rect(m, xb, xf - 0.14, 0.17, 0.24, hw, mat="accent", t=0.018)
    side_rect(m, -1.85, -0.75, -0.55, -0.40, hw, t=0.03)                             # step under the rear door
    # face: bumper, grille, lamps
    end_rect(m, xf, 0, hw - 0.14, zb + 0.02, -0.18, mat=stripe, t=0.07)
    end_rect(m, xf, 0, 0.62, -0.08, 0.36, mat="dark", t=0.03)
    end_rect(m, xf + 0.02, 0, 0.62, 0.12, 0.16, mat="metal", t=0.03)
    end_rect(m, xf, 0.72, 1.08, -0.08, 0.16, mat="lens", t=0.04)
    end_rect(m, xf, 0.72, 1.08, 0.18, 0.26, mat="accent", t=0.04)
    end_rect(m, xf + 0.05, 0.3, 0.55, -0.46, -0.32, mat="beacon", t=0.05)
    for s in (1, -1):
        _pane(m, [(xf, s * (hw - 0.14), zb + 0.02), (xf - 0.14, s * hw, zb + 0.02), (xf - 0.14, s * hw, -0.18),
                  (xf, s * (hw - 0.14), -0.18)], (1, s, 0), t=0.07, mat=stripe)
    m.box((2.75, 1.72, 0.03), at=(-0.46, 0, roof), origin='b', mat="white")
    beacon_bar(m, 0.55, roof + 0.02, w=1.7)
    _mirrors(m, xf - 0.3, hw, 1.2, reach=0.12, h=0.45)
    b.commit("cab", m)
    for s, n in ((1, "l"), (-1, "r")):
        b.light("head_" + n, "head", at=(xf + 0.1, s * 0.9, 0.04), pitch=-5)
    b.socket("back", at=(xb, 0, 0))
    b.socket("roof", at=(0.2, 0, roof))


# ------------------------------------------------------------------------------------------------
CAR_R, CAR_W, CAR_TRACK = 0.32, 0.20, 1.54


def car_axles(style):
    return (1.28, -1.30) if style == 'hatch' else (1.38, -1.42)


@part("Car.Body", show=[{}, dict(style='estate'), dict(wheels=True, mat='red')])
def car_body(b, style='hatch', mat='body', wheels=False, lights=True):
    """Passenger car body: 'hatch' (4.05 m, five-door) or 'estate' (4.65 m, long roof with rails).
    ORIGIN: on the ground, middle of the length; front +X.  Width 1.80, height 1.47.
    mat = paint material (cars as cargo in several colours); wheels=True adds simple fixed wheels (cars as cargo;
    a driving car gets P.Axle.Light at car_axles(style))."""
    m = b.buf()
    est = style == 'estate'
    hl, hw = (2.32 if est else 2.02), 0.89
    xa, xr = car_axles(style)
    z0, belt = 0.24, 0.93
    xc = hl - 1.12                                      # foot of the windscreen
    R = CAR_R + 0.055
    xt = -hl + (0.10 if est else 0.16)                  # tail at the belt line
    lower_body(m, [(hl - 0.10, z0), (hl - 0.01, 0.34), (hl, 0.56), (hl - 0.10, 0.69), (hl - 0.30, 0.76), (xc, belt - 0.02),
                   (xt, belt), (-hl + 0.02, 0.80), (-hl, 0.52), (-hl + 0.06, z0 + 0.06), (-hl + 0.12, z0)], z0, hw,
               [(xa, CAR_R, R), (xr, CAR_R, R)], c=0.13, fx=hl - 0.32, rx=-hl + 0.17, mat=mat, well=0.27)
    roof_f, roof_r = xc - 0.82, (-hl + 0.32 if est else -hl + 0.52)
    sh = _Shell([(belt - 0.03, xt, xc, 0.84, 0.10, 0.10), (1.37, roof_r - 0.05, roof_f + 0.08, 0.68, 0.10, 0.08),
                 (1.45, roof_r + 0.08, roof_f - 0.15, 0.58, 0.10, 0.08)]).build(m, mat=mat)
    zg0, zg1 = belt + 0.04, 1.335
    sh.front(m, zg0 - 0.02, zg1, margin=0.0)
    sh.rear(m, zg0 + 0.06, zg1, margin=0.02)
    xp = xc - 1.36                                      # B pillar
    sh.side(m, xp + 0.03, ('f', 0.05), zg0, zg1)
    if est:
        sh.side(m, xp - 0.92, xp - 0.03, zg0, zg1)
        sh.side(m, ('r', 0.08), xp - 0.99, zg0, zg1)
    else:
        sh.side(m, ('r', 0.12), xp - 0.03, zg0, zg1)
    for x in (xp, xc - 0.28, xp - (0.95 if est else 0.86)):                           # door seams
        side_rect(m, x - 0.012, x + 0.012, (0.76 if x < xp else z0 + 0.12), belt - 0.03, hw, t=0.008)
    for x in (xp + 0.1, xp - 0.72):
        side_rect(m, x, x + 0.16, belt - 0.16, belt - 0.12, hw, t=0.02)
    side_rect(m, xr + R + 0.06, xa - R - 0.06, z0, z0 + 0.09, hw, t=0.02)              # sills
    for x in (xa, xr):
        arch_trim(m, x, CAR_R, R, hw - 0.015, w=0.035, t=0.05)
    # nose and tail: grille, lamps, number plates, bumpers' dark undersides
    end_rect(m, hl - 0.01, 0, 0.42, 0.50, 0.62, t=0.02)
    end_rect(m, hl - 0.04, 0, 0.55, 0.28, 0.40, t=0.03)
    end_rect(m, hl + 0.005, 0, 0.26, 0.42, 0.49, mat="white", t=0.012)
    end_rect(m, -hl, 0, 0.26, 0.52, 0.62, mat="white", t=-0.02)
    end_rect(m, -hl + 0.04, 0, 0.62, 0.27, 0.38, t=-0.03)
    for s in (1, -1):
        m.box((0.18, 0.30, 0.12), at=(hl - 0.13, s * 0.62, 0.65), rot=(0, 16, s * -12), mat="lens")
        m.box((0.10, 0.20, 0.17), at=(-hl + 0.05, s * 0.70, 0.76), rot=(0, 0, s * 10), mat="red")
        m.box((0.10, 0.17, 0.11), at=(xc - 0.38, s * (hw + 0.07), belt + 0.09), mat=mat)
        if est:
            m.beam((roof_r + 0.15, s * 0.56, 1.49), (roof_f - 0.2, s * 0.56, 1.49), 0.035, mat="metal")
    if not est:
        m.box((0.26, 1.1, 0.03), at=(roof_r + 0.03, 0, 1.425), rot=(0, 5, 0), mat=mat)          # spoiler
    if wheels:
        for x in (xa, xr):
            for s in (1, -1):
                y = s * CAR_TRACK / 2
                m.cyl(CAR_R, CAR_W, axis='Y', at=(x, y, CAR_R), segs=12, mat="dark")
                m.cyl(CAR_R * 0.62, 0.02, axis='Y', at=(x, y + s * (CAR_W / 2 + 0.005), CAR_R), segs=8, mat="metal")
    b.commit("car", m)
    if lights:
        for s, n in ((1, "l"), (-1, "r")):
            b.light("head_" + n, "head", at=(hl + 0.03, s * 0.62, 0.65), pitch=-5)


# ------------------------------------------------------------------------------------------------
@part("Bus.Body", show=[{}, dict(style='coach')])
def bus_body(b, style='city'):
    """Bus body without axles.  'city': 12.0 m low-floor city bus, 3.05 high, three double doors on the right, route
    display, roof pods.  'coach': 13.0 m touring coach, 3.65 high, high windows over luggage lockers.
    ORIGIN: on the ground, middle of the length.  Width 2.55 (mirrors 3.0).
    Sockets: axle_front, axle_rear (and axle_tag on the coach) at STD ROAD_AXLE_Z."""
    m = b.buf()
    coach = style == 'coach'
    hl, hw, H = (6.5, 1.275, 3.62) if coach else (6.0, 1.275, 3.02)
    xf_ax = hl - 2.75
    rears = [-hl + 3.95, -hl + 2.6] if coach else [-hl + 3.35]
    z0, belt = 0.32, 1.62 if coach else 1.08
    R = ROAD_R + 0.09
    zw0, zw1 = belt + 0.06, (2.95 if coach else 2.42)
    rake = 0.42 if coach else 0.14
    lower_body(m, [(hl - 0.03, z0), (hl, 0.55), (hl - 0.02, belt), (-hl, belt), (-hl, 0.55), (-hl + 0.05, z0)], z0, hw,
               [(x, ROAD_R, R) for x in [xf_ax] + rears], c=0.22, fx=hl - 0.05, rx=-hl + 0.06, well=0.60)
    xt = hl - 0.02 - rake
    sh = _Shell([(belt, -hl, hl - 0.02, hw, 0.22, 0.10), (zw1 + 0.02, -hl + 0.02, xt, hw - 0.03, 0.22, 0.10)]).build(m)
    top = _Shell([(zw1 + 0.02, -hl + 0.02, xt, hw - 0.03, 0.22, 0.10), (H - 0.16, -hl + 0.05, xt - 0.06, hw - 0.06, 0.22, 0.1),
                  (H, -hl + 0.25, xt - 0.4, hw - 0.32, 0.2, 0.1)]).build(m, mat="white")
    for x in [xf_ax] + rears:
        arch_trim(m, x, ROAD_R, R, hw - 0.01, a0=-12, w=0.05, t=0.04)
    # windscreen and corner glass, side windows between slim pillars
    zf0 = 1.02 if not coach else belt + 0.02
    if not coach:
        end_rect(m, hl - 0.005, 0, hw - 0.24, zf0, belt - 0.02, mat="glass", t=0.012)
    sh.front(m, belt + 0.02, zw1 - 0.02, margin=0.02)
    sh.corner(m, belt + 0.02, zw1 - 0.02, inset=0.04)
    sh.rear(m, belt + (0.35 if coach else 0.45), zw1 - 0.05, margin=0.15)
    doors = [(hl - 1.62, hl - 0.42)] if coach else [(hl - 1.62, hl - 0.42), (-0.55, 0.75), (-hl + 1.0, -hl + 2.2)]
    if coach:
        doors.append((rears[0] + 2.0, rears[0] + 2.9))
    x0, x1 = -hl + 0.32, hl - 0.34
    n = 8 if coach else 7
    for s in (1, -1):
        for i in range(n):
            a, c = x0 + (x1 - x0) * i / n + 0.035, x0 + (x1 - x0) * (i + 1) / n - 0.035
            if s < 0:                                    # doors interrupt the windows on the right
                cut = [d for d in doors if d[0] < c and d[1] > a]
                if cut and not (coach and cut[0][0] < hl - 2):
                    if cut[0][0] - a > 0.35:
                        c = cut[0][0] - 0.05
                    elif c - cut[0][1] > 0.35:
                        a = cut[0][1] + 0.05
                    else:
                        continue
            sh.side(m, a, c, zw0, zw1 - 0.04, sides=(s,))
    for a, c in doors:
        zt = zw1 - 0.06 if not coach or a > 0 else belt - 0.06
        for i in range(2):
            u, v = a + (c - a) * i / 2 + 0.03, a + (c - a) * (i + 1) / 2 - 0.03
            _srect(m, u, v, 0.42, belt, -hw, mat="glass", t=0.02)
            if zt > belt:
                sh.side(m, u, v, belt + 0.001, zt, sides=(-1,), t=0.02)
        for x in (a, (a + c) / 2, c):
            _srect(m, x - 0.03, x + 0.03, 0.36, min(zt, belt), -hw, t=0.035)
            if zt > belt:
                sh.side(m, x - 0.03, x + 0.03, belt + 0.001, zt, sides=(-1,), mat="dark", t=0.035)
    # colour band, skirt, lockers
    if coach:
        side_rect(m, -hl + 0.12, xf_ax - 0.75, belt - 0.36, belt - 0.06, hw, mat="trim", sides=(1,))
        side_rect(m, doors[1][1] + 0.05, xf_ax - 0.75, belt - 0.36, belt - 0.06, hw, mat="trim", sides=(-1,))
        side_rect(m, -hl + 0.12, doors[1][0] - 0.05, belt - 0.36, belt - 0.06, hw, mat="trim", sides=(-1,))
        k = 4
        a, c = rears[0] + 0.75, xf_ax - 0.75
        for i in range(k + 1):
            x = a + (c - a) * i / k
            side_rect(m, x - 0.015, x + 0.015, 0.42, belt - 0.38, hw, sides=(1,))
            if x > doors[1][1]:
                side_rect(m, x - 0.015, x + 0.015, 0.42, belt - 0.38, hw, sides=(-1,))
    else:
        for a, c, ss in ((-hl + 0.12, hl - 0.24, (1,)), (doors[1][1] + 0.06, doors[0][0] - 0.06, (-1,)),
                         (doors[2][1] + 0.06, doors[1][0] - 0.06, (-1,)), (-hl + 0.12, doors[2][0] - 0.06, (-1,))):
            # broken around the wheel arches by staying above them
            side_rect(m, a, c, belt - 0.12, belt + 0.0, hw, mat="trim", sides=ss, t=0.012)
    end_rect(m, hl - 0.01, 0, hw - 0.24, 0.36, 0.50, t=0.03)
    end_rect(m, hl - 0.005, 0.62, 1.0, 0.62, 0.80, mat="lens", t=0.02)
    end_rect(m, hl - 0.005, 0.62, 1.0, 0.54, 0.60, mat="accent", t=0.02)
    end_rect(m, hl - 0.005, 0, 0.26, 0.56, 0.66, mat="white", t=0.02)
    if coach:
        end_rect(m, hl - 0.01, 0, hw - 0.24, 1.05, belt, mat="trim", t=0.015)
    tail_lamps(m, -hl, hw - 0.34, hw - 0.14, 0.85, 1.35)
    end_rect(m, -hl, 0, 0.75, 0.62, 1.25 if not coach else 1.45, t=-0.02)                     # engine grille
    for i in range(3):
        end_rect(m, -hl - 0.01, 0, 0.7, 0.74 + 0.17 * i, 0.78 + 0.17 * i, mat="body", t=-0.02)
    # route display (glows) and roof equipment
    m.box((0.05, 1.7, 0.24), at=(xt - 0.0, 0, zw1 + 0.17), rot=(0, -20, 0), mat="dark")
    m.box((0.05, 1.45, 0.14), at=(xt + 0.022, 0, zw1 + 0.17), rot=(0, -20, 0), mat="lens")
    if not coach:
        _srect(m, 1.2, 2.5, zw1 + 0.06, zw1 + 0.24, -(hw - 0.045), mat="lens", t=0.02)
    for x, l in (((-3.6, 2.4), (0.9, 1.6)) if coach else ((-3.4, 2.6), (0.3, 2.2), (3.3, 1.2))):
        m.box((l, 1.6, 0.24), at=(x, 0, H - 0.01), origin='b', mat="white", taper=(0.93, 0.88))
        m.box((l * 0.7, 0.9, 0.03), at=(x, 0, H + 0.22), origin='b', mat="metal")
    for s in (1, -1):                                   # mirrors on arms from the roof corners
        m.pipe([(xt - 0.1, s * (hw - 0.12), zw1 + 0.05), (hl + 0.22, s * (hw + 0.02), zw1), (hl + 0.24, s * (hw + 0.05), zw1 - 0.2)],
               0.03, mat="dark", segs=5)
        m.box((0.10, 0.24, 0.42), at=(hl + 0.24, s * (hw + 0.06), zw1 - 0.4), mat="dark")
    b.commit("bus", m)
    for s, nm in ((1, "l"), (-1, "r")):
        b.light("head_" + nm, "head", at=(hl + 0.06, s * 0.8, 0.7), pitch=-5)
    b.socket("axle_front", at=(xf_ax, 0, ROAD_R))
    b.socket("axle_rear", at=(rears[0], 0, ROAD_R))
    if coach:
        b.socket("axle_tag", at=(rears[1], 0, ROAD_R))


# ------------------------------------------------------------------------------------------------
@part("Body.Refuse", show=[{}])
def body_refuse(b, length=5.4, width=2.45, height=2.2):
    """Compactor body of a rear-loading refuse truck, without its tailgate: smooth box with a cambered roof, ribs and a
    sloped front.  ORIGIN: chassis rail top, x=0 at the FRONT face, running to x=-length.  Socket: hinge (top of
    the rear edge, where the tailgate pivots)."""
    m = b.buf()
    L, hw, H = length, width / 2, height
    sec = [(-hw, 0.10), (hw, 0.10), (hw + 0.0, H - 0.35), (hw - 0.22, H - 0.05), (0, H + 0.04), (-hw + 0.22, H - 0.05), (-hw, H - 0.35)]
    m.loft([[(x, y, z) for y, z in sec] for x in (-0.12, -L)])
    m.box((0.12, 2 * hw - 0.5, H - 0.6), at=(-0.06, 0, 0.3), origin='b', mat="metal")
    for i in range(6):                                  # ribs
        x = -0.2 - (L - 0.3) * i / 5
        for s in (1, -1):
            m.box((0.08, 0.05, H - 0.45), at=(x, s * (hw + 0.02), 0.10), origin='b')
    for s in (1, -1):
        m.box((L - 0.2, 0.06, 0.10), at=(-L / 2 - 0.05, s * (hw + 0.02), H - 0.37), mat="trim")
        m.box((L - 0.2, 0.06, 0.16), at=(-L / 2 - 0.05, s * (hw + 0.02), 0.16), mat="trim")
        m.box((L - 0.12, 0.10, 0.12), at=(-L / 2 - 0.06, s * 0.36, 0.05), mat="metal")
    b.commit("body", m)
    b.socket("hinge", at=(-L, 0, H - 0.12))


@part("Ladder.Aerial", show=[{}])
def ladder_aerial(b, length=8.6, w=0.9, h=0.42, mat="metal", pitch=0.45):
    """One section of a fire-engine aerial ladder: trussed side frames and rungs.  ORIGIN: rear end, bottom centre;
    runs to x=+length."""
    m = b.buf()
    n = int(length / pitch)
    for s in (1, -1):
        y = s * w / 2
        m.beam((0, y, 0.04), (length, y, 0.04), 0.06, 0.09, mat=mat)
        m.beam((0, y, h), (length, y, h), 0.05, 0.05, mat=mat)
        k = max(2, int(length / 0.9))
        for i in range(k):
            a, c = length * i / k, length * (i + 0.5) / k
            m.beam((a, y, 0.06), (c, y, h), 0.035, mat=mat, up=(0, 1, 0))
            m.beam((c, y, h), (length * (i + 1) / k, y, 0.06), 0.035, mat=mat, up=(0, 1, 0))
    for i in range(1, n):
        m.beam((length * i / n, -w / 2, 0.06), (length * i / n, w / 2, 0.06), 0.045, mat=mat)
    b.commit("ladder", m)


@part("Drum.Roller", show=[{}, dict(d=1.5, w=2.1)])
def drum_roller(b, d=1.3, w=1.7):
    """Smooth steel compaction drum with recessed ends.  ORIGIN: centre of the axle; axis along Y."""
    R, hw = d / 2, w / 2
    m = b.buf()
    m.lathe([(R - 0.05, -hw + 0.12), (R - 0.05, -hw), (R, -hw + 0.03), (R, hw - 0.03), (R - 0.05, hw), (R - 0.05, hw - 0.12)],
            axis='Y', segs=28, mat="metal", caps=False)
    for s in (1, -1):
        m.cyl(R - 0.05, 0.02, axis='Y', at=(0, s * (hw - 0.12), 0), segs=28, mat="body", smooth=False)
        m.cyl(0.2 * d, 0.06, axis='Y', at=(0, s * (hw - 0.09), 0), segs=10, mat="dark")
        for i in range(5):                              # access holes: they show that it turns
            a = 2 * pi * i / 5
            m.cyl(0.09 * d, 0.03, axis='Y', at=(0.33 * d * cos(a), s * (hw - 0.108), 0.33 * d * sin(a)), segs=8, mat="dark")
    b.commit("drum", m)


# ------------------------------------------------------------------------------------------------
# small craft
# ------------------------------------------------------------------------------------------------
def craft_section(x, hb, zk, zc, zs, flare=0.86, n=0):
    """Half ring of a hard-chine hull at station x: keel, chine, sheer.  hb half breadth at the sheer."""
    return [(x, 0, zk), (x, hb * flare * 0.96, zc), (x, hb * (flare + (1 - flare) * 0.55), zc + (zs - zc) * 0.45), (x, hb, zs)]


@part("Hull.Craft", show=[{}, dict(kind='yacht', length=12, beam=3.8), dict(kind='launch', length=10, beam=3.2)])
def hull_craft(b, kind='fishing', length=18.0, beam=6.0):
    """Hull of a small vessel: 'fishing' (high flared bow, bulwark), 'yacht' (fine ends, fin keel and rudder), 'launch'
    (planing motor boat).  ORIGIN: underside of the canoe body at midships (the yacht's fin goes below it), bow +X.
    Below the waterline the hull is red (white on the yacht, whose boot stripe is trim).
    Sockets: waterline, deck."""
    L, B = length, beam
    m = b.buf()
    if kind == 'fishing':
        D, T, sheer = 0.155 * L, 0.095 * L, (0.05, 0.16)
        st = [(-0.5, .80, .52, .62), (-0.42, .90, .30, .40), (-0.25, .98, .08, .20), (0, 1, 0, .14), (0.2, .97, 0, .16),
              (0.33, .82, .02, .24), (0.42, .58, .08, .36), (0.48, .28, .22, .55), (0.515, .03, .52, .80)]
        flare = 0.86
    elif kind == 'yacht':
        D, T, sheer = 0.135 * L, 0.055 * L, (0.02, 0.09)
        st = [(-0.5, .60, .52, .62), (-0.4, .76, .26, .40), (-0.22, .95, .05, .24), (0, 1, 0, .22), (0.2, .84, .02, .24),
              (0.35, .52, .10, .32), (0.45, .20, .24, .44), (0.5, .02, .44, .62)]
        flare = 0.82
    else:
        D, T, sheer = 0.145 * L, 0.06 * L, (0.0, 0.20)
        st = [(-0.5, .90, .10, .30), (-0.25, .97, .04, .28), (0, 1, 0, .28), (0.2, .95, .02, .32), (0.35, .74, .12, .44),
              (0.45, .40, .34, .64), (0.505, .03, .70, .92)]
        flare = 0.88

    def zs(t):
        return D * (1 + (sheer[1] * max(0, (t + 0.05) / 0.55) ** 2 * 3 if t > -0.05 else sheer[0] * ((t + 0.05) / 0.45) ** 2 * 3))
    halves = []
    for t, hb, zk, zc in st:
        S = zs(t)
        k, c = zk * D, zc * D
        h = craft_section(t * L, hb * B / 2, k, max(c, k + 0.02), S, flare)
        halves.append(h)
    # split every station at the waterline so that the antifouling is its own colour
    def cut(h):
        out = []
        for p, q in zip(h[:-1], h[1:]):
            if p[2] <= T < q[2]:
                f = (T - p[2]) / (q[2] - p[2])
                return out, tuple(p[i] + (q[i] - p[i]) * f for i in range(3)), p, q
            out.append(p)
        return out, h[0], h[0], h[1]
    under, over = [], []
    for h in halves:
        _, w, _, _ = cut(h)
        lo = [p for p in h if p[2] < w[2] - 1e-6][:3]
        hi = [p for p in h if p[2] > w[2] + 1e-6]
        lo = ([lo[0]] * (3 - len(lo)) + lo) if lo else [w] * 3
        hi = [w] + ([hi[0]] * (3 - len(hi)) + hi)
        under.append(lo + [w])
        over.append(hi)
    ring = lambda r: r + [(p[0], -p[1], p[2]) for p in reversed(r)]
    m.loft([ring(r) for r in under], mat="red" if kind != 'yacht' else "white")
    m.loft([ring(r) for r in over])
    hi_z = [h[-1] for h in halves]
    if kind == 'fishing':                                # bulwark above the deck edge, rising to the bow, with a rail cap
        bw = [((p[0], p[1], p[2]), (p[0] + 0.10 * p[0] / L, p[1] + 0.03, p[2] + (0.75 if p[0] < 0.25 * L else 1.0))) for p in hi_z]
        _strip(m, bw, 0.09)
        m.box((0.09, 2 * bw[0][1][1] - 0.02, 0.75), at=(-0.5 * L + 0.045, 0, hi_z[0][2]), origin='b')
        m.beam(tuple(bw[0][1]), (bw[0][1][0], -bw[0][1][1], bw[0][1][2]), 0.18, 0.10, mat="trim")
        for s in (1, -1):
            for (_, a), (_, c) in zip(bw[:-1], bw[1:]):
                m.beam((a[0], s * a[1], a[2] + 0.02), (c[0], s * c[1], c[2] + 0.02), 0.18, 0.10, mat="trim")
        n = len(hi_z)
        lay = [(p[0], max(p[1] - 0.10, 0), p[2] + 0.015) for p in hi_z]
        m.raw(lay + [(p[0], -p[1], p[2]) for p in lay], [(k, n + k, n + k + 1, k + 1) for k in range(n - 1)], mat="timber")
    else:
        for s in (1, -1):
            for a, c in zip(hi_z[:-1], hi_z[1:]):
                m.beam((a[0], s * a[1], a[2]), (c[0], s * c[1], c[2]), 0.08, 0.09, mat="trim" if kind == 'launch' else "timber")
    b.commit("hull", m)
    g = b.buf()
    if kind == 'yacht':
        g.loft([[(x, y, z) for x, y in ((x0, 0), ((x0 + x1) / 2, t), (x1, 0), ((x0 + x1) / 2, -t))]
                for z, x0, x1, t in ((0.1, -0.06 * L, 0.09 * L, 0.12), (-0.10 * L, -0.045 * L, 0.05 * L, 0.10))], mat="white")
        g.box((0.16 * L, 0.36, 0.28), at=(0.005 * L, 0, -0.105 * L), mat="dark", taper=(0.85, 0.7))
        g.box((0.045 * L, 0.08, 0.10 * L), at=(-0.43 * L, 0, -0.005 * L), mat="white")
    else:
        g.box((0.5 * L, 0.14, 0.05 * L), at=(-0.18 * L, 0, 0.02 * L), mat="red")
        g.box((0.06 * L, 0.08, 0.07 * L), at=(-0.47 * L, 0, 0.045 * L), mat="dark")
    b.commit("appendages", g)
    b.socket("waterline", at=(0, 0, T))
    b.socket("deck", at=(0, 0, zs(0)))
