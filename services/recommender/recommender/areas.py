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

PURPOSES = {"kitchen": "주방", "living": "거실", "bedroom": "침실", "utility": "다용도실",
            "entrance": "현관", "veranda": "베란다", "other": "기타"}

# 도면에 적힌 방 이름 → 용도. 앞에서부터 본다 ('주방'에 '방'이 들어 있어 침실은 맨 뒤)
NAME_WORDS: list[tuple[str, tuple[str, ...]]] = [
    ("veranda", ("발코니", "베란다", "테라스", "balcony", "terrace")),
    ("kitchen", ("주방", "부엌", "식당", "다이닝", "키친", "kitchen", "dining")),
    ("living", ("거실", "living")),
    ("utility", ("다용도", "세탁", "보일러", "utility", "laundry")),
    ("entrance", ("현관", "entrance")),
    ("other", ("욕실", "화장실", "드레스", "파우더", "창고", "팬트리", "알파", "bath", "dress")),
    ("bedroom", ("침실", "방", "bed")),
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

    def has(self, p) -> bool:
        return _inside(p, self.polygon)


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
