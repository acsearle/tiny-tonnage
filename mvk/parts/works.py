"""mvk.parts.works -- factories, workshops, offices and yard buildings (P.Works.*) for the game.

Everything stands on a thin concrete apron (top at z = 0.15, reaching 0.5 m below ground).  ORIGIN: ground, centre of
the footprint, unless stated.  Front = +X.  Walls 'body', details 'trim' and 'white', roofs 'roof'.

  Sawtooth VaultHall Warehouse Shed PowerHouse Workshop Depot EngineShed          halls
  HeavyHall                                                                       tall steelworks and fabrication halls
  Office Terminal Headquarters Laboratory Canteen ControlTower FireStation        people
  Gatehouse TruckGate Cabin FuelStation TruckWash                                 yard
  WaterTower Chimney ChimneyPair Stack

Walls are made with _Wall: windows and doors register an opening, close() then builds the wall around them, so
reveals are real.  u runs along a wall to the right as seen from outside: +y on the front, -x on the left (+Y) side."""
from math import sin, cos, tan, pi, radians, hypot, asin
from mvk.core import part
from mvk.parts.structures import ladder

Z0 = 0.15       # top of the apron


# ----------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------
def _apron(m, L, W, x=0.0, y=0.0, z=Z0):
    m.box((L, W, z + 0.5), at=(x, y, -0.5), origin='b', mat='concrete')


def _spaced(n, step):
    return [(i - (n - 1) / 2) * step for i in range(n)]


class _Wall:
    """Vertical wall whose outer face passes through (x, y) and looks towards yaw."""

    def __init__(self, m, x, y, yaw, length, height, z=Z0, t=0.3, mat='body'):
        self.m, self.x, self.y, self.yaw, self.L, self.H, self.z, self.t, self.mat = m, x, y, yaw, length, height, z, t, mat
        self.c, self.s, self.holes = cos(radians(yaw)), sin(radians(yaw)), []

    def p(self, u, o, z):
        """Item point at u along the wall, o out of it, z above ground."""
        return (self.x + self.c * o - self.s * u, self.y + self.s * o + self.c * u, z)

    def box(self, u, z, w, h, d, mat, o=0.0):
        """Box standing on z, from o to o+d out of the wall."""
        self.m.box((d, w, h), at=self.p(u, o + d / 2, z), rot=(0, 0, self.yaw), origin='b', mat=mat)

    def poly(self, pts, d, mat, o=0.0):
        self.m.extrude(pts, d, plane='YZ', center=False, at=self.p(0, o, 0), rot=(0, 0, self.yaw), mat=mat)

    def hole(self, u, z, w, h):
        self.holes.append((u - w / 2, u + w / 2, z, z + h))

    def window(self, u, z, w, h, n=2, bars=0, mat='white', sill=True, inset=0.16):
        """Glazed opening with n lights side by side and `bars` cross bars."""
        self.hole(u, z, w, h)
        self.box(u, z, w, h, 0.05, 'glass', -inset - 0.05)
        for i in range(n + 1):
            e = 0.05 if i == 0 else -0.05 if i == n else 0.0
            self.box(u - w / 2 + w * i / n + e, z, 0.1, h, 0.07, mat, -inset)
        for i in range(bars + 2):
            e = 0.0 if i == 0 else -0.1 if i == bars + 1 else -0.05
            self.box(u, z + h * i / (bars + 1) + e, w, 0.1, 0.06, mat, -inset)
        if sill:
            self.box(u, z - 0.12, w + 0.3, 0.12, 0.14, 'white', -0.02)

    def roller(self, u, w, h, mat='trim', frame='white', open=0.0, lights=0, z=Z0):
        """Roller / sectional door, raised by the fraction `open`; `lights` = window row in it."""
        self.hole(u, z, w, h)
        o, zb = -self.t + 0.05, z + h * open
        self.box(u, zb, w, h * (1 - open), 0.06, mat, o)
        n = max(1, int(round(h * (1 - open) / 0.75)))
        for i in range(n):
            self.box(u, zb + h * (1 - open) * i / n, w, 0.1, 0.05, mat, o + 0.05)
        if lights and h * (1 - open) > 2.4:
            for i in range(lights):
                self.box(u - w / 2 + w * (i + 0.5) / lights, zb + 1.62, w / lights - 0.35, 0.5, 0.05, 'glass', o + 0.04)
        for s in (-1, 1):
            self.box(u + s * (w / 2 + 0.12), z, 0.24, h + 0.24, 0.1, frame, -0.02)
        self.box(u, z + h, w, 0.24, 0.1, frame, -0.02)

    def door(self, u, mat='trim', w=1.1, h=2.2, canopy=True, z=Z0):
        self.hole(u, z, w, h)
        self.box(u, z, w, h, 0.06, mat, -0.2)
        self.box(u, z + 1.2, w * 0.55, 0.7, 0.03, 'glass', -0.15)
        if canopy:
            self.box(u, z + h + 0.2, w + 0.8, 0.12, 1.0, 'white', -0.02)

    def arch(self, u, z, w, h, frame='white', n=2, bars=3, mat='glass'):
        """Round-headed window or door laid on the wall (no opening): h includes the arch."""
        def prof(r, zb):
            zc = z + h - w / 2
            return [(u - r, zb), (u + r, zb)] + [(u + r * cos(pi * i / 8), zc + r * sin(pi * i / 8)) for i in range(9)]
        self.poly(prof(w / 2 + 0.18, z - 0.02), 0.1, frame, -0.02)
        self.poly(prof(w / 2, z), 0.12, mat, -0.02)
        for i in range(1, n):
            du = -w / 2 + w * i / n
            self.box(u + du, z, 0.09, h - w / 2 + (max(0.0, (w / 2) ** 2 - du * du)) ** 0.5, 0.05, frame, 0.09)
        for i in range(1, bars + 1):
            self.box(u, z + (h - w / 2) * i / bars - 0.04, w, 0.09, 0.05, frame, 0.09)
        self.box(u, z - 0.2, w + 0.5, 0.2, 0.2, 'white', -0.02)

    def lamp(self, b, name, u, z, kind='wall', o=0.35, pitch=-62, **kw):
        """Lamp on a short bracket: housing, glowing face, light."""
        self.box(u, z, 0.36, 0.14, o + 0.1, 'dark', -0.02)
        self.box(u, z - 0.05, 0.3, 0.05, 0.22, 'lens', o - 0.17)
        b.light(name, kind, at=self.p(u, o + 0.05, z - 0.08), pitch=pitch, yaw=self.yaw, **kw)

    def skirt(self, h=0.8, d=0.1, mat='trim', length=None):
        """Band along the foot of the wall that stops at doors; call it after the openings."""
        q = length or self.L
        for a, c in self.free(q):
            self.box((a + c) / 2, Z0, c - a, h, d, mat, -0.02)

    def free(self, length, z=Z0 + 0.5):
        """Runs (u0, u1) of the wall without an opening at height z."""
        out, u = [], -length / 2
        for h in sorted(h for h in self.holes if h[2] < z < h[3]):
            if h[0] - 0.24 > u:
                out.append((u, h[0] - 0.24))
            u = h[1] + 0.24
        return out + ([(u, length / 2)] if u < length / 2 else [])

    def close(self):
        """Build the wall around its openings."""
        us = sorted({-self.L / 2, self.L / 2, *(x for h in self.holes for x in h[:2])})
        runs = []
        for a, c in zip(us[:-1], us[1:]):
            if c - a < 1e-4:
                continue
            z, spans = self.z, []
            for h in sorted((h for h in self.holes if h[0] < c - 1e-4 and h[1] > a + 1e-4), key=lambda h: h[2]):
                if h[2] > z + 1e-4:
                    spans.append((z, h[2]))
                z = max(z, h[3])
            if self.z + self.H > z + 1e-4:
                spans.append((z, self.z + self.H))
            if runs and runs[-1][2] == spans:
                runs[-1][1] = c
            else:
                runs.append([a, c, spans])
        for a, c, spans in runs:
            for z, z1 in spans:
                self.box((a + c) / 2, z, c - a, z1 - z, self.t, self.mat, -self.t)


def _walls(m, L, W, H, x=0.0, y=0.0, t=0.3, mat='body', z=Z0):
    """Front, back, left, right walls of an L x W box; call _close() on them when the openings are in."""
    return (_Wall(m, x + L / 2, y, 0, W, H, z, t, mat), _Wall(m, x - L / 2, y, 180, W, H, z, t, mat),
            _Wall(m, x, y + W / 2, 90, L - 2 * t, H, z, t, mat), _Wall(m, x, y - W / 2, -90, L - 2 * t, H, z, t, mat))


def _close(*walls):
    for w in walls:
        w.close()


def _rib(m, p, q, w, h, mat, side=(1, 0, 0)):
    """Standing seam: three-sided strip of width w (along `side`) and height h from p to q."""
    v = []
    for a in (p, q):
        for s, k in ((-1, -0.02), (-1, h), (1, h), (1, -0.02)):
            v.append((a[0] + side[0] * s * w / 2, a[1] + side[1] * s * w / 2, a[2] + k))
    m.raw(v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (0, 1, 2, 3), (7, 6, 5, 4)], mat=mat)


