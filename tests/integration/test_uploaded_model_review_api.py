"""검토 필요 모델의 자유 미리보기·실제 적용·영역 추천을 기존 API로 검증한다."""
import json
import pytest
from fastapi.testclient import TestClient
from api import main
from core import model_datum as md
from core.models import Room
from core.service import Catalog, Service
from recommender.fit import FitConfig

SKU = "AS155GWDL"
SOURCE = "https://www.lge.co.kr/air-purifier/as155gwdl"


@pytest.fixture
def home(tmp_path,monkeypatch):
    review={"state":"check","code":"uploaded_model_envelope","label":"모델 표현 외형 검토 필요",
            "official_dims_mm":{"w":240,"h":997,"d":240},"model_bbox_mm":{"w":266,"h":997,"d":266},
            "delta_mm":{"w":26,"h":0,"d":26},"source_url":SOURCE,"raw_sha256":"b"*64}
    manifest=tmp_path / "handoff.json";manifest.write_text(json.dumps({"models":{SKU:{"model_review":review}}}),encoding="utf-8")
    monkeypatch.setattr(md,"HANDOFF",manifest)
    monkeypatch.setattr(md,"_boxes",lambda:{SKU:{"w":266,"h":997,"d":266}})
    path=tmp_path / "products.json"
    path.write_text(json.dumps({"products":[{"sku":SKU,"name":"검토 모델 API fixture","category":"air_purifier","zone_fit":["living"],
        "install_type":"freestanding","product_dims_mm":{"w":240,"h":997,"d":240},"clearance_mm":{"side":0,"back":0,"top":0},
        "source_url":SOURCE,"source_checked_at":"2026-12-07","sale_status":"ACTIVE","price_krw":1000000,"cmf_options":[{}]}]}),encoding="utf-8")
    svc=Service(storage=tmp_path / "st",catalog=Catalog([path]),fit_cfg=FitConfig(margin_scanned_mm=0,margin_measured_mm=0,scanned_max_conditional=False))
    pid=svc.create_project_from_usdz((main.config.ROOT / "data/samples/synthetic_room.usdz").read_bytes(),"sample.usdz")["project_id"]
    corners=[(0,0),(4,0),(4,4),(0,4)]
    svc._save_room(pid,Room.model_validate({"floor":corners,"walls":[{"wall_id":f"w{i+1}","start":a,"end":corners[(i+1)%4],
        "scanned":{"length_m":4,"height_m":3},"measured":{"length_m":4,"height_m":3,"depth_m":1}} for i,a in enumerate(corners)]}))
    main.app.dependency_overrides[main.get_service]=lambda:svc
    try:
        yield TestClient(main.app),svc,pid
    finally:
        main.app.dependency_overrides.clear()


def test_free_preview_apply_and_reread_keep_review_source_and_official_body(home):
    c,svc,pid=home
    body={"sku":SKU,"center_xz":[1,1],"yaw_rad":0,"snap":False,"slot":False}
    preview=c.post(f"/api/projects/{pid}/pose-check",json=body)
    assert preview.status_code==200,preview.text
    p=preview.json()
    assert p["verdict"]=="conditional" and p["size_m"]==[.24,.997,.24]
    assert any(r["code"]=="model_review" and r["source"]["source_url"]==SOURCE for r in p["reasons"])
    placed=c.post(f"/api/projects/{pid}/placements",json=body)
    assert placed.status_code==200,placed.text
    x=placed.json()["placement"]
    assert x["verdict"]=="conditional" and x["model_review"]["state"]=="check"
    assert x["size_m"]==[.24,.997,.24] and x["env_m"]=={"front":.026,"left":.013,"right":.013}
    again=c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"][0]
    assert again["model_review"]["raw_sha256"]=="b"*64
    assert len([r for r in again["reasons"] if r["code"]=="model_review"])==1
    assert svc.catalog.get(SKU).product_dims_mm.w==240


def test_zone_too_small_for_visual_union_is_rejected_while_larger_zone_is_conditional(home):
    c,svc,pid=home
    def region(width):
        r=c.post(f"/api/projects/{pid}/zones",json={"purpose":"living","polygon_m":[[0,0],[width,0],[width,.8],[0,.8]],"wall_ids":["w1"]})
        assert r.status_code==201,r.text
        return r.json()["zone_id"]
    small=region(.25)
    fit=c.get(f"/api/projects/{pid}/zones/{small}/recommendations",params={"category":"air_purifier"}).json()["items"][0]["fit"]
    assert fit["verdict"]=="no_fit" and fit["dims"]["width"]["required_mm"]==266
    assert any("모델" in n and SOURCE in n for n in fit["notes"])
    refused=c.post(f"/api/projects/{pid}/placements",json={"sku":SKU,"zone_id":small})
    assert refused.status_code==422 and "모델" in refused.text
    assert svc.get_project(pid)["scene_state"]["placements"]==[]
    large=region(.3)
    placed=c.post(f"/api/projects/{pid}/placements",json={"sku":SKU,"zone_id":large})
    assert placed.status_code==200,placed.text
    assert placed.json()["fit"]["verdict"]=="conditional"
    x=placed.json()["scene_state"]["placements"][0]
    assert x["zone_id"]==large and x["size_m"]==[.24,.997,.24]
    assert x["verdict"]=="conditional" and x["model_review"]["source_url"]==SOURCE
