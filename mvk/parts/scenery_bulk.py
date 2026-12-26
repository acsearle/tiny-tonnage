"""P.Scenery.Bulk.* -- scenery parts for bulk-handling dioramas (railhead, stockyard, export wharf): ground and water slabs,
rock revetment, piled wharf / approach trestle, roads, rail unloading shed, conveyor junction house,
sample station, plain site buildings.

Scenery is deliberately coarse (0.3-1 m detail) and secondary to the vehicles.  Materials: 'terrain'
(earth / stockyard floor), 'concrete' (slabs, decks, buildings), 'water', plus the clay tints.
All parts are deterministic (seeded jitter only).

At the end of this module the bulk-port scenario module is imported so that core.discover() (which
only scans mvk.parts / assemblies / vehicles) registers S.Port.Bulk."""
import random
from math import sin, cos, radians, tan, hypot
from mvk.core import part, STD
from mvk.parts.marine import bollard
from mvk.parts.structures import stairs


# ----------------------------------------------------------------------------------------------
# ground, water, roads, revetment
# ----------------------------------------------------------------------------------------------
@part("Scenery.Bulk.Ground", show=[{}, dict(length=30, width=20, mat='concrete', depth=0.3)])
def scenery_ground(b, length=60.0, width=40.0, depth=1.0, mat='terrain'):
    """Flat ground slab (site earthworks, stockyard floor, concrete apron).
    ORIGIN: centre of the TOP face (z=0 = ground level).
    Extent: x +-length/2, y +-width/2, z -depth..0.
    Params: length, width, depth (slab thickness shown at the cut edges), mat ('terrain' | 'concrete' | ...).
    Sockets: top (origin)."""
    m = b.buf()
    m.box((length, width, depth), at=(0, 0, -depth), origin='b', mat=mat)
    b.commit("slab", m)
    b.socket("top")


@part("Scenery.Bulk.Water", show=[{}])
def scenery_water(b, length=60.0, width=40.0, depth=2.0):
    """Harbour / river water body: an opaque slab whose top face is the water surface.
    ORIGIN: centre of the water SURFACE (z=0).  Place it at the scene's water level; ships go at
    (water level - their 'waterline' socket z).
    Extent: x +-length/2, y +-width/2, z -depth..0.
    Sockets: surface (origin)."""
    m = b.buf()
    m.box((length, width, depth), at=(0, 0, -depth), origin='b', mat="water")
    b.commit("water", m)
    b.socket("surface")


@part("Scenery.Bulk.Road", show=[{}, dict(length=20, width=12, lanes=3)])
def scenery_road(b, length=40.0, width=8.0, lanes=2, kerb=True):
    """Sealed site road / haul road segment along X: slab 5 cm proud of the ground, dashed lane lines,
    optional low kerbs.
    ORIGIN: centre of the road on the ground (z=0).  Extent: x +-length/2, y +-width/2, z 0..0.05 (kerbs 0.15).
    Params: length, width, lanes (lane lines = lanes-1), kerb.
    Sockets: end_a (-X end centre), end_b (+X end centre)."""
    m = b.buf()
    m.box((length, width, 0.05), origin='b', mat="concrete")
    n = max(1, int(lanes))
    dash, gap = 3.0, 6.0
    for k in range(1, n):
        y = -width / 2 + width * k / n
        x = -length / 2 + gap / 2
        while x + dash <= length / 2:
            m.box((dash, 0.15, 0.012), at=(x + dash / 2, y, 0.05), origin='b', mat="body")
            x += dash + gap
    if kerb:
        for s in (-1, 1):
            m.box((length, 0.3, 0.15), at=(0, s * (width / 2 - 0.15), 0), origin='b', mat="body")
    b.commit("road", m)
    b.socket("end_a", at=(-length / 2, 0, 0.05))
    b.socket("end_b", at=(length / 2, 0, 0.05))


