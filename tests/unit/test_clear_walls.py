"""도면 물건(주방 하부장·붙박이장·욕실 설비)은 벽 속에 들어가면 안 된다 (지예, 2026-12-08: "주방 서랍이 벽을 통과해서 나오는 문제").

우리 집 도면만: 상판 띠를 그림에서 찾을 때 아래쪽 벽 두께까지 같이 잡혀 하부장 끝 칸이 그 벽을 172 mm 뚫고 나왔고,
욕실 설비는 벽 두께를 0.1 m로 보고 놓아 0.2 m 벽에 40 mm 들어갔다.
"""
import json
import math
from pathlib import Path

import pytest

from core.models import BBox, Room, RoomObject, ScannedDims, Wall
from worker.clear_walls import overlaps
from worker.plan_room import PlanRead, PlanSpace, PlanWall, room_from_plan

FIXTURES = Path(__file__).resolve().parents[1] / "web" / "fixtures"
TOL_M = 0.005


def W(i, a, b, t=0.2, h=2.4):
    return Wall(wall_id=i, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=math.dist(a, b), height_m=h))


def O(i, x, z, w, d, yaw=0.0):
    return RoomObject(object_id=i, category="storage", bbox_m=BBox(w=w, h=0.9, d=d), position=(x, 0.45, z), yaw_rad=yaw)


def test_audit_lists_an_object_standing_in_a_wall():
    walls = [W("w1", (0, 0), (4, 0))]
    assert overlaps([O("a", 2, 0.35, 1.0, 0.6)], walls) == [("a", "w1", pytest.approx(0.05))]
    assert overlaps([O("a", 2, 0.4, 1.0, 0.6)], walls) == []
    turned = [O("a", 2, 0.55, 1.0, 0.6, yaw=math.pi / 2)]                         # 돌린 물건은 돌린 네모로 본다
    assert overlaps(turned, walls) == [("a", "w1", pytest.approx(0.05))]


def test_bathroom_fixtures_stand_clear_of_thick_walls():
    walls = [PlanWall(x1=0, y1=0, x2=2400, y2=0), PlanWall(x1=2400, y1=0, x2=2400, y2=2000),
             PlanWall(x1=2400, y1=2000, x2=0, y2=2000), PlanWall(x1=0, y1=2000, x2=0, y2=0)]   # 바깥벽 두께(0.2 m)
    room = room_from_plan(PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True,
                                   spaces=[PlanSpace(names=["욕실"], x_mm=1200, y_mm=1000)]))
    assert room.objects and overlaps(room.objects, room.walls, TOL_M) == []


@pytest.mark.parametrize("name", ["house-plan", "house-merged"])
def test_our_home_has_no_plan_object_inside_a_wall(name):
    home = Room.model_validate(json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8")))
    scanned = {o.object_id for o in home.objects if name == "house-merged" and not o.object_id.startswith("f")}
    drawn = [o for o in home.objects if o.object_id not in scanned]
    assert drawn and overlaps(drawn, home.walls, TOL_M) == []


@pytest.mark.parametrize("name,low", [("house-plan", {1.2, 0.3}), ("house-merged", {1.2, 0.3})])
def test_our_home_has_low_walls_only_at_balcony_rails_and_ledges(name, low):
    # 거실·주방 사이 벽(도면에 다른 벽과 똑같이 그린 벽)이 0.9 m 허리벽으로 섰었다
    home = Room.model_validate(json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8")))
    heights = {w.scanned.height_m for w in home.walls}
    assert heights - low == {max(heights)}
