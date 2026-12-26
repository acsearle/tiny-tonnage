"""Scenery parts for construction-site / general-transport dioramas (P.Scenery.*).

Static, low-poly (0.3-1 m detail) set dressing for the S.* scenarios: ground slabs (optionally with a
rectangular hole for a trench), sealed and unsealed roads with markings, earthworks (embankments, cut
hills, benches, pads), a shored pipe trench, concrete culvert pipes (optionally slung for lifting),
temporary fence lines, jersey barriers, a bunded site fuel tank, a portable site hut ("donga"), an
earth-bunded sediment pond and a trailer-mounted lighting tower.

Conventions: metres, +X along the item's length, +Z up.  Every item states its origin, extent and
sockets.  Materials: 'terrain' (earth), 'concrete', 'metal' (also used for asphalt), 'body' (paint,
road markings), 'cargo' (gravel / crushed rock), 'accent', 'dark', 'glass'.

At the end of this module the earthmoving scenario module is imported so that core.discover()
registers S.Site.Earthmoving (mvk/scenarios is not auto-discovered).
"""
from math import sin, cos, radians
from mvk.core import part, STD


def _spread(length, step):
    """Evenly spaced positions across a length, about `step` apart, centred on 0."""
    n = max(1, int(round(length / step)))
    return [(-length / 2 + (i + 0.5) * length / n) for i in range(n)]


# ----------------------------------------------------------------------------------------------
# ground
# ----------------------------------------------------------------------------------------------
@part("Scenery.Ground", show=[dict(length=40.0, width=30.0), dict(length=40.0, width=30.0, hole_l=12.0, hole_w=3.0)])
def scenery_ground(b, length=100.0, width=100.0, thick=0.5, mat="terrain", hole_l=0.0, hole_w=0.0, hole_x=0.0,
                   hole_y=0.0):
    """Flat ground slab (the base of a diorama), optionally with ONE rectangular hole (for a trench, pit or
    basement: put a P.Scenery.Trench of the same opening into it).
    ORIGIN: centre of the slab, z=0 = top surface.  Extent: x +-length/2, y +-width/2, z -thick..0.
    Params: length, width, thick, mat ('terrain' | 'concrete' | 'cargo'), hole_l / hole_w (size of the hole,
    0 = none), hole_x / hole_y (centre of the hole).  Sockets: none.  12-48 tris."""
    m = b.buf()
    L, W = float(length), float(width)
    if hole_l <= 0 or hole_w <= 0:
        m.box((L, W, thick), at=(0, 0, -thick), origin='b', mat=mat)
    else:
        x0, x1 = hole_x - hole_l / 2, hole_x + hole_l / 2
        y0, y1 = hole_y - hole_w / 2, hole_y + hole_w / 2
        X0, X1, Y0, Y1 = -L / 2, L / 2, -W / 2, W / 2
        # four slabs around the hole: full-width strips at -Y / +Y, then the two side pieces
        for (a0, a1, c0, c1) in ((X0, X1, Y0, y0), (X0, X1, y1, Y1), (X0, x0, y0, y1), (x1, X1, y0, y1)):
            if a1 - a0 > 1e-3 and c1 - c0 > 1e-3:
                m.box((a1 - a0, c1 - c0, thick), at=((a0 + a1) / 2, (c0 + c1) / 2, -thick), origin='b', mat=mat)
    b.commit("ground", m)


@part("Scenery.Earthwork", show=[{}, dict(length=30.0, width=12.0, height=1.5, run=3.0, end_run=6.0),
                                  dict(length=40.0, width=20.0, height=7.0, run=10.0, run_px=3.0, end_run=12.0,
                                       end_run_px=2.5, crest=0.8, mat_px="cargo")])
