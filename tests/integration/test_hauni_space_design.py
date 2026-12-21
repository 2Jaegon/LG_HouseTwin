"""하우니로 공간 꾸미기 (지예 12-22).

"#벽 해당 벽을 포함해서 주방 꾸미고 싶어. 현재 배치되어 있는 오브젝트는 제거하고 모두 너의 추천대로 배치해줘"
- 그 벽 하나의 맞춤장 질문(예전 길)이나 '벽 지우기'로 읽지 않고 주방 꾸미기로 받는다 (AI가 cabinet·remove로 읽어도)
- 누른 벽을 주방 벽으로 쓴다. 그 앞에 놓인 가전·가구를 모두 치우고, 스타일에 맞춘 장·마감을 깐다
- '추천대로'면 가전 칸에 추천 가전까지 넣고, 아니면 가전 칸을 비워 두고 칸마다 넣을 가전을 고르게 한다
- 치우기와 꾸미기를 되돌리기 한 번에 되돌린다. 못 꾸미면 아무것도 바꾸지 않는다
"""
import math

import pytest

from core import config
from core.ai_target import TargetEdit
from core.service import Service

USDZ = (config.ROOT / "data" / "samples" / "synthetic_room.usdz").read_bytes()
SENT = "#{h} 해당 벽을 포함해서 주방 꾸미고 싶어. 현재 배치되어 있는 오브젝트는 제거하고 모두 너의 추천대로 배치해줘"


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    return Service(storage=tmp_path)


@pytest.fixture()
def house(svc):
    """5.2 × 3.6 m 방: 벽 w3(z 3.6) 앞에 소파, 가운데 식탁, 지예처럼 냉장고 하나를 놓아 둔 집"""
    pid = svc.create_project_from_usdz(USDZ)["project_id"]
    fridge = svc.place_at(pid, "G646GBB341", [4.4, 3.2], math.pi)["placement"]["placement_id"]
    return pid, fridge


def _hash(svc, pid, kind, id_):
    return next(e["hash"] for e in svc.elements(pid) if (e["kind"], e["id"]) == (kind, id_))


@pytest.mark.parametrize("ai", [None, "cabinet", "remove"])
def test_kitchen_sentence_on_a_wall_becomes_space_design(svc, house, ai):
    # 운영(Gemini)은 이 말을 cabinet으로 읽어 그 벽 맞춤장 질문을 냈고, 규칙은 '제거'를 보고 벽을 지우려 했다
    pid, _ = house
    if ai:
        svc.target_reader = lambda text, targets: (TargetEdit(action=ai), "gemini")
    h = _hash(svc, pid, "wall", "w3")
    before = svc.get_project(pid)["version"]
    out = svc.assist(pid, SENT.format(h=h), aim_at={h: [2.6, 3.3]})
    assert out["type"] == "space_design", out
    assert out["intent"]["space"] == "kitchen" and out["intent"]["wall_id"] == "w3"
    assert out["intent"]["clear"] is True and out["intent"]["fill"] is True
    assert out["step"] == "build" and out["style"]["id"]  # '추천대로': 스타일도 묻지 않는다
    assert svc.get_project(pid)["version"] == before  # 묻기만: 아직 아무것도 바꾸지 않는다


def test_kitchen_on_a_wall_without_style_asks_style_as_choices(svc, house):
    pid, _ = house
    h = _hash(svc, pid, "wall", "w3")
    out = svc.assist(pid, f"#{h} 이 벽으로 주방 꾸며 줘", aim_at={h: [2.6, 3.3]})
    assert out["type"] == "space_design" and out["step"] == "style"
    assert out["intent"]["fill"] is False and out["intent"]["clear"] is False
    styles = out["styles"]
    assert 3 <= len(styles) <= 4 and sum(1 for s in styles if s["recommended"]) == 1
    assert all(len(s["palette"]) >= 3 and s["label"] for s in styles)


def test_named_style_skips_the_style_question(svc, house):
    pid, _ = house
    h = _hash(svc, pid, "wall", "w3")
    out = svc.assist(pid, f"#{h} 화이트 톤으로 주방 꾸며 줘", aim_at={h: [2.6, 3.3]})
    assert out["step"] == "build" and out["style"]["id"] == "white"


