"""도면 그림을 만든 집 밑에 까는 자리. 그림 속 벽 줄(px)에 만든 벽 줄(m)을 가로·세로 따로 맞춘다.

집은 적힌 치수로 짓고 그림은 치수와 꼭 같은 비율로 그려져 있지 않다 (집도면: 가로 40.9, 세로 41.8 mm/px).
집 테두리 상자 하나로 한 배율을 잡으면 안쪽 벽이 몇 px씩 밀려 보인다.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

NEAR_PX = (8.0, 6.0)  # 처음 잡은 자리에서 이만큼 안의 벽 줄만 짝짓는다 (두 번: 한 번 맞춘 뒤 더 좁게)
MIN_LEN_PX = 12       # 이보다 짧은 그림 벽은 문틀·기호일 수 있어 빼고 맞춘다
OVERLAP = 0.5         # 그림 벽과 만든 벽이 짧은 쪽 길이의 이만큼은 나란히 겹쳐야 같은 벽
MIN_LINES = 3         # 한 축에 서로 다른 벽 줄이 이만큼은 있어야 그 축 배율을 다시 잡는다
MIN_SPREAD = 0.5      # 그 줄들이 집 폭의 이만큼은 벌어져 있어야


def drawn_walls(path: Path) -> tuple:
    """그림 파일에서 찾은 벽 줄. 같은 파일은 다시 읽지 않는다 (벽 확인 화면을 열 때마다 부른다)"""
    return _drawn(str(path), path.stat().st_mtime_ns)


@lru_cache(maxsize=8)
def _drawn(path: str, _changed: int) -> tuple:
    from worker.plan_pixels import find_walls

    with Image.open(path) as im:
        return tuple(find_walls(im.convert("RGB")))


def _lines(walls, horiz: bool) -> list[tuple[float, float, float]]:
    """곧은 벽의 (줄 자리, 시작, 끝) m. 가로벽은 y 줄, 세로벽은 x 줄"""
    i, j = (1, 0) if horiz else (0, 1)
    return [(w.start[i], min(w.start[j], w.end[j]), max(w.start[j], w.end[j]))
            for w in walls if abs(w.start[i] - w.end[i]) < 1e-6]


def _pairs(px_walls, lines, horiz: bool, k, o, tol: float) -> list[tuple[float, float, float]]:
    """그림 벽마다 가장 가까운 만든 벽 줄: [(그림 px, 만든 자리 m, 겹친 길이 px)]"""
    kk, ka = (k[1], k[0]) if horiz else (k[0], k[1])
    oo, oa = (o[1], o[0]) if horiz else (o[0], o[1])
    out = []
    for p in px_walls:
        if p.horiz != horiz or p.length < MIN_LEN_PX:
            continue
        best = None
        for pos, a, b in lines:
            over = min(p.b, oa + b * ka) - max(p.a, oa + a * ka)
            d = abs(oo + pos * kk - p.pos)
            if over >= OVERLAP * min(p.length, (b - a) * ka) and d <= tol and (best is None or d < best[0]):
                best = (d, pos, over)
        if best:
            out.append((p.pos, best[1], best[2]))
    return out


def refit(px_walls, walls, k: float, ox: float, oy: float) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """처음 잡은 자리(px = o + m·k)에서 시작해 축마다 (배율 px/m, 원점 px)을 다시 잡는다. 벽 줄이 모자라면 None"""
    ks, os_ = [k, k], [ox, oy]
    for tol in NEAR_PX:
        new = []
        for horiz in (False, True):
            lines = _lines(walls, horiz)
            rows = _pairs(px_walls, lines, horiz, ks, os_, tol)
            at = sorted({m for _, m, _ in rows})
            full = max((v[0] for v in lines), default=0) - min((v[0] for v in lines), default=0)
            if len(at) < MIN_LINES or at[-1] - at[0] < MIN_SPREAD * full:
                return None
            kk, oo = np.polyfit([m for _, m, _ in rows], [p for p, _, _ in rows], 1, w=np.sqrt([v for _, _, v in rows]))
            new.append((float(kk), float(oo)))
        ks, os_ = [new[0][0], new[1][0]], [new[0][1], new[1][1]]
    return (ks[0], os_[0]), (ks[1], os_[1])


MESH_PX = 4        # 그림을 늘이고 줄이는 칸 (출력 px)
COVER_M = 0.2      # 만든 벽 끝에서 이만큼 밖까지는 그 벽 줄이 그 자리 그림을 끈다


def _anchors(px_walls, walls, horiz: bool, fx, fy, tol: float) -> list[tuple[float, float, float, float]]:
    """만든 벽 줄마다 그림에서 같은 벽: [(만든 자리 m, 그림 벽이 축 맞춤 자리에서 비낀 px, 덮는 시작 m, 끝 m)]"""
    (kk, oo), (ka, oa) = (fy, fx) if horiz else (fx, fy)
    out = []
    for pos, a, b in _lines(walls, horiz):
        at, lo, hi = oo + pos * kk, oa + a * ka, oa + b * ka
        near = [p for p in px_walls if p.horiz == horiz and abs(p.pos - at) <= tol
                and min(p.b, hi) - max(p.a, lo) >= OVERLAP * min(p.length, hi - lo)]
        if near:
            out.append((pos, min(near, key=lambda p: abs(p.pos - at)).pos - at, a - COVER_M, b + COVER_M))
    return out


def _shift(anchors, across: float, along: float) -> float:
    """across(그 축 m) 자리의 그림 비낌 px: 이 자리(along m)를 덮는 벽 줄 중 바로 앞·뒤 둘 사이를 잇는다"""
    rows = sorted((pos, d) for pos, d, a, b in anchors if a <= along <= b)
    if not rows:
        return 0.0
    below = [r for r in rows if r[0] <= across]
    above = [r for r in rows if r[0] >= across]
    if not below or not above:
        return (below or above)[-1 if below else 0][1]
    (p0, d0), (p1, d1) = below[-1], above[0]
    return d0 if p1 == p0 else d0 + (d1 - d0) * (across - p0) / (p1 - p0)


def fit_picture(im: Image.Image, px_walls, walls, fx: tuple[float, float], fy: tuple[float, float],
                tol: float = NEAR_PX[0]) -> Image.Image:
    """그림을 만든 집에 맞춰 칸마다 늘이고 줄인다. fx·fy = 축마다 (px/m, 원점 px) (refit). 결과 그림에서는 집 좌표 m가
    px = o + m·k (축마다 그 비율) 자리에 꼭 선다.
    도면은 칸마다 축척이 조금씩 다르게 그려져 있어(집도면 왼쪽 4,500 칸이 5% 짧다) 한 비율로 깔면 적힌 치수대로 선 벽과
    그림 벽이 몇 px 어긋난다. 벽 줄마다 그림 벽이 비낀 만큼을 재고, 벽 줄 사이는 그 둘을 이어 옮긴다.
    가로벽은 그 벽이 덮는 x 구간에서만 끌어서 왼쪽·오른쪽 날개가 서로 다르게 틀려도 각자 맞는다"""
    hx = _anchors(px_walls, walls, False, fx, fy, tol)
    hy = _anchors(px_walls, walls, True, fx, fy, tol)

    def src(u: float, v: float) -> tuple[float, float]:
        mx, my = (u - fx[1]) / fx[0], (v - fy[1]) / fy[0]
        return u + _shift(hx, mx, my), v + _shift(hy, my, mx)

    w, h = im.size
    mesh = []
    for y0 in range(0, h, MESH_PX):
        for x0 in range(0, w, MESH_PX):
            x1, y1 = min(x0 + MESH_PX, w), min(y0 + MESH_PX, h)
            quad = (*src(x0, y0), *src(x0, y1), *src(x1, y1), *src(x1, y0))
            mesh.append(((x0, y0, x1, y1), quad))
    return im.convert("RGB").transform(im.size, Image.MESH, mesh, Image.BILINEAR, fillcolor="white")
