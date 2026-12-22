"""하우니 맞춤장으로 주방 벽을 짤 때 싱크·하부장·상부장을 조합한다 (지예 12-22).

'알아서 해 줘'라고 하면 냉장고 칸 옆을 키큰장으로만 채웠다 ('냉장고에 키큰 장만 나열하는 형식이라 너무 별로').
이제 주방 벽의 기본은 '주방 한 줄': 공간 꾸미기·빌트인 자동 채움과 같은 엔진(recommender.autofill)으로
냉장고 칸 → 첫 작업대 → 싱크 → 조리대 → 인덕션 칸 → 수납, 위에 상부장과 인덕션 위 후드장.
가전 칸 크기·판정은 그 엔진과 맞춤장 판정 그대로다 (규격을 줄이거나 경고를 끄지 않는다).
"""
import pytest

from core import config
from core.cab_talk import read_cab
from core.service import Service

SYN = (config.ROOT / "data" / "samples" / "synthetic_room.usdz").read_bytes()
APT = (config.ROOT / "data" / "samples" / "apt_living_kitchen.usdz").read_bytes()
KITCHEN_SIDE = [2.9, 1.8]
FRIDGE = "G646GBB341"


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    return Service(storage=tmp_path)


@pytest.fixture()
def small(svc):
    """5.2 × 3.6 m 방 가운데(x 2.6)에 벽을 세워 오른쪽이 주방 (주방 쪽 벽 3.5 m)"""
    pid = svc.create_project_from_usdz(SYN)["project_id"]
    svc.set_objects_hidden(pid, True)
    wid = svc.add_wall(pid, [2.6, 0.05], [2.6, 3.55])["wall_id"]
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    svc.create_zone(pid, "bedroom", [[0.05, 0.05], [2.55, 0.05], [2.55, 3.55], [0.05, 3.55]], name="침실 2")
    svc.create_zone(pid, "kitchen", [[2.65, 0.05], [5.15, 0.05], [5.15, 3.55], [2.65, 3.55]])
    return pid, wid


@pytest.fixture()
def big(svc):
    """거실·주방 샘플 집 전체를 주방 영역으로: 7.8 m 벽(w1)에 주방 한 줄을 다 놓는다"""
    pid = svc.create_project_from_usdz(APT)["project_id"]
    svc.set_objects_hidden(pid, True)
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    room = svc.get_room(pid)
    xs = [v for w in room.walls for v in (w.start[0], w.end[0])]
    zs = [v for w in room.walls for v in (w.start[1], w.end[1])]
    x0, x1, z0, z1 = min(xs) + 0.1, max(xs) - 0.1, min(zs) + 0.1, max(zs) - 0.1
    svc.create_zone(pid, "kitchen", [[x0, z0], [x1, z0], [x1, z1], [x0, z1]])
    w1 = next(w for w in room.walls if w.wall_id == "w1")
    mid = [(w1.start[0] + w1.end[0]) / 2, (w1.start[1] + w1.end[1]) / 2]
    toward = [mid[0] + (0.5 if mid[0] < (x0 + x1) / 2 else -0.5) * (abs(w1.start[0] - w1.end[0]) < 0.1),
              mid[1] + (0.5 if mid[1] < (z0 + z1) / 2 else -0.5) * (abs(w1.start[1] - w1.end[1]) < 0.1)]
    return pid, "w1", toward


def _hash(svc, pid, kind, id_):
    return next(e["hash"] for e in svc.elements(pid) if (e["kind"], e["id"]) == (kind, id_))


def _q(out, key):
    return next((q for q in out["questions"] if q["key"] == key), None)


def _presets(plan, tier):
    return [m.get("preset") or m.get("kind") for m in sorted(plan["rows"][tier], key=lambda m: m["s_mm"])]


def test_kitchen_wall_recommends_a_kitchen_line_first(svc, small):
    pid, wid = small
    h = _hash(svc, pid, "wall", wid)
    out = svc.assist(pid, f"#{h} 가구장 넣어 줘", aim_at={h: KITCHEN_SIDE})
    fill = _q(out, "fill")
    assert fill["choices"][0]["id"] == "kitchen" and fill["choices"][0]["recommended"]
    assert "싱크" in fill["choices"][0]["sub"]
    assert out["options"]["fill"]["choices"][0]["id"] == "kitchen"


