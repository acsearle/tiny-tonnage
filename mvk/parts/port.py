"""mvk.parts.port -- container-terminal specific parts.

P.Leg.Gantry           U-shaped yard-gantry side frame (sill + two legs, no cap beam)
P.Bogie.RTG            rubber-tyred gantry wheel bogie (2 or 4 EM wheels under a slewing pad)
P.Reel.Cable           motorised cable reel (rail-mounted cranes)
P.Frame.Straddle.Side  one side frame of a straddle carrier (wheel beam, wheel struts, two columns)
P.Frame.LiftTruck      heavy lift-truck chassis (reach stacker / empty container handler)
P.Boom.Telescopic      reach-stacker telescopic box boom
P.Spreader.TopLift     reach-stacker toplift spreader with rotator
P.Mast.LiftTruck       heavy forklift / empty-handler duplex mast with carriage
P.Spreader.SideLift    empty-container side-lift attachment for the mast carriage

Shared tyre size for port machines: PORT_TIRE_D x PORT_TIRE_W (18.00R25: 1.6 m x 0.5 m).
"""
from mvk.core import part, STD
from mvk.parts.wheels import wheel_em

PORT_TIRE_D, PORT_TIRE_W = 1.6, 0.5
STRADDLE_TIRE_W = 0.45      # 16.00R25 on straddle carriers (keeps the machine 5 m wide)
STRADDLE_STRUT = 0.24       # wheel centre plane -> inboard face of the wheel strut is w/2 + this
_CONT_L = {20: STD["CONT_L20"], 40: STD["CONT_L40"], 45: STD["CONT_L45"]}


YARD_ROW_PITCH = 2.84     # container row pitch in an RTG block
YARD_LANE_W = 3.5         # truck lane width under a yard gantry
YARD_GAP = 0.7            # gap between the block and the truck lane


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def yard_lane_offset(rows, row_pitch=YARD_ROW_PITCH):
    """Distance (y) from the centre of a `rows` wide container block to the centre of the truck lane
    beside it (plain python helper shared by A.Stack.Container and the yard gantries)."""
    return ((rows - 1) * row_pitch + STD["CONT_W"]) / 2 + YARD_GAP + YARD_LANE_W / 2


def yard_layout(clear, row_pitch=YARD_ROW_PITCH):
    """Rows / block centre / lane centre under a yard gantry with `clear` metres between its side
    frames: returns (rows, stack_y, lane_y).  The block + gap + lane group is centred in the clear
    width, block on the -Y side, lane on the +Y side (plain python helper)."""
    rows = max(1, int((clear - YARD_LANE_W - YARD_GAP - 1.0 - STD["CONT_W"]) / row_pitch) + 1)
    bw = (rows - 1) * row_pitch + STD["CONT_W"]
    stack_y = -(bw + YARD_GAP + YARD_LANE_W) / 2 + bw / 2
    return rows, stack_y, stack_y + yard_lane_offset(rows, row_pitch)


# ----------------------------------------------------------------------------------------------
# RTG wheel bogie
# ----------------------------------------------------------------------------------------------
def bogie_rtg_drop(d=PORT_TIRE_D):
    """Mount face -> ground distance of P.Bogie.RTG for tyre diameter d (plain python helper)."""
    return d + 0.75


@part("Bogie.RTG", show=[{}, dict(wheels=4), dict(steer=90.0)])
def bogie_rtg(b, wheels=2, d=PORT_TIRE_D, w=PORT_TIRE_W, steer=0.0):
    """Rubber-tyred gantry (RTG) corner bogie: slewing pad under the sill beam, balance beam, and two
    wheel stations in line along X.  wheels=2: one P.Wheel.EM per station in a two-plate fork (8-wheel
    RTG); wheels=4: a twin pair per station either side of a centre strut (16-wheel RTG).
    ORIGIN: centre of the top mounting face (bolts under the sill beam end); tyres touch the ground at
      z = -(d + 0.75) (= -bogie_rtg_drop(d)).
    Extent: x +-(d + 0.23), y +-(w/2 + 0.6) (wheels=4: +-(w + 0.2)), z -drop..0.
    Params: wheels 2 | 4; d, w tyre size; steer (degrees: the whole truck slews under the pad, 90 =
      cross-travel).
    Sockets: mount (origin), ground (0, 0, -drop)."""
    if wheels not in (2, 4):
        raise ValueError("P.Bogie.RTG: wheels must be 2 or 4")
    pitch = d + 0.45
    drop = bogie_rtg_drop(d)
    zc = -(drop - d / 2)                  # wheel centre
    pz = -0.15                            # slew plane
    m = b.buf()
    m.cyl(0.55, 0.15, axis='Z', at=(0, 0, -0.075), mat="metal", segs=12)
    b.commit("pad", m)
    piv = b.empty("slew", at=(0, 0, pz), rot=(0, 0, steer))
    zb0, zb1 = -0.62 - pz, 0.0            # balance beam (slew space)
    zw = zc - pz
    m = b.buf()
    m.box((pitch + 0.9, 0.62, zb1 - zb0), at=(0, 0, zb0), origin='b')
    m.cyl(0.5, 0.06, axis='Z', at=(0, 0, 0.0), mat="dark", segs=12)
    for sx in (-1, 1):
        x = sx * pitch / 2
        prof = [(x - 0.4, zb0), (x + 0.4, zb0), (x + 0.2, zw - 0.22), (x - 0.2, zw - 0.22)]
        if wheels == 2:
            for sy in (-1, 1):
                m.extrude(prof, 0.1, plane='XZ', at=(0, sy * (w / 2 + 0.1), 0))
            m.cyl(0.12, w + 0.42, axis='Y', at=(x, 0, zw), mat="metal", segs=8)
            m.box((0.45, 0.4, 0.42), at=(x, w / 2 + 0.35, zw), mat="dark")          # travel drive
            m.box((0.9, w + 0.3, 0.06), at=(x, 0, zb0 - 0.03))
        else:
            m.extrude(prof, 0.24, plane='XZ')
            m.cyl(0.12, 2 * w + 0.4, axis='Y', at=(x, 0, zw), mat="metal", segs=8)
            m.box((0.4, 0.3, 0.5), at=(x + sx * 0.38, 0, zw + 0.25), mat="dark")    # travel drive
            m.box((0.9, 2 * w + 0.4, 0.06), at=(x, 0, zb0 - 0.03))
    b.commit("truck", m, parent=piv)
    wc = wheel_em(d=d, w=w)
    for i, sx in enumerate((-1, 1)):
        x = sx * pitch / 2
        if wheels == 2:
            b.add(wc, at=(x, 0, zw), parent=piv, name=f"wheel_{i}")
        else:
            yo = w / 2 + 0.14
            b.add(wc, at=(x, yo, zw), parent=piv, name=f"wheel_{i}l")
            b.add(wc, at=(x, -yo, zw), rot=(0, 0, 180), parent=piv, name=f"wheel_{i}r")
    b.socket("mount", at=(0, 0, 0))
    b.socket("ground", at=(0, 0, -drop))


