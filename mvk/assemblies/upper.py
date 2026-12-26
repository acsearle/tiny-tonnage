"""Slewing upper structures ("uppers") for crawler machines: the revolving deck with its engine house,
operator cab, counterweight and the boom-foot brackets - plus the two stationary bases an upper can stand
on instead of (or on top of) a crawler undercarriage: A.Pylon.Slew and A.Undercarriage.Pedestal.

Every upper has its ORIGIN on the slew axis at the underside of the revolving deck, i.e. it sits directly
on the "slew" socket of A.Undercarriage.Crawler / A.Undercarriage.Pedestal / A.Pylon.Slew, front = +X.
All of them export "slew" (the origin) and "boom_pivot" (boom foot pin, pin axis Y) - attach an A.Arm.* /
P.Boom.* there.
"""
from math import sin, cos, radians, asin, degrees, atan2, hypot
from mathutils import Vector
from mvk.core import assembly, STD, sock, xform
from mvk.parts.structures import (house_machinery, counterweight, mast_aframe, stairs, ladder, winch_drum,
                                  slew_ring)
from mvk.parts.cabs import cab_operator
from mvk.parts.shovel_rope import boom_rope_shovel_gauge
from mvk.parts.giants import livery_house


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _boarding_stairs(b, top, rise, run, width, yaw, state):
    """Hinged boarding stairway (P.Stairs) whose upper landing is at `top`; the flight climbs towards
    `yaw` (degrees about Z; 0 = climbing +X).  state 'down' = lowered for boarding, 'up' = swung up to
    horizontal at landing level (travel / slewing position), None = omitted."""
    if state is None:
        return None
    if state not in ('down', 'up'):
        raise ValueError("stairs must be 'down', 'up' or None")
    st = stairs(rise=round(rise, 2), run=round(run, 2), width=width)
    pitch = degrees(atan2(rise, run)) if state == 'up' else 0.0
    R = xform(rot=(0, pitch, yaw))
    at = Vector(top) - R @ sock(st, "top")
    return b.add(st, at=at, rot=(0, pitch, yaw), name="stairs")


def _stripe(m, x0, x1, y, z0, z1, sides=(-1, 1), yc=0.0):
    """Band of the second paint colour along the side walls at yc +- y, proud of the wall posts."""
    for s in sides:
        m.box((x1 - x0, 0.09, z1 - z0), at=((x0 + x1) / 2, yc + s * (y + 0.01), (z0 + z1) / 2), mat="trim")


def _cab_roof(b, at, scale):
    """White sun shield on the roof of a P.Cab.Operator() standing at `at` with that scale."""
    m = b.buf()
    sx, sy, sz = scale
    m.box((1.74 * sx, 1.32 * sy, 0.08 * sz), at=(at[0] - 0.11 * sx, at[1], at[2] + 1.94 * sz), origin='b', mat="white",
          taper=(0.97, 0.95))
    b.commit("sun_roof", m)


def _lamp(m, x, y, z, w=0.4, back=False):
    """Floodlight housing with its lens, facing forward (back=True: to the rear)."""
    d = -1 if back else 1
    m.box((0.16, w, 0.26), at=(x, y, z), mat="dark")
    m.box((0.04, w - 0.08, 0.18), at=(x + d * 0.09, y, z), mat="lens")


def _foot_plates(m, bx, by, bz, rx, rz, zt, gap, r, t, back=None, mat="body"):
    """Pair of boom-foot bracket plates (side profile in XZ) at y = by +- gap: they rise from the deck top
    `zt` to the boom foot pin (bx, bz) and reach forward / down to the boom-cylinder base pin (rx, rz)."""
    zb = min(zt, rz - 1.2 * r)
    xb = bx - (back if back is not None else 1.1 * (bz - zt) + r)
    prof = [(xb, zt + 0.02), (bx - r, bz + 0.5 * r), (bx - 0.3 * r, bz + r), (bx + 0.7 * r, bz + 0.75 * r),
            (rx + 1.1 * r, rz + 0.7 * r), (rx + 1.1 * r, zb), (xb, zb)]
    for sy in (-1, 1):
        m.extrude(prof, t, plane='XZ', at=(0, by + sy * gap, 0), mat=mat)
        m.cyl(0.55 * r, t + 0.08, axis='Y', at=(bx, by + sy * gap, bz), segs=10, mat="metal")
    m.box((0.5 * r, 2 * gap, 0.5 * r), at=(xb + 0.4 * r, by, zt + 0.3 * r), mat=mat)
    return xb


