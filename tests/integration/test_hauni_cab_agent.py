"""하우니 포인터로 고른 벽에 맞춤장 짜기 (지예 12-21).

- 주방과 침실이 같이 쓰는 벽을 주방 쪽에서 누르면 주방 쪽에 짠다 (예전엔 침실 붙박이장이 나왔다).
- '냉장고를 포함한'처럼 말한 조건이 장에 들어간다. 정할 것은 하나씩 묻고(선택지·추천), 답으로 장을 계산한다.
- 만든 뒤에도 '상부장 빼 줘'·'화이트로'·'저장해 줘'처럼 이어서 고친다.
"""
import pytest

from core import config
from core.service import Service

USDZ = (config.ROOT / "data" / "samples" / "synthetic_room.usdz").read_bytes()
KITCHEN_SIDE, BED_SIDE = [2.9, 1.8], [2.3, 1.8]


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    return Service(storage=tmp_path)


@pytest.fixture()
def house(svc):
    """5.2 × 3.6 m 방 가운데(x 2.6)에 벽을 세워 왼쪽 침실, 오른쪽 주방"""
    pid = svc.create_project_from_usdz(USDZ)["project_id"]
    svc.set_objects_hidden(pid, True)
    wid = svc.add_wall(pid, [2.6, 0.05], [2.6, 3.55])["wall_id"]
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    svc.create_zone(pid, "bedroom", [[0.05, 0.05], [2.55, 0.05], [2.55, 3.55], [0.05, 3.55]], name="침실 2")
    svc.create_zone(pid, "kitchen", [[2.65, 0.05], [5.15, 0.05], [5.15, 3.55], [2.65, 3.55]])
    return pid, wid


def _hash(svc, pid, kind, id_):
    return next(e["hash"] for e in svc.elements(pid) if (e["kind"], e["id"]) == (kind, id_))


def _q(out, key):
    return next((q for q in out["questions"] if q["key"] == key), None)


def test_run_set_takes_the_clicked_side(svc, house):
    pid, wid = house
    assert svc.run_set(pid, wid)["room"] == "bedroom"  # 누른 쪽을 모르면 예전 그대로
    kit = svc.run_set(pid, wid, toward=KITCHEN_SIDE)
    assert kit["room"] == "kitchen" and kit["rows"] == {"base": [], "wall": []}
    assert kit["inward_xz"][0] > 2.6  # 주방은 세트가 없어도 장 정면은 누른 쪽


def test_pointer_on_the_kitchen_side_with_fridge_words_asks_then_plans_on_the_kitchen_side(svc, house):
    pid, wid = house
    h = _hash(svc, pid, "wall", wid)
    out = svc.assist(pid, f"#{h} 냉장고를 포함한 맞춤장 설계해 줘", aim_at={h: KITCHEN_SIDE})
    assert out["type"] == "agent" and out["action"] == "cabinet"
    cab = out["cab"]
    assert cab["wall_id"] == wid and cab["room"] == "kitchen" and cab["zone"]["purpose"] == "kitchen"
    assert cab["toward_xz"][0] > 2.6 and cab["said"]["apps"] == ["refrigerator"]
    assert _q(out, "side") is None  # 누른 쪽을 알면 묻지 않는다
    model = _q(out, "model:refrigerator")
    assert model and model["choices"] and all(c["sku"] for c in model["choices"])
    assert sum(c["recommended"] for c in model["choices"]) == 1
    fill = _q(out, "fill")
    assert [c["id"] for c in fill["choices"]][:4] == ["kitchen", "tall", "base_wall", "base"]  # 주방은 싱크가 든 주방 한 줄이 먼저
    assert _q(out, "finish")["choices"][0]["hex"]
    assert svc.get_project(pid)["scene_state"]["placements"] == []  # 묻는 동안 집은 그대로

    sku = model["choices"][0]["sku"]
    plan = svc.cab_plan(pid, wid, cab["toward_xz"], {"apps": [sku], "fill": "tall", "finish": "lightoak"})
    base = plan["rows"]["base"]
    assert base[0]["preset"] == "bay_fridge" and base[0]["app"] == {"sku": sku}
    assert all(m["finish"] == {"front": "lightoak"} for m in base)
    assert any(m["preset"] == "tall_pantry" for m in base[1:])
    assert plan["room"] == "kitchen" and plan["inward_xz"][0] > 2.6
    assert not any(m["preset"].startswith("wardrobe") for m in base)
    rep = svc.preview_run(pid, {"wall_id": wid, "absolute": True, "room": plan["room"], "inward_xz": plan["inward_xz"], "rows": plan["rows"]})
    cabs = [x for x in rep["scene_state"]["placements"] if x.get("cab")]
    assert cabs and all(x["center_xz"][0] > 2.6 for x in cabs)  # 장이 모두 주방 쪽
    assert plan["summary"] and any("냉장고" in line for line in plan["summary"])
    assert plan["message"].endswith("칸으로 짰어요.")
    assert svc.get_project(pid)["scene_state"]["placements"] == []  # 계산만 한다. 저장은 화면에서


