"""Exact TV support footprints do not replace full-body collision or hardware verification."""
import importlib
import json
import math
import shutil
from pathlib import Path

import pytest

from core.models import BBox, Product, Room, RoomObject, ScannedDims, Wall
from recommender.fit import Verdict
from recommender.pose import Pose, check_pose

ROOT = Path(__file__).resolve().parents[2]
PRODUCTS = {p["sku"]: Product.model_validate(p) for p in json.loads((ROOT/"data/catalog/products.json").read_text(encoding="utf8"))["products"]}


def api():
    return importlib.import_module("recommender.tv_installation")


def room(objects=()):
    pts = [(0,0),(5,0),(5,5),(0,5)]
    return Room(walls=[Wall(wall_id=str(i), start=p, end=pts[(i+1)%4], thickness_m=.1,
                           scanned=ScannedDims(length_m=5,height_m=3)) for i,p in enumerate(pts)], objects=list(objects))


HOST = {"id":"tvstand", "center_xz":[2.,2.], "yaw_rad":0., "w":1.2, "d":.4, "top_m":.5}
POSE = Pose((2.,2.),math.pi/2)


def answer(value=None, confirmed=None, verified_by="technician"):
    return {"value":value,"confirmed":confirmed,"verified_by":verified_by}


def check(report, key):
    return next(c for c in report["checks"] if c["type"] == key)


def test_65inch_stand_fits_1200mm_support_without_shrinking_screen():
    p = PRODUCTS["65QNED65BBA"]
    out = check_pose(room(),p,POSE,host=HOST)
    assert out.verdict == Verdict.CONDITIONAL, out.reasons
    assert out.size_m == (1.447,.901,.269)
    assert not any(c["code"] == "surface_overhang" for c in out.reasons)


def test_narrow_support_is_still_blocked():
    out=check_pose(room(),PRODUCTS["65QNED65BBA"],POSE,host={**HOST,"w":1.184})
    assert out.verdict == Verdict.NO_FIT
    assert any(c["code"] == "surface_overhang" for c in out.reasons)


def test_overhanging_screen_still_collides_outside_footprint():
    cabinet=RoomObject(object_id="screen-wing",category="storage",bbox_m=BBox(w=.06,h=1.8,d=.2),position=(2.68,.9,2.))
    out=check_pose(room([cabinet]),PRODUCTS["65QNED65BBA"],POSE,host=HOST)
    assert out.verdict == Verdict.NO_FIT
    assert any(c["code"]=="overlaps_object" and c["ref"]=="screen-wing" for c in out.reasons)


def test_wall_sku_keeps_wall_body_and_does_not_gain_a_stand():
    p=PRODUCTS["OLED65C5ENA"]
    assert api().determine_mode(p)=="wall"
    assert api().support_footprint(p) is None
    assert p.product_dims_mm.d==45


def test_stand_footprint_requires_verified_datum_and_single_configuration():
    assert api().support_footprint(PRODUCTS["65QNED65BBA"])==pytest.approx((1.185,.269))
    assert api().support_footprint(PRODUCTS["115QNED90BS"]) is None
    unlisted=PRODUCTS["65QNED65BBA"].model_copy(update={"sku":"UNKNOWN-TV"})
    assert api().support_footprint(unlisted) is None


def test_unknown_mode_does_not_silently_choose_stand():
    p=PRODUCTS["65QNED65BBA"].model_copy(update={"sku":"UNKNOWN-TV","name":"TV","source_url":None})
    assert api().determine_mode(p) is None
    report=api().evaluate_tv_installation(p.sku)
    assert report["status"]=="conditional" and report["final_approval"] is False
    assert check(report,"tv_installation_mode")["status"]=="pending"


@pytest.mark.parametrize("load,status",[(14.0,"no_fit"),(14.1,"fit"),(20.0,"fit"),(None,"pending"),(True,"pending"),(float("nan"),"pending")])
def test_stand_load_checks_model_mass_and_keeps_unknowns(load,status):
    report=api().evaluate_tv_installation("65QNED65BBA",answers={"tv_support_load":answer(load)})
    assert check(report,"tv_support_load")["status"]==status
    assert check(report,"tv_support_load")["required"]==14.1
    assert report["final_approval"] is False


def test_customer_positive_load_is_not_technician_confirmation():
    report=api().evaluate_tv_installation("65QNED65BBA",answers={"tv_support_load":answer(30,verified_by="customer")})
    assert check(report,"tv_support_load")["status"]=="pending"
    assert report["status"]=="conditional"


