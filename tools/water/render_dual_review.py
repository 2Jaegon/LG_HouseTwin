"""Read-only final-GLB measurement and fixed-pose views; never reexports the asset."""
import bpy,json,hashlib,math,os
from pathlib import Path
from mathutils import Vector,Matrix
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WU923ACB';O=R/'docs/water/WU923ACB-review';stage=os.environ.get('WATER_REVIEW_STAGE','before');out=O/stage;out.mkdir(parents=True,exist_ok=True)
g=F/'web/WU923ACB.glb';h=hashlib.sha256(g.read_bytes()).hexdigest()
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);bpy.ops.import_scene.gltf(filepath=str(g));scene=bpy.context.scene;scene.frame_set(1);bpy.context.view_layer.update()
def bounds(objects):
 pts=[o.matrix_world@Vector(c) for o in objects if o.type=='MESH' for c in o.bound_box]
 return {'min_xyz_mm':[min(v[i] for v in pts)*1000 for i in range(3)],'max_xyz_mm':[max(v[i] for v in pts)*1000 for i in range(3)],'size_xyz_mm':[(max(v[i] for v in pts)-min(v[i] for v in pts))*1000 for i in range(3)]}
measure={n:bounds([bpy.data.objects[n]]) for n in ['FixedBase','FixedColumn','HeadArm','HeadNozzle','WashArm','WashNozzle','WashCollar','LowerBody']}
measure['pose']={'head_deg':0,'wash_head_deg':0,'unit':'mm','axes':'Blender XYZ = width/depth/height','lower_preview_offset_not_product_dimension':True};measure['glb_sha256']=h
(out/'measurements.json').write_text(json.dumps(measure,indent=2),'utf8')
scene.render.engine='CYCLES';scene.cycles.samples=24;scene.cycles.use_denoising=True;scene.render.resolution_x=1000;scene.render.resolution_y=1000;scene.render.resolution_percentage=100;scene.render.film_transparent=True
scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.8,.8,.8,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.7
bpy.ops.object.light_add(type='AREA',location=(-2,-3,4));bpy.context.object.data.energy=350;bpy.context.object.data.size=4
bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.36
for o in bpy.data.objects['LowerAssembly'].children_recursive:o.hide_render=True
views=[('front',(0,-4,1.0),0),('side',(-4,0,1.45),180),('threequarter',(-3,-4,2.6),180),('controls',(0,-4,2.5),90)]
records=[]
wash_pivot=bpy.data.objects['WashHeadPivot'];wash_rest=wash_pivot.matrix_world.copy()
for name,pos,wash in views:
 wash_pivot.matrix_world=Matrix.Rotation(math.radians(wash),4,'Z')@wash_rest;bpy.context.view_layer.update();target=Vector((0,-.04,.132));cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True);records.append(dict(view=name,head_deg=0,wash_deg=wash,wash_arm_world_bounds=bounds([bpy.data.objects['WashArm']]),camera_xyz_m=pos,target_xyz_m=list(target),camera_calibration='photo-view approximation; not manufacturer calibration'))
for o in list(scene.objects):
 if o.type=='MESH':o.hide_render=o not in bpy.data.objects['LowerAssembly'].children_recursive
cam.data.ortho_scale=.62;target=Vector((0,.1,-.48));cam.location=(-2,-3,1);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(out/'lower.png');bpy.ops.render.render(write_still=True)
(out/'views.json').write_text(json.dumps({'glb_sha256':h,'views':records,'lower_official_photo_available':False},indent=2),'utf8');assert hashlib.sha256(g.read_bytes()).hexdigest()==h
