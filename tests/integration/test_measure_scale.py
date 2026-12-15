"""벽 하나를 재면 그 비율로 3D 집 전체를 바로잡는다 (docs/specs/fit-rules.md '기준 벽').

지예(2026-12-02): 스캔 1 m인 벽을 재 보니 1.7 m면 1.7배로 집 전체(벽·문·창·스캔 가구 자리)를 고친다.
높이는 그대로, 놓은 LG 제품은 크기 그대로 자리만 비율대로. 30% 넘게 다르면 한 번 묻는다. 여러 벽을 재면 평균.
"""
import math

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

SAMPLE = main.config.ROOT / "data" / "samples" / "synthetic_room.usdz"
FRIDGE = "G646GBB031"


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def pid(c):
    with open(SAMPLE, "rb") as f:
        return c.post("/api/projects", files={"file": ("room.usdz", f)}).json()["project_id"]


def room(c, pid):
    return c.get(f"/api/projects/{pid}/room").json()


def measure(c, pid, wid, length, **kw):
    return c.put(f"/api/projects/{pid}/walls/{wid}/measured", json={"length_m": length, "by": "customer", **kw})


def test_big_difference_asks_once_then_scales_the_whole_house(c, pid):
    r0 = room(c, pid)
    w = max(r0["walls"], key=lambda w: w["scanned"]["length_m"])
    k = 1.4
    target = round(w["scanned"]["length_m"] * k, 3)
    r = measure(c, pid, w["wall_id"], target)
    assert r.status_code == 409 and "%" in r.json()["detail"]  # 벽을 제대로 골랐는지 묻는다
    assert room(c, pid)["walls"] == r0["walls"]                 # 묻는 동안은 아무것도 안 바뀐다
    assert measure(c, pid, w["wall_id"], target, confirm=True).status_code == 200
    r1 = room(c, pid)
    for a, b in zip(r0["walls"], r1["walls"]):
        assert math.dist(b["start"], b["end"]) == pytest.approx(math.dist(a["start"], a["end"]) * k, rel=1e-3)
        assert b["scanned"]["height_m"] == a["scanned"]["height_m"]  # 높이는 그대로
    for a, b in zip(r0["openings"], r1["openings"]):
        assert b["width_m"] == pytest.approx(a["width_m"] * k, rel=1e-3) and b["height_m"] == a["height_m"]
    # 맞은편 벽까지 거리도 비율대로 (집이 통째로 커진다)
    xs0 = [p[0] for w in r0["walls"] for p in (w["start"], w["end"])]
    xs1 = [p[0] for w in r1["walls"] for p in (w["start"], w["end"])]
    assert max(xs1) - min(xs1) == pytest.approx((max(xs0) - min(xs0)) * k, rel=1e-3)


def test_small_difference_needs_no_question(c, pid):
    w = room(c, pid)["walls"][0]
    assert measure(c, pid, w["wall_id"], round(w["scanned"]["length_m"] * 1.02, 3)).status_code == 200


def test_placed_lg_product_keeps_its_size_and_follows_the_ratio(c, pid):
    r0 = room(c, pid)
    xs = [p[0] for w in r0["walls"] for p in (w["start"], w["end"])]
    zs = [p[1] for w in r0["walls"] for p in (w["start"], w["end"])]
    cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    at = [cx + 1.0, cz]
    pl = c.post(f"/api/projects/{pid}/placements", json={"sku": FRIDGE, "center_xz": at, "yaw_rad": 0, "snap": False}).json()["placement"]
    w = r0["walls"][0]
    assert measure(c, pid, w["wall_id"], round(w["scanned"]["length_m"] * 1.2, 3)).status_code == 200
    now = next(x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if x["placement_id"] == pl["placement_id"])
    assert now["size_m"] == pl["size_m"]  # LG 제품 크기는 카탈로그 그대로
    assert now["center_xz"][0] == pytest.approx(cx + 1.0 * 1.2, abs=0.01)
    assert now["center_xz"][1] == pytest.approx(cz, abs=0.01)


def test_clearing_the_measurement_puts_the_house_back(c, pid):
    r0 = room(c, pid)
    w = r0["walls"][0]
    assert measure(c, pid, w["wall_id"], round(w["scanned"]["length_m"] * 1.1, 3)).status_code == 200
    assert c.delete(f"/api/projects/{pid}/walls/{w['wall_id']}/measured").status_code == 200
    r2 = room(c, pid)
    for a, b in zip(r0["walls"], r2["walls"]):
        assert b["start"] == pytest.approx(a["start"], abs=1e-3) and b["end"] == pytest.approx(a["end"], abs=1e-3)
    assert all(x["measured"] is None for x in r2["walls"])


