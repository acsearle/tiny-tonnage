"""Vehicle bodies: road truck / trailer bodies (box, flatbed, tanker, mixer, tipper), mining and articulated
dump bodies, rail wagon bodies (hopper, tank barrel) and bulk load heaps.

Unless a docstring says otherwise: ORIGIN = centre of the bottom mounting face (x-centre, y=0, z=0), +X = front.
Road bodies sit on truck chassis rails (z=0 at STD FRAME_TOP) and are <= STD ROAD_W wide; rail bodies sit on a
wagon deck / underframe (z=0 at STD RAIL_DECK_Z) and are <= STD RAIL_W wide.
"""
from math import sin, cos, tan, pi, radians, sqrt, ceil, hypot
from mathutils import Vector
from mvk.core import part, STD, local_matrix, material, sockets
from mvk.parts.containers import container_iso, container_tank

RW = STD["ROAD_W"]
FW = STD["FRAME_W"]


# ----------------------------------------------------------------------------------------------
# private helpers
# ----------------------------------------------------------------------------------------------
def _plate(m, pts, t, mat="body"):
    """Flat plate: planar polygon `pts` (3D points) given thickness t (centred on the polygon plane)."""
    P = [Vector(p) for p in pts]
    n = Vector((0, 0, 0))
    for i in range(len(P)):                       # Newell normal
        a, c = P[i], P[(i + 1) % len(P)]
        n += Vector(((a.y - c.y) * (a.z + c.z), (a.z - c.z) * (a.x + c.x), (a.x - c.x) * (a.y + c.y)))
    n.normalize()
    k = len(P)
    verts = [p + n * (t / 2) for p in P] + [p - n * (t / 2) for p in P]
    faces = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))]
    faces += [(i, k + i, k + (i + 1) % k, (i + 1) % k) for i in range(k)]
    m.raw(verts, faces, mat=mat)


def _subframe(m, x0, x1, h=0.15, w=FW, rail=0.08, mat="body"):
    """Two longitudinal subframe runners sitting on the chassis rails (z 0..h)."""
    for sy in (-1, 1):
        m.box((x1 - x0, rail, h), at=((x0 + x1) / 2, sy * (w / 2 - rail / 2), 0), origin='b', mat=mat)


def _ladder(m, p0, p1, w=0.4, side=(0, 1, 0), step=0.33, t=0.035, mat="accent"):
    """Ladder from p0 to p1 (centre line), stiles `w` apart along `side`."""
    p0, p1, s = Vector(p0), Vector(p1), Vector(side).normalized() * (w / 2)
    m.beam(p0 - s, p1 - s, t, t, mat=mat, up=(1, 0, 0))
    m.beam(p0 + s, p1 + s, t, t, mat=mat, up=(1, 0, 0))
    n = max(2, int((p1 - p0).length / step))
    for i in range(1, n + 1):
        c = p0.lerp(p1, (i - 0.5) / n)
        m.beam(c - s, c + s, t * 0.8, t * 0.8, mat=mat, up=(p1 - p0))


def _tray_rings(st, wb, wt, t, vee):
    rings = []
    for xf, zf, xt, zt in st:
        o = [(xt, -wt / 2, zt), (xf, -wb / 2, zf - t), (xf, 0, zf - vee - t), (xf, wb / 2, zf - t), (xt, wt / 2, zt)]
        i = [(xt, wt / 2 - t, zt), (xf, wb / 2 - t, zf), (xf, 0, zf - vee), (xf, -wb / 2 + t, zf), (xt, -wt / 2 + t, zt)]
        rings.append(o + i)
    return rings


def _tray(m, st, wb, wt, t=0.08, vee=0.0, mat="body", ribs=0, rib=(0.2, 0.12), rail=0.0):
    """Open-topped, open-ended trough (dump body shell) lofted through stations
    st = [(x_floor, z_floor_top, x_top, z_top), ...] rear -> front.  wb / wt = outside width at floor / top,
    t = plate thickness, vee = how much the floor centreline drops (V floor).  The LAST station also gets a
    closing front wall plate (sloped if x_top != x_floor).  ribs = number of external side stiffeners,
    rib = (width, depth); rail = section of a top-edge rail box (0 = none)."""
    rings = _tray_rings(st, wb, wt, t, vee)
    m.loft(rings, mat=mat)
    xf, zf, xt, zt = st[-1]
    xc = xf - vee * (xt - xf) / max(1e-6, (zt - zf + t))
    _plate(m, [(xf, -wb / 2, zf - t), (xc, 0, zf - vee - t), (xf, wb / 2, zf - t), (xt, wt / 2, zt), (xt, -wt / 2, zt)],
           t, mat=mat)
    R = [[Vector(p) for p in r] for r in rings]

    def at(u, idx):                       # u in 0..len-1 along the stations
        k = min(int(u), len(R) - 2)
        return R[k][idx].lerp(R[k + 1][idx], u - k)
    nseg = len(R) - 1
    for sy, top, bot in ((-1, 0, 1), (1, 4, 3)):
        out = Vector((0, sy, 0))
        for i in range(ribs):
            u = nseg * (i + 0.5) / ribs
            p0, p1 = at(u, bot), at(u, top)
            p1 = p0.lerp(p1, 1 - 0.6 * rail / max(0.1, (p1 - p0).length))
            p0, p1 = p0 + out * rib[1] / 2, p1 + out * rib[1] / 2
            m.beam(p0, p1, rib[0], rib[1], mat=mat, up=out)
        if rail:
            for k in range(nseg):
                p0 = R[k][top] + Vector((0, sy * rail * 0.3, -rail / 2))
                p1 = R[k + 1][top] + Vector((0, sy * rail * 0.3, -rail / 2))
                d = (p1 - p0).normalized() * (rail * 0.5)          # overlap at interior kinks (no notches)
                m.beam(p0 - d if k > 0 else p0, p1 + d if k < nseg - 1 else p1, rail, rail, mat=mat)
    return R


def _hollow_frustum(m, top, bot, t=0.05, mat="body"):
    """Open-topped hollow inverted pyramid (hopper bay).  top / bot = (x0, x1, y0, y1, z)."""
    def ring(x0, x1, y0, y1, z):
        return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    x0, x1, y0, y1, zt = top
    a0, a1, b0, b1, zb = bot
    R = [ring(x0, x1, y0, y1, zt), ring(a0, a1, b0, b1, zb),
         ring(a0 + t, a1 - t, b0 + t, b1 - t, zb + t), ring(x0 + t, x1 - t, y0 + t, y1 - t, zt)]
    verts = [p for r in R for p in r]
    faces = []
    for k in range(4):
        a, c = k * 4, ((k + 1) % 4) * 4
        for i in range(4):
            j = (i + 1) % 4
            faces.append((a + i, a + j, c + j, c + i))
    faces.append((8, 9, 10, 11))
    faces.append((4, 7, 6, 5))
    m.raw(verts, faces, mat=mat)


def _rot_y(x, z, deg):
    """Rotate (x,z) about +Y by Blender's convention (positive deg tips +X down)."""
    a = radians(deg)
    return x * cos(a) + z * sin(a), -x * sin(a) + z * cos(a)


def _tele_ram(m, p0, p1, r=0.1, closed=None, max_stages=5, mat="metal"):
    """Telescopic hoist cylinder from p0 (base trunnion) to p1 (top eye).  closed = pin-to-pin length when the
    body is down: the base barrel keeps ~that length and the remaining stroke is shared by up to
    max_stages-1 progressively thinner sleeves, so the ram reads as a multi-stage cylinder in any pose."""
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    closed = L if closed is None else min(closed, L)
    base = min(L * 0.94, closed * 0.92)
    rest = L - base
    n = min(max_stages - 1, max(1, int(ceil(rest / base - 1e-6))))
    d = (p1 - p0) / L
    m.tube(p0, p0 + d * base, r, mat=mat, segs=8)
    for k in range(n):
        m.tube(p0 + d * (base + rest * k / n - 0.02), p0 + d * (base + rest * (k + 1) / n), r * (0.85 - 0.15 * k),
               mat=mat, segs=8)


def _hoist(b, name, base, eye, on, lengths, r=0.12, ys=(0.0,), stages=4):
    """Rigged multi-stage hoist from `base` (fixed) to `eye` (item space), a pin on the joint `on`: a rigid barrel plus
    sleeves that are stretched to reach.  lengths = pin distances over the working range."""
    lo, hi = min(lengths), max(lengths)
    f0 = 0.92 * lo / hi                                     # what the barrel covers when fully out
    mb, ms = b.buf(), b.buf()
    for y in ys:
        mb.tube((0, y, 0), (0.92 * lo, y, 0), r, segs=8)
        for k in range(1, stages):
            f = f0 + (1 - f0) * k / (stages - 1)
            ms.tube((0, y, 0), (f if k == stages - 1 else min(f, 0.9), y, 0), r * (1.0 - 0.15 * k), segs=8)
    b.rig(b.empty(name + "_eye", at=local_matrix(on).inverted() @ Vector(eye), parent=on), name=name + "_eye")
    b.aimed(name + "_barrel", mb, base, eye, name + "_eye")
    b.aimed(name + "_sleeves", ms, base, eye, name + "_eye", stretch=True)


# ----------------------------------------------------------------------------------------------
# livery: markings in the cab colour.  They are items of their own because the game paints P.Body.* in the scheme's
# second colour and everything else in the first.
# ----------------------------------------------------------------------------------------------
@part("Livery.Side", show=[{}])
def livery_side(b, length=7.0, height=2.1, band=0.55):
    """Swoosh for the flat side of a box body: a band along the lower part that sweeps up to the roof at the front, with
    a pinstripe in 'trim' behind it.  ORIGIN: lower rear corner; it covers x 0..length, z 0..height, faces +Y, 12 mm proud."""
    m, t = b.buf(), 0.024
    z0, z1 = 0.28 * height, 0.28 * height + band
    xk, w = length - 1.0 * height, 0.62 * height
    m.extrude([(0, z0), (xk + 0.12 * height, z0), (length, height), (length - w, height), (xk - 0.30 * height, z1), (0, z1)],
              t, plane='XZ')
    k = 0.72 * height / (0.88 * height)                             # slope of the sweep
    g = 0.14
    top = (height - z1) / k
    m.extrude([(0, z1 + g), (xk - 0.30 * height - 0.10, z1 + g), (length - w - 0.26, height), (length - w - 0.44, height),
               (xk - 0.30 * height - 0.22, z1 + g + 0.12), (0, z1 + g + 0.12)], t, plane='XZ', mat="trim")
    b.commit("side", m)


