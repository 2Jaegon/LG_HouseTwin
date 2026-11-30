"""Build a reviewable delivery ZIP outside Git; no baselines/caches/ZIP duplication."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,json,struct
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/M876GBB582.AKOR';prefix=m.relative_to(r)
def sha(b):return hashlib.sha256(b).hexdigest()
names=['README-KO.md','integration/README-KO.md','integration/m876-controller.mjs','metadata/delivery-manifest.json','metadata/parts-motion.json','metadata/materials.json','metadata/unconfirmed.json','metadata/lineage.json','references/sources.json','qa/checklist.json','qa/viewer-review.json','qa/viewer-r160-final-observations.json','qa/viewer-r160-closed.png','qa/viewer-r160-magic-right.png','qa/viewer-r160-open.png','qa/motion-regression.json','qa/fusion-reopen.json','qa/blend-reopen.json','qa/delivery-audit.json']
names += ['source/v2/M876GBB582-v2'+s for s in ['.f3d','.step','.blend']]
names += ['web/M876GBB582-'+pose+'.glb' for pose in ['closed','open','magic-open','interactive']]
files=[prefix/name for name in names]
files += [Path(p) for p in ['tools/modeling/serve_viewer.py','tools/modeling/viewer/m876.html']]
three=Path('tools/modeling/viewer/node_modules/three')
files += [three/name for name in ['package.json','LICENSE','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/controls/OrbitControls.js','examples/jsm/utils/BufferGeometryUtils.js']]
assert json.loads((r/three/'package.json').read_text())['version']=='0.160.0'
for name in names:
 if name.endswith('.glb'):
  b=(m/name).read_bytes();j=json.loads(b[20:20+struct.unpack_from('<I',b,12)[0]])
  assert all('uri' not in x for x in j.get('buffers',[])) and all('uri' not in x for x in j.get('images',[]))
out=r.parent/'output/lg-fridge-refined-20261130/M876GBB582-web-handoff-r3.zip';out.parent.mkdir(parents=True,exist_ok=True)
rows=[{'path':p.as_posix(),'bytes':(r/p).stat().st_size,'sha256':sha((r/p).read_bytes())} for p in files]
with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(r/p,p.as_posix())
 z.writestr('START-HERE.txt','M876 web handoff: models/lg/refrigerators/M876GBB582.AKOR/README-KO.md\nRun: python tools/modeling/serve_viewer.py --port 8767\nOpen: http://127.0.0.1:8767/tools/modeling/viewer/m876.html\nRead integration/README-KO.md before connecting to a host. No deployment included.\n')
 z.writestr('PACKAGE-FILES.json',json.dumps(rows,indent=2)+'\n')
with ZipFile(out) as z:
 assert z.testzip() is None
 for row in rows:assert sha(z.read(row['path']))==row['sha256']
report={'package':out.relative_to(r.parent).as_posix(),'bytes':out.stat().st_size,'sha256':sha(out.read_bytes()),'entries':len(rows)+2,'entries_verified':True,'three_revision':160,'external_GLb_dependencies':False,'contains_baselines':False,'zip_committed_to_Git':False,'files':rows}
(m/'qa/package-manifest.json').write_text(json.dumps(report,indent=2)+'\n','utf-8');print(json.dumps({k:v for k,v in report.items() if k!='files'}))
