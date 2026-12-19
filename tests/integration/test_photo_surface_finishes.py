from copy import deepcopy
from types import SimpleNamespace

from core import ai_reference
from recommender.style_ref import ReferenceAnalysis
from worker.glb import _cabinet_material

from .test_design_profile_apply import env, geometry


def test_cabinet_photo_uses_observed_colors_without_touching_the_scene(env):
    svc, client, pid, zid, outside = env
    before = svc.get_project(pid)
    body = {"action": "cabinet_finishes", "zone_id": zid, "photo_materials": {
        "upper": "#d9c7b6", "upper_kind": "gloss", "upper_side": "#b4a28e", "upper_side_kind": "wood",
        "lower": "#e1dbcf", "lower_kind": "matte", "counter": "#e8e1d6", "counter_kind": "stone",
        "island": "#302824", "island_kind": "stone_veined", "island_counter": "#342e2a",
        "island_counter_kind": "stone_veined", "island_side": "#30281e", "island_side_kind": "stone_veined",
        "wall": "#080808", "floor": "#ffff00", "backsplash": "#ff00ff",
    }}
    route = f"/api/projects/{pid}/design/area"
    res = client.post(f"{route}/preview", json=body)
    assert res.status_code == 200, res.text
    preview = res.json()
    assert preview["ok"] and preview["can_apply"]
    upper = next(p["cab"] for p in preview["scene_state"]["placements"]
                 if p.get("cab", {}).get("kind") == "wall" and p["cab"].get("finish_tints"))
    island = next(p["cab"] for p in preview["scene_state"]["placements"] if p.get("cab", {}).get("kind") == "island_storage")
    assert _cabinet_material(upper, "front", "door1")["color"] == "#D9C7B6"
    assert _cabinet_material(upper, "body", "side_r")["color"] == "#B4A28E"
    assert _cabinet_material(island, "front", "door1")["color"] == "#302824"
    assert _cabinet_material(island, "top", "counter")["color"] == "#342E2A"
    assert _cabinet_material(island, "top", "waterfall_1")["color"] == "#30281E"
    assert {row["kind"] for row in preview["surface_finishes"] if row["group"] == "island"} == {"stone_veined"}
    original = {p["placement_id"]: p for p in before["scene_state"]["placements"]}
    assert any(row["group"] == "lower" and row["slot"] == "front" for row in preview["surface_finishes"])
    clone = deepcopy(preview["scene_state"])
    for x in clone["placements"]:
        if x.get("cab"):
            old = original[x["placement_id"]]["cab"]
            if x["placement_id"] == outside:
                assert x == original[outside]
            assert x["cab"]["finish"]["body"] == old["finish"]["body"]
            assert x["cab"]["finish"]["handle"] == old["finish"]["handle"]
            x["cab"]["finish"] = deepcopy(old["finish"])
            x["cab"].pop("finish_tints", None)
    assert clone == before["scene_state"]
    assert svc.get_project(pid) == before
    applied = client.post(f"{route}/apply", json={**body, "expected_fingerprint": preview["fingerprint"]})
    assert applied.status_code == 200, applied.text
    saved = svc.get_project(pid)
    assert saved["scene_state"]["placements"] == preview["scene_state"]["placements"]
    assert geometry(saved) == geometry(before)
    assert client.post(f"{route}/apply", json={**body, "expected_fingerprint": preview["fingerprint"]}).status_code == 409
    assert client.post(f"/api/projects/{pid}/assembly/undo").json()["scene_state"]["placements"] == before["scene_state"]["placements"]


