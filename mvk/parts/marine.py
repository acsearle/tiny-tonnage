"""mvk.parts.marine -- ship / barge / tug hulls and their deck outfit.

Hull ORIGIN convention: midships on the centreline, z = 0 at the KEEL (baseline), bow towards +X.
Ships are 100-300 m long, so detail is relaxed to ~0.5 m; the hull FORM is what matters.

Public helpers for whoever assembles the vessels (plain functions, no Blender needed):
    ship_layout(length, beam, depth, draft, style, bow)  -> dict of key x / z positions
    ship_deck_half_breadth(x, length, beam, ...)          -> half breadth of the main deck at x
    bulk_hatch_layout(length, beam, ..., style)           -> [(x, hatch_length, hatch_width)], crane xs
    container_bay_layout(length, beam, depth, ...)        -> [dict(x, rows, tiers, z, ys, hatch, lashing_x)]
    barge_hold(length, beam, depth)                       -> hold box of P.Hull.Barge('hopper')
"""
from math import sin, cos, tan, atan2, degrees, radians, pi
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from mvk.core import part, STD, MeshBuf


# ----------------------------------------------------------------------------------------------
# small private helpers
# ----------------------------------------------------------------------------------------------
def _lerp(a, b, t):
    return a + (b - a) * t


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _strip(m, stations, thick=0.25, mat="body", mirror=True):
    """Thin wall (bulwark / gunwale) along the port side.  stations = [(bottom_pt, top_pt), ...]
    (outer face); the inner face is offset `thick` towards the centreline.  Mirrored to starboard."""
    t = MeshBuf()
    rings = []
    k = len(stations)
    for i, (bo, to) in enumerate(stations):
        a, c = stations[max(i - 1, 0)][0], stations[min(i + 1, k - 1)][0]
        tx, ty = c[0] - a[0], c[1] - a[1]
        ln = (tx * tx + ty * ty) ** 0.5 or 1.0
        nx, ny = -ty / ln, tx / ln                      # plan normal
        if ny > 0 or (abs(ny) < 1e-6 and nx * bo[0] > 0):
            nx, ny = -nx, -ny                           # make it point inboard
        bi = (bo[0] + nx * thick, max(bo[1] + ny * thick, 0.0), bo[2])
        ti = (to[0] + nx * thick, max(to[1] + ny * thick, 0.0), to[2])
        rings.append([bo, to, ti, bi])
    t.loft(rings, mat=mat)
    if mirror:
        t.mirrored('Y')
    m.merge(t)


def _ellipsoid(m, at, rx, ry, rz, mat="body", segs=10):
    t = MeshBuf()
    prof = [(0, -1), (0.75, -0.85), (1, -0.45), (1, 0.45), (0.92, 0.7), (0.68, 0.9), (0, 1)]
    t.lathe(prof, axis='X', segs=segs, mat=mat)
    m.merge(t, at=at, scale=(rx, ry, rz))


# ----------------------------------------------------------------------------------------------
# ship hull form
# ----------------------------------------------------------------------------------------------
class _ShipForm:
    """Analytic hull form: midbody + entrance (bow) + run (stern).  Station parameter s runs 0..1 from
    the end of the parallel midbody to the stem (bow) or the transom (aft)."""
    STEM_HALF = 0.15

    def __init__(self, length=180, beam=30, depth=16, draft=10, style='bulk', bow='bulbous'):
        if style not in ('bulk', 'container'):
            raise ValueError("style must be 'bulk' or 'container'")
        if bow not in ('bulbous', 'raked'):
            raise ValueError("bow must be 'bulbous' or 'raked'")
        L, B, D, T = float(length), float(beam), float(depth), float(draft)
        if L < 50 or B < 6 or D < 3.5:
            raise ValueError("P.Hull.Ship is meant for 100-300 m ships (minimum 50 x 6 x 3.5 m)")
        T = min(T, D - 1.0)
        self.L, self.B, self.D, self.T, self.style, self.bow = L, B, D, T, style, bow
        cont = self.cont = style == 'container'
        ent = max((0.30 if cont else 0.15) * L, 0.9 * B)
        run = max((0.24 if cont else 0.17) * L, 1.0 * B)
        if ent + run > 0.8 * L:
            k = 0.8 * L / (ent + run)
            ent, run = ent * k, run * k
        self.ent, self.run = ent, run
        self.x_fwd, self.x_aft = L / 2 - ent, -L / 2 + run
        # forecastle height / bulwark height (scaled down below 100 m so they do not dwarf a small hull)
        self.fc_h = (_clamp(0.015 * L, 2.2, 3.2) if L >= 100 else _clamp(0.022 * L, 1.4, 2.2)) + (0.6 if cont else 0.0)
        self.fc_len = _clamp(0.075 * L, 7.0, 22.0)
        self.bw = _clamp(0.012 * L, 0.9, 1.2)
        self.r = min(2.5, 0.08 * B, 0.3 * T)                                  # bilge radius
        self.p_low, self.q_low, self.p_dk, self.q_dk = (1.6, 1.0, 2.6, 0.6) if cont else (2.2, 0.75, 2.6, 0.5)
        self.flare = 1.8
        self.ztop = D + self.fc_h + self.bw
        self.k_stem = tan(radians(24 if bow == 'raked' else 17))
        self.rise = (1.02 if cont else 0.93) * T                              # bottom height at transom
        self.c_dk = 0.10 if cont else 0.16
        self.k_tr = tan(radians(9))
        self.s_fc = _clamp(1 - self.fc_len / ent, 0.3, 0.9)
        # layout
        if cont:
            self.x_ss = -L / 2 + (0.22 * L if L >= 200 else _clamp(0.11 * L, 12, 22))
            self.x_cargo_aft = self.x_ss + 9.0
            self.x_cargo_fwd = L / 2 - self.fc_len - 3.0
            self.x_funnel = self.x_ss - 11.0          # tall engine casing + funnel right behind the house
        else:
            self.x_ss = -L / 2 + _clamp(0.14 * L, min(17, 0.2 * L), 34)
            self.x_cargo_aft = self.x_ss + 0.045 * L + 5.0
            self.x_cargo_fwd = L / 2 - self.fc_len - 0.02 * L - 2.0
            self.x_funnel = self.x_ss - 10.5          # = casing centre of the default P.Superstructure.Ship

    # -- bow ---------------------------------------------------------------------------------
    def xstem(self, z):
        L, T = self.L, self.T
        if self.bow == 'bulbous':
            if z >= T:
                return L / 2 - (self.ztop - z) * self.k_stem
            return L / 2 - (self.ztop - T) * self.k_stem - (T - z) * 0.12
        zk = 0.3 * T
        x = L / 2 - (self.ztop - max(z, zk)) * self.k_stem
        if z < zk:
            x -= ((zk - z) / zk) ** 2 * 1.3 * zk + (zk - z) * self.k_stem
        return x

    def _bow_par(self, s):
        B = self.B
        ys = max(B / 2 * (1 - s ** self.p_low) ** self.q_low, self.STEM_HALF)
        yd = max(B / 2 * (1 - s ** self.p_dk) ** self.q_dk, self.STEM_HALF)
        zt = self.r + s * 0.3 * self.T
        return ys, yd, zt

    def bow_pt(self, s, z):
        ys, yd, zt = self._bow_par(s)
        f = max(0.0, (z - zt) / (self.D - zt))
        y = min(ys + (yd - ys) * f ** self.flare, self.B / 2)
        return (self.x_fwd + s * (self.xstem(z) - self.x_fwd), y, z)

    def _levels(self, zt, top):
        D, T = self.D, self.T
        za = T if zt < T - 0.3 else _lerp(zt, D, 0.35)
        zb = max(_lerp(zt, D, 0.7), _lerp(za, D, 0.5))
        if top > D + 1e-6:
            return [za, zb, D, top], za == T
        return [za, zb, _lerp(zb, D, 0.6), D], za == T

    def bow_half(self, s, top):
        ys, yd, zt = self._bow_par(s)
        yb = max(ys - self.r, 0.0) * (1 - s) ** 0.8
        x0 = self.x_fwd + s * (self.xstem(0) - self.x_fwd)
        pts = [(x0, 0.0, 0.0), (x0, yb, 0.0)]
        for a in (30, 60):
            z = zt - zt * cos(radians(a))
            pts.append((self.x_fwd + s * (self.xstem(z) - self.x_fwd), yb + (ys - yb) * sin(radians(a)), z))
        pts.append(self.bow_pt(s, zt))
        lv, wl = self._levels(zt, top)
        pts += [self.bow_pt(s, z) for z in lv]
        return pts, wl

    # -- stern -------------------------------------------------------------------------------
    def _aft_par(self, s):
        B, T, D = self.B, self.T, self.D
        yd = B / 2 * (1 - self.c_dk * s ** 3)
        zb = self.rise * s ** 2.3
        ys = yd * (1 - 0.45 * sin(pi * s ** 0.9) - 0.06 * s)
        zt = min(zb + self.r + 0.25 * T * sin(pi * s), D - 1.5)
        zb = min(zb, zt - 0.3)
        return ys, yd, zt, zb

    def aft_x(self, s, z):
        return self.x_aft - s * (self.run - (self.D + self.bw - z) * self.k_tr)

    def aft_pt(self, s, z):
        ys, yd, zt, zb = self._aft_par(s)
        f = _clamp((z - zt) / (self.D - zt), 0.0, 1.0)
        return (self.aft_x(s, z), ys + (yd - ys) * f ** 0.6, z)

    def aft_half(self, s):
        ys, yd, zt, zb = self._aft_par(s)
        yb = max(ys - self.r, 0.0) * (1 - 0.7 * sin(pi * s))
        pts = [(self.aft_x(s, zb), 0.0, zb), (self.aft_x(s, zb), yb, zb)]
        for a in (30, 60):
            z = zt - (zt - zb) * cos(radians(a))
            pts.append((self.aft_x(s, z), yb + (ys - yb) * sin(radians(a)), z))
        pts.append(self.aft_pt(s, zt))
        lv, wl = self._levels(zt, self.D)
        pts += [self.aft_pt(s, z) for z in lv]
        return pts, wl

    # -- queries -----------------------------------------------------------------------------
    def deck_half_breadth(self, x):
        """Half breadth of the MAIN deck (z = depth) at longitudinal position x."""
        if self.x_aft <= x <= self.x_fwd:
            return self.B / 2
        if x > self.x_fwd:
            s = _clamp((x - self.x_fwd) / (self.xstem(self.D) - self.x_fwd), 0, 1)
            return max(self.B / 2 * (1 - s ** self.p_dk) ** self.q_dk, 0.0)
        s = _clamp((self.x_aft - x) / (self.run - self.bw * self.k_tr), 0, 1)
        return self.B / 2 * (1 - self.c_dk * s ** 3)

    def bow_s_list(self):
        base = [0.0, 0.2, 0.4, 0.55, 0.7, 0.82, 0.9, 0.96, 0.99, 1.0]
        out = [(s, False) for s in base if s < self.s_fc - 0.04]
        out += [(self.s_fc, False), (self.s_fc + 0.002, True)]
        out += [(s, True) for s in base if s > self.s_fc + 0.04]
        return out

    AFT_S = [1.0, 0.93, 0.84, 0.72, 0.6, 0.45, 0.3, 0.15]


