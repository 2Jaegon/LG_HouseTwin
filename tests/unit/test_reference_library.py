"""팀원이 모은 내부 디자인 레퍼런스 묶음(ZIP) 들여오기 (core/reference_library.py, docs/hauni-flow/REFERENCE_PLAN.md L0).

- 사진·목록·태그는 git이 아니라 DB에 넣는다 (SQLite·Postgres 어느 쪽이든 같은 문서 저장소).
- 사진은 내부 참고용이다. 고객에게 가는 목록에는 사진·출처·저자가 없고, 지금 고객 갤러리에도 섞이지 않는다.
- 묶음은 믿지 않는다: 판 번호·개수·경로·파일 종류·체크섬이 맞을 때만 넣고, 하나라도 틀리면 아무것도 넣지 않는다.
"""
import hashlib
import json
import zipfile

import pytest

from core.service import Invalid, Service

TOP = "Hauni_internal_design_library_test"


def webp(seed: bytes) -> bytes:
    body = b"WEBPVP8 " + seed * 8
    return b"RIFF" + len(body).to_bytes(4, "little") + body


def item(ref_id, room, tags, **kw):
    return {
        "id": ref_id, "room": room, "title": f"{ref_id} 제목",
        "source_page": f"https://example.invalid/photos/{ref_id}", "source_image": f"https://example.invalid/img/{ref_id}.jpg",
        "creator": "찍은 사람", "creator_url": "https://example.invalid/who", "attribution": "by 찍은 사람",
        "files": {"thumbnail": f"01_images/{room}/thumbs/{ref_id}.thumb.webp", "detail": f"01_images/{room}/details/{ref_id}.webp"},
        "palette": ["#f3efe7", "#a8845e"], "image_type": "unverified_photo_or_render", "reference_scope": "room",
        "origin_batch": "initial_recent", "web_display_allowed": False,
        "usage": {"reference_visibility": "internal_only", "public_image_display": False},
        "source_rights": {"status": "permission_not_verified", "license": None, "web_display_allowed": False},
        "tags": {"reviewed": [{"id": t, "label": t, "category": c, "scope": "whole_reference", "target_part": None} for t, c in tags],
                 "candidates": [{"id": "modern", "label": "모던", "category": "style", "status": "candidate_needs_visual_check"}]},
        "component_annotations": [], "asset_bindings": [], **kw}


ITEMS = [item("nr_a", "kitchen", [("white", "color"), ("wood_look", "surface_appearance")]),
         item("fl_b", "living", [("sofa", "furniture_detail")])]


def make_zip(path, items=ITEMS, *, schema="2.0-internal", count=None, photos=None, checksums=True, extra=None):
    """photos: {묶음 안 경로: bytes}로 사진을 바꿔 넣는다 (없으면 정상 webp)."""
    files = {}
    for it in items:
        for key in ("thumbnail", "detail"):
            files[it["files"][key]] = webp(f"{it['id']}-{key}".encode())
    files.update(photos or {})
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(f"{TOP}/02_catalog/manifest.json", json.dumps({
            "schema_version": schema, "library_version": "test-v1", "public_image_display": False,
            "count": len(items) if count is None else count, "items": items}, ensure_ascii=False))
        for it in items:
            z.writestr(f"{TOP}/02_catalog/items/{it['id']}.json", "\ufeff" + json.dumps(it, ensure_ascii=False))
        for name, data in files.items():
            if data is not None:
                z.writestr(f"{TOP}/{name}", data)
        if checksums:
            z.writestr(f"{TOP}/06_quality/checksums.json", json.dumps({n: hashlib.sha256(d).hexdigest() for n, d in files.items() if d is not None}))
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return path


@pytest.fixture
def svc(tmp_path):
    return Service(storage=tmp_path / "st")


@pytest.fixture
def pack(tmp_path):
    return make_zip(tmp_path / "lib.zip")


def test_import_puts_items_tags_and_photos_in_the_db(svc, pack):
    out = svc.import_reference_library(pack)
    assert out == {"count": 2, "rooms": {"kitchen": 1, "living": 1}, "photos": 4, "annotated": 0, "library_version": "test-v1"}
    lib = svc.reference_library()
    assert [i["id"] for i in lib["items"]] == ["fl_b", "nr_a"]
    a = lib["items"][1]
    assert a["room"] == "kitchen" and a["tags"] == ["white", "wood_look"] and a["candidates"] == ["modern"]
    assert svc.reference_library_photo("nr_a", "detail") == (webp(b"nr_a-detail"), "image/webp")
    assert svc.reference_library_photo("nr_a", "thumb") == (webp(b"nr_a-thumbnail"), "image/webp")


