"""하우니 '#번호'로 대상 콕 집어 고치기. 번호는 id에서 계산하고(core/objhash), 고치는 것은 그 id에만."""
import json
import math

import pytest
from mcp import Client

from core import config
from core.objhash import fnv1a
from core.service import Service
from mcp_server import server as srv

USDZ = (config.ROOT / "data" / "samples" / "synthetic_room.usdz").read_bytes()


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    s = Service(storage=tmp_path)
    monkeypatch.setattr(srv, "_svc", s)
    return s


@pytest.fixture()
def pid(svc):
    return svc.create_project_from_usdz(USDZ)["project_id"]


def _data(res):
    assert not res.is_error, res.content
    sc = res.structured_content
    if sc is not None:
        return sc.get("result", sc) if isinstance(sc, dict) else sc
    return json.loads(res.content[0].text)


def _chair(svc, pid, at=(1.6, 1.8)):
    return svc.place_at(pid, "decor:chair", list(at), 0.0, snap=False)["placement"]["placement_id"]


def _hash(svc, pid, kind, id_):
    return next(e["hash"] for e in svc.elements(pid) if (e["kind"], e["id"]) == (kind, id_))


def test_every_element_gets_a_unique_short_hash_from_its_id(svc, pid):
    pl = _chair(svc, pid)
    els = svc.elements(pid)
    keys = {(e["kind"], e["id"]) for e in els}
    assert {("placement", pl), ("object", "o2"), ("wall", "w1"), ("opening", "d1")} <= keys
    hashes = [e["hash"] for e in els]
    assert len(set(hashes)) == len(hashes) and all(len(h) >= 5 for h in hashes)
    assert _hash(svc, pid, "placement", pl) == fnv1a(f"placement:{pl}")[:len(_hash(svc, pid, "placement", pl))]


def test_hash_remove_takes_out_only_that_placement_and_can_be_undone(svc, pid):
    a, b = _chair(svc, pid), _chair(svc, pid, (3.0, 1.0))
    h = _hash(svc, pid, "placement", a)
    out = svc.assist(pid, f"#{h} 지워 줘")
    assert out["type"] == "target_edit" and out["changed"] and out["undo"]
    assert [t["id"] for t in out["targets"]] == [a] and "의자" in out["message"]
    ids = [x["placement_id"] for x in svc.get_project(pid)["scene_state"]["placements"]]
    assert a not in ids and b in ids
    svc.assembly_undo(pid)
    assert a in [x["placement_id"] for x in svc.get_project(pid)["scene_state"]["placements"]]


def test_hash_move_goes_right_as_seen_from_the_front(svc, pid):
    a = _chair(svc, pid)
    h = _hash(svc, pid, "placement", a)
    out = svc.assist(pid, f"#{h} 오른쪽으로 20cm 옮겨")
    assert out["changed"]
    x = next(x for x in svc.get_project(pid)["scene_state"]["placements"] if x["placement_id"] == a)
    # yaw 0 → 앞은 +x, 앞에 서서 볼 때 오른쪽은 -z
    assert x["center_xz"] == pytest.approx([1.6, 1.6], abs=1e-6)


def test_hash_rotate_scan_object(svc, pid):
    h = _hash(svc, pid, "object", "o3")
    out = svc.assist(pid, f"#{h} 돌려 줘")
    assert out["changed"]
    o = next(o for o in svc.get_room(pid).objects if o.object_id == "o3")
    assert o.yaw_rad == pytest.approx(math.pi / 2)


def test_unknown_hash_and_wall_are_told_not_guessed(svc, pid):
    out = svc.assist(pid, "#fffff 지워")
    assert out["type"] == "target_edit" and not out["changed"] and "fffff" in out["message"]
    h = _hash(svc, pid, "wall", "w1")
    out = svc.assist(pid, f"#{h} 지워")
    assert not out["changed"] and "벽" in out["message"]
    assert len(svc.get_room(pid).walls) == 4


def test_wall_hash_with_cabinet_words_starts_cabinet_design_on_that_wall(svc, pid):
    # 예전엔 편집기만 열고 끝났다. 이제 하우니가 그 벽에 짤 맞춤장을 묻는다 (service_cabagent, test_hauni_cab_agent.py)
    h = _hash(svc, pid, "wall", "w1")
    out = svc.assist(pid, f"#{h} 이 벽에 맞춤장 설계해 줘")
    assert out["type"] == "agent" and out["action"] == "cabinet" and not out["changed"]
    assert out["cab"]["wall_id"] == "w1" and "맞춤장" in out["message"] and out["questions"]
    assert svc.get_project(pid)["scene_state"]["placements"] == []  # 묻기만 한다. 장은 화면에서 놓는다


