"""방마다 칠한 벽지는 벽을 고쳐도 남는다 (지예 12-17: 고친 벽은 벽지가 안 바뀜).
방 id는 그 방을 두른 벽 id로 만들어서, 벽을 옮기거나 헐거나 새로 그리면 id가 바뀌어 칠해 둔 벽지가 떨어졌다."""
import pytest

from core.service import Service
from worker.plan_room import PlanOpening, PlanRead, PlanWall

W = lambda a, b, c, d, e=True: PlanWall(x1=a, y1=b, x2=c, y2=d, exterior=e)  # noqa: E731
# 8 × 6 m: 거실(왼쪽 5 m) + 방 두 개(오른쪽 위·아래) + 거실 아래 1.5 m 발코니
PLAN = PlanRead(readable=True, scale_from="dimensions",
                walls=[W(0, 0, 8000, 0), W(8000, 0, 8000, 6000), W(8000, 6000, 0, 6000), W(0, 6000, 0, 0),
                       W(5000, 0, 5000, 6000, False), W(5000, 3000, 8000, 3000, False),
                       W(0, 6000, 0, 7500), W(0, 7500, 5000, 7500), W(5000, 7500, 5000, 6000)],
                openings=[PlanOpening(type="door", wall=4, offset_mm=1000, width_mm=900)])


@pytest.fixture
def home(tmp_path):
    s = Service(storage=tmp_path / "st")
    pid = s.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "t.png", name="t", reader=lambda *a: PLAN)["project_id"]
    wall = next(f for f in s.finishes if f.kind == "wall")
    for r in s.rooms(pid)["rooms"]:
        s.apply_finish(pid, wall.id, room_id=r["room_id"])
    return s, pid


def unpainted(s, pid):
    painted = s.get_project(pid)["scene_state"].get("room_finishes") or {}
    return [r["name"] for r in s.rooms(pid)["rooms"] if r["room_id"] not in painted]


def wall_at(s, pid, a, b):
    return next(w.wall_id for w in s.get_room(pid).walls
                if {tuple(round(v, 2) for v in w.start), tuple(round(v, 2) for v in w.end)} == {a, b})


def test_moved_wall_keeps_the_room_wallpaper(home):
    s, pid = home
    s.move_wall(pid, wall_at(s, pid, (5.0, 6.0), (0.0, 6.0)), 0.5)  # 거실을 발코니 쪽으로 넓힌다
    assert unpainted(s, pid) == []
    s.undo_wall_change(pid)
    assert unpainted(s, pid) == []


def test_torn_down_wall_keeps_the_wallpaper_of_the_merged_room(home):
    s, pid = home
    s.set_wall_hidden(pid, wall_at(s, pid, (5.0, 3.0), (8.0, 3.0)))  # 방 둘 사이 벽을 헌다
    assert unpainted(s, pid) == []


def test_new_wall_splitting_a_room_keeps_its_wallpaper_on_both_sides(home):
    s, pid = home
    s.edit_walls(pid, [], [((0.0, 3.0), (5.0, 3.0))])
    assert len(s.rooms(pid)["rooms"]) == 5
    assert unpainted(s, pid) == []


def test_wallpaper_wins_over_a_colour_picked_for_a_built_wall(home):
    """세운 벽(decor:wall)에 고른 색은 그 뒤에 벽지를 칠하면 지운다 (스캔 벽 wall_colors처럼 벽지가 우선). 다른 방 벽은 그대로"""
    s, pid = home
    put = lambda xz: s.place_at(pid, "decor:wall", xz, 1.5708, False, size_m=[1.5, 2.3, 0.1])["placement"]["placement_id"]  # noqa: E731
    living, bed = put([2.5, 3.0]), put([6.5, 1.5])
    for x in (living, bed):
        s.move_placement(pid, x, hex="#FF0000")
    wall = next(f for f in s.finishes if f.kind == "wall")
    rid = next(r["room_id"] for r in s.rooms(pid)["rooms"] if r["name"] == "거실")
    s.apply_finish(pid, wall.id, room_id=rid)
    hexes = {x["placement_id"]: x.get("hex") for x in s.get_project(pid)["scene_state"]["placements"]}
    assert hexes[living] is None and hexes[bed] == "#FF0000"
    s.apply_finish(pid, wall.id)
    assert all(x.get("hex") is None for x in s.get_project(pid)["scene_state"]["placements"])