def test_cabinet_photo_targets_existing_kitchen_cabinet_in_selected_living_area(env, monkeypatch):
    svc, client, pid, _, outside = env
    zone = svc.create_zone(pid, "living", [[0, 4], [6, 4], [6, 5], [0, 5]])
    before = svc.get_project(pid)
    reference = ReferenceAnalysis(referenceId="photo", title="하부장 사진",
                                  materialPreferences={"lower": "#b3a593", "lower_kind": "wood"})
    monkeypatch.setattr(svc, "_read_photo", lambda *_args, **_kwargs: reference.model_dump(mode="json"))
    draft = {"zone_id": zone["zone_id"]}
    turn = svc._area_photo_turn(pid, "사진에서 하부장 도어의 색과 재질만 기존 가구에 입혀 줘.", "fixture", draft)
    assert turn["status"] == "ready" and turn["area_action"] == "cabinet_finishes"
    assert turn["object_changes"] == {"remove_ids": [], "remove_skus": [], "keep_labels": [], "remove_labels": []}
    res = client.post(f"/api/projects/{pid}/design/area/preview", json={
        **draft, "action": turn["area_action"], "photo_materials": turn["reference"]["materialPreferences"],
    })
    assert res.status_code == 200, res.text
    preview = res.json()
    assert [(s["id"], s["slot"], s["hex"]) for s in preview["surface_finishes"]] == [(outside, "front", "#B3A593")]
    assert geometry(preview) == geometry(before)
    assert svc.get_project(pid) == before


def test_scoped_photo_finish_uses_separate_surfaces_without_changing_layout(env):
    svc, client, pid, zid, outside = env
    before = svc.get_project(pid)
    route = f"/api/projects/{pid}/design/area"
    materials = {
        "island": "#cdae84", "island_kind": "wood",
        "island_counter": "#eeede9", "island_counter_kind": "stone",
        "island_side": "#d5cfc5", "island_side_kind": "stone",
        "wall": "#c9bcae", "wall_kind": "plaster",
        "floor": "#866143",
    }
    body = {"action": "finishes", "zone_id": zid, "photo_materials": materials, "photo_floor_kind": "wood"}
    response = client.post(f"{route}/preview", json=body)
    assert response.status_code == 200, response.text
    preview = response.json()
    scene = preview["scene_state"]
    island = next(x["cab"] for x in scene["placements"] if x.get("cab", {}).get("kind") == "island_storage")
    assert island["finish"] == {"front": "lightoak", "body": "lightoak", "top": "stone_white",
                                "side": "stone_lightgreige", "handle": "steel"}
    assert _cabinet_material(island, "body", "side_l")["color"] == "#D5CFC5"
    assert _cabinet_material(island, "top", "waterfall_-1")["color"] == "#D5CFC5"
    assert _cabinet_material(island, "top", "counter")["color"] == "#EEEDE9"
    assert _cabinet_material(island, "front", "door1")["color"] == "#CDAE84"
    assert geometry(preview) == geometry(before)
    assert [x for x in scene["placements"] if x["placement_id"] == outside] == [
        x for x in before["scene_state"]["placements"] if x["placement_id"] == outside]
    assert set(scene["room_finishes"]) == {zid}
    assert svc.get_finish(scene["room_finishes"][zid]["id"]).texture == "plaster"
    assert set(scene["room_floors"]) == {zid}
    assert svc.get_project(pid)["scene_state"] == before["scene_state"]
    response = client.post(f"{route}/apply", json={**body, "expected_fingerprint": preview["fingerprint"]})
    assert response.status_code == 200, response.text
    saved = svc.get_project(pid)["scene_state"]
    assert saved["room_finishes"] == scene["room_finishes"]
    assert saved["room_floors"] == scene["room_floors"]
    assert saved["placements"] == scene["placements"]
    undo = client.post(f"/api/projects/{pid}/assembly/undo").json()["scene_state"]
    assert undo["placements"] == before["scene_state"]["placements"]
    for key in ("room_finishes", "room_floors"):
        assert undo.get(key, {}) == before["scene_state"].get(key, {})


def test_photo_side_does_not_change_door_or_existing_worktop_geometry(env):
    svc, _, pid, zid, _ = env
    before = svc.get_project(pid)
    island = next(x["cab"] for x in before["scene_state"]["placements"]
                  if x.get("cab", {}).get("kind") == "island_storage")
    extension = [{"name": "waterfall_1", "box": [900, 0, -400, 930, 900, 400]}]
    island["worktop_extension_parts"] = extension
    mat = {"island_side": "#d5cfc5", "island_side_kind": "stone"}
    members = svc._profile_members(before, svc.get_zone(pid, zid))
    svc._photo_finish_cabinets(before, ReferenceAnalysis(referenceId="x", title="x",
                               materialPreferences=mat).materialPreferences, members)
    island_now = next(x["cab"] for x in before["scene_state"]["placements"]
                      if x.get("cab", {}).get("kind") == "island_storage")
    assert island_now["worktop_extension_parts"] == extension
    assert island_now["finish"]["front"] == "warmwhite_matte"
    assert island_now["finish"]["top"] == "stone_white"
    assert island_now["finish"]["side"] == "stone_lightgreige"