def test_space_design_clears_the_kitchen_wall_and_fills_it_on_that_wall(svc, house):
    pid, fridge = house
    out = svc.space_design(pid, {"space": "kitchen", "wall_id": "w3", "style": "modern", "clear": True, "fill": True})
    assert out["ok"] is True, out
    ss = svc.get_project(pid)["scene_state"]
    # 놓아 둔 냉장고·벽 앞 소파는 치웠다
    assert fridge not in {x["placement_id"] for x in ss["placements"]}
    assert "o2" in (ss.get("hidden_objects") or [])
    assert {c["id"] for c in out["cleared"]} >= {fridge, "o2"}
    # 누른 벽에 주방을 짰다
    runs = ss.get("cab_runs") or []
    assert runs and all(r["wall_id"] == "w3" for r in runs)
    apps = [x for x in ss["placements"] if x.get("in_cab")]
    assert {x["sku"] for x in apps} >= {"G646GBB341"}  # '추천대로': 가전 칸에 추천 가전까지
    assert out["bays"] and all(b["sku"] for b in out["bays"])
    assert all(b["verdict"] in ("fit", "conditional", "no_fit", "unknown") for b in out["bays"])  # 넣은 칸은 판정까지
    assert out["style"]["id"] == "modern" and out["summary"]
    # 커서가 누를 자리는 장 앞면 가운데 (장 몸 가운데를 가리키면 위에서 본 시점에선 상판·옆 장에 가려졌다)
    by_id = {x["placement_id"]: x for x in ss["placements"]}
    for m in out["modules"]:
        x = by_id[m["id"]]
        f = (math.cos(x["yaw_rad"]), math.sin(x["yaw_rad"]))
        ahead = (m["xz"][0] - x["center_xz"][0]) * f[0] + (m["xz"][1] - x["center_xz"][1]) * f[1]
        assert abs(ahead - (x["size_m"][2] / 2 - 0.03)) < 1e-3, (m, x["size_m"])
        assert abs(m["front"][0] - f[0]) < 1e-3 and abs(m["front"][1] - f[1]) < 1e-3  # 시점을 장 앞쪽에서 잡게


def test_space_design_without_fill_leaves_appliance_bays_empty_with_choices(svc, house):
    pid, _ = house
    out = svc.space_design(pid, {"space": "kitchen", "wall_id": "w3", "style": "natural", "clear": True, "fill": False})
    assert out["ok"] is True, out
    ss = svc.get_project(pid)["scene_state"]
    assert not [x for x in ss["placements"] if x.get("in_cab")]  # 가전은 안 넣었다
    bays = out["bays"]
    assert bays and all(b["sku"] is None for b in bays)
    fr = next(b for b in bays if b["slot"] == "refrigerator")
    assert fr["options"] and sum(1 for o in fr["options"] if o["recommended"]) == 1
    cab = next(x for x in ss["placements"] if x["placement_id"] == fr["id"])
    assert cab.get("cab") and cab["cab"]["kind"] == "fridge"
    # 칸에서 고른 가전을 넣으면 그 칸에 들어간다 (있던 API 그대로)
    svc.set_cabinet_appliance(pid, fr["id"], fr["options"][0]["sku"], resize=True)
    ss = svc.get_project(pid)["scene_state"]
    assert any(x.get("in_cab") == fr["id"] for x in ss["placements"])


def test_one_undo_brings_back_everything_cleared_and_built(svc, house):
    pid, fridge = house
    svc.space_design(pid, {"space": "kitchen", "wall_id": "w3", "style": "modern", "clear": True, "fill": True})
    svc.assembly_undo(pid)
    ss = svc.get_project(pid)["scene_state"]
    assert [x["placement_id"] for x in ss["placements"]] == [fridge]
    assert "o2" not in (ss.get("hidden_objects") or [])
    assert not ss.get("cab_runs")


def test_space_design_that_cannot_fit_changes_nothing(svc, house):
    pid, fridge = house
    before = svc.get_project(pid)
    out = svc.space_design(pid, {"space": "kitchen", "wall_id": "w3", "style": "modern", "clear": False, "fill": True})
    if out["ok"]:
        pytest.skip("치우지 않아도 들어가는 집")
    assert out["reasons"]
    after = svc.get_project(pid)
    assert after["scene_state"]["placements"] == before["scene_state"]["placements"]
    assert (after["scene_state"].get("hidden_objects") or []) == (before["scene_state"].get("hidden_objects") or [])
    assert not after["scene_state"].get("cab_runs")


