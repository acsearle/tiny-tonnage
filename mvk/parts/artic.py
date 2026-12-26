"""Frames of articulated-steer earthmoving machines (and other special mining machine frames).

  P.Frame.Articulated.Front   wheel-loader front frame: axle box, loader tower, hitch jaws, fenders
  P.Frame.Articulated.Rear    wheel-loader rear frame: hitch post, rails, engine hood, counterweight,
                              fenders / platforms, ladders
  P.Frame.ADT.Front           articulated dump truck tractor unit (hood, fenders, cab deck, hitch)
  P.Frame.ADT.Rear            articulated dump truck rear frame (rails, bogie beams, body hinge)
  P.Frame.SurfaceMiner        continuous surface miner main frame (drum housing, leg columns, deck)
  P.Frame.Grader              motor grader frame (tandem cases, engine hood, gooseneck, front axle)
  P.Blade.Grader              motor grader drawbar + circle + moldboard
  P.Counterweight.Tail        body-coloured cast tail counterweight (loaders, wheel dozers)

Ladders, exhaust stacks and side tanks on these frames are instances of P.Ladder, P.Exhaust.Stack and
P.Tank.Fuel (real-size, so rungs stay 0.4 m apart on every machine size).

Conventions for articulated frames: ORIGIN on the articulation (hitch pin) axis at GROUND level; the
front frame extends +X, the rear frame -X, so a vehicle places both at the same point and yaws them
about Z for steering.  All frames export 'hitch', 'axle*' and 'steer_l' / 'steer_r' (pins of the
steering cylinders that span the joint; the vehicle draws those rams).
"""
from math import sin, cos, radians, sqrt
from mathutils import Vector
from mvk.core import part, STD, sock, dims
from mvk.parts.structures import ladder
from mvk.parts.chassis import exhaust_stack, tank_fuel

EM_D, EM_W = STD["EM_TIRE_D"], STD["EM_TIRE_W"]


def artic_levels(scale=1.0, tyre_d=EM_D):
    """Shared heights (above ground) of the loader frames so that front and rear halves mate:
    zl / zu = underside of the lower hitch plate / top of the upper hitch plate (= frame top),
    zs = steering cylinder pin height, zpad = top of the P.Axle.EM mounting pads, zbowl = top of the
    axle's differential bowl."""
    k = tyre_d / EM_D
    R = tyre_d / 2
    zpad = R + 0.354 * k
    zl = 0.85 * R
    zu = zpad + 0.30 * scale
    return dict(k=k, R=R, zpad=zpad, zbowl=R + 0.45 * k, zl=zl, zu=zu, zs=zl + 0.5 * (zu - zl))


def _arc_plate(m, cx, cz, r, angles, y0, y1, t=0.04, mat="body"):
    """Faceted fender plate: flat strips through the points at `angles` (deg, 0 = +X, 90 = up) on a
    circle of radius r about (cx, cz), spanning y0..y1."""
    pts = [(cx + r * cos(radians(a)), cz + r * sin(radians(a))) for a in angles]
    yc, w = (y0 + y1) / 2, abs(y1 - y0)
    for (xa, za), (xb, zb) in zip(pts[:-1], pts[1:]):
        m.beam((xa, yc, za), (xb, yc, zb), w, t, mat=mat, up=(0, 0, 1) if abs(xb - xa) > 1e-3 else (1, 0, 0))
    return pts


def _hood(m, x0, x1, half_w, z0, z_top, drop=0.0, ch=0.2, mid=None):
    """Engine hood with chamfered top edges: section half_w wide from z0 up to z_top at x0, falling by
    `drop` towards x1.  mid = optional (x, top z) of an intermediate section (a knee in the top line)."""
    def sec(x, top):
        return [(x, -half_w, z0), (x, -half_w, top - ch), (x, -half_w + ch, top), (x, half_w - ch, top),
                (x, half_w, top - ch), (x, half_w, z0)]
    m.loft([sec(x0, z_top)] + ([sec(*mid)] if mid else []) + [sec(x1, z_top - drop)])


def _hood_trim(m, pts, w, half_w=0.0, z=0.0, h=0.0):
    """Second colour on a hood: an anti-glare panel w wide along its top line pts [(x, z), ...], and a stripe h high at z
    down both sides (at |y| = half_w)."""
    for (xa, za), (xb, zb) in zip(pts[:-1], pts[1:]):
        m.beam((xa, 0, za), (xb, 0, zb), w, 0.05, mat="trim")
    for sy in (1, -1) if h else ():
        m.box((abs(pts[0][0] - pts[-1][0]) - 0.06, 0.04, h), at=((pts[0][0] + pts[-1][0]) / 2, sy * half_w, z), mat="trim")


def _side_ladder(b, name, x, y, z0, z1, sy):
    """Instance a P.Ladder (no cage, real-size rungs) on a side face: wall plane at |y|, facing outwards
    (sy = +1 left, -1 right), foot at z0, landing at z1.  Its stiles run 1 m past the landing as grab rails."""
    return b.add(ladder(height=round(z1 - z0, 2), cage=False), at=(x, sy * y, z0), rot=(0, 0, 90 * sy), name=name)


def _stack(b, x, y, z, height, scale=1.0, name="exhaust"):
    """Instance a P.Exhaust.Stack (muffler can + raked stack) standing on a hood: stack centre at (x, y),
    muffler base at z, tip `height` (x scale) above z.  Returns the tip point."""
    h = round(height / scale + 0.28, 2)
    b.add(exhaust_stack(height=h, shield=False), at=(x, y - 0.24 * scale, z - 0.28 * scale), scale=scale, name=name)
    return (x - 0.1 * scale, y, z + height)


def _side_tank(b, name, x0, x1, y, z_top, d, sy):
    """Instance a rectangular P.Tank.Fuel hanging on a frame side: x0..x1, inner face at |y|, top at z_top,
    section height d (0.9 d wide)."""
    return b.add(tank_fuel(length=round(abs(x1 - x0), 2), d=round(d, 2), shape='rect', step=False),
                 at=((x0 + x1) / 2, sy * y, z_top), scale=(1, sy, 1), name=name)


@part("Counterweight.Tail", show=[{}, dict(length=1.28, width=3.2, height=1.5)])
def counterweight_tail(b, length=0.8, width=2.0, height=0.9, lights=True):
    """Body-coloured cast tail counterweight of a wheel loader / wheel dozer / grader: one casting as
    wide as the rear frame, wrapped under the radiator guard, with chamfered rear corners, an undercut
    lower edge (departure angle), a recessed tow-pin pocket and two tail-light boxes.
    ORIGIN: centre of the bottom face; +X = the face bolted to the machine, -X = the tail face.
    Extent: x +-length/2, y +-width/2, z 0..height.
    Params: length (fore-aft), width, height, lights (tail-light boxes on the tail face).
    SOCKETS: top (top centre: the hood / grille stands here), front (+X face centre), rear (tow pin on
    the tail face, rotated 180)."""
    L, W, H = float(length), float(width), float(height)
    c = min(0.35 * L, 0.3)
    u = 0.3 * L

    def ring(z, cut):
        x0 = -L / 2 + cut
        return [(L / 2, -W / 2, z), (L / 2, W / 2, z), (x0 + c, W / 2, z), (x0, W / 2 - c, z), (x0, -W / 2 + c, z),
                (x0 + c, -W / 2, z)]
    m = b.buf()
    m.loft([ring(0.0, u), ring(0.4 * H, 0.0), ring(H, 0.0)])
    m.box((0.06, min(0.6, 0.3 * W), 0.3 * H), at=(-L / 2 - 0.005, 0, 0.55 * H), mat="dark")          # tow-pin pocket
    m.cyl(0.05, 0.3 * H, axis='Z', at=(-L / 2 - 0.05, 0, 0.55 * H), mat="metal", segs=6)
    if lights:
        for sy in (1, -1):
            m.box((0.06, 0.22, 0.2), at=(-L / 2 - 0.01, sy * (W / 2 - c - 0.2), H - 0.22), mat="red")
    b.commit("weight", m)
    b.socket("top", at=(0, 0, H))
    b.socket("front", at=(L / 2, 0, H / 2))
    b.socket("rear", at=(-L / 2, 0, 0.55 * H), rot=(0, 0, 180))


