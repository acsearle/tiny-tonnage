"""Export the kit items that the game uses:  out/game/kit.json + kit.bin.

    B=/Applications/Blender.app/Contents/MacOS/Blender
    $B -b --factory-startup -P export_game.py                       everything in game/catalog/*.json
    $B -b --factory-startup -P export_game.py -- --check a.json ... only build and check these catalogue files

The catalogue names items the way preview.py does: "V.HaulTruck(load=1)".  Each becomes a tree of rigid nodes
(mvk/flatten.py), one geometry per node.  Units metres; axes are converted to three.js: x forward, y up, z right.

kit.bin: one block per geometry, 4-byte aligned:  positions int16 x4 (w unused; metres = value * scale + offset),
normals int8 x3 + slot uint8, then indices uint16 or uint32.  `slot` says what the surface is: see SLOTS.
"""
import os, sys, json, re, glob, time, hashlib
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import bpy
import numpy as np
from mathutils import Matrix
from mvk import core, flatten

OUT = os.path.join(ROOT, "out", "game")
# What a surface is.  paint / body / frame are the three colours of a vehicle's paint scheme; box0-5 are containers.
SLOTS = ["paint", "body", "frame", "rim", "dark", "metal", "glass", "accent", "cargo", "concrete", "terrain", "water",
         "trim", "white", "red", "brick", "roof", "timber", "leaf", "leaf2", "flower", "bark", "rock", "hivis", "skin",
         "lens", "beacon", "worn", "box0", "box1", "box2", "box3", "box4", "box5"]
SLOT = {s: i for i, s in enumerate(SLOTS)}
# The kit's 'body' material becomes a paint slot according to the part it belongs to (first match wins).
ZONES = [(re.compile(p), s) for p, s in [
    (r"P\.Body\.(Van\.Rear|Pickup\.Bed)", "paint"),              # one shell with the cab
    (r"P\.(Superstructure|Wheelhouse|Deckhouse|Mast\.Ship)", "white"),
    (r"P\.(Wheel|Hub|Wheelset)\b", "rim"),
    (r"P\.(Chassis|Axle|Underrun|LandingGear|FifthWheel|Bogie\.Frame|Underframe|Track\.Crawler|Tank\.(Fuel|Air)|Box\.Battery|"
     r"Coupler|Mudguard|Outrigger|SlewRing|Exhaust|Platform\.SPMT)", "frame"),
    (r"P\.(Body|Load|HatchCover|CellGuide|Crane\.Deck|Reefer|Tower\.Pylon|Funnel)", "body"),
    (r".", "paint")]]
BOXES = {"body": "box0", "glass": "box1", "accent": "box2", "cargo": "box3", "metal": "box4", "dark": "box5"}
STACKED = ("P.Container.ISO.Lite", "P.Container.ISO.Tint")     # plain boxes: what faces the next one is left out
AXES = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)          # Blender -> three.js
A4 = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))


def slot_of(mat, key):
    if key.startswith(("P.Container", "P.ContainerStack")) and mat in BOXES:
        return SLOT[BOXES[mat]]
    if mat == "body":
        return SLOT[next(s for p, s in ZONES if p.match(key))]
    return SLOT.get(mat, SLOT["paint"])


def buried(p, tri, boxes):
    """Triangles of a stacked container that face the next one a few centimetres away.  boxes: (min, max) of each.
    The sides of the top tier stay, because one can look a little way down between two stacks."""
    q = p[tri]
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    q = q + 0.12 * n[:, None]
    lo, hi = q.min(1), q.max(1)
    flat = np.abs(n[:, 1]) > 0.7

    def covered(a, b):                              # has a container on top
        c = (boxes[:, 0] + boxes[:, 1]) / 2 - (a + b) / 2
        return ((np.abs(boxes[:, 0, 1] - b[1]) < 0.1) & (np.abs(c[:, 0]) < 0.5) & (np.abs(c[:, 2]) < 0.5)).any()
    deep = covered(p.min(0), p.max(0))
    out = np.zeros(len(tri), bool)
    for a, b in boxes[((boxes[:, 0] < hi.max(0)) & (boxes[:, 1] > lo.min(0))).all(1)]:
        inside = ((lo >= a - 0.045) & (hi <= b + 0.045)).all(1)
        out |= inside & (flat | (deep and covered(a, b)))
    return out


_mesh = {}