@part("Livery.Tank", show=[{}])
def livery_tank(b, length=6.0, a=1.1, bz=1.1):
    """Band along both flanks of a 16-sided elliptical barrel (half axes a, bz), with a pinstripe in 'trim' above it.
    ORIGIN: centre of the barrel."""
    m = b.buf()
    c, s = cos(radians(22.5)), sin(radians(22.5))
    k = 1.024                                                        # just outside the compartment seams

    def at(f):                                                       # point on the facet above / below the widest line
        return k * a * (1 - abs(f) * (1 - c)), k * bz * s * f
    for sy in (-1, 1):
        for f0, f1, mat in ((-0.62, 0.0, "body"), (0.0, 0.42, "body"), (0.60, 0.80, "trim")):
            (y0, z0), (y1, z1) = at(f0), at(f1)
            _plate(m, [(-length / 2, sy * y0, z0), (length / 2, sy * y0, z0), (length / 2, sy * y1, z1), (-length / 2, sy * y1, z1)],
                   0.012, mat=mat)
    b.commit("bands", m)


@part("Livery.Tray", show=[{}])
def livery_tray(b, length=4.6, width=2.5, height=1.2, rib=0.96):
    """Marks on a tipping tray: a cap along both top rails and a broad band between the ribs (pitch `rib`).
    ORIGIN: middle of the tray at the height of its rail tops; z -height is the floor."""
    m = b.buf()
    n = max(1, int(round(length / rib)))
    for sy in (-1, 1):
        m.box((length + 0.04, 0.14, 0.05), at=(0, sy * (width / 2 - 0.06), -0.015), origin='b')
        for i in range(n + 1):                                       # flush with the shell, stopped by the ribs
            x0 = max(-length / 2, -length / 2 + (i - 0.5) * length / n + 0.05)
            x1 = min(length / 2, -length / 2 + (i + 0.5) * length / n - 0.05)
            m.box((x1 - x0, 0.03, 0.34 * height), at=((x0 + x1) / 2, sy * (width / 2 - 0.08), -0.62 * height), origin='b')
    b.commit("marks", m)


BOX_TINTS = ("body", "glass", "accent", "cargo", "metal", "dark")    # red, blue, yellow, orange, white, green in the game


@part("Container.Painted", show=[dict(tint=1), dict(length=40, tint=2)])
def container_painted(b, length=20, high_cube=False, style="dry", tint=0):
    """P.Container.ISO / P.Container.Tank (style 'tank') in one of the six container colours, tint 0..5 = red, blue, yellow,
    orange, white, green; a tank container has the colour on its frame.  ORIGIN and sockets as there."""
    src = container_tank(length=length) if style == "tank" else container_iso(length=length, high_cube=high_cube, style=style)
    swap = {"body": BOX_TINTS[int(tint) % 6], "dark": "roof", "metal": "white", "accent": "roof"}
    for ob in [o for o in src.objects if o.type == 'MESH']:
        c = ob.copy()
        c.name, c.data = f"{b.name}:{ob.name.split(':')[-1]}", ob.data.copy()
        for k, mt in enumerate(c.data.materials):
            key = mt.name[4:].lower()
            c.data.materials[k] = material(swap.get(key, key))
        if style == "tank":                                              # the vessel (its only round part) is white
            c.data.materials.append(material("white"))
            for p in c.data.polygons:
                if p.use_smooth and p.material_index == 0:
                    p.material_index = len(c.data.materials) - 1
        b.coll.objects.link(c)
    for k, M in sockets(src).items():
        b.socket(k, at=M.translation, rot=[a * 180 / pi for a in M.to_euler()])


def _lamps(m, x, y, z, w=0.34, h=0.11):
    """Tail-lamp clusters: red with an amber outer end."""
    for sy in (-1, 1):
        m.box((0.05, w * 0.68, h), at=(x, sy * (y - w * 0.16), z), origin='b', mat="red")
        m.box((0.05, w * 0.30, h), at=(x, sy * (y + w * 0.35), z), origin='b', mat="accent")


# ----------------------------------------------------------------------------------------------
# road bodies
# ----------------------------------------------------------------------------------------------
@part("Body.Box", show=[{}, dict(length=13.6, height=2.8, reefer=True), dict(length=5.2, height=2.3)])
def body_box(b, length=7.2, height=2.6, width=RW, reefer=False):
    """Dry-van box body for rigid box trucks (length 5-8 m) and box semi-trailers (13.6 m).
    Sheet-and-post sides with top / bottom rails, front corner cappings, rear door frame with two recessed
    doors, four locking bars with handle bands, rear sill / bumper beam with light clusters, subframe runners +
    cross bearers underneath.  reefer=True (cosmetic variety) adds a nose-mounted refrigeration unit on the +X
    face: 1.9 wide x 1.75 high x 0.45 deep, it OVERHANGS the envelope to x = length/2 + 0.45 at z >= height-1.9
    (over the tractor / cab gap; on a rigid truck leave it clear of the cab or keep reefer=False).
    ORIGIN: centre of the bottom of the subframe (rests on chassis rails / trailer frame).
    EXTENT: x +-length/2, y +-width/2, z 0..height (height = overall, including the 0.22 m subframe; cargo
    floor at z=0.30).
    SOCKETS: top, front (front bottom centre), rear (rear bottom centre, z=0), rear_sill (rear door sill at
    floor level, z=0.30), floor; for semi-trailer use: kingpin (1.2 m behind the front, z=0), landing (landing
    gear, 3.6 m behind the front, z=0), bogie (suggested tandem / tridem centre, 2.7 m ahead of the rear, z=0)."""
    L, W, H = length, width, height
    m = b.buf()
    _subframe(m, -L / 2 + 0.1, L / 2 - 0.1, h=0.12)
    n = max(3, int(round(L / 0.8)))
    for i in range(n + 1):
        x = -L / 2 + 0.1 + (L - 0.2) * i / n
        m.box((0.06, W - 0.08, 0.10), at=(x, 0, 0.12), origin='b')
    zf = 0.22
    m.box((L, W, 0.13), at=(0, 0, zf), origin='b')                         # bottom rail / floor
    m.box((L - 0.03, W - 0.03, H - zf - 0.2), at=(0, 0, zf + 0.12), origin='b')    # skin
    m.box((L, W, 0.11), at=(0, 0, H - 0.13), origin='b')                   # top rail
    m.box((L - 0.2, W - 0.2, 0.03), at=(0, 0, H - 0.03), origin='b')       # roof skin, slightly crowned
    np_ = max(2, int(round(L / 1.2)))
    for i in range(1, np_):                                                # side posts
        x = -L / 2 + L * i / np_
        m.box((0.05, W, H - zf - 0.2), at=(x, 0, zf + 0.12), origin='b')
    for sy in (-1, 1):                                                     # front cappings, rear frame
        m.box((0.12, 0.12, H - zf - 0.02), at=(L / 2 - 0.06, sy * (W / 2 - 0.06), zf), origin='b')
        m.box((0.1, 0.12, H - zf - 0.02), at=(-L / 2 + 0.05, sy * (W / 2 - 0.06), zf), origin='b')
        dw = W / 2 - 0.12
        m.box((0.03, dw - 0.015, H - zf - 0.27), at=(-L / 2 + 0.06, sy * dw / 2, zf + 0.13), origin='b')
        for fy in (0.28, 0.74):
            m.box((0.05, 0.05, H - zf - 0.14), at=(-L / 2 + 0.026, sy * dw * fy, zf + 0.07), origin='b', mat="metal")
        m.box((0.035, dw * 0.6, 0.07), at=(-L / 2 + 0.02, sy * dw * 0.51, 1.1), mat="metal")      # handle band
    _lamps(m, -L / 2 + 0.005, W / 2 - 0.3, 0.06)
    m.box((0.1, W, 0.2), at=(-L / 2 + 0.06, 0, 0.02), origin='b')          # rear sill / bumper beam
    m.box((0.06, W - 0.24, 0.1), at=(-L / 2 + 0.03, 0, H - 0.13), origin='b')     # door header
    if reefer:
        ux, uh, uw = L / 2, min(1.75, H - zf - 0.3), 1.9
        m.box((0.45, uw, uh), at=(ux + 0.225, 0, H - 0.15 - uh), origin='b', taper=(1.0, 0.94))
        m.box((0.03, uw - 0.3, uh * 0.4), at=(ux + 0.455, 0, H - 0.3 - uh * 0.4), origin='b', mat="dark")   # grille
        m.box((0.03, 0.7, uh * 0.3), at=(ux + 0.455, -0.4, H - 0.05 - uh), origin='b', mat="metal")         # door
        m.cyl(0.3, 0.04, axis='Z', at=(ux + 0.225, 0.4, H - 0.13), segs=10, mat="dark")                      # fan
    b.commit("box", m)
    lv = livery_side(length=round(L - 0.3, 2), height=round(H - zf - 0.28, 2), band=round(0.21 * H, 2))
    for sy in (-1, 1):
        b.add(lv, at=(-L / 2 + 0.12, sy * W / 2, zf + 0.14), scale=(1, sy, 1), name="livery" + ("_l" if sy > 0 else "_r"))
    b.socket("top", at=(0, 0, H))
    b.socket("front", at=(L / 2, 0, 0))
    b.socket("rear", at=(-L / 2, 0, 0))
    b.socket("rear_sill", at=(-L / 2, 0, zf + 0.08))
    b.socket("floor", at=(0, 0, zf + 0.08))
    b.socket("kingpin", at=(L / 2 - 1.2, 0, 0))
    b.socket("landing", at=(L / 2 - 3.6, 0, 0))
    b.socket("bogie", at=(-L / 2 + 2.7, 0, 0))


