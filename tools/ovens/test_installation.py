from research import *
from installation import *
def meta(s):return json.loads((M/s/'metadata/contract.json').read_text('utf8'))
def read(v,datum='product outer plane'):return {'value':v,'source':'measured','datum':datum}
def sample(v):return {'samples':[read(v)],'coverage_complete':True}
def check(m,site,id):return next(c for c in evaluate(m,site)['checks'] if c['id']==id)
def main():
 tests=[];m=meta('MLJ39HW')
 for axis,values in [('top',[(199,'no_fit'),(200,'fit')]),('left',[(99,'no_fit'),(100,'fit')]),('right',[(99,'no_fit'),(100,'fit')]),('rear',[(99,'no_fit'),(100,'fit')])]:
  for v,want in values:
   site={'clearance.'+axis:read(v)};actual=check(m,site,'clearance.'+axis);assert actual['status']==want;assert evaluate(m,site)['verdict']!='fit';tests.append({'id':actual['id'],'value':v,'status':want,'other_checks_not_passed':True})
 assert evaluate(m,{'enclosed_cabinet':True})['verdict']=='unknown'
 m=meta('MZ941CLCAT');base={'location':'upper_cabinet','installation_drawing':'builtin-2023-08:p23:upper'}
 for axis,values in [('width',[(561,'no_fit'),(562,'fit'),(566,'fit'),(567,'no_fit'),(595,'no_fit')]),('height',[(451,'no_fit'),(452,'fit'),(454,'fit'),(455,'no_fit')]),('depth',[(549,'no_fit'),(550,'fit')])]:
  for v,want in values:
   c=check(m,{**base,'opening.'+axis:sample(v)},'opening.'+axis);assert c['status']==want;(tests.append({'id':c['id'],'value':v,'status':want}))
 assert check(m,{'opening.width':sample(562)},'opening.width')['status']=='unknown'
 assert check(m,{**base,'opening.width':{'samples':[read(562),read(561)],'coverage_complete':False}},'opening.width')['status']=='no_fit'
 scan={'value':540,'source':'scan','datum':'scan clear aperture'};measured=read(562,'same clear aperture');site={**base,'opening.width':{'samples':[scan,measured],'coverage_complete':True}};c=check(m,site,'opening.width');assert c['actual']==562 and c['measurement'][0]==scan;tests.append({'id':'scan original retained while measured set controls comparison','status':c['status']})
 for s in ['MZO38EBT','MZL94HBT']:
  assert check(meta(s),{'opening.width':sample(562)},'opening.applicability')['status']=='unknown'
  assert check(meta(s),{'cabinet.back_removed':{'value':False,'source':'measured','datum':'back panel'}},'cabinet.back_removed')['status']=='unknown'
 m=meta('MZ3217BGS');assert check(m,{'location':'base_cabinet'},'location')['status']=='no_fit'
 for config,h in [('oven_only',458),('with_LZ8811G',595)]:
  c=check(m,{'configuration':config,'opening.height':sample(h)},'opening.height');assert c['required']==h and c['status']=='fit';tests.append({'id':'SKS composition','configuration':config,'height':h})
 # A collision at an intermediate angle that is absent at both endpoints.
 m['motion'].update(pivot_web_mm=[0,0,0],door_boxes_web_mm=[{'name':'fixture-door','min':[-50,0,0],'max':[50,300,10]}]);site={'obstacles_mm':[{'id':'middle-only','min':[-10,198,198],'max':[10,222,222],'source':'synthetic_fixture'}]};s=sweep_preview(m,site);angles={h['angle_deg'] for h in s['hits']};assert 0 not in angles and 90 not in angles and 45 in angles;assert evaluate(m,site)['verdict']=='unknown';tests.append({'id':'middle-only sweep','angles':sorted(angles),'physical_pass':False})
 a=evaluate(m,{'use.tray':read('false')});assert a['verdict']=='unknown' # malformed sample cannot certify a boolean
 a=evaluate(m,{'use.tray':{'value':False,'source':'measured','datum':'tray envelope'}});assert a['verdict']=='no_fit' and check(m,{},'power.plug_access')['status']=='unknown';tests.append({'id':'tray_blocked_door_independent','status':'no_fit'})
 assert hownee_context(m,site)==evaluate(m,site)
 dump(D/'installation-tests.json',{'passed':True,'cases':tests,'test_scope':'individual boundaries only; no physical installation passes claimed'})
 print('INSTALLATION_TESTS_PASSED',len(tests))
if __name__=='__main__':main()
