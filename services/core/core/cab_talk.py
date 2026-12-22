"""하우니 맞춤장 말 읽기 (지예 12-21). '냉장고를 포함한 맞춤장', '상부장 빼 줘', '우드로', '저장해 줘' 같은 말을 규칙으로 읽는다.

AI는 쓰지 않는다. 무엇을 넣고 어디에 놓을지·들어가는지는 service_cabagent가 계산한다.
돌려줌(read_cab): {apps: 넣을 가전 종류, drop: 뺄 가전 종류, fill: 남은 벽 채우기, finish: 문 색(패널 id), at: 냉장고 자리(left|right),
spaces: 말한 공간 용도, save: 저장하자는 말, restart: 처음부터, other_model: 모델을 바꾸자는 가전 종류('any'면 종류를 안 말함)}.
"""
from __future__ import annotations

import re

from .ai_products import _ALIASES, _APPLIANCE, _EXCLUDE

DROP = re.compile(r"\s*(?:[은는을를도]\s*)?(?:빼|없애|치워|제외|말고|없이)")
# 남은 벽 채우기. 앞에서부터 본다 ('상부장 빼'가 '상부장'보다 먼저)
FILL_WORDS: list[tuple[str, re.Pattern]] = [
    ("base", re.compile(r"상부장\s*(?:[은는을를]\s*)?(?:빼|없이|없애|말고|제외)|하부장\s*만")),
    ("none", re.compile(r"가전\s*(?:칸|장|자리)\s*만|수납장?\s*(?:[은는을를]\s*)?(?:빼|없이|말고)")),
    # 싱크·조리대가 든 주방 한 줄 (하우니 맞춤장 주방 벽 기본, 지예 12-22). '하부장·상부장'만 말하면 싱크 없는 하부장 + 상부장
    ("kitchen", re.compile(r"싱크|개수대|조리대|상판|주방\s*(?:가구|한\s*줄)|인덕션\s*하부")),
    ("base_wall", re.compile(r"하부장|상부장")),
    ("tall", re.compile(r"키\s*큰\s*장|키큰|팬트리|큰\s*수납|수납장으로|수납장\s*채워")),
    ("dressroom", re.compile(r"드레스")),
    ("wardrobe", re.compile(r"옷장|붙박이|옷\s*걸")),
    ("shoes", re.compile(r"신발장")),
    ("tvwall", re.compile(r"TV\s*월|티비\s*월|TV\s*장|티비\s*장", re.I)),
]
# 말하는 색 → 맞춤장 패널 (recommender.cabinet palette()['panel'] id)
FINISH_WORDS: list[tuple[str, re.Pattern]] = [
    ("walnut", re.compile(r"월넛")),
    ("lightoak", re.compile(r"우드|오크|나무|원목")),
    ("charcoal_matte", re.compile(r"차콜|검정|검은|블랙|어두운")),
    ("navy_matte", re.compile(r"네이비|남색")),
    ("sage_matte", re.compile(r"세이지|초록|그린|녹색")),
    ("greige_matte", re.compile(r"그레이지")),
    ("grey_matte", re.compile(r"그레이|회색")),
    ("beige_matte", re.compile(r"베이지")),
    ("ivory_matte", re.compile(r"아이보리|크림")),
    ("marble_white_panel", re.compile(r"대리석|마블")),
    ("warmwhite_matte", re.compile(r"화이트|흰|하얀|밝은")),
]
SPACE_WORDS: list[tuple[str, re.Pattern]] = [
    ("kitchen", re.compile(r"주방|부엌|키친|식당")),
    ("living", re.compile(r"거실")),
    ("utility", re.compile(r"다용도|세탁실|베란다|발코니")),
    ("entrance", re.compile(r"현관")),
    ("bedroom", re.compile(r"침실|안방|작은\s*방|드레스룸|(?<![주])방\s*(?:쪽|벽|에)")),
]
SAVE = re.compile(r"저장|확정|이대로|이걸로|마음에\s*들|좋아요|좋아\b|좋네|완성|됐어|그대로\s*(?:해|만들|놓)")
RESTART = re.compile(r"처음부터|다시\s*물어|다시\s*골라")
OTHER_MODEL = re.compile(r"다른\s*(?:모델|제품|거|것|걸)|모델\s*(?:을|를)?\s*(?:바꿔|바꾸|변경)|(?:더\s*)?(?:큰|작은)\s*(?:걸|거|것|모델)")
RIGHT, LEFT = re.compile(r"오른쪽|우측"), re.compile(r"왼쪽|좌측")


def read_cab(text: str) -> dict:
    t = text or ""
    apps, drop = [], []
    for m in _APPLIANCE.finditer(t):
        cat = _ALIASES[m[0]]
        if DROP.match(t, m.end()) or _EXCLUDE.match(t, m.end()):
            drop.append(cat)
        elif cat not in apps:
            apps.append(cat)
    named = re.search(r"(냉장고|김치\s*냉장고|오븐|식기세척기|식세기|와인|스타일러|세탁기|건조기)", t)
    other = None
    if OTHER_MODEL.search(t):
        cats = categories_in(t)
        other = cats[0] if cats else "any"
    elif named and re.search(r"다른", t):
        other = categories_in(t)[0] if categories_in(t) else "any"
    at = "right" if RIGHT.search(t) else "left" if LEFT.search(t) else None
    return {
        "apps": [c for c in apps if c not in drop], "drop": list(dict.fromkeys(drop)),
        "fill": next((k for k, rx in FILL_WORDS if rx.search(t)), None),
        "finish": next((k for k, rx in FINISH_WORDS if rx.search(t)), None),
        "at": at if at and _APPLIANCE.search(t) else None,  # '냉장고 오른쪽으로'처럼 가전과 같이 말할 때만
        "spaces": [k for k, rx in SPACE_WORDS if rx.search(t)],
        "save": bool(SAVE.search(t)), "restart": bool(RESTART.search(t)),
        "other_model": other,
    }


def categories_in(text: str) -> list[str]:
    """말에 나온 가전 종류 (빼자는 것도 포함)"""
    return list(dict.fromkeys(_ALIASES[m[0]] for m in _APPLIANCE.finditer(text or "")))


def says_anything(said: dict) -> bool:
    """맞춤장을 고치는 말이 하나라도 있나 (없으면 예전 하우니 길로)"""
    return bool(said["apps"] or said["drop"] or said["fill"] or said["finish"] or said["at"] or said["save"]
                or said["restart"] or said["other_model"])
