from pathlib import Path
import bpy,json
from mathutils import Vector
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B053S14.AKOR';bpy.ops.wm.open_mainfile(filepath=str(m/'source/baseline/B053.blend'));rows=[]
for o in bpy.data.objects:
 if o.type!='MESH':continue
 v=[o.matrix_world@Vector(c) for c in o.bound_box];rows.append(dict(name=o.name,lo=[min(c[i] for c in v)*1000 for i in range(3)],hi=[max(c[i] for c in v)*1000 for i in range(3)],vertices=len(o.data.vertices),materials=[mat.name for mat in o.data.materials]))
q=dict(meshes=rows,actions=len(bpy.data.actions),materials=[mat.name for mat in bpy.data.materials]);(m/'qa/baseline-blend.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q))
