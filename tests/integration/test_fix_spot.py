"""맞추기 (지예, 2026-12-16): 장·가전을 사이에 넣었는데 눈으로는 맞고 판정은 '안 들어가요'일 때
가까운 놓을 수 있는 자리로 옮기고, 늘일 수 있는 장은 틈에 맞게 폭을 바꾼다. 안 되면 왜 안 되는지 한 줄."""
import math

import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

REAL = main.config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"
CAB = [0.6, 2.0, 0.6]


@pytest.fixture
def c(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    with open(REAL, "rb") as f:
        return c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]


def beside(pl, dist, w):
    """pl 오른쪽(폭 축 +)으로 틈 dist(m)를 두고 폭 w인 것을 놓을 가운데 자리."""
    ux, uz = math.cos(pl["yaw_rad"] - math.pi / 2), math.sin(pl["yaw_rad"] - math.pi / 2)
    step = pl["size_m"][0] / 2 + dist + w / 2
    return [pl["center_xz"][0] + ux * step, pl["center_xz"][1] + uz * step]


def put(c, pid, sku, center, yaw, size=None):
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": sku, "center_xz": center, "yaw_rad": yaw, "snap": False,
                                                        **({"size_m": size} if size else {})})
    assert r.status_code == 200, r.text
    return r.json()["placement"]


def verdicts(c, pid):
    return {x["placement_id"]: x["verdict"] for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]}


@pytest.fixture
def slot(c, pid):
    """벽에 붙은 장 A, 그 오른쪽 0.6 m 띄워 장 B: 꼭 0.6 m 빈틈."""
    a = c.post(f"/api/projects/{pid}/auto-place", json={"sku": "decor:tallcab", "size_m": CAB}).json()["placement"]
    b = put(c, pid, "decor:tallcab", beside(a, 0.6, 0.6), a["yaw_rad"], CAB)
    return a, b


def test_hair_overlap_in_an_exact_slot_is_fixed_by_a_tiny_move(c, pid, slot):
    a, b = slot
    x = put(c, pid, "decor:tallcab", beside(a, 1e-5, 0.6), a["yaw_rad"], CAB)  # 오른쪽 B와 0.01 mm 겹침
    assert x["verdict"] == "no_fit"
    r = c.post(f"/api/projects/{pid}/placements/{x['placement_id']}/fix", json={})
    assert r.status_code == 200, r.text
    fixed = r.json()["placement"]
    assert fixed["verdict"] != "no_fit" and fixed["size_m"] == CAB
    assert math.dist(fixed["center_xz"], x["center_xz"]) < 1e-3
    assert r.json()["fix"]["moved_mm"] < 1
    assert "no_fit" not in verdicts(c, pid).values()


def test_too_wide_cabinet_shrinks_to_the_slot(c, pid, slot):
    a, b = slot
    x = put(c, pid, "decor:tallcab", beside(a, -0.01, 0.62), a["yaw_rad"], [0.62, 2.0, 0.6])  # 양옆으로 1 cm씩 겹침
    assert x["verdict"] == "no_fit"
    r = c.post(f"/api/projects/{pid}/placements/{x['placement_id']}/fix", json={"stretch": True})
    assert r.status_code == 200, r.text
    fixed = r.json()["placement"]
    assert fixed["verdict"] != "no_fit" and fixed["size_m"][0] == pytest.approx(0.6, abs=5e-4)
    assert r.json()["fix"]["resized"] is True
    assert "no_fit" not in verdicts(c, pid).values()


def test_fixed_size_item_that_cannot_fit_says_how_much_is_short(c, pid, slot):
    a, b = slot
    x = put(c, pid, "decor:tallcab", beside(a, -0.01, 0.62), a["yaw_rad"], [0.62, 2.0, 0.6])
    r = c.post(f"/api/projects/{pid}/placements/{x['placement_id']}/fix", json={"stretch": False})
    assert r.status_code == 422
    assert "20 mm" in r.json()["detail"] and "모자" in r.json()["detail"]
    after = next(q for q in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if q["placement_id"] == x["placement_id"])
    assert after["center_xz"] == x["center_xz"]  # 못 맞추면 그대로 둔다


def test_fix_spot_returns_a_pose_without_saving(c, pid, slot):
    a, b = slot
    before = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    r = c.post(f"/api/projects/{pid}/fix-spot", json={"sku": "decor:tallcab", "center_xz": beside(a, 1e-5, 0.6),
                                                      "yaw_rad": a["yaw_rad"], "size_m": CAB})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["found"] is True and out["verdict"] != "no_fit" and out["moved_mm"] < 1
    assert c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] == before


