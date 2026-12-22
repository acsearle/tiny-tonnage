"""mvk.render -- clay render setup, orthographic camera fitting and preview contact sheets."""
import bpy, math, os
import numpy as np
from mathutils import Vector, Matrix
from . import core

VIEWS = {
    # name: direction the camera LOOKS along
    "iso_front_left":  (-1.0, -1.0, -0.82),   # sees front (+X) and left (+Y) faces: classic game dimetric
    "iso_rear_right":  (1.0, 1.0, -0.82),
    "side":  (0.0, 1.0, 0.0),                 # looking at the RIGHT side (-Y), front of vehicle to the right
    "front": (-1.0, 0.0, 0.0),
    "top":   (0.0, 0.0, -1.0),
}


def setup_workbench(scene, clay=False, outline=True):
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'SINGLE' if clay else 'MATERIAL'
    sh.single_color = (0.80, 0.78, 0.74)
    sh.show_cavity = True
    sh.cavity_type = 'BOTH'
    sh.cavity_ridge_factor = 1.0
    sh.cavity_valley_factor = 1.2
    sh.curvature_ridge_factor = 1.0
    sh.curvature_valley_factor = 1.2
    sh.show_shadows = True
    sh.shadow_intensity = 0.35
    sh.show_object_outline = outline
    sh.object_outline_color = (0.1, 0.1, 0.1)
    scene.display.light_direction = (0.45, 0.35, 0.82)
    scene.display.shadow_focus = 0.6
    try:
        scene.display.render_aa = '8'
    except Exception:
        pass
    if scene.world is None:
        scene.world = bpy.data.worlds.new("MVK.World")
    scene.world.color = (0.62, 0.64, 0.67)
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'PNG'


CLAY = (0.62, 0.60, 0.56, 1.0)


def setup_cycles(scene, clay=True, samples=48):
    """Clay render with Cycles: soft sun + sky fill.  clay=True paints every kit material the same clay
    colour (labels and ground keep theirs); clay=False restores the coarse tints."""
    try:
        scene.render.engine = 'CYCLES'
    except TypeError:
        import addon_utils
        addon_utils.enable("cycles")
        scene.render.engine = 'CYCLES'
    cy = scene.cycles
    cy.samples = samples
    cy.use_denoising = True
    cy.max_bounces = 3
    cy.diffuse_bounces = 2
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for dv in prefs.devices:
            dv.use = True
        cy.device = 'GPU'
    except Exception:
        cy.device = 'CPU'
    for key, col in core.MATS.items():
        m = core.material(key)
        c = CLAY if clay else col
        m.diffuse_color = c
        bsdf = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
        if bsdf:
            bsdf.inputs["Base Color"].default_value = c
            bsdf.inputs["Roughness"].default_value = 0.85
    for name, col in (("MVK.Ground", (0.42, 0.44, 0.47, 1)), ("MVK.Label", (0.08, 0.08, 0.09, 1)), ("MVK.Water", (0.25, 0.40, 0.52, 1))):
        m = bpy.data.materials.get(name)
        if m:
            m.use_nodes = True
            bsdf = m.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = col
                bsdf.inputs["Roughness"].default_value = 0.95
    if scene.world is None:
        scene.world = bpy.data.worlds.new("MVK.World")
    w = scene.world
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.85, 0.90, 1.0, 1)
        bg.inputs[1].default_value = 0.55
    sun = bpy.data.objects.get("MVK.Sun")
    if sun is None:
        sun = bpy.data.objects.new("MVK.Sun", bpy.data.lights.new("MVK.Sun", 'SUN'))
        st = bpy.data.collections.get("MVK.Stage")
        (st or scene.collection).objects.link(sun)
    sun.data.energy = 2.2
    sun.data.angle = math.radians(3.0)
    sun.data.color = (1.0, 0.96, 0.9)
    # light comes from camera-left, fairly high: shadows fall to screen right and stay short
    sun.rotation_euler = Vector((-0.25, 1.0, -1.25)).normalized().to_track_quat('-Z', 'Y').to_euler()
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'


def _corners(mn, mx):
    return [Vector((x, y, z)) for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]


def fit_ortho(cam, mn, mx, direction, aspect, margin=1.08):
    """Aim orthographic camera along `direction` and frame the box mn..mx.  Returns (width, height) in m."""
    d = Vector(direction).normalized()
    up = 'Y' if abs(d.z) < 0.999 else 'X'
    q = d.to_track_quat('-Z', 'Y') if abs(d.z) < 0.999 else Vector((0, 0, -1)).to_track_quat('-Z', 'Y')
    R = q.to_matrix()
    Ri = R.inverted()
    pts = [Ri @ p for p in _corners(mn, mx)]
    xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
    w = (max(xs) - min(xs)) or 0.1
    h = (max(ys) - min(ys)) or 0.1
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    dist = max(zs) + (max(zs) - min(zs)) + 50.0
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = max(w, h * aspect) * margin
    cam.data.clip_start = 0.1
    cam.data.clip_end = (dist - min(zs)) * 1.5 + 200
    cam.matrix_world = Matrix.Translation(R @ Vector((cx, cy, dist))) @ R.to_4x4()
    return w, h


def _load_px(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)


