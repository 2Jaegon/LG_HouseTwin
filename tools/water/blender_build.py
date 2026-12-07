"""Import actual Fusion mm OBJ. Detail and lower offsets remain illustrative."""
from pathlib import Path
import bpy,json,math
from mathutils import Vector,Matrix
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
def mat(name,color,metal=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True;p=m.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=(*color,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=.32;return m
def empty(name):
 o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);return o
def parent(o,p):
 world=o.matrix_world.copy();o.parent=p;o.matrix_world=world
for sku in ['WD522MC','WU523ACB','WU923ACB']:
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);scene=bpy.context.scene;scene.unit_settings.system='METRIC'
 folder=M/sku;source=folder/'source';web=folder/'web';qa=folder/'qa';web.mkdir(exist_ok=True);qa.mkdir(exist_ok=True)
 beige=mat('Finish_Preview_Beige',(.58,.54,.46));dark=mat('Dark_Polymer',(.035,.038,.04));steel=mat('Lower_Enclosure',(.35,.37,.39),.6)
 bpy.ops.wm.obj_import(filepath=str(source/(sku+'-mm.obj')),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True)
 meshes=[o for o in scene.objects if o.type=='MESH'];lower=empty('LowerAssembly');head=empty('WaterHeadPivot');fixed=empty('FixedAssembly');wash=empty('WashHeadPivot') if sku=='WU923ACB' else None
 vertical=empty('DesktopOutletPivot') if sku=='WD522MC' else None
 for o in meshes:
  o.scale*=.001;bpy.context.view_layer.objects.active=o;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
  o.data.materials.clear();o.data.materials.append(steel if 'LowerBody' in o.name else dark if any(k in o.name for k in ['BlackPanel','Display','Seam','TrayInset','Nozzle']) else beige)
  mod=o.modifiers.new('Illustrative edge radius','BEVEL');mod.width=.003;mod.segments=4;o.modifiers.new('Normals','WEIGHTED_NORMAL')
  o['evidence']='Fusion envelope; detail unverified'
  parent(o,vertical if 'DeskNozzle' in o.name else lower if 'LowerBody' in o.name else wash if 'Wash' in o.name else head if 'Head' in o.name else fixed)
 if wash: wash['geometry_evidence']='Manual MFL71729103/06 topic_20/25 silhouette; exact dimensions unverified'
 if sku in ['WU523ACB','WU923ACB']:
  head.rotation_euler.z=0;head.keyframe_insert(data_path='rotation_euler',frame=1);head.rotation_euler.z=math.pi;head.keyframe_insert(data_path='rotation_euler',frame=181);head.rotation_euler.z=0
  if head.animation_data:head.animation_data.action.name='WaterHeadPreview180'
 for o in [lower,head,fixed]:o['sku']=sku;o['preview_only']=True
 scene.frame_set(1);scene.world.color=(.7,.7,.7)
 bpy.ops.wm.save_as_mainfile(filepath=str(source/(sku+'.blend')))
 bpy.ops.object.select_all(action='SELECT');bpy.ops.export_scene.gltf(filepath=str(web/(sku+'.glb')),export_format='GLB',export_yup=True,export_extras=True,export_animations=True)
 scene.render.engine='BLENDER_EEVEE';scene.render.resolution_x=800;scene.render.resolution_y=800;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
 bpy.ops.object.light_add(type='AREA',location=(1,-2,2));bpy.context.object.data.energy=450;bpy.context.object.data.shape='DISK';bpy.context.object.data.size=3
 bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=1.1 if sku!='WD522MC' else .65
 target=Vector((0,0,-.2 if sku!='WD522MC' else .18))
 for name,pos in [('front',(0,-2,target.z)),('side',(2,0,target.z)),('threequarter',(1.5,-2,1.1))]:
  cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(qa/(name+'.png'));bpy.ops.render.render(write_still=True)
 if sku!='WD522MC':
  for name,targ,scale in [('upper',Vector((0,-.06,.14)),.4),('lower',Vector((0,.1,-.48)),.6),('rotated',Vector((0,-.06,.14)),.4)]:
   if name=='rotated':head.rotation_euler.z=math.pi/2
   cam.data.ortho_scale=scale;cam.location=(1,-2,targ.z+.7);cam.rotation_euler=(targ-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(qa/(name+'.png'));bpy.ops.render.render(write_still=True)
 (qa/'build.json').write_text(json.dumps(dict(sku=sku,source_pipeline='Fusion OBJ mm -> Blender m -> GLB Y-up',appearance_score=None,appearance_verified=False,secondary_outlet_complete=False,secondary_outlet_preview=sku=='WU923ACB',physical_connections_modeled=False)), 'utf8')
