"""Portable single-model current-file package, outside Git."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B103S14.AKOR';dest=r.parent/'output/lg-fridge-refined-20261201/B103S14-web-handoff.zip'
def sha(b):return hashlib.sha256(b).hexdigest()
files=[];allowed={'.md','.json','.f3d','.step','.blend','.glb','.pdf','.jpg','.png','.html','.svg','.mjs'}
for folder in ['source/v2','web','metadata','integration','references','qa']:files.extend(p for p in (m/folder).rglob('*') if p.is_file() and p.suffix in allowed and p.name!='package-manifest.json')
files+=[m/'README-KO.md',r/'tools/modeling/serve_viewer.py',r/'tools/modeling/viewer/b103.html'];three=r/'tools/modeling/viewer/node_modules/three';files += [three/p for p in ['package.json','LICENSE','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/controls/OrbitControls.js','examples/jsm/utils/BufferGeometryUtils.js','examples/jsm/environments/RoomEnvironment.js']];files=sorted(set(files));rows=[dict(path=p.relative_to(r).as_posix(),bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for p in files]
for p in files:assert not p.read_bytes().startswith(b'version https://git-lfs.github.com/spec/v1'),p
status=json.loads((m/'metadata/delivery-manifest.json').read_text('utf8'))['delivery_status'];dest.parent.mkdir(parents=True,exist_ok=True)
with ZipFile(dest,'w',ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(p,p.relative_to(r).as_posix())
 z.writestr('START-HERE.txt',f'B103S14 status:{status}\nRead models/lg/refrigerators/B103S14.AKOR/README-KO.md and integration/README-KO.md.\npython tools/modeling/serve_viewer.py --port 8767\nhttp://127.0.0.1:8767/tools/modeling/viewer/b103.html\n160deg cap/150deg photo pose temporary. Actual UI gate pending. No deployment.\n');z.writestr('PACKAGE-FILES.json',json.dumps(rows,indent=2)+'\n')
with ZipFile(dest) as z:
 assert z.testzip() is None
 for row in rows:assert sha(z.read(row['path']))==row['sha256']
q=dict(package=dest.relative_to(r.parent).as_posix(),delivery_status=status,bytes=dest.stat().st_size,sha256=sha(dest.read_bytes()),entries=len(rows)+2,all_entries_verified=True,three_revision=160,baseline_cache_full_archive_excluded=True,ZIP_committed_to_Git=False,files=rows);(m/'qa/package-manifest.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in q.items() if k!='files'}))
