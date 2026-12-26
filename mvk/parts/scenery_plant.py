"""mvk.parts.scenery_plant -- static scenery for the industrial-plant dioramas
(S.Plant.Concrete in mvk/scenarios/concrete_plant.py, S.Plant.Smelter in mvk/scenarios/smelter.py).

Everything here is low-poly static geometry at 0.3-1 m detail, in the scenery materials 'concrete',
'terrain', 'water' plus the usual clay tints.  Conventions as the rest of the kit: metres, +X front,
+Y left, +Z up; every item documents its ORIGIN, extent and sockets.

  P.Scenery.Slab          ground / yard slab (any material)
  P.Scenery.Road          asphalt road strip with centre dashes
  P.Scenery.Silo          cement silo on four legs, filter cap, cage ladder, fill pipe
  P.Scenery.Screw         inclined screw conveyor tube (silo -> weigh hopper)
  P.Scenery.BatchTower    ready-mix batching tower with a drive-through truck loading bay
  P.Scenery.PushWalls     concrete aggregate storage bays (push walls)
  P.Scenery.Weighbridge   truck weighbridge with ramps
  P.Scenery.Tank          vertical storage tank (water, fuel, gas)
  P.Scenery.Cabin         portable site cabin / control room
  P.Scenery.Building      flat-roofed office / lab / substation block
  P.Scenery.WashoutPit    truck washout / settling basin
  P.Scenery.Shed          long portal-frame industrial shed with roof monitor, doors, skylights
  P.Scenery.Stack         tall chimney with platform and ladder
  P.Scenery.FlareStack    guyed gas flare with knock-out drum (a point light at the tip)
  P.Scenery.Welder        pipe welding on trestles: welder, engine-driven set (a point light at the arc)
  P.Scenery.BagHouse      fume-extraction bag-house filter with hoppers, fan and short stack
  P.Scenery.Duct          straight round gas duct, optionally on trestles
  P.Scenery.ScrapHeap     ragged heap of scrap metal with debris (also a wagon / bucket fill)
  P.Scenery.ScrapBucket   scrap charging bucket standing on the floor
  P.Scenery.BufferStop    rail end stop
  P.Scenery.Fence         post-and-rail security fence run
  P.Scenery.ConveyorBent  lattice support bent for an elevated conveyor
  P.Scenery.ConveyorTruss open Warren-truss conveyor bridge for a long clear span
  P.Scenery.Sling         2- or 4-leg wire-rope lifting sling (crane hook -> load)
  P.Load.Coil             steel coil (eye horizontal), optional timber cradle
  P.Load.Ingots           stack of strapped aluminium ingot bundles
  P.Load.Billets          strapped bundle of square steel billets on dunnage
  P.Load.Ladle            steel / slag ladle on its stand (an SPMT load)
"""
import random
from math import radians, degrees, sin, cos, tan, pi, sqrt, atan2
from mvk.core import part, STD
from mvk.parts.structures import ladder, stairs


def _sgnpow(c, p):
    return (1 if c >= 0 else -1) * abs(c) ** p


def _openings_1d(u0, u1, holes):
    """Split the span u0..u1 into solid wall pieces around door openings.
    holes: [(centre, width, height)].  Returns [(ua, ub, z0, z1_or_None)] where z1 None = full height
    and z0 > 0 marks a lintel above an opening."""
    holes = sorted(holes)
    out, u = [], u0
    for c, w, h in holes:
        a, bb = max(u0, c - w / 2), min(u1, c + w / 2)
        if a > u:
            out.append((u, a, 0.0, None))
        out.append((a, bb, h, None))
        u = bb
    if u < u1:
        out.append((u, u1, 0.0, None))
    return out


# ------------------------------------------------------------------------------------------------
# ground
# ------------------------------------------------------------------------------------------------
@part("Scenery.Slab", show=[{}, dict(length=30.0, width=12.0, mat='terrain', thickness=0.5, kerb=0.0)])
def scenery_slab(b, length=40.0, width=30.0, thickness=0.25, mat='concrete', kerb=0.15):
    """Flat ground slab: a yard pavement, an earth base plate under a whole diorama, a stockyard floor.
    ORIGIN: centre of the TOP face (z=0 is the walking surface).
    Extent: x +-length/2, y +-width/2, z -thickness..0 (kerb up to +kerb).
    Params: mat (any MATS key: 'concrete', 'terrain', 'dark' ...), kerb = height of a 0.3 m edge kerb
      (0 = none).
    Sockets: top (origin)."""
    L, W, t = float(length), float(width), float(thickness)
    m = b.buf()
    m.box((L, W, t), at=(0, 0, -t / 2), mat=mat)
    if kerb > 0:
        k = 0.3
        for s in (-1, 1):
            m.box((L, k, kerb), at=(0, s * (W / 2 - k / 2), 0), origin='b', mat='concrete')
            m.box((k, W - 2 * k, kerb), at=(s * (L / 2 - k / 2), 0, 0), origin='b', mat='concrete')
    b.commit("slab", m)
    b.socket("top")