def test_without_a_side_the_space_named_in_words_wins_and_otherwise_it_asks(svc, house):
    pid, wid = house
    h = _hash(svc, pid, "wall", wid)
    out = svc.assist(pid, f"#{h} 주방 쪽에 냉장고장 짜 줘")
    assert out["cab"]["room"] == "kitchen" and _q(out, "side") is None
    out = svc.assist(pid, f"#{h} 맞춤장 설계해 줘")
    side = _q(out, "side")
    assert side and {c["purpose"] for c in side["choices"]} == {"kitchen", "bedroom"}
    assert all(c["toward_xz"] for c in side["choices"])


def test_base_fill_puts_upper_cabinets_over_the_base_row(svc, house):
    pid, wid = house
    out = svc.assist(pid, f"#{_hash(svc, pid, 'wall', wid)} 냉장고 넣은 맞춤장 짜 줘", aim_at={_hash(svc, pid, 'wall', wid): KITCHEN_SIDE})
    sku = _q(out, "model:refrigerator")["choices"][0]["sku"]
    plan = svc.cab_plan(pid, wid, out["cab"]["toward_xz"], {"apps": [sku], "fill": "base_wall"})
    base = [m for m in plan["rows"]["base"] if m["preset"] != "bay_fridge"]
    assert base and plan["rows"]["wall"]
    assert {m["s_mm"] for m in plan["rows"]["wall"]} <= {m["s_mm"] for m in base}
    assert any(line.startswith("하부장 ") for line in plan["summary"]) and any(line.startswith("상부장 ") for line in plan["summary"])
    right = svc.cab_plan(pid, wid, out["cab"]["toward_xz"], {"apps": [sku], "fill": "base_wall", "at": "right"})
    fr = next(m for m in right["rows"]["base"] if m["preset"] == "bay_fridge")
    assert fr["s_mm"] > max(m["s_mm"] for m in right["rows"]["base"] if m["preset"] != "bay_fridge")


def test_follow_up_words_change_the_answers_and_save_is_a_step(svc, house):
    pid, wid = house
    h = _hash(svc, pid, "wall", wid)
    out = svc.assist(pid, f"#{h} 냉장고를 포함한 맞춤장 설계해 줘", aim_at={h: KITCHEN_SIDE})
    sku = _q(out, "model:refrigerator")["choices"][0]["sku"]
    cab = {**out["cab"], "answers": {"apps": [sku], "fill": "base_wall", "finish": "warmwhite_matte", "at": "left"}}
    edit = svc.assist(pid, "상부장은 빼 줘", cab=cab)
    assert edit["type"] == "agent" and edit["step"] == "edit" and edit["answers"]["fill"] == "base"
    assert edit["answers"]["apps"] == [sku]
    edit = svc.assist(pid, "문 색은 우드로 바꿔 줘", cab=cab)
    assert edit["answers"]["finish"] == "lightoak" and "문 색을 바꿨어요" in edit["message"]
    edit = svc.assist(pid, "냉장고를 오른쪽 끝으로", cab=cab)
    assert edit["answers"]["at"] == "right"
    other = svc.assist(pid, "다른 냉장고로 보여 줘", cab=cab)
    assert other["step"] == "ask" and other["questions"][0]["key"] == "model:refrigerator"
    assert svc.assist(pid, "좋아요 이대로 저장해 줘", cab=cab)["step"] == "save"
    # 맞춤장과 상관없는 말은 예전 길로 (대화가 맞춤장에 갇히지 않게)
    assert svc.assist(pid, "안녕", cab=cab).get("step") is None


