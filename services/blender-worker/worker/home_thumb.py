"""'최근에 만든 집' 카드 그림: 집을 허리 높이에서 잘라 비스듬히 내려다본 모습을 SVG로 그린다.

128px로 줄여도 방 나눔이 보여야 해서 벽 윗면은 진하게, 바닥은 밝은 나무색으로 칠한다. 모든 벽을 같은 높이로 자르니
벽 윗면은 서로 가리지 않는다: 옆면·가구를 먼 것부터 그리고 윗면을 맨 나중에 얹는다.
"""
from __future__ import annotations

import math

from core.models import Room

from .glb import floor_rings
from .outline import floor_outline
from .wall_gaps import corner_fill, slabs_of_walls

W, H, PAD = 320, 240, 10   # 카드 그림 칸이 4:3
CUT_M = 1.1                # 자르는 높이
STEP_M = 0.5               # 비스듬한 벽·가구는 이 길이로 나눠 상자끼리 앞뒤를 가린다
EL = math.radians(52)      # 내려다보는 각도
STYLE = (".floor{fill:#e3c79c}.wall{fill:#d9d4ca}.wall2{fill:#bdb6a9}.top{fill:#45403a}.glass{fill:#7fb2d1}"
         ".thing{fill:#fbf8f2;stroke:#b9ad98;stroke-width:.7;stroke-linejoin:round}.thing2{fill:#d8cfbf}.thing3{fill:#fbf8f2}.lg{fill:#c9466c}.lg2{fill:#a50034}")


def _project(x: float, y: float, z: float) -> tuple[float, float]:
    """카메라는 -x, +z 쪽 위 (plan_render와 같은 방향)"""
    return (x + z) * math.sqrt(0.5), (z - x) * math.sqrt(0.5) * math.sin(EL) - y * math.cos(EL)


def _box(cx, cz, length, depth, yaw, y0, y1):
    """상자에서 보이는 면: (윗면, [(옆면, 오른쪽을 보는지)])"""
    c, s = math.cos(yaw), math.sin(yaw)
    at = lambda u, v: (cx + u * c - v * s, cz + u * s + v * c)  # noqa: E731
    a, b = length / 2, depth / 2
    ring = [at(-a, -b), at(a, -b), at(a, b), at(-a, b)]
    sides = []
    for i, (p, q) in enumerate(zip(ring, ring[1:] + ring[:1])):
        nx, nz = [(s, -c), (c, s), (-s, c), (-c, -s)][i]
        if nz - nx > 1e-6:  # 카메라 쪽을 보는 면
            sides.append(([_project(p[0], y0, p[1]), _project(q[0], y0, q[1]), _project(q[0], y1, q[1]), _project(p[0], y1, p[1])], nx + nz > 0))
    return [_project(x, y1, z) for x, z in ring], sides


def _slices(cx, cz, length, yaw):
    """집 방향과 나란하면 한 덩이, 비스듬하면 짧게 나눈 조각들"""
    n = max(1, math.ceil(length / STEP_M)) if abs(math.sin(2 * yaw)) > 0.1 else 1
    for i in range(n):
        u = (i + 0.5) / n * length - length / 2
        yield cx + u * math.cos(yaw), cz + u * math.sin(yaw), length / n


def _behind(a, b) -> float:
    """상자 a가 b보다 카메라에서 먼 쪽으로 떨어진 거리 (x0, x1, z0, z1). 음수면 그쪽으로는 겹친다"""
    return max(b[2] - a[3], a[0] - b[1])


def _far_first(solid: list) -> list:
    """가려지는 것부터. 가운데 거리로 줄 세우면 긴 벽이 앞에 놓인 가구를 덮어서, 화면에서 겹치는 둘씩 앞뒤를 본다"""
    solid = sorted(solid, key=lambda t: t[0][2] + t[0][3] - t[0][0] - t[0][1])
    back: list[list[int]] = [[] for _ in solid]
    for i, (a, _) in enumerate(solid):
        for j, (b, _) in enumerate(solid[:i]):
            if a[0] + a[2] >= b[1] + b[3] or b[0] + b[2] >= a[1] + a[3]:
                continue  # 화면에서 좌우로 떨어져 있다
            ab, ba = _behind(a, b), _behind(b, a)
            if not (ab > 0 and ba > 0):
                (back[j] if ab > ba else back[i]).append(i if ab > ba else j)
    out, seen = [], set()

    def put(i):
        if i not in seen:
            seen.add(i)
            for j in back[i]:
                put(j)
            out.append(solid[i])
    for i in range(len(solid)):
        put(i)
    return out


