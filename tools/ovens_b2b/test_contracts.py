from common import *
sys.path.insert(0,str(R/'tools/ovens'))
from installation import evaluate
import copy
def main():
 rows=[]
 sample=lambda v:{'samples':[{'value':v,'source':'measured','datum':'selected drawing clear aperture'}],'coverage_complete':True}
 for sku in ORDER:
  m=json.loads((M/sku/'metadata/contract.json').read_text('utf8'))
  for key in ['official_pivot_mm','official_max_deg','official_axis_translation_mm','official_front_projection_mm']:assert m['door'][key]['value'] is None
  assert m['warmer']['official_travel_mm']['value'] is None
  site={'configuration':'oven_with_warming_drawer','location':'tall_cabinet_middle','installation_drawing':'warmer-manual:upper:p14','opening.width':sample(562),'opening.height':sample(589),'opening.depth':sample(550),'cabinet.air_path_width':{'value':45,'source':'measured','datum':'upper rear air circulation path'}}
  def checks(s):return {v['id']:v for v in evaluate(m,s)['checks']}
  c=checks(site)
  for axis in ['width','height','depth']:assert c['opening.'+axis]['status']=='fit'
  assert c['depth.reference']['status']==c['door.physical_sweep']['status']==c['warmer.physical_sweep']['status']=='unknown'
  assert evaluate(m,site)['verdict']=='unknown'
  for axis,v in [('width',561.9),('width',566.1),('height',588.9),('height',593.1),('depth',549.9)]:
   changed=copy.deepcopy(site);changed['opening.'+axis]=sample(v);assert checks(changed)['opening.'+axis]['status']=='no_fit'
  changed=copy.deepcopy(site);changed['opening.width']['coverage_complete']=False;assert checks(changed)['opening.width']['status']=='unknown'
  changed=copy.deepcopy(site);changed['configuration']='oven_only';assert checks(changed)['configuration']['status']=='no_fit'
  changed=copy.deepcopy(site);changed['installation_drawing']='builtin-2023-08:p23:upper';assert checks(changed)['opening.height']['status']=='unknown'
  changed=copy.deepcopy(site);changed['installation_drawing']='warmer-manual:lower:p16-18';changed['location']='base_cabinet';assert checks(changed)['opening.height']['status']=='unknown'
  changed=copy.deepcopy(site);changed['cabinet.air_path_width']['value']=44.9;assert checks(changed)['cabinet.air_path_width']['status']=='no_fit'
  changed=copy.deepcopy(site);changed['cabinet.back_removed']={'value':False,'source':'measured','datum':'back panel observed'};assert checks(changed)['cabinet.back_removed']['status']=='unknown'
  changed['cabinet.back_hole_diameter']={'value':100,'source':'measured','datum':'alternative back hole diameter'};assert checks(changed)['cabinet.back_removed']['status']=='fit'
  changed['cabinet.back_hole_diameter']['value']=99.9;assert checks(changed)['cabinet.back_removed']['status']=='no_fit'
  changed['installation_drawing']='warmer-manual:lower:p16-18';changed['location']='base_cabinet';changed['cabinet.back_hole_diameter']['value']=100;assert checks(changed)['cabinet.back_removed']['status']=='no_fit'
  rows.append({'sku':sku,'passed':True,'cases':16,'unknown_mechanism_preserved':True,'wrong_oven_only_drawing_not_reused':True,'lower_support_datums_held':True,'back_panel100mm_hole_alternative_tested':True,'upper_alternative_not_copied_to_lower':True})
 dump(D/'installation-tests.json',{'passed':True,'records':rows});print('B2B_INSTALLATION_TESTS_PASSED',len(rows))
if __name__=='__main__':main()