def _skin_hull(m, rings, wl, n):
    """Skin port+starboard rings (each 2n-1 points: keel -> port deck edge -> back down starboard).
    Bottom faces 'dark' (antifouling), sides 'body', deck 'metal'.  Caps both ends."""
    N = 2 * n - 1
    verts, fb, fd, fk = [], [], [], []
    for r in rings:
        verts.extend(r)
    for k in range(len(rings) - 1):
        a, c = k * N, (k + 1) * N
        both_wl = wl[k] and wl[k + 1]
        for i in range(N):
            j = (i + 1) % N
            q = (a + i, a + j, c + j, c + i)
            lo = min(i, N - 1 - i)          # segment index counted from the keel on either side
            if i == n - 1:
                fk.append(q)
            elif lo <= 3 or (lo == 4 and both_wl):
                fd.append(q)
            else:
                fb.append(q)
    for k in (0, len(rings) - 1):
        pts = [Vector(p) for p in rings[k]]
        for tri in tessellate_polygon([pts]):
            fb.append(tuple(k * N + i for i in tri))
    base = len(m.verts)
    m.raw(verts, fb, mat="body")
    m.verts = m.verts[:base + len(verts)]            # (raw appended them once; reuse for other mats)
    for faces, mat in ((fd, "dark"), (fk, "metal")):
        for f in faces:
            m.faces.append((tuple(base + i for i in f), mat, False))


def ship_layout(length=180, beam=30, depth=16, draft=10, style='bulk', bow='bulbous'):
    """Key positions of P.Hull.Ship (same numbers as its sockets), hull space."""
    F = _ShipForm(length, beam, depth, draft, style, bow)
    return dict(x_superstructure=F.x_ss, x_cargo_aft=F.x_cargo_aft, x_cargo_fwd=F.x_cargo_fwd,
                x_forecastle_break=F.L / 2 - F.fc_len, z_deck=F.D, z_forecastle=F.D + F.fc_h,
                z_waterline=F.T, x_midbody_aft=F.x_aft, x_midbody_fwd=F.x_fwd,
                x_funnel=F.x_funnel, z_top=F.ztop,
                x_cargo2_fwd=(F.x_ss - 16.0) if (F.cont and F.L >= 200) else None,
                x_cargo2_aft=(-F.L / 2 + 8.0) if (F.cont and F.L >= 200) else None)


def ship_deck_half_breadth(x, length=180, beam=30, depth=16, draft=10, style='bulk', bow='bulbous'):
    """Half breadth (m) of the main deck of P.Hull.Ship(...) at hull-space x."""
    return _ShipForm(length, beam, depth, draft, style, bow).deck_half_breadth(x)


def bulk_hatch_layout(length=180, beam=30, depth=16, draft=10, bow='bulbous', hatches=None, gap=7.0,
                      style='folding'):
    """Hatch positions for a bulk hull.  Returns (hatches, crane_xs):
    hatches = [(x_centre, hatch_length, hatch_width)] aft -> fwd, to place P.HatchCover(length, width,
    style) at z = depth; crane_xs = x of the gaps between hatches (P.Crane.Deck pedestals, geared bulker).
    Hatch pitch ~27 m (~20 m below 130 m LOA), hatch length never above 24 m.  Hatch width: 0.55*beam for
    beam >= 26, 0.68*beam for small ships; for style='side_rolling' it is limited to 0.45*beam - 1 so the
    rails / open panels (which reach y = +-(width + 0.6)) stay 1 m inside the ship's side."""
    F = _ShipForm(length, beam, depth, draft, 'bulk', bow)
    span = F.x_cargo_fwd - F.x_cargo_aft
    n = hatches or max(2, int(round(span / (27.0 if F.L >= 130 else 20.0))))
    while not hatches and (span - gap * (n - 1)) / n > 24.0:
        n += 1
    hl = (span - gap * (n - 1)) / n
    hw = min(0.55 * F.B, F.B - 9.0) if F.B >= 26 else 0.68 * F.B
    if style == 'side_rolling':
        hw = min(hw, 0.45 * F.B - 1.0)
    out, cranes = [], []
    for i in range(n):
        x = F.x_cargo_aft + hl / 2 + i * (hl + gap)
        w = min(hw, 2 * F.deck_half_breadth(x + hl / 2) - 6.0)
        out.append((round(x, 2), round(hl, 2), round(w, 1)))
        if i < n - 1:
            cranes.append(round(x + hl / 2 + gap / 2, 2))
    return out, cranes


