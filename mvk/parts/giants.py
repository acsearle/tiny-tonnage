"""Structural parts shared by the giant bulk-handling machines (bucket-wheel excavator, stacker-reclaimer,
stacker, ship loader, spreader): rope stays, stay pylon, slewing deck, ring girder, three-point crawler
substructure, ship-loader spout.  Detail level 0.3-0.5 m.

Helpers (not kit items): stay_between(b, p0, p1, ...) instances a P.Stay.Rope between two points; stay_aimed(...)
makes one that follows a moving boom; livery_house / livery_bands / livery_hazard add second-colour paintwork to
a MeshBuf."""
from math import sin, cos, pi, radians, degrees, atan2, hypot, tan
from mathutils import Vector
from mvk.core import part, sock, MeshBuf
from mvk.parts.structures import sheave_block


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


# ----------------------------------------------------------------------------------------------
# paintwork: thin plates laid over other parts
# ----------------------------------------------------------------------------------------------
def livery_house(m, at, length, width, height, rot=(0, 0, 0)):
    """White roof sheets and a trim band under the eaves for a P.House.Machinery (not the low engine hoods)."""
    L, W, H = float(length), float(width), float(height)
    eave, q = H - min(0.5, 0.07 * W), MeshBuf()
    w, z = W / 2 + 0.17, eave + 0.03
    q.extrude([(-w, z), (0, H + 0.05), (w, z), (w, z + 0.07), (0, H + 0.12), (-w, z + 0.07)], L + 0.34, plane='YZ', mat="white")
    for s in (-1, 1):
        q.box((L + 0.16, 0.08, 0.3), at=(0, s * (W / 2 + 0.04), eave - 0.24), mat="trim")
        q.box((0.08, W + 0.16, 0.3), at=(s * (L / 2 + 0.05), 0, eave - 0.24), mat="trim")
    m.merge(q, at=at, rot=rot)


def livery_bands(m, p0, p1, w, h, mats=("red", "white"), n=5):
    """n sleeves of alternating colour round a member of outside section w x h, from p0 to p1."""
    p0, p1 = Vector(p0), Vector(p1)
    for i in range(n):
        m.beam(p0.lerp(p1, i / n), p0.lerp(p1, (i + 1) / n), w, h, mat=mats[i % len(mats)])


def livery_hazard(m, at, width, height, yaw=0.0, n=5):
    """Yellow and black end plate, facing +X turned by `yaw`; n upright stripes."""
    q = MeshBuf()
    for i in range(n):
        q.box((0.05, width / n, height), at=(0, width * ((i + 0.5) / n - 0.5), 0), mat="dark" if i % 2 else "accent")
    m.merge(q, at=at, rot=(0, 0, yaw))


# ----------------------------------------------------------------------------------------------
# rope stays
# ----------------------------------------------------------------------------------------------
@part("Stay.Rope", show=[{}, dict(length=40, n=2, spacing=3.0, r=0.09)])
def stay_rope(b, length=20.0, n=1, spacing=0.6, r=0.08):
    """Rope stay / pendant: n parallel wire ropes with spelter sockets at both ends, a cross pin at each
    end and (n > 1) spreader bars about every 12 m.  Boom suspensions of BWEs, stackers, ship loaders,
    cranes; hoist rope falls.  Use giants.stay_between(b, p0, p1, ...) to span two points with one.
    ORIGIN: centre of the start pin; the stay runs along +X to x=length.
    Extent: x 0..length, y +-((n-1) spacing/2 + 2 r), z +-2 r.
    Params: length (pin to pin), n (parallel ropes), spacing (between ropes), r (rope radius, >= 0.06 so
      that it survives at 0.1 m/px).
    Sockets: start (origin), end (length, 0, 0), mid."""
    L = float(length)
    n = max(1, int(n))
    ys = [(i - (n - 1) / 2) * spacing for i in range(n)]
    m = b.buf()
    _ropes(m, L, ys, r)
    if n > 1:
        for x in (0.0, L):
            m.tube((x, ys[0] - 2 * r, 0), (x, ys[-1] + 2 * r, 0), r * 1.5, mat="metal", segs=6)
        k = int(L / 12.0)
        for i in range(1, k + 1):
            x = L * i / (k + 1)
            m.beam((x, ys[0], 0), (x, ys[-1], 0), 1.6 * r, 1.6 * r, mat="metal", up=(1, 0, 0))
    b.commit("stay", m)
    b.socket("start", at=(0, 0, 0))
    b.socket("end", at=(L, 0, 0))
    b.socket("mid", at=(L / 2, 0, 0))


