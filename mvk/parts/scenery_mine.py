"""Open-cut mine scenery: bench terrain blocks (optionally with a bucket-wheel / shovel cut recessed into
the face), haul-road ramps and road strips, safety berms (windrows), blast-hole drill patterns, a dug-in
pit sump with a skid-mounted dewatering pump and a lay-flat poly pipeline.

All static, low-poly (0.3-1 m detail).  Materials: 'terrain' (in-situ ground, benches, berms), 'cargo'
(compacted crushed-rock road running surfaces, drill cuttings: a slightly lighter warm dirt tone - haul roads
are NOT paved), 'water', 'dark' (poly pipe), 'body' / 'accent' / 'metal' (pump set).
Registered as P.Scenery.Mine.*.  Generic site furniture comes from mvk/parts/scenery_site.py
(P.Scenery.Ground - the pit floor slab, with a hole for the sump -, P.Scenery.Hut, P.Scenery.LightTower).
Used by S.Mine.OpenCut (mvk/scenarios/mine_opencut.py) but generic: stack P.Scenery.Mine.Bench blocks
crest-to-toe to make any pit wall, lay P.Scenery.Mine.Ramp against a face to join two levels.

Common conventions: +X is the direction a bench face looks (down-slope), +Y along the bench; z=0 at the
surface the item stands on.  Terrain blocks are solids that reach down to a flat underside (`base`) so a
diorama cut through them shows a clean section.
"""
from math import tan, sin, cos, radians, atan2, degrees, hypot, pi
from mvk.core import part, MeshBuf


def _hash(i, seed=0):
    """Deterministic pseudo-random value in [-1, 1] (no RNG state)."""
    x = sin(i * 12.9898 + seed * 78.233 + 0.5) * 43758.5453
    return 2.0 * (x - int(x) if x >= 0 else x - int(x) + 1.0) - 1.0


def _wheel_paths(lo, hi):
    """Centre lines of the darker wheel-path bands on a haul road running between y=lo and y=hi: two lanes,
    each with its two dual-wheel tracks (~5.6 m apart, as on a 793-class truck)."""
    w = hi - lo
    if w < 9.0:
        return [lo + w * 0.3, hi - w * 0.3]
    out = []
    for lc in (lo + w * 0.27, hi - w * 0.27):
        out += [lc - 2.8, lc + 2.8]
    return out


# ----------------------------------------------------------------------------------------------
# terrain
# ----------------------------------------------------------------------------------------------
@part("Scenery.Mine.Bench", show=[{}, dict(length=60, top=30, height=15, face_angle=55, base=20, rough=0),
                                   dict(length=80, top=30, cut=(-25.0, 20.0, 5.0))])
def scenery_bench(b, length=100.0, top=60.0, height=13.0, face_angle=65.0, base=30.0, rough=1.0, seed=0,
                  cut=None):
    """One bench of an open-cut pit wall: a terrain block whose flat top (the bench floor) ends at a crest,
    from which the bench FACE drops at `face_angle` towards +X to the toe, `height` below.  Stack blocks
    crest-to-toe (the next lower block's back edge at this block's toe, its top at z=-height) to build a
    pit wall; the block reaches down to z=-base so a diorama edge shows a solid section.
    The crest and toe lines and a mid-face line wander by up to `rough` metres (deterministic, `seed`) so
    the face reads as blasted rock rather than a ruler-straight cut.
    ORIGIN: on the crest line, centre of the length, top surface level (z=0).
    EXTENT: x -top .. height/tan(face_angle) (+-rough), y +-length/2, z -base..0.
    Params: length (along Y), top (bench floor width behind the crest, along -X), height (face height),
      face_angle (degrees from horizontal: 60-75 hard rock, 45-55 soft overburden), base (depth of the block
      underside below the crest; must exceed height), rough, seed, cut = (y0, y1, depth) or None: a crescent
      recess where a bucket wheel / shovel is working the face - between y0 and y1 the whole face (crest,
      mid-face and toe) is set back towards -X by up to `depth` (smooth crescent, deepest mid-way); the
      ground in front of the recessed toe stays at the toe level, so the cut floor joins the bench below.
    Sockets: crest (origin), toe (height/tan(face_angle), 0, -height), back (-top, 0, 0), top_mid
      (-top/2, 0, 0).  ~100-300 tris."""
    base = max(base, height + 0.5)
    run = height / tan(radians(face_angle))
    n = max(2, int(round(length / 9.0)))
    ys = [-length / 2 + length * i / n for i in range(n + 1)]
    if cut:
        c0, c1, cd = cut
        c0, c1 = max(-length / 2 + 0.5, min(c0, c1)), min(length / 2 - 0.5, max(c0, c1))
        ys = [y for y in ys if not (c0 - 3.0 < y < c1 + 3.0)] + [c0 + (c1 - c0) * k / 8 for k in range(9)]
        ys.sort()
    else:
        c0 = c1 = cd = 0.0

    def recess(y):
        if not cut or not (c0 < y < c1):
            return 0.0
        t = (y - c0) / (c1 - c0)
        return cd * sin(pi * t) ** 0.6

    rings = []
    for i, y in enumerate(ys):
        edge = i in (0, len(ys) - 1)
        jc = 0 if edge else rough * _hash(i, seed)
        jm = 0 if edge else rough * 1.6 * _hash(i + 101, seed)
        jt = 0 if edge else rough * _hash(i + 211, seed)
        r = recess(y)
        pts = [(-top, -base), (-top, 0.0), (jc - r, 0.0), (run * 0.5 + jm - r, -height * 0.5),
               (run + jt - r, -height), (run + rough + 0.01, -height), (run + rough + 0.01, -base)]
        rings.append([(x, y, z) for x, z in pts])
    m = b.buf()
    m.loft(rings, mat="terrain")
    b.commit("block", m)
    b.socket("crest")
    b.socket("toe", at=(run, 0, -height))
    b.socket("back", at=(-top, 0, 0))
    b.socket("top_mid", at=(-top / 2, 0, 0))