def scenery_earthwork(b, length=20.0, width=10.0, height=1.0, run=2.0, run_px=None, end_run=None, end_run_px=None,
                      mat="terrain", crest=0.0, mat_px=None):
    """Trapezoidal earthwork: road / rail embankment, platform pad, bench, spoil bank, or (with long gentle
    runs and a steep face) a hill being cut.  Flat top length x width at `height`, batter slopes down to the
    ground on all four sides.  Each side's slope is given as a horizontal RUN (0 = vertical face):
    run = the -Y side (and +Y unless run_px is given); end_run = the -X end (default = run) and end_run_px
    = the +X end (default = end_run).  A 2:1 embankment of height h has run 2h.  crest > 0 rounds the top
    edges for natural ground: a flatter shoulder band rising `crest` to a top inset by 4 x crest.
    ORIGIN: centre of the TOP footprint on the ground (z=0).
    Extent: x -(length/2+end_run)..(length/2+end_run_px), y -(width/2+run)..(width/2+run_px), z 0..height
    (+crest).  Material mat ('terrain' earth, 'cargo' crushed rock, 'concrete' hardstand); mat_px (default
    = mat) gives the +X batter alone another material, e.g. 'cargo' for the fresh rock of an active cut face.
    Sockets: top (top centre), top_px / top_nx (top at the +X / -X crest edge), toe_px / toe_nx (+X / -X toe).
    12 / 20 tris."""
    ry0 = float(run)
    ry1 = ry0 if run_px is None else float(run_px)
    rx0 = ry0 if end_run is None else float(end_run)
    rx1 = rx0 if end_run_px is None else float(end_run_px)
    L2, W2, H = length / 2, width / 2, float(height)
    m = b.buf()
    v = [(-L2 - rx0, -W2 - ry0, 0), (L2 + rx1, -W2 - ry0, 0), (L2 + rx1, W2 + ry1, 0), (-L2 - rx0, W2 + ry1, 0)]
    if crest <= 0:
        v += [(-L2, -W2, H), (L2, -W2, H), (L2, W2, H), (-L2, W2, H)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    else:
        # rounded shoulder: the batter meets the top edge, then a flatter band rises `crest` to an inset top
        c = min(crest * 4.0, 0.45 * min(length, width))
        v += [(-L2, -W2, H), (L2, -W2, H), (L2, W2, H), (-L2, W2, H),
              (-L2 + c, -W2 + c, H + crest), (L2 - c, -W2 + c, H + crest), (L2 - c, W2 - c, H + crest),
              (-L2 + c, W2 - c, H + crest)]
        f = [(0, 3, 2, 1), (8, 9, 10, 11), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
             (4, 5, 9, 8), (5, 6, 10, 9), (6, 7, 11, 10), (7, 4, 8, 11)]
    face_px = (1, 2, 6, 5)                       # the +X batter quad (same index in both layouts)
    mpx = mat if mat_px is None else mat_px
    m.raw(v, [q for q in f if q != face_px], mat=mat)
    m.raw(v, [face_px], mat=mpx)
    b.commit("earth", m)
    b.socket("top", at=(0, 0, H))
    b.socket("top_px", at=(L2, 0, H))
    b.socket("top_nx", at=(-L2, 0, H))
    b.socket("toe_px", at=(L2 + rx1, 0, 0))
    b.socket("toe_nx", at=(-L2 - rx0, 0, 0))


# ----------------------------------------------------------------------------------------------
# roads
# ----------------------------------------------------------------------------------------------
ROAD_Z = 0.06       # sealed road surface above the ground it lies on
TRACK_Z = 0.04      # unsealed road / hardstand surface above the ground


@part("Scenery.Road", show=[dict(length=40.0), dict(length=40.0, sealed=False, lanes=2, lane_w=4.5, shoulder=0.0,
                                                     gaps=((-4.0, 4.0, 0), (10.0, 16.0, 1)))])
def scenery_road(b, length=60.0, lanes=2, lane_w=3.5, shoulder=1.5, sealed=True, markings=True, dash=3.0,
                 gap=9.0, kerb=False, gaps=()):
    """Straight road segment along X.  sealed=True: asphalt ('metal' grey) carriageway with white edge lines
    and a dashed centre / lane line, sealed shoulders, gravel verge strips; sealed=False: unsealed haul road /
    site access track (crushed rock 'cargo', low windrows of material along both edges, no markings).
    ORIGIN: centre of the road on the ground; the running surface is at z = ROAD_Z (0.06, sealed) or
    TRACK_Z (0.04, unsealed): place vehicles at that height.
    Extent: x +-length/2, y +-(lanes*lane_w/2 + shoulder + 0.6 verge / 0.8 windrow).
    Params: length, lanes, lane_w, shoulder (sealed width outside the edge line), sealed, markings, dash / gap
    (centre-line dash pattern), kerb (raised concrete kerbs instead of gravel verges), gaps (unsealed only:
    openings in the edge windrows for junctions / loading bays, a tuple of (x0, x1) or (x0, x1, side) in
    road-local x, side +1 = the +Y windrow, -1 = the -Y windrow, 0 / omitted = both).
    Sockets: lane_1 .. lane_<lanes> (lane centres on the surface, lane_1 at -Y), edge_l / edge_r (+Y / -Y
    carriageway edge at the surface).  ~40-300 tris per 60 m."""
    L = float(length)
    cw = lanes * lane_w
    half = cw / 2 + shoulder
    m = b.buf()
    if sealed:
        z = ROAD_Z
        m.box((L, 2 * half, z), origin='b', mat="metal")
        for s in (1, -1):
            if kerb:
                m.box((L, 0.3, z + 0.15), at=(0, s * (half + 0.15), 0), origin='b', mat="concrete")
            else:
                m.box((L, 0.6, z * 0.6), at=(0, s * (half + 0.3), 0), origin='b', mat="cargo")
        if markings:
            for s in (1, -1):        # edge lines
                m.box((L, 0.15, 0.012), at=(0, s * (cw / 2 - 0.1), z), origin='b', mat="body")
            for k in range(1, lanes):  # dashed lane / centre lines
                y = -cw / 2 + k * lane_w
                p = dash + gap
                n = int(L // p)
                for i in range(n):
                    x = -L / 2 + (i + 0.5) * L / n
                    m.box((dash, 0.15, 0.012), at=(x, y, z), origin='b', mat="body")
    else:
        z = TRACK_Z
        m.box((L, 2 * half, z), origin='b', mat="cargo")
        for s in (1, -1):        # graded windrows along the edges, broken at the gaps
            prof = [(-0.8, 0), (0.0, 0), (-0.25, 0.35)] if s < 0 else [(0.0, 0), (0.8, 0), (0.25, 0.35)]
            cuts = sorted((max(-L / 2, g[0]), min(L / 2, g[1])) for g in gaps
                          if (len(g) < 3 or g[2] == 0 or g[2] == s) and g[1] > g[0])
            x = -L / 2
            for (g0, g1) in cuts + [(L / 2, L / 2)]:
                if g0 - x > 0.3:
                    m.extrude(prof, g0 - x, plane='YZ', at=((x + g0) / 2, s * half, 0), mat="terrain")
                x = max(x, g1)
    for k in range(lanes):
        b.socket(f"lane_{k + 1}", at=(0, -cw / 2 + (k + 0.5) * lane_w, z))
    b.socket("edge_l", at=(0, cw / 2, z))
    b.socket("edge_r", at=(0, -cw / 2, z))
    b.commit("road", m)


# ----------------------------------------------------------------------------------------------
# trench, culvert
# ----------------------------------------------------------------------------------------------
@part("Scenery.Trench", show=[{}, dict(length=12.0, shields=0)])
def scenery_trench(b, length=24.0, width=2.0, depth=2.4, batter=0.3, shields=2, shield_l=4.0, bedding=True):
    """Open pipe / culvert trench dug into the ground: battered earth walls, a gravel bedding layer and
    steel trench-shoring shields (two side plates braced by spreader struts).  Use with a P.Scenery.Ground
    whose hole matches the trench OPENING (length x (width + 2*batter)).
    ORIGIN: centre of the trench opening at ground level (z=0); trench runs along X.
    Extent: x +-length/2, y +-(width/2 + batter), z -depth..0 (shield tops 0.3 above ground).
    Params: length, width (at the floor), depth, batter (each wall leans back by this much over its
    depth), shields (number of shoring boxes, spaced along the trench), shield_l, bedding (gravel floor).
    Sockets: floor (centre of the trench floor / bedding top), end_px, end_nx (floor at the two ends).
    ~40 tris + 80 per shield."""
    L2, w2, D = length / 2, width / 2, float(depth)
    t2 = w2 + batter
    m = b.buf()
    bz = 0.15 if bedding else 0.0
    # walls (inward-facing quads), floor, end walls
    v = [(-L2, -w2, -D), (L2, -w2, -D), (L2, w2, -D), (-L2, w2, -D),
         (-L2, -t2, 0), (L2, -t2, 0), (L2, t2, 0), (-L2, t2, 0)]
    f = [(0, 1, 2, 3), (0, 4, 5, 1), (2, 6, 7, 3), (1, 5, 6, 2), (3, 7, 4, 0)]
    m.raw(v, f, mat="terrain")
    if bedding:
        m.box((length, width, bz), at=(0, 0, -D), origin='b', mat="cargo")
    if shields > 0:
        xs = [0.0]
        if shields > 1:
            xs = [-L2 + shield_l / 2 + 0.3 + i * (length - shield_l - 0.6) / (shields - 1) for i in range(shields)]
        hz = D + 0.3 - bz
        for x in xs:
            for s in (1, -1):
                m.box((shield_l, 0.12, hz), at=(x, s * (w2 - 0.08), -D + bz), origin='b', mat="accent")
                for dx in (-shield_l / 2 + 0.25, shield_l / 2 - 0.25):   # vertical end stiffeners
                    m.box((0.2, 0.06, hz), at=(x + dx, s * (w2 - 0.17), -D + bz), origin='b', mat="accent")
            for dx in (-shield_l / 2 + 0.5, shield_l / 2 - 0.5):
                for zz in (-D + bz + 0.9, -0.6):
                    m.tube((x + dx, -w2 + 0.14, zz), (x + dx, w2 - 0.14, zz), 0.07, mat="metal", segs=6)
    b.commit("trench", m)
    b.socket("floor", at=(0, 0, -D + bz))
    b.socket("end_px", at=(L2, 0, -D + bz))
    b.socket("end_nx", at=(-L2, 0, -D + bz))


@part("Scenery.Culvert", show=[{}, dict(sling=True), dict(d=0.9, length=2.44, box=True)])
def scenery_culvert(b, d=1.2, length=2.44, wall=0.12, box=False, sling=False, sling_h=1.6):
    """Precast concrete culvert unit: a spigot-and-socket pipe (box=False: inside diameter d) or a box
    culvert (box=True: square d x d inside).  sling=True adds a two-leg chain sling from a master ring
    above the unit (hang it on a crane hook).
    ORIGIN: centre of the underside (resting on the ground / trench bedding); the bore runs along X.
    Extent: x +-length/2 (socket collar +0.0), y +-(d/2 + wall [+0.06 collar]), z 0..d+2*wall
    (sling apex at d + 2*wall + sling_h).
    Sockets: top (crown centre), lift (sling master ring, or the crown if no sling), bore (axis centre).
    ~70-130 tris."""
    R = d / 2 + wall
    m = b.buf()
    if box:
        o = d + 2 * wall
        # hollow square: four slabs
        m.box((length, o, wall), at=(0, 0, 0), origin='b', mat="concrete")
        m.box((length, o, wall), at=(0, 0, o - wall), origin='b', mat="concrete")
        for s in (1, -1):
            m.box((length, wall, d), at=(0, s * (d / 2 + wall / 2), wall), origin='b', mat="concrete")
        top = o
    else:
        h = length / 2
        prof = [(d / 2, -h), (R, -h), (R, h - 0.25), (R + 0.06, h - 0.2), (R + 0.06, h), (d / 2, h)]
        m.lathe(prof + [(d / 2, -h)], axis='X', at=(0, 0, R), segs=12, mat="concrete", caps=False, smooth=True)
        top = 2 * R
    b.commit("culvert", m)
    lift = (0, 0, top)
    if sling:
        s = b.buf()
        ap = (0, 0, top + sling_h)
        for sx in (1, -1):
            s.tube((sx * length * 0.32, 0, top - 0.05), ap, 0.035, mat="dark", segs=4)
        s.lathe([(0.12, -0.03), (0.12, 0.03)], axis='Y', at=(0, 0, top + sling_h + 0.1), segs=8, mat="metal")
        b.commit("sling", s)
        lift = (0, 0, top + sling_h + 0.2)
    b.socket("top", at=(0, 0, top))
    b.socket("lift", at=lift)
    b.socket("bore", at=(0, 0, top / 2))


# ----------------------------------------------------------------------------------------------
# fences, barriers
# ----------------------------------------------------------------------------------------------
@part("Scenery.Fence", show=[dict(length=12.0), dict(length=12.0, style='security')])
def scenery_fence(b, length=30.0, height=2.0, panel=3.3, style='temporary'):
    """Fence line along +X.  style 'temporary': free-standing mesh panels in a tubular frame on concrete
    feet (construction-site hoarding); 'security': galvanised posts with top / mid / bottom rails and
    angled barbed-wire outriggers.  The mesh itself is too fine to model; vertical wires every ~0.6 m
    suggest it.
    ORIGIN: start of the line on the ground; runs to x=length.  Extent: y +-0.35 (feet), z 0..height.
    Sockets: start, end.  ~110 tris per 3.3 m panel."""
    n = max(1, int(round(length / panel)))
    p = length / n
    m = b.buf()
    if style == 'temporary':
        for i in range(n):
            x0, x1 = i * p + 0.04, (i + 1) * p - 0.04
            z0, z1 = 0.12, height
            for (a, c) in (((x0, 0, z0), (x1, 0, z0)), ((x0, 0, z1), (x1, 0, z1)),
                           ((x0, 0, z0), (x0, 0, z1)), ((x1, 0, z0), (x1, 0, z1))):
                m.beam(a, c, 0.04, mat="metal")
            k = max(2, int(p / 0.6))
            for j in range(1, k):
                x = x0 + (x1 - x0) * j / k
                m.beam((x, 0, z0), (x, 0, z1), 0.015, mat="metal")
            m.beam((x0, 0, (z0 + z1) / 2), (x1, 0, (z0 + z1) / 2), 0.015, mat="metal")
        for i in range(n + 1):
            m.box((0.6, 0.2, 0.12), at=(i * p, 0, 0), origin='b', mat="concrete", taper=(0.8, 0.8))
    else:
        for i in range(n + 1):
            m.tube((i * p, 0, 0), (i * p, 0, height), 0.03, mat="metal", segs=6)
            m.tube((i * p, 0, height), (i * p, -0.35, height + 0.35), 0.02, mat="metal", segs=4)
        for z in (0.1, height / 2, height - 0.05):
            m.tube((0, 0, z), (length, 0, z), 0.02, mat="metal", segs=4)
        for k in range(1, 4):
            m.tube((0, -0.12 * k, height + 0.12 * k), (length, -0.12 * k, height + 0.12 * k), 0.008, mat="dark", segs=3)
        for i in range(n):
            k = max(2, int(p / 0.6))
            for j in range(1, k):
                x = i * p + p * j / k
                m.beam((x, 0, 0.1), (x, 0, height - 0.05), 0.012, mat="metal")
    b.commit("fence", m)
    b.socket("start", at=(0, 0, 0))
    b.socket("end", at=(length, 0, 0))


@part("Scenery.Barrier", show=[dict(length=12.0)])
def scenery_barrier(b, length=12.0, unit=2.0, height=0.81):
    """Line of precast concrete New-Jersey safety barriers (traffic separation, trench / edge protection).
    ORIGIN: start of the line on the ground; runs to x=length.  Extent: y +-0.30, z 0..height.
    Sockets: start, end.  ~20 tris per 2 m unit."""
    n = max(1, int(round(length / unit)))
    u = length / n
    prof = [(-0.30, 0.0), (0.30, 0.0), (0.30, 0.08), (0.16, 0.33), (0.09, height), (-0.09, height), (-0.16, 0.33),
            (-0.30, 0.08)]
    m = b.buf()
    for i in range(n):
        m.extrude(prof, u - 0.04, plane='YZ', at=((i + 0.5) * u, 0, 0), mat="concrete")
    b.commit("barrier", m)
    b.socket("start", at=(0, 0, 0))
    b.socket("end", at=(length, 0, 0))


# ----------------------------------------------------------------------------------------------
# site facilities
# ----------------------------------------------------------------------------------------------
@part("Scenery.FuelTank", show=[{}])
def scenery_fuel_tank(b, length=6.0, d=2.4, bund=True):
    """Site diesel storage: horizontal steel tank on two saddles inside a low concrete bund, with a
    walkway + ladder on top, vent pipe, and a dispenser cabinet with hose reel at the +X end (trucks and
    machines refuel from the +X side).
    ORIGIN: centre of the bund on the ground.  Extent: x -(length/2+0.9)..(length/2+1.6), y +-(d/2+0.9),
    z 0..d+0.9 (+1.1 handrail).  Sockets: dispenser (fuelling point, +X side, 1.0 above ground), top.
    ~600 tris."""
    m = b.buf()
    R = d / 2
    zc = 0.55 + R
    bl, bw = length + 1.8, d + 1.8
    if bund:
        m.box((bl, bw, 0.12), origin='b', mat="concrete")
        for s in (1, -1):
            m.box((bl, 0.2, 0.7), at=(0, s * (bw / 2 - 0.1), 0), origin='b', mat="concrete")
            m.box((0.2, bw, 0.7), at=(s * (bl / 2 - 0.1), 0, 0), origin='b', mat="concrete")
    prof = [(0.0, -length / 2 - 0.15), (R * 0.75, -length / 2 - 0.1), (R, -length / 2 + 0.15),
            (R, length / 2 - 0.15), (R * 0.75, length / 2 + 0.1), (0.0, length / 2 + 0.15)]
    m.lathe(prof, axis='X', at=(0, 0, zc), segs=16, mat="body")
    for x in (-length * 0.3, length * 0.3):
        m.extrude([(-R * 0.8, 0.12), (R * 0.8, 0.12), (R * 0.55, zc - R * 0.6), (-R * 0.55, zc - R * 0.6)], 0.25,
                  plane='YZ', at=(x, 0, 0), mat="metal")
    m.box((length * 0.7, 0.8, 0.05), at=(0, 0, zc + R), origin='b', mat="metal")
    m.handrail([(-length * 0.35, 0.4, zc + R + 0.05), (length * 0.35, 0.4, zc + R + 0.05)], h=1.0)
    m.handrail([(-length * 0.35, -0.4, zc + R + 0.05), (length * 0.35, -0.4, zc + R + 0.05)], h=1.0)
    for z in (0.3, 0.7, 1.1, 1.5, 1.9, 2.3, 2.7, 3.1):
        if z < zc + R:
            m.beam((-length * 0.35 - 0.15, R * 0.85 + 0.2, z), (-length * 0.35 + 0.35, R * 0.85 + 0.2, z), 0.03,
                   mat="accent")
    for dx in (-0.15, 0.35):
        m.beam((-length * 0.35 + dx, R * 0.85 + 0.2, 0.12), (-length * 0.35 + dx, R * 0.85 + 0.2, zc + R + 1.0),
               0.05, mat="accent")
    m.tube((length * 0.25, -0.3, zc + R - 0.1), (length * 0.25, -0.3, zc + R + 0.9), 0.05, mat="metal", segs=6)
    # dispenser cabinet outside the bund on +X
    xd = bl / 2 + 0.7
    m.box((0.6, 0.9, 1.6), at=(xd, 0, 0), origin='b', mat="accent")
    m.box((0.62, 0.5, 0.35), at=(xd, 0, 1.0), origin='b', mat="glass")
    m.cyl(0.3, 0.3, axis='Y', at=(xd, 0.6, 0.6), mat="dark", segs=10)
    m.pipe([(bl / 2 - 0.2, 0, 0.9), (xd - 0.3, 0, 0.9)], 0.05)
    b.commit("tank", m)
    b.socket("dispenser", at=(xd + 0.3, 0, 1.0))
    b.socket("top", at=(0, 0, zc + R))


@part("Scenery.Hut", show=[{}, dict(length=6.0, windows=2)])
def scenery_hut(b, length=12.0, width=3.3, height=2.9, windows=4, blocks=0.4, ac=True, steps=True):
    """Portable site building ("donga" / site office / crib room): a transportable steel-framed hut on
    timber blocks, low-pitch roof, glazed windows along the -Y long side (and one each end), personnel
    door with landing and steps on the -Y side, split-system air-conditioner units on the +Y wall.
    ORIGIN: centre of the footprint on the ground.  Extent: x +-length/2, y -(width/2+1.2 steps)..
    (width/2+0.4 ac), z 0..blocks+height+0.15.
    Sockets: door (top of the landing, -Y side), roof (roof centre), floor.  ~300-500 tris."""
    m = b.buf()
    L2, W2 = length / 2, width / 2
    z0 = blocks
    for x in _spread(length - 0.6, 2.5):
        for s in (1, -1):
            m.box((0.35, 0.35, z0), at=(x, s * (W2 - 0.3), 0), origin='b', mat="cargo")
    m.box((length, width, 0.2), at=(0, 0, z0), origin='b', mat="dark")
    m.box((length - 0.04, width - 0.04, height - 0.2), at=(0, 0, z0 + 0.2), origin='b', mat="body")
    # roof: slight gable along X, 0.1 overhang
    zr = z0 + height
    m.extrude([(-W2 - 0.1, zr - 0.02), (W2 + 0.1, zr - 0.02), (W2 + 0.1, zr + 0.04), (0, zr + 0.18),
               (-W2 - 0.1, zr + 0.04)], length + 0.2, plane='YZ', mat="metal")
    # windows on -Y
    door_x = -L2 + 1.6
    xs = [x for x in _spread(length, length / max(1, windows)) if abs(x - door_x) > 1.3]
    for x in xs:
        m.box((1.2, 0.04, 0.9), at=(x, -W2 - 0.01, z0 + 1.15), origin='b', mat="glass")
        m.box((1.4, 0.18, 0.06), at=(x, -W2 - 0.08, z0 + 2.12), origin='b', mat="metal")   # hood
    for s in (1, -1):
        m.box((0.04, 1.0, 0.8), at=(s * (L2 + 0.01), 0, z0 + 1.2), origin='b', mat="glass")
    m.box((0.95, 0.05, 2.05), at=(door_x, -W2 - 0.02, z0 + 0.2), origin='b', mat="accent")
    if steps:
        m.box((1.5, 1.2, 0.08), at=(door_x, -W2 - 0.6, z0 + 0.12), origin='b', mat="metal")
        for k in range(1, 3):
            m.box((1.2, 0.3, 0.05), at=(door_x + 1.35, -W2 - 0.6, z0 * k / 3), origin='b', mat="metal")
        m.handrail([(door_x - 0.75, -W2 - 1.2, z0 + 0.2), (door_x + 0.75, -W2 - 1.2, z0 + 0.2)], h=0.9)
    if ac:
        for x in (-L2 * 0.5, L2 * 0.5):
            m.box((0.8, 0.3, 0.6), at=(x, W2 + 0.17, 0.0 + z0 * 0.2), origin='b', mat="body")
            m.box((0.06, 0.06, 1.2), at=(x, W2 + 0.04, z0 + 0.6), origin='b', mat="metal")
    b.commit("hut", m)
    b.light("door", "wall", at=(door_x, -W2 - 0.1, z0 + 2.5), pitch=-55, yaw=-90)
    b.socket("door", at=(door_x, -W2 - 0.6, z0 + 0.2))
    b.socket("roof", at=(0, 0, zr + 0.18))
    b.socket("floor", at=(0, 0, z0 + 0.2))


@part("Scenery.Pond", show=[{}])
def scenery_pond(b, length=30.0, width=18.0, bund_h=1.2, crest_w=2.5, run=2.4, freeboard=0.4, spillway=True):
    """Sediment basin / site water pond: a rectangular earth bund ring (crest width crest_w, 2:1 batters
    inside and out) holding a still water surface, with an optional rock-lined spillway notch on the +X
    side.  Built on flat ground (no excavation below z=0).
    ORIGIN: centre on the ground.  length / width are the OUTER toe dimensions.
    Extent: x +-length/2, y +-width/2, z 0..bund_h.  Water at z = bund_h - freeboard.
    Sockets: water (centre of the water surface), spillway (+X crest centre).  ~60 tris."""
    m = b.buf()
    L2, W2, H = length / 2, width / 2, float(bund_h)
    rings = [(L2, W2, 0.0), (L2 - run, W2 - run, H), (L2 - run - crest_w, W2 - run - crest_w, H),
             (L2 - 2 * run - crest_w, W2 - 2 * run - crest_w, 0.05)]
    pts = []
    for (a, c, z) in rings:
        pts.append([(-a, -c, z), (a, -c, z), (a, c, z), (-a, c, z)])
    m.loft(pts, mat="terrain", caps=False)
    ai, ci = rings[-1][0], rings[-1][1]
    m.raw([(-ai, -ci, 0.05), (ai, -ci, 0.05), (ai, ci, 0.05), (-ai, ci, 0.05)], [(0, 1, 2, 3)], mat="terrain")
    zw = H - freeboard
    t = (zw - 0.05) / (H - 0.05)
    aw = ai + (L2 - run - crest_w - ai) * t
    cw = ci + (W2 - run - crest_w - ci) * t
    m.box((2 * aw, 2 * cw, 0.02), at=(0, 0, zw - 0.02), origin='b', mat="water")
    if spillway:
        xs = L2 - run - crest_w / 2
        m.box((crest_w + 2 * run, 3.0, 0.35), at=(xs, 0, H - 0.3), origin='b', mat="concrete", taper=(0.7, 1.0))
    b.commit("pond", m)
    b.socket("water", at=(0, 0, zw))
    b.socket("spillway", at=(L2 - run - crest_w / 2, 0, H))


@part("Scenery.LightTower", show=[{}, dict(deployed=False)])
def scenery_light_tower(b, mast=8.5, deployed=True, yaw=0.0):
    """Mobile lighting tower (diesel generator on a single-axle trailer with a telescopic mast and a bar of
    four floodlights; outrigger jacks down when deployed).  Lamps face +X (rotate the instance to aim).
    ORIGIN: centre of the trailer footprint on the ground; drawbar points -X.
    Extent: x -2.6..1.2, y +-0.8 (outriggers +-1.6 deployed), z 0..mast+0.6 deployed (2.5 stowed).
    Params: mast (deployed mast-top height), deployed, yaw (lamp bar about the mast, degrees).
    Sockets: lamps (centre of the lamp bar), hitch (drawbar eye).  ~400 tris."""
    m = b.buf()
    m.box((2.4, 1.3, 1.25), at=(0, 0, 0.45), origin='b', mat="accent", taper=(0.97, 0.9))
    m.box((2.0, 0.04, 0.4), at=(0.0, -0.64, 0.95), origin='b', mat="dark")
    for s in (1, -1):
        m.lathe([(0.0, -0.1), (0.3, -0.1), (0.3, 0.1), (0.0, 0.1)], axis='Y', at=(0, s * 0.72, 0.3), segs=10,
                mat="dark")
        m.box((0.7, 0.12, 0.25), at=(0, s * 0.72, 0.62), origin='b', mat="dark")
    m.beam((-1.2, 0.3, 0.5), (-2.55, 0, 0.45), 0.08, mat="dark")
    m.beam((-1.2, -0.3, 0.5), (-2.55, 0, 0.45), 0.08, mat="dark")
    m.tube((-2.2, 0, 0.45), (-2.2, 0, 0.0), 0.04, segs=6)
    top = (mast if deployed else 2.5)
    # mast: 3 telescopic stages
    zb = 1.7
    rs = [0.11, 0.085, 0.065]
    seg = (top - zb) / 3
    for i, r in enumerate(rs):
        m.tube((0.7, 0, zb + i * seg - (0.2 if i else 0)), (0.7, 0, zb + (i + 1) * seg), r, segs=8)
    if not deployed:
        m.tube((0.7, 0, 1.7), (0.7, 0, 0.6), 0.11, segs=8)
    m.tube((0.7, 0, 1.7), (0.7, 0, 1.0), 0.13, segs=8)
    # lamp bar
    ca, sa = cos(radians(yaw)), sin(radians(yaw))
    for k, (u, w) in enumerate(((-0.7, 0.25), (-0.23, 0.25), (0.23, 0.25), (0.7, 0.25))):
        x, y = 0.7 + 0.1 * ca - u * sa, u * ca + 0.1 * sa
        m.box((0.18, 0.42, 0.42), at=(x, y, top + 0.15), rot=(0, -15, yaw), origin='b', mat="body")
        m.box((0.03, 0.36, 0.36), at=(x + 0.1 * ca, y + 0.1 * sa, top + 0.18), rot=(0, -15, yaw), origin='b',
              mat="glass")
    m.beam((0.7 + 0.1 * ca + 0.9 * sa, 0.1 * sa - 0.9 * ca, top + 0.1), (0.7 + 0.1 * ca - 0.9 * sa,
           0.1 * sa + 0.9 * ca, top + 0.1), 0.08, mat="metal")
    if deployed:
        for sx in (-0.9, 0.9):
            for s in (1, -1):
                m.beam((sx, s * 0.6, 0.55), (sx, s * 1.5, 0.55), 0.1, mat="accent")
                m.tube((sx, s * 1.5, 0.55), (sx, s * 1.5, 0.0), 0.05, segs=6)
                m.box((0.3, 0.3, 0.04), at=(sx, s * 1.5, 0), origin='b', mat="metal")
    b.commit("tower", m)
    for s, n in ((1, "l"), (-1, "r")):                  # one light per two lamps
        o = 0.2 * ca - s * 0.46 * sa, 0.2 * sa + s * 0.46 * ca
        b.light("lamps_" + n, "flood", at=(0.7 + o[0], o[1], top + 0.36), pitch=-34 if deployed else -14,
                yaw=yaw + s * 24)
    b.socket("lamps", at=(0.7, 0, top + 0.35))
    b.socket("hitch", at=(-2.55, 0, 0.45))


@part("Scenery.PileRow", show=[{}, dict(n=3, cast=0)])
def scenery_pile_row(b, n=4, spacing=3.0, d=0.9, stickup=0.6, cast=2, bars=1.2):
    """Row of bored piles under construction (bridge abutment / pier foundation): temporary steel casings
    standing proud of the ground; the first `cast` piles are concreted, with a ring of starter bars
    projecting `bars` above the casing (low-poly: 6 bars); the rest are open bores.
    ORIGIN: centre of the first pile on the ground; the row runs along +X.
    Extent: x -d/2..(n-1)*spacing+d/2, y +-d/2, z 0..stickup(+bars).
    Sockets: pile_1 .. pile_<n> (top centre of each casing), next (the first open bore).  ~60-90 tris/pile."""
    m = b.buf()
    r = d / 2
    for i in range(n):
        x = i * spacing
        m.lathe([(r * 0.88, 0.0), (r, 0.0), (r, stickup), (r * 0.88, stickup)], axis='Z', at=(x, 0, 0), segs=12,
                mat="metal", caps=False)
        if i < cast:
            m.cyl(r * 0.88, stickup - 0.05, axis='Z', at=(x, 0, (stickup - 0.05) / 2), segs=12, mat="concrete")
            if bars > 0:
                for k in range(6):
                    a = radians(60 * k + 15)
                    m.beam((x + r * 0.6 * cos(a), r * 0.6 * sin(a), stickup - 0.1),
                           (x + r * 0.6 * cos(a), r * 0.6 * sin(a), stickup + bars), 0.03, mat="dark")
        else:
            m.cyl(r * 0.88, 0.02, axis='Z', at=(x, 0, stickup - 0.3), segs=12, mat="dark")      # dark bore
        b.socket(f"pile_{i + 1}", at=(x, 0, stickup))
    b.commit("piles", m)
    b.socket("next", at=(min(cast, n - 1) * spacing, 0, stickup))


# make the earthmoving diorama discoverable (mvk/scenarios is not imported by core.discover)
try:
    import mvk.scenarios.earthmoving  # noqa: registers the scenario
except Exception:
    import traceback; traceback.print_exc()
