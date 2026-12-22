IMPLEMENTS FAMILY REFERENCE (after review fixes)
Files: /Users/antony/projects/modular-vehicles/mvk/parts/implements.py, /Users/antony/projects/modular-vehicles/mvk/assemblies/arms.py
Previews: /Users/antony/projects/modular-vehicles/out/previews/ (all show configs plus extra parameter sets re-rendered and inspected; all 21 parts and 5 assemblies build).

All four major review issues are fixed, and every minor one except the loader bellcrank proportions, where I departed from the reviewer's suggested numbers (see A.Arm.Loader). Stroke ratios quoted below are from an offline re-solve of the same pin geometry, not read back from the built meshes.

CHANGES THAT AFFECT VEHICLE AUTHORS (registry names unchanged)
- P.Boom.Excavator "ram_stick" moved to the front leg ahead of the bend: (0.528, 0, 0.257)*length, i.e. (3.01, 0, 1.47) at 5.7.
- P.Arm.Loader "ram" moved to (2.00, 0, -0.115)*s and "crank" to (1.53, 0, 0.46)*s, with s = length/3.2. The crank is now the cross-tube axis.
- P.Bellcrank.Loader re-proportioned: "ram" (0.80, 0, 0)*size, "link" (-0.856, 0, -0.278)*size.
- P.Bucket.Loader "link" moved to (-0.07, 0, 0.45)*scale; new `scale` parameter.
- A.Arm.Loader frame pins moved: "ram_lift_base" (0, ±0.6, -0.85)*s (was (-0.30, -1.10)); "ram_tilt_base" (0.15, 0, 0.10)*s (was (-0.90, 0.05)). Full lift is now +36 deg (was +42).
- P.Ripper.Dozer default lift is now 1.0 (was 0.85); the single shank is smaller (1.05x, was 1.25x); raise range is -20..+32 deg.
- A.Arm.Backhoe clamps: boom_angle -18..65 (was -25), stick_angle -150..-30 (was -155).
- New parameters: P.Bucket.Shovel `scale`; P.Blade.Dozer `push_spacing`, `lift_y`; P.Mast.Drill `section`; A.Blade.Dozer `spacing`, `lift_base_x`, `lift_base_y`, `lift_base_z`.

CONVENTIONS
- Booms, sticks and arms: origin at the hinge pin (axis Y), member along +X in the XZ plane. Pose with rot=(0, -angle, 0).
- All sockets are on the centreline (y=0) unless stated. Paired rams sit at the ±y given.
- Angles are in degrees, positive = up (counter-clockwise seen from the right side).
- Assembly rams are glue geometry spanning pin to pin. Frame-side pins are exported as "ram_*_base*" sockets; the vehicle must put lugs there.

PARTS (mvk.parts.implements)

Backhoe front
- P.Ram.Hydraulic — ram_hydraulic(length=2.0, r=0.09, extend=0.5). Origin barrel-end pin, along +X. Socket "tip" (length, 0, 0). 172 tris.
- P.Boom.Excavator — boom_excavator(length=5.7). Banana boom; scales with length/5.7. Extent (5.7): x -0.26..5.96, y ±0.59, z -0.27..1.56. Sockets: "tip" (L, 0, 0); "ram_boom" (2.36, 0, 0.78), pair at y ±0.45s; "ram_stick" (3.01, 0, 1.47). 328 tris.
- P.Stick.Excavator — stick_excavator(length=2.9). s = length/2.9; +Z is the outer face. Extent: x -0.74..3.06, y ±0.32, z -0.31..0.84. Sockets: "tip" (L, 0, 0); "ram_stick" (-0.58, 0, 0.42)s; "ram_bucket" (0.42, 0, 0.74)s; "link" (L-0.40s, 0, 0.08s). 244 tris.
- P.Bucket.Excavator — bucket_excavator(width=1.2, radius=1.5). Origin hinge pin; teeth on +X at (radius, 0, 0); bowl to +Z. rot 0 = fully open on a horizontal stick; curling is a negative angle. Extent: x -0.34..1.49, y ±(width/2+0.07), z -0.19..0.83. Sockets: "link" (-0.27, 0, 0.27)*radius/1.5; "tip" (radius, 0, 0). About 344 tris; 4/5/6 teeth by width.

