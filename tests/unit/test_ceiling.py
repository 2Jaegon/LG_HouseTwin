"""천장 높이 (지예, 2026-12-08): 도면만이면 기본 높이, 스캔이 있으면 스캔 벽들의 최대 높이.

스캔 최대 높이가 기본 높이 + 60 cm를 넘으면 튀는 값으로 보고 기본 높이를 쓴다. 난간·허리벽처럼 천장까지
안 닿는 낮은 벽은 잰 높이 그대로다. room.json 벽 높이가 바뀌므로 glb·웹 천장·판정이 같은 값을 본다.
"""
import pytest

from worker.converter import convert_usdz
from worker.fixtures import BoxSpec, build_usdz
from worker.glb import boxes_for_room

T = 0.10


def scanned(tmp_path, heights, extra=()):
    """4 × 3 m 방. heights = 아래·오른쪽·위·왼쪽 벽 높이 (m)"""
    spots = [((2.0, 0.0), 4.0, 0), ((4.0, 1.5), 3.0, 90), ((2.0, 3.0), 4.0, 180), ((0.0, 1.5), 3.0, 270)]
    boxes = [BoxSpec(f"Architecture/Walls/Wall{i}", (x, h / 2, z), (w, h, T), yaw)
             for i, (((x, z), w, yaw), h) in enumerate(zip(spots, heights))]
    return convert_usdz(build_usdz(tmp_path / "room.usdz", boxes=[*boxes, *extra]))


def heights(room):
    return [pytest.approx(w.scanned.height_m, abs=1e-3) for w in room.walls]


def test_full_walls_of_a_scan_reach_the_tallest_scanned_wall(tmp_path):
    room = scanned(tmp_path, [2.30, 2.45, 2.21, 2.31])
    assert heights(room) == [2.45, 2.45, 2.45, 2.45]


def test_low_wall_that_never_reached_the_ceiling_stays_low(tmp_path):
    room = scanned(tmp_path, [2.30, 2.45, 1.00, 2.31])
    assert heights(room) == [2.45, 2.45, 1.00, 2.45]


def test_a_wall_far_above_the_default_is_an_outlier_and_the_default_is_used(tmp_path):
    room = scanned(tmp_path, [2.30, 3.50, 2.31, 2.30])
    assert heights(room) == [2.4, 2.4, 2.4, 2.4]


def test_openings_do_not_stick_out_above_the_ceiling(tmp_path):
    tall = BoxSpec("Architecture/Openings/Opening0", (2.0, 1.4, 0.0), (1.0, 2.8, T), 0)
    room = scanned(tmp_path, [3.50, 3.50, 3.50, 3.50], extra=[tall])
    op = next(o for o in room.openings if o.type == "opening")
    assert op.sill_m + op.height_m <= 2.4 + 1e-6


def test_drawn_wall_tops_are_the_same_ceiling(tmp_path):
    room = scanned(tmp_path, [2.30, 2.45, 2.21, 2.31])
    tops = [b["center"][1] + b["size"][1] / 2 for b in boxes_for_room(room) if b["kind"] == "wall"]
    assert tops == [pytest.approx(2.45, abs=1e-3)] * 4
