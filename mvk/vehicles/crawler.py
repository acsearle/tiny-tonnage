"""Crawler machines: hydraulic excavator, mining face shovel / mining backhoe, electric rope shovel,
material handler, bulldozer, lattice crawler crane.

All of them are A.Undercarriage.* + an A.Upper.* + an A.Arm.* / kit boom, plus a little glue.
Slewing machines: ORIGIN on the ground on the SLEW AXIS (= centre of the undercarriage); the whole upper
with its front end hangs under a yaw joint set by the `slew` parameter (degrees, + = to the left).  The joint is
called "turret" on the two backhoes and "slew" on the other machines.
"""
from math import sin, cos, radians, degrees, atan2, hypot
from mathutils import Vector
from mvk.core import vehicle, sock, sockets, local_matrix
from mvk.assemblies.running_gear import undercarriage_crawler, undercarriage_dozer
from mvk.assemblies.arms import arm_backhoe, arm_face_shovel, arm_material_handler, blade_dozer_assy
from mvk.assemblies.upper import (upper_excavator, upper_mining, upper_rope_shovel, upper_crane, pylon_slew,
                                  undercarriage_pedestal)
from mvk.parts.implements import ripper_dozer, _pin, _plumb
from mvk.parts.structures import house_machinery, boom_lattice, hook_block, sheave_block
from mvk.parts.cabs import cab_operator
from mvk.parts.road import load_pipes
from mvk.parts.shovel_rope import (boom_rope_shovel, dipper_rope_shovel, bail_rope_shovel, boom_rope_shovel_gauge,
                                   HANDLE_SEAT)


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _pitch(p, a):
    """Rotate the side-plane point (x, z) UP by a degrees."""
    c, s = cos(radians(a)), sin(radians(a))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def _r(v, n=3):
    return round(float(v), n)


def _slewing(b, uc, upper, slew, lift=0.0, joint="turret", rate=50):
    """Place undercarriage + upper; returns (slewing joint, slew height, boom pivot in turret space)."""
    b.add(uc, name="undercarriage")
    zs = sock(uc, "slew").z + lift
    turret = b.joint(joint, "yaw", at=(0, 0, zs), rot=(0, 0, slew), rate=rate)
    b.add(upper, parent=turret, name="upper")
    b.socket("slew", at=(0, 0, zs))
    b.socket("boom_pivot", at=sock(upper, "boom_pivot"), parent=turret)
    b.socket("cab", at=sock(upper, "cab"), parent=turret)
    return turret, zs, sock(upper, "boom_pivot")


def _aim_in(b, name, buf, parent, at, length, target):
    """Stretching rope (unit length along +X in `buf`) from `at` along the +X of its parent, aimed at `target`."""
    ob = b.aimed(name, buf, at, (at[0] + length, at[1], at[2]), target, stretch=True)
    ob.parent = parent
    return ob


def _arm_sockets(b, turret, arm, bp, scale, names):
    for src, dst in names.items():
        b.socket(dst, at=bp + sock(arm, src) * scale, parent=turret)


# ==============================================================================================
# hydraulic excavator
# ==============================================================================================
@vehicle("Excavator.Tracked", show=[{}, dict(slew=35, boom_angle=48, stick_angle=-128, bucket_angle=-110)])
def excavator_tracked(b, boom=6.5, stick=3.2, bucket_w=1.5, boom_angle=22.0, stick_angle=-100.0,
                      bucket_angle=-60.0, slew=0.0):
    """30-36 t hydraulic backhoe excavator (CAT 336 / Komatsu PC360 class).
    A.Undercarriage.Crawler (5.0 m tracks, 0.6 m pads, 2.6 m gauge) + A.Upper.Excavator + A.Arm.Backhoe.
    ORIGIN: ground, on the slew axis (centre of the undercarriage); front +X.
    Size: undercarriage 5.0 x 3.2, upper 3.0 wide, tail swing 3.4, cab roof 3.3 high; 11.2 m long with the
    bucket resting on the ground in front (default pose).
    Parameters: boom, stick, bucket_w (front size); boom_angle (-18..65), stick_angle (-150..-30),
      bucket_angle (-170..20) as in A.Arm.Backhoe (default: bucket resting on the ground in front; second
      show config: tucked carry, slewed); slew = upper rotation in degrees (+ left).
    The boom foot is 0.2 m right of the centreline (as on the real machine) so the boom cylinders clear
    the cab.
    Sockets: slew (slew ring top centre), boom_pivot, cab, tip (bucket teeth), bucket_pin - all but slew
      follow the slew angle."""
    uc = undercarriage_crawler(length=5.0, height=0.95, width=0.6, gauge=2.6, slew_d=1.5)
    arm = arm_backhoe(boom=boom, stick=stick, bucket_w=bucket_w, boom_angle=boom_angle, stick_angle=stick_angle,
                      bucket_angle=bucket_angle)
    rb = sock(arm, "ram_boom_base_l")
    up = upper_excavator(ram_dx=_r(rb.x), ram_dz=_r(rb.z), ram_y=_r(rb.y))
    turret, zs, bp = _slewing(b, uc, up, slew)
    b.add(arm, at=bp, parent=turret, name="front")
    _arm_sockets(b, turret, arm, bp, 1.0, dict(tip="tip", bucket_pin="bucket_pin"))
    b.solver("elbow", yaw="turret", links=["boom", "stick", "bucket"], tip="teeth")


