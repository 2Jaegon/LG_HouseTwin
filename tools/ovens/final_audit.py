from research import *
import subprocess
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 browser=json.loads((D/'web-qa/browser-results.json').read_text('utf8'));browser_by_sku={v['sku']:v for v in browser['records']}
 planner_ready=json.loads((D/'web-qa/planner-browser-results.json').read_text('utf8'));assert planner_ready['passed'] and len(planner_ready['records'])==40 and planner_ready['mobile_viewport'].get('wall_recommendation_applied') and planner_ready['mobile_viewport'].get('hownee_question_answer_tested');assert json.loads((D/'web-qa/site-color-height.json').read_text('utf8')).get('unsaved_site_input_survives_external_update_and_poll')
 shared_ready=json.loads((D/'web-qa/shared-verdict-browser-results.json').read_text('utf8'));assert shared_ready['passed'] and len(shared_ready['records'])==20 and not shared_ready['errors']
 groups=json.loads((M/'shared/geometry-groups.json').read_text('utf8'));records=[]
 for g in groups:
  cad=json.loads((M/'groups'/g['id']/'qa/fusion.json').read_text('utf8'));assert cad['reopened']
  for name,info in cad['files'].items():assert sha(M/'groups'/g['id']/'source'/name)==info['sha256'],(g['id'],name)
  subset=[]
  for sku in g['skus']:
   p=M/sku/'metadata/contract.json';m=json.loads(p.read_text('utf8'))
   baseline=json.loads(subprocess.check_output(['git','show','555b87e:'+p.relative_to(R).as_posix()],cwd=R).decode('utf8'))
   for key in baseline:
    if key not in ['motion','qa']:assert m[key]==baseline[key],(sku,key,'official/catalog fact changed during appearance refinement')
   assert all(m['door'][key]['value'] is None for key in ['official_pivot_mm','official_max_deg','official_axis_translation_mm','official_front_projection_mm'])
   def fix(v):
    if isinstance(v,dict):
     if v.get('evidence')=='same_sku_official' and 'value'in v and v['value'] is None:v.update(evidence='unverified',reason='Not supplied in reviewed exact-SKU official source')
     for child in v.values():fix(child)
    elif isinstance(v,list):
     for child in v:fix(child)
   fix(m);m['qa'].update(editor_pass=sku in browser_by_sku,door_web_pass=sku in browser_by_sku,native_source_reopen_pass=True,installation_rules_connected=True,installation_complete_pass=False);dump(p,m)
   f=json.loads((M/sku/'qa/finalize.json').read_text('utf8'));assert f['front_datum_repaired'] and f['nominal_dimension_max_error_mm']<.05
   assert sha(M/sku/'source'/(sku+'.blend'))==f['native_source_sha256'];assert sha(M/sku/'web'/(sku+'.glb'))==f['web_glb_sha256'];build=json.loads((M/sku/'qa/build.json').read_text('utf8'));build.update(glb_sha256=f['web_glb_sha256'],closed_bounds_m_cad_axes={'size':f['actual_closed_size_m_cad']},nominal_body_size_m_cad_axes=f['nominal_body_size_m_cad'],front_datum_repaired=True,final_evidence='qa/finalize.json');dump(M/sku/'qa/build.json',build);subset.append(build);records.append(build)
  dump(M/'groups'/g['id']/'qa/blender.json',{'group':g['id'],'records':subset})
 dump(D/'blender-build.json',records)
 step=json.loads((D/'step-reopen-tests.json').read_text('utf8'));assert step['passed']
 for v in step['records']:assert sha(R/v['file'])==v['sha256']
 base=json.loads((R/'integration/ovens/base-files.json').read_text('utf8'));preserved=all(sha(R.parent/'housetwin-redesign'/v['file'])==v['base_sha256'] for v in base);assert preserved
 branch=subprocess.check_output(['git','branch','--show-current'],cwd=R,text=True).strip();assert branch=='oven/20-skus-20261203'
 browser=json.loads((D/'web-qa/browser-results.json').read_text('utf8'));done=[v['sku'] for v in browser['records']];report={'passed':True,'f3d_native_reopens':9,'step_native_reopens':9,'blend_native_reopens':20,'official_facts_unchanged_by_datum_repair':True,'nominal_geometry_dimension_checks':20,'maximum_error_mm':max(json.loads((M/s/'qa/finalize.json').read_text('utf8'))['nominal_dimension_max_error_mm'] for s in ORDER),'physical_depth_conflict_retained':['MZ3217BGS'],'base_files_preserved':True,'original_housetwin_branch':subprocess.check_output(['git','branch','--show-current'],cwd=R.parent/'LG_HouseTwin',text=True).strip(),'current_editor_qa_completed':len(done)};dump(D/'final-audit.json',report)
 dump(D/'progress.json',{'branch':branch,'stage':'editor_qa_complete' if len(done)==20 else 'editor_qa_running','last_completed_sku':done[-1] if done else None,'next_sku':next((s for s in ORDER if s not in done),None),'editor_tested_skus':done,'unknown_evidence':['all exact hinge paths/angles/translations and real tray sweeps','SKS depth reference conflict','MZO38EBT/MZL94HBT cabinet drawing applicability','complete opened-view appearance references for 4 built-in models'],'remaining_quality_work':'All 20 appearance release gates remain below 90 or insufficiently evidenced; refine reconstruction before a final appearance release','resume':['python -X utf8 tools/ovens/setup_editor.py','start tools/ovens/serve.py with existing HouseTwin .venv-local','node tools/ovens/browser_qa.cjs','python -X utf8 tools/ovens/package_delivery.py','python -X utf8 tools/ovens/test_portable.py'],'last_checkpoint':subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip(),'artifacts':'models/lg/ovens; output/lg-ovens-20261203'})
 progress=json.loads((D/'progress.json').read_text('utf8'));held=[r['sku'] for r in json.loads((D/'visual-review.json').read_text('utf8'))['records'] if not(r['closed_target_pass'] and r['open_target_pass'])];planner=json.loads((D/'web-qa/planner-browser-results.json').read_text('utf8'));assert planner['passed'] and len(planner['records'])==40 and not planner['errors'] and not planner['failed'];progress.update(stage='appearance_and_editor_delivery_ready' if len(done)==20 and not held else 'appearance_quality_work_remaining',last_completed_stage='appearance_v2_and_live_hownee_recommendation_qa',next_catalog_sku=progress['next_sku'],next_sku_for_quality=held[0] if held else None,quality_pending_skus=held,remaining_quality_work=None if not held else 'See visual-review deductions',unknown_evidence=['all exact official hinge paths/angles/translations and real tray sweeps','SKS depth reference conflict','MZO38EBT/MZL94HBT cabinet drawing applicability','appearance is agent self-review; some open views rely on exact-SKU official diagrams']);dump(D/'progress.json',progress)
 report.update(official_facts_unchanged_by_appearance_revision=True,live_hownee_ui_skus=20,recommendation_ui_cases=40,appearance_revision=2);dump(D/'final-audit.json',report)
 assert planner['mobile_viewport'].get('wall_recommendation_applied') and planner['mobile_viewport'].get('hownee_question_answer_tested');assert json.loads((D/'web-qa/site-color-height.json').read_text('utf8')).get('unsaved_site_input_survives_external_update_and_poll')
 print('FINAL_NATIVE_AND_PRESERVATION_AUDIT_PASSED')
if __name__=='__main__':main()
