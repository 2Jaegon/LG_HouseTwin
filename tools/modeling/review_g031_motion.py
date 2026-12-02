"""Actual GLB dense motion and fixed-top review. Not continuous physical collision certification."""
from pathlib import Path
import bpy,json,hashlib,math,sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
import g031_parts as S
M=S.M;asset=M/'web/G646GBB031-interactive.glb';digest=hashlib.sha256(asset.read_bytes()).hexdigest()
spec=json.loads((M/'metadata/parts-motion.json').read_text('utf8'))
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(asset))
for o in bpy.data.objects:
 if o.animation_data:o.animation_data_clear()
for id in [*spec['hinges'],'mullion_fold']:bpy.data.objects[id].rotation_mode='XYZ'
def pose(angles=None,pulls=None):
 angles=angles or {};pulls=pulls or {}
 for id,h in spec['hinges'].items():
  p,a=S.hinge_pose(id,angles.get(id,0));o=bpy.data.objects[id];o.location=Vector(p)*.001;o.rotation_euler.z=a
 bpy.data.objects['mullion_fold'].rotation_euler.z=math.radians(min(angles.get('door_upper_left',0)/25,1)*70)
 for id,d in spec['drawers'].items():bpy.data.objects[id].location.y=-pulls.get(id,0)*d['travel_mm']*.001
 bpy.context.view_layer.update()
pose()
fixed_ids=['BodyCase']+[p['id'] for p in spec['parts'] if p['parent'] is None and (p['id'].startswith(('upper_','freezer_left_','freezer_right_','shelf_','UV_','back_rack'))) and 'light' not in p['id']]
def descendants(id):return [o.name for o in bpy.data.objects[id].children_recursive if o.type=='MESH']
moving={id:descendants(id) for id in [*spec['hinges'],*spec['drawers']]}
geometry={}
for id in set(fixed_ids+sum(moving.values(),[])):
 o=bpy.data.objects[id];e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=e.to_mesh()
 geometry[id]=([v.co.copy() for v in mesh.vertices],[list(p.vertices) for p in mesh.polygons]);e.to_mesh_clear()
def data(id):
 o=bpy.data.objects[id];v,p=geometry[id];vs=[o.matrix_world@x for x in v]
 return vs,p,[min(v[i] for v in vs) for i in range(3)],[max(v[i] for v in vs) for i in range(3)]
fixed={}
for id in fixed_ids:
 vs,ps,lo,hi=data(id);fixed[id]=(BVHTree.FromPolygons(vs,ps),lo,hi)
issues=[];runs=[];max_step=0
cases=[(id,111,moving[id]) for id in spec['hinges']]+[(tier+'_both',111,moving['door_'+tier+'_left']+moving['door_'+tier+'_right']) for tier in ['upper','lower']]+[(id,51,moving[id]) for id in spec['drawers']]
for mode,count,names in cases:
 previous={};tests=0
 for i in range(count):
  t=i/(count-1)
  if mode in spec['hinges']:pose({mode:t*110})
  elif mode.endswith('_both'):
   tier=mode.split('_')[0];pose({'door_'+tier+'_left':t*110,'door_'+tier+'_right':t*110})
  else:pose({id:110 for id in spec['hinges']},{mode:t})
  for id in names:
   vs,ps,lo,hi=data(id)
   if id in previous:max_step=max(max_step,max((a-b).length for a,b in zip(vs,previous[id])))
   previous[id]=vs
   candidates=[k for k,(_,a,b) in fixed.items() if all(hi[j]>a[j]+1e-7 and lo[j]<b[j]-1e-7 for j in range(3))]
   if candidates:
    tree=BVHTree.FromPolygons(vs,ps)
    for k in candidates:
     tests+=1
     if tree.overlap(fixed[k][0]):issues.append(dict(mode=mode,fraction=t,angle_deg=t*110 if mode in spec['hinges'] or mode.endswith('_both') else None,moving=id,fixed=k))
  if i%100==0:print('G031_SWEEP',mode,i,'issues',len(issues),flush=True)
 runs.append(dict(mode=mode,samples=count,range=[0,110] if mode in spec['hinges'] or mode.endswith('_both') else [0,1],triangle_surface_tests=tests))
assert max_step>.001 and max_step<.015,max_step
report=dict(sku=S.SKU,passed=not issues,asset_sha256=digest,runs=runs,total_samples=sum(n for _,n,_ in cases),surface_crossings=issues,maximum_vertex_step_mm=max_step*1000,all_four_doors_in_fixed_top=True,
 continuous_physical_sweep_certified=False,installation_approval=False,
 scope='Dense sampled visible mesh surfaces versus selected fixed case/liners/shelves. Excludes intended slide/hinge/seal contacts, door-to-door and drawer-to-drawer pairs, volumetric containment and unsampled times. No manufacturer path certification.')
(M/'qa/visual-sweep.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=24;scene.cycles.use_denoising=True
scene.render.threads_mode='FIXED';scene.render.threads=2;scene.render.resolution_x=640;scene.render.resolution_y=640;scene.render.resolution_percentage=100
scene.world=bpy.data.worlds.new('QA neutral');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8
for loc,power in [((-3,-3,5),650),((3,1,4),450)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.size=4;o.rotation_euler=(Vector((0,0,.9))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(0,-.15,6));cam=bpy.context.object;cam.rotation_euler=(0,0,0);cam.data.type='ORTHO';cam.data.ortho_scale=2.6;scene.camera=cam
for deg in [0,45,90,110]:pose({id:deg for id in spec['hinges']});scene.render.filepath=str(M/'qa'/f'top-{deg:03d}.png');bpy.ops.render.render(write_still=True)
assert hashlib.sha256(asset.read_bytes()).hexdigest()==digest
(M/'qa/top-motion-review.json').write_text(json.dumps(dict(asset_sha256=digest,angles=[0,45,90,110],same_camera=True,camera_CAD_m=[0,-.15,6],scale_m=2.6,hinge_path_category='visualization_estimate',source_saved=False,GLB_exported=False,not_installation_validation=True),indent=2)+'\n','utf8')
print('G031_ACTUAL_GLB_MOTION_REVIEW',json.dumps(dict(surface_issues=len(issues),renders=4)),flush=True)
