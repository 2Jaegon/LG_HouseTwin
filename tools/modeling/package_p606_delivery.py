"""Portable actual-file handoff outside Git, with explicit current QA status."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,json,struct
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/P606GBB092.CKOR';prefix=m.relative_to(r)
def sha(b):return hashlib.sha256(b).hexdigest()
names=['README-KO.md','integration/README-KO.md','integration/p606-controller.mjs','metadata/delivery-manifest.json','metadata/parts-motion.json','metadata/materials.json','metadata/unconfirmed.json','metadata/lineage.json','references/sources.json','references/REVIEW-KO.md','references/manual/manual-discovery.json','references/manual/P606GBB092-20260924.pdf','qa/checklist.json','qa/viewer-review.json','qa/viewer-r160-closed.png','qa/motion-regression.json','qa/fusion-reopen.json','qa/blend-reopen.json','qa/clearance-review.json','qa/delivery-audit.json']
for name in ['viewer-r160-final-observations.json','browser-blocker.json','viewer-r160-open.png','viewer-r160-drawers.png']:
 if (m/'qa'/name).exists():names.append('qa/'+name)
names += ['source/v2/P606GBB092-v2'+s for s in ['.f3d','.step','.blend']]
names += ['web/P606GBB092-'+pose+'.glb' for pose in ['closed','doors-open','drawers-open','open','interactive']]
names += ['qa/'+p for p in ['closed-front.png','closed-side.png','closed-threequarter.png','doors-open-front.png','doors-open-threequarter.png','drawers-open-front.png','drawers-open-threequarter.png','open-front.png','open-threequarter.png','convertible-detail.png','freezer-detail.png','closed-render-config.json','doors-open-render-config.json','drawers-open-render-config.json','open-render-config.json','drawer-detail-render-config.json']]
files=[prefix/name for name in names]
files += [p.relative_to(r) for p in sorted((m/'references/gallery').glob('*.jpg'))]
files += [Path(p) for p in ['tools/modeling/serve_viewer.py','tools/modeling/viewer/p606.html']]
three=Path('tools/modeling/viewer/node_modules/three')
files += [three/name for name in ['package.json','LICENSE','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/controls/OrbitControls.js','examples/jsm/utils/BufferGeometryUtils.js']]
assert json.loads((r/three/'package.json').read_text())['version']=='0.160.0'
for name in names:
 if name.endswith('.glb'):
  b=(m/name).read_bytes();j=json.loads(b[20:20+struct.unpack_from('<I',b,12)[0]])
  assert all('uri' not in x for x in j.get('buffers',[])) and all('uri' not in x for x in j.get('images',[]))
status=json.loads((m/'metadata/delivery-manifest.json').read_text())['delivery_status']
out=r.parent/'output/lg-fridge-refined-20261130/P606GBB092-web-handoff.zip';out.parent.mkdir(parents=True,exist_ok=True)
rows=[{'path':p.as_posix(),'bytes':(r/p).stat().st_size,'sha256':sha((r/p).read_bytes())} for p in files]
with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(r/p,p.as_posix())
 z.writestr('START-HERE.txt',f'P606 handoff status: {status}\nRead: models/lg/refrigerators/P606GBB092.CKOR/README-KO.md and qa/delivery-audit.json\nRun: python tools/modeling/serve_viewer.py --port 8767\nOpen: http://127.0.0.1:8767/tools/modeling/viewer/p606.html\nRead integration/README-KO.md before integrating. Provisional runner/hinge limits retained. No deployment included.\n')
 z.writestr('PACKAGE-FILES.json',json.dumps(rows,indent=2)+'\n')
with ZipFile(out) as z:
 assert z.testzip() is None
 for row in rows:assert sha(z.read(row['path']))==row['sha256']
report={'package':out.relative_to(r.parent).as_posix(),'delivery_status':status,'bytes':out.stat().st_size,'sha256':sha(out.read_bytes()),'entries':len(rows)+2,'entries_verified':True,'three_revision':160,'external_GLb_dependencies':False,'contains_baselines':False,'zip_committed_to_Git':False,'files':rows}
(m/'qa/package-manifest.json').write_text(json.dumps(report,indent=2)+'\n','utf-8');print(json.dumps({k:v for k,v in report.items() if k!='files'}))
