"""가구 요청 읽기 (docs/hauni-furniture-style/PLAN.md 2장). 규칙으로만 읽는다.

- scope: "finish"(색·마감만, 모델·자리 유지) / "furnish"(가구를 고르거나 바꿈) / None(말만으로는 모름 → 한 번 묻는다)
- furniture: 가구를 바꾸라고 분명히 말함 (가구까지, 소파만 바꿔, 테이블 교체 ...)
- decorate: '꾸며'처럼 새로 꾸미라는 말 (○○풍으로 꾸며줘, 이 분위기에 맞게 꾸며줘)
- only: 이것만 바꾼다 / keep: 이것은 그대로. 분류는 furniture2 분류, '테이블'은 영역에 따라 정하도록 table로 둔다.
- rearrange: 자리·방향까지 다시 잡아도 된다 (가구까지·꾸며·배치도)
- style: recommender.styles.interpret 결과 (유럽풍 → 셋, 북유럽풍 → 북유럽 하나)
"""
from __future__ import annotations

import re

from .styles import interpret, style_words

# 말 → 분류. 긴 말부터 본다 (1인 소파는 소파가 아니라 암체어, 소파 테이블은 소파가 아니라 테이블)
CATEGORY_WORDS: tuple[tuple[str, str], ...] = tuple(sorted((
    ("1인 소파", "armchair"), ("1인소파", "armchair"), ("암체어", "armchair"), ("라운지 체어", "armchair"),
    ("라운지체어", "armchair"), ("안락의자", "armchair"),
    ("커피 테이블", "coffee_table"), ("커피테이블", "coffee_table"), ("소파 테이블", "coffee_table"),
    ("소파테이블", "coffee_table"), ("거실 테이블", "coffee_table"), ("사이드 테이블", "coffee_table"),
    ("사이드테이블", "coffee_table"), ("티 테이블", "coffee_table"),
    ("다이닝 테이블", "dining_table"), ("식탁", "dining_table"),
    ("tv장", "tv_console"), ("tv 장", "tv_console"), ("티비장", "tv_console"), ("거실장", "tv_console"),
    ("tv 수납장", "tv_console"), ("티비 수납장", "tv_console"), ("tv 선반", "tv_console"),
    ("수납장", "storage"), ("장식장", "storage"), ("사이드보드", "storage"), ("책장", "storage"), ("서랍장", "storage"),
    ("아일랜드", "island"),
    ("펜던트 조명", "light"), ("플로어 스탠드", "light"), ("조명", "light"),
    ("소파", "sofa"), ("쇼파", "sofa"), ("카우치", "sofa"),
    ("의자", "chair"), ("체어", "chair"),
    ("테이블", "table"),
    ("가구", "*"),
), key=lambda kv: -len(kv[0])))

CHANGE = re.compile(r"바꿔|바꾸|바꿀|교체|꾸며|꾸미|골라|고르|놓아|놔\s?줘|배치|채워|넣어|맞춰|새로")
KEEP = re.compile(r"그대로|유지|두고|놔두|남겨|남기|빼고|말고|건드리지|손대지|없이")
DECORATE = re.compile(r"꾸며|꾸미|꾸민")
FINISH = re.compile(r"(색|색상|컬러|마감|재질|톤|분위기)\S{0,2}만(?!들)")
REARRANGE = re.compile(r"배치(도|까지|를|부터)|재배치|위치(도|까지)|자리(도|까지)|옮겨|전체|싹|통째|전부|모두|다시 배치")
# 가구 말 바로 뒤의 자리 말 ('소파 옆에 공기청정기 놓아 줘'): 바꿀 가구가 아니라 놓을 곳이다. '위치'는 자리 말이 아니다
PLACE = re.compile(r"\s*(바로\s*)?(옆|앞|뒤|위(?!치)|아래|밑|사이|근처|맞은편|건너편)")
_STOP = re.compile(r"[,.!?\n]")


def _mentions(text: str) -> list[tuple[int, int, str]]:
    """(시작, 끝, 분류) 왼쪽부터 가장 긴 말."""
    t, i, out = text.lower(), 0, []
    while i < len(t):
        hit = next(((w, c) for w, c in CATEGORY_WORDS if t.startswith(w, i)), None)
        if hit is None:
            i += 1
            continue
        if not (hit[0] == "체어" and i and t[i - 1] in "암"):
            out.append((i, i + len(hit[0]), hit[1]))
        i += len(hit[0])
    return out


def read(text: str) -> dict:
    t = (text or "").strip()
    low = t.lower()
    spans = _mentions(t)
    keep: list[str] = []
    change: list[str] = []
    only_said = keep_all = all_furniture = False
    for n, (_a, b, cat) in enumerate(spans):
        if PLACE.match(low, b):
            continue
        stop = _STOP.search(low, b)
        until = stop.start() if stop else len(low)
        own = low[b:min(spans[n + 1][0], until) if n + 1 < len(spans) else until]  # 이 말 바로 뒤 (다음 가구 말 전까지)
        k, c = KEEP.search(own), CHANGE.search(own)
        if k and (c is None or k.start() < c.start()):  # '소파는 그대로 두고', '나머지 가구는 다 유지'
            keep_all |= cat == "*"
            keep.append(cat)
            continue
        if CHANGE.search(low[b:until]):  # '소파랑 테이블을 바꿔줘': 뒤 말과 같이 바꾼다
            all_furniture |= cat == "*"
            change.append(cat)
            only_said |= own.startswith("만")
    keep = list(dict.fromkeys(c for c in keep if c != "*"))
    change = [c for c in dict.fromkeys(change) if c != "*" and c not in keep]
    furniture = all_furniture or bool(change)
    finish = FINISH.search(t) is not None and not all_furniture and not (only_said and change)
    decorate = DECORATE.search(t) is not None
    if finish or (keep_all and not furniture):
        scope, furniture = "finish", False
    elif furniture or decorate:
        scope = "furnish"
    else:
        scope = None
    only = change if change and not all_furniture else []
    rearrange = scope == "furnish" and (all_furniture or (decorate and not only) or REARRANGE.search(t) is not None)
    return {"scope": scope, "furniture": furniture, "decorate": decorate and scope == "furnish",
            "only": only, "keep": keep, "rearrange": bool(rearrange),
            "style": interpret(style_words(t))}
