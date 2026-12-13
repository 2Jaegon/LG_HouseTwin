"""바닥 제한을 느슨하게 하지 않고 생성 좌표·스캔 축·벽 부재의 실제 계약을 검증한다."""
import copy
import math

import pytest
from core import config
from core.service import Service
from recommender.collide import _corners, _object, body, fits_floor, floors_from


@pytest.fixture
def home(tmp_path,monkeypatch):
    s=Service(storage=tmp_path/'st')
    monkeypatch.setattr(s,'_rebuild',lambda pid:{'scene_state':copy.deepcopy(s.get_project(pid)['scene_state'])})
    pid=s.create_project_from_usdz((config.ROOT/'data/samples/synthetic_room.usdz').read_bytes(),'s.usdz')['project_id']
    return s,pid


@pytest.mark.parametrize('angle',[0.,.37,1.12])
def test_zone_fit_uses_precise_wall_frame_and_keeps_the_whole_real_body_inside(home,angle):
    s,pid=home;r=s.get_room(pid);c,n=math.cos(angle),math.sin(angle)
    turn=lambda p:(p[0]*c-p[1]*n,p[0]*n+p[1]*c)
    for wall in r.walls:wall.start,wall.end=turn(wall.start),turn(wall.end)
    for o in r.objects:
        x,z=turn((o.position[0],o.position[2]));o.position=(x,o.position[1],z);o.yaw_rad+=angle
    s._save_room(pid,r)
    z=s.create_zone(pid,'kitchen',[turn(p) for p in [[0,0],[3,0],[3,1.6],[0,1.6]]])
    prod=s.catalog.get('DEMO-RF-01')
    fit=s._model_fit(r,s._zone_model(pid,z['zone_id']),prod)
    assert fit.placement is not None
    x={'placement_id':'preview','sku':prod.sku,**fit.placement}
    assert fits_floor([body(x)],[0,0],floors_from(r)),_corners(body(x))
    result=s.place_product(pid,z['zone_id'],prod.sku)
    placed=result['scene_state']['placements'][0]
    assert placed['size_m']==[prod.product_dims_mm.w/1000,prod.product_dims_mm.h/1000,prod.product_dims_mm.d/1000]
    assert fits_floor([body(placed)],[0,0],floors_from(r))


def test_scan_cabinet_host_preserves_its_real_width_axis_when_replaced_with_modules(home):
    s,pid=home;r=s.get_room(pid);p=s.get_project(pid)
    host=s._scan_hosts(r,p)[0]
    ob=next(o for o in r.objects if o.object_id==host['placement_id'])
    actual=sorted((round(x,8),round(z,8)) for x,z in _corners(_object(ob.model_dump())))
    mapped=sorted((round(x,8),round(z,8)) for x,z in _corners(body(host)))
    assert mapped==actual
    assert math.sin(host['yaw_rad'])==pytest.approx(1.)
    result=s.place_at(pid,'DUE6BGE',host['center_xz'],host['yaw_rad'],snap=False)
    placed=result['scene_state']['placements']
    assert all(fits_floor([body(x)],[0,0],floors_from(r)) for x in placed)
    assert sum(x['size_m'][0] for x in placed)==pytest.approx(host['size_m'][0],abs=3e-3)


def test_glass_door_uses_the_existing_wall_center_mount_contract(home):
    s,_=home
    # 원래 창이 있는 벽에만 유리문을 설치하는 기존 규칙도 그대로 지킨다.
    pid=s.create_project_from_usdz((config.ROOT/'data/samples/apt_living_kitchen.usdz').read_bytes(),'a.usdz')['project_id']
    r=s.get_room(pid)
    result=s.place_at(pid,'decor:glassdoor',[3.6,.3])
    x=result['placement']
    assert x['center_xz'][1]==pytest.approx(0.)
    assert x['base_m']==0 and x['verdict']!='no_fit'
    assert not fits_floor([body(x)],[0,0],floors_from(r))  # 벽 두께 양쪽에 거는 실제 문이다.
    assert not any(v['code']=='outside_floor' for v in x['reasons'])
