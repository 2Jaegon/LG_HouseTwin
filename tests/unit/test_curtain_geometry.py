"""이중 커튼 계산: 창 틀(스캔 창·사용자 창), 레일·패널, 완전 개방 어려움, 닫힘·열림 간섭."""
import json
from pathlib import Path

import pytest

from core.models import Room
from recommender.curtain import CurtainTargetError, frame_from_opening, frame_from_placement

ROOT = Path(__file__).resolve().parents[2]
SPEC = json.loads((ROOT / "data/curtains/double_wave.json").read_text(encoding="utf-8"))
C = {"mm": 2600, "ok": True, "confirmed": True, "src": "measured"}


def room(door=False, full=False):
    pts = [(0, 0), (6, 0), (6, 5), (0, 5)]
    walls = [{"wall_id": f"w{i + 1}", "start": pts[i], "end": pts[(i + 1) % 4], "thickness_m": 0.2,
              "scanned": {"length_m": 6 if i % 2 == 0 else 5, "height_m": 2.6}} for i in range(4)]
    o1 = {"opening_id": "o1", "type": "window", "wall_id": "w1", "offset_m": 0.1 if full else 2.0,
          "width_m": 5.8 if full else 2.0, "height_m": 1.8, "sill_m": 0.4}
    openings = [o1]
    if door:
        openings.append({"opening_id": "d1", "type": "door", "wall_id": "w1", "offset_m": 4.6, "width_m": 0.9, "height_m": 2.1})
    return Room.model_validate({"walls": walls, "openings": openings, "floor": [list(p) for p in pts]})


def test_scan_window_frame_on_inner_face():
    f = frame_from_opening(room(), "o1")
    assert f.center == pytest.approx((3.0, 0.1)) and f.n == pytest.approx((0, 1)) and f.u == pytest.approx((1, 0))
    assert f.width_m == 2.0 and f.sill_m == 0.4 and f.height_m == 1.8
    assert f.free_left_m == pytest.approx(2.0 - 0.1 - 0.02, abs=1e-6)
    assert f.free_right_m == pytest.approx(2.0 - 0.1 - 0.02, abs=1e-6)


def test_free_space_stops_at_door_on_same_wall():
    assert frame_from_opening(room(door=True), "o1").free_right_m == pytest.approx(0.6)


def test_user_window_on_scan_wall_uses_wall_normal():
    pl = {"placement_id": "pl1", "sku": "decor:window", "center_xz": [3, 0], "yaw_rad": 0.3,
          "size_m": [1.2, 1.2, 0.14], "base_m": 0.9, "wall_id": "w1"}
    f = frame_from_placement(room(), pl)
    assert f.kind == "placement" and f.id == "pl1"
    assert f.n == pytest.approx((0, 1)) and f.center == pytest.approx((3, 0.1))  # 창 깊이(0.14)가 아니라 벽 실내 면
    assert f.width_m == 1.2 and f.sill_m == 0.9 and f.free_left_m == pytest.approx(2.4 - 0.12)


def test_user_window_on_partition_faces_its_front():
    pl = {"placement_id": "pl2", "sku": "decor:window", "center_xz": [3, 2], "yaw_rad": 0.0,
          "size_m": [1.0, 1.2, 0.14], "base_m": 0.9, "wall_id": None}
    f = frame_from_placement(room(), pl)
    assert f.n == pytest.approx((1, 0)) and f.free_left_m == 0 and f.free_right_m == 0


def test_door_and_unknown_are_rejected():
    with pytest.raises(CurtainTargetError) as e:
        frame_from_opening(room(door=True), "d1")
    assert e.value.code == "not_window" and e.value.label == "창문을 골라 주세요"
    with pytest.raises(CurtainTargetError) as e:
        frame_from_opening(room(), "nope")
    assert e.value.code == "window_missing"
    with pytest.raises(CurtainTargetError) as e:
        frame_from_placement(room(), {"placement_id": "g", "sku": "decor:glassdoor", "center_xz": [3, 0], "size_m": [1.8, 2.1, 0.14]})
    assert e.value.code == "not_window"


def test_hidden_opening_or_wall_is_missing():
    for kw in ({"hidden_openings": ["o1"]}, {"hidden_walls": ["w1"]}):
        with pytest.raises(CurtainTargetError) as e:
            frame_from_opening(room(), "o1", **kw)
        assert e.value.code == "window_missing"
