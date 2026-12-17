"""A continuous wall face remains selectable when its source contains several walls."""
import copy

import pytest

from recommender.wallspan import wall_chains, span_openings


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
