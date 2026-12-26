"""mvk.flatten -- an item as the game sees it: a small tree of rigid nodes, each with all its geometry.

    tree = flatten(coll)            Node 0 is the item itself; the others are the things that can move:
        * objects with a rig record that matters at runtime (joint, aim, circles, mount, name, ...)
        * 'steer' nodes: the kingpins of steerable axles (empties called knuckle_*)
        * 'wheel' nodes: P.Wheel.* / P.Wheelset.Rail instances; those on one axle line share a node.  They turn about Y.
    posed(coll, {"tilt": 40})       a new collection with those joints moved and the followers (rams, links) updated

Nested items are flattened into the same tree, so rig names must be unique within one machine.
"""
import json
from math import radians, degrees, atan2, hypot, sqrt
import bpy
from mathutils import Matrix, Vector
from . import core

WHEELS = ("P.Wheel.Road", "P.Wheel.EM", "P.Wheelset.Rail", "P.Wheel.CraneRail")


class Node:
    def __init__(self, name, parent, local, rec=None, kind=None):
        self.name, self.parent, self.local, self.rec, self.kind = name, parent, local, rec or {}, kind
        self.meshes = []        # (mesh, matrix in this node, key of the kit item that owns it)
        self.radius = 0.0       # wheels
        self.level = None       # wheels: height of the axle
        self.rest = local.to_3x3().normalized().to_4x4()    # roll joints turn about the axis they were built with


class Tree:
    def __init__(self, coll):
        self.coll = coll
        self.nodes = [Node(coll.name, None, Matrix.Identity(4))]
        self.lights = []        # (light datablock, node index, matrix in that node)
        self.sockets = []       # (name, node index, matrix): the item's own ones
        self._walk(coll, 0, Matrix.Identity(4), top=True)

    def _walk(self, coll, base, M, top=False):
        key = coll.get("mvk_key", coll.name)
        done = {}               # object -> (node index, matrix in that node)
        order = []

        def place(ob):
            if ob in done:
                return done[ob]
            node, P = place(ob.parent) if ob.parent is not None else (base, M)
            local = P @ ob.matrix_basis
            rec = json.loads(ob["mvk"]) if "mvk" in ob else None
            short = ob.name.split(":")[-1]
            if rec is not None and "solver" not in rec:
                self.nodes.append(Node(rec.get("name", short), node, local, rec))
                node, local = len(self.nodes) - 1, Matrix.Identity(4)
            elif short.startswith("knuckle_") and ob.type == 'EMPTY' and ob.instance_type != 'COLLECTION':
                self.nodes.append(Node(short, node, local, None, 'steer'))
                node, local = len(self.nodes) - 1, Matrix.Identity(4)
            elif rec is not None:
                self.nodes[0].rec.setdefault("solvers", []).append(rec)
            done[ob] = (node, local)
            order.append(ob)
            return done[ob]

        for ob in coll.objects:
            place(ob)
        for ob in order:
            node, local = done[ob]
            if ob.type == 'MESH':
                self.nodes[node].meshes.append((ob.data, local, key))
            elif ob.type == 'LIGHT':
                self.lights.append((ob.data, node, local))
            elif ob.instance_type == 'COLLECTION' and ob.instance_collection:
                c = ob.instance_collection
                if c.get("mvk_key", "").startswith(WHEELS):
                    self._wheel(c, node, local)
                else:
                    self._walk(c, node, local)
            elif top and ob.name.split(":")[-1].startswith("socket."):
                self.sockets.append((ob.name.split(":")[-1][7:], node, local))

    def _wheel(self, coll, node, local):
        """Join the wheel to a wheel node on its axle line, or start one."""
        axis = local.to_3x3() @ Vector((0, 1, 0))
        centre = local.translation
        if abs(axis.normalized().y) < 0.999:             # cambered or on edge: leave it fixed
            return self._walk(coll, node, local)
        for i, n in enumerate(self.nodes):
            if n.kind == 'wheel' and n.parent == node and hypot(n.local.translation.x - centre.x,
                                                                n.local.translation.z - centre.z) < 0.01:
                break
        else:
            i = len(self.nodes)
            n = Node("wheel", node, Matrix.Translation((centre.x, 0, centre.z)), None, 'wheel')
            mn, mx = core.coll_bounds(coll)
            n.radius = (mx.x - mn.x) / 2 * local.to_scale().x
            self.nodes.append(n)
        self._walk(coll, i, n.local.inverted() @ local)

    def world(self):
        """Matrix of every node in item space."""
        out = []
        for n in self.nodes:            # parents come first
            out.append(n.local.copy() if n.parent is None else out[n.parent] @ n.local)
        return out

    def check(self):
        """List of mistakes in the rig records."""
        bad, names = [], {}
        for n in self.nodes[1:]:
            if n.kind:
                continue
            if n.name in names and (n.rec.get("joint") or n.rec.get("aim") or n.rec.get("name")):
                bad.append(f"two rigged objects are called '{n.name}'")
            names[n.name] = n
        for n in self.nodes[1:]:
            r = n.rec
            for t in [r.get("aim"), r.get("mount")] + [c[0] for c in r.get("circles", [])]:
                if t and t not in names:
                    bad.append(f"'{n.name}' refers to '{t}', which does not exist")
            j = r.get("joint")
            if j and j not in ("yaw", "pitch", "roll", "forward", "left", "up"):
                bad.append(f"'{n.name}': unknown joint kind '{j}'")
            if j and r.get("min") is not None and r.get("max") is not None:
                v = joint_value(n)
                if not r["min"] - 0.01 <= v <= r["max"] + 0.01:
                    bad.append(f"joint '{n.name}' stands at {v:.2f}, outside {r['min']} .. {r['max']}")
        for s in self.nodes[0].rec.get("solvers", []):
            refs = [v for k, v in s.items() if k in ("yaw", "tip", "trolley", "hoist") and isinstance(v, str)] + list(s.get("links", []))
            bad += [f"solver '{s['solver']}' refers to '{t}', which does not exist" for t in refs if t not in names]
        return bad


