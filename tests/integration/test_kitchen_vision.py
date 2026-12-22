import base64
from collections import Counter
from io import BytesIO

import pytest
from PIL import Image

from tests.integration.test_kitchen_design_contract import kitchen, zone, request

FIT_MAX_SELECTION = ["G646GBB341", "BEI3ANBLE", "DEE6BGE"]


def photo(color):
    stream = BytesIO()
    Image.new("RGB", (16, 12), color).save(stream, "JPEG")
    return stream.getvalue()


def references(service):
    for number, (layout, color) in enumerate((("straight", "white"), ("island", "brown"), ("galley", "gray"))):
        ident = f"kitchen-{number}"
        public = {"id": ident, "room": "kitchen", "image_type": "photo", "tags": [layout], "candidates": [],
                  "annotated": True}
        service.db.put("ref_item", ident, {"public": public}, parent="kitchen")
        service.db.put("ref_photo", f"{ident}:detail",
                       {"mime": "image/jpeg", "b64": base64.b64encode(photo(color)).decode()}, parent=ident)


def test_material_sampling_uses_multiple_points_and_keeps_dark_steel_darker_than_silver():
    from core.ai_kitchen_vision import Photo, cabinet_samples
    from PIL import ImageDraw
    from recommender.style_ref import CabinetPhotoPoint

    image = Image.new("RGB", (120, 60))
    draw = ImageDraw.Draw(image)
    for i, rgb in enumerate(((28, 20, 15), (100, 99, 98), (104, 102, 99),
                             (119, 91, 62), (165, 158, 150), (171, 163, 154))):
        draw.rectangle((i * 20, 0, (i+1) * 20 - 1, 59), fill=rgb)
    stream = BytesIO()
    image.save(stream, "PNG")
    points = [
        CabinetPhotoPoint(surface="counter" if i < 3 else "island_counter", x=round((i+.5)*1000/6), y=500, kind="steel")
        for i in range(6)
    ]
    dark, silver = cabinet_samples(Photo("fixture", stream.getvalue()), points)
    assert dark["hex"] == "#646362" and silver["hex"] == "#a59e96"
    dark_rgb, silver_rgb = [Image.new("RGB", (1, 1), s["albedo_hex"]).getpixel((0, 0)) for s in (dark, silver)]
    assert max(dark_rgb) < min(silver_rgb)
    assert max(silver_rgb) - min(silver_rgb) < 8


def test_reviewed_reference_uses_its_confirmed_plane_unless_customer_changes_it(monkeypatch):
    from core import ai_kitchen_vision as vision
    from recommender.style_ref import CabinetPhotoPoint
    from PIL import ImageDraw

    surface = Image.new("RGB", (40, 20), "#696969")
    ImageDraw.Draw(surface).rectangle((20, 0, 39, 19), fill="#cecece")
    stream = BytesIO()
    surface.save(stream, "PNG")
    guessed = CabinetPhotoPoint(surface="island", x=200, y=500, kind="matte")
    reviewed = CabinetPhotoPoint(surface="island", x=800, y=500, kind="matte")
    monkeypatch.setattr(vision, "_reviewed_surfaces", lambda: {"known": {"island": [reviewed]}})
    known = vision.Photo("fixture", stream.getvalue(), "known")
    unknown = vision.Photo("different image", stream.getvalue(), "unknown")
    assert vision.cabinet_samples(known, [guessed])[0]["hex"] == "#cecece"
    assert vision.cabinet_samples(unknown, [guessed])[0]["hex"] == "#696969"
    assert vision.cabinet_samples(known, [guessed], ["island"]) == []