@part("Scenery.Mine.Ramp", show=[{}, dict(length=60, rise=6, width=20, landing=8, side='left')])
def scenery_ramp(b, length=130.0, width=30.0, rise=13.0, landing=0.0, batter=45.0, side='right',
                 berm=True, road=True, end='batter'):
    """Haul-road ramp built against a pit wall, joining a lower level to the next bench: a terrain wedge
    whose running surface climbs along +X from z=0 to z=rise (10 % grade = 130 m for a 13 m bench), then
    runs level for `landing` metres.  The open (outer) side is battered at `batter` and carries a safety
    windrow (P.Scenery.Mine.Berm); the wall side is vertical and is meant to be buried a few metres into the
    bench block behind it, reaching past the upper crest so there is no notch at the top (the face then
    rises above the ramp surface lower down, like a ramp cut into the wall).
    The top end is battered down to the lower level (end='batter') or cut off vertically (end='cut': for a
    ramp that runs into the edge of a diorama, or butts against the next bench).  road=True lays a graded crushed-rock
    road surface ('cargo', 15 cm proud) on the running surface, with darker wheel-path bands ('terrain').
    ORIGIN: centre of the running surface where it meets the lower level (x=0, z=0).
    EXTENT: x 0..length+landing(+rise/tan(batter) with end='batter'), y +-width/2 plus the batter on the open side
      (side='right' -> open side is -Y; 'left' -> +Y), z 0..rise.
    Params: length (slope length), width (running width incl. berm), rise, landing, batter (side / end
      slope, degrees), side, berm, road, end 'batter'|'cut'.
    Sockets: bottom (origin), top (length, 0, rise), landing_end (length+landing, 0, rise), mid
      (length/2, 0, rise/2).  Use the grade angle atan(rise/length) to pitch vehicles on the slope."""
    s = -1 if side == 'right' else 1          # open side sign
    tb = 1.0 / tan(radians(batter))
    L2 = length + landing
    xe = L2 + (rise * tb if end == 'batter' else 0.01)

    def h_at(x):
        return rise * min(1.0, max(0.0, x / length)) if length > 0 else rise

    xs = [0.0, length * 0.5, length]
    if landing > 0:
        xs.append(L2)
    rings = []
    for x in xs:
        h = max(0.02, h_at(x))
        w_in, w_out = -s * width / 2, s * width / 2
        ring = [(x, w_in, 0.0), (x, w_in, h), (x, w_out, h), (x, w_out + s * h * tb, 0.0)]
        rings.append(ring)
    # battered top end down to the lower level
    rings.append([(xe, -s * width / 2, 0.0), (xe, -s * width / 2, 0.02), (xe, s * width / 2, 0.02),
                  (xe, s * width / 2 + s * 0.02 * tb, 0.0)])
    m = b.buf()
    m.loft([[p for p in r] for r in rings], mat="terrain")
    b.commit("wedge", m)
    bw = 4.0 if berm else 0.0
    if road:
        r = b.buf()
        y0, y1 = -s * (width / 2 - 0.3), s * (width / 2 - bw - 0.3)
        lo, hi = min(y0, y1), max(y0, y1)
        pts = [(x, h_at(x) + 0.15) for x in (0.0, length)] + ([(L2, rise + 0.15)] if landing > 0 else [])
        for (xa, za), (xb, zb) in zip(pts[:-1], pts[1:]):
            r.raw([(xa, lo, za), (xb, lo, zb), (xb, hi, zb), (xa, hi, za)], [(0, 1, 2, 3)], mat="cargo")
            for yr in _wheel_paths(lo, hi):
                r.raw([(xa, yr - 0.6, za + 0.02), (xb, yr - 0.6, zb + 0.02), (xb, yr + 0.6, zb + 0.02),
                       (xa, yr + 0.6, za + 0.02)], [(0, 1, 2, 3)], mat="terrain")
        b.commit("road", r)
    if berm:
        grade = degrees(atan2(rise, length))
        yb = s * (width / 2 - bw / 2)
        b.add(scenery_berm(length=round(hypot(length, rise), 1), width=bw, height=1.8, ends='start'),
              at=(0, yb, 0), rot=(0, -grade, 0), name="berm_slope")
        if landing > 0:
            b.add(scenery_berm(length=landing, width=bw, height=1.8, ends='end'), at=(length, yb, rise),
                  name="berm_landing")
    b.socket("bottom")
    b.socket("top", at=(length, 0, rise))
    b.socket("landing_end", at=(L2, 0, rise))
    b.socket("mid", at=(length / 2, 0, rise / 2))


