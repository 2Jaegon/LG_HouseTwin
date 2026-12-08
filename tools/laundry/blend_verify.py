from pathlib import Path
import bpy,json,struct
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry';rows=[]
for gid in ['LW-FX25','LD-RD20ENER-824']:
    path=M/'groups'/gid/'source'/(gid+'.blend');bpy.ops.wm.open_mainfile(filepath=str(path));assert bpy.data.objects.get('DoorHinge');assert any(a.name.startswith('DoorOpen') for a in bpy.data.actions);rows.append({'group':gid,'blend_reopened':True,'meshes':sum(o.type=='MESH' for o in bpy.data.objects),'native_fusion_parts':sum(bool(o.get('native_fusion_part')) for o in bpy.data.objects)})
for sku in ['FX25GAR','FX25EAR','RD20ENER']:
    for kind in ['closed','interactive','open']:
        data=(M/sku/'web'/f'{sku}-{kind}.glb').read_bytes();assert data[:4]==b'glTF';length=struct.unpack_from('<I',data,12)[0];gltf=json.loads(data[20:20+length]);assert any(n.get('name')=='DoorHinge' for n in gltf['nodes']);assert gltf.get('images') and all('bufferView' in im for im in gltf['images']);assert bool(gltf.get('animations'))==(kind=='interactive')
        if kind=='open':
            node=next(n for n in gltf['nodes'] if n.get('name')=='DoorHinge');assert 'rotation' in node and abs(node['rotation'][1])>.1
        rows.append({'sku':sku,'kind':kind,'embedded_texture':True,'door_node':True,'animation_clips':[a['name'] for a in gltf.get('animations',[])],'bytes':len(data)})
(R/'docs/laundry/blend-glb-verification.json').write_text(json.dumps(rows,indent=2),'utf8');print(json.dumps({'passed':True,'checks':len(rows)}))
