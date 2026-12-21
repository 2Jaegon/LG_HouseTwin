from types import SimpleNamespace

from core.models import Room
from core import service_furniture_review as review


def test_furniture_review_tries_mixed_island_before_repeating_wall_only_options(monkeypatch):
    room = Room.model_validate({
        "walls": [{"wall_id": "w1", "start": [0, 0], "end": [6, 0],
                   "scanned": {"length_m": 6, "height_m": 2.4}}],
    })
    project = {"scene_state": {"placements": []}}
    polygon = [(0, 0), (6, 0), (6, 5), (0, 5)]
    base = {"area": [polygon], "walls": [{"wall_id": "w1", "roles": ["tall"]}]}
    wall = {**base, "layout": "straight"}
    island = {**base, "layout": "island", "island": True, "island_shape": "rectangle",
              "island_function": "mixed", "island_size_mm": [2700, 700]}
    items = {
        ident: {"placement": True, "body": {"xz": at, "yaw": 0., "w": 1., "d": .7, "y0": 0., "y1": .75}}
        for ident, at in (("table", [3, 1]), ("chair", [4, 3]))
    }
    monkeypatch.setattr(review, "review_items", lambda *_: items)
    service = SimpleNamespace(
        _essential_specs=lambda room, project, template, apps, walls:
            ({**wall, **template, "appliance_first": True, "index": index} for index in range(20)),
        _candidate_placements=lambda *_: [],
        _obstacles=lambda *_: [],
    )

    def try_candidate(spec):
        moved = {move["object_id"] for move in spec.get("furniture_moves", [])}
        removed = set(spec.get("furniture_hide") or [])
        if spec["layout"] == "island" and "table" in moved | removed:
            return {"q": project, "spec": spec}, None
        return None, "no layout"

    moved, cleared, _ = review.review_search(service, room, project, base, {}, ["w1"],
                                             [(wall, "no layout"), (island, "table blocks aisle")], try_candidate)
    assert moved["spec"]["island_function"] == "mixed"
    assert [move["object_id"] for move in moved["spec"]["furniture_moves"]] == ["table"]
    assert "furniture_hide" not in moved["spec"]
    assert cleared["spec"]["furniture_hide"] == ["table"]
