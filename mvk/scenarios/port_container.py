"""S.Port.Container -- container terminal berth diorama.

What it shows (from the water inland, i.e. from -Y to +Y; long axis X):
  * WATER strip with a laden panamax V.Ship.Container moored port-side-to against the fendered quay wall,
    sunk to its waterline, and a V.Tug made fast alongside the outboard bow shoulder.
  * QUAY APRON with three V.Crane.STS on a pair of P.Track.CraneRail lines working the ship:
    All three cranes stand on real container-bay centres (from the ship's bay_first / bay_last sockets),
    spread along the hull and never over the deckhouse:
      STS 1 (west)  aft of the house, lifting an import box out of the far rows (container high);
      STS 2 (centre) landing a box onto a waiting terminal tractor under the portal (trolley landside);
      STS 3 (east)  spreader down into a bay with no box (about to pick).
    V.Tractor.Terminal + A.Trailer.Skeletal sets queue in the lanes under the cranes; ship hatch covers
    (P.HatchCover.Lite) lie on the apron behind STS 2 / STS 3, clear of the apron road; a lashing-gang
    V.Pickup is parked behind STS 3.
  * CONTAINER YARD: four RTG blocks (6 rows x 6 bays x up to 5 high) in two rows with two V.Crane.RTG, one
    landing a box on a tractor in its lane, one lifting a box out of a (one-short) column with a road truck
    approaching, both on bay centres; a
    straddle-carrier block (single-wide 2-high lines on a 4.8 m pitch) with one V.StraddleCarrier leaving
    a line with a box, one picking a box off the ground at the hand-over area and one running loaded from
    the quay; a 3-bay empties block worked from the camera-facing +Y side by a V.ReachStacker (west bay)
    and a V.Forklift.Heavy side-lift (east bay), each topping a 3-high column; a tractor
    pool and parked skeletal trailers in front of the maintenance workshop.
    Yard blocks are laid out like A.Stack.Container but built from tinted A.Stack.Column instances
    (A.Stack.Container has no tint option, so a big yard of it is one uniform grey); the middle empties
    bay is a plain A.Stack.Container.
  * RAIL SIDING at the back with a V.Loco.Shunter and five V.Wagon.Container under a V.Crane.RMG that
    spans the track and its own stack block, ending at a P.Scenery.Port.BufferStop.
  * GATE end (+X): main terminal road with V.Truck.Articulated container trucks (one queueing at the
    barrier outside the fence, one just processed heading in, one leaving), the truck gatehouse,
    an admin office with V.Pickup / V.Van parked, a maintenance shed, P.Pylon.Light high masts and a
    security fence along the land boundary.

ORIGIN: centre of the footprint, z = 0 at quay / yard ground level.  Water surface at z = -4.5.
FOOTPRINT: x -210 .. +210 (420 m), y -130 .. +130 (260 m); the STS booms overhang the water edge.
Camera-friendly: the ship and the 78 m quay cranes are along the -Y edge; low traffic and buildings sit
towards +X / +Y.

Kit items used: V.Ship.Container(size=panamax), V.Tug, V.Crane.STS x3, V.Crane.RTG x2, V.Crane.RMG,
V.StraddleCarrier x3, V.ReachStacker, V.Forklift.Heavy, V.Tractor.Terminal x12 (8 coupled to
A.Trailer.Skeletal), A.Trailer.Skeletal x3 parked, V.Truck.Articulated x4, V.Loco.Shunter,
V.Wagon.Container x5, V.Pickup x3, V.Van x2, A.Stack.Column (all yard blocks), A.Stack.Container (one
empties bay), P.HatchCover.Lite x2,
P.Track.CraneRail, P.Track.Rail, P.Pylon.Light, and scenery from mvk.parts.scenery_port:
P.Scenery.Port.Quay / Apron / Water / Marking / Fence / Gatehouse / Office / Shed / BufferStop.
"""
import random
from mvk.core import scenario, STD, sock
from mvk.parts.scenery_port import (scenery_port_quay, scenery_port_apron, scenery_port_water,
                                    scenery_port_marking, scenery_port_fence, scenery_port_gatehouse,
                                    scenery_port_office, scenery_port_shed, scenery_port_bufferstop)
