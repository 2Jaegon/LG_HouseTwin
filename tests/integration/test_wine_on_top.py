"""작은 와인셀러(W0082GLE)를 스캔 아일랜드·조리대 위에 올리면 올린 가구는 옆·뒤 설치 여유에서 빠진다.

운영 p_622: 아일랜드 윗면 0.9122 m를 0.912로 반올림해 저장해서, 그 아일랜드가 와인셀러 왼쪽·오른쪽·뒤 0 mm 장애물로 잡혔다.
"""
import importlib.util
import json
import math
from pathlib import Path

_spec = importlib.util.spec_from_file_location("wine_top_fixture", Path(__file__).with_name("test_catalog_strict.py"))
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
env = _module.env

SKU = "W0082GLE"
# 운영 집 o11(아일랜드)·o12b(싱크대 옆 하부장)·o5(싱크대) 치수 그대로. 윗면이 mm로 딱 떨어지지 않는다
ISLAND = {"object_id": "o11", "category": "storage", "position": [3.0, 0.456, 3.0], "bbox_m": {"w": 1.0607, "h": 0.9124, "d": 0.8049}, "yaw_rad": -0.044}
RUN = [{"object_id": "o12b", "category": "storage", "position": [2.0, 0.464, 0.5], "bbox_m": {"w": 0.7706, "h": 0.9285, "d": 0.6126}, "yaw_rad": 0.0},
       {"object_id": "o5", "category": "sink", "position": [2.785, 0.464, 0.5], "bbox_m": {"w": 0.8, "h": 0.9285, "d": 0.6126}, "yaw_rad": 0.0}]


def with_objects(svc, pid, objects):
    path = svc.pdir(pid) / "scan" / "room.json"
    room = json.loads(path.read_text(encoding="utf8"))
    room["objects"] = objects
    path.write_text(json.dumps(room), encoding="utf8")


def place(c, pid, xz, yaw, host, base, strict=True):
    surface = {"installation_surface": {"kind": "countertop", "id": host}} if strict else {}
    height = {"base_m": base} if base else {}  # 높이를 안 주면 서버가 윗면을 찾아 mm로 반올림해 적는다 (알맞은 자리에 놓기 = auto-place)
    r = c.post(f"/api/projects/{pid}/placements", json={
        "sku": SKU, "center_xz": xz, "yaw_rad": yaw, **height, "snap": False, "slot": False, "strict": strict, **surface})
    assert r.status_code == 200, r.text
    return r.json()["placement"]


def blocked(x):
    return [q for q in x["reasons"] if q["verdict"] == "no_fit"]


def test_wine_cellar_on_scanned_island_does_not_measure_gaps_to_the_island(env):
    c, svc, pid = env
    with_objects(svc, pid, [ISLAND])
    for strict, base in ((True, .912), (False, .912), (False, None)):  # .912: 미리보기가 mm로 반올림해 돌려준 높이
        x = place(c, pid, [3.0, 3.0], math.pi / 2, "o11", base, strict)
        assert x["on"] == "o11"
        assert not blocked(x), blocked(x)
        assert c.delete(f"/api/projects/{pid}/placements/{x['placement_id']}").status_code == 200


def test_wine_cellar_on_counter_run_does_not_count_the_piece_under_it(env):
    """싱크대 옆 하부장 위: 밑에 깔린 하부장도, 같은 높이로 이어진 싱크대도 옆 가구가 아니다."""
    c, svc, pid = env
    with_objects(svc, pid, RUN)
    x = place(c, pid, [2.0, 0.5], math.pi / 2, "o12b", None, False)
    assert x["on"] == "o12b"
    assert not blocked(x), blocked(x)


def test_saved_rounded_height_still_skips_the_host(env):
    """운영 p_622 그대로: 저장된 높이 0.912가 아일랜드 윗면 0.9122보다 0.2 mm 낮아도 아일랜드는 옆·뒤 가구가 아니다."""
    c, svc, pid = env
    with_objects(svc, pid, [ISLAND])
    p, room = svc.get_project(pid), svc.get_room(pid)
    x = {"placement_id": "pl_w", "sku": SKU, "center_xz": [3.0, 3.0], "yaw_rad": math.pi / 2,
         "size_m": [.282, .497, .534], "base_m": .912, "on": "o11", "tabletop": True}
    p["scene_state"]["placements"] = [x]
    report = svc._appliance_site_review(room, p, x)
    bad = [q for q in report["checks"] if q["status"] == "no_fit"]
    assert not bad, bad


def test_saved_rounded_height_skips_counter_pieces_at_the_same_height(env):
    """같은 높이로 이어진 싱크대(o5) 옆 하부장(o12b) 위: 반올림한 높이 0.928이어도 싱크대는 옆 가구가 아니다 (윗면 0.9285)."""
    c, svc, pid = env
    with_objects(svc, pid, RUN)
    p, room = svc.get_project(pid), svc.get_room(pid)
    x = {"placement_id": "pl_w", "sku": SKU, "center_xz": [2.2, 0.5], "yaw_rad": math.pi / 2,
         "size_m": [.282, .497, .534], "base_m": .928, "on": "o12b", "tabletop": True}
    p["scene_state"]["placements"] = [x]
    report = svc._appliance_site_review(room, p, x)
    bad = [q for q in report["checks"] if q["status"] == "no_fit"]
    assert not bad, bad


def test_preview_with_rounded_height_on_island_is_not_blocked(env):
    """'알맞은 자리에 놓기' 미리보기: auto-spot이 준 높이(mm 반올림)로 pose-check를 불러도 아일랜드까지 0 mm가 아니다."""
    c, svc, pid = env
    with_objects(svc, pid, [ISLAND])
    r = c.post(f"/api/projects/{pid}/pose-check", json={
        "sku": SKU, "center_xz": [3.0, 3.0], "yaw_rad": math.pi / 2, "base_m": .912, "snap": False, "slot": False,
        "strict": True, "installation_surface": {"kind": "countertop", "id": "o11"}})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["verdict"] != "no_fit", out["reasons"]
    assert all((out["gaps"].get(k) or {}).get("ref") != "o11" for k in ("left", "right", "back", "front")), out["gaps"]
