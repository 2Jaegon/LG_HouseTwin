"""도면 그림 픽셀에서 벽을 찾는다. AI 없이 코드가 찾는다. 순수 계산 (numpy).

벽은 도면에서 가장 어둡고 두꺼운 가로·세로 띠다. 글자·치수선·창 선·가구 선은 가늘거나 짧아서 걸러진다.
- 어두운 무채색 픽셀만 본다 (칠한 바닥색은 채도가 있어 빠진다).
- 한 방향으로 길게 이어진 픽셀만 남기고, 그 띠를 벽 조각으로 묶는다. 띠 가운데가 벽 중심선이다.
- 같은 줄 위에서 끊긴 벽(문·창 자리)은 이어 붙이고 끊긴 자리를 gaps로 남긴다.
- 벽 끝은 만나는 벽의 중심선까지 맞춘다.
좌표는 그림 픽셀(왼쪽 위 0, 오른쪽·아래가 +). mm로 바꾸는 일은 worker/plan_vector.py가 한다.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from PIL import Image

LUM_MAX = 165        # 이보다 밝으면 벽이 아니다 (회색으로 칠한 벽까지 잡는다)
SAT_MAX = 50         # 채도가 이보다 크면 칠한 바닥이다
FIRST_RUN = 0.03     # 처음엔 그림 긴 변의 3% 넘게 이어진 선만 보고 벽 두께를 어림한다
RUN_PER_THICK = 1.4  # 벽 조각은 바깥벽 두께의 이만큼 넘게 길어야 한다 (가로지르는 벽의 두께보다는 길게)
MIN_RUN_PX = 6
THIN_RATIO = 0.3     # 벽 두께(중앙값)의 이만큼보다 얇으면 선이다 (가구·문짝·창 선)
MIN_THICK_PX = 2
SAME_LINE_PX = 1.5   # 중심선이 이만큼 안이면 같은 줄
SAME_THICK = 1.7     # 두께가 이 배 넘게 다르면 다른 벽 (같은 줄이어도 잇지 않는다)
MAX_GAP = 0.25       # 집 긴 변의 이만큼까지 끊긴 자리는 문·창으로 보고 잇는다
GLAZED_GAP = 0.6     # 끊긴 자리에 창 선(가는 선)이 지나가면 이만큼 길어도 잇는다
GLAZED_COVER = 0.6   # 끊긴 자리의 이만큼 넘는 곳에 선이 있으면 창
LONE_PER_THICK = 8   # 바깥벽 두께의 이만큼보다 짧은 조각은 긴 벽에 이어져 있어야 벽이다 (아니면 글자·가구)
TREAD_MIN = 3        # 얇은 나란한 선이 이만큼 넘게 고르게 늘어서면 계단 디딤판이다 (벽이 아니다)
TREAD_THIN = 0.6     # 디딤판은 벽 두께(중앙값)의 이만큼보다 얇다 (집도면: 벽 4~7 px, 디딤판 2 px)
TREAD_GAP = 0.4      # 디딤판 사이는 디딤판 길이의 이만큼보다 가깝다
TREAD_STEP = 3.0     # 그리고 벽 두께의 이만큼보다 가깝다 (디딤판 250~300 mm, 방 사이 벽은 1 m 넘게 떨어진다)
TREAD_SPAN = 0.4     # 가운데 난간으로 반쯤 끊긴 디딤판도 같은 계단으로 본다
CENTER_JUMP_PX = 1.0
THICK_JUMP = 2.5     # 한 띠 안에서 두께가 이 배 넘게 바뀌면 다른 것으로 나눈다 (벽 ↔ 문짝 선)
SOLID_RUN = 0.7      # 벽 두께의 이만큼 이어 칠해져 있으면 벽이 이어진 곳
MIN_OPEN_PX = 2      # 끊긴 자리 안에서 벽 띠 가운데가 이만큼 넘게 비어야 열린 자리다
SKEW_MAX = 5.0       # 스캔·사진 도면이 이만큼(도)까지 기울어도 바로 세운다
SKEW_PX = 800        # 기울기는 이만큼(긴 변 px)으로 줄인 그림에서 잰다
SKEW_MIN = 0.05      # 이보다 덜 기울었으면 그대로 둔다  # 한 띠 안에서 중심이 이만큼 넘게 바뀌면 다른 벽으로 나눈다


@dataclass
class PxWall:
    horiz: bool
    pos: float          # 중심선 자리 (가로벽은 y, 세로벽은 x)
    a: float            # 시작 (가로벽은 x, 세로벽은 y)
    b: float            # 끝
    thick: float
    gaps: list[tuple[float, float, bool]] = field(default_factory=list)  # (시작, 끝, 창 선이 있는지)
    apart: bool = False  # 곧게 그린 한 줄을 위·아래 치수가 달라 나눈 조각: 이어 그린 벽 줄에 맞추지 않고 제 치수대로 선다

    @property
    def length(self) -> float:
        return self.b - self.a


def dark_mask(img: Image.Image) -> np.ndarray:
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    sat = a.max(axis=2) - a.min(axis=2)
    return (lum < LUM_MAX) & (sat < SAT_MAX)


def _runs(row: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
    return np.flatnonzero(d == 1), np.flatnonzero(d == -1)


def _long_runs(mask: np.ndarray, k: int) -> np.ndarray:
    """가로로 k px 넘게 이어진 픽셀만 남긴다"""
    out = np.zeros_like(mask)
    for i, row in enumerate(mask):
        s, e = _runs(row)
        for a, b in zip(s, e):
            if b - a >= k:
                out[i, a:b] = True
    return out


def _components(m: np.ndarray) -> list[tuple[int, int, int, int]]:
    """맞닿은 가로 run들을 묶은 덩어리의 (r0, r1, c0, c1). c1은 끝(포함 안 함)"""
    comps: list[list[int]] = []
    active: list[list[int]] = []
    for r, row in enumerate(m):
        s, e = _runs(row)
        nxt = []
        for a, b in zip(s.tolist(), e.tolist()):
            hits = [c for c in active if not (b <= c[2] or a >= c[3])]
            if not hits:
                hit = [r, r, a, b]
                comps.append(hit)
            else:
                hit = hits[0]
                for o in hits[1:]:  # 한 run이 두 덩어리에 걸치면 하나로 합친다
                    hit[0], hit[2], hit[3] = min(hit[0], o[0]), min(hit[2], o[2]), max(hit[3], o[3])
                    comps = [c for c in comps if c is not o]
                    active = [c for c in active if c is not o]
                    nxt = [c for c in nxt if c is not o]
                hit[1], hit[2], hit[3] = r, min(hit[2], a), max(hit[3], b)
            if not any(c is hit for c in nxt):
                nxt.append(hit)
        active = nxt
    return [tuple(c) for c in comps]


def _bands(m: np.ndarray, horiz: bool) -> list[PxWall]:
    """한 방향(가로) 마스크의 덩어리를 중심선이 일정한 벽 조각으로 나눈다.
    한 열에 두꺼운 구간이 둘 넘게 있으면(나란한 두 벽이 두꺼운 벽으로 이어져 한 덩어리) 따로 따라간다.
    가장 두꺼운 구간의 반보다 가는 구간은 붙은 가는 선이라 뺀다."""
    out: list[PxWall] = []
    for r0, r1, c0, c1 in _components(m):
        sub = m[r0:r1 + 1, c0:c1]
        tracks: list[dict] = []  # 따라가는 조각: start, 열마다 (중심, 두께)

        def close(tr: dict, j: int) -> None:
            seg = tr["cols"]
            out.append(PxWall(horiz, float(np.median([x[0] for x in seg])), float(c0 + tr["start"]), float(c0 + j),
                              float(np.median([x[1] for x in seg]))))

        for j in range(sub.shape[1] + 1):
            runs = []
            if j < sub.shape[1]:
                s, e = _runs(sub[:, j])
                if len(s):
                    top = int((e - s).max())
                    runs = [(r0 + (a + b) / 2, float(b - a)) for a, b in zip(s.tolist(), e.tolist()) if (b - a) * 2 >= top]
            left = list(runs)
            keep = []
            for tr in tracks:
                ref = np.median([x[0] for x in tr["cols"]])
                ref_t = np.median([x[1] for x in tr["cols"]])
                # 두께가 확 바뀌어도 나눈다: 벽 가운데를 지나는 문짝 선(1 px)이 벽에 붙으면 벽까지 가는 선이 된다
                hit = next((c for c in left if abs(c[0] - ref) <= CENTER_JUMP_PX and ref_t / THICK_JUMP <= c[1] <= ref_t * THICK_JUMP), None)
                if hit is None:
                    close(tr, j)
                    continue
                left.remove(hit)
                tr["cols"].append(hit)
                keep.append(tr)
            tracks = keep + [{"start": j, "cols": [c]} for c in left]
    return out


def _raw(mask: np.ndarray, horiz: bool, k: int) -> list[PxWall]:
    m = mask if horiz else mask.T
    return _bands(_long_runs(m, k), horiz)


def _same_line(p: PxWall, q: PxWall) -> bool:
    return p.horiz == q.horiz and abs(p.pos - q.pos) <= SAME_LINE_PX and \
        max(p.thick, q.thick) <= SAME_THICK * min(p.thick, q.thick)


def _glazed(m: np.ndarray, w: PxWall, a: float, b: float) -> bool:
    """벽 띠 안의 끊긴 자리에 가는 선이 지나가는지 (창)"""
    r0, r1 = int(w.pos - w.thick / 2), int(np.ceil(w.pos + w.thick / 2))
    cols = m[max(r0, 0):r1 + 1, int(np.ceil(a)):int(b)]
    return cols.shape[1] > 0 and cols.any(axis=0).mean() >= GLAZED_COVER


def solid_cols(m: np.ndarray, w: PxWall, a: float, b: float) -> np.ndarray:
    """[a, b]의 열마다 벽이 그대로 칠해져 있는지: 벽 띠 자리(앞뒤 1.5 px 여유)에 벽 두께의 SOLID_RUN만큼 이어 칠한 곳이 있다.
    벽 띠는 상판·가구가 붙으면 1~2 px씩 흔들린다. 창 선은 1 px짜리 여러 줄이라 이어 칠한 곳이 짧다"""
    r0, r1 = int(np.floor(w.pos - w.thick / 2 - 1.5)), int(np.ceil(w.pos + w.thick / 2 + 1.5))
    sub = m[max(r0, 0):r1 + 1, int(np.ceil(a)):int(b)]
    if sub.size == 0:
        return np.zeros(sub.shape[1], dtype=bool)
    cur = np.zeros(sub.shape[1], dtype=np.int32)
    best = cur.copy()
    for row in sub:
        cur = (cur + 1) * row
        best = np.maximum(best, cur)
    return best >= max(2.0, SOLID_RUN * w.thick)


def _open_parts(m: np.ndarray, w: PxWall, a: float, b: float) -> list[tuple[float, float, bool]]:
    """끊긴 자리 [a, b] 중 정말 열린 곳들 (시작, 끝, 창 선이 있는지).

    벽에 붙은 주방 상판처럼 띠가 굵어졌다 줄었다 하면 가운데 자리가 흔들려 조각이 나뉘지만, 벽 띠 가운데가
    그대로 칠해져 있으면 벽은 이어져 있다. 창살 선처럼 벽 두께보다 짧게 칠해진 곳은 열린 자리로 잇는다."""
    c0 = int(np.ceil(a))
    solid = solid_cols(m, w, a, b)
    if len(solid) == 0:
        return [(a, b, _glazed(m, w, a, b))]
    s, e = _runs(solid)
    for x, y in zip(s, e):
        if y - x <= max(3, w.thick):
            solid[x:y] = False
    out = []
    s, e = _runs(~solid)
    for x, y in zip(s.tolist(), e.tolist()):
        ga, gb = (a if x == 0 else c0 + x), (b if y == len(solid) else c0 + y)
        if gb - ga >= MIN_OPEN_PX:
            out.append((ga, gb, _glazed(m, w, ga, gb)))
    return out


def _join(segs: list[PxWall], span: float, m: np.ndarray) -> list[PxWall]:
    """같은 줄에서 끊긴 조각을 잇는다. 겹치면 합치고, 벌어진 자리는 gaps로 남긴다"""
    out: list[PxWall] = []
    for s in sorted(segs, key=lambda s: s.a):
        prev = None
        line = [o for o in out if _same_line(o, s)]
        if line:
            o = max(line, key=lambda o: o.b)
            gap = s.a - o.b
            if gap <= MAX_GAP * span or (gap <= GLAZED_GAP * span and _glazed(m, o, o.b, s.a)):
                prev = o
        if prev is None:
            out.append(PxWall(s.horiz, s.pos, s.a, s.b, s.thick, list(s.gaps)))
            continue
        if s.a > prev.b:
            prev.gaps += _open_parts(m, prev, prev.b, s.a)
        w0, w1 = prev.length, s.length
        prev.pos = (prev.pos * w0 + s.pos * w1) / (w0 + w1)
        prev.thick = (prev.thick * w0 + s.thick * w1) / (w0 + w1)
        prev.b = max(prev.b, s.b)
    return out


def _snap_ends(walls: list[PxWall]) -> dict[int, set[int]]:
    """벽 끝을 만나는 벽의 중심선으로 옮긴다 (그림에서는 바깥 면까지 칠해져 있다). 벽마다 닿은 벽 번호들"""
    touched: dict[int, set[int]] = {}
    for i, w in enumerate(walls):
        for end in ("a", "b"):
            e = getattr(w, end)
            best = None
            for j, p in enumerate(walls):
                if p.horiz == w.horiz:
                    continue
                reach = max(p.thick, w.thick) / 2 + 2  # 만나는 벽 두께가 띠마다 달라 둘 중 두꺼운 쪽으로
                if abs(p.pos - e) <= reach and p.a - w.thick / 2 - 2 <= w.pos <= p.b + w.thick / 2 + 2:
                    if best is None or abs(p.pos - e) < abs(best[0] - e):
                        best = (p.pos, j)
            if best is not None:
                setattr(w, end, best[0])
                touched.setdefault(i, set()).add(best[1])
                touched.setdefault(best[1], set()).add(i)
    return touched


def _kept(walls: list[PxWall], touched: dict[int, set[int]], long_px: float) -> list[PxWall]:
    """긴 벽과, 닿은 벽을 따라가면 긴 벽에 이르는 벽만 남긴다. 짧은 조각끼리만 닿은 것은 글자·가구 획이다"""
    keep = {i for i, w in enumerate(walls) if w.length >= long_px}
    todo = list(keep)
    while todo:
        for j in touched.get(todo.pop(), ()):
            if j not in keep:
                keep.add(j)
                todo.append(j)
    return [w for i, w in enumerate(walls) if i in keep]


def _treads(walls: list[PxWall], median: float) -> set[int]:
    """계단 디딤판: 얇고, 같은 자리에서 시작하고 끝나며, 촘촘히 고르게 늘어선 나란한 선들. 그 번호들"""
    out: set[int] = set()
    for horiz in (True, False):
        thin = sorted((i for i, w in enumerate(walls) if w.horiz == horiz and w.thick <= TREAD_THIN * median),
                      key=lambda i: walls[i].pos)
        for i in thin:
            w = walls[i]
            tol = 0.1 * w.length + 2
            group = [j for j in thin if walls[j].a >= w.a - tol and walls[j].b <= w.b + tol
                     and walls[j].length >= TREAD_SPAN * w.length]
            run = [group[0]] if group else []
            for j in group[1:] + [None]:
                if j is not None and walls[j].pos - walls[run[-1]].pos <= min(TREAD_GAP * w.length, TREAD_STEP * median):
                    run.append(j)
                    continue
                if len(run) >= TREAD_MIN and i in run:
                    out |= set(run)
                run = [j] if j is not None else []
    return out


def _sharpness(mask: Image.Image, deg: float) -> float:
    m = np.asarray(mask.rotate(deg, resample=Image.BILINEAR, expand=True), dtype=np.float32)
    return float((m.sum(axis=1) ** 2).sum() + (m.sum(axis=0) ** 2).sum())


def skew(img: Image.Image) -> float:
    """도면이 기운 각도(도, 반시계가 +). 벽·치수선이 가로·세로로 바로 서면 줄마다 잉크 합이 가장 뾰족해진다"""
    mask = Image.fromarray((dark_mask(img) * 255).astype(np.uint8))
    k = SKEW_PX / max(mask.size)
    if k < 1:
        mask = mask.resize((max(1, round(mask.width * k)), max(1, round(mask.height * k))), Image.BILINEAR)
    best = max(np.arange(-SKEW_MAX, SKEW_MAX + 1e-6, 0.5), key=lambda d: _sharpness(mask, d))
    best = max(np.arange(best - 0.5, best + 0.5 + 1e-6, 0.05), key=lambda d: _sharpness(mask, d))
    return -float(best)


def straighten(img: Image.Image) -> Image.Image:
    """기운 도면을 바로 세운다. 거의 바르면 그대로 돌려준다"""
    deg = skew(img)
    if abs(deg) < SKEW_MIN:
        return img
    return img.convert("RGB").rotate(-deg, resample=Image.BICUBIC, expand=True, fillcolor="white")


def drop_doubles(walls: list[PxWall]) -> list[PxWall]:
    """띠가 겹치는 더 긴 나란한 벽에 다 덮이는 조각은 같은 벽이다 (벽에 붙은 기호 때문에 띠가 그 구간만 두꺼워 따로 잡힌 것)"""
    def covered(p: PxWall) -> bool:
        return any(q is not p and q.horiz == p.horiz and q.length > p.length
                   and abs(q.pos - p.pos) <= (q.thick + p.thick) / 2
                   and q.a <= p.a + SAME_LINE_PX and q.b >= p.b - SAME_LINE_PX for q in walls)
    return [w for w in walls if not covered(w)]


def find_walls(img: Image.Image) -> list[PxWall]:
    mask = dark_mask(img)
    size = max(mask.shape)
    first = max(MIN_RUN_PX, int(size * FIRST_RUN))
    probe = [s for horiz in (True, False) for s in _raw(mask, horiz, first) if s.thick >= MIN_THICK_PX]
    if not probe:
        return []
    # 넓이(길이 × 두께)로 무게를 준다: 큰 그림에서는 길고 가는 치수선도 2 px가 넘어 길이로만 재면 벽 두께가 치수선 두께가 된다
    thick = np.array([s.thick for s in probe])
    weights = np.array([s.length for s in probe]) * thick
    order = np.argsort(thick)
    median = float(thick[order][np.searchsorted(np.cumsum(weights[order]), weights.sum() / 2)])
    outer = float(np.percentile(thick, 90))
    k = max(MIN_RUN_PX, int(outer * RUN_PER_THICK))
    min_thick = max(MIN_THICK_PX, median * THIN_RATIO)
    segs = [s for horiz in (True, False) for s in _raw(mask, horiz, k)
            if s.thick >= min_thick and s.length >= max(k, 1.5 * s.thick)]
    if not segs:
        return []
    span = max(max(s.b for s in segs) - min(s.a for s in segs), 1.0)
    walls = _join([s for s in segs if s.horiz], span, mask) + _join([s for s in segs if not s.horiz], span, mask.T)
    treads = _treads(walls, median)
    walls = drop_doubles([w for i, w in enumerate(walls) if i not in treads])
    return _kept(walls, _snap_ends(walls), LONE_PER_THICK * outer)
