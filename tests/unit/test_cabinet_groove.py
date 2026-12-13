"""홈 손잡이(groove_*): 손잡이 막대 대신 앞판 모서리를 줄이고 들어간 프로파일을 둔다 (계획 작업 3).

폭을 바꿔도 홈 크기는 그대로, 다른 부재와 겹치지 않고, 앞으로 튀어나오지 않는다.
"""
import itertools

import pytest

from recommender.cabinet import envelope_mm, normalize
from recommender.fronts import handles
from recommender.runs import preset_cfg
from worker.cabinet_parts import cabinet_layout

EPS = 1e-3
SINK = {"bowl", "faucet"}


def overlaps(parts):
    bad = []
    for a, b in itertools.combinations([p for p in parts if p["role"] not in SINK], 2):  # 싱크볼 상자끼리는 원래 모서리가 겹친다
        v = 1.0
        for i in range(3):
            v *= max(0.0, min(a["box"][i + 3], b["box"][i + 3]) - max(a["box"][i], b["box"][i]))
        if v > EPS:
            bad.append((a["name"], b["name"], round(v, 3)))
    return bad


def inside(parts, outer):
    w, h, d = outer["w"], outer["h"], outer["d"]
    return all(p["box"][0] >= -w / 2 - EPS and p["box"][3] <= w / 2 + EPS and p["box"][1] >= -EPS and p["box"][4] <= h + EPS
               and p["box"][2] >= -d / 2 - EPS and p["box"][5] <= d / 2 + EPS for p in parts if p["role"] not in {"bowl", "faucet"})


def grooved(preset, handle, **outer):
    cfg = preset_cfg(preset)
    if outer:
        cfg = {**cfg, "outer_mm": {**cfg["outer_mm"], **outer}}
    return normalize({**cfg, "finish": {**(cfg.get("finish") or {}), "handle": handle}})


def test_groove_size_is_fixed_when_width_changes():
    for w in (600, 900):
        parts = cabinet_layout(grooved("base_drawer3", "groove_alu", w=w))["parts"]
        g = [p for p in parts if p["name"].endswith("_groove")]
        assert len(g) == 3
        assert all(round(p["box"][4] - p["box"][1], 1) == 30 and round(p["box"][5] - p["box"][2], 1) == 3 for p in g)
        assert all(p["role"] == "handle" for p in g)
        assert not any(p["name"].endswith("_handle") for p in parts)


def test_tall_door_gets_a_vertical_groove_on_the_free_edge():
    parts = cabinet_layout(grooved("tall_pantry", "groove_bronze"))["parts"]
    g = [p for p in parts if p["name"].endswith("_groove")]
    doors = [p for p in parts if p["role"] == "front"]
    assert g and all(round(p["box"][3] - p["box"][0], 1) == 30 for p in g)          # 세로 홈 폭 30
    for p in g:
        door = next(d for d in doors if d["name"] == p["name"][:-len("_groove")])
        assert door["box"][1] == p["box"][1] and door["box"][4] == p["box"][4]     # 문 높이 전체


@pytest.mark.parametrize("preset,handle", [("base_door", "groove_brass"), ("base_drawer3", "groove_alu"),
                                           ("tall_pantry", "groove_bronze"), ("wall_door", "groove_black"),
                                           ("sink_800", "groove_oak"), ("bay_cooktop", "groove_alu"),
                                           ("wall_flap", "groove_alu"), ("wall_glass", "groove_alu")])
def test_groove_parts_never_overlap_and_stay_inside(preset, handle):
    cab = grooved(preset, handle)
    parts = cabinet_layout(cab)["parts"]
    assert overlaps(parts) == []
    assert inside(parts, cab["outer_mm"])


def test_glass_doors_get_no_groove():
    parts = cabinet_layout(grooved("wall_glass", "groove_alu"))["parts"]
    assert not any(p["role"] == "handle" for p in parts)


def test_groove_cabinet_does_not_stick_out_like_a_bar():
    grooved_env = envelope_mm(normalize({"kind": "base", "finish": {"handle": "groove_alu"}}))
    push_env = envelope_mm(normalize({"kind": "base", "finish": {"handle": "push"}}))
    assert grooved_env == push_env
    assert handles(normalize({"kind": "sink", "finish": {"handle": "groove_alu"}}))["handles"] == []


def test_bar_handles_unchanged():
    parts = cabinet_layout(normalize({"kind": "base"}))["parts"]
    assert not any(p["name"].endswith("_groove") for p in parts)
    assert any(p["name"].endswith("_handle") for p in parts)
