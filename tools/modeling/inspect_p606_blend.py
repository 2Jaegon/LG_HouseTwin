from pathlib import Path
import bpy,json
from mathutils import Vector
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/P606GBB092.CKOR';bpy.ops.wm.open_mainfile(filepath=str(m/'source/baseline/P606GBB092.blend'))
rows=[]
for o in bpy.data.objects:
 if o.type=='MESH':
  v=[o.matrix_world@Vector(c) for c in o.bound_box];rows.append({'id':o.name,'lo':[min(p[i] for p in v) for i in range(3)],'hi':[max(p[i] for p in v) for i in range(3)],'material':[a.name for a in o.data.materials]})
q={'meshes':rows,'actions':len(bpy.data.actions),'units':bpy.context.scene.unit_settings.system,'unit_scale':bpy.context.scene.unit_settings.scale_length};(m/'qa/baseline-inspection.json').write_text(json.dumps(q,indent=2)+'\n','utf-8');print(json.dumps(q))
