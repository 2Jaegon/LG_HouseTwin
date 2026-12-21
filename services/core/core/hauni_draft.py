"""하우니와 설계하기: 설계 모드에서 한 말 → 설계 초안 조건(patch) + 다음에 물을 것 하나.

왼쪽 설계 패널과 채팅이 같은 초안 하나를 고친다. 여기서는 말을 조건으로만 바꾼다.
모델 찾기·배치·충돌·설치 판정·가격·할인은 기존 코드(배치안 엔진·카탈로그)가 한다.
묻는 순서: 공간 → 가전 → 공사 범위 → 수납·동선 → 색·마감. 이미 아는 것과 '나중에'로 넘긴 것은 묻지 않는다.
설비(전기·급배수)를 옮긴다고 가정하지 않는다. 고객이 '변경 검토'를 말해야 그렇게 적는다.
이 파일은 규칙만 쓴다. 같은 말은 늘 같은 결과다. 말을 LLM으로 읽을 때는 core/ai_design.py가 같은 patch를 만들어 reader로 넘긴다
(읽기만 LLM이 하고, 묻는 순서·메시지는 여기 코드가 만든다).
"""
from __future__ import annotations

import re

from recommender.styles import style_words

from .ai_products import CATEGORY_WORDS, CATEGORY_KO, categories_named
from .appliance_needs import conversation_intent, exact_models_in_text, model_quantities, merge_needs, read_needs
from .catalog_query import category_metadata, model_matches_in_text
from .hauni_intent import SKU, _budget

CAT_KO = CATEGORY_KO
SCOPE_KO = {"kitchen": "주방 전체", "wall": "벽 한 면"}
CONSTRUCTION_KO = {"keep": "기존 설비 그대로", "furniture": "가구 변경만", "utilities": "전기·급배수 변경 검토"}
PRIORITY_KO = {"storage": "수납", "flow": "동선"}

WALL = re.compile(r"(벽\s*(한|하나|1)\s*(면|쪽|개)?|한\s*(쪽|면)\s*벽|이\s*벽|그\s*벽|벽\s*만|한쪽\s*벽)")
SPECIFIC_WALL = re.compile(
    r"(?<![가-힣])(?:이|그|저|왼쪽|오른쪽|좌측|우측|위쪽|아래쪽|정면|맞은편|반대편|창가(?:\s*쪽)?|창문\s*쪽|입구\s*쪽)\s*벽"
    r"|\d{1,3}\s*번\s*벽|벽\s*\d{1,3}(?:\s*번|(?=$|[^\w]|[에는의을를과도]))"
    r"|기준\s*벽(?:을|은)?\s*(?:선택|변경|바꾸|바꿔|골라)"
)
WALL_PICK_GUIDANCE = "선택한 영역에 닿은 실제 벽을 도면에서 골라 주세요."
KITCHEN = re.compile(r"(주방|부엌|키친)\s*(전체|전부|다|모두|통째)|전체\s*(주방|부엌)")
UTILITIES = re.compile(r"(전기|급배수|배관|수도|콘센트|배수).{0,12}(옮|이동|변경|바꾸|바꿔|검토|공사)")
NO_WORK = re.compile(r"싫|안\s*(하|할|해|옮|바꾸|바꿀)|않|없이|말고|못\s*(하|해)")  # 설비 말 바로 뒤의 '하기 싫다·안 한다' → 그대로 쓴다
KEEP = re.compile(r"(기존\s*)?(설비|배관|급배수|수도|전기)\S*\s*(는|은)?\s*(그대로|유지)|공사\s*없이|그대로\s*쓸")
FURNITURE = re.compile(r"가구\s*(변경|교체)?\s*만|장\s*만\s*(바꾸|바꿔|교체)")
LATER = re.compile(r"나중에|건너뛰|넘어가|상관\s*없|아무거나|모르겠|몰라|패스|확인\s*필요")
PREVIEW = re.compile(r"미리\s*보기|배치안|보여\s*줘|보여줘|만들어\s*봐")
LAYOUT_REQUEST = re.compile(r"배치안|설계안|배치\s*(?:미리|해|바꾸|바꿔|변경|새로)|(?:새|다시)\s*(?:배치|설계)")
APPLIANCE_MOVE = re.compile(r"(?:위치|자리)(?:도|를|은|는)?\s*(?:바꾸|바꿔|변경|옮)|(?:[을를도]\s*)?옮겨")
APPLIANCE_KEEP = re.compile(r"(?:위치|자리)(?:도|에|는|를)?\s*(?:유지|그대로)|지금\s*자리|(?:가전|냉장고)[^,.!?]{0,12}(?:유지|그대로)")


def _move_categories(text):
    clauses = re.split(r"[,!.?\n]|(?<=바꾸고)\s+|(?<=옮기고)\s+", text or "")
    return list(dict.fromkeys(cat for clause in clauses
                              if APPLIANCE_MOVE.search(clause) and not NO_WORK.search(clause)
                              for cat in categories_named(clause)))
