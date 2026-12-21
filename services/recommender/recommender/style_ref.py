"""인테리어 레퍼런스 분석 결과(구조화 JSON) 검증 · 우리 집 구조에 맞게 바꾸기 (docs/builtin-layout/PLAN.md Phase 5).

- 분석 결과는 이 스키마(ReferenceAnalysis)를 통과한 것만 설계 엔진에 넘긴다. 모르는 값은 null/unknown, 사진 속 치수·모델명은 받지 않는다.
- 레퍼런스를 복제하지 않는다. 이 집에서 실제로 되는 후보(규칙 엔진이 만든 것) 중에서 레퍼런스 특징과 가장 맞는 것을 고르고,
  반영한 것 · 바꾼 것 · 뺀 것과 그 까닭을 나눠 돌려준다. 좌표·치수는 늘 규칙 엔진이 정한다.
- 순수 계산만 한다 (LLM 호출 없음).
"""
from __future__ import annotations

import json
import hashlib
import math
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

SCHEMA_VERSION = 1
REF_DIR = Path(__file__).resolve().parents[3] / "data" / "references"
LAYOUT_KO = {"straight": "일자형", "l": "ㄱ자형", "u": "ㄷ자형", "galley": "11자형", "island": "아일랜드형", "peninsula": "반도형"}
Tri = Optional[bool]  # 모르면 None
Layout = Literal["straight", "l", "u", "galley", "island", "peninsula"]
Kind = Literal["wood", "matte", "gloss", "mirror", "glass", "stone", "stone_veined", "travertine", "plaster", "unknown"]
SideKind = Literal["wood", "matte", "gloss", "stone", "stone_veined", "travertine", "plaster", "unknown"]


def _hex(v):
    if v is None:
        return v
    if not (isinstance(v, str) and len(v) == 7 and v[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in v[1:])):
        raise ValueError("색은 #rrggbb")
    return v.lower()


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


PhotoSpace = Literal["kitchen", "other", "not_room", "unknown"]
PhotoSurface = Literal["upper", "upper_side", "lower", "lower_side", "counter", "tall", "tall_side",
                       "island", "island_counter", "island_side", "backsplash", "wall", "floor"]
PinMaterial = Literal["wood", "matte", "gloss", "mirror", "glass", "stone", "stone_veined",
                      "travertine", "plaster", "steel", "tile", "fabric", "paint", "unknown"]


class PhotoPoint(_M):
    surface: PhotoSurface
    x: int = Field(ge=0, le=1000)
    y: int = Field(ge=0, le=1000)
    kind: PinMaterial = "unknown"


class PhotoPin(PhotoPoint):
    hex: str

    @field_validator("hex")
    @classmethod
    def _color(cls, v):
        return _hex(v)


CabinetPhotoSurface = Literal["upper", "upper_side", "lower", "lower_side", "counter",
                              "tall", "tall_side", "island", "island_counter", "island_side"]


class CabinetPhotoPoint(PhotoPoint):
    surface: CabinetPhotoSurface
    grain: Literal["h", "v", "diag"] | None = None
    pattern: Literal["fine", "medium", "bold"] | None = None


class CabinetPhotoSample(CabinetPhotoPoint):
    hex: str
    detail_hex: str | None = None
    albedo_hex: str | None = None

    @field_validator("hex", "detail_hex", "albedo_hex")
    @classmethod
    def _color(cls, value):
        return _hex(value)


class LayoutPref(_M):
    primary: Literal["straight", "l", "u", "galley", "island", "peninsula", "unknown"] = "unknown"
    alternatives: list[Layout] = Field(default_factory=list, max_length=5)  # 사진만으로 하나로 정할 수 없을 때 함께 두는 가설
    confidence: float = Field(0.0, ge=0, le=1)

    # Observed relative to the main cabinet run. These are never survey dimensions.
    island_aspect_ratio: Optional[float] = Field(None, ge=1, le=8, strict=True)
    island_length_share: Optional[float] = Field(None, ge=.15, le=.95, strict=True)
    island_position: Literal["center", "offset_start", "offset_end", "unknown"] = "unknown"
    island_alignment: Literal["parallel", "perpendicular", "unknown"] = "unknown"


    @field_validator("island_position", "island_alignment", mode="before")
    @classmethod
    def _island_unknown(cls, value):
        return "unknown" if value is None else value


