"""Wheeled mining / earthmoving machines and the surface miner (open-cut mine scenario).

  V.HaulTruck               ultra-class rigid haul truck (CAT 793F) / 100 t class (CAT 777)
  V.Loader.Wheel            large (CAT 992) / medium (CAT 966) articulated wheel loader
  V.DumpTruck.Articulated   40 t 6x6 ADT (CAT 745 / Volvo A45)
  V.SurfaceMiner            Wirtgen 4200 SM class continuous surface miner
  V.Grader                  motor grader (CAT 16 / 24 class)
  V.Dozer.Wheel             wheel dozer (CAT 834 / 844 class) on the wheel-loader frames
  V.Drill.Blasthole         crawler blast-hole drill rig

All vehicles: ORIGIN on the ground at the vehicle centre (x, y), +X front, +Y left, +Z up.
They are almost entirely collection instances of P.* / A.* kit items; dimensions are taken from the
parts' sockets so the vehicles follow when a part changes.
"""
from math import cos, radians, degrees
from random import Random
from mathutils import Vector, Matrix
from mvk.core import vehicle, assembly, STD, sock, sockets, dims, coll_bounds, xform, local_matrix
from mvk.parts.chassis import frame_haul
from mvk.parts.structures import ladder
from mvk.parts.wheels import axle_haul_front, axle_haul_rear, axle_em, hub_em
from mvk.parts.cabs import cab_haul, cab_operator
from mvk.parts.bodies import body_dump_rock, body_dump_adt


def _ram(b, name, p0, p1, r, lengths, on0, on1, ys=(0.0,), sleeve=False, mat="body"):
    """Hydraulic cylinder from pin p0 on object `on0` to pin p1 on `on1` (item space), as parts that slide in each
    other and stay aimed at each other's pin.  `lengths` samples the pin distance over the working range; ys = lateral
    positions (a pair moves as one).  sleeve = telescopic, for a stroke longer than the ram: the middle stage is
    stretched, which does not show."""
    lo, hi = min(lengths), max(lengths)
    barrel = 0.92 * lo
    rod = 0.95 * lo if sleeve else min(hi - barrel + 0.08 * lo, 0.97 * lo)
    mb, mr, ms = b.buf(), b.buf(), b.buf()
    for y in ys:
        mb.tube((0, y, 0), (barrel, y, 0), r, mat=mat)
        mb.tube((barrel - 0.08, y, 0), (barrel, y, 0), r * 1.15, mat="metal")
        mr.tube((0, y, 0), (rod, y, 0), r * (0.7 if sleeve else 0.55), mat="metal")
        ms.tube((0, y, 0), (1 - 0.85 * lo / hi, y, 0), r * 0.86, mat="metal")
        for m in (mb, mr):
            m.cyl(r * 1.25, r * 1.7, axis='Y', at=(0, y, 0), segs=8, mat="metal")
    b.aimed(name + "_barrel", mb, p0, p1, name + "_rod", parent=on0)
    if sleeve:
        b.aimed(name + "_sleeve", ms, p0, p1, name + "_rod", parent=on0, stretch=True)
    b.aimed(name + "_rod", mr, p1, p0, name + "_barrel", parent=on1)


def _sweep(p, q, pivot, axis, a0, a1, n=9):
    """Distances from fixed point p to point q as q turns about `pivot` from a0 to a1 degrees (rotation axis 'Y' | 'Z')."""
    p, q, c = Vector(p), Vector(q), Vector(pivot)
    return [(c + Matrix.Rotation(radians(a0 + (a1 - a0) * i / (n - 1)), 3, axis) @ (q - c) - p).length for i in range(n)]


def _exhaust(b, at, parent, rate=0.3):
    b.rig(b.empty("smoke", at=at, parent=parent), name="smoke", rate=rate)


def _roof(b, at, parent):
    """White sun shield on the roof of a P.Cab.Operator(style='loader') standing at `at`."""
    m = b.buf()
    m.box((1.7, 1.34, 0.06), at=(-0.04, 0, 2.29), origin='b', mat="white", taper=(0.97, 0.96))
    b.commit("sun_roof", m, at=at, parent=parent)


def _lerp(pts, x):
    """Piecewise linear through pts [(x, y), ...] (x ascending), held at the ends."""
    for (xa, ya), (xb, yb) in zip(pts[:-1], pts[1:]):
        if x < xb:
            return ya + (yb - ya) * max(0.0, (x - xa) / (xb - xa))
    return pts[-1][1]


def _tray_heap(b, st, wb, wt, s, load, vee, x_toe, crown, seed, scale, parent):
    """Load that fills a dump tray from wall to wall, crowned above the rails and running out to the floor at x_toe, with
    a few boulders on top.  st, wb, wt, vee as in bodies._tray; s = the body's scale."""
    rnd = Random(seed)
    floor, rail = [(q[0], q[1]) for q in st], [(q[2], q[3]) for q in st]
    xf, zf, xt, zt = st[-1]
    xs = [x_toe + (xf + 0.45 * (xt - xf) - x_toe) * i / 7 for i in range(8)] + [None]
    ys = [-1, -0.8, -0.52, -0.2, 0.12, 0.45, 0.77, 1]

    def half(z, x):
        zb, zr = _lerp(floor, x), _lerp(rail, x)
        return (wb + (wt - wb) * max(0.0, min(1.0, (z - zb) / (zr - zb)))) / 2 - 0.09 * s
    rings, tops = [], []
    for i, x in enumerate(xs):
        xx = xt if x is None else x
        t = min(1.0, i / 4.5)
        t = t * t * (3 - 2 * t)
        zb = _lerp(floor, xx)
        edge = zb - 0.06 * s + (zb + (_lerp(rail, xx) - 0.3 * s - zb) * (0.5 + 0.5 * load) - zb) * t
        c = crown * load * t * (0.22 if x is None else 0.62 if i == 7 else 1.0)
        ring = []
        for y in ys:
            z = edge + c * (1 - abs(y) ** 1.7) - vee * (1 - abs(y)) * (1 - t)
            if abs(y) < 1 and 0 < i < 8:
                z += rnd.uniform(-0.09, 0.09) * s
            px = xf + (z - zf) / (zt - zf) * (xt - xf) - 0.08 * s if x is None else x
            ring.append((px, y * half(edge, xx), z))
        if 2 < i < 8:
            tops += ring[2:6]
        lo = max(zb - 0.08 * s, edge - 0.3 * s)
        rings.append(ring + [(ring[-1][0], ring[-1][1] * 0.97, lo - 0.01), (ring[0][0], ring[0][1] * 0.97, lo - 0.01)])
    m = b.buf()
    m.loft(rings, mat="cargo")
    for p in rnd.sample(tops, 10):
        r = rnd.uniform(0.3, 0.75) * s
        m.box((r * 1.3, r, r), at=(p[0], p[1], p[2] - 0.22 * r), rot=[rnd.uniform(0, 90) for _ in range(3)], mat="cargo", taper=(0.7, 0.6))
    out = b.buf()
    out.merge(m, scale=scale)
    b.rig(b.commit("heap", out, parent=parent), name="heap")


# ----------------------------------------------------------------------------------------------
# V.HaulTruck
# ----------------------------------------------------------------------------------------------
HAUL_TILT = 50.0
HAUL_SIZES = {
    # k = uniform scale of the 793-class frame / axles / body, body width before scaling, frame deck_z
    # before scaling, cab scale, canopy_rise
    "793": dict(k=1.0, body_w=7.6, deck_z=4.3, cab_k=1.0, canopy_rise=0.5),
    "777": dict(k=0.75, body_w=8.6, deck_z=3.85, cab_k=0.86, canopy_rise=0.5),
}


@vehicle("HaulTruck", show=[dict(load=1.0), dict(tilt=45.0, steer=20.0), dict(size="777", load=0.8),
                             dict(size="777", body="water")])
