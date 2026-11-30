"""Render actual exported GLB after importing it into a fresh scene."""
from pathlib import Path
import bpy, math, sys, json,hashlib
from mathutils import Vector
REPO=Path(__file__).resolve().parents[2]
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['closed']
sku=args[args.index('--sku')+1] if '--sku' in args else 'P606GBB092.CKOR'
MODEL=REPO/'models/lg/refrigerators'/sku
stem=sku.split('.')[0]
pose=args[0]
bpy.ops.wm.read_factory_settings(use_empty=True)
source_asset=MODEL/'web'/f'{stem}-{pose}.glb'
source_digest=hashlib.sha256(source_asset.read_bytes()).hexdigest()
bpy.ops.import_scene.gltf(filepath=str(source_asset))
scene=bpy.context.scene
scene.render.engine='CYCLES'; scene.cycles.samples=48;scene.cycles.use_denoising=True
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
# Studio black reflection card behind the camera: lighting calibration only,
# never baked into product materials or exported with the model.
bpy.ops.mesh.primitive_plane_add(size=8,location=(0,-6.4,1.3),rotation=(math.pi/2,0,0))
card=bpy.context.object;card.name='QA camera reflection card'
mat=bpy.data.materials.new('QA matte black card');mat.diffuse_color=(.002,.002,.002,1);mat.use_nodes=True;mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.002,.002,.002,1);mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=1;card.data.materials.append(mat)
bpy.ops.object.camera_add(); cam=bpy.context.object; scene.camera=cam; cam.data.type='ORTHO'; cam.data.ortho_scale=2.45 if pose=='closed' else 2.65
views=[('front',(0,-4,.96)),('threequarter',(2.8,-4,2.4))]
if pose=='closed': views.append(('side',(4,0,.96)))
if '--front-only' in args:views=views[:1]
glass_tests={
 'test-physical':((.9,.94,.97),1,1,1.45),
 'test-clear':((.015,.025,.04),0,.15,1.1),
 'test-smoke':((.025,.045,.07),0,.35,1.1),
 'test-mixed':((.12,.18,.24),.15,.25,1.15)}
if any(flag in args for flag in ['--glass-test','--basket-test','--freezer-test']):
 views=[(key,(0,-5.1,1.22)) for key in glass_tests]
 scene.render.resolution_x=450;scene.render.resolution_y=500;scene.cycles.samples=24
for name,loc in views:
    if name=='front' or name in glass_tests:
        # A long-lens front view sees the upper ceiling and lower bin tops,
        # like the official photographs; a flat orthographic view cannot.
        cam.data.type='PERSP';cam.data.lens=74;cam.data.sensor_width=36
        loc=(0,-5.1,1.22)
        if pose in ['open','drawers-open']:loc=(0,-4.4,3.15);cam.data.lens=64
    else:cam.data.type='ORTHO'
    cam.location=loc; cam.rotation_euler=(Vector((0,0,.95))-cam.location).to_track_quat('-Z','Y').to_euler()
    if name in glass_tests:
        color,trans,alpha,ior=glass_tests[name];mat=bpy.data.materials['freezer_translucent' if '--freezer-test' in args else 'clear_smoke_basket' if '--basket-test' in args else 'knock_glass'];n=mat.node_tree.nodes.get('Principled BSDF')
        for key,val in [('Base Color',(*color,1)),('Transmission Weight',trans),('Alpha',alpha),('IOR',ior),('Roughness',.005)]:n.inputs[key].default_value=val
        if '--freezer-test' in args:n.inputs['Roughness'].default_value=.13
    scene.render.filepath=str((REPO/'tmp' if name in glass_tests else MODEL/'qa')/f'{pose}-{name}.png')
    bpy.ops.render.render(write_still=True)
if any(flag in args for flag in ['--glass-test','--basket-test','--freezer-test']):
    print('Material experiments only; source GLB unchanged; not final QA renders')
    raise SystemExit
assert hashlib.sha256(source_asset.read_bytes()).hexdigest()==source_digest,'Asset changed while rendering; discard this run'
(MODEL/'qa'/f'{pose}-render-config.json').write_text(json.dumps({'source_glb':f'web/{stem}-{pose}.glb','source_sha256':source_digest,'front_camera':{'projection':'perspective','lens_mm':64 if pose in ['open','drawers-open'] else 74,'location_blender_m':[0,-4.4,3.15] if pose in ['open','drawers-open'] else [0,-5.1,1.22],'target_blender_m':[0,0,.95]},'other_views':'orthographic diagnostic views','lighting':'neutral white world, three area lights, matte black reflection card behind camera','baked_product_lighting':False,'notes':'Render rig is comparison-only and is never exported with the GLB'},indent=2)+'\n','utf-8')
print('QA_RENDERED_ACTUAL_GLB',pose)
