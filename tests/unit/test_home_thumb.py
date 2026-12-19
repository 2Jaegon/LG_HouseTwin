"""'최근에 만든 집' 카드 그림: 집 데이터로 바로 그려서, 이 브라우저에서 연 적이 없어도 집 모양이 보인다."""
import re
from pathlib import Path

from core.models import Room
from worker.home_thumb import thumb_svg

ROOT = Path(__file__).resolve().parents[2]


def wall(i, a, b, h=2.4):
    n = ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
    return {"wall_id": i, "start": a, "end": b, "thickness_m": 0.15, "scanned": {"length_m": n, "height_m": h}}


def house(**extra):
    """방 둘짜리 집: 바깥 벽 넷 + 가운데 벽 하나"""
    return Room(walls=[wall("w1", [0, 0], [8, 0]), wall("w2", [8, 0], [8, 5]), wall("w3", [8, 5], [0, 5]),
                       wall("w4", [0, 5], [0, 0]), wall("mid", [4, 0], [4, 5])], **extra)


def polys(svg, kind):
    """그 종류(class)로 그린 다각형들의 꼭짓점"""
    out = []
    for d in re.findall(rf'<path class="{kind}" d="([^"]*)"', svg):
        for ring in d.split("M")[1:]:
            n = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", ring)]
            out.append(list(zip(n[::2], n[1::2])))
    return out


def test_whole_house_fills_the_card_without_being_cut():
    for room in (house(), Room.model_validate_json((ROOT / "data/samples/ugscan_2026-11-18.room.json").read_text(encoding="utf-8"))):
        svg = thumb_svg(room)
        w, h = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups())
        assert w * 3 == h * 4  # 카드 그림 칸이 4:3이라 잘리지 않는다
        pts = [p for k in ("floor", "wall", "wall2", "top", "thing") for poly in polys(svg, k) for p in poly]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        assert min(xs) >= 0 and max(xs) <= w and min(ys) >= 0 and max(ys) <= h
        assert max((max(xs) - min(xs)) / w, (max(ys) - min(ys)) / h) > 0.85


def test_inner_wall_is_drawn_and_a_door_leaves_a_gap():
    closed = polys(thumb_svg(house()), "top")
    door = {"opening_id": "d1", "type": "door", "wall_id": "mid", "offset_m": 2, "width_m": 0.9, "height_m": 2.1}
    assert len(closed) == 5
    assert len(polys(thumb_svg(house(openings=[door])), "top")) == 6  # 가운데 벽이 문에서 둘로 나뉜다


def test_window_is_marked_on_its_wall():
    win = {"opening_id": "o1", "type": "window", "wall_id": "w1", "offset_m": 2, "width_m": 2, "height_m": 1.2, "sill_m": 0.9}
    assert not polys(thumb_svg(house()), "glass")
    assert len(polys(thumb_svg(house(openings=[win])), "glass")) == 1


def test_furniture_and_placed_products_are_drawn():
    sofa = {"object_id": "o1", "category": "sofa", "bbox_m": {"w": 2, "h": 0.8, "d": 0.9}, "position": [2, 0.4, 2], "yaw_rad": 0}
    fridge = {"sku": "X", "center_xz": [6, 1], "size_m": [0.9, 1.8, 0.7], "yaw_rad": 0}
    assert not polys(thumb_svg(house()), "thing")
    assert polys(thumb_svg(house(objects=[sofa])), "thing")
    assert polys(thumb_svg(house(), {"placements": [fridge]}), "lg")


def test_nothing_to_draw_no_picture():
    assert thumb_svg(Room(walls=[])) is None
    assert thumb_svg(Room(walls=[wall("w", [1, 1], [1, 1])])) is None  # 길이 없는 벽뿐


def test_scan_without_walls_still_shows_its_furniture():
    """벽을 못 읽은 스캔도 가구 자리는 보인다 (실제로 벽 0·가구 26개인 집이 있다)"""
    sofa = {"object_id": "o1", "category": "sofa", "bbox_m": {"w": 2, "h": 0.8, "d": 0.9}, "position": [2, 0.4, 2], "yaw_rad": 0}
    assert polys(thumb_svg(Room(walls=[], objects=[sofa])), "thing")


def test_furniture_in_a_turned_home_is_not_outlined_piece_by_piece():
    sofa = {"object_id": "o1", "category": "sofa", "bbox_m": {"w": 2, "h": 0.8, "d": 0.9}, "position": [2, 0.4, 2], "yaw_rad": 0.5}
    svg = thumb_svg(house(objects=[sofa]))
    assert not polys(svg, "thing") and len(polys(svg, "thing3")) > 1  # 테두리 없는 조각들이 이어져 한 덩이로 보인다


def test_wall_behind_never_covers_the_furniture_in_front_of_it():
    """뒷벽에 바짝 붙인 긴 장을 벽 조각이 파먹으면 안 된다: 그린 차례가 벽 옆면 → 장 윗면이어야 한다."""
    long = {"object_id": "o1", "category": "storage", "bbox_m": {"w": 3.6, "h": 0.9, "d": 0.6}, "position": [2, 0.45, 0.4], "yaw_rad": 0}
    near = {"object_id": "o2", "category": "storage", "bbox_m": {"w": 3.6, "h": 0.9, "d": 0.6}, "position": [2, 0.45, 4.6], "yaw_rad": 0}
    svg = thumb_svg(house(objects=[long, near]))
    order = re.findall(r'<path class="(\w+)" d="([^"]*)"', svg)
    n = [i for i, (c, _) in enumerate(order) if c == "thing"]
    assert len(n) == 2  # 곧은 가구는 조각내지 않는다
    back, front = [i for i, (c, _) in enumerate(order) if c == "wall"][0], [i for i, (c, _) in enumerate(order) if c == "wall"][-1]
    assert back < n[0] and n[1] < front  # 뒷벽은 장보다 먼저, 앞벽은 장보다 나중에