RECOMMEND = re.compile(r"추천")
RESET = re.compile(r"처음부터|초기화|새로\s*설계|다시\s*설계")
MANUAL = re.compile(r"직접\s*(고를|골라|고르)")
DESIGN_MODE = re.compile(r"(빌트인|주방|부엌|키친)[^.?!\n]{0,12}설계|하우니(와|랑)\s*설계|설계\s*모드")

QUESTIONS = {
    "scope": ("어디를 설계할까요? 주방 전체와 벽 한 면 중에 골라 주세요.",
              [("주방 전체", "주방 전체 설계해 줘"), ("벽 한 면", "벽 한 면만 설계해 줘")]),
    "appliances": ("넣을 가전을 정해 볼까요? 우리 집에 맞게 추천받거나 직접 고를 수 있어요.",
                   [("우리 집에 맞는 가전 추천", "우리 집에 맞는 가전 추천해 줘"), ("내가 직접 고를게요", "직접 고를게요")]),
    "construction": ("공사는 어디까지 생각하세요?",
                     [("기존 설비 그대로", "기존 설비 그대로 쓸게요"), ("가구 변경만", "가구 변경만 할게요"),
                      ("전기·급배수 변경 검토", "전기·급배수 변경도 검토해 줘")]),
    "priority": ("수납과 동선 중 어느 쪽이 더 중요해요?",
                 [("수납", "수납이 더 중요해요"), ("동선", "동선이 더 중요해요"), ("나중에", "나중에 확인할게요")]),
    "finish": ("색·마감은 어떻게 할까요?",
               [("화이트", "화이트 톤으로 해 줘"), ("우드", "우드 톤으로 해 줘"), ("나중에 확인", "나중에 확인할게요")]),
}
ORDER = ("scope", "appliances", "construction", "priority", "finish")


def wants_design_mode(text: str) -> bool:
    """일반 하우니에서 빌트인 설계 모드를 여는 말 ('빌트인 주방 설계해줘')."""
    return bool(DESIGN_MODE.search(text or ""))


def _first(t: str, pats: dict[str, re.Pattern]) -> str | None:
    hits = [(m.start(), k) for k, p in pats.items() for m in [p.search(t)] if m]
    return min(hits)[1] if hits else None


def _requested_layout_priority(text: str) -> str | None:
    emphasis = r"우선|먼저|중요|넓게|여유|편하게|넉넉하게|넉넉히|충분히|확보"
    return _first(text, {
        "storage": re.compile(r"수납(?:장|공간)?\s*(?:을|은|이|는)?\s*(?:제일\s*)?(?:" + emphasis + ")"),
        "flow": re.compile(r"(?:동선|움직임|작업\s*공간|통로)\s*(?:을|를|은|이|가|는)?\s*(?:제일\s*)?(?:" + emphasis + ")"),
    })


def read_patch(text: str) -> dict:
    """한 말에서 읽은 조건. 말하지 않은 것은 넣지 않는다."""
    t = (text or "").strip()
    patch: dict = {}
    scope = _first(t, {"wall": WALL, "kitchen": KITCHEN})
    if scope:
        patch["scope"] = scope
    cats = read_needs(t)["buy"]
    if cats:
        patch["categories"] = cats
    skus = SKU.findall(t.upper())
    if skus:
        patch["skus"] = skus
    util = UTILITIES.search(t)
    construction = (("keep" if NO_WORK.search(t[util.end():util.end() + 14]) else "utilities") if util
                    else _first(t, {"keep": KEEP, "furniture": FURNITURE}))
    if construction:
        patch["construction"] = construction
    priority = _first(t, {"storage": re.compile(r"수납"), "flow": re.compile(r"동선|움직임|작업\s*공간")})
    if priority:
        patch["priority"] = priority
    finish = style_words(re.sub(r"([가-힣]{2,})풍", r"\1", t))
    preserve = []
    for key, word in (("countertop", "상판"), ("wall", "벽지|벽 마감"), ("floor", "바닥"), ("cabinet", "가구장|장 색")):
        if re.search(r"(?:" + word + r")(?:은|는|을|를)?\s*(?:그대로|유지|안\s*바꾸|바꾸지)", t):
            preserve.append(key)
            finish = [w for w in finish if not re.search(re.escape(w) + r"(?:색|톤)?\s*(?:" + word + r")(?:은|는|을|를)?\s*(?:그대로|유지|안\s*바꾸|바꾸지)", t)]
    if preserve:
        patch["preserve_finishes"] = preserve
    if finish:
        patch["finish"] = finish
    budget = _budget(t)
    if budget:
        patch["budget_krw"] = budget
    for key, pat in (("preview", PREVIEW), ("recommend", RECOMMEND), ("reset", RESET), ("manual", MANUAL)):
        if pat.search(t):
            patch[key] = True
    return patch


