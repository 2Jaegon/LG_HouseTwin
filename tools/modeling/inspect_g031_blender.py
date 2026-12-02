from pathlib import Path
import bpy,json,hashlib
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/refrigerators/G646GBB031.AKOR'
p=M/'source/baseline/G646.blend';bpy.ops.wm.open_mainfile(filepath=str(p))
rows=[]
for o in bpy.data.objects:
 if o.type=='MESH':
  vs=[o.matrix_world@Vector(v) for v in o.bound_box]
  rows.append(dict(id=o.name,lo=[min(v[i] for v in vs)*1000 for i in range(3)],hi=[max(v[i] for v in vs)*1000 for i in range(3)],parent=o.parent.name if o.parent else None,vertices=len(o.data.vertices),materials=[dict(name=m.name,rgba=list(m.diffuse_color)) for m in o.data.materials]))
q=dict(sku='G646GBB031.AKOR',source_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),mesh_count=len(rows),meshes=rows,actions=len(bpy.data.actions),source_saved=False)
(M/'qa/baseline-blend.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q))
