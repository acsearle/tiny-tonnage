"""S.Site.Earthmoving -- general transport + earthmoving diorama.

A highway / industrial-estate construction site beside a finished two-lane highway.
"""
from math import sin, cos, radians, atan2, degrees, hypot
from mvk.core import scenario, sock, STD

from mvk.parts.scenery_site import (scenery_ground, scenery_earthwork, scenery_road, scenery_trench, scenery_culvert,
                                    scenery_fence, scenery_barrier, scenery_fuel_tank, scenery_hut,
                                    scenery_light_tower, scenery_pond, scenery_pile_row, ROAD_Z, TRACK_Z)
from mvk.parts.bulk import stockpile
from mvk.parts.scenery_plant import scenery_welder
from mvk.parts.bodies import load_heap
from mvk.parts.road import load_pipes, load_lumber
from mvk.parts.containers import container_iso
from mvk.parts.structures import stairs
from mvk.parts.special import load_bridge_beam
from mvk.vehicles.road import truck_articulated, truck_box, truck_dump, truck_road_train, truck_mixer, truck_tanker
from mvk.vehicles.light import van, pickup, ute_service, spmt
from mvk.vehicles.special import truck_water, truck_lowbed, truck_crane, truck_auger
from mvk.vehicles.crawler import excavator_tracked, bulldozer
from mvk.vehicles.mining import dump_truck_articulated, grader, loader_wheel, dozer_wheel


def _w(at, yaw, local):
    """World point of `local` (item space) for an instance placed at `at` with heading `yaw` (deg)."""
    c, s = cos(radians(yaw)), sin(radians(yaw))
    x, y, z = local
    return (at[0] + c * x - s * y, at[1] + s * x + c * y, at[2] + z)


# ---- layout constants (metres, scenario space; +X east, +Y north; camera sees from the north-east) ----
SITE_L, SITE_W = 260.0, 180.0
HWY_Y = 78.0                       # highway centre line
BOUNDARY_Y = 68.0                  # site boundary fence (south verge of the highway)
ACCESS_X = 60.0                    # site access road centre (runs N-S from the highway)
HAUL_Y = 10.0                      # internal haul road centre (runs E-W)
LINK_X = -70.0                     # haul link road centre (runs N-S, haul road -> cut / embankment ramp)
EMB_Y, EMB_X0, EMB_X1 = -38.0, -55.0, 40.0      # embankment centre line and top-end x
EMB_H, EMB_W = 1.8, 16.0
TRENCH_Y, TRENCH_X, TRENCH_L, TRENCH_W, TRENCH_D, TRENCH_B = 40.0, -15.0, 40.0, 2.0, 2.4, 0.3
CMP_X0, CMP_X1, CMP_Y0, CMP_Y1 = 72.0, 124.0, 22.0, 64.0       # site compound fence
PAD_X, PAD_Y, PAD_L, PAD_W = 98.0, -60.0, 54.0, 36.0          # laydown hardstand
LOT_X, LOT_Y, LOT_L, LOT_W, LOT_H = 0.0, -72.0, 70.0, 22.0, 1.0   # industrial lot building pad
LOT_RAMP = 8.0                     # ramp run at the pad's east end (toe at LOT_X + LOT_L/2 + LOT_RAMP)
LOT_SPUR_Y = LOT_Y + 4.0           # spur from the access road up the ramp
CMP_GATE_Y = 35.0                  # compound gate (west fence) centre
LOADER_X = -100.0                  # stockpile loading bay on the haul road (dump-truck tray centre)


