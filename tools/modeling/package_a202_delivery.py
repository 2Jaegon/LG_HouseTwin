"""Create a portable actual-file package outside Git, preserving pending UI status."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,json,struct
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR';prefix=m.relative_to(r)
def sha(b):return hashlib.sha256(b).hexdigest()
names=['README-KO.md','integration/README-KO.md','integration/a202-controller.mjs','metadata/delivery-manifest.json','metadata/parts-motion.json','metadata/materials.json','metadata/unconfirmed.json','metadata/lineage.json','references/sources.json','references/REVIEW-KO.md','references/manual/A202S-20230912.pdf','qa/checklist.json','qa/viewer-review.json','qa/delivery-audit.json','qa/blend-reopen.json','qa/fusion-reopen.json','qa/clearance-review.json','qa/motion-regression.json','qa/http-dependencies.json']
names+=['source/v2/A202S-v2'+s for s in ['.f3d','.step','.blend']]
names+=['web/A202S-'+kind+'.glb' for kind in ['closed','open','drawers-open','interactive']]
names+=['qa/'+p for p in ['closed-front.png','closed-side.png','closed-threequarter.png','open-front.png','open-threequarter.png','drawers-open-front.png','drawers-open-threequarter.png','ice-detail.png','bottom-detail.png','closed-render-config.json','open-render-config.json','drawers-open-render-config.json','drawer-detail-render-config.json']]
for name in ['browser-blocker.json','viewer-r160-final-observations.json']:
 if (m/'qa'/name).exists():names.append('qa/'+name)
files=[prefix/p for p in names];files += [p.relative_to(r) for p in sorted((m/'references/gallery').glob('*.jpg'))];files += [p.relative_to(r) for p in sorted((m/'references/manual/online').rglob('*')) if p.is_file()]
files += [Path(p) for p in ['tools/modeling/serve_viewer.py','tools/modeling/viewer/a202.html']]
three=Path('tools/modeling/viewer/node_modules/three');files += [three/p for p in ['package.json','LICENSE','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/controls/OrbitControls.js','examples/jsm/utils/BufferGeometryUtils.js','examples/jsm/environments/RoomEnvironment.js']]
assert json.loads((r/three/'package.json').read_text())['version']=='0.160.0'
for name in names:
 if name.endswith('.glb'):
  b=(m/name).read_bytes();j=json.loads(b[20:20+struct.unpack_from('<I',b,12)[0]]);assert all('uri' not in x for x in j.get('buffers',[])) and all('uri' not in x for x in j.get('images',[]))
status=json.loads((m/'metadata/delivery-manifest.json').read_text('utf8'))['delivery_status'];out=r.parent/'output/lg-fridge-refined-20261201/A202S-web-handoff.zip';out.parent.mkdir(parents=True,exist_ok=True);rows=[{'path':p.as_posix(),'bytes':(r/p).stat().st_size,'sha256':sha((r/p).read_bytes())} for p in files]
with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(r/p,p.as_posix())
 z.writestr('START-HERE.txt',f'A202S handoff status: {status}\nRead models/lg/refrigerators/A202S.AKOR/README-KO.md and qa/delivery-audit.json before use.\nRun: python tools/modeling/serve_viewer.py --port 8767\nOpen: http://127.0.0.1:8767/tools/modeling/viewer/a202.html\nRead integration/README-KO.md for one main door and seven internal drawers.135deg and all drawer lengths are provisional. No deployment.\n')
 z.writestr('PACKAGE-FILES.json',json.dumps(rows,indent=2)+'\n')
with ZipFile(out) as z:
 assert z.testzip() is None
 for row in rows:assert sha(z.read(row['path']))==row['sha256']
q={'package':out.relative_to(r.parent).as_posix(),'delivery_status':status,'bytes':out.stat().st_size,'sha256':sha(out.read_bytes()),'entries':len(rows)+2,'all_entries_verified':True,'three_revision':160,'external_GLB_image_buffer_dependencies':False,'baseline_or_full_reference_zip_included':False,'ZIP_committed_to_Git':False,'files':rows};(m/'qa/package-manifest.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in q.items() if k!='files'}))