def mesh_data(me):
    """(positions, normals, triangles, material name per triangle), a vertex per corner."""
    if me.name not in _mesh:
        me.calc_loop_triangles()
        nl, nt = len(me.loops), len(me.loop_triangles)
        vi = np.empty(nl, np.int32); me.loops.foreach_get("vertex_index", vi)
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co)
        no = np.empty(nl * 3, np.float32); me.corner_normals.foreach_get("vector", no)
        tri = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get("loops", tri)
        mi = np.empty(nt, np.int32); me.loop_triangles.foreach_get("material_index", mi)
        names = [(m.name[4:].lower() if m else "body") for m in me.materials] or ["body"]
        _mesh[me.name] = (co.reshape(-1, 3)[vi], no.reshape(-1, 3), tri.reshape(-1, 3), mi, names)
    return _mesh[me.name]


def geometry(meshes):
    """Join meshes into one welded vertex list."""
    P, N, S, I, base = [], [], [], [], 0
    boxes = []                                      # containers that stand square among others
    for me, M, key in meshes:
        if key.startswith(STACKED) and max(abs(M[0][1]), abs(M[0][2]), abs(M[1][2])) < 1e-6 and len(me.vertices):
            co = mesh_data(me)[0]
            m = np.array(M, float)
            p = (co @ m[:3, :3].T + m[:3, 3]) @ AXES.T
            boxes.append((p.min(0), p.max(0)))
    boxes = np.array(boxes) if len(boxes) > 1 else None
    for me, M, key in meshes:
        co, no, tri, mi, names = mesh_data(me)
        if not len(tri):
            continue
        m = np.array(M, float)
        p = (co @ m[:3, :3].T + m[:3, 3]) @ AXES.T
        if boxes is not None and key.startswith(STACKED):
            keep = ~buried(p, tri[:, ::-1] if np.linalg.det(m[:3, :3]) < 0 else tri, boxes)
            tri, mi = tri[keep], mi[keep]
        n = no @ np.linalg.inv(m[:3, :3]) @ AXES.T
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        slots = np.array([slot_of(x, key) for x in names], np.uint8)
        s = np.zeros(len(co), np.uint8)
        s[tri.reshape(-1)] = np.repeat(slots[np.minimum(mi, len(slots) - 1)], 3)     # corners belong to one face
        t = tri[:, ::-1] if np.linalg.det(m[:3, :3]) < 0 else tri
        P.append(p); N.append(n); S.append(s); I.append(t + base); base += len(co)
    if not P:
        return None
    P, N, S, I = np.concatenate(P), np.concatenate(N), np.concatenate(S), np.concatenate(I)
    lo, hi = P.min(0), P.max(0)
    offset, scale = (lo + hi) / 2, max(float((hi - lo).max()) / 2 / 32767, 1e-9)
    v = np.zeros(len(P), [("p", "<i2", 4), ("n", "i1", 3), ("s", "u1")])
    v["p"][:, :3] = np.round((P - offset) / scale)
    v["n"] = np.round(N * 127)
    v["s"] = S
    u, inverse = np.unique(v, return_inverse=True)
    i = inverse.reshape(-1)[I].astype(np.uint32)
    i = i[(i[:, 0] != i[:, 1]) & (i[:, 1] != i[:, 2]) & (i[:, 0] != i[:, 2])]
    used, inverse = np.unique(i, return_inverse=True)               # (not the corners of left-out triangles)
    u, i = u[used], inverse.reshape(i.shape).astype(np.uint32)
    return u, i, scale, offset, lo, hi


def r(x, d=5):
    return [round(float(v), d) for v in x]


def transform(M):
    t, q, s = (A4 @ M @ A4.inverted()).decompose()
    out = {"t": r(t)}
    if abs(q.w) < 0.9999999:
        out["q"] = r((q.x, q.y, q.z, q.w), 6)
    if max(abs(v - 1) for v in s) > 1e-5:
        out["s"] = r(s)
    return out


