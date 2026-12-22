"""Wheeled mining / earthmoving machines and the surface miner (open-cut mine scenario).

  V.HaulTruck               ultra-class rigid haul truck (CAT 793F) / 100 t class (CAT 777)
  V.Loader.Wheel            large (CAT 992) / medium (CAT 966) articulated wheel loader
  V.DumpTruck.Articulated   40 t 6x6 ADT (CAT 745 / Volvo A45)
  V.SurfaceMiner            Wirtgen 4200 SM class continuous surface miner
  V.Grader                  motor grader (CAT 16 / 24 class)
  V.Dozer.Wheel             wheel dozer (CAT 834 / 844 class) on the wheel-loader frames

All vehicles: ORIGIN on the ground at the vehicle centre (x, y), +X front, +Y left, +Z up.
They are almost entirely collection instances of P.* / A.* kit items; dimensions are taken from the
parts' sockets so the vehicles follow when a part changes.
"""
from math import sin, cos, radians, degrees, atan2, sqrt
from mathutils import Vector, Matrix
from mvk.core import vehicle, assembly, STD, sock, sockets, dims, coll_bounds, xform, local_matrix
from mvk.parts.chassis import frame_haul
from mvk.parts.wheels import axle_haul_front, axle_haul_rear, axle_em, hub_em
from mvk.parts.cabs import cab_haul, cab_operator
from mvk.parts.bodies import body_dump_rock, body_dump_adt, load_heap


# ----------------------------------------------------------------------------------------------
# V.HaulTruck
# ----------------------------------------------------------------------------------------------
HAUL_SIZES = {
    # k = uniform scale of the 793-class frame / axles / body, body width before scaling, frame deck_z
    # before scaling, cab scale, canopy_rise
    "793": dict(k=1.0, body_w=7.6, deck_z=4.3, cab_k=1.0, canopy_rise=0.5),
    "777": dict(k=0.75, body_w=8.6, deck_z=3.85, cab_k=0.86, canopy_rise=0.5),
}


@vehicle("HaulTruck", show=[dict(load=1.0), dict(tilt=45.0, steer=20.0), dict(size="777", load=0.8)])
def haul_truck(b, size="793", tilt=0.0, load=0.0, steer=0.0):
    """Rigid mining haul truck.  size '793' = ultra-class 230 t truck (CAT 793F: 13.8 L x 7.6 W x 6.8 H
    over the canopy, wheelbase 5.9, tyres 3.6 m); size '777' = 100 t class (CAT 777: 10.4 L x 6.45 W x
    5.2 H, wheelbase 4.4, tyres 2.7 m), built from the same parts instanced at 0.75 scale with a wider
    body, a lower deck and a (nearly) full-size cab.
    Reuses P.Frame.Haul + P.Axle.Haul.Front (crossmember=False: the frame has its own strut beam) +
    P.Axle.Haul.Rear (A-frame nose on the frame's pivot tube) + P.Cab.Haul + P.Body.Dump.Rock (hinged
    on the frame 'hinge' socket; its hoist rams land on the frame's hoist brackets) + P.Load.Heap.
    ORIGIN: ground, centre of the overall length (body lowered), centreline.
    Params: size '793' | '777'; tilt 0..50 deg body raise; load 0..1 heaped rock (0 = empty; rides with
    the body); steer front wheel angle in degrees (+ = left).
    SOCKETS: load (tray floor centre, tilts with the body), canopy (canopy tip, tilts), hinge (body pivot),
    cab_roof, axle_front, axle_rear (axle centres), tail (ground point under the dump lip, where a
    hopper edge / spoil heap goes), front (bumper face centre at ground level)."""
    size = str(size)
    if size not in HAUL_SIZES:
        raise ValueError(f"V.HaulTruck size must be one of {sorted(HAUL_SIZES)}")
    c = HAUL_SIZES[size]
    k = c["k"]
    tilt = max(0.0, min(50.0, tilt))
    load = max(0.0, min(1.0, load))
    fr = frame_haul(deck_z=c["deck_z"])
    blen = 12.8
    body = body_dump_rock(length=blen, width=c["body_w"], tilt=tilt, canopy_rise=c["canopy_rise"])
    body0 = body_dump_rock(length=blen, width=c["body_w"], tilt=0.0, canopy_rise=c["canopy_rise"])
    hinge = sock(fr, "hinge")
    x_front = coll_bounds(fr)[1].x
    x_tail = hinge.x + coll_bounds(body0)[0].x
    x0 = -(x_front + x_tail) / 2          # frame origin (front axle) -> vehicle centre

    def P(v):                              # frame space -> vehicle space
        return ((v[0] + x0) * k, v[1] * k, v[2] * k)
    frame = b.add(fr, at=P((0, 0, 0)), scale=k)
    b.add(axle_haul_front(crossmember=False, steer_angle=steer), at=P(sock(fr, "axle_front")), scale=k)
    b.add(axle_haul_rear(), at=P(sock(fr, "axle_rear")), scale=k)
    cab = b.add(cab_haul(), at=P(sock(fr, "cab")), scale=c["cab_k"])
    bd = b.attach(body, to=frame, socket="hinge", child_socket="hinge")
    if load > 0:
        # free-standing repose heap seated low in the tray (its foot is hidden by the flared sides),
        # stretched in z with the load factor so that a full load peaks ~1.2 m above the side rails
        s = blen / 11.3
        wb = 0.84 * c["body_w"]
        heap = load_heap(length=round(7.0 * s, 2), width=round(wb, 2), height=round(0.32 * wb, 2), seed=1)
        b.attach(heap, to=bd, socket="load", at=(-0.5 * s, 0, 0.85 * s), scale=(1, 1, 0.55 + 0.85 * load))
    # sockets
    Mb = local_matrix(bd)
    for nm in ("load", "canopy", "hinge"):
        M = Mb @ sockets(body)[nm]
        b.socket(nm, at=M.translation, rot=[degrees(a) for a in M.to_euler('XYZ')])
    b.socket("cab_roof", at=Vector(P(sock(fr, "cab"))) + sock(cab_haul(), "roof") * c["cab_k"])
    b.socket("axle_front", at=P(sock(fr, "axle_front")))
    b.socket("axle_rear", at=P(sock(fr, "axle_rear")))
    b.socket("tail", at=((x_tail + x0) * k, 0, 0), rot=(0, 0, 180))
    b.socket("front", at=((x_front + x0) * k, 0, 0))