from mvk.parts.rail import track_rail, track_cranerail
from mvk.parts.structures import pylon_light
from mvk.parts.marine_extra import hatch_cover_lite
from mvk.assemblies.road import trailer_skeletal
from mvk.vehicles.port import (stack_container, crane_sts, crane_rtg, crane_rmg, straddle_carrier,
                               reach_stacker, forklift_heavy, tractor_terminal)
from mvk.vehicles.marine import ship_container, tug, stack_column
from mvk.vehicles.rail import loco_shunter, wagon_container
from mvk.vehicles.road import truck_articulated
from mvk.vehicles.light import pickup, van

# ---- layout constants (world metres) ----------------------------------------------------------
X0, X1 = -210.0, 210.0          # footprint in x
Y0, Y1 = -130.0, 130.0          # footprint in y
FACE_Y = -78.0                  # quay face line (water on -Y)
WATER_Z = -4.5                  # water surface below the quay deck
BASE_Z = 19.0                   # diorama plinth depth below ground (water + seabed clear the ship's keel)
QUAY_DECK = 6.0                 # depth of the quay-wall strip part
STS_GAUGE, STS_OUTREACH = 30.5, 50.0
STS_WATER_RAIL = FACE_Y + 3.0   # waterside crane rail 3 m in from the face
STS_Y = STS_WATER_RAIL + STS_GAUGE / 2          # crane origin (between the rails)
RTG_ROWS_Y = (-2.0, 34.0)       # RTG centre lines of the two yard rows
RTG_BLOCKS_X = (-150.0, -65.0)  # block centres along x (6 x 40 ft bays each)
RTG_ROW_DY = [-2.1 + (r - 2.5) * 2.84 for r in range(6)]   # RTG trolley offset over each block row
SHIP_X = -5.0                   # ship midships along the berth
RAIL_Y = 105.0                  # rail siding centreline
RMG_GAUGE = 30.0
RMG_Y = RAIL_Y - 11.51          # RMG lane socket (11.51) lies on the track
ROAD_Y = (52.0, 68.0)           # main terminal road (4 lanes) between the yard and the rail area
SHIP_Y = FACE_Y - 1.92 - 32.2 / 2   # hull side against the fender panels


def _sts_trolley(y_world):
    """STS trolley parameter (m from the waterside rail) for a spreader over world y."""
    return (STS_Y - y_world) - STS_GAUGE / 2


def _tractor_set(b, at, yaw=0.0, load="none", name="tt", parent=None):
    """V.Tractor.Terminal with an A.Trailer.Skeletal coupled on its fifth wheel (yaw about z)."""
    t = b.add(tractor_terminal(), at=at, rot=(0, 0, yaw), name=f"{name}.tractor", parent=parent)
    tr = b.attach(trailer_skeletal(load=load), to=t, socket="fifth_wheel", child_socket="kingpin",
                  name=f"{name}.trailer")
    tr.parent = parent
    return t


