"""배치 불가·조건부 제품의 대안 추천 API와 '이 위치에 배치하기' (docs/specs/fit-rules.md '대안 추천')."""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

REAL = main.config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"
SKU = "G646GBB031"  # 914 mm 냉장고 (LGE.COM 실제품)


@pytest.fixture
def c(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def scene(c):
    """알맞은 자리에 냉장고 하나, 그 옆에 같은 냉장고를 반쯤 겹쳐 놓아 불가로 만든다."""
    with open(REAL, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    a = c.post(f"/api/projects/{pid}/auto-place", json={"sku": SKU}).json()["placement"]
    cx, cz = a["center_xz"]
    b = c.post(f"/api/projects/{pid}/placements", json={"sku": SKU, "center_xz": [cx + 0.85, cz], "yaw_rad": a["yaw_rad"]}).json()
    return pid, a, b["placement"]


def test_no_fit_placement_gets_placeable_same_category_products(c, scene):
    pid, _, bad = scene
    assert bad["verdict"] == "no_fit"
    r = c.get(f"/api/projects/{pid}/placements/{bad['placement_id']}/alternatives")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "recommend" and body["base"]["sku"] == SKU and body["base_checks"]
    assert 1 <= len(body["items"]) <= 3
    for it in body["items"]:
        assert it["category"] == "refrigerator" and it["sku"] != SKU
        assert it["verdict"] in {"fit", "conditional"}
        assert it["pose"]["center_xz"] and it["reasons"] and "diff" in it and "thumb" in it
        # 같은 자리 판정을 다시 해도 같은 결과
        chk = c.post(f"/api/projects/{pid}/pose-check", json={"sku": it["sku"], "center_xz": it["pose"]["center_xz"],
                                                               "yaw_rad": it["pose"]["yaw_rad"], "snap": False,
                                                               "placement_id": bad["placement_id"]}).json()
        assert chk["verdict"] == it["verdict"]
    # 추천은 저장하지 않는다
    pls = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    assert next(x for x in pls if x["placement_id"] == bad["placement_id"])["sku"] == SKU


def test_place_recommended_product_at_same_spot(c, scene):
    pid, _, bad = scene
    it = c.get(f"/api/projects/{pid}/placements/{bad['placement_id']}/alternatives").json()["items"][0]
    r = c.post(f"/api/projects/{pid}/placements/{bad['placement_id']}/alternatives/apply", json={"sku": it["sku"]})
    assert r.status_code == 200, r.text
    out = r.json()
    pl = out["placement"]
    assert pl["sku"] == it["sku"] and pl["verdict"] == it["verdict"] and out["replaced"] == bad["placement_id"]
    skus = [x["sku"] for x in out["scene_state"]["placements"]]
    assert skus.count(SKU) == 1 and bad["placement_id"] not in [x["placement_id"] for x in out["scene_state"]["placements"]]


def test_apply_refuses_products_that_were_not_recommended(c, scene):
    pid, _, bad = scene
    r = c.post(f"/api/projects/{pid}/placements/{bad['placement_id']}/alternatives/apply", json={"sku": SKU})
    assert r.status_code == 422
    pls = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    assert any(x["placement_id"] == bad["placement_id"] for x in pls)   # 원래 제품은 그대로


def test_fit_or_conditional_base_and_errors(c, scene):
    pid, good, _ = scene
    pls = c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    good = next(x for x in pls if x["placement_id"] == good["placement_id"])   # 옆에 놓은 것 때문에 다시 판정됐을 수 있다
    body = c.get(f"/api/projects/{pid}/placements/{good['placement_id']}/alternatives").json()
    assert body["base_verdict"] == good["verdict"]
    assert body["status"] == ("not_needed" if good["verdict"] == "fit" else "recommend")
    assert c.get(f"/api/projects/{pid}/placements/pl_999/alternatives").status_code == 404
    assert c.get(f"/api/projects/{pid}/placements/{good['placement_id']}/alternatives?limit=0").status_code == 422


def test_mcp_tool_returns_same_result(c, scene, monkeypatch):
    from mcp_server import server
    pid, _, bad = scene
    monkeypatch.setattr(server, "svc", lambda: main.app.dependency_overrides[main.get_service]())
    out = server.suggest_alternatives(placement_id=bad["placement_id"], project_id=pid)
    api = c.get(f"/api/projects/{pid}/placements/{bad['placement_id']}/alternatives").json()
    assert [i["sku"] for i in out["items"]] == [i["sku"] for i in api["items"]]