# ==============================================================================================
# excavator / material handler upper (20 - 100 t class)
# ==============================================================================================
@assembly("Upper.Excavator", show=[{}, dict(width=3.2, tail=3.7, cab_raise=2.4, ram_dx=0.95, ram_dz=-0.74)])
def upper_excavator(b, width=3.0, tail=3.4, front=1.45, house_h=1.45, cab_raise=0.0, riser=None,
                    boom_x=0.40, boom_y=-0.20, boom_z=0.95, ram_dx=0.78, ram_dz=-0.55, ram_y=0.45):
    """Hydraulic excavator / material-handler upper structure: revolving deck, P.House.Machinery engine hood
    across the rear, cast P.Counterweight on the tail, P.Cab.Operator at the front left, tank / tool boxes
    with steps and handrail at the front right, and the boom-foot bracket between them.  With cab_raise > 0
    (or riser=True) the cab rides on a hydraulic parallelogram riser (material handler "elevating cab").
    Defaults ~ 30-36 t excavator (CAT 336); details scale with width/3.
    ORIGIN: slew axis at the underside of the deck (= undercarriage "slew" socket), front +X.
    Extent (default): x -tail..front (-3.4..1.45), y +-width/2, z 0..2.3 (cab roof 2.23; house top 1.67).
      With the cab raised 2.4 m (second show config) z ..4.9.
    Parameters: width; tail = tail swing radius; front = deck front; house_h = engine hood height;
      cab_raise = cab lift above its seat in metres (0..2.5*width/3), riser = force the riser linkage on/off;
      boom_x/_y/_z = boom foot pin (0.2 m right of the centreline so the boom cylinders clear the cab);
      ram_dx/ram_dz = boom-cylinder base pin relative to the foot pin (pass the
      arm's "ram_boom_base" socket) and ram_y = half spacing of the cylinder pair.
    Sockets: slew (origin), boom_pivot, cab (cab floor centre, follows cab_raise), cab_roof, counterweight
      (top centre of the counterweight), house_roof, rear (tail end at deck level, facing -X)."""
    k = width / 3.0
    t = 0.18 * k                                   # deck thickness
    cw_l = 0.9 * k
    ck = _clamp(k, 0.95, 1.25)                     # the operator does not scale much
    cab = cab_operator()
    cab_w = 0.75 * STD["OPCAB_W"] * ck             # narrowed cab (~1.0 m, like the real thing)
    cab_l = STD["OPCAB_L"] * ck
    cx = front - 0.08 - cab_l / 2
    cy = width / 2 - 0.03 - cab_w / 2
    cab_rear = cx - cab_l / 2
    xh0, xh1 = -tail + cw_l, cab_rear - 0.10
    rx, rz = boom_x + ram_dx, boom_z + ram_dz
    r = 0.20 * k

    m = b.buf()
    # revolving frame / deck (plan polygon, chamfered front corners)
    ch = 0.28 * k
    plan = [(xh0, -width / 2), (front - ch, -width / 2), (front, -width / 2 + ch), (front, width / 2 - ch),
            (front - ch, width / 2), (xh0, width / 2)]
    m.extrude(plan, t, plane='XY', at=(0, 0, 0), center=False, mat="dark")
    m.box((xh1 - xh0 + 0.3, width - 0.04, 0.05), at=((xh0 + xh1) / 2, 0, t + 0.02), mat="dark")
    # boom foot bracket (its nose carries the boom-cylinder base pins)
    _foot_plates(m, boom_x, boom_y, boom_z, rx, rz, t, 0.34 * k, r, 0.07 * k)
    m.cyl(0.07 * k, 2 * ram_y + 0.3 * k, axis='Y', at=(rx, boom_y, rz), segs=8, mat="metal")
    m.box((max(0.3, rx + 1.1 * r - front + 0.3), 2 * ram_y + 0.3 * k, t), at=((rx + 1.1 * r + front - 0.3) / 2, boom_y, t / 2), mat="dark")
    # right-hand front: hydraulic / fuel tank block, lower tool box as a step, handrail
    y_in = boom_y - 0.34 * k - 0.28 * k           # inner face (clear of the boom cylinders)
    y_in = min(y_in, boom_y - ram_y - 0.16 * k)
    y_out = -width / 2 + 0.03
    bw = y_in - y_out
    xt1 = front - 0.95 * k
    m.box((xt1 - xh1, bw, 0.72 * house_h), at=((xh1 + xt1) / 2, (y_in + y_out) / 2, t), origin='b')
    m.box((xt1 - xh1 - 0.1, bw - 0.1, 0.04), at=((xh1 + xt1) / 2, (y_in + y_out) / 2, t + 0.72 * house_h), origin='b', mat="dark")
    m.cyl(0.07 * k, 0.08, axis='Z', at=(xh1 + 0.3 * k, y_in - 0.25 * k, t + 0.72 * house_h + 0.08), segs=8, mat="metal")
    m.box((0.62 * k, bw, 0.36 * house_h), at=(xt1 + 0.33 * k, (y_in + y_out) / 2, t), origin='b')
    m.box((0.5 * k, bw - 0.1, 0.03), at=(xt1 + 0.33 * k, (y_in + y_out) / 2, t + 0.36 * house_h), origin='b', mat="dark")
    m.handrail([(xt1 + 0.6 * k, y_out + 0.05, t + 0.36 * house_h), (xt1 + 0.02, y_out + 0.05, t + 0.72 * house_h),
                (xh1 + 0.1, y_out + 0.05, t + 0.72 * house_h)], h=0.75, t=0.045, post_every=1.2)
    eave = t + 0.04 + house_h - 0.03 * (width - 0.08)
    _stripe(m, xh0, xh1, (width - 0.08) / 2, eave - 0.24 * k, eave - 0.05)
    # cab plinth
    if cab_raise <= 0 and not riser:
        m.box((cab_l - 0.1, cab_w - 0.06, 0.05), at=(cx, cy, t), origin='b', mat="dark")
    b.commit("deck", m)

    # engine hood and counterweight (kit parts)
    hl = xh1 - xh0
    hs = b.add(house_machinery(length=round(hl, 3), width=round(width - 0.08, 3), height=house_h, platform=False),
               at=((xh0 + xh1) / 2, 0, t + 0.04), name="house")
    b.rig(b.empty("smoke", at=((xh0 + xh1) / 2 - 0.3 * hl, -0.25 * width, t + 0.04 + house_h + 0.5)), name="smoke", rate=0.2)
    cw = counterweight(length=round(cw_l, 3), width=width, height=round(house_h + 0.12 * k, 3), style='cast', mat="trim")
    b.add(cw, at=(-tail + cw_l / 2, 0, 0.06 * k), name="counterweight")

    # cab, optionally on the parallelogram riser
    z_seat = t + 0.05
    use_riser = (cab_raise > 0) if riser is None else riser
    cz, cxx = z_seat, cx
    if use_riser:
        lk, a1 = 2.0 * k, 40.0
        raise_ = _clamp(cab_raise, 0.0, 2 * lk * sin(radians(a1)))
        q0 = (cab_rear, z_seat + 0.30)                              # lower link pin on the cab frame (lowered)
        p0 = (q0[0] - lk * cos(radians(a1)), q0[1] + lk * sin(radians(a1)))   # frame pivot on the riser tower
        a = degrees(asin(-sin(radians(a1)) + raise_ / lk))
        q = (p0[0] + lk * cos(radians(a)), p0[1] + lk * sin(radians(a)))
        cxx, cz = cx + q[0] - q0[0], z_seat + q[1] - q0[1]
        g = b.buf()
        dz = 0.50 * k                                               # spacing of the two parallel links
        yl = cab_w / 2 - 0.16
        # tower on the deck (through the hood's left front corner), cab back frame, links, lift cylinder
        g.box((0.5 * k, cab_w - 0.1, p0[1] + dz + 0.15 - t), at=(p0[0], cy, t), origin='b')
        g.box((0.16, cab_w - 0.1, 1.2 * ck), at=(q[0] - 0.08, cy, cz - 0.05), origin='b', mat="dark")
        g.box((cab_l, cab_w - 0.06, 0.12), at=(cxx, cy, cz - 0.12), origin='b', mat="dark")
        for sy in (-1, 1):
            for o in (0.0, dz):
                g.beam((p0[0], cy + sy * yl, p0[1] + o), (q[0], cy + sy * yl, q[1] + o), 0.10, 0.20 * k, up=(0, 1, 0))
        for o in (0.0, dz):
            g.cyl(0.07, cab_w - 0.04, axis='Y', at=(p0[0], cy, p0[1] + o), segs=8, mat="metal")
            g.cyl(0.07, cab_w - 0.04, axis='Y', at=(q[0], cy, q[1] + o), segs=8, mat="metal")
        rb = (p0[0] + 0.35 * k, cy, t + 0.25)
        rt = (p0[0] + 0.62 * lk * cos(radians(a)), cy, p0[1] + 0.62 * lk * sin(radians(a)))
        g.ram(rb, rt, r=0.08 * k)
        b.commit("riser", g)
    b.add(cab, at=(cxx, cy, cz), scale=(ck, 0.75 * ck, ck), name="cab")
    _cab_roof(b, (cxx, cy, cz), (ck, 0.75 * ck, ck))

    b.socket("slew")
    b.socket("boom_pivot", at=(boom_x, boom_y, boom_z))
    b.socket("cab", at=(cxx, cy, cz))
    b.socket("cab_roof", at=(cxx, cy, cz + STD["OPCAB_H"] * ck))
    b.socket("counterweight", at=(-tail + cw_l / 2, 0, 0.06 * k + house_h + 0.12 * k))
    b.socket("house_roof", at=((xh0 + xh1) / 2, 0, t + 0.04 + house_h))
    b.socket("rear", at=(-tail, 0, t), rot=(0, 0, 180))


