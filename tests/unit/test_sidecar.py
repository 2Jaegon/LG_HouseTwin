"""룸스캔 정보 파일(RoomScan-housetwin.json)을 변환기가 읽는다 (worker/sidecar.py, docs/superpowers/plans/2026-12-17-roomscan-sidecar.md).
예시 파일은 실제 집이라 저장소에 넣지 않는다: 합성 USDZ와 손으로 쓴 정보 파일로 시험한다."""
from __future__ import annotations

import copy
import math

import pytest

from core.models import BBox, Room, RoomObject
from worker.converter import convert_usdz
from worker.fixtures import DEMO_ROOM, BoxSpec, _rot_y, build_usdz
from worker.sidecar import read_sidecar

WALLS = DEMO_ROOM[:4]
# 주방 벽(z=0) 앞: 하부장 둘이 맞붙고, 냉장고, 오븐. 앞면은 +z (방 안)
KITCHEN = [
    *WALLS,
    BoxSpec("Object/Storage/Storage0", (0.6, 0.45, 0.35), (1.2, 0.9, 0.6), 0),
    BoxSpec("Object/Storage/Storage1", (1.5, 0.45, 0.35), (0.6, 0.9, 0.6), 0),
    BoxSpec("Object/Refrigerator/Refrigerator0", (2.4, 0.9, 0.35), (0.95, 1.8, 0.6), 0),
    BoxSpec("Object/Oven/Oven0", (3.4, 1.05, 0.31), (0.62, 0.5, 0.52), 0),
]


def side() -> dict:
    return {
        "format": "roomscan.housetwin-sidecar", "formatVersion": 1, "units": "m", "floorHeight": 0.0,
        "alignment": {"verdict": "aligned"},
        "usdzNames": {"Storage0": "U-S0", "Storage1": "U-S1", "Refrigerator0": "U-F", "Oven0": "U-O", "Wall0": "U-W0"},
        "appliances": [
            {"roomPlanID": "U-F", "category": "refrigerator", "sizeSource": "lidarFront",
             "front": {"width": 0.92, "height": 1.69, "bottomAboveFloor": 0.10, "topAboveFloor": 1.79,
                       "center": [2.45, 0.95, 0.66], "method": "outline"},
             "slot": {"bottomAboveFloor": 0,
                      "width": {"value": 1.05, "certainty": "range", "low": 1.03, "reason": "오른쪽 장 끝 경계가 흐림"},
                      "height": {"value": 1.92, "certainty": "range", "low": 1.90, "reason": "위 장 끝 경계가 흐림"},
                      "depth": {"value": 0.49, "certainty": "estimated", "reason": "뒤 벽이 가려 추정"}}},
            {"roomPlanID": "U-O", "category": "oven", "sizeSource": "lidarFront",
             "front": {"width": 0.60, "height": 0.47, "bottomAboveFloor": 0.80, "topAboveFloor": 1.27,
                       "center": [3.4, 1.035, 0.57], "method": "contrast"},
             "slot": {"width": {"value": 0.6, "certainty": "atMost"}, "height": {"value": 0.47, "certainty": "atMost"}}},
        ],
        "cabinets": [
            {"id": "roomplan:U-S0", "kind": "storage", "info": {"counterHeight": 0.905}},
            {"id": "cabinet:5-5", "kind": "space", "info": {"counterHeight": 0.5}},
        ],
        "joinedGroups": [{"band": "lower", "ids": ["U-S0", "U-S1"], "topAboveFloor": 0.905},
                         {"band": "upper", "ids": ["U-S1", "U-NOPE"]}],
        "adjustments": [{"id": "U-S1", "field": "depth", "from": 0.6, "to": 0.6, "source": "estimated", "reason": "추정"},
                        {"id": "U-S0", "field": "top", "from": 0.9, "to": 0.905, "source": "lidar", "reason": "상판"}],
        "unknowns": [{"kind": "applianceDepth", "target": "roomplan:U-F", "message": "냉장고 깊이: 앞면만 보여 모릅니다."},
                     {"kind": "wallUnseen", "target": "roomplan:U-W0", "message": "벽 1을 못 봤습니다."}],
    }


@pytest.fixture
def usdz(tmp_path):
    return build_usdz(tmp_path / "k.usdz", boxes=KITCHEN)


def by_id(room: Room) -> dict:
    return {o.roomplan_id: o for o in room.objects if o.roomplan_id}


def test_read_sidecar_checks_format():
    assert read_sidecar(side()) is not None
    assert read_sidecar({**side(), "format": "other"}) is None
    assert read_sidecar({**side(), "formatVersion": 2}) is None
    assert read_sidecar(b"{not json") is None
    assert read_sidecar(b"[]") is None
    assert read_sidecar(None) is None


def test_names_link_uuid_not_order(usdz):
    room = convert_usdz(usdz, sidecar=side())
    got = by_id(room)
    assert set(got) == {"U-S0", "U-S1", "U-F", "U-O"}
    assert got["U-S0"].bbox_m.w == pytest.approx(1.2) and got["U-S1"].bbox_m.w == pytest.approx(0.6)
    assert got["U-F"].category == "refrigerator" and got["U-O"].category == "oven"