@part("Body.Flatbed", show=[{}, dict(length=6.0, stakes=True), dict(length=12.4, headboard=False, containers=True)])
def body_flatbed(b, length=7.2, headboard=True, stakes=False, width=RW, containers=False):
    """Flat deck body: timber deck on cross bearers and subframe runners, steel side raves with stake pockets
    (rope hooks) every 0.6 m, deep rear bolster with light clusters, optional framed headboard (1.5 m, front)
    and optional stake sides (posts + two boards, 0.8 m) with a tail board.
    containers=True adds ISO twist-lock nubs (0.05 high, at STD CONT_W spacing) at the corner-casting positions
    of every container that fits: one 40 ft and/or two 20 ft if the usable deck is >= 12.2 m, else one 20 ft if
    >= 6.06 m (usable deck = length, less 0.1 with a headboard; containers are centred on the usable deck).
    ORIGIN: centre of the bottom of the subframe.  EXTENT: x +-length/2, y +-width/2, deck top at z=0.28
    (headboard to z=1.78).
    SOCKETS: deck (deck centre), deck_front, deck_rear, front, rear; container seats at deck height (place a
    container ORIGIN there), present whenever the container fits, with or without containers=True:
    cont40, cont20_f, cont20_r (two 20 ft boxes end to end), cont20 (single 20 ft, centred)."""
    L, W = length, width
    dz = 0.28
    m = b.buf()
    _subframe(m, -L / 2 + 0.1, L / 2 - 0.1, h=0.12)
    n = max(3, int(round(L / 0.7)))
    for i in range(n + 1):
        x = -L / 2 + 0.06 + (L - 0.12) * i / n
        m.box((0.07, W - 0.1, 0.10), at=(x, 0, 0.12), origin='b')
    m.box((L - 0.1, W - 0.2, 0.06), at=(0, 0, dz - 0.062), origin='b', mat="timber")
    for sy in (-1, 1):
        m.box((L, 0.09, 0.14), at=(0, sy * (W / 2 - 0.085), dz - 0.14), origin='b')              # side rave
        npk = max(2, int(round((L - 0.6) / 0.6)))
        for i in range(npk + 1):                                                                 # stake pockets
            x = -L / 2 + 0.3 + (L - 0.6) * i / npk
            m.box((0.12, 0.04, 0.10), at=(x, sy * (W / 2 - 0.02), dz - 0.13), origin='b', mat="metal")
    _lamps(m, -L / 2 + 0.0, W / 2 - 0.3, dz - 0.20, w=0.36, h=0.12)
    m.box((0.08, W - 0.08, 0.14), at=(L / 2 - 0.04, 0, dz - 0.14), origin='b')
    m.box((0.08, W - 0.08, 0.25), at=(-L / 2 + 0.045, 0, dz - 0.25), origin='b')                 # rear bolster
    if headboard:
        hh, x = 1.5, L / 2 - 0.05
        for sy in (-1, 1):
            m.box((0.1, 0.1, hh), at=(x, sy * (W / 2 - 0.05), dz), origin='b')
            m.box((0.07, 0.07, hh), at=(x, sy * W / 6, dz), origin='b')
        m.box((0.1, W, 0.1), at=(x, 0, dz + hh - 0.1), origin='b')
        m.box((0.04, W - 0.1, hh * 0.6), at=(x + 0.02, 0, dz), origin='b')
        m.box((0.05, W - 0.1, 0.06), at=(x, 0, dz + hh * 0.8), origin='b')
    if stakes:
        sh = 0.8
        x1 = L / 2 - (0.12 if headboard else 0.03)
        ns = max(2, int(round(L / 1.25)))
        for sy in (-1, 1):
            y = sy * (W / 2 - 0.035)
            for i in range(ns + 1):
                x = -L / 2 + 0.04 + (x1 + L / 2 - 0.08) * i / ns
                m.box((0.07, 0.06, sh), at=(x, y, dz), origin='b', mat="metal")
            for z in (0.12, 0.5):
                m.box((x1 + L / 2 - 0.04, 0.03, 0.24), at=((x1 - L / 2) / 2, y - sy * 0.03, dz + z), origin='b')
        for z in (0.12, 0.5):
            m.box((0.03, W - 0.14, 0.24), at=(-L / 2 + 0.06, 0, dz + z), origin='b')
    # container seats
    use = L - (0.1 if headboard else 0.0)
    xc = -0.05 if headboard else 0.0
    L20, L40 = STD["CONT_L20"], STD["CONT_L40"]
    seats = {}
    if use >= L40 - 0.01:
        seats["cont40"] = (xc, L40)
        seats["cont20_f"] = (xc + (L40 - L20) / 2, L20)
        seats["cont20_r"] = (xc - (L40 - L20) / 2, L20)
    if use >= L20 - 0.01:
        seats["cont20"] = (xc, L20)
    if containers:
        done = set()
        ay = STD["CONT_W"] / 2 - 0.0895
        for nm, (x0, cl) in seats.items():
            if nm == "cont20" and "cont40" in seats:
                continue
            for sx in (-1, 1):
                x = round(x0 + sx * (cl / 2 - 0.1015), 3)
                if x in done:
                    continue
                done.add(x)
                for sy in (-1, 1):
                    m.box((0.18, 0.16, 0.05), at=(x, sy * ay, dz), origin='b', mat="metal")
    b.commit("deck", m)
    b.socket("deck", at=(0, 0, dz))
    b.socket("deck_front", at=(L / 2 - (0.1 if headboard else 0), 0, dz))
    b.socket("deck_rear", at=(-L / 2, 0, dz))
    b.socket("front", at=(L / 2, 0, 0))
    b.socket("rear", at=(-L / 2, 0, 0))
    for nm, (x0, cl) in seats.items():
        b.socket(nm, at=(x0, 0, dz))


@part("Body.Tank", show=[{}, dict(length=11.0, d=2.5, section="ellipse", compartments=5),
                         dict(length=5.2, d=2.0, compartments=1)])
def body_tank(b, length=7.0, d=2.2, section="round", compartments=3, placards=True):
    """Road tanker barrel (fuel / water / milk): shell with dished ends and compartment seam bands, one manhole
    per compartment inside a spill coaming / catwalk on top with a fold-down handrail on the left, rear access
    ladder, saddles on subframe runners, discharge manifold along the right side, rear pipework / pump cabinet.
    section 'round' (diameter d) | 'ellipse' (d wide x 0.72 d high, low centre of gravity fuel tanker).
    Use length 5-8 for rigid trucks, ~11 for a semi-trailer.
    A hose-tube carrier runs along the left side below the barrel.  placards = hazard diamonds on flanks and tail.
    ORIGIN: centre of the bottom of the subframe.  EXTENT: x +-length/2, y +-(d/2 + 0.02), z 0..shell top + 0.47
    (handrail; shell top = 0.24 + d, or 0.24 + 0.72 d for 'ellipse'; manhole lids reach shell top + 0.12).
    SOCKETS: top (shell top centre), front, rear, outlet (rear cabinet, right side)."""
    if section not in ("round", "ellipse"):
        raise ValueError("section must be 'round' or 'ellipse'")
    L = length
    a = d / 2
    bz = a if section == "round" else a * 0.72
    sub = 0.15
    zc = sub + 0.09 + bz
    cab = 0.45                                   # rear cabinet length
    x0, x1 = -L / 2 + cab * 0.55, L / 2           # shell extent
    segs = 16
    m = b.buf()

    def ring(x, s):
        return [(x, a * s * cos(2 * pi * i / segs), zc + bz * s * sin(2 * pi * i / segs)) for i in range(segs)]
    nc = max(1, int(compartments))
    secs = [ring(x0, 0.62), ring(x0 + 0.1, 0.88), ring(x0 + 0.26, 1.0)]
    for i in range(1, nc):
        xb = x0 + (x1 - x0) * i / nc
        secs += [ring(xb - 0.05, 1.0), ring(xb - 0.05, 1.018), ring(xb + 0.05, 1.018), ring(xb + 0.05, 1.0)]
    secs += [ring(x1 - 0.26, 1.0), ring(x1 - 0.1, 0.88), ring(x1, 0.62)]
    m.loft(secs, smooth=True)
    # subframe + saddles
    _subframe(m, -L / 2 + 0.05, L / 2 - 0.15, h=sub)
    ns = max(2, int(round((x1 - x0) / 1.6)))
    for i in range(ns):
        x = x0 + 0.5 + (x1 - x0 - 1.0) * i / (ns - 1)
        m.box((0.1, a * 1.5, zc - 0.62 * bz - 0.08), at=(x, 0, 0.08), origin='b', taper=(1, 1.0))
    # top: coaming, manholes, handrail
    zt = zc + bz
    cx0, cx1 = x0 + 0.5, x1 - 0.5
    cw = min(1.0, a * 0.9)
    for sy in (-1, 1):
        m.box((cx1 - cx0, 0.05, 0.16), at=((cx0 + cx1) / 2, sy * cw / 2, zt - 0.09), origin='b', mat="metal")
    for sx in (cx0, cx1):
        m.box((0.05, cw, 0.14), at=(sx, 0, zt - 0.07), origin='b', mat="metal")
    for i in range(nc):
        x = x0 + (x1 - x0) * (i + 0.5) / nc
        m.cyl(0.27, 0.13, axis='Z', at=(x, 0, zt + 0.05), segs=10, mat="metal")
        m.cyl(0.07, 0.06, axis='Z', at=(x + 0.45, 0, zt + 0.02), segs=6, mat="metal")
    m.handrail([(cx0, cw / 2 + 0.03, zt - 0.05), (cx1, cw / 2 + 0.03, zt - 0.05)], h=0.5, t=0.035, post_every=1.5)
    # rear: ladder (left), cabinet, manifold
    yl = min(a * 0.55, 0.6)
    zl = zc + bz * sqrt(max(0.0, 1 - (yl / a) ** 2)) * 0.6
    _ladder(m, (x0 - 0.06, yl, 0.25), (x0 - 0.02, yl, zl), w=0.36)
    _ladder(m, (x0 - 0.02, yl, zl), (x0 + 0.45, yl * 0.8, zt + 0.02), w=0.36)
    m.box((cab - 0.02, min(2 * a, 1.9), 0.5), at=(-L / 2 + cab / 2 + 0.01, 0, 0.0), origin='b')
    m.box((0.03, min(2 * a, 1.9) - 0.3, 0.34), at=(-L / 2 + 0.015, 0, 0.08), origin='b', mat="dark")
    yh, lh = min(0.95, a - 0.14), min(3.2, L * 0.42)                    # hose tube carrier (left)
    m.tube((x0 + 0.9, yh, 0.27), (x0 + 0.9 + lh, yh, 0.27), 0.11, segs=8, mat="body")
    for xh in (x0 + 1.2, x0 + 0.6 + lh):
        m.box((0.06, yh - 0.3, 0.08), at=(xh, (yh + 0.3) / 2, 0.1), origin='b')
    ym = -min(a * 0.6, 0.72)
    zm = 0.2
    m.tube((x0 + 0.6, ym, zm), (x1 - 0.6, ym, zm), 0.06, segs=6)
    for i in range(nc):
        x = x0 + (x1 - x0) * (i + 0.5) / nc
        m.tube((x, ym * 0.6, zc - bz * 0.8), (x, ym, zm), 0.05, segs=6)
        m.cyl(0.075, 0.16, axis='Y', at=(x - 0.25, ym - 0.1, zm), segs=6, mat="metal")
    if placards:
        m.box((0.02, 0.3, 0.3), at=(-L / 2, 0, 0.25), rot=(45, 0, 0), mat="hivis")
        for sy in (-1, 1):
            m.box((0.26, 0.02, 0.26), at=(x0 + 0.2, sy * 0.92, 0.42), rot=(0, 45, 0), mat="hivis")
    b.commit("tank", m)
    b.add(livery_tank(length=round(x1 - x0 - 0.6, 2), a=round(a, 3), bz=round(bz, 3)), at=((x0 + x1) / 2, 0, zc), name="livery")
    b.socket("top", at=(0, 0, zt))
    b.socket("front", at=(L / 2, 0, 0))
    b.socket("rear", at=(-L / 2, 0, 0))
    b.socket("outlet", at=(-L / 2 + cab / 2, -min(a, 0.95), 0.25))