@part("Scenery.Bulk.Revetment", show=[{}])
def scenery_revetment(b, length=60.0, drop=6.0, slope=1.5, seed=0):
    """Rock-armour shoreline revetment along X: a rough sloping bank of rock from the ground edge down
    to below the water line (faceted, seeded jitter).  The bank faces -Y (the water side).
    ORIGIN: the crest line on the ground (z=0) at the centre of the run; the bank falls towards -Y.
    Extent: x +-length/2, y -(drop*slope + 1)..0, z -drop..0.3.
    Params: length, drop (crest to toe, take water depth below ground + 2), slope (horizontal per vertical),
    seed.
    Sockets: crest (origin), toe (centre of the toe line)."""
    rnd = random.Random(seed)
    nx = max(2, int(round(length / 3.0)))
    nr = max(2, int(round(drop / 1.5)))
    W = drop * slope
    rows = []
    for j in range(nr + 1):
        t = j / nr
        ring = []
        for i in range(nx + 1):
            x = -length / 2 + length * i / nx
            jx = 0 if i in (0, nx) else rnd.uniform(-0.6, 0.6)
            jy = 0 if j == 0 else rnd.uniform(-0.5, 0.5)
            jz = 0 if j == 0 else rnd.uniform(-0.3, 0.4)
            ring.append((x + jx, -W * t + jy, -drop * t + jz))
        rows.append(ring)
    verts = [p for r in rows for p in r]
    faces = []
    w = nx + 1
    for j in range(nr):
        for i in range(nx):
            a = j * w + i
            faces.append((a, a + w, a + w + 1, a + 1))
    m = b.buf()
    m.raw(verts, faces, mat="concrete")
    # armour rocks scattered down the face (irregular, tilted, half buried) so it reads as rock, not a ramp
    for i in range(nx * 2):
        x = -length / 2 + length * (i + 0.5) / (nx * 2) + rnd.uniform(-0.8, 0.8)
        t = rnd.uniform(0.1, 0.8)
        sz = rnd.uniform(0.8, 1.5)
        m.box((sz * 1.3, sz, sz * 0.9), at=(x, -W * t, -drop * t + 0.1),
              rot=(rnd.uniform(-25, 25), rnd.uniform(-25, 25), rnd.uniform(0, 90)), mat="concrete")
    b.commit("rock", m)
    b.socket("crest")
    b.socket("toe", at=(0, -W, -drop))


# ----------------------------------------------------------------------------------------------
# wharf / jetty / approach trestle
# ----------------------------------------------------------------------------------------------
@part("Scenery.Bulk.Wharf", show=[{}, dict(length=14, width=24, fenders='none', pile_dx=8.0)])
def scenery_wharf(b, length=60.0, width=24.0, height=4.0, deck_t=1.0, pile_d=1.0, pile_dx=10.0, pile_rows=4,
                  below=3.0, fenders='-Y', bollard_every=24.0, kerb=True):
    """Open piled wharf / jetty deck (also used narrow as an approach trestle): concrete deck slab on
    transverse pile-cap beams, steel tube piles in a grid down through the water, edge kerb, fender
    panels and P.Bollard instances along the berthing face(s).
    ORIGIN: centre of the deck TOP (z=0 = deck level = usually the site ground level); length along X.
    Extent: x +-length/2, y +-width/2 (+0.8 fenders), z -(height+below)..0.25.
    Params: length, width, height (deck top above the water surface), deck_t, pile_d, pile_dx (pile row
      spacing along X), pile_rows (piles across Y), below (pile length shown below the water surface),
      fenders ('-Y' | '+Y' | 'both' | 'none' berthing faces), bollard_every (m, 0 = none), kerb.
    Sockets: top (origin), face_neg_y / face_pos_y (centre of the -Y / +Y edges at deck level),
      water (water surface under the centre), bollard_n00.. / bollard_p00.. (bollard heads on the -Y / +Y
      faces, numbered from -X)."""
    L, W = float(length), float(width)
    m = b.buf()
    m.box((L, W, deck_t), at=(0, 0, -deck_t), origin='b', mat="concrete")
    nx = max(1, int(round(L / pile_dx)))
    xs = [-L / 2 + 1.2 + (L - 2.4) * i / nx for i in range(nx + 1)]
    ny = max(2, int(pile_rows))
    ys = [-W / 2 + 1.0 + (W - 2.0) * j / (ny - 1) for j in range(ny)]
    capd = 0.9
    for x in xs:
        m.box((1.4, W - 0.4, capd), at=(x, 0, -deck_t - capd), origin='b', mat="concrete")
        for y in ys:
            m.cyl(pile_d / 2, height + below - deck_t - capd, axis='Z',
                  at=(x, y, -(deck_t + capd + height + below) / 2), segs=8, mat="metal")
    # longitudinal edge beams
    for s in (-1, 1):
        m.box((L, 0.8, 0.6), at=(0, s * (W / 2 - 0.4), -deck_t - 0.6), origin='b', mat="concrete")
    faces = {'-Y': [-1], '+Y': [1], 'both': [-1, 1], 'none': []}[fenders]
    if kerb:
        for s in (-1, 1):
            m.box((L, 0.35, 0.25), at=(0, s * (W / 2 - 0.2), 0), origin='b', mat="concrete")
    for s in faces:
        nf = max(1, int(round(L / 16.0)))
        for i in range(nf):
            x = -L / 2 + L * (i + 0.5) / nf
            m.box((2.6, 0.5, 2.8), at=(x, s * (W / 2 + 0.55), -0.4), origin='c', mat="dark")
            m.box((1.4, 0.5, 1.4), at=(x, s * (W / 2 + 0.15), -0.4), origin='c', mat="dark")
    b.commit("deck", m)
    if bollard_every and faces:
        nb = max(1, int(round(L / bollard_every)))
        for s in faces:
            for i in range(nb):
                x = -L / 2 + L * (i + 0.5) / nb + bollard_every * 0.25
                if abs(x) < L / 2 - 1:
                    tag = f"{'n' if s < 0 else 'p'}{i:02d}"
                    b.add(bollard(), at=(x, s * (W / 2 - 1.2), 0), name=f"bollard.{tag}")
                    b.socket(f"bollard_{tag}", at=(x, s * (W / 2 - 1.2), 0.6))
    b.socket("top")
    b.socket("face_neg_y", at=(0, -W / 2, 0))
    b.socket("face_pos_y", at=(0, W / 2, 0))
    b.socket("water", at=(0, 0, -height))


