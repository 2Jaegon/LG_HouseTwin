"""Actual GLB dense motion and fixed-top review. Not continuous physical collision certification."""
from pathlib import Path
import bpy,json,hashlib,math,sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent))
import d646_parts as S
M=S.M;asset=M/'web/D646GBB041-interactive.glb';digest=hashlib.sha256(asset.read_bytes()).hexdigest()
spec=json.loads((M/'metadata/parts-motion.json').read_text('utf8'))
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(asset))
for o in bpy.data.objects:
 if o.animation_data:o.animation_data_clear()
for id in [*spec['hinges'],'mullion_fold']:bpy.data.objects[id].rotation_mode='XYZ'
def pose(left=0,right=0,middle=0,lower=0,tray=0):
 for id,deg in [('door_upper_left',left),('door_upper_right',right)]:
  p,a=S.hinge_pose(id,deg);o=bpy.data.objects[id];o.location=Vector(p)*.001;o.rotation_euler.z=a
 bpy.data.objects['mullion_fold'].rotation_euler.z=math.radians(min(left/25,1)*70)
 for id,d in spec['drawers'].items():bpy.data.objects[id].location.y=0
 for id,v in [('drawer_middle',middle),('drawer_lower',lower),('tray_lower',tray)]:bpy.data.objects[id].location.y=-v*spec['drawers'][id]['travel_mm']*.001
 bpy.context.view_layer.update()
pose()
fixed_ids=['BodyCase']+[p['id'] for p in spec['parts'] if p['parent'] is None and (p['id'].startswith(('upper_','middle_','lower_','shelf_','UV_','back_rack'))) and 'light' not in p['id']]
def descendants(id):return [o.name for o in bpy.data.objects[id].children_recursive if o.type=='MESH']
moving={id:descendants(id) for id in ['door_upper_left','door_upper_right','drawer_middle','drawer_lower','tray_lower']}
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
cases=[('upper_left',221,moving['door_upper_left']),('upper_right',221,moving['door_upper_right']),('upper_both',221,moving['door_upper_left']+moving['door_upper_right']),('drawer_middle',101,moving['drawer_middle']),('drawer_lower',101,moving['drawer_lower']),('tray_lower',101,moving['tray_lower'])]
for mode,count,names in cases:
 previous={};tests=0
 for i in range(count):
  t=i/(count-1)
  if mode=='upper_left':pose(left=t*110)
  elif mode=='upper_right':pose(right=t*110)
  elif mode=='upper_both':pose(left=t*110,right=t*110)
  elif mode=='drawer_middle':pose(middle=t)
  elif mode=='drawer_lower':pose(lower=t)
  else:pose(lower=1,tray=t)
  for id in names:
   vs,ps,lo,hi=data(id)
   if id in previous:max_step=max(max_step,max((a-b).length for a,b in zip(vs,previous[id])))
   previous[id]=vs
   candidates=[k for k,(_,a,b) in fixed.items() if all(hi[j]>a[j]+1e-7 and lo[j]<b[j]-1e-7 for j in range(3))]
   if candidates:
    tree=BVHTree.FromPolygons(vs,ps)
    for k in candidates:
     tests+=1
     if tree.overlap(fixed[k][0]):issues.append(dict(mode=mode,fraction=t,angle_deg=t*110 if mode.startswith('upper') else None,moving=id,fixed=k))
  if i%100==0:print('D646_SWEEP',mode,i,'issues',len(issues),flush=True)
 runs.append(dict(mode=mode,samples=count,range=[0,110] if mode.startswith('upper') else [0,1],triangle_surface_tests=tests))
assert max_step>.001 and max_step<.015,max_step
report=dict(sku=S.SKU,passed=not issues,asset_sha256=digest,runs=runs,total_samples=sum(n for _,n,_ in cases),surface_crossings=issues,maximum_vertex_step_mm=max_step*1000,
 continuous_physical_sweep_certified=False,installation_approval=False,
 scope='Dense sampled visible mesh surfaces versus selected fixed case/liners/shelves. Excludes intended slide/hinge/seal contacts, door-to-door and drawer-to-drawer pairs, volumetric containment and unsampled times. No manufacturer path certification.')
(M/'qa/visual-sweep.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=24;scene.cycles.use_denoising=True
scene.render.threads_mode='FIXED';scene.render.threads=2;scene.render.resolution_x=640;scene.render.resolution_y=640;scene.render.resolution_percentage=100
scene.world=bpy.data.worlds.new('QA neutral');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8
for loc,power in [((-3,-3,5),650),((3,1,4),450)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.size=4;o.rotation_euler=(Vector((0,0,.9))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(0,-.15,6));cam=bpy.context.object;cam.rotation_euler=(0,0,0);cam.data.type='ORTHO';cam.data.ortho_scale=2.6;scene.camera=cam
for deg in [0,45,90,110]:pose(left=deg,right=deg);scene.render.filepath=str(M/'qa'/f'top-{deg:03d}.png');bpy.ops.render.render(write_still=True)
assert hashlib.sha256(asset.read_bytes()).hexdigest()==digest
(M/'qa/top-motion-review.json').write_text(json.dumps(dict(asset_sha256=digest,angles=[0,45,90,110],same_camera=True,camera_CAD_m=[0,-.15,6],scale_m=2.6,hinge_path_category='visualization_estimate',source_saved=False,GLB_exported=False,not_installation_validation=True),indent=2)+'\n','utf8')
print('D646_ACTUAL_GLB_MOTION_REVIEW',json.dumps(dict(surface_issues=len(issues),renders=4)),flush=True)
