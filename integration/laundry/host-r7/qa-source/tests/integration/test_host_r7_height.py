import copy
import pytest
from core.models import MeasuredDims
from .test_laundry_stack_service import home,state,stack

def set_height(home,value):
 svc,pid,_,_,room=home;room=copy.deepcopy(room)
 for wall in room.walls:wall.measured=MeasuredDims(height_m=value/1000,by='technician')
 svc._save_room(pid,room)

@pytest.mark.parametrize('height',[1800,1970,1980,1990,1995,2000,2030])
def test_preview_height_is_pending_without_official_mounting_or_irreducible_combined_height(home,height):
 svc,pid,*_=home;set_height(home,height);before=state(svc,pid)
 result=stack(home,dry_run=True)
 assert result['ok'] is True and result['review']['status']=='check'
 assert result['review']['mounting']['installed_height_mm'] is None
 assert state(svc,pid)==before
 upper=next(x for x in result['scene_state']['placements'] if x.get('stack_on'))
 assert upper['verdict']=='conditional'
 note=next((r for r in upper['reasons'] if r.get('source',{}).get('unverified_stack_height')),None)
 assert note and note['verdict']=='conditional'
 assert note['source']['official_installed_height_mm'] is None
 assert note['source']['body_height_sum_is_installation_minimum'] is False
 assert not any(r.get('code')=='ceiling_low' and r.get('verdict')=='no_fit' for r in upper['reasons'])

def test_lower_individual_height_failure_is_not_softened(home):
 svc,pid,*_=home;set_height(home,900);before=state(svc,pid);result=stack(home,dry_run=True)
 assert result['ok'] is False and result['review']['status']=='blocked'
 assert any(r.get('code')=='ceiling_low' and r.get('verdict')=='no_fit' for r in result['review']['checks'])
 assert state(svc,pid)==before

def test_planar_wall_violation_and_official_wrong_order_still_block(home):
 svc,pid,lower,upper,_=home;p=svc.get_project(pid);next(x for x in p['scene_state']['placements'] if x['placement_id']==lower)['center_xz']=[-4,-4];svc._save_project(p)
 before=state(svc,pid);result=stack(home,dry_run=True)
 assert result['ok'] is False and any(r.get('code')=='outside_room' for r in result['review']['checks'])
 assert state(svc,pid)==before
 result=svc.laundry_stack(pid,upper,upper_id=lower,kit_sku='WMKITG',dry_run=True)
 assert result['ok'] is False and result['review']['compatibility']=='incompatible'

def test_guard_handles_initial_judge_and_cap_recheck_and_readonly_original_document(home):
 from recommender.pose import Pose,PoseResult
 from recommender.fit import Verdict
 svc,pid,lower,upper,_=home;set_height(home,1990)
 p=svc.get_project(pid);below=next(x for x in p['scene_state']['placements'] if x['placement_id']==lower);above=next(x for x in p['scene_state']['placements'] if x['placement_id']==upper)
 above.update(stack_on=lower,on=lower,base_m=below['size_m'][1]+.015,center_xz=list(below['center_xz']),stack_kit='WMKITG')
 prod=svc.catalog.get(above['sku']);r=PoseResult(Verdict.NO_FIT,Pose(tuple(above['center_xz']),above['yaw_rad']),reasons=[{'code':'ceiling_low','verdict':'no_fit','label':'천장이 낮음','ref':'w0'}])
 checked=svc._laundry_cap(p,upper,r,product=prod);assert checked.verdict==Verdict.CONDITIONAL
 r=PoseResult(Verdict.NO_FIT,Pose(tuple(above['center_xz']),above['yaw_rad']),reasons=[{'code':'ceiling_low','verdict':'no_fit','ref':'w0'},{'code':'outside_room','verdict':'no_fit','label':'방 밖'}])
 assert svc._laundry_cap(p,upper,r,product=prod).verdict==Verdict.NO_FIT
 original=copy.deepcopy(svc.db.get('project',pid));svc.get_project(pid);assert svc.db.get('project',pid)==original