def test_gemini_extraction_receives_request_as_visual_context(monkeypatch):
    calls = []

    def parse(**args):
        calls.append(args)
        m = '{"referenceId":"ignored","title":"오크 아일랜드","materialPreferences":' \
            '{"island":"#cdae84","island_side":"#d5cfc5","wall":"#cecdc4"}}'
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=m))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse)))
    monkeypatch.setattr(ai_reference, "provider", lambda: "gemini")
    monkeypatch.setattr(ai_reference, "chat_client", lambda *_args, **_kw: client)
    analysis = ai_reference.analyze(b"photo", "image/jpeg", "original", request="배치는 그대로, 밝은 옆판 색만")
    assert "배치는 그대로, 밝은 옆판 색만" in calls[0]["messages"][1]["content"][0]["text"]
    assert analysis.referenceId == "original"
    assert analysis.materialPreferences.island_side == "#d5cfc5"
    assert analysis.materialPreferences.wall == "#cecdc4"


def test_gemini_observations_survive_invented_preset_rules(monkeypatch):
    sent = []
    def parse(**params):
        sent.append(params)
        content = ('{"referenceId":"ignored","title":"오크 아일랜드","layoutPreferences":{"primary":"island"},'
                   '"materialPreferences":{"island":"#cdae84"},"presetRules":{"requiredModules":["tall_appliance_niche"]}}')
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse)))
    monkeypatch.setattr(ai_reference, "provider", lambda: "gemini")
    monkeypatch.setattr(ai_reference, "chat_client", lambda *_args, **_kw: client)
    analysis = ai_reference.analyze(b"photo", "image/jpeg", "original", request="사진처럼 배치해 줘")
    assert analysis.layoutPreferences.primary == "island"
    assert analysis.materialPreferences.island == "#cdae84"
    assert analysis.presetRules is None
    schema = sent[0]["response_format"]["json_schema"]["schema"]
    assert "presetRules" not in schema["properties"]


def test_photo_uses_only_visible_zone_wall_and_keeps_direct_floor_choice(env):
    svc, client, pid, zid, _ = env
    original = svc.get_project(pid)
    floor = next(f for f in svc.finishes if f.kind == "floor" and f.texture != "wood")
    direct = {"id": floor.id, "tone": floor.tones[0].hex}
    response = client.post(f"/api/projects/{pid}/design/area/preview", json={
        "action": "finishes", "zone_id": zid, "finishes": {"floor": direct},
        "photo_materials": {"wall": "#d8d1cb", "wall_kind": "paint", "floor": "#806348"},
        "photo_floor_kind": "wood",
    })
    assert response.status_code == 200, response.text
    scene = response.json()["scene_state"]
    assert scene["room_floors"][zid] == direct
    assert svc.get_finish(scene["room_finishes"][zid]["id"]).texture == "paint"
    assert svc.get_project(pid) == original

    inner = svc.create_zone(pid, "living", [[2.0, 2.0], [2.8, 2.0], [2.8, 2.6], [2.0, 2.6]])
    response = client.post(f"/api/projects/{pid}/design/area/preview", json={
        "action": "finishes", "zone_id": inner["zone_id"],
        "photo_materials": {"wall": "#d8d1cb", "wall_kind": "paint", "floor": "#806348"},
        "photo_floor_kind": "wood",
    })
    assert response.status_code == 200, response.text
    inner_scene = response.json()["scene_state"]
    assert inner["zone_id"] not in inner_scene.get("room_finishes", {})
    assert inner["zone_id"] in inner_scene["room_floors"]
