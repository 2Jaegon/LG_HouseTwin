"""적층은 현재 조건에서 다시 판정하고 두 실제 제품의 ID·크기·연결을 보존한다."""
import copy
import math

import pytest

from core import config, laundry_stack
from core.models import Room
from core.service import Invalid, Service


@pytest.fixture
def home(tmp_path, monkeypatch):
    svc=Service(storage=tmp_path/'storage')
    monkeypatch.setattr(svc,'_rebuild',lambda pid:{'scene_state':copy.deepcopy(svc.get_project(pid)['scene_state'])})
    pid=svc.create_project_from_usdz((config.ROOT/'data/samples/synthetic_room.usdz').read_bytes(),'sample.usdz')['project_id']
    points=[[0,0],[6,0],[6,5],[0,5]]
    room=Room.model_validate({'walls':[{'wall_id':f'w{i}','start':a,'end':b,'scanned':{'length_m':math.dist(a,b),'height_m':2.6}}
        for i,(a,b) in enumerate(zip(points,points[1:]+points[:1]))],'floor':points})
    svc._save_room(pid,room)
    monkeypatch.setattr(laundry_stack,'read_rules',lambda:{'pairs':[{'lower':'FX25GAR','upper':'RD20ENER','recommended_kit':'WMKITG',
        'compatibility':'confirmed','live_verified':True,'source':{'url':'https://www.lge.co.kr/product/all-in-one-laundry/kx25ga20enr','checked_at':'2026-12-08'}}]})
    lower=svc.place_at(pid,'FX25GAR',[2,2],snap=False)['placement']['placement_id']
    upper=svc.place_at(pid,'RD20ENER',[4,2],snap=False)['placement']['placement_id']
    return svc,pid,lower,upper,room


def state(svc,pid):return copy.deepcopy(svc.get_project(pid)['scene_state'])


def stack(home,dry_run=False,**extra):
    svc,pid,lower,upper,room=home
    return svc.laundry_stack(pid,lower,upper_id=upper,kit_sku='WMKITG',dry_run=dry_run,**extra)


def test_options_report_exact_pair_and_current_state_without_saving(home):
    svc,pid,lower,upper,_=home
    before=state(svc,pid)
    result=svc.laundry_options(pid,lower)
    candidate=next(x for x in result['candidates'] if x['upper_sku']=='RD20ENER')
    assert candidate['kit_sku']=='WMKITG' and candidate['can_stack'] is True
    assert result['one_body'] is False and result['current_stack'] is None
    assert state(svc,pid)==before


def test_preview_apply_and_reload_preserve_the_same_two_ids_models_and_sizes(home):
    svc,pid,lower,upper,_=home
    before=state(svc,pid)
    preview=stack(home,dry_run=True)
    assert preview['ok'] and preview['review']['status']=='check'
    assert state(svc,pid)==before
    placed=stack(home)
    assert placed['ok']
    after=state(svc,pid)
    assert len(after['placements'])==len(before['placements'])==2
    assert [(x['placement_id'],x['sku'],x['size_m']) for x in after['placements']]==[(x['placement_id'],x['sku'],x['size_m']) for x in before['placements']]
    x=next(x for x in after['placements'] if x['placement_id']==upper)
    assert x['stack_on']==x['on']==lower and x['base_m']==pytest.approx(1.005)
    assert x['verdict']=='conditional' and x['stack_review']['mounting']['offset_m'] is None
    assert preview['scene_state']==after
    assert Service(storage=svc.root).get_project(pid)['scene_state']==after
    assert stack(home)['ok'] and len(state(svc,pid)['placements'])==2


@pytest.mark.parametrize('case',['reverse','wrong_kit','unknown_pair'])
def test_unverified_or_invalid_requests_never_save(home,case):
    svc,pid,lower,upper,_=home
    if case=='unknown_pair':
        p=svc.get_project(pid);next(x for x in p['scene_state']['placements'] if x['placement_id']==upper)['sku']='RD20GNGR';svc._save_project(p)
    before=state(svc,pid)
    result=svc.laundry_stack(pid,upper if case=='reverse' else lower,upper_id=lower if case=='reverse' else upper,
        kit_sku='OTHER' if case=='wrong_kit' else 'WMKITG',dry_run=False)
    assert result['ok'] is False and state(svc,pid)==before


def test_known_ceiling_collision_blocks_apply_without_overriding_unknown_installation(home):
    svc,pid,_,_,room=home
    for wall in room.walls:wall.scanned.height_m=1.8
    svc._save_room(pid,room)
    before=state(svc,pid)
    result=stack(home)
    assert result['ok'] is False and state(svc,pid)==before
    assert any(check.get('code')=='ceiling_low' for check in result['review']['checks'])


