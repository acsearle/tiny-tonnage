"""Bulk-material handling parts: bucket wheel, belt conveyor, transfer chute, feed hopper, stockpile."""
from math import sin, cos, tan, pi, radians, sqrt, hypot
from mvk.core import part, STD, MeshBuf


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


# ----------------------------------------------------------------------------------------------
# bucket wheel
# ----------------------------------------------------------------------------------------------
def bucket_wheel_geom(d, buckets=10, width=None):
    """Key numbers of P.BucketWheel (shared with assemblies): dict(wb=bucket width, wr=ring body width,
    Rr=ring outer radius, tr=ring radial depth, s=bucket length, bh=bucket depth, rh=hub radius)."""
    R = d / 2.0
    wb = 0.15 * d if width is None else float(width)
    pitch = 2 * pi * R / buckets
    s = min(0.55 * pitch, 0.22 * d)
    bh = 0.5 * s
    return dict(wb=wb, wr=0.55 * wb, Rr=sqrt(R * R - (0.5 * s) ** 2) - bh, tr=_clamp(0.05 * d, 0.25, 0.8), s=s, bh=bh,
                rh=0.085 * d)


@part("BucketWheel", show=[{}, dict(d=6.0, buckets=8), dict(d=18.0, buckets=16)])
def bucket_wheel(b, d=12.0, buckets=10, width=None, shaft=None, open_side=True):
    """Bucket wheel of a bucket-wheel excavator / reclaimer (cell-less type): ring body carried by a
    conical disc on the outer (+Y) side, hub and shaft, planetary gearbox + motor at the -Y end of the
    shaft, and open scoop buckets with toothed cutting lips set tangentially around the rim.  The -Y side
    of the ring is OPEN (open_side=True) so that a stationary ring chute on the boom can reach inside;
    open_side=False adds spokes there for a free-standing wheel.
    Cutting direction: the +X side of the wheel moves UP (buckets dig upwards at the face ahead of the
    boom and empty inwards near the top), i.e. the wheel turns from +X towards +Z.
    ORIGIN: wheel centre.  Axis along Y.
    Extent: radius d/2 over the cutting lips (x,z +-d/2), y -(shaft+0.14 d) .. +width/2.
    Params: d (diameter over the lips: 6 stockyard reclaimer, 12 compact BWE, 18-21 giant mine BWE),
      buckets (count), width (bucket width; None = 0.15 d), shaft (distance from the wheel centre plane to
      the gearbox face on -Y; None = 0.5 width + 0.1 d.  Lengthen it to pass the shaft through a boom head),
      open_side.
    Rig: joint wheel (pitch, + = the cutting direction); the gearbox stays put.
    Sockets: axis (origin), drive (gearbox centre on -Y), inner (on the shaft at the wheel's -Y face: where
      the boom head bearing sits), discharge (-Y side, upper rear quadrant inside the ring: where a side
      chute collects the material and slides it onto the boom belt), front (+X lip), bottom (lowest lip)."""
    R = d / 2.0
    g = bucket_wheel_geom(d, buckets, width)
    wb, wr, Rr, tr, s, bh, rh = g["wb"], g["wr"], g["Rr"], g["tr"], g["s"], g["bh"], g["rh"]
    sh = 0.5 * wb + 0.1 * d if shaft is None else float(shaft)
    segs = max(16, buckets) if d > 15 else max(20, 2 * buckets)
    m = b.buf()
    # ring body (hollow box ring)
    m.lathe([(Rr - tr, -wr / 2), (Rr, -wr / 2), (Rr, wr / 2), (Rr - tr, wr / 2), (Rr - tr, -wr / 2)], axis='Y',
            segs=segs, caps=False, mat=["body", "worn", "body", "worn"])     # ore slides over the rim and through the ring
    # conical disc on the outer side carries the ring
    m.lathe([(rh, wr * 0.15), (Rr - tr * 0.5, wr * 0.5), (Rr - tr * 0.5, wr * 0.5 - 0.08), (rh, wr * 0.15 - 0.12)],
            axis='Y', segs=segs, mat="trim")
    nsp = buckets if buckets <= 10 else buckets // 2
    for i in range(nsp):                                # radial stiffener ribs on the disc (outer face)
        a = 2 * pi * (i + 0.5) / nsp
        m.beam((rh * 0.9 * cos(a), wr * 0.2, rh * 0.9 * sin(a)),
               ((Rr - tr * 0.6) * cos(a), wr * 0.52, (Rr - tr * 0.6) * sin(a)), 0.02 * d, 0.025 * d, up=(0, 1, 0))
        if not open_side:
            m.beam((rh * 0.8 * cos(a), -wr * 0.25, rh * 0.8 * sin(a)),
                   ((Rr - tr * 0.5) * cos(a), -wr * 0.42, (Rr - tr * 0.5) * sin(a)), 0.035 * d, 0.02 * d,
                   up=(0, 1, 0))
    m.cyl(rh, wr * 0.9, axis='Y', at=(0, 0, 0), segs=12)
    m.tube((0, -sh, 0), (0, wr * 0.5, 0), 0.035 * d, mat="metal", segs=8)
    # gearbox + motor
    gr, gl = 0.11 * d, 0.14 * d
    g = b.buf()
    g.cyl(gr, gl, axis='Y', at=(0, -sh - gl / 2, 0), segs=12)
    g.cyl(gr * 1.12, gl * 0.2, axis='Y', at=(0, -sh - gl * 0.2, 0), mat="metal", segs=12)
    g.box((0.26 * d, gl * 0.75, 0.15 * d), at=(-0.13 * d, -sh - gl * 0.55, 0.0))
    g.cyl(0.045 * d, 0.2 * d, axis='X', at=(-0.33 * d, -sh - gl * 0.55, 0.0), mat="metal", segs=8)
    b.commit("gearbox", g)
    # bucket: open scoop, mouth (cutting lip) at +t, deep at the mouth and tapering to a shallow tail.  All of it goes through
    # the face, so none of it keeps its paint
    bk = MeshBuf()
    bk.extrude([(-0.5 * s, 0.0), (0.42 * s, 0.0), (0.5 * s, bh), (0.1 * s, bh * 0.92), (-0.3 * s, bh * 0.55),
                (-0.5 * s, bh * 0.25)], wb, plane='XZ', mat="worn")
    # the hollow: the front face (between corners 1, 2 and 7, 8 of the extrusion) becomes a rim with a cavity behind it
    bk.faces = [f for f in bk.faces if set(f[0]) != {1, 2, 7, 8}]
    cav = [(x * s, y * wb, z * bh) for x, z0, z1 in ((0.425, 0.06, 0.93), (-0.25, 0.06, 0.5))
           for x, y, z in ((x, -0.43, z0), (x, 0.43, z0), (x + 0.08 * (z1 - z0), 0.43, z1), (x + 0.08 * (z1 - z0), -0.43, z1))]
    n = len(bk.verts)
    bk.raw(cav, [], mat="worn")
    outer, mouth, back = (1, 7, 8, 2), range(n, n + 4), range(n + 4, n + 8)
    for a, c in ((outer, mouth), (mouth, back)):
        bk.faces += [((a[i], a[(i + 1) % 4], c[(i + 1) % 4], c[i]), "worn", False) for i in range(4)]
    bk.faces.append((tuple(back), "worn", False))
    bk.box((0.1 * s, wb * 1.04, 0.07 * bh), at=(0.49 * s, 0, bh * 1.0), mat="worn")
    for k in (-1, 0, 1):
        bk.box((0.16 * s, 0.11 * wb, 0.08 * bh), at=(0.58 * s, k * 0.4 * wb, bh * 1.0), mat="worn",
               taper=(0.4, 0.8))
    for i in range(buckets):
        ph = 2 * pi * i / buckets
        c, sn = cos(ph), sin(ph)
        nb = len(m.verts)
        for v in bk.verts:
            t, y, r = v.x, v.y, v.z + Rr - 0.03
            m.verts.append(type(v)((c * r - sn * t, y, sn * r + c * t)))
        for f, mat, sm in bk.faces:
            m.faces.append((tuple(nb + k for k in f), mat, sm))
    b.commit("wheel", m, parent=b.joint("wheel", "pitch", rate=30))
    b.socket("axis", at=(0, 0, 0))
    b.socket("drive", at=(0, -sh - gl / 2, 0))
    b.socket("inner", at=(0, -wr / 2, 0))
    b.socket("discharge", at=(-0.2 * d, -wr / 2, 0.22 * d))
    b.socket("front", at=(R, 0, 0))
    b.socket("bottom", at=(0, 0, -R))


