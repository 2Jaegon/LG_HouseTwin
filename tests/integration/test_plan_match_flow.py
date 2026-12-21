"""스캔 + 치수가 적힌 도면: 자리를 근거로 찾고, 못 정하면 후보를 내고, 짚은 곳 둘레만 다시 찾는다 (docs/specs/plan-match.md)."""
import math

import pytest
from fastapi.testclient import TestClient

from api import main
from core.models import Opening, Room, RoomLabel, ScannedDims, Wall
from core.service import Invalid, Service
from worker.plan_room import PlanOpening, PlanRead, PlanSpace, PlanWall

pytestmark = pytest.mark.slow   # 자리 찾기 한 번에 몇 초

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def plan_read(scale_from="dimensions", checked=False):
    """10 × 8 m 집 (mm). checked: 치수 숫자를 줄마다 읽어 그림 눈금과 맞춰 본 도면 (dim_values가 남는다). 왼쪽 위 침실1(4 × 5), 왼쪽 아래 침실2, 오른쪽 위 구석 욕실, 오른쪽 아래 주방(거실 쪽이 1.5 m 트임), 나머지가 거실"""
    lines = [((0, 0), (10000, 0), True), ((10000, 0), (10000, 8000), True), ((10000, 8000), (0, 8000), True), ((0, 8000), (0, 0), True),
             ((4000, 0), (4000, 8000), False), ((0, 5000), (4000, 5000), False), ((7000, 0), (7000, 2000), False),
             ((7000, 2000), (10000, 2000), False), ((7000, 5000), (10000, 5000), False),
             ((7000, 5000), (7000, 5500), False), ((7000, 7000), (7000, 8000), False)]
    ops = [PlanOpening(type="door", wall=4, offset_mm=3800, width_mm=900), PlanOpening(type="door", wall=4, offset_mm=5300, width_mm=900),
           PlanOpening(type="door", wall=6, offset_mm=600, width_mm=800), PlanOpening(type="window", wall=3, offset_mm=4500, width_mm=2000),
           PlanOpening(type="window", wall=0, offset_mm=4800, width_mm=1700), PlanOpening(type="door", wall=1, offset_mm=3000, width_mm=900)]
    spaces = [PlanSpace(names=["침실1"], x_mm=2000, y_mm=2500), PlanSpace(names=["침실2"], x_mm=2000, y_mm=6500),
              PlanSpace(names=["거실"], x_mm=5500, y_mm=3500), PlanSpace(names=["주방"], x_mm=8500, y_mm=6500),
              PlanSpace(names=["욕실"], x_mm=8500, y_mm=1000)]
    return PlanRead(readable=True, scale_from=scale_from, exact=True, openings=ops, spaces=spaces,
                    walls=[PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1], exterior=e) for a, b, e in lines],
                    dim_values={"top": [[4000, 3000, 3000]], "left": [[5000, 3000]]} if checked else {})


def W(wid, a, b):
    return Wall(wall_id=wid, start=a, end=b, scanned=ScannedDims(length_m=math.dist(a, b), height_m=2.4))


def O(oid, kind, wall_id, offset, width):
    return Opening(opening_id=oid, type=kind, wall_id=wall_id, offset_m=offset, width_m=width, height_m=2.0)


def living():
    """거실 전체를 방 쪽 면으로 스캔 (도면 좌표 m). 벽 8개"""
    pts = [(4.05, 0.1), (6.95, 0.1), (6.95, 2.05), (9.9, 2.05), (9.9, 4.95), (6.95, 4.95), (6.95, 7.9), (4.05, 7.9)]
    walls = [W(f"l{i + 1}", pts[i], pts[(i + 1) % 8]) for i in range(8)]
    ops = [O("lw", "window", "l1", 0.75, 1.7), O("lb", "door", "l2", 0.5, 0.8), O("le", "door", "l4", 0.95, 0.9),
           O("lk", "opening", "l6", 0.55, 1.5), O("l2d", "door", "l8", 1.7, 0.9), O("l1d", "door", "l8", 3.2, 0.9)]
    return Room(walls=walls, openings=ops, labels=[RoomLabel(text="거실", at=(5.5, 3.5))], floor=pts)