# ----------------------------------------------------------------------------------------------
# cable reel
# ----------------------------------------------------------------------------------------------
@part("Reel.Cable", show=[{}])
def reel_cable(b, d=4.0, width=0.6):
    """Motorised monospiral cable reel on an A-stand: the power supply of rail-mounted cranes (STS, RMG,
    stacker-reclaimers), standing on a sill beam.
    ORIGIN: centre of the base plate (z=0 = the deck it stands on).  Reel axis along Y; the cable
      leaves the drum in the XZ plane.
    Extent: x +-d/2, y +-(width/2 + 0.75), z 0..d + 0.5.
    Params: d (flange diameter), width (between flanges).
    Sockets: axis (reel centre), cable (bottom of the wound cable, where it drops to the ground), base."""
    zc = d / 2 + 0.5
    m = b.buf()
    m.box((0.6 * d + 0.4, width + 1.0, 0.12), at=(0, 0, 0), origin='b')
    for sy in (-1, 1):
        y = sy * (width / 2 + 0.3)
        for sx in (-1, 1):
            m.beam((sx * 0.3 * d, y, 0.1), (0, y, zc), 0.2, 0.16, up=(0, 1, 0))
        m.beam((-0.2 * d, y, zc * 0.35), (0.2 * d, y, zc * 0.35), 0.14, 0.12, up=(0, 1, 0))
    hw = width / 2
    for sy in (-1, 1):                                   # spoked flanges (thin rings + spokes)
        m.lathe([(0.47 * d, sy * hw - 0.04), (0.5 * d, sy * hw - 0.04), (0.5 * d, sy * hw + 0.04),
                 (0.47 * d, sy * hw + 0.04)], axis='Y', at=(0, 0, zc), segs=16, caps=False)
        for k in range(4):
            m.box((d * 0.96, 0.06, 0.12), at=(0, sy * hw, zc), rot=(0, k * 45, 0))
    m.lathe([(0.2 * d, -hw), (0.41 * d, -hw), (0.41 * d, hw), (0.2 * d, hw)], axis='Y', at=(0, 0, zc), segs=16,
            mat="dark")                                  # wound cable
    m.cyl(0.22, width + 1.0, axis='Y', at=(0, 0, zc), mat="metal", segs=8)
    m.box((0.6, 0.45, 0.6), at=(0, -hw - 0.55, zc), mat="dark")                     # drive
    b.commit("reel", m)
    b.socket("axis", at=(0, 0, zc))
    b.socket("cable", at=(0, 0, zc - 0.41 * d))
    b.socket("base", at=(0, 0, 0))


# ----------------------------------------------------------------------------------------------
# straddle carrier side frame
# ----------------------------------------------------------------------------------------------
def straddle_wheel_xs(d=PORT_TIRE_D, wheels=4):
    """x positions (front to rear) of the wheels of P.Frame.Straddle.Side."""
    pitch = d + 0.7
    return [(wheels - 1) / 2 * pitch - i * pitch for i in range(wheels)]


