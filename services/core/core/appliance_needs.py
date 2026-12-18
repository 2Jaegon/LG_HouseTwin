"""하우니 대화 한 마디 → 가전 구매 조건 (가구원 수, 살 품목·이미 있는 품목과 말한 순서, 예산과 그 범위, 정렬, 사양 선호).

말의 구조로 읽는다: 품목 이름마다 그 뒤에 처음 나오는 동사(살래·있고·그냥 쓰고…)가 그 품목의 뜻을 정한다.
'4구 인덕션'·'14인용'·'4도어'처럼 사양에 붙은 숫자는 가구원 수로 읽지 않는다. 같은 말은 늘 같은 결과다.
상태 합치기(merge_needs)는 이번 말에 나온 것만 바꾼다. 가구원 수는 우리 집 정보(profile)에 저장하므로 상태에 넣지 않는다.
"""
from __future__ import annotations

import re
from copy import deepcopy

from .hauni_intent import _budget

# 품목 이름과 별칭은 전체 카탈로그가 쓰는 공통 사전에서 읽는다.
from .catalog_query import category_mentions, model_matches_in_text, normalize_query

_END = re.compile(r"[.?!\n]")
# 품목 뒤 첫 동사. 이미 있음·계속 씀·빼기 = owned, 사기·보기·추천 = buy
_KEEP = re.compile(r"있(?!으면|었으면|어야)|유지|그대로|(?:그냥|계속|원래\s*거|있던\s*거)\s*(?:써|쓰|쓸)|쓰고\s*있|빼|제외|말고|필요\s*없"
                   r"|안\s*(?:살|사|쓸|넣|봐|볼)|사지\s*않|됐(?:고|어|습)|괜찮(?:고|아)")
_BUY = re.compile(r"살\s*(?:거|래|게|까|예정|려|건)|사\s*(?:려|고\s*싶|야|는\s*거)|구매|구입|장만|들이|들일|바꾸|바꿔|교체|추천|추가|넣|고르|골라"
                  r"|보여|볼|봐|보고|알아보|찾|원해|원하|필요해|필요한|있으면")
_FOCUS = re.compile(r"^\s*(?:은|는|을|를|이|가)?\s*(?:부터|먼저|위주)")

_NATIVE = {"한": 1, "하나": 1, "혼자": 1, "두": 2, "둘": 2, "세": 3, "셋": 3, "네": 4, "넷": 4, "다섯": 5, "여섯": 6,
           "일곱": 7, "여덟": 8}
_NUM = r"(\d{1,2}|하나|한|둘|두|셋|세|넷|네|다섯|여섯|일곱|여덟)"
_CHILD = re.compile(r"(?:아이|아기|애기|애들|자녀|아들|딸)(?:\s*(?:이|가|는|도|만))?\s*" + _NUM + r"?\s*(?:명)?")
# 가구 전체: '4인 가구', '네 식구', '다섯 명이야'. 뒤에 용·짜리·앉… 이 오면 사양·좌석이다
_TOTAL = re.compile(_NUM + r"\s*(?:인|명|식구|사람|가족)(?!\s*용|분|치|짜리|\s*(?:이|이서|가)?\s*앉)")
_LIVING = re.compile(r"(둘|셋|넷|다섯|여섯)\s*(?:이서|이|서)?\s*(?:살|지내|있어|사는|같이)")
_COUPLE = re.compile(r"부부|남편|아내|와이프|신랑|배우자|신혼")
_PARENTS = re.compile(r"부모님")
_ELDER = re.compile(r"어머니|아버지|엄마|아빠|할머니|할아버지|장모님|장인어른|시어머니|시아버지")
_ALONE = re.compile(r"혼자|자취|1인\s*가구")