# ==============================================================================================
# mining hydraulic shovel / backhoe
# ==============================================================================================
def _stairs(stairs, slew):
    """Boarding stairs can only hang down while the upper is in line with the crawlers."""
    return stairs or ('down' if abs(slew) < 0.5 else 'up')


def _mining(b, front, a1, a2, a3, slew, stairs):
    uc = undercarriage_crawler(length=9.5, height=2.2, width=1.4, gauge=6.2, slew_d=4.4)
    if front == 'shovel':
        s = 1.3
        arm = arm_face_shovel(bucket_w=3.6, boom_angle=a1, stick_angle=a2, bucket_angle=a3)
        gap = 1.25
        joint = dict(joint="slew", rate=25)
    else:
        s = 1.7
        arm = arm_backhoe(bucket_w=2.5, boom_angle=a1, stick_angle=a2, bucket_angle=a3)
        gap = 0.66
        joint = {}
        b.solver("elbow", yaw="turret", links=["boom", "stick", "bucket"], tip="teeth")
    rb = sock(arm, "ram_boom_base_l") * s
    up = upper_mining(ram_dx=_r(rb.x), ram_dz=_r(rb.z), ram_y=_r(rb.y), boom_gap=gap,
                      stairs=_stairs(stairs, slew))
    turret, zs, bp = _slewing(b, uc, up, slew, **joint)
    b.add(arm, at=bp, scale=s, parent=turret, name="front")
    _arm_sockets(b, turret, arm, bp, s, dict(tip="tip", bucket_pin="bucket_pin"))


@vehicle("Shovel.Hydraulic", show=[{}, dict(boom_angle=50, stick_angle=-78, bucket_angle=10, slew=-50)])
def shovel_hydraulic(b, boom_angle=30.0, stick_angle=-105.0, bucket_angle=40.0, slew=0.0, stairs=None):
    """500-600 t mining hydraulic FACE SHOVEL (CAT 6060 FS / Liebherr R9800 class, ~34 m3 bucket).
    A.Undercarriage.Crawler (9.5 x 7.6 m over 1.4 m pads) + A.Upper.Mining + A.Arm.FaceShovel (instanced at
    scale 1.3: boom 9.1 m, stick 5.85 m, bucket 4.7 m wide).
    ORIGIN: ground, on the slew axis; front +X.
    Size: undercarriage 9.5 x 7.6, upper 7.6 wide (boarding stairs to y +6.1 on the left), tail swing 7.0,
    cab roof 8.4 m; 21.4 m long in the default pose (teeth 14.3 m ahead of the slew axis, 0.2 m up).
    Parameters: boom_angle (0..60), stick_angle (-130..-60), bucket_angle (-10..62) as in A.Arm.FaceShovel
      (default: boom up, stick hanging, bucket at the toe of the face just above the floor; second show:
      raised and crowded out over a truck, slewed right); slew in degrees (+ left).  The hinged boarding
      stairs are lowered only at slew = 0, otherwise swung up; stairs='up' swings them up for a machine that
      is going to slew.
    RIG: slew, boom, stick, bucket (the same angles as the parameters), tip, smoke, smoke2.
    Sockets: slew, boom_pivot, cab, tip (bucket teeth), bucket_pin."""
    _mining(b, 'shovel', boom_angle, stick_angle, bucket_angle, slew, stairs)


@vehicle("Excavator.Mining", show=[{}])
def excavator_mining(b, boom_angle=15.0, stick_angle=-100.0, bucket_angle=-60.0, slew=0.0, stairs=None):
    """500-600 t mining hydraulic BACKHOE excavator (CAT 6060 BH / Liebherr R9800 class): the same
    undercarriage and A.Upper.Mining as V.Shovel.Hydraulic with A.Arm.Backhoe instanced at scale 1.7
    (boom 9.7 m, stick 4.9 m, bucket 4.3 m wide).
    ORIGIN: ground, on the slew axis; front +X.
    Size: undercarriage 9.5 x 7.6, tail swing 7.0, cab roof 8.4 m; ~19.6 m long in the default pose.
    Parameters: boom_angle (-18..65), stick_angle (-150..-30), bucket_angle (-170..20) as in
      A.Arm.Backhoe (default: bucket on the ground in front); slew in degrees (+ left; the boarding
      stairs are lowered only at slew = 0, and never with stairs='up').
    Sockets: slew, boom_pivot, cab, tip (bucket teeth), bucket_pin."""
    _mining(b, 'backhoe', boom_angle, stick_angle, bucket_angle, slew, stairs)


