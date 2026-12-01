from pathlib import Path
import bpy,json,hashlib
from mathutils import Vector
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR';q=json.loads((m/'metadata/parts-motion.json').read_text('utf8'));source=m/'source/v2/A202S-v2.blend';bpy.ops.wm.open_mainfile(filepath=str(source));expected={id:(lo,hi) for id,(lo,hi,mat) in q['retained_b77_parts'].items()};expected.update({p['id']:(p['lo'],p['hi']) for p in q['parts']});assert sum(o.type=='MESH' for o in bpy.data.objects)==len(expected)
for id,(lo,hi) in expected.items():
 o=bpy.data.objects[id];v=[o.matrix_world@Vector(c) for c in o.bound_box];bb=[min(c[i] for c in v)*1000 for i in range(3)]+[max(c[i] for c in v)*1000 for i in range(3)];assert max(abs(a-b) for a,b in zip(bb,lo+hi))<.05,(id,bb,lo+hi)
assert len(bpy.data.actions)==8
for id in q['door']['baseline']:assert bpy.data.objects[id].parent.name=='door_main'
for p in q['parts']:
 if p['parent']:assert bpy.data.objects[p['id']].parent.name==p['parent']
v=bpy.data.objects['DoorPanel'].data.vertices[0];old=v.co.copy();v.co.x+=.001;assert abs(v.co.x-old.x-.001)<1e-6;v.co=old
report={'passed':True,'stage':q['stage'],'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'shared_parts_checked':len(expected),'retained_b77_meshes':20,'new_detail_parts':len(q['parts']),'source_actions':8,'editable_graphics':sum(o.type=='FONT' for o in bpy.data.objects),'bounds_tolerance_mm':.05,'vertex_edit_revert_in_memory':True,'source_overwritten_by_QA':False};(m/'qa/blend-reopen.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
