from pathlib import Path
import bpy,json
R=Path(__file__).resolve().parents[2];rows=[]
for p in (R/'models/lg/laundry/groups').glob('*/source/*.blend'):
    bpy.ops.wm.open_mainfile(filepath=str(p));bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(p));rows.append({'path':p.relative_to(R).as_posix(),'images':[{'name':i.name,'packed':bool(i.packed_file)} for i in bpy.data.images if i.type!='RENDER_RESULT'],'fonts':[{'name':f.name,'packed':bool(f.packed_file)} for f in bpy.data.fonts if f.filepath!='<builtin>']})
(R/'docs/laundry/blend-packing.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf8');print(json.dumps(rows))