# ==============================================================================================
# electric rope shovel
# ==============================================================================================
@vehicle("Shovel.Rope", show=[{}, dict(handle_angle=12, crowd=0.85, slew=-60, door=55)])
def shovel_rope(b, handle_angle=56.0, crowd=0.7, slew=0.0, door=0.0, boom_angle=45.0, stairs=None):
    """Electric rope shovel (P&H 4100 / CAT 7495 class, ~40 m3 dipper, ~1 400 t).
    A.Undercarriage.Crawler (12 m crawlers of the 'heavy' rope-shovel type - automatic at this height -
    with 2 m shoes, 11 m over the shoes) + A.Upper.RopeShovel (12 x 12 m house, A-frame gantry, cab front
    right) + P.Boom.RopeShovel (20 m at 45 deg) + P.Dipper.RopeShovel on its handle; glue: saddle blocks,
    boom suspension ropes (gantry -> boom point) and hoist ropes (house -> point sheaves -> dipper bail).
    The crawlers are 12 m, not the ~15 m of the original brief: the real 4100XPC crawlers are ~11.6 m and
    the house must overhang them at the sides and the tail for the silhouette to read.
    ORIGIN: ground, on the slew axis; front +X.
    Size: crawlers 12 x 11 x 2.4, house 12 x 12 (13 over the left side platform; roof ~10.4 m), tail swing
    9.8, cab floor 8.5 m (eye level ~10.1), gantry apex ~14.5 m, boom point sheaves ~19 m high and
    ~19 m ahead of the slew axis; ~30.5 m long with the dipper at the toe.
    Parameters: handle_angle = dipper handle below horizontal in degrees (-10 .. 78; 0 = horizontal / dump
      height, ~56 = dipper at the toe of the face, 78 = tucked); crowd = handle extension 0..1
      (automatically pulled back if the dipper would dig below ground level); slew (+ left; the hinged
      boarding stairs are lowered only at slew = 0, and never with stairs='up'); door = dipper door opening angle; boom_angle.
    RIG: slew; stick = handle pitch (+ up: -handle_angle); crowd = distance shipper shaft to dipper along the handle in
      metres (3.6..8.4); doors (0 closed, -80 open); tip.  Bail and hoist ropes follow.
    Sockets: slew, boom_pivot, cab, boom_tip (point sheave axis), shipper (shipper shaft), dipper (dipper /
      handle joint), tip (dipper teeth), bail."""
    uc = undercarriage_crawler(length=12.0, height=2.4, width=2.0, gauge=9.0, slew_d=6.0)
    L = 20.0
    gauge = boom_rope_shovel_gauge(length=L)
    up = upper_rope_shovel(handle_gauge=_r(gauge), stairs=_stairs(stairs, slew))
    turret, zs, bp = _slewing(b, uc, up, slew, joint="slew", rate=16)
    boom = boom_rope_shovel(length=L)
    b.add(boom, at=bp, rot=(0, -boom_angle, 0), parent=turret, name="boom")

    def bw(name):                                   # boom socket -> turret space (x, z)
        p = sock(boom, name)
        q = _pitch((p.x, p.z), boom_angle)
        return (bp.x + q[0], bp.z + q[1])
    S, T, Tf, Tt, St = bw("shipper"), bw("tip"), bw("sheave_front"), bw("sheave_top"), bw("stay")

    handle = 11.0
    seat = HANDLE_SEAT * L / 20.0
    ha = _clamp(handle_angle, -10.0, 78.0)
    dip = dipper_rope_shovel(handle=handle, gauge=_r(gauge), bail_angle=None, door=door)
    heel, tipl = sock(dip, "heel"), sock(dip, "tip")
    dist = 4.6 + _clamp(crowd, 0.0, 1.0) * (handle - 2.6 - 4.6)
    for _ in range(40):                             # keep the dipper above the pit floor
        zmin = min(S[1] + _pitch((dist + px, seat + pz), -ha)[1] for px, pz in ((heel.x, heel.z), (0.0, heel.z)))
        if zmin + zs >= 0.75 or dist <= 3.6:
            break
        dist -= 0.15
    pivot = b.joint("stick", "pitch", at=(S[0], 0, S[1]), rot=(0, ha, 0), parent=turret, min=-78, max=10, rate=16)
    crowd_ = b.joint("crowd", "forward", at=(dist, 0, seat), parent=pivot, min=3.6, max=round(handle - 2.6, 2), rate=1.0)
    b.add(dip, parent=crowd_, name="dipper")
    _pin(b, "tip", (tipl.x, tipl.z), crowd_)

    def hw(p):                                      # handle-frame point (x, z) -> turret space
        q = _pitch(p, -ha)
        return (S[0] + q[0], S[1] + q[1])
    # the bail points at the boom point, and the hoist ropes carry on from its end
    _pin(b, "point", Tf, turret)
    bpv = sock(dip, "bail_pivot")
    P0 = hw((dist + bpv.x, seat + bpv.z))
    v = (Tf[0] - P0[0], Tf[1] - P0[1])
    bc = bail_rope_shovel()
    lb = sock(bc, "rope").x
    bail = b.rig(b.empty("bail", at=bpv, rot=(0, -degrees(atan2(v[1], v[0])) - ha, 0), parent=crowd_), name="bail", aim="point")
    b.add(bc, parent=bail, name="bail_yoke")
    r = b.buf()
    for sy in (-1, 1):
        r.tube((0, sy * 0.35, 0), (1, sy * 0.5, 0), 0.055, mat="dark", segs=6)
    f = lb / hypot(*v)
    B = (P0[0] + v[0] * f, P0[1] + v[1] * f)
    _aim_in(b, "hoist_ropes", r, bail, (lb, 0, 0), hypot(*v) - lb, "point")
    # saddle blocks: swing with the handle about the shipper shaft
    g = b.buf()
    for sy in (-1, 1):
        y = sy * gauge / 2
        g.box((1.5, 0.95, 0.22), at=(0, y, seat + 0.52), mat="trim")
        for o in (-0.4, 0.4):
            g.box((1.5, 0.16, seat + 0.75), at=(0, y + o, (seat + 0.4) / 2 - 0.1), mat="trim")
    b.commit("saddle", g, parent=pivot)

    ex = sock(up, "hoist_exit")
    gan = sock(up, "gantry")
    r = b.buf()
    for sy in (-1, 1):
        r.tube((gan.x, sy * 0.9, gan.z), (St[0], sy * 0.8, St[1]), 0.07, mat="dark", segs=6)       # suspension ropes
        r.tube((gan.x, sy * 0.9, gan.z), (gan.x - 3.0, sy * 0.9, sock(up, "house_roof").z - 0.2), 0.07, mat="dark", segs=6)
        r.tube((ex.x, sy * 0.5, ex.z), (Tt[0], sy * 0.5, Tt[1]), 0.055, mat="dark", segs=6)        # hoist: house -> point
    b.commit("ropes", r, parent=turret)

    b.socket("boom_tip", at=(T[0], 0, T[1]), parent=turret)
    b.socket("shipper", at=(S[0], 0, S[1]), parent=turret)
    for name, p in (("dipper", (dist, seat)), ("tip", (dist + tipl.x, seat + tipl.z))):
        q = hw(p)
        b.socket(name, at=(q[0], 0, q[1]), parent=turret)
    b.socket("bail", at=(B[0], 0, B[1]), parent=turret)


