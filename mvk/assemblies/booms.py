"""Boom and crane-gear assemblies built from mvk.parts.structures and mvk.parts.bulk:
conveyor boom (stackers, BWE discharge booms, ship loaders), bucket-wheel boom, trolley + spreader."""
from math import sin, cos, radians
from mathutils import Vector
from mvk.core import assembly, STD, sock
from mvk.parts.structures import (boom_lattice, walkway, trolley_crane, spreader_container,
                                  SPREADER_ROPE_X, SPREADER_ROPE_Y)
from mvk.parts.bulk import conveyor, conveyor_geom, bucket_wheel, bucket_wheel_geom
from mvk.parts.giants import livery_house


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _plate(m, a, c, u, v, mat="body"):
    """Slab from point a to point c with half-extent vectors u and v (any orientation)."""
    a, c, u, v = Vector(a), Vector(c), Vector(u), Vector(v)
    vs = [p + u * su + v * sv for p in (a, c) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    m.raw(vs, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], mat=mat)


def _drive_offset(bw, w, h0):
    """Sideways stand-off that puts P.Conveyor's drive unit just outside a boom truss of width w."""
    chord = _clamp(0.08 * h0, 0.18, 0.40)
    k = _clamp(bw / 1.4, 0.7, 1.5)
    return round(max(0.0, w / 2 + chord / 2 + 0.12 - (conveyor_geom(bw)["ys"] + 0.1 + 0.025 * k)), 3)


def _conveyor_boom(b, L, bw, h0, h1, side=1, walk_end=None):
    """Shared: flat-bottomed box lattice boom (length L) wide enough for a belt, + walkway on the +Y
    (side=1) or -Y (side=-1) side from the foot to x=walk_end (default: the lattice tip).
    Returns (lattice instance, lattice collection, boom width, belt-top z)."""
    w = round(bw + 1.3, 3)
    lat_c = boom_lattice(length=round(L, 3), w0=w, h0=round(h0, 3), w1=w, h1=round(h1, 3), align='bottom',
                         tip='frame')
    lat = b.add(lat_c, name="lattice")
    g = conveyor_geom(bw)
    zb = -h0 / 2 + 0.12 + g["depth"]
    foot = sock(lat_c, "top_foot").x
    zw = -h0 / 2 + 0.12
    x0 = foot + 0.15
    x1 = (L - 0.15) if walk_end is None else walk_end
    wl = x1 - x0
    b.add(walkway(length=round(wl, 3), width=0.8, rails='left' if side > 0 else 'right'),
          at=(x0, side * (w / 2 + 0.52), zw), name="walkway")
    m = b.buf()
    n = max(2, int(round(wl / 4.0)))
    for i in range(n + 1):
        x = x0 + 0.15 + (wl - 0.3) * i / n
        m.beam((x, side * w / 2, -h0 / 2), (x, side * (w / 2 + 0.9), zw - 0.14), 0.1, 0.12, up=(1, 0, 0))
    nbr = max(2, int(round((L - foot) / 4.0)))
    for i in range(nbr + 1):                            # belt bearers across the bottom chords
        x = foot + 0.15 + (L - foot - 0.3) * i / nbr
        m.beam((x, -w / 2, -h0 / 2 + 0.05), (x, w / 2, -h0 / 2 + 0.05), 0.12, 0.12, up=(1, 0, 0))
    for x in (x0 + 0.03, x1 - 0.03):                    # end rails closing the walkway
        m.handrail([(x, side * (w / 2 + 0.16), zw), (x, side * (w / 2 + 0.89), zw)], post_every=2.0)
    # trim line along both edges: the bottom chord and the walkway's outer edge
    ch = _clamp(0.08 * h0, 0.18, 0.40)
    m.box((L - foot, 0.05, 0.4), at=((L + foot) / 2, -side * (w / 2 + ch / 2 + 0.03), -h0 / 2 + 0.05), mat="trim")
    m.box((wl, 0.05, 0.35), at=(x0 + wl / 2, side * (w / 2 + 0.95), zw - 0.1), mat="trim")
    b.commit("brackets", m)
    return lat, lat_c, w, zb


