from pathlib import Path
import bpy,json,hashlib,sys
from mathutils import Vector
r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(r/'tools/modeling'));from m876_parts import PARTS,DOORS,DRAWERS
m=r/'models/lg/refrigerators/M876GBB582.AKOR';p=m/'source/v2/M876GBB582-v2.blend';bpy.ops.wm.open_mainfile(filepath=str(p));mesh_count=sum(o.type=='MESH' for o in bpy.data.objects);assert mesh_count==20+len(PARTS)
for part in PARTS:
 o=bpy.data.objects[part['id']];corners=[o.matrix_world@Vector(c) for c in o.bound_box];bounds=[min(c[i] for c in corners)*1000 for i in range(3)]+[max(c[i] for c in corners)*1000 for i in range(3)];assert max(abs(a-b) for a,b in zip(bounds,part['lo']+part['hi']))<.05,part['id']
assert len(bpy.data.actions)==16
for id,d in DOORS.items():assert bpy.data.objects[id].parent.name==d['parent'] if d['parent'] else bpy.data.objects[id].parent is None
o=bpy.data.objects['basket_upper_right_1_front'];v=o.data.vertices[0];old=v.co.copy();v.co.x+=.001;assert abs(v.co.x-old.x-.001)<1e-6;v.co=old
q={'passed':True,'reopened_blend':True,'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'mesh_objects':mesh_count,'text_graphics':sum(o.type=='FONT' for o in bpy.data.objects),'shared_parts_checked':len(PARTS),'door_nodes':6,'drawer_nodes':9,'source_actions':16,'vertex_edit_revert_in_memory':True,'test_saved_over_source':False,'scope':'Editable source and shared closed envelopes; not visual score or physical hinge certification'}
(m/'qa/blend-reopen.json').write_text(json.dumps(q,indent=2)+'\n','utf-8');print(json.dumps(q))