def haul_truck(b, size="793", tilt=0.0, load=0.0, steer=0.0, body="rock"):
    """Rigid mining haul truck.  size '793' = ultra-class 230 t truck (CAT 793F: 13.8 L x 7.6 W x 6.8 H
    over the canopy, wheelbase 5.9, tyres 3.6 m); size '777' = 100 t class (CAT 777: 10.4 L x 6.45 W x
    5.2 H, wheelbase 4.4, tyres 2.7 m), built from the same parts instanced at 0.75 scale with a wider
    body, a lower deck and a (nearly) full-size cab.
    Reuses P.Frame.Haul + P.Axle.Haul.Front (crossmember=False: the frame has its own strut beam) +
    P.Axle.Haul.Rear (A-frame nose on the frame's pivot tube) + P.Cab.Haul + P.Body.Dump.Rock (hinged
    on the frame 'hinge' socket; its hoist rams land on the frame's hoist brackets); the load is glue.  body='water' = water truck: a tank instead of the dump body.
    ORIGIN: ground, centre of the overall length (body lowered), centreline.
    Params: size '793' | '777'; tilt 0..50 deg body raise; load 0..1 heaped rock (0 = empty; rides with
    the body); steer front wheel angle in degrees (+ = left).
    SOCKETS: load (tray floor centre, tilts with the body), canopy (canopy tip, tilts), hinge (body pivot),
    cab_roof, axle_front, axle_rear (axle centres), tail (ground point under the dump lip, where a
    hopper edge / spoil heap goes), front (bumper face centre at ground level).
    RIG: tilt (body, 0..50), heap, smoke; telescopic hoists follow.  body='water': cannon (yaw), spray, spray2 (tail bar),
    spray3 (cannon) and no tilt, load, canopy or hinge."""
    size = str(size)
    if size not in HAUL_SIZES:
        raise ValueError(f"V.HaulTruck size must be one of {sorted(HAUL_SIZES)}")
    c = HAUL_SIZES[size]
    k = c["k"]
    tilt = max(0.0, min(HAUL_TILT, tilt))
    load = max(0.0, min(1.0, load))
    fr = frame_haul(deck_z=c["deck_z"])
    blen = 12.8
    if body not in ("rock", "water"):
        raise ValueError("V.HaulTruck body must be 'rock' or 'water'")
    water = body == "water"
    body = body_dump_rock(length=blen, width=c["body_w"], rams=False, canopy_rise=c["canopy_rise"])
    hinge = sock(fr, "hinge")
    x_front = coll_bounds(fr)[1].x
    x_tail = -8.05 if water else hinge.x + coll_bounds(body)[0].x
    x0 = -(x_front + x_tail) / 2          # frame origin (front axle) -> vehicle centre

    def P(v):                              # frame space -> vehicle space
        return ((v[0] + x0) * k, v[1] * k, v[2] * k)
    b.add(fr, at=P((0, 0, 0)), scale=k)
    b.add(axle_haul_front(crossmember=False, steer_angle=steer), at=P(sock(fr, "axle_front")), scale=k)
    b.add(axle_haul_rear(), at=P(sock(fr, "axle_rear")), scale=k)
    b.add(cab_haul(), at=P(sock(fr, "cab")), scale=c["cab_k"])
    m, dz = b.buf(), c["deck_z"]                                # second colour, lamp faces, exhaust: frame space
    m.box((0.05, 3.7, 0.34), at=(3.01, 0, 1.6), mat="trim")
    for sy in (1, -1):
        m.box((0.04, 0.4, 0.2), at=(3.055, sy * 2.3, 1.6), mat="lens")
        m.box((3.0, 0.05, 0.2), at=(1.49, sy * 3.5, dz - 0.07), mat="trim")
    m.tube((-2.4, -1.0, 2.5), (-2.4, -3.0, 2.5), 0.16, mat="metal")
    out = b.buf()
    out.merge(m, at=P((0, 0, 0)), scale=k)
    b.commit("details", out)
    _exhaust(b, P((-2.4, -3.2, 2.5)), None, rate=0.5)
    b.socket("cab_roof", at=Vector(P(sock(fr, "cab"))) + sock(cab_haul(), "roof") * c["cab_k"])
    b.socket("axle_front", at=P(sock(fr, "axle_front")))
    b.socket("axle_rear", at=P(sock(fr, "axle_rear")))
    b.socket("tail", at=((x_tail + x0) * k, 0, 0), rot=(0, 0, 180))
    b.socket("front", at=((x_front + x0) * k, 0, 0))
    if water:
        return _water_tank(b, P, k)
    piv = Vector(P(hinge))
    tip = b.joint("tilt", "pitch", at=piv, rot=(0, -tilt, 0), min=0, max=HAUL_TILT, rate=6)
    b.add(body, scale=k, parent=tip)
    s, W = blen / 11.3, c["body_w"]
    rail = [(-2.9 * s, 2.35 * s), (0.2 * s, 2.75 * s), (6.0 * s, 2.75 * s)]
    m = b.buf()
    for sy in (1, -1):
        for (xa, za), (xb, zb) in zip(rail[:-1], rail[1:]):
            m.beam((xa, sy * W / 2, za), (xb, sy * W / 2, zb), 0.05, 0.17 * s, mat="trim")
    lip = sock(body, "canopy")
    m.box((0.06, W - 0.1, 0.24 * s), at=(lip.x, 0, lip.z - 0.02), mat="trim")
    out = b.buf()
    out.merge(m, scale=k)
    b.commit("stripes", out, parent=tip)
    if load > 0:
        st = [(-2.9 * s, 1.85 * s, -2.9 * s, 2.5 * s), (0.9 * s, 0.95 * s, 0.2 * s, 2.9 * s), (5.0 * s, 0.3 * s, 6.3 * s, 2.9 * s)]
        _tray_heap(b, st, 0.84 * W, W - 0.48 * s, s, load, 0.2 * s, -1.9 * s, 0.21 * W, 1, k, tip)
    p0, lug = Vector(P(sock(fr, "hoist_l"))), sock(body, "hoist_l") * k
    y, p0.y = p0.y, 0.0
    q = Vector((lug.x, 0, lug.z))
    _ram(b, "hoist", p0, local_matrix(tip) @ q, 0.18 * k, _sweep(p0, piv + q, piv, 'Y', 0, -HAUL_TILT), None, tip,
         ys=(-y, y), sleeve=True, mat="metal")
    # sockets
    for nm in ("load", "canopy", "hinge"):
        b.socket(nm, at=sock(body, nm) * k, parent=tip)


def _water_tank(b, P, k):
    """Water tank of V.HaulTruck(body='water') on the frame rails, in frame space (P, k): keel between the wheels, wide upper
    part with a raked front, spray bar at the tail, water cannon on top."""
    sec = [(0.95, 2.72), (0.95, 3.35), (3.25, 4.0), (3.25, 5.45), (2.35, 6.1)]
    xr, z0, z1 = -7.6, 2.72, 6.1

    def ring(u, g=0.0):                                # u = 0 tail .. 1 front; g = how far outside the tank skin
        r = [(sy * (y + g), z + (g if z > 5 else -g)) for sy, pts in ((1, sec), (-1, sec[::-1])) for y, z in pts]
        return [(xr + u * (-1.4 + 1.3 * (z - z0) / (z1 - z0) - xr), y, z) for y, z in r]
    m = b.buf()
    m.loft([ring(0), ring(1)])
    for u in (0.02, 0.34, 0.66, 0.97):
        m.loft([ring(u - 0.012, 0.06), ring(u + 0.012, 0.06)], mat="trim")
    for sy in (1, -1):
        m.box((6.6, 0.05, 0.42), at=(-4.1, sy * 3.26, 4.72), mat="white")
        m.box((0.7, 0.7, 0.18), at=(-3.9 - sy * 1.6, 0, z1), origin='b', mat="metal")            # filler hatches
        m.handrail([(-7.3, sy * 1.5, z1), (-0.6, sy * 1.5, z1)], post_every=1.7)
        m.tube((xr + 0.1, sy * 0.7, 2.95), (-7.95, sy * 0.7, 2.3), 0.1, mat="metal")
        m.box((0.05, 0.34, 0.26), at=(xr - 0.03, sy * 2.8, 4.25), mat="red")
        for y in (0.8, 2.3):
            m.cyl(0.17, 0.2, axis='X', at=(-7.98, sy * y, 2.18), r2=0.08, segs=8, mat="accent")
    m.box((6.9, 1.1, 0.05), at=(-3.95, 0, z1), origin='b', mat="metal")
    m.tube((-7.95, -2.6, 2.3), (-7.95, 2.6, 2.3), 0.1, mat="metal")
    m.cyl(0.24, 0.5, axis='Z', at=(-0.95, 0, z1 + 0.2), mat="metal", segs=8)
    out = b.buf()
    out.merge(m, at=P((0, 0, 0)), scale=k)
    b.commit("tank", out)
    b.add(ladder(height=round((z1 - 2.9) * k, 2), cage=False), at=P((xr, -1.4, 2.9)), rot=(0, 0, 180), name="ladder")
    can = b.joint("cannon", "yaw", at=P((-0.95, 0, z1 + 0.45)), min=-170, max=170, rate=40)
    m = b.buf()
    m.cyl(0.2, 0.2, axis='Z', at=(0, 0, 0.05), mat="accent", segs=8)
    m.tube((-0.15, 0, 0.2), (0.95, 0, 0.55), 0.13, r2=0.08, mat="accent")
    b.commit("cannon", m, parent=can)
    b.rig(b.empty("spray3", at=(0.98, 0, 0.56), parent=can), name="spray3")
    for nm, sy in (("spray", 1), ("spray2", -1)):
        b.rig(b.empty(nm, at=P((-8.1, sy * 1.55, 2.15))), name=nm)


