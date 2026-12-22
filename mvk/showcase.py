"""mvk.showcase -- lays the whole kit out as rows: parts nearest the camera, then assemblies, then
vehicles (then scenarios), each sorted small -> large away from the viewpoint.

Scene structure produced:
    MVK.Library                (excluded from the view layer: the definitions)
        MVK.Parts / MVK.Parts.<Family> / P.*
        MVK.Assemblies / ... / A.*
        MVK.Vehicles / ... / V.*
    MVK.Showcase
        MVK.Showcase.Parts        instance empties "show:P.*"
        MVK.Showcase.Assemblies   instance empties "show:A.*"
        MVK.Showcase.Vehicles     instance empties "show:V.*"
        MVK.Showcase.Scenery      instance empties "show:P.Scenery.*"
        MVK.Showcase.Scenarios    instance empties "show:S.*"
        MVK.Showcase.Labels       text labels lying on the ground
    MVK.Stage                  ground, cameras
Layout is a "parking lot": every item faces +X; items sit side by side along Y; rows recede along -X.
The camera looks along (-1,-1,-0.82), so +X/+Y is near and small things go there.
"""
import bpy, math
from mathutils import Vector
from . import core, render

KIND_ORDER = "PAVYS"      # Y = scenery parts (P.Scenery.*), shown in their own band
KIND_NAME = {"P": "Parts", "A": "Assemblies", "V": "Vehicles", "Y": "Scenery", "S": "Scenarios"}


def _band(it):
    return "Y" if it.key.startswith("P.Scenery") else it.kind
BAND_ASPECT = 0.9      # band depth / row length aimed for when wrapping rows     # target row length (m) before wrapping


def _size(c):
    d = core.dims(c)
    return max(d.x, d.y * 1.5, d.z)


def _label(text, loc, size, coll):
    """Text lying on the ground in front of an item, reading towards it (along -X) for the iso camera."""
    cu = bpy.data.curves.new("label:" + text.replace("\n", ""), 'FONT')
    cu.body = text
    cu.size = size
    cu.align_x = 'RIGHT'
    ob = bpy.data.objects.new("label:" + text.replace("\n", ""), cu)
    ob.location = loc
    ob.rotation_euler = (0, 0, math.radians(180))
    lm = bpy.data.materials.get("MVK.Label") or bpy.data.materials.new("MVK.Label")
    lm.diffuse_color = (0.12, 0.12, 0.13, 1)
    cu.materials.append(lm)
    coll.objects.link(ob)
    return ob


def _lab_text(c):
    """Long parametric names are split over two lines: name / (params)."""
    n = c.name
    if len(n) > 30 and "(" in n:
        i = n.index("(")
        return n[:i] + "\n" + n[i:]
    return n


def _gap(c):
    d = core.dims(c)
    return 0.8 + 0.2 * d.y + 0.45 * d.z      # tall things hide their neighbours in the iso view


