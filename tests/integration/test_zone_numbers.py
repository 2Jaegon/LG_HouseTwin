"""침실·방 번호 (지예 12-14): 오른쪽 위부터 1번, 나중에 더한 것은 다음 번호, 앞 번호를 지우면 뒤 번호가 당겨진다.
사람이 직접 붙인 이름(아이방 등)은 그대로 두고 번호도 세지 않는다."""
import importlib.util
from pathlib import Path

import pytest

from core.service import Service
from worker.rooms import reading_order

_spec = importlib.util.spec_from_file_location("zone_numbers_fixture", Path(__file__).with_name("test_spaces_builtin.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


@pytest.fixture
def env(tmp_path):
    svc = Service(storage=tmp_path / "st")
    plan = _mod.rect(8000, 4500, [{"type": "door", "wall": 3, "offset_mm": 600, "width_mm": 900}])
    pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", "z.png", reader=lambda *a: plan)["project_id"]
    for z in svc.list_zones(pid):
        svc.delete_zone(pid, z["zone_id"])
    return svc, pid


def names(svc, pid):
    return {z["zone_id"]: z["name"] for z in svc.list_zones(pid)}


def test_reading_order_starts_top_right_row_by_row():
    polys = [box(0, 0, 2, 2), box(5, 0.4, 7, 2), box(0, 3, 2, 5), box(5, 3, 7, 5)]  # 위 줄 둘(높이 차 0.4 m), 아래 줄 둘
    assert reading_order(polys) == [1, 0, 3, 2]


def test_bedrooms_are_numbered_in_order_and_pull_up_when_an_earlier_one_goes(env):
    svc, pid = env
    a, b, c = (svc.create_zone(pid, "bedroom", box(x, 0, x + 1.5, 1.5))["zone_id"] for x in (0, 2, 4))
    assert [names(svc, pid)[z] for z in (a, b, c)] == ["침실 1", "침실 2", "침실 3"]
    svc.delete_zone(pid, a)
    assert [names(svc, pid)[z] for z in (b, c)] == ["침실 1", "침실 2"]
    d = svc.create_zone(pid, "bedroom", box(0, 2, 1.5, 3.5))["zone_id"]
    assert names(svc, pid)[d] == "침실 3"


def test_one_bedroom_has_no_number_and_rooms_count_apart(env):
    svc, pid = env
    a = svc.create_zone(pid, "bedroom", box(0, 0, 1.5, 1.5))["zone_id"]
    r1, r2 = (svc.create_zone(pid, "room", box(x, 2, x + 1.5, 3.5))["zone_id"] for x in (0, 2))
    n = names(svc, pid)
    assert (n[a], n[r1], n[r2]) == ("침실", "방 1", "방 2")


def test_own_names_stay_and_are_not_counted(env):
    svc, pid = env
    kid = svc.create_zone(pid, "bedroom", box(0, 0, 1.5, 1.5), name="아이방")["zone_id"]
    a, b = (svc.create_zone(pid, "bedroom", box(x, 2, x + 1.5, 3.5))["zone_id"] for x in (0, 2))
    n = names(svc, pid)
    assert (n[kid], n[a], n[b]) == ("아이방", "침실 1", "침실 2")


def test_changing_purpose_moves_the_zone_to_the_other_count(env):
    svc, pid = env
    a, b, c = (svc.create_zone(pid, "bedroom", box(x, 0, x + 1.5, 1.5))["zone_id"] for x in (0, 2, 4))
    svc.update_zone(pid, a, purpose="room", name="방 1")
    n = names(svc, pid)
    assert (n[a], n[b], n[c]) == ("방", "침실 1", "침실 2")


def test_living_pieces_get_no_number(env):
    svc, pid = env
    a, b = (svc.create_zone(pid, "living", box(x, 0, x + 1.5, 1.5))["zone_id"] for x in (0, 2))
    n = names(svc, pid)
    assert not any(ch.isdigit() for ch in n[a] + n[b])