@part("Scenery.Mine.Road", show=[{}, dict(length=30, width=20, berm='none')])
def scenery_road(b, length=60.0, width=30.0, berm='both', berm_h=1.8, thickness=0.15, ruts=True):
    """Straight graded haul-road strip for 100-400 t haul trucks: a thin running surface of compacted crushed
    rock ('cargo', a little lighter and warmer than the pit floor) with darker wheel-path bands ('terrain',
    two per lane when ruts=True) and optional full-height safety windrows (P.Scenery.Mine.Berm, 1.8 m) along
    its edges.  (P.Scenery.Road(sealed=False) is the light site-track version: 0.35 m verge windrows only.)
    Mine rule of thumb: running width >= 3.5 x the widest truck (a 7.6 m 793 -> ~27 m two-way), berm at
    least half the tyre height (1.8 m for 3.6 m tyres).
    ORIGIN: start of the road, centreline, ground (the strip sits ON the ground, top at z=thickness).
    EXTENT: x 0..length, y +-width/2, z 0..max(thickness, berm_h).
    Params: length (along +X), width (over the berms), berm 'both'|'left'|'right'|'none', berm_h,
      thickness, ruts.
    Sockets: start, end (length, 0, thickness), mid."""
    bw = 2.6 * berm_h
    m = b.buf()
    m.box((length, width, thickness), at=(length / 2, 0, 0), origin='b', mat="cargo")
    if ruts:
        bw0 = 2.6 * berm_h
        lo = -width / 2 + (bw0 if berm in ('right', 'both') else 0.3)
        hi = width / 2 - (bw0 if berm in ('left', 'both') else 0.3)
        for yr in _wheel_paths(lo, hi):
            m.box((length, 1.2, 0.02), at=(length / 2, yr, thickness), origin='b', mat="terrain")
    b.commit("surface", m)
    for sd, sg in (('left', 1), ('right', -1)):
        if berm in (sd, 'both'):
            b.add(scenery_berm(length=length, width=bw, height=berm_h, ends='none'),
                  at=(0, sg * (width / 2 - bw / 2), 0), name=f"berm_{sd}")
    b.socket("start", at=(0, 0, thickness))
    b.socket("end", at=(length, 0, thickness))
    b.socket("mid", at=(length / 2, 0, thickness))


