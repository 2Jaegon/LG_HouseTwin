from pathlib import Path
import bpy,json,struct,hashlib
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';rows=[]
for sku in ['WD522MC','WU523ACB','WU923ACB']:
 f=M/sku;bpy.ops.wm.open_mainfile(filepath=str(f/'source'/(sku+'.blend')))
 assert bpy.data.objects.get('WaterHeadPivot') and bpy.data.objects.get('LowerAssembly')
 blob=(f/'web'/(sku+'.glb')).read_bytes();magic,version,length=struct.unpack('<III',blob[:12]);assert magic==0x46546c67 and version==2 and length==len(blob)
 n,t=struct.unpack('<II',blob[12:20]);g=json.loads(blob[20:20+n]);names=[n.get('name') for n in g['nodes']]
 assert 'WaterHeadPivot' in names and 'LowerAssembly' in names
 if sku=='WD522MC':assert 'DesktopOutletPivot' in names
 assert len(names)==len(set(names))
 # Check exact imported CAD body bounds in Blender Z-up metres.
 body=next(o for o in bpy.context.scene.objects if o.type=='MESH' and ('DeskBody' if sku=='WD522MC' else 'LowerBody') in o.name)
 v=[body.matrix_world@Vector(c) for c in body.bound_box];sizes=[(max(c[i] for c in v)-min(c[i] for c in v))*1000 for i in range(3)]
 expected=[132,359,363] if sku=='WD522MC' else [170,410,420]
 assert max(abs(a-b) for a,b in zip(sizes,expected))<.1,(sku,sizes)
 rows.append(dict(sku=sku,blend_reopened=True,glb_valid=True,body_cad_xyz_mm=sizes,appearance_score=None,files={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in list((f/'source').glob('*'))+list((f/'web').glob('*')) if p.suffix in ['.f3d','.step','.blend','.glb']}))
(R/'docs/water/assets-qa.json').write_text(json.dumps(rows,indent=2),'utf8');print('Verified 3 BLEND and GLB assets')
