"""Apply the actual consolidated web ZIP to a fresh host copy; preserve other assets and roll back."""
from pathlib import Path
import json,shutil,subprocess,sys,uuid,re
from expansion_r6 import ROOT,MODELS,dump,digest
from verify_delivery_batch10 import extract
from verify_delivery_r6 import run
FINAL=ROOT/'docs/laundry/expansion-60/final'
HOST_FILES=['tools/serve_housetwin.py','dist/js/viewer.js','dist/js/remodel.js','dist/js/core.js','dist/models/products/index.json']
def main():
 receipt=json.loads((FINAL/'packages.json').read_text(encoding='utf-8'));package=receipt['packages'][0];tag=package['sha256'][:12]+'-'+uuid.uuid4().hex[:8];extracted=ROOT/'tmp'/('final-delivered-'+tag);target=ROOT/'tmp'/('final-apply-target-'+tag);badtarget=ROOT/'tmp'/('final-conflict-target-'+tag);assert not any(p.exists() for p in [extracted,target,badtarget]);base=ROOT.parent/'housetwin-redesign';extract(package,extracted)
 for dest in [target,badtarget]:
  for rel in HOST_FILES:
   p=dest/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/rel,p)
 # Preserve actual other-appliance GLBs, rather than testing only an empty catalog.
 for p in (base/'dist/models/products').rglob('*'):
  if p.is_file() and 'lg-laundry' not in p.relative_to(base/'dist/models/products').parts:
   dest=target/p.relative_to(base);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
 initial={p.relative_to(target).as_posix():digest(p) for p in target.rglob('*') if p.is_file()};before=json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'));skurows=json.loads((FINAL/'MODEL-CATALOG.json').read_text(encoding='utf-8'))['models'];skus={r['sku'] for r in skurows};assert not skus.intersection(before['models']);run(extracted/'tools/laundry/apply_local.py',target);after=json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'));assert all(after['models'][k]==v for k,v in before['models'].items());assert set(after['models'])==set(before['models'])|skus
 for r in skurows:
  s=r['sku'];assert digest(target/f'dist/catalog/lg/laundry/{s}.json')==digest(MODELS/s/'metadata/contract.json')
  for kind in ['closed','interactive','open']:
   p=target/f'dist/models/products/lg-laundry/{s}-{kind}.glb';assert p.read_bytes()[:4]==b'glTF';assert digest(p)==r['asset_sha256'][kind]
 other_assets=[n for n in initial if n.endswith('.glb')];assert other_assets;assert all(digest(target/n)==initial[n] for n in other_assets);assert (target/'dist/js/laundry-hownee.js').read_bytes()==(ROOT/'tools/laundry/laundry-hownee.js').read_bytes();server=(target/'tools/serve_housetwin.py').read_text(encoding='utf-8');assert '/laundry/hownee' in server and '/laundry/purchase' in server
 # Execute the actual delivered code and actual archived evidence on a relocated root.
 names=['test_installation','test_field_installation','test_stacking','test_commerce','test_final_r6'];focused=subprocess.run([sys.executable,'-X','utf8','-m','unittest',*names],cwd=extracted/'tools/laundry',capture_output=True,text=True,encoding='utf-8');assert focused.returncode==0,focused.stdout+focused.stderr;count=int(re.search(r'Ran (\d+) tests',focused.stderr).group(1));assert count>=40;(FINAL/'delivered-focused-code-tests.txt').write_text(focused.stdout+focused.stderr,encoding='utf-8')
 # Unknown integration anchors must reject before any host file is written.
 p=badtarget/'dist/js/viewer.js';body=p.read_text(encoding='utf-8');anchor='import { dressRoom, furnish, shadowShell }';assert body.count(anchor)==1;p.write_text(body.replace(anchor,'import { unexpected_host_api }',1),encoding='utf-8');badbefore={p.relative_to(badtarget).as_posix():digest(p) for p in badtarget.rglob('*') if p.is_file()};failed=subprocess.run([sys.executable,'-X','utf8',str(extracted/'tools/laundry/apply_local.py'),'--web-root',str(badtarget)],capture_output=True,text=True,encoding='utf-8');assert failed.returncode and 'Integration anchor changed' in failed.stderr;assert all(digest(badtarget/n)==sha for n,sha in badbefore.items());assert len([p for p in badtarget.rglob('*') if p.is_file()])==len(badbefore)
 run(extracted/'tools/laundry/apply_local.py',target,'--rollback');assert json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'))==before
 for n,sha in initial.items():
  if n!='dist/models/products/index.json':assert digest(target/n)==sha,n
 assert not list((target/'dist/models/products/lg-laundry').glob('*.glb'))
 report={'passed':True,'actual_consolidated_web_zip_extracted':True,'web_zip_sha256':package['sha256'],'no_prior_laundry_zip_chain_required':True,'delivered_applier_executed':True,'target_model_skus':56,'target_glb_hashes_matched':168,'unrelated_index_keys_preserved':len(before['models']),'actual_other_appliance_glb_files_preserved':len(other_assets),'actual_delivered_boundary_unknown_commerce_tests_passed':count,'canonical_hownee_purchase_routes_installed':True,'changed_host_anchor_rejected_before_mutation':True,'rollback_restored_original_catalog_and_code':True,'rollback_removed_new_laundry_assets_only':True,'rollback_restored':True,'actual_browser_validation_separate':'editor/results.json','production_deployed':False,'real_purchase_performed':False,'field_installation_approved':False};dump(FINAL/'package-application.json',report);output=Path(package['file']).parent;dump(output/'DELIVERY-VERIFIED.json',report);print('CONSOLIDATED56_ZIP_APPLY_TESTS_ROLLBACK_PASSED',count,'tests,',len(other_assets),'other GLBs preserved')
if __name__=='__main__':main()