# 덧붙이는 말: "식기세척기도", "같이", "추가로", "더 볼래". 없이 품목을 둘 이상 말하면 목록을 새로 말한 것으로 본다
_ADD = re.compile(r"(?:기|고|션|판|롭|셀러|기기)도\b|도\s*(?:같이|함께|볼|보여|추천|살|사)|같이|함께|추가|\b더\s")
_EACH = re.compile(r"각각|하나당|개당|대당|품목\s*(?:마다|별)|마다|씩")
_SUM = re.compile(r"합쳐|합계|합해|총\s*(?:예산|금액|\d)|통틀어|(?:다|모두|전부)\s*(?:해서|합)|전체\s*(?:예산|금액|합)")
_CHEAP = re.compile(r"저렴|싼\s*(?:거|걸|순|것|모델)|싸게|가격\s*(?:이|을)?\s*낮|가성비")
_PRICEY = re.compile(r"비싼\s*(?:거|걸|순|것)|고급|프리미엄|가격\s*(?:이|을)?\s*높")
_POTS = re.compile(r"(?:냄비|팬|프라이팬|화구)\S{0,3}\s*" + _NUM + r"\s*(?:개|구)")
_BURNERS = re.compile(r"(\d)\s*구(?!\s*(?:역|청|입|매|성))")
_SETTINGS = re.compile(r"(\d{1,2})\s*인용")
_LARGE = re.compile(r"대용량|큰\s*(?:용량|거|걸|것|사이즈|모델)|넉넉")
_SMALL = re.compile(r"작은|슬림|컴팩트|소형|아담")
COOKTOP_LABELS = {"induction": "인덕션", "electric_range": "전기레인지", "radiant": "하이라이트", "cooktop": "쿡탑"}
_COOKTOP_WORDS = {label: kind for kind, label in COOKTOP_LABELS.items()}

COLORS = {"화이트": "화이트", "흰색": "화이트", "하얀": "화이트", "블랙": "블랙", "검정": "블랙", "검은": "블랙", "베이지": "베이지",
          "그레이": "그레이", "회색": "그레이", "실버": "실버", "네이비": "네이비", "핑크": "핑크", "민트": "민트", "그린": "그린"}
_COLOR = re.compile("|".join(COLORS))


def _n(word: str | None) -> int | None:
    if not word:
        return None
    return int(word) if word.isdigit() else _NATIVE.get(word)


def household_count(t: str) -> int | None:
    """가구원 수. 아이 수가 따로 나오면 어른과 더한다 ('부부랑 아이 둘' = 4)."""
    kids, kid_spans = 0, []
    for m in _CHILD.finditer(t):
        kids += _n(m.group(1)) or 1
        kid_spans.append(m.span())
    inside = lambda m: any(a <= m.start() < b for a, b in kid_spans)  # noqa: E731
    totals = [n for m in _TOTAL.finditer(t) if not inside(m) and (n := _n(m.group(1))) and 1 <= n <= 12]
    if totals:
        return totals[-1]
    living = next((_n(m.group(1)) for m in _LIVING.finditer(t) if not inside(m)), None)
    couple = bool(_COUPLE.search(t))
    adults = max(2 if couple else 0, living or 0)
    if not couple and not living and (kids or _PARENTS.search(t) or _ELDER.search(t)):
        adults = 1  # '부모님이랑 저', '딸이랑 저'
    adults += (2 if _PARENTS.search(t) else 0) + len(set(_ELDER.findall(t)))
    if kids:
        return adults + kids if adults else None
    if adults:
        return adults
    return 1 if _ALONE.search(t) else None


_EXCLUDE = re.compile(r"빼|제외|말고|필요\s*없|안\s*(?:살|사|쓸|넣|봐|볼)|사지\s*않")
_ONLY = re.compile(r"^\s*(?:은|는|을|를|이|가)?\s*만(?!원)")
_QTY = re.compile(_NUM + r"\s*대(?!당|용|로|형)")
_MONEY = re.compile(r"(?<![\d.])(\d[\d,]*(?:\.\d+)?)\s*(천|만|백만)?\s*원")
_DIM = re.compile(r"(폭|가로|너비|높이|세로|깊이)\s*(?:는|은|가|이)?\s*(\d+(?:\.\d+)?)\s*(mm|cm|m|밀리미터|센티미터|미터)", re.I)
_CLEAR_BUDGET = re.compile(r"(?:예산|가격|금액)(?:\s*제한)?\s*(?:만|은|을|는)?\s*(?:풀|없애|해제|상관\s*없|제한\s*없)")
_SELECT = re.compile(r"설계\s*에.{0,18}(?:담|추가|넣)|(?:이걸|이거|모델|번째|[A-Z0-9])(?:로|를)?\s*(?:할게|선택할|담아)", re.I)
_MODEL = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{1,8}[0-9][A-Za-z0-9]*(?:[-.][A-Za-z0-9]+)*)(?![A-Za-z0-9])")


