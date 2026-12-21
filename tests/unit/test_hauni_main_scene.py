"""Main chat scene actions obtain targets and placements from the editor service."""
import math

import pytest

from core import config
from core.accounts import Conflict
from core.models import Room
from core.service import Invalid, Service


@pytest.fixture
def scene(tmp_path):
    svc = Service(storage=tmp_path / "storage")
    data = (config.ROOT / "data/samples/synthetic_room.usdz").read_bytes()
    pid = svc.create_project_from_usdz(data, "sample.usdz")["project_id"]
    floor = [[0, 0], [8, 0], [8, 5], [0, 5]]

    def obj(ident, category, x, z, *, fixed=False):
        return {"object_id": ident, "category": category, "bbox_m": {"w": .6, "h": .8, "d": .6},
                "position": [x, .4, z], "yaw_rad": 0, **({"scan_depth_m": .6} if fixed else {})}

    svc._save_room(pid, Room.model_validate({
        "floor": floor,
        "walls": [{"wall_id": f"w{i}", "start": a, "end": b, "thickness_m": .1,
                   "scanned": {"length_m": abs(b[0] - a[0]) + abs(b[1] - a[1]), "height_m": 2.6}}
                  for i, (a, b) in enumerate(zip(floor, floor[1:] + floor[:1]))],
        "objects": [obj("sofa", "sofa", 2, 2), obj("seat", "chair", 3, 2),
                    obj("built_in", "storage", 6, 3, fixed=True)],
    }))
    zone = svc.create_zone(pid, "living", [[0, 0], [5.8, 0], [5.8, 5], [0, 5]])["zone_id"]
    fridge = svc.place_at(pid, "G646MEE021", [7, 1.5], snap=False, slot=False)["placement"]["placement_id"]
    table = svc.place_at(pid, "decor:table", [4, 3], snap=False, slot=False)["placement"]["placement_id"]
    return svc, pid, zone, fridge, table


def test_hash_and_bulk_targets_use_current_inventory(scene):
    from core.hauni_main_scene import bulk_targets, explicit_targets, inventory, operate

    svc, pid, zone, fridge, table = scene
    svc.set_locked(pid, "seat")
    rows = inventory(svc, pid)
    sofa = next(row for row in rows if row["id"] == "sofa")
    assert sofa["zone_id"] == zone and sofa["category"] == "sofa"
    targets, missing = explicit_targets(f"#{sofa['hash']}를 가려줘", rows)
    assert targets == [sofa] and not missing
    assert set(bulk_targets(rows)) == {("object", "sofa"), ("placement", table)}
    before = svc.get_project(pid)
    preview = operate(svc, pid, "remove", bulk_targets(rows))
    assert not preview["applied"] and svc.get_project(pid) == before
    change = operate(svc, pid, "remove", bulk_targets(rows), version=before["version"], commit=True)
    assert change["applied"] and change["undo"]
    after = svc.get_project(pid)["scene_state"]
    assert [p["placement_id"] for p in after["placements"]] == [fridge]
    assert after["hidden_objects"] == ["sofa"]
    svc.assembly_undo(pid)
    restored = svc.get_project(pid)["scene_state"]
    assert table in {p["placement_id"] for p in restored["placements"]}
    assert "sofa" not in restored.get("hidden_objects", [])


def test_dependency_and_stale_preview_never_mutate(scene):
    from core.hauni_main_scene import inventory, operate

    svc, pid, _, fridge, table = scene
    before = svc.get_project(pid)
    svc.set_locked(pid, "seat")
    with pytest.raises(Conflict):
        operate(svc, pid, "remove", [("object", "sofa")], version=before["version"], commit=True)
    p = svc.get_project(pid)
    next(x for x in p["scene_state"]["placements"] if x["placement_id"] == fridge)["on"] = table
    svc._save_project(p)
    rows = inventory(svc, pid)
    assert not next(row for row in rows if row["id"] == table)["editable"]
    current = svc.get_project(pid)
    with pytest.raises(Invalid):
        operate(svc, pid, "remove", [("placement", table)], version=current["version"], commit=True)
    assert svc.get_project(pid) == current


def test_move_and_rotate_use_existing_sweep_and_server_units(scene):
    from core.hauni_main_scene import operate

    svc, pid, _, _, _ = scene
    before = svc.get_project(pid)
    assert not operate(svc, pid, "move", [("object", "sofa")], right_cm=100)["ok"]
    with pytest.raises(Invalid):
        operate(svc, pid, "move", [("object", "sofa")], right_cm=float("inf"))
    assert svc.get_project(pid) == before
    to = operate(svc, pid, "move", [("object", "sofa")], version=before["version"],
                 right_cm=-30, commit=True)
    assert to["applied"]
    assert svc.get_project(pid)["scene_state"]["object_poses"]["sofa"]["center_xz"] == pytest.approx([1.7, 2])
    turn = operate(svc, pid, "rotate", [("object", "sofa")], version=svc.get_project(pid)["version"],
                   turn_deg=45, commit=True)
    assert turn["applied"]
    assert svc.get_project(pid)["scene_state"]["object_poses"]["sofa"]["yaw_rad"] == pytest.approx(math.pi / 4)
    svc.assembly_undo(pid)
    assert svc.get_project(pid)["scene_state"]["object_poses"]["sofa"]["yaw_rad"] == pytest.approx(0)


