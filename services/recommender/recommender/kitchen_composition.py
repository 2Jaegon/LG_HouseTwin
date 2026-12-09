"""실제 수납 preset 구성 규칙. 사진은 디자인 방향이며 가전 설치 자료가 아니다.

빈 자동 모듈의 기능만 바꾼다. 가전/싱크/후드·손질대·내려놓기 공간의 치수와 위치는 유지한다.
선택 가전과 필수 작업대를 먼저 넣은 fill_wall가 팬트리 추가 가능 여부도 계산한다.
"""
from __future__ import annotations

import copy

from .cabinet import normalize
from .assembly import finishes
from .runs import preset_cfg

COMPOSITION_PROFILES = {
    "balanced": {"lower":"mixed","upper":"glass_mixed","pantry":"prefer"},
    "storage": {"lower":"drawers","upper":"closed","pantry":"prefer"},
    "display": {"lower":"mixed","upper":"glass_mixed","pantry":"off"},
}
PANTRY_KEY = "composition_pantry"
APPLIANCE_NICHE_KEY = "composition_appliance_niche"
DISPLAY_KEY = "composition_display_tall"
MIN_FEATURE_W_MM = 400  # 프로젝트 설계 기본값. 해당 preset의 시작 폭, 가전 설치 기준이 아님.
DESIGN_SOURCES = (
    ("IKEA 유리 상부장·닫힌 수납장 조합", "https://www.ikea.com/kr/ko/rooms/kitchen/gallery/high-gloss-white-kitchen-cabinets-with-lots-of-storage-pub92899050/"),
    ("IKEA 주방 서랍·선반 수납", "https://www.ikea.com/kr/ko/cat/shelves-drawers-24258/"),
    ("LX Z:IN 가구 구성과 가전·가구 앞선 정렬", "https://www.lxzin.com/styling/style-trend/detail/8866"),
    ("NKBA 기능별 작업 구역과 팬트리 디자인 방향", "https://nkba.org/press/nkba-2027-kitchen-trends-report-signals-shifts-in-kitchen-design/"),
)


def normalize_composition(value: dict | None) -> dict | None:
    """None은 legacy 유지. 명시한 구성만 적용하고 모르는 기능을 추측하지 않는다."""
    if value is None:
        return None
    choices = {"lower":{"mixed","drawers","doors"},"upper":{"closed","glass_mixed","niche_mixed","open","none"},
               "pantry":{"off","prefer"},"appliance_niche":{"off","prefer"},
               "display_tall":{"off","prefer"},"hood_style":{"hidden","chimney"}}
    if not isinstance(value,dict) or set(value)-set(choices)-{"reference_id"}:
        raise ValueError("지원하지 않는 주방 가구 구성 필드예요")
    out = copy.deepcopy(COMPOSITION_PROFILES["balanced"])
    for key,allowed in choices.items():
        if key not in value and key not in out:
            continue  # optional 신규 기능은 기존 세 profile의 저장 계약에 덧붙이지 않는다.
        v = value.get(key,out.get(key))
        if not isinstance(v,str) or v not in allowed:
            raise ValueError(f"지원하지 않는 주방 가구 구성: {key}")
        out[key] = v
    if "reference_id" in value:
        if not isinstance(value["reference_id"],str) or not value["reference_id"].strip():
            raise ValueError("레퍼런스 ID는 비어 있지 않은 문자열이어야 해요")
        out["reference_id"] = value["reference_id"]
    return out


