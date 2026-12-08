"""도면 칸마다 적힌 방 이름을 room.json에 넣고, 이름으로 발코니·공용부·현관을 다룬다.

AI는 칸마다 무엇이 적혔는지만 읽는다(core/plan_read.py). 칸 모양과 창 자리는 여기서 코드가 정한다.
평면 좌표 (x, y)는 그림 오른쪽·아래가 +, 단위 m.
"""
from __future__ import annotations

import math
import re

from typing import Iterable

from core.models import Room, RoomLabel, Wall

from .outline import floor_outline
from .rooms import _inside, find_rooms

BALCONY_WORDS = ("발코니", "베란다")


def cell_at(rooms: list[dict], p) -> dict | None:
    """p가 들어 있는 가장 작은 칸"""
    hit = [r for r in rooms if _inside(p, r["polygon"])]
    return min(hit, key=lambda r: r["area_m2"]) if hit else None


def _spot(poly, t: float, near) -> tuple[float, float]:
    """칸(poly) 긴 쪽으로 t(0~1)만큼 간 줄에서 칸 안 가운데 점. 한 칸에 이름이 여럿이면 적힌 차례대로 나눠 둔다"""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    tall = max(ys) - min(ys) >= max(xs) - min(xs)
    a, b = (1, 0) if tall else (0, 1)  # a = 나눠 가는 축, b = 그 줄 위에서 가운데를 찾는 축
    lo, hi = min(p[a] for p in poly), max(p[a] for p in poly)
    v = lo + t * (hi - lo)
    cross = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        if (p[a] <= v) != (q[a] <= v):
            cross.append(p[b] + (v - p[a]) * (q[b] - p[b]) / (q[a] - p[a]))
    cross.sort()
    spans = list(zip(cross[::2], cross[1::2])) or [(near[b], near[b])]
    s0, s1 = next(((s0, s1) for s0, s1 in spans if s0 <= near[b] <= s1), max(spans, key=lambda s: s[1] - s[0]))
    m = round((s0 + s1) / 2, 3)
    return (round(v, 3), m) if not tall else (m, round(v, 3))


def apply_spaces(room: Room, spaces, x0: float, y0: float) -> Room:
    """도면 칸 읽은 것(spaces, mm. x0·y0 = room 원점)을 room에 방 이름 글자로 넣는다"""
    if not spaces:
        return room
    rooms, _ = find_rooms(room.walls)
    labels = []
    for sp in spaces:
        at = (round((sp.x_mm - x0) / 1000, 3), round((sp.y_mm - y0) / 1000, 3))
        names = [n.strip() for n in sp.names if n.strip()]
        cell = cell_at(rooms, at)
        spread = [n for n in names if not any(w in n for w in ENTRY_WORDS)]  # 현관은 entry_label이 현관문 안쪽에 둔다
        for n in names:
            k = spread.index(n) if n in spread and len(spread) > 1 and cell is not None else None
            labels.append(RoomLabel(text=n, at=at if k is None else _spot(cell["polygon"], (k + 0.5) / len(spread), at)))
    # 발코니 바깥 창은 도면에 그려진 것만 둔다 (없는 창을 만들지 않는다. 창 없는 발코니 바깥은 balcony_edges가 난간으로)
    return room.model_copy(update={"labels": labels})


SHARED_WORDS = ("계단", "엘리베이터", "승강기", "E/V", "E.V", "EV")  # 아파트 공용부: 고객 집이 아니다 (지예, 2026-12-04)


def _shared(name: str) -> bool:
    return any(w in name for w in SHARED_WORDS)


def _shared_cells(room: Room, rooms: list[dict], sides: dict) -> tuple[dict[str, list[str]], set[str]]:
    """(칸마다 적힌 이름, 공용부 칸들). 공용부 = 계단·엘리베이터 칸과, 거기서 문·트인 곳으로 이어지는 이름 없는 칸들"""
    named: dict[str, list[str]] = {}
    for l in room.labels:
        c = cell_at(rooms, l.at)
        if c is not None:
            named.setdefault(c["room_id"], []).append(l.text)
    shared = {rid for rid, ns in named.items() if all(_shared(n) for n in ns)}
    opened = {o.wall_id for o in room.openings if o.wall_id}
    touching: dict[str, set[str]] = {}  # 문·트인 곳으로 통하는 옆 칸들 (막힌 벽 너머 집 안 신발장·수납칸은 번지지 않게)
    for wid, s in sides.items():
        if wid not in opened:
            continue
        left, right = {r for *_, r in s.get("left", [])}, {r for *_, r in s.get("right", [])}
        for a in left:
            touching.setdefault(a, set()).update(right)
        for b in right:
            touching.setdefault(b, set()).update(left)
    grow = list(shared)
    while grow:  # 이름 없는 칸이 공용부에 붙어 있으면 공용 로비
        for nb in touching.get(grow.pop(), ()):
            if nb not in shared and nb not in named:
                shared.add(nb)
                grow.append(nb)
    return named, shared