@part("Scenery.Road", show=[{}, dict(length=20.0, width=7.0, marking=False)])
def scenery_road(b, length=40.0, width=8.0, marking=True):
    """Asphalt haul road strip ('dark') with dashed white centre line and pale edge lines.
    ORIGIN: centre of the road surface at ground level; runs along X.
    Extent: x +-length/2, y +-width/2, z -0.1..+0.02 (lines +0.03).
    Sockets: start (-L/2,0,0), end (+L/2,0,0)."""
    L, W = float(length), float(width)
    m = b.buf()
    m.box((L, W, 0.12), at=(0, 0, -0.04), mat='dark')
    if marking:
        n = max(1, int(L // 9.0))
        for i in range(n):
            x = -L / 2 + (i + 0.5) * L / n
            m.box((3.0, 0.15, 0.012), at=(x, 0, 0.026), mat='body')
        for s in (-1, 1):
            m.box((L, 0.12, 0.012), at=(0, s * (W / 2 - 0.3), 0.026), mat='body')
    b.commit("road", m)
    b.socket("start", at=(-L / 2, 0, 0))
    b.socket("end", at=(L / 2, 0, 0))


# ------------------------------------------------------------------------------------------------
# concrete plant
# ------------------------------------------------------------------------------------------------
@part("Scenery.Silo", show=[{}, dict(d=3.0, barrel=10.0, leg_h=4.2)])
def scenery_silo(b, d=3.6, barrel=14.0, leg_h=4.8, fill_side=0.0, ladder_side=90.0):
    """Cement / fly-ash storage silo (~80 t) on four braced legs: discharge cone with butterfly valve,
    banded barrel, shallow cone roof with a dust-filter cap, relief valve and handrail, cage ladder from
    the ground to the roof, pneumatic fill pipe down the side to a tanker coupling.
    ORIGIN: ground, on the silo axis.
    Extent: radius d/2 (+0.2 pipe, +0.95 ladder cage), z 0 .. leg_h + 0.6 d + barrel + ~1.6 (filter).
    Params: d, barrel (cylindrical height), leg_h (cone bottom above ground), fill_side / ladder_side =
      bearing in degrees (0 = +X, 90 = +Y) of the fill pipe and ladder.
    Sockets: outlet (bottom of the discharge valve), fill (tanker hose coupling, 1.0 m up), roof
      (top centre of the roof cone), top (top of the filter)."""
    R = d / 2
    ch = 0.6 * d
    z0, z1 = leg_h, leg_h + ch
    z2 = z1 + barrel
    zr = z2 + 0.35
    m = b.buf()
    m.lathe([(0.0, z0), (0.28, z0), (R, z1)], axis='Z', segs=16, mat='body')
    m.lathe([(R, z1), (R, z2)], axis='Z', segs=16, mat='body', caps=False)
    m.lathe([(R + 0.06, z2), (0.5, zr), (0.0, zr)], axis='Z', segs=16, mat='body', smooth=False)
    m.cyl(R + 0.09, 0.4, axis='Z', at=(0, 0, z1 + 0.1), segs=16, mat='metal')        # leg ring beam
    nb = max(1, int(barrel // 3.5))
    for i in range(1, nb + 1):
        m.cyl(R + 0.04, 0.12, axis='Z', at=(0, 0, z1 + barrel * i / (nb + 1)), segs=16, mat='metal')
    # legs and bracing
    rl = R * 0.95
    feet = [(rl * cos(radians(45 + 90 * k)), rl * sin(radians(45 + 90 * k))) for k in range(4)]
    for x, y in feet:
        m.box((0.32, 0.32, z1 + 0.3), at=(x, y, 0), origin='b', mat='metal')
        m.box((0.8, 0.8, 0.3), at=(x, y, 0), origin='b', mat='concrete')
    for k in range(4):
        (xa, ya), (xb, yb) = feet[k], feet[(k + 1) % 4]
        m.beam((xa, ya, 0.6), (xb, yb, z0 - 0.4), 0.12, mat='metal')
        m.beam((xb, yb, 0.6), (xa, ya, z0 - 0.4), 0.12, mat='metal')
        m.beam((xa, ya, z0 - 0.3), (xb, yb, z0 - 0.3), 0.18, mat='metal')
    # valve under the cone
    m.box((0.5, 0.5, 0.45), at=(0, 0, z0 - 0.45), origin='b', mat='dark')
    # roof furniture: dust filter, relief valve, handrail
    m.box((1.3, 1.3, 1.1), at=(-0.2, -0.2, zr - 0.05), origin='b', mat='metal')
    m.cyl(0.35, 0.5, axis='Z', at=(-0.2, -0.2, zr + 1.3), segs=8, mat='metal')
    m.cyl(0.22, 0.5, axis='Z', at=(0.6, 0.55, zr), segs=8, mat='accent')
    ring = [(0.92 * R * cos(2 * pi * i / 10), 0.92 * R * sin(2 * pi * i / 10), z2 + 0.08) for i in range(11)]
    m.handrail(ring, h=1.0, post_every=3.0)
    # fill pipe on bearing fill_side
    fp = b.buf()
    fp.pipe([(R + 0.18, 0, 1.0), (R + 0.18, 0, z2 + 0.2), (R - 0.35, 0, zr + 0.1)], 0.07, mat='metal')
    fp.box((0.25, 0.25, 0.3), at=(R + 0.18, 0, 1.0), mat='dark')
    for i in range(1, 5):
        fp.box((0.2, 0.06, 0.06), at=(R + 0.09, 0, z1 + (z2 - z1) * i / 5), mat='metal')
    m.merge(fp, rot=(0, 0, fill_side))
    b.commit("silo", m)
    a = radians(ladder_side)
    b.add(ladder(height=round(z2, 1), cage=True), at=(R * cos(a), R * sin(a), 0), rot=(0, 0, ladder_side),
          name="ladder")
    af = radians(fill_side)
    b.socket("outlet", at=(0, 0, z0 - 0.45))
    b.socket("fill", at=((R + 0.18) * cos(af), (R + 0.18) * sin(af), 1.0), rot=(0, 0, fill_side))
    b.socket("roof", at=(0, 0, zr))
    b.socket("top", at=(-0.2, -0.2, zr + 1.55))


@part("Scenery.Screw", show=[{}, dict(length=6.0, d=0.27)])
def scenery_screw(b, length=12.0, d=0.32):
    """Tubular screw conveyor (cement auger) with flanged joints, inlet boot and geared motor head.
    ORIGIN: centre of the inlet boot (the low end), tube runs along +X (rotate the instance to incline it).
    Extent: x -0.3..length+0.5, radius d/2 (+0.35 motor), boot hangs 0.45 below.
    Sockets: inlet (origin), outlet (length, 0, 0)."""
    L = float(length)
    m = b.buf()
    m.tube((0, 0, 0), (L, 0, 0), d / 2, mat='metal', segs=8)
    n = max(1, int(L // 3.0))
    for i in range(1, n + 1):
        m.cyl(d / 2 + 0.05, 0.08, axis='X', at=(L * i / (n + 1), 0, 0), segs=8, mat='metal')
    m.box((0.55, 0.55, 0.55), at=(0, 0, -0.15), mat='metal')               # inlet boot
    m.box((0.5, 0.5, 0.45), at=(L, 0, -0.3), mat='metal')                  # outlet spout
    m.box((0.55, 0.4, 0.4), at=(L + 0.3, 0, 0), mat='dark')                # gearbox
    m.cyl(0.18, 0.5, axis='X', at=(L + 0.7, 0, 0), segs=8, mat='accent')   # motor
    b.commit("screw", m)
    b.socket("inlet")
    b.socket("outlet", at=(L, 0, 0))


@part("Scenery.BatchTower", show=[{}])
def scenery_batch_tower(b, length=9.0, width=7.0, clear=4.7, deck=6.6, height=22.0, chute=4.35, open_xp=False):
    """Ready-mix batching tower: an open steel trestle with a drive-through truck loading bay (trucks pass
    along Y under the charging chute), a concrete mixer-floor deck with handrails, a clad mixer house with
    a glazed control room, a wider clad aggregate-bin section above, a conveyor head house on the roof and
    an access stair on the +X side.
    ORIGIN: ground, centre of the loading bay (directly under the charging chute).
    Extent: x -length/2-1.2 .. length/2+2.2 (stair), y +-(width/2+1.2), z 0..height+3.
    Params: length (x), width (y, along the truck lane), clear (headroom under the portal beams), deck (mixer
      floor level), height (roof level), chute (bottom of the charging chute; a V.Truck.Mixer hopper top is
      3.85 m), open_xp = leave the +X face of the loading bay unbraced below the deck (only short knee
      braces under the deck edge) so the truck under the chute can be seen from a +X iso camera.
    Sockets: discharge (bottom of the charging chute), belt_in (where an inclined aggregate conveyor's head
      pulley belongs, inside the roof head house, conveyor arriving from +X), screw_in (cement screw entry on
      the -X face of the mixer house), deck (+X edge of the mixer floor), roof (roof centre)."""
    L, W = float(length), float(width)
    m = b.buf()
    cx, cy = L / 2 - 0.2, W / 2 - 0.2
    # trestle
    for sx in (-1, 1):
        for y in (-cy, 0.0, cy):
            m.box((0.4, 0.4, deck - 0.3), at=(sx * cx, y, 0), origin='b', mat='metal')
            m.box((0.9, 0.9, 0.25), at=(sx * cx, y, 0), origin='b', mat='concrete')
        for ya, yb in ((-cy, 0.0), (0.0, cy)):                          # X-bracing on the closed sides
            if open_xp and sx > 0:                                       # knee braces only
                m.beam((sx * cx, ya, deck - 1.8), (sx * cx, (ya + yb) / 2, deck - 0.35), 0.14, mat='metal', up=(1, 0, 0))
                m.beam((sx * cx, yb, deck - 1.8), (sx * cx, (ya + yb) / 2, deck - 0.35), 0.14, mat='metal', up=(1, 0, 0))
                continue
            m.beam((sx * cx, ya, 0.5), (sx * cx, yb, deck - 0.5), 0.14, mat='metal', up=(1, 0, 0))
            m.beam((sx * cx, yb, 0.5), (sx * cx, ya, deck - 0.5), 0.14, mat='metal', up=(1, 0, 0))
    for sy in (-1, 1):                                                    # portal beams over the lane
        m.box((L, 0.4, 0.6), at=(0, sy * cy, clear + 0.3), mat='accent')
        for sx in (-1, 1):
            m.beam((sx * cx, sy * cy, clear + 0.6), (sx * (cx - 1.4), sy * cy, deck - 0.3), 0.14, mat='metal',
                   up=(0, 1, 0))
    # deck + rails
    m.box((L + 2.4, W + 2.4, 0.3), at=(0, 0, deck - 0.15), mat='concrete')
    ex, ey = L / 2 + 1.15, W / 2 + 1.15
    m.handrail([(ex, -ey + 1.0, deck), (ex, -ey, deck), (-ex, -ey, deck), (-ex, ey, deck), (ex, ey, deck),
                (ex, ey - 1.1, deck)], post_every=2.0)
    # charging hopper + chute
    hz0 = chute + 1.0
    m.box((1.1, 1.1, deck - 0.3 - hz0), at=(0, 0, hz0), origin='b', mat='metal',
          taper=(L * 0.45 / 1.1, W * 0.45 / 1.1))
    m.cyl(0.36, 0.7, axis='Z', at=(0, 0, hz0 - 0.35), segs=10, mat='metal')
    m.cyl(0.32, 0.3, axis='Z', r2=0.36, at=(0, 0, chute + 0.15), segs=10, mat='dark')
    # mixer house, bin skirt, bin section
    z = deck
    hL, hW = L - 1.0, W - 1.0
    m.box((hL, hW, 5.0), at=(0, 0, z), origin='b', mat='body')
    m.box((hL - 0.6, 0.04, 1.2), at=(0, hW / 2 + 0.02, z + 1.3), origin='b', mat='glass')
    m.box((0.04, hW - 0.8, 1.2), at=(hL / 2 + 0.02, 0, z + 1.3), origin='b', mat='glass')
    m.box((0.06, 1.0, 2.2), at=(hL / 2 + 0.03, hW / 2 - 0.9, z), origin='b', mat='dark')      # door
    bL, bW = L + 0.6, W + 0.6
    m.box((hL, hW, 1.6), at=(0, 0, z + 5.0), origin='b', mat='body', taper=(bL / hL, bW / hW))
    zb = z + 6.6
    m.box((bL, bW, height - zb), at=(0, 0, zb), origin='b', mat='body')
    for zz in (zb + 0.1, zb + (height - zb) * 0.5, height - 0.3):
        m.box((bL + 0.08, bW + 0.08, 0.18), at=(0, 0, zz), mat='metal')
    for sx in (-1, 1):                                                   # vertical corner posts
        for sy in (-1, 1):
            m.box((0.3, 0.3, height - zb), at=(sx * (bL / 2), sy * (bW / 2), zb), origin='b', mat='metal')
    m.box((bL + 0.3, bW + 0.3, 0.25), at=(0, 0, height), origin='b', mat='metal')               # roof
    # roof head house (conveyor arrives from +X), dust filter, vents
    hh = (4.0, 3.0, 2.9)
    m.box(hh, at=(bL / 2 - hh[0] / 2, 0, height + 0.25), origin='b', mat='body')
    m.extrude([(-1.6, 0), (1.6, 0), (0, 0.5)], hh[0] + 0.2, plane='YZ', at=(bL / 2 - hh[0] / 2, 0, height + 3.15),
              mat='metal')
    m.box((1.6, 1.6, 1.8), at=(-bL / 2 + 1.4, -bW / 2 + 1.4, height + 0.25), origin='b', mat='metal')
    m.cyl(0.3, 1.2, axis='Z', at=(-bL / 2 + 1.4, -bW / 2 + 1.4, height + 2.6), segs=8, mat='metal')
    m.handrail([(-bL / 2 + 0.1, -bW / 2 + 0.1, height + 0.25), (-bL / 2 + 0.1, bW / 2 - 0.1, height + 0.25),
                (bL / 2 - hh[0] - 0.2, bW / 2 - 0.1, height + 0.25)], post_every=2.5)
    # stair on +X: climbs +Y outside the deck, lands on a short bridge to the deck corner
    run = deck * 1.15
    xs = L / 2 + 1.2 + 0.55
    m.box((1.2, 1.1, 0.25), at=(xs - 0.25, W / 2 + 1.2 - 0.55, deck - 0.125), mat='metal')
    b.commit("tower", m)
    for s, n in ((1, "l"), (-1, "r")):                  # under the portal beams, onto the truck lane
        b.light("bay_" + n, "flood", at=(0, s * (cy + 0.3), clear + 0.2), pitch=-50, yaw=s * 90, range=20)
    b.add(stairs(rise=round(deck, 2), run=round(run, 2), width=0.9),
          at=(xs, W / 2 + 1.2 - 1.1 - run, 0), rot=(0, 0, 90), name="stair")
    b.socket("discharge", at=(0, 0, chute))
    b.socket("belt_in", at=(bL / 2 - 1.3, 0, height + 1.4))
    b.socket("screw_in", at=(-hL / 2, 0, deck + 4.2))
    b.socket("deck", at=(L / 2 + 1.2, 0, deck))
    b.socket("roof", at=(0, 0, height + 0.25))


@part("Scenery.PushWalls", show=[{}, dict(bays=2, bay_w=8.0, depth=9.0, height=3.2)])
def scenery_push_walls(b, bays=4, bay_w=10.0, depth=13.0, height=4.0, t=0.6):
    """Aggregate storage bays: interlocking concrete-block push walls -- a back wall and stepped dividers
    (full height for the rear 70 %, then one block lower to the mouth), open to +Y for loaders and tipping
    trucks.  Block coursing is shown as shallow grooves on the bay faces.
    ORIGIN: ground, centre of the open front line; the back wall's inner face is at y=-depth.
    Extent: x +-(bays*bay_w/2 + t/2), y -depth-t .. 0, z 0..height.
    Sockets: bay0 .. bay<n-1> (centre of each bay floor), front (origin)."""
    n = int(bays)
    Wt = n * bay_w
    m = b.buf()
    m.box((Wt + t, t, height), at=(0, -depth - t / 2, 0), origin='b', mat='concrete')
    hb = 0.8                                                             # block course height
    for i in range(n + 1):
        x = -Wt / 2 + i * bay_w
        prof = [(-depth, 0), (0, 0), (0, height - 2 * hb), (-depth * 0.3, height - 2 * hb),
                (-depth * 0.3, height - hb), (-depth * 0.6, height - hb), (-depth * 0.6, height), (-depth, height)]
        m.extrude(prof, t, plane='YZ', at=(x, 0, 0), mat='concrete')
    for k in range(1, int(height / hb)):                                 # coursing grooves on the back wall
        m.box((Wt - 0.2, 0.03, 0.06), at=(0, -depth + 0.005, k * hb), mat='dark')
    b.commit("walls", m)
    for i in range(n):
        b.socket(f"bay{i}", at=(-Wt / 2 + (i + 0.5) * bay_w, -depth / 2, 0))
    b.socket("front")


@part("Scenery.Weighbridge", show=[{}])
def scenery_weighbridge(b, length=18.0, width=3.4, ramp=2.5, height=0.3):
    """Surface-mounted truck weighbridge: a steel deck on a concrete plinth with approach ramps at both ends,
    side guide kerbs and bollards at the corners.
    ORIGIN: ground, deck centre; runs along X.  Deck top at z=height.
    Extent: x +-(length/2+ramp), y +-(width/2+0.4), z 0..height (+1.0 bollards).
    Sockets: deck (deck centre at deck level)."""
    L, Wd, h = float(length), float(width), float(height)
    m = b.buf()
    m.box((L, Wd + 0.6, h - 0.05), origin='b', mat='concrete')
    m.box((L - 0.1, Wd, 0.05), at=(0, 0, h - 0.05), origin='b', mat='metal')
    for s in (-1, 1):
        m.extrude([(s * L / 2, 0), (s * (L / 2 + ramp), 0), (s * L / 2, h)], Wd + 0.6, plane='XZ', mat='concrete')
        m.box((L, 0.2, 0.25), at=(0, s * (Wd / 2 + 0.2), h), origin='b', mat='accent')
        for sx in (-1, 1):
            m.cyl(0.12, 1.0, axis='Z', at=(sx * (L / 2 + 0.3), s * (Wd / 2 + 0.5), 0.5), segs=8, mat='accent')
    b.commit("weighbridge", m)
    b.socket("deck", at=(0, 0, h))


@part("Scenery.Tank", show=[{}, dict(d=3.0, height=6.0, roof='dome')])
def scenery_tank(b, d=6.0, height=8.0, roof='cone', ladder_side=0.0, plinth=0.3):
    """Vertical cylindrical storage tank (process water, fuel oil, LPG buffer) on a concrete ring plinth,
    with stiffener bands, roof handrail, cage ladder, inlet / outlet nozzles.
    ORIGIN: ground, tank axis.
    Extent: radius d/2+0.3 (ladder +1.0), z 0..plinth+height+roof rise (0.1 d cone, 0.25 d dome).
    Params: roof 'cone' | 'dome' | 'flat'; ladder_side bearing in degrees.
    Sockets: top (roof apex), outlet (nozzle at the foot on bearing ladder_side+180), roof_edge."""
    R = d / 2
    z0, z1 = plinth, plinth + height
    m = b.buf()
    m.cyl(R + 0.3, plinth, axis='Z', at=(0, 0, plinth / 2), segs=16, mat='concrete')
    m.lathe([(R, z0), (R, z1)], axis='Z', segs=18, mat='body', caps=False)
    if roof == 'dome':
        prof = [(R, z1)] + [(R * cos(a), z1 + 0.25 * d * sin(a)) for a in (radians(30), radians(60))] + \
               [(0.0, z1 + 0.25 * d)]
        rise = 0.25 * d
    elif roof == 'flat':
        prof, rise = [(R, z1), (0.0, z1)], 0.0
    else:
        prof, rise = [(R, z1), (0.0, z1 + 0.1 * d)], 0.1 * d
    m.lathe(prof, axis='Z', segs=18, mat='body', smooth=(roof == 'dome'))
    m.lathe([(0.0, z0 + 0.02), (R, z0 + 0.02)], axis='Z', segs=18, mat='body')
    for i in range(1, max(2, int(height // 3.0))):
        m.cyl(R + 0.04, 0.1, axis='Z', at=(0, 0, z0 + height * i / max(2, int(height // 3.0))), segs=18,
              mat='metal')
    ring = [(0.95 * R * cos(2 * pi * i / 12), 0.95 * R * sin(2 * pi * i / 12), z1 + 0.05) for i in range(13)]
    m.handrail(ring, h=1.0, post_every=3.0)
    a = radians(ladder_side + 180)
    m.cyl(0.25, 0.8, axis='X', at=((R + 0.35) * cos(a), (R + 0.35) * sin(a), z0 + 0.6), rot=(0, 0, ladder_side + 180),
          segs=8, mat='metal')
    m.box((0.5, 0.5, 0.8), at=((R + 0.85) * cos(a), (R + 0.85) * sin(a), 0), origin='b', mat='dark')
    b.commit("tank", m)
    al = radians(ladder_side)
    b.add(ladder(height=round(z1, 1), cage=True), at=(R * cos(al), R * sin(al), 0), rot=(0, 0, ladder_side),
          name="ladder")
    b.socket("top", at=(0, 0, z1 + rise))
    b.socket("roof_edge", at=(R * cos(al), R * sin(al), z1))
    b.socket("outlet", at=((R + 0.85) * cos(a), (R + 0.85) * sin(a), 0.4))


@part("Scenery.Cabin", show=[{}, dict(length=12.0, width=3.0, windows=5)])
def scenery_cabin(b, length=6.0, width=2.5, height=2.7, windows=3, door=True):
    """Portable site cabin / control room / weighbridge office: a raised steel box with a slightly
    overhanging roof, window row on the +Y face and +X end, door with steps, AC unit on the -X end.
    ORIGIN: ground, footprint centre.
    Extent: x +-length/2 (+0.5 AC), y +-width/2 (+1.0 steps), z 0..height+0.35.
    Sockets: door (foot of the steps), roof."""
    L, W, H = float(length), float(width), float(height)
    z0 = 0.35
    m = b.buf()
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((0.4, 0.4, z0), at=(sx * (L / 2 - 0.4), sy * (W / 2 - 0.3), 0), origin='b', mat='concrete')
    m.box((L, W, H - z0), at=(0, 0, z0), origin='b', mat='body')
    m.box((L + 0.2, W + 0.2, 0.12), at=(0, 0, H), origin='b', mat='metal')
    n = int(windows)
    dx = 1.4 if door else 0.0
    for i in range(n):
        x = -L / 2 + dx + (i + 0.5) * (L - dx - 0.3) / n + 0.0
        m.box((min(1.2, (L - dx) / n - 0.4), 0.04, 1.0), at=(x, W / 2 + 0.02, z0 + 1.0), origin='b', mat='glass')
    m.box((0.04, min(1.4, W - 0.8), 1.0), at=(L / 2 + 0.02, 0, z0 + 1.0), origin='b', mat='glass')
    if door:
        m.box((0.9, 0.05, 2.05), at=(-L / 2 + 0.75, W / 2 + 0.025, z0), origin='b', mat='dark')
        for k in range(2):
            m.box((1.1, 0.35, 0.05), at=(-L / 2 + 0.75, W / 2 + 0.2 + 0.3 * (1 - k), z0 * (k + 1) / 2.4),
                  mat='metal')
    m.box((0.5, 0.8, 0.7), at=(-L / 2 - 0.25, 0, z0 + 1.2), origin='b', mat='metal')
    b.commit("cabin", m)
    b.light("door", "wall", at=(-L / 2 + 0.75, W / 2 + 0.1, H - 0.1), pitch=-55, yaw=90)
    b.socket("door", at=(-L / 2 + 0.75, W / 2 + 0.8, 0))
    b.socket("roof", at=(0, 0, H + 0.12))


@part("Scenery.Building", show=[{}, dict(length=12.0, width=8.0, storeys=1, storey_h=5.0)])
def scenery_building(b, length=20.0, width=10.0, storeys=2, storey_h=3.6, parapet=0.8, plant=True):
    """Flat-roofed concrete block building: site office, laboratory, switch room, workshop annex.  Continuous
    window band on every storey and face, entrance canopy on +Y, parapet, rooftop plant boxes.
    ORIGIN: ground, footprint centre.
    Extent: x +-length/2, y +-width/2 (+1.5 canopy), z 0..storeys*storey_h+parapet (+1.4 plant).
    Sockets: roof (roof centre), entrance (ground, in front of the door)."""
    L, Wd = float(length), float(width)
    H = int(storeys) * storey_h
    m = b.buf()
    m.box((L, Wd, H + parapet - 0.05), origin='b', mat='concrete')      # stop short of the coping top (no coplanar faces)
    m.box((L + 0.1, Wd + 0.1, 0.25), at=(0, 0, H + parapet - 0.25), origin='b', mat='metal')
    for k in range(int(storeys)):
        z = k * storey_h + 1.0
        hh = min(1.5, storey_h - 1.6)
        for s in (-1, 1):
            m.box((L - 1.2, 0.04, hh), at=(0, s * (Wd / 2 + 0.02), z), origin='b', mat='glass')
            m.box((0.04, Wd - 1.2, hh), at=(s * (L / 2 + 0.02), 0, z), origin='b', mat='glass')
    m.box((2.0, 0.05, 2.4), at=(L * 0.25, Wd / 2 + 0.03, 0), origin='b', mat='dark')
    m.box((3.0, 1.5, 0.15), at=(L * 0.25, Wd / 2 + 0.75, 2.8), mat='metal')
    if plant:
        m.box((min(4.0, L * 0.3), min(2.5, Wd * 0.4), 1.4), at=(-L * 0.2, 0, H), origin='b', mat='metal')
        m.box((1.5, 1.5, 0.9), at=(L * 0.2, -Wd * 0.15, H), origin='b', mat='metal')
    b.commit("building", m)
    b.light("door", "wall", at=(L * 0.25, Wd / 2 + 1.0, 2.7), pitch=-65, yaw=90)
    b.socket("roof", at=(0, 0, H))
    b.socket("entrance", at=(L * 0.25, Wd / 2 + 2.0, 0))


@part("Scenery.WashoutPit", show=[{}])
def scenery_washout_pit(b, length=12.0, width=7.0, wall=1.3, bays=2):
    """Truck washout / settling basin: concrete walls on three sides with low weir walls dividing settling
    bays, grey water and a slurry heap in the first bay, a low sill and a short apron ramp at the open +X
    end where mixer trucks reverse up to discharge their wash water.
    ORIGIN: ground, footprint centre.
    Extent: x -length/2 .. length/2+2 (apron), y +-width/2, z 0..wall.
    Sockets: apron (where a truck's rear should stop: +X end, ground)."""
    L, Wd, t = float(length), float(width), 0.35
    m = b.buf()
    m.box((L, Wd, 0.1), origin='b', mat='concrete')
    for s in (-1, 1):
        m.box((L, t, wall), at=(0, s * (Wd / 2 - t / 2), 0), origin='b', mat='concrete')
    m.box((t, Wd, wall), at=(-L / 2 + t / 2, 0, 0), origin='b', mat='concrete')
    m.box((t, Wd, 0.4), at=(L / 2 - t / 2, 0, 0), origin='b', mat='concrete')
    n = int(bays)
    for i in range(1, n + 1):
        x = L / 2 - L * i / (n + 1)
        m.box((t, Wd - 2 * t, wall * 0.7), at=(x, 0, 0), origin='b', mat='concrete')
    m.box((L - 2 * t, Wd - 2 * t, 0.02), at=(0, 0, wall * 0.55), origin='b', mat='water')
    m.box((L / (n + 1) * 0.8, Wd - 2 * t - 0.2, wall * 0.58), at=(L / 2 - L / (n + 1) * 0.5, 0, 0), origin='b',
          mat='cargo', taper=(0.4, 0.7))
    m.extrude([(L / 2, 0), (L / 2 + 2.0, 0), (L / 2, 0.4)], Wd, plane='XZ', mat='concrete')
    b.commit("pit", m)
    b.socket("apron", at=(L / 2 + 2.0, 0, 0))


# ------------------------------------------------------------------------------------------------
# smelter / steelworks
# ------------------------------------------------------------------------------------------------
@part("Scenery.Shed", show=[{}, dict(length=48.0, span=20.0, eave=10.0, monitor=0.0,
                                      doors=(('xp', 0.0, 6.0, 6.0), ('yp', -6.0, 8.0, 7.0)))])
def scenery_shed(b, length=120.0, span=36.0, eave=22.0, pitch=6.0, bay=10.0, monitor=0.25, skylights=True,
                 doors=()):
    """Long portal-frame industrial shed (melt shop, potroom, casthouse, rolling mill): clad side and gable
    walls with external steel pilasters at every frame line, a high glazing band, pitched roof with eave
    gutters and translucent skylight strips, and a continuous ridge ventilator ("roof monitor") with louvred
    sides.  Door openings are cut through the walls; nothing is modelled inside.
    ORIGIN: ground, centre of the floor plan.  Length along X, span along Y.
    Extent: x +-(length/2+0.5), y +-(span/2+0.9), z 0..ridge (+3.2 with the monitor);
      ridge = eave + span/2 * tan(pitch).
    Params: bay (frame spacing), monitor (ventilator width as a fraction of span, 0 = none),
      doors = tuple of (face, offset, width, height): face 'xp' / 'xn' = +X / -X gable (offset along y),
      'yp' / 'yn' = +Y / -Y side wall (offset along x).
    Sockets: door0, door1, ... (centre of each opening at ground level, on the wall plane), ridge (roof ridge
      centre), monitor_top, eave_l (+Y eave centre), eave_r (-Y eave centre)."""
    L, S, t = float(length), float(span), 0.25
    rise = S / 2 * tan(radians(pitch))
    ridge = eave + rise
    m = b.buf()
    holes = {'xp': [], 'xn': [], 'yp': [], 'yn': []}
    for face, off, w, h in doors:
        holes[face].append((float(off), float(w), float(h)))
    # side walls (+Y, -Y) with glazing band; gable walls (+X, -X)
    for face, sy in (('yp', 1), ('yn', -1)):
        for ua, ub, z0, _ in _openings_1d(-L / 2, L / 2, holes[face]):
            m.box((ub - ua, t, eave - z0), at=((ua + ub) / 2, sy * S / 2, z0), origin='b', mat='body')
        m.box((L - 2.0, 0.04, 1.6), at=(0, sy * (S / 2 + t / 2 + 0.02), eave - 3.4), origin='b', mat='glass')
        m.box((L + 0.6, 0.5, 0.35), at=(0, sy * (S / 2 + 0.3), eave - 0.2), origin='b', mat='metal')
    for face, sx in (('xp', 1), ('xn', -1)):
        for ua, ub, z0, _ in _openings_1d(-S / 2, S / 2, holes[face]):
            m.box((t, ub - ua, eave - z0), at=(sx * L / 2, (ua + ub) / 2, z0), origin='b', mat='body')
        m.extrude([(-S / 2, eave), (S / 2, eave), (0, ridge)], t, plane='YZ', at=(sx * L / 2, 0, 0), mat='body')
        m.box((0.04, S * 0.6, 1.4), at=(sx * (L / 2 + t / 2 + 0.02), 0, eave - 3.2), origin='b', mat='glass')
    # pilasters at frame lines (skipped in front of openings)
    nb = max(1, int(round(L / bay)))
    for i in range(nb + 1):
        x = -L / 2 + i * L / nb
        for face, sy in (('yp', 1), ('yn', -1)):
            if any(abs(x - c) < w / 2 + 0.5 for c, w, h in holes[face]):
                continue
            m.box((0.6, 0.45, eave - 0.2), at=(x, sy * (S / 2 + t / 2 + 0.22), 0), origin='b', mat='metal')
    for face, sx in (('xp', 1), ('xn', -1)):
        for y in (-S / 4, S / 4):
            if any(abs(y - c) < w / 2 + 0.5 for c, w, h in holes[face]):
                continue
            m.box((0.45, 0.6, eave + rise * 0.5 - 0.3), at=(sx * (L / 2 + t / 2 + 0.22), y, 0), origin='b',
                  mat='metal')
    # roof: profile in YZ extruded along X, overhang 0.6
    o, th = 0.6, 0.35
    ze = eave - o * tan(radians(pitch))
    prof = [(-S / 2 - o, ze), (0, ridge), (S / 2 + o, ze), (S / 2 + o, ze - th), (0, ridge - th),
            (-S / 2 - o, ze - th)]
    m.extrude(prof, L + 1.0, plane='YZ', mat='metal')
    if skylights:
        k = tan(radians(pitch))
        for i in range(nb):
            x = -L / 2 + (i + 0.5) * L / nb
            for s in (-1, 1):
                ya, yb = s * S * 0.18, s * S * 0.34
                za, zb = ridge - abs(ya) * k + 0.03, ridge - abs(yb) * k + 0.03
                w2 = min(2.0, L / nb * 0.35)
                v = [(x - w2, ya, za), (x + w2, ya, za), (x + w2, yb, zb), (x - w2, yb, zb)]
                m.raw(v, [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], mat='glass')
    if monitor > 0:
        mw = S * monitor
        mh = 3.0
        zm = ridge - mw / 2 * tan(radians(pitch))
        ml = L * 0.88
        for s in (-1, 1):
            m.box((ml, 0.2, mh), at=(0, s * mw / 2, zm), origin='b', mat='body')
            m.box((ml - 1.0, 0.06, mh * 0.6), at=(0, s * (mw / 2 + 0.12), zm + mh * 0.2), origin='b', mat='dark')
        for s in (-1, 1):
            m.extrude([(-mw / 2, zm), (mw / 2, zm), (mw / 2, zm + mh), (-mw / 2, zm + mh)], 0.2, plane='YZ',
                      at=(s * ml / 2, 0, 0), mat='body')
        mr = mw / 2 + 0.5
        m.extrude([(-mr, zm + mh - 0.1), (0, zm + mh + mr * 0.12), (mr, zm + mh - 0.1), (mr, zm + mh - 0.35),
                   (0, zm + mh + mr * 0.12 - 0.25), (-mr, zm + mh - 0.35)], ml + 0.8, plane='YZ', mat='metal')
        b.socket("monitor_top", at=(0, 0, zm + mh + mr * 0.12))
    else:
        b.socket("monitor_top", at=(0, 0, ridge))
    b.commit("shed", m)
    i = 0
    for face, off, w, h in doors:
        p = {'xp': (L / 2, off), 'xn': (-L / 2, off), 'yp': (off, S / 2), 'yn': (off, -S / 2)}[face]
        b.socket(f"door{i}", at=(p[0], p[1], 0))
        yaw = {'xp': 0, 'xn': 180, 'yp': 90, 'yn': -90}[face]
        b.light(f"door{i}", "flood", at=(p[0] + 0.6 * cos(radians(yaw)), p[1] + 0.6 * sin(radians(yaw)), h + 1.0), pitch=-60, yaw=yaw)
        i += 1
    b.socket("ridge", at=(0, 0, ridge))
    b.socket("eave_l", at=(0, S / 2, eave))
    b.socket("eave_r", at=(0, -S / 2, eave))


@part("Scenery.Stack", show=[{}, dict(height=30.0, d=2.4, platform=False)])
def scenery_stack(b, height=55.0, d=4.0, taper=0.75, platform=True):
    """Tall tapered steel / concrete chimney on a square plinth: soot-stained top band, two hazard bands, an
    access platform with handrail at 85 % height and a cage ladder, a breeching inlet stub at the foot.
    ORIGIN: ground, stack axis.
    Extent: radius d/2 (plinth +-0.8 d; ladder +1.0), z 0..height.
    Sockets: top (centre of the outlet), inlet (end of the breeching stub on +Y, its centre 0.12 height
      above ground), platform."""
    R0, R1 = d / 2, d / 2 * taper
    H = float(height)

    def r(z):
        return R0 + (R1 - R0) * z / H
    m = b.buf()
    m.box((1.6 * d, 1.6 * d, 1.2), origin='b', mat='concrete')
    m.lathe([(R0, 1.2), (r(H - 2.5), H - 2.5)], axis='Z', segs=16, mat='body', caps=False)
    m.lathe([(r(H - 2.5), H - 2.5), (R1, H), (R1 * 0.8, H), (R1 * 0.8, H - 0.5)], axis='Z', segs=16, mat='dark',
            caps=False)
    for zf in (0.7, 0.78):
        z = H * zf
        m.cyl(r(z) + 0.03, 1.6, axis='Z', r2=r(z + 1.6) + 0.03, at=(0, 0, z + 0.8), segs=16, mat='accent')
    zi = H * 0.12
    m.cyl(d * 0.32, R0 + 1.2, axis='Y', at=(0, (R0 + 1.2) / 2, zi), segs=12, mat='metal')
    zp = H * 0.85
    if platform:
        rp = r(zp) + 1.0
        m.cyl(rp, 0.15, axis='Z', at=(0, 0, zp - 0.075), segs=16, mat='metal')
        ring = [(rp * cos(2 * pi * i / 12), rp * sin(2 * pi * i / 12), zp) for i in range(13)]
        m.handrail(ring, h=1.1, post_every=3.0)
    b.commit("stack", m)
    lad = ladder(height=round(zp - 1.2, 1), cage=True)
    rl = r(zp / 2)
    b.add(lad, at=(rl, 0, 1.2), rot=(0, 0, 0), name="ladder")
    b.socket("top", at=(0, 0, H))
    b.socket("inlet", at=(0, R0 + 1.2, zi))
    b.socket("platform", at=(0, 0, zp))


@part("Scenery.FlareStack", show=[{}])
def scenery_flare_stack(b, height=28.0, d=0.6):
    """Gas flare: slender guyed riser with a wind-shielded burner tip, pilot gas line and a horizontal
    knock-out drum at the foot.  Lit: a point light burns just above the tip.
    ORIGIN: ground, riser axis.  Extent: x -1..+5 (drum), guys to radius 0.35 height, z 0..height.
    Sockets: tip (burner outlet), inlet (gas inlet flange on the drum's +X end)."""
    H, r = float(height), d / 2
    m = b.buf()
    m.box((2.0, 2.0, 0.5), origin='b', mat='concrete')
    m.cyl(r, H - 2.2, axis='Z', at=(0, 0, 0.5 + (H - 2.2) / 2), segs=10, mat='metal')
    m.lathe([(r, H - 1.8), (r * 1.7, H - 1.5), (r * 1.7, H - 0.2), (r * 1.2, H), (r * 0.9, H - 0.3)], axis='Z',
            segs=10, mat='dark', caps=False)
    m.tube((r + 0.12, 0, 0.5), (r + 0.12, 0, H - 1.0), 0.04, segs=5)                     # pilot gas line
    zg = 0.72 * H
    m.cyl(r + 0.12, 0.2, axis='Z', at=(0, 0, zg), segs=10, mat='accent')
    for i in range(3):
        a = radians(60 + 120 * i)
        foot = (0.35 * H * cos(a), 0.35 * H * sin(a), 0.3)
        m.box((0.9, 0.9, 0.5), at=(foot[0], foot[1], 0), origin='b', mat='concrete')
        m.tube((r * cos(a), r * sin(a), zg), foot, 0.035, segs=4)
    m.lathe([(0, -1.6), (0.5, -1.4), (0.65, -1.1), (0.65, 1.1), (0.5, 1.4), (0, 1.6)], axis='X', at=(3.0, 0, 1.5),
            segs=12, mat='body')
    for x in (2.1, 3.9):
        m.box((0.25, 1.1, 1.1), at=(x, 0, 0), origin='b', mat='concrete')
    m.tube((0, 0, 1.5), (1.6, 0, 1.5), 0.2, segs=8)
    b.commit("flare", m)
    b.light("flame", "flare", at=(0, 0, H + 0.8))
    b.socket("tip", at=(0, 0, H))
    b.socket("inlet", at=(4.6, 0, 1.5))


@part("Scenery.Welder", show=[{}])
def scenery_welder(b, pipe_d=0.6):
    """Site welding: a length of pipe on two trestles, a kneeling welder at the joint (+Y side) and an
    engine-driven welding set with its cable.  A point light burns at the arc.
    ORIGIN: ground under the joint; pipe along X.  Extent: x +-2.0, y -0.4..+2.9, z 0..1.4.
    Sockets: arc."""
    z = 0.75
    m = b.buf()
    m.cyl(pipe_d / 2, 4.0, axis='X', at=(0, 0, z), segs=12, mat='metal')
    m.cyl(pipe_d / 2 + 0.02, 0.06, axis='X', at=(0, 0, z), segs=12, mat='dark')            # the joint
    for x in (-1.3, 1.3):
        for s in (1, -1):
            m.beam((x, s * 0.45, 0), (x, s * 0.12, z - pipe_d / 2 + 0.05), 0.08, mat='accent', up=(1, 0, 0))
        m.box((0.1, 0.6, 0.08), at=(x, 0, z - pipe_d / 2 - 0.03), mat='accent')
    # welder, kneeling and leaning towards the joint
    m.box((0.32, 0.62, 0.2), at=(0, 1.02, 0), origin='b', mat='dark')
    m.box((0.32, 0.26, 0.4), at=(0, 0.86, 0.12), origin='b', mat='dark')
    m.box((0.42, 0.26, 0.55), at=(0, 0.92, 0.45), rot=(18, 0, 0), origin='b', mat='accent', taper=(0.9, 0.9))
    m.lathe([(0, -0.14), (0.12, -0.08), (0.13, 0.05), (0, 0.15)], axis='Z', at=(0, 0.72, 1.12), segs=8, mat='dark')
    for s in (1, -1):
        m.beam((s * 0.2, 0.78, 0.92), (s * 0.05, pipe_d / 2 + 0.12, z + 0.08), 0.1, mat='accent')
    # welding set and cable
    m.box((1.4, 0.7, 0.85), at=(-0.9, 2.5, 0.12), origin='b', mat='body')
    m.box((1.5, 0.8, 0.12), at=(-0.9, 2.5, 0), origin='b', mat='dark')
    m.box((0.02, 0.5, 0.4), at=(-0.19, 2.5, 0.4), origin='b', mat='dark')
    m.pipe([(-0.18, 2.4, 0.3), (0.5, 2.0, 0.03), (0.5, 1.2, 0.03), (0.2, 0.8, 0.5)], 0.025, mat='dark', segs=4)
    b.commit("welding", m)
    b.light("arc", "arc", at=(0, pipe_d / 2 + 0.12, z + 0.12))
    b.socket("arc", at=(0, pipe_d / 2 + 0.05, z + 0.05))


@part("Scenery.BagHouse", show=[{}])
def scenery_baghouse(b, length=24.0, width=11.0, height=17.0, cells=4, leg_h=4.5, fan=True):
    """Pulse-jet bag-house (fume extraction filter): a row of clad filter cells on a braced steel trestle,
    an inverted-pyramid dust hopper under each cell with rotary valves, a dirty-gas inlet manifold along the
    -Y side, a clean-air plenum on the roof with handrails and a cage ladder, and (fan=True) an induced-draught
    fan with a short discharge stack at the +X end.
    ORIGIN: ground, centre of the cell row.
    Extent: x -length/2-1 .. length/2+9 (fan & stack), y -width/2-2.2 .. width/2+1, z 0..height (+9 stack).
    Sockets: inlet (open end of the manifold at -X, duct centre), stack_top, roof."""
    L, Wd = float(length), float(width)
    n = int(cells)
    hop = 3.0
    zc = leg_h + hop
    m = b.buf()
    cl = L / n
    for i in range(n + 1):
        x = -L / 2 + i * cl
        for s in (-1, 1):
            m.box((0.45, 0.45, zc), at=(x, s * (Wd / 2 - 0.25), 0), origin='b', mat='metal')
            m.box((0.9, 0.9, 0.25), at=(x, s * (Wd / 2 - 0.25), 0), origin='b', mat='concrete')
        m.beam((x, -Wd / 2 + 0.25, 0.5), (x, Wd / 2 - 0.25, leg_h - 0.3), 0.15, mat='metal', up=(1, 0, 0))
    for s in (-1, 1):
        m.box((L, 0.3, 0.4), at=(0, s * (Wd / 2 - 0.25), leg_h - 0.2), mat='metal')
    for i in range(n):
        x = -L / 2 + (i + 0.5) * cl
        m.box((0.8, 0.8, hop), at=(x, 0, leg_h), origin='b', mat='body', taper=(cl / 0.8 * 0.98, Wd / 0.8 * 0.98))
        m.box((0.6, 0.6, 0.6), at=(x, 0, leg_h - 0.6), origin='b', mat='dark')
    bh = height - zc - 2.0
    m.box((L, Wd, bh), at=(0, 0, zc), origin='b', mat='body')
    for i in range(n + 1):                                               # cell division ribs
        x = -L / 2 + i * cl
        m.box((0.3, Wd + 0.3, bh), at=(x, 0, zc), origin='b', mat='metal')
    m.box((L, Wd * 0.55, 2.0), at=(0, Wd * 0.2, zc + bh), origin='b', mat='body')                 # plenum
    m.handrail([(-L / 2, -Wd / 2 + 0.1, zc + bh), (L / 2, -Wd / 2 + 0.1, zc + bh)], post_every=3.0)
    m.box((L + 0.6, 2.0, 2.4), at=(0.3, -Wd / 2 - 1.0, zc + 0.6), origin='b', mat='metal', taper=(1.0, 0.7))
    zi = zc + 1.8
    if fan:
        xf = L / 2 + 4.0
        m.box((3.0, 4.0, 0.4), at=(xf, 0, 0), origin='b', mat='concrete')
        m.cyl(1.7, 1.6, axis='Y', at=(xf, 0, 2.2), segs=14, mat='metal')
        m.box((2.2, 1.2, 1.4), at=(xf, -1.6, 0.4), origin='b', mat='dark')
        m.pipe([(L / 2 - 1.5, Wd * 0.2, zc + bh + 1.0), (xf, Wd * 0.2, zc + bh + 1.0), (xf, 1.0, 3.5)], 1.0,
               mat='metal', segs=10)
        m.cyl(1.25, height + 8.0 - 0.4, axis='Z', at=(xf + 3.2, 0, 0.4 + (height + 7.6) / 2), segs=12, mat='body')
        m.pipe([(xf + 1.2, 0, 2.2), (xf + 3.2, 0, 2.2)], 1.0, mat='metal', segs=10)
        m.cyl(1.32, 1.2, axis='Z', at=(xf + 3.2, 0, height + 7.4), segs=12, mat='dark')
        b.socket("stack_top", at=(xf + 3.2, 0, height + 8.0))
    else:
        b.socket("stack_top", at=(0, 0, height))
    b.commit("baghouse", m)
    b.add(ladder(height=round(zc + bh, 1), cage=True), at=(-L / 2 - 0.25, Wd * 0.3, 0), rot=(0, 0, 180),
          name="ladder")
    b.socket("inlet", at=(-L / 2 - 0.0, -Wd / 2 - 1.0, zi))
    b.socket("roof", at=(0, 0, zc + bh + 2.0))


@part("Scenery.Duct", show=[{}, dict(length=8.0, d=1.6, supports=6.0, caps='both')])
def scenery_duct(b, length=20.0, d=2.4, supports=0.0, spacing=12.0, caps='none'):
    """Straight round fume / gas duct with stiffening flanges.  Join runs end to end; caps='end'/'both' adds
    a ball elbow (sphere of the duct radius) to hide the joint at a change of direction.
    ORIGIN: centre of the start face, duct runs along +X.
    Extent: x 0..length, radius d/2 (+0.08 flanges); with supports > 0, A-frame trestles every `spacing` m
      reach down to z=-supports (use for horizontal runs only).
    Sockets: start (origin), end (length, 0, 0)."""
    L = float(length)
    R = d / 2
    m = b.buf()
    m.cyl(R, L, axis='X', at=(L / 2, 0, 0), segs=12, mat='metal')
    nf = max(1, int(L // 6.0))
    for i in range(1, nf + 1):
        m.cyl(R + 0.08, 0.15, axis='X', at=(L * i / (nf + 1), 0, 0), segs=12, mat='metal')
    sph = [(R * 1.02 * cos(a), R * 1.02 * sin(a)) for a in [radians(v) for v in (-90, -45, 0, 45, 90)]]
    if caps in ('end', 'both'):
        m.lathe(sph, axis='Z', at=(L, 0, 0), segs=12, mat='metal')
    if caps == 'both':
        m.lathe(sph, axis='Z', at=(0, 0, 0), segs=12, mat='metal')
    if supports > 0:
        ns = max(1, int(L // spacing))
        for i in range(ns):
            x = L * (i + 0.5) / ns
            for s in (-1, 1):
                m.beam((x, s * R * 0.5, -R), (x, s * (R + 1.2), -supports), 0.25, mat='metal', up=(1, 0, 0))
            m.box((0.4, d * 0.9, 0.3), at=(x, 0, -R - 0.15), mat='metal')
            m.beam((x, -(R + 0.9), -supports * 0.55), (x, R + 0.9, -supports * 0.55), 0.2, mat='metal',
                   up=(1, 0, 0))
    b.commit("duct", m)
    b.socket("start")
    b.socket("end", at=(L, 0, 0))


def _heap_field(L, W, H, rng, lumps=4):
    """Height function z(u, v) on the unit square [-1,1]^2 of a squarish mound with a ~40 degree flank
    and a few deterministic secondary lumps / hollows."""
    flank = min(1.0, H / tan(radians(40)) / (min(L, W) / 2))
    bumps = [(rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0.2, 0.45), rng.uniform(-0.18, 0.3))
             for _ in range(lumps)]

    def z(u, v):
        rr = (abs(u) ** 3 + abs(v) ** 3) ** (1 / 3.0)
        base = max(0.0, min(1.0, (1 - rr) / max(flank, 1e-3)))
        bump = sum(a * 2.718 ** (-((u - cu) ** 2 + (v - cv) ** 2) / (r * r)) for cu, cv, r, a in bumps)
        return H * max(0.0, base * (1 + bump))
    return z


def _sq2xy(u, v, L, W):
    """Unit square -> rounded-rectangle footprint (half square, half disc)."""
    xd, yd = u * sqrt(max(0.0, 1 - v * v / 2)), v * sqrt(max(0.0, 1 - u * u / 2))
    return L / 2 * (0.45 * u + 0.55 * xd), W / 2 * (0.45 * v + 0.55 * yd)


@part("Scenery.ScrapHeap", show=[{}, dict(length=8.6, width=2.8, height=1.2, debris=6, seed=3),
                                  dict(length=20.0, width=14.0, height=5.0, debris=0, palette='slag')])
def scenery_scrap_heap(b, length=30.0, width=18.0, height=6.0, debris=30, seed=0, palette='scrap'):
    """Ragged heap of shredded / heavy-melting scrap: a faceted superelliptic mound with jittered vertices
    and a rust / steel / dark patchwork, littered with recognisable debris (beams, plates, drums, pipes).
    Deterministic for a given seed.  Small sizes fill rail gondolas, trucks and charging buckets.
    palette 'scrap' (rust / steel / dark patchwork) or 'slag' (dark slag and earth; use debris=0).
    ORIGIN: centre of the base at ground level (z=0 is the foot of the heap).
    Extent: x +-length/2, y +-width/2, z 0..~height (+0.5 debris).
    Sockets: top (crest)."""
    rng = random.Random(1000 + int(seed))
    L, W, H = float(length), float(width), float(height)
    nu = max(8, min(22, int(L / 2.0)))
    nv = max(6, min(18, int(W / 2.0)))
    zf = _heap_field(L, W, H, rng)
    verts = []
    for i in range(nu + 1):
        for j in range(nv + 1):
            u, v = -1 + 2 * i / nu, -1 + 2 * j / nv
            edge = i in (0, nu) or j in (0, nv)
            if not edge:
                u += rng.uniform(-0.35, 0.35) * 2 / nu
                v += rng.uniform(-0.35, 0.35) * 2 / nv
            x, y = _sq2xy(u, v, L, W)
            z = 0.0 if edge else max(0.04, zf(u, v) + rng.uniform(-0.2, 0.2) * min(H, 3.0))
            verts.append((x, y, z))
    pal = ['cargo', 'cargo', 'metal', 'dark', 'cargo', 'metal'] if palette == 'scrap' else \
          ['dark', 'dark', 'terrain', 'dark', 'metal']
    patch = {}
    bymat = {}
    for i in range(nu):
        for j in range(nv):
            key = (i // 2, j // 2)
            if key not in patch:
                patch[key] = rng.choice(pal)
            mk = patch[key] if rng.random() < 0.75 else rng.choice(pal)
            a0, a1 = i * (nv + 1) + j, (i + 1) * (nv + 1) + j
            if (i + j) % 2:
                tris = [(a0, a1, a1 + 1), (a0, a1 + 1, a0 + 1)]
            else:
                tris = [(a0, a1, a0 + 1), (a1, a1 + 1, a0 + 1)]
            bymat.setdefault(mk, []).extend(tris)
    m = b.buf()
    for mk, fl in bymat.items():
        m.raw(verts, fl, mat=mk)
    for _ in range(int(debris)):
        u, v = rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7)
        x, y = _sq2xy(u, v, L, W)
        z = zf(u, v)
        yaw, tilt = rng.uniform(0, 180), rng.uniform(-25, 25)
        kind = rng.random()
        mk = rng.choice(['metal', 'dark', 'body', 'metal', 'accent' if rng.random() < 0.15 else 'cargo'])
        sc = min(1.0, max(0.35, min(L, W) / 8.0))
        if kind < 0.35:
            m.box((rng.uniform(2.5, 6.0) * sc, 0.3 * sc, 0.35 * sc), at=(x, y, z + 0.1), rot=(tilt, tilt * 0.5, yaw),
                  mat=mk)
        elif kind < 0.6:
            m.box((rng.uniform(1.2, 2.6) * sc, rng.uniform(0.8, 1.6) * sc, 0.06), at=(x, y, z + 0.05),
                  rot=(tilt, -tilt, yaw), mat=mk)
        elif kind < 0.8:
            m.cyl(0.3 * sc, 0.9 * sc, axis='Z', at=(x, y, z + 0.2), rot=(tilt + 70, 0, yaw), segs=8, mat=mk)
        else:
            m.cyl(0.18 * sc, rng.uniform(2.0, 5.0) * sc, axis='X', at=(x, y, z + 0.1), rot=(0, tilt, yaw), segs=6,
                  mat=mk)
    b.commit("heap", m)
    b.socket("top", at=(0, 0, H))


@part("Scenery.ScrapBucket", show=[{}, dict(fill=0.0)])
def scenery_scrap_bucket(b, d=4.4, height=3.2, fill=0.85, seed=0):
    """Scrap charging bucket (EAF basket) standing on the floor: tapered steel shell with top lip, lifting
    trunnions on +-Y, three feet, and an optional scrap fill showing above the lip.
    ORIGIN: ground, bucket axis.
    Extent: radius d/2 (+0.55 trunnions in y), z 0..height (+fill crest).
    Sockets: top (centre of the open top at lip level), drop (a grab working point 1.2 m above the lip)."""
    R1 = d / 2
    R0 = R1 * 0.82
    H = float(height)
    m = b.buf()
    z0 = 0.35
    for k in range(3):
        a = radians(90 + 120 * k)
        m.box((0.5, 0.5, z0), at=(R0 * 0.7 * cos(a), R0 * 0.7 * sin(a), 0), origin='b', mat='dark')
    m.lathe([(0.0, z0), (R0, z0), (R1, H), (R1 - 0.12, H), (R0 - 0.12, z0 + 0.3), (0.0, z0 + 0.3)], axis='Z',
            segs=16, mat='dark', smooth=False)
    m.cyl(R1 + 0.06, 0.25, axis='Z', at=(0, 0, H - 0.12), segs=16, mat='metal')
    m.cyl(R0 + 0.1 + (R1 - R0) * 0.4, 0.2, axis='Z', at=(0, 0, z0 + (H - z0) * 0.4), segs=16, mat='metal')
    for s in (-1, 1):
        m.cyl(0.28, 0.6, axis='Y', at=(0, s * (R0 + (R1 - R0) * 0.75 + 0.25), z0 + (H - z0) * 0.75), segs=8,
              mat='metal')
    b.commit("bucket", m)
    if fill > 0:
        hh = 0.9
        b.add(scenery_scrap_heap(length=round(d * 0.92, 2), width=round(d * 0.92, 2), height=hh, debris=4,
                                 seed=seed), at=(0, 0, z0 + (H - z0) * fill - 0.3), name="fill")
    b.socket("top", at=(0, 0, H))
    b.socket("drop", at=(0, 0, H + 1.2))


@part("Scenery.BufferStop", show=[{}])
def scenery_buffer_stop(b):
    """Rail buffer stop: a braced frame of bent rail on sleepers with a yellow headstock and two buffers.
    ORIGIN: ground, track centre, at the buffer faces; the stop extends +X (put it at the end of a
    P.Track.Rail with the track running in from -X).
    Extent: x 0..3.2, y +-1.3, z 0..1.4.
    Sockets: face (buffer face centre at coupler height above top of rail)."""
    m = b.buf()
    rt = STD["RAIL_TOP"]
    g2 = STD["GAUGE"] / 2
    for s in (-1, 1):
        m.beam((0.4, s * g2, rt + 1.0), (3.0, s * g2, rt), 0.12, 0.16, mat='metal')
        m.beam((0.4, s * g2, rt + 1.0), (1.3, s * g2, rt), 0.12, 0.16, mat='metal')
        m.cyl(0.2, 0.4, axis='X', at=(0.2, s * 0.88, rt + STD["COUPLER_Z"]), segs=8, mat='metal')
    m.box((0.35, 2.6, 0.5), at=(0.5, 0, rt + 0.85), mat='accent')
    for x in (0.6, 1.6, 2.6):
        m.box((0.25, 2.6, 0.18), at=(x, 0, 0), origin='b', mat='cargo')
    b.commit("stop", m)
    b.socket("face", at=(0, 0, rt + STD["COUPLER_Z"]))


@part("Scenery.Fence", show=[{}])
def scenery_fence(b, length=30.0, height=2.4, post=3.0):
    """Security fence run: round posts, top / mid / bottom rails and a top barbed-wire outrigger.
    ORIGIN: ground at the start of the run; runs along +X.
    Extent: x 0..length, y +-0.3, z 0..height+0.4.
    Sockets: start, end."""
    L = float(length)
    m = b.buf()
    n = max(1, int(round(L / post)))
    for i in range(n + 1):
        x = L * i / n
        m.cyl(0.04, height, axis='Z', at=(x, 0, height / 2), segs=6, mat='metal')
        m.beam((x, 0, height), (x, 0.3, height + 0.35), 0.04, mat='metal')
    for z in (0.15, height * 0.5, height):
        m.beam((0, 0, z), (L, 0, z), 0.04, mat='metal')
    m.beam((0, 0.3, height + 0.35), (L, 0.3, height + 0.35), 0.03, mat='metal')
    b.commit("fence", m)
    b.socket("start")
    b.socket("end", at=(L, 0, 0))


# ------------------------------------------------------------------------------------------------
# products / loads
# ------------------------------------------------------------------------------------------------
@part("Load.Coil", show=[{}, dict(d=1.2, width=1.0, cradle=True)])
def load_coil(b, d=1.8, width=1.4, eye=0.6, cradle=False):
    """Hot-rolled steel coil lying with its eye horizontal (along Y), with two strapping bands; optionally
    on a timber cradle.
    ORIGIN: bottom of the coil (or of the cradle) at the coil centre.
    Extent: x +-d/2, y +-width/2, z 0..d (+0.2 cradle).
    Sockets: top."""
    R, w = d / 2, width / 2
    zc = R + (0.2 if cradle else 0.0)
    m = b.buf()
    ri = eye / 2
    m.lathe([(ri, -w), (R, -w), (R, w), (ri, w), (ri, -w)], axis='Y', at=(0, 0, zc), segs=16, mat='metal',
            caps=False, smooth=True)
    for y in (-w * 0.45, w * 0.45):
        m.cyl(R + 0.015, 0.05, axis='Y', at=(0, y, zc), segs=16, mat='dark')
    if cradle:
        for x in (-R * 0.55, R * 0.55):
            m.box((0.25, width + 0.2, 0.3), at=(x, 0, 0), origin='b', mat='cargo')
    b.commit("coil", m)
    b.socket("top", at=(0, 0, zc + R))


@part("Load.Ingots", show=[{}, dict(tiers=1)])
def load_ingots(b, tiers=3, length=1.1, width=0.8, bundle_h=0.62):
    """Stack of strapped aluminium (or zinc) ingot bundles, each with fork-entry feet, two steel straps per
    direction and grooves marking the ingot layers.  At game scale this reads as a pale block stack.
    ORIGIN: ground, stack centre.  Extent: x +-length/2, y +-width/2, z 0..tiers*bundle_h.
    Sockets: top."""
    m = b.buf()
    for k in range(int(tiers)):
        z = k * bundle_h
        for x in (-length * 0.35, length * 0.35):
            m.box((0.18, width, 0.12), at=(x, 0, z), origin='b', mat='metal')
        m.box((length, width, bundle_h - 0.14), at=(0, 0, z + 0.12), origin='b', mat='metal')
        for x in (-length * 0.25, length * 0.25):
            m.box((0.05, width + 0.02, bundle_h - 0.12), at=(x, 0, z + 0.12), origin='b', mat='dark')
        m.box((length + 0.02, 0.05, bundle_h - 0.12), at=(0, 0, z + 0.12), origin='b', mat='dark')
        m.box((length + 0.01, width + 0.01, 0.03), at=(0, 0, z + 0.12 + (bundle_h - 0.14) * 0.5), mat='body')
    b.commit("ingots", m)
    b.socket("top", at=(0, 0, int(tiers) * bundle_h))


@part("Load.Billets", show=[{}, dict(length=12.0, cols=3, rows=3)])
def load_billets(b, length=6.0, cols=5, rows=3, size=0.16, dunnage=True):
    """Strapped bundle of square steel billets lying along X on two timber dunnage bearers.
    ORIGIN: ground (underside of the dunnage), bundle centre.
    Extent: x +-length/2, y +-(cols*size+gaps)/2, z 0..rows*size+0.15.
    Sockets: top."""
    L = float(length)
    g = 0.015
    W = cols * size + (cols - 1) * g
    z0 = 0.15 if dunnage else 0.0
    m = b.buf()
    if dunnage:
        for x in (-L * 0.3, L * 0.3):
            m.box((0.15, W + 0.3, 0.15), at=(x, 0, 0), origin='b', mat='cargo')
    for r in range(int(rows)):
        for c in range(int(cols)):
            y = -W / 2 + size / 2 + c * (size + g)
            m.box((L, size, size), at=(0, y, z0 + r * (size + g)), origin='b', mat='metal')
    Ht = rows * (size + g)
    for x in (-L * 0.35, 0.0, L * 0.35):
        m.box((0.05, W + 0.03, Ht + 0.03), at=(x, 0, z0 - 0.01), origin='b', mat='dark')
    b.commit("billets", m)
    b.socket("top", at=(0, 0, z0 + Ht))


@part("Load.Ladle", show=[{}, dict(molten=False, stand=False)])
def load_ladle(b, d=3.6, height=3.8, stand=True, molten=True):
    """Steel / slag ladle: tapered refractory-lined shell with a reinforced lip, two girth bands, lifting
    trunnions on +-Y and a pouring lip on +X, optionally standing in a transport cradle (an SPMT or
    ladle-car load).  molten=True shows a glowing bath ('accent') just below the lip.
    ORIGIN: bottom centre (of the cradle when stand=True).
    Extent: x +-d/2 (+0.35 lip), y +-(d/2+0.6) trunnions, z 0..height (+0.7 cradle).
    Sockets: top (centre of the rim), trunnion_l, trunnion_r."""
    R1 = d / 2
    R0 = R1 * 0.84
    zs = 0.7 if stand else 0.0
    H = float(height)
    m = b.buf()
    if stand:
        for s in (-1, 1):
            m.box((d * 0.9, 0.35, zs), at=(0, s * R0 * 0.7, 0), origin='b', mat='metal')
            m.box((0.4, 0.5, zs + H * 0.62), at=(0, s * (R1 + 0.45), 0), origin='b', mat='metal')
            m.beam((d * 0.42, s * R0 * 0.7, 0.05), (0.15, s * (R1 + 0.45), zs + H * 0.55), 0.18, mat='metal')
            m.beam((-d * 0.42, s * R0 * 0.7, 0.05), (-0.15, s * (R1 + 0.45), zs + H * 0.55), 0.18, mat='metal')
        for x in (-d * 0.3, d * 0.3):
            m.box((0.3, R0 * 1.4 + 0.35, 0.3), at=(x, 0, 0), origin='b', mat='metal')
    top_mat = 'accent' if molten else 'dark'
    m.lathe([(0.0, zs), (R0, zs), (R1, zs + H), (R1 - 0.25, zs + H)], axis='Z', segs=16, mat='dark', caps=False,
            smooth=True)
    m.lathe([(R1 - 0.25, zs + H), (R1 - 0.25, zs + H - 0.35), (0.0, zs + H - 0.35)], axis='Z', segs=16,
            mat=top_mat, caps=False, smooth=False)
    m.cyl(R1 + 0.1, 0.3, axis='Z', at=(0, 0, zs + H - 0.15), segs=16, mat='metal')
    for f in (0.35, 0.68):
        rr = R0 + (R1 - R0) * f
        m.cyl(rr + 0.08, 0.22, axis='Z', at=(0, 0, zs + H * f), segs=16, mat='metal')
    zt = zs + H * 0.62
    for s in (-1, 1):
        m.cyl(0.3, 0.7, axis='Y', at=(0, s * (R0 + (R1 - R0) * 0.62 + 0.3), zt), segs=10, mat='metal')
    m.box((0.6, 0.9, 0.3), at=(R1 + 0.15, 0, zs + H - 0.1), mat='metal', taper=(1.0, 0.6))
    b.commit("ladle", m)
    b.socket("top", at=(0, 0, zs + H))
    b.socket("trunnion_l", at=(0, R1 + 0.3, zt))
    b.socket("trunnion_r", at=(0, -R1 - 0.3, zt))


@part("Scenery.ConveyorBent", show=[{}, dict(height=4.0, width=2.6)])
def scenery_conveyor_bent(b, height=9.0, width=2.6, leg=0.3):
    """Lattice support bent (trestle) for an elevated belt conveyor or gallery: two splayed lattice legs on
    concrete pads, a cross-head beam at the top and K-bracing, in the plane X=0 (the conveyor runs along X).
    Use instead of P.Conveyor's own evenly spaced bents (legs=False) where the spacing must be chosen,
    e.g. to leave a long truss span clear in front of a building.
    ORIGIN: ground, centre between the feet.  The cross-head TOP is at z=height (put the conveyor's
    stringer underside / P.Scenery.ConveyorTruss bottom chord here).
    Extent: x +-(leg/2+0.3), y +-(width/2 + 0.06*height + 0.5), z 0..height.
    Sockets: top (0, 0, height)."""
    H, W = float(height), float(width)
    sp = 0.06 * H
    m = b.buf()
    t = max(0.18, min(0.35, leg))
    for s in (-1, 1):
        m.beam((0, s * W / 2, H - 0.25), (0, s * (W / 2 + sp), 0.0), t, t, mat='metal', up=(1, 0, 0))
        m.box((1.0, 1.0, 0.3), at=(0, s * (W / 2 + sp), 0), origin='b', mat='concrete')
    m.box((0.4, W + 0.6, 0.35), at=(0, 0, H - 0.175), mat='metal')
    n = max(1, int(round(H / 3.5)))
    for j in range(n):
        f0, f1 = j / n, (j + 1) / n
        za, zb = (H - 0.4) * (1 - f0), (H - 0.4) * (1 - f1)
        ya, yb = W / 2 + sp * f0, W / 2 + sp * f1
        m.beam((0, -ya, za), (0, yb, zb + 0.15), t * 0.45, t * 0.45, mat='metal', up=(1, 0, 0))
        m.beam((0, ya, za), (0, -yb, zb + 0.15), t * 0.45, t * 0.45, mat='metal', up=(1, 0, 0))
        if j < n - 1:
            m.beam((0, -yb, zb), (0, yb, zb), t * 0.5, t * 0.5, mat='metal', up=(1, 0, 0))
    b.commit("bent", m)
    b.socket("top", at=(0, 0, H))


@part("Scenery.ConveyorTruss", show=[{}, dict(length=12.0, depth=1.6)])
def scenery_conveyor_truss(b, length=20.0, depth=2.2, width=2.6, panel=2.5):
    """Open Warren-truss bridge that carries an elevated conveyor over a long clear span (a gallery without
    cladding): top and bottom chords on both sides, diagonals, cross members at every panel point and a
    plan-bracing zig-zag in the bottom plane.  Lay it straight along +X and pitch the instance to the belt
    incline; the conveyor (legs=False) sits on the top chords.
    ORIGIN: centre between the TOP chords at the start (x=0).
    Extent: x 0..length, y +-width/2, z -depth..0.
    Sockets: start (origin), end (length, 0, 0), bottom_start (0, 0, -depth), bottom_end (length, 0, -depth)."""
    L, D, W = float(length), float(depth), float(width)
    n = max(2, int(round(L / panel)))
    pl = L / n
    m = b.buf()
    c = 0.22
    for s in (-1, 1):
        y = s * W / 2
        m.beam((0, y, 0), (L, y, 0), c, c, mat='metal')
        m.beam((0, y, -D), (L, y, -D), c, c, mat='metal')
        for i in range(n):
            xa, xb = i * pl, (i + 1) * pl
            if i % 2 == 0:
                m.beam((xa, y, 0), (xb, y, -D), c * 0.6, c * 0.6, mat='metal')
            else:
                m.beam((xa, y, -D), (xb, y, 0), c * 0.6, c * 0.6, mat='metal')
        m.beam((0, y, 0), (0, y, -D), c * 0.8, c * 0.8, mat='metal', up=(1, 0, 0))
        m.beam((L, y, 0), (L, y, -D), c * 0.8, c * 0.8, mat='metal', up=(1, 0, 0))
    for i in range(n + 1):
        x = i * pl
        m.beam((x, -W / 2, -D), (x, W / 2, -D), c * 0.6, c * 0.6, mat='metal', up=(1, 0, 0))
        if i < n:
            s = 1 if i % 2 else -1
            m.beam((x, s * W / 2, -D), (x + pl, -s * W / 2, -D), c * 0.4, c * 0.4, mat='metal')
    b.commit("truss", m)
    b.socket("start")
    b.socket("end", at=(L, 0, 0))
    b.socket("bottom_start", at=(0, 0, -D))
    b.socket("bottom_end", at=(L, 0, -D))


@part("Scenery.Sling", show=[{}, dict(span=3.0, drop=2.0, legs=4, width=1.5)])
def scenery_sling(b, span=6.0, drop=2.5, legs=2, width=0.0, d=0.06):
    """Lifting sling: two or four wire-rope legs from a master link at the hook down to the lifting points
    of a suspended load (glue between a crane 'hook' socket and the load it carries).
    ORIGIN: the master link (put it at the crane's hook socket); the legs hang down to z=-drop.
    Extent: x +-span/2 (legs=2: lifting points at (+-span/2, 0, -drop)), y +-width/2 (legs=4), z -drop..0.3.
    Sockets: hook (origin), load (0, 0, -drop: centre between the lifting points)."""
    m = b.buf()
    m.cyl(0.18, 0.08, axis='Y', at=(0, 0, 0.12), segs=8, mat='accent')
    pts = [(-span / 2, 0.0), (span / 2, 0.0)] if int(legs) == 2 else \
          [(-span / 2, -width / 2), (span / 2, -width / 2), (-span / 2, width / 2), (span / 2, width / 2)]
    for x, y in pts:
        m.beam((0, 0, 0), (x, y, -drop), d, d, mat='dark', up=(1, 0, 0) if abs(x) + abs(y) < 1e-3 else (0, 0, 1))
    b.commit("sling", m)
    b.socket("hook")
    b.socket("load", at=(0, 0, -float(drop)))


# registers the scenarios (mvk/scenarios is not auto-discovered)
try:
    import mvk.scenarios.concrete_plant  # noqa: registers the scenario
except Exception:
    import traceback; traceback.print_exc()
try:
    import mvk.scenarios.smelter  # noqa: registers the scenario
except Exception:
    import traceback; traceback.print_exc()