Face shovel front (mining size)
- P.Boom.Shovel — boom_shovel(length=7.0). Now has a forked foot, proud flange plates, bend doublers and r=0.3 side bosses. s = length/7. Extent: x -0.58..7.52, y ±1.10, z -0.76..1.53. Sockets: "tip"; "ram_boom" (3.5, 0, -0.29)s, pair at y ±0.95s; "ram_stick" (1.4, 0, -0.62)s, pair at y ±0.4s. 544 tris.
- P.Stick.Shovel — stick_shovel(length=4.5). s = length/4.5. Extent: x -0.60..4.84, y ±0.93, z -0.83..0.88. Sockets: "tip"; "ram_stick" (1.62, 0, -0.68)s, pair at y ±0.4s; "ram_bucket" (0.5, 0, 0.74)s, pair at y ±0.76s. 228 tris.
- P.Bucket.Shovel — bucket_shovel(width=3.5, scale=1.0). Origin at the heel hinge pin; floor 0.35*scale below the pin along +X; back wall along +Z. `scale` scales the profile, ears and lugs; use stick/4.5. Extent (3.5, 1): x -0.42..3.45, y ±2.00, z -0.44..2.38. Sockets: "ram_bucket" (-0.25, 0, 1.6)*scale, pair at y ±0.75*scale; "tip" (3.42, 0, -0.4)*scale. 572 tris.

Material handler front
- P.Boom.MaterialHandler — boom_material_handler(length=8.0). s = sqrt(length/8). Extent: x -0.31..8.25, y ±0.53, z -0.27..0.94. Sockets: "tip"; "ram_boom" (2.70, 0, -0.06), pair at y ±0.42s; "ram_stick" (4.42, 0, -0.13), single. 360 tris.
- P.Stick.MaterialHandler — stick_material_handler(length=6.0). Extent: x -0.27..6.16, y ±0.31, z -0.28..0.81. Sockets: "tip" (hang tools here, unrotated); "ram_stick" (1.17, 0, -0.16). 216 tris.
- P.Grapple.OrangePeel — grapple_orange_peel(tines=5, opening=0.6). Origin top suspension pin, hangs -Z. Diameter 2.2 closed to 3.4 open; z down to -2.48. Socket "grab" (0, 0, -2.2). About 1,010 tris.
- P.Grapple.Clamshell — grapple_clamshell(width=1.3, opening=0.35). x ±1.26 (open ±1.45), y ±0.69, z -2.37..0.09. Socket "grab" (0, 0, -2.2). 592 tris.
- P.Magnet — magnet(d=1.5). z -1.75..0.07. Socket "grab" (0, 0, -1.75). 486 tris.

Wheel loader front
- P.Bucket.Loader — bucket_loader(width=3.0, teeth=True, pin_spacing=1.2, scale=1.0). Origin lower hinge pin line; floor 0.36*scale below the pin. Extent: x -0.17..1.82, y ±(width/2+0.06), z -0.37..1.21. Sockets: "link" (-0.07, 0, 0.45)*scale; "tip" (1.62, 0, -0.34)*scale. 468 tris.
- P.Arm.Loader — arm_loader(length=3.2, spacing=1.2). Two arms plus cross tube. Extent: x -0.21..3.38, y ±0.73, z -0.25..0.71. Sockets: "tip" (L, 0, 0); "ram" (2.0, 0, -0.115)s, pair at y ±spacing/2; "crank" (1.53, 0, 0.46)s. 400 tris.
- P.Bellcrank.Loader — bellcrank_loader(size=1.0). Origin at its pivot. Extent: x -0.96..0.91, y ±0.19, z -0.37..0.24. Sockets "ram", "link" as above. 172 tris.