def _gable(m, L, W, z, pitch=10.0, x=0.0, y=0.0, over=0.5, mat='roof', wall='body', seam=1.5, sky=0, t=0.3, ends=True,
           edge='white'):
    """Gable roof, ridge along X, on walls that end at z.  sky = number of rooflights per slope.  Returns ridge z."""
    k, th, half = tan(radians(pitch)), 0.22, W / 2 + over
    rz = z + W / 2 * k + th
    if ends:
        for s in (-1, 1):
            m.extrude([(-W / 2, z), (W / 2, z), (0, z + W / 2 * k)], t, plane='YZ', at=(x + s * (L / 2 - t / 2), y, 0), mat=wall)
    Lr = L + 2 * over
    m.extrude([(-half, rz - half * k), (0, rz), (half, rz - half * k), (half, rz - half * k - th), (0, rz - th),
               (-half, rz - half * k - th)], Lr, plane='YZ', at=(x, y, 0), mat=mat)
    n = max(1, int(round(Lr / seam)))
    for i in range(n + 1):
        xs = x - Lr / 2 + 0.06 + (Lr - 0.12) * i / n
        for s in (-1, 1):
            _rib(m, (xs, y, rz), (xs, y + s * half, rz - half * k), 0.12, 0.07, mat)
    m.box((Lr + 0.05, 0.5, 0.12), at=(x, y, rz - 0.02), origin='b', mat=mat)                  # ridge cap
    for s in (-1, 1):
        m.box((Lr, 0.2, 0.26), at=(x, y + s * (half + 0.08), rz - half * k - 0.2), mat=edge)   # gutter
        for e in (-1, 1):                                                                      # barge board
            m.beam((x + e * (Lr / 2 + 0.03), y, rz - 0.1), (x + e * (Lr / 2 + 0.03), y + s * half, rz - half * k - 0.1), 0.1, 0.32, mat=edge)
    for i in range(sky):
        xs = x - L / 2 + L * (i + 0.5) / sky
        for s in (-1, 1):
            v = [(xs + a * 0.65, y + s * W / 2 * f, rz - W / 2 * f * k + h) for h in (0.0, 0.11) for a, f in ((-1, 0.25), (1, 0.25), (1, 0.75), (-1, 0.75))]
            m.raw(v, [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat='glass')
    return rz


def _flat(m, L, W, z, x=0.0, y=0.0, up=0.5, t=0.3, cap='white', mat='roof', drop=0.35):
    """Flat roof deck and coping on walls that end at z + up; `cap` coping hangs `drop` down the face."""
    m.box((L - 2 * t + 0.02, W - 2 * t + 0.02, 0.2), at=(x, y, z - 0.2), origin='b', mat=mat)
    for s in (-1, 1):
        m.box((L + 0.16, t + 0.12, drop), at=(x, y + s * (W / 2 - t / 2 + 0.02), z + up - drop + 0.06), origin='b', mat=cap)
        m.box((t + 0.12, W - 2 * t - 0.08, drop), at=(x + s * (L / 2 - t / 2 + 0.02), y, z + up - drop + 0.06), origin='b', mat=cap)


def _unit(m, x, y, z, sx=2.4, sy=1.6, h=1.2, mat='white'):
    """Rooftop air handler with fan rings."""
    m.box((sx, sy, h), at=(x, y, z + 0.15), origin='b', mat=mat)
    m.box((sx - 0.3, sy - 0.3, 0.17), at=(x, y, z), origin='b', mat='metal')
    n = max(1, int(sx / 1.1))
    for i in range(n):
        m.cyl(0.4, 0.12, axis='Z', at=(x - sx / 2 + sx * (i + 0.5) / n, y, z + 0.15 + h + 0.05), segs=10, mat='dark')


def _cowl(m, x, y, z, r=0.45, h=1.1, mat='metal'):
    """Round roof ventilator."""
    m.lathe([(r * 0.7, 0), (r * 0.7, h * 0.55), (r * 1.25, h * 0.55), (r * 1.25, h * 0.8), (0, h)], axis='Z', at=(x, y, z), segs=10, mat=mat)


def _pt(b, name, at, parent=None, **rec):
    b.rig(b.empty(name, at=at, parent=parent), name=name, **rec)


def _pole(b, m, name, x, y, h=9.0):
    """Flagpole; the game flies the flag from its top."""
    m.cyl(0.25, 0.5, axis='Z', at=(x, y, Z0 + 0.1), segs=8, mat='concrete')
    m.tube((x, y, 0), (x, y, h), 0.07, r2=0.045, mat='white', segs=6)
    m.lathe([(0, -0.1), (0.1, 0), (0, 0.1)], axis='Z', at=(x, y, h + 0.08), segs=6, mat='accent')
    _pt(b, name, (x, y, h - 0.1))


def _shrubs(m, x0, y0, x1, y1, n, r=0.45, z=Z0):
    """Clipped hedge balls in a kerbed bed."""
    m.beam((x0, y0, z + 0.1), (x1, y1, z + 0.1), 1.2, 0.24, mat='white')
    for i in range(n):
        f = (i + 0.5) / n
        q = r * (1.0 if i % 2 else 0.8)
        m.lathe([(q * 0.7, 0), (q, q * 0.6), (q * 0.7, q * 1.4), (0, q * 1.7)], axis='Z', segs=7, smooth=False,
                at=(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, z + 0.2), rot=(0, 0, 40 * i), mat='leaf' if i % 2 else 'leaf2')


# ----------------------------------------------------------------------------------------------
# halls
# ----------------------------------------------------------------------------------------------
@part("Works.Sawtooth", show=[{}, dict(bays=3, width=18.0)])
def works_sawtooth(b, bays=5, bay=8.0, width=26.0, eave=6.0, rise=3.4):
    """Factory hall with a north-light roof: `bays` teeth along X, each a steep glazed face towards +X and a long
    sheet slope.  Roller doors on the front, tall windows between piers along the sides.
    Extent: x +-(bays*bay/2 + 1), y +-(width/2 + 1), z 0..eave+rise+0.4.  Sockets: door."""
    m = b.buf()
    L, W, H = bays * bay, float(width), float(eave)
    _apron(m, L + 2, W + 2)
    top = Z0 + H
    f, r, le, ri = _walls(m, L, W, H)
    nd = 2 if W > 20 else 1
    for u in _spaced(nd, W / nd):
        f.roller(u, 5.0, 4.6, lights=4)
        f.lamp(b, f"door{'lr'[u > 0]}", u, Z0 + 5.15, 'flood', range=22)
    f.door(0.0 if nd == 2 else W / 2 - 1.8)
    r.roller(0, 5.0, 4.6, lights=4)
    r.lamp(b, "rear", 0, Z0 + 5.15, 'flood', range=22)
    for w in (le, ri):
        for u in _spaced(bays * 2, bay / 2):
            w.window(u, 1.35, bay / 2 - 1.2, 3.4, n=2, bars=2)
        for u in _spaced(bays + 1, bay):
            u = max(-L / 2 + 0.35, min(L / 2 - 0.35, u))
            w.box(u, Z0, 0.6, H, 0.25, 'body', -0.02)
        w.skirt(0.7, 0.12, length=L)
        w.box(0, top - 0.25, L + 0.2, 0.35, 0.32, 'white', -0.02)
    for u in _spaced(2, W * 0.62):
        r.window(u, 1.35, W * 0.62 - 7.5, 3.4, n=4 if W > 20 else 2, bars=2)
    for w in (f, r):
        w.skirt(0.7, 0.12, length=W + 0.2)
        w.box(0, top - 0.25, W + 0.6, 0.35, 0.32, 'white', -0.02)
    _close(f, r, le, ri)
    lean = 0.7
    ln = hypot(lean, rise)
    nx, nz = rise / ln, lean / ln
    for i in range(bays):
        x0, x1 = -L / 2 + i * bay, -L / 2 + (i + 1) * bay
        m.extrude([(x0, top), (x1, top), (x1 - lean, top + rise)], W, plane='XZ', mat='body')

        def g(t, o):        # point on the glazed face
            return (x1 - lean * t + nx * o, top + rise * t + nz * o)
        m.extrude([g(0.1, -0.02), g(0.92, -0.02), g(0.92, 0.07), g(0.1, 0.07)], W - 0.8, plane='XZ', mat='glass')
        n = int(W / 1.6)
        for j in range(n + 1):
            y = -W / 2 + 0.4 + (W - 0.8) * j / n
            a, c = g(0.08, 0.08), g(0.94, 0.08)
            m.beam((a[0], y, a[1]), (c[0], y, c[1]), 0.12, 0.08, mat='white')
        for t in (0.07, 0.5, 0.95):
            a = g(t, 0.07)
            m.box((0.12, W - 0.4, 0.14), at=(a[0], 0, a[1]), mat='white')
        k = rise / (bay - lean)                      # sheet slope, sailing over the glass
        s0, s1 = (x0 + 0.12, top + 0.12 * k), (x1 - lean + 0.5, top + rise + 0.5 * k)
        m.extrude([s0, s1, (s1[0], s1[1] + 0.2), (s0[0], s0[1] + 0.2)], W + 0.7, plane='XZ', mat='roof')
        for j in range(int(W / 2) + 1):
            y = -W / 2 - 0.25 + (W + 0.5) * j / int(W / 2)
            _rib(m, (s0[0], y, s0[1] + 0.2), (s1[0], y, s1[1] + 0.2), 0.12, 0.07, 'roof', side=(0, 1, 0))
        for s in (-1, 1):
            m.beam((s0[0], s * (W / 2 + 0.38), s0[1] + 0.06), (s1[0], s * (W / 2 + 0.38), s1[1] + 0.06), 0.1, 0.34, mat='white')
        _cowl(m, x0 + bay * 0.45, 0, top + rise * 0.45 + 0.1)
    b.commit("hall", m)
    b.socket("door", at=(L / 2, 0, 0))


@part("Works.VaultHall", show=[{}, dict(vaults=1, length=24.0)])
def works_vault_hall(b, vaults=3, span=11.0, length=32.0, eave=5.5):
    """Mid-century shell-roof works: `vaults` thin barrel vaults side by side with their axes along X, glazed lunettes
    at both ends, a door under each.  Extent: x +-(length/2 + 1.2), y +-(vaults*span/2 + 1), z 0..eave+span*0.3."""
    m = b.buf()
    L, W, H = float(length), vaults * span, float(eave)
    _apron(m, L + 2.4, W + 2)
    top, rise = Z0 + H, span * 0.27
    f, r, le, ri = _walls(m, L, W, H)
    R = (span * span / 4 + rise * rise) / (2 * rise)
    half = asin(span / 2 / R)

    def arc(rad, k=1.0, n=10):
        return [(rad * sin(half * k * (2 * i / n - 1)), top + rise - R + rad * cos(half * k * (2 * i / n - 1))) for i in range(n + 1)]
    for i, y in enumerate(_spaced(vaults, span)):
        for w, s in ((f, 1), (r, -1)):
            if w is f or i % 2 == 0:
                w.roller(s * y, 5.0, 4.4, lights=4, mat='trim')
                w.lamp(b, f"{'fr'[w is r]}{i}", s * y, Z0 + 4.95, 'wall', range=16, cd=2500)
            else:
                w.window(s * y, 1.3, 6.0, 3.0, n=4, bars=1)
            x = s * (L / 2)
            m.extrude([(p[0] + y, p[1]) for p in arc(R)], 0.3, plane='YZ', at=(x - s * 0.15, 0, 0), mat='white')
            g = [(p[0] * 0.86 + y, top + 0.3 + (p[1] - top) * 0.8) for p in arc(R)]
            m.extrude(g, 0.1, plane='YZ', at=(x + s * 0.03, 0, 0), mat='glass')
            for j in (2, 4, 5, 6, 8):
                m.box((0.1, 0.14, g[j][1] - top - 0.3), at=(x + s * 0.1, g[j][0], top + 0.3), origin='b', mat='white')
            m.box((0.1, span * 0.8, 0.12), at=(x + s * 0.1, y, top + 0.95), mat='white')
        outer, inner = arc(R + 0.28), arc(R)
        m.extrude([(p[0] + y, p[1]) for p in outer + inner[::-1]], L + 2.2, plane='YZ', mat='body')
        for x in _spaced(int(L // 8) + 1, L / (L // 8)):            # stiffening ribs over the shell
            ro, ri2 = arc(R + 0.42), arc(R + 0.2)
            m.extrude([(p[0] + y, p[1]) for p in ro + ri2[::-1]], 0.35, plane='YZ', at=(x, 0, 0), mat='white')
        for x in _spaced(int(L // 8), L / (L // 8)):
            _cowl(m, x, y, top + rise + 0.2, 0.4, 0.9)
    for w in (le, ri):
        n = int(L // 4)
        for u in _spaced(n, L / n):
            w.window(u, 1.6, L / n - 0.9, 2.6, n=3, bars=1)
        w.box(0, top - 0.3, L + 2.2, 0.45, 0.4, 'white', -0.02)
        w.skirt(0.6, length=L)
    for w in (f, r):
        w.skirt(0.6, length=W + 0.16)
    _close(f, r, le, ri)
    b.commit("hall", m)
    b.socket("door", at=(L / 2, 0, 0))


@part("Works.Warehouse", show=[{}, dict(docks=4, depth=24.0)])
def works_warehouse(b, docks=9, depth=36.0, height=12.0, pitch=4.4, office=True):
    """Logistics warehouse: big flat-roofed box with a row of loading docks on the +X face (doors at 1.2 m, dock
    shelters, levellers, bumpers, canopy), a level-access door with ramp at the -Y end and a glazed two-storey
    office at the +Y end.  Extent: x -(depth/2+0.8)..(depth/2+4), y about docks*pitch + 18, z 0..height+2.
    Sockets: dock_1..dock_N (ground, on the wall line)."""
    m = b.buf()
    D, H, lvl = float(depth), float(height), 1.2
    W = docks * pitch + 7.0 + (11.0 if office else 1.0)
    yd = W / 2 - (11.0 if office else 1.0) - docks * pitch / 2           # centre of the dock row
    _apron(m, D + 1.6, W + 1.6)
    _apron(m, 5.0, W + 1.6, x=D / 2 + 1.6)
    f, r, le, ri = _walls(m, D, W, H)
    for i in range(docks):
        u = yd + ((docks - 1) / 2 - i) * pitch
        f.roller(u, 2.7, 2.9, z=lvl + Z0, mat='white', frame='dark')
        for s in (-1, 1):
            f.box(u + s * 1.6, lvl + 0.1, 0.4, 3.5, 0.5, 'dark', -0.02)      # shelter curtains, bumpers, wheel guides
            f.box(u + s * 1.15, 0.75, 0.3, 0.55, 0.3, 'dark', -0.02)
            m.beam(f.p(u + s * 1.55, 0.6, 0.21), f.p(u + s * 1.55, 3.8, 0.21), 0.16, 0.16, mat='accent')
        f.box(u, lvl + 3.35, 3.6, 0.45, 0.6, 'dark', -0.02)
        f.box(u, lvl - 0.1, 2.0, 0.12, 0.55, 'metal', -0.02)
        f.box(u + pitch / 2, 2.2, 0.35, 0.5, 0.12, 'red' if i % 3 == 1 else 'lens', -0.02)     # traffic light
        if i % 2 == 0:
            f.lamp(b, f"dock{i}", u, 6.35, 'flood', range=18, cd=6000, o=0.6)
        b.socket(f"dock_{i + 1}", at=f.p(u, 0, 0))
    wd = docks * pitch
    f.box(yd, Z0, wd, 1.05, 0.12, 'concrete', -0.02)
    f.box(yd, 5.7, wd + 0.6, 0.28, 1.9, 'white', -0.02)                      # canopy and its hangers
    f.box(yd, 5.63, wd + 0.8, 0.42, 0.12, 'trim', 1.85)
    for i in range(docks + 1):
        u = yd + (docks / 2 - i) * pitch
        m.beam(f.p(u, 0, 7.6), f.p(u, 1.7, 5.95), 0.1, 0.1, mat='white')
    ug = -W / 2 + 3.4
    f.roller(ug, 4.4, 4.8, mat='trim')
    f.lamp(b, "level", ug, 5.6, 'flood', range=18, cd=6000)
    f.door(-W / 2 + 6.55, canopy=False)
    zt = Z0 + H
    for w, n in ((f, W), (r, W), (le, D), (ri, D)):                          # colour band and panel joints
        w.box(0, zt - 2.6, n + 0.24, 1.5, 0.14, 'trim', -0.02)
        w.box(0, zt - 1.1, n + 0.24, 0.3, 0.14, 'white', -0.02)
        w.box(0, zt - 2.9, n + 0.24, 0.3, 0.14, 'white', -0.02)
        k = max(2, int(round(n / 6)))
        for i in range(k + 1):
            u = -n / 2 + 0.2 + (n - 0.4) * i / k
            if w is not f or (u < yd - wd / 2 - 7.2):
                w.box(u, Z0, 0.18, H - 2.9, 0.16, 'white', -0.02)
        if w is not f:
            w.box(0, Z0, n + 0.1, 1.0, 0.1, 'concrete', -0.02)
    r.door(W / 4)
    r.door(-W / 4)
    for w in (le, ri):
        w.door(D / 2 - 3)
        w.lamp(b, "side" + "lr"[w is ri], D / 2 - 3, 3.4)
    if office:
        yo, Wo, Ho, Lo = W / 2 - 5.4, 10.4, 7.6, 7.0
        xo = D / 2 + 3.2 - Lo / 2
        of, ob, ol, o_r = _walls(m, Lo, Wo, Ho, x=xo, y=yo, mat='white')
        for z in (0.9, 4.5):
            for u in (-3.3, 0, 3.3):
                if z > 1 or u:
                    of.window(u, z, 3.0, 2.5, n=2, mat='trim', sill=False)
            for w in (ol, o_r):
                w.window((-1.8 if w is o_r else 1.8) * -1 if w is ol else 1.8, z, 2.6, 2.5, n=2, mat='trim', sill=False)
        of.window(0, Z0, 2.6, 2.9, n=2, mat='trim', sill=False)
        of.box(0, 3.3, 5.0, 0.25, 1.8, 'trim', -0.02)
        b.light("office", "wall", at=of.p(0, 1.0, 3.2), pitch=-80)
        _close(of, ob, ol, o_r)
        _flat(m, Lo, Wo, Z0 + Ho - 0.45, x=xo, y=yo, up=0.45, cap='trim')
    _close(f, r, le, ri)
    _flat(m, D, W, zt - 0.6, up=0.6)
    for i in range(int(W // 9)):                                              # rooflights, plant
        y = -W / 2 + W * (i + 0.5) / int(W // 9)
        for x in (-D * 0.28, D * 0.08):
            m.box((D * 0.24, 1.6, 0.3), at=(x, y, zt - 0.62), origin='b', mat='white')
            m.box((D * 0.24 - 0.3, 1.3, 0.12), at=(x, y, zt - 0.33), origin='b', mat='glass')
    for y in _spaced(max(2, docks // 3), 9.0):
        _unit(m, D * 0.36, y, zt - 0.6, 2.2, 3.0, 1.3)
    b.commit("warehouse", m)


@part("Works.Shed", show=[{}, dict(sides='half'), dict(sides='closed')])
def works_shed(b, length=36.0, span=18.0, eave=7.0, sides='open', pitch=10.0, bay=6.0):
    """Steel portal-frame shed, ridge along X.  sides 'open' (frames and roof only), 'half' (sheeted down to 3.4 m, a
    low wall below) or 'closed' (walls, roller doors at both ends and two on +Y).
    Extent: x +-(length/2 + 1), y +-(span/2 + 1), z 0..eave + span/2*tan(pitch) + 0.5."""
    m = b.buf()
    L, W, H = float(length), float(span), float(eave)
    _apron(m, L + 2, W + 2)
    k, n = tan(radians(pitch)), max(1, int(round(L / bay)))
    zt = Z0 + H
    frame = 'trim' if sides != 'closed' else 'white'
    if sides != 'closed':
        yc = W / 2 - 0.3
        for i in range(n + 1):
            x = -L / 2 + 0.3 + (L - 0.6) * i / n
            for s in (-1, 1):
                m.box((0.45, 0.6, 0.5), at=(x, s * yc, Z0), origin='b', mat='concrete')
                m.box((0.26, 0.45, H - 0.2), at=(x, s * yc, Z0), origin='b', mat=frame)
                m.beam((x, s * (yc + 0.2), zt - 0.2), (x, 0, zt + W / 2 * k - 0.24), 0.26, 0.42, mat=frame)
                m.extrude([(s * (yc - 0.1), zt - 0.3), (s * (yc - 0.1), zt - 1.6), (s * (yc - 2.4), zt - 0.3 + 2.0 * k)], 0.12,
                          plane='YZ', at=(x, 0, 0), mat=frame)
        for s in (-1, 1):
            for j in range(4):                                          # purlins
                y = s * W / 2 * (0.12 + 0.27 * j)
                m.box((L, 0.12, 0.2), at=(0, y, zt + (W / 2 - abs(y)) * k - 0.1), mat='white')
            for i in (0, n - 1):                                        # wind bracing in the end bays
                xa, xb = -L / 2 + 0.3 + (L - 0.6) * i / n, -L / 2 + 0.3 + (L - 0.6) * (i + 1) / n
                for p, q in ((Z0 + 0.5, zt - 0.8), (zt - 0.8, Z0 + 0.5)):
                    if sides == 'open':
                        m.beam((xa, s * yc, p), (xb, s * yc, q), 0.1, 0.1, mat=frame, up=(0, 1, 0))
        if sides == 'half':
            for s in (-1, 1):
                m.box((L + 0.1, 0.14, H - 3.4), at=(0, s * (W / 2 + 0.02), Z0 + 3.4), origin='b', mat='body')
                for i in range(int(L / 1.5) + 1):
                    m.box((0.12, 0.08, H - 3.4), at=(-L / 2 + L * i / int(L / 1.5), s * (W / 2 + 0.12), Z0 + 3.4), origin='b', mat='body')
                m.box((L, 0.3, 1.2), at=(0, s * (W / 2 - 0.02), Z0), origin='b', mat='concrete')
        for i in range(n):
            if i % 2 == 0:
                x = -L / 2 + L * (i + 0.5) / n
                m.box((1.4, 0.3, 0.14), at=(x, 0, zt + W / 2 * k - 0.75), mat='dark')
                m.box((1.3, 0.24, 0.05), at=(x, 0, zt + W / 2 * k - 0.84), mat='lens')
                for s in (-0.5, 0.5):
                    m.box((0.04, 0.04, 0.5), at=(x + s, 0, zt + W / 2 * k - 0.45), mat='dark')
                b.light(f"bay{i}", "flood", at=(x, 0, zt + W / 2 * k - 0.9), pitch=-90, range=16, cd=5000, angle=70)
    else:
        f, r, le, ri = _walls(m, L, W, H)
        for w in (f, r):
            w.roller(0, 5.4, 5.6, lights=4)
            w.door(W / 2 - 2.2)
            w.lamp(b, "fr"[w is r], 0, 6.2, 'flood', range=20)
        for w in (le, ri):
            for i, u in enumerate(_spaced(n, L / n)):
                if w is le and i in (1, n - 2):
                    w.roller(u, 4.2, 4.6)
                    w.lamp(b, f"side{i}", u, 5.3, 'flood', range=18, cd=6000)
                else:
                    w.window(u, zt - 2.3, L / n - 1.2, 1.3, n=4)
            for i in range(n + 1):
                w.box(-L / 2 + 0.2 + (L - 0.4) * i / n, Z0, 0.35, H, 0.2, 'white', -0.02)
        for w, q in ((f, W), (r, W), (le, L), (ri, L)):
            w.skirt(1.1, 0.08, length=q)
        _close(f, r, le, ri)
    rz = _gable(m, L, W, zt, pitch, sky=n, ends=sides == 'closed')
    for x in (-L / 4, L / 4):
        _cowl(m, x, 0, rz, 0.5, 1.1)
    b.commit("shed", m)
    b.socket("door", at=(L / 2, 0, 0))


@part("Works.PowerHouse", show=[{}, dict(chimney=False)])
def works_power_house(b, length=28.0, width=13.0, height=10.5, chimney=True):
    """Brick mill / power house: tall round-headed windows between piers, corbelled eaves, stone bands, gable ends with
    an oculus, slate roof with a glazed lantern, a lower boiler house on -Y and a square brick chimney (smoke).
    Extent: x +-(length/2 + 1), y -(width/2 + 8.5)..(width/2 + 1), z 0..34."""
    m = b.buf()
    L, W, H = float(length), float(width), float(height)
    yo = 3.7                                    # main hall sits to the left, the boiler house to the right
    _apron(m, L + 2, W + 9.4)
    f, r, le, ri = _walls(m, L, W, H, y=yo, mat='brick')
    zt = Z0 + H
    n = max(3, int(round(L / 4.4)))
    nb = round(n * 0.65) if chimney else n - 1      # bays covered by the boiler house
    for w in (le, ri):
        for i, u in enumerate(_spaced(n, L / n)):
            if w is ri and i < nb:
                w.arch(u, 8.05, 2.3, 1.75, n=3, bars=1)
            else:
                w.arch(u, 1.7, 2.3, 6.8, n=3, bars=4)
        for i in range(n + 1):
            w.box(-L / 2 + 0.4 + (L - 0.8) * i / n, Z0, 0.8, H, 0.32, 'brick', -0.02)
    for w in (f, r):
        w.arch(0, Z0, 3.4, 5.2, n=2, bars=1, mat='trim')
        for u in (-W / 2 + 2.6, W / 2 - 2.6):
            w.arch(u, 1.7, 1.9, 6.4, n=2, bars=4)
        for u in (-W / 2 + 0.4, W / 2 - 0.4):
            w.box(u, Z0, 0.8, H, 0.32, 'brick', -0.02)
        w.lamp(b, "fr"[w is r], 0, 5.9)
        k = tan(radians(26))
        zc = zt + 1.5
        m.cyl(1.05, 0.2, axis='X', at=w.p(0, 0.0, zc), segs=14, mat='white')
        m.cyl(0.8, 0.28, axis='X', at=w.p(0, 0.0, zc), segs=14, mat='glass')
    for w, q in ((f, W), (r, W), (le, L), (ri, L)):
        w.box(0, zt - 0.75, q + 0.8, 0.35, 0.42, 'white', -0.02)
        w.box(0, zt - 0.4, q + 1.0, 0.4, 0.5, 'brick', -0.02)
        for a, c in [(-q / 2, q / 2)] if w in (le, ri) else [(-q / 2, -1.9), (1.9, q / 2)]:
            w.box((a + c) / 2, Z0, c - a, 1.0, 0.38, 'concrete', -0.02)
    _close(f, r, le, ri)
    rz = _gable(m, L, W, zt, 26, y=yo, over=0.55, wall='brick', seam=2.0)
    m.box((L * 0.6, 2.2, 1.5), at=(0, yo, rz - 0.9), origin='b', mat='white')      # lantern
    for s in (-1, 1):
        m.box((L * 0.6 - 0.6, 0.06, 0.65), at=(0, yo + s * 1.12, rz - 0.2), origin='b', mat='glass')
    m.extrude([(-1.5, 0), (1.5, 0), (0, 0.8)], L * 0.6 + 0.6, plane='YZ', at=(0, yo, rz + 0.6), mat='roof')
    # boiler house: lean-to against -Y
    Lb, Wb, Hb = nb * L / n - 1.0, 7.2, 5.2
    yb, xb = yo - W / 2 - Wb / 2, -L / 2 + Lb / 2 + 1.0
    f, r, _, ri = _walls(m, Lb, Wb, Hb, x=xb, y=yb, mat='brick')
    k = max(3, round(Lb / 4.6))
    for u in _spaced(k, Lb / k):
        ri.arch(u, 1.4, 2.2, 3.2, n=2, bars=2)
    f.roller(0, 3.6, 3.8)
    f.lamp(b, "boiler", 0, 4.6)
    r.arch(0, 1.4, 2.2, 3.2, n=2, bars=2)
    for w, q in ((f, Wb), (r, Wb), (ri, Lb)):
        w.box(0, Z0 + Hb - 0.35, q + 0.6, 0.35, 0.3, 'white', -0.02)
    _close(f, r, ri)
    z0, z1 = Z0 + Hb, Z0 + Hb + 2.1
    m.extrude([(yb - Wb / 2, z0), (yb + Wb / 2, z0), (yb + Wb / 2, z1)], Lb, plane='YZ', at=(xb, 0, 0), mat='brick')
    m.extrude([(yb - Wb / 2 - 0.5, z0 - 0.12), (yb + Wb / 2, z1 + 0.03), (yb + Wb / 2, z1 + 0.25), (yb - Wb / 2 - 0.5, z0 + 0.1)],
              Lb + 0.9, plane='YZ', at=(xb, 0, 0), mat='roof')
    k = int(Lb / 2)
    for i in range(k + 1):
        x = xb + (Lb + 0.7) * (i / k - 0.5)
        _rib(m, (x, yb - Wb / 2 - 0.5, z0 + 0.1), (x, yb + Wb / 2, z1 + 0.25), 0.12, 0.07, 'roof')
    m.box((Lb + 0.95, 0.12, 0.3), at=(xb, yb - Wb / 2 - 0.52, z0), mat='white')
    if chimney:
        x, y, h = xb + Lb / 2 + 4.6, yb + 0.6, 33.0
        m.box((4.2, 4.2, 3.0), at=(x, y, Z0), origin='b', mat='brick')
        m.box((4.5, 4.5, 0.35), at=(x, y, Z0 + 3.0), origin='b', mat='white')
        m.box((3.4, 3.4, h - 3.5), at=(x, y, Z0 + 3.35), origin='b', mat='brick', taper=(0.66, 0.66))
        for z, w in ((h * 0.7, 2.7), (h - 2.6, 2.6)):
            m.box((w, w, 0.4), at=(x, y, z), origin='b', mat='white')
        m.box((2.75, 2.75, 1.3), at=(x, y, h - 1.5), origin='b', mat='brick')
        m.box((3.0, 3.0, 0.35), at=(x, y, h - 0.2), origin='b', mat='white')
        m.box((1.7, 1.7, 0.1), at=(x, y, h + 0.12), origin='b', mat='dark')
        for s in (-1, 1):       # recessed-panel piers on the shaft base
            m.box((0.5, 4.4, 2.4), at=(x + s * 1.6, y, Z0), origin='b', mat='brick')
        m.beam((xb + Lb / 2 - 0.2, y, 2.2), (x - 1.9, y, 2.2), 1.6, 1.9, mat='brick')      # flue
        _pt(b, "smoke", (x, y, h + 0.3), rate=1.2)
    b.commit("house", m)


@part("Works.Workshop", show=[{}, dict(crane=False, bays=2)])
def works_workshop(b, bays=3, depth=14.0, height=6.6, crane=True):
    """Machine workshop: roller doors on +X, mono-pitch roof with a glazed clerestory, and (crane) an outdoor runway in
    front with a travelling bridge crane.
    Joints: trolley (forward, the bridge along its runway, + = away from the building), hoist (up, hook below the rails).
    Extent: x -(depth/2+8)..(depth/2+7.5) with the crane; the building sits at the rear.  Sockets: door_1.."""
    m = b.buf()
    bw, reach = 6.4, 13.0 if crane else 0.0
    D, W, H = float(depth), bays * bw, float(height)
    xo = -reach / 2
    _apron(m, D + 2 + reach, W + 2)
    f, r, le, ri = _walls(m, D, W, H, x=xo)
    for i, u in enumerate(_spaced(bays, bw)):
        f.roller(u, 4.6, 4.7, lights=3, open=0.0)
        f.lamp(b, f"door{i}", u, 5.35, 'flood', range=16, cd=5000)
        r.window(u, 2.0, 4.2, 2.6, n=4, bars=1)
        b.socket(f"door_{i + 1}", at=(xo + D / 2, u, 0))
    le.door(3.5)
    le.lamp(b, "side", 3.5, 3.3)
    for w in (le, ri):
        for u in ((-3.4, 0.2) if w is le else (-3.6, 0.0, 3.6)):
            w.window(u, 2.0, 2.6, 2.6, n=2, bars=1)
    zt, rise = Z0 + H, 2.6
    for w, q in ((f, W), (r, W), (le, D), (ri, D)):
        w.skirt(0.9, length=q)
        if w is not f:
            w.box(0, zt - 0.1, q + 0.3, 0.25, 0.15, 'white', -0.02)
    _close(f, r, le, ri)
    # roof rises to a clerestory at one third of the depth, front lean-to below it
    xf, xm, xr = xo + D / 2, xo + D / 6, xo - D / 2
    m.extrude([(xr, zt), (xf, zt), (xf, zt + 0.1), (xm, zt + 0.8), (xm, zt + rise), (xr, zt + 0.1)], W, plane='XZ', mat='body')
    k = (rise - 0.1) / (xm - xr)
    m.extrude([(xr - 0.5, zt + 0.1 - 0.5 * k), (xm + 0.7, zt + rise + 0.7 * k), (xm + 0.7, zt + rise + 0.22 + 0.7 * k),
               (xr - 0.5, zt + 0.32 - 0.5 * k)], W + 0.8, plane='XZ', mat='roof')
    q = 0.7 / (xf - xm)
    m.extrude([(xm, zt + 0.8), (xf + 0.5, zt + 0.1 - 0.5 * q), (xf + 0.5, zt + 0.32 - 0.5 * q), (xm, zt + 1.02)], W + 0.8, plane='XZ', mat='roof')
    m.box((0.12, W + 0.9, 0.34), at=(xf + 0.52, 0, zt + 0.2 - 0.5 * q), mat='white')
    m.box((0.12, W + 0.9, 0.34), at=(xm + 0.72, 0, zt + rise + 0.1 + 0.7 * k), mat='white')
    m.box((0.12, W - 0.8, 1.05), at=(xm + 0.04, 0, zt + 1.2), origin='b', mat='glass')
    nn = int(W / 1.6)
    for i in range(nn + 1):
        m.box((0.1, 0.12, 1.05), at=(xm + 0.12, -W / 2 + 0.4 + (W - 0.8) * i / nn, zt + 1.2), origin='b', mat='white')
    for i in range(int(W / 1.6) + 1):
        y = -W / 2 - 0.3 + (W + 0.6) * i / int(W / 1.6)
        _rib(m, (xr - 0.5, y, zt + 0.32 - 0.5 * k), (xm + 0.7, y, zt + rise + 0.22 + 0.7 * k), 0.12, 0.07, 'roof', side=(0, 1, 0))
        _rib(m, (xm, y, zt + 1.02), (xf + 0.5, y, zt + 0.32 - 0.5 * q), 0.12, 0.07, 'roof', side=(0, 1, 0))
    for y in _spaced(bays, bw):
        _cowl(m, xo - D / 4, y, zt + rise * 0.55, 0.45, 1.1)
    if crane:
        yr, zr, x0, x1 = W / 2 - 0.4, 6.3, xf + 0.3, xf + reach - 1.0
        for s in (-1, 1):
            m.box((x1 - x0, 0.3, 0.55), at=((x0 + x1) / 2, s * yr, zr - 0.55), origin='b', mat='trim')
            m.box((x1 - x0, 0.1, 0.12), at=((x0 + x1) / 2, s * yr, zr), origin='b', mat='metal')
            for x in (x0 + 4.2, x1 - 0.4):
                m.box((0.8, 0.8, 0.3), at=(x, s * yr, Z0), origin='b', mat='concrete')
                m.box((0.4, 0.3, zr - 0.7), at=(x, s * yr, Z0), origin='b', mat='trim')
                m.beam((x - 1.1, s * yr, zr - 0.6), (x, s * yr, zr - 1.8), 0.16, 0.16, mat='trim', up=(0, 1, 0))
            m.box((0.12, 0.3, 0.5), at=(x1 - 0.06, s * yr, zr), origin='b', mat='red')
        tr = b.joint("trolley", "forward", at=(x0 + 5.0, 0, zr), min=round(x0 + 1.5, 2), max=round(x1 - 1.4, 2), rate=0.8)
        g = b.buf()
        for x in (-0.45, 0.45):
            g.box((0.3, 2 * yr, 0.6), at=(x, 0, 0.32), origin='b', mat='accent')
        for s in (-1, 1):
            g.box((2.2, 0.36, 0.34), at=(0, s * yr, 0.06), origin='b', mat='accent')
        g.box((1.5, 1.3, 0.55), at=(0, 0, 0.95), origin='b', mat='white')
        g.cyl(0.28, 1.0, axis='Y', at=(0, 0, 0.75), segs=10, mat='dark')
        b.commit("bridge", g, parent=tr)
        ho = b.joint("hoist", "up", at=(0, 0, -1.2), parent=tr, min=-4.8, max=-0.6, rate=0.5)
        g = b.buf()
        g.box((0.36, 0.3, 0.5), at=(0, 0, -0.25), mat='accent')
        g.pipe([(0, 0, -0.45), (0, 0, -0.75), (0.16, 0, -0.95), (0, 0, -1.1), (-0.16, 0, -0.98)], 0.05, mat='metal', segs=6)
        b.commit("hook", g, parent=ho)
        _pt(b, "tip", (0, 0, -1.05), parent=ho)
        g = b.buf()
        for y in (-0.09, 0.09):
            g.box((1, 0.05, 0.05), at=(0.5, y, 0), mat='dark')
        b.aimed("rope", g, (x0 + 5.0, 0, zr + 0.7), (x0 + 5.0, 0, zr - 1.2), "hoist", parent=tr, stretch=True)
        for i, y in enumerate((-3.6, 3.4)):              # work in hand on trestles
            for s in (-1, 1):
                m.box((0.2, 1.5, 0.7), at=(x0 + 8.0 + s * 1.3, y, Z0), origin='b', mat='metal')
            if i:
                m.cyl(0.55, 4.0, axis='X', at=(x0 + 8.0, y, Z0 + 1.25), segs=14, mat='white')
            else:
                m.box((4.2, 0.9, 0.9), at=(x0 + 8.0, y, Z0 + 0.7), origin='b', mat='trim')
    b.commit("shop", m)


@part("Works.Depot", show=[{}])
def works_depot(b, bays=4, depth=18.0, height=6.8):
    """Vehicle maintenance depot: `bays` truck bays open to +X (clear 4.6 x 5.2 m), two with their glazed sectional doors
    down; lifts, benches and lights inside; two-storey office wing on +Y.
    Extent: x +-(depth/2 + 1.5), y about bays*6 + 9, z 0..9.  Sockets: bay_1.. (ground, on the door line)."""
    m = b.buf()
    bw, D, H, wo = 6.0, float(depth), float(height), 7.0
    W = bays * bw + 0.6
    yo = -wo / 2
    _apron(m, D + 3, W + wo + 2)
    f, r, le, ri = _walls(m, D, W, H, y=yo)
    zt = Z0 + H
    for i, u in enumerate(_spaced(bays, bw)):
        f.roller(u, 4.6, 5.2, lights=4, open=(0.84, 0.0, 0.84, 0.0)[i % 4], mat='trim')
        f.lamp(b, f"bay{i}", u, 6.1, 'flood', range=18, cd=5000)
        r.window(u, 2.6, 4.0, 2.4, n=4, bars=1)
        b.socket(f"bay_{i + 1}", at=(D / 2, yo + u, 0))
        if i % 2 == 0:
            y = yo + u
            m.box((D - 2, 0.9, 0.03), at=(0, y, Z0 - 0.01), origin='b', mat='dark')              # inspection pit, lift posts
            for s in (-1, 1):
                m.box((D - 2, 0.12, 0.05), at=(0, y + s * 0.55, Z0 - 0.01), origin='b', mat='accent')
                for x in (-3.5, 3.0):
                    m.box((0.5, 0.35, 2.6), at=(x, y + s * 2.2, Z0), origin='b', mat='accent')
            m.box((1.4, 0.3, 0.1), at=(3, y, zt - 0.35), mat='lens')
            m.box((0.7, 3.6, 0.95), at=(-D / 2 + 0.8, y, Z0), origin='b', mat='red')
            b.light(f"in{i}", "wall", at=(4, y, zt - 0.5), pitch=-90, range=10, cd=2500)
    ri.window(0, 2.6, D - 5, 2.4, n=7, bars=1)
    for u in _spaced(bays + 1, bw):
        f.box(u, Z0, 0.5, 1.1, 0.25, 'accent', -0.02)
    for w, q in ((f, W), (r, W), (ri, D)):
        w.box(0, zt - 0.1, q + 0.3, 0.75, 0.15, 'white', -0.02)
        w.box(0, zt - 0.4, q + 0.3, 0.3, 0.15, 'trim', -0.02)
    for w in (f, r, le, ri):
        w.H += 0.6
    _close(f, r, le, ri)
    _flat(m, D, W, zt, y=yo, up=0.6)
    for y in _spaced(bays, bw):
        m.box((D * 0.5, 1.8, 0.35), at=(-0.5, yo + y, zt - 0.01), origin='b', mat='white')
        m.box((D * 0.5 - 0.3, 1.5, 0.12), at=(-0.5, yo + y, zt + 0.33), origin='b', mat='glass')
        _cowl(m, -D / 2 + 2.2, yo + y, zt, 0.45, 1.1)
    # office wing
    yw, Dw = yo + W / 2 + wo / 2, D * 0.7
    xw = D / 2 - Dw / 2 + 0.6
    f, r, le, _ = _walls(m, Dw, wo, 6.6, x=xw, y=yw, mat='white')
    f.door(-1.8, h=2.4)
    f.window(1.1, 1.1, 3.0, 1.7, n=3, mat='trim')
    f.window(0, 4.3, 5.4, 1.6, n=5, mat='trim')
    f.lamp(b, "office", -1.8, 3.3)
    r.window(0, 4.3, 4.6, 1.6, n=4, mat='trim')
    for z in (1.1, 4.3):
        for u in _spaced(3, Dw / 3):
            le.window(u, z, Dw / 3 - 0.9, 1.6, n=3, mat='trim')
    for w in (f, r, le):
        w.box(0, 3.45, (wo if w is not le else Dw) + 0.1, 0.3, 0.1, 'trim', -0.02)
    _close(f, r, le)
    _flat(m, Dw, wo, Z0 + 6.2, x=xw, y=yw, up=0.4, cap='trim')
    _unit(m, xw - 2.5, yw, Z0 + 6.2)
    b.commit("depot", m)


@part("Works.EngineShed", show=[{}, dict(roads=2, length=44.0)])
def works_engine_shed(b, roads=1, length=30.0, spacing=5.4, wall='brick'):
    """Locomotive shed, open right through along X: `roads` tracks `spacing` apart on centre, no floor under them (4.4 m
    slot for the ballast).  Clear opening 4.2 m wide and 5.6 m above ground (5 m over the rail).  Gabled brick ends
    with doors folded back, side piers and round-headed windows, raised louvred ridge vent.  Lay the track separately.
    Sockets: road_1.. (track centre at the +X end, ground)."""
    m = b.buf()
    L, H, cw, ch = float(length), 7.0, 4.2, 5.6
    W = (roads - 1) * spacing + cw + 3.4
    ys = _spaced(roads, spacing)
    ed = [-W / 2 - 1] + [e for y in ys for e in (y - 2.2, y + 2.2)] + [W / 2 + 1]
    for a, c in zip(ed[::2], ed[1::2]):
        _apron(m, L + 2, c - a, y=(a + c) / 2)
    f, r, le, ri = _walls(m, L, W, H, z=0.0, t=0.45, mat=wall)
    zt = H
    for w, s in ((f, 1), (r, -1)):
        for y in ys:
            u = s * y
            w.hole(u, 0.0, cw, ch)
            w.box(u, ch, cw + 0.9, 0.55, 0.12, 'white', -0.02)
            w.lamp(b, f"{'fr'[w is r]}{ys.index(y)}", u, ch + 0.75, 'flood', range=18, cd=6000)
        for u in (min(ys) - cw / 2, max(ys) + cw / 2):      # leaves folded back flat against the end wall
            o = 1 if u > 0 else -1
            m.beam(w.p(u + o * 0.1, 0.1, ch / 2 + 0.1), w.p(u + o * 0.35, 2.0, ch / 2 + 0.1), 0.14, ch - 0.3, mat='trim')
            for z in (0.9, ch - 0.8):
                m.beam(w.p(u + o * 0.02, 0.1, z), w.p(u + o * 0.27, 2.0, z), 0.16, 0.22, mat='white')
        w.arch(0, zt + 0.15, *((1.1, 0.9) if roads == 1 else (1.7, 1.5)), n=2, bars=1)
        for u in (-W / 2 + 0.35, W / 2 - 0.35):
            w.box(u, 0, 0.7, H, 0.25, wall, -0.02)
    n = max(3, int(round(L / 5)))
    for w in (le, ri):
        for u in _spaced(n, L / n):
            w.hole(u, 1.9, 2.2, 3.4)
            w.box(u, 1.9, 2.2, 3.4, 0.06, 'glass', -0.3)
            for i in (-1, 0, 1):
                w.box(u + i * 1.05, 1.9, 0.1, 3.4, 0.08, 'white', -0.26)
            for z in (1.9, 3.0, 4.1, 5.2):
                w.box(u, z, 2.2, 0.1, 0.07, 'white', -0.26)
            w.box(u, 5.3, 2.7, 0.35, 0.14, 'white', -0.02)
            w.box(u, 1.75, 2.6, 0.15, 0.2, 'white', -0.02)
        for i in range(n + 1):
            w.box(-L / 2 + 0.35 + (L - 0.7) * i / n, 0, 0.7, H, 0.3, wall, -0.02)
        w.box(0, H - 0.35, L + 0.4, 0.35, 0.36, 'white', -0.02)
        w.box(0, Z0, L, 0.8, 0.12, 'concrete', -0.02)
    _close(f, r, le, ri)
    rz = _gable(m, L, W, zt, 24, wall=wall, t=0.45, seam=1.8, over=0.45)
    m.box((L * 0.72, 1.9, 1.3), at=(0, 0, rz - 0.55), origin='b', mat='body')
    for s in (-1, 1):
        for j in range(3):
            m.box((L * 0.72 - 0.6, 0.1, 0.12), at=(0, s * 0.99, rz + 0.02 + 0.24 * j), rot=(s * 25, 0, 0), mat='white')
    m.extrude([(-1.4, 0), (1.4, 0), (0, 0.7)], L * 0.72 + 0.6, plane='YZ', at=(0, 0, rz + 0.75), mat='roof')
    for i in range(1, n, 2):                                  # lights and tie beams inside
        x = -L / 2 + L * i / n
        m.box((0.2, W - 0.8, 0.3), at=(x, 0, H - 0.25), mat='white')
        for j, y in enumerate(ys):
            m.box((0.9, 0.3, 0.1), at=(x, y, H - 0.45), mat='lens')
            b.light(f"in{i}_{j}", "wall", at=(x, y, H - 0.5), pitch=-90, range=10, cd=2500)
    b.commit("shed", m)
    for i, y in enumerate(ys):
        b.socket(f"road_{i + 1}", at=(L / 2, y, 0))


# ----------------------------------------------------------------------------------------------
# offices and people
# ----------------------------------------------------------------------------------------------
@part("Works.Office", show=[{}, dict(storeys=3, length=18.0), dict(storeys=6, width=15.0)])
def works_office(b, storeys=4, length=24.0, width=13.0, storey_h=3.5):
    """Office block, long side towards +X: glass ribbon windows between projecting spandrels, recessed glazed ground
    floor on columns, stair tower at the -Y end, roof plant, entrance canopy, flagpole (flag).
    Extent: x +-(width/2 + 3), y +-(length/2 + 2.5), z 0..storeys*storey_h + 3.5.  Sockets: entrance."""
    m = b.buf()
    D, W, sh = float(width), float(length), float(storey_h)
    top = Z0 + storeys * sh + 0.4
    y0 = 1.6
    _apron(m, D + 6, W + 5.6)
    m.box((D - 0.7, W - 0.7, top - Z0 - 0.3), at=(0, y0, Z0), origin='b', mat='glass')
    m.box((D - 3.0, W - 3.0, 0.5), at=(0, y0, Z0), origin='b', mat='concrete')
    for k in range(1, storeys + 1):
        z = Z0 + k * sh
        lo, hi = (0.35, 0.95) if k < storeys else (0.45, 0.5)
        m.box((D, W, lo + hi), at=(0, y0, z - lo), origin='b', mat='body')
        for s in (-1, 1):                                       # thin sun shelf over each ribbon
            m.box((0.5, W + 0.1, 0.1), at=(s * (D / 2 + 0.15), y0, z - lo), origin='b', mat='white')
    n = int(round(W / 1.5))
    for k in range(storeys):
        za, h = Z0 + k * sh + (0.95 if k else 0.0), sh - 0.35 - (0.95 if k else 0.0)
        for s in (-1, 1):
            for i in range(n + 1):
                m.box((0.14, 0.12, h), at=(s * (D / 2 - 0.3), y0 - W / 2 + 0.42 + (W - 0.84) * i / n, za), origin='b', mat='white')
            q = int(round(D / 1.6))
            for i in range(q + 1):
                m.box((0.12, 0.14, h), at=(-D / 2 + 0.42 + (D - 0.84) * i / q, y0 + s * (W / 2 - 0.3), za), origin='b', mat='white')
    for s in (-1, 1):                                           # ground-floor columns
        for i in range(5):
            m.box((0.45, 0.45, sh), at=(s * (D / 2 - 0.24), y0 - W / 2 + 0.24 + (W - 0.48) * i / 4, Z0), origin='b', mat='body')
    m.box((D - 0.1, W - 0.1, 0.05), at=(0, y0, top + 0.12), origin='b', mat='roof')
    for s in (-1, 1):
        m.box((D + 0.1, 0.3, 0.3), at=(0, y0 + s * (W / 2 - 0.1), top + 0.1), origin='b', mat='white')
        m.box((0.3, W - 0.5, 0.3), at=(s * (D / 2 - 0.1), y0, top + 0.1), origin='b', mat='white')
    # stair tower
    yt, zt = y0 - W / 2 - 1.4, top + 2.8
    m.box((6.0, 3.6, zt - Z0), at=(0.8, yt, Z0), origin='b', mat='trim')
    m.box((6.2, 3.8, 0.3), at=(0.8, yt, zt), origin='b', mat='white')
    m.box((0.12, 1.3, zt - 4.6), at=(3.82, yt, 3.4), origin='b', mat='glass')
    for i in range(int((zt - 4.6) / 1.75) + 1):
        m.box((0.16, 1.5, 0.12), at=(3.84, yt, 3.4 + 1.75 * i), origin='b', mat='white')
        m.box((0.16, 1.5, 0.12), at=(-2.24, yt, 3.4 + 1.75 * i), origin='b', mat='white')
    m.box((0.12, 1.3, zt - 4.6), at=(-2.22, yt, 3.4), origin='b', mat='glass')
    for k in range(1, storeys + 1):
        m.box((6.1, 0.1, 0.16), at=(0.8, yt - 1.8, Z0 + k * sh), mat='white')
    m.box((0.1, 1.2, 2.2), at=(3.8, yt, Z0), origin='b', mat='white')
    m.box((3.4, 5.0, 1.5), at=(-0.8, y0 + W * 0.2, top + 0.1), origin='b', mat='white')      # plant room, coolers
    for i in range(3):
        m.box((3.5, 0.06, 0.12), at=(-0.8, y0 + W * 0.2 - 2.52, top + 0.5 + 0.35 * i), mat='metal')
    for y in (4.0, 6.5):
        _unit(m, 0.5, y0 + W * 0.2 - y, top + 0.17, 2.4, 1.8, 1.0)
    # entrance
    ye = y0 + W * 0.12
    m.box((2.8, 5.6, 0.28), at=(D / 2 + 1.1, ye, 3.0), origin='b', mat='trim')
    for s in (-1, 1):
        m.tube((D / 2 + 2.2, ye + s * 2.4, Z0), (D / 2 + 2.2, ye + s * 2.4, 3.05), 0.09, mat='white', segs=8)
    m.box((0.16, 2.6, 2.5), at=(D / 2 - 0.32, ye, Z0), origin='b', mat='trim')
    m.box((0.2, 1.05, 2.2), at=(D / 2 - 0.32, ye - 0.6, Z0), origin='b', mat='glass')
    m.box((0.2, 1.05, 2.2), at=(D / 2 - 0.32, ye + 0.6, Z0), origin='b', mat='glass')
    m.box((0.5, 3.0, 0.05), at=(D / 2 + 1.1, ye, 2.95), origin='b', mat='lens')
    b.light("entrance", "wall", at=(D / 2 + 1.1, ye, 2.9), pitch=-85, cd=2500)
    _shrubs(m, D / 2 + 1.2, ye - 4.2, D / 2 + 1.2, y0 - W / 2 + 1.0, 6)
    if ye + 3.8 < y0 + W / 2 - 2:
        _shrubs(m, D / 2 + 1.2, ye + 4.2, D / 2 + 1.2, y0 + W / 2 - 0.6, 5)
    _pole(b, m, "flag", D / 2 + 2.2, y0 + W / 2 + 0.2, 10.0)
    b.commit("office", m)
    b.socket("entrance", at=(D / 2 + 3, ye, 0))


@part("Works.Headquarters", show=[{}])
def works_headquarters(b, length=40.0, width=15.0):
    """Low glass-fronted head office: double-height lobby glazing under a thin sailing roof on slender columns, a painted
    two-storey wing at the -Y end, long pool and hedges in front, three flagpoles (flag, flag2, flag3).
    Extent: x +-(width/2 + 5), y +-(length/2 + 1.5), z 0..9.6.  Sockets: entrance."""
    m = b.buf()
    W, D = float(length), float(width)
    xo = -3.2
    _apron(m, D + 9, W + 3, x=0.3)
    # wing
    Lw, H = 13.0, 7.6
    yw = -W / 2 + Lw / 2
    f, r, le, ri = _walls(m, D, Lw, H + 0.5, x=xo, y=yw)
    for z in (1.1, 4.7):
        for w in (f, r):
            w.window(0, z, Lw - 1.6, 1.8, n=8, mat='trim')
        ri.window(0, z, D - 2.4, 1.8, n=8, mat='trim')
    _close(f, r, le, ri)
    _flat(m, D, Lw, Z0 + H, x=xo, y=yw)
    _unit(m, xo - 2, yw + 1.5, Z0 + H, 3.4, 2.0, 1.2)
    _unit(m, xo + 2.5, yw - 1.5, Z0 + H, 2.4, 2.0, 1.0)
    # glazed hall
    Lg, Hg = W - Lw, 6.6
    yg, dg = -W / 2 + Lw + Lg / 2, D - 2.6
    m.box((dg, Lg, Hg), at=(xo - 0.6, yg, Z0), origin='b', mat='glass')
    m.box((dg + 0.2, Lg + 0.14, 0.4), at=(xo - 0.6, yg, Z0), origin='b', mat='white')
    m.box((dg + 0.2, Lg + 0.14, 0.45), at=(xo - 0.6, yg, Z0 + 3.2), origin='b', mat='white')
    xf, n = xo - 0.6 + dg / 2, int(Lg / 1.8)
    for i in range(n + 1):
        for x in (xf, xf - dg):
            m.box((0.24, 0.12, Hg), at=(x, yg - Lg / 2 + 0.06 + (Lg - 0.12) * i / n, Z0), origin='b', mat='trim')
    for i in range(8):
        m.box((0.12, 0.2, Hg), at=(xf - dg * i / 7, yg + Lg / 2, Z0), origin='b', mat='trim')
    zr = Z0 + Hg
    m.box((D + 2.2, Lg + 2.2, 0.55), at=(xo + 0.7, yg + 0.8, zr), origin='b', mat='white')        # sailing roof
    m.box((D + 1.4, Lg + 1.4, 0.06), at=(xo + 0.7, yg + 0.8, zr + 0.53), origin='b', mat='roof')
    m.box((dg * 0.45, Lg * 0.55, 1.1), at=(xo - 1, yg, zr + 0.5), origin='b', mat='white')          # lantern over the lobby
    m.box((dg * 0.45 + 0.08, Lg * 0.55 - 0.6, 0.6), at=(xo - 1, yg, zr + 0.75), origin='b', mat='glass')
    m.box((dg * 0.45 - 0.6, Lg * 0.55 + 0.08, 0.6), at=(xo - 1, yg, zr + 0.75), origin='b', mat='glass')
    for i in range(7):
        y = yg - Lg / 2 + 1.0 + (Lg + 0.2) * i / 6
        m.tube((xf + 2.6, y, Z0), (xf + 2.6, y, zr + 0.05), 0.13, mat='white', segs=8)
    ye = yg - 3
    m.box((1.6, 3.6, 2.9), at=(xf + 0.7, ye, Z0), origin='b', mat='trim')
    m.box((0.1, 2.8, 2.4), at=(xf + 1.5, ye, Z0), origin='b', mat='glass')
    m.box((0.14, 0.12, 2.4), at=(xf + 1.5, ye, Z0), origin='b', mat='white')
    for i, y in enumerate((yg - Lg / 3, yg, yg + Lg / 3)):
        m.box((0.5, 1.6, 0.05), at=(xf + 1.4, y, zr - 0.04), origin='b', mat='lens')
        b.light(f"soffit{i}", "wall", at=(xf + 1.6, y, zr - 0.1), pitch=-88, range=14, cd=2500)
    # forecourt: pool with kerb, hedges, flags
    xp = xo + D / 2 + 5.2
    m.box((3.4, 15.0, 0.45), at=(xp - 0.6, yg + 3.2, 0), origin='b', mat='white')
    m.box((2.8, 14.4, 0.03), at=(xp - 0.6, yg + 3.2, 0.45), origin='b', mat='water')
    _shrubs(m, xo + D / 2 + 1.2, -W / 2 + 0.6, xo + D / 2 + 1.2, -W / 2 + Lw - 0.6, 9)
    for i in range(3):
        _pole(b, m, "flag" + ("" if i == 0 else str(i + 1)), xp - 0.2, -W / 2 + 2.2 + 3.0 * i, 10.5)
    b.commit("hq", m)
    b.socket("entrance", at=(xo + D / 2 + 7, ye, 0))


@part("Works.Laboratory", show=[{}])
def works_laboratory(b):
    """Laboratory and administration wing: two-storey white block with framed windows and vertical fins, a glazed link and
    a single-storey wing in front (an L plan), a bank of fume stacks on the roof (smoke, faint) and a gas tank pen.
    Extent: x -10..11, y +-14, z 0..11.5.  Sockets: entrance."""
    m = b.buf()
    _apron(m, 22, 28, x=0.5)
    zt = Z0 + 7.2
    f, r, le, ri = _walls(m, 10.0, 26.0, 7.7, x=-4.2, mat='white')
    for z in (1.0, 4.5):
        for i, u in enumerate(_spaced(8, 3.15)):
            if u < 3.5 or z > 4:
                f.window(u, z, 2.2, 1.9, n=2, mat='trim', sill=False)
            r.window(u, z, 2.2, 1.9, n=2, mat='trim', sill=False)
    for w in (f, r):
        for i in range(9):                                     # fins
            if w is r or i < 6:
                w.box(3.15 * (i - 4), Z0 + 0.3, 0.16, 7.0, 0.5, 'body', -0.02)
        w.box(0, Z0 + 3.45, 25.6, 0.5, 0.12, 'body', -0.02)
    for w in (le, ri):
        w.window(0, 1.0, 1.5, 5.4, n=1, bars=3, mat='trim', sill=False)
        w.box(-3.2, Z0 + 0.02, 3.0, 7.0, 0.08, 'body', -0.02)
        w.box(3.2, Z0 + 0.02, 3.0, 7.0, 0.08, 'body', -0.02)
    _close(f, r, le, ri)
    _flat(m, 10.0, 26.0, zt, x=-4.2, cap='trim')
    # fume stacks on a plenum
    m.box((2.4, 11.0, 1.1), at=(-5.6, -4.0, zt), origin='b', mat='metal')
    for i in range(5):
        y = -8.4 + 2.2 * i
        m.lathe([(0.42, 1.1), (0.34, 1.6), (0.34, 3.4), (0.22, 3.9)], axis='Z', at=(-5.6, y, zt), segs=10, mat='white')
        m.cyl(0.38, 0.3, axis='Z', at=(-5.6, y, zt + 2.9), segs=10, mat='trim')
        if i % 2 == 0:
            _pt(b, "smoke" + ("" if i == 0 else str(i // 2 + 1)), (-5.6, y, zt + 3.95), rate=0.2)
    _unit(m, -3.0, 6.5, zt, 3.4, 2.2, 1.4)
    _unit(m, -6.4, 7.5, zt, 2.4, 2.0, 1.1)
    # link and low wing
    m.box((3.0, 4.4, 3.6), at=(2.1, 8.6, Z0), origin='b', mat='glass')
    m.box((3.0, 5.0, 0.3), at=(2.2, 8.6, Z0 + 3.6), origin='b', mat='trim')
    for x in (1.1, 2.3, 3.5):
        for s in (-1, 1):
            m.box((0.1, 0.1, 3.6), at=(x, 8.6 + s * 2.2, Z0), origin='b', mat='white')
    f, r, le, ri = _walls(m, 7.0, 11.0, 4.3, x=7.1, y=7.4)
    f.window(0, 1.0, 9.0, 2.0, n=6)
    le.window(0, 1.0, 4.4, 2.0, n=3)
    ri.window(-1.2, 1.0, 2.6, 2.0, n=2)
    ri.door(1.6, h=2.4)
    ri.lamp(b, "entrance", 1.6, 3.25)
    _close(f, r, le, ri)
    _flat(m, 7.0, 11.0, Z0 + 3.9, x=7.1, y=7.4, up=0.4)
    _unit(m, 7.0, 9.5, Z0 + 3.9, 2.4, 1.8, 0.9)
    # liquid gas tank in a pen
    m.cyl(0.95, 0.2, axis='Z', at=(6.6, -9.4, Z0 + 0.1), segs=14, mat='concrete')
    for a in range(3):
        m.tube((6.6 + 0.7 * cos(2.1 * a), -9.4 + 0.7 * sin(2.1 * a), Z0), (6.6 + 0.7 * cos(2.1 * a), -9.4 + 0.7 * sin(2.1 * a), 1.2), 0.08, mat='metal')
    m.lathe([(0, 0.9), (0.6, 1.0), (0.85, 1.35), (0.85, 5.4), (0.6, 5.75), (0, 5.85)], axis='Z', at=(6.6, -9.4, 0), segs=16, mat='white')
    m.cyl(0.87, 0.5, axis='Z', at=(6.6, -9.4, 4.4), segs=16, mat='trim')
    m.handrail([(5.0, -11.2, Z0), (8.4, -11.2, Z0), (8.4, -7.6, Z0), (5.0, -7.6, Z0), (5.0, -11.2, Z0)], h=1.5, post_every=1.8, mat='white')
    m.pipe([(5.7, -9.4, 1.4), (0.9, -9.4, 1.4)], 0.07, mat='metal', segs=6)
    m.box((5.0, 7.5, 0.04), at=(4.0, -1.8, Z0 - 0.01), origin='b', mat='leaf')      # lawn in the angle of the L
    _shrubs(m, 6.9, -5.4, 6.9, 1.4, 7)
    b.commit("lab", m)
    b.socket("entrance", at=(5.5, 1.5, 0))


@part("Works.Canteen", show=[{}])
def works_canteen(b):
    """Works canteen: single-storey pavilion with a lifted mono-pitch roof on timber beams, glazed front, kitchen block with
    an extract flue (smoke, faint) and a timber terrace with parasols and picnic tables.
    Extent: x -7.5..9, y +-9.5, z 0..6.2.  Sockets: entrance."""
    m = b.buf()
    _apron(m, 16.5, 19, x=0.75)
    f, r, le, ri = _walls(m, 9.0, 16.0, 3.3, x=-2.0)
    f.window(1.6, 0.5, 11.6, 2.9, n=8)
    f.door(-6.0, h=2.4, canopy=False)
    r.window(4.4, 1.5, 4.0, 1.3, n=4)
    r.door(-5.0)
    r.lamp(b, "rear", -5.0, 3.1)
    for w in (le, ri):
        w.window(-1.8 if w is ri else 1.8, 1.0, 3.2, 2.0, n=2)
        w.skirt(length=9.1)
    for w in (f, r):
        w.skirt(0.34 if w is f else 0.8, length=16.16)
    _close(f, r, le, ri)
    # roof rises towards the terrace, over a clerestory
    zt, xr, xf = Z0 + 3.3, -6.5, 2.5
    m.extrude([(xr, zt), (xf, zt), (xf, zt + 0.3), (xr, zt + 0.3)], 16.0, plane='XZ', mat='body')
    m.extrude([(xr + 0.3, zt + 0.3), (xf - 0.1, zt + 0.3), (xf - 0.1, zt + 1.5), (xr + 0.3, zt + 0.42)], 15.7, plane='XZ', mat='glass')
    k = 1.2 / 9.0

    def zz(x):
        return zt + 0.42 + (x - xr) * k
    for y in _spaced(6, 3.14):
        m.beam((xr - 0.5, y, zz(xr - 0.5) + 0.02), (xf + 2.4, y, zz(xf + 2.4) + 0.02), 0.18, 0.34, mat='timber')
        m.box((0.14, 0.14, zz(xf + 2.0) - Z0), at=(xf + 2.0, y, Z0), origin='b', mat='white')
    xa, xb = xr - 0.7, xf + 2.7
    m.extrude([(xa, zz(xa) + 0.18), (xb, zz(xb) + 0.18), (xb, zz(xb) + 0.4), (xa, zz(xa) + 0.4)], 17.4, plane='XZ', mat='roof')
    for x, d in ((xa, -0.05), (xb, 0.05)):
        m.box((0.1, 17.5, 0.36), at=(x + d, 0, zz(x) + 0.27), mat='white')
    for s in (-1, 1):
        m.beam((xa, s * 8.74, zz(xa) + 0.27), (xb, s * 8.74, zz(xb) + 0.27), 0.1, 0.36, mat='white')
    for i in range(10):
        y = -8.5 + 17.0 * i / 9
        _rib(m, (xa, y, zz(xa) + 0.4), (xb, y, zz(xb) + 0.4), 0.12, 0.07, 'roof', side=(0, 1, 0))
    m.cyl(0.32, 1.7, axis='Z', at=(-4.6, 4.6, zz(-4.6) + 1.1), segs=10, mat='metal')
    m.cyl(0.46, 0.2, axis='Z', at=(-4.6, 4.6, zz(-4.6) + 2.0), segs=10, mat='metal')
    _pt(b, "smoke", (-4.6, 4.6, zz(-4.6) + 2.2), rate=0.3)
    for i, y in enumerate((-4.5, 1.6, 6.4)):
        m.box((0.3, 1.0, 0.06), at=(xf + 1.0, y, zz(xf + 1.0) - 0.22), mat='lens')
        b.light(f"terrace{i}", "wall", at=(xf + 1.0, y, zz(xf + 1.0) - 0.3), pitch=-80, range=10)
    # terrace
    m.box((6.0, 16.6, 0.16), at=(5.5, 0.6, Z0), origin='b', mat='timber')
    zd = Z0 + 0.16
    for i, y in enumerate((-4.6, -0.2, 4.2, 8.0)):
        x = 6.6 if i % 2 else 6.9
        m.box((0.8, 1.9, 0.08), at=(x, y, zd + 0.7), origin='b', mat='white')
        m.box((0.14, 1.2, 0.7), at=(x, y, zd), origin='b', mat='white')
        for s in (-1, 1):
            m.box((0.32, 1.9, 0.07), at=(x + s * 0.72, y, zd + 0.42), origin='b', mat='timber')
            m.box((0.1, 1.2, 0.42), at=(x + s * 0.72, y, zd), origin='b', mat='white')
        if i < 3:
            m.tube((x, y, zd), (x, y, zd + 2.7), 0.05, mat='white', segs=6)
            for j in range(8):                                # striped parasol
                a, c = pi * j / 4, pi * (j + 1) / 4
                v = [(x, y, zd + 2.75), (x + 1.45 * cos(a), y + 1.45 * sin(a), zd + 2.2), (x + 1.45 * cos(c), y + 1.45 * sin(c), zd + 2.2),
                     (x, y, zd + 2.62)]
                m.raw(v, [(0, 1, 2), (3, 2, 1), (0, 2, 3), (0, 3, 1)], mat='trim' if j % 2 else 'white')
    _shrubs(m, 8.4, -7.0, 8.4, -2.0, 5, r=0.4)
    b.commit("canteen", m)
    b.socket("entrance", at=(4.0, -6.0, 0))


@part("Works.ControlTower", show=[{}, dict(height=36.0)])
def works_control_tower(b, height=26.0):
    """Port or airfield control tower: glazed base building, tapering shaft with a window slot, balcony and flared glass
    cab, rotating radar scanner on the roof.  Joint: fan (yaw, no limits).  height = floor of the cab.
    Extent: x -6.5..7.5, y +-8, z 0..height+9."""
    m = b.buf()
    H = float(height)
    _apron(m, 14, 16, x=0.5)

    def octa(r, z, x=0.0):
        return [(x + r * cos(radians(22.5 + 45 * i)), r * sin(radians(22.5 + 45 * i)), z) for i in range(8)]
    m.loft([octa(2.9, Z0), octa(2.25, H * 0.7), octa(2.25, H - 3.0), octa(3.9, H - 0.6), octa(3.9, H)], mat='body')
    for a in (0, 180):                                          # window slots up the shaft, with ledges
        for i in range(int((H - 9) / 3.0)):
            z = 5.4 + 3.0 * i
            r = (2.9 + (2.25 - 2.9) * min(1, z / (H * 0.7))) * cos(radians(22.5))
            m.box((0.3, 0.9, 1.7), at=(r * cos(radians(a)), 0, z), rot=(0, 0, a), origin='b', mat='glass')
            m.box((0.5, 1.3, 0.14), at=(r * cos(radians(a)), 0, z - 0.14), rot=(0, 0, a), origin='b', mat='white')
    for z0, z1, mat in ((H - 0.75, H - 0.2, 'trim'), (H * 0.7 - 0.3, H * 0.7 + 0.1, 'white')):
        r = 4.0 if mat == 'trim' else 2.36
        m.loft([octa(r, z0), octa(r, z1)], mat=mat)
    m.loft([octa(4.7, H), octa(4.7, H + 0.2)], mat='white')                       # balcony
    m.handrail(octa(4.55, H + 0.2) + [octa(4.55, H + 0.2)[0]], post_every=1.8, mat='white')
    m.loft([octa(3.3, H + 0.2), octa(3.35, H + 1.1)], mat='white')
    m.loft([octa(3.3, H + 1.1), octa(3.95, H + 3.5)], mat='glass')
    m.loft([octa(3.6, H + 1.05), octa(3.6, H + 1.2)], mat='trim')
    for p, q in zip(octa(3.33, H + 1.1), octa(3.98, H + 3.5)):
        m.beam(p, q, 0.16, 0.16, mat='white')
    m.loft([octa(4.3, H + 3.5), octa(4.4, H + 3.75), octa(4.1, H + 4.1)], mat='trim')
    m.loft([octa(3.6, H + 4.1), octa(1.4, H + 4.6)], mat='roof')
    m.cyl(0.9, 0.9, axis='Z', at=(0, 0, H + 4.95), segs=10, mat='white')
    m.tube((-1.9, 1.4, H + 4.2), (-1.9, 1.4, H + 8.6), 0.07, r2=0.03, mat='white', segs=6)
    m.tube((-1.9, -1.6, H + 4.2), (-1.9, -1.6, H + 7.6), 0.06, r2=0.03, mat='white', segs=6)
    m.lathe([(0.5, 0), (0.6, 0.35), (0.4, 0.75), (0, 0.9)], axis='Z', at=(1.9, -1.7, H + 4.2), segs=10, mat='white')
    m.box((0.24, 0.24, 0.3), at=(-1.9, 1.4, H + 8.6), origin='b', mat='beacon')
    fan = b.joint("fan", "yaw", at=(0, 0, H + 5.4), rate=60)
    g = b.buf()
    g.cyl(0.2, 0.6, axis='Z', at=(0, 0, 0.3), segs=8, mat='metal')
    g.box((0.5, 0.7, 0.45), at=(-0.05, 0, 0.6), origin='b', mat='metal')
    g.extrude([(0.1, 0.55), (0.42, 0.45), (0.3, 1.0), (0.42, 1.75), (0.1, 1.55)], 4.4, plane='XZ', mat='accent')
    b.commit("radar", g, parent=fan)
    # base building
    f, r, le, ri = _walls(m, 10.0, 13.0, 4.4, x=0.6)
    f.window(2.9, 1.0, 5.6, 2.2, n=5, mat='trim', sill=False)
    f.window(-4.2, 1.0, 2.8, 2.2, n=2, mat='trim', sill=False)
    f.door(-1.6, h=2.4)
    f.lamp(b, "door", -1.6, 3.3)
    r.window(0, 1.0, 10.0, 2.2, n=8, mat='trim', sill=False)
    for w in (le, ri):
        w.window(0, 1.0, 6.0, 2.2, n=5, mat='trim', sill=False)
    _close(f, r, le, ri)
    _flat(m, 10.0, 13.0, Z0 + 4.0, x=0.6, up=0.4)
    _unit(m, 3.9, 4.0, Z0 + 4.0, 2.4, 1.8, 0.9)
    m.box((0.3, 0.9, 0.12), at=(4.75, 0, H - 0.1), mat='lens')
    b.light("balcony", "flood", at=(4.9, 0, H - 0.2), pitch=-60, range=34)
    b.commit("tower", m)


@part("Works.FireStation", show=[{}])
def works_fire_station(b, bays=3):
    """Works fire station: `bays` red folding doors on +X (clear 4.2 x 4.5 m), crew quarters over the bays, watch room wing
    on +Y and a hose-drying tower with louvres at the rear -Y corner; siren, flagpole (flag).
    Extent: x +-9.5, y about +-(bays*2.6 + 5.5), z 0..17.  Sockets: bay_1.. (ground, on the door line)."""
    m = b.buf()
    bw, D, H = 5.2, 13.0, 8.8
    W, ww = bays * bw + 0.8, 6.0
    y0 = -ww / 2
    _apron(m, D + 6, W + ww + 2)
    f, r, le, ri = _walls(m, D, W, H, x=-1.5, y=y0)
    xf = D / 2 - 1.5
    for i, u in enumerate(_spaced(bays, bw)):
        f.roller(u, 4.2, 4.5, mat='red', lights=4)
        f.window(u, 6.1, 4.0, 1.7, n=4)
        if i < bays - 1:
            r.window(u, 6.1, 4.0, 1.7, n=4)
            r.window(u, 1.5, 3.4, 2.4, n=3, bars=1)
        f.lamp(b, f"bay{i}", u, 5.15, 'flood', range=18, cd=6000)
        b.socket(f"bay_{i + 1}", at=(xf, y0 + u, 0))
        m.box((3.6, 0.16, 0.03), at=(xf + 2.2, y0 + u - bw / 2 + 0.3, Z0 - 0.01), origin='b', mat='red')
    ri.window(2.0, 6.1, 5.0, 1.7, n=4)
    for w, q in ((f, W), (r, W), (le, D), (ri, D)):
        w.box(0, 5.45, q + 0.16, 0.28, 0.1, 'white', -0.02)
    _close(f, r, le, ri)
    _flat(m, D, W, Z0 + H - 0.5, x=-1.5, y=y0)
    _unit(m, -3.5, y0 + 2, Z0 + H - 0.5, 2.4, 1.8, 1.0)
    m.cyl(0.3, 0.9, axis='Z', at=(2.0, y0 - 3, Z0 + H - 0.05), segs=8, mat='metal')     # siren
    m.lathe([(0.25, 0), (0.7, 0.12), (0.7, 0.3), (0.2, 0.5)], axis='Z', at=(2.0, y0 - 3, Z0 + H + 0.4), segs=12, mat='red')
    # watch room wing
    yw, xw = y0 + W / 2 + ww / 2, 0.2
    f, r, le, _ = _walls(m, 10.4, ww, 4.6, x=xw, y=yw, mat='white')
    f.window(1.0, 1.0, 3.4, 2.0, n=3, mat='trim')
    f.door(-1.9, mat='red')
    f.lamp(b, "watch", -1.9, 3.1)
    for u in (-3.2, 0, 3.2):
        le.window(u, 1.0, 2.2, 2.0, n=2, mat='trim')
    r.window(0, 1.4, 3.0, 1.4, n=3, mat='trim')
    _close(f, r, le)
    _flat(m, 10.4, ww, Z0 + 4.2, x=xw, y=yw, up=0.4, cap='red')
    # drying tower
    xt, yt, T = -6.9, y0 - W / 2 + 1.2, 15.2
    m.box((3.4, 3.4, T), at=(xt, yt - 0.05, Z0), origin='b', mat='brick')
    m.box((3.8, 3.8, 0.35), at=(xt, yt - 0.05, Z0 + T), origin='b', mat='white')
    m.box((3.0, 3.0, 0.8), at=(xt, yt - 0.05, Z0 + T + 0.35), origin='b', mat='roof', taper=(0.1, 0.1))
    for yaw in range(0, 360, 90):
        w = _Wall(m, xt + 1.7 * cos(radians(yaw)), yt - 0.05 + 1.7 * sin(radians(yaw)), yaw, 3.4, T)
        for j in range(4):
            w.box(0, 12.6 + 0.55 * j, 2.3, 0.22, 0.12, 'white', -0.02)
        w.box(0, 9.4, 0.9, 1.9, 0.08, 'glass', -0.02)
        w.box(0, 9.2, 1.2, 0.2, 0.16, 'white', -0.02)
        w.box(0, 11.9, 3.5, 0.25, 0.08, 'white', -0.02)
    _pole(b, m, "flag", xf + 2.2, yw + 2.2, 9.5)
    b.commit("station", m)


@part("Works.Gatehouse", show=[{}, dict(raised=70.0)])
def works_gatehouse(b, raised=0.0, lane=4.6):
    """Works gatehouse: glazed booth on an island between an entry (+Y) and an exit (-Y) lane that run along X, slab roof,
    boom barriers and bollards.  The island is 2 m wide, so that both lanes of an 8 m road pass beside it.  Joints: arm (+Y), arm2 (-Y): pitch, 0 = down across the lane, 80 = open.
    Extent: x +-6.5, y +-(lane + 1.9), z 0..4.2."""
    m = b.buf()
    yi, reach = 0.98, float(lane)
    for x, r in ((6.0, 1), (-6.0, -1)):
        m.cyl(yi, 0.8, axis='Z', at=(x - r * 0.98, 0, -0.1), segs=16, mat='concrete', smooth=False)
    m.box((10.04, 2 * yi, 0.8), at=(0, 0, -0.5), origin='b', mat='concrete')
    z = 0.3
    m.box((5.0, 1.6, 1.05), at=(0, 0, z), origin='b', mat='body')
    m.box((4.8, 1.44, 1.6), at=(0, 0, z + 1.0), origin='b', mat='glass')
    m.box((5.1, 1.7, 0.14), at=(0, 0, z + 1.0), origin='b', mat='white')
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((0.2, 0.2, 2.6), at=(sx * 2.4, sy * 0.72, z), origin='b', mat='body')
        m.box((0.08, 0.08, 1.6), at=(sx * 0.8, 0.74, z + 1.0), origin='b', mat='white')
        m.box((0.08, 0.08, 1.6), at=(sx * 0.8, -0.74, z + 1.0), origin='b', mat='white')
    m.box((0.9, 0.08, 2.2), at=(-1.6, -0.8, z), origin='b', mat='trim')
    m.box((7.6, 1.86, 0.3), at=(0, 0, z + 2.65), origin='b', mat='white')
    m.box((7.7, 1.96, 0.16), at=(0, 0, z + 2.72), origin='b', mat='trim')
    m.box((7.2, 1.5, 0.05), at=(0, 0, z + 2.93), origin='b', mat='roof')
    m.box((1.4, 0.8, 0.5), at=(-1.2, 0, z + 2.95), origin='b', mat='white')
    for s in (-1, 1):
        m.box((1.6, 0.12, 0.05), at=(0, s * 0.84, z + 2.62), origin='b', mat='lens')
        b.light("lane" + "lr"[s < 0], "wall", at=(0, s * 0.95, z + 2.55), pitch=-60, yaw=s * 90, cd=2500)
        for x in (-5.4, 5.4):
            m.cyl(0.14, 1.1, axis='Z', at=(x, s * 0.5, 0.8), segs=8, mat='accent')
            m.cyl(0.15, 0.2, axis='Z', at=(x, s * 0.5, 1.1), segs=8, mat='white')
        # barrier: cabinet on the island, rest post across the lane
        x = 3.8 * s
        yp = s * 0.62
        m.box((0.5, 0.4, 1.0), at=(x, yp, z), origin='b', mat='accent')
        m.box((0.16, 0.16, 0.2), at=(x, yp, z + 1.0), origin='b', mat='beacon')
        yq = s * (yi + reach + 0.45)
        m.cyl(0.3, 0.7, axis='Z', at=(x + 0.33 * s, yq, -0.15), segs=8, mat='concrete')
        m.box((0.12, 0.12, 1.1), at=(x + 0.33 * s, yq, 0.1), origin='b', mat='white')
        m.box((0.3, 0.12, 0.1), at=(x + 0.33 * s, yq, 1.12), origin='b', mat='white')
        arm = b.joint("arm" if s > 0 else "arm2", "pitch", at=(x + 0.33 * s, yp, z + 0.95), rot=(0, 0, 90 * s), min=0, max=80, rate=40)
        pose = b.empty("pose" + "lr"[s < 0], rot=(0, -raised, 0), parent=arm)
        g = b.buf()
        n, Lb = 8, reach + 0.7
        for i in range(n):
            g.box((Lb / n, 0.07, 0.14), at=(0.15 + Lb * (i + 0.5) / n, 0, 0), mat='red' if i % 2 else 'white')
        g.box((0.7, 0.12, 0.3), at=(-0.25, 0, 0), mat='dark')
        b.commit("arm" + "lr"[s < 0], g, parent=pose)
    b.commit("gate", m)


@part("Works.RoadGate", show=[{}, dict(road=14.4)])
def works_road_gate(b, road=8.0, raised=0.0):
    """Works gate across a road that runs along X: glazed booth on an island beside it (+Y), a barrier from each kerb, meeting in the
    middle.  Nothing stands on the road itself.  ORIGIN: middle of the road.  Joints: arm (from +Y), arm2 (from -Y): pitch, 0 = down,
    80 = open.  Params: road (width between the kerbs), raised (degrees).  Extent: x +-5, y -(road/2 + 1.6) .. road/2 + 5.2, z 0..3.6."""
    m = b.buf()
    half, z = road / 2, 0.3
    yc = half + 2.9
    m.box((9.0, 3.6, 0.8), at=(0, yc, -0.5), origin='b', mat='concrete')
    for s in (-1, 1):
        m.cyl(1.8, 0.8, axis='Z', at=(s * 4.5, yc, -0.1), segs=16, mat='concrete', smooth=False)
        m.cyl(0.14, 1.1, axis='Z', at=(s * 5.2, yc - 0.9, 0.8), segs=8, mat='accent')
        m.cyl(0.15, 0.2, axis='Z', at=(s * 5.2, yc - 0.9, 1.1), segs=8, mat='white')
    m.box((3.0, 1.2, 0.8), at=(3.2, -(half + 0.9), -0.5), origin='b', mat='concrete')
    yb = yc + 0.35
    m.box((4.6, 2.2, 1.05), at=(-0.8, yb, z), origin='b', mat='body')
    m.box((4.4, 2.0, 1.6), at=(-0.8, yb, z + 1.0), origin='b', mat='glass')
    m.box((4.7, 2.3, 0.14), at=(-0.8, yb, z + 1.0), origin='b', mat='white')
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((0.2, 0.2, 2.6), at=(-0.8 + sx * 2.2, yb + sy * 1.0, z), origin='b', mat='body')
            m.box((0.08, 0.08, 1.6), at=(-0.8 + sx * 0.75, yb + sy * 1.02, z + 1.0), origin='b', mat='white')
    m.box((0.9, 0.08, 2.2), at=(-2.2, yb + 1.1, z), origin='b', mat='trim')
    m.box((6.4, 3.4, 0.3), at=(-0.8, yb - 0.1, z + 2.65), origin='b', mat='white')
    m.box((6.5, 3.5, 0.16), at=(-0.8, yb - 0.1, z + 2.72), origin='b', mat='trim')
    m.box((6.0, 3.0, 0.05), at=(-0.8, yb - 0.1, z + 2.93), origin='b', mat='roof')
    m.box((1.2, 0.9, 0.45), at=(-2.0, yb, z + 2.95), origin='b', mat='white')
    m.box((1.6, 0.3, 0.05), at=(-0.8, yb - 1.5, z + 2.62), origin='b', mat='lens')
    b.light("lane", "wall", at=(-0.8, yb - 1.6, z + 2.55), pitch=-60, yaw=-90, cd=2500)
    for s in (1, -1):                                           # a barrier from each side
        x, yp = 3.2, s * (half + 0.75)
        m.box((0.5, 0.45, 1.0), at=(x, yp, z), origin='b', mat='accent')
        m.box((0.16, 0.16, 0.2), at=(x, yp, z + 1.0), origin='b', mat='beacon')
        arm = b.joint("arm" if s > 0 else "arm2", "pitch", at=(x + 0.33, yp, z + 0.8), rot=(0, 0, -90 * s), min=0, max=80, rate=40)
        pose = b.empty("pose" + "lr"[s < 0], rot=(0, -raised, 0), parent=arm)
        g = b.buf()
        n, L = 6 if road < 10 else 10, half + 0.55
        for i in range(n):
            g.box((L / n, 0.07, 0.14), at=(0.15 + L * (i + 0.5) / n, 0, 0), mat='red' if i % 2 else 'white')
        g.box((0.7, 0.12, 0.3), at=(-0.25, 0, 0), mat='dark')
        b.commit("arm" + "lr"[s < 0], g, parent=pose)
    b.commit("gate", m)


# ----------------------------------------------------------------------------------------------
# yard services
# ----------------------------------------------------------------------------------------------
@part("Works.FuelStation", show=[{}, dict(shop=False)])
def works_fuel_station(b, islands=2, shop=True):
    """Truck fuel station: flat canopy (5.4 m clear) over `islands` pump islands with lanes along X, shop with a glazed front
    on -Y, price pylon at the +X end.
    Extent: x +-11, y -(6 + islands*3)..(1.5 + islands*3), z 0..7.8.  Sockets: lane_1.. (ground)."""
    m = b.buf()
    pitch, L, clear = 5.6, 16.0, 5.4
    W = islands * pitch + 3.4
    ys = [y + (2.0 if shop else 0.0) for y in _spaced(islands, pitch)]
    yc = sum(ys) / islands
    y0, y1 = yc - W / 2 - (8.0 if shop else 0.6), yc + W / 2 + 0.6
    _apron(m, 22, y1 - y0, y=(y0 + y1) / 2)
    zc = Z0 + clear
    for j, y in enumerate(ys):
        m.box((11.0, 1.3, 0.2), at=(0, y, Z0), origin='b', mat='white')
        for x in (-4.0, 4.0):
            m.box((0.45, 0.45, clear), at=(x, y, Z0), origin='b', mat='white')
            m.box((0.5, 0.5, 1.0), at=(x, y, Z0 + 0.2), origin='b', mat='trim')
        for x in (-1.9, 1.9):                                  # pumps
            m.box((0.95, 0.6, 1.75), at=(x, y, Z0 + 0.2), origin='b', mat='trim')
            m.box((1.05, 0.7, 0.3), at=(x, y, Z0 + 1.95), origin='b', mat='white')
            for s in (-1, 1):
                m.box((0.7, 0.06, 0.45), at=(x, y + s * 0.31, Z0 + 1.35), origin='b', mat='glass')
                for d in (-0.25, 0.25):
                    m.box((0.12, 0.14, 0.4), at=(x + d, y + s * 0.34, Z0 + 0.75), origin='b', mat='dark')
                    m.pipe([(x + d, y + s * 0.4, Z0 + 0.9), (x + d * 1.3, y + s * 0.46, Z0 + 0.45), (x + d * 1.9, y + s * 0.36, Z0 + 0.8),
                            (x + d * 1.9, y + s * 0.33, Z0 + 1.9)], 0.03, mat='dark', segs=4)
        for x in (-5.8, 5.8):
            m.cyl(0.12, 1.1, axis='Z', at=(x, y, Z0 + 0.55), segs=8, mat='accent')
        m.box((0.6, 0.6, 1.0), at=(0, y, Z0 + 0.2), origin='b', mat='red')
        for i, x in enumerate((-4.6, 4.6)):
            for s in (-1, 1):
                m.box((1.3, 0.6, 0.05), at=(x * 0.75, y + s * 1.7, zc - 0.04), origin='b', mat='lens')
            b.light(f"canopy{j}{i}", "wall", at=(x * 0.75, y, zc - 0.1), pitch=-90, range=12, cd=3500)
    m.box((L, W, 0.9), at=(0, yc, zc), origin='b', mat='body')
    m.box((L + 0.16, W + 0.16, 0.26), at=(0, yc, zc + 0.12), origin='b', mat='trim')
    m.box((L - 0.6, W - 0.6, 0.06), at=(0, yc, zc + 0.88), origin='b', mat='roof')
    for i in range(int(L // 2) - 1):
        m.box((0.1, W - 0.8, 0.08), at=(-L / 2 + 2 * (i + 1), yc, zc + 0.92), origin='b', mat='roof')
    # price pylon
    m.box((0.5, 2.0, 6.6), at=(9.6, y1 - 1.4, Z0), origin='b', mat='trim')
    m.box((0.6, 2.1, 1.5), at=(9.6, y1 - 1.4, Z0 + 5.4), origin='b', mat='body')
    for i in range(4):
        m.box((0.6, 1.6, 0.6), at=(9.6, y1 - 1.4, Z0 + 1.9 + 0.82 * i), origin='b', mat='glass' if i % 2 else 'white')
    if shop:
        ysh = yc - W / 2 - 4.2
        f, r, le, ri = _walls(m, 14.0, 6.2, 4.2, x=-1.0, y=ysh)
        le.window(-1.6, 0.5, 9.0, 2.6, n=6, sill=False)
        le.door(4.6, h=2.4)
        le.lamp(b, "shop", 4.6, 3.3)
        f.window(1.2, 0.5, 3.0, 2.6, n=2, sill=False)
        r.door(0)
        ri.window(0, 1.8, 4.0, 1.0, n=4)
        for w, q in ((f, 6.2), (r, 6.2), (le, 14.0), (ri, 14.0)):
            w.box(0, 3.45, q + 0.24, 0.5, 0.16, 'trim', -0.02)
        _close(f, r, le, ri)
        _flat(m, 14.0, 6.2, Z0 + 3.8, x=-1.0, y=ysh, up=0.4)
        _unit(m, -4, ysh, Z0 + 3.8, 2.4, 1.6, 0.9)
    b.commit("station", m)
    for i in range(islands + 1):
        b.socket(f"lane_{i + 1}", at=(0, yc + (i - islands / 2) * pitch, 0))


@part("Works.TruckWash", show=[{}])
def works_truck_wash(b, length=18.0):
    """Drive-through truck wash along X: portal frames with translucent sides and a barrel roof, two vertical side brushes,
    one overhead brush, spray arches, traffic lights.  Clear 3.2 m wide, 4.5 m high between the brushes.
    Joints: fan, fan2 (yaw, side brushes), wheel (pitch, overhead brush), all without limits.  Points: spray, spray2.
    Extent: x +-(length/2 + 3), y -5.6..3.6, z 0..7.  Sockets: lane."""
    m = b.buf()
    L, hw, H = float(length), 3.0, 5.6
    _apron(m, L + 6, 9.2, y=-1.0)
    m.box((L + 1, 0.6, 0.03), at=(0, 0, Z0 - 0.01), origin='b', mat='dark')
    zt = Z0 + H
    n = int(round(L / 3))
    R, rise = 5.0, 1.0
    R = (hw * hw + rise * rise) / (2 * rise)
    a = asin(hw / R)

    def arc(r):
        return [(r * sin(a * (i / 4 - 1)), zt + rise - R + r * cos(a * (i / 4 - 1))) for i in range(9)]
    m.extrude(arc(R + 0.1) + arc(R)[::-1], L + 0.6, plane='YZ', mat='glass')
    for i in range(n + 1):
        x = -L / 2 + 0.15 + (L - 0.3) * i / n
        end = i in (0, n)
        for s in (-1, 1):
            m.box((0.3, 0.3, H), at=(x, s * hw, Z0), origin='b', mat='body')
        m.extrude(arc(R + 0.22) + arc(R - 0.12)[::-1], 0.3, plane='YZ', at=(x, 0, 0), mat='body')
        if end:
            m.extrude(arc(R)[::1] + [(hw, zt - 0.7), (-hw, zt - 0.7)], 0.34, plane='YZ', at=(x, 0, 0), mat='trim')
            m.box((0.44, 2 * hw + 0.4, 0.22), at=(x, 0, zt - 0.8), origin='b', mat='white')
            for s in (-1, 1):
                for j in range(4):
                    m.box((0.36, 0.36, 0.5), at=(x, s * hw, Z0 + 0.5 * j), origin='b', mat='white' if j % 2 else 'red')
    for s in (-1, 1):
        for i in range(n):
            x = -L / 2 + 0.15 + (L - 0.3) * (i + 0.5) / n
            m.box((3.0, 0.08, H - 1.6), at=(x, s * hw, Z0 + 1.3), origin='b', mat='glass')
        m.box((L, 0.22, 1.3), at=(0, s * hw, Z0), origin='b', mat='trim')
        m.box((L, 0.26, 0.12), at=(0, s * hw, Z0 + 1.3), origin='b', mat='white')
        m.box((L, 0.26, 0.3), at=(0, s * hw, zt - 0.3), origin='b', mat='white')
        m.box((L + 4, 0.18, 0.3), at=(0, s * 1.75, Z0), origin='b', mat='accent')            # wheel guides
    for k, x in enumerate((-L * 0.32, L * 0.32)):                                            # spray arches
        m.pipe([(x, -2.6, Z0), (x, -2.6, 4.9), (x, 2.6, 4.9), (x, 2.6, Z0)], 0.09, mat='metal', segs=6)
        _pt(b, "spray" + ("2" if k else ""), (x, 0, 4.8))
        m.box((0.3, 2.0, 0.08), at=(x + (1 - 2 * k) * 1.5, 0, zt + 0.55), mat='lens')
        b.light(f"in{k}", "wall", at=(x + (1 - 2 * k) * 1.5, 0, zt + 0.45), pitch=-90, range=11, cd=3000)
    # brushes: hexagonal bristle drums in two colours
    for k, s in enumerate((-1, 1)):
        x = -1.6 if s < 0 else 1.2
        m.box((0.3, 0.5, 0.3), at=(x, s * 2.55, 4.6), mat='metal')
        fan = b.joint("fan2" if k else "fan", "yaw", at=(x, s * 2.15, Z0), rate=360)
        g = b.buf()
        g.tube((0, 0, 0.05), (0, 0, 4.6), 0.1, mat='metal')
        for j in range(6):
            g.box((1.05, 0.34, 0.7), at=(0, 0, 0.3 + 0.7 * j), rot=(0, 0, 30 * j), origin='b', mat='trim' if j % 2 else 'accent')
            g.box((0.34, 1.05, 0.7), at=(0, 0, 0.3 + 0.7 * j), rot=(0, 0, 30 * j), origin='b', mat='trim' if j % 2 else 'accent')
        b.commit(f"brush{k}", g, parent=fan)
    wh = b.joint("wheel", "pitch", at=(-3.6, 0, 5.2), rate=360)
    g = b.buf()
    g.tube((0, -2.8, 0), (0, 2.8, 0), 0.1, mat='metal')
    for j in range(6):
        for q in (0, 90):
            g.box((1.05, 0.8, 0.34), at=(0, -2.0 + 0.8 * j, 0), rot=(0, 30 * j + q, 0), mat='trim' if j % 2 else 'accent')
    b.commit("brush_top", g, parent=wh)
    for s in (-1, 1):
        m.box((0.4, 0.3, 0.6), at=(-3.6, s * 2.72, 5.2), mat='metal')
    # plant room and tank beside the lane, traffic light at the entry
    f, r, _, ri = _walls(m, 7.0, 2.0, 3.0, x=-1.5, y=-4.15, mat='white')
    ri.door(-1.8, canopy=False)
    ri.window(1.4, 1.5, 2.2, 0.9, n=3)
    ri.lamp(b, "plant", -1.8, 2.75)
    _close(f, r, ri)
    m.box((7.3, 2.3, 0.16), at=(-1.5, -4.15, Z0 + 3.0), origin='b', mat='roof')
    m.lathe([(0.95, 0), (0.95, 2.9), (0.4, 3.3), (0, 3.35)], axis='Z', at=(3.6, -4.2, Z0), segs=14, mat='body')
    m.cyl(0.98, 0.35, axis='Z', at=(3.6, -4.2, 2.4), segs=14, mat='trim')
    m.box((0.12, 0.12, 2.6), at=(L / 2 + 1.6, 3.0, Z0), origin='b', mat='white')
    m.box((0.3, 0.45, 1.0), at=(L / 2 + 1.6, 3.0, 2.5), origin='b', mat='dark')
    m.box((0.06, 0.26, 0.26), at=(L / 2 + 1.78, 3.0, 3.05), origin='b', mat='red')
    m.box((0.06, 0.26, 0.26), at=(L / 2 + 1.78, 3.0, 2.65), origin='b', mat='leaf2')
    b.commit("wash", m)
    b.socket("lane", at=(L / 2, 0, 0))


@part("Works.WaterTower", show=[{}, dict(kind='legs')])
def works_water_tower(b, kind='sphere', height=30.0, d=11.0):
    """Water tower.  kind 'sphere': welded spheroid on a flared pedestal.  kind 'legs': conical-roofed tank with a balcony on
    six braced legs round a riser.  height = overall.  Extent: radius d/2 + 1.5 (legs: the leg circle), z 0..height+1."""
    m = b.buf()
    H, R = float(height), d / 2
    if kind == 'sphere':
        m.cyl(R * 0.72, 0.65, axis='Z', at=(0, 0, -0.175), segs=20, mat='concrete', smooth=False)
        zc = H - R * 0.86
        prof = [(R * 0.56, Z0), (R * 0.4, 1.4), (R * 0.27, 3.6), (R * 0.22, 6.0), (R * 0.22, zc - R * 1.25), (R * 0.3, zc - R * 0.93)]
        m.lathe(prof, axis='Z', segs=20, mat='white', caps=False)

        def e(a):
            return (R * cos(radians(a)), zc + R * 0.86 * sin(radians(a)))
        m.lathe([(R * 0.3, zc - R * 0.93), (R * 0.5, zc - R * 0.76)] + [e(a) for a in (-52, -38, -24, -9)], axis='Z', segs=24, mat='body', caps=False)
        m.lathe([e(-9), e(0), e(9)], axis='Z', segs=24, mat='trim', caps=False)
        m.lathe([e(a) for a in (9, 24, 38, 52, 66, 79)] + [(0, zc + R * 0.86)], axis='Z', segs=24, mat='body', caps=False)
        ring = [(1.1 * cos(pi * i / 4), 1.1 * sin(pi * i / 4), H - 0.12) for i in range(9)]
        m.handrail(ring, h=1.0, post_every=1.5, mat='white')
        m.box((0.3, 0.3, 0.6), at=(0, 0, H - 0.05), origin='b', mat='beacon')
        m.box((0.3, 1.3, 2.3), at=(R * 0.46, 0, Z0), origin='b', mat='trim')
        m.box((0.6, 1.7, 0.12), at=(R * 0.46 + 0.1, 0, Z0 + 2.4), origin='b', mat='white')
        b.light("door", "wall", at=(R * 0.46 + 0.6, 0, 2.7), pitch=-60)
        m.box((0.2, 0.4, 0.12), at=(R * 0.46 + 0.3, 0, 2.62), mat='lens')
    else:
        ht = H * 0.27
        zb, r0, r1 = H - ht - R * 0.36, R * 1.12, R * 0.86
        m.cyl(1.3, 0.65, axis='Z', at=(0, 0, -0.175), segs=12, mat='concrete', smooth=False)
        m.cyl(0.42, zb, axis='Z', at=(0, 0, zb / 2), segs=10, mat='white')
        N, lev = 6, 3

        def leg(i, t):
            r, a = r0 + (r1 - r0) * t, 2 * pi * (i + 0.5) / N
            return (r * cos(a), r * sin(a), Z0 + (zb + 0.4 - Z0) * t)
        for i in range(N):
            p = leg(i, 0)
            m.cyl(0.75, 0.75, axis='Z', at=(p[0], p[1], -0.12), segs=8, mat='concrete', smooth=False)
            m.tube(leg(i, 0), leg(i, 1), 0.24, mat='white', segs=8)
            for j in range(lev):
                t0, t1 = j / lev, (j + 1) / lev
                if j:
                    m.tube(leg(i, t0), leg(i + 1, t0), 0.13, mat='white', segs=6)
                m.tube(leg(i, t0), leg(i + 1, t1), 0.06, mat='white', segs=4)
                m.tube(leg(i + 1, t0), leg(i, t1), 0.06, mat='white', segs=4)
        m.lathe([(0.42, zb - 1.6), (R * 0.55, zb - 1.0), (R * 0.9, zb - 0.2), (R, zb + 0.5)], axis='Z', segs=24, mat='body', caps=False)
        m.lathe([(R, zb + 0.5), (R, zb + ht * 0.62)], axis='Z', segs=24, mat='body', caps=False)
        m.lathe([(R, zb + ht * 0.62), (R, zb + ht * 0.82)], axis='Z', segs=24, mat='trim', caps=False)
        m.lathe([(R, zb + ht * 0.82), (R, zb + ht)], axis='Z', segs=24, mat='body', caps=False)
        m.lathe([(R + 0.35, zb + ht - 0.1), (R + 0.35, zb + ht + 0.05), (0.5, H - 0.5), (0, H - 0.45)], axis='Z', segs=24, mat='roof', smooth=False)
        m.lathe([(0.35, H - 0.6), (0.35, H), (0, H + 0.35)], axis='Z', segs=8, mat='white')
        m.lathe([(R - 0.1, zb + 0.35), (R + 1.0, zb + 0.35), (R + 1.0, zb + 0.5), (R - 0.1, zb + 0.5)], axis='Z', segs=24, mat='white', caps=False)
        ring = [((R + 0.92) * cos(pi * i / 8), (R + 0.92) * sin(pi * i / 8), zb + 0.5) for i in range(17)]
        m.handrail(ring, h=1.1, post_every=2.4, mat='white')
        b.add(ladder(height=round(zb - 1.7, 1), cage=True), at=(0.42, 0, 0.2))
    b.commit("tower", m)


@part("Works.Chimney", show=[{}, dict(height=55.0)])
def works_chimney(b, height=38.0):
    """Tall round brick chimney on a square panelled base: stone bands, corbelled crown, lightning rods, iron hoops.
    Extent: base about height*0.17 square, z 0..height+1.5.  Point: smoke."""
    m = b.buf()
    H = float(height)
    R0, R1 = 0.052 * H, 0.032 * H
    B = R0 * 2 + 1.0
    _apron(m, B + 1.6, B + 1.6)
    hb = H * 0.14
    m.box((B, B, hb), at=(0, 0, Z0), origin='b', mat='brick')
    for yaw in range(0, 360, 90):
        w = _Wall(m, B / 2 * cos(radians(yaw)), B / 2 * sin(radians(yaw)), yaw, B, hb)
        for u in (-B / 2 + 0.3, B / 2 - 0.3):
            w.box(u, Z0, 0.7, hb, 0.18, 'brick', -0.02)
        w.arch(0, Z0 + (0.0 if yaw == 0 else 0.8), B * 0.32, hb * (0.68 if yaw == 0 else 0.55), n=2, bars=1, mat='trim' if yaw == 0 else 'brick')
        w.box(0, Z0, B + 0.6, 0.6, 0.3, 'concrete', -0.02) if yaw else None
    for z, h, o in ((hb + Z0 - 0.35, 0.35, 0.6), (hb + Z0, 0.3, 0.2)):
        m.box((B + o, B + o, h), at=(0, 0, z), origin='b', mat='white')
    z0 = hb + Z0 + 0.3

    def r(z):
        return R0 + (R1 - R0) * (z - z0) / (H - z0)
    zs = H * 0.9
    m.lathe([(r(z0) + 0.35, z0), (r(z0) + 0.35, z0 + 0.8), (r(z0 + 0.8), z0 + 1.1), (r(zs), zs), (r(zs) + 0.12, zs), (r(zs) + 0.12, zs + 0.5),
             (r(zs) + 0.3, zs + 0.9), (r(zs) + 0.3, H - 1.0), (r(zs) + 0.5, H - 0.6), (r(zs) + 0.5, H - 0.2)], axis='Z', segs=20, mat='brick', caps=False)
    m.lathe([(r(zs) + 0.6, H - 0.25), (r(zs) + 0.6, H), (R1 * 0.78, H), (R1 * 0.78, H - 0.6), (0, H - 0.6)], axis='Z', segs=20, mat='white', caps=False)
    m.cyl(R1 * 0.77, 0.05, axis='Z', at=(0, 0, H - 0.4), segs=20, mat='dark')
    for f in (0.35, 0.55, 0.75):
        z = H * f
        m.cyl(r(z) + 0.06, 0.4, axis='Z', at=(0, 0, z), segs=20, mat='white')
    for a in (0.6, 2.7, 4.8):
        q = r(zs) + 0.45
        m.tube((q * cos(a), q * sin(a), H), (q * cos(a), q * sin(a), H + 1.6), 0.04, mat='metal', segs=4)
    _pt(b, "smoke", (0, 0, H + 0.1), rate=1.5)
    b.commit("chimney", m)


@part("Works.ChimneyPair", show=[{}])
def works_chimney_pair(b, height=48.0, d=2.4, spacing=5.4):
    """Two slim steel stacks on one plinth, joined by platforms with handrails and cross bracing: painted, with red and white
    bands at the top, beacons and flue inlets at the foot.
    Extent: x +-(d/2 + 2.5), y +-(spacing/2 + d/2 + 1.3), z 0..height+0.5.  Points: smoke, smoke2."""
    m = b.buf()
    H, R = float(height), d / 2
    _apron(m, d + 5, spacing + d + 2.6)
    for i, s in enumerate((-1, 1)):
        y = s * spacing / 2
        m.cyl(R + 0.8, 1.0, axis='Z', at=(0, y, Z0 + 0.5), segs=16, mat='concrete', smooth=False)
        m.lathe([(R + 0.35, 1.15), (R + 0.35, 1.4), (R, 4.5), (R, H - 9.0)], axis='Z', at=(0, y, 0), segs=20, mat='body', caps=False)
        for j in range(4):
            m.cyl(R, 2.25, axis='Z', at=(0, y, H - 9.0 + 2.25 * (j + 0.5)), segs=20, mat='white' if j % 2 else 'red')
        m.lathe([(R, H), (R + 0.12, H), (R + 0.12, H + 0.3), (R * 0.82, H + 0.3), (R * 0.82, H - 0.4), (0, H - 0.4)], axis='Z', at=(0, y, 0), segs=20, mat='metal', caps=False)
        for z in (H * 0.3, H * 0.5):
            m.cyl(R + 0.07, 0.25, axis='Z', at=(0, y, z), segs=20, mat='trim')
        m.cyl(0.75, 2.6, axis='X', at=(-R - 0.9, y, 4.2), segs=12, mat='trim')
        m.cyl(0.95, 0.25, axis='X', at=(-R - 2.2, y, 4.2), segs=12, mat='metal')
        m.tube((-R - 1.8, y, Z0), (-R - 1.8, y, 3.5), 0.14, mat='metal', segs=6)
        m.box((0.12, 1.0, 2.0), at=(R + 0.3, y, 1.15), origin='b', mat='trim')
        m.box((0.3, 0.3, 0.35), at=(R + 0.35, y, H - 11.2), origin='b', mat='beacon')
        _pt(b, "smoke" + ("2" if i else ""), (0, y, H + 0.4), rate=1.2)
    levels = (H * 0.4, H * 0.76)
    for z in levels:
        hx, hy = R + 1.15, spacing / 2 + R + 1.15
        m.box((2 * hx, 2 * hy, 0.14), at=(0, 0, z - 0.14), origin='b', mat='metal')
        m.handrail([(hx, -hy, z), (hx, hy, z), (-hx, hy, z), (-hx, -hy, z), (hx, -hy, z)], post_every=2.4, mat='white')
        for s in (-1, 1):
            for t in (-1, 1):
                m.beam((t * (hx - 0.1), s * spacing / 2, z - 0.15), (t * (R - 0.05), s * spacing / 2, z - 1.5), 0.12, 0.12, mat='metal', up=(0, 1, 0))
    g = spacing / 2 - R + 0.05
    for z0, z1 in ((levels[0] + 0.5, (levels[0] + levels[1]) / 2), ((levels[0] + levels[1]) / 2, levels[1] - 1.0), (levels[0] - 7.0, levels[0] - 0.6)):
        m.tube((0, -g, z0), (0, g, z0), 0.12, mat='white', segs=6)
        m.tube((0, -g, z0), (0, g, z1), 0.08, mat='white', segs=6)
        m.tube((0, g, z0), (0, -g, z1), 0.08, mat='white', segs=6)
    b.light("base", "wall", at=(R + 1.0, 0, 5.0), pitch=-60, range=14, cd=2500)
    m.tube((R + 1.0, 0, Z0), (R + 1.0, 0, 5.0), 0.06, mat='white', segs=6)
    m.box((0.35, 0.4, 0.1), at=(R + 1.1, 0, 5.05), mat='lens')
    b.commit("stacks", m)
    b.add(ladder(height=round(levels[1] - 4.6, 1), cage=True), at=(R, -spacing / 2 + 0.0, 4.6), name="ladder")


# ----------------------------------------------------------------------------------------------
# heavy hall, terminal office, truck gate, cabins, single stack
# ----------------------------------------------------------------------------------------------
def _leaves(w, u, W, H, n):
    """Tall sliding door of n framed leaves on two tracks, with a glazed strip, a wicket door and a track housing."""
    w.hole(u, Z0, W, H)
    q = W / n
    for i in range(n):
        x, o = u - W / 2 + q * (i + 0.5), -0.2 + 0.12 * (i % 2)
        w.box(x, Z0, q, H, 0.1, 'trim', o)
        for e in (-1, 1):
            w.box(x + e * (q / 2 - 0.09), Z0, 0.18, H, 0.08, 'white', o + 0.09)
        for z in (0.0, 0.34, 0.67):
            w.box(x, Z0 + H * z, q, 0.2, 0.08, 'white', o + 0.09)
        w.box(x, Z0 + H * 0.71, q - 0.6, H * 0.13, 0.05, 'glass', o + 0.09)
    w.box(u + q / 2, Z0, 1.0, 2.1, 0.14, 'accent', 0.02)
    w.box(u, Z0 + H, W + 2.4, 0.8, 0.55, 'white', -0.02)
    for s in (-1, 1):
        w.box(u + s * (W / 2 + 0.2), Z0, 0.4, H, 0.35, 'white', -0.02)
        w.box(u + s * (W / 2 + 0.2), Z0, 0.46, 1.4, 0.41, 'accent', -0.02)


@part("Works.HeavyHall", show=[{}, dict(length=60.0, span=22.0, eave=10.0, door=(8.0, 7.0), monitor=False, stacks=0),
                               dict(length=36.0, span=22.0, eave=15.0, door=(14.0, 12.0), monitor=False, stacks=0, annexe=False)])
def works_heavy_hall(b, length=72.0, span=28.0, eave=17.0, door=(10.0, 10.5), monitor=True, stacks=3, annexe=True):
    """Tall steel-clad heavy-industry hall, ridge along X: sliding doors at both ends, bays between white columns with two
    rows of glazing, louvred ridge monitor or a row of fans, fume stacks (smoke) and a low annexe with doors on -Y.
    Extent: x +-(length/2 + 1.5), y -(span/2 + 1.5 + 8 with annexe)..(span/2 + 1.5), shifted to centre the whole;
    z 0..eave + span*0.08 + 5 (stacks)."""
    m = b.buf()
    L, W, H, Wa = float(length), float(span), float(eave), 7.5 if annexe else 0.0
    y0, zt, n = Wa / 2, Z0 + H, max(3, int(round(L / 8)))
    _apron(m, L + 3, W + Wa + 3)
    f, r, le, ri = _walls(m, L, W, H, y=y0)
    bay = L / n
    zh, hh = zt - min(5.4, H * 0.36), min(3.6, H * 0.22)              # upper glazing
    for w in (f, r):
        _leaves(w, 0, door[0], door[1], max(2, int(round(door[0] / 2.5))))
        w.lamp(b, "fr"[w is r], 0, Z0 + door[1] + 1.15, 'flood', range=28, o=0.8)
        e = (W - door[0]) / 2
        if e > 4.5:
            for s in (-1, 1):
                u = s * (door[0] / 2 + e / 2 + 0.3)
                w.window(u, zh, e - 2.0, hh, n=max(2, int(e / 1.6)), bars=1)
        w.door(W / 2 - 1.6)
        for s in (-1, 1):
            w.box(s * (W / 2 - 0.25), Z0, 0.5, H, 0.3, 'white', -0.02)
        w.skirt(1.4, 0.12, length=W + 0.2)
    for w in (le, ri):
        for i, u in enumerate(_spaced(n, bay)):
            w.window(u, zh, bay - 1.6, hh, n=4, bars=1)
            if w is le:
                if i in (1, n - 2):
                    w.roller(u, 4.6, 5.0, lights=4)
                    w.lamp(b, f"side{i}", u, 5.8, 'flood', range=18, cd=6000)
                else:
                    w.window(u, 2.1, bay - 1.6, min(3.0, H * 0.26), n=4, bars=1)
        for i in range(n + 1):
            w.box(-L / 2 + 0.25 + (L - 0.5) * i / n, Z0, 0.5, H, 0.3, 'white', -0.02)
        w.skirt(1.4, 0.12, length=L)
        w.box(0, zt - 0.8, L + 0.2, 0.7, 0.2, 'trim', -0.02)
    _close(f, r, le, ri)
    k = tan(radians(9))
    rz = _gable(m, L, W, zt, 9, y=y0, sky=0 if monitor else n, seam=2.0)
    if monitor:
        Lm, wm, hm = L * 0.8, W * 0.2, 2.6
        m.box((Lm, wm, hm + 0.6), at=(0, y0, rz - 0.6), origin='b', mat='body')
        for s in (-1, 1):
            m.box((Lm - 0.8, 0.1, 1.0), at=(0, y0 + s * wm / 2, rz + 1.35), origin='b', mat='glass')
            for j in range(3):
                m.box((Lm - 0.4, 0.3, 0.1), at=(0, y0 + s * (wm / 2 + 0.08), rz + 0.25 + 0.38 * j), rot=(-s * 30, 0, 0), mat='white')
            for i in range(n + 1):
                m.box((0.2, 0.16, hm), at=(Lm * (i / n - 0.5) * 0.99, y0 + s * (wm / 2 + 0.1), rz - 0.1), origin='b', mat='white')
        e = wm / 2 + 0.7
        m.extrude([(-e, 0), (e, 0), (e, 0.2), (0, 0.2 + e * k), (-e, 0.2)], Lm + 1.2, plane='YZ', at=(0, y0, rz + hm), mat='roof')
        for i in range(n * 2 + 1):
            x = (Lm + 1.0) * (i / (n * 2) - 0.5)
            for s in (-1, 1):
                _rib(m, (x, y0, rz + hm + 0.2 + e * k), (x, y0 + s * e, rz + hm + 0.2), 0.12, 0.07, 'roof')
    else:
        for x in _spaced(n - 1, bay):
            _cowl(m, x, y0, rz, 0.65, 1.5)
    for i in range(stacks):                                 # fume stacks through the -Y slope
        x, y = (i - (stacks - 1) / 2) * bay * 1.5 - bay, y0 - W * 0.34
        z = rz - W * 0.34 * k
        m.box((3.0, 3.0, 1.6), at=(x, y, z - 0.6), origin='b', mat='white')
        m.lathe([(1.25, 0.9), (0.95, 1.8), (0.95, 6.4), (1.1, 6.4), (1.1, 6.9), (0.85, 6.9), (0.85, 6.2), (0, 6.2)], axis='Z',
                at=(x, y, z), segs=14, mat='metal')
        m.cyl(1.0, 0.7, axis='Z', at=(x, y, z + 5.4), segs=14, mat='trim')
        _pt(b, "smoke" + (str(i + 1) if i else ""), (x, y, z + 7.0), rate=0.8)
    if annexe:
        na = n - 2
        La, Ha, ya = na * bay, min(5.6, H * 0.5), y0 - W / 2 - Wa / 2
        f, r, _, ri = _walls(m, La, Wa, Ha, y=ya, mat='white')
        for i, u in enumerate(_spaced(na, bay)):
            if i % 3 == 1:
                ri.roller(u, 3.6, 4.0, lights=3)
                ri.lamp(b, f"annexe{i}", u, 4.7, 'flood', range=16, cd=5000)
            else:
                ri.window(u, 1.5, bay - 2.4, 1.9, n=4, mat='trim')
        for w in (f, r):
            w.door(0)
        for w, q in ((f, Wa), (r, Wa), (ri, La)):
            w.skirt(0.6, length=q + 0.16)
        _close(f, r, ri)
        z0, z1 = Z0 + Ha, Z0 + Ha + 1.3
        m.extrude([(ya - Wa / 2, z0), (ya + Wa / 2, z0), (ya + Wa / 2, z1)], La, plane='YZ', mat='white')
        m.extrude([(ya - Wa / 2 - 0.5, z0 - 0.08), (ya + Wa / 2, z1 + 0.02), (ya + Wa / 2, z1 + 0.22), (ya - Wa / 2 - 0.5, z0 + 0.12)],
                  La + 0.8, plane='YZ', mat='roof')
        for i in range(na * 4 + 1):
            x = (La + 0.6) * (i / (na * 4) - 0.5)
            _rib(m, (x, ya - Wa / 2 - 0.5, z0 + 0.12), (x, ya + Wa / 2, z1 + 0.22), 0.12, 0.07, 'roof')
        m.box((La + 0.85, 0.12, 0.34), at=(0, ya - Wa / 2 - 0.52, z0), mat='trim')
    b.commit("hall", m)
    b.socket("door", at=(L / 2, y0, 0))


@part("Works.Terminal", show=[{}, dict(floors=2, length=18.0, lookout=False), dict(floors=1, length=16.0, width=10.0)])
def works_terminal(b, floors=3, length=26.0, width=12.0, lookout=True):
    """Port or plant office, long side towards +X: brick ground floor, painted storeys with framed windows, corner entrance
    and stair tower at the -Y end; lookout: a flared glass control room on the roof at the +Y end with a balcony and aerials.
    Extent: x -(width/2 + 1)..(width/2 + 3), y +-(length/2 + 1), z 0..floors*3.5 + 6.  Sockets: entrance."""
    m = b.buf()
    D, W, sh, xo = float(width), float(length), 3.5, -1.0
    _apron(m, D + 4, W + 2)
    top = Z0 + floors * sh
    n = max(3, int(round((W - 5.0) / 3.4)))
    yw = 2.5                                      # the window bays keep clear of the stair tower
    f, r, le, ri = _walls(m, D, W, floors * sh + 0.6, x=xo)
    if floors > 1:
        g = _walls(m, D, W, sh, x=xo, mat='brick')
        for w, q in zip((f, r, le, ri), g):
            w.z, w.H = Z0 + sh, (floors - 1) * sh + 0.6
    else:
        g = (f, r, le, ri)
    st = (W - 5.0) / n
    for k in range(floors):
        z = Z0 + k * sh + 1.0
        a = g if k == 0 else (f, r, le, ri)
        for u in _spaced(n, st):
            a[0].window(u + yw, z, st - 0.9, 1.75, n=2)
            a[1].window(u - yw, z, st - 0.9, 1.75, n=2)
        for w in a[2:]:
            for u in _spaced(3, D / 3):
                w.window(u, z, D / 3 - 1.0, 1.75, n=2)
    g[1].door(W / 2 - 1.8)
    g[1].lamp(b, "rear", W / 2 - 1.8, 3.1)
    for w, q in ((f, W), (r, W), (le, D), (ri, D)):
        for k in range(1, floors):
            w.box(0, Z0 + k * sh - 0.05, q + 0.2, 0.3, 0.14, 'white', -0.02)
        w.box(0, top + 0.05, q + 0.2, 0.32, 0.14, 'trim', -0.02)
    for w in g:
        w.box(0, Z0, (W if w in g[:2] else D) + 0.12, 0.5, 0.1, 'concrete', -0.02)
    _close(*{id(w): w for w in (f, r, le, ri, *g)}.values())
    _flat(m, D, W, top, x=xo, up=0.6)
    # stair tower and entrance
    xf, ye, zs = xo + D / 2, -W / 2 + 2.6, top + (1.6 if floors > 1 else 1.0)
    m.box((4.4, 4.2, zs - Z0), at=(xf - 1.5, ye, Z0), origin='b', mat='trim')
    m.box((4.7, 4.5, 0.3), at=(xf - 1.5, ye, zs), origin='b', mat='white')
    if floors > 1:
        m.box((0.1, 2.0, zs - 5.0), at=(xf + 0.72, ye, 4.2), origin='b', mat='glass')
        for i in range(int((zs - 5.0) / 1.4) + 1):
            m.box((0.16, 2.1, 0.12), at=(xf + 0.73, ye, 4.2 + 1.4 * i), origin='b', mat='white')
    m.box((0.1, 2.4, 2.5), at=(xf + 0.72, ye, Z0), origin='b', mat='glass')
    for u in (-1.2, 0, 1.2):
        m.box((0.16, 0.12, 2.5), at=(xf + 0.73, ye + u, Z0), origin='b', mat='white')
    m.box((2.4, 4.6, 0.24), at=(xf + 1.6, ye, 2.9), origin='b', mat='white')
    for u in (-2.0, 2.0):
        m.tube((xf + 2.5, ye + u, Z0), (xf + 2.5, ye + u, 2.95), 0.08, mat='white', segs=6)
    m.box((0.4, 2.0, 0.05), at=(xf + 1.6, ye, 2.86), origin='b', mat='lens')
    b.light("entrance", "wall", at=(xf + 1.6, ye, 2.8), pitch=-85)
    _shrubs(m, xf + 1.1, ye + 3.2, xf + 1.1, W / 2 - 0.4, max(4, int(W / 3)), r=0.4)
    _unit(m, xo - 1.5, ye + (3.6 if floors == 1 else 6.0), top, 2.4, 1.8, 1.0)
    if not lookout:
        _unit(m, xo + 1.0, W / 2 - 4.0, top, 3.4, 2.0, 1.2)
    else:
        def ring(e, z):
            hx, hy, c = 3.3 + e, 3.6 + e, 1.2
            return [(xo + x, yl + y, z) for x, y in ((hx, -hy + c), (hx, hy - c), (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c), (-hx + c, -hy), (hx - c, -hy))]
        yl, z = W / 2 - 4.6, top + 1.3
        m.loft([ring(-0.3, top - 0.1), ring(-0.3, z)], mat='white')
        m.loft([ring(0.95, z), ring(0.95, z + 0.2)], mat='white')
        rail = ring(0.85, z + 0.2)
        m.handrail(rail + rail[:1], post_every=2.0, mat='white')
        m.loft([ring(-0.2, z + 0.2), ring(-0.15, z + 1.1)], mat='body')
        m.loft([ring(-0.2, z + 1.1), ring(0.35, z + 3.1)], mat='glass')
        for p, q in zip(ring(-0.17, z + 1.1), ring(0.38, z + 3.1)):
            m.beam(p, q, 0.14, 0.14, mat='white')
        for t in (-1.2, 1.2):
            for s in (-1, 1):
                m.beam((xo + s * 3.12, yl + t, z + 1.1), (xo + s * 3.67, yl + t, z + 3.1), 0.1, 0.1, mat='white')
        m.loft([ring(0.9, z + 3.1), ring(1.0, z + 3.45)], mat='trim')
        m.loft([ring(0.8, z + 3.45), ring(-1.2, z + 3.8)], mat='roof')
        m.tube((xo - 1.4, yl + 1.4, z + 3.6), (xo - 1.4, yl + 1.4, z + 7.4), 0.07, r2=0.03, mat='white', segs=6)
        m.box((0.24, 0.24, 0.3), at=(xo - 1.4, yl + 1.4, z + 7.4), origin='b', mat='beacon')
        m.lathe([(0.45, 0), (0.6, 0.35), (0.4, 0.75), (0, 0.9)], axis='Z', at=(xo + 0.6, yl - 1.2, z + 3.65), segs=10, mat='white')
    b.commit("office", m)
    b.socket("entrance", at=(xf + 3, ye, 0))


@part("Works.TruckGate", show=[{}, dict(lanes=2)])
def works_truck_gate(b, lanes=4, spacing=5.6):
    """Terminal truck gate: `lanes` lanes along X (4.0 m wide, 5.4 m high) between kerbed islands, under a deep canopy;
    glazed booths, boom barriers, lane signals and a camera portal at the +X approach.  No floor: lay roads through it.
    Joints: arm, arm2, .. (pitch, one per lane from -Y, 0 = down, 80 = open).
    Extent: x +-11, y +-(lanes*spacing/2 + 1.5), z 0..7.6.  Sockets: lane_1.. (ground)."""
    m = b.buf()
    hw = 0.8
    ys = _spaced(lanes + 1, spacing)
    Wc, Lc, zc = lanes * spacing + 2.6, 11.0, 5.6
    for i, y in enumerate(ys):
        m.box((18.4, 2 * hw, 0.75), at=(0, y, -0.5), origin='b', mat='concrete')
        for s in (-1, 1):
            m.cyl(hw, 0.75, axis='Z', at=(s * 9.2, y, -0.125), segs=12, mat='concrete', smooth=False)
            m.cyl(0.15, 1.1, axis='Z', at=(s * 9.2, y, 0.8), segs=8, mat='accent')
            m.cyl(0.16, 0.2, axis='Z', at=(s * 9.2, y, 1.05), segs=8, mat='white')
            m.box((0.4, 0.4, zc - 0.2), at=(s * 4.4, y, 0.25), origin='b', mat='white')
            m.box((0.5, 0.5, 1.1), at=(s * 4.4, y, 0.25), origin='b', mat='trim')
        if i < lanes:                                    # booth at the driver's side of each lane
            m.box((2.6, 1.3, 1.1), at=(0.4, y, 0.25), origin='b', mat='body')
            m.box((2.5, 1.2, 1.1), at=(0.4, y, 1.35), origin='b', mat='glass')
            m.box((2.66, 1.36, 0.1), at=(0.4, y, 1.33), origin='b', mat='white')
            for sx in (-1, 0, 1):
                for sy in (-1, 1):
                    m.box((0.12, 0.12, 1.1), at=(0.4 + sx * 1.22, y + sy * 0.57, 1.35), origin='b', mat='white')
            m.box((3.0, 1.6, 0.2), at=(0.4, y, 2.45), origin='b', mat='trim')
            m.box((0.45, 0.4, 1.4), at=(3.0, y + 0.2, 0.25), origin='b', mat='accent')          # ticket pillar
            m.box((0.1, 0.3, 0.4), at=(3.24, y + 0.2, 1.1), origin='b', mat='glass')
            x = -5.6
            m.box((0.5, 0.45, 1.0), at=(x, y, 0.25), origin='b', mat='accent')
            m.box((0.16, 0.16, 0.2), at=(x, y, 1.25), origin='b', mat='beacon')
            arm = b.joint("arm" + (str(i + 1) if i else ""), "pitch", at=(x - 0.34, y, 1.1), rot=(0, 0, 90), min=0, max=80, rate=40)
            g = b.buf()
            Lb = spacing - hw - 0.25
            for j in range(7):
                g.box((Lb / 7, 0.07, 0.14), at=(0.15 + Lb * (j + 0.5) / 7, 0, 0), mat='red' if j % 2 else 'white')
            g.box((0.7, 0.12, 0.3), at=(-0.2, 0, 0), mat='dark')
            b.commit(f"arm{i}", g, parent=arm)
            yl = y + spacing / 2                         # signal on the canopy edge, light under it
            m.box((0.2, 1.5, 0.7), at=(Lc / 2 + 0.12, yl, zc + 0.12), origin='b', mat='dark')
            m.box((0.08, 0.45, 0.45), at=(Lc / 2 + 0.24, yl - 0.35, zc + 0.25), origin='b', mat='red')
            m.box((0.08, 0.45, 0.45), at=(Lc / 2 + 0.24, yl + 0.35, zc + 0.25), origin='b', mat='leaf2')
            m.box((4.0, 0.35, 0.06), at=(0, yl, zc - 0.05), origin='b', mat='lens')
            b.light(f"lane{i}", "wall", at=(0, yl, zc - 0.1), pitch=-90, range=12, cd=3500)
            b.socket(f"lane_{i + 1}", at=(0, yl, 0))
    m.box((Lc, Wc, 1.0), at=(0, 0, zc), origin='b', mat='body')
    m.box((Lc + 0.16, Wc + 0.16, 0.24), at=(0, 0, zc + 0.8), origin='b', mat='trim')
    m.box((Lc - 0.6, Wc - 0.6, 0.1), at=(0, 0, zc + 0.98), origin='b', mat='roof')
    k = int(Wc // 2)
    for i in range(1, k):
        m.box((Lc - 0.8, 0.1, 0.08), at=(0, Wc * (i / k - 0.5), zc + 1.03), origin='b', mat='roof')
    for i in range(lanes):
        m.box((3.2, 1.6, 0.3), at=(0, (ys[i] + ys[i + 1]) / 2, zc + 1.03), origin='b', mat='white')
        m.box((2.9, 1.3, 0.1), at=(0, (ys[i] + ys[i + 1]) / 2, zc + 1.31), origin='b', mat='glass')
    # camera portal over the approach
    x = 8.0
    for y in (ys[0], ys[-1]):
        m.box((0.4, 0.4, 6.0), at=(x, y, 0.25), origin='b', mat='trim')
    m.box((0.6, ys[-1] - ys[0] + 0.6, 0.6), at=(x, 0, 6.0), origin='b', mat='trim')
    for i in range(lanes):
        y = (ys[i] + ys[i + 1]) / 2
        m.box((0.5, 0.5, 0.4), at=(x + 0.3, y, 5.62), origin='b', mat='white')
        m.box((0.06, 0.3, 0.24), at=(x + 0.56, y, 5.7), origin='b', mat='lens')
    b.commit("gate", m)


@part("Works.Cabin", show=[{}, dict(length=12.0, width=3.0, raised=3.0), dict(length=12.0, width=4.2, pitched=True, porch=True), dict(pitched=True, porch=True)])
def works_cabin(b, length=6.0, width=2.8, raised=0.0, pitched=False, porch=False):
    """Portable site cabin, long side with the door towards +X: ribbed panels, corner posts, framed windows, cooler.
    raised: stands on a braced steel frame of that height, with a stair and landing.  pitched: gable roof.  porch: timber
    deck with an awning and a bench.
    Extent: about width + 3 (porch or stair) by length + 1.2, z 0..raised + 3.2.  Sockets: door."""
    m = b.buf()
    L, W, R, H = float(length), float(width), float(raised), 2.7
    out = 2.2 if porch else 1.6
    xo = -out / 2
    _apron(m, W + out + 0.8, L + 1.4)
    z = Z0 + max(R, 0.3)
    f, r, le, ri = _walls(m, W, L, H, x=xo, z=z, t=0.12)
    ud = -L / 2 + 1.1
    n = max(1, int((L - 2.4) / 2.2))
    us = [ud + 1.0 + (L - 2.4) * (i + 0.5) / n for i in range(n)]
    f.hole(ud, z, 0.95, 2.1)
    f.box(ud, z, 0.95, 2.1, 0.06, 'trim', -0.08)
    f.box(ud, z + 1.15, 0.5, 0.65, 0.03, 'glass', -0.03)
    for u in us:
        f.window(u, z + 0.95, 1.35, 1.15, n=2, inset=0.05)
        r.window(-u, z + 0.95, 1.35, 1.15, n=2, inset=0.05)
    le.window(0, z + 0.95, 1.2, 1.15, n=2, inset=0.05)
    for w, q in ((f, L), (r, L), (le, W), (ri, W)):
        for i in range(int(q / 0.5) + 1):                                # panel ribs, clear of the openings
            u = -q / 2 + q * i / int(q / 0.5)
            if not any(h[0] - 0.12 < u < h[1] + 0.12 for h in w.holes):
                w.box(u, z + 0.1, 0.08, H - 0.2, 0.05, 'body', -0.01)
        w.box(0, z - 0.02, q + 0.1, 0.2, 0.07, 'trim', -0.02)
        w.box(0, z + H - 0.2, q + 0.1, 0.2, 0.07, 'white', -0.02)
        for s in (-1, 1):
            w.box(s * (q / 2 - 0.06), z, 0.18, H, 0.07, 'white', -0.02)
    _close(f, r, le, ri)
    m.box((W, L, 0.16), at=(xo, 0, z - 0.1), origin='b', mat='white')
    zt = z + H
    if pitched:
        g = b.buf()
        _gable(g, L, W, zt, 16, over=0.35, seam=0.8, t=0.12)
        m.merge(g, at=(xo, 0, 0), rot=(0, 0, 90))
    else:
        m.box((W + 0.2, L + 0.2, 0.12), at=(xo, 0, zt), origin='b', mat='white')
        m.box((W - 0.2, L - 0.2, 0.05), at=(xo, 0, zt + 0.1), origin='b', mat='roof')
    ri.box(0, z + 1.25, 0.95, 0.75, 0.4, 'white', 0.0)                    # cooler
    m.cyl(0.27, 0.05, axis='Y', at=ri.p(0, 0.42, z + 1.62), segs=10, mat='dark')
    xf = xo + W / 2
    f.box(ud, z + 2.28, 0.3, 0.12, 0.2, 'dark', -0.02)
    f.box(ud, z + 2.24, 0.26, 0.05, 0.16, 'lens', 0.0)
    b.light("door", "wall", at=f.p(ud, 0.25, z + 2.2), pitch=-62, cd=1000, range=9)
    if R:
        for y in _spaced(max(2, int(round(L / 4)) + 1), (L - 0.3) / max(1, int(round(L / 4)))):
            for s in (-1, 1):
                m.box((0.2, 0.2, R - 0.1), at=(xo + s * (W / 2 - 0.12), y, Z0), origin='b', mat='trim')
            m.beam((xo - W / 2 + 0.12, y, Z0 + 0.2), (xo + W / 2 - 0.12, y, z - 0.3), 0.1, 0.1, mat='trim', up=(0, 1, 0))
        for s in (-1, 1):
            m.box((0.22, L - 0.1, 0.3), at=(xo + s * (W / 2 - 0.12), 0, z - 0.4), origin='b', mat='trim')
        # landing at the door, stair down along the front
        xs = xf + 0.68
        m.box((1.2, 1.8, 0.1), at=(xs, ud - 0.1, z - 0.1), origin='b', mat='metal')
        run, ya = R * 1.15, ud + 0.8
        for s in (-1, 1):
            m.beam((xs + s * 0.5, ya, z - 0.1), (xs + s * 0.5, ya + run, Z0 + 0.05), 0.08, 0.26, mat='trim')
        k = int(R / 0.25)
        for i in range(k):
            m.box((0.96, 0.28, 0.05), at=(xs, ya + run * (i + 0.5) / k, z - 0.08 - R * (i + 0.5) / k), mat='metal')
        m.handrail([(xs - 0.5, ud - 1.0, z), (xs + 0.55, ud - 1.0, z), (xs + 0.55, ya, z), (xs + 0.55, ya + run, Z0)], h=1.05, post_every=1.4)
        for y in (ud - 0.95, ud + 0.7):
            m.box((0.12, 0.12, R - 0.1), at=(xs + 0.5, y, Z0), origin='b', mat='trim')
    elif porch:
        m.box((out - 0.1, L, 0.14), at=(xf + out / 2 - 0.05, 0, z - 0.16), origin='b', mat='timber')
        for y in (-L / 2 + 0.1, L / 2 - 0.1):
            m.box((out - 0.1, 0.12, 0.16), at=(xf + out / 2 - 0.05, y, Z0), origin='b', mat='timber')
        m.box((0.3, 1.4, 0.14), at=(xf + out + 0.05, ud, Z0), origin='b', mat='timber')
        zp = z + 2.35
        for y in _spaced(max(2, int(round(L / 3)) + 1), (L - 0.2) / max(1, int(round(L / 3)))):
            m.box((0.1, 0.1, 2.1), at=(xf + out - 0.2, y, z - 0.05), origin='b', mat='white')
        k = int(L / 0.6)
        for i in range(k):                                                # striped awning
            m.beam((xf - 0.02, L * ((i + 0.5) / k - 0.5), zp + 0.06), (xf + out + 0.1, L * ((i + 0.5) / k - 0.5), zp - 0.32), L / k, 0.07, mat='white' if i % 2 else 'trim')
        m.handrail([(xf + out - 0.2, ud + 0.8, z), (xf + out - 0.2, L / 2 - 0.1, z)], h=0.95, post_every=1.5, mat='white')
        m.box((0.4, min(1.8, L * 0.3), 0.08), at=(xf + 0.35, us[-1], z + 0.42), origin='b', mat='timber')
        m.box((0.3, min(1.5, L * 0.25), 0.44), at=(xf + 0.35, us[-1], z - 0.02), origin='b', mat='white')
    else:
        m.box((0.9, 1.3, 0.3), at=(xf + 0.45, ud, Z0), origin='b', mat='metal')
        m.box((0.4, 1.3, 0.15), at=(xf + 1.05, ud, Z0), origin='b', mat='metal')
    b.commit("cabin", m)
    b.socket("door", at=(xf + out, ud, 0))


@part("Works.Stack", show=[{}, dict(height=28.0, d=2.0, strakes=False)])
def works_stack(b, height=55.0, d=3.0, strakes=True):
    """Free-standing steel chimney: flared bolted foot on a round base, painted shaft with trim bands, sampling platform with
    a caged ladder, flue inlet on -X, and spiral wind strakes over the top third (or a plain red and white head).
    Extent: radius d/2 + 1.7, z 0..height+0.5.  Point: smoke."""
    m = b.buf()
    H, R = float(height), d / 2
    m.cyl(R + 1.6, 0.5 + Z0, axis='Z', at=(0, 0, (Z0 - 0.5) / 2), segs=16, mat='concrete', smooth=False)
    m.cyl(R + 0.8, 0.7, axis='Z', at=(0, 0, Z0 + 0.35), segs=16, mat='concrete', smooth=False)
    zf, zs = H * 0.1, H * 0.66
    m.lathe([(R + 0.45, 0.85), (R + 0.45, 1.1), (R, zf), (R, zs)], axis='Z', segs=20, mat='body', caps=False)
    if strakes:
        m.lathe([(R, zs), (R, H - 1.6)], axis='Z', segs=20, mat='body', caps=False)
        q = 30
        for k in range(3):
            v = []
            for i in range(q + 1):
                a = 2 * pi * (k / 3 + 1.5 * i / q)
                z = zs + 0.6 + (H - 2.4 - zs) * i / q
                v += [(c * cos(a), c * sin(a), z) for c in (R - 0.05, R + 0.34)]
            m.raw(v + v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(q)] +
                  [(2 * i + 2 + len(v), 2 * i + 3 + len(v), 2 * i + 1 + len(v), 2 * i + len(v)) for i in range(q)], mat='white')
        m.lathe([(R + 0.01, H - 1.6), (R + 0.01, H)], axis='Z', segs=20, mat='trim', caps=False)
    else:
        for j in range(4):
            m.cyl(R, (H - zs) / 4, axis='Z', at=(0, 0, zs + (H - zs) * (j + 0.5) / 4), segs=20, mat='white' if j % 2 else 'red')
    m.lathe([(R, H), (R + 0.14, H), (R + 0.14, H + 0.35), (R * 0.82, H + 0.35), (R * 0.82, H - 0.5), (0, H - 0.5)], axis='Z', segs=20, mat='metal', caps=False)
    for z in (H * 0.24, H * 0.42):
        m.cyl(R + 0.06, H * 0.018, axis='Z', at=(0, 0, z), segs=20, mat='trim')
    zp = zs - 1.0
    m.lathe([(R - 0.02, zp - 0.9), (R + 1.15, zp - 0.12), (R + 1.15, zp), (R - 0.02, zp)], axis='Z', segs=16, mat='white', caps=False)
    ring = [((R + 1.08) * cos(pi * i / 8), (R + 1.08) * sin(pi * i / 8), zp) for i in range(17)]
    m.handrail(ring, post_every=1.5, mat='white')
    for a in (45, 225):
        m.box((0.3, 0.3, 0.35), at=((R + 1.0) * cos(radians(a)), (R + 1.0) * sin(radians(a)), zp + 1.1), origin='b', mat='beacon')
    m.cyl(R * 0.62, 2.4, axis='X', at=(-R - 0.8, 0, zf + 0.6), segs=14, mat='trim')
    m.cyl(R * 0.75, 0.25, axis='X', at=(-R - 2.0, 0, zf + 0.6), segs=14, mat='metal')
    m.box((0.16, 0.16, zf + 0.6 - R * 0.6 - Z0), at=(-R - 1.4, 0, Z0), origin='b', mat='metal')
    m.box((0.12, 1.0, 2.0), at=(R + 0.38, 0, 0.9), origin='b', mat='trim')
    m.box((0.3, 0.36, 0.12), at=(R + 0.35, 0, 3.4), mat='lens')
    b.light("base", "wall", at=(R + 0.6, 0, 3.3), pitch=-60)
    _pt(b, "smoke", (0, 0, H + 0.4), rate=1.4)
    b.commit("stack", m)
    b.add(ladder(height=round(zp - zf, 1), cage=True), at=(0, R, zf), rot=(0, 0, 90), name="ladder")