def _known(d: dict, key: str) -> bool:
    if key in (d.get("skipped") or []):
        return True
    if key == "appliances":
        return bool(d.get("skus")) or (d.get("existing") or 0) > 0
    return bool(d.get(key))


def next_question(draft: dict) -> dict | None:
    """아직 모르는 것 중 맨 앞 하나. 다 알면 None (미리보기를 권한다)."""
    for key in ORDER:
        if not _known(draft, key):
            q, choices = QUESTIONS[key]
            return {"key": key, "question": q, "choices": [{"label": a, "say": b} for a, b in choices]}
    return None


def _said(patch: dict) -> str:
    parts = []
    if patch.get("scope"):
        parts.append(f"{SCOPE_KO[patch['scope']]}{'으로' if patch['scope'] == 'wall' else '로'} 정했어요")
    if patch.get("categories"):
        parts.append(f"{'·'.join(CAT_KO.get(c, c) for c in patch['categories'])} 후보를 왼쪽에 올렸어요")
    if patch.get("skus"):
        parts.append(f"{', '.join(patch['skus'])} 모델을 설계에 담았어요")
    if patch.get("construction"):
        parts.append(f"공사 범위는 '{CONSTRUCTION_KO[patch['construction']]}'로 적었어요")
    if patch.get("priority"):
        parts.append(f"{PRIORITY_KO[patch['priority']]}을 먼저 볼게요")
    if patch.get("finish"):
        parts.append(f"마감은 {'·'.join(patch['finish'])} 쪽으로 적었어요")
    if patch.get("budget_krw"):
        parts.append(f"예산 {patch['budget_krw'] // 10_000:,}만 원을 기억할게요")
    if patch.get("skipped"):
        parts.append("그건 나중에 확인할게요")
    return ". ".join(parts) + ("." if parts else "")


def guided_question(draft: dict) -> str | None:
    if not draft.get("guide_survey") or draft.get("zone_purpose") != "kitchen":
        return None
    needs = draft.get("needs") or {}
    if not draft.get("people_count"):
        return "people"
    if not needs.get("wanted"):
        return "products"
    if not any((draft.get("guide_budget_done"), needs.get("budget_krw"), needs.get("caps"), needs.get("unit_caps"))):
        return "budget"
    return draft.get("guide_fit") if not draft.get("guide_fit_done") else None