_MIX_PROFILE = [(0.0, 0.0), (0.58, 0.0), (0.8, -0.15), (1.12, -1.2), (1.12, -1.95), (0.62, -4.1), (0.52, -4.3)]


def _mix_r(t):
    p = _MIX_PROFILE[1:]
    for (r0, t0), (r1, t1) in zip(p[:-1], p[1:]):
        if t1 <= t <= t0:
            return r0 + (r1 - r0) * (t0 - t) / (t0 - t1) if t0 != t1 else r0
    return p[-1][0]


@part("Drum.Mixer")
def drum_mixer(b):
    """Pear-shaped mixer drum with helical blade seam and roller track ring.
    ORIGIN: centre of the front (closed) end on the drum axis; the drum extends along -X to x = -4.3."""
    d = b.buf()
    d.lathe(_MIX_PROFILE, axis='X', segs=18)
    rt = -3.3
    rr = _mix_r(rt)
    d.lathe([(rr - 0.02, rt - 0.09), (rr + 0.08, rt - 0.09), (rr + 0.08, rt + 0.09), (rr - 0.02, rt + 0.09)],
            axis='X', segs=18, mat="metal")
    d.cyl(0.44, 0.05, axis='X', at=(-4.31, 0, 0), mat="dark", segs=14)          # mouth
    n, turns = 20, 2.0                                                     # helical blade seam
    pts = []
    for i in range(n + 1):
        t = -0.25 - 3.7 * i / n
        ang = 2 * pi * turns * i / n
        r = _mix_r(t) + 0.02
        pts.append(Vector((t, r * cos(ang), r * sin(ang))))
    for p0, p1 in zip(pts[:-1], pts[1:]):
        d.beam(p0, p1, 0.14, 0.08, mat="trim", up=(0, (p0.y + p1.y), (p0.z + p1.z)))
    b.commit("drum", d)


@part("Body.Mixer")
def body_mixer(b, tilt=13.0):
    """Concrete transit-mixer body (8-9 m3) for a 6x4 / 8x4 chassis: inclined pear-shaped drum with helical
    blade seam and roller track ring, front pedestal + gearbox with transverse water tank, rear A-frame with
    support rollers, charge hopper, discharge collector + chute, access ladder and platform (left rear).
    tilt = drum axis inclination in degrees (rising to the rear).
    ORIGIN: bottom centre of the subframe; front of body at +X (behind the cab), discharge at -X.
    EXTENT: subframe x -2.75..+2.75; the discharge chute (drawn in its transit pose with the extension folded
    back on top) overhangs the rear to x=-3.47, so OVERALL LENGTH is 6.22 (x -3.47..+2.75); y +-1.2, z 0..2.9.
    Drum 2.24 m max dia, 4.3 m long, belly 0.1 m above the subframe.
    RIG: drum (roll about its inclined axis, no limits).
    SOCKETS: front, rear, chute (tip of discharge chute), hopper (charge hopper mouth), drum_front, drum_mouth."""
    m = b.buf()
    xf, zf = 2.0, 1.08

    def W(t, y=0.0, w=0.0):                       # drum-local (along axis, y, radial up) -> body space
        x, z = _rot_y(t, w, tilt)
        return (xf + x, y, zf + z)
    _subframe(m, -2.75, 2.75, h=0.16)
    for x in (-2.6, -1.2, 0.3, 1.6, 2.6):
        m.box((0.08, FW, 0.1), at=(x, 0, 0.03), origin='b')
    b.add(drum_mixer(), name="drum", parent=b.joint("drum", "roll", at=(xf, 0, zf), rot=(0, tilt, 0), rate=36))
    rt = -3.3
    rr = _mix_r(rt)
    # front pedestal, gearbox, water tank
    m.box((0.62, 1.1, zf - 0.16 + 0.12), at=(xf + 0.36, 0, 0.16), origin='b', taper=(0.75, 0.7))
    m.cyl(0.36, 0.5, axis='X', at=W(0.2), rot=(0, tilt, 0), mat="metal", segs=12)
    m.cyl(0.29, 1.7, axis='Y', at=(xf + 0.44, 0, zf + 0.52), segs=12)
    for sy in (-1, 1):
        m.box((0.08, 0.06, 0.4), at=(xf + 0.44, sy * 0.55, zf + 0.0), origin='b')
    # rear frame: roller supports + A-frame carrying hopper and chute
    yr = 0.62
    wr = -sqrt((rr + 0.08 + 0.13) ** 2 - yr ** 2)
    rx, _, rz = W(rt, 0, wr)
    mx, _, mz = W(-4.3)
    for sy in (-1, 1):
        m.cyl(0.13, 0.22, axis='X', at=W(rt, sy * yr, wr), rot=(0, tilt, 0), mat="metal", segs=10)
        m.beam((rx + 0.5, sy * 0.4, 0.16), (rx, sy * yr, rz - 0.12), 0.12, 0.12)
        m.beam((rx - 0.6, sy * 0.4, 0.16), (rx, sy * yr, rz - 0.12), 0.12, 0.12)
        # tall leg up to the hopper
        m.beam((rx - 0.6, sy * 0.4, 0.16), (mx - 0.05, sy * 0.95, mz - 0.5), 0.1, 0.12)
        m.beam((mx - 0.05, sy * 0.95, mz - 0.5), (mx - 0.05, sy * 0.8, mz + 0.45), 0.1, 0.1)
        m.beam((rx + 0.2, sy * 0.5, 0.5), (mx - 0.05, sy * 0.95, mz - 0.5), 0.07, 0.07)
    m.beam((rx, -yr, rz - 0.14), (rx, yr, rz - 0.14), 0.14, 0.14)
    m.beam((mx - 0.05, -0.95, mz - 0.5), (mx - 0.05, 0.95, mz - 0.5), 0.1, 0.1)
    m.beam((mx - 0.05, -0.8, mz + 0.45), (mx - 0.05, 0.8, mz + 0.45), 0.08, 0.08)
    # charge hopper (wide top), collector below the mouth, discharge chute
    hx, hz = mx + 0.08, mz + 0.16
    m.box((0.5, 0.6, 0.6), at=(hx, 0, hz), origin='b', taper=(1.75, 1.75), rot=(0, -12, 0))
    m.box((0.46, 0.56, 0.03), at=(hx - 0.12, 0, hz + 0.58), origin='b', taper=(1.75, 1.75), rot=(0, -12, 0), mat="dark")
    m.box((0.5, 0.6, 0.5), at=(mx - 0.3, 0, mz - 1.05), origin='b', taper=(1.4, 1.5))
    c0, c1 = Vector((mx - 0.3, 0, mz - 0.95)), Vector((-3.33, 0, 0.5))
    m.cyl(0.27, 0.12, axis='Z', at=(c0.x, 0, c0.z - 0.02), segs=10, mat="metal")           # chute swivel ring
    m.beam((c0.x, 0, 0.16), (c0.x, 0, c0.z - 0.08), 0.12, 0.12)                             # swivel post
    m.beam(c0, c1, 0.46, 0.05, mat="metal")
    cd = (c1 - c0).normalized()
    up = Vector((-cd.z, 0, cd.x)) * (1 if cd.x < 0 else -1)
    up = up if up.z > 0 else -up
    e0, e1 = c1 + up * 0.2, c1 + up * 0.2 - cd * 0.85                                       # folded extension
    m.beam(e0, e1, 0.42, 0.05, mat="metal")
    for sy in (-1, 1):
        m.beam(c0 + up * 0.08 + Vector((0, sy * 0.23, 0)), c1 + up * 0.08 + Vector((0, sy * 0.23, 0)), 0.04, 0.2,
               mat="metal")
        m.beam(e0 - up * 0.07 + Vector((0, sy * 0.21, 0)), e1 - up * 0.07 + Vector((0, sy * 0.21, 0)), 0.04, 0.16,
               mat="metal")
    # ladder + platform (left side)
    px = mx + 0.45
    _ladder(m, (px, 1.12, 0.2), (px, 1.12, mz - 0.45), w=0.4, side=(1, 0, 0))
    m.box((0.8, 0.3, 0.04), at=(px - 0.1, 1.05, mz - 0.45), origin='b', mat="accent")
    m.handrail([(px + 0.3, 1.18, mz - 0.41), (px - 0.5, 1.18, mz - 0.41)], h=0.9, t=0.035, post_every=0.8)
    b.commit("mixer", m)
    b.socket("front", at=(2.75, 0, 0))
    b.socket("rear", at=(-2.75, 0, 0))
    b.socket("chute", at=tuple(c1))
    b.socket("hopper", at=(hx - 0.12, 0, hz + 0.62))
    b.socket("drum_front", at=(xf, 0, zf), rot=(0, tilt, 0))
    b.socket("drum_mouth", at=W(-4.3), rot=(0, tilt, 0))


DUMP_TILT = 50.0


