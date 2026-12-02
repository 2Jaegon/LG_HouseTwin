"""Dense display-mesh review from real GLBs; expressly not a physical swept-volume test."""
from pathlib import Path
import sys,bpy,json,hashlib,math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parents[2];skus=sys.argv[sys.argv.index('--')+1:]
for sku in skus:
 M=R/'models/lg/refrigerators'/sku;spec=json.loads((M/'metadata/parts-motion.json').read_text('utf8'));asset=M/'web'/f'{spec["model"]}-interactive.glb';digest=hashlib.sha256(asset.read_bytes()).hexdigest();bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(asset))
 for o in bpy.data.objects:
  if o.animation_data:o.animation_data_clear()
 for id in [*spec['hinges'],*spec['auxiliaries']]:bpy.data.objects[id].rotation_mode='XYZ'
 rest={id:bpy.data.objects[id].location.copy() for id in [*spec['hinges'],*spec['drawers']]}
 def pose(angles=None,pulls=None):
  angles=angles or {};pulls=pulls or {}
  for id,h in spec['hinges'].items():
   deg=angles.get(id,0);t=deg/h['max_deg'];v=h.get('visualization_motion',{});o=bpy.data.objects[id];p=rest[id].copy();p.x-=h['sign']*v.get('inward_mm',0)*.001*math.sin(math.pi*t/2);p.y-=v.get('forward_mm',0)*.001*math.sin(math.pi*t);o.location=p;o.rotation_euler.z=h['sign']*math.radians(deg)
  for id,d in spec['drawers'].items():o=bpy.data.objects[id];o.location=rest[id];o.location.y=-pulls.get(id,0)*d['travel_mm']*.001
  if 'mullion_fold' in spec['auxiliaries']:bpy.data.objects['mullion_fold'].rotation_euler.z=math.radians(min(angles.get('door_upper_left',0)/25,1)*70)
  bpy.context.view_layer.update()
 pose();excluded=lambda id:any(x in id.lower() for x in ['seal','gasket','hinge','rail','support'])
 fixed_ids=[id for id in spec['retained_original_parts'] if id.startswith('BodyCase')]+[p['id'] for p in spec['parts'] if p['parent'] is None and not excluded(p['id'])]
 moving={id:[o.name for o in bpy.data.objects[id].children_recursive if o.type=='MESH' and not excluded(o.name)] for id in [*spec['hinges'],*spec['drawers']]}
 geometry={}
 for id in set(fixed_ids+sum(moving.values(),[])):
  o=bpy.data.objects[id];e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=e.to_mesh();geometry[id]=([v.co.copy() for v in mesh.vertices],[list(p.vertices) for p in mesh.polygons]);e.to_mesh_clear()
 def data(id):
  o=bpy.data.objects[id];v,p=geometry[id];vs=[o.matrix_world@x for x in v];return vs,p,[min(v[i] for v in vs) for i in range(3)],[max(v[i] for v in vs) for i in range(3)]
 fixed={}
 for id in fixed_ids:
  vs,ps,lo,hi=data(id);fixed[id]=(BVHTree.FromPolygons(vs,ps),lo,hi)
 issues=[];runs=[];max_step=0
 for id,names in moving.items():
  hinge=id in spec['hinges'];count=61 if hinge else 21;previous={};tests=0
  for i in range(count):
   t=i/(count-1)
   if hinge:pose({id:t*spec['hinges'][id]['max_deg']})
   else:pose({id:h['max_deg'] for id,h in spec['hinges'].items() if not h.get('parent')},{id:t})
   for name in names:
    vs,ps,lo,hi=data(name)
    if name in previous:max_step=max(max_step,max((a-b).length for a,b in zip(vs,previous[name])))
    previous[name]=vs;candidates=[k for k,(_,a,b) in fixed.items() if all(hi[j]>a[j]+1e-7 and lo[j]<b[j]-1e-7 for j in range(3))]
    if candidates:
     tree=BVHTree.FromPolygons(vs,ps)
     for k in candidates:
      tests+=1
      if tree.overlap(fixed[k][0]):issues.append(dict(mode=id,fraction=t,moving=name,fixed=k))
  runs.append(dict(mode=id,samples=count,triangle_surface_tests=tests));print('DISPLAY_SWEEP',sku,id,'issues',len(issues),flush=True)
 report=dict(sku=sku,passed=not issues,asset_sha256=digest,total_samples=sum(x['samples'] for x in runs),runs=runs,surface_crossing_count=len(issues),surface_crossings=issues[:1000],maximum_vertex_step_mm=max_step*1000,continuous_physical_sweep_certified=False,installation_approval=False,scope='Dense visible mesh surface samples versus authored fixed case/liners/shelves; excludes intended seals/hinges/rails/support contacts, door-to-door and drawer-to-drawer, volumetric containment, and unsampled times. Not a factory path or site installation test.')
 (M/'qa/visual-sweep.json').write_text(json.dumps(report,indent=2)+'\n','utf8');assert hashlib.sha256(asset.read_bytes()).hexdigest()==digest;print('DISPLAY_REVIEW_SAVED',sku,not issues,flush=True)
