from pathlib import Path
import bpy,json,math,hashlib
from mathutils.bvhtree import BVHTree
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B103S14.AKOR';p=m/'source/v2/B103S14-v2.blend';bpy.ops.wm.open_mainfile(filepath=str(p))
def tree(id):
 e=bpy.data.objects[id].evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=e.to_mesh();t=BVHTree.FromPolygons([e.matrix_world@v.co for v in mesh.vertices],[list(f.vertices) for f in mesh.polygons]);e.to_mesh_clear();return t
fixed_ids=['BodyCase','TopCap','liner_left','liner_right','liner_floor','liner_ceiling','liner_back','front_return_-220','front_return_211','cooling_floor','cooling_back','cooling_side_-204','cooling_side_143','cooling_front_rim','thermostat_housing','vegetable_front_guard']+[p['id'] for p in json.loads((m/'metadata/parts-motion.json').read_text('utf8'))['parts'] if p['id'].startswith('wire_')];fixed={id:tree(id) for id in fixed_ids};spec=json.loads((m/'metadata/parts-motion.json').read_text('utf8'));moving=['DoorPanel','UpperPocketTrim','LowerDoorTrim']+[p['id'] for p in spec['parts'] if p['parent']=='door_main'];door=bpy.data.objects['door_main'];problems=[];samples=[]
for deg in [0,1,3,5,10,15,30,60,90,110,130,145,150,160]:
 door.rotation_euler.z=math.radians(deg);bpy.context.view_layer.update()
 for id in moving:
  t=tree(id);hits=[name for name,v in fixed.items() if t.overlap(v)]
  if hits:problems.append(dict(door_deg=deg,moving=id,fixed=hits))
 samples.append(dict(door_deg=deg,moving_parts=len(moving),fixed_parts=len(fixed)))
q=dict(passed=not problems,source_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),samples=samples,surface_crossings=problems,scope='Selected visible door/pocket/liner panels vs cabinet/cooling/shelf; excludes compressible gasket/small hinge contacts/service removal/site installation; not factory motion certification');(m/'qa/clearance-review.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q));assert not problems,problems