@part("Frame.Straddle.Side", show=[{}])
def frame_straddle_side(b, length=9.2, height=13.7, col_spread=5.4, d=PORT_TIRE_D, w=STRADDLE_TIRE_W, wheels=4,
                        side=1):
    """One side frame of a straddle carrier (Kalmar / Konecranes 1-over-3 class): lower wheel beam with
    tapered noses, a fork (heavy strut + hub motor on the INBOARD side, thin leg outboard) and axle for
    each of the in-line wheels (tyre under the beam), two box columns, upper longitudinal beam.  The wheels are
    not included: add P.Wheel.EM(d, w) at the wheel_N sockets.
    ORIGIN: on the ground under the centre of the wheel beam, y=0 = the wheel / column centre plane.
    Extent: x +-length/2, y: inboard to (w/2 + 0.24) (STRADDLE_STRUT; hub motors 0.1 more), outboard to
      (w/2 + 0.14), z d/2-0.3 .. height.
    Params: length (wheel beam), height (ground to top of the upper beam), col_spread (column centres),
      d, w (tyre), wheels (per side, in line), side +1 = left-hand frame (inboard is -Y), -1 = right-hand
      frame (real geometry, no negative scale).
    Sockets: wheel_1 .. wheel_N (wheel centres, front to rear), top (0, 0, height), top_front /
      top_rear (column top centres), beam (top of the wheel beam, centre), col_front / col_rear (column
      centre lines at wheel-beam top)."""
    s = 1 if side >= 0 else -1
    L, H = float(length), float(height)
    xs = straddle_wheel_xs(d, wheels)
    zb0 = d + 0.18
    zb1 = zb0 + 0.85
    bw = 0.8
    m = b.buf()
    m.box((L - 1.4, bw, zb1 - zb0), at=(0, 0, zb0), origin='b')
    for sx in (-1, 1):
        m.extrude([(sx * (L / 2 - 0.7), zb0), (sx * L / 2, zb0 + 0.4), (sx * L / 2, zb1), (sx * (L / 2 - 0.7), zb1)],
                  bw, plane='XZ')
        m.box((0.12, bw + 0.1, 0.5), at=(sx * (L / 2 + 0.04), 0, zb1 - 0.25), mat="accent")      # bumper
    m.box((L - 1.2, bw + 0.08, 0.06), at=(0, 0, zb1), origin='b')
    m.box((L - 0.5, bw + 0.05, 0.3), at=(0, 0, zb1 - 0.25), mat="trim")
    st = 0.14                                         # strut plate thickness
    yi = -s * (w / 2 + STRADDLE_STRUT - st / 2)       # strut centre plane (inboard)
    for x in xs:
        m.extrude([(x - 0.36, zb0), (x + 0.36, zb0), (x + 0.24, d / 2 - 0.28), (x - 0.24, d / 2 - 0.28)], st,
                  plane='XZ', at=(0, yi, 0))
        yo = s * (w / 2 + 0.1)                        # thin outboard fork leg
        m.extrude([(x - 0.3, zb0), (x + 0.3, zb0), (x + 0.16, d / 2 - 0.2), (x - 0.16, d / 2 - 0.2)], 0.08,
                  plane='XZ', at=(0, yo, 0))
        m.cyl(0.14, w + 0.5, axis='Y', at=(x, (yi + yo) / 2, d / 2), mat="metal", segs=8)
        m.cyl(0.3, 0.1, axis='Y', at=(x, yi - s * (st / 2 + 0.05), d / 2), mat="dark", segs=10)            # hub motor
        m.box((d * 0.7, w + 0.2, 0.06), at=(x, 0, zb0 - 0.06), origin='b', mat="dark")
    cx, cy = 0.66, 0.56
    for sx in (-1, 1):
        x = sx * col_spread / 2
        m.box((cx, cy, H - zb1), at=(x, 0, zb1), origin='b')
        m.box((cx + 0.3, cy + 0.14, 0.1), at=(x, 0, zb1 + 0.06), origin='b')
        m.extrude([(x - sx * (cx / 2), zb1 + 1.5), (x - sx * (cx / 2 + 1.1), zb1 + 0.05),
                   (x - sx * (cx / 2), zb1 + 0.05)], 0.12, plane='XZ')
        m.extrude([(x - sx * (cx / 2), H - 0.6 - 1.2), (x - sx * (cx / 2 + 0.9), H - 0.6),
                   (x - sx * (cx / 2), H - 0.6)], 0.12, plane='XZ')
        nb = max(1, int(round((H - zb1) / 4.0)))
        for i in range(1, nb):
            m.box((cx + 0.1, cy + 0.1, 0.1), at=(x, 0, zb1 + (H - zb1) * i / nb))
        m.box((cx + 0.05, cy + 0.05, 1.3), at=(x, 0, zb1 + (H - zb1) / nb + 0.75), mat="trim")
    m.box((col_spread + cx, cy, 0.6), at=(0, 0, H - 0.6), origin='b')
    for sx, n in ((1, "front"), (-1, "rear")):
        m.box((0.14, 0.45, 0.22), at=(sx * (col_spread / 2 + cx / 2 + 0.05), 0, H - 1.0), mat="lens")
        b.light("flood_" + n, "flood", at=(sx * (col_spread / 2 + cx / 2 + 0.1), 0, H - 1.0), pitch=-52,
                yaw=0 if sx > 0 else 180)
    b.commit("frame", m)
    for i, x in enumerate(xs):
        b.socket(f"wheel_{i + 1}", at=(x, 0, d / 2))
    b.socket("top", at=(0, 0, H))
    b.socket("top_front", at=(col_spread / 2, 0, H))
    b.socket("top_rear", at=(-col_spread / 2, 0, H))
    b.socket("beam", at=(0, 0, zb1))
    b.socket("col_front", at=(col_spread / 2, 0, zb1))
    b.socket("col_rear", at=(-col_spread / 2, 0, zb1))