# ==============================================================================================
# material handler
# ==============================================================================================
@vehicle("MaterialHandler", show=[{}, dict(undercarriage='pedestal', tool='clamshell', boom_angle=30, stick_angle=-70,
                                           slew=30, cab_raise=1.2)])
def material_handler(b, undercarriage='crawler', boom=9.0, stick=7.5, boom_angle=52.0, stick_angle=-112.0,
                     tool='grapple', opening=0.6, cab_raise=2.4, pylon=1.1, slew=0.0):
    """Scrap / port material handler (Sennebogen 850-860 / Liebherr LH 60-80 class, ~17 m reach).
    A.Undercarriage.Crawler (wide gauge) with an A.Pylon.Slew on it, or the stationary four-point
    A.Undercarriage.Pedestal; A.Upper.Excavator with the hydraulically ELEVATED cab, and
    A.Arm.MaterialHandler with an orange-peel grapple / clamshell / magnet.  No glue geometry at all.
    ORIGIN: ground, on the slew axis; front +X.
    Size: crawler undercarriage 5.6 x 4.2 (pedestal: 6.5 x 6.5 footprint), upper 3.2 wide, tail swing 3.7,
    cab roof ~7.2 m with the cab raised 2.4 m; ~14.8 m long in the default pose, reach ~15 m.
    Parameters: undercarriage 'crawler' | 'pedestal'; boom, stick lengths; boom_angle (0..72), stick_angle
      (-140..-30), tool 'grapple'|'clamshell'|'magnet'|'none', opening as in A.Arm.MaterialHandler;
      cab_raise = cab elevation in metres (0..2.6); pylon = height of the pylon between undercarriage and
      upper (0 = none); slew (+ left).
    RIG: slew, boom, stick (the same angles); the tool keeps itself plumb; grab opens it; tip = its working point; smoke.
    Sockets: slew, boom_pivot, cab, tool (stick tip), grab (working point of the tool)."""
    arm = arm_material_handler(boom=boom, stick=stick, boom_angle=boom_angle, stick_angle=stick_angle, tool=tool,
                               opening=opening)
    rb = sock(arm, "ram_boom_base_l")
    up = upper_excavator(width=3.2, tail=3.7, cab_raise=cab_raise, riser=True, ram_dx=_r(rb.x), ram_dz=_r(rb.z),
                         ram_y=_r(rb.y))
    sd = 1.9
    if undercarriage == 'crawler':
        uc = undercarriage_crawler(length=5.6, height=1.1, width=0.75, gauge=3.45, slew_d=sd)
        b.add(uc, name="undercarriage")
        zs = sock(uc, "slew").z
        if pylon > 0:
            py = pylon_slew(d=sd, height=pylon)
            b.add(py, at=(0, 0, zs), name="pylon")
            zs += sock(py, "top").z
    elif undercarriage == 'pedestal':
        uc = undercarriage_pedestal(slew_d=sd, pylon=pylon)
        b.add(uc, name="undercarriage")
        zs = sock(uc, "slew").z
    else:
        raise ValueError("undercarriage must be 'crawler' or 'pedestal'")
    turret = b.joint("slew", "yaw", at=(0, 0, zs), rot=(0, 0, slew), rate=36)
    b.add(up, parent=turret, name="upper")
    bp = sock(up, "boom_pivot")
    b.add(arm, at=bp, parent=turret, name="front")
    b.socket("slew", at=(0, 0, zs))
    b.socket("boom_pivot", at=bp, parent=turret)
    b.socket("cab", at=sock(up, "cab"), parent=turret)
    _arm_sockets(b, turret, arm, bp, 1.0, dict(tool="tool", grab="grab"))


