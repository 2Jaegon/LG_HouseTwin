"""붙박이장 앞면은 문이 아니라 가구 자리다 (지예 2026-12-15: 붙박이장을 문으로 인식한다).

도면에서 찾은 붙박이장은 앞면을 벽에 뚫어 두고(그래야 3D에서 수납장이 보인다) 뒤 칸에 수납장을 세운다.
그 뚫린 자리를 문·트인 곳처럼 다루면 3D에서 수납장을 눌러도 문이 잡히고, 벽 고치기·벽 확인에 '문'으로 뜨고,
문 달기·걸어 보기도 문으로 본다. 그래서 앞면은 room.json에 붙박이장 표시를 하고, 화면에 주는 문·창 목록에서는 뺀다.
"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from worker.glb import boxes_for_room
from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanSymbol, PlanWall

sys.path.insert(0, str(Path(__file__).parent))
from test_api_flow import PNG_1PX, _reader  # noqa: E402

# 5 × 4 m 침실, 오른쪽 x 4.06 ~ 5 m가 붙박이장 칸 (tests/unit/test_plan_closet.py와 같은 집)
WALLS = [PlanWall(x1=0, y1=0, x2=5000, y2=0), PlanWall(x1=5000, y1=0, x2=5000, y2=4000),
         PlanWall(x1=5000, y1=4000, x2=0, y2=4000), PlanWall(x1=0, y1=4000, x2=0, y2=0),
         PlanWall(x1=4060, y1=0, x2=4060, y2=4000, exterior=False)]


def _plan():
    return PlanRead(readable=True, scale_from="dimensions", walls=WALLS, exact=True,
                    openings=[PlanOpening(type="sliding_door", wall=4, offset_mm=300, width_mm=3400, closet=True, leaves=4),
                              PlanOpening(type="door", wall=3, offset_mm=1500, width_mm=900)],
                    symbols=[PlanSymbol(kind="closet", x1=4110, y1=300, x2=4900, y2=3700)],
                    spaces=[PlanSpace(names=["침실"], x_mm=2000, y_mm=2000)])


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    from api import gate
    gate.reset_plan_limits()
    client = TestClient(main.app)
    _reader(client, _plan())
    r = client.post("/api/projects/from-plan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    assert r.status_code == 201, r.text
    yield client, svc, r.json()["project_id"]
    main.app.dependency_overrides.clear()


def _front(svc, pid):
    return next(o for o in svc._load_room(pid).openings if o.type == "opening")


def test_closet_front_is_marked_as_a_closet_in_room_json(home):
    _, svc, pid = home
    room = svc._load_room(pid)
    assert [o.closet for o in room.openings if o.type == "opening"] == [True]
    assert [o.closet for o in room.openings if o.type == "door"] == [False]


def test_screens_get_no_door_or_opening_for_the_closet(home):
    c, svc, pid = home
    room = c.get(f"/api/projects/{pid}/room").json()
    assert [o["type"] for o in room["openings"]] == ["door"]
    assert any(o["category"] == "storage" for o in room["objects"])  # 수납장은 가구로 그대로
    check = c.get(f"/api/projects/{pid}/walls/check").json()
    assert [o["type"] for o in check["openings"]] == ["door"]


def test_no_door_can_be_hung_on_a_closet_front(home):
    c, svc, pid = home
    oid = _front(svc, pid).opening_id
    r = c.put(f"/api/projects/{pid}/doors/{oid}", json={"door_id": "D01", "operation": "wall_slide", "face": "right", "open_to": "end"})
    assert r.status_code == 422 and "붙박이장" in r.text, r.text


def test_closet_front_still_cuts_the_wall_and_says_it_is_a_closet(home):
    _, svc, pid = home
    box = next(b for b in boxes_for_room(svc._load_room(pid)) if b["kind"] == "opening")
    assert box["extras"]["closet"] is True  # 3D는 벽만 뚫고, 누르면 문이 아니라 뒤 수납장이 잡힌다


def test_closet_front_of_a_home_made_before_the_mark_is_marked_when_it_loads(home):
    # 지예 12-16: 예전에 만든 집은 표시가 없어 붙박이장을 누르면 여전히 문이 잡혔다. 불러올 때 뒤 수납장을 보고 표시한다
    c, svc, pid = home
    path = svc.root / svc.get_project(pid)["scan"]["room_json"]
    old = path.read_text(encoding="utf-8").replace('"closet": true', '"closet": false')
    path.write_text(old, encoding="utf-8")
    assert [o["type"] for o in c.get(f"/api/projects/{pid}/room").json()["openings"]] == ["door"]
    assert _front(svc, pid).closet is True
