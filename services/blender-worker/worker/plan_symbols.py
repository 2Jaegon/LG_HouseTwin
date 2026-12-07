"""도면 그림에서 욕조·변기·세면대 기호를 찾는다. AI 없이 픽셀로. 순수 계산 (numpy).

설비 기호는 가는 선으로 둘러싼 흰 칸이다. 밝은 픽셀 덩어리 중에서
- 벽에 닿지 않고(설비 안쪽은 테두리 선으로 벽과 떨어져 있다. 문 부채꼴·벽과 설비 사이 틈은 벽에 닿는다)
- 크기·모양이 맞는 것만 남긴다: 길고 큰 둥근 네모는 욕조 안쪽, 손바닥만 한 둥근 칸은 변기·세면대 안쪽(bowl).
변기인지 세면대인지는 놓을 때 벽과의 관계로 가린다 (worker/plan_fixtures.py).

주방 상판도 찾는다: 벽에 붙은 깊이 0.4~0.8 m, 길이 1.2 m 넘는 띠를 중간 밝기 색으로 고르게 칠하고 방 쪽에 테두리 선을 그은 것.
그 안의 테두리·가스레인지·개수대 선은 벽이 아니다 (drop_counter_lines).
상판 안의 흰 네모는 개수대, 화구 동그라미가 든 칸은 가스레인지다 (counter_parts). 3D에서 싱크대·쿡탑으로 놓는다.
상판 끝에서 뻗어 나가 바닥 한가운데서 끝나는 막대는 아일랜드 상판이다 (counter_runs, 3D에서 허리 높이).
좌표는 그림 픽셀. mm로 바꾸는 일은 worker/plan_vector.py가 한다.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

from worker.plan_pixels import PxWall

LIGHT_LUM = 205               # 이보다 밝으면 칸 안쪽 (선은 이보다 어둡다)
TUB_MM = ((1000, 2000), (380, 900))  # 욕조 안쪽 (긴 변, 짧은 변)
TUB_ASPECT = 1.6
TUB_FILL = 0.75               # 둥근 네모라 상자의 이만큼 넘게 찬다
BOWL_MM = (180, 700)          # 변기·세면대 안쪽 한 변
BOWL_ASPECT = 2.2
BOWL_FILL = (0.6, 0.92)       # 둥근 칸. 0.92 넘게 차면 네모 (바닥 타일), 0.6 밑이면 세모 (덕트 X 표시)
WALL_GAP_PX = 1               # 벽 띠에서 이만큼 안이면 벽에 닿은 것
COUNTER_LUM = (100, 165)      # 상판 칠 밝기 (벽보다 밝고 바닥·흰 칸보다 어둡다. 집도면 130, 나무 바닥 185)
COUNTER_DEPTH_MM = (400, 800)
COUNTER_LONG_MM = 1200
COUNTER_FILL = 0.5            # 고르게 칠해 상자의 이만큼 넘게 찬다 (나무 결은 듬성듬성 0.1~0.45)
COUNTER_BACK = 0.8            # 상판 긴 변의 이만큼 넘게 벽에 붙어 있다
NEAR_PX = 3                   # 상판 뒤 벽 면·테두리 선까지 이만큼 떨어져도 붙은 것
EDGE_LUM = 100                # 테두리 선은 이보다 어둡다
FRONT_COVER = 0.6             # 방 쪽 긴 변의 이만큼 넘게 테두리 선이 있어야 상판 (벽 밑 그늘진 바닥은 없다)
PART_MM = (250, 1000)         # 상판 안 기호(가스레인지·개수대) 한 변
SINK_LIGHT = 0.8              # 흰 칸 안이 이만큼 넘게 희면 개수대. 화구 선이 섞여 덜 희면 가스레인지


@dataclass
class PxSymbol:
    kind: str                 # "bathtub" | "bowl" | "counter" | "stove" | "sink"
    x0: float
    y0: float
    x1: float                 # 끝 (포함 안 함)
    y1: float


def _runs(m: np.ndarray):
    """가로 run마다 (줄, 시작, 끝)과 덩어리 번호 (윗줄 run과 겹치면 같은 덩어리, union-find)"""
    rows, starts, ends = [], [], []
    for r, row in enumerate(m):
        d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
        s, e = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        rows += [r] * len(s)
        starts += s.tolist()
        ends += e.tolist()
    parent = list(range(len(rows)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    prev: list[int] = []
    cur: list[int] = []
    last = -2
    for i, r in enumerate(rows):
        if r != last:
            prev = cur if r == last + 1 else []
            cur, last = [], r
        for j in prev:
            if starts[j] < ends[i] and starts[i] < ends[j]:
                a, b = find(i), find(j)
                if a != b:
                    parent[a] = b
        cur.append(i)
    return np.array(rows, dtype=np.int64), np.array(starts, dtype=np.int64), np.array(ends, dtype=np.int64), \
        np.array([find(i) for i in range(len(rows))], dtype=np.int64)


def _wall_bands(shape: tuple[int, int], walls: list[PxWall]) -> np.ndarray:
    band = np.zeros(shape, dtype=bool)
    H, W = shape
    for w in walls:
        h = w.thick / 2 + WALL_GAP_PX
        lo, hi = int(max(0, np.floor(w.pos - h))), int(np.ceil(w.pos + h) + 1)
        a, b = int(max(0, np.floor(w.a - WALL_GAP_PX))), int(np.ceil(w.b + WALL_GAP_PX) + 1)
        if w.horiz:
            band[lo:min(hi, H), a:min(b, W)] = True
        else:
            band[a:min(b, H), lo:min(hi, W)] = True
    return band


def _kind(w_mm: float, h_mm: float, fill: float) -> str | None:
    lo, hi = sorted((w_mm, h_mm))
    if lo <= 0:
        return None
    aspect = hi / lo
    if TUB_MM[0][0] <= hi <= TUB_MM[0][1] and TUB_MM[1][0] <= lo <= TUB_MM[1][1] and aspect >= TUB_ASPECT and fill >= TUB_FILL:
        return "bathtub"
    if BOWL_MM[0] <= lo and hi <= BOWL_MM[1] and aspect <= BOWL_ASPECT and BOWL_FILL[0] <= fill <= BOWL_FILL[1]:
        return "bowl"
    return None


def find_symbols(img: Image.Image, walls: list[PxWall], mm_per_px: float) -> list[PxSymbol]:
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    light = lum >= LIGHT_LUM
    rows, s, e, root = _runs(light)
    if not len(rows):
        return []
    band = _wall_bands(light.shape, walls)
    order = np.argsort(root, kind="stable")
    out: list[PxSymbol] = []
    for grp in np.split(order, np.flatnonzero(np.diff(root[order])) + 1):
        r0, r1 = int(rows[grp].min()), int(rows[grp].max()) + 1
        c0, c1 = int(s[grp].min()), int(e[grp].max())
        fill = float((e[grp] - s[grp]).sum()) / ((c1 - c0) * (r1 - r0))
        kind = _kind((c1 - c0) * mm_per_px, (r1 - r0) * mm_per_px, fill)
        if kind is None:
            continue
        if any(band[rows[i], s[i]:e[i]].any() for i in grp):
            continue  # 벽에 닿았다: 문 부채꼴이나 벽과 설비 사이 틈
        out.append(PxSymbol(kind, float(c0), float(r0), float(c1), float(r1)))
    return out


def _groups(m: np.ndarray):
    rows, s, e, root = _runs(m)
    if not len(rows):
        return
    order = np.argsort(root, kind="stable")
    for grp in np.split(order, np.flatnonzero(np.diff(root[order])) + 1):
        r0, r1 = int(rows[grp].min()), int(rows[grp].max()) + 1
        c0, c1 = int(s[grp].min()), int(e[grp].max())
        yield float((e[grp] - s[grp]).sum()), c0, r0, c1, r1


def _back_side(box: tuple[int, int, int, int], walls: list[PxWall]) -> int | None:
    """긴 변 중 나란한 벽에 붙은 쪽 (0: 위·왼쪽, 1: 아래·오른쪽). 안 붙었으면 None"""
    x0, y0, x1, y1 = box
    horiz = (x1 - x0) > (y1 - y0)
    lo, hi = (x0, x1) if horiz else (y0, y1)
    sides = (y0, y1) if horiz else (x0, x1)
    for w in walls:
        if w.horiz != horiz or min(w.b, hi) - max(w.a, lo) < COUNTER_BACK * (hi - lo):
            continue
        for i, s in enumerate(sides):
            if abs(w.pos - s) <= w.thick / 2 + NEAR_PX:
                return i
    return None


def _front_line(lum: np.ndarray, box: tuple[int, int, int, int], back: int) -> bool:
    """벽 반대쪽(방 쪽) 긴 변 바로 밖에 테두리 선이 이어진다"""
    x0, y0, x1, y1 = box
    H, W = lum.shape
    if (x1 - x0) > (y1 - y0):
        r = y1 if back == 0 else y0 - NEAR_PX
        band = lum[max(0, r):min(H, r + NEAR_PX), x0:x1]
        hit = (band < EDGE_LUM).any(axis=0)
    else:
        c = x1 if back == 0 else x0 - NEAR_PX
        band = lum[y0:y1, max(0, c):min(W, c + NEAR_PX)]
        hit = (band < EDGE_LUM).any(axis=1)
    return hit.size > 0 and hit.mean() >= FRONT_COVER


def _core(m: np.ndarray, c0: int, r0: int, c1: int, r1: int) -> tuple[int, int, int, int]:
    """상자 안에서 반 넘게 칠해진 열·줄만 남긴 상자"""
    sub = m[r0:r1, c0:c1]
    cols = np.flatnonzero(sub.mean(axis=0) >= COUNTER_FILL)
    if not len(cols):
        return c0, r0, c0, r0
    rows = np.flatnonzero(sub[:, cols[0]:cols[-1] + 1].mean(axis=1) >= COUNTER_FILL)
    if not len(rows):
        return c0, r0, c0, r0
    return c0 + int(cols[0]), r0 + int(rows[0]), c0 + int(cols[-1]) + 1, r0 + int(rows[-1]) + 1


def find_counters(img: Image.Image, walls: list[PxWall], mm_per_px: float) -> list[PxSymbol]:
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    mid = (lum >= COUNTER_LUM[0]) & (lum < COUNTER_LUM[1])  # 채도는 보지 않는다 (집도면 상판은 회색과 밤색 사이)
    out: list[PxSymbol] = []
    for area, c0, r0, c1, r1 in _groups(mid):
        if area < COUNTER_LONG_MM * COUNTER_DEPTH_MM[0] * COUNTER_FILL / mm_per_px ** 2:
            continue
        c0, r0, c1, r1 = _core(mid, c0, r0, c1, r1)  # 옆 바닥 결에 몇 px 번진 것은 뺀다
        if c1 <= c0 or r1 <= r0:
            continue
        lo, hi = sorted(((c1 - c0) * mm_per_px, (r1 - r0) * mm_per_px))
        if not (COUNTER_DEPTH_MM[0] <= lo <= COUNTER_DEPTH_MM[1] and hi >= COUNTER_LONG_MM):
            continue
        box = (c0, r0, c1, r1)
        back = _back_side(box, walls)
        if mid[r0:r1, c0:c1].mean() < COUNTER_FILL or back is None or not _front_line(lum, box, back):
            continue
        out.append(PxSymbol("counter", float(c0), float(r0), float(c1), float(r1)))
    return out


def counter_parts(img: Image.Image, counters: list[PxSymbol], mm_per_px: float) -> list[PxSymbol]:
    """상판 안에 그린 가스레인지(stove)·개수대(sink). 상판 칠이 아닌 픽셀 덩어리 가운데 한 변이 0.25 ~ 1 m인 것.
    물받이 줄 같은 가는 선, 상자 끝에 걸친 벽·테두리는 그보다 얇거나 길어서 빠진다"""
    if not counters:
        return []
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    out: list[PxSymbol] = []
    for c in counters:
        x0, y0, x1, y1 = int(c.x0), int(c.y0), int(c.x1), int(c.y1)
        sub = lum[y0:y1, x0:x1]
        for _, c0, r0, c1, r1 in _groups((sub < COUNTER_LUM[0]) | (sub >= COUNTER_LUM[1])):
            lo, hi = sorted(((c1 - c0) * mm_per_px, (r1 - r0) * mm_per_px))
            if not (PART_MM[0] <= lo and hi <= PART_MM[1]):
                continue
            light = sub[r0:r1, c0:c1] >= LIGHT_LUM
            rows, cols = np.flatnonzero(light.any(axis=1)), np.flatnonzero(light.any(axis=0))
            if not len(rows):
                continue
            solid = light[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1].mean()  # 테두리 선을 뺀 흰 칸 안이 얼마나 고르게 흰지
            kind = "sink" if solid >= SINK_LIGHT else "stove"
            out.append(PxSymbol(kind, float(x0 + c0), float(y0 + r0), float(x0 + c1), float(y0 + r1)))
    return out


def drop_counter_lines(walls: list[PxWall], counters: list[PxSymbol]) -> list[PxWall]:
    """상판 띠 안에 다 들어가는 벽 조각(테두리·기호 칸 선)을 뺀다. 상판 뒤 벽과 상판 밖으로 뻗은 벽은 남는다"""
    def inside(w: PxWall, c: PxSymbol) -> bool:
        h = w.thick / 2
        x0, y0, x1, y1 = (w.a, w.pos - h, w.b, w.pos + h) if w.horiz else (w.pos - h, w.a, w.pos + h, w.b)
        return x0 >= c.x0 - NEAR_PX and x1 <= c.x1 + NEAR_PX and y0 >= c.y0 - NEAR_PX and y1 <= c.y1 + NEAR_PX
    return [w for w in walls if not any(inside(w, c) for c in counters)]


def _attached(w: PxWall, e: float, walls: list[PxWall]) -> bool:
    """w의 끝 e가 다른 벽에 닿는다 (가로지르는 벽이든, 같은 줄로 이어지는 벽이든)"""
    for p in walls:
        if p is w:
            continue
        if p.horiz != w.horiz:
            if abs(p.pos - e) <= p.thick / 2 + NEAR_PX and p.a - NEAR_PX <= w.pos <= p.b + NEAR_PX:
                return True
        elif abs(p.pos - w.pos) <= (p.thick + w.thick) / 2 and min(abs(p.a - e), abs(p.b - e)) <= NEAR_PX:
            return True
    return False


def counter_runs(walls: list[PxWall], counters: list[PxSymbol]) -> list[bool]:
    """벽마다 아일랜드 상판인지: 한쪽 끝은 상판 자리에 붙고 다른 끝은 아무 벽에도 닿지 않는다"""
    def at_counter(w: PxWall, e: float) -> bool:
        x, y = (e, w.pos) if w.horiz else (w.pos, e)
        r = NEAR_PX + w.thick
        return any(c.x0 - r <= x <= c.x1 + r and c.y0 - r <= y <= c.y1 + r for c in counters)

    def island(w: PxWall) -> bool:
        for e, o in ((w.a, w.b), (w.b, w.a)):
            if at_counter(w, e) and not at_counter(w, o) and not _attached(w, o, walls):
                return True
        return False
    return [bool(counters) and island(w) for w in walls]
