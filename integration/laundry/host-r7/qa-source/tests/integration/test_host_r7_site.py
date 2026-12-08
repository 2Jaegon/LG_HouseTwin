import copy
import pytest
from .test_laundry_stack_service import home,state

def reason(placement):return next((r for r in placement.get('reasons',[]) if r.get('code')=='laundry_site_unknown'),None)

def test_read_projection_uses_same_unknown_reason_without_writing_existing_document(home,monkeypatch):
 svc,pid,lower,upper,_=home
 original=svc.db.get('project',pid)
 for row in original['scene_state']['placements']:row.update(verdict='fit',reasons=[])
 svc.db.put('project',pid,original)
 before=copy.deepcopy(svc.db.get('project',pid))
 def no_write(*a,**k):raise AssertionError('Read projection must not save or rebuild')
 monkeypatch.setattr(svc.db,'put',no_write);monkeypatch.setattr(svc,'_rebuild',no_write)
 project=svc.get_project(pid)
 for row in project['scene_state']['placements']:
  assert row['verdict']=='conditional';r=reason(row);assert r and r['source']['status']=='check'
  assert r['source']['field_installation_approved'] is False
  assert all(c['status']=='check' for c in r['source']['checks'])
 assert svc.db.get('project',pid)==before

def test_preview_and_new_placement_share_the_site_reason_even_without_an_existing_id(home):
 svc,pid,lower,upper,_=home
 checked=svc.pose_check(pid,'FX25GAR',[2,3.7],snap=False,slot=False)
 assert checked['verdict']=='conditional';r=reason(checked);assert r
 added=svc.place_at(pid,'FX25GAR',[2,3.7],snap=False,slot=False)['placement']
 assert added['verdict']=='conditional' and reason(added)['source']==r['source']

def test_clear_spatial_failure_remains_no_fit_while_site_requirements_remain_unknown(home):
 svc,pid,*_=home
 checked=svc.pose_check(pid,'FX25GAR',[-5,-5],snap=False,slot=False)
 assert checked['verdict']=='no_fit' and reason(checked)

def test_unmanaged_appliance_read_response_is_identical(home):
 svc,pid,*_=home
 p=svc.db.get('project',pid);p['scene_state']['placements']=[{'placement_id':'existing-other','sku':'DUBJ4EL','verdict':'fit','reasons':[],'size_m':[.6,.815,.6],'center_xz':[2,2],'yaw_rad':0}]
 svc.db.put('project',pid,p);before=svc.get_project(pid)['scene_state']['placements'];assert before[0]['verdict']=='fit' and reason(before[0]) is None

def test_a_pin_or_user_approval_cannot_promote_unchecked_utilities(home):
 svc,pid,lower,*_=home;p=svc.get_project(pid);p['scene_state']['laundry_site']={'approved':True,'electrical':{'x':2,'z':2},'drain':{'x':2,'z':2}}
 row=next(r for r in p['scene_state']['placements'] if r['placement_id']==lower);row['verdict']='fit';svc._save_project(p)
 shown=next(r for r in svc.get_project(pid)['scene_state']['placements'] if r['placement_id']==lower)
 assert shown['verdict']=='conditional' and reason(shown)['source']['field_installation_approved'] is False

def test_search_and_hauni_typed_fit_uses_the_same_pending_reason(home,monkeypatch):
 from recommender.finder import Conditions
 import core.service as service_module
 svc,pid,*_=home
 product=svc.catalog.get('FX25GAR')
 monkeypatch.setattr(service_module,'find_products',lambda *a,**k:{'items':[{'product':product.model_dump(),'fit':{'verdict':'fit','label':'적합','dims':{},'notes':[],'placement':None},'reasons':[]}],'facets':{}})
 result=svc.find(Conditions(category='washer',space_w=1000,space_h=1500,space_d=1500,limit=500),pid)
 managed=[item for item in result['items'] if item['product']['sku'] in svc._laundry_models()]
 assert managed
 for item in managed:
  assert item['fit']['verdict']!='fit';r=reason(item['fit']);assert r and item['fit']['site_review']==r['source']
