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
