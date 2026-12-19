"""맞춤장 안쪽 칸 저장 (지예 12-19): 칸 수·칸 치수를 바꿔도 바깥 크기와 자리는 그대로, 장 크기를 바꾸는 길 어디서도 막히지 않는다."""
import importlib.util
import math
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "home_utility_fixture_inner", Path(__file__).resolve().parents[1] / "integration/test_home_utility.py")
_home = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_home)
env = _home.env

FIVE = {"main": [{"mm": None, "cells": [{"mm": 200}, {"mm": None, "d": 150}, {"mm": None}]}, {"mm": 300, "cells": [{"mm": None}]}]}


def _add(c, pid, kind, **body):
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]
    r = c.post(f"/api/projects/{pid}/cabinets", json={"kind": kind, "center_xz": mid, "yaw_rad": math.pi / 2, "snap": False, **body})
    assert r.status_code == 200, r.text
    return r.json()["placement"]


def _patch(c, pid, x, body):
    return c.patch(f"/api/projects/{pid}/cabinets/{x['placement_id']}", json=body)


def _now(c, pid, x):
    return next(q for q in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"] if q["placement_id"] == x["placement_id"])


def test_dividing_the_inside_keeps_the_outside_and_the_place(env):
    c, home, _ = env
    pid = home()
    x = _add(c, pid, "wall", parts={"style": "open"})
    r = _patch(c, pid, x, {"parts": {"inner": FIVE}})
    assert r.status_code == 200, r.text
    y = _now(c, pid, x)
    assert y["cab"]["outer_mm"] == x["cab"]["outer_mm"] and y["size_m"] == x["size_m"] and y["center_xz"] == x["center_xz"]
    assert y["cab"]["parts"]["inner"]["main"][0]["cells"][1] == {"mm": None, "d": 150}
    assert y["cab"]["parts"]["shelves"] == 2


def test_sizes_that_do_not_fit_are_refused_and_nothing_changes(env):
    c, home, _ = env
    pid = home()
    x = _add(c, pid, "wall", parts={"style": "open"})
    bad = {"main": [{"mm": None, "cells": [{"mm": 600}, {"mm": 600}]}]}
    r = _patch(c, pid, x, {"parts": {"inner": bad}})
    assert r.status_code in (400, 422) and "높이" in r.text
    assert "inner" not in _now(c, pid, x)["cab"]["parts"]
    assert _patch(c, pid, x, {"parts": {"inner": {"main": [{"cells": [{"mm": None}] * 10}]}}}).status_code == 422
    assert _patch(c, pid, x, {"parts": {"inner": {"main": [{"cells": [{"w": 3}]}]}}}).status_code == 422


def test_resizing_keeps_the_numbers_and_growing_back_restores_them(env):
    c, home, _ = env
    pid = home()
    x = _add(c, pid, "wall", parts={"style": "open", "inner": FIVE})
    for o in ({"w": 400}, {"h": 300}, {"d": 200}, {"w": 800, "h": 700, "d": 350}):
        r = _patch(c, pid, x, {"outer_mm": o})
        assert r.status_code == 200, (o, r.text)
    assert _now(c, pid, x)["cab"]["parts"]["inner"]["main"][0]["cells"][0] == {"mm": 200}


def test_empty_inner_goes_back_to_the_default(env):
    c, home, _ = env
    pid = home()
    x = _add(c, pid, "wall", parts={"style": "open", "inner": FIVE})
    r = _patch(c, pid, x, {"parts": {"inner": {}}})
    assert r.status_code == 200 and "inner" not in _now(c, pid, x)["cab"]["parts"]


def test_a_new_shelf_count_replaces_the_hand_made_spaces(env):
    c, home, _ = env
    pid = home()
    x = _add(c, pid, "wall", parts={"style": "open", "inner": FIVE})
    r = _patch(c, pid, x, {"parts": {"shelves": 4}})
    assert r.status_code == 200
    p = _now(c, pid, x)["cab"]["parts"]
    assert p["shelves"] == 4 and "inner" not in p


def test_undo_snapshot_restores_hand_made_spaces_even_in_a_small_cabinet(env):
    """되돌리기는 크기와 부재를 같이 보낸다. 작은 장에 큰 칸 값이 남아 있어도 그대로 돌아가야 한다."""
    c, home, _ = env
    pid = home()
    x = _add(c, pid, "wall", parts={"style": "open", "inner": FIVE})
    _patch(c, pid, x, {"outer_mm": {"w": 300}})
    snap = _now(c, pid, x)["cab"]
    _patch(c, pid, x, {"parts": {"inner": {}}})
    r = _patch(c, pid, x, {"outer_mm": snap["outer_mm"], "parts": snap["parts"]})
    assert r.status_code == 200, r.text
    assert _now(c, pid, x)["cab"]["parts"]["inner"] == snap["parts"]["inner"]


@pytest.mark.parametrize("what", ["w", "h"])
def test_matching_neighbours_works_with_divided_drawers(env, what):
    c, home, _ = env
    pid = home()
    x = _add(c, pid, "drawer", parts={"inner": {"drawers": [{"mm": 300, "cells": [{"mm": None}, {"mm": 250}]}, {"mm": None, "cells": [{"mm": None}]}]}})
    r = c.post(f"/api/projects/{pid}/cabinets/{x['placement_id']}/beside", json={"kind": "sink", "side": 1})
    y = r.json()["placement"]
    r = c.post(f"/api/projects/{pid}/cabinets/even", json={"ids": [x["placement_id"], y["placement_id"]], "what": what})
    assert r.status_code == 200, r.text
    assert _now(c, pid, x)["cab"]["parts"]["inner"]["drawers"][0]["mm"] == 300


def test_refitting_to_an_appliance_keeps_the_upper_spaces(env):
    c, home, _ = env
    pid = home()
    x = _add(c, pid, "fridge")
    r = _patch(c, pid, x, {"parts": {"inner": {"up": [{"mm": None, "cells": [{"mm": None}]}] * 3}}})
    assert r.status_code == 200, r.text
    r = c.put(f"/api/projects/{pid}/cabinets/{x['placement_id']}/appliance", json={"sku": "G646GBB031", "resize": True})
    assert r.status_code == 200, r.text
    assert len(_now(c, pid, x)["cab"]["parts"]["inner"]["up"]) == 3