# ==============================================================================================
# mining hydraulic shovel / excavator upper (400 - 800 t class)
# ==============================================================================================
@assembly("Upper.Mining", show=[{}])
def upper_mining(b, width=7.6, tail=7.0, front=3.4, house_h=3.0, cab_z=3.3, boom_x=1.6, boom_z=1.75,
                 ram_dx=1.56, ram_dz=-1.56, ram_y=1.24, boom_gap=1.25, stairs='down'):
    """Upper structure of a 400-800 t mining hydraulic shovel (CAT 6060 / Liebherr R9800 class): deep
    revolving platform, twin-engine power house (P.House.Machinery) across the rear with a railed roof
    walkway, slab P.Counterweight on the tail, oil-cooler module at the front right, and at the front left
    a cab riser module carrying the P.Cab.Operator ~6 m above ground (eye height ~7.5 m), a hinged boarding
    stairway (P.Stairs) on the left side and a P.Ladder up to the cab deck.  The boom foot bracket stands between
    the two front modules.
    ORIGIN: slew axis at the underside of the platform (= undercarriage "slew" socket), front +X.
    Extent (default): x -7.0..3.75 (ram nose), y -3.85..+3.85 (boarding stairs to +6.1; raised +7.1),
      z -0.3..5.85 (the lowered stairs hang down to -1.6, i.e. ~1 m above ground on 2.2 m crawlers).
    Parameters: width, tail (tail swing radius), front, house_h (power house height), cab_z (cab floor
      above the origin), boom_x / boom_z (boom foot pin), ram_dx / ram_dz / ram_y (boom-cylinder base pin
      relative to the foot pin and its half spacing - pass the arm's "ram_boom_base" socket), boom_gap =
      half distance between the boom-foot bracket plates; stairs = 'down' (lowered for boarding - only
      clear of the crawlers with the upper in line with them), 'up' (swung up to horizontal at platform
      level: the slewing / working position) or None.
    Sockets: slew (origin), boom_pivot, cab (cab floor centre), cab_roof, house_roof, counterweight, rear,
      stairs_top (boarding landing at platform level on the left side)."""
    stairs_state = stairs
    t = 0.9                                         # platform depth
    cw_l = 1.7
    xh0 = -tail + cw_l
    mod_w = width / 2 - boom_gap - 0.55            # width of the two front modules
    xh1 = min(-0.2, boom_x - 1.1 * (boom_z - t) - 0.9)   # power house front wall
    rx, rz = boom_x + ram_dx, boom_z + ram_dz
    r = 0.42

    m = b.buf()
    ch = 0.6
    plan = [(xh0, -width / 2), (front - ch, -width / 2), (front, -width / 2 + ch), (front, width / 2 - ch),
            (front - ch, width / 2), (xh0, width / 2)]
    m.extrude(plan, t, plane='XY', center=False, mat="dark")
    m.box((front - xh0 - 0.6, width + 0.1, 0.12), at=((front + xh0) / 2 - 0.3, 0, t - 0.2), mat="body")
    # boom-foot bracket and the centre well between the modules
    _foot_plates(m, boom_x, 0, boom_z, rx, rz, t, boom_gap, r, 0.16, back=2.2)
    m.cyl(0.16, 2 * ram_y + 0.6, axis='Y', at=(rx, 0, rz), segs=8, mat="metal")
    nose = rx + 1.1 * r
    if nose > front - 0.2:
        m.box((nose - front + 0.6, 2 * ram_y + 0.7, t), at=((nose + front - 0.6) / 2, 0, t / 2), mat="dark")
    # cab riser module (front left): electrical / hydraulic room under the cab
    ym = boom_gap + 0.55 + mod_w / 2
    rl = front - 0.15 - xh1
    rh = cab_z - t
    m.box((rl, mod_w, rh - 0.12), at=(xh1 + rl / 2, ym, t), origin='b')
    m.box((rl + 0.5, mod_w + 0.1, 0.12), at=(xh1 + rl / 2 + 0.25, ym, cab_z - 0.12), origin='b', mat="dark")
    m.box((0.9, 0.04, 1.9), at=(xh1 + 0.9, ym + mod_w / 2 + 0.01, t + 0.05), origin='b', mat="dark")
    m.box((1.2, 0.04, 0.7), at=(xh1 + rl - 1.0, ym + mod_w / 2 + 0.01, t + 1.2), origin='b', mat="dark")
    m.handrail([(xh1 + 0.1, ym + mod_w / 2, cab_z), (front + 0.05, ym + mod_w / 2, cab_z),
                (front + 0.05, ym - mod_w / 2 + 0.1, cab_z)], h=1.0, t=0.06, post_every=1.6)
    # oil-cooler module (front right): louvred box with fans on top
    cl, chh = 3.0, min(house_h, 2.6)
    cxm = xh1 + cl / 2
    m.box((cl, mod_w, chh), at=(cxm, -ym, t), origin='b')
    for i in (-1, 1):
        m.box((1.1, 0.05, chh - 0.8), at=(cxm + i * 0.7, -ym - mod_w / 2 - 0.01, t + 0.4), origin='b', mat="dark")
        m.cyl(0.55, 0.12, axis='Z', at=(cxm + i * 0.72, -ym, t + chh + 0.06), segs=12, mat="dark")
    m.box((cl + 0.1, mod_w + 0.1, 0.06), at=(cxm, -ym, t + chh - 0.03), mat="dark")
    # front-right walkway deck with handrail
    m.handrail([(xh1 + cl, -width / 2 + 0.05, t), (front - ch, -width / 2 + 0.05, t), (front - 0.05, -width / 2 + ch, t),
                (front - 0.05, -boom_gap - 0.6, t)], h=1.0, t=0.06, post_every=1.5)
    # roof walkway rail round the power house, exhaust stacks + air cleaners
    zr = t + house_h
    hw = width / 2 - 0.25
    m.handrail([(xh0 + 0.2, hw, zr - 0.25), (xh1 - 0.2, hw, zr - 0.25)], h=1.0, t=0.06, post_every=1.8)
    m.handrail([(xh0 + 0.2, -hw, zr - 0.25), (xh1 - 0.2, -hw, zr - 0.25)], h=1.0, t=0.06, post_every=1.8)
    m.handrail([(xh0 + 0.2, -hw, zr - 0.25), (xh0 + 0.2, hw, zr - 0.25)], h=1.0, t=0.06, post_every=1.8)
    for sy in (-1, 1):
        m.cyl(0.22, 1.5, axis='Z', at=(xh0 + 1.6, sy * 1.6, zr + 0.5), segs=10, mat="metal")
        m.cyl(0.38, 0.8, axis='Z', at=(xh0 + 3.0, sy * 2.4, zr + 0.25), segs=10, mat="dark")
        name = "smoke" if sy < 0 else "smoke2"
        b.rig(b.empty(name, at=(xh0 + 1.6, sy * 1.6, zr + 1.3)), name=name, rate=0.3)
    # paint band round house, cooler and cab riser; floodlights
    _stripe(m, xh0, xh1, width / 2 - 0.1, t + 0.42, t + 0.8)
    _stripe(m, xh1, xh1 + rl, ym + mod_w / 2 - 0.02, t + 0.42, t + 0.8, sides=(1,))
    _stripe(m, xh1, xh1 + cl, ym + mod_w / 2 - 0.02, t + 0.42, t + 0.8, sides=(-1,))
    _lamp(m, front + 0.42, ym, cab_z - 0.2, 0.9)
    _lamp(m, xh1 + cl + 0.06, -ym, t + chh - 0.2, 0.9)
    for sy in (-1, 1):
        _lamp(m, -tail - 0.06, sy * 2.2, t + house_h - 0.6, 0.5, back=True)
    b.commit("platform", m)
    b.light("flood_l", "flood", at=(front + 0.1, ym, cab_z - 0.2), pitch=-22, yaw=6, cd=16000, range=36)
    b.light("flood_r", "flood", at=(xh1 + cl + 0.1, -ym, t + chh), pitch=-22, yaw=-6, cd=16000, range=36)
    b.light("flood_rear", "flood", at=(-tail - 0.1, 0, t + house_h), pitch=-40, yaw=180, range=24)

    hl = xh1 - xh0
    b.add(house_machinery(length=round(hl, 3), width=round(width - 0.2, 3), height=house_h, platform=False),
          at=((xh0 + xh1) / 2, 0, t), name="house")
    b.add(counterweight(length=cw_l, width=round(width - 0.4, 3), height=round(house_h + 0.9, 3), style='cast',
                        mat="body", band=(round(t + 0.72, 3), round(t + 1.1, 3))),
          at=(-tail + cw_l / 2, 0, -0.3), name="counterweight")
    ck = 1.25
    cabx = front - 0.15 + 0.35 - STD["OPCAB_L"] * ck / 2
    b.add(cab_operator(), at=(cabx, ym + 0.1, cab_z), scale=(ck, ck * 1.15, ck), name="cab")
    _cab_roof(b, (cabx, ym + 0.1, cab_z), (ck, ck * 1.15, ck))
    # boarding stairs on the left, ladder from the platform to the cab deck
    st_top = (xh1 - 1.4, width / 2 + 0.05, t)
    _boarding_stairs(b, st_top, 2.4, 2.2, 0.8, -90, stairs_state)
    b.add(ladder(height=round(rh, 2), cage=False), at=(xh1, ym - 0.3, t), rot=(0, 0, 180), name="ladder")

    b.socket("slew")
    b.socket("boom_pivot", at=(boom_x, 0, boom_z))
    b.socket("cab", at=(cabx, ym + 0.1, cab_z))
    b.socket("cab_roof", at=(cabx, ym + 0.1, cab_z + STD["OPCAB_H"] * ck))
    b.socket("house_roof", at=((xh0 + xh1) / 2, 0, zr))
    b.socket("counterweight", at=(-tail + cw_l / 2, 0, house_h + 0.6))
    b.socket("rear", at=(-tail, 0, t), rot=(0, 0, 180))
    b.socket("stairs_top", at=st_top)