def test_a_wall_meeting_the_outer_wall_in_a_t_keeps_cabinets_off_the_cross_wall(svc, house):
    # 주방·방 사이 벽은 바깥벽과 T자로 만난다. 끝점이 옆 벽 가운데선 위라 예전엔 끝 장이 바깥벽을 뚫었다 (붙박이장도 같은 일)
    pid, wid = house
    info = svc._wall_info(svc.get_room(pid), wid, svc.get_project(pid))
    assert info["inset_start_m"] >= 0.05 and info["inset_end_m"] >= 0.05  # 바깥벽 두께 반 + 여유
    h = _hash(svc, pid, "wall", wid)
    out = svc.assist(pid, f"#{h} 냉장고를 포함한 맞춤장 설계해 줘", aim_at={h: KITCHEN_SIDE})
    sku = _q(out, "model:refrigerator")["choices"][0]["sku"]
    for at in ("left", "right"):
        plan = svc.cab_plan(pid, wid, out["cab"]["toward_xz"], {"apps": [sku], "fill": "tall", "at": at})
        assert not any("뚫고" in line for line in plan["summary"]), plan["summary"]
    assert svc.run_set(pid, wid)["reason"] is None  # 침실 쪽 붙박이장도 끝 칸을 빼지 않는다


def test_fridge_bay_at_a_wall_end_gets_a_filler_so_its_door_opens(svc, house):
    # 냉장고 칸을 벽 끝에 바짝 붙이면 문이 110° 열리다 옆 벽에 걸려 '불가'였다 (bay.py door_l·door_r).
    # 걸리는 만큼 벽 쪽에 틈막이판을 넣는다. 예전엔 빈 틈으로 띄워 냉장고 옆면이 드러나고 장이 벽과 어긋나 보였다 (지예 12-22 캡처)
    pid, wid = house
    h = _hash(svc, pid, "wall", wid)
    out = svc.assist(pid, f"#{h} 냉장고를 포함한 맞춤장 설계해 줘", aim_at={h: KITCHEN_SIDE})
    sku = _q(out, "model:refrigerator")["choices"][0]["sku"]
    for at in ("left", "right"):
        plan = svc.cab_plan(pid, wid, out["cab"]["toward_xz"], {"apps": [sku], "fill": "tall", "at": at})
        fr = next(m for m in plan["rows"]["base"] if m.get("app"))
        rep = svc.preview_run(pid, {"wall_id": wid, "absolute": True, "room": plan["room"], "inward_xz": plan["inward_xz"], "rows": plan["rows"]})
        bay = next(m for m in rep["modules"] if (m.get("app") or {}).get("sku") == sku)
        doors = [i for g in (bay.get("bay") or {}).get("groups", []) for i in g["items"] if i["code"] in ("door_l", "door_r")]
        assert doors and all(i["verdict"] == "fit" for i in doors), (at, [(i["code"], i["verdict"], i["note"]) for i in doors])
        side = "l" if at == "left" else "r"
        assert (fr.get("parts") or {}).get(f"filler_{side}", 0) > 0, fr
        assert any("틈막이판" in line for line in plan["summary"]), plan["summary"]
        ends = [m for m in rep["modules"] if m.get("tier", "base") == "base"]
        lo, hi = min(m["s0"] for m in ends), max(m["s1"] for m in ends)
        # 벽 끝에 빈 틈이 없다: 가전 칸(틈막이판 포함)이 그 끝에 붙는다
        assert (bay["s0"] == lo == 0) if at == "left" else (bay["s1"] == hi == rep["wall"]["length_mm"]), (bay["s0"], bay["s1"], rep["wall"]["length_mm"])


def test_other_model_when_only_one_fits_says_so_instead_of_an_empty_question(svc, house, monkeypatch):
    # 벽에 들어가는 냉장고가 하나뿐이면 '다른 냉장고'는 빈 질문이 아니라 말로 알리고, 카드에도 그 칩을 안 띄운다
    pid, wid = house
    h = _hash(svc, pid, "wall", wid)
    out = svc.assist(pid, f"#{h} 냉장고를 포함한 맞춤장 설계해 줘", aim_at={h: KITCHEN_SIDE})
    only = _q(out, "model:refrigerator")["choices"][:1]
    monkeypatch.setattr(svc, "_cab_models", lambda cat, sp, *a, **k: [dict(m) for m in only] if cat == "refrigerator" else [])
    sku = only[0]["sku"]
    cab = {**out["cab"], "answers": {"apps": [sku], "fill": "tall", "finish": None, "at": "left"}}
    other = svc.assist(pid, "다른 냉장고로 보여 줘", cab=cab)
    assert other["type"] == "message" and "다른 냉장고 모델이 없어요" in other["message"]
    plan = svc.cab_plan(pid, wid, cab["toward_xz"], cab["answers"])
    assert plan["apps_info"] == [{"sku": sku, "category": "refrigerator", "label": "냉장고", "more_models": False}]


