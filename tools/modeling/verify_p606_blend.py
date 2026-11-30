from pathlib import Path
import bpy,json,hashlib
from mathutils import Vector
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/P606GBB092.CKOR';spec=json.loads((m/'metadata/parts-motion.json').read_text('utf8'));p=m/'source/v2/P606GBB092-v2.blend';bpy.ops.wm.open_mainfile(filepath=str(p));mesh_count=sum(o.type=='MESH' for o in bpy.data.objects);assert mesh_count==15+len(spec['parts'])
for part in spec['parts']:
 o=bpy.data.objects[part['id']];v=[o.matrix_world@Vector(c) for c in o.bound_box];a=[min(q[i] for q in v)*1000 for i in range(3)]+[max(q[i] for q in v)*1000 for i in range(3)];assert max(abs(x-y) for x,y in zip(a,part['lo']+part['hi']))<.05,part['id']
for name,(lo,hi,mat) in spec['retained_catalogue_parts'].items():
 o=bpy.data.objects[name];v=[o.matrix_world@Vector(c) for c in o.bound_box];a=[min(q[i] for q in v)*1000 for i in range(3)]+[max(q[i] for q in v)*1000 for i in range(3)];assert max(abs(x-y) for x,y in zip(a,lo+hi))<.05,name
assert len(bpy.data.actions)==11
assert bpy.data.objects['tray_freezer_upper'].parent.name=='drawer_freezer'
assert bpy.data.objects['mullion_fold'].parent.name=='door_upper_left'
o=bpy.data.objects['upper_right_glass_face'];v=o.data.vertices[0];old=v.co.copy();v.co.x+=.001;assert abs(v.co.x-old.x-.001)<1e-6;v.co=old
q={'passed':True,'stage':spec['stage'],'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'mesh_count':mesh_count,'editable_graphics':sum(o.type=='FONT' for o in bpy.data.objects),'shared_parts_checked':len(spec['parts']),'retained_catalogue_parts_checked':15,'source_actions':11,'bounds_tolerance_mm':.05,'vertex_edit_revert_in_memory':True,'source_overwritten_by_QA':False};(m/'qa/blend-reopen.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q))