class WallFill(_M):
    to_ceiling: Tri = None             # 천장까지 이어진 가구 면
    continuous_front: Tri = None       # 가구 전면이 한 면처럼 이어짐
    appliances_integrated: Tri = None  # 가전이 장 안에 들어가 가구와 한 면


class TallUnits(_M):
    block: Tri = None                  # 냉장고·오븐을 모은 키큰장 블록
    contents: list[Literal["fridge", "kimchi", "oven", "microwave", "pantry", "storage"]] = Field(default_factory=list, max_length=8)
    position: Literal["run_end", "side_wall", "unknown"] = "unknown"


class CabinetRules(_M):
    upper: Literal["to_ceiling", "standard", "none", "open_shelf", "unknown"] = "unknown"
    lower: Literal["drawers", "doors", "mixed", "unknown"] = "unknown"
    door_style: Literal["flat", "shaker", "glass", "mixed", "unknown"] = "unknown"
    handle: Literal["handleless", "bar", "knob", "groove", "unknown"] = "unknown"  # groove: 문 끝 홈 손잡이


class Zones(_M):
    sink_at_window: Tri = None
    cooktop_own_wall: Tri = None
    island_role: Literal["prep", "storage", "sink", "cooktop", "dining", "none", "unknown"] = "unknown"


class Counter(_M):
    continuous: Tri = None
    corner_joined: Tri = None


class Materials(_M):
    """색은 #rrggbb. 실제 마감 id는 이 집 마감 목록에서 가장 가까운 것으로 고른다 (지어낸 재질 id는 받지 않는다)."""
    upper: Optional[str] = None
    lower: Optional[str] = None
    tall: Optional[str] = None
    counter: Optional[str] = None
    backsplash: Optional[str] = None
    floor: Optional[str] = None
    upper_kind: Kind = "unknown"
    lower_kind: Kind = "unknown"
    tall_kind: Kind = "unknown"
    counter_kind: Literal["stone", "stone_veined", "travertine", "wood", "steel", "unknown"] = "unknown"
    island: Optional[str] = None       # 아일랜드를 하부장과 따로 칠할 때
    island_kind: Kind = "unknown"
    side: Optional[str] = None
    side_kind: SideKind = "unknown"
    upper_side: Optional[str] = None
    upper_side_kind: SideKind = "unknown"
    lower_side: Optional[str] = None
    lower_side_kind: SideKind = "unknown"
    tall_side: Optional[str] = None
    tall_side_kind: SideKind = "unknown"
    island_side: Optional[str] = None
    island_side_kind: SideKind = "unknown"
    island_counter: Optional[str] = None
    island_counter_kind: Literal["stone", "stone_veined", "travertine", "wood", "steel", "unknown"] = "unknown"
    wall: Optional[str] = None
    wall_kind: Literal["plaster", "fabric", "stone", "paint", "unknown"] = "unknown"

    @field_validator("upper", "lower", "tall", "counter", "backsplash", "floor", "island",
                     "side", "upper_side", "lower_side", "tall_side", "island_side", "island_counter", "wall")
    @classmethod
    def _v(cls, v):
        return _hex(v)


class Finish(_M):
    matte: Tri = None
    indirect_light: Tri = None
    notes: list[str] = Field(default_factory=list, max_length=6)


class DetailPreferences(_M):
    upper_niche: Tri = None
    appliance_niche: Tri = None
    backsplash_pattern: Literal["brick", "vertical", "solid", "unknown"] = "unknown"
    floor_kind: Literal["wood", "tile", "unknown"] = "unknown"
    end_panel: Literal["waterfall", "panel", "unknown"] = "unknown"  # 아일랜드 끝: 상판 재질이 바닥까지(waterfall) / 도어 판
    accent_band: Tri = None  # 서랍 줄 사이 다른 재질 띠 (홈 손잡이를 다른 마감으로 칠한 것)


# 프리셋 규칙의 모듈 이름: cabinet_presets.json id 또는 appliance:<카탈로그 분류>. "a|b"는 둘 중 하나면 된다.
APPLIANCE_CATS = frozenset({"refrigerator", "kimchi_refrigerator", "freezer", "oven", "microwave", "dishwasher", "cooktop",
                            "water_purifier", "wine_cellar"})


