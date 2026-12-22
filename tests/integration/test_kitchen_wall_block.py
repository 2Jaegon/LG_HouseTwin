"""주방 벽 가운데에 다른 벽이 방 안쪽으로 서 있으면 장 줄이 그 벽 앞에서 멈춘다.

스캔에는 주방 벽과 한 줄로 이어진 짧은 벽 조각이 옆 벽 너머까지 붙어 있는 집이 있다. 한 줄로 이어진 벽은 한 벽면으로
묶으므로(recommender/wallspan) 묶인 벽 가운데에 옆 벽이 서게 된다. 예전엔 그 자리에도 장을 채워 모든 안이
'벽을 뚫고 들어감'으로 떨어졌다. 아래는 그 모양만 따라 만든 가상 집이다 (m).

    stub      top (주방 벽)
  ├──────┼──────────────────────┐
         │ left                 │ right
         │        방            │
         └──────────────────────┘
"""
import pytest

from core.models import Room
from core.service import Service
from recommender.autofill import zones
from recommender.runs import frame, to_s

LEFT_X = 1.28   # 옆 벽 가운데 줄. 주방 벽 묶음(0.6 ~ 6.0)의 끝점에서 0.35 m보다 멀어 모서리로 잡히지 않는다
THICK = 0.16


def wall(wid, start, end):
    return {"wall_id": wid, "start": start, "end": end, "thickness_m": THICK,
            "scanned": {"length_m": 1, "height_m": 2.3}}


def make(tmp_path, extra=(), hidden_walls=()):
    svc = Service(storage=tmp_path / "st")
    pid = "p_wallblock"
    room = Room.model_validate({
        "floor": [[LEFT_X, 0], [6, 0], [6, -6], [LEFT_X, -6]],
        "walls": [wall("top", [1.2, 0], [6, 0]), wall("stub", [0.6, 0], [1.2, 0]),
                  wall("left", [LEFT_X, -0.08], [LEFT_X, -6]), wall("right", [6, 0], [6, -6]),
                  wall("bottom", [LEFT_X, -6], [6, -6]), *extra]})
    directory = svc.pdir(pid) / "scan"
    directory.mkdir(parents=True)
    (directory / "room.json").write_text(room.model_dump_json(), encoding="utf8")
    p = svc._new_project(pid, "주방 벽 가운데 옆 벽", {"room_json": f"projects/{pid}/scan/room.json"}, None)
    p["scene_state"]["hidden_walls"] = list(hidden_walls)
    svc.db.put("project", pid, p)
    return svc, pid


def base_spans(svc, pid):
    """주방 벽에서 하부장을 둘 수 있는 빈 구간과, 정면도 좌표(mm)로 옮기는 함수."""
    room, p = svc.get_room(pid), svc.get_project(pid)
    ctx, info = svc._asm_ctx(room, p, "top", {"fridges": []}, None, set())
    fr = frame(info)
    return zones(ctx)["base"], (lambda x: to_s(fr, (x, -0.3))[0])


def test_stub_past_the_side_wall_is_one_face_with_the_kitchen_wall(tmp_path):
    svc, pid = make(tmp_path)
    info = svc._wall_info(svc.get_room(pid), "top", svc.get_project(pid))
    assert info["wall_ids"] == ["top", "stub"]  # 묶는 규칙은 그대로다


def test_cabinets_stop_at_a_wall_standing_inside_the_kitchen_wall(tmp_path):
    svc, pid = make(tmp_path)
    spans, s = base_spans(svc, pid)
    lo, hi = sorted((s(LEFT_X - THICK / 2), s(LEFT_X + THICK / 2)))
    assert all(b <= lo + 1 or a >= hi - 1 for a, b in spans), (spans, lo, hi)
    assert max(b - a for a, b in spans) > 4500  # 옆 벽 안쪽 4.6 m는 그대로 쓴다


def test_wall_behind_the_kitchen_wall_does_not_shorten_it(tmp_path):
    # 벽 뒤(방 바깥쪽)에 붙은 다른 방 칸막이는 이 방 장 자리를 줄이지 않는다
    svc, pid = make(tmp_path, extra=[wall("behind", [3.5, 0.08], [3.5, 2])])
    spans, s = base_spans(svc, pid)
    assert any(a < s(3.5) < b for a, b in spans), spans


def test_demolished_wall_no_longer_blocks(tmp_path):
    svc, pid = make(tmp_path, hidden_walls=["left"])
    spans, s = base_spans(svc, pid)
    assert any(a < s(LEFT_X) < b for a, b in spans), spans


@pytest.mark.slow
def test_kitchen_plan_fits_on_the_wall_instead_of_hitting_the_side_wall(tmp_path):
    svc, pid = make(tmp_path)
    room, p = svc.get_room(pid), svc.get_project(pid)
    apps, _, _ = svc._design_apps(room, p, [], None)
    got = svc.assembly_plans(pid, "kitchen", "top", [x["sku"] for x in apps], None, [], dining_seats=2)
    assert got["candidates"], got.get("note")
