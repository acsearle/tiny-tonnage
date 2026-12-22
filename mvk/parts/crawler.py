"""Crawler (caterpillar) track units."""
from math import sin, cos, pi, hypot, ceil
from mvk.core import part


def _hull(pts):
    """Convex hull (monotone chain) of 2D points, counter-clockwise."""
    pts = sorted(set((round(x, 5), round(z, 5)) for x, z in pts))

    def cross(o, a, c):
        return (a[0] - o[0]) * (c[1] - o[1]) - (a[1] - o[1]) * (c[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 1e-9:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 1e-9:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def _circle(cx, cz, r, n=40):
    return [(cx + r * cos(2 * pi * i / n), cz + r * sin(2 * pi * i / n)) for i in range(n)]


def _resample(poly, n):
    """n points evenly spaced by arc length around a closed polygon (starting at the lowest-x bottom)."""
    seg = []
    per = 0.0
    for a, c in zip(poly, poly[1:] + poly[:1]):
        d = hypot(c[0] - a[0], c[1] - a[1])
        seg.append((a, c, d, per))
        per += d
    out = []
    k = 0
    for i in range(n):
        s = per * i / n
        while k < len(seg) - 1 and seg[k][3] + seg[k][2] < s:
            k += 1
        a, c, d, s0 = seg[k]
        t = 0.0 if d < 1e-9 else (s - s0) / d
        out.append((a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t))
    return out, per


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def crawler_layout(length, height, width, sprocket='rear', grouser=None, heavy=None):
    """Shared geometry numbers of a P.Track.Crawler (also used by the undercarriage assemblies).
    Returns dict: t (belt thickness = link band + shoe plate), ts (shoe plate), g (grouser height), e (= t + g,
    wheel-rim to ground distance), rr (bottom roller radius), frame_z0, frame_z1 (track frame bottom / top),
    frame_w (frame width in y), frame_x0, frame_x1, roll_x0, roll_x1, sprocket (x,z,r), idler (x,z,r),
    rear_idler (high only), heavy (bool), grouser (bool)."""
    H, L = height, length
    if sprocket not in ('rear', 'front', 'high'):
        raise ValueError("P.Track.Crawler: sprocket must be 'rear', 'front' or 'high'")
    hi = sprocket == 'high'
    if grouser is None:
        grouser = hi
    if heavy is None:
        heavy = (H >= 1.8)
    heavy = bool(heavy) and not hi
    if L < (2.4 if hi else 1.8) * H:
        raise ValueError("P.Track.Crawler: length must be >= %s x height" % ("2.4" if hi else "1.8"))
    t = _clamp(0.10 * H, 0.05, 0.30)
    g = _clamp(0.045 * H, 0.03, 0.10) if grouser else 0.0
    e = t + g
    d = dict(t=t, ts=0.42 * t, g=g, e=e, frame_w=0.56 * width, heavy=heavy, grouser=bool(grouser))
    if hi:
        rr = 0.09 * H
        ri = 0.24 * H
        rs = 0.26 * H
        zi = e + ri + 0.02 * H
        d["idler"] = (L / 2 - e - ri, zi, ri)
        d["rear_idler"] = (-L / 2 + e + ri, zi, ri)
        d["sprocket"] = (-0.20 * L, H - e - rs, rs)
        d["frame_z0"] = e + rr * 0.9
        d["frame_z1"] = max(d["frame_z0"] + 0.08 * H, H - e - 2 * rs - 0.01 * H)
        d["frame_x0"], d["frame_x1"] = d["rear_idler"][0], d["idler"][0]
        d["roll_x0"], d["roll_x1"] = d["rear_idler"][0] + ri * 0.95 + rr, d["idler"][0] - ri * 0.95 - rr
    else:
        rr = (0.11 if heavy else 0.15) * H
        lift = 0.035 * H
        rs = (H - 2 * e - lift) / 2
        ri = 0.96 * rs
        xs, xi = -L / 2 + e + rs, L / 2 - e - ri
        if sprocket == 'front':
            xs, xi = L / 2 - e - rs, -L / 2 + e + ri
        d["sprocket"] = (xs, e + lift + rs, rs)
        d["idler"] = (xi, H - e - ri, ri)                # top of idler level with top of sprocket
        d["frame_z0"], d["frame_z1"] = e + rr * 0.9, (0.80 if heavy else 0.69) * H
        sgn = 1 if xi > xs else -1
        d["frame_x0"], d["frame_x1"] = sorted((xs + sgn * rs * 0.55, xi - sgn * ri * 1.08))
        d["roll_x0"], d["roll_x1"] = sorted((xs + sgn * (rs * 0.80 + rr * 0.3), xi - sgn * (ri * 0.80 + rr * 0.3)))
    d["rr"] = rr
    return d


def _belt(m, P, W, t, ts, g):
    """Shoes (one closed box / saw-tooth grouser prism per pitch) plus a coarser continuous link band inside."""
    n = len(P)
    tl = t - ts
    e = t + g
    for a, c in zip(P, P[1:] + P[:1]):
        dx, dz = c[0] - a[0], c[1] - a[1]
        ln = hypot(dx, dz)
        tx, tz = dx / ln, dz / ln
        nx, nz = tz, -tx                                  # outward normal (path is counter-clockwise)
        gap = 0.07 * ln

        def q(u, v):
            return (a[0] + tx * u + nx * v, a[1] + tz * u + nz * v)
        if g > 0:
            prof = [q(gap, tl), q(ln - gap, tl), q(ln - gap, t), q(0.30 * ln, t), q(gap, e)]
        else:
            prof = [q(gap, tl), q(ln - gap, tl), q(ln - gap, t), q(gap, t)]
        m.extrude(prof[::-1], W, plane='XZ', mat="dark")
    # link band: every second path point, inner face + two edges (outer face is buried in the shoes)
    Q = P[::2] if n >= 24 else P
    k = len(Q)
    wb = 0.36 * W
    verts, faces = [], []
    for i in range(k):
        p0, p1, p2 = Q[i - 1], Q[i], Q[(i + 1) % k]
        ax, az = p1[0] - p0[0], p1[1] - p0[1]
        bx, bz = p2[0] - p1[0], p2[1] - p1[1]
        la, lb = hypot(ax, az), hypot(bx, bz)
        nx, nz = az / la + bz / lb, -(ax / la + bx / lb)
        ln = hypot(nx, nz)
        nx, nz = nx / ln, nz / ln
        o = tl + 0.5 * ts
        verts += [(p1[0], -wb / 2, p1[1]), (p1[0], wb / 2, p1[1]),
                  (p1[0] + nx * o, wb / 2, p1[1] + nz * o), (p1[0] + nx * o, -wb / 2, p1[1] + nz * o)]
    for i in range(k):
        a, c = 4 * i, 4 * ((i + 1) % k)
        faces += [(a, a + 1, c + 1, c), (a + 1, a + 2, c + 2, c + 1), (a + 3, a, c, c + 3)]
    m.raw(verts, faces, mat="dark")


@part("Track.Crawler", show=[{}, dict(length=9.5, height=2.2, width=1.6),
                             dict(length=4.4, height=1.45, width=0.61, sprocket='high')])
def track_crawler(b, length=4.5, height=0.95, width=0.6, sprocket='rear', pads=None, grouser=None, heavy=None):
    """ONE crawler track unit: track frame, toothed drive sprocket, idler(s), bottom rollers, carrier rollers and
    a closed belt of individual track shoes on a link band.  Symmetric about y=0, so the same unit serves left
    and right.
    ORIGIN: centre of the unit on the GROUND (z=0), running along X (sprocket at the rear, -X).
    Extent: x +-length/2, y +-width/2, z 0..height - EXACT overall size including shoes and grousers (the belt is
    fitted to the nominal box).
    Parameters:
      length, height, width (shoe width): 4.5 x 0.95 x 0.6 excavator (30 t), 9.5 x 2.2 x 1.6 mining shovel,
        14 x 3 x 3 bucket-wheel-excavator crawler, 4.4 x 1.45 x 0.61 dozer (with sprocket='high').
        length must be >= 1.8 x height (>= 2.4 x height for 'high'; 'high' looks best at 2.8-3.5 x), else
        ValueError.
      sprocket 'rear' | 'front' (flat oval layout, drive end named) | 'high' (elevated sprocket, triangular dozer
        layout with front and rear idlers).
      pads = number of shoes, a HINT: None -> pitch about 0.22 x height, at most 60 shoes; any value is raised to
        the minimum that keeps the pitch <= 0.9 x the smallest wheel radius (so the belt always wraps the wheels).
      grouser = raised saw-tooth grouser bar on each shoe (None: only for sprocket='high').
      heavy = rope-shovel / bucket-wheel-excavator style (None: height >= 1.8; ignored for 'high'): deep side
        frame, top run sliding on a rail instead of carrier rollers, many small bottom rollers, wide lugged
        drive tumbler.
    Sockets: mount (centre of the track frame, where a carbody leg / pivot shaft joins), frame_top (top centre
    of the track frame), top (0,0,height), sprocket, idler (wheel centres; plus rear_idler for 'high').
    Triangles: about 1100 for the three show configs, <= 1500 for extreme length/height ratios (10:1)."""
    H, L, W = height, length, width
    hi = sprocket == 'high'
    d = crawler_layout(L, H, W, sprocket, grouser, heavy)
    heavy = d["heavy"]
    t, g, e, rr = d["t"], d["g"], d["e"], d["rr"]
    xs, zs, rs = d["sprocket"]
    xi, zi, ri = d["idler"]
    z0, z1, wf = d["frame_z0"], d["frame_z1"], d["frame_w"]
    fx0, fx1 = d["frame_x0"], d["frame_x1"]

    # bottom rollers
    span = d["roll_x1"] - d["roll_x0"]
    nr = _clamp(int(round(span / (3.0 * rr))) + 1, 2, 10)
    roll_x = [d["roll_x0"] + span * i / (nr - 1) for i in range(nr)]

    # belt path = convex hull of the wheels (inner face of the link band)
    pts = _circle(xs, zs, rs) + _circle(xi, zi, ri)
    for x in roll_x:
        pts += _circle(x, e + rr, rr, 16)
    if hi:
        xq, zq, rq = d["rear_idler"]
        pts += _circle(xq, zq, rq)
    path = _hull(pts)
    per = _resample(path, 4)[1]
    rmin = min(rs, ri)
    nmin = int(ceil(per / (0.9 * rmin)))
    n = pads if pads else min(60, int(round(per / (0.22 * H))))
    n = max(int(n), nmin, 12)
    P, per = _resample(path, n)

    m = b.buf()
    _belt(m, P, W, t, d["ts"], g)
    # fit the belt exactly into the nominal length x height box (chords cut the wraps by a few cm)
    bx0 = min(v.x for v in m.verts); bx1 = max(v.x for v in m.verts)
    bz1 = max(v.z for v in m.verts)
    sx, sz, xc = L / (bx1 - bx0), H / bz1, (bx0 + bx1) / 2
    for v in m.verts:
        v.x = (v.x - xc) * sx
        v.z = max(0.0, v.z * sz)
    b.commit("shoes", m)

    m = b.buf()
    # drive sprocket (toothed disc; a wide lugged tumbler on heavy units) + final-drive hub
    nt = 7 if heavy else 9
    star = []
    for i in range(nt * 2):
        r = rs * (1.0 if i % 2 == 0 else (0.80 if heavy else 0.84))
        a = pi * i / nt
        star.append((xs + r * cos(a), zs + r * sin(a)))
    m.extrude(star, (0.50 if heavy else 0.22) * W, plane='XZ', mat="metal")
    m.cyl(rs * 0.62, 0.74 * W, axis='Y', at=(xs, 0, zs), segs=10)
    m.cyl(rs * 0.30, 0.82 * W, axis='Y', at=(xs, 0, zs), segs=6, mat="dark")
    # idler(s)
    idlers = [(xi, zi, ri)] + ([d["rear_idler"]] if hi else [])
    for (x, z, r) in idlers:
        m.cyl(r * 0.99, (0.46 if heavy else 0.28) * W, axis='Y', at=(x, 0, z), mat="metal", segs=12)
        m.cyl(r * 0.26, 0.66 * W, axis='Y', at=(x, 0, z), segs=6, mat="dark")
    # bottom rollers
    for x in roll_x:
        m.cyl(rr * 0.97, 0.44 * W, axis='Y', at=(x, 0, e + rr), mat="metal", segs=6)
    # track frame: box girder with a roof-sloped top
    fl = fx1 - fx0
    fc = (fx0 + fx1) / 2
    zr = z1 - 0.22 * (z1 - z0) * (0.4 if heavy else 1.0)
    sec = [(-wf / 2, z0), (wf / 2, z0), (wf / 2, zr), (wf * 0.22, z1), (-wf * 0.22, z1), (-wf / 2, zr)]
    if heavy:
        sec = [(-wf / 2, z0), (wf / 2, z0), (wf / 2, zr), (wf * 0.36, z1), (-wf * 0.36, z1), (-wf / 2, zr)]
    m.extrude(sec, fl, plane='YZ', at=(fc, 0, 0))
    if hi:
        xq, zq, rq = d["rear_idler"]
        # roller guards along the lower edge
        for sy in (-1, 1):
            m.box((fl * 0.80, 0.04 * W, z0 - e - rr * 0.3 + 0.02), at=(fc, sy * (wf / 2 + 0.02 * W), e + rr * 0.3),
                  origin='b')
        # idler yokes (front one carries the recoil-spring housing) reaching above the low roller frame
        for (x, z, r, s) in ((xi, zi, ri, -1), (xq, zq, rq, 1)):
            for sy in (-1, 1):
                m.beam((x + s * r * 1.5, sy * 0.24 * W, (z + z1) / 2), (x, sy * 0.24 * W, z), 0.06 * W, r * 0.6)
        m.box((xi - ri * 1.2 - (xs + rs * 1.25), 0.30 * W, 0.10 * H), at=((xi - ri * 1.2 + xs + rs * 1.25) / 2, 0, z1 - 0.01),
              origin='b')
        # final-drive pedestal below the sprocket
        m.extrude([(xs - rs * 0.6, z1 - 0.02), (xs + rs * 0.6, z1 - 0.02), (xs + rs * 0.42, zs), (xs - rs * 0.42, zs)],
                  0.5 * W, plane='XZ')
    else:
        sgn = 1 if xi > xs else -1
        # idler yoke plates and recoil spring housing
        for sy in (-1, 1):
            m.beam((xi - sgn * ri * 1.2, sy * 0.25 * W, zi), (xi, sy * 0.25 * W, zi), 0.06 * W, ri * 0.55,
                   up=(0, 0, 1))
        # roller guard plates low on the frame sides
        for sy in (-1, 1):
            m.box((span * 0.86, 0.04 * W, rr * 0.8), at=((d["roll_x0"] + d["roll_x1"]) / 2, sy * (wf / 2 + 0.02 * W),
                                                         e + rr * 0.75), origin='b')
        ztop = H - e                                      # underside of the (level) top run
        if heavy:
            # top run slides on a wear rail on the frame; side stiffener ribs on the deep frame
            m.box((fl * 0.94, 0.34 * W, ztop - z1 + 0.02), at=(fc, 0, z1 - 0.02), origin='b', mat="dark")
            nrib = _clamp(int(round(fl / (0.9 * H))), 2, 6)
            for i in range(nrib):
                x = fx0 + fl * (i + 0.5) / nrib
                m.box((0.06 * H, wf + 0.06 * W, (zr - z0) * 0.9), at=(x, 0, z0 + (zr - z0) * 0.05), origin='b')
        else:
            # carrier rollers on brackets
            rc = min(0.5 * (ztop - z1), 0.09 * H)
            zc = ztop - rc
            nc = 1 if fl < 3.2 * H else (2 if fl < 6 * H else 3)
            for i in range(nc):
                x = fx0 + fl * (i + 1) / (nc + 1) - sgn * 0.04 * fl
                m.cyl(rc, 0.40 * W, axis='Y', at=(x, 0, zc), mat="metal", segs=6)
                if zc - z1 > 0.01:
                    m.box((rc * 1.2, 0.16 * W, zc - z1 + 0.02), at=(x, 0, z1 - 0.02), origin='b')
    b.commit("frame", m)

    b.socket("mount", at=((fx0 + fx1) / 2 if hi else 0.0, 0, (z0 + z1) / 2))
    b.socket("frame_top", at=(0, 0, z1))
    b.socket("top", at=(0, 0, H))
    b.socket("sprocket", at=(xs, 0, zs))
    b.socket("idler", at=(xi, 0, zi))
    if hi:
        b.socket("rear_idler", at=(d["rear_idler"][0], 0, d["rear_idler"][1]))
