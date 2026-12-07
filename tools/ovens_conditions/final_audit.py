from common import *
import subprocess
def main():
 rules=read(M/'shared/installation-conditions-v2.json');assert len(rules['models'])==22 and len(read(M/'shared/combination-registry-v1.json')['pairs'])==0
 baseline=read(R/'docs/ovens-installation/geometry-baseline.json');assert len(baseline)==66 and all(sha(R/n)==h for n,h in baseline.items())
 tests=read(D/'condition-tests.json');space=read(D/'space-tests.json');planner=read(D/'planner-tests.json');service=read(D/'service-tests.json');ui=read(D/'web-qa/condition-browser-results.json');guides=read(D/'web-qa/guide-browser-results.json')
 assert tests['passed'] and len(tests['cases'])==15 and space['passed'] and planner['passed'] and len(planner['scope_records'])==44 and service['passed'];assert ui['passed'] and len(ui['records'])==6 and not ui['errors'] and not ui['failed'];assert guides['passed'] and guides['installation_profiles']==30 and not guides['errors'] and not guides['failed']
 for p in (R/'tools/ovens').glob('*.py'):compile(p.read_text('utf8'),str(p),'exec')
 for p in (R/'tools/ovens').glob('oven-*.js'):subprocess.run(['node','--check',str(p)],check=True,capture_output=True)
 for sku in rules['models']:
  m=read(M/sku/'metadata/contract.json');assert not m['qa']['installation_complete_pass'];assert all(m['door'][k]['value'] is None for k in ['official_max_deg','official_pivot_mm','official_axis_translation_mm','official_front_projection_mm'])
 paths=[p for p in (R/'tools/ovens').glob('*') if p.is_file() and p.suffix in ['.py','.js']]+list((M/'shared').glob('*conditions*.json'))+[M/'shared/combination-registry-v1.json']
 dump(D/'final-audit.json',{'passed':True,'date':'2026-12-04','models':22,'installation_profiles':30,'geometry66_unchanged':True,'condition_case_groups':15,'backend_scope_cases':44,'actual_ui_case_groups':6,'actual_ui_profiles':30,'official_mechanism_fields_confirmed':0,'registered_exact_cooktop_pairs':0,'real_site_approvals':0,'appearance_accuracy_revalidated':False,'code_tests_are_site_approval':False,'runtime_file_sha256':{p.relative_to(R).as_posix():sha(p) for p in paths},'non_oven_files_changed':False})
 print('OVEN_EXTENDED_FINAL_AUDIT_PASSED')
if __name__=='__main__':main()