# ----------------------------------------------------------------------------------------------
# heavy lift-truck chassis (reach stacker, empty container handler, heavy forklift)
# ----------------------------------------------------------------------------------------------
@part("Frame.LiftTruck", show=[{}, dict(towers=False, wheelbase=4.5, rear_overhang=1.3)])
def frame_lifttruck(b, wheelbase=6.5, width=2.0, pivot_z=4.0, towers=True, d=PORT_TIRE_D, w=PORT_TIRE_W,
                    rear_track=2.6, rear_overhang=0.85):
    """Chassis of a heavy lift truck (reach stacker Kalmar DRG450 class; with towers=False an empty
    container handler / heavy forklift): deep box frame with a raised tail over the steer axle, rear
    steer-axle beam, flat fenders over the front duals and the rear wheels, side tanks with steps,
    and (towers=True) the twin boom-pivot towers rising from the rear of the frame plus the lift-ram
    lugs behind the front axle.  Axles, wheels, counterweight, hood, cab and boom are separate items.
    ORIGIN: on the GROUND, centreline, mid-wheelbase.  +X = front (the load end).
    Extent: x -(wheelbase/2 + rear_overhang) .. +(wheelbase/2 + 0.95) (fender noses +1.1), y +-2.07,
      z 0.7 .. 1.55 frame top (fenders d + 0.2; towers to pivot_z + 0.4).
    Params: wheelbase, width (frame box), pivot_z (boom pivot pin height above ground), towers, d, w
      (tyre), rear_track (centre distance of the single rear steer wheels), rear_overhang (steer axle
      to the frame tail, where the counterweight bolts on).
    Sockets: axle_front (front axle centre: P.Axle.EM), axle_rear (steer axle centre), hub_rl / hub_rr
      (flange faces of the steer-axle beam: attach P.Hub.EM by its 'mount' socket), cab (frame top,
      0.55 ahead of centre; a cab may sit up to 0.25 lower, in a well between the frame sides), hood (frame top, centre of a 3 m engine hood ending flush with the frame tail), counterweight (rear face of the frame
      at frame-underside level), deck (frame top centre), front (front face of the frame, mid height);
      towers only: boom_pivot (pin centre, 0.2 behind the steer axle), ram_l / ram_r (lift-ram foot
      pins on the frame top 0.65 behind the front axle, y +-0.85)."""
    xf, xr = wheelbase / 2, -wheelbase / 2
    z0, z1 = 0.7, 1.55
    hw = width / 2
    k = d / STD["EM_TIRE_D"]
    m = b.buf()
    xt = xr - float(rear_overhang)
    m.extrude([(xt, 1.0), (xt, z1), (xf + 0.95, z1), (xf + 0.95, 0.95), (xf - 1.1, z0), (xr + 1.3, z0),
               (xr + 0.95, 1.0)], width, plane='XZ')
    m.box((xf + 0.95 - xt + 0.05, width + 0.06, 0.06), at=((xt + xf + 0.95) / 2, 0, z1), origin='b', mat="dark")
    # steer axle beam between the hub flanges
    yfl = rear_track / 2 - (w / 2 + 0.25 * k)
    m.box((0.5, 2 * yfl, 0.42), at=(xr, 0, d / 2))
    m.box((0.7, 0.5, 0.5), at=(xr, 0, d / 2 + 0.25))
    # fenders
    yo = 2 * w + 1.07                                  # outer face of the front duals (see V.ReachStacker)
    for sy in (-1, 1):
        yc, fw = sy * (hw + yo) / 2, yo - hw
        zf = d + 0.14
        m.box((d * 0.95, fw, 0.07), at=(xf, yc, zf), origin='b')
        m.beam((xf - d * 0.47, yc, zf + 0.035), (xf - d * 0.47 - 0.42, yc, zf - 0.5), fw, 0.07, up=(1, 0, 0))
        m.beam((xf + d * 0.47, yc, zf + 0.035), (xf + d * 0.47 + 0.3, yc, zf - 0.35), fw, 0.07, up=(1, 0, 0))
        yr = sy * rear_track / 2
        m.box((d * 0.9, w + 0.2, 0.07), at=(xr, yr, zf), origin='b')
        m.beam((xr + d * 0.45, yr, zf + 0.035), (xr + d * 0.45 + 0.35, yr, zf - 0.45), w + 0.2, 0.07, up=(1, 0, 0))
        m.box((0.3, 0.3, zf - z1 + 0.05), at=(xr - 0.5, sy * (hw + 0.12), z1 - 0.05), origin='b')
        # side tanks between the axles, steps on the left
        xa, xb = xr + d / 2 + 0.55, xf - d / 2 - 0.55
        if xb - xa > 0.8:
            m.box((xb - xa, 0.62, 0.85), at=((xa + xb) / 2, sy * (hw + 0.31), z0), origin='b',
                  mat="body")
            m.box((xb - xa - 0.1, 0.05, 0.3), at=((xa + xb) / 2, sy * (hw + 0.62), z0 + 0.55), mat="trim")
            m.box((0.5, 0.3, 0.05), at=(xb - 0.3, sy * (hw + 0.62 + 0.15), 0.55), origin='b', mat="metal")
            m.box((0.5, 0.3, 0.05), at=(xb - 0.3, sy * (hw + 0.62 + 0.15), 1.0), origin='b', mat="metal")
    b.socket("axle_front", at=(xf, 0, d / 2))
    b.socket("axle_rear", at=(xr, 0, d / 2))
    b.socket("hub_rl", at=(xr, yfl, d / 2))
    b.socket("hub_rr", at=(xr, -yfl, d / 2), rot=(0, 0, 180))
    b.socket("cab", at=(0.55, 0, z1 + 0.06))
    b.socket("hood", at=(xt + 1.55, 0, z1 + 0.06))
    b.socket("counterweight", at=(xt, 0, 1.0))
    b.socket("deck", at=(0, 0, z1 + 0.06))
    b.socket("front", at=(xf + 0.95, 0, (0.95 + z1) / 2))
    if towers:
        px, pz = xr - 0.2, float(pivot_z)
        ty = 0.62
        for sy in (-1, 1):
            m.extrude([(max(xt, xr - 1.0), z1), (xr + 1.7, z1), (px + 0.42, pz - 0.05), (px + 0.15, pz + 0.4),
                       (px - 0.35, pz + 0.38), (px - 0.5, pz - 0.2)], 0.14, plane='XZ', at=(0, sy * ty, 0))
            m.box((0.5, 0.3, 0.3), at=(xf - 0.65, sy * 0.85, z1 + 0.02), origin='b', taper=(0.5, 1.0))
        m.cyl(0.14, 2 * ty + 0.4, axis='Y', at=(px, 0, pz), mat="metal", segs=8)
        m.box((0.12, 2 * ty, 0.5), at=(px - 0.4, 0, pz - 0.7))
        b.socket("boom_pivot", at=(px, 0, pz))
        b.socket("ram_l", at=(xf - 0.65, 0.85, z1 + 0.28))
        b.socket("ram_r", at=(xf - 0.65, -0.85, z1 + 0.28))
    for sy, n in ((1, "l"), (-1, "r")):
        m.box((0.1, 0.3, 0.2), at=(xf + 0.99, sy * (hw - 0.3), z1 - 0.2), mat="lens")
        m.box((0.08, 0.35, 0.16), at=(xr - d * 0.45, sy * rear_track / 2, d + 0.06), mat="red")
        b.light("head_" + n, "head", at=(xf + 1.1, sy * (hw - 0.3), z1 - 0.2), pitch=-8)
    b.commit("frame", m)


