"""S.Port.Bulk -- mine-to-ship bulk export terminal diorama (railhead + stockyard + ship loading)."""
from math import sin, cos, atan2, degrees, radians, hypot, tan, sqrt
from mvk.core import scenario, STD, sock, sockets, dims, coll_bounds
from mvk.parts.scenery_bulk import (scenery_ground, scenery_water, scenery_road, scenery_revetment, scenery_wharf,
                                    scenery_building, scenery_shed_unloader, scenery_transfer_house,
                                    scenery_sample_station, scenery_mooring_line, scenery_belt_portal)
from mvk.vehicles.road import truck_dump
from mvk.parts.bulk import conveyor, chute_transfer, stockpile
from mvk.parts.rail import track_rail, track_cranerail
from mvk.parts.structures import pylon_light
from mvk.vehicles.bulk import stacker_reclaimer, ship_loader
from mvk.vehicles.marine import ship_bulk, barge_hopper, tug_pusher
from mvk.vehicles.rail import loco_diesel, wagon_ore, wagon_hopper
from mvk.vehicles.mining import loader_wheel
from mvk.vehicles.crawler import bulldozer
from mvk.vehicles.light import ute_service

# --- layout constants (scene metres; +X east, +Y north / inland; the sea is to -Y) ---------------
FOOT_X, FOOT_Y = 520.0, 300.0
SHORE_Y = -40.0             # revetment crest (land for y > SHORE_Y)
WATER_Z = -4.0              # water surface below ground / wharf deck level
WHARF = dict(x0=-210.0, x1=80.0, y0=-99.0, y1=-67.0)      # berth deck: fender face at y0
LOADER_Y = -84.0            # ship-loader rail centreline (gauge 12) = wharf belt centreline
X_LINE = -200.0             # the west line: unloader -> inbound -> junction house -> outbound -> trestle
YARD_Y = 30.0               # stacker-reclaimer rail centreline (gauge 9) = yard belt
ROW_A, ROW_B = YARD_Y - 27.0, YARD_Y + 27.0   # stockpile row centrelines
TRACK_Y, SIDING_Y = 125.0, 141.0
ROAD_N_Y, ROAD_S_Y, ROAD_E_X = 92.0, -34.0, 240.0


def _belt(b, name, x0, y0, z0, x1, y1, z1, **kw):
    """P.Conveyor from tail (x0,y0,z0 = belt top) to head (x1,y1,z1), legs to z=0. Returns (inst, coll, yaw)."""
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    run = hypot(dx, dy)
    inc = degrees(atan2(dz, run))
    L = hypot(run, dz)
    h = min(z0, z1)
    c = conveyor(length=round(L, 2), incline=round(inc, 2), height=round(h, 2), **kw)
    yaw = degrees(atan2(dy, dx))
    # origin = belt top over the tail pulley; for a descending belt the ground is lower: we only use rising
    return b.add(c, at=(x0, y0, z0), rot=(0, 0, yaw), name=name), c, yaw


