"""Read preserved actual BLEND; no changes to original model."""
from pathlib import Path
import bpy,json
from mathutils import Vector
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR'
bpy.ops.wm.open_mainfile(filepath=str(m/'source/baseline/A202.blend'));objects=[]
for o in bpy.data.objects:
 if o.type!='MESH':continue
 corners=[o.matrix_world@Vector(c) for c in o.bound_box]
 objects.append({'name':o.name,'parent':o.parent.name if o.parent else None,'lo':[min(c[i] for c in corners) for i in range(3)],'hi':[max(c[i] for c in corners) for i in range(3)],'materials':[x.name for x in o.data.materials],'vertices':len(o.data.vertices)})
q={'objects':objects,'materials':[{'name':x.name,'color':list(x.diffuse_color),'use_nodes':x.use_nodes} for x in bpy.data.materials],'actions':[x.name for x in bpy.data.actions]};(m/'qa/baseline-inspection.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q))
