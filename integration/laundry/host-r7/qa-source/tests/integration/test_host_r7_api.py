from fastapi.testclient import TestClient
from api.main import app,get_service
from .test_laundry_stack_service import home,state

def test_api_options_preview_apply_and_unstack_reuse_saved_ids(home):
    svc,pid,lower,upper,_=home
    app.dependency_overrides[get_service]=lambda:svc
    try:
        with TestClient(app) as c:
            before=state(svc,pid)
            r=c.get(f'/api/projects/{pid}/placements/{lower}/laundry')
            assert r.status_code==200 and r.json()['sku']=='FX25GAR'
            body={'lower_id':lower,'upper_id':upper,'kit_sku':'WMKITG','dry_run':True}
            r=c.post(f'/api/projects/{pid}/laundry-stacks',json=body)
            assert r.status_code==200 and r.json()['preview'] and state(svc,pid)==before
            r=c.post(f'/api/projects/{pid}/laundry-stacks',json=body|{'dry_run':False})
            assert r.json()['applied'] and len(state(svc,pid)['placements'])==2
            r=c.post(f'/api/projects/{pid}/placements/{upper}/laundry-unstack',json={'dry_run':False})
            assert r.status_code==200 and r.json()['applied']
            assert len(state(svc,pid)['placements'])==2
    finally:app.dependency_overrides.pop(get_service,None)

def test_api_rejects_extra_fields_string_booleans_and_double_upper_before_saving(home):
    svc,pid,lower,upper,_=home
    app.dependency_overrides[get_service]=lambda:svc
    try:
        with TestClient(app) as c:
            before=state(svc,pid)
            body={'lower_id':lower,'upper_id':upper,'kit_sku':'WMKITG','dry_run':True}
            for extra in [{'site_approved':True},{'dry_run':'false'},{'upper_sku':'RD20ENER'}]:
                assert c.post(f'/api/projects/{pid}/laundry-stacks',json=body|extra).status_code==422
            assert state(svc,pid)==before
    finally:app.dependency_overrides.pop(get_service,None)