def corner():
    """거실 구석만 찍은 스캔 (벽 2개)"""
    walls = [W("c1", (4.05, 0.1), (6.95, 0.1)), W("c2", (4.05, 0.1), (4.05, 3.0))]
    return Room(walls=walls, openings=[O("cw", "window", "c1", 0.75, 1.7)], floor=[(4.05, 0.1), (6.95, 0.1), (6.95, 3.0), (4.05, 3.0)])


def moved(room: Room, deg: float, t):
    """도면 좌표로 적은 스캔을 스캔 앱 좌표로: 도면 = R(deg) · 스캔 + t"""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    f = lambda p: (round(c * (p[0] - t[0]) + s * (p[1] - t[1]), 4), round(-s * (p[0] - t[0]) + c * (p[1] - t[1]), 4))
    return room.model_copy(update={
        "walls": [w.model_copy(update={"start": f(w.start), "end": f(w.end)}) for w in room.walls],
        "labels": [l.model_copy(update={"at": f(l.at)}) for l in room.labels], "floor": [f(p) for p in room.floor]})


def apply(pl: dict, p):
    c, s = math.cos(math.radians(pl["rot_deg"])), math.sin(math.radians(pl["rot_deg"]))
    return (pl["scale"] * (c * p[0] - s * p[1]) + pl["tx"], pl["scale"] * (s * p[0] + c * p[1]) + pl["ty"])


class Home:
    def __init__(self, tmp_path, scan: Room, scale_from="dimensions", checked=False):
        self.svc = Service(storage=tmp_path / "store")
        self.svc.plan_reader = lambda data, content_type, name: plan_read(scale_from, checked)
        sample = main.config.ROOT / "data" / "samples" / "synthetic_room.usdz"
        self.pid = self.svc.create_project_from_usdz(sample.read_bytes(), "room.usdz")["project_id"]
        self.scan = moved(scan, 90, (7.3, -2.1))
        self.svc._save_room(self.pid, self.scan)          # 스캔한 집을 이 시험의 집으로 바꿔 둔다
        self.svc.set_floorplan(self.pid, PNG, "도면.png")
        self.fp = self.svc.apply_floorplan(self.pid)["floorplan"]

    def origin(self):
        """도면이 만든 집의 왼쪽 위 바깥벽 중심선 모서리 (이 시험의 도면 좌표 (0, 0))"""
        plan = self.svc._plan_room(self.pid)
        return (min(min(w.start[0], w.end[0]) for w in plan.walls), min(min(w.start[1], w.end[1]) for w in plan.walls))

    def off(self, pl: dict, truth: Room) -> float:
        """자리 pl로 옮긴 스캔 벽 끝이 정답에서 가장 멀리 떨어진 거리 (m)"""
        ox, oy = self.origin()
        return max(math.dist(apply(pl, q), (p[0] + ox, p[1] + oy))
                   for w, tw in zip(self.scan.walls, truth.walls) for q, p in ((w.start, tw.start), (w.end, tw.end)))


