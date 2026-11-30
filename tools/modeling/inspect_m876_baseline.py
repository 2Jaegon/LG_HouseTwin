from pathlib import Path
import bpy,json
from mathutils import Vector
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/M876GBB582.AKOR'
bpy.ops.wm.open_mainfile(filepath=str(m/'source/v2/M876GBB582-v2.blend'))
objects=[]
for o in bpy.data.objects:
 if o.type!='MESH':continue
 corners=[o.matrix_world@Vector(c) for c in o.bound_box];lo=[min(c[i] for c in corners) for i in range(3)];hi=[max(c[i] for c in corners) for i in range(3)]
 objects.append({'name':o.name,'parent':o.parent.name if o.parent else None,'lo':lo,'hi':hi,'materials':[x.name for x in o.data.materials],'verts':len(o.data.vertices)})
report={'objects':objects,'materials':[{'name':x.name,'color':list(x.diffuse_color),'use_nodes':x.use_nodes} for x in bpy.data.materials],'animations':[x.name for x in bpy.data.actions]}
(m/'qa/baseline-inspection.json').write_text(json.dumps(report,indent=2)+'\n','utf-8');print(json.dumps(report))
