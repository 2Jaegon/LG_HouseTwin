"""도면만으로 만든 집의 욕실에 설비를 놓는다.

그림에서 찾은 기호(worker/plan_symbols.py)가 욕실 칸 안에 있으면 그 자리에 그대로 놓는다:
- 욕조 기호: 그 자리에, 짧은 쪽으로 가까운 벽에 등을 대고.
- bowl(변기·세면대 안쪽): 긴 쪽 끝에서 TOILET_REACH_M 안에 벽이 있고 그 사이에 다른 설비가 없으면 변기(물탱크가 그 벽),
  아니면 세면대(벽과 나란한 쪽, 둥글면 가장 가까운 벽). 벽을 따라선 기호 자리, 벽에서는 등을 붙인다.
기호가 하나도 없는 욕실만 아래 규칙으로 놓는다:

- 욕조: 긴 쪽 2.1 m, 짧은 쪽 1.4 m 이상일 때. 문에서 먼 끝 벽에 짧은 쪽을 가로질러.
  변기·세면대는 문에서 먼 긴 벽에 등을 대고 욕조 옆부터 문 쪽으로. 문짝이 열리는 자리는 비운다. 자리가 없으면 뺀다.
- 욕조가 없는 작은 욕실: 문에서 먼 끝 벽에 변기와 세면대를 나란히.
모델 정면은 local +z라 평면에서 (−sin yaw, cos yaw) 쪽, 등(물탱크)은 그 반대다 (glb.py _quat_y, build_furniture.py, orient.front_of).
"""
from __future__ import annotations

import math

from core.models import BBox, Room, RoomObject

from worker.plan_spaces import _names_by_cell
from worker.rooms import _inside, find_rooms

BATH_WORDS = ("욕실", "화장실")
FACE_GAP_M = 0.01         # 벽 면에서 설비 등까지 여유
DOOR_CLEAR_M = 0.85       # 문짝이 열리는 줄이면 문이 난 끝에서 이만큼은 비운다
DOOR_HALF_M = 0.4         # 문 폭 반
SIDE_M = 0.05             # 작은 욕실에서 변기를 옆 벽에서 띄우는 거리
TUB = (1.7, 0.55, 0.75)   # 욕조 최대 폭, 높이, 깊이
TUB_MIN = (2.1, 1.4)      # 욕조를 놓을 욕실 최소 (긴 쪽, 짧은 쪽)
TOILET = (0.4, 0.78, 0.7)
BASIN = (0.6, 0.85, 0.45)  # 세면대(하부장): sink 모델을 줄여 쓴다
GAP_M = 0.15
TOILET_REACH_M = 0.75     # 변기 안쪽 끝에서 물탱크 벽까지 (물탱크 + 틈)
TUB_RIM_M = 0.08          # 욕조 안쪽 기호에서 바깥 테까지
ROUND = 1.2               # bowl 긴 변/짧은 변이 이보다 작으면 둥글다 (세면대)


def yaw_with_back(back) -> float:
    """등이 back(평면 단위 벡터) 쪽을 보는 yaw. 정면 (−sin yaw, cos yaw) = −back"""
    return math.atan2(back[0], -back[1])


def _obj(n: int, cat: str, size, x: float, y: float, back) -> RoomObject:
    """평면 (x, y)에 놓고 등을 back(단위 벡터) 쪽 벽에 댄다"""
    w, h, d = size
    yaw = yaw_with_back(back)
    return RoomObject(object_id=f"fx{n}", category=cat, bbox_m=BBox(w=round(w, 3), h=h, d=d),
                      position=(round(x, 3), round(h / 2, 3), round(y, 3)), yaw_rad=round(yaw, 4))


