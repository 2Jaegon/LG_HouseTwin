"""스캔 구역(Section_grp) 이름 → room.json labels. RoomPlan은 방마다 구역 라벨과 가운데 점을 준다.

UGScan 내보내기: /RoomPlan/Section_grp/<라벨><번호>(Xform, 이동값 = 구역 가운데). 라벨은 RoomPlan
CapturedRoom.Section.Label(livingRoom, bedroom, bathroom, kitchen, diningRoom, unidentified).
"""
import pytest
from pxr import Gf, Sdf, UsdGeom, UsdUtils

from core import config
from worker.converter import convert_usdz
from worker.fixtures import DEMO_ROOM, build_stage


def _with_sections(tmp_path, sections, **kw):
    usdc = tmp_path / "room.usdc"
    st = build_stage(usdc, boxes=DEMO_ROOM, **kw)
    for name, (x, y, z) in sections:
        xf = UsdGeom.Xform.Define(st, f"/Room/Section_grp/{name}")
        xf.AddTranslateOp().Set(Gf.Vec3d(x, y, z))
        UsdGeom.Xform.Define(st, f"/Room/Section_grp/{name}/{name}_centerTop").AddTranslateOp().Set(Gf.Vec3d(0, 1.4, 0))
    st.GetRootLayer().Save()
    out = tmp_path / "room.usdz"
    assert UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(str(usdc)), str(out))
    return convert_usdz(out)


def test_section_names_become_korean_room_labels(tmp_path):
    r = _with_sections(tmp_path, [("livingRoom0", (3.4, 0.3, 2.4)), ("kitchen0", (1.0, 0.3, 0.8)),
                                  ("bedroom0", (9.0, 0.3, 1.0)), ("bedroom1", (9.0, 0.3, 3.0))])
    got = sorted((l.text, l.at) for l in r.labels)
    assert got == sorted([("거실", (3.4, 2.4)), ("주방", (1.0, 0.8)), ("침실", (9.0, 1.0)), ("침실", (9.0, 3.0))])


def test_unidentified_section_gives_no_label(tmp_path):
    r = _with_sections(tmp_path, [("unidentified0", (2.0, 0.3, 2.0)), ("bathroom0", (4.0, 0.3, 1.0))])
    assert [l.text for l in r.labels] == ["욕실"]


def test_sections_follow_units(tmp_path):
    r = _with_sections(tmp_path, [("diningRoom0", (240.0, 30.0, 120.0))], meters_per_unit=0.01)
    assert [(l.text, l.at) for l in r.labels] == [("식당", (2.4, 1.2))]


def test_real_scan_section_is_unidentified():
    r = convert_usdz(config.ROOT / "data" / "samples" / "ugscan_2026-11-18.usdz")
    assert r.labels == []


def test_scan_labels_name_the_rooms(tmp_path):
    from worker.rooms import find_rooms, name_rooms
    r = _with_sections(tmp_path, [("livingRoom0", (2.6, 0.3, 1.8))])
    rooms, _ = find_rooms(r.walls)
    assert [x["name"] for x in name_rooms(rooms, [], r.labels)] == ["거실"]
