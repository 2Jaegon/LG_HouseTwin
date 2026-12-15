"""웹이 미리 계산하는 벽 옮기기 범위(apps/web/js/wallmove.js moveRange)가 서버 move_wall과 맞는지.
범위 끝까지는 옮겨지고, 그보다 6 cm 더 가면 '옆 벽 끝을 넘어가요'로 막힌다."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from core.models import Room, ScannedDims, Wall
from worker.wall_edit import move_wall

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "apps/web/js/wallmove.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


def wall(wid, a, b, t=0.2):
    return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=1.0, height_m=2.4))


def js_range(room: Room, wid: str) -> dict:
    walls = [{"wall_id": w.wall_id, "start": list(w.start), "end": list(w.end), "thickness_m": w.thickness_m} for w in room.walls]
    code = f"""
import {{ moveRange }} from {json.dumps(JS.as_uri())};
const walls = {json.dumps(walls)};
console.log(JSON.stringify(moveRange(walls.find((w) => w.wall_id === {json.dumps(wid)}), walls)));
"""
    r = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(r.stdout)


ROOMS = {
    "balcony": [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)),
                wall("w5", (0, 3), (0, 4.5)), wall("w6", (4, 3), (4, 4.5)), wall("w7", (0, 4.5), (4, 4.5))],
    "tilted": [wall("a", (0, 0), (4, 0)), wall("b", (4, 0), (5, 3)), wall("c", (5, 3), (0, 3)), wall("d", (0, 3), (0, 0))],
    "tilted2": [wall("a", (0, 0), (4, 0)), wall("b", (4, 0), (5, 3)), wall("c", (5, 3), (0, 5)), wall("d", (0, 5), (0, 0))],
    # 발코니 안쪽 벽(w3b)이 같은 줄 벽 사이에 끼어 있다: 따라 늘 옆 벽이 없고, 새시(w7)를 지나가면 안 된다
    "jog": [wall("w1", (0, 0), (6, 0)), wall("w2", (6, 0), (6, 3)), wall("w3a", (6, 3), (4, 3)), wall("w3b", (4, 3), (2, 3)),
            wall("w3c", (2, 3), (0, 3)), wall("w4", (0, 3), (0, 0)), wall("w5", (0, 3), (0, 4.5)), wall("w6", (6, 3), (6, 4.5)),
            wall("w7", (0, 4.5), (6, 4.5))],
    # 스캔 벽(s)이 도면 벽(w2) 위에 3 cm 어긋나 겹쳐 있다: 서로를 '지나갈 수 없는 새시'로 보면 안 된다
    "dup": [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3), t=0.1), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)),
            wall("s", (4.03, -0.5), (4.03, 3.5), t=0.1)],
    # 칸막이 p 안쪽에 짧은 나란한 벽 q: q는 집 안 벽이라 지나가고, 바깥벽(w1·w3) 줄에서 멈춘다
    "inner": [wall("w1", (0, 0), (8, 0)), wall("w2", (8, 0), (8, 6)), wall("w3", (8, 6), (0, 6)), wall("w4", (0, 6), (0, 0)),
              wall("p", (0, 4), (8, 4)), wall("q", (2, 2), (6, 2))],
    # 방 가운데로 들어온 칸막이(T자): 칸막이 끝이 벽 중간에 닿아 있다
    # 발코니 옆 벽이 옆 발코니 벽(n1)이 닿는 자리에서 두 토막(w6a·w6b)으로 나뉘어 있다: 첫 토막 끝에서 멈추면 안 된다
    "split": [wall("w1", (0, -6), (4, -6)), wall("w2", (4, -6), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, -6)),
              wall("w5", (0, 3), (0, 5)), wall("w6a", (4, 3), (4, 4)), wall("w6b", (4, 4), (4, 5)), wall("w7", (0, 5), (4, 5)),
              wall("n1", (4, 4), (6, 4)), wall("n2", (6, 4), (6, 5)), wall("n3", (6, 5), (4, 5))],
    # 지예 (12-15): 벽 끝을 안 넘었는데 '옆 벽 끝을 넘어가요'로 막혔다. 도면 집에 옆 벽 첫 토막(w6a)이 거꾸로 한 번 더(w6d) 그려져 있어
    # 앞 토막이 이어 줄인 다음 토막(w6b)을 뒤 토막이 못 찾았다. 집 안 나란한 벽(w7)을 지나 바깥벽(w8)까지 간다
    "dupside": [wall("w1", (0, -6), (4, -6)), wall("w2", (4, -6), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, -6)),
                wall("w5a", (0, 3), (0, 4.5)), wall("w5b", (0, 4.5), (0, 5.5)), wall("w6a", (4, 3), (4, 4.5)), wall("w6d", (4, 4.5), (4, 3)),
                wall("w6b", (4, 4.5), (4, 5.5)), wall("w7", (0, 4.5), (4, 4.5)), wall("w8", (0, 5.5), (4, 5.5))],
    # 새시(s1, 벽 반만 덮음) 바로 너머 8 cm에 스캔 벽(s2)이 하나 더: 새시 줄까지 민 것을 먼 s2 줄로 붙여 '집 밖으로 나가요'로 막혔다
    "twosash": [wall("w1", (0, -6), (4, -6)), wall("w2", (4, -6), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, -6)),
                wall("w5", (0, 3), (0, 4.6)), wall("w6", (4, 3), (4, 4.6)), wall("s1", (1, 4.5), (4, 4.5)), wall("s2", (0, 4.58), (4, 4.58), t=0.1)],
    "partition": [wall("p1", (0, 0), (5, 0)), wall("p2", (5, 0), (5, 3)), wall("p3", (5, 3), (0, 3)), wall("p4", (0, 3), (0, 0)),
                  wall("p5", (2, 0), (2, 1.2), t=0.1)],
}


@pytest.mark.parametrize("name,wid", [(n, w.wall_id) for n, ws in ROOMS.items() for w in ws])
def test_range_ends_move_and_beyond_is_refused(name, wid):
    room = Room(source="floorplan_image", walls=ROOMS[name])
    r = js_range(room, wid)
    for d, by in ((r["max"], r["maxBy"]), (r["min"], r["minBy"])):
        if abs(d) >= 0.001:
            move_wall(room, wid, d)  # 범위 끝까지는 된다
        if by is not None:
            # 끝이 최대 거리(6 m)와 겹치면 그 너머는 distance로 막힌다 (나란한 벽 줄이 끝을 정한 jog 바깥벽)
            with pytest.raises(ValueError, match="crossed|through|distance"):
                move_wall(room, wid, d + (0.06 if d > 0 else -0.06))


def test_inner_wall_between_same_line_walls_merges_at_the_sash_and_carries_it_out():
    room = Room(source="floorplan_image", walls=ROOMS["jog"])
    assert js_range(room, "w3b") == {"min": -3, "max": 6, "minBy": "w1", "maxBy": None}
    fixed, info = move_wall(room, "w3b", 1.5)
    assert info["merged"]  # 새시 줄까지는 합쳐진다 (발코니 확장)
    # 지예: 끌 수 있는 길이가 딱 새시까지였다. 더 끌면 새시와 합친 뒤 새시째 바깥으로 (집이 열리지 않게)
    fixed, info = move_wall(room, "w3b", 2.0)
    assert info["merged"] and info["carried"] == "w7" and "w3b" in info["removed"]
    assert fixed.wall("w7").start[1] == 5.0 and fixed.wall("w7").end[1] == 5.0
    assert [leg["wall"] for leg in info["legs"]] == ["w3b", "w7"]


def test_wall_pushed_past_the_sash_carries_the_sash_and_side_walls_follow():
    room = Room(source="floorplan_image", walls=ROOMS["balcony"])
    fixed, info = move_wall(room, "w3", 2.0)
    ids = {w.wall_id for w in fixed.walls}
    assert "w3" not in ids and info["carried"] == "w7"
    assert fixed.wall("w7").start[1] == 5.0
    assert max(fixed.wall("w2").start[1], fixed.wall("w2").end[1]) == 5.0  # 거실 옆 벽이 새 새시까지 늘어난다
    assert max(fixed.wall("w4").start[1], fixed.wall("w4").end[1]) == 5.0


def test_sash_that_does_not_cover_the_wall_still_stops_it():
    # 새시(w7)가 벽 길이의 반만 덮으면 합칠 수 없으니 그 줄에서 멈춘다
    walls = [wall("w1", (0, 0), (4, 0)), wall("w2", (4, 0), (4, 3)), wall("w3", (4, 3), (0, 3)), wall("w4", (0, 3), (0, 0)),
             wall("w7", (2, 4.5), (4, 4.5))]
    room = Room(source="floorplan_image", walls=walls)
    assert js_range(room, "w3")["max"] == 1.5
    with pytest.raises(ValueError, match="through"):
        move_wall(room, "w3", 2.0)


def test_near_duplicate_scan_wall_is_not_a_barrier():
    room = Room(source="floorplan_image", walls=ROOMS["dup"])
    r = js_range(room, "s")
    assert r["maxBy"] != "w2" and r["minBy"] != "w2"
    move_wall(room, "s", -0.5)  # 겹쳐 있던 도면 벽을 건너 안쪽으로 옮길 수 있다


def test_wall_passes_an_inner_parallel_wall_but_not_the_far_outer_wall():
    room = Room(source="floorplan_image", walls=ROOMS["inner"])
    assert js_range(room, "p") == {"min": -4, "max": 6, "minBy": "w1", "maxBy": None}
    fixed, info = move_wall(room, "p", -3)  # 사이에 있던 q를 지나 안쪽으로 (지예: 일정 거리 이상 안 끌렸다)
    assert fixed.wall("p").start == (0, 1) and fixed.wall("q").start == (2, 2)
    with pytest.raises(ValueError, match="through"):
        move_wall(room, "p", -4.1)  # 안쪽으로 반대편 바깥벽 w1을 지나 집 밖으로는 못 간다


FIXTURES = ROOT / "tests/web/fixtures"


def test_side_wall_split_at_the_neighbour_balcony_does_not_stop_the_wall():
    # 지예 (12-14, 여러 번 말함): 확장 모드에서 주방 쪽 발코니 창을 바깥으로 옮기면 양옆 발코니 줄에서 막힌다.
    # 옆 벽이 옆 발코니 벽이 닿는 자리에서 두 토막이라, 첫 토막이 없어지는 곳을 끝으로 봤다. 벽 끝은 옆 벽 줄을 따라 계속 간다
    room = Room(source="floorplan_image", walls=ROOMS["split"])
    assert js_range(room, "w3")["max"] >= 2  # 적어도 새시(w7) 줄까지
    fixed, info = move_wall(room, "w3", 1.5)
    assert "w6a" in info["removed"]
    assert sorted([fixed.wall("w6b").start[1], fixed.wall("w6b").end[1]]) == [4.5, 5]
    assert max(fixed.wall("w2").start[1], fixed.wall("w2").end[1]) == 4.5


@pytest.mark.parametrize("name,wid,cut", [("house-plan", "w3", "w53"), ("house-merged", "fw3", "fw53")])
def test_kitchen_balcony_wall_of_our_home_moves_past_the_neighbour_balconies(name, wid, cut):
    # 우리 집: 주방-발코니 벽(창 둘)이 옆 침실 발코니 줄(1,174 mm)에서 멈췄다. 바깥 새시 줄(2,174 mm)까지는 가야 한다
    room = Room.model_validate(json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8")))
    assert js_range(room, wid)["max"] == pytest.approx(2.174, abs=0.002)
    fixed, info = move_wall(room, wid, 1.5)
    assert cut in info["removed"]
    assert len([o for o in fixed.openings if o.wall_id == wid]) == 2  # 창은 옮긴 벽에 그대로
    fixed, info = move_wall(room, wid, 2.174)  # 새시 줄까지 (새시가 벽을 다 덮지 않아 거기서 멈춘다)
    # 지예 (12-14): 기존 벽 자리로 옮겼는데 이전 벽이 남았다. 덕트 칸만큼 짧은 새시는 옮긴 벽 하나로 합쳐진다
    sash = "w15" if wid == "w3" else "fw15"
    assert sash in info["removed"] and sash not in {w.wall_id for w in fixed.walls}
    with pytest.raises(ValueError, match="through"):
        move_wall(room, wid, 2.234)


def test_duplicated_side_wall_does_not_block_the_move():
    # 지예 (12-15): 우리 집 주방 벽(w3)을 새시 줄까지 밀면 겹쳐 그려진 옆 벽(w108) 때문에 '옆 벽 끝을 넘어가요'로 막혔다
    room = Room(source="floorplan_image", walls=ROOMS["dupside"])
    fixed, info = move_wall(room, "w3", 2.5)  # 집 안 벽(w7)을 지나 바깥벽(w8) 줄까지 밀어 합친다
    assert info["merged_into"] == "w8" and {"w6a", "w6d", "w6b"} <= set(info["removed"])
    assert len(info["removed"]) == len(set(info["removed"]))


def test_wall_pushed_to_the_sash_line_stays_on_that_line():
    room = Room(source="floorplan_image", walls=ROOMS["twosash"])
    fixed, info = move_wall(room, "w3", 1.5)  # 새시 줄에서 멈춘다 (너머 8 cm 스캔 벽 줄로 붙지 않는다)
    assert fixed.wall("w3").start[1] == 4.5
