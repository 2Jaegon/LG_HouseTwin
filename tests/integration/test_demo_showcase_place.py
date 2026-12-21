"""시연 순서 그대로: 벽에 붙인 상자 둘 사이 틈에 가상 세탁기(DEMO-WM-01)를 화면에서 놓았을 때의 판정.

화면이 부르는 Service.place_at(벽 붙이기 켬)을 그대로 쓴다. 저장소는 임시 폴더.
"""
import copy
import math

import pytest
from core import config
from core.models import Room
from core.service import Service

SKU, W = "DEMO-WM-01", 284


def home(tmp_path, gap_mm):
    svc = Service(storage=tmp_path / f"st{gap_mm}")
    svc._rebuild = lambda pid: {"scene_state": copy.deepcopy(svc.get_project(pid)["scene_state"])}
    pid = svc.create_project_from_usdz((config.ROOT / "data/samples/synthetic_room.usdz").read_bytes(), "s.usdz")["project_id"]
    pts = [[0, 0], [4, 0], [4, 3], [0, 3]]
    half, bw, bd, bh = gap_mm / 2000, 0.5, 0.4, 0.6
    room = Room.model_validate(dict(
        walls=[dict(wall_id=f"w{i}", start=a, end=b, scanned=dict(length_m=math.dist(a, b), height_m=2.4))
               for i, (a, b) in enumerate(zip(pts, pts[1:] + pts[:1]))], floor=pts,
        objects=[dict(object_id=f"box{i}", category="storage", bbox_m=dict(w=bw, h=bh, d=bd),
                      position=[2 + s * (half + bw / 2), bh / 2, 0.1 + bd / 2]) for i, s in enumerate((-1, 1))]))
    svc._save_room(pid, room)
    return svc, pid


@pytest.mark.slow
@pytest.mark.parametrize("gap_mm,verdict,codes", [
    (W + 62, "fit", set()),                       # 양옆 스캔 여유 30 mm씩이 남는다
    (W + 58, "conditional", {"tight"}),           # 들어가지만 여유가 모자란다
    (W - 2, "no_fit", {"overlaps_object"}),       # 상자보다 틈이 좁다
])
def test_dropping_the_virtual_washer_between_two_boxes(tmp_path, monkeypatch, gap_mm, verdict, codes):
    monkeypatch.setenv("FIT_SCANNED_MAX_CONDITIONAL", "0")
    svc, pid = home(tmp_path, gap_mm)
    placed = svc.place_at(pid, SKU, [2.0, 0.5], 0.0)["placement"]
    assert placed["verdict"] == verdict, placed["reasons"]
    assert {r["code"] for r in placed["reasons"]} == codes
    assert placed["wall_id"] == "w0" and placed["center_xz"][0] == pytest.approx(2.0)
    assert placed["size_m"] == pytest.approx([0.284, 0.487, 0.329])
    if verdict != "fit":
        assert {r["ref"] for r in placed["reasons"]} == {"box0", "box1"}