def test_nothing_is_written_outside_the_db(svc, pack):
    svc.import_reference_library(pack)
    assert not [p for p in svc.root.rglob("*") if p.suffix.lower() in (".webp", ".jpg", ".png")]


def test_importing_again_replaces_instead_of_duplicating(svc, pack, tmp_path):
    svc.import_reference_library(pack)
    changed = [item("nr_a", "kitchen", [("black", "color")]), ITEMS[1]]
    svc.import_reference_library(make_zip(tmp_path / "v2.zip", changed))
    lib = svc.reference_library()
    assert len(lib["items"]) == 2 and lib["items"][1]["tags"] == ["black"]


def test_library_survives_a_restart(svc, pack):
    svc.import_reference_library(pack)
    again = Service(storage=svc.root)
    assert len(again.reference_library()["items"]) == 2
    assert again.reference_library_photo("fl_b", "thumb")[0] == webp(b"fl_b-thumbnail")


def test_filter_by_room_and_tags(svc, pack):
    svc.import_reference_library(pack)
    assert [i["id"] for i in svc.reference_library(room="kitchen")["items"]] == ["nr_a"]
    assert [i["id"] for i in svc.reference_library(tags=["white", "wood_look"])["items"]] == ["nr_a"]
    assert svc.reference_library(tags=["white", "sofa"])["items"] == []  # 적은 태그를 모두 가진 것만
    with pytest.raises(Invalid):
        svc.reference_library(room="garage")


def test_customer_list_has_no_photo_source_or_author(svc, pack):
    svc.import_reference_library(pack)
    lib = svc.reference_library()
    for it in lib["items"]:
        assert set(it) == {"id", "room", "scope", "image_type", "tags", "candidates", "palette", "annotated"}
    text = json.dumps(lib, ensure_ascii=False)
    for word in ("source_page", "source_image", "example.invalid", "01_images", "찍은 사람", "attribution", "creator", "제목", "thumbnail"):
        assert word not in text
    assert lib["public_image_display"] is False


def test_source_and_rights_are_kept_for_internal_tracking(svc, pack):
    svc.import_reference_library(pack)
    src = svc.reference_library_source("nr_a")
    assert src["source_page"] == "https://example.invalid/photos/nr_a" and src["rights"]["status"] == "permission_not_verified"
    assert src["web_display_allowed"] is False
    with pytest.raises(KeyError):
        svc.reference_library_source("nope")


def test_library_items_never_join_the_customer_reference_gallery(svc, pack):
    before = [r["id"] for r in svc.references()["references"]]
    svc.import_reference_library(pack)
    assert [r["id"] for r in svc.references()["references"]] == before


def test_unknown_photo_is_none(svc, pack):
    svc.import_reference_library(pack)
    assert svc.reference_library_photo("nope", "detail") is None
    with pytest.raises(Invalid):
        svc.reference_library_photo("nr_a", "original")


@pytest.mark.parametrize("why, kw", [
    ("판 번호가 다르다", {"schema": "1.0"}),
    ("개수가 목록과 다르다", {"count": 3}),
    ("사진 파일이 없다", {"photos": {"01_images/kitchen/details/nr_a.webp": None}}),
    ("webp가 아니다", {"photos": {"01_images/kitchen/details/nr_a.webp": b"<html>not an image</html>"}}),
    ("사진이 너무 크다", {"photos": {"01_images/kitchen/details/nr_a.webp": webp(b"x" * 300_000)}}),
])
def test_a_broken_package_imports_nothing(svc, tmp_path, why, kw):
    with pytest.raises(Invalid):
        svc.import_reference_library(make_zip(tmp_path / "bad.zip", **kw))
    assert svc.reference_library()["items"] == [], why


def test_photo_path_must_stay_inside_the_package_images(svc, tmp_path):
    bad = item("nr_x", "kitchen", [], files={"thumbnail": "../outside.webp", "detail": "01_images/kitchen/details/nr_x.webp"})
    with pytest.raises(Invalid):
        svc.import_reference_library(make_zip(tmp_path / "bad.zip", [bad], extra={"outside.webp": webp(b"o")}))
    assert svc.reference_library()["items"] == []