# ==============================================================================================
# bulldozer
# ==============================================================================================
@vehicle("Bulldozer", show=[{}, dict(length=3.7, track_h=1.15, track_w=0.56, gauge=1.9, blade_w=3.3, blade_h=1.3,
                                     blade='SU', ripper=3, blade_lift=0.4, ripper_lift=0.0)])
def bulldozer(b, length=5.6, track_h=1.85, track_w=0.71, gauge=2.9, blade_w=5.6, blade_h=2.4, blade='U',
              blade_lift=0.0, ripper=1, ripper_lift=1.0):
    """Large track-type tractor with elevated sprockets (default CAT D10/D11 class; the second show config
    is a D6-class machine with the same layout).
    A.Undercarriage.Dozer (P.Track.Crawler sprocket='high') + A.Blade.Dozer + P.Ripper.Dozer + P.Cab.Operator
    ('loader' ROPS cab) + P.House.Machinery as the engine hood; glue: main frame, radiator guard carrying
    the lift-cylinder yokes, fenders, ROPS bar, exhaust stack and air pre-cleaner, rear fuel tank, ripper
    mount.  Body details scale with k = track_h/1.45; below k = 1 the blade group is instanced scaled
    down (with its dimensions scaled up to compensate) so that push arms and cylinders get lighter too.
    ORIGIN: ground, at the centre of the UNDERCARRIAGE (track contact patch) on the centreline; front +X.
      It does not move when the blade / ripper variant changes.  Overhangs from the origin (default):
      blade front +5.25, ripper rear -5.05 (tractor rear face -2.95 without ripper); with these the
      default machine is centred to within 0.1 m.
    Size (default): 10.3 L (blade + single-shank ripper) x 5.7 W (blade; 3.6 over the tracks) x 4.85 H
      (exhaust stack; cab / ROPS 4.5).  D6 config: 6.5 x 3.4 x 3.25 (ROPS).
    Parameters: length, track_h, track_w, gauge (undercarriage); blade_w, blade_h, blade style 'S'|'SU'|'U';
      blade_lift = cutting edge above ground (-0.5..1.1 m, times k for small machines); ripper = number
      of shanks 0 | 1 | 3; ripper_lift 0 (in the ground) .. 1 (raised).
    RIG: lift = push arms above horizontal (degrees), ripper = its lower links (-32 raised .. +20 in the ground), tip
      (middle of the cutting edge), smoke.
    Sockets: blade (blade origin, rotated with it), cab (cab floor centre), drawbar (rear face of the
      tractor at pin height, facing -X), ripper_tip, undercarriage (undercarriage origin on the ground)."""
    k = track_h / 1.45
    uc = undercarriage_dozer(length=length, height=track_h, width=track_w, gauge=gauge, sprocket='high')
    zb = sock(uc, "body").z
    pa = sock(uc, "push_arm_l")
    spx = sock(uc, "sprocket_axis")
    wi = gauge - track_w - 0.14                      # room between the tracks
    half = length / 2
    zf = track_h + 0.06                              # fender / platform level
    ck = _clamp(0.86 * k, 0.8, 1.12)
    cab = cab_operator(style='loader')
    cab_l = 1.9 * ck
    tank_l = 0.62 * k
    x_tank0 = -half + 0.10 * k
    cab_x = x_tank0 + tank_l + 0.06 + cab_l / 2
    x_hood0 = cab_x + cab_l / 2 - 0.02
    x_guard = half + 0.22 * k                        # front face of the radiator guard
    hood_w = min(wi + 0.5 * track_w, 1.36 * k)
    hood_z0 = zf - 0.2 * k
    hood_h = 1.28 * k
    hood_top = hood_z0 + hood_h
    arm_len = x_guard + 0.5 * k - pa.x
    yoke_y = hood_w / 2 + 0.16 * k
    yoke_z = hood_top - 0.42 * k
    # blade group: built 1/sb larger and instanced at scale sb, so its member sections follow the machine size
    sb = _clamp(k, 0.7, 1.0)
    bl = blade_dozer_assy(width=_r(blade_w / sb), height=_r(blade_h / sb), lift=_r(blade_lift / sb), style=blade,
                          arm_length=_r(arm_len / sb), trunnion_z=_r(pa.z / sb), spacing=_r(2 * pa.y / sb),
                          lift_base_x=_r((x_guard - 0.15 * k - pa.x) / sb), lift_base_y=_r(yoke_y / sb),
                          lift_base_z=_r((yoke_z - pa.z) / sb))
    kr = _clamp(k, 0.8, 1.3)
    rip = ripper_dozer(shanks=ripper, lift=ripper_lift) if ripper else None
    x_rear = -half - 0.12 * k                        # ripper mounting face
    root = None                                      # origin = undercarriage centre for every variant

    b.add(uc, parent=root, name="undercarriage")
    b.add(bl, at=(pa.x, 0, pa.z), scale=sb, parent=root, name="blade")
    hood_l = x_guard - 0.3 * k - x_hood0
    hood = house_machinery(length=_r(hood_l), width=_r(hood_w), height=_r(hood_h), platform=False, roof="body")
    b.add(hood, at=(x_hood0 + hood_l / 2, 0, hood_z0), rot=(0, 0, 180), parent=root, name="hood")
    cab_z = zf + max(0.05, 0.22 * k - 0.15)
    b.add(cab, at=(cab_x, 0, cab_z), scale=ck, parent=root, name="cab")
    if rip:
        b.add(rip, at=(x_rear, 0, 0.8 * kr), scale=kr, parent=root, name="ripper")

    m = b.buf()
    # main frame between the tracks, belly guard, rear case up to the ripper mount
    # (full height under cab and tank; ahead of the cab only up to the track line, with body-coloured
    # engine side panels above it - seen over the sloping front track run)
    zsk = 0.66 * track_h
    xf0, xf1 = 0.05 * k - (length - 0.5 * k) / 2, 0.05 * k + (length - 0.5 * k) / 2
    m.box((x_hood0 - xf0, wi, zf - zb), at=((x_hood0 + xf0) / 2, 0, zb), origin='b', mat="dark")
    m.box((xf1 - x_hood0, wi, zsk - zb), at=((xf1 + x_hood0) / 2, 0, zb), origin='b', mat="dark")
    m.box((x_guard - 0.3 * k - x_hood0, wi, hood_z0 + 0.03 - zsk), at=((x_guard - 0.3 * k + x_hood0) / 2, 0, zsk), origin='b')
    m.box((0.5 * k, min(wi, 2.0 * kr), 1.15 * kr), at=(x_rear + 0.25 * k, 0, 0.45 * kr), origin='b', mat="dark")
    # radiator guard: frame around the hood nose with the lift-cylinder yokes on its shoulders
    gw = hood_w + 0.12 * k
    m.box((0.3 * k, gw, hood_top + 0.06 * k - zb - 0.1), at=(x_guard - 0.15 * k, 0, zb + 0.1), origin='b')
    m.box((0.04, gw - 0.3 * k, hood_h * 0.62), at=(x_guard + 0.01, 0, hood_z0 + 0.2 * k), origin='b', mat="dark")
    for sy in (-1, 1):
        m.box((0.34 * k, 0.3 * k, 0.34 * k), at=(x_guard - 0.15 * k, sy * yoke_y, yoke_z), mat="body")
        m.cyl(0.07 * k, 0.4 * k, axis='Y', at=(x_guard - 0.15 * k, sy * yoke_y, yoke_z), segs=8, mat="metal")
    # fenders / operator platform over the tracks beside cab and tank
    # (narrow, over the inner half of the tracks only: grousers and sprocket apex stay visible)
    yo = gauge / 2 + track_w / 2
    yf = gauge / 2 + 0.04
    fx0, fx1 = x_tank0 - 0.05, x_hood0 + 0.55 * k
    for sy in (-1, 1):
        m.box((fx1 - fx0, yf - hood_w / 2 + 0.1, 0.06), at=((fx0 + fx1) / 2, sy * (yf + hood_w / 2 - 0.1) / 2, zf), origin='b', mat="dark")
        # hydraulic tank / battery box on the fender ahead of the cab door
        bw_ = min(0.5 * k, yf - hood_w / 2)
        m.box((0.5 * k, bw_, 0.55 * k), at=(fx1 - 0.3 * k, sy * (hood_w / 2 + bw_ / 2), zf + 0.06), origin='b')
    m.box((cab_l + 0.1, 1.6 * ck + 0.15, cab_z - zf), at=(cab_x, 0, zf), origin='b', mat="dark")
    # fuel tank across the rear
    tw = min(yo * 2 - 0.3, 2.3 * k)
    m.box((tank_l, tw, 1.15 * k), at=(x_tank0 + tank_l / 2, 0, zf + 0.05), origin='b', taper=(0.8, 0.94))
    m.cyl(0.07 * k, 0.08, axis='Z', at=(x_tank0 + tank_l / 2, tw * 0.3, zf + 0.05 + 1.15 * k + 0.03), segs=8, mat="metal")
    # ROPS: two posts behind the cab and a roof beam
    cab_top = cab_z + 2.3 * ck
    ry = 0.8 * ck + 0.16
    xr = cab_x - cab_l / 2 + 0.2 * ck
    for sy in (-1, 1):
        m.beam((xr, sy * ry, zf), (xr, sy * ry, cab_top + 0.06), 0.2 * ck, 0.14 * ck, mat="body", up=(0, 1, 0))
    m.box((0.24 * ck, 2 * ry + 0.14 * ck, 0.14 * ck), at=(xr, 0, cab_top + 0.08))
    m.box((1.5 * ck, 2 * ry, 0.07), at=(xr + 0.72 * ck, 0, cab_top + 0.12), mat="white")
    # second paint colour: stripe along the hood, cap of the radiator guard, band round the fuel tank
    m.box((hood_l + 0.02, 0.24 * hood_w, 0.05), at=(x_hood0 + hood_l / 2, 0, hood_top + 0.06), origin='b', mat="trim")
    m.box((0.33 * k, gw + 0.03, 0.12 * k), at=(x_guard - 0.15 * k, 0, hood_top + 0.02 * k), mat="trim")
    m.box((0.915 * tank_l + 0.04, 0.965 * tw + 0.05, 0.2 * k), at=(x_tank0 + tank_l / 2, 0, zf + 0.05 + 0.52 * k), origin='b', mat="trim",
          taper=(0.96, 0.99))
    # paint band along the hood sides
    ze = hood_top - 0.03 * hood_w
    for sy in (-1, 1):
        m.box((hood_l, 0.08, 0.17 * k), at=(x_hood0 + hood_l / 2, sy * (hood_w / 2 + 0.03), ze - 0.14 * k), mat="trim")
    # exhaust stack (right) and air pre-cleaner (left) on the hood
    ex_x = x_hood0 + 0.55 * hood_l
    m.cyl(0.085 * k, 0.5 * k, axis='Z', at=(ex_x, -hood_w * 0.24, hood_top + 0.2 * k), segs=8, mat="dark")
    m.cyl(0.055 * k, 0.85 * k, axis='Z', at=(ex_x, -hood_w * 0.24, hood_top + 0.8 * k), segs=8, mat="metal")
    m.cyl(0.07 * k, 0.3 * k, axis='Z', at=(ex_x - 0.5 * k, hood_w * 0.24, hood_top + 0.12 * k), segs=8, mat="metal")
    m.cyl(0.15 * k, 0.2 * k, axis='Z', at=(ex_x - 0.5 * k, hood_w * 0.24, hood_top + 0.36 * k), segs=10, mat="dark")
    b.commit("tractor", m, parent=root)
    b.rig(b.empty("smoke", at=(ex_x, -hood_w * 0.24, hood_top + 1.25 * k)), name="smoke", rate=0.2)

    bs = sockets(bl)["blade"]
    b.socket("blade", at=(pa.x + bs.translation.x * sb, 0, pa.z + bs.translation.z * sb),
             rot=tuple(degrees(a) for a in bs.to_euler('XYZ')), parent=root)
    b.socket("cab", at=(cab_x, 0, cab_z), parent=root)
    b.socket("drawbar", at=(x_rear, 0, 0.8 * kr), rot=(0, 0, 180), parent=root)
    if rip:
        b.socket("ripper_tip", at=(x_rear + sock(rip, "tip").x * kr, 0, 0.8 * kr + sock(rip, "tip").z * kr), parent=root)
    b.socket("undercarriage", parent=root)