def drop_shared(room: Room) -> Room:
    """계단·엘리베이터 칸과 거기 붙은 이름 없는 칸(현관 밖 공용 로비)을 뺀다.
    그 칸들이나 집 밖만 보는 벽은 빼고, 집 쪽 칸을 한 면이라도 보는 벽(현관문 벽 등)은 남긴다.
    벽은 split_at_joints로 나눈 다음에 부른다 (벽 한 장이 집과 공용부에 걸치지 않게)."""
    if not any(_shared(l.text) for l in room.labels):
        return room
    rooms, sides = find_rooms(room.walls)
    _, shared = _shared_cells(room, rooms, sides)
    gone = set()
    for w in room.walls:
        seen = {r for side in sides.get(w.wall_id, {}).values() for *_, r in side}
        if seen and seen <= shared:
            gone.add(w.wall_id)
    keep_label = [l for l in room.labels if not ((c := cell_at(rooms, l.at)) and c["room_id"] in shared)]
    return room.model_copy(update={"walls": [w for w in room.walls if w.wall_id not in gone],
                                   "openings": [o for o in room.openings if o.wall_id not in gone],
                                   "labels": keep_label})


LEDGE_M = 0.3     # 발코니 창 밖 띠(턱)의 바깥 선 높이. 난간 높이로 세우면 창 앞을 막는 반쪽 벽이 된다 (지예, 2026-12-07)
PARAPET_M = 1.2   # 발코니 바깥 난간벽 높이 (난간 기준 높이 1.2 m). 천장까지 서 있으면 테라스 쪽 벽이 너무 높다 (지예, 2026-12-04)
STRIP_M = 0.8     # 발코니 바깥 창을 두 줄로 그려 생긴 띠 칸은 이보다 얇다


