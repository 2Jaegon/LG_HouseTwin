"""하우니 대화 한 마디 → 가전 구매 조건 (가구원 수, 살 품목·이미 있는 품목과 말한 순서, 예산과 그 범위, 정렬, 사양 선호).

말의 구조로 읽는다: 품목 이름마다 그 뒤에 처음 나오는 동사(살래·있고·그냥 쓰고…)가 그 품목의 뜻을 정한다.
'4구 인덕션'·'14인용'·'4도어'처럼 사양에 붙은 숫자는 가구원 수로 읽지 않는다. 같은 말은 늘 같은 결과다.
상태 합치기(merge_needs)는 이번 말에 나온 것만 바꾼다. 가구원 수는 우리 집 정보(profile)에 저장하므로 상태에 넣지 않는다.
"""
from __future__ import annotations

import re

from .ai_products import CATEGORY_WORDS
from .hauni_intent import _budget

KITCHEN_WORDS = {
    "kimchi_refrigerator": ("김치냉장고", "김치 냉장고", "김냉"),
    "refrigerator": ("냉장고",),
    "dishwasher": ("식기세척기", "식세기"),
    "cooktop": ("인덕션", "쿡탑", "전기레인지", "하이라이트"),
}
# 다른 가전 이름도 함께 찾아야 '와인냉장고'를 냉장고로 읽지 않는다 (주방 품목만 쓴다)
_ALIAS = {**{w: c for c, _, ws in CATEGORY_WORDS for w in ws}, **{w: c for c, ws in KITCHEN_WORDS.items() for w in ws}}
_ITEM = re.compile("|".join(sorted(map(re.escape, _ALIAS), key=len, reverse=True)))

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


def _items(t: str) -> tuple[list[str], list[str], str | None]:
    buy, drop, focus = [], [], None
    for m in _ITEM.finditer(t):
        cat = _ALIAS[m.group(0)]
        if cat not in KITCHEN_WORDS:
            continue
        end = _END.search(t, m.end())
        tail = t[m.end():end.start() if end else len(t)]
        keep, want = _KEEP.search(tail), _BUY.search(tail)
        owned = keep and (not want or keep.start() < want.start())
        target, other = (drop, buy) if owned else (buy, drop)
        if cat in other:
            other.remove(cat)
        if cat not in target:
            target.append(cat)
        if not owned and focus is None and _FOCUS.search(tail):
            focus = cat
    return buy, drop, focus


def read_needs(text: str) -> dict:
    """한 마디에서 읽은 가전 조건. 말하지 않은 것은 넣지 않는다 (buy·drop·prefs는 늘 있다)."""
    t = (text or "").strip()
    buy, drop, focus = _items(t)
    out: dict = {"buy": buy, "drop": drop, "prefs": {}}
    people = household_count(t)
    if people:
        out["people_count"] = people
    if focus:
        out["focus"] = focus
    if _ADD.search(t):
        out["add"] = True
    budget = _budget(t)
    one = buy[0] if len(buy) == 1 and not drop else None
    if budget and one and not (_SUM.search(t) or _EACH.search(t)):  # "식기세척기는 50만 원 안에서": 그 품목에만
        out["caps"] = {one: budget}
    elif budget:
        out["budget_krw"] = budget
        out["budget_scope"] = None
    if _EACH.search(t):
        out["budget_scope"] = "each"
    elif _SUM.search(t):
        out["budget_scope"] = "total"
    if _CHEAP.search(t):
        out["sort"] = "price_asc"
    elif _PRICEY.search(t):
        out["sort"] = "price_desc"
    prefs = out["prefs"]
    if (m := _POTS.search(t)) and (n := _n(m.group(1))):
        prefs["burners_min"] = n
    if "cooktop" in buy and (m := _BURNERS.search(t)):
        prefs["burners"] = int(m.group(1))
    if "dishwasher" in buy and (m := _SETTINGS.search(t)):
        prefs["place_settings"] = int(m.group(1))
    if _LARGE.search(t):
        prefs["capacity"] = "large"
    elif _SMALL.search(t):
        prefs["capacity"] = "small"
    if m := _COLOR.search(t):
        prefs["color"] = COLORS[m.group(0)]
    return out


def merge_needs(prev: dict | None, read: dict) -> dict:
    """앞 상태 + 이번 말 → 새 상태. 말한 것만 바꾼다. 품목 순서는 처음 말한 순서, '부터'라고 하면 그 품목이 맨 앞."""
    p = prev or {}
    drop, buy = read.get("drop") or [], read.get("buy") or []
    keep = [] if len(buy) >= 2 and not read.get("add") else p.get("wanted") or []  # 품목을 다시 다 말하면 그 순서가 새 목록
    wanted = [c for c in keep if c not in drop]
    wanted += [c for c in buy if c not in wanted]
    focus = read.get("focus")
    if focus in wanted:
        wanted = [focus, *[c for c in wanted if c != focus]]
    owned = [c for c in p.get("owned") or [] if c not in buy]
    owned += [c for c in drop if c not in owned]
    state = {"wanted": wanted, "owned": owned, "budget_krw": p.get("budget_krw"), "budget_scope": p.get("budget_scope"),
             "sort": read.get("sort") or p.get("sort"), "prefs": {**(p.get("prefs") or {}), **(read.get("prefs") or {})},
             "caps": {**(p.get("caps") or {}), **(read.get("caps") or {})}}
    if read.get("budget_krw"):
        state["budget_krw"], state["budget_scope"] = read["budget_krw"], read.get("budget_scope")
    elif read.get("budget_scope"):
        state["budget_scope"] = read["budget_scope"]
    return state
