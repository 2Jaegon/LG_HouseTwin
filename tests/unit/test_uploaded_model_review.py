"""모델 표현 검토는 공식 본체를 보존하고 현재 표현 외곽으로도 배치 여부를 검증한다."""
import copy
import json
import math

import pytest
from core import model_datum as md
from core.models import Product, Room, Wall, ScannedDims, MeasuredDims, RoomObject, BBox, Zone
from core.service import Catalog, Service, Invalid
from recommender.fit import FitConfig, Verdict
from recommender.finder import Conditions
from recommender.pose import Pose, PoseResult

SKU = "AS155GWDL"
SOURCE = "https://www.lge.co.kr/air-purifier/as155gwdl"


@pytest.fixture
def review(tmp_path, monkeypatch):
    value = {"state":"check","code":"uploaded_model_envelope","label":"모델 표현 외형 검토 필요",
             "official_dims_mm":{"w":240,"h":997,"d":240},"model_bbox_mm":{"w":266,"h":997,"d":266},
             "delta_mm":{"w":26,"h":0,"d":26},"source_url":SOURCE,"raw_sha256":"a"*64}
    monkeypatch.setattr(md, "_boxes", lambda: {SKU:dict(value["model_bbox_mm"])})
    handoff = tmp_path / "handoff.json"
    handoff.write_text(json.dumps({"models":{SKU:{"model_review":value}}}), encoding="utf-8")
    monkeypatch.setattr(md, "HANDOFF", handoff)
    return value


@pytest.fixture
def product():
    return Product(sku=SKU,name="모델 외형 검토용 fixture",category="air_purifier",zone_fit=["living"],install_type="freestanding",
                   product_dims_mm={"w":240,"h":997,"d":240},clearance_mm={"side":0,"top":0,"back":0},
                   source_url=SOURCE,source_checked_at="2026-12-07",sale_status="ACTIVE",price_krw=1000000,
                   cmf_options=[{"color":None}])


@pytest.fixture
def room():
    corners=[(0,0),(4,0),(4,4),(0,4)]
    return Room(floor=corners,walls=[Wall(wall_id=f"w{i+1}",start=a,end=corners[(i+1)%4],
                 scanned=ScannedDims(length_m=4,height_m=3),measured=MeasuredDims(length_m=4,height_m=3,depth_m=1)) for i,a in enumerate(corners)])


@pytest.fixture
def service(tmp_path, product, room, monkeypatch):
    path=tmp_path / "products.json";path.write_text(json.dumps({"products":[product.model_dump()]}),encoding="utf-8")
    svc=Service(storage=tmp_path / "st",catalog=Catalog([path]),fit_cfg=FitConfig(margin_scanned_mm=0,margin_measured_mm=0,scanned_max_conditional=False))
    monkeypatch.setattr(svc,"get_room",lambda pid:room)
    return svc


def zone(w,depth=.8):
    return Zone(zone_id="zone",purpose="living",wall_ids=["w1"],polygon_m=[(0,0),(w,0),(w,depth),(0,depth)])


def test_review_lookup_is_a_copy_and_does_not_turn_metadata_into_installation_approval(review):
    got=md.review_for(SKU)
    assert got==review
    got["state"]="pass"
    assert md.review_for(SKU)["state"]=="check"
    assert md.review_for("unreviewed") is None


def test_union_preserves_official_product_and_axis_basis_does_not_rotate_or_shrink(review, product):
    before=product.model_dump()
    visual,shift=md.review_product(product)
    assert visual.product_dims_mm.model_dump()=={"w":266,"h":997,"d":266} and shift==pytest.approx(.013)
    assert product.model_dump()==before
    review["code"]="axis_basis_review_required";review["model_bbox_mm"]={"w":422,"h":800,"d":710}
    original=product.model_copy(update={"product_dims_mm":product.product_dims_mm.model_copy(update={"w":710,"h":800,"d":422})})
    union,shift=md.review_product(original)
    assert union.product_dims_mm.model_dump()=={"w":710,"h":800,"d":710} and shift==pytest.approx(.144)


@pytest.mark.parametrize("width,expected",[(.25,Verdict.NO_FIT),(.3,Verdict.CONDITIONAL)])
def test_zone_fit_checks_visual_union_and_keeps_official_placement_size(review, product, room, service, width, expected):
    result=service._model_fit(room,zone(width),product)
    assert result.verdict==expected
    assert result.dims["width"].required_mm==266
    assert any("모델" in x and SOURCE in x for x in result.notes)
    if expected==Verdict.NO_FIT:
        assert result.placement is None
    else:
        assert result.placement["size_m"]==[.24,.997,.24]
        assert result.placement["center_xz"][1]==pytest.approx(.12,abs=1e-4)
    assert product.product_dims_mm.w==240


def test_unknown_official_dimension_is_never_filled_from_a_model_bbox(review, product, room, service):
    unknown=product.model_copy(update={"product_dims_mm":product.product_dims_mm.model_copy(update={"w":None})})
    assert service._model_fit(room,zone(.3),unknown).verdict==Verdict.UNKNOWN


@pytest.mark.parametrize("concave",[False,True])
def test_reviewed_zone_keeps_the_whole_visual_polygon_inside_even_if_measured_depth_is_larger(review, product, room, service,concave):
    z=zone(.3,.25)
    if concave:
        z=z.model_copy(update={"polygon_m":[(0,0),(.4,0),(.4,.8),(.25,.8),(.25,.2),(.15,.2),(.15,.8),(0,.8)]})
    result=service._model_fit(room,z,product)
    assert result.verdict==Verdict.NO_FIT and result.placement is None
    assert any("모델" in note and "영역" in note for note in result.notes)


