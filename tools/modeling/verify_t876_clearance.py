"""Selected visible panel surface crossings over sampled independent door angles."""
from pathlib import Path
import bpy,json,math,hashlib
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parents[2];M=R/'models/lg/refrigerators/T876MEE1H1.CKOR';src=M/'source/v2/T876MEE1H1-v2.blend';bpy.ops.wm.open_mainfile(filepath=str(src));spec=json.loads((M/'metadata/parts-motion.json').read_text('utf8'))
def tree(id):
 o=bpy.data.objects[id].evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=o.to_mesh();t=BVHTree.FromPolygons([o.matrix_world@v.co for v in mesh.vertices],[list(p.vertices) for p in mesh.polygons]);o.to_mesh_clear();return t
fixed_ids=['BodyCaseReused','upper_left','upper_right','upper_floor','upper_ceiling','upper_back','upper_control_header']+[p['id'] for p in spec['parts'] if p['id'].startswith(('freezer_left_','freezer_right_','shelf_')) and p['parent'] is None];fixed={id:tree(id) for id in fixed_ids};issues=[];samples=[]
for id,h in spec['hinges'].items():
 moving=h['baseline']+[p['id'] for p in spec['parts'] if p['parent']==id];moving=[n for n in moving if not n.endswith('Seal')]
 if id=='door_upper_right':moving+=spec['hinges']['door_magic_right']['baseline']+[p['id'] for p in spec['parts'] if p['parent']=='door_magic_right']
 for deg in sorted(set([0,1,3,5,10,15,30,60,90,h['pose_deg'],h['max_deg']])):
  for id2 in spec['hinges']:bpy.data.objects[id2].rotation_euler.z=0
  bpy.data.objects[id].rotation_euler.z=math.radians(h['sign']*deg);bpy.context.view_layer.update()
  for name in moving:
   t=tree(name);hits=[n for n,v in fixed.items() if t.overlap(v)]
   if hits:issues.append(dict(door=id,deg=deg,moving=name,fixed=hits))
  samples.append(dict(door=id,deg=deg,moving_parts=len(moving),fixed_parts=len(fixed)))
q=dict(passed=not issues,source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),samples=samples,surface_crossings=issues,scope='Selected visible body/liner/shelf panels versus door/attached storage at sampled independent angles; excludes compressible seals/small hinge contacts/service removal/site installation. Not factory linkage certification.');(M/'qa/clearance-review.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q));assert not issues,issues
