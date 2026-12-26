"""mvk.core -- registry, mesh primitives and the Builder used by every kit item.

Conventions (see README.md):
  * metres; +X = vehicle FRONT, +Y = LEFT, +Z = UP.
  * every kit item is one Blender Collection:  P.<Name> part, A.<Name> assembly, V.<Name> vehicle.
  * items reuse other items via collection INSTANCES (Builder.add / Builder.attach), never by copying.
  * objects inside an item are named "<collection name>:<local name>".
"""
import bpy, bmesh, json, math, inspect, importlib, pkgutil, traceback
import numpy as np
from math import radians, sin, cos, pi
from mathutils import Vector, Matrix, Euler
from mathutils.geometry import tessellate_polygon

# ----------------------------------------------------------------------------------------------
# Shared standards: every module should take dimensions from here rather than inventing its own.
# ----------------------------------------------------------------------------------------------
STD = dict(
    # ISO containers
    CONT_W=2.438, CONT_H=2.591, CONT_H_HC=2.896, CONT_L20=6.058, CONT_L40=12.192, CONT_L45=13.716,
    # heavy road vehicles
    ROAD_W=2.55,            # overall body width of trucks / trailers
    ROAD_TIRE_D=1.04, ROAD_TIRE_W=0.29,   # 11R22.5-ish
    ROAD_TRACK=2.05,        # centre-to-centre of single tyres / of dual pairs
    ROAD_AXLE_Z=0.52,       # axle centre height above ground (= tyre radius)
    FRAME_W=0.86,           # outside width of truck ladder frame
    FRAME_TOP=1.02,         # top of truck chassis rails above ground
    FRAME_H=0.28,           # depth of chassis rail
    FIFTH_WHEEL_Z=1.25,     # coupling height above ground (trailer kingpin plate rests here)
    TRAILER_DECK_Z=1.45,    # top of flatbed trailer deck above ground
    SKELETAL_DECK_Z=1.25,   # container seat height on a skeletal trailer
    TANDEM_SPACING=1.35,    # between axles of a tandem / tridem
    # light road vehicles (van, pickup)
    LIGHT_W=1.95, LIGHT_TIRE_D=0.74, LIGHT_TIRE_W=0.24, LIGHT_TRACK=1.68, LIGHT_AXLE_Z=0.37,
    # rail (standard gauge).  Rail vehicles have their origin at TOP OF RAIL (z=0).
    GAUGE=1.435, RAIL_WHEEL_D=0.92, RAIL_AXLE_Z=0.46, COUPLER_Z=0.88, RAIL_W=3.0, RAIL_H=4.4,
    BOGIE_WHEELBASE=1.8, RAIL_DECK_Z=1.1,   # top of flat wagon deck above rail
    RAIL_TOP=0.18,          # height of rail head above ground when a P.Track.Rail segment lies on ground
    # crane rail (stacker-reclaimer, ship-to-shore crane): rail head flush with the ground
    CRANE_WHEEL_D=0.63,
    # modular transporter (SPMT)
    SPMT_W=2.43, SPMT_AXLE_SPACING=1.4, SPMT_DECK_Z=1.5, SPMT_TIRE_D=0.78, SPMT_TIRE_W=0.25,
    # mining haul truck class (CAT 793-ish)
    HAUL_TIRE_D=3.6, HAUL_TIRE_W=1.1,
    # earthmover tyre for wheel loaders / ADTs / straddle carriers
    EM_TIRE_D=1.9, EM_TIRE_W=0.75,
    # operator
    HUMAN_H=1.8, OPCAB_L=1.9, OPCAB_W=1.3, OPCAB_H=2.0,
)

LIB = "MVK.Library"
KIND_COLL = {"P": "MVK.Parts", "A": "MVK.Assemblies", "V": "MVK.Vehicles", "S": "MVK.Scenarios"}
MATS = {
    "body":   (0.78, 0.76, 0.72, 1.0),   # painted sheet metal / default clay
    "dark":   (0.20, 0.20, 0.21, 1.0),   # tyres, crawler shoes, belts, undercarriage
    "metal":  (0.52, 0.54, 0.57, 1.0),   # bare steel: rails, rams, bucket lips, wheels
    "worn":   (0.20, 0.16, 0.14, 1.0),   # ground-engaging steel: oxide brown, paint long gone.  Buckets inside, teeth, blades
    "glass":  (0.42, 0.58, 0.70, 1.0),   # windows
    "accent": (0.86, 0.62, 0.18, 1.0),   # handrails, counterweights, hazard-coloured bits
    "cargo":  (0.60, 0.50, 0.40, 1.0),   # optional loads (ore, coal, logs)
    "concrete": (0.70, 0.70, 0.68, 1.0), # scenery: quays, slabs, silos, buildings
    "terrain":  (0.56, 0.50, 0.42, 1.0), # scenery: earth, benches, stockyard floor
    "water":    (0.30, 0.46, 0.56, 1.0), # scenery: harbour / river surface
    # the rest are for buildings, props and nature; vehicles may use trim, white, red, lens and beacon
    "trim":     (0.25, 0.42, 0.62, 1.0), # second paint colour: doors, stripes, frames
    "white":    (0.90, 0.90, 0.88, 1.0),
    "red":      (0.78, 0.16, 0.12, 1.0), # fire equipment, warning bands, life rings
    "brick":    (0.66, 0.36, 0.27, 1.0),
    "roof":     (0.42, 0.45, 0.50, 1.0), # roofing sheet, tiles
    "timber":   (0.68, 0.50, 0.32, 1.0),
    "leaf":     (0.33, 0.55, 0.24, 1.0), # foliage, grass
    "leaf2":    (0.52, 0.66, 0.26, 1.0), # second foliage colour
    "flower":   (0.90, 0.45, 0.55, 1.0),
    "bark":     (0.40, 0.30, 0.22, 1.0),
    "rock":     (0.58, 0.57, 0.55, 1.0),
    "hivis":    (0.95, 0.45, 0.10, 1.0), # vests, cones, buoys
    "skin":     (0.80, 0.60, 0.48, 1.0),
    "lens":     (1.00, 0.95, 0.82, 1.0), # lamp faces: glow at night
    "beacon":   (1.00, 0.55, 0.10, 1.0), # flashing lights
}

