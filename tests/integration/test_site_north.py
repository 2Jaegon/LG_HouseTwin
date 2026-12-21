"""채광의 북쪽: 주소로는 해 위치만 알고, 집이 어느 쪽을 보는지는 도면 방위표나 직접 돌린 나침반으로만 안다.

모르면 큰 창을 남쪽으로 보고 계산하되 '방위 미정'이라고 알린다. 라이브 채광·제품 자리 채광·렌더·실사가 같은 북쪽을 쓴다.
"""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from worker.plan_room import PlanOpening, PlanRead, PlanWall

REAL = main.config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"
PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)
GEO = ('[{"lat": "35.1796", "lon": "129.0756", "display_name": "부산광역시청, 연제구, 부산광역시",'
       ' "geojson": {"type": "Polygon", "coordinates": [[[129.0750, 35.1800], [129.0750, 35.1790], [129.0765, 35.1790],'
       ' [129.0765, 35.1800], [129.0750, 35.1800]]]}}]')


def plan(north=None):
    pts = [(0, 0), (5200, 0), (5200, 3600), (0, 3600)]
    return PlanRead(readable=True, scale_from="dimensions",
                    walls=[PlanWall(x1=a[0], y1=a[1], x2=b[0], y2=b[1]) for a, b in zip(pts, pts[1:] + pts[:1])],
                    openings=[PlanOpening(type="window", wall=0, offset_mm=1500, width_mm=2000)],
                    north_deg=north, north_checked=True)


@pytest.fixture
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    s = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: s
    yield s
    main.app.dependency_overrides.clear()


@pytest.fixture
def c(svc):
    return TestClient(main.app)


@pytest.fixture
def geo(monkeypatch):
    from sim import geocode as g

    monkeypatch.setattr(g, "_http_get", lambda url, headers: GEO)


def from_plan(c, svc, north):
    svc.plan_reader = lambda data, content_type, name: plan(north)
    r = c.post("/api/projects/from-plan", files={"file": ("집.png", PNG_1PX, "image/png")})
    assert r.status_code == 201, r.text
    return r.json()


def test_plan_compass_sets_north(c, svc):
    p = from_plan(c, svc, 30.0)
    assert p["site"]["north_deg"] == 30.0 and p["site"]["north_basis"] == "plan"
    d = c.get(f"/api/projects/{p['project_id']}/sim/daylight", params={"date": "2026-06-21", "time": "12:00", "heatmap": "false"}).json()
    assert d["north_known"] is True and not any("방위" in a for a in d["assumptions"])


def test_plan_without_compass_leaves_north_unknown(c, svc):
    p = from_plan(c, svc, None)
    assert (p.get("site") or {}).get("north_deg") is None
    pid = p["project_id"]
    site = c.put(f"/api/projects/{pid}/site", json={"auto_north": True}).json()["site"]
    assert site["north_basis"] == "main_window_south"
    d = c.get(f"/api/projects/{pid}/sim/daylight", params={"date": "2026-06-21", "time": "12:00", "heatmap": "false"}).json()
    # 추정으로 계산은 하되, 방위를 모른다고 말한다 (하우니·MCP도 assumptions를 그대로 전한다)
    assert d["north_known"] is False and any("방위" in a for a in d["assumptions"])


def test_address_only_moves_the_sun_not_a_known_north(c, svc, geo):
    p = from_plan(c, svc, 30.0)
    site = c.put(f"/api/projects/{p['project_id']}/site", json={"address": "부산 연제구 중앙대로 1001"}).json()["site"]
    assert site["region"] == "부산" and site["north_deg"] == 30.0 and site["north_basis"] == "plan"


def test_hand_set_north_survives_address(c, svc, geo):
    p = from_plan(c, svc, None)
    pid = p["project_id"]
    c.put(f"/api/projects/{pid}/site", json={"north_deg": 123})
    site = c.put(f"/api/projects/{pid}/site", json={"address": "부산 연제구 중앙대로 1001"}).json()["site"]
    assert site["north_deg"] == 123 and site["north_basis"] == "manual"


def test_life_check_says_estimated_until_north_is_known(c, svc):
    with open(REAL, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    c.put(f"/api/projects/{pid}/site", json={"auto_north": True})  # 저장된 추정값
    cat = c.get("/api/catalog").json()
    sku = (cat["products"] if isinstance(cat, dict) else cat)[0]["sku"]
    room = c.get(f"/api/projects/{pid}/room").json()
    xs = [p[0] for w in room["walls"] for p in (w["start"], w["end"])]
    ys = [p[1] for w in room["walls"] for p in (w["start"], w["end"])]
    mid = [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2]
    c.post(f"/api/projects/{pid}/placements", json={"sku": sku, "center_xz": mid, "yaw_rad": 0, "snap": False})
    items = c.get(f"/api/projects/{pid}/life-check", params={"date": "2026-06-21"}).json()
    days = [v["daylight"] for v in items["items"].values()]
    assert days and all(x["estimated"] for x in days)
    c.put(f"/api/projects/{pid}/site", json={"north_deg": 10})
    items = c.get(f"/api/projects/{pid}/life-check", params={"date": "2026-06-21"}).json()
    days = [v["daylight"] for v in items["items"].values()]
    assert days and not any(x["estimated"] for x in days)
