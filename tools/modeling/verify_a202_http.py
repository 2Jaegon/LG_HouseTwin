"""Check localhost dependency/payload availability; not a browser rendering test."""
from pathlib import Path
import urllib.request,hashlib,json,re
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR';prefix='http://127.0.0.1:8767/';paths=['tools/modeling/viewer/a202.html','tools/modeling/viewer/node_modules/three/build/three.module.js','tools/modeling/viewer/node_modules/three/examples/jsm/loaders/GLTFLoader.js','tools/modeling/viewer/node_modules/three/examples/jsm/controls/OrbitControls.js','tools/modeling/viewer/node_modules/three/examples/jsm/utils/BufferGeometryUtils.js','tools/modeling/viewer/node_modules/three/examples/jsm/environments/RoomEnvironment.js','models/lg/refrigerators/A202S.AKOR/metadata/parts-motion.json','models/lg/refrigerators/A202S.AKOR/integration/a202-controller.mjs']
paths+=['models/lg/refrigerators/A202S.AKOR/web/A202S-'+p+'.glb' for p in ['closed','open','drawers-open','interactive']];rows=[]
for path in paths:
 with urllib.request.urlopen(prefix+path,timeout=20) as response:b=response.read();assert response.status==200
 digest=hashlib.sha256(b).hexdigest();assert digest==hashlib.sha256((r/path).read_bytes()).hexdigest();rows.append({'path':path,'http200':True,'sha256':digest})
s=(r/'tools/modeling/viewer/a202.html').read_text('utf8');module=re.search(r'<script type="module">(.*?)</script>',s,re.S)[1];(r/'tmp/a202/viewer-module.mjs').write_text(module,'utf8')
q={'passed_HTTP_dependencies':True,'browser_render_verified':False,'actual_UI_controls_verified':False,'three_revision_pinned':160,'assets':rows};(m/'qa/http-dependencies.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in q.items() if k!='assets'}))
