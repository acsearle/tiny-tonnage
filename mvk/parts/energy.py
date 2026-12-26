"""mvk.parts.energy -- process plant, tanks, silos and power stations: the big shapes of heavy industry.

ORIGIN of every item: ground level, centre of the footprint.  Aprons are 0.15 m thick and reach 0.5 m below ground.
Rig points (names as in game/DESIGN.md): smoke*, flame, wire1..6; joints fan*, mast, wheel, skip*.

  P.Energy.CoolingTower   hyperbolic natural-draught tower      P.Energy.CoolingCells   mechanical-draught cell row
  P.Energy.Columns        distillation column group             P.Energy.Refinery       process unit round a pipe rack
  P.Energy.PipeRack       12 m rack, tiles along X              P.Energy.Bullets        horizontal gas vessels
  P.Energy.GasMain        12 m elevated main, tiles along X
  P.Energy.GasSphere      spherical gas tank                    P.Energy.OilTank        floating-roof tank in its bund
  P.Energy.CryoTank       domed full-containment tank           P.Energy.TankFarm       three tanks, one bund
  P.Energy.GrainSilos     steel silo battery, head-house        P.Energy.CementSilos    concrete silo pair, truck lane
  P.Energy.BlastFurnace   furnace, stoves, skip incline         P.Energy.BoilerHouse    coal-fired unit with chimney
  P.Energy.TurbineHall    glazed machine hall                   P.Energy.ReactorDome    containment dome and annexes
  P.Energy.Chimney        banded tall stack                     P.Energy.WindTurbine    on land or in the sea
  P.Energy.SolarTable     12 m of panels, tiles along X         P.Energy.SolarField     several rows and an inverter
  P.Energy.Transformer    grid transformer in its bay           P.Energy.Substation     switchyard bay
  P.Energy.Pylon          double-circuit lattice tower          P.Energy.Biogas         digesters with gas domes
  P.Energy.Flare          flare in a lattice derrick            P.Energy.StorageTank    one cone-roof tank on a slab
  P.Energy.ChemTanks      three small domed tanks, bund         P.Energy.Vessel         drum on saddles
  P.Energy.Silo           cement silo on legs                   P.Energy.BagHouse       filter plant with fan and stack
"""
from math import radians, degrees, sin, cos, tan, pi, sqrt, atan2
from mathutils import Vector
from mvk.core import part, xform
from mvk.parts.structures import ladder
from mvk.parts.scenery_plant import scenery_silo

Z0 = 0.15       # top of the aprons


# ------------------------------------------------------------------------------------------------ helpers
def _pol(r, a, z=0.0, c=(0, 0)):
    return (c[0] + r * cos(radians(a)), c[1] + r * sin(radians(a)), z)


def _apron(m, L, W, x=0.0, y=0.0):
    m.box((L, W, 0.65), at=(x, y, Z0 - 0.325), mat='concrete')


def _disc(m, R, x=0.0, y=0.0, segs=32):
    m.cyl(R, 0.65, axis='Z', at=(x, y, Z0 - 0.325), segs=segs, mat='concrete')


def _run(m, pts, r, mat='metal', segs=8):
    """Pipe along a polyline with mitred bends."""
    P = [Vector(p) for p in pts]
    D = [(b - a).normalized() for a, b in zip(P[:-1], P[1:])]
    s = D[0].cross(Vector((0, 0, 1)))
    s = (s if s.length > 1e-4 else Vector((0, 1, 0))).normalized()
    u = s.cross(D[0])
    off = [s * (r * cos(2 * pi * i / segs)) + u * (r * sin(2 * pi * i / segs)) for i in range(segs)]
    rings = [[P[0] + o for o in off]]
    for i in range(1, len(P)):
        if i < len(D):
            n = (D[i - 1] + D[i]).normalized()
            off = [o - D[i - 1] * (o.dot(n) / D[i - 1].dot(n)) for o in off]
        rings.append([P[i] + o for o in off])
        if i < len(D):
            off = [o - D[i] * o.dot(D[i]) for o in off]
    m.loft(rings, mat=mat, smooth=True)


def _capsule(R, L, k=0.5, n=3):
    """Lathe profile of a vessel of overall length L with domed ends of depth k R."""
    e = [(R * cos(radians(90 * i / n)), L / 2 - k * R + k * R * sin(radians(90 * i / n))) for i in range(n + 1)]
    e[-1] = (0.0, L / 2)
    return [(r, -t) for r, t in reversed(e)] + e


def _drum(m, at, R, L, axis='X', mat='body', foot=None, segs=16, k=0.5, sup='concrete'):
    """Horizontal vessel; foot = height its two saddles stand on."""
    m.lathe(_capsule(R, L, k), axis=axis, at=at, segs=segs, mat=mat)
    if foot is not None:
        for s in (-1, 1):
            d = s * (L / 2 - k * R) * 0.68
            sz = (0.4, 1.7 * R) if axis == 'X' else (1.7 * R, 0.4)
            m.box((*sz, at[2] - 0.55 * R - foot), at=(at[0] + (d if axis == 'X' else 0), at[1] + (d if axis == 'Y' else 0), foot),
                  origin='b', mat=sup)


def _exchanger(m, at, R=0.55, L=6.0, axis='X', foot=Z0, mat='white', head='trim'):
    _drum(m, at, R, L, axis, mat, foot, segs=12, k=0.4)
    for t in (L / 2 - 1.3, L / 2 - 1.1):
        p = (at[0] + t, at[1], at[2]) if axis == 'X' else (at[0], at[1] + t, at[2])
        m.cyl(R + 0.14, 0.12, axis=axis, at=p, segs=12, mat=head)


def _pump(m, x, y, z=Z0, yaw=0.0, mat='trim'):
    c, s = cos(radians(yaw)), sin(radians(yaw))
    m.box((1.9, 0.8, 0.25), at=(x, y, z), rot=(0, 0, yaw), origin='b', mat='concrete')
    m.cyl(0.28, 0.9, axis='X', at=(x - 0.35 * c, y - 0.35 * s, z + 0.6), rot=(0, 0, yaw), segs=10, mat=mat)
    m.cyl(0.36, 0.4, axis='X', at=(x + 0.55 * c, y + 0.55 * s, z + 0.6), rot=(0, 0, yaw), segs=10, mat='metal')


def _sector(m, r0, r1, z, a0, a1, c=(0, 0), t=0.12, n=None, mat='metal', rail=True, post=2.2, ends=True):
    """Annular deck from bearing a0 to a1 with brackets and an outer handrail.  Its top is at z."""
    full = a1 - a0 >= 359.9
    n = n or max(3, int(round((a1 - a0) / 24)))
    A = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    m.loft([[_pol(r0, a, z - t, c), _pol(r1, a, z - t, c), _pol(r1, a, z, c), _pol(r0, a, z, c)] for a in A], mat=mat,
           caps=not full)
    if rail:
        pts = [_pol(r1 - 0.05, a, z, c) for a in A]
        if not full and ends:
            pts = [_pol(r0, a0, z, c)] + pts + [_pol(r0, a1, z, c)]
        m.handrail(pts, post_every=post)


