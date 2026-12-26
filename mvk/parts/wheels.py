"""Rubber-tyred running gear: road wheels, truck / light / earthmover / haul-truck axles, SPMT pendulum
axle unit and truck mudguards.

Shared conventions of this module
  * wheels:  origin at the wheel centre, axis along Y, OUTBOARD face towards +Y (instance with
             rot=(0,0,180) for a right-hand wheel).
  * axles:   origin at the axle centre on the vehicle centreline, axis along Y; +X is the vehicle front.
             Mount them at z = tyre radius (socket "ground" marks the tyre contact level).
  * every axle exports  wheel_l / wheel_r (outermost wheel centres), ground, and frame mounting sockets.
"""
from math import sin, cos, radians, degrees, atan2, pi, hypot
from mvk.core import part, STD, MeshBuf

# rim (bead seat incl. flange) diameter as a fraction of tyre diameter, per tyre class
_RIM_ROAD = 0.60     # 22.5" rim in a 1.04 m tyre
_RIM_LIGHT = 0.62    # 17" rim in a 0.74 m tyre
_RIM_EM = 0.40       # 25" rim in a 1.9 m tyre
_RIM_HAUL = 0.45     # 57" rim in a 3.6 m tyre
_RIM_SPMT = 0.52     # 15" rim in a 0.78 m tyre

# Track of a DUAL-tyred heavy axle = centre-to-centre of the dual PAIRS (STD ROAD_TRACK 2.05 only applies
# to single tyres: duals at 2.05 would be 2.67 m wide).  core.STD may gain ROAD_TRACK_DUAL later.
ROAD_TRACK_DUAL = STD.get("ROAD_TRACK_DUAL", 1.88)


def _warn(msg):
    print("MVK: WARN " + msg)


# ----------------------------------------------------------------------------------------------
# private helpers
# ----------------------------------------------------------------------------------------------
def _rim_profile(style, rr, w):
    """Lathe profile (r, t) of the visible (outboard) face of a steel wheel, from the pole at the hub to
    the bead ring (rr, .38 w).  The rim barrel inside the tyre is not modelled."""
    if style == "steer":      # truck front wheel: disc near the outside, hub + hub cap proud of the tyre
        return [(0, .5 * w + .03), (.30 * rr, .5 * w + .03), (.44 * rr, .20 * w), (.86 * rr, .08 * w),
                (rr, .38 * w)]
    if style == "drive":      # outer wheel of a dual pair: deep dish, axle flange down in the well
        return [(0, .14 * w), (.30 * rr, .14 * w), (.42 * rr, -.28 * w), (.80 * rr, -.34 * w),
                (rr, .38 * w)]
    if style == "car":        # light vehicle: nearly flush disc
        return [(0, .36 * w), (.28 * rr, .36 * w), (.84 * rr, .24 * w), (rr, .38 * w)]
    if style == "planet":     # earthmover: planetary final drive hub standing out of a shallow dish
        return [(0, .46 * w), (.40 * rr, .46 * w), (.52 * rr, .16 * w), (.84 * rr, .10 * w),
                (rr, .38 * w)]
    if style == "final":      # haul truck rear: big final-drive cover almost flush with the sidewall
        return [(0, .50 * w), (.34 * rr, .50 * w), (.60 * rr, .34 * w), (.64 * rr, .0 * w),
                (.86 * rr, -.06 * w), (rr, .38 * w)]
    if style == "inner":      # hidden wheel of a dual pair: one plain cone, seen only from underneath
        return [(0, -.12 * w), (.66 * rr, -.12 * w), (rr, .38 * w)]
    raise ValueError("unknown wheel style %r" % style)


def _lug(t, sx, sy, sz, at, rot):
    """Tread lug: box without its (buried) -x face."""
    x, y, z = sx / 2, sy / 2, sz / 2
    v = [(-x, -y, -z), (-x, y, -z), (-x, y, z), (-x, -y, z), (x, -y, -z), (x, y, -z), (x, y, z), (x, -y, z)]
    f = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    t.raw(v, f, at=at, rot=rot, mat="dark")


def _wheel(m, d, w, rim=None, style="steer", segs=12, lugs=False, at=(0, 0, 0), flip=False, yaw=0.0):
    """Tyre + rim into MeshBuf m.  Outboard = +Y (flip=True -> -Y).  lugs=True: earthmover tread (one
    skewed lug bar per facet on each shoulder, chevron pattern).  style 'inner' omits the faces that are
    hidden when the wheel is the inboard one of a dual pair (its +Y then faces the vehicle centre)."""
    R = d / 2.0
    rr = (rim if rim else d * _RIM_ROAD) / 2.0
    s = R - rr
    t = MeshBuf()
    if lugs:
        lh = 0.022 * d                         # lug height
        Rb = R - 0.6 * lh                      # tread base (carcass polygon vertices)
        prof = [(rr, -.38 * w), (rr + .42 * s, -.5 * w), (rr + .84 * s, -.495 * w), (Rb, -.445 * w)]
    else:
        prof = [(rr, -.38 * w), (rr + .55 * s, -.5 * w), (R, -.42 * w)]
    prof = prof + [(r, -y) for r, y in reversed(prof)]
    if style == "inner":
        prof = prof[1:]                        # lower sidewall facing the outer wheel is never seen
    t.lathe(prof, axis='Y', segs=segs, mat="dark", caps=False)
    if lugs:
        pitch = 2 * pi * R / segs
        r0 = Rb * cos(pi / segs) - 0.012       # lug bottom: below the facet mid-points -> no daylight
        hb = R - r0
        rc = r0 + hb / 2
        for side in (-1, 1):
            for i in range(segs):
                a = 2 * pi * (i + (0.5 if side > 0 else 0.0)) / segs
                _lug(t, hb, 0.47 * w, 0.36 * pitch, at=(rc * cos(a), side * 0.215 * w, rc * sin(a)),
                     rot=(side * 30.0, -degrees(a), 0))
    t.lathe(_rim_profile(style, rr, w), axis='Y', segs=segs, mat="metal", caps=False)
    if style != "inner":
        t.lathe([(rr, -.38 * w), (0, -.38 * w)], axis='Y', segs=segs, mat="metal", caps=False)   # back disc
    m.merge(t, at=at, rot=(0, 0, (180.0 if flip else 0.0) + yaw))
    return m


def _pumpkin(m, r, at=(0, 0, 0), nose=True, mat="body", segs=10):
    """Differential carrier: bowl with a rear cover dome (-X) and pinion nose (+X).  r = bowl radius."""
    prof = [(0, -1.05 * r), (.70 * r, -.85 * r), (r, -.25 * r), (r, .25 * r), (.72 * r, .75 * r)]
    if nose:
        prof += [(.36 * r, 1.25 * r), (.30 * r, 1.75 * r), (0, 1.75 * r)]
    else:
        prof += [(0, 1.0 * r)]
    m.lathe(prof, axis='X', at=at, segs=segs, mat=mat)


