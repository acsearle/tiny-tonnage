"""S.Mine.OpenCut - a slice of an open-cut mine (registered through mvk/parts/scenery_mine.py)."""
from math import tan, radians, degrees, atan2
from mathutils import Vector
from mvk.core import scenario, sock, xform
from mvk.parts.scenery_mine import (scenery_bench, scenery_ramp, scenery_road, scenery_berm, scenery_drill_pattern,
                                    scenery_sump, scenery_pump, scenery_pipe)
from mvk.parts.scenery_site import scenery_ground, scenery_hut, scenery_light_tower
from mvk.parts.bodies import load_heap
from mvk.parts.bulk import conveyor, hopper_feed, stockpile
from mvk.vehicles.mining import haul_truck, grader, dump_truck_articulated, loader_wheel, dozer_wheel
from mvk.vehicles.crawler import shovel_rope, excavator_mining, bulldozer
from mvk.vehicles.bulk import bucket_wheel_excavator
from mvk.vehicles.special import truck_auger, truck_water, truck_crane
from mvk.vehicles.road import truck_tanker
from mvk.vehicles.light import ute_service

# ---------------------------------------------------------------------------------------------
# pit geometry (world, metres).  The pit wall steps DOWN towards +X so every face looks towards the
# iso camera (which sees the +X / +Y faces); tall machines stand at -X / -Y.
# ---------------------------------------------------------------------------------------------
X0, X1, Y0, Y1 = -190.0, 170.0, -150.0, 150.0     # footprint 360 x 300
BENCH_H = 13.0
Z_RIM, Z_TOP, Z_MID, Z_FLOOR = 13.0, 0.0, -13.0, -26.0
Z_BASE = -30.0                                     # flat underside of the diorama
RIM_ANGLE, FACE_ANGLE = 55.0, 65.0                 # soft overburden at the BWE face, hard rock below
X_RIM_CREST = -178.0
X_TOP_CREST = -80.0
X_MID_CREST = 0.0
RUN_RIM = BENCH_H / tan(radians(RIM_ANGLE))
RUN = BENCH_H / tan(radians(FACE_ANGLE))
X_TOP_BACK = X_RIM_CREST + RUN_RIM                 # toe of the rim face = back of the top bench
X_MID_BACK = X_TOP_CREST + RUN
X_FLOOR_BACK = X_MID_CREST + RUN
RAMP_L, RAMP_W, BURY = 130.0, 30.0, 8.0
GRADE = degrees(atan2(BENCH_H, RAMP_L))            # 5.7 deg = 10 %
ROAD_T = 0.15                                      # haul-road surface thickness (vehicles stand on it)


def _place(b, coll, at, yaw=0.0, socket=None, pitch=0.0, name=None):
    """Instance `coll` so that its `socket` (or its origin) lands on world point `at`, turned by yaw
    (and pitched nose-up by `pitch` degrees about its own Y axis).  Returns the instance."""
    M = xform((0, 0, 0), (0, -pitch, yaw))
    off = M @ sock(coll, socket) if socket else Vector((0, 0, 0))
    p = Vector(at) - off
    return b.add(coll, at=tuple(p), rot=(0, -pitch, yaw), name=name)


def _world(at, yaw, local):
    """World position of a local point of an instance placed at `at` with yaw."""
    return Vector(at) + xform((0, 0, 0), (0, 0, yaw)) @ Vector(local)


def _ramp_z(base_z, s):
    """Running-surface height (with road) at distance s along a ramp from its bottom."""
    return base_z + BENCH_H * max(0.0, min(1.0, s / RAMP_L)) + ROAD_T


def _j(k, salt, amp):
    """Deterministic jitter in [-amp, amp] (no RNG state)."""
    v = ((k * 7919 + salt * 104729) % 1000) / 999.0
    return (2 * v - 1) * amp


