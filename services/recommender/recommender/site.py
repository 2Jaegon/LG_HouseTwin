"""가전 자리 실측: 가전이 들어갈 자리(벽감·벽 구간)를 찾고, 줄자로 잰 폭·높이·깊이에 맞게 그 자리 벽만 옮긴다.

설계: docs/superpowers/specs/2026-12-09-site-measure-design.md. 단위 m (입력 entry만 mm).
- 자리 = 가전 뒤 벽(back)과, 그 벽에 수직으로 닿은 양옆 벽(left·right, back 방향으로 앞·뒤) 사이.
  양옆 벽이 짧으면(NICHE_MAX_M) 벽감이라 깊이도 있다.
- 폭: 옆벽을 back 방향으로 옮긴다 (벽감은 양옆 반씩, 벽 구간은 한쪽). 깊이: back을 제 법선 방향으로 옮긴다. 옮긴 벽에 닿아 있던 벽은 제 줄을 따라 늘거나 준다.
- 집 전체 배율(reference)은 건드리지 않는다: 잰 값은 Wall.measured.length_m에 넣지 않는다.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from core.models import MeasuredDims, Room, Wall

TOUCH_M = 0.05           # 벽 끝이 다른 벽 면에서 이 안이면 닿은 것
PERP_COS = 0.087         # 약 5°: 이보다 작으면 수직
NICHE_MAX_M = 1.5        # 옆벽이 이보다 짧으면 벽감
MAX_DELTA_M, MAX_DELTA_RATIO = 0.3, 0.15  # 잰 값이 지금 값과 이보다 크게 다르면 다른 자리를 잰 것
MIN_SIZE_M = 0.1
SAME_M = 0.0005  # 화면은 mm로 반올림해 보인다: 보인 값을 그대로 재 넣으면 벽을 옮기지 않는다
REACH_M = 1.2  # 벽감이 아닌 벽 구간: 뒷벽에서 이만큼 안에 선 가전만 그 자리로 본다


class SiteError(ValueError):
    pass


@dataclass
class Site:
    back: str
    left: Optional[str]
    right: Optional[str]
    w_m: Optional[float]
    h_m: float
    d_m: Optional[float]
    niche: bool
    u0: Optional[float] = None  # back start에서 왼쪽·오른쪽 면까지 (m)
    u1: Optional[float] = None

    def to_dict(self) -> dict:
        r = lambda v: None if v is None else round(v * 1000)  # noqa: E731
        return {"back": self.back, "left": self.left, "right": self.right, "niche": self.niche,
                "w_mm": r(self.w_m), "h_mm": r(self.h_m), "d_mm": r(self.d_m)}


def _t(w: Wall) -> float:
    return w.thickness_m or 0.1


def _h(w: Wall) -> float:
    return (w.measured.height_m if w.measured and w.measured.height_m else None) or w.scanned.height_m


def _unit(w: Wall):
    L = math.dist(w.start, w.end) or 1e-9
    return ((w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L), L


def _seg_dist(p, a, b) -> float:
    ab = (b[0] - a[0], b[1] - a[1])
    L2 = ab[0] ** 2 + ab[1] ** 2 or 1e-18
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / L2))
    return math.dist(p, (a[0] + ab[0] * t, a[1] + ab[1] * t))


def _frame(back: Wall, at):
    """(u 방향, 방 쪽 법선 n, back 길이). n은 at(가전 가운데)이 있는 쪽"""
    u, L = _unit(back)
    side = 1.0 if u[0] * (at[1] - back.start[1]) - u[1] * (at[0] - back.start[0]) >= 0 else -1.0
    return u, (-u[1] * side, u[0] * side), L


def _sides(room: Room, back: Wall, u, n):
    """back에 수직으로 닿아 방 쪽으로 뻗은 벽: [(u 위치, 벽, 방 쪽 끝까지 v)]"""
    s0, out = back.start, []
    for w in room.walls:
        if w.wall_id == back.wall_id:
            continue
        d, _ = _unit(w)
        if abs(d[0] * u[0] + d[1] * u[1]) > PERP_COS:
            continue
        uv = [((p[0] - s0[0]) * u[0] + (p[1] - s0[1]) * u[1], (p[0] - s0[0]) * n[0] + (p[1] - s0[1]) * n[1]) for p in (w.start, w.end)]
        near, far = sorted(uv, key=lambda q: abs(q[1]))
        _, L = _unit(back)
        if abs(near[1]) <= _t(back) / 2 + TOUCH_M and far[1] > near[1] + MIN_SIZE_M and -TOUCH_M <= near[0] <= L + TOUCH_M:
            out.append((near[0], w, far[1]))
    return out


def _front_t(room: Room, side: Wall, far_pt) -> float:
    """옆벽 방 쪽 끝에 붙은 벽 두께 (벽감 입구 벽. 없으면 0)"""
    d, _ = _unit(side)
    for w in room.walls:
        if w.wall_id == side.wall_id:
            continue
        e, _ = _unit(w)
        if abs(d[0] * e[0] + d[1] * e[1]) <= PERP_COS and _seg_dist(far_pt, w.start, w.end) <= _t(side) / 2 + TOUCH_M:
            return _t(w)
    return 0.0


def nearest_wall(room: Room, at) -> Optional[Wall]:
    return min(room.walls, key=lambda w: _seg_dist(at, w.start, w.end), default=None)


def behind_wall(room: Room, at, yaw: float) -> Optional[Wall]:
    """가전 뒤쪽(앞 방향 yaw의 반대)으로 처음 닿는 벽. 벽감이 깊어도 옆벽이 아니라 뒷벽을 고른다. 없으면 None
    (가까운 아무 벽이나 고르면 가전이 기대지 않은 벽을 옮기게 된다)."""
    b = (-math.cos(yaw), -math.sin(yaw))
    best, hit = None, math.inf
    for w in room.walls:
        d, L = _unit(w)
        den = b[0] * d[1] - b[1] * d[0]
        if L < MIN_SIZE_M or abs(d[0] * b[0] + d[1] * b[1]) > 0.5 or abs(den) < 1e-9:  # 점 같은 벽, 옆벽은 뒷벽이 아니다
            continue
        ax, ay = w.start[0] - at[0], w.start[1] - at[1]
        t, s = (ax * d[1] - ay * d[0]) / den, (ax * b[1] - ay * b[0]) / den
        if t > 0 and -_t(w) / 2 <= s <= L + _t(w) / 2 and t < hit:
            best, hit = w, t
    return best


def find_site(room: Room, at, wall_id: Optional[str] = None, yaw: Optional[float] = None) -> Optional[Site]:
    """at(가전 가운데, 평면 m) 자리. wall_id를 주면 그 벽을, yaw(가전 앞 방향)를 주면 뒤쪽 벽을 뒷벽으로 본다."""
    back = next((w for w in room.walls if w.wall_id == wall_id), None) if wall_id else         behind_wall(room, at, yaw) if yaw is not None else nearest_wall(room, at)
    if back is None:
        return None
    u, n, L = _frame(back, at)
    uc = (at[0] - back.start[0]) * u[0] + (at[1] - back.start[1]) * u[1]
    sides = _sides(room, back, u, n)
    left = max((s for s in sides if s[0] < uc), key=lambda s: s[0], default=None)
    right = min((s for s in sides if s[0] > uc), key=lambda s: s[0], default=None)
    u0 = left[0] + _t(left[1]) / 2 if left else None
    u1 = right[0] - _t(right[1]) / 2 if right else None
    niche = bool(left and right and left[2] <= NICHE_MAX_M and right[2] <= NICHE_MAX_M)
    d = None
    if niche:
        def depth(s):
            w, far = s[1], max((s[1].start, s[1].end), key=lambda p: (p[0] - back.start[0]) * n[0] + (p[1] - back.start[1]) * n[1])
            return s[2] - _t(back) / 2 + _front_t(room, w, far) / 2
        d = min(depth(left), depth(right))
    h = max(_h(back), *(_h(s[1]) for s in (left, right) if s and niche)) if niche else _h(back)
    return Site(back.wall_id, left[1].wall_id if left else None, right[1].wall_id if right else None,
                (u1 - u0) if left and right else None, h, d, niche, u0, u1)


def guide(room: Room, s: Site, at) -> list[dict]:
    """3D에 '여기를 재 주세요'를 띄울 자리 (평면 xz m, 높이 y m). 폭은 옆벽 사이, 높이는 그 위, 깊이는 옆벽 따라."""
    back = room.wall(s.back)
    u, n, _ = _frame(back, at)
    o, face = back.start, _t(back) / 2
    pt = lambda uu, vv: [round(o[0] + u[0] * uu + n[0] * vv, 4), round(o[1] + u[1] * uu + n[1] * vv, 4)]  # noqa: E731
    mid = (s.u0 + s.u1) / 2 if s.u0 is not None and s.u1 is not None else (at[0] - o[0]) * u[0] + (at[1] - o[1]) * u[1]
    out = []
    if s.w_m is not None:
        out.append({"key": "w_mm", "xz": pt(mid, face + 0.15), "y": 0.8})
    side = min(mid + 0.45, s.u1 - 0.12) if s.u1 is not None else mid + 0.45  # 높이는 오른쪽 옆벽 쪽: 위에서 봐도 폭 글자와 안 겹치게
    out.append({"key": "h_mm", "xz": pt(side, face + 0.05), "y": round(min(1.45, s.h_m - 0.3), 3)})  # 제품 위 도구 막대에 가리지 않게
    if s.niche and s.d_m:
        out.append({"key": "d_mm", "xz": pt(s.u0 + 0.08, face + s.d_m / 2), "y": 0.6})
    return out


# ---- 벽 옮기기 ----
def _move(walls: dict[str, Wall], openings: list, wid: str, m) -> None:
    """벽 wid를 m만큼 옮기고, 그 벽에 닿아 있던 벽 끝은 제 줄을 따라 따라오게 한다. 따라올 수 없으면 SiteError."""
    s = walls[wid]
    du, _ = _unit(s)
    ns = (-du[1], du[0])
    shift = m[0] * ns[0] + m[1] * ns[1]  # 옮긴 벽 줄에 수직인 만큼만 닿은 벽 끝을 밀면 된다
    plan = []
    for x in walls.values():
        if x.wall_id == wid:
            continue
        for end in ("start", "end"):
            p = getattr(x, end)
            if _seg_dist(p, s.start, s.end) > _t(s) / 2 + TOUCH_M:
                continue
            dx, _ = _unit(x)
            k = dx[0] * ns[0] + dx[1] * ns[1]
            if abs(k) < PERP_COS:  # 옮기는 벽과 나란히 닿은 벽: 같이 밀어야 해서 국소로 못 바꾼다
                raise SiteError(x.wall_id)
            t = shift / k
            plan.append((x, end, (p[0] + dx[0] * t, p[1] + dx[1] * t)))
    walls[wid] = s.model_copy(update={"start": (s.start[0] + m[0], s.start[1] + m[1]), "end": (s.end[0] + m[0], s.end[1] + m[1])})
    for x, end, q in plan:
        cur = walls[x.wall_id]
        old_start = cur.start
        cur = cur.model_copy(update={end: (round(q[0], 6), round(q[1], 6))})
        L = math.dist(cur.start, cur.end)
        grow = L - math.dist(walls[x.wall_id].start, walls[x.wall_id].end)
        upd = {"scanned": cur.scanned.model_copy(update={"length_m": round(L, 4)})}
        if cur.measured and cur.measured.length_m is not None:
            upd["measured"] = cur.measured.model_copy(update={"length_m": round(cur.measured.length_m + grow, 4)})
        walls[x.wall_id] = cur.model_copy(update=upd)
        if end == "start":  # 문·창이 제자리에 있도록 벽 시작점이 움직인 만큼 offset을 고친다
            dx, _ = _unit(cur)
            moved = (cur.start[0] - old_start[0]) * dx[0] + (cur.start[1] - old_start[1]) * dx[1]
            for i, o in enumerate(openings):
                if o.wall_id == x.wall_id:
                    openings[i] = o.model_copy(update={"offset_m": round(o.offset_m - moved, 6)})


def _check(now: Optional[float], want: float, what: str) -> float:
    if now is None:
        raise SiteError(f"이 자리는 {what}를 잴 수 없어요")
    if want < MIN_SIZE_M or abs(want - now) > max(MAX_DELTA_M, MAX_DELTA_RATIO * now):
        raise SiteError(f"{what}가 지금 값({now * 1000:,.0f} mm)과 너무 달라요. 고른 자리와 잰 값을 다시 확인해 주세요")
    return want - now


def _side_cost(walls: dict[str, Wall], wid: str):
    s = walls[wid]
    joints = sum(1 for x in walls.values() if x.wall_id != wid
                 and min(_seg_dist(p, s.start, s.end) for p in (x.start, x.end)) <= _t(s) / 2 + TOUCH_M)
    return joints, math.dist(s.start, s.end)


def apply_site(room: Room, e: dict) -> Room:
    """entry e(back·left·right·center + w_mm·h_mm·d_mm) 하나를 덧씌운다. 못 하면 SiteError."""
    at = tuple(e["center"])
    walls = {w.wall_id: w for w in room.walls}
    openings = list(room.openings)

    def site():
        s = find_site(room.model_copy(update={"walls": list(walls.values()), "openings": openings}), at, e["back"])
        if s is None or (s.left, s.right) != (e.get("left"), e.get("right")):
            raise SiteError("자리를 다시 찾지 못했어요")
        return s

    s = site()
    if e.get("w_mm") is not None:
        delta = _check(s.w_m, e["w_mm"] / 1000, "폭")
        if abs(delta) > SAME_M:
            u, _ = _unit(walls[s.back])
            # 벽감은 양옆을 반씩 (가전이 가운데 그대로), 벽 구간은 붙은 벽이 적은 한쪽만 (같으면 오른쪽)
            order = sorted([[("r", s.right)], [("l", s.left)]], key=lambda q: _side_cost(walls, q[0][1]))
            if s.niche:
                order.insert(0, [("r", s.right), ("l", s.left)])
            last = None
            for moves in order:
                trial = dict(walls), list(openings)
                try:
                    for side, wid in moves:
                        k = delta / len(moves) * (1.0 if side == "r" else -1.0)
                        _move(trial[0], trial[1], wid, (u[0] * k, u[1] * k))
                except SiteError as err:
                    last = err
                    continue
                walls, openings = trial
                break
            else:
                raise SiteError(f"옆벽에 붙은 벽({last})까지 옮겨야 해서 이 자리 폭은 바꿀 수 없어요")
            s = site()
    if e.get("d_mm") is not None:
        if not s.niche:
            raise SiteError("깊이는 벽감(움푹 들어간 자리)만 잴 수 있어요")
        delta = _check(s.d_m, e["d_mm"] / 1000, "깊이")
        if abs(delta) > SAME_M:
            _, n, _ = _frame(walls[s.back], at)
            try:
                _move(walls, openings, s.back, (-n[0] * delta, -n[1] * delta))
            except SiteError as err:
                raise SiteError(f"뒷벽에 붙은 벽({err})까지 옮겨야 해서 이 자리 깊이는 바꿀 수 없어요") from None
            s = site()
    if e.get("h_mm") is not None:
        h = e["h_mm"] / 1000
        _check(s.h_m, h, "높이")
        for wid in (s.back, s.left, s.right) if s.niche else (s.back,):
            w = walls[wid]
            m = w.measured or MeasuredDims()
            walls[wid] = w.model_copy(update={"measured": m.model_copy(update={"height_m": round(h, 4)})})
    from worker.tidy import tidy_openings

    return tidy_openings(room.model_copy(update={"walls": [walls[w.wall_id] for w in room.walls], "openings": openings}))


def apply_sites(room: Room, entries: list[dict]) -> tuple[Room, list[dict]]:
    """잰 자리를 차례로 덧씌운 집과, 벽이 바뀌어 덧씌우지 못한 자리들."""
    stale = []
    for e in entries:
        ids = {w.wall_id for w in room.walls}
        if any(e.get(k) and e[k] not in ids for k in ("back", "left", "right")):
            stale.append(e)
            continue
        try:
            room = apply_site(room, e)
        except SiteError:
            stale.append(e)
    return room, stale


def label(e: dict) -> str:
    """판정 이유 한 줄: 어떤 잰 값을 기준으로 봤는지"""
    parts = [f"{ko} {e[k]:,} mm" for k, ko in (("w_mm", "폭"), ("h_mm", "높이"), ("d_mm", "깊이")) if e.get(k) is not None]
    return f"줄자로 잰 자리 기준 ({' · '.join(parts)})"


def site_at(room: Room, entries: list[dict], at) -> Optional[dict]:
    """at이 들어 있는 잰 자리 (판정에서 실측 여유를 쓸 때). 없으면 None."""
    for e in entries:
        if e.get("back") not in {w.wall_id for w in room.walls}:
            continue
        s = find_site(room, at, e["back"])
        if s is None or (s.back, s.left, s.right) != (e.get("back"), e.get("left"), e.get("right")):
            continue
        back = room.wall(s.back)
        u, n, _ = _frame(back, at)
        uc = (at[0] - back.start[0]) * u[0] + (at[1] - back.start[1]) * u[1]
        vc = (at[0] - back.start[0]) * n[0] + (at[1] - back.start[1]) * n[1]
        inside = (s.u0 is None or uc >= s.u0 - TOUCH_M) and (s.u1 is None or uc <= s.u1 + TOUCH_M)             and 0 < vc <= (s.d_m or REACH_M) + _t(back) / 2  # 뒷벽 앞에 선 가전만 (방 건너편은 아님)
        if inside:
            return e
    return None


def settle(room: Room, e: dict, at, half_w: Optional[float] = None) -> tuple[float, float]:
    """잰 자리에 맞춰 옮긴 가전 가운데. 벽감은 가운데로, 벽 구간은 옆벽이 파고든 만큼만 안으로 (half_w: 가전 폭 절반 m).
    자리를 못 찾으면 그대로."""
    s = find_site(room, at, e.get("back"))
    if s is None or (s.left, s.right) != (e.get("left"), e.get("right")):
        return tuple(at)
    back = room.wall(s.back)
    u, _, _ = _frame(back, at)
    uc = (at[0] - back.start[0]) * u[0] + (at[1] - back.start[1]) * u[1]
    if s.niche:
        to = (s.u0 + s.u1) / 2
    elif half_w:
        lo = -math.inf if s.u0 is None else s.u0 + half_w
        hi = math.inf if s.u1 is None else s.u1 - half_w
        to = (s.u0 + s.u1) / 2 if lo > hi else min(max(uc, lo), hi)
    else:
        return tuple(at)
    return (at[0] + u[0] * (to - uc), at[1] + u[1] * (to - uc))
