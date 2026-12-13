"""도면 밖 새 저장을 거부하고 이동은 같은 경계에서 멈춘다. 사용자 저장소는 쓰지 않는다."""
import copy
import math

import pytest
from core import config
from core.models import Room
from core.service import Invalid, Service


@pytest.fixture
def home(tmp_path,monkeypatch):
    svc=Service(storage=tmp_path/'st')
    monkeypatch.setattr(svc,'_rebuild',lambda pid:{'scene_state':copy.deepcopy(svc.get_project(pid)['scene_state'])})
    pid=svc.create_project_from_usdz((config.ROOT/'data/samples/synthetic_room.usdz').read_bytes(),'s.usdz')['project_id']
    pts=[[0,0],[4,0],[4,4],[0,4]]
    room=Room.model_validate(dict(walls=[dict(wall_id=f'w{i}',start=a,end=b,scanned=dict(length_m=math.dist(a,b),height_m=2.6))
        for i,(a,b) in enumerate(zip(pts,pts[1:]+pts[:1]))],floor=pts,
        objects=[dict(object_id='scan',category='table',position=[2,.4,3],bbox_m=dict(w=.8,h=.8,d=.6))]))
    svc._save_room(pid,room)
    p=svc.get_project(pid);p['scene_state']['hidden_walls']=[w.wall_id for w in room.walls];svc._save_project(p)
    return svc,pid,room


def put(s,p,at=(2,2),size=(.6,.8,.6),sku='decor:table'):
    return s.place_at(p,sku,list(at),math.pi/2,snap=False,slot=False,size_m=size)['placement']['placement_id']


def get(s,p,i):return copy.deepcopy(s._find_placement(s.get_project(p),i))


@pytest.mark.parametrize('sku',['decor:table','decor:rug'])
def test_new_outside_body_is_not_saved_even_if_center_is_inside(home,sku):
    s,p,_=home
    before=s.get_project(p)['scene_state']
    with pytest.raises(Invalid,match='도면|방 밖|바닥'):
        put(s,p,(3.9,2),sku=sku)
    assert s.get_project(p)['scene_state']==before


@pytest.mark.parametrize('check',[True,'end',False])
def test_move_cannot_bypass_boundary_with_check_off_or_end(home,check):
    s,p,_=home;i=put(s,p)
    result=s.move_placement(p,i,[8,2],snap=False,slot=False,check=check)
    assert result['placement']['center_xz']==pytest.approx([3.7,2],abs=2e-5)
    assert result['blocked']['kind']=='boundary'
    assert get(s,p,i)['size_m']==[.6,.8,.6]


def test_rotation_and_resize_outside_are_rejected_without_changing_saved_state(home):
    s,p,_=home;i=put(s,p,(.45,2),(.6,.8,1.4))
    before=get(s,p,i)
    with pytest.raises(Invalid,match='도면|방 밖|바닥'):
        s.move_placement(p,i,yaw_rad=0,snap=False,slot=False)
    assert get(s,p,i)==before
    with pytest.raises(Invalid,match='도면|방 밖|바닥'):
        s.move_placement(p,i,size_m=[2,.8,1.4],snap=False,slot=False)
    assert get(s,p,i)==before


def test_group_limits_all_members_and_keeps_relative_geometry(home):
    s,p,_=home;a=put(s,p,(1,1));b=put(s,p,(3,1))
    r=s.move_many(p,[a,b],[4,0],end_only=True)
    assert r['moved_xz']==pytest.approx([.7,0],abs=2e-5)
    assert get(s,p,b)['center_xz'][0]==pytest.approx(3.7,abs=2e-5)
    assert get(s,p,b)['center_xz'][0]-get(s,p,a)['center_xz'][0]==pytest.approx(2)


def test_scan_object_full_body_stops_at_floor_edge(home):
    s,p,_=home
    r=s.move_object(p,'scan',[9,3],0)
    pose=s.get_project(p)['scene_state']['object_poses']['scan']
    assert pose['center_xz']==pytest.approx([3.6,3],abs=2e-5)
    assert r['blocked']['kind']=='boundary'


def test_preview_reports_full_body_outside_and_legacy_object_can_be_brought_back(home):
    s,p,_=home
    r=s.pose_check(p,'decor:table',[3.9,2],snap=False,slot=False,size_m=[.6,.8,.6])
    assert r['verdict']=='no_fit' and any(x['code']=='outside_floor' for x in r['reasons'])
    i=put(s,p);q=s.get_project(p);s._find_placement(q,i)['center_xz']=[5,2];s._save_project(q)
    r=s.move_placement(p,i,[2,2],snap=False,slot=False)
    assert r['placement']['center_xz']==pytest.approx([2,2])


def test_carried_child_limits_parent_translation_and_rotation_without_losing_ids(home):
    s,p,_=home;host=put(s,p,(2,1),(.6,.8,.6));child=put(s,p,(3,1),(.6,.2,.6))
    q=s.get_project(p);s._find_placement(q,child)['on']=host;s._save_project(q)
    r=s.move_placement(p,host,[8,1],snap=False,slot=False)
    assert r['placement']['center_xz'][0]==pytest.approx(2.7,abs=2e-5)
    assert get(s,p,child)['center_xz'][0]==pytest.approx(3.7,abs=2e-5)
    assert {x['placement_id'] for x in s.get_project(p)['scene_state']['placements']}=={host,child}


def test_end_check_keeps_spot_reached_around_a_corner(home):
    """화면이 'ㄱ'자 바닥을 돌아 끌고 온 자리는 그대로 저장한다. 처음 자리에서 직선으로 다시 재면 모서리 밖을 지나 되돌아간다."""
    s,p,room=home
    pts=[[0,0],[4,0],[4,2],[2,2],[2,4],[0,4]]
    s._save_room(p,Room.model_validate({**room.model_dump(),'floor':pts}))
    i=put(s,p,(1,3))
    r=s.move_placement(p,i,[3,1],snap=False,slot=False,check='end')
    assert r['placement']['center_xz']==pytest.approx([3,1])
    assert not r.get('blocked')
    # 도착 자리가 바닥 밖이면 여전히 경계에서 멈춘다
    r=s.move_placement(p,i,[3,3],snap=False,slot=False,check='end')
    assert r['blocked']['kind']=='boundary'