def _bath(faces, doors, n0: int) -> list[RoomObject]:
    x0, y0, x1, y1 = faces
    along_x = (x1 - x0) >= (y1 - y0)
    # 긴 축 u, 짧은 축 v 로 계산하고 평면 (x, y)로 돌려놓는다
    (u0, u1), (v0, v1) = ((x0, x1), (y0, y1)) if along_x else ((y0, y1), (x0, x1))

    def xy(u: float, v: float) -> tuple[float, float]:
        return (u, v) if along_x else (v, u)

    L, S = u1 - u0, v1 - v0
    du = [(p[0] if along_x else p[1]) for p in doors] or [u0]
    dv = [(p[1] if along_x else p[0]) for p in doors] or [v0]
    sign = 1 if sum(du) / len(du) < (u0 + u1) / 2 else -1  # 문 → 먼 끝 방향
    far, near = (u1, u0) if sign > 0 else (u0, u1)
    vs = 1 if sum(dv) / len(dv) < (v0 + v1) / 2 else -1     # 문에서 먼 긴 벽 쪽
    wall_v = v1 if vs > 0 else v0
    out: list[RoomObject] = []
    if not (L >= TUB_MIN[0] and S >= TUB_MIN[1]):
        # 욕조가 없는 작은 욕실: 먼 끝 벽에 변기(긴 벽 쪽)와 세면대를 나란히
        if S >= SIDE_M + TOILET[0] + GAP_M + BASIN[0]:
            v = wall_v - vs * (SIDE_M + TOILET[0] / 2)
            out.append(_obj(n0, "toilet", TOILET, *xy(far - sign * TOILET[2] / 2, v), xy(sign, 0)))
            v2 = v - vs * (TOILET[0] / 2 + GAP_M + BASIN[0] / 2)
            out.append(_obj(n0 + 1, "sink", BASIN, *xy(far - sign * BASIN[2] / 2, v2), xy(sign, 0)))
        return out
    out.append(_obj(n0, "bathtub", (min(TUB[0], S), TUB[1], TUB[2]), *xy(far - sign * TUB[2] / 2, (v0 + v1) / 2), xy(sign, 0)))
    start = far - sign * (TUB[2] + GAP_M)  # 욕조 옆부터 문 쪽으로 긴 벽을 따라 채운다
    cur = {vs: start, -vs: start}          # 긴 벽 둘 (문에서 먼 쪽 먼저)
    for cat, (w, h, d) in (("toilet", TOILET), ("sink", BASIN)):
        for side in (vs, -vs):
            wv = v1 if side > 0 else v0
            lane = sorted((wv, wv - side * d))
            # 문 앞(문 폭 × 문짝 길이)과 겹치는 줄이면 문짝이 열릴 자리를 비운다
            clear = DOOR_CLEAR_M if any(min(lane[1], q + DOOR_HALF_M) - max(lane[0], q - DOOR_HALF_M) > 0.05 for q in dv) else GAP_M
            mid = cur[side] - sign * (w / 2 + GAP_M)
            if (mid - sign * w / 2 - (near + sign * clear)) * sign < 0:
                continue  # 이 벽은 문 앞까지 와 버린다
            out.append(_obj(n0 + len(out), cat, (w, h, d), *xy(mid, wv - side * d / 2), xy(0, side)))
            cur[side] = mid - sign * w / 2
            break
    return out


def _faces(poly, walls) -> tuple[float, float, float, float]:
    """욕실 칸 네 변의 벽 안쪽 면 (x0, y0, x1, y1). 칸 테두리는 벽 가운데 줄이라 그 변에 선 벽의 두께 반만큼 들어온다.
    (전에는 어느 벽이든 0.1 m 두께로 보고 0.06 m만 들여, 0.2 m 벽에 붙은 설비가 벽 속으로 40 mm 들어갔다)"""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]

    def inset(axis: int, at: float) -> float:
        on = [w.thickness_m or 0.1 for w in walls if abs(w.start[axis] - at) < 1e-3 and abs(w.end[axis] - at) < 1e-3]
        return max(on, default=0.1) / 2 + FACE_GAP_M
    return (min(xs) + inset(0, min(xs)), min(ys) + inset(1, min(ys)), max(xs) - inset(0, max(xs)), max(ys) - inset(1, max(ys)))