def test_chat_finish_uses_customer_photo_as_the_only_visual_target(kitchen, monkeypatch):
    from core import ai_kitchen_vision

    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    references(service)
    customer = photo("beige")
    seen = []

    def model(schema, system, context, images):
        assert context["request"] == "이런 느낌으로"
        assert context["existing_kitchen"] == {"built_ins": False, "island": False}
        if schema is ai_kitchen_vision.IntentAnswer:
            assert not images
            return schema(design_intent="layout")
        seen.extend(image.data for image in images)
        assert "dp_k05" in {p["profile_id"] for p in context["profiles"]}
        return schema(profile_id="dp_k05", words=["우드"], summary="아일랜드 끝까지 트래버틴",
                      shape="island", sink="wall", island_top_id="travertine_beige",
                      surface_points=[{"surface": "island", "x": 500, "y": 500, "kind": "wood",
                                       "grain": "h", "pattern": "fine"}])

    monkeypatch.setattr(ai_kitchen_vision, "complete", model)
    body = {"zone_id": zid, "prompt": "이런 느낌으로",
            "image": "data:image/jpeg;base64," + base64.b64encode(customer).decode()}
    before = service.get_project(pid)
    res = client.post(f"/api/projects/{pid}/assembly/ai-style", json=body)
    assert res.status_code == 200, res.text
    assert res.json()["profile_id"] == "dp_k05"
    assert res.json()["design_intent"] == "layout"
    assert res.json()["reference_analysis"]["shape"] == "island"
    assert res.json()["reference_analysis"]["island_top_id"] == "travertine_beige"
    samples = res.json()["reference_analysis"]["photo_finish_samples"]
    from PIL import ImageColor
    assert all(abs(a-b) <= 2 for a, b in zip(ImageColor.getrgb(samples[0]["hex"]), ImageColor.getrgb("beige")))
    assert samples[0]["grain"] == "h" and samples[0]["pattern"] == "fine"
    assert res.json()["reference_analysis"]["summary"] == "아일랜드 끝까지 트래버틴"
    assert len(seen) == 1
    assert service.get_project(pid) == before


def test_preview_calls_vision_only_after_guided_review_with_exact_products(kitchen, monkeypatch):
    from core import ai_kitchen_vision

    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    references(service)
    calls = []

    def model(schema, system, context, images):
        calls.append(context)
        assert len(images) == 3
        return schema(proposals=[])

    monkeypatch.setattr(ai_kitchen_vision, "complete", model)
    request(client, pid, scope="kitchen", zone_id=zid, skus=[])
    assert not calls
    out = request(client, pid, scope="kitchen", zone_id=zid, skus=FIT_MAX_SELECTION,
                  construction="utilities", furniture_review=True, ai_kitchen={"profile_id": "dp_k05"})
    assert calls
    assert [p["sku"] for p in calls[0]["appliances"]] == FIT_MAX_SELECTION
    assert calls[0]["selected_profile_id"] == "dp_k05"
    assert out["furniture_search_limited"] is False
    assert not out["candidates"] and out["ai_error"]


def test_verified_ai_candidate_round_trips_to_3d_without_replacing_selected_products(kitchen, monkeypatch):
    from core import ai_kitchen_vision
    from core.kitchen_area import foot
    from recommender.appliance_motion import scene_walls
    from recommender.pose import overlaps

    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    references(service)
    seen = []

    def model(schema, system, context, images):
        seen.append(context["validation_feedback"])
        wall = {"wall_id": "w1", "roles": ["tall", "cooktop", "sink", "dishwasher"],
                "inset_start_mm": 250, "inset_end_mm": 250}
        baseline = {"layout": "straight", "walls": [wall], "profile_id": "dp_apt_lightoak_open_island",
                    **dict.fromkeys(("island_function", "island_shape", "island_size_mm", "island_center_m", "island_alignment"))}
        if not context["validation_feedback"]:
            baseline["walls"] = [{**wall, "wall_id": "not-in-project"}]
        return schema.model_validate({"proposals": [baseline]})

    monkeypatch.setattr(ai_kitchen_vision, "complete", model)
    original = service.get_project(pid)
    result = request(client, pid, scope="kitchen", zone_id=zid, skus=FIT_MAX_SELECTION,
                     construction="utilities", furniture_review=True, ai_kitchen={"profile_id": "dp_k05"})
    assert seen[1] and "not-in-project" in seen[1][0]["issues"][0]
    assert result["furniture_search_limited"] is False
    assert result["candidates"], result["excluded"]
    candidate = result["candidates"][0]
    spec = candidate["spec"]
    assert spec["walls"][0]["base_order"] == ["cooktop", "sink", "dishwasher"]
    assert spec["design_profile_id"] == "dp_k05"
    url = f"/api/projects/{pid}/assembly/candidates/preview"
    preview = client.post(url, json={"spec": spec, "apps": candidate["apps"]}).json()
    assert preview["ok"], preview
    scene = preview["scene_state"]
    appliances = [p for p in scene["placements"] if p["sku"] in FIT_MAX_SELECTION]
    assert Counter(p["sku"] for p in appliances) == Counter(FIT_MAX_SELECTION)
    assert preview["installation"]["status"] != "blocked"
    assert not any(overlaps(foot(p), wall["poly"]) for p in appliances
                   for wall in scene_walls(service.get_room(pid), scene) if wall.get("poly"))
    assert service.get_project(pid) == original