# ----------------------------------------------------------------------------------------------
# wheel loader
# ----------------------------------------------------------------------------------------------
@part("Frame.Articulated.Front", show=[{}, dict(scale=1.6, axle_x=2.95, tyre_d=3.0, tyre_w=1.15, track=3.6)])
def frame_articulated_front(b, scale=1.0, axle_x=1.65, tyre_d=EM_D, tyre_w=EM_W, track=2.4, pivot_z=None,
                            fenders=True):
    """Front frame of an articulated wheel loader (CAT 966 class at scale 1; 988 ~1.3; 992 ~1.6): box
    girder sitting on the front axle pads and dropping to the hitch behind it, loader tower (two
    plates with the lift-arm pivot pin, tilt-cylinder cross tube, lift-cylinder brackets on the box
    sides), upper + lower hitch jaws with pins, steering-cylinder lugs, plate fenders over the tyres
    with work lights.
    ORIGIN: articulation axis at GROUND level; frame extends +X.
    Extent: x -0.28 s .. axle_x + tyre radius (fenders) ; y +-(track + tyre_w)/2; z 0.85 R .. pivot_z + 0.3 s.
    Params: scale s (structural sizes; matches A.Arm.Loader(length=3.2 s)); axle_x hitch -> axle;
    tyre_d / tyre_w / track of the P.Axle.EM it sits on (pass the same values to the axle); pivot_z
    lift-arm pivot height above ground (None = 2.44 s = what A.Arm.Loader's 'ground' socket needs);
    fenders.
    SOCKETS: hitch (articulation axis at mid height), axle (axle centre, z = tyre radius), arm_pivot
    (attach A.Arm.Loader by its origin; 0.45 s behind the axle), ram_lift_base_l/_r and ram_tilt_base
    (= the same-named sockets of A.Arm.Loader when it sits on arm_pivot), steer_l / steer_r (rod-end
    pins of the steering cylinders), light_l / light_r (fender front)."""
    s = scale
    L = artic_levels(s, tyre_d)
    k, R, zpad, zl, zu = L["k"], L["R"], L["zpad"], L["zl"], L["zu"]
    xa = axle_x
    hw = 0.46 * s
    xp = xa - 0.45 * s
    zpv = 2.44 * s if pivot_z is None else pivot_z
    y_in = track / 2 - tyre_w / 2
    y_out = track / 2 + tyre_w / 2
    m = b.buf()
    # main box girder: shallow over the axle, deep behind it down to the lower hitch
    xk = max(0.6 * s, xa - 0.75 * k)
    prof = [(0.28 * s, zl), (xk, zl), (min(xa - 0.3 * k, xk + 0.25 * k), zpad), (xa + 0.62 * s, zpad),
            (xa + 0.62 * s, zu - 0.12 * s), (xa + 0.45 * s, zu), (0.28 * s, zu)]
    m.extrude(prof, 2 * hw, plane='XZ')
    m.box((0.46 * k, 0.5 * track + 0.32 * k, 0.05), at=(xa, 0, zpad), origin='b', mat="metal")   # axle foot plate
    # hitch jaws + pins
    for z0 in (zu - 0.09 * s, zl):
        m.extrude([(0.30 * s, -0.42 * s), (-0.10 * s, -0.34 * s), (-0.28 * s, -0.16 * s), (-0.28 * s, 0.16 * s),
                   (-0.10 * s, 0.34 * s), (0.30 * s, 0.42 * s)], 0.09 * s, plane='XY', at=(0, 0, z0), center=False)
        m.cyl(0.085 * s, 0.34 * s, axis='Z', at=(0, 0, z0 + 0.045 * s), mat="metal", segs=8)
    # steering cylinder lugs
    for sy in (1, -1):
        m.box((0.22 * s, 0.14 * s, 0.2 * s), at=(0.39 * s, sy * (hw + 0.06 * s), L["zs"]), mat="metal")
    # loader tower
    zt = zpv + 0.17 * s
    tw = [(0.32 * s, zu), (xp - 0.5 * s, zt), (xp + 0.28 * s, zt), (xp + 0.85 * s, zu)]
    for sy in (1, -1):
        m.extrude(tw, 0.14 * s, plane='XZ', at=(0, sy * 0.36 * s, 0))
        m.cyl(0.19 * s, 0.17 * s, axis='Y', at=(xp, sy * 0.37 * s, zpv), segs=10)
        m.cyl(0.14 * s, 0.05 * s, axis='Y', at=(xp, sy * 0.75 * s, zpv), mat="metal", segs=8)
        m.box((0.36 * s, 0.30 * s, 0.36 * s), at=(xp, sy * (hw + 0.13 * s), zpv - 0.85 * s))     # lift cyl bracket
    m.tube((xp, -0.75 * s, zpv), (xp, 0.75 * s, zpv), 0.09 * s, mat="metal", segs=8)
    a, e = Vector((0.39 * s, 0, zu)), Vector((xp - 0.42 * s, 0, zt - 0.03 * s))
    m.beam(a, a.lerp(e, 0.8), 0.6 * s, 0.07 * s)                                               # rear web
    m.tube((xp + 0.15 * s, -0.3 * s, zpv + 0.10 * s), (xp + 0.15 * s, 0.3 * s, zpv + 0.10 * s), 0.075 * s,
           mat="metal", segs=8)                                                               # tilt cyl cross tube
    if fenders:
        rf = R + 0.10 * k
        y0, y1 = y_in + 0.02, y_out - 0.06 * k
        for sy in (1, -1):
            pts = _arc_plate(m, xa, R, rf, (172, 138, 104, 70), sy * y0, sy * y1, t=0.05)
            xb = xa - 0.62 * k
            zb = R + sqrt(max(0.01, rf * rf - (0.62 * k) ** 2)) - 0.08
            m.beam((xb, sy * 0.4 * s, zb), (xb, sy * (y0 + 0.15), zb), 0.16 * s, 0.10 * s)     # fender bracket
            m.box((0.10, 0.22, 0.16), at=(pts[-1][0] - 0.02, sy * (y0 + y1) / 2, pts[-1][1] + 0.10), mat="lens")
            sd = "l" if sy > 0 else "r"
            b.socket("light_" + sd, at=(pts[-1][0], sy * (y0 + y1) / 2, pts[-1][1] + 0.1))
            b.light("head_" + sd, "head", at=(pts[-1][0] + 0.06, sy * (y0 + y1) / 2, pts[-1][1] + 0.1), pitch=-12)
    b.commit("frame", m)
    b.socket("hitch", at=(0, 0, (zl + zu) / 2))
    b.socket("axle", at=(xa, 0, R))
    b.socket("arm_pivot", at=(xp, 0, zpv))
    b.socket("ram_lift_base_l", at=(xp, 0.6 * s, zpv - 0.85 * s))
    b.socket("ram_lift_base_r", at=(xp, -0.6 * s, zpv - 0.85 * s))
    b.socket("ram_tilt_base", at=(xp + 0.15 * s, 0, zpv + 0.10 * s))
    b.socket("steer_l", at=(0.39 * s, hw + 0.06 * s, L["zs"]))
    b.socket("steer_r", at=(0.39 * s, -(hw + 0.06 * s), L["zs"]))


