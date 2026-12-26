"""Intermodal cargo containers: ISO dry / open-top / reefer boxes, a cheap 'Lite' box for ship stacks,
ISO tank container, flat rack.

All containers: ORIGIN = centre of the bottom face (x-centre, y=0, z=0), length along X, doors at the -X end
(the rear of a truck / trailer carrying it).  Envelope is exactly STD CONT_* (W 2.438, H 2.591 / 2.896 high-cube,
L 6.058 / 12.192 / 13.716).
"""
from math import hypot
from mvk.core import part, STD

_LEN = {20: STD["CONT_L20"], 40: STD["CONT_L40"], 45: STD["CONT_L45"]}
_W = STD["CONT_W"]
_CAST = (0.178, 0.162, 0.118)      # ISO corner casting (l, w, h)


def _env(length, high_cube):
    if length not in _LEN:
        raise ValueError("container length must be one of 20, 40, 45 (feet)")
    return _LEN[length], _W, (STD["CONT_H_HC"] if high_cube else STD["CONT_H"])


def _corrugated(m, p0, p1, z0, z1, out, depth=0.05, pitch=0.28, mat="body"):
    """Zig-zag (corrugated) open sheet from xy-point p0 to p1, spanning z0..z1.  Crests lie on the p0-p1
    line, troughs `depth` behind it (opposite to the outward xy direction `out`).  2 quads per pitch."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = hypot(dx, dy)
    n = max(2, int(round(L / pitch)))
    verts, faces = [], []
    for i in range(2 * n + 1):
        t = i / (2 * n)
        o = -depth if i % 2 else 0.0
        x, y = p0[0] + dx * t + out[0] * o, p0[1] + dy * t + out[1] * o
        verts += [(x, y, z0), (x, y, z1)]
    for i in range(2 * n):
        a = 2 * i
        faces.append((a, a + 2, a + 3, a + 1))
    m.raw(verts, faces, mat=mat)


def _castings(m, L, W, H, inset=0.0):
    """Eight ISO corner castings defining the exact envelope."""
    cl, cw, ch = _CAST
    for sx in (-1, 1):
        for sy in (-1, 1):
            for z in (ch / 2, H - ch / 2):
                m.box((cl, cw, ch), at=(sx * (L / 2 - cl / 2), sy * (W / 2 - cw / 2), z), mat="metal")
                if L > _LEN[40] + 0.5:      # 45 ft: extra castings at the 40 ft positions
                    m.box((cl, cw, ch), at=(sx * (_LEN[40] / 2 - cl / 2), sy * (W / 2 - cw / 2), z), mat="metal")


def _corner_sockets(b, L, W, H):
    """twist_* at the bottom corner-casting apertures, stack_* at the top ones, plus top / bottom centres."""
    ax, ay = L / 2 - 0.1015, W / 2 - 0.0895
    for nx, sx in (("f", 1), ("r", -1)):
        for ny, sy in (("l", 1), ("r", -1)):
            b.socket(f"twist_{nx}{ny}", at=(sx * ax, sy * ay, 0))
            b.socket(f"stack_{nx}{ny}", at=(sx * ax, sy * ay, H))
    if L > _LEN[40] + 0.5:        # 45 ft boxes are also handled at the 40 ft casting positions
        ax = _LEN[40] / 2 - 0.1015
        for nx, sx in (("f", 1), ("r", -1)):
            for ny, sy in (("l", 1), ("r", -1)):
                b.socket(f"twist40_{nx}{ny}", at=(sx * ax, sy * ay, 0))
                b.socket(f"stack40_{nx}{ny}", at=(sx * ax, sy * ay, H))
    b.socket("top", at=(0, 0, H))
    b.socket("front", at=(L / 2, 0, 0))
    b.socket("rear", at=(-L / 2, 0, 0))


@part("Container.ISO", show=[{}, dict(length=40, high_cube=True), dict(length=20, style="open_top"),
                             dict(length=40, high_cube=True, style="reefer")])
def container_iso(b, length=20, high_cube=False, style="dry"):
    """ISO shipping container.  length = 20 | 40 | 45 (feet), high_cube -> 2.896 m tall instead of 2.591,
    style 'dry' (corrugated walls, steel roof) | 'open_top' (no roof: top rails + roof bows, hollow) |
    'reefer' (smooth insulated walls, refrigeration unit on the +X end).
    ORIGIN: centre of bottom face.  EXTENT: x +-L/2 (6.058 / 12.192 / 13.716), y +-1.219, z 0..H.
    Recessed doors with 4 locking bars + handles on the -X end; fork pockets on 20 ft boxes; a 45 ft box has
    extra castings at the 40 ft positions.  ~490 tris for a 20 ft dry box.
    SOCKETS: top, front, rear, floor (cargo floor centre, z=0.175: drop a P.Load.Heap into an open_top),
    twist_fl/fr/rl/rr (bottom corner castings), stack_fl/fr/rl/rr (top castings); 45 ft only:
    twist40_* / stack40_* at the 40 ft casting positions."""
    if style not in ("dry", "open_top", "reefer"):
        raise ValueError("style must be 'dry', 'open_top' or 'reefer'")
    L, W, H = _env(length, high_cube)
    e = 0.012                    # rails / posts sit this far inside the casting envelope
    dep = 0.05                   # corrugation depth
    fl, rf, post = 0.17, 0.11, 0.17     # floor-frame depth, roof-rail depth, corner post size
    m = b.buf()
    hw, hl = W / 2 - e, L / 2 - e
    # bottom frame (side rails + cross members + floor) and corner posts
    m.box((2 * hl, 2 * hw, fl), at=(0, 0, 0.005), origin='b')
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((post, post, H - fl - 0.01), at=(sx * (hl - post / 2), sy * (hw - post / 2), fl), origin='b')
    _castings(m, L, W, H)
    ztop = H - 0.005
    if style == "open_top":
        # top side rails, front header, swinging door header, roof bows; thin liner walls so it is hollow
        for sy in (-1, 1):
            m.box((2 * hl, 0.09, rf), at=(0, sy * (hw - 0.045), ztop - rf), origin='b')
            m.box((2 * hl - 2 * post, 0.03, H - fl - rf), at=(0, sy * (hw - dep - 0.02), fl), origin='b')
        m.box((0.09, 2 * hw, rf), at=(hl - 0.045, 0, ztop - rf), origin='b')
        m.box((0.07, 2 * hw, 0.07), at=(-hl + 0.045, 0, ztop - 0.07), origin='b', mat="metal")
        m.box((0.03, 2 * hw - 2 * post, H - fl - rf), at=(hl - dep - 0.02, 0, fl), origin='b')
        nb = max(3, int(round(L / 1.1)))
        for i in range(1, nb):
            x = -hl + 2 * hl * i / nb
            m.box((0.05, 2 * hw - 0.1, 0.04), at=(x, 0, ztop - 0.04), origin='b', mat="metal")
    else:
        m.box((2 * hl, 2 * hw, rf), at=(0, 0, ztop - rf), origin='b')          # roof + top rails
        inset = 0.02 if style == "reefer" else dep + 0.008
        m.box((2 * hl - 2 * inset, 2 * hw - 2 * inset, H - fl - rf + 0.02), at=(0, 0, fl - 0.01), origin='b')
    z0, z1 = fl, ztop - rf
    if style != "reefer":
        for sy in (-1, 1):
            _corrugated(m, (-hl + post, sy * (hw - 0.004)), (hl - post, sy * (hw - 0.004)), z0, z1, (0, sy), dep)
        _corrugated(m, (hl - 0.004, -hw + post), (hl - 0.004, hw - post), z0, z1, (1, 0), dep)
    else:
        # refrigeration unit: framed machinery face with condenser grille, fan and control box
        x = hl
        m.box((0.03, 2 * hw - 2 * post, z1 - z0 - 0.1), at=(x - 0.02, 0, z0 + 0.05), origin='b', mat="metal")
        gh = (z1 - z0) * 0.42
        m.box((0.03, 2 * hw - 2 * post - 0.3, gh), at=(x - 0.012, 0, z1 - gh - 0.15), origin='b', mat="dark")
        m.cyl(0.33, 0.035, axis='X', at=(x - 0.008, 0.42, z1 - gh / 2 - 0.15), mat="metal", segs=10)
        m.box((0.04, 0.75, 0.6), at=(x - 0.01, -0.55, z0 + 0.3), origin='b', mat="body")
        m.box((0.04, 0.6, 0.4), at=(x - 0.01, 0.5, z0 + 0.3), origin='b', mat="dark")
    # doors (-X end): two leaves recessed inside the door frame, four locking bars, handle bands
    dw = hw - post
    for sy in (-1, 1):
        m.box((0.04, dw - 0.01, z1 - z0), at=(-hl + 0.07, sy * dw / 2, z0), origin='b')
        for fy in (0.3, 0.75):
            m.box((0.05, 0.05, z1 - z0 + 0.12), at=(-hl + 0.025, sy * dw * fy, z0 - 0.06), origin='b', mat="metal")
        m.box((0.035, dw * 0.62, 0.06), at=(-hl + 0.02, sy * dw * 0.52, 1.1), mat="metal")
    if length == 20:                                         # fork pockets through the bottom side rails
        for sx in (-1, 1):
            m.box((0.36, 2 * hw + 0.016, 0.11), at=(sx * 1.03, 0, 0.03), origin='b', mat="dark")
    b.commit("box", m)
    _corner_sockets(b, L, W, H)
    b.socket("floor", at=(0, 0, fl + 0.005))


@part("Container.ISO.Lite", show=[{}, dict(length=40, high_cube=True)])
def container_iso_lite(b, length=20, high_cube=False):
    """Ultra-cheap ISO container for ship / yard stacks: plain box with slightly proud end frames hinting
    the corner posts (36 tris).  Same envelope, origin (centre of bottom face) and sockets as P.Container.ISO.
    SOCKETS: top, front, rear, twist_*, stack_*."""
    L, W, H = _env(length, high_cube)
    m = b.buf()
    m.box((L - 0.02, W - 0.07, H - 0.06), at=(0, 0, 0.03), origin='b')
    for sx in (-1, 1):
        m.box((0.17, W, H), at=(sx * (L / 2 - 0.085), 0, 0), origin='b')
    b.commit("box", m)
    _corner_sockets(b, L, W, H)


@part("Container.Tank", show=[{}])
def container_tank(b, length=20):
    """ISO tank container: cylindrical pressure vessel (2.3 m dia, dished heads) in an open ISO frame with
    end diagonals, saddles, top manway + spill box and a short walkway, bottom outlet valve at the -X end.
    length = 20 | 40 | 45 (feet; 20 is the common one; longer ones get an intermediate frame hoop at mid length).
    ORIGIN: centre of bottom face.  EXTENT: x +-L/2, y +-1.219, z 0..2.591.
    SOCKETS: top, front, rear, twist_*, stack_* (as P.Container.ISO)."""
    L, W, H = _env(length, False)
    m = b.buf()
    e, p = 0.012, 0.15
    hw, hl = W / 2 - e, L / 2 - e
    r = 1.13
    zc = 0.16 + r + 0.03
    # vessel
    vl = L - 2 * 0.22
    cyl = vl / 2 - 0.38
    m.lathe([(0, -vl / 2), (r * 0.55, -vl / 2 + 0.07), (r * 0.9, -vl / 2 + 0.22), (r, -cyl), (r, cyl),
             (r * 0.9, vl / 2 - 0.22), (r * 0.55, vl / 2 - 0.07), (0, vl / 2)], axis='X', at=(0, 0, zc), segs=12, mat="white")
    # frame: posts, bottom + top side rails, end rails, end diagonals
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((p, p, H - 0.02), at=(sx * (hl - p / 2), sy * (hw - p / 2), 0.01), origin='b')
            m.beam((sx * (hl - p / 2), sy * (hw - p), 0.2), (sx * (hl - p / 2), sy * 0.15, zc - 0.1), 0.09, 0.09)
            m.beam((sx * (hl - p / 2), sy * (hw - p), H - 0.15), (sx * (hl - p / 2), sy * 0.15, zc + 0.1), 0.09, 0.09)
        m.box((p, 2 * hw, 0.16), at=(sx * (hl - p / 2), 0, 0.01), origin='b')
        m.box((p, 2 * hw, 0.1), at=(sx * (hl - p / 2), 0, H - 0.11), origin='b')
        m.cyl(0.42, 0.24, axis='X', at=(sx * (hl - p - 0.1), 0, zc), segs=8, mat="metal")   # end collar
    for sy in (-1, 1):
        m.box((2 * hl, 0.12, 0.16), at=(0, sy * (hw - 0.06), 0.01), origin='b')
        m.box((2 * hl, 0.09, 0.09), at=(0, sy * (hw - 0.045), H - 0.1), origin='b')
    if L > 8:                 # long tanks: intermediate frame hoop at mid length
        for sy in (-1, 1):
            m.box((0.12, 0.12, H - 0.2), at=(0, sy * (hw - 0.06), 0.1), origin='b')
            m.beam((0, sy * (hw - 0.12), H - 0.15), (0, sy * 0.5, zc + r - 0.02), 0.08, 0.08)
        m.box((0.12, 2 * hw, 0.12), at=(0, 0, 0.03), origin='b')
    _castings(m, L, W, H)
    # saddles
    ns = 2 if L < 8 else 4
    for i in range(ns):
        x = (-0.5 + (i + 0.5) / ns) * (vl - 0.6) if ns > 2 else (-1, 1)[i] * (vl / 2 - 1.2)
        m.box((0.2, 2 * hw, 0.3), at=(x, 0, 0.1), origin='b')
        m.box((0.2, 1.5, 0.35), at=(x, 0, 0.3), origin='b', taper=(1, 0.75))
    # top: manway, spill box, walkway
    zt = zc + r
    m.cyl(0.27, 0.14, axis='Z', at=(0, 0, zt), segs=10, mat="metal")
    m.box((1.1, 0.9, 0.09), at=(0, 0, zt - 0.06), origin='b', mat="metal")
    m.box((vl * 0.44, 0.45, 0.04), at=(vl * 0.22 + 0.5, 0.35, zt - 0.04), origin='b', mat="accent")
    m.box((vl * 0.44, 0.45, 0.04), at=(-vl * 0.22 - 0.5, 0.35, zt - 0.04), origin='b', mat="accent")
    # ladder (-X end, +Y side) and bottom outlet
    lx = -hl + 0.03
    for y in (0.55, 0.95):
        m.beam((lx, y, 0.15), (lx, y, H - 0.1), 0.04, 0.04, mat="accent")
    for i in range(6):
        z = 0.4 + i * 0.38
        m.beam((lx, 0.55, z), (lx, 0.95, z), 0.035, 0.035, mat="accent")
    m.tube((-vl / 2 + 0.45, 0, zc - r * 0.95), (-hl + 0.1, 0, 0.3), 0.07, segs=6)
    b.commit("tank", m)
    _corner_sockets(b, L, W, H)


@part("Container.FlatRack", show=[{}, dict(length=20)])
def container_flatrack(b, length=40):
    """ISO flat-rack container: deep girder base (0.62 m) with fork pockets and fixed end walls
    (corner posts + braced end panel), no sides or roof.  length = 20 | 40 | 45 (feet).
    ORIGIN: centre of bottom face.  EXTENT: x +-L/2, y +-1.219, z 0..2.591.
    SOCKETS: deck (cargo floor centre, z=0.62), top, front, rear, twist_*, stack_*."""
    L, W, H = _env(length, False)
    m = b.buf()
    e = 0.012
    hw, hl = W / 2 - e, L / 2 - e
    dk = 0.62
    for sy in (-1, 1):                                   # side girders
        m.box((2 * hl, 0.14, dk - 0.02), at=(0, sy * (hw - 0.07), 0.01), origin='b')
        for sx in (-1, 1):                               # fork pockets / gooseneck recess hint
            m.box((0.36, 0.03, 0.14), at=(sx * 1.03, sy * hw, 0.12), origin='b', mat="dark")
    m.box((2 * hl, 2 * hw - 0.2, 0.2), at=(0, 0, dk - 0.2), origin='b', mat="timber")      # timber deck
    nx = max(4, int(round(L / 1.2)))
    for i in range(nx + 1):                              # cross members
        x = -hl + 0.1 + (2 * hl - 0.2) * i / nx
        m.box((0.1, 2 * hw - 0.2, 0.3), at=(x, 0, dk - 0.5), origin='b')
    px, py = 0.25, 0.2
    for sx in (-1, 1):
        x = sx * (hl - px / 2)
        for sy in (-1, 1):
            m.box((px, py, H - 0.02), at=(x, sy * (hw - py / 2), 0.01), origin='b')
            m.beam((x, sy * (hw - py), dk), (x, sy * 0.1, H - 0.2), 0.08, 0.1)
        m.box((0.06, 2 * hw - 2 * py, (H - dk) * 0.55), at=(x, 0, dk), origin='b')
        m.box((px, 2 * hw, 0.15), at=(x, 0, H - 0.16), origin='b')
    _castings(m, L, W, H)
    b.commit("rack", m)
    _corner_sockets(b, L, W, H)
    b.socket("deck", at=(0, 0, dk))
