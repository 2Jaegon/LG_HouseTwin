import bpy,json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';rows=[]
for p in sorted(M.glob('*/metadata/contract.json')):
 c=json.loads(p.read_text('utf8'));s=c['sku'];bpy.ops.wm.open_mainfile(filepath=str(M/s/'source'/(s+'.blend')))
 mats=[]
 for m in bpy.data.materials:
  if m.users:
   node=m.node_tree.nodes.get('Principled BSDF') if m.use_nodes else None
   mats.append(dict(name=m.name,rgb=list(node.inputs['Base Color'].default_value) if node else list(m.diffuse_color),textured=bool(node and node.inputs['Base Color'].is_linked)))
 rows.append(dict(sku=s,finish=c['finish'],materials=mats,nodes=[o.name for o in bpy.context.scene.objects if o.type=='EMPTY']))
D=R/'docs/water/completion-30';D.mkdir(exist_ok=True);(D/'material-audit-before.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf8');print('AUDIT',len(rows),flush=True)
