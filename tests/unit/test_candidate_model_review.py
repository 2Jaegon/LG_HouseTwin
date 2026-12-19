"""장 자체 설치 보고가 적합이어도 자식 가전의 외형 미확인을 소거하지 않는다."""
from copy import deepcopy

import pytest
from core.models import Room
from core.service import Service


@pytest.mark.parametrize("verdict,host_kind,status", [
    ("conditional", "cooktop_base", "check"),
    ("unknown", "cooktop_base", "check"),
    ("no_fit", "cooktop_base", "blocked"),
    ("conditional", "base", "blocked"),
    ("conditional", None, "blocked"),
])
def test_candidate_preserves_child_model_review_and_never_promotes_known_failure(
        tmp_path, monkeypatch, verdict, host_kind, status):
    svc=Service(storage=tmp_path/'st')
    review={'state':'check','code':'uploaded_model_envelope','label':'공식 본체와 첨부 외곽 기준 확인',
            'source_url':'https://www.lge.co.kr/induction-ranges/bei3hrble',
            'official_dims_mm':{'w':575,'h':59,'d':515},'model_bbox_mm':{'w':600,'h':59,'d':515}}
    child={'placement_id':'c1','sku':'BEI3HRBLE','in_cab':'host','size_m':[.575,.059,.515],
           'center_xz':[2,2],'yaw_rad':0,'verdict':verdict,'model_review':review}
    monkeypatch.setattr(svc,'_candidate_placements',lambda *_:[child])
    monkeypatch.setattr(svc,'_kitchen_install_review',lambda *a,**k:{'status':'pass','checks':[],
                         'blocked_reasons':[],'construction_review':[]})
    placements = [child]
    if host_kind:
        placements.append({"placement_id": "host", "cab": {"kind": host_kind}})
    p = {"scene_state": {"placements": placements}}
    res={'blocking':[],'reports':[{'issues':[],'fit':[{'verdict':'fit','label':'호스트 장','summary':'장 규격 적합'}]}]}
    before=deepcopy((p,res))
    result=svc._candidate_assessment(Room(walls=[]),p,{},res)
    installation=result['installation']
    assert installation['status']==status
    checks=[c for c in installation['checks'] if c['code']=='model_review']
    assert len(checks)==1 and checks[0]['status']=='check'
    assert checks[0]['label']==review['label'] and checks[0]['source_url']==review['source_url']
    if host_kind != "cooktop_base":
        assert any("전용 장" in reason for reason in installation["blocked_reasons"])
    assert (p,res)==before
