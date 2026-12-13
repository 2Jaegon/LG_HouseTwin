"""스캔 가구 크기 바꾸기: 라이다 스캔(USDZ)에서 나온 수납장·식탁 같은 물건의 폭·깊이·높이를 고친다.

크기는 scene_state.object_poses[id].size_m에만 적고 스캔 파일은 그대로 둔다. 바닥 높이는 그대로 두고 위로만 늘고 준다.
"""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

REAL = main.config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"
SKU = "G646GBB031"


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


def _objs(c, pid):
    return {o["object_id"]: o for o in c.get(f"/api/projects/{pid}/room").json()["objects"]}


def _table(c, pid):
    return max((o for o in _objs(c, pid).values() if o["category"] == "table"), key=lambda o: o["bbox_m"]["w"])


def _put(c, pid, o, **kw):
    body = {"center_xz": [o["position"][0], o["position"][2]], "yaw_rad": o["yaw_rad"], **kw}
    return c.put(f"/api/projects/{pid}/objects/{o['object_id']}/pose", json=body)


def test_resize_keeps_the_floor_and_the_scan_file(c, pid):
    t = _table(c, pid)
    b = t["bbox_m"]
    want = [round(b["w"] - 0.3, 3), round(b["h"] + 0.1, 3), round(b["d"] - 0.1, 3)]
    r = _put(c, pid, t, size_m=want)
    assert r.status_code == 200, r.text
    now = _objs(c, pid)[t["object_id"]]
    assert [now["bbox_m"][k] for k in "whd"] == pytest.approx(want)
    bottom = t["position"][1] - b["h"] / 2
    assert now["position"][1] - now["bbox_m"]["h"] / 2 == pytest.approx(bottom)  # 바닥에 붙은 채로 위로만 늘었다
    assert c.get(f"/api/projects/{pid}").json()["scene_state"]["object_poses"][t["object_id"]]["size_m"] == pytest.approx(want)


def test_moving_after_resize_keeps_the_size(c, pid):
    t = _table(c, pid)
    b = t["bbox_m"]
    want = [round(b["w"] - 0.4, 3), b["h"], b["d"]]
    assert _put(c, pid, t, size_m=want).status_code == 200
    moved = _objs(c, pid)[t["object_id"]]
    r = _put(c, pid, {**moved, "position": [moved["position"][0] + 0.05, moved["position"][1], moved["position"][2]]})
    assert r.status_code == 200, r.text
    assert _objs(c, pid)[t["object_id"]]["bbox_m"]["w"] == pytest.approx(want[0])


def test_reset_brings_back_scanned_size(c, pid):
    t = _table(c, pid)
    assert _put(c, pid, t, size_m=[0.8, t["bbox_m"]["h"], 0.6]).status_code == 200
    assert c.delete(f"/api/projects/{pid}/objects/{t['object_id']}/pose").status_code == 200
    back = _objs(c, pid)[t["object_id"]]
    assert back["bbox_m"] == pytest.approx(t["bbox_m"]) and back["position"] == pytest.approx(t["position"])


def test_bad_sizes_are_refused(c, pid):
    t = _table(c, pid)
    assert _put(c, pid, t, size_m=[1, 1]).status_code == 422  # 세 값
    assert _put(c, pid, t, size_m=[0, 1, 1]).status_code == 422  # 너무 작다
    assert _put(c, pid, t, size_m=[40, 1, 40]).status_code == 422  # 집 밖으로 나간다


def test_wall_measure_after_resize_scales_the_new_size(c, pid):
    t = _table(c, pid)
    want = [round(t["bbox_m"]["w"] - 0.4, 3), t["bbox_m"]["h"], round(t["bbox_m"]["d"] - 0.1, 3)]
    assert _put(c, pid, t, size_m=want).status_code == 200
    w = max(c.get(f"/api/projects/{pid}/room").json()["walls"], key=lambda q: q["scanned"]["length_m"])
    r = c.put(f"/api/projects/{pid}/walls/{w['wall_id']}/measured", json={"length_m": round(w["scanned"]["length_m"] * 1.05, 3), "by": "customer"})
    assert r.status_code == 200, r.text
    k = c.get(f"/api/projects/{pid}").json()["scene_state"].get("house_scale") or 1.0
    now = _objs(c, pid)[t["object_id"]]
    assert now["bbox_m"]["w"] == pytest.approx(want[0] * k, abs=1e-3)
    assert now["bbox_m"]["h"] == pytest.approx(want[1])  # 높이는 그대로


def test_shrinking_frees_the_spot_for_a_product(c, pid):
    t = _table(c, pid)
    room = c.get(f"/api/projects/{pid}/room").json()
    others = [o["object_id"] for o in room["objects"] if o["object_id"] != t["object_id"]]
    assert c.put(f"/api/projects/{pid}/objects/hidden", json={"hidden": True, "object_ids": others}).status_code == 200
    x, _, z = t["position"]
    import math
    # 식탁 폭 끝 근처에 가전을 놓아 겹치게 한 뒤, 식탁 폭을 줄여 그 자리를 비운다
    u = (math.cos(t["yaw_rad"]), math.sin(t["yaw_rad"]))  # 스캔 가구 폭 축 (glb 상자 x)
    edge = t["bbox_m"]["w"] / 2 - 0.2
    spot = [x + u[0] * edge, z + u[1] * edge]
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": SKU, "center_xz": spot, "yaw_rad": 0, "snap": False}).json()
    assert any(q["code"] == "overlaps_object" and q["ref"] == t["object_id"] for q in r["placement"]["reasons"])
    r = _put(c, pid, t, size_m=[0.6, t["bbox_m"]["h"], t["bbox_m"]["d"]])
    assert r.status_code == 200, r.text
    st = c.get(f"/api/projects/{pid}").json()["scene_state"]
    assert not any(q["code"] == "overlaps_object" and q["ref"] == t["object_id"] for q in st["placements"][0]["reasons"])


def test_table_slides_over_its_chairs_and_chair_slides_under_the_table(c, pid):
    # 스캔 식탁(o25)은 의자(o10·o17)가 밑에 들어가 있다. 의자에 막혀 식탁이 꼼짝 못 하던 것 (지예, 2026-12-10)
    objs = _objs(c, pid)
    t = objs["o25"]
    x, _, z = t["position"]
    r = c.put(f"/api/projects/{pid}/objects/o25/pose", json={"center_xz": [x, z + 0.25], "yaw_rad": t["yaw_rad"]})
    assert r.status_code == 200, r.text
    assert _objs(c, pid)["o25"]["position"][2] == pytest.approx(z + 0.25, abs=1e-3)
    ch = objs["o17"]  # 의자는 빼냈다가 다시 식탁 밑으로 밀어 넣을 수 있다
    cx, _, cz = ch["position"]
    for to in (cz - 0.4, cz - 0.1):
        r = c.put(f"/api/projects/{pid}/objects/o17/pose", json={"center_xz": [cx, to], "yaw_rad": ch["yaw_rad"]})
        assert r.status_code == 200, r.text
        assert _objs(c, pid)["o17"]["position"][2] == pytest.approx(to, abs=1e-3)