def boom_telescopic_tip(length=8.0, extend=0.0, h=0.9):
    """(x, z) of the head pin ('tip' socket) of P.Boom.Telescopic in boom space (plain python helper,
    lets a vehicle solve its pose before building the boom)."""
    return length + _clamp(float(extend), 0.0, 0.85 * length) + 0.65, -h / 2 - 0.35


@part("Boom.Telescopic", show=[{}, dict(extend=5.0)])
def boom_telescopic(b, length=8.0, extend=1.0, w=0.8, h=0.9, ram_y=0.85, ram_x=0.42, tilt=0.0):
    """Two-section telescopic box boom of a reach stacker: outer section with pivot bosses, collar and
    lift-ram trunnion pins on its flanks, inner section sliding out by `extend`, boom head with the fork
    and pin from which the spreader hangs.  Nothing hangs below the underside of the outer section
    (z = -h/2), so the boom can lie flat just above a cab roof.
    ORIGIN: pivot pin centre (axis Y); the boom extends along +X.
    Extent: x -0.55 .. length + extend + 1.0, y +-w/2 (trunnion pins +-(ram_y + 0.12)), z -h/2 .. h/2 +
      0.2 (head fork down to -h/2 - 0.55).
    Params: length (pivot to the end of the outer section), extend (inner section travel, 0..0.85
      length), w, h (outer section), ram_y (lift-ram pin offset each side), ram_x (trunnion position as a
      fraction of length), tilt (degrees, of the joint at the head pin).
    Rig: joints extend (forward, metres of extension) and, at the head pin under it, tilt (pitch): what hangs from
      the boom rides on it with a 'mount' record.
    Sockets: pivot (origin), tip (head pin centre: hang P.Spreader.TopLift here; = boom_telescopic_tip()),
      ram_l / ram_r (lift ram pins, on the lower flanks at z = -h/2 + 0.2), top (top of the outer
      section at mid length)."""
    L = float(length)
    e = _clamp(float(extend), 0.0, 0.85 * L)
    m = b.buf()
    m.extrude([(-0.55, -0.3 * h), (-0.55, 0.5 * h), (L, 0.5 * h), (L, -0.5 * h), (0.5, -0.5 * h)], w, plane='XZ')
    m.box((0.3, w + 0.12, h), at=(L - 0.15, 0, 0.03))
    m.box((0.2, w + 0.1, h), at=(L * 0.72, 0, 0.03))
    m.box((0.68 * L - 0.7, w + 0.05, 0.28), at=(0.34 * L + 0.35, 0, 0.2 * h), mat="trim")
    m.cyl(0.26, w + 0.3, axis='Y', at=(0, 0, 0), mat="metal", segs=10)
    xe = L + e + 0.35
    travel = round(0.85 * L, 2)
    ext = b.joint("extend", "forward", at=(e, 0, 0), min=0, max=travel, rate=0.4)
    n, xi = b.buf(), xe - e                              # inner section, long enough at full travel
    n.box((travel + 0.55, 0.8 * w, 0.8 * h), at=(xi - (travel + 0.55) / 2, 0, 0), mat="trim")
    # head
    n.box((0.75, 0.92 * w, 0.92 * h), at=(xi + 0.3, 0, 0))
    xt, zt = boom_telescopic_tip(L, e, h)
    for sy in (-1, 1):
        n.extrude([(xi - 0.05, -0.2 * h), (xi + 0.65, -0.2 * h), (xi + 0.5, zt - 0.2), (xi + 0.1, zt - 0.2)], 0.1,
                  plane='XZ', at=(0, sy * 0.3, 0))
    n.cyl(0.09, 0.8, axis='Y', at=(xt - e, 0, zt), mat="metal", segs=8)
    b.commit("inner", n, parent=ext)
    b.joint("tilt", "pitch", at=(xt - e, 0, zt), rot=(0, -tilt, 0), parent=ext, min=-75, max=30, rate=6,
            follow="boom", ratio=-1)
    # lift-ram trunnion: pins on doubler plates on the flanks
    xr, zr = ram_x * L, -h / 2 + 0.2
    m.cyl(0.11, 2 * ram_y + 0.24, axis='Y', at=(xr, 0, zr), mat="metal", segs=8)
    m.extrude([(xr - 0.7, -h / 2), (xr + 0.7, -h / 2), (xr + 0.35, zr + 0.3), (xr - 0.35, zr + 0.3)], w + 0.14,
              plane='XZ')
    for sy in (-1, 1):
        m.extrude([(xr - 0.3, -h / 2), (xr + 0.3, -h / 2), (xr + 0.16, zr + 0.18), (xr - 0.16, zr + 0.18)], 0.08,
                  plane='XZ', at=(0, sy * (ram_y - 0.22), 0))
        m.box((0.3, ram_y - 0.22 - w / 2, 0.08), at=(xr, sy * (w / 2 + ram_y - 0.22) / 2, -h / 2 + 0.04))
    # extension cylinder + hose tray on top
    m.tube((0.6, 0, h / 2 + 0.1), (L - 0.4, 0, h / 2 + 0.1), 0.07, mat="metal", segs=6)
    m.box((L * 0.5, 0.2, 0.08), at=(L * 0.6, 0.22, h / 2 + 0.04), mat="dark")
    b.commit("boom", m)
    b.socket("pivot", at=(0, 0, 0))
    b.socket("tip", at=(xt, 0, zt))
    b.socket("ram_l", at=(xr, ram_y, zr))
    b.socket("ram_r", at=(xr, -ram_y, zr))
    b.socket("top", at=(L / 2, 0, h / 2))