@scenario("Port.Bulk")
def port_bulk(b):
    """Mine-to-ship bulk export terminal: railhead, stockyard and ship-loading wharf, all working.

    Reading the scene from the back (north, +Y) to the front (sea, -Y):
      * Railhead: main track (y=125) and a passing siding (y=141) on P.Track.Rail panels across the
        whole site, joined by a crossover (a straight diagonal panel stopping short of both tracks).
        A loaded heavy-haul ore train (2x V.Loco.Diesel leading west + 10x V.Wagon.Ore) stands in the
        P.Scenery.Bulk.Unloader dump station at x=-200: the wagons that have passed the pit are empty,
        the rest still loaded.  An empty V.Wagon.Hopper rake with its loco waits on the siding (east).
      * The pit feeder (underground, not modelled) puts the ore on the inbound P.Conveyor, which leaves
        its tunnel through a P.Scenery.Bulk.BeltPortal just south of the shed and rises south to the
        P.Scenery.Bulk.TransferHouse junction house at (-200, 30).
      * Stockyard: the reversible yard belt runs east along the stacker-reclaimer rail (P.Track.CraneRail
        gauge 9) between two rows of P.Stockpile (three piles per row).  The V.StackerReclaimer stands
        turned 180 deg (boom to the west, its tripper trailing EAST, so it can travel up to the incline
        foot and reach the west pile ends), slewed over row B with the wheel biting the east end cone of
        pile B1.  It is RECLAIMING: the ore drops through its centre chute onto the yard belt, which is
        loaded from the machine west to x=-158 and then rises (covered, ~8 deg) into the junction house,
        where a P.Chute.Transfer tips it onto the outbound belt below.  (When stacking, the inbound belt
        discharges onto the incline head and the yard belt runs east.)  East of the machine the belt is
        empty.  A V.Loader.Wheel (988) loads a V.Truck.Dump in the gap between piles A2 and A3; a
        V.Bulldozer pushes spillage back up the west end cone of pile A1.
      * Outbound P.Conveyor (covered) runs south from the junction house through a
        P.Scenery.Bulk.SampleStation, over the shore road and the approach trestle (narrow
        P.Scenery.Bulk.Wharf, also carrying the wharf service road) to a P.Chute.Transfer onto the wharf
        belt.  The berth (P.Scenery.Bulk.Wharf on piles, fenders, bollards, three P.Pylon.Light, service
        road on the landward side) is 290 m long: the V.ShipLoader's 74 m tripper trails west on the
        wharf belt, and the ship lies so that the loader can reach hold 1 at its westmost travel and
        every other hold to the east.  The loader is slewed over hold 4 of a gearless panamax
        V.Ship.Bulk (holds 2/4/6 open) lying at the fenders, sunk to its waterline and held by four
        P.Scenery.Bulk.MooringLine ropes (bow and stern lines leading away, springs crossing) to the
        berth bollards.  The wharf belt is loaded up to the tripper tail, empty east of the machine.
      * A V.Tug.Pusher pushes a laden V.Barge.Hopper along the harbour east of the berth; a
        V.Ute.Service is parked at the door of the control building (P.Scenery.Bulk.Building); a
        workshop and P.Pylon.Light masts complete the site.
    ORIGIN: centre of the 520 x 300 m footprint, z=0 = site ground = wharf deck level; water surface at
      z=-4.  Footprint x -260..260, y -150..150 (the shiploader boom and ship stay inside it).
    Kit items: V.ShipLoader, V.StackerReclaimer, V.Ship.Bulk, V.Barge.Hopper, V.Tug.Pusher,
      V.Loco.Diesel, V.Wagon.Ore, V.Wagon.Hopper, V.Loader.Wheel, V.Truck.Dump, V.Bulldozer,
      V.Ute.Service, P.Conveyor, P.Chute.Transfer, P.Stockpile, P.Track.Rail, P.Track.CraneRail,
      P.Pylon.Light, P.Scenery.Bulk.Ground / Water / Road / Revetment / Wharf / MooringLine / Building /
      Unloader / TransferHouse / SampleStation / BeltPortal.
    Poses: V.ShipLoader(boom_length=30, luff=8, slew=-90, spout_drop=20); V.StackerReclaimer(luff=-8,
      slew=-26) turned 180 deg; V.Ship.Bulk(size='panamax', open_hatches=3, laden=True);
      V.Loader.Wheel(size='988', lift=0.9, tilt=-10); V.Truck.Dump(config='6x4', load=0.5);
      V.Wagon.Ore(load=False) for the wagons past the pit; V.Wagon.Hopper(load=False) on the siding.
    About 280k triangles."""
    X0, X1 = -FOOT_X / 2, FOOT_X / 2
    Y0, Y1 = -FOOT_Y / 2, FOOT_Y / 2

    # ------------------------------------------------------------------ ground, water, shoreline
    land_w = Y1 - SHORE_Y
    b.add(scenery_ground(length=FOOT_X, width=land_w, depth=2.0), at=(0, (Y1 + SHORE_Y) / 2, 0), name="ground")
    b.add(scenery_water(length=FOOT_X, width=SHORE_Y - Y0, depth=2.0), at=(0, (SHORE_Y + Y0) / 2, WATER_Z),
          name="water")
    b.add(scenery_revetment(length=FOOT_X, drop=-WATER_Z + 2.0, slope=1.5), at=(0, SHORE_Y, 0), name="revetment")

    # ------------------------------------------------------------------ wharf, trestle
    wl, ww = WHARF["x1"] - WHARF["x0"], WHARF["y1"] - WHARF["y0"]
    b.add(scenery_wharf(length=wl, width=ww, height=-WATER_Z, fenders='-Y'),
          at=((WHARF["x0"] + WHARF["x1"]) / 2, (WHARF["y0"] + WHARF["y1"]) / 2, 0), name="wharf")
    tr_y0, tr_y1 = WHARF["y1"] - 0.5, SHORE_Y + 0.5
    b.add(scenery_wharf(length=tr_y1 - tr_y0, width=14.0, height=-WATER_Z, fenders='none', pile_dx=7.0,
                        pile_rows=3, bollard_every=0),
          at=(X_LINE + 4.0, (tr_y0 + tr_y1) / 2, 0), rot=(0, 0, 90), name="trestle")

    # ------------------------------------------------------------------ ship + ship loader
    ship = ship_bulk(size='panamax', open_hatches=3, laden=True)
    sl = ship_loader(boom_length=30, luff=8, slew=-90, spout_drop=20)
    spout = sock(sl, "spout")
    hold = sock(ship, "hold_4")
    # The loader's 74 m tripper trails west on the wharf belt, so its westmost position is with the
    # tripper tail 5 m east of the wharf-belt tail (the outbound chute).  The ship lies so that from
    # there the spout just reaches hold 1; every other hold is east of it within the berth.
    tail = sock(sl, "feed_tail")
    loader_xmin = X_LINE + 5.0 - tail.x
    ship_x = loader_xmin - sock(ship, "hold_1").x
    loader_x = ship_x + hold.x                  # working position: spout over hold 4
    ship_y = LOADER_Y + spout.y                 # spout over the hatch centreline
    b.add(ship, at=(ship_x, ship_y, WATER_Z - sock(ship, "waterline").z), name="ship")
    b.add(track_cranerail(length=wl - 2.0, gauge=12.0), at=((WHARF["x0"] + WHARF["x1"]) / 2, LOADER_Y, 0),
          name="loader_rail")
    b.add(sl, at=(loader_x, LOADER_Y, 0), name="shiploader")
    # wharf belt: tail at the trestle, loaded up to the tripper tail (the tripper lifts it over itself,
    # so nothing is drawn under the tripper), empty east of the machine
    wz = tail.z
    _belt(b, "wharf_belt.west", X_LINE, LOADER_Y, wz, loader_x + tail.x, LOADER_Y, wz, walkway=True, load=True)
    _belt(b, "wharf_belt.east", loader_x + 2.0, LOADER_Y, wz, WHARF["x1"] - 4.0, LOADER_Y, wz, walkway=True)
    # service road: down the trestle and along the landward side of the berth (north of the loader rail)
    b.add(scenery_road(length=WHARF["y1"] - SHORE_Y + 1.0, width=6.0),
          at=(X_LINE + 6.5, (WHARF["y1"] + SHORE_Y) / 2, 0), rot=(0, 0, 90), name="road.trestle")
    b.add(scenery_road(length=WHARF["x1"] - 3.0 - (X_LINE + 3.5), width=5.0),
          at=((WHARF["x1"] - 3.0 + X_LINE + 3.5) / 2, WHARF["y1"] - 5.0, 0), name="road.wharf")
    for i, lx in enumerate((WHARF["x0"] + 20.0, (WHARF["x0"] + WHARF["x1"]) / 2 + 10.0, WHARF["x1"] - 8.0)):
        b.add(pylon_light(height=25.0), at=(lx, WHARF["y1"] - 1.3, 0), rot=(0, 0, -100), name=f"wharf_light{i}")
    # mooring lines: ship fairleads (deck edge facing the wharf) -> bollards on the berth face
    wh_coll = scenery_wharf(length=wl, width=ww, height=-WATER_Z, fenders='-Y')
    wcx, wcy = (WHARF["x0"] + WHARF["x1"]) / 2, (WHARF["y0"] + WHARF["y1"]) / 2
    bols = sorted(wcx + M.translation.x for k, M in sockets(wh_coll).items() if k.startswith("bollard_n"))
    bz = sock(wh_coll, "bollard_n00").z
    by = wcy + sock(wh_coll, "bollard_n00").y
    deck_z = WATER_Z - sock(ship, "waterline").z + sock(ship, "deck").z + 1.0
    side_y = ship_y + sock(ship, "side_l").y - 0.3
    L2 = (sock(ship, "bow").x - sock(ship, "stern").x) / 2
    # (ship x of the fairlead, lead direction: +1 = line leads forward/+X, -1 = aft, minimum lead in x)
    for nm, fx, lead, mind in (("bow", ship_x + L2 - 12.0, +1, 20.0), ("bow_spring", ship_x + 30.0, -1, 15.0),
                               ("stern_spring", ship_x - 30.0, +1, 15.0), ("stern", ship_x - L2 + 8.0, -1, 20.0)):
        cands = [v for v in bols if (v - fx) * lead >= mind]
        bx = min(cands, key=lambda v: abs(v - fx)) if cands else max(bols, key=lambda v: (v - fx) * lead)
        dx, dy = bx - fx, by - side_y
        b.add(scenery_mooring_line(length=round(hypot(dx, dy), 2), drop=round(deck_z - bz, 2), r=0.12),
              at=(fx, side_y, deck_z), rot=(0, 0, degrees(atan2(dy, dx))), name=f"mooring.{nm}")

    # ------------------------------------------------------------------ junction house + outbound line
    jh = scenery_transfer_house(size=12.0, height=20.0, house_h=8.0, stair_side='-X')
    b.add(jh, at=(X_LINE, YARD_Y, 0), name="junction_house")
    ch = chute_transfer()
    out_z = wz + abs(sock(ch, "outlet").z) + 0.3
    head_y = LOADER_Y + 0.5                     # outbound head pulley over the wharf belt tail
    oi, oc, oyaw = _belt(b, "outbound_belt", X_LINE, YARD_Y, out_z, X_LINE, head_y + 0.38, out_z,
                         covered=True)
    b.add(ch, at=(X_LINE, head_y, out_z), rot=(0, 0, oyaw), name="outbound_chute")
    b.add(scenery_sample_station(belt_z=out_z), at=(X_LINE, 2.0, 0), rot=(0, 0, -90), name="sample_station")

    # ------------------------------------------------------------------ railhead
    n_pan = 21
    pan = FOOT_X / n_pan
    tr = track_rail(length=round(pan, 3))
    for ty, tag in ((TRACK_Y, "main"), (SIDING_Y, "siding")):
        for i in range(n_pan):
            b.add(tr, at=(X0 + pan * (i + 0.5), ty, 0), name=f"track.{tag}.{i:02d}")
    # crossover main -> siding (east)
    cx0, cx1 = 30.0, 155.0
    dl = hypot(cx1 - cx0, SIDING_Y - TRACK_Y)
    # (a straight diagonal panel stopping short of both straight tracks, so the rails do not cross)
    trim = 1.6 / ((SIDING_Y - TRACK_Y) / dl)
    b.add(track_rail(length=round(dl - 2 * trim, 2), ballast=False),
          at=((cx0 + cx1) / 2, (TRACK_Y + SIDING_Y) / 2, 0.004),
          rot=(0, 0, degrees(atan2(SIDING_Y - TRACK_Y, cx1 - cx0))), name="track.crossover")
    shed = scenery_shed_unloader()
    b.add(shed, at=(X_LINE, TRACK_Y, 0), name="unloader_shed")
    rz = STD["RAIL_TOP"]
    # ore train heading west (-X): two locos leading, wagons behind; wagons past the pit are empty
    lo = loco_diesel()
    llen = sock(lo, "coupler_front").x - sock(lo, "coupler_rear").x
    x = -258.0 + 0.2
    for k in range(2):
        b.add(lo, at=(x + llen / 2, TRACK_Y, rz), rot=(0, 0, 180), name=f"ore_train.loco{k}")
        x += llen
    wo, we = wagon_ore(), wagon_ore(load=False)
    wlen = sock(wo, "coupler_front").x - sock(wo, "coupler_rear").x
    for k in range(10):
        cx = x + wlen / 2
        c = we if cx < X_LINE + 2.0 else wo
        b.add(c, at=(cx, TRACK_Y, rz), name=f"ore_train.wagon{k:02d}")
        x += wlen
    # empty hopper rake on the siding (east end), loco facing east
    wh = wagon_hopper(load=False)
    hlen = sock(wh, "coupler_front").x - sock(wh, "coupler_rear").x
    x = 252.0
    b.add(lo, at=(x - llen / 2, SIDING_Y, rz), name="siding.loco")
    x -= llen
    for k in range(5):
        b.add(wh, at=(x - hlen / 2, SIDING_Y, rz), name=f"siding.wagon{k}")
        x -= hlen

    # inbound belt: dump pit -> junction house (rising south)
    # (the pit feeder underground discharges onto it in a tunnel; it emerges from a portal outside the shed)
    portal = scenery_belt_portal()
    mouth_y = TRACK_Y + sock(shed, "conveyor_out").y - 3.5            # portal box just outside the -Y wall
    b.add(portal, at=(X_LINE, mouth_y, 0), rot=(0, 0, -90), name="inbound_portal")
    in_tail_y = mouth_y + 2.0                                           # tail pulley inside the tunnel mouth
    in_head_y = YARD_Y + 3.5
    _belt(b, "inbound_belt", X_LINE, in_tail_y, 1.0, X_LINE, in_head_y, 12.5, covered=True)

    # ------------------------------------------------------------------ stockyard
    # The machine stands turned 180 deg (boom towards -X, tripper trailing EAST along the yard belt) so
    # that it can travel right up to the foot of the junction-house incline and still reach the west
    # ends of rows A/B; slewed to -26 deg its wheel bites the east end cone of pile B1.
    sr_kw = dict(luff=-8, slew=-26)
    sr = stacker_reclaimer(**sr_kw)
    wb = sock(sr, "wheel_bottom")
    yz = sock(sr, "feed_tail").z
    inc_x0 = X_LINE + 42.0                                             # foot of the yard-belt incline
    yard_x0, yard_x1 = inc_x0 - 8.0, 232.0                             # yard rail ends
    b.add(track_cranerail(length=yard_x1 - yard_x0, gauge=9.0), at=((yard_x0 + yard_x1) / 2, YARD_Y, 0),
          name="yard_rail")
    sr_x = -82.0
    # Reversible yard belt, here reclaiming (flowing west): the reclaimed ore drops through the machine's
    # centre chute onto the yard belt, which is loaded from the machine west to the incline foot, then
    # rises (covered) into the junction house and tips through a P.Chute.Transfer onto the outbound belt
    # starting under it.  East of the machine the belt is empty; nothing is drawn under the tripper.
    # When stacking, the inbound belt discharges onto the incline head and the yard belt runs east.
    sr_tail_x = sr_x - sock(sr, "feed_tail").x                         # (machine turned 180 deg)
    yh_z = out_z + abs(sock(ch, "outlet").z) + 0.3                     # incline head over the outbound tail
    yh_x = X_LINE + sock(ch, "outlet").x                               # (chute faces -X: outlet lands at X_LINE)
    _belt(b, "yard_belt.west", sr_x - 1.0, YARD_Y, yz, inc_x0, YARD_Y, yz, load=True)
    _belt(b, "yard_belt.incline", inc_x0, YARD_Y, yz, yh_x, YARD_Y, yh_z, load=True, covered=True)
    b.add(ch, at=(yh_x, YARD_Y, yh_z), rot=(0, 0, 180), name="yard_chute")
    _belt(b, "yard_belt.east", sr_tail_x + 0.5, YARD_Y, yz, yard_x1 - 2.0, YARD_Y, yz)
    b.add(sr, at=(sr_x, YARD_Y, 0), rot=(0, 0, 180), name="stacker_reclaimer")
    wx, wy, wzb = sr_x - wb.x, YARD_Y - wb.y, wb.z                     # wheel, world (turned 180 deg)
    H, rep = 12.0, 37.0
    r0 = H / tan(radians(rep))                                         # pile half base width
    r_at = (H - max(0.0, wzb)) / tan(radians(rep)) - 1.5               # wheel bites 1.5 m into the end cone
    dyc = ROW_B - wy
    xc = wx - sqrt(max(1.0, r_at ** 2 - dyc ** 2))                     # crest_b of the pile being reclaimed
    b1_x1 = xc + r0
    piles = [  # (name, row y, x0, x1, height)
        ("pile.A1", ROW_A, -178.0, -50.0, 12.0),
        ("pile.A2", ROW_A, -34.0, 100.0, 10.0),
        ("pile.A3", ROW_A, 116.0, 200.0, 11.0),
        ("pile.B1", ROW_B, -178.0, b1_x1, H),
        ("pile.B2", ROW_B, b1_x1 + 30.0, 104.0, 12.0),
        ("pile.B3", ROW_B, 120.0, 202.0, 12.0),
    ]
    for nm, py, px0, px1, ph in piles:
        b.add(stockpile(length=round(px1 - px0, 1), height=ph), at=((px0 + px1) / 2, py, 0), name=nm)

    # mobile plant on the stockpile edges
    # wheel loader loading a road dump truck (clean-up / spillage run) in the gap between A2 and A3
    tk = truck_dump(config='6x4', load=0.5)
    tk_x, tk_y = 106.0, ROW_A - 21.0
    b.add(tk, at=(tk_x, tk_y, 0), rot=(0, 0, 90), name="dump_truck")
    tray_y = tk_y + sock(tk, "load").x                                 # tray centre (truck heading +Y)
    ld = loader_wheel(size='988', lift=0.9, tilt=-10.0, steer=0.0)
    b.add(ld, at=(tk_x + sock(ld, "bucket").x, tray_y, 0), rot=(0, 0, 180), name="wheel_loader")
    # dozer pushing spillage back up the west end cone of A1
    dz = bulldozer()
    b.add(dz, at=(-178.0 - sock(dz, "blade").x + 0.6, ROW_A, 0), name="bulldozer")

    # ------------------------------------------------------------------ roads, buildings, lights
    rs_x0 = X_LINE + 3.5
    b.add(scenery_road(length=X1 - 2.0 - rs_x0, width=8.0),
          at=((rs_x0 + X1 - 2.0) / 2, ROAD_S_Y, 0), name="road.shore")
    b.add(scenery_road(length=X1 - 2.0 - (X_LINE + 12.0), width=8.0),
          at=((X_LINE + 12.0 + X1 - 2.0) / 2, ROAD_N_Y, 0), name="road.north")
    b.add(scenery_road(length=ROAD_N_Y - ROAD_S_Y - 8.0, width=8.0),
          at=(ROAD_E_X, (ROAD_N_Y + ROAD_S_Y) / 2, 0), rot=(0, 0, 90), name="road.east")
    cb = scenery_building(length=20.0, width=10.0, storeys=2)
    cb_at = (-172.0, -21.0)
    b.add(cb, at=(*cb_at, 0), name="control_building")
    b.add(scenery_building(length=30.0, width=18.0, storeys=1, storey_h=8.0, windows=False, roof='pitched'),
          at=(196.0, (ROAD_N_Y + TRACK_Y) / 2 - 1.0, 0), name="workshop")
    door = sock(cb, "door")
    b.add(ute_service(), at=(cb_at[0] + door.x + 6.0, cb_at[1] + door.y + 1.5, 0), rot=(0, 0, 180), name="ute")
    for i, (lx, ly) in enumerate(((-150.0, 84.0), (-30.0, 84.0), (90.0, 84.0), (210.0, 84.0), (-60.0, -24.0),
                                  (40.0, -24.0), (160.0, -24.0))):
        b.add(pylon_light(height=25.0), at=(lx, ly, 0), rot=(0, 0, -135 if ly > 0 else 135), name=f"light{i}")

    # ------------------------------------------------------------------ harbour craft
    bg = barge_hopper(load=True)
    pu = tug_pusher()
    bx, by = 175.0, -95.0
    b.add(bg, at=(bx, by, WATER_Z - sock(bg, "waterline").z), name="barge")
    px = bx + sock(bg, "stern").x - sock(pu, "push").x - 0.2
    b.add(pu, at=(px, by, WATER_Z - sock(pu, "waterline").z), name="pusher")
