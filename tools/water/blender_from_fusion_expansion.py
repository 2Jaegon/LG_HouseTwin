"""Actual native Fusion OBJ -> Blender -> GLB for the 27 expanded previews."""
from pathlib import Path
import bpy,json,math,os
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
def material(name,hexcode,metal=0):
 c=tuple(int(hexcode[i:i+2],16)/255 for i in (0,2,4));m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True;p=m.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=.32;return m
def empty(name):
 o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);return o
for result in sorted(M.glob('*/source/fusion-build-result.json')):
 if os.environ.get('WATER_BUILD_SKUS') and result.parent.parent.name not in os.environ['WATER_BUILD_SKUS'].split(','):continue
 folder=result.parent.parent;sku=folder.name;source=folder/'source';qa=folder/'qa';web=folder/'web';m=json.loads((folder/'metadata/contract.json').read_text('utf8'));recipe=json.loads((source/'cad-recipe.json').read_text('utf8'));parts={p['name']:p for p in recipe['parts']}
 if (qa/'build.json').exists() and json.loads((qa/'build.json').read_text('utf8')).get('source_pipeline','').startswith('Fusion native') and (qa/'build.json').stat().st_mtime>result.stat().st_mtime:continue
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);scene=bpy.context.scene;scene.unit_settings.system='METRIC'
 finish=material('SKU_'+sku,m['finish']['hex_approx'].lstrip('#'),.5 if '실버' in m['finish']['name'] else 0);dark=material('Dark_Polymer','151719');metal=material('Nozzle_Metal','989b9d',.8)
 bpy.ops.wm.obj_import(filepath=str(source/(sku+'-mm.obj')),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True)
 meshes=[o for o in scene.objects if o.type=='MESH'];groups={n:empty(n) for n in ['FixedAssembly','WaterHeadPivot','DesktopOutletPivot']}
 if m['placement']=='under_sink':groups['LowerAssembly']=empty('LowerAssembly')
 if m['dual']:groups['WashHeadPivot']=empty('WashHeadPivot')
 for o in meshes:
  o.scale*=.001;bpy.context.view_layer.objects.active=o;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
  name=o.name;part=parts.get(name);assembly=part['assembly'] if part else 'LowerAssembly' if 'LowerBody' in name else 'WashHeadPivot' if 'Wash' in name else 'WaterHeadPivot' if 'Head' in name else 'DesktopOutletPivot' if 'DeskNozzle' in name else 'FixedAssembly'
  role=part['material_role'] if part else 'dark_polymer' if any(k in name for k in ['BlackPanel','Display','Seam','TrayInset','Nozzle']) else 'sku_finish'
  o.data.materials.clear();o.data.materials.append(dark if role=='dark_polymer' else metal if role=='nozzle_metal' or 'LowerBody' in name else finish)
  bevel=o.modifiers.new('Visual radius estimate','BEVEL');bevel.width=(part['edge_radius_preview_mm'] if part else 3)/1000;bevel.segments=5;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');o.parent=groups[assembly];o['detail_verified']=False
 for o in groups.values():o['sku']=sku;o['preview_only']=True
 bpy.context.view_layer.update()
 coords=[o.matrix_world@Vector(v) for o in meshes for v in o.bound_box];lo=[min(v[i] for v in coords)*1000 for i in range(3)];hi=[max(v[i] for v in coords)*1000 for i in range(3)];size=[hi[i]-lo[i] for i in range(3)]
 bpy.ops.wm.save_as_mainfile(filepath=str(source/(sku+'.blend')))
 bpy.ops.object.select_all(action='SELECT');bpy.ops.export_scene.gltf(filepath=str(web/(sku+'.glb')),export_format='GLB',export_yup=True,export_extras=True,export_animations=False)
 m['asset']['source_pipeline']='Fusion native -> OBJ mm -> Blender m -> GLB Y-up';m['asset']['native_cad_verified']=True;m['asset']['native_cad_verified_scope']='file export and solid existence only; geometry detail not certified'
 (folder/'metadata/contract.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf8')
 (source/'build-spec.json').write_text(json.dumps(dict(sku=sku,source_pipeline=m['asset']['source_pipeline'],native_cad_pending=False,appearance_verified=False,detail_dimensions_estimated=True),indent=2),'utf8')
 scene.render.engine='BLENDER_WORKBENCH';scene.render.resolution_x=500;scene.render.resolution_y=500;scene.render.resolution_percentage=100;scene.world.color=(.65,.65,.65);scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL'
 bpy.ops.object.light_add(type='AREA',location=(1,-2,3));bpy.context.object.data.energy=450;bpy.context.object.data.size=3
 bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=max(size)/1000*1.5+.1;target=Vector([(lo[i]+hi[i])/2000 for i in range(3)])
 for name,pos in [('front',(0,-3,target.z)),('side',(3,0,target.z)),('threequarter',(2,-3,target.z+1))]:
  cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(qa/(name+'.png'));bpy.ops.render.render(write_still=True)
 if m['placement']=='under_sink':
  for name,targ,scale in [('upper',Vector((0,-.06,.14)),.45),('lower',Vector((0,.1,-.48)),.7),('rotated',Vector((0,-.06,.14)),.45)]:
   if name=='rotated':groups['WaterHeadPivot'].rotation_euler.z=math.pi/2
   cam.data.ortho_scale=scale;cam.location=(1,-2,targ.z+.7);cam.rotation_euler=(targ-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(qa/(name+'.png'));bpy.ops.render.render(write_still=True)
 (qa/'build.json').write_text(json.dumps(dict(sku=sku,source_pipeline=m['asset']['source_pipeline'],bounds_xyz_mm=size,appearance_verified=False,appearance_score=None,native_cad_pending=False,physical_connections_modeled=False,rotation_render='illustrative only' if m['placement']=='under_sink' else None),indent=2),'utf8');print('ROUNDTRIP',sku,flush=True)
