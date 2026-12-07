from common import *
import subprocess
def main():
 guide=read(D/'guide-audit.json');geometry=read(D/'geometry-baseline.json');assert len(geometry)==66 and all(sha(R/p)==h for p,h in geometry.items())
 profiles=0;rows=[]
 for p in sorted(M.glob('*/metadata/contract.json')):
  m=read(p);assert m['qa']['installation_rules_connected'] and not m['qa']['installation_complete_pass'];assert m['installation']['space_profile_revision']==1
  for k in ['official_max_deg','official_pivot_mm','official_axis_translation_mm','official_front_projection_mm']:assert m['door'][k]['value'] is None
  if m.get('warmer'):assert m['warmer']['official_travel_mm']['value'] is None
  ps=m['installation']['space_profiles'];profiles+=len(ps)
  if m['installation']['type']=='builtin':assert all(g['per_side_official_mm']=={'left':None,'right':None} for g in ps)
  rows.append({'sku':m['sku'],'profiles':len(ps),'official_mechanism_fields_null':True,'installation_complete':False,'contract_sha256':sha(p)})
 assert len(rows)==22 and profiles==30
 ui=read(D/'web-qa/guide-browser-results.json');boundary=read(D/'web-qa/boundary-browser-results.json');space=read(D/'space-tests.json');planner=read(D/'planner-tests.json');service=read(D/'service-tests.json')
 assert ui['passed'] and ui['exact_skus']==22 and ui['installation_profiles']==30 and not ui['errors'] and not ui['failed']
 assert boundary['passed'] and len(boundary['records'])==8 and not boundary['errors'] and not boundary['failed']
 assert space['passed'] and space['profile_cases']==30 and planner['passed'] and len(planner['scope_records'])==44 and service['passed']
 for p in (R/'tools/ovens').glob('*.py'):compile(p.read_text('utf8'),str(p),'exec')
 for p in [R/'tools/ovens/oven-controls.js',R/'tools/ovens/oven-planner.js']:subprocess.run(['node','--check',str(p)],check=True,capture_output=True)
 files=[R/'tools/ovens'/n for n in ['installation.py','space.py','service.py','planner.py','serve.py','oven-controls.js','oven-planner.js']]
 dump(D/'final-audit.json',{'passed':True,'date':'2026-12-04','exact_skus':22,'guide_profiles':30,'geometry_files_unchanged':66,'official_mechanism_fields_verified':0,'real_installations_certified':0,'actual_ui_profiles_passed':30,'actual_ui_boundary_cases':8,'backend_scope_cases':44,'records':rows,'runtime_file_sha256':{p.relative_to(R).as_posix():sha(p) for p in files},'test_receipt_sha256':{p.relative_to(D).as_posix():sha(p) for p in [D/'web-qa/guide-browser-results.json',D/'web-qa/boundary-browser-results.json',D/'space-tests.json',D/'planner-tests.json',D/'service-tests.json']}})
 print('INSTALLATION_FINAL_AUDIT_PASSED 22 30 GEOMETRY66')
if __name__=='__main__':main()
