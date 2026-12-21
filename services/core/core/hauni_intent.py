"""하우니에게 한 말 읽기: 의도 · 공간 · 예산 · 가전 · 스타일 말 · 인원 (docs/hauni-flow/PLAN.md P0-1·P0-5).

의도
- pick_model: 주방 만들기 중에 모델·품목·수량·비교만 말함 → /kitchen/say (고른 상태만 바뀐다)
- design_request: 공간·스타일·예산·꾸미기 말이 있음 → 공간별 설계안
- edit_current: 이미 만든 것이 있고 '지금/내가 만든/여기서/~만 바꿔/유지하고'처럼 말함 → 지금 것 고치기
- clarify: 이미 만든 것이 있는데 고치라는지 새로 하라는지 모름 → 먼저 묻는다
- other: 제품 질문·생활 이야기 등 (예전 /assist 길)
규칙만 쓴다. 같은 말은 늘 같은 결과다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from recommender.styles import style_words

from .ai_products import categories_named

SPACES = (("kitchen", ("주방", "부엌", "키친")), ("living", ("거실", "리빙")))
DESIGN_WORDS = ("꾸며", "꾸미", "꾸밀", "인테리어", "분위기", "느낌", "스타일", "디자인", "톤", "컨셉", "콘셉", "리모델링",
                "설계", "마감", "무드", "풍으로")
ROOM_WORK = re.compile(r"배치|벽지|바닥|문짝|상판|손잡이|공사")
SEARCH_WORDS = ("보여", "찾아", "추천", "있어", "검색", "골라")
EDIT_WORDS = ("지금", "현재", "내가 만든", "만든 거", "만든 것", "만든거", "만들어 둔", "만들어둔", "놓은 거", "놓은 것", "여기서",
              "이대로", "그대로", "유지", "두고")
ONLY = re.compile(r"(디자인|마감|색|색깔|컬러|바닥|벽|벽지|도어|문짝|상판|손잡이|조명|톤|분위기)\s*만")
CHANGE_WORDS = ("바꿔", "바꾸", "넣어", "넣고", "추가", "빼", "교체", "변경", "고쳐", "맞춰")
NEW_WORDS = ("새로", "새 안", "다시 짜", "처음부터", "다른 안")
PICK_WORDS = ("비교", "후보", "모델", "이걸로", "이거로", "케이스", "조합")
KITCHEN_SLOT_CATS = {"refrigerator", "kimchi_refrigerator", "dishwasher", "cooktop"}
SKU = re.compile(r"[A-Z][A-Z0-9]{5,}")
QTY = re.compile(r"(한|하나|두|둘|1|2)\s*대")
BUDGET = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(억|천만|백만|만)(?!들)\s*원?")  # '2 만들어'는 돈이 아니다
BUDGET_WON = re.compile(r"(?<![\d.,])(\d+(?:,\d+)*)\s*원")
BUDGET_BARE = re.compile(r"예산\s*(\d[\d,]*)(?!\s*(?:억|천만|백만|만|원))")
PEOPLE = re.compile(r"(\d{1,2})\s*(인|명)(\s*(?:가족|가구|기준|식구|이서|이)|\s*용\s*(?:에|으로)?\s*맞춰)?")
UNIT = {"억": 100_000_000, "천만": 10_000_000, "백만": 1_000_000, "만": 10_000}


@dataclass(frozen=True)
class Request:
    intent: str
    spaces: list[str] = field(default_factory=list)
    budget_krw: int | None = None
    categories: list[str] = field(default_factory=list)
    style_words: list[str] = field(default_factory=list)
    people_count: int | None = None
    skus: list[str] = field(default_factory=list)


def _spaces(t: str) -> list[str]:
    hits = []
    for sid, words in SPACES:
        at = min((t.find(w) for w in words if w in t), default=-1)
        if at >= 0:
            hits.append((at, sid))
    return [s for _, s in sorted(hits)]


def _budget(t: str) -> int | None:
    m = BUDGET.search(t)
    if m:
        return int(float(m.group(1).replace(",", "")) * UNIT[m.group(2)])
    if m := BUDGET_WON.search(t):
        return int(m.group(1).replace(",", ""))
    m = BUDGET_BARE.search(t)
    if m:
        v = int(m.group(1).replace(",", ""))
        return v * 10_000 if v < 100_000 else v   # '예산 600'은 600만 원
    return None


def _people(t: str) -> int | None:
    for m in PEOPLE.finditer(t):
        n = int(m.group(1))
        tail = t[m.end():m.end() + 1]
        if not 1 <= n <= 8:
            continue
        if m.group(3) is None and tail in ("용", "치"):
            continue   # '6인용'의 식기 수, '8인치'의 화면 크기
        return n
    if "혼자" in t or "자취" in t:
        return 1
    if any(w in t for w in ("둘이", "부부", "신혼")):
        return 2
    return None


def read_request(text: str, *, kitchen_active: bool = False, has_design: bool = False) -> Request:
    """kitchen_active: 하우니 주방 만들기 카드가 열려 있음. has_design: 이 집에 이미 만든 주방·배치가 있음."""
    t = (text or "").strip()
    spaces, budget, cats = _spaces(t), _budget(t), categories_named(t)
    words, people = style_words(t), _people(t)
    skus = [w for w in SKU.findall(t.upper())]
    room_text = t.replace("스타일러", "")
    if cats and not spaces:
        room_text = re.sub(r"(화이트|베이지|블랙|그레이|실버|그린|아이보리)\s*톤", r"\1", room_text)
    room_request = ROOM_WORK.search(room_text) or any(w in room_text for w in DESIGN_WORDS)
    # 제품 이름에 붙은 가격·색과 검색 동사는 제품 조건이다. '냉장고를 넣어 주방을 꾸며 줘'는 설계로 남긴다.
    lookup = bool(cats and not room_request and (budget or words or any(w in t for w in SEARCH_WORDS)))
    design = bool(room_request or ((spaces or words or budget) and not lookup))
    edit_mark = any(w in t for w in EDIT_WORDS) or bool(ONLY.search(t))
    change = any(w in t for w in CHANGE_WORDS)

    def out(intent: str) -> Request:
        return Request(intent=intent, spaces=spaces, budget_krw=budget, categories=cats, style_words=words,
                       people_count=people, skus=skus)

    if has_design and not any(w in t for w in NEW_WORDS):
        if edit_mark and (change or design or cats):
            return out("edit_current")
        if change and not spaces:
            return out("clarify")
    if kitchen_active and not design:
        if lookup and (budget or words):
            return out("other")
        kitchen = any(c in KITCHEN_SLOT_CATS for c in cats)
        if kitchen or skus or QTY.search(t) or any(w in t for w in PICK_WORDS):
            return out("pick_model")
    if design:
        return out("design_request")
    return out("other")


# ---- 포인터로 고른 벽·영역에 '주방 꾸며 줘' (지예 12-22): 그 벽 하나 맞춤장이 아니라 공간 꾸미기 ----
SPACE_MAKE = re.compile(r"꾸미|꾸며|꾸밀|만들|설계|리모델링|리모델|인테리어|새로\s*짜|배치해")
SPACE_CLEAR = re.compile(r"제거|치우|치워|비우|비워|없애|지우|지워|철거")
SPACE_FILL = re.compile(r"추천대로|추천해\s*준\s*대로|알아서|맡길|맡겨|(?:모두|전부|다)\s*(?:너|네|니)|네가\s*골라|가전까지")
SPACE_NOT = re.compile(r"맞춤\s*장|수납장|붙박이|벽지|바닥재|옮겨|돌려")


def read_space(text: str) -> dict | None:
    """'주방 꾸며 줘'·'주방 만들어 줘' → {space, clear(있던 것 치우기), fill(가전까지 추천대로), style_words}. 아니면 None.
    맞춤장·벽지·옮기기 말은 각자 길로 (None)."""
    t = " ".join((text or "").split())
    if "kitchen" not in _spaces(t) or not SPACE_MAKE.search(t) or SPACE_NOT.search(t):
        return None
    return {"space": "kitchen", "clear": bool(SPACE_CLEAR.search(t)), "fill": bool(SPACE_FILL.search(t)),
            "style_words": style_words(t)}
