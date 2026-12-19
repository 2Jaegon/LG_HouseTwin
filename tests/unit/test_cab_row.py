"""벽에 거는 장 줄 맞추기 (지예 12-19): 높이를 안 정한 상부장은 옆 상부장 위 끝 줄에 걸고, 여러 개 고르면 높이·깊이를 한 번에 맞춘다."""
import importlib.util
import math
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "home_utility_fixture_row", Path(__file__).resolve().parents[1] / "integration/test_home_utility.py")
_home = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_home)
env = _home.env
YAW = math.pi / 2


@pytest.fixture
def row(env):
    """방 가운데에 한 줄로 놓는다. s = 줄을 따라 간 거리, 뒷면은 모두 같은 선에."""
    c, home, _ = env
    pid = home()
    walls = c.get(f"/api/projects/{pid}/room").json()["walls"]
    mid = [sum(v for w in walls for v in (w["start"][i], w["end"][i])) / (2 * len(walls)) for i in (0, 1)]

    class Row:
        def post(self, url, body):
            return c.post(f"/api/projects/{pid}/{url}", json=body)

        def put(self, kind, s, d, **size):
            base_mm = size.pop("base_mm", None)
            body = {"kind": kind, "center_xz": [mid[0] + s, mid[1] + d / 2000], "yaw_rad": YAW, "snap": False, "outer_mm": {"d": d, **size}}
            r = self.post("cabinets", {**body, **({"base_mm": base_mm} if base_mm is not None else {})})
            assert r.status_code == 200, r.text
            return r.json()["placement"]["placement_id"]

        def now(self):
            return {x["placement_id"]: x for x in c.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]}

    r = Row()
    r.mid = mid
    return r


def top(x):
    return round(x["base_m"] + x["size_m"][1], 4)


def test_a_wall_cabinet_without_a_height_joins_the_highest_top_on_its_wall(row):
    row.put("wall", -1.0, 350, base_mm=1380)
    row.put("wall", 0.0, 350, base_mm=1400)
    i = row.put("wall", 1.0, 350, h=900)
    x = row.now()[i]
    assert top(x) == 2.1 and x["cab"]["base_mm"] == 1200


def test_without_a_row_it_hangs_at_its_own_height_and_a_given_height_is_kept(row):
    row.put("base", -1.0, 600)  # 하부장 위 끝에는 안 맞춘다
    a, b = row.put("wall", 0.0, 350), row.put("wall", 1.0, 350, base_mm=1300)
    n = row.now()
    assert (n[a]["base_m"], n[b]["base_m"]) == (1.45, 1.3)


def test_the_preview_uses_the_same_row_height(row):
    row.put("wall", 0.0, 350, base_mm=1400)
    r = row.post("pose-check", {"sku": "decor:cab_wall", "center_xz": [row.mid[0] + 1, row.mid[1] + 0.175], "yaw_rad": YAW, "snap": False})
    assert r.status_code == 200 and r.json()["base_m"] == 1.4


def test_matching_heights_lines_up_the_tops_of_wall_cabinets(row):
    a, b = row.put("wall", -1.0, 350, base_mm=1380), row.put("wall", 0.0, 350, h=600, base_mm=1523)
    r = row.post("cabinets/even", {"ids": [a, b], "what": "h"})
    assert r.status_code == 200, r.text
    n = row.now()
    assert top(n[a]) == top(n[b]) == 2.123
    assert n[a]["cab"]["outer_mm"]["h"] == 700 and n[a]["cab"]["base_mm"] == 1423, "크기는 그대로, 높이만"


def test_matching_heights_does_low_and_wall_cabinets_in_one_go(row):
    sink, base = row.put("sink", 0.0, 600), row.put("base", 0.75, 600)
    a, b = row.put("wall", -0.2, 350, base_mm=1400), row.put("wall", 0.7, 350, base_mm=1450)
    assert row.post("cabinets/even", {"ids": [sink, base, a, b], "what": "h"}).status_code == 200
    n = row.now()
    assert n[sink]["size_m"][1] == n[base]["size_m"][1] == 0.91 and n[a]["base_m"] == n[b]["base_m"] == 1.45


