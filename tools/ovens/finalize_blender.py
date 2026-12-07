"""Refine saved edit sources, reopen, render and batch rigid meshes for web export."""
from pathlib import Path
import bpy,json,math,sys,hashlib
from mathutils import Vector,Matrix
R=Path(__file__).resolve().parents[2];M=R/'models/lg/ovens';rows=[]
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
def aim(o,t):o.rotation_euler=(Vector(t)-o.location).to_track_quat('-Z','Y').to_euler()
def animation(door):
 if door.animation_data:door.animation_data_clear()
 door.rotation_euler=(0,0,0)
 for frame,angle in [(1,0),(31,math.pi/2)]:door.rotation_euler.x=angle;door.keyframe_insert(data_path='rotation_euler',frame=frame)
 a=door.animation_data.action;a.name='OvenDoorOpen'
 for layer in a.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for fc in bag.fcurves:
     for key in fc.keyframe_points:key.interpolation='LINEAR'
 bpy.context.scene.frame_set(1)
for folder in sorted(p for p in M.iterdir() if (p/'metadata/contract.json').exists()):
 if args and folder.name not in args:continue
 sku=folder.name;source=folder/'source'/(sku+'.blend');assert source.exists(),sku
 if (folder/'qa/finalize.json').exists():continue
 bpy.ops.wm.open_mainfile(filepath=str(source));scene=bpy.context.scene;m=json.loads((folder/'metadata/contract.json').read_text('utf8'));h=m['outer_mm']['h']['value']*.001;door=bpy.data.objects['OvenDoorHinge'];tray=bpy.data.objects['OvenTray'];old=bpy.data.objects.get('Pullout_Tray')
 if old:bpy.data.objects.remove(old,do_unlink=True)
 for name in ['Turntable_Enamel','Turntable_Rim']:
  o=bpy.data.objects.get(name)
  if o:
   bpy.context.view_layer.update();world=o.matrix_world.copy();o.parent=tray;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_world=world
 # Inner glass is explicitly represented on both faces; the photographed outer
 # markings can never substitute for the solid's collision bounds.
 glass=bpy.data.objects['Door_Glass'];glass.data.materials[0].use_backface_culling=False
 if m['visual_kind']=='builtin941':
  handle=bpy.data.objects.get('Handle_Grip')
  if handle:
   for axis,factor in [(1,1.45),(2,1.5)]:
    center=(min(v.co[axis] for v in handle.data.vertices)+max(v.co[axis] for v in handle.data.vertices))/2
    for v in handle.data.vertices:v.co[axis]=center+(v.co[axis]-center)*factor
 if m['visual_kind'] in ['slim39','oven32','old39','black39','builtinMZO','builtinMZL'] and not bpy.data.objects.get('Inner_Door_Face'):
  recipe=json.loads((M/'groups'/m['geometry_group']/'recipe.json').read_text('utf8'));w=m['outer_mm']['w']['value']*.001;z0=(recipe['door_bottom_mm']+9)*.001;z1=(recipe['door_top_mm']-9)*.001;y=(recipe['front_mm']+(34 if m['installation']['type']=='builtin' else 28)+1.5)*.001
  mesh=bpy.data.meshes.new('Inner_Door_Face');mesh.from_pydata([(-w/2+.009,y,z0),(-w/2+.009,y,z1),(w/2-.009,y,z1),(w/2-.009,y,z0)],[],[(0,1,2,3)]);o=bpy.data.objects.new('Inner_Door_Face',mesh);scene.collection.objects.link(o);o.data.materials.append(glass.data.materials[0]);bpy.context.view_layer.update();world=o.matrix_world.copy();o.parent=door;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_world=world
 scene.render.engine='CYCLES';scene.cycles.samples=4;scene.cycles.use_denoising=True;scene.render.resolution_x=800;scene.render.resolution_y=640;scene.render.resolution_percentage=100;scene.render.threads_mode='FIXED';scene.render.threads=4
 if not scene.world:scene.world=bpy.data.worlds.new('QA_World')
 scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.8,.8,.8,1);scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.7
 lights=[]
 for pos,power,size in [((1,-2,2.5),180,2),((-1,-1,1),90,1.5),((0,2,2),140,1.8)]:
  data=bpy.data.lights.new('QA_Studio','AREA');data.energy=power;data.size=size;o=bpy.data.objects.new('QA_Studio',data);scene.collection.objects.link(o);o.location=pos;aim(o,(0,0,h*.5));lights.append(o)
 data=bpy.data.cameras.new('QA_Camera');cam=bpy.data.objects.new('QA_Camera',data);scene.collection.objects.link(cam);scene.camera=cam;data.type='ORTHO';data.ortho_scale=max(m['outer_mm'][k]['value'] for k in ['w','h','d'])*.0019;cam.location=(1,-1.8,h*.5+.45);aim(cam,(0,-.05,h*.5))
 if door.animation_data:door.animation_data_clear()
 for view,angle in ([('oblique',0),('open',90)] if m['visual_kind']=='builtin941' else [('open',90)]):door.rotation_euler.x=math.radians(angle);scene.render.filepath=str(folder/'qa'/(view+'.png'));bpy.ops.render.render(write_still=True)
 door.rotation_euler.x=0
 for o in lights+[cam]:bpy.data.objects.remove(o,do_unlink=True)
 animation(door);scene.frame_end=31;scene.render.fps=30;bpy.ops.wm.save_as_mainfile(filepath=str(source),check_existing=False);count=len([o for o in scene.objects if o.type=='MESH'])
 bpy.ops.wm.open_mainfile(filepath=str(source));assert bpy.data.objects['OvenDoorHinge'].animation_data.action;assert not bpy.data.objects.get('Pullout_Tray');assert len([o for o in bpy.context.scene.objects if o.type=='MESH'])==count
 # Keep independent editable meshes in BLEND; only the in-memory web export is batched.
 before=count
 for parname in ['Body','OvenDoorHinge','OvenTray']:
  par=bpy.data.objects[parname];groups={}
  for o in list(par.children):
   if o.type=='MESH':groups.setdefault(tuple(ma.name for ma in o.data.materials),[]).append(o)
  for materials,objects in groups.items():
   if len(objects)<2:continue
   bpy.ops.object.select_all(action='DESELECT')
   for o in objects:o.select_set(True)
   bpy.context.view_layer.objects.active=objects[0];bpy.ops.object.convert(target='MESH');bpy.ops.object.join();bpy.context.object.name=parname+'_'+materials[0]+'_web'
 after=len([o for o in bpy.context.scene.objects if o.type=='MESH']);dest=folder/'web'/(sku+'.glb');bpy.ops.export_scene.gltf(filepath=str(dest),export_format='GLB',export_yup=True,export_animations=True,export_animation_mode='ACTIONS',export_materials='EXPORT',export_extras=True)
 record={'sku':sku,'blend_reopened':True,'native_parts':count,'web_meshes_before':before,'web_meshes_after':after,'native_source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'web_glb_sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'animation_in_edit_source':True,'decimated':False,'removed_visual_only_square_tray':True};dump(folder/'qa/finalize.json',record);rows=[json.loads(p.read_text('utf8')) for p in M.glob('*/qa/finalize.json')];dump(R/'docs/ovens/native-source-tests.json',{'passed':len(rows)==20,'records':rows});print('FINALIZED_REOPENED',sku,flush=True)
