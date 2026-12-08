import copy
from .test_laundry_stack_service import home,stack,state

def test_existing_unconfirmed_cross_pair_is_visible_and_cannot_stack(home):
    svc,pid,lower,upper,_=home
    p=svc.get_project(pid)
    next(x for x in p['scene_state']['placements'] if x['placement_id']==lower)['sku']='FG24EN'
    svc._save_project(p)
    before=state(svc,pid)
    candidates=svc.laundry_options(pid,lower)['candidates']
    row=next((x for x in candidates if x['upper_sku']=='RD20ENER'),None)
    assert row is not None,'The actual existing dryer must be shown even when the pair is unconfirmed'
    assert row['compatibility']=='unknown' and row['can_stack'] is False
    assert state(svc,pid)==before

def test_unstack_reuses_both_skus_ids_and_door_states_with_a_ground_preview(home):
    svc,pid,lower,upper,_=home
    assert stack(home)['ok']
    p=svc.get_project(pid)
    next(x for x in p['scene_state']['placements'] if x['placement_id']==upper)['door_state']={'door_deg':35}
    svc._save_project(p)
    before=state(svc,pid)
    assert callable(getattr(svc,'laundry_unstack',None)),'Need an explicit reversible parallel/standalone action'
    preview=svc.laundry_unstack(pid,upper,dry_run=True)
    assert preview['ok'] and state(svc,pid)==before
    result=svc.laundry_unstack(pid,upper,dry_run=False)
    assert result['ok']
    after=state(svc,pid)
    assert {(x['placement_id'],x['sku']) for x in after['placements']}=={(x['placement_id'],x['sku']) for x in before['placements']}
    target=next(x for x in after['placements'] if x['placement_id']==upper)
    assert target['door_state']=={'door_deg':35} and target['base_m']==0
    assert all(key not in target for key in ['stack_on','stack_kit','stack_review','on'])

def test_confirmed_stack_retains_independent_bluetooth_and_procurement_unknown(home):
    svc,pid,lower,upper,_=home
    candidate=svc.laundry_options(pid,lower)['candidates'][0]
    assert candidate.get('bluetooth')=='unverified'
    assert candidate.get('kit_procurement_confirmed') is False
    assert candidate['mounting']['installed_height_mm'] is None
