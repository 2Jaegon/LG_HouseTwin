"""웹이 끄는 동안 정하는 창·문 자리(apps/web/js/wallmove.js slideOpening)가 서버 resize_opening(offset_m)과 같은지."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from core.models import Opening, Room, ScannedDims, Wall
from worker.tidy import resize_opening

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "apps/web/js/wallmove.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


def wall(wid, a, b, t=0.2):
    return Wall(wall_id=wid, start=a, end=b, thickness_m=t, scanned=ScannedDims(length_m=1.0, height_m=2.4))


def op(oid, wid, off, width, kind="window"):
    return Opening(opening_id=oid, type=kind, wall_id=wid, offset_m=off, width_m=width, height_m=1.2, sill_m=0.9)


# 6 × 4 m 방, 아래 벽 가운데에 칸막이(T자)가 닿아 있고 창 둘
ROOM = Room(source="floorplan_image", walls=[wall("w1", (0, 0), (6, 0)), wall("w2", (6, 0), (6, 4)), wall("w3", (6, 4), (0, 4)),
                                             wall("w4", (0, 4), (0, 0)), wall("w5", (3.0, 0), (3.0, 2.5), 0.1)],
            openings=[op("win1", "w1", 0.4, 1.2), op("win2", "w1", 4.0, 1.0), op("d1", "w3", 2.0, 0.9, "door")])
TARGETS = [-1, 0, 0.3, 1.0, 1.7, 1.9, 2.4, 3.2, 3.5, 4.2, 5.5, 9]


def js_slide(oid, targets):
    walls = [{"wall_id": w.wall_id, "start": list(w.start), "end": list(w.end), "thickness_m": w.thickness_m} for w in ROOM.walls]
    ops = [o.model_dump(include={"opening_id", "wall_id", "offset_m", "width_m"}) for o in ROOM.openings]
    code = f"""
import {{ slideOpening }} from {json.dumps(JS.as_uri())};
const walls = {json.dumps(walls)}, ops = {json.dumps(ops)}, o = ops.find((q) => q.opening_id === {json.dumps(oid)});
console.log(JSON.stringify({json.dumps(targets)}.map((t) => slideOpening(o, t, walls, ops))));
"""
    r = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(r.stdout)


@pytest.mark.parametrize("oid", ["win1", "win2", "d1"])
def test_web_slide_matches_server(oid):
    got = js_slide(oid, TARGETS)
    for t, g in zip(TARGETS, got):
        want = next(o for o in resize_opening(ROOM, oid, offset_m=t).openings if o.opening_id == oid).offset_m
        assert g == pytest.approx(want, abs=1e-3), (oid, t)
