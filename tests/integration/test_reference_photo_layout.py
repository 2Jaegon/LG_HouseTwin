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
    previous_payload.pop("photoSpace")
    previous_payload.pop("photoPins")
    previous_payload["layoutPreferences"] = {
        key: previous_payload["layoutPreferences"][key] for key in ("primary", "alternatives", "confidence")
    }
    for part in ("side", "island_side", "island_counter", "wall", "upper_side", "lower_side", "tall_side"):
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


def test_generated_island_keeps_separate_photo_pin_colors(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    base = _reference().model_dump(mode="json")
    base["photoSpace"] = "kitchen"
    base["photoPins"] = [
        {"surface": "island", "x": 610, "y": 699, "kind": "wood", "hex": "#9c755e"},
        {"surface": "island_counter", "x": 480, "y": 510, "kind": "stone", "hex": "#dcd3c1"},
        {"surface": "island_side", "x": 383, "y": 720, "kind": "stone", "hex": "#b1a99b"},
    ]
    base["materialPreferences"] = {key: value for p in base["photoPins"]
                                   for key, value in ((p["surface"], p["hex"]), (p["surface"] + "_kind", p["kind"]))}
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=SKUS, reuse_ids=[],
                     construction="keep", dining_mode="none", photo_mode="layout",
                     island_functions=["storage"], reference_analysis=base)
    card = next(card for card in result["candidates"] if card["layout"] == "island")
    r = client.post(f"/api/projects/{pid}/assembly/candidates/preview", json={"spec": card["spec"], "apps": card["apps"]})
    assert r.status_code == 200 and r.json()["ok"], r.text
    state = r.json()["scene_state"]
    island = state["kitchen_assembly"]["island"]
    ids = set(island.get("placement_ids") or [island["placement_id"]])
    tints = [x["cab"]["finish_tints"] for x in state["placements"] if x["placement_id"] in ids]
    assert tints
    assert {slot: tints[0][slot]["hex"] for slot in ("front", "top", "side")} == {
        "front": "#9C755E", "top": "#DCD3C1", "side": "#B1A99B",
    }


def test_photo_plan_builds_and_keeps_cabinets_for_built_in_products(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=SKUS, reuse_ids=[],
                     dining_mode="none", photo_mode="layout", island_shapes=[], island_functions=[],
                     reference_analysis=_reference(primary="straight").model_dump(mode="json"))
    assert result["candidates"], result.get("note")
    card = result["candidates"][0]
    for action in ("preview", "apply"):
        response = client.post(f"/api/projects/{pid}/assembly/candidates/{action}",
                               json={"spec": card["spec"], "apps": card["apps"]})
        assert response.status_code == 200, response.text
        state = response.json().get("scene_state") if action == "preview" else service.get_project(pid)["scene_state"]
        assert state, response.text
        placements = state["placements"]
        by_id = {p["placement_id"]: p for p in placements}
        picked = {p["sku"]: p for p in placements if p["sku"] in SKUS}
        assert set(picked) == set(SKUS)
        assert by_id[picked[FRIDGE]["in_cab"]]["cab"]["kind"] == "fridge"
        assert by_id[picked[DW]["in_cab"]]["cab"]["kind"] == "dishwasher"
        assert by_id[picked[COOK]["in_cab"]]["cab"]["kind"] == "cooktop_base"


def test_photo_plan_cannot_approve_built_in_oven_without_motion_evidence(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    oven = "DEMO-OV-01"
    skus = [oven, DW, COOK]
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=skus, reuse_ids=[],
                     dining_mode="none", photo_mode="layout", island_shapes=[], island_functions=[],
                     reference_analysis=_reference(primary="straight").model_dump(mode="json"))
    assert not result["candidates"]
    assert Counter(sku for _, sku in service._app_skus(result["apps"])) == Counter(skus)
    assert oven in result["note"] and "이동을 확인할 자료가 없어요" in result["note"]


def test_photo_shrinks_overlong_island_and_keeps_all_selected_appliances(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    ref = _reference(island_aspect_ratio=3.7, island_length_share=.92)
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=SKUS, reuse_ids=[], walls=["w1"],
                     construction="keep", dining_mode="none", photo_mode="layout",
                     island_functions=["storage"], reference_analysis=ref.model_dump(mode="json"))
    card = next(c for c in result["candidates"] if c["layout"] in ("island", "peninsula"))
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


def test_photo_prefers_dark_stone_and_the_actual_material_match():
    dark = {"id": "dark", "hex": "#34302C", "kind": "stone"}
    white = {"id": "white", "hex": "#E6E1DC", "kind": "stone_veined"}
    assert style_ref.nearest_photo_finish("#302A26", [dark, white], "stone_veined") == dark

    first = {"id": "first", "_photo_match": {"score": 0.9}, "assessment": {"movement": {"narrow_count": 1}}}
    second = {"id": "second", "_photo_match": {"score": 0.55}, "assessment": {"movement": {}}}
    assert plan_select.order_key(second) < plan_select.order_key(first)
    first["assessment"]["movement"]["narrow_count"] = 0
    assert plan_select.order_key(first) < plan_select.order_key(second)
    first["assessment"]["movement"]["unreachable"] = 1
    assert plan_select.order_key(second) < plan_select.order_key(first)


def test_photo_plan_scores_surfaces_that_really_exist(kitchen):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    ref = _reference(island_aspect_ratio=3.1, island_length_share=.49, island_alignment="parallel")
    material = ref.materialPreferences.model_copy(update={"lower": "#DFD3BF",
        "island_counter": "#322B27", "island_counter_kind": "stone_veined",
        "island_side": "#322B27", "island_side_kind": "stone_veined"})
    ref = ref.model_copy(update={"materialPreferences": material})
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=SKUS, reuse_ids=[], walls=["w1"],
                     dining_mode="none", photo_mode="layout", island_functions=["storage"],
                     reference_analysis=ref.model_dump(mode="json"))
    card = next(c for c in result["candidates"] if c["island"])
    scores = {row["surface"]: row for row in card["photo_match"]["materials"]}
    assert scores["island_counter"]["finishes"] == ["블랙 결 석재"]
    rows = [row for row in result["candidates"] if not row["island"]]
    assert rows and all(next(m for m in row["photo_match"]["materials"]
                             if m["surface"] == "island_counter")["score"] == 0 for row in rows)
    assert card["photo_match"]["score"] > rows[0]["photo_match"]["score"]
    preview = client.post(f"/api/projects/{pid}/assembly/candidates/preview",
                          json={"spec": card["spec"], "apps": card["apps"]}).json()
    assert preview["ok"], preview
    state = preview["scene_state"]
    ids = state["kitchen_assembly"]["island"]["placement_ids"]
    assert any(x.get("cab", {}).get("finish", {}).get("top") == "marble_black"
               for x in state["placements"] if x["placement_id"] in ids)


def test_photo_similarity_cannot_override_installation_status():
    from recommender.plan_select import choose

    def card(name, status, similarity, layout):
        return {"id": name, "layout": layout, "spec": {}, "island": layout == "island",
                "walls": [{"wall_id": name, "roles": ["sink"]}],
                "_photo_match": {"score": similarity}, "assessment": {"installation": {"status": status}}}

    blocked = card("photo-copy", "blocked", 1.0, "island")
    unknown = card("needs-site-check", "check", .8, "galley")
    verified = card("fits-home", "pass", .3, "straight")
    ordered, _ = choose([blocked, unknown, verified])
    assert [row["id"] for row in ordered] == ["fits-home", "needs-site-check"]
    assert [row["pick"]["verification"] for row in ordered] == ["checked", "conditional"]