@part("Scenery.Bulk.MooringLine", show=[{}])
def scenery_mooring_line(b, length=30.0, drop=2.0, sag=0.6, r=0.07):
    """Mooring rope (or any slack cable) from a ship's fairlead to a bollard: a sagging polyline.
    ORIGIN: the start point (ship end); the rope ends at (length, 0, -drop) - place with a yaw towards
    the bollard (scenario code computes length / drop / yaw from the two end points).
    Extent: x 0..length, z about -(drop+sag)..0.
    Params: length (horizontal run), drop (start height minus end height), sag (mid-span dip), r (radius).
    Sockets: start, end."""
    n = 8
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append((length * t, 0.0, -drop * t - 4 * sag * t * (1 - t)))
    m = b.buf()
    m.pipe(pts, r, mat="dark", segs=6)
    b.commit("rope", m)
    b.socket("start")
    b.socket("end", at=(length, 0, -drop))


# ----------------------------------------------------------------------------------------------
# buildings
# ----------------------------------------------------------------------------------------------
def _window_band(m, L, W, z0, h, inset=0.0):
    """Glass strips on all four walls of an L x W box, sill at z0, height h (raised 3 cm)."""
    e = 0.03
    m.box((L * 0.86, e, h), at=(0, W / 2 + e / 2, z0), origin='b', mat="glass")
    m.box((L * 0.86, e, h), at=(0, -W / 2 - e / 2, z0), origin='b', mat="glass")
    m.box((e, W * 0.7, h), at=(L / 2 + e / 2, 0, z0), origin='b', mat="glass")
    m.box((e, W * 0.7, h), at=(-L / 2 - e / 2, 0, z0), origin='b', mat="glass")


