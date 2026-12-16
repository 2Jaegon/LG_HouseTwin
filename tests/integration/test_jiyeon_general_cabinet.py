"""Real catalog → existing cabinet → measured geometry → reload."""
import math

import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

SAMPLE = main.config.ROOT / "data/samples/ugscan_2026-11-18.usdz"


@pytest.fixture
def ctx(tmp_path):
    svc=Service(storage=tmp_path)
    main.app.dependency_overrides[main.get_service]=lambda:svc
    with TestClient(main.app) as client:
        with SAMPLE.open('rb') as f:
            r=client.post('/api/projects',files={'file':('test.usdz',f)},data={'scanned_by':'customer'})
        assert r.status_code==201,r.text
        pid=r.json()['project_id']
        client.put(f'/api/projects/{pid}/objects/hidden',json={'hidden':True})
        yield client,pid,svc
    main.app.dependency_overrides.clear()


def test_general_fridge_keeps_model_and_rear_clearance_in_existing_cabinet(ctx):
    c,pid,svc=ctx
    r=c.post(f'/api/projects/{pid}/cabinets',json={'kind':'fridge','mode':'existing','sku':'T873MEE111',
        'measured_mm':{'w':1100,'h':1900,'d':1000},'yaw_rad':math.pi/2})
    assert r.status_code==200,r.text
    cab=r.json()['placement']
    home=c.get(f'/api/projects/{pid}').json()
    app=next(x for x in home['scene_state']['placements'] if x.get('in_cab')==cab['placement_id'])
    assert app['size_m']==pytest.approx([.914,1.787,.918])
    _,front=svc._local(cab,app['center_xz'])
    assert front==pytest.approx(9,abs=.1)  # -1000/2 + rear50 + body918/2
    out=c.patch(f"/api/projects/{pid}/cabinets/{cab['placement_id']}",json={'measured_mm':{'w':1013}})
    assert out.status_code==200,out.text
    chk=out.json()['placement']['cab_check']
    assert chk['verdict']=='no_fit'
    assert next(x for x in chk['axes'] if x['axis']=='w')['short_mm']==1
    again=c.get(f'/api/projects/{pid}').json()
    apps=[x for x in again['scene_state']['placements'] if x.get('in_cab')==cab['placement_id']]
    assert len(apps)==1 and apps[0]['sku']=='T873MEE111'
    assert apps[0]['size_m']==app['size_m']


def test_lid_fridge_cannot_be_certified_under_950mm_cavity(ctx):
    c,pid,_=ctx
    r=c.post(f'/api/projects/{pid}/cabinets',json={'kind':'fridge','mode':'existing','sku':'K135LW123',
        'measured_mm':{'w':1000,'h':950,'d':850}})
    assert r.status_code==200,r.text
    chk=r.json()['placement']['cab_check']
    assert chk['verdict']=='no_fit'
    check=next(x for x in chk['checks'] if x['code']=='lid_open_height')
    assert check['status']=='blocked' and check['have_mm']==950 and check['need_mm']==1448


def test_host_upper_cabinet_is_measured_instead_of_ceiling(ctx):
    c,pid,_=ctx
    cab=c.post(f'/api/projects/{pid}/cabinets',json={'kind':'fridge','mode':'existing','sku':'S836MEE022',
        'measured_mm':{'w':1100,'h':1800,'d':1000}}).json()['placement']
    home=c.get(f'/api/projects/{pid}').json()
    app=next(x for x in home['scene_state']['placements'] if x.get('in_cab')==cab['placement_id'])
    r=c.post(f'/api/projects/{pid}/pose-check',json={'sku':app['sku'],'placement_id':app['placement_id'],
        'center_xz':app['center_xz'],'yaw_rad':app['yaw_rad'],'snap':False})
    assert r.status_code==200,r.text
    top=r.json()['gaps']['top']
    assert top['mm']==pytest.approx(10,abs=.1)
    assert top['kind']=='placement' and top['ref']==cab['placement_id']
    assert top['ok'] is False and top['need_mm']==20
