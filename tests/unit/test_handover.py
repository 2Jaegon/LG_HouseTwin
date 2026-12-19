"""함께 보는 기준본: 역할마다 맡는 항목, 바뀌면 다시 확인할 것, 바뀐 것 목록을 코드가 정한다."""
import math

from core.handover import ROLES, diff, item_state, items_for, snapshot
from core.models import Room, ScannedDims, Wall

FRIDGE = {"placement_id": "pl_1", "sku": "F1", "name": "냉장고", "center_cm": [100, 50], "yaw_deg": 0, "in_cab": False,
          "builtin": False, "verdict": "fit", "wall_id": "w1", "wall_len_cm": 300, "site": None,
          "checks": [{"type": "outlet_capacity", "label": "전용 콘센트", "status": "pending"},
                     {"type": "carry", "label": "반입", "status": "pending"},
                     {"type": "official_criteria", "label": "공식 기준", "status": "pending"}]}
DW = {**FRIDGE, "placement_id": "pl_2", "sku": "D1", "name": "식기세척기", "builtin": True,
      "checks": [{"type": "water", "label": "급수", "status": "pending"}, {"type": "cutout", "label": "타공", "status": "pending"}]}
SNAP = {"products": [FRIDGE, DW], "pins": [{"pin_id": "pin_1", "kind": "power", "at_cm": [90, 0]}],
        "walls": [{"wall_id": "w1", "len_cm": 300}], "profile": {"journey": "remodel"}}


def ids(role, snap=SNAP):
    return {i["id"] for i in items_for(snap) if i["role"] == role}


def sigs(snap):
    return {i["id"]: i["sig"] for i in items_for(snap)}


def test_each_role_gets_its_share():
    """역할은 설계·시공과 설치기사 둘. 전기·설비·가구 일은 설계·시공이 챙기고, 설치기사는 설치에 걸리는 것을 다 본다"""
    house = {"house:schedule", "house:access", "house:cabinet"}
    assert set(ROLES) == {"designer", "installer"} == {i["role"] for i in items_for(SNAP)}
    assert ids("designer") == {f"designer:{k}" for k in
                               {"pl_1:outlet_capacity", "pl_1:model", "pl_2:water", "pl_2:cutout", "pl_2:measure", "pl_2:model"} | house}
    assert ids("installer") == {f"installer:{k}" for k in
                                {"pl_1:outlet_capacity", "pl_1:carry", "pl_1:measure", "pl_2:water", "pl_2:cutout", "pl_2:measure"} | house}


def test_measure_item_asks_only_axes_the_spot_can_take():
    """뒤 벽만 있고 옆 벽이 없는 자리는 폭을 잴 수 없다: 잰 값 칸도 높이만"""
    snap = {**SNAP, "products": [{**FRIDGE, "axes": ["h_mm"]}]}
    m = next(i for i in items_for(snap) if i["kind"] == "measure")
    assert m["axes"] == ["h_mm"]
    assert next(i for i in items_for(SNAP) if i["kind"] == "measure")["axes"] == ["w_mm", "h_mm", "d_mm"]
    assert "axes" not in next(i for i in items_for(SNAP) if i["kind"] == "check")


def test_in_cab_product_gets_no_measure_item():
    snap = {**SNAP, "products": [{**DW, "in_cab": True}]}
    assert not any(i["kind"] == "measure" for i in items_for(snap))


def test_moving_an_outlet_rechecks_power_only():
    moved = {**SNAP, "pins": [{"pin_id": "pin_1", "kind": "power", "at_cm": [140, 0]}]}
    a, b = sigs(SNAP), sigs(moved)
    assert {k for k in a if a[k] != b[k]} == {"designer:pl_1:outlet_capacity", "installer:pl_1:outlet_capacity"}


def test_moving_a_product_rechecks_its_items_not_the_others():
    moved = {**SNAP, "products": [{**FRIDGE, "center_cm": [130, 50]}, DW]}
    a, b = sigs(SNAP), sigs(moved)
    changed = {k for k in a if a[k] != b[k]}
    assert changed and all(":pl_1:" in k for k in changed)


def test_diff_names_what_changed():
    cur = {**SNAP, "products": [{**FRIDGE, "sku": "F2"}], "walls": [{"wall_id": "w1", "len_cm": 310}]}
    assert {c["kind"] for c in diff(SNAP, cur)} == {"model_changed", "product_removed", "wall_changed"}
    assert all(c["label"] for c in diff(SNAP, cur))
    assert diff(SNAP, SNAP) == [] and diff(None, SNAP) == []


def test_diff_names_measured_value_and_verdict_changes():
    cur = {**SNAP, "products": [{**FRIDGE, "site": {"w_mm": 940}, "verdict": "conditional"}, DW]}
    labels = [c["label"] for c in diff(SNAP, cur)]
    assert "냉장고 잰 값 바뀜" in labels and "냉장고 자리 판정 바뀜" in labels


def test_item_state():
    item = {"sig": "a"}
    assert item_state(None, item) == "open"
    assert item_state({"status": "ok", "sig": "a"}, item) == "ok"
    assert item_state({"status": "issue", "sig": "a"}, item) == "issue"
    assert item_state({"status": "ok", "sig": "b"}, item) == "recheck"
    assert item_state({"status": "ok", "sig": "a"}, None) == "gone"


def W(wid, a, b):
    return Wall(wall_id=wid, start=a, end=b, thickness_m=0.1, scanned=ScannedDims(length_m=round(math.dist(a, b), 3), height_m=2.4))


def test_snapshot_reads_room_and_pins():
    room = Room(walls=[W("a", (0, 0), (3, 0)), W("b", (3, 0), (3, 2.5))], floor=[(0, 0), (3, 0), (3, 2.5)])
    pins = [{"pin_id": "pin_1", "kind": "power", "xz": [0.9, 0.0]}, {"pin_id": "pin_2", "kind": "water", "xz": None}]
    snap = snapshot(room.model_dump(), [], [], pins, {}, lambda sku: None)
    assert snap["walls"] == [{"wall_id": "a", "len_cm": 300}, {"wall_id": "b", "len_cm": 250}]
    assert snap["pins"] == [{"pin_id": "pin_1", "kind": "power", "at_cm": [90, 0]}, {"pin_id": "pin_2", "kind": "water", "at_cm": None}]
    assert snap["products"] == [] and snap["profile"] == {}