@part("Body.Dump", show=[{}, dict(tilt=45), dict(length=4.2, height=1.1, canopy=0.0)])
def body_dump(b, length=5.5, width=2.4, height=1.4, tilt=0.0, canopy=0.9, headboard=0.35, load=0.0, tag=""):
    """Road tipper (dump truck) tray: ribbed steel tray with top rails, front wall raised by `headboard` and
    carrying a cab-protector canopy, top-hinged tailgate (hangs plumb when tipped), subframe runners and a
    front-mounted multi-stage telescopic hoist ram in the 0.4 m well ahead of the front wall.
    tilt (degrees, 0..50) raises the tray about the rear hinge.
    canopy = length of the cab-protector plate forward of the front wall (0 = none); the front wall is at
    x = length/2 - 0.4, so the default 0.9 OVERHANGS the +length/2 envelope by 0.5 m (it is meant to sit over
    the rear of the cab roof).  headboard = how far the front wall rises above the tray sides; the canopy
    underside is at z = height + headboard - 0.05 at the front wall, rising 5 deg forward: 1.70 by default,
    which clears a low-roof cab (P.Cab.Truck.Cabover(low=True), roof +1.65); use headboard ~0.75 to clear a
    full-height cab (+2.05), or canopy=0.
    ORIGIN: centre of the bottom of the subframe.  EXTENT (tilt=0): x -length/2 .. length/2 (+ canopy - 0.4),
    y +-width/2, z 0 .. height + headboard + 0.09 * canopy.
    load (0..1) puts a P.Load.Heap in the tray (only while tilt < 8).
    RIG: tilt (0..50; hoist and tailgate follow), heap.  tag = suffix of all rig names, for road trains.
    SOCKETS: hinge (static, rear hinge pin), load (tray floor centre, tilts with the tray), top (side top
    centre at tilt 0), front, rear, canopy (canopy tip, underside; tilts; only if canopy > 0)."""
    L, W, H = length, width, height
    hx, hz = -L / 2 + 0.5, 0.2
    t = 0.06
    Lt = L - 0.5 - 0.4                      # hinge -> front wall
    zt = H - hz                             # side top in tray space
    fz = 0.07                               # floor top in tray space
    s = b.buf()
    _subframe(s, -L / 2 + 0.25, L / 2, h=0.18, rail=0.09)
    for x in (-L / 2 + 0.4, 0.0, L / 2 - 0.25):
        s.box((0.1, FW, 0.1), at=(x, 0, 0.02), origin='b')
    s.cyl(0.07, FW + 0.2, axis='Y', at=(hx, 0, hz), mat="metal", segs=8)
    b.commit("subframe", s)
    tilt = min(max(tilt, 0.0), DUMP_TILT)
    piv = b.joint("tilt" + tag, "pitch", at=(hx, 0, hz), rot=(0, -tilt, 0), min=0, max=DUMP_TILT, rate=5)
    m = b.buf()
    nr = max(3, int(round(L / 0.95)))
    # ribs / rails add 0.08 outside the shell, so the shell is W - 0.16 wide
    _tray(m, [(-0.4, fz, -0.4, zt), (Lt, fz, Lt, zt)], W - 0.16, W - 0.16, t=t, ribs=nr, rib=(0.1, 0.08), rail=0.1)
    # front wall extension (headboard) + cab protector canopy, floor bearers
    hb = max(0.05, headboard)
    zh = zt + hb
    m.box((0.07, W - 0.16, hb + 0.02), at=(Lt, 0, zt - 0.02), origin='b')
    m.box((0.1, W - 0.1, 0.1), at=(Lt + 0.02, 0, zh - 0.1), origin='b')
    if canopy > 0:
        rise = canopy * tan(radians(5))
        xa, xc = Lt - 0.035, Lt + canopy
        _plate(m, [(xa, -W / 2, zh), (xc, -W / 2, zh + rise), (xc, W / 2, zh + rise), (xa, W / 2, zh)], 0.06)
        m.box((0.06, W, 0.13), at=(xc - 0.03, 0, zh + rise - 0.1), origin='b')           # down-turned front edge
        gx = Lt + canopy * 0.8
        for sy in (-1, 1):                                                              # side gussets
            m.extrude([(Lt + 0.03, zt - 0.3), (gx, zh + rise * 0.8 - 0.03), (Lt + 0.03, zh - 0.03)], 0.05, plane='XZ',
                      at=(0, sy * (W / 2 - 0.105), 0))
            m.box((canopy * 0.9, 0.05, 0.1), at=(Lt + canopy * 0.5, sy * (W / 2 - 0.025), zh + rise * 0.5 - 0.09),
                  origin='b', rot=(0, -5, 0))
    for sy in (-1, 1):
        m.box((Lt + 0.3, 0.1, 0.07), at=(Lt / 2 - 0.15, sy * (FW / 2 - 0.045), fz - t - 0.065), origin='b')
    ax, az = Lt + 0.1, zt + 0.05
    m.box((0.14, 0.3, 0.16), at=(ax - 0.03, 0, az), mat="metal")
    b.commit("tray", m, parent=piv)
    b.add(livery_tray(length=round(Lt + 0.4, 2), width=round(W, 2), height=round(zt - fz, 2), rib=round((Lt + 0.4) / nr, 3)),
          at=((Lt - 0.4) / 2, 0, zt), parent=piv, name="livery")
    g = b.buf()
    gh = zt - fz + t
    g.box((0.05, W - 0.18, gh), at=(0, 0, -gh), origin='b')
    for z in (-gh * 0.33, -gh * 0.72):
        g.box((0.05, W - 0.18, 0.07), at=(-0.04, 0, z))
    for sy in (-1, 1):
        g.box((0.06, 0.08, gh), at=(-0.035, sy * (W / 2 - 0.14), -gh), origin='b')
    # the gate hangs plumb: it points at a pin far below the hinge
    g0 = (hx - 0.43, 0, hz + zt - 0.02)
    b.rig(b.empty("gate_plumb" + tag, at=(g0[0], 0, -500)), name="gate_plumb" + tag)
    x, z = _rot_y(-0.43, zt - 0.02, -tilt)
    gx = b.buf()
    gx.merge(g, rot=(0, -90, 0))
    b.aimed("gate" + tag, gx, (hx + x, 0, hz + z), (g0[0], 0, -500), "gate_plumb" + tag, parent=piv)
    base = (L / 2 - 0.22, 0, 0.12)
    s = b.buf()
    s.box((0.2, 0.36, 0.14), at=(base[0], 0, 0.1), mat="metal")
    b.commit("trunnion", s)

    def eye(a):
        x, z = _rot_y(ax, az, -a)
        return Vector((hx + x, 0, hz + z))
    _hoist(b, "hoist" + tag, base, eye(tilt), piv, [(eye(a) - Vector(base)).length for a in range(0, 51, 5)])
    if load > 0 and tilt < 8:
        load = max(0.05, min(1.0, load))
        rim = (H - 0.27) * (0.35 + 0.55 * load)             # heap skirt top above the floor
        hp = load_heap(length=round(L - 1.15, 2), width=round(W - 0.3, 2), height=round(0.25 + 0.45 * load, 2),
                       skirt=round(rim, 2))
        b.rig(b.add(hp, at=(Lt / 2, 0, fz + rim), name="heap" + tag, parent=piv), name="heap" + tag)
    b.socket("hinge", at=(hx, 0, hz))
    b.socket("load", at=(Lt / 2 - 0.2, 0, fz), parent=piv)
    b.socket("top", at=(0, 0, H))
    b.socket("front", at=(L / 2, 0, 0))
    b.socket("rear", at=(-L / 2, 0, 0))
    if canopy > 0:
        b.socket("canopy", at=(Lt + canopy, 0, zh + canopy * tan(radians(5)) - 0.03), parent=piv)


def _hoist_pair(b, eye, body_eye, tilt, r, stages=3):
    """Static 'hoist' object: a pair of telescopic rams from the frame eyes (x, +-y, z) to the body eyes
    (given in un-tilted body space and rotated by tilt about the hinge = origin)."""
    h = b.buf()
    bx, bz = _rot_y(body_eye[0], body_eye[2], -tilt)
    closed = hypot(body_eye[0] - eye[0], body_eye[2] - eye[2])
    for sy in (-1, 1):
        _tele_ram(h, (eye[0], sy * eye[1], eye[2]), (bx, sy * body_eye[1], bz), r=r, closed=closed, max_stages=stages)
        h.cyl(r * 0.9, r * 3.2, axis='Y', at=(eye[0], sy * eye[1], eye[2]), mat="metal", segs=8)
    b.commit("hoist", h)
    for nm, sy in (("l", 1), ("r", -1)):
        b.socket(f"eye_{nm}", at=(eye[0], sy * eye[1], eye[2]))