# ---------------------------------------------------------------- posing (the runtime version is game/src/rig.js)
def joint_value(n):
    j, L = n.rec["joint"], n.local
    if j in ("yaw", "pitch", "roll"):
        c = L.to_3x3().normalized()
        return degrees({"yaw": atan2(c[1][0], c[0][0]), "pitch": atan2(c[2][0], c[0][0]),
                        "roll": atan2(c[2][1], c[1][1])}[j])
    return L.translation[{"forward": 0, "left": 1, "up": 2}[j]]


def _set(n, v):
    j, t = n.rec["joint"], n.local.translation.copy()
    if j == "roll":
        n.local = Matrix.Translation(t) @ n.rest @ Matrix.Rotation(radians(v), 4, 'X')
    elif j in ("yaw", "pitch"):
        R = Matrix.Rotation(radians(-v if j == "pitch" else v), 4, {"yaw": 'Z', "pitch": 'Y'}[j])
        n.local = Matrix.Translation(t) @ R
    else:
        t[{"forward": 0, "left": 1, "up": 2}[j]] = v
        n.local = Matrix.Translation(t) @ n.local.to_3x3().to_4x4()


def pose(tree, values):
    by = {n.name: i for i, n in enumerate(tree.nodes) if not n.kind and i}
    for n in tree.nodes[1:]:                    # mounts ride on their target
        if n.rec.get("mount"):
            W = tree.world()
            t = by[n.rec["mount"]]
            n.local = W[t].inverted() @ W[tree.nodes.index(n)]
            n.parent = t
    if any(n.parent is not None and n.parent > i for i, n in enumerate(tree.nodes)):
        order, seen = [], set()                 # parents first again

        def visit(i):
            if i in seen:
                return
            if tree.nodes[i].parent is not None:
                visit(tree.nodes[i].parent)
            seen.add(i); order.append(i)
        for i in range(len(tree.nodes)):
            visit(i)
        new = {o: k for k, o in enumerate(order)}
        tree.nodes = [tree.nodes[i] for i in order]
        for n in tree.nodes:
            n.parent = None if n.parent is None else new[n.parent]
        tree.lights = [(l, new[i], m) for l, i, m in tree.lights]
        tree.sockets = [(l, new[i], m) for l, i, m in tree.sockets]
        by = {n.name: i for i, n in enumerate(tree.nodes) if not n.kind and i}
    for k, v in values.items():
        if k not in by or "joint" not in tree.nodes[by[k]].rec:
            raise ValueError(f"no joint '{k}'; there are {[n.name for n in tree.nodes if n.rec.get('joint')]}")
        _set(tree.nodes[by[k]], v)

    def inside(frame, name):                    # position of a node in another node's space
        W = tree.world()
        return (W[frame].inverted() @ W[by[name]]).translation
    for n in tree.nodes:
        if n.rec.get("circles"):
            (a, ra), (c, rc) = n.rec["circles"]
            p, q = inside(n.parent, a), inside(n.parent, c)
            dx, dz = q.x - p.x, q.z - p.z
            L = hypot(dx, dz) or 1e-6
            reach = min(max(L, abs(ra - rc) + 1e-4), ra + rc - 1e-4)
            along = (reach * reach + ra * ra - rc * rc) / (2 * reach)
            across = sqrt(max(0, ra * ra - along * along)) * n.rec["side"]
            n.local.translation = (p.x + (dx * along - dz * across) / L, n.local.translation.y, p.z + (dz * along + dx * across) / L)
    for n in tree.nodes:
        if n.rec.get("aim"):
            at = n.local.translation.copy()
            d = inside(n.parent, n.rec["aim"]) - at
            if d.length < 1e-6:
                continue
            x = d.normalized()
            y = (Vector((0, 1, 0)) - x * x.y).normalized()
            n.local = Matrix.Translation(at) @ Matrix((x, y, x.cross(y))).transposed().to_4x4()
            if n.rec.get("stretch"):
                n.local = n.local @ Matrix.Diagonal((d.length, 1, 1, 1))


def posed(coll, values):
    """Copy of an item (a plain collection of meshes) with some joints moved.  Prints its joints and mistakes."""
    tree = Tree(coll)
    for n in tree.nodes:
        if n.rec.get("joint"):
            r = n.rec
            print(f"MVK: joint {n.name:14s} {r['joint']:8s} at {joint_value(n):8.2f}   min {r.get('min')}  max {r.get('max')}  rate {r.get('rate')}")
    kinds = [n.kind for n in tree.nodes]
    print(f"MVK: {len(tree.nodes)} nodes, {kinds.count('wheel')} wheel axles, {kinds.count('steer')} steering knuckles, "
          f"solvers {tree.nodes[0].rec.get('solvers', [])}")
    for m in tree.check():
        print("MVK: RIG ERROR", m)
    pose(tree, values)
    out = bpy.data.collections.new(coll.name + "@" + ",".join(f"{k}={v:g}" for k, v in values.items()))
    for n, W in zip(tree.nodes, tree.world()):
        for me, M, _ in n.meshes:
            ob = bpy.data.objects.new("posed", me)
            ob.matrix_basis = W @ M
            out.objects.link(ob)
    return out


def flatten(coll):
    return Tree(coll)
