"""Read final shipped GLB, not the modeling scene. No source/GLB modifications."""
import bpy,json,hashlib
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';rows=[]
for sku in ['WD522MC','WU523ACB','WU923ACB','WS511SH','WD325AS']:
 folder=M/sku;glb=folder/'web'/(sku+'.glb');out=folder/'qa/v7-final-glb';out.mkdir(exist_ok=True)
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);bpy.ops.import_scene.gltf(filepath=str(glb));scene=bpy.context.scene;objects=[o for o in scene.objects if o.type=='MESH'];coords=[o.matrix_world@Vector(c) for o in objects for c in o.bound_box];lo=Vector([min(p[i] for p in coords) for i in range(3)]);hi=Vector([max(p[i] for p in coords) for i in range(3)]);target=(lo+hi)/2
 names=[o.name for o in scene.objects];scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.color_type='MATERIAL';scene.render.resolution_x=600;scene.render.resolution_y=600;scene.render.resolution_percentage=100
 bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=max(hi-lo)*1.4
 for name,pos in [('front',(0,-3,target.z)),('side',(3,0,target.z)),('threequarter',(2,-3,target.z+1))]:
  cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
 if sku.startswith('WU'):
  for name,t in [('upper',Vector((0,-.05,.14))),('lower',Vector((0,.1,-.48))),('rotation-preview',Vector((0,-.05,.14)))]:
   if name=='rotation-preview':bpy.data.objects['WaterHeadPivot'].rotation_euler.z=1.57079632679
   cam.data.ortho_scale=.7 if name=='lower' else .45;cam.location=(1,-2,t.z+.7);cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
 rows.append(dict(sku=sku,glb_sha256=hashlib.sha256(glb.read_bytes()).hexdigest(),render_source='final GLB imported',nodes=names,bounds_xyz_m=list(hi-lo),appearance_score=None,appearance_review_complete=False,browser_ui_verified=False))
(R/'docs/water/final-glb-representatives-v7.json').write_text(json.dumps(rows,indent=2),'utf8')