@pytest.mark.parametrize("second_layout_available", [True, False])
def test_valid_first_layout_is_kept_while_ai_improves_photo_match(kitchen, monkeypatch, second_layout_available):
    from core import ai_kitchen_vision

    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    references(service)
    seen = []
    original = ["tall", "sink", "dishwasher", "cooktop"]
    closer = ["tall", "cooktop", "sink", "dishwasher"]

    def model(schema, system, context, images):
        seen.append(context["validated_candidates"])
        if seen[-1] and not second_layout_available:
            raise ai_kitchen_vision.VisionUnavailable
        wall = {"wall_id": "w1", "roles": closer if seen[-1] else original,
                "inset_start_mm": 250, "inset_end_mm": 250}
        baseline = {"layout": "straight", "walls": [wall], "profile_id": "dp_k05",
                    **dict.fromkeys(("island_function", "island_shape", "island_size_mm", "island_center_m", "island_alignment"))}
        return schema.model_validate({"proposals": [baseline]})

    monkeypatch.setattr(ai_kitchen_vision, "complete", model)
    ref = {"summary": "쿡탑이 싱크 앞에 있는 일자형", "shape": "straight", "wall_order": "cooktop_then_sink"}
    out = request(client, pid, scope="kitchen", zone_id=zid, skus=FIT_MAX_SELECTION,
                  construction="utilities", furniture_review=True,
                  ai_kitchen={"profile_id": "dp_k05", "reference_analysis": ref})
    assert seen[1][0]["match"]["matched"] == 1
    if second_layout_available:
        assert len(seen) == 2
        candidates = out["candidates"]
        assert {tuple(c["spec"]["walls"][0]["roles"]) for c in candidates} == {tuple(closer), tuple(original)}
        matched = next(c for c in candidates if c["spec"]["walls"][0]["roles"] == closer)
        assert matched["photo_match"]["matched"] == 2
        assert candidates[0]["spec"]["walls"][0]["roles"] == original
        assert candidates[0]["assessment"]["rank_key"][:5] < matched["assessment"]["rank_key"][:5]
    else:
        assert len(seen) == 3 and not out.get("ai_error")
        assert out["candidates"][0]["spec"]["walls"][0]["roles"] == original


