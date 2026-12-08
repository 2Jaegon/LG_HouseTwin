"""Verify the R5 delivered overlay and its actual copied runtime."""
from pathlib import Path
import tempfile,shutil,json,zipfile,hashlib,subprocess,sys
R=Path(__file__).resolve().parents[2];D=R/'docs/laundry';Q=D/'stacking-r5'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
archives=[json.loads((D/'packages.json').read_text('utf8'))[0]]+[json.loads((p).read_text('utf8'))['archives'][0] for p in [D/'packages-commerce.json',D/'installation-r4/packages.json',Q/'packages.json']]
with tempfile.TemporaryDirectory(dir=R/'tmp',prefix='stacking-r5-zip-') as temp:
 root=Path(temp);package=root/'package';package.mkdir();target=root/'editor';shutil.copytree(R/'tmp/portable-dev',target);before={p.relative_to(target).as_posix():sha(p) for p in target.rglob('*') if p.is_file()};before_index=json.loads((target/'dist/models/products/index.json').read_text('utf8'))
 for row in archives:
  p=Path(row['path']);assert sha(p)==row['sha256']
  with zipfile.ZipFile(p) as z:
   assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in z.namelist());assert z.testzip() is None
   for name,info in json.loads(z.read('SHA256-MANIFEST.json')).items():assert hashlib.sha256(z.read(name)).hexdigest()==info['sha256']
   z.extractall(package)
 applier=package/'tools/laundry/apply_local.py';subprocess.run([sys.executable,'-X','utf8',str(applier),'--web-root',str(target)],check=True,capture_output=True)
 for sku in ['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN']:
  for kind in ['closed','interactive','open']:assert sha(target/f'dist/models/products/lg-laundry/{sku}-{kind}.glb')==sha(R/f'models/lg/laundry/{sku}/web/{sku}-{kind}.glb')
 assert sha(target/'dist/js/laundry-stacking.js')==sha(R/'tools/laundry/laundry-stacking.js');assert sha(target/'tools/laundry_stacking.py')==sha(R/'tools/laundry/stacking.py')
 own={'FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN'};after=json.loads((target/'dist/models/products/index.json').read_text('utf8'));assert all(after['models'][k]==v for k,v in before_index['models'].items() if k not in own)
 code="import sys,json;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from laundry_stacking import stacking_pair;root=Path(sys.argv[1]).parent/'dist/catalog/lg/laundry';load=lambda s:json.loads((root/(s+'.json')).read_text('utf8'));r=stacking_pair(load('FX25GAR'),load('RD20ENER'),load('compatibility'));assert r['preview_available'] and r['required_kit']=='WMKITG' and not r['field_installation_approval'];assert stacking_pair(load('FX25GAR'),load('RG20GN'),load('compatibility'))['status']=='needs_confirmation'"
 subprocess.run([sys.executable,'-X','utf8','-c',code,str(target/'tools')],check=True,capture_output=True);subprocess.run([sys.executable,'-X','utf8',str(applier),'--web-root',str(target),'--rollback'],check=True,capture_output=True);assert json.loads((target/'dist/models/products/index.json').read_text('utf8'))==before_index
 for rel,digest in before.items():
  if rel!='dist/models/products/index.json':assert sha(target/rel)==digest,rel
report={'passed':True,'r2_r3_r4_r5_overlay_verified':True,'all_archives_read_only':True,'zip_crc_and_manifest_sha256_verified':True,'actual_delivered_runtime_used':True,'all_15_glbs_preserved':True,'unrelated_catalog_keys_preserved':len([k for k in before_index['models'] if k not in own]),'apply_and_rollback_verified':True,'r5_archive_sha256':archives[-1]['sha256'],'field_installation_approved':False};(Q/'zip-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print(json.dumps(report))
