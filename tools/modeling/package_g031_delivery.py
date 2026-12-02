"""Portable G031 package with real binaries; source baselines/caches/ZIPs excluded."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json,hashlib
R=Path(__file__).resolve().parents[2];M=R/'models/lg/refrigerators/G646GBB031.AKOR'
dest=R.parent/'output/lg-fridge-refined-20261202/G646GBB031-web-handoff.zip'
sha=lambda b:hashlib.sha256(b).hexdigest()
allowed={'.md','.json','.f3d','.step','.blend','.glb','.pdf','.jpg','.png','.html','.svg','.mjs'}
files=[p for folder in ['source/v2','web','metadata','integration','references','qa'] for p in (M/folder).rglob('*') if p.is_file() and p.suffix in allowed and p.name!='package-manifest.json']
files += [M/'README-KO.md',R/'tools/modeling/serve_viewer.py',R/'tools/modeling/viewer/g031.html']
three=R/'tools/modeling/viewer/node_modules/three';assert json.loads((three/'package.json').read_text())['version']=='0.160.0'
files += [three/p for p in ['package.json','LICENSE','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/controls/OrbitControls.js','examples/jsm/utils/BufferGeometryUtils.js','examples/jsm/environments/RoomEnvironment.js']]
files=sorted(set(files));rows=[]
for p in files:
 b=p.read_bytes();assert not b.startswith(b'version https://git-lfs.github.com/spec/v1');rows.append(dict(path=p.relative_to(R).as_posix(),bytes=len(b),sha256=sha(b)))
dest.parent.mkdir(parents=True,exist_ok=True)
with ZipFile(dest,'w',ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(p,p.relative_to(R).as_posix())
 z.writestr('START-HERE.txt','G646GBB031.AKOR: read model README-KO.md and integration/README-KO.md.\npython tools/modeling/serve_viewer.py --port 8769\nhttp://127.0.0.1:8769/tools/modeling/viewer/g031.html\nUpper110 official; freezer110 temporary, compound path/runner travel visualization-only. Installation interference needs_verification. No deployment.\n')
 z.writestr('PACKAGE-FILES.json',json.dumps(rows,indent=2)+'\n')
with ZipFile(dest) as z:
 assert z.testzip() is None
 for row in rows:assert sha(z.read(row['path']))==row['sha256']
q=dict(package=dest.relative_to(R.parent).as_posix(),bytes=dest.stat().st_size,sha256=sha(dest.read_bytes()),entries=len(rows)+2,all_entries_verified=True,three_revision=160,ZIP_committed_to_Git=False,files=rows)
(M/'qa/package-manifest.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in q.items() if k!='files'}))