def read_design_turn(text: str, draft: dict | None = None, reader=None, *, products=()) -> dict:
    """draft: 지금 초안 요약 {scope, skus, existing(쓰기로 고른 기존 가전 수), categories, construction, priority, finish,
    skipped, asked(바로 전에 물은 것)}. 돌려줌: {patch, ask, message}. 집은 바꾸지 않는다.
    reader(text, asked) → patch: 말을 읽는 방법 (없으면 규칙 read_patch). patch의 later는 '방금 질문은 나중에'라는 뜻이다."""
    d = dict(draft or {})
    if d.get("area_first") and d.get("guided_kitchen") and d.get("furniture_review_started") and d.get("asked") == "construction":
        return read_area_turn(text, d, reader, products=products)
    said = read_needs(text, products)
    intent = conversation_intent(text, said)
    # 실제 보여준 후보 순서와 이력만 지시어의 근거로 쓴다. 없으면 임의 모델을 고르지 않는다.
    reference = resolve_product_reference(text, d, products)
    if reference.get("ambiguous"):
        return {"patch": {}, "intent": "lookup", "ask": None, "message": reference["message"], "reference_candidates": reference["skus"]}
    if reference.get("sku"):
        said["query"] = reference["sku"]
        if intent != "select":
            intent = "lookup"
    is_catalog = bool(said["buy"] or said["drop"] or said.get("query") or said.get("sort") or
                      said.get("budget_krw") or said.get("caps") or said.get("clear_budget"))
    step = guided_question(d)
    text_value = text or ""
    if step == "budget" and not said.get("budget_krw"):
        amount = re.fullmatch(r"\s*[1-9][0-9]*(?:,[0-9]+)*\s*", text_value)
        if amount and (won := int(amount[0].replace(",", ""))) <= 1_000_000_000:
            said.update(budget_krw=won, budget_scope="total")
    if d.get("guide_survey") and said.get("budget_krw") and not said.get("budget_scope"):
        said["budget_scope"] = "total"
    wants_cutout = re.search(r"기존\s*상판|타공", text_value) and "cooktop" in categories_named(text_value)
    wants_cabinet = re.search(r"기존\s*장|장\s*안쪽", text_value) and "refrigerator" in categories_named(text_value)
    new_fit = "cutout" if wants_cutout else "cabinet" if wants_cabinet else None
    if step or (d.get("guide_survey") and new_fit and d.get("zone_purpose") == "kitchen"):
        need_fit = new_fit or d.get("guide_fit")
        unknown = bool(re.search(r"미정|아직\s*몰라|정하지\s*않|실측\s*필요", text_value))
        measured = bool(said.get("dimensions"))
        if need_fit and not measured:
            parts = re.search(r"(\d{2,4})\s*(?:mm\s*)?[×xX*]\s*(\d{2,4})(?:\s*(?:mm\s*)?[×xX*]\s*(\d{2,4}))?", text_value)
            if parts and (need_fit == "cutout" or parts[3]):
                axes = ("w", "d") if need_fit == "cutout" else ("w", "h", "d")
                cat = "cooktop" if need_fit == "cutout" else "refrigerator"
                kind = "cutout" if need_fit == "cutout" else "space"
                said["dimensions"] = {cat: [{"kind": kind, "axis": axis, "max_mm": int(parts[i])}
                                            for i, axis in enumerate(axes, 1)]}
                measured = True
        if step == "people" and not said.get("people_count") and re.fullmatch(r"(?:[1-9]|1[0-2])", text_value.strip()):
            said["people_count"] = int(text_value.strip())
        if (said.get("people_count") or said["buy"] or said.get("owned") or said.get("budget_krw")
                or said.get("caps") or said.get("unit_caps") or new_fit or measured or unknown):
            if said.get("budget_krw") and not said.get("budget_scope"):
                said["budget_scope"] = "total"
            needs = merge_needs(d.get("needs"), said)
            patch = {"needs": needs, "categories": needs["wanted"]}
            if said.get("people_count"):
                patch["people_count"] = said["people_count"]
            if need_fit:
                patch["guide_fit"] = need_fit
                if measured or unknown and (step in ("cabinet", "cutout") or "실측" in text_value):
                    patch["guide_fit_done"] = True
                elif new_fit and new_fit != d.get("guide_fit"):
                    patch["guide_fit_done"] = False
            if step == "budget" and (unknown or said.get("budget_krw") or said.get("caps") or said.get("unit_caps")):
                patch["guide_budget_done"] = True
            if d.get("area_first") and d.get("zone_purpose") == "kitchen" and SPECIFIC_WALL.search(text_value):
                patch["needs_wall"] = True
            message = "가전 추천 조건에 반영했어요."
            if patch.get("needs_wall"):
                message += " " + WALL_PICK_GUIDANCE
            return {"patch": patch, "ask": None, "message": message}
    if d.get("area_first") and _move_categories(text):
        return read_area_turn(text, d, reader, products=products)
    if is_catalog and intent in ("lookup", "compare", "hypothetical"):
        candidate = merge_needs(d.get("needs"), {**said, "replace": bool(said["buy"]) if intent == "lookup" else said.get("replace", False)})
        if said.get("query"):
            # 정확 모델 조회는 현재 찾는 품목/예산 때문에 숨기지 않는다.
            candidate = merge_needs({}, said)  # 이전 초안 제한은 제외하되 이번 발화의 명시 조건은 모두 보존
        if said.get("budget_krw") and intent == "hypothetical":
            candidate["budget_scope"] = said.get("budget_scope") or (d.get("needs") or {}).get("budget_scope")
        current = next((z for z in d.get("zones") or [] if z["zone_id"] == d.get("zone_id")), None)
        lead = "현재 설계는 유지하고 비교할 후보를 볼게요." if intent != "lookup" else "요청한 제품을 왼쪽에서 살펴보세요."
        return {"patch": {}, "intent": intent, "candidate_needs": candidate, "candidate_people_count": said.get("people_count"),
                "ask": {"key": "appliance_selection", "question": f"{area_label(current)}에 놓을 가전을 골라보세요." if current else "가전을 골라보세요.",
                    "choices": [{"label": "추천 목록 보기", "action": "appliances", "mode": "recommend"}]},
                "message": lead}
    if d.get("area_first"):
        out = read_area_turn(text, d, reader, products=products)
    else:
        out = _read_legacy_turn(text, d, reader)
        if is_catalog:
            out["patch"]["needs"] = merge_needs(d.get("needs"), said)
            out["patch"]["categories"] = out["patch"]["needs"]["wanted"]
    if is_catalog:
        out["intent"] = intent
        if not re.search(r"배치안|배치\s*미리|설계안|주방\s*미리|배치해|배치\s*해", text or ""):
            out["patch"].pop("preview", None)
    if intent != "select":
        out["patch"].pop("skus", None)
    elif said.get("query"):
        exact = exact_models_in_text(text, products) if products else []
        models = exact or (model_matches_in_text(said["query"], products) if products else [])
        if len(models) > 1 and not exact:
            return {"patch": {}, "intent": "lookup", "ask": None, "reference_candidates": [p.sku for p in models],
                    "message": "같은 모델코드에 색상·사양이 다른 제품이 있어요. 추가할 모델번호를 하나 골라 주세요."}
        out["patch"]["skus"] = [p.sku for p in models] if products else [said["query"]]
        quantities = model_quantities(text, models)
        if quantities:
            if re.search(r"대\s*(?:를)?\s*더|추가로", text):
                quantities = {sku: count + (d.get("skus") or []).count(sku) for sku, count in quantities.items()}
            out["patch"]["sku_quantities"] = quantities
    return out


