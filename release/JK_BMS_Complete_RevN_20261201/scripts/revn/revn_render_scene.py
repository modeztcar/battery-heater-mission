"""Blender (workbench) render of the RevN harness in the case. Called by revn_assets.py:
blender -b -P tools/revn_render_scene.py -- <stl dir> <out.png> <open_side|relay_dcdc|tft_keys>
"""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
D, out, view = Path(a[0]), a[1], a[2]
colors = json.loads((D / "colors.json").read_text())
rgb = {"red": (0.85, 0.1, 0.08), "black": (0.06, 0.06, 0.07), "yellow": (0.95, 0.78, 0.1), "green": (0.1, 0.6, 0.25),
       "blue": (0.1, 0.35, 0.9), "white": (0.92, 0.92, 0.9), "orange": (0.95, 0.5, 0.1)}
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light = 'STUDIO'
sh.color_type = 'OBJECT'
sh.show_cavity = True
sh.cavity_type = 'BOTH'
sh.show_object_outline = True
sc.render.resolution_x, sc.render.resolution_y = 1800, 1100
w = bpy.data.worlds.new("w")
sc.world = w
w.color = (0.93, 0.94, 0.96)
parts = {"case": (0.3, 0.3, 0.33, 1), "carrier": (0.1, 0.45, 0.2, 1), "xh": (0.95, 0.93, 0.86, 1), "relay": (0.2, 0.45, 0.85, 1),
         "dcdc": (0.15, 0.25, 0.55, 1), "tft": (0.35, 0.35, 0.4, 1)}
for k, col in parts.items():
    bpy.ops.wm.stl_import(filepath=str(D / f"{k}.stl"))
    o = bpy.context.selected_objects[0]
    o.color = col
for wid, c in colors.items():
    bpy.ops.wm.stl_import(filepath=str(D / f"{wid}.stl"))
    o = bpy.context.selected_objects[0]
    o.color = rgb.get(c, (0.5, 0.5, 0.5)) + (1,)
cd = bpy.data.cameras.new("c")
cam = bpy.data.objects.new("c", cd)
sc.collection.objects.link(cam)
sc.camera = cam
t, loc, lens = {"open_side": (Vector((70, 35, 8)), Vector((40, -70, -150)), 45),
                "relay_dcdc": (Vector((95, 30, 12)), Vector((150, -40, -80)), 45),
                "tft_keys": (Vector((22, 38, 12)), Vector((-50, -30, -70)), 45)}[view]
cam.location = loc
cd.lens = lens
cam.rotation_euler = (t - loc).to_track_quat('-Z', 'Y').to_euler()
cd.clip_end = 5000
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