@part("Scenery.Bulk.Building", show=[{}, dict(length=30, width=20, storeys=1, storey_h=8.0, windows=False, roof='pitched')])
def scenery_building(b, length=20.0, width=10.0, storeys=2, storey_h=3.6, windows=True, roof='flat',
                     plant=True):
    """Plain site building: control room / office (flat roof with parapet, window bands per storey,
    rooftop plant), or a workshop / store (roof='pitched', windows=False: high bay with roller doors).
    ORIGIN: ground, centre of the footprint.  Extent: x +-length/2, y +-width/2, z 0..storeys*storey_h
    (+1.0 parapet / ridge, +1.2 plant).
    Params: length, width, storeys, storey_h, windows, roof 'flat' | 'pitched', plant (rooftop units).
    Sockets: roof (centre of the roof slab), door (front +X door threshold)."""
    L, W = float(length), float(width)
    H = storeys * storey_h
    m = b.buf()
    m.box((L, W, 0.3), origin='b', mat="concrete")                       # plinth
    m.box((L - 0.2, W - 0.2, H - 0.3), at=(0, 0, 0.3), origin='b', mat="concrete" if roof == 'flat' else "body")
    if roof == 'flat':
        m.box((L, W, 0.25), at=(0, 0, H), origin='b', mat="concrete")
        for s in (-1, 1):
            m.box((L, 0.25, 0.8), at=(0, s * (W / 2 - 0.125), H), origin='b', mat="concrete")
            m.box((0.25, W, 0.8), at=(s * (L / 2 - 0.125), 0, H), origin='b', mat="concrete")
        if plant:
            for i, x in enumerate((-L * 0.25, L * 0.1)):
                m.box((2.4, 1.6, 1.2), at=(x, -W * 0.15 + i * W * 0.3, H + 0.25), origin='b', mat="metal")
    else:
        rise = W * 0.12
        prof = [(-W / 2 - 0.4, H - 0.1), (W / 2 + 0.4, H - 0.1), (W / 2 + 0.4, H), (0, H + rise), (-W / 2 - 0.4, H)]
        m.extrude(prof, L + 0.6, plane='YZ', mat="body")
    if windows:
        for k in range(storeys):
            _window_band(m, L - 0.2, W - 0.2, k * storey_h + 1.1, min(1.4, storey_h - 1.6))
    else:
        # roller doors on the front (+X) and on the +Y side
        dh = min(5.5, H - 1.5)
        m.box((0.06, min(5.0, W * 0.4), dh), at=(L / 2 - 0.07, 0, 0.3), origin='b', mat="metal")
        for x in (-L * 0.25, L * 0.25):
            m.box((min(5.0, L * 0.2), 0.06, dh), at=(x, W / 2 - 0.07, 0.3), origin='b', mat="metal")
        m.box((L * 0.8, 0.04, 0.8), at=(0, W / 2 - 0.08, H - 1.6), origin='b', mat="glass")
    # personnel door + canopy on the front
    m.box((0.06, 1.2, 2.2), at=(L / 2 - 0.07, W * 0.3, 0.3), origin='b', mat="dark")
    m.box((1.4, 2.4, 0.15), at=(L / 2 + 0.6, W * 0.3, 2.8), origin='b', mat="body")
    b.commit("building", m)
    b.light("door", "wall", at=(L / 2 + 0.6, W * 0.3, 2.7), pitch=-65)
    if not windows:
        for i, x in enumerate((-L * 0.25, L * 0.25)):
            b.light(f"roller_{i + 1}", "flood", at=(x, W / 2 + 0.3, dh + 0.8), pitch=-60, yaw=90, range=22)
    b.socket("roof", at=(0, 0, H + 0.25))
    b.socket("door", at=(L / 2, W * 0.3, 0.3))