def _mentions_and_tails(t, products=()):
    mentions = [(start, end, cat) for start, end, cat in category_mentions(t, products)
                if not re.match(r"(?:장|수납장|선반)", t[end:])]
    result = []
    for i, (start, end, cat) in enumerate(mentions):
        stop = _END.search(t, end)
        boundary = stop.start() if stop else len(t)
        following = mentions[i + 1][0] if i + 1 < len(mentions) else boundary
        local = t[end:min(following, boundary)]
        # '냉장고와 식기세척기는 유지': 공통 동사만 다음 품목 뒤에서 이어받는다.
        tail = local if _KEEP.search(local) or _BUY.search(local) else t[end:boundary]
        result.append((start, end, cat, local, tail))
    return result


def _items(t: str, mentions) -> tuple[list[str], list[str], str | None, str | None]:
    buy, drop, focus = [], [], None
    cooktop_kinds = set()
    for start, end, cat, local, tail in mentions:
        keep, want = _KEEP.search(tail), _BUY.search(tail)
        owned = keep and (not want or keep.start() < want.start())
        if cat == "cooktop" and not owned:
            cooktop_kinds.add(_COOKTOP_WORDS.get(normalize_query(t[start:end]), "cooktop"))
        target, other = (drop, buy) if owned else (buy, drop)
        if cat in other:
            other.remove(cat)
        if cat not in target:
            target.append(cat)
        if not owned and focus is None and _FOCUS.search(local):
            focus = cat
    cooktop_kind = (next(iter(cooktop_kinds)) if len(cooktop_kinds) == 1 else "cooktop") if "cooktop" in buy else None
    return buy, drop, focus, cooktop_kind


def exact_models_in_text(text, products):
    """등록된 정확 SKU만 찾는다. 조회용 공유 모델코드 후보를 명시 선택으로 오인하지 않는다."""
    found = []
    normalized = normalize_query(text)
    for p in products:
        if normalize_query(p.sku) not in normalized:
            continue
        pattern = r"(?<![A-Za-z0-9])" + r"\s*".join(re.escape(c) for c in p.sku) + r"(?![A-Za-z0-9])"
        if match := re.search(pattern, text, re.I):
            found.append((match.start(), p))
    return [p for _, p in sorted(found, key=lambda x: x[0])]


def model_quantities(text, models):
    """실제 언급한 SKU 뒤의 수량. 제품 숫자·모델코드 숫자는 수량으로 읽지 않는다."""
    spans = []
    for p in models:
        pattern = r"(?<![A-Za-z0-9])" + r"\s*".join(re.escape(c) for c in p.sku) + r"(?![A-Za-z0-9])"
        if m := re.search(pattern, text, re.I):
            spans.append((m.start(), m.end(), p.sku))
    spans.sort()
    out = {}
    for i, (_, end, sku) in enumerate(spans):
        stop = spans[i + 1][0] if i + 1 < len(spans) else len(text)
        if (m := _QTY.search(text[end:stop])) and (n := _n(m[1])) and 1 <= n <= 50:
            out[sku] = n
    if not spans and len(models) == 1 and (m := _QTY.search(text)) and (n := _n(m[1])):
        out[models[0].sku] = n
    return out