# ----------------------------------------------------------------------------------------------
# belt conveyor
# ----------------------------------------------------------------------------------------------
def conveyor_geom(belt_w):
    """Key cross-section numbers of P.Conveyor for a belt width (shared with assemblies):
    dict(rp=pulley radius, ys=stringer centre y, depth=structure depth below belt top, edge_z=belt edge z)."""
    rp = _clamp(0.3 * belt_w, 0.25, 0.5)
    return dict(rp=rp, ys=belt_w / 2 + 0.18, depth=max(2 * rp, 0.6) + 0.12, edge_z=0.3 * belt_w * sin(radians(35)))


@part("Conveyor", show=[{}, dict(length=30, incline=12, load=True, height=1.2, walkway=True),
                        dict(length=12, belt_w=1.0, legs=False, covered=True)])
def conveyor(b, length=20.0, belt_w=1.4, incline=0.0, legs=True, covered=False, load=False, height=1.5,
             walkway=False, drive='right', drive_offset=0.0):
    """Troughed belt conveyor segment: stringers, 3-roll carry idler sets, return belt and idlers, head and
    tail pulleys, drive unit (motor + gearbox) at the head (-Y side by default), optional support bents down to
    the ground, optional half-round covers, optional material burden, optional side walkway on +Y.
    Material travels from the tail (origin) towards the head at +X.
    ORIGIN: on the conveyor centreline at the TOP SURFACE OF THE BELT directly above the tail pulley axle
      (the tail pulley centre projected up to the belt top).  The belt runs towards +X, rising at
      `incline` degrees.  `height` is the belt-top height above ground at the LOWER end: ground is at
      z = -height for incline >= 0, and at z = -(height + length*sin(-incline)) for a descending belt.
    Extent: x about -0.6 .. length*cos(incline)+0.6, y +-(belt_w/2+0.3) (drive to -(belt_w/2+1.1+drive_offset),
      walkway to +(belt_w/2+1.1)), z ground .. length*sin(incline)+0.25 belt_w.
    Params: length (tail pulley to head pulley centres, along the belt), belt_w, incline (degrees, + = rising
      towards the head), legs (support bents to the ground), covered, load (cargo burden on the belt),
      height (belt top above ground at the lower end), walkway, drive 'right' (-Y) | 'left' (+Y) | 'none',
      drive_offset (extra sideways stand-off of the drive unit, to clear a boom truss the belt runs in).
    Idler sets are 1.5 m apart up to 30 m and are thinned out on longer belts (triangle budget).
    Sockets: tail (origin), head (discharge point just past the head pulley at belt level), head_pulley
      (head pulley centre), mid (belt top at half length), ground (ground under the tail), drive (centre
      of the drive gearbox; not with drive='none')."""
    L, bw = float(length), float(belt_w)
    g = conveyor_geom(bw)
    rp, ys = g["rp"], g["ys"]
    th = 0.03
    a35 = radians(35)
    flat, wing = 0.4 * bw, 0.3 * bw
    ey, ez = flat / 2 + wing * cos(a35), wing * sin(a35)
    zr = -max(0.45, min(2 * rp, 0.6))                 # return strand level
    m = b.buf()

    def sec(x, k):          # belt cross-section, k = 0 flat .. 1 fully troughed
        y1 = bw / 2 + (ey - bw / 2) * k
        z1 = ez * k
        return [(x, -y1, z1), (x, -flat / 2, 0), (x, flat / 2, 0), (x, y1, z1),
                (x, y1, z1 - th), (x, flat / 2, -th), (x, -flat / 2, -th), (x, -y1, z1 - th)]
    tr = min(1.6, 0.15 * L)
    m.loft([sec(0, 0), sec(tr, 1), sec(L - tr, 1), sec(L, 0)], mat="dark")
    # pulleys
    for x in (0.0, L):
        m.cyl(rp, bw, axis='Y', at=(x, 0, -rp), mat="dark", segs=14)
        m.cyl(rp * 0.92, bw + 0.16, axis='Y', at=(x, 0, -rp), mat="metal", segs=14)
        m.tube((x, -ys - 0.12, -rp), (x, ys + 0.12, -rp), 0.07, mat="metal", segs=6)
        for s in (-1, 1):
            m.box((0.36, 0.16, 0.26), at=(x, s * ys, -rp), mat="body")
    # return strand
    xr = min(1.4, 0.12 * L)
    pts = [(rp * 0.2, 0, -2 * rp + th / 2), (xr, 0, zr), (L - xr, 0, zr), (L - rp * 0.2, 0, -2 * rp + th / 2)]
    for p, q in zip(pts[:-1], pts[1:]):
        m.beam(p, q, bw, th, mat="dark")
    # stringers
    sz = -0.24
    for s in (-1, 1):
        m.beam((-rp - 0.25, s * ys, sz), (L + rp + 0.25, s * ys, sz), 0.08, 0.24, mat="body")
    m.beam((-rp - 0.21, -ys, sz), (-rp - 0.21, ys, sz), 0.08, 0.24, mat="body", up=(1, 0, 0))
    # idler sets
    sp = max(1.5, L / 20.0)
    detail = L <= 40
    n = max(1, int((L - 2 * tr * 0.5) / sp))
    x0 = (L - (n - 1) * sp) / 2
    ro = 0.09
    for i in range(n):
        x = x0 + i * sp
        k = 1.0 if tr * 0.9 <= x <= L - tr * 0.9 else 0.6
        m.beam((x, -flat / 2, -th - ro / 2), (x, flat / 2, -th - ro / 2), ro, ro, mat="metal", up=(1, 0, 0))
        for s in (-1, 1):
            p1 = (x, s * (ey + 0.04), (ez * k) - th - ro / 2 + 0.02)
            m.beam((x, s * flat / 2, -th - ro / 2), p1, ro, ro, mat="metal", up=(1, 0, 0))
            if detail:
                m.beam((x, s * ys, sz + 0.1), (x, s * (ey + 0.06), ez * k - th), 0.06, 0.06, mat="body", up=(1, 0, 0))
        if i % 2 == 0 and xr < x < L - xr:
            m.beam((x, -ys, zr - 0.07), (x, ys, zr - 0.07), 0.08, 0.08, mat="metal", up=(1, 0, 0))
            if detail:
                for s in (-1, 1):
                    m.beam((x, s * ys, sz - 0.1), (x, s * ys, zr - 0.1), 0.06, 0.06, mat="body", up=(1, 0, 0))
    # drive unit at the head
    k = _clamp(bw / 1.4, 0.7, 1.5)
    if drive != 'none':
        sd = 1 if drive == 'left' else -1
        yd = sd * (ys + 0.1 + 0.3 * k + max(0.0, float(drive_offset)))
        m.box((0.8 * k, 0.55 * k, 0.7 * k), at=(L, yd, -rp), mat="body")
        m.cyl(0.24 * k, 0.9 * k, axis='X', at=(L - 0.85 * k, yd, -rp), mat="metal", segs=10)
        m.cyl(0.3 * k, 0.1, axis='X', at=(L - 0.42 * k, yd, -rp), mat="dark", segs=10)
        m.box((2.0 * k, 0.75 * k, 0.07), at=(L - 0.5 * k, yd, -rp - 0.38 * k), mat="metal")
        for xb in (L - 1.2 * k, L + 0.2 * k):          # bracket beams back to the stringer
            m.beam((xb, yd + sd * 0.3 * k, -rp - 0.4 * k), (xb, sd * ys, sz), 0.09, 0.09, up=(1, 0, 0))
        if drive_offset > 0.05:
            m.tube((L, sd * ys, -rp), (L, yd, -rp), 0.08, mat="metal", segs=6)
            m.beam((L - 0.5 * k, sd * ys, -rp - 0.4 * k), (L - 0.5 * k, yd, -rp - 0.4 * k), 0.12, 0.12, up=(1, 0, 0))
        b.socket("drive", at=(L * cos(radians(incline)) + rp * sin(radians(incline)), yd,
                              L * sin(radians(incline)) - rp * cos(radians(incline))))
    # head scraper / skirt plate at the tail loading zone
    for s in (-1, 1):
        m.box((min(2.4, 0.2 * L), 0.04, 0.3), at=(0.3 + min(2.4, 0.2 * L) / 2, s * (flat / 2 + wing * 0.55), ez * 0.55),
              origin='b', mat="body")
    if covered:
        c0, c1 = tr, L - tr
        rc = ys + 0.03
        m.lathe([(rc, c0), (rc, c1)], axis='X', at=(0, 0, sz + 0.12), segs=8, arc=180.0, mat="body")
        nrb = max(1, int(round((c1 - c0) / max(3.0, L / 12.0))))
        for i in range(nrb + 1):
            xx = c0 + (c1 - c0) * i / nrb
            m.lathe([(rc + 0.03, xx - 0.05), (rc + 0.03, xx + 0.05)], axis='X', at=(0, 0, sz + 0.12), segs=8,
                    arc=180.0, mat="metal")
    if load:
        def bsec(x, f):
            hgt = ez + 0.2 * bw * f
            return [(x, -ey * 0.9, ez * 0.9), (x, -flat / 2, 0.0), (x, flat / 2, 0.0), (x, ey * 0.9, ez * 0.9),
                    (x, flat * 0.45, ez * 0.9 + (hgt - ez * 0.9) * (0.75 if f else 0)), (x, 0, hgt if f else ez * 0.9),
                    (x, -flat * 0.45, ez * 0.9 + (hgt - ez * 0.9) * (0.75 if f else 0))]
        m.loft([bsec(tr * 0.6, 0), bsec(tr * 0.6 + 0.8, 1), bsec(L - tr, 1), bsec(L - 0.25, 0.5)], mat="cargo")
    if walkway:
        yw0, yw1 = ys + 0.08, ys + 0.9
        zw = sz - 0.12
        m.box((L, yw1 - yw0, 0.04), at=(L / 2, (yw0 + yw1) / 2, zw - 0.02), mat="metal")
        m.box((L, 0.05, 0.14), at=(L / 2, yw1, zw - 0.05), mat="metal")
        m.handrail([(0, yw0, zw), (0, yw1, zw), (L, yw1, zw), (L, yw0, zw)], post_every=max(2.5, L / 20.0))
        nb = max(1, int(round(L / max(3.0, L / 14.0))))
        for i in range(nb + 1):
            x = 0.1 + (L - 0.2) * i / nb
            m.beam((x, ys, sz - 0.1), (x, yw1, zw - 0.06), 0.06, 0.1, up=(1, 0, 0))
    th_r = radians(incline)
    ci, si = cos(th_r), sin(th_r)
    b.commit("conveyor", m, rot=(0, -incline, 0))

    def W(x, y, z):
        return (x * ci - z * si, y, x * si + z * ci)
    zg = -(float(height) + max(0.0, -L * si))
    if legs:
        lm = b.buf()
        nl = max(2, int(round(L / max(6.0, L / 12.0))) + 1)
        for i in range(nl):
            sx = 0.5 + (L - 1.0) * i / (nl - 1)
            px, _, pz = W(sx, 0, sz - 0.12)
            ln = pz - zg
            if ln < 0.25:
                continue
            t = _clamp(0.1 + 0.012 * ln, 0.1, 0.3)
            sp_ = 0.07 * ln
            for s in (-1, 1):
                lm.beam((px, s * ys, pz), (px, s * (ys + sp_), zg), t, t, up=(1, 0, 0))
                lm.box((t * 2.2, t * 2.2, 0.06), at=(px, s * (ys + sp_), zg), origin='b', mat="metal")
            lm.beam((px, -ys, pz - 0.05), (px, ys, pz - 0.05), t * 0.8, t * 0.8, up=(1, 0, 0))
            if ln > 2.4:
                nx = max(1, int(round(ln / 4.0)))
                for j in range(nx):
                    f0, f1 = 0.06 + 0.9 * j / nx, 0.06 + 0.9 * (j + 1) / nx
                    za, zb = pz - ln * f0, pz - ln * f1
                    ya, yb = ys + sp_ * f0, ys + sp_ * f1
                    lm.beam((px, -ya, za), (px, yb, zb), t * 0.5, t * 0.5, up=(1, 0, 0))
                    lm.beam((px, ya, za), (px, -yb, zb), t * 0.5, t * 0.5, up=(1, 0, 0))
                    lm.beam((px, -yb, zb), (px, yb, zb), t * 0.5, t * 0.5, up=(1, 0, 0))
        if lm.verts:
            b.commit("bents", lm)
    b.socket("tail", at=(0, 0, 0))
    b.socket("head", at=W(L + rp * 0.9, 0, 0), rot=(0, -incline, 0))
    b.socket("head_pulley", at=W(L, 0, -rp), rot=(0, -incline, 0))
    b.socket("mid", at=W(L / 2, 0, 0), rot=(0, -incline, 0))
    b.socket("ground", at=(0, 0, zg))