@part("Body.Dump.Rock", show=[{}, dict(tilt=45), dict(length=9.6, width=6.0)])
def body_dump_rock(b, length=12.8, width=7.6, tilt=0.0, rams=True, canopy_rise=0.25):
    """Mining haul-truck dump body.  Default = CAT 793 class (12.8 m overall, fits P.Frame.Haul: wheelbase 5.9,
    hinge 0.95 m behind the rear axle); length 9.6 / width 6.0 is a 100 t (777) class body, and it stays sane
    down to length 7.5 / width 5.0.  Dual-slope V floor with duck tail (no tailgate), sloped front wall rising to
    a long canopy over the cab deck (side skirts / spill lips, upturned front lip), external side / front /
    canopy stiffening ribs, top rails, two deep under-floor stringers with pivot bosses, hoist lugs.
    length = OVERALL, tail tip to canopy tip; everything except the width scales with s = length / 11.3.
    tilt (degrees, 0..50) raises the body about the hinge.  canopy_rise (in units of s) = how far the canopy tip
    is above the side top rails: raise it if the cab is tall.  rams=True draws the two telescopic hoist rams
    (static object 'hoist') down to the frame eyes; rams=False leaves that to the vehicle.
    ORIGIN: on the body HINGE PIN line (rear, low; sits at the frame's 'hinge' socket), y=0.
    EXTENT (tilt=0): x -2.9 s (tail) .. +8.4 s (canopy tip) = -3.28 .. +9.52 by default; y +-width/2;
    z -0.25 s .. (2.9 + canopy_rise + 0.25) s = 3.86 by default (frame eyes / rams reach down to -0.9 s).
    Floor top (at the sides; the centreline is 0.2 s lower): 0.3 s at the front wall foot (x=5 s), 0.95 s at
    x=0.9 s (over the rear axle: clears a 3.6 m tyre when the hinge is 2.78 above ground), 1.85 s at the tail.
    Side top rails at 2.9 s; front wall top at x=6.3 s; canopy x 6.2 s..8.4 s, underside 2.85 s rising to
    (2.85 + canopy_rise) s = 3.51 above the hinge at the tip by default (6.29 above ground on P.Frame.Haul).  Stringers at y=+-0.69 s (0.78: they sit
    on the frame rails), bottom at z=-0.06 s.
    Everything except 'hoist' is under the 'pivot' empty (rotate it to re-pose; then use rams=False).
    SOCKETS: hinge (static), hoist_l / hoist_r (ram eyes on lugs under the floor at (3.6 s, +-1.1 s, 0.1 s);
    tilt with the body), eye_l / eye_r (static: where the frame-side ram pins are assumed, (2.5 s, +-1.1 s,
    -0.73 s) = P.Frame.Haul hoist_l/r by default), load (tray centre on the floor, tilts), canopy (canopy tip top,
    tilts)."""
    s = length / 11.3
    W = width
    t = max(0.07, 0.1 * s)
    vee = 0.2 * s
    wb, wt = 0.84 * W, W - 0.48 * s
    zs = 2.9 * s
    st = [(-2.9 * s, 1.85 * s, -2.9 * s, 2.5 * s), (0.9 * s, 0.95 * s, 0.2 * s, zs), (5.0 * s, 0.3 * s, 6.3 * s, zs)]
    piv = b.empty("pivot", rot=(0, -tilt, 0))
    m = b.buf()
    nr = 7 if W > 6 else 5
    _tray(m, st, wb, wt, t=t, vee=vee, ribs=nr, rib=(0.28 * s, 0.15 * s), rail=0.3 * s)
    # canopy with skirts / spill lips, upturned front lip and ribs; front wall ribs
    x0, x1, z0, z1 = 6.2 * s, 8.2 * s, zs, zs + canopy_rise * s
    xl, zl = 8.4 * s, z1 + 0.1 * s
    _plate(m, [(x0, -W / 2, z0), (x1, -W / 2, z1), (x1, W / 2, z1), (x0, W / 2, z0)], t)
    _plate(m, [(x1 - 0.03 * s, -W / 2, z1), (xl, -W / 2, zl), (xl, W / 2, zl), (x1 - 0.03 * s, W / 2, z1)], t)
    for sy in (-1, 1):
        y = sy * (W / 2 - 0.05 * s)
        m.beam((x0 - 0.6 * s, y, z0 - 0.1 * s), (x1, y, z1 + 0.02 * s), 0.1 * s, 0.42 * s)
        m.beam((x1, y, z1 + 0.02 * s), (xl, y, zl + 0.02 * s), 0.1 * s, 0.3 * s)
    m.beam((x1 - 0.05 * s, -W / 2, z1 - 0.12 * s), (x1 - 0.05 * s, W / 2, z1 - 0.12 * s), 0.1 * s, 0.26 * s)
    nf = 4 if W > 6 else 3
    for i in range(nf):
        y = (-0.5 + (i + 0.5) / nf) * W * 0.8
        fb = Vector((5.0 * s, y * wb / W, 0.3 * s - t))
        ft = Vector((6.3 * s, y, zs))
        nrm = Vector((ft.z - fb.z, 0, -(ft.x - fb.x))).normalized()
        off = nrm * (0.1 * s)
        m.beam(fb + off, ft + off, 0.25 * s, 0.2 * s, up=nrm)
        m.beam((x0 + 0.1 * s, y, z0 + 0.1 * s), (x1 - 0.1 * s, y, z1 + 0.1 * s), 0.25 * s, 0.14 * s)
    # under-floor stringers + pivot bosses + floor cross ribs + hoist lugs
    ys = min(0.69 * s, wb * 0.3)

    def und(x, y):                        # underside of the V floor
        (xa, za), (xk, zk), (xc, zc) = [(q[0], q[1]) for q in st]
        zf = zk + (x - xk) * (zc - zk) / (xc - xk) if x >= xk else zk + (xk - x) * (za - zk) / (xk - xa)
        return zf - t - vee * (1 - min(1.0, abs(y) / (wb / 2)))
    zb = -0.06 * s
    prof = [(-0.5 * s, zb), (4.8 * s, zb), (4.8 * s, und(4.8 * s, ys)), (0.9 * s, und(0.9 * s, ys)),
            (-0.5 * s, und(-0.5 * s, ys))]
    hb = 0.18 * s
    yh = min(1.1 * s, wb / 2 - 0.3 * s)
    xh = 3.6 * s
    zh = und(xh, yh) - 0.2 * s
    for sy in (-1, 1):
        m.extrude(prof, 0.28 * s, plane='XZ', at=(0, sy * ys, 0))
        m.cyl(0.24 * s, 0.5 * s, axis='Y', at=(0, sy * ys, 0), mat="metal", segs=10)
        for x in (1.8 * s, 3.3 * s):
            m.beam((x, sy * ys, und(x, ys) - hb / 2), (x, sy * wb / 2, und(x, wb / 2) - hb / 2), 0.25 * s, hb)
        x = -1.6 * s
        m.beam((x, sy * wb / 2, und(x, wb / 2) - hb / 2), (x, 0, und(x, 0) - hb / 2), 0.25 * s, hb)
        m.box((0.34 * s, 0.1 * s, 0.4 * s), at=(xh, sy * (yh - 0.2 * s), zh - 0.14 * s), origin='b')       # hoist lug
        m.cyl(0.07 * s, 0.34 * s, axis='Y', at=(xh, sy * (yh - 0.08 * s), zh), mat="metal", segs=6)
    b.commit("body", m, parent=piv)
    b.socket("hinge", at=(0, 0, 0))
    for nm, sy in (("l", 1), ("r", -1)):
        b.socket(f"hoist_{nm}", at=(xh, sy * yh, zh), parent=piv)
    b.socket("load", at=(2.6 * s, 0, 0.6 * s), parent=piv)
    b.socket("canopy", at=(xl, 0, zl), parent=piv)
    if rams:
        _hoist_pair(b, (2.5 * s, yh, -0.73 * s), (xh, yh, zh), tilt, r=0.16 * s, stages=3)


@part("Body.Dump.ADT", show=[{}, dict(tilt=40)])
def body_dump_adt(b, length=6.2, width=3.3, tilt=0.0, rams=True):
    """Articulated dump truck body (CAT 740 / Volvo A40 class): strongly flared sides, flat floor running into
    a raised chute-shaped tail (no tailgate), forward-sloped front wall with spill-guard lip, thick top rails,
    a few side ribs, two under-floor rails with pivot lugs, hoist lugs on the lower sides.
    Scales with s = length / 6.2 (width independent).  tilt (degrees, 0..65) raises the body about the hinge.
    rams=True draws the two telescopic hoist rams (static object 'hoist') down to the frame eyes.
    ORIGIN: on the body HINGE PIN line (at the rear end of the rear frame), y=0.
    EXTENT (tilt=0): x -0.21*length (tail) .. +0.79*length (spill guard tip); y +-width/2; z -0.12 s .. 1.95 s
    (frame eyes / rams reach down to -0.55 s).  Floor top 0.2 s above the hinge, 0.74*width wide.
    Everything except 'hoist' is under the 'pivot' empty.
    SOCKETS: hinge (static), hoist_l / hoist_r (ram eyes on the body sides at (3.3 s, +-(0.37 width + 0.12 s),
    0.55 s); tilt), eye_l / eye_r (static: assumed frame-side ram pins at (1.7 s, same y, -0.45 s)), load (floor
    centre, tilts)."""
    s = length / 6.2
    W = width
    t = 0.07 * max(s, 0.8)
    wb, wt = 0.74 * W, W - 0.26 * s
    st = [(-1.3 * s, 0.95 * s, -1.3 * s, 1.45 * s), (0.5 * s, 0.2 * s, 0.3 * s, 1.8 * s), (3.5 * s, 0.2 * s, 4.5 * s, 1.8 * s)]
    piv = b.empty("pivot", rot=(0, -tilt, 0))
    m = b.buf()
    _tray(m, st, wb, wt, t=t, ribs=3, rib=(0.16 * s, 0.1 * s), rail=0.16 * s)
    _plate(m, [(4.42 * s, -wt / 2, 1.78 * s), (4.9 * s, -wt / 2 + 0.2 * s, 1.92 * s), (4.9 * s, wt / 2 - 0.2 * s, 1.92 * s),
               (4.42 * s, wt / 2, 1.78 * s)], t)
    fb, ft = Vector((3.5 * s, 0, 0.2 * s - t)), Vector((4.5 * s, 0, 1.8 * s))
    nrm = Vector((ft.z - fb.z, 0, -(ft.x - fb.x))).normalized()
    for y in (-0.22 * W, 0.22 * W):
        o = Vector((0, y, 0)) + nrm * 0.07 * s
        m.beam(fb + o, ft + o, 0.16 * s, 0.14 * s, up=nrm)
    ys = 0.5 * s
    zu = 0.2 * s - t
    yh = wb / 2 + 0.12 * s
    for sy in (-1, 1):
        m.extrude([(-0.35 * s, -0.12 * s), (3.4 * s, -0.12 * s), (3.4 * s, zu), (0.5 * s, zu), (-0.35 * s, zu + 0.3 * s)],
                  0.16 * s, plane='XZ', at=(0, sy * ys, 0))
        m.cyl(0.14 * s, 0.3 * s, axis='Y', at=(0, sy * ys, 0), mat="metal", segs=8)
        m.box((0.32 * s, 0.16 * s, 0.32 * s), at=(3.3 * s, sy * (yh - 0.1 * s), 0.55 * s))                 # hoist lug
        m.cyl(0.06 * s, 0.3 * s, axis='Y', at=(3.3 * s, sy * (yh - 0.04 * s), 0.55 * s), mat="metal", segs=6)
    b.commit("body", m, parent=piv)
    b.socket("hinge", at=(0, 0, 0))
    for nm, sy in (("l", 1), ("r", -1)):
        b.socket(f"hoist_{nm}", at=(3.3 * s, sy * yh, 0.55 * s), parent=piv)
    b.socket("load", at=(2.0 * s, 0, 0.2 * s), parent=piv)
    if rams:
        _hoist_pair(b, (1.7 * s, yh, -0.45 * s), (3.3 * s, yh, 0.55 * s), tilt, r=0.1 * s, stages=3)


