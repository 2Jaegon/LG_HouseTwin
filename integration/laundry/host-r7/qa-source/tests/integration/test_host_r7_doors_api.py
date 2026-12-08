import copy
from fastapi.testclient import TestClient
from api.main import app,get_service
from .test_laundry_stack_service import home,state

def test_real_json_integers_zero_mid_and_max_save_without_rebuild(home,monkeypatch):
    svc,pid,lower,upper,_=home
    before=state(svc,pid)
    def forbidden(*a,**kw):raise AssertionError('Door-only state must not rebuild room GLB')
    monkeypatch.setattr(svc,'_rebuild',forbidden)
    app.dependency_overrides[get_service]=lambda:svc
    try:
        with TestClient(app) as client:
            for identity,angle in [(lower,0),(lower,50),(lower,115),(upper,120),(upper,0),(upper,50),(lower,57.5),(lower,0)]:
                response=client.put(f'/api/projects/{pid}/placements/{identity}/laundry-doors',json={'state':{'DoorHinge':angle}})
                assert response.status_code==200,response.text
                assert response.json()['state']['DoorHinge']==angle
                assert response.json()['physical_collision_eligible'] is False
            after=state(svc,pid)
            for row in after['placements']:row.pop('laundry_door_state',None)
            assert after==before
    finally:app.dependency_overrides.pop(get_service,None)

def test_invalid_json_values_channels_and_extra_fields_do_not_save(home):
    svc,pid,lower,upper,_=home
    before=state(svc,pid)
    app.dependency_overrides[get_service]=lambda:svc
    try:
        with TestClient(app) as client:
            for value in ['false','"50"','NaN','Infinity','-Infinity','116','-1','null']:
                response=client.put(f'/api/projects/{pid}/placements/{lower}/laundry-doors',content='{"state":{"DoorHinge":'+value+'}}',headers={'Content-Type':'application/json'})
                assert response.status_code in (400,422),(value,response.status_code,response.text)
            for body in [{'state':{'WrongDoor':5}},{'state':{'DoorHinge':5},'site_approved':True}]:
                assert client.put(f'/api/projects/{pid}/placements/{lower}/laundry-doors',json=body).status_code in (400,422)
            assert state(svc,pid)==before
    finally:app.dependency_overrides.pop(get_service,None)
