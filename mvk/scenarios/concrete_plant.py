"""S.Plant.Concrete -- ready-mix concrete batching plant diorama.

What it shows: a working ready-mix plant.  Mixer trucks come in on the west road past the washout basin,
queue at the south end of the lane and drive north through the batching tower's open loading bay: one is
being charged under the chute (its cab sticking out of the bay towards the camera), one waits behind it,
one is turning in from the west road and a fourth (conventional cab) pulls away north up the lane.  Behind the
tower four cement silos feed the mixer house through screw conveyors; a cement tanker (articulated, tank
trailer) is unloading at the silo fill pipes.  On the +X side a wheel loader (966 class, bucket raised and
dumping) feeds the middle of three ground bins over a collecting belt; an inclined belt on lattice bents and,
in front of the tower, an open truss span climbs to the tower's roof head house; a tipper
(V.Truck.Dump, body raised) is tipping aggregate into one of four push-wall storage bays.  Water tank,
control cabin, site office with parked pickup / van, washout basin, lighting masts and a perimeter fence.

ORIGIN: centre of the diorama, z=0 = yard slab surface (the earth base plate is 5 cm lower).
FOOTPRINT: 140 m (x) x 110 m (y).  The camera-facing side is +X/+Y; tall structures stand towards -X/-Y.

Kit items used:
  vehicles   V.Truck.Mixer (x4), V.Truck.Articulated(trailer='tank'), V.Truck.Articulated(trailer='tipper')
             on the weighbridge, V.Truck.Dump(tilt, load),
             V.Loader.Wheel(size='966', lift, tilt), V.Pickup, V.Van
  parts      P.Conveyor (x2, legs=False), P.Hopper.Feed (x3), P.Stockpile, P.Load.Heap, P.Pylon.Light,
             P.Stairs / P.Ladder (inside scenery)
  scenery    P.Scenery.Slab, .Road, .Silo, .Screw, .BatchTower(open_xp), .PushWalls, .Weighbridge, .Tank,
             .Cabin, .Building, .WashoutPit, .Fence, .ConveyorBent, .ConveyorTruss  (mvk/parts/scenery_plant.py)
Structure: one empty per zone (zone.ground, zone.batching, zone.cement, zone.aggregate, zone.site) with every
instance parented to its zone and named for its role (e.g. "mixer.loading", "silo.2", "screw.2").
"""
from math import radians, degrees, sin, cos, tan, atan2, sqrt
from mvk.core import scenario, sock, coll_bounds, STD
from mvk.parts.bulk import conveyor, hopper_feed, stockpile
from mvk.parts.bodies import load_heap
from mvk.parts.structures import pylon_light
from mvk.parts.scenery_plant import (scenery_slab, scenery_road, scenery_silo, scenery_screw, scenery_batch_tower,
                                     scenery_push_walls, scenery_tank, scenery_cabin, scenery_building,
                                     scenery_washout_pit, scenery_fence, scenery_weighbridge,
                                     scenery_conveyor_bent, scenery_conveyor_truss)
from mvk.vehicles.road import truck_mixer, truck_articulated, truck_dump
from mvk.vehicles.mining import loader_wheel
from mvk.vehicles.light import pickup, van


def _w(at, yaw, p):
    """World position of local point p of an instance placed at `at` with heading `yaw` (degrees)."""
    c, s = cos(radians(yaw)), sin(radians(yaw))
    return (at[0] + c * p[0] - s * p[1], at[1] + s * p[0] + c * p[1], at[2] + p[2])