# ----------------------------------------------------------------------------------------------
# rail bodies
# ----------------------------------------------------------------------------------------------
@part("Body.Hopper.Rail", show=[{}, dict(covered=True, height=2.8), dict(length=10.0, height=2.2)])
def body_hopper_rail(b, length=12.5, height=2.4, width=2.95, bays=0, covered=False):
    """Bulk hopper wagon body (coal / ore; covered=True -> grain / cement hopper): vertical side sheets with
    exterior posts and top chords, sloped end sheets (~46 deg) over open end platforms, 2-3 discharge hopper bays
    hanging below the sill between the bogies, centre + side sills, end posts, corner ladders.  Hollow (open top)
    unless covered; covered adds an arched roof with round loading hatches and running boards.
    bays = 0 -> automatic (3 if length > 11 else 2).  height = top of the side sheets above the deck.
    ORIGIN: bottom centre at wagon DECK level (place at z = STD RAIL_DECK_Z); bays hang to z=-0.78, sills to -0.3.
    EXTENT: x +-length/2, y +-width/2, z -0.78 .. height (+0.45 roof if covered).
    Bogie centres are 1.45 m in from each end; the bays occupy |x| < length/2 - 2.8, which leaves >= 0.3 m
    around the wheels of a STD BOGIE_WHEELBASE (1.8 m) bogie - longer bogies will foul the outer bays.
    SOCKETS: bogie_f / bogie_r (deck level under the end platforms), coupler_f / coupler_r (headstock at
    STD COUPLER_Z relative to rail), load (bay rim centre z=0; e.g. P.Load.Heap(length-5.8, width-0.3, 0.9,
    skirt=0) sits on the bay rims, or P.Load.Heap(length-1.2, width-0.3, 0.9) placed at z = height-0.5 with
    skirt=0.4 reads as a wagon filled to the rim), top."""
    L, W, H = length, width, height
    nb = int(bays) if bays else (3 if L > 11 else 2)
    xt, xb = L / 2 - 0.2, L / 2 - 2.8
    yw = W / 2 - 0.085                       # inside face of side sheets
    m = b.buf()
    prof = [(-xt, H), (xt, H), (xt, H - 0.3), (xb, 0.0), (-xb, 0.0), (-xt, H - 0.3)]
    for sy in (-1, 1):
        m.extrude(prof, 0.05, plane='XZ', at=(0, sy * (yw + 0.025), 0))
        m.box((2 * xt + 0.1, 0.13, 0.15), at=(0, sy * (W / 2 - 0.065), H - 0.15), origin='b')      # top chord
        m.box((L, 0.12, 0.26), at=(0, sy * (W / 2 - 0.06), -0.14), origin='b')                     # side sill
        _plate(m, [(sy * xt, -yw, H - 0.03), (sy * xt, yw, H - 0.03), (sy * xb, yw, 0.0), (sy * xb, -yw, 0.0)], 0.05)
    # exterior side posts
    npost = max(4, int(round(2 * xt / 0.95)))
    for i in range(npost + 1):
        x = -xt + 2 * xt * i / npost
        zb = 0.0 if abs(x) <= xb else (H - 0.3) * (abs(x) - xb) / (xt - xb)
        if i in (0, npost):
            zb = -0.1
        for sy in (-1, 1):
            m.box((0.1, 0.075, H - 0.14 - zb), at=(x, sy * (W / 2 - 0.0375), zb), origin='b')
    # hopper bays
    bw = 2 * xb / nb
    for i in range(nb):
        x0 = -xb + i * bw
        xc = x0 + bw / 2
        _hollow_frustum(m, (x0, x0 + bw, -yw, yw, 0.0), (xc - 0.4, xc + 0.4, -0.5, 0.5, -0.72), t=0.05)
        m.box((0.95, 1.15, 0.06), at=(xc, 0, -0.78), origin='b', mat="dark")
    # centre sill, end sills, end platforms, end posts and braces
    m.box((L - 0.1, 0.5, 0.28), at=(0, 0, -0.3), origin='b')
    for sx in (-1, 1):
        m.box((0.16, W, 0.3), at=(sx * (L / 2 - 0.08), 0, -0.3), origin='b')
        m.box((L / 2 - xb - 0.1, W - 0.2, 0.05), at=(sx * (xb + L / 2) / 2, 0, -0.05), origin='b')
        m.box((0.5, W - 0.1, 0.25), at=(sx * (L / 2 - 1.45), 0, -0.3), origin='b')              # bolster
        for sy in (-1, 1):
            m.box((0.1, 0.1, H - 0.35), at=(sx * (xt - 0.05), sy * 0.75, 0), origin='b')
            m.beam((sx * (xt - 0.1), sy * 0.75, 0.05), (sx * (xb + (xt - xb) * 0.45), sy * 0.75, (H - 0.3) * 0.42),
                   0.08, 0.08)
        m.box((0.1, 1.6, 0.1), at=(sx * (xt - 0.05), 0, H - 0.4), origin='b')
        _ladder(m, (sx * (xt + 0.12), sx * (W / 2 - 0.3), 0.0), (sx * (xt + 0.12), sx * (W / 2 - 0.3), H - 0.05), w=0.42)
    if covered:
        e = W / 2 - 0.01
        roof = [(-e, H - 0.02), (e, H - 0.02), (e * 0.93, H + 0.14), (e * 0.55, H + 0.34), (0, H + 0.4),
                (-e * 0.55, H + 0.34), (-e * 0.93, H + 0.14)]
        m.extrude(roof, 2 * xt + 0.1, plane='YZ')
        nh = nb * 2
        for i in range(nh):
            x = -xt + 0.9 + (2 * xt - 1.8) * i / (nh - 1)
            m.cyl(0.33, 0.1, axis='Z', at=(x, 0, H + 0.43), segs=10, mat="metal")
        for sy in (-1, 1):
            m.box((2 * xt - 0.3, 0.25, 0.04), at=(0, sy * 0.62, H + 0.37), origin='b', mat="metal")
    b.commit("hopper", m)
    cz = STD["COUPLER_Z"] - STD["RAIL_DECK_Z"]
    b.socket("bogie_f", at=(L / 2 - 1.45, 0, -0.3))
    b.socket("bogie_r", at=(-L / 2 + 1.45, 0, -0.3))
    b.socket("coupler_f", at=(L / 2, 0, cz))
    b.socket("coupler_r", at=(-L / 2, 0, cz), rot=(0, 0, 180))
    b.socket("load", at=(0, 0, 0))
    b.socket("top", at=(0, 0, H + (0.45 if covered else 0)))


@part("Body.Tank.Rail", show=[{}, dict(length=10.5, d=2.6, walkway=False)])
def body_tank_rail(b, length=13.0, d=2.9, walkway=True):
    """Rail tank car barrel: cylinder with elliptical heads and strap bands, central dome / manway on a
    platform reached by a curved side ladder on each side (the platform gets a handrail loop when the loading
    gauge allows, d <= 2.66), bottom outlet, saddles on bolsters, centre sill, end platforms with handrails and
    end ladders that climb the heads to the optional full-length top walkway.
    d is CLAMPED to 2.9 so that barrel + ladders stay inside STD RAIL_W and the dome inside STD RAIL_H.
    ORIGIN: bottom centre at wagon DECK level (place at z = STD RAIL_DECK_Z); sill hangs to z=-0.3.
    EXTENT: x +-length/2, y +-max(d + 0.1, 2.6)/2, z -0.3 .. 0.08 + d + 0.26 (dome; 3.24 for d=2.9 = 4.34 above
    rail), or 0.08 + d + 0.55 with the platform handrail (d <= 2.66).
    SOCKETS: bogie_f / bogie_r (under the bolsters, 1.6 m in from each end), coupler_f / coupler_r, top (dome top),
    outlet (bottom outlet)."""
    L = length
    d = min(d, 2.9, STD["RAIL_W"] - 0.1, STD["RAIL_H"] - STD["RAIL_DECK_Z"] - 0.36)
    r = d / 2
    zc = 0.08 + r
    vl = L - 1.1
    hd = min(0.55, r * 0.4)
    m = b.buf()
    hp = [(0.0, 0.0), (0.45, 0.06), (0.75, 0.2), (0.93, 0.42), (1.0, 1.0)]
    prof = [(r * f, -vl / 2 + hd * g) for f, g in hp] + [(r * f, vl / 2 - hd * g) for f, g in reversed(hp)]
    m.lathe(prof, axis='X', at=(0, 0, zc), segs=18)
    nstrap = max(2, int(round(vl / 3.2)))
    for i in range(nstrap):
        x = (-0.5 + (i + 0.5) / nstrap) * (vl - 2 * hd)
        if abs(x) < 0.7:
            x += 0.9
        m.cyl(r + 0.02, 0.1, axis='X', at=(x, 0, zc), segs=18, mat="metal")
    # underframe: centre sill, bolsters + saddles, end sills / platforms
    m.box((L - 0.1, 0.55, 0.3), at=(0, 0, -0.3), origin='b')
    pw = min(max(d, 2.7), STD["RAIL_W"]) - 0.1
    for sx in (-1, 1):
        xbg = sx * (L / 2 - 1.6)
        m.box((0.5, pw, 0.3), at=(xbg, 0, -0.3), origin='b')
        m.box((0.4, r * 1.5, zc - 0.62 * r), at=(xbg, 0, 0), origin='b', taper=(1, 1.0))
        m.box((0.4, r * 1.15, 0.2), at=(xbg, 0, 0), origin='b')
        m.box((0.16, pw, 0.3), at=(sx * (L / 2 - 0.08), 0, -0.3), origin='b')
        m.box((0.75, pw, 0.05), at=(sx * (L / 2 - 0.375), 0, -0.05), origin='b')
        xe = sx * (L / 2 - 0.05)
        m.handrail([(xe, -pw / 2 + 0.05, 0), (xe, pw / 2 - 0.05, 0)], h=1.0, t=0.04, post_every=1.3)
        # end ladder up the head
        xl = sx * (vl / 2 + 0.07)
        zk = zc + r * 0.25
        _ladder(m, (xl, 0, 0.0), (xl, 0, zk), w=0.42)
        _ladder(m, (xl, 0, zk), (sx * (vl / 2 - hd * 0.75), 0, zc + r * 0.93 + 0.03), w=0.42)
        _ladder(m, (sx * (vl / 2 - hd * 0.75), 0, zc + r * 0.93 + 0.03), (sx * (vl / 2 - hd - 0.3), 0, zc + r + 0.04), w=0.42)
    # dome, platform with side ladders (and handrail loop if it fits the loading gauge), outlet
    zt = zc + r
    m.cyl(0.48, 0.26, axis='Z', at=(0, 0, zt + 0.1), segs=12)
    m.cyl(0.3, 0.06, axis='Z', at=(0, 0, zt + 0.23), segs=10, mat="metal")
    ph = 0.75
    m.box((1.5, 2 * ph, 0.04), at=(0, 0, zt - 0.02), origin='b', mat="accent")
    rl = r + 0.03
    for sy in (-1, 1):
        m.box((0.6, 0.12, 0.3), at=(0, sy * (pw / 2 - 0.06), -0.3), origin='b')                 # ladder foot bracket
        pts = [(0, sy * rl, -0.05), (0, sy * rl, zc)]
        pts += [(0, sy * rl * cos(radians(a)), zc + rl * sin(radians(a))) for a in (22, 42)]
        pts.append((0, sy * (ph + 0.02), zt + 0.0))
        for p0, p1 in zip(pts[:-1], pts[1:]):
            _ladder(m, p0, p1, w=0.42, side=(1, 0, 0))
        for sx in (-1, 1):                                                                       # platform struts
            m.beam((sx * 0.7, sy * (ph - 0.05), zt - 0.02), (sx * 0.7, sy * r * 0.62, zc + r * 0.75), 0.05, 0.05)
    if 0.08 + d + 0.56 + STD["RAIL_DECK_Z"] <= STD["RAIL_H"]:
        for sx in (-1, 1):
            x = sx * 0.73
            m.beam((x, -ph + 0.03, zt + 0.52), (x, ph - 0.03, zt + 0.52), 0.04, 0.04, mat="accent")
            for sy in (-1, 1):
                m.beam((x, sy * (ph - 0.03), zt), (x, sy * (ph - 0.03), zt + 0.52), 0.04, 0.04, mat="accent", up=(1, 0, 0))
                m.beam((x, sy * (ph - 0.03), zt + 0.52), (sx * 0.3, sy * (ph - 0.03), zt + 0.52), 0.04, 0.04, mat="accent")
                m.beam((sx * 0.3, sy * (ph - 0.03), zt), (sx * 0.3, sy * (ph - 0.03), zt + 0.52), 0.04, 0.04,
                       mat="accent", up=(1, 0, 0))
    if walkway:
        wl = vl / 2 - hd - 0.3 - 0.75
        for sx in (-1, 1):
            m.box((wl, 0.55, 0.04), at=(sx * (0.75 + wl / 2), 0, zt + 0.0), origin='b', mat="accent")
    m.cyl(0.14, zc - r + 0.35, axis='Z', at=(0, 0, (zc - r - 0.25) / 2), segs=8, mat="metal")
    m.box((0.3, 0.9, 0.1), at=(0, 0.3, -0.25), mat="metal")
    b.commit("tank", m)
    cz = STD["COUPLER_Z"] - STD["RAIL_DECK_Z"]
    b.socket("bogie_f", at=(L / 2 - 1.6, 0, -0.3))
    b.socket("bogie_r", at=(-L / 2 + 1.6, 0, -0.3))
    b.socket("coupler_f", at=(L / 2, 0, cz))
    b.socket("coupler_r", at=(-L / 2, 0, cz), rot=(0, 0, 180))
    b.socket("top", at=(0, 0, zt + 0.26))
    b.socket("outlet", at=(0, 0, -0.25))