# ----------------------------------------------------------------------------------------------
# chute, hopper, stockpile
# ----------------------------------------------------------------------------------------------
def _ring(cx, hx, hy, z):
    return [(cx - hx, -hy, z), (cx + hx, -hy, z), (cx + hx, hy, z), (cx - hx, hy, z)]


def _hollow(m, outer, inner_inset, mat="body"):
    """Open-topped hollow shell: `outer` is a list of (cx, hx, hy, z) rings from top to bottom; walls are
    inner_inset thick.  Open at the top and at the bottom."""
    out = [_ring(*r) for r in outer]
    inn = [_ring(cx, hx - inner_inset, hy - inner_inset, z) for cx, hx, hy, z in reversed(outer)]
    m.loft(out + inn + [out[0]], caps=False, mat=mat)


@part("Chute.Transfer", show=[{}, dict(w=2.5, drop=5.0)])
def chute_transfer(b, w=2.1, drop=3.0):
    """Transfer chute between two conveyors: head hood that the delivering belt's head pulley pokes into
    (a dark recessed opening on -X; the hood is a closed solid, the pulley simply enters it), tapering
    hopper section, and a square outlet spout with rubber skirts that sits over the receiving belt (which
    may run in any direction below).
    ORIGIN: the inlet = the delivering conveyor's 'head' socket (discharge point at belt level).
    Extent: x -0.45 w .. +0.85 w, y +-(w/2+0.1), z -drop .. +0.75 w.
    Params: w (hood width = delivering belt width + 0.7, so the pulley bearings and stringers fit inside:
      2.1 for the default 1.4 m belt, 1.7 for 1.0 m, 2.5 for 1.8 m), drop (inlet down to the outlet = top of the receiving
      belt + ~0.3).
    Sockets: inlet (origin), outlet (centre of the spout mouth at z=-drop), top."""
    m = b.buf()
    cx = 0.2 * w
    hx0, hy0 = 0.65 * w, 0.5 * w
    zt, zb = 0.75 * w, -0.45 * w
    ho = 0.3 * w                                      # outlet half size
    zs = -drop + min(0.6, 0.25 * drop)
    zb = max(zb, zs + 0.3)
    # hood (closed solid) with a dark opening on the -X face
    m.loft([_ring(cx, hx0, hy0, zb), _ring(cx, hx0, hy0, zt - 0.3 * w), _ring(cx + 0.15 * w, hx0 - 0.15 * w, hy0, zt)])
    m.box((0.05, 2 * hy0 * 0.9, (zt - zb) * 0.66), at=(cx - hx0 - 0.01, 0, zb + (zt - zb) * 0.36), mat="dark")
    m.box((0.1, 2 * hy0 + 0.1, 0.1), at=(cx - hx0, 0, zb + (zt - zb) * 0.71), mat="body")       # lintel over the opening
    m.box((0.05, 0.7, 0.9), at=(cx + hx0 + 0.01, 0, zb + 0.6), mat="metal")           # inspection door
    # hopper section + spout
    m.loft([_ring(cx, hx0, hy0, zb), _ring(cx, ho, ho, zs)])
    m.loft([_ring(cx, ho, ho, zs), _ring(cx, ho, ho, -drop + 0.12)])
    m.loft([_ring(cx, ho + 0.03, ho + 0.03, -drop + 0.3), _ring(cx, ho + 0.05, ho + 0.05, -drop)], mat="dark")
    m.box((2 * hx0 + 0.1, 2 * hy0 + 0.1, 0.16 * w), at=(cx, 0, zb + 0.14 * w), mat="trim")
    # flanges / stiffeners
    for z, hx, hy in ((zb, hx0, hy0), (zs, ho, ho), (zt - 0.3 * w, hx0, hy0)):
        m.box((2 * hx + 0.14, 2 * hy + 0.14, 0.08), at=(cx, 0, z), mat="body")
    for s in (-1, 1):
        m.box((0.08, 0.06, zt - 0.3 * w - zb), at=(cx, s * (hy0 + 0.02), zb), origin='b')
    b.commit("chute", m)
    b.socket("inlet", at=(0, 0, 0))
    b.socket("outlet", at=(cx, 0, -drop))
    b.socket("top", at=(cx + 0.15 * w, 0, zt))