# ----------------------------------------------------------------------------------------------
# V.Loader.Wheel
# ----------------------------------------------------------------------------------------------
from mvk.parts.artic import frame_articulated_front, frame_articulated_rear, frame_adt_front, frame_adt_rear
from mvk.parts.implements import ram_hydraulic
from mvk.assemblies.arms import arm_loader_assy

LOADER_SIZES = {
    # scale (arm = 3.2 * scale), tyre d / w, track, hitch -> axle, bucket width, rear overhang (x scale)
    "966": dict(scale=1.0, d=1.75, w=0.67, track=2.4, axle_x=1.65, bucket=3.2, overhang=1.9),     # 26.5R25
    "988": dict(scale=1.3, d=2.3, w=0.9, track=3.0, axle_x=2.2, bucket=4.0, overhang=2.2),
    "992": dict(scale=1.6, d=3.0, w=1.15, track=3.6, axle_x=2.95, bucket=4.8, overhang=2.2),
}
ARTIC_STEER_MAX = 37.0     # articulation limit of the loader frames (platform / fender clearance)


def _ram_between(b, p0, p1, r=0.1, closed=None, name=None, parent=None):
    """Instance a P.Ram.Hydraulic from pin p0 (barrel end) to pin p1 (rod end).  closed = pin-to-pin
    length when retracted: sets how much rod shows (None: half out)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    ext = 0.5 if closed is None else max(0.1, min(1.0, (L / max(closed, 1e-3) - 1.0) / 0.8))   # extend=0 raises
    c = ram_hydraulic(length=round(L, 2), r=r, extend=round(ext, 1))
    yaw = degrees(atan2(d.y, d.x))
    pitch = degrees(atan2(d.z, sqrt(d.x * d.x + d.y * d.y)))
    return b.add(c, at=p0, rot=(0, -pitch, yaw), scale=(L / round(L, 2), 1, 1), name=name, parent=parent)


def _steer_rams(b, name, fe, re, fr, rr, r):
    """Steering cylinders across an articulation joint: from the rear frame's steer_l/r to the front
    frame's steer_l/r (fe / re = the posed pivot empties of the two halves)."""
    m = b.buf()
    for sd in ("l", "r"):
        p0 = local_matrix(re) @ sock(rr, "steer_" + sd)
        p1 = local_matrix(fe) @ sock(fr, "steer_" + sd)
        m.ram(p0, p1, r=r, frac=0.62)
    b.commit(name, m)