HARD = {"overlaps_object", "overlaps_placement", "hits_wall", "outside_room", "door_blocked"}


def _hard(svc, pid, wid, plan):
    rep = svc.preview_run(pid, {"wall_id": wid, "absolute": True, "room": plan["room"], "inward_xz": plan["inward_xz"], "rows": plan["rows"]})
    return [i for i in rep["issues"] if i["level"] == "no" and i["code"] in HARD]


def test_cabinets_go_around_furniture_in_front_of_the_wall_instead_of_through_it(svc, house):
    # 스캔한 소파가 벽 앞에 있으면 예전엔 냉장고 칸을 그 위에 짜고 '안 됨'인 채로 저장했다 (지예 12-22)
    pid, wid = house
    svc.set_objects_hidden(pid, False, ["o2"])  # 주방 쪽 벽 앞에 걸친 소파
    h = _hash(svc, pid, "wall", wid)
    out = svc.assist(pid, f"#{h} 냉장고를 포함한 맞춤장 설계해 줘", aim_at={h: KITCHEN_SIDE})
    sku = _q(out, "model:refrigerator")["choices"][0]["sku"]
    for at in ("left", "right"):
        plan = svc.cab_plan(pid, wid, out["cab"]["toward_xz"], {"apps": [sku], "fill": "tall", "at": at})
        assert any(m.get("app") for m in plan["rows"]["base"]), (at, plan["message"])
        assert _hard(svc, pid, wid, plan) == [], at
        assert [b["id"] for b in plan["blockers"]] == ["o2"]  # 치우면 더 넓게 짤 수 있는 가구 (칩)


def test_when_nothing_fits_the_bay_is_not_planned_and_hauni_says_why(svc, house):
    pid, wid = house
    svc.place_at(pid, "decor:tallcab", [2.95, 1.8], 0.0, snap=False, size_m=[3.3, 2.0, 0.6])  # 벽 앞을 거의 다 막은 긴 장
    h = _hash(svc, pid, "wall", wid)
    out = svc.assist(pid, f"#{h} 냉장고를 포함한 맞춤장 설계해 줘", aim_at={h: KITCHEN_SIDE})
    q = next((q for q in out.get("questions", []) if q["key"].startswith("model:")), None)
    sku = q["choices"][0]["sku"] if q else "G646GBB341"
    plan = svc.cab_plan(pid, wid, out["cab"]["toward_xz"], {"apps": [sku], "fill": "tall", "at": "left"})
    assert not plan["rows"]["base"] and not plan["rows"]["wall"]
    assert "냉장고 칸을 둘 자리가 없어요" in plan["message"], plan["message"]


def test_an_outer_wall_clicked_from_outside_plans_on_the_inside(svc, house):
    # 위에서 보다 바깥벽 바깥 면을 누르면 예전엔 방 밖에 짜서 '방 밖'인 채로 저장했다
    from recommender.pose import inside_room
    pid, _ = house
    room = svc.get_room(pid)
    w = max(room.walls, key=lambda x: abs(x.end[0] - x.start[0]))  # 긴 바깥벽 하나
    (x0, z0), (x1, z1) = w.start, w.end
    mid = [(x0 + x1) / 2, (z0 + z1) / 2]
    for sg in (1, -1):
        tw = [mid[0] + sg * 0.0, mid[1] + sg * 0.4]
        plan = svc.cab_plan(pid, w.wall_id, tw, {"apps": [], "fill": "tall", "at": "left"})
        assert inside_room(room, tuple(plan["inward_xz"])), (sg, plan["inward_xz"])
        assert _hard(svc, pid, w.wall_id, plan) == [], sg