def test_opening_hash_with_cabinet_words_designs_on_its_wall(svc, pid):
    op = next(o for o in svc.get_room(pid).openings if o.opening_id == "d1")
    out = svc.assist(pid, f"#{_hash(svc, pid, 'opening', 'd1')} 붙박이장 짜 줘")
    assert out["cab"]["wall_id"] == op.wall_id


def test_cabinet_words_on_furniture_far_from_walls_ask_for_a_wall(svc, pid):
    out = svc.assist(pid, f"#{_hash(svc, pid, 'object', 'o3')} 맞춤장 설계해 줘")  # 방 가운데 탁자
    assert "cab" not in out and not out["changed"] and "벽" in out["message"]


def test_cabinet_words_on_scanned_furniture_use_the_wall_behind_it(svc, pid):
    # 벽 앞 가구를 포인터로 누르고 맞춤장을 말해도 그 가구가 기댄 벽에 연다 (지예 12-21: 다시 벽을 고르라고 나옴)
    out = svc.assist(pid, f"#{_hash(svc, pid, 'object', 'o1')} 여기에 맞춤장 넣고 싶어")  # w1 앞 수납장
    assert out["cab"]["wall_id"] == "w1" and "맞춤장" in out["message"]
    out = svc.assist(pid, f"#{_hash(svc, pid, 'object', 'o2')} 맞춤장 설계해 줘")  # w3 앞 소파 (앞이 -z)
    assert out["cab"]["wall_id"] == "w3"
    assert out["cab"]["toward_xz"][1] < 3.6  # 장은 소파가 있는 쪽 (벽 안쪽)


def test_cabinet_words_on_a_placement_use_the_wall_behind_it(svc, pid):
    pl = svc.place_at(pid, "decor:chair", [4.8, 1.8], math.pi, snap=False)["placement"]["placement_id"]  # 앞이 -x, 등이 w2
    out = svc.assist(pid, f"#{_hash(svc, pid, 'placement', pl)} 맞춤장 설계해 줘")
    assert out["cab"]["wall_id"] == "w2"


def test_bare_wall_hash_mentions_cabinet_design(svc, pid):
    out = svc.assist(pid, f"#{_hash(svc, pid, 'wall', 'w1')}")
    assert "cab" not in out and "맞춤장" in out["message"]


def test_hash_without_action_says_what_it_is(svc, pid):
    h = _hash(svc, pid, "object", "o2")
    out = svc.assist(pid, f"#{h} 이건 뭐야")
    assert not out["changed"] and "소파" in out["message"]


@pytest.mark.anyio
async def test_mcp_room_and_placements_show_the_same_hash(svc, pid):
    a = _chair(svc, pid)
    async with Client(srv.mcp) as c:
        room = _data(await c.call_tool("get_room", {"project_id": pid}))
        pls = _data(await c.call_tool("list_placements", {"project_id": pid}))
    assert next(o for o in room["objects"] if o["object_id"] == "o2")["hash"] == _hash(svc, pid, "object", "o2")
    assert next(x for x in pls if x["placement_id"] == a)["hash"] == _hash(svc, pid, "placement", a)


def _cab_set(svc, pid):
    """붙이기로 만든 장 세트: 서랍장 + 오른쪽 서랍장 + 왼쪽 위 상부장"""
    a = svc.add_cabinet(pid, "drawer", center_xz=[2.0, 1.6], yaw_rad=0.0, snap=False)["placement"]["placement_id"]
    svc.add_cabinet_beside(pid, a, "drawer", 1)
    svc.add_cabinet_beside(pid, a, "wall", -1)
    (g,) = svc.get_project(pid)["scene_state"]["groups"]
    assert len(g["ids"]) == 3 and a in g["ids"]
    return g


def _at(svc, pid):
    return {x["placement_id"]: x["center_xz"] for x in svc.get_project(pid)["scene_state"]["placements"]}


def test_set_hash_moves_every_attached_cabinet_together(svc, pid):
    g = _cab_set(svc, pid)
    was = _at(svc, pid)
    out = svc.assist(pid, f"#{_hash(svc, pid, 'group', g['group_id'])} 앞으로 10cm 옮겨 줘")
    assert out["changed"] and out["undo"] and "맞춤장 3개" in out["message"]
    now = _at(svc, pid)
    for i in g["ids"]:  # yaw 0 → 앞은 +x
        assert now[i] == pytest.approx([was[i][0] + 0.1, was[i][1]], abs=1e-6)
    svc.assembly_undo(pid)
    assert {i: _at(svc, pid)[i] for i in g["ids"]} == {i: was[i] for i in g["ids"]}