@assembly("Boom.Conveyor", show=[{}, dict(length=50, belt_w=1.8, load=True), dict(length=18, belt_w=1.0)])
def boom_conveyor(b, length=30.0, belt_w=1.4, load=False):
    """Conveyor boom: flat-bottomed lattice boom with a troughed belt conveyor running inside it from the
    foot to a head pulley just past the tip, a walkway with handrail along the +Y side, and the belt drive
    on a bracket outside the truss on the -Y side of the tip.  Stacker booms, bucket-wheel-excavator
    discharge booms, ship-loader booms, mobile stackers.
    ORIGIN: boom foot pivot pin centre (pin axis Y); the boom extends +X.  Material runs foot -> tip.
    Extent: x 0 .. length+0.9, y -(belt_w/2+1.9) .. +(belt_w/2+1.6), z -h0/2 .. +h0/2 (+1.1 handrail) where
      h0 = clamp(0.085 length, 2.2, 5.0); the bottom chords are level at z=-h0/2.
    Params: length (foot pin to tip frame), belt_w, load (cargo burden on the belt).
    Sockets: foot (origin), tip (belt discharge point past the head pulley), tail (belt top over the tail
      pulley = feed point near the foot), stay (stay / rope attachment on the top chord at 55 % length),
      stay_tip (top chord at the tip), bottom_tip."""
    L, bw = float(length), float(belt_w)
    h0 = _clamp(0.085 * L, 2.2, 5.0)
    h1 = max(1.9, 0.62 * h0)
    lat, lat_c, w, zb = _conveyor_boom(b, L, bw, h0, h1)
    x0 = 0.75
    cv_c = conveyor(length=round(L + 0.45 - x0, 3), belt_w=bw, legs=False, load=load,
                    drive_offset=_drive_offset(bw, w, h0))
    b.add(cv_c, at=(x0, 0, zb), name="conveyor")
    b.box("lamp", (0.3, 0.7, 0.14), at=(L, 0, -h0 / 2 - 0.1), mat="lens")
    b.light("tip", "mast", at=(L, 0, -h0 / 2 - 0.2), pitch=-75, cd=25000, range=38, color=(0.90, 0.95, 1.00))
    hd = sock(cv_c, "head")
    b.socket("foot", at=(0, 0, 0))
    b.socket("tip", at=(x0 + hd.x, 0, zb))
    b.socket("tail", at=(x0, 0, zb))
    b.socket("stay", at=sock(lat_c, "top_mid"))
    b.socket("stay_tip", at=sock(lat_c, "top_tip"))
    b.socket("bottom_tip", at=sock(lat_c, "bottom_tip"))