def _clear(box, axis: int, sign: int, face: float, others) -> bool:
    """box에서 axis(0 = x, 1 = y) 방향 sign 쪽 벽(face)까지 사이에 다른 설비 기호가 없는지"""
    lo, hi = (box[axis + 2], face) if sign > 0 else (face, box[axis])
    o = 1 - axis
    return not any(min(q[o + 2], box[o + 2]) - max(q[o], box[o]) > 0.02 and min(q[axis + 2], hi) - max(q[axis], lo) > 0.02
                   for q in others if q is not box)


def _from_symbols(faces, syms, n0: int) -> list[RoomObject]:
    """syms: [(kind, x0, y0, x1, y1)] m. 기호 자리에 설비를 놓는다. faces = 칸 네 변의 벽 안쪽 면"""
    fx0, fy0, fx1, fy1 = faces
    face = {(0, -1): fx0, (0, 1): fx1, (1, -1): fy0, (1, 1): fy1}
    boxes = [s[1:] for s in syms]
    out: list[RoomObject] = []

    def gap(b, axis: int, sign: int) -> float:
        return face[(axis, sign)] - b[axis + 2] if sign > 0 else b[axis] - face[(axis, sign)]

    def put(cat: str, size, b, axis: int, sign: int):
        """axis 쪽 벽(sign)에 등을 대고, 벽을 따라선 기호 가운데에"""
        w, h, d = size
        c = [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]
        c[axis] = face[(axis, sign)] - sign * d / 2
        back = (sign, 0) if axis == 0 else (0, sign)
        out.append(_obj(n0 + len(out), cat, size, c[0], c[1], back))

    for kind, *b in syms:
        b = tuple(b)
        box = next(q for q in boxes if q == b)
        wx, wy = b[2] - b[0], b[3] - b[1]
        long_axis, short_axis = (0, 1) if wx >= wy else (1, 0)
        if kind == "bathtub":
            sign = min((-1, 1), key=lambda s: gap(b, short_axis, s))
            L, S = max(wx, wy) + 2 * TUB_RIM_M, min(wx, wy) + 2 * TUB_RIM_M
            put("bathtub", (round(L, 3), TUB[1], round(S, 3)), b, short_axis, sign)
            continue
        if max(wx, wy) / max(min(wx, wy), 1e-6) >= ROUND:
            ends = [s for s in (-1, 1) if gap(b, long_axis, s) <= TOILET_REACH_M and _clear(box, long_axis, s, face[(long_axis, s)], boxes)]
            if ends:
                put("toilet", TOILET, b, long_axis, min(ends, key=lambda s: gap(b, long_axis, s)))
                continue
            put("sink", BASIN, b, short_axis, min((-1, 1), key=lambda s: gap(b, short_axis, s)))
            continue
        axis, sign = min(((a, s) for a in (0, 1) for s in (-1, 1)), key=lambda k: gap(b, *k))
        put("sink", BASIN, b, axis, sign)
    return out


def bath_fixtures(room: Room, symbols=()) -> Room:
    rooms, _ = find_rooms(room.walls)
    names = _names_by_cell(room, rooms)
    by_id = {w.wall_id: w for w in room.walls}
    objects = list(room.objects)
    for c in rooms:
        if not any(w in n for n in names.get(c["room_id"], []) for w in BATH_WORDS):
            continue
        doors = []
        for o in room.openings:
            w = by_id.get(o.wall_id)
            if o.type != "door" or w is None or o.wall_id not in c["wall_ids"]:
                continue
            L = math.dist(w.start, w.end) or 1
            u = o.offset_m + o.width_m / 2
            doors.append((w.start[0] + (w.end[0] - w.start[0]) * u / L, w.start[1] + (w.end[1] - w.start[1]) * u / L))
        mine = [s for s in symbols if _inside(((s[1] + s[3]) / 2, (s[2] + s[4]) / 2), c["polygon"])]
        faces = _faces(c["polygon"], [by_id[i] for i in c["wall_ids"] if i in by_id])
        objects += _from_symbols(faces, mine, len(objects) + 1) if mine else _bath(faces, doors, len(objects) + 1)
    return room.model_copy(update={"objects": objects}) if len(objects) != len(room.objects) else room