# Lights that illuminate their surroundings (README "Lights").  cd = peak candela; range = metres at which the
# light has faded to nothing, kept short on purpose because it sets the runtime cost; angle = half-angle of the
# cone and core = the part of it at full strength, degrees (no angle: a point light).
LIGHTS = {
    "head":   dict(cd=16000, range=26, angle=26, core=2, color=(1.00, 0.86, 0.66)),   # headlight
    "work":   dict(cd=800, range=13, angle=48, core=12, color=(0.90, 0.95, 1.00)),   # cab-roof work lights
    "flood":  dict(cd=9000, range=30, angle=60, core=25, color=(0.90, 0.95, 1.00)),   # floodlights on machines, light towers
    "mast":   dict(cd=60000, range=60, angle=58, core=30, color=(1.00, 0.74, 0.44)),  # high-mast yard lighting
    "wall":   dict(cd=1500, range=12, angle=70, core=25, color=(1.00, 0.80, 0.55)),   # over doors, under canopies
    "beam":   dict(cd=90000, range=55, angle=15, core=4, color=(1.00, 0.88, 0.70)),   # locomotive headlight, searchlight
    "flare":  dict(cd=70000, range=60, color=(1.00, 0.45, 0.12)),                     # burning gas
    "arc":    dict(cd=2500, range=14, color=(0.55, 0.75, 1.00)),                      # welding arc
}

REGISTRY = {}      # "P.Axle.Truck" -> Item
ERRORS = []        # (where, traceback) collected by discover() / build_all()
_SOCKETS = {}      # collection name -> {socket name: Matrix (collection space)}


def V(*a):
    return Vector(a[0]) if len(a) == 1 else Vector(a)