def _arms(m, rp, rt, y_end, segs=10, at=(0, 0, 0), y_taper=None, cap=True):
    """Axle housing arms: from a root (0.6 rp, buried steeply in the differential bowl so that the joint is a
    clean ring) tapering to tube radius rt at y_taper, out to y = +-y_end.  cap=False leaves the tube ends
    open (when they are hidden inside the wheels)."""
    r0 = max(rt, 0.60 * rp)
    yt = y_taper if y_taper else 1.9 * rp
    yt = min(yt, y_end - 0.02)
    for sy in (-1, 1):
        prof = [(r0, sy * 0.5 * rp), (rt, sy * yt), (rt, sy * y_end)]
        if cap:
            prof.append((0, sy * y_end))
        m.lathe(prof, axis='Y', at=at, mat="body", segs=segs, caps=False)


def _arc(r, a0, a1, n):
    return [(r * cos(radians(a0 + (a1 - a0) * i / n)), r * sin(radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def _rot(x, y, deg):
    c, s = cos(radians(deg)), sin(radians(deg))
    return x * c - y * s, x * s + y * c


# ----------------------------------------------------------------------------------------------
# wheels
# ----------------------------------------------------------------------------------------------
@part("Wheel.Road", show=[{}, dict(style="drive"), dict(style="inner"),
                          dict(d=STD["LIGHT_TIRE_D"], w=STD["LIGHT_TIRE_W"], rim=0.46, style="car")])
def wheel_road(b, d=STD["ROAD_TIRE_D"], w=STD["ROAD_TIRE_W"], rim=0.0, style="steer"):
    """Single road tyre on a steel rim (11R22.5 class by default; 216 tris, 'inner' 132).
    ORIGIN: wheel centre, axis along Y, outboard face +Y (use rot=(0,0,180) on the right-hand side).
    Extent: x,z +-d/2; y +-w/2 (hub cap of style 'steer' stands 0.03 proud at +Y).
    Params: d tyre diameter, w section width, rim = rim diameter (0 -> 0.60*d),
            style 'steer' (front wheel, protruding hub) | 'drive' (deep dish: outer wheel of a dual pair)
            | 'car' (flush disc, light vehicles) | 'inner' (cheap inboard wheel of a dual pair: mount it
            FLIPPED, +Y towards the vehicle centre; the faces towards the outer wheel are omitted, so do
            not use it where that side can be seen).
    Sockets: hub (wheel centre)."""
    m = b.buf()
    _wheel(m, d, w, rim or None, style, segs=12)
    b.commit("wheel", m)
    b.socket("hub", at=(0, 0, 0))


@part("Wheel.EM", show=[{}, dict(d=STD["HAUL_TIRE_D"], w=STD["HAUL_TIRE_W"], style="final")])
def wheel_em(b, d=STD["EM_TIRE_D"], w=STD["EM_TIRE_W"], rim=0.0, style="planet"):
    """Earthmover tyre (29.5R25 class by default) with deep chevron lug bars and a big multi-piece rim.
    Also used for haul-truck tyres (d=3.6, w=1.1; 40.00R57).  ~670 tris (haul size ~880).
    ORIGIN: wheel centre, axis along Y, outboard face +Y.   Extent: x,z +-d/2; y +-w/2.
    Params: d, w; rim = rim diameter (0 -> 0.40*d, or 0.45*d when d > 2.4);
            style 'planet' (planetary hub standing out of a shallow dish) | 'final' (haul truck rear
            final-drive cover) | 'drive' (deep dish) | 'inner' (cheap inboard wheel of a dual pair, mount
            flipped; see P.Wheel.Road).
    Sockets: hub (wheel centre), mount (centre of the flat inboard rim disc, y = -0.38 w: bolt a hub /
             leg / final drive here; for a ready-made stub hub use P.Hub.EM)."""
    if not rim:
        rim = d * (_RIM_HAUL if d > 2.4 else _RIM_EM)
    m = b.buf()
    _wheel(m, d, w, rim, style, segs=20 if d > 2.4 else 16, lugs=True)
    b.commit("wheel", m)
    b.socket("hub", at=(0, 0, 0))
    b.socket("mount", at=(0, -0.38 * w, 0))


@part("Hub.EM", show=[{}])
def hub_em(b, d=STD["EM_TIRE_D"], w=STD["EM_TIRE_W"], style="planet"):
    """Single earthmover wheel on a stub hub (wheel motor / final-drive housing with a bolting flange), for
    machines that carry their wheels individually: straddle-carrier legs, grader tandems, ADT bogie beams,
    reach stackers.  Mirror for the right-hand side with rot=(0,0,180).
    ORIGIN: wheel centre, axis along Y, outboard face +Y.
    Extent: x,z +-d/2; y from -(w/2 + 0.25 k) (flange face) to +w/2, k = d/1.9.
    Params: d, w tyre size; style = P.Wheel.EM rim style.
    Sockets: mount (centre of the flange face, y = -(w/2 + 0.25 k)), hub (wheel centre),
             ground (0, 0, -d/2)."""
    k = d / STD["EM_TIRE_D"]
    b.add(wheel_em(d=d, w=w, style=style), name="wheel")
    ym = -(w / 2 + 0.25 * k)
    m = b.buf()
    m.lathe([(0.30 * k, -0.38 * w), (0.30 * k, ym + 0.07 * k), (0.37 * k, ym + 0.07 * k), (0.37 * k, ym),
             (0, ym)], axis='Y', segs=12, mat="body", caps=False)
    b.commit("hub", m)
    b.socket("mount", at=(0, ym, 0))
    b.socket("hub", at=(0, 0, 0))
    b.socket("ground", at=(0, 0, -d / 2))


# ----------------------------------------------------------------------------------------------
# heavy truck / trailer axle
# ----------------------------------------------------------------------------------------------
def truck_axle_layout(dual=True, track=0.0, w=STD["ROAD_TIRE_W"]):
    """(track, dual gap, overall width over tyres) actually used by P.Axle.Truck / P.Mudguard.Truck.
    Plain function so other modules can query it without building anything.  track 0 -> ROAD_TRACK_DUAL
    (1.88, centre-to-centre of the dual pairs) or STD ROAD_TRACK (2.05, single tyres).  A track that would
    put the tyres outside STD ROAD_W is reduced (with a 'MVK: WARN' line)."""
    gap = w + 0.04 if dual else 0.0
    if not track:
        track = min(ROAD_TRACK_DUAL, STD["ROAD_W"] - 0.05 - gap - w) if dual else STD["ROAD_TRACK"]
    lim = STD["ROAD_W"] - gap - w
    if track > lim + 1e-6:
        _warn("truck axle track %.3f reduced to %.3f to stay inside ROAD_W" % (track, lim))
        track = lim
    return track, gap, track + gap + w


@part("Axle.Truck", show=[{}, dict(dual=False, drive=False, steer=True, steer_angle=20.0),
                          dict(drive=False), dict(dual=False, drive=False)])
def axle_truck(b, dual=True, drive=True, steer=False, track=0.0, steer_angle=0.0,
               d=STD["ROAD_TIRE_D"], w=STD["ROAD_TIRE_W"]):
    """Heavy truck / trailer axle with wheels.  One family serves:
        drive axle          dual=True,  drive=True                (default; banjo housing + diff; ~950 tris)
        trailer / tag axle  dual=True,  drive=False               (round beam, drums; ~820 tris)
        steer axle          dual=False, drive=False, steer=True   (dropped I-beam, knuckles, tie rod; ~630)
        super-single        dual=False, drive=False
    ORIGIN: axle centre on the vehicle centreline; mount at z = d/2 (STD ROAD_AXLE_Z).  +X = front.
    Extent: x,z +-d/2; overall width over tyres = 2.50 (dual) / 2.34 (single) by default, never more than
            STD ROAD_W (steered wheels swing out of that box).
    Params: track = centre-to-centre of the single tyres or of the dual PAIRS (0 -> 1.88 dual =
            wheels.ROAD_TRACK_DUAL, STD ROAD_TRACK 2.05 single; reduced with a warning if the tyres would
            leave ROAD_W - query wheels.truck_axle_layout());
            steer_angle degrees, + = left turn (only if steer; the wheels, drums and steering arms hang on
            the pivot empties 'knuckle_l' / 'knuckle_r' at the kingpins); d, w tyre size.
    Sockets: spring_l / spring_r (spring seats on top of the beam, y = +-0.41 drive/trailer, +-0.43 steer),
             wheel_l / wheel_r (outermost wheel centres, at the steered position),
             input (pinion flange, drive only), ground."""
    track, gap, overall = truck_axle_layout(dual, track, w)
    k = d / STD["ROAD_TIRE_D"]
    R = d / 2
    y_in = track / 2 - gap / 2 - w / 2            # inboard face of the innermost tyre
    spring_y = 0.43 if steer else 0.41
    spring_y = min(spring_y, y_in - 0.22)
    rd = 0.215 * k                                # brake drum radius
    m = b.buf()
    seat_z = 0.075 * k
    wl = {}
    if steer:
        kp = y_in - 0.06                          # kingpin y
        drop = 0.10 * k
        hb = 0.055 * k
        # dropped-centre I-beam (front view polygon in YZ, extruded along X)
        yb = max(0.2, kp - 0.26)
        prof = [(-kp, hb), (-yb, -drop + hb), (yb, -drop + hb), (kp, hb),
                (kp, -hb), (yb, -drop - hb), (-yb, -drop - hb), (-kp, -hb)]
        m.extrude(prof, 0.085 * k, plane='YZ', mat="body")
        if drive:
            _pumpkin(m, 0.19 * k, at=(0, 0.12, -0.02), segs=8)
            m.tube((0, -kp, 0), (0, kp, 0), 0.06 * k, mat="body")
        seat_z = -drop + hb + 0.02
        for sy in (-1, 1):
            m.cyl(0.05 * k, 0.26 * k, axis='Z', at=(0, sy * kp, 0), mat="metal", segs=8)
            m.box((0.20, 0.11, 0.04), at=(0, sy * spring_y, seat_z - 0.02), mat="metal")
        wh = wheel_road(d=d, w=w, style="drive" if dual else "steer")
        off = track / 2 + gap / 2 - kp            # kingpin -> outer wheel centre
        ends = []
        for sy, s in ((1, "l"), (-1, "r")):
            piv = b.empty("knuckle_" + s, at=(0, sy * kp, 0), rot=(0, 0, steer_angle))
            n = b.buf()
            # brake drum inside the rim (open towards the wheel disc), backing plate inboard
            n.lathe([(rd, sy * 0.19), (rd, sy * 0.04), (0, sy * 0.04)], axis='Y', segs=8, mat="metal",
                    caps=False)
            n.beam((0, 0, -0.09 * k), (-0.20 * k, sy * 0.02, -0.09 * k), 0.04, 0.035, mat="metal")
            b.commit("knuckle_mesh_" + s, n, parent=piv)
            b.add(wh, at=(0, sy * off, 0), rot=(0, 0, 0 if sy > 0 else 180), name="wheel_" + s, parent=piv)
            if dual:
                b.add(wheel_road(d=d, w=w, style="inner"), at=(0, sy * (off - gap), 0),
                      rot=(0, 0, 180 if sy > 0 else 0), name="wheel_inner_" + s, parent=piv)
            ex, ey = _rot(-0.20 * k, sy * 0.02, steer_angle)
            ends.append((ex, sy * kp + ey, -0.09 * k))
            wx, wy = _rot(0, sy * off, steer_angle)
            wl[s] = (wx, sy * kp + wy, 0)
        m.tube(ends[0], ends[1], 0.022, mat="metal", segs=6)      # tie rod behind the beam
    else:
        tr = (0.075 if drive else 0.064) * k
        if drive:
            rp = 0.215 * k
            _pumpkin(m, rp, segs=8)
            _arms(m, rp, tr, y_in + 0.02, segs=8, y_taper=0.46, cap=False)
        else:
            m.tube((0, -y_in - 0.02, 0), (0, y_in + 0.02, 0), tr, mat="body", segs=8)
        for sy in (-1, 1):
            m.box((0.22, 0.12, 0.05), at=(0, sy * spring_y, tr + 0.02), mat="metal")
            # brake drum inside the inner rim + backing plate, brake chamber on the axle
            m.lathe([(rd, sy * (y_in + 0.12)), (rd, sy * (y_in - 0.03)), (0, sy * (y_in - 0.03))], axis='Y',
                    segs=8, mat="metal", caps=False)
            m.box((0.17, 0.14, 0.14), at=(-0.19 * k, sy * (y_in - 0.17), 0.10 * k), mat="metal")
        seat_z = tr + 0.045
        yo = track / 2 + gap / 2
        if dual:
            wo = wheel_road(d=d, w=w, style="drive")
            wi = wheel_road(d=d, w=w, style="inner")
            for sy, rz, s in ((1, 0.0, "l"), (-1, 180.0, "r")):
                b.add(wo, at=(0, sy * yo, 0), rot=(0, 0, rz), name="wheel_outer_" + s)
                b.add(wi, at=(0, sy * (yo - gap), 0), rot=(0, 0, rz + 180.0), name="wheel_inner_" + s)
        else:
            wh = wheel_road(d=d, w=w, style="steer")
            for sy, rz, s in ((1, 0.0, "l"), (-1, 180.0, "r")):
                b.add(wh, at=(0, sy * yo, 0), rot=(0, 0, rz), name="wheel_" + s)
        wl = {"l": (0, yo, 0), "r": (0, -yo, 0)}
    b.commit("beam", m)
    b.socket("spring_l", at=(0, spring_y, seat_z))
    b.socket("spring_r", at=(0, -spring_y, seat_z))
    b.socket("wheel_l", at=wl["l"])
    b.socket("wheel_r", at=wl["r"])
    b.socket("ground", at=(0, 0, -R))
    if drive:
        b.socket("input", at=((0.19 if steer else 0.215) * k * 1.75, 0.12 if steer else 0.0,
                              -0.02 if steer else 0.0))


# ----------------------------------------------------------------------------------------------
# light vehicle axle
# ----------------------------------------------------------------------------------------------
LIGHT_DUAL_GAP = 0.27        # centre-to-centre of the two tyres of a light dual pair


@part("Wheel.Road.Lite", show=[{}, dict(dual=False, w=0.385)])
def wheel_road_lite(b, dual=True, gap=0.0, d=STD["ROAD_TIRE_D"], w=STD["ROAD_TIRE_W"]):
    """Cheap trailer wheel: a dual pair merged into one tyre body with a dished outer rim, or a super-single; 12
    segments.  ORIGIN: centre of the wheel or pair, axis along Y, outboard +Y.  gap = tyre centre to centre of a pair
    (0 = as truck_axle_layout)."""
    gap = (gap or truck_axle_layout(True, 0.0, w)[1]) if dual else 0.0
    R, rr, o = d / 2, d * 0.30, gap / 2
    s = R - rr
    if dual:
        rim = [(0, o + .14 * w), (.34 * rr, o + .14 * w), (.50 * rr, o - .32 * w), (rr, o + .38 * w)]
    else:
        rim = [(0, .5 * w + .03), (.42 * rr, .20 * w), (.86 * rr, .08 * w), (rr, .38 * w)]
    tyre = [(rr, o + .38 * w), (rr + .55 * s, o + .5 * w), (R, o + .42 * w), (R, -o - .42 * w),
            (rr + .55 * s, -o - .5 * w), (0, -o - .30 * w)]
    m = b.buf()
    m.lathe(rim, axis='Y', segs=12, mat="metal", caps=False)
    m.lathe(tyre, axis='Y', segs=12, mat="dark", caps=False)
    b.commit("wheel", m)


@part("Axle.Semi", show=[{}, dict(dual=False, w=0.385)])
def axle_semi(b, dual=True, track=0.0, d=STD["ROAD_TIRE_D"], w=STD["ROAD_TIRE_W"]):
    """P.Axle.Trailer with its wheels as instances of P.Wheel.Road.Lite, so that they can turn.  Same origin (axle
    centre), parameters, size and sockets (spring_l / _r, wheel_l / _r, ground)."""
    track, gap, _ = truck_axle_layout(dual, track, w)
    o = gap / 2
    y_in, tr = track / 2 - o - w / 2, 0.064 * d / STD["ROAD_TIRE_D"]
    m = b.buf()
    m.tube((0, -y_in - 0.05, 0), (0, y_in + 0.05, 0), tr, mat="body", segs=6)
    m.faces = m.faces[:-2]                          # the end caps are buried in the wheels
    b.commit("axle", m)
    wh = wheel_road_lite(dual=dual, gap=round(gap, 4), d=d, w=w)
    for s, n in ((1, "l"), (-1, "r")):
        b.add(wh, at=(0, s * track / 2, 0), rot=(0, 0, 0 if s > 0 else 180), name="wheel_" + n)
        b.socket("spring_" + n, at=(0, s * 0.41, tr))
        b.socket("wheel_" + n, at=(0, s * (track / 2 + o), 0))
    b.socket("ground", at=(0, 0, -d / 2))


def light_axle_layout(dual=False, track=0.0, w=STD["LIGHT_TIRE_W"]):
    """(track, dual gap, overall width over tyres) used by P.Axle.Light.  Default track is STD LIGHT_TRACK
    - 0.04 = 1.64 (tyres 35 mm inside STD LIGHT_W body sides); dual: 1.41 between the pair centres."""
    gap = LIGHT_DUAL_GAP if dual else 0.0
    if not track:
        track = (STD["LIGHT_W"] - 0.03 - gap - w) if dual else STD["LIGHT_TRACK"] - 0.04
    return track, gap, track + gap + w


@part("Axle.Light", show=[{}, dict(drive=False, steer=True, steer_angle=20.0), dict(dual=True)])
def axle_light(b, track=0.0, drive=True, steer=False, steer_angle=0.0, dual=False,
               d=STD["LIGHT_TIRE_D"], w=STD["LIGHT_TIRE_W"]):
    """Van / pickup axle with LIGHT_* tyres.
        rear live axle   drive=True, steer=False   (default: tube + small diff, leaf-spring seats)
        front axle       steer=True                (cross-member, lower wishbones, strut towers, tie rod)
        dead beam axle   drive=False, steer=False
        dually rear      dual=True                 (chassis-cab / 3.5-7 t box van; not with steer)
    ORIGIN: axle centre on the vehicle centreline; mount at z = d/2 (STD LIGHT_AXLE_Z).
    Extent: x,z +-d/2 (front strut towers rise to z = +0.50); overall width over tyres 1.88 (single) /
            1.92 (dual) by default, inside STD LIGHT_W 1.95.
    Params: track = centre-to-centre of the tyres, or of the dual pairs (0 -> 1.64 single = STD LIGHT_TRACK
            - 0.04, 1.41 dual; see wheels.light_axle_layout()); steer_angle degrees (+ = left; wheels and
            brake discs hang on pivot empties 'knuckle_l' / 'knuckle_r'); d, w tyre size.
    Sockets: spring_l / spring_r (rear: leaf seats y <= 0.52; front: strut tops), wheel_l / wheel_r
             (outermost wheel centres, steered position), input (drive only), ground."""
    if steer:
        dual = False
    track, gap, overall = light_axle_layout(dual, track, w)
    R = d / 2
    y_in = track / 2 - gap / 2 - w / 2
    yo = track / 2 + gap / 2
    wh = wheel_road(d=d, w=w, rim=round(d * _RIM_LIGHT, 3), style="car")
    m = b.buf()
    wl = {"l": (0, yo, 0), "r": (0, -yo, 0)}
    if steer:
        # subframe cross-member, lower wishbones, struts leaning inboard, cross brace between the towers
        m.box((0.16, 2 * (y_in - 0.30), 0.09), at=(0.02, 0, -0.10), mat="body")
        st = y_in - 0.10
        kp = y_in - 0.04
        off = yo - kp
        ends = []
        for sy, s in ((1, "l"), (-1, "r")):
            m.beam((0.14, sy * (y_in - 0.34), -0.10), (0, sy * kp, -0.12), 0.05, 0.04, mat="metal")
            m.beam((-0.14, sy * (y_in - 0.34), -0.10), (0, sy * kp, -0.12), 0.05, 0.04, mat="metal")
            m.tube((0, sy * (y_in - 0.05), -0.05), (0, sy * (st - 0.08), 0.50), 0.045, mat="metal", segs=6)
            m.cyl(0.075, 0.18, axis='Z', at=(0, sy * (st - 0.065), 0.39), mat="dark", segs=8)   # coil
            piv = b.empty("knuckle_" + s, at=(0, sy * kp, 0), rot=(0, 0, steer_angle))
            n = b.buf()
            n.cyl(0.14, 0.035, axis='Y', at=(0, sy * 0.02, 0), mat="metal", segs=10)           # brake disc
            n.beam((0, 0, -0.04), (-0.15, sy * -0.02, -0.04), 0.035, 0.03, mat="metal")        # steering arm
            b.commit("knuckle_mesh_" + s, n, parent=piv)
            b.add(wh, at=(0, sy * off, 0), rot=(0, 0, 0 if sy > 0 else 180), name="wheel_" + s, parent=piv)
            ex, ey = _rot(-0.15, sy * -0.02, steer_angle)
            ends.append((ex, sy * kp + ey, -0.04))
            wx, wy = _rot(0, sy * off, steer_angle)
            wl[s] = (wx, sy * kp + wy, 0)
        m.tube(ends[0], ends[1], 0.018, mat="metal", segs=6)                                    # tie rod
        if drive:
            _pumpkin(m, 0.10, at=(0, 0, -0.02), segs=8)
            m.tube((0, -y_in, 0), (0, y_in, 0), 0.025, mat="metal", segs=6)
        spring = (0, st - 0.08, 0.50)
    else:
        if drive:
            _pumpkin(m, 0.12, segs=8)
            _arms(m, 0.12, 0.042, y_in + 0.02, segs=8, y_taper=0.28, cap=False)
        else:
            m.tube((0, -y_in - 0.02, 0), (0, y_in + 0.02, 0), 0.042, mat="body", segs=8)
        sp = min(0.52, y_in - 0.12)
        for sy in (-1, 1):
            m.box((0.14, 0.08, 0.035), at=(0, sy * sp, 0.055), mat="metal")
            m.lathe([(0.15, sy * (y_in + 0.05)), (0.15, sy * (y_in - 0.04)), (0, sy * (y_in - 0.04))],
                    axis='Y', mat="metal", segs=8, caps=False)                                 # drum
        spring = (0, sp, 0.075)
        for sy, rz, s in ((1, 0.0, "l"), (-1, 180.0, "r")):
            b.add(wh, at=(0, sy * yo, 0), rot=(0, 0, rz), name=("wheel_outer_" if dual else "wheel_") + s)
            if dual:
                b.add(wh, at=(0, sy * (yo - gap), 0), rot=(0, 0, rz + 180.0), name="wheel_inner_" + s)
    b.commit("beam", m)
    b.socket("spring_l", at=spring)
    b.socket("spring_r", at=(spring[0], -spring[1], spring[2]))
    b.socket("wheel_l", at=wl["l"])
    b.socket("wheel_r", at=wl["r"])
    b.socket("ground", at=(0, 0, -R))
    if drive:
        b.socket("input", at=(0.12 * 1.75 if not steer else 0.175, 0, 0 if not steer else -0.02))


# ----------------------------------------------------------------------------------------------
# earthmover axle (wheel loader, ADT, grader, straddle carrier)
# ----------------------------------------------------------------------------------------------
@part("Axle.EM", show=[{}, dict(track=2.7, d=1.75, w=0.65)])
def axle_em(b, track=2.3, d=STD["EM_TIRE_D"], w=STD["EM_TIRE_W"]):
    """Rigid planetary drive axle with earthmover tyres (wheel loader, articulated dump truck, grader,
    straddle carrier).  Heavy trumpet housing, central differential bowl, planetary hubs in the wheels.
    ORIGIN: axle centre on the vehicle centreline; mount at z = d/2.
    Extent: x,z +-d/2; overall width over tyres = track + w (3.05 by default; CAT 966-980 class.  An ADT
            uses track ~2.7 with 1.75 x 0.65 tyres).  Ground clearance under the bowl 0.50 (k = d/1.9).
    Params: track tyre centre-to-centre, d, w tyre size.
    Sockets: mount_l / mount_r (flat pads on top of the housing at y = +-0.25*track, z = 0.35 k), top
             (bowl top centre z = 0.45 k, for an oscillation trunnion), input (pinion flange, +X),
             wheel_l / wheel_r, ground.
    For single wheels on their own stub hubs see P.Hub.EM."""
    k = d / STD["EM_TIRE_D"]
    R = d / 2
    y_in = track / 2 - w / 2
    rp = 0.45 * k
    rt = 0.20 * k
    m = b.buf()
    _pumpkin(m, rp, segs=12)
    _arms(m, rp, rt, y_in + 0.05, segs=12, y_taper=min(1.7 * rp, y_in - 0.12))
    my = 0.25 * track
    pad_z = rp * 0.72
    for sy in (-1, 1):
        m.cyl(0.33 * k, 0.07, axis='Y', at=(0, sy * (y_in - 0.035), 0), mat="metal", segs=12)   # hub flange
        m.box((0.44 * k, 0.30 * k, 0.06), at=(0, sy * my, pad_z), mat="metal")
        m.box((0.30 * k, 0.24 * k, pad_z), at=(0, sy * my, pad_z / 2), mat="body")
    b.commit("housing", m)
    wh = wheel_em(d=d, w=w)
    b.add(wh, at=(0, track / 2, 0), name="wheel_l")
    b.add(wh, at=(0, -track / 2, 0), rot=(0, 0, 180), name="wheel_r")
    b.socket("mount_l", at=(0, my, pad_z + 0.03))
    b.socket("mount_r", at=(0, -my, pad_z + 0.03))
    b.socket("top", at=(0, 0, rp))
    b.socket("input", at=(rp * 1.75, 0, 0))
    b.socket("wheel_l", at=(0, track / 2, 0))
    b.socket("wheel_r", at=(0, -track / 2, 0))
    b.socket("ground", at=(0, 0, -R))


# ----------------------------------------------------------------------------------------------
# mining haul truck axles
# ----------------------------------------------------------------------------------------------
def haul_axle_layout(d=STD["HAUL_TIRE_D"], w=STD["HAUL_TIRE_W"], track=0.0, rear=False):
    """(track, dual gap, overall width).  Front: track = tyre centre-to-centre (5.63 for a CAT 793).
    Rear: track = centre-to-centre of the dual PAIRS (4.96), gap = dual spacing (1.4 w)."""
    k = d / 3.6
    if rear:
        gap = 1.40 * w
        track = track or round(4.96 * k, 2)
        return track, gap, track + gap + w
    track = track or round(5.63 * k, 2)
    return track, 0.0, track + w


@part("Axle.Haul.Front", show=[{}, dict(d=2.7, w=0.8, steer_angle=20.0), dict(crossmember=False)])
def axle_haul_front(b, track=0.0, d=STD["HAUL_TIRE_D"], w=STD["HAUL_TIRE_W"], steer_angle=0.0,
                    crossmember=True):
    """Front running gear of a rigid mining haul truck (CAT 793 class by default; d=2.7, w=0.8 gives a
    100 t / CAT 777 class): two single wheels, each on a spindle carried by a near-vertical
    oil-pneumatic suspension strut that doubles as the kingpin, steering arms, tie rod and two steering
    rams; by default also the frame cross-beam the two struts bolt to, with the steering-ram bracket
    hanging from it, so that the part is one connected unit.
    ORIGIN: on the vehicle centreline at wheel-centre height, on the wheel axis; mount at z = d/2.
    Extent: overall width = track + w (6.73 for the 793 class: real haul trucks have the front tyres
            in line with the gap of the rear duals, NOT as wide as the rear); struts rise to z = +0.56 d
            (2.02; 3.82 above ground).  k = d/3.6.
    Params: track tyre centre-to-centre (0 -> 5.63 k); d, w tyre size; steer_angle deg (+ = left; wheels
            and knuckles hang on pivot empties 'knuckle_l' / 'knuckle_r');
            crossmember=False omits the cross-beam and drop bracket (the struts, tie rod and rams then
            float: use it when the vehicle frame brings its own strut beam, e.g. P.Frame.Haul).
    Sockets: strut_l / strut_r (top of the strut barrels, y = +-1.78 k: bolt the frame here),
             beam (top centre of the cross-beam, (0, 0, 0.56 d - 0.12 k)), steer_centre (frame anchor of
             the steering rams), wheel_l / wheel_r (steered position), ground."""
    track, _, overall = haul_axle_layout(d, w, track, rear=False)
    k = d / 3.6
    R = d / 2
    off = w / 2 + 0.42 * k                 # kingpin -> wheel centre
    yk = track / 2 - off                   # strut / kingpin y
    top = 0.56 * d
    wh = wheel_em(d=d, w=w, style="planet")
    arm = (-0.75 * k, -0.10 * k)           # steering arm end in knuckle space (x back, y inboard for left)
    ends = []
    fixed = b.buf()
    for sy in (-1, 1):
        # fixed: strut barrel + frame bracket
        fixed.tube((0, sy * yk, 0.42 * k), (0, sy * (yk - 0.06 * k), top), 0.24 * k, mat="body", segs=10)
        fixed.box((0.70 * k, 0.50 * k, 0.55 * k), at=(0, sy * (yk - 0.22 * k), top - 0.40 * k), mat="body")
        # steered knuckle (own object under a pivot so it can be re-posed)
        piv = b.empty("knuckle_" + "lr"[sy < 0], at=(0, sy * yk, 0), rot=(0, 0, steer_angle))
        n = b.buf()
        n.tube((0, 0, -0.30 * k), (0, 0, 0.50 * k), 0.16 * k, mat="metal", segs=10)             # strut rod
        n.box((0.50 * k, 0.40 * k, 0.60 * k), at=(0, 0, -0.05 * k), mat="body")                 # knuckle
        n.cyl(0.34 * k, off - w * 0.36, axis='Y', at=(0, sy * (off - w * 0.36) / 2, 0), mat="body", segs=12)
        n.cyl(0.62 * k, 0.10 * k, axis='Y', at=(0, sy * (off - w * 0.42), 0), mat="metal", segs=14)  # brake
        n.beam((0, 0, -0.22 * k), (arm[0], sy * arm[1], -0.22 * k), 0.20 * k, 0.14 * k, mat="body")
        n.lathe([(0, -0.15 * k), (0.15 * k, -0.08 * k), (0.15 * k, 0.08 * k), (0, 0.15 * k)], axis='Z',
                at=(arm[0], sy * arm[1], -0.22 * k), mat="metal", segs=10)                      # ball joint
        b.commit("knuckle_mesh_" + "lr"[sy < 0], n, parent=piv)
        b.add(wh, at=(0, sy * off, 0), rot=(0, 0, 0 if sy > 0 else 180), name="wheel_" + "lr"[sy < 0],
              parent=piv)
        ends.append((arm[0] + 0.05 * k, sy * (yk + 0.12 * k), -0.22 * k))
    # tie rod and rams do not move: the ball joints of the steering arms slide along the rod, which is long enough
    # for them to stay on it up to 25 degrees of steering, and the rams push the rod well inboard of them
    fixed.tube(ends[0], ends[1], 0.09 * k, mat="metal", segs=8)
    anchor = (-0.30 * k, 0, 0.05 * k)
    for e, sy in zip(ends, (-1, 1)):
        fixed.ram((anchor[0], sy * 0.25 * k, anchor[2]), (e[0] + 0.02 * k, e[1] - sy * 0.72 * k, e[2] + 0.02 * k),
                  r=0.12 * k)
    bz = top - 0.42 * k                    # cross-beam centre height
    if crossmember:
        fixed.box((0.56 * k, 2 * (yk - 0.22 * k), 0.60 * k), at=(0, 0, bz), mat="body")
        # drop bracket (steering box mount) from the beam down to the ram anchor: wide at the top
        z0 = anchor[2] - 0.14 * k
        fixed.box((0.34 * k, 0.72 * k, bz - z0), at=(anchor[0] + 0.02 * k, 0, z0), origin='b', mat="body",
                  taper=(1.5, 1.7))
        b.socket("beam", at=(0, 0, bz + 0.30 * k))
    else:
        fixed.box((0.30 * k, 0.70 * k, 0.24 * k), at=anchor, mat="body")
    b.commit("struts", fixed)
    for sy, s in ((1, "l"), (-1, "r")):
        b.socket("strut_" + s, at=(0, sy * (yk - 0.06 * k), top))
        px, py = _rot(0, sy * off, steer_angle)
        b.socket("wheel_" + s, at=(px, sy * yk + py, 0))
    b.socket("steer_centre", at=anchor)
    b.socket("ground", at=(0, 0, -R))


@part("Axle.Haul.Rear", show=[{}, dict(d=2.7, w=0.8)])
def axle_haul_rear(b, track=0.0, d=STD["HAUL_TIRE_D"], w=STD["HAUL_TIRE_W"], a_frame=True):
    """Rear axle of a rigid mining haul truck (CAT 793 class by default; d=2.7, w=0.8 for a 100 t class):
    big cylindrical housing with differential bowl, dual wheels each side with final-drive hubs, and the
    A-frame (nose cone) that locates the axle to the truck frame.  ~3700 tris (mostly the four lugged tyres).
    ORIGIN: axle centre on the vehicle centreline; mount at z = d/2.
    Extent: overall width over tyres = track + 1.4 w + w (7.6 for the 793 class, 5.64 for d=2.7);
            A-frame reaches forward to x = +0.72 d.  k = d/3.6.
    Params: track = centre-to-centre of the dual pairs (0 -> 4.96 k); d, w tyre size;
            a_frame=False omits the A-frame.
    Sockets: pivot (A-frame nose ball joint; only with a_frame), strut_l / strut_r (rear suspension
             cylinder pins in the clevises on the back of the housing), top (bowl top centre, z = 0.85 k),
             wheel_l / wheel_r (outer wheel centres), ground."""
    track, gap, overall = haul_axle_layout(d, w, track, rear=True)
    k = d / 3.6
    R = d / 2
    y_in = track / 2 - gap / 2 - w / 2
    rp = 0.85 * k
    rt = 0.50 * k
    m = b.buf()
    _pumpkin(m, rp, nose=False, segs=12)
    yo = track / 2 + gap / 2
    _arms(m, rp, rt, yo, segs=12)
    sy_pin = 0.62 * y_in
    pin = (-rt - 0.14 * k, 0.24 * k)       # (x, z) of the strut pins
    for sy in (-1, 1):
        m.cyl(0.70 * k, 0.12 * k, axis='Y', at=(0, sy * (y_in - 0.06 * k), 0), mat="metal", segs=14)
        for dy in (-0.17 * k, 0.17 * k):   # clevis: two lug plates + pin
            m.extrude([(-0.30 * k, -0.05 * k), (pin[0] - 0.04 * k, pin[1] - 0.18 * k),
                       (pin[0] - 0.16 * k, pin[1] - 0.04 * k), (pin[0] - 0.10 * k, pin[1] + 0.14 * k),
                       (-0.30 * k, 0.42 * k)], 0.11 * k, plane='XZ', at=(0, sy * sy_pin + dy, 0), mat="body")
        m.cyl(0.09 * k, 0.50 * k, axis='Y', at=(pin[0], sy * sy_pin, pin[1]), mat="metal", segs=8)
    nose = (0.72 * d, 0, 0.10 * k)
    if a_frame:
        for sy in (-1, 1):
            m.beam((rt * 0.5, sy * (y_in - 0.25 * k), 0), nose, 0.26 * k, 0.34 * k, mat="body")
        m.cyl(0.22 * k, 0.5 * k, axis='Y', at=nose, mat="metal", segs=10)
        m.box((0.24 * k, 1.1 * y_in, 0.30 * k), at=(rp + 0.45 * k, 0, 0.02 * k), mat="body")
    b.commit("housing", m)
    wo = wheel_em(d=d, w=w, style="final")
    wi = wheel_em(d=d, w=w, style="inner")
    for sy, rz, s in ((1, 0, "l"), (-1, 180, "r")):
        b.add(wo, at=(0, sy * yo, 0), rot=(0, 0, rz), name="wheel_outer_" + s)
        b.add(wi, at=(0, sy * (track / 2 - gap / 2), 0), rot=(0, 0, rz + 180), name="wheel_inner_" + s)
        b.socket("strut_" + s, at=(pin[0], sy * sy_pin, pin[1]))
        b.socket("wheel_" + s, at=(0, sy * yo, 0))
    if a_frame:
        b.socket("pivot", at=nose)
    b.socket("top", at=(0, 0, rp))
    b.socket("ground", at=(0, 0, -R))


# ----------------------------------------------------------------------------------------------
# SPMT pendulum axle unit
# ----------------------------------------------------------------------------------------------
SPMT_DROP = STD["SPMT_DECK_Z"] - 0.35        # top mount -> ground with a 0.35 m deep platform edge
SPMT_UNIT_Y = 0.725                          # lateral position of the two units of one axle line
SPMT_TRAIL = 0.08                            # axle centre behind the slew axis
_SPMT_RING = 0.10                            # slew ring stack height (fixed + rotating half)
_SPMT_ARM = 0.50                             # swing arm length, pivot -> axle
_SPMT_PIVOT_Z = -0.55                        # swing arm pivot below the mount face


def spmt_drop_range(d=STD["SPMT_TIRE_D"]):
    """(min, max) ride height 'drop' (mount face -> ground) that P.Axle.SPMT can build: (0.90, 1.41) for
    the standard tyre.  min: tyres 2 cm under the slew ring; max: swing arm 70 deg down (0.94 arm lengths below its pivot)."""
    return d + _SPMT_RING + 0.02, d / 2 - _SPMT_PIVOT_Z + 0.94 * _SPMT_ARM


@part("Axle.SPMT", show=[{}, dict(drop=0.90), dict(steer_angle=35.0, drop=1.40)])
def axle_spmt(b, drop=SPMT_DROP, steer_angle=0.0, d=STD["SPMT_TIRE_D"], w=STD["SPMT_TIRE_W"]):
    """One pendulum axle unit of a self-propelled modular transporter: slewing ring bolted under the
    platform, forked bogie post, swing arm, hydraulic suspension ram and a short axle with two tyres
    sitting (almost) under the slew axis.  An SPMT axle LINE is two units side by side at y = +-0.725
    (wheels.SPMT_UNIT_Y), lines repeat every STD SPMT_AXLE_SPACING (1.4 m).
    ORIGIN: centre of the slew ring's TOP face = the pad on the underside of the platform; the unit hangs
            below, the swing-arm pivot leads (+X) and the axle trails 0.08 behind the slew axis.
    Extent: tyres touch the ground at z = -drop.  Unit width 0.74 (y +-0.37), slew ring dia 0.70.
            x from -0.47 (tyres) to +0.52 at most (post nose, at the lowest ride height); swept radius
            when slewing 0.60 (tyres alone reach 0.47 sideways at 90 deg crab).
    Params: drop = ride height, mount face -> ground.  Default 1.15 = STD SPMT_DECK_Z - 0.35 (platform 0.35
            deep at the pad); use drop=0.90 for a 0.60 deep pad (P.Platform.SPMT sockets).  Valid range
            wheels.spmt_drop_range() = 0.90 .. 1.41; outside it the nearest limit is built, a 'MVK: WARN'
            line is printed and the 'ground' socket tells the drop actually built;
            steer_angle degrees about the slew axis (+ = left; real units slew +-130 deg; everything
            below the fixed ring hangs on the pivot empty 'slew'); d, w tyre size.
    Sockets: mount (= origin), ground (0, 0, -drop as built), axle (axle centre, at the steered
             position)."""
    R = d / 2
    lo, hi = spmt_drop_range(d)
    if drop < lo - 1e-6 or drop > hi + 1e-6:
        _warn("P.Axle.SPMT drop %.3f outside %.2f..%.2f, building the nearest limit" % (drop, lo, hi))
    drop = max(lo, min(drop, hi))
    m = b.buf()
    m.cyl(0.35, 0.05, axis='Z', at=(0, 0, -0.025), mat="metal", segs=14)       # slew ring (fixed half)
    b.commit("turntable", m)
    piv = b.empty("slew", at=(0, 0, 0), rot=(0, 0, steer_angle))
    az = -(drop - R)                        # axle centre z
    L = _SPMT_ARM
    pz = _SPMT_PIVOT_Z
    dz = az - pz
    dx = (L * L - dz * dz) ** 0.5
    axx = -SPMT_TRAIL
    px = axx + dx                           # arm pivot ahead of the slew axis
    zr = -_SPMT_RING
    n = b.buf()
    n.cyl(0.33, 0.05, axis='Z', at=(0, 0, -0.075), mat="body", segs=14)        # rotating half of the ring
    # forked post (fits between the tyres): from under the ring forward / down to the arm pivot
    n.extrude([(-0.24, zr), (0.30, zr), (px + 0.10, pz + 0.10), (px + 0.10, pz - 0.11),
               (px - 0.11, pz - 0.11), (px - 0.30, zr - 0.16), (-0.24, zr - 0.12)], 0.22, plane='XZ',
              mat="body")
    n.cyl(0.08, 0.30, axis='Y', at=(px, 0, pz), mat="metal", segs=8)           # arm pivot pin
    # swing arm (two cheek plates merge into one heavy box beam at this fidelity)
    n.beam((px, 0, pz), (axx, 0, az), 0.24, 0.20, mat="body", up=(0, 1, 0))
    n.cyl(0.12, 0.23, axis='Y', at=(axx, 0, az), mat="body", segs=10)          # axle hub carrier
    n.tube((axx, -0.20, az), (axx, 0.20, az), 0.05, mat="metal", segs=8)       # axle
    # suspension ram from the back of the post down to the arm near the axle
    fx = px + (axx - px) * 0.82
    fz = pz + (az - pz) * 0.82
    n.ram((-0.17, 0, zr - 0.07), (fx - 0.02, 0, fz + 0.09), r=0.07)
    b.commit("bogie", n, parent=piv)
    wh = wheel_road(d=d, w=w, rim=round(d * _RIM_SPMT, 3), style="car")
    yo = w / 2 + 0.12
    b.add(wh, at=(axx, yo, az), name="wheel_l", parent=piv)
    b.add(wh, at=(axx, -yo, az), rot=(0, 0, 180), name="wheel_r", parent=piv)
    b.socket("mount", at=(0, 0, 0))
    b.socket("ground", at=(0, 0, -drop))
    b.socket("axle", at=(axx, 0, az), parent=piv)


# ----------------------------------------------------------------------------------------------
# mudguards
# ----------------------------------------------------------------------------------------------
_GUARD_T = 0.025


def mudguard_top_z(d=STD["ROAD_TIRE_D"], clearance=0.06, top_z=0.0):
    """Height ABOVE GROUND of the top of a P.Mudguard.Truck over tyres of diameter d (axle at d/2):
    1.125 by default.  Anything full-width over the wheels (body floor, sub-frame) must sit above this."""
    top = d / 2 + clearance + _GUARD_T
    if top_z:
        top = min(top, max(top_z, d / 2 + 0.01 + _GUARD_T))
    return d / 2 + top


@part("Mudguard.Truck", show=[{}, dict(tandem=True), dict(dual=False, side="left"),
                              dict(tandem=True, top_z=0.58, flap=False)])
def mudguard_truck(b, tandem=False, dual=True, side="both", track=0.0, spacing=STD["TANDEM_SPACING"],
                   d=STD["ROAD_TIRE_D"], w=STD["ROAD_TIRE_W"], clearance=0.06, flap=True, top_z=0.0):
    """Thin sheet mudguards over truck / trailer tyres, on tubular stays that run from the frame rail to the
    outer edge under the guard, with a rubber mud flap hanging from the rear edge.
    Single axle: round guard from 15 deg above horizontal at the front to axle height at the rear.
    tandem=True: one long guard over both axles (quarter-round ends, flat top).
    Matches P.Axle.Truck with the same dual / track / d / w arguments.
    ORIGIN: on the vehicle centreline at axle-centre height - the SAME origin as the axle it covers
            (tandem: midway between the two axles).  Just b.add() it where the axle (pair) is.
    Extent: guard width = width of the tyre (pair) + 0.04, outer edge flush with the tyre sidewall
            (y = +-1.25 dual default); top at z = d/2 + clearance + 0.025 = +0.605, i.e. 1.125 ABOVE
            GROUND for the standard tyre (wheels.mudguard_top_z()) - that is above STD FRAME_TOP 1.02
            (the bare tyre top is already 1.04), so a full-width body floor over the wheels needs to be
            at >= 1.13, or use top_z; x +-(d/2 + clearance) (+ spacing/2 for tandem); flap down to
            0.20 above ground.
    Params: tandem; dual (wide guard) ; side 'both' | 'left' | 'right'; track as P.Axle.Truck
            (0 -> same default); spacing = tandem axle spacing; d, w tyre size; clearance tyre -> guard;
            flap (mud flap at the rear edge); top_z > 0 cuts the crown off flat at that height above the
            axle centre (min d/2 + 0.035) to tuck the guard under a low body.
    Sockets: top_l / top_r (top centre of each guard: lamp bars, body brackets)."""
    track, gap, overall = truck_axle_layout(dual, track, w)
    R = d / 2 + clearance
    t = _GUARD_T
    top = mudguard_top_z(d, clearance, top_z) - d / 2
    gw = gap + w + 0.04
    yc = track / 2
    hs = spacing / 2 if tandem else 0.0
    a_front = 10.0 if tandem else 15.0

    def ring(r, ztop):
        n = 4
        pts = [(x + hs, z) for x, z in _arc(r, a_front, 90.0, n)]
        rear = [(x - hs, z) for x, z in _arc(r, 90.0, 180.0, n)]
        pts += rear if tandem else rear[1:]
        return [(x, min(z, ztop)) for x, z in pts]
    prof = ring(R, top) + list(reversed(ring(R - t, top - t)))
    m = b.buf()
    sides = [s for s, nm in ((1, "left"), (-1, "right")) if side in ("both", nm)]
    for sy in sides:
        m.extrude(prof, gw, plane='XZ', at=(0, sy * yc, 0), mat="body")
        # stays: tubes under the guard from the frame rail to the outer edge
        y_out = sy * (yc + gw / 2 - 0.03)
        y_fr = sy * (STD["FRAME_W"] / 2)
        xs = ([-hs - R * 0.60, hs + R * 0.60] if tandem else [-R * 0.62, R * 0.62])
        for x in xs:
            z = min(((R - t) ** 2 - (abs(x) - hs) ** 2) ** 0.5, top - t) - 0.018
            m.tube((x, y_out, z), (x, y_fr, z), 0.018, mat="metal", segs=6)
        if flap:
            fh = d / 2 - 0.20
            m.box((0.02, gw - 0.03, fh), at=(-hs - R + t / 2, sy * yc, -fh / 2), mat="dark")
        b.socket("top_" + ("l" if sy > 0 else "r"), at=(0, sy * yc, top))
    b.commit("guard", m)