def test_space_design_api(svc, house, monkeypatch):
    from fastapi.testclient import TestClient

    from api import main
    pid, fridge = house
    main.app.dependency_overrides[main.get_service] = lambda: svc
    try:
        c = TestClient(main.app)
        r = c.post(f"/api/projects/{pid}/space-design", json={"wall_id": "w3", "style": "modern", "clear": True, "fill": False})
        assert r.status_code == 200, r.text
        assert r.json()["ok"] and all(b["sku"] is None for b in r.json()["bays"])
        assert c.post(f"/api/projects/{pid}/space-design", json={"wall_id": "w3", "style": "x" * 31}).status_code == 422
    finally:
        main.app.dependency_overrides.clear()


def test_clearing_takes_cabinets_on_that_wall_with_their_appliances_and_other_kitchen_appliances(svc, house):
    # 지예 집처럼 그 벽에 이미 냉장고 장(장 안 냉장고)이 있고, 주방 다른 곳에 김치냉장고가 서 있으면 모두 치운다.
    # 장을 뺄 때 장 안 가전이 원래 자리로 되돌아가 남지 않게 한다 (영역 없는 집은 집 안 주방 가전 전부)
    pid, fridge = house
    cab = svc.add_cabinet(pid, "fridge", sku="G646GBB341", center_xz=[1.0, 3.2], yaw_rad=math.pi)["placement"]["placement_id"]
    kimchi = svc.place_at(pid, "Z330MEEF11", [4.7, 0.6], 0.0)["placement"]["placement_id"]
    table = "o3"  # 방 가운데 식탁: 주방 벽 앞이 아니라 치울 목록에 없다 (식탁 자리는 설계안 식사 공간이 따로 정한다)
    before = svc.get_project(pid)["scene_state"]
    out = svc.space_design(pid, {"space": "kitchen", "wall_id": "w3", "style": "modern", "clear": True, "fill": False})
    assert out["ok"] is True, out
    gone = {c["id"] for c in out["cleared"]}
    assert {fridge, cab, kimchi} <= gone
    ss = svc.get_project(pid)["scene_state"]
    old = {x["placement_id"] for x in before["placements"]}
    assert not old & {x["placement_id"] for x in ss["placements"]}  # 예전 장·장 안 가전·가전 하나도 안 남음
    assert not [x for x in ss["placements"] if x.get("sku") in ("G646GBB341", "Z330MEEF11")]  # fill=False: 가전 없음
    assert table not in gone
    svc.assembly_undo(pid)
    back = svc.get_project(pid)["scene_state"]
    assert sorted(x["placement_id"] for x in back["placements"]) == sorted(old)
    assert next(x for x in back["placements"] if x["sku"] == "G646GBB341" and x.get("in_cab"))["in_cab"] == cab


def test_kitchen_sentence_routes_to_space_design_even_with_a_cabinet_talk_open(svc, house):
    # 예전 길(그 벽 맞춤장 질문)이 열린 채로 같은 말을 해도 공간 꾸미기로 받는다
    pid, _ = house
    h = _hash(svc, pid, "wall", "w3")
    svc.target_reader = lambda text, targets: (TargetEdit(action="cabinet"), "gemini")
    first = svc.assist(pid, f"#{h} 이 벽에 맞춤장 짜 줘", aim_at={h: [2.6, 3.3]})
    cab = {"wall_id": "w3", "toward_xz": [2.6, 3.3], "answers": {}} if first.get("type") != "space_design" else None
    out = svc.assist(pid, SENT.format(h=h), aim_at={h: [2.6, 3.3]}, cab=cab)
    assert out["type"] == "space_design", out