def container_bay_layout(length=300, beam=45, depth=24, draft=13, bow='bulbous', tiers=6,
                         bay_pitch=13.7, row_pitch=2.47, base=1.8, edge=0.6):
    """Recommended 40 ft container stacks on deck of P.Hull.Ship(style='container').
    Returns a list of bays aft -> fwd; each bay is dict(
      x = centre x of the 40 ft boxes (long axis along X),
      rows = number of rows across, ys = [row centre y ...],
      z = bottom of the first tier (= depth + base, i.e. on top of a P.HatchCover(style='pontoon',
          coaming=1.2), whose top is 1.8 above deck),
      tiers = suggested tier count (steps down 1 / 2 / 3 tiers over the three bays nearest the bow, and
          by 2 where the hull narrows aft, for the bridge sight line),
      hatch = (length 12.6, width, coaming 1.2): P.HatchCover(length, width, style='pontoon', coaming) to
          put under the bay at (x, 0, depth),
      lashing_x = x of the P.Lashing.Bridge forward of the bay (exactly the centre of the 1.5 m gap to the
          next bay), or None for the last bay of a group).
    bay_pitch 13.7 = 12.19 box + 1.5 m lashing gap; row_pitch 2.47 = 2.438 box + 3 cm.
    Bays aft of the house (ships >= 200 m) come first.  The house (P.Superstructure.Ship(width=beam-5,
    tiers=8, length=12, wing_span=beam, casing=0, lifeboat='none')) goes on the hull's "superstructure"
    socket and the funnel (P.Funnel.Ship(height=11, length=8, width=6, casing_h=20)) on "funnel_aft"; both
    are clear of the bays returned here.
    TRIANGLES: a full load is ~1600 boxes; do not instance individual containers.  Use
    P.ContainerStack.Bay(rows, tiers, seed=bay index) (one per bay, <= 36 tris per row) at (x, 0, z)."""
    F = _ShipForm(length, beam, depth, draft, 'container', bow)
    L40 = STD["CONT_L40"]
    spans = [(F.x_cargo_aft, F.x_cargo_fwd)]
    if F.L >= 200:
        spans.insert(0, (-F.L / 2 + 8.0, F.x_ss - 16.0))
    bays = []
    for a, c in spans:
        n = int((c - a + (bay_pitch - L40)) // bay_pitch)
        grp = []
        for i in range(n):
            x = a + L40 / 2 + i * bay_pitch
            hb = min(F.deck_half_breadth(x - L40 / 2), F.deck_half_breadth(x + L40 / 2)) - edge
            rows = max(0, int((2 * hb + (row_pitch - STD["CONT_W"])) // row_pitch))
            if rows < 2:
                continue
            ys = [(j - (rows - 1) / 2) * row_pitch for j in range(rows)]
            t = tiers if rows >= 0.75 * (F.B / row_pitch) else max(2, tiers - 2)
            grp.append(dict(x=x, rows=rows, ys=ys, z=F.D + base, tiers=t,
                            hatch=(12.6, round(rows * row_pitch - 0.6, 2), 1.2),
                            lashing_x=(x + bay_pitch / 2) if i < n - 1 else None))
        if grp:
            grp[-1]["lashing_x"] = None
        if (a, c) == spans[-1]:                       # step the stacks down towards the bow
            for k, bay in enumerate(reversed(grp[-3:])):
                bay["tiers"] = max(2, min(bay["tiers"], tiers - 3 + k))
        bays += grp
    return bays


# ----------------------------------------------------------------------------------------------
# P.Hull.Ship
# ----------------------------------------------------------------------------------------------
@part("Hull.Ship", show=[{}, dict(length=300, beam=45, depth=24, draft=13, style='container'),
                         dict(length=100, beam=16, depth=8, draft=6, bow='raked')], tags=("marine",))
def hull_ship(b, length=180, beam=30, depth=16, draft=10, style='bulk', bow='bulbous'):
    """Sea-going cargo ship hull (bare: no hatches, no house).  Lofted form: fine flared bow with optional
    bulb, parallel midbody with flat bottom and bilge radius, rising run to a transom stern with skeg,
    stern-tube bossing, propeller and rudder; raised forecastle with bulwark, low gunwale along the main
    deck, bulwark round the stern, anchor pockets.  style 'bulk' = full form (short entrance, blunt bow),
    'container' = fine form (long entrance, wide flat stern, V breakwater on the forecastle).
    ORIGIN: midships on the centreline at the KEEL (z=0), bow +X.
    Extent: x +-length/2, y +-beam/2, z 0 .. depth + forecastle (2.2-3.8 m) + 1.2 m bulwark.  The bulb is a
    round-nosed cylinder buried in the forefoot, nose 0.4 m inside +length/2.
    Parameters: length (LOA), beam, depth (keel to main deck), draft, style, bow ('bulbous'|'raked').
    Works for 100 m coasters, 180-230 m bulkers, 300x45 container ships (raises below 50 m; forecastle and
    bulwark heights scale down below 100 m).
    Sockets (all on the centreline): deck (midships, z=depth), waterline (z=draft), superstructure (aft,
    on deck: centre of the accommodation block), cargo_aft / cargo_fwd (deck level, ends of the cargo
    area), forecastle (centre of forecastle deck), mast_fore, windlass (forecastle deck, x of the windlass
    shafts), hawse_l / hawse_r (forecastle deck above the anchor pockets: where the anchor chains go down;
    see P.Anchor.Windlass for the placement recipe), bow (stem head), stern (aft mooring deck), funnel_aft
    (deck level, 10.5-11 m aft of "superstructure": for a bulk hull it lies under the casing of the default
    P.Superstructure.Ship (put the funnel on the superstructure's own "funnel" socket instead); for a
    container hull it is the seat of P.Funnel.Ship(casing_h=20) right behind a 12 m long house); container
    ships >= 200 m also cargo2_aft / cargo2_fwd (bays aft of the house).
    Bulk layout: house centre 0.14*length (17-34 m) forward of the transom, so a 14 m house + 7 m casing +
    free-fall boat stays >= 2 m inside the stern.  See also ship_layout(), bulk_hatch_layout(),
    container_bay_layout(), ship_deck_half_breadth() in this module."""
    F = _ShipForm(length, beam, depth, draft, style, bow)
    L, B, D, T = F.L, F.B, F.D, F.T
    m = b.buf()

    # ---- shell -------------------------------------------------------------------------------
    halves, wl = [], []
    for s in F.AFT_S:
        h, w = F.aft_half(s); halves.append(h); wl.append(w)
    bow_list = F.bow_s_list()
    for s, fc in bow_list:
        h, w = F.bow_half(s, D + F.fc_h if fc else D); halves.append(h); wl.append(w)
    n = len(halves[0])
    rings = [h + [(p[0], -p[1], p[2]) for p in reversed(h[1:])] for h in halves]
    _skin_hull(m, rings, wl, n)

    # ---- bulwarks / gunwale --------------------------------------------------------------------
    st = []
    for s in F.AFT_S:
        hh = F.bw if s >= 0.6 else 0.4
        st.append((F.aft_pt(s, D), F.aft_pt(s, D + hh)))
    for s, fc in bow_list:
        if not fc:
            st.append((F.bow_pt(s, D), F.bow_pt(s, D + 0.4)))
    _strip(m, st, thick=0.3)
    st = [(F.bow_pt(s, D + F.fc_h), F.bow_pt(s, D + F.fc_h + F.bw)) for s, fc in bow_list if fc]
    _strip(m, st, thick=0.3)
    p = F.aft_pt(1.0, D + F.bw / 2)
    m.beam((p[0] + 0.18, p[1], p[2]), (p[0] + 0.18, -p[1], p[2]), F.bw, 0.3, up=(1, 0, 0))

    # ---- stern gear ------------------------------------------------------------------------------
    dp = min(0.62 * T, 0.3 * B)                        # propeller diameter
    zs = 0.05 * T + dp / 2                             # shaft height
    s_p = 0.86
    xp = F.aft_x(s_p, zs)
    xe = xp + 0.22 * dp                                # aft end of the skeg / stern frame
    th = _clamp(0.045 * B, 0.5, 1.6)
    prof = [(F.aft_x(0.2, 0), 0.0), (xe + 0.45 * dp, 0.0), (xe, zs - 0.2 * dp), (xe, zs + 0.2 * dp)]
    for s in (0.8, 0.7, 0.55, 0.4, 0.2):
        prof.append((F.aft_x(s, 0), F._aft_par(s)[3] + 0.4))
    m.extrude(prof, th, plane='XZ', mat="dark")
    m.lathe([(0.0, -0.05 * dp), (0.13 * dp, 0.0), (0.26 * dp, 1.6 * dp)], axis='X', at=(xe - 0.02, 0, zs),
            segs=10, mat="dark")                                           # bossing
    m.cyl(0.09 * dp, 0.3 * dp, axis='X', at=(xp, 0, zs), segs=8, mat="metal")
    for i in range(4):
        m.box((0.05 * dp, 0.2 * dp, 0.44 * dp), at=(xp, 0, zs), rot=(i * 90 + 45, 0, 0), mat="metal",
              origin='b', taper=(1.0, 1.6))
    s_r = 0.94
    zr = F._aft_par(s_r)[3] + 0.3
    xr = xp - 0.55 * dp
    m.box((0.5 * dp, 0.35 * th + 0.2, zr - 0.04 * T), at=(xr, 0, 0.04 * T), origin='b', mat="dark",
          taper=(0.8, 0.6))

    # ---- bulbous bow -------------------------------------------------------------------------------
    if bow == 'bulbous':
        # a cylinder with a rounded nose, its aft half buried in the forefoot so it fairs into the hull
        zc = 0.4 * T
        xc = F.xstem(zc) - 0.15 * F.ent
        a = max((L / 2 - 0.4) - xc, 0.22 * F.ent)
        xc = (L / 2 - 0.4) - a
        _ellipsoid(m, (xc, 0, zc), a, min(0.1 * B, 0.5 * a), 0.37 * T, mat="dark")

    # ---- anchor pockets --------------------------------------------------------------------------
    s_a = _clamp(F.s_fc + _clamp(5.5 / F.fc_len, 0.45, 0.62) * (1 - F.s_fc), 0.5, 0.92)
    za = D + F.fc_h - min(1.6, 0.6 * F.fc_h)
    pa, pb = F.bow_pt(s_a - 0.03, za), F.bow_pt(s_a + 0.03, za)
    pm = F.bow_pt(s_a, za)
    ang = degrees(atan2(pb[1] - pa[1], pb[0] - pa[0]))
    k = _clamp(min(D / 16.0, F.fc_h / 2.7), 0.4, 1.2)
    for sy in (1, -1):
        m.box((2.2 * k, 0.5, 1.6 * k), at=(pm[0], sy * pm[1], pm[2]), rot=(0, 0, sy * ang), mat="dark")
        m.box((1.2 * k, 0.9, 1.0 * k), at=(pm[0], sy * (pm[1] + 0.05), pm[2] - 0.9 * k), rot=(0, 0, sy * ang),
              mat="metal", taper=(0.5, 0.6))
    m.box((0.5, 0.5, F.bw), at=(F.xstem(D + F.fc_h + F.bw / 2) - 0.2, 0, D + F.fc_h), origin='b')   # stem head

    # ---- container ship breakwater -----------------------------------------------------------------
    zf = D + F.fc_h
    x_brk = L / 2 - F.fc_len
    if F.cont:
        xa = x_brk + 0.12 * F.fc_len
        ya = F.bow_pt(F.s_fc + 0.12 * (1 - F.s_fc), zf)[1] - 0.6
        apex = (xa + min(0.3 * F.fc_len, 0.5 * ya), 0, zf + 1.3)
        for sy in (1, -1):
            m.beam(apex, (xa, sy * ya, zf + 1.3), 0.25, 2.6)

    b.commit("hull", m)

    # ---- sockets -----------------------------------------------------------------------------------
    b.socket("deck", at=(0, 0, D))
    b.socket("waterline", at=(0, 0, T))
    b.socket("superstructure", at=(F.x_ss, 0, D))
    b.socket("funnel_aft", at=(F.x_funnel, 0, D))
    b.socket("cargo_aft", at=(F.x_cargo_aft, 0, D))
    b.socket("cargo_fwd", at=(F.x_cargo_fwd, 0, D))
    if F.cont and L >= 200:
        b.socket("cargo2_aft", at=(-L / 2 + 8.0, 0, D))
        b.socket("cargo2_fwd", at=(F.x_ss - 16.0, 0, D))
    b.socket("forecastle", at=(x_brk + 0.4 * F.fc_len, 0, zf))
    b.socket("mast_fore", at=(x_brk + 0.3 * F.fc_len + (0.3 * F.fc_len if F.cont else 0), 0, zf))
    hx, hy = pm[0] - 0.4, max(pm[1] - 1.3, 1.2)
    wx = _clamp(hx - 4.4, x_brk + 1.4, hx - 2.4)
    b.socket("windlass", at=(wx, 0, zf))
    b.socket("hawse_l", at=(hx, hy, zf))
    b.socket("hawse_r", at=(hx, -hy, zf))
    b.socket("bow", at=(L / 2, 0, F.ztop))
    b.socket("stern", at=(-L / 2 + 5.0, 0, D))


# ----------------------------------------------------------------------------------------------
# P.Superstructure.Ship
# ----------------------------------------------------------------------------------------------
def _boat(m, at, length=7.5, rot=(0, 0, 0), enclosed=True):
    """Totally enclosed lifeboat, origin at keel centre."""
    t = MeshBuf()
    L, W, H = length, length * 0.36, length * 0.3
    secs = []
    for fx, fw, kz in ((-0.5, 0.45, 0.25), (-0.35, 0.9, 0.05), (0.0, 1.0, 0.0), (0.3, 0.9, 0.05), (0.5, 0.3, 0.3)):
        w = W / 2 * fw
        secs.append([(fx * L, 0, kz * H), (fx * L, w, 0.45 * H), (fx * L, w * 0.95, 0.75 * H),
                     (fx * L, w * 0.5, H * (0.98 if abs(fx) < 0.4 else 0.85)),
                     (fx * L, -w * 0.5, H * (0.98 if abs(fx) < 0.4 else 0.85)),
                     (fx * L, -w * 0.95, 0.75 * H), (fx * L, -w, 0.45 * H)])
    t.loft(secs, mat="accent")
    t.box((L * 0.16, W * 0.5, H * 0.22), at=(-0.25 * L, 0, H * 0.95), origin='b', mat="accent")
    m.merge(t, at=at, rot=rot)


@part("Superstructure.Ship", show=[{}, dict(width=40, tiers=8, length=12, wing_span=45, casing=0, lifeboat='none'),
                                   dict(width=13, tiers=3, length=9, casing=4, lifeboat='freefall')],
      tags=("marine",))
def superstructure_ship(b, width=24, tiers=5, length=14, tier_h=2.8, wing_span=None, casing=7.0,
                        lifeboat='davit', casing_tiers=None):
    """Ship accommodation block: `tiers` stacked decks (each with an overhanging deck slab, upper tiers
    set in at the sides and stepped at the back), window strips, navigating bridge on top with wrap-around
    glass and open bridge wings out to wing_span, monkey island with radar mast, an engine casing aft
    (funnel seat) and lifeboats.
    ORIGIN: centre of the base of the accommodation block (the casing extends aft of it), front = +X.
    Extent: x -length/2-casing .. +length/2 (a free-fall boat adds ~0.9*boat length (6-8.5 m) further aft),
    y +-max(width, wing_span)/2, z 0 .. (tiers+1)*tier_h + ~6.5.
    Parameters: width (house width; a bulker's house is 4-8 m narrower than the beam, a container ship's
    is nearly full beam), tiers (decks below the bridge), length, tier_h, wing_span (bridge wing tip to tip;
    SET IT TO THE SHIP'S BEAM; default width + min(6, width/4)), casing (LENGTH of the engine casing aft,
    0 = none), casing_tiers (height of the casing in tiers; default tiers-2 so that a 10 m P.Funnel.Ship on
    it tops out near the bridge roof), lifeboat 'davit' (one each side on an open boat deck on top of the
    2nd tier; the tiers above are set in 13 % of the width (max 3.2 m) per side to make room - meant for
    width >= 20) | 'freefall' (one on a ramp on the centreline aft of the casing, pointing aft) | 'none'.
    Sockets: funnel (top of casing, or deck level 5 m aft of the block when casing=0), bridge_top (monkey
    island centre), mast (radar mast base), wing_l / wing_r (bridge wing ends), boat_deck (centre of the
    boat deck level)."""
    W, n, Ln, th = float(width), int(tiers), float(length), float(tier_h)
    span = float(wing_span) if wing_span else W + min(6.0, 0.25 * W)
    davit = lifeboat == 'davit' and n >= 2
    kd = 2 if n >= 3 else 1                        # tiers below the boat deck
    ins = _clamp(0.13 * W, 1.3, 3.2) if davit else 1.3
    m = b.buf()
    g = b.buf()
    xf = Ln / 2
    wi = W
    for i in range(n):
        z = i * th
        wi = W if i < kd else W - 2 * ins
        li = Ln - (0.0 if i < 2 else min(0.9 * (i - 1), 0.3 * Ln))
        fx = xf - (0.0 if i == 0 else 0.5)
        m.box((li, wi, th), at=(fx - li / 2, 0, z), origin='b')
        ws = W + 0.5 if i < kd else wi + 1.2                                              # deck slab
        m.box((li + 1.4, ws, 0.18), at=(fx - li / 2 - 0.2, 0, z + th), origin='b')
        # windows: front strip, side strips
        g.box((0.08, wi - 2.0, 0.85), at=(fx + 0.02, 0, z + 1.35), origin='b', mat="glass")
        for sy in (1, -1):
            g.box((li - 2.5, 0.08, 0.7), at=(fx - li / 2, sy * (wi / 2 + 0.02), z + 1.45), origin='b',
                  mat="glass")
    zb = n * th + 0.18
    # ---- bridge ----
    bw_, bl, bh = min(max(W * 0.62, min(W, 8.0)), wi - 0.4), max(Ln * 0.6, 5.0), 3.0
    bx = xf - 0.5 - bl / 2
    m.box((bl, bw_, bh), at=(bx, 0, zb), origin='b')
    g.box((0.1, bw_ - 0.5, 1.15), at=(bx + bl / 2 + 0.02, 0, zb + 1.25), origin='b', mat="glass")
    for sy in (1, -1):
        g.box((bl * 0.75, 0.1, 1.15), at=(bx + bl * 0.125, sy * (bw_ / 2 + 0.02), zb + 1.25), origin='b',
              mat="glass")
    g.box((0.1, bw_ * 0.5, 1.0), at=(bx - bl / 2 - 0.02, 0, zb + 1.35), origin='b', mat="glass")
    m.box((bl + 0.8, bw_ + 0.8, 0.2), at=(bx, 0, zb + bh), origin='b')                       # roof
    # wings
    wl_ = min(3.2, bl * 0.6)
    wx = bx + bl / 2 - wl_ / 2
    m.box((wl_, span, 0.2), at=(wx, 0, zb - 0.1), origin='b')
    for sy in (1, -1):
        y0, y1 = bw_ / 2, span / 2
        m.box((0.12, y1 - y0, 1.15), at=(wx + wl_ / 2 - 0.06, sy * (y0 + y1) / 2, zb + 0.1), origin='b')
        m.box((wl_, 0.12, 1.15), at=(wx, sy * (y1 - 0.06), zb + 0.1), origin='b')
        m.box((0.9, 1.6, 2.3), at=(wx + wl_ / 2 - 0.6, sy * (y1 - 0.9), zb + 0.1), origin='b')
        g.box((0.95, 1.66, 0.9), at=(wx + wl_ / 2 - 0.58, sy * (y1 - 0.9), zb + 1.3), origin='b',
              mat="glass")
        if y1 - wi / 2 > 1.5:                                                     # wing support strut
            m.beam((wx - wl_ / 2 + 0.3, sy * (y1 - 0.5), zb - 0.1),
                   (wx - wl_ / 2 + 0.3, sy * (wi / 2 - 0.1), zb - min(2.4, 0.5 * (y1 - wi / 2) + 0.6)), 0.25)
    # ---- monkey island / radar mast ----
    zr = zb + bh + 0.2
    mx = bx - 0.1 * bl
    m.tube((mx, 0, zr), (mx, 0, zr + 5.5), 0.32, r2=0.18, mat="body")
    m.box((1.6, 2.4, 0.12), at=(mx, 0, zr + 3.0), origin='b')
    m.box((0.25, 3.0, 0.3), at=(mx + 0.9, 0, zr + 3.35), rot=(0, 0, 25), mat="metal")
    m.box((1.0, 4.4, 0.1), at=(mx, 0, zr + 4.6), origin='b')
    m.box((0.2, 2.2, 0.25), at=(mx - 0.4, 0.6, zr + 4.95), rot=(0, 0, -35), mat="metal")
    m.box((0.5, 0.5, 0.5), at=(mx, 0, zr + 5.5), origin='b', mat="accent")
    for sy in (1, -1):
        m.lathe([(0.45, 0), (0.6, 0.5), (0, 0.9)], axis='Z', at=(bx - bl * 0.3, sy * bw_ * 0.3, zr), segs=8)
    # ---- casing ----
    xa = xf - Ln                                   # aft face of the block
    if casing > 0:
        ct = _clamp(int(casing_tiers) if casing_tiers else n - 2, 1, n)
        cw, chh = max(min(W * 0.5, 12.0), 5.0), ct * th
        m.box((casing, cw, chh), at=(xa - casing / 2 + 0.1, 0, 0), origin='b')
        m.box((casing + 0.6, cw + 0.8, 0.18), at=(xa - casing / 2, 0, chh), origin='b')
        for k in range(1, ct):                                                    # deck ledges
            m.box((casing + 0.5, cw + 0.6, 0.15), at=(xa - casing / 2, 0, k * th), origin='b')
        for sy in (1, -1):
            g.box((casing * 0.6, 0.08, 0.6), at=(xa - casing / 2, sy * (cw / 2 + 0.02), (ct - 1) * th + 1.4),
                  origin='b', mat="glass")
        g.box((0.08, cw * 0.5, 1.6), at=(xa - casing + 0.06, 0, 0.3), origin='b', mat="dark")   # ER vent louvre
        b.socket("funnel", at=(xa - casing / 2, 0, chh + 0.18))
    else:
        b.socket("funnel", at=(xa - 5.0, 0, 0))
    # ---- lifeboats ----
    zl = kd * th + 0.18
    if davit:
        bl_ = _clamp(min(Ln * 0.55, (ins - 0.35) / 0.36), 3.5, 8.5)
        bwd = 0.36 * bl_
        for sy in (1, -1):
            yb_ = sy * (W / 2 - 0.1 - bwd / 2)                 # boat centre: outboard face inside W/2
            xb = xf - 0.5 - Ln * 0.5
            _boat(m, (xb, yb_, zl + 0.55), bl_)
            yw = sy * (W / 2 - ins + 0.2)                      # davit foot, on the open deck by the house side
            for dx in (-bl_ * 0.32, bl_ * 0.32):
                m.beam((xb + dx, yw, zl), (xb + dx, yw + sy * 0.25, zl + 0.36 * bl_ + 1.3), 0.22, mat="metal")
                m.beam((xb + dx, yw + sy * 0.25, zl + 0.36 * bl_ + 1.3), (xb + dx, yb_ + sy * 0.2, zl + 0.36 * bl_ + 1.5),
                       0.2, mat="metal")
                m.beam((xb + dx, yb_, zl + 0.36 * bl_ + 1.45), (xb + dx, yb_, zl + 0.3 * bl_ + 0.5), 0.07, mat="dark")
    elif lifeboat == 'freefall':
        bl_ = _clamp(W * 0.45, 6.0, 8.5)
        xc = xa - casing - bl_ * 0.45 - 0.2
        zc = th * 1.2
        _boat(m, (xc, 0, zc), bl_, rot=(0, 30, 180))
        for dx, dz in ((0.3 * bl_, 0.5 * 0.3 * bl_ * 1.15), (-0.3 * bl_, -0.5 * 0.3 * bl_ * 1.15)):
            for sy in (1, -1):
                m.beam((xc + dx, sy * 1.0, 0), (xc + dx, sy * 1.0, zc + dz - 0.1), 0.25, mat="metal")
        for sy in (1, -1):
            m.beam((xc + 0.42 * bl_, sy * 1.0, zc + 0.23 * bl_), (xc - 0.45 * bl_, sy * 1.0, zc - 0.28 * bl_),
                   0.22, 0.3, mat="metal")
    elif lifeboat not in ('none', 'davit'):
        raise ValueError("lifeboat must be 'davit', 'freefall' or 'none'")
    b.commit("house", m)
    b.commit("windows", g)
    for s, n in ((1, "l"), (-1, "r")):                                       # deck floods on the bridge front
        b.light("deck_" + n, "mast", at=(bx + bl / 2 + 0.5, s * bw_ * 0.35, zb + bh), pitch=-40, yaw=s * 14,
                cd=30000, range=45, color=(0.90, 0.95, 1.00))
    b.socket("bridge_top", at=(bx, 0, zr))
    b.socket("mast", at=(mx, 0, zr))
    b.socket("wing_l", at=(wx, span / 2, zb + 0.1))
    b.socket("wing_r", at=(wx, -span / 2, zb + 0.1))
    b.socket("boat_deck", at=(0, 0, zl))


# ----------------------------------------------------------------------------------------------
# P.Funnel.Ship
# ----------------------------------------------------------------------------------------------
def _funnel(m, height, length, width, at=(0, 0, 0), pipes=3):
    t = MeshBuf()
    H, Lf, Wf = height, length, width

    def ring(z, sl, sw, dx):
        a, c = sl * Lf / 2, sw * Wf / 2
        return [(dx + a, c * 0.45, z), (dx + a * 0.6, c, z), (dx - a * 0.55, c, z), (dx - a, c * 0.55, z),
                (dx - a, -c * 0.55, z), (dx - a * 0.55, -c, z), (dx + a * 0.6, -c, z), (dx + a, -c * 0.45, z)]
    rake = 0.12 * H
    r0, r1 = ring(0, 1, 1, 0), ring(0.78 * H, 0.9, 0.86, -rake * 0.78)
    top = ring(H, 0.86, 0.8, -rake)
    top = [(x, y, H - 0.14 * H * ((Lf * 0.43 - (x + rake)) / (Lf * 0.86))) for x, y, z in top]   # raked top
    r1b = [(x, y, z) for x, y, z in r1]
    t.loft([r0, r1], mat="body", caps=False)
    t.loft([r1b, top], mat="dark")
    t.raw(r0, [tuple(range(8))])
    for i in range(pipes):
        px = -rake + (i - (pipes - 1) / 2) * Lf * 0.2
        zt = H - 0.14 * H * ((Lf * 0.43 - (px + rake)) / (Lf * 0.86))
        t.cyl(0.07 * Wf + 0.12, 1.6, axis='Z', at=(px, (0.12 * Wf if i % 2 else -0.12 * Wf), zt + 0.3),
              segs=8, mat="dark")
    m.merge(t, at=at)


@part("Funnel.Ship", show=[{}, dict(height=14, length=8, width=6),
                           dict(height=11, length=8, width=6, casing_h=20)], tags=("marine",))
def funnel_ship(b, height=10, length=6.0, width=4.5, pipes=3, casing_h=0.0, casing_l=None, casing_w=None):
    """Ship's funnel: streamlined (rounded plan) tapering casing raked aft, dark raked top band and
    protruding exhaust pipes; optionally standing on its own tall rectangular ENGINE CASING tower (for
    container ships, where the funnel stands free on deck between the stacks and must clear them).
    ORIGIN: centre of the base (of the engine casing if casing_h > 0), front = +X.
    Extent: x +-length/2 (top leans ~0.12*height aft; casing +-casing_l/2), y +-width/2 (casing
    +-casing_w/2), z 0 .. casing_h + height + ~1.
    Parameters: height (of the funnel proper), length, width, pipes (number of exhaust uptakes), casing_h
    (height of the engine casing below the funnel, 0 = none), casing_l (default length+1.5), casing_w
    (default width+4).  Recipes: bulker = funnel_ship() on the superstructure's "funnel" socket;
    300 m container ship = funnel_ship(height=11, length=8, width=6, casing_h=20) on the hull's
    "funnel_aft" socket (top at deck+31, above 7 tiers of boxes).
    Sockets: top (centre of the funnel top), base (centre of the funnel proper's base = top of casing)."""
    H, ch = float(height), max(0.0, float(casing_h))
    m = b.buf()
    if ch > 0:
        cl = float(casing_l) if casing_l else length + 1.5
        cw = float(casing_w) if casing_w else width + 4.0
        m.box((cl, cw, ch), origin='b')
        m.box((cl + 0.8, cw + 0.8, 0.18), at=(0, 0, ch), origin='b')
        k = max(1, int(round(ch / 5.6)))
        for i in range(1, k):                                               # deck ledges every ~2 tiers
            m.box((cl + 0.6, cw + 0.6, 0.15), at=(0, 0, ch * i / k), origin='b')
        for sy in (1, -1):                                                  # ventilation louvres
            m.box((cl * 0.5, 0.1, min(2.2, ch * 0.3)), at=(0, sy * (cw / 2 + 0.02), ch - min(3.2, ch * 0.45)),
                  origin='b', mat="dark")
        m.box((0.1, cw * 0.4, min(2.2, ch * 0.3)), at=(-cl / 2 - 0.02, 0, ch - min(3.2, ch * 0.45)), origin='b',
              mat="dark")
    _funnel(m, H, float(length), float(width), at=(0, 0, ch + (0.18 if ch > 0 else 0.0)), pipes=int(pipes))
    b.commit("funnel", m)
    zb = ch + (0.18 if ch > 0 else 0.0)
    b.socket("top", at=(-0.12 * H, 0, zb + H))
    b.socket("base", at=(0, 0, zb))


# ----------------------------------------------------------------------------------------------
# P.HatchCover
# ----------------------------------------------------------------------------------------------
@part("HatchCover", show=[{}, dict(width=12.5, style='side_rolling', open=0.6),
                          dict(style='folding', open=0.8, cargo=0.9),
                          dict(length=12.6, width=12.4, style='pontoon', coaming=1.2)], tags=("marine",))
def hatch_cover(b, length=18, width=16, style='folding', coaming=1.5, open=0.0, cargo=0.0,
                max_half_breadth=None):
    """Cargo hatch: coaming (4 walls with stays) plus steel cover.
    style 'folding'      - 4 panels in two pairs that fold up towards the hatch ends (handysize/handymax
                           bulkers); `open` 0..1 folds them.
          'side_rolling' - 2 ridged panels that roll athwartships on cantilevered rails (panamax / capesize
                           bulkers); `open` 0..1 rolls them outboard.
          'pontoon'      - flat lift-away pontoon panels (container ships; containers stack on top); use
                           coaming=1.2.  `open` ignored.
    ORIGIN: centre of the hatch at deck level (bottom of coaming), long axis X.
    Extent: x +-(length/2+0.3), y +-(width/2+0.3), z 0 .. coaming + 0.5-0.8 (higher when folded open).
    CONSTRAINT for side_rolling: the rails and the fully open panels reach y = +-(width + 0.6), which must
    stay inside the ship's side: use width <= beam/2 - 1.6 (bulk_hatch_layout(style='side_rolling') does),
    or pass max_half_breadth to clip the rails and the panel travel.
    Parameters: length, width (clear opening), style, coaming (height), open, cargo (0 = empty hold shown
    as a dark floor at deck level; 0..1 = a 'cargo' heap inside the coaming, visible when the cover is
    open), max_half_breadth (side_rolling only: y limit for rails / open panels, e.g. beam/2 - 1).
    Sockets: top (centre of cover top; pontoon: container seat level), hold (centre of the opening at deck)."""
    Lh, Wh, ch = float(length), float(width), float(coaming)
    op = _clamp(float(open), 0.0, 1.0)
    m = b.buf()
    t = 0.3
    for sy in (1, -1):
        m.box((Lh + 2 * t, t, ch), at=(0, sy * (Wh / 2 + t / 2), 0), origin='b')
    for sx in (1, -1):
        m.box((t, Wh, ch), at=(sx * (Lh / 2 + t / 2), 0, 0), origin='b')
    m.box((Lh, Wh, 0.1), at=(0, 0, 0.02), origin='b', mat="dark")
    if cargo > 0:
        hcg = 0.15 + (ch - 0.55) * _clamp(float(cargo), 0.0, 1.0)
        m.box((Lh - 0.04, Wh - 0.04, hcg), at=(0, 0, 0.1), origin='b', mat="cargo")
        hk = min(0.45, 0.18 * Wh * tan(radians(20)), max(ch - 0.25 - hcg, 0.05))          # crown of the heap
        m.box((Lh - 0.04, Wh - 0.04, hk), at=(0, 0, 0.1 + hcg), origin='b', mat="cargo",
              taper=(max(1 - 0.7 * Wh / Lh, 0.2), 0.3))
    # stays
    nx = max(2, int(round(Lh / 3.0)))
    for i in range(nx + 1):
        x = -Lh / 2 + Lh * i / nx
        for sy in (1, -1):
            m.box((0.15, 0.5, ch * 0.85), at=(x, sy * (Wh / 2 + t + 0.2), 0), origin='b', taper=(1, 0.35))
    ny = max(2, int(round(Wh / 3.0)))
    for i in range(1, ny):
        y = -Wh / 2 + Wh * i / ny
        for sx in (1, -1):
            m.box((0.5, 0.15, ch * 0.85), at=(sx * (Lh / 2 + t + 0.2), y, 0), origin='b', taper=(0.35, 1))
    c = b.buf()
    if style == 'folding':
        hc = 0.5
        p = (Lh + 2 * t) / 4
        th = radians(82) * op
        for sx in (1, -1):
            A = Vector((sx * (Lh / 2 + t), 0, ch + hc / 2))
            P1 = A + Vector((-sx * p * cos(th), 0, p * sin(th)))
            dz = hc / 2 * min(1.0, op * 3.0)          # trailing edge rolls on the coaming top when folded
            P2 = Vector((P1.x - sx * max(p * p - (p * sin(th) + dz) ** 2, 0.02 * p * p) ** 0.5, 0, A.z - dz))
            if op > 0.02:
                for sy in (1, -1):                                         # trailing-edge wheel blocks
                    c.box((0.5, 0.3, 0.3), at=(P2.x, sy * (Wh / 2 + t + 0.1), ch), origin='b', mat="metal")
            g = 0.04
            d1 = (P1 - A).normalized() * g
            d2 = (P2 - P1).normalized() * g
            c.beam(A + d1, P1 - d1, Wh + 2 * t + 0.3, hc)
            c.beam(P1 + d2, P2 - d2, Wh + 2 * t + 0.3, hc)
            # stiffening ridge on each panel
            for a0, a1 in ((A, P1), (P1, P2)):
                dn = (a1 - a0).normalized()
                up = Vector((0, 1, 0)).cross(dn) * (-sx)
                if up.z < 0 and op < 0.05:
                    up = -up
                mid = (a0 + a1) / 2 + up * (hc / 2 + 0.06)
                c.beam(mid - dn * 0.25, mid + dn * 0.25, Wh * 0.9, 0.12)
            c.ram(A + Vector((-sx * 0.2, Wh / 2 + t + 0.35, -hc)), A.lerp(P1, 0.45) + Vector((0, Wh / 2 + t + 0.35, 0)),
                  0.12)
            c.ram(A + Vector((-sx * 0.2, -(Wh / 2 + t + 0.35), -hc)), A.lerp(P1, 0.45) + Vector((0, -(Wh / 2 + t + 0.35), 0)),
                  0.12)
        ztop = ch + hc
    elif style == 'side_rolling':
        hw = Wh / 2 + t + 0.1
        prof = [(0, 0), (hw, 0), (hw, 0.45), (hw * 0.5, 0.68), (0, 0.8)]
        reach = Wh + 0.6
        if max_half_breadth:
            reach = _clamp(float(max_half_breadth), hw + 0.3, reach)
        sh = op * (reach - 0.4 - hw)
        for sy in (1, -1):
            c.extrude([(sy * (u + sh), v) for u, v in prof], Lh + 2 * t + 0.2, plane='YZ', at=(0, 0, ch))
            for k in (-0.25, 0.25):                                        # panel joint ribs
                c.extrude([(sy * (u + sh), v + 0.08) for u, v in prof[1:]] + [(sy * sh, 0.6)], 0.3, plane='YZ',
                          at=(k * Lh, 0, ch))
        # rails
        for sx in (1, -1):
            x = sx * (Lh / 2 + t + 0.25)
            m.box((0.3, 2 * reach, 0.3), at=(x, 0, ch - 0.3), origin='b', mat="metal")
            for sy in (1, -1):
                m.box((0.25, 0.25, ch - 0.3), at=(x, sy * (reach - 0.2), 0), origin='b', mat="metal")
                if reach - hw > 3.0:
                    m.box((0.25, 0.25, ch - 0.3), at=(x, sy * (hw + reach) / 2, 0), origin='b', mat="metal")
        ztop = ch + 0.8
    elif style == 'pontoon':
        hc = 0.6
        npan = max(1, int(round((Wh + 2 * t) / 10.0)))
        pw = (Wh + 2 * t + 0.2) / npan
        for i in range(npan):
            y = (i - (npan - 1) / 2) * pw
            c.box((Lh + 2 * t + 0.2, pw - 0.1, hc), at=(0, y, ch), origin='b')
            for sx in (1, -1):
                c.box((0.5, pw * 0.5, 0.1), at=(sx * (Lh / 2 - 0.6), y, ch + hc), origin='b', mat="metal")
        ztop = ch + hc
    else:
        raise ValueError("style must be 'folding', 'side_rolling' or 'pontoon'")
    b.commit("coaming", m)
    b.commit("cover", c)
    b.socket("top", at=(0, 0, ztop))
    b.socket("hold", at=(0, 0, 0))


# ----------------------------------------------------------------------------------------------
# P.Crane.Deck
# ----------------------------------------------------------------------------------------------
@part("Crane.Deck", show=[{}, dict(luff=55, slew=60), dict(reach=30, height=16, luff=40)], tags=("marine",))
def crane_deck(b, reach=24, height=12, luff=5.0, slew=0.0, hook_drop=None):
    """Ship's pedestal cargo crane (geared bulker, 30-40 t): cylindrical pedestal, slewing house with
    operator cab and top sheave frame, luffing tapered box jib, luffing + hoist ropes, hook block.
    ORIGIN: centre of the pedestal base (on deck); the jib points +X at slew=0.
    Extent: pedestal r 1.5; jib length = reach - 2.2 from a pivot 2.2 m forward of the slew axis (so a level
    jib reaches `reach` from the slew axis);
    z 0 .. height + 6.5 (more when luffed up).
    Parameters: reach, height (pedestal height = slew ring level), luff (deg, 0 = level/stowed, up to ~78),
    slew (deg about Z), hook_drop (m below the jib head; default: half way down to the base).
    Objects: pedestal (fixed) / slew pivot -> house, ropes / jib pivot -> jib.
    Sockets: slew (top of pedestal), jib_pivot, jib_tip, hook, jib_rest (underside of the jib 3 m inboard
    of its tip: stand a P.Crane.JibRest(height = this socket's z above the deck) under it for a stowed jib)."""
    R, H = float(reach), float(height)
    la = radians(_clamp(float(luff), 0.0, 80.0))
    m = b.buf()
    m.lathe([(1.5, 0.0), (1.3, H - 0.6), (1.75, H - 0.5), (1.75, H)], axis='Z', segs=14)
    m.box((3.6, 3.6, 0.25), at=(0, 0, 0), origin='b')
    b.commit("pedestal", m)
    piv = b.empty("slew", at=(0, 0, H), rot=(0, 0, slew))
    h = b.buf()
    h.box((4.2, 3.6, 4.4), at=(-0.5, 0, 0.1), origin='b', taper=(0.85, 0.9))
    h.box((2.6, 2.6, 1.0), at=(-1.2, 0, 4.5), origin='b', taper=(0.7, 0.8))
    # top sheave A-frame
    for sy in (1, -1):
        h.beam((-1.8, sy * 1.0, 4.4), (-0.6, sy * 0.5, 6.4), 0.3)
        h.beam((0.6, sy * 1.0, 4.4), (-0.6, sy * 0.5, 6.4), 0.25)
    h.cyl(0.4, 1.3, axis='Y', at=(-0.6, 0, 6.4), segs=10, mat="metal")
    # cab on the left front
    h.box((1.9, 1.5, 2.1), at=(1.6, 1.55, 2.0), origin='b')
    h.box((0.08, 1.3, 1.2), at=(2.57, 1.55, 2.7), origin='b', mat="glass")
    h.box((1.5, 0.08, 1.0), at=(1.7, 2.32, 2.85), origin='b', mat="glass")
    h.box((1.5, 0.08, 1.0), at=(1.7, 0.78, 2.85), origin='b', mat="glass")
    h.box((0.08, 1.6, 2.0), at=(-0.5 - 2.1 * 0.93 - 0.04, 0, 1.0), rot=(0, -4, 0), origin='b', mat="dark")   # louvre door
    # jib foot brackets
    for sy in (1, -1):
        h.box((1.4, 0.3, 1.4), at=(1.9, sy * 1.25, 0.1), origin='b', taper=(0.5, 1))
    b.commit("house", h, parent=piv)
    jp = (2.2, 0.0, 1.1)
    J = max(R - 2.2, 4.0)
    jpiv = b.empty("jib_pivot", at=jp, rot=(0, -degrees(la), 0), parent=piv)
    j = b.buf()
    secs = []
    for f, w, hh in ((0.0, 2.2, 0.9), (0.12, 2.2, 1.7), (0.55, 1.8, 1.5), (1.0, 1.1, 0.7)):
        x = f * J
        secs.append([(x, -w / 2, -hh * 0.45), (x, w / 2, -hh * 0.45), (x, w / 2, hh * 0.55), (x, -w / 2, hh * 0.55)])
    j.loft(secs)
    j.cyl(0.45, 1.5, axis='Y', at=(J - 0.2, 0, 0.1), segs=10, mat="metal")
    j.cyl(0.35, 2.5, axis='Y', at=(0, 0, 0), segs=10, mat="metal")
    b.commit("jib", j, parent=jpiv)
    # ropes + hook, in slew space
    tip = Vector(jp) + Vector((J * cos(la), 0, J * sin(la)))
    tip_abs = H + tip.z
    drop = float(hook_drop) if hook_drop is not None else max(2.5, 0.5 * tip_abs)
    r = b.buf()
    for sy in (1, -1):
        r.tube((-0.6, sy * 0.45, 6.4), tip + Vector((-0.3, sy * 0.45, 0.35)), 0.06, mat="dark", segs=5)
    hook = tip + Vector((-0.1, 0, -drop))
    r.tube(tip + Vector((-0.1, 0, -0.2)), hook + Vector((0, 0, 0.9)), 0.07, mat="dark", segs=5)
    r.box((0.5, 0.7, 0.9), at=hook + Vector((0, 0, 0.5)), mat="accent", taper=(0.7, 0.7))
    r.box((0.2, 0.2, 0.5), at=hook + Vector((0, 0, -0.15)), mat="metal")
    b.commit("ropes", r, parent=piv)
    b.socket("slew", at=(0, 0, H))
    b.socket("jib_pivot", at=jp, parent=piv)
    b.socket("jib_tip", at=tuple(tip), parent=piv)
    b.socket("hook", at=tuple(hook + Vector((0, 0, -0.4))), parent=piv)
    dr = max(J - 3.0, 1.0)
    hr = 0.7 + (1.5 - 0.7) * min(1.0, (J - dr) / (0.45 * J))                 # jib section depth there
    b.socket("jib_rest", at=(jp[0] + dr * cos(la) + 0.45 * hr * sin(la), 0, jp[2] + dr * sin(la) - 0.45 * hr * cos(la)),
             parent=piv)


@part("Crane.JibRest", show=[{}], tags=("marine",))
def crane_jib_rest(b, height=14.4):
    """Jib rest (boom crutch) for a stowed P.Crane.Deck jib: tapered post with a U cradle on top.
    ORIGIN: base centre on deck; the cradle axis (jib direction) is X.  Extent: 1.2 x 2.8 x height+0.6.
    Parameter: height (deck to cradle seat; = z of the crane's jib_rest socket above the deck: 14.4 for the
    default crane at luff=5).  Sockets: top (cradle seat)."""
    H = float(height)
    m = b.buf()
    m.box((1.2, 1.2, 0.2), origin='b')
    m.box((0.8, 0.8, H - 0.5), at=(0, 0, 0.2), origin='b', taper=(0.6, 0.6))
    m.box((0.7, 2.8, 0.3), at=(0, 0, H - 0.3), origin='b')
    for sy in (1, -1):
        m.box((0.5, 0.25, 0.6), at=(0, sy * 1.27, H), origin='b', taper=(0.6, 1))
        m.beam((0, sy * 0.3, H - 2.0), (0, sy * 1.2, H - 0.3), 0.15, up=(1, 0, 0))
    b.commit("rest", m)
    b.socket("top", at=(0, 0, H))


# ----------------------------------------------------------------------------------------------
# small deck outfit
# ----------------------------------------------------------------------------------------------
@part("Mast.Ship", show=[{}], tags=("marine",))
def mast_ship(b, height=12.0):
    """Foremast: tapered pole with crosstree, light platforms, masthead + anchor lights and two back stays.
    ORIGIN: base centre (stand it on the forecastle deck); front = +X.  Extent: x -0.35*height .. 0.9,
    y +-2.2, z 0 .. height + 0.5.  Parameter: height.  Sockets: top."""
    H = float(height)
    m = b.buf()
    m.tube((0, 0, 0), (0, 0, H), 0.38, r2=0.16, mat="body", segs=8)
    m.box((1.2, 1.2, 0.3), at=(0, 0, 0), origin='b')
    m.box((1.4, 1.6, 0.1), at=(0.2, 0, 0.55 * H), origin='b')
    m.box((0.2, 4.4, 0.2), at=(0, 0, 0.78 * H), origin='b')
    m.box((0.35, 0.35, 0.4), at=(0.45, 0, 0.55 * H + 0.1), origin='b', mat="accent")
    m.box((0.3, 0.3, 0.4), at=(0, 0, H), origin='b', mat="accent")
    for sy in (1, -1):
        m.box((0.25, 0.25, 0.3), at=(0, sy * 2.0, 0.78 * H + 0.2), origin='b', mat="accent")
        m.tube((-0.35 * H, sy * 1.6, 0), (0, sy * 0.1, 0.72 * H), 0.07, mat="metal", segs=5)
    b.commit("mast", m)
    b.light("deck", "flood", at=(-0.5, 0, 0.78 * H), pitch=-50, yaw=180)       # work light over the foredeck
    b.socket("top", at=(0, 0, H))


@part("Bollard", tags=("marine",))
def bollard(b):
    """Double bitt mooring bollard.  ORIGIN: centre of base plate (deck / quay level), posts along X.
    Extent: 1.7 x 0.6 x 0.85 m.  Sockets: none."""
    m = b.buf()
    m.box((1.7, 0.6, 0.1), origin='b', mat="dark")
    for sx in (1, -1):
        m.lathe([(0.2, 0.1), (0.2, 0.68), (0.28, 0.7), (0.28, 0.85)], axis='Z', at=(sx * 0.5, 0, 0), segs=8,
                mat="dark")
    b.commit("bitts", m)


def _winch(m, at=(0, 0, 0), drums=1, gypsy=False):
    t = MeshBuf()
    w = 1.5 * drums + 2.2
    t.box((2.2, w, 0.2), origin='b', mat="dark")
    y = -w / 2 + 0.4
    t.box((1.3, 1.0, 1.2), at=(0, y + 0.3, 0.2), origin='b')                       # motor / gearbox
    y += 1.0
    for i in range(drums):
        yc = y + 0.75
        t.lathe([(0.85, -0.65), (0.85, -0.55), (0.45, -0.55), (0.45, 0.55), (0.85, 0.55), (0.85, 0.65)],
                axis='Y', at=(0, yc, 1.05), segs=12, mat="metal")
        y += 1.5
    if gypsy:
        t.lathe([(0.5, -0.3), (0.75, -0.2), (0.55, 0.0), (0.75, 0.2), (0.5, 0.3)], axis='Y', at=(0, y + 0.1, 1.05),
                segs=10, mat="dark")
    else:
        t.lathe([(0.4, -0.3), (0.28, 0.0), (0.42, 0.3)], axis='Y', at=(0, y + 0.1, 1.05), segs=10, mat="metal")
    t.tube((0, -w / 2 + 0.6, 1.05), (0, w / 2 - 0.1, 1.05), 0.14, mat="metal", segs=6)
    for yy in (-w / 2 + 1.35, w / 2 - 0.75):
        t.box((0.9, 0.18, 1.1), at=(0, yy, 0.2), origin='b', taper=(0.5, 1))
    m.merge(t, at=at)
    return w


@part("Winch.Mooring", tags=("marine",))
def winch_mooring(b, drums=1):
    """Mooring winch: bed plate, motor/gearbox, rope drum(s) with flanges, warping head.  Shaft along Y.
    ORIGIN: centre of the bed plate at deck level.  Extent: 2.2 x (1.5*drums+2.2) x 1.9 m.
    Parameter: drums (1-3).  Sockets: none."""
    m = b.buf()
    _winch(m, drums=int(drums))
    b.commit("winch", m)


@part("Anchor.Windlass", tags=("marine",))
def anchor_windlass(b, chain=4.4):
    """Combined anchor windlass / mooring winch: drum, chain gypsy, chain stopper and a run of anchor chain
    leading forward (+X) to the hawse pipe.  Shaft along Y.  ORIGIN: centre of bed plate at deck level.
    Extent: x -1.1 .. chain+0.5, y +-1.85, z 0 .. 1.9.  The gypsy / chain / hawse are at y = +1.15:
    use it as is on the PORT side at (wx, hawse_y - 1.15, z) and mirrored
    (scale=(1,-1,1)) at (wx, -(hawse_y - 1.15), z) to starboard, with wx / hawse from P.Hull.Ship's
    "windlass" and "hawse_l" sockets and chain = hawse_l.x - wx.
    Parameter: chain (distance from the windlass shaft to the hawse pipe, 2.4-8 m).
    Sockets: hawse (where the chain goes down through the deck)."""
    ck = _clamp(float(chain), 2.4, 8.0)
    m = b.buf()
    w = _winch(m, drums=1, gypsy=True)
    yg = -w / 2 + 0.4 + 1.0 + 1.5 + 0.1
    m.box((ck - 0.9, 0.3, 0.22), at=(0.5 + (ck - 0.9) / 2, yg, 0.25), mat="dark")       # chain
    m.box((0.8, 0.9, 0.7), at=(_lerp(1.2, ck - 0.9, 0.6), yg, 0), origin='b')           # chain stopper
    m.cyl(0.5, 0.5, axis='Z', at=(ck, yg, 0.2), segs=8, mat="dark", r2=0.4)             # hawse pipe rim
    b.commit("windlass", m)
    b.socket("hawse", at=(ck, yg, 0))


@part("Lashing.Bridge", show=[{}, dict(width=30, tiers=2)], tags=("marine",))
def lashing_bridge(b, width=42.0, tiers=3, tier_h=2.6, row_pitch=2.47):
    """Container-ship lashing bridge: tall thin portal across the deck between two 40 ft bays; posts every
    two container rows, a walkway at every tier, end bracing.  ORIGIN: centre of the base on deck, spans Y.
    Extent: x +-0.5, y +-width/2, z 0 .. tiers*tier_h + 1.1.
    Parameters: width, tiers (container tiers it reaches; stands on deck so add the hatch height yourself),
    tier_h, row_pitch.  Sockets: top."""
    W, n = float(width), int(tiers)
    H = n * tier_h
    m = b.buf()
    k = max(2, int(round(W / (2 * row_pitch))))
    for i in range(k + 1):
        y = -W / 2 + 0.15 + (W - 0.3) * i / k
        for sx in (0.4, -0.4):
            m.box((0.18, 0.25, H + 1.0), at=(sx, y, 0), origin='b')
    for t in range(1, n + 1):
        m.box((1.0, W, 0.14), at=(0, 0, t * tier_h - 0.14), origin='b')
        for sx in (0.47, -0.47):
            m.box((0.06, W, 0.08), at=(sx, 0, t * tier_h + 1.0), origin='b', mat="accent")
    for i in range(k):
        y0 = -W / 2 + 0.15 + (W - 0.3) * i / k
        y1 = y0 + (W - 0.3) / k
        if i % 2 == 0:
            y0, y1 = y1, y0
        m.beam((0.4, y0, 0.1), (0.4, y1, tier_h - 0.2), 0.14, up=(1, 0, 0))
    b.commit("bridge", m)
    b.socket("top", at=(0, 0, H))


@part("ContainerStack.Bay", show=[{}, dict(rows=8, tiers=3, seed=3)], tags=("marine",))
def container_stack_bay(b, rows=16, tiers=6, length=40, row_pitch=2.47, seed=0, ragged=True):
    """LOW-POLY block of containers for one deck bay of a container ship (also usable for yard stacks seen
    from far): each row across is a column of 1-3 differently tinted solid segments split at tier joints,
    with ragged column heights, so the bay reads as stacked boxes without ~100 instanced containers
    (<= 36 tris per row instead of 36+ per box; a 300 m ship's full deck load is ~9 k tris).
    ORIGIN: centre of the bottom of the bay (boxes' long axis along X).  Place at (bay x, 0, bay z) from
    container_bay_layout().  Extent: x +-length_m/2 (40 ft = 12.19 m), y +-rows*row_pitch/2,
    z 0 .. tiers*2.59.
    Parameters: rows (across), tiers (max stack height), length (20 | 40 ft), row_pitch, seed (varies the
    tints / heights; use the bay index), ragged (False = every column full height).
    Sockets: top (centre, z = tiers * 2.591)."""
    n, t = int(rows), int(tiers)
    Lc = STD["CONT_L40"] if int(length) == 40 else STD["CONT_L20"]
    Hc, Wc = STD["CONT_H"], STD["CONT_W"]
    mats = ("body", "accent", "metal", "cargo", "dark", "glass")
    st = (int(seed) * 7919 + 12345) & 0x7fffffff

    def rnd():
        nonlocal st
        st = (st * 1103515245 + 12345) & 0x7fffffff
        return (st >> 8) / float(1 << 23)
    m = b.buf()
    for j in range(n):
        y = (j - (n - 1) / 2) * row_pitch
        h = t
        if ragged and t >= 3 and rnd() < 0.35:
            h = t - (1 if rnd() < 0.75 else 2)
        nseg = 1 if h < 2 else 2 if h < 4 else 3
        cuts = sorted({max(1, min(h - 1, int(1 + rnd() * (h - 1)))) for _ in range(nseg - 1)}) + [h]
        a, z0 = int(rnd() * 6), 0
        for k in cuts:
            m.box((Lc, Wc, (k - z0) * Hc), at=(0, y, z0 * Hc), origin='b', mat=mats[a])
            a, z0 = (a + 1 + int(rnd() * 4)) % 6, k
    b.commit("stack", m)
    b.socket("top", at=(0, 0, t * Hc))


@part("CellGuide.Bay", show=[{}], tags=("marine",))
def cellguide_bay(b, rows=16, tiers=4, row_pitch=2.47, length=40):
    """Open-top cell guide frame for one EMPTY 40 ft deck bay (hatchless / cell-guided container ship):
    vertical guide posts at both ends of every row, tie beams across the top and a diagonal at each side.
    ORIGIN: centre of the base of the bay (same placement as P.ContainerStack.Bay).
    Extent: x +-(box length/2 + 0.2), y +-(rows*row_pitch/2 + 0.1), z 0 .. tiers*2.6 + 0.2.
    Parameters: rows, tiers, row_pitch, length (20 | 40 ft).  Sockets: top."""
    n, t = int(rows), int(tiers)
    Lc = STD["CONT_L40"] if int(length) == 40 else STD["CONT_L20"]
    H = t * 2.6
    W = n * row_pitch
    m = b.buf()
    xe = Lc / 2 + 0.1
    for sx in (1, -1):
        for j in range(n + 1):
            y = -W / 2 + j * row_pitch
            m.box((0.2, 0.22, H), at=(sx * xe, y, 0), origin='b')
        m.box((0.25, W + 0.2, 0.2), at=(sx * xe, 0, H), origin='b')
    for sy in (1, -1):
        m.box((Lc + 0.4, 0.2, 0.2), at=(0, sy * W / 2, H), origin='b')
        m.beam((-xe, sy * W / 2, 0.2), (xe, sy * W / 2, H), 0.16, up=(0, 1, 0))
    b.commit("guides", m)
    b.socket("top", at=(0, 0, H))


# ----------------------------------------------------------------------------------------------
# P.Hull.Barge
# ----------------------------------------------------------------------------------------------
def barge_hold(length=60, beam=11, depth=4):
    """(x_centre, hold_length, hold_width, hold_depth, floor_z) of P.Hull.Barge(style='hopper')."""
    L, B, D = float(length), float(beam), float(depth)
    rb = min(1.7 * D + 1.0, 0.16 * L)
    rs = 0.55 * rb
    xa, xf = -L / 2 + rs + 1.6, L / 2 - rb - 1.0
    gw, ct, ch, ib = 0.7, 0.2, 1.1, 0.5
    return ((xa + xf) / 2, xf - xa - 2 * ct, B - 2 * gw - 2 * ct, D + ch - ib, ib)


@part("Hull.Barge", show=[{}, dict(style='deck'), dict(length=76.5, beam=11.4, depth=4, cargo=0.8)],
      tags=("marine",))
def hull_barge(b, length=60, beam=11, depth=4, style='hopper', cargo=0.0):
    """River / inland dumb barge: box midbody with raked swim bow (long rake) and raked stern (short),
    headlogs, rub rails and bollards.  style 'hopper' = open hold with coaming and side gunwales (US jumbo
    hopper 59.4x10.7, Europa II 76.5x11.4); 'deck' = flush flat deck (spud / deck cargo barge).
    ORIGIN: midships on the centreline at the bottom (z=0), bow +X.  Extent: x +-length/2, y +-beam/2,
    z 0 .. depth (+1.1 coaming for 'hopper').  Typical loaded draft ~0.7*depth, light ~0.5 m.
    Parameters: length, beam, depth, style, cargo (0..1 fill of the hopper with a 'cargo' heap; 0 = empty).
    Sockets: deck (midships at deck level), hold (centre of hold floor; 'hopper' only - hold size from
    barge_hold(length, beam, depth) = (x, L-9.9-ish, beam-1.8, depth+0.6, floor z 0.5)), waterline (loaded),
    bow / stern (deck level at the headlogs; push-knee / coupling points)."""
    L, B, D = float(length), float(beam), float(depth)
    rb = min(1.7 * D + 1.0, 0.16 * L)
    rs = 0.55 * rb
    hlb, hls = min(0.9, 0.3 * D), min(1.3, 0.4 * D)
    m = b.buf()
    if style == 'deck':
        prof = [(-L / 2, D), (-L / 2, D - hls), (-L / 2 + rs, 0), (L / 2 - rb, 0), (L / 2, D - hlb), (L / 2, D)]
        m.extrude(prof, B, plane='XZ')
        m.box((L - 0.5, B - 0.5, 0.04), at=(0, 0, D), origin='b', mat="metal")
        for sy in (1, -1):                                   # low kerb / bin wall footing
            m.box((L - rb - rs, 0.15, 0.3), at=((rs - rb) / 2, sy * (B / 2 - 0.08), D), origin='b')
    elif style == 'hopper':
        xc, hl, hw, hd, ib = barge_hold(L, B, D)
        gw, ct, ch = 0.7, 0.2, 1.1
        xa, xf = xc - hl / 2 - ct, xc + hl / 2 + ct
        m.extrude([(-L / 2, D), (-L / 2, D - hls), (-L / 2 + rs, 0), (xa, 0), (xa, D)], B, plane='XZ')
        m.extrude([(xf, 0), (L / 2 - rb, 0), (L / 2, D - hlb), (L / 2, D), (xf, D)], B, plane='XZ')
        yo, yi = B / 2 - gw, B / 2 - gw - ct
        u = [(-B / 2, 0), (B / 2, 0), (B / 2, D), (yo, D), (yo, D + ch), (yi, D + ch), (yi, ib), (-yi, ib),
             (-yi, D + ch), (-yo, D + ch), (-yo, D), (-B / 2, D)]
        m.extrude(u, xf - xa, plane='YZ', at=(xc, 0, 0))
        for x in (xa + ct / 2, xf - ct / 2):
            m.box((ct, 2 * yi, D + ch - ib), at=(x, 0, ib), origin='b')
        # coaming stiffeners
        k = max(3, int(round(hl / 4.0)))
        for i in range(k + 1):
            x = xa + (xf - xa) * i / k
            for sy in (1, -1):
                m.box((0.12, 0.3, ch), at=(x, sy * (yo + 0.15), D), origin='b', taper=(1, 0.3))
        if cargo > 0:
            hc = _clamp(float(cargo), 0.05, 1.2) * hd
            m.box((hl - 0.05, hw - 0.05, hc * 0.8), at=(xc, 0, ib), origin='b', mat="cargo")
            m.box((hl - 0.05, hw - 0.05, hc * 0.4), at=(xc, 0, ib + hc * 0.8), origin='b', mat="cargo",
                  taper=(1 - 1.2 * hw / hl, 0.22))
        b.socket("hold", at=(xc, 0, ib))
    else:
        raise ValueError("style must be 'hopper' or 'deck'")
    # rub rails along the sides + headlog plates
    for sy in (1, -1):
        m.box((L - rb * 0.3 - rs * 0.3, 0.12, 0.25), at=((rs - rb) * 0.15, sy * (B / 2 + 0.03), D - 0.35), origin='b',
              mat="dark")
    m.box((0.15, B, hlb), at=(L / 2 + 0.03, 0, D - hlb), origin='b', mat="dark")
    m.box((0.15, B, hls), at=(-L / 2 - 0.03, 0, D - hls), origin='b', mat="dark")
    b.commit("hull", m)
    bol = bollard()
    for x in (L / 2 - 1.6, -L / 2 + 1.4):
        for sy in (1, -1):
            b.add(bol, at=(x, sy * (B / 2 - 0.9), D), name=f"bollard.{'f' if x > 0 else 'a'}{'l' if sy > 0 else 'r'}")
    if style == 'deck':
        for sy in (1, -1):
            b.add(bol, at=(0, sy * (B / 2 - 0.6), D), name=f"bollard.m{'l' if sy > 0 else 'r'}")
    b.socket("deck", at=(0, 0, D))
    b.socket("waterline", at=(0, 0, 0.7 * D))
    b.socket("bow", at=(L / 2, 0, D))
    b.socket("stern", at=(-L / 2, 0, D))


# ----------------------------------------------------------------------------------------------
# P.Hull.Tug / P.Wheelhouse.Tug
# ----------------------------------------------------------------------------------------------
class _TugForm:
    def __init__(self, L, B, D, T):
        self.L, self.B, self.D, self.T = L, B, D, T

    def hb(self, t):
        if t > 0.55:
            s = (t - 0.55) / 0.45
            return self.B / 2 * max(1 - s ** 2.5, 0.0009) ** 0.5
        if t < 0.3:
            s = (0.3 - t) / 0.3
            return self.B / 2 * (1 - 0.3 * s ** 2.6) * (1.0 if t > 0.001 else 0.9)
        return self.B / 2

    def zd(self, t):
        f = max(0.0, (t - 0.52) / 0.48)             # flat deck under the house, sheer forward of it
        return self.D + 0.06 * self.L * f ** 2 + 0.25 * max(0.0, (0.2 - t) / 0.2) ** 2

    def zk(self, t):
        z = 0.0
        if t < 0.38:
            z = 0.8 * self.T * ((0.38 - t) / 0.38) ** 1.6
        if t > 0.8:
            z = 0.75 * self.T * ((t - 0.8) / 0.2) ** 2
        return z

    def half(self, t):
        x = -self.L / 2 + t * self.L
        hb, zd, zk = self.hb(t), self.zd(t), self.zk(t)
        zc = max(0.45 * self.T, zk + 0.35)
        sh = 0.55 if t > 0.5 else 0.8
        stem = max(0.0, (t - 0.85) / 0.15)
        xr = x
        return [(x - stem * 0.25 * self.T, 0.0, zk), (x - stem * 0.15 * self.T, hb * sh * 0.55, zk + 0.12),
                (x, hb * (sh + 0.12), zc), (x, hb, min(self.T + 0.3, zd - 0.5)), (xr, hb, zd)]


@part("Hull.Tug", show=[{}, dict(length=22, beam=8)], tags=("marine",))
def hull_tug(b, length=28, beam=10, depth=None, draft=None):
    """Harbour tug (ASD type) hull: beamy hard-chine hull with strong sheer forward, low freeboard aft,
    blunt rounded bow, bulwark all round, heavy rubber fendering (bow cylinder, gunwale strake, hanging
    tyres), skeg and two azimuth thrusters aft, tow bitts fore and aft.
    ORIGIN: midships on the centreline at the keel (z=0), bow +X.  Extent: x +-length/2 (+0.5 fender),
    y +-beam/2 (+0.3 fender), z 0 .. depth + 0.06*length + 1.2 at the bow.
    Parameters: length, beam, depth (keel to deck amidships/aft; default 0.157*length = 4.4 for 28 m),
    draft (default 0.118*length = 3.3).
    Sockets: wheelhouse (deck, 0.1*length forward of midships: seat of P.Wheelhouse.Tug - scale the house
    with the hull: wheelhouse_tug(length=0.32*L, width=0.6*B); it has a 0.5 m skirt below its origin that
    absorbs the deck sheer), deck (midships), waterline, tow_aft (aft deck towing point), bow_fender (push
    point at the stem)."""
    L, B = float(length), float(beam)
    D = float(depth) if depth else round(0.157 * L, 2)
    T = float(draft) if draft else round(0.118 * L, 2)
    F = _TugForm(L, B, D, T)
    ts = [0.0, 0.04, 0.12, 0.22, 0.32, 0.45, 0.58, 0.68, 0.77, 0.85, 0.9, 0.95, 0.98, 0.995, 1.0]
    m = b.buf()
    halves = [F.half(t) for t in ts]
    n = len(halves[0])
    rings = [h + [(p[0], -p[1], p[2]) for p in reversed(h[1:])] for h in halves]
    N = 2 * n - 1
    verts = [p for r in rings for p in r]
    fs, fd, fk = [], [], []
    for k in range(len(rings) - 1):
        a, c = k * N, (k + 1) * N
        for i in range(N):
            j = (i + 1) % N
            q = (a + i, a + j, c + j, c + i)
            lo = min(i, N - 1 - i)
            (fk if i == n - 1 else fd if lo <= 2 else fs).append(q)
    for k in (0, len(rings) - 1):
        for tri in tessellate_polygon([[Vector(p) for p in rings[k]]]):
            fs.append(tuple(k * N + i for i in tri))
    base = len(m.verts)
    m.raw(verts, fs, mat="body")
    for faces, mat in ((fd, "dark"), (fk, "metal")):
        for f in faces:
            m.faces.append((tuple(base + i for i in f), mat, False))
    # bulwark (tumbles home a little), higher at the bow
    st = []
    for t, h in zip(ts, halves):
        x, y, z = h[-1]
        bh = 0.95 + 0.25 * max(0.0, (t - 0.6) / 0.4)
        st.append(((x, y, z), (x - 0.0, max(y - 0.12, 0.0), z + bh)))
    _strip(m, st, thick=0.15)
    p0, p1 = st[0]
    m.beam((p0[0] + 0.08, p0[1], p0[2] + 0.48), (p0[0] + 0.08, -p0[1], p0[2] + 0.48), 0.95, 0.15, up=(1, 0, 0))
    # fenders
    f = b.buf()
    line = [(h[-1][0], h[-1][1] + 0.12, h[-1][2] - 0.1) for h in halves]
    line = [(line[0][0] - 0.15, 0.0, line[0][2])] + [(line[0][0] - 0.15, line[0][1] - 0.3, line[0][2])] + line[1:]
    f.pipe(line, 0.26, mat="dark", segs=4)
    # big bow fender: follows the top of the bulwark round the bow
    bowl = []
    xc0 = -L / 2 + 0.72 * L
    for (p0_, p1_), t in zip(st, ts):
        if t >= 0.8:
            dx, dy = p1_[0] - xc0, p1_[1]
            ln = (dx * dx + dy * dy) ** 0.5
            bowl.append((p1_[0] + 0.3 * dx / ln, p1_[1] + 0.3 * dy / ln, p1_[2] - 0.5))
    bowl.append((bowl[-1][0] + 0.05, 0.0, bowl[-1][2]))
    f.pipe(bowl, 0.42, mat="dark", segs=5)
    f.mirrored('Y')
    for t in (0.2, 0.33, 0.46, 0.59, 0.7):
        x = -L / 2 + t * L
        for sy in (1, -1):
            f.lathe([(0.25, -0.14), (0.55, -0.1), (0.55, 0.1), (0.25, 0.14)], axis='Y',
                    at=(x, sy * (F.hb(t) + 0.2), F.zd(t) - 0.75), segs=6, mat="dark")
    # skeg + thrusters
    m.extrude([(-0.05 * L, 0.0), (0.3 * L, 0.0), (0.3 * L, 0.3), (-0.28 * L, F.zk(0.22) + 0.3), (-0.22 * L, 0.0)],
              0.35, plane='XZ', mat="dark")
    kt = T / 3.3
    for sy in (1, -1):
        zt = F.zk(0.1)
        m.cyl(0.3 * kt, max(zt - 1.0 * kt, 0.3), axis='Z', at=(-0.4 * L, sy * 0.22 * B, (zt + 1.6 * kt) / 2), segs=6,
              mat="metal")
        m.lathe([(1.0 * kt, -0.45 * kt), (1.12 * kt, -0.3 * kt), (1.05 * kt, 0.45 * kt), (0.9 * kt, 0.45 * kt),
                 (0.92 * kt, -0.45 * kt)], axis='X', at=(-0.4 * L, sy * 0.22 * B, 1.15 * kt), segs=10, mat="metal",
                caps=False)
        m.cyl(0.25 * kt, 1.2 * kt, axis='X', at=(-0.4 * L, sy * 0.22 * B, 1.15 * kt), segs=6, mat="metal")
    # deck fittings: fore winch, tow bitts, aft H-bitt + tow hook
    zf = F.zd(0.83)
    m.box((1.8, 2.4, 1.1), at=(0.33 * L, 0, zf - 0.15), origin='b')
    m.cyl(0.6, 1.8, axis='Y', at=(0.33 * L + 0.2, 0, zf + 0.75), segs=8, mat="metal")
    for sy in (1, -1):
        m.cyl(0.18, 1.0, axis='Z', at=(0.42 * L, sy * 0.5, F.zd(0.92) + 0.3), segs=6, mat="dark")
        m.cyl(0.18, 1.1, axis='Z', at=(-0.2 * L, sy * 0.7, D + 0.55), segs=6, mat="dark")
    m.box((0.25, 2.2, 0.25), at=(-0.2 * L, 0, D + 0.8), mat="dark")
    m.box((0.25, 1.6, 0.2), at=(0.42 * L, 0, F.zd(0.92) + 0.6), mat="dark")
    m.box((1.6, 1.8, 0.5), at=(-0.34 * L, 0, D), origin='b', mat="dark")          # aft hatch / towing staple
    b.commit("hull", m)
    b.commit("fenders", f)
    b.socket("wheelhouse", at=(0.1 * L, 0, F.zd(0.6)))            # = depth + ~0.05
    b.socket("deck", at=(0, 0, D))
    b.socket("waterline", at=(0, 0, T))
    b.socket("tow_aft", at=(-0.2 * L, 0, D + 0.9))
    b.socket("bow_fender", at=(L / 2 + 0.5, 0, F.zd(1.0) + 0.6))


@part("Wheelhouse.Tug", show=[{}, dict(length=7, width=4.8)], tags=("marine",))
def wheelhouse_tug(b, length=9.0, width=6.0):
    """Tug superstructure: low deckhouse with chamfered front, raised wheelhouse with all-round glass and
    forward-raked front windows, overhanging roof, light mast with radar, twin funnels aft.
    ORIGIN: centre of the deckhouse base, front +X.  Extent: x +-length/2, y +-width/2, z -0.5 .. ~9.1 (the
    walls continue 0.5 m below the origin as a skirt so the house can sit on a sheered deck).
    Parameters: length, width (of the deckhouse; for P.Hull.Tug(length=L, beam=B) use length=0.32*L,
    width=0.6*B).  Sockets: top (wheelhouse roof centre)."""
    Ld, Wd = float(length), float(width)
    m = b.buf()
    g = b.buf()
    hd = 2.5
    c = min(1.2, Wd * 0.2)
    plan = [(-Ld / 2, -Wd / 2), (Ld / 2 - c, -Wd / 2), (Ld / 2, -Wd / 2 + c), (Ld / 2, Wd / 2 - c),
            (Ld / 2 - c, Wd / 2), (-Ld / 2, Wd / 2)]
    m.extrude(plan, hd + 0.5, plane='XY', center=False, at=(0, 0, -0.5))
    m.extrude([(x * 1.03 - 0.1, y * 1.06) for x, y in plan], 0.12, plane='XY', center=False, at=(0, 0, hd))
    for sy in (1, -1):
        g.box((Ld * 0.6, 0.06, 0.6), at=(0, sy * (Wd / 2 + 0.02), 1.5), origin='b', mat="glass")
    g.box((0.06, Wd - 2 * c - 0.4, 0.6), at=(Ld / 2 + 0.02, 0, 1.5), origin='b', mat="glass")
    # wheelhouse
    lw, ww, hw = min(3.8, Ld * 0.45), min(4.4, Wd * 0.72), 2.5
    xw = Ld * 0.16
    z0 = hd + 0.12

    def oct_(l, w, cc, dx=0.0):
        return [(dx - l / 2 + cc, -w / 2), (dx + l / 2 - cc, -w / 2), (dx + l / 2, -w / 2 + cc), (dx + l / 2, w / 2 - cc),
                (dx + l / 2 - cc, w / 2), (dx - l / 2 + cc, w / 2), (dx - l / 2, w / 2 - cc), (dx - l / 2, -w / 2 + cc)]
    lo = oct_(lw, ww, 0.7)
    r0 = [(x + xw, y, z0) for x, y in lo]
    r1 = [(x + xw, y, z0 + 1.1) for x, y in lo]
    up = oct_(lw + 0.5, ww + 0.3, 0.75, 0.1)
    r2 = [(x + xw, y, z0 + hw) for x, y in up]
    m.loft([r0, r1], caps=False)
    g.loft([r1, r2], mat="glass")
    m.raw(r0, [tuple(range(8))])
    for i in range(8):                                                     # window mullions
        a, c2 = Vector(r1[i]), Vector(r2[i])
        m.beam(a, c2, 0.16, 0.16)
    roof = oct_(lw + 1.3, ww + 1.0, 0.9, 0.15)
    m.extrude(roof, 0.2, plane='XY', center=False, at=(xw, 0, z0 + hw))
    zr = z0 + hw + 0.2
    # mast
    m.tube((xw - 0.6, 0, zr), (xw - 0.9, 0, zr + 3.6), 0.16, r2=0.09, mat="body", segs=6)
    m.box((0.12, 2.6, 0.12), at=(xw - 0.8, 0, zr + 2.5))
    m.box((0.9, 1.0, 0.08), at=(xw - 0.3, 0, zr + 1.4))
    m.box((0.18, 1.8, 0.2), at=(xw - 0.2, 0, zr + 1.62), rot=(0, 0, 20), mat="metal")
    m.box((0.25, 0.25, 0.3), at=(xw - 0.9, 0, zr + 3.6), mat="accent")
    for sy in (1, -1):
        m.box((0.5, 0.5, 0.5), at=(xw + 0.4, sy * (ww / 2 - 0.3), zr), origin='b', mat="accent")   # searchlights
        _funnel(m, 3.4, 1.5, 1.0, at=(-Ld * 0.3, sy * Wd * 0.27, hd + 0.12), pipes=1)
    m.box((1.4, 1.6, 0.9), at=(-Ld * 0.08, 0, hd + 0.12), origin='b')               # engine room skylight
    b.commit("house", m)
    b.commit("windows", g)
    b.light("search", "beam", at=(xw + 0.75, 0, zr + 0.3), pitch=-14)
    b.light("deck", "work", at=(xw - lw / 2 - 0.6, 0, zr), pitch=-45, yaw=180)
    b.socket("top", at=(xw, 0, zr))
