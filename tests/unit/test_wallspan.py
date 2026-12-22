"""A continuous wall face remains selectable when its source contains several walls."""
import copy

import pytest

from recommender.wallspan import wall_chains, span_openings, face_span


def wall(wid, start, end, thickness=0.1, height=2.4):
    return {"wall_id": wid, "start": start, "end": end, "thickness_m": thickness,
            "scanned": {"length_m": 1, "height_m": height}}


def test_connected_segments_have_one_stable_id_and_full_length():
    walls = [wall("a", [0, 0], [2, 0]), wall("b", [4, 0], [2, 0]), wall("c", [4, 0], [5, 0])]
    before = copy.deepcopy(walls)
    chains = wall_chains(walls)
    assert len(chains) == 1
    assert chains[0]["wall_id"] == "a"
    assert chains[0]["wall_ids"] == ["a", "b", "c"]
    assert chains[0]["start"] == pytest.approx([0, 0])
    assert chains[0]["end"] == pytest.approx([5, 0])
    assert walls == before


def test_corners_gaps_parallel_walls_and_height_changes_are_separate():
    walls = [wall("a", [0, 0], [2, 0]), wall("corner", [2, 0], [2, 2]),
             wall("gap", [2.2, 0], [4, 0]), wall("parallel", [0, .2], [2, .2]),
             wall("low", [-1, 0], [0, 0], height=1.2)]
    assert len(wall_chains(walls)) == 5


def test_rounded_scan_seams_and_overlapping_source_segments_join():
    chains = wall_chains([wall("a", [0, 0], [2, 0]), wall("b", [2.001, .001], [4, .001]),
                          wall("overlap", [1, 0], [3, 0])])
    assert len(chains) == 1
    assert chains[0]["end"][0] == pytest.approx(4)


def test_transitive_neighbors_cannot_turn_a_chain_into_a_bent_wall():
    chains = wall_chains([wall("a", [0, 0], [2, 0]), wall("b", [2, .01], [4, .02]),
                          wall("c", [4, .02], [6, .045])])
    assert len(chains) == 2


def test_openings_keep_world_positions_on_reversed_members():
    walls = [wall("a", [0, 0], [2, 0]), wall("b", [5, 0], [2, 0])]
    opening = {"opening_id": "door", "type": "door", "wall_id": "b", "offset_m": .5,
               "width_m": 1, "height_m": 2.1, "sill_m": 0, "hinge": "start", "swing": "left"}
    before = copy.deepcopy(opening)
    result = span_openings(wall_chains(walls)[0], walls, [opening])
    assert result[0]["wall_id"] == "a"
    assert result[0]["offset_m"] == pytest.approx(3.5)
    assert result[0]["width_m"] == pytest.approx(1)
    assert result[0]["hinge"] == "end"
    assert result[0]["swing"] == "right"
    assert opening == before


def geometry_room():
    from core.models import Room
    return Room.model_validate({"walls": [wall("a", [0, 0], [2, 0]), wall("b", [5, 0], [2, 0]),
                                         wall("side", [5, 0], [5, 3])],
                                "openings": [{"opening_id": "win", "type": "window", "wall_id": "b", "offset_m": .5,
                                              "width_m": 1, "height_m": 1.2, "sill_m": 1}]})


def test_service_uses_full_span_and_projects_openings_from_every_member():
    from core.service_runs import RunMixin
    svc = RunMixin()
    result = svc._wall_info(geometry_room(), "b", {"scene_state": {}})
    assert result["wall_id"] == "a"
    assert result["wall_ids"] == ["a", "b"]
    assert result["start"] == pytest.approx([0, 0])
    assert result["end"] == pytest.approx([5, 0])
    assert result["openings"][0]["offset_m"] == pytest.approx(3.5)
    assert result["inset_start_m"] == 0


def test_saved_legacy_run_keeps_its_origin_and_does_not_absorb_a_neighbor():
    from core.service_runs import RunMixin
    svc = RunMixin()
    project = {"scene_state": {"cab_runs": [{"wall_id": "b"}]}}
    saved = svc._wall_info(geometry_room(), "b", project)
    assert saved["wall_ids"] == ["b"]
    assert saved["start"] == pytest.approx([5, 0])
    assert saved["end"] == pytest.approx([2, 0])
    assert svc._wall_info(geometry_room(), "a", project)["wall_ids"] == ["a"]


