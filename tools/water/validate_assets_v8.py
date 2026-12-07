import json,struct,hashlib,zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';rows=[]
with zipfile.ZipFile(R.parent/'HouseTwin-water-source-v7-20261207.zip') as old:
    for p in sorted(M.glob('*/metadata/contract.json')):
        sku=p.parent.parent.name;folder=M/sku;changes={}
        for ext in ['f3d','step','blend']:
            f=folder/'source'/(sku+'.'+ext);old_path=f.relative_to(R).as_posix()
            changes[ext]=hashlib.sha256(f.read_bytes()).digest()!=hashlib.sha256(old.read(old_path)).digest()
        if sku not in ['WS511SH','WD522MC','WU523ACB']:assert not any(changes.values()),sku
        if sku=='WU523ACB':assert not changes['f3d'] and not changes['step'] and changes['blend']
        b=(folder/'web'/(sku+'.glb')).read_bytes();assert b[:4]==b'glTF';g=json.loads(b[20:20+struct.unpack_from('<I',b,12)[0]])
        names={n.get('name'):i for i,n in enumerate(g['nodes'])}
        if sku in ['WS511SH','WD522MC','WU523ACB']:
            assert g.get('images') and all('bufferView' in i and 'uri' not in i for i in g['images'])
            qa=json.loads((folder/'qa/roundtrip-v8.json').read_text('utf8'));assert qa['glb_sha256']==hashlib.sha256(b).hexdigest()
        if sku=='WD522MC':
            assert 'DeskNozzleStem' not in names and 'DeskNozzleHousing' in names
            assert names['DeskNozzleHousing'] in g['nodes'][names['DesktopOutletPivot']]['children']
        if sku=='WS511SH':assert not any(n.startswith('StatusIndicator') for n in names)
        rows.append(dict(sku=sku,native_changes=changes,glb_sha256=hashlib.sha256(b).hexdigest(),nodes=len(names)))
result=dict(passed=True,rows=rows,geometry_modified=sum(r['native_changes']['f3d'] for r in rows),blend_modified=sum(r['native_changes']['blend'] for r in rows),browser_verified=False,physical_verified=False)
(R/'docs/water/assets-v8.json').write_text(json.dumps(result,indent=2),'utf8');print(json.dumps({k:v for k,v in result.items() if k!='rows'}))