# ----------------------------------------------------------------------------------------------
# V.Loader.Wheel
# ----------------------------------------------------------------------------------------------
from mvk.parts.artic import frame_articulated_front, frame_articulated_rear, frame_adt_front, frame_adt_rear
from mvk.parts.implements import arm_loader, bucket_loader, bellcrank_loader
from mvk.assemblies.arms import arm_loader_assy, _LOADER_ENV, _LOADER_SWING, _rot, _circ, _ang, _s2

LOADER_SIZES = {
    # scale (arm = 3.2 * scale), tyre d / w, track, hitch -> axle, bucket width, rear overhang (x scale)
    "966": dict(scale=1.0, d=1.75, w=0.67, track=2.4, axle_x=1.65, bucket=3.2, overhang=1.9),     # 26.5R25
    "988": dict(scale=1.3, d=2.3, w=0.9, track=3.0, axle_x=2.2, bucket=4.0, overhang=2.2),
    "992": dict(scale=1.6, d=3.0, w=1.15, track=3.6, axle_x=2.95, bucket=4.8, overhang=2.2),
}
ARTIC_STEER_MAX = 37.0     # articulation limit of the loader frames (platform / fender clearance)


def _halves(b, x0, limit, steer, share=0.5):
    """(front, waist, bend) of an articulated machine: everything ahead of the hitch goes under `front`, the rest under
    the joint `waist` (+ = right turn).  Build it straight, then call bend() to steer: the front half takes `share`."""
    fe = b.empty("front", at=(x0, 0, 0))
    if steer:                                   # joints measure from the node above them, so a turned front must be one
        b.rig(fe, name="front")
    re = b.joint("waist", "yaw", parent=fe, min=-limit, max=limit, rate=20)

    def bend():
        fe.matrix_basis = xform((x0, 0, 0), (0, 0, steer * share))
        re.matrix_basis = xform((0, 0, 0), (0, 0, -steer))
    return fe, re, bend


def _steer_rams(b, fe, re, fr, rr, r, limit):
    """Steering cylinders across an articulation joint, from the rear frame's steer_l/r to the front frame's."""
    for sd in ("l", "r"):
        p0, p1 = sock(rr, "steer_" + sd), sock(fr, "steer_" + sd)
        _ram(b, "steer_" + sd, local_matrix(re) @ p0, local_matrix(fe) @ p1, r, _sweep(p1, p0, (0, 0, 0), 'Z', -limit, limit),
             re, fe, mat="metal")


def _loader_front(b, at, parent, width, length, posed, lift, load):
    """The Z-bar front of A.Arm.Loader made to move: joints `lift` (arm chord above horizontal) and `tilt` (bucket floor
    relative to the arm chord), with the bellcrank, tilt link and rams following.  `at` = arm pivot in item space;
    `posed` = the A.Arm.Loader in the wanted pose, which has settled what the linkage can reach."""
    s = length / 3.2
    sp = 1.2 * s
    ar, bk, ck = arm_loader(length=length, spacing=sp), bucket_loader(width=width, pin_spacing=sp, scale=s), bellcrank_loader(size=s)
    f_lift, f_tilt = (0.0, -0.85 * s), (0.15 * s, 0.10 * s)
    crank, link, lug, pin = _s2(ar, "crank"), _s2(bk, "link"), _s2(ar, "ram"), _s2(ar, "tip")
    lower = _ang(_s2(ck, "link"))
    rl, l3 = Vector(_s2(ck, "link")).length, 1.28 * s
    upper = _rot(_s2(ck, "ram"), -lower)                     # its upper pin, seen from pivot -> lower pin

    def knee(rel):                                           # lower bellcrank pin, in arm space
        u = _rot(link, rel)
        return _circ(crank, rl, (pin[0] + u[0], pin[1] + u[1]), l3, -1)

    def tilt_ram(a, rel):
        e = knee(rel)
        g = _rot(upper, _ang((e[0] - crank[0], e[1] - crank[1])))
        g = _rot((crank[0] + g[0], crank[1] + g[1]), a)
        return Vector((g[0] - f_tilt[0], g[1] - f_tilt[1])).length
    a0, a1 = _LOADER_SWING
    a = a0 + (a1 - a0) * max(0.0, min(1.0, lift))
    rel = -degrees(sockets(posed)["bucket_pin"].to_euler('XYZ').y) - a
    pv = b.empty("tower", at=local_matrix(parent).inverted() @ Vector(at), parent=parent)
    lf = b.joint("lift", "pitch", rot=(0, -a, 0), parent=pv, min=a0, max=a1, rate=14)
    tl = b.joint("tilt", "pitch", at=(pin[0], 0, pin[1]), rot=(0, -rel, 0), parent=lf, min=-81, max=80, rate=35)
    b.add(ar, name="arms", parent=lf)
    b.add(bk, name="bucket", parent=tl)
    b.rig(b.empty("tip", at=sock(bk, "tip"), parent=tl), name="tip")

    def W(ob, p):
        return local_matrix(ob) @ Vector((p[0], 0, p[1]))
    e = knee(rel)
    kn = b.empty("knee", at=(e[0], 0, e[1]), parent=lf)
    b.rig(kn, name="knee", circles=[["bellcrank", rl], ["link", l3]], side=-1)
    m = b.buf()
    m.cyl(0.10 * s, 0.44 * s, axis='Y', segs=8, mat="metal")
    bell = b.aimed("bellcrank", m, W(lf, crank), W(kn, (0, 0)), "knee", parent=lf)
    b.add(ck, rot=(0, lower, 0), name="crank", parent=bell)
    m = b.buf()
    m.beam((0, 0, 0), (l3, 0, 0), 0.14 * s, 0.10 * s, up=(0, 1, 0))
    b.aimed("link", m, W(tl, link), W(kn, (0, 0)), "knee", parent=tl)
    _ram(b, "tilt_ram", W(pv, f_tilt), W(bell, upper), 0.11 * s, [tilt_ram(a0 + (a1 - a0) * x, t - a0 - (a1 - a0) * x) for x, t in _LOADER_ENV],
         pv, bell)
    _ram(b, "lift_ram", W(pv, f_lift), W(lf, lug), 0.09 * s,
         _sweep((f_lift[0], 0, f_lift[1]), (lug[0], 0, lug[1]), (0, 0, 0), 'Y', -a0, -a1), pv, lf, ys=(-sp / 2, sp / 2))
    m = b.buf()
    m.cyl(0.165 * s, 0.286 * s, axis='Y', at=(f_tilt[0], 0, f_tilt[1]), segs=8, mat="dark")
    for sy in (-1, 1):
        m.cyl(0.135 * s, 0.234 * s, axis='Y', at=(0, sy * sp / 2, f_lift[1]), segs=8, mat="dark")
    b.commit("ram_lugs", m, parent=pv)
    if load > 0:                                             # struck level with the bucket's rim, crowned in the middle
        h, w2 = load * s, width / 2 - 0.03 * s

        def ring(y, k):
            return [(1.44 * s, y, -0.30 * s), (0.44 * s, y, -0.30 * s), (0.24 * s, y, -0.19 * s), (0.16 * s, y, 0.05 * s),
                    (0.17 * s, y, 0.5 * h), (0.30 * s, y, 0.84 * h), (0.52 * s, y, (0.98 + 0.12 * k) * h),
                    ((0.86 + 0.08 * k) * s, y, (0.66 + 0.24 * k) * h), ((1.16 + 0.08 * k) * s, y, (0.18 + 0.16 * k) * h)]
        m = b.buf()
        m.loft([ring(y * w2, k) for y, k in ((-1, 0), (-0.55, 0.8), (-0.1, 1), (0.4, 0.75), (1, 0))], mat="cargo")
        b.rig(b.commit("heap", m, parent=tl), name="heap")