def read_needs(text: str, products=()) -> dict:
    """한 발화의 변경분. 상품 선택이나 저장은 하지 않으며 실제 카탈로그의 별칭도 사용한다."""
    t = (text or "").strip()
    mentions = _mentions_and_tails(t, products)
    buy, drop, focus, cooktop_kind = _items(t, mentions)
    out: dict = {"buy": buy, "drop": drop, "prefs": {}}
    excluded = [cat for _, _, cat, _, tail in mentions if cat in drop and _EXCLUDE.search(tail)]
    if excluded:
        out["excluded"] = list(dict.fromkeys(excluded))
    if any(cat in buy and _ONLY.search(local) for _, _, cat, local, _ in mentions):
        out["replace"] = True
    if people := household_count(t):
        out["people_count"] = people
    if focus:
        out["focus"] = focus
    if _ADD.search(t) or any(re.match(r"^\s*도(?:\s|$)", local) for _, _, _, local, _ in mentions):
        out["add"] = True
    if _CLEAR_BUDGET.search(t):
        out["clear_budget"] = True
    monies = list(_MONEY.finditer(t))
    unit = bool(re.search(r"한\s*대당|대당|개당|하나당", t))
    caps = {}
    quantities = {}
    for i, (start, end, cat, local, _) in enumerate(mentions):
        # 수량의 '대'만 읽는다. 화구 수/가구원 수는 다른 필드다.
        q = _QTY.search(local) or _QTY.search(t[max(0, start - 12):start])
        if q and (n := _n(q.group(1))):
            quantities[cat] = n
        if len(monies) > 1:
            price = _budget(local)
            if price:
                caps[cat] = price
    shared = re.search(r"(?:각각?|각 품목마다)\s*" + _NUM + r"\s*대", t)
    if shared and (n := _n(shared[1])):
        for cat in buy:
            quantities.setdefault(cat, n)
    if quantities:
        out["quantities"] = quantities
    budget = _budget(t)
    if caps:
        out["unit_caps" if unit else "caps"] = caps
    elif budget:
        one = buy[0] if len(buy) == 1 and not drop else None
        global_budget = bool(re.search(r"예산(?:도|은|을|는)?\s*|전체|합쳐|합계|총액", t))
        if unit and one:
            out["unit_caps"] = {one: budget}
        elif one and not (global_budget or _SUM.search(t) or _EACH.search(t)):
            out["caps"] = {one: budget}
        else:
            out["budget_krw"] = budget
            out["budget_scope"] = None
    if _EACH.search(t) and not unit:
        out["budget_scope"] = "each"
    elif _SUM.search(t):
        out["budget_scope"] = "total"
    if _CHEAP.search(t) or re.search(r"최저가|싼\s*순", t):
        out["sort"] = "price_asc"
    elif _PRICEY.search(t):
        out["sort"] = "price_desc"
    if re.search(r"작은\s*(?:것|거|모델)?(?:부터|순)|크기\s*(?:작은|순)|사이즈\s*작은\s*순", t):
        out["sort"] = "size_asc"
    elif re.search(r"큰\s*(?:것|거|모델)?(?:부터|순)", t):
        out["sort"] = "size_desc"
    dims = {}
    for m in _DIM.finditer(t):
        cat = next((cat for start, _, cat, _, _ in reversed(mentions) if start < m.start()), buy[0] if len(buy) == 1 else "*")
        prefix = t[max(0, m.start() - 18):m.start()]
        kind = "cutout" if re.search(r"타공|구멍", prefix) else "space" if re.search(r"설치|공간|장\s*내|자리|여유", prefix) else "body"
        axis = "w" if m[1] in ("폭", "가로", "너비") else "d" if m[1] == "깊이" else "h"
        unit_name = m[3].lower()
        factor = 1 if unit_name in ("mm", "밀리미터") else 10 if unit_name in ("cm", "센티미터") else 1000
        dims.setdefault(cat, []).append({"kind": kind, "axis": axis, "max_mm": float(m[2]) * factor})
    if dims:
        out["dimensions"] = dims
    prefs = out["prefs"]
    if cooktop_kind:
        prefs["cooktop_kind"] = cooktop_kind
    strict = []
    if (m := _POTS.search(t)) and (n := _n(m.group(1))):
        prefs["burners_min"] = n
    if "cooktop" in buy and (m := _BURNERS.search(t)):
        prefs["burners"] = int(m.group(1))
        strict.append("burners")
    if "dishwasher" in buy and (m := _SETTINGS.search(t)):
        prefs["place_settings"] = int(m.group(1))
        strict.append("place_settings")
    if _LARGE.search(t):
        prefs["capacity"] = "large"
    elif _SMALL.search(t):
        prefs["capacity"] = "small"
    color_text = re.sub(r"(?:" + "|".join(COLORS) + r")(?:색|톤)?\s*(?:상판|벽지|바닥|가구장)(?:은|는|을|를)?\s*(?:그대로|유지|안\s*바꾸|바꾸지)", "", t)
    if m := _COLOR.search(color_text):
        prefs["color"] = COLORS[m.group(0)]
        if re.search(re.escape(m.group(0)) + r"(?:색)?\s*만", t):
            strict.append("color")
    if strict:
        prefs["strict"] = strict
    models = (exact_models_in_text(t, products) or model_matches_in_text(t, products)) if products else []
    raw_models = _MODEL.findall(t)
    if models or raw_models:
        out["query"] = models[0].sku if len(models) == 1 else " ".join(p.sku for p in models) if models else " ".join(s.upper() for s in raw_models)
        if models:
            out["buy"] = list(dict.fromkeys(p.category for p in models))
            model_qty = model_quantities(t, models)
            if model_qty:
                totals = {}
                for p in models:
                    if p.sku in model_qty:
                        totals[p.category] = totals.get(p.category, 0) + model_qty[p.sku]
                out["quantities"] = {**out.get("quantities", {}), **totals}
    return out