@part("Frame.Articulated.Rear", show=[{}, dict(scale=1.6, axle_x=2.95, tyre_d=3.0, tyre_w=1.15, track=3.6)])
def frame_articulated_rear(b, scale=1.0, axle_x=1.65, tyre_d=EM_D, tyre_w=EM_W, track=2.4, overhang=2.2,
                           cab_z=None):
    """Rear frame of an articulated wheel loader (CAT 966 class at scale 1; 992 ~1.6): hitch post with
    upper / lower tongues (they sit inside the jaws of P.Frame.Articulated.Front), box frame arching
    over the oscillating rear axle, cab pedestal, engine hood with chamfered top running back to the
    radiator grille at the tail, side louvres, air pre-cleaner, plate fenders over the rear tyres,
    cab-side platforms (front outer corners chamfered for steering clearance) and (large machines)
    handrails.  Instanced kit parts: P.Counterweight.Tail under the radiator guard (body colour, no
    wider than the frame + fenders), P.Exhaust.Stack on the hood, a P.Tank.Fuel(rect) under each
    platform and a P.Ladder each side.
    ORIGIN: articulation axis at GROUND level; frame extends -X.
    Extent: x +0.24 s .. -(axle_x + overhang s); y +-(track + tyre_w)/2; z 0.85 R .. hood top
    (frame top + 1.05 s) + exhaust 0.85 s.
    Params: scale s; axle_x hitch -> rear axle; tyre_d / tyre_w / track of its P.Axle.EM; overhang
    (rear axle -> tail, in units of s); cab_z = cab floor height (None: sunk 0.3 s into the frame at
    scale 1, on a progressively higher pedestal for bigger machines: 1.85 at 1.3, 3.25 at 1.6).
    SOCKETS: hitch, axle (axle centre), cab (cab floor centre: attach P.Cab.Operator(style='loader')
    by its origin; the cab sits just behind the hitch post so the halves clear at full steer),
    steer_l / steer_r (barrel-end pins of the steering cylinders), hood (hood top centre), exhaust
    (stack tip), rear (tow pin on the counterweight tail face, rotated 180)."""
    s = scale
    L = artic_levels(s, tyre_d)
    k, R, zl, zu, zbowl = L["k"], L["R"], L["zl"], L["zu"], L["zbowl"]
    xr = -axle_x
    x_end = xr - overhang * s
    hw = 0.45 * s
    y_in = track / 2 - tyre_w / 2
    y_out = track / 2 + tyre_w / 2
    zax = zbowl + 0.02
    cab_len, cab_hw = 1.9, 0.8
    if cab_z is None:
        cab_z = zu - 0.3 * s + 0.9 * (s - 1.0) + 2.2 * max(0.0, s - 1.3)
    xc = -cab_len / 2 - 0.12 * s              # cab centre: front face just behind the hitch axis
    cw_l = 0.8 * s
    m = b.buf()
    # hitch post + tongues
    m.box((0.26 * s, 0.8 * s, zu - zl), at=(-0.42 * s, 0, zl), origin='b')
    for z0 in (zu - 0.20 * s, zl + 0.11 * s):
        m.extrude([(-0.5 * s, -0.36 * s), (0.08 * s, -0.3 * s), (0.24 * s, -0.14 * s), (0.24 * s, 0.14 * s),
                   (0.08 * s, 0.3 * s), (-0.5 * s, 0.36 * s)], 0.09 * s, plane='XY', at=(0, 0, z0), center=False)
    # main frame
    xk = min(-0.9 * s, xr + 0.75 * k)
    prof = [(-0.5 * s, zl), (xk, zl), (max(xr + 0.3 * k, xk - 0.25 * k), zax), (x_end + cw_l, zax),
            (x_end + cw_l, zu), (-0.5 * s, zu)]
    m.extrude(prof, 2 * hw, plane='XZ')
    m.cyl(0.2 * k, 0.5 * k, axis='X', at=(xr, 0, zax), mat="metal", segs=8)          # oscillation trunnion
    xtl = xr - R - 0.08                                                             # engine end frame behind the tyres
    m.box((xtl - x_end - cw_l + 0.1, 1.6 * s, zu - zax + 0.2 * s), at=((xtl + x_end + cw_l - 0.1) / 2, 0, zax - 0.2 * s), origin='b')
    for sy in (1, -1):
        m.box((0.22 * s, 0.14 * s, 0.2 * s), at=(-1.05 * s, sy * (hw + 0.05 * s), L["zs"]), mat="metal")
    # cab pedestal
    if cab_z > zu + 0.03:
        m.box((cab_len - 0.2, 2 * cab_hw - 0.2, cab_z - zu), at=(xc - 0.05, 0, zu), origin='b')
    # engine hood, running back over the counterweight to the radiator grille at the tail
    xh0, xh1 = xc - cab_len / 2 - 0.06, x_end + 0.15 * s
    hh = 0.80 * s
    zt = zu + 1.05 * s
    _hood(m, xh0, xh1, hh, zu, zt, drop=0.14 * s, ch=0.2 * s)
    _hood_trim(m, [(xh0, zt), (xh1, zt - 0.14 * s)], 0.46 * s, hh, zu + 0.11 * s, 0.14 * s)
    hl = xh0 - xh1
    m.box((0.04, 2 * hh - 0.3 * s, zt - zu - 0.5 * s), at=(xh1 - 0.02, 0, zu + 0.2 * s), origin='b', mat="dark")
    for sy in (1, -1):
        m.box((hl * 0.55, 0.03, 0.5 * s), at=(xh1 + hl * 0.42, sy * (hh + 0.015), zu + 0.22 * s), origin='b',
              mat="dark")
    xs = xh0 - 0.32 * hl
    m.cyl(0.15 * s, 0.3 * s, axis='Z', at=(xs, 0.38 * s, zt + 0.22 * s), mat="metal", segs=8)     # air pre-cleaner
    m.tube((xs, 0.38 * s, zt - 0.05), (xs, 0.38 * s, zt + 0.1 * s), 0.07 * s, mat="metal", segs=6)
    # fenders over the rear tyres (running forward as the cab-side platform)
    zf = 2 * R + 0.08 * k
    rf = R + 0.08 * k
    fx0, fx1 = xr + 0.62 * k, xr - 0.62 * k
    yi = min(hh, y_in) - 0.02
    zp = max(cab_z, zl + 0.8)                  # platform level beside the cab
    xt = xr + R + 0.06                         # front edge of the rear tyre
    big = abs(zf - zp) < 0.35 and s > 1.2      # fender ~ level with the cab floor: one continuous walkway
    px0, px1 = xc + cab_len / 2 + 0.1, min(xt, xc + cab_len / 2 - 0.55)
    if big:
        px1 = xr + 1.02 * k
    ya, yb = cab_hw - 0.02, y_out
    cc = min(0.3, 0.5 * (yb - ya))
    tx0, tx1 = px0 - 0.25, min(xt - 0.05, px0 - 0.85)
    td = min(zp - 0.13 - zl, (y_out - 0.45 - hw) / 0.9)
    for sy in (1, -1):
        yc, w = sy * (yi + y_out) / 2, y_out - yi
        m.box((fx0 - fx1, w, 0.05), at=((fx0 + fx1) / 2, yc, zf - 0.05), origin='b')
        m.beam((fx1, yc, zf - 0.025), (xr - 1.02 * k, yc, R + 0.55 * k), w, 0.05)
        fz = zp if big else R + 0.55 * k
        m.beam((fx0, yc, zf - 0.025), (xr + 1.02 * k, yc, fz), w, 0.05)
        m.beam((xr, sy * hw, zu - 0.1 * s), (xr, sy * (yi + 0.2), zf - 0.1), 0.2 * s, 0.1 * s)   # fender bracket
        # platform beside the cab (front outer corner chamfered), tank under it, ladder
        m.extrude([(px1, sy * ya), (px0, sy * ya), (px0, sy * (yb - cc)), (px0 - cc, sy * yb), (px1, sy * yb)], 0.06,
                  plane='XY', at=(0, 0, zp - 0.06), center=False, mat="dark")
        m.beam((tx0 - 0.1, sy * hw, zp - 0.12), (tx0 - 0.1, sy * (yb - 0.1), zp - 0.12), 0.12, 0.12)   # platform outrigger
        sd = "l" if sy > 0 else "r"
        _side_tank(b, "tank_" + sd, tx0, tx1, hw, zp - 0.1, td, sy)
        _side_ladder(b, "ladder_" + sd, (tx0 + tx1) / 2 - 0.05, y_out - 0.24, 0.45, zp, sy)
        if big:
            m.handrail([(px0 - cc - 0.04, sy * (yb - 0.04), zp), ((tx0 + tx1) / 2 + 0.3, sy * (yb - 0.04), zp)], h=1.0,
                       post_every=1.4)
            m.handrail([((tx0 + tx1) / 2 - 0.4, sy * (yb - 0.04), zp), (px1 + 0.3, sy * (yb - 0.04), zp)], h=1.0,
                       post_every=1.4)
            m.handrail([(fx0, sy * (yb - 0.04), zf), (fx1, sy * (yb - 0.04), zf)], h=1.0, post_every=1.6)
    b.commit("frame", m)
    # tail counterweight under the radiator guard (body colour, no wider than the frame + fenders)
    cw_w = min(track, 2.0 * s)
    cw_z0 = zl + 0.05 * s
    cw_h = zu + 0.1 * s - cw_z0
    cw = counterweight_tail(length=round(cw_l, 3), width=round(cw_w, 3), height=round(cw_h, 3))
    cwo = (x_end + cw_l / 2, 0, cw_z0)
    b.add(cw, at=cwo, name="counterweight")
    tip = _stack(b, xs, -0.38 * s, zt, 0.85 * s, scale=s)
    b.socket("hitch", at=(0, 0, (zl + zu) / 2))
    b.socket("axle", at=(xr, 0, R))
    b.socket("cab", at=(xc, 0, cab_z))
    b.socket("steer_l", at=(-1.05 * s, hw + 0.05 * s, L["zs"]))
    b.socket("steer_r", at=(-1.05 * s, -(hw + 0.05 * s), L["zs"]))
    b.socket("hood", at=((xh0 + xh1) / 2, 0, zt))
    b.socket("exhaust", at=tip)
    b.socket("rear", at=Vector(cwo) + sock(cw, "rear"), rot=(0, 0, 180))


