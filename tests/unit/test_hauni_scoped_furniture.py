"""Deterministic plans for the opt-in free-text design path."""
import pytest

from core import config
from core.accounts import Conflict
from core.models import Room
from core.service import Invalid, Service


@pytest.fixture
def home(tmp_path):
    svc = Service(storage=tmp_path / "storage")
    data = (config.ROOT / "data/samples/synthetic_room.usdz").read_bytes()
    pid = svc.create_project_from_usdz(data, "sample.usdz")["project_id"]
    floor = [[0, 0], [8, 0], [8, 5], [0, 5]]
    def obj(ident, category, size, x, z):
        w, h, d = size
        return {"object_id": ident, "category": category, "bbox_m": {"w": w, "h": h, "d": d},
                "position": [x, h / 2, z], "yaw_rad": 0}
    svc._save_room(pid, Room.model_validate({
        "floor": floor,
        "walls": [{"wall_id": f"w{i}", "start": a, "end": b, "thickness_m": .1,
                   "scanned": {"length_m": abs(b[0] - a[0]) + abs(b[1] - a[1]), "height_m": 2.6}}
                  for i, (a, b) in enumerate(zip(floor, floor[1:] + floor[:1]))],
        "objects": [obj("table", "table", [1.2, .4, .6], 2.7, 2.5),
                    obj("sofa", "sofa", [2, .8, .8], 2.7, 4.35),
                    obj("other", "table", [1.2, .4, .6], 7, 2.2)],
    }))
    zid = svc.create_zone(pid, "living", [[0, 0], [5.8, 0], [5.8, 5], [0, 5]])["zone_id"]
    return svc, pid, zid


def test_proposal_changes_only_the_selected_target_and_restores_original_before_lighting(home):
    svc, pid, zid = home
    before = svc.get_project(pid)
    a = svc.design_furniture_plan(pid, zid, [{"action": "keep", "target_id": "sofa"},
                                            {"action": "replace", "target_id": "table"}], "nordic")
    ops = a["proposals"][0]["ops"]
    assert {o.get("object_id") for o in ops if o["op"] == "hide"} == {"table"}
    preview = svc.furniture_style_preview(pid, zid, ops, verified=True)["scene_state"]
    assert set(preview.get("hidden_objects", [])) == {"table"}
    assert svc.get_project(pid) == before

    b = svc.design_furniture_plan(pid, zid, [{"action": "restore", "target_id": "table"},
                                            {"action": "replace", "category": "light"}], "nordic")
    ops = b["proposals"][0]["ops"]
    assert [o["op"] for o in ops] == ["light"]
    preview = svc.furniture_style_preview(pid, zid, ops, verified=True)["scene_state"]
    assert not preview["hidden_objects"] and not preview["placements"]
    assert not preview["ceiling_lights"][0]["installation_verified"]
    assert svc.get_project(pid) == before

    with pytest.raises(Conflict, match="조명"):
        svc.furniture_style_apply(pid, zid, ops)
    applied = svc.furniture_style_apply(pid, zid, ops, verified=True)
    saved = Service(storage=svc.root).get_project(pid)["scene_state"]
    assert saved["ceiling_lights"] == applied["scene_state"]["ceiling_lights"]
    assert not saved["hidden_objects"]
    svc.assembly_undo(pid)
    assert not svc.get_project(pid)["scene_state"].get("ceiling_lights")


def test_locked_and_other_zone_are_rejected_with_reasons(home):
    svc, pid, zid = home
    svc.set_locked(pid, "sofa")
    locked = svc.design_furniture_plan(pid, zid, [{"action": "replace", "target_id": "sofa"}], "nordic")
    assert not locked["proposals"] and locked["blockers"][0]["code"] == "locked"
    invalid = svc.design_furniture_plan(pid, zid, [{"action": "replace", "target_id": "other"}], "nordic")
    assert not invalid["proposals"] and invalid["blockers"][0]["code"] == "invalid_target"


def test_finish_preview_changes_only_selected_surface_and_undoes(home):
    svc, pid, zid = home
    before = svc.get_project(pid)
    out = svc.design_furniture_plan(pid, zid, [], "nordic", finishes={"floor": {}})
    ops = out["proposals"][0]["ops"]
    preview = svc.furniture_style_preview(pid, zid, ops, verified=True)["scene_state"]
    assert set(preview["room_floors"]) == {zid}
    assert "room_finishes" not in preview and not preview["placements"]
    assert svc.get_project(pid) == before
    with pytest.raises(Invalid):
        svc.furniture_style_preview(pid, zid, ops)
    svc.furniture_style_apply(pid, zid, ops, verified=True)
    svc.assembly_undo(pid)
    assert "room_floors" not in svc.get_project(pid)["scene_state"]


def test_visible_pendant_replacement_preserves_id_and_undoes(home):
    svc, pid, zid = home
    old = svc.place_light(pid, {"model": "dome1", "center_xz": [3.5, 2], "bottom_mm": 2100, "dry_run": False})
    assert old["applied"], old["check"]
    ident = old["light"]["light_id"]
    before = svc.get_project(pid)
    out = svc.design_furniture_plan(pid, zid, [{"action": "replace", "target_id": ident}], "nordic")
    assert out["proposals"], out
    ops = out["proposals"][0]["ops"]
    lights = svc.furniture_style_preview(pid, zid, ops, verified=True)["scene_state"]["ceiling_lights"]
    assert [(x["light_id"], x["model"]) for x in lights] == [(ident, "globe1")]
    assert svc.get_project(pid) == before
    svc.furniture_style_apply(pid, zid, ops, verified=True, expected_version=before["version"])
    svc.assembly_undo(pid)
    assert svc.get_project(pid)["scene_state"]["ceiling_lights"][0]["model"] == "dome1"
    svc.assembly_undo(pid, redo=True)
    assert svc.get_project(pid)["scene_state"]["ceiling_lights"][0]["model"] == "globe1"


def test_appliance_search_uses_catalog_and_utility_checks_and_rejects_stale_plan(home):
    svc, pid, zid = home
    old = svc.get_project(pid)
    out = svc.design_furniture_plan(pid, zid, [{"action": "add", "category": "air_purifier"}])
    assert out["proposals"], out
    ops = out["proposals"][0]["ops"]
    assert len(ops) == 1 and svc.catalog.get(ops[0]["sku"]).category == "air_purifier"
    proposed = svc.furniture_style_preview(pid, zid, ops, verified=True, expected_version=old["version"])
    assert proposed["scene_state"]["placements"][0]["sku"] == ops[0]["sku"]
    assert any(r["code"] == "power_loc" for r in proposed["unknowns"])
    assert svc.get_project(pid) == old
    svc.set_locked(pid, "sofa")
    with pytest.raises(Conflict):
        svc.furniture_style_apply(pid, zid, ops, verified=True, expected_version=old["version"])
    assert svc.get_project(pid)["scene_state"]["placements"] == []


def test_catalog_exact_filter_never_suggests_a_different_model(home):
    svc, pid, zid = home
    p = svc.catalog.get("AS305DWWL")
    p.withdrawn = True
    out = svc.design_furniture_plan(pid, zid, [{"action": "add", "category": "air_purifier", "product_id": p.sku}],
                                    alternative=True)
    assert not out["proposals"] and out["blockers"][0]["code"] == "no_candidate"