def test_checksum_mismatch_is_rejected(svc, tmp_path):
    p = make_zip(tmp_path / "lib.zip", checksums=False,
                 extra={f"{TOP}/06_quality/checksums.json": json.dumps({"01_images/kitchen/details/nr_a.webp": "0" * 64})})
    with pytest.raises(Invalid):
        svc.import_reference_library(p)
    assert svc.reference_library()["items"] == []


def test_item_with_a_room_we_do_not_know_is_rejected(svc, tmp_path):
    with pytest.raises(Invalid):
        svc.import_reference_library(make_zip(tmp_path / "bad.zip", [item("nr_g", "garage", [])]))


def test_a_folder_that_was_unzipped_works_like_the_zip(svc, pack, tmp_path):
    with zipfile.ZipFile(pack) as z:
        z.extractall(tmp_path / "unzipped")
    assert svc.import_reference_library(tmp_path / "unzipped" / TOP)["count"] == 2


# ---- 팀원이 채우는 작업표 (CSV): 부위별 분석, 모델·마감 연결 ----

ANN = "reference_id,room,target_part,color_family,surface_appearance,pattern_type,pattern_direction,pattern_scale_description,finish_appearance,door_profile,handle_profile,annotation_status,evidence_note"
BIND = "reference_id,target_part,model_asset_id,material_preset_id,design_profile_id,binding_status,review_note"


def sheets(ann=None, bind=None):
    out = {}
    if ann is not None:
        out[f"{TOP}/03_tags/component-annotations-template.csv"] = "\ufeff" + "\r\n\r\n".join([ANN, *ann])  # 받은 양식처럼 빈 줄이 끼어 있다
    if bind is not None:
        out[f"{TOP}/04_model_material_mapping/reference-bindings-template.csv"] = "\ufeff" + "\n".join([BIND, *bind])
    return out


def test_filled_annotation_sheet_is_imported(svc, tmp_path):
    out = svc.import_reference_library(make_zip(tmp_path / "a.zip", extra=sheets(ann=[
        "nr_a,kitchen,base_cabinet,brown,wood_look,,,,matte,flat,handleless,visually_reviewed,하부장만 나무",
        "nr_a,kitchen,upper_cabinet,white,,,,,,flat,,needs_confirmation,",
        "fl_b,living,,,,,,,,,,not_started,"])))
    assert out["annotated"] == 1
    parts = svc.reference_library_parts("nr_a")["component_annotations"]
    assert [p["target_part"] for p in parts] == ["base_cabinet", "upper_cabinet"]
    assert parts[0]["surface_appearance"] == "wood_look" and "pattern_type" not in parts[0]  # 빈칸은 지어내지 않고 뺀다
    assert {i["id"]: i["annotated"] for i in svc.reference_library()["items"]} == {"nr_a": True, "fl_b": False}


def test_filled_binding_sheet_is_imported(svc, tmp_path):
    svc.import_reference_library(make_zip(tmp_path / "b.zip", extra=sheets(bind=["nr_a,base_cabinet,base,walnut,,reviewed,"])))
    assert svc.reference_library_parts("nr_a")["asset_bindings"] == [
        {"target_part": "base_cabinet", "model_asset_id": "base", "material_preset_id": "walnut", "binding_status": "reviewed"}]


def test_unfilled_sheets_change_nothing(svc, tmp_path):
    out = svc.import_reference_library(make_zip(tmp_path / "c.zip", extra=sheets(ann=["nr_a,kitchen,,,,,,,,,,not_started,"], bind=[])))
    assert out["annotated"] == 0 and svc.reference_library_parts("nr_a") == {"component_annotations": [], "asset_bindings": []}


@pytest.mark.parametrize("why, kw", [
    ("묶음에 없는 사진", {"ann": ["nr_zz,kitchen,base_cabinet,white,,,,,,,,visually_reviewed,"]}),
    ("모르는 부위", {"ann": ["nr_a,kitchen,roof,white,,,,,,,,visually_reviewed,"]}),
    ("모르는 상태", {"ann": ["nr_a,kitchen,base_cabinet,white,,,,,,,,done,"]}),
    ("우리에게 없는 장", {"bind": ["nr_a,base_cabinet,made_up,walnut,,reviewed,"]}),
    ("우리에게 없는 마감", {"bind": ["nr_a,base_cabinet,base,made_up,,reviewed,"]}),
])
def test_a_wrong_sheet_row_is_refused_with_its_line(svc, tmp_path, why, kw):
    with pytest.raises(Invalid, match=r"\d+번째 줄"):
        svc.import_reference_library(make_zip(tmp_path / "bad.zip", extra=sheets(**kw)))
    assert svc.reference_library()["items"] == [], why