# ----------------------------------------------------------------------------------------------
# articulated dump truck
# ----------------------------------------------------------------------------------------------
ADT_HITCH_Z = 1.2      # height of the articulation / roll-bearing centre of the ADT frames


@part("Frame.ADT.Front")
def frame_adt_front(b, axle_x=1.6, nose=3.45, tyre_d=EM_D, tyre_w=EM_W, track=2.65):
    """Tractor unit of an articulated dump truck (CAT 745 / Volvo A45 class): frame box on the front
    axle, long sloping engine hood AHEAD of the axle with grille, full-width lower nose (cheek pods
    from the fender fronts to the bumper, carrying the headlights), chamfered front bumper, big
    plate fenders over the front tyres, cab seat between the fenders over the axle, tank behind the
    cab, access platforms behind the front tyres, hitch yoke with pins.  Instanced kit parts:
    P.Exhaust.Stack behind the cab, a P.Ladder and a P.Tank.Fuel(rect) under each platform.
    ORIGIN: articulation axis at GROUND level; extends +X.
    Extent: x -0.25 .. axle_x + nose (5.05); y +-(track + tyre_w)/2 (bumper 2.9 wide); z 0.45 (ladders;
    structure from 0.85) .. 2.55 hood, 3.6 exhaust.
    Params: axle_x hitch -> front axle; nose = front axle -> bumper face; tyre_d / tyre_w / track of the
    P.Axle.EM under it.
    SOCKETS: hitch (0, 0, 1.2), axle (axle centre), cab (cab floor centre, z=1.5: attach
    P.Cab.Operator(style='loader')), steer_l / steer_r (steering cylinder rod pins), front (bumper face
    centre), exhaust (stack top), hood (hood top centre)."""
    k = tyre_d / EM_D
    R = tyre_d / 2
    xa = axle_x
    zpad = R + 0.354 * k
    zc = zpad + 0.2                      # cab floor / frame top
    xf = xa + nose                       # bumper face
    y_in, y_out = track / 2 - tyre_w / 2, track / 2 + tyre_w / 2
    xcab = xa - 0.1
    m = b.buf()
    zl = ADT_HITCH_Z - 0.3
    prof = [(0.3, zl), (xa - 0.75 * k, zl), (xa - 0.5 * k, zpad), (xf - 0.35, zpad), (xf - 0.35, zc), (0.3, zc)]
    m.extrude(prof, 1.0, plane='XZ')
    m.box((0.46 * k, 0.5 * track + 0.32 * k, 0.05), at=(xa, 0, zpad), origin='b', mat="metal")
    # hitch yoke
    for z0 in (ADT_HITCH_Z - 0.26, ADT_HITCH_Z + 0.17):
        m.extrude([(0.30, -0.42), (-0.10, -0.34), (-0.25, -0.16), (-0.25, 0.16), (-0.10, 0.34), (0.30, 0.42)], 0.09,
                  plane='XY', at=(0, 0, z0), center=False)
        m.cyl(0.085, 0.3, axis='Z', at=(0, 0, z0 + 0.045), mat="metal", segs=8)
    for sy in (1, -1):
        m.box((0.22, 0.14, 0.2), at=(0.42, sy * 0.57, ADT_HITCH_Z), mat="metal")
    # engine hood (sloping down to the nose) + lower nose body + grille + cheeks + bumper
    xh0, xh1 = xcab + 0.97, xf - 0.15
    hh, ch = 0.92, 0.22
    z0h, z1h = zc + 1.05, zc + 0.5
    xm = xh1 - 0.35
    zm = z0h + (z1h - z0h) * (xh0 - xm) / (xh0 - xh1) + 0.04
    _hood(m, xh0, xh1, hh, zc - 0.02, z0h, drop=z0h - z1h + 0.12, ch=ch, mid=(xm, zm))
    _hood_trim(m, [(xh0, z0h), (xm, zm), (xh1, z1h - 0.12)], 1.0)
    xl0 = xa + R + 0.12 * k
    m.box((xh1 - xl0, 2 * hh, zc - zpad + 0.3), at=((xh1 + xl0) / 2, 0, zpad - 0.3), origin='b')
    m.box((0.04, 1.5, z1h - zc - 0.3), at=(xh1 + 0.02, 0, zc + 0.14), origin='b', mat="dark")          # grille
    yb = min(1.45, y_out - 0.15)                 # half width of the nose / bumper
    zk0, zk1 = zpad - 0.42, zc + 0.16
    for sy in (1, -1):
        m.box((1.3, 0.03, 0.4), at=(xh0 - 1.0 - 0.25, sy * (hh + 0.012), zc + 0.2), origin='b', mat="dark")   # louvres
        # cheek pod: fender front -> bumper, full nose width
        m.extrude([(xl0 - 0.02, zk0 + 0.1), (xl0 - 0.02, zk0 + 0.35), (xl0 + 0.4, zk1), (xf - 0.42, zk1),
                   (xf - 0.3, zk1 - 0.14), (xf - 0.3, zk0 + 0.1)], yb - hh + 0.04, plane='XZ',
                  at=(0, sy * (yb + hh - 0.04) / 2, 0))
        m.box((xf - xl0 - 0.8, 0.04, 0.14), at=((xf + xl0) / 2, sy * yb, zk0 + 0.42), mat="trim")
        m.box((0.05, 0.34, 0.16), at=(xf - 0.33, sy * (yb + hh) / 2, zk1 - 0.02), rot=(0, -40, 0), mat="lens")   # headlight
    m.extrude([(xf - 0.4, -yb), (xf - 0.25, -yb), (xf, -yb + 0.35), (xf, yb - 0.35), (xf - 0.25, yb), (xf - 0.4, yb)], 0.5,
              plane='XY', at=(0, 0, zk0), center=False)
    # fenders over the front tyres
    rf = R + 0.14 * k
    px0, px1 = xa - R - 0.08, 0.12
    for sy in (1, -1):
        pts = _arc_plate(m, xa, R, rf, (168, 140, 112, 68, 35, 4), sy * 0.82, sy * (y_out - 0.04), t=0.05)
        m.beam((xa, sy * 0.5, zc - 0.08), (xa, sy * 0.9, R + rf - 0.12), 0.3, 0.1)
        # access platform behind the tyre, tank under it, ladder
        m.box((px0 - px1, y_out - 0.5, 0.06), at=((px0 + px1) / 2, sy * (y_out + 0.5) / 2, zc - 0.06), origin='b',
              mat="dark")
        sd = "l" if sy > 0 else "r"
        _side_tank(b, "tank_" + sd, px0 - 0.03, px1 + 0.03, 0.5, zc - 0.08, min(zc - 0.12 - zl, (y_out - 0.8) / 0.9), sy)
        _side_ladder(b, "ladder_" + sd, (px0 + px1) / 2, y_out - 0.24, 0.45, zc, sy)
    # tank behind the cab (the exhaust stands on it)
    xt0, xt1 = xcab - 0.97, 0.14
    m.box((xt0 - xt1, 1.7, 0.85), at=((xt0 + xt1) / 2, 0, zc), origin='b', taper=(1.0, 0.92))
    xs = (xt0 + xt1) / 2
    m.cyl(0.13, 0.3, axis='Z', at=(xs, 0.6, zc + 1.05), mat="metal", segs=8)                           # air pre-cleaner
    b.commit("frame", m)
    for sy, n in ((1, "l"), (-1, "r")):
        b.light("head_" + n, "head", at=(xf - 0.28, sy * (yb + hh) / 2, zk1), pitch=-8)
    tip = _stack(b, xs, -0.55, zc + 0.85, 1.25)
    b.socket("hitch", at=(0, 0, ADT_HITCH_Z))
    b.socket("axle", at=(xa, 0, R))
    b.socket("cab", at=(xcab, 0, zc))
    b.socket("steer_l", at=(0.42, 0.57, ADT_HITCH_Z))
    b.socket("steer_r", at=(0.42, -0.57, ADT_HITCH_Z))
    b.socket("front", at=(xf, 0, zpad - 0.17))
    b.socket("exhaust", at=tip)
    b.socket("hood", at=((xh0 + xh1) / 2, 0, (z0h + z1h) / 2))


