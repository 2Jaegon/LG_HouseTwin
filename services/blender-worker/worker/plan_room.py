"""도면에서 읽은 벽·문·창(mm)을 room.json(Room)으로 바꾼다.

도면을 읽는 일(그림 → 좌표)은 core/plan_read.py가 하고, 여기는 순수 계산이다.
읽은 좌표는 조금씩 어긋나므로 벽을 곧게 펴고 모서리를 맞춘 뒤 너무 짧거나 겹친 벽을 버린다.
평면 좌표 (x, y)는 그림의 오른쪽·아래쪽이 +다 (room.json의 (x, y) = 3D (x, z)).
"""
from __future__ import annotations

import logging
import math
from typing import Literal, Optional

from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

from core.models import BBox, Opening, Room, RoomLabel, RoomObject, ScannedDims, Wall

from worker.clear_walls import clip_box
from worker.plan_dims import DimChain, fit_axis, plan_knots
from worker.joints import rejoin, split_at_joints
from worker.plan_fixtures import bath_fixtures, yaw_with_back
from worker.plan_spaces import apply_spaces, balcony_edges, cell_at, drop_shared, entry_label, name_entry, open_sealed_rooms
from worker.rooms import find_rooms
from worker.tidy import tidy_openings

log = logging.getLogger(__name__)

WALL_HEIGHT_M = 2.4        # 도면에는 천장 높이가 없다. 아파트 기준 높이
EXTERIOR_M, INTERIOR_M = 0.2, 0.1
STRAIGHTEN_DEG = 8         # 이만큼 안쪽으로 기운 벽은 가로·세로로 편다
JOIN_MM = 120              # 이 안에서 어긋난 모서리는 같은 점으로 본다
MIN_WALL_MM = 250
EXACT_MIN_WALL_MM = 30     # 코드가 맞춘 좌표는 70 mm 꺾임 같은 짧은 벽도 진짜다
MIN_OPENING_MM = 400
SIZE_RANGE_M = (1.5, 40.0)  # 집 한 변이 이 범위를 벗어나면 축척을 잘못 읽은 것
DOOR = {"height_m": 2.1, "sill_m": 0.0}
WINDOW = {"height_m": 1.2, "sill_m": 0.9}
SLIDING = {"height_m": 2.1, "sill_m": 0.0}  # 베란다로 나가는 큰 유리문
BALCONY = {"height_m": 2.1, "sill_m": 0.1}  # 발코니 바깥 통창: 바닥 0.1 m 위부터 2.2 m까지 (지예 결정 2026-12-04)
CLOSET_FRONT = {"height_m": 2.2, "sill_m": 0.0}  # 붙박이장 문 자리: 트인 자리(창틀 없음)
CLOSET_H_M = 2.2
COUNTER_H_M = 0.9          # 주방 상판 높이 (하부장 줄)
CLOSET_NAME = "붙박이장"
# 스캔 벽을 도면 치수로 맞출 때: 아이폰 LiDAR 오차(1~3 cm)보다 넉넉하되 다른 벽과 헷갈리지 않을 만큼만
MATCH_M, MATCH_RATIO = 0.08, 0.02
MIN_MATCH_WALL_M = 1.0
SAME_M = 0.005


REVIEW_KEEP_WALLS, REVIEW_SIZE_DRIFT = 0.8, 0.2  # 다시 본 결과를 받아들이는 한계: 벽 수, 집 크기 변화