class Pack:
    def __init__(self):
        self.blob, self.geometries, self.seen = bytearray(), [], {}

    def add(self, meshes):
        key = tuple(sorted((me.name, k, *(round(x, 4) for row in M for x in row)) for me, M, k in meshes))
        if key in self.seen:
            return self.seen[key]
        g = geometry(meshes)
        index = None
        if g:
            u, i, scale, offset, lo, hi = g
            data = u.tobytes() + (i.astype("<u2") if len(u) < 65536 else i.astype("<u4")).tobytes()
            digest = hashlib.md5(data + repr((round(scale, 9), r(offset))).encode()).digest()
            if digest in self.seen:
                index = self.seen[digest]
            else:
                index = self.seen[digest] = len(self.geometries)
                self.geometries.append({"at": len(self.blob), "v": len(u), "i": int(i.size), "scale": scale,
                                        "offset": r(offset), "min": r(lo, 3), "max": r(hi, 3)})
                self.blob += data + b"\0" * (-len(data) % 4)
        self.seen[key] = index
        return index


def export(coll, pack):
    tree = flatten.flatten(coll)
    nodes = []
    for n in tree.nodes:
        d = {"name": n.name, **transform(n.local)}
        if n.parent is not None:
            d["parent"] = n.parent
        g = pack.add(n.meshes) if n.meshes else None
        if g is not None:
            d["geo"] = g
        if n.kind:
            d["kind"] = n.kind
        if n.kind == 'wheel':
            d["radius"] = round(n.radius, 3)
        if n.rec:
            d["rec"] = n.rec
        nodes.append(d)
    lights = []
    for li, node, M in tree.lights:
        spot = li.type == 'SPOT'
        W = A4 @ M
        d = {"node": node, "at": r(W.translation, 3), "cd": round(li.energy * 683 / 12.56637), "range": round(li.cutoff_distance, 2),
             "color": r(li.color, 3)}
        if spot:
            d["dir"] = r(-(W.to_3x3().col[2]).normalized(), 4)
            d["angle"] = round(li.spot_size / 2, 4)
            d["core"] = round(li.spot_size / 2 * (1 - li.spot_blend), 4)
        lights.append(d)
    sockets = {}
    for name, node, M in tree.sockets:
        p = (A4 @ M).translation
        x = (A4 @ M).to_3x3().col[0]
        sockets[name] = {"node": node, "at": r(p, 3), "yaw": round(float(np.degrees(np.arctan2(-x.z, x.x))), 2)}
    mn, mx = core.coll_bounds(coll)
    return {"nodes": nodes, "lights": lights, "sockets": sockets,
            "min": r((mn.x, mn.z, -mx.y), 3), "max": r((mx.x, mx.z, -mn.y), 3)}, tree.check()


def parse(spec):
    import ast
    m = re.match(r"^([^()]+)(?:\((.*)\))?$", spec.strip(), re.S)
    kw = {}
    for k in ast.parse(f"f({m.group(2) or ''})", mode="eval").body.keywords:
        try:
            kw[k.arg] = ast.literal_eval(k.value)
        except Exception:
            kw[k.arg] = ast.unparse(k.value)
    return m.group(1), kw


def main():
    t0 = time.time()
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    check = "--check" in argv
    files = [a for a in argv if not a.startswith("--")] or sorted(glob.glob(os.path.join(ROOT, "game", "catalog", "*.json")))
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    core.discover()
    errors = [f"import {w}: {tb.strip().splitlines()[-1]}" for w, tb in core.ERRORS]
    pack, items = Pack(), {}
    for f in files:
        try:
            entries = json.load(open(f))
        except ValueError as e:
            errors.append(f"{f}: {e}")
            continue
        for e in entries:
            for spec in [e["item"], *e.get("uses", []), *e.get("variants", [])]:
                if spec in items:
                    continue
                try:
                    key, kw = parse(spec)
                    coll = core.REGISTRY[key].build(**kw)
                    items[spec], bad = export(coll, pack)
                    errors += [f"{spec}: {b}" for b in bad]
                except Exception as ex:
                    errors.append(f"{spec}: {type(ex).__name__}: {ex}")
    for e in errors:
        print("GAME: ERROR", e)
    tris = sum(g["i"] for g in pack.geometries) // 3
    print(f"GAME: {len(items)} items, {len(pack.geometries)} geometries, {tris} triangles, {len(pack.blob) / 1e6:.1f} MB "
          f"in {time.time() - t0:.1f}s, {len(errors)} errors")
    if check:
        return
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "kit.bin"), "wb") as f:
        f.write(pack.blob)
    with open(os.path.join(OUT, "kit.json"), "w") as f:         # last: the dev server reloads the page on this one
        json.dump({"slots": SLOTS, "geometries": pack.geometries, "items": items}, f, separators=(",", ":"))


main()