def _module(v: str) -> str:
    from .runs import presets
    for part in v.split("|"):
        if part.startswith("appliance:"):
            if part[len("appliance:"):] not in APPLIANCE_CATS:
                raise ValueError(f"없는 가전 분류: {part}")
        elif part not in presets()["by_id"]:
            raise ValueError(f"없는 장 프리셋: {part}")
    return v


class WallSequence(_M):
    wall: str = Field(max_length=30)                       # 사진 기준 이름 (예: 뒤 벽, 아일랜드)
    photo_ids: list[int] = Field(min_length=1, max_length=12)
    visible: str = Field(max_length=80)                    # 사진에 실제로 보이는 범위
    modules: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("photo_ids")
    @classmethod
    def _photos(cls, v):
        if any(not 1 <= n <= 12 for n in v):
            raise ValueError("사진 번호는 1~12")
        return v

    @field_validator("modules")
    @classmethod
    def _mods(cls, v):
        return [_module(x) for x in v]


class Relation(_M):
    text: str = Field(max_length=120)
    kind: Literal["observed", "recommended", "required"]  # 사진에서 봄 / 권장 / 필수


class PresetRules(_M):
    """사진에서 본 배치 규칙. 엔진은 읽지 않고 화면·보고에만 쓴다 (좌표·치수는 늘 규칙 엔진이 정한다)."""
    wallSequences: list[WallSequence] = Field(default_factory=list, max_length=6)
    relations: list[Relation] = Field(default_factory=list, max_length=12)
    requiredModules: list[str] = Field(default_factory=list, max_length=12)
    optionalModules: list[str] = Field(default_factory=list, max_length=16)
    checks: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("requiredModules", "optionalModules")
    @classmethod
    def _mods(cls, v):
        return [_module(x) for x in v]


class ReferenceAnalysis(_M):
    schema_version: Literal[1] = 1
    referenceId: str = Field(max_length=40)
    title: str = Field(max_length=60)
    analyzed_by: dict = Field(default_factory=dict)     # {source, model?, prompt_version?, photo_checked}
    layoutPreferences: LayoutPref = Field(default_factory=LayoutPref)
    wallFill: WallFill = Field(default_factory=WallFill)
    tallUnitPreferences: TallUnits = Field(default_factory=TallUnits)
    cabinetRules: CabinetRules = Field(default_factory=CabinetRules)
    appliancePreferences: list[Literal["fridge", "kimchi", "oven", "microwave", "dishwasher", "cooktop", "hood", "sink"]] = Field(default_factory=list, max_length=10)
    functionalZonePreferences: Zones = Field(default_factory=Zones)
    counter: Counter = Field(default_factory=Counter)
    materialPreferences: Materials = Field(default_factory=Materials)
    colorPalette: list[str] = Field(default_factory=list, max_length=8)
    finishPreferences: Finish = Field(default_factory=Finish)
    detailPreferences: DetailPreferences = Field(default_factory=DetailPreferences)
    adaptationRules: list[str] = Field(default_factory=list, max_length=10)
    confidence: float = Field(0.0, ge=0, le=1)
    unknownFields: list[str] = Field(default_factory=list, max_length=40)
    paletteId: Optional[str] = Field(None, max_length=60)  # 기본 마감 조합 (data/finishes/kitchen_palettes.json)
    featured: Optional[int] = Field(None, ge=1, le=99)    # 목록 맨 앞 대표 (작을수록 앞)
    presetRules: Optional[PresetRules] = None
    photoSpace: PhotoSpace | None = None
    photoPins: list[PhotoPin] = Field(default_factory=list, max_length=13)

    @field_validator("colorPalette")
    @classmethod
    def _p(cls, v):
        return [_hex(x) for x in v]

    @field_validator("paletteId")
    @classmethod
    def _pal(cls, v):
        if v is not None:
            from .kitchen_palette import get
            get(v)
        return v


def validate(data: dict) -> ReferenceAnalysis:
    """스키마 검증. 맞지 않으면 ValueError (설계 엔진에 넘기지 않는다)."""
    return ReferenceAnalysis.model_validate(data)