# ==============================================================================================
# electric rope shovel upper
# ==============================================================================================
@assembly("Upper.RopeShovel", show=[{}])
def upper_rope_shovel(b, length=12.0, width=12.0, house_h=6.5, cab_z=5.6, gantry_h=4.3, boom_foot_w=5.0,
                      tail=9.8, handle_gauge=None, stairs='down'):
    """Electric rope shovel upper (P&H / Komatsu 4100XPC, CAT 7495 class): revolving frame, full-width
    P.House.Machinery (hoist, swing and electrical rooms) with a side platform on the left, ballast
    P.Counterweight slabs let into the tail, P.Mast.AFrame gantry on the roof carrying the boom suspension
    ropes, operator cab module at the front RIGHT with the P.Cab.Operator high above the deck (outboard of
    the dipper handle), hinged boarding P.Stairs on the left rear, and the two boom-foot lugs on the nose
    of the frame.
    ORIGIN: slew axis at the underside of the revolving frame (= undercarriage "slew" socket), front +X.
    Extent (default): x -9.8 (tail swing radius)..5.55, y -6.1..+7.0 (side platform / stairs on +Y),
      z -0.4..12.0 (gantry apex sheaves; house roof 7.5, cab roof 8.6); the lowered boarding stairs hang
      down to -2.8 (just above ground on 2.4 m crawlers).
    Parameters: length, width, house_h = machinery house; tail = tail swing radius (rear face of the
      ballast; the house front wall is at x = length - tail + 0.3); cab_z = cab floor above the origin;
      gantry_h = A-frame height above the roof; boom_foot_w = distance between the two boom feet;
      handle_gauge = centre distance of the dipper-handle beams that must pass inboard of the cab module
      (None = boom_rope_shovel_gauge() of the default P.Boom.RopeShovel); stairs = 'down' (lowered for
      boarding; only clear of the crawlers with the upper in line with them) | 'up' (swung up level with
      the platform: working position) | None.
    Sockets: slew (origin), boom_pivot (centre of the boom foot pin line), gantry (A-frame apex pin: the
      suspension ropes run from here to the boom point), hoist_exit (roof front where the hoist ropes leave
      the house), cab, cab_roof, house_roof, rear, stairs_top."""
    stairs_state = stairs
    t = 1.0
    xh0 = -tail + 0.3
    xh1 = xh0 + length
    front = xh1 + 3.0
    hg = boom_rope_shovel_gauge() if handle_gauge is None else handle_gauge
    # cab module at the front right, at least 0.65 m outboard of the handle beam centreline
    mw, ml = 2.7, 3.2
    my = min(-(width / 2 - mw / 2), -(hg / 2 + 0.65 + mw / 2))
    mx = xh1 + ml / 2 - 0.2
    yr = min(-width / 2, my - mw / 2)                  # right-hand edge of the frame
    m = b.buf()
    plan = [(xh0 - 0.2, yr), (front, yr), (front, boom_foot_w / 2 + 0.6), (xh1 + 2.3, width / 2 - 0.75),
            (xh1, width / 2), (xh0 - 0.2, width / 2)]
    m.extrude(plan, t, plane='XY', center=False, mat="dark")
    # boom foot lugs on the nose of the frame
    bx, bz = front - 0.5, t + 1.0
    for sy in (-1, 1):
        for o in (-0.42, 0.42):
            m.extrude([(bx - 1.9, t), (bx - 0.45, bz + 0.5), (bx + 0.3, bz + 0.5), (bx + 0.5, t)], 0.14, plane='XZ',
                      at=(0, sy * boom_foot_w / 2 + o, 0))
        m.cyl(0.2, 1.1, axis='Y', at=(bx, sy * boom_foot_w / 2, bz), segs=10, mat="metal")
    # cab module: lower room, cab deck with rail
    m.box((ml, mw, cab_z - t - 0.15), at=(mx, my, t), origin='b')
    m.box((ml + 0.3, mw + 0.2, 0.15), at=(mx + 0.15, my, cab_z - 0.15), origin='b', mat="dark")
    m.box((0.05, 1.4, 0.9), at=(mx + ml / 2 + 0.01, my, t + 2.4), origin='b', mat="glass")
    m.box((1.0, 0.05, 2.0), at=(mx - 0.4, my - mw / 2 - 0.01, t + 0.1), origin='b', mat="dark")
    m.handrail([(mx - ml / 2 + 0.1, my - mw / 2 - 0.05, cab_z), (mx + ml / 2 + 0.25, my - mw / 2 - 0.05, cab_z)],
               h=1.0, t=0.07, post_every=1.6)
    b.light("flood_cab", "flood", at=(mx + ml / 2 + 0.4, my, cab_z - 0.2), pitch=-20, yaw=6, cd=16000, range=36)
    # lube / air-filter room at the front left, front deck rail, hoist-rope slot and roof rails
    lw = min(2.6, width / 2 - boom_foot_w / 2 - 1.6)
    if lw > 1.0:
        m.box((2.2, lw, 2.6), at=(xh1 + 1.0, width / 2 - 0.9 - lw / 2, t), origin='b')
        m.box((2.3, lw + 0.1, 0.08), at=(xh1 + 1.0, width / 2 - 0.9 - lw / 2, t + 2.6), origin='b', mat="dark")
    m.handrail([(xh1 + 0.1, width / 2 - 0.1, t), (xh1 + 2.25, width / 2 - 0.85, t), (front - 0.1, boom_foot_w / 2 + 0.7, t)],
               h=1.0, t=0.07, post_every=1.6)
    zr = t + house_h
    # paint band round house, cab module and filter room; floodlights
    _stripe(m, xh0, xh1, width / 2, t + 2.25, t + 2.7)
    _stripe(m, mx - ml / 2 + 0.2, mx + ml / 2, mw / 2, t + 2.25, t + 2.7, sides=(-1,), yc=my)
    if lw > 1.0:
        _stripe(m, xh1, xh1 + 2.1, width / 2 - 0.9, t + 2.25, t + 2.55, sides=(1,))
    _lamp(m, mx + ml / 2 + 0.36, my, cab_z - 0.3, 1.0)
    _lamp(m, xh1 + 0.08, width / 2 - 1.2, zr - 0.8, 0.9)
    for sy in (-1, 1):
        _lamp(m, xh0 - 0.1, sy * 4.2, zr - 0.8, 0.6, back=True)
    m.box((1.6, 2.4, 0.5), at=(xh1 - 1.0, 0, zr - 0.35), origin='b', mat="dark")
    livery_house(m, ((xh0 + xh1) / 2, 0, t), length, width, house_h)
    for sy in (-1, 1):
        m.handrail([(xh0 + 0.3, sy * (width / 2 - 0.3), zr - 0.35), (xh1 - 0.3, sy * (width / 2 - 0.3), zr - 0.35)],
                   h=1.0, t=0.07, post_every=2.5)
    b.commit("frame", m)
    b.light("flood_house", "flood", at=(xh1 + 0.1, width / 2 - 1.2, zr - 0.5), pitch=-22, yaw=-6, cd=16000, range=36)
    b.light("flood_rear", "flood", at=(-tail - 0.1, 0, zr - 0.5), pitch=-45, yaw=180, range=24)

    b.add(house_machinery(length=length, width=width, height=house_h, platform=True), at=((xh0 + xh1) / 2, 0, t), name="house")
    bl = 1.2                                            # ballast slabs: rear face = tail swing radius
    b.add(counterweight(length=bl, width=round(width - 0.6, 3), height=3.0, style='slab', mat="trim"),
          at=(-tail + bl / 2, 0, -0.4), name="ballast")
    gx = xh0 + 0.44 * length
    gan = mast_aframe(height=gantry_h, base=round(0.6 * length, 2), width=round(0.5 * width, 2), apex_x=-0.6, w=0.45)
    b.add(gan, at=(gx, 0, zr - 0.3), name="gantry")
    ck = 1.5
    cabx = mx + 0.55
    b.add(cab_operator(), at=(cabx, my - 0.15, cab_z), scale=(ck, ck * 1.1, ck), name="cab")
    _cab_roof(b, (cabx, my - 0.15, cab_z), (ck, ck * 1.1, ck))
    st_top = (xh0 + 0.42 * length, width / 2 + 0.5, t)
    _boarding_stairs(b, st_top, t + 2.75, 3.2, 0.9, 0, stairs_state)

    ap = sock(gan, "apex")
    b.socket("slew")
    b.socket("boom_pivot", at=(bx, 0, bz))
    b.socket("gantry", at=(gx + ap.x, 0, zr - 0.3 + ap.z))
    b.socket("hoist_exit", at=(xh1 - 1.0, 0, zr + 0.15))
    b.socket("cab", at=(cabx, my - 0.15, cab_z))
    b.socket("cab_roof", at=(cabx, my - 0.15, cab_z + STD["OPCAB_H"] * ck))
    b.socket("house_roof", at=((xh0 + xh1) / 2, 0, zr))
    b.socket("rear", at=(-tail, 0, t), rot=(0, 0, 180))
    b.socket("stairs_top", at=st_top)