class PlanWall(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float
    exterior: bool = True
    # 그림에 그려진 벽 두께 (두 면 사이). 코드가 그림에서 잰다 (worker/plan_faces.py). 없으면 바깥벽 200, 안벽 100
    thickness_mm: SkipJsonSchema[Optional[float]] = None
    counter: SkipJsonSchema[bool] = False  # 쓰지 않는다. 전에 읽어 둔 도면에 남아 있는 값 (상판에 이어진 막대를 0.9 m로 세우던 표시)


class PlanOpening(BaseModel):
    type: Literal["door", "window", "sliding_door", "balcony_window"]
    wall: int = Field(description="walls 목록에서 몇 번째 벽인지 (0부터)")
    offset_mm: float = Field(description="그 벽의 (x1, y1)에서 문·창이 시작하는 곳까지")
    width_mm: float
    # 문 경첩이 벽의 어느 끝인지(both = 양개문), 벽 (x1, y1)→(x2, y2)를 따라 서서 어느 쪽으로 열리는지. 그림에서 코드가 찾는다
    hinge: SkipJsonSchema[Literal["start", "end", "both"] | None] = None
    swing: SkipJsonSchema[Literal["left", "right"] | None] = None
    # 여는 방식: 열리는 호가 없고 문짝 두 짝만 그린 문(뒤가 방·통로)은 미닫이. 그림에서 코드가 찾는다
    operation: SkipJsonSchema[Literal["swing", "sliding"]] = "swing"
    closet: SkipJsonSchema[bool] = False  # 붙박이장 문 (창처럼 그렸지만 뒤가 얕은 수납 칸). 그림에서 코드가 찾는다
    leaves: SkipJsonSchema[int | None] = None  # 붙박이장 문 짝 수 (구분선 + 1). 그림에서 코드가 찾는다


class PlanSpace(BaseModel):
    """도면 칸 하나에 적힌 방 이름(들). x_mm·y_mm = 그 칸 안의 한 점 (벽과 같은 좌표)"""
    names: list[str] = Field(default_factory=list)
    x_mm: float
    y_mm: float


class PlanSymbol(BaseModel):
    """그림에서 찾은 기호 상자 (벽과 같은 mm 좌표). bowl = 변기나 세면대 안쪽 (worker/plan_symbols.py),
    closet = 붙박이장 문 뒤 수납 칸 (worker/plan_doors.py closet_back),
    counter = 주방 상판 띠, stove·sink = 그 안에 그린 가스레인지·개수대 (worker/plan_symbols.py counter_parts)"""
    kind: Literal["bathtub", "bowl", "closet", "counter", "stove", "sink"]
    x1: float
    y1: float
    x2: float
    y2: float


class PlanBuiltinCandidate(BaseModel):
    """도면에 적힌 붙박이장과 그려진 근거. 벽과 같은 mm 좌표이며 없는 근거는 비운다."""
    label: str = "붙박이장"
    outline_mm: list[tuple[float, float]] = Field(default_factory=list, description="장 자체 외곽 네 꼭짓점, mm. 글자만 있으면 빈 목록")
    frontline_mm: list[tuple[float, float]] = Field(default_factory=list, description="장 문 전면선 양 끝점, mm. 확인되지 않으면 빈 목록")
    anchor_mm: tuple[float, float] | None = None
    height_mm: float | None = Field(default=None, description="도면에 높이로 명시된 숫자만. 없으면 null")
    door_count: int | None = Field(default=None, description="그려진 문짝 수만. 없으면 null")
    low: bool = Field(default=False, description="낮은 장이라고 도면에 명시된 경우만 true")
    evidence: list[str] = Field(default_factory=list)


class PlanRead(BaseModel):
    readable: bool
    reason: str = ""
    scale_from: Literal["dimensions", "door_width", "none"]
    walls: list[PlanWall] = Field(default_factory=list)
    openings: list[PlanOpening] = Field(default_factory=list)
    builtins: list[PlanBuiltinCandidate] = Field(default_factory=list)
    # 치수선마다 눈금 자리와 적힌 숫자. 있으면 벽 좌표를 이 숫자에 맞춘다 (worker/plan_dims.py)
    dims: list[DimChain] = Field(default_factory=list)
    # 그림 픽셀과 치수 숫자로 코드가 이미 맞춘 좌표다 (worker/plan_vector.py). 곧게 펴기·모으기를 하지 않는다.
    # AI에게 묻는 형식에는 넣지 않는다
    exact: SkipJsonSchema[bool] = False
    notes: SkipJsonSchema[list[str]] = Field(default_factory=list)  # 치수가 서로 안 맞는 곳 같은 안내
    dim_values: SkipJsonSchema[dict[str, list[list[float]]]] = Field(default_factory=dict)  # AI가 읽은 치수 숫자
    spaces: SkipJsonSchema[list[PlanSpace]] = Field(default_factory=list)  # 칸마다 방 이름 (worker/plan_spaces.py)
    symbols: SkipJsonSchema[list[PlanSymbol]] = Field(default_factory=list)  # 욕조·변기·세면대 기호 (worker/plan_symbols.py)
    # 도면 방위표(N 화살표)의 방향: 그림 위쪽에서 북쪽까지 시계 방향 각도. 방위표가 없으면 None (core/plan_read.read_north)
    north_deg: SkipJsonSchema[float | None] = None
    north_checked: SkipJsonSchema[bool] = False  # 방위표를 물어봤는지 (예전 캐시는 False → 방위표만 다시 묻는다)


def _straighten(w: PlanWall) -> PlanWall:
    ang = math.degrees(math.atan2(abs(w.y2 - w.y1), abs(w.x2 - w.x1)))
    if ang <= STRAIGHTEN_DEG:
        y = (w.y1 + w.y2) / 2
        return w.model_copy(update={"y1": y, "y2": y})
    if ang >= 90 - STRAIGHTEN_DEG:
        x = (w.x1 + w.x2) / 2
        return w.model_copy(update={"x1": x, "x2": x})
    return w


def _snap(values: list[float], fixed: set[float] = frozenset()) -> dict[float, float]:
    """가까운 좌표끼리 묶어 평균으로 맞춘다. 치수로 정한 자리(fixed)는 움직이지 않고 가까운 좌표를 그리로 모은다."""
    out = {v: v for v in values if v in fixed}
    rest = []
    for v in set(values) - set(fixed):
        near = min(fixed, key=lambda f: abs(f - v), default=None)
        if near is not None and abs(near - v) <= JOIN_MM:
            out[v] = near
        else:
            rest.append(v)
    group = []
    for v in sorted(rest):
        if group and v - group[-1] > JOIN_MM:
            out.update({g: sum(group) / len(group) for g in group})
            group = []
        group.append(v)
    out.update({g: sum(group) / len(group) for g in group})
    return out


def _span(plan: PlanRead) -> tuple[float, float]:
    xs = [v for w in plan.walls for v in (w.x1, w.x2)]
    ys = [v for w in plan.walls for v in (w.y1, w.y2)]
    return max(xs) - min(xs), max(ys) - min(ys)


def better_reading(first: PlanRead, second: PlanRead | None) -> PlanRead:
    """다시 보고 고친 결과(second)를 쓸지 정한다. 집 크기가 크게 달라졌거나 벽이 많이 줄었으면 처음 것을 쓴다."""
    if second is None or not second.readable or second.scale_from == "none" or not second.walls:
        return first
    if len(second.walls) < REVIEW_KEEP_WALLS * len(first.walls):
        return first
    a, b = _span(first), _span(second)
    if any(p <= 0 or abs(q - p) / p > REVIEW_SIZE_DRIFT for p, q in zip(a, b)):
        return first
    try:
        room_from_plan(second)
    except ValueError:
        return first
    return second


def _fit_dims(plan: PlanRead, walls: list[PlanWall]) -> tuple[list[PlanWall], list[PlanOpening], set[float], set[float]]:
    """치수선 숫자에 벽 좌표를 맞춘다. 문·창은 벽에서의 상대 자리를 지킨다 (벽이 늘면 같이 민다)."""
    if not plan.dims:
        return walls, plan.openings, set(), set()
    kx, ky, warn = plan_knots(plan.dims)
    for w in warn:
        log.warning(w)
    fx, fy = fit_axis(kx), fit_axis(ky)
    lx, ly = fit_axis(kx, snap=False), fit_axis(ky, snap=False)
    fitted = [w.model_copy(update={"x1": fx(w.x1), "x2": fx(w.x2), "y1": fy(w.y1), "y2": fy(w.y2)}) for w in walls]
    openings = []
    for o in plan.openings:
        if not 0 <= o.wall < len(walls):
            openings.append(o)
            continue
        w, n = walls[o.wall], fitted[o.wall]
        L = math.hypot(w.x2 - w.x1, w.y2 - w.y1) or 1.0
        px, py = w.x1 + (w.x2 - w.x1) * o.offset_mm / L, w.y1 + (w.y2 - w.y1) * o.offset_mm / L
        openings.append(o.model_copy(update={"offset_mm": math.hypot(lx(px) - n.x1, ly(py) - n.y1)}))
    return fitted, openings, {t for _, t in kx}, {t for _, t in ky}


def room_from_plan(plan: PlanRead) -> Room:
    from worker.plan_builtins import attach_builtins, is_builtin_label

    if not plan.readable:
        raise ValueError(plan.reason or "도면을 읽지 못했어요")
    if plan.scale_from == "none":
        raise ValueError("도면에 치수가 없어서 크기를 알 수 없어요. 치수가 적힌 도면을 올려 주세요")
    if plan.exact:
        walls, plan_openings, min_wall = list(plan.walls), plan.openings, EXACT_MIN_WALL_MM
    else:
        walls = [_straighten(w) for w in plan.walls]
        walls, plan_openings, fixed_x, fixed_y = _fit_dims(plan, walls)
        if plan.dims:
            # 전체 이미지 AI 좌표도 벽과 같은 원점이다. 벽만 치수에 맞춰 이동하면 장이 옛 원점에 남는다.
            # 장 외곽은 벽 눈금으로 스냅하지 않고 같은 선형 환산만 한다 (벽 중심선에 붙이면 몸체가 벽을 침범함).
            kx, ky, _ = plan_knots(plan.dims)
            fx, fy = fit_axis(kx, snap=False), fit_axis(ky, snap=False)
            point = lambda p: (fx(p[0]), fy(p[1]))
            plan = plan.model_copy(update={
                "builtins": [c.model_copy(update={"outline_mm": [point(p) for p in c.outline_mm],
                    "frontline_mm": [point(p) for p in c.frontline_mm],
                    "anchor_mm": point(c.anchor_mm) if c.anchor_mm else None}) for c in plan.builtins],
                "spaces": [s.model_copy(update={"x_mm": fx(s.x_mm), "y_mm": fy(s.y_mm)}) for s in plan.spaces],
                "symbols": [s.model_copy(update={"x1": fx(s.x1), "x2": fx(s.x2), "y1": fy(s.y1), "y2": fy(s.y2)}) for s in plan.symbols]})
        sx = _snap([v for w in walls for v in (w.x1, w.x2)], fixed_x)
        sy = _snap([v for w in walls for v in (w.y1, w.y2)], fixed_y)
        walls = [w.model_copy(update={"x1": sx[w.x1], "x2": sx[w.x2], "y1": sy[w.y1], "y2": sy[w.y2]}) for w in walls]
        min_wall = MIN_WALL_MM

    kept: list[tuple[int, PlanWall]] = []  # (읽은 목록에서의 번호, 벽)
    seen = set()
    for i, w in enumerate(walls):
        if math.hypot(w.x2 - w.x1, w.y2 - w.y1) < min_wall:
            continue
        key = frozenset({(round(w.x1), round(w.y1)), (round(w.x2), round(w.y2))})
        if key in seen:
            continue
        seen.add(key)
        kept.append((i, w))
    if len(kept) < 3:
        raise ValueError("도면에서 벽을 충분히 찾지 못했어요")

    x0 = min(v for _, w in kept for v in (w.x1, w.x2))
    y0 = min(v for _, w in kept for v in (w.y1, w.y2))
    span = (max(v for _, w in kept for v in (w.x1, w.x2)) - x0, max(v for _, w in kept for v in (w.y1, w.y2)) - y0)
    if not all(SIZE_RANGE_M[0] <= s / 1000 <= SIZE_RANGE_M[1] for s in span):
        raise ValueError(f"읽은 집 크기가 이상해요 ({span[0] / 1000:.1f} × {span[1] / 1000:.1f} m). 치수가 잘 보이는 도면을 올려 주세요")

    def m(v: float, o: float) -> float:
        return round((v - o) / 1000, 3)

    out, ids = [], {}
    for n, (i, w) in enumerate(kept, 1):
        start, end = (m(w.x1, x0), m(w.y1, y0)), (m(w.x2, x0), m(w.y2, y0))
        ids[i] = f"w{n}"
        out.append(Wall(wall_id=f"w{n}", start=start, end=end, thickness_m=round(w.thickness_mm / 1000, 3) if w.thickness_mm else EXTERIOR_M if w.exterior else INTERIOR_M,
                        scanned=ScannedDims(length_m=round(math.dist(start, end), 3),
                                            height_m=WALL_HEIGHT_M)))  # 벽으로 그린 것은 모두 천장까지 (난간·턱은 balcony_edges)

    openings, count = [], {"door": 0, "window": 0}
    leaves: dict[str, int] = {}  # 붙박이장 문 자리 → 짝 수
    two_leaf: set[str] = set()  # 창 기호처럼 그려졌지만 두 짝 구분선이 있는 개구부
    lengths = {w.wall_id: w.scanned.length_m for w in out}
    for o in plan_openings:
        wall_id = ids.get(o.wall)
        if wall_id is None or o.width_mm < MIN_OPENING_MM:
            continue
        width = min(o.width_mm / 1000, lengths[wall_id])
        offset = min(max(o.offset_mm / 1000, 0.0), lengths[wall_id] - width)  # 벽을 넘으면 안으로 밀어 넣는다
        kind = "opening" if o.closet else "door" if o.type == "door" else "window"
        dims = CLOSET_FRONT if o.closet else {"door": DOOR, "sliding_door": SLIDING, "balcony_window": BALCONY}.get(o.type, WINDOW)
        count[kind] = count.get(kind, 0) + 1
        swing = {k: v for k, v in (("hinge", o.hinge), ("swing", o.swing)) if v} if kind == "door" else {}
        if kind == "door" and o.operation == "sliding":
            swing = {"operation": "sliding"}
        prefix = {"door": "d", "window": "win", "opening": "op"}[kind]
        oid = f"{prefix}{count[kind]}"
        if kind == "opening" and (o.leaves or 0) >= 2:
            leaves[oid] = o.leaves
        elif kind == "window" and (o.leaves or 0) >= 2:
            two_leaf.add(oid)
        openings.append(Opening(opening_id=oid, type=kind, wall_id=wall_id,
                                offset_m=round(offset, 3), width_m=round(width, 3), closet=o.closet, **dims, **swing))
    boxes = {k: [(m(min(s.x1, s.x2), x0), m(min(s.y1, s.y2), y0), m(max(s.x1, s.x2), x0), m(max(s.y1, s.y2), y0))
                 for s in plan.symbols if s.kind == k] for k in ("bathtub", "bowl", "closet", "counter", "stove", "sink")}
    fronts = [out[[w.wall_id for w in out].index(o.wall_id)] for o in openings if o.type == "opening"]
    room = Room(source="floorplan_image", walls=out, openings=openings, objects=_closets(boxes["closet"], fronts))
    # 장 이름은 방 이름이 아니다. 글자만 읽은 후보가 침실 전체를 수납칸으로 바꾸지 않게 한다.
    spaces = [s.model_copy(update={"names": [n for n in s.names if not is_builtin_label(n)]}) for s in plan.spaces]
    room = apply_spaces(room, spaces, x0, y0)
    # 붙박이장 칸 이름은 '붙박이장'. 거기 적힌 다른 이름은 칸을 잘못 읽은 것 (집도면: 침실 옆 서랍장 띠를 '발코니'로).
    # 이름이 있어야 계단실 옆 이름 없는 칸(공용 로비)으로 빠지지 않는다
    if boxes["closet"]:
        cells, _ = find_rooms(room.walls)
        shut = {}
        for b in boxes["closet"]:
            at = (round((b[0] + b[2]) / 2, 3), round((b[1] + b[3]) / 2, 3))
            # 실제로 닫힌 얕은 수납칸을 채우는 기호만 칸 이름으로 쓴다. 침실 안 작은 장으로 침실 전체를 숨기지 않는다.
            if (c := cell_at(cells, at)) is not None and (b[2] - b[0]) * (b[3] - b[1]) >= c["area_m2"] * 0.5:
                shut.setdefault(id(c), at)
        labels = [l for l in room.labels if id(cell_at(cells, l.at)) not in shut]
        room = room.model_copy(update={"labels": labels + [RoomLabel(text=CLOSET_NAME, at=at) for at in shut.values()]})
    # 벽이 가로지르는 문, 서로 겹친 문처럼 있을 수 없는 자리는 바로잡는다
    room = tidy_openings(room)
    # 벽이 만나는 자리마다 나눠 벽 한 장 길이 = 도면 치수 한 칸
    room = split_at_joints(room)
    # 계단·엘리베이터·현관 밖 로비는 공용부라 고객 집 3D에 넣지 않는다
    split = room
    room = entry_label(drop_shared(name_entry(room)))
    # 발코니 바깥은 난간 높이로 (창 줄 띠 칸은 발코니에 합친다)
    room = balcony_edges(room, split.walls)
    # 뺀 벽 자리에서 끊긴 채 남은 한 줄 조각은 다시 한 장으로
    left = {w.wall_id for w in room.walls}
    room = rejoin(room, [p for w in split.walls if w.wall_id not in left for p in (w.start, w.end)])
    # 문으로 갈 길이 없는 방 앞의 '창'은 문 (문 두 짝을 창 기호처럼 그린 도면)
    room = open_sealed_rooms(room, two_leaf=two_leaf)
    # 한 장은 독립 객체 하나. 문짝 수는 plan_builtin에 보존해 모델이 여러 문짝을 그린다.
    room = _closet_units(room, {})
    # 주방: 도면에 그린 상판은 하부장 줄로, 그 안 가스레인지·개수대는 쿡탑·싱크대로
    counters = [clip_box(b, room.walls) for b in boxes["counter"]]  # 하부장 줄은 벽 면에서 벽 면까지 (그림 띠에는 벽 두께가 섞여 있다)
    room = room.model_copy(update={"objects": room.objects + _kitchen(counters, boxes["stove"], boxes["sink"], room.walls)})
    # 욕실 설비: 도면 기호가 있으면 그 자리에, 없으면 기본 설비 (변기·세면대, 넉넉하면 욕조)
    room = bath_fixtures(room, [(k, *b) for k in ("bathtub", "bowl") for b in boxes[k]])
    return attach_builtins(room, plan, x0, y0, leaves)


CLOSET_REACH_M = 1.5  # 붙박이장 문 자리에서 이 안에 가운데가 있는 수납장이 그 문의 수납장


def mark_closet_fronts(room: Room) -> Room:
    """closet 표시가 생기기 전(12-15)에 만든 도면 집: 트인 곳 바로 뒤에 도면 붙박이장 수납장(cl…)이 있으면 붙박이장 앞면으로 표시한다.
    바꿀 게 없으면 room 그대로"""
    walls = {w.wall_id: w for w in room.walls}
    units = [ob for ob in room.objects if ob.category == "storage" and ob.object_id.startswith("cl")]

    def behind(o: Opening) -> bool:
        w = walls.get(o.wall_id)
        if w is None:
            return False
        L = math.dist(w.start, w.end) or 1
        u = ((w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L)
        for ob in units:
            dx, dy = ob.position[0] - w.start[0], ob.position[2] - w.start[1]
            along, off = dx * u[0] + dy * u[1], -dx * u[1] + dy * u[0]
            if o.offset_m - 0.05 <= along <= o.offset_m + o.width_m + 0.05 and abs(off) <= CLOSET_REACH_M:
                return True
        return False

    marked = [o.model_copy(update={"closet": True}) if o.type == "opening" and not o.closet and behind(o) else o for o in room.openings]
    return room if marked == room.openings else room.model_copy(update={"openings": marked})


def _closet_units(room: Room, closet_leaves: dict[str, int]) -> Room:
    """붙박이장 문 자리(트인 곳)마다 뒤 수납장을 3D에 선 벽에 맞춰 세우고, 문 두 짝마다 한 칸으로 나눈다. 문 자리는 그대로 둔다"""
    walls = {w.wall_id: w for w in room.walls}
    objects = list(room.objects)
    for o in room.openings:
        if o.type == "opening" and o.wall_id in walls:
            objects = _closet_pairs(walls[o.wall_id], o, closet_leaves.get(o.opening_id, 1), objects, room.walls)
    return room.model_copy(update={"objects": objects})


def _closet_pairs(w: Wall, o: Opening, n: int, objects: list[RoomObject], walls: list[Wall]) -> list[RoomObject]:
    """붙박이장 문 자리 o(문 n짝) 뒤 수납장을 문 자리 폭으로, 문 줄 벽 면에서 뒤 벽 면까지 세우고 두 짝마다 한 칸으로 나눈다.
    도면에서 읽은 상자는 그림 자리라 3D 벽과 수 cm 어긋난다 (그림 벽 두께가 3D 벽 두께와 다르고, 벽은 치수에 맞춰 옮긴다)"""
    L = math.dist(w.start, w.end) or 1
    u = ((w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L)
    t0, t1 = o.offset_m, o.offset_m + o.width_m

    def local(x: float, y: float):  # 벽 start에서 따라간 거리, 왼쪽으로 떨어진 거리
        dx, dy = x - w.start[0], y - w.start[1]
        return dx * u[0] + dy * u[1], -dx * u[1] + dy * u[0]

    def at(ob: RoomObject):
        return local(ob.position[0], ob.position[2])

    unit = min((ob for ob in objects if ob.category == "storage" and t0 - 0.05 <= at(ob)[0] <= t1 + 0.05
                and abs(at(ob)[1]) <= CLOSET_REACH_M), key=lambda ob: abs(at(ob)[1]), default=None)  # 등을 맞댄 수납장은 가까운 쪽
    if unit is None:
        return objects
    side = 1 if at(unit)[1] > 0 else -1
    front = side * w.thickness_m / 2                      # 문 줄 벽의 칸 쪽 면
    backs = []
    for q in walls:  # 뒤 벽: 문 줄과 나란하고 문 자리 뒤에 걸친 벽 가운데 가장 가까운 것의 칸 쪽 면
        (a, da), (b, db) = local(*q.start), local(*q.end)
        if q is w or abs(da - db) > 1e-6 or min(max(a, b), t1) - max(min(a, b), t0) < 0.05:
            continue
        face = side * da - q.thickness_m / 2
        if w.thickness_m / 2 < face <= CLOSET_REACH_M:
            backs.append(face)
    back = side * min(backs) if backs else at(unit)[1] + side * unit.bbox_m.d / 2  # 뒤 벽이 없으면 읽은 깊이 그대로
    depth, mid = abs(back - front), (front + back) / 2
    pairs = max(1, math.ceil(n / 2 - 1e-6))
    pair = (t1 - t0) / (n / 2) if n >= 2 else t1 - t0
    parts = []
    for k in range(pairs):
        a, b = t0 + k * pair, min(t0 + (k + 1) * pair, t1)
        t = (a + b) / 2
        parts.append(unit.model_copy(update={
            "object_id": f"{unit.object_id}{chr(ord('a') + k)}" if n >= 2 else unit.object_id,
            "bbox_m": unit.bbox_m.model_copy(update={"w": round(b - a, 3), "d": round(depth, 3)}),
            "position": (round(w.start[0] + u[0] * t - u[1] * mid, 3), unit.position[1], round(w.start[1] + u[1] * t + u[0] * mid, 3))}))
    i = objects.index(unit)
    return objects[:i] + parts + objects[i + 1:]


KITCHEN_UNIT_M = 0.9   # 하부장 한 칸 폭: 상판 길이를 이 밑으로 고르게 나눈다 (한 덩이면 긴 장에 문 두 짝이 된다)
COOKTOP_H_M = 0.05     # 상판에 얹힌 쿡탑 판 (스캔의 얇은 레인지와 같은 모양)
SINK_H_M = 0.25        # 개수대 깊이. 위가 상판 높이 (스캔 싱크와 같은 모양)


def _kitchen(counters, stoves, sinks, walls: list[Wall]) -> list[RoomObject]:
    """도면 상판 띠마다 하부장 줄(상판 높이). 가스레인지 기호 자리에 쿡탑, 개수대 기호가 든 칸은 싱크대. 등은 상판이 붙은 벽 쪽.
    상판 밖에 있는 기호는 주방 것이 아니라 놓지 않는다"""
    out = []
    for n, (x0, y0, x1, y1) in enumerate(counters, 1):
        tall = (y1 - y0) > (x1 - x0)                       # 상판이 세로로 길다
        lo, hi = (y0, y1) if tall else (x0, x1)
        a = 0 if tall else 1                               # 상판을 가로지르는 축 (0 = x, 1 = y)

        def gap(v: float) -> float:
            """긴 변 v에서 그 변과 나란히 겹치는 가장 가까운 벽까지"""
            near = [abs(w.start[a] - v) for w in walls if abs(w.start[a] - w.end[a]) < 1e-6
                    and min(max(w.start[1 - a], w.end[1 - a]), hi) > max(min(w.start[1 - a], w.end[1 - a]), lo)]
            return min(near, default=math.inf)

        sides = (x0, x1) if tall else (y0, y1)
        sign = 1 if gap(sides[1]) <= gap(sides[0]) else -1
        yaw = round(yaw_with_back((sign, 0) if tall else (0, sign)), 4)
        mid, depth = (sides[0] + sides[1]) / 2, sides[1] - sides[0]

        def put(oid: str, cat: str, t0: float, t1: float, c: float, d: float, h: float, y: float) -> None:
            """벽을 따라 t0 ~ t1, 가로질러 가운데 c·깊이 d인 상자"""
            t = (t0 + t1) / 2
            out.append(RoomObject(object_id=oid, category=cat, bbox_m=BBox(w=round(t1 - t0, 3), h=h, d=round(d, 3)),
                                  position=(round(c if tall else t, 3), round(y, 3), round(t if tall else c, 3)), yaw_rad=yaw))

        k = max(1, math.ceil((hi - lo) / KITCHEN_UNIT_M - 1e-6))
        step = (hi - lo) / k
        inside = [b for b in sinks if x0 <= (b[0] + b[2]) / 2 <= x1 and y0 <= (b[1] + b[3]) / 2 <= y1]
        # 개수대가 든 칸은 하부장 대신 싱크대 한 칸 (싱크대 모델이 하부장·상판·개수대·수전을 다 그린다).
        # 얕은 개수대 상자를 하부장 안에 넣으면 하부장 상판이 개수대를 덮어 수전만 보인다
        sink_units = {min(k - 1, int((((b[1] + b[3]) / 2 if tall else (b[0] + b[2]) / 2) - lo) // step)): m
                      for m, b in enumerate(inside, 1)}
        for i in range(k):
            m = sink_units.get(i)
            oid, cat = (f"ks{n}{chr(ord('a') + m - 1)}", "sink") if m else (f"kc{n}{chr(ord('a') + i)}", "storage")
            put(oid, cat, lo + i * step, lo + (i + 1) * step, mid, depth, COUNTER_H_M, COUNTER_H_M / 2)
        for m, (bx0, by0, bx1, by1) in enumerate(stoves, 1):
            if not (x0 <= (bx0 + bx1) / 2 <= x1 and y0 <= (by0 + by1) / 2 <= y1):
                continue
            (t0, t1), (c0, c1) = ((by0, by1), (bx0, bx1)) if tall else ((bx0, bx1), (by0, by1))
            put(f"kt{n}{chr(ord('a') + m - 1)}", "stove", t0, t1, (c0 + c1) / 2, c1 - c0, COOKTOP_H_M, COUNTER_H_M + COOKTOP_H_M / 2)
    return out


def _closets(boxes, fronts: list[Wall]) -> list[RoomObject]:
    """붙박이장 칸마다 수납장 하나: 칸을 채우고, 문은 문 줄(가장 가까운 트인 벽) 쪽, 등은 반대쪽 벽"""
    out = []
    for n, (x0, y0, x1, y1) in enumerate(boxes, 1):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        along_x = (x1 - x0) >= (y1 - y0)
        front = min(fronts, key=lambda w: abs((w.start[1] if along_x else w.start[0]) - (cy if along_x else cx)), default=None)
        if front is None:
            continue
        side = 1 if (cy if along_x else cx) > (front.start[1] if along_x else front.start[0]) else -1  # 문 줄에서 칸 쪽
        back = (0, side) if along_x else (side, 0)
        w, d = (x1 - x0, y1 - y0) if along_x else (y1 - y0, x1 - x0)
        out.append(RoomObject(object_id=f"cl{n}", category="storage", bbox_m=BBox(w=round(w, 3), h=CLOSET_H_M, d=round(d, 3)),
                              position=(round(cx, 3), CLOSET_H_M / 2, round(cy, 3)), yaw_rad=round(yaw_with_back(back), 4)))
    return out


def corrections(scan: Room, plan: Room) -> dict[str, float]:
    """스캔한 벽마다 길이가 거의 같은 도면 벽을 찾아 {wall_id: 도면 길이(m)}를 돌려준다.

    스캔과 도면은 방향·원점이 달라서 위치로는 맞추지 않고 길이로만 맞춘다.
    가까운 도면 길이가 둘 이상이면 어느 벽인지 알 수 없으니 그대로 둔다.
    """
    lengths = sorted({w.scanned.length_m for w in plan.walls})
    out = {}
    for w in scan.walls:
        n = w.scanned.length_m
        if n < MIN_MATCH_WALL_M:
            continue
        near = [x for x in lengths if abs(x - n) <= max(MATCH_M, n * MATCH_RATIO)]
        if len(near) == 1 and abs(near[0] - n) > SAME_M:
            out[w.wall_id] = near[0]
    return out