@vehicle("Loader.Wheel", show=[dict(size="992", lift=0.2, tilt=40.0, steer=25.0), dict(size="966"),
                               dict(size="988", lift=1.0, tilt=-45.0)])
def loader_wheel(b, size="992", lift=0.0, tilt=0.0, steer=0.0, load=0.0):
    """Articulated wheel loader.  size '966' = medium (CAT 966: 9.1 L x 3.3 W x 3.55 H, 26.5R25 = 1.75 m
    tyres, 3.2 m bucket), '988' = large (12.3 L x 4.2 W x 4.2 H cab / 4.5 exhaust, 2.3 m tyres, 4.0 m
    bucket), '992' = mining loader (CAT 992: 15.6 L x 4.9 W x 5.6 H, 3.0 m tyres, 4.8 m bucket).
    Reuses P.Frame.Articulated.Front / .Rear + 2 x P.Axle.EM + P.Cab.Operator(style='loader') + the parts of
    A.Arm.Loader (their pivot on the tower's 'arm_pivot', cylinders landing on the frame brackets); rams and
    tilt link are glue.
    ORIGIN: ground, centre of the overall length (straight, bucket on the ground), centreline.
    Params: size; lift 0..1 and tilt (bucket floor angle, deg; + racked back, - dump) as A.Arm.Loader;
    steer = articulation angle in degrees (+-37, + = left turn; each half yaws by half of it); load 0..1 = bucket fill.
    SOCKETS: hitch (articulation axis on the ground), bucket (cutting edge centre), bucket_pin, cab_roof,
    rear (tow pin on the tail counterweight, rotated 180), axle_front, axle_rear.
    RIG: waist; lift = arm chord (-40 ground .. 36 full height); tilt = bucket floor relative to the arms: the floor is level at
    tilt = -lift.  The linkage reaches floor angles of -60..40 on the ground, -60..50 at mid height, -45..50 on top."""
    size = str(size)
    if size not in LOADER_SIZES:
        raise ValueError(f"V.Loader.Wheel size must be one of {sorted(LOADER_SIZES)}")
    c = LOADER_SIZES[size]
    s = c["scale"]
    steer = max(-ARTIC_STEER_MAX, min(ARTIC_STEER_MAX, steer))
    kw = dict(scale=s, axle_x=c["axle_x"], tyre_d=c["d"], tyre_w=c["w"], track=c["track"])
    arm0 = arm_loader_assy(width=c["bucket"], length=round(3.2 * s, 3))
    arm = arm_loader_assy(width=c["bucket"], length=round(3.2 * s, 3), lift=lift, tilt=tilt)
    fr = frame_articulated_front(pivot_z=round(-sock(arm0, "ground").z, 3), **kw)
    rr = frame_articulated_rear(overhang=c["overhang"], **kw)
    axle = axle_em(track=c["track"], d=c["d"], w=c["w"])
    cabc = cab_operator(style='loader')
    x_tip = sock(fr, "arm_pivot").x + coll_bounds(arm0)[1].x
    x_tail = sock(rr, "rear").x
    x0 = -(x_tip + x_tail) / 2
    fe, re, bend = _halves(b, x0, ARTIC_STEER_MAX, steer)
    b.add(fr, parent=fe)
    b.add(rr, parent=re)
    b.add(axle, at=sock(fr, "axle"), parent=fe, name="axle_front")
    b.add(axle, at=sock(rr, "axle"), parent=re, name="axle_rear")
    b.add(cabc, at=sock(rr, "cab"), parent=re)
    _roof(b, sock(rr, "cab"), re)
    _exhaust(b, sock(rr, "exhaust"), re)
    _loader_front(b, local_matrix(fe) @ sock(fr, "arm_pivot"), fe, c["bucket"], round(3.2 * s, 3), arm, lift, load)
    bend()
    _steer_rams(b, fe, re, fr, rr, 0.07 * s, ARTIC_STEER_MAX)
    Mf, Mr = local_matrix(fe), local_matrix(re)
    b.socket("hitch", at=(x0, 0, 0))
    piv = Matrix.Translation(sock(fr, "arm_pivot"))
    b.socket("bucket", at=Mf @ piv @ sock(arm, "tip"))
    b.socket("bucket_pin", at=Mf @ piv @ sock(arm, "bucket_pin"))
    b.socket("cab_roof", at=Mr @ (sock(rr, "cab") + sock(cabc, "roof")))
    b.socket("rear", at=Mr @ sock(rr, "rear"), rot=(0, 0, 180 - steer / 2))
    b.socket("axle_front", at=Mf @ sock(fr, "axle"))
    b.socket("axle_rear", at=Mr @ sock(rr, "axle"))


# ----------------------------------------------------------------------------------------------
# V.DumpTruck.Articulated
# ----------------------------------------------------------------------------------------------
ADT_TILT, ADT_STEER_MAX = 60.0, 45.0


