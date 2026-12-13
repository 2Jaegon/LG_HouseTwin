import math
"""이중 커튼 계산: 창 틀(스캔 창·사용자 창), 레일·패널, 완전 개방 어려움, 닫힘·열림 간섭."""
import json
from pathlib import Path

import pytest

from core.models import Room
from recommender.curtain import CurtainTargetError, WindowFrame, frame_from_opening, frame_from_placement, solve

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


def test_user_window_saved_without_wall_id_still_uses_the_scan_wall_it_sits_on():
    # 편집기에서 벽 가까이 눌러 단 창은 wall_id 없이 저장된다 (2026-12-09 편집기 검수): 벽에 걸친 창이면 그 벽 기준으로 옆 여유를 잰다
    pl = {"placement_id": "pl3", "sku": "decor:window", "center_xz": [5.95, 2.5], "yaw_rad": math.pi,
          "size_m": [1.2, 1.2, 0.14], "base_m": 0.9, "wall_id": None}
    f, g = frame_from_placement(room(), pl), frame_from_placement(room(), {**pl, "wall_id": "w2"})
    assert f.wall_id == "w2" and f.n == pytest.approx((-1, 0)) and f.center == pytest.approx(g.center)
    assert f.free_left_m == pytest.approx(g.free_left_m) and f.free_right_m == pytest.approx(g.free_right_m)
    assert f.free_left_m > 1.5 and f.free_right_m > 1.5
    assert frame_from_placement(room(), {**pl, "center_xz": [5.0, 2.5]}).free_left_m == 0  # 벽에서 떨어져 선 창(가벽)
    assert frame_from_placement(room(), pl, hidden_walls=["w2"]).free_left_m == 0  # 허문 벽에는 안 붙는다


def test_user_window_on_partition_faces_its_front():
    pl = {"placement_id": "pl2", "sku": "decor:window", "center_xz": [3, 2], "yaw_rad": 0.0,
          "size_m": [1.0, 1.2, 0.14], "base_m": 0.9, "wall_id": None}
    f = frame_from_placement(room(), pl)
    # yaw = 정면 방향 (pose.py 첫 줄, 뷰어 rotation.y = -(yaw - 90°)): yaw 0이면 +x, 90°면 +z를 본다
    assert f.n == pytest.approx((1, 0)) and f.free_left_m == 0 and f.free_right_m == 0
    assert f.center == pytest.approx((3.07, 2))  # 창 앞면
    f = frame_from_placement(room(), {**pl, "yaw_rad": math.pi / 2})
    assert f.n == pytest.approx((0, 1)) and f.u == pytest.approx((1, 0))  # 폭 축 = yaw - 90° (pose.py)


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


def tiny_frame(w):
    return WindowFrame("opening", "t", "w1", (3.0, 0.1), (0.0, 1.0), (1.0, 0.0), w, 0.4, 1.8, 3.0, 3.0)


def side(s):
    return "left" if s == "L" else "right"


def test_rail_clears_glass_when_room_allows():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C)
    assert r["geometry_state"] == "ok" and r["rail"]["y_mm"] == 2600 and r["installation_state"] == "unverified"
    for layer in ("inner", "outer"):
        for s in "LR":
            assert r["panels"][layer][s]["stack_mm"] <= r["rail"][f"extend_{side(s)}_mm"]
    assert r["coverage_open_mm"]["outer"] == {"L": 0, "R": 0}
    assert r["rail"]["length_mm"] == 2000 + r["rail"]["extend_left_mm"] + r["rail"]["extend_right_mm"]
    assert r["drop_mm"] == 2600 - 30 - 10 and r["rail"]["brackets"] == []


def test_no_side_room_limits_both_sides():
    r = solve(SPEC, frame_from_opening(room(full=True), "o1"), {"mount": "ceiling"}, C)
    assert r["geometry_state"] == "limited" and r["open_limited"]
    assert r["coverage_open_mm"]["outer"]["L"] > 0 and r["coverage_open_mm"]["outer"]["R"] > 0
    assert r["rail"]["extend_left_mm"] == 0 and r["rail"]["extend_right_mm"] == 0
    assert "완전 개방 어려움" in next(i["label"] for i in r["issues"] if i["code"] == "open_limited")


def test_unknown_ceiling_is_not_drawn():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, {"mm": None, "ok": False, "confirmed": False, "src": None})
    assert r["geometry_state"] == "need_ceiling" and r["rail"] is None and r["panels"] is None


def test_wall_top_sits_above_window_with_brackets():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "wall_top"}, C)
    assert r["rail"]["y_mm"] == 2350 and 2 <= len(r["rail"]["brackets"]) <= 8


def test_too_narrow_and_too_long_are_blocked():
    narrow = solve(SPEC, tiny_frame(0.2), {"mount": "ceiling"}, C)
    assert narrow["geometry_state"] == "blocked" and narrow["issues"][0]["code"] == "too_narrow"
    wide = solve(SPEC, tiny_frame(6.5), {"mount": "ceiling"}, C)
    assert wide["geometry_state"] == "blocked" and wide["issues"][0]["code"] == "too_long"


def test_wide_window_with_side_room_shortens_extensions_instead_of_blocking():
    # 4.5 m 창, 양옆 3 m 여유: 확장을 줄여 레일 6 m 안에 두고, 모자란 만큼은 완전 개방 어려움으로 알린다
    r = solve(SPEC, tiny_frame(4.5), {"mount": "ceiling"}, C)
    assert r["geometry_state"] == "limited" and r["open_limited"]
    assert r["rail"]["length_mm"] <= SPEC["rail"]["len_max_mm"]
    assert r["rail"]["extend_left_mm"] > 0 and r["rail"]["extend_right_mm"] > 0
    assert r["coverage_open_mm"]["outer"]["L"] > 0 and r["coverage_open_mm"]["outer"]["R"] > 0