TOPLIFT_H = 1.6           # P.Spreader.TopLift: suspension pin -> underside (container roof)


@part("Spreader.TopLift", show=[{}, dict(length=20)])
def spreader_toplift(b, length=40):
    """Reach-stacker toplift spreader: suspension yoke on the boom-head pin, slewing rotator, sideshift
    main beam with telescoping arms out to the end beams and four twistlock housings; two damping rams.
    ORIGIN: the suspension pin centre (= P.Boom.Telescopic 'tip').  Long axis X (rotate 90 deg on the
      machine so the container lies across the boom).
    Extent: x +-(container length/2 + 0.02), y +-CONT_W/2, z -1.6 .. +0.15.
    Params: length 20 | 40 | 45 (feet).
    Sockets: pin (origin), bottom (0, 0, -1.6: the container's top centre goes here)."""
    Lc = _CONT_L[int(length)]
    W = STD["CONT_W"]
    D = TOPLIFT_H
    xe = Lc / 2
    Lm = min(5.8, Lc - 0.7)
    m = b.buf()
    for sy in (-1, 1):
        m.extrude([(-0.28, 0.15), (0.28, 0.15), (0.4, -0.5), (-0.4, -0.5)], 0.1, plane='XZ', at=(0, sy * 0.42, 0))
    m.box((0.9, 0.95, 0.12), at=(0, 0, -0.5), mat="accent")
    m.cyl(0.72, 0.28, axis='Z', at=(0, 0, -0.7), mat="metal", segs=14)
    m.box((Lm, 1.25, 0.55), at=(0, 0, -1.12), mat="accent")
    m.box((1.3, 0.8, 0.3), at=(-1.3, 0, -0.72), mat="body")                # valve / power pack box
    for sy in (-1, 1):
        m.box((Lc - 0.5, 0.34, 0.34), at=(0, sy * 0.36, -1.14), mat="metal")
        m.ram((0, sy * 0.48, -0.2), (sy * 1.6, sy * 0.48, -0.85), 0.07)
    for sx in (-1, 1):
        m.box((0.4, W - 0.5, 0.42), at=(sx * (xe - 0.2), 0, -1.2), mat="accent")
        for sy in (-1, 1):
            m.box((0.44, 0.34, 0.52), at=(sx * (xe - 0.2), sy * (W / 2 - 0.17), -D + 0.26), mat="dark")
    b.commit("spreader", m)
    b.socket("pin", at=(0, 0, 0))
    b.socket("bottom", at=(0, 0, -D))


# ----------------------------------------------------------------------------------------------
# empty container handler mast + side-lift attachment
# ----------------------------------------------------------------------------------------------
MAST_CARRIAGE_Z0 = 1.3     # P.Mast.LiftTruck: carriage socket height above the foot pin at lift=0