@vehicle("DumpTruck.Articulated", show=[dict(load=1.0), dict(tilt=55.0, steer=30.0)])
def dump_truck_articulated(b, tilt=0.0, load=0.0, steer=0.0):
    """Articulated dump truck, 40 t 6x6 (CAT 745 / Volvo A45 class): 11.2 L x 3.4 W x 3.9 H, 1.9 m tyres.
    Reuses P.Frame.ADT.Front (tractor: hood ahead of the front axle, cab over it) + P.Frame.ADT.Rear
    (rails, walking beams) + 3 x P.Axle.EM + P.Cab.Operator(style='loader') + P.Body.Dump.ADT hinged on
    the rear frame; telescopic hoists (between the frame / body pin sockets) and steering cylinders are glue.
    ORIGIN: ground, centre of the overall length (straight, body down), centreline.
    Params: tilt 0..60 deg body raise; load 0..1 heaped material (rides with the body); steer =
    articulation angle in degrees (+ = left; the tractor yaws, the rear frame stays on the X axis).
    SOCKETS: hitch (articulation axis on the ground), load (tray floor centre, tilts), hinge, tail
    (ground under the dump lip, rotated 180), cab_roof, front (bumper), axle_front / axle_mid /
    axle_rear.
    RIG: waist (rear frame), tilt (body, 0..60), heap; hoists and steering cylinders follow."""
    tilt = max(0.0, min(ADT_TILT, tilt))
    load = max(0.0, min(1.0, load))
    steer = max(-ADT_STEER_MAX, min(ADT_STEER_MAX, steer))
    d, w, track = STD["EM_TIRE_D"], STD["EM_TIRE_W"], 2.65
    blen, bw = 6.4, 3.3
    bs = blen / 6.2
    fr = frame_adt_front(tyre_d=d, tyre_w=w, track=track)
    rr = frame_adt_rear(tyre_d=d, tyre_w=w, track=track, hoist_y=round(0.37 * bw + 0.12 * bs, 3))
    body = body_dump_adt(length=blen, width=bw, rams=False)
    axle = axle_em(track=track, d=d, w=w)
    cabc = cab_operator(style='loader')
    x_front = sock(fr, "front").x
    x_tail = sock(rr, "hinge").x - 0.21 * blen
    x0 = -(x_front + x_tail) / 2
    fe, re, bend = _halves(b, x0, ADT_STEER_MAX, steer, share=1.0)
    b.add(fr, parent=fe)
    b.add(axle, at=sock(fr, "axle"), parent=fe, name="axle_front")
    b.add(cabc, at=sock(fr, "cab"), parent=fe)
    _roof(b, sock(fr, "cab"), fe)
    _exhaust(b, sock(fr, "exhaust"), fe)
    b.add(rr, parent=re)
    b.add(axle, at=sock(rr, "axle_mid"), parent=re, name="axle_mid")
    b.add(axle, at=sock(rr, "axle_rear"), parent=re, name="axle_rear")
    piv = sock(rr, "hinge")
    tip = b.joint("tilt", "pitch", at=piv, rot=(0, -tilt, 0), parent=re, min=0, max=ADT_TILT, rate=8)
    b.add(body, parent=tip)
    if load > 0:
        st = [(-1.3 * bs, 0.95 * bs, -1.3 * bs, 1.45 * bs), (0.5 * bs, 0.2 * bs, 0.3 * bs, 1.8 * bs),
              (3.5 * bs, 0.2 * bs, 4.5 * bs, 1.8 * bs)]
        _tray_heap(b, st, 0.74 * bw, bw - 0.26 * bs, 0.6 * bs, load, 0.0, -0.75 * bs, 0.19 * bw, 2, 1.0, tip)
    m = b.buf()
    for sy in (1, -1):
        for (xa, za), (xb, zb) in (((-1.3, 1.37), (0.3, 1.72)), ((0.3, 1.72), (4.5, 1.72))):
            m.beam((xa * bs, sy * bw / 2, za * bs), (xb * bs, sy * bw / 2, zb * bs), 0.04, 0.13 * bs, mat="trim")
    b.commit("stripes", m, parent=tip)
    # hoist cylinders: frame outriggers -> body hoist lugs
    p0, q = sock(rr, "hoist_l"), sock(body, "hoist_l")
    y, p0.y, q.y = p0.y, 0.0, 0.0
    _ram(b, "hoist", local_matrix(re) @ p0, local_matrix(tip) @ q, 0.14, _sweep(p0, piv + q, piv, 'Y', 0, -ADT_TILT), re, tip,
         ys=(-y, y), sleeve=True)
    bend()
    _steer_rams(b, fe, re, fr, rr, 0.06, ADT_STEER_MAX)
    Mf, Mr = local_matrix(fe), local_matrix(re)
    b.socket("hitch", at=(x0, 0, 0))
    b.socket("load", at=sock(body, "load"), parent=tip)
    b.socket("hinge", at=Mr @ piv)
    b.socket("tail", at=(x0 + x_tail, 0, 0), rot=(0, 0, 180))
    b.socket("cab_roof", at=Mf @ (sock(fr, "cab") + sock(cabc, "roof")))
    b.socket("front", at=Mf @ sock(fr, "front"), rot=(0, 0, steer))
    b.socket("axle_front", at=Mf @ sock(fr, "axle"))
    b.socket("axle_mid", at=Mr @ sock(rr, "axle_mid"))
    b.socket("axle_rear", at=Mr @ sock(rr, "axle_rear"))


# ----------------------------------------------------------------------------------------------
# V.SurfaceMiner
# ----------------------------------------------------------------------------------------------
from mvk.parts.artic import frame_surface_miner
from mvk.parts.crawler import track_crawler
from mvk.parts.implements import drum_cutter
from mvk.parts.bulk import conveyor, conveyor_geom, chute_transfer
from mvk.parts.structures import house_machinery, slew_ring, walkway, mast_aframe


@vehicle("SurfaceMiner", show=[dict(load=True), dict(slew=60.0, boom_angle=12.0, steer=15.0)])
def surface_miner(b, boom=13.0, boom_angle=20.0, slew=0.0, steer=0.0, load=False):
    """Continuous surface miner (Wirtgen 4200 SM class, ~200 t): 29 L (boom straight aft) x 6.5 W
    (walkways) x 6.8 H (cab roof; boom head 7.1 at the default 20 deg), 4.2 m cutting drum in the
    belly, four steerable 5 m crawler units on tall lifting columns, engine house on the deck over the
    drum, operator cab on a plinth front-left, primary-conveyor cover and transfer chute at the stern,
    slewing + luffing discharge conveyor loading trucks alongside / behind.
    Reuses P.Frame.SurfaceMiner + 4 x P.Track.Crawler + P.Drum.Cutter(width=4.2, d=1.8) +
    P.House.Machinery (engine hood) + P.Cab.Operator + 2 x P.Walkway + 2 x P.Ladder + P.Chute.Transfer
    + P.SlewRing + P.Conveyor (discharge boom) + P.Mast.AFrame (king post riding on the slewing
    cradle behind the chute) + 4 x P.Stay.Rope; only the conveyor cradle is glue.
    ORIGIN: ground, centreline, centre of the overall length with the boom straight aft (slew=0).
    Params: boom = discharge conveyor length; boom_angle = its incline (5..25 deg); slew = boom slew
    (deg, + = towards the left side, +-90); steer = crawler yaw (front pair +steer, rear pair -steer,
    +-25); load = material on the discharge belt.
    SOCKETS: drum (drum axis centre), discharge (belt discharge point at the boom head: park a truck
    'load' socket under it), slew (slew axis at the shelf), cab_roof, front (bow face on the ground).
    RIG: slew (discharge conveyor, 0 = straight aft, + = towards the RIGHT side), boom (its incline), drum (spins), tip."""
    boom_angle = max(5.0, min(25.0, boom_angle))
    slew = max(-90.0, min(90.0, slew))
    steer = max(-25.0, min(25.0, steer))
    bw = 1.4
    th = 1.4
    cw, cdrop = 1.7, 1.3
    fr = frame_surface_miner(track_h=th, chute_w=cw, chute_drop=cdrop)
    trk = track_crawler(length=5.0, height=th, width=1.0)
    drum = drum_cutter(width=4.2, d=1.8)
    conv = conveyor(length=boom, belt_w=bw, legs=False, load=load)
    ring = slew_ring(d=1.6, height=0.35)
    cabc = cab_operator(style='loader')
    g = conveyor_geom(bw)
    xs = sock(fr, "slew").x
    x_front = coll_bounds(fr)[1].x
    tail_off = 0.9                                             # conveyor tail pulley ahead of the slew axis
    x_tail = xs - (boom * cos(radians(20.0)) + 0.6 - tail_off) - 0.15     # nominal: boom at 20 deg, straight aft
    x0 = -(x_front + x_tail) / 2
    root = b.empty("root", at=(x0, 0, 0))
    b.add(fr, parent=root)
    b.add(drum, parent=b.joint("drum", "pitch", at=sock(fr, "drum"), parent=root))
    for nm, sg in (("leg_fl", 1), ("leg_fr", 1), ("leg_rl", -1), ("leg_rr", -1)):
        b.add(trk, at=sock(fr, nm), rot=(0, 0, sg * steer), parent=root, name="track_" + nm[4:])
    hs = house_machinery(length=6.0, width=2.9, height=2.2, platform=False)
    b.add(hs, at=sock(fr, "house"), parent=root)
    m = b.buf()
    m.box((6.06, 3.06, 0.2), at=(0, 0, 0.16), origin='b', mat="trim")
    b.commit("house_band", m, at=sock(fr, "house"), parent=root)
    _exhaust(b, sock(fr, "house") + Vector((-0.9, 0, 2.9)), root)
    b.add(cabc, at=sock(fr, "cab"), parent=root)
    _roof(b, sock(fr, "cab"), root)
    wlen = round(sock(fr, "ladder_l").x - sock(fr, "walk_l").x, 2)
    b.add(walkway(length=wlen, width=0.8, rails='left'), at=sock(fr, "walk_l"), parent=root, name="walk_l")
    b.add(walkway(length=wlen, width=0.8, rails='right'), at=sock(fr, "walk_r"), parent=root, name="walk_r")
    lad = ladder(height=round(sock(fr, "walk_l").z - sock(fr, "ladder_l").z, 2), cage=False)
    b.add(lad, at=sock(fr, "ladder_l"), parent=root, name="ladder_l")
    b.add(lad, at=sock(fr, "ladder_r"), parent=root, name="ladder_r")
    ch = b.add(chute_transfer(w=cw, drop=cdrop), parent=root)
    ch.matrix_basis = sockets(fr)["chute"]
    # slewing discharge conveyor: slew ring on the shelf; cradle, king post and stays ride on the slew pivot
    ps = sock(fr, "slew")
    b.add(ring, at=ps, parent=root)
    zt = sock(ring, "top").z
    aft = b.rig(b.empty("aft", at=ps + Vector((0, 0, zt)), rot=(0, 0, 180), parent=root), name="aft")   # a node: slew = 0 is aft
    piv = b.joint("slew", "yaw", rot=(0, 0, -slew), parent=aft, min=-90, max=90, rate=8)
    zc = g["depth"] + 0.14                                     # belt top above the ring top
    bj = b.joint("boom", "pitch", at=(-tail_off, 0, zc), rot=(0, -boom_angle, 0), parent=piv, min=5, max=25, rate=4)
    b.add(conv, parent=bj)
    b.rig(b.empty("tip", at=sock(conv, "head"), parent=bj), name="tip")
    hk, wk, bk = 4.6, 3.2, 1.6                                 # king post: height, width, fore-aft base
    xk = 0.65 * cw + 0.25 + bk / 2                             # stands clear behind the chute hood
    mast = mast_aframe(height=hk, base=bk, width=wk, w=0.2)
    b.add(mast, at=(xk, 0, 0.14), parent=piv, name="kingpost")
    m = b.buf()
    m.box((1.7, 1.7, 0.14), at=(0, 0, 0), origin='b')
    for sy in (1, -1):
        m.beam((-tail_off - 0.3, sy * g["ys"], 0.07), (xk + bk / 2 + 0.15, sy * g["ys"], 0.07), 0.2, 0.14)
        m.box((0.5, 0.12, zc - g["depth"] + 0.25), at=(-tail_off, sy * (g["ys"] + 0.02), 0.1), origin='b')       # tail pivot cheeks
        for sx in (1, -1):
            m.beam((xk + sx * bk / 2, 0, 0.07), (xk + sx * bk / 2, sy * (wk / 2 + 0.2), 0.07), 0.22, 0.14)
    b.commit("cradle", m, parent=piv)
    apex = Vector((xk, 0, 0.14)) + sock(mast, "stay_front")
    rope = b.buf()
    rope.tube((0, 0, 0), (1, 0, 0), 0.06, mat="dark", segs=6)
    for sy in (1, -1):
        for i, u in enumerate((0.45, 0.8)):
            nm = f"stay_{i}{'l' if sy > 0 else 'r'}"
            pin = b.rig(b.empty(nm + "_pin", at=(u * boom, sy * (g["ys"] + 0.02), -0.15), parent=bj), name=nm + "_pin")
            b.aimed(nm, rope, local_matrix(piv) @ (apex + Vector((0, sy * 0.25, 0))), local_matrix(pin).translation, nm + "_pin",
                    parent=piv, stretch=True)
    Mr = local_matrix(root)
    b.socket("drum", at=Mr @ sock(fr, "drum"))
    b.socket("discharge", at=sock(conv, "head"), parent=bj)
    b.socket("slew", at=Mr @ ps)
    b.socket("cab_roof", at=Mr @ (sock(fr, "cab") + sock(cabc, "roof")))
    b.socket("front", at=(x0 + x_front, 0, 0))


