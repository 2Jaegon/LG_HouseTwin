"""Seal only the approved installation delta; leave R2/R3 archives untouched."""
from pathlib import Path
import json,subprocess
import package_delivery as delivery
R=Path(__file__).resolve().parents[2];D=R/'docs/laundry';Q=D/'installation-r4';BASE='05515f9bc6b10fd7687ad8c9b66821285520cf40'
def git(*args):return subprocess.run(['git',*args],cwd=R,capture_output=True,check=True).stdout
def dump(p,obj):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n','utf8')
def main():
 assert json.loads((Q/'preservation-verification.json').read_text('utf8'))['passed']
 editor=json.loads((Q/'web-qa/results.json').read_text('utf8'));assert editor['passed'] and all(editor['checks'].values()) and not editor['actual_field_approval']
 regression=json.loads((Q/'regression.json').read_text('utf8'));assert regression['passed'] and regression['code_test_count']==52
 assert json.loads((D/'portable-verification.json').read_text('utf8'))['passed']
 for name in ['progress.json','delivery-summary.json','NEXT.md']:
  target=D/'history/r3'/name
  if not target.exists():target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(git('show',BASE+':docs/laundry/'+name))
 prior=json.loads(git('show',BASE+':docs/laundry/progress.json'))
 status={**prior,'date':'2026-12-04','revision':'installation-r4','status':'installation_code_and_isolated_editor_verified_field_pending','new_unit_skus':0,'new_geometry_groups':0,'new_glbs':0,'manual_profiles_verified':['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN'],'actual_editor_current_revision_skus':['FX25GAR','RD20ENER'],'last_completed_editor_sku':'RD20ENER.AKOR','last_completed_stage':'R4 four result groups, provenance/work input, actual routes, movement invalidation, older project read, dual doors, persistence, layout transitions and GLB preservation','code_test_count':52,'field_installation_verified':False,'new_appearance_accuracy_reviewed':False,'wash_tower_exact_sku_registered':False,'wash_tower_scope':'one-body type logic and unknown SKU tests only','file_generation_complete':True,'isolated_development_application_verified':True,'hownee_adapter_result_verified':True,'hownee_ui_verified':False,'sales_researched_in_r4':False,'sales_registry_last_checked':'2026-12-03','commerce_ctas_expire_on_other_korea_date':True,'model_and_code_checkpoint_commit':git('rev-parse','HEAD').decode().strip(),'next':'docs/laundry/NEXT.md','r4_delta_package_receipt':'docs/laundry/installation-r4/packages.json','unverified':['manufacturer total hose extension limits','exact kit transform/installed height/front alignment','actual mechanical pivots/full swept envelope','real site electrical/floor support/hidden pipes/wall fixing/access/assembly workspace','exact WashTower SKU profile and actual editor model','FG24EN/RG20GN >=90 appearance review','actual Hownee conversation UI','fresh official shop status before purchase demonstration']}
 dump(Q/'progress.json',status);dump(D/'progress.json',status);dump(D/'delivery-summary.json',{**status,'scope':'code delivery, actual editor QA, historical appearance review and real site installation approval are separate','source_review':'docs/laundry/installation-r4/source-review.json','qa_receipts':['docs/laundry/installation-r4/regression.json','docs/laundry/installation-r4/web-qa/results.json','docs/laundry/installation-r4/preservation-verification.json']})
 changed=set(git('diff','--name-only','-z',BASE).decode().split('\0'))|set(git('ls-files','--others','--exclude-standard','-z').decode().split('\0'))
 excluded={'packages.json','zip-verification.json'}
 files=[]
 for rel in changed:
  p=R/rel
  if not rel or not p.is_file() or not rel.startswith(('models/lg/laundry/','tools/laundry/','docs/laundry/','integration/laundry/')):continue
  if '/applications/' in rel or '/groups/' in rel or p.name in excluded or p.suffix.lower() in ['.pdf','.html','.glb','.f3d','.step','.blend','.blend1','.pyc'] or '__pycache__' in p.parts:continue
  files.append(p)
 protected=json.loads((Q/'preservation-baseline.json').read_text('utf8'))['files'];assert not any(p.relative_to(R).as_posix() in protected for p in files)
 out=R.parent/'output/lg-laundry-installation-r4-20261204';out.mkdir(parents=True,exist_ok=True);delivery.OUT=out
 archive=delivery.package('HouseTwin-LG-laundry-installation-web-delta-r4-20261204.zip',files)
 receipt={'revision':'installation-r4','base_commit':BASE,'requires_r2_web_then_r3_web':True,'delta_only':True,'new_editable_source_archive_required':False,'original_r2_r3_archives_overwritten':False,'archives':[archive]};dump(Q/'packages.json',receipt);dump(out/'PACKAGES.json',receipt);(out/'README-KO.md').write_bytes((Q/'README-KO.md').read_bytes());print(json.dumps(receipt,ensure_ascii=False))
if __name__=='__main__':main()