def thumb_svg(room: Room, state: dict | None = None) -> str | None:
    """집 전체가 들어가게 맞춘 그림. 그릴 것이 없으면 None"""
    solid: list[tuple[tuple, list]] = []  # (평면에서 차지하는 x0, x1, z0, z1, [(class, 다각형)])
    tops: list[tuple[str, list]] = []

    def add(cx, cz, length, depth, yaw, y0, y1, side, side2, top=None):
        if length < depth:  # 긴 쪽을 나눈다
            length, depth, yaw = depth, length, yaw + math.pi / 2
        for x, z, piece in _slices(cx, cz, length, yaw):
            lid, sides = _box(x, z, piece, depth, yaw, y0, y1)
            c, s = abs(math.cos(yaw)), abs(math.sin(yaw))
            hx, hz = (piece * c + depth * s) / 2, (piece * s + depth * c) / 2
            lid_kind = "thing3" if top == "thing" and piece < length else top  # 나눈 조각마다 테두리를 두르지 않는다
            faces = [(side2 if right else side, face) for face, right in sides] + ([(lid_kind, lid)] if top else [])
            solid.append(((x - hx, x + hx, z - hz, z + hz), faces))

    grow = corner_fill(slabs_of_walls(room.walls))
    for w in room.walls:
        dx, dz = w.end[0] - w.start[0], w.end[1] - w.start[1]
        L = math.hypot(dx, dz)
        if L < 1e-6:
            continue
        yaw, thick, (g0, g1) = math.atan2(dz, dx), max(w.thickness_m or 0.1, 0.1), grow.get(w.wall_id, (0.0, 0.0))
        at, parts = -g0, []  # 문·트인 곳은 비우고 창은 유리로
        for o in sorted((o for o in room.openings if o.wall_id == w.wall_id), key=lambda o: o.offset_m):
            a, b = max(o.offset_m, at), min(o.offset_m + o.width_m, L)
            if b <= a:
                continue
            parts += [(at, a, "top")] + ([(a, b, "glass")] if o.type == "window" else [])
            at = b
        for a, b, kind in parts + [(at, L + g1, "top")]:
            if b - a < 0.01:
                continue
            u = (a + b) / 2
            x, z = w.start[0] + dx / L * u, w.start[1] + dz / L * u
            add(x, z, b - a, thick, yaw, 0, CUT_M, "wall", "wall2")
            tops.append((kind, _box(x, z, b - a, thick, yaw, 0, CUT_M)[0]))

    for o in room.objects:
        y0 = o.position[1] - o.bbox_m.h / 2
        if y0 < CUT_M:
            add(o.position[0], o.position[2], o.bbox_m.w, o.bbox_m.d, o.yaw_rad, max(y0, 0), min(y0 + o.bbox_m.h, CUT_M), "thing2", "thing2", "thing")
    for p in (state or {}).get("placements") or []:
        y0, (w_, h_, d_) = p.get("base_m") or 0.0, p["size_m"]
        if y0 < CUT_M:
            k = "thing" if p.get("cab") or str(p["sku"]).startswith("decor:") else "lg"  # 빨강은 LG 제품만
            add(*p["center_xz"], w_, d_, p["yaw_rad"] - math.pi / 2, y0, min(y0 + h_, CUT_M), k + "2", k + "2", k)

    rings = floor_rings(room)
    whole = floor_outline(room.walls)
    if whole and whole not in rings:  # 스캔 바닥이 집 일부만이어도 벽 안은 바닥이다
        rings.append(whole)
    shapes = [("floor", [_project(x, 0, z) for x, z in r]) for r in rings]
    shapes += [f for _, faces in _far_first(solid) for f in faces] + tops

    if not shapes:
        return None
    xs, ys = [x for _, p in shapes for x, _ in p], [y for _, p in shapes for _, y in p]
    x0, y0, wide, tall = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    k = min((W - 2 * PAD) / max(wide, 1e-6), (H - 2 * PAD) / max(tall, 1e-6))
    ox, oy = (W - wide * k) / 2 - x0 * k, (H - tall * k) / 2 - y0 * k
    paths = "".join(f'<path class="{c}" d="M{" ".join(f"{x * k + ox:.1f},{y * k + oy:.1f}" for x, y in p)}Z"/>' for c, p in shapes)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><style>{STYLE}</style>{paths}</svg>'
