"""Unpack sealed R2 + R3 delta and apply/rollback the delivered code, not the worktree copy."""
from pathlib import Path
import tempfile,json,zipfile,subprocess,sys,hashlib
R=Path(__file__).resolve().parents[2];D=R/'docs/laundry';target=R/'tmp/portable-dev'
base=json.loads((D/'packages.json').read_text('utf8'))[0];delta=json.loads((D/'packages-commerce.json').read_text('utf8'))['archives'][0]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
before={p.relative_to(target).as_posix():sha(p) for p in target.rglob('*') if p.is_file()};index_before=json.loads((target/'dist/models/products/index.json').read_text('utf8'))
with tempfile.TemporaryDirectory(dir=R/'tmp',prefix='commerce-zip-') as temp:
 package=Path(temp).resolve();assert package.is_relative_to((R/'tmp').resolve())
 for row in [base,delta]:
  archive=Path(row['path']);assert sha(archive)==row['sha256']
  with zipfile.ZipFile(archive) as z:
   assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in z.namelist());z.extractall(package)
 applier=package/'tools/laundry/apply_local.py';subprocess.run([sys.executable,'-X','utf8',str(applier),'--web-root',str(target)],check=True,capture_output=True)
 for sku in ['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN']:
  assert json.loads((target/f'dist/catalog/lg/laundry/{sku}.json').read_text('utf8'))['sku']==sku
  # A sealed historical R3 package must match its frozen upload evidence;
  # later appearance revisions legitimately replace the current six FG/RG GLBs.
  frozen=json.loads((D/'remote-upload/payload-manifest.json').read_text('utf8'))['copied_files']
  for kind in ['closed','interactive','open']:
   rel=f'models/lg/laundry/{sku}/web/{sku}-{kind}.glb'
   assert sha(target/f'dist/models/products/lg-laundry/{sku}-{kind}.glb')==frozen[rel]['sha256']
 for filename in ['laundry_service.py','laundry_commerce.py','laundry_installation.py']:assert (target/'tools'/filename).is_file()
 index_after=json.loads((target/'dist/models/products/index.json').read_text('utf8'));own={'FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN'};assert all(index_after['models'][k]==v for k,v in index_before['models'].items() if k not in own)
 subprocess.run([sys.executable,'-X','utf8',str(applier),'--web-root',str(target),'--rollback'],check=True,capture_output=True)
 assert json.loads((target/'dist/models/products/index.json').read_text('utf8'))==index_before
 for rel,digest in before.items():
  if rel!='dist/models/products/index.json':assert sha(target/rel)==digest,rel
report={'passed':True,'delivered_r2_plus_r3_delta_extracted':True,'all_15_glb_hashes_match_frozen_r5_upload_manifest':True,'current_r6_assets_are_a_separate_revision':True,'delivered_applier_used':True,'target_only_catalog_merge':True,'rollback_restored':True,'input_archives_read_only':True,'base_archive_sha256':base['sha256'],'delta_archive_sha256_tested':delta['sha256']};(D/'zip-delta-verification.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