def xform(at=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """4x4 matrix from location, XYZ euler in DEGREES, scale (scalar or 3-tuple)."""
    if isinstance(scale, (int, float)):
        scale = (scale,) * 3
    return Matrix.LocRotScale(Vector(at), Euler([radians(a) for a in rot], 'XYZ'), Vector(scale))


def material(key):
    name = "MVK." + key.capitalize()
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.diffuse_color = MATS[key]
        m.roughness = 0.7
        try:
            m.use_nodes = True
            bsdf = m.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = MATS[key]
                bsdf.inputs["Roughness"].default_value = 0.75
        except Exception:
            pass
    return m


# ----------------------------------------------------------------------------------------------
# Hidden faces: the ends of braces inside their chords, the undersides of boxes standing on others, ...
# ----------------------------------------------------------------------------------------------
def hidden_faces(verts, faces, gap=0.002, tol=1e-4):
    """Bool array: faces that lie wholly inside (or flat against) one convex solid of the same buffer, so that they can
    never be seen.  A solid is a connected set of faces; glass and water do not hide anything."""
    hide = np.zeros(len(faces), bool)
    if len(faces) < 12:
        return hide
    root = list(range(len(verts)))

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i
    for f, _, _ in faces:
        a = find(f[0])
        for i in f[1:]:
            c = find(i)
            if c != a:
                root[c] = a
    parts = {}
    for k, (f, _, _) in enumerate(faces):
        parts.setdefault(find(f[0]), []).append(k)
    if len(parts) < 2:
        return hide
    groups = {}                                     # solids of the same topology are handled together
    for ks in parts.values():
        idx = sorted({i for k in ks for i in faces[k][0]})
        loc = {i: n for n, i in enumerate(idx)}
        groups.setdefault(tuple(tuple(loc[i] for i in faces[k][0]) for k in ks), []).append((idx, ks))
    P = np.array([tuple(v) for v in verts], float)
    lo, hi = np.empty((len(faces), 3)), np.empty((len(faces), 3))
    out = np.zeros((len(faces), 3))                 # outward normal; zero where the shape is not a convex solid
    solids = []
    for sig, members in groups.items():
        idx, ks = np.array([m[0] for m in members]), np.array([m[1] for m in members])
        Q = P[idx]
        for j, f in enumerate(sig):
            q = Q[:, f]
            lo[ks[:, j]], hi[ks[:, j]] = q.min(1), q.max(1)
        edges = {}
        for f in sig:
            for a, c in zip(f, f[1:] + f[:1]):
                e = (min(a, c), max(a, c))
                edges[e] = edges.get(e, 0) + 1
        if len(sig) < 4 or any(n != 2 for n in edges.values()):
            continue
        mid = Q.mean(1)
        N, D = np.empty((len(Q), len(sig), 3)), np.empty((len(Q), len(sig)))
        convex = np.ones(len(Q), bool)
        for j, f in enumerate(sig):
            q = Q[:, f]
            u, v = q - mid[:, None], Q[:, f[1:] + f[:1]] - mid[:, None]
            n = (u[..., [1, 2, 0]] * v[..., [2, 0, 1]] - u[..., [2, 0, 1]] * v[..., [1, 2, 0]]).sum(1)
            ln = np.sqrt((n * n).sum(1))
            convex &= ln > 1e-12
            n /= np.maximum(ln, 1e-12)[:, None]
            c = q.mean(1)
            n *= np.where(((c - mid) * n).sum(1) < 0, -1, 1)[:, None]
            d = (c * n).sum(1)
            convex &= ((Q * n[:, None]).sum(2) <= d[:, None] + tol).all(1)
            N[:, j], D[:, j] = n, d
        for i in np.nonzero(convex)[0]:
            out[ks[i]] = N[i]
            if faces[ks[i][0]][1] not in ("glass", "water"):
                solids.append((Q[i].min(0), Q[i].max(0), N[i], D[i]))
    order = np.argsort(lo[:, 0])
    x = lo[order, 0]
    size = (hi - lo).max(1)[order]
    for a, c, n, d in solids:
        i, j = np.searchsorted(x, (a[0] - gap - tol, c[0] + gap + tol))
        near = order[i:j][size[i:j] <= (c - a).max() + tol]
        near = near[((lo[near] >= a - gap - tol) & (hi[near] <= c + gap + tol)).all(1) & ~hide[near]]
        for k in near:
            q = P[list(faces[k][0])]
            o = out[k] * gap
            if o.any():
                hide[k] = ((q + o) @ n.T <= d + tol).all()
            else:
                hide[k] = (q @ n.T <= d - gap).all()
    return hide


# ----------------------------------------------------------------------------------------------
# MeshBuf: accumulate many primitives (each with its own transform / material) into ONE mesh.
# ----------------------------------------------------------------------------------------------
_AX = {
    'X': lambda u, v, t: (t, u, v),
    'Y': lambda u, v, t: (u, t, v),
    'Z': lambda u, v, t: (u, v, t),
}
_PLANE = {
    'XZ': lambda u, v, t: (u, t, v),   # profile (x,z), extruded along Y
    'XY': lambda u, v, t: (u, v, t),   # profile (x,y), extruded along Z
    'YZ': lambda u, v, t: (t, u, v),   # profile (y,z), extruded along X
}


def _frame(p0, p1, up=(0, 0, 1)):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    if L < 1e-9:
        raise ValueError("zero length member")
    d = d / L
    side = d.cross(Vector(up))
    if side.length < 1e-6:
        side = d.cross(Vector((1, 0, 0)))
    side.normalize()
    upv = side.cross(d).normalized()
    return p0, p1, d, side, upv, L


class MeshBuf:
    """Geometry accumulator.  Every primitive takes at=/rot= (degrees) placing it in the buffer,
    plus mat= one of MATS and (where relevant) smooth=.
    Where paint ends inside one solid, mat is a list: raw() and box() take one per face, loft() and extrude() one per
    edge of the ring and two for the caps, lathe() one per step of the profile."""

    def __init__(self):
        self.verts = []
        self.faces = []     # (indices, mat, smooth)

    # -- low level -----------------------------------------------------------------------------
    def raw(self, verts, faces, at=(0, 0, 0), rot=(0, 0, 0), mat="body", smooth=False, scale=1.0):
        """Add arbitrary verts [(x,y,z)] and faces [(i,j,k,...)]."""
        M = xform(at, rot, scale)
        base = len(self.verts)
        self.verts.extend(M @ Vector(v) for v in verts)
        for k, f in enumerate(faces):
            self.faces.append((tuple(base + i for i in f), mat if isinstance(mat, str) else mat[k], smooth))
        return self

    def merge(self, other, at=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
        """Append another MeshBuf (optionally transformed / mirrored with negative scale)."""
        M = xform(at, rot, scale)
        base = len(self.verts)
        self.verts.extend(M @ v for v in other.verts)
        for f, mat, sm in other.faces:
            self.faces.append((tuple(base + i for i in f), mat, sm))
        return self

    def mirrored(self, axis='Y'):
        """Add a mirrored copy of everything currently in the buffer (about the plane axis=0)."""
        i = 'XYZ'.index(axis)
        base = len(self.verts)
        n = len(self.faces)
        for v in list(self.verts):
            w = v.copy(); w[i] = -w[i]
            self.verts.append(w)
        for f, mat, sm in self.faces[:n]:
            self.faces.append((tuple(base + k for k in f), mat, sm))
        return self

    # -- solids --------------------------------------------------------------------------------
    def box(self, size, at=(0, 0, 0), rot=(0, 0, 0), mat="body", origin='c', taper=(1.0, 1.0)):
        """Box size=(sx,sy,sz).  origin 'c' = centred, 'b' = centred on bottom face.
        taper=(tx,ty) scales the TOP face in x / y (cab tumblehome, hoppers, wedges)."""
        sx, sy, sz = size
        z0, z1 = (-sz / 2, sz / 2) if origin == 'c' else (0.0, sz)
        tx, ty = taper
        v = [(-sx / 2, -sy / 2, z0), (sx / 2, -sy / 2, z0), (sx / 2, sy / 2, z0), (-sx / 2, sy / 2, z0),
             (-sx / 2 * tx, -sy / 2 * ty, z1), (sx / 2 * tx, -sy / 2 * ty, z1),
             (sx / 2 * tx, sy / 2 * ty, z1), (-sx / 2 * tx, sy / 2 * ty, z1)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        return self.raw(v, f, at, rot, mat)

    def cyl(self, r, h, axis='Y', at=(0, 0, 0), rot=(0, 0, 0), mat="body", segs=16, r2=None,
            smooth=True, arc=360.0):
        """Cylinder / cone frustum centred on its axis ('X','Y','Z'), length h.  r2 = radius at +axis end."""
        return self.lathe([(r, -h / 2), (r if r2 is None else r2, h / 2)], axis=axis, at=at, rot=rot,
                          mat=mat, segs=segs, smooth=smooth, arc=arc)

    def lathe(self, profile, axis='Y', at=(0, 0, 0), rot=(0, 0, 0), mat="body", segs=20, smooth=True,
              arc=360.0, caps=True):
        """Revolve profile [(radius, t_along_axis), ...] about axis.  r=0 points become poles.
        Use for tyres, rims, drums, tanks, domes.  arc<360 gives a sector (open, capped if caps)."""
        ax = _AX[axis]
        full = arc >= 359.999
        n = segs if full else segs + 1
        verts, rings = [], []
        for r, t in profile:
            if abs(r) < 1e-9:
                rings.append([len(verts)]); verts.append(ax(0, 0, t))
            else:
                ring = []
                for i in range(n):
                    a = radians(arc) * i / segs
                    ring.append(len(verts)); verts.append(ax(r * cos(a), r * sin(a), t))
                rings.append(ring)
        faces = []
        m = segs
        for a, b in zip(rings[:-1], rings[1:]):
            for i in range(m):
                j = (i + 1) % n if full else i + 1
                if len(a) == 1 and len(b) == 1:
                    continue
                if len(a) == 1:
                    faces.append((a[0], b[i], b[j]))
                elif len(b) == 1:
                    faces.append((a[i], a[j], b[0]))
                else:
                    faces.append((a[i], a[j], b[j], b[i]))
        if caps:
            for ring in (rings[0], rings[-1]):
                if len(ring) > 1 and full:
                    faces.append(tuple(ring))
            if not full:   # close the two cut faces of a sector
                for idx in (0, n - 1):
                    poly = [r[idx] if len(r) > 1 else r[0] for r in rings]
                    c0 = len(verts); verts.append(ax(0, 0, profile[0][1]))
                    c1 = len(verts); verts.append(ax(0, 0, profile[-1][1]))
                    faces.append(tuple(poly + [c1, c0]))
                for ring, t in ((rings[0], profile[0][1]), (rings[-1], profile[-1][1])):
                    if len(ring) > 1:
                        c = len(verts); verts.append(ax(0, 0, t))
                        faces.append(tuple(ring + [c]))
        if not isinstance(mat, str):                # the steps in turn, then caps like the first and the last
            mat = [mat[k] for k in range(len(profile) - 1) for _ in range(m)] + [mat[0], mat[-1]]
        self.raw(verts, faces, at, rot, mat, smooth)
        return self

    def loft(self, sections, at=(0, 0, 0), rot=(0, 0, 0), mat="body", smooth=False, caps=True, closed=True):
        """Skin through a list of rings; each ring is a list of (x,y,z) with the SAME point count.
        closed=True joins last point to first within each ring.  Use for hulls, tapered booms, cabs."""
        n = len(sections[0])
        verts, faces = [], []
        for s in sections:
            if len(s) != n:
                raise ValueError("loft sections must have equal point counts")
            verts.extend(s)
        m = n if closed else n - 1
        for k in range(len(sections) - 1):
            a, b = k * n, (k + 1) * n
            for i in range(m):
                j = (i + 1) % n
                faces.append((a + i, a + j, b + j, b + i))
        if caps and closed:
            for k in (0, len(sections) - 1):
                pts = [Vector(p) for p in sections[k]]
                for tri in tessellate_polygon([pts]):
                    faces.append(tuple(k * n + i for i in tri))
        if not isinstance(mat, str):
            strips = (len(sections) - 1) * m
            mat = [mat[i % m] if i < strips else mat[m + (i - strips) * 2 // (len(faces) - strips)] for i in range(len(faces))]
        return self.raw(verts, faces, at, rot, mat, smooth)

    def extrude(self, profile, depth, plane='XZ', at=(0, 0, 0), rot=(0, 0, 0), mat="body", center=True,
                smooth=False):
        """Extrude a 2D polygon (may be concave, no holes).
        plane 'XZ': points are (x,z), extruded along Y  (side silhouettes: cabs, booms, buckets, hull sections)
        plane 'XY': points are (x,y), extruded along Z  (plan shapes: decks, counterweights)
        plane 'YZ': points are (y,z), extruded along X  (cross-sections: hoppers, trays, girders)
        center=True -> spans -depth/2..+depth/2, else 0..depth."""
        pl = _PLANE[plane]
        t0, t1 = (-depth / 2, depth / 2) if center else (0.0, depth)
        return self.loft([[pl(u, v, t0) for u, v in profile], [pl(u, v, t1) for u, v in profile]],
                         at=at, rot=rot, mat=mat, smooth=smooth)

    # -- members between two points ------------------------------------------------------------
    def beam(self, p0, p1, w, h=None, mat="body", up=(0, 0, 1)):
        """Rectangular bar from p0 to p1; w = width (sideways), h = depth (towards `up`)."""
        h = w if h is None else h
        p0, p1, d, side, upv, L = _frame(p0, p1, up)
        v = []
        for p in (p0, p1):
            for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                v.append(p + side * (sx * w / 2) + upv * (sz * h / 2))
        f = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        return self.raw(v, f, mat=mat)

    def tube(self, p0, p1, r, mat="metal", segs=8, r2=None, smooth=True):
        """Round bar from p0 to p1 (hydraulic rams, pipes, stays, axles)."""
        p0, p1, d, side, upv, L = _frame(p0, p1)
        r2 = r if r2 is None else r2
        if max(r, r2) <= 0.045:             # rods and hoses: more sides cannot be seen
            segs = min(segs, 6)
        v, f = [], []
        for p, rr in ((p0, r), (p1, r2)):
            for i in range(segs):
                a = 2 * pi * i / segs
                v.append(p + side * (rr * cos(a)) + upv * (rr * sin(a)))
        for i in range(segs):
            j = (i + 1) % segs
            f.append((i, j, segs + j, segs + i))
        f.append(tuple(range(segs)))
        f.append(tuple(range(segs, 2 * segs)))
        return self.raw(v, f, mat=mat, smooth=smooth)

    def ram(self, p0, p1, r=0.09, mat="metal", rod_mat="metal", frac=0.55):
        """Hydraulic cylinder from p0 (barrel end) to p1 (rod end)."""
        p0, p1 = Vector(p0), Vector(p1)
        mid = p0.lerp(p1, frac)
        self.tube(p0, mid, r, mat=mat)
        self.tube(mid, p1, r * 0.55, mat=rod_mat)
        return self

    def pipe(self, points, r, mat="metal", segs=8):
        """Polyline of tubes."""
        for a, b in zip(points[:-1], points[1:]):
            self.tube(a, b, r, mat=mat, segs=segs)
        return self

    def handrail(self, points, h=1.1, t=0.05, post_every=2.0, mat="accent"):
        """Handrail along a polyline of deck-level points: posts, top rail and mid rail."""
        pts = [Vector(p) for p in points]
        up = Vector((0, 0, h))
        for a, b in zip(pts[:-1], pts[1:]):
            L = (b - a).length
            n = max(1, int(round(L / post_every)))
            self.beam(a + up, b + up, t, mat=mat)
            self.beam(a + up * 0.5, b + up * 0.5, t * 0.8, mat=mat)
            for i in range(n + 1):
                p = a.lerp(b, i / n)
                self.beam(p, p + up, t, mat=mat, up=(1, 0, 0))
        return self

    def truss(self, p0, p1, w0, h0, w1=None, h1=None, bays=None, chord=0.14, brace=0.08, mat="body",
              up=(0, 0, 1), section='box', deck=False):
        """Lattice boom from p0 to p1.  Section w0 x h0 at p0 tapering to w1 x h1 at p1.
        section 'box' (4 chords) or 'tri' (2 bottom chords + 1 top chord).
        deck=True adds a solid floor plate between the bottom chords (walkway / conveyor bed)."""
        w1 = w0 if w1 is None else w1
        h1 = h0 if h1 is None else h1
        p0, p1, d, side, upv, L = _frame(p0, p1, up)
        if bays is None:
            bays = max(2, int(round(L / max(0.5, (h0 + h1) / 2 * 1.1))))

        def ring(t):
            c = p0.lerp(p1, t)
            w = w0 + (w1 - w0) * t
            h = h0 + (h1 - h0) * t
            if section == 'tri':
                return [c - side * w / 2 - upv * h / 2, c + side * w / 2 - upv * h / 2, c + upv * h / 2]
            return [c - side * w / 2 - upv * h / 2, c + side * w / 2 - upv * h / 2,
                    c + side * w / 2 + upv * h / 2, c - side * w / 2 + upv * h / 2]
        rings = [ring(i / bays) for i in range(bays + 1)]
        n = len(rings[0])
        for k in range(n):
            self.beam(rings[0][k], rings[-1][k], chord, mat=mat, up=upv)
        for i, r in enumerate(rings):
            for k in range(n):
                self.beam(r[k], r[(k + 1) % n], brace, mat=mat, up=d)
        for i in range(bays):
            a, b = rings[i], rings[i + 1]
            for k in range(n):
                j = (k + 1) % n
                if i % 2 == 0:
                    self.beam(a[k], b[j], brace, mat=mat, up=d)
                else:
                    self.beam(a[j], b[k], brace, mat=mat, up=d)
        if deck:
            a, b = rings[0], rings[-1]
            self.raw([a[0], a[1], b[1], b[0], a[0] + upv * 0.04, a[1] + upv * 0.04, b[1] + upv * 0.04,
                      b[0] + upv * 0.04],
                     [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], mat=mat)
        return self

    # -- output --------------------------------------------------------------------------------
    def to_mesh(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.verts], [], [f for f, _, _ in self.faces])
        mats = []
        for _, mk, _ in self.faces:
            if mk not in mats:
                mats.append(mk)
        for mk in mats:
            me.materials.append(material(mk))
        me.polygons.foreach_set("material_index", [mats.index(mk) for _, mk, _ in self.faces])
        me.polygons.foreach_set("use_smooth", [bool(sm) for _, _, sm in self.faces])
        hide = hidden_faces(self.verts, self.faces)
        if hide.any():
            me.attributes.new("hidden", 'BOOLEAN', 'FACE').data.foreach_set("value", hide)
        me.validate()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for e in bm.edges:
            if len(e.link_faces) == 2:
                try:
                    if e.calc_face_angle() > radians(38):
                        e.smooth = False
                except ValueError:
                    pass
        if hide.any():
            layer = bm.faces.layers.bool["hidden"]
            bmesh.ops.delete(bm, context='FACES', geom=[     # (a neighbour of a visible curved face carries its shading)
                f for f in bm.faces if f[layer] and not (f.smooth and any(
                    e.smooth and any(not g[layer] and g.smooth for g in e.link_faces) for e in f.edges))])
            bm.faces.layers.bool.remove(layer)
        bm.to_mesh(me)
        bm.free()
        me.update()
        return me


# ----------------------------------------------------------------------------------------------
# Builder: creates objects inside one kit item's collection.
# ----------------------------------------------------------------------------------------------
class Builder:
    def __init__(self, coll):
        self.coll = coll
        self.name = coll.name
        _SOCKETS[coll.name] = {}

    # -- objects -------------------------------------------------------------------------------
    def _link(self, ob, at, rot, parent, scale=1.0):
        ob.matrix_basis = xform(at, rot, scale)
        if parent is not None:
            ob.parent = parent
        self.coll.objects.link(ob)
        return ob

    def buf(self):
        """New MeshBuf: add many primitives, then b.commit(name, buf)."""
        return MeshBuf()

    def commit(self, name, buf, at=(0, 0, 0), rot=(0, 0, 0), parent=None):
        """Turn a MeshBuf into a mesh object named '<item>:<name>' placed at at/rot."""
        full = f"{self.name}:{name}"
        ob = bpy.data.objects.new(full, buf.to_mesh(full))
        return self._link(ob, at, rot, parent)

    def _prim(self, prim, name, args, kw):
        at = kw.pop("at", (0, 0, 0)); rot = kw.pop("rot", (0, 0, 0)); parent = kw.pop("parent", None)
        m = MeshBuf()
        getattr(m, prim)(*args, **kw)
        return self.commit(name, m, at=at, rot=rot, parent=parent)

    # single-primitive shorthands: the primitive is built at the object's origin, the OBJECT gets at/rot.
    def box(self, name, *a, **k): return self._prim("box", name, a, k)
    def cyl(self, name, *a, **k): return self._prim("cyl", name, a, k)
    def lathe(self, name, *a, **k): return self._prim("lathe", name, a, k)
    def loft(self, name, *a, **k): return self._prim("loft", name, a, k)
    def extrude(self, name, *a, **k): return self._prim("extrude", name, a, k)
    def beam(self, name, *a, **k): return self._prim("beam", name, a, k)
    def tube(self, name, *a, **k): return self._prim("tube", name, a, k)
    def truss(self, name, *a, **k): return self._prim("truss", name, a, k)

    def empty(self, name, at=(0, 0, 0), rot=(0, 0, 0), parent=None, size=0.3):
        """Pivot / grouping empty.  Parent things to it to pose sub-groups (booms, tilted bodies)."""
        ob = bpy.data.objects.new(f"{self.name}:{name}", None)
        ob.empty_display_size = size
        ob.empty_display_type = 'PLAIN_AXES'
        return self._link(ob, at, rot, parent)

    def add(self, child, at=(0, 0, 0), rot=(0, 0, 0), scale=1.0, name=None, parent=None):
        """Place an INSTANCE of another kit item (the collection returned by calling its function).
        scale may be a 3-tuple; use a negative component to mirror (e.g. scale=(1,-1,1))."""
        if not isinstance(child, bpy.types.Collection):
            raise TypeError("Builder.add expects a kit collection, e.g. b.add(axle_truck(dual=True), at=...)")
        ob = bpy.data.objects.new(f"{self.name}:{name or child.name}", None)
        ob.instance_type = 'COLLECTION'
        ob.instance_collection = child
        ob.empty_display_size = 0.2
        return self._link(ob, at, rot, parent, scale)

    def socket(self, name, at=(0, 0, 0), rot=(0, 0, 0), parent=None):
        """Named attach point (an arrows-empty 'socket.<name>').  Query with sockets(coll)[name]."""
        ob = bpy.data.objects.new(f"{self.name}:socket.{name}", None)
        ob.empty_display_type = 'ARROWS'
        ob.empty_display_size = 0.25
        self._link(ob, at, rot, parent)
        _SOCKETS[self.name][name] = local_matrix(ob)
        return ob

    def light(self, name, kind, at=(0, 0, 0), pitch=0.0, yaw=0.0, parent=None, **over):
        """Light of a LIGHTS kind, shining along +X turned left by yaw and up by pitch (degrees; -90 = down).
        over: cd, range, angle, core or color for this one.  One light may stand for a bank of lamps."""
        spec = {**LIGHTS[kind], **over}
        key = "MVK." + kind.capitalize() + (f"({','.join(f'{k}={_fmt(v)}' for k, v in over.items())})" if over else "")
        li = bpy.data.lights.get(key)
        if li is None:
            li = bpy.data.lights.new(key, 'SPOT' if "angle" in spec else 'POINT')
            li.color = spec["color"]
            li.energy = spec["cd"] * 4 * pi / 683      # watts; the exporter turns them back into candela
            li.use_custom_distance, li.cutoff_distance = True, spec["range"]
            li.use_shadow = False
            li.shadow_soft_size = 0.1
            if "angle" in spec:
                li.spot_size = radians(2 * spec["angle"])
                li.spot_blend = 1 - spec["core"] / spec["angle"]
        ob = bpy.data.objects.new(f"{self.name}:light.{name}", li)
        ob.hide_render = True                           # the clay renders have their own lighting
        return self._link(ob, at, (0, -90 - pitch, yaw), parent)   # Blender lights shine along -Z

    # -- rigging: records for the runtime (README "Animation"), exported as glTF node extras ----------
    def rig(self, ob, **rec):
        """Attach a rig record to an object: a joint, a dependent link, a mount or a named pin."""
        ob["mvk"] = json.dumps({**json.loads(ob.get("mvk", "{}")), **rec})
        return ob

    def joint(self, name, kind, at=(0, 0, 0), rot=(0, 0, 0), parent=None, **rec):
        """Pivot empty that the runtime moves: kind 'pitch' (+ = up) | 'yaw' (+ = left) | 'roll' (+ = right
        side down), in degrees, or 'forward' | 'left' | 'up', in metres.  rec: min, max, rate (units per second).  Parent the moving
        parts to it - and never to an instance made by add(): the glTF exporter misplaces those children."""
        return self.rig(self.empty("joint." + name, at=at, rot=rot, parent=parent), name=name, joint=kind, **rec)

    def solver(self, kind, **rec):
        """Declare how this item is driven; `rec` names the rigged objects that the solver moves."""
        return self.rig(self.empty("rig"), solver=kind, **rec)

    def aimed(self, name, buf, at, to, target, parent=None, stretch=False):
        """Object modelled along its local +X, placed at `at` and pointing at `to` (both in ITEM space),
        with its local Y kept lateral.  At runtime it keeps pointing at the origin of the rigged object
        `target`.  stretch=True: `buf` has unit length and is scaled to reach.  `buf` may be an earlier
        object, whose mesh is then shared."""
        full = f"{self.name}:{name}"
        ob = bpy.data.objects.new(full, buf.data if isinstance(buf, bpy.types.Object) else buf.to_mesh(full))
        self._link(ob, (0, 0, 0), (0, 0, 0), parent)
        at, to = Vector(at), Vector(to)
        x = (to - at).normalized()
        y = (Vector((0, 1, 0)) - x * x.y).normalized()
        M = Matrix.Translation(at) @ Matrix((x, y, x.cross(y))).transposed().to_4x4()
        if stretch:
            M = M @ Matrix.Diagonal(((to - at).length, 1, 1, 1))
        ob.matrix_basis = (local_matrix(parent).inverted() @ M) if parent is not None else M
        return self.rig(ob, name=name, aim=target, **({"stretch": True} if stretch else {}))

    def attach(self, child, to=None, socket=None, child_socket=None, at=(0, 0, 0), rot=(0, 0, 0),
               scale=1.0, name=None):
        """Instance `child` so that its `child_socket` (or its origin) lands on `socket` of `to`.
        `to` is an instance object previously returned by add()/attach() in THIS builder, or None to
        use a socket defined on this builder itself.  at/rot are an extra offset in socket space."""
        if to is None:
            S = _SOCKETS[self.name][socket] if socket else Matrix.Identity(4)
        else:
            S = local_matrix(to) @ (sockets(to.instance_collection)[socket] if socket else Matrix.Identity(4))
        C = sockets(child)[child_socket] if child_socket else Matrix.Identity(4)
        M = S @ xform(at, rot, scale) @ C.inverted()
        ob = self.add(child, name=name)
        ob.matrix_basis = M
        return ob

    def mirror(self, *objs, axis='Y'):
        """Mirrored linked copies of objects (and their children) about the item's axis=0 plane
        (in the parent's space if parented).  Returns the list of copies."""
        S = Matrix.Scale(-1, 4, Vector([1 if a == axis else 0 for a in 'XYZ']))
        out = []

        def dup(ob, parent, M):
            c = ob.copy()
            c.name = ob.name + ".mir"
            c.parent = parent
            c.matrix_basis = M
            self.coll.objects.link(c)
            if ob.name.split(":")[-1].startswith("socket."):
                pass
            for ch in ob.children:
                dup(ch, c, ch.matrix_basis.copy())
            return c
        for ob in objs:
            out.append(dup(ob, ob.parent, S @ ob.matrix_basis))
        return out

    def _finalize(self):
        mn, mx = coll_bounds(self.coll, force=True)
        self.coll["mvk_built"] = True
        self.coll["mvk_tris"] = coll_tris(self.coll)


# ----------------------------------------------------------------------------------------------
# queries
# ----------------------------------------------------------------------------------------------
def local_matrix(ob):
    """Object matrix in its item's collection space (parent chain, no depsgraph needed)."""
    M = ob.matrix_basis.copy()
    p = ob.parent
    while p is not None:
        M = p.matrix_basis @ M
        p = p.parent
    return M


def sockets(coll):
    """{name: Matrix} of an item's sockets in the item's own space.  Use .translation for the point."""
    if coll.name not in _SOCKETS:
        d = {}
        for ob in coll.objects:
            key = ob.name.split(":")[-1]
            if key.startswith("socket.") and not key.endswith(".mir"):
                d[key[7:]] = local_matrix(ob)
        _SOCKETS[coll.name] = d
    return _SOCKETS[coll.name]


def sock(coll, name):
    """Socket position (Vector) of an item, in the item's own space."""
    return sockets(coll)[name].translation.copy()


_DIRS = None
_HULLS = {}     # collection name -> list[Vector]: extreme points of the item along 26 directions


def _dirs():
    global _DIRS
    if _DIRS is None:
        _DIRS = [Vector((x, y, z)).normalized() for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)
                 if (x, y, z) != (0, 0, 0)]
    return _DIRS


def coll_hull(coll, force=False):
    """Approximate hull of an item (extreme points along 26 directions), including nested instances.
    Transforming these gives much tighter bounds for rotated instances than bounding-box corners."""
    if not force and coll.name in _HULLS:
        return _HULLS[coll.name]
    pts = []
    for ob in coll.objects:
        M = local_matrix(ob)
        if ob.type == 'MESH':
            pts.extend(M @ v.co for v in ob.data.vertices)
        elif ob.instance_type == 'COLLECTION' and ob.instance_collection:
            pts.extend(M @ p for p in coll_hull(ob.instance_collection))
    if not pts:
        pts = [Vector((0, 0, 0))]
    hull = [max(pts, key=lambda p: p.dot(d)) for d in _dirs()]
    _HULLS[coll.name] = hull
    return hull


def coll_bounds(coll, force=False):
    """(min Vector, max Vector) of an item including nested instances."""
    if not force and "mvk_min" in coll:
        return Vector(coll["mvk_min"]), Vector(coll["mvk_max"])
    pts = coll_hull(coll, force=force)
    mn = Vector([min(p[i] for p in pts) for i in range(3)])
    mx = Vector([max(p[i] for p in pts) for i in range(3)])
    coll["mvk_min"], coll["mvk_max"] = list(mn), list(mx)
    return mn, mx


def dims(coll):
    """(length_x, width_y, height_z) of an item."""
    a, b = coll_bounds(coll)
    return b - a


def coll_tris(coll):
    n = 0
    for ob in coll.objects:
        if ob.type == 'MESH':
            n += sum(len(p.vertices) - 2 for p in ob.data.polygons)
        elif ob.instance_type == 'COLLECTION' and ob.instance_collection:
            n += ob.instance_collection.get("mvk_tris", 0) or coll_tris(ob.instance_collection)
    return n


# ----------------------------------------------------------------------------------------------
# registry / decorators
# ----------------------------------------------------------------------------------------------
class Item:
    def __init__(self, kind, base, fn, show, tags, defaults):
        self.kind, self.base, self.fn, self.show, self.tags, self.defaults = kind, base, fn, show, tags, defaults
        self.key = f"{kind}.{base}"
        self.module = fn.__module__
        self.doc = (fn.__doc__ or "").strip()
        self.build = None


def _fmt(v):
    if isinstance(v, float):
        return "%g" % v
    return str(v)


def _ensure_coll(name, parent):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
    if c.name not in parent.children:
        try:
            parent.children.link(c)
        except RuntimeError:
            pass
    return c


def library(kind=None):
    lib = _ensure_coll(LIB, bpy.context.scene.collection)
    return lib if kind is None else _ensure_coll(KIND_COLL[kind], lib)


def _register(kind, base, show, tags):
    def deco(fn):
        params = list(inspect.signature(fn).parameters.items())[1:]
        defaults = {k: p.default for k, p in params}
        item = Item(kind, base, fn, [{}] if show is None else list(show), tuple(tags), defaults)

        def build(**kw):
            bad = set(kw) - set(defaults)
            if bad:
                raise TypeError(f"{item.key}: unknown parameter(s) {sorted(bad)}; has {list(defaults)}")
            p = {**defaults, **kw}
            diff = [f"{k}={_fmt(v)}" for k, v in p.items() if v != defaults[k]]
            cname = item.key + (f"({','.join(diff)})" if diff else "")
            coll = bpy.data.collections.get(cname)
            if coll is not None and coll.get("mvk_built"):
                return coll
            # library tree:  MVK.Library / MVK.Parts / MVK.Parts.Axle / P.Axle.Truck(...)
            group = _ensure_coll(f"{KIND_COLL[kind]}.{base.split('.')[0]}", library(kind))
            coll = _ensure_coll(cname, group)
            coll["mvk_key"] = item.key
            b = Builder(coll)
            fn(b, **p)
            b._finalize()
            return coll
        build.item = item
        build.__name__ = fn.__name__
        build.__doc__ = fn.__doc__
        item.build = build
        REGISTRY[item.key] = item
        return build
    return deco


def part(name, show=None, tags=()):
    """@part("Axle.Truck", show=[{}, dict(dual=False)])  def axle_truck(b, dual=True): ...
    The decorated function is called as axle_truck(dual=False) and returns the (cached) Collection
    'P.Axle.Truck(dual=False)'.  `show` lists the parameter sets displayed in the showcase scene."""
    return _register("P", name, show, tags)


def assembly(name, show=None, tags=()):
    return _register("A", name, show, tags)


def vehicle(name, show=None, tags=()):
    return _register("V", name, show, tags)


def scenario(name, show=None, tags=()):
    """S.* : a small diorama combining vehicles with scenery (origin at its centre on the ground)."""
    return _register("S", name, show, tags)


# ----------------------------------------------------------------------------------------------
# discovery / build
# ----------------------------------------------------------------------------------------------
def discover():
    """Import every module in mvk.parts, .assemblies, .vehicles, .scenarios (errors go to ERRORS)."""
    import mvk
    for sub in ("parts", "assemblies", "vehicles", "scenarios"):
        pkg = importlib.import_module(f"mvk.{sub}")
        for m in sorted(pkgutil.iter_modules(pkg.__path__), key=lambda m: m.name):
            try:
                importlib.import_module(f"mvk.{sub}.{m.name}")
            except Exception:
                ERRORS.append((f"import mvk.{sub}.{m.name}", traceback.format_exc()))
    return REGISTRY


def build_all(kinds="PAVS"):
    """Build every registered item in each of its `show` configurations.  Returns [(Item, Collection)]."""
    out = []
    for kind in kinds:
        for key in sorted(REGISTRY):
            it = REGISTRY[key]
            if it.kind != kind:
                continue
            for kw in it.show:
                try:
                    out.append((it, it.build(**kw)))
                except Exception:
                    ERRORS.append((f"build {key} {kw}", traceback.format_exc()))
    return out


def reset():
    """Remove everything the kit created (collections, objects, meshes) so the scene can be rebuilt."""
    for c in list(bpy.data.collections):
        if c.name.startswith(("P.", "A.", "V.", "S.", "MVK.")):
            for ob in list(c.objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.collections.remove(c)
    for data in (bpy.data.meshes, bpy.data.lights):
        for d in list(data):
            if d.users == 0:
                data.remove(d)
    _SOCKETS.clear()
    _HULLS.clear()


def exclude_from_view_layer(coll_name, exclude=True):
    def walk(lc):
        if lc.collection.name == coll_name:
            lc.exclude = exclude
            return True
        return any(walk(c) for c in lc.children)
    for vl in bpy.context.scene.view_layers:
        walk(vl.layer_collection)