def fingerprint(ref: ReferenceAnalysis) -> str:
    """사진 관찰·가구 구성 recipe의 변경을 감지한다. 설치 승인 토큰이 아니다."""
    payload = ref.model_dump(mode="json")
    # The sample coordinates and room label are evidence; the sampled colors already affect the recipe.
    payload.pop("photoSpace")
    payload.pop("photoPins")
    # Keep the revision of older analyses that have no newly supported observations.
    for key in ("island_aspect_ratio", "island_length_share", "island_position", "island_alignment"):
        if payload["layoutPreferences"][key] in (None, "unknown"):
            del payload["layoutPreferences"][key]
    for part in ("side", "upper_side", "lower_side", "tall_side", "island_side", "island_counter", "wall"):
        if payload["materialPreferences"][part] is None:
            del payload["materialPreferences"][part]
        if payload["materialPreferences"][part + "_kind"] == "unknown":
            del payload["materialPreferences"][part + "_kind"]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def builtin() -> list[ReferenceAnalysis]:
    """기본 제공 레퍼런스: data/references/ref_*.json (미리 분석해 둔 것). 스키마를 통과한 것만."""
    return [validate(json.loads(f.read_text(encoding="utf-8"))) for f in sorted(REF_DIR.glob("ref_*.json"))]


def describe(ref: ReferenceAnalysis) -> dict:
    """관찰한 디자인 정보만 목록과 후보에 돌려준다. 설치 승인이 아니다."""
    d = ref.detailPreferences.model_dump()
    labels = []
    if ref.cabinetRules.upper == "to_ceiling":
        labels.append("천장까지 닫힌 상부장")
    if d["upper_niche"]:
        labels.append("하단 오픈 니치")
    if d["appliance_niche"]:
        labels.append("가전 니치")
    labels += [x for x in ({"handleless": "무손잡이", "groove": "홈 손잡이"}.get(ref.cabinetRules.handle),
                           {"waterfall": "석재 측판"}.get(d["end_panel"]),
                           "서랍 사이 포인트 띠" if d["accent_band"] else None) if x]
    labels += [x for x in ({"brick":"벽돌 패턴 벽면","vertical":"세로 타일","solid":"단색 작업벽"}.get(d["backsplash_pattern"]),
                           {"wood":"목재 바닥","tile":"타일 바닥"}.get(d["floor_kind"])) if x]
    if ref.finishPreferences.indirect_light:
        labels.append("간접조명")
    return {"id":ref.referenceId,"title":ref.title,"image":ref.analyzed_by.get("image"),
            "details":d,"summary":" · ".join(labels),"evidence":list(ref.analyzed_by.get("evidence") or []),
            "paletteId":ref.paletteId,"featured":ref.featured}


MISSING_REASON = "이 집 설계안에 자리가 없어 넣지 않았어요 (자동으로 추가하지 않음)"


def preset_report(ref: ReferenceAnalysis, placements: list[dict], category_of) -> dict | None:
    """프리셋 규칙과 이 집 설계안을 나란히 보여 준다. 아무것도 넣지 않는다. 빠진 필수 모듈은 이유와 함께 적는다.
    placements: 이 설계안이 만든 장·가전. 장은 cab.preset, 가전은 category_of(sku)로 센다. 규칙이 없으면 None."""
    rules = ref.presetRules
    if rules is None:
        return None
    have = {(x.get("cab") or {}).get("preset") for x in placements} - {None}
    have |= {f"appliance:{c}" for x in placements if x.get("sku") and (c := category_of(x["sku"]))}

    def placed(module: str) -> bool:
        return any(part in have for part in module.split("|"))
    by = lambda k: [r.text for r in rules.relations if r.kind == k]  # noqa: E731
    return {"observed": by("observed"), "recommended": by("recommended"), "required": by("required"),
            "wall_sequences": [w.model_dump() for w in rules.wallSequences],
            "missing_required": [{"module": m, "reason": MISSING_REASON} for m in rules.requiredModules if not placed(m)],
            "optional_not_added": [m for m in rules.optionalModules if not placed(m)],
            "checks": list(rules.checks)}