@scenario("Mine.OpenCut")
def mine_opencut(b):
    """A slice of an open-cut mine with every kind of mining machine at work.
    The pit wall steps down towards +X in three benches 13 m high (a soft-overburden rim face at 55 deg,
    hard-rock faces at 65 deg), joined by two 10 % haul-road ramps (30 m wide, windrowed, crushed-rock running
    surface) laid against the faces, BOTH climbing towards +Y: loaded floor trucks climb ramp 1 north, make one
    hairpin on the 74 m wide middle bench and climb ramp 2 north to the top-bench dump pad.
      * TOP BENCH (z 0): a V.BucketWheelExcavator cuts a crescent into the rim face (P.Scenery.Mine.Bench
        cut=...; wheel biting, luff -9) and slews its discharge boom (50 deg) onto a P.Hopper.Feed feeding a
        loaded P.Conveyor that runs along the bench outside the BWE's tail swing to the -Y edge.  Unworked face
        ahead of it to the north.  At the north end, an in-pit paddock dump: a dozed-flat old lift, rows of
        tipped P.Load.Heap loads, a V.HaulTruck tipping (body raised 45 deg) at the end of the newest row off
        the ramp-head pad, a V.Bulldozer pushing between rows, a V.Grader on the pad.
      * MIDDLE BENCH (z -13): a V.Excavator.Mining slewed 90 deg over a 777-size V.HaulTruck (bucket over the
        tray, half loaded) at a blasted muck pile with a bite dug out in front of it; the 777 heads straight
        north into ramp 2.  A V.Truck.Auger (stand-in blast-hole drill) on a P.Scenery.Mine.DrillPattern near
        the crest, with a V.Truck.Tanker (explosives MPU stand-in) and a shot-firer's V.Ute.Service at the
        drilled end of the pattern.
      * PIT FLOOR (z -26): a V.Shovel.Rope slewed over a 793 V.HaulTruck (dipper door open over the tray) at a
        blasted muck pile with a dug-out bite; a second empty 793 standing off, nose out, ready to reverse in;
        a loaded 793 climbing ramp 1 and another heading east along the floor haul road to the crusher;
        a V.Bulldozer cleaning spillage; a V.Truck.Water spraying the road.  North of the road: the in-pit
        go-line (V.Ute.Service x4, P.Scenery.Hut crib room, P.Scenery.LightTower), a dug-in P.Scenery.Mine.Sump
        at the low corner by ramp 1 with a P.Scenery.Mine.Pump and a P.Scenery.Mine.Pipe up the ramp batter;
        a 988 V.Loader.Wheel V-loading a V.DumpTruck.Articulated from a road-sheeting P.Stockpile.
        South of the road (foreground): a field service bay - a 793 with its body raised for maintenance and a
        V.Truck.Crane at it, a V.Truck.Tanker fuel truck refuelling a parked spare V.Bulldozer, a parked
        V.Dozer.Wheel.
    ORIGIN: centre of the footprint; z=0 = the TOP bench (main ground level); floor at z=-26, rim +13.
    FOOTPRINT: x -190..170 (360 m), y -150..150 (300 m); terrain underside z=-30; BWE apex ~44 m.
    Kit items: V.BucketWheelExcavator, V.Shovel.Rope, V.Excavator.Mining, V.HaulTruck (793 x6, 777),
      V.Bulldozer x3, V.Dozer.Wheel, V.Grader, V.Truck.Water, V.Truck.Auger, V.Truck.Tanker x2, V.Truck.Crane,
      V.Ute.Service x5, V.Loader.Wheel(988), V.DumpTruck.Articulated, P.Conveyor, P.Hopper.Feed, P.Stockpile,
      P.Load.Heap, P.Scenery.Ground, P.Scenery.Hut, P.Scenery.LightTower;
      mine scenery P.Scenery.Mine.Bench / Ramp / Road / Berm / DrillPattern / Sump / Pump / Pipe."""
    T = b.empty("terrain", size=5)
    V = b.empty("vehicles", size=5)
    D = b.empty("props", size=5)
    L = Y1 - Y0

    def terr(coll, at, rot=(0, 0, 0), name=None):
        return b.add(coll, at=at, rot=rot, parent=T, name=name)

    def prop(coll, at, rot=(0, 0, 0), name=None):
        return b.add(coll, at=at, rot=rot, parent=D, name=name)

    def veh(coll, at, yaw=0.0, socket=None, pitch=0.0, name=None):
        ob = _place(b, coll, at, yaw, socket, pitch, name)
        ob.parent = V
        return ob

    # ---------------------------------------------------------------- terrain: benches, floor, ramps
    BWE_AT = (-134.0, -100.0, Z_TOP)
    terr(scenery_bench(length=L, top=X_RIM_CREST - X0, height=BENCH_H, face_angle=RIM_ANGLE,
                       base=Z_RIM - Z_BASE, rough=1.2, seed=1, cut=(-128.0, -76.0, 4.5)),
         (X_RIM_CREST, 0, Z_RIM), name="bench_rim")          # BWE crescent cut at world y -130..-78
    terr(scenery_bench(length=L, top=round(X_TOP_CREST - X_TOP_BACK, 3), height=BENCH_H, face_angle=FACE_ANGLE,
                       base=Z_TOP - Z_BASE, rough=1.0, seed=2), (X_TOP_CREST, 0, Z_TOP), name="bench_top")
    terr(scenery_bench(length=L, top=round(X_MID_CREST - X_MID_BACK, 3), height=BENCH_H, face_angle=FACE_ANGLE,
                       base=Z_MID - Z_BASE, rough=1.0, seed=3), (X_MID_CREST, 0, Z_MID), name="bench_mid")

    # pit floor slab with the sump dug into it (low corner by the foot of the middle-bench wall / ramp 1)
    fw = X1 - X_FLOOR_BACK
    fx = X_FLOOR_BACK + fw / 2
    SUMP = (66.0, 124.0, 40.0, 24.0)                       # centre x, y, length (X), width (Y)
    terr(scenery_ground(length=round(fw, 3), width=L, thick=Z_FLOOR - Z_BASE, hole_l=SUMP[2], hole_w=SUMP[3],
                        hole_x=round(SUMP[0] - fx, 3), hole_y=SUMP[1]), (fx, 0, Z_FLOOR), name="pit_floor")

    # ramp 1: floor -> middle bench, climbing towards +Y against the middle-bench face (open side +X)
    r1_y0 = -5.0
    r1_x = X_FLOOR_BACK - BURY + RAMP_W / 2           # centreline
    terr(scenery_ramp(length=RAMP_L, width=RAMP_W, rise=BENCH_H, side='right', end='cut',
                      landing=Y1 - (r1_y0 + RAMP_L)), (r1_x, r1_y0, Z_FLOOR), rot=(0, 0, 90), name="ramp_floor_mid")
    # ramp 2: middle -> top bench, ALSO climbing towards +Y (foot by the excavator's loading area)
    r2_y0 = -12.0
    r2_x = X_MID_BACK - BURY + RAMP_W / 2
    terr(scenery_ramp(length=RAMP_L, width=RAMP_W, rise=BENCH_H, side='right', end='cut',
                      landing=Y1 - (r2_y0 + RAMP_L)), (r2_x, r2_y0, Z_MID), rot=(0, 0, 90), name="ramp_mid_top")
    r1_open = r1_x + RAMP_W / 2                       # open (+X) edge x of ramp 1

    # crest windrows, broken where the ramps join the benches above
    terr(scenery_berm(length=r1_y0 + RAMP_L - 6 - (Y0 + 2), ends='both', seed=4), (X_MID_CREST - 3.5, Y0 + 2, Z_MID),
         rot=(0, 0, 90), name="berm_crest_mid")       # ramp 1 joins the middle bench at y ~119..150
    r2_head = r2_y0 + RAMP_L
    terr(scenery_berm(length=r2_head - 6 - (Y0 + 2), ends='both', seed=5), (X_TOP_CREST - 3.5, Y0 + 2, Z_TOP),
         rot=(0, 0, 90), name="berm_crest_top")       # ramp 2 joins the top bench at y ~112..150

    # floor haul road from the loading area east (to the crusher, off the diorama) past the ramp foot
    road_y = r1_y0 - 14.0
    terr(scenery_road(length=X1 - X_FLOOR_BACK, width=28, berm='none'), (X_FLOOR_BACK, road_y, Z_FLOOR),
         name="road_floor")
    terr(scenery_berm(length=X1 - r1_open - 6, ends='start', seed=7), (r1_open + 6, r1_y0 + 2.4, Z_FLOOR),
         name="berm_road_floor_n")
    # top-bench dump pad: ramp-2 head west to the tipping line
    pad_y = 132.0
    pad_x0 = -122.0
    terr(scenery_road(length=X_TOP_CREST - pad_x0 + 2, width=26, berm='none'), (pad_x0, pad_y, Z_TOP),
         name="road_dump_pad")

    # ---------------------------------------------------------------- TOP BENCH: BWE + bench conveyor
    bwe = bucket_wheel_excavator(luff=-9.0, discharge_slew=50.0, discharge_luff=-5.0)
    veh(bwe, BWE_AT, yaw=180, name="bwe")
    dis = _world(BWE_AT, 180, sock(bwe, "discharge"))
    hop = hopper_feed()
    prop(hop, (dis.x, dis.y, Z_TOP), rot=(0, 0, -90), name="bwe_hopper")
    feed = _world((dis.x, dis.y, Z_TOP), -90, sock(hop, "feeder"))
    belt_len = round(feed.y - Y0 - 1.0, 1)
    prop(conveyor(length=belt_len, load=True, height=round(feed.z - Z_TOP, 2), walkway=True), tuple(feed),
         rot=(0, 0, -90), name="bench_conveyor")

    # ---------------------------------------------------------------- TOP BENCH: in-pit paddock dump
    # oldest lift dozed flat at -X; rows of tipped loads stepping towards the pad; newest row at the tipping line
    prop(load_heap(length=30.0, width=80.0, height=1.8, seed=31), (-153.0, 104.0, Z_TOP), name="dump_lift_old")
    k = 0
    # (row x, first y, heap count, height scale); the oldest row is half dozed into the lift
    rows = ((-160.0, 140.0, 6, 0.5), (-150.0, 134.0, 6, 1.0), (-140.0, 139.0, 4, 1.0), (-129.0, 126.0, 2, 1.0))
    for i, (rx, y0, cnt, hs) in enumerate(rows):
        for j in range(cnt):
            k += 1
            ln = 7.0 + 1.5 * (1 + _j(k, 2, 1.0))
            h = (2.2 + 0.6 * (1 + _j(k, 3, 1.0))) * hs
            prop(load_heap(length=ln, width=6.8 + _j(k, 4, 0.6), height=h, seed=k),
                 (rx + _j(k, 5, 2.0), y0 - 11.0 * j + _j(k, 1, 2.0), Z_TOP - (0.5 if hs < 1 else 0.0)),
                 rot=(0, 0, 90 + _j(k, 6, 25.0)), name=f"dump_heap_{k:02d}")
    # the newest load, just tipped at the end of the newest row
    tip = haul_truck(tilt=45.0)
    tip_at = (-129.0 + 3.6 + 6.9, 138.0, Z_TOP + ROAD_T)
    veh(tip, tip_at, yaw=0.0, name="truck_tipping")
    tail = _world(tip_at, 0.0, sock(tip, "tail"))
    prop(load_heap(length=8.0, width=7.0, height=3.0, seed=40), (tail.x - 3.6, tail.y, Z_TOP), rot=(0, 0, 90),
         name="dump_heap_fresh")
    # dozer spreading the end of the middle row into the lift
    veh(bulldozer(blade_lift=0.2), (-140.0, 92.0, Z_TOP), yaw=-110, name="dozer_dump")
    prop(load_heap(length=5.0, width=6.0, height=1.5, seed=41), (-142.2, 85.5, Z_TOP), rot=(0, 0, -20),
         name="dump_heap_dozing")
    prop(scenery_light_tower(deployed=False), (-112.0, 114.0, Z_TOP), rot=(0, 0, 160), name="light_dump")
    veh(grader(blade_angle=30.0), (-96.0, pad_y - 7.0, Z_TOP + ROAD_T), yaw=180, name="grader")

    # ---------------------------------------------------------------- MIDDLE BENCH: excavator + 777
    ex = excavator_mining(boom_angle=45.0, stick_angle=-75.0, bucket_angle=-10.0, slew=-90.0)
    ex_at = (X_MID_BACK + 15.5, -112.0, Z_MID)
    veh(ex, ex_at, yaw=180, name="excavator")
    tipw = _world(ex_at, 180, (sock(ex, "tip") + sock(ex, "bucket_pin")) / 2)
    t777 = haul_truck(size="777", load=0.5)
    veh(t777, (tipw.x, tipw.y, Z_MID + sock(t777, "load").z), yaw=90, socket="load", name="truck_777_loading")
    # blasted muck against the top-bench toe, with the bite the excavator is digging (y -120..-104)
    prop(load_heap(length=17.0, width=32.0, height=5.0, seed=12), (X_MID_BACK + 5.0, -134.0, Z_MID),
         name="muck_mid_a")
    prop(load_heap(length=15.0, width=22.0, height=4.6, seed=13), (X_MID_BACK + 4.5, -91.0, Z_MID),
         name="muck_mid_b")
    prop(load_heap(length=9.0, width=18.0, height=3.2, seed=14), (X_MID_BACK + 3.5, -112.0, Z_MID),
         name="muck_mid_bite")

    # blast-hole drilling near the middle-bench crest, explosives truck at the drilled end
    pat = scenery_drill_pattern(rows=4, cols=8, burden=7.0, spacing=8.0, drilled=19)
    pat_at = (X_MID_CREST - 22, -52.0, Z_MID)
    prop(pat, pat_at, name="drill_pattern")
    nxt = Vector(pat_at) + sock(pat, "next")
    veh(truck_auger(depth=2.5), (nxt.x, nxt.y, Z_MID), yaw=90, socket="drill", name="drill_rig")
    first = Vector(pat_at) + sock(pat, "first")
    veh(truck_tanker(length=5.0, d=2.0), (first.x - 7.5, first.y + 12.0, Z_MID), yaw=90, name="mpu_truck")
    veh(ute_service(crew=True), (first.x - 7.5, first.y + 24.0, Z_MID), yaw=95, name="ute_shotfirer")
    prop(scenery_light_tower(deployed=False), (X_MID_BACK + 30, -138, Z_MID), rot=(0, 0, 160), name="light_mid")

    # ---------------------------------------------------------------- PIT FLOOR: rope shovel loading
    sh = shovel_rope(handle_angle=5.0, crowd=0.6, slew=-80.0, door=40.0)
    sh_at = (X_FLOOR_BACK + 36, -88.0, Z_FLOOR)
    veh(sh, sh_at, yaw=180, name="shovel")
    dip = _world(sh_at, 180, (sock(sh, "dipper") + sock(sh, "tip")) / 2)
    t793 = haul_truck(load=0.6)
    veh(t793, (dip.x, dip.y, Z_FLOOR + sock(t793, "load").z), yaw=8, socket="load", name="truck_loading")
    # blasted muck pile against the middle-bench face; the shovel has dug a bite in front of it (y -100..-76)
    prop(load_heap(length=28.0, width=40.0, height=9.0, seed=21), (X_FLOOR_BACK + 12, -122.0, Z_FLOOR),
         name="muck_floor_a")
    prop(load_heap(length=26.0, width=26.0, height=8.0, seed=23), (X_FLOOR_BACK + 11, -63.0, Z_FLOOR),
         name="muck_floor_b")
    prop(load_heap(length=14.0, width=26.0, height=6.0, seed=24), (X_FLOOR_BACK + 6, -88.0, Z_FLOOR),
         name="muck_floor_bite")
    veh(haul_truck(), (dip.x + 22, dip.y + 30, Z_FLOOR), yaw=15, name="truck_standoff")
    # spillage being cleaned up by the dozer
    prop(load_heap(length=5.0, width=6.0, height=1.4, seed=22), (X_FLOOR_BACK + 62, -118, Z_FLOOR),
         name="spill")
    veh(bulldozer(blade_lift=0.0), (X_FLOOR_BACK + 62 + 9.5, -118 + 3.0, Z_FLOOR), yaw=162, name="dozer_floor")
    prop(scenery_light_tower(deployed=False), (X_FLOOR_BACK + 70, -140, Z_FLOOR), rot=(0, 0, 150), name="light_shovel")

    # loaded truck climbing ramp 1
    s = 62.0
    veh(haul_truck(load=1.0), (r1_x + 1.5, r1_y0 + s, _ramp_z(Z_FLOOR, s)), yaw=90, pitch=GRADE,
        name="truck_ramp")
    # loaded truck heading east along the floor road to the crusher
    veh(haul_truck(load=1.0), (148, road_y + 6, Z_FLOOR + ROAD_T), yaw=0, name="truck_to_crusher")
    # water cart on the floor road
    veh(truck_water(spray=True), (100, road_y - 6, Z_FLOOR + ROAD_T), yaw=180, name="water_cart")

    # ---------------------------------------------------------------- PIT FLOOR north: go-line, sump, sheeting
    gl_x, gl_y = 70.0, 34.0
    terr(scenery_berm(length=24, height=1.2, width=3.0, ends='both', seed=9), (gl_x - 2, gl_y + 4.5, Z_FLOOR),
         name="berm_goline")
    for i in range(4):
        veh(ute_service(crew=(i % 2 == 1)), (gl_x + 1 + i * 5.0, gl_y, Z_FLOOR), yaw=90, name=f"ute_{i + 1}")
    prop(scenery_hut(), (gl_x + 10, gl_y - 14, Z_FLOOR), rot=(0, 0, 180), name="crib_hut")
    prop(scenery_light_tower(deployed=False), (gl_x - 8, gl_y - 6, Z_FLOOR), rot=(0, 0, 30), name="light_goline")

    sx, sy, sl, sw = SUMP
    sump = scenery_sump(length=sl, width=sw, depth=3.5, water=2.0, bund='py', seed=2)
    prop(sump, (sx, sy, Z_FLOOR), name="sump")
    pump_at = (sx - sl / 2 - 4.0, sy - 4.0, Z_FLOOR)
    pump = scenery_pump()
    prop(pump, pump_at, name="sump_pump")                  # pump end (+X) towards the sump
    suc = _world(pump_at, 0, sock(pump, "suction"))
    wat = Vector((sx, sy, Z_FLOOR)) + sock(sump, "suction")
    wat = Vector((sx - sl / 2 + 6.0, suc.y, wat.z))
    prop(scenery_pipe(points=(tuple(suc), (sx - sl / 2 + 1.0, suc.y, Z_FLOOR + 0.25), tuple(wat)), d=0.3,
                      flanges=0), (0, 0, 0), name="sump_suction")
    # discharge main: from the pump, west to the toe of the ramp-1 batter, then up the batter (mid-height)
    # and north along it out of the diorama to the surface tanks
    dsc = _world(pump_at, 0, sock(pump, "discharge"))
    d = 0.45

    def batter_pt(y, f=0.5):
        h = BENCH_H * max(0.0, min(1.0, (y - r1_y0) / RAMP_L))
        return (round(r1_open + h * f, 2), y, round(Z_FLOOR + h * (1 - f) + d / 2 + 0.05, 2))
    ty = dsc.y - 6.0
    toe_x = r1_open + BENCH_H * min(1.0, (ty - r1_y0) / RAMP_L)
    pipe_pts = (tuple(round(c, 2) for c in dsc), (round(dsc.x, 2), round(dsc.y, 2), Z_FLOOR + d / 2),
                (round(dsc.x - 1.0, 2), round(ty, 2), Z_FLOOR + d / 2), (round(toe_x + 0.6, 2), round(ty, 2),
                                                                        Z_FLOOR + d / 2),
                batter_pt(ty + 6.0), batter_pt(r1_y0 + RAMP_L), batter_pt(Y1 - 0.5))
    prop(scenery_pipe(points=pipe_pts, d=d), (0, 0, 0), name="dewatering_main")

    # road-sheeting gravel stockpile: 988 V-loading an articulated dump truck parked parallel to the pile
    sp_at = Vector((128.0, 84.0, Z_FLOOR))
    prop(stockpile(length=34.0, height=7.0), tuple(sp_at), name="stockpile_sheeting")
    adt = dump_truck_articulated(load=0.6)
    adt_load = Vector((sp_at.x + 2.0, sp_at.y + 9.3 + 15.0, Z_FLOOR + sock(adt, "load").z))
    veh(adt, tuple(adt_load), yaw=0, socket="load", name="adt_loading")
    ld = loader_wheel(size="988", lift=1.0, tilt=-40.0)
    ld_yaw = 55.0
    bk = sock(ld, "bucket")
    ld_at = _world((adt_load.x, adt_load.y - 0.6, Z_FLOOR), ld_yaw, -Vector((bk.x, bk.y, 0)))
    veh(ld, tuple(ld_at), yaw=ld_yaw, name="loader")

    # ---------------------------------------------------------------- PIT FLOOR south: field service bay
    bay = (128.0, -82.0)
    terr(scenery_road(length=50.0, width=44.0, berm='none', ruts=False), (bay[0] - 28.0, bay[1] - 6.0, Z_FLOOR),
         name="service_pad")
    terr(scenery_berm(length=44.0, ends='both', seed=10), (bay[0] - 30.5, bay[1] - 28.0, Z_FLOOR), rot=(0, 0, 90),
         name="berm_service_w")
    svc = haul_truck(tilt=55.0)
    veh(svc, (bay[0] - 8.0, bay[1] + 4.0, Z_FLOOR + ROAD_T), yaw=-90, name="truck_service")
    veh(truck_crane(pose='work', slew=-90.0), (bay[0] + 1.0, bay[1] + 2.0, Z_FLOOR + ROAD_T), yaw=-90,
        name="service_crane")
    veh(bulldozer(blade_lift=0.0), (bay[0] - 14.0, bay[1] - 18.0, Z_FLOOR + ROAD_T), yaw=-90, name="dozer_parked")
    veh(truck_tanker(), (bay[0] - 5.0, bay[1] - 18.0, Z_FLOOR + ROAD_T), yaw=-90, name="fuel_truck")
    veh(dozer_wheel(size='834'), (bay[0] + 9.0, bay[1] - 18.0, Z_FLOOR + ROAD_T), yaw=-90, name="wheeldozer_parked")
    prop(scenery_light_tower(deployed=False), (bay[0] + 14.0, bay[1] + 10.0, Z_FLOOR + ROAD_T), rot=(0, 0, -60),
         name="light_bay")