@part("Scenery.Mine.Berm", show=[{}, dict(length=8, height=1.2, width=3.0, ends='both')])
def scenery_berm(b, length=30.0, height=1.8, width=4.7, ends='both', seed=0):
    """Safety windrow / bund: a trapezoid ridge of dumped rock along +X (crest berms, road-edge berms,
    dump-edge stop berms, go-line nose berms).  Height is set to at least half the tyre diameter of the
    biggest truck using the road.  The crest wanders slightly in height (deterministic).
    ORIGIN: start of the ridge, centreline, on the ground.  EXTENT: x 0..length (tapered ends inside it),
    y +-width/2, z 0..height.
    Params: length, height, width (base width), ends 'both'|'start'|'end'|'none' (which ends taper down),
      seed.
    Sockets: start, end (length, 0, 0).  ~40-200 tris."""
    n = max(1, int(round(length / 6.0)))
    taper = min(height * 1.4, length / 3)
    xs = []
    if ends in ('both', 'start'):
        xs += [0.0, taper]
    else:
        xs += [0.0]
    for i in range(1, n):
        x = length * i / n
        if xs[-1] + 0.5 < x < length - taper - 0.5:
            xs.append(x)
    if ends in ('both', 'end'):
        xs += [length - taper, length]
    else:
        xs += [length]
    rings = []
    for k, x in enumerate(xs):
        tapered = (x == 0.0 and ends in ('both', 'start')) or (x == length and ends in ('both', 'end'))
        h = 0.08 if tapered else height * (1.0 + 0.08 * _hash(k, seed))
        w = width * (0.45 if tapered else 1.0)
        tw = 0.12 * width
        rings.append([(x, -w / 2, 0.0), (x, w / 2, 0.0), (x, tw, h), (x, -tw, h)])
    m = b.buf()
    m.loft(rings, mat="terrain")
    b.commit("ridge", m)
    b.socket("start")
    b.socket("end", at=(length, 0, 0))


# ----------------------------------------------------------------------------------------------
# drill & blast
# ----------------------------------------------------------------------------------------------
@part("Scenery.Mine.DrillPattern", show=[{}, dict(rows=3, cols=5, drilled=15)])
def scenery_drill_pattern(b, rows=5, cols=8, burden=7.0, spacing=8.0, drilled=27, stagger=True, d=0.25):
    """Blast-hole drill pattern on a bench top: rows (along X) x cols (along Y) of hole collars.  Drilled
    holes show the ring of drill cuttings ('cargo', ~1.6 m across) around a dark collar; holes not yet
    drilled are surveyed pegs (thin 'accent' stakes).  Holes are numbered row by row, so the first
    `drilled` holes are done and the drill rig stands at the 'next' one.  stagger offsets every second row
    by half a spacing.
    ORIGIN: centre of the pattern on the ground.  EXTENT: x +-(rows-1)*burden/2, y +-(cols-1)*spacing/2
      (+ spacing/2 when staggered) (+0.8 for the cuttings), z 0..0.35 (pegs 0.9).
    Params: rows, cols, burden (row spacing along X), spacing (hole spacing along Y), drilled, stagger,
      d (hole diameter).
    Sockets: first, last, next (position of the first undrilled hole, or the last hole if all are
      drilled).  ~20 tris per drilled hole, 12 per peg."""
    m = b.buf()
    holes = []
    for r in range(rows):
        for c in range(cols):
            x = (r - (rows - 1) / 2) * burden
            y = (c - (cols - 1) / 2) * spacing + (spacing / 2 if (stagger and r % 2) else 0.0)
            if stagger:
                y -= spacing / 4
            holes.append((x, y))
    for k, (x, y) in enumerate(holes):
        if k < drilled:
            m.lathe([(0.0, 0.0), (0.85, 0.0), (0.45, 0.28), (d * 0.9, 0.33), (d * 0.9, 0.2)], axis='Z',
                    at=(x, y, 0), segs=7, mat="cargo", smooth=False, caps=False)
            m.cyl(d * 0.9, 0.02, axis='Z', at=(x, y, 0.2), segs=7, mat="dark")
        else:
            m.box((0.06, 0.06, 0.9), at=(x, y, 0), origin='b', mat="accent")
            m.box((0.04, 0.25, 0.08), at=(x, y + 0.12, 0.8), mat="accent")
    b.commit("holes", m)
    b.socket("first", at=(*holes[0], 0))
    b.socket("last", at=(*holes[-1], 0))
    nxt = holes[min(drilled, len(holes) - 1)]
    b.socket("next", at=(*nxt, 0))


