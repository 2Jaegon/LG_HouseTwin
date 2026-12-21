"""자유 배치 판정 (plans/virtual-remodel.md S2). 고객이 고른 위치·방향에 제품을 놓았을 때 들어가는지 본다.

yaw = 제품 정면이 향하는 방향 (영역 자동 배치·glb와 같은 규칙). 폭 방향은 yaw - 90°.
평면 좌표 (x, y) = 3D (x, z).
세 겹의 바닥 사각형을 쓴다.
- 본체(F): 제품 치수.
- 필요 공간(R): 본체 + 양옆·뒤 이격(clearance_mm). 이격이 없으면 0으로 보고 조건부 이하로 제한.
- 여유(M): R을 마진만큼 사방으로 키운 것.
장애물(벽·스캔 가구·다른 배치)과 F가 겹치면 불가, R이 겹치면 불가(이격 부족), M만 겹치면 조건부.
들여오는 길: 제품의 가장 얇은 쪽이 스캔된 문 폭보다 크면 조건부.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Optional, Sequence

from core.models import Product, Room, Wall

from . import geometry as g
from .fit import DOOR_CATEGORIES, FitConfig, Verdict, front_space, worst
from .mount import BUILTIN, CABINET_SCANNED, CABINET_SKUS, TOUCH_M, WALL, clamp_base, default_base, mount_kind
from .mount import LABELS as MOUNT_LABELS
from .cabinet import KINDS as CAB_KINDS
from .collide import env, span

DEFAULT_WALL_THICKNESS_M = 0.1
EPS = 1e-6

LABELS = {
    "dims_unknown": "제품 치수 정보 없음",
    "outside_room": "방 밖",
    "hits_wall": "벽을 뚫고 들어감",
    "clearance_blocked": "설치 이격 공간 부족",
    "side_clearance_blocked": "한쪽에 필요한 옆 여유 공간 부족",
    "side_clearance_unknown": "한쪽 옆 여유 공간 확인 필요",
    "tight": "여유가 마진보다 적음",
    "overlaps_object": "기존 가구와 겹침",
    "overlaps_placement": "다른 제품과 겹침",
    "ceiling_low": "천장이 낮음",
    "ceiling_tight": "천장 여유가 마진보다 적음",
    "ceiling_unknown": "천장 높이 확인 필요",
    "door_blocked": "여기 두면 문을 열 수 없어요",
    "door_swing_assumed": "문 열림 범위에 걸침 (반대쪽으로 열린다고 가정)",
    "covers_window": "창을 가림",
    "entry_narrow": "방 문보다 제품이 커서 들여올 길 확인 필요",
    "clearance_unknown": "이격 정보 없음 (제품 치수만으로 판단)",
    "scan_based": "스캔값 기준",
    "plan_only": "이 벽은 도면 값이라 실제 길이를 확인해야 해요",
    "front_blocked": "앞쪽 문 열림 공간 부족",
    "not_on_wall": "문은 벽이나 가벽에 달아 주세요",
    "no_window_wall": "창은 원래 창이 있던 벽에만 달 수 있어요",
    "front_space_assumed": "문 열림 공간 정보 없음 (기본값으로 가정)",
    "passage_narrow": "문을 열었을 때 앞 통로가 좁음",
    "surface_overhang": "올려 둔 가구 밖으로 나옴",
    "needs_counter": "하부장이나 아일랜드 위에 놓아야 해요",
    "needs_support_surface": "제품을 받칠 실제 탁자·조리대 윗면을 선택해 주세요",
    "needs_wall": "벽에 붙여야 해요",
}


@dataclass
class Pose:
    center_xz: tuple[float, float]
    yaw_rad: float = 0.0
    wall_id: Optional[str] = None  # snap된 벽

    def to_dict(self) -> dict:
        return {"center_xz": [round(self.center_xz[0], 4), round(self.center_xz[1], 4)],
                "yaw_rad": round(self.yaw_rad, 6), "wall_id": self.wall_id}


@dataclass
class PoseResult:
    verdict: Verdict
    pose: Pose
    reasons: list[dict] = field(default_factory=list)
    footprint: list[tuple[float, float]] = field(default_factory=list)
    required: list[tuple[float, float]] = field(default_factory=list)
    size_m: Optional[tuple[float, float, float]] = None
    base_m: float = 0.0        # 바닥에서 제품 밑면까지 (가구 위에 올렸으면 그 윗면 높이)
    on: Optional[str] = None   # 올려 둔 가구 (배치 id 또는 스캔 가구 id)

    def to_dict(self) -> dict:
        r4 = lambda pts: [[round(x, 4), round(y, 4)] for x, y in pts]  # noqa: E731
        return {"verdict": self.verdict.value, "label": self.verdict.label, "pose": self.pose.to_dict(),
                "reasons": self.reasons, "footprint": r4(self.footprint), "required": r4(self.required),
                "size_m": list(self.size_m) if self.size_m else None, "base_m": round(self.base_m, 3), "on": self.on}


# ---------- 사각형 ----------
def rect(center: g.Pt, yaw: float, w: float, d: float, left=0.0, right=0.0, back=0.0, front=0.0) -> list[g.Pt]:
    """yaw = 폭(u) 축 방향. 로컬 (u: 폭, v: 앞쪽) 범위 [-w/2-left, w/2+right] x [-d/2-back, d/2+front]의 네 꼭짓점."""
    ux, uy = math.cos(yaw), math.sin(yaw)
    vx, vy = -uy, ux
    pts = []
    for u, v in ((-w / 2 - left, -d / 2 - back), (w / 2 + right, -d / 2 - back),
                 (w / 2 + right, d / 2 + front), (-w / 2 - left, d / 2 + front)):
        pts.append((center[0] + ux * u + vx * v, center[1] + uy * u + vy * v))
    return pts


def overlaps(a: Sequence[g.Pt], b: Sequence[g.Pt]) -> bool:
    """볼록 다각형 SAT. 맞닿기만 한 경우는 겹침이 아니다."""
    # 둘러싼 상자가 떨어져 있으면 볼록 다각형도 떨어져 있다 (자리 찾기에서 대부분이 먼 벽·가구라 SAT까지 가지 않는다)
    if (max(p[0] for p in a) < min(p[0] for p in b) or max(p[0] for p in b) < min(p[0] for p in a)
            or max(p[1] for p in a) < min(p[1] for p in b) or max(p[1] for p in b) < min(p[1] for p in a)):
        return False
    for poly in (a, b):
        for i in range(len(poly)):
            p, q = poly[i], poly[(i + 1) % len(poly)]
            n = (q[1] - p[1], p[0] - q[0])
            L = math.hypot(*n) or 1.0
            n = (n[0] / L, n[1] / L)
            pa = [g.dot(n, x) for x in a]
            pb = [g.dot(n, x) for x in b]
            if max(pa) <= min(pb) + EPS or max(pb) <= min(pa) + EPS:
                return False
    return True


def _thick(w: Wall) -> float:
    return w.thickness_m or DEFAULT_WALL_THICKNESS_M


def wall_rect(w: Wall) -> list[g.Pt]:
    (x0, y0), (x1, y1) = w.start, w.end
    L = math.hypot(x1 - x0, y1 - y0) or 1e-9
    return rect(((x0 + x1) / 2, (y0 + y1) / 2), math.atan2(y1 - y0, x1 - x0), L, _thick(w))


def wall_obstacles(w: Wall, openings=()) -> list[tuple[list[g.Pt], float]]:
    """벽이 막는 [바닥 사각형, 밑면 높이]. 붙박이장 앞면 구멍은 가구 자리라 비우고 그 위 윗벽만 남긴다 (문·창은 전처럼 벽으로 본다)."""
    holes = sorted((o for o in openings if o.closet and o.wall_id == w.wall_id), key=lambda o: o.offset_m)
    if not holes:
        return [(wall_rect(w), 0.0)]
    (x0, y0), (x1, y1) = w.start, w.end
    L, yaw, out, u = math.hypot(x1 - x0, y1 - y0) or 1e-9, math.atan2(y1 - y0, x1 - x0), [], 0.0

    def piece(a: float, b: float, lo: float) -> None:
        if b - a > EPS:
            m = (a + b) / 2 / L
            out.append((rect((x0 + (x1 - x0) * m, y0 + (y1 - y0) * m), yaw, b - a, _thick(w)), lo))
    for o in holes:
        a, b = max(u, o.offset_m), min(L, o.offset_m + o.width_m)
        if b - a > EPS:
            piece(u, a, 0.0)
            piece(a, b, o.sill_m + o.height_m)
            u = b
    piece(u, L, 0.0)
    return out


def room_center(room: Room) -> g.Pt:
    if room.floor:
        return g.centroid(room.floor)
    if room.floors:
        return g.centroid(max(room.floors,key=len))
    mids = [((w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2) for w in room.walls]
    return g.centroid(mids)


def _inward(room: Room, w: Wall) -> g.WallFrame:
    return g.WallFrame(tuple(w.start), tuple(w.end), room_center(room))


def inside_room(room: Room, p: g.Pt) -> bool:
    """네 방향 광선 중 셋 이상이 벽에 닿으면 방 안 (스캔 벽 사이 틈을 견디기 위해)."""
    floors=list(room.floors or []) or ([room.floor] if room.floor else [])
    if floors:
        from core.kitchen_area import near_or_in
        return any(near_or_in(p,poly,.02) for poly in floors)
    segs = [(tuple(w.start), tuple(w.end)) for w in room.walls]
    hits = 0
    for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if any(g.ray_exit_distance(p, d, [a, b]) is not None for a, b in segs):
            hits += 1
    return hits >= 3


def _wall_height(w: Wall) -> float:
    return (w.measured.height_m if w.measured and w.measured.height_m else None) or w.scanned.height_m


def _nearest_wall(room: Room, p: g.Pt) -> tuple[Wall, float]:
    return min(((w, g.point_segment_distance(p, tuple(w.start), tuple(w.end))) for w in room.walls), key=lambda t: t[1])


PLAN_NEAR_M = 0.3    # 벽 면에서 이 안에 놓은 제품은 그 벽 길이에 기대는 것
SEEN_SLACK_M = 0.05  # 스캔이 본 구간에서 이만큼 삐져나와도 본 것으로 친다


# ---------- 제품 크기 ----------
def product_size(p: Product) -> Optional[tuple[float, float, float]]:
    d = p.product_dims_mm
    if d.w is None or d.h is None or d.d is None:
        return None
    return d.w / 1000, d.h / 1000, d.d / 1000


def _side_clear(p: Product) -> tuple[float | None, float | None]:
    """좌우 필수 여유(mm). 양쪽을 명시한 가이드를 대칭 값으로 바꾸지 않는다."""
    c, req, dims = p.clearance_mm, p.required_space_mm, p.product_dims_mm
    derived = None if req.w is None or dims.w is None or c.side_total is not None else max(0., (req.w-dims.w)/2)
    return tuple(c.lateral(s) if c.lateral(s) is not None else derived for s in ("left", "right"))


def _clear(p: Product) -> tuple[float, float, float, tuple[str, ...]]:
    """옆·뒤·위 이격(m)과 값이 없는 쪽 이름들. 없는 쪽은 0으로 보고 판정한다 (빈 튜플이면 다 있음).

    가이드가 이격 대신 필요 공간(장 안쪽 폭·높이·깊이, '깊이 700 이상(제품+후면 여유)')으로 적은 쪽은
    필요 공간 - 제품 크기를 그쪽 여유로 본다 (옆은 반씩, 0 아래로는 내려가지 않음). 둘 다 있으면 큰 값.
    """
    c, req, dims = p.clearance_mm, p.required_space_mm, p.product_dims_mm

    def from_space(need, body, halves=1):
        return None if need is None or body is None else max(0.0, (need - body) / halves)

    def pick(stated, derived):
        return derived if stated is None else stated if derived is None else max(stated, derived)

    # side_total(한쪽에만 두면 되는 옆 여유)은 어느 쪽에 둘지 몰라 사각형에는 넣지 않는다
    left, right = _side_clear(p)
    # 대칭 외곽을 사용하는 기존 자동 정렬은 큰 쪽을 확보한다. 실제 판정은 아래에서 좌우를 따로 쓴다.
    side = max((v for v in (left, right) if v is not None), default=None)
    top = pick(c.top, from_space(req.h, dims.h))
    back = pick(c.back, from_space(req.d, dims.d))
    side_known = side if left is not None and right is not None else c.side_total
    missing = tuple(name for name, v in (("옆", side_known), ("위", top), ("뒤", back))
                    if v is None)
    return (side or 0) / 1000, (back or 0) / 1000, (top or 0) / 1000, missing


def clearance_unknown_label(missing: tuple[str, ...]) -> str:
    """'뒤 여유 정보 없음 (제품 크기만으로 판단)': 빠진 쪽만 말한다."""
    return f"{'·'.join(missing)} 여유 정보 없음 (제품 크기만으로 판단)"


# ---------- 가구 위에 올려 두기 ----------
# 식탁·아일랜드·하부장 같은 가구 윗면에 올려 쓰는 가전. 규칙은 docs/specs/fit-rules.md '가구 위에 올려 두기'
TABLETOP = frozenset({"water_purifier", "microwave", "oven", "humidifier", "air_purifier", "plant_grower", "tv",
                      "wine_cellar", "refrigerator"})  # 와인셀러·냉장고는 크기 제한에 걸려 미니만 올라간다
FLOOR_FIRST = frozenset({"wine_cellar", "refrigerator"})  # 알맞은 자리에 놓기는 바닥부터 찾는다 (책상 위는 손으로 올릴 때)
# 벽 쪽에 빈 데가 없으면 방 가운데 빈 바닥에 서도 되는 가전 (선·배관 없이 혼자 서는 것). 알맞은 자리에 놓기가 여기까지 찾는다
OPEN_FLOOR = frozenset({"portable_tv", "air_purifier", "humidifier", "dehumidifier", "massage_chair"})
TABLETOP_MAX_MM = (700, 650, 700)  # 폭·높이·깊이가 이보다 작아야 올린다 (TV는 크기와 상관없이 거실장 위에)
SURFACE_MAX_M = 1.2                # 이보다 높은 윗면에는 올리지 않는다 (손이 닿는 조리대·식탁 높이까지)


COUNTER_ONLY = frozenset({"cooktop"})


def needs_support_surface(p: Product) -> bool:
    """포터블도 바닥에 설치하지 않는다. 상판 타공 여부와 지지 면 필요는 별개다."""
    return p.category in COUNTER_ONLY


def needs_counter(p: Product) -> bool:
    """매립 설치 제품만 하부장·아일랜드의 가공 가능한 조리대를 요구한다.

    포터블은 공식 카탈로그의 freestanding 방식으로 구분한다. 제품 이름이나
    얇은 외형을 보고 매립용으로 바꾸지 않는다. 빌트인의 별도 케이스 선택은
    기존 cooktop 설치 구성에서 처리한다.
    """
    return needs_support_surface(p) and p.install_type != "freestanding"


def can_sit(p: Product) -> bool:
    """가구 윗면에 올려 둘 수 있는 제품인지."""
    d = p.product_dims_mm
    if needs_support_surface(p):
        return None not in (d.w, d.h, d.d)
    if mount_kind(p) or p.category not in TABLETOP or p.install_type == "built_in" or d.w is None or d.h is None or d.d is None:
        return False
    if p.category == "tv":
        return True
    if p.install_form in ("빌트인", "스탠드"):
        return False
    return d.w <= TABLETOP_MAX_MM[0] and d.h <= TABLETOP_MAX_MM[1] and d.d <= TABLETOP_MAX_MM[2]


def support_size(p: Product) -> tuple[float, float] | None:
    """받침 면 검사만 실제 TV 발 크기를 쓴다. 충돌·천장·바닥은 본체 전체를 쓴다."""
    if p.category == "tv":
        from .tv_installation import support_footprint
        feet = support_footprint(p)
        if feet is not None:
            return feet
    size = product_size(p)
    return (size[0], size[2]) if size else None


def _local(s: dict, p: g.Pt) -> g.Pt:
    dx, dy = p[0] - s["center_xz"][0], p[1] - s["center_xz"][1]
    c, n = math.cos(s["yaw_rad"]), math.sin(s["yaw_rad"])
    return dx * c + dy * n, -dx * n + dy * c


def on_surface(s: dict, p: g.Pt, tol: float = EPS) -> bool:
    u, v = _local(s, p)
    return abs(u) <= s["w"] / 2 + tol and abs(v) <= s["d"] / 2 + tol


def surface_under(center: g.Pt, surfaces: Iterable[dict]) -> Optional[dict]:
    """그 자리 아래의 윗면. surfaces: {id, center_xz, yaw_rad(폭 축 방향), w, d, top_m}. 겹치면 가장 높은 것."""
    hits = [s for s in surfaces if on_surface(s, center)]
    return max(hits, key=lambda s: s["top_m"]) if hits else None


def settle_on(s: dict, center: g.Pt, yaw_rad: float, w: float, d: float) -> g.Pt:
    """윗면 가장자리에 걸친 자리를 몸 전체가 올라오는 가장 가까운 자리로 당긴다. yaw_rad = 제품 정면 방향.
    물건이 윗면보다 크면 그대로 돌려준다."""
    pts = [_local(s, q) for q in rect(center, yaw_rad - math.pi / 2, w, d)]
    cu, cv = _local(s, center)
    eu, ev = max(abs(u - cu) for u, _ in pts), max(abs(v - cv) for _, v in pts)
    if eu > s["w"] / 2 + EPS or ev > s["d"] / 2 + EPS:
        return center
    u = min(max(cu, -(s["w"] / 2 - eu)), s["w"] / 2 - eu)
    v = min(max(cv, -(s["d"] / 2 - ev)), s["d"] / 2 - ev)
    if abs(u - cu) < EPS and abs(v - cv) < EPS:
        return center
    c, n = math.cos(s["yaw_rad"]), math.sin(s["yaw_rad"])
    return s["center_xz"][0] + u * c - v * n, s["center_xz"][1] + u * n + v * c


# ---------- snap ----------
def snap_to_wall(room: Room, product: Product, pose: Pose, cfg: FitConfig, reach_m: Optional[float] = None) -> Pose:
    """가까운 벽(FIT_SNAP_M 안, reach_m을 주면 그 거리 안)이 있으면 제품 등을 그 벽에 붙이고 앞쪽을 방 안으로 돌린다.
    뒷면은 벽 안쪽 면 + 뒤 이격 + 마진 위치."""
    size = product_size(product)
    if size is None or not room.walls:
        return pose
    w_m, _, d_m = size
    _, back, _, _ = _clear(product)
    wall, dist = _nearest_wall(room, pose.center_xz)
    gap = dist - _thick(wall) / 2 - d_m / 2 - back
    if gap > (cfg.snap_m if reach_m is None else reach_m):
        return pose
    return against_wall(room, product, wall, pose.center_xz, cfg)


def against_wall(room: Room, product: Product, wall: Wall, near: g.Pt, cfg: FitConfig, shift_m: float = 0.0) -> Optional[Pose]:
    """이 벽에 등을 붙인 자리. near에서 벽으로 곧장 간 곳이고, shift_m만큼 벽을 따라 옮긴다. 벽 밖으로 나가면 None."""
    size = product_size(product)
    if size is None:
        return None
    w_m, _, d_m = size
    side, back, _, _ = _clear(product)
    f = _inward(room, wall)
    u, _ = f.to_local(near)
    half = w_m / 2 + side
    u = min(max(u, half), f.length - half) if f.length >= 2 * half else f.length / 2
    if shift_m:
        u += shift_m
        if f.length < 2 * half or u < half - EPS or u > f.length - half + EPS:
            return None
    v = _thick(wall) / 2 + back + cfg.margin_scanned_mm / 1000 + d_m / 2
    nx, ny = f.v_axis
    return Pose(f.to_world(u, v), math.atan2(ny, nx), wall.wall_id)


def snap_door(segments: Iterable[tuple[g.Pt, g.Pt]], pose: Pose, width_m: float, snap_m: float = 0.6) -> Pose:
    """문 달기: 가까운 벽 선(스캔 벽·가벽의 가운데 줄, snap_m 안)에 문 가운데를 올리고, 누른 쪽으로 열리게 돌린다.
    벽 끝을 넘지 않게 당긴다. 가까운 벽이 없으면 그대로."""
    best = None
    for a, b in segments:
        d = g.point_segment_distance(pose.center_xz, tuple(a), tuple(b))
        if d <= snap_m and (best is None or d < best[0]):
            best = (d, tuple(a), tuple(b))
    if best is None:
        return pose
    _, a, b = best
    L = math.dist(a, b) or 1e-9
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    px, py = pose.center_xz[0] - a[0], pose.center_xz[1] - a[1]
    half = width_m / 2
    t = px * ux + py * uy
    t = min(max(t, half), L - half) if L >= width_m else L / 2
    side = -px * uy + py * ux  # 벽 선의 어느 쪽을 눌렀나
    if abs(side) < 1e-6:  # 선 위를 눌렀으면 지금 보던 쪽에 가까운 방향
        side = -math.cos(pose.yaw_rad) * uy + math.sin(pose.yaw_rad) * ux
    nx, ny = (-uy, ux) if side >= 0 else (uy, -ux)
    return Pose((round(a[0] + ux * t, 4), round(a[1] + uy * t, 4)), math.atan2(ny, nx))


# ---------- 판정 ----------
MOUNTED = frozenset({"decor_door", "decor_window", "decor_glassdoor"})  # 벽에 겹쳐 다는 것 (문·창)
MOUNT_SKUS = frozenset({"decor:door", "decor:window", "decor:glassdoor"})
WINDOW_SKU = "decor:window"
SILL_M = {"decor_window": 0.9}  # 창문은 바닥에서 이만큼 띄워 단다
WALL_LIKE = frozenset({"decor:wall", "decor:partition"})  # 문을 달 수 있는 배치
# 후드: 인덕션 위 공중에 단다. 벽 후드는 벽에 걸고, 아일랜드 후드는 천장에서 내려온다 (docs/specs/fit-rules.md '인덕션 위 후드')
WALL_HOOD, ISLAND_HOOD = "decor_hood", "decor_islandhood"
HOODS = frozenset({WALL_HOOD, ISLAND_HOOD})
HOOD_GAP_M = 0.7    # 인덕션 윗면에서 후드 밑면까지 (화면 기본값. 제품마다 설치 설명서 값이 다르다)
HOOD_BASE_M = 1.6   # 인덕션 없이 벽에 걸 때의 밑면 높이 (조리대 0.9 + 0.7)
# 맞춤장 중 벽에 거는 상부장·유리 상부장 (recommender/cabinet.py hang). 밑면 기본 1.45 m (하부장 0.85 + 0.6)
WALL_CABS = frozenset(f"decor_cab_{k}" for k, v in CAB_KINDS.items() if v.get("hang"))
WALL_CAB_BASE_M = 1.45
WALL_CAB_BASE = {f"decor_cab_{k}": v["hang"] / 1000 for k, v in CAB_KINDS.items() if v.get("hang")}


def is_hood(p: Product) -> bool:
    return p.category in HOODS


def floats(p: Product) -> bool:
    """바닥이 아니라 고른 높이(base_m)에 다는 것: 벽걸이 제품과 후드."""
    return mount_kind(p) == WALL or is_hood(p) or p.category in WALL_CABS
DOOR_SKU = "decor:door"
DOOR_SWING_MAX_M = 0.9   # 문 앞뒤로 비워 둘 깊이의 상한 (문짝 한 장)
DOOR_EDGE_M = 0.02       # 문틀 옆에 딱 붙인 것은 막은 것으로 보지 않는다
FLAT = frozenset({"decor_rug"})
DOOR_BLOCKED_LABEL = "문을 열 공간이 부족해요"
WINDOW_OFF_WALL_LABEL = "창은 벽이나 가벽에 달아 주세요"
NO_WINDOW_WALL_LABEL = "창은 원래 창이 있던 벽에만 달 수 있어요"
GLAZED = frozenset({"decor_window", "decor_glassdoor"})
SWAP_SKUS = MOUNT_SKUS | WALL_LIKE  # 원래 문·창 자리에 달거나 세우면 그 문·창을 바꾼다 (웹 walk.js replacedOpenings)
SWAP_MIN_M = 0.05   # 벽 따라 이만큼은 겹쳐야 바꾼 것
SWAP_GAP_M = 0.35   # 단 문이 벽 줄에서 이만큼 안에 있어야 그 벽의 문 (walk.js MOUNT_GAP_M)


def replaced_openings(room: Room, placements: Iterable[dict]) -> set[str]:
    """원래 문·창 자리에 새로 단 문·창·세운 벽이 있으면 새로 놓은 것이 그 자리를 차지한다 (웹 walk.js replacedOpenings와 같은 규칙).
    같은 벽에서 벽 따라·높이로 둘 다 SWAP_MIN_M 넘게 겹치면 바꾼 것. 원래 문·창은 구멍도 문짝·유리도 없다. 반환: 바뀐 opening_id들"""
    out: set[str] = set()
    for p in placements or ():
        if p.get("sku") not in SWAP_SKUS or not p.get("size_m") or not p.get("center_xz"):
            continue
        ang, w = (p.get("yaw_rad") or 0.0) - math.pi / 2, p["size_m"][0]
        base = p.get("base_m") or 0.0
        top = base + p["size_m"][1]
        best = None
        for v in room.walls:
            dx, dz = v.end[0] - v.start[0], v.end[1] - v.start[1]
            L = math.hypot(dx, dz) or 1.0
            if abs(math.cos(ang) * dx / L + math.sin(ang) * dz / L) < 0.9:
                continue
            rx, rz = p["center_xz"][0] - v.start[0], p["center_xz"][1] - v.start[1]
            u, off = (rx * dx + rz * dz) / L, abs((-rx * dz + rz * dx) / L)
            if -0.1 <= u <= L + 0.1 and off <= SWAP_GAP_M and (best is None or off < best[2]):
                best = (v.wall_id, u, off)
        if best is None:
            continue
        for o in room.openings:
            lo = o.sill_m or 0.0
            if o.wall_id != best[0] or min(top, lo + o.height_m) - max(base, lo) <= SWAP_MIN_M:
                continue
            if min(best[1] + w / 2, o.offset_m + o.width_m) - max(best[1] - w / 2, o.offset_m) > SWAP_MIN_M:
                out.add(o.opening_id)
    return out


def check_pose(room: Room, product: Product, pose: Pose, cfg: FitConfig | None = None,
               others: Iterable[dict] = (), hidden: Iterable[str] = (), host: Optional[dict] = None,
               base_m: Optional[float] = None, window_walls: Optional[Iterable[str]] = None, *,
               front_requirement: dict | None = None, front_body: tuple[Product, Pose] | None = None) -> PoseResult:
    """window_walls: 스캔·도면에서 창이 있던 벽 id들. 주면 창·유리문은 그 벽에만 달 수 있다 (가벽은 따지지 않는다).
    host: 올려 둘 가구 윗면(surface_under 결과). 주면 그 높이에서 판정한다: 그 가구와는 겹쳐도 되고,
    키가 그 윗면보다 낮은 바닥 물건은 걸리지 않는다. 윗면 밖으로 나오면 불가.
    base_m: 벽걸이 제품·후드를 다는 높이(밑면). 안 주면 기본 높이. 그 밖의 것에는 쓰지 않는다."""
    cfg = cfg or FitConfig()
    size = product_size(product)
    reasons: list[dict] = []
    verdicts: list[Verdict] = []

    def add(code: str, v: Verdict, ref: str | None = None, label: str | None = None, **values):
        reasons.append({"code": code, "label": label or LABELS[code], "ref": ref, "verdict": v.value, **values})
        verdicts.append(v)

    if size is None:
        add("dims_unknown", Verdict.UNKNOWN)
        return PoseResult(Verdict.UNKNOWN, pose, reasons)
    w_m, h_m, d_m = size
    side, back, top, clear_unknown = _clear(product)
    left, right = ((v or 0) / 1000 for v in _side_clear(product))
    margin = cfg.margin_scanned_mm / 1000
    c, yaw = pose.center_xz, pose.yaw_rad - math.pi / 2  # 폭 축
    kind = mount_kind(product)
    hood = is_hood(product)
    hung = kind == WALL or product.category == WALL_HOOD or product.category in WALL_CABS
    base = float(host["top_m"]) if host else SILL_M.get(product.category, 0.0)
    if hung or hood:  # 벽에 건 높이. 바닥과 천장 사이로 맞춘다
        ceiling = _wall_height(_nearest_wall(room, c)[0]) if room.walls else h_m
        first = HOOD_BASE_M if hood else WALL_CAB_BASE.get(product.category, WALL_CAB_BASE_M) if product.category in WALL_CABS else default_base(product, ceiling)
        base = clamp_base(first if base_m is None else float(base_m), h_m, ceiling)
    F = rect(c, yaw, w_m, d_m)
    R = rect(c, yaw, w_m, d_m, left=left, right=right, back=back)
    M = rect(c, yaw, w_m, d_m, left=left + margin, right=right + margin, back=back + margin, front=margin)
    # 공식 문 앞 기준면은 렌더 외곽 보정과 별도로 원래 제품 치수와 배치점을 쓴다.
    front_product, front_pose = front_body or (product, pose)
    fw, _, fd = product_size(front_product) or size
    fc, fyaw = front_pose.center_xz, front_pose.yaw_rad - math.pi / 2
    front_mm, front_assumed = front_space(front_product, cfg, front_requirement)
    D = None if front_mm is None else rect(fc, fyaw, fw, fd, back=-fd, front=front_mm / 1000)
    # 개폐량을 모를 때는 닫힌 제품 앞부터 통행을 본다. 일반 통행 기준이라 걸려도 조건부다.
    P = None
    if front_product.category in DOOR_CATEGORIES and cfg.passage_mm > 0:
        start = (front_mm or 0) / 1000
        P = rect(fc, fyaw, fw, fd, back=-(fd + start), front=start + cfg.passage_mm / 1000)
    front_candidate = passage_candidate = False

    mounted = product.category in MOUNTED
    # 문 앞을 막을 일이 없는 것: 벽에 다는 문·창, 벽에 건 제품·후드, 바닥에 까는 러그
    door_free = mounted or hung or hood or product.category in FLAT
    scan_walls = {w.wall_id for w in room.walls}
    window_walls = None if window_walls is None else set(window_walls)
    if not mounted and not inside_room(room, c):  # 문은 바깥벽 가운데 줄에 달리므로 방 안팎을 따지지 않는다
        add("outside_room", Verdict.NO_FIT)

    hidden = set(hidden)  # 치운 가구 id + 철거한 벽 id
    others = [o for o in others if (o.get("placement_id") or o.get("sku")) not in hidden]
    INF = float("inf")
    # (종류, id, 바닥 사각형, 밑면 높이, 윗면 높이)
    obstacles: list[tuple[str, str, list[g.Pt], float, float]] = [("wall", w.wall_id, poly, lo, INF) for w in room.walls
                                                                   if w.wall_id not in hidden for poly, lo in wall_obstacles(w, room.openings)]
    obstacles += [("object", o.object_id, rect((o.position[0], o.position[2]), o.yaw_rad, o.bbox_m.w, o.bbox_m.d),
                   o.position[1] - o.bbox_m.h / 2, o.position[1] + o.bbox_m.h / 2)
                  for o in room.objects if o.object_id not in hidden]
    wall_like = product.sku in WALL_LIKE
    for o in others:
        if o.get("sku") == WINDOW_SKU or (wall_like and o.get("sku") in MOUNT_SKUS):
            continue  # 벽 속에 든 창, 이 벽에 달린 문은 겹침으로 보지 않는다
        sw, sh, sd = o["size_m"]
        oyaw = o.get("yaw_rad", 0.0) - math.pi / 2
        lo, hi = span(o, outer=True)  # 상판에 묻힌 인덕션은 몸통이 상판 아래로, 마감판·수전은 위로 (⑥)
        e = env(o)  # 겹침은 화면에 그린 외곽: 손잡이·스펙보다 큰 모델까지
        okind = "wall" if (mounted or hung) and o.get("sku") in WALL_LIKE else "placement"  # 문·벽걸이에게 가벽은 벽
        if o.get("sku") == DOOR_SKU and not door_free:  # 달아 둔 문 앞뒤도 문짝만큼 비워 둔다
            dep = min(sw, DOOR_SWING_MAX_M)
            if overlaps(F, rect(tuple(o["center_xz"]), oyaw, sw - 2 * DOOR_EDGE_M, sd, front=dep, back=dep)):
                add("door_blocked", Verdict.NO_FIT, o.get("placement_id"))
        obstacles.append((okind, o.get("placement_id") or o.get("sku"),
                          rect(tuple(o["center_xz"]), oyaw, sw, sd, left=e["left"], right=e["right"], front=e["front"]), lo, hi))
    if kind:  # 붙여 설치하는 제품: 등이 벽에 닿았는지, 빌트인은 옆이나 뒤에 장이 있는지
        reach = TOUCH_M + (0.0 if hung else back + margin)
        behind = rect(c, yaw, w_m, d_m, back=reach, front=-d_m)
        backs = [poly for okind, _, poly, _, _ in obstacles if okind == "wall"]
        backs += [rect(tuple(o["center_xz"]), o.get("yaw_rad", 0.0) - math.pi / 2, o["size_m"][0], o["size_m"][2])
                  for o in others if o.get("sku") in WALL_LIKE]
        stuck = any(overlaps(behind, poly) for poly in backs)
        if not stuck and kind == BUILTIN:
            around = rect(c, yaw, w_m, d_m, left=side + margin + TOUCH_M, right=side + margin + TOUCH_M, back=reach)
            cabs = [rect(tuple(o["center_xz"]), o.get("yaw_rad", 0.0) - math.pi / 2, o["size_m"][0], o["size_m"][2])
                    for o in others if o.get("sku") in CABINET_SKUS]
            cabs += [rect((o.position[0], o.position[2]), o.yaw_rad, o.bbox_m.w, o.bbox_m.d)
                     for o in room.objects if o.category in CABINET_SCANNED and o.object_id not in hidden]
            stuck = any(overlaps(around, poly) for poly in cabs)
        if not stuck:
            add("needs_wall", Verdict.NO_FIT, label=MOUNT_LABELS[kind])
    host_id = host["id"] if host else None
    if needs_support_surface(product) and host is None:
        add("needs_counter" if needs_counter(product) else "needs_support_surface", Verdict.NO_FIT)
    # 올려 둔 가구 자신, 그리고 높이가 겹치지 않는 것(윗면+top 이격보다 높은 상부장 등)은 뺀다
    # (바닥에 놓을 때 스캔 가구는 높이를 따지지 않고 전처럼 다 본다: 스캔 높이는 믿기 어렵다)
    obstacles = [ob for ob in obstacles if ob[1] != host_id
                 and ((base <= EPS and ob[0] == "object") or (ob[4] > base + EPS and ob[3] < base + h_m + top - EPS))]
    supported = rect(c, yaw, *(support_size(product) or (w_m, d_m))) if host else F
    if host and not all(on_surface(host, q, 1e-4) for q in supported):
        add("surface_overhang", Verdict.NO_FIT, host_id)

    hit_code = {"wall": "hits_wall", "object": "overlaps_object", "placement": "overlaps_placement"}
    on_wall = False
    # 아래 다섯 사각형을 다 둘러싼 상자 밖의 장애물은 어느 것과도 겹칠 수 없다 (집 벽·가구 대부분은 멀다)
    zone = [*F, *R, *M, *(D or ()), *(P or ())]
    zx0, zx1 = min(q[0] for q in zone), max(q[0] for q in zone)
    zy0, zy1 = min(q[1] for q in zone), max(q[1] for q in zone)
    for okind, ref, poly, _lo, _hi in obstacles:
        if (max(q[0] for q in poly) < zx0 or min(q[0] for q in poly) > zx1
                or max(q[1] for q in poly) < zy0 or min(q[1] for q in poly) > zy1):
            continue
        if mounted and okind == "wall" and overlaps(F, poly):
            on_wall = True
            if window_walls is not None and product.category in GLAZED and ref in scan_walls and ref not in window_walls:
                add("no_window_wall", Verdict.NO_FIT, ref, label=NO_WINDOW_WALL_LABEL)
            continue  # 문이 달린 벽
        if hung and okind == "wall":  # 걸어 둔 벽은 겹치지만 않으면 된다 (벽과의 여유는 보지 않는다)
            if overlaps(F, poly):
                add("hits_wall", Verdict.NO_FIT, ref)
            continue
        if overlaps(F, poly):
            if _lo >= base + h_m - EPS and okind != "wall":
                add("clearance_blocked", Verdict.NO_FIT, ref)
            else:
                add(hit_code[okind], Verdict.NO_FIT, ref)
        elif overlaps(R, poly):
            add("clearance_blocked", Verdict.NO_FIT, ref)
        elif D is not None and overlaps(D, poly):
            if product.category in DOOR_CATEGORIES:
                front_candidate = True
            else:
                add("front_blocked", Verdict.NO_FIT, ref, label=DOOR_BLOCKED_LABEL if mounted else None)
        elif overlaps(M, poly):
            add("tight", Verdict.CONDITIONAL, ref)
        elif P is not None and overlaps(P, poly):
            passage_candidate = True
    if mounted and not on_wall:
        add("not_on_wall", Verdict.NO_FIT, label=None if product.sku == DOOR_SKU else WINDOW_OFF_WALL_LABEL)
    if front_candidate or passage_candidate:
        from .gaps import front_clearances
        spaces = front_clearances(room, front_product, front_pose, cfg, others, hidden, base,
                                  front_requirement=front_requirement, excluded_ids={host_id})
        front = spaces.get("front", {})
        passage = spaces.get("passage", {})
        if front.get("ok") is False:
            have, need = front["mm"], front["need_mm"]
            short = round(need - have, 6)
            assumed = "가정 " if front_assumed else ""
            add("front_blocked", Verdict.NO_FIT, front["ref"], have_mm=have, need_mm=need,
                short_mm=short, basis=front["basis"], source=front.get("source"),
                label=f"문 앞 공간이 {short:g} mm 부족해요 (현재 {have:g} / {assumed}필요 {need:g} mm)")
        elif passage.get("ok") is False:
            have, need = passage["mm"], passage["need_mm"]
            short = round(need - have, 6)
            word = "문을 열었을 때 통로" if passage["after_opening"] else "제품 앞 통로"
            add("passage_narrow", Verdict.CONDITIONAL, passage["ref"], have_mm=have, need_mm=need,
                short_mm=short, basis="design",
                label=f"{word}가 {short:g} mm 좁아요 (현재 {have:g} / 일반 기준 {need:g} mm)")

    # 천장: 가장 가까운 벽 높이 (후드는 천장에 닿게 다는 것이라 보지 않는다)
    if room.walls and not hood:
        wall, _ = _nearest_wall(room, c)
        height = _wall_height(wall)
        slack = height - (base + h_m + top)
        if height <= 0:
            add("ceiling_unknown", Verdict.CONDITIONAL, wall.wall_id)
        elif slack < -EPS:
            add("ceiling_low", Verdict.NO_FIT, wall.wall_id)
        elif slack < margin - EPS:
            add("ceiling_tight", Verdict.CONDITIONAL, wall.wall_id)

    # 문·창 (방 가운데는 한 번만 잰다: 자리 찾기가 이 함수를 제품마다 수천 번 부른다)
    ctr = room_center(room) if room.openings else None
    for op in room.openings:
        if not op.wall_id:
            continue
        try:
            wall = room.wall(op.wall_id)
        except KeyError:
            continue
        f = g.WallFrame(tuple(wall.start), tuple(wall.end), ctr)
        t = _thick(wall) / 2
        a, b = op.offset_m, op.offset_m + op.width_m
        if op.type == "door":
            # 문 앞뒤로 문짝만큼(최대 0.9 m)은 비워 둔다: 어느 쪽으로 열리는지 스캔으로는 모르고, 드나들 자리도 필요하다
            if not door_free:
                dep, a2, b2 = min(op.width_m, DOOR_SWING_MAX_M), a + DOOR_EDGE_M, b - DOOR_EDGE_M
                inner = [f.to_world(a2, t), f.to_world(b2, t), f.to_world(b2, t + dep), f.to_world(a2, t + dep)]
                outer = [f.to_world(a2, -t), f.to_world(b2, -t), f.to_world(b2, -t - dep), f.to_world(a2, -t - dep)]
                if overlaps(F, inner) or overlaps(F, outer):
                    add("door_blocked", Verdict.NO_FIT, op.opening_id)
        elif op.type == "window" and not mounted and base + h_m > op.sill_m + EPS:  # 창 자리에 단 문·창은 창을 바꾼 것 (replaced_openings)
            band = [f.to_world(a, t), f.to_world(b, t), f.to_world(b, t + cfg.snap_m), f.to_world(a, t + cfg.snap_m)]
            if overlaps(R, band):
                add("covers_window", Verdict.CONDITIONAL, op.opening_id)

    if front_assumed:
        add("front_space_assumed", Verdict.CONDITIONAL,
            label=f"문 열림 공간 정보 없음 (앞 {cfg.front_default_mm:.0f} mm로 가정)")

    # 들여오는 길: 가장 넓은 문으로도 제품의 가장 얇은 쪽이 못 지나가면 확인 필요
    doors = [op for op in room.openings if op.type in ("door", "opening") and op.width_m > 0]
    if doors:
        widest = max(doors, key=lambda op: op.width_m)
        if min(w_m, d_m) > widest.width_m + EPS or (widest.height_m > 0 and sorted((w_m, h_m, d_m))[1] > widest.height_m + EPS):
            add("entry_narrow", Verdict.CONDITIONAL, widest.opening_id)

    # 도면으로 만든 벽 가운데 스캔이 못 본 곳 앞이면 확인 필요 (지예, 2026-12-03)
    for wall in room.walls:
        if wall.seen_m is None:
            continue
        a, b = tuple(wall.start), tuple(wall.end)
        if min(g.point_segment_distance(q, a, b) for q in F) > _thick(wall) / 2 + PLAN_NEAR_M:
            continue
        L = math.dist(a, b) or 1.0
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        ts = [(q[0] - a[0]) * u[0] + (q[1] - a[1]) * u[1] for q in F]
        s0, s1 = wall.seen_m
        if s1 - s0 < 0.01 or min(ts) < s0 - SEEN_SLACK_M or max(ts) > s1 + SEEN_SLACK_M:
            add("plan_only", Verdict.CONDITIONAL, wall.wall_id)
            break

    if product.clearance_mm.side_total is not None:
        # 사각형 R에는 좌우 각각의 여유만 넣는다. 편측 조건은 실제 틈을 별도로 비교한다.
        from .gaps import measure
        side_gaps = measure(room, product, pose, cfg, others, [*hidden, *([host["id"]] if host else [])], base, include_front=False)
        side_gap = side_gaps.get("side_any") or {}
        if side_gap.get("ok") is False:
            add("side_clearance_blocked", Verdict.NO_FIT, side_gap.get("ref"),
                label=f"한쪽 옆 여유가 {product.clearance_mm.side_total:g} mm 이상이어야 해요")
        elif side_gap.get("ok") is None:
            add("side_clearance_unknown", Verdict.CONDITIONAL)
        need_width = product.required_space_mm.w
        if need_width is not None and need_width > product.product_dims_mm.w + product.clearance_mm.side_total:
            # 전체 필요 폭이 별도로 더 크면 두 틈의 합계도 검사하되, 반씩 강제 배분하지 않는다.
            left, right = side_gaps["left"]["mm"], side_gaps["right"]["mm"]
            if left is None or right is None:
                add("side_clearance_unknown", Verdict.CONDITIONAL)
            elif left + product.product_dims_mm.w + right < need_width - .5:
                add("clearance_blocked", Verdict.NO_FIT, label=f"설치에 필요한 전체 폭 {need_width:g} mm가 부족해요")
    if clear_unknown:
        add("clearance_unknown", Verdict.CONDITIONAL, label=clearance_unknown_label(clear_unknown))
    if cfg.scanned_max_conditional:
        add("scan_based", Verdict.CONDITIONAL)
    from .motion_space import check_motion_space
    for check in check_motion_space(room, product, pose, others=others, hidden=hidden, base=base):
        state = Verdict(check["verdict"])
        details = {k: v for k, v in check.items() if k not in {"code", "verdict", "ref", "label"}}
        add(check["code"], state, check.get("ref"), label=check["label"], **details)
    v = worst(verdicts) if verdicts else Verdict.FIT
    return PoseResult(v, pose, reasons, F, R, (w_m, h_m, d_m), base, host_id)


# ---------- 알맞은 자리 찾기 ----------
_RANK = {Verdict.FIT: 0, Verdict.CONDITIONAL: 1, Verdict.UNKNOWN: 2, Verdict.NO_FIT: 3}


def find_spot(room: Room, product: Product, cfg: FitConfig | None = None, others: Iterable[dict] = (),
              hidden: Iterable[str] = (), step_m: float = 0.1,
              near: Iterable[tuple[g.Pt, float]] = (), window_walls: Optional[Iterable[str]] = None,
              where=None) -> Optional[PoseResult]:
    """벽을 따라 step_m 간격으로 등을 붙여 놓아 보고 가장 잘 들어가는 자리를 고른다.
    where: 가운데 점을 받아 찾아도 되는 곳인지 돌려주는 함수 (영역 안만 찾을 때, recommender.areas).
    적합 > 조건부 순, 같으면 걸리는 이유가 적은 곳, 그다음 벽 가운데에 가까운 곳. 어디에도 안 들어가면 None.
    near: (가운데, 폭의 반) 목록. 주면 그중 가장 가까운 것 바로 옆을 먼저 고른다 (식기세척기는 싱크대 옆)."""
    cfg = cfg or FitConfig()
    size = product_size(product)
    if size is None or not room.walls:
        return None
    others, hidden, near = list(others), list(hidden), list(near)
    window_walls = None if window_walls is None else set(window_walls)
    w_m, _, d_m = size
    side, back, _, _ = _clear(product)
    margin = cfg.margin_scanned_mm / 1000
    hung = mount_kind(product) == WALL
    best, best_key = None, None

    def away(c: g.Pt) -> float:  # 가장 가까운 조리대 끝에서 떨어진 거리 (10 cm 단위로 뭉쳐 본다)
        return round(min((max(0.0, math.dist(c, q) - half_w - w_m / 2) for q, half_w in near), default=0.0), 1)

    for wall in room.walls:
        if wall.wall_id in hidden:  # 철거한 벽에는 붙이지 않는다
            continue
        if window_walls is not None and product.category in GLAZED and wall.wall_id not in window_walls:
            continue  # 창은 창이 있던 벽에서만 자리를 찾는다
        f = _inward(room, wall)
        half = w_m / 2 + side + margin
        if f.length < 2 * half:
            continue
        nx, ny = f.v_axis
        v = _thick(wall) / 2 + d_m / 2 + (0.0 if hung else back + margin)  # 벽걸이는 벽에 바로 건다
        if product.category in MOUNTED:
            v = 0.0  # 문·창은 벽 가운데 줄에 단다
        n = int((f.length - 2 * half) / step_m) + 1
        for i in range(n):
            u = half + i * step_m
            pose = Pose(f.to_world(u, v), math.atan2(ny, nx), wall.wall_id)
            if where is not None and not where(pose.center_xz):
                continue
            r = check_pose(room, product, pose, cfg, others=others, hidden=hidden, window_walls=window_walls)
            if r.verdict == Verdict.NO_FIT:
                continue
            key = (_RANK[r.verdict], away(pose.center_xz), len(r.reasons), abs(u - f.length / 2))
            if best_key is None or key < best_key:
                best, best_key = r, key
    return best
