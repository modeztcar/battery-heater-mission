"""Blender (workbench) preview render of RevO parts. Called by revo_previews.py:
blender -b -P tools/revo_render_scene.py -- <out.png> <tx,ty,tz> <cx,cy,cz> <lens> <file.stl=r,g,b,a> ...
"""
import sys

import bpy
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
out, target, loc, lens = a[0], Vector(map(float, a[1].split(","))), Vector(map(float, a[2].split(","))), float(a[3])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light = 'STUDIO'
sh.color_type = 'OBJECT'
sh.show_cavity = True
sh.cavity_type = 'BOTH'
sh.show_object_outline = True
sh.show_xray = False
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
sc.world = bpy.data.worlds.new("w")
sc.world.color = (0.93, 0.94, 0.96)
for spec in a[4:]:
    path, col = spec.rsplit("=", 1)
    bpy.ops.wm.stl_import(filepath=path)
    o = bpy.context.selected_objects[0]
    o.color = tuple(map(float, col.split(",")))
cd = bpy.data.cameras.new("c")
cam = bpy.data.objects.new("c", cd)
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = loc
cd.lens = lens
cd.clip_end = 5000
cam.rotation_euler = (target - loc).to_track_quat('-Z', 'Y').to_euler()
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