def _block(b, name, at, rows, bays, tiers, row_pitch=2.84, bay_gap=0.6, seed=0, set_h=None, parent=None,
           variants=6):
    """Yard block laid out exactly like A.Stack.Container (rows across Y at row_pitch, 40 ft bays along X,
    origin on the ground at the block centre) but built from tinted A.Stack.Column instances, so the yard
    is not one uniform colour.  Ragged column heights from a seeded RNG (tiers, tiers-1, tiers-2, rarely
    an empty slot); set_h = {(bay, row): height} forces particular columns (e.g. under a working spreader)."""
    rng = random.Random(seed)
    L = STD["CONT_L40"]
    for k in range(bays):
        x = at[0] + (k - (bays - 1) / 2) * (L + bay_gap)
        for r in range(rows):
            y = at[1] + (r - (rows - 1) / 2) * row_pitch
            u = rng.random()
            h = tiers if u < 0.45 else tiers - 1 if u < 0.75 else tiers - 2 if u < 0.93 else 0
            v = rng.randrange(variants)
            if set_h and (k, r) in set_h:
                h = set_h[(k, r)]
            if h > 0:
                b.add(stack_column(tiers=h, length=40, seed=v), at=(x, y, 0), name=f"{name}.b{k + 1}r{r + 1}",
                      parent=parent)