def _ropes(m, L, ys, r):
    e = min(0.9, 0.2 * L)
    for y in ys:
        m.tube((e * 0.5, y, 0), (L - e * 0.5, y, 0), r, mat="dark", segs=6)
        m.tube((0, y, 0), (e, y, 0), r * 1.9, mat="metal", segs=6, r2=r * 1.2)
        m.tube((L - e, y, 0), (L, y, 0), r * 1.2, mat="metal", segs=6, r2=r * 1.9)


def stay_aimed(b, name, p0, p1, target, r=0.08, parent=None):
    """The same rope as a rigged object: fixed at p0, it follows and stretches to the rigged object `target`,
    which now stands at p1."""
    L = (Vector(p1) - Vector(p0)).length
    m = b.buf()
    _ropes(m, L, (0.0,), r)
    for v in m.verts:
        v.x /= L
    return b.aimed(name, m, p0, p1, target, parent=parent, stretch=True)


def stay_between(b, p0, p1, n=1, spacing=0.6, r=0.08, parent=None, name=None):
    """Instance a P.Stay.Rope from point p0 to point p1 (in the builder's / parent's space).  With n > 1
    the ropes are spread sideways (horizontally, square to the stay).  Returns the instance object."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    yaw = degrees(atan2(d.y, d.x))
    pitch = degrees(atan2(d.z, hypot(d.x, d.y)))
    c = stay_rope(length=round(d.length, 2), n=n, spacing=round(spacing, 2), r=r)
    return b.add(c, at=p0, rot=(0, -pitch, yaw), name=name, parent=parent)


# ----------------------------------------------------------------------------------------------
# pylon
# ----------------------------------------------------------------------------------------------
@part("Tower.Pylon", show=[{}, dict(height=22, width=7.5, top_width=2.6, leg=1.4, portal_h=9, mount_z=8.5, strut=5.0),
                           dict(height=14, width=5, top_width=2.0, leg=1.0, portal_h=4, lean=12)])
def tower_pylon(b, height=30.0, width=9.0, top_width=3.2, leg=1.7, portal_h=13.0, lean=0.0, mount_z=None,
                mount_w=5.0, strut=0.0, strut_y=None):
    """Stay pylon of a bucket-wheel excavator / stacker / ship loader: two tapered lattice legs standing
    side by side (feet at y=+-width/2) and converging to a sheave head, tied by cross girts and X-bracing
    above a clear portal through which the boom / conveyor passes.  The pylon is a plane frame held fore
    and aft by the stays (front: boom suspension, rear: counterweight boom back-stays); optional raking
    lattice back-struts (strut > 0) turn it into an A-frame seen from the side.
    ORIGIN: centre between the two feet, on the deck they stand on (z=0).
    Extent: x -0.75 leg .. +0.75 leg (+ height*tan(lean); back-struts to -strut), y +-(width/2 + 0.75 leg),
      z 0 .. height + 0.15 leg + 1.4 sheave diameters (sheave d = clamp(0.07 height, 1.0, 2.4)).
    Params: height (deck to the sheave pin), width (foot centre distance), top_width (leg centre distance
      at the head), leg (leg section at the foot; tapers to 60 %), portal_h (clear height below the lowest
      girt), lean (degrees the pylon leans forward, +X), mount_z (None, or the height of a rear cross
      girder with hinge lugs for a counterweight boom: socket 'mount'), mount_w (lug spacing = foot width
      of that boom), strut (0 = none, else the distance behind the legs at which two raking back-struts
      stand on the deck; they meet the legs at 60 % height), strut_y (y of the strut feet; None = width/2).
    The head sheaves are two upturned 3-sheave P.Sheave.Block on the leg tops (y = +-top_width/2).
    Sockets: apex (sheave pin centre, y=0), stay_front / stay_rear (rope tangent points on the sheaves,
      y=0) and stay_front_l / _r, stay_rear_l / _r (the same on each sheave block, y = +-top_width/2),
      foot_l (+Y), foot_r, head (service platform deck, 1.2 m below the head box), mount (hinge pin centre, 0.75 leg behind the
      leg plane; only with mount_z), strut_l / strut_r (strut feet; only with strut)."""
    H = float(height)
    tl = tan(radians(lean))
    ch = _clamp(0.11 * leg, 0.14, 0.3)

    def cl(s, t):
        return Vector((H * t * tl, s * (width / 2 + (top_width / 2 - width / 2) * t), H * t))

    def sec(t):
        return leg * (1 - 0.4 * t)
    m = b.buf()
    nb = max(4, int(round(H / (2.3 * leg))))
    for s in (-1, 1):
        m.truss(cl(s, 0.03), cl(s, 0.97), leg, leg, 0.6 * leg, 0.6 * leg, bays=nb, chord=ch, brace=0.7 * ch,
                up=(1, 0, 0))
        m.box((1.5 * leg, 1.5 * leg, 0.03 * H + 0.05), at=cl(s, 0) + Vector((0, 0, 0)), origin='b')
    # girts + X bracing above the portal
    t0 = min(0.8, portal_h / H)
    ng = max(2, int(round((H - portal_h) / (3.2 * leg))) + 1)
    ts = [t0 + (0.94 - t0) * i / (ng - 1) for i in range(ng)]
    gw = 0.45 * leg
    for i, t in enumerate(ts):
        a, c = cl(-1, t), cl(1, t)
        m.beam(a, c, gw, gw * 1.2, up=(1, 0, 0))
        if i:
            a0, c0 = cl(-1, ts[i - 1]), cl(1, ts[i - 1])
            m.beam(a0, c, 0.5 * gw, 0.5 * gw, up=(1, 0, 0))
            m.beam(c0, a, 0.5 * gw, 0.5 * gw, up=(1, 0, 0))
    # head: cross box, two upturned P.Sheave.Block (one per stay plane), small service platform below
    # the rope fans
    top = cl(0, 1.0)
    sd = _clamp(0.07 * H, 1.0, 2.4)
    sb_c = sheave_block(d=round(sd, 2), n=3)
    zs = H + 0.15 * leg + sock(sb_c, "mount").z
    ysh = 0.5 * top_width
    m.box((0.9 * leg, top_width + 0.8 * leg, 0.7 * leg), at=(top.x, 0, H - 0.2 * leg), mat="trim")
    for y in (-ysh, ysh):
        b.add(sb_c, at=(top.x, y, zs), rot=(180, 0, 0), name="sheaves")
    m.tube((top.x, -ysh, zs), (top.x, ysh, zs), 0.11, mat="metal", segs=6)
    m.box((0.35, 0.35, 0.45), at=(top.x, 0, H + 0.15 * leg + 0.22), mat="beacon")
    pw = top_width + 0.8 * leg
    zp = H - 0.6 * leg - 1.2
    m.box((0.9, pw, 0.06), at=(top.x - 0.45 * leg - 0.45, 0, zp), mat="metal")
    m.handrail([(top.x - 0.45 * leg, -pw / 2, zp), (top.x - 0.45 * leg - 0.9, -pw / 2, zp),
                (top.x - 0.45 * leg - 0.9, pw / 2, zp), (top.x - 0.45 * leg, pw / 2, zp)], post_every=2.5)
    b.socket("head", at=(top.x - 0.45 * leg - 0.45, 0, zp))
    if mount_z is not None:
        t = mount_z / H
        a, c = cl(-1, t), cl(1, t)
        gh = 0.8 * leg
        m.beam(a, c, 0.7 * leg, gh, up=(1, 0, 0))
        px = a.x - 0.75 * leg
        for s in (-1, 1):
            for dy in (-0.32, 0.32):
                m.extrude([(a.x - 0.3 * leg, mount_z - 0.5 * gh), (a.x - 0.3 * leg, mount_z + 0.5 * gh),
                           (px, mount_z + 0.32), (px - 0.32, mount_z), (px, mount_z - 0.32)], 0.1, plane='XZ',
                          at=(0, s * mount_w / 2 + dy, 0))
            # knee from the leg down to the girder end
            m.beam(cl(s, max(0.02, t - 2.0 * leg / H)), Vector((a.x, s * mount_w / 2, mount_z - 0.4 * gh)), 0.3 * leg,
                   0.3 * leg, up=(1, 0, 0))
        m.tube((px, -mount_w / 2 - 0.5, mount_z), (px, mount_w / 2 + 0.5, mount_z), 0.14, mat="metal", segs=6)
        b.socket("mount", at=(px, 0, mount_z))
    if strut:
        sy = width / 2 if strut_y is None else strut_y
        for s, nm in ((1, "strut_l"), (-1, "strut_r")):
            f0 = Vector((-float(strut), s * sy, 0.0))
            m.truss(f0 + Vector((0, 0, 0.15)), cl(s, 0.6) + Vector((-0.3 * leg, 0, 0)), 0.55 * leg, 0.55 * leg,
                    0.4 * leg, 0.4 * leg, bays=max(3, int(round(0.6 * H / (2.6 * leg)))), chord=0.8 * ch,
                    brace=0.55 * ch, up=(0, s, 0))
            m.box((1.1 * leg, 1.1 * leg, 0.2), at=f0, origin='b')
            b.socket(nm, at=f0)
    b.commit("pylon", m)
    b.socket("apex", at=(top.x, 0, zs))
    b.socket("stay_front", at=(top.x + sd / 2 * 0.7, 0, zs + sd / 2 * 0.7))
    b.socket("stay_rear", at=(top.x - sd / 2 * 0.7, 0, zs + sd / 2 * 0.7))
    for sy, k in ((1, "l"), (-1, "r")):
        b.socket("stay_front_" + k, at=(top.x + sd / 2 * 0.7, sy * ysh, zs + sd / 2 * 0.7))
        b.socket("stay_rear_" + k, at=(top.x - sd / 2 * 0.7, sy * ysh, zs + sd / 2 * 0.7))
    b.socket("foot_l", at=cl(1, 0))
    b.socket("foot_r", at=cl(-1, 0))


# ----------------------------------------------------------------------------------------------
# slewing deck
# ----------------------------------------------------------------------------------------------
@part("Deck.Slew", show=[{}, dict(front=7.0, rear=5.0, width=10.0, pivot_z=5.6, hinge_w=3.2, chamfer_front=0.8,
                                  rail_gap=6.0, pad_x=4.5, pad_y=4.6)])
def deck_slew(b, front=5.0, rear=10.0, width=10.0, depth=1.4, pivot_x=-1.0, pivot_z=4.8, hinge_w=3.6,
              hopper=True, chamfer_front=None, rail_gap=0.0, pad_x=None, pad_y=0.0, pad=2.2):
    """Slewing platform of a giant boom machine: a deep plate-girder deck (chamfered plan) that sits on
    the slew ring, with two A-shaped hinge pedestals carrying the luffing boom's foot pin, a central
    transfer hopper on the slew axis and a perimeter handrail.  The pylon, counterweight boom, cabs and
    stairs are added on top by the assembly.
    ORIGIN: the slew axis at the UNDERSIDE of the deck (= P.SlewRing 'top').  Boom side = +X.
    Extent: x -rear..front, y +-width/2 (outrigger pads to +-(pad_y + pad/2)), z 0..depth (+1.1 handrail);
      pedestals up to pivot_z + 0.6.
    Params: front / rear (deck ends from the slew axis), width, depth (girder depth), pivot_x, pivot_z
      (boom foot pin relative to the origin), hinge_w (clear width between the pedestals = width over the
      boom's foot lugs), hopper (central chute hopper under the boom foot), chamfer_front (plan chamfer of
      the two front corners; None = same as the rear ones, min(0.28 width, 2.6); use a small one when a
      pylon stands at the deck front), rail_gap (width of the gap left in the handrail at the deck front,
      centred, so that a boom luffed down does not foul it; 0 = closed), pad_x / pad_y / pad (None, or
      the x and +-y of two pylon feet: where a foot's pad x pad base would overhang the deck side an
      outrigger bracket is added under it).
    Sockets: boom_pivot, top (deck top on the slew axis), front, rear (deck-top edge centres), corner_fl,
      corner_fr, corner_rl, corner_rr (deck-top corners where the chamfers start), hopper (hopper rim centre)."""
    hw = width / 2
    c = min(0.28 * width, 2.6)
    cf = c if chamfer_front is None else min(float(chamfer_front), hw - 0.2)
    plan = [(-rear, -hw + c), (-rear + c, -hw), (front - cf, -hw), (front, -hw + cf),
            (front, hw - cf), (front - cf, hw), (-rear + c, hw), (-rear, hw - c)]
    m = b.buf()
    m.extrude(plan, depth - 0.12, plane='XY', center=False)

    def grow(k):
        return [(x + k * (1 if x > 0 else -1), y + k * (1 if y > 0 else -1)) for x, y in plan]
    m.extrude(grow(0.12), 0.12, plane='XY', at=(0, 0, depth - 0.12), center=False, mat="metal")
    m.extrude(grow(0.08), 0.1, plane='XY', at=(0, 0, 0.0), center=False)
    m.extrude(grow(0.11), 0.35, plane='XY', at=(0, 0, depth - 0.6), center=False, mat="trim")
    # web stiffeners along the two long sides
    n = max(2, int(round((front + rear - c - cf) / 2.5)))
    for i in range(n + 1):
        x = -rear + c + (front + rear - c - cf) * i / n
        for s in (-1, 1):
            m.box((0.1, 0.12, depth - 0.2), at=(x, s * (hw + 0.03), 0.1), origin='b')
    # perimeter handrail, starting and ending at the edges of the gap under the boom
    g = grow(0.02)
    rail = [(x, y, depth) for x, y in g[4:] + g[:4]]         # front-left corner, round the back, front-right
    hg = rail_gap / 2
    if hg <= 0:
        rail = rail + [rail[0]]
    elif hg < hw - cf:
        rail = [(front + 0.02, hg, depth)] + rail + [(front + 0.02, -hg, depth)]
    else:                                                    # the gap takes part of the corner chamfers too
        t = min(1.0, (hg - (hw - cf)) / max(cf, 0.01))
        xg = front - cf * t
        rail = [(xg, min(hg, hw), depth)] + rail[1:-1] + [(xg, -min(hg, hw), depth)]
    m.handrail(rail, post_every=2.5)
    # outrigger brackets under pylon feet that overhang the deck sides
    if pad_x is not None and pad_y + pad / 2 > hw + 0.05:
        yo = pad_y + pad / 2
        for s in (-1, 1):
            m.extrude([(hw - 0.3, depth), (yo, depth), (yo, depth - 0.45), (hw - 0.3, 0.1)], pad, plane='YZ',
                      at=(pad_x, 0, 0), rot=(0, 0, 0) if s > 0 else (0, 0, 180))
            m.box((pad + 0.1, yo - hw + 0.3, 0.1), at=(pad_x, s * (hw - 0.3 + yo) / 2, depth), origin='b', mat="metal")
    # hinge pedestals
    hp = pivot_z - depth
    for s in (-1, 1):
        y = s * (hinge_w / 2 + 0.32)
        # raked back, nothing ahead of the pin: the boom's belt drive / walkway pass beside the pin
        m.extrude([(pivot_x - 0.8 * hp, depth), (pivot_x + 0.55, depth), (pivot_x + 0.5, pivot_z + 0.05),
                   (pivot_x, pivot_z + 0.6), (pivot_x - 0.5, pivot_z + 0.05)], 0.5, plane='XZ', at=(0, y, 0))
        m.cyl(0.5, 0.72, axis='Y', at=(pivot_x, y, pivot_z), mat="metal", segs=10)
        m.beam((pivot_x, y, pivot_z - 0.5), (pivot_x, s * min(hw - 0.4, hinge_w / 2 + 0.32 + 0.5 * hp), depth), 0.35,
               0.35, up=(1, 0, 0))
        m.box((0.8 * hp + 1.0, 0.9, 0.1), at=(pivot_x - 0.4 * hp + 0.3, y, depth), origin='b')
    if hopper:
        hs = min(2.6, hinge_w - 0.5)
        hh = min(1.5, 0.45 * hp)
        m.box((0.5 * hs, 0.5 * hs, hh), at=(0, 0, depth), origin='b', taper=(2.0, 2.0))
        m.box((hs + 0.12, hs + 0.12, 0.1), at=(0, 0, depth + hh), mat="metal")
        m.box((hs - 0.25, hs - 0.25, 0.04), at=(0, 0, depth + hh + 0.06), mat="dark")
        b.socket("hopper", at=(0, 0, depth + hh))
    b.commit("deck", m)
    b.socket("boom_pivot", at=(pivot_x, 0, pivot_z))
    b.socket("top", at=(0, 0, depth))
    b.socket("front", at=(front, 0, depth))
    b.socket("rear", at=(-rear, 0, depth))
    b.socket("corner_fl", at=(front - cf, hw, depth))
    b.socket("corner_fr", at=(front - cf, -hw, depth))
    b.socket("corner_rl", at=(-rear + c, hw, depth))
    b.socket("corner_rr", at=(-rear + c, -hw, depth))


# ----------------------------------------------------------------------------------------------
# ring girder / substructures
# ----------------------------------------------------------------------------------------------
def _ring_girder(m, d, w, h, z0, n=16, mat="body"):
    """Polygonal box ring: mean diameter d, radial width w, depth h, bottom at z0."""
    ro, ri = d / 2 + w / 2, d / 2 - w / 2
    v, f = [], []
    for i in range(n):
        a = 2 * pi * (i + 0.5) / n
        ca, sa = cos(a), sin(a)
        v += [(ro * ca, ro * sa, z0), (ro * ca, ro * sa, z0 + h), (ri * ca, ri * sa, z0 + h), (ri * ca, ri * sa, z0)]
    for i in range(n):
        a, c = 4 * i, 4 * ((i + 1) % n)
        f += [(a, c, c + 1, a + 1), (a + 1, c + 1, c + 2, a + 2), (a + 2, c + 2, c + 3, a + 3), (a + 3, c + 3, c, a)]
    m.raw(v, f, mat=mat)
    for i in range(n):                                   # outside web stiffeners + flange lips
        a = 2 * pi * (i + 0.5) / n
        m.box((0.12, 0.12, h), at=((ro + 0.03) * cos(a), (ro + 0.03) * sin(a), z0 + h / 2), rot=(0, 0, degrees(a)))
    return ro


def _ring_walkway(m, ro, z, n=16):
    """Service walkway (0.95 m plate + handrail) round the outside of a polygonal ring of outer radius ro,
    deck level z.  Shared by P.Girder.Ring and P.Substructure.Tripod."""
    rw = (ro + 0.95) / cos(pi / n)
    ri = ro / cos(pi / n)
    v, f, pts = [], [], []
    for i in range(n):
        a = 2 * pi * (i + 0.5) / n
        v += [(ri * cos(a), ri * sin(a), z), (rw * cos(a), rw * sin(a), z)]
        pts.append((rw * cos(a), rw * sin(a), z))
    for i in range(n):
        a, c = 2 * i, 2 * ((i + 1) % n)
        f += [(a, a + 1, c + 1, c), (c, c + 1, a + 1, a)]
    m.raw(v, f, mat="metal")
    m.handrail(pts + [pts[0]], post_every=3.0)


@part("Girder.Ring", show=[{}, dict(d=6.0, w=1.0, h=1.0, walkway=False)])
def girder_ring(b, d=8.0, w=1.4, h=1.4, walkway=True):
    """Ring girder: the polygonal box ring under a big slew ring (portal tops of stacker-reclaimers and
    ship loaders, BWE substructures), with an outside service walkway and handrail.
    ORIGIN: ring centre at the UNDERSIDE.  Axis Z.
    Extent: radius d/2 + w/2 (+1.0 walkway), z 0..h (+1.1 handrail).
    Params: d (mean diameter = the slew ring's diameter), w (radial width), h (depth), walkway.
    Sockets: top (0, 0, h: the P.SlewRing sits here), bottom."""
    m = b.buf()
    n = 16
    ro = _ring_girder(m, d, w, h, 0.0, n)
    if walkway:
        _ring_walkway(m, ro, h - 0.05, n)
    b.commit("ring", m)
    b.socket("top", at=(0, 0, h))
    b.socket("bottom", at=(0, 0, 0))


@part("Substructure.Tripod", show=[{}])
def substructure_tripod(b, ring_d=10.0, height=8.0, clear=4.0, front_x=6.0, front_y=10.0, rear_x=-11.0,
                        ring_h=2.2):
    """Lower structure of a bucket-wheel excavator / spreader: a ring girder carrying the main slew ring,
    standing on THREE support points (statically determinate) through deep box arms, the three feet tied
    together by a triangle of box girders.  Each foot is a ball pedestal that rests on the pivot of a
    crawler group (A.Crawler.Twin).  Two feet in front (+X, at y=+-front_y), one at the rear on the
    centreline.
    ORIGIN: ground, on the slew axis.
    Extent: x rear_x-1 .. front_x+1, y +-(front_y+1), z clear..height (+1.1 handrail).
    Params: ring_d (mean ring diameter = slew ring diameter), height (top of the ring girder above
      ground), clear (height of the three support points = the crawler groups' 'pivot' sockets),
      front_x, front_y, rear_x (support positions), ring_h (ring girder depth).
    Sockets: slew (0, 0, height: P.SlewRing sits here), support_fl, support_fr, support_r (at z=clear)."""
    m = b.buf()
    rw = 1.8
    z0 = height - ring_h
    ro = _ring_girder(m, ring_d, rw, ring_h, z0, 16)
    _ring_walkway(m, ro, height - 0.05, 16)
    sup = {"support_fl": Vector((front_x, front_y, clear)), "support_fr": Vector((front_x, -front_y, clear)),
           "support_r": Vector((rear_x, 0, clear))}
    zt = clear + 1.1                                      # tie girder centre level
    for k, p in sup.items():
        a = atan2(p.y, p.x)
        r = ring_d / 2
        top = Vector((r * cos(a), r * sin(a), z0 + ring_h * 0.5))
        foot = Vector((p.x, p.y, zt + 0.2))
        m.beam(top, foot, 1.7, 2.0, up=(0, 0, 1))
        # second, steeper web from the ring underside to the foot for a tapered look
        m.beam(Vector((r * cos(a), r * sin(a), z0 + 0.1)), Vector((p.x, p.y, zt - 0.3)), 1.3, 0.5, up=(0, 0, 1))
        m.cyl(1.25, 1.9, axis='Z', at=(p.x, p.y, zt), segs=10)
        m.cyl(0.8, 0.5, axis='Z', at=(p.x, p.y, clear + 0.2), mat="metal", segs=10)
        m.cyl(1.45, 0.14, axis='Z', at=(p.x, p.y, zt + 0.95), segs=10)
        b.socket(k, at=p)
    ks = list(sup.values())
    for i in range(3):
        m.beam(Vector((ks[i].x, ks[i].y, zt)), Vector((ks[(i + 1) % 3].x, ks[(i + 1) % 3].y, zt)), 1.0, 1.5)
    # spokes inside the ring + centre chute column
    for i in range(4):
        a = pi / 4 + pi / 2 * i
        m.beam((0.9 * cos(a), 0.9 * sin(a), z0 + ring_h / 2), ((ring_d / 2 - 0.8) * cos(a), (ring_d / 2 - 0.8) * sin(a),
                                                                z0 + ring_h / 2), 0.6, ring_h * 0.8)
    m.cyl(1.2, ring_h, axis='Z', at=(0, 0, z0 + ring_h / 2), segs=10)
    b.commit("substructure", m)
    b.socket("slew", at=(0, 0, height))


# ----------------------------------------------------------------------------------------------
# ship-loader spout
# ----------------------------------------------------------------------------------------------
@part("Spout.Loader", show=[{}, dict(drop=18, d=2.0)])
def spout_loader(b, drop=12.0, d=1.6):
    """Ship-loader loading spout: head hood that the boom belt throws into, a vertical telescopic chute
    of three nested tubes with flange rings and hoist ropes, and a rotating trimming spoon (deflector)
    at the bottom that throws the material sideways into the hold corners.
    ORIGIN: the inlet = the boom conveyor's discharge point (A.Boom.Conveyor 'tip'); the belt arrives
      from -X.  Hangs straight down (attach it un-rotated, whatever the boom luff).
    Extent: x -0.7 d .. +1.1 d, y +-0.75 d, z -drop .. +1.0 d.
    Params: drop (inlet down to the spoon outlet), d (chute diameter).
    Rig: joint spout (up: 0 = as built, + pulls the lower tube and spoon up), spout2 (middle tube, half as far),
      point tip (spoon mouth).
    Sockets: inlet (origin), outlet (centre of the spoon mouth), top."""
    D = float(drop)
    cx = 0.35 * d
    m = b.buf()
    # hood
    m.loft([[(cx - 0.9 * d, -0.7 * d, -0.5 * d), (cx + 0.7 * d, -0.7 * d, -0.5 * d), (cx + 0.7 * d, 0.7 * d, -0.5 * d),
             (cx - 0.9 * d, 0.7 * d, -0.5 * d)],
            [(cx - 0.9 * d, -0.7 * d, 0.6 * d), (cx + 0.7 * d, -0.7 * d, 0.6 * d), (cx + 0.7 * d, 0.7 * d, 0.6 * d),
             (cx - 0.9 * d, 0.7 * d, 0.6 * d)],
            [(cx - 0.9 * d, -0.7 * d, 1.0 * d), (cx + 0.2 * d, -0.7 * d, 1.0 * d), (cx + 0.2 * d, 0.7 * d, 1.0 * d),
             (cx - 0.9 * d, 0.7 * d, 1.0 * d)]])
    m.box((1.6 * d + 0.08, 1.4 * d + 0.08, 0.2 * d), at=(cx - 0.1 * d, 0, -0.3 * d), mat="trim")
    m.box((0.05, 1.2 * d, 0.9 * d), at=(cx - 0.9 * d - 0.01, 0, 0.25 * d), mat="dark")
    m.box((0.6 * d, 0.6 * d, 0.5 * d), at=(cx, 0, -0.5 * d), origin='b', rot=(180, 0, 0), taper=(1.9, 1.9))
    zt, zb = -0.95 * d, -D + 1.3 * d
    seg = (zt - zb) / 3
    m.cyl(d / 2 + 0.2, 0.16, axis='Z', at=(cx, 0, zt), mat="metal", segs=12)
    lo, hi = -2.0, 2 * (seg - 0.4)                       # paying out .. pulled up
    js = [None, b.joint("spout2", "up", min=lo / 2, max=hi / 2, rate=0.3, follow="spout", ratio=0.5),
          b.joint("spout", "up", min=lo, max=hi, rate=0.6)]
    bufs = [m, b.buf(), b.buf()]
    for i in range(3):                                   # the lower tubes reach on up inside the one above
        r = d / 2 * (1.0 - 0.1 * i)
        z1, z0 = zt - seg * i + (1.2 if i else 0.0), zt - seg * (i + 1) - 0.15
        bufs[i].cyl(r, z1 - z0, axis='Z', at=(cx, 0, (z0 + z1) / 2), segs=12, mat="trim" if i == 1 else "body")
        bufs[i].cyl(r + 0.12, 0.14, axis='Z', at=(cx, 0, z0 + 0.07), mat="metal", segs=12)
    rope = b.buf()
    rope.tube((0, 0, 0), (1, 0, 0), 0.06, mat="dark", segs=5)
    for s, k in ((-1, "r"), (1, "l")):                   # hoist ropes
        end = (cx, s * (d / 2 + 0.05), zb + 0.1)
        b.rig(b.empty("spout_end_" + k, at=end, parent=js[2]), name="spout_end_" + k)
        rope = b.aimed("spout_rope_" + k, rope, (cx, s * (d / 2 + 0.22), 0.6 * d), end, "spout_end_" + k, stretch=True)
    # trimming spoon: slew bearing + curved deflector
    n = bufs[2]
    n.cyl(0.46 * d, 0.3 * d, axis='Z', at=(cx, 0, zb - 0.15 * d), mat="metal", segs=12)
    prof = [(-0.42 * d, -0.3 * d), (0.42 * d, -0.3 * d), (0.62 * d, -0.75 * d), (1.0 * d, -1.05 * d), (0.9 * d, -1.3 * d),
            (0.3 * d, -1.15 * d), (-0.42 * d, -0.7 * d)]
    n.extrude([(x, z) for x, z in prof], 0.84 * d, plane='XZ', at=(cx, 0, zb))
    n.box((0.05, 0.7 * d, 0.3 * d), at=(cx + 0.97 * d, 0, zb - 1.17 * d), rot=(0, -22, 0), mat="dark")
    b.commit("spout_middle", bufs[1], parent=js[1])
    b.commit("spout_lower", n, parent=js[2])
    b.rig(b.empty("tip", at=(cx + 0.95 * d, 0, -D), parent=js[2]), name="tip")
    b.commit("spout", m)
    b.socket("inlet", at=(0, 0, 0))
    b.socket("outlet", at=(cx + 0.95 * d, 0, -D))
    b.socket("top", at=(cx - 0.35 * d, 0, 1.0 * d))