def conversation_intent(text: str, read: dict) -> str:
    """검색 조건 변경과 조회/가정은 선택·저장과 별개다. 명확한 규칙은 AI 결과보다 우선한다."""
    t = text or ""
    if re.search(r"비교만|(?:예산|설계|초안|조건).{0,8}(?:바꾸지|변경하지)\s*마|저장하지|추가하면|늘리면|줄이면|바꾸면|올리면|낮추면|(?:원|만원)\s*(?:정도|쯤)?(?:이|라)면", t):
        return "hypothetical"
    if _SELECT.search(t) or read.get("query") and re.search(r"추가(?:해|할게)|담아|담을게|선택할게|넣어", t):
        return "select"
    if re.search(r"비교", t):
        return "compare"
    if read.get("query"):
        return "lookup"
    changing = any(read.get(k) for k in ("people_count", "replace", "drop", "focus", "add", "clear_budget", "budget_krw", "caps", "unit_caps", "quantities", "dimensions", "sort"))
    # 가열 방식은 품목 이름의 일부다. "인덕션 보여줘"는 조회로 남긴다.
    changing = changing or any(k != "cooktop_kind" for k in (read.get("prefs") or {}))
    if not changing and re.search(r"보여|보고|조회|검색|찾아", t) and not re.search(r"살|사고|구매|교체|바꾸|새로", t):
        return "lookup"
    return "update"


def merge_needs(prev: dict | None, read: dict) -> dict:
    """기존 선택 목록은 건드리지 않고 조회 조건만 원자적으로 병합한다."""
    p = deepcopy(prev or {})
    drop, buy = read.get("drop") or [], read.get("buy") or []
    replace = read.get("replace") or len(buy) >= 2 and not read.get("add")
    keep = [] if replace else p.get("wanted") or []
    wanted = list(dict.fromkeys([*[c for c in keep if c not in drop], *buy]))
    if (focus := read.get("focus")) in wanted:
        wanted = [focus, *[c for c in wanted if c != focus]]
    excluded = [c for c in p.get("excluded") or [] if c not in buy]
    excluded = list(dict.fromkeys([*excluded, *(read.get("excluded") or [])]))
    owned = [c for c in p.get("owned") or [] if c not in buy]
    owned = list(dict.fromkeys([*owned, *[c for c in drop if c not in excluded]]))
    state = {**p, "wanted": wanted, "owned": owned, "excluded": excluded,
             "budget_krw": p.get("budget_krw"), "budget_scope": p.get("budget_scope"),
             "sort": read.get("sort") or p.get("sort"), "prefs": {**(p.get("prefs") or {}), **(read.get("prefs") or {})},
             "caps": {**(p.get("caps") or {}), **(read.get("caps") or {})}}
    # 정확 모델 요청은 이번 말에서 지정한 유형만 적용한다.
    named_cooktop = "cooktop" in buy and read.get("query")
    if "cooktop" not in wanted or (named_cooktop and not (read.get("prefs") or {}).get("cooktop_kind")):
        state["prefs"].pop("cooktop_kind", None)
    for key in ("quantities", "unit_caps", "dimensions"):
        if p.get(key) or read.get(key):
            state[key] = {**(p.get(key) or {}), **(read.get(key) or {})}
    if read.get("query"):
        state["query"] = read["query"]
    elif buy or read.get("replace"):
        state.pop("query", None)
    if read.get("budget_krw"):
        state["budget_krw"], state["budget_scope"] = read["budget_krw"], read.get("budget_scope")
    elif read.get("budget_scope"):
        state["budget_scope"] = read["budget_scope"]
    if read.get("clear_budget"):
        state.update(budget_krw=None, budget_scope=None, caps={}, unit_caps={})
    return state