def test_measuring_a_second_wall_averages_then_each_taped_wall_matches(c, pid):
    # 지예(12-15): 오차율(평균 배율)로 집 전체를 고친 뒤, 잰 벽은 잰 값에 딱 맞고 집은 닫힌 네모 그대로여야 한다
    r0 = room(c, pid)
    a, b = r0["walls"][0], r0["walls"][1]  # 합성 방: w1 아래 5.2 m, w2 오른쪽 3.6 m, w3 위, w4 왼쪽
    ta, tb = round(a["scanned"]["length_m"] * 1.02, 3), round(b["scanned"]["length_m"] * 1.04, 3)
    measure(c, pid, a["wall_id"], ta)
    measure(c, pid, b["wall_id"], tb)
    k = c.get(f"/api/projects/{pid}").json()["scene_state"]["house_scale"]
    assert k == pytest.approx((ta + tb) / (a["scanned"]["length_m"] + b["scanned"]["length_m"]), abs=1e-4)
    w = {x["wall_id"]: x for x in room(c, pid)["walls"]}
    L = lambda wid: math.dist(w[wid]["start"], w[wid]["end"])  # noqa: E731
    assert L("w1") == pytest.approx(ta, abs=1e-3) and L("w3") == pytest.approx(ta, abs=1e-3)  # 맞은편 벽도 같은 길이
    assert L("w2") == pytest.approx(tb, abs=1e-3) and L("w4") == pytest.approx(tb, abs=1e-3)
    for p, q in ((w["w1"]["start"], w["w4"]["start"]), (w["w1"]["end"], w["w2"]["start"]),
                 (w["w3"]["end"], w["w2"]["end"]), (w["w3"]["start"], w["w4"]["end"])):
        assert p == pytest.approx(q, abs=1e-6)  # 모서리는 붙어 있다
    for x in w.values():
        assert x["measured"]["length_m"] == pytest.approx(L(x["wall_id"]), abs=1e-3)  # 길이 글자 = 3D 길이


def test_three_times_off_is_refused(c, pid):
    w = room(c, pid)["walls"][0]
    assert measure(c, pid, w["wall_id"], round(w["scanned"]["length_m"] * 3.5, 3), confirm=True).status_code == 422


def _center(r, oid):
    o = next(x for x in r["openings"] if x["opening_id"] == oid)
    w = next(x for x in r["walls"] if x["wall_id"] == o["wall_id"])
    L = math.dist(w["start"], w["end"])
    t = (o["offset_m"] + o["width_m"] / 2) / L
    return [w["start"][i] + (w["end"][i] - w["start"][i]) * t for i in (0, 1)]


def test_door_moved_after_two_taped_walls_stays_where_it_was_put(c, pid):
    # 맞춘 모양을 보고 고친 문 자리가 다시 읽을 때 또 옮겨지면 안 된다 (맞추기는 한 번만 들어간다)
    r0 = room(c, pid)
    a, b = r0["walls"][0], r0["walls"][1]
    measure(c, pid, a["wall_id"], round(a["scanned"]["length_m"] * 1.02, 3))
    measure(c, pid, b["wall_id"], round(b["scanned"]["length_m"] * 1.04, 3))
    r1 = room(c, pid)
    d1 = next(x for x in r1["openings"] if x["opening_id"] == "d1")
    assert c.put(f"/api/projects/{pid}/openings/d1/size", json={"offset_m": d1["offset_m"] + 0.3}).status_code == 200
    r2 = room(c, pid)
    w3 = next(x for x in r1["walls"] if x["wall_id"] == d1["wall_id"])
    u = [(w3["end"][i] - w3["start"][i]) / math.dist(w3["start"], w3["end"]) for i in (0, 1)]
    want = [_center(r1, "d1")[i] + u[i] * 0.3 for i in (0, 1)]
    assert _center(r2, "d1") == pytest.approx(want, abs=1e-3)
    for x, y in zip(r1["walls"], r2["walls"]):  # 벽도 다시 옮겨지지 않는다
        assert y["start"] == pytest.approx(x["start"], abs=1e-6) and y["end"] == pytest.approx(x["end"], abs=1e-6)


def test_clearing_one_of_two_taped_walls_undoes_its_fit(c, pid):
    r0 = room(c, pid)
    a, b = r0["walls"][0], r0["walls"][1]
    measure(c, pid, a["wall_id"], round(a["scanned"]["length_m"] * 1.02, 3))
    measure(c, pid, b["wall_id"], round(b["scanned"]["length_m"] * 1.04, 3))
    assert c.delete(f"/api/projects/{pid}/walls/{b['wall_id']}/measured").status_code == 200
    r = room(c, pid)
    for w0, w1 in zip(r0["walls"], r["walls"]):  # 남은 잰 벽 하나 비율로 통째로 (옮겼던 끝 벽은 제자리)
        assert math.dist(w1["start"], w1["end"]) == pytest.approx(math.dist(w0["start"], w0["end"]) * 1.02, abs=1e-3)
        assert w1["measured"]["length_m"] == pytest.approx(w0["scanned"]["length_m"] * 1.02, abs=1e-3)
    assert c.delete(f"/api/projects/{pid}/walls/{a['wall_id']}/measured").status_code == 200
    for w0, w1 in zip(r0["walls"], room(c, pid)["walls"]):
        assert w1["start"] == pytest.approx(w0["start"], abs=1e-4) and w1["end"] == pytest.approx(w0["end"], abs=1e-4)
