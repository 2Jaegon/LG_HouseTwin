"""HTTP payload/dependency check only; never substitute this for real UI review."""
from pathlib import Path
import urllib.request,json,hashlib,re
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B053S14.AKOR';prefix='http://127.0.0.1:8767/';paths=['tools/modeling/viewer/b053.html','models/lg/refrigerators/B053S14.AKOR/metadata/parts-motion.json','models/lg/refrigerators/B053S14.AKOR/integration/b053-controller.mjs']+['models/lg/refrigerators/B053S14.AKOR/web/B053S14-'+kind+'.glb' for kind in ['closed','open','interactive']]+['tools/modeling/viewer/node_modules/three/'+s for s in ['build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/controls/OrbitControls.js','examples/jsm/utils/BufferGeometryUtils.js','examples/jsm/environments/RoomEnvironment.js']];rows=[]
for path in paths:
 with urllib.request.urlopen(prefix+path,timeout=20) as response:b=response.read();assert response.status==200
 digest=hashlib.sha256(b).hexdigest();assert digest==hashlib.sha256((r/path).read_bytes()).hexdigest();rows.append(dict(path=path,http200=True,sha256=digest))
s=(r/'tools/modeling/viewer/b053.html').read_text('utf8');module=re.search(r'<script type="module">(.*?)</script>',s,re.S)[1];(r/'tmp/b053/viewer-module.mjs').write_text(module,'utf8');q=dict(passed_HTTP_dependencies=True,browser_render_verified=False,actual_UI_controls_verified=False,three_revision_pinned=160,assets=rows);(m/'qa/http-dependencies.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print('B053 HTTP dependencies passed; actual UI unverified')
