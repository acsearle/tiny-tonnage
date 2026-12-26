"""mvk.vehicles.port -- container-terminal equipment assembled from kit parts.

A.Stack.Container     yard block of stacked containers
A.Boom.STS            twin box-girder luffing boom of a ship-to-shore crane
V.Crane.STS           ship-to-shore quay gantry crane (super-post-panamax)
V.Crane.RTG           rubber-tyred yard gantry crane
V.Crane.RMG           rail-mounted yard gantry crane
V.StraddleCarrier     1-over-3 straddle carrier
V.ReachStacker        reach stacker (telescopic boom + toplift spreader)
V.Forklift.Heavy      empty container handler (mast + side-lift spreader)
V.Tractor.Terminal    yard / terminal tractor with lifting fifth wheel; .Trailer: with a container trailer
"""
import random
from math import sin, cos, radians, sqrt, hypot
from mathutils import Vector
from mvk.core import assembly, vehicle, STD, sock, sockets, coll_bounds
from mvk.parts.structures import (girder_box, leg_portal, mast_aframe, house_machinery, ladder, counterweight,
                                  spreader_container, winch_drum)
from mvk.parts.giants import livery_house, livery_bands, livery_hazard
from mvk.parts.cabs import cab_operator
from mvk.parts.containers import container_iso, container_iso_lite
from mvk.parts.wheels import wheel_em, hub_em, axle_em, axle_truck, mudguard_truck
from mvk.parts.chassis import chassis_truck, fifth_wheel, tank_fuel, exhaust_stack
from mvk.assemblies.booms import trolley_spreader
from mvk.assemblies.running_gear import bogie_cranerail
from mvk.assemblies.road import trailer_skeletal
from mvk.parts.port import (PORT_TIRE_D, PORT_TIRE_W, STRADDLE_TIRE_W, STRADDLE_STRUT, YARD_ROW_PITCH,
                            yard_lane_offset, yard_layout, bogie_rtg, bogie_rtg_drop, reel_cable, leg_gantry,
                            frame_straddle_side, frame_lifttruck, boom_telescopic, boom_telescopic_tip,
                            spreader_toplift, mast_lifttruck, spreader_sidelift, MAST_CARRIAGE_Z0)


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _ram(b, name, p0, p1, r, reach, on, y=0.0):
    """Pair of hydraulic rams at y = +-y (one if 0) from p0 on the frame to p1 on the joint `on`; reach = (shortest,
    longest) pin distance."""
    lo, hi = reach
    barrel = min(0.96 * lo, 0.5 * hi + 0.05 * lo)
    rod = min(hi - barrel + 0.06 * lo, 0.98 * lo)
    mb, mr = b.buf(), b.buf()
    for s in (-1, 1) if y else (0,):
        mb.tube((0, s * y, 0), (barrel, s * y, 0), r)
        mr.tube((0, s * y, 0), (rod, s * y, 0), 0.55 * r)
    p0, p1 = Vector((p0.x, 0, p0.z)), Vector((p1.x, 0, p1.z))
    b.aimed(name + "_barrel", mb, p0, p1, name + "_rod")
    b.aimed(name + "_rod", mr, p1, p0, name + "_barrel", parent=on)


def _cont(length, high_cube=False):
    """Carried container collection, or None for length 0 / None / False."""
    return container_iso(length=int(length), high_cube=high_cube) if length else None


# ----------------------------------------------------------------------------------------------
# container yard block
# ----------------------------------------------------------------------------------------------
@assembly("Stack.Container", show=[{}, dict(rows=3, tiers=3, bays=2, length=20, lite=False)])
def stack_container(b, rows=6, tiers=4, bays=1, length=40, lite=True, ragged=True, seed=1,
                    row_pitch=YARD_ROW_PITCH, bay_gap=0.6, high_cube=0.3):
    """Yard block of stacked ISO containers (instances of P.Container.ISO.Lite, or the detailed
    P.Container.ISO with lite=False): `rows` side by side across Y, up to `tiers` high, `bays` end to end
    along X.  With ragged=True the column heights vary (seeded), as in a working yard.
    ORIGIN: on the ground at the centre of the block; containers lie along X, doors at -X.
    Extent: x +-(bays * L + (bays-1) * bay_gap)/2, y +-((rows-1) * row_pitch + CONT_W)/2, z 0 .. tiers * 2.9.
    Params: rows, tiers, bays, length 20 | 40 | 45, lite (36-tri boxes; False = 500-800 tris EACH, keep
      the block small), ragged, seed, row_pitch (2.84 = RTG block; 2.5 = tight ship / RMG stack),
      bay_gap, high_cube (fraction of 9'6" boxes, 0..1).
    Sockets: top (centre, at the height of the tallest column), row_first / row_last (ground, centre
      of the outer rows), lane (ground, centre of the truck lane on the +Y side: port.yard_lane_offset(rows,
      row_pitch) from the block centre, i.e. a 0.7 m gap then a 3.5 m lane - with the block placed on
      the 'stack' socket of V.Crane.RTG / RMG this coincides with the crane's own 'lane' socket)."""
    rng = random.Random(int(seed))
    fn = container_iso_lite if lite else container_iso
    L = sock(fn(length=int(length)), "front").x * 2
    zmax = 0.0
    for k in range(int(bays)):
        x = (k - (bays - 1) / 2) * (L + bay_gap)
        for r in range(int(rows)):
            y = (r - (rows - 1) / 2) * row_pitch
            n = int(tiers)
            if ragged:
                n = max(0, n - rng.choice((0, 0, 1, 1, 2, 3)))
            z = 0.0
            for t in range(n):
                c = fn(length=int(length), high_cube=rng.random() < high_cube)
                b.add(c, at=(x, y, z), name=f"c_{k}_{r}_{t}")
                z += sock(c, "top").z
            zmax = max(zmax, z)
    yl = (rows - 1) / 2 * row_pitch
    b.socket("top", at=(0, 0, zmax))
    b.socket("row_first", at=(0, -yl, 0))
    b.socket("row_last", at=(0, yl, 0))
    b.socket("lane", at=(0, yard_lane_offset(int(rows), row_pitch), 0))


# ----------------------------------------------------------------------------------------------
# ship-to-shore crane
# ----------------------------------------------------------------------------------------------
_STS_GW, _STS_GH, _STS_GY = 2.0, 2.8, 3.4        # girder width, depth, centre-line offset (trolley rails at +-3.0)


@assembly("Boom.STS", show=[{}])
def boom_sts(b, length=60.0, girder_y=_STS_GY, w=_STS_GW, h=_STS_GH):
    """Luffing boom of a ship-to-shore container crane: two P.Girder.Box side by side (trolley rails on
    their top flanges, walkways outboard), hinge lug plates at the landside end, tip tie beam with
    trolley buffers, and forestay / boom-hoist lugs on the outer top edges.
    ORIGIN: the hinge pin centre, at TROLLEY RAIL LEVEL; the boom extends +X (waterside).  Luff by
      rotating about Y.
    Extent: x -0.35 .. length, y +-(girder_y + w/2 + 1.1), z -(h + 0.5) .. +1.1 (handrails).
    Params: length (hinge to tip), girder_y (girder centre lines), w, h (girder section).
    Sockets: hinge (origin), tip (length, 0, 0), stay_inner_l/r (0.42 length), stay_outer_l/r (0.9
      length), hoist_l/r (0.72 length) - all on the outer top edge of the girders."""
    L = float(length)
    zc = -(h / 2 + 0.07)
    for sy, side in ((1, 'left'), (-1, 'right')):
        b.add(girder_box(length=round(L - 0.3, 2), w=w, h=h, walk_side=side), at=(0.3, sy * girder_y, zc),
              name=f"girder_{side}")
    m = b.buf()
    lug = [(1.5, -0.15), (1.5, -1.3), (0.3, -1.3), (-0.32, -0.3), (-0.32, 0.2), (0.15, 0.32)]
    for sy in (-1, 1):
        for dy in (-1, 1):
            m.extrude(lug, 0.14, plane='XZ', at=(0, sy * girder_y + dy * (w / 2 + 0.19), 0))
        m.cyl(0.2, w + 0.9, axis='Y', at=(0, sy * girder_y, 0), mat="metal", segs=10)
        m.box((0.4, 0.5, 0.6), at=(L - 0.5, sy * 3.0, 0.3), mat="accent")          # trolley end stops
    m.box((0.9, 2 * girder_y, 1.1), at=(L - 0.7, 0, zc - 0.3))                    # tip tie
    ys = girder_y + w / 2 - 0.2
    for name, f in (("stay_inner", 0.42), ("stay_outer", 0.9), ("hoist", 0.72)):
        x = f * L
        for sy, sn in ((1, "l"), (-1, "r")):
            m.extrude([(x - 0.6, 0.0), (x + 0.6, 0.0), (x + 0.18, 0.8), (x - 0.18, 0.8)], 0.16, plane='XZ',
                      at=(0, sy * ys, 0))
            b.socket(f"{name}_{sn}", at=(x, sy * ys, 0.6))
    for sy in (-1, 1):                            # trim line, red and white tip
        m.box((L - 9.0, 0.05, 0.7), at=((L - 9.0) / 2 + 0.6, sy * (girder_y + w / 2 + 0.11), zc - 0.35), mat="trim")
        m.box((0.3, 0.3, 0.4), at=(L - 0.5, sy * girder_y, 0.35), mat="beacon")
        livery_bands(m, (L - 8.2, sy * girder_y, zc), (L - 0.3, sy * girder_y, zc), w + 0.26, h + 0.2)
    b.commit("fittings", m)
    b.socket("hinge", at=(0, 0, 0))
    b.socket("tip", at=(L, 0, 0))


