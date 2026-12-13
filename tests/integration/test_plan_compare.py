"""'도면과 비교' (GET /api/projects/{pid}/floorplan/compare): 도면에서 읽은 숫자와 만든 집을 나란히."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from worker.plan_room import PlanRead, PlanWall

sys.path.insert(0, str(Path(__file__).parent))
from test_api_flow import PNG_1PX, SAMPLE, _whole_plan  # noqa: E402


def plan_two_rooms(**extra):
    """가로 8,000 (= 5,000 + 3,000) × 세로 4,000 mm. 칸막이는 x = 5,000"""
    lines = [(0, 0, 8000, 0, True), (8000, 0, 8000, 4000, True), (8000, 4000, 0, 4000, True), (0, 4000, 0, 0, True),
             (5000, 0, 5000, 4000, False)]
    walls = [PlanWall(x1=a, y1=b, x2=c, y2=d, exterior=e) for a, b, c, d, e in lines]
    return PlanRead(readable=True, scale_from="dimensions", walls=walls, exact=True, **extra)


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    s = Service(storage=tmp_path)
    main.app.dependency_overrides[main.get_service] = lambda: s
    yield s
    main.app.dependency_overrides.clear()


@pytest.fixture()
def c(svc):
    return TestClient(main.app)


def from_plan(c, svc, plan):
    svc.plan_reader = lambda *a: plan
    r = c.post("/api/projects/from-plan", files={"file": ("우리집.png", PNG_1PX, "image/png")})
    assert r.status_code == 201, r.text
    return r.json()["project_id"]


def compare(c, pid):
    r = c.get(f"/api/projects/{pid}/floorplan/compare")
    assert r.status_code == 200, r.text
    return r.json()


def test_a_house_made_from_a_drawing_is_compared_with_its_numbers(c, svc):
    note = "아래 치수가 서로 맞지 않아요"
    pid = from_plan(c, svc, plan_two_rooms(dim_values={"top": [[5000, 3000], [8000]], "left": [[4100]]}, notes=[note]))
    out = compare(c, pid)
    assert out["available"] and out["notes"] == [note] and out["tolerance_mm"] == 30
    assert [(r["side"], r["drawing_mm"], r["built_mm"], r["status"]) for r in out["rows"]] == [
        ("top", 5000, 5000, "ok"), ("top", 3000, 3000, "ok"), ("top", 8000, 8000, "ok"), ("left", 4100, 4000, "check")]
    ids = {w["wall_id"] for w in c.get(f"/api/projects/{pid}/room").json()["walls"]}
    assert all(r["from_wall"] in ids and r["to_wall"] in ids for r in out["rows"])


def test_centimetre_drawings_are_compared_in_mm(c, svc):
    pid = from_plan(c, svc, plan_two_rooms(dim_values={"top": [[500, 300]]}))
    assert [r["drawing_mm"] for r in compare(c, pid)["rows"]] == [5000, 3000]


def test_says_why_it_cannot_compare(c, svc):
    with open(SAMPLE, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]
    out = compare(c, pid)
    assert not out["available"] and "도면" in out["reason"] and out["rows"] == []
    pid = from_plan(c, svc, plan_two_rooms())  # 치수 숫자를 읽지 못한 도면
    out = compare(c, pid)
    assert not out["available"] and "치수 숫자" in out["reason"]


def test_a_house_made_before_the_numbers_were_kept_is_told_to_upload_again(c, svc):
    pid = from_plan(c, svc, plan_two_rooms(dim_values={"top": [[5000, 3000]]}))
    (svc.pdir(pid) / "plan" / "read.json").unlink()
    out = compare(c, pid)
    assert not out["available"] and "다시" in out["reason"]


def test_a_scan_house_is_compared_in_the_direction_the_plan_was_placed(c, svc):
    with open(SAMPLE, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]
    plan = _whole_plan()  # 도면 (x, y) = (10 − y, x): 스캔의 가로가 도면의 세로
    xs = sorted({v for w in plan.walls for v in (w.x1, w.x2)})
    ys = sorted({v for w in plan.walls for v in (w.y1, w.y2)})
    svc.plan_reader = lambda *a: plan.model_copy(update={"dim_values": {"top": [[xs[-1] - xs[0]]], "left": [[ys[-1] - ys[0]]]}})
    r = c.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", PNG_1PX, "image/png")})
    assert r.status_code == 201 and r.json()["floorplan"]["applied"]["by"] == "plan", r.text
    out = compare(c, pid)
    assert out["available"]
    assert [r["status"] for r in out["rows"]] == ["ok", "ok"], out["rows"]


def test_sizes_guessed_by_ai_are_not_shown_as_numbers_written_on_the_drawing(c, svc):
    """치수 숫자를 못 읽으면 dim_values에 AI가 어림한 집 크기가 들어간다 (core.plan_read._size_values)"""
    from core.plan_read import SIZE_ONLY_NOTE

    pid = from_plan(c, svc, plan_two_rooms(dim_values={"top": [[8000]], "left": [[4000]]}, notes=[SIZE_ONLY_NOTE]))
    out = compare(c, pid)
    assert not out["available"] and "치수 숫자" in out["reason"] and out["rows"] == []