# ----------------------------------------------------------------------------------------------
# site furniture
# ----------------------------------------------------------------------------------------------
# ----------------------------------------------------------------------------------------------
# pit dewatering
# ----------------------------------------------------------------------------------------------
@part("Scenery.Mine.Sump", show=[{}, dict(length=20, width=14, depth=2.5, water=1.2, bund='none')])
def scenery_sump(b, length=40.0, width=26.0, depth=3.5, water=2.0, batter=32.0, bund='nx', seed=0):
    """Pit sump: a rectangular hole DUG INTO the ground, battered sides sloping down at `batter` to a flat
    bottom, with standing water `water` metres below the rim, and an optional spoil bund (P.Scenery.Mine.Berm)
    along one edge (the uphill / wall side).  Drop it into a P.Scenery.Ground with a hole of exactly
    length x width (hole_l=length, hole_w=width) so the slab is open over it.  The rim edges are kept straight
    (to meet the slab hole); the waterline wanders slightly (deterministic, seed).
    ORIGIN: centre of the opening at ground level.  EXTENT: x +-length/2, y +-width/2, z -depth..0
      (bund to +1.5 outside the -X/+X/-Y/+Y edge named by `bund`).
    Params: length (X), width (Y), depth, water (depth of the water surface below the rim), batter (degrees),
      bund 'nx'|'px'|'ny'|'py'|'none', seed.
    Sockets: water (centre of the water surface), edge_px / edge_nx / edge_py / edge_ny (rim mid-points,
      where a dewatering pump stands), suction (a point under water near the +X rim).  ~60-120 tris."""
    tb = 1.0 / tan(radians(batter))
    L2, W2 = length / 2, width / 2
    inset = depth * tb
    if inset > min(L2, W2) - 1.0:
        inset = min(L2, W2) - 1.0
    rim = [(-L2, -W2, 0.0), (L2, -W2, 0.0), (L2, W2, 0.0), (-L2, W2, 0.0)]
    bot = [(-L2 + inset, -W2 + inset, -depth), (L2 - inset, -W2 + inset, -depth), (L2 - inset, W2 - inset, -depth),
           (-L2 + inset, W2 - inset, -depth)]
    m = b.buf()
    verts = rim + bot
    faces = [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)] + [(7, 6, 5, 4)]
    m.raw(verts, faces, mat="terrain")
    # water: an irregular polygon at z=-water inside the batter
    wi = water * tb
    n = 16
    ring = []
    for k in range(n):
        a = 2 * pi * (k + 0.5) / n
        ca, sa = cos(a), sin(a)
        # superellipse (rounded rectangle) fitted inside the battered sides at the water level
        ex = (abs(ca) ** 0.35) * (1 if ca >= 0 else -1)
        ey = (abs(sa) ** 0.35) * (1 if sa >= 0 else -1)
        j = 1.0 - 0.04 * (1 + _hash(k, seed))
        ring.append(((L2 - wi) * ex * j, (W2 - wi) * ey * j, -water))
    m.raw(ring + [(0, 0, -water)], [(k, (k + 1) % n, n) for k in range(n)], mat="water")
    b.commit("sump", m)
    if bund in ('nx', 'px', 'ny', 'py'):
        along_y = bund in ('nx', 'px')
        sg = -1 if bund in ('nx', 'ny') else 1
        ln = (width if along_y else length) + 4.0
        if along_y:
            b.add(scenery_berm(length=ln, height=1.5, width=4.5, ends='both', seed=seed + 3),
                  at=(sg * (L2 + 2.6), -ln / 2, 0), rot=(0, 0, 90), name="bund")
        else:
            b.add(scenery_berm(length=ln, height=1.5, width=4.5, ends='both', seed=seed + 3),
                  at=(-ln / 2, sg * (W2 + 2.6), 0), name="bund")
    b.socket("water", at=(0, 0, -water))
    b.socket("edge_px", at=(L2, 0, 0))
    b.socket("edge_nx", at=(-L2, 0, 0))
    b.socket("edge_py", at=(0, W2, 0))
    b.socket("edge_ny", at=(0, -W2, 0))
    b.socket("suction", at=(L2 - wi - 1.5, 0, -water - 0.5))