@vehicle("Crane.STS", show=[{}, dict(boom_angle=80.0, container=0), dict(boom_angle=45.0, container=0)])
def crane_sts(b, boom_angle=0.0, trolley=35.0, hoist=25.0, container=40, gauge=30.5, outreach=60.0,
              backreach=20.0, rail_z=48.0, leg_spread=18.0):
    """Ship-to-shore quay gantry crane, ZPMC super-post-panamax class.  Two P.Leg.Portal frames (sill
    beam along the quay) on four 8-wheel A.Bogie.CraneRail, portal beams at 16 m clear, twin box main
    girders hung under the leg cap beams, luffing A.Boom.STS on a hinge just outboard of the waterside
    leg, P.Mast.AFrame apex with fore- and backstays, machinery house on the girders between the legs,
    A.Trolley.Spreader with a P.Cab.Operator hung under it, cable reel on the landside sill.
    ORIENTATION: the crane rails run along Y (the quay); **+X = WATERSIDE**: the boom points to +X over
      the ship, the backreach to -X over the yard.  The carried container lies along Y.
    ORIGIN: on the ground (= crane rail top) at the centre between the two rails.
    Size (defaults): 116 m long, x -37.8 .. +78.3 (boom down), y +-13.6 (27.2 m along the quay over the
      bogie buffers), apex 77.9 m, trolley rail level 48 m, clear under portal beams 16 m; main and
      boom girders 2.0 x 2.8 m, machinery house 16 x 9 x 6 m; boom stowed (boom_angle=80): x to +31.6,
      tip at 107 m.  About 24k tris.
    Params: boom_angle (deg, 0 = down / working, 80 = stowed up; the two-link forestays fold up and
      landward above the apex), trolley (trolley / spreader position in metres from the WATERSIDE RAIL,
      + = out over the water, range -(gauge + backreach - 4) .. outreach - 3, i.e. -46.5 .. +57: the
      trolley stops where its trailing cab reaches the landside end tie and where its buffers meet the
      boom-tip stops; forced landside of the hinge (<= -6) while the boom is up), hoist (height of the spreader
      underside = top of the carried container above the quay, up to rail_z - 3), container 0 | 20 | 40
      | 45 (container on the spreader; also sets the spreader length), gauge (crane rail gauge),
      outreach (from waterside rail), backreach (behind landside rail), rail_z (trolley rail height),
      leg_spread (leg centre distance along the quay).
    Rig: joints trolley (forward), spreader (up, from the rail down to the spreader underside), boom (pitch; keep
      the trolley landside of the hinge, <= gauge/2 - 6, while it is up); solver cartesian.
    Sockets: rail_water / rail_land (rail top under the leg frame centres), trolley (trolley centre at
      rail level), spreader (centre of the spreader underside), boom_tip, apex, hinge, cab (cab floor)."""
    RZ = float(rail_z)
    xw, xl = gauge / 2, -gauge / 2
    LW = 1.6
    GW, GH, GY = _STS_GW, _STS_GH, _STS_GY
    cap_under = RZ + 3.3                         # trolley (2.2 m with handrail) passes under the cap beams
    H = cap_under + LW                           # P.Leg.Portal cap beam is w deep
    zg = RZ - GH / 2 - 0.07                      # girder centre line
    zgb = RZ - GH - 0.14                         # girder underside
    PZ = 17.0                                    # portal beam centre line
    m = b.buf()

    # -- legs, bogies, portal -------------------------------------------------------------------
    leg = leg_portal(height=round(H, 2), spread=leg_spread, w=LW, bogie_wheels=8)
    legs = {}
    for name, x in (("water", xw), ("land", xl)):
        li = b.add(leg, at=(x, 0, 0), rot=(0, 0, 90), name=f"leg_{name}")
        legs[name] = li
        for sk in ("bogie_a", "bogie_b"):
            b.attach(bogie_cranerail(wheels=8, mirror=(name == "land")), to=li, socket=sk, child_socket="pivot",
                     name=f"bogie_{name}_{sk[-1]}")
    lx = 0.45 * LW                               # half thickness of a leg across the rail
    pb = round(gauge - 2 * lx, 2)
    zk = RZ - 6.0                                # upper side-frame node
    for sy, side in ((1, 'left'), (-1, 'right')):
        y = sy * leg_spread / 2
        b.add(girder_box(length=pb, w=1.4, h=2.0, walk_side=side), at=(xl + lx, y, PZ), name=f"portal_{side}")
        m.tube((xl + lx, y, PZ + 1.0), (xw - lx, y, zk), 0.5, mat="body", segs=8)             # side diagonal
        m.tube((xl + lx, y, zk), (xw - lx, y, zk), 0.4, mat="body", segs=8)                   # upper strut
        m.box((1.2, 1.5, 1.4), at=(xw - lx - 0.3, y, zk))
        m.box((0.8, 1.3, 1.1), at=(xl + lx + 0.2, y, zk))
        m.box((pb, 0.05, 0.7), at=(0, y + sy * 0.81, PZ - 0.3), mat="trim")                   # paintwork
        for x in (xw, xl):
            m.box((0.9 * LW + 0.1, LW + 0.1, 2.4), at=(x, y, 10.5), mat="trim")
            livery_hazard(m, (x, sy * (leg_spread / 2 + 1.1 * LW + 0.04), sock(leg, "sill_mid").z - 0.55 * LW), LW, 1.2, yaw=sy * 90)
    ub = girder_box(length=pb, w=1.2, h=1.6, walkway=False)               # upper frame beams between the leg tops
    for sy in (-1, 1):
        b.add(ub, at=(xl + lx, sy * leg_spread / 2, cap_under - 1.0), name=f"upper_{'l' if sy > 0 else 'r'}")
    tie = girder_box(length=round(leg_spread - LW, 2), w=1.2, h=1.6, walkway=False)
    for name, x in (("water", xw), ("land", xl)):
        b.add(tie, at=(x, -leg_spread / 2 + LW / 2, PZ), rot=(0, 0, 90), name=f"tie_{name}")
    b.attach(reel_cable(), to=legs["land"], socket="sill_mid", at=(3.0, 0, 0), name="cable_reel")
    sill_top = sock(leg, "sill_mid").z
    lad_y = leg_spread / 2
    b.add(ladder(height=round(PZ + 1.07 - sill_top, 1)), at=(xl - lx, lad_y, sill_top), rot=(0, 0, 180),
          name="ladder_low")
    b.add(ladder(height=round(RZ - PZ - 1.07, 1)), at=(xl - lx, lad_y - 0.0, PZ + 1.07), rot=(0, 0, 180),
          name="ladder_high")
    m.box((1.2, 1.4, 0.08), at=(xl - lx - 0.6, lad_y, PZ + 1.03))
    m.handrail([(xl - lx - 1.2, lad_y - 0.7, PZ + 1.07), (xl - lx - 1.2, lad_y + 0.7, PZ + 1.07)])

    # -- main girders (fixed), hung under the cap beams ---------------------------------------
    x0 = xl - backreach - 2.5
    xh = xw + 3.0                                # boom hinge
    Lm = round(xh - 0.3 - x0, 2)
    for sy, side in ((1, 'left'), (-1, 'right')):
        b.add(girder_box(length=Lm, w=GW, h=GH, walk_side=side), at=(x0, sy * GY, zg), name=f"girder_{side}")
        for x in (xw, xl):                       # hangers from the cap beam + saddle under the girder
            m.box((1.5, 0.3, cap_under - zgb + 0.4), at=(x, sy * (GY + GW / 2 + 0.25), zgb - 0.35), origin='b')
            m.box((1.5, GW + 0.7, 0.35), at=(x, sy * (GY + 0.2), zgb - 0.35), origin='b')
        for dy in (-1, 1):                       # fixed half of the boom hinge
            m.extrude([(xh - 1.7, RZ - 0.1), (xh - 1.7, RZ - 1.3), (xh - 0.3, RZ - 1.3), (xh + 0.34, RZ - 0.25),
                       (xh + 0.3, RZ + 0.25), (xh - 0.2, RZ + 0.32)], 0.14, plane='XZ',
                      at=(0, sy * GY + dy * (GW / 2 + 0.36), 0))
        m.box((Lm, 0.05, 0.7), at=(x0 + Lm / 2, sy * (GY + GW / 2 + 0.11), zg - 0.35), mat="trim")
        m.box((0.4, 0.5, 0.6), at=(x0 + 0.5, sy * 3.0, RZ + 0.3), mat="accent")              # trolley end stop
    m.box((0.9, 2 * GY, 1.1), at=(x0 + 0.7, 0, zg - 0.3))                                     # landside end tie

    # -- machinery house on a deck above the trolley path -------------------------------------
    hl, hwd = 16.0, 9.0
    hx = xl + LW / 2 + 0.3 + (hl + 1.2) / 2        # deck starts just clear of the landside cap beam
    house = house_machinery(length=hl, width=hwd, height=6)
    dl, dy0, dy1 = hl + 1.2, -hwd / 2 - 0.6, hwd / 2 + 1.5
    dyc, dwd = (dy0 + dy1) / 2, dy1 - dy0
    m.box((dl, dwd, 0.3), at=(hx, dyc, cap_under - 0.3), origin='b', mat="metal")
    for dx in (-dl / 2 + 1.0, 0.0, dl / 2 - 1.0):
        m.box((0.45, dwd, 0.55), at=(hx + dx, dyc, cap_under - 0.85), origin='b')
        for sy in (-1, 1):
            m.box((0.4, 0.4, cap_under - 0.85 - RZ), at=(hx + dx, sy * (GY + GW / 2 - 0.3), RZ), origin='b')
    m.handrail([(hx - dl / 2, dy0, cap_under), (hx - dl / 2, dy1, cap_under), (hx + dl / 2, dy1, cap_under),
                (hx + dl / 2, dy0, cap_under), (hx - dl / 2, dy0, cap_under)], post_every=3.4)
    b.add(house, at=(hx, 0, cap_under), name="house")
    livery_house(m, (hx, 0, cap_under), hl, hwd, 6.0)

    # -- A-frame, stays ------------------------------------------------------------------------
    mast = mast_aframe(height=24, base=gauge, width=leg_spread, apex_x=round(xw - 2.5, 2), w=1.0)
    b.add(mast, at=(0, 0, H), name="aframe")
    apex = Vector((0, 0, H)) + sock(mast, "apex")
    boom_angle = _clamp(float(boom_angle), 0.0, 85.0)
    a = radians(boom_angle)
    boom = boom_sts(length=outreach)
    piv = b.joint("boom", "pitch", at=(xh, 0, RZ), rot=(0, -boom_angle, 0), min=0, max=85, rate=0.5)
    b.add(boom, parent=piv, name="boom")

    def bw(p, ang=a):                            # boom space -> crane space
        return Vector((xh + p.x * cos(ang) - p.z * sin(ang), p.y, RZ + p.x * sin(ang) + p.z * cos(ang)))

    m.box((0.35, 0.35, 0.5), at=apex + Vector((0, 0, 1.0)), mat="beacon")
    ya = 1.9                                     # stay anchor offset on the apex head
    rope = b.buf()
    rope.beam((0, 0, 0), (1, 0, 0), 0.1, 0.1, mat="dark")
    for sy, sn in ((1, "l"), (-1, "r")):
        A = apex + Vector((0, sy * ya, 0))
        b.rig(b.empty("apex_" + sn, at=A), name="apex_" + sn)
        for name, r in (("stay_inner", 0.16), ("stay_outer", 0.18)):
            # two links (40 / 60): straight while the boom is down; as it rises they fold up and landward, the
            # knuckle rising above the apex clear of the boom
            p = sock(boom, f"{name}_{sn}")
            P0, P = bw(p, 0.0), bw(p)
            L0, d = hypot(P0.x - A.x, P0.z - A.z), hypot(P.x - A.x, P.z - A.z)
            la, lc = 0.4 * L0, 0.6 * L0
            reach = min(d, L0 - 1e-4)                   # as the rig solves it: never quite straight
            along = (reach * reach + la * la - lc * lc) / (2 * reach)
            up_ = sqrt(max(0.0, la * la - along * along))
            K = A + (P - A) * (along / d) + Vector((A.z - P.z, 0, P.x - A.x)) * (up_ / d)
            K.y = A.y + 0.4 * (P.y - A.y)
            lug, knee = f"{name}_lug_{sn}", f"{name}_knee_{sn}"
            b.rig(b.empty(lug, at=p, parent=piv), name=lug)
            kn = b.rig(b.empty(knee, at=K), name=knee, circles=[["apex_" + sn, la], [lug, lc]], side=1)
            for i, (q0, q1, to, on) in enumerate(((A, K, knee, None), (K, P, lug, kn))):
                link = b.buf()
                link.tube((0, 0, 0), ((q1 - q0).length, 0, 0), r, mat="body", segs=6)
                b.aimed(f"{name}_{sn}{i}", link, q0, q1, to, parent=on)
            if d < L0 - 0.001:
                b.cyl(f"{name}_pin_{sn}", 0.3, 0.5, axis='Y', mat="metal", segs=8, parent=kn)
        end = sock(boom, f"hoist_{sn}")                                                     # boom hoist ropes
        b.rig(b.empty("hoist_end_" + sn, at=end, parent=piv), name="hoist_end_" + sn)
        rope = b.aimed("boom_hoist_" + sn, rope, apex + Vector((0.3, sy * 0.6, 0.2)), bw(end), "hoist_end_" + sn,
                       stretch=True)
        B = Vector((x0 + 1.0, sy * (GY + GW / 2 - 0.2), RZ + 0.6))                           # backstay
        m.tube(A, B, 0.2, mat="body", segs=6)
        m.extrude([(B.x - 0.7, RZ), (B.x + 0.7, RZ), (B.x + 0.2, RZ + 0.8), (B.x - 0.2, RZ + 0.8)], 0.16,
                  plane='XZ', at=(0, B.y, 0))
    b.commit("structure", m)
    # floods: portal beams onto the quay lanes, girder and boom undersides onto the backreach and the ship
    for sy, sn in ((1, "l"), (-1, "r")):
        b.box("lamp_portal_" + sn, (0.7, 0.35, 0.12), at=(0, sy * (leg_spread / 2 - 0.9), PZ - 1.1), mat="lens")
        b.box("lamp_back_" + sn, (0.35, 0.7, 0.12), at=(xl - 5.0, sy * (GY + 1.3), zgb + 0.05), mat="lens")
        b.box("lamp_boom_" + sn, (0.35, 0.7, 0.12), at=(0.45 * outreach, sy * (GY + 1.3), -GH - 0.1), mat="lens", parent=piv)
        b.light("portal_" + sn, "mast", at=(0, sy * (leg_spread / 2 - 0.9), PZ - 1.2), pitch=-80, yaw=-sy * 90,
                cd=16000, range=34, angle=65)
        b.light("back_" + sn, "mast", at=(xl - 5.0, sy * (GY + 1.3), zgb), pitch=-75, yaw=180, cd=110000, range=80, angle=35)
        b.light("boom_" + sn, "mast", at=(0.45 * outreach, sy * (GY + 1.3), -GH - 0.2), pitch=-85, cd=110000, range=80,
                angle=35, parent=piv)

    # -- trolley, cab, spreader, container ---------------------------------------------------
    tx = _clamp(float(trolley), -(gauge + backreach) + 4.0, outreach - 3.0)
    if boom_angle > 1.0:
        tx = min(tx, -6.0)
    hc = _cont(container, high_cube=True)
    ch = sock(hc, "top").z if hc else 0.0
    hz = _clamp(float(hoist), ch, RZ - 3.0)
    ts = trolley_spreader(drop=round(RZ - hz, 2), length=int(container) if container else 40, machinery=False,
                          cab_drop=round(GH + 0.8, 2))
    ti = b.add(ts, at=(xw + tx, 0, RZ), name="trolley")
    b.rig(ti, name="trolley", joint="forward", min=xw - (gauge + backreach) + 4.0,
          max=xw + (-6.0 if boom_angle > 1.0 else outreach - 3.0), rate=4.0)
    b.rig(b.attach(cab_operator(style='crane'), to=ti, socket="cab", name="cab"), mount="trolley")
    if hc:
        b.rig(b.attach(hc, to=ti, socket="spreader_bottom", child_socket="top", name="container"), name="container",
              mount="spreader")
    b.solver("cartesian", trolley="trolley", hoist="spreader", load=ch, travel="left", travel_rate=0.75)
    b.socket("rail_water", at=(xw, 0, 0))
    b.socket("rail_land", at=(xl, 0, 0))
    b.socket("trolley", at=(xw + tx, 0, RZ))
    b.socket("spreader", at=(xw + tx, 0, hz), rot=(0, 0, 90))
    b.socket("boom_tip", at=bw(sock(boom, "tip")))
    b.socket("apex", at=apex)
    b.socket("hinge", at=(xh, 0, RZ))
    b.socket("cab", at=Vector((xw + tx, 0, RZ)) + sock(ts, "cab"))


