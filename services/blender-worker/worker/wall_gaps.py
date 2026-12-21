"""벽이 만나는 자리의 빈틈 재기와 모서리 메우기. 순수 계산.

room.json 벽은 가운데 줄 + 두께이고 3D는 벽마다 상자 하나(가운데 줄 길이 × 높이 × 두께)다.
- 끝이 모자란 벽: 벽 끝 면이 닿아야 할 벽 면에 못 미쳐 바닥이 띠로 보인다 (`end_gaps`).
- 빈 귀퉁이: 두 벽이 가운데 줄 끝에서 ㄱ자로 만나면 바깥 귀퉁이(두께 반 × 두께 반)가 비어 보인다 (`corner_notches`).
  3D 상자를 만들 때 한쪽 벽을 상대 벽 바깥 면까지 늘여 메운다 (`corner_fill`). room.json 벽 길이는 도면 치수 그대로 둔다.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

NEAR_M = 0.4    # 벽 끝에서 이 안에 다른 벽이 있는데 닿지 않으면 빈틈이다 (문은 0.55 m부터)
TOUCH_M = 0.001
SQUARE = 0.5    # 두 벽이 이만큼은 꺾여 만나야 모서리다 (sin)
MEET_M = 0.005  # 두 벽 가운데 줄 끝이 이 안에서 만나야 메울 모서리다


@dataclass(frozen=True)
class Slab:
    """위에서 본 벽 한 장: 가운데 줄 시작점, 방향, 길이, 두께 반, 높이"""
    id: str
    x: float
    y: float
    ux: float
    uy: float
    length: float
    half: float
    height: float = 0.0

    def local(self, p) -> tuple[float, float]:
        dx, dy = p[0] - self.x, p[1] - self.y
        return dx * self.ux + dy * self.uy, -dx * self.uy + dy * self.ux

    def dist(self, p) -> float:
        u, v = self.local(p)
        return math.hypot(max(-u, 0.0, u - self.length), max(abs(v) - self.half, 0.0))

    def end(self, i: int) -> tuple[float, float]:
        return (self.x, self.y) if i == 0 else (self.x + self.ux * self.length, self.y + self.uy * self.length)


def slabs_of_walls(walls) -> list[Slab]:
    out = []
    for w in walls:
        L = math.dist(w.start, w.end)
        if L < 1e-9:
            continue
        h = (w.measured.height_m if w.measured and w.measured.height_m else None) or w.scanned.height_m
        out.append(Slab(w.wall_id, w.start[0], w.start[1], (w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L, L,
                        (w.thickness_m or 0.1) / 2, h))
    return out


def slabs_of_boxes(boxes) -> list[Slab]:
    """glb 상자(boxes_for_room)의 벽: center (x, 높이, z), size (길이, 높이, 두께), yaw"""
    out = []
    for b in boxes:
        if b.get("kind") != "wall":
            continue
        L, H, t = b["size"]
        ux, uy = math.cos(b["yaw"]), math.sin(b["yaw"])
        out.append(Slab(b["name"], b["center"][0] - ux * L / 2, b["center"][2] - uy * L / 2, ux, uy, L, t / 2, H))
    return out


def end_gaps(slabs: list[Slab], near: float = NEAR_M) -> list[dict]:
    """벽 끝 면이 어느 벽에도 닿지 않는데 near 안에 다른 벽이 있는 자리. gap_m = 끝 면에서 그 벽 면까지"""
    out = []
    for s in slabs:
        for i, name in ((0, "start"), (1, "end")):
            p = s.end(i)
            face = [(p[0] - s.uy * s.half * k, p[1] + s.ux * s.half * k) for k in (-1.0, -0.5, 0.0, 0.5, 1.0)]
            best = min(((min(o.dist(q) for q in face), o) for o in slabs if o is not s), key=lambda r: r[0], default=None)
            if best and TOUCH_M < best[0] <= near:
                out.append({"wall": s.id, "end": name, "to": best[1].id, "gap_m": round(best[0], 4), "at": (round(p[0], 3), round(p[1], 3))})
    return out


def _corners(slabs: list[Slab]):
    """ㄱ자로 만나는 두 벽 끝과 그 바깥 귀퉁이 점: (a, a 끝, b, b 끝, 가운데 줄이 만나는 점, 귀퉁이)"""
    for n, a in enumerate(slabs):
        for b in slabs[n + 1:]:
            sin = a.ux * b.uy - a.uy * b.ux
            if abs(sin) < SQUARE:
                continue
            for i in (0, 1):
                for j in (0, 1):
                    pa, pb = a.end(i), b.end(j)
                    # 가운데 줄이 만나는 점: pa + da·ta = pb + db·tb (da·db는 벽 끝에서 바깥으로)
                    da = (-a.ux, -a.uy) if i == 0 else (a.ux, a.uy)
                    db = (-b.ux, -b.uy) if j == 0 else (b.ux, b.uy)
                    det = da[0] * -db[1] + db[0] * da[1]
                    rx, ry = pb[0] - pa[0], pb[1] - pa[1]
                    ta = (rx * -db[1] + db[0] * ry) / det
                    tb = (da[0] * ry - da[1] * rx) / det
                    k = 1 / abs(sin)
                    # 끝이 상대 벽 몸 안(가운데 줄에서 두께 반)까지 와 있어야 만난 것이다. 못 미친 끝은 end_gaps가 잡는다
                    if not (-b.half * k - TOUCH_M <= ta <= b.half * k + TOUCH_M and -a.half * k - TOUCH_M <= tb <= a.half * k + TOUCH_M):
                        continue
                    c = (pa[0] + da[0] * ta, pa[1] + da[1] * ta)
                    x = (c[0] + da[0] * b.half * k + db[0] * a.half * k, c[1] + da[1] * b.half * k + db[1] * a.half * k)
                    yield a, i, b, j, c, x, ta, tb, k


def _sliver(a: Slab, b: Slab) -> bool:
    """상대 벽 두께보다 짧은 조각(스캔 w10 2 cm)은 끝이 한 점에서 안 만나면 모서리를 이루지 않는다"""
    return a.length < 2 * b.half or b.length < 2 * a.half


def corner_notches(slabs: list[Slab], tol: float = 0.005) -> list[dict]:
    """ㄱ자 모서리 바깥 귀퉁이가 어느 벽에도 덮이지 않은 자리. size_m = 귀퉁이에서 가장 가까운 벽까지"""
    out = []
    for a, i, b, j, _c, x, ta, tb, _k in _corners(slabs):
        if (abs(ta) > MEET_M or abs(tb) > MEET_M) and _sliver(a, b):
            continue
        d = min(o.dist(x) for o in slabs)
        if d > tol:
            out.append({"walls": (a.id, b.id), "size_m": round(d, 4), "at": (round(x[0], 3), round(x[1], 3))})
    return out


def end_grow(s: Slab, others: list[Slab]) -> tuple[float, float]:
    """직접 그린 벽(decor:wall)의 끝이 다른 벽 몸 안에 있으면(ㄱ·T자) 그 벽 먼 쪽 면까지 늘일 길이 (start 쪽, end 쪽).
    3D 상자만 늘이고 그린 길이(size_m)는 그대로 둔다. 웹 wallcorner.js endGrow와 같은 규칙"""
    out = [0.0, 0.0]
    for e in (0, 1):
        p = s.end(e)
        dx, dy = (-s.ux, -s.uy) if e == 0 else (s.ux, s.uy)
        for o in others:
            nd = -o.uy * dx + o.ux * dy  # 끝에서 바깥으로 갈 때 o를 가로지르는 정도 (sin)
            if o.id == s.id or abs(nd) < SQUARE or o.dist(p) > TOUCH_M:
                continue
            out[e] = max(out[e], (math.copysign(o.half, nd) - o.local(p)[1]) / nd)
    return out[0], out[1]


def slab_of_placement(p: dict) -> Slab:
    """직접 그린 벽 배치: center_xz, yaw_rad(벽 정면 = 벽 방향 + 90°), size_m (길이, 높이, 두께)"""
    L, H, T = p["size_m"]
    a = p["yaw_rad"] - math.pi / 2
    ux, uy = math.cos(a), math.sin(a)
    return Slab(p.get("placement_id") or "", p["center_xz"][0] - ux * L / 2, p["center_xz"][1] - uy * L / 2, ux, uy, L, T / 2, H)


def corner_fill(slabs: list[Slab]) -> dict[str, tuple[float, float]]:
    """빈 귀퉁이마다 한쪽 벽을 상대 벽 바깥 면까지 늘인다: {벽 id: (start 쪽으로 늘일 m, end 쪽으로 늘일 m)}.
    높은 벽, 그다음 두꺼운 벽을 늘인다 (귀퉁이가 천장까지 찬다).
    두 벽 가운데 줄 끝이 한 점에서 만나는 모서리(도면 벽)는 상대 벽 두께의 반만큼 늘인다.
    끝이 한 점에서 안 만나는 모서리(스캔 벽, 옮긴 벽)는 상대 벽 바깥 면까지 덜 늘여도 되는 벽을 그만큼만 늘인다:
    잰 길이를 크게 바꾸지 않고 꼭짓점을 직각으로 채운다 (예전엔 이런 모서리를 비워 두어 파여 보였다)"""
    grow: dict[str, list[float]] = {}
    for a, i, b, j, _c, x, ta, tb, k in _corners(slabs):
        if min(o.dist(x) for o in slabs) <= TOUCH_M:
            continue
        ea, eb = ta + b.half * k, tb + a.half * k
        if abs(ta) <= MEET_M and abs(tb) <= MEET_M:
            first = (a.height, a.half) >= (b.height, b.half)
        elif _sliver(a, b):
            continue
        else:
            first = (ea, -a.half) <= (eb, -b.half)
        s, e, more = (a, i, ea) if first else (b, j, eb)
        if more <= TOUCH_M:
            continue
        g = grow.setdefault(s.id, [0.0, 0.0])
        g[e] = max(g[e], more)
    return {k: (v[0], v[1]) for k, v in grow.items()}