def _save_px(a, path):
    h, w, _ = a.shape
    img = bpy.data.images.new("mvk_sheet", w, h, alpha=True)
    img.pixels.foreach_set(a.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


def preview_scene(colls, spacing=1.5, human=True):
    """New scene containing instances of colls in a row along -Y... returns (scene, mn, mx)."""
    scene = bpy.data.scenes.new("MVK.Preview")
    cam = bpy.data.objects.new("MVK.PreviewCam", bpy.data.cameras.new("MVK.PreviewCam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    y = 0.0
    MN, MX = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for c in colls:
        mn, mx = core.coll_bounds(c)
        ob = bpy.data.objects.new("show:" + c.name, None)
        ob.instance_type = 'COLLECTION'
        ob.instance_collection = c
        y -= mx.y
        ob.location = (0, y, 0)
        scene.collection.objects.link(ob)
        for i in range(3):
            MN[i] = min(MN[i], mn[i] + ob.location[i]); MX[i] = max(MX[i], mx[i] + ob.location[i])
        y += mn.y - spacing
    if human and "P.Ref.Human" in core.REGISTRY:
        hc = core.REGISTRY["P.Ref.Human"].build()
        ob = bpy.data.objects.new("show:human", None)
        ob.instance_type = 'COLLECTION'
        ob.instance_collection = hc
        ob.location = (MX.x - 0.3, MX.y + 0.8, min(0.0, MN.z))
        scene.collection.objects.link(ob)
        MX.y = max(MX.y, ob.location.y + 0.3); MX.z = max(MX.z, ob.location.z + 1.8)
    # ground
    gm = bpy.data.meshes.new("MVK.PreviewGround")
    s = max(MX.x - MN.x, MX.y - MN.y, 5) * 6
    cx, cy = (MN.x + MX.x) / 2, (MN.y + MX.y) / 2
    z = min(MN.z, 0.0) - 0.002
    gm.from_pydata([(cx - s, cy - s, z), (cx + s, cy - s, z), (cx + s, cy + s, z), (cx - s, cy + s, z)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("MVK.PreviewGround", gm)
    gmat = bpy.data.materials.get("MVK.Ground") or bpy.data.materials.new("MVK.Ground")
    gmat.diffuse_color = (0.66, 0.67, 0.68, 1)
    gm.materials.append(gmat)
    scene.collection.objects.link(g)
    return scene, MN, MX


def render_sheet(colls, path, cell=(640, 480), clay=False, px_per_m=10.0, human=True):
    """3x2 contact sheet: iso front-left, iso rear-right, game-scale (px_per_m, nearest-upscaled) /
    side, front, top.  Returns the path."""
    scene, mn, mx = preview_scene(colls, human=human)
    setup_workbench(scene, clay=clay)
    cam = scene.camera
    cw, ch = cell
    tmp = bpy.app.tempdir
    tiles = []

    def shot(view, res, outline=True):
        scene.render.resolution_x, scene.render.resolution_y = res
        scene.render.resolution_percentage = 100
        scene.display.shading.show_object_outline = outline
        w, h = fit_ortho(cam, mn, mx, VIEWS[view], res[0] / res[1])
        p = os.path.join(tmp, f"mvk_{view}_{res[0]}.png")
        scene.render.filepath = p
        bpy.ops.render.render(write_still=True, scene=scene.name)
        return _load_px(p), w, h

    order = ["iso_front_left", "iso_rear_right", "GAME", "side", "front", "top"]
    for v in order:
        if v != "GAME":
            tiles.append(shot(v, cell)[0])
            continue
        # true game scale: px_per_m pixels per metre, then nearest-neighbour upscale to fill the cell
        d = Vector(VIEWS["iso_front_left"]).normalized()
        w, h = fit_ortho(cam, mn, mx, VIEWS["iso_front_left"], cw / ch, margin=1.0)
        W = max(8, int(math.ceil(w * px_per_m)) + 4); H = max(8, int(math.ceil(h * px_per_m)) + 4)
        k = max(1, min(cw // W, ch // H))
        if W > cw or H > ch:
            tiles.append(shot("iso_front_left", cell, outline=False)[0])
            continue
        scene.render.resolution_x, scene.render.resolution_y = W, H
        scene.display.shading.show_object_outline = False
        fit_ortho(cam, mn, mx, VIEWS["iso_front_left"], W / H, margin=1.0)
        cam.data.ortho_scale = max(W, H) / px_per_m
        p = os.path.join(tmp, "mvk_game.png")
        scene.render.filepath = p
        bpy.ops.render.render(write_still=True, scene=scene.name)
        a = _load_px(p)
        a = np.repeat(np.repeat(a, k, axis=0), k, axis=1)
        t = np.empty((ch, cw, 4), dtype=np.float32); t[:] = (0.25, 0.25, 0.27, 1.0)
        oy, ox = (ch - a.shape[0]) // 2, (cw - a.shape[1]) // 2
        t[oy:oy + a.shape[0], ox:ox + a.shape[1]] = a
        tiles.append(t)
    top = np.concatenate(tiles[0:3], axis=1)
    bot = np.concatenate(tiles[3:6], axis=1)
    sheet = np.concatenate([bot, top], axis=0)     # image rows are bottom-up
    sheet[ch - 1:ch + 1, :, :3] = 0.1
    sheet[:, cw - 1:cw + 1, :3] = 0.1
    sheet[:, 2 * cw - 1:2 * cw + 1, :3] = 0.1
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    _save_px(sheet, os.path.abspath(path))
    for ob in list(scene.collection.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.scenes.remove(scene)
    return path