@part("Mast.LiftTruck", show=[{}, dict(lift=8.0)])
def mast_lifttruck(b, height=7.0, lift=0.0, width=2.6):
    """Duplex mast of a heavy forklift / empty container handler: two deep outer channel uprights with
    cross ties and tilt-ram lugs, an inner mast stage nested in FRONT of them that rises by half the
    lift, twin lift rams, a crosshead with two chain sheaves on top of the inner stage with the lift
    chains running down to the carriage, and a carriage plate that rises by `lift`.
    ORIGIN: the mast foot pivot pin (axis Y) at the bottom of the uprights; the mast stands up along
      +Z, the load side is +X.  (Tilt it by rotating the instance about Y.)
    Extent: x -0.5 .. +0.75 (0.8 deep over the two stages), y +-(width/2 + 0.15), z -0.3 .. height
      (inner stage and sheaves to height + lift/2 + 0.45).
    Params: height (outer mast, pin to top), lift (carriage travel above its lowest position, 0 ..
      2*(height - 1.5)), width (over the uprights).
    Rig: joints lift (up, metres of carriage travel; the attachment rides on it with a 'mount' record) and lift2 (inner
      stage, half as far).
    Sockets: foot (origin), carriage (centre of the carriage front face; z = 1.3 + lift), tilt_l /
      tilt_r (tilt-ram pins on the back of the uprights at 0.45 height), top (0, 0, height)."""
    H = float(height)
    lf = _clamp(float(lift), 0.0, 2 * (H - 1.5))
    hw = width / 2
    xo, xi = -0.1, 0.3                    # centre planes of the outer / inner stage
    zc = MAST_CARRIAGE_Z0 + lf
    yc = hw - 0.75                        # chain / sheave planes
    top = 2 * (H - 1.5)
    j2 = b.joint("lift2", "up", at=(0, 0, lf / 2), min=0, max=top / 2, rate=0.25, follow="lift", ratio=0.5)
    j1 = b.joint("lift", "up", at=(0, 0, lf), min=0, max=top, rate=0.5)
    m, n, c = b.buf(), b.buf(), b.buf()   # outer stage, inner stage, carriage: drawn at lift 0
    zs, z0 = 0.2 + H, MAST_CARRIAGE_Z0
    for sy in (-1, 1):
        m.box((0.55, 0.3, H + 0.3), at=(xo, sy * hw, -0.3), origin='b')
        n.box((0.3, 0.22, H - 0.2), at=(xi, sy * (hw - 0.3), 0.2), origin='b', mat="metal")
        # lift rams: barrels on the outer stage, rods hanging from the crosshead
        m.tube((xo + 0.1, sy * (hw - 0.52), 0.1), (xo + 0.1, sy * (hw - 0.52), H - 1.1), 0.12, mat="metal")
        n.tube((xo + 0.1, sy * (hw - 0.52), 0.2), (xo + 0.1, sy * (hw - 0.52), H - 0.1), 0.066, mat="metal")
        n.box((0.42, 0.2, 0.14), at=(xo + 0.21, sy * (hw - 0.52), H - 0.1), mat="metal")
        m.box((0.3, 0.14, 0.4), at=(xo - 0.4, sy * hw, 0.45 * H), mat="body")
        n.cyl(0.22, 0.12, axis='Y', at=(xi - 0.05, sy * yc, zs), mat="metal", segs=10)          # crosshead sheave
        n.box((0.5, 0.3, 0.3), at=(xi - 0.05, sy * yc, zs - 0.33), origin='b', taper=(0.5, 1.0))
    for z in (0.15, 0.5 * H, H - 0.15):
        m.box((0.16, width, 0.3), at=(xo - 0.3, 0, z), mat="trim")
    for z in (0.5, H - 0.3):
        n.box((0.14, width - 0.6, 0.3), at=(xi - 0.05, 0, z), mat="metal")
    n.box((0.3, width - 0.4, 0.2), at=(xi, 0, H - 0.1), mat="metal")                     # crosshead
    m.cyl(0.13, width + 0.3, axis='Y', at=(0, 0, 0), mat="metal", segs=8)
    c.box((0.14, width - 0.3, 1.6), at=(xi + 0.38, 0, z0), mat="dark")
    for sy in (-1, 1):
        c.box((0.34, 0.14, 1.7), at=(xi + 0.24, sy * (hw - 0.52), z0), mat="dark")
    # chains: anchor on the outer stage -> over the sheave -> carriage
    ends = (("rear", xi - 0.27, 0.5 * H, None), ("front", xi + 0.17, z0 + 0.3, j1))
    chain = b.buf()
    for sy in (-1, 1):
        chain.box((1, 0.08, 0.08), at=(0.5, sy * yc, 0), mat="dark")
    for k, x, z, on in ends:
        b.rig(b.empty("chain_end_" + k, at=(x, 0, z), parent=on), name="chain_end_" + k)
        chain = b.aimed("chain_" + k, chain, (x, 0, zs + lf / 2), (x, 0, z + (lf if on else 0)), "chain_end_" + k, parent=j2,
                        stretch=True)
    b.commit("inner", n, parent=j2)
    b.commit("carriage", c, parent=j1)
    b.commit("mast", m)
    b.socket("foot", at=(0, 0, 0))
    b.socket("carriage", at=(xi + 0.45, 0, zc))
    b.socket("tilt_l", at=(xo - 0.4, hw, 0.45 * H))
    b.socket("tilt_r", at=(xo - 0.4, -hw, 0.45 * H))
    b.socket("top", at=(0, 0, H))


@part("Spreader.SideLift", show=[{}, dict(length=20)])
def spreader_sidelift(b, length=40):
    """Side-lift spreader of an empty container handler: a telescopic horizontal beam on the mast
    carriage that reaches along the container's long side and locks into the two top corner castings of
    that side with hooks; bumper pads rest against the container side wall.
    ORIGIN: centre of the BACK face (bolts to P.Mast.LiftTruck 'carriage'); long axis Y (i.e. already
      across the truck), container side is +X.
    Extent: x 0 .. 0.75, y +-(container length/2 + 0.05), z -1.3 .. +0.55.
    Params: length 20 | 40 | 45 (feet).
    Sockets: back (origin), load (where the carried container's TOP centre is: x = 0.5 + CONT_W/2,
      z = +0.25; the container lies along Y)."""
    Lc = _CONT_L[int(length)]
    ye = Lc / 2
    Lm = min(5.6, Lc - 0.8)
    m = b.buf()
    m.box((0.5, Lm, 0.7), at=(0.25, 0, 0), mat="accent")
    m.box((0.34, Lc - 0.3, 0.4), at=(0.27, 0, 0.02), mat="metal")
    for sy in (-1, 1):
        y = sy * (ye - 0.12)
        m.box((0.5, 0.34, 0.75), at=(0.3, y, 0.05), mat="accent")
        m.box((0.55, 0.3, 0.12), at=(0.55, y, 0.36), mat="dark")                      # twistlock arm over the casting
        m.box((0.14, 0.24, 0.3), at=(0.62, y, 0.17), mat="dark")
        m.box((0.12, 0.5, 0.8), at=(0.44, sy * (Lm / 2 - 0.4), -0.9), mat="dark")    # side-wall pads
        m.box((0.2, 0.16, 0.7), at=(0.32, sy * (Lm / 2 - 0.4), -0.6), mat="accent")
    b.commit("spreader", m)
    b.socket("back", at=(0, 0, 0))
    b.socket("load", at=(0.5 + STD["CONT_W"] / 2, 0, 0.25))