@part("Scenery.Bulk.Unloader", show=[{}])
def scenery_shed_unloader(b, length=36.0, width=16.0, height=13.0, clad_from=6.5, pit_length=24.0, bay=6.0):
    """Train unloading station (bottom-dump / dump station) shed straddling one track: steel portal
    frames, side cladding from `clad_from` up to the eaves (open below so the wagons inside show),
    gable ends clad above the train opening, pitched roof, dust-extraction unit and control cabin on
    the +Y side, and the dark grated receiving pit beside the rails.
    ORIGIN: ground on the track centreline, centre of the shed; the track runs along X.
    Extent: x +-length/2, y -width/2 .. width/2 + 4.5 (side annex), z 0..height + roof rise (+3 stack).
    Params: length, width, height (eaves), clad_from (cladding underside), pit_length, bay (frame spacing).
    Sockets: pit (centre of the receiving pit at ground level), roof (ridge centre), conveyor_out
      (where the outloading belt emerges, ground level on the -Y wall)."""
    L, W, H = float(length), float(width), float(height)
    rise = W * 0.14
    m = b.buf()
    n = max(2, int(round(L / bay)))
    xs = [-L / 2 + L * i / n for i in range(n + 1)]
    for x in xs:
        for s in (-1, 1):
            m.box((0.5, 0.6, H), at=(x, s * W / 2, 0), origin='b', mat="metal")
            m.box((0.9, 0.9, 0.4), at=(x, s * W / 2, 0), origin='b', mat="concrete")
        # rafters
        m.beam((x, -W / 2, H), (x, 0, H + rise), 0.4, 0.7, mat="metal")
        m.beam((x, W / 2, H), (x, 0, H + rise), 0.4, 0.7, mat="metal")
    # eaves beams
    for s in (-1, 1):
        m.box((L, 0.4, 0.6), at=(0, s * W / 2, H - 0.6), origin='b', mat="metal")
        # side cladding (open below clad_from)
        m.box((L, 0.12, H - clad_from), at=(0, s * (W / 2 + 0.36), clad_from), origin='b', mat="body")
    # gable ends: clad above the train opening
    for s in (-1, 1):
        prof = [(-W / 2, clad_from), (W / 2, clad_from), (W / 2, H), (0, H + rise), (-W / 2, H)]
        m.extrude(prof, 0.12, plane='YZ', at=(s * (L / 2 + 0.3), 0, 0), mat="body")
    # roof
    m.extrude([(-W / 2 - 0.8, H - 0.12), (W / 2 + 0.8, H - 0.12), (W / 2 + 0.8, H + 0.05), (0, H + rise + 0.2),
               (-W / 2 - 0.8, H + 0.05)], L + 1.2, plane='YZ', mat="concrete")
    # receiving pit: grated dark strips either side of the track and a concrete apron
    m.box((pit_length, 1.8, 0.04), at=(0, 2.7, 0), origin='b', mat="dark")
    m.box((pit_length, 1.8, 0.04), at=(0, -2.7, 0), origin='b', mat="dark")
    m.box((L, W - 1.0, 0.02), at=(0, 0, 0), origin='b', mat="concrete")
    b.commit("shed", m)
    # side annex: dust collector + control cabin (+Y side)
    a = b.buf()
    yA = W / 2 + 2.6
    a.box((10.0, 4.0, 0.3), at=(L * 0.2, yA, 0), origin='b', mat="concrete")
    a.box((3.0, 3.0, 4.0), at=(L * 0.2 - 2.5, yA, 3.5), origin='b', mat="metal")          # baghouse
    a.box((3.0, 3.0, 2.0), at=(L * 0.2 - 2.5, yA, 1.5), origin='b', mat="metal", taper=(0.3, 0.3))
    for dx in (-1.2, 1.2):
        for dy in (-1.2, 1.2):
            a.beam((L * 0.2 - 2.5 + dx, yA + dy, 0), (L * 0.2 - 2.5 + dx, yA + dy, 3.5), 0.2, mat="metal")
    a.cyl(0.35, 6.0, axis='Z', at=(L * 0.2 - 2.5, yA + 1.0, 10.5), segs=8, mat="metal")    # stack
    a.pipe([(L * 0.2 - 2.5, yA - 1.5, 6.5), (L * 0.2 - 2.5, W / 2 + 0.4, 8.0)], 0.4, mat="metal")
    a.box((3.6, 3.0, 2.8), at=(L * 0.2 + 2.6, yA, 3.0), origin='b', mat="body")               # control cabin
    a.box((3.62, 3.02, 1.0), at=(L * 0.2 + 2.6, yA, 4.3), origin='b', mat="glass")
    for dx in (-1.5, 1.5):
        a.beam((L * 0.2 + 2.6 + dx, yA, 0.3), (L * 0.2 + 2.6 + dx, yA, 3.0), 0.25, mat="metal")
    b.commit("annex", a)
    b.add(stairs(rise=3.0, run=4.0), at=(L * 0.2 + 4.6, yA - 0.6, 0), rot=(0, 0, 180), name="stairs")
    b.socket("pit")
    b.socket("roof", at=(0, 0, H + rise))
    b.socket("conveyor_out", at=(0, -W / 2, 0))