def test_a_bay_that_cannot_go_anywhere_on_the_wall_is_not_planned(svc, house):
    # 천장이 냉장고 칸보다 낮으면 어디로 옮겨도 안 된다: '짰어요'라고 하지 않고 까닭을 말한다
    pid, wid = house
    p = svc.get_project(pid)
    p["scene_state"]["kitchen"] = {"ceiling_mm": 1700}
    svc._save_project(p)
    plan = svc.cab_plan(pid, wid, KITCHEN_SIDE, {"apps": ["G646GBB341"], "fill": "tall", "at": "left"})
    assert not plan["rows"]["base"], plan["summary"]
    assert "천장" in plan["message"], plan["message"]


def test_plan_tells_where_each_cabinet_goes_so_the_cursor_can_place_them_one_by_one(svc, house):
    # 하우니 커서가 장을 하나씩 놓는 자리: 장 줄 순서대로 3D 가운데 (방 안)
    from recommender.pose import inside_room
    pid, wid = house
    plan = svc.cab_plan(pid, wid, KITCHEN_SIDE, {"apps": ["G646GBB341"], "fill": "base_wall", "at": "left"})
    room = svc.get_room(pid)
    rows = [(t, r) for t in ("base", "wall") for r in plan["rows"][t]]
    assert len(plan["spots"]) == len(rows) > 2
    for (t, r), s in zip(rows, plan["spots"]):
        assert s["tier"] == t and s["label"]
        assert inside_room(room, tuple(s["xz"])), s
        assert s["y"] > (1.0 if t == "wall" else 0)
    assert plan["spots"][0]["label"].startswith("냉장고")


def test_when_every_cabinet_is_dropped_hauni_says_there_is_no_room_instead_of_an_empty_plan(svc, house):
    # 가전 없이 장만 짜는데 장이 모두 '안 됨'으로 빠지면 '…에 로 짰어요' 같은 빈 안 대신 자리가 없다고 말한다
    pid, wid = house
    p = svc.get_project(pid)
    p["scene_state"]["kitchen"] = {"ceiling_mm": 1700}
    svc._save_project(p)
    plan = svc.cab_plan(pid, wid, KITCHEN_SIDE, {"apps": [], "fill": "tall"})
    assert not plan["rows"]["base"] and not plan["rows"]["wall"]
    assert "자리가 없어요" in plan["message"] and "짰어요" not in plan["message"], plan["message"]


def test_a_long_wall_split_by_a_room_wall_is_planned_only_in_the_clicked_room(svc, house):
    # 바깥 긴 벽 가운데를 방 사이 벽이 막으면: 누른 방 쪽 구간에만 짠다 (예전엔 칸막이를 건너뛰고 옆 방까지 이어 짰다)
    pid, _ = house
    room = svc.get_room(pid)
    long = max((w for w in room.walls if abs(w.start[1] - w.end[1]) < 0.05), key=lambda w: abs(w.end[0] - w.start[0]))
    z = long.start[1]
    inz = z + (0.4 if z < 1.8 else -0.4)
    kit = svc.cab_plan(pid, long.wall_id, [4.0, inz], {"apps": ["G646GBB341"], "fill": "tall", "at": "left"})
    xs = [s["xz"][0] for s in kit["spots"]]
    assert xs and min(xs) > 2.6, (kit["message"], xs)
    assert kit["room"] == "kitchen"
    assert _hard(svc, pid, long.wall_id, kit) == []
    bed = svc.cab_plan(pid, long.wall_id, [1.2, inz], {"apps": [], "fill": "tall"})
    xs = [s["xz"][0] for s in bed["spots"]]
    assert xs and max(xs) < 2.6, (bed["message"], xs)
    assert bed["room"] == "bedroom"
    near = svc.cab_plan(pid, long.wall_id, [2.63, inz], {"apps": [], "fill": "tall"})  # 칸막이 바로 옆(벽 두께 안)을 눌러도 가까운 쪽 방만
    xs = [s["xz"][0] for s in near["spots"]]
    assert xs and min(xs) > 2.6, (near["message"], xs)