def _names_by_cell(room: Room, rooms: list[dict]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for l in room.labels:
        c = cell_at(rooms, l.at)
        if c is not None:
            out.setdefault(c["room_id"], []).append(l.text)
    return out


def _balconies(names: dict[str, list[str]]) -> set[str]:
    return {rid for rid, ns in names.items() if any(w in n for n in ns for w in BALCONY_WORDS)}


def _seen(sides: dict, wid: str) -> tuple[set[str], set[str]]:
    s = sides.get(wid, {})
    return {r for *_, r in s.get("left", [])}, {r for *_, r in s.get("right", [])}


def _outward(w, sides: dict, house, cells: set[str] | None = None) -> bool:
    """한쪽은 칸(cells를 주면 그 칸들만), 반대쪽은 집 밖. 방으로 안 잡히는 작은 칸(덕트)이라도 집 테두리 안이면 집 밖이 아니다"""
    l, r = _seen(sides, w.wall_id)
    if cells is None:
        if bool(l) == bool(r):
            return False
    elif not ((l and l <= cells and not r) or (r and r <= cells and not l)):
        return False
    if house is None:
        return True
    L = math.dist(w.start, w.end) or 1
    ux, uy = (w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L
    k = -1 if l else 1  # 빈 쪽 법선: 왼쪽 법선 (-uy, ux)의 반대 또는 그대로
    mx, my = (w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2
    return not _inside((mx - k * uy * OUT_PROBE_M, my + k * ux * OUT_PROBE_M), house)


def outside_walls(room: Room) -> set[str]:
    """집 밖을 보는 벽 id: 바깥벽(한쪽은 방, 반대쪽은 집 밖)과 발코니에 닿은 벽.
    스캔에만 있는 창은 이 벽에만 단다 (recommender.planfit.plan_structure). 방과 방 사이 벽은 들지 않는다"""
    rooms, sides = find_rooms(room.walls)
    balc = _balconies(_names_by_cell(room, rooms))
    house = floor_outline(room.walls)
    return {w.wall_id for w in room.walls
            if _outward(w, sides, house) or (set().union(*_seen(sides, w.wall_id)) & balc)}


def balcony_edges(room: Room, building: list[Wall] | None = None) -> Room:
    """발코니 바깥쪽. 벽은 split_at_joints로 나눈 다음에 부른다.
    building: 공용부(계단·엘리베이터)를 빼기 전 벽. 뺀 공용부 자리도 건물 안이라 그쪽을 보는 벽은 집 밖이 아니다.
    - 도면에 바깥 창이 그려진 발코니는 그대로 둔다 (방 창 + 바깥 창 2중, 지예 2026-12-04).
    - 창 없이 벽만 그린 발코니는 집 밖을 보는 긴 앞쪽 벽을 난간 높이로 낮춘다(창틀 없이). 짧은 옆벽은 그대로 둔다.
    - 발코니 밖 얇은 띠 칸: 발코니와 사이 벽에 창이 그려져 있으면 창 밖 턱(띠 바깥 벽만 낮은 턱 LEDGE_M),
      창 없이 줄만 그은 띠는 발코니에 합친다."""
    rooms, sides = find_rooms(room.walls)
    names = _names_by_cell(room, rooms)
    balc = _balconies(names)
    if not balc:
        return room
    glazed = {o.wall_id for o in room.openings if o.type == "window"}
    gone, ledges = set(), set()
    for c in rooms:
        if c["room_id"] in names:
            continue
        xs, ys = [p[0] for p in c["polygon"]], [p[1] for p in c["polygon"]]
        if min(max(xs) - min(xs), max(ys) - min(ys)) > STRIP_M:
            continue
        flat = (max(xs) - min(xs)) >= (max(ys) - min(ys))  # 띠가 가로로 길다
        by_id = {w.wall_id: w for w in room.walls}
        around = [(wid, *_seen(sides, wid)) for wid in c["wall_ids"]
                  if (abs(by_id[wid].start[1] - by_id[wid].end[1]) < 1e-6) == flat]  # 긴 변만 (짧은 끝은 거실 등에 닿아도 된다)
        if not around or not all((l | r) <= balc | {c["room_id"]} for _, l, r in around):
            continue  # 긴 변이 발코니·집 밖 말고 다른 칸에 붙어 있으면 띠가 아니다
        between = {wid for wid, l, r in around if (l | r) & balc and c["room_id"] in (l | r)}
        if between & glazed:
            ledges.add(c["room_id"])
        else:
            gone |= between
    if gone:
        room = room.model_copy(update={"walls": [w for w in room.walls if w.wall_id not in gone],
                                       "openings": [o for o in room.openings if o.wall_id not in gone]})
        rooms, sides = find_rooms(room.walls)
        balc = _balconies(_names_by_cell(room, rooms))

    house = floor_outline(building if building is not None else room.walls)

    def outward(w, cells) -> bool:
        return _outward(w, sides, house, cells)

    glazed = {o.wall_id for o in room.openings if o.type == "window"}
    def to_ledge(w, rid) -> bool:
        l, r = _seen(sides, w.wall_id)
        return bool((l == {rid} and r and r <= ledges) or (r == {rid} and l and l <= ledges))

    # 바깥(또는 창 밖 난간 띠)으로 난 창이 그려진 발코니는 닫힌 발코니: 벽을 낮추지 않는다
    shut = {rid for rid in balc if any(w.wall_id in glazed and (outward(w, {rid}) or to_ledge(w, rid)) for w in room.walls)}
    open_ = (balc - shut) | ledges
    box = {}
    for c in rooms:
        xs, ys = [p[0] for p in c["polygon"]], [p[1] for p in c["polygon"]]
        box[c["room_id"]] = (max(xs) - min(xs), max(ys) - min(ys))

    def end_wall(w) -> bool:
        """길쭉한 발코니의 짧은 옆벽: 집 바깥벽이 이어진 벽이라 난간이 아니다"""
        l, r = _seen(sides, w.wall_id)
        bx, by = box[next(iter(l or r))]
        if max(bx, by) < END_RATIO * min(bx, by):
            return False
        return (abs(w.start[0] - w.end[0]) < abs(w.start[1] - w.end[1])) == (bx > by)

    low = {w.wall_id for w in room.walls if outward(w, open_) and not end_wall(w)}
    if not low:
        return room
    curb = {w.wall_id for w in room.walls if w.wall_id in low and outward(w, ledges)}  # 창 밖 띠의 바깥 선
    walls = [w.model_copy(update={"scanned": w.scanned.model_copy(update={"height_m": LEDGE_M if w.wall_id in curb else PARAPET_M})})
             if w.wall_id in low else w for w in room.walls]
    return room.model_copy(update={"walls": walls, "openings": [o for o in room.openings if o.wall_id not in low]})


DOOR_H_M = 2.1  # 문 높이 (plan_room.DOOR와 같다)


def open_sealed_rooms(room: Room, two_leaf: Iterable[str] = ()) -> Room:
    """현관에서 문으로 못 가는 방 앞 안쪽 벽의 '창'은 문이다.

    도면이 문 두 짝을 흰 네모 둘로 그리면 창 기호와 같아 보여 창으로 읽힌다 (집도면: 복도 → 침실 둘 앞 전실).
    그대로 두면 3D에서 그 자리가 벽으로 막히고 방이 갇힌다. 현관문(한쪽만 집인 벽의 문)에서 문·트인 곳을 따라가
    닿지 못하는 칸이 있고, 닿는 칸과 그 칸 사이 벽에 창이 있으면 그 창을 문으로 바꾼다.
    - 제 문이 있는 방 앞의 창(주방과 다용도실 사이 창)은 그대로 둔다.
    - 발코니는 큰 유리문(창)으로 드나드니 건드리지 않는다. 창을 두 줄로 그려 생긴 얇은 띠 칸도 방이 아니다.
    - 현관문을 못 읽은 도면은 어디서 출발할지 몰라 그대로 둔다.
    벽은 split_at_joints로 나누고 공용부를 뺀 다음에 부른다."""
    if not any(o.type == "window" for o in room.openings):
        return room
    rooms, sides = find_rooms(room.walls)
    walls = {w.wall_id: w for w in room.walls}
    balc = _balconies(_names_by_cell(room, rooms))
    thin = set()
    for c in rooms:
        xs, ys = [p[0] for p in c["polygon"]], [p[1] for p in c["polygon"]]
        if min(max(xs) - min(xs), max(ys) - min(ys)) <= STRIP_M:
            thin.add(c["room_id"])

    def across(o) -> tuple[str | None, str | None]:
        """문·창 자리에서 벽 양쪽 칸 (집 밖이면 None)"""
        w = walls.get(o.wall_id)
        if w is None:
            return None, None
        t = (o.offset_m + o.width_m / 2) / (math.dist(w.start, w.end) or 1)
        s = sides.get(o.wall_id, {})
        return tuple(next((r for t0, t1, r in s.get(side, []) if t0 - 1e-6 <= t <= t1 + 1e-6), None) for side in ("left", "right"))

    span = {o.opening_id: across(o) for o in room.openings}
    reached = {c for o in room.openings if o.type == "door" for a, b in [span[o.opening_id]] if (a is None) != (b is None)
               for c in (a, b) if c is not None}
    if not reached:
        return room
    turned: set[str] = set()

    def walk() -> None:
        grew = True
        while grew:
            grew = False
            for o in room.openings:
                a, b = span[o.opening_id]
                if a is None or b is None or (o.type == "window" and o.opening_id not in turned):
                    continue
                if (a in reached) != (b in reached):
                    reached.update((a, b))
                    grew = True

    walk()
    for o in room.openings:
        a, b = span[o.opening_id]
        if o.type != "window" or a is None or b is None or {a, b} & (balc | thin) or (a in reached) == (b in reached):
            continue
        turned.add(o.opening_id)
        walk()
    if not turned:
        return room
    two_leaf_set = set(two_leaf)
    used = {o.opening_id for o in room.openings}
    openings, n = [], 0
    for o in room.openings:
        if o.opening_id in turned:
            n = next(k for k in range(n + 1, len(used) + len(turned) + 2) if f"d{k}" not in used)
            used.add(f"d{n}")
            upd = {"opening_id": f"d{n}", "type": "door", "height_m": DOOR_H_M, "sill_m": 0.0}
            if o.opening_id in two_leaf_set and o.hinge is None:  # 호 없이 문짝 두 짝만 그린 문은 미닫이
                upd["operation"] = "sliding"
            o = o.model_copy(update=upd)
        openings.append(o)
    return room.model_copy(update={"openings": openings})


END_RATIO = 1.2     # 발코니 긴 변이 짧은 변의 이만큼은 돼야 앞·옆을 가린다
OUT_PROBE_M = 0.15  # 벽 빈 쪽으로 이만큼 나간 점이 집 테두리 밖이면 집 밖

ENTRY_WORDS = ("현관",)
ENTRY_IN_M = 0.9  # 현관 이름은 현관문에서 이만큼 안쪽에


def name_entry(room: Room) -> Room:
    """현관 칸에 '현관' 이름을 준다. 방 이름을 읽는 쪽이 현관을 옆 칸(거실) 이름에 섞어 적거나 아예 못 읽어도
    현관은 제 칸으로 남는다 (이름 없는 칸은 계단·엘리베이터에 붙은 공용 로비로 보고 현관문째 뺀다. 2026-12-06 읽기).
    현관 칸 = 이름 없는 칸인데 문으로 집 칸과 이어지고, 또 다른 문(현관문)으로 이름 없는 공용 로비와 이어지는 칸.
    공용부가 그려지지 않은 도면에서는 '현관'이 다른 이름과 섞여 적혔을 때만, 집 밖으로 문이 난 이름 없는 옆 칸을 현관으로 본다.
    벽을 나눈 뒤, drop_shared 앞에 부른다."""
    rooms, sides = find_rooms(room.walls)
    named, shared = _shared_cells(room, rooms, sides)
    by_id = {w.wall_id: w for w in room.walls}
    doors: dict[str, set] = {}  # 칸 → 문 너머 칸들 (집 밖은 None)
    for o in room.openings:
        if o.type != "door" or o.wall_id not in by_id:
            continue
        left, right = _seen(sides, o.wall_id)
        for a in left or {None}:
            for b in right or {None}:
                doors.setdefault(a, set()).add(b)
                doors.setdefault(b, set()).add(a)
    home = set(named) - shared
    # 현관문 밖 = 이름 없는 공용 로비. 계단실·엘리베이터로 바로 난 문은 로비의 문이지 현관문이 아니다 (엘리베이터 문)
    out = (shared - set(named)) if shared else {None}

    def entry_of(cells) -> str | None:
        got = {u for h in cells for u in doors.get(h, ()) if u is not None and u not in named
               and any(x != u and x in out for x in doors.get(u, ()))}
        return next(iter(got)) if len(got) == 1 else None

    by_cell = {c["room_id"]: c for c in rooms}

    def point(rid: str) -> tuple[float, float]:
        poly = by_cell[rid]["polygon"]
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        return _spot(poly, 0.5, ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))

    entry = [l for l in room.labels if any(w in l.text for w in ENTRY_WORDS)]
    if not entry:
        u = entry_of(home) if shared else None
        return room if u is None else room.model_copy(update={"labels": [*room.labels, RoomLabel(text=ENTRY_WORDS[0], at=point(u))]})
    labels = list(room.labels)
    for i, l in enumerate(labels):
        c = cell_at(rooms, l.at) if l in entry else None
        if c is None or len(named.get(c["room_id"], [])) < 2:
            continue  # 현관 혼자 있는 칸은 그대로
        if (u := entry_of({c["room_id"]})) is not None:
            labels[i] = l.model_copy(update={"at": point(u)})
    return room.model_copy(update={"labels": labels})


def entry_label(room: Room) -> Room:
    """현관이 다른 방 이름과 한 칸에 겹쳐 적혔으면 현관 이름을 현관문(한쪽만 집인 벽의 문) 안쪽으로 옮긴다.
    drop_shared 다음에 부른다 (공용 로비를 빼야 현관문 바깥이 집 밖이 된다)."""
    entry = [l for l in room.labels if any(w in l.text for w in ENTRY_WORDS)]
    if not entry:
        return room
    rooms, sides = find_rooms(room.walls)
    by_id = {w.wall_id: w for w in room.walls}
    moved = {}
    for l in entry:
        cell = cell_at(rooms, l.at)
        if cell is None or not any(o is not l and cell_at(rooms, o.at) is cell for o in room.labels):
            continue  # 현관 혼자 있는 칸은 그대로
        for o in room.openings:
            w = by_id.get(o.wall_id)
            if o.type != "door" or w is None:
                continue
            left, right = _seen(sides, w.wall_id)
            if not ((left == {cell["room_id"]} and not right) or (right == {cell["room_id"]} and not left)):
                continue
            L = math.dist(w.start, w.end) or 1
            ux, uy = (w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L
            k = 1 if left else -1  # 왼쪽 법선 (-uy, ux)
            u = o.offset_m + o.width_m / 2
            moved[id(l)] = (round(w.start[0] + ux * u - k * uy * ENTRY_IN_M, 3), round(w.start[1] + uy * u + k * ux * ENTRY_IN_M, 3))
            break
    if not moved:
        return room
    return room.model_copy(update={"labels": [l.model_copy(update={"at": moved[id(l)]}) if id(l) in moved else l for l in room.labels]})