def test_wall_bracket_vesa_mismatch_and_capacity_are_separate():
    report=api().evaluate_tv_installation("OLED65C5ENA",answers={"tv_bracket_vesa_w":answer(400),"tv_bracket_vesa_h":answer(200),"tv_bracket_load":answer(16.5)})
    assert check(report,"tv_bracket_vesa_w")["status"]=="no_fit"
    assert check(report,"tv_bracket_vesa_h")["status"]=="fit"
    assert check(report,"tv_bracket_load")["status"]=="no_fit"
    assert check(report,"tv_wall_fixing")["status"]=="pending"


def test_115inch_ambiguous_height_is_not_selected_from_model():
    report=api().evaluate_tv_installation("115QNED90BS")
    assert check(report,"tv_stand_configuration")["status"]=="pending"
    assert report["status"]=="conditional"


def test_mode_switch_does_not_reuse_other_model_geometry():
    report=api().evaluate_tv_installation("OLED65C5ENA",mode="stand")
    assert check(report,"tv_installation_mode")["status"]=="pending"
    assert report["status"]=="conditional"


def test_tv_check_source_and_public_question_contract():
    report=api().evaluate_tv_installation("OLED65C5ENA")
    assert report["supported"] is True
    for row in report["checks"]:
        assert {"type","status","input","required","unit","method","input_type","source_url","source_checked_at","final_approval"} <= row.keys()
        assert row["source_url"].startswith("https://www.lge.co.kr/")
        assert row["source_checked_at"]=="2026-12-16"
    assert {q["type"] for q in report["questions"]} >= {"tv_bracket_vesa_w","tv_bracket_load","tv_wall_fixing"}


def test_changed_active_model_mapping_does_not_reuse_old_stand_datum(tmp_path,monkeypatch):
    module=api()
    row=module.load_tv_installation()["models"]["65QNED65BBA"]
    file=row["stand_geometry"]["file"]
    shutil.copyfile(module.MODELS/file,tmp_path/file)
    (tmp_path/"index.json").write_text(json.dumps({"models":{"65QNED65BBA":{"file":"different.glb"}}}),encoding="utf8")
    monkeypatch.setattr(module,"MODELS",tmp_path)
    assert module.support_footprint(PRODUCTS["65QNED65BBA"]) is None


def test_changed_glb_bytes_or_official_body_dimensions_do_not_relax_support(tmp_path,monkeypatch):
    module=api()
    row=module.load_tv_installation()["models"]["65QNED65BBA"]
    file=row["stand_geometry"]["file"]
    (tmp_path/file).write_bytes(b"new model bytes")
    (tmp_path/"index.json").write_text(json.dumps({"models":{"65QNED65BBA":{"file":file}}}),encoding="utf8")
    monkeypatch.setattr(module,"MODELS",tmp_path)
    assert module.support_footprint(PRODUCTS["65QNED65BBA"]) is None
    monkeypatch.undo()
    p=PRODUCTS["65QNED65BBA"]
    assert module.support_footprint(p.model_copy(update={"product_dims_mm":p.product_dims_mm.model_copy(update={"w":1500})})) is None


def test_all_exact_tv_records_keep_traceable_mode_and_unapproved_site_checks():
    module=api()
    rows=module.load_tv_installation()["models"]
    assert len(rows)==35
    for sku,row in rows.items():
        assert row["source_url"].startswith("https://www.lge.co.kr/")
        assert module.determine_mode(PRODUCTS[sku]) in ("stand","wall")
        report=module.evaluate_tv_installation(sku)
        assert report["status"]=="conditional" and report["unknowns"] and report["final_approval"] is False
        footprint=module.support_footprint(PRODUCTS[sku])
        if row["catalog_mode"]=="stand" and sku!="115QNED90BS":
            assert footprint==pytest.approx(tuple(v/1000 for v in row["stand_footprint_mm"]))
        else:
            assert footprint is None


def test_technician_negative_fixing_blocks_while_customer_positive_does_not_approve():
    blocked=api().evaluate_tv_installation("OLED65C5ENA",answers={"tv_wall_fixing":answer(confirmed=False)})
    assert blocked["status"]=="no_fit"
    pending=api().evaluate_tv_installation("OLED65C5ENA",answers={"tv_wall_fixing":answer(confirmed=True,verified_by="customer")})
    assert check(pending,"tv_wall_fixing")["status"]=="pending"
    confirmed=api().evaluate_tv_installation("OLED65C5ENA",answers={"tv_wall_fixing":answer(confirmed=True)})
    assert check(confirmed,"tv_wall_fixing")["status"]=="fit"
    assert check(confirmed,"tv_ventilation_service")["status"]=="pending"