@part("Hopper.Feed", show=[{}, dict(size=8.0, height=6.5, outlet_z=2.4), dict(size=3.0, height=3.6, outlet_z=2.0,
                                                                              grizzly=False)])
def hopper_feed(b, size=5.0, height=4.8, outlet_z=2.2, grizzly=True):
    """Feed / dump hopper: open-topped plate hopper (vertical rim over an inverted pyramid) on a four-leg
    braced support frame, with a sloping grizzly (bar screen) over the mouth.  Trucks or loaders tip in
    from the -X side; oversize rolls off the grizzly towards +X; a feeder or conveyor tail goes
    underneath the outlet and leaves towards +X: the frame is braced on the -X and +-Y faces only and the
    +X face is left open below the hopper.  The defaults suit the kit's 5 m wide rock dump bodies and a
    P.Conveyor(height=1.9) tail at the 'feeder' socket (belt top 0.3 m under the outlet).
    ORIGIN: ground, centre of the hopper.
    Extent: x,y +-(size/2+0.1), z 0..height (grizzly to height + 0.12 size).
    Params: size (square mouth side), height (ground to rim), outlet_z (outlet mouth above ground),
      grizzly.
    Sockets: outlet (0, 0, outlet_z), feeder (0, 0, outlet_z - 0.3: put a conveyor's 'tail' here, it runs
      out towards +X), top (mouth centre at the rim), dump (-X rim edge, where a truck tips)."""
    S, H = float(size), float(height)
    h2 = S / 2
    rim = min(0.6, 0.15 * (H - outlet_z))
    ho = max(0.3, 0.13 * S)
    t = _clamp(0.03 * S, 0.08, 0.2)
    m = b.buf()
    _hollow(m, [(0, h2, h2, H), (0, h2, h2, H - rim), (0, ho, ho, outlet_z + 0.25), (0, ho, ho, outlet_z)], t * 0.6)
    m.loft([_ring(0, h2 + 0.06, h2 + 0.06, H - 0.1), _ring(0, h2 + 0.06, h2 + 0.06, H)], caps=False)
    for z in (H - rim,):
        for s in (-1, 1):
            m.box((S + 0.2, 0.12, 0.16), at=(0, s * h2, z))
            m.box((0.12, S + 0.2, 0.16), at=(s * h2, 0, z))
    # legs + bracing
    lx = h2 - t
    zl = H - rim
    zt_ = max(0.4, outlet_z * 0.55)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.beam((sx * lx, sy * lx, 0), (sx * lx, sy * lx, zl), 1.6 * t, 1.6 * t, up=(1, 0, 0))
            m.box((3 * t, 3 * t, 0.06), at=(sx * lx, sy * lx, 0), origin='b', mat="metal")
    for s in (-1, 1):
        m.beam((-lx, s * lx, zt_), (lx, s * lx, zt_), t, t)
        m.beam((-lx, s * lx, zt_), (0, s * lx, zl - 0.1), 0.8 * t, 0.8 * t)
        m.beam((lx, s * lx, zt_), (0, s * lx, zl - 0.1), 0.8 * t, 0.8 * t)
        if s < 0:                                       # -X face only: +X is the belt exit
            m.beam((s * lx, -lx, zt_), (s * lx, lx, zt_), t, t)
            m.beam((s * lx, -lx, zt_), (s * lx, 0, zl - 0.1), 0.8 * t, 0.8 * t)
            m.beam((s * lx, lx, zt_), (s * lx, 0, zl - 0.1), 0.8 * t, 0.8 * t)
        else:                                           # high tie on the exit side, above the belt
            zh = max(outlet_z + 0.9, zl - 0.25 * (zl - outlet_z))
            m.beam((s * lx, -lx, zh), (s * lx, lx, zh), t, t)
    # outlet flange
    m.box((2 * ho + 0.2, 2 * ho + 0.2, 0.08), at=(0, 0, outlet_z + 0.04), mat="metal")
    if grizzly:
        nbar = int(_clamp(round(S / 0.45), 5, 14))
        z0, z1 = H + 0.04, H + 0.12 * S
        for i in range(nbar):
            y = -h2 + S * (i + 0.5) / nbar
            m.beam((-h2, y, z1), (h2, y, z0), 0.07, 0.16, mat="metal")
        for f in (0.03, 0.5, 0.97):
            x = -h2 + S * f
            z = z1 + (z0 - z1) * f - 0.12
            m.beam((x, -h2, z), (x, h2, z), 0.12, 0.12, mat="metal", up=(1, 0, 0))
        for s in (-1, 1):        # side cheek plates closing the wedge under the grizzly
            m.raw([(-h2, s * h2, H), (h2, s * h2, H), (-h2, s * h2, z1 - 0.1), (-h2, s * (h2 - 0.06), H),
                   (h2, s * (h2 - 0.06), H), (-h2, s * (h2 - 0.06), z1 - 0.1)],
                  [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
        m.box((0.08, S, z1 - H - 0.1), at=(-h2, 0, H), origin='b')
    b.commit("hopper", m)
    b.socket("outlet", at=(0, 0, outlet_z))
    b.socket("feeder", at=(0, 0, outlet_z - 0.3))
    b.socket("top", at=(0, 0, H))
    b.socket("dump", at=(-h2, 0, H))


@part("Stockpile", show=[{}, dict(length=80.0, height=12.0), dict(length=12.0, height=5.0)], tags=("cargo",))
def stockpile(b, length=40.0, height=8.0, repose=37.0):
    """Bulk stockpile (ore / coal): long prismatic windrow with conical ends at the angle of repose and a
    slightly rounded crest.  Stacker-reclaimer yards, railheads, ports.  Material 'cargo'.
    ORIGIN: ground, centre of the pile; long axis along X.
    Extent: x +-length/2, y +-height/tan(repose), z 0..height.  If length < the base width the pile is a
      plain cone.
    Params: length (overall, toe to toe), height, repose (degrees).
    Sockets: crest_a (-X end of the ridge), crest_b (+X end of the ridge), top (ridge centre)."""
    H = float(height)
    Rb = H / tan(radians(repose))
    half = max(0.0, length / 2.0 - Rb)
    n = 9                                              # points per half circle
    def ring(r, z):
        pts = []
        for i in range(n):
            a = -pi / 2 + pi * i / (n - 1)
            pts.append((half + r * cos(a), r * sin(a), z))
        for i in range(n):
            a = pi / 2 + pi * i / (n - 1)
            pts.append((-half + r * cos(a), r * sin(a), z))
        return pts
    m = b.buf()
    m.loft([ring(Rb, 0.0), ring(Rb * 0.5, H * 0.5), ring(Rb * 0.14, H * 0.86), ring(Rb * 0.05, H * 0.97),
            ring(Rb * 0.015, H)], mat="cargo", smooth=True)
    b.commit("pile", m)
    b.socket("crest_a", at=(-half, 0, H))
    b.socket("crest_b", at=(half, 0, H))
    b.socket("top", at=(0, 0, H))
