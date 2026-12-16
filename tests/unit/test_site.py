"""가전 자리 실측 (docs/superpowers/specs/2026-12-09-site-measure-design.md): 잰 자리만 벽이 움직이고, 나머지는 그대로."""
import math

import pytest

from core.models import Opening, Room, ScannedDims, Wall
from recommender.site import SiteError, apply_site, apply_sites, find_site, settle, site_at


def W(wid, a, b, h=2.4):
    return Wall(wall_id=wid, start=a, end=b, thickness_m=0.1, scanned=ScannedDims(length_m=round(math.dist(a, b), 3), height_m=h))


def niche_room(openings=()):
    """4 x 3 m 방(y > 0이 방 안). 아래 벽 x 1~2 사이에 깊이 0.7 m 벽감(냉장고 자리)이 파여 있다."""
    return Room(walls=[
        W("a", (0, 0), (1, 0)),
        W("nl", (1, 0), (1, -0.7)),
        W("nb", (1, -0.7), (2, -0.7)),
        W("nr", (2, -0.7), (2, 0)),
        W("b", (2, 0), (4, 0)),
        W("c", (4, 0), (4, 3)),
        W("d", (4, 3), (0, 3)),
        W("e", (0, 3), (0, 0)),
    ], openings=list(openings))


FRIDGE = (1.5, -0.3)


def entry(room, at=FRIDGE, **mm):
    s = find_site(room, at)
    return {"back": s.back, "left": s.left, "right": s.right, "center": list(at), **mm}


def same(a: Wall, b: Wall) -> bool:
    return a.model_dump() == b.model_dump()


def test_finds_the_niche_with_its_inside_width_depth_and_height():
    s = find_site(niche_room(), FRIDGE)
    assert (s.back, s.left, s.right, s.niche) == ("nb", "nl", "nr", True)
    assert s.w_m == pytest.approx(0.9)   # 측벽 안쪽 면 사이
    assert s.d_m == pytest.approx(0.7)   # 뒷벽 면 ~ 방 쪽 벽면
    assert s.h_m == pytest.approx(2.4)


def test_plain_wall_span_runs_corner_to_corner_and_has_no_depth():
    s = find_site(niche_room(), (3.6, 1.5))
    assert (s.back, s.left, s.right, s.niche) == ("c", "b", "d", False)
    assert s.w_m == pytest.approx(2.9)
    assert s.d_m is None


def test_niche_width_moves_both_sides_half_and_keeps_walls_joined():
    room = niche_room()
    out = apply_site(room, entry(room, w_mm=950))
    s = find_site(out, FRIDGE)
    assert s.w_m == pytest.approx(0.95)
    assert s.d_m == pytest.approx(0.7)
    before, after = {w.wall_id: w for w in room.walls}, {w.wall_id: w for w in out.walls}
    for wid in ("c", "d", "e"):
        assert same(before[wid], after[wid]), wid
    assert after["nl"].start[0] == pytest.approx(0.975) and after["nr"].start[0] == pytest.approx(2.025)  # 가운데는 그대로
    # 옮긴 측벽 양끝에 붙어 있던 벽은 제 줄을 따라 늘거나 줄었을 뿐 틈이 없다
    assert after["a"].end == pytest.approx(after["nl"].start)
    assert after["nl"].end == pytest.approx(after["nb"].start)
    assert after["nb"].end == pytest.approx(after["nr"].start)
    assert after["nr"].end == pytest.approx(after["b"].start)
    assert after["a"].start == before["a"].start and after["b"].end == before["b"].end


def test_wall_span_width_moves_one_side_only():
    room = niche_room()
    out = apply_site(room, entry(room, at=(3.6, 1.5), w_mm=2950))
    moved = [w.wall_id for w in out.walls if not same(w, room.wall(w.wall_id))]
    assert "b" in moved and "d" not in moved  # 짧은 쪽(b) 한쪽만


def test_depth_moves_the_back_wall_and_the_sides_follow():
    room = niche_room()
    out = apply_site(room, entry(room, d_mm=750))
    s = find_site(out, FRIDGE)
    assert s.d_m == pytest.approx(0.75)
    assert s.w_m == pytest.approx(0.9)
    after = {w.wall_id: w for w in out.walls}
    assert after["nb"].start[1] == pytest.approx(-0.75)
    assert after["nl"].end == pytest.approx(after["nb"].start)
    assert after["nr"].start == pytest.approx(after["nb"].end)


def test_height_changes_only_the_niche_walls():
    room = niche_room()
    out = apply_site(room, entry(room, h_mm=2300))
    hs = {w.wall_id: (w.measured.height_m if w.measured else None) for w in out.walls}
    assert hs["nb"] == hs["nl"] == hs["nr"] == pytest.approx(2.3)
    assert hs["a"] is None and hs["c"] is None
    assert find_site(out, FRIDGE).h_m == pytest.approx(2.3)


def test_door_on_a_wall_that_slides_stays_where_it_is():
    room = niche_room([Opening(opening_id="o1", type="door", wall_id="b", offset_m=1.0, width_m=0.8, height_m=2.0)])
    out = apply_site(room, entry(room, w_mm=950))
    b = next(w for w in out.walls if w.wall_id == "b")
    door = out.openings[0]
    assert b.start[0] == pytest.approx(2.025)
    assert b.start[0] + door.offset_m == pytest.approx(3.0)  # 문 왼쪽 끝은 그대로 x = 3


def test_room_corner_span_can_be_measured_too():
    room = niche_room()
    out = apply_site(room, entry(room, at=(3.6, 1.5), w_mm=2950))
    assert find_site(out, (3.6, 1.5)).w_m == pytest.approx(2.95)