@vehicle("Loader.Wheel", show=[dict(size="992", lift=0.2, tilt=40.0, steer=25.0), dict(size="966"),
                               dict(size="988", lift=1.0, tilt=-45.0)])
def loader_wheel(b, size="992", lift=0.0, tilt=0.0, steer=0.0):
    """Articulated wheel loader.  size '966' = medium (CAT 966: 9.1 L x 3.3 W x 3.55 H, 26.5R25 = 1.75 m
    tyres, 3.2 m bucket), '988' = large (12.3 L x 4.2 W x 4.2 H cab / 4.5 exhaust, 2.3 m tyres, 4.0 m
    bucket), '992' = mining loader (CAT 992: 15.6 L x 4.9 W x 5.6 H, 3.0 m tyres, 4.8 m bucket).
    Reuses P.Frame.Articulated.Front / .Rear + 2 x P.Axle.EM + P.Cab.Operator(style='loader') +
    A.Arm.Loader (its pivot on the tower's 'arm_pivot', cylinders landing on the frame brackets);
    steering cylinders are glue.
    ORIGIN: ground, centre of the overall length (straight, bucket on the ground), centreline.
    Params: size; lift 0..1 and tilt (bucket floor angle, deg; + racked back, - dump) as A.Arm.Loader;
    steer = articulation angle in degrees (+-37, + = left turn; each half yaws by half of it).
    SOCKETS: hitch (articulation axis on the ground), bucket (cutting edge centre), bucket_pin, cab_roof,
    rear (tow pin on the tail counterweight, rotated 180), axle_front, axle_rear."""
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
    fe = b.empty("front", at=(x0, 0, 0), rot=(0, 0, steer / 2))
    re = b.empty("rear", at=(x0, 0, 0), rot=(0, 0, -steer / 2))
    b.add(fr, parent=fe)
    b.add(rr, parent=re)
    b.add(axle, at=sock(fr, "axle"), parent=fe, name="axle_front")
    b.add(axle, at=sock(rr, "axle"), parent=re, name="axle_rear")
    b.add(cabc, at=sock(rr, "cab"), parent=re)
    b.add(arm, at=sock(fr, "arm_pivot"), parent=fe)
    _steer_rams(b, "steering", fe, re, fr, rr, 0.07 * s)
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
@vehicle("DumpTruck.Articulated", show=[dict(load=1.0), dict(tilt=55.0, steer=30.0)])
def dump_truck_articulated(b, tilt=0.0, load=0.0, steer=0.0):
    """Articulated dump truck, 40 t 6x6 (CAT 745 / Volvo A45 class): 11.2 L x 3.4 W x 3.9 H, 1.9 m tyres.
    Reuses P.Frame.ADT.Front (tractor: hood ahead of the front axle, cab over it) + P.Frame.ADT.Rear
    (rails, walking beams) + 3 x P.Axle.EM + P.Cab.Operator(style='loader') + P.Body.Dump.ADT hinged on
    the rear frame + P.Load.Heap + 2 x P.Ram.Hydraulic (hoists, spanning the frame / body pin sockets); steering cylinders are glue.
    ORIGIN: ground, centre of the overall length (straight, body down), centreline.
    Params: tilt 0..60 deg body raise; load 0..1 heaped material (rides with the body); steer =
    articulation angle in degrees (+ = left; the tractor yaws, the rear frame stays on the X axis).
    SOCKETS: hitch (articulation axis on the ground), load (tray floor centre, tilts), hinge, tail
    (ground under the dump lip, rotated 180), cab_roof, front (bumper), axle_front / axle_mid /
    axle_rear."""
    tilt = max(0.0, min(60.0, tilt))
    load = max(0.0, min(1.0, load))
    steer = max(-45.0, min(45.0, steer))
    d, w, track = STD["EM_TIRE_D"], STD["EM_TIRE_W"], 2.65
    blen, bw = 6.4, 3.3
    bs = blen / 6.2
    fr = frame_adt_front(tyre_d=d, tyre_w=w, track=track)
    rr = frame_adt_rear(tyre_d=d, tyre_w=w, track=track, hoist_y=round(0.37 * bw + 0.12 * bs, 3))
    body = body_dump_adt(length=blen, width=bw, tilt=tilt, rams=False)
    axle = axle_em(track=track, d=d, w=w)
    cabc = cab_operator(style='loader')
    x_front = sock(fr, "front").x
    x_tail = sock(rr, "hinge").x - 0.21 * blen
    x0 = -(x_front + x_tail) / 2
    fe = b.empty("front", at=(x0, 0, 0), rot=(0, 0, steer))
    re = b.empty("rear", at=(x0, 0, 0))
    b.add(fr, parent=fe)
    b.add(axle, at=sock(fr, "axle"), parent=fe, name="axle_front")
    b.add(cabc, at=sock(fr, "cab"), parent=fe)
    b.add(rr, parent=re)
    b.add(axle, at=sock(rr, "axle_mid"), parent=re, name="axle_mid")
    b.add(axle, at=sock(rr, "axle_rear"), parent=re, name="axle_rear")
    bd = b.add(body, at=sock(rr, "hinge"), parent=re)
    Mf, Mr, Mb = local_matrix(fe), local_matrix(re), local_matrix(bd)
    if load > 0:
        heap = load_heap(length=round(5.0 * bs, 2), width=round(0.82 * bw, 2), height=round(0.26 * bw, 2), seed=2)
        b.attach(heap, to=bd, socket="load", at=(-0.6 * bs, 0, 0.7 * bs), scale=(1, 1, 0.6 + 0.9 * load))
    # hoist cylinders (P.Ram.Hydraulic): frame outriggers -> body hoist lugs
    body0 = body_dump_adt(length=blen, width=bw, tilt=0.0, rams=False)
    for sd in ("l", "r"):
        p0 = Mr @ sock(rr, "hoist_" + sd)
        p1 = Mb @ sock(body, "hoist_" + sd)
        closed = (Mb @ sock(body0, "hoist_" + sd) - p0).length
        _ram_between(b, p0, p1, r=0.14, closed=closed, name="hoist_" + sd)
    _steer_rams(b, "steering", fe, re, fr, rr, 0.06)
    b.socket("hitch", at=(x0, 0, 0))
    Ml = Mb @ sockets(body)["load"]
    b.socket("load", at=Ml.translation, rot=[degrees(a) for a in Ml.to_euler('XYZ')])
    b.socket("hinge", at=Mr @ sock(rr, "hinge"))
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
from mvk.parts.structures import house_machinery, slew_ring, walkway, ladder, mast_aframe
from mvk.parts.giants import stay_between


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
    'load' socket under it), slew (slew axis at the shelf), cab_roof, front (bow face on the ground)."""
    boom_angle = max(5.0, min(25.0, boom_angle))
    slew = max(-90.0, min(90.0, slew))
    steer = max(-25.0, min(25.0, steer))
    bw = 1.4
    th = 1.4
    cw, cdrop = 1.7, 1.3
    fr = frame_surface_miner(track_h=th, chute_w=cw, chute_drop=cdrop)
    trk = track_crawler(length=5.0, height=th, width=1.0)
    drum = drum_cutter(width=4.2, d=1.8)
    conv = conveyor(length=boom, belt_w=bw, incline=boom_angle, legs=False, load=load)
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
    b.add(drum, at=sock(fr, "drum"), parent=root)
    for nm, sg in (("leg_fl", 1), ("leg_fr", 1), ("leg_rl", -1), ("leg_rr", -1)):
        b.add(trk, at=sock(fr, nm), rot=(0, 0, sg * steer), parent=root, name="track_" + nm[4:])
    hs = house_machinery(length=6.0, width=2.9, height=2.2, platform=False)
    b.add(hs, at=sock(fr, "house"), parent=root)
    b.add(cabc, at=sock(fr, "cab"), parent=root)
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
    piv = b.empty("slew", at=ps + Vector((0, 0, zt)), rot=(0, 0, 180 - slew), parent=root)
    zc = g["depth"] + 0.14                                     # belt top above the ring top
    b.add(conv, at=(-tail_off, 0, zc), parent=piv)
    a = radians(boom_angle)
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
    for sy in (1, -1):
        for i, t in enumerate((0.45, 0.8)):
            pt = Vector((t * boom * cos(a) - tail_off, sy * (g["ys"] + 0.02), zc + t * boom * sin(a) - 0.15))
            stay_between(b, apex + Vector((0, sy * 0.25, 0)), pt, r=0.06, parent=piv, name=f"stay_{i}{'l' if sy > 0 else 'r'}")
    Mr, Mp = local_matrix(root), local_matrix(piv)
    b.socket("drum", at=Mr @ sock(fr, "drum"))
    b.socket("discharge", at=Mp @ (Vector((-tail_off, 0, zc)) + sock(conv, "head")))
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
    rotated 180), axle_front, tandem (tandem centre on the ground)."""
    size = str(size)
    if size not in GRADER_SIZES:
        raise ValueError(f"V.Grader size must be one of {sorted(GRADER_SIZES)}")
    c = GRADER_SIZES[size]
    s = c["scale"]
    lift = max(0.0, min(0.5, lift))
    blade_angle = max(-45.0, min(45.0, blade_angle))
    steer = max(-30.0, min(30.0, steer))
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
        yaw = steer if nm[0] == "f" else 0.0
        M = Matrix.Translation(Vector((x0, 0, 0))) @ S @ xform(rot=(0, 0, yaw)) @ sockets(hub)["mount"].inverted()
        ob = b.add(hub, name="wheel_" + nm)
        ob.matrix_basis = M
    b.add(cabc, at=sock(fr, "cab"), parent=root)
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
    bi = b.add(bl, at=ball, rot=(ph, th, 0), parent=root)
    if rip:
        b.add(rip, at=sock(fr, "ripper") + Vector((0, 0, 0.8 * (s - 1))), scale=s, parent=root)
    Mr, Mb = local_matrix(root), local_matrix(bi)
    m = b.buf()
    for sd in ("l", "r"):
        m.ram(Mr @ sock(fr, "lift_" + sd), Mb @ sock(bl, "lift_" + sd), r=0.07 * s, frac=0.6)
    m.ram(Mr @ (sock(fr, "lift_r") + Vector((0, 0.25 * s, 0.1 * s))), Mb @ sock(bl, "shift"), r=0.055 * s, frac=0.6)
    b.commit("rams", m)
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
    cab_roof, rear (tow point, rotated 180), axle_front, axle_rear."""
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
    fe = b.empty("front", at=(x0, 0, 0), rot=(0, 0, steer / 2))
    re = b.empty("rear", at=(x0, 0, 0), rot=(0, 0, -steer / 2))
    b.add(fr, parent=fe)
    b.add(rr, parent=re)
    b.add(axle, at=sock(fr, "axle"), parent=fe, name="axle_front")
    b.add(axle, at=sock(rr, "axle"), parent=re, name="axle_rear")
    b.add(cabc, at=sock(rr, "cab"), parent=re)
    bi = b.add(bl, at=(xt, 0, tz), parent=fe)
    m = b.buf()
    zf = sock(fr, "hitch").z
    for sy in (1, -1):                                 # trunnion brackets hanging from the front frame
        m.extrude([(xt - 0.3, zf), (xt + 0.3, zf), (xt + 0.18, tz - 0.2), (xt - 0.18, tz - 0.2)], 0.14, plane='XZ',
                  at=(0, sy * (sp / 2 - 0.2), 0))
        m.beam((xt, sy * 0.3, zf - 0.1), (xt, sy * (sp / 2 - 0.2), zf - 0.1), 0.4, 0.2)
        m.cyl(0.12, 0.5, axis='Y', at=(xt, sy * (sp / 2 - 0.05), tz), mat="metal", segs=8)
    b.commit("trunnions", m, parent=fe)
    _steer_rams(b, "steering", fe, re, fr, rr, 0.07 * s)
    Mf, Mr = local_matrix(fe), local_matrix(re)
    b.socket("hitch", at=(x0, 0, 0))
    Mb = local_matrix(bi) @ sockets(bl)["blade"]
    b.socket("blade", at=Mb.translation + Vector((0, 0, -0.5)), rot=(0, 0, steer / 2))
    b.socket("cab_roof", at=Mr @ (sock(rr, "cab") + sock(cabc, "roof")))
    b.socket("rear", at=Mr @ sock(rr, "rear"), rot=(0, 0, 180 - steer / 2))
    b.socket("axle_front", at=Mf @ sock(fr, "axle"))
    b.socket("axle_rear", at=Mr @ sock(rr, "axle"))