@assembly("Boom.BucketWheel", show=[{}, dict(length=40, wheel_d=16, belt_w=1.8), dict(length=20, wheel_d=6, belt_w=1.0)])
def boom_bucket_wheel(b, length=25.0, wheel_d=10.0, belt_w=1.4, buckets=None):
    """Bucket-wheel boom: lattice boom ending in a plate-girder boom HEAD, belt conveyor inside, bucket
    wheel at the head.  The wheel axis is horizontal and perpendicular to the boom; the wheel sits on the
    +Y side of the head beside the belt (as in reality) with its shaft running THROUGH the head at mid
    depth (bearing blocks on both head plates) to the gearbox + motor on the -Y side.  A stationary ring
    chute inside the open side of the wheel holds the material in the buckets until the top, and a side
    chute slides it over the head plate onto the belt, which starts just behind the shaft and runs BACK
    to the foot (belt drive on the +Y side at the foot).  The walkway is on the -Y (drive) side and stops
    short of the wheel gearbox; nothing but the wheel is on +Y near the head.  At least 0.3 wheel_d of the
    wheel hangs below the boom.  Bucket-wheel excavators, bucket-wheel reclaimers / stacker-reclaimers.
    ORIGIN: boom foot pivot pin centre (pin axis Y); the boom extends +X.
    Extent: x 0 .. length-0.6+wheel_d/2, y -(belt_w/2+1.1+0.25 wheel_d) .. +(belt_w/2+0.95+0.15 wheel_d),
      z: boom -h0/2 .. +h0/2 with h0 = max(2.6, 0.1 length, 0.3 wheel_d); wheel centre at
      z = -h0/2 + h1/2 (h1 = head depth = about 0.22 wheel_d), wheel +-wheel_d/2 about that.
    Params: length (foot pin to 0.6 m beyond the wheel shaft), wheel_d (diameter over the cutting lips),
      belt_w, buckets (count; None = about 0.8 wheel_d + 2, i.e. 7 at d=6, 10 at d=10, 15 at d=16).
    Sockets: foot (origin), tip (wheel centre), wheel_bottom (lowest cutting point), wheel_front (most
      forward cutting point), discharge (belt discharge point at the foot end), stay (lattice top chord at
      55 %), stay_tip (lattice top chord where the head starts), stay_head (top of the head plates just
      behind the shaft, y=0), gearbox (wheel gearbox centre on -Y)."""
    L, bw, d = float(length), float(belt_w), float(wheel_d)
    nb = int(buckets) if buckets else int(_clamp(round(d * 0.8 + 2), 6, 20))
    wg = bucket_wheel_geom(d, nb)
    wb, wr = wg["wb"], wg["wr"]
    h0 = max(2.6, 0.1 * L, 0.3 * d)
    h1 = min(_clamp(0.22 * d, 1.6, 0.7 * h0), 0.4 * d)   # head depth: >= 0.3 d of wheel stays below the boom
    xw = L - 0.6                                         # wheel shaft
    hl = min(0.6 * d, 0.4 * L)                           # plate head length behind the shaft
    Ll = xw - hl
    zbot, zw = -h0 / 2, -h0 / 2 + h1 / 2
    ztop = zbot + h1
    zhp = zw + 0.32 * h1                                 # top of the head plates near the shaft
    lat, lat_c, w, zb = _conveyor_boom(b, Ll, bw, h0, h1, side=-1, walk_end=xw - 0.45 * d - 0.4)
    # belt runs head -> foot, starting just behind the wheel shaft
    rp = conveyor_geom(bw)["rp"]
    xh, xt = 1.4, xw - 0.035 * d - rp - 0.3
    cv_c = conveyor(length=round(xt - xh, 3), belt_w=bw, legs=False, drive_offset=_drive_offset(bw, w, h0))
    b.add(cv_c, at=(xt, 0, zb), rot=(0, 0, 180), name="conveyor")
    # wheel
    yw = w / 2 + 0.3 + wb / 2
    sh = yw + w / 2 + 0.45
    wh_c = bucket_wheel(d=d, buckets=nb, shaft=round(sh, 3))
    b.add(wh_c, at=(xw, yw, zw), name="wheel")
    m = b.buf()
    # boom head: two plate girders from the lattice tip to a nose around the shaft
    prof = [(Ll - 0.1, zbot - 0.06), (xw - 0.02 * d, zbot - 0.06), (xw + 0.1 * d, zw - 0.08 * d),
            (xw + 0.1 * d, zw + 0.08 * d), (xw + 0.02 * d, zhp), (xw - 0.36 * d, zhp), (Ll + 0.08 * hl, ztop + 0.06),
            (Ll - 0.1, ztop + 0.06)]
    for s in (-1, 1):
        m.extrude(prof, 0.14, plane='XZ', at=(0, s * w / 2, 0))
        m.box((0.18 * d, 0.36, 0.15 * d), at=(xw, s * (w / 2 + 0.05), zw))                  # bearing block
        m.cyl(0.06 * d, 0.5, axis='Y', at=(xw, s * (w / 2 + 0.05), zw), mat="metal", segs=10)
        m.beam((Ll - 0.1, s * w / 2, ztop + 0.06), (Ll + 0.08 * hl, s * w / 2, ztop + 0.06), 0.3, 0.08)   # flanges
        m.beam((xw - 0.36 * d, s * w / 2, zhp), (xw + 0.02 * d, s * w / 2, zhp), 0.3, 0.08)
        m.beam((Ll + 0.08 * hl, s * w / 2, ztop + 0.06), (xw - 0.36 * d, s * w / 2, zhp), 0.3, 0.08)
    ncr = max(2, int(round(hl / 2.5)))
    for i in range(ncr + 1):                             # cross members under the belt
        x = Ll + 0.3 + (xw - 0.04 * d - Ll - 0.3) * i / ncr
        m.beam((x, -w / 2, zbot + 0.05), (x, w / 2, zbot + 0.05), 0.16, 0.16, up=(1, 0, 0))
    m.beam((xw + 0.07 * d, -w / 2, zw - 0.045 * d), (xw + 0.07 * d, w / 2, zw - 0.045 * d), 0.16, 0.16, up=(1, 0, 0))
    m.beam((Ll + 0.04 * hl, -w / 2, ztop), (Ll + 0.04 * hl, w / 2, ztop), 0.16, 0.16, up=(1, 0, 0))
    # torque arm from the -Y head plate to the wheel gearbox
    yg = -(w / 2 + 0.45 + 0.03 * d)
    m.beam((xw - 0.2 * d, -w / 2, zw - 0.02 * d), (xw - 0.2 * d, yg, zw - 0.02 * d), 0.2, 0.2, up=(1, 0, 0))
    # stationary ring chute inside the open (-Y) side of the wheel: front (-25 deg) to just past the top
    ri = wg["Rr"] - wg["tr"] - 0.1
    ya, yb = -wr / 2 - 0.12, 0.05 * wr
    m.lathe([(ri - 0.05, ya), (ri + 0.03, ya), (ri + 0.03, yb), (ri - 0.05, yb), (ri - 0.05, ya)], axis='Y',
            at=(xw, yw, zw), rot=(0, 25, 0), arc=125.0, segs=10, caps=False, mat="worn")
    for ang in (-12, 40, 88):                            # arms carrying the ring chute off the head plate
        ca, sa = cos(radians(ang)), sin(radians(ang))
        m.beam((xw + 0.3 * ri * ca, w / 2 + 0.07, zw + min(0.3 * ri * sa, 0.3 * h1)),
               (xw + ri * ca, yw + ya + 0.06, zw + ri * sa), 0.14, 0.14)
    # side chute: from inside the ring (upper rear quadrant), over the +Y head plate, down onto the belt
    cw = 0.34 * ri
    hs = _clamp(0.1 * ri, 0.25, 0.6)
    p_hi = Vector((xw - 0.46 * ri, yw - 0.1 * wr, zw + 0.655 * ri))
    p_lo = Vector((min(xw - 0.46 * ri, xt + 0.3 * rp - cw / 2), 0.15 * bw, zb + 0.3))
    dirv = (p_lo - p_hi).normalized()
    nrm = Vector((1, 0, 0)).cross(dirv)
    if nrm.z < 0:
        nrm = -nrm
    nrm.normalize()
    e = Vector((cw / 2, 0, 0))
    _plate(m, p_hi, p_lo, e, nrm * 0.04, mat="worn")
    for s in (-1, 1):
        _plate(m, p_hi + e * s + nrm * hs / 2, p_lo + e * s + nrm * hs / 2, Vector((0.035, 0, 0)), nrm * hs / 2,
               mat=["body"] * 3 + (["worn", "body", "body"] if s < 0 else ["body", "body", "worn"]))      # bare inside
    t = (p_hi.y - w / 2) / max(0.01, p_hi.y - p_lo.y)   # prop where the chute crosses the head plate
    pc = p_hi.lerp(p_lo, t)
    for s in (-1, 1):
        m.beam((pc.x + s * cw * 0.4, w / 2, zhp), (pc.x + s * cw * 0.4, w / 2, pc.z), 0.12, 0.12, up=(1, 0, 0))
    b.commit("head", m)
    b.box("lamp", (0.14, 0.4, 0.3), at=(xw - 0.55 * d - 0.52, w / 2 + 0.2, zbot - 0.05), mat="lens")
    b.light("wheel", "flood", at=(xw - 0.55 * d - 0.5, w / 2 + 0.2, zbot), pitch=-25, yaw=8, cd=16000, range=round(1.2 * d + 14))
    hd = sock(cv_c, "head")
    b.socket("foot", at=(0, 0, 0))
    b.socket("tip", at=(xw, yw, zw))
    b.socket("wheel_bottom", at=(xw, yw, zw - d / 2))
    b.socket("wheel_front", at=(xw + d / 2, yw, zw))
    b.socket("discharge", at=(xt - hd.x, 0, zb))
    b.socket("stay", at=sock(lat_c, "top_mid"))
    b.socket("stay_tip", at=sock(lat_c, "top_tip"))
    b.socket("stay_head", at=(xw - 0.2 * d, 0, zhp))
    dr = sock(wh_c, "drive")
    b.socket("gearbox", at=(xw + dr.x, yw + dr.y, zw + dr.z))