def test_fix_spot_on_a_good_spot_changes_nothing(c, pid, slot):
    a, b = slot
    spot = beside(b, 0.3, 0.6)
    r = c.post(f"/api/projects/{pid}/fix-spot", json={"sku": "decor:tallcab", "center_xz": spot, "yaw_rad": a["yaw_rad"], "size_m": CAB})
    out = r.json()
    if out["found"]:
        assert out["moved_mm"] == pytest.approx(0, abs=1e-6) and out["already"] is True


def test_fix_does_not_push_an_item_into_a_neighbours_clearance(c, pid):
    """냉장고 옆에 장을 바짝(2 mm) 붙이면 냉장고가 '안 들어가요'(옆 4 mm). 냉장고를 맞추면 반대쪽으로 비켜 선다."""
    fr = c.post(f"/api/projects/{pid}/auto-place", json={"sku": "G646GBB031"}).json()["placement"]
    cab = put(c, pid, "decor:tallcab", beside(fr, 0.002, 0.6), fr["yaw_rad"], CAB)
    assert verdicts(c, pid)[fr["placement_id"]] == "no_fit"
    r = c.post(f"/api/projects/{pid}/placements/{fr['placement_id']}/fix", json={})
    assert r.status_code == 200, r.text
    v = verdicts(c, pid)
    assert v[fr["placement_id"]] != "no_fit" and v[cab["placement_id"]] != "no_fit"


def test_fix_spot_uses_the_strict_check_of_the_placement_preview(c, pid, slot):
    """배치하기 미리보기(엄격 검사: 손잡이·마감까지 겹침 0)에서도 맞춘 자리는 그 검사를 통과한다."""
    a, b = slot
    body = {"sku": "decor:tallcab", "center_xz": beside(a, 1e-5, 0.6), "yaw_rad": a["yaw_rad"], "size_m": CAB, "base_m": 0,
            "snap": False, "slot": False, "strict": True}
    assert c.post(f"/api/projects/{pid}/pose-check", json=body).json()["verdict"] == "no_fit"
    out = c.post(f"/api/projects/{pid}/fix-spot", json=body).json()
    assert out["found"] is True
    again = c.post(f"/api/projects/{pid}/pose-check", json={**body, "center_xz": out["pose"]["center_xz"]}).json()
    assert again["verdict"] != "no_fit"


def test_cabinet_is_not_shrunk_to_less_than_half(c, pid, slot):
    a, b = slot
    x = put(c, pid, "decor:tallcab", beside(a, -0.35, 1.3), a["yaw_rad"], [1.3, 2.0, 0.6])  # 0.6 m 틈 가운데에 1.3 m 장
    r = c.post(f"/api/projects/{pid}/placements/{x['placement_id']}/fix", json={"stretch": True})
    assert r.status_code == 422, r.text
    assert "700 mm" in r.json()["detail"] and "모자" in r.json()["detail"]


def test_cabinet_much_wider_than_the_slot_still_shrinks_when_half_or_more_is_left(c, pid, slot):
    a, b = slot
    x = put(c, pid, "decor:tallcab", beside(a, -0.075, 0.75), a["yaw_rad"], [0.75, 2.0, 0.6])  # 0.6 m 틈에 0.75 m 장
    r = c.post(f"/api/projects/{pid}/placements/{x['placement_id']}/fix", json={"stretch": True})
    assert r.status_code == 200, r.text
    assert r.json()["placement"]["size_m"][0] == pytest.approx(0.6, abs=5e-4)


def test_reason_that_moving_cannot_fix_is_said_plainly(c, pid, slot):
    """천장보다 키가 큰 장은 옮겨도 안 들어간다: 옮기라고 하지 않고 까닭만."""
    a, b = slot
    x = put(c, pid, "decor:tallcab", beside(b, 0.3, 0.6), a["yaw_rad"], [0.6, 3.5, 0.6])
    assert any(r["code"] == "ceiling_low" and r["verdict"] == "no_fit" for r in x["reasons"])
    r = c.post(f"/api/projects/{pid}/placements/{x['placement_id']}/fix", json={})
    assert r.status_code == 422
    assert "옮겨서는" in r.json()["detail"] and "끌어 옮겨" not in r.json()["detail"]


def test_grouped_item_is_not_moved_alone(c, pid, slot):
    a, b = slot
    x = put(c, pid, "decor:tallcab", beside(a, 1e-5, 0.6), a["yaw_rad"], CAB)
    assert c.post(f"/api/projects/{pid}/groups", json={"ids": [x["placement_id"], b["placement_id"]]}).status_code == 200
    r = c.post(f"/api/projects/{pid}/placements/{x['placement_id']}/fix", json={})
    assert r.status_code == 422 and "그룹" in r.json()["detail"]
