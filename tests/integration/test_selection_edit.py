"""드래그로 고른 여러 개를 한꺼번에 옮기기·돌리기·지우기 (docs/specs/collide.md '선택 묶음 편집').

- 고른 것만 같은 만큼 옮기고 같은 기준점 둘레로 돌린다. 간격·방향·높이 그대로.
- 하나라도 막히면 아무것도 바꾸지 않는다 (멈춘 자리까지 옮기지도 않는다). 막은 것과 이유를 돌려준다.
- 지우기: 놓은 것은 빼고 스캔 가구는 숨긴다 (스캔 원본은 그대로). 미리 보기(dry_run)는 대상과 같이 바뀌는 것을 알려 준다.
- restore: 되돌리기용. 적어 둔 자리로 길 검사 없이 한 번에.
"""
import math

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

REAL = main.config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz"
UP = math.pi / 2


@pytest.fixture
def c(tmp_path):
    svc = Service(storage=tmp_path / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def home(c):
    """스캔 가구를 치운 빈 집에 식탁 1개 + 의자 4개 + 아일랜드 1개."""
    with open(REAL, "rb") as f:
        pid = c.post("/api/projects", files={"file": ("home.usdz", f)}, data={"scanned_by": "customer"}).json()["project_id"]
    assert c.put(f"/api/projects/{pid}/objects/hidden", json={"hidden": True}).status_code == 200

    def put(sku, x, y, yaw, size):
        r = c.post(f"/api/projects/{pid}/placements", json={"sku": sku, "center_xz": [x, y], "yaw_rad": yaw, "snap": False, "slot": False, "size_m": list(size)})
        assert r.status_code == 200, r.text
        return r.json()["placement"]["placement_id"]

    chair = (0.45, 0.85, 0.45)
    ids = {
        "table": put("decor:table", -2.5, 2.0, UP, (1.2, 0.74, 0.8)),
        "c1": put("decor:chair", -2.8, 2.65, -UP, chair), "c2": put("decor:chair", -2.2, 2.65, -UP, chair),
        "c3": put("decor:chair", -2.8, 1.35, UP, chair), "c4": put("decor:chair", -2.2, 1.35, UP, chair),
        "island": put("decor:island", -2.5, 0.35, UP, (1.4, 0.9, 0.6)),
    }
    return pid, ids


def scene(c, pid):
    return c.get(f"/api/projects/{pid}").json()["scene_state"]


def poses(c, pid):
    return {x["placement_id"]: (x["center_xz"], x["yaw_rad"]) for x in scene(c, pid)["placements"]}


def edit(c, pid, **body):
    return c.post(f"/api/projects/{pid}/selection", json=body)


def four(ids):
    return [ids["table"], ids["c1"], ids["c2"], ids["c3"]]  # c4는 뺐다


def test_move_moves_only_selected_by_same_delta(c, home):
    pid, ids = home
    before = poses(c, pid)
    r = edit(c, pid, op="move", ids=four(ids), delta_xz=[-1.0, 0.0])
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["applied"] and out["blocked"] == []
    after = poses(c, pid)
    for i in four(ids):
        assert after[i][0] == pytest.approx([before[i][0][0] - 1.0, before[i][0][1]], abs=1e-6)
        assert after[i][1] == pytest.approx(before[i][1])
    assert after[ids["c4"]] == before[ids["c4"]]  # 뺀 의자는 그대로
    assert after[ids["island"]] == before[ids["island"]]
    # 되돌리기용으로 바꾸기 전 자리를 돌려준다
    assert out["before"]["placements"][ids["table"]]["center_xz"] == pytest.approx(before[ids["table"]][0])


def test_blocked_move_changes_nothing_and_says_who_and_why(c, home):
    pid, ids = home
    before, ss = poses(c, pid), scene(c, pid)
    out = edit(c, pid, op="move", ids=four(ids), delta_xz=[0.0, -1.2]).json()
    assert out["applied"] is False
    by = {b["id"]: b for b in out["blocked"]}
    assert by[ids["c3"]]["hit"]["id"] == ids["island"]  # 의자가 아일랜드에 걸린다
    assert by[ids["table"]]["hit"]["id"] == ids["c4"]  # 식탁이 뺀 의자에 걸린다
    assert all(b["reason"] for b in out["blocked"])
    assert poses(c, pid) == before  # 아무것도 안 움직였다 (멈춘 자리까지 옮기지도 않는다)
    assert scene(c, pid) == ss


def test_dry_run_checks_without_saving(c, home):
    pid, ids = home
    before = poses(c, pid)
    out = edit(c, pid, op="move", ids=four(ids), delta_xz=[-1.0, 0.0], dry_run=True).json()
    assert out["ok"] is True and out["applied"] is False
    assert poses(c, pid) == before


def test_turn_rotates_around_footprint_centre_keeping_spacing(c, home):
    pid, ids = home
    assert edit(c, pid, op="move", ids=four(ids), delta_xz=[-1.0, 0.0]).json()["applied"]
    before = poses(c, pid)
    out = edit(c, pid, op="turn", ids=four(ids), turn_rad=UP).json()
    assert out["applied"], out
    px, py = out["pivot"]
    assert [px, py] == pytest.approx([-3.5, 2.0], abs=1e-3)  # 고른 것 전체 바닥 외곽의 가운데
    after = poses(c, pid)
    for i in four(ids):
        (x, y), yaw = before[i]
        dx, dy = x - px, y - py
        assert after[i][0] == pytest.approx([px - dy, py + dx], abs=1e-6)  # 기준점 둘레로 90°
        assert after[i][1] == pytest.approx(yaw + UP)
    a, b = ids["table"], ids["c1"]
    assert math.dist(after[a][0], after[b][0]) == pytest.approx(math.dist(before[a][0], before[b][0]))  # 간격 그대로
    assert after[ids["c4"]] == before[ids["c4"]]


def test_turn_blocked_by_left_out_chair_changes_nothing(c, home):
    pid, ids = home
    before = poses(c, pid)
    out = edit(c, pid, op="turn", ids=four(ids), turn_rad=UP).json()
    assert out["applied"] is False
    assert any(b["hit"]["id"] == ids["c4"] for b in out["blocked"])
    assert poses(c, pid) == before


def test_locked_item_is_refused(c, home):
    pid, ids = home
    assert c.put(f"/api/projects/{pid}/locked", json={"id": ids["c1"], "locked": True}).status_code == 200
    r = edit(c, pid, op="move", ids=four(ids), delta_xz=[-1.0, 0.0])
    assert r.status_code == 422 and "고정" in r.json()["detail"]


def test_remove_preview_then_remove_hides_scan_object(c, home):
    pid, ids = home
    assert c.put(f"/api/projects/{pid}/objects/o21/hidden", json={"hidden": False}).status_code == 200
    pre = edit(c, pid, op="remove", ids=four(ids), objects=["o21"], dry_run=True).json()
    assert pre["applied"] is False and len(pre["targets"]) == 5
    assert ids["c1"] in poses(c, pid)
    out = edit(c, pid, op="remove", ids=four(ids), objects=["o21"]).json()
    assert out["applied"]
    left = poses(c, pid)
    assert not set(four(ids)) & set(left) and ids["c4"] in left and ids["island"] in left
    assert "o21" in scene(c, pid)["hidden_objects"]
    assert any(o["object_id"] == "o21" for o in c.get(f"/api/projects/{pid}/room").json()["objects"])  # 스캔 원본은 그대로


def test_scan_object_moves_and_turns_with_selection(c, home):
    pid, _ = home
    assert c.put(f"/api/projects/{pid}/objects/o21/hidden", json={"hidden": False}).status_code == 200
    out = edit(c, pid, op="move", objects=["o21"], delta_xz=[0.0, -0.3]).json()
    assert out["applied"], out
    assert scene(c, pid)["object_poses"]["o21"]["center_xz"] == pytest.approx([-1.22, -0.71], abs=0.01)
    assert out["before"]["objects"]["o21"] is None  # 원래 스캔 자리였다
    out = edit(c, pid, op="turn", objects=["o21"], turn_rad=UP).json()
    assert out["applied"], out
    assert scene(c, pid)["object_poses"]["o21"]["yaw_rad"] == pytest.approx(UP, abs=1e-6)


def test_restore_puts_back_in_one_go(c, home):
    pid, ids = home
    before = poses(c, pid)
    moved = edit(c, pid, op="move", ids=four(ids), delta_xz=[-1.0, 0.0]).json()
    r = edit(c, pid, op="restore", poses=moved["before"])
    assert r.status_code == 200, r.text
    after = poses(c, pid)
    for i in four(ids):
        assert after[i][0] == pytest.approx(before[i][0]) and after[i][1] == pytest.approx(before[i][1])


def test_hidden_object_cannot_be_selected(c, home):
    pid, _ = home
    r = edit(c, pid, op="move", objects=["o21"], delta_xz=[0.1, 0.0])
    assert r.status_code == 422