def layout(built, labels=True, kind_gap=12.0):
    """built: [(Item, Collection)].  Returns dict kind -> (min, max) bounds of that band, and overall."""
    scene = bpy.context.scene
    show = core._ensure_coll("MVK.Showcase", scene.collection)
    lab = core._ensure_coll("MVK.Showcase.Labels", show)
    bands = {}
    x_front = 0.0            # nearest edge of the next row (rows recede towards -X)
    for kind in KIND_ORDER:
        items = []
        seen = set()
        for it, c in built:
            if _band(it) == kind and c.name not in seen and "hidden" not in it.tags and "ref" not in it.tags:
                seen.add(c.name); items.append(c)
        if not items:
            continue
        kc = core._ensure_coll("MVK.Showcase." + KIND_NAME[kind], show)
        items.sort(key=_size)
        # wrap into rows; pick the row length that makes the band roughly as deep as it is wide
        def pack(T):
            rows, cur, cur_len = [], [], 0.0
            for c in items:
                w = core.dims(c).y
                if cur and cur_len + w > T:
                    rows.append(cur); cur, cur_len = [], 0.0
                cur.append(c); cur_len += w + _gap(c)
            if cur:
                rows.append(cur)
            return rows

        def depth(rows):
            return sum(max(core.dims(c).x for c in r) * 1.25 + 4.0 for r in rows)
        T = min((60.0 * 1.15 ** i for i in range(22)), key=lambda t: abs(depth(pack(t)) - BAND_ASPECT * t))
        rows = pack(T)
        bmn, bmx = Vector((1e9,) * 3), Vector((-1e9,) * 3)
        for ri, row in enumerate(rows):
            rmn, rmx = Vector((1e9,) * 3), Vector((-1e9,) * 3)
            depth = max(core.dims(c).x for c in row)
            ws = sorted(core.dims(c).y for c in row)
            ls = max(0.16, min(1.6, ws[len(ws) // 2] * 0.2))            # one text size per row
            lab_h = (max(max(len(t) for t in _lab_text(c).split("\n")) for c in row) * 0.52 * ls + 0.5) / 1.6 if labels else 0.5
            y = sum(core.dims(q).y + _gap(q) for q in row) / 2     # centre rows on y=0
            for c in row:
                mn, mx = core.coll_bounds(c)
                d = mx - mn
                gap = _gap(c)
                # item's front (max x) sits at the row's front line, its +Y side at the current y
                loc = Vector((x_front - mx.x, y - mx.y, -min(mn.z, 0.0) if kind != "S" else 0.0))
                ob = bpy.data.objects.new("show:" + c.name, None)
                ob.instance_type = 'COLLECTION'
                ob.instance_collection = c
                ob.empty_display_size = 0.3
                ob.location = loc
                kc.objects.link(ob)
                for i in range(3):
                    bmn[i] = min(bmn[i], mn[i] + loc[i]); bmx[i] = max(bmx[i], mx[i] + loc[i])
                    rmn[i] = min(rmn[i], mn[i] + loc[i]); rmx[i] = max(rmx[i], mx[i] + loc[i])
                if labels:
                    _label(_lab_text(c), (x_front + 0.3 + 0.03 * depth, y - d.y / 2 - ls * 0.3, 0.01), ls, lab)
                y -= d.y + gap
            rmx.x += lab_h * 1.6 + 0.6
            bands[f"{kind}.{ri + 1:02d}"] = (rmn, rmx)
            x_front -= depth + lab_h * 1.6 + 1.5 + 0.2 * depth
        bmx.x += 3.0
        bands[kind] = (bmn, bmx)
        x_front -= kind_gap
    return bands


def _vname(k):
    """'P' -> 'Parts', 'P.03' -> 'Parts.03', 'All' -> 'All'."""
    a, _, b = k.partition(".")
    return KIND_NAME.get(a, a) + (("." + b) if b else "")


def stage(bands):
    scene = bpy.context.scene
    st = core._ensure_coll("MVK.Stage", scene.collection)
    if not bands:
        bands = {"P": (Vector((-1, -1, 0)), Vector((1, 1, 1)))}
    mn = Vector([min(b[0][i] for b in bands.values()) for i in range(3)])
    mx = Vector([max(b[1][i] for b in bands.values()) for i in range(3)])
    s = max(mx.x - mn.x, mx.y - mn.y) * 3 + 50
    c = (mn + mx) / 2
    gm = bpy.data.meshes.new("MVK.Ground")
    gm.from_pydata([(c.x - s, c.y - s, -0.003), (c.x + s, c.y - s, -0.003), (c.x + s, c.y + s, -0.003), (c.x - s, c.y + s, -0.003)], [], [(0, 1, 2, 3)])
    gmat = bpy.data.materials.get("MVK.Ground") or bpy.data.materials.new("MVK.Ground")
    gmat.diffuse_color = (0.66, 0.67, 0.68, 1)
    gm.materials.append(gmat)
    st.objects.link(bpy.data.objects.new("MVK.Ground", gm))
    cams = {}
    views = dict(bands)
    views["All"] = (mn, mx)
    for k, (a, b) in views.items():
        name = "MVK.Cam." + _vname(k)
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        st.objects.link(cam)
        cams[k] = (cam, a, b)
    return cams


def render_views(cams, outdir, width=3840, clay=True, max_h=4320, engine="CYCLES", only=None):
    import os
    scene = bpy.context.scene
    if engine == "CYCLES":
        render.setup_cycles(scene, clay=clay)
    else:
        render.setup_workbench(scene, clay=clay, outline=False)
    os.makedirs(outdir, exist_ok=True)
    out = []
    d = Vector(render.VIEWS["iso_front_left"])
    for k, (cam, a, b) in cams.items():
        if only and not any(k.startswith(o) for o in only):
            continue
        w, h = render.fit_ortho(cam, a, b, d, 1.0)
        aspect = max(0.8, min(4.0, w / h))
        is_row = "." in k
        W = width if not is_row else int(width * 0.75)
        scene.render.resolution_x = W
        scene.render.resolution_y = max(400, min(max_h, int(W / aspect)))
        scene.render.resolution_percentage = 100
        render.fit_ortho(cam, a, b, d, scene.render.resolution_x / scene.render.resolution_y, margin=1.04)
        scene.camera = cam
        p = os.path.join(outdir, f"showcase_{_vname(k).lower()}{'' if clay else '_tint'}.png")
        scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        out.append(p)
    return out