# ==============================================================================================
# lattice crawler crane upper
# ==============================================================================================
@assembly("Upper.Crane", show=[{}])
def upper_crane(b, width=3.4, tail=5.8, front=2.0, house_h=2.0, mast_h=5.5, boom_w=1.9):
    """Lattice-boom crawler crane upper (Liebherr LR 1250-1300 / Manitowoc 250-300 t class): long revolving
    frame, P.House.Machinery engine house on the right and a lower hydraulic / tank house on the left, the
    P.Cab.Operator ('crane' style) hung OUTBOARD of the boom foot at the front left on a bracket, two
    exposed P.Winch.Drum hoist winches behind the boom foot, a wide stacked slab P.Counterweight on the
    tail and a back-leaning P.Mast.AFrame gantry carrying the boom pendants.
    ORIGIN: slew axis at the underside of the revolving frame (= undercarriage "slew" socket), front +X.
    Extent (default): x -5.8..2.0 (cab visor 2.05), y -2.5..+2.65 (counterweight 5.0 wide; cab outboard
      on +Y), z 0..6.1 (gantry apex; counterweight top 3.1).
    Parameters: width (revolving frame + houses), tail (tail swing radius), front (boom foot pin is at
      front-0.25), house_h, mast_h = gantry apex height above the deck, boom_w = width of the boom foot
      (P.Boom.Lattice w0): the foot lugs straddle it and the cab is placed clear of it.
    Sockets: slew (origin), boom_pivot, gantry (A-frame apex pin), winch (rope leaving the front hoist
      drum), cab (cab floor centre), counterweight (top centre), rear (tail end at deck level, facing -X)."""
    t = 0.35
    cw_l = 1.5
    m = b.buf()
    xr = -tail + cw_l
    m.box((front - xr, width - 0.5, t), at=((front + xr) / 2, 0, 0), origin='b', mat="dark")
    bx, bz = front - 0.25, t + 0.45
    for sy in (-1, 1):
        m.extrude([(bx - 0.9, t), (bx - 0.2, bz + 0.25), (bx + 0.2, bz + 0.25), (bx + 0.25, t)], 0.1, plane='XZ',
                  at=(0, sy * (boom_w / 2 + 0.12), 0))
    m.cyl(0.09, boom_w + 0.45, axis='Y', at=(bx, 0, bz), segs=8, mat="metal")
    # cab outboard of the boom foot (boom half width + lug + gap + half cab), on a braced bracket
    cab = cab_operator(style='crane')
    cab_hw = STD["OPCAB_W"] / 2
    cy = max(width / 2 - 0.68, boom_w / 2 + 0.35 + cab_hw)
    cx = front - 1.0
    cz = t + 0.05
    y_fr = width / 2 - 0.25                             # frame edge
    y_out = cy + cab_hw
    if y_out > y_fr + 0.05:
        m.box((STD["OPCAB_L"] - 0.2, y_out - y_fr + 0.3, 0.14), at=(cx, (y_out + y_fr - 0.3) / 2, cz - 0.14), origin='b', mat="dark")
        for dx in (-0.6, 0.6):
            m.beam((cx + dx, y_fr - 0.05, 0.06), (cx + dx, y_out - 0.15, cz - 0.12), 0.1, 0.12, mat="dark")
        # catwalk from the cab door back along the left house
        m.box((1.5, 0.7, 0.05), at=(cx - STD["OPCAB_L"] / 2 - 0.75, y_fr + 0.33, t - 0.05), origin='b', mat="dark")
        m.handrail([(cx - STD["OPCAB_L"] / 2 - 1.5, y_fr + 0.66, t), (cx - STD["OPCAB_L"] / 2 - 0.05, y_fr + 0.66, t)],
                   h=1.0, t=0.05, post_every=1.5)
    hw = 1.25
    hl = 3.3
    # paint band and roof rails on the two houses
    for sy, ln, ht, w_ in ((-1, hl, house_h, hw), (1, hl - 1.0, house_h - 0.5, hw - 0.2)):
        yc = sy * (width / 2 - hw / 2)
        zt = t + ht
        _stripe(m, xr, xr + ln, w_ / 2, zt - 0.36, zt - 0.1, yc=yc)
        m.handrail([(xr + 0.1, yc + sy * (w_ / 2 - 0.06), zt), (xr + ln - 0.1, yc + sy * (w_ / 2 - 0.06), zt)],
                   h=0.9, t=0.05, post_every=1.5)
    b.commit("frame", m)
    b.add(house_machinery(length=hl, width=hw, height=house_h, platform=False), at=(xr + hl / 2, -(width / 2 - hw / 2), t), name="house")
    b.add(house_machinery(length=hl - 1.0, width=hw - 0.2, height=house_h - 0.5, platform=False),
          at=(xr + (hl - 1.0) / 2, (width / 2 - hw / 2), t), name="house_l")
    b.add(cab, at=(cx, cy, cz), name="cab")
    wd = winch_drum(d=0.6, width=0.8)
    wx = xr + hl + 0.55
    b.add(wd, at=(wx, 0, t), name="winch_front")
    b.add(wd, at=(xr + 1.2, 0.1, t), name="winch_rear")
    cw_h = round(house_h + 1.0, 2)
    cw = counterweight(length=cw_l, width=round(width + 1.6, 2), height=cw_h, style='slab')
    b.add(cw, at=(-tail + cw_l / 2, 0, 0.1), name="counterweight")
    gbase = (front - 2.1) - (xr + 0.3)             # rear feet behind the house front, front feet behind the boom foot
    gan = mast_aframe(height=mast_h, base=round(gbase, 2), width=1.5, apex_x=round(-0.42 * gbase, 2), w=0.2)
    gx = xr + 0.3 + gbase / 2
    b.add(gan, at=(gx, 0, t), name="gantry")
    ap = sock(gan, "apex")
    b.socket("slew")
    b.socket("boom_pivot", at=(bx, 0, bz))
    b.socket("gantry", at=(gx + ap.x, 0, t + ap.z))
    wr = sock(wd, "rope")
    b.socket("winch", at=(wx + wr.x, 0, t + wr.z))
    b.socket("cab", at=(cx, cy, cz))
    b.socket("counterweight", at=(-tail + cw_l / 2, 0, 0.1 + cw_h))
    b.socket("rear", at=(-tail, 0, t), rot=(0, 0, 180))


