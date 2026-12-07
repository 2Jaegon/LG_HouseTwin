"""R5 UI delta, preserving sealed R2/R3/R4 deliveries and all appliance assets."""
from pathlib import Path
import json,subprocess
import package_delivery as delivery
R=Path(__file__).resolve().parents[2];D=R/'docs/laundry';Q=D/'stacking-r5';BASE='9e93cd3'
def git(*args):return subprocess.run(['git',*args],cwd=R,capture_output=True,check=True).stdout
def dump(path,obj):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n','utf8')
def main():
 qa=json.loads((Q/'web-qa/results.json').read_text('utf8'));assert qa['passed'] and all(qa['checks'].values())
 assert json.loads((Q/'preservation.json').read_text('utf8'))['passed'];assert json.loads((Q/'regression.json').read_text('utf8'))['code_test_count']==60
 for name in ['progress.json','delivery-summary.json','NEXT.md']:
  p=D/'history/r4'/name
  if not p.exists():p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(git('show',BASE+':docs/laundry/'+name))
 prior=json.loads(git('show',BASE+':docs/laundry/progress.json'))
 status={**prior,'date':'2026-12-04','revision':'stacking-r5','status':'pair_specific_stacking_ui_and_preview_verified_field_pending','last_completed_stage':'R5 catalog badges; pair-specific allowed/blocked/unknown card; one-click known kit and dryer upper placement; site/sales separation; persistence and cross-pair blocking','model_and_code_checkpoint_commit':git('rev-parse','HEAD').decode().strip(),'code_test_count':60,'new_unit_skus':0,'new_geometry_groups':0,'new_glbs':0,'actual_editor_current_revision_skus':['FX25GAR','FX25EAR','RD20ENER','RG20GN'],'actual_editor_rg20gn_scope':'existing component used only for unknown cross-pair selection and rejection; no new solo purchase or appearance approval','last_completed_editor_sku':'RD20ENER.AKOR','field_installation_verified':False,'new_appearance_accuracy_reviewed':False,'r5_delta_package_receipt':'docs/laundry/stacking-r5/packages.json','unconfirmed_new_stacking_blocked':True,'next':'docs/laundry/NEXT.md'}
 dump(Q/'progress.json',status);dump(D/'progress.json',status);dump(D/'delivery-summary.json',{**status,'qa_receipts':['docs/laundry/stacking-r5/web-qa/results.json','docs/laundry/stacking-r5/preservation.json','docs/laundry/stacking-r5/regression.json'],'scope':'web behavior and code tested; no new field installation or appearance approval'})
 files=set(git('diff','--name-only','-z',BASE).decode().split('\0'))|set(git('ls-files','--others','--exclude-standard','-z').decode().split('\0'))
 included=[]
 for rel in files:
  p=R/rel
  if not rel or not p.is_file() or not rel.startswith(('models/lg/laundry/','tools/laundry/','docs/laundry/','integration/laundry/')):continue
  if '/applications/' in rel or '/groups/' in rel or p.name in ['packages.json','zip-verification.json'] or p.suffix.lower() in ['.html','.pdf','.glb','.blend','.f3d','.step','.pyc'] or '__pycache__' in p.parts:continue
  included.append(p)
 protected=json.loads((D/'installation-r4/preservation-baseline.json').read_text('utf8'))['files'];assert not any(p.relative_to(R).as_posix() in protected for p in included)
 out=R.parent/'output/lg-laundry-stacking-r5-20261204';out.mkdir(parents=True,exist_ok=True);delivery.OUT=out
 archive=delivery.package('HouseTwin-LG-laundry-stacking-web-delta-r5-20261204.zip',included);receipt={'revision':'stacking-r5','base_commit':BASE,'requires_r2_r3_r4_web_packages':True,'delta_only':True,'glb_and_native_sources_unchanged':True,'archives':[archive]};dump(Q/'packages.json',receipt);dump(out/'PACKAGES.json',receipt);(out/'README-KO.md').write_bytes((Q/'README-KO.md').read_bytes());print(json.dumps(receipt,ensure_ascii=False))
if __name__=='__main__':main()