@part("Scenery.Bulk.TransferHouse", show=[{}, dict(size=8.0, height=14.0, house_h=5.0)])
def scenery_transfer_house(b, size=12.0, height=20.0, house_h=8.0, stair_side='-X'):
    """Conveyor junction / transfer house: four-post braced steel tower carrying a clad house in which
    belts discharge onto each other through chutes (hidden inside), with a zig-zag stair tower.
    Conveyors simply run into the open frame or the clad house at their own levels.
    ORIGIN: ground, centre of the footprint.  Extent: x,y +-size/2 (stair tower +5 m on stair_side),
    z 0..height (+ roof rise 0.8).
    Params: size (square footprint), height (roof eaves), house_h (clad part height), stair_side
      ('-X' | '+X' | '-Y' | '+Y').
    Sockets: floor (house floor centre), roof."""
    S, H = float(size), float(height)
    zf = H - house_h
    m = b.buf()
    c = S / 2 - 0.3
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((0.6, 0.6, zf), at=(sx * c, sy * c, 0), origin='b', mat="metal")
            m.box((1.2, 1.2, 0.5), at=(sx * c, sy * c, 0), origin='b', mat="concrete")
    nlev = max(1, int(round(zf / 6.0)))
    for k in range(1, nlev + 1):
        z = zf * k / nlev
        z0 = zf * (k - 1) / nlev
        for s in (-1, 1):
            m.beam((-c, s * c, z), (c, s * c, z), 0.35, 0.5, mat="metal")
            m.beam((s * c, -c, z), (s * c, c, z), 0.35, 0.5, mat="metal")
            # X bracing on each face
            m.beam((-c, s * c, z0), (c, s * c, z), 0.2, mat="metal")
            m.beam((c, s * c, z0), (-c, s * c, z), 0.2, mat="metal")
            m.beam((s * c, -c, z0), (s * c, c, z), 0.2, mat="metal")
            m.beam((s * c, c, z0), (s * c, -c, z), 0.2, mat="metal")
    m.box((S, S, 0.4), at=(0, 0, zf), origin='b', mat="concrete")
    m.box((S - 0.2, S - 0.2, house_h), at=(0, 0, zf), origin='b', mat="body")
    m.extrude([(-S / 2 - 0.4, H), (S / 2 + 0.4, H), (S / 2 + 0.4, H + 0.15), (0, H + 0.8), (-S / 2 - 0.4, H + 0.15)],
              S + 0.6, plane='YZ', mat="concrete")
    # louvre band and a window strip
    for s in (-1, 1):
        m.box((S * 0.8, 0.03, 0.9), at=(0, s * (S / 2 - 0.085), zf + house_h - 2.0), origin='b', mat="glass")
        m.box((0.03, S * 0.8, 0.9), at=(s * (S / 2 - 0.085), 0, zf + house_h - 2.0), origin='b', mat="glass")
    b.commit("tower", m)
    # zig-zag stair tower beside the stair_side face
    ang = {'-X': 180, '+X': 0, '-Y': -90, '+Y': 90}[stair_side]
    st = b.empty("stair_frame", rot=(0, 0, ang))
    flights = max(1, int(round(zf / 3.0)))
    rise = zf / flights
    s2 = b.buf()
    xo = S / 2 + 2.0
    for k in range(flights + 1):
        z = rise * k
        s2.box((3.0, 4.6, 0.15), at=(xo, 0, z - 0.15), origin='b', mat="metal")       # landings
    for sy in (-1, 1):
        for sx in (-1, 1):
            s2.box((0.2, 0.2, zf), at=(xo + sx * 1.4, sy * 2.2, 0), origin='b', mat="metal")
    b.commit("stair_landings", s2, parent=st)
    for k in range(flights):
        y0 = -1.6 if k % 2 == 0 else 1.6
        b.add(stairs(rise=rise, run=rise * 1.2, width=0.9),
              at=(xo + (-0.7 if k % 2 == 0 else 0.7), y0, rise * k),
              rot=(0, 0, 90 if k % 2 == 0 else -90), parent=st, name=f"flight{k:02d}")
    b.socket("floor", at=(0, 0, zf + 0.4))
    b.socket("roof", at=(0, 0, H))


