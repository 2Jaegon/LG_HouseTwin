"""벽을 다시 설계할 때 계획에서 사라진 측판이 매입폭을 줄이지 않는다."""
from collections import Counter
import copy

import pytest
from fastapi.testclient import TestClient

from api import main
from core.models import Room
from core.service import Service
from core.service_assembly import AssemblyMixin
from recommender.cabinet import KINDS

FRIDGE = "G646MEE021"
RID = "ref_softwhite_display"


@pytest.fixture
def wall_kitchen(tmp_path, monkeypatch):
    """실제 API/저장/배치/판정 경로를 쓰며 이 회귀와 무관한 GLB rebuild만 생략한다."""
    service = Service(storage=tmp_path / "storage")
    pid = service.db.next_id("p")
    scan = {"source": "ugscan_roomplan_usdz", "room_json": f"projects/{pid}/scan/room.json", "scanned_by": "technician"}
    service.db.put("project", pid, service._new_project(pid, None, scan, None))
    points = [([0, 0], [6, 0]), ([6, 0], [6, 4.5]), ([6, 4.5], [0, 4.5]), ([0, 4.5], [0, 0])]
    service._save_room(pid, Room.model_validate({
        "walls": [{"wall_id": f"w{i+1}", "start": a, "end": b, "thickness_m": .1,
                   "scanned": {"length_m": 6, "height_m": 2.4}} for i, (a, b) in enumerate(points)],
        "floor": [[0, 0], [6, 0], [6, 4.5], [0, 4.5]],
    }))
    def no_asset_rebuild(project_id, *_args, **_kwargs):
        project = service.get_project(project_id)
        return {"project_id": project_id, "scene_state": project["scene_state"], "scene": project["scene"]}
    monkeypatch.setattr(service, "_rebuild", no_asset_rebuild)
    main.app.dependency_overrides[main.get_service] = lambda: service
    try:
        yield TestClient(main.app), service, pid
    finally:
        main.app.dependency_overrides.clear()


def plans(client, pid, reference_id):
    body = {"scope": "wall", "wall_id": "w1", "skus": [FRIDGE]}
    if reference_id:
        body["reference_id"] = reference_id
    response = client.post(f"/api/projects/{pid}/assembly/plans", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def apply(client, pid, candidate):
    response = client.post(f"/api/projects/{pid}/assembly/candidates/apply",
                           json={"spec": candidate["spec"], "apps": candidate["apps"]})
    assert response.status_code == 200, response.text
    assert response.json().get("ok", True), response.json()


@pytest.mark.parametrize("start_side", ["l", "r"])
@pytest.mark.parametrize("next_reference", [RID, None], ids=["photo", "basic"])
def test_photo_wall_regenerates_both_sides_without_stale_end_panels(wall_kitchen, start_side, next_reference):
    client, service, pid = wall_kitchen
    # 실제 수동 장과 고정한 수동 장은 선택 벽 바깥에 그대로 남아야 한다.
    manual = service.add_cabinet(pid, "base", center_xz=[1.5, 4.1], yaw_rad=0)["placement"]["placement_id"]
    locked = service.add_cabinet(pid, "base", center_xz=[3.0, 4.1], yaw_rad=0)["placement"]["placement_id"]
    response = client.put(f"/api/projects/{pid}/locked", json={"id": locked, "locked": True})
    assert response.status_code == 200, response.text
    before = service.get_project(pid)["scene_state"]
    keep = {x["placement_id"]: copy.deepcopy(x) for x in before["placements"] if x["placement_id"] in {manual, locked}}
    official = service.catalog.get(FRIDGE).product_dims_mm.model_dump()

    first = plans(client, pid, RID)
    assert {c["spec"]["walls"][0]["tall_side"] for c in first["candidates"]} == {"l", "r"}, first
    apply(client, pid, next(c for c in first["candidates"] if c["spec"]["walls"][0]["tall_side"] == start_side))

    regenerated = plans(client, pid, next_reference)
    # 같은 사진도 한쪽만 남는 결함을 놓치지 않도록 양쪽 안전한 후보를 모두 확인한다.
    assert {c["spec"]["walls"][0]["tall_side"] for c in regenerated["candidates"]} == {"l", "r"}, regenerated
    for candidate in regenerated["candidates"]:
        assert Counter(sku for _, sku in service._app_skus(candidate["apps"])) == Counter([FRIDGE])
        result, preview = service._try_spec(service.get_room(pid), service.get_project(pid), copy.deepcopy(candidate["spec"]), candidate["apps"])
        assert result["ok"] and not result["blocking"], result
        assert all(f["verdict"] != "no_fit" for r in result["reports"] for f in r["fit"])
        products = [x for x in preview["scene_state"]["placements"] if x.get("sku") == FRIDGE and not x.get("cab")]
        assert len(products) == 1
        assert products[0]["size_m"] == [official[a] / 1000 for a in "whd"]
    apply(client, pid, next(c for c in regenerated["candidates"] if c["spec"]["walls"][0]["tall_side"] != start_side))
    after = service.get_project(pid)["scene_state"]
    assert {x["placement_id"]: x for x in after["placements"] if x["placement_id"] in keep} == keep
    assert locked in after["locked"]
    assert service.catalog.get(FRIDGE).product_dims_mm.model_dump() == official
    assert Counter(x["sku"] for x in after["placements"] if not x.get("cab") and x.get("sku") == FRIDGE) == Counter([FRIDGE])


@pytest.mark.parametrize("end_l,end_r,filler_l,filler_r", [(False, True, 0, 40), (True, False, 30, 0), (False, False, 0, 0)])
def test_plan_owned_end_and_filler_values_explicitly_replace_previous_values(end_l, end_r, filler_l, filler_r):
    module = {"key": "fridge1", "kind": "fridge", "role": "tall", "tier": "base", "preset": "bay_fridge",
              "s0": 50, "w": 1000, "h": 2200, "d": 700,
              "end_l": end_l, "end_r": end_r, "filler_l": filler_l, "filler_r": filler_r, "sku": FRIDGE}
    finish = {"front": "white_matte", "body": "white_matte", "handle": "push"}
    rows = AssemblyMixin._asm_rows({"modules": [module]}, {"fridge1": "previous"}, {"previous": {"finish": finish}})
    row = rows["base"][0]
    expected = {"end_l": 18 if end_l else 0, "end_r": 18 if end_r else 0, "filler_l": filler_l, "filler_r": filler_r}
    for key, value in expected.items():
        if key in KINDS["fridge"]["parts"]:
            assert row.get("parts", {}).get(key) == value
    assert row["id"] == "previous" and row["finish"] == finish
    assert row["outer_mm"] == {a: module[a] for a in "whd"}
