"""벽 재기(#169)와 도면 기준 구조(#166)가 서로 꼬이지 않게 (2026-12-04 레드팀에서 재현).

규칙: 도면 기준 구조가 붙어 있는 동안은 도면 치수가 기준이라, 벽을 재도 값만 적고 집을 늘리거나 줄이지 않는다.
도면을 붙이면 잰 비율로 늘렸던 집을 먼저 스캔 크기로 되돌리고, 도면을 빼면 스캔 집에 잰 비율을 다시 적용한다.
"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

sys.path.insert(0, str(Path(__file__).parent))
from test_api_flow import PNG_1PX, SAMPLE, _whole_plan  # noqa: E402


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    s = Service(storage=tmp_path)
    s.plan_reader = lambda *a: _whole_plan()
    main.app.dependency_overrides[main.get_service] = lambda: s
    yield s
    main.app.dependency_overrides.clear()


@pytest.fixture()
def c(svc):
    return TestClient(main.app)


def _pid(c):
    with open(SAMPLE, "rb") as f:
        return c.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]


def room(c, pid):
    return c.get(f"/api/projects/{pid}/room").json()


def state(c, pid):
    return c.get(f"/api/projects/{pid}").json()["scene_state"]


def plan_on(c, pid):
    r = c.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    assert r.status_code == 201, r.text
    return r.json()["floorplan"]


def measure(c, pid, wid, k, base_len):
    return c.put(f"/api/projects/{pid}/walls/{wid}/measured", json={"length_m": round(base_len * k, 3), "by": "customer", "confirm": True})


def lines(r):
    return [(w["wall_id"], w["start"], w["end"]) for w in r["walls"]]


def near(a, b):
    return all(x[0] == y[0] and x[1] == pytest.approx(y[1], abs=1e-3) and x[2] == pytest.approx(y[2], abs=1e-3)
               for x, y in zip(lines(a), lines(b))) and len(a["walls"]) == len(b["walls"])


def test_measuring_on_a_plan_house_records_but_does_not_stretch_it(c):
    pid = _pid(c)
    r0 = room(c, pid)
    plan_on(c, pid)
    r1 = room(c, pid)
    fw = r1["walls"][0]
    assert measure(c, pid, fw["wall_id"], 1.5, fw["scanned"]["length_m"]).status_code == 200
    r2 = room(c, pid)
    assert lines(r1) == lines(r2) and r2["objects"] == r1["objects"]  # 도면이 기준: 집은 그대로
    assert not state(c, pid).get("house_scale")
    # 도면을 빼면 스캔 그대로 (가구도 처음 자리·크기)
    c.delete(f"/api/projects/{pid}/floorplan")
    r3 = room(c, pid)
    assert near(r0, r3) and r3["objects"] == r0["objects"]
    assert not state(c, pid).get("house_scale")


def test_plan_after_measuring_undoes_the_stretch_and_removing_it_brings_it_back(c):
    pid = _pid(c)
    r0 = room(c, pid)
    w = r0["walls"][0]
    assert measure(c, pid, w["wall_id"], 1.05, w["scanned"]["length_m"]).status_code == 200
    stretched = room(c, pid)
    assert not near(r0, stretched)
    plan_on(c, pid)
    assert all(a["position"] == pytest.approx(b["position"], abs=1e-3) and a["bbox_m"] == pytest.approx(b["bbox_m"], abs=1e-3)
               for a, b in zip(r0["objects"], room(c, pid)["objects"]))  # 도면을 붙이면 가구도 스캔 크기로
    assert not state(c, pid).get("house_scale")
    c.delete(f"/api/projects/{pid}/floorplan")
    back = room(c, pid)
    assert back["walls"][0]["measured"]["by"] == "customer"  # 잰 값은 남아 있고
    assert near(stretched, back)                               # 다시 그 비율로 늘어난다
    assert state(c, pid)["house_scale"] == pytest.approx(1.05, abs=1e-4)
    c.delete(f"/api/projects/{pid}/walls/{w['wall_id']}/measured")
    assert near(r0, room(c, pid))                              # 잰 값을 지우면 처음 스캔 그대로


def test_wall_links_come_back_when_the_plan_is_removed(c):
    pid = _pid(c)
    z = c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": [[0.2, 0.2], [2, 0.2], [2, 1.5], [0.2, 1.5]], "wall_ids": ["w1"]})
    assert z.status_code in (200, 201), z.text
    zid = z.json()["zone_id"]
    plan_on(c, pid)
    assert next(x for x in c.get(f"/api/projects/{pid}/zones").json() if x["zone_id"] == zid)["wall_ids"][0].startswith("f")
    c.delete(f"/api/projects/{pid}/floorplan")
    assert next(x for x in c.get(f"/api/projects/{pid}/zones").json() if x["zone_id"] == zid)["wall_ids"] == ["w1"]


def test_cleared_furniture_follows_the_house_scale(c):
    pid = _pid(c)
    r0 = room(c, pid)
    tok = c.post(f"/api/projects/{pid}/furniture/clear").json()["cleared"]["token"]
    w = r0["walls"][0]
    measure(c, pid, w["wall_id"], 1.2, w["scanned"]["length_m"])
    stretched = room(c, pid)
    c.post(f"/api/projects/{pid}/furniture/restore", json={"token": tok})
    st = state(c, pid)
    assert not set(st.get("hidden_objects") or []) & {o["object_id"] for o in r0["objects"]}
    # 스캔 가구는 집과 같이 늘어난 자리에 있다 (치워 둔 동안 늘어난 것도 따라간다)
    assert room(c, pid)["objects"] == stretched["objects"]


def test_infinite_plan_coordinate_is_refused_not_a_500(svc, c):
    from worker.plan_room import PlanRead, PlanWall
    pid = _pid(c)
    walls = [PlanWall(x1=0, y1=0, x2=5000, y2=0), PlanWall(x1=5000, y1=0, x2=5000, y2=4000),
             PlanWall(x1=5000, y1=4000, x2=float("inf"), y2=4000), PlanWall(x1=0, y1=4000, x2=0, y2=0)]
    svc.plan_reader = lambda *a: PlanRead(readable=True, scale_from="dimensions", walls=walls, openings=[])
    r = c.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    assert r.status_code == 201 and r.json()["floorplan"]["applied"] is None and r.json()["floorplan"]["note"]


def test_empty_measurement_is_refused(c):
    pid = _pid(c)
    assert c.put(f"/api/projects/{pid}/walls/w1/measured", json={"by": "customer"}).status_code == 422