def test_matching_depths_brings_wall_and_low_fronts_to_one_line(row):
    low, up = row.put("base", 0.0, 600), row.put("wall", 0.0, 350)
    r = row.post("cabinets/even", {"ids": [low, up], "what": "d"})
    assert r.status_code == 200, r.text
    n = row.now()
    assert [n[i]["cab"]["outer_mm"]["d"] for i in (low, up)] == [600, 600]
    assert n[up]["center_xz"][1] == pytest.approx(n[low]["center_xz"][1]), "뒷면도 앞면도 같은 선"


def test_matching_depths_also_closes_a_gap_behind(row):
    low = row.put("base", 0.0, 600)
    up = row.post("cabinets", {"kind": "wall", "center_xz": [row.mid[0], row.mid[1] + 0.03 + 0.3], "yaw_rad": YAW, "snap": False,
                               "outer_mm": {"d": 600}}).json()["placement"]["placement_id"]
    assert row.post("cabinets/even", {"ids": [low, up], "what": "d"}).status_code == 200
    n = row.now()
    assert n[up]["center_xz"][1] == pytest.approx(n[low]["center_xz"][1])


def test_a_set_can_be_lifted_together_but_floor_cabinets_stay_down(row):
    a, b, low = row.put("wall", -1.0, 350), row.put("wall", 0.0, 350, h=600, base_mm=1500), row.put("base", 0.0, 600)
    r = row.post("move-many", {"ids": [a, b, low], "delta_xz": [0, 0], "delta_y": -0.05, "check": "end"})
    assert r.status_code == 200, r.text
    n = row.now()
    assert (n[a]["base_m"], n[b]["base_m"], n[low].get("base_m") or 0) == (1.4, 1.45, 0)
    assert n[a]["cab"]["base_mm"] == 1400


def test_lifting_a_set_stops_for_everyone_at_the_floor(row):
    a, b = row.put("wall", -1.0, 350, base_mm=1400), row.put("wall", 0.0, 350, base_mm=300)
    assert row.post("move-many", {"ids": [a, b], "delta_xz": [0, 0], "delta_y": -0.5}).status_code == 200
    n = row.now()
    assert (n[a]["base_m"], n[b]["base_m"]) == (1.1, 0.0), "줄이 흐트러지지 않게 같은 만큼만"


def test_a_cabinet_placed_from_the_list_remembers_the_height_it_hangs_at(row):
    """장 정보에 기본 높이(1450)가 남아 있으면 나중에 크기를 바꿀 때 그 높이로 튄다."""
    r = row.post("placements", {"sku": "decor:cab_wall", "center_xz": [row.mid[0], row.mid[1] + 0.175], "yaw_rad": YAW, "base_m": 1.38, "snap": False})
    x = r.json()["placement"]
    assert x["base_m"] == 1.38 and x["cab"]["base_mm"] == 1380


def test_wall_cabinets_can_be_picked_together_and_keep_their_height(row):
    a, b = row.put("wall", -1.0, 350, base_mm=1400), row.put("wall", 0.0, 350, base_mm=1400)
    r = row.post("selection", {"op": "move", "ids": [a, b], "delta_xz": [0.1, 0]})
    assert r.status_code == 200 and r.json()["applied"], r.text[:300]
    assert [row.now()[i]["base_m"] for i in (a, b)] == [1.4, 1.4]


def test_wall_cabinets_do_not_turn_away_from_the_wall_in_a_selection(row):
    up, low = row.put("wall", 0.0, 350, base_mm=1400), row.put("base", 0.0, 600)
    r = row.post("selection", {"op": "turn", "ids": [up, low], "turn_rad": math.pi / 2})
    assert r.status_code == 422 and "벽에 건" in r.json()["detail"]
    assert row.now()[up]["yaw_rad"] == pytest.approx(YAW)