def test_bulk_scope_keeps_locked_and_connected_items_and_respects_zone(scene):
    from core.hauni_main_scene import bulk_skipped, bulk_targets, inventory, operate

    svc, pid, zone, fridge, table = scene
    svc.set_locked(pid, "seat")
    rows = inventory(svc, pid)
    assert bulk_targets(rows, zone, scope="appliances") == []
    assert bulk_targets(rows, scope="appliances") == [("placement", fridge)]
    assert set(bulk_targets(rows, scope="both")) == {
        ("object", "sofa"), ("placement", table), ("placement", fridge)}
    assert ("object", "built_in") not in bulk_targets(rows, scope="both")
    assert any(item["ref"] == "object:seat" and "잠금" in item["reason"]
               for item in bulk_skipped(rows, scope="both"))
    before = svc.get_project(pid)
    applied = operate(svc, pid, "remove", bulk_targets(rows, scope="appliances"), bulk=True,
                      version=before["version"], commit=True)
    assert applied["applied"]
    after = svc.get_project(pid)["scene_state"]
    assert [x["placement_id"] for x in after["placements"]] == [table]
    assert not after.get("hidden_objects")


def test_named_wall_tone_changes_one_wall_without_editing_room_geometry(scene):
    from core.hauni_main_scene import WALL_COLORS, inventory, operate

    svc, pid, _, _, _ = scene
    root = svc.get_project(pid)
    root["scene_state"]["wall_colors"] = {"w1": "#333333"}
    svc._save_project(root)
    before = svc.get_project(pid)
    target = [("wall", "w0")]
    assert next(row for row in inventory(svc, pid) if row["ref"] == "wall:w0")["wall_surface"]
    with pytest.raises(Invalid, match="색"):
        operate(svc, pid, "wall_paint", target)
    with pytest.raises(Invalid, match="색"):
        operate(svc, pid, "wall_paint", target, wall_color="#012345")
    proposal = operate(svc, pid, "wall_paint", target, wall_color="blue", version=before["version"])
    assert proposal["finish"]["label"] == WALL_COLORS["blue"]
    assert proposal["finish"]["hex"] in {tone.hex for f in svc.finishes if f.kind == "wall" for tone in f.tones}
    assert svc.get_project(pid) == before
    room_before = svc.get_room(pid)
    applied = operate(svc, pid, "wall_paint", target, wall_color="blue", version=before["version"], commit=True)
    scene_after = svc.get_project(pid)["scene_state"]
    assert applied["changed"] and applied["undo"]
    assert scene_after["wall_colors"] == {"w0": proposal["finish"]["hex"], "w1": "#333333"}
    assert scene_after["placements"] == before["scene_state"]["placements"]
    assert svc.get_room(pid) == room_before
    svc.assembly_undo(pid)
    assert svc.get_project(pid)["scene_state"]["wall_colors"] == {"w1": "#333333"}


def test_whole_loose_group_can_be_cleared_but_its_locked_partner_prevents_it(scene):
    from core.hauni_main_scene import bulk_targets, inventory, operate

    svc, pid, zone, _, table = scene
    chair = svc.place_at(pid, "decor:chair", [4.7, 1.8], snap=False, slot=False)["placement"]["placement_id"]
    svc.create_group(pid, [table, chair])
    rows = inventory(svc, pid)
    assert {("placement", table), ("placement", chair)} <= set(bulk_targets(rows, zone))
    with pytest.raises(Invalid, match="연결"):
        operate(svc, pid, "remove", [("placement", table)], bulk=True)
    svc.set_locked(pid, chair)
    assert not ({("placement", table), ("placement", chair)} & set(bulk_targets(inventory(svc, pid), zone)))


def test_placed_partition_uses_existing_hex_field_for_wall_color(scene):
    from core.hauni_main_scene import inventory, operate

    svc, pid, _, _, _ = scene
    partition = svc.place_at(pid, "decor:partition", [6, 2.3], snap=False, slot=False)["placement"]["placement_id"]
    before = svc.get_project(pid)
    assert next(row for row in inventory(svc, pid) if row["id"] == partition)["wall_surface"]
    result = operate(svc, pid, "wall_paint", [("placement", partition)], wall_color="cream",
                     version=before["version"], commit=True)
    stored = svc.get_project(pid)["scene_state"]
    assert next(p for p in stored["placements"] if p["placement_id"] == partition)["hex"] == result["finish"]["hex"]
    assert "wall_colors" not in stored
    svc.assembly_undo(pid)
    restored = svc.get_project(pid)["scene_state"]["placements"]
    assert restored == before["scene_state"]["placements"]