@part("Frame.ADT.Rear")
def frame_adt_rear(b, axle_mid=2.85, axle_spacing=1.9, hinge_x=None, hinge_z=1.83, hoist_y=1.34, tyre_d=EM_D,
                   tyre_w=EM_W, track=2.65):
    """Rear (load) frame of a 6x6 articulated dump truck: roll-bearing nose tube with hitch tongues,
    two rails, cross members, walking beams each side that carry the two rear P.Axle.EM on their pads
    (pivot bracket mid-way), hoist-cylinder outriggers ahead of the middle tyres, body hinge lugs and
    pin at the tail, mud flaps.
    ORIGIN: articulation axis at GROUND level; extends -X.
    Extent: x +0.22 .. hinge_x - 0.3; y +-hoist_y (outriggers; rails +-0.55); z 0.65 .. hinge_z + 0.14.
    Params: axle_mid = hitch -> middle axle; axle_spacing; hinge_x = hitch -> body hinge (None: 0.05
    behind the rear axle); hinge_z (1.83 puts the P.Body.Dump.ADT floor just above 1.9 m tyres);
    hoist_y = half spacing of the hoist cylinders (P.Body.Dump.ADT hoist lugs: 0.37 width + 0.12 s);
    tyre_d / tyre_w / track of the axles.
    SOCKETS: hitch (0, 0, 1.2), axle_mid, axle_rear (axle centres), hinge (body pivot axis: attach
    P.Body.Dump.ADT(rams=False) by its origin), hoist_l / hoist_r (frame pins of the hoist cylinders;
    the vehicle draws the rams to the body's hoist_l/r), steer_l / steer_r (steering cylinder barrel
    pins), rear (tail centre, rotated 180)."""
    k = tyre_d / EM_D
    R = tyre_d / 2
    xm = -axle_mid
    xr = xm - axle_spacing
    xh = xr - 0.05 if hinge_x is None else -hinge_x
    zpad = R + 0.354 * k
    zt = hinge_z - 0.12                  # rail top = underside of the body rails
    zb = zt - 0.33
    yr = 0.45
    hz = ADT_HITCH_Z
    m = b.buf()
    # roll-bearing nose + tongues
    m.cyl(0.33, 0.7, axis='X', at=(-0.65, 0, hz), segs=12)
    m.cyl(0.42, 0.09, axis='X', at=(-0.34, 0, hz), mat="metal", segs=12)
    for z0 in (hz - 0.16, hz + 0.07):
        m.extrude([(-0.4, -0.3), (0.08, -0.26), (0.22, -0.12), (0.22, 0.12), (0.08, 0.26), (-0.4, 0.3)], 0.09,
                  plane='XY', at=(0, 0, z0), center=False)
    m.box((0.35, 1.25, zt - hz + 0.45), at=(-1.12, 0, hz - 0.45), origin='b')            # front cross box
    xt = xh - 0.3
    for sy in (1, -1):
        m.box((-0.95 - xt, 0.2, zt - zb), at=((-0.95 + xt) / 2, sy * yr, zb), origin='b')
        m.box((0.22, 0.14, 0.2), at=(-1.12, sy * 0.66, hz), mat="metal")
        # hinge lug
        m.extrude([(xh + 0.3, zb), (xh + 0.16, hinge_z + 0.14), (xh - 0.16, hinge_z + 0.14), (xh - 0.3, zb)], 0.08,
                  plane='XZ', at=(0, sy * (yr + 0.21), 0), mat="metal")
        # walking beam on the axle pads + pivot
        xc = (xm + xr) / 2
        yb = 0.25 * track
        m.extrude([(xm + 0.32 * k, zpad), (xm + 0.32 * k, zpad + 0.2), (xc, zpad + 0.34), (xr - 0.32 * k, zpad + 0.2),
                   (xr - 0.32 * k, zpad), (xc, zpad + 0.08)], 0.2, plane='XZ', at=(0, sy * yb, 0))
        m.cyl(0.15, 0.3, axis='Y', at=(xc, sy * yb, zpad + 0.2), mat="metal", segs=8)
        m.box((0.4, yb - yr + 0.1, 0.16), at=(xc, sy * (yb + yr) / 2, zb + 0.02))
        # hoist outrigger
        xe, ze = xm + R + 0.3, 0.75
        m.beam((xe, sy * (yr + 0.05), zb + 0.1), (xe, sy * hoist_y, ze + 0.02), 0.3, 0.14)
        m.beam((xe, sy * (yr + 0.05), zt - 0.08), (xe, sy * (hoist_y - 0.1), ze + 0.2), 0.2, 0.1)
        m.cyl(0.1, 0.34, axis='Y', at=(xe, sy * hoist_y, ze), mat="metal", segs=8)
        # mud flap behind the rear tyre
        xfl, zfl = xr - R - 0.12, R * 0.55 + R * 0.9
        m.box((0.04, tyre_w - 0.1, R * 0.9), at=(xfl, sy * track / 2, R * 0.55), origin='b', mat="dark")
        m.beam((xt + 0.05, sy * yr, zfl + 0.04), (xfl, sy * yr, zfl + 0.04), 0.12, 0.1)                # arm off the rail tail
        m.beam((xfl, sy * (yr - 0.06), zfl + 0.04), (xfl, sy * (track / 2 + tyre_w / 2 - 0.05), zfl + 0.04), 0.1, 0.1)
    for x in (xm + R + 0.3, (xm + xr) / 2, xt + 0.12):
        m.tube((x, -yr, (zt + zb) / 2), (x, yr, (zt + zb) / 2), 0.12, mat="body", segs=8)
    m.tube((xh, -yr - 0.3, hinge_z), (xh, yr + 0.3, hinge_z), 0.07, mat="dark", segs=8)
    b.commit("frame", m)
    b.socket("hitch", at=(0, 0, hz))
    b.socket("axle_mid", at=(xm, 0, R))
    b.socket("axle_rear", at=(xr, 0, R))
    b.socket("hinge", at=(xh, 0, hinge_z))
    b.socket("hoist_l", at=(xm + R + 0.3, hoist_y, 0.75))
    b.socket("hoist_r", at=(xm + R + 0.3, -hoist_y, 0.75))
    b.socket("steer_l", at=(-1.12, 0.66, hz))
    b.socket("steer_r", at=(-1.12, -0.66, hz))
    b.socket("rear", at=(xt, 0, zb), rot=(0, 0, 180))