# ----------------------------------------------------------------------------------------------
# V.Grader
# ----------------------------------------------------------------------------------------------
from mvk.parts.artic import frame_grader, blade_grader
from mvk.parts.implements import ripper_dozer

GRADER_SIZES = {
    "16": dict(scale=1.0, d=1.6, w=0.6, width=3.1, wheelbase=7.0, tandem=1.85, blade=4.9),
    "24": dict(scale=1.4, d=2.2, w=0.8, width=4.3, wheelbase=9.8, tandem=2.6, blade=7.3),
}


@vehicle("Grader", show=[{}, dict(size="24", blade_angle=-35.0, lift=0.4, steer=15.0)])
def grader(b, size="16", blade_angle=28.0, lift=0.0, shift=0.0, steer=0.0, ripper=True):
    """Motor grader.  size '16' = CAT 16 class (11.7 L with ripper x 3.1 W over the tyres (4.9 m blade: 4.5 W angled) x 3.9 H,
    1.6 m tyres), '24' = CAT 24 mining grader (16.6 L x 4.3 W over the tyres (7.3 m blade) x 4.5 H, 2.2 m tyres).
    Reuses P.Frame.Grader + 6 x P.Hub.EM (four on the tandem cases, two steering on the front axle) +
    P.Cab.Operator(style='loader') + P.Blade.Grader (ball joint on the frame's 'drawbar' socket) +
    P.Ripper.Dozer at the tail; blade lift and centre-shift cylinders are glue between pin sockets.
    ORIGIN: ground, centre of the overall length, centreline.
    Params: size; blade_angle (deg, +-45, 0 = square, + = right end forward: casts to the left); lift = cutting-edge height
    above ground (0..0.5 m; both ends of the edge stay level at any angle); shift = moldboard side shift (m, + = left); steer = front wheel angle
    (deg, +-30, + = left); ripper (rear ripper on / off; raised).
    SOCKETS: blade (cutting-edge centre), circle (circle centre), cab_roof, front (push block), rear (tail / ripper mount,
    rotated 180), axle_front, tandem (tandem centre on the ground).
    RIG: blade (yaw, +-45), lift (drawbar about the nose ball: NEGATIVE raises, 0 = edge on the ground), tip; the lift and shift
    cylinders follow, the front wheels steer."""
    size = str(size)
    if size not in GRADER_SIZES:
        raise ValueError(f"V.Grader size must be one of {sorted(GRADER_SIZES)}")
    c = GRADER_SIZES[size]
    s = c["scale"]
    lift = max(0.0, min(0.5, lift))
    blade_angle = max(-45.0, min(45.0, blade_angle))
    steer = max(-30.0, min(30.0, steer))
    # (the joint `blade` is in P.Blade.Grader)
    fr = frame_grader(scale=s, wheelbase=c["wheelbase"], tandem=c["tandem"], tyre_d=c["d"], tyre_w=c["w"],
                      width=c["width"])
    hub = hub_em(d=c["d"], w=c["w"])
    cabc = cab_operator(style='loader')
    ball = sock(fr, "drawbar")
    Ld = round(ball.x - sock(fr, "circle").x, 3)
    bl = blade_grader(width=c["blade"], scale=s, drawbar=Ld, drop=round(ball.z, 3), angle=blade_angle, shift=shift)
    rip = ripper_dozer(shanks=3, lift=1.0) if ripper else None
    x_front = sock(fr, "front").x
    x_tail = sock(fr, "ripper").x + (coll_bounds(rip)[0].x * s if rip else 0.0)
    x0 = -(x_front + x_tail) / 2
    root = b.empty("root", at=(x0, 0, 0))
    f = b.add(fr, parent=root)
    for nm in ("l1", "l2", "r1", "r2", "fl", "fr"):
        S = sockets(fr)["wheel_" + nm]
        on = b.empty("knuckle_" + nm[1], at=S.translation, rot=(0, 0, steer), parent=root) if nm[0] == "f" else root
        M = S @ sockets(hub)["mount"].inverted()
        ob = b.add(hub, name="wheel_" + nm, parent=on)
        ob.matrix_basis = Matrix.Translation(-S.translation) @ M if on is not root else M
    _exhaust(b, sock(fr, "exhaust"), root)
    b.add(cabc, at=sock(fr, "cab"), parent=root)
    _roof(b, sock(fr, "cab"), root)
    # the drawbar hangs on the nose ball joint: pitch it (both lift cylinders) and roll it (cylinder
    # difference) until BOTH ends of the cutting edge are `lift` above the ground
    el, er = sock(bl, "edge_l"), sock(bl, "edge_r")

    def ends(th, ph):
        M = xform(at=ball, rot=(ph, th, 0))
        return (M @ el).z - lift, (M @ er).z - lift
    th = ph = 0.0
    for _ in range(12):
        f0 = ends(th, ph)
        ft, fp = ends(th + 0.1, ph), ends(th, ph + 0.1)
        a11, a12, a21, a22 = (ft[0] - f0[0]) * 10, (fp[0] - f0[0]) * 10, (ft[1] - f0[1]) * 10, (fp[1] - f0[1]) * 10
        det = a11 * a22 - a12 * a21
        if abs(det) < 1e-12:
            break
        th -= (f0[0] * a22 - f0[1] * a12) / det
        ph -= (a11 * f0[1] - a21 * f0[0]) / det
    raised = degrees(0.5 / Ld)
    lj = b.joint("lift", "pitch", at=ball, rot=(0, th, 0), parent=root, min=-round(raised * 1.1, 1), max=1.5, rate=4)
    bi = b.add(bl, rot=(ph, 0, 0), parent=lj)
    if rip:
        b.add(rip, at=sock(fr, "ripper") + Vector((0, 0, 0.8 * (s - 1))), scale=s, parent=root)
    Mr, Mb = local_matrix(root), local_matrix(bi)
    for nm, p0, pin, r in (("lift_l", sock(fr, "lift_l"), "lift_l", 0.07), ("lift_r", sock(fr, "lift_r"), "lift_r", 0.07),
                           ("shift", sock(fr, "lift_r") + Vector((0, 0.25 * s, 0.1 * s)), "shift", 0.055)):
        q = Mb @ sock(bl, pin)
        _ram(b, nm, Mr @ p0, q, r * s, _sweep(p0, ball + sock(bl, pin), ball, 'Y', -1.5, raised * 1.1), root, lj, mat="metal", sleeve=nm != "shift")
    b.socket("blade", at=Mb @ sock(bl, "edge"), rot=(0, 0, blade_angle))
    b.socket("circle", at=Mb @ sock(bl, "circle"))
    b.socket("cab_roof", at=Mr @ (sock(fr, "cab") + sock(cabc, "roof")))
    b.socket("front", at=Mr @ sock(fr, "front"))
    b.socket("rear", at=Mr @ sock(fr, "ripper"), rot=(0, 0, 180))
    b.socket("axle_front", at=Mr @ Vector((c["wheelbase"], 0, c["d"] / 2)))
    b.socket("tandem", at=(x0, 0, 0))