def test_blocked_set_stops_together_and_says_how_far(svc, pid):
    g = _cab_set(svc, pid)
    was = _at(svc, pid)
    out = svc.assist(pid, f"#{_hash(svc, pid, 'group', g['group_id'])} 앞으로 900cm 옮겨 줘")
    now = _at(svc, pid)
    moved = [now[i][0] - was[i][0] for i in g["ids"]]
    assert max(moved) - min(moved) < 1e-6 and moved[0] < 9
    assert "막혀서" in out["message"]


def test_set_hash_removes_the_whole_set_and_undo_brings_the_set_back(svc, pid):
    g, chair = _cab_set(svc, pid), _chair(svc, pid, (3.6, 2.6))
    out = svc.assist(pid, f"#{_hash(svc, pid, 'group', g['group_id'])} 지워 줘")
    assert out["changed"] and out["undo"]
    assert not set(g["ids"]) & set(_at(svc, pid)) and chair in _at(svc, pid)
    assert not svc.get_project(pid)["scene_state"]["groups"]
    svc.assembly_undo(pid)
    assert set(g["ids"]) <= set(_at(svc, pid))
    assert svc.get_project(pid)["scene_state"]["groups"] == [g]


def test_set_hash_does_not_turn_and_says_why(svc, pid):
    g = _cab_set(svc, pid)
    was = svc.get_project(pid)["scene_state"]["placements"]
    out = svc.assist(pid, f"#{_hash(svc, pid, 'group', g['group_id'])} 돌려 줘")
    assert not out["changed"] and "세트는 통째로 돌릴 수 없어요" in out["message"]
    assert svc.get_project(pid)["scene_state"]["placements"] == was


def test_one_cabinet_hash_still_edits_only_that_cabinet(svc, pid):
    g = _cab_set(svc, pid)
    out = svc.assist(pid, f"#{_hash(svc, pid, 'placement', g['ids'][1])} 지워 줘")
    assert out["changed"] and set(g["ids"]) - set(_at(svc, pid)) == {g["ids"][1]}


@pytest.mark.parametrize("prompt", [
    "현재 올라와있는 가구와 가전 다 제거해줘",
    "이 집에 있는 가전이랑 가구를 전부 치워 주세요.",
])
def test_main_hauni_clear_scene_previews_then_applies_and_undoes(svc, pid, prompt):
    chair = _chair(svc, pid)
    fridge = svc.place_at(pid, "M616GBB0M1", [3.0, 1.0], 0.0, snap=False)["placement"]["placement_id"]
    before = svc.get_project(pid)
    room = svc.get_room(pid)
    proposal = svc.assist(pid, prompt)
    assert proposal["type"] == "scene_clear"
    assert svc.get_project(pid) == before

    out = svc.assist(pid, prompt, clear_scene_version=proposal["version"])
    assert out["type"] == "target_edit" and out["changed"] and out["undo"]
    state = svc.get_project(pid)["scene_state"]
    assert not state["placements"]
    assert {o.object_id for o in room.objects} <= set(state["hidden_objects"])
    assert svc.get_room(pid).walls == room.walls
    assert svc.get_room(pid).openings == room.openings

    svc.assembly_undo(pid)
    state = svc.get_project(pid)["scene_state"]
    assert {x["placement_id"] for x in state["placements"]} == {chair, fridge}
    assert state.get("hidden_objects", []) == before["scene_state"].get("hidden_objects", [])
    svc.assembly_undo(pid, redo=True)
    assert not svc.get_project(pid)["scene_state"]["placements"]


def test_main_hauni_clear_scene_rechecks_a_changed_scene_and_respects_locks(svc, pid):
    prompt = "가구와 가전 다 제거해줘"
    old = svc.assist(pid, prompt)
    chair = _chair(svc, pid)
    proposal = svc.assist(pid, prompt, clear_scene_version=old["version"])
    assert proposal["type"] == "scene_clear" and proposal["version"] != old["version"]
    assert svc.get_project(pid)["scene_state"]["placements"][0]["placement_id"] == chair
    svc.set_locked(pid, chair)
    blocked = svc.assist(pid, prompt, clear_scene_version=proposal["version"])
    assert blocked["type"] == "message" and "고정" in blocked["message"]
    assert svc.get_project(pid)["scene_state"]["placements"][0]["placement_id"] == chair