# ----------------------------------------------------------------------------------------------
# loads
# ----------------------------------------------------------------------------------------------
def _hash(i, j, seed):
    v = sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453
    return v - int(v) if v >= 0 else v - int(v) + 1.0          # 0..1


_REPOSE = 0.76          # tan(37 deg): flank slope of loose ore / coal / gravel


_HEAP_S0 = 0.68                              # flank is a straight repose slope up to here, then rounds over
_HEAP_G1 = 1.0 - (1.0 - _HEAP_S0) / 2.0      # value of the profile at the crest


def _heap_g(sv):
    """Normalised flank profile 0..1 for sv = 0 (toe) .. 1 (crest): straight slope with a rounded crest."""
    g = sv if sv <= _HEAP_S0 else sv - (sv - _HEAP_S0) ** 2 / (2 * (1 - _HEAP_S0))
    return g / _HEAP_G1


@part("Load.Heap", show=[{}, dict(length=9.0, width=5.5, height=1.7), dict(length=11.0, width=2.6, height=0.8, skirt=0.5)])
def load_heap(b, length=4.0, width=2.2, height=0.7, skirt=0.0, seed=0):
    """Heaped pile of bulk material (ore / coal / gravel / grain), material 'cargo': a repose-angle mound
    (flanks ~37 deg, conical ends, rounded crest, smooth shaded); on a long pile the crest wanders sideways and
    rises into a row of peaks about one pile-width apart with saddles up to 28 % lower, as left by successive
    loader buckets / a loading chute.  Drop it into dump trays, hopper wagons, holds, barges.
    height = height of the peaks; it is CLAMPED to the repose limit 0.32 * min(length, width) (a pile cannot be
    steeper).  A height well below the limit gives a flatter, round-shouldered spread load.
    skirt = 0: free-standing pile, footprint with rounded corners (radius 0.25 * min(length, width)).
    skirt > 0: the footprint is the full rectangle and vertical sides go down to z=-skirt (fills a container
    below its rim: put the origin at rim level).
    ORIGIN: centre of the footprint at the base of the heap (z=0).
    EXTENT: x +-length/2, y +-width/2, z -skirt..min(height, 0.32 * min(length, width)).
    seed varies the irregularity.  ~300-500 tris.  No sockets."""
    L, W = max(length, 0.2), max(width, 0.2)
    swap = W > L                      # build with the long axis along u, then swap back
    A, B = (W / 2, L / 2) if swap else (L / 2, W / 2)
    H = min(height, _REPOSE * B * _HEAP_G1)
    p = min(2.6, max(1.0, _REPOSE * B * _HEAP_G1 / max(H, 1e-3)))   # > 1 flattens a low pile, toe stays at repose
    rc = 0.0 if skirt > 0 else 0.5 * B
    Ls = A - B                        # half length of the crest (skeleton) line
    # outline (counter-clockwise), rounded-rectangle with corner radius rc
    step = max(0.28, min(B * 0.5, (A + B) / 10.0))
    out = []

    def edge(p0, p1):
        n = max(1, int(round(hypot(p1[0] - p0[0], p1[1] - p0[1]) / step)))
        for i in range(n):
            out.append((p0[0] + (p1[0] - p0[0]) * i / n, p0[1] + (p1[1] - p0[1]) * i / n))
    corners = [(A, -B, -90), (A, B, 0), (-A, B, 90), (-A, -B, 180)]
    for k, (cx, cy, a0) in enumerate(corners):
        sx, sy = (1 if cx > 0 else -1), (1 if cy > 0 else -1)
        if rc > 0:
            arc = [(cx - sx * rc + rc * cos(radians(a0 + 90 * i / 3)), cy - sy * rc + rc * sin(radians(a0 + 90 * i / 3)))
                   for i in range(4)]
        else:
            arc = [(cx, cy)]
        nx_, ny_, a1 = corners[(k + 1) % 4]
        sx1, sy1 = (1 if nx_ > 0 else -1), (1 if ny_ > 0 else -1)
        nxt = (nx_ - sx1 * rc + rc * cos(radians(a1)), ny_ - sy1 * rc + rc * sin(radians(a1))) if rc > 0 else (nx_, ny_)
        out.extend(arc[:-1])
        edge(arc[-1], nxt)
    n = len(out)
    npk = max(1, int(round(A / (1.1 * B))))
    ph = 6.283 * _hash(1, 2, seed)
    lng = min(1.0, Ls / B)            # 0 for a round pile .. 1 for a long one

    def crest(u):                     # (v offset of the crest, height factor) at position u along the pile
        if Ls < 1e-6:
            return 0.0, 1.0
        q = (u + Ls) / (2 * Ls)       # 0..1 along the crest line
        dv = 0.16 * B * lng * sin(2 * pi * (0.5 * npk + 0.3) * q + ph)
        amp = 0.28 * lng * (0.6 + 0.4 * _hash(int(q * npk + 0.5), 7, seed))
        hf = 1.0 - amp * 0.5 * (1 + cos(2 * pi * (npk - 0.5 if npk > 1 else 0.5) * q + (0 if npk > 1 else pi / 2)))
        return dv, min(1.0, hf + amp * 0.0)
    rings_s = [0.0, 0.3, 0.58, 0.8, 0.93]
    verts, faces = [], []
    for ri, sr in enumerate(rings_s):
        for k, (u, v) in enumerate(out):
            uf = max(-Ls, min(Ls, u))
            dv, hf = crest(uf)
            j = 0.03 * (_hash(k, ri, seed) - 0.5) if ri > 0 else 0.0
            sj = sr + j
            x, y = u + (uf - u) * sj, v + (dv - v) * sj
            z = H * hf * (1 - (1 - _heap_g(sj)) ** p)
            verts.append((y, x, z) if swap else (x, y, z))
    nr = len(rings_s)
    for ri in range(nr - 1):
        for k in range(n):
            a, c = ri * n + k, ri * n + (k + 1) % n
            d, e = a + n, c + n
            faces += [(a, c, e), (a, e, d)] if (k + ri) % 2 else [(a, c, d), (c, e, d)]
    # crest: quads from the last ring to a line of crest vertices
    top0 = (nr - 1) * n
    cbase = len(verts)
    for k, (u, v) in enumerate(out):
        uf = max(-Ls, min(Ls, u))
        dv, hf = crest(uf)
        verts.append((dv, uf, H * hf) if swap else (uf, dv, H * hf))
    for k in range(n):
        a, c = top0 + k, top0 + (k + 1) % n
        faces.append((a, c, cbase + (k + 1) % n, cbase + k))
    m = b.buf()
    m.raw(verts, faces, mat="cargo", smooth=True)
    base = list(range(n))
    if skirt > 0:
        sv = [(vx, vy, 0.0) for vx, vy, _ in verts[:n]] + [(vx, vy, -skirt) for vx, vy, _ in verts[:n]]
        sf = [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)] + [tuple(range(2 * n - 1, n - 1, -1))]
        m.raw(sv, sf, mat="cargo")
    else:
        m.raw([verts[k] for k in base], [tuple(reversed(base))], mat="cargo")
    b.commit("heap", m)
