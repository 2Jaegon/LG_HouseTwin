"""Photographic proportions use real kitchen geometry and preserve selected appliances."""

from collections import Counter
import hashlib
import json

import pytest

from recommender import plan_select, style_ref
from .test_kitchen_design_contract import COOK, DW, FRIDGE, kitchen, request, zone

SKUS = [FRIDGE, DW, COOK]


def _reference(**layout):
    return style_ref.validate({
        "referenceId": "photo-layout", "title": "긴 아일랜드와 석재 측판", "confidence": .9,
        "layoutPreferences": {"primary": "island", **layout},
        "functionalZonePreferences": {"island_role": "prep"},
        "detailPreferences": {"end_panel": "waterfall"},
        "wallFill": {"continuous_front": True},
        "counter": {"continuous": True},
    })


@pytest.mark.parametrize("field,value", [
    ("island_aspect_ratio", 0.2), ("island_length_share", 12), ("island_position", "absolute_x"),
])
def test_reference_island_cues_have_bounded_relative_values(field, value):
    ref = _reference(island_aspect_ratio=3.1, island_length_share=.49, island_position="offset_end")
    assert ref.layoutPreferences.island_length_share == .49
    with pytest.raises(ValueError):
        _reference(**{field: value})


def test_unknown_island_details_keep_earlier_reference_revision():
    ref = _reference(island_position=None, island_alignment=None)
    assert ref.layoutPreferences.island_position == "unknown"
    assert ref.layoutPreferences.island_alignment == "unknown"
    previous_payload = ref.model_dump(mode="json")
    previous_payload["layoutPreferences"] = {
        key: previous_payload["layoutPreferences"][key] for key in ("primary", "alternatives", "confidence")
    }
    for part in ("side", "island_side", "island_counter", "wall"):
        del previous_payload["materialPreferences"][part]
        del previous_payload["materialPreferences"][part + "_kind"]
    previous_json = json.dumps(previous_payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert style_ref.fingerprint(ref) == hashlib.sha256(previous_json.encode()).hexdigest()
    assert style_ref.fingerprint(ref) != style_ref.fingerprint(_reference(island_aspect_ratio=3.1))


def test_photo_dimensions_use_real_wall_and_preserve_appliances(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    baseline = service.get_project(pid)
    ref = _reference(island_aspect_ratio=3.1, island_length_share=.49, island_position="offset_end",
                     island_alignment="parallel")
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=SKUS, reuse_ids=[],
                     construction="keep", dining_mode="none", photo_mode="layout",
                     island_functions=["storage"], reference_analysis=ref.model_dump(mode="json"))
    assert result["candidates"], result.get("note")
    for card in result["candidates"]:
        assert Counter(sku for _, sku in service._app_skus(card["apps"])) == Counter(SKUS)
        assert card["assessment"]["installation"]["status"] != "blocked"
    island = next(card for card in result["candidates"] if card["layout"] == "island")
    assert island["spec"]["island_shape"] == "waterfall"
    width, depth = island["island"]["actual_size_mm"]
    assert 2700 <= width <= 3300
    assert 700 <= depth <= 1150
    assert island["island"]["reference_geometry"]["alignment"] == "parallel"
    assert island["island"]["reference_geometry"]["position"] == "offset_end"
    assert any("길이" in item for item in island["reference_result"]["applied"])
    response = client.post(f"/api/projects/{pid}/assembly/candidates/preview",
                           json={"spec": island["spec"], "apps": island["apps"]})
    assert response.status_code == 200 and response.json()["ok"], response.text
    assert response.json()["scene_state"]["kitchen_assembly"]["island"]["actual_size_mm"] == island["island"]["actual_size_mm"]
    preview_products = [p["sku"] for p in response.json()["scene_state"]["placements"] if p["sku"] in SKUS]
    assert Counter(preview_products) == Counter(SKUS)
    assert service.get_project(pid) == baseline


def test_photo_shrinks_overlong_island_and_keeps_all_selected_appliances(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    ref = _reference(island_aspect_ratio=3.7, island_length_share=.92)
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=SKUS, reuse_ids=[], walls=["w1"],
                     construction="keep", dining_mode="none", photo_mode="layout",
                     island_functions=["storage"], reference_analysis=ref.model_dump(mode="json"))
    card = result["candidates"][0]
    assert card["layout"] in ("island", "peninsula")
    assert card["island"]["w"] < 4000  # a 4.2 m body + two 1 m paths cannot fit in 6 m
    assert Counter(sku for _, sku in service._app_skus(card["apps"])) == Counter(SKUS)
    assert any("길이를" in item for item in card["reference_result"]["changed"])


def test_photo_ranking_favors_connected_counters_but_preserves_passage_priority():
    ref = _reference(island_aspect_ratio=3.2, island_length_share=.7, island_position="center",
                     island_alignment="parallel")
    requested = {"w": 2450, "d": 800, "shape": "waterfall",
                 "reference_geometry": {"wall_run_mm": 3500, "alignment": "parallel", "position": "center"}}
    smaller = {**requested, "w": 1900}
    open_shape = {"layout": "island", "island": requested, "spec": {"walls": []}}
    smaller_shape = {**open_shape, "island": smaller}
    connected = {**smaller_shape, "layout": "peninsula",
                 "island": {**smaller, "shape": "peninsula", "peninsula": True}}
    wall_only = {"layout": "straight", "spec": {"walls": []}}
    assert style_ref.layout_similarity(ref, open_shape) > style_ref.layout_similarity(ref, smaller_shape)
    assert style_ref.layout_similarity(ref, connected) > style_ref.layout_similarity(ref, wall_only)
    for card in (open_shape, connected):
        card["_photo_similarity"] = style_ref.layout_similarity(ref, card)
        card["id"] = card["layout"]
        card["assessment"] = {"installation": {"status": "check"}, "movement": {}}
    assert plan_select.order_key(open_shape) < plan_select.order_key(connected)
    open_shape["assessment"]["movement"] = {"narrow_count": 1}
    assert plan_select.order_key(connected) < plan_select.order_key(open_shape)