# ----------------------------------------------------------------------------------------------
# surface miner
# ----------------------------------------------------------------------------------------------
@part("Frame.SurfaceMiner")
def frame_surface_miner(b, length=15.0, drum_w=4.2, drum_d=1.8, deck_z=3.8, track_x=4.5, track_y=1.85,
                        track_h=1.4, slew_z=1.3, chute_w=1.7, chute_drop=1.3):
    """Main frame of a continuous surface miner (Wirtgen 4200 SM class): long box hull carried high
    over the crawlers with a deep belly amidships that houses the cutting drum (side plates with the
    drum drive hubs and depth cylinders, front / rear shields that leave the lower drum visible), four
    tall round lifting columns (outer sleeves through the hull, capped above the deck; inner rams and
    turntable feet for the steerable crawler units), chamfered bow, radiator grilles and access panels
    on the hull sides, deck plate, cab plinth and tank boxes on the front deck with handrails, the
    primary-conveyor cover rising out of the rear deck and overhanging the stern, walkway brackets,
    and the drop frame with the slewing-conveyor shelf below the stern.
    ORIGIN: GROUND under the drum axis (mid-length of the hull), centreline; +X = cutting direction.
    Extent: x +-length/2 (shelf to -length/2 - 2.75); y +-(drum_w/2 + 0.35) (hubs +0.25, walkway
    brackets +0.8); z track_h (column feet) .. deck_z + 1.2 (conveyor cover; handrails + 1.1).
    Params: length of the hull; drum_w / drum_d of the P.Drum.Cutter it carries; deck_z deck height
    (hull depth 1.15, belly down to drum_d + 0.1); track_x / track_y = position of the four columns;
    track_h = height of the P.Track.Crawler units under them; slew_z = top of the conveyor slew shelf;
    chute_w / chute_drop = the P.Chute.Transfer that hangs over the slew axis.
    SOCKETS: drum (drum axis centre, z = drum_d/2), leg_fl / leg_fr / leg_rl / leg_rr (GROUND points
    under the columns: put P.Track.Crawler(height=track_h) origins there, yawed for steering), deck
    (deck top centre), cab (top of the cab plinth, front-left of the deck), house (engine-house floor
    centre on the deck over the drum; room for 6.0 x 2.9 between the rear columns), slew (centre of
    the slew shelf top behind the stern: P.SlewRing + discharge conveyor; keep rotating parts above
    the shelf within 1.8 m of the axis below z = deck_z - 0.8), chute (inlet point of a
    P.Chute.Transfer(w=chute_w, drop=chute_drop), rotated 180: its outlet then hangs on the slew axis
    at slew_z + 1.8), walk_l / walk_r (rear end of the side walkways at deck level; a P.Walkway runs
    +X from there to ladder_l / ladder_r), ladder_l / ladder_r (front end of the walkways at z = 0.5,
    facing +X: foot of a P.Ladder(height = deck - 0.5))."""
    xf, xb = length / 2, -length / 2
    hw = drum_w / 2 + 0.35
    zb = deck_z - 1.15
    R = drum_d / 2
    zbel = drum_d + 0.1
    xbel = R + 1.05
    m = b.buf()
    # hull: raised ends over the crawlers, deep belly amidships, chamfered bow, bevelled stern
    m.extrude([(xf, zb + 0.6), (xf, deck_z - 0.6), (xf - 0.6, deck_z), (xb, deck_z), (xb, zb + 0.35), (xb + 0.7, zb),
               (-xbel - 0.7, zb), (-xbel, zbel), (xbel, zbel), (xbel + 0.7, zb), (xf - 1.0, zb)], 2 * hw, plane='XZ')
    m.box((length - 0.5, 2 * hw + 0.1, 0.06), at=(-0.3, 0, deck_z), origin="b", mat="metal")
    for sy in (1, -1):                              # radiator grilles (rear), belly doors, bow panel
        m.box((2.6, 0.03, 0.8), at=(xb + 2.1, sy * (hw + 0.012), zb + 0.18), origin='b', mat="dark")
        for x in (-0.9, 0.9):
            m.box((1.3, 0.03, zb - zbel + 0.5), at=(x, sy * (hw + 0.012), zbel + 0.25), origin='b', mat="dark")
        m.box((1.8, 0.03, 0.7), at=(xf - 2.6, sy * (hw + 0.012), zb + 0.22), origin='b', mat="metal")
    # drum housing under the belly
    yh = drum_w / 2 + 0.24
    side = [(-(R + 0.75), zbel + 0.02), (R + 0.75, zbel + 0.02), (R + 0.45, 0.5), (0.5 * R, 0.32), (-0.5 * R, 0.32),
            (-(R + 0.45), 0.5)]
    for sy in (1, -1):
        m.extrude(side, 0.12, plane='XZ', at=(0, sy * yh, 0), mat="trim")
        m.cyl(0.5 * R, 0.3, axis='Y', at=(0, sy * (yh + 0.2), R), mat="metal", segs=12)        # drum drive hub
        m.cyl(0.25 * R, 0.12, axis='Y', at=(0, sy * (yh + 0.4), R), mat="dark", segs=8)
        m.ram((0.9 * R, sy * (yh + 0.1), zbel + 0.45), (0.75 * R, sy * (yh + 0.1), 1.25 * R), r=0.09)   # depth cylinders
    for sx in (1, -1):
        m.beam((sx * (R + 0.72), 0, zbel), (sx * (R + 0.5), 0, R + 0.25), 2 * yh, 0.08)
    # lifting columns: sleeve through the hull (capped above the deck), ram, turntable foot
    zc0 = track_h + 0.02
    zs0, zs1 = track_h + 0.5, deck_z + 0.55
    for sx in (1, -1):
        for sy in (1, -1):
            x, y = sx * track_x, sy * track_y
            m.cyl(0.36, zs1 - zs0, axis='Z', at=(x, y, (zs0 + zs1) / 2), segs=10, mat="white")
            m.cyl(0.42, 0.1, axis='Z', at=(x, y, zs1), mat="dark", segs=10)
            m.cyl(0.42, 0.12, axis='Z', at=(x, y, zs0 + 0.06), mat="metal", segs=10)
            m.cyl(0.27, zs0 - zc0, axis='Z', at=(x, y, (zs0 + zc0) / 2), mat="metal", segs=10)
            m.cyl(0.5, 0.12, axis='Z', at=(x, y, zc0 + 0.06), mat="dark", segs=12)
            b.socket("leg_" + ("f" if sx > 0 else "r") + ("l" if sy > 0 else "r"), at=(x, y, 0))
    # front deck: cab plinth (left), tank boxes (right), light bar, handrails round the bow
    xcab, ycab, hpl = xf - 1.7, hw - 0.95, 0.6
    m.box((1.9, 1.6, hpl), at=(xcab, ycab, deck_z), origin='b', taper=(0.97, 0.97))
    m.box((2.2, 1.6, 1.1), at=(xf - 1.9, -hw + 1.0, deck_z), origin='b', taper=(0.96, 0.94), mat="white")
    m.beam((xf - 0.04, 0, deck_z - 0.56), (xf - 0.56, 0, deck_z - 0.04), 2 * hw - 0.3, 0.05, mat="trim")      # bow panel
    m.box((1.2, 1.2, 0.7), at=(xf - 4.9, -hw + 0.8, deck_z), origin='b', mat="metal")
    for sy in (1, -1):
        m.box((0.06, 0.4, 0.22), at=(xf + 0.03, sy * (hw - 0.6), deck_z - 0.85), mat="lens")
    e = 0.06
    m.handrail([(xf - 2.9, hw - e, deck_z), (xf - 0.6 - e, hw - e, deck_z), (xf - 0.6 - e, -hw + e, deck_z),
                (xf - 5.6, -hw + e, deck_z)], post_every=1.7)
    # stern: slew shelf on a drop frame below the hull; primary-conveyor cover rising to the chute inlet
    xs = xb - 1.8
    zout = slew_z + 1.8
    zin = zout + chute_drop
    m.box((1.9, 2.0, 0.16), at=(xs, 0, slew_z - 0.16), origin='b')
    for sy in (1, -1):
        m.extrude([(xb + 0.7, zb), (xb, zb + 0.35), (xb, slew_z), (xs - 0.95, slew_z), (xs - 0.95, slew_z - 0.2),
                   (xb + 0.7, slew_z - 0.55)], 0.12, plane='XZ', at=(0, sy * 0.94, 0))
    m.tube((xb + 0.35, -0.94, slew_z - 0.2), (xb + 0.35, 0.94, slew_z - 0.2), 0.1, mat="body", segs=6)
    xin = xs + 0.2 * chute_w                         # chute inlet
    xce = xin + 0.45 * chute_w - 0.25                # the cover ends inside the chute hood
    xc0 = xce + (zin + 0.55 - deck_z) / 0.45         # where the cover emerges from the deck
    m.extrude([(xc0, deck_z), (xce, zin + 0.55), (xce, zin - 0.5), (min(xb, xce + 0.6), deck_z - 0.25), (xb, deck_z)],
              0.8 * chute_w, plane='XZ')
    for sy in (1, -1):                               # chute hangers from the stern
        m.beam((xb - 0.05, sy * 0.3 * chute_w, deck_z - 0.3), (xs + 0.2 * chute_w, sy * (0.5 * chute_w + 0.08), zin - 0.5), 0.14,
               0.14)
        m.beam((xb - 0.05, sy * (0.5 * chute_w + 0.08), deck_z - 0.1), (xs - 0.3 * chute_w, sy * (0.5 * chute_w + 0.08), zin + 0.1),
               0.12, 0.12)
    # walkway brackets along the hull sides, ladder hanger plates at their front ends
    xw0, xw1 = xb + 0.1, xf - 2.0
    n = 5
    for sy in (1, -1):
        for i in range(n):
            x = xw0 + 0.3 + (xw1 - xw0 - 0.6) * i / (n - 1)
            m.beam((x, sy * hw, deck_z - 0.8), (x, sy * (hw + 0.8), deck_z - 0.14), 0.08, 0.1)
            m.beam((x, sy * hw, deck_z - 0.14), (x, sy * (hw + 0.8), deck_z - 0.14), 0.08, 0.08)
        m.box((0.06, 0.84, 1.3), at=(xw1 - 0.03, sy * (hw + 0.42), deck_z - 1.4), origin='b')
    b.commit("frame", m)
    for sy, n in ((1, "l"), (-1, "r")):
        b.light("head_" + n, "head", at=(xf + 0.1, sy * (hw - 0.6), deck_z - 0.85), pitch=-12)
    b.socket("drum", at=(0, 0, R))
    b.socket("deck", at=(0, 0, deck_z + 0.06))
    b.socket("cab", at=(xcab, ycab, deck_z + hpl))
    b.socket("house", at=(-2.2, 0, deck_z + 0.06))
    b.socket("slew", at=(xs, 0, slew_z))
    b.socket("chute", at=(xin, 0, zin), rot=(0, 0, 180))
    b.socket("walk_l", at=(xw0, hw + 0.42, deck_z + 0.06))
    b.socket("walk_r", at=(xw0, -(hw + 0.42), deck_z + 0.06))
    b.socket("ladder_l", at=(xw1, hw + 0.42, 0.5))
    b.socket("ladder_r", at=(xw1, -(hw + 0.42), 0.5))