@part("Scenery.Mine.Pump", show=[{}])
def scenery_pump(b, length=5.2, width=2.0, height=2.3):
    """Skid-mounted diesel dewatering pump (the self-priming 'sump pump' set beside every pit sump): steel
    skid with lifting eyes, acoustic engine canopy, fuel tank in the skid, and a large pump volute on the
    +X end with a suction pipe dropping towards the water and the discharge flange on top.
    ORIGIN: ground, centre of the skid.  Engine to -X, pump end to +X.
    EXTENT: x -length/2 .. length/2+0.9, y +-width/2, z 0..height (+0.3 exhaust).
    Params: length, width, height.
    Sockets: suction (end of the suction stub, +X side, 0.4 m up), discharge (top of the discharge flange:
      start a P.Scenery.Mine.Pipe here).  ~250 tris."""
    m = b.buf()
    L2, W2 = length / 2, width / 2
    for sy in (-1, 1):
        m.box((length, 0.2, 0.3), at=(0, sy * (W2 - 0.1), 0), origin='b', mat="dark")
        for sx in (-1, 1):
            m.box((0.12, 0.12, 0.25), at=(sx * (L2 - 0.15), sy * (W2 - 0.1), 0.3), origin='b', mat="accent")
    m.box((length, width, 0.45), at=(0, 0, 0.3), origin='b', mat="body")             # base tank
    m.box((length * 0.62, width - 0.15, height - 0.75), at=(-L2 + length * 0.33, 0, 0.75), origin='b',
          mat="accent", taper=(0.98, 0.97))                                             # canopy
    m.box((0.05, width - 0.4, 0.6), at=(-L2 + 0.02, 0, 1.2), origin='b', mat="dark")   # radiator grille
    m.cyl(0.07, 0.45, axis='Z', at=(-L2 + length * 0.45, -0.4, height + 0.1), segs=6, mat="dark")
    xp = L2 - 0.75
    m.cyl(0.62, 0.55, axis='X', at=(xp, 0, 1.4), segs=12, mat="body")                  # volute
    m.cyl(0.3, 0.6, axis='X', at=(xp - 0.55, 0, 1.4), segs=10, mat="metal")            # bearing frame
    m.tube((xp + 0.25, 0, 1.4), (L2 + 0.7, 0, 1.4), 0.17, segs=8, mat="metal")         # suction stub
    m.tube((L2 + 0.7, 0, 1.4), (L2 + 0.9, 0, 0.4), 0.17, segs=8, mat="metal")
    m.tube((xp, 0, 1.9), (xp, 0, 2.5), 0.16, segs=8, mat="metal")                      # discharge riser
    m.cyl(0.26, 0.08, axis='Z', at=(xp, 0, 2.5), segs=10, mat="metal")
    b.commit("pump", m)
    b.socket("suction", at=(L2 + 0.9, 0, 0.4))
    b.socket("discharge", at=(xp, 0, 2.54))


@part("Scenery.Mine.Pipe", show=[{}, dict(points=((0, 0, 0.3), (12, 0, 0.3), (18, 6, 3.0), (30, 6, 3.0)), d=0.6)])
def scenery_pipe(b, points=((0.0, 0.0, 0.25), (20.0, 0.0, 0.25)), d=0.45, mat="dark", flanges=12.0):
    """Lay-flat HDPE poly pipeline (dewatering / slurry / water main) along a polyline of points, lying on
    the ground (or up a batter): black ('dark') pipe of outside diameter d, with a slightly bigger butt-weld
    / flange collar about every `flanges` metres.  Give points with z = ground + d/2 so it lies on the ground.
    ORIGIN: as given by the points (normally the first point is near (0, 0, d/2)).
    EXTENT: the polyline +- d/2.
    Params: points (tuple of (x, y, z)), d, mat, flanges (collar spacing, 0 = none).
    Sockets: start (first point), end (last point).  ~16 tris per metre-segment run + 16 per collar."""
    pts = [tuple(float(c) for c in p) for p in points]
    m = b.buf()
    m.pipe(pts, d / 2, mat=mat, segs=8)
    if flanges and flanges > 0:
        for p0, p1 in zip(pts[:-1], pts[1:]):
            dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            ln = (dx * dx + dy * dy + dz * dz) ** 0.5
            k = int(ln // flanges)
            for i in range(1, k + 1):
                t = i * flanges / ln
                if t > 0.98:
                    break
                c = (p0[0] + dx * t, p0[1] + dy * t, p0[2] + dz * t)
                e = (c[0] + dx / ln * 0.25, c[1] + dy / ln * 0.25, c[2] + dz / ln * 0.25)
                m.tube(c, e, d / 2 + 0.06, mat=mat, segs=8)
    b.commit("pipe", m)
    b.socket("start", at=pts[0])
    b.socket("end", at=pts[-1])


# ----------------------------------------------------------------------------------------------
# scenario registration (mvk/scenarios is not auto-discovered): keep this at the END of the file
# ----------------------------------------------------------------------------------------------
try:
    import mvk.scenarios.mine_opencut  # noqa: registers the scenario
except Exception:
    import traceback; traceback.print_exc()