def test_with_a_kitchen_zone_only_things_in_that_zone_are_cleared(svc, house):
    pid, fridge = house
    svc.create_zone(pid, "kitchen", [[0, 1.2], [5.2, 1.2], [5.2, 3.6], [0, 3.6]], name="주방")
    kimchi = svc.place_at(pid, "Z330MEEF11", [4.7, 0.6], 0.0)["placement"]["placement_id"]  # 주방 영역 밖
    out = svc.space_design(pid, {"space": "kitchen", "wall_id": "w3", "style": "modern", "clear": True, "fill": False})
    assert out["ok"] is True, out
    gone = {c["id"] for c in out["cleared"]}
    assert fridge in gone and kimchi not in gone
    assert kimchi in {x["placement_id"] for x in svc.get_project(pid)["scene_state"]["placements"]}


def test_every_module_says_which_hand_builds_it_and_the_rule_it_follows(svc, house):
    # 지예 12-22: 하우니가 설계 지식을 근거로 움직이는 걸 보여 달라. 근거 숫자는 코드가 잰다 (싱크 4.68, 인덕션 3.28, 냉장고 2.0)
    pid, _ = house
    out = svc.space_design(pid, {"space": "kitchen", "wall_id": "w3", "style": "modern", "clear": True, "fill": False})
    by_id = {x["placement_id"]: x for x in svc.get_project(pid)["scene_state"]["placements"]}
    for m in out["modules"]:
        cab = by_id[m["id"]]["cab"]
        assert m["lane"] == ("upper" if cab["run"]["tier"] == "wall" else "base"), m
        assert m["why"], m
    why = {by_id[m["id"]]["cab"]["kind"]: m["why"] for m in out["modules"]}
    assert "인덕션 1.4 m" in why["sink"]                                   # 작업 삼각형 한 변
    assert "600 mm" in why["cooktop_base"] and "600 이상" in why["cooktop_base"]  # 싱크와 사이 손질 작업대 1.4 - 0.4 - 0.4
    assert "50 mm" in why["filler"] and "벽" in why["filler"]
    assert "인덕션 바로 위" in why["hood_cab"]
    assert "줄 끝" in why["fridge"]
    assert "1,450 mm" in why["wall"]
    # 설계 규칙으로 자리를 정한 장(싱크·인덕션·냉장고 칸·후드장·틈막이판)은 커서가 따로 하나씩 세운다. 수납장은 묶여도 된다
    # 빈 냉장고 칸은 가운데를 누르면 칸 너머 벽이 눌린다: 위 수납장(문 달린 400 mm) 가운데를 누른다
    fr = next(m for m in out["modules"] if by_id[m["id"]]["cab"]["kind"] == "fridge")
    assert abs(fr["y"] - (by_id[fr["id"]]["size_m"][1] - 0.2)) < 1e-3, fr
    key = {by_id[m["id"]]["cab"]["kind"]: m["key"] for m in out["modules"]}
    assert key == {"sink": True, "cooktop_base": True, "fridge": True, "hood_cab": True, "filler": True, "base": False, "wall": False}
    assert all(c["why"] for c in out["cleared"])
    basis = {b["id"]: b for b in out["basis"]}
    assert basis["prep"]["value"] == "600 mm" and basis["prep"]["ok"]
    assert basis["triangle"]["value"] == "냉장고–싱크 2.7 m · 싱크–인덕션 1.4 m · 인덕션–냉장고 1.3 m" and basis["triangle"]["ok"]
    assert basis["tall_end"]["ok"] and basis["upper_window"]["ok"]


def test_work_triangle_on_the_card_is_the_one_the_design_engine_scored(svc, house):
    # 카드의 작업 삼각형은 설계안을 고른 점수(layout_score)가 잰 그 세 변이다. 따로 다시 재면 카드와 고른 까닭이 어긋날 수 있다
    pid, _ = house
    got = {}
    orig = svc.design_request

    def spy(p, req):
        got["d"] = orig(p, req)
        return got["d"]

    svc.design_request = spy
    out = svc.space_design(pid, {"space": "kitchen", "wall_id": "w3", "style": "modern", "clear": True, "fill": False})
    k = next(x for pl in got["d"]["plans"] if pl["plan_id"] == out["plan_id"] for x in pl["parts"] if x["space"] == "kitchen")
    legs = k["triangle"]["legs_mm"]
    tri = next(b for b in out["basis"] if b["id"] == "triangle")
    assert tri["value"] == f"냉장고–싱크 {legs[0] / 1000:.1f} m · 싱크–인덕션 {legs[1] / 1000:.1f} m · 인덕션–냉장고 {legs[2] / 1000:.1f} m"
