"""Photo request targets are resolved against the selected project and draft."""
from collections import Counter

import pytest

from .test_area_chat_photo import IMAGE, vision
from .test_design_profile_apply import env, geometry
from .test_kitchen_design_contract import DW, FRIDGE, kitchen, zone


USER_EXAMPLE = "냉장고만 놔두고 식기세척기는 없앨 거야. 나머지 가구는 다 유지해 주고 사진과 같이 분위기만 바꿔 줘."


def post_photo(client, pid, zid, text, skus=(), confirmation=None):
    body = {
        "prompt": text, "image": IMAGE,
        "design": {"zone_id": zid, "area_first": True, "scope": "kitchen", "skus": list(skus)},
    }
    if confirmation is not None:
        body["photo_confirmation"] = confirmation
    response = client.post(f"/api/projects/{pid}/assist", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def post_area(client, pid, zid, turn, path="preview", **extra):
    return client.post(f"/api/projects/{pid}/design/area/{path}", json={
        "zone_id": zid, "action": "finishes", "photo_materials": turn["reference"]["materialPreferences"],
        "photo_changes_token": turn["photo_changes_token"], **extra,
    })


def test_photo_removes_only_the_named_instance_applies_and_undoes(env, vision):
    service, client, pid, zid, outside = env
    service.add_cabinet(pid, "dishwasher", sku=DW, center_xz=[1.2, 2.6], yaw_rad=0, snap=False)
    original = service.get_project(pid)
    removed, = [x for x in original["scene_state"]["placements"] if x["sku"] == DW]
    turn = post_photo(client, pid, zid, USER_EXAMPLE)
    assert (turn["status"], turn["mode"], turn["preview"]) == ("ready", "finish", "finishes")
    assert turn["message"] == "냉장고·기존 가구 유지 / 식기세척기 제외 / 사진의 색·마감 반영"
    assert turn["object_changes"] == {"remove_ids": [removed["placement_id"]], "remove_skus": [],
                                      "keep_labels": ["냉장고", "기존 가구"], "remove_labels": ["식기세척기"]}
    preview = post_area(client, pid, zid, turn)
    assert preview.status_code == 200 and preview.json()["ok"], preview.text
    result = preview.json()
    assert geometry({"scene_state": result["scene_state"]}) == {
        key: value for key, value in geometry(original).items() if key != removed["placement_id"]
    }
    assert result["scene_state"]["room_floors"][zid]
    assert next(x for x in result["scene_state"]["placements"] if x["placement_id"] == outside) == next(
        x for x in original["scene_state"]["placements"] if x["placement_id"] == outside)
    assert service.get_project(pid) == original
    applied = post_area(client, pid, zid, turn, "apply", expected_fingerprint=result["fingerprint"])
    assert applied.status_code == 200 and applied.json()["ok"], applied.text
    assert not any(x["sku"] == DW for x in service.get_project(pid)["scene_state"]["placements"])
    undone = client.post(f"/api/projects/{pid}/assembly/undo")
    assert undone.status_code == 200 and geometry(undone.json()) == geometry(original)


@pytest.mark.parametrize("text", ["식세기는 이번 안에서 뺄게요. 사진 색만", "식기세척기는 없앨 거예요. 사진처럼 마감만",
                                  "식세기 없이 해 주세요. 사진 같은 분위기로"])
def test_photo_pending_selection_is_removed_from_preview_input_only(kitchen, vision, text):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    original = service.get_project(pid)
    turn = post_photo(client, pid, zid, text, [FRIDGE, DW])
    assert turn["mode"] == "finish" and turn["preview"] == "plans"
    assert turn["object_changes"]["remove_skus"] == [DW]
    assert turn["object_changes"]["remove_ids"] == []
    assert Counter([FRIDGE, DW]) - Counter(turn["object_changes"]["remove_skus"]) == Counter([FRIDGE])
    assert service.get_project(pid) == original


def test_photo_asks_once_to_choose_placed_or_pending_and_rejects_cross_zone(kitchen, vision):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [4, 0], [4, 4], [0, 4]])
    other = zone(client, pid, [[4.2, 0], [6, 0], [6, 4], [4.2, 4]])
    service.add_cabinet(pid, "dishwasher", sku=DW, center_xz=[1.5, 2], yaw_rad=0, snap=False)
    placed, = [x for x in service.get_project(pid)["scene_state"]["placements"] if x["sku"] == DW]
    original = service.get_project(pid)
    prompt = "식세기 빼고 사진 같은 분위기로"
    ask = post_photo(client, pid, zid, prompt, [DW])
    assert ask["status"] == "needs_confirmation"
    assert len(ask["choices"]) == 2
    chosen = next(choice for choice in ask["choices"] if "배치" in choice["label"])
    confirmation = {"token": ask["clarification_token"], "target_id": chosen["target_id"]}
    ready = post_photo(client, pid, zid, prompt, [DW], confirmation)
    assert ready["status"] == "ready"
    assert ready["object_changes"]["remove_ids"] == [placed["placement_id"]]
    assert ready["object_changes"]["remove_skus"] == []
    assert post_area(client, pid, other, ready).status_code == 409
    pending_only = post_photo(client, pid, zid, "담아둔 식세기만 빼고 사진 색만", [DW])
    assert pending_only["status"] == "ready"
    assert pending_only["object_changes"]["remove_skus"] == [DW]
    assert not pending_only["object_changes"]["remove_ids"]
    placed_only = post_photo(client, pid, zid, "이미 놓인 식세기만 빼고 사진 색만", [DW])
    assert placed_only["status"] == "ready"
    assert placed_only["object_changes"]["remove_ids"] == [placed["placement_id"]]
    assert not placed_only["object_changes"]["remove_skus"]

    assert service.get_project(pid) == original


