"""치수가 적힌 도면에서 부분 스캔이 놓일 자리를 근거로 찾는다. 순수 계산 (numpy, PIL).

스캔은 집 일부만 담아 비슷하게 겹치는 자리가 여럿일 수 있다. 가장 잘 겹치는 자리 하나를 고르는 대신
후보를 모두 뽑고, 근거로 지우고, 하나만 남을 때만 찾은 것으로 본다. 규칙은 docs/specs/plan-match.md와 같아야 한다.

1) 도면 벽을 2.5 cm 칸 그림으로 그리고, 스캔 벽(문·창 구간 제외)을 방향 4 × 미세 각도 × 배율로 모든 자리에 대 본다 (FFT 상관).
   방향마다 잘 얹히는 봉우리 PER 곳까지가 후보 자리다.
2) 후보마다 근거를 잰다: 벽 맞음, 바닥을 가로지르는 도면 벽, 집 밖, 문·창, 방 이름, 문 자리.
3) 근거로 지우고(why_not) 남은 자세를 자리로 묶어 판정한다(judge): found | unsure | ambiguous | none.

안에서 쓰는 자세 pose = (rot_deg, sc, tx, ty): 도면 m = R(rot) · 스캔 m / sc + t  (sc > 1: 스캔이 도면보다 크게 재짐).
밖으로 내는 자리(Candidate)는 plan_place.Place와 같다: 도면 = scale · R(rot_deg) · 스캔 + (tx, ty), scale = 1 / sc.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np
from PIL import Image, ImageDraw

from .plan_place import Place

PX_M = 0.025           # 도면 그림 한 칸
PAD_M = 1.5            # 도면 둘레 여백
SCALES = (0.98, 0.99, 1.0, 1.01, 1.02)   # sc: 스캔 오차 1 ~ 2 %
FINE_DEG = (-1.0, -0.5, 0.0, 0.5, 1.0)   # 벽 방향을 맞춘 뒤 더 돌려 보는 각도
PER = 40               # 방향마다 뽑는 후보 자리 수
NMS_M = 0.3            # 이 안의 봉우리는 같은 후보
MIN_SCORE = 0.3        # 스캔 벽 길이의 이만큼도 안 얹히는 자리는 후보가 아니다
TOP_K = 8              # 후보 자리마다 근거를 재 볼 미세 각도·배율 변형 수
WIN_M = 0.2            # 변형마다 봉우리 둘레 이 안에서 가장 잘 얹히는 칸을 쓴다

PARAM = dict(
    TOL_WALL=0.10,     # 스캔 벽이 도면 벽 몸통에서 이만큼 안이면 그 벽 위
    DEEP=0.35,         # 바닥 가장자리에서 이만큼 넘게 들어간 곳을 지나는 도면 벽은 '바닥을 가로지름'
    EXPLAIN=0.30,      # 스캔 벽 줄에서 이만큼 안의 도면 벽은 스캔도 본 벽
    OUT_TOL=0.30,
    CLOSE_M=0.55,      # 집 안팎을 가를 때 바깥벽이 이 두 배(문 너비)까지 끊긴 데는 막힌 것으로 본다 (문을 끊긴 자리로 그린 도면, 벽 한 토막을 놓친 도면)
    AP_TOL=0.15,
    WALL_MIN=1.0,      # 이 길이(막힌 부분) 넘는 스캔 벽만 센다
    WALL_ON=0.8,       # 벽 길이의 이만큼이 도면 벽 위면 그 벽은 맞음
    # 기준은 두 단이다. '의심' 기준을 넘으면 의심 1개, '지움' 기준까지 넘으면 그 자리는 지운다. 의심이 두 종류 모여도 지운다.
    SUPPORT_OK=0.6, SUPPORT_MIN=0.45,          # 맞은 벽 길이 몫
    NEAR_MISS=0.8,     # 도면 벽 위는 아니어도 벽 법선 방향 이 거리 안에 도면 벽이 있으면 '벽 앞 붙박이·가벽'
    LONG=1.5,          # 떠 있는 벽·붙박이 벽을 따질 때는 이 길이 넘는 벽만 본다 (짧은 날개벽·기둥은 도면과 자주 다르다)
    SURE_ON=4,         # 붙박이 벽 하나를 봐주고도 확정하려면 도면 벽에 맞은 긴 벽이 이 수 이상, 방향마다 2개 이상
    CROSS_BASE=0.5, CROSS_PER_M2=0.05,         # 바닥을 지나가도 되는 도면 벽 길이 = BASE + PER_M2 × 스캔 바닥 넓이 (의심). 지움은 그 2배
    CROSS_LOOSE=2.0,
    OUT_OK=0.03, OUT_MAX=0.08,
    AP_BAD_MAX=1,      # 문·창 어긋남 1개는 의심, 2개부터 지운다 (스캔이 거울·액자를 창으로 잘못 볼 수 있다)
    SAME_M=0.5,        # 스캔 가운데가 이 안이고
    SAME_DEG=5.0,      # 방향 차이가 이 안이면 같은 자리
    ONE_SPOT_M=0.75,   # 남은 자리가 모두 이 안이면 '한 곳'이다. 같은 방 안에서 방향만 다르거나, 벽 두께 + 허용 오차만큼 밀린 자리
)

# 방 종류: 도면 방 이름과 스캔 구역 이름을 같은 종류끼리 견준다
CLASSES = {"kitchen": ("주방", "식당", "부엌", "다이닝"), "living": ("거실",), "bed": ("침실", "안방"), "bath": ("욕실", "화장실"),
           "dress": ("드레스", "옷방"), "entrance": ("현관",), "balcony": ("발코니", "베란다", "다용도", "화단")}
STRONG = ("주방", "부엌", "욕실", "화장실")   # 옮길 수 없는 설비(레인지·싱크·변기·욕조)로 붙는 이름

REFINE_STEP_M = 0.1            # 다듬을 때 스캔 벽에 찍는 점 간격
REFINE_MAX_M, REFINE_MAX_DEG = 0.35, 2.0   # 다듬다가 이보다 멀리 가면 다른 자리로 끌려간 것이라 버린다


def _ap_kind(kind: str) -> str:
    """문·창을 견줄 때의 종류: 창이거나, 지나다니는 곳(문·트인 곳)"""
    return "window" if kind == "window" else "door"


def classes(text: str) -> set:
    return {c for c, keys in CLASSES.items() if any(k in text for k in keys)}


def dil(m: np.ndarray, r: int) -> np.ndarray:
    out = m.copy()
    for _ in range(int(r)):
        o = out.copy()
        o[1:] |= out[:-1]; o[:-1] |= out[1:]; o[:, 1:] |= out[:, :-1]; o[:, :-1] |= out[:, 1:]
        out = o
    return out


def erode_box(m: np.ndarray, r: int) -> np.ndarray:
    """(2r+1) 정사각형으로 깎는다 (누적합)."""
    k = 2 * r + 1
    c = np.pad(m.astype(np.int32), ((r + 1, r), (r + 1, r))).cumsum(0).cumsum(1)
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) == k * k


def fast_len(n: int) -> int:
    """n 이상이면서 2·3·5로만 나뉘는 길이 (FFT가 빠르다)."""
    while True:
        m = n
        for f in (2, 3, 5):
            while m % f == 0:
                m //= f
        if m == 1:
            return n
        n += 1


def flood_outside(barrier: np.ndarray) -> np.ndarray:
    """그림 가장자리에서 barrier를 넘지 않고 닿는 곳. 가로줄·세로줄로 번갈아 번지게 한다."""
    free = ~barrier
    H, W = barrier.shape
    out = np.zeros_like(barrier)
    out[0] = free[0]; out[-1] = free[-1]; out[:, 0] |= free[:, 0]; out[:, -1] |= free[:, -1]
    rows = np.cumsum(barrier, axis=1) + (np.arange(H) * (W + 1))[:, None]   # 가로줄에서 막힘 없이 이어진 구간 번호
    cols = np.cumsum(barrier, axis=0) + (np.arange(W) * (H + 1))[None, :]
    n = int(out.sum())
    while True:
        for ids, size in ((rows, H * (W + 1)), (cols, W * (H + 1))):
            hit = np.zeros(size + 1, bool)
            hit[ids[out]] = True
            out = hit[ids] & free
        m = int(out.sum())
        if m == n:
            return out
        n = m


def rot_pts(P: np.ndarray, deg: float) -> np.ndarray:
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return P @ np.array([[c, s], [-s, c]])


def to_plan_m(P: np.ndarray, pose) -> np.ndarray:
    rot, sc, tx, ty = pose
    return rot_pts(P, rot) / sc + np.array([tx, ty])


def _main_deg(segs: list) -> float:
    """벽 방향의 대표 각도 (길이로 무게, 90° 주기)"""
    sx = sy = 0.0
    for (x1, y1), (x2, y2) in segs:
        L = math.hypot(x2 - x1, y2 - y1)
        a4 = 4 * math.atan2(y2 - y1, x2 - x1)
        sx += L * math.cos(a4); sy += L * math.sin(a4)
    return math.degrees(math.atan2(sy, sx)) / 4


def _at(mask: np.ndarray, px: np.ndarray) -> np.ndarray:
    x = np.rint(px[:, 0]).astype(int); y = np.rint(px[:, 1]).astype(int)
    ok = (x >= 0) & (x < mask.shape[1]) & (y >= 0) & (y < mask.shape[0])
    out = np.zeros(len(px), bool)
    out[ok] = mask[y[ok], x[ok]]
    return out


def _crop(mask: np.ndarray, x0: int, y0: int, w: int, h: int) -> np.ndarray:
    out = np.zeros((h, w), bool)
    H, W = mask.shape
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xb > xa and yb > ya:
        out[ya - y0:yb - y0, xa - x0:xb - x0] = mask[ya:yb, xa:xb]
    return out


class Plan:
    """도면 집(Room: 벽 중심선 + 두께, 문·창)을 칸 그림으로 그린 것."""

    def __init__(self, wall, solid, center, px_m, origin, main=0.0, p=PARAM):
        self.wall, self.solid, self.center = wall, solid, center   # 벽 몸통, 문·창을 뺀 막힌 벽, 벽 중심선(트인 곳 제외)
        self.H, self.W = wall.shape
        self.px_m, self.origin, self.main = float(px_m), (float(origin[0]), float(origin[1])), float(main)
        self.names, self.name_classes, self.reg, self.reg_ds = [], set(), None, 4
        self.apertures = []      # [(종류, 도면 칸 좌표 점들)] 0.6 m 넘는 문·창
        self.ap_kinds: set = set()   # 도면이 그린 문·창 종류 (door | window). 안 그린 종류는 스캔 문·창과 견주지 않는다
        r = self.r
        self.near = dil(wall, r(p["TOL_WALL"]))
        self.edge = dil(wall, 1) & dil(~wall, 1)        # 벽 면(몸통 테두리) 앞뒤 한 칸
        close = r(p["CLOSE_M"])
        outside = flood_outside(dil(wall, close))
        self.inside_tol = dil(~dil(outside, close), r(p["OUT_TOL"]))
        self.FH, self.FW = fast_len(self.H), fast_len(self.W)
        pad = np.zeros((self.FH, self.FW), np.float32); pad[:self.H, :self.W] = self.near
        self.F = np.fft.rfft2(pad)
        self.wall_ap = dil(wall, r(p["AP_TOL"]))
        self.block_ap = dil(solid, r(p["AP_TOL"]))      # 문이 올 수 없는 자리: 문·창 구간을 뺀 벽
        self.solid_only_ap = self.block_ap & ~dil(wall & ~solid, r(p["AP_TOL"]))

    def r(self, m: float) -> int:
        return max(1, int(round(m / self.px_m)))

    def to_px(self, pts_m: np.ndarray) -> np.ndarray:
        return (np.asarray(pts_m, float) - np.array(self.origin)) / self.px_m

    @classmethod
    def from_room(cls, room, px_m: float = PX_M, pad_m: float = PAD_M) -> "Plan":
        A = np.array([w.start for w in room.walls], float); B = np.array([w.end for w in room.walls], float)
        lo = np.minimum(A.min(0), B.min(0)) - pad_m; hi = np.maximum(A.max(0), B.max(0)) + pad_m
        W, H = (np.ceil((hi - lo) / px_m)).astype(int) + 1
        px = lambda q: ((q[0] - lo[0]) / px_m, (q[1] - lo[1]) / px_m)  # noqa: E731
        size = (int(W), int(H))
        iw, ia, ic, io = (Image.new("1", size, 0) for _ in range(4))
        dw, da, dc, do = ImageDraw.Draw(iw), ImageDraw.Draw(ia), ImageDraw.Draw(ic), ImageDraw.Draw(io)
        ws = {w.wall_id: w for w in room.walls}

        def rect(a, b, h):
            d = b - a; L = float(np.hypot(*d)) or 1.0; u = d / L; n = np.array([-u[1], u[0]])
            return [px(a + n * h), px(b + n * h), px(b - n * h), px(a - n * h)]

        def span(o):
            w = ws.get(o.wall_id)
            if w is None:
                return None
            a, b = np.array(w.start, float), np.array(w.end, float)
            L = float(np.hypot(*(b - a))) or 1.0; u = (b - a) / L
            return w, a, u

        for w in room.walls:
            a, b = np.array(w.start, float), np.array(w.end, float)
            dw.polygon(rect(a, b, (w.thickness_m or 0.1) / 2), fill=1)
            dc.line([px(a), px(b)], fill=1, width=1)
        for o in room.openings:
            got = span(o)
            if got is None:
                continue
            w, a, u = got
            box = rect(a + u * o.offset_m, a + u * (o.offset_m + o.width_m), (w.thickness_m or 0.1) / 2 + px_m)
            da.polygon(box, fill=1)
            if o.type == "opening":
                do.polygon(box, fill=1)
        wall, ap = np.asarray(iw, bool), np.asarray(ia, bool)
        center = np.asarray(ic, bool) & ~np.asarray(io, bool)
        main = _main_deg([(w.start, w.end) for w in room.walls])
        plan = cls(wall, wall & ~ap, center, px_m, lo, main=main)
        plan.ap_kinds = {_ap_kind(o.type) for o in room.openings}
        for o in room.openings:
            got = span(o)
            if got is None or o.type == "opening" or o.width_m < 0.6:
                continue
            _, a, u = got
            ds = np.arange(o.offset_m + 0.1, o.offset_m + o.width_m - 0.1 + 1e-9, 0.05)
            plan.apertures.append((o.type, plan.to_px(a + u * ds[:, None])))
        if room.labels:
            plan.set_names([(l.text, float(l.at[0]), float(l.at[1])) for l in room.labels])
        return plan

    def set_names(self, names: list) -> None:
        """names: [(글자, x_m, y_m)]. 벽(닫힌 문 포함)으로 칸을 나눠, 이름마다 어느 칸인지 적어 둔다."""
        ds = self.reg_ds
        barrier = dil(self.wall, 2)
        Hd, Wd = self.H // ds, self.W // ds
        free = ~barrier[:Hd * ds, :Wd * ds].reshape(Hd, ds, Wd, ds).any(axis=(1, 3))
        lab = np.full((Hd, Wd), -1, np.int32)
        nid = 0
        for y0, x0 in zip(*np.nonzero(free)):
            if lab[y0, x0] >= 0:
                continue
            stack = [(int(y0), int(x0))]; lab[y0, x0] = nid
            while stack:
                y, x = stack.pop()
                for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= yy < Hd and 0 <= xx < Wd and free[yy, xx] and lab[yy, xx] < 0:
                        lab[yy, xx] = nid; stack.append((yy, xx))
            nid += 1
        self.reg = lab
        self.names = [{"text": t, "cls": classes(t), "at": (float(x), float(y)), "reg": self.region_at((x, y))} for t, x, y in names]
        self.name_classes = set().union(*[n["cls"] for n in self.names]) if self.names else set()

    def region_at(self, p_m) -> int:
        q = self.to_px(np.array([p_m], float))[0] / self.reg_ds
        x, y = int(q[0]), int(q[1])
        Hd, Wd = self.reg.shape
        for rad in range(0, 5):
            best = None
            for yy in range(max(0, y - rad), min(Hd, y + rad + 1)):
                for xx in range(max(0, x - rad), min(Wd, x + rad + 1)):
                    if self.reg[yy, xx] >= 0:
                        d = (yy - y) ** 2 + (xx - x) ** 2
                        if best is None or d < best[0]:
                            best = (d, int(self.reg[yy, xx]))
            if best:
                return best[1]
        return -1


class Scan:
    """스캔 집(방 쪽 면으로 옮긴 벽, 문·창, 바닥 테두리, 구역 이름)을 점과 선으로 편 것."""

    def __init__(self, walls: list, openings: list, floors: list, labels: list | None = None, plain: bool = False, step: float = 0.05):
        """walls: [(id, start, end)]; openings: [(id, 종류, wall_id, offset_m, width_m)]; floors: [[(x, y), ...]]; labels: [(글자, (x, y))]"""
        self.plain = plain       # 방향을 가릴 것(문·창·이름·가구)이 하나도 없는 스캔
        self.labels = [(t, classes(t), np.array(at, float)) for t, at in (labels or []) if classes(t)]
        self.floors = [np.array(f, float) for f in floors if f is not None and len(f) >= 3]
        ops: dict[str, list] = {}
        for _, _, wall_id, off, width in openings:
            ops.setdefault(wall_id, []).append((off, off + width))
        pts, wts, wid = [], [], []
        self.walls, self.lines = [], []     # walls: {id, len, solid(막힌 길이), ang}
        for wall_id, (x1, y1), (x2, y2) in walls:
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 0.3:
                continue
            self.lines.append(((x1, y1), (x2, y2)))
            n = max(2, int(L / step)); solid = 0.0
            for i in range(n + 1):
                d = L * i / n
                if any(a <= d <= c for a, c in ops.get(wall_id, [])):
                    continue
                pts.append((x1 + (x2 - x1) * d / L, y1 + (y2 - y1) * d / L)); wts.append(L / n); wid.append(len(self.walls)); solid += L / n
            self.walls.append({"id": wall_id, "len": L, "solid": solid, "ang": math.degrees(math.atan2(y2 - y1, x2 - x1))})
        self.P = np.array(pts, float).reshape(-1, 2); self.Wt = np.array(wts, float); self.wid = np.array(wid, int)
        self.turn = -_main_deg(self.lines) if self.lines else 0.0      # 이만큼 돌리면 벽이 가로·세로로 선다
        by = {wall_id: (a, b) for wall_id, a, b in walls}
        self.ap = []
        for oid, kind, wall_id, off, width in openings:
            if wall_id not in by:
                continue
            (x1, y1), (x2, y2) = by[wall_id]; L = math.hypot(x2 - x1, y2 - y1) or 1.0
            ux, uy = (x2 - x1) / L, (y2 - y1) / L
            m = min(0.1, width / 4)
            ds = np.arange(off + m, off + width - m + 1e-9, 0.05)
            if len(ds):
                self.ap.append({"id": oid, "type": kind, "width": width, "pts": np.array([(x1 + ux * d, y1 + uy * d) for d in ds])})
        ends = rot_pts(np.array(self.lines, float).reshape(-1, 2), self.turn) if self.lines else np.zeros((1, 2))
        self.center = rot_pts(((ends.min(0) + ends.max(0)) / 2)[None], -self.turn)[0]   # 벽 둘레 상자 가운데: 뒤집어 놓아도 같은 자리

    @classmethod
    def from_room(cls, room) -> "Scan":
        floors = room.floors or ([room.floor] if room.floor else [])
        if not floors:
            from .outline import floor_outline
            o = floor_outline(room.walls)
            floors = [o] if o and len(o) >= 3 else []
        ops = [(o.opening_id, o.type, o.wall_id, o.offset_m, o.width_m) for o in room.openings if o.wall_id]
        return cls([(w.wall_id, tuple(w.start), tuple(w.end)) for w in room.walls], ops, floors,
                   [(l.text, tuple(l.at)) for l in room.labels], plain=not (ops or room.labels or room.objects))


class _Variant:
    """한 방향·배율에서 스캔을 도면 칸 좌표로 옮긴 것. 옮기기(칸 단위)만 다른 자세들이 근거 재는 밑그림을 같이 쓴다."""

    def __init__(self, plan: Plan, scan: Scan, rot: float, sc: float, p=PARAM):
        self.plan, self.scan, self.rot, self.sc, self.p = plan, scan, float(rot), float(sc), p
        self.k = 1.0 / sc / plan.px_m
        q = rot_pts(scan.P, rot) * self.k
        self.o = -q.min(0)                       # 스캔 점은 칸 (q + o) + (ix, iy)에 놓인다
        self.q = q + self.o
        self.w, self.h = int(self.q[:, 0].max()) + 2, int(self.q[:, 1].max()) + 2
        c = rot_pts(scan.center[None], rot)[0] * self.k + self.o
        self.shx, self.shy = min(max(int(round(c[0])), 0), self.w), min(max(int(round(c[1])), 0), self.h)   # 스캔 가운데 칸
        self._ready = self._floored = False

    def px(self, P: np.ndarray) -> np.ndarray:
        return rot_pts(np.asarray(P, float), self.rot) * self.k + self.o

    def image(self) -> np.ndarray:
        img = np.zeros((self.plan.FH, self.plan.FW), np.float32)
        np.add.at(img, (np.rint(self.q[:, 1]).astype(int), np.rint(self.q[:, 0]).astype(int)), self.scan.Wt)
        return img

    def pose(self, ix: int, iy: int) -> tuple:
        t = (self.o + (ix, iy)) * self.plan.px_m + np.array(self.plan.origin)
        return (self.rot, self.sc, float(t[0]), float(t[1]))

    def _walls(self) -> None:
        """벽 맞음을 재는 데 쓰는 것 (싸다)"""
        plan, scan, p = self.plan, self.scan, self.p
        self.tot_w = np.bincount(scan.wid, scan.Wt, minlength=len(scan.walls))
        self.dirs = [int(round(((w["ang"] + self.rot - plan.main) % 180) / 90)) % 2 for w in scan.walls]
        o = np.arange(0.05, p["NEAR_MISS"] + 1e-9, 0.05) / plan.px_m
        self.offs = np.concatenate([[0.0], o, -o])       # 벽 법선 방향으로 앞뒤 NEAR_MISS까지 (칸)
        self._ready = True

    def _floor(self) -> None:
        """바닥·문·창 근거를 재는 밑그림 (벽 맞음으로 지워지지 않은 자세가 있을 때만 그린다)"""
        plan, scan, p = self.plan, self.scan, self.p
        polys = [self.px(f) for f in scan.floors]
        lines = [self.px(np.array(l, float)) for l in scan.lines]
        allp = np.concatenate(polys + [self.q])
        m = plan.r(p["DEEP"]) + 3
        self.x0, self.y0 = int(math.floor(allp[:, 0].min())) - m, int(math.floor(allp[:, 1].min())) - m
        w, h = int(math.ceil(allp[:, 0].max())) + m - self.x0 + 1, int(math.ceil(allp[:, 1].max())) + m - self.y0 + 1
        fm = Image.new("1", (w, h), 0); dr = ImageDraw.Draw(fm)
        for q in polys:
            dr.polygon([(float(a - self.x0), float(b - self.y0)) for a, b in q], fill=1)
        self.floor = np.asarray(fm, bool)
        self.area = int(self.floor.sum())
        self.area_m2 = self.area * plan.px_m * plan.px_m * self.sc * self.sc
        self.probe = None
        if self.area:
            sw = Image.new("1", (w, h), 0); dw = ImageDraw.Draw(sw)
            ew = 2 * plan.r(p["EXPLAIN"]) + 1
            for q in lines:
                dw.line([(float(q[0, 0] - self.x0), float(q[0, 1] - self.y0)), (float(q[1, 0] - self.x0), float(q[1, 1] - self.y0))], fill=1, width=ew)
            self.probe = erode_box(self.floor, max(1, int(round(p["DEEP"] / plan.px_m)))) & ~np.asarray(sw, bool)   # 바닥 깊숙한 곳 가운데 스캔 벽 줄 근처가 아닌 곳
            sm = np.zeros((h, w), bool)
            qx, qy = np.rint(self.q[:, 0] - self.x0).astype(int), np.rint(self.q[:, 1] - self.y0).astype(int)
            sm[qy, qx] = True
            self.solid_near = dil(sm, plan.r(p["AP_TOL"]))     # 스캔의 막힌 벽 근처
        self.ap_px = [self.px(a["pts"]) for a in scan.ap]
        self._floored = True

    def measure(self, ix: int, iy: int) -> dict:
        """칸 (ix, iy)만큼 옮긴 자세의 근거."""
        if not self._ready:
            self._walls()
        plan, scan, p = self.plan, self.scan, self.p
        sh = np.array([ix, iy], float)
        pose = self.pose(ix, iy)
        px = self.q + sh
        on = _at(plan.near, px)
        wall_share = float((scan.Wt * on).sum() / max(scan.Wt.sum(), 1e-9))
        tight = float((scan.Wt * _at(plan.edge, px)).sum() / max(scan.Wt.sum(), 1e-9))   # 도면 벽 면에 딱 붙은 몫
        on_w = np.bincount(scan.wid, scan.Wt * on, minlength=len(scan.walls))
        tot_len = ok_len = 0.0
        ok_dir, has_dir, walls_ev, off = [0.0, 0.0], [0.0, 0.0], [], []     # walls_ev: (막힌 길이, 방향 0|1, on|near|float|off)
        for i, w in enumerate(scan.walls):
            if w["solid"] < p["WALL_MIN"] or self.tot_w[i] <= 0:
                continue
            d = self.dirs[i]
            tot_len += w["solid"]; has_dir[d] += w["solid"]
            if on_w[i] / self.tot_w[i] >= p["WALL_ON"]:
                ok_len += w["solid"]; ok_dir[d] += w["solid"]
                walls_ev.append((round(w["solid"], 2), d, "on"))
            else:
                off.append((i, w, d))
        support = ok_len / tot_len if tot_len > 0 else wall_share
        row = {"pose": pose, "c": tuple(float(v) for v in to_plan_m(scan.center[None], pose)[0]),
               "wall_share": round(wall_share, 3), "tight": round(tight, 3), "support": round(support, 3),
               "ok_dir": [round(v, 2) for v in ok_dir], "has_dir": [round(v, 2) for v in has_dir], "walls_ev": walls_ev}
        if support < p["SUPPORT_MIN"] or (min(has_dir) >= 1.0 and min(ok_dir) < 1.0):
            # 벽 맞음만으로 지워지는 자세 (why_not): 나머지 근거는 재지 않는다 (후보 대부분이 여기서 끝난다)
            walls_ev += [(round(w["solid"], 2), d, "off") for _, w, d in off]
            return {**row, "cross_m": 0.0, "out_share": 0.0, "area_m2": 0.0, "ap_ok": 0, "ap_bad": 0, "rev_bad": 0, "door_gap": 0,
                    "name_ok": 0, "name_bad": 0, "name_strong_bad": 0}
        if not self._floored:
            self._floor()
        for i, w, d in off:
            # 도면 벽 위가 아닌 벽: 법선 방향 NEAR_MISS 안에 도면 벽이 있나 (붙박이·가벽이면 있다). 없으면 빈 바닥에 떠 있는 벽
            q = px[scan.wid == i]
            a = math.radians(w["ang"] + self.rot)
            n = np.array([-math.sin(a), math.cos(a)])
            hit = _at(plan.wall, (q[:, None, :] + self.offs[None, :, None] * n).reshape(-1, 2)).reshape(len(q), -1).any(1)
            walls_ev.append((round(w["solid"], 2), d, "near" if hit.mean() >= 0.8 else "float"))
        cross_m = out_share = 0.0
        rev_bad = 0
        if self.area:
            x0, y0 = self.x0 + ix, self.y0 + iy
            h, w = self.floor.shape
            cross_m = float((_crop(plan.center, x0, y0, w, h) & self.probe).sum() * plan.px_m)
            out_share = float((self.floor & ~_crop(plan.inside_tol, x0, y0, w, h)).sum() / self.area)
            for _, pts in plan.apertures:
                q = pts - np.array([x0, y0])
                if q[:, 0].min() < 0 or q[:, 1].min() < 0 or q[:, 0].max() >= w or q[:, 1].max() >= h:
                    continue
                if float(_at(self.solid_near, q).mean()) >= 0.7:
                    rev_bad += 1          # 도면에는 문·창인데 스캔은 그 자리가 막힌 벽
        ap_ok = ap_bad = door_gap = 0
        for a, q0 in zip(scan.ap, self.ap_px):
            q = q0 + sh
            if _ap_kind(a["type"]) in plan.ap_kinds:   # 도면이 그 종류(문 / 창)를 하나도 안 그렸으면 견줄 것이 없다 (읽다 만 도면)
                solid_only = float(_at(plan.solid_only_ap, q).mean())
                ap_ok += solid_only <= 0.3; ap_bad += solid_only >= 0.7
            if a["type"] in ("door", "opening") and float(_at(plan.block_ap, q).mean()) <= 0.3:
                door_gap += 1          # 스캔 문이 도면에서 벽이 끊긴 자리(문 자리)에 왔다
        name_ok, bad_cls, strong_cls = 0, set(), set()
        if plan.names and scan.labels:
            for text, cls, at in scan.labels:
                pm = to_plan_m(at[None], pose)[0]
                rid = plan.region_at(pm)
                cand = [n for n in plan.names if n["reg"] == rid and n["cls"]] if rid >= 0 else []
                if not cand:
                    continue                       # 이름 없는 칸: 모름
                near = min(cand, key=lambda n: (n["at"][0] - pm[0]) ** 2 + (n["at"][1] - pm[1]) ** 2)
                if cls & near["cls"]:
                    name_ok += 1
                else:
                    bad_cls |= cls
                    if any(k in text for k in STRONG) and (cls & plan.name_classes):   # 도면에 그 종류 방이 따로 있을 때만 강한 어긋남
                        strong_cls |= cls
        return {**row, "cross_m": round(cross_m, 2), "out_share": round(out_share, 3), "area_m2": round(self.area_m2, 1),
                "ap_ok": int(ap_ok), "ap_bad": int(ap_bad), "rev_bad": int(rev_bad), "door_gap": int(door_gap),
                "name_ok": name_ok, "name_bad": len(bad_cls), "name_strong_bad": len(strong_cls)}


def candidates(plan: Plan, scan: Scan, allow: np.ndarray | None = None, per: int = PER) -> tuple[list, bool]:
    """후보 자리: [(얹힌 몫, [(변형, ix, iy), ...])], 그리고 후보 칸을 다 채우고도 비슷한 점수가 남았는지(saturated).
    allow: 스캔 가운데가 와도 되는 도면 칸 (사람이 짚은 둘레). 없으면 전부."""
    out, saturated = [], False
    H, W, FH, FW = plan.H, plan.W, plan.FH, plan.FW
    nms = max(2, int(round(NMS_M / plan.px_m))); win = max(1, int(round(WIN_M / plan.px_m)))
    tot = scan.Wt.sum()
    for k in range(4):
        best = np.full((H, W), -1.0, np.float32); maps = []
        for d in FINE_DEG:
            for sc in SCALES:
                v = _Variant(plan, scan, plan.main + scan.turn + 90 * k + d, sc)
                v.off = abs(d) + 100 * abs(sc - 1)
                if v.w >= W or v.h >= H:
                    continue
                corr = (np.fft.irfft2(plan.F * np.conj(np.fft.rfft2(v.image())), s=(FH, FW))[:H - v.h, :W - v.w] / tot).astype(np.float32)
                al = np.full((H, W), -1.0, np.float32)          # 스캔 가운데 자리 기준으로 옮겨 놓은 지도
                al[v.shy:v.shy + H - v.h, v.shx:v.shx + W - v.w] = corr
                np.maximum(best, al, out=best)
                maps.append((v, al))
        if allow is not None:
            best[~allow] = -1.0
        top = None
        for i in range(per + 1):
            iy, ix = np.unravel_index(np.argmax(best), best.shape)
            score = float(best[iy, ix])
            if score < MIN_SCORE:
                break
            top = score if top is None else top
            if i == per:
                saturated = saturated or score >= 0.9 * top
                break
            y0, y1, x0, x1 = max(0, iy - win), iy + win + 1, max(0, ix - win), ix + win + 1
            var = []
            for v, al in maps:
                sub = al[y0:y1, x0:x1]
                jy, jx = np.unravel_index(np.argmax(sub), sub.shape)
                sv = float(sub[jy, jx])
                if sv >= 0.85 * score:
                    var.append((-round(sv, 3), v.off, v, int(x0 + jx - v.shx), int(y0 + jy - v.shy)))
            var.sort(key=lambda t: t[:2])      # 잘 얹히는 순서, 같으면 미세 각도 0·배율 1에 가까운 것부터
            out.append((score, [(v, jx, jy) for _, _, v, jx, jy in var[:TOP_K]]))
            best[max(0, iy - nms):iy + nms + 1, max(0, ix - nms):ix + nms + 1] = -1
    return out, saturated


def why_not(r: dict, p=PARAM) -> list[str]:
    """지우는 까닭. 비어 있으면 살아남는다. r["strikes"]에 의심(한 종류까지는 봐준다), r["sure"]에 확정해도 되는 자리인지를 적는다."""
    why, strikes = [], []
    cs = p["CROSS_BASE"] + p["CROSS_PER_M2"] * r["area_m2"]
    if r["out_share"] > p["OUT_MAX"]:
        why.append("out")
    elif r["out_share"] > p["OUT_OK"]:
        strikes.append("out")
    if r["cross_m"] > p["CROSS_LOOSE"] * cs:
        why.append("cross")
    elif r["cross_m"] > cs:
        strikes.append("cross")
    if r["support"] < p["SUPPORT_MIN"]:
        why.append("walls")
    elif min(r["has_dir"]) >= 1.0 and min(r["ok_dir"]) < 1.0:
        why.append("walls1dir")   # 한 방향 벽만 맞으면 그 방향으로 미끄러질 수 있다
    elif r["support"] < p["SUPPORT_OK"]:
        strikes.append("walls")
    ev = r["walls_ev"]
    near = [L for L, d, st in ev if st == "near" and L >= p["LONG"]]
    on = [sum(1 for L, d, st in ev if st == "on" and L >= p["LONG"] and d == k) for k in (0, 1)]
    if any(st == "float" and L >= p["LONG"] for L, d, st in ev):
        strikes.append("float")   # 떠 있는 벽만으로는 지우지 않는다 (상부장 앞면이 긴 벽으로 스캔되기도 한다)
    nb = r["ap_bad"] + r.get("rev_bad", 0)
    if nb > p["AP_BAD_MAX"]:
        why.append("aps")
    elif nb:
        strikes.append("ap")
    if r.get("name_strong_bad"):
        why.append("name")
    elif r.get("name_bad"):
        strikes.append("name")
    r["strikes"] = strikes
    r["n_strikes"] = len({"walls" if k == "float" else k for k in strikes})   # 벽 맞음과 떠 있는 벽은 같은 근거라 한 번만 센다
    if not why and r["n_strikes"] >= 2:
        why.append("strikes")
    # 확정해도 되는 자리: 의심이 없고, 도면 벽에 안 맞는 긴 벽이 없거나 하나뿐이면서 나머지 벽이 자리를 넉넉히 못 박을 때
    r["sure"] = (not why) and (not strikes) and (not near or (len(near) == 1 and sum(on) >= p["SURE_ON"] and min(on) >= 2))
    return why


def _turn(deg: float) -> tuple:
    """덜 돌린 차례: 돌린 크기(10° 단위)가 작은 쪽, 같으면 반시계(+) 쪽"""
    w = (deg + 180.0) % 360.0 - 180.0
    return (round(abs(w) / 10.0), w < 0)


def quality(r: dict) -> tuple:
    return (-r["n_strikes"], r.get("name_ok", 0), round(r["support"], 1), r.get("door_gap", 0), r["support"], r["ap_ok"], -r["cross_m"],
            r.get("tight", 0.0), r["wall_share"])   # 나머지가 같으면 도면 벽 면에 더 딱 붙은 자세


def places(rows: list[dict], p=PARAM) -> list[dict]:
    """살아남은 자세를 자리로 묶는다. 자리마다 가장 좋은 자세 하나, 좋은 순서."""
    out: list[dict] = []
    for r in sorted(rows, key=quality, reverse=True):
        c = np.array(r["c"])
        for g in out:
            turn = abs((r["pose"][0] - g["best"]["pose"][0] + 180) % 360 - 180)
            if float(np.hypot(*(c - g["c"]))) <= p["SAME_M"] and turn <= p["SAME_DEG"]:
                g["n"] += 1
                break
        else:
            out.append({"best": r, "c": c, "n": 1})
    return out


def judge(peaks: list[list[dict]], saturated: bool, p=PARAM, plain: bool = False) -> dict:
    """peaks: 후보 자리마다 변형들의 근거. plain: 스캔에 방향을 가릴 것(문·창·이름·가구)이 하나도 없다."""
    rows = []
    for var in peaks:
        best = None
        for r in var:                           # 같은 자리의 변형 가운데 가장 나은 것
            r["why"] = why_not(r, p)
            key = (not r["why"],) + quality(r)
            if best is None or key > best[0]:
                best = (key, r)
        if best:
            rows.append(best[1])
    pls = places([r for r in rows if not r["why"]], p)
    same = lambda g, h: float(np.hypot(*(h["c"] - g["c"]))) <= p["SAME_M"]  # noqa: E731
    # 같은 자리에 방향만 다르게 놓인 자세끼리(네모난 방의 180° 뒤집힘)는 문이 문 자리에 더 많이 온 쪽만 남긴다
    pls = [g for g in pls if g["best"].get("door_gap", 0) >= max(h["best"].get("door_gap", 0) for h in pls if same(g, h))]
    if plain and pls and all(same(pls[0], g) for g in pls):
        pls = pls[:1]             # 방향을 가릴 것이 없는 스캔은 어느 방향으로 놓아도 합친 결과가 같다
    one_spot = len(pls) > 1 and all(float(np.hypot(*(g["c"] - pls[0]["c"]))) <= p["ONE_SPOT_M"] for g in pls)
    if one_spot:
        # 어느 곳인지는 정해졌고 방향(이나 벽 두께만큼의 차이)만 못 가렸다. 근거가 같으면 덜 돌린 쪽을 먼저 놓는다.
        # 방향을 고른 근거는 없으니 확정하지 않고 확인을 받는다 (나머지는 후보로 남는다)
        pls.sort(key=lambda g: (not g["best"]["sure"], g["best"]["n_strikes"], -g["best"].get("name_ok", 0),
                                -round(g["best"]["support"], 1), -g["best"]["ap_ok"]) + _turn(g["best"]["pose"][0]))
    if not pls:
        status = "none"
    elif len(pls) > 1:
        status = "unsure" if one_spot else "ambiguous"
    elif pls[0]["best"]["sure"] and not saturated:
        status = "found"
    else:
        status = "unsure"         # 하나 남았지만 도면과 다른 데가 있다: 확인을 받는다
    return {"status": status, "places": pls, "rows": rows, "saturated": saturated}


def search(plan: Plan, scan: Scan, allow: np.ndarray | None = None, p=PARAM) -> dict:
    cands, saturated = candidates(plan, scan, allow=allow)
    return judge([[v.measure(ix, iy) for v, ix, iy in var] for _, var in cands], saturated, p, plain=scan.plain)


@dataclass(frozen=True)
class Candidate:
    """후보 자리 하나. 자리 값은 plan_place.Place와 같은 규칙이다."""
    rot_deg: float
    scale: float
    tx: float
    ty: float
    center: tuple[float, float]     # 스캔 가운데가 놓이는 도면 좌표 (m)
    fit: float                      # 스캔 벽 길이 가운데 도면 면 위에 올라간 몫
    support: float                  # 1 m 넘는 스캔 벽 가운데 도면 벽 위에 놓인 벽의 길이 몫
    doubts: tuple[str, ...]         # 의심: out | cross | walls | float | ap | name
    sure: bool

    def place(self, found: bool = True) -> Place:
        return Place(self.rot_deg, self.scale, self.tx, self.ty, found=found, fit=self.fit, auto=True)

    def as_dict(self) -> dict:
        return {**asdict(self), "center": list(self.center), "doubts": list(self.doubts)}


@dataclass(frozen=True)
class Match:
    status: str                         # found | unsure | ambiguous | none
    candidates: tuple[Candidate, ...]   # 좋은 순서
    n_places: int                       # 남은 자리 수 (candidates는 limit까지만)
    saturated: bool = False

    def as_dict(self) -> dict:
        return {"status": self.status, "n_places": self.n_places, "candidates": [c.as_dict() for c in self.candidates]}


def _room_sides(room) -> list[int]:
    """스캔 벽마다 방이 어느 쪽인지: +1 = 벽 start→end의 왼쪽(법선 (-dy, dx)), -1 = 오른쪽, 0 = 모름(양쪽 다 바닥이거나 둘 다 아님)"""
    from .plan_place import FACE_PROBE_M, _in_poly

    rings = [np.array(r, float) for r in (room.floors or ([room.floor] if room.floor else [])) if r and len(r) >= 3]
    if not rings:
        from .outline import floor_outline
        o = floor_outline(room.walls)
        rings = [np.array(o, float)] if o and len(o) >= 3 else []
    inside = lambda q: any(bool(_in_poly(q[None], r)[0]) for r in rings)  # noqa: E731
    out = []
    for w in room.walls:
        a, b = np.array(w.start, float), np.array(w.end, float)
        L = float(np.hypot(*(b - a)))
        if L < 1e-6 or not rings:
            out.append(0)
            continue
        n = np.array([-(b - a)[1], (b - a)[0]]) / L
        left, right = inside((a + b) / 2 + n * FACE_PROBE_M), inside((a + b) / 2 - n * FACE_PROBE_M)
        out.append(0 if left == right else (1 if left else -1))
    return out


def refine(scan_room, plan_room, pl: Place) -> Place:
    """칸 그림 위에서 찾은 자리를 도면 벽 면에 점-선 맞춤으로 다듬는다 (옮기기·돌리기). 멀리 끌려가면 원래 자리를 둔다.

    스캔 벽은 방 쪽 면이라, 방을 보는 도면 면에만 붙인다 (같은 벽의 반대쪽 면에 붙으면 벽 두께만큼 어긋난다).
    배율은 받은 값과 그 둘레 0.5%, 그리고 1에서 다듬어 보고 가장 잘 붙는 것을 쓴다."""
    from .plan_place import CLAMP_M, DEFAULT_THICK_M, PARALLEL_DEG, SCALE_COST_M, _rot, share_on_plan

    A, B, out_n = [], [], []      # 도면 면 양 끝, 그 면이 보는 쪽 (벽 몸통 바깥)
    for w in plan_room.walls:
        a, b = np.array(w.start, float), np.array(w.end, float)
        L = float(np.hypot(*(b - a)))
        if L < 1e-6:
            continue
        n = np.array([-(b - a)[1], (b - a)[0]]) / L
        h = (w.thickness_m or DEFAULT_THICK_M) / 2
        A += [a + n * h, a - n * h]; B += [b + n * h, b - n * h]; out_n += [n, -n]
    pts, dirs, rn = [], [], []    # 스캔 벽 위 점, 벽 방향(도), 방 쪽 법선 (모르면 0)
    for w, side in zip(scan_room.walls, _room_sides(scan_room)):
        a, b = np.array(w.start, float), np.array(w.end, float)
        L = float(np.hypot(*(b - a)))
        if L <= 0.2:
            continue
        k = max(2, int(L / REFINE_STEP_M) + 1)
        pts.append(a + (b - a) * ((np.arange(k) + 0.5) / k)[:, None])
        dirs.append(np.full(k, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))))
        rn.append(np.tile(np.array([-(b - a)[1], (b - a)[0]]) / L * side, (k, 1)))
    if len(A) < 4 or len(pts) < 2:
        return pl
    A, B, out_n = np.array(A), np.array(B), np.array(out_n)
    pts, dirs, rn = np.concatenate(pts), np.concatenate(dirs), np.concatenate(rn)
    ab = B - A
    ll = np.maximum((ab ** 2).sum(1), 1e-12)
    seg_deg = np.degrees(np.arctan2(ab[:, 1], ab[:, 0]))
    known = (rn != 0).any(1)

    def nearest(M, t):
        """점마다 붙일 도면 면(나란하고 방을 보는 면 가운데 가장 가까운 것)과 그 거리"""
        q = pts @ M.T + t
        k = math.hypot(M[0, 0], M[1, 0])
        rot = math.degrees(math.atan2(M[1, 0], M[0, 0]))
        tt = np.clip(((q[:, None] - A) * ab).sum(2) / ll, 0, 1)
        dist = np.sqrt(((q[:, None] - (A + tt[..., None] * ab)) ** 2).sum(2))
        dist[np.abs(((dirs + rot)[:, None] - seg_deg[None, :] + 90) % 180 - 90) > PARALLEL_DEG] = np.inf
        dist[known[:, None] & ~(((rn @ (M / k).T) @ out_n.T) > 0.5)] = np.inf
        j = dist.argmin(1)
        return q, j, dist[np.arange(len(q)), j]

    def cost(M, t):
        return float(np.minimum(nearest(M, t)[2], CLAMP_M).mean()) + SCALE_COST_M * abs(math.hypot(M[0, 0], M[1, 0]) - 1)

    def snap(M, t):
        for rnd in range(12):
            q, j, d = nearest(M, t)
            near = d < (0.3 if rnd < 4 else 0.15)       # 처음엔 넓게 잡아 끌어오고, 다음엔 좁혀 다듬는다
            if near.sum() < 6:
                break
            n = out_n[j[near]]
            c = (n * A[j[near]]).sum(1) - (n * q[near]).sum(1)      # 면까지 남은 거리
            m = q[near].mean(0)
            r = q[near] - m
            rows = np.stack([n[:, 0] * -r[:, 1] + n[:, 1] * r[:, 0], n[:, 0], n[:, 1]], 1)   # 작은 돌림 θ와 옮김 (dx, dy)
            sol, _, rank, _ = np.linalg.lstsq(rows, c, rcond=None)
            if rank < 3:
                break
            th, dx, dy = sol
            R = _rot(math.degrees(th))
            M, t = R @ M, R @ (t - m) + m + np.array([dx, dy])
            if abs(th) + abs(dx) + abs(dy) < 1e-6:
                break
        return M, t

    M0, t0 = pl.matrix()
    mid = pts.mean(0)
    at0, rot0 = mid @ M0.T + t0, math.atan2(M0[1, 0], M0[0, 0])
    k0 = math.hypot(M0[0, 0], M0[1, 0])
    best = (cost(M0, t0), M0, t0)
    for k in sorted({round(k0, 5), round(k0 - 0.005, 5), round(k0 + 0.005, 5), 1.0}):
        Ms = M0 / k0 * k
        M, t = snap(Ms, at0 - mid @ Ms.T)        # 스캔 가운데를 그대로 두고 배율만 바꿔 시작한다
        turn = abs((math.degrees(math.atan2(M[1, 0], M[0, 0]) - rot0) + 180) % 360 - 180)
        if float(np.hypot(*(mid @ M.T + t - at0))) > REFINE_MAX_M or turn > REFINE_MAX_DEG:
            continue
        c = cost(M, t)
        if c < best[0] - 1e-9:
            best = (c, M, t)
    _, M, t = best
    out = Place(rot_deg=round(math.degrees(math.atan2(M[1, 0], M[0, 0])) % 360, 3), scale=round(math.hypot(M[0, 0], M[1, 0]), 5),
                tx=round(float(t[0]), 4), ty=round(float(t[1]), 4), found=pl.found, auto=pl.auto)
    return Place(**{**out.as_dict(), "fit": share_on_plan(scan_room.walls, plan_room, out)})


def match(scan_room, plan_room, at=None, radius_m: float = 2.0, limit: int = 4) -> Match:
    """스캔 집(방 쪽 면으로 옮긴 벽, plan_place.scan_faces)이 도면 집의 어디인지.
    at: 사람이 도면에서 짚은 점 (도면 m). 있으면 스캔 가운데가 그 반경 radius_m 안에 오는 자리만 본다."""
    scan = Scan.from_room(scan_room)
    if len(scan.walls) < 2 or len(plan_room.walls) < 2:
        return Match("none", (), 0)
    plan = Plan.from_room(plan_room)
    allow = None
    if at is not None:
        c = plan.to_px(np.array([at], float))[0]
        yy, xx = np.ogrid[0:plan.H, 0:plan.W]
        allow = (xx - c[0]) ** 2 + (yy - c[1]) ** 2 <= (radius_m / plan.px_m) ** 2
    res = search(plan, scan, allow)
    out: list[Candidate] = []
    same = 0
    for g in res["places"][:limit]:
        r = g["best"]
        rot, sc, tx, ty = r["pose"]
        pl = refine(scan_room, plan_room, Place(round(rot % 360, 3), round(1 / sc, 5), round(tx, 4), round(ty, 4)))
        M, t = pl.matrix()
        c = scan.center @ M.T + t
        if any(math.dist(c, o.center) < 0.05 and abs((pl.rot_deg - o.rot_deg + 180) % 360 - 180) < 1 for o in out):
            same += 1                # 다듬었더니 앞 후보와 같은 자리
            continue
        out.append(Candidate(pl.rot_deg, pl.scale, pl.tx, pl.ty, (round(float(c[0]), 3), round(float(c[1]), 3)), pl.fit,
                             r["support"], tuple(r["strikes"]), bool(r["sure"])))
    n = len(res["places"]) - same
    status = "unsure" if res["status"] == "ambiguous" and n == 1 else res["status"]   # 남은 곳이 하나면 여럿이 아니다. 근거는 그대로라 확정은 아니다
    return Match(status, tuple(out), n, bool(res["saturated"]))