# ----------------------------------------------------------------------------------------------
# yard gantry side frame (no cap beam: the girders sit straight on the leg tops)
# ----------------------------------------------------------------------------------------------
@part("Leg.Gantry", show=[{}, dict(height=20, pin_z=1.6, sill_z=2.0)])
def leg_gantry(b, height=21.0, spread=6.4, w=1.0, sill_z=2.35, pin_z=0.0):
    """U-shaped side frame of a yard gantry crane (RTG / RMG): sill beam along X, two vertical box legs
    with diaphragm bands and sill gussets, saddle plates on the leg tops.  Unlike P.Leg.Portal there is
    NO cap beam: the two main girders rest directly on the leg tops, so the trolley's hanging cab can
    travel out between the legs.
    ORIGIN: ground, centre of the frame; frame in the XZ plane, sill along X.
    Extent: x +-(spread/2 + 1.1 w), y +-0.63 w, z sill_z (or pin_z - 0.13) .. height.
    Params: height (ground to leg top = girder underside), spread (leg centre distance = bogie
      distance = girder spacing), w (leg section), sill_z (underside of the sill beam: use
      port.bogie_rtg_drop(d) for P.Bogie.RTG), pin_z (> 0: twin pin lugs under the sill ends with the pin
      at that height, for A.Bogie.CraneRail - 1.6 for the 4-wheel bogie; needs sill_z >= pin_z + 0.3).
    Sockets: bogie_a (-X) / bogie_b (+X): sill underside under the leg (pin_z=0: attach P.Bogie.RTG by
      origin) or the pin centre (pin_z>0: attach A.Bogie.CraneRail by 'pivot'); sill_mid (top of sill),
      top_a / top_b (leg top centres), mid_a / mid_b (leg centres at half height)."""
    H = float(height)
    sh = max(0.8, 1.1 * w)
    m = b.buf()
    m.box((spread + 2.2 * w, 1.1 * w, sh), at=(0, 0, sill_z), origin='b')
    for z in (sill_z - 0.02, sill_z + sh):
        m.box((spread + 2.2 * w + 0.1, 1.1 * w + 0.16, 0.07), at=(0, 0, z), origin='b')
    for sx in (-1, 1):
        m.box((0.12, 1.1 * w + 0.16, sh + 0.1), at=(sx * (spread / 2 + 1.1 * w - 0.06), 0, sill_z - 0.02), origin='b')
    nr = max(2, int(round(spread / 3.0)))
    for i in range(1, nr):
        m.box((0.08, 1.1 * w + 0.14, sh), at=(-spread / 2 + spread * i / nr, 0, sill_z), origin='b')
    z0 = sill_z + sh
    for sx in (-1, 1):
        x = sx * spread / 2
        m.box((w, 0.9 * w, H - z0 + 0.3), at=(x, 0, z0 - 0.3), origin='b')
        m.box((1.5 * w, 1.25 * w, 0.12), at=(x, 0, H - 0.12), origin='b')
        m.extrude([(x - sx * w / 2, z0 + 1.6 * w), (x - sx * (w / 2 + 1.2 * w), z0), (x - sx * w / 2, z0)], 0.12,
                  plane='XZ')
        m.extrude([(x - sx * w / 2, H - 1.4 * w), (x - sx * (w / 2 + 0.5 * w), H - 0.12), (x - sx * w / 2, H - 0.12)],
                  0.12, plane='XZ')
        nb = max(1, int(round((H - z0) / 6.0)))
        for i in range(1, nb + 1):
            m.box((w + 0.12, 0.9 * w + 0.12, 0.1), at=(x, 0, z0 + (H - z0) * i / (nb + 0.5)))
        zb = z0 + (H - z0) / (nb + 0.5)
        m.box((w + 0.06, 0.9 * w + 0.06, 1.6), at=(x, 0, zb + 0.9), mat="trim")
        if pin_z > 0 and sill_z - pin_z > 0.15:
            for sy in (-1, 1):
                m.extrude([(x - 0.42, sill_z), (x + 0.42, sill_z), (x + 0.2, pin_z - 0.13), (x - 0.2, pin_z - 0.13)],
                          0.1, plane='XZ', at=(0, sy * 0.2, 0))
            m.cyl(0.12, 0.62, axis='Y', at=(x, 0, pin_z), mat="metal", segs=8)
    b.commit("frame", m)
    zs = pin_z if pin_z > 0 else sill_z
    b.socket("bogie_a", at=(-spread / 2, 0, zs))
    b.socket("bogie_b", at=(spread / 2, 0, zs))
    b.socket("sill_mid", at=(0, 0, sill_z + sh + 0.07))
    b.socket("top_a", at=(-spread / 2, 0, H))
    b.socket("top_b", at=(spread / 2, 0, H))
    b.socket("mid_a", at=(-spread / 2, 0, (z0 + H) / 2))
    b.socket("mid_b", at=(spread / 2, 0, (z0 + H) / 2))