def test_photo_conflicting_commands_require_one_explicit_choice(kitchen, vision):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    prompt = "식기세척기는 유지해 줘. 그리고 식세기는 빼고 사진의 색만 반영해 줘."
    ask = post_photo(client, pid, zid, prompt, [FRIDGE, DW])
    assert ask["status"] == "needs_confirmation" and len(ask["choices"]) == 2
    keep = next(choice for choice in ask["choices"] if choice["label"].endswith("유지"))
    confirmed = post_photo(client, pid, zid, prompt, [FRIDGE, DW],
                           {"token": ask["clarification_token"], "target_id": keep["target_id"]})
    assert confirmed["status"] == "ready"
    assert confirmed["object_changes"]["keep_labels"] == ["식기세척기"]
    assert confirmed["object_changes"]["remove_ids"] == confirmed["object_changes"]["remove_skus"] == []


def test_photo_furniture_removal_keeps_other_group_members_and_undo_restores_group(env, vision):
    service, client, pid, zid, outside = env
    table = service.place_at(pid, "decor:dining_table_round_cluster_s", [1, 2.7], yaw_rad=0, snap=False)["placement"]
    inside = next(x for x in service.get_project(pid)["scene_state"]["placements"]
                  if x.get("cab") and x["placement_id"] != outside)
    service.create_group(pid, [table["placement_id"], inside["placement_id"], outside])
    original = service.get_project(pid)
    ready = post_photo(client, pid, zid, "식탁을 빼고 사진의 색만 반영해 줘")
    assert ready["object_changes"]["remove_ids"] == [table["placement_id"]], ready
    preview = post_area(client, pid, zid, ready)
    assert preview.status_code == 200 and preview.json()["ok"], preview.text
    apply_body = {"expected_fingerprint": preview.json()["fingerprint"]}
    assert post_area(client, pid, zid, ready, "apply", **apply_body).status_code == 200
    undone = client.post(f"/api/projects/{pid}/assembly/undo").json()
    assert undone["scene_state"]["groups"] == original["scene_state"]["groups"]
    assert geometry(undone) == geometry(original)


def test_photo_reports_outside_target_without_removal_and_refuses_forged_token(env, vision):
    service, client, pid, zid, outside = env
    original = service.get_project(pid)
    turn = post_photo(client, pid, zid, f"#{outside} 가구를 빼고 사진의 색만 반영해 줘")
    assert turn["status"] == "ready"
    assert turn["object_changes"]["remove_ids"] == []
    wrong = {**turn, "photo_changes_token": "user-supplied"}
    assert post_area(client, pid, zid, wrong).status_code == 409
    assert service.get_project(pid) == original