def test_lower_and_upper_move_rotate_the_whole_verified_stack_without_falling_to_floor(home):
    svc,pid,lower,upper,_=home
    assert stack(home)['ok']
    for target,center,yaw in [(lower,[3,3],math.pi/2),(upper,[2.5,3],math.pi)]:
        svc.move_placement(pid,target,center_xz=center,yaw_rad=yaw,snap=False,check=False)
        items={x['placement_id']:x for x in state(svc,pid)['placements']}
        assert items[lower]['center_xz']==items[upper]['center_xz']==center
        assert items[lower]['yaw_rad']==items[upper]['yaw_rad']==pytest.approx(yaw)
        assert items[upper]['base_m']==pytest.approx(1.005) and items[upper]['stack_on']==lower
    p=svc.get_project(pid);svc._rejudge_all(svc.get_room(pid),p)
    assert next(x for x in p['scene_state']['placements'] if x['placement_id']==upper)['base_m']==pytest.approx(1.005)


def test_lower_deletion_is_refused_until_upper_is_explicitly_removed(home):
    svc,pid,lower,upper,_=home
    assert stack(home)['ok']
    before=state(svc,pid)
    with pytest.raises(Invalid,match='적층'):svc.delete_placement(pid,lower)
    assert state(svc,pid)==before
    svc.delete_placement(pid,upper)
    assert [x['placement_id'] for x in state(svc,pid)['placements']]==[lower]


def test_new_upper_requires_explicit_sku_and_does_not_automatically_duplicate_existing_child(home):
    svc,pid,lower,upper,_=home
    before=state(svc,pid)
    with pytest.raises(Invalid):svc.laundry_stack(pid,lower,kit_sku='WMKITG',dry_run=False)
    assert state(svc,pid)==before
    result=svc.laundry_stack(pid,lower,upper_sku='RD20ENER',kit_sku='WMKITG',dry_run=False)
    assert result['ok'] and len(state(svc,pid)['placements'])==3
    before=state(svc,pid)
    result=svc.laundry_stack(pid,lower,upper_sku='RD20ENER',kit_sku='WMKITG',dry_run=False)
    assert not result['ok'] and state(svc,pid)==before


def test_stack_cannot_be_reparented_or_copied_to_duplicate_a_dryer_on_one_support(home):
    svc,pid,lower,upper,_=home
    assert stack(home)['ok']
    before=state(svc,pid)
    with pytest.raises(Invalid):svc.copy_placement(pid,upper)
    assert state(svc,pid)==before


def test_official_stack_height_clearance_blocks_a_room_that_only_fits_the_closed_bodies(home):
    svc,pid,_,_,room=home
    for wall in room.walls:wall.scanned.height_m=2.02
    svc._save_room(pid,room)
    before=state(svc,pid)
    result=stack(home)
    assert not result['ok'] and state(svc,pid)==before
    assert any(check.get('code')=='ceiling_low' for check in result['review']['checks'])


def test_official_stack_rear_clearance_is_checked_in_apply_and_generic_rejudge(home):
    svc,pid,lower,upper,_=home
    svc.move_placement(pid,lower,center_xz=[.49,2],snap=False,check=False)
    before=state(svc,pid)
    assert not stack(home)['ok']
    assert state(svc,pid)==before
    svc.move_placement(pid,lower,center_xz=[2,2],snap=False,check=False)
    assert stack(home)['ok']
    svc.move_placement(pid,upper,center_xz=[.49,2],snap=False,check=False)
    linked=[x for x in state(svc,pid)['placements'] if x['placement_id'] in (lower,upper)]
    assert any(x['verdict']=='no_fit' for x in linked)
    assert any(reason.get('code')=='clearance_blocked' for x in linked for reason in x['reasons'])


def test_information_only_sku_cannot_be_new_purchase_even_when_all_catalog_models_are_loaded(home):
    svc,pid,lower,upper,_=home
    svc.catalog.get('RD20ENER').options['purchase_eligible']='false'
    before=state(svc,pid)
    candidate=next(x for x in svc.laundry_options(pid,lower)['candidates'] if x['upper_sku']=='RD20ENER')
    assert candidate['requires_existing_upper'] is True
    result=svc.laundry_stack(pid,lower,upper_sku='RD20ENER',kit_sku='WMKITG',dry_run=False)
    assert not result['ok'] and state(svc,pid)==before
    assert stack(home)['ok']  # 명시한 실제 기존 upper ID는 보존품으로 사용할 수 있다.


def test_explicitly_registered_owned_sku_can_be_placed_without_being_a_purchase_offer(home):
    svc,pid,lower,upper,_=home
    svc.catalog.get('RD20ENER').options['purchase_eligible']='false'
    svc.put_home_profile(pid,{'owned':[{'category':'dryer','sku':'RD20ENER'}]})
    result=svc.laundry_stack(pid,lower,upper_sku='RD20ENER',kit_sku='WMKITG',dry_run=False)
    assert result['ok'] and len(state(svc,pid)['placements'])==3

