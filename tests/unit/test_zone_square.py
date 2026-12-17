"""영역 꺾이는 곳 직각 보정: 집 벽 방향에서 조금(3° 안) 어긋난 변만 벽 방향으로 펴고, 일부러 비스듬한 변은 둔다."""
import math

from core.zone_square import house_angle, square_zone


def angle_at(poly, i):
    a, b, c = poly[i - 1], poly[i], poly[(i + 1) % len(poly)]
    u, v = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
    return math.degrees(math.acos((u[0] * v[0] + u[1] * v[1]) / (math.hypot(*u) * math.hypot(*v))))


def rot(p, deg):
    r = math.radians(deg)
    return [p[0] * math.cos(r) - p[1] * math.sin(r), p[0] * math.sin(r) + p[1] * math.cos(r)]


BOX_WALLS = [((0, 0), (6, 0)), ((6, 0), (6, 4)), ((6, 4), (0, 4)), ((0, 4), (0, 0))]


def test_slightly_off_quad_becomes_exact_right_angles():
    # 오른쪽 위 꼭짓점을 3 cm 비켜 찍어 89.x°가 된 사각형
    poly = [[1, 1], [4, 1], [4.03, 3], [1, 3]]
    out = square_zone(poly, BOX_WALLS)
    assert len(out) == 4
    for i in range(4):
        assert abs(angle_at(out, i) - 90) < 1e-4
    # 크기는 거의 그대로
    assert abs(out[1][0] - 4) < 0.03 and abs(out[2][1] - 3) < 0.03


def test_chamfer_and_trapezoid_edges_stay():
    # 45° 모따기가 있는 오각형: 모따기 변은 그대로, 나머지 모서리만 직각
    poly = [[0, 0], [3, 0], [3, 2], [2, 3], [0.02, 3]]
    out = square_zone(poly, BOX_WALLS)
    assert len(out) == 5
    assert abs(angle_at(out, 0) - 90) < 1e-4 and abs(angle_at(out, 4) - 90) < 1e-4
    assert abs(angle_at(out, 2) - 135) < 0.5 and abs(angle_at(out, 3) - 135) < 0.5
    # 사다리꼴(한 변 10° 기울기)은 기운 변을 펴지 않는다
    trap = [[0, 0], [4, 0], [3.3, 4], [0, 4]]
    assert square_zone(trap, BOX_WALLS) == trap


def test_rotated_house_uses_wall_direction():
    walls = [(tuple(rot(a, 20)), tuple(rot(b, 20))) for a, b in BOX_WALLS]
    assert abs(math.degrees(house_angle(walls)) - 20) < 1e-4
    poly = [rot(p, 20) for p in [[1, 1], [4, 1], [4.03, 3], [1, 3]]]
    out = square_zone(poly, walls)
    for i in range(4):
        assert abs(angle_at(out, i) - 90) < 1e-4
    # 변이 벽과 나란하다
    d = (out[1][0] - out[0][0], out[1][1] - out[0][1])
    assert abs(math.degrees(math.atan2(d[1], d[0])) - 20) < 1e-4


def test_already_square_and_no_walls_untouched():
    poly = [[1, 1], [4, 1], [4, 3], [1, 3]]
    assert square_zone(poly, BOX_WALLS) == poly
    # 벽이 없으면 x·y축 기준. 움직인 점(2, 0.03)이 따라가고 먼저 찍은 점은 그대로
    out = square_zone([[0, 0], [2, 0.03], [2, 2], [0, 2]], [])
    assert abs(out[1][1]) < 1e-9 and abs(out[1][0] - 2) < 1e-9 and out[0] == [0, 0]
