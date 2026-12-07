"""Verify the delivered overlay, actual applier and rollback in a separate target."""
from pathlib import Path
import tempfile,json,zipfile,subprocess,sys,hashlib,shutil
R=Path(__file__).resolve().parents[2];D=R/'docs/laundry';Q=D/'installation-r4'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
archives=[json.loads((D/'packages.json').read_text('utf8'))[0],json.loads((D/'packages-commerce.json').read_text('utf8'))['archives'][0],json.loads((Q/'packages.json').read_text('utf8'))['archives'][0]]
with tempfile.TemporaryDirectory(dir=R/'tmp',prefix='installation-r4-zip-') as temp:
 work=Path(temp);package=work/'package';package.mkdir();target=work/'editor';shutil.copytree(R/'tmp/portable-dev',target)
 before={p.relative_to(target).as_posix():sha(p) for p in target.rglob('*') if p.is_file()};index_before=json.loads((target/'dist/models/products/index.json').read_text('utf8'))
 for row in archives:
  archive=Path(row['path']);assert sha(archive)==row['sha256']
  with zipfile.ZipFile(archive) as z:
   assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in z.namelist());assert z.testzip() is None
   manifest=json.loads(z.read('SHA256-MANIFEST.json'))
   for name,info in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==info['sha256']
   z.extractall(package)
 applier=package/'tools/laundry/apply_local.py';subprocess.run([sys.executable,'-X','utf8',str(applier),'--web-root',str(target)],check=True,capture_output=True)
 for sku in ['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN']:
  for kind in ['closed','interactive','open']:assert sha(target/f'dist/models/products/lg-laundry/{sku}-{kind}.glb')==sha(R/f'models/lg/laundry/{sku}/web/{sku}-{kind}.glb')
 assert sha(target/'tools/laundry_field_installation.py')==sha(R/'tools/laundry/field_installation.py')
 assert sha(target/'dist/js/laundry-field-survey.js')==sha(R/'tools/laundry/laundry-field-survey.js')
 assert sha(target/'dist/catalog/lg/laundry/site-installation-rules.json')==sha(R/'models/lg/laundry/shared/site-installation-rules.json')
 index_after=json.loads((target/'dist/models/products/index.json').read_text('utf8'));own={'FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN'};assert all(index_after['models'][k]==v for k,v in index_before['models'].items() if k not in own)
 # Exercise the module and rules loaded from the delivered runtime, not the source tree.
 script="import sys,json;from pathlib import Path;sys.path.insert(0,sys.argv[1]);import laundry_field_installation as f;root=Path(sys.argv[1]).parent;c=json.loads((root/'dist/catalog/lg/laundry/FX25GAR.json').read_text('utf8'));r=f.evaluate_site([c],{'mode':'standalone','poses':[{'origin_mm':[0,0,0],'yaw_rad':0}]},{});assert any(x['id']=='FX25GAR.water.route' and x['status']=='unknown' for x in r['checks']);assert f.load_rules()['revision']=='installation-r4'"
 subprocess.run([sys.executable,'-X','utf8','-c',script,str(target/'tools')],check=True,capture_output=True)
 subprocess.run([sys.executable,'-X','utf8',str(applier),'--web-root',str(target),'--rollback'],check=True,capture_output=True)
 assert json.loads((target/'dist/models/products/index.json').read_text('utf8'))==index_before
 for rel,digest in before.items():
  if rel!='dist/models/products/index.json':assert sha(target/rel)==digest,rel
report={'passed':True,'archives_read_only':True,'r2_r3_r4_overlay_verified':True,'zip_crc_and_manifest_sha256_verified':True,'delivered_applier_and_runtime_used':True,'all_15_glbs_match':True,'unrelated_catalog_keys_retained':len([k for k in index_before['models'] if k not in own]),'rollback_restored':True,'r4_archive_sha256':archives[-1]['sha256'],'actual_site_approved':False}
(Q/'zip-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print(json.dumps(report))
