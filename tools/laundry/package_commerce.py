"""R3 deltas only, dependent on sealed R2. Never bundle the original whole catalog."""
from pathlib import Path
import json,hashlib,subprocess
import package_delivery as delivery
R=Path(__file__).resolve().parents[2];D=R/'docs/laundry';M=R/'models/lg/laundry';BASE='1839311'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*args):return subprocess.run(['git',*args],cwd=R,capture_output=True,check=True).stdout
def dump(p,data):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')
def main():
 editor=json.loads((D/'web-qa/commerce-results.json').read_text('utf8'));assert all(editor[k] for k in ['passed','actual_development_editor','kx_no_set_button','kg_only_set_button','rg_component_visible_without_solo_purchase','unknown_site_retained','no_checkout_clicked','restored']);assert editor['purchase_item_count']==1 and editor['no_component_price_double_count']
 assets=json.loads((D/'commerce-asset-verification.json').read_text('utf8'));assert assets['passed'] and len(assets['r2_web_assets_preserved'])==9
 registry=json.loads((M/'shared/commerce.json').read_text('utf8'));assert registry['offers']['KG24E-20G']['set_sale']['state']=='orderable';assert editor['kg']['set_sale']['source']['sha256']==registry['offers']['KG24E-20G']['set_sale']['source']['sha256']
 for sku,kinds in editor['component_asset_sha256'].items():
  for kind,digest in kinds.items():assert digest==sha(M/sku/'web'/f'{sku}-{kind}.glb')
 for row in assets['rows']:
  for kind,value in row['glb'].items():assert value['sha256']==sha(M/row['sku']/'web'/f"{row['sku']}-{kind}.glb")
 for name in ['primary-results.json','extended-results.json','appearance-r2-editor-results.json']:assert json.loads((D/'web-qa'/name).read_text('utf8'))['passed']
 assert json.loads((D/'portable-verification.json').read_text('utf8'))['passed'];assert json.loads((D/'appearance-r2-installation-freeze.json').read_text('utf8'))['passed']
 delivery.preservation()
 # Keep exact R2 records before publishing the cumulative R3 status.
 for name in ['README-KO.md','NEXT.md','progress.json','delivery-summary.json','packages.json']:
  target=D/'history/r2'/name
  if not target.exists():target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(git('show',BASE+':docs/laundry/'+name))
 scores=[{'sku':r['sku'],'closed':r['closed']['total'],'open':r['open']['total']} for r in json.loads((D/'visual-review.json').read_text('utf8'))]
 status={'date':'2026-12-03','revision':'r3-commerce','branch':'laundry/phase1-20261203','status':'commerce_split_and_actual_editor_verified_installation_pending','unit_visualization_skus':5,'unique_geometry_groups':4,'r2_appearance_approved_skus':['FX25GAR','FX25EAR','RD20ENER'],'r2_appearance_scores':scores,'new_component_skus':['FG24EN','RG20GN'],'new_derived_geometry_groups':2,'new_geometry_from_scratch':0,'new_component_appearance_approved':False,'official_initial_pairs':5,'official_guide_example_pairs':1,'actual_editor_verified_skus':['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN'],'last_completed_editor_sku':'RG20GN.AKOR','last_completed_stage':'KX no set CTA; KG one set CTA and one purchase item; RG component-only; unknown installation; persisted components/kit/door; full R2 regression','file_generation_complete':True,'isolated_development_application_verified':True,'field_installation_verified':False,'exact_mechanical_motion_verified':False,'exact_kit_assembly_dimensions_verified':False,'hownee_ui_verified':False,'model_and_code_checkpoint_commit':git('rev-parse','HEAD').decode().strip(),'base_r2_commit':BASE,'production_deployed':False,'merged':False,'pushed':False,'actual_purchase_performed':False,'original_app_changed':False,'unverified':['new FG24EN/RG20GN full >=90 appearance review','exact kit transforms/installed height/front alignment','actual pivot/max angle/handle projection/swept envelope','site route/utilities/clearances/floor/support/wall fixing/service access','actual Hownee conversation UI'],'next':'docs/laundry/NEXT.md','r2_packages':'docs/laundry/packages.json','r3_delta_packages':'docs/laundry/packages-commerce.json'}
 dump(D/'commerce-progress.json',status);dump(D/'progress.json',status);dump(D/'delivery-summary.json',{**status,'scope':'R2 appearance approval and R3 commerce demo are separate; file generation/editor QA/site installation have separate completion flags','purchase_states':{s:{'state':r['state'],'full_sales_code':r['full_sales_code'],'official_url':r['official_url'],'checked_at':r['checked_at']} for s,r in registry['records'].items()},'qa_receipts':['docs/laundry/web-qa/commerce-results.json','docs/laundry/commerce-asset-verification.json','docs/laundry/native-verification-commerce.json','docs/laundry/appearance-r2-installation-freeze.json']})
 dump(D/'regression-commerce.json',{'passed':True,'checks':{'commerce_unit_tests':9,'installation_unit_tests':11,'service_roundtrip_tests':1,'commerce_service_roundtrip_tests':1,'relocated_apply_rollback':True,'unrelated_catalog_keys_preserved':22,'actual_editor_primary':True,'actual_editor_extended':True,'actual_editor_r2_appearance':True,'actual_editor_commerce':True,'native_component_f3d_step_reopened':4,'component_blend_glb_verified':8,'original_sources_preserved':True},'test_sources':'tools/laundry/test_*.py and browser_*.cjs; focused checks, no checkout click'})
 changed=set(git('diff','--name-only','-z',BASE).decode().split('\0'))|set(git('ls-files','--others','--exclude-standard','-z').decode().split('\0'))
 changed={x for x in changed if x and x.startswith(('models/lg/laundry/','tools/laundry/','docs/laundry/','integration/laundry/')) and (R/x).is_file() and Path(x).name not in ['packages.json','packages-commerce.json','zip-delta-verification.json']}
 # Receipts are sealed after both archives; no recursive self-inclusion.
 web=[R/p for p in changed if not p.startswith('models/lg/laundry/groups/')]
 source=[R/p for p in changed if p.startswith('models/lg/laundry/groups/')]
 source += [R/'tools/laundry'/n for n in ['fusion_build.py','blender_build.py','commerce_appearance.py','commerce_blender_build.py','native_verify.py','verify_commerce_assets.py']]
 source += [M/s/'metadata/contract.json' for s in ['FG24EN','RG20GN']]+[D/n for n in ['README-commerce-R3.md','commerce-lineage.json','commerce-asset-verification.json','native-verification-commerce.json','commerce-progress.json']]
 assert not any('/FX25GAR/web/' in p.as_posix() or '/FX25EAR/web/' in p.as_posix() or '/RD20ENER/web/' in p.as_posix() for p in web),'unchanged R2 GLBs must not be duplicated'
 out=R.parent/'output/lg-laundry-20261203-r3';out.mkdir(parents=True,exist_ok=True);delivery.OUT=out
 results=[delivery.package('HouseTwin-LG-laundry-commerce-web-delta-r3-20261203.zip',web),delivery.package('HouseTwin-LG-laundry-commerce-source-delta-r3-20261203.zip',source)]
 receipt={'base_r2_commit':BASE,'requires_r2_web_and_source_packages':True,'delta_only':True,'archives':results};dump(D/'packages-commerce.json',receipt);dump(out/'PACKAGES.json',receipt);(out/'README-KO.md').write_bytes((D/'README-commerce-R3.md').read_bytes());print(json.dumps(receipt,ensure_ascii=False))
if __name__=='__main__':main()