def test_open_lead_leaves_fabric_bundle():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C)
    p = r["panels"]["outer"]["L"]
    assert p["lead_open_mm"] - p["fixed_mm"] == p["count"] * SPEC["layers"]["outer"]["pitch_stack_mm"] > 0
    q = r["panels"]["outer"]["R"]
    assert q["fixed_mm"] - q["lead_open_mm"] == q["count"] * SPEC["layers"]["outer"]["pitch_stack_mm"] > 0
    assert p["lead_closed_mm"] > q["lead_closed_mm"]  # 가운데서 겹친다


def test_origin_shifts_toward_longer_extension():
    f = frame_from_opening(room(door=True), "o1")  # 오른쪽은 문 앞에서 멈춤 (0.6 m)
    r = solve(SPEC, f, {"mount": "ceiling"}, C)
    ex = r["rail"]
    assert ex["extend_right_mm"] <= 600
    assert r["rail"]["origin_xz"][0] == pytest.approx(3.0 + (ex["extend_right_mm"] - ex["extend_left_mm"]) / 2000)
    assert r["rail"]["normal_xz"] == pytest.approx([0, 1])


def test_scan_ceiling_adds_check():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, {**C, "confirmed": False, "src": "scan"})
    assert any(i["code"] == "ceiling_unconfirmed" for i in r["issues"])
    assert {"sash_unknown", "fixing_unknown"} <= {i["code"] for i in r["issues"]}


def box(label, c, w, d, z0, z1):  # _light_env 상자 형식: yaw = 폭 축 각도
    return {"id": label, "label": label, "c": c, "yaw": 0.0, "w": w, "d": d, "z0_mm": z0, "z1_mm": z1}


def cab_right():  # 창 오른쪽 끝 바로 옆. 벽 쪽 면이 닫힌 물결 앞끝과 모인 물결 앞끝 사이 (사양에서 계산)
    o = SPEC["layers"]["outer"]
    back = (SPEC["rail"]["outer_z_mm"] + (o["amp_closed_mm"] + o["amp_stack_mm"]) / 2) / 1000
    return box("벽 수납장", [4.25, 0.1 + back + 0.175], 0.5, 0.35, 1400, 2200)


def sofa_under_window():
    return box("소파", [3.0, 0.55], 2.0, 0.9, 0, 800)


def far_table():
    return box("식탁", [3.0, 3.0], 1.2, 0.8, 0, 750)


def test_cabinet_beside_window_hits_only_when_open():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C, [cab_right()])
    codes = [i["code"] for i in r["issues"]]
    assert "open_hit" in codes and "closed_hit" not in codes and r["geometry_state"] == "conflict"
    assert "오른쪽" in next(i["label"] for i in r["issues"] if i["code"] == "open_hit")


def test_cabinet_against_wall_beside_window_says_it_blocks_both_closed_and_open():
    # 벽에 붙은 옆 장은 닫힌 천(레일 끝까지)에도, 모인 천에도 닿는다: 한 줄로 둘 다 알린다 (2026-12-09 편집기 검수 ④)
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C, [box("벽 수납장", [4.25, 0.1 + 0.175], 0.5, 0.35, 0, 2200)])
    hits = [i for i in r["issues"] if i["code"] in ("closed_hit", "open_hit")]
    assert len(hits) == 1 and hits[0]["code"] == "closed_hit" and hits[0]["side"] == "R"
    assert hits[0]["label"] == "닫아도 열어도 오른쪽 벽 수납장에 닿아요"


def test_sofa_against_window_hits_when_closed():
    r = solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C, [sofa_under_window()])
    codes = [i["code"] for i in r["issues"]]
    assert codes.count("closed_hit") == 1 and "open_hit" not in codes
    assert "소파" in next(i["label"] for i in r["issues"] if i["code"] == "closed_hit")


def test_far_furniture_is_ignored():
    assert solve(SPEC, frame_from_opening(room(), "o1"), {"mount": "ceiling"}, C, [far_table()])["geometry_state"] == "ok"


def test_panel_pose_matches_js_fixture():
    """웹(curtain3d.js panelPose)과 같은 칸 위치·모양 키 가중치를 낸다: 렌더·검수 스크립트가 같은 열림 모습을 쓴다."""
    from recommender.curtain import panel_pose
    fx = json.loads((ROOT / "tests/web/fixtures/curtain_pose.json").read_text(encoding="utf-8"))
    assert len(fx["cases"]) >= 3 and {c["f"] for c in fx["cases"]} == {0, 0.5, 1}
    for c in fx["cases"]:
        got = panel_pose(c["panel"], SPEC["layers"][c["layer"]], c["f"])
        # fixture는 JS Math.round로 3자리: 반올림 방식이 달라 ±0.001 안에서 비교한다 (반올림 전 값)
        assert got["pitch_mm"] == pytest.approx(c["expect"]["pitch_mm"], abs=1e-3), c["name"]
        assert got["weight"] == pytest.approx(c["expect"]["weight"], abs=1e-3), c["name"]
        assert [m["x_mm"] for m in got["modules"]] == pytest.approx(c["expect"]["modules_x_mm"], abs=1e-3), c["name"]