@scenario("Plant.Concrete")
def plant_concrete(b):
    """Ready-mix concrete batching plant, 140 x 110 m (see module docstring)."""
    FX, FY = 140.0, 110.0
    zg = b.empty("zone.ground")
    zb = b.empty("zone.batching")
    zc = b.empty("zone.cement")
    za = b.empty("zone.aggregate")
    zs = b.empty("zone.site")

    # -- ground ------------------------------------------------------------------------------------
    b.add(scenery_slab(length=FX, width=FY, thickness=0.5, mat='terrain', kerb=0.0), at=(0, 0, -0.05),
          name="earth", parent=zg)
    b.add(scenery_slab(length=124.0, width=96.0, thickness=0.3, mat='concrete', kerb=0.0), at=(-4, -3, 0),
          name="yard", parent=zg)
    LANE_X = -25.0
    b.add(scenery_road(length=73.0, width=8.0), at=(LANE_X, 15.5, 0), rot=(0, 0, 90), name="road.lane", parent=zg)
    b.add(scenery_road(length=95.0, width=8.0), at=(22.5, 48.0, 0), name="road.entry", parent=zg)
    b.add(scenery_road(length=49.0, width=8.0), at=(-45.5, -17.0, 0), name="road.west", parent=zg)
    b.add(scenery_road(length=70.0, width=8.0, marking=False), at=(58.0, 9.0, 0), rot=(0, 0, 90),
          name="road.bays", parent=zg)

    # -- batching tower + mixer trucks -----------------------------------------------------------
    TW = (LANE_X, 0.0, 0.0)
    tower = scenery_batch_tower(height=19.0, open_xp=True)
    b.add(tower, at=TW, name="tower", parent=zb)
    dis = sock(tower, "discharge")
    mixer = truck_mixer()
    hop = sock(mixer, "hopper")
    # Flow: trucks come in on the west road past the washout, queue at the -Y end of the lane, drive
    # through the bay heading +Y, stop with the hopper (rear) under the chute and leave north up the lane.  The loading truck's cab therefore sticks out of the bay towards the camera.
    # heading +Y (yaw 90): local -X (the hopper end) trails towards -Y, so centre = chute - (0, hop.x)
    b.add(mixer, at=(TW[0] + dis.x, TW[1] + dis.y - hop.x, 0), rot=(0, 0, 90), name="mixer.loading", parent=zb)
    b.add(mixer, at=(LANE_X, -11.0, 0), rot=(0, 0, 90), name="mixer.queue1", parent=zb)
    b.add(truck_mixer(steer=-12.0), at=(-41.0, -17.0, 0), rot=(0, 0, 0), name="mixer.queue2", parent=zb)
    b.add(truck_mixer(config='6x4', cab='conventional'), at=(LANE_X, 24.0, 0), rot=(0, 0, 90),
          name="mixer.leaving", parent=zb)
    b.add(scenery_cabin(length=6.0, width=2.5), at=(-15.5, 9.0, 0), rot=(0, 0, 90), name="cabin.control", parent=zb)

    # -- cement silos, screws, tanker -------------------------------------------------------------
    SX = -40.0
    silo = scenery_silo(d=3.6, barrel=13.0, leg_h=4.8, fill_side=0.0, ladder_side=180.0)
    out = sock(silo, "outlet")
    si = sock(tower, "screw_in")
    ys = (-8.4, -2.8, 2.8, 8.4)
    for i, y in enumerate(ys):
        b.add(silo, at=(SX, y, 0), name=f"silo.{i}", parent=zc)
        p0 = (SX + out.x + 0.0, y, out.z - 0.1)
        p1 = (TW[0] + si.x, TW[1] + (i - 1.5) * 1.1, TW[2] + si.z)
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        L = sqrt(dx * dx + dy * dy + dz * dz)
        yaw = degrees(atan2(dy, dx))
        pitch = degrees(atan2(dz, sqrt(dx * dx + dy * dy)))
        b.add(scenery_screw(length=round(L, 1)), at=p0, rot=(0, -pitch, yaw), name=f"screw.{i}", parent=zc)
    tanker = truck_articulated(trailer='tank', cab='conventional', sleeper=False)
    b.add(tanker, at=(-34.4, -1.0, 0), rot=(0, 0, -90), name="tanker.unloading", parent=zc)

    # -- aggregate: bays, heaps, dump truck, hopper, conveyor, loader -----------------------------------
    BAYS = (30.0, -30.0, 0.0)
    walls = scenery_push_walls(bays=4, bay_w=10.0, depth=13.0, height=4.0)
    b.add(walls, at=BAYS, name="bays", parent=za)
    heaps = [dict(length=8.4, width=11.0, height=2.7, seed=1), dict(length=8.4, width=10.0, height=2.5, seed=2),
             dict(length=8.0, width=8.0, height=2.2, seed=3), dict(length=8.4, width=6.0, height=1.9, seed=4)]
    for i, hp in enumerate(heaps):
        p = sock(walls, f"bay{i}")
        dy = -(13.0 - hp['width']) / 2 + 0.3
        b.add(load_heap(**hp), at=(BAYS[0] + p.x, BAYS[1] + p.y + dy, 0), name=f"heap.bay{i}", parent=za)
    b.add(scenery_road(length=52.0, width=8.0, marking=False), at=(36.0, -24.0, 0), name="road.apron", parent=zg)
    pb = sock(walls, "bay3")
    dump = truck_dump(tilt=48.0, load=0.35)
    # backing into bay 3 (heading +Y), rear 2 m inside the mouth
    rear = sock(dump, "rear")
    b.add(dump, at=(BAYS[0] + pb.x, BAYS[1] - 2.0 - rear.x, 0), rot=(0, 0, 90), name="dump.tipping", parent=za)
    b.add(load_heap(length=3.0, width=3.4, height=0.9, seed=7), at=(BAYS[0] + pb.x, BAYS[1] - 2.6, 0),
          name="heap.tipped", parent=za)

    # Aggregate feed: three ground bins (P.Hopper.Feed, tipping side +Y) over a horizontal collecting belt
    # that runs -X and drops onto the inclined belt up to the tower's head house.  The inclined belt is
    # carried on chosen P.Scenery.ConveyorBent trestles and, over the last ~15 m in front of the tower, on a
    # P.Scenery.ConveyorTruss span, so the loading bay under the tower stays visible from the iso camera.
    bi = sock(tower, "belt_in")
    hopper = hopper_feed(size=4.0, height=3.0, outlet_z=2.0, grizzly=True)
    fz = sock(hopper, "feeder").z
    zi = fz - 1.0                                   # inclined belt tail 1 m below the collector head
    inc = 20.0
    ti, ci = tan(radians(inc)), cos(radians(inc))
    target = TW[2] + bi.z - zi
    Lc = target / sin(radians(inc))
    for _ in range(3):
        cv = conveyor(length=round(Lc, 1), incline=inc, height=round(zi, 2), walkway=True, load=True, legs=False)
        Lc += (target - sock(cv, "head_pulley").z) / sin(radians(inc))
    cv = conveyor(length=round(Lc, 1), incline=inc, height=round(zi, 2), walkway=True, load=True, legs=False)
    hpp = sock(cv, "head_pulley")
    tail = (TW[0] + bi.x + hpp.x, TW[1] + bi.y, zi)          # rot 180: local +X points to world -X
    b.add(cv, at=tail, rot=(0, 0, 180), name="conveyor.incline", parent=za)

    def zbelt(x):                                   # belt-top height of the inclined belt above world x
        return zi + (tail[0] - x) * ti
    # truss span from the tower face back to the first bent
    xt0, xt1 = TW[0] + 4.8 + 0.4, -6.0              # tower (+X face of the bin section) .. bent
    td = 2.2
    tr_len = (xt1 - xt0) / ci
    off = 0.65                                      # belt top -> truss top chord
    b.add(scenery_conveyor_truss(length=round(tr_len, 2), depth=td, width=2.6), at=(xt1, tail[1], zbelt(xt1) - off),
          rot=(0, -inc, 180), name="truss.incline", parent=za)
    bents = [(xt1 + 0.6, zbelt(xt1 + 0.6) - off - td / ci)]
    x = xt1 + 9.0
    while x < tail[0] - 6.0:
        bents.append((x, zbelt(x) - 0.45))
        x += 8.0
    for i, (xb, hb) in enumerate(bents):
        b.add(scenery_conveyor_bent(height=round(hb, 2), width=2.4, leg=0.34 if i == 0 else 0.26),
              at=(xb, tail[1], 0), name=f"bent.{i}", parent=za)
    # collecting belt under the bins (runs -X, its head over the inclined belt's tail)
    Lh = 15.0
    col = conveyor(length=Lh, incline=0.0, height=round(fz, 2), load=True, walkway=False)
    ch = sock(col, "head_pulley")
    ctail = (tail[0] + 1.2 + ch.x, tail[1], fz)
    b.add(col, at=ctail, rot=(0, 0, 180), name="conveyor.collector", parent=za)
    hx = [ctail[0] - 2.2 - 4.9 * k for k in range(3)]
    for k, xh in enumerate(hx):
        b.add(hopper, at=(xh, tail[1], 0), rot=(0, 0, -90), name=f"hopper.bin{k}", parent=za)
    # wheel loader tipping into the middle bin from +Y (faces -Y), stockpile of sand behind it
    ldr = loader_wheel(size='966', lift=1.0, tilt=-35.0)
    lip = coll_bounds(ldr)[1].x
    b.add(ldr, at=(hx[1] + 0.3, tail[1] + 2.1 - 1.2 + lip, 0), rot=(0, 0, -90), name="loader.feeding", parent=za)
    b.add(stockpile(length=20.0, height=5.0), at=(hx[1] - 1.0, 21.0, 0), name="stockpile.sand", parent=za)
    b.add(load_heap(length=3.2, width=2.6, height=0.8, seed=9), at=(hx[1] + 6.5, 14.5, 0), name="heap.spill",
          parent=za)

    # weighbridge on the entry road with an aggregate road train weighing in; the cabin on the yard side
    wb = scenery_weighbridge(length=18.0)
    b.add(wb, at=(42.0, 48.0, 0), name="weighbridge", parent=zs)
    b.add(scenery_cabin(length=4.0, width=2.4, windows=2), at=(42.0, 42.6, 0), rot=(0, 0, 180),
          name="cabin.weighbridge", parent=zs)
    b.add(truck_articulated(trailer='tipper', cab='conventional', sleeper=False), at=(42.0, 48.0, sock(wb, "deck").z),
          rot=(0, 0, 180), name="tipper.weighing", parent=zs)

    # -- site: water tank, office, parking, washout, lights, fence -------------------------------------
    b.add(scenery_tank(d=6.0, height=8.0, roof='cone', ladder_side=45.0), at=(-6.0, -34.0, 0), name="tank.water",
          parent=zs)
    b.add(scenery_building(length=20.0, width=10.0, storeys=2), at=(8.0, 31.0, 0), name="office", parent=zs)
    b.add(pickup(), at=(26.0, 33.0, 0), rot=(0, 0, 90), name="pickup.parked", parent=zs)
    b.add(van(), at=(30.0, 33.0, 0), rot=(0, 0, 90), name="van.parked", parent=zs)
    b.add(pickup(crew=False, bed=2.3, sports_bar=False), at=(34.0, 33.0, 0), rot=(0, 0, -90),
          name="pickup.parked2", parent=zs)
    b.add(scenery_washout_pit(length=12.0, width=7.0), at=(-55.0, -29.0, 0), name="washout", parent=zs)
    b.add(pylon_light(height=20.0), at=(4.0, -12.0, 0), rot=(0, 0, 200), name="light.0", parent=zs)
    b.add(pylon_light(height=20.0), at=(-60.0, 20.0, 0), rot=(0, 0, -30), name="light.1", parent=zs)
    # perimeter fence on all four sides; gaps for the entry road (east, y 44..52) and exit road (west)
    runs = ((-68.0, -53.0, 0, 67.0), (-1.0, -53.0, 0, 67.0), (66.0, -53.0, 90, 46.5), (66.0, -6.5, 90, 49.5),
            (-68.0, 53.0, 0, 67.0), (-1.0, 53.0, 0, 67.0), (-68.0, -53.0, 90, 31.5), (-68.0, -12.5, 90, 65.5))
    for i, (x, y, yaw, L) in enumerate(runs):
        b.add(scenery_fence(length=L), at=(x, y, 0), rot=(0, 0, yaw), name=f"fence.{i}", parent=zs)