def test_plan_span_cache_respects_hidden_walls_and_saved_runs(monkeypatch):
    from unittest.mock import Mock
    from core import service_runs
    svc = service_runs.RunMixin()
    room = geometry_room()
    compute = Mock(wraps=service_runs.wall_chains)
    monkeypatch.setattr(service_runs, "wall_chains", compute)
    with service_runs.plan_wall_cache():
        first = svc._wall_span(room, "a")
        first["wall_ids"].clear()
        assert svc._wall_span(room, "b")["wall_ids"] == ["a", "b"]
        assert compute.call_count == 1
        hidden = {"scene_state": {"hidden_walls": ["b"]}}
        assert svc._wall_span(room, "a", hidden)["wall_ids"] == ["a"]
        saved = {"scene_state": {"cab_runs": [{"wall_id": "b"}]}}
        assert svc._wall_span(room, "b", saved)["wall_ids"] == ["b"]
    count = compute.call_count
    svc._wall_span(room, "b")
    assert compute.call_count == count + 1


def test_hidden_middle_wall_does_not_bridge_a_gap():
    from core.service_runs import RunMixin
    from core.models import Room
    room = Room.model_validate({"walls": [wall("a", [0, 0], [2, 0]), wall("hidden", [2, 0], [3, 0]), wall("b", [3, 0], [5, 0])]})
    result = RunMixin()._wall_info(room, "a", {"scene_state": {"hidden_walls": ["hidden"]}})
    assert result["wall_ids"] == ["a"]


def kitchen_line():
    """y=0 한 줄 벽 (0~8 m). x=3에서 위(+y, 주방 쪽)로 칸막이, x=5에서 아래(-y, 뒷방 쪽)로 칸막이 (지예 12-22 주방·발코니)"""
    return [wall("bal", [0, 0], [3, 0]), wall("k1", [3, 0], [5, 0]), wall("k2", [5, 0], [8, 0]),
            wall("divider", [3, 0], [3, 4]), wall("back", [5, 0], [5, -3])]


def test_face_stops_at_a_wall_that_reaches_into_the_clicked_side():
    walls = kitchen_line()
    chain = next(c for c in wall_chains(walls) if "k1" in c["wall_ids"])
    assert chain["wall_ids"] == ["bal", "k1", "k2"]  # 원래 묶음은 그대로
    face = face_span(chain, walls, [6, 1])
    assert face["wall_ids"] == ["k1", "k2"]
    assert face["wall_id"] == "k1"
    assert face["start"] == pytest.approx([3, 0])
    assert face["end"] == pytest.approx([8, 0])
    assert face_span(chain, walls, [1, 1])["wall_ids"] == ["bal"]


def test_face_ignores_walls_behind_it_and_keeps_full_chain_without_side():
    walls = kitchen_line()
    chain = wall_chains(walls)[0]
    behind = face_span(chain, walls, [1, -1])  # 뒷방 쪽: x=5 칸막이가 나눈다, x=3 주방 칸막이는 안 나눈다
    assert behind["wall_ids"] == ["bal", "k1"]
    assert behind["end"] == pytest.approx([5, 0])
    assert face_span(chain, walls, None) == chain
    lone = [wall("a", [0, 0], [4, 0]), wall("b", [4, 0], [8, 0])]
    assert face_span(wall_chains(lone)[0], lone, [2, 1]) == wall_chains(lone)[0]


def test_short_stub_and_corner_walls_do_not_split_the_face():
    walls = [wall("a", [0, 0], [4, 0]), wall("b", [4, 0], [8, 0]),
             wall("stub", [4, 0], [4, .2]), wall("corner", [8, 0], [8, 3])]
    chain = wall_chains(walls)[0]
    assert face_span(chain, walls, [2, 1])["wall_ids"] == ["a", "b"]


def test_new_run_picked_from_the_kitchen_side_leaves_out_the_balcony():
    from core.service_runs import RunMixin
    from core.models import Room
    room = Room.model_validate({"walls": kitchen_line()})
    svc = RunMixin()
    info = svc._wall_info(room, "k1", {"scene_state": {}}, toward=(6, 1))
    assert info["wall_ids"] == ["k1", "k2"]
    assert info["start"] == pytest.approx((3, 0))
    assert svc._wall_info(room, "k1", {"scene_state": {}})["wall_ids"] == ["bal", "k1", "k2"]
    saved = {"scene_state": {"cab_runs": [{"wall_id": "k1", "wall_ids": ["k1", "k2"]}]}}
    assert svc._wall_info(room, "k2", saved, toward=(1, 1))["wall_ids"] == ["k1", "k2"]  # 저장한 세트는 그대로