def _rgb(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def nearest_finish(hex_: str | None, options: list[dict], kind: str | None = None) -> dict | None:
    """가장 가까운 마감 (색 거리. 같은 재질 종류가 있으면 그중에서). options: [{id, label, hex, kind}]."""
    if not hex_ or not options:
        return None
    pool = [o for o in options if kind and kind != "unknown" and o.get("kind") == kind] or options
    r = _rgb(hex_)

    def far(o):  # RGB 거리 + 채도 차이 (회색을 녹색·베이지로 잘못 고르지 않게)
        q = _rgb(o["hex"])
        return math.dist(r, q) + 2 * abs((max(r) - min(r)) - (max(q) - min(q)))
    return min(pool, key=lambda o: (far(o) if o.get("hex") else 1e9, o["id"]))


def photo_finish_match(color: str | None, kind: str | None, finish: dict) -> float:
    """관찰된 색과 재질을 함께 비교한다. 색만 관찰됐다면 재질은 추측하지 않는다."""
    rendered_color = finish.get("hex")
    actual_kind = finish.get("kind")
    kind = {"tile": "stone", "steel": "metal", "mirror": "gloss", "glass": "gloss"}.get(kind, kind)
    material = 1.
    if kind not in (None, "unknown") and kind != actual_kind:
        stone = {"stone", "stone_veined", "travertine"}
        material = .9 if kind in stone and actual_kind in stone else .65
    if not color:
        return material if actual_kind else 0.
    if not rendered_color:
        return 0.
    r, q = _rgb(color), _rgb(rendered_color)
    distance = math.dist(r, q) + abs((max(r) - min(r)) - (max(q) - min(q)))
    return material * max(0., 1. - distance / 310)


def nearest_photo_finish(color: str | None, options: list[dict], kind: str | None = None) -> dict | None:
    """검은 석재를 밝은 석재로 바꾸는 식의 큰 명도 차이를 피한다."""
    if not color:
        return None
    usable = [option for option in options if option.get("hex")]
    return min(usable, key=lambda o: (-photo_finish_match(color, kind, o), o["id"]), default=None)


def finishes_for(ref: ReferenceAnalysis, palette: dict) -> dict:
    """레퍼런스 색·재질 → 이 집 마감 목록 id. 하부장 색은 도어(front), 상판은 top. 모르면 넣지 않는다."""
    m, out = ref.materialPreferences, {}
    kind = lambda k: {"mirror": "gloss", "glass": "gloss"}.get(k, k)  # noqa: E731 (거울·유리 도어 마감은 없다)
    front = nearest_finish(m.lower or m.tall or m.upper, palette.get("panel", []), kind(m.lower_kind if m.lower else m.tall_kind if m.tall else m.upper_kind))
    if front:
        out["front"] = front
        out["body"] = front
    top = nearest_finish(m.counter, palette.get("top", []), m.counter_kind)
    if top:
        out["top"] = top
    want = {"handleless": "push", "groove": "groove_alu"}.get(ref.cabinetRules.handle)  # 홈 색은 마감 조합(paletteId)이 정한다
    handle = next((x for x in palette.get("handle", []) if x["id"] == want), None)
    if handle:
        out["handle"] = handle
    return out


def layout_similarity(ref: ReferenceAnalysis, candidate: dict) -> float:
    lp = ref.layoutPreferences
    want_island = lp.primary == "island" or ref.functionalZonePreferences.island_role not in ("none", "unknown")
    want_pantry = "pantry" in ref.tallUnitPreferences.contents
    c = candidate
    score = 0.5 if c["layout"] == lp.primary else 0.3 if c["layout"] in lp.alternatives else 0.0
    if want_island and c.get("island"):
        score += 0.2
    if want_pantry == bool(c["spec"].get("pantry")):
        score += 0.1
    if ref.tallUnitPreferences.block and any("tall" in w["roles"] for w in c["spec"]["walls"]):
        score += 0.1
    cooktop_own_wall = ref.functionalZonePreferences.cooktop_own_wall
    if c["layout"] == lp.primary == "galley" and cooktop_own_wall is not None:
        cooking = [w["wall_id"] for w in c["spec"]["walls"] if "cooktop" in w["roles"]]
        washing = [w["wall_id"] for w in c["spec"]["walls"] if "sink" in w["roles"]]
        if len(cooking) == len(washing) == 1 and (cooking != washing) == cooktop_own_wall:
            score += 0.18
    if c["spec"].get("dropped"):
        score -= 0.2
    island = c.get("island") or {}
    if isinstance(island, dict) and island.get("w") and island.get("d"):
        actual = island.get("reference_geometry") or {}
        aspect, share = _island_proportions(island)
        score += .15 * _proportion_match(lp.island_aspect_ratio, aspect)
        score += .18 * _proportion_match(lp.island_length_share, share)
        if lp.island_position != "unknown" and lp.island_position == actual.get("position"):
            score += .07
        if lp.island_alignment != "unknown" and lp.island_alignment == actual.get("alignment"):
            score += .07
        if ref.detailPreferences.end_panel == "waterfall" and island.get("shape") == "waterfall":
            score += .12
        if lp.primary == "island" and island.get("peninsula"):
            score += .15  # A connected working surface can retain this part of the composition.
        role = {"prep": "storage", "storage": "storage", "sink": "sink", "cooktop": "cooktop"}.get(
            ref.functionalZonePreferences.island_role)
        if role and island.get("function") == role:
            score += .08
    joins = c.get("_reference_joins") or {}
    if (ref.counter.continuous or ref.wallFill.continuous_front) and joins.get("continuous"):
        score += .08
    if ref.counter.corner_joined and joins.get("corner"):
        score += .1
    return score


def _island_proportions(island: dict) -> tuple[float, float | None]:
    w, d = island["w"], island["d"]
    run = (island.get("reference_geometry") or {}).get("wall_run_mm")
    return max(w, d) / min(w, d), max(w, d) / run if run else None


def _proportion_match(observed: float | None, actual: float | None) -> float:
    if observed is None or not actual:
        return 0.
    return max(0., 1. - abs(math.log(actual / observed)))


def island_report(ref: ReferenceAnalysis, island: dict | None) -> dict[str, list[str]]:
    """Report observed cues against measured candidate geometry."""
    report = {"applied": [], "changed": []}
    if not island:
        return report
    pref = ref.layoutPreferences
    actual = island.get("reference_geometry") or {}
    labels = {"center": "가운데", "offset_start": "시작 쪽", "offset_end": "끝 쪽",
              "parallel": "벽면 장과 나란히", "perpendicular": "벽면 장과 직각"}
    aspect, share = _island_proportions(island)
    if pref.island_length_share is not None and share is not None:
        actual_length = round(max(island["w"], island["d"]))
        if abs(share / pref.island_length_share - 1) <= .15:
            report["applied"].append(f"벽면 장에 대한 아일랜드 길이 비율 반영 · {actual_length:,} mm")
        else:
            report["changed"].append(f"설치·통로에 맞춰 아일랜드 길이를 {actual_length:,} mm로 조정했어요")
    if pref.island_aspect_ratio is not None and abs(aspect / pref.island_aspect_ratio - 1) <= .2:
        report["applied"].append("아일랜드의 길이와 폭 비율 반영")
    for label, observed, measured in (
        ("위치", pref.island_position, actual.get("position")),
        ("방향", pref.island_alignment, actual.get("alignment")),
    ):
        if observed == "unknown" or not measured:
            continue
        if observed == measured:
            report["applied"].append(f"아일랜드 {label} · {labels[measured]}")
        else:
            report["changed"].append(f"공간에 맞춰 아일랜드 {label} 조정 · {labels[measured]}")
    if ref.detailPreferences.end_panel == "waterfall" and island.get("shape") == "waterfall":
        report["applied"].append("상판에서 측면까지 이어지는 마감")
    return report


def match(ref: ReferenceAnalysis, cands: list[dict]) -> tuple[dict | None, float]:
    """이 집에서 되는 후보 중 레퍼런스 구조와 가장 맞는 것 (같으면 총점이 높은 것). 돌려줌: (후보, 맞춤 정도 0~1)."""
    if not cands:
        return None, 0.0
    def fit(c):
        return layout_similarity(ref, c)
    if any(c.get("assessment") for c in cands):
        cands=[c for c in cands if (c.get("assessment") or {}).get("installation",{}).get("status")!="blocked"]
        if not cands:
            return None,0.
        def priority(c):
            rank=tuple((c.get("assessment") or {}).get("rank_key") or [1,9999,9999,9999,9999,0])
            return (*rank[:-1],-fit(c),rank[-1],c["id"])
        best=min(cands,key=priority)
    else:
        best = max(cands, key=lambda c: (fit(c), c["score"]["total"] or 0, c["id"]))
    return best, round(max(0.0, min(1.0, fit(best))), 2)


def explain(ref: ReferenceAnalysis, chosen: dict, home: dict) -> dict:
    """반영한 것 · 바꾼 것 · 뺀 것과 그 까닭.
    home: {excluded: [{layout, why}], windows: bool, ceiling_ok: bool, oven: bool, finish: {front|top: {id, label}}}"""
    applied, changed, excluded = [], [], []
    lp = ref.layoutPreferences
    lay = chosen["layout"]
    why_ex = {x["layout"]: x["why"] for x in home.get("excluded", [])}
    if lp.primary != "unknown":
        if lay == lp.primary:
            applied.append(f"레이아웃: {LAYOUT_KO[lay]}")
        else:
            changed.append(f"레이아웃: 레퍼런스 {LAYOUT_KO[lp.primary]} → 이 집 {LAYOUT_KO[lay]} "
                           f"({why_ex.get(lp.primary) or '이 집 벽 구조로는 그 레이아웃이 안 돼요'})")
    if lp.primary == "island" or ref.functionalZonePreferences.island_role not in ("none", "unknown"):
        if chosen.get("island"):
            applied.append("아일랜드")
            role = ref.functionalZonePreferences.island_role
            if role in ("cooktop", "sink"):
                changed.append(f"아일랜드의 {'조리기기' if role == 'cooktop' else '싱크'}: 지금 아일랜드는 수납형이라 "
                               f"{'조리기기' if role == 'cooktop' else '싱크'}는 벽 쪽 줄에 뒀어요")
        else:
            excluded.append(f"아일랜드: {why_ex.get('island') or '이 집에서는 아일랜드를 둘 통로가 모자라요'}")
    t = ref.tallUnitPreferences
    if t.block:
        applied.append("냉장고 중심 키큰장 블록 (줄 끝)")
    if "pantry" in t.contents:
        if chosen["spec"].get("pantry"):
            applied.append("냉장고 옆 팬트리")
        else:
            excluded.append("냉장고 옆 팬트리: 이 집 벽 길이로는 작업대가 모자라져 뺐어요")
    if "oven" in t.contents or "microwave" in t.contents:
        if home.get("oven"):
            applied.append("오븐장 (키큰장 블록)")
        elif home.get("oven_dropped"):
            excluded.append("오븐장: 이 집 벽 길이로는 냉장고 옆에 같이 둘 자리가 없어 뺐어요")
        else:
            excluded.append("오븐장: 카탈로그에 빌트인 오븐 장 기준이 있는 모델이 없어 넣지 않았어요")
    if ref.wallFill.to_ceiling:
        applied.append("천장까지 이어지는 상부장·키큰장" + ("" if home.get("ceiling_ok") else " (천장 높이 확인 전이라 가설계)"))
    if ref.wallFill.continuous_front or ref.counter.continuous:
        applied.append("연속된 가구 전면 · 연속 상판 · 걸레받이")
    if ref.counter.corner_joined and lay in ("l", "u"):
        applied.append("코너에서 이어지는 상판")
    if ref.functionalZonePreferences.sink_at_window:
        excluded.append("창 앞 싱크: 싱크 자리는 작업 순서로 정해요 (창 위치는 아직 반영하지 않아요)" if home.get("windows")
                        else "창 앞 싱크: 이 집 주방 벽에는 창이 없어 창을 만들지 않았어요")
    if ref.cabinetRules.handle == "handleless":
        if (home.get("finish") or {}).get("handle", {}).get("id") == "push":
            applied.append("무손잡이 플랫 도어 (푸시 마감)")
        else:
            excluded.append("무손잡이: 적용 가능한 푸시 마감을 확인하지 못했어요")
    if ref.materialPreferences.upper_kind == "mirror":
        changed.append("미러 상부장: 거울 마감이 없어 가장 가까운 색으로 바꿨어요")
    fin = home.get("finish") or {}
    if fin:
        applied.append("색·재질: " + ", ".join(f"{ {'front': '도어', 'body': '몸통', 'top': '상판', 'handle': '손잡이'}[k] } {v['label']}" for k, v in fin.items()))
    if ref.materialPreferences.upper and ref.materialPreferences.lower and ref.materialPreferences.upper != ref.materialPreferences.lower:
        changed.append("상부·하부 다른 색: 지금은 설계안 전체 색 하나로 맞췄어요 (하부 색 기준)")
    if ref.materialPreferences.backsplash:
        excluded.append("백스플래시 색: 벽 타일 색은 아직 따로 바꾸지 않아요")
    if ref.materialPreferences.floor:
        excluded.append("바닥 재질: 바닥은 벽지·바닥 탭에서 따로 바꿔요")
    if ref.finishPreferences.indirect_light:
        excluded.append("간접조명: 조명은 아직 만들지 않아요")
    return {"applied": applied, "changed": changed, "excluded": excluded, "unknown": list(ref.unknownFields)}
