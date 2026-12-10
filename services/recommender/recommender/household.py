"""인원·면적 → 주방·거실 배치 기준 (docs/hauni-flow/PLAN.md 2-B).

- 기준값은 이 서비스 요청서(2-B)에 적힌 설계 규칙이다: 평수별 주방 형태, 통로 폭, 식탁 좌석 = 인원.
- 가전 용량(냉장고 L 등)은 여기서 정하지 않는다. LG 구매 가이드 인용이 있는 lifestyle.py만 쓴다.
- 실측·스캔 치수가 이 기준보다 앞선다 (배치 엔진이 실제 통로·벽 길이로 다시 판정한다).
- 순수 계산만 한다.
"""
from __future__ import annotations

import re
from typing import Optional

PYEONG_M2 = 3.3058          # 1평
SMALL_MAX, MID_MAX = 15, 25  # 평: 15평 이하 일자형(아일랜드 없음) · 16~25평 ㄱ자/반도형 · 26평 이상 ㄷ자/아일랜드
AISLE_MM, AISLE_TWO_MM = 900, 1200  # 주방 통로: 한 사람 · 두 사람이 같이 요리
SOFA_SEATS = {1: 2, 2: 2, 3: 3}      # 그 밖(4인 이상)은 4인용


def people_of(profile: dict) -> tuple[Optional[int], Optional[str]]:
    """온보딩 답에서 인원. 정확한 수(people_count)가 앞, 다음 '2인'·'4인 이상' 꼬리표."""
    n = profile.get("people_count")
    if isinstance(n, int) and n > 0:
        return n, "profile"
    m = re.match(r"(\d+)인", profile.get("people") or "")
    return (int(m.group(1)), "profile") if m else (None, None)


def pyeong(area_m2: Optional[float]) -> Optional[int]:
    return round(area_m2 / PYEONG_M2) if area_m2 else None


def layout_rule(py: Optional[int]) -> dict:
    """평수 → 주방 형태 순서. allowed 밖 형태는 고르지 않는다 (엔진이 그 형태만 만들 수 있으면 까닭을 붙여 보여 준다)."""
    if py is not None and py <= SMALL_MAX:
        return {"prefer": ["straight"], "allowed": ["straight", "galley"], "island": False,
                "why": f"{py}평이라 일자형, 아일랜드 없이"}
    if py is None or py <= MID_MAX:
        return {"prefer": ["l", "peninsula", "straight"], "allowed": ["l", "peninsula", "straight", "galley"], "island": False,
                "why": f"{py}평이라 ㄱ자·반도형" if py else "면적을 몰라 ㄱ자·반도형"}
    return {"prefer": ["u", "island", "l", "peninsula"], "allowed": ["u", "island", "l", "peninsula", "straight", "galley"], "island": True,
            "why": f"{py}평이라 ㄷ자·아일랜드"}


def default_kitchen(people: Optional[int]) -> list[str]:
    """살 주방 가전을 모를 때 빌트인 주방 기본: 냉장고·인덕션, 3인 이상은 설거지가 많아 식기세척기도 (요청서 2-B)"""
    return ["refrigerator", "dishwasher", "cooktop"] if (people or 0) >= 3 else ["refrigerator", "cooktop"]


def aisle_mm(cooks: int) -> int:
    return AISLE_TWO_MM if cooks >= 2 else AISLE_MM


def dining_seats(people: Optional[int]) -> int:
    """식탁 좌석 = 인원 (2인용부터, 짝수로 올림, 8인용까지)."""
    n = people or 2
    return max(2, min(8, n + n % 2))


def sofa_seats(people: Optional[int]) -> int:
    return SOFA_SEATS.get(people or 2, 4)


def basis_line(people: Optional[int], py: Optional[int], layout_ko: str, seats: int, *,
               people_src: Optional[str], area_src: Optional[str]) -> str:
    """카드에 보이는 근거 한 줄: '2인 · 24평 기준으로 ㄱ자형 + 2인 식탁을 골랐어요'."""
    head = " · ".join(x for x in (f"{people}인" if people else "", f"{py}평" if py else "") if x)
    line = f"{head} 기준으로 {layout_ko} + {seats}인 식탁을 골랐어요" if head else f"{layout_ko} + {seats}인 식탁을 골랐어요"
    notes = []
    if people is None:
        notes.append("가구원 수를 몰라 2인 기준")
    if py and area_src == "scan":
        notes.append("평수는 바닥 면적으로 추정")
    return line + (f" ({', '.join(notes)})" if notes else "")