# ----------------------------------------------------------------------------------------------
# V.Dozer.Wheel
# ----------------------------------------------------------------------------------------------
from mvk.assemblies.arms import blade_dozer_assy


DOZER_SIZES = {
    # chassis (as LOADER_SIZES) + blade width / height, push-arm length, rear overhang (x scale), tower pivot height
    "834": dict(scale=1.3, d=2.3, w=0.9, track=3.0, axle_x=2.2, overhang=2.2, blade_w=5.2, blade_h=1.8, arm=2.8),
    "844": dict(scale=1.5, d=3.0, w=1.15, track=3.5, axle_x=2.25, overhang=1.95, blade_w=5.4, blade_h=2.1, arm=3.3),
}


@vehicle("Dozer.Wheel", show=[{}, dict(size="844", lift=0.8, steer=-25.0)])
def dozer_wheel(b, size="834", lift=0.0, steer=0.0, blade_w=None):
    """Wheel dozer on the wheel-loader frames with a semi-U dozer blade instead of the lift arms - used
    for stockpile, dump and haul-road clean-up.  size '834' = CAT 834 class (10.4 L x 5.3 W (blade) x
    4.2 H, 2.3 m tyres, the '988' loader chassis); '844' = CAT 844 class (11.1 L x 5.5 W x 5.2 H, 3.0 m
    tyres, 5.4 m blade).
    Reuses P.Frame.Articulated.Front (low tower: its pivot pin carries the lift-cylinder yokes) /
    .Rear + 2 x P.Axle.EM + P.Cab.Operator(style='loader') + A.Blade.Dozer (push arms on trunnion
    brackets behind / below the front axle); trunnion brackets and steering cylinders are glue.
    ORIGIN: ground, centre of the overall length (straight, blade down), centreline.
    Params: size '834' | '844'; lift = cutting-edge height above ground (-0.3..1.0 m); steer =
    articulation angle (deg, + = left, +-37); blade_w = blade width (None = the size's standard blade).
    SOCKETS: hitch (articulation axis on the ground), blade (blade face centre at the cutting edge),
    cab_roof, rear (tow point, rotated 180), axle_front, axle_rear.
    RIG: waist; lift (push arms, in A.Blade.Dozer)."""
    size = str(size)
    if size not in DOZER_SIZES:
        raise ValueError(f"V.Dozer.Wheel size must be one of {sorted(DOZER_SIZES)}")
    c = DOZER_SIZES[size]
    s = c["scale"]
    k = c["d"] / STD["EM_TIRE_D"]
    blade_w = c["blade_w"] if blade_w is None else blade_w
    lift = max(-0.3, min(1.0, lift))
    steer = max(-ARTIC_STEER_MAX, min(ARTIC_STEER_MAX, steer))
    kw = dict(scale=s, axle_x=c["axle_x"], tyre_d=c["d"], tyre_w=c["w"], track=c["track"])
    fr = frame_articulated_front(pivot_z=round(2.0 * s, 3), **kw)
    rr = frame_articulated_rear(overhang=c["overhang"], **kw)
    axle = axle_em(track=c["track"], d=c["d"], w=c["w"])
    cabc = cab_operator(style='loader')
    piv = sock(fr, "arm_pivot")
    tz = 0.5 * k                                       # push-arm trunnions: below the axle trumpets
    xt = sock(fr, "axle").x - 0.55 * k
    sp = round(c["track"] - c["w"] - 0.45, 2)          # push arms just inside the tyres
    arm_l = c["arm"]
    args = dict(width=blade_w, height=c["blade_h"], style='SU', arm_length=arm_l, trunnion_z=round(tz, 3), spacing=sp,
                lift_base_x=round(piv.x - xt, 3), lift_base_y=round(0.52 * s, 3), lift_base_z=round(piv.z - tz, 3))
    bl0 = blade_dozer_assy(lift=0.0, **args)
    bl = blade_dozer_assy(lift=lift, **args)
    x_tip = xt + coll_bounds(bl0)[1].x
    x_tail = sock(rr, "rear").x
    x0 = -(x_tip + x_tail) / 2
    fe, re, bend = _halves(b, x0, ARTIC_STEER_MAX, steer)
    b.add(fr, parent=fe)
    b.add(rr, parent=re)
    b.add(axle, at=sock(fr, "axle"), parent=fe, name="axle_front")
    b.add(axle, at=sock(rr, "axle"), parent=re, name="axle_rear")
    b.add(cabc, at=sock(rr, "cab"), parent=re)
    _roof(b, sock(rr, "cab"), re)
    _exhaust(b, sock(rr, "exhaust"), re)
    bi = b.add(bl, at=(xt, 0, tz), parent=fe)
    m = b.buf()
    zf = sock(fr, "hitch").z
    for sy in (1, -1):                                 # trunnion brackets hanging from the front frame
        m.extrude([(xt - 0.3, zf), (xt + 0.3, zf), (xt + 0.18, tz - 0.2), (xt - 0.18, tz - 0.2)], 0.14, plane='XZ',
                  at=(0, sy * (sp / 2 - 0.2), 0))
        m.beam((xt, sy * 0.3, zf - 0.1), (xt, sy * (sp / 2 - 0.2), zf - 0.1), 0.4, 0.2)
        m.cyl(0.12, 0.5, axis='Y', at=(xt, sy * (sp / 2 - 0.05), tz), mat="metal", segs=8)
    b.commit("trunnions", m, parent=fe)
    bend()
    _steer_rams(b, fe, re, fr, rr, 0.07 * s, ARTIC_STEER_MAX)
    Mf, Mr = local_matrix(fe), local_matrix(re)
    b.socket("hitch", at=(x0, 0, 0))
    Mb = local_matrix(bi) @ sockets(bl)["blade"]
    b.socket("blade", at=Mb.translation + Vector((0, 0, -0.5)), rot=(0, 0, steer / 2))
    b.socket("cab_roof", at=Mr @ (sock(rr, "cab") + sock(cabc, "roof")))
    b.socket("rear", at=Mr @ sock(rr, "rear"), rot=(0, 0, 180 - steer / 2))
    b.socket("axle_front", at=Mf @ sock(fr, "axle"))
    b.socket("axle_rear", at=Mr @ sock(rr, "axle"))