def test_photo_quantity_clarification_selects_all_requested_units(kitchen, vision, monkeypatch):
    client, service, pid = kitchen
    zid = zone(client, pid, [[0, 0], [6, 0], [6, 4.5], [0, 4.5]])
    prompt = "식세기 두 대를 빼고 색만 반영해 줘"
    monkeypatch.setattr("core.ai_photo_intent.read_photo_intent",
                        lambda text: {"keep": [], "remove": ["식세기 두 대"], "mode": "finish"})
    ask = post_photo(client, pid, zid, prompt, [FRIDGE, DW, DW, DW])
    assert ask["status"] == "needs_confirmation" and len(ask["choices"]) == 3
    confirmed = post_photo(client, pid, zid, prompt, [FRIDGE, DW, DW, DW],
                           {"token": ask["clarification_token"], "target_id": ask["choices"][0]["target_id"]})
    assert confirmed["status"] == "ready"
    assert confirmed["object_changes"]["remove_skus"] == [DW, DW]


def test_layout_photo_protects_keep_targets_in_the_selected_area(env, vision, monkeypatch):
    service, client, pid, zid, outside = env
    kept = service.place_at(pid, "decor:dining_table_round_cluster_s", [1, 2.7], yaw_rad=0, snap=False)["placement"]
    before = service.get_project(pid)
    monkeypatch.setattr("core.ai_photo_intent.read_photo_intent",
                        lambda text: {"keep": ["기존 가구"], "remove": [], "mode": "layout"})
    turn = post_photo(client, pid, zid, "기존 가구를 유지하고 사진처럼 해 줘", [FRIDGE])
    assert (turn["status"], turn["preview"], turn["mode"]) == ("ready", "plans", "layout")
    assert kept["placement_id"] in turn["keep_ids"] and outside not in turn["keep_ids"]
    assert service.get_project(pid) == before


def test_photo_with_existing_scene_does_not_rearrange_objects_after_unresolved_edit(env, vision, monkeypatch):
    service, client, pid, zid, _ = env
    monkeypatch.setattr("core.ai_photo_intent.read_photo_intent",
                        lambda text: {"keep": [], "remove": ["식기세척기"], "mode": "layout"})
    turn = post_photo(client, pid, zid, "식기세척기는 빼고 사진처럼 해 줘", [FRIDGE])
    assert (turn["status"], turn["preview"], turn["mode"]) == ("ready", "finishes", "finish")



def test_photo_removal_clears_the_saved_wall_appliance_slot_without_reflow(env, vision):
    service, client, pid, zid, _ = env
    wall = service.get_room(pid).walls[0].wall_id
    filled = service.assembly_autofill(pid, {"wall_id": wall, "apps": {
        "fridges": [{"sku": "G646GBB031"}], "dishwasher": {"sku": DW}, "cooktop": None,
    }}, True)
    assert filled["assembly_result"]["ok"], filled
    original = service.get_project(pid)
    removed, = [x for x in original["scene_state"]["placements"] if x["sku"] == DW]
    assert original["scene_state"]["kitchen_assembly"]["runs"][0]["apps"]["dishwasher"]["sku"] == DW
    ready = post_photo(client, pid, zid, "식세기 없이 사진의 색만 바꿔 줘")
    assert ready["object_changes"]["remove_ids"] == [removed["placement_id"]], ready
    preview = post_area(client, pid, zid, ready).json()
    assert preview["ok"], preview
    run = preview["scene_state"]["kitchen_assembly"]["runs"][0]
    slot = next(slot for slot in run["slots"] if slot["placement_id"] == removed["in_cab"])
    assert slot["sku"] is None and run["apps"]["dishwasher"] is None
    assert geometry({"scene_state": preview["scene_state"]}) == {
        key: value for key, value in geometry(original).items() if key != removed["placement_id"]
    }
