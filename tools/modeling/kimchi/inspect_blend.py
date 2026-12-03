from pathlib import Path
import bpy,json
from mathutils import Vector
R=Path(__file__).resolve().parents[3]
q=json.loads((R/'docs/modeling/kimchi-20261203/selection.json').read_text('utf8'))
for item in q['models']:
 m=R/'models/lg/kimchi-refrigerators'/item['sku'];p=next((m/'source/baseline').glob('*.blend'));bpy.ops.wm.open_mainfile(filepath=str(p));rows=[]
 for o in bpy.data.objects:
  if o.type!='MESH':continue
  vs=[o.matrix_world@Vector(v) for v in o.bound_box];a=[min(v[i] for v in vs)*1000 for i in range(3)];b=[max(v[i] for v in vs)*1000 for i in range(3)]
  rows.append(dict(id=o.name,lo=a,hi=b,parent=o.parent.name if o.parent else None,vertices=len(o.data.vertices),materials=[m.name for m in o.data.materials]))
 (m/'qa/baseline-blend.json').write_text(json.dumps(dict(source=str(p),parts=rows,actions=len(bpy.data.actions)),ensure_ascii=False,indent=2)+'\n','utf8');print('BASELINE',item['model'],len(rows),flush=True)