def _column(b, m, x, y, R, H, plats=(), bearing=0.0, span=150.0, mat='body', name='c', skirt=2.2, band=True, segs=16):
    """Process column on a skirt: insulation bands, half-ring platforms at heights `plats` centred on a bearing, with
    ladders between them that change sides at every landing."""
    m.cyl(R + 0.5, 0.5, axis='Z', at=(x, y, Z0 + 0.25), segs=segs, mat='concrete')
    m.lathe([(R + 0.1, 0.6), (R, 0.6 + skirt)], axis='Z', at=(x, y, 0), segs=segs, mat='metal', caps=False)
    head = [(R * cos(radians(a)), H - 0.5 * R + 0.5 * R * sin(radians(a))) for a in (0, 30, 60)] + [(0, H)]
    m.lathe([(R, 0.6 + skirt)] + head, axis='Z', at=(x, y, 0), segs=segs, mat=mat, caps=False)
    n = max(2, int(H // 6))
    for i in range(1, n):
        z = 0.6 + skirt + (H - 3 - R) * i / n
        m.cyl(R + 0.06, 0.18, axis='Z', at=(x, y, z), segs=segs, mat='metal')
    if band:
        m.cyl(R + 0.05, 1.4, axis='Z', at=(x, y, H - 0.5 * R - 1.6), segs=segs, mat='trim')
    z = Z0
    for i, zp in enumerate(plats):
        _sector(m, R, R + 1.25, zp, bearing - span / 2, bearing + span / 2, (x, y))
        a = bearing + (span / 2 - 14) * (1 if i % 2 == 0 else -1)
        b.add(ladder(height=round(zp - z, 1), cage=zp - z > 4), at=_pol(R, a, z, (x, y)), rot=(0, 0, a), name=f"lad_{name}{i}")
        z = zp


def _frame(m, xs, ys, zs, w=0.3, mat='body', decks=(), rail=True, brace=True, z0=Z0):
    """Steel structure on a column grid with beams at heights zs; decks = indices into zs that get a floor."""
    top = zs[-1]
    x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
    for x in xs:
        for y in ys:
            m.beam((x, y, z0), (x, y, top), w, mat=mat, up=(1, 0, 0))
            m.box((w * 2.4, w * 2.4, 0.25), at=(x, y, z0), origin='b', mat='concrete')
    for i, z in enumerate(zs):
        for y in ys:
            m.beam((x0, y, z - w / 2), (x1, y, z - w / 2), w * 0.8, w, mat=mat)
        for x in xs:
            m.beam((x, y0, z - w / 2), (x, y1, z - w / 2), w * 0.78, w * 0.96, mat=mat)
        if i in decks:
            m.box((x1 - x0 + 1.0, y1 - y0 + 1.0, 0.1), at=((x0 + x1) / 2, (y0 + y1) / 2, z + 0.05), mat='metal')
            if rail:
                c = [(x0 - 0.45, y0 - 0.45), (x1 + 0.45, y0 - 0.45), (x1 + 0.45, y1 + 0.45), (x0 - 0.45, y1 + 0.45)]
                m.handrail([(*p, z + 0.1) for p in c + c[:1]], post_every=2.5)
    if brace:
        for za, zb in zip([z0, *zs[:-1]], zs):
            for y in (y0, y1):
                m.beam((xs[0], y, za), (xs[1], y, zb - w), w * 0.5, mat=mat)
            for x in (x0, x1):
                m.beam((x, ys[0], za), (x, ys[1], zb - w), w * 0.5, mat=mat)


def _flight(m, p0, p1, w=0.9, mat='metal'):
    """Light stair flight: stringers, treads as single quads, handrails."""
    p0, p1 = Vector(p0), Vector(p1)
    d = Vector((p1.x - p0.x, p1.y - p0.y, 0)); d.normalize()
    s = Vector((-d.y, d.x, 0)) * (w / 2)
    n = max(3, int((p1.z - p0.z) / 0.32))
    for k in (-1, 1):
        m.beam(p0 + s * k, p1 + s * k, 0.06, 0.25, mat=mat)
        m.handrail([p0 + s * k, p1 + s * k], post_every=3.0)
    g = (p1 - p0) / n
    e = Vector((g.x, g.y, 0)) * 0.45
    v, f = [], []
    for i in range(n):
        c = p0 + g * (i + 0.5) + Vector((0, 0, 0.05))
        k = len(v)
        v += [c - e - s, c + e - s, c + e + s, c - e + s]
        f.append((k, k + 1, k + 2, k + 3))
    m.raw(v, f, mat=mat)


def _stair_tower(m, x, y, H, yaw=0.0, run=4.0, rise=3.6, mat='metal', posts=True):
    """Dog-leg stair tower, 2.2 m wide, running along +X from (x, y) before the yaw; top landing at the start end
    if the number of flights is even."""
    n = max(1, int(round((H - Z0) / rise)))
    h = (H - Z0) / n
    B = type(m)()
    for i in range(n):
        s = 1 if i % 2 == 0 else -1
        a, z = (0.0, run)[s < 0], Z0 + i * h
        c = run - a
        _flight(B, (a, -0.55 * s, z), (c, -0.55 * s, z + h), mat=mat)
        xo = run + 0.6 if s > 0 else -0.6
        B.box((1.2, 2.2, 0.1), at=(xo, 0, z + h - 0.05), mat=mat)
        o = xo + 0.55 * s
        B.handrail([(xo - 0.55 * s, -1.05, z + h), (o, -1.05, z + h), (o, 1.05, z + h), (xo - 0.55 * s, 1.05, z + h)], post_every=2.2)
    if posts:
        for px in (-1.15, run + 1.15):
            for py in (-1.08, 1.08):
                B.beam((px, py, Z0), (px, py, H + 1.0), 0.16, mat=mat, up=(1, 0, 0))
    m.merge(B, at=(x, y, 0), rot=(0, 0, yaw))


def _spiral(m, R, z0, z1, a0, slope=42.0, w=0.9, c=(0, 0), sign=1):
    """Stair winding up the outside of a tank wall.  Returns the bearing of its top."""
    da = degrees((z1 - z0) / tan(radians(slope)) / (R + w / 2)) * sign
    n = max(4, int((z1 - z0) / 0.3))
    for i in range(n):
        a = a0 + da * (i + 0.5) / n
        z = z0 + (z1 - z0) * (i + 1) / n
        m.box((w, abs(radians(da)) * (R + w) / n * 1.05, 0.08), at=_pol(R + w / 2 + 0.05, a, z - 0.04, c), rot=(0, 0, a), mat='metal')
    k = max(4, n // 6)
    out = [_pol(R + w + 0.02, a0 + da * i / k, z0 + (z1 - z0) * i / k, c) for i in range(k + 1)]
    for p, q in zip(out[:-1], out[1:]):
        m.beam(p, q, 0.06, 0.3, mat='metal')
    m.handrail(out, post_every=9)
    return a0 + da


def _tank(b, m, x, y, R, H, roof='cone', stair=200.0, name='t', mat='body', band=True, segs=28, sign=1):
    """Fixed-roof storage tank with a winding stair, roof rail, nozzles."""
    c = (x, y)
    m.cyl(R + 0.5, 0.3, axis='Z', at=(x, y, Z0 + 0.15), segs=segs, mat='concrete')
    z0, z1 = Z0 + 0.3, Z0 + 0.3 + H
    m.lathe([(R, z0), (R, z1)], axis='Z', at=(x, y, 0), segs=segs, mat=mat, caps=False)
    if roof == 'dome':
        p = [(R * cos(radians(a)), z1 + 0.3 * R * sin(radians(a))) for a in (0, 22, 45, 68)] + [(0, z1 + 0.3 * R)]
    else:
        p = [(R + 0.08, z1), (0, z1 + 0.14 * R)]
    m.lathe(p, axis='Z', at=(x, y, 0), segs=segs, mat='white' if roof == 'dome' else mat, smooth=roof == 'dome')
    for i in range(1, max(2, int(H // 3))):
        m.cyl(R + 0.05, 0.12, axis='Z', at=(x, y, z0 + H * i / max(2, int(H // 3))), segs=segs, mat='metal')
    if band:
        m.lathe([(R + 0.03, z1 - 2.0), (R + 0.03, z1 - 0.5)], axis='Z', at=(x, y, 0), segs=segs, mat='trim', caps=False)
    a = _spiral(m, R, z0, z1, stair, c=c, sign=sign)
    _sector(m, R - 0.1, R + 1.0, z1, min(a, a + 14 * sign), max(a, a + 14 * sign), c, n=2, ends=False)
    m.handrail([_pol(R - 0.15, 360 * i / 14, z1 + 0.05, c) for i in range(15)], post_every=4)
    top = z1 + (0.3 if roof == 'dome' else 0.14) * R
    m.cyl(0.3, 1.0, axis='Z', at=(x, y, top + 0.4), segs=8, mat='metal')
    m.cyl(0.5, 0.2, axis='Z', at=(x, y, top + 0.95), segs=8, mat='metal')
    return z1


def _bund(m, L, W, h=1.2, t=0.35, x=0.0, y=0.0):
    """Containment wall round a paved area, outside size L x W."""
    _apron(m, L + 1.0, W + 1.0, x, y)
    for s in (-1, 1):
        m.box((L, t, h), at=(x, y + s * (W - t) / 2, Z0), origin='b', mat='concrete')
        m.box((t, W - 2 * t, h), at=(x + s * (L - t) / 2, y, Z0), origin='b', mat='concrete')


def _stile(m, x, y, h=1.2, yaw=0.0):
    """Steps over a bund wall, crossing along X."""
    B = type(m)()
    B.box((1.4, 1.0, 0.1), at=(0, 0, Z0 + h + 0.1), mat='metal')
    for s in (-1, 1):
        _flight(B, (s * 1.9, 0, Z0), (s * 0.7, 0, Z0 + h + 0.12))
        B.handrail([(-0.7, s * 0.45, Z0 + h + 0.15), (0.7, s * 0.45, Z0 + h + 0.15)])
    m.merge(B, at=(x, y, 0), rot=(0, 0, yaw))


def _insul(m, p0, p1, r=0.16, mat='brick', n=None):
    """Ribbed insulator between two points."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    n = n or max(3, int(d.length / 0.32))
    m.tube(p0, p1, r * 0.55, mat=mat, segs=6)
    for i in range(n):
        c = p0 + d * ((i + 0.5) / n)
        h = d.normalized() * 0.05
        m.tube(c - h, c + h, r, r2=r * 0.7, mat=mat, segs=6)


def _lamp(b, m, name, at, yaw=0.0, kind='flood', pitch=-50, post=False, **over):
    """Lamp housing with a glowing face and its light; post = a pole down to the apron."""
    x, y, z = at
    if post:
        m.beam((x, y, Z0), (x, y, z), 0.16, mat='metal', up=(1, 0, 0))
    m.box((0.3, 0.6, 0.22), at=at, rot=(0, 25, yaw), mat='metal')
    c, s = cos(radians(yaw)), sin(radians(yaw))
    m.box((0.06, 0.5, 0.2), at=(x + 0.17 * c, y + 0.17 * s, z - 0.09), rot=(0, 25, yaw), mat='lens')
    b.light(name, kind, at=(x + 0.35 * c, y + 0.35 * s, z - 0.2), pitch=pitch, yaw=yaw, **over)


def _point(b, name, at, **rec):
    b.rig(b.empty(name, at=at), name=name, **rec)


def _shift(b, dx=0.0, dy=0.0, yaw=0.0):
    """Turn and move everything built so far, to centre the footprint on the origin."""
    M = xform((dx, dy, 0), (0, 0, yaw))
    for ob in b.coll.objects:
        if ob.parent is None:
            ob.matrix_basis = M @ ob.matrix_basis


def _louvres(m, x0, x1, y, z0, z1, n, s=1, mat='metal'):
    """Band of slats on a wall that faces s Y."""
    for i in range(n):
        m.box((x1 - x0, 0.25, 0.12), at=((x0 + x1) / 2, y + s * 0.08, z0 + (z1 - z0) * (i + 0.5) / n), rot=(s * 35, 0, 0), mat=mat)


def _windows(m, x0, x1, y, z, h, n, s=1, gap=0.25, axis='X', mat='glass'):
    """Row of n panes on a wall: axis 'X' = wall along X at y facing s Y; 'Y' = wall along Y at x = y facing s X."""
    w = (x1 - x0) / n
    for i in range(n):
        c = x0 + (i + 0.5) * w
        if axis == 'X':
            m.box((w - gap, 0.08, h), at=(c, y + s * 0.04, z), origin='b', mat=mat)
        else:
            m.box((0.08, w - gap, h), at=(y + s * 0.04, c, z), origin='b', mat=mat)


def _door(m, x, y, s=1, w=1.0, h=2.2, axis='X', mat='trim', z=Z0):
    m.box((w, 0.1, h) if axis == 'X' else (0.1, w, h), at=(x, y + s * 0.05, z) if axis == 'X' else (x + s * 0.05, y, z), origin='b', mat=mat)


# ------------------------------------------------------------------------------------------------ cooling
@part("Energy.CoolingTower", show=[{}])
def energy_cooling_tower(b, height=70.0):
    """Natural-draught cooling tower: thin hyperbolic shell on raking columns over a ring basin, packing behind the
    columns, warning lights on the rim, floodlights at the foot.  Extent: radius ~0.47 height.
    Rig: smoke (rate 3)."""
    H = float(height)
    zl, zt, Rb, Rt = 0.09 * H, 0.78 * H, 0.385 * H, 0.225 * H
    c = (zt - zl) / sqrt((Rb / Rt) ** 2 - 1)

    def r(z):
        return Rt * sqrt(1 + ((z - zt) / c) ** 2)
    m = b.buf()
    R0 = r(0) + 1.2
    _disc(m, R0 + 4.0, segs=40)
    m.lathe([(R0 + 0.5, Z0), (R0 + 0.5, 1.6), (R0, 1.6), (R0, 1.0)], axis='Z', segs=40, mat='concrete', caps=False)
    m.lathe([(0, 1.0), (R0, 1.0)], axis='Z', segs=40, mat='water')
    m.lathe([(Rb - 3, 1.0), (Rb - 3, zl + 1.5), (0, zl + 1.5)], axis='Z', segs=40, mat='dark', caps=False)
    zs = [zl + (H - zl) * i / 13 for i in range(14)]
    zb = H - 0.045 * H
    outer = [(r(z), z) for z in zs[:-1] if z < zb - 1] + [(r(zb), zb)]
    m.lathe([(r(zl) - 0.5, zl)] + outer, axis='Z', segs=40, mat='body', smooth=False, caps=False)
    m.lathe([(r(zb), zb), (r(H), H - 0.6)], axis='Z', segs=40, mat='trim', smooth=False, caps=False)
    m.lathe([(r(H), H - 0.6), (r(H) + 0.7, H - 0.6), (r(H) + 0.7, H), (r(H) - 0.5, H)] +
            [(r(z) - 0.5, z) for z in reversed(zs[:-1])], axis='Z', segs=40, mat='concrete', smooth=False, caps=False)
    m.lathe([(r(zl) + 0.02, zl - 0.1), (r(zl) + 0.35, zl - 0.1), (r(zl + 1) + 0.35, zl + 1), (r(zl + 1), zl + 1)], axis='Z', segs=40,
            mat='white', smooth=False, caps=False)
    n = 40
    for i in range(n):
        a = 360 * (i + 0.5) / n
        for s in (-1, 1):
            m.beam(_pol(R0 + 0.2, a, 1.5), _pol(r(zl) - 0.15, a + s * 180 / n, zl + 0.1), 0.6, mat='white')
    for i in range(8):
        m.box((0.7, 0.7, 0.8), at=_pol(r(H) + 0.35, 45 * i, H), origin='b', mat='beacon')
    # water in, steps to the basin
    for y in (-3, 3):
        _run(m, [(R0 + 6.0, y, Z0), (R0 + 6.0, y, 2.6), (Rb - 3.2, y, 2.6)], 0.9, mat='trim', segs=10)
    m.box((3.0, 10.0, 0.65), at=(R0 + 5.5, 0, Z0 - 0.325), mat='concrete')
    _flight(m, (-R0 - 2.8, 0, Z0), (-R0 - .4, 0, 1.6))
    _door(m, -Rb + 2.9, 0, -1, 1.4, 2.4, 'Y', 'white', 1.0)
    b.commit("tower", m)
    for i in range(4):
        b.light(f"up{i}", "flood", at=_pol(R0 + 3.6, 45 + 90 * i, 1.0), pitch=68, yaw=225 + 90 * i, range=48, cd=22000)
    _point(b, "smoke", (0, 0, H - 3), rate=3)


@part("Energy.CoolingCells", show=[{}, dict(cells=2)])
def energy_cooling_cells(b, cells=4):
    """Row of induced-draught cooling tower cells: raking louvred sides, fan stacks with turning fans on a railed
    deck, header pipe with a riser per cell.  Runs along X, 9.5 m per cell.
    Rig: fan, fan2 .. (yaw, no limits), smoke, smoke2 .. (rate 1)."""
    n, p = int(cells), 9.5
    L, h = n * p, 8.5
    m = b.buf()
    _apron(m, L + 5, 21)
    m.box((L + 0.8, 13, 1.0), at=(0, 0, Z0), origin='b', mat='concrete')
    m.extrude([(-5.2, 1.1), (5.2, 1.1), (6.7, h), (-6.7, h)], L, plane='YZ', mat='body')
    for s in (-1, 1):
        for i in range(8):
            z = 1.6 + (h - 2.4) * i / 7
            y = 5.2 + 1.5 * (z - 1.1) / (h - 1.1)
            m.box((L - 0.4, 0.5, 0.1), at=(0, s * (y + 0.12), z), rot=(-s * 30, 0, 0), mat='white')
    for i in range(n + 1):
        x = -L / 2 + i * p
        m.extrude([(-5.9, 1.1), (5.9, 1.1), (7.2, h + 0.1), (-7.2, h + 0.1)], 0.35, plane='YZ', at=(x, 0, 0), mat='trim')
    for s in (-1, 1):                                     # panelled ends
        x = s * (L / 2 + 0.2)
        m.extrude([(-5.2, 2.2), (5.2, 2.2), (6.1, h - 0.8), (-6.1, h - 0.8)], 0.12, plane='YZ', at=(x, 0, 0), mat='body')
        for y in (-3.6, -1.2, 1.2, 3.6):
            m.box((0.2, 0.22, h - 3.0), at=(x, y, 2.2), origin='b', mat='white')
    m.box((L + 1.0, 14.6, 0.25), at=(0, 0, h), origin='b', mat='concrete')
    zd = h + 0.25
    q = [(-L / 2 - 0.4, -7.2), (L / 2 + 0.4, -7.2), (L / 2 + 0.4, 7.2), (-L / 2 - 0.4, 7.2)]
    m.handrail([(*v, zd) for v in q + q[:1]], post_every=2.4)
    _run(m, [(L / 2 + 1.5, -8.6, Z0), (L / 2 + 1.5, -8.6, 2.2), (-L / 2 + p / 2, -8.6, 2.2), (-L / 2 + p / 2, -8.6, zd + 0.8),
             (-L / 2 + p / 2, -5.6, zd + 0.8), (-L / 2 + p / 2, -5.6, zd)], 0.55, mat='trim', segs=10)
    f = b.buf()
    f.cyl(0.5, 0.5, axis='Z', segs=10, mat='metal')
    for i in range(6):
        f.box((2.7, 0.62, 0.07), at=_pol(1.75, 60 * i), rot=(18, 0, 60 * i), mat='white')
    for i in range(n):
        x = -L / 2 + (i + 0.5) * p
        if i:
            _run(m, [(x, -8.6, 2.2), (x, -8.6, zd + 0.8), (x, -5.6, zd + 0.8), (x, -5.6, zd)], 0.45, mat='trim', segs=10)
        m.lathe([(4.1, zd), (3.45, zd + 1.6), (3.75, zd + 3.6), (3.6, zd + 3.6), (3.3, zd + 1.6), (3.9, zd + 0.02)], axis='Z',
                at=(x, 0, 0), segs=20, mat='body', caps=False)
        m.lathe([(3.4, zd + 1.5), (3.62, zd + 2.4)], axis='Z', at=(x, 0, 0), segs=20, mat='body', caps=False)
        m.lathe([(0, zd + 0.06), (3.9, zd + 0.06)], axis='Z', at=(x, 0, 0), segs=20, mat='dark')
        m.lathe([(3.8, zd + 3.35), (3.86, zd + 3.35), (3.86, zd + 3.7), (3.6, zd + 3.7)], axis='Z', at=(x, 0, 0), segs=20, mat='trim', caps=False)
        for s in (-1, 1):
            m.beam((x - 3.3, s * 0.25, zd + 1.3), (x + 3.3, s * 0.25, zd + 1.3), 0.15, mat='metal')
        k = "" if i == 0 else str(i + 1)
        j = b.joint("fan" + k, "yaw", at=(x, 0, zd + 1.75))
        b.commit("fan" + k, f, parent=j)
        _point(b, "smoke" + k, (x, 0, zd + 3.4), rate=1)
    _stair_tower(m, -L / 2 - 1.7, -4.5, zd, yaw=90, run=4.6, rise=zd / 2)
    _lamp(b, m, "deck", (L / 2 - p / 2, 7.45, h - 0.1), yaw=90, pitch=-60)
    _lamp(b, m, "deck2", (-L / 2 + p / 2, 7.45, h - 0.1), yaw=90, pitch=-60)
    b.commit("cells", m)


# ------------------------------------------------------------------------------------------------ process plant
@part("Energy.Columns", show=[{}])
def energy_columns(b):
    """Distillation train: three columns of different height with platforms and ladders, overhead lines into a railed
    structure with condensers and a reflux drum, reboilers and pumps at the foot.  Extent: 26 x 17, 44 high."""
    m = b.buf()
    _apron(m, 28, 17)
    _column(b, m, -8, 2.5, 2.1, 44, (9, 18, 27, 36, 42), 250, name='a')
    _column(b, m, -1.5, 3, 1.4, 34, (8, 17, 26, 32.4), 285, name='b')
    _column(b, m, 4, 3.5, 1.8, 25, (8, 16, 23.2), 240, name='c')
    xs, ys = [8, 12], [-1.5, 5]
    _frame(m, xs, ys, [5, 10, 15], decks=(0, 1, 2), mat='trim')
    _exchanger(m, (9.2, 2, 6.0), 0.65, 6, 'Y', foot=5.1)
    _exchanger(m, (11, 2, 6.0), 0.65, 6, 'Y', foot=5.1)
    _drum(m, (10, 1.8, 11.9), 1.2, 6.4, 'Y', 'white', 10.1, sup='metal')
    m.box((3.4, 5, 0.9), at=(10, 1.8, 16.1), origin='b', mat='body')
    for y in (0.6, 3.0):
        m.lathe([(1.15, 17.0), (1.05, 17.6), (0.95, 17.6), (0.95, 17.05), (0, 17.05)], axis='Z', at=(10, y, 0), segs=14, mat='metal', caps=False)
    # overhead vapour lines, feed and bottoms
    _run(m, [(-8, 2.5, 43.8), (-8, 2.5, 46), (-8, 6.0, 46), (-8, 6.0, 18.6), (9.2, 6.0, 18.6), (9.2, 4.2, 18.6), (9.2, 4.2, 16.9)], 0.45, mat='metal', segs=10)
    _run(m, [(-1.5, 3, 33.8), (-1.5, 3, 35.3), (-1.5, 5.6, 35.3), (-1.5, 5.6, 13), (9.6, 5.6, 13), (9.6, 4.0, 13), (9.6, 4.0, 12.9)], 0.32, mat='white', segs=8)
    _run(m, [(4, 3.5, 24.8), (4, 3.5, 26.2), (6.6, 3.5, 26.2), (6.6, 3.5, 8.1), (9.2, 3.5, 8.1), (9.2, 3.5, 6.6)], 0.32, mat='accent', segs=8)
    for x, y, r in ((-8, 2.5, 2.1), (-1.5, 3, 1.4), (4, 3.5, 1.8)):
        _exchanger(m, (x, -4.2, 2.4), 0.6, 5.0, 'X', mat='white')
        _run(m, [(x + 1.2, -4.2, 2.9), (x + 1.2, -4.2, 5.0), (x + 1.2, y - r * 0.6, 5.0)], 0.28, mat='metal')
        _run(m, [(x - 1.4, y - r * 0.6, 3.6), (x - 1.4, -3.4, 3.6), (x - 1.4, -4.2, 3.6), (x - 1.4, -4.2, 2.9)], 0.24, mat='trim')
        _pump(m, x - 1, -6.8, yaw=90)
        _pump(m, x + 1.2, -6.8, yaw=90)
    _run(m, [(-13, -6.2, 0.9), (13, -6.2, 0.9)], 0.2, mat='accent')
    _run(m, [(-13, -5.75, 0.9), (13, -5.75, 0.9)], 0.16, mat='white')
    _stair_tower(m, 10, -4.6, 5.1, yaw=0, run=2.0, rise=2.5)
    b.commit("unit", m)
    b.add(ladder(height=9.9), at=(12.65, 3.5, 5.1), name="lad_f")
    n = b.buf()
    _lamp(b, n, "yard", (-12.8, -7.8, 6), yaw=30, post=True)
    _lamp(b, n, "yard2", (6.5, -7.8, 6), yaw=110, post=True)
    _lamp(b, n, "struct", (7.4, 1.8, 9.6), yaw=180, pitch=-20)
    b.commit("lamps", n)


@part("Energy.PipeRack", show=[{}])
def energy_pipe_rack(b, length=12.0):
    """Pipe rack for running between plant units: bents every 6 m, two tiers of coloured lines and a cable tray.
    Tiles along X at `length` (a multiple of 6 m).  Extent: x +-length/2, y +-3.4, z 0..8.4; 5.2 m clear below."""
    L = float(length)
    m = b.buf()
    n = int(round(L / 6))
    for i in range(n):
        x = -L / 2 + 6 * i + 3
        for s in (-1, 1):
            m.box((1.1, 1.1, 1.0), at=(x, s * 2.8, -0.5), origin='b', mat='concrete')
            m.beam((x, s * 2.8, 0.5), (x, s * 2.8, 8.0), 0.32, mat='body', up=(1, 0, 0))
            m.beam((x, s * 2.65, 4.4), (x, s * 1.7, 5.4), 0.16, mat='body', up=(1, 0, 0))
        for z in (5.4, 7.4):
            m.box((0.3, 6.6, 0.34), at=(x, 0, z), mat='body')
    for s in (-1, 1):
        for z in (5.35, 7.75):
            m.box((L, 0.16, 0.24), at=(0, s * 2.8, z + 0.0), mat='body')
    for y, r, mat, z in ((-2.2, .3, 'metal', 5.57), (-1.4, .2, 'accent', 5.57), (-.8, .16, 'white', 5.57), (0.0, .36, 'metal', 5.57), (.8, .2, 'trim', 5.57),
                         (1.4, .2, 'trim', 5.57), (2.1, .26, 'white', 5.57), (-2.0, .42, 'white', 7.57), (-.8, .22, 'red', 7.57), (0.1, .3, 'metal', 7.57), (.9, .22, 'accent', 7.57)):
        m.cyl(r, L, axis='X', at=(0, y, z + r), segs=10, mat=mat)
    for i in range(n):                                    # flanges
        x = -L / 2 + 6 * i + 1.0
        m.cyl(.44, .14, axis='X', at=(x, -2.2, 5.87), segs=10, mat='metal')
        m.cyl(.5, .14, axis='X', at=(x, 0, 5.93), segs=10, mat='metal')
        m.cyl(.44, .14, axis='X', at=(x, 0.1, 7.87), segs=10, mat='metal')
    m.box((L, 0.8, 0.1), at=(0, 2.0, 7.64), mat='metal')
    for s in (-1, 1):
        m.box((L, 0.05, 0.25), at=(0, 2.0 + s * 0.4, 7.76), mat='metal')
    m.box((L, 0.5, 0.12), at=(0, 2.0, 7.75), mat='dark')
    m.box((0.6, 0.3, 0.14), at=(-L / 2 + 3, 0, 5.15), mat='lens')
    b.commit("rack", m)
    b.light("rack", "wall", at=(-L / 2 + 3, 0, 5.0), pitch=-90)


@part("Energy.GasMain", show=[{}])
def energy_gas_main(b, d=1.8):
    """Large elevated gas main on A-frame trestles with a walkway along it.  Tiles along X at 12 m.
    Extent: x +-6, y +-2.6, z 0..8.2; 5.2 m clear below."""
    R, z = d / 2, 6.4
    m = b.buf()
    m.cyl(R, 12, axis='X', at=(0, 0, z), segs=16, mat='body')
    for x in (-5.7, -2, 2, 5.7):
        m.cyl(R + .07, .16, axis='X', at=(x, 0, z), segs=16, mat='metal')
    m.lathe([(R, -.5), (R + .22, -.3), (R + .02, -.15), (R + .22, 0), (R + .02, .15), (R + .22, .3), (R, .5)], axis='X', at=(0, 0, z), segs=16, mat='trim')
    for x in (-4, 4):
        for s in (-1, 1):
            m.beam((x, s * 2.2, .3), (x, s * .7, z - R - .05), .3, mat='trim', up=(1, 0, 0))
            m.box((1.0, 1.0, .85), at=(x, s * 2.2, -.5), origin='b', mat='concrete')
        m.box((.4, 2.4, .3), at=(x, 0, z - R - .1), mat='trim')
        m.beam((x, 1.75, 2.0), (x, -1.75, 2.0), .18, mat='trim')
        m.beam((x, R - .1, z + .3), (x, R + .9, z - .4), .12, mat='metal', up=(1, 0, 0))
    m.box((12, .8, .08), at=(0, R + .55, z - .35), mat='metal')
    m.handrail([(-6, R + .9, z - .3), (6, R + .9, z - .3)], post_every=2)
    b.commit("main", m)


@part("Energy.Refinery", show=[{}])
def energy_refinery(b):
    """Refinery process unit, laid out along a central pipe rack with air coolers on top: fractionating columns and
    exchangers on the -Y side, fired heater with its stack, twin reactors in a steel structure and drums on the +Y side.
    Extent: 54 x 34, 50 high.  Rig: smoke (heater stack, rate 0.8), fan, fan2 .. fan5 (air coolers, yaw)."""
    m = b.buf()
    _apron(m, 54, 34)
    # rack
    X = [-24 + 6 * i for i in range(9)]
    _frame(m, X, [-3, 3], [5.6, 8.0, 10.6], w=0.32, brace=False)
    for y, r, mat, z in ((-2.2, .32, 'metal', 5.6), (-1.3, .22, 'accent', 5.6), (-.4, .3, 'white', 5.6), (.6, .24, 'trim', 5.6), (1.3, .24, 'trim', 5.6), (2.2, .3, 'metal', 5.6),
                         (-2.0, .4, 'white', 8), (-.8, .25, 'red', 8), (.2, .34, 'metal', 8), (1.5, .28, 'accent', 8)):
        m.cyl(r, 51, axis='X', at=(0, y, z + r), segs=10, mat=mat)
    m.box((31, 7.6, 0.12), at=(-9.5, 0, 10.66), mat='metal')
    m.handrail([(-25, -3.7, 10.72), (6, -3.7, 10.72), (6, 3.7, 10.72), (-25, 3.7, 10.72), (-25, -3.7, 10.72)], post_every=3)
    f = b.buf()
    f.cyl(0.35, 0.3, axis='Z', segs=8, mat='metal')
    for i in range(5):
        f.box((1.75, 0.45, 0.06), at=_pol(1.1, 72 * i), rot=(18, 0, 72 * i), mat='white')
    for i in range(5):
        x = -22 + 6.1 * i
        for s in (-1, 1):
            for dx in (-2.4, 2.4):
                m.beam((x + dx, s * 2.6, 10.7), (x + dx, s * 2.6, 12.4), 0.2, mat='body', up=(1, 0, 0))
        m.box((5.6, 6.0, 0.7), at=(x, 0, 12.4), origin='b', mat='body')
        m.lathe([(2.45, 13.1), (2.15, 14.1), (2.05, 14.1), (2.3, 13.12), (0, 13.12)], axis='Z', at=(x, 0, 0), segs=18, mat='metal', caps=False)
        m.cyl(0.36, 5.8, axis='Y', at=(x - 2.95, 0, 12.9), segs=8, mat='trim')
        k = "" if i == 0 else str(i + 1)
        b.commit("fan" + k, f, parent=b.joint("fan" + k, "yaw", at=(x, 0, 13.75)))
    # columns
    _column(b, m, -18, -9.5, 2.6, 49, (10, 20, 30, 40, 46.8), 200, name='a', segs=18)
    _column(b, m, -9.5, -10, 1.6, 36, (9, 18, 27, 34.2), 250, name='b')
    _column(b, m, -3, -9.5, 2.0, 28, (9, 18, 26), 290, name='c')
    _run(m, [(-18, -9.5, 48.6), (-18, -9.5, 51.2), (-14.6, -8.0, 51.2), (-12.75, -5.6, 48.5), (-12.75, -5.6, 15), (-12.75, -1.5, 15), (-12.75, -1.5, 13)], 0.6, segs=10)
    _run(m, [(-9.5, -10, 35.8), (-9.5, -10, 37.4), (-9.5, -7.4, 37.4), (-9.5, -7.4, 9), (-9.5, -1.3, 9)], 0.35, mat='white')
    _run(m, [(-3, -9.5, 27.6), (-3, -9.5, 29.4), (-3, -6.4, 29.4), (-3, -6.4, 9), (-3, -0.5, 9)], 0.4, mat='accent')
    # exchanger bank, stacked in pairs
    for i in range(4):
        x = 4 + 2.6 * i
        for z in (1.7, 3.4):
            _exchanger(m, (x, -9.5, z), 0.62, 7, 'Y', foot=Z0 if z < 2 else 2.3)
        _run(m, [(x, -7.2, 3.9), (x, -7.2, 6.8), (x, -2.2, 6.8)], 0.22, mat=('trim', 'white', 'metal', 'accent')[i])
    for i in range(5):
        _pump(m, -20 + 4 * i, -5.0, yaw=90)
        _run(m, [(-20 + 4 * i, -4.4, 1.0), (-20 + 4 * i, -4.1, 1.0), (-20 + 4 * i, -4.1, 6.4), (-20 + 4 * i, -3.0, 6.4)], 0.13, mat='trim')
    # fired heater
    hx, hy = -17, 10
    for dx in (-4, 0, 4):
        for dy in (-3, 3):
            m.box((0.5, 0.5, 2.0), at=(hx + dx, hy + dy, Z0), origin='b', mat='metal')
    m.box((9.6, 7.4, 9), at=(hx, hy, 2.1), origin='b', mat='body')
    for i in range(5):
        for s in (-1, 1):
            m.box((0.28, 0.2, 9), at=(hx - 4.4 + 2.2 * i, hy + s * 3.75, 2.1), origin='b', mat='metal')
    m.box((9.6, 7.4, 2.4), at=(hx, hy, 11.1), origin='b', mat='body', taper=(0.85, 0.42))
    m.box((8.0, 3.0, 3.6), at=(hx, hy, 13.5), origin='b', mat='white')
    m.box((8.0, 3.0, 1.6), at=(hx, hy, 17.1), origin='b', mat='metal', taper=(0.28, 0.7))
    _sector(m, 1.2, 2.5, 24, 0, 360, (hx, hy))
    m.lathe([(1.2, 18.6), (1.05, 36), (0.85, 36), (0.85, 35)], axis='Z', at=(hx, hy, 0), segs=14, mat='body', caps=False)
    m.lathe([(1.14, 33), (1.12, 34.8)], axis='Z', at=(hx, hy, 0), segs=14, mat='trim', caps=False)
    _point(b, "smoke", (hx, hy, 36), rate=0.8)
    zz = [(hx - 4.9, hy - 3.8), (hx + 4.9, hy - 3.8), (hx + 4.9, hy + 3.8), (hx - 4.9, hy + 3.8)]
    m.box((11, 8.8, 0.1), at=(hx, hy, 5.0), mat='metal')
    m.handrail([(x + (0.55 if x > hx else -0.55), y + (0.55 if y > hy else -0.55), 5.05) for x, y in zz + zz[:1]], post_every=2.6)
    _run(m, [(hx + 4.8, hy - 1, 9), (hx + 7, hy - 1, 9), (hx + 7, 4.5, 9), (hx + 7, 1.5, 9)], 0.4, segs=10)
    # reactors
    xs, ys = [-6.5, -0.5, 5.5], [7, 13]
    _frame(m, xs, ys, [6, 13, 20], w=0.36, decks=(0, 1, 2), mat='trim')
    for x in (-3.5, 2.5):
        m.lathe([(0.5, 6.4), (1.7, 8.0), (1.7, 21.5), (1.4, 22.6), (0.6, 23.2), (0, 23.2)], axis='Z', at=(x, 10, 0), segs=16, mat='white')
        m.lathe([(1.75, 20.4), (1.75, 21.2)], axis='Z', at=(x, 10, 0), segs=16, mat='body', caps=False)
        _run(m, [(x, 10, 23), (x, 10, 24.6), (x, 5.2, 24.6), (x, 5.2, 9.2), (x, 1.5, 9.2)], 0.36, segs=10)
        _drum(m, (x, 10, 2.2), 1.0, 5, 'X', 'body', Z0)
    _stair_tower(m, -5.4, 15.4, 20.1, run=4.2, rise=3.4)
    m.box((1.2, 2.6, 0.1), at=(-5.95, 14.1, 20.05), mat='metal')
    # drums and tanks at the +X end
    _drum(m, (15.5, 8.5, 3.6), 1.7, 13, 'X', 'body', Z0)
    _drum(m, (15.5, 13.5, 3.0), 1.3, 11, 'X', 'white', Z0)
    m.box((9, 0.9, 0.1), at=(15.5, 8.5, 5.4), mat='metal')
    for s in (-1, 1):
        m.handrail([(11, 8.5 + s * 0.45, 5.45), (20, 8.5 + s * 0.45, 5.45)])
    _flight(m, (22.6, 8.5, Z0), (20, 8.5, 5.4))
    for x, mat in ((12, 'metal'), (18, 'accent')):
        _run(m, [(x, 8.5, 5.2), (x, 8.5, 6.3), (x, 1.0, 6.3)], 0.25, mat=mat)
    # control room and substation building
    m.box((9, 7, 4.2), at=(21, -11.5, Z0), origin='b', mat='body')
    m.box((9.5, 7.5, 0.4), at=(21, -11.5, 4.35), origin='b', mat='roof')
    m.box((1.8, 1.4, 1.0), at=(22.5, -11.5, 4.75), origin='b', mat='white')
    _windows(m, 17.2, 22.5, -8, 1.3, 1.6, 4)
    _windows(m, -14.2, -9, 25.5, 1.3, 1.6, 4, axis='Y')
    _door(m, 24, -8)
    b.commit("unit", m)
    n = b.buf()
    _lamp(b, n, "yard", (-26, -15.8, 8), yaw=40, post=True)
    _lamp(b, n, "yard2", (15, -15.8, 8), yaw=115, post=True)
    _lamp(b, n, "yard3", (8.5, 15.8, 8), yaw=-60, post=True)
    _lamp(b, n, "yard4", (-25.5, 4.5, 9.8), yaw=60)
    _lamp(b, n, "col", (-6, -3.4, 11.8), yaw=230, pitch=35)
    _lamp(b, n, "door", (24, -7.7, 3.4), yaw=90, kind='wall')
    b.commit("lamps", n)


# ------------------------------------------------------------------------------------------------ tanks
@part("Energy.Bullets", show=[{}])
def energy_bullets(b, count=3, length=24.0):
    """Horizontal pressurised gas vessels ("bullets") on saddles in a low bund: relief valves, a shared walkway across
    the tops with a stair, liquid and vapour headers with valves, red deluge pipes.  Vessels along X."""
    n, L, R, p = int(count), float(length), 2.0, 6.0
    W = n * p + 3
    z = 3.6
    m = b.buf()
    _bund(m, L + 11, W, h=0.7)
    top = z + R
    ys = [(i - (n - 1) / 2) * p for i in range(n)]
    for y in ys:
        _drum(m, (0, y, z), R, L, 'X', 'body', Z0, segs=20, k=0.8)
        for s in (-1, 1):
            m.cyl(R + 0.05, 0.5, axis='X', at=(s * (L / 2 - 0.8 * R) * 0.68, y, z), segs=20, mat='metal')
        m.cyl(R + 0.03, 1.2, axis='X', at=(L * 0.2, y, z), segs=20, mat='trim')
        for x in (-4.5, -3.3):
            m.cyl(0.14, 1.4, axis='Z', at=(x, y, top + 0.6), segs=8, mat='red')
        m.cyl(0.6, 0.35, axis='Z', at=(4, y, top + 0.1), segs=10, mat='metal')
        for dy in (-1.75, 1.75):
            m.cyl(0.07, L - 3, axis='X', at=(0, y + dy, top - 0.35), segs=5, mat='red')
        _run(m, [(L / 2 - 3, y, z - R + 0.1), (L / 2 - 3, y, 0.9), (L / 2 + 3, y, 0.9)], 0.2, mat='metal')
        _run(m, [(6.5, y, top - 0.1), (6.5, y, top + 0.6), (L / 2 + 2, y, top + 0.6), (L / 2 + 2, y, 1.6)], 0.16, mat='accent')
        m.box((0.4, 0.4, 0.9), at=(L / 2 + 1, y, 0.6), origin='b', mat='trim')
    y0, y1 = ys[0] - 1.6, ys[-1] + 1.6
    m.box((1.4, y1 - y0 + 0.6, 0.12), at=(0, (y0 + y1) / 2, top + 0.45), mat='metal')
    for y in ys:
        m.box((1.0, 0.3, 0.45), at=(0, y, top - 0.03), origin='b', mat='metal')
    for s in (-1, 1):
        m.handrail([(s * 0.65, y0 - 0.2, top + 0.5), (s * 0.65, y1 + 0.2, top + 0.5)])
    m.handrail([(-0.65, y1 + 0.2, top + 0.5), (0.65, y1 + 0.2, top + 0.5)])
    _flight(m, (6.2, y0 - 0.3, Z0), (0.7, y0 - 0.3, top + 0.45))
    m.box((1.4, 1.0, 0.12), at=(0, y0 - 0.3, top + 0.449), mat='metal')
    for x, mat, r, zz in ((L / 2 + 3, 'metal', 0.26, 0.9), (L / 2 + 2, 'accent', 0.2, 1.6)):
        m.cyl(r, W - 3, axis='Y', at=(x, 0, zz), segs=8, mat=mat)
    _stile(m, -L / 2 - 5.3, 0, 0.7)
    _lamp(b, m, "yard", (-L / 2 - 4.5, W / 2 - 1, 7), yaw=-40, post=True)
    _lamp(b, m, "yard2", (L / 2 + 4.5, -W / 2 + 1, 7), yaw=140, post=True)
    b.commit("bullets", m)


@part("Energy.GasSphere", show=[{}, dict(d=12.0)])
def energy_gas_sphere(b, d=18.0):
    """Spherical pressure tank on braced tubular legs: equator band, stair tower to an equator landing and steps over the
    shoulder to a railed crown platform, deluge ring.  Extent: radius d/2 + 4."""
    R = d / 2
    zc = R + 2.8
    m = b.buf()
    _disc(m, R + 3.5)
    prof = [(0, -R)] + [(R * cos(radians(a)), R * sin(radians(a))) for a in range(-75, 90, 15)] + [(0, R)]
    m.lathe(prof, axis='Z', at=(0, 0, zc), segs=28, mat='body')
    m.lathe([(R + 0.06, -0.6), (R + 0.06, 0.6)], axis='Z', at=(0, 0, zc), segs=28, mat='trim', caps=False)
    n = 10
    for i in range(n):
        a = 360 * i / n
        m.tube(_pol(R + 0.1, a, 0), _pol(R + 0.1, a, zc + 0.3), 0.42, mat='white', segs=10)
        m.cyl(0.9, 0.6, axis='Z', at=_pol(R + 0.1, a, Z0 + 0.3), segs=10, mat='concrete')
        for za, zb in ((1.0, zc - 2.0), (zc - 2.0, 1.0)):
            m.tube(_pol(R + 0.1, a, za), _pol(R + 0.1, a + 360 / n, zb), 0.07, segs=5)
    # stair: tower to the equator, then steps up the shoulder on a slant
    H = zc + 0.6
    _sector(m, R, R + 1.7, H, -26, 18, n=4, ends=False)
    N = 34
    v = []
    for i in range(N + 1):
        t = i / N
        la, lo = 3 + 74 * t, 18 + 95 * t
        v.append(_pol((R + 0.55) * cos(radians(la)) + 0.5, lo, zc + (R + 0.55) * sin(radians(la)) + 0.2))
    for i in range(N):
        p, q = Vector(v[i]), Vector(v[i + 1])
        c = (p + q) / 2
        m.box((1.0, (Vector((q.x, q.y)) - Vector((p.x, p.y))).length * 1.1, 0.08), at=c, rot=(0, 0, degrees(atan2(q.y - p.y, q.x - p.x)) - 90), mat='metal')
    rail = []
    for i in range(0, N + 1, 2):
        p = Vector(v[i])
        o = Vector((p.x, p.y, 0)).normalized() * 0.5
        rail.append(p + o)
    m.handrail(rail, post_every=9)
    m.cyl(2.9, 0.12, axis='Z', at=(0, 0, zc + R + 0.25), segs=14, mat='metal')
    m.handrail([_pol(2.8, 145 + 25 * i, zc + R + 0.3) for i in range(13)], post_every=3)
    for x in (-0.8, 0.8):
        m.cyl(0.16, 2.2, axis='Z', at=(x, 0, zc + R + 1.0), segs=8, mat='red')
    m.lathe([(R * 0.5 + 0.2, 0), (R * 0.5 + 0.35, 0), (R * 0.5 + 0.35, 0.15), (R * 0.5 + 0.2, 0.15)], axis='Z',
            at=(0, 0, zc + 0.87 * R + 0.3), segs=20, mat='red', caps=False)
    _run(m, [(0, 0, 3.0), (0, 0, 1.1), (0, -R - 2.9, 1.1), (0, -R - 2.9, 0)], 0.3)
    m.box((0.8, 1.0, 0.9), at=(0, -R - 1.5, 0.7), origin='b', mat='trim')
    run = 4.0
    a = radians(-20)
    k = max(1, int(round((H - Z0) / 3.6)))
    x = (R + 3.0) * cos(a)
    _apron(m, 3.4, run + 4, x + 0.2, (R + 1.7) * sin(a) - (run + 0.6 if k % 2 else 0) + run / 2)
    _stair_tower(m, x, (R + 1.7) * sin(a) - (run + 0.6 if k % 2 else -0.6), H, yaw=90, run=run)
    m.box((2.6, 1.5, 0.1), at=(x - 1.0, (R + 1.7) * sin(a), H - 0.052), mat='metal')
    _lamp(b, m, "yard", _pol(R + 3, 120, 6.5), yaw=-20, post=True)
    _lamp(b, m, "yard2", _pol(R + 3, 230, 6.5), yaw=10, post=True)
    b.commit("sphere", m)


@part("Energy.OilTank", show=[{}])
def energy_oil_tank(b, d=40.0, height=14.0):
    """Floating-roof crude tank in a walled bund: open top with the roof part way down and its rolling ladder, wind
    girder walkway, winding stair, foam lines, suction and fill pipes with valves over the wall.  Extent: (d+16) square."""
    R, H = d / 2, float(height)
    S = d + 15
    zt, zr = Z0 + 0.3 + H, Z0 + 0.3 + H * 0.68
    m = b.buf()
    _bund(m, S, S, h=1.5)
    m.cyl(R + 0.7, 0.3, axis='Z', at=(0, 0, Z0 + 0.15), segs=40, mat='concrete')
    m.lathe([(R, Z0 + 0.3), (R, zt), (R - 0.2, zt), (R - 0.2, zr)], axis='Z', segs=40, mat='body', caps=False)
    m.lathe([(R + 0.04, zt - 4.2), (R + 0.04, zt - 1.6)], axis='Z', segs=40, mat='trim', caps=False)
    for z in (3.4, 6.6):
        m.cyl(R + 0.06, 0.12, axis='Z', at=(0, 0, z), segs=40, mat='metal')
    m.lathe([(R - 0.2, zr), (R - 0.3, zr + 0.5), (R - 3, zr + 0.5), (R - 3.2, zr + 0.05), (0, zr + 0.05)], axis='Z', segs=40, mat='white', caps=False)
    m.lathe([(R - 0.2, zr + 0.45), (R - 0.8, zr + 0.56)], axis='Z', segs=40, mat='dark', caps=False)
    for i in range(12):
        m.cyl(0.35, 0.5, axis='Z', at=_pol(R - 1.8, 30 * i, zr + 0.75), segs=8, mat='metal')
    _sector(m, R, R + 1.0, zt - 1.1, 0, 360, n=30, post=3.2)
    a = _spiral(m, R, Z0 + 0.3, zt - 1.1, 215)
    # gauger's platform and rolling ladder
    m.box((2.2, 2.4, 0.12), at=_pol(R + 0.1, a + 6, zt + 0.06), rot=(0, 0, a + 6), mat='metal')
    e = a + 6
    p = Vector(_pol(R - 1.0, e, zt + 0.1)); q = Vector(_pol(R - 14, e, zr + 0.35))
    _flight(m, q, p, w=0.8)
    t = Vector((-sin(radians(e)), cos(radians(e)), 0))
    for s in (-0.7, 0.7):
        m.beam(Vector(_pol(R - 3.4, e, zr + 0.15)) + t * s, Vector(_pol(3, e, zr + 0.15)) + t * s, 0.12, mat='metal')
    for i in range(6):                                    # foam pourers
        g = 20 + 60 * i
        m.tube(_pol(R + 0.25, g, 1.0), _pol(R + 0.25, g, zt + 0.5), 0.1, mat='red', segs=6)
        m.box((0.5, 1.2, 0.7), at=_pol(R + 0.1, g, zt + 0.35), rot=(0, 0, g), mat='red')
    m.lathe([(R + 1.3, 0.9), (R + 1.5, 0.9), (R + 1.5, 1.1), (R + 1.3, 1.1)], axis='Z', segs=40, mat='red', caps=False)
    for i in range(12):
        m.box((0.2, 0.2, 0.75), at=_pol(R + 1.4, 30 * i, Z0), origin='b', mat='concrete')
    for y, r, mat in ((-3, 0.5, 'metal'), (0, 0.5, 'metal'), (3, 0.35, 'accent')):
        _run(m, [(R - 0.1, y, 1.0), (R + 3.4, y, 1.0), (R + 4.6, y, 2.4), (S / 2 + 1.0, y, 2.4), (S / 2 + 1.0, y, Z0 - 0.4)], r, mat=mat, segs=10)
        m.box((0.9, 1.1, 1.1), at=(R + 2.4, y, 0.5), origin='b', mat='trim')
        m.cyl(0.45, 0.08, axis='Z', at=(R + 2.4, y, 1.95), segs=10, mat='red')
    m.box((1.5, 9, 0.6), at=(S / 2 + 1.0, 0, -0.17), mat='concrete')
    _stile(m, S / 2 - 0.2, -11, 1.5)
    _lamp(b, m, "yard", (-S / 2 + 1.5, S / 2 - 1.5, 9), yaw=-45, post=True, range=36)
    _lamp(b, m, "yard2", (S / 2 - 1.5, S / 2 - 1.5, 9), yaw=-135, post=True, range=36)
    _lamp(b, m, "yard3", (S / 2 - 1.5, -S / 2 + 1.5, 9), yaw=135, post=True, range=36)
    b.commit("tank", m)


@part("Energy.CryoTank", show=[{}])
def energy_cryo_tank(b, d=44.0, height=27.0):
    """Liquefied gas tank, full containment: smooth outer wall with buttresses, shallow dome, roof platform with pump
    wells, relief valves and jib, stair tower, pipes down the side to a trestle at +X.  Extent: radius d/2 + 8."""
    R, H = d / 2, float(height)
    rise = 0.17 * d
    rs = (R * R + rise * rise) / (2 * rise)

    def dome(r):
        return H + rise - (rs - sqrt(rs * rs - r * r))
    m = b.buf()
    _disc(m, R + 3.5, segs=40)
    m.cyl(R + 1.2, 0.9, axis='Z', at=(0, 0, Z0 + 0.45), segs=40, mat='concrete')
    m.lathe([(R, 1.05), (R, H - 1)], axis='Z', segs=40, mat='body', caps=False)
    m.lathe([(R, H - 1), (R + 0.5, H - 1), (R + 0.5, H + 0.4), (R - 0.4, H + 0.4)], axis='Z', segs=40, mat='concrete', caps=False)
    m.lathe([(R + 0.04, H - 5), (R + 0.04, H - 2.6)], axis='Z', segs=40, mat='trim', caps=False)
    m.lathe([(r * R, dome(r * R)) for r in (0.985, 0.8, 0.6, 0.4, 0.2, 0)], axis='Z', segs=40, mat='white', caps=False)
    for i in range(4):
        m.box((0.7, 3.0, H - 2.05), at=_pol(R + 0.2, 45 + 90 * i, 1.05), rot=(0, 0, 45 + 90 * i), origin='b', mat='body')
    m.handrail([_pol(R + 0.3, 360 * i / 30, H + 0.4) for i in range(31)], post_every=4.6)
    # roof platform
    zp = H + rise + 1.2
    x0, x1, y0, y1 = 2, 15, -6, 6
    for x in (x0 + 0.5, 8.5, x1 - 0.5):
        for y in (y0 + 0.5, y1 - 0.5):
            m.beam((x, y, dome(sqrt(x * x + y * y)) - 0.2), (x, y, zp), 0.35, mat='metal', up=(1, 0, 0))
    m.box((x1 - x0, y1 - y0, 0.25), at=((x0 + x1) / 2, 0, zp), mat='metal')
    m.handrail([(x0, y0, zp + .12), (x1, y0, zp + .12), (x1, y1, zp + .12), (x0, y1, zp + .12), (x0, y0, zp + .12)], post_every=2.6)
    for y in (-3, 0, 3):
        m.cyl(0.6, 2.0, axis='Z', at=(5, y, zp + 1.1), segs=10, mat='white')
        m.cyl(0.8, 0.2, axis='Z', at=(5, y, zp + 2.1), segs=10, mat='trim')
        _run(m, [(5.4, y, zp + 1.2), (9 + y * 0.4, y, zp + 1.2), (9 + y * 0.4, -4 + y * .3, zp + 1.2), (x1 + 0.8, -4 + y * .3, zp + 1.2)], 0.28)
    m.beam((3.2, -5, zp), (3.2, -5, zp + 5), 0.4, mat='accent', up=(1, 0, 0))
    m.beam((2.4, -5, zp + 5), (8.5, -5, zp + 5), 0.3, 0.45, mat='accent')
    for s in (-1, 1):
        m.cyl(0.22, 3.0, axis='Z', at=(-4, s * 2.5, dome(4.7) + 1.4), segs=8, mat='metal')
        m.cyl(0.4, 0.6, axis='Z', at=(-4, s * 2.5, dome(4.7) + 3.0), segs=8, mat='red')
    # pipes down the wall, trestle
    for i, (y, r, mat) in enumerate(((-4.9, .4, 'white'), (-4.0, .4, 'white'), (-3.1, .28, 'accent'))):
        _run(m, [(x1 - 0.5, y, zp + 1.2), (R + 1.8, y, zp + 1.2), (R + 1.8, y, 5.6), (R + 9.0, y, 5.6)], r, mat=mat, segs=10)
    _run(m, [(x1 - 1, -2.0, zp + .7), (R + 1.8, -2.0, zp + .7), (R + 1.8, -2.0, 5.2), (R + 9.0, -2.0, 5.2)], 0.2, mat='red')
    m.box((7.5, 8, 0.65), at=(R + 5.5, -3.5, Z0 - 0.325), mat='concrete')
    for x in (R + 3.4, R + 7.8):
        for y in (-6, -1):
            m.beam((x, y, Z0), (x, y, 5.1), 0.35, mat='trim', up=(1, 0, 0))
        m.beam((x, -6.2, 4.95), (x, -0.8, 4.95), 0.35, mat='trim')
    for x in (R + 2.6,):                                  # lattice that carries the risers and the link to the roof
        for y in (-5.9, -1.1):
            m.beam((x, y, Z0), (x, y, zp + 0.4), 0.3, mat='trim', up=(1, 0, 0))
        for k in range(8):
            za, zb = 6 + (zp - 6) * k / 8, 6 + (zp - 6) * (k + 1) / 8
            m.beam((x, -5.9, za), (x, -1.1, zb), 0.16, mat='trim', up=(1, 0, 0))
            m.beam((x, -5.9, zb), (x, -1.1, zb), 0.2, mat='trim', up=(1, 0, 0))
    for y in (-5.9, -1.1):
        m.beam((x1 - 0.4, y, zp - 0.05), (R + 2.6, y, zp - 0.05), 0.2, 0.3, mat='trim')
    # stair tower beside it, and its bridge
    n = int(round((H + 0.4 - Z0) / 3.6))
    _stair_tower(m, R + 1.9, 1.0, H + 0.4, yaw=90, run=4.2, mat='metal')
    ye = 1.0 + (4.8 if n % 2 else -0.6)
    m.box((3.4, 1.1, 0.1), at=(R + 0.9, ye, H + 0.35), mat='metal')
    m.box((4, 8, 0.65), at=(R + 2.5, 3.2, Z0 - 0.326), mat='concrete')
    for i, a in enumerate((60, 180, 300)):
        _lamp(b, m, f"foot{i}", _pol(R + 2.9, a, 1.2), yaw=a + 180, pitch=62, post=True, cd=14000, range=34)
    m.beam((3, 5, zp), (3, 5, zp + 3.2), 0.14, mat='metal', up=(1, 0, 0))
    _lamp(b, m, "roof", (3, 5, zp + 3.2), yaw=-40, pitch=-40, range=22)
    b.commit("tank", m)


@part("Energy.TankFarm", show=[{}])
def energy_tank_farm(b):
    """Three storage tanks in one bund: a broad cone-roofed one, a domed one and a tall slim one, with a manifold and
    transfer pumps along the +Y wall.  Extent: 54 x 29."""
    m = b.buf()
    _bund(m, 52, 26, h=1.3)
    _tank(b, m, -15, -1.5, 9.0, 12, 'cone', 250)
    _tank(b, m, 5, -2, 7.5, 14.5, 'dome', 240, segs=26)
    _tank(b, m, 19, -2.5, 4.6, 18, 'cone', 200, segs=22)
    for x, y, r, mat in ((-15, 7.2, .35, 'metal'), (5, 5.2, .35, 'accent'), (19, 1.8, .28, 'trim')):
        _run(m, [(x - 1.2, y, 1.1), (x - 1.2, 10.4, 1.1)], r, mat=mat)
        _run(m, [(x + 1.2, y, 1.1), (x + 1.2, 9.4, 1.1)], r * 0.8, mat='white')
        for dx in (-1.2, 1.2):
            m.box((0.8, 0.7, 0.9), at=(x + dx, 8.6, 0.65), origin='b', mat='red' if dx < 0 else 'trim')
        for k in (-1, 1):
            _pump(m, x + 3.5 + 1.8 * k, 9.4, yaw=90)
    m.cyl(0.4, 46, axis='X', at=(-1, 10.4, 1.1), segs=10, mat='metal')
    m.cyl(0.3, 44, axis='X', at=(0, 11.4, 1.1), segs=10, mat='white')
    for y, r in ((10.4, .4), (11.4, .3)):
        _run(m, [(21.8, y, 1.1), (23.4, y, 1.1), (23.4, y, 2.3), (26.0, y, 2.3), (26.0, y, 0)], r, mat='metal' if r > .35 else 'white')
    _stile(m, -25.8, 6, 1.3)
    _lamp(b, m, "yard", (-24.5, 11.5, 8), yaw=-50, post=True)
    _lamp(b, m, "yard2", (24.0, 8.5, 8), yaw=200, post=True)
    _lamp(b, m, "yard3", (-3.0, -12, 8), yaw=80, post=True)
    b.commit("farm", m)


# ------------------------------------------------------------------------------------------------ single units
@part("Energy.Flare", show=[{}])
def energy_flare(b, height=52.0):
    """Elevated flare: riser in a tapering lattice derrick, red and white in its upper half, with a seal drum near the
    top, a platform under the burner, knock-out drum and pumps at the foot.  Extent: 24 x 12.
    Rig: flame (burner tip)."""
    H = float(height)
    m = b.buf()
    _apron(m, 24, 12)
    x0, zt, w0, w1 = -5.0, H - 6.0, 6.4, 2.2

    def w(z):
        return w0 + (w1 - w0) * z / zt
    for s in (-1, 1):
        for t in (-1, 1):
            m.box((1.3, 1.3, .6), at=(x0 + s * w0 / 2, t * w0 / 2, Z0), origin='b', mat='concrete')
    zs = [.6] + [zt * k for k in (.24, .44, .58, .72, .86, 1.0)]
    for i, (za, zb) in enumerate(zip(zs[:-1], zs[1:])):
        m.truss((x0, 0, za), (x0, 0, zb), w(za), w(za), w(zb), w(zb), bays=2, chord=.26, brace=.13,
                mat=('body', 'body', 'red', 'white', 'red', 'white')[i], up=(1, 0, 0))
    m.cyl(.5, H - 8, axis='Z', at=(x0, 0, Z0 + (H - 8) / 2), segs=12, mat='metal')
    m.lathe([(.5, zt - 1.2), (1.0, zt - .4), (1.0, zt + 2.0), (.55, zt + 2.8), (.5, H - 2.4), (.8, H - 2.0), (.8, H - .2), (.62, H), (.5, H - .5)],
            axis='Z', at=(x0, 0, 0), segs=12, mat='metal', caps=False)
    m.cyl(1.04, .7, axis='Z', at=(x0, 0, zt + .8), segs=12, mat='trim')
    m.cyl(.7, .1, axis='Z', at=(x0, 0, H - 1.0), segs=12, mat='dark')
    for z in (zt * .58, zt):
        r = w(z) * .75 + .5
        _sector(m, .5, r + .3, z + .1, 0, 360, (x0, 0), n=12, post=2)
    for a in (45, 165, 285):
        m.tube(_pol(.62, a, 1.2, (x0, 0)), _pol(.62, a, H - 1.4, (x0, 0)), .06, segs=5)              # pilot gas lines
        m.box((.5, .5, .5), at=_pol(w1 * .75 + .7, a, zt + 1.1, (x0, 0)), origin='b', mat='beacon')
    # knock-out drum, line to the riser, pumps
    _drum(m, (4.6, 0, 3.1), 1.5, 8.5, foot=Z0)
    m.cyl(1.54, .9, axis='X', at=(2.2, 0, 3.1), segs=16, mat='trim')
    _run(m, [(1.4, 0, 4.4), (1.4, 0, 5.6), (x0, 0, 5.6)], .45, segs=10)
    _run(m, [(7.4, 0, 4.4), (7.4, 0, 5.6), (10.6, 0, 5.6), (10.6, 0, Z0)], .45, mat='accent', segs=10)
    _run(m, [(4.6, 0, 1.7), (4.6, 0, .9), (4.6, -3.6, .9), (6.2, -3.6, .9)], .16, mat='white')
    for x in (4.4, 6.9):
        _pump(m, x, -4.4)
    m.box((1.0, .6, 1.9), at=(1.2, 4.6, Z0), origin='b', mat='white')
    m.box((1.04, .64, .35), at=(1.2, 4.6, 1.5), origin='b', mat='trim')
    _lamp(b, m, "yard", (10.8, 5.0, 6), yaw=-150, post=True)
    b.commit("flare", m)
    b.add(ladder(height=round(zt * .58 - .4, 1)), at=(x0 + .5, 0, .5), name="lad1")
    b.add(ladder(height=round(zt * .42 - .1, 1), cage=False), at=(x0 + .5, 0, zt * .58 + .1), name="lad2")
    _point(b, "flame", (x0, 0, H))
    b.light("flame", "flare", at=(x0, 0, H + .9))


@part("Energy.StorageTank", show=[{}, dict(d=13.0, height=11.0)])
def energy_storage_tank(b, d=8.0, height=8.0):
    """Single cone-roof storage tank on a round slab: winding stair, painted band, manhole, inlet and outlet with valves
    and a transfer pump at +X.  Extent: radius d/2 + 2.4, to d/2 + 5 at +X."""
    R, H = d / 2, float(height)
    m = b.buf()
    _disc(m, R + 2.4)
    m.box((5.0, 5.6, .65), at=(R + 2.5, 0, Z0 - .325), mat='concrete')
    _tank(b, m, 0, 0, R, H, stair=150, name='t')
    m.cyl(.55, .3, axis='X', at=(R * cos(.42) + .05, -R * sin(.42), 1.5), rot=(0, 0, -24), segs=12, mat='white')
    for y, mat, z in ((-1.1, 'metal', 1.1), (.9, 'accent', 1.1)):
        _run(m, [(R - .3, y, z), (R + 3.9, y, z), (R + 3.9, y, Z0)], .24, mat=mat, segs=10)
        m.box((.6, .7, .7), at=(R + 1.3, y, z), mat='trim')
        m.beam((R + 1.3, y, z), (R + 1.3, y, z + 1.0), .1, mat='metal', up=(1, 0, 0))
        m.cyl(.32, .08, axis='Z', at=(R + 1.3, y, z + 1.0), segs=10, mat='red')
    _pump(m, R + 3.2, 2.1)
    _lamp(b, m, "yard", (R + 4.4, -2.3, 5.5), yaw=150, post=True, kind='wall')
    b.commit("tank", m)


@part("Energy.ChemTanks", show=[{}])
def energy_chem_tanks(b):
    """Three upright chemical tanks with domed heads in a bund: a common walkway along their tops, ladder, level gauges, a
    row of dosing pumps and a filling point.  Extent: 17 x 9.5, 9 high."""
    m = b.buf()
    _bund(m, 16, 8.5, h=.9, t=.3)
    R, zt = 1.75, 7.0
    for i, (x, mat) in enumerate(((-4.9, 'body'), (0, 'white'), (4.9, 'body'))):
        c = (x, .9)
        m.cyl(R + .25, .4, axis='Z', at=(*c, Z0 + .2), segs=20, mat='concrete')
        m.lathe([(R, .55), (R, zt)] + [(R * cos(radians(a)), zt + .45 * R * sin(radians(a))) for a in (30, 60)] + [(0, zt + .45 * R)],
                axis='Z', at=(*c, 0), segs=20, mat=mat, caps=False)
        for z in (2.2, 3.9):
            m.cyl(R + .04, .1, axis='Z', at=(*c, z), segs=20, mat='metal')
        m.cyl(R + .05, .9, axis='Z', at=(*c, zt - .9), segs=20, mat='trim' if mat == 'body' else 'accent')
        m.cyl(.3, .5, axis='Z', at=(*c, zt + .9), segs=10, mat='metal')
        m.box((.16, .08, 4.2), at=(x + .7, .9 - R + .08, 1.2), origin='b', mat='glass')                  # level gauge
        _pump(m, x, -2.6, yaw=90)
        col = ('trim', 'accent', 'red')[i]
        _run(m, [(x, -.7, 1.0), (x, -2.0, 1.0)], .14, mat=col)
        _run(m, [(x, -3.2, .8), (x + .9, -3.2, .8), (x + .9, -3.2, 2.6 + .3 * i), (7.0, -3.2, 2.6 + .3 * i), (7.0, -3.2 - .28 * i + .28, .6)], .1, mat=col)
    for x in (-2.4, 2.6, 6.9):
        m.beam((x, -3.2, Z0), (x, -3.2, 3.3), .14, mat='metal', up=(1, 0, 0))
    y = .9 + R + .5
    m.box((14.4, 1.0, .1), at=(0, y, zt - .1), mat='metal')
    m.handrail([(-7.2, y - .5, zt), (-7.2, y + .5, zt), (7.2, y + .5, zt), (7.2, y - .5, zt)], post_every=1.8)
    for x in (-7.0, -2.45, 2.45, 7.0):
        m.beam((x, y + .4, Z0), (x, y + .4, zt - .1), .18, mat='metal', up=(1, 0, 0))
    _stile(m, -7.85, -2.4, h=.9)
    _lamp(b, m, "walk", (7.5, y, zt + 2.0), yaw=200, kind='wall', pitch=-55, range=16)
    m.beam((7.35, y, zt - .1), (7.35, y, zt + 2.0), .12, mat='metal', up=(1, 0, 0))
    b.commit("tanks", m)
    b.add(ladder(height=round(zt - Z0, 1)), at=(-7.2, y, Z0), rot=(0, 0, 180), name="lad")


@part("Energy.Vessel", show=[{}])
def energy_vessel(b, length=13.0, d=3.4):
    """Horizontal pressure drum on concrete saddles: railed top platform with a ladder, relief valves, manways, boot, inlet
    and outlet lines with valves.  Extent: 17 x 8, 7 high."""
    L, R = float(length), d / 2
    z = R + 2.0
    zt = z + R
    m = b.buf()
    _apron(m, L + 4, 8)
    _drum(m, (0, 0, z), R, L, foot=Z0, segs=20)
    for s in (-1, 1):
        m.cyl(R + .06, .5, axis='X', at=(s * (L / 2 - R * .5) * .68, 0, z), segs=20, mat='metal')
        m.cyl(R + .05, .7, axis='X', at=(s * (L / 2 - R * .5 - .5), 0, z), segs=20, mat='trim')
    m.box((6.4, 2.6, .1), at=(-.4, 0, zt + .3), mat='metal')
    m.box((1.2, .75, .1), at=(2.2, -1.4, zt + .3), mat='metal')                                         # landing
    for x in (-3.2, -.4, 2.4):
        m.box((.15, 2.4, .5), at=(x, 0, zt), mat='metal')
    m.handrail([(2.8, -1.25, zt + .35), (2.8, 1.25, zt + .35), (-3.6, 1.25, zt + .35), (-3.6, -1.25, zt + .35), (1.6, -1.25, zt + .35)], post_every=1.8)
    m.cyl(.45, .9, axis='Z', at=(-2.4, 0, zt + .5), segs=12, mat='white')                                 # manway
    m.cyl(.55, .12, axis='Z', at=(-2.4, 0, zt + .95), segs=12, mat='metal')
    for x in (-.8, .4):
        m.cyl(.14, 1.3, axis='Z', at=(x, .4, zt + .9), segs=8, mat='red')
        m.cyl(.24, .4, axis='Z', at=(x, .4, zt + 1.2), segs=8, mat='red')
    m.cyl(.5, .3, axis='X', at=(L / 2 + .05, 0, z), segs=12, mat='metal')
    m.cyl(.45, 1.1, axis='Z', at=(3.4, 0, 1.6), segs=12, mat='body')                                    # water boot
    _run(m, [(4.3, 0, zt - .1), (4.3, 0, zt + 1.0), (4.3, 3.0, zt + 1.0), (4.3, 3.0, .8), (-L / 2 - 1.6, 3.0, .8)], .26, mat='accent', segs=10)
    _run(m, [(-1.0, 0, 2.2), (-1.0, 0, .9), (-1.0, -2.9, .9), (L / 2 + 1.6, -2.9, .9)], .26, mat='white', segs=10)
    for x, y, zz in ((1.2, -2.9, .9), (-2.4, 3.0, .8)):
        m.box((.7, .7, .7), at=(x, y, zz), mat='trim')
        m.beam((x, y, zz), (x, y, zz + 1.0), .1, mat='metal', up=(1, 0, 0))
        m.cyl(.32, .08, axis='Z', at=(x, y, zz + 1.0), segs=10, mat='red')
    for x in (4.6, -6.4):
        m.box((.5, .5, .4), at=(x, -2.9 if x > 0 else 3.0, Z0), origin='b', mat='concrete')
    _lamp(b, m, "yard", (-L / 2 - 1.2, -3.4, 5.5), yaw=40, post=True, kind='wall', range=16)
    b.commit("vessel", m)
    b.add(ladder(height=round(zt + .3 - Z0, 1)), at=(2.2, -R - .02, Z0), rot=(0, 0, -90), name="lad")


@part("Energy.Silo", show=[{}, dict(d=3.0, barrel=10.0, leg_h=4.2)])
def energy_silo(b, d=3.6, barrel=14.0, leg_h=4.8):
    """Cement silo on its slab with a painted band, blower and control cabinet for the tanker.  Extent: 7 x 6."""
    R, z1 = d / 2, leg_h + .6 * d + Z0
    b.add(scenery_silo(d=d, barrel=barrel, leg_h=leg_h), at=(0, 0, Z0), name="silo")
    m = b.buf()
    _apron(m, 7, 6.4, .8, .3)
    m.lathe([(R + .05, z1 + barrel - 2.7), (R + .05, z1 + barrel - .9)], axis='Z', segs=16, mat='trim', caps=False)
    m.lathe([(R + .05, z1 + .8), (R + .05, z1 + 1.3)], axis='Z', segs=16, mat='trim', caps=False)
    m.lathe([(R + .02, z1 + barrel - .35), (R + .16, z1 + barrel - .35), (R + .16, z1 + barrel + .06), (R - .1, z1 + barrel + .12)], axis='Z', segs=16, mat='white', caps=False)
    m.box((1.3, .8, .3), at=(3.2, -1.7, Z0), origin='b', mat='concrete')
    m.cyl(.36, .9, axis='X', at=(3.0, -1.7, .95), segs=10, mat='trim')
    m.box((.5, .6, .7), at=(3.65, -1.7, .45), origin='b', mat='metal')
    _run(m, [(2.6, -1.7, .95), (2.2, -1.7, .95), (1.2, -.6, leg_h * .55), (.3, 0, leg_h - .1)], .08, segs=6)
    m.box((.45, 1.0, 1.7), at=(3.6, 1.6, Z0), origin='b', mat='white')
    m.box((.08, .8, .9), at=(3.85, 1.6, .75), origin='b', mat='trim')
    _lamp(b, m, "bay", (R * .7 + .35, R * .7, leg_h + .3), yaw=0, kind='wall', pitch=-65)
    b.commit("fittings", m)
    _shift(b, -.8, -.3)


@part("Energy.BagHouse", show=[{}])
def energy_bag_house(b, modules=5):
    """Dust filter plant along X: ribbed casing of `modules` compartments on a braced frame, hoppers over a collecting
    screw, tapering dirty-air duct with a branch per module, white clean-air duct on the other side to a fan and a
    banded stack at +X.  Extent (5 modules): 35 x 15, 26 high.  Rig: smoke (rate 0.5)."""
    n, p, W = int(modules), 4.2, 7.0
    L, z0, z1 = n * p, 6.0, 14.5
    x0 = -L / 2
    m = b.buf()
    _apron(m, L + 14, 15, 5)
    X = [x0 + i * p for i in range(n + 1)]
    for x in X:
        for y in (-W / 2, W / 2):
            m.beam((x, y, Z0), (x, y, z0), .32, mat='trim', up=(1, 0, 0))
            m.box((.9, .9, .35), at=(x, y, Z0), origin='b', mat='concrete')
    for y in (-W / 2, W / 2):
        m.beam((X[0], y, z0 - .2), (X[-1], y, z0 - .2), .35, .4, mat='trim')
        for i in (0, n - 1):
            m.beam((X[i], y, .5), (X[i + 1], y, z0 - .4), .18, mat='trim')
            m.beam((X[i + 1], y, .5), (X[i], y, z0 - .4), .18, mat='trim')
    m.box((L, W, z1 - z0), at=(0, 0, z0), origin='b', mat='body')
    for x in X:
        m.box((.3, W + .35, z1 - z0), at=(x, 0, z0), origin='b', mat='white')
    for s in (-1, 1):
        for y in (-W / 3, 0, W / 3):
            m.box((.1, W / 3 - .3, z1 - z0 - .5), at=(s * (L / 2 + .16), y, z0 + .25), origin='b', mat='body')
    m.box((L + .42, W + .06, .9), at=(0, 0, z1 - 1.6), origin='b', mat='trim')
    m.box((L + .8, W + .8, .3), at=(0, 0, z1), origin='b', mat='roof')
    c = [(-L / 2 - .3, -W / 2 - .3), (L / 2 + .3, -W / 2 - .3), (L / 2 + .3, W / 2 + .3), (-L / 2 - .3, W / 2 + .3)]
    m.handrail([(*q, z1 + .3) for q in c + c[:1]], post_every=2.4)
    for i in range(n):
        x = x0 + (i + .5) * p
        m.box((.6, .6, 3.6), at=(x, 0, z0 - 3.6), origin='b', mat='metal', taper=(p / .6 - .6, W / .6 - .8))         # hopper
        m.box((2.4, 5.0, .7), at=(x, 0, z1 + .3), origin='b', mat='white')                                      # lids, pulse header
        m.cyl(.18, 4.6, axis='Y', at=(x + 1.5, 0, z1 + .6), segs=8, mat='accent')
        r = .95 - .1 * i
        m.beam((x, W / 2 + 1.9, 7.6), (x, W / 2, 8.6), 1.0, 1.0, mat='metal')
        m.cyl(.55, .3, axis='Z', at=(x, W / 2 + 1.9, 7.6 + r), segs=10, mat='trim')
        m.beam((x, -W / 2, 11.4), (x, -W / 2 - 1.3, 11.4), .9, .9, mat='white')
    m.box((L - 1, .7, .7), at=(0, 0, 2.0), origin='b', mat='trim')                                          # screw trough
    m.box((2.0, 1.8, 1.5), at=(x0 - .4, 0, Z0), origin='b', mat='accent', taper=(1.15, 1.15))
    yd = W / 2 + 1.9
    m.cyl(1.05, L - .4, axis='X', at=(0, yd, 7.6), segs=14, mat='metal', r2=.6)
    _run(m, [(x0 + .2, yd, 7.6), (x0 - 1.0, yd, 7.6), (x0 - 1.0, yd, Z0)], 1.05, segs=14)
    for i in (1, 3, n):
        m.beam((X[i], yd, Z0), (X[i], yd, 6.8), .26, mat='trim', up=(1, 0, 0))
    # clean side: duct, fan, stack
    yc, xf, xs = -W / 2 - 1.6, L / 2 + 3.6, L / 2 + 8.2
    m.cyl(.95, L, axis='X', at=(0, yc, 11.4), segs=14, mat='white')
    _run(m, [(L / 2 - .1, yc, 11.4), (xf - .6, yc, 11.4), (xf - .6, yc, 2.6), (xf - .6, yc + 2.2, 2.6)], .95, mat='white', segs=14)
    m.cyl(1.9, 1.5, axis='Y', at=(xf - .6, yc + 2.9, 2.6), segs=18, mat='trim')
    m.box((3.0, 1.6, .6), at=(xf - .6, yc + 2.9, Z0), origin='b', mat='concrete')
    m.box((1.4, 1.6, 1.2), at=(xf - .6, yc + 4.8, .55), origin='b', mat='accent')                                    # motor
    m.box((1.8, 1.8, .4), at=(xf - .6, yc + 4.8, Z0), origin='b', mat='concrete')
    m.beam((xf - .4, yc + 2.9, 3.8), (xs, yc + 2.9, 3.8), 1.3, 1.4, mat='metal')
    ys = yc + 2.9
    m.cyl(1.7, .7, axis='Z', at=(xs, ys, Z0 + .35), segs=16, mat='concrete')
    m.lathe([(1.25, .8), (1.1, 19)], axis='Z', at=(xs, ys, 0), segs=16, mat='body', caps=False)
    for i in range(3):
        m.lathe([(1.1 - .04 * i, 19 + 2.2 * i), (1.06 - .04 * i, 21.2 + 2.2 * i)], axis='Z', at=(xs, ys, 0), segs=16, mat=('red', 'white', 'red')[i], caps=False)
    m.lathe([(.98, 25.6), (.75, 25.6), (.75, 24.4), (0, 24.4)], axis='Z', at=(xs, ys, 0), segs=16, mat='concrete', caps=False)
    _sector(m, 1.1, 2.1, 17.6, 0, 360, (xs, ys), post=2)
    _point(b, "smoke", (xs, ys, 25.6), rate=.5)
    m.box((2.6, 2.4, 2.8), at=(xf + 1.0, 4.4, Z0), origin='b', mat='body')                                    # control kiosk
    m.box((2.9, 2.7, .2), at=(xf + 1.0, 4.4, 2.95), origin='b', mat='roof')
    _door(m, xf + 2.3, 4.4, axis='Y')
    _lamp(b, m, "kiosk", (xf + 2.5, 4.4, 2.8), kind='wall', pitch=-60)
    _lamp(b, m, "under", (X[-1] + .3, 0, z0 - .3), kind='wall', pitch=-60)
    b.commit("filter", m)
    b.add(ladder(height=round(z1 + .3 - Z0, 1)), at=(x0 - .15, -1.6, Z0), rot=(0, 0, 180), name="lad")
    b.add(ladder(height=17.3), at=(xs + 1.18, ys, .4), name="lad_s")
    _shift(b, -5)


# ------------------------------------------------------------------------------------------------ silos
@part("Energy.GrainSilos", show=[{}])
def energy_grain_silos(b, bays=4):
    """Grain terminal: two rows of corrugated steel silos along X with an enclosed conveyor bridge over them, a tall
    head-house with bucket elevator at +X and a drive-through truck loading bay under it.  Rows of `bays`."""
    n, R, H, p = int(bays), 5.2, 17.0, 11.2
    m = b.buf()
    L = n * p
    ox = -(L + 13) / 2
    _apron(m, L + 17, 26)
    zc = H + 0.3 * R + 2.6
    for i in range(n):
        x = ox + (i + 0.5) * p
        for s in (-1, 1):
            y = s * 6.1
            m.cyl(R + 0.4, 0.7, axis='Z', at=(x, y, Z0 + 0.35), segs=22, mat='concrete')
            k = 15
            prof = [(R + (0.09 if j % 2 else -0.05), 0.85 + (H - 0.85) * j / k) for j in range(k + 1)]
            m.lathe(prof, axis='Z', at=(x, y, 0), segs=22, mat='body', caps=False)
            m.lathe([(R + 0.3, H - 0.1), (1.0, H + 0.42 * R), (1.0, H + 0.42 * R + 0.5), (0, H + 0.42 * R + 0.5)], axis='Z', at=(x, y, 0), segs=22,
                    mat='roof', smooth=False)
            for a in range(0, 360, 45):
                m.box((0.16, 0.22, H - 1), at=_pol(R + 0.1, a + 22.5, 0.9, (x, y)), rot=(0, 0, a + 22.5), origin='b', mat='metal')
            _run(m, [(x, 0.6 * s, zc + 0.3), (x, y - s * 0.4, H + 0.42 * R + 0.4)], 0.3)
            _door(m, x, y + s * (R + 0.2), s, 1.2, 2.0)
    x1 = ox + L + 1.2
    m.box((x1 - ox, 2.6, 2.5), at=((ox + x1) / 2, 0, zc), origin='b', mat='trim')
    m.box((x1 - ox + 0.3, 3.0, 0.2), at=((ox + x1) / 2, 0, zc + 2.5), origin='b', mat='roof')
    for s in (-1, 1):
        _windows(m, ox + 1, x1 - 0.5, s * 1.3, zc + 1.2, 0.8, 2 * n + 2, s, gap=2.2)
    for i in range(n + 1):
        x = ox + i * p + (0.6 if i == 0 else 0)
        for s in (-1, 1):
            m.beam((x, s * 0.9, Z0), (x, s * 0.9, zc), 0.35, mat='metal', up=(1, 0, 0))
        for z in (6, 12):
            m.beam((x, -0.9, z), (x, 0.9, z + 5), 0.18, mat='metal', up=(1, 0, 0))
    m.cyl(0.45, L, axis='X', at=(ox + L / 2, 0, 1.3), segs=8, mat='accent')            # reclaim conveyor
    # head-house on legs over the truck lane
    hx, hw, hh = ox + L + 6.4, 10.0, 34.0
    for dx in (-4.4, 4.4):
        m.box((1.2, 9.6, 5.6), at=(hx + dx, 0, Z0), origin='b', mat='concrete')
    m.box((hw, 10, hh - 5.6), at=(hx, 0, 5.6), origin='b', mat='body')
    for z in (12.0, 28.0):
        m.box((hw + 0.12, 10.12, 0.8), at=(hx, 0, z), origin='b', mat='trim')
    m.extrude([(-5.4, 0), (5.4, 0), (0, 2.6)], hw + 0.8, plane='YZ', at=(hx, 0, hh), mat='roof')
    m.box((4, 4, 4.5), at=(hx - 1, 0, hh + 1), origin='b', mat='body')
    m.box((4.5, 4.5, 0.3), at=(hx - 1, 0, hh + 5.5), origin='b', mat='roof')
    for z in (8, 15.5, 20, 24.5, 30.5):
        for s in (-1, 1):
            _windows(m, hx - 3.4, hx + 3.4, s * 5, z, 1.5, 3, s, gap=1.0)
        _windows(m, -3.4, 3.4, hx + 5, z, 1.5, 3, gap=1.0, axis='Y')
    m.lathe([(1.4, 5.6), (0.5, 5.2), (0, 5.2)], axis='Z', at=(hx, 0, 0), segs=12, mat='accent')
    for y in (-1.0, 1.0):                                                                # bucket elevator legs
        m.box((0.9, 0.9, hh + 3), at=(hx + 6.0, y * 1.0, Z0), origin='b', mat='metal')
        m.box((1.2, 1.2, 1.4), at=(hx + 6.0, y * 1.0, hh + 2.4), origin='b', mat='accent')
        _run(m, [(hx + 6.0, y, hh + 2.6), (hx + 3.2, y, hh + 1.2)], 0.35)
    m.box((3, 4, 1.6), at=(hx + 6.4, 0, Z0), origin='b', mat='trim')
    b.commit("silos", m)
    lad = ladder(height=round(H - Z0, 1))
    for i in range(n):
        b.add(lad, at=(ox + (i + 0.5) * p + 2.6, 6.1 + sqrt(R * R - 2.6 ** 2) + 0.1, Z0), rot=(0, 0, 60), name=f"lad{i}")
    k = b.buf()
    _lamp(b, k, "bay", (hx, 5.2, 7.2), yaw=90, pitch=-65)
    _lamp(b, k, "bay2", (hx, -5.2, 7.2), yaw=-90, pitch=-65)
    _lamp(b, k, "yard", (ox - 1.0, 11.5, 7), yaw=-40, post=True)
    b.commit("lamps", k)


@part("Energy.CementSilos", show=[{}])
def energy_cement_silos(b, height=38.0):
    """Pair of tall concrete silos on a pier frame with a truck lane under each (along X), a head-house bridging the
    tops with dust filters, and a lift and stair tower between them.  Extent: 18 x 36, height ~45."""
    H, R, py = float(height), 6.4, 8.6
    m = b.buf()
    _apron(m, 19, 34)
    zs = 7.4
    for s in (-1, 1):
        y = s * py
        for dx in (-1, 1):
            for dy in (-1, 1):
                m.box((2.0, 1.6, zs - Z0), at=(dx * 5.2, y + dy * 5.2, Z0), origin='b', mat='concrete')
        m.box((14, 14, 1.2), at=(0, y, zs), origin='b', mat='concrete')
        m.lathe([(R, zs + 1.2), (R, H - 7)], axis='Z', at=(0, y, 0), segs=28, mat='body', caps=False)
        m.lathe([(R, H - 7), (R, H - 3)], axis='Z', at=(0, y, 0), segs=28, mat='trim', caps=False)
        m.lathe([(R, H - 3), (R, H), (0, H)], axis='Z', at=(0, y, 0), segs=28, mat='body', caps=False)
        for i in range(1, 6):
            m.cyl(R + 0.05, 0.15, axis='Z', at=(0, y, zs + 1.2 + (H - 9 - zs) * i / 6), segs=28, mat='concrete')
        for dx in (-2.8, 2.8):
            m.lathe([(1.6, zs), (0.4, zs - 1.7), (0.3, zs - 2.2), (0, zs - 2.2)], axis='Z', at=(dx, y, 0), segs=12, mat='accent')
        m.handrail([_pol(R - 0.1, 360 * i / 20, H, (0, y)) for i in range(21)], post_every=3)
        m.box((2.4, 2.4, 3.2), at=(-3.2, y + s * 1.5, H), origin='b', mat='white')         # dust filter
        m.box((2.0, 2.0, 0.6), at=(-3.2, y + s * 1.5, H + 3.2), origin='b', mat='metal', taper=(.5, .5))
        m.box((0.3, 3.2, 1.4), at=(7.05, y, zs - 0.1), origin='b', mat='accent')            # clearance board
        for k in range(4):
            m.box((0.34, 0.4, 1.42), at=(7.05, y - 1.2 + 0.8 * k, zs - 0.11), rot=(0, 0, 0), origin='b', mat='dark')
    m.box((5.5, 2 * py + 5, 4), at=(1.8, 0, H + 0.6), origin='b', mat='body')
    m.box((6.1, 2 * py + 5.6, 0.35), at=(1.8, 0, H + 4.6), origin='b', mat='roof')
    m.box((5.56, 2 * py + 5.06, 0.5), at=(1.8, 0, H + 0.7), origin='b', mat='trim')
    _windows(m, -py - 1.5, py + 1.5, 4.55, H + 2.1, 1.3, 10, gap=0.6, axis='Y')
    _windows(m, -py - 1.5, py + 1.5, -0.95, H + 2.1, 1.3, 10, -1, gap=0.6, axis='Y')
    # elevator tower at the notch between the silos (+X side), stair at the back
    m.box((3.6, 3.4, H + 6 - Z0), at=(5.6, 0, Z0), origin='b', mat='body')
    m.box((4.0, 3.8, 0.35), at=(5.6, 0, H + 6), origin='b', mat='roof')
    for z in range(5, int(H), 5):
        m.box((0.08, 1.4, 2.0), at=(7.44, 0, z), origin='b', mat='glass')
    _door(m, 7.4, 0, w=1.6, h=2.6, axis='Y')
    _stair_tower(m, -8.0, -2.2, H, yaw=90, run=4.4, rise=3.8)
    n = int(round((H - Z0) / 3.8))
    ye = -2.2 + (5.0 if n % 2 else -0.6)
    m.box((8.5, 1.2, 0.12), at=(-4.6, ye, H - 0.06), mat='metal')
    for s in (-1, 1):
        m.handrail([(-7.4, ye + s * 0.55, H), (-1.0, ye + s * 0.55, H)])
        _run(m, [(-7.0, s * 14.2, Z0), (-7.0, s * 14.2, H + 1), (-3.2, s * (py + 1.5), H + 1)], 0.16)   # tanker fill lines
    b.commit("silos", m)
    k = b.buf()
    for s in (-1, 1):
        _lamp(b, k, f"lane{s}", (7.3, s * (py - 2.6), zs + 0.8), yaw=0, pitch=-60)
    _lamp(b, k, "door", (7.6, 0, 3.4), kind='wall')
    b.commit("lamps", k)


# ------------------------------------------------------------------------------------------------ iron
@part("Energy.BlastFurnace", show=[{}])
def energy_blast_furnace(b):
    """Blast furnace plant: furnace in its railed steel tower with uptakes and downcomer to the dust catcher (+X), three
    domed hot stoves with their chimney (+Y), cast house with a glowing iron runner (-Y) and the skip incline that climbs
    from the stock house (-X) to the furnace top.  Extent: 86 x 62, 58 high.
    Rig: skip, skip2 (forward, metres up the incline; they counterbalance: skip + skip2 = 56.3), smoke (stove chimney 1.5), smoke2 (cast house vent 0.5), flame."""
    m = b.buf()
    _apron(m, 86, 62, -6, -1)
    fx = 0.0
    # furnace
    m.box((15, 15, 2.5), at=(fx, 0, Z0), origin='b', mat='concrete')
    m.lathe([(5.2, 2.6), (5.2, 9), (4.9, 9.6), (5.7, 14), (5.7, 16), (3.7, 32), (3.7, 34), (2.0, 36.5), (2.0, 39), (0, 39)], axis='Z',
            at=(fx, 0, 0), segs=24, mat='body')
    m.lathe([(7.0, 0), (7.45, .45), (7.0, .9), (6.55, .45), (7.0, 0)], axis='Z', at=(fx, 0, 11.6), segs=24, mat='metal', caps=False)   # bustle
    for i in range(12):
        m.tube(_pol(6.8, 30 * i, 11.8, (fx, 0)), _pol(5.0, 30 * i, 10.4, (fx, 0)), 0.22, segs=6)
    for z in (18, 21, 24, 27, 30):
        m.cyl(5.7 - 2 * (z - 16) / 16 + 0.12, 0.35, axis='Z', at=(fx, 0, z), segs=24, mat='metal')
    T = 7.4
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.beam((fx + sx * T, sy * T, 2.6), (fx + sx * T, sy * T, 44), 0.8, mat='trim', up=(1, 0, 0))
    levels = (17, 23.5, 30, 37, 44)
    for z in levels:
        for s in (-1, 1):
            m.beam((fx - T, s * T, z - .45), (fx + T, s * T, z - .45), 0.5, 0.8, mat='trim')
            if z == 44 and s < 0:                                                     # the incline comes through here
                for k in (-1, 1):
                    m.beam((fx - T, k * 2.9, z - .45), (fx - T, k * T, z - .45), 0.5, 0.78, mat='trim')
            else:
                m.beam((fx + s * T, -T, z - .45), (fx + s * T, T, z - .45), 0.5, 0.78, mat='trim')
        ri = 5.8 if z < 25 else (4.4 if z < 40 else 2.9)
        o = T + 1.0
        for s in (-1, 1):                                                             # deck round the shaft
            m.box((2 * o, o - ri, 0.12), at=(fx, s * (o + ri) / 2, z), mat='metal')
            if z != 44:
                m.box((o - ri, 2 * ri, 0.12), at=(fx + s * (o + ri) / 2, 0, z), mat='metal')
        q = [(fx - o, -o), (fx + o, -o), (fx + o, o), (fx - o, o)]
        q += q[:1]
        if z == 44:
            m.box((o - ri, 2 * ri, 0.12), at=(fx + (o + ri) / 2, 0, z), mat='metal')
            q = [(fx - 4, -2.9), (fx - o, -2.9), *q[:4], (fx - o, 2.9), (fx - 4, 2.9)]
        m.handrail([(*c, z + 0.06) for c in q], post_every=3)
    for za, zb in zip((2.6, *levels[:-1]), levels):
        if za > 3:
            for s in (-1, 1):
                if s > 0 or zb < 44:
                    m.beam((fx + s * T, -T, za), (fx + s * T, T, zb - 0.8), 0.35, mat='trim')
                m.beam((fx - T, s * T, zb - 0.8), (fx + T, s * T, za), 0.35, mat='trim')
    # top gear: hopper, uptakes, bleeders, downcomer
    m.lathe([(1.4, 39), (2.4, 42), (2.4, 46), (1.6, 47.5), (0, 47.5)], axis='Z', at=(fx, 0, 0), segs=16, mat='body')
    for a in (45, 135, 225, 315):
        p = _pol(3.0, a, 34.5, (fx, 0)); q = _pol(5.0, a, 38, (fx, 0))
        _run(m, [p, q, (*q[:2], 49.5), (fx + (2.2 if cos(radians(a)) > 0 else -2.2), q[1], 52.5)], 0.75, mat='metal', segs=10)
    for s in (-1, 1):
        _run(m, [(fx - 3, s * 3.54, 52.5), (fx + 3.5, s * 3.54, 52.5), (fx + 7, 0, 52.5)], 1.0, mat='metal', segs=12)
        m.cyl(0.4, 4.5, axis='Z', at=(fx - 2.2, s * 3.54, 55), segs=8, mat='red')
        m.cyl(0.7, 0.7, axis='Z', at=(fx - 2.2, s * 3.54, 57.4), segs=8, mat='red')
    _point(b, "flame", (fx - 2.2, 3.54, 57.9))
    b.light("flame", "flare", at=(fx - 2.2, 3.54, 58.8), range=45, cd=30000)
    dx = 24.0
    _run(m, [(fx + 6, 0, 52.5), (fx + 9, 0, 52), (dx, 0, 30), (dx, 0, 25)], 1.4, mat='body', segs=14)
    # dust catcher
    m.lathe([(0.5, 6.5), (4.6, 13), (4.6, 22), (1.6, 27), (1.6, 28)], axis='Z', at=(dx, 0, 0), segs=20, mat='body', caps=False)
    for z in (13.2, 21.8):
        m.cyl(4.72, 0.4, axis='Z', at=(dx, 0, z), segs=20, mat='metal')
    for a in (45, 135, 225, 315):
        m.beam(_pol(4.9, a, Z0, (dx, 0)), _pol(4.7, a, 14.5, (dx, 0)), 0.7, mat='trim', up=(1, 0, 0))
        m.beam(_pol(4.9, a, 1, (dx, 0)), _pol(4.8, a + 90, 12, (dx, 0)), 0.25, mat='trim')
    _sector(m, 4.6, 5.9, 19, 0, 360, (dx, 0))
    m.cyl(0.6, 2.0, axis='Z', at=(dx, 0, 5.6), segs=10, mat='dark')
    _run(m, [(dx, 4.5, 19.8), (dx, 9, 19.8), (dx, 9, 7), (dx + 9, 9, 7), (dx + 9, 9, Z0)], 1.0, mat='metal', segs=12)
    # hot stoves and chimney
    sy = 19.0
    sxs = (-14.5, -4.0, 6.5)
    for i, x in enumerate(sxs):
        m.cyl(4.6, 1.0, axis='Z', at=(x, sy, Z0 + 0.5), segs=22, mat='concrete')
        R = 4.0
        m.lathe([(R, 1.1), (R, 30), (R + 0.6, 31.5), (R + 0.6, 33)] + [((R + .6) * cos(radians(a)), 33 + (R + .4) * sin(radians(a))) for a in (25, 50, 72)] + [(0, 33 + R + .4)],
                axis='Z', at=(x, sy, 0), segs=22, mat='body', caps=False)
        m.lathe([(R + 0.05, 26), (R + 0.05, 29)], axis='Z', at=(x, sy, 0), segs=22, mat='trim', caps=False)
        for z in (6, 11, 16, 21):
            m.cyl(R + 0.08, 0.25, axis='Z', at=(x, sy, z), segs=22, mat='metal')
        _run(m, [(x, sy - R + 0.3, 13.5), (x, sy - R - 3.0, 13.5)], 0.7, mat='metal', segs=10)
        m.box((2.0, 1.2, 2.2), at=(x, sy - R - 0.9, 12.4), origin='b', mat='red')
        _run(m, [(x, sy + R - .3, 3), (x, sy + R + 2.0, 3)], 0.9, mat='metal', segs=10)
        if i:
            m.box((3.6, 1.4, 0.12), at=((x + sxs[i - 1]) / 2, sy, 33), mat='metal')
            for s in (-1, 1):
                m.handrail([(sxs[i - 1] + 3.8, sy + s * .65, 33.06), (x - 3.8, sy + s * .65, 33.06)])
    _run(m, [(sxs[0] - 2, sy - 7.0, 13.5), (9.2, sy - 7.0, 13.5), (9.2, 4, 12.1), (6, 2.5, 12.1)], 1.0, mat='metal', segs=12)     # hot blast main
    _run(m, [(sxs[0] - 4.5, sy + 6.0, 3), (18, sy + 6.0, 3)], 1.2, mat='metal', segs=12)
    m.box((5, 5, 2), at=(19, sy + 5, Z0), origin='b', mat='concrete')
    m.lathe([(2.2, 2), (1.5, 46), (1.2, 46), (1.2, 45)], axis='Z', at=(19, sy + 5, 0), segs=16, mat='white', caps=False)
    for z in (36, 41):
        r = 2.2 - .7 * (z - 2) / 44
        m.lathe([(r + .03, z), (r - .01, z + 2.5)], axis='Z', at=(19, sy + 5, 0), segs=16, mat='red', caps=False)
    _point(b, "smoke", (19, sy + 5, 46), rate=1.5)
    # cast house
    cy, cw, cl, ce = -19.5, 22.0, 34.0, 15.0
    y0, y1 = cy - 9.5, -8.6
    ym, D = (y0 + y1) / 2, y1 - y0
    m.box((cl, D, 4.4), at=(fx, ym, Z0), origin='b', mat='concrete')
    m.box((0.4, D, ce - 4.5), at=(fx - cl / 2 + .2, ym, 4.5), origin='b', mat='body')
    m.box((cl, 0.4, ce - 4.5), at=(fx, y0 + .2, 4.5), origin='b', mat='body')
    for y in (y0 + .4, ym, y1 - .4):
        m.beam((fx + cl / 2 - .4, y, 4.5), (fx + cl / 2 - .4, y, ce), 0.7, mat='trim', up=(1, 0, 0))
    m.box((0.4, D, 4), at=(fx + cl / 2 - .2, ym, ce - 4), origin='b', mat='body')
    m.box((cl, 0.4, 3), at=(fx, y1 - .2, ce - 3), origin='b', mat='body')
    m.extrude([(y0 - .6, ce), (y1 + .3, ce), (ym, ce + 4.2)], cl + 1.2, plane='YZ', at=(fx, 0, 0), mat='roof')
    m.box((cl * .8, 4.0, 2.6), at=(fx, ym, ce + 3), origin='b', mat='body')
    m.extrude([(-2.5, 0), (2.5, 0), (0, 1.0)], cl * .8 + .6, plane='YZ', at=(fx, ym, ce + 5.6), mat='roof')
    for s in (-1, 1):
        _louvres(m, fx - cl * .4 + .4, fx + cl * .4 - .4, ym + s * 2.0, ce + 3.9, ce + 5.4, 3, s, 'white')
    _windows(m, fx - cl / 2 + 1, fx + cl / 2 - 1, y0, 10.4, 2.4, 9, -1, gap=0.7)
    m.box((cl + .1, 0.5, 0.8), at=(fx, y0 + .2, 8.2), origin='b', mat='trim')
    _point(b, "smoke2", (fx, ym, ce + 6.6), rate=0.5)
    # iron runner across the floor, over the edge into a ladle car
    m.box((1.0, 13.5, 0.12), at=(fx + 2, -14.0, 4.6), mat='lens')
    m.box((15.5, 1.0, 0.12), at=(fx + 10.3, -20.2, 4.602), mat='lens')
    for s in (-1, 1):
        m.box((15.5, 0.4, 0.4), at=(fx + 10.3, -20.2 + s * .75, 4.7), mat='concrete')
        m.box((0.4, 13, 0.4), at=(fx + 2 + s * .75, -13.8, 4.7), mat='concrete')
    m.box((0.5, 0.9, 2.2), at=(fx + 18.2, -20.2, 2.5), origin='b', mat='lens')
    m.box((6.5, 2.4, 0.6), at=(fx + 21, -20.2, .75), origin='b', mat='metal')
    for x in (19, 23):
        m.cyl(0.45, 1.9, axis='Y', at=(fx + x, -20.2, .6), segs=10, mat='metal')
    m.lathe([(1.0, 1.5), (1.7, 2.0), (1.85, 3.9), (1.6, 3.9), (1.6, 3.5), (0, 3.5)], axis='Z', at=(fx + 19.6, -20.2, 0), segs=14, mat='trim')
    m.cyl(1.55, 0.1, axis='Z', at=(fx + 19.6, -20.2, 3.56), segs=14, mat='lens')
    b.light("iron", "flare", at=(fx + 17.6, -20.2, 6.2), range=22, cd=7000)
    b.light("iron2", "flare", at=(fx + 6, -17, 7.5), range=20, cd=6000)
    # stock house and skip incline
    sx = -40.0
    m.box((12, 20, 9), at=(sx, 0, Z0), origin='b', mat='body')
    m.extrude([(-10.5, 9.1), (10.5, 9.1), (0, 12.4)], 12.8, plane='YZ', at=(sx, 0, 0), mat='roof')
    m.box((12.1, 20.1, 0.9), at=(sx, 0, 6.8), origin='b', mat='trim')
    _windows(m, -9, 9, sx - 6, 3, 2, 6, -1, gap=0.9, axis='Y')
    for s in (-1, 1):
        m.box((5, .12, 5), at=(sx, s * 10.05, Z0), origin='b', mat='white')
    p0, p1 = Vector((sx + 5.5, 0, 4.0)), Vector((fx - 3.0, 0, 49.5))
    ang = degrees(atan2(p1.z - p0.z, p1.x - p0.x))
    Ls = (p1 - p0).length
    m.truss(p0, p1, 4.4, 2.6, chord=0.4, brace=0.2, mat='trim', bays=20, deck=True)
    up = Vector((-sin(radians(ang)), 0, cos(radians(ang))))
    for y in (-1.6, -.5, .5, 1.6):
        m.beam(p0 + up * 1.5 + Vector((0, y, 0)), p1 + up * 1.5 + Vector((0, y, 0)), 0.16, mat='metal', up=up)
    d = (p1 - p0).normalized()
    for t, w in ((0.36, 5), (0.7, 7)):
        c = p0 + d * (Ls * t) - up * 1.4
        for s in (-1, 1):
            m.beam((c.x, s * w / 2, Z0), (c.x, s * 2.0, c.z), 0.6, mat='trim', up=(1, 0, 0))
            m.box((1.6, 1.6, 0.7), at=(c.x, s * w / 2, Z0), origin='b', mat='concrete')
        m.beam((c.x, -w / 2 * .85, c.z * .4), (c.x, w / 2 * .85, c.z * .4), 0.35, mat='trim')
        m.beam((c.x, -w / 2 * .85, c.z * .4), (c.x, 2.0, c.z), 0.25, mat='trim', up=(1, 0, 0))
    m.box((4.4, 5.6, 0.3), at=(fx - 3.2, 0, 47.6), mat='metal')
    for y in (-2.6, 2.6):                                                               # head sheaves
        m.beam((fx - 4.6, y, 44), (fx - 4.6, y, 51.5), 0.4, mat='trim', up=(1, 0, 0))
    m.beam((fx - 4.6, -2.8, 51.4), (fx - 4.6, 2.8, 51.4), 0.4, mat='trim')
    m.cyl(0.9, 0.3, axis='Y', at=(fx - 4.6, -1.05, 51.2), segs=14, mat='accent')
    m.cyl(0.9, 0.3, axis='Y', at=(fx - 4.6, 1.05, 51.2), segs=14, mat='accent')
    k = b.buf()
    k.box((3.4, 1.5, 0.3), at=(0, 0, 0.45), mat='metal')
    k.extrude([(-1.9, .6), (1.5, .6), (1.9, 2.3), (-1.9, 2.3)], 1.6, plane='XZ', mat='accent')
    k.box((3.3, 1.35, 0.3), at=(0.05, 0, 2.3), mat='dark')
    for x in (-1.1, 1.1):
        k.cyl(0.3, 1.5, axis='Y', at=(x, 0, 0.3), segs=8, mat='metal')
    inc = b.rig(b.empty("incline", at=p0 + up * 1.58, rot=(0, -ang, 0)), name="incline")
    for nm, y, v in (("skip", 1.05, 14.0), ("skip2", -1.05, round(Ls - 13.0, 1))):
        b.commit(nm, k, parent=b.joint(nm, "forward", at=(v, y, 0), parent=inc, min=8, max=round(Ls - 7, 1), rate=3))
    _stair_tower(m, 11.0, -3.0, 44, yaw=90, run=4.6, rise=4.2)
    for z in (17, 23.5, 30, 37, 44):
        m.box((2.0, 1.1, 0.1), at=(9.4, -2.6, z + 0.02), mat='metal')
    _lamp(b, m, "tower", (-8.2, -8.4, 29.2), yaw=225, pitch=-55, range=40, cd=16000)
    _lamp(b, m, "tower2", (8.2, 8.4, 29.2), yaw=60, pitch=-55, range=40, cd=16000)
    _lamp(b, m, "tower3", (8.4, 0, 43.2), yaw=0, pitch=-40, range=34)
    _lamp(b, m, "stock", (-33.8, 6, 8.2), yaw=0, pitch=-60)
    b.commit("furnace", m)
    _shift(b, 6, 1)


# ------------------------------------------------------------------------------------------------ power
def _chimney(b, m, x, y, H, R0, R1, z0=Z0, name='smoke', rate=2.0, bands=5):
    """Tapered stack with red and white bands near the top, two railed platforms and warning lights."""
    def r(z):
        return R0 + (R1 - R0) * z / H
    zb = 0.66 * H
    m.cyl(R0 + 1.2, 1.0, axis='Z', at=(x, y, z0 + .5), segs=20, mat='concrete')
    m.lathe([(R0, z0 + 1), (r(zb), zb)], axis='Z', at=(x, y, 0), segs=20, mat='body', caps=False)
    h = (H - zb) / bands
    for i in range(bands):
        m.lathe([(r(zb + i * h), zb + i * h), (r(zb + i * h + h), zb + i * h + h)], axis='Z', at=(x, y, 0), segs=20,
                mat='red' if i % 2 == 0 else 'white', caps=False)
    m.lathe([(R1, H), (R1 - .4, H), (R1 - .4, H - 2.5), (0, H - 2.5)], axis='Z', at=(x, y, 0), segs=20, mat='concrete', caps=False)
    for zf in (0.5, 0.955):
        z = zf * H
        _sector(m, r(z) - .1, r(z) + 1.3, z, 0, 360, (x, y), post=3)
        for i in range(3):
            m.box((0.5, 0.5, 0.6), at=_pol(r(z) + 1.2, 30 + 120 * i, z + 1.1, (x, y)), origin='b', mat='beacon')
    _point(b, name, (x, y, H), rate=rate)
    return r


@part("Energy.Chimney", show=[{}])
def energy_chimney(b, height=100.0):
    """Tall free-standing chimney with aircraft-warning bands and platforms.  Extent: radius ~0.07 height.
    Rig: smoke (rate 2)."""
    H = float(height)
    m = b.buf()
    _disc(m, 0.036 * H + 3)
    r = _chimney(b, m, 0, 0, H, 0.036 * H, 0.021 * H)
    _door(m, 0.036 * H + 0.0, 0, w=1.2, h=2.4, axis='Y', z=1.15)
    b.commit("stack", m)
    a = degrees(atan2(0.015 * H, H))
    b.add(ladder(height=round(0.5 * H - 1.2, 1)), at=(0, r(1.2), 1.15), rot=(a, 0, 90), name="lad1")
    b.add(ladder(height=round(0.455 * H, 1)), at=(0, r(H * .5), H * .5), rot=(a, 0, 90), name="lad2")
    b.light("up", "flood", at=_pol(0.036 * H + 2.6, 45, 1.0), pitch=78, yaw=225, range=45)
    b.light("up2", "flood", at=_pol(0.036 * H + 2.6, 225, 1.0), pitch=78, yaw=45, range=45)


@part("Energy.BoilerHouse", show=[{}])
def energy_boiler_house(b):
    """Coal-fired generating unit: clad boiler house (+X end) with taller bunker bay, an inclined coal conveyor along the -Y side,
    flue ducts to twin precipitators on legs, induced-draught fans and a banded 95 m chimney (-X end).  Extent: 103 x 44.
    Rig: smoke (chimney, rate 2)."""
    m = b.buf()
    _apron(m, 103, 46, 1.5, -.6)
    # boiler house
    bx, bl, bw, bh = 26.0, 30.0, 36.0, 52.0
    m.box((bl, bw, bh), at=(bx, 0, Z0), origin='b', mat='body')
    m.box((bl + .15, bw + .15, 5.0), at=(bx, 0, Z0), origin='b', mat='trim')
    m.box((bl + .3, bw + .3, 1.6), at=(bx, 0, bh - 5), origin='b', mat='white')
    m.box((bl + .6, bw + .6, 0.8), at=(bx, 0, bh + Z0), origin='b', mat='roof')
    for s in (-1, 1):                                                                    # tall windows
        for i in range(4):
            x = bx - 10.5 + 7 * i
            m.box((3.4, .1, 30), at=(x, s * (bw / 2 + .05), 9), origin='b', mat='glass')
            for z in (14, 19, 24, 29, 34):
                m.box((3.5, .2, .35), at=(x, s * (bw / 2 + .06), z), mat='white')
            m.box((.25, .2, 30), at=(x, s * (bw / 2 + .06), 9), origin='b', mat='white')
        _louvres(m, bx - 12, bx + 12, s * (bw / 2 + .05), 42, 45.5, 5, s, 'metal')
    # bunker bay in front, coal gallery out of its side
    kx = bx + bl / 2 + 4.5
    m.box((9, bw, 60), at=(kx, 0, Z0), origin='b', mat='body')
    m.box((9.15, bw + .15, 5.0), at=(kx, 0, Z0), origin='b', mat='trim')
    m.box((9.6, bw + .6, .8), at=(kx, 0, 60 + Z0), origin='b', mat='roof')
    m.box((9.3, bw + .3, 1.6), at=(kx, 0, 54), origin='b', mat='white')
    _windows(m, -16, 16, kx + 4.5, 56.4, 2.0, 12, gap=.8, axis='Y')
    for i in range(5):
        y = -13 + 6.5 * i
        m.box((.1, 3.2, 40), at=(kx + 4.55, y, 9), origin='b', mat='glass')
        for z in (14, 19, 24, 29, 34, 39, 44):
            m.box((.2, 3.3, .35), at=(kx + 4.56, y, z), mat='white')
    _door(m, kx + 4.55, 0, w=5, h=5.4, axis='Y', mat='white')
    _door(m, kx + 4.55, 9, w=1.2, h=2.4, axis='Y', mat='white')
    for s in (-1, 1):                                                                     # pale corner strips, cladding ribs
        for x, h in ((bx - bl / 2, bh), (kx - 4.5, bh), (kx + 4.5, 60)):
            m.box((1.4, .5, h - 5), at=(x + (.65 if x < bx else -.65), s * (bw / 2 - .1), 5.1), origin='b', mat='white')
        m.box((.5, 1.4, 55), at=(kx + 4.4, s * (bw / 2 - .65), 5.1), origin='b', mat='white')
        for i in range(3):
            m.box((.35, .4, 36), at=(bx - 7 + 7 * i, s * (bw / 2 + .02), 5.1), origin='b', mat='white')
    for i in range(4):
        m.box((.4, .35, 48), at=(kx + 4.52, -9.75 + 6.5 * i, 5.1), origin='b', mat='white')
    # coal conveyor: gallery up from the transfer house at the -X end into the bunker bay
    yg = -bw / 2 - 2.2
    g0, g1 = Vector((-45.0, yg, 7.5)), Vector((kx, yg, 50.0))
    gd = (g1 - g0).normalized()
    gu = Vector((-gd.z, 0, gd.x))
    m.beam(g0, g1, 3.2, 3.0, mat='trim')
    m.beam(g0 + gu * 1.6, g1 + gu * 1.6, 3.7, .25, mat='roof')
    for s in (-1, 1):
        m.beam(g0 + Vector((0, s * 1.62, 0)) + gu * .4, g1 + Vector((0, s * 1.62, 0)) + gu * .4, .06, .8, mat='glass')
    for f in (.2, .4, .6):
        c = g0.lerp(g1, f)
        m.truss((c.x, yg, Z0), (c.x, yg, c.z - 1.6), 2.4, 2.0, 2.4, 1.2, chord=.32, brace=.16, mat='white', up=(1, 0, 0), bays=max(2, int(c.z / 4)))
        m.box((3.0, 3.0, .5), at=(c.x, yg, Z0), origin='b', mat='concrete')
    m.box((9.0, 4.4, 5.6), at=(kx - .5, yg, 47.4), origin='b', mat='body')
    m.box((9.4, 4.8, .5), at=(kx - .5, yg, 53.0), origin='b', mat='roof')
    m.box((6.5, 4.6, 10.0), at=(-46.2, yg + .1, Z0), origin='b', mat='body')
    m.box((6.6, 4.7, 1.0), at=(-46.2, yg + .1, 1.2), origin='b', mat='trim')
    m.box((7.0, 5.1, .5), at=(-46.2, yg + .1, 10.15), origin='b', mat='roof')
    _door(m, -46.2, yg + 2.4, w=1.4, h=2.4, mat='white')
    _windows(m, -49, -43.6, yg + 2.4, 5.5, 1.4, 3)
    m.box((bl * .6, 6, 4), at=(bx - 1, 0, bh + .9), origin='b', mat='body')                   # roof monitor and vents
    m.box((bl * .6 + .5, 6.5, .4), at=(bx - 1, 0, bh + 4.9), origin='b', mat='roof')
    for s in (-1, 1):
        _louvres(m, bx - 9, bx + 7, s * 3.02, bh + 1.8, bh + 4.4, 4, s, 'white')
        for i in range(3):
            m.cyl(.9, 1.6, axis='Z', at=(bx - 9 + 7 * i, s * 11, bh + 1.6), segs=12, mat='metal')
            m.cyl(1.2, .4, axis='Z', at=(bx - 9 + 7 * i, s * 11, bh + 2.6), segs=12, mat='metal')
    c = [(bx - 14.8, -17.8), (bx + 14.4, -17.8), (bx + 14.4, 17.8), (bx - 14.8, 17.8)]
    m.handrail([(*p, bh + .95) for p in c + c[:1]], post_every=4)
    # flues, precipitators
    px, pl = -9.0, 20.0
    for s in (-1, 1):
        y = s * 9.0
        m.extrude([(11.2, 30), (11.2, 37), (6.5, 37), (.8, 26.3), (.8, 14), (3.4, 16), (7.2, 30)], 7, at=(0, y, 0), mat='metal')
        for dx in (-9, -3, 3, 9):
            for dy in (-6, 6):
                m.beam((px + dx, y + dy, Z0), (px + dx, y + dy, 13), .5, mat='trim', up=(1, 0, 0))
                m.box((1.1, 1.1, .4), at=(px + dx, y + dy, Z0), origin='b', mat='concrete')
        for dy in (-6, 6):
            m.beam((px - 9, y + dy, 1), (px - 3, y + dy, 9.5), .22, mat='trim')
            m.beam((px + 3, y + dy, 9.5), (px + 9, y + dy, 1), .22, mat='trim')
            m.beam((px - 9.3, y + dy, 9.7), (px + 9.3, y + dy, 9.7), .4, mat='trim')
        for i in range(3):
            m.box((1.0, 1.0, 4.4), at=(px - 6.6 + 6.6 * i, y, 8.6), origin='b', mat='metal', taper=(6.4, 12.4))
        m.box((pl, 13, 13.5), at=(px, y, 13), origin='b', mat='body')
        for i in range(6):
            m.box((.35, 13.4, 13.5), at=(px - 10 + 4 * i, y, 13), origin='b', mat='white')
        m.box((pl + .8, 13.8, .4), at=(px, y, 26.5), origin='b', mat='roof')
        c = [(px - 10.2, y - 6.7), (px + 10.2, y - 6.7), (px + 10.2, y + 6.7), (px - 10.2, y + 6.7)]
        m.handrail([(*p, 26.9) for p in c + c[:1]], post_every=3.4)
        for i in range(4):
            m.box((1.6, 1.6, 1.5), at=(px - 7.5 + 5 * i, y, 26.9), origin='b', mat='trim')
        # outlet duct down to the fan, into the chimney
        m.extrude([(px - 10, 24), (px - 13, 22), (px - 13, 5.5), (px - 16.5, 5.5), (px - 16.5, 22.5), (px - 15, 26), (px - 10, 26)], 5, at=(0, y, 0), mat='metal')
        m.cyl(2.8, 3.0, axis='Y', at=(px - 14.8, y, 3.4), segs=16, mat='trim')
        m.box((2.4, 3.0, 2.2), at=(px - 14.8, y + s * 3.6, Z0), origin='b', mat='body')
    m.box((4.2, 18, 5.0), at=(px - 19.5, 0, 5.4), origin='b', mat='metal')
    for s in (-1, 1):
        m.box((3, 3, 5.3), at=(px - 19.5, s * 7, Z0), origin='b', mat='concrete')
        m.beam((px - 16, s * 9, 7.6), (px - 19, s * 7.4, 7.6), 3.2, 3.4, mat='metal')
    _chimney(b, m, -39.5, 0, 95, 5.0, 2.9)
    m.beam((-34, 0, 7.9), (px - 19, 0, 7.9), 4.4, 4.6, mat='metal')
    _stair_tower(m, px - 2.4, 17.4, 26.9, yaw=0, run=4.8, rise=3.9)
    # lamps
    _lamp(b, m, "door", (kx + 4.8, 0, 6.6), kind='flood', pitch=-60)
    _lamp(b, m, "side", (bx, bw / 2 + .3, 7), yaw=90, pitch=-55)
    _lamp(b, m, "side2", (bx, -bw / 2 - .3, 7), yaw=-90, pitch=-55)
    _lamp(b, m, "prec", (px, 0, 12.4), yaw=180, pitch=-60)
    _lamp(b, m, "stack", (-31.5, -12, 9), yaw=130, pitch=-20, post=True, range=38)
    b.commit("unit", m)
    _shift(b, -1.5)


@part("Energy.TurbineHall", show=[{}])
def energy_turbine_hall(b, length=70.0):
    """Power station machine hall along X: ribbed walls with two bands of glazing, shallow vaulted roof with ridge vents,
    crane-high doors at +X, a lower control and heater bay along the +Y side.  Extent: length+4 x 41, 27 high."""
    L, W, H = float(length), 28.0, 21.0
    y0 = -5.0
    m = b.buf()
    _apron(m, L + 5, 42)
    m.box((L, W, H), at=(0, y0, Z0), origin='b', mat='body')
    m.box((L + .16, W + .16, 1.4), at=(0, y0, Z0), origin='b', mat='concrete')
    arc = [(W / 2 + .7, 0)] + [((W / 2 + .7) * cos(radians(a)), 4.2 * sin(radians(a))) for a in (25, 50, 70, 90, 110, 130, 155)] + [(-W / 2 - .7, 0)]
    m.extrude(arc, L + 1.2, plane='YZ', at=(0, y0, H + Z0), mat='roof')
    n = int(round(L / 7))
    p = L / n
    for i in range(n + 1):
        x = -L / 2 + i * p
        for s in (-1, 1):
            m.box((.6, .5, H), at=(x + (-.3 if i == n else .3 if i == 0 else 0), y0 + s * (W / 2 + .2), Z0), origin='b', mat='white')
    ya = y0 + W / 2
    for i in range(n):
        x = -L / 2 + (i + .5) * p
        for s in (-1, 1):
            m.box((p - 1.2, .12, 4.0), at=(x, y0 + s * (W / 2 + .05), 15), origin='b', mat='glass')
            for k in (-1, 0, 1):
                m.box((.15, .2, 4.0), at=(x + k * (p - 1.2) / 3.4, y0 + s * (W / 2 + .08), 15), origin='b', mat='white')
        m.box((p - 1.2, .12, 7.0), at=(x, y0 - W / 2 - .05, 4), origin='b', mat='glass')
        for k in (-1, 0, 1):
            m.box((.15, .2, 7.0), at=(x + k * (p - 1.2) / 3.4, y0 - W / 2 - .08, 4), origin='b', mat='white')
        m.box((p - 1.2, .2, .2), at=(x, y0 - W / 2 - .08, 7.6), mat='white')
        if i % 2 == 0:
            m.box((p * .8, 3.4, 1.7), at=(x, y0, H + 4.0), origin='b', mat='white')
            m.box((p * .8 + .4, 4.0, .3), at=(x, y0, H + 5.7), origin='b', mat='roof')
        for s in (-1, 1):                                                   # rooflights on the two upper slopes
            for u, v in ((25, 50), (50, 70)):
                e = [((W / 2 + .7) * cos(radians(a)) * s, 4.2 * sin(radians(a))) for a in (u, v)]
                q = [(e[0][0] + (e[1][0] - e[0][0]) * f, e[0][1] + (e[1][1] - e[0][1]) * f) for f in (.15, .85)]
                m.extrude([q[0], q[1], (q[1][0], q[1][1] + .12), (q[0][0], q[0][1] + .12)], p * .45, plane='YZ', at=(x, y0, H + Z0), mat='glass')
    for s in (-1, 1):
        m.box((L + .1, .3, 1.0), at=(0, y0 + s * (W / 2 + .06), 12.6), origin='b', mat='trim')
    # gable: door and window
    for s in (-1, 1):
        x = s * L / 2
        m.box((.3, W + .1, 1.0), at=(x + s * .02, y0, 12.6), origin='b', mat='trim')
        _windows(m, y0 - 11, y0 + 11, x, 15, 4.0, 6, s, gap=.4, axis='Y')
    m.box((.2, 7.5, 9.0), at=(L / 2 + .1, y0 - 2, Z0), origin='b', mat='trim')
    for k in range(6):
        m.box((.3, 7.5, .2), at=(L / 2 + .1, y0 - 2, 1.5 + 1.4 * k), mat='white')
    _door(m, L / 2, y0 + 6, w=1.2, h=2.4, axis='Y')
    # control bay
    cl, cw, ch = L * .72, 11.0, 11.5
    m.box((cl, cw, ch), at=(-3, ya + cw / 2, Z0), origin='b', mat='white')
    m.box((cl + .6, cw + .4, .5), at=(-3, ya + cw / 2 + .1, ch + Z0), origin='b', mat='roof')
    for z in (1.6, 5.2, 8.7):
        _windows(m, -3 - cl / 2 + 1, -3 + cl / 2 - 1, ya + cw, z, 1.7, 14, gap=.7)
        _windows(m, ya + 1.5, ya + cw - 1.5, -3 + cl / 2, z, 1.7, 3, gap=.7, axis='Y')
    for z in (4.0, 7.6):
        m.box((cl + .1, .15, .5), at=(-3, ya + cw + .02, z), origin='b', mat='trim')
    m.box((4, 2.2, .25), at=(-3, ya + cw + 1.1, 3.4), mat='trim')
    _door(m, -3, ya + cw + .1, w=2.2, h=2.6, mat='glass')
    for i in range(4):
        m.box((3, 2.6, 1.8), at=(-20 + 11 * i, ya + 5, ch + .6), origin='b', mat='metal')
        m.cyl(.9, .3, axis='Z', at=(-20 + 11 * i, ya + 5, ch + 2.5), segs=12, mat='dark')
    # steam lines that come over from the boiler side
    b.commit("hall", m)
    k = b.buf()
    _lamp(b, k, "gate", (L / 2 + .4, y0 - 2, 10.6), pitch=-60)
    _lamp(b, k, "door", (-3, ya + cw + 1.8, 3.15), yaw=90, kind='wall', pitch=-70)
    for i, x in enumerate((-L * .25, L * .25)):
        _lamp(b, k, f"wall{i}", (x, y0 - W / 2 - .5, 12.2), yaw=-90, pitch=-60)
    b.commit("lamps", k)


@part("Energy.ReactorDome", show=[{}])
def energy_reactor_dome(b):
    """Nuclear unit: cylindrical containment with a dome, ring beam and buttresses, stepped auxiliary and fuel buildings,
    slim vent stack, diesel house.  Extent: 62 x 52, 56 high."""
    R, H = 19.0, 38.0
    m = b.buf()
    _apron(m, 62, 52)
    cx = -8.0
    m.lathe([(R, Z0), (R, H)], axis='Z', at=(cx, 0, 0), segs=36, mat='body', caps=False)
    m.lathe([(R + .8, H - 2.6), (R + .8, H), (R - .2, H + .3)], axis='Z', at=(cx, 0, 0), segs=36, mat='concrete', caps=False)
    m.lathe([(R, H - 2.61), (R + .8, H - 2.6)], axis='Z', at=(cx, 0, 0), segs=36, mat='concrete', caps=False)
    m.lathe([(R * cos(radians(a)), H + .75 * R * sin(radians(a))) for a in (1, 15, 30, 45, 60, 75)] + [(0, H + .75 * R)], axis='Z', at=(cx, 0, 0), segs=36, mat='white')
    m.lathe([(R + .05, H - 8), (R + .05, H - 5)], axis='Z', at=(cx, 0, 0), segs=36, mat='trim', caps=False)
    for a in (90, 210, 330):
        m.box((1.4, 4.0, H - 2.7), at=_pol(R + .3, a, Z0, (cx, 0)), rot=(0, 0, a), origin='b', mat='body')
    zt = H + .75 * R
    m.cyl(3.2, .5, axis='Z', at=(cx, 0, zt), segs=16, mat='metal')
    m.handrail([_pol(3.1, 30 * i, zt + .25, (cx, 0)) for i in range(13)], post_every=3)
    m.box((.6, .6, .8), at=(cx, 0, zt + .2), origin='b', mat='beacon')
    # auxiliary building wraps the +X side, fuel building behind it
    m.box((22, 44, 20), at=(19, 0, Z0), origin='b', mat='body')
    m.box((22.5, 44.5, .8), at=(19, 0, 20 + Z0), origin='b', mat='roof')
    m.box((22.15, 44.15, 1.2), at=(19, 0, 16.6), origin='b', mat='trim')
    m.box((14, 18, 11), at=(17, 11, 20.9), origin='b', mat='body')
    m.box((14.5, 18.5, .6), at=(17, 11, 31.9), origin='b', mat='roof')
    m.box((14.15, 18.15, 1.0), at=(17, 11, 29), origin='b', mat='trim')
    for z in (4, 8, 12):
        _windows(m, -19, 19, 30, z, 1.6, 12, gap=1.2, axis='Y')
        for s in (-1, 1):
            _windows(m, 12, 28, s * 22, z, 1.6, 5, s, gap=1.2)
    _door(m, 30, -14, w=5, h=5.5, axis='Y', mat='white')
    m.box((3, 6, .3), at=(31.0, 0, 3.4), mat='trim')
    _door(m, 30, 0, w=2.6, h=2.6, axis='Y', mat='white')
    for i in range(3):
        m.box((4, 3, 2), at=(14 + 5.5 * i, -14, 20.9), origin='b', mat='metal')
        m.cyl(1.1, .3, axis='Z', at=(14 + 5.5 * i, -14, 23.05), segs=12, mat='dark')
    c = [(8.2, -21.8), (29.8, -21.8), (29.8, 1.4), (8.2, 1.4)]
    m.handrail([(*p, 20.95) for p in c], post_every=3.5)
    # vent stack against the auxiliary building
    m.lathe([(1.5, Z0), (1.3, 62), (1.05, 62), (1.05, 61)], axis='Z', at=(5.5, -20.5, 0), segs=14, mat='white', caps=False)
    for z in (50, 56):
        m.lathe([(1.36, z), (1.34, z + 3)], axis='Z', at=(5.5, -20.5, 0), segs=14, mat='red', caps=False)
    _sector(m, 1.3, 2.4, 44, 0, 360, (5.5, -20.5))
    m.beam((6.6, -20.5, 18), (8.4, -20.5, 18), 1.0, mat='metal')
    # diesel house, water tanks
    m.box((9, 9, 6), at=(-24.5, 19.5, Z0), origin='b', mat='body')
    m.box((9.5, 9.5, .5), at=(-24.5, 19.5, 6.15), origin='b', mat='roof')
    _door(m, -24.5, 24, w=4, h=4)
    for x in (-27, -24.5, -22):
        m.cyl(.3, 2.6, axis='Z', at=(x, 17, 7.9), segs=8, mat='metal')
    for x, r in ((-26, 3.6),):
        m.lathe([(r, Z0), (r, 9), (0, 10)], axis='Z', at=(x, -20.5, 0), segs=18, mat='white')
        m.lathe([(r + .04, 6.4), (r + .04, 7.6)], axis='Z', at=(x, -20.5, 0), segs=18, mat='trim', caps=False)
    _run(m, [(-22.5, -20.5, 1.2), (-14, -20.5, 1.2), (-14, -17, 1.2)], .3)
    _lamp(b, m, "door", (30.3, -14, 6.6), pitch=-60)
    _lamp(b, m, "entry", (31.5, 0, 3.2), kind='wall', pitch=-75)
    _lamp(b, m, "dome", (8.5, -8, 24), yaw=180, pitch=35, range=40, cd=14000)
    _lamp(b, m, "yard", (-29.5, 0, 9), yaw=0, pitch=-20, post=True, range=34)
    b.commit("unit", m)


@part("Energy.WindTurbine", show=[{}, dict(hub=60.0, offshore=True)])
def energy_wind_turbine(b, hub=80.0, offshore=False):
    """Three-bladed wind turbine, rotor diameter 1.1 x hub height, facing +X.  offshore=True: origin at the WATER surface,
    on a yellow transition piece with boat landing and a monopile that reaches 14 m down.
    Rig: mast (yaw of the nacelle), wheel (roll about the rotor axle, no limits)."""
    H = float(hub)
    k = H / 80
    m = b.buf()
    zb = 9.0 if offshore else Z0
    R0, R1 = 2.3 * k, 1.35 * k
    if offshore:
        m.cyl(R0 + .5, 17, axis='Z', at=(0, 0, -5.5), segs=16, mat='metal')
        m.cyl(R0 + .75, 7.5, axis='Z', at=(0, 0, 5.2), segs=16, mat='accent')
        _sector(m, R0, R0 + 3.0, zb, 0, 360)
        for s in (-1, 1):
            m.tube((R0 + 1.7, s * .9, -2), (R0 + 1.7, s * .9, 6), .2, mat='accent', segs=8)
            for z in (0.5, 5.6):
                m.tube((R0, s * .9, z), (R0 + 1.7, s * .9, z), .15, mat='accent', segs=6)
        b.add(ladder(height=9.0, cage=False), at=(R0 + .75, 0, 0), name="ladder")
    else:
        _disc(m, 8.5 * k, segs=24)
        m.cyl(R0 + 1.3, .5, axis='Z', at=(0, 0, Z0 + .25), segs=20, mat='concrete')
        m.box((2.6, 3.4, 2.4), at=(-R0 - 2.6, 3.0, Z0), origin='b', mat='trim')                # transformer kiosk
        m.box((2.9, 3.7, .2), at=(-R0 - 2.6, 3.0, 2.55), origin='b', mat='roof')
        _flight(m, (R0 + 3.6, 0, Z0), (R0 + .9, 0, 2.6))
        m.box((1.2, 1.6, .1), at=(R0 + .4, 0, 2.58), mat='metal')
    m.lathe([(R0, zb), (R1, H - 2.0 * k)], axis='Z', segs=24, mat='body', caps=False)

    def r(z):
        return R0 + (R1 - R0) * (z - zb) / (H - zb)
    m.lathe([(r(zb + 6) + .03, zb + 6), (r(zb + 8) + .03, zb + 8)], axis='Z', segs=24, mat='trim', caps=False)
    for f in (.33, .66):
        z = zb + (H - zb) * f
        m.cyl(r(z) + .04, .2, axis='Z', at=(0, 0, z), segs=24, mat='white')
    m.box((.3, 1.1, 2.3), at=(r(zb) - .1, 0, zb + (0 if offshore else 2.45)), origin='b', mat='trim')
    b.commit("tower", m)
    mast = b.joint("mast", "yaw", at=(0, 0, H - 2.0 * k), rate=3)
    n = b.buf()
    n.cyl(R1 + .15, .8 * k, axis='Z', at=(0, 0, .2 * k), segs=20, mat='metal')

    def ring(x, w, zl, zh, c):
        return [(x, sy * y, z) for sy, y, z in ((-1, w - c, zl), (1, w - c, zl), (1, w, zl + c), (1, w, zh - c), (1, w - c, zh), (-1, w - c, zh),
                                                (-1, w, zh - c), (-1, w, zl + c))]
    n.loft([ring(x * k, w * k, a * k, c * k, .5 * k) for x, w, a, c in ((-7.5, 1.4, 1.0, 3.6), (-6.5, 1.9, .5, 4.1), (1.8, 1.9, .4, 4.1), (3.2, 1.5, .7, 3.5))], mat='body')
    n.box((5.5 * k, 3.86 * k, .5 * k), at=(-3 * k, 0, 2.9 * k), mat='trim')
    n.box((2.2 * k, 2.6 * k, .9 * k), at=(-5.2 * k, 0, 4.0 * k), origin='b', mat='white')
    n.tube((-3 * k, 0, 4 * k), (-3 * k, 0, 6.2 * k), .06, segs=5)
    n.box((.6, .6, .6), at=(-1.5 * k, 0, 4.1 * k), origin='b', mat='beacon')
    b.commit("nacelle", n, parent=mast)
    hub_j = b.joint("wheel", "roll", at=(4.6 * k, 0, 2.05 * k), parent=mast)
    w = b.buf()
    w.lathe([(1.35, -1.3), (1.6, -.8), (1.6, .6), (1.1, 1.6), (.5, 2.1), (0, 2.2)], axis='X', segs=16, mat='white')
    B = 44.0
    sec = [(.9, 1.1, 1.1, 0), (3, 1.1, 1.1, 0), (9, 3.7, .62, 14), (16, 3.1, .45, 9), (26, 2.2, .32, 5), (34, 1.55, .22, 2), (38, 1.2, .16, 1), (41.5, .9, .12, 0), (B, .25, .05, 0)]

    def foil(z, ch, th, tw):
        out = []
        for a in range(0, 360, 36):
            y, x = ch * cos(radians(a)) * .5 * (1 if ch > 1.2 or z < 5 else 1), th * sin(radians(a)) * .5
            if z > 5:
                y -= ch * .16
            else:
                y, x = y * 2, x * 2
            t = radians(90 - 90 + tw)
            out.append((x * cos(t) - y * sin(t), y * cos(t) + x * sin(t), z))
        return out
    R = [foil(*s) for s in sec]
    bl = b.buf()
    bl.loft(R[:6], mat='white', smooth=True)
    bl.loft(R[5:7], mat='red', smooth=True)
    bl.loft(R[6:8], mat='white', smooth=True)
    bl.loft(R[7:], mat='red', smooth=True)
    for i in range(3):
        w.merge(bl, rot=(120 * i, 0, 0))
    for i, v in enumerate(w.verts):
        w.verts[i] = v * k
    b.commit("rotor", w, parent=hub_j)
    if not offshore:
        b.light("door", "wall", at=(R0 + .6, 0, 5.4), pitch=-65)


@part("Energy.SolarTable", show=[{}])
def energy_solar_table(b, tilt=25.0):
    """Ground-mounted solar table: 2 x 12 panels facing -Y on a galvanised frame.  Tiles along X at 12 m.
    Extent: x +-6, y +-2.1, z 0..2.6."""
    m = b.buf()
    c, s = cos(radians(tilt)), sin(radians(tilt))
    B = b.buf()
    for i in range(12):
        for y in (-1.06, 1.06):
            B.box((.9, 2.02, .04), at=(-5.5 + i, y, .04), mat='trim')
    B.box((12, 4.22, .06), mat='white')
    for y in (-1.5, -.4, .6, 1.6):
        B.box((12, .1, .1), at=(0, y, -.09), mat='metal')
    m.merge(B, at=(0, 0, 1.55), rot=(tilt, 0, 0))
    for x in (-4.5, -1.5, 1.5, 4.5):
        m.beam((x, -1.1, -.5), (x, -1.1, 1.45 - 1.2 * s), .14, mat='metal', up=(1, 0, 0))
        m.beam((x, 1.1, -.5), (x, 1.1, 1.4 + 1.2 * s), .14, mat='metal', up=(1, 0, 0))
        m.beam((x, -1.1, .25), (x, 1.1, 1.4 + 1.1 * s), .09, mat='metal', up=(1, 0, 0))
        m.beam((x, -1.9 * c, 1.42 - 1.9 * s), (x, 1.9 * c, 1.42 + 1.9 * s), .1, .12, mat='metal')
    b.commit("table", m)


@part("Energy.SolarField", show=[{}])
def energy_solar_field(b, rows=5, tables=3):
    """Block of solar rows with an inverter station and a gravel lane at +X.  Extent: 12*tables+7 x 6.5*rows."""
    n, k = int(rows), int(tables)
    L, W = 12.0 * k, 6.5 * n
    t = energy_solar_table()
    ox = -3.5
    for j in range(n):
        for i in range(k):
            b.add(t, at=(ox - L / 2 + 6 + 12 * i, (j - (n - 1) / 2) * 6.5, 0), name=f"t{j}_{i}")
    m = b.buf()
    x = L / 2 + ox + 3.8
    _apron(m, 4.6, 9, x, 0)
    m.box((2.6, 6.4, 2.7), at=(x, 0, Z0), origin='b', mat='white')
    m.box((2.64, 6.44, .5), at=(x, 0, 2.0), origin='b', mat='trim')
    m.box((2.9, 6.7, .18), at=(x, 0, 2.85), origin='b', mat='roof')
    for y in (-1.8, 0, 1.8):
        _door(m, x + 1.3, y, w=1.3, h=1.7, axis='Y')
        m.cyl(.4, .25, axis='Z', at=(x, y, 3.1), segs=10, mat='metal')
    for j in range(n):
        y = (j - (n - 1) / 2) * 6.5
        m.box((.5, .8, 1.3), at=(L / 2 + ox + .4, y + 1.0, 0), origin='b', mat='white')
    _lamp(b, m, "door", (x + 1.45, 3.4, 3.0), kind='wall')
    b.commit("inverter", m)


# ------------------------------------------------------------------------------------------------ electricity
def _bushing(m, p, h, lean=(0, 0), r=.2):
    q = (p[0] + lean[0], p[1] + lean[1], p[2] + h)
    _insul(m, p, q, r)
    m.tube(q, (q[0], q[1], q[2] + .35), .07, segs=6)
    return (q[0], q[1], q[2] + .3)


def _transformer(m, x=0.0, y=0.0, z=Z0):
    """Oil-filled transformer, 7 x 5 m.  Returns the three high-voltage terminals (-Y) and three low-voltage ones (+Y)."""
    B = type(m)()
    B.box((6.6, 3.0, .35), at=(0, 0, .35), origin='b', mat='metal')
    for xx in (-2.4, 2.4):
        B.box((.6, 3.4, .35), at=(xx, 0, 0), origin='b', mat='concrete')
    B.box((5.8, 2.5, 3.0), at=(0, 0, .7), origin='b', mat='body')
    for i in range(6):
        for s in (-1, 1):
            B.box((.14, .2, 2.8), at=(-2.5 + i, s * 1.3, .8), origin='b', mat='body')
    B.box((6.0, 2.7, .18), at=(0, 0, 3.7), origin='b', mat='body')
    for s in (-1, 1):                                                       # radiator banks on the ends
        for i in range(8):
            B.box((1.2, .12, 2.5), at=(s * 3.75, -1.4 + .4 * i, .95), origin='b', mat='white')
        for zz in (1.2, 3.2):
            B.cyl(.12, 3.0, axis='Y', at=(s * 3.2, 0, zz), segs=6, mat='metal')
        for yy in (-.75, .75):
            B.cyl(.55, .15, axis='X', at=(s * 4.45, yy, 2.2), segs=12, mat='metal')
            B.cyl(.45, .17, axis='X', at=(s * 4.46, yy, 2.2), segs=12, mat='dark')
    B.lathe(_capsule(.5, 3.6, .3, 2), axis='X', at=(.4, .75, 5.0), segs=12, mat='body')      # conservator
    for xx in (-.8, 1.6):
        B.box((.15, .8, 1.0), at=(xx, .75, 3.85), origin='b', mat='metal')
    B.tube((-1.2, .75, 4.7), (-1.6, .4, 3.8), .08, segs=6)
    out = [_bushing(B, (-1.9 + 1.9 * i, -.75, 3.85), 2.3, (0, -.5), .24) for i in range(3)]
    lv = [_bushing(B, (-2.4 + .75 * i, .95, 3.85), 1.0, (0, .1), .15) for i in range(3)]
    B.box((.9, .5, 1.6), at=(1.4, 1.65, .7), origin='b', mat='trim')
    m.merge(B, at=(x, y, z))
    return [[(p[0] + x, p[1] + y, p[2] + z) for p in q] for q in (out, lv)]


@part("Energy.Transformer", show=[{}])
def energy_transformer(b):
    """Grid transformer in its bay: finned tank with radiators and fans, conservator, three high-voltage bushings, fire
    walls on both ends, an oil pit full of pebbles, cable box and gantry to the low-voltage side (+X).  Extent: 11 x 14."""
    m = b.buf()
    _apron(m, 14, 11)
    m.box((10.4, 6.4, .1), at=(0, 0, Z0), origin='b', mat='rock')
    for s in (-1, 1):
        m.box((10.8, .2, .3), at=(0, s * 3.3, Z0), origin='b', mat='concrete')
        m.box((.5, 9.5, 6.4), at=(s * 6.0, 0, Z0), origin='b', mat='concrete')
        m.box((.66, 9.6, .3), at=(s * 6.0, 0, 6.5), origin='b', mat='trim')
        for i in range(4):
            m.box((.62, 1.9, 5.0), at=(s * 6.0, -3.45 + 2.3 * i, .7), origin='b', mat='white')
    hv, lv = _transformer(m)
    for p in hv:                                                            # line side: post insulators on a steel frame
        m.beam((p[0], -4.7, Z0), (p[0], -4.7, 3.2), .24, mat='metal', up=(1, 0, 0))
        _insul(m, (p[0], -4.7, 3.3), (p[0], -4.7, p[2] - .1), .22)
        m.tube(p, (p[0], -5.2, p[2]), .08, mat='accent', segs=6)
    m.beam((hv[0][0] - .5, -4.7, 3.2), (hv[2][0] + .5, -4.7, 3.2), .3, mat='metal')
    for i, p in enumerate(lv):                                              # bus duct out over the wall of the pit
        m.tube(p, (p[0], 4.4, p[2]), .06, segs=6)
        _insul(m, (p[0], 4.4, p[2] - 1.0), (p[0], 4.4, p[2]), .13)
    m.box((2.6, .35, .3), at=(lv[1][0], 4.4, lv[0][2] - 1.2), mat='metal')
    for dx in (-1.15, 1.15):
        m.beam((lv[1][0] + dx, 4.4, Z0), (lv[1][0] + dx, 4.4, lv[0][2] - 1.2), .2, mat='metal', up=(1, 0, 0))
    m.box((2.0, 1.0, 2.1), at=(3.4, 4.4, Z0), origin='b', mat='white')
    m.box((1.8, .08, 1.7), at=(3.4, 4.92, .35), origin='b', mat='trim')
    _run(m, [(-5.6, -4.4, Z0), (-5.6, -4.4, 5.6), (5.6, -4.4, 5.6)], .1, mat='red')
    m.beam((5.6, -4.4, Z0), (5.6, -4.4, 5.6), .14, mat='red', up=(1, 0, 0))
    _lamp(b, m, "bay", (-5.6, 3.4, 5.6), yaw=-25, kind='wall', pitch=-45, range=16)
    b.commit("transformer", m)
    _shift(b, yaw=-90)


def _gantry_post(m, x, y, H, w=1.1, mat='body', cap=1.8):
    m.truss((x, y, Z0 + .3), (x, y, H), w, w, .55, .55, chord=.13, brace=.07, mat=mat, bays=int(H / 1.5), up=(1, 0, 0))
    m.box((w + .6, w + .6, .35), at=(x, y, Z0), origin='b', mat='concrete')
    if cap:
        m.tube((x, y, H), (x, y, H + cap), .06, segs=5)


@part("Energy.Substation", show=[{}])
def energy_substation(b):
    """High-voltage switchyard bay: line gantry, disconnectors, circuit breakers and instrument transformers in three
    phases along X, tubular busbars, a transformer in a pit, control building, fence with a gate.  Extent: 46 x 28.
    Rig: wire1..wire3 (line side of the gantry at +X, facing out)."""
    m = b.buf()
    Lx, Ly = 46.0, 28.0
    _apron(m, Lx, Ly)
    m.box((30, 15, .06), at=(5.5, -3.5, Z0), origin='b', mat='rock')
    ph = [-8.0, -3.5, 1.0]
    zb = 5.2
    # gantries
    for x, H in ((19, 12.0), (-7.5, 10.0)):
        for y in (-11.0, 4.0):
            _gantry_post(m, x, y, H)
        m.truss((x, -11.0, H - .5), (x, 4.0, H - .5), .8, .8, chord=.12, brace=.07, mat='body', bays=12)
    for i, y in enumerate(ph):
        a = (19.0, y, 11.0)
        _insul(m, (19.5, y, 11.4), (21.6, y, 11.0), .17, 'trim')
        _point(b, f"wire{i + 1}", (21.7, y, 11.0))
        _insul(m, (18.5, y, 11.4), (16.6, y, 10.7), .17, 'trim')
        _run(m, [(16.6, y, 10.7), (15.0, y, 8.0), (14.5, y, zb + .3)], .05, mat='metal', segs=5)
        # apparatus: (x, kind)
        for x in (14.5, 11.5, 2.5, -.5):
            m.beam((x, y, Z0), (x, y, 2.6), .28, mat='metal', up=(1, 0, 0))
            _insul(m, (x, y, 2.6), (x, y, zb), .19)
        for x0, x1 in ((14.5, 11.5), (2.5, -.5)):                            # disconnector blades
            m.tube((x0 + .4, y, zb + .1), (x1 - .4, y, zb + .1), .07, mat='accent', segs=6)
        # circuit breaker: post and horizontal chamber
        m.beam((7.5, y, Z0), (7.5, y, 2.4), .5, mat='body', up=(1, 0, 0))
        m.box((.9, .7, 1.1), at=(8.0, y, 1.0), origin='b', mat='trim')
        _insul(m, (7.5, y, 2.4), (7.5, y, 4.8), .26)
        m.box((.6, .5, .5), at=(7.5, y, 5.0), mat='metal')
        _insul(m, (7.2, y, 5.1), (5.6, y, 5.5), .24)
        _insul(m, (7.8, y, 5.1), (9.4, y, 5.5), .24)
        m.tube((9.4, y, 5.5), (11.5, y, zb + .1), .05, segs=5)
        m.tube((5.6, y, 5.5), (2.5, y, zb + .1), .05, segs=5)
        # current transformer with its round head
        m.beam((-4.0, y, Z0), (-4.0, y, 2.4), .3, mat='metal', up=(1, 0, 0))
        _insul(m, (-4.0, y, 2.4), (-4.0, y, 4.7), .24)
        m.lathe(_capsule(.42, .8, .6, 2), axis='X', at=(-4.0, y, 5.05), segs=12, mat='white')
        _run(m, [(-.5, y, zb + .1), (-4.4, y, 5.1), (-7.5, y, 8.4)], .05, segs=5)
        _insul(m, (-7.5, y, 9.2), (-7.5, y, 8.4), .15, 'trim', 3)
    # transformer
    tx, ty = -14.0, -3.5
    m.box((11, 9, .1), at=(tx, ty, Z0), origin='b', mat='rock')
    for s in (-1, 1):
        m.box((11.4, .25, .4), at=(tx, ty + s * 4.6, Z0), origin='b', mat='concrete')
        m.box((.25, 9.0, .4), at=(tx + s * 5.6, ty, Z0), origin='b', mat='concrete')
    hv, lv = _transformer(m, tx, ty)
    for p, y in zip(hv, ph):
        _run(m, [(-7.5, y, 8.4), (tx + 5.0, (y + p[1]) / 2, 7.4), p], .05, segs=5)
    # control building
    bx, by = -13, 9.0
    m.box((13, 6, 3.9), at=(bx, by, Z0), origin='b', mat='body')
    m.box((13.6, 6.6, .35), at=(bx, by, 3.9 + Z0), origin='b', mat='roof')
    m.box((13.06, 6.06, .7), at=(bx, by, Z0), origin='b', mat='trim')
    _windows(m, bx - 5.5, bx + 1.5, by + 3, 1.6, 1.4, 5)
    _door(m, bx + 4, by + 3, w=2.0, h=2.6, mat='white')
    m.box((1.6, 1.2, 1), at=(bx - 3, by, 4.4), origin='b', mat='metal')
    for i in range(4):
        m.box((1.3, 1.0, 2.0), at=(1 + 2.0 * i, 7.5, Z0), origin='b', mat='white')
        m.box((1.1, .06, 1.6), at=(1 + 2.0 * i, 8.02, .35), origin='b', mat='trim')
    # fence: posts, rails and thin wires, gate on the +Y side
    hx, hy = Lx / 2 - .4, Ly / 2 - .4
    c = [(4, hy), (-hx, hy), (-hx, -hy), (hx, -hy), (hx, hy), (10, hy)]
    for p, q in zip(c[:-1], c[1:]):
        P, Q = Vector((*p, Z0)), Vector((*q, Z0))
        n = int((Q - P).length / 3)
        for i in range(n + 1):
            r = P.lerp(Q, i / n)
            m.beam(r, r + Vector((0, 0, 2.5)), .08, mat='metal', up=(1, 0, 0))
        for z in (.15, .75, 1.35, 1.95, 2.45):
            m.beam(P + Vector((0, 0, z)), Q + Vector((0, 0, z)), .035, mat='metal')
    for s, x in ((-1, 4), (1, 10)):
        m.box((.25, .25, 2.8), at=(x, hy, Z0), origin='b', mat='accent')
        for z in (.3, 1.3, 2.3):
            m.beam((x, hy, z), (x - s * 1.2, hy + 2.4 * 0 - 2.6, z), .08, mat='accent')
        for f in (.5, 1):
            m.beam((x - s * 1.2 * f, hy - 2.6 * f, .3), (x - s * 1.2 * f, hy - 2.6 * f, 2.3), .08, mat='accent', up=(1, 0, 0))
    _lamp(b, m, "yard", (20.5, 7, 8), yaw=215, post=True)
    _lamp(b, m, "yard2", (-1.5, -12.5, 8), yaw=60, post=True)
    _lamp(b, m, "door", (bx + 4, by + 3.35, 3.4), yaw=90, kind='wall')
    b.commit("yard", m)


@part("Energy.Pylon", show=[{}])
def energy_pylon(b, height=46.0):
    """High-voltage lattice tower for two circuits; the line runs along X, arms along Y.  Extent: 9 x 18.
    Rig: wire1..wire3 (+Y side, bottom arm to top arm), wire4..wire6 (-Y side): lower ends of the insulator strings."""
    H = float(height)
    k = H / 46
    m = b.buf()
    prof = [(0, 4.2), (6, 3.6), (12, 3.0), (17, 2.5), (21.5, 2.05), (25.5, 1.65), (28, 1.4), (30, 1.3), (33, 1.17), (36, 1.05), (39, .92), (42, .8)]

    def q(z, w):
        return [Vector((sx * w * k, sy * w * k, z * k)) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((1.3, 1.3, .9), at=(sx * 4.2 * k, sy * 4.2 * k, -.5), origin='b', mat='concrete')
    for i, ((za, wa), (zb, wb)) in enumerate(zip(prof[:-1], prof[1:])):
        A, B = q(za, wa), q(zb, wb)
        leg, br = (.32, .16) if za < 25 else (.24, .12)
        for j in range(4):
            jj = (j + 1) % 4
            m.beam(A[j], B[j], leg * k, mat='body', up=(1, 0, 0))
            m.beam(A[j], B[jj], br * k, mat='body')
            m.beam(A[jj], B[j], br * k, mat='body')
            m.beam(B[j], B[jj], br * k, mat='body')
    T = q(42, .8)
    for p in T:                                                             # earth-wire peak
        m.beam(p, (0, 0, H), .2 * k, mat='body', up=(1, 0, 0))
    w = {}
    for n, (z, l) in enumerate(((28, 7.4), (33, 9.0), (39, 7.0))):          # cross-arms
        wb, wt = (dict(prof)[z]), 1.0
        for s in (-1, 1):
            tip = Vector((0, s * l * k, z * k))
            zt = z + 2.0
            wt = wb - .12
            root = [Vector((sx * wb * k, s * wb * k, z * k)) for sx in (-1, 1)] + [Vector((sx * wt * k, s * wt * k, zt * k)) for sx in (-1, 1)]
            for p in root:
                m.beam(p, tip, .17 * k, mat='body')
            for f0, f1 in ((0, .35), (.35, .65), (.65, .85)):
                a = [p.lerp(tip, f0) for p in root]; c = [p.lerp(tip, f1) for p in root]
                for u, v in ((0, 2), (1, 3), (0, 1)):
                    m.beam(a[u], c[v], .1 * k, mat='body')
                    m.beam(c[u], c[v], .1 * k, mat='body')
            lo = tip - Vector((0, 0, 3.0 * k))
            m.beam(tip, tip - Vector((0, 0, .4 * k)), .1, mat='metal', up=(1, 0, 0))
            _insul(m, tip - Vector((0, 0, .4 * k)), lo, .2 * k, 'trim', 7)
            m.box((1.0, .14, .14), at=lo, mat='metal')
            w[(s, n)] = lo - Vector((0, 0, .1))
    for i in range(3):
        _point(b, f"wire{i + 1}", w[(1, i)])
        _point(b, f"wire{i + 4}", w[(-1, i)])
    m.box((.06, 1.2, .8), at=(3.95 * k, 0, 2.6 * k), mat='accent')
    m.beam((3.95 * k, -3.9 * k, 2.6 * k), (3.95 * k, 3.9 * k, 2.6 * k), .12, mat='body')
    b.commit("tower", m)


@part("Energy.Biogas", show=[{}])
def energy_biogas(b):
    """Biogas plant: two clad digesters under inflated gas domes and a domed store, feed hopper with screw, yellow gas main,
    generator container with exhaust, small enclosed flare.  Extent: 50 x 32, 13 high.
    Rig: smoke (exhaust, rate 0.3), flame (flare tip)."""
    m = b.buf()
    _apron(m, 50, 32)
    for i, (x, y, R, h) in enumerate(((-13.5, -4, 10.0, 6.0), (8.5, -4, 10.0, 6.0))):
        m.cyl(R + .3, .5, axis='Z', at=(x, y, Z0 + .25), segs=32, mat='concrete')
        m.lathe([(R, .6), (R, h)], axis='Z', at=(x, y, 0), segs=32, mat='white', caps=False)
        m.lathe([(R + .1, h), (R + .35, h + .2), (R + .1, h + .5)], axis='Z', at=(x, y, 0), segs=32, mat='metal', caps=False)
        m.lathe([(R * cos(radians(a)), h + .4 + .62 * R * sin(radians(a))) for a in (2, 14, 28, 42, 56, 70)] + [(0, h + .4 + .62 * R)], axis='Z',
                at=(x, y, 0), segs=32, mat='body')
        for a in range(0, 360, 15):
            m.box((.12, .3, h - .7), at=_pol(R + .03, a, .6, (x, y)), rot=(0, 0, a), origin='b', mat='metal')
        for a in (150, 330):                                                 # stirrers
            m.box((1.3, 1.3, 1.6), at=_pol(R + .6, a, 3.0, (x, y)), rot=(0, 0, a), mat='accent')
            m.beam(_pol(R + 1.0, a, Z0, (x, y)), _pol(R + 1.0, a, 2.3, (x, y)), .2, mat='metal', up=(1, 0, 0))
        _sector(m, R + .1, R + 1.6, h - .2, 74, 104, (x, y), n=3)
        p = _pol(R + .9, 74, h - .2, (x, y))
        _flight(m, (p[0] + 5.4, p[1] + .3, Z0), (p[0] + .3, p[1] + .3, h - .2))
        _run(m, [_pol(R - .2, 90, h - 1.0, (x - 3, y)), (x - 3, 8.4, h - 1.0), (x - 3, 8.4, 4.2)], .22, mat='accent')
    _run(m, [(-20, 8.4, 4.2), (13.5, 8.4, 4.2), (13.5, 8.4, 2.2), (13.5, 10.4, 2.2)], .28, mat='accent')
    for x in (-19, -11, -4, 3, 10):
        m.beam((x, 8.4, Z0), (x, 8.4, 3.95), .22, mat='metal', up=(1, 0, 0))
    _run(m, [(-3.6, -5, 1.3), (-1.4, -5, 1.3)], .3)
    m.box((3.6, 3.6, 3.0), at=(-2.5, -10.5, Z0), origin='b', mat='white')                    # pump room between the tanks
    m.box((4.0, 4.0, .25), at=(-2.5, -10.5, 3.15), origin='b', mat='roof')
    _door(m, -2.5, -12.3, -1)
    for s in (-1, 1):
        _run(m, [(-2.5 + s * 1.8, -10.0, 1.2), (-2.5 + s * 4.0, -10.0, 1.2)], .22, mat='trim')
    # feed hopper and screw
    m.box((6.4, 3.0, .6), at=(-13, 12.4, .5), origin='b', mat='metal')
    m.box((6.4, 2.6, 2.4), at=(-13, 12.4, 1.1), origin='b', mat='accent', taper=(1.08, 1.35))
    m.box((6.3, 3.0, .1), at=(-13, 12.4, 3.5), mat='leaf2')
    for x in (-15.6, -10.4):
        m.box((.3, 2.6, .5), at=(x, 12.4, Z0), origin='b', mat='metal')
    _run(m, [(-16.4, 12.0, 1.0), (-18.4, 11.0, 1.4), (-18.4, 5.0, 5.0), (-18.4, 3.6, 4.6)], .35, mat='metal', segs=10)
    # generator container, flare
    m.box((10, 3.0, 3.0), at=(15, 12.4, Z0 + .2), origin='b', mat='body')
    m.box((10.04, 3.04, .5), at=(15, 12.4, 2.6), origin='b', mat='white')
    for x in (12.2, 14.4):
        _door(m, x, 13.9, w=1.6, h=2.2, z=.4)
    _louvres(m, 16, 19.4, 13.95, .8, 2.4, 4, 1, 'metal')
    m.box((3.6, 2.4, .9), at=(17.5, 12.4, 3.35), origin='b', mat='metal')
    for x in (16.7, 18.3):
        m.cyl(.7, .2, axis='Z', at=(x, 12.4, 4.3), segs=12, mat='dark')
    m.cyl(.28, 5.5, axis='Z', at=(11.4, 12.0, 6), segs=8, mat='metal')
    m.cyl(.5, 2.2, axis='Z', at=(11.4, 12.0, 4.7), segs=10, mat='metal')
    _point(b, "smoke", (11.4, 12.0, 8.8), rate=.3)
    m.cyl(.6, 6.0, axis='Z', at=(22.6, 7.0, 4.6), segs=12, mat='metal')
    m.box((1.6, 1.6, 1.6), at=(22.6, 7.0, Z0), origin='b', mat='concrete')
    m.lathe([(.66, 7.0), (.66, 7.7), (.5, 7.7), (.5, 7.2)], axis='Z', at=(22.6, 7.0, 0), segs=12, mat='red', caps=False)
    _run(m, [(13.5, 8.4, 3.4), (21, 8.4, 3.4), (21, 7.0, 3.4), (22.2, 7.0, 3.4)], .18, mat='accent')
    _point(b, "flame", (22.6, 7.0, 7.7))
    b.light("flame", "flare", at=(22.6, 7.0, 8.4), range=22, cd=6000)
    _lamp(b, m, "yard", (0.5, 14.5, 7), yaw=-110, post=True)
    _lamp(b, m, "door", (13.3, 14.2, 3.3), yaw=90, kind='wall')
    b.commit("plant", m)
