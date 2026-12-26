"""Headless preview of kit items.

  B=/Applications/Blender.app/Contents/MacOS/Blender
  $B -b --factory-startup -P preview.py -- --list [substring]
  $B -b --factory-startup -P preview.py -- V.Truck.Rigid "P.Track.Crawler(length=9,width=1.6)" ...
  $B -b --factory-startup -P preview.py -- --row out/previews/axles.png P.Axle.Truck "P.Axle.Truck(dual=False)"
  $B -b --factory-startup -P preview.py -- --module mvk.parts.cabs        (every show-config of a module)

Each item is rendered to out/previews/<name>.png as a 3x2 sheet:
   iso front-left | iso rear-right | TRUE GAME SCALE (10 px/m, pixel-doubled)
   right side     | front          | top
A 1.8 m figure stands at the front-left for scale.  Lines starting 'MVK:' report size, tris, sockets.
Options: --clay (single colour), --no-human, --out DIR
   --pose "tilt=40,slew=-90"   move the item's joints first, followers included (mvk/flatten.py); also lists its
                               joints, checks its rig records, and names the file <name>@<pose>.png
"""
import sys, os, ast, re, json
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import bpy
from mvk import core, render

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def parse(spec):
    m = re.match(r"^([^()]+)(?:\((.*)\))?$", spec.strip())
    key, args = m.group(1), m.group(2)
    kw = {}
    if args:
        tree = ast.parse(f"f({args})", mode="eval").body
        for k in tree.keywords:
            try:
                kw[k.arg] = ast.literal_eval(k.value)
            except Exception:
                kw[k.arg] = ast.unparse(k.value)      # bare word -> string
    return key, kw


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    core.discover()
    for where, tb in core.ERRORS:
        print(f"MVK: ERROR {where}\n{tb}")
    opts = dict(clay=False, human=True, out=os.path.join(ROOT, "out", "previews"), row=None, module=[], pose=None)
    names = []
    it = iter(argv)
    for a in it:
        if a == "--list":
            sub = next(it, "")
            for k in sorted(core.REGISTRY):
                r = core.REGISTRY[k]
                if sub in k or sub in r.module:
                    print(f"MVK: {k:34s} {r.module:28s} params={r.defaults} show={r.show}")
            return
        elif a == "--clay": opts["clay"] = True
        elif a == "--no-human": opts["human"] = False
        elif a == "--out": opts["out"] = next(it)
        elif a == "--pose": opts["pose"] = next(it)
        elif a == "--row": opts["row"] = next(it)
        elif a == "--module": opts["module"].append(next(it))
        else: names.append(a)
    todo = []
    if opts["module"]:
        for k in sorted(core.REGISTRY):
            r = core.REGISTRY[k]
            if r.module in opts["module"]:
                todo += [(k, kw) for kw in r.show]
    todo += [parse(n) for n in names]
    built, failed = [], 0
    for key, kw in todo:
        if key not in core.REGISTRY:
            print(f"MVK: ERROR unknown item {key}"); failed += 1; continue
        try:
            c = core.REGISTRY[key].build(**kw)
        except Exception:
            import traceback
            print(f"MVK: ERROR building {key} {kw}\n{traceback.format_exc()}"); failed += 1; continue
        mn, mx = core.coll_bounds(c)
        d = mx - mn
        print("MVK: %s  size L=%.2f W=%.2f H=%.2f  min=(%.2f,%.2f,%.2f) max=(%.2f,%.2f,%.2f)  tris=%d  sockets=%s" % (
            c.name, d.x, d.y, d.z, *mn, *mx, c.get("mvk_tris", 0),
            {k: tuple(round(x, 2) for x in m.translation) for k, m in core.sockets(c).items()}))
        if opts["pose"] is not None:
            from mvk import flatten
            values = {k: float(v) for k, v in (p.split("=") for p in opts["pose"].split(",") if p)}
            c = flatten.posed(c, values)
        built.append(c)
    if opts["row"]:
        if built:
            print("MVK: wrote", render.render_sheet(built, opts["row"], clay=opts["clay"], human=opts["human"]))
    else:
        for c in built:
            fn = re.sub(r"[^A-Za-z0-9_.=,()-]", "_", c.name) + ".png"
            print("MVK: wrote", render.render_sheet([c], os.path.join(opts["out"], fn), clay=opts["clay"], human=opts["human"]))
    if failed:
        sys.exit(1)


main()