@scenario("Site.Earthmoving")
def site_earthmoving(b, traffic=True, fences=True):
    """Highway / industrial-estate construction site, about 260 x 180 m, beside a finished two-lane highway.

    WHAT IT SHOWS (west = -X at the back-left of the iso view, north = +Y towards the viewer):
      * north edge: a sealed two-lane highway (P.Scenery.Road) with general traffic - articulated trucks
        (container, box and tank trailers), a 2-trailer road train, a rigid box truck, a van and a pickup -
        behind a temporary site boundary fence with a gate where the unsealed site access road joins.
        Stripped topsoil is stored in low windrows along the boundary.
      * west: a hill being cut in two benches (P.Scenery.Earthwork).  A tracked excavator at the foot of the
        face is slewed 90 deg with its bucket over the tray of an articulated dump truck; a second ADT waits
        its turn and a mobile lighting tower stands by.  Only the +X face is steep and rock-toned (fresh cut); the
        other flanks are long natural slopes.  A big ripper dozer breaks rock on the lower bench.
      * centre-south: the road embankment being built (P.Scenery.Earthwork, 2:1 batters, access ramp at the
        west end).  The finished western part carries a crushed-rock basecourse being trimmed by a grader
        while a loaded ADT runs east; at the advancing east face an ADT tips (body raised) beside fresh dumped
        heaps (one spilled over the edge to the toe) while a D6 bulldozer spreads them.  A water cart sprays the
        haul link road.  Beyond the embankment end, the bridge abutment: a concrete working platform with a row
        of bored piles (P.Scenery.PileRow: two cast with starter bars, two open), an auger truck boring the
        last one and a mixer truck pouring the open bore from alongside.
      * centre: the plant ready line (parked nose-out, a fuel tanker refuelling the spare excavator); a laden
        ADT runs east on the haul road to the lot.
      * south: an industrial-lot building pad (haul ramp at its east end, spur from the access road) where a
        rigid dump truck tips at the advancing west front and a wheel dozer spreads, and an earth-bunded
        sediment pond (P.Scenery.Pond).
      * north-west: aggregate and sand stockpiles (P.Stockpile): a 966 wheel loader with raised bucket loads a
        rigid dump truck in a loading bay (opening in the haul-road windrow); a tipper semi delivers sand.
      * centre-north: a shored stormwater trench (P.Scenery.Trench in a hole in the ground): an excavator digs
        the open end, culvert units are laid in the bedding behind the shields, a crane truck on outriggers
        lowers a slung culvert unit (P.Scenery.Culvert); spoil bank, culvert stock, steel pipes
        (P.Load.Pipes), jersey barriers.
      * north-east: the fenced site compound - two-high container site offices (stacked corner on corner) with a
        stair, a crib hut, a
        bunded fuel tank, a lighting tower, service utes and a pickup parked, a spare excavator, and a
        low-loader that has delivered a D6 dozer.  A loaded dump truck leaves along the access road.
      * south-east: a concrete laydown hardstand with an SPMT pair ('split') carrying a 30 m bridge girder,
        a stored girder, steel pipes and an articulated flatbed delivering more pipes.

    ORIGIN: centre of the 260 x 180 m ground slab, z=0 = natural ground level.  Footprint x +-130, y +-90.
    Parameters: traffic (highway vehicles), fences (boundary + compound fences).

    KIT ITEMS USED (vehicle parameters as placed):
      V.Truck.Articulated(trailer container / box / tank / tipper tilt=40 / flatbed load=pipes), V.Truck.Tanker,
      V.Truck.RoadTrain(trailers=2), V.Truck.Box, V.Van, V.Pickup, V.Ute.Service (x3, one crew/toolboxes),
      V.Excavator.Tracked (loading: slew=-90 boom 62 stick -118 bucket -120; trenching: boom 0 stick -60
      bucket -100; parked: boom 2 stick -150 bucket -150, bucket resting on the ground),
      V.DumpTruck.Articulated (load=0.6 loading, load=1 hauling x2, tilt=50 tipping, empty waiting), V.Truck.Dump (load=0.4 being loaded, load=0.8 leaving, tilt=45 tipping), V.Bulldozer (D6
      config, spreading and on the low-loader; default D10 ripper=1 ripping), V.Dozer.Wheel, V.Grader(blade_angle=30, lift=0.05),
      V.Loader.Wheel(size='966', lift=1, tilt=-30), V.Truck.Water(spray=True), V.Truck.Lowbed(length=16,
      well=7), V.Truck.Crane(pose='work', slew=-90, reach=10), V.SPMT(lines=4, modules=2, layout='split',
      load='bridge_beam'), V.Truck.Auger, V.Truck.Mixer;
      P.Stockpile, P.Load.Heap, P.Load.Pipes, P.Load.BridgeBeam, P.Container.ISO, P.Stairs,
      P.Scenery.Ground / Earthwork (mat_px cut face) / Road (windrow gaps) / Trench / Culvert / Fence /
      Barrier / FuelTank / Hut / Pond / LightTower / PileRow.
    Objects are grouped under parent empties (all at the origin): zone.ground, zone.highway (sealed road,
    traffic, boundary fence, topsoil windrows), zone.roads (unsealed site roads and spurs), zone.cut,
    zone.embankment (incl. the abutment), zone.ready_line, zone.lot, zone.stockpile, zone.trench,
    zone.compound, zone.laydown."""

    def zone(name):
        return b.empty(f"zone.{name}", size=2.0)

    def put(coll, at, yaw=0.0, name=None, parent=None):
        return b.add(coll, at=at, rot=(0, 0, yaw), name=name, parent=parent)

    def track(name, x0, y0, x1, y1, parent, lane_w=4.5, gaps=()):
        """Unsealed site road from (x0, y0) to (x1, y1) (axis-aligned or diagonal).  gaps: windrow openings
        as (s0, s1, side) with s = distance from (x0, y0) along the road and side +1 = left of the direction
        of travel, -1 = right, 0 = both."""
        L = round(hypot(x1 - x0, y1 - y0), 2)
        g = tuple((round(a - L / 2, 1), round(c - L / 2, 1), sd) for (a, c, sd) in gaps)
        put(scenery_road(length=L, sealed=False, lane_w=lane_w, shoulder=0.0, gaps=g),
            ((x0 + x1) / 2, (y0 + y1) / 2, 0), degrees(atan2(y1 - y0, x1 - x0)), name, parent)

    # D6-size bulldozer configuration (V.Bulldozer defaults are a D10/D11)
    EXC_PARKED = dict(boom_angle=2, stick_angle=-150, bucket_angle=-150)    # bucket resting on the ground
    D6 = dict(length=3.7, track_h=1.15, track_w=0.56, gauge=1.9, blade_w=3.3, blade_h=1.3, blade='SU', ripper=0)

    # ------------------------------------------------------------------ ground, roads, boundary
    zg = zone("ground")
    hole_w = TRENCH_W + 2 * TRENCH_B
    put(scenery_ground(length=SITE_L, width=SITE_W, hole_l=TRENCH_L, hole_w=hole_w, hole_x=TRENCH_X, hole_y=TRENCH_Y),
        (0, 0, 0), name="ground", parent=zg)

    zh = zone("highway")
    hwy = scenery_road(length=SITE_L)
    put(hwy, (0, HWY_Y, 0), name="highway", parent=zh)
    lane_e = HWY_Y + sock(hwy, "lane_1").y      # eastbound (+X) lane: right-hand traffic
    lane_w = HWY_Y + sock(hwy, "lane_2").y      # westbound lane
    # unsealed site roads (zone.roads); windrows are opened at every junction and at the loader bay
    zr = zone("roads")
    acc0 = HWY_Y - 5.0                           # access road runs south from the highway: s = acc0 - y
    hw = 5.3                                      # half width of a 2 x 4.5 m track incl. windrow
    track("access_road", ACCESS_X, acc0, ACCESS_X, LOT_SPUR_Y - 6.0, zr,
          gaps=((acc0 - HAUL_Y - hw, acc0 - HAUL_Y + hw, -1),          # haul road (west side)
                (acc0 - CMP_GATE_Y - 4.8, acc0 - CMP_GATE_Y + 4.8, 1),  # compound spur (east)
                (acc0 - PAD_Y - hw, acc0 - PAD_Y + hw, 1),              # laydown spur (east)
                (acc0 - LOT_SPUR_Y - hw, acc0 - LOT_SPUR_Y + hw, -1)))  # lot spur (west)
    hx0 = -122.0                                  # haul road runs east: s = x - hx0
    track("haul_road", hx0, HAUL_Y, ACCESS_X - hw, HAUL_Y, zr,
          gaps=((LOADER_X - 6.0 - hx0, LOADER_X + 6.0 - hx0, 1),        # stockpile loading bay (north)
                (LINK_X - hw - hx0, LINK_X + hw - hx0, -1)))           # haul link (south)
    track("haul_link", LINK_X, HAUL_Y - hw, LINK_X, EMB_Y + 6.0, zr)
    track("pad_spur", ACCESS_X + hw, PAD_Y, PAD_X - PAD_L / 2, PAD_Y, zr)
    if traffic:
        z = ROAD_Z
        put(truck_articulated(trailer='container'), (-92, lane_e, z), 0, "traffic.container_semi", zh)
        put(van(), (-55, lane_e, z), 0, "traffic.van", zh)
        put(truck_road_train(trailers=2), (8, lane_e, z), 0, "traffic.road_train", zh)
        put(truck_box(), (105, lane_e, z), 0, "traffic.box_truck", zh)
        put(truck_articulated(trailer='box'), (-72, lane_w, z), 180, "traffic.box_semi", zh)
        put(pickup(), (40, lane_w, z), 180, "traffic.pickup", zh)
        put(truck_articulated(trailer='tank'), (-25, lane_w, z), 180, "traffic.tank_semi", zh)
    if fences:
        gate = 7.0
        x0 = -SITE_L / 2 + 1
        put(scenery_fence(length=(ACCESS_X - gate) - x0), (x0, BOUNDARY_Y, 0), 0, "fence.boundary_w", zh)
        put(scenery_fence(length=(SITE_L / 2 - 1) - (ACCESS_X + gate)), (ACCESS_X + gate, BOUNDARY_Y, 0), 0,
            "fence.boundary_e", zh)
    put(load_heap(length=44.0, width=8.0, height=2.4, seed=21), (-62.0, 59.0, 0), 0, "topsoil_windrow_w", zh)
    put(load_heap(length=36.0, width=8.0, height=2.4, seed=22), (20.0, 59.0, 0), 0, "topsoil_windrow_e", zh)

    # ------------------------------------------------------------------ cut hill + excavator loading
    zc = zone("cut")
    # natural hill with long 1:3 flanks; only the +X side is the steep, freshly cut (rock-toned) face
    lo_c, lo_l, lo_w, lo_h = (-106.0, -56.0), 24.0, 44.0, 4.0
    put(scenery_earthwork(length=lo_l, width=lo_w, height=lo_h, run=12.0, end_run=12.0, end_run_px=2.5,
                          mat_px="cargo"), (lo_c[0], lo_c[1], 0), 0, "cut_bench_lower", zc)
    up_x = lo_c[0] - lo_l / 2 + 3.0 + 5.0        # upper bench: 10 m top, -X flank inside the lower top
    put(scenery_earthwork(length=10.0, width=26.0, height=4.0, run=6.0, end_run=3.0, end_run_px=2.5, crest=0.5,
                          mat_px="cargo"), (up_x, lo_c[1] - 2.0, lo_h), 0, "cut_bench_upper", zc)
    face_x = lo_c[0] + lo_l / 2 + 2.5           # toe of the +X cut face
    # a big dozer rips the rock on the lower bench in front of the upper face
    put(bulldozer(ripper=1, blade_lift=0.3), (lo_c[0] + lo_l / 2 - 4.5, lo_c[1] - 8.0, lo_h), -90, "dozer_ripping",
        zc)
    exc_at = (face_x + 6.0, -45.0, 0.0)
    exc = excavator_tracked(slew=-90, boom_angle=62, stick_angle=-118, bucket_angle=-120)
    put(exc, exc_at, 180, "excavator_loading", zc)
    pin = _w(exc_at, 180, sock(exc, "bucket_pin"))
    adt = dump_truck_articulated(load=0.6)
    adt_at = (pin[0] - sock(adt, "load").x, pin[1] + 0.2, 0.0)        # tray centre under the bucket
    put(adt, adt_at, 0, "adt_loading", zc)
    put(dump_truck_articulated(), (LINK_X - 2.25, -20.0, TRACK_Z), -90, "adt_waiting", zc)
    put(load_heap(length=6.0, width=4.0, height=1.3, seed=2), (face_x + 1.2, -51.0, 0), 90, "face_spill", zc)
    put(load_heap(length=8.0, width=4.5, height=1.6, seed=3), (face_x + 1.0, -62.0, 0), 90, "face_spill_2", zc)
    put(scenery_light_tower(yaw=200), (face_x + 4.0, -33.0, 0), 0, "light_tower_cut", zc)

    # ------------------------------------------------------------------ embankment
    ze = zone("embankment")
    run = 2 * EMB_H
    emb_l = EMB_X1 - EMB_X0
    put(scenery_earthwork(length=emb_l, width=EMB_W, height=EMB_H, run=run, end_run=14.0, end_run_px=run),
        ((EMB_X0 + EMB_X1) / 2, EMB_Y, 0.0), 0, "embankment", ze)
    top = EMB_H
    bc_x0, bc_x1 = EMB_X0 + 2.0, 2.0            # crushed-rock basecourse on the finished western part
    put(scenery_earthwork(length=bc_x1 - bc_x0, width=EMB_W - 1.0, height=0.15, run=0.3, mat="cargo"),
        ((bc_x0 + bc_x1) / 2, EMB_Y, top), 0, "basecourse", ze)
    zb = top + 0.15
    put(grader(blade_angle=30, lift=0.05), (-14.0, EMB_Y - 3.0, zb), 180, "grader", ze)
    put(dump_truck_articulated(load=1.0), (-36.0, EMB_Y + 3.5, zb), 0, "adt_hauling", ze)
    # fill face (east end): ADT tipping, fresh heaps, dozer spreading
    tip_at = (EMB_X1 - 11.0, EMB_Y - 3.5, top)
    adt_tip = dump_truck_articulated(tilt=50, load=0.0)
    put(adt_tip, tip_at, 180, "adt_tipping", ze)
    tail = _w(tip_at, 180, sock(adt_tip, "tail"))
    put(load_heap(length=5.5, width=4.0, height=1.6, seed=5), (min(tail[0] + 2.6, EMB_X1 - 5.5 / 2 - 0.2), tail[1], top),
        0, "heap_fresh", ze)
    put(load_heap(length=5.0, width=4.0, height=1.2, seed=6), (EMB_X1 + 2.6, EMB_Y - 3.5, 0), 90, "heap_toe", ze)
    put(load_heap(length=6.0, width=4.5, height=1.4, seed=7), (EMB_X1 - 3.0, EMB_Y + 4.5, top), 90, "heap_2", ze)
    put(load_heap(length=9.0, width=3.5, height=0.6, seed=9), (EMB_X1 - 15.0, EMB_Y + 4.5, top), 0, "heap_spread",
        ze)
    put(bulldozer(**D6), (EMB_X1 - 9.5, EMB_Y + 4.5, top), 0, "dozer_spreading", ze)
    put(truck_water(spray=True), (LINK_X + 2.25, -3.0, TRACK_Z), 90, "water_cart", ze)
    # bridge abutment at the east end of the embankment: a concrete working platform, a row of bored piles
    # (two concreted with starter bars, two open); the auger truck bores the next one, a mixer pours.
    ab_x0, ab_x1, ab_y0, ab_y1 = 44.8, 54.0, -49.5, -26.0
    put(scenery_earthwork(length=ab_x1 - ab_x0 - 0.4, width=ab_y1 - ab_y0 - 0.4, height=0.2, run=0.2, mat="concrete"),
        ((ab_x0 + ab_x1) / 2, (ab_y0 + ab_y1) / 2, 0), 0, "abutment_platform", ze)
    pz = 0.2
    piles = scenery_pile_row(n=4, spacing=3.2, cast=2)
    p0 = (51.0, EMB_Y - 8.0, pz)                  # pile_1 at the south end, row runs +Y
    put(piles, p0, 90, "abutment_piles", ze)
    aug = truck_auger()                           # drilling pile_4, truck standing north of it (drill at rear)
    p4 = _w(p0, 90, sock(piles, "pile_4"))
    put(aug, (p4[0], p4[1] - sock(aug, "drill").x, pz), 90, "auger_truck", ze)
    put(load_heap(length=3.0, width=2.5, height=0.8, seed=41), (ab_x0 + 2.0, p4[1] + 4.0, pz), 0, "bore_spoil", ze)
    mx = truck_mixer()                            # pouring pile_3 from alongside, chute swung over the bore
    p3 = _w(p0, 90, sock(piles, "next"))
    ch = sock(mx, "chute")
    put(mx, (p3[0] - 2.6, p3[1] + ch.x, pz), -90, "mixer_truck", ze)

    # ------------------------------------------------------------------ plant ready line (parked, nose out)
    zp = zone("ready_line")
    ready = ((excavator_tracked(**EXC_PARKED), "excavator_spare", 8.0),
             (loader_wheel(size='988'), "loader_988", 7.0),
             (grader(blade_angle=0), "grader_spare", 6.0),
             (truck_dump(load=0.0), "dump_spare_1", 4.5),
             (truck_dump(load=0.0), "dump_spare_2", 4.5),
             (dump_truck_articulated(), "adt_spare", 6.0))
    x = -22.0
    for veh, nm, w in ready:
        x += w / 2
        put(veh, (x, -12.0, 0.0), 90, nm, zp)
        if nm == "excavator_spare":                # fuel truck refuelling the excavator
            put(truck_tanker(), (x + 4.0, -1.6, 0.0), 180, "fuel_truck", zp)
        x += w / 2 + 1.5
    put(scenery_light_tower(yaw=-60), (x + 3.0, -8.0, 0), -90, "light_tower_ready", zp)
    # a laden ADT heading east along the haul road (right-hand side) towards the lot pad
    put(dump_truck_articulated(load=1.0), (-30.0, HAUL_Y - 2.25, TRACK_Z), 0, "adt_to_lot", zp)

    # ------------------------------------------------------------------ industrial lot pad + pond
    zl = zone("lot")
    # pad with a haul ramp at its east end, reached by a spur off the access road
    put(scenery_earthwork(length=LOT_L, width=LOT_W, height=LOT_H, run=2.0, end_run_px=LOT_RAMP), (LOT_X, LOT_Y, 0), 0,
        "lot_pad", zl)
    track("lot_spur", LOT_X + LOT_L / 2 + LOT_RAMP, LOT_SPUR_Y, ACCESS_X - 5.3, LOT_SPUR_Y, zr)
    lt = LOT_H
    # the fill front advances west: a rigid dump truck (turned round, backing west) tips at the front,
    # older heaps behind it are being spread eastwards by a wheel dozer
    td_tip = truck_dump(tilt=45, load=0.0)
    tdt_at = (LOT_X - 20.0, LOT_SPUR_Y, lt)
    put(td_tip, tdt_at, 0, "dump_tipping", zl)
    tl = _w(tdt_at, 0, sock(td_tip, "rear"))
    put(load_heap(length=4.5, width=3.5, height=1.3, seed=13), (tl[0] - 2.2, tl[1], lt), 0, "lot_heap_fresh", zl)
    for i, (x, y) in enumerate(((LOT_X - 27.0, LOT_Y - 5.0), (LOT_X - 18.0, LOT_Y - 5.5), (LOT_X - 9.0, LOT_Y + 5.0))):
        put(load_heap(length=5.0, width=4.0, height=1.2, seed=30 + i), (x, y, lt), 0, f"lot_heap_{i + 1}", zl)
    put(load_heap(length=14.0, width=5.0, height=0.5, seed=34), (LOT_X - 5.0, LOT_Y - 5.0, lt), 0, "lot_spread", zl)
    put(dozer_wheel(), (LOT_X - 9.0, LOT_Y - 5.0, lt), 0, "wheel_dozer", zl)
    put(ute_service(), (LOT_X + 22.0, LOT_Y - 6.0, lt), 160, "ute_survey", zl)
    put(scenery_pond(length=24.0, width=18.0), (-56.0, -75.0, 0), 0, "sediment_pond", zl)

    # ------------------------------------------------------------------ stockpiles + loader
    zs = zone("stockpile")
    put(stockpile(length=24.0, height=6.0), (-106.0, 32.0, 0.0), 0, "aggregate", zs)
    sand_at = (-114.0, 50.0, 0.0)
    put(stockpile(length=14.0, height=4.5), sand_at, 0, "sand", zs)
    td = truck_dump(load=0.4)
    tray_x = -100.0
    trk_at = (tray_x - sock(td, "load").x * -1.0, HAUL_Y + 2.25, TRACK_Z)      # heading -X
    put(td, trk_at, 180, "dump_loading", zs)
    tray = _w(trk_at, 180, sock(td, "load"))
    ldr = loader_wheel(size='966', lift=1.0, tilt=-30)
    bk = sock(ldr, "bucket")
    put(ldr, (tray[0] + 0.8, tray[1] + bk.x + 0.4, 0.0), -90, "loader", zs)
    tip_semi = truck_articulated(trailer='tipper', tilt=40)
    ts_at = (sand_at[0] + 7.0 + 2.5 + 6.8, sand_at[1] + 1.0, 0.0)
    put(tip_semi, ts_at, 0, "tipper_semi", zs)
    put(load_heap(length=4.0, width=3.5, height=1.4, seed=17), (ts_at[0] - 8.3, ts_at[1], 0), 0, "sand_drop", zs)

    # ------------------------------------------------------------------ trench
    zt = zone("trench")
    put(scenery_trench(length=TRENCH_L, width=TRENCH_W, depth=TRENCH_D, batter=TRENCH_B, shields=2),
        (TRENCH_X, TRENCH_Y, 0), 0, "trench", zt)
    floor_z = -TRENCH_D + 0.15
    x_w, x_e = TRENCH_X - TRENCH_L / 2, TRENCH_X + TRENCH_L / 2
    cul = scenery_culvert()
    for i in range(6):                           # laid culvert run in the western part of the trench
        put(cul, (x_w + 1.4 + i * 2.44, TRENCH_Y, floor_z), 0, f"culvert_laid_{i + 1}", zt)
    put(load_heap(length=TRENCH_L - 4.0, width=5.0, height=1.6, seed=11), (TRENCH_X - 2.0, TRENCH_Y - 5.0, 0), 0,
        "spoil", zt)
    # excavator digging the open east end
    tx = excavator_tracked(boom_angle=0, stick_angle=-60, bucket_angle=-100)
    put(tx, (x_e - 1.6 + sock(tx, "bucket_pin").x, TRENCH_Y + 0.2, 0), 180, "excavator_trenching", zt)
    # crane truck on the north side lowering a slung culvert into the trench
    cr = truck_crane(pose='work', slew=-90, reach=10.0)
    hook = sock(cr, "hook")
    hook_x = x_w + 1.4 + 6 * 2.44 + 2.0
    cr_at = (hook_x - hook.x, TRENCH_Y - hook.y, 0.0)
    put(cr, cr_at, 0, "crane_truck", zt)
    slung = scenery_culvert(sling=True)
    hk = _w(cr_at, 0, hook)
    put(slung, (hk[0], hk[1], hk[2] - sock(slung, "lift").z), 0, "culvert_slung", zt)
    for i in range(6):                           # culvert stock beside the crane truck
        put(cul, (cr_at[0] + 7.5 + (i % 3) * 2.0, TRENCH_Y + 5.0 + (i // 3) * 2.8, 0), 90, f"culvert_stock_{i + 1}",
            zt)
    put(load_pipes(length=12.0, d=0.6, rows=2), (x_w + 6.0, TRENCH_Y + 10.5, 0), 0, "steel_pipes", zt)
    put(scenery_barrier(length=10.0), (x_w, TRENCH_Y + 2.4, 0), 0, "barrier_trench", zt)

    # ------------------------------------------------------------------ compound
    zk = zone("compound")
    if fences:
        gy0, gy1 = 30.0, 40.0          # compound gate in the west fence
        put(scenery_fence(length=CMP_X1 - CMP_X0), (CMP_X0, CMP_Y1, 0), 0, "fence.compound_n", zk)
        put(scenery_fence(length=CMP_X1 - CMP_X0), (CMP_X0, CMP_Y0, 0), 0, "fence.compound_s", zk)
        put(scenery_fence(length=CMP_Y1 - CMP_Y0), (CMP_X1, CMP_Y0, 0), 90, "fence.compound_e", zk)
        put(scenery_fence(length=gy0 - CMP_Y0), (CMP_X0, CMP_Y0, 0), 90, "fence.compound_w1", zk)
        put(scenery_fence(length=CMP_Y1 - gy1), (CMP_X0, gy1, 0), 90, "fence.compound_w2", zk)
        track("compound_spur", ACCESS_X + 5.3, CMP_GATE_Y, CMP_X0 + 6.0, CMP_GATE_Y, zr, lane_w=4.0)
    # container site offices: 3 x 20 ft on the ground, 2 on top, stair to the upper level
    c20 = container_iso(length=20)
    oy = CMP_Y1 - 4.0
    ox0 = 82.0
    for i in range(3):
        put(c20, (ox0 + i * 6.3, oy, 0), 0, f"office_{i + 1}", zk)
    for i in range(2):
        put(c20, (ox0 + i * 6.3, oy, STD["CONT_H"]), 0, f"office_up_{i + 1}", zk)   # corner on corner
    put(stairs(rise=STD["CONT_H"], run=3.6, width=0.9), (ox0 - 3.03 - 3.8, oy - 1.8, 0), 0, "office_stair", zk)
    put(scenery_hut(), (110.0, oy, 0), 0, "crib_hut", zk)
    put(scenery_fuel_tank(), (116.0, CMP_Y0 + 5.0, 0), 180, "fuel_tank", zk)
    put(scenery_light_tower(yaw=-40), (100.5, oy, 0), 90, "light_tower_compound", zk)
    for i, (veh, nm) in enumerate(((ute_service(), "ute_1"),
                                   (ute_service(crew=True, tray=2.0, pod='toolboxes'), "ute_2"),
                                   (ute_service(), "ute_3"), (pickup(), "pickup_parked"))):
        put(veh, (88.0 + i * 3.4, CMP_Y1 - 13.0, 0), 90, nm, zk)
    put(excavator_tracked(**EXC_PARKED), (114.0, CMP_Y1 - 18.0, 0), 200,
        "excavator_parked", zk)
    lb = truck_lowbed(length=16.0, well=7.0)
    lb_at = (95.0, CMP_Y0 + 9.0, 0.0)
    put(lb, lb_at, 0, "lowloader", zk)
    put(bulldozer(**D6, blade_lift=0.4), _w(lb_at, 0, sock(lb, "load")), 0, "lowloader_dozer", zk)
    put(truck_dump(load=0.8), (ACCESS_X + 2.25, 46.0, TRACK_Z), 90, "dump_leaving", zk)

    # ------------------------------------------------------------------ laydown
    zd = zone("laydown")
    put(scenery_earthwork(length=PAD_L, width=PAD_W, height=0.25, run=0.4, mat="concrete"), (PAD_X, PAD_Y, 0), 0,
        "hardstand", zd)
    pz = 0.25
    put(spmt(lines=4, modules=2, layout='split', load='bridge_beam'), (PAD_X, PAD_Y + 10.0, pz), 0, "spmt_girder",
        zd)
    put(load_bridge_beam(length=24.0), (PAD_X - 6.0, PAD_Y - 2.0, pz), 0, "girder_stored", zd)
    put(scenery_welder(), (PAD_X + 9.0, PAD_Y - 6.5, pz), 0, "welder", zd)
    put(load_pipes(length=12.0, d=0.9, rows=2), (PAD_X + 20.0, PAD_Y - 2.0, pz), 90, "pipes_stored", zd)
    put(truck_articulated(trailer='flatbed', load='pipes'), (PAD_X - 2.0, PAD_Y - 12.0, pz), 0, "flatbed_semi", zd)
    cl = container_iso(length=20, style='open_top')
    for i in range(3):          # material storage boxes along the south edge
        put(cl, (PAD_X - 18.0 + i * 7.0, PAD_Y - PAD_W / 2 + 2.5, pz), 0, f"storage_box_{i + 1}", zd)
    put(load_lumber(length=8.0, tiers=2), (PAD_X + 16.0, PAD_Y - 14.0, pz), 0, "formwork_timber", zd)
    for i in range(4):          # box culvert units for the abutment
        put(scenery_culvert(d=1.8, length=2.0, box=True), (PAD_X + 12.0 + (i % 2) * 2.6, PAD_Y + 2.0 + (i // 2) * 2.6,
                                                          pz), 90, f"box_culvert_{i + 1}", zd)