def test_kitchen_line_combines_sink_cooktop_bay_base_and_upper_cabinets_with_the_fridge(svc, big):
    pid, wid, toward = big
    plan = svc.cab_plan(pid, wid, toward, {"apps": [FRIDGE], "fill": "kitchen", "at": "left"})
    base, wall = _presets(plan, "base"), _presets(plan, "wall")
    assert "bay_fridge" in base and "sink_800" in base and "bay_cooktop" in base, (plan["message"], base)
    assert any(p in ("base_drawer3", "base_door", "base_drawer2") for p in base), base
    assert base.count("tall_pantry") <= 1, base  # 키큰장만 늘어놓지 않는다
    # 일자 주방 작업 순서: 냉장고 → 싱크 → 인덕션 (작업 삼각형). 왼쪽 끝은 창이 막아 냉장고 칸이 오른쪽 끝으로 간다
    f, k, c = base.index("bay_fridge"), base.index("sink_800"), base.index("bay_cooktop")
    assert min(f, c) < k < max(f, c), base
    assert base[f - 1 if f > c else f + 1] == "tall_pantry", base  # 냉장고 칸 바로 옆은 같은 깊이 키큰장 (하부장 문이 140 mm 뒤로 안 들어가게)
    assert any("창" in line and "오른쪽" in line for line in plan["summary"]), plan["summary"]
    assert "wall_door" in wall and "bay_hood" in wall, wall
    cook = next(m for m in plan["rows"]["base"] if m.get("preset") == "bay_cooktop")
    hood = next(m for m in plan["rows"]["wall"] if m.get("preset") == "bay_hood")
    assert cook["s_mm"] <= hood["s_mm"] and hood["s_mm"] + 600 <= cook["s_mm"] + cook["outer_mm"]["w"] + 0.5  # 후드는 인덕션 바로 위
    assert all(m.get("base_mm") for m in plan["rows"]["wall"])  # 상부장 높이를 편집기까지 넘긴다
    assert plan["message"].endswith("짰어요.") and not plan.get("blocked")
    assert any("싱크" in line for line in plan["summary"]), plan["summary"]
    assert plan["spots"] and len(plan["spots"]) == len(plan["rows"]["base"]) + len(plan["rows"]["wall"])


def test_kitchen_line_fridge_bay_still_meets_the_install_spec(svc, big):
    # 규격은 우회하지 않는다: 저장한 냉장고 칸에서 냉장고 옆 간격·칸 폭 판정이 그대로 통과해야 한다
    pid, wid, toward = big
    plan = svc.cab_plan(pid, wid, toward, {"apps": [FRIDGE], "fill": "kitchen", "at": "left"})
    svc.confirm_run(pid, {"wall_id": plan["wall_id"], "absolute": True, "room": plan["room"],
                          "inward_xz": plan["inward_xz"], "rows": plan["rows"]})
    pl = svc.get_project(pid)["scene_state"]["placements"]
    fridge = next(y for y in pl if y.get("sku") == FRIDGE)
    r = svc.pose_check(pid, FRIDGE, fridge["center_xz"], fridge["yaw_rad"], placement_id=fridge["placement_id"])
    assert all(g.get("ok") is not False for g in r["gaps"].values()), r["gaps"]
    left = [c["code"] for c in r["placement_checks"] if c.get("status") not in ("ok", "fit", "na")]
    assert not {"cabinet_w", "front_l", "front_r"} & set(left), left
    kinds = {y["cab"]["kind"] for y in pl if y.get("cab")}
    assert {"sink", "cooktop_base", "wall"} <= kinds, kinds


@pytest.mark.parametrize("sku,bay", [("Z330MEEF11", "bay_fridge"), ("MLJ32ERS", "bay_oven"), ("DUE6BGE", "bay_dishwasher")])
def test_the_card_chips_add_an_appliance_bay_to_the_kitchen_line_within_the_install_spec(svc, big, sku, bay):
    # 카드의 '+ 김치냉장고·+ 오븐·+ 식기세척기'도 주방 한 줄 그대로 (예전 키큰장 채우기로 내려가지 않는다), 규격도 그대로
    pid, wid, toward = big
    plan = svc.cab_plan(pid, wid, toward, {"apps": [FRIDGE, sku], "fill": "kitchen", "at": "left"})
    base = _presets(plan, "base")
    assert "못 놓아" not in " ".join(plan["summary"]) and "sink_800" in base, (plan["summary"], base)
    assert base.count("bay_fridge") == (2 if bay == "bay_fridge" else 1) and bay in base, base
    if bay == "bay_dishwasher":  # 식기세척기는 싱크 바로 옆
        assert abs(base.index("bay_dishwasher") - base.index("sink_800")) == 1, base
    svc.confirm_run(pid, {"wall_id": plan["wall_id"], "absolute": True, "room": plan["room"],
                          "inward_xz": plan["inward_xz"], "rows": plan["rows"]})
    pl = svc.get_project(pid)["scene_state"]["placements"]
    for want in (FRIDGE, sku):
        y = next(y for y in pl if y.get("sku") == want)
        r = svc.pose_check(pid, want, y["center_xz"], y["yaw_rad"], placement_id=y["placement_id"])
        assert all(g.get("ok") is not False for g in r["gaps"].values()), (want, r["gaps"])
        left = [c["code"] for c in r["placement_checks"] if c.get("status") not in ("ok", "fit", "na")]
        assert not {"cabinet_w", "front_l", "front_r"} & set(left), (want, left)