# ----------------------------------------------------------------------------------------------
# yard gantries
# ----------------------------------------------------------------------------------------------
def _yard_gantry(b, rail, span, tiers, wheels, trolley, hoist, container, spread, steer=0.0):
    LW, GW, GH = 1.0, 1.2, 1.8
    d = PORT_TIRE_D
    lift_max = (tiers + 1) * STD["CONT_H_HC"] + 0.8            # 1-over-N: spreader underside at full lift
    Hc = round(lift_max + sock(spreader_container(), "head").z + 0.3, 2)     # leg top = girder underside
    RZ = Hc + GH + 0.14                                        # trolley rail level
    if rail:
        bg = bogie_cranerail(wheels=4)
        pz = sock(bg, "pivot").z
        leg = leg_gantry(height=Hc, spread=spread, w=LW, sill_z=round(pz + 0.4, 2), pin_z=round(pz, 2))
    else:
        leg = leg_gantry(height=Hc, spread=spread, w=LW, sill_z=bogie_rtg_drop(d))
        bg = bogie_rtg(wheels=wheels // 4, steer=90.0 if abs(float(steer)) > 45 else 0.0)
    m = b.buf()
    insts = {}
    for sy, sn in ((1, "l"), (-1, "r")):
        li = b.add(leg, at=(0, sy * span / 2, 0), name=f"leg_{sn}")
        insts[sn] = li
        for sk in ("bogie_a", "bogie_b"):
            b.attach(bg, to=li, socket=sk, child_socket="pivot" if rail else None, name=f"bogie_{sn}_{sk[-1]}")
    Lg = round(span + 4.0, 2)                    # girders overhang the wheel lines by 2 m
    for sx, side in ((1, 'right'), (-1, 'left')):
        b.add(girder_box(length=Lg, w=GW, h=GH, walk_side=side), at=(sx * spread / 2, -Lg / 2, Hc + GH / 2 + 0.07),
              rot=(0, 0, 90), name=f"girder_{side}")
        m.box((0.05, Lg, 0.5), at=(sx * (spread / 2 + GW / 2 + 0.11), 0, Hc + GH / 2 - 0.25), mat="trim")
        m.box((0.4, 0.5, 0.6), at=(sx * 3.0, Lg / 2 - 0.5, RZ + 0.3), mat="accent")
        m.box((0.4, 0.5, 0.6), at=(sx * 3.0, -Lg / 2 + 0.5, RZ + 0.3), mat="accent")
    for sy in (-1, 1):
        m.box((spread, 0.4, 1.0), at=(0, sy * (Lg / 2 - 0.25), Hc + GH / 2))       # end ties
    # equipment on the sill beams
    sill_top = sock(leg, "sill_mid").z
    eh = house_machinery(length=3, width=2, height=2.6, platform=False)
    b.attach(eh, to=insts["l"], socket="sill_mid", at=(0.8, 0, 0.1), name="e_house")
    livery_house(m, (0.8, span / 2, sill_top + 0.1), 3.0, 2.0, 2.6)
    for sx in (-1, 1):
        for sy in (-1, 1):
            livery_hazard(m, (sx * (spread / 2 + 1.1 * LW + 0.03), sy * span / 2, sill_top - 0.62), 1.1 * LW, 0.9,
                          yaw=0 if sx > 0 else 180)
    m.box((3.3, 2.3, 0.1), at=(0.8, span / 2, sill_top), origin='b', mat="metal")
    if rail:
        b.attach(reel_cable(d=3.2), to=insts["r"], socket="sill_mid", name="cable_reel")
    else:
        gh = house_machinery(length=4.5, width=2.8, height=1.6, platform=False)
        b.attach(gh, to=insts["r"], socket="sill_mid", at=(0, 0, 0.1), name="genset")
        m.box((4.8, 3.0, 0.1), at=(0, -span / 2, sill_top), origin='b', mat="metal")
        m.cyl(0.45, 1.6, axis='X', at=(1.2, -span / 2 - 0.2, sill_top - 0.9), mat="dark", segs=10)   # fuel tank
    xf = spread / 2 + 0.5 * LW
    b.add(ladder(height=round(Hc + GH + 0.14 - sill_top, 1)), at=(xf, span / 2, sill_top), name="ladder")
    m.box((1.0, 1.3, 0.08), at=(xf + 0.45, span / 2, sill_top - 0.04))
    b.commit("fittings", m)
    for sx, n in ((1, "front"), (-1, "rear")):   # girder floods onto the block and the truck lane
        for sy in (-1, 1):
            b.box(f"lamp_{n}_{'l' if sy > 0 else 'r'}", (0.15, 0.7, 0.3), at=(sx * (spread / 2 + 0.68), sy * span / 4, Hc + 0.1),
                  rot=(0, sx * 30, 0), mat="lens")
            b.light(f"flood_{n}_{'l' if sy > 0 else 'r'}", "mast", at=(sx * (spread / 2 + 0.7), sy * span / 4, Hc), pitch=-65,
                    yaw=0 if sx > 0 else 180, cd=30000, range=40, color=(0.90, 0.95, 1.00))
    # trolley
    tmax = span / 2 - 2.3                        # keeps the trailing cab hanger 0.3 m inside the end tie
    ty = _clamp(float(trolley), -tmax, tmax)
    hc = _cont(container, high_cube=True)
    ch = sock(hc, "top").z if hc else 0.0
    hz = _clamp(float(hoist), ch, RZ - 3.0)
    ts = trolley_spreader(drop=round(RZ - hz, 2), length=int(container) if container else 40, cab_mount=False)
    tj = b.joint("trolley", "left", at=(0, ty, RZ), min=-tmax, max=tmax, rate=1.2)
    b.add(ts, rot=(0, 0, 90), name="trolley", parent=tj)
    # cab hung close behind the spreader, between the girders (the kit trolley's own cab arm trails 5 m,
    # too far for a yard gantry whose trolley must reach the row next to the leg)
    cab = cab_operator(style='crane')
    cyo, czr = -2.65, -3.0                       # in trolley space
    b.add(cab, at=(0, cyo, czr - sock(cab, "roof").z), rot=(0, 0, 90), name="cab", parent=tj)
    m = b.buf()
    for dy in (-0.8, 0.8):
        for sx in (-1, 1):
            m.beam((sx * 0.6, cyo + dy, 0.6), (sx * 0.6, cyo + dy, czr), 0.14, 0.14, up=(1, 0, 0))
        m.beam((-0.6, cyo + dy, czr + 0.07), (0.6, cyo + dy, czr + 0.07), 0.14, 0.14)
        m.beam((-0.6, cyo + dy, 0.6), (0.6, cyo + dy, -2.2), 0.09, 0.09)
    for sx in (-1, 1):
        m.beam((sx * 0.6, cyo - 0.8, czr + 0.07), (sx * 0.6, cyo + 0.8, czr + 0.07), 0.14, 0.14)
        m.beam((sx * 0.6, cyo - 0.9, 0.75), (sx * 0.6, -1.2, 0.75), 0.2, 0.3)
    b.commit("cab_hanger", m, parent=tj)
    if hc:
        b.rig(b.add(hc, at=(0, ty, hz - ch), rot=(0, 0, 180), name="container"), name="container", mount="spreader")
    b.solver("cartesian", trolley="trolley", hoist="spreader", load=ch, travel="forward", travel_rate=2.2)
    rows, stack_y, lane_y = yard_layout(span - 2 * 0.63 * LW)
    b.socket("trolley", at=(0, ty, RZ))
    b.socket("spreader", at=(0, ty, hz))
    b.socket("cab", at=(0, ty + cyo, RZ + czr - sock(cab, "roof").z))
    b.socket("lane", at=(0, lane_y, 0))
    b.socket("stack", at=(0, stack_y, 0))
    b.socket("wheel_l", at=(0, span / 2, 0))
    b.socket("wheel_r", at=(0, -span / 2, 0))


@vehicle("Crane.RTG", show=[{}, dict(wheels=16, trolley=8.6, hoist=5.5, container=20, steer=90)])
def crane_rtg(b, span=23.5, tiers=5, wheels=8, trolley=-2.0, hoist=16.0, container=40, spread=6.4, steer=0):
    """Rubber-tyred yard gantry crane (RTG), 6 containers + truck lane wide, 1-over-5 high (Kalmar /
    ZPMC / Konecranes class).  Two P.Leg.Gantry side frames on four P.Bogie.RTG, two P.Girder.Box main
    girders on the leg tops, A.Trolley.Spreader (with machinery house) on top with a P.Cab.Operator
    hanging between the girders, diesel genset hood on one sill beam, e-house and ladder on the other.
    ORIENTATION: gantry travel = X (wheels roll along X, containers in the block lie along X); the
      trolley travels along Y.  The cab hangs between the girders on the -Y side of the spreader.
    ORIGIN: on the ground at the centre of the span.
    Size (defaults): 10.1 L over the bogies (x; 12.7 with the default 40 ft box on the spreader, which
      lies along X) x 27.5 W (y, over the girder ends) x 26.8 H; span 23.5 between wheel centre lines,
      trolley rail level 22.15, clear under the girders 20.2, wheelbase 6.4.  13k tris (18k with 16
      wheels).
    Params: span (wheel centre line to centre line), tiers (stack height it clears: 1-over-tiers),
      wheels 8 | 16, trolley (y position of the trolley / spreader, +-(span/2 - 2.3)), hoist (height of
      the spreader underside = top of the carried container), container 0 | 20 | 40 | 45, spread
      (wheelbase = leg / girder spacing), steer 0 | 90 (90 = all four bogies slewed for cross travel
      along Y, to change blocks).
    Rig: joints trolley (left, along the span) and spreader (up, below the rail), solver cartesian with
      travel='forward': the whole crane runs along X.  RMG the same.
    Sockets: trolley, spreader (centre of spreader underside), cab (cab floor), stack (ground, centre
      of the 6-row A.Stack.Container block it serves), lane (ground, truck lane centre on the +Y side;
      both from port.yard_layout(), so a block placed on 'stack' has its own 'lane' socket exactly
      here), wheel_l / wheel_r (ground under the side frames)."""
    if wheels not in (8, 16):
        raise ValueError("V.Crane.RTG: wheels must be 8 or 16")
    _yard_gantry(b, False, float(span), int(tiers), int(wheels), trolley, hoist, container, float(spread), steer)


@vehicle("Crane.RMG", show=[{}])
def crane_rmg(b, span=30.0, tiers=5, trolley=6.0, hoist=12.0, container=40, spread=6.4):
    """Rail-mounted yard gantry crane (RMG / ASC): the same girders, trolley and P.Leg.Gantry side
    frames as V.Crane.RTG, but on four 4-wheel A.Bogie.CraneRail (pinned under the sill ends) and fed
    by a P.Reel.Cable instead of a diesel genset.
    ORIENTATION: rails / gantry travel along X, trolley along Y.  ORIGIN: on the ground (= rail top) at
      the centre of the span.
    Size (defaults): 11.0 L over the bogies (12.7 with the default 40 ft box) x 34.0 W x 26.8 H; rail
      gauge = span = 30 m (8 rows at 2.84 pitch + truck lane).  12k tris.
    Params: span (rail gauge), tiers, trolley, hoist, container, spread - as V.Crane.RTG.
    Sockets: trolley, spreader, cab, stack (centre of the 8-row block), lane, wheel_l / wheel_r (rail
      top under the side frames)."""
    _yard_gantry(b, True, float(span), int(tiers), 0, trolley, hoist, container, float(spread))


# ----------------------------------------------------------------------------------------------
# straddle carrier
# ----------------------------------------------------------------------------------------------
@vehicle("StraddleCarrier", show=[{}, dict(lift=9.0, container=20)])
def straddle_carrier(b, lift=0.6, container=40, high_cube=True, height=13.7):
    """1-over-3 straddle carrier (Kalmar ESC / Konecranes Noell class): two P.Frame.Straddle.Side frames
    with eight P.Wheel.EM (four in line per side), top frame with deck, engine hood and hoist winches,
    P.Cab.Operator cantilevered ahead of the front-left column top (in the side-frame plane, so a
    lifted box passes beside it), P.Spreader.Container hung on four rope falls inside a guided hoist
    frame (two cross beams with guide shoes running on the four columns), access ladder up the front
    face of the front-left column to the cab landing.
    ORIGIN: on the ground at the vehicle centre; +X = front (cab end).  The container lies along X.
    Size: 9.4 L over the wheel beams (10.7 over the cab; 12.2 with a 40 ft box) x 5.06 W over the wheel
      forks (5.24 over the hubs, 5.5 with the cab) x 15.4 H; inner clear width 3.4 m; a 40 ft container overhangs the
      frame at both ends.  11k tris.
    Params: lift (height of the container underside above ground: 0.2 .. 9.1 with a 9'6" box, i.e.
      over a 3-high stack of high cubes (8.69); 0.3-0.6 = travelling), container 0 | 20 | 40 | 45,
      high_cube (carried box is 9'6"), height (top of the side frames; 13.7 = 1-over-3, 10.8 =
      1-over-2).
    Rig: joint lift (up: height of the box's underside above ground), cargo.
    Sockets: load (centre of the container underside position), spreader (centre of the spreader
      underside), cab (cab floor centre), top (deck centre)."""
    d, w = PORT_TIRE_D, STRADDLE_TIRE_W
    H = float(height)
    fl = frame_straddle_side(height=H, d=d, w=w, side=1)
    fr = frame_straddle_side(height=H, d=d, w=w, side=-1)
    yf = 1.7 + w / 2 + STRADDLE_STRUT             # 3.4 m clear between the wheel struts
    cs = sock(fl, "top_front").x * 2
    colx, coly = 0.33, 0.28                       # half section of the columns
    for sy, fc, sn in ((1, fl, "l"), (-1, fr, "r")):
        b.add(fc, at=(0, sy * yf, 0), name=f"side_{sn}")
        i = 1
        while f"wheel_{i}" in sockets(fc):
            p = sock(fc, f"wheel_{i}")
            b.add(wheel_em(d=d, w=w), at=(p.x, sy * yf, p.z), rot=(0, 0, 0 if sy > 0 else 180), name=f"wheel_{sn}{i}")
            i += 1
    m = b.buf()
    zt = H - 0.6
    for sx in (-1, 1):
        m.box((2 * colx, 2 * yf, 0.6), at=(sx * cs / 2, 0, zt), origin='b')
    for sy in (-1, 1):                            # deck bearers, outboard of the spreader headblock
        m.box((cs, 0.3, 0.45), at=(0, sy * 1.3, zt + 0.15), origin='b')
    dl, dw = cs + 1.4, 2 * yf + 0.6
    m.box((dl, dw, 0.08), at=(0, 0, H), origin='b', mat="metal")
    for s in (-1, 1):
        m.box((dl + 0.1, 0.05, 0.3), at=(0, s * (dw / 2 + 0.02), H - 0.05), mat="trim")
        m.box((0.05, dw, 0.3), at=(s * (dl / 2 + 0.02), 0, H - 0.05), mat="trim")
    m.handrail([(-dl / 2, -dw / 2, H + 0.08), (dl / 2, -dw / 2, H + 0.08), (dl / 2, dw / 2, H + 0.08),
                (-dl / 2, dw / 2, H + 0.08), (-dl / 2, -dw / 2, H + 0.08)], post_every=2.2)
    b.add(house_machinery(length=3, width=2, height=1.2, platform=False), at=(-1.5, 0, H + 0.08), name="hood")
    wd = winch_drum(d=0.6, width=0.8)
    for sy in (-1, 1):
        b.add(wd, at=(1.7, sy * 1.0, H + 0.08), name=f"winch_{'l' if sy > 0 else 'r'}")
    # cab hung under a cantilever ahead of the front-left column, landing + ladder behind it
    cab = cab_operator(style='crane')
    xcf = cs / 2 + colx                           # front face of the front columns
    cl = sock(cab, "front_top").x                 # half length of the cab
    cx, cy = xcf + 1.0 + cl, yf
    zroof = zt - 0.3
    cz = zroof - sock(cab, "roof").z
    b.add(cab, at=(cx, cy, cz), name="cab")
    m.box((cx + cl - 0.2 - xcf, 0.5, 0.5), at=((xcf + cx + cl - 0.2) / 2, cy, zroof + 0.1), origin='b')
    m.box((2 * cl, 1.3, 0.1), at=(cx, cy, zroof), origin='b')
    m.extrude([(xcf, zt + 0.2), (xcf + 1.6, zt + 0.2), (xcf, zt + 0.6)], 0.5, plane='XZ', at=(0, cy, 0))
    m.box((1.0, 1.3, 0.06), at=(xcf + 0.5, cy, cz - 0.06), origin='b', mat="metal")           # cab landing
    for sy in (-1, 1):
        m.handrail([(xcf + 0.02, cy + sy * 0.62, cz), (xcf + 1.0, cy + sy * 0.62, cz)], post_every=1.0)
        m.beam((xcf + 0.5, cy + sy * 0.6, cz + 1.1), (xcf + 0.5, cy + sy * 0.25, zroof + 0.1), 0.08, 0.08)
    colz = sock(fl, "col_front").z
    b.add(ladder(height=round(cz - colz, 1)), at=(xcf, cy, colz), name="ladder")
    # spreader on four rope falls inside the guided hoist frame
    hcn = _cont(container, high_cube=bool(high_cube))
    ch = sock(hcn, "top").z if hcn else STD["CONT_H_HC" if high_cube else "CONT_H"]
    sp = spreader_container(length=int(container) if container else 40)
    lf = _clamp(float(lift), 0.2, zt - 1.1 - ch)
    zs = lf + ch
    lj = b.joint("lift", "up", at=(0, 0, lf), min=0.2, max=zt - 1.1 - ch, rate=0.35)
    h = b.buf()                                   # hoist frame, in lift space
    b.add(sp, at=(0, 0, ch), name="spreader", parent=lj)
    yg = yf - coly                                # inner faces of the columns
    xh = cs / 2 - 0.5                             # hoist-frame cross beams, clear of a 20 ft spreader's flippers
    for sx in (-1, 1):
        h.box((0.3, 2 * (yg - 0.1), 0.38), at=(sx * xh, 0, ch + 0.56), origin='b', mat="accent")
        for sy in (-1, 1):                        # guide shoe arms + shoes on the column faces
            h.box((cs / 2 + colx - xh + 0.15, 0.12, 0.5), at=(sx * (xh - 0.15 + cs / 2 + colx) / 2, sy * (yg - 0.07),
                                                              ch + 0.5), origin='b', mat="accent")
            h.box((2 * colx + 0.16, 0.1, 0.8), at=(sx * cs / 2, sy * (yg - 0.06), ch + 0.3), origin='b', mat="dark")
    b.commit("hoist_frame", h, parent=lj)
    rope = b.buf()
    for dx in (-0.15, 0.15):
        rope.box((1, 0.07, 0.07), at=(0.5, 0, dx), mat="dark")
    for k in ("rope_fl", "rope_fr", "rope_rl", "rope_rr"):
        p = sock(sp, k)
        b.rig(b.empty(k + "_end", at=(p.x, p.y, ch + p.z - 0.3), parent=lj), name=k + "_end")
        rope = b.aimed(k, rope, (p.x, p.y, H), (p.x, p.y, zs + p.z - 0.3), k + "_end", stretch=True)
    if hcn:
        b.rig(b.add(hcn, name="container", parent=lj), name="cargo")
    b.commit("top", m)
    b.socket("load", at=(0, 0, lf))
    b.socket("spreader", at=(0, 0, zs))
    b.socket("cab", at=(cx, cy, cz))
    b.socket("top", at=(0, 0, H + 0.08))


# ----------------------------------------------------------------------------------------------
# reach stacker, empty container handler
# ----------------------------------------------------------------------------------------------
def _lifttruck_running_gear(b, fc, d, w):
    """Front P.Axle.EM with outer dual wheels, rear P.Hub.EM steer wheels on a P.Frame.LiftTruck placed
    at the builder origin.  Returns the overall half width."""
    ax = axle_em(track=2.5, d=d, w=w)
    pf = sock(fc, "axle_front")
    b.add(ax, at=pf, name="axle_front")
    yo = sock(ax, "wheel_l").y + w + 0.07
    wc = wheel_em(d=d, w=w)
    b.add(wc, at=(pf.x, yo, pf.z), name="dual_l")
    b.add(wc, at=(pf.x, -yo, pf.z), rot=(0, 0, 180), name="dual_r")
    hub = hub_em(d=d, w=w)
    for sk in ("hub_rl", "hub_rr"):               # steered: knuckles at the flanges
        M = sockets(fc)[sk]
        kn = b.empty("knuckle_" + sk[-2:], at=M.translation)
        ob = b.add(hub, name=sk, parent=kn)
        ob.matrix_basis = M.to_3x3().to_4x4() @ sockets(hub)["mount"].inverted()
    return yo + w / 2


RS_MAX = 58.0               # largest boom angle that the lift rams reach


@vehicle("ReachStacker", show=[{}, dict(boom_angle=52.0, extend=5.0, container=20),
                               dict(boom_angle=0.0, extend=0.0, container=0)])
def reach_stacker(b, boom_angle=24.0, extend=1.2, container=40):
    """Reach stacker (Kalmar DRG450 / Konecranes SMV 4531 class): P.Frame.LiftTruck chassis on a
    P.Axle.EM with dual front wheels and two P.Hub.EM steer wheels, cast P.Counterweight, engine hood,
    P.Cab.Operator in a well between the lift rams (under the boom), P.Boom.Telescopic on the rear
    towers, P.Spreader.TopLift hanging level from the boom head holding the container across the
    machine.
    ORIGIN: on the ground, centreline, mid-wheelbase (wheelbase 6.5); +X = front (load end).
    Size: chassis 9.35 L (x -5.15 .. +4.2) x 4.15 W x 3.4 H over the cab; stowed (boom_angle=0, extend=0,
      no container): 11.6 L over the spreader x 4.15 W (12.2 over the 40 ft spreader) x 4.65 H; the
      container (12.2 m) lies along Y in front of the wheels.  7k tris.
    Params: boom_angle (deg above horizontal, 0 .. 58), extend (telescope extension, 0 .. 6.5 m),
      container 0 | 20 | 40 | 45 (also sets the spreader length).  With a container the pose is
      corrected automatically: the boom is raised until the box clears the ground by 0.15 m and
      extended until it clears the front fenders.
    Rig: joints boom (pitch), extend (forward), tilt (pitch at the boom head: keep it at -boom so that the box hangs
      level), cargo.
    Sockets: load (the carried container's top centre = spreader underside; rotated so that a
      container attached by its 'top' lies along Y), boom_tip (boom head pin), boom_pivot, cab."""
    d, w = PORT_TIRE_D, PORT_TIRE_W
    fc = frame_lifttruck()
    b.add(fc, name="frame")
    _lifttruck_running_gear(b, fc, d, w)
    cw = counterweight(length=1.1, width=3.0, height=1.5, style='cast')
    pc = sock(fc, "counterweight")
    b.add(cw, at=(pc.x - sock(cw, "front").x + 0.05, 0, pc.z - 0.1), name="counterweight")
    b.add(house_machinery(length=3, width=2, height=1.2, platform=False), at=sock(fc, "hood"), name="hood")
    cab = cab_operator(style='excavator')
    pcab = sock(fc, "cab") + Vector((0, 0, -0.2))          # in the well between the frame sides
    b.add(cab, at=pcab, name="cab")
    m = b.buf()
    m.box((0.25, 0.2, 0.14), at=(pcab.x - 0.6, 0.35, pcab.z + sock(cab, "roof").z + 0.07), mat="beacon")
    m.box((2.1, 1.44, 0.1), at=(pcab.x, 0, sock(fc, "cab").z - 0.02), origin='b', mat="dark")   # well coaming
    # boom pose
    BL, BH = 8.0, 0.9
    ang = _clamp(float(boom_angle), 0.0, RS_MAX)
    ext = _clamp(float(extend), 0.0, 6.5)
    pp = sock(fc, "boom_pivot")
    sp = spreader_toplift(length=int(container) if container else 40)
    hc = _cont(container)

    def tip_at(ang, ext):
        tx, tz = boom_telescopic_tip(BL, ext, BH)
        a = radians(ang)
        return Vector((pp.x + tx * cos(a) - tz * sin(a), 0, pp.z + tx * sin(a) + tz * cos(a)))

    if hc:
        hang = -sock(sp, "bottom").z + sock(hc, "top").z + 0.15
        while tip_at(ang, ext).z < hang and ang < RS_MAX:        # keep the load off the ground
            ang += 0.5
        xclear = sock(fc, "axle_front").x + d * 0.47 + 0.45 + STD["CONT_W"] / 2   # ahead of the fender noses
        if tip_at(ang, ext).z + sock(sp, "bottom").z - sock(hc, "top").z < d + 0.4:
            while tip_at(ang, ext).x < xclear and ext < 6.5:   # ... and clear of the front wheels
                ext += 0.05
    a = radians(ang)
    ext = round(ext, 2)
    bm = boom_telescopic(length=BL, extend=ext, h=BH, tilt=-ang)

    def bw(p, a=a):
        return Vector((pp.x + p.x * cos(a) - p.z * sin(a), p.y, pp.z + p.x * sin(a) + p.z * cos(a)))

    piv = b.joint("boom", "pitch", at=pp, rot=(0, -ang, 0), min=0, max=RS_MAX, rate=3)
    b.add(bm, parent=piv, name="boom")
    foot, pin = sock(fc, "ram_l"), sock(bm, "ram_l")
    _ram(b, "lift_ram", foot, bw(pin), 0.15, [(bw(pin, radians(t)) - foot).length for t in (0, RS_MAX)], piv, y=foot.y)
    tip = bw(sock(bm, "tip"))
    held = b.rig(b.empty("held", at=tip, rot=(0, 0, 90)), mount="tilt")
    b.add(sp, parent=held, name="spreader")
    load = tip + sock(sp, "bottom")
    if hc:
        b.rig(b.add(hc, at=(0, 0, load.z - tip.z - sock(hc, "top").z), parent=held, name="container"), name="cargo")
    b.commit("fittings", m)
    b.socket("load", at=load, rot=(0, 0, 90))
    b.socket("boom_tip", at=tip)
    b.socket("boom_pivot", at=pp)
    b.socket("cab", at=pcab)


@vehicle("Forklift.Heavy", show=[{}, dict(lift=11.0, container=20)])
def forklift_heavy(b, lift=1.5, tilt=2.0, container=40):
    """Empty container handler (Kalmar DCG80-45 / Hyster H8XD-EC class heavy lift truck): the short
    P.Frame.LiftTruck (no boom towers) with the same running gear as V.ReachStacker, cast
    P.Counterweight, engine hood, a high-mounted P.Cab.Operator on a pedestal, P.Mast.LiftTruck on tilt
    rams and a P.Spreader.SideLift gripping the container by the two top corner castings of its near side.
    ORIGIN: on the ground, centreline, mid-wheelbase (wheelbase 4.5); +X = front (mast end).
    Size: 9.7 L (x -5.0 .. +4.7 over the spreader, +7.4 with a container) x 4.15 W (the spreader /
      container makes it 12.3) x 10.3 H over the outer mast (11.1 over the chain sheaves, which rise
      by lift/2).  7k tris.
    Params: lift (carriage travel, 0 .. 16 m: the twistlocks reach 18.4 m = 6-high 9'6" empties; with a
      container the lift is kept high enough for the box to clear the ground by 0.2 m, i.e. >= 0.75),
      tilt (mast tilt, + = back, deg), container 0 | 20 | 40 | 45 (empty 9'6" container carried, lying
      along Y; also sets the spreader length).
    Rig: joints lift (up, metres of carriage travel; lift2 = the inner stage, half as far), tilt (pitch, + = back), cargo.
    Sockets: load (carried container's top centre, rotated so a container attached by 'top' lies along
      Y), carriage, cab."""
    d, w = PORT_TIRE_D, PORT_TIRE_W
    fc = frame_lifttruck(wheelbase=4.5, towers=False, rear_overhang=1.3)
    b.add(fc, name="frame")
    _lifttruck_running_gear(b, fc, d, w)
    cw = counterweight(length=1.5, width=3.0, height=1.5, style='cast')
    pc = sock(fc, "counterweight")
    b.add(cw, at=(pc.x - sock(cw, "front").x + 0.05, 0, pc.z - 0.1), name="counterweight")
    b.add(house_machinery(length=3, width=2, height=1.2, platform=False), at=sock(fc, "hood"), name="hood")
    cab = cab_operator(style='loader')
    pcab = Vector((sock(fc, "axle_front").x - 1.75, 0, 3.3))
    b.add(cab, at=pcab, name="cab")
    m = b.buf()
    zd = sock(fc, "deck").z
    m.box((1.5, 1.5, pcab.z - zd - 0.12), at=(pcab.x - 0.1, 0, zd), origin='b', taper=(1.0, 0.9), mat="trim")
    m.box((0.25, 0.2, 0.14), at=(pcab.x - 0.5, 0, pcab.z + sock(cab, "roof").z + 0.07), mat="beacon")
    m.box((2.2, 2.6, 0.12), at=(pcab.x, 0, pcab.z - 0.12), origin='b', mat="metal")
    m.handrail([(pcab.x - 1.1, 1.3, pcab.z), (pcab.x - 1.1, -1.3, pcab.z)])
    m.handrail([(pcab.x - 1.1, 1.3, pcab.z), (pcab.x + 1.0, 1.3, pcab.z)])
    for i in range(5):
        m.box((0.3, 0.6, 0.05), at=(pcab.x - 0.9 + 0.0 * i, 1.6 + 0.0, zd + 0.3 + i * 0.33), mat="metal")
    m.beam((pcab.x - 0.9, 1.33, zd), (pcab.x - 0.9, 1.33, pcab.z), 0.08, 0.08, up=(1, 0, 0))
    m.beam((pcab.x - 0.9, 1.87, zd - 0.6), (pcab.x - 0.9, 1.87, pcab.z), 0.08, 0.08, up=(1, 0, 0))
    # mast
    t = _clamp(float(tilt), -5.0, 10.0)
    a = radians(t)
    MH = 9.5
    pf = sock(fc, "front") + Vector((0.5, 0, -0.45))
    sp = spreader_sidelift(length=int(container) if container else 40)
    hc = _cont(container, high_cube=True)
    lmin = 0.0
    if hc:                                       # keep the carried box 0.2 m off the ground
        lmin = max(0.0, sock(hc, "top").z + 0.2 - (pf.z + MAST_CARRIAGE_Z0 + sock(sp, "load").z) + 0.03)
    mast = mast_lifttruck(height=MH, lift=round(_clamp(float(lift), lmin, 16.0), 2), width=2.6)
    piv = b.joint("tilt", "pitch", at=pf, rot=(0, -t, 0), min=-5, max=10, rate=2)
    b.add(mast, parent=piv, name="mast")
    m.box((0.6, 2.2, 0.5), at=(pf.x - 0.3, 0, pf.z + 0.05))

    def mw(p, a=a):                              # mast space -> truck space (tilt back = top towards -X)
        return Vector((pf.x + p.x * cos(a) - p.z * sin(a), p.y, pf.z + p.x * sin(a) + p.z * cos(a)))

    for sn, sy in (("l", 1), ("r", -1)):
        foot = Vector((sock(fc, "axle_front").x - 1.0, sy * 1.3, d + 0.25))
        m.box((0.4, 0.3, 0.3), at=foot - Vector((0, 0, 0.1)))
    pin = sock(mast, "tilt_l")
    foot.y = pin.y
    _ram(b, "tilt_ram", foot, mw(pin), 0.11, sorted((mw(pin, radians(q)) - foot).length for q in (-5, 10)), piv, y=pin.y)
    car = sock(mast, "carriage")
    held = b.rig(b.empty("held", at=car, parent=piv), mount="lift")
    b.add(sp, parent=held, name="spreader")
    load = mw(car + sock(sp, "load"))
    if hc:
        q = sock(sp, "load")
        b.rig(b.add(hc, at=(q.x, 0, q.z - sock(hc, "top").z), rot=(0, 0, 90), parent=held, name="container"), name="cargo")
    b.commit("fittings", m)
    b.socket("load", at=load, rot=(0, 0, 90))
    b.socket("carriage", at=mw(car))
    b.socket("cab", at=pcab)


# ----------------------------------------------------------------------------------------------
# terminal tractor
# ----------------------------------------------------------------------------------------------
@vehicle("Tractor.Terminal", show=[{}, dict(lift=0.45)])
def tractor_terminal(b, lift=0.0):
    """Terminal / yard tractor (Kalmar T2 / Terberg YT class): short 4x2 P.Chassis.Truck with a
    steer and a dual drive P.Axle.Truck, a narrow one-man P.Cab.Operator offset to the LEFT over the
    front axle with the engine cover beside it on the right, a short rear cab step with kick plate
    (kept 1.6 m ahead of the kingpin so that a trailer's front corners swing clear), vertical exhaust,
    fuel tank, mudguards, and a P.FifthWheel on a hydraulic lifting boom.
    ORIGIN: on the ground at the vehicle centre; +X = front.
    Size: 5.4 L x 2.6 W x 3.25 H (cab roof; exhaust tip 3.66), wheelbase 3.1.  3.8k tris.
    Params: lift (fifth-wheel lift above the standard coupling height, 0 .. 0.6 m: raises a trailer
      with its landing legs still down).
    Sockets: fifth_wheel (kingpin position; z = STD FIFTH_WHEEL_Z + lift: attach a trailer by its
      'kingpin'), hitch (rear of frame), cab (cab floor centre)."""
    FT = STD["FRAME_TOP"]
    Lf, fo, wb = 5.3, 1.25, 3.1
    ch = chassis_truck(length=Lf, front_overhang=fo, wheelbase=wb, cab_back=-0.8)
    ox = Lf / 2 - fo + 0.05                      # truck origin (front axle) in vehicle space
    ci = b.add(ch, at=(ox, 0, FT), name="chassis")
    b.attach(axle_truck(dual=False, drive=False, steer=True), to=ci, socket="axle_front", name="axle_front")
    b.attach(axle_truck(), to=ci, socket="axle_rear", name="axle_rear")
    b.attach(mudguard_truck(dual=False), to=ci, socket="axle_front", name="guard_front")
    b.attach(mudguard_truck(), to=ci, socket="axle_rear", name="guard_rear")
    b.attach(tank_fuel(), to=ci, socket="tank_l", name="tank")
    b.attach(exhaust_stack(), to=ci, socket="exhaust_r", scale=(1, -1, 1), name="exhaust")
    cab = cab_operator(style='excavator')
    cabp = Vector((ox + 0.25, 0.56, FT + 0.2))    # the chassis engine top pokes 0.15 into the cab floor, unseen
    b.add(cab, at=cabp, name="cab")
    m = b.buf()
    xn = ox + fo                                  # nose
    m.box((0.3, 2.46, 0.5), at=(xn - 0.1, 0, 0.42), origin='b', mat="trim")                   # bumper
    m.box((0.06, 0.5, 0.16), at=(xn + 0.06, 0.85, 0.62), mat="lens")
    m.box((0.06, 0.5, 0.16), at=(xn + 0.06, -0.85, 0.62), mat="lens")
    zw = STD["ROAD_TIRE_D"] + 0.12                # underside of everything above the front tyres
    m.box((2.05, 1.36, cabp.z - zw), at=(cabp.x, cabp.y, zw), origin='b')                     # cab base
    xv = ox + STD["ROAD_TIRE_D"] / 2 + 0.12       # valance between the front tyres and the bumper
    m.box((xn - 0.2 - xv, 2.46, zw - 0.55), at=((xn - 0.2 + xv) / 2, 0, 0.55), origin='b')
    # engine cover on the right, sloping to the front, grille
    x0, x1 = ox - 0.75, xn - 0.2
    m.extrude([(x0, zw), (x1, zw), (x1, FT + 0.75), (x1 - 0.5, FT + 1.05), (x0, FT + 1.05)], 1.3, plane='XZ',
              at=(0, -0.58, 0))
    m.box((0.04, 1.0, 0.6), at=(x1 + 0.02, -0.58, FT + 0.34), mat="dark")
    m.box((1.1, 0.04, 0.4), at=((x0 + x1) / 2, -1.24, FT + 0.62), mat="dark")
    for k in range(3):                            # louvre slats
        m.box((0.05, 1.04, 0.07), at=(x1 + 0.05, -0.58, FT + 0.16 + 0.18 * k))
        m.box((1.14, 0.05, 0.05), at=((x0 + x1) / 2, -1.27, FT + 0.5 + 0.12 * k))
    m.box((x1 - 0.5 - x0, 0.3, 0.03), at=((x0 + x1 - 0.5) / 2, -0.55, FT + 1.06), mat="trim")               # hood stripe
    m.box((x1 - x0, 0.03, 0.2), at=((x0 + x1) / 2, -1.24, FT + 0.27), mat="trim")
    m.beam((xn - 0.35, 1.18, FT + 1.95), (xn - 0.05, 1.27, FT + 1.95), 0.05, 0.05, mat="dark")             # mirrors
    m.box((0.08, 0.26, 0.5), at=(xn - 0.03, 1.27, FT + 1.75), mat="dark")
    m.beam((x1 - 0.55, -1.1, FT + 1.0), (x1 - 0.4, -1.1, FT + 1.85), 0.05, 0.05, mat="dark", up=(1, 0, 0))
    m.box((0.08, 0.26, 0.45), at=(x1 - 0.36, -1.1, FT + 1.7), mat="dark")
    for y in (-0.33, 0.33):                       # tail lamps
        m.box((0.05, 0.16, 0.14), at=(ox + fo - Lf - 0.02, y, FT - 0.12), mat="red")
    m.cyl(0.14, 0.5, axis='Z', at=(x0 + 0.5, -0.9, FT + 1.3), mat="dark", segs=8)             # air cleaner
    # rear platform + rail behind the cab, steps on the left
    xp = ox - 0.75
    xk = sock(ch, "fifth_wheel").x + ox + 1.6      # nothing above the frame behind this line
    pl = max(0.3, xp - xk)
    m.box((pl, 2.3, 0.06), at=(xp - pl / 2, 0, FT + 0.05), origin='b', mat="dark")
    m.box((0.04, 2.3, 0.3), at=(xp - pl + 0.02, 0, FT + 0.11), origin='b', mat="accent")      # kick plate
    for y in (0.0, 1.1):                          # grab rails on the cab back wall
        m.beam((xp - 0.06, y, FT + 0.5), (xp - 0.06, y, FT + 1.6), 0.05, 0.05, mat="accent", up=(1, 0, 0))
    for z in (0.5, 0.85):
        m.box((pl, 0.25, 0.05), at=(xp - pl / 2, 1.2, z), mat="metal")
    m.box((0.25, 0.2, 0.12), at=(cabp.x - 0.3, cabp.y, cabp.z + sock(cab, "roof").z + 0.06), mat="beacon")   # beacon
    # fifth wheel on the lifting boom
    lf = _clamp(float(lift), 0.0, 0.6)
    pfw = Vector((ox, 0, FT)) + sock(ch, "fifth_wheel")
    fw = fifth_wheel()
    b.add(fw, at=(pfw.x, 0, pfw.z + lf), name="fifth_wheel")
    xhg = pfw.x + 1.75
    for sy in (-1, 1):
        m.beam((xhg, sy * 0.26, FT - 0.1), (pfw.x - 0.35, sy * 0.26, FT - 0.1 + lf), 0.14, 0.18)
        m.ram((pfw.x + 0.75, sy * 0.12, FT - 0.4), (pfw.x + 0.1, sy * 0.12, FT - 0.12 + lf), 0.07)
    m.cyl(0.07, 0.8, axis='Y', at=(xhg, 0, FT - 0.1), mat="metal", segs=6)
    m.box((0.9, 0.7, 0.08), at=(pfw.x, 0, FT - 0.06 + lf), mat="dark")
    b.commit("body", m)
    for sy, n in ((1, "l"), (-1, "r")):
        b.light("head_" + n, "head", at=(xn + 0.12, sy * 0.85, 0.62), pitch=-4)
    b.socket("fifth_wheel", at=(pfw.x, 0, pfw.z + lf + sock(fw, "kingpin").z))
    b.socket("hitch", at=Vector((ox, 0, FT)) + sock(ch, "rear"))
    b.socket("cab", at=cabp)


@vehicle("Tractor.Terminal.Trailer", show=[{}, dict(load="2x20")])
def tractor_terminal_trailer(b, load="40", length=40):
    """V.Tractor.Terminal pulling an A.Trailer.Skeletal container trailer.
    ORIGIN: on the ground at the middle of the overall length; +X = front.
    Size: 40 ft trailer 16.0 L x 2.6 W x 3.84 H (box top).
    Params: load 'none' | '40' | '40hc' | '40reefer' | '2x20' | '20' | '20tank'; length 40 | 20 (ft) of the trailer.
    Rig: joint hitch (yaw, trailer relative to the tractor).
    Sockets: fifth_wheel, top (top centre of the load)."""
    tc, tr = tractor_terminal(), trailer_skeletal(length=int(length), axles=2, load=str(load))
    fw = sock(tc, "fifth_wheel")
    x0 = -(coll_bounds(tc)[1].x + fw.x + coll_bounds(tr)[0].x) / 2
    b.add(tc, at=(x0, 0, 0), name="tractor")
    at = fw + Vector((x0, 0, 0))
    b.add(tr, parent=b.joint("hitch", "yaw", at=at, min=-80, max=80), name="trailer")
    b.socket("fifth_wheel", at=at)
    b.socket("top", at=at + sock(tr, "top"))