# ==============================================================================================
# stationary bases: slew pylon and four-point pedestal
# ==============================================================================================
@assembly("Pylon.Slew", show=[{}, dict(d=3.0, height=2.5, ladder_drop=0.0)])
def pylon_slew(b, d=1.9, height=1.1, ladder_drop=0.0):
    """Slew pylon: a tubular column with a base flange and a P.SlewRing on top.  It raises the upper of a
    material handler / balance crane / port crane above its undercarriage (stand it on the "slew" socket of
    A.Undercarriage.Crawler) or forms the tower of a stationary machine (on A.Undercarriage.Pedestal, a
    quay or a barge deck).  A P.Ladder climbs its left (+Y) side.
    ORIGIN: centre of the base flange underside, slew axis = Z.
    Extent: radius d/2 (ladder to y +(d/2+0.3); slew-ring motor ~0.15 d outside at -X), z 0..height (the
      ladder starts ladder_drop below z=0).
    Parameters: d = slew ring diameter (column 0.84 d); height = base to the slewing plane (>= 0.4);
      ladder_drop = how far below the base the ladder starts (pass the height of the base it stands on so
      the ladder reaches the ground); negative = no ladder.
    Sockets: top = slew (slewing plane: an A.Upper.* sits here), bottom (origin)."""
    rh = min(0.35, 0.5 * height)
    ring = slew_ring(d=d, height=round(rh, 3))
    col = max(0.05, height - sock(ring, "top").z)
    m = b.buf()
    m.cyl(0.42 * d, col, axis='Z', at=(0, 0, col / 2), segs=12)
    m.cyl(0.5 * d, 0.08, axis='Z', at=(0, 0, 0.04), segs=12, mat="dark")
    if col > 0.6:
        m.cyl(0.43 * d, 0.2, axis='Z', at=(0, 0, col - 0.24), segs=12, mat="trim")
    for i in range(6):                                 # base gussets
        a = radians(60 * i + 30)
        m.box((0.1 * d, 0.05, min(0.4, 0.6 * col)), at=(0.46 * d * cos(a), 0.46 * d * sin(a), 0.08), rot=(0, 0, 60 * i + 30),
              origin='b', mat="dark")
    b.commit("column", m)
    b.add(ring, at=(0, 0, col), name="slew_ring")
    span = ladder_drop + col - 0.05
    if ladder_drop >= 0 and span >= 0.6:
        # P.Ladder stiles run 1 m past its landing: squash the instance so the stile tops stop under the ring
        lh = max(0.5, round(span - 0.4, 1))
        b.add(ladder(height=lh, cage=False), at=(0, 0.5 * d, -ladder_drop), rot=(0, 0, 90),
              scale=(1, 1, span / (lh + 1.0)), name="ladder")
    b.socket("top", at=(0, 0, col + sock(ring, "top").z))
    b.socket("slew", at=(0, 0, col + sock(ring, "top").z))
    b.socket("bottom")