# ----------------------------------------------------------------------------------------------
# motor grader
# ----------------------------------------------------------------------------------------------
@part("Frame.Grader", show=[{}])
def frame_grader(b, scale=1.0, wheelbase=7.0, tandem=1.85, tyre_d=1.6, tyre_w=0.6, width=3.1, blade_base=None):
    """Motor grader frame (CAT 16 class at scale 1 with 1.6 m tyres; CAT 24 ~ scale 1.4 with 2.2 m
    tyres): rear chassis with engine hood (grille, pre-cleaner), tandem drive cases each side with
    pivot bosses, cab pedestal, the long arched gooseneck front frame with the blade-lift saddle over
    the circle, nose with push block, arched front axle beam with tie rod.  Instanced kit parts:
    P.Exhaust.Stack on the hood, a P.Tank.Fuel(rect) and a P.Ladder on each side of the cab pedestal
    (between the front tandem tyre and the blade heel).
    Wheels are separate: six P.Hub.EM on the 'wheel_*' sockets.
    ORIGIN: GROUND at the tandem centre, centreline; +X front.
    Extent: x -(tandem/2 + 1.35 s) .. wheelbase + 0.72 s; y +-(width/2 - tyre_w - 0.25 k) (flange
    faces; ladders to about +-1.35 s); z 0.45 .. 2.55 s (gooseneck / hood), stack 3.2 s.
    Params: scale s (structure); wheelbase = tandem centre -> front axle; tandem = spacing of the two
    tandem wheels; tyre_d / tyre_w of the P.Hub.EM wheels; width = overall width over the tyres;
    blade_base = front axle -> circle centre / moldboard (None = 3.07 s: CAT 16M 3069 mm).
    SOCKETS: wheel_l1 / wheel_l2 / wheel_r1 / wheel_r2 (tandem hub flange faces, front to rear; right
    side rotated 180 so P.Hub.EM attaches by its 'mount' socket), wheel_fl / wheel_fr (front hub
    flange faces, same convention), cab (cab floor centre), drawbar (ball joint under the nose: origin
    of P.Blade.Grader), circle (nominal circle centre on the ground below the gooseneck: pass
    drawbar.x - circle.x as the blade's `drawbar`), lift_l / lift_r (upper pins of the blade lift
    cylinders on the saddle, straight above the blade's lift lugs), ripper (tail face 0.8 above
    ground: origin of P.Ripper.Dozer), front (push block face), exhaust (stack tip)."""
    s = scale
    R = tyre_d / 2
    k = tyre_d / EM_D
    wb = wheelbase
    yw = (width - tyre_w) / 2
    yfl = yw - tyre_w / 2 - 0.25 * k
    ct = 0.26 * s
    yc = yfl - ct / 2
    xt = tandem / 2
    x_tail = -xt - 1.35 * s
    xc0 = xt + 0.25 * s
    xc1 = xc0 + 2.0 + 0.4 * (s - 1)
    zcab = 1.5 * s + 0.05
    m = b.buf()
    for sy in (1, -1):
        m.extrude([(-xt - 0.35 * s, R - 0.12 * s), (-xt - 0.2 * s, R - 0.3 * s), (xt + 0.2 * s, R - 0.3 * s),
                   (xt + 0.35 * s, R - 0.12 * s), (xt + 0.35 * s, R + 0.15 * s), (0.4 * s, R + 0.38 * s),
                   (-0.4 * s, R + 0.38 * s), (-xt - 0.35 * s, R + 0.15 * s)], ct, plane='XZ', at=(0, sy * yc, 0))
        m.cyl(0.2 * s, 0.1 * s, axis='Y', at=(0, sy * (yfl + 0.03 * s), R + 0.06 * s), mat="metal", segs=10)
    hwc = min(0.46 * s, yc - ct / 2 + 0.02)
    m.box((xc1 + 0.15 - x_tail - 0.1 * s, 2 * hwc, 0.62 * s), at=((xc1 + 0.15 + x_tail + 0.1 * s) / 2, 0, 0.8 * s), origin='b')
    m.tube((0, -yc, R + 0.06 * s), (0, yc, R + 0.06 * s), 0.14 * s, mat="body", segs=8)
    # engine hood
    xh0, xh1 = xc0 - 0.06, x_tail + 0.25 * s
    hh, zb = 0.68 * s, 1.4 * s
    _hood(m, xh0, xh1, hh, zb, 2.5 * s, drop=0.14 * s, ch=0.18 * s)
    _hood_trim(m, [(xh0, 2.5 * s), (xh1, 2.36 * s)], 0.4 * s, hh, zb + 0.09 * s, 0.13 * s)
    hl = xh0 - xh1
    m.box((0.04, 2 * hh - 0.25 * s, 0.75 * s), at=(xh1 - 0.02, 0, zb + 0.12 * s), origin='b', mat="dark")
    for sy in (1, -1):
        m.box((hl * 0.6, 0.03, 0.5 * s), at=(xh1 + hl * 0.42, sy * (hh + 0.012), zb + 0.2 * s), origin='b', mat="dark")
    xs = xh0 - 0.3 * hl
    m.cyl(0.13 * s, 0.26 * s, axis='Z', at=(xs, 0.32 * s, 2.68 * s), mat="metal", segs=8)
    m.box((0.3 * s, 1.5 * s, 0.4 * s), at=(x_tail + 0.15 * s, 0, 0.75 * s), origin='b')              # tail block
    # cab pedestal; side tanks + ladders between the front tandem tyre and the blade heel
    m.box((xc1 - xc0, 1.5, zcab - zb), at=((xc0 + xc1) / 2, 0, zb), origin='b')
    xa = xc1 + 0.1
    xcir = wb - (3.07 * s if blade_base is None else blade_base)
    xk0 = xt + R + 0.08                              # just ahead of the front tandem tyre
    xk1 = max(xk0 + 0.6, min(xc1 - 0.2, xcir - 1.5 * s))
    td = 0.7 * s
    yl = hwc + 0.9 * td + 0.03                       # ladder wall plane = outer face of the tank
    for sy in (1, -1):
        sd = "l" if sy > 0 else "r"
        _side_tank(b, "tank_" + sd, xk0, xk1, hwc, 1.42 * s, td - 0.03, sy)
        xl = xk0 + 0.3
        _side_ladder(b, "ladder_" + sd, xl, yl, 0.75 * s, zcab, sy)
        m.box((0.62, yl + 0.3 - 0.7, 0.05), at=(xl, sy * (yl + 0.3 + 0.7) / 2, zcab - 0.05), origin='b', mat="dark")
        m.beam((xl, sy * hwc, zcab - 0.12), (xl, sy * (yl + 0.2), zcab - 0.12), 0.1, 0.1)
    # gooseneck front frame, arching over the circle
    xsd = xcir - 0.05 * s                            # lift saddle straight above the blade's lift lugs
    xn0 = max(xa + 0.45 * s, xsd - 0.55 * s)
    xn1 = xsd + 0.45 * s
    neck = [(xa, 1.3 * s), (xa, 1.95 * s), (xn0, 2.5 * s), (xn1, 2.55 * s), (wb + 0.5 * s, 1.95 * s),
            (wb + 0.5 * s, 1.5 * s), (wb - 0.3 * s, 1.5 * s), (xn1 + 0.1 * s, 2.12 * s), (xn0 + 0.12 * s, 2.05 * s),
            (xa + 0.35 * s, 1.3 * s)]
    m.extrude(neck, 0.42 * s, plane='XZ')
    m.beam((xn1, 0, 2.34 * s), (wb + 0.45 * s, 0, 1.73 * s), 0.45 * s, 0.15 * s, mat="trim")
    m.box((0.5 * s, 0.9 * s, 0.75 * s), at=(xa - 0.1 * s, 0, 1.25 * s), origin='b')                   # articulation block
    m.box((0.3 * s, 1.9 * s, 0.22 * s), at=(xsd, 0, 2.42 * s))                                        # lift saddle
    for sy in (1, -1):
        m.box((0.24 * s, 0.14 * s, 0.4 * s), at=(xsd, sy * 0.9 * s, 2.3 * s), mat="metal")
    m.box((0.22 * s, 0.8 * s, 0.6 * s), at=(wb + 0.61 * s, 0, 1.18 * s), origin='b', mat="dark")       # push block
    # front axle
    za = R + 0.1 * s
    m.beam((wb, -yfl, za), (wb, yfl, za), 0.24 * s, 0.26 * s)
    m.extrude([(-0.5 * s, za), (-0.22 * s, 1.5 * s), (0.22 * s, 1.5 * s), (0.5 * s, za)], 0.3 * s, plane='YZ',
              at=(wb, 0, 0))
    m.tube((wb - 0.3 * s, -yfl + 0.05, za - 0.05 * s), (wb - 0.3 * s, yfl - 0.05, za - 0.05 * s), 0.04 * s, segs=6)
    m.cyl(0.11 * s, 0.14 * s, axis='Z', at=(wb - 0.35 * s, 0, 1.43 * s), mat="metal", segs=8)          # drawbar ball
    for sy, n in ((1, "l"), (-1, "r")):              # headlights on stalks beside the nose
        m.beam((wb + 0.3 * s, 0, 1.8 * s), (wb + 0.3 * s, sy * 0.5 * s, 1.95 * s), 0.06, 0.06, up=(1, 0, 0))
        m.box((0.12, 0.26, 0.18), at=(wb + 0.32 * s, sy * 0.5 * s, 2.0 * s), mat="lens")
        b.light("head_" + n, "head", at=(wb + 0.32 * s + 0.1, sy * 0.5 * s, 2.0 * s), pitch=-9)
    b.commit("frame", m)
    tip = _stack(b, xs, -0.32 * s, 2.47 * s, 0.7 * s, scale=s)
    for nm, x, sy in (("l1", xt, 1), ("l2", -xt, 1), ("r1", xt, -1), ("r2", -xt, -1), ("fl", wb, 1), ("fr", wb, -1)):
        b.socket("wheel_" + nm, at=(x, sy * yfl, R), rot=(0, 0, 0 if sy > 0 else 180))
    b.socket("cab", at=((xc0 + xc1) / 2, 0, zcab))
    b.socket("drawbar", at=(wb - 0.35 * s, 0, 1.38 * s))
    b.socket("circle", at=(xcir, 0, 0))
    b.socket("lift_l", at=(xsd, 0.9 * s, 2.2 * s))
    b.socket("lift_r", at=(xsd, -0.9 * s, 2.2 * s))
    b.socket("ripper", at=(x_tail, 0, 0.8))
    b.socket("front", at=(wb + 0.72 * s, 0, 1.48 * s))
    b.socket("exhaust", at=tip)