@pytest.mark.parametrize("angle",[0,.17,.777,1.2,2.6])
def test_rotated_review_zone_does_not_mistake_dto_rounding_for_boundary_escape(review,product,room,service,angle):
    def rotate(q):
        return (2+q[0]*math.cos(angle)-q[1]*math.sin(angle),2+q[0]*math.sin(angle)+q[1]*math.cos(angle))
    turned=room.model_copy(update={"floor":[rotate(q) for q in room.floor],
        "walls":[w.model_copy(update={"start":rotate(w.start),"end":rotate(w.end)}) for w in room.walls]})
    z=zone(.3)
    z=z.model_copy(update={"polygon_m":[rotate(q) for q in z.polygon_m]})
    result=service._model_fit(turned,z,product)
    assert result.verdict==Verdict.CONDITIONAL and result.placement
    assert result.placement["size_m"]==[.24,.997,.24]


def test_free_pose_includes_own_front_and_retains_nominal_pose_and_size(review, product, room, service):
    obstacle=RoomObject(object_id="obstacle",category="cabinet",bbox_m=BBox(w=.24,h=.997,d=.24),position=(1.25,.4985,1),yaw_rad=0)
    blocked=room.model_copy(update={"objects":[obstacle]})
    pose=Pose((1,1),0)
    result=service._judge(blocked,{"scene_state":{"placements":[]}},product,pose)
    assert result.verdict==Verdict.NO_FIT
    assert result.pose==pose and result.size_m==(.24,.997,.24)
    assert max(x for x,z in result.footprint)==pytest.approx(1.146)
    assert any(r["code"]=="model_review" and SOURCE in str(r) for r in result.reasons)


def test_products_without_review_keep_existing_geometry_behavior(review, product, room, service):
    other=product.model_copy(update={"sku":"unreviewed"})
    visual,shift=md.review_product(other)
    assert visual is other and shift==0
    result=service._judge(room,{"scene_state":{"placements":[]}},other,Pose((1,1),0))
    assert result.verdict==Verdict.FIT and not result.reasons


@pytest.mark.parametrize("old",["fit","unknown","no_fit"])
def test_final_rejudge_caps_children_after_cabinet_sync_and_keeps_worse_verdict(review, product, room, service, monkeypatch, old):
    x={"placement_id":"child","sku":SKU,"center_xz":[1,1],"size_m":[.24,.997,.24],"yaw_rad":0,"base_m":0,"in_cab":"host"}
    p={"scene_state":{"placements":[x]}}
    monkeypatch.setattr(service,"_runs_sync",lambda *a:None)
    monkeypatch.setattr(service,"_slot_covers",lambda *a:None)
    monkeypatch.setattr(service,"_sync_hoods",lambda *a:None)
    def sync(*args):
        x.update(verdict=old,reasons=[{"code":"cabinet","label":"fixture","verdict":old}])
    monkeypatch.setattr(service,"_cabinets_sync",sync)
    monkeypatch.setattr(service,"_judge",lambda *a,**kw:PoseResult(Verdict.FIT,Pose((1,1),0),size_m=(.24,.997,.24)))
    service._rejudge_all(room,p)
    assert x["verdict"]==("conditional" if old=="fit" else old)
    assert x["model_review"]["state"]=="check"
    assert any(r["code"]=="model_review" for r in x["reasons"])
    assert x["env_m"]=={"front":.026,"left":.013,"right":.013}


def test_zone_api_wrappers_and_recommendations_do_not_bypass_review(review, product, room, service, monkeypatch):
    z=zone(.3)
    monkeypatch.setattr(service,"_zone_model",lambda *a:z)
    monkeypatch.setattr(service,"get_zone",lambda *a:z.model_dump())
    monkeypatch.setattr(service,"list_zones",lambda *a:[z.model_dump()])
    assert service.check_fit("pid","zone",SKU)["verdict"]=="conditional"
    recommended=service.recommend("pid","zone")["items"]
    assert recommended[0]["fit"]["verdict"]=="conditional"
    assert recommended[0]["product"]["product_dims_mm"]["w"]==240
    found=service.find(Conditions(category="air_purifier"),"pid","zone")["items"]
    assert found[0]["fit"]["verdict"]=="conditional"
    assert found[0]["product"]["product_dims_mm"]["w"]==240


def test_typed_finder_checks_model_union_and_reports_its_source(review, product, service):
    assert service.find(Conditions(category="air_purifier",space_w=250,space_h=1200,space_d=300,fits_only=True))["items"]==[]
    result=service.find(Conditions(category="air_purifier",space_w=300,space_h=1200,space_d=300))["items"][0]
    assert result["fit"]["verdict"]=="conditional" and result["fit"]["source"]=="typed"
    assert result["product"]["product_dims_mm"]["w"]==240
    assert any("모델" in str(x) and SOURCE in str(x) for x in result["fit"].get("notes",[]))


def test_reading_preexisting_zone_placements_exposes_review_and_env_without_changing_body(review, product, room, service, monkeypatch):
    x={"placement_id":"old","sku":SKU,"zone_id":"zone","center_xz":[1,1],"yaw_rad":0,"size_m":[.24,.997,.24],"verdict":"fit","reasons":[]}
    p={"project_id":"pid","share_token":"fixture","scene_state":{"placements":[x]}}
    monkeypatch.setattr(service.db,"get",lambda *args:copy.deepcopy(p))
    out=service.get_project("pid")["scene_state"]["placements"][0]
    assert out["verdict"]=="conditional" and out["model_review"]["raw_sha256"]=="a"*64
    assert out["env_m"]["front"]==.026 and out["size_m"]==[.24,.997,.24]
