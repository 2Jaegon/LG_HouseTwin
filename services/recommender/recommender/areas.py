"""영역(주방·거실·침실·베란다…)으로 '배치하기'가 자리를 찾을 범위를 정한다. 순수 Python.

규칙 (docs/specs/areas.md):
1. 그 물건이 맞는 용도의 영역이 있으면 그 안에서만 찾는다.
2. 없거나 자리가 없으면 다른 용도 영역(베란다·현관 포함)을 피해서 찾는다.
3. 그래도 없으면 베란다·현관만 피해서, 마지막으로 집 어디서든.
벽·문·창처럼 영역과 상관없는 것은 처음부터 어디서든 찾는다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

PURPOSES = {"kitchen": "주방", "dining": "식당", "living": "거실", "bedroom": "침실", "room": "방",
            "dressroom": "드레스룸", "bathroom": "욕실", "utility": "다용도실", "laundry": "세탁실",
            "entrance": "현관", "veranda": "베란다", "other": "기타"}
# 세분한 용도 → 자리 찾기·세트에서 같이 보는 큰 용도 (방은 침실처럼, 식당은 주방처럼)
PARENT = {"room": "bedroom", "dressroom": "bedroom", "dining": "kitchen", "laundry": "utility"}


def kind_of(purpose: str | None) -> str | None:
    """용도 → 추천·비교·세트에서 보는 큰 용도 (방 → 침실, 세탁실 → 다용도실). 나머지는 그대로."""
    return PARENT.get(purpose, purpose)

# 도면에 적힌 방 이름 → 용도. 앞에서부터 본다 ('주방'에 '방'이 들어 있어 침실은 맨 뒤)
NAME_WORDS: list[tuple[str, tuple[str, ...]]] = [
    ("veranda", ("발코니", "베란다", "테라스", "balcony", "terrace")),
    ("kitchen", ("주방", "부엌", "식당", "다이닝", "키친", "kitchen", "dining")),
    ("living", ("거실", "living")),
    ("utility", ("다용도", "세탁", "보일러", "utility", "laundry")),
    ("entrance", ("현관", "entrance")),
    ("bathroom", ("욕실", "화장실", "bath")),
    ("dressroom", ("드레스", "파우더", "dress")),
    ("other", ("창고", "팬트리", "알파")),
    ("bedroom", ("침실", "안방", "bed")),
    ("room", ("방",)),
]

# 꾸미기 가구 → 어울리는 용도. 빈 집합 = 어디든(베란다·현관만 피함), None = 영역을 보지 않음
DECOR_USE: dict[str, Optional[set[str]]] = {
    "sofa": {"living"}, "coffee": {"living"}, "tvstand": {"living"}, "rug": {"living", "bedroom"},
    "table": {"kitchen"}, "islandtable": {"kitchen"}, "island": {"kitchen"}, "sink": {"kitchen"},
    "basecab": {"kitchen"}, "hood": {"kitchen"}, "islandhood": {"kitchen"}, "chair": {"kitchen", "living"},
    "bed": {"bedroom"}, "wardrobe": {"bedroom"}, "dresser": {"bedroom"}, "desk": {"bedroom"},
    "wall": None, "partition": None, "door": None, "window": None, "glassdoor": None,
}
SIDE_SPACES = {"veranda", "entrance"}  # 맞는 영역이 아니면 물건을 두지 않는 곳


def purposes_of_name(name: str | None) -> list[str]:
    """'거실·주방' → ['living', 'kitchen']. 모르면 []."""
    out: list[str] = []
    for part in (name or "").replace("/", "·").replace(",", "·").split("·"):
        low = part.strip().lower()
        if not low:
            continue
        for purpose, words in NAME_WORDS:
            if any(w in low for w in words):
                if purpose not in out:
                    out.append(purpose)
                break
    return out


def wanted(category: str, zone_fit: list[str] | None) -> Optional[set[str]]:
    """이 물건이 어울리는 용도. 가전은 카탈로그 zone_fit, 꾸미기 가구는 DECOR_USE."""
    if category.startswith("decor_"):
        key = category[len("decor_"):]
        if key.startswith("cab_"):
            return {"kitchen"}
        use = DECOR_USE.get(key, set())
        return None if use is None else set(use)
    want = set(zone_fit or [])
    if "utility" in want:
        want.add("veranda")
    return want


@dataclass
class Area:
    zone_id: str | None
    name: str
    purposes: set[str]
    polygon: list = field(default_factory=list)

    def __post_init__(self):
        self.purposes = {*self.purposes, *(PARENT[p] for p in self.purposes if p in PARENT)}

    def has(self, p) -> bool:
        return _inside(p, self.polygon)


@dataclass
class OpenArea(Area):
    """벽으로 닫히지 않은 곳: 이름 자리로 가른 조각에서 닫힌 방(holes)은 뺀다."""
    holes: list = field(default_factory=list)

    def has(self, p) -> bool:
        return _inside(p, self.polygon) and not any(_inside(p, h) for h in self.holes)


@dataclass
class Region:
    kind: str  # in(맞는 영역 안) · avoid(다른 영역을 피함) · side(베란다·현관만 피함) · any(어디든)
    ok: Callable[[tuple], bool]
    name: str | None = None  # in일 때 그 영역 이름


def search_order(areas: list[Area], want: Optional[set[str]]) -> list[Region]:
    """자리를 찾아볼 범위를 차례대로."""
    areas = [a for a in areas if len(a.polygon) >= 3]
    if want is None or not areas:
        return [Region("any", lambda p: True)]
    out: list[Region] = []
    match = [a for a in areas if a.purposes & want]
    if match:
        out.append(Region("in", lambda p, m=match: any(a.has(p) for a in m), "·".join(dict.fromkeys(a.name for a in match))))
    other = [a for a in areas if not (a.purposes & want)]
    side = [a for a in other if a.purposes & SIDE_SPACES]
    if not want:  # 어디든 어울리는 것(조명·수납장)은 베란다·현관만 피한다
        other = side
    if other:
        out.append(Region("avoid", lambda p, o=other: not any(a.has(p) for a in o)))
    if side and len(side) < len(other):
        out.append(Region("side", lambda p, s=side: not any(a.has(p) for a in s)))
    out.append(Region("any", lambda p: True))
    return out


def _inside(p, poly) -> bool:
    x, y, c = p[0], p[1], False
    n = len(poly)
    for i in range(n):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % n]
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            c = not c
    return c


# 벽면 맞춤가구 세트의 방 (cabinet_presets.json starters의 room). 드레스룸은 따로 용도가 없어 이름으로 침실 세트에 붙인다
SET_ROOM = {"bedroom": "bedroom", "utility": "utility", "veranda": "utility", "entrance": "entrance", "living": "living", "kitchen": "kitchen"}
DRESS_WORDS = ("드레스", "dress", "옷방", "walk-in")
# 벽 양쪽이 다 영역이면 붙박이장·세탁·신발장을 둘 방 쪽을 장 정면으로
SIDE_RANK = ("bedroom", "utility", "veranda", "entrance", "kitchen", "living", "other")
SIDE_M = 0.3  # 벽 가운데선에서 이만큼 떨어진 점으로 어느 영역인지 본다


def is_dress(name: str | None) -> bool:
    low = (name or "").lower()
    return any(w in low for w in DRESS_WORDS)


def room_for(purpose: str | None, name: str | None = None) -> str | None:
    """영역 용도·이름 → 세트 방. 세트가 없는 곳(욕실 등)은 None."""
    if purpose == "other":
        return "bedroom" if is_dress(name) else None
    return SET_ROOM.get(PARENT.get(purpose, purpose or ""))


SIDE_SURE_M = 0.02  # 누른 점이 벽 가운데선에서 이보다 가까우면 어느 쪽인지 모른다


def wall_sides(start, end, zones: list[dict]) -> list[dict]:
    """벽 양쪽: [{sign, zone_id, purpose, name, inward}] 두 개 (그 쪽 영역이 없으면 zone_id 등은 None).
    벽 1/4·1/2·3/4 지점에서 양쪽으로 SIDE_M 떨어진 점이 둘 이상 든 영역을 그 쪽의 영역으로 본다."""
    dx, dz = end[0] - start[0], end[1] - start[1]
    L = (dx * dx + dz * dz) ** 0.5
    if L < 1e-6:
        return []
    n = (-dz / L, dx / L)
    out = []
    for sign in (1, -1):
        pts = [(start[0] + dx * t + n[0] * SIDE_M * sign, start[1] + dz * t + n[1] * SIDE_M * sign) for t in (0.25, 0.5, 0.75)]
        z = next((z for z in zones if len(z.get("polygon_m") or []) >= 3 and sum(_inside(p, z["polygon_m"]) for p in pts) >= 2), {})
        out.append({"sign": sign, "zone_id": z.get("zone_id"), "purpose": z.get("purpose"), "name": z.get("name"),
                    "inward": [round(pts[1][0], 4), round(pts[1][1], 4)]})
    return out


def side_of(start, end, toward) -> int | None:
    """점 toward가 벽(start→end)의 어느 쪽인지: wall_sides의 sign (1 | -1). 가운데선에 붙어 있으면 None"""
    dx, dz = end[0] - start[0], end[1] - start[1]
    L = (dx * dx + dz * dz) ** 0.5
    if L < 1e-6 or toward is None:
        return None
    d = ((toward[0] - start[0]) * -dz + (toward[1] - start[1]) * dx) / L
    return None if abs(d) < SIDE_SURE_M else (1 if d > 0 else -1)


def wall_side(start, end, zones: list[dict], toward=None) -> dict | None:
    """벽이 어느 영역에 붙어 있고 어느 쪽이 그 영역 안인지. zones: [{zone_id, purpose, name, polygon_m}].
    toward(누른 쪽 점)가 있으면 그 쪽 (영역이 없어도 그 쪽을 본다, zone_id None). 없으면 영역이 있는 쪽, 둘 다면 SIDE_RANK 순.
    돌려줌: {zone_id, purpose, name, inward: [x, z]} (inward = 그 쪽 점) 또는 None."""
    sides = wall_sides(start, end, zones)
    sign = side_of(start, end, toward)
    if sign is not None:
        s = next(s for s in sides if s["sign"] == sign)
        return {k: s[k] for k in ("zone_id", "purpose", "name", "inward")}
    rank = lambda s: SIDE_RANK.index(k) if (k := PARENT.get(s["purpose"], s["purpose"])) in SIDE_RANK else len(SIDE_RANK)  # noqa: E731
    found = sorted((s for s in sides if s["zone_id"]), key=rank)
    return {k: found[0][k] for k in ("zone_id", "purpose", "name", "inward")} if found else None
