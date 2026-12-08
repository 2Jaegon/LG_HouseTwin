import copy
import pytest
from core.service import Invalid,Service
from .test_laundry_stack_service import home,state,stack

def test_door_defaults_are_read_only_and_independent_states_survive_service_reload(home):
    svc,pid,lower,upper,_=home
    before=state(svc,pid)
    assert callable(getattr(svc,'laundry_door_state',None)),'Need persisted laundry door-state read API'
    assert svc.laundry_door_state(pid,lower)['state']=={'DoorHinge':0}
    assert state(svc,pid)==before
    assert stack(home)['ok']
    svc.set_laundry_doors(pid,lower,{'DoorHinge':30})
    svc.set_laundry_doors(pid,upper,{'DoorHinge':75})
    restarted=Service(storage=svc.root)
    assert restarted.laundry_door_state(pid,lower)['state']=={'DoorHinge':30}
    assert restarted.laundry_door_state(pid,upper)['state']=={'DoorHinge':75}
    restarted.laundry_unstack(pid,upper,dry_run=False)
    assert restarted.laundry_door_state(pid,upper)['state']=={'DoorHinge':75}

@pytest.mark.parametrize('bad',[{'Unknown':10},{'DoorHinge':999},{'DoorHinge':True},{'DoorHinge':float('nan')}])
def test_invalid_door_states_never_save_or_approve_installation(home,bad):
    svc,pid,lower,upper,_=home
    assert callable(getattr(svc,'set_laundry_doors',None)),'Need model-scoped state validation'
    before=state(svc,pid)
    with pytest.raises(Invalid):svc.set_laundry_doors(pid,lower,bad)
    assert state(svc,pid)==before

def test_one_body_two_doors_persist_separately_and_remain_one_product(home):
    svc,pid,lower,upper,_=home
    assert callable(getattr(svc,'set_laundry_doors',None)),'Need independent one-body channels'
    tower=svc.place_at(pid,'W2421EEAMR',[4,4],snap=False)['placement']['placement_id']
    before=state(svc,pid)
    svc.set_laundry_doors(pid,tower,{'DoorHingeWasher':25,'DoorHingeDryer':80})
    persisted=Service(storage=svc.root).laundry_door_state(pid,tower)['state']
    assert persisted=={'DoorHingeWasher':25,'DoorHingeDryer':80}
    after=state(svc,pid)
    assert len(after['placements'])==len(before['placements'])
    for row in after['placements']:
        if row['placement_id']==tower:row.pop('laundry_door_state')
    assert after==before
