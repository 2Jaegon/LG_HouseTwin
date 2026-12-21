"""Model-selected current-scene work goes through a read-only preview before apply."""
import pytest

from core import config
from core.accounts import Conflict
from core.models import Room
from core.service import Service
from recommender.style_ref import builtin


@pytest.fixture
def furnished(tmp_path):
    svc = Service(storage=tmp_path / "storage")
    sample = config.ROOT / "data/samples/synthetic_room.usdz"
    pid = svc.create_project_from_usdz(sample.read_bytes(), sample.name)["project_id"]
    floor = [[0, 0], [8, 0], [8, 5], [0, 5]]
    walls = [{"wall_id": f"w{i}", "start": a, "end": b, "thickness_m": .1,
              "scanned": {"length_m": abs(b[0] - a[0]) + abs(b[1] - a[1]), "height_m": 2.6}}
             for i, (a, b) in enumerate(zip(floor, floor[1:] + floor[:1]))]
    door = {"opening_id": "door1", "type": "door", "wall_id": "w2", "offset_m": .6,
            "width_m": .8, "height_m": 2.05, "sill_m": 0}
    svc._save_room(pid, Room.model_validate({"floor": floor, "walls": walls, "openings": [door]}))
    svc.confirm_run(pid, {"wall_id": "w0", "room": "kitchen", "absolute": True,
                          "rows": {"base": [{"preset": "base_door", "s_mm": 600, "outer_mm": {"w": 636}},
                                            {"preset": "base_door", "s_mm": 1350}], "wall": []},
                          "start_mm": {"base": 0, "wall": 0}})
    a = svc.place_at(pid, "decor:table", [2, 3], snap=False, slot=False, size_m=[.8, .74, .75])["placement"]["placement_id"]
    b = svc.place_at(pid, "decor:table", [6, 3], snap=False, slot=False, size_m=[.8, .74, .75])["placement"]["placement_id"]
    state = svc.get_project(pid)
    next(p for p in state["scene_state"]["placements"] if p["placement_id"] == a)["hauni_design"] = True
    svc._save_project(state)
    return svc, pid, a, b


def _positions(scene):
    return {p["placement_id"]: (p["sku"], p["center_xz"], p["yaw_rad"], p["size_m"])
            for p in scene["placements"]}


def test_white_wood_changes_only_live_surfaces_and_undoes(furnished):
    svc, pid, _, _ = furnished
    before = svc.get_project(pid)
    version = before["version"]
    req = {"style": "white_wood"}
    out = svc._main_current_edit(pid, "current_style", req, version=version)
    assert out["can_apply"] and not out["changed"], out
    assert "집 전체" in out["message"]
    preview = out["scene_state"]
    assert sorted(preview["finish_ids"]) == ["floor", "wall"]
    assert preview["materials"]["door"]
    assert any(x.get("cab") and x["cab"]["finish"]["front"] == "lightoak" for x in preview["placements"])
    assert _positions(preview) == _positions(before["scene_state"])
    assert svc.get_project(pid) == before
    applied = svc._main_current_edit(pid, "current_style", req, version=version, commit=True)
    assert applied["changed"] and applied["undo"]
    assert _positions(svc.get_project(pid)["scene_state"]) == _positions(preview)
    svc.assembly_undo(pid)
    assert "finish_ids" not in svc.get_project(pid)["scene_state"]


@pytest.mark.parametrize(("name", "label"), [(None, "주방"), ("가족 주방", "가족 주방")])
def test_current_style_preview_names_the_selected_area(furnished, name, label):
    svc, pid, _, _ = furnished
    zone = svc.create_zone(pid, "kitchen", [[0, 0], [4, 0], [4, 4], [0, 4]], name=name)
    before = svc.get_project(pid)
    out = svc._main_current_edit(pid, "current_style",
                                {"style": "white_wood", "zone_id": zone["zone_id"], "surfaces": ["cabinet"]},
                                version=before["version"])
    assert out["can_apply"], out
    assert out["message"].startswith(f"{label}에 ")
    assert svc.get_project(pid) == before


def test_wall_only_keeps_old_floor_and_cabinets(furnished):
    svc, pid, _, _ = furnished
    before = svc.get_project(pid)
    req = {"style": "white_wood", "surfaces": ["wall"]}
    out = svc._main_current_edit(pid, "current_style", req, version=before["version"])
    assert out["can_apply"], out
    state = out["scene_state"]
    assert set(state["finish_ids"]) == {"wall"}
    assert state["placements"] == before["scene_state"]["placements"]