# ----------------------------------------------------------------------------------------------
# V.Drill.Blasthole
# ----------------------------------------------------------------------------------------------
@vehicle("Drill.Blasthole", show=[{}, dict(mast=90.0)])
def drill_blasthole(b, mast=0.0, drill=0.0):
    """Crawler blast-hole drill rig (110 t class): 11 L x 5 W x 16.9 H with the mast up, 7.7 H with it down.  Engine and
    compressor house at the rear, lattice mast between A-frames, cab front-left beside it, dust hood over the hole.
    ORIGIN: ground, centre between the crawlers.
    Params: mast = degrees laid back over the house (0 upright .. 90 travel); drill = m (- = down the hole).
    SOCKETS: hole (on the ground under the bit), cab_roof.
    RIG: mast (pitch, 0..90, + lowers it backwards), drill (up, -7..1, 0 = bit just above the ground), jacks (up, -0.4 = on the
    ground), tip (bit), dust, smoke; the raising rams follow."""
    xp, zp, xh, zd, hw, sw = 1.6, 4.9, 4.05, 2.1, 1.6, 1.2
    xm = xh - 0.9 - sw / 2                                      # mast axis
    trk = track_crawler(length=6.0, height=1.3, width=0.8)
    for sy, n in ((1, "l"), (-1, "r")):
        b.add(trk, at=(-0.6, sy * 1.95, 0), name="track_" + n)
    m = b.buf()
    m.box((10.4, 2 * hw, 0.6), at=(-0.4, 0, zd), rot=(180, 0, 0), origin='b')
    m.box((10.44, 2 * hw + 0.05, 0.16), at=(-0.4, 0, 1.9), mat="trim")
    for x in (-2.0, 0.8):
        m.box((0.7, 3.4, 0.55), at=(x, 0, 0.98), origin='b', mat="dark")
    for sy in (1, -1):                                          # side walkways, A-frames, jack sleeves
        x1 = 0.9 if sy > 0 else 4.0
        m.box((x1 + 5.4, 0.8, 0.06), at=((x1 - 5.4) / 2, sy * (hw + 0.38), zd - 0.06), origin='b', mat="metal")
        m.handrail([(-5.4, sy * 2.35, zd), (x1, sy * 2.35, zd)])
        for x in (0.1, 2.7):
            m.beam((x, sy * 1.12, zd), (xp, sy * 1.12, zp), 0.22, 0.26, up=(1, 0, 0))
        m.cyl(0.2, 0.62, axis='Y', at=(xp, sy * 1.05, zp), mat="metal", segs=8)
        for x in (-5.1, 4.55):
            m.cyl(0.22, 1.5, axis='Z', at=(x, sy * 1.2, 1.75), mat="white", segs=10)
        m.box((0.06, 0.4, 0.2), at=(4.83, sy * 0.85, 1.72), mat="lens")
        b.light("head_" + ("l" if sy > 0 else "r"), "head", at=(4.9, sy * 0.85, 1.72), pitch=-14)
    m.box((1.5, 1.4, 1.1), at=(xh, 0, 0.42), origin='b', mat="dark")                            # dust hood
    m.cyl(0.45, 0.2, axis='Z', at=(xh, 0, zd + 0.1), mat="accent", segs=10)
    m.box((2.3, 1.75, 0.3), at=(3.3, 2.2, zd - 0.3), origin='b')                                # cab platform
    m.box((0.9, 0.9, 1.1), at=(3.2, -1.9, zd), origin='b', mat="white")                         # dust collector
    m.cyl(0.4, 0.7, axis='X', at=(1.6, -1.9, zd + 0.42), mat="metal", segs=10)
    b.commit("deck", m)
    b.add(ladder(height=1.7, cage=False), at=(2.9, 3.08, 0.4), rot=(0, 0, 90), name="ladder")
    hs = house_machinery(length=5.0, width=2.9, height=2.35, platform=False)
    b.add(hs, at=(-3.0, 0, zd))
    m = b.buf()
    m.box((5.06, 3.06, 0.2), at=(-3.0, 0, zd + 0.16), origin='b', mat="trim")
    b.commit("house_band", m)
    _exhaust(b, (-3.7, 0, zd + 2.9), None, rate=0.4)
    cabc, at = cab_operator(style='loader'), Vector((3.4, 2.15, zd))
    b.add(cabc, at=at)
    _roof(b, at, None)
    jk = b.joint("jacks", "up", min=-0.4, max=0, rate=0.2)
    m = b.buf()
    for x in (-5.1, 4.55):
        for y in (-1.2, 1.2):
            m.cyl(0.13, 1.2, axis='Z', at=(x, y, 1.1), mat="metal", segs=8)
            m.cyl(0.42, 0.14, axis='Z', at=(x, y, 0.47), mat="dark", segs=10)
    b.commit("jacks", m, parent=jk)
    # mast, in item axes relative to its pivot
    mj = b.joint("mast", "pitch", at=(xp, 0, zp), rot=(0, -mast, 0), min=0, max=90, rate=4)
    m, dx, z0, z1, f = b.buf(), xm - xp, zd + 0.25 - zp, 16.0 - zp, sw / 2
    m.truss((dx, 0, z0), (dx, 0, z1), sw, sw, chord=0.15, brace=0.08, up=(1, 0, 0))
    m.box((sw + 0.2, sw + 0.2, 0.4), at=(dx, 0, z1), origin='b', mat="trim")
    m.box((sw + 0.1, sw + 0.1, 0.3), at=(dx, 0, z0), origin='b')
    m.box((0.5, 2.0, 0.5), at=(0.1, 0, 0))                                                      # trunnion beam
    m.box((0.3, 1.9, 0.26), at=(0.15, 0, 2.2))                                                  # ram beam
    for sy in (1, -1):
        m.beam((dx + f + 0.08, sy * 0.42, z0 + 0.3), (dx + f + 0.08, sy * 0.42, z1), 0.1, 0.14, mat="metal", up=(0, 1, 0))
        m.cyl(0.4, 0.12, axis='Y', at=(dx + f, sy * 0.3, z1 + 0.45), mat="metal", segs=12)
    b.commit("mast", m, parent=mj)
    b.light("work", "work", at=(dx + f + 0.3, 0, 3.2), pitch=-80, parent=mj)
    dj = b.joint("drill", "up", at=(xh - xp, 0, drill), parent=mj, min=-7, max=1, rate=0.6)
    m, zh = b.buf(), 12.0 - zp                                  # rotary head and string
    m.box((0.5, 1.15, 1.2), at=(-0.62, 0, zh))
    m.box((0.85, 0.8, 0.9), at=(0, 0, zh), mat="accent")
    m.cyl(0.2, 0.5, axis='Z', at=(0, 0, zh - 0.65), mat="metal", segs=8)
    m.tube((0, 0, zh - 0.6), (0, 0, 0.75 - zp), 0.13, mat="metal")
    m.cyl(0.2, 0.5, axis='Z', at=(0, 0, 0.55 - zp), mat="dark", segs=8)
    b.commit("string", m, parent=dj)
    b.rig(b.empty("tip", at=(0, 0, 0.3 - zp), parent=dj), name="tip")
    q, base = Vector((0.15, 0, 2.2)), Vector((1.25, 0, zd + 0.15))
    _ram(b, "raise", base, local_matrix(mj) @ q, 0.14, _sweep(base, Vector((xp, 0, zp)) + q, (xp, 0, zp), 'Y', 0, -90), None, mj,
         ys=(-0.83, 0.83), mat="metal")
    b.rig(b.empty("dust", at=(xh, 0, 0.3)), name="dust")
    b.socket("hole", at=(xh, 0, 0))
    b.socket("cab_roof", at=at + sock(cabc, "roof"))
