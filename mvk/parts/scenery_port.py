"""Port / container-terminal SCENERY parts (P.Scenery.Port.*): quay wall, apron slab, water, paint
markings, fence, gatehouse, office, workshop shed, rail buffer stop.

Scenery is static, low-poly (0.3-1 m detail) and deliberately secondary to the vehicles.  Materials are
the scenery tints from core.MATS ('concrete', 'terrain', 'water') plus the usual clay tints.
Conventions: metres, +Z up; every part states its origin, extent and sockets.  Long things (quay, slab,
water, markings, fence) run along X.

At the end of this module the container-terminal scenario module is imported so that core.discover()
(which does not import mvk.scenarios) registers S.Port.Container."""
from math import tan, atan, cos, radians, degrees
from mvk.core import part, STD


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _quad(m, x0, y0, x1, y1, z, mat):
    """One upward-facing rectangle (2 tris) at height z."""
    m.raw([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], mat=mat)


# ----------------------------------------------------------------------------------------------
# ground, quay, water
# ----------------------------------------------------------------------------------------------
@part("Scenery.Port.Quay", show=[dict(length=60)])
def scenery_port_quay(b, length=120.0, deck=6.0, height=4.5, below=3.0, fender_pitch=18.0,
                      bollard_pitch=24.0, ladder_pitch=48.0):
    """Container-berth QUAY WALL strip: the front `deck` metres of the quay deck with its vertical
    sheet-pile / concrete face, cope edge, cell fenders (rubber cone + steel panel), mooring bollards and
    recessed ladders.  Place a P.Scenery.Port.Apron behind it (from y = deck) and P.Scenery.Port.Water
    in front of it at z = -height.
    ORIGIN: quay deck top (z=0) on the FACE line (y=0) at the x-centre.  Water side is -Y, land +Y.
    Extent: x +-length/2; y -1.9 (fender panels) .. +deck; z -(height+below) .. +0.9 (bollard heads).
    Params: length; deck (strip depth); height (deck above the water surface); below (wall continues under
      the water surface); fender_pitch, bollard_pitch, ladder_pitch (0 = none).
    Sockets: face (0,0,0); water (0,0,-height) = water level at the face; berth (0,-1.9,-height) = where a
      moored hull's side touches the fender panels at the waterline; deck_back (0,deck,0)."""
    L, D, H = float(length), float(deck), float(height)
    zb = -(H + below)
    m = b.buf()
    # deck strip + face (one block), cope kerb along the edge
    m.box((L, D, H + below), at=(0, D / 2, zb), origin='b', mat="concrete")
    m.box((L, 0.5, 0.18), at=(0, 0.25, 0), origin='b', mat="concrete")
    # face rubbing strip / cope beam lip
    m.box((L, 0.25, 0.9), at=(0, -0.12, -0.55), mat="concrete")
    # fenders: rubber cone on the wall, steel panel in front (faces hull)
    n = max(1, int(L // fender_pitch))
    for i in range(n):
        x = -L / 2 + (i + 0.5) * L / n
        m.cyl(0.75, 1.3, axis='Y', r2=0.55, at=(x, -0.9, -H + 1.6), mat="dark", segs=10)
        m.box((2.6, 0.3, 3.4), at=(x, -1.75, -H + 1.6), mat="metal")
        m.box((2.6, 0.04, 3.4), at=(x, -1.92, -H + 1.6), mat="dark")       # UHMW face pads
        m.beam((x - 1.0, -0.15, -0.6), (x - 1.0, -1.6, -H + 3.1), 0.06, mat="metal")  # chains
        m.beam((x + 1.0, -0.15, -0.6), (x + 1.0, -1.6, -H + 3.1), 0.06, mat="metal")
    # bollards (tee-head), on the deck 1.2 m behind the face
    if bollard_pitch > 0:
        n = max(1, int(L // bollard_pitch))
        for i in range(n):
            x = -L / 2 + (i + 0.5) * L / n + 3.0
            m.box((0.9, 0.9, 0.12), at=(x, 1.2, 0), origin='b', mat="metal")
            m.cyl(0.28, 0.65, axis='Z', at=(x, 1.2, 0.44), mat="dark", segs=10)
            m.cyl(0.42, 0.12, axis='Z', at=(x, 1.2, 0.8), mat="dark", segs=10)
            m.box((0.95, 0.2, 0.16), at=(x, 1.2, 0.66), mat="dark")
    # recessed ladders (rails standing proud of the face, yellow)
    if ladder_pitch > 0:
        n = max(1, int(L // ladder_pitch))
        for i in range(n):
            x = -L / 2 + (i + 0.5) * L / n - fender_pitch / 2
            for dx in (-0.25, 0.25):
                m.box((0.06, 0.08, H + 0.6), at=(x + dx, -0.02, -H - 0.6), origin='b', mat="accent")
            for k in range(int(H / 0.6)):
                m.box((0.5, 0.06, 0.04), at=(x, -0.02, -H + 0.3 + 0.6 * k), mat="accent")
    b.commit("quay", m)
    b.socket("face", at=(0, 0, 0))
    b.socket("water", at=(0, 0, -H))
    b.socket("berth", at=(0, -1.92, -H))
    b.socket("deck_back", at=(0, D, 0))


@part("Scenery.Port.Apron", show=[dict(length=40, width=30)])
def scenery_port_apron(b, length=120.0, width=60.0, depth=7.5, mat="concrete", joints=0.0):
    """Paved terminal APRON / yard slab: a block with its top at ground level whose sides form the
    diorama's cut edge.  Optionally scored with expansion-joint lines (`joints` = bay size, 0 = none).
    ORIGIN: top surface centre (z=0).  Extent: x +-length/2, y +-width/2, z -depth..0 (joints +0.005).
    Params: length, width, depth, mat ('concrete' | 'terrain' | ...), joints.
    Sockets: top."""
    m = b.buf()
    m.box((length, width, depth), at=(0, 0, -depth), origin='b', mat=mat)
    if joints > 0:
        nx, ny = int(length // joints), int(width // joints)
        for i in range(1, nx):
            x = -length / 2 + i * length / nx
            _quad(m, x - 0.04, -width / 2, x + 0.04, width / 2, 0.005, "dark")
        for j in range(1, ny):
            y = -width / 2 + j * width / ny
            _quad(m, -length / 2, y - 0.04, length / 2, y + 0.04, 0.005, "dark")
    b.commit("slab", m)
    b.socket("top", at=(0, 0, 0))


@part("Scenery.Port.Water", show=[dict(length=60, width=30)])
def scenery_port_water(b, length=200.0, width=50.0, depth=3.0, seabed=True):
    """Harbour WATER body cut out as a diorama block: flat water surface, water-tinted sides and an
    optional darker seabed slab under it (shows on the cut edge).
    ORIGIN: water surface centre (z=0).  Extent: x +-length/2, y +-width/2, z -(depth+1 if seabed) .. 0.
    Sockets: surface."""
    m = b.buf()
    m.box((length, width, depth), at=(0, 0, -depth), origin='b', mat="water")
    if seabed:
        m.box((length, width, 1.0), at=(0, 0, -depth - 1.0), origin='b', mat="terrain")
    b.commit("water", m)
    b.socket("surface", at=(0, 0, 0))


@part("Scenery.Port.Marking", show=[dict(length=20), dict(length=20, dash=3, gap=3, width=0.3, mat="accent")])
def scenery_port_marking(b, length=50.0, width=0.15, dash=0.0, gap=0.0, mat="body"):
    """Painted road / yard MARKING line along X: solid (dash=0) or dashed (dash, gap).  Flat quads 2 cm
    above the ground (no z-fighting with the slab).
    ORIGIN: line centre on the ground.  Extent: x +-length/2, y +-width/2, z 0.02.
    Params: length, width, dash, gap, mat ('body' white-ish, 'accent' yellow).  Sockets: none."""
    m = b.buf()
    L = float(length)
    if dash <= 0:
        _quad(m, -L / 2, -width / 2, L / 2, width / 2, 0.02, mat)
    else:
        p = dash + gap
        n = max(1, int((L + gap) // p))
        x0 = -(n * p - gap) / 2
        for i in range(n):
            _quad(m, x0 + i * p, -width / 2, x0 + i * p + dash, width / 2, 0.02, mat)
    b.commit("paint", m)


# ----------------------------------------------------------------------------------------------
# fence, gate, buildings, rail end
# ----------------------------------------------------------------------------------------------
@part("Scenery.Port.Fence", show=[dict(length=30)])
def scenery_port_fence(b, length=60.0, height=2.6, post_pitch=3.0, outrigger=True):
    """Security FENCE along X: steel posts, top / mid / bottom rails and an inclined barbed-wire
    outrigger (towards -Y, the outside).  The mesh itself is omitted (invisible at 0.1 m/px).
    ORIGIN: ground at the fence-line centre.  Extent: x +-length/2, y -0.45..+0.05, z 0..height+0.45.
    Sockets: end_a (-length/2,0,0), end_b (+length/2,0,0)."""
    L, H = float(length), float(height)
    m = b.buf()
    n = max(1, int(round(L / post_pitch)))
    for i in range(n + 1):
        x = -L / 2 + i * L / n
        m.box((0.07, 0.07, H), at=(x, 0, 0), origin='b', mat="metal")
        if outrigger:
            m.beam((x, 0, H), (x, -0.4, H + 0.42), 0.04, mat="metal")
    for z in (0.08, H * 0.5, H - 0.04):
        m.beam((-L / 2, 0, z), (L / 2, 0, z), 0.04, mat="metal")
    if outrigger:
        for k in (0.33, 0.66, 1.0):
            m.beam((-L / 2, -0.4 * k, H + 0.42 * k), (L / 2, -0.4 * k, H + 0.42 * k), 0.025, mat="dark")
    b.commit("fence", m)
    b.socket("end_a", at=(-L / 2, 0, 0))
    b.socket("end_b", at=(L / 2, 0, 0))


@part("Scenery.Port.Gatehouse", show=[{}, dict(lanes=2)])
def scenery_port_gatehouse(b, lanes=4, lane_w=4.5, length=22.0, clear=5.8):
    """Terminal truck GATE: a flat canopy on columns over `lanes` truck lanes running along X, with
    raised kerb islands between the lanes carrying glazed check booths, OCR portal frames and yellow
    boom barriers (down, across each lane at the -X exit end of the canopy).
    ORIGIN: ground at the gate centre.  Lanes run along X; lane i centre y = (i - (lanes-1)/2) * lane_w.
    Extent: x +-(length/2 + 1), y +-(lanes*lane_w/2 + 1.0), z 0..clear+1.3.
    Params: lanes, lane_w, length (canopy depth along X), clear (clearance under the canopy).
    Sockets: lane_1..lane_N (lane centres on the ground), top."""
    n = int(lanes)
    W = n * lane_w + 2.0
    m = b.buf()
    ys = [(i - (n - 1) / 2) * lane_w for i in range(n)]
    edges = [(i - n / 2) * lane_w for i in range(n + 1)]
    for y in edges:
        # kerb island with booth
        m.box((length + 2.0, 1.4, 0.2), at=(0, y, 0), origin='b', mat="concrete")
        for x in (-length / 2 + 1.0, length / 2 - 1.0):
            m.box((0.5, 0.5, clear), at=(x, y, 0.2), origin='b', mat="metal")
        m.box((2.4, 1.1, 2.5), at=(1.5, y, 0.2), origin='b', mat="body")
        m.box((2.2, 1.14, 1.0), at=(1.5, y, 1.3), origin='b', mat="glass")
        m.box((2.6, 1.3, 0.12), at=(1.5, y, 2.7), origin='b', mat="dark")
        # yellow bollard at island nose
        m.cyl(0.18, 1.1, axis='Z', at=(length / 2 + 0.6, y, 0.75), mat="accent", segs=8)
        m.cyl(0.18, 1.1, axis='Z', at=(-length / 2 - 0.6, y, 0.75), mat="accent", segs=8)
    for i, y in enumerate(ys):
        # boom barrier from the island on the -Y side of the lane, across the lane
        yb = y - lane_w / 2
        m.box((0.4, 0.4, 1.1), at=(-length / 2 + 0.4, yb + 0.45, 0.2), origin='b', mat="accent")
        m.beam((-length / 2 + 0.4, yb + 0.45, 1.15), (-length / 2 + 0.4, yb + lane_w - 0.5, 1.15), 0.09,
               mat="accent")
        # OCR camera portal at the +X entry
        m.beam((length / 2 - 3.0, yb + 0.3, clear - 0.6), (length / 2 - 3.0, yb + lane_w - 0.3, clear - 0.6),
               0.25, mat="metal")
    # canopy roof with fascia
    m.box((length + 2.0, W, 0.9), at=(0, 0, clear), origin='b', mat="body")
    m.box((length + 2.2, W + 0.2, 0.35), at=(0, 0, clear + 0.9), origin='b', mat="accent")
    m.box((length - 1.0, W - 3.0, 0.4), at=(0, 0, clear + 0.9), origin='b', mat="metal")  # roof plant
    b.commit("gate", m)
    for i, y in enumerate(ys):                          # canopy downlights, one per lane at each end
        for x, n in ((length / 2 - 4.0, "in"), (-length / 2 + 4.0, "out")):
            b.light(f"lane_{i + 1}_{n}", "wall", at=(x, y, clear - 0.05), pitch=-90, cd=2500)
    for i, y in enumerate(ys):
        b.socket(f"lane_{i + 1}", at=(0, y, 0))
    b.socket("top", at=(0, 0, clear + 1.3))


@part("Scenery.Port.Office", show=[{}, dict(length=18, width=10, floors=2)])
def scenery_port_office(b, length=30.0, width=14.0, floors=3, floor_h=3.6, entrance=True):
    """Terminal ADMIN / OFFICE block: flat-roofed box with continuous ribbon windows on every floor (all
    four sides), floor-slab bands, a roof parapet with plant units and a stair/lift core, an entrance
    canopy on +X.
    ORIGIN: ground at the footprint centre.  Extent: x +-length/2 (+2.4 canopy on +X), y +-width/2,
    z 0..floors*floor_h + 3.0 (roof plant).
    Sockets: entrance (length/2 + 2.4, 0, 0), roof."""
    L, Wd, H = float(length), float(width), floors * floor_h
    m = b.buf()
    m.box((L, Wd, 0.4), at=(0, 0, 0), origin='b', mat="concrete")            # plinth
    m.box((L - 0.2, Wd - 0.2, H), at=(0, 0, 0.4), origin='b', mat="body")
    for f in range(floors):
        z = 0.4 + f * floor_h + 1.0
        m.box((L - 1.2, Wd - 0.2 + 0.04, 1.6), at=(0, 0, z), origin='b', mat="glass")
        m.box((L - 0.2 + 0.04, Wd - 1.2, 1.6), at=(0, 0, z), origin='b', mat="glass")
        m.box((L + 0.1, Wd + 0.1, 0.25), at=(0, 0, 0.4 + (f + 1) * floor_h - 0.3), origin='b', mat="concrete")
    top = 0.4 + H
    m.box((L, Wd, 0.6), at=(0, 0, top), origin='b', mat="concrete")             # parapet (top band)
    m.box((L - 0.8, Wd - 0.8, 0.02), at=(0, 0, top + 0.6), origin='b', mat="dark")  # roof membrane
    m.box((5.0, 4.0, 3.0), at=(-L / 2 + 4.0, 0, top), origin='b', mat="concrete")   # stair core
    for i in range(3):
        m.box((2.2, 1.6, 1.4), at=(-L / 2 + 10.0 + i * 3.4, Wd / 2 - 2.5, top + 0.6), origin='b', mat="metal")
    if entrance:
        m.box((2.4, 6.0, 0.3), at=(L / 2 + 1.2, 0, 3.2), origin='b', mat="body")
        for y in (-2.7, 2.7):
            m.box((0.2, 0.2, 3.2), at=(L / 2 + 2.2, y, 0), origin='b', mat="metal")
        m.box((0.05, 3.0, 2.6), at=(L / 2 - 0.08, 0, 0.4), origin='b', mat="glass")
    b.commit("office", m)
    if entrance:
        b.light("entrance", "wall", at=(L / 2 + 1.2, 0, 3.1), pitch=-75, cd=2500)
    b.socket("entrance", at=(L / 2 + 2.4, 0, 0))
    b.socket("roof", at=(0, 0, top + 0.6))


@part("Scenery.Port.Shed", show=[{}, dict(length=24, width=16, height=9, doors=1)])
def scenery_port_shed(b, length=48.0, width=26.0, height=17.0, doors=2, door_w=10.0, door_h=15.5,
                      pitch=6.0):
    """Maintenance WORKSHOP SHED (tall enough for straddle carriers): portal-frame building with a
    low-pitch gable roof (ridge along X), clad walls with a clerestory glazing band, and `doors` large
    roller doors on the +Y long side (the door bays are set back 0.1 m so they read as openings).
    ORIGIN: ground at the footprint centre.  Extent: x +-length/2, y +-width/2, z 0..height + width/2*tan(pitch).
    Sockets: door_1..door_N (ground in front of each door, y = width/2 + 1), roof."""
    L, Wd, H = float(length), float(width), float(height)
    rise = Wd / 2 * tan(radians(pitch))
    m = b.buf()
    # walls with gable ends: extrude the gable profile along X
    prof = [(-Wd / 2, 0), (Wd / 2, 0), (Wd / 2, H), (0, H + rise), (-Wd / 2, H)]
    m.extrude(prof, L, plane='YZ', mat="body")
    # roof sheets overhanging
    ang = degrees(atan(rise / (Wd / 2)))
    half = (Wd / 2 + 0.6) / cos(radians(ang))
    for s in (-1, 1):
        m.box((L + 1.0, half, 0.25), at=(0, s * (Wd / 2 + 0.6) / 2, H + rise / 2 - 0.6 * rise / Wd + 0.15),
              rot=(-s * ang, 0, 0), mat="metal")
    # clerestory band on long sides
    for s in (-1, 1):
        m.box((L - 2.0, 0.04, 1.2), at=(0, s * (Wd / 2 + 0.02), H - 2.2), origin='b', mat="glass")
    # doors on +Y
    n = int(doors)
    xs = [(i - (n - 1) / 2) * (L / max(n, 1)) for i in range(n)]
    for x in xs:
        m.box((door_w, 0.08, door_h), at=(x, Wd / 2 + 0.01, 0), origin='b', mat="dark")
        m.box((door_w + 0.6, 0.4, 0.5), at=(x, Wd / 2 + 0.2, door_h), origin='b', mat="accent")
    # personnel door + ventilators on the ridge
    m.box((1.0, 0.06, 2.2), at=(L / 2 - 3.0, Wd / 2 + 0.03, 0), origin='b', mat="dark")
    for i in range(3):
        m.box((1.2, 1.2, 0.8), at=(-L / 3 + i * L / 3, 0, H + rise - 0.1), origin='b', mat="metal")
    b.commit("shed", m)
    for i, x in enumerate(xs):
        b.socket(f"door_{i + 1}", at=(x, Wd / 2 + 1.0, 0))
        b.light(f"door_{i + 1}", "flood", at=(x, Wd / 2 + 0.6, door_h + 0.5), pitch=-60, yaw=90, cd=14000, range=36)
    b.socket("roof", at=(0, 0, H + rise))


@part("Scenery.Port.BufferStop")
def scenery_port_bufferstop(b):
    """Rail BUFFER STOP for the end of a siding: a braced steel frame carrying two buffers at coupler
    height, on its own short concrete block.  Sits ON a P.Track.Rail like a rail vehicle: buffer faces
    towards +X (the approaching train).
    ORIGIN: top of rail (place at z = STD RAIL_TOP over the track centreline), at the buffer faces.
    Extent: x -3.2..0, y +-1.3, z -0.18..1.55.  Sockets: face (0,0,COUPLER_Z)."""
    m = b.buf()
    cz = STD["COUPLER_Z"]
    m.box((3.0, 2.6, 0.5), at=(-1.8, 0, -0.18), origin='b', mat="concrete")
    m.box((0.35, 2.6, 0.45), at=(-0.75, 0, cz), mat="accent")                  # headstock
    for y in (-0.87, 0.87):
        m.cyl(0.2, 0.45, axis='X', at=(-0.35, y, cz), mat="metal", segs=10)
        m.cyl(0.3, 0.08, axis='X', at=(-0.06, y, cz), mat="dark", segs=10)
        m.beam((-0.75, y, cz - 0.2), (-0.9, y, 0.32), 0.18, mat="accent")
        m.beam((-0.9, y, cz + 0.15), (-2.9, y, 0.32), 0.16, mat="accent")
    m.box((0.2, 2.6, 0.2), at=(-2.9, 0, 0.32), origin='b', mat="accent")
    b.commit("stop", m)
    b.socket("face", at=(0, 0, cz))


# register the scenario(s) that use these parts (mvk.scenarios is not auto-discovered)
try:
    import mvk.scenarios.port_container  # noqa: registers S.Port.Container
except Exception:
    import traceback
    traceback.print_exc()
