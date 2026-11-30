"""Render actual exported GLB after importing it into a fresh scene."""
from pathlib import Path
import bpy, math, sys, json
from mathutils import Vector
REPO=Path(__file__).resolve().parents[2]
MODEL=REPO/'models/lg/refrigerators/G646GBB341.AKOR'
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['closed']
pose=args[0]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(MODEL/'web'/f'G646GBB341-{pose}.glb'))
scene=bpy.context.scene
scene.render.engine='CYCLES'; scene.cycles.samples=24
scene.render.resolution_x=900; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.world=bpy.data.worlds.new('QA neutral world'); scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=.5
scene.render.film_transparent=True
scene.render.image_settings.color_mode='RGBA'
for name,loc,power,size in [('Key',(-3,-4,4),450,4),('Fill',(3,-2,3),320,3),('Top',(0,1,4),250,2)]:
    bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.name=name; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector((0,0,.95))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(); cam=bpy.context.object; scene.camera=cam; cam.data.type='ORTHO'; cam.data.ortho_scale=2.45 if pose=='closed' else 2.65
views=[('front',(0,-4,.96)),('threequarter',(2.8,-4,2.4))]
if pose=='closed': views.append(('side',(4,0,.96)))
for name,loc in views:
    cam.location=loc; cam.rotation_euler=(Vector((0,0,.95))-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(MODEL/'qa'/f'{pose}-{name}.png')
    bpy.ops.render.render(write_still=True)
print('QA_RENDERED_ACTUAL_GLB',pose)
