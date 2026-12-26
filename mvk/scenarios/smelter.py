"""S.Plant.Smelter -- metals smelter / steelworks yard diorama.

What it shows: the yard side of an electric-arc melt shop.  A 150 m portal-frame melt shop with a roof
monitor stands along the back (-Y) edge with three tall stacks behind it and a bag-house fed by an elevated
fume duct at its +X end; a crawler crane hangs a replacement duct section (on a sling) over the bag-house
roof.  Scrap yard (-X): a scrap siding runs in from the west edge to a buffer stop; a magnet handler unloads
the middle gondola onto an unloading heap right behind it, with the main stock heap beyond; graded scrap
lies in three push-wall bays, one being filled by a road tipper; at the shop's charging door a grapple
handler (cab raised) swings scrap from a charging stock heap into a charging bucket.  A self-propelled
modular transporter (two files) carries a full ladle out of the casting-bay door down the shop road.  Slag
yard (+X/+Y, joined to the main road by a link road and leaving through a fence gate): a 988-class wheel
loader loads slag into an articulated dump truck beside the slag heaps and cooling slag pots.  Product slab
(+X): rows of coils, two blocks of ingot stacks and billet bundles; a crane truck lifts a coil onto an
articulated flatbed parked alongside the coil rows, a magnet material handler swings a billet bundle onto a
rigid flatbed, and the heavy lift truck stands by square to the ingot blocks.  A rail siding runs out of the
shop's +X gable door through a gate in the fence: a shunter with two loaded flat wagons (coils, billets) and
two covered hopper wagons.  Fuel tanks with a tanker, lime / coke stockpiles, office with light vehicles,
light masts and a perimeter fence with gates for both sidings and both roads.

ORIGIN: centre of the diorama, z=0 = yard slab surface (earth base plate 5 cm lower).
FOOTPRINT: 300 m (x) x 220 m (y).  Tall structures (shed, stacks, bag-house) along the -Y edge.

Kit items used:
  vehicles   V.MaterialHandler (tool='magnet' x2 and tool='grapple'), V.Wagon.Ore(load=False) x3 (scrap gondolas),
             V.Loader.Wheel(size='988'), V.DumpTruck.Articulated, V.SPMT (+ P.Load.Ladle), V.Truck.Tanker,
             V.Truck.Articulated(trailer='flatbed', load='none', cab='conventional'), V.Truck.Flatbed(load='none'),
             V.Forklift.Heavy(container=0), V.Loco.Shunter, V.Wagon.Flat x2, V.Wagon.Hopper(covered=True) x2,
             V.Crane.Crawler, V.Truck.Crane(pose='lift'), V.Truck.Dump(tilt), V.Pickup x2, V.Van, V.Ute.Service
  parts      P.Track.Rail, P.Pylon.Light
  scenery    P.Scenery.Slab, .Road, .Shed, .Stack, .BagHouse, .Duct, .ScrapHeap (scrap + slag palettes),
             .ScrapBucket, .BufferStop, .Tank, .Building, .Fence, .PushWalls, .Sling, P.Load.Coil, P.Load.Ingots, P.Load.Billets,
             P.Load.Ladle   (mvk/parts/scenery_plant.py)
Structure: one empty per zone (zone.ground, zone.meltshop, zone.scrap, zone.rail, zone.slag, zone.product,
zone.site) with every instance parented to its zone and named for its role.
"""
from math import radians, degrees, sin, cos, atan2, sqrt
from mvk.core import scenario, sock, coll_bounds, STD
from mvk.parts.rail import track_rail
from mvk.parts.structures import pylon_light
from mvk.parts.bulk import stockpile
from mvk.parts.scenery_plant import (scenery_slab, scenery_road, scenery_shed, scenery_stack, scenery_baghouse,
                                     scenery_flare_stack,
                                     scenery_duct, scenery_scrap_heap, scenery_scrap_bucket, scenery_buffer_stop,
                                     scenery_tank, scenery_building, scenery_fence, load_coil, load_ingots,
                                     load_billets, load_ladle, scenery_push_walls, scenery_sling)
from mvk.vehicles.crawler import material_handler, crane_crawler
from mvk.vehicles.mining import loader_wheel, dump_truck_articulated
from mvk.vehicles.light import spmt, pickup, van, ute_service
from mvk.vehicles.road import truck_tanker, truck_articulated, truck_flatbed, truck_dump
from mvk.vehicles.port import forklift_heavy
from mvk.vehicles.special import truck_crane
from mvk.vehicles.rail import loco_shunter, wagon_flat, wagon_hopper, wagon_ore