def test_add_dishwasher_changes_one_bay_and_reports_utility_checks(furnished, monkeypatch):
    svc, pid, _, _ = furnished
    before = svc.get_project(pid)
    req = {"sku": "DUE6BGE"}
    def reject_id_allocation(*_args, **_kwargs):
        pytest.fail("preview consumed a persistent placement identifier")

    with monkeypatch.context() as preview_only:
        preview_only.setattr(svc.db, "next_id", reject_id_allocation)
        out = svc._main_current_edit(pid, "add_dishwasher", req, version=before["version"])
        again = svc._main_current_edit(pid, "add_dishwasher", req, version=before["version"])
    assert out["fingerprint"] == again["fingerprint"]
    assert out["can_apply"] and out["unknowns"], out
    state = out["scene_state"]
    washer, = [p for p in state["placements"] if p["sku"] == req["sku"]]
    assert washer["in_cab"]
    prior = _positions(before["scene_state"])
    still = _positions(state)
    assert all(still[pid] == pose for pid, pose in prior.items() if pid != washer["in_cab"])
    assert svc.get_project(pid) == before
    req["expected_fingerprint"] = out["fingerprint"]
    result = svc._main_current_edit(pid, "add_dishwasher", req, version=before["version"], commit=True)
    assert result["changed"]
    saved = svc.get_project(pid)["scene_state"]
    real, = [p for p in saved["placements"] if p["sku"] == req["sku"]]
    assert real["placement_id"].startswith("pl_") and real["in_cab"] == washer["in_cab"]
    assert real["placement_id"] != washer["placement_id"]
    assert saved["placements"][0]["cab"]["appliance"] == real["placement_id"]
    assert (real["center_xz"], real["yaw_rad"], real["size_m"]) == (washer["center_xz"], washer["yaw_rad"], washer["size_m"])
    svc.assembly_undo(pid)
    assert _positions(svc.get_project(pid)["scene_state"]) == prior


def test_dining_resize_only_changes_hauni_table_and_stale_apply_is_blocked(furnished):
    svc, pid, hauni, manual = furnished
    before = svc.get_project(pid)
    req = {"people_count": 4}
    out = svc._main_current_edit(pid, "resize_dining", req, version=before["version"])
    assert out["can_apply"], out
    prior, rendered = _positions(before["scene_state"]), _positions(out["scene_state"])
    assert rendered[hauni][:3] == prior[hauni][:3]
    assert rendered[hauni][3] == [1.4, .74, .8]
    assert rendered[manual] == prior[manual]
    assert out["scene_state"]["home"] == before["scene_state"]["home"]
    svc.set_locked(pid, hauni)
    with pytest.raises(Conflict):
        svc._main_current_edit(pid, "resize_dining", req, version=before["version"], commit=True)
    after = svc.get_project(pid)
    denied = svc._main_current_edit(pid, "resize_dining", req, version=after["version"])
    assert not denied["can_apply"] and "잠금" in denied["message"]
    assert svc.get_project(pid) == after


def test_600_mm_dishwasher_opening_can_use_two_existing_adjacent_cabinet_sides(furnished):
    svc, pid, _, _ = furnished
    p = svc.get_project(pid)
    run, = p["scene_state"]["cab_runs"]
    spec = svc._run_spec(run, {x["placement_id"]: x for x in p["scene_state"]["placements"]})
    middle = spec["rows"]["base"][1]
    middle["s_mm"] = 1236
    spec["rows"]["base"].append({"preset": "base_door", "s_mm": 1836})
    svc.confirm_run(pid, spec)
    last = svc.get_project(pid)
    out = svc._main_current_edit(pid, "add_dishwasher", {"sku": "DUE6BGE", "target_id": middle["id"]},
                                 version=last["version"])
    assert out["can_apply"], out
    room = out["scene_state"]
    candidate = next(x for x in room["placements"] if x["placement_id"] == middle["id"])
    assert candidate["cab"]["outer_mm"]["w"] == 600
    assert candidate["cab"]["parts"]["side_l"] == candidate["cab"]["parts"]["side_r"] == 0
    assert _positions(room)["pl_001"] == _positions(last["scene_state"])["pl_001"]


def test_photo_keeps_unobserved_cabinet_and_door_materials(furnished):
    svc, pid, _, _ = furnished
    before = svc.get_project(pid)
    observed = builtin()[0].model_dump()
    observed["materialPreferences"] = {"wall": "#EADCC5", "wall_kind": "paint"}
    req = {"reference_analysis": observed, "surfaces": ["wall", "cabinet", "door"]}
    out = svc._main_current_edit(pid, "current_style", req, version=before["version"])
    assert out["can_apply"], out
    assert set(out["scene_state"]["finish_ids"]) == {"wall"}
    assert out["scene_state"]["placements"] == before["scene_state"]["placements"]
    assert "door" not in out["scene_state"]["materials"]
    assert any("장 앞면" in msg for msg in out["unknowns"]) and any("방문" in msg for msg in out["unknowns"])
    assert svc.get_project(pid) == before