@assembly("Trolley.Spreader", show=[{}, dict(drop=22.0, length=20), dict(drop=6.0, length=40, machinery=False,
                                                                      cab_mount=False)])
def trolley_spreader(b, drop=10.0, length=40, machinery=True, cab_mount=True, flippers='up', cab_drop=3.0):
    """Container-crane trolley with the spreader hanging below it on four pairs of hoist ropes.  The
    trolley travels along X (the crane boom); the spreader / container long axis is along Y, i.e.
    parallel to the quay, as on a ship-to-shore or yard gantry crane.
    ORIGIN: trolley centre at RAIL LEVEL (wheel treads; rails at y=+-3.0).
    Extent: x +-2.7 (cab arm to -5.1), y +-(container length/2 + 0.3) or +-3.3 if wider, z -drop .. +3.7
      (cab hanger down to -cab_drop).
    Params: drop (rail level down to the UNDERSIDE of the spreader = top of the container being carried),
      length 20 | 40 | 45 (spreader size, feet), machinery (machinery house on the trolley), cab_mount
      (rear cab hanger), flippers 'up' | 'down', cab_drop (rail level down to the cab roof, see
      P.Trolley.Crane).
    Sockets: spreader_bottom (0, 0, -drop; rotated so that a container attached by its top-centre lies along
      Y), spreader_top (top centre of the headblock, same rotation), top (trolley deck centre), ropes;
      with cab_mount: cab (cab FLOOR centre: attach P.Cab.Operator by its origin) and cab_roof."""
    drop = max(3.0, float(drop))
    tr_c = trolley_crane(width=6.0, length=5.0, machinery=machinery, cab_mount=cab_mount, cab_drop=cab_drop)
    b.add(tr_c, name="trolley")
    if machinery:                           # paintwork on the house (3.4 x 3 x 2.6 on the trolley deck)
        p = b.buf()
        livery_house(p, sock(tr_c, "top"), 3.4, 3.0, 2.6)
        b.commit("livery", p)
    sp_c = spreader_container(length=length, flippers=flippers)
    sp = b.joint("spreader", "up", at=(0, 0, -drop), max=-3.0, rate=2.5)
    b.add(sp_c, rot=(0, 0, 90), name="spreader", parent=sp)
    top = sock(sp_c, "head").z
    up_ = sock(tr_c, "rope_fl")
    rope = b.buf()                          # one unit-length rope, stretched between its two ends
    rope.beam((0, 0, 0), (1, 0, 0), 0.09, 0.09, mat="dark")
    n = 0
    for sx in (-1, 1):
        for sy in (-1, 1):
            ux, uy, uz = sx * abs(up_.x), sy * abs(up_.y), up_.z + 0.3
            lx, ly, lz = sx * SPREADER_ROPE_Y, sy * SPREADER_ROPE_X, -drop + top - 0.36
            for dx in (-0.3, 0.3):
                end = f"rope_end_{n}"
                rope = b.aimed(f"rope_{n}", rope, (ux + dx * 1.2, uy, uz), (lx + dx, ly, lz), end, stretch=True)
                b.rig(b.empty(end, at=(lx + dx, ly, top - 0.36), parent=sp), name=end)
                n += 1
    b.socket("spreader_bottom", at=(0, 0, -drop), rot=(0, 0, 90))
    b.socket("spreader_top", at=(0, 0, -drop + top), rot=(0, 0, 90))
    b.socket("ropes", at=(0, 0, 0.22))
    b.socket("top", at=sock(tr_c, "top"))
    if cab_mount:
        b.socket("cab", at=sock(tr_c, "cab"))
        b.socket("cab_roof", at=sock(tr_c, "cab_roof"))