def test_depth_is_refused_where_there_is_no_niche():
    room = niche_room()
    with pytest.raises(SiteError):
        apply_site(room, entry(room, at=(3.6, 1.5), d_mm=800))


def test_values_far_from_the_drawing_are_refused():
    room = niche_room()
    with pytest.raises(SiteError):
        apply_site(room, entry(room, w_mm=3000))  # 0.9 m 자리를 3 m라고 하면 다른 벽을 뚫는다


def test_sites_whose_walls_are_gone_are_skipped_and_reported():
    room = niche_room()
    e = {**entry(room, w_mm=950), "right": "gone"}
    out, stale = apply_sites(room, [e])
    assert out == room and stale == [e]


def test_deep_niche_still_picks_the_back_wall_behind_the_fridge():
    """벽감을 깊게 재면 옆벽이 더 가까워져도, 냉장고 뒤쪽(앞 방향 반대) 벽을 뒷벽으로 본다."""
    room = niche_room()
    out = apply_site(room, entry(room, w_mm=1150, d_mm=950))
    assert find_site(out, FRIDGE).back == "nl"  # 가장 가까운 벽만 보면 틀린다
    s = find_site(out, FRIDGE, yaw=math.pi / 2)
    assert (s.back, s.niche) == ("nb", True) and s.w_m == pytest.approx(1.15) and s.d_m == pytest.approx(0.95)


def test_no_wall_behind_and_point_walls_give_no_site():
    room = niche_room()
    dot = room.model_copy(update={"walls": [*room.walls, W("dot", (1.5, -0.7), (1.5, -0.7))]})
    assert find_site(dot, FRIDGE, yaw=math.pi / 2).back == "nb"  # 길이 0인 벽에 걸려 넘어지지 않는다
    assert find_site(room, (2.0, 5.0), yaw=-math.pi / 2) is None  # 뒤쪽에 벽이 없으면 아무 벽이나 고르지 않는다


def test_measured_site_is_found_at_a_point_inside_it():
    room = niche_room()
    e = entry(room, w_mm=950)
    out, _ = apply_sites(room, [e])
    assert site_at(out, [e], (1.5, -0.3)) is e
    assert site_at(out, [e], (3.0, 1.5)) is None


def test_settle_moves_a_lone_appliance_to_the_middle_of_the_niche():
    room = niche_room()
    e = entry(room, at=(1.4, -0.4), w_mm=950)
    out = apply_site(room, e)
    x, y = settle(out, e, (1.4, -0.4), half_w=0.45)
    assert (x, y) == (pytest.approx(1.5), pytest.approx(-0.4))  # 벽감 가운데로, 깊이 쪽은 그대로


def test_settle_keeps_a_wall_span_appliance_where_it_is_unless_a_side_wall_cuts_in():
    room = niche_room()
    e = entry(room, at=(3.6, 1.5), w_mm=2650)
    out = apply_site(room, e)
    s = find_site(out, (3.6, 1.5), "c")
    assert settle(out, e, (3.6, 1.5), half_w=0.45) == (pytest.approx(3.6), pytest.approx(1.5))  # 벽 구간은 가운데로 끌지 않는다
    y0 = out.wall("c").start[1]  # u는 뒷벽 시작점부터 잰다
    assert out.wall("b").start[1] == pytest.approx(0.25)  # 붙은 벽이 적은 아래 옆벽이 올라왔다
    x, y = settle(out, e, (3.6, 0.4), half_w=0.45)  # 올라온 옆벽에 걸친 가전
    assert (x, y) == (pytest.approx(3.6), pytest.approx(y0 + s.u0 + 0.45))  # 옆벽 안으로 딱 그만큼만 민다


def test_guide_marks_where_to_measure_inside_the_niche():
    from recommender.site import guide
    room = niche_room()
    g = guide(room, find_site(room, FRIDGE), FRIDGE)
    assert [x["key"] for x in g] == ["w_mm", "h_mm", "d_mm"]
    w, h, d = g
    assert w["xz"][0] == pytest.approx(1.5) and -0.7 < w["xz"][1] < 0  # 옆벽 사이 가운데, 벽감 안
    assert h["y"] > w["y"]  # 높이는 위쪽에
    assert abs(h["xz"][0] - w["xz"][0]) >= 0.3  # 위에서 봐도 폭 글자와 겹치지 않게 옆으로
    assert d["xz"][0] < 1.2 and -0.7 < d["xz"][1] < 0  # 깊이는 옆벽 따라


def test_guide_on_open_wall_has_only_height():
    from recommender.site import guide
    room = niche_room()
    at = (3.0, 0.4)
    s = find_site(room, at, yaw=math.pi / 2)
    keys = [x["key"] for x in guide(room, s, at)]
    assert "d_mm" not in keys and "h_mm" in keys


def test_measuring_the_shown_width_keeps_the_walls():
    # 화면에는 mm로 반올림해 보인다. 고객이 같은 값을 재 넣으면 벽을 옮기지 않는다 (옮길 수 없는 벽이어도 저장돼야 최종 판정이 된다)
    room = niche_room()
    walls = {w.wall_id: w for w in room.walls}
    walls["nr"] = W("nr", (2.0004, -0.7), (2.0004, 0))
    walls["nb"] = W("nb", (1, -0.7), (2.0004, -0.7))
    walls["b"] = W("b", (2.0004, 0), (4, 0))
    room = room.model_copy(update={"walls": list(walls.values())})
    after = apply_site(room, entry(room, w_mm=900))  # 안쪽 폭 900.4 mm
    assert same(after.wall("nr"), room.wall("nr")) and same(after.wall("nl"), room.wall("nl"))