def test_a_short_kitchen_wall_keeps_the_sink_and_leaves_the_cooktop_out_with_a_reason(svc, small):
    # 방 사이 벽이 나눈 바깥 벽의 주방 쪽 2.6 m에 냉장고 칸 + 싱크 + 조리대 + 인덕션을 다 넣을 수 없으면:
    # 고르지 않은 인덕션 칸만 빼고 까닭을 말한다 (고른 냉장고는 빼지 않는다)
    pid, _ = small
    room = svc.get_room(pid)
    long = max((w for w in room.walls if abs(w.start[1] - w.end[1]) < 0.05), key=lambda w: abs(w.end[0] - w.start[0]))
    inz = long.start[1] + (0.4 if long.start[1] < 1.8 else -0.4)
    plan = svc.cab_plan(pid, long.wall_id, [4.0, inz], {"apps": [FRIDGE], "fill": "kitchen", "at": "left"})
    assert all(s["xz"][0] > 2.6 for s in plan["spots"]), plan["spots"]  # 누른 주방 구간에만
    base = _presets(plan, "base")
    assert "bay_fridge" in base and "sink_800" in base and "bay_cooktop" not in base, (plan["message"], base)
    assert "인덕션" in " ".join(plan["summary"]), plan["summary"]
    assert plan["rows"]["wall"], "하부장 위에 상부장"


def test_kitchen_line_without_appliances_still_has_sink_cooktop_bay_and_hood(svc, small):
    pid, wid = small
    plan = svc.cab_plan(pid, wid, KITCHEN_SIDE, {"apps": [], "fill": "kitchen"})
    base, wall = _presets(plan, "base"), _presets(plan, "wall")
    assert "sink_800" in base and "bay_cooktop" in base and "bay_hood" in wall, (plan["message"], base, wall)
    assert "tall_pantry" not in base


def test_take_out_upper_cabinets_keeps_the_kitchen_line(svc, small):
    pid, wid = small
    h = _hash(svc, pid, "wall", wid)
    out = svc.assist(pid, f"#{h} 가구장 넣어 줘", aim_at={h: KITCHEN_SIDE})
    cab = {**out["cab"], "answers": {"apps": [], "fill": "kitchen", "finish": None, "at": "left"}}
    edit = svc.assist(pid, "상부장은 빼 줘", cab=cab)
    assert edit["step"] == "edit" and edit["answers"]["fill"] == "kitchen" and edit["answers"]["uppers"] is False
    plan = svc.cab_plan(pid, wid, KITCHEN_SIDE, edit["answers"])
    assert "sink_800" in _presets(plan, "base")
    assert "wall_door" not in _presets(plan, "wall")  # 인덕션 위 후드장은 남는다
    assert "상부장" not in plan["message"], plan["message"]  # 후드장만 남았는데 '상부장 1칸'이라 하지 않는다
    back = svc.assist(pid, "상부장 다시 달아 줘", cab={**cab, "answers": edit["answers"]})
    assert back["answers"]["fill"] == "kitchen" and back["answers"]["uppers"] is True


def test_kitchen_words_without_a_zone_still_recommend_the_kitchen_line(svc):
    pid = svc.create_project_from_usdz(APT)["project_id"]
    svc.set_objects_hidden(pid, True)
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    h = _hash(svc, pid, "wall", "w1")
    out = svc.assist(pid, f"#{h} 주방 벽에 가구장 넣어 줘")
    assert out["action"] == "cabinet"
    assert _q(out, "fill")["choices"][0]["id"] == "kitchen" and _q(out, "fill")["choices"][0]["recommended"]


@pytest.mark.parametrize("text,fill", [
    ("싱크대랑 상부장 하부장 조합해서 짜 줘", "kitchen"),
    ("조리대 있는 주방 가구로 짜 줘", "kitchen"),
    ("하부장이랑 상부장으로 짜 줘", "base_wall"),
    ("상부장은 빼 줘", "base"),
    ("키큰장으로 채워 줘", "tall"),
])
def test_cabinet_words_pick_the_fill(text, fill):
    assert read_cab(text)["fill"] == fill
