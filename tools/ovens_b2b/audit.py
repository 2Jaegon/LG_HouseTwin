from common import *
def main():
 baseline=json.loads((D/'preserved-baseline.json').read_text('utf8'));bad=[p for p,h in baseline['files'].items() if sha(R/p)!=h];assert not bad,bad
 browser=json.loads((D/'web-qa/browser-results.json').read_text('utf8'));assert len(browser['records'])==5 and not browser['errors'] and not browser['failed']
 assert {r['sku'] for r in browser['records']}==set(ORDER+['MLJ39HW','MZ941CLCAT','MZ3217BGS'])
 drawer=json.loads((D/'web-qa/drawer-browser-results.json').read_text('utf8'));assert drawer['passed'] and len(drawer['records'])==2 and not drawer['errors']
 planner=json.loads((D/'web-qa/planner-browser-results.json').read_text('utf8'));assert planner['passed'] and len(planner['records'])==4 and not planner['errors'] and not planner['failed'];assert planner['mobile_viewport']['hownee_question_answer_tested']
 assert json.loads((D/'step-reopen-tests.json').read_text('utf8'))['passed'];assert json.loads((D/'installation-tests.json').read_text('utf8'))['passed']
 glb=json.loads((D/'glb-tests.json').read_text('utf8'));assert glb['passed'];visual=json.loads((D/'visual-review.json').read_text('utf8'));rows=[]
 for sku in ORDER:
  folder=M/sku;m=json.loads((folder/'metadata/contract.json').read_text('utf8'));qa=json.loads((folder/'qa/finalize.json').read_text('utf8'));g=m['geometry_group'];native=json.loads((M/'groups'/g/'qa/fusion.json').read_text('utf8'));assert native['reopened']
  assert qa['blend_reopened'] and qa['native_source_sha256']==sha(folder/'source'/(sku+'.blend')) and qa['web_glb_sha256']==sha(folder/'web'/(sku+'.glb'))
  web=next(r for r in browser['records'] if r['sku']==sku);assert web['exact_source_glb_sha256']==qa['web_glb_sha256']
  review=next(r for r in visual['records'] if r['sku']==sku);assert review['glb_sha256']==qa['web_glb_sha256'] and review['blend_sha256']==qa['native_source_sha256']
  for key in ['official_pivot_mm','official_max_deg','official_axis_translation_mm','official_front_projection_mm']:assert m['door'][key]['value'] is None
  assert m['warmer']['official_travel_mm']['value'] is None and m['installation']['physical_depth_conflict']
  m['qa'].update(editor_pass=True,installation_complete_pass=False,physical_motion_pass=False);dump(folder/'metadata/contract.json',m)
  rows.append({'sku':sku,'passed':True,'f3d_reopened':True,'step_reopened':True,'blend_reopened':True,'editor_and_drawer_ui_tested':True,'glb_sha256':qa['web_glb_sha256'],'source_sha256':qa['native_source_sha256']})
 preservation=json.loads((R/'integration/ovens-b2b/preservation.json').read_text('utf8'));assert preservation['passed'] and not preservation['base_files_modified'] and preservation['non_target_index_keys_preserved']
 dump(D/'final-audit.json',{'passed':True,'selected_new_skus':2,'existing_skus_remodeled':0,'existing_model_files_preserved':len(baseline['files']),'integrated_catalog_skus':22,'new_f3d':2,'new_step':2,'new_blend':2,'new_glb':2,'current_editor_ui_cases':5,'new_drawer_ui_cases':2,'new_recommendation_ui_cases':4,'official_mechanism_numeric_confirmed':0,'depth_conflicts_held':2,'physical_installation_confirmed':0,'records':rows})
 dump(D/'progress.json',{'branch':'oven/b2b-20261204','stage':'modeling_and_ui_qa_complete','selected':ORDER,'existing_skus_remodeled':0,'official_mechanism_confirmed':0,'remaining':'PDF layout and ZIP extraction verification','output':'output/lg-ovens-b2b-20261204'})
 print('B2B_FINAL_AUDIT_PASSED',len(rows))
if __name__=='__main__':main()
