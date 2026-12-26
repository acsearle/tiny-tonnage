"""Cabs: heavy-truck cabs (conventional / cab-over), one-man operator cabs, haul-truck cab, locomotive cab.

Shared private helpers (also imported by mvk.parts.light):
  _Shell   a cab shell described as horizontal rings stacked in Z (raked screens, tumblehome, chamfered
           corners) with helpers that lay glass panes exactly on its faces
  _pane    thin raised panel (window / grille) on any planar polygon
  _srect   thin raised rectangle on a vertical side face (seams, door outlines, steps, handles)
"""
from math import sin, cos, radians, asin, acos, degrees
from mathutils import Vector
from mvk.core import part, STD

FT = STD["FRAME_TOP"]                       # truck cab origin is this far above the ground
AXZ = STD["ROAD_AXLE_Z"] - FT               # front axle centre in truck-cab space (-0.5)
ARCH_R = STD["ROAD_TIRE_D"] / 2 + 0.12      # wheel-arch radius (0.12 m clearance round the tyre)


# ------------------------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------------------------
def _pane(m, pts, out, t=0.02, mat="glass", back=0.02):
    """Thin slab on a planar polygon `pts`, raised `t` along the face normal on the `out` side."""
    P = [Vector(p) for p in pts]
    n = (P[1] - P[0]).cross(P[2] - P[0])
    if n.length < 1e-9:
        return
    n.normalize()
    if n.dot(Vector(out)) < 0:
        n = -n
    m.loft([[tuple(p - n * back) for p in P], [tuple(p + n * t) for p in P]], mat=mat)


