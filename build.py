"""Regenerate the whole kit.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P build.py -- [options]

    --no-render      build + save only
    --tint           also render with the per-material clay tints
    --no-labels      no text labels
    --width N        render width in px (default 3840)
    --workbench      fast Workbench clay instead of Cycles
    --only A,P.01    only render views whose key starts with one of these (All, P, A, V, S, P.01 ...)

Writes out/modular_vehicles.blend and out/renders/showcase_*.png.
Can also be run inside an interactive Blender (Text editor / MCP): it clears previous kit data first.
"""
import sys, os, time
ROOT = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
for k in [k for k in sys.modules if k == "mvk" or k.startswith("mvk.")]:
    del sys.modules[k]          # always rebuild from current source
import bpy
from mvk import core, render, showcase

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def main():
    t0 = time.time()
    if bpy.app.background:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for c in list(bpy.data.collections):
            bpy.data.collections.remove(c)
    core.reset()
    for o in list(bpy.data.objects):
        if o.name.startswith(("show:", "label:", "MVK.")):
            bpy.data.objects.remove(o, do_unlink=True)
    core.discover()
    built = core.build_all()
    bands = showcase.layout(built, labels="--no-labels" not in argv)
    cams = showcase.stage(bands)
    core.exclude_from_view_layer(core.LIB, True)
    render.setup_workbench(bpy.context.scene, clay=True, outline=False)
    bpy.context.scene.camera = cams["All"][0]
    for k, (cam, a, b) in cams.items():
        print("MVK: view %-6s min=(%.1f,%.1f,%.1f) max=(%.1f,%.1f,%.1f)" % (k, *a, *b))
    counts = {k: sum(1 for it, _ in built if it.kind == k) for k in "PAVS"}
    print(f"MVK: built {counts} in {time.time() - t0:.1f}s; total instanced tris in showcase = "
          f"{sum(c.get('mvk_tris', 0) for _, c in built)}")
    for where, tb in core.ERRORS:
        print(f"MVK: ERROR {where}\n{tb}")
    out = os.path.join(ROOT, "out")
    os.makedirs(out, exist_ok=True)
    if "--no-render" not in argv:
        width = int(argv[argv.index("--width") + 1]) if "--width" in argv else 3840
        engine = "WORKBENCH" if "--workbench" in argv else "CYCLES"
        only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else None
        for p in showcase.render_views(cams, os.path.join(out, "renders"), width=width, clay=True, engine=engine, only=only):
            print("MVK: wrote", p)
        if "--tint" in argv:
            for p in showcase.render_views(cams, os.path.join(out, "renders"), width=width, clay=False, engine=engine, only=only):
                print("MVK: wrote", p)
        bpy.context.scene.camera = cams["All"][0]
    # Viewport defaults for wandering the scene: a clip range that suits
    # 1 m .. 6 km (the stock 0.01 m near plane z-fights badly at this scale)
    # and no socket / instance empties drawn (Overlays > Extras brings them back).
    for scr in bpy.data.screens:
        for a in scr.areas:
            for s in a.spaces:
                if s.type == 'VIEW_3D':
                    s.clip_start, s.clip_end = 1.0, 6000.0
                    s.overlay.show_extras = False
                    s.overlay.show_relationship_lines = False
                    s.overlay.show_floor = False
                    s.overlay.show_axis_x = s.overlay.show_axis_y = False
    if bpy.app.background:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "modular_vehicles.blend"))
        print("MVK: saved", os.path.join(out, "modular_vehicles.blend"))


main()
