"""주방 레퍼런스 스키마 확장: 팔레트 연결·대표 표시·프리셋 규칙·홈 손잡이·석재 측판 (계획 작업 6). 기존 레퍼런스는 그대로 통과해야 한다."""
import pytest

from recommender import style_ref

K1 = "ref_k01_marble_island"
MISSING = "이 집 설계안에 자리가 없어 넣지 않았어요 (자동으로 추가하지 않음)"


def k1():
    return next(x for x in style_ref.builtin() if x.referenceId == K1)


def test_old_references_still_validate_with_defaults():
    old = [r for r in style_ref.builtin() if not r.referenceId.startswith(("ref_k", "ref_apt_"))]
    assert len(old) == 9
    for r in old:
        assert r.paletteId is None and r.presetRules is None and r.featured is None
        assert r.detailPreferences.end_panel == "unknown" and r.detailPreferences.accent_band is None
        assert r.materialPreferences.island is None and r.materialPreferences.island_kind == "unknown"


@pytest.mark.parametrize("bad", [
    {"paletteId": "pal_k99_nope"},
    {"detailPreferences": {"end_panel": "x"}},
    {"presetRules": {"relations": [{"text": "a", "kind": "guess"}]}},
    {"presetRules": {"requiredModules": ["made_up_preset"]}},
    {"presetRules": {"optionalModules": ["appliance:spaceship"]}},
    {"presetRules": {"wallSequences": [{"wall": "뒤 벽", "photo_ids": [13], "visible": "전체", "modules": ["base_door"]}]}},
    {"materialPreferences": {"island": "marble"}},
    {"featured": 0},
])
def test_new_fields_refuse_bad_values(bad):
    with pytest.raises(ValueError):
        style_ref.validate({"referenceId": "x", "title": "t", **bad})


def test_module_names_accept_presets_appliances_and_alternatives():
    r = style_ref.validate({"referenceId": "x", "title": "t", "presetRules": {
        "requiredModules": ["sink_600|sink_800", "appliance:cooktop"], "optionalModules": ["island"]}})
    assert r.presetRules.requiredModules == ["sink_600|sink_800", "appliance:cooktop"]


def test_k1_reference_is_featured_and_points_to_its_palette():
    r = k1()
    assert r.paletteId == "pal_k01_marble_oak" and r.featured == 1
    assert r.cabinetRules.handle == "groove" and r.detailPreferences.end_panel == "panel"  # K1 아일랜드 끝은 대리석 도어 판 (워터폴 아님)
    assert r.detailPreferences.accent_band is True and r.materialPreferences.island_kind == "stone"
    assert {"dimensions", "appliance_models", "utilities", "ceiling_height"} <= set(r.unknownFields)
    # 사진은 저장소에 넣지 않는다. 갤러리 이미지는 우리 모듈 줄 세우기 렌더이고, 사진은 해시로만 남는다
    assert r.analyzed_by["image"].endswith(".webp") and "렌더" in r.analyzed_by["image_source"]
    assert r.analyzed_by["sha256"] not in r.analyzed_by["photo_sha256"]
    kinds = {x.kind for x in r.presetRules.relations}
    assert kinds == {"observed", "recommended", "required"}
    assert r.presetRules.wallSequences and r.presetRules.checks


def test_describe_labels_new_details_and_returns_palette():
    d = style_ref.describe(k1())
    assert "홈 손잡이" in d["summary"]
    assert d["paletteId"] == "pal_k01_marble_oak" and d["featured"] == 1
    w = style_ref.validate({"referenceId": "x", "title": "t", "detailPreferences": {"end_panel": "waterfall"}})
    assert "석재 측판" in style_ref.describe(w)["summary"]


def test_groove_handle_maps_to_a_groove_finish():
    from recommender.cabinet import palette
    r = style_ref.validate({"referenceId": "x", "title": "t", "cabinetRules": {"handle": "groove"}})
    assert style_ref.finishes_for(r, palette())["handle"]["id"].startswith("groove_")


def cab(pid, preset, kind="base"):
    return {"placement_id": pid, "cab": {"kind": kind, "preset": preset}}


def test_preset_report_lists_missing_required_without_adding():
    r = k1()
    placed = [cab("a", "sink_800", "sink"), cab("b", "base_door")]
    rep = style_ref.preset_report(r, placed, category_of=lambda sku: None)
    assert placed == [cab("a", "sink_800", "sink"), cab("b", "base_door")]  # 리포트는 아무것도 넣지 않는다
    missing = {m["module"] for m in rep["missing_required"]}
    assert "sink_600|sink_800" not in missing
    assert missing and all(m["reason"] == MISSING for m in rep["missing_required"])
    assert "island" in rep["optional_not_added"]
    assert rep["observed"] and rep["recommended"] and rep["required"] and rep["checks"] and rep["wall_sequences"]


def test_preset_report_counts_appliances_by_category():
    r = style_ref.validate({"referenceId": "x", "title": "t", "presetRules": {"requiredModules": ["bay_fridge|appliance:refrigerator"]}})
    placed = [{"placement_id": "f", "sku": "F1"}]
    assert style_ref.preset_report(r, placed, category_of={"F1": "refrigerator"}.get)["missing_required"] == []
    assert style_ref.preset_report(r, [], category_of=lambda s: None)["missing_required"][0]["module"] == "bay_fridge|appliance:refrigerator"


def test_preset_report_is_empty_without_rules():
    r = style_ref.validate({"referenceId": "x", "title": "t"})
    assert style_ref.preset_report(r, [], category_of=lambda s: None) is None


def test_reference_list_order_featured_then_with_image_then_without(tmp_path):
    """갤러리는 서버 순서를 그대로 쓴다: 대표 → 이미지 있는 것 → 이미지 없는 것 (사진 준비 중 카드가 대표 바로 뒤에 오지 않게)."""
    from core.service import Service
    refs = Service(storage=tmp_path / "st").references()["references"]
    featured = [r for r in refs if r["featured"]]
    assert [r["id"] for r in refs[:len(featured)]] == [r["id"] for r in sorted(featured, key=lambda r: r["featured"])]
    rest = refs[len(featured):]
    has = [bool(r["image"]) for r in rest]
    assert has == sorted(has, reverse=True), [r["id"] for r in rest]
