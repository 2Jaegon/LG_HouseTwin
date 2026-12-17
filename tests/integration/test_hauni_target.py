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
