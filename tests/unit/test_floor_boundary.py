"""전체 집 바닥의 합집합 안에 회전 외곽 전체가 남고 경로가 밖을 가로지르지 않는다."""
import json
import math
import subprocess
from pathlib import Path

import pytest
from recommender import collide as c

SQUARE = [[[0,0],[4,0],[4,4],[0,4]]]
NOTCH = [[[0,0],[4,0],[4,4],[2.01,4],[2.01,1],[1.99,1],[1.99,4],[0,4]]]


def box(x=2,z=2,w=.6,d=.6,yaw=math.pi/2,id='a'):
    return dict(id=id,xz=[x,z],yaw=yaw,w=w,d=d,y0=0,y1=1)


@pytest.mark.parametrize('m,expected',[(box(),True),(box(3.8),False),
    (box(.4,.4,yaw=math.pi/4),False),(box(.3,.3),True)])
def test_full_rotated_body_not_just_center(m,expected):
    assert c.fits_floor([m],[0,0],SQUARE) is expected


def test_narrow_concavity_is_not_missed_when_all_corners_are_inside():
    assert not c.fits_floor([box(2,2,w=2,d=.5)],[0,0],NOTCH)


def test_adjacent_floor_polygons_form_one_usable_union_but_holes_stay_outside():
    adjacent=[[[0,0],[2,0],[2,4],[0,4]],[[2,0],[4,0],[4,4],[2,4]]]
    assert c.fits_floor([box()],[0,0],adjacent)
    ring=[[[0,0],[4,0],[4,1.9],[0,1.9]],[[0,2.1],[4,2.1],[4,4],[0,4]],
          [[0,0],[1.9,0],[1.9,4],[0,4]],[[2.1,0],[4,0],[4,4],[2.1,4]]]
    assert not c.fits_floor([box(w=2,d=2)],[0,0],ring)


def test_sweep_stops_whole_group_at_first_floor_boundary_and_preserves_sizes():
    movers=[box(1,id='a'),box(3,id='b')]
    r=c.sweep(movers,[5,0],[],floors=SQUARE)
    assert r['delta']==pytest.approx([.7,0],abs=2e-5)
    assert r['hit']=='__floor__' and r['by']=='b'
    assert c.fits_floor(movers,r['delta'],SQUARE)
    assert movers[1]['w']==.6


def test_sweep_cannot_cross_outside_gap_to_another_valid_room():
    floors=[[[0,0],[2,0],[2,4],[0,4]],[[3,0],[6,0],[6,4],[3,4]]]
    r=c.sweep([box(1)],[3,0],[],floors=floors)
    assert r['delta'][0]==pytest.approx(.7,abs=2e-5)
    assert r['hit']=='__floor__'


def test_legacy_outside_can_return_inside_but_cannot_make_a_new_outside_pose():
    assert c.sweep([box(4.5)],[-1,0],[],floors=SQUARE)['delta']==[-1,0]
    assert c.sweep([box(4.5)],[.5,0],[],floors=SQUARE)['delta']==[0,0]


def test_legacy_return_cannot_cross_a_whole_room_and_outside_gap_into_another():
    floors=[[[0,0],[2,0],[2,4],[0,4]],[[3,0],[6,0],[6,4],[3,4]]]
    r=c.sweep([box(-.5)],[5,0],[],floors=floors)
    assert r['hit']=='__floor__' and r['delta'][0]==pytest.approx(2.2,abs=2e-5)


def test_missing_floor_uses_closed_actual_wall_outline_not_a_bounding_rectangle():
    p=NOTCH[0]
    walls=[dict(wall_id=str(i),start=a,end=b) for i,(a,b) in enumerate(zip(p,p[1:]+p[:1]))]
    assert not c.fits_floor([box(2,2,w=2,d=.5)],[0,0],c.floors_from(dict(walls=walls)))


def test_wall_ends_that_miss_by_under_a_millimetre_still_close_the_whole_house():
    # 벽을 옮기면 끝점이 3자리 반올림으로 0.4 mm쯤 어긋난다: 그 방이 바닥에서 빠지면 안 된다
    walls=[dict(wall_id='l',start=[0,0],end=[2,0]),dict(wall_id='m',start=[2,0],end=[2,4]),
           dict(wall_id='t',start=[2,4],end=[0,4]),dict(wall_id='f',start=[0,4],end=[0,0]),
           dict(wall_id='rb',start=[2.0004,0],end=[4,0]),dict(wall_id='rr',start=[4,0],end=[4,4]),
           dict(wall_id='rt',start=[4,4],end=[2.0004,4])]
    assert c.fits_floor([box(3,2)],[0,0],c.floors_from(dict(walls=walls)))


def test_python_and_web_boundary_results_are_identical():
    cases=[dict(movers=[box()],delta=[8,0],obs=[],floors=SQUARE),
           dict(movers=[box(1,.5)],delta=[2,2],obs=[],floors=NOTCH),
           dict(movers=[box(4.5)],delta=[-1,0],obs=[],floors=SQUARE)]
    uri=(Path(__file__).resolve().parents[2]/'apps/web/js/collide.js').as_uri()
    script=f'import {{sweep}} from {json.dumps(uri)};const cases={json.dumps(cases)};console.log(JSON.stringify(cases.map(c=>sweep(c.movers,c.delta,c.obs,{{floors:c.floors}}))));'
    out=subprocess.run(['node','--input-type=module','-e',script],capture_output=True,text=True,check=True)
    web=json.loads(out.stdout)
    for case,actual in zip(cases,web):
        py=c.sweep(case['movers'],case['delta'],case['obs'],floors=case['floors'])
        assert actual['hit']==py['hit'] and actual['by']==py['by']
        assert actual['delta']==pytest.approx(py['delta'],abs=1e-9)