def _arc(cx, cz, r, a0, a1, n=8):
    """Points (x,z) on a circle from angle a0 to a1 (degrees, 0 = +X, 90 = +Z)."""
    return [(cx + r * cos(radians(a0 + (a1 - a0) * i / n)), cz + r * sin(radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def _lerp(a, b, t):
    return a + (b - a) * t


class _Shell:
    """Cab shell = loft through horizontal rings.  levels: [(z, x_rear, x_front, half_width, cf, cr)]
    cf / cr = plan chamfer of the front / rear corners."""

    def __init__(self, levels):
        self.lv = [tuple(l) + (0.01,) * (6 - len(l)) for l in levels]

    def at(self, z):
        lv = self.lv
        for a, b in zip(lv[:-1], lv[1:]):
            if a[0] - 1e-6 <= z <= b[0] + 1e-6:
                t = (z - a[0]) / (b[0] - a[0])
                return tuple(_lerp(a[i], b[i], t) for i in range(1, 6))
        return lv[0][1:] if z < lv[0][0] else lv[-1][1:]

    @staticmethod
    def _ring(z, xr, xf, hw, cf, cr):
        cf = max(cf, 0.004); cr = max(cr, 0.004)
        return [(xr + cr, -hw, z), (xf - cf, -hw, z), (xf, -hw + cf, z), (xf, hw - cf, z),
                (xf - cf, hw, z), (xr + cr, hw, z), (xr, hw - cr, z), (xr, -hw + cr, z)]

    def build(self, m, mat="body"):
        m.loft([self._ring(*l) for l in self.lv], mat=mat)
        return self

    # -- panes on the faces (keep z0..z1 inside ONE level interval) ---------------------------------
    def front(self, m, z0, z1, margin=0.05, n=1, gap=0.07, mat="glass", t=0.02, half=None):
        """n panes across the front face between heights z0 and z1."""
        _, xf0, hw0, cf0, _ = self.at(z0)
        _, xf1, hw1, cf1, _ = self.at(z1)
        h0 = (hw0 - cf0 - margin) if half is None else half
        h1 = (hw1 - cf1 - margin) if half is None else half
        for i in range(n):
            a, b = i / n, (i + 1) / n
            g0 = gap / 2 if i > 0 else 0
            g1 = gap / 2 if i < n - 1 else 0
            _pane(m, [(xf0, _lerp(-h0, h0, a) + g0, z0), (xf0, _lerp(-h0, h0, b) - g1, z0),
                      (xf1, _lerp(-h1, h1, b) - g1, z1), (xf1, _lerp(-h1, h1, a) + g0, z1)],
                  (1, 0, 0.2), t=t, mat=mat)

    def rear(self, m, z0, z1, half=None, margin=0.08, n=1, gap=0.07, mat="glass", t=0.02):
        xr0, _, hw0, _, cr0 = self.at(z0)
        xr1, _, hw1, _, cr1 = self.at(z1)
        h0 = (hw0 - cr0 - margin) if half is None else half
        h1 = (hw1 - cr1 - margin) if half is None else half
        for i in range(n):
            a, b = i / n, (i + 1) / n
            g0 = gap / 2 if i > 0 else 0
            g1 = gap / 2 if i < n - 1 else 0
            _pane(m, [(xr0, _lerp(-h0, h0, a) + g0, z0), (xr0, _lerp(-h0, h0, b) - g1, z0),
                      (xr1, _lerp(-h1, h1, b) - g1, z1), (xr1, _lerp(-h1, h1, a) + g0, z1)],
                  (-1, 0, 0.2), t=t, mat=mat)

    def side(self, m, xa, xb, z0, z1, sides=(1, -1), mat="glass", t=0.02):
        """Pane on the side face(s).  xa (rear edge) / xb (front edge) are numbers, or None to follow the
        rear / front edge of the shell, or ('f', d) / ('r', d) = d metres inboard of the front / rear edge."""
        def ex(spec, z, default):
            xr, xf, hw, cf, cr = self.at(z)
            if spec is None:
                spec = default
            if isinstance(spec, tuple):
                return (xf - cf - spec[1]) if spec[0] == 'f' else (xr + cr + spec[1])
            return spec
        for s in sides:
            p = []
            for z, order in ((z0, (xa, xb)), (z1, (xb, xa))):
                hw = self.at(z)[2]
                for spec in order:
                    p.append((ex(spec, z, ('r', 0.1) if spec is xa else ('f', 0.1)), s * hw, z))
            _pane(m, p, (0, s, 0.2), t=t, mat=mat)

    def corner(self, m, z0, z1, sides=(1, -1), inset=0.12, mat="glass", t=0.02):
        """Pane on the chamfered front corner face(s)."""
        for s in sides:
            p = []
            for z, (a, b) in ((z0, (inset, 1 - inset)), (z1, (1 - inset, inset))):
                _, xf, hw, cf, _ = self.at(z)
                A = Vector((xf - cf, s * hw, z)); B = Vector((xf, s * (hw - cf), z))
                p += [tuple(A.lerp(B, a)), tuple(A.lerp(B, b))]
            _pane(m, p, (1, s, 0.2), t=t, mat=mat)


def _side_extrude(m, prof, hw, c=0.0, front_x=None, rear_x=None, mat="body"):
    """Extrude a side silhouette [(x,z)] across the full width 2*hw.  With c>0 the plan corners are
    chamfered: on the outermost c of width, points with x >= front_x are pulled back by c and points with
    x <= rear_x are pulled forward by c."""
    def pull(p):
        x, z = p
        if front_x is not None and x >= front_x:
            x -= c
        if rear_x is not None and x <= rear_x:
            x += c
        return x, z
    if c <= 0:
        m.extrude(prof, 2 * hw, plane='XZ', mat=mat)
        return
    rings = []
    for y, f in ((-hw, pull), (-hw + c, None), (hw - c, None), (hw, pull)):
        rings.append([((f(p) if f else p)[0], y, (f(p) if f else p)[1]) for p in prof])
    m.loft(rings, mat=mat)


def _srect(m, x0, x1, z0, z1, y, mat="dark", t=0.012):
    """Thin raised rectangle on a vertical side face at y (sign of y = outward side): seams, door
    outlines, step recesses, handles."""
    s = 1 if y >= 0 else -1
    _pane(m, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], (0, s, 0), t=t, mat=mat)


def _mirrors(m, x, y_body, z, reach=0.18, h=0.4, w=0.15, sides=(1, -1)):
    """Door mirrors on two stays.  Mirror head centre at y = y_body + reach."""
    for s in sides:
        y = s * (y_body + reach)
        m.tube((x, s * (y_body - 0.02), z + h * 0.42), (x + 0.06, y, z + h * 0.35), 0.02, mat="dark", segs=4)
        m.tube((x, s * (y_body - 0.02), z - h * 0.42), (x + 0.06, y, z - h * 0.35), 0.02, mat="dark", segs=4)
        m.box((0.06, w, h), at=(x + 0.06, y, z), mat="dark")


# ------------------------------------------------------------------------------------------------
# heavy truck cabs
# ------------------------------------------------------------------------------------------------
@part("Cab.Truck.Conventional", show=[{}, dict(sleeper=1.5)])
def cab_truck_conventional(b, sleeper=0.0, stacks=True):
    """North-American bonneted (long-nose) truck cab: tapered hood + upright grille, separate fenders over
    the steer axle, split raked windscreen, day cab with optional sleeper box, cab-side fuel tanks / steps,
    mirrors, twin exhaust stacks.
    ORIGIN: centreline, z=0 at TOP OF CHASSIS RAILS (STD FRAME_TOP above ground), x=0 at the FRONT AXLE.
    Extent: x +1.06 (bumper) .. -2.20 (day-cab rear wall) .. -2.20-sleeper; width 2.44 over fenders / bumper,
    2.55 over mirrors (= STD ROAD_W; stacks stay inside it); z -0.62 (fender tips; bumper bottom -0.58 =
    0.44 m above ground) .. +1.94 cab roof, +2.30 sleeper roof, stacks to +2.85 (3.87 m above ground).
    Wheel arches: front tyres dia 1.04 centred (0, +-1.025, -0.5) under the fenders (0.12 m clearance).
    Parameters: sleeper = length of the mid-roof sleeper box behind the cab (0 = day cab, 0.9..2.0 typical);
                stacks = twin vertical exhaust stacks beside the rear corners (at x = rear wall + 0.12),
                with elbows running inboard to the frame at z=-0.15.
    Sockets: back (rear wall at frame top, bodies / fifth-wheel area start here), axle_front, roof (centre
    of the day-cab roof)."""
    m = b.buf()
    xcowl, xb = -0.72, -2.2
    xe = xb - max(0.0, sleeper)

    # hood: lofted along X, narrow at the grille, wider at the cowl, crowned top
    def sec(x, hw, zt, zb=-0.1):
        return [(x, -hw, zb), (x, hw, zb), (x, hw, zt - 0.16), (x, hw - 0.12, zt - 0.03), (x, 0, zt),
                (x, -hw + 0.12, zt - 0.03), (x, -hw, zt - 0.16)]
    xg = 0.92
    m.loft([sec(xg, 0.5, 0.84), sec(xg - 0.1, 0.54, 0.9), sec(xcowl, 0.9, 1.0)])
    _pane(m, [(xg, -0.42, -0.02), (xg, 0.42, -0.02), (xg, 0.42, 0.66), (xg, -0.42, 0.66)],
          (1, 0, 0), t=0.04, mat="metal")                                   # grille
    m.box((0.14, 2.44, 0.3), at=(xg + 0.07, 0, -0.43), mat="metal")         # bumper
    m.box((0.5, 0.7, 0.34), at=(xg - 0.23, 0, -0.27))                       # radiator / frame horn cover

    # fenders over the steer tyres + headlight pods
    f = b.buf()
    prof = ([(0.8, AXZ - 0.1)] + _arc(0, AXZ + 0.02, ARCH_R + 0.14, 8, 172, 9) + [(-0.8, AXZ - 0.12)]
            + _arc(0, AXZ, ARCH_R, 191, -9, 10))
    f.extrude(prof, 0.68, plane='XZ', at=(0, 0.88, 0))
    f.box((0.16, 0.3, 0.2), at=(0.78, 0.9, -0.12), mat="metal")
    f.box((0.02, 0.24, 0.14), at=(0.865, 0.9, -0.12), mat="lens")
    # cab-side fuel tank with step plates (under the door)
    f.cyl(0.31, 1.05, axis='X', at=(-1.425, 0.86, -0.24), mat="metal", segs=12)
    f.box((0.7, 0.26, 0.04), at=(-1.25, 1.07, -0.02), mat="dark")
    f.box((0.7, 0.2, 0.04), at=(-1.25, 1.12, -0.4), mat="dark")
    f.mirrored('Y')
    m.merge(f)

    # cab
    sh = _Shell([(0.1, xb, xcowl, 1.08, 0.05, 0.03),
                 (1.0, xb, xcowl, 1.08, 0.05, 0.03),
                 (1.78, xb, -1.02, 1.0, 0.05, 0.03),
                 (1.89, xb, -1.1, 0.95, 0.08, 0.05),
                 (1.94, xb + 0.08, -1.3, 0.72, 0.1, 0.1)]).build(m)
    sh.front(m, 1.06, 1.72, n=2, gap=0.08)
    sh.side(m, -1.85, ('f', 0.1), 1.06, 1.7)
    if sleeper <= 0:
        sh.rear(m, 1.15, 1.6, half=0.5)
    m.box((0.3, 2.0, 0.04), at=(-0.92, 0, 1.82), rot=(0, 8, 0), mat="dark")     # sun visor
    _mirrors(m, -0.86, 1.08, 1.3, reach=0.12, h=0.42)
    for s in (1, -1):                                                           # roof air horns
        m.tube((-1.75, s * 0.35, 1.97), (-1.35, s * 0.35, 1.97), 0.025, r2=0.055, mat="metal", segs=6)

    if sleeper > 0:
        # mid-roof sleeper: 0.36 m taller than the cab, with a short sloped fairing over the cab roof
        sl = _Shell([(0.02, xe, xb + 0.02, 1.10, 0.03, 0.04),
                     (1.95, xe, xb + 0.02, 1.10, 0.03, 0.04),
                     (2.22, xe + 0.04, xb + 0.02, 1.03, 0.03, 0.06),
                     (2.30, xe + 0.14, xb - 0.02, 0.80, 0.05, 0.1)]).build(m)
        m.extrude([(xb, 1.88), (xb + 0.5, 1.88), (xb, 2.24)], 1.56, plane='XZ')
        if sleeper >= 0.7:
            w = min(0.5, sleeper - 0.4)
            sl.side(m, (xb + xe) / 2 - w / 2, (xb + xe) / 2 + w / 2, 1.2, 1.6)
            sl.side(m, (xb + xe) / 2 - w / 2 - 0.1, (xb + xe) / 2 + w / 2 + 0.1, 0.1, 0.55, mat="dark", t=0.012)

    if stacks:
        xs = xe + 0.12
        for s in (1, -1):
            y = s * ((1.10 if sleeper > 0 else 1.08) + 0.075)
            m.tube((xs, y, -0.15), (xs, y, 2.85), 0.06, mat="metal")
            m.tube((xs, y, 0.3), (xs, y, 1.4), 0.08, mat="dark")                    # heat shield
            m.tube((xs, y + s * 0.06, -0.15), (xs, s * 0.45, -0.15), 0.06, mat="metal", segs=6)   # elbow to frame
    b.commit("cab", m)
    for s, n in ((1, "l"), (-1, "r")):
        b.light("head_" + n, "head", at=(0.9, s * 0.9, -0.12), pitch=-6)
    b.socket("back", at=(xe, 0, 0))
    b.socket("axle_front", at=(0, 0, AXZ))
    b.socket("roof", at=((xcowl + xb) / 2 - 0.3, 0, 1.94))


@part("Cab.Truck.Cabover", show=[{}, dict(sleeper=0.6), dict(low=True)])
def cab_truck_cabover(b, sleeper=0.0, low=False):
    """European / Japanese flat-front cab-over-engine truck cab: full-width lower body with bumper, grille
    and wheel arches, slightly raked one-piece windscreen with chamfered corners, cambered roof, sun visor,
    mirrors.  low=True is the low-roof, narrower (2.3 m) cab used on mixers / tippers / municipal trucks.
    ORIGIN: centreline, z=0 at TOP OF CHASSIS RAILS (STD FRAME_TOP above ground), x=0 at the FRONT AXLE.
    Extent: x +1.38 (front panel; bumper +1.45, sun visor +1.54) .. -0.32-sleeper (rear wall); width 2.45
    (low: 2.30), mirrors +-1.40; z -0.56 (bumper, 0.46 m above ground) .. +2.05 roof (low: +1.65, beacon
    bar +1.76).
    Wheel arches: radius 0.64 about (0, -0.5): front tyres dia 1.04 at y=+-1.025.  The space between the
    wheels is filled by a dark engine / wheel-well block (y +-0.70, z -0.30..+0.15).
    When the cab is too short to cover the tyre (sleeper < ~0.3) a REAR WING + mud flap is built in: it
    extends behind the rear wall to x=-0.70 (mud flap down to z=-0.76 = 0.26 m above ground), but only
    BELOW z=+0.15 and outboard of |y| 0.79, so bodies starting at 'back' clear it.  An air-intake stack
    also stands up to 0.17 m behind the rear wall at the left rear corner (y hw-0.32..hw-0.02, z 0.5..roof).
    Parameters: sleeper = extra cab length behind the day cab (0.6 = sleeper cab); low = low/narrow variant.
    Sockets: back (rear wall at frame top), axle_front, roof."""
    m = b.buf()
    xf = 1.38
    xb = -0.32 - max(0.0, sleeper)
    hw = 1.15 if low else 1.225
    zt, belt, gt, roof = (0.35, 0.78, 1.45, 1.65) if low else (0.45, 0.95, 1.8, 2.05)
    zb, c, R = -0.56, 0.12, ARCH_R

    # lower body silhouette with the wheel arch cut out
    prof = [(xf, zb), (xf, zt), (xb, zt)]
    a_lim = 180 - degrees(asin(0.15 / R))
    full_arch = xb < R * cos(radians(a_lim)) - 0.03
    if full_arch:
        prof += [(xb, AXZ + 0.15)]
        a0 = a_lim
    else:
        a0 = degrees(acos(max(-1.0, min(1.0, xb / R))))
        a0 = min(a0, a_lim)
    arc = _arc(0, AXZ, R, a0, -5, 10)
    if abs(arc[0][0] - xb) < 1e-4 and abs(arc[0][1] - prof[-1][1]) < 1e-4:
        arc = arc[1:]
    prof += arc
    _side_extrude(m, prof, hw, c=c, front_x=xf - 0.01)
    # dark engine / inner wheel-well block between the wheels (closes the see-through arch tunnel)
    x0 = max(xb + 0.02, -0.62)
    m.box((0.62 - x0, 1.40, 0.45), at=((0.62 + x0) / 2, 0, -0.30), origin='b', mat="dark")
    if not full_arch:
        # rear wing over the part of the steer tyre that sticks out behind the cab + mud flap
        yo, ww = max(hw, 1.19), 0.40
        band = _arc(0, AXZ, R + 0.06, a0 - 4, 185, 7) + _arc(0, AXZ, R, 185, a0 - 4, 7)
        for s in (1, -1):
            m.extrude(band, ww, plane='XZ', at=(0, s * (yo - ww / 2), 0))
            m.box((0.04, ww - 0.02, 0.42), at=(-(R + 0.03), s * (yo - ww / 2), -0.76), origin='b', mat="dark")
            m.tube((xb + 0.02, s * (yo - ww + 0.04), AXZ + 0.1), (-(R + 0.02), s * (yo - ww + 0.04), AXZ + 0.1),
                   0.025, mat="dark", segs=4)

    sh = _Shell([(zt, xb, xf, hw, c, 0.03),
                 (belt, xb, xf, hw, c, 0.03),
                 (gt, xb, xf - 0.13, hw - 0.06, c, 0.03),
                 (roof - 0.09, xb, xf - 0.2, hw - 0.1, c, 0.05),
                 (roof, xb + 0.1, xf - 0.5, hw - 0.4, c, 0.1)]).build(m)
    sh.front(m, belt + 0.05, gt - 0.02, margin=0.02)
    sh.corner(m, belt + 0.05, gt - 0.02, inset=0.1)
    sh.side(m, xf - 1.12, ('f', 0.1), belt + 0.05, gt - 0.04)
    if sleeper <= 0:
        sh.rear(m, belt + 0.15, gt - 0.1, half=0.5)
    # grille, bumper lights, entry steps
    _pane(m, [(xf, -0.72, -0.12), (xf, 0.72, -0.12), (xf, 0.72, belt - 0.42), (xf, -0.72, belt - 0.42)],
          (1, 0, 0), t=0.03, mat="dark")
    _pane(m, [(xf, -hw + c, zb), (xf, hw - c, zb), (xf, hw - c, -0.2), (xf, -hw + c, -0.2)],
          (1, 0, 0), t=0.07, mat="metal")                                       # bumper
    for s in (1, -1):                                                           # bumper corners
        _pane(m, [(xf, s * (hw - c), zb), (xf - c, s * hw, zb), (xf - c, s * hw, -0.2), (xf, s * (hw - c), -0.2)],
              (1, s, 0), t=0.07, mat="metal")
    for s in (1, -1):
        _pane(m, [(xf, s * 0.62, -0.46), (xf, s * 1.04, -0.46), (xf, s * 1.04, -0.28), (xf, s * 0.62, -0.28)],
              (1, 0, 0), t=0.09, mat="lens")
        _srect(m, 0.72, 1.18, -0.5, -0.14, s * hw, t=0.02)                       # entry steps
        _srect(m, 0.72, 1.18, -0.06, 0.2, s * hw, t=0.02)
        for x in (xf - 1.17, xf - 0.16):                                         # door seams + handle
            _srect(m, x, x + 0.03, 0.26, belt, s * hw)
        _srect(m, xf - 1.17, xf - 0.13, 0.26, 0.29, s * hw)
        _srect(m, xf - 1.08, xf - 0.9, belt - 0.14, belt - 0.09, s * hw, mat="metal", t=0.03)
    # air-intake stack on the left rear corner
    m.box((0.14, 0.26, roof - 0.62), at=(xb - 0.07, hw - 0.17, 0.5), origin='b', mat="dark")
    m.box((0.2, 0.3, 0.12), at=(xb - 0.07, hw - 0.17, roof - 0.12), origin='b', mat="metal")
    if low:
        m.box((0.16, 1.1, 0.11), at=((xf + xb) / 2 + 0.1, 0, roof), origin='b', mat="accent")   # beacon bar
    xv = sh.at(gt)[1]
    m.box((0.3, 2 * (hw - 0.2), 0.04), at=(xv + 0.14, 0, gt + 0.06), rot=(0, 10, 0), mat="dark")   # visor
    _mirrors(m, xf - 0.32, hw, (belt + gt) / 2 + 0.05, reach=0.1, h=0.5)
    b.commit("cab", m)
    for s, n in ((1, "l"), (-1, "r")):
        b.light("head_" + n, "head", at=(xf + 0.12, s * 0.83, -0.37), pitch=-4)
    b.socket("back", at=(xb, 0, 0))
    b.socket("axle_front", at=(0, 0, AXZ))
    b.socket("roof", at=((xf + xb) / 2, 0, roof))


# ------------------------------------------------------------------------------------------------
# operator cabs
# ------------------------------------------------------------------------------------------------
@part("Cab.Operator", show=[{}, dict(style='crane'), dict(style='loader')])
def cab_operator(b, style='excavator'):
    """One-man glass operator cab on a steel frame; operator faces +X, door on the left (+Y).
    style 'excavator': 1.9 L x 1.3 W x 2.0 H (STD OPCAB_*), full-height front glass, upper part raked.
    style 'crane'    : same box, but the lower front glass leans forward-down from the floor (x +0.30 at the
                       floor to +0.95 at knee height) plus a floor window - quay crane / ship loader /
                       stacker cab, normally hung under a trolley or boom by its 'roof' socket.
    style 'loader'   : 1.9 L x 1.6 W x 2.3 H ROPS cab, chamfered front corners with corner glass, upper
                       glass tapering inwards - wheel loader / dozer / grader / ADT.
    ORIGIN: centre of the floor (x-centre of the 1.9 m length, y=0, z=0 underside).
    Extent: x +-0.95 (roof visor to +1.07), y +-0.65 (loader +-0.80, plus mirrors), z 0..2.0 (loader 2.3).
    Sockets: roof (0, 0, H: top, at the cab x-centre for every style), door (left side at floor level),
    front (front face AT FLOOR level: x +0.95 excavator, +0.90 loader, but only +0.30 for 'crane' whose
    lower front leans back), front_top (front face at knee height where the cab is longest: x +0.95;
    z 1.0 excavator, 0.8 crane, 0.9 loader)."""
    if style not in ('excavator', 'crane', 'loader'):
        raise ValueError("Cab.Operator style must be 'excavator', 'crane' or 'loader'")
    m = b.buf()
    L, W, H = STD["OPCAB_L"], STD["OPCAB_W"], STD["OPCAB_H"]
    xr, xf, hw = -L / 2, L / 2, W / 2
    if style == 'excavator':
        zk, zt = 1.0, H - 0.12
        sh = _Shell([(0, xr, xf, hw, 0.05, 0.05), (zk, xr, xf, hw, 0.05, 0.05),
                     (zt, xr, xf - 0.22, hw - 0.03, 0.05, 0.05)]).build(m)
        sh.front(m, 0.12, zk - 0.05)
        sh.front(m, zk + 0.05, zt - 0.07)
        sh.side(m, ('r', 0.1), ('f', 0.1), zk + 0.05, zt - 0.1, sides=(-1,))
        sh.side(m, -0.05, ('f', 0.1), zk + 0.05, zt - 0.1, sides=(1,))          # door glass
        sh.side(m, ('r', 0.1), -0.17, zk + 0.05, zt - 0.1, sides=(1,))
        sh.side(m, -0.05, ('f', 0.1), 0.15, zk - 0.07, sides=(1,))              # lower door pane
        sh.rear(m, zk + 0.05, zt - 0.15)
        door = (-0.13, 0.012)
    elif style == 'crane':
        zk, zt = 0.8, H - 0.12
        sh = _Shell([(0, xr, 0.3, hw, 0.05, 0.05), (zk, xr, xf, hw, 0.05, 0.05),
                     (zt, xr, xf - 0.1, hw - 0.03, 0.05, 0.05)]).build(m)
        sh.front(m, 0.06, zk - 0.05)
        sh.front(m, zk + 0.06, zt - 0.07)
        sh.side(m, ('r', 0.1), ('f', 0.08), zk + 0.08, zt - 0.1)
        sh.side(m, -0.05, ('f', 0.1), 0.12, zk - 0.06)                          # lower knee panes
        sh.rear(m, zk + 0.3, zt - 0.15, half=0.35)
        _pane(m, [(-0.25, -hw + 0.12, 0), (0.24, -hw + 0.12, 0), (0.24, hw - 0.12, 0), (-0.25, hw - 0.12, 0)],
              (0, 0, -1))                                                       # floor window
        door = (-0.13, 0.035)
    else:
        L, W, H = 1.9, 1.6, 2.3
        xr, xf, hw = -L / 2, L / 2, W / 2
        zk, zt = 0.9, H - 0.12
        sh = _Shell([(0, xr, xf - 0.05, hw, 0.28, 0.05), (zk, xr, xf, hw, 0.3, 0.05),
                     (zt, xr + 0.1, xf - 0.16, hw - 0.14, 0.26, 0.05)]).build(m)
        sh.front(m, 0.15, zk - 0.06)
        sh.front(m, zk + 0.06, zt - 0.08)
        sh.corner(m, zk + 0.06, zt - 0.08)
        sh.side(m, ('r', 0.1), ('f', 0.06), zk + 0.06, zt - 0.1, sides=(-1,))
        sh.side(m, -0.1, ('f', 0.06), zk + 0.06, zt - 0.1, sides=(1,))
        sh.side(m, ('r', 0.1), -0.22, zk + 0.06, zt - 0.1, sides=(1,))
        sh.side(m, -0.1, ('f', 0.06), 0.15, zk - 0.08, sides=(1,))
        sh.rear(m, zk + 0.06, zt - 0.15)
        _mirrors(m, xf - 0.32, hw, 1.45, reach=0.2, h=0.36, w=0.12)
        door = (-0.18, 0.012)
    # door on the left: dark rear-edge seam + sill strip, grab rail
    xd, td = door
    sh.side(m, xd, xd + 0.04, 0.04, zk - 0.005, sides=(1,), mat="dark", t=td)
    sh.side(m, xd, xd + 0.04, zk + 0.005, zt - 0.03, sides=(1,), mat="dark", t=td)
    sh.side(m, xd, ('f', 0.04), 0.03, 0.07, sides=(1,), mat="dark", t=0.012)
    m.tube((xd - 0.08, hw + 0.045, 0.45), (xd - 0.08, hw + 0.045, 1.35), 0.02, mat="accent", segs=4)
    for z in (0.45, 1.35):
        m.tube((xd - 0.08, hw - 0.02, z), (xd - 0.08, hw + 0.045, z), 0.015, mat="accent", segs=4)
    # roof: thin slab with overhang (longer visor in front) + crowned cap + work lights
    xr_t, xf_t, hw_t = sh.at(zt)[0], sh.at(zt)[1], sh.at(zt)[2]
    cx = (xr_t + xf_t) / 2 + 0.06
    m.box((xf_t - xr_t + 0.26, 2 * hw_t + 0.14, 0.07), at=(cx, 0, zt), origin='b')
    m.box((xf_t - xr_t - 0.1, 2 * hw_t - 0.1, 0.05), at=(cx - 0.06, 0, zt + 0.07), origin='b', taper=(0.9, 0.85))
    for s in (1, -1):
        m.box((0.1, 0.2, 0.09), at=(xf_t + 0.1, s * (hw_t - 0.18), zt + 0.115), mat="metal")
        m.box((0.02, 0.17, 0.065), at=(xf_t + 0.155, s * (hw_t - 0.18), zt + 0.115), mat="lens")
    b.commit("cab", m)
    b.light("work", "work", at=(xf_t + 0.2, 0, zt + 0.1), pitch=-60 if style == 'crane' else -25)
    if style == 'loader':
        b.light("work_rear", "work", at=(xr_t - 0.1, 0, zt + 0.1), pitch=-32, yaw=180)
    b.socket("roof", at=(0, 0, H))
    b.socket("door", at=(0.3, hw, 0))
    b.socket("front", at=(sh.at(0)[1], 0, 0))
    b.socket("front_top", at=(sh.at(zk)[1], 0, zk))


@part("Cab.Haul")
def cab_haul(b):
    """Mining haul truck cab (CAT 793 / Komatsu 930E class): two-seat ROPS box cab with big glass, roof with
    a forward sun-visor overhang and A/C unit, mirrors on long stays.  Sits on the deck, front-left.
    ORIGIN: centre of the floor.  Operator faces +X.
    Extent: x -1.14 (roof overhang; walls -1.10) .. +1.10 (visor to +1.28), y +-1.00 (roof +-1.03, mirrors
    +-1.45), z 0..2.20.  Door on the left (+Y) with grab rails; dark kick band round the bottom 0.28 m.
    Sockets: roof, door (left side at floor), front."""
    m = b.buf()
    zk, zt = 0.95, 1.98
    sh = _Shell([(0, -1.1, 1.04, 1.0, 0.14, 0.06), (zk, -1.1, 1.1, 1.0, 0.14, 0.06),
                 (zt, -1.06, 0.96, 0.94, 0.14, 0.06)]).build(m)
    sh.front(m, zk + 0.08, zt - 0.1, n=2, gap=0.08)
    sh.corner(m, zk + 0.08, zt - 0.1, inset=0.15)
    sh.side(m, -0.15, ('f', 0.06), zk + 0.08, zt - 0.12)
    sh.side(m, ('r', 0.1), -0.27, zk + 0.08, zt - 0.12)
    sh.side(m, -0.15, 0.62, 0.15, zk - 0.1, sides=(1,), mat="dark")          # door lower panel
    sh.rear(m, zk + 0.15, zt - 0.2)
    # kick band round the base, door seams and grab rails
    sh.side(m, ('r', 0.0), ('f', 0.0), 0.01, 0.28, mat="dark", t=0.012)
    sh.front(m, 0.01, 0.28, margin=0.0, mat="dark", t=0.012)
    sh.rear(m, 0.01, 0.28, margin=0.0, mat="dark", t=0.012)
    sh.corner(m, 0.01, 0.28, inset=0.0, mat="dark", t=0.012)
    for x in (-0.21, 0.66):
        sh.side(m, x, x + 0.04, 0.28, zk - 0.005, sides=(1,), mat="dark", t=0.012)
    for x in (-0.3, 0.8):
        m.tube((x, 1.05, 0.35), (x, 1.05, 1.25), 0.022, mat="accent", segs=4)
        for z in (0.35, 1.25):
            m.tube((x, 0.98, z), (x, 1.05, z), 0.016, mat="accent", segs=4)
    m.box((2.42, 2.06, 0.08), at=(0.07, 0, zt), origin='b')                   # roof with visor
    m.box((0.9, 1.1, 0.14), at=(-0.5, 0, zt + 0.08), origin='b', mat="metal")  # A/C
    for s in (1, -1):
        m.box((0.1, 0.24, 0.1), at=(1.2, s * 0.7, zt + 0.13), mat="metal")    # work lights
        m.box((0.02, 0.2, 0.075), at=(1.255, s * 0.7, zt + 0.13), mat="lens")
    _mirrors(m, 0.9, 1.0, 1.5, reach=0.36, h=0.55, w=0.18)
    b.commit("cab", m)
    b.light("work", "flood", at=(1.3, 0, zt + 0.1), pitch=-30)
    b.socket("roof", at=(0, 0, 2.2))
    b.socket("door", at=(0.25, 1.0, 0))
    b.socket("front", at=(1.04, 0, 0))


@part("Cab.Loco", show=[{}, dict(width=2.7, ends=1)])
def cab_loco(b, width=3.0, length=2.8, height=2.5, ends=2):
    """Locomotive cab, full width, to sit on a loco frame / walkway deck: walls vertical to the belt
    (z=1.08) then the windscreen end(s) rake back 0.15 m (8 deg), low three-facet roof with radiused
    shoulders, paired windscreens with visor and a proud headlight / number box above them, side entry
    doors (with window and grab rails) at the rear of each side wall, sliding side windows, dark sill band,
    end handrail, roof horns and A/C unit.
    ORIGIN: centre of the floor.  +X = front (no.1) end.
    Extent: x +-length/2 (end handrail +0.07), y +-width/2 (walls at width/2-0.03, grab rails / drip
    rail to width/2), z 0..height (+0.2 for horns / A/C).
    Parameters: width (overall; STD RAIL_W = 3.0 max; 2.4+), length (1.6+), height (floor to roof crown,
                2.0+), ends = 2 raked windscreens on both ends, 1 = front only (the vertical rear wall
                gets a door with a window instead).
    Sockets: roof (crown centre), front / back (end walls at floor level)."""
    m = b.buf()
    hw = width / 2 - 0.03
    hl = length / 2
    zb, zs, rk = 1.08, height - 0.36, 0.15
    xf, xr = hl - rk, -hl + (rk if ends >= 2 else 0.0)
    sh = _Shell([(0, -hl, hl, hw, 0.03, 0.03),
                 (zb, -hl, hl, hw, 0.03, 0.03),
                 (zs, xr, xf, hw, 0.03, 0.03),
                 (zs + 0.17, xr, xf, hw * 0.95, 0.03, 0.03),
                 (height - 0.05, xr, xf, hw * 0.68, 0.03, 0.03),
                 (height, xr, xf, hw * 0.40, 0.03, 0.03)]).build(m)
    z0, z1 = zb + 0.1, zs - 0.1
    # ends: windscreens + visor + headlight box, or door wall
    for s, on in ((1, True), (-1, ends >= 2)):
        xe = xf if s > 0 else xr                       # end plane at eave height
        if on:
            (sh.front if s > 0 else sh.rear)(m, z0, z1, n=2, gap=0.26, margin=0.14)
            m.box((0.22, 2 * hw - 0.3, 0.04), at=(s * (abs(xe) + 0.1), 0, z1 + 0.07), rot=(0, s * 12, 0), mat="dark")
            m.box((0.2, 0.5, 0.2), at=(s * (abs(xe) + 0.02), 0, zs + 0.11), mat="metal")
            xl = s * (abs(xe) + 0.12)
            _pane(m, [(xl, -0.18, zs + 0.05), (xl, 0.18, zs + 0.05), (xl, 0.18, zs + 0.17), (xl, -0.18, zs + 0.17)],
                  (s, 0, 0), t=0.015, mat="lens")
            m.tube((s * (hl + 0.05), -hw + 0.2, zb - 0.1), (s * (hl + 0.05), hw - 0.2, zb - 0.1), 0.022,
                   mat="accent", segs=4)                # end handrail
            for sy in (1, -1):
                m.tube((s * (hl - 0.01), sy * (hw - 0.2), zb - 0.1), (s * (hl + 0.05), sy * (hw - 0.2), zb - 0.1),
                       0.016, mat="accent", segs=4)
        else:
            x = s * hl
            _pane(m, [(x, -0.35, 0.05), (x, 0.35, 0.05), (x, 0.35, 1.95), (x, -0.35, 1.95)], (s, 0, 0),
                  mat="dark", t=0.012)
            _pane(m, [(x, -0.22, 1.25), (x, 0.22, 1.25), (x, 0.22, 1.8), (x, -0.22, 1.8)], (s, 0, 0), t=0.03)
    # sides: entry door at the rear, sliding windows ahead of it, drip rail
    xd0 = -hl + (0.26 if ends >= 2 else 0.12)
    xd1 = xd0 + 0.6
    zd = min(1.95, zs - 0.04)
    xa, xb = xd1 + 0.16, xf - 0.14
    for sy in (1, -1):
        y = sy * hw
        for x in (xd0 - 0.03, xd1):
            _srect(m, x, x + 0.03, 0.05, zd, y)
        _srect(m, xd0, xd1, zd - 0.03, zd, y)
        _srect(m, xd0 + 0.1, xd1 - 0.1, z0 + 0.05, min(z1, zd - 0.1), y, mat="glass", t=0.02)
        for x in (xd0 - 0.1, xd1 + 0.08):                                         # grab rails
            m.tube((x, sy * (hw + 0.012), 0.2), (x, sy * (hw + 0.012), 1.25), 0.018, mat="accent", segs=4)
        if xb - xa >= 1.0:
            mid = (xa + xb) / 2
            _srect(m, xa, mid - 0.04, z0, z1, y, mat="glass", t=0.02)
            _srect(m, mid + 0.04, xb, z0, z1, y, mat="glass", t=0.02)
        elif xb - xa >= 0.3:
            _srect(m, xa, xb, z0, z1, y, mat="glass", t=0.02)
        m.box((xf - xr, 0.04, 0.04), at=((xf + xr) / 2, sy * (hw + 0.01), zs), mat="dark")     # drip rail
    # dark sill band right round
    sh.side(m, ('r', 0.0), ('f', 0.0), 0.0, 0.16, mat="dark", t=0.012)
    sh.front(m, 0.0, 0.16, margin=0.0, mat="dark", t=0.012)
    sh.rear(m, 0.0, 0.16, margin=0.0, mat="dark", t=0.012)
    # roof furniture
    m.box((min(1.1, length * 0.4), min(1.0, hw * 0.7), 0.2), at=(-hl * 0.45, 0, height - 0.03), origin='b',
          mat="metal", taper=(0.9, 0.9))
    for sy in (1, -1):
        m.tube((hl * 0.2, sy * 0.22, height + 0.08), (hl * 0.2 + 0.4, sy * 0.22, height + 0.08), 0.03,
               r2=0.08, mat="metal", segs=6)
    m.box((0.08, 0.6, 0.1), at=(hl * 0.2 + 0.02, 0, height - 0.03), origin='b', mat="metal")
    b.commit("cab", m)
    b.light("head_front", "beam", at=(xf + 0.2, 0, zs + 0.11), pitch=-8)
    if ends >= 2:
        b.light("head_rear", "beam", at=(xr - 0.2, 0, zs + 0.11), pitch=-8, yaw=180)
    b.socket("roof", at=(0, 0, height))
    b.socket("front", at=(hl, 0, 0))
    b.socket("back", at=(-hl, 0, 0))