@scenario("Port.Container")
def port_container(b):
    """Container terminal berth: panamax ship at a fendered quay worked by three ship-to-shore cranes,
    RTG / straddle-carrier / empties yard, rail siding under an RMG, truck gate, office and workshop.
    ORIGIN: footprint centre, z=0 at quay/yard ground (water surface z=-4.5).
    FOOTPRINT: 420 x 260 m (x -210..210, y -130..130).  See the module docstring for the item list.
    Sockets: berth (quay face at the water line, ship midships), gate, rail_end."""
    G = {k: b.empty(k) for k in ("ground", "water", "quay", "ship", "yard", "straddle", "empties",
                                 "rail", "gate", "lights")}

    # ------------------------------------------------------------------ ground, quay, water
    L = X1 - X0
    b.add(scenery_port_water(length=L, width=FACE_Y - Y0, depth=BASE_Z + WATER_Z - 1.0), name="water",
          at=((X0 + X1) / 2, (Y0 + FACE_Y) / 2, WATER_Z), parent=G["water"])
    b.add(scenery_port_quay(length=L, deck=QUAY_DECK, height=-WATER_Z, below=BASE_Z + WATER_Z), name="quay_wall",
          at=(0, FACE_Y, 0), parent=G["quay"])
    land0 = FACE_Y + QUAY_DECK
    b.add(scenery_port_apron(length=L, width=Y1 - land0, depth=BASE_Z, joints=0.0), name="apron",
          at=(0, (land0 + Y1) / 2, 0), parent=G["ground"])

    # crane rails (STS) along the whole berth, in 60 m panels
    for i in range(7):
        x = X0 + 30.0 + i * 60.0
        for side, y in (("water", STS_WATER_RAIL), ("land", STS_WATER_RAIL + STS_GAUGE)):
            b.add(track_cranerail(length=60.0), at=(x, y, 0), name=f"sts_rail_{side}_{i + 1}", parent=G["quay"])

    # paint: quay lanes under the cranes (along x), apron road, yard roads, main road
    paint = []
    for y in (FACE_Y + 7.0, STS_WATER_RAIL + STS_GAUGE + 2.5):            # outer lane edges
        paint.append((0, y, L - 4, 0.2, 0, 0, "body"))
    for k in range(1, 6):                                                   # 6 lanes of 4 m under the portal
        paint.append((0, FACE_Y + 7.0 + 4.0 * k + 0.6, L - 4, 0.15, 3.0, 6.0, "body"))
    for y in (-26.0, -21.0):                                                # apron road behind the cranes
        paint.append((0, y, L - 4, 0.15, 0 if y == -26.0 else 3.0, 0 if y == -26.0 else 6.0, "body"))
    for y in (ROAD_Y[0], ROAD_Y[1]):
        paint.append((0, y, L - 4, 0.2, 0, 0, "body"))
    paint.append((0, (ROAD_Y[0] + ROAD_Y[1]) / 2, L - 4, 0.15, 0, 0, "accent"))
    for y in ((ROAD_Y[0] * 3 + ROAD_Y[1]) / 4, (ROAD_Y[0] + ROAD_Y[1] * 3) / 4):
        paint.append((0, y, L - 4, 0.15, 3.0, 6.0, "body"))
    for i, (x, y, ln, w, d, g, mat) in enumerate(paint):
        b.add(scenery_port_marking(length=ln, width=w, dash=d, gap=g, mat=mat), at=(x, y, 0),
              name=f"paint_{i + 1}", parent=G["ground"])

    # ------------------------------------------------------------------ ship + tug
    ship = ship_container(size="panamax", fill=0.9, seed=3)
    wl = sock(ship, "waterline").z
    b.add(ship, at=(SHIP_X, SHIP_Y, WATER_Z - wl), name="ship", parent=G["ship"])
    # tug made fast alongside the outboard bow shoulder (fender on the hull), standing by for unberthing
    tg = tug()
    b.add(tg, at=(SHIP_X + 118.0, SHIP_Y - 16.1 - 5.38 - 0.3, WATER_Z - sock(tg, "waterline").z), name="tug",
          parent=G["ship"])

    # ------------------------------------------------------------------ ship-to-shore cranes
    # +X of the crane = waterside -> yaw -90 puts it towards world -Y; rails then run along world X.
    lane_y = [FACE_Y + 9.0 + 4.0 * k for k in range(6)]   # quay lane centres (world y), 1 = waterside
    far_row = SHIP_Y - 10.0
    # cranes centred on real container bays (never over the deckhouse): bay centres from the ship's
    # bay_first / bay_last sockets (13.7 m pitch); the panamax house replaces one bay at local ~-82.
    bay0, bay1 = sock(ship, "bay_first").x, sock(ship, "bay_last").x
    bays = [x for x in (SHIP_X + bay1 - 13.7 * k for k in range(19)) if x >= SHIP_X + bay0 - 0.5]
    bay_at = lambda x: min(bays, key=lambda xb: abs(xb - x))
    sts = [
        dict(x=bay_at(SHIP_X + bay0 + 13.7), trolley=_sts_trolley(far_row), hoist=34.0, container=40),  # aft of house
        dict(x=bay_at(-31.0), trolley=_sts_trolley(lane_y[2]), hoist=4.6, container=40),
        dict(x=bay_at(65.0), trolley=_sts_trolley(SHIP_Y + 3.0), hoist=21.5, container=0),
    ]
    for i, s in enumerate(sts):
        c = crane_sts(trolley=round(s["trolley"], 2), hoist=s["hoist"], container=s["container"],
                      outreach=STS_OUTREACH)
        b.add(c, at=(s["x"], STS_Y, 0.02), rot=(0, 0, -90), name=f"sts_{i + 1}", parent=G["quay"])

    # terminal tractors with skeletal trailers under / behind the cranes
    off = 1.35 + 5.3                    # tractor origin -> trailer bay centre (fifth wheel + kingpin->top)
    _tractor_set(b, (sts[1]["x"] + off, lane_y[2], 0), 0, "none", "tt_1", G["quay"])     # receiving at STS 2
    _tractor_set(b, (sts[1]["x"] + off + 26.0, lane_y[2], 0), 0, "40", "tt_2", G["quay"])  # next in line
    _tractor_set(b, (sts[0]["x"] + off, lane_y[3], 0), 0, "none", "tt_3", G["quay"])     # waiting at STS 1
    _tractor_set(b, (sts[2]["x"] + off, lane_y[1], 0), 0, "40hc", "tt_4", G["quay"])     # export box at STS 3
    _tractor_set(b, (-2.0, -23.5, 0), 180, "40", "tt_5", G["quay"])                     # on the apron road
    _tractor_set(b, (sts[2]["x"] + 36.0, lane_y[1], 0), 0, "none", "tt_7", G["quay"])    # queueing for STS 3
    _tractor_set(b, (sts[2]["x"] + 58.0, lane_y[4], 0), 180, "40", "tt_8", G["quay"])    # import box to yard

    # ship hatch covers landed on the apron behind the land legs
    for i, x in enumerate((sts[1]["x"] + 23.0, sts[2]["x"] + 24.0)):
        b.add(hatch_cover_lite(), at=(x, -35.5, 0), rot=(0, 0, 90), name=f"hatch_cover_{i + 1}", parent=G["quay"])

    # lashing gang pickup parked on the apron behind STS 3
    b.add(pickup(), at=(sts[2]["x"] + 47.0, -36.0, 0), name="lashing_pickup", parent=G["quay"])

    # ------------------------------------------------------------------ RTG yard
    stack_dy = -2.1                       # RTG 'stack' socket: block centre relative to the crane line
    lane_dy = 8.67                        # RTG 'lane' socket
    rtg_bay_x = {}
    for r, yr in enumerate(RTG_ROWS_Y):
        for k, xb in enumerate(RTG_BLOCKS_X):
            rtg_bay_x[(r, k)] = [xb + (j - 2.5) * (STD["CONT_L40"] + 0.6) for j in range(6)]
            _block(b, f"rtg_block_{r + 1}{k + 1}", (xb, yr + stack_dy), rows=6, bays=6, tiers=5,
                   seed=11 + 2 * r + k, set_h={(1, 1): 3} if (r, k) == (1, 1) else None, parent=G["yard"])
            b.add(scenery_port_marking(length=78.0, width=0.2, mat="accent"),
                  at=(xb, yr + lane_dy + 1.75, 0), name=f"rtg_lane_line_{r + 1}{k + 1}", parent=G["yard"])
    # RTG 1: front row, west block, loading a truck in its lane
    # (both RTGs stand on bay centres; see rtg_bay_x)
    x_r1 = rtg_bay_x[(0, 0)][4]
    b.add(crane_rtg(trolley=8.6, hoist=6.2, container=40), at=(x_r1, RTG_ROWS_Y[0], 0),
          name="rtg_1", parent=G["yard"])
    _tractor_set(b, (x_r1 + off, RTG_ROWS_Y[0] + lane_dy, 0), 0, "none", "tt_6", G["yard"])
    # RTG 2: back row, east block, trolley over row 2 of bay 2, box just lifted out of that column
    b.add(crane_rtg(trolley=round(RTG_ROW_DY[1], 2), hoist=17.5, container=40), at=(rtg_bay_x[(1, 1)][1], RTG_ROWS_Y[1], 0),
          name="rtg_2", parent=G["yard"])
    b.add(truck_articulated(), at=(-50.0, RTG_ROWS_Y[1] + lane_dy, 0), rot=(0, 0, 180), name="truck_1",
          parent=G["yard"])

    # ------------------------------------------------------------------ straddle-carrier block
    sy0, sp = 14.0, 4.8
    _block(b, "straddle_block", (25.0, sy0), rows=8, bays=5, tiers=2, row_pitch=sp, seed=21, parent=G["straddle"])
    # SC 1 leaving a line of the block with a box lifted clear of the 2-high lines
    b.add(straddle_carrier(lift=6.2), at=(66.0, sy0 + 1.5 * sp, 0), name="straddle_1", parent=G["straddle"])
    # SC 2 picking a box off the ground at the quay-side hand-over area; two more boxes waiting there
    b.add(straddle_carrier(lift=0.6), at=(84.0, sy0 - 2.5 * sp, 0), rot=(0, 0, 180), name="straddle_2",
          parent=G["straddle"])
    # SC 3 running loaded between the quay and the block (box from STS 3)
    b.add(straddle_carrier(lift=3.2), at=(112.0, -10.0, 0), rot=(0, 0, 90), name="straddle_3",
          parent=G["straddle"])
    for i, k in enumerate((0, 2)):
        b.add(stack_column(tiers=1, length=40, seed=4 + i), at=(84.0, sy0 + (k - 0.5) * sp, 0),
              name=f"handover_box_{i + 1}", parent=G["straddle"])

    # ------------------------------------------------------------------ empties block
    ex, ey = 130.0, 22.0
    eblk = stack_container(rows=2, tiers=4, bays=1, seed=31, high_cube=0.0)
    L40 = STD["CONT_L40"] + 0.6
    b.add(eblk, at=(ex, ey, 0), name="empties_block_a", parent=G["empties"])          # middle bay
    _block(b, "empties_block_b", (ex - L40, ey), rows=2, bays=1, tiers=4, seed=33,     # west bay
           set_h={(0, 1): 3}, parent=G["empties"])
    _block(b, "empties_block_c", (ex + L40, ey), rows=2, bays=1, tiers=4, seed=35,     # east bay
           set_h={(0, 1): 3}, parent=G["empties"])
    # reach stacker on the +Y side facing -Y, setting a box down as the 4th tier of the near row
    rs = reach_stacker(boom_angle=45.0, extend=4.0)
    b.add(rs, at=(ex - L40, ey + 1.42 + sock(rs, "load").x, 0), rot=(0, 0, -90),
          name="reach_stacker", parent=G["empties"])
    # side-lift empty handler also on the camera-facing +Y side, at the east bay, topping its near row
    fl = forklift_heavy(lift=8.6)
    b.add(fl, at=(ex + L40, ey + 1.42 + sock(fl, "load").x, 0), rot=(0, 0, -90),
          name="forklift_heavy", parent=G["empties"])

    # tractor pool + parked trailers in front of the workshop
    # (workshop at x 162..202, y -6..18, doors facing +Y)
    for i, (x, y, yaw) in enumerate(((172.0, 24.0, -90), (192.0, 25.5, -90), (156.0, 33.0, 180),
                                     (156.0, 37.5, 180))):
        b.add(tractor_terminal(), at=(x, y, 0), rot=(0, 0, yaw), name=f"tractor_pool_{i + 1}", parent=G["empties"])
    for i in range(3):
        b.add(trailer_skeletal(coupled=False), at=(149.0, 6.0 + 4.0 * i, STD["FIFTH_WHEEL_Z"]), rot=(0, 0, 180),
              name=f"trailer_pool_{i + 1}", parent=G["empties"])

    # ------------------------------------------------------------------ rail siding + RMG
    rail_x0, rail_x1 = -204.0, X1
    n = int((rail_x1 - rail_x0) // 24.0)
    for i in range(n):
        b.add(track_rail(length=24.0), at=(rail_x0 + 12.0 + 24.0 * i, RAIL_Y, 0), name=f"track_{i + 1}",
              parent=G["rail"])
    b.add(scenery_port_bufferstop(), at=(rail_x0 + 3.4, RAIL_Y, STD["RAIL_TOP"]), name="buffer_stop",
          parent=G["rail"])
    for i, x in enumerate((-170.0, -110.0)):
        b.add(track_cranerail(length=60.0, gauge=RMG_GAUGE), at=(x, RMG_Y, 0), name=f"rmg_rail_{i + 1}",
              parent=G["rail"])
    _block(b, "rmg_block", (-140.0, RMG_Y - 2.1), rows=6, bays=8, tiers=4, seed=41, parent=G["rail"])
    # train: wagons from the buffer stop eastwards, shunter at the east end
    loads = ["40", "20+20", None, "40hc", "40"]
    x = rail_x0 + 3.4 + 8.0
    wag = None
    for i, ld in enumerate(loads):
        wag = wagon_container(load=ld)
        half = sock(wag, "coupler_front").x
        x += half
        b.add(wag, at=(x, RAIL_Y, STD["RAIL_TOP"]), name=f"wagon_{i + 1}", parent=G["rail"])
        x += half
    sh = loco_shunter()
    x += sock(sh, "coupler_front").x
    b.add(sh, at=(x, RAIL_Y, STD["RAIL_TOP"]), name="shunter", parent=G["rail"])
    # RMG over the empty wagon (3rd), lifting a box off it
    x_empty = rail_x0 + 3.4 + 8.0 + 15.1 * 2.5
    b.add(crane_rmg(trolley=11.5, hoist=7.5, container=40), at=(x_empty, RMG_Y, 0.02), name="rmg",
          parent=G["rail"])

    # ------------------------------------------------------------------ road traffic + gate
    # inbound truck queueing at the gate barrier (outside the fence), one just processed heading in
    b.add(truck_articulated(load="40hc"), at=(201.5, (ROAD_Y[0] + ROAD_Y[1]) / 2 + 2.25, 0), rot=(0, 0, 180),
          name="truck_2", parent=G["gate"])
    b.add(truck_articulated(load="40"), at=(158.0, (ROAD_Y[0] + ROAD_Y[1]) / 2 + 6.75, 0), rot=(0, 0, 180),
          name="truck_4", parent=G["gate"])
    b.add(truck_articulated(load="none"), at=(60.0, ROAD_Y[0] + 2.0, 0), name="truck_3", parent=G["gate"])
    gx = 181.2
    b.add(scenery_port_gatehouse(lanes=4, lane_w=4.5), at=(gx, (ROAD_Y[0] + ROAD_Y[1]) / 2, 0), name="gatehouse",
          parent=G["gate"])
    # office between the road and the rail siding, entrance (+X of the part) facing the road (-Y)
    b.add(scenery_port_office(length=26.0), at=(186.0, 88.0, 0), rot=(0, 0, -90), name="office", parent=G["gate"])
    shed = scenery_port_shed(length=40.0, width=24.0, height=16.0)
    b.add(shed, at=(182.0, 6.0, 0), name="workshop", parent=G["gate"])
    for i, (x, y, yaw, fn) in enumerate(((166.0, 84.0, 90, pickup), (170.0, 84.0, 90, van),
                                          (174.0, 84.0, 90, pickup), (162.0, 28.0, 0, van))):
        b.add(fn(), at=(x, y, 0), rot=(0, 0, yaw), name=f"light_vehicle_{i + 1}", parent=G["gate"])

    # fence: along the back (y) edge and the east edge, gaps for road and rail
    fy = Y1 - 3.0
    for i in range(int((X1 - X0 - 6) // 30)):
        b.add(scenery_port_fence(length=30.0), at=(X0 + 3.0 + 15.0 + 30.0 * i, fy, 0), rot=(0, 0, 180),
              name=f"fence_n_{i + 1}", parent=G["gate"])
    fx = X1 - 3.0
    for i, (ya, yb) in enumerate(((-18.0, ROAD_Y[0] - 2.0), (ROAD_Y[1] + 2.0, RAIL_Y - 5.0), (RAIL_Y + 5.0, fy))):
        ln = yb - ya
        b.add(scenery_port_fence(length=ln), at=(fx, (ya + yb) / 2, 0), rot=(0, 0, 90), name=f"fence_e_{i + 1}",
              parent=G["gate"])

    # ------------------------------------------------------------------ high masts
    masts = [(-107.5, 16.0), (-22.0, 16.0), (98.0, 16.0), (-107.5, 74.0), (0.0, 74.0), (110.0, 74.0),
             (150.0, -16.0), (-180.0, -18.0)]
    for i, (x, y) in enumerate(masts):
        b.add(pylon_light(height=30.0), at=(x, y, 0), rot=(0, 0, 0), name=f"high_mast_{i + 1}", parent=G["lights"])

    b.socket("berth", at=(0, FACE_Y - 1.92, WATER_Z))
    b.socket("gate", at=(gx, (ROAD_Y[0] + ROAD_Y[1]) / 2, 0))
    b.socket("rail_end", at=(rail_x0, RAIL_Y, STD["RAIL_TOP"]))