def from_reference(ref) -> dict:
    """기존 검증된 ReferenceAnalysis/dict의 명시적인 기능 필드를 구성 계약으로 바꾼다."""
    if hasattr(ref,"model_dump"):
        ref = ref.model_dump()
    if ref is None:
        return copy.deepcopy(COMPOSITION_PROFILES["balanced"])
    rules = ref.get("cabinetRules") or {}
    out = copy.deepcopy(COMPOSITION_PROFILES["balanced"])
    out["upper"] = "closed"  # 사진에 없는 유리 진열장을 일반 balanced 기본값으로 만들지 않는다.
    details = ref.get("detailPreferences") or {}
    if rules.get("lower") in ("mixed","drawers","doors"):
        out["lower"] = rules["lower"]
    materials = ref.get("materialPreferences") or {}
    description = " ".join([ref.get("title") or "",*((ref.get("finishPreferences") or {}).get("notes") or [])]).replace(" ","")
    glass_description = any(term in description for term in ("유리상부","유리도어","유리진열장","유리장"))
    if rules.get("upper") == "none":
        out["upper"] = "none"
    elif details.get("upper_niche") is True:
        out["upper"] = "niche_mixed"
    elif rules.get("upper") == "open_shelf":
        out["upper"] = "open"
    elif materials.get("upper_kind") == "glass" or rules.get("door_style") == "glass":
        out["upper"] = "glass_mixed"
    elif materials.get("upper_kind") == "mirror":
        out["upper"] = "closed"  # 미러는 투명 유리 수납으로 치환하지 않는다.
    elif glass_description or rules.get("door_style") == "mixed":
        out["upper"] = "glass_mixed"
    elif materials.get("upper_kind") in ("wood","matte","gloss","stone"):
        out["upper"] = "closed"
    out["pantry"] = "prefer" if "pantry" in (ref.get("tallUnitPreferences") or {}).get("contents",[]) else "off"
    if "appliance_niche" in details:
        out["appliance_niche"] = "prefer" if details["appliance_niche"] is True else "off"
    if "display_tall" in details:
        out["display_tall"] = "prefer" if details["display_tall"] is True else "off"
    if details.get("hood_style") in ("hidden","chimney"):
        out["hood_style"] = details["hood_style"]
    if ref.get("referenceId"):
        out["reference_id"] = ref["referenceId"]
    return normalize_composition(out)


def pantry_request(context: dict) -> tuple[dict | None,str | None]:
    """추가할 비가전 키큰장 또는 생략 사유. 실제 폭/창/작업대 검사는 fill_wall를 재사용한다."""
    profile = normalize_composition(context.get("composition"))
    niche = profile is not None and profile.get("appliance_niche") == "prefer"
    display = profile is not None and profile.get("display_tall") == "prefer" and not niche
    if profile is None or (profile["pantry"] != "prefer" and not niche and not display):
        return None,None
    feature = "가전 니치" if niche else "프레임 유리 진열장" if display else "팬트리"
    tall = context.get("tall") or []
    if any(t.get("kind") in ("tall","pantry","glass_tall") and not t.get("sku") for t in tall):
        return (None,f"기존 키큰 수납장을 유지하기 위해 {feature}를 중복 추가하지 않았어요") if niche or display else (None,None)
    anchors = [t for t in tall if t.get("kind") in ("fridge","oven_tall")]
    if not anchors:
        return None,f"키큰장 블록이 없는 벽에는 {feature}를 추가하지 않았어요"
    preset = "tall_cafe" if niche else "display_tall" if display else "tall_pullout"
    cfg = normalize(preset_cfg(preset))
    ceiling = context.get("ceiling") or {}
    required_h = max(cfg["outer_mm"]["h"],*(t["h"] for t in anchors))
    if not ceiling.get("ok") or not ceiling.get("mm"):
        return None,f"천장 높이를 확인해야 추가 {feature}의 높이를 결정할 수 있어요"
    if ceiling["mm"] < required_h:
        return None,f"천장 높이 안에 키큰장과 추가 {feature}를 맞출 수 없어 생략했어요"
    return {"key":APPLIANCE_NICHE_KEY if niche else DISPLAY_KEY if display else PANTRY_KEY,"preset":preset,"kind":cfg["kind"],
            **{a:cfg["outer_mm"][a] for a in "whd"}},None


