"""선택한 주방 영역만 천장 높이가 달라져야 한다. 삼각형도 실제 오목 영역 안에 둔다."""
import json
import struct
from pathlib import Path

import pytest
from core.models import Room
from worker.glb import boxes_for_room, write_glb

ROOT = Path(__file__).resolve().parents[2]
POLY = [[1, 1], [5, 1], [5, 2], [3, 2], [3, 4], [1, 4]]


def state(height=2800):
    return {"kitchen": {"ceiling_mm": height}, "kitchen_assembly": {"zone_id": "chosen", "zone_polygon_m": POLY, "runs": []}}


def surface(s):
    from recommender.ceiling_finish import surface_for_state
    return surface_for_state(s)


def test_worker_ceiling_surface_uses_selected_polygon_not_whole_room(tmp_path):
    room = Room.model_validate_json((ROOT / "data/samples/synthetic_room.room.json").read_text())
    boxes = boxes_for_room(room, state())
    ceilings = [b for b in boxes if b["kind"] == "ceiling"]
    assert len(ceilings) == 1
    b = ceilings[0]
    assert b["extras"]["ceiling_surface"]["polygon_m"] == POLY
    assert b["extras"]["ceiling_surface"]["height_m"] == 2.8
    assert b["skip"] is True  # 외부에서 내려다보는 PNG 컷어웨이의 지붕은 숨긴다
    path = write_glb(boxes, tmp_path / "ceiling.glb")
    data = path.read_bytes()
    length = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20+length])
    node = next(n for n in doc["nodes"] if n["extras"]["kind"] == "ceiling")
    primitive = doc["meshes"][node["mesh"]]["primitives"][0]
    pos = doc["accessors"][primitive["attributes"]["POSITION"]]
    assert pos["count"] == len(POLY) and pos["min"] == [1, 2.8, 1] and pos["max"] == [5, 2.8, 4]
    assert doc["accessors"][primitive["indices"]]["count"] == (len(POLY)-2)*3
    assert node["scale"] == [1, 1, 1]


def test_surface_keeps_scan_source_and_never_invents_unknown_or_legacy_boundary():
    s = state(None)
    s["kitchen_assembly"]["runs"] = [{"run_id": "r"}]
    s["placements"] = [{"cab": {"run": {"id": "r"}, "ceiling_finish": {"ceiling":
                         {"mm": 2600, "ok": True, "origin": "scan", "confirmed": False}}}}]
    got = surface(s)
    assert got["height_m"] == 2.6 and got["origin"] == "scan" and got["confirmed"] is False
    s["placements"] = []
    assert surface(s) is None
    assert surface({"kitchen": {"ceiling_mm": 2800}}) is None
    del s["kitchen_assembly"]["zone_polygon_m"]
    assert surface(s) is None


def test_partial_unknown_wall_heights_do_not_become_a_confirmed_area_ceiling():
    s = state(None)
    s["kitchen_assembly"]["runs"] = [{"run_id":"r"}]
    s["placements"] = [{"cab":{"run":{"id":"r"},"ceiling_finish":{"ceiling":c}}} for c in
                       [{"mm":2600,"ok":True,"origin":"measured","confirmed":True},
                        {"mm":None,"ok":False,"origin":"unknown","confirmed":False}]]
    assert surface(s) is None


@pytest.mark.parametrize("poly", [[], [[1, 1], [1, 1], [1, 1]], [[1, 1], [2, 2]], [[0, 0], [1, float("nan")], [3, 0]]])
def test_invalid_boundary_cannot_create_ceiling_over_another_region(poly):
    s = state()
    s["kitchen_assembly"]["zone_polygon_m"] = poly
    assert surface(s) is None


def test_concave_triangulation_preserves_area_and_never_bridges_the_notch():
    p = surface(state())
    area = 0
    for tri in p["triangles"]:
        a, b, c = [p["polygon_m"][i] for i in tri]
        area += abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])) / 2
        x, z = [(a[i]+b[i]+c[i])/3 for i in (0, 1)]
        assert not (x > 3 and z > 2)
    assert area == pytest.approx(8)
