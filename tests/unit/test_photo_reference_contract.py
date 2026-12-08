"""사용자 사진은 디자인 관찰 자료이며 설치 치수나 제품 모델을 확정하지 않는다."""
import hashlib
from pathlib import Path

import pytest

from recommender import style_ref
from recommender.cabinet import palette


IDS = ("ref_softwhite_display", "ref_white_vertical", "ref_white_integrated", "ref_warmivory_u")
ROOT = Path(__file__).resolve().parents[2]


def test_four_photo_references_have_original_assets_and_explicit_unknowns():
    refs = {r.referenceId: r for r in style_ref.builtin()}
    assert set(IDS) <= set(refs)
    for rid in IDS:
        ref = refs[rid]
        provenance = ref.analyzed_by
        asset = provenance["image"]
        assert asset == f"/img/kitchen-references/{rid}.png"
        assert hashlib.sha256((ROOT / "apps/web" / asset.lstrip("/")).read_bytes()).hexdigest() == provenance["sha256"]
        assert provenance["photo_checked"] is True and provenance["source"]
        assert provenance["evidence"]
        assert {"dimensions", "appliance_models", "utilities", "ceiling_height", "hood_installation"} <= set(ref.unknownFields)
        assert ref.cabinetRules.upper == "to_ceiling"
        assert ref.cabinetRules.handle == "handleless"
    assert refs[IDS[0]].detailPreferences.upper_niche is True
    assert refs[IDS[1]].detailPreferences.backsplash_pattern == "vertical"
    assert refs[IDS[2]].detailPreferences.floor_kind == "tile"
    assert refs[IDS[3]].detailPreferences.appliance_niche is True


def test_details_are_strict_and_do_not_accept_inferred_installation_values():
    ref = style_ref.validate({"referenceId": "x", "title": "사진", "detailPreferences": {"upper_niche": True, "backsplash_pattern": "brick"}})
    assert ref.detailPreferences.upper_niche is True
    assert ref.detailPreferences.appliance_niche is None
    assert ref.detailPreferences.floor_kind == "unknown"
    for invalid in ({"width_mm": 600}, {"floor_kind": "marble"}, {"backsplash_pattern": "made_up"}):
        with pytest.raises(ValueError):
            style_ref.validate({"referenceId": "x", "title": "사진", "detailPreferences": invalid})


def test_reference_fingerprint_detects_recipe_change_and_ignores_key_order():
    original = style_ref.validate({"referenceId": "x", "title": "사진"})
    same = style_ref.validate(dict(reversed(list(original.model_dump().items()))))
    changed = original.model_copy(update={"title": "다른 사진"})
    assert style_ref.fingerprint(original) == style_ref.fingerprint(same)
    assert style_ref.fingerprint(original) != style_ref.fingerprint(changed)


def test_handleless_selects_existing_push_finish_and_explanation_is_truthful():
    ref = style_ref.validate({"referenceId": "x", "title": "사진", "cabinetRules": {"handle": "handleless"}})
    finish = style_ref.finishes_for(ref, palette())
    assert finish["handle"]["id"] == "push"
    chosen = {"layout": "straight", "spec": {"walls": []}}
    report = style_ref.explain(ref, chosen, {"finish": finish})
    assert any("무손잡이" in x for x in report["applied"])
    assert not any("기본 손잡이" in x for x in report["changed"])