Dozer
- P.Blade.Dozer — blade_dozer(width=3.9, height=1.6, style='SU'|'S'|'U', push_spacing=None (= width-0.8), lift_y=0.6). Origin centre of the rear face at push-arm pin height, 0.5 m above the cutting edge; faces +X. Extent: x -0.16..0.84 (S 0.60, U 1.20), y ±(width/2+0.05), z -0.54..height-0.5. Sockets: "push_l/r" (0, ±push_spacing/2, 0); "tilt_l/r" (0, ±push_spacing/2, 0.5*height); "lift_l/r" (0, ±lift_y, 0.25*height-0.1). About 440 tris.
- P.PushArm.Dozer — push_arm_dozer(length=3.2, spacing=3.1). Origin centre of the trunnion line. Extent: x -0.22..3.30, y ±1.72, z -0.20..0.38. Sockets: "tip" (L, 0, 0); "tip_l/r" (L, ±spacing/2, 0); "brace_l/r" (0.55L, ±spacing/2, 0.3). 224 tris.
- P.Ripper.Dozer — ripper_dozer(shanks=1|3, lift=1.0). Origin centre of the mounting face at the lower link pin line; mount 0.8 m above ground; EXTENDS TOWARDS -X.
  - lift 1 (1 shank): x -1.65..0.10, y ±0.70 (3 shanks ±1.20), z -0.39..1.81; tip 0.48 m above ground, lowest point 0.41 m clear.
  - lift 0: z -1.40..1.07; tip 0.52 m below ground.
  - Socket "tip": (-0.81, 0, -0.32) at lift 1, (-0.91, 0, -1.32) at lift 0. 524 / 612 tris.

Drilling and cutting
- P.Auger — auger(length=6.0, d=0.8). Origin top of the drive stub, extends -Z. Socket "tip" (0, 0, -length). 634 tris.
- P.Mast.Drill — mast_drill(height=10.0, style='lattice'|'box', head=0.88, section=0.8). Origin foot pin; lies along +X; raise with rot=(0, -90, 0), after which the working face (+Z local) faces rear. Head, crown and foot scale with section/0.8.
  - Extent (10, 0.8): x -0.25..10.43, y -0.62..0.80, z -0.68..1.23.
  - Sockets: "tool" (head*H-0.7k, 0, section/2+0.55k), rotated so P.Auger hangs along the mast: b.attach(auger(), to=mast, socket="tool"); "ram" (0.3H, 0, -(section/2+0.14k)); "top" (H+0.3k, 0, 0); k = section/0.8.
  - Triangles: 1,364 at 10 m and 16 m with section 0.8; 1,268 at 16 m with section 1.5; 416 for the box style. The 20 m build was not counted.
- P.Drum.Cutter — drum_cutter(width=2.5, d=1.4). Origin drum centre, axis Y. Extent d x (width+0.3) x d. Sockets "axle_l/r" (0, ±(width/2+0.15), 0). 1,340 tris; 1,916 at 4.2 x 1.8.

ASSEMBLIES (mvk.assemblies.arms)

- A.Arm.Backhoe — arm_backhoe(boom=5.7, stick=2.9, bucket_w=1.2, boom_angle=35, stick_angle=-100, bucket_angle=-60).
  - Origin boom foot pin; reaches +X.
  - Clamps: boom -18..65; stick (relative to boom chord) -150..-30; bucket (relative to stick) -170..+20.
  - Stroke ratios: boom 1.70, stick 1.48. The stick cylinder now runs above the boom; idler links at y ±0.255ss and H-links at ±0.32ss, outside the bucket ears.
  - Extent (default): x -0.28..6.43, y ±0.67, z -0.70..4.11. Tucked: z to 5.24. Reach: x to 9.03.
  - Sockets: "ram_boom_base" (0.78, 0, -0.55)*boom/5.7, plus "_l/_r" at y ±0.45*boom/5.7; "stick_pivot" and "bucket_pin" (rotated with their members); "tip".
  - 1,608 tris.
- A.Arm.FaceShovel — arm_face_shovel(boom=7.0, stick=4.5, bucket_w=3.5, boom_angle=40, stick_angle=-100, bucket_angle=60).
  - Origin boom foot pin (about 3.3 m above ground on a 250-400 t shovel).
  - Clamps: boom 0..60; stick -130..-60; bucket -10..62. Floor is level when bucket_angle = -(boom_angle + stick_angle).
  - The bucket is built with scale = stick/4.5, so rams meet the lugs at any size.
  - Extent (default): x -0.58..11.06, y ±2.00, z -1.49..5.14. Dig pose: x to 12.49, z down to -3.44. Dump pose: z to 6.78.
  - Sockets: "ram_boom_base" (1.2, 0, -1.2)*boom/7, plus "_l/_r" at y ±0.95*boom/7; "stick_pivot"; "bucket_pin"; "tip".
  - 2,240 tris.