def resolve_product_reference(text, draft, products=()):
    """지시어는 실제 노출 순서/조회 이력만 참조한다. 여러 후보면 확인 질문을 반환한다."""
    t = text or ""
    ordinal = re.search(r"(첫|한|두|세|네|다섯|\d+)\s*번째", t)
    earlier = bool(re.search(r"아까|이전(?:에)?\s*(?:본|봤)|전에\s*본", t))
    if not (ordinal or earlier):
        return {}
    ids = draft.get("viewed_skus" if earlier else "displayed_skus") or []
    ids = list(dict.fromkeys(ids))
    lookup = {p.sku: p for p in products}
    if earlier:
        color = read_needs(t).get("prefs", {}).get("color")
        if color:
            ids = [sku for sku in ids if sku in lookup and color in " ".join([lookup[sku].name, *[str(v) for v in lookup[sku].options.values()], *[x.color or "" for x in lookup[sku].cmf_options]])]
    elif ordinal:
        n = {"첫": 1, "한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5}.get(ordinal[1], int(ordinal[1]) if ordinal[1].isdigit() else 0)
        ids = ids[n - 1:n] if n else []
    if len(ids) == 1 and (not products or ids[0] in lookup):
        return {"sku": ids[0]}
    return {"ambiguous": True, "skus": ids, "message": "말씀하신 후보를 하나로 정할 수 없어요. 모델번호나 색상을 골라 주세요."}


def _read_legacy_turn(text: str, draft: dict | None = None, reader=None) -> dict:

    d = dict(draft or {})
    asked = d.get("asked")
    patch = dict(reader(text, asked)) if reader else read_patch(text)
    later = patch.pop("later", False)
    if asked in QUESTIONS and (later or LATER.search(text or "")) and asked not in patch:
        patch["skipped"] = [asked]
    if patch.get("reset"):
        merged = {}
    else:
        merged = {**d, **{k: v for k, v in patch.items() if k not in ("skipped", "categories", "skus")}}
        merged["skus"] = [*(d.get("skus") or []), *(patch.get("skus") or [])]
        merged["skipped"] = [*(d.get("skipped") or []), *(patch.get("skipped") or [])]
    ask = next_question(merged)
    said = "설계 초안을 처음부터 다시 시작할게요." if patch.get("reset") else _said(patch)
    if patch.get("preview"):
        tail = ("미리보기를 만들려면 먼저 정할 것이 있어요." if ask and ask["key"] in ("scope", "appliances")
                else "왼쪽에서 미리보기를 만들게요. 집은 '이 안 적용'을 눌러야 바뀌어요.")
        said = f"{said} {tail}".strip()
    done = "필요한 건 다 들었어요. 왼쪽에서 '미리보기 만들기'를 누르거나 '미리보기 만들어 줘'라고 말해 주세요."
    question = ask["question"] if ask else ("" if patch.get("preview") else done)
    message = " ".join(x for x in (said, question) if x)
    return {"patch": patch, "ask": ask, "message": message or "알겠어요."}


# 영역 흐름의 버튼. 뜻이 정해진 문구라 LLM에 보내지 않는다.
AREA_CHOICES = {
    "appliances": [("기존 가전 유지", "기존 가전을 유지할게요"), ("새 가전 추가", "새 가전을 추천해 줘"),
                   ("가전 없이 가구·마감만", "가전 없이 가구와 마감만 바꿀게요")],
    "living": [("TV장", "TV장을 추가할게요"), ("소파", "소파를 보고 싶어요"), ("수납", "수납을 보고 싶어요"), ("조명·마감", "조명과 마감을 바꿀게요")],
    "bedroom": [("침대", "침대를 보고 싶어요"), ("책상", "책상을 보고 싶어요"), ("옷장·수납", "옷장과 수납을 보고 싶어요"), ("마감", "마감을 바꿀게요")],
    "other": [("가구·수납", "가구와 수납을 직접 고를게요"), ("조명", "조명을 직접 고를게요"), ("마감", "마감을 바꿀게요")],
}
_AREA_SAYS = {say for opts in AREA_CHOICES.values() for _, say in opts} | {say for _, opts in QUESTIONS.values() for _, say in opts}
_AREA_ZONE_SAY = re.compile(r"영역 \S+를 꾸밀게요")


def area_label(zone: dict) -> str:
    name, purpose = (zone.get("name") or "").strip(), zone.get("purpose")
    labels = {"kitchen": "주방", "living": "거실", "bedroom": "방", "room": "방", "study": "서재",
              "utility": "다용도실", "balcony": "발코니", "bathroom": "욕실", "entrance": "현관"}
    return name if name and name != purpose else labels.get(purpose, "영역")


def requested_appliance_categories(text: str, products=()) -> list[str]:
    return read_needs(text, products)["buy"]


def read_area_turn(text: str, draft: dict, reader=None, *, products=()) -> dict:
    """등록된 영역을 한 곳만 고르는 설계 대화. 목록은 서비스가 검증해 준다."""
    t = (text or "").strip()
    zones = draft.get("zones") or []
    def area_kind(z):
        raw = z.get("purpose")
        return raw if raw in ("kitchen", "living") else "bedroom" if raw in ("bedroom", "room", "study") else "other"
    aliases = {"kitchen": r"주방|부엌|키친", "living": r"거실", "bedroom": r"침실|안방|아이\s*방|(?<!주)방(?!향|법|식)"}
    appliance_words = read_needs(t, products)
    product_context = bool(appliance_words["buy"] or appliance_words.get("query"))
    # '주방을 편집하며 거실 TV 조회'는 설계 영역 전환 명령이 아니다.
    region_change = bool(re.search(r"(?:영역|공간).*(?:바꾸|변경|선택|꾸밀)|(?:주방|거실|방)(?:을|를|으로|로)\s*(?:꾸미|꾸며|설계|바꾸|변경)", t))
    named_kinds = {k for k, pat in aliases.items() if re.search(pat, t)}
    if draft.get("zone_id") and product_context and not region_change:
        named_kinds = set()
    by_id = [z for z in zones if re.search(r"(?<![\w-])" + re.escape(z["zone_id"]) + r"(?=$|[^\w-]|[을를이가은는](?:\s|$))", t)]
    by_name = [z for z in zones if z.get("name") and (bool(re.search(r"(?<!주)방(?!향|법|식|금|문|송|전)", t)) if z["name"] == "방" else z["name"] in t)]
    matched = by_id or ([] if draft.get("zone_id") and product_context and not region_change else by_name) or [z for z in zones if area_kind(z) in named_kinds]
    # A phrase naming two spaces never silently chooses one of them.
    ambiguous = len(matched) > 1 or len(named_kinds) > 1
    explicit = len(matched) == 1 and not ambiguous
    selected_id = matched[0]["zone_id"] if explicit else draft.get("zone_id") if not ambiguous and not matched else None
    selected = next((z for z in zones if z["zone_id"] == selected_id), None)
    three_d_only = draft.get("zone_picker_3d")
    if three_d_only and (not selected or selected_id != draft.get("zone_id")):
        message = ("3D 화면에서 꾸밀 영역을 눌러 주세요." if zones else
                   "왼쪽 영역 수정에서 꾸밀 공간을 먼저 표시해 주세요.")
        patch = {"reset": True} if RESET.search(t) else {}
        return {"patch": patch, "ask": {"key": "zone", "question": message, "choices": []}, "message": message}
    typed = reader and t and t not in _AREA_SAYS and not _AREA_ZONE_SAY.fullmatch(t)
    patch = dict(reader(t, draft.get("asked"))) if typed else read_patch(t)  # 말 읽기: LLM(core/ai_design.py) 또는 규칙
    patch.pop("scope", None)
    if patch.pop("later", None) and draft.get("asked") in ("priority", "finish", "interests"):
        patch["skipped"] = [draft["asked"]]
    if patch.get("reset"):
        selected = None
    if not selected:
        if ambiguous or draft.get("zone_id"):
            patch["zone_id"] = None
        ask = {"key": "zone", "question": "어느 공간을 꾸밀까요?", "choices": [
            {"label": f"{area_label(z)} · {z['zone_id']}", "say": f"영역 {z['zone_id']}를 꾸밀게요", "zone_id": z["zone_id"]} for z in zones]}
        msg = "영역 표시하기에서 꾸밀 공간을 먼저 표시해 주세요." if not zones else "도면에서 꾸밀 영역 한 곳을 선택해 주세요."
        return {"patch": patch, "ask": ask, "message": f"어느 공간을 꾸밀까요? {msg}", "ambiguous": ambiguous}
    purpose = area_kind(selected)
    needs_wall = purpose == "kitchen" and bool(SPECIFIC_WALL.search(t))
    if needs_wall:
        patch["needs_wall"] = True
    if explicit and not three_d_only:
        patch.update(zone_id=selected["zone_id"], zone_name=area_label(selected), zone_purpose=selected.get("purpose"))
        if purpose == "kitchen":
            patch["scope"] = "kitchen"
    guided_layout = purpose == "kitchen" and draft.get("guided_kitchen") and draft.get("scope") != "wall"
    if guided_layout:
        patch.pop("priority", None)
        patch.pop("dining_seats", None)
        if priority := _requested_layout_priority(t):
            patch["priority"] = priority
    if purpose == "kitchen":
        seats = None if guided_layout else re.search(r"([1-6])\s*(?:인용?|석|명)\s*(?:이|이서)?\s*(?:식사|식탁|좌석)", t)
        if seats:
            patch["dining_seats"] = int(seats[1])
        rule = read_patch(t)
        if guided_layout and draft.get("furniture_review_started") and draft.get("asked") == "construction":
            construction = rule.get("construction") or patch.get("construction")
            if construction not in CONSTRUCTION_KO:
                question, choices = QUESTIONS["construction"]
                return {"patch": {}, "ask": {"key": "construction", "question": question,
                    "choices": [{"label": label, "say": say} for label, say in choices]}, "message": question}
            result = {"construction": construction}
            if styles := rule.get("finish") or patch.get("finish"):
                result["finish"] = styles
            question = "이 영역에 적용할 색·마감 조합을 골라 주세요."
            return {"patch": result, "ask": {"key": "finish_profiles", "question": question,
                "choices": []}, "message": _said(result)}
        move = _move_categories(t)
        style_words = rule.get("finish") or patch.get("finish")
        catalog_request = ((product_context or categories_named(t)) and not APPLIANCE_KEEP.search(t)
                           or rule.get("recommend") or rule.get("manual")
                           or rule.get("budget_krw"))
        if move or (style_words and not catalog_request and not needs_wall and not LAYOUT_REQUEST.search(t)):
            # A finish request only changes the draft's finish settings, even if a
            # generic "show me" or the language reader supplied preview/selection.
            result = {k: patch[k] for k in ("zone_id", "zone_name", "zone_purpose", "scope", "dining_seats", "needs_wall", "priority") if k in patch}
            if style_words:
                result["finish"] = style_words
            if rule.get("preserve_finishes"):
                result["preserve_finishes"] = rule["preserve_finishes"]
            if move:
                result.update(move_existing=move, preview=True)
                message = WALL_PICK_GUIDANCE if needs_wall else "선택한 주방에서 말씀하신 가전의 위치를 바꾸는 배치안을 볼게요."
                return {"patch": result, "ask": None, "message": message}
            result["finish_only"] = True
            question = "이 영역에 적용할 색·마감 조합을 골라 주세요."
            return {"patch": result, "ask": {"key": "finish_profiles", "question": question,
                "choices": [{"label": "색·마감 보기", "action": "finish-profiles"}]},
                "message": f"{area_label(selected)}의 색·마감 조건을 정했어요. {question}"}
    if draft.get("asked") in ("priority", "finish", "interests") and LATER.search(t):
        patch["skipped"] = [draft["asked"]]
    no_apps = re.search(r"가전\s*(없이|없어|안\s*넣|빼고)|가구\s*만|가구\s*(와|랑|·|및)?\s*마감\s*만", t)
    keep_apps = purpose == "kitchen" and re.search(r"(기존|현재|놓인|지금\s*(?:쓰는|놓인))\s*가전[^,.!?]{0,18}?(유지|그대로)", t)
    if keep_apps:
        patch["keep_existing"] = True
    add_apps = re.search(r"추가|새로|새\s*(가전|모델)|추천|모델\s*(고르|선택)", t)
    mentioned_cats = categories_named(t)
    named_cats = requested_appliance_categories(t)
    # 가구원 수·살 품목·이미 있는 품목·예산·정렬은 규칙이 말의 구조로 읽는다 (core/appliance_needs.py). LLM 값은 규칙이 못 읽은 빈칸만 채운다
    said = read_needs(t, products)
    reader_people = patch.pop("people_count", None)
    people = said.get("people_count") or (reader_people if type(reader_people) is int and 1 <= reader_people <= 12 else None)
    if people and not patch.get("dining_seats"):
        patch["people_count"] = people
    if not (said["buy"] or said["drop"]) and patch.get("categories"):
        said["buy"] = [c for c in patch["categories"] if c in {m["id"] for m in category_metadata(products)}]
    about_apps = bool(said["buy"] or said["drop"] or said.get("focus") or said.get("budget_krw")
                                               or said.get("budget_scope") or said.get("clear_budget") or said.get("caps") or said.get("quantities") or said.get("dimensions") or said.get("sort") or said["prefs"])
    if about_apps:
        needs = merge_needs(draft.get("needs"), said)
        patch["needs"] = needs
        patch["categories"] = named_cats = needs["wanted"]
    elif mentioned_cats or patch.get("categories"):
        excluded = set(mentioned_cats) - set(named_cats)
        patch["categories"] = [c for c in patch.get("categories", named_cats) if c not in excluded]
        named_cats = patch["categories"]
    appliance_request = (named_cats or patch.get("categories") or patch.get("skus") or re.search(r"가전|모델", t))
    wants_more = bool(said["buy"] or said.get("focus"))
    new_apps = bool(appliance_request and (add_apps or wants_more) and (not no_apps or (add_apps or no_apps).start() > no_apps.end()))
    manual_apps = patch.get("manual") and (appliance_request or draft.get("asked") in ("appliances", "appliance_selection"))
    model_add = bool(patch.get("skus"))
    if new_apps or manual_apps:
        patch["no_appliances"] = False
        if not model_add:
            patch["manual" if manual_apps else "recommend"] = True
    elif no_apps or keep_apps:
        patch["no_appliances"] = True
    interests = {"sofa": "소파", "tv_storage": r"TV장|티비장|TV\s*수납|거실장", "storage": "수납", "lighting": "조명",
                 "finishes": "마감|벽지|바닥", "bed": "침대", "desk": "책상", "wardrobe": "옷장"}
    # The first verb following each named item governs that item. This also
    # covers shared clauses such as '소파와 TV장은 유지하고 조명만 추가'.
    mentions = sorted((m.start(), m.end(), k) for k, word in interests.items() for m in re.finditer(word, t, re.I))
    intents = {}
    for start, end, key in mentions:
        if any(a <= start and b >= end and (a, b) != (start, end) for a, b, _ in mentions):
            continue  # 'TV 수납' is a TV unit, not another general storage unit.
        tail = t[end:]
        keep = re.search(r"유지|그대로|계속\s*(쓸|쓰)|바꾸지\s*(않|말)|교체하지\s*(않|말)|안\s*바꾸|안\s*바꿔", tail)
        change = re.search(r"추가|교체|바꾸|바꿔|새로|넣|추천|보고|보여|고르", tail)
        intents[key] = "keep" if keep and (not change or keep.start() <= change.start()) else "change"
    kept = [k for k, action in intents.items() if action == "keep"]
    chosen = [k for k, action in intents.items() if action == "change"]
    if intents:
        retained = [k for k in draft.get("interests") or [] if k not in kept] if kept else []
        patch["interests"] = list(dict.fromkeys([*retained, *chosen]))
    merged = {**draft, **patch}
    merged["skipped"] = list(dict.fromkeys([*(draft.get("skipped") or []), *(patch.get("skipped") or [])]))
    # Moving areas must not count the old area's appliances/interests as answers.
    if explicit and selected["zone_id"] != draft.get("zone_id"):
        merged = {**patch, "zone_id": selected["zone_id"]}
    choosing_apps = not merged.get("no_appliances") and (
        (new_apps or manual_apps) and not model_add or merged.get("appliance_mode") in ("recommend", "manual") and not merged.get("skus"))
    if choosing_apps:
        ask = {"key": "appliance_selection", "question": "가전 상세를 보고 이번 설계에 추가해 주세요.", "choices": [
            {"label": "추천·선택 열기", "action": "appliances", "mode": "recommend"},
            {"label": "카탈로그에서 직접 고르기", "action": "appliances", "mode": "manual"}]}
    elif purpose == "kitchen" and not (merged.get("no_appliances") or merged.get("skus") or merged.get("existing") or merged.get("categories")):
        ask = {"key": "appliances", "question": "어떤 가전을 쓰실래요?",
               "choices": [{"label": a, "say": b} for a, b in AREA_CHOICES["appliances"]]}
    elif purpose != "kitchen" and not _known(merged, "interests"):
        names = AREA_CHOICES.get(purpose, AREA_CHOICES["other"])
        ask = {"key": "interests", "question": "무엇을 바꾸고 싶으세요?", "choices": [{"label": a, "say": b} for a, b in names]}
    else:
        ask = None
        questions = () if guided_layout and draft.get("furniture_review_started") else ("finish",) if guided_layout else ("priority", "finish")
        for key in questions:
            if not _known(merged, key):
                q, opts = QUESTIONS[key]
                ask = {"key": key, "question": q, "choices": [{"label": a, "say": b} for a, b in opts]}
                break
    msg = (f"{area_label(selected)}의 가전 추천·선택을 열게요. " if choosing_apps
           else f"{area_label(selected)} 영역에서 살펴볼게요. ")
    if people:
        msg += f"가구원 {people}명으로 추천 기준에 반영할게요. "
    if choosing_apps and named_cats:
        msg += f"{'·'.join(CAT_KO.get(c, c) for c in named_cats)}부터 비교해 보세요. "
    if keep_apps:
        msg += "기존 가전은 그대로 유지할게요. "
    if kept:
        labels = {"sofa": "소파", "tv_storage": "TV장", "storage": "수납장", "lighting": "조명", "finishes": "마감", "bed": "침대", "desk": "책상", "wardrobe": "옷장"}
        msg += f"{'·'.join(labels[k] for k in kept)}은 그대로 유지할게요. "
    if needs_wall:
        return {"patch": patch, "ask": None, "message": WALL_PICK_GUIDANCE, "ambiguous": False}
    msg += ask["question"] if ask else "왼쪽에서 미리보기를 확인해 주세요. 적용을 눌러야 집이 바뀌어요."
    return {"patch": patch, "ask": ask, "message": msg, "ambiguous": False}