# ==============================================================================================
# lattice-boom crawler crane
# ==============================================================================================
@vehicle("Crane.Crawler", show=[{}, dict(boom=30.0, boom_angle=58.0, load='pipes')])
def crane_crawler(b, boom=42.0, boom_angle=68.0, hook=12.0, slew=0.0, load=None):
    """Lattice-boom crawler crane (Liebherr LR 1250-1300 / Manitowoc 250-300 t class).
    A.Undercarriage.Crawler (9 m tracks, 1.1 m shoes, 7.1 m over the tracks) + A.Upper.Crane (houses,
    outboard cab, winches, counterweight, gantry) + P.Boom.Lattice + P.Sheave.Block at the head +
    P.HookBlock; glue: boom pendants / luffing ropes from the gantry and the hoist rope.
    ORIGIN: ground, on the slew axis; front +X.
    Size: undercarriage 9.0 x 7.1, upper frame 3.4 wide (counterweight 5.0), tail swing 5.8; boom head
    ~41 m high at the default 68 deg / 42 m boom.
    Parameters: boom = boom length (20..70 m), boom_angle = boom above horizontal (15..85 deg), hook =
      hook-block pin height above ground, slew (+ left), load = None | 'pipes' (a bundle on a lifting beam).
    RIG: slew; boom (30..82, with a load 30..72); hoist = hook block below the boom head in metres (negative; the head is at
      foot + boom * sin(angle)); tip = hook saddle; load = underside of a carried load, cargo = the pipes.
      Pendants and hoist ropes follow, and hook and ropes hang plumb by themselves.
    Sockets: slew, boom_pivot, cab, boom_tip, hook (hook saddle: the load hangs here)."""
    uc = undercarriage_crawler(length=9.0, height=1.3, width=1.1, gauge=6.0, slew_d=2.6)
    bw0 = 1.9                                       # boom foot width: the upper keeps its cab clear of it
    up = upper_crane(boom_w=bw0)
    turret, zs, bp = _slewing(b, uc, up, slew, joint="slew", rate=12)
    A = _clamp(boom_angle, 15.0, 85.0)
    bm = boom_lattice(length=boom, w0=bw0, h0=bw0, w1=0.9, h1=0.9)
    lo, hi = min(30.0, A), max(72.0 if load else 82.0, A)      # working range; steeper, the pipes would touch the boom
    bj = b.joint("boom", "pitch", at=bp, rot=(0, -A, 0), parent=turret, min=lo, max=hi, rate=2.5)
    b.add(bm, parent=bj, name="boom")

    def bw(name):
        p = sock(bm, name)
        q = _pitch((p.x, p.z), A)
        return (bp.x + q[0], bp.z + q[1])
    T, Tt = bw("tip"), bw("top_tip")
    # everything at the boom head hangs plumb from the head pin
    head = _plumb(b, "head", bj, (boom, 0.0), turret)
    dx = 0.75
    hx = T[0] + dx
    b.add(sheave_block(d=0.9, n=2), at=(dx, 0, -0.2), parent=head, name="head_sheaves")
    b.beam("head_stub", (-0.1, 0, 0), (dx + 0.1, 0, 0.25), 0.5, 0.3, parent=head)
    # floodlight and aviation beacon at the head, sign boards on the boom flanks
    m = b.buf()
    m.box((0.3, 0.5, 0.2), at=(0.1, 0, -0.45), mat="dark")
    m.box((0.24, 0.42, 0.05), at=(0.1, 0, -0.57), mat="lens")
    m.cyl(0.05, 0.5, axis='Z', at=(0.1, 0, 0.55), segs=6)
    m.cyl(0.14, 0.24, axis='Z', at=(0.1, 0, 0.9), segs=8, mat="beacon")
    b.commit("head_lamps", m, parent=head)
    b.light("flood_head", "flood", at=(0.1, 0, -0.6), parent=head, pitch=-90, cd=18000, range=38, angle=40)
    m = b.buf()
    x0, x1 = 0.24 * boom, 0.24 * boom + 6.0
    wy = [bw0 / 2 + (0.45 - bw0 / 2) * x / boom + 0.2 for x in (x0, x1)]
    for sy in (-1, 1):
        for d, h_, mt in ((0.0, 0.62, "trim"), (0.025, 0.46, "body")):
            m.beam((x0 + (d and 0.12), sy * (wy[0] + d), 0), (x1 - (d and 0.12), sy * (wy[1] + d), 0), 0.05, 2 * h_, mat=mt, up=(0, 0, 1))
    b.commit("sign_boards", m, parent=bj)
    hb = hook_block(d=0.8, n=2)
    seat = sock(hb, "hook").z
    pc = load_pipes(length=9.0, d=0.6, rows=2) if load else None
    lz = seat - 2.6 - (sock(pc, "top").z if load else 0.0)
    low = 0.3 - lz if load else 2.0                 # lowest hook pin height
    hz = _clamp(hook - zs, low - zs, T[1] - 3.0)
    top = zs + bp.z + boom * sin(radians(hi))
    hj = b.joint("hoist", "up", at=(dx, 0, hz - T[1]), parent=head, min=round(low - top, 2), max=-3.0, rate=2.0)
    b.add(hb, parent=hj, name="hook_block")
    _pin(b, "tip", (0, seat), hj)
    if load:
        m = b.buf()
        m.box((0.22, 5.0, 0.3), at=(0, 0, seat - 1.7), mat="accent")
        for sy in (-1, 1):
            m.tube((0, 0, seat), (0, sy * 2.3, seat - 1.55), 0.035, mat="dark", segs=5)
            for sx in (-1, 1):
                m.tube((0, sy * 2.3, seat - 1.8), (sx * 0.7, sy * 2.3, seat - 2.6), 0.035, mat="dark", segs=5)
        b.commit("lifting_beam", m, parent=hj)
        b.rig(b.add(pc, at=(0, 0, lz), rot=(0, 0, 90), parent=hj, name="cargo"), name="cargo")
    _pin(b, "load", (0, lz), hj)
    gan, wn = sock(up, "gantry"), sock(up, "winch")
    r, pn, wr, hr, fl = (b.buf() for _ in range(5))
    for sy in (-1, 1):
        r.tube((gan.x, sy * 0.5, gan.z), (sock(up, "rear").x + 0.9, sy * 0.7, sock(up, "counterweight").z - 0.1), 0.04, mat="dark", segs=6)
        pn.tube((0, sy * 0.5, 0), (1, sy * 0.45, 0), 0.04, mat="dark", segs=6)
        fl.tube((0, 0.08 * sy, sy * 0.35), (1, 0.08 * sy, sy * 0.3), 0.03, mat="dark", segs=6)
    b.commit("ropes", r, parent=turret)
    wr.tube((0, 0, 0), (1, 0, 0), 0.03, mat="dark", segs=6)
    # pendants; hoist rope from the winch over a guide on the boom to the head; falls of the hook block
    pt, tm = sock(bm, "top_tip"), sock(bm, "top_mid")
    _pin(b, "pendant", (pt.x, pt.z), bj)
    guide = _pin(b, "guide", (tm.x + 0.3 * sin(radians(A)), tm.z + 0.3 * cos(radians(A))), bj)
    G = local_matrix(guide).translation
    H = local_matrix(_pin(b, "head_rope", (dx - 0.1, 0.3), head)).translation
    M = local_matrix(turret)
    b.aimed("pendants", pn, M @ gan, local_matrix(bj) @ pt, "pendant", parent=turret, stretch=True)
    w1 = b.aimed("winch_rope", wr, M @ Vector((wn.x, 0, wn.z)), G, "guide", parent=turret, stretch=True)
    b.aimed("boom_rope", w1, G, H, "head_rope", parent=bj, stretch=True)
    b.aimed("falls", fl, local_matrix(head) @ Vector((dx, 0, -0.2)), local_matrix(hj).translation, "hoist", parent=head, stretch=True)
    b.socket("boom_tip", at=(T[0], 0, T[1]), parent=turret)
    b.socket("hook", at=(hx + sock(hb, "hook").x, 0, hz + sock(hb, "hook").z), parent=turret)