- A.Arm.MaterialHandler — arm_material_handler(boom=8.0, stick=6.0, boom_angle=45, stick_angle=-100, tool='grapple'|'clamshell'|'magnet'|'none', opening=0.6).
  - Clamps: boom 0..72; stick -140..-30. The tool always hangs plumb.
  - Extent (default): x -0.30..10.54, y ±1.45, z -1.70..5.94.
  - Sockets: "ram_boom_base" (0.9, 0, -0.7)*sqrt(boom/8), plus "_l/_r" at y ±0.42*sqrt(boom/8); "stick_pivot"; "tool"; "grab".
  - About 2,060 tris with the grapple.
- A.Arm.Loader — arm_loader_assy(width=3.0, length=3.2, lift=0.0, tilt=0.0, teeth=True). s = length/3.2.
  - Origin lift-arm frame pivot line on the centreline, about 2.45 m above ground.
  - Lift 0 = arm chord -40 deg (bucket on the ground); lift 1 = +36 deg, hinge pin 4.32 m above ground.
  - Tilt is the bucket floor angle (+ racked back, - dumped). It is limited by bucket stops and tilt-cylinder stroke to the nearest reachable value: -60..+40 on the ground, -60..+50 at carry and mid height, -45..+50 at full height.
  - Z-bar as built: bellcrank pivots on the cross tube at 0.478L; upper arm 0.80s, lower 0.90s, link 1.28s; single tilt link at y=0.
  - Cylinders pin to pin: lift 1.55..2.57s (ratio 1.66; moment arm at least 0.56s, was 0.31); tilt 1.25..2.01s (ratio 1.61).
  - Departure from the review: I did not use its suggested bellcrank (upper 0.9-1.0, lower 0.65, pivot 0.55L, frame pin (-0.25s, +0.25s)). My search could not get that layout to 1.7 or below; the best with the pin on the tower above the pivot was 1.72.
  - Extent (dig): x -0.22..4.27, y ±1.56, z -2.43..0.27. Full lift: z -0.99..3.26. Nothing reaches behind x = -0.22s in any pose.
  - Caveat: at full-height dump the tilt cylinder stands nearly vertical over its base pin, up to z about 1.4s.
  - Sockets: "ram_lift_base" (0, 0, -0.85)s, plus "_l/_r" at y ±0.6s; "ram_tilt_base" (0.15, 0, 0.10)s; "bucket_pin" (rotated); "tip"; "ground" (0, 0, -(0.643*length+0.38s)), which is -2.44 at defaults.
  - 1,556 tris.
- A.Blade.Dozer — blade_dozer_assy(width=3.9, height=1.6, lift=0.0, style='SU', arm_length=3.2, trunnion_z=0.6, spacing=None (= width-0.8), lift_base_x=None (= arm_length-1.3), lift_base_y=0.6, lift_base_z=1.9).
  - Origin centre of the push-arm trunnion line, trunnion_z above ground.
  - lift = cutting-edge height above ground, -0.5..1.1 m; the blade pitches back as it rises.
  - Lift cylinders are now trunnion-mounted: the barrel runs through a yoke at the base socket and its top sticks up 0.4-0.55 m above it. Barrel tops stay at z 2.28..2.42 (about 3.0 m above ground), 0.1-0.4 m behind the yokes; the tractor hood must leave room.
  - Right side has a tilt cylinder, left a tilt brace.
  - Extent (default): x -0.22..4.04, y ±2.00, z -0.64..2.39. Lift -0.5: z down to -1.26.
  - Sockets: "ram_lift_base_l/_r" (lift_base_x, ±lift_base_y, lift_base_z), which is (1.9, ±0.6, 1.9) at defaults; "blade" (rotated); "ground" (0, 0, -trunnion_z).
  - Pass spacing = the undercarriage push_arm socket spacing when the gauge is not the default (3.1).
  - 1,184 tris.

GENERAL CAVEATS
- preview.py's "MVK:" bounds over-estimate posed assemblies, because they use rotated instance boxes. The extents above and in the docstrings are true mesh bounds measured through the depsgraph.
- Boom-cylinder base sockets on the excavator, shovel and handler fronts are ahead of and below the foot pin; the carrier needs lugs there.
- For 400 t-class machines, instance whole assemblies with a uniform scale rather than pushing parameters far outside the ranges above.
- I deleted five stale preview sheets of this family from out/previews (old show configs that no longer exist).