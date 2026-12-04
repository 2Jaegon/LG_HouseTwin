"""도면만으로 만든 집의 욕실에 기본 설비를 놓는다 (도면 기호를 AI가 잘못 읽어서 기호 대신 규칙으로 놓는다).

- 욕조: 긴 쪽 2.1 m, 짧은 쪽 1.4 m 이상일 때. 문에서 먼 끝 벽에 짧은 쪽을 가로질러.
  변기·세면대는 문에서 먼 긴 벽에 등을 대고 욕조 옆부터 문 쪽으로. 문짝이 열리는 자리는 비운다. 자리가 없으면 뺀다.
- 욕조가 없는 작은 욕실: 문에서 먼 끝 벽에 변기와 세면대를 나란히.
모델 등(물탱크 쪽)은 local +z: 평면에서 (−sin yaw, cos yaw) 쪽 (glb.py _quat_y와 build_furniture.py).
"""
from __future__ import annotations

import math

from core.models import BBox, Room, RoomObject

from worker.plan_spaces import _names_by_cell
from worker.rooms import find_rooms

BATH_WORDS = ("욕실", "화장실")
INSET_M = 0.06            # 벽 가운데 줄에서 벽 안쪽 면까지 (안쪽 벽 두께 반 + 여유)
DOOR_CLEAR_M = 0.85       # 문짝이 열리는 줄이면 문이 난 끝에서 이만큼은 비운다
DOOR_HALF_M = 0.4         # 문 폭 반
SIDE_M = 0.05             # 작은 욕실에서 변기를 옆 벽에서 띄우는 거리
TUB = (1.7, 0.55, 0.75)   # 욕조 최대 폭, 높이, 깊이
TUB_MIN = (2.1, 1.4)      # 욕조를 놓을 욕실 최소 (긴 쪽, 짧은 쪽)
TOILET = (0.4, 0.78, 0.7)
BASIN = (0.6, 0.85, 0.45)  # 세면대(하부장): sink 모델을 줄여 쓴다
GAP_M = 0.15


def _obj(n: int, cat: str, size, x: float, y: float, back) -> RoomObject:
    """평면 (x, y)에 놓고 등을 back(단위 벡터) 쪽 벽에 댄다"""
    w, h, d = size
    yaw = math.atan2(-back[0], back[1])
    return RoomObject(object_id=f"fx{n}", category=cat, bbox_m=BBox(w=round(w, 3), h=h, d=d),
                      position=(round(x, 3), round(h / 2, 3), round(y, 3)), yaw_rad=round(yaw, 4))


def _bath(poly, doors, n0: int) -> list[RoomObject]:
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x0, x1, y0, y1 = min(xs) + INSET_M, max(xs) - INSET_M, min(ys) + INSET_M, max(ys) - INSET_M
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


def bath_fixtures(room: Room) -> Room:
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
        objects += _bath(c["polygon"], doors, len(objects) + 1)
    return room.model_copy(update={"objects": objects}) if len(objects) != len(room.objects) else room