def compose(plan: dict, context: dict, *, pantry_reason: str | None = None) -> dict:
    """완성된 배치의 빈 자동 모듈만 실물 preset으로 변환한다. 치수/위치/필수 부재는 바꾸지 않는다."""
    out = copy.deepcopy(plan)
    profile = normalize_composition(context.get("composition"))
    if profile is None:
        return out
    applied,skipped = [],[]
    report = {"requested":profile,"applied":applied,"skipped":skipped,
              "sources":[{"reference_id":profile.get("reference_id"),"label":label,"url":url,"role":"design_reference"}
                         for label,url in DESIGN_SOURCES]}
    out["composition"] = report
    if not out.get("ok"):
        skipped.append({"feature":"composition","reason":"선택 가전과 필수 작업대를 먼저 모두 배치해야 가구 구성을 바꿀 수 있어요"})
        return out
    mods = out["modules"]
    protected = set(context.get("composition_preserve_keys") or [])
    def available(m):
        return (m.get("var") and not m.get("sku") and m["key"] not in protected
                and not any(m.get(k) for k in ("locked","preserve","existing")))
    def use(m,preset,feature,reason):
        if m["preset"] == preset:
            return
        m["preset"],m["kind"] = preset,preset_cfg(preset)["kind"]
        applied.append({"feature":feature,"key":m["key"],"preset":preset,"reason":reason})
    if profile["upper"] == "none":
        removed = [m for m in mods if m["role"]=="upper" and m["kind"] in ("wall","glass_wall") and available(m)]
        remove_keys = {m["key"] for m in removed}
        mods = [m for m in mods if m["key"] not in remove_keys]
        out["modules"],out["finishes"] = mods,finishes(mods)
        if out.get("fill_rate") and out.get("span"):
            a,b = out["span"]
            wall = sum(max(0,min(b,m["s0"]+m["w"])-max(a,m["s0"])) for m in mods if m["tier"]=="wall")
            out["fill_rate"]["wall"] = round(min(1,wall/(b-a)),4) if b>a else 0.
        applied += [{"feature":"upper_none","key":m["key"],"preset":m["preset"],"action":"removed",
                     "reason":"레퍼런스의 상부장 없음에 맞춰 빈 자동 상부장만 생략했어요"} for m in removed]
        if any(m["role"]=="upper" for m in mods):
            skipped.append({"feature":"upper_none","reason":"기존·잠긴 상부장과 선택한 필수 모듈은 레퍼런스와 달라도 유지했어요"})
    lower = [m for m in mods if m["role"]=="storage" and m["kind"]=="base" and available(m)
             and m.get("preset") in ("base_door","base_drawer2","base_drawer3")]
    wide = [m for m in lower if m["w"] >= MIN_FEATURE_W_MM]
    if profile["lower"] == "drawers":
        for m in wide:
            use(m,"base_drawer3" if m["w"]>=600 else "base_drawer2","drawers","빈 하부 수납을 조리도구용 서랍으로 구성했어요")
    elif profile["lower"] == "mixed" and wide:
        use(max(wide,key=lambda m:(m["w"],-m["s0"])),"base_drawer2","drawers","여닫이 수납과 작은 조리도구용 서랍을 함께 뒀어요")
    elif profile["lower"] == "doors":
        for m in lower:
            use(m,"base_door","doors","레퍼런스의 여닫이 수납 구성을 유지했어요")
    if profile["lower"] in ("drawers","mixed") and not wide:
        skipped.append({"feature":"drawers","reason":"필수 작업대와 가전을 유지하면 400 mm 이상 빈 서랍 모듈이 없어 추가 서랍을 생략했어요"})
    uppers = [m for m in mods if m["role"]=="upper"]
    core = [m for m in mods if m["role"] in ("sink","dishwasher","cooktop")]
    free = [m for m in uppers if m["kind"]=="wall" and m["preset"]=="wall_door" and available(m) and m["w"]>=MIN_FEATURE_W_MM
            and not any(min(m["s0"]+m["w"],b["s0"]+b["w"])-max(m["s0"],b["s0"])>.5 for b in core)]
    if profile["upper"] == "glass_mixed":
        glass = sum(m["kind"]=="glass_wall" for m in uppers)
        count = max(0,min(max(1,len(uppers)//3),len(uppers)-1)-glass)
        def away(m):
            middle = m["s0"]+m["w"]/2
            return min((abs(middle-b["s0"]-b["w"]/2) for b in core),default=0)
        for m in sorted(free,key=lambda m:(-away(m),m["s0"]))[:count]:
            use(m,"wall_glass","glass","싱크·가전·후드 위를 피한 유리 진열장과 닫힌 상부장을 섞었어요")
        if not glass and not any(m["kind"]=="glass_wall" for m in uppers):
            skipped.append({"feature":"glass","reason":"필수 설비 위를 비우고 닫힌 수납도 남길 빈 상부장이 부족해 유리장을 생략했어요"})
    elif profile["upper"] == "niche_mixed":
        candidates = [m for m in free if m["h"]>=400 and m["d"]>=250]
        for m in sorted(candidates,key=lambda m:(-m["w"],m["s0"]))[:max(1,len(uppers)//3)]:
            use(m,"wall_niche","upper_niche","닫힌 상부 수납 아래에 짧은 오픈 칸과 얇은 세로 구획을 구성했어요")
        if not candidates:
            skipped.append({"feature":"upper_niche","reason":"창·후드·설비·기존 장을 보호하고 닫힌 수납과 열린 칸을 함께 둘 높이·폭·깊이가 부족해 하단 니치를 생략했어요"})
    elif profile["upper"] == "open":
        for m in free:
            use(m,"wall_open","open_shelf","필수 설비 위를 피한 빈 상부 모듈을 오픈 선반으로 구성했어요")
        if not free:
            skipped.append({"feature":"open_shelf","reason":"창·후드·설비 위를 피한 빈 상부 모듈이 없어 오픈 선반을 생략했어요"})
    for m in mods:
        if m["key"]==PANTRY_KEY:
            applied.append({"feature":"pantry","key":m["key"],"preset":m["preset"],"reason":"선택 가전과 필수 작업대를 모두 유지할 수 있는 여유에 인출형 팬트리를 추가했어요"})
        elif m["key"]==APPLIANCE_NICHE_KEY:
            applied.append({"feature":"appliance_niche","key":m["key"],"preset":m["preset"],
                            "reason":"키큰장 옆 여유에 빈 소형가전 니치를 구성했어요. 실제 제품을 자동 추가하지 않았어요",
                            "installation_verified":False,"requires":["product_model","dimensions","power","heat","ventilation"]})
            out.setdefault("issues",[]).append({"code":"appliance_niche_unverified","level":"check",
                    "label":"빈 가전 니치는 실제 제품 모델·치수·전원·발열·통풍·정비 공간을 확인해야 해요. 설치 조건이 충족된 가전장이 아니에요"})
            if profile["pantry"]=="prefer":
                skipped.append({"feature":"pantry","reason":"필수 작업대를 지키며 추가할 키큰장 한 칸은 요청한 가전 니치로 구성해 별도 팬트리를 생략했어요"})
        elif m["key"]==DISPLAY_KEY:
            applied.append({"feature":"display_tall","key":m["key"],"preset":m["preset"],"installation_verified":False,
                            "reason":"냉장고·키큰장 옆 여유에 긴 유리문과 얇은 검정 프레임·선반·내부 조명 시안이 있는 키큰 진열장을 구성했어요"})
            out.setdefault("issues",[]).append({"code":"display_lighting_unverified","level":"check",
                    "label":"유리 진열장 내부 조명은 제안이에요. 전원·발열·배선·고정·선반 하중을 확인해야 해요"})
            if profile["pantry"]=="prefer":
                skipped.append({"feature":"pantry","reason":"필수 작업대를 지키며 추가할 키큰장 한 칸을 유리 진열장으로 사용해 별도 팬트리를 생략했어요"})
    if profile.get("hood_style"):
        hood = [m for m in mods if m["role"]=="hood" and m["key"] not in protected and not any(m.get(k) for k in ("locked","preserve","existing"))]
        for m in hood:
            preset="hood_chimney" if profile["hood_style"]=="chimney" else "bay_hood"
            use(m,preset,"hood_style","사진의 후드 형태를 표현했어요. 실제 호환 후드 모델·덕트·전원은 별도 검증해야 해요")
        if hood:
            out.setdefault("issues",[]).append({"code":"hood_model_unverified","level":"check",
                    "label":"후드 도형은 설치된 제품이 아니에요. 선택 LG 인덕션과 호환 모델·설치 높이·배기·전원·고정 조건을 확인해야 해요"})
        else:
            skipped.append({"feature":"hood_style","reason":"선택 조리기기 위의 실제 후드 자리가 없거나 보호된 기존 후드여서 새 후드 도형을 추가하지 않았어요"})
    if profile.get("display_tall")=="prefer" and profile.get("appliance_niche")=="prefer":
        skipped.append({"feature":"display_tall","reason":"가전 니치가 추가 키큰장 한 칸을 사용해 유리 진열장은 생략했어요"})
    if pantry_reason:
        feature="appliance_niche" if profile.get("appliance_niche")=="prefer" else "display_tall" if profile.get("display_tall")=="prefer" else "pantry"
        skipped.append({"feature":feature,"reason":pantry_reason.replace("팬트리","유리 진열장") if feature=="display_tall" else pantry_reason})
    out["issues"] = [*out.get("issues",[]),*({"code":"composition_skipped","level":"info","label":s["reason"]} for s in skipped)]
    return out