@pytest.mark.parametrize("at", ["left", "right"])
def test_hauni_fridge_bay_meets_the_install_spec_and_lines_up_with_the_tall_run(svc, house, at):
    # 하우니가 짠 냉장고 칸: 옆 간격 2.5 mm(본체 기준 4 mm 필요)로 '더 띄워야 해요', 옆 키큰장 문이 120 mm 뒤,
    # 냉장고 칸 윗면과 키큰장 윗면이 11 mm 어긋났다 (지예 12-22 '맞춤장인데도 규격이 안 맞는다')
    pid, wid = house
    plan = svc.cab_plan(pid, wid, KITCHEN_SIDE, {"apps": ["G646GBB341"], "fill": "tall", "at": at})
    assert any(m.get("app") for m in plan["rows"]["base"]) and len(plan["rows"]["base"]) > 1, plan["message"]
    svc.confirm_run(pid, {"wall_id": plan["wall_id"], "absolute": True, "room": plan["room"],
                          "inward_xz": plan["inward_xz"], "rows": plan["rows"]})
    pl = svc.get_project(pid)["scene_state"]["placements"]
    fridge = next(y for y in pl if y.get("sku") == "G646GBB341")
    r = svc.pose_check(pid, fridge["sku"], fridge["center_xz"], fridge["yaw_rad"], placement_id=fridge["placement_id"])
    assert r["gaps"]["left"]["ok"] is not False and r["gaps"]["right"]["ok"] is not False, r["gaps"]
    left = [c["code"] for c in r["placement_checks"] if c.get("status") not in ("ok", "fit", "na")]
    assert not {"cabinet_w", "front_l", "front_r"} & set(left), left
    cabs = [y["cab"] for y in pl if y.get("cab")]
    assert len({c["outer_mm"]["d"] for c in cabs}) == 1  # 앞면이 한 줄
    assert len({(c.get("base_mm") or 0) + c["outer_mm"]["h"] for c in cabs}) == 1  # 윗면이 한 줄


def test_base_cabinets_beside_a_fridge_bay_keep_counter_depth(svc, house):
    # 하부장은 상판 깊이 그대로 (냉장고 칸 깊이로 키우지 않는다)
    pid, wid = house
    plan = svc.cab_plan(pid, wid, KITCHEN_SIDE, {"apps": ["G646GBB341"], "fill": "base"})
    base = [m for m in plan["rows"]["base"] if not m.get("app")]
    assert base and all((m.get("outer_mm") or {}).get("d") in (None, 600) for m in base)


def test_a_deeper_kimchi_bay_pulls_the_whole_tall_run_to_its_depth_and_height(svc, house):
    # 냉장고장 옆에 김치냉장고 칸을 더하면 김치냉장고 칸(787)이 냉장고 칸(720)보다 67 mm 튀어나오고 윗면도 31 mm 높았다
    # (지예 12-22 '그냥 추가만 하면 어쩌자는 거야'). 가장 깊은·높은 칸에 냉장고 칸까지 맞춘다 (위 수납장 높이로)
    pid, wid = house
    plan = svc.cab_plan(pid, wid, KITCHEN_SIDE, {"apps": ["G646GBB341", "Z330MEEF11"], "fill": "tall"})
    assert sum(1 for m in plan["rows"]["base"] if m.get("app")) == 2, plan["message"]
    svc.confirm_run(pid, {"wall_id": plan["wall_id"], "absolute": True, "room": plan["room"],
                          "inward_xz": plan["inward_xz"], "rows": plan["rows"]})
    pl = svc.get_project(pid)["scene_state"]["placements"]
    cabs = [y for y in pl if y.get("cab")]
    assert len({y["cab"]["outer_mm"]["d"] for y in cabs}) == 1, [y["cab"]["outer_mm"] for y in cabs]
    assert len({(y["cab"].get("base_mm") or 0) + y["cab"]["outer_mm"]["h"] for y in cabs}) == 1
    fr = next(y for y in cabs if (y["cab"].get("app") or {}).get("sku") == "G646GBB341" or y["cab"]["kind"] == "fridge"
              and any(a.get("in_cab") == y["placement_id"] and a["sku"] == "G646GBB341" for a in pl))
    inner = fr["cab"]["outer_mm"]["h"] - fr["cab"]["parts"]["upper_h"]
    assert inner == 1869  # 냉장고 칸 안쪽 높이는 그대로, 위 수납장만 커진다
    # 두 가전 문 앞면이 한 줄 (벽에서 같은 거리)
    apps = [a for a in pl if a.get("sku") in ("G646GBB341", "Z330MEEF11")]
    fronts = [round((a["center_xz"][0] + a["size_m"][2] / 2) * 1000) for a in apps]
    assert max(fronts) - min(fronts) <= 5, fronts
    for a in apps:
        r = svc.pose_check(pid, a["sku"], a["center_xz"], a["yaw_rad"], placement_id=a["placement_id"])
        assert all(g.get("ok") is not False for g in r["gaps"].values()), (a["sku"], r["gaps"])