@part("Scenery.Bulk.SampleStation", show=[{}])
def scenery_sample_station(b, belt_z=4.5, length=8.0, width=7.0, height=4.0):
    """Mechanical sampling station straddling a conveyor (along X at y=0, belt top at belt_z): a clad
    sampler house on four legs over the belt with a primary cutter hood, a sample-preparation hut at
    ground level beside it (-Y), a chute pipe between them and an access stair.
    ORIGIN: ground on the conveyor centreline under the house centre.
    Extent: x +-length/2 (stair to +length/2+5), y -(width/2+7) .. width/2, z 0..belt_z+1.4+height.
    Params: belt_z (belt top of the sampled conveyor), length, width, height (house).
    Sockets: house (house floor centre), hut (hut roof centre)."""
    L, W = float(length), float(width)
    zf = belt_z + 1.6
    m = b.buf()
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((0.4, 0.4, zf), at=(sx * (L / 2 - 0.4), sy * (W / 2 - 0.3), 0), origin='b', mat="metal")
    for sy in (-1, 1):
        m.beam((-L / 2 + 0.4, sy * (W / 2 - 0.3), zf), (L / 2 - 0.4, sy * (W / 2 - 0.3), zf), 0.3, 0.45, mat="metal")
        m.beam((-L / 2 + 0.4, sy * (W / 2 - 0.3), 0.3), (L / 2 - 0.4, sy * (W / 2 - 0.3), zf - 0.5), 0.15, mat="metal")
    m.box((L, W, 0.3), at=(0, 0, zf), origin='b', mat="concrete")
    m.box((L - 0.3, W - 0.3, height), at=(0, 0, zf + 0.3), origin='b', mat="body")
    m.box((L, W, 0.2), at=(0, 0, zf + 0.3 + height), origin='b', mat="body")
    m.box((L * 0.6, 0.03, 0.8), at=(0, W / 2 - 0.13, zf + 0.3 + height - 1.6), origin='b', mat="glass")
    # cutter hood just above the belt
    m.box((2.0, 3.0, zf - belt_z - 0.25), at=(0, 0, belt_z + 0.25), origin='b', mat="accent")
    # prep hut at ground, -Y side, chute pipe from house to hut
    yh = -(W / 2 + 3.5)
    m.box((6.0, 5.0, 3.2), at=(0, yh, 0), origin='b', mat="body")
    m.box((6.3, 5.3, 0.2), at=(0, yh, 3.2), origin='b', mat="concrete")
    m.box((0.03, 2.5, 0.9), at=(3.0 + 0.015, yh, 1.4), origin='b', mat="glass")
    m.pipe([(1.5, -W / 2 + 0.2, zf + 0.5), (1.5, yh + 2.0, 3.4)], 0.18, mat="metal")
    b.commit("station", m)
    st = b.add(stairs(rise=zf, run=zf * 1.1, width=0.8), at=(L / 2 + zf * 1.1, W / 2 + 0.6, 0), rot=(0, 0, 180),
               name="stairs")
    b.socket("house", at=(0, 0, zf + 0.3))
    b.socket("hut", at=(0, yh, 3.4))


@part("Scenery.Bulk.BeltPortal", show=[{}])
def scenery_belt_portal(b, width=4.0, length=3.0, height=2.4, wall=0.35):
    """Concrete tunnel portal where a conveyor emerges from an underground reclaim / dump-pit tunnel: a
    box culvert mouth on a short apron, opening facing +X, with low wing walls and a dark tunnel void.
    ORIGIN: ground, on the conveyor centreline at the mouth (the belt leaves towards +X).
    Extent: x about -(length+0.15)..1.35 (apron), y about +-(width/2 + 1.3) (wing walls), z 0..height.
    Params: width, length, height (outside), wall (thickness).
    Sockets: mouth (origin), belt (belt-top point inside the mouth, z = 1.0)."""
    W, L, H, t = float(width), float(length), float(height), float(wall)
    m = b.buf()
    m.box((L, W, t), at=(-L / 2, 0, H - t), origin='b', mat="concrete")                       # roof slab
    for s in (-1, 1):
        m.box((L, t, H - t), at=(-L / 2, s * (W / 2 - t / 2), 0), origin='b', mat="concrete")  # side walls
        m.box((0.4, 1.4, H * 0.6), at=(0.1, s * (W / 2 + 0.6), 0), origin='b', mat="concrete", rot=(0, 0, s * 25))
    m.box((t, W, H), at=(-L + t / 2, 0, 0), origin='b', mat="concrete")                       # back (earth side)
    m.box((L - t, W - 2 * t, 0.02), at=(-L / 2, 0, 0), origin='b', mat="dark")                 # void floor
    m.box((0.02, W - 2 * t, H - t), at=(-L + t + 0.01, 0, 0), origin='b', mat="dark")          # tunnel darkness
    m.box((L + 1.5, W + 2.0, 0.15), at=(-L / 2 + 0.6, 0, 0), origin='b', mat="concrete")       # apron
    b.commit("portal", m)
    b.socket("mouth")
    b.socket("belt", at=(-L + 0.6, 0, 1.0))


# ----------------------------------------------------------------------------------------------
# register the scenario(s) that use these parts (mvk.scenarios is not scanned by core.discover)
# ----------------------------------------------------------------------------------------------
try:
    import mvk.scenarios.bulk_port  # noqa: registers the scenario
except Exception:
    import traceback; traceback.print_exc()