@pytest.fixture(autouse=True)
def _no_blender(monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")


def test_whole_room_scan_is_merged_and_marked_found(tmp_path):
    h = Home(tmp_path, living())
    assert h.fp["match"]["status"] == "found"
    assert h.fp["place"]["found"] and h.fp["place"]["auto"]
    assert h.fp["applied"]["by"] == "plan"
    assert h.fp["applied"]["size"] == "plan"                                   # 도면 길이 그대로
    assert h.off(h.fp["place"], living()) < 0.03


def test_corner_scan_stays_as_scanned_and_lists_candidates(tmp_path):
    h = Home(tmp_path, corner())
    m = h.fp["match"]
    assert m["status"] == "ambiguous"
    assert 2 <= len(m["candidates"]) <= 4 and m["n_places"] >= len(m["candidates"])
    assert {"rot_deg", "scale", "tx", "ty", "center", "fit", "support", "doubts", "sure"} <= set(m["candidates"][0])
    assert h.fp["place"]["found"] is False
    assert h.fp["applied"]["by"] == "none"
    assert [w.wall_id for w in h.svc._load_room(h.pid).walls] == ["c1", "c2"]     # 3D는 스캔 그대로


def test_tapping_narrows_the_candidates_and_a_picked_one_is_merged(tmp_path):
    h = Home(tmp_path, corner())
    ox, oy = h.origin()
    at = (5.5 + ox, 1.55 + oy)                                                 # 정답 자리에서 스캔 가운데쯤
    p = h.svc.search_floorplan_place(h.pid, at, 2.0)
    m = p["floorplan"]["match"]
    assert m["at"] == pytest.approx(list(at)) and m["radius_m"] == 2.0
    assert m["candidates"] and m["n_places"] < h.fp["match"]["n_places"]
    assert all(math.dist(c["center"], at) <= 2.35 for c in m["candidates"])
    best = min(m["candidates"], key=lambda c: h.off(c, corner()))
    assert h.off(best, corner()) < 0.05                                        # 정답이 후보에 있다
    if m["status"] != "found":                                                 # 확정이 아니면 3D는 아직 그대로다
        assert p["floorplan"]["applied"]["by"] == "none"
    done = h.svc.set_floorplan_place(h.pid, best["rot_deg"], best["scale"], best["tx"], best["ty"])["floorplan"]
    assert done["place"]["found"] and done["place"]["auto"] is False
    assert done["applied"]["by"] == "plan"
    assert done["match"]["candidates"]                                         # 후보는 남겨 둔다 (다른 후보로 바꿀 수 있게)


def test_find_again_button_uses_the_same_rules(tmp_path):
    h = Home(tmp_path, corner())
    fp = h.svc.set_floorplan_place(h.pid, auto=True)["floorplan"]
    assert fp["match"]["status"] == "ambiguous" and fp["place"]["found"] is False


def test_tap_search_needs_a_plan_with_dimensions(tmp_path):
    h = Home(tmp_path, living(), scale_from="door_width")
    assert h.fp.get("match") is None            # 치수 없는 도면은 예전 방식 그대로
    with pytest.raises(Invalid):
        h.svc.search_floorplan_place(h.pid, (5.0, 3.0), 2.0)


def test_tap_search_rejects_a_bad_point(tmp_path):
    h = Home(tmp_path, corner())
    for at, radius in (((float("nan"), 1.0), 2.0), ((5.0, 3.0), 0.1), ((5.0, 3.0), 9.0)):
        with pytest.raises(Invalid):
            h.svc.search_floorplan_place(h.pid, at, radius)


def test_api_search_and_place_view(tmp_path):
    h = Home(tmp_path, corner())
    main.app.dependency_overrides[main.get_service] = lambda: h.svc
    try:
        c = TestClient(main.app)
        view = c.get(f"/api/projects/{h.pid}/floorplan/place").json()
        assert view["match"]["status"] == "ambiguous" and view["match"]["candidates"]
        assert view["dims_checked"] is False
        assert c.post(f"/api/projects/{h.pid}/floorplan/search", json={"at": [5.5]}).status_code == 422
        assert c.post(f"/api/projects/{h.pid}/floorplan/search", json={"at": [5.5, 1.5], "radius_m": 50}).status_code == 422
        assert c.post(f"/api/projects/{h.pid}/floorplan/search", json={"at": [5.5, 1.5], "extra": 1}).status_code == 422
        r = c.post(f"/api/projects/{h.pid}/floorplan/search", json={"at": [5.5, 1.5]})
        assert r.status_code == 200, r.text
        assert r.json()["floorplan"]["match"]["at"] == [5.5, 1.5]
    finally:
        main.app.dependency_overrides.clear()


def size_of(walls):
    """벽 끝들을 감싸는 상자의 두 변 길이 (m)"""
    xs = [v for w in walls for v in (w.start[0], w.end[0])]
    ys = [v for w in walls for v in (w.start[1], w.end[1])]
    return max(xs) - min(xs), max(ys) - min(ys)


def test_plan_whose_numbers_were_not_checked_can_be_placed_at_another_size(tmp_path):
    """치수 숫자를 그림 눈금과 맞춰 보지 못한 도면 (AI가 그림 전체를 보고 어림한 좌표)은 축척을 믿을 수 없다.
    사람이 다른 크기로 놓으면 거절하지 않고 모양만 도면, 크기는 스캔으로 합친다"""
    h = Home(tmp_path, corner())
    assert h.fp["dims_checked"] is False
    assert h.svc.floorplan_place(h.pid)["dims_checked"] is False
    done = h.svc.set_floorplan_place(h.pid, 0.0, 0.5, 1.0, 1.0)["floorplan"]
    assert done["place"]["scale"] == 0.5 and done["place"]["found"]
    assert done["applied"]["by"] == "plan" and done["applied"]["size"] == "scan"
    assert sorted(size_of(h.svc._load_room(h.pid).walls)) == pytest.approx([16.0, 20.0], abs=0.5)   # 10 × 8 m 도면을 0.5배 스캔에 맞춰 두 배로


def test_plan_with_checked_numbers_keeps_its_size(tmp_path):
    h = Home(tmp_path, corner(), checked=True)
    assert h.fp["dims_checked"] is True
    assert h.svc.floorplan_place(h.pid)["dims_checked"] is True
    with pytest.raises(Invalid):
        h.svc.set_floorplan_place(h.pid, 0.0, 0.5, 1.0, 1.0)


def test_unchecked_plan_placed_at_its_own_size_keeps_plan_lengths(tmp_path):
    h = Home(tmp_path, corner())
    ox, oy = h.origin()
    best = min(h.fp["match"]["candidates"], key=lambda c: h.off(c, corner()))
    done = h.svc.set_floorplan_place(h.pid, best["rot_deg"], best["scale"], best["tx"], best["ty"])["floorplan"]
    assert done["applied"]["size"] == "plan"
    assert sorted(size_of(h.svc._load_room(h.pid).walls)) == pytest.approx([8.0, 10.0], abs=0.3)   # 3D는 스캔 좌표라 돌아 있다


def test_homes_saved_before_the_mark_are_judged_from_what_was_read(tmp_path):
    h = Home(tmp_path, corner())
    p = h.svc.get_project(h.pid)
    p["floorplan"].pop("dims_checked")
    h.svc._save_project(p)
    assert h.svc.floorplan_place(h.pid)["dims_checked"] is False
    done = h.svc.set_floorplan_place(h.pid, 0.0, 0.5, 1.0, 1.0)["floorplan"]
    assert done["applied"]["size"] == "scan"


def test_plan_compass_north_turns_into_the_scan_frame(tmp_path):
    """스캔은 도면에서 90° 돌아 있다(도면 = R(90)·스캔 + t). 도면 방위표 30°는 스캔 좌표에서 300°다.
    사람이 도면 위 자리를 다시 놓으면 그 자리로 다시 돌리고, 직접 돌린 나침반은 건드리지 않는다."""
    class North(Home):
        def __init__(self, tmp_path):
            orig = plan_read
            globals_reader = lambda data, content_type, name: orig().model_copy(update={"north_deg": 30.0, "north_checked": True})
            self.svc = Service(storage=tmp_path / "store")
            self.svc.plan_reader = globals_reader
            sample = main.config.ROOT / "data" / "samples" / "synthetic_room.usdz"
            self.pid = self.svc.create_project_from_usdz(sample.read_bytes(), "room.usdz")["project_id"]
            self.scan = moved(living(), 90, (7.3, -2.1))
            self.svc._save_room(self.pid, self.scan)
            self.svc.set_floorplan(self.pid, PNG, "도면.png")
            self.fp = self.svc.apply_floorplan(self.pid)["floorplan"]

    h = North(tmp_path)
    assert h.fp["place"]["found"]
    site = h.svc.get_project(h.pid)["site"]
    assert site["north_basis"] == "plan"
    assert abs(((site["north_deg"] - (30 - h.fp["place"]["rot_deg"])) + 180) % 360 - 180) < 0.01
    assert abs(((site["north_deg"] - 300) + 180) % 360 - 180) < 2
    # 사람이 자리를 0°로 다시 놓으면 북쪽도 30°로
    h.svc.set_floorplan_place(h.pid, 0.0, 1.0, 0.0, 0.0)
    assert h.svc.get_project(h.pid)["site"]["north_deg"] == 30.0
    # 직접 돌린 나침반이 이긴다
    h.svc.set_site(h.pid, north_deg=200)
    h.svc.set_floorplan_place(h.pid, auto=True)
    assert h.svc.get_project(h.pid)["site"] == {**h.svc.get_project(h.pid)["site"], "north_deg": 200.0, "north_basis": "manual"}