RT = STD["RAIL_TOP"]


def _w(at, yaw, p):
    """World position of local point p of an instance placed at `at` with heading `yaw` (degrees)."""
    c, s = cos(radians(yaw)), sin(radians(yaw))
    return (at[0] + c * p[0] - s * p[1], at[1] + s * p[0] + c * p[1], at[2] + p[2])


def _consist(b, cars, x_front, y, parent, prefix):
    """Place rail vehicles [(name, coll)] heading +X, coupled, the first one's front coupler at x_front.
    Returns [(name, coll, x_centre)]."""
    out = []
    x = x_front
    for name, c in cars:
        cf = sock(c, "coupler_front").x
        cr = sock(c, "coupler_rear").x
        xc = x - cf
        b.add(c, at=(xc, y, RT), name=f"{prefix}.{name}", parent=parent)
        out.append((name, c, xc))
        x = xc + cr
    return out


def _duct(b, p0, p1, d, parent, name, supports=False):
    """Straight P.Scenery.Duct between two world points (ball elbows at both ends)."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    L = sqrt(dx * dx + dy * dy + dz * dz)
    yaw = degrees(atan2(dy, dx))
    pitch = degrees(atan2(dz, sqrt(dx * dx + dy * dy)))
    c = scenery_duct(length=round(L, 1), d=d, caps='both', supports=round(p0[2], 1) if supports else 0.0)
    return b.add(c, at=p0, rot=(0, -pitch, yaw), name=name, parent=parent)


@scenario("Plant.Smelter")
def plant_smelter(b):
    """Metals smelter / steelworks yard, 300 x 220 m (see module docstring)."""
    FX, FY = 300.0, 220.0
    zg = b.empty("zone.ground")
    zm = b.empty("zone.meltshop")
    zs = b.empty("zone.scrap")
    zr = b.empty("zone.rail")
    zl = b.empty("zone.slag")
    zp = b.empty("zone.product")
    zt = b.empty("zone.site")

    # -- ground ------------------------------------------------------------------------------------
    b.add(scenery_slab(length=FX, width=FY, thickness=0.5, mat='terrain', kerb=0.0), at=(0, 0, -0.05),
          name="earth", parent=zg)
    b.add(scenery_slab(length=290.0, width=78.0, thickness=0.3, kerb=0.0), at=(0, -66.0, 0), name="slab.works",
          parent=zg)
    b.add(scenery_slab(length=84.0, width=54.0, thickness=0.3, kerb=0.0), at=(100.0, 0.0, 0),
          name="slab.product", parent=zg)                              # edge-to-edge with slab.works (y -27)
    b.add(scenery_road(length=190.0, width=10.0), at=(55.0, 36.0, 0), name="road.main", parent=zg)
    b.add(scenery_road(length=63.0, width=9.0), at=(-15.0, 4.5, 0), rot=(0, 0, 90), name="road.shop", parent=zg)
    b.add(scenery_road(length=60.0, width=9.0, marking=False), at=(150.0 - 30.0, 66.0, 0), name="road.slag",
          parent=zg)
    b.add(scenery_road(length=21.0, width=9.0, marking=False), at=(90.0, 51.0, 0), rot=(0, 0, 90),
          name="road.slaglink", parent=zg)

    # -- melt shop, stacks, bag-house, ducts ---------------------------------------------------------
    SH = (-35.0, -72.0, 0.0)
    shed = scenery_shed(length=150.0, span=36.0, eave=22.0, monitor=0.25,
                        doors=(('xp', 10.0, 7.0, 8.0), ('yp', -20.0, 14.0, 14.0), ('yp', 20.0, 10.0, 10.0),
                               ('yp', -65.0, 9.0, 9.0)))
    b.add(shed, at=SH, name="meltshop", parent=zm)
    stack = scenery_stack(height=60.0, d=4.5)
    inl = sock(stack, "inlet")
    for i, x in enumerate((-95.0, -65.0, -35.0)):
        b.add(stack, at=(x, -101.0, 0), name=f"stack.{i}", parent=zm)
        _duct(b, (x, -90.0 + 0.2, inl.z), (x, -101.0 + inl.y - 0.3, inl.z), 2.6, zm, f"duct.breeching{i}")
    b.add(scenery_flare_stack(), at=(-128.0, -88.0, 0), name="flare", parent=zm)     # surplus furnace gas
    BH = (70.0, -84.0, 0.0)
    bh = scenery_baghouse(length=24.0, width=11.0, height=17.0, cells=4)
    b.add(bh, at=BH, name="baghouse", parent=zm)
    bi = sock(bh, "inlet")
    pin = (BH[0] + bi.x, BH[1] + bi.y, bi.z)
    zt_ = 27.0
    xr = 32.0
    yd = pin[1]
    _duct(b, (xr, yd, 20.0), (xr, yd, zt_), 2.4, zm, "duct.riser")
    _duct(b, (xr, yd, zt_), (pin[0] - 3.0, yd, zt_), 2.4, zm, "duct.bridge", supports=True)
    _duct(b, (pin[0] - 3.0, yd, zt_), (pin[0] - 3.0, yd, pin[2]), 2.4, zm, "duct.drop")
    _duct(b, (pin[0] - 3.0, yd, pin[2]), (pin[0] + 0.5, yd, pin[2]), 2.4, zm, "duct.inlet")
    # crawler crane lifting a duct section onto the bag-house roof
    CR = (100.0, -97.0, 0.0)
    crane = crane_crawler(boom=42.0, boom_angle=55.0, hook=23.0)
    hk = sock(crane, "hook")
    tgt = (BH[0] + 4.0, BH[1] + 1.0)
    yaw = degrees(atan2(tgt[1] - CR[1], tgt[0] - CR[0]))
    b.add(crane, at=CR, rot=(0, 0, yaw), name="crane.maintenance", parent=zm)
    hw = _w(CR, yaw, hk)
    drop = 1.6                                                          # sling: hook -> top of the duct
    dz = hw[2] - drop - 1.2                                             # duct axis; bottom ~0.7 m over the roof
    a = radians(yaw + 90)
    b.add(scenery_duct(length=6.0, d=2.4, caps='none'), at=(hw[0] - 3.0 * cos(a), hw[1] - 3.0 * sin(a), dz),
          rot=(0, 0, yaw + 90), name="duct.lifted", parent=zm)
    b.add(scenery_sling(span=4.0, drop=drop, legs=2), at=hw, rot=(0, 0, yaw + 90), name="sling.duct", parent=zm)
    for x in (-60.0, 20.0):
        b.add(pylon_light(height=30.0), at=(x, -50.0, 0), rot=(0, 0, 90), name=f"light.shop{int(x)}", parent=zm)

    # -- rail siding out of the +X gable --------------------------------------------------------------
    YR = SH[1] + 10.0
    x0 = SH[0] + 75.0 - 12.0
    for i in range(10):
        b.add(track_rail(length=12.0), at=(x0 + 6.0 + 12.0 * i, YR, 0), name=f"track.siding{i}", parent=zr)
    b.add(scenery_buffer_stop(), at=(x0, YR, 0), rot=(0, 0, 180), name="bufferstop.siding", parent=zr)
    flat = wagon_flat()
    hopw = wagon_hopper(covered=True)
    cars = [("flat.coils", flat), ("flat.billets", flat), ("hopper.0", hopw), ("hopper.1", hopw),
            ("shunter", loco_shunter())]
    placed = _consist(b, cars[::-1], 150.0 - 8.0, YR, zr, "train")
    coil = load_coil(d=1.8, width=1.4, cradle=True)
    billets = load_billets(length=6.0, cols=5, rows=3)
    for name, c, xc in placed:
        if not name.startswith("flat"):
            continue
        dz = RT + sock(c, "deck").z
        if name == "flat.coils":
            for k in (-4.5, 0.0, 4.5):
                b.add(coil, at=(xc + k, YR, dz), name=f"load.coil{int(k)}", parent=zr)
        if name == "flat.billets":
            for k in (-3.3, 3.3):
                b.add(billets, at=(xc + k, YR - 0.5, dz), name=f"load.billets{int(k)}a", parent=zr)
                b.add(billets, at=(xc + k, YR + 0.5, dz + 0.0), name=f"load.billets{int(k)}b", parent=zr)

    # -- scrap yard ---------------------------------------------------------------------------------
    YS = 92.0
    for i in range(8):                                                  # from the west edge (network) ...
        b.add(track_rail(length=14.0), at=(-150.0 + 7.0 + 14.0 * i, YS, 0), name=f"track.scrap{i}", parent=zs)
    b.add(scenery_buffer_stop(), at=(-38.0, YS, 0), name="bufferstop.scrap", parent=zs)   # ... to a buffer
    gond = wagon_ore(load=False)
    gl = _consist(b, [("gondola.0", gond), ("gondola.1", gond), ("gondola.2", gond)], -96.0, YS, zs, "scrap")
    gtop = sock(gond, "top").z
    for k, (name, c, xc) in enumerate(gl):
        if k == 1:
            continue                                                    # the one being emptied
        fill = scenery_scrap_heap(length=8.4, width=2.8, height=1.3, debris=5, seed=10 + k)
        b.add(fill, at=(xc, YS, RT + gtop - 0.7), name=f"scrap.fill{k}", parent=zs)
    b.add(scenery_scrap_heap(length=8.4, width=2.8, height=0.6, debris=3, seed=21),
          at=(gl[1][2], YS, RT + gtop - 1.6), name="scrap.fill1", parent=zs)
    # magnet handler unloading the middle gondola
    mh = material_handler(tool='magnet', boom_angle=50.0, stick_angle=-75.0, cab_raise=2.4)
    g = sock(mh, "grab")
    MH = (gl[1][2] + g.y, YS - g.x, 0.0)
    b.add(mh, at=MH, rot=(0, 0, 90), name="handler.magnet", parent=zs)
    # unloading heap right behind the magnet handler's slew circle, the main stock heap behind that
    b.add(scenery_scrap_heap(length=18.0, width=8.0, height=3.5, debris=8, seed=42), at=(gl[1][2] - 2.0, 69.5, 0),
          name="heap.unload", parent=zs)
    b.add(scenery_scrap_heap(length=34.0, width=16.0, height=6.5, debris=30, seed=1), at=(-104.0, 56.0, 0),
          name="heap.scrap0", parent=zs)
    b.add(scenery_scrap_heap(length=20.0, width=14.0, height=5.0, debris=16, seed=3), at=(-62.0, 60.0, 0),
          name="heap.scrap2", parent=zs)
    # segregated grades in push-wall bays (open to +Y), a road tipper tipping into the east bay
    BW = (-105.0, 24.0, 0.0)
    walls = scenery_push_walls(bays=3, bay_w=14.0, depth=16.0, height=4.0)
    b.add(walls, at=BW, name="bays.scrap", parent=zs)
    for i, (hh, sd) in enumerate(((3.8, 51), (3.2, 52), (2.4, 53))):
        p = sock(walls, f"bay{i}")
        b.add(scenery_scrap_heap(length=12.0, width=12.0, height=hh, debris=8, seed=sd),
              at=(BW[0] + p.x, BW[1] + p.y - 1.0, 0), name=f"heap.bay{i}", parent=zs)
    pb = sock(walls, "bay2")
    tip = truck_dump(tilt=45.0, load=0.3)
    rr = sock(tip, "rear")
    b.add(tip, at=(BW[0] + pb.x, BW[1] + 1.0 - rr.x, 0), rot=(0, 0, 90), name="tipper.scrap", parent=zs)
    b.add(scenery_scrap_heap(length=4.0, width=3.2, height=1.0, debris=3, seed=31), at=(BW[0] + pb.x, BW[1] - 1.2, 0),
          name="heap.tipped", parent=zs)
    # grapple handler charging a bucket outside the charging door
    door = sock(shed, "door3")
    BK = (SH[0] + door.x, SH[1] + door.y + 11.0, 0.0)
    b.add(scenery_scrap_bucket(fill=0.75), at=BK, name="bucket.charging", parent=zs)
    b.add(scenery_scrap_bucket(fill=0.0), at=(BK[0] + 7.0, BK[1] - 1.0, 0), name="bucket.empty", parent=zs)
    gh = material_handler(tool='grapple', boom_angle=50.0, stick_angle=-75.0, opening=1.0, cab_raise=2.6)
    gg = sock(gh, "grab")
    yawg = -60.0
    # place so that the grab lands over the bucket: at = bucket - R(yaw) @ grab
    c, s_ = cos(radians(yawg)), sin(radians(yawg))
    GH = (BK[0] - (c * gg.x - s_ * gg.y), BK[1] - (s_ * gg.x + c * gg.y), 0.0)
    b.add(gh, at=GH, rot=(0, 0, yawg), name="handler.grapple", parent=zs)
    b.add(scenery_scrap_heap(length=14.0, width=10.0, height=4.0, debris=10, seed=41), at=(-121.0, -39.0, 0),
          name="heap.charging", parent=zs)
    b.add(pylon_light(height=30.0), at=(-70.0, 75.0, 0), rot=(0, 0, 200), name="light.scrap", parent=zs)

    # -- ladle transport (SPMT) -------------------------------------------------------------------------
    # leaving the casting bay door (door2, on the road.shop axis) towards the slag yard, ladle full
    sp = spmt(lines=6, modules=2, layout='side')
    ld = sock(sp, "load")
    d2 = sock(shed, "door2")
    yawsp = 90.0
    SP = (SH[0] + d2.x, SH[1] + d2.y + 3.0 - ld.x, 0.0)                # deck centre 3 m out of the door
    b.add(sp, at=SP, rot=(0, 0, yawsp), name="spmt.ladle", parent=zm)
    b.add(load_ladle(d=3.6, height=3.8, molten=True), at=_w(SP, yawsp, ld), rot=(0, 0, yawsp),
          name="ladle.full", parent=zm)

    # -- slag yard: heaps, slag pots, loader loading an ADT ---------------------------------------------
    b.add(scenery_scrap_heap(length=30.0, width=20.0, height=6.0, debris=0, seed=5, palette='slag'),
          at=(80.0, 88.0, 0), name="heap.slag0", parent=zl)
    b.add(scenery_scrap_heap(length=22.0, width=16.0, height=4.5, debris=0, seed=6, palette='slag'),
          at=(118.0, 92.0, 0), name="heap.slag1", parent=zl)
    pot = load_ladle(d=3.6, height=3.8, stand=False, molten=False)
    for i, (x, y) in enumerate(((55.0, 70.0), (62.0, 72.0), (69.0, 70.5))):
        b.add(pot, at=(x, y, 0), rot=(0, 0, 30 * i), name=f"slagpot.{i}", parent=zl)
    adt = dump_truck_articulated(load=0.6)
    AD = (104.0, 62.0, 0.0)
    b.add(adt, at=AD, rot=(0, 0, 180), name="adt.slag", parent=zl)
    ldr = loader_wheel(size='988', lift=1.0, tilt=-30.0)
    bk = sock(ldr, "bucket")
    adl = sock(adt, "load")
    tray = _w(AD, 180, adl)
    # loader faces -Y towards the ADT, bucket over the tray
    b.add(ldr, at=(tray[0], tray[1] + bk.x + 0.4, 0), rot=(0, 0, -90), name="loader.slag", parent=zl)

    # -- product slab: coils (west), ingots (north-west), billets (east); two trucks being loaded ------------
    PX, PY = 100.0, 0.0
    for r in range(3):                                                  # coil rows (eyes along Y)
        for k in range(12):
            b.add(coil, at=(64.0 + k * 2.6, -15.0 + r * 3.0, 0), name=f"coil.r{r}k{k}", parent=zp)
    ing = load_ingots(tiers=3)
    for blk, y0 in enumerate((7.0, 15.0)):                              # two ingot blocks with a fork aisle
        for r in range(4):
            for k in range(14):
                b.add(ing, at=(64.0 + k * 1.6, y0 + r * 1.4, 0), name=f"ingots.b{blk}r{r}k{k}", parent=zp)
    bl2 = load_billets(length=6.0, cols=5, rows=3)
    blt = sock(bl2, "top").z
    for g, x in enumerate((104.0, 112.0, 120.0)):                     # billet bundles, two high
        for r in range(4):
            for t in range(2):
                b.add(bl2, at=(x, -23.0 + r * 1.6, t * blt), name=f"billets.g{g}r{r}t{t}", parent=zp)
    # coils: articulated flatbed alongside the coil rows, a crane truck between them lifting the next coil
    art = truck_articulated(trailer='flatbed', load='none', cab='conventional', sleeper=False)
    AT = (80.0, -24.6, 0.0)
    b.add(art, at=AT, rot=(0, 0, 0), name="flatbed.loading", parent=zp)
    top = sock(art, "top")
    for k in (-6.0, -3.0):
        b.add(coil, at=_w(AT, 0, (top.x + k, 0, top.z)), name=f"flatbed.coil{int(-k)}", parent=zp)
    ct = truck_crane(pose='lift', slew=-90.0)
    hk2 = sock(ct, "hook")
    CT = (AT[0] + top.x - 0.0 - hk2.x, -19.6, 0.0)
    b.add(ct, at=CT, name="cranetruck.coils", parent=zp)
    hw2 = _w(CT, 0, hk2)
    sl = 1.0
    b.add(scenery_sling(span=1.0, drop=sl, legs=2), at=hw2, rot=(0, 0, 90), name="sling.coil", parent=zp)
    b.add(load_coil(d=1.8, width=1.4), at=(hw2[0], hw2[1], hw2[2] - sl - 1.8 + 0.3), name="coil.hanging",
          parent=zp)
    # billets: rigid flatbed north of the billet stacks, a magnet handler swinging a bundle onto its deck
    fl = truck_flatbed(load='none')
    FL = (116.0, 3.5, 0.0)
    b.add(fl, at=FL, rot=(0, 0, 0), name="flatbed.billets", parent=zp)
    flp = sock(fl, "load")
    b.add(bl2, at=_w(FL, 0, (flp.x, flp.y - 0.62, flp.z)), name="flatbed.billets.load", parent=zp)
    ph = material_handler(tool='magnet', boom_angle=40.0, stick_angle=-80.0, cab_raise=2.2)
    pg = sock(ph, "grab")
    tgt = _w(FL, 0, (flp.x, flp.y + 0.62, flp.z))                     # beside the bundle already on the deck
    yawp = 90.0                                                         # faces +Y, stands south of the truck
    PH = (tgt[0] + pg.y, tgt[1] - pg.x, 0.0)
    b.add(ph, at=PH, rot=(0, 0, yawp), name="handler.product", parent=zp)
    b.add(bl2, at=(tgt[0], tgt[1], PH[2] + pg.z - blt - 0.15), rot=(0, 0, 0), name="billets.hanging", parent=zp)
    # heavy lift truck parked square to the ingot blocks
    b.add(forklift_heavy(container=0, lift=0.5), at=(95.0, 13.0, 0), rot=(0, 0, 180), name="lifttruck.standby",
          parent=zp)

    # -- raw-material stockpiles (lime / coke) beside the shop road ----------------------------------------
    b.add(stockpile(length=26.0, height=6.0), at=(22.0, 14.0, 0), name="stockpile.lime", parent=zt)
    b.add(stockpile(length=18.0, height=5.0), at=(-48.0, 14.0, 0), name="stockpile.coke", parent=zt)

    # -- site: fuel tanks + tanker, office, light vehicles -------------------------------------------------
    for i, x in enumerate((24.0, 32.0)):
        b.add(scenery_tank(d=6.0, height=7.0, roof='cone', ladder_side=90.0), at=(x, -42.0, 0),
              name=f"tank.fuel{i}", parent=zt)
    b.add(truck_tanker(), at=(28.0, -33.0, 0), rot=(0, 0, 180), name="tanker.fuel", parent=zt)
    b.add(scenery_building(length=26.0, width=12.0, storeys=2), at=(10.0, 70.0, 0), name="office", parent=zt)
    for i, (veh, x) in enumerate(((pickup(), 30.0), (van(), 34.0), (pickup(crew=False, bed=2.3, sports_bar=False), 38.0),
                                  (ute_service(), 42.0))):
        b.add(veh, at=(x, 68.0, 0), rot=(0, 0, 90 if i % 2 == 0 else -90), name=f"car.{i}", parent=zt)
    b.add(pylon_light(height=30.0), at=(60.0, 20.0, 0), rot=(0, 0, 225), name="light.yard", parent=zt)
    # perimeter fence with gaps: east = rail siding (y -65..-59), main road (31..41), slag road (61..71);
    # west = scrap siding (y 88..96)
    runs = ((148.0, -108.0, 90, 43.0), (148.0, -59.0, 90, 90.0), (148.0, 41.0, 90, 20.0), (148.0, 71.0, 90, 37.0),
            (-148.0, -108.0, 90, 196.0), (-148.0, 96.0, 90, 12.0),
            (-148.0, -108.0, 0, 296.0), (-148.0, 108.0, 0, 296.0))
    for i, (x, y, yaw, L) in enumerate(runs):
        b.add(scenery_fence(length=L), at=(x, y, 0), rot=(0, 0, yaw), name=f"fence.{i}", parent=zt)