@part("Blade.Grader", show=[{}, dict(angle=-35.0, width=7.3, scale=1.4, drawbar=3.81, drop=1.93)])
def blade_grader(b, width=4.9, scale=1.0, drawbar=2.72, drop=1.38, angle=25.0, shift=0.0):
    """Motor grader blade group: A-frame drawbar from the nose ball joint back to the circle (slewing
    ring), circle yoke with the lift lugs, and under it - rotating with `angle` - the hangers and the
    curved moldboard with cutting edge and end bits.
    ORIGIN: the drawbar BALL JOINT (under the grader's nose); the drawbar runs towards -X.
    Extent (angle 0): x -(drawbar + 0.95 s) .. 0.12 s; y +-width/2 (+shift); z -drop .. +0.1 s.
    Params: width of the moldboard (4.9 for a CAT 16, 7.3 for a CAT 24); scale s of the structure;
    drawbar = ball -> circle centre; drop = ball height above the cutting edge (= ball height above
    ground when the blade is on the ground); angle = blade rotation about the circle axis (degrees,
    0 = square across, + = right end forward / left end back, casting to the left); shift = side shift of the moldboard (+ = left).
    SOCKETS: lift_l / lift_r (lower pins of the lift cylinders on the yoke), circle (circle centre),
    edge (cutting-edge centre, rotated with the blade), edge_l / edge_r (the two ends of the cutting
    edge), shift (side-shift cylinder lug on the yoke)."""
    s = scale
    Ld = drawbar
    zc = -0.5 * s
    rc = 0.8 * s
    m = b.buf()
    for sy in (1, -1):
        m.beam((-0.08 * s, 0, 0), (-Ld + 0.55 * s, sy * 0.78 * s, zc + 0.12 * s), 0.16 * s, 0.2 * s)
        m.beam((-Ld + 0.55 * s, sy * 0.78 * s, zc + 0.12 * s), (-Ld - 0.6 * s, sy * 0.78 * s, zc + 0.12 * s), 0.16 * s, 0.2 * s)
        m.box((0.24 * s, 0.14 * s, 0.3 * s), at=(-Ld - 0.05 * s, sy * 0.9 * s, zc + 0.22 * s), mat="metal")
    m.beam((-Ld - 0.6 * s, -0.86 * s, zc + 0.12 * s), (-Ld - 0.6 * s, 0.86 * s, zc + 0.12 * s), 0.16 * s, 0.2 * s)
    m.beam((-Ld + 0.55 * s, -0.86 * s, zc + 0.12 * s), (-Ld + 0.55 * s, 0.86 * s, zc + 0.12 * s), 0.16 * s, 0.2 * s)
    m.cyl(0.13 * s, 0.2 * s, axis='Z', at=(0, 0, 0), mat="metal", segs=8)
    ring = [(rc - 0.12 * s, -0.07 * s), (rc + 0.04 * s, -0.07 * s), (rc + 0.04 * s, 0.07 * s), (rc - 0.12 * s, 0.07 * s),
            (rc - 0.12 * s, -0.07 * s)]
    m.lathe(ring, axis='Z', at=(-Ld, 0, zc), mat="metal", segs=16, caps=False)
    b.commit("drawbar", m)
    piv = b.joint("blade", "yaw", at=(-Ld, 0, zc), rot=(0, 0, angle), min=-45, max=45, rate=15)
    r = 0.5 * s
    zmid = -drop + 0.335 * s - zc                      # in circle space
    cx = 0.42 * s
    n = 6
    outer = [(cx - r * cos(radians(a)), zmid + r * sin(radians(a))) for a in [-42 + 90 * i / n for i in range(n + 1)]]
    inner = [(cx - (r - 0.04) * cos(radians(a)) + 0.0, zmid + (r - 0.04) * sin(radians(a)))
             for a in [-42 + 90 * i / n for i in range(n + 1)]]
    g = b.buf()
    g.extrude([(x - 0.04, z) for x, z in outer] + inner[::-1], width, plane='XZ', at=(0, shift, 0),
              mat=["body"] * (n + 1) + ["worn"] * (n + 1) + ["body"] * 2)                  # bare in front, painted behind
    zbot = outer[0][1]
    g.box((0.05, width + 0.04, 0.16 * s), at=(outer[0][0] + 0.0, shift, zbot + 0.07 * s), rot=(0, 20, 0), mat="worn")
    xb = cx - r - 0.06
    for z in (zmid + 0.2 * s, zmid - 0.15 * s):
        g.box((0.1 * s, width * 0.82, 0.1 * s), at=(xb - 0.02 + (0.05 * s if z < zmid else 0.03 * s), shift, z))
    for sy in (1, -1):
        g.beam((0, sy * 0.6 * s, -0.05 * s), (xb + 0.02, sy * 0.6 * s, zmid + 0.2 * s), 0.14 * s, 0.14 * s)
        g.beam((-0.1 * s, sy * 0.6 * s, -0.05 * s), (xb, sy * 0.6 * s, zmid - 0.15 * s), 0.1 * s, 0.1 * s)
        g.box((0.12 * s, 0.04, 0.62 * s), at=(cx - r * 0.72, shift + sy * (width / 2 + 0.02), zmid + 0.02 * s), mat="worn")
    g.cyl(0.3 * s, 0.16 * s, axis='Z', at=(0, 0, 0.02 * s), segs=10)
    b.commit("moldboard", g, parent=piv)
    b.rig(b.empty("tip", at=(outer[0][0], shift, zbot), parent=piv), name="tip")
    b.socket("lift_l", at=(-Ld - 0.05 * s, 0.9 * s, zc + 0.3 * s))
    b.socket("lift_r", at=(-Ld - 0.05 * s, -0.9 * s, zc + 0.3 * s))
    b.socket("circle", at=(-Ld, 0, zc))
    b.socket("shift", at=(-Ld + 0.55 * s, 0.86 * s, zc + 0.12 * s))
    b.socket("edge", at=(outer[0][0], shift, zbot), parent=piv)
    b.socket("edge_l", at=(outer[0][0], shift + width / 2, zbot), parent=piv)
    b.socket("edge_r", at=(outer[0][0], shift - width / 2, zbot), parent=piv)
