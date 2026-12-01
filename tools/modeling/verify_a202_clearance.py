"""Selected evaluated moving surfaces against fixed case/liner and open main door.
Not factory hinge, gasket compression, all latch hardware or installation certification.
"""
from pathlib import Path
import bpy,json,math,hashlib
from mathutils.bvhtree import BVHTree
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR';p=m/'source/v2/A202S-v2.blend';spec=json.loads((m/'metadata/parts-motion.json').read_text('utf8'));assert spec['stage']=='full_photo_reconstruction';bpy.ops.wm.open_mainfile(filepath=str(p))
def tree(id):
 e=bpy.data.objects[id].evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=e.to_mesh();vs=[e.matrix_world@v.co for v in mesh.vertices];faces=[list(f.vertices) for f in mesh.polygons];t=BVHTree.FromPolygons(vs,faces);e.to_mesh_clear();return t
fixed_ids=['BodyCase','TopCap','liner_left','liner_right','liner_front_left','liner_front_right','liner_back','liner_floor','liner_ceiling','LowerBodyRecess'];fixed={id:tree(id) for id in fixed_ids};door_names=['DoorPanel','UpperPocketTrim','LowerDoorTrim','door_inner_liner',*[f'door_relief_band_{n}' for n in range(5)]];problems=[];samples=[];door=bpy.data.objects['door_main']
for deg in [0,5,15,30,60,90,100,125,135]:
 door.rotation_euler.z=math.radians(deg);bpy.context.view_layer.update()
 for id in door_names:
  t=tree(id);hits=[name for name,v in fixed.items() if t.overlap(v)]
  if hits:problems.append({'door_deg':deg,'moving':id,'fixed':hits})
 samples.append({'door_deg':deg,'moving_parts':len(door_names),'fixed_parts':len(fixed)})
drawer_samples=[]
for deg in [100,125,135]:
 door.rotation_euler.z=math.radians(deg);bpy.context.view_layer.update();door_trees={id:tree(id) for id in ['DoorPanel','door_inner_liner']}
 for f in [0,.5,1]:
  for id,d in spec['drawers'].items():bpy.data.objects[id].location.y=-d['travel_mm']*f/1000
  bpy.context.view_layer.update();moving=[p['id'] for p in spec['parts'] if p['parent'] in spec['drawers'] and any(p['id'].endswith(s) for s in ['_frame','_scooped_front','_floor','_back','_left','_right'])]
  for id in moving:
   t=tree(id);hits=[name for name,v in {**fixed,**door_trees}.items() if t.overlap(v)]
   if hits:problems.append({'door_deg':deg,'drawer_fraction':f,'moving':id,'fixed':hits})
  drawer_samples.append({'door_deg':deg,'drawer_fraction':f,'moving_parts':len(moving)})
report={'passed':not problems,'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'door_samples':samples,'drawer_samples':drawer_samples,'surface_crossings':problems,'scope':'Selected visible panel/liner/drawer surfaces vs case/liner and open door; excludes compressible gasket, small hinge contacts, service removal and site installation'};(m/'qa/clearance-review.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report));assert not problems,problems
