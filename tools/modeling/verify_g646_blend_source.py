from pathlib import Path
import bpy,json,hashlib,sys
r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(r/'tools/modeling'))
from g646_parts import PARTS,DOORS,DRAWERS
m=r/'models/lg/refrigerators/G646GBB341.AKOR';p=m/'source/v2/G646GBB341-v2.blend'
bpy.ops.wm.open_mainfile(filepath=str(p))
assert len(PARTS)==345
assert all(bpy.data.objects.get(x['id']) for x in PARTS)
for id in DOORS:assert bpy.data.objects[id].type=='EMPTY'
for id in DRAWERS:assert bpy.data.objects[id].type=='EMPTY'
o=bpy.data.objects['basket_door_upper_right_2_front'];v=o.data.vertices[0];old=v.co.copy();v.co.x+=.001;assert abs(v.co.x-old.x-.001)<1e-6;v.co=old
assert all(bpy.data.objects[id].type=='FONT' for id in ['uv_filter_mark','fresh_mark_left','fresh_mark_right'])
report={'reopened_blend':True,'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'shared_parts':len(PARTS),'mesh_objects':sum(o.type=='MESH' for o in bpy.data.objects),'editable_text_objects':3,'independent_door_nodes':len(DOORS),'independent_drawer_nodes':len(DRAWERS),'vertex_edit_revert_in_memory':True,'test_saved_over_source':False,'cad_profile_parity':'see separate CAD QA; not inferred from this test'}
(m/'qa/blend-reopen.json').write_text(json.dumps(report,indent=2)+'\n','utf-8');print(json.dumps(report))