def test_photo_with_sink_and_cooktop_retains_mixed_island_after_better_movement(kitchen, monkeypatch):
    from core import ai_kitchen_vision
    from core.kitchen_area import foot
    from recommender.appliance_motion import scene_walls
    from recommender.pose import overlaps

    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    prompt = "이 사진처럼 배치까지 바꿔줘"
    image = "data:image/jpeg;base64," + base64.b64encode(photo("brown")).decode()

    def model(schema, system, context, images):
        if schema is ai_kitchen_vision.IntentAnswer:
            return schema(design_intent="layout")
        if schema is ai_kitchen_vision.FinishAnswer:
            assert images and context["request"] == prompt
            return schema(profile_id="dp_k05", words=["우드"], summary="싱크와 인덕션이 있는 아일랜드",
                          shape="island", sink="island", cooktop="island", island_order="cooktop_then_sink",
                          island_direction="parallel", island_front_id="steel_panel_brushed",
                          island_top_id="steel_brushed")
        return schema.model_validate({"proposals": [{
            "layout": "straight", "profile_id": "dp_k05",
            "walls": [{"wall_id": "w1", "roles": ["tall", "cooktop", "sink", "dishwasher"],
                       "inset_start_mm": 250, "inset_end_mm": 250}],
            **dict.fromkeys(("island_function", "island_shape", "island_size_mm", "island_center_m", "island_alignment")),
        }]})

    monkeypatch.setattr(ai_kitchen_vision, "complete", model)
    original = service.get_project(pid)
    style = client.post(f"/api/projects/{pid}/assembly/ai-style",
                        json={"zone_id": zid, "prompt": prompt, "image": image}).json()
    out = request(client, pid, scope="kitchen", zone_id=zid, skus=FIT_MAX_SELECTION,
                  construction="utilities", furniture_review=True,
                  ai_kitchen={"profile_id": style["profile_id"], "prompt": prompt, "image": image,
                              "reference_analysis": style["reference_analysis"]})
    candidate = next(c for c in out["candidates"] if c["spec"].get("island_function") == "mixed")
    spec = candidate["spec"]
    assert out["candidates"][0]["spec"]["layout"] == "straight"
    assert out["candidates"][0]["assessment"]["rank_key"][:5] < candidate["assessment"]["rank_key"][:5]
    assert spec["layout"] == "island" and spec["island_function"] == "mixed"
    assert spec["island_order"] == "cooktop_then_sink"
    assert spec["island_front_id"] == "steel_panel_brushed" and spec["island_top_id"] == "steel_brushed"
    assert any(c["spec"]["layout"] == "straight" for c in out["candidates"])
    preview = client.post(f"/api/projects/{pid}/assembly/candidates/preview",
                          json={"spec": spec, "apps": candidate["apps"]}).json()
    assert preview["ok"] and not preview.get("issues")
    assert preview["installation"]["status"] != "blocked"
    assert not any(check.get("exclude_from_candidate") or check["status"] == "blocked"
                   for check in preview["installation"]["checks"])
    scene = preview["scene_state"]
    appliances = [p for p in scene["placements"] if p["sku"] in FIT_MAX_SELECTION]
    assert Counter(p["sku"] for p in appliances) == Counter(FIT_MAX_SELECTION)
    island_ids = set(candidate["island"]["placement_ids"])
    assert all((p.get("in_cab") in island_ids) == (p["sku"] != FIT_MAX_SELECTION[0]) for p in appliances)
    assert not any(overlaps(foot(p), wall["poly"]) for p in appliances
                   for wall in scene_walls(service.get_room(pid), scene) if wall.get("poly"))
    assert service.get_project(pid) == original


def test_finish_only_description_stays_finish_only_even_with_island_photo(kitchen, monkeypatch):
    from core import ai_kitchen_vision

    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    references(service)

    def model(schema, system, context, images):
        assert context["request"] == "가구랑 가전 자리 그대로, 사진처럼 색만 바꿔 줘"
        if schema is ai_kitchen_vision.IntentAnswer:
            assert not images
            return schema(design_intent="finish_only")
        assert schema is ai_kitchen_vision.FinishAnswer and context["design_intent"] == "finish_only"
        return schema(profile_id="dp_k05", words=["우드"],
                      summary="스모크 오크와 밝은 석재", shape="island")

    monkeypatch.setattr(ai_kitchen_vision, "complete", model)
    original = service.get_project(pid)
    res = client.post(f"/api/projects/{pid}/assembly/ai-style",
                      json={"zone_id": zid, "prompt": "가구랑 가전 자리 그대로, 사진처럼 색만 바꿔 줘",
                            "image": "data:image/jpeg;base64," + base64.b64encode(photo("beige")).decode()})
    assert res.status_code == 200 and res.json()["design_intent"] == "finish_only"
    assert res.json()["reference_analysis"]["shape"] == "island"
    denied = client.post(f"/api/projects/{pid}/assembly/plans", json={
        "scope": "kitchen", "zone_id": zid, "skus": FIT_MAX_SELECTION, "construction": "utilities",
        "furniture_review": True, "ai_kitchen": {"profile_id": "dp_k05",
                                               "reference_analysis": res.json()["reference_analysis"]},
    })
    assert denied.status_code == 422
    assert service.get_project(pid) == original