@assembly("Undercarriage.Pedestal", show=[{}, dict(span=9.0, height=1.4, slew_d=3.0, pylon=2.5)])
def undercarriage_pedestal(b, span=6.5, height=1.0, slew_d=1.9, pylon=1.1):
    """Stationary four-point pedestal undercarriage for material handlers, balance cranes and small port
    cranes: an X of four box legs with foot pads on levelling jacks around a centre can, carrying an
    A.Pylon.Slew (column + slew ring + access ladder from the ground).  Drop-in alternative to
    A.Undercarriage.Crawler for slewing uppers.
    ORIGIN: on the ground at the centre (slew axis).
    Extent: x, y +-span/2 (foot pads 1.0 square), z 0..height + pylon.
    Parameters: span = side of the square footprint over the pads; height = top of the centre can;
      slew_d = slew ring diameter; pylon = height of the pylon on the can (0 = none: the upper then sits
      directly on the can and "slew" is at `height`).
    Sockets: slew (slewing plane, top centre), base_top (top of the centre can, where the pylon stands)."""
    r = span / 2 - 0.5
    rc = 0.5 * slew_d
    m = b.buf()
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.beam((0.4 * rc * sx, 0.4 * rc * sy, 0.62 * height), (r * sx, r * sy, 0.4 * height), 0.55, 0.6 * height, mat="body")
            m.cyl(0.26, max(0.1, 0.4 * height - 0.1), axis='Z', at=(r * sx, r * sy, 0.2 * height + 0.02), segs=8, mat="metal")
            m.box((1.0, 1.0, 0.08), at=(r * sx, r * sy, 0.04), mat="dark")
    m.cyl(rc, 0.7 * height, axis='Z', at=(0, 0, 0.65 * height), segs=12)
    b.commit("base", m)
    zt = height
    if pylon > 0:
        py = pylon_slew(d=slew_d, height=pylon, ladder_drop=height)
        b.add(py, at=(0, 0, height), name="pylon")
        zt = height + sock(py, "top").z
    b.socket("slew", at=(0, 0, zt))
    b.socket("base_top", at=(0, 0, height))