def test_front_sets_appliance_box(usdz):
    f = by_id(convert_usdz(usdz, sidecar=side()))["U-F"]
    assert f.bbox_m.w == pytest.approx(0.92)
    # 바닥에 선 냉장고: 밑은 바닥, 위는 앞면 위 (앞면은 밑 그릴 10 cm를 빼고 잼)
    assert f.position[1] - f.bbox_m.h / 2 == pytest.approx(0.0, abs=1e-3)
    assert f.position[1] + f.bbox_m.h / 2 == pytest.approx(1.79, abs=1e-3)
    # 상자 가운데가 앞면 가운데로: 옆으로 +5 cm, 앞면이 z=0.66에 오게 깊이는 그대로 앞으로 1 cm
    assert f.position[0] == pytest.approx(2.45, abs=1e-3)
    assert f.position[2] + f.bbox_m.d / 2 == pytest.approx(0.66, abs=1e-3)
    assert f.bbox_m.d == pytest.approx(0.6)
    assert f.lidar.front.w_m == pytest.approx(0.92) and f.lidar.front.h_m == pytest.approx(1.69)
    assert f.lidar.front.bottom_m == pytest.approx(0.10) and f.lidar.front.method == "outline"
    o = by_id(convert_usdz(usdz, sidecar=side()))["U-O"]
    # 공중에 든 오븐은 앞면 밑·위 그대로
    assert (o.bbox_m.w, o.bbox_m.h) == (pytest.approx(0.60), pytest.approx(0.47))
    assert o.position[1] - o.bbox_m.h / 2 == pytest.approx(0.80, abs=1e-3)


def test_slot_counter_unknowns_kept(usdz):
    got = by_id(convert_usdz(usdz, sidecar=side()))
    s = got["U-F"].lidar.slot
    assert (s.w.value_m, s.w.low_m, s.w.certainty) == (pytest.approx(1.05), pytest.approx(1.03), "range")
    assert (s.h.value_m, s.h.low_m, s.h.certainty) == (pytest.approx(1.92), pytest.approx(1.90), "range")
    assert s.d.certainty == "estimated" and s.d.reason
    assert got["U-O"].lidar.slot.w.certainty == "atMost"
    assert got["U-F"].lidar.unknowns[0].kind == "applianceDepth"
    assert got["U-S0"].lidar.counter_height_m == pytest.approx(0.905)
    assert got["U-S1"].lidar.estimated == ["depth"]
    assert got["U-S0"].lidar.estimated == []


def test_joined_groups_use_object_ids(usdz):
    room = convert_usdz(usdz, sidecar=side())
    got = by_id(room)
    assert len(room.joined_groups) == 1  # 한 장만 남은 묶음은 묶음이 아니다
    g = room.joined_groups[0]
    assert g.band == "lower" and g.top_m == pytest.approx(0.905)
    assert g.object_ids == [got["U-S0"].object_id, got["U-S1"].object_id]
    assert room.lidar_alignment == "aligned"


def test_room_json_round_trips(usdz):
    room = convert_usdz(usdz, sidecar=side())
    assert Room.model_validate_json(room.model_dump_json()) == room


def test_without_sidecar_unchanged(usdz):
    plain = convert_usdz(usdz)
    for bad in (None, {**side(), "format": "x"}, {**side(), "formatVersion": 2}):
        assert convert_usdz(usdz, sidecar=bad) == plain
    assert all(o.roomplan_id is None and o.lidar is None for o in plain.objects)
    assert plain.joined_groups == [] and plain.lidar_alignment is None


def test_bad_values_skipped(usdz):
    s = side()
    s["appliances"][0]["front"]["width"] = float("nan")
    s["appliances"][1]["front"]["height"] = 99
    s["appliances"][0]["slot"]["width"]["certainty"] = "guess"
    s["unknowns"][0]["message"] = "가" * 5000
    got = by_id(convert_usdz(usdz, sidecar=s))
    plain = {o.object_id: o for o in convert_usdz(usdz).objects}
    assert got["U-F"].bbox_m == plain[got["U-F"].object_id].bbox_m  # 앞면이 이상하면 상자는 그대로
    assert got["U-O"].bbox_m == plain[got["U-O"].object_id].bbox_m
    assert got["U-F"].lidar.slot.w is None and got["U-F"].lidar.slot.h.certainty == "range"
    assert len(got["U-F"].lidar.unknowns[0].message) <= 300


def turned(spec: BoxSpec, deg: float) -> BoxSpec:
    return BoxSpec(spec.path, _rot_y(spec.center, deg), spec.size, spec.yaw_deg)


