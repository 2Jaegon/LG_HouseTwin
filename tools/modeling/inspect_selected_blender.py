from pathlib import Path
import bpy,json,hashlib,sys
from mathutils import Vector
R=Path(__file__).resolve().parents[2]
for x in json.loads((R/'docs/modeling/priority-20261202.json').read_text('utf8'))['items']:
 m=R/'models/lg/refrigerators'/x['sku']
 if (m/'qa/baseline-blend.json').exists():continue
 ps=list((m/'source/baseline').glob('*.blend'))
 if not ps:continue
 p=ps[0];bpy.ops.wm.open_mainfile(filepath=str(p));rows=[]
 for o in bpy.data.objects:
  if o.type=='MESH':
   vs=[o.matrix_world@Vector(v) for v in o.bound_box];rows.append(dict(id=o.name,lo=[min(v[i] for v in vs)*1000 for i in range(3)],hi=[max(v[i] for v in vs)*1000 for i in range(3)],parent=o.parent.name if o.parent else None,vertices=len(o.data.vertices),materials=[dict(name=m.name,rgba=list(m.diffuse_color)) for m in o.data.materials]))
 q=dict(sku=x['sku'],source_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),mesh_count=len(rows),meshes=rows,actions=len(bpy.data.actions),source_saved=False)
 (m/'qa/baseline-blend.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print('BASELINE_INSPECTED',x['sku'],len(rows),flush=True)
