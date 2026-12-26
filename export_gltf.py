"""Export the built showcase to glTF for the viewer.

    /Applications/Blender.app/Contents/MacOS/Blender -b out/modular_vehicles.blend -P export_gltf.py

Run build.py first (`-- --no-render` is enough).  Writes out/gltf/mvk.glb; the .blend is not modified.

Node tree in the file:  <band> / show:<item> / nested instances...
with <band> = MVK.Showcase.Parts, .Assemblies, .Vehicles, .Scenery, .Scenarios.  Meshes are shared between
instances, so the file holds each unique mesh once.  Ground, cameras, labels and socket empties are left
out: the viewer makes its own ground and gets names from the nodes.
"""
import os, sys, time
import bpy

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from mvk import core

OUT = os.path.join(ROOT, "out", "gltf", "mvk.glb")


def main():
    t0 = time.time()
    show = bpy.data.collections["MVK.Showcase"]
    drop = set(bpy.data.collections["MVK.Showcase.Labels"].objects) | set(bpy.data.collections["MVK.Stage"].objects)
    # sockets are build-time attachment points; thousands of empty nodes otherwise
    parents = {o.parent for o in bpy.data.objects}      # (o.children scans every object: quadratic)
    drop |= {o for o in bpy.data.objects if ":socket." in o.name and o not in parents and not o.instance_collection}
    bpy.data.batch_remove(list(drop))
    # one parent node per band, so the viewer can group items
    for band in show.children:
        if band.objects:
            root = bpy.data.objects.new(band.name, None)
            items = list(band.objects)
            band.objects.link(root)
            for ob in items:
                ob.parent = root
    # a clay render leaves every material clay-coloured in the .blend: put the kit colours back
    for key, rgba in core.MATS.items():
        m = bpy.data.materials.get("MVK." + key.capitalize())
        bsdf = m and m.node_tree and m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    print(f"MVK: prepared in {time.time() - t0:.1f}s", flush=True)
    bpy.ops.export_scene.gltf(
        filepath=OUT, export_format='GLB', export_yup=True,
        use_visible=True,      # skips the excluded MVK.Library, whose items arrive through the instances
        export_apply=False, export_animations=False, export_skins=False, export_morph=False,
        export_extras=True,   # rig records (Builder.rig)
        export_texcoords=False, export_cameras=False,
        export_lights=True, export_import_convert_lighting_mode='SPEC')   # KHR_lights_punctual, in candela
    print(f"MVK: exported {OUT} ({os.path.getsize(OUT) / 1e6:.1f} MB) in {time.time() - t0:.1f}s")


main()