def test_turned_scan_values_follow_the_house(tmp_path):
    """비스듬한 스캔: 정보 파일도 같은 RoomPlan 좌표다. 집을 바로 돌린 뒤에도 앞면 값이 같은 자리에 맞아야 한다"""
    deg = 23.0
    plain = by_id(convert_usdz(build_usdz(tmp_path / "a.usdz", boxes=KITCHEN), sidecar=side()))
    s = copy.deepcopy(side())
    for a in s["appliances"]:
        a["front"]["center"] = list(_rot_y(tuple(a["front"]["center"]), deg))
    room = convert_usdz(build_usdz(tmp_path / "b.usdz", boxes=KITCHEN, room_yaw_deg=deg), sidecar=s)
    assert abs(abs(room.turned_deg) - deg) < 0.1
    got = by_id(room)
    for k in ("U-F", "U-O", "U-S0"):
        a, b = plain[k], got[k]
        assert (b.bbox_m.w, b.bbox_m.h) == (pytest.approx(a.bbox_m.w, abs=1e-3), pytest.approx(a.bbox_m.h, abs=1e-3))
    # 냉장고와 하부장 사이 거리가 돌려도 같다 (앞면 자리가 집과 같이 돌았다)
    gap = lambda r: math.dist((r["U-F"].position[0], r["U-F"].position[2]), (r["U-S0"].position[0], r["U-S0"].position[2]))
    assert gap(got) == pytest.approx(gap(plain), abs=2e-3)


def test_buried_fridge_moves_with_its_front(usdz):
    """옆 벽에 묻힌 냉장고를 빼낼 때(clear_side_walls) LiDAR 앞면 값을 입힌 상자가 값과 통째로 같이 나온다"""
    from worker.orient import clear_side_walls
    from worker.sidecar import attach

    walls = convert_usdz(usdz).walls
    fridge = RoomObject(object_id="o1", category="refrigerator", bbox_m=BBox(w=0.95, h=1.8, d=0.6), position=(0.44, 0.9, 0.35))
    s = side()
    s["appliances"][0]["front"]["center"] = [0.44, 0.95, 0.66]
    [f] = attach([fridge], {"o1": "Refrigerator0"}, s)
    [moved] = clear_side_walls([f], walls)
    assert moved.position[0] - moved.bbox_m.w / 2 == pytest.approx(0.05, abs=2e-3)  # 벽(x=0, 두께 0.1) 면에 붙어 나온다
    assert moved.bbox_m.w == pytest.approx(0.92) and moved.lidar == f.lidar and moved.roomplan_id == "U-F"


def test_top_prim_with_digit_is_not_an_element(tmp_path):
    """폰이 내보낸 room.usdz는 맨 위 프림 이름에 숫자가 있을 수 있다: 파일 전체를 물체 하나로 읽지 않는다"""
    room = convert_usdz(build_usdz(tmp_path / "r.usdz", boxes=KITCHEN, root="Room0"))
    assert len(room.walls) == 4
    assert sorted(o.category for o in room.objects) == ["oven", "refrigerator", "storage", "storage"]


def test_glb_marks_joined_members(usdz):
    """3D 파일에 맞붙은 묶음을 적어 둔다: 웹이 하부장 묶음의 상판을 이음매 없이 한 장으로 그린다 (room3d.furnish)"""
    from worker.glb import boxes_for_room

    room = convert_usdz(usdz, sidecar=side())
    got = by_id(room)
    boxes = {b["name"]: b for b in boxes_for_room(room) if b["kind"] == "object"}
    for k in ("U-S0", "U-S1"):
        assert boxes[got[k].object_id]["extras"]["joined"] == {"band": "lower", "group": 0, "top_m": 0.905}
    assert "extras" not in boxes[got["U-F"].object_id]


def test_sink_seat_keeps_groups_and_ids():
    """개수대 자리를 하부장에서 떼어 싱크대 칸을 만들 때(seat_sinks): 떼어 낸 조각·싱크대도 같은 묶음, 싱크대는 제 UUID·값"""
    from core.models import JoinedGroup, LidarNote, ObjectLidar
    from worker.sink_seat import seat_sinks

    host = RoomObject(object_id="o1", category="storage", bbox_m=BBox(w=2.4, h=0.9, d=0.6), position=(1.2, 0.45, 0.35),
                      roomplan_id="U-S0", lidar=ObjectLidar(counter_height_m=0.9))
    nxt = RoomObject(object_id="o2", category="storage", bbox_m=BBox(w=0.6, h=0.9, d=0.6), position=(2.7, 0.45, 0.35), roomplan_id="U-S1")
    sink = RoomObject(object_id="o3", category="sink", bbox_m=BBox(w=0.6, h=0.25, d=0.43), position=(1.2, 0.78, 0.35),
                      roomplan_id="U-K", lidar=ObjectLidar(unknowns=[LidarNote(kind="x", message="m")]))
    room = Room(walls=[], objects=[host, nxt, sink], joined_groups=[JoinedGroup(band="lower", object_ids=["o1", "o2"], top_m=0.9)])
    out = seat_sinks(room)
    ids = {o.object_id: o for o in out.objects}
    assert set(ids) == {"o1", "o1b", "o2", "o3"}
    assert ids["o3"].category == "sink" and ids["o3"].roomplan_id == "U-K" and ids["o3"].lidar == sink.lidar
    assert out.joined_groups[0].object_ids == ["o1", "o1b", "o3", "o2"]
