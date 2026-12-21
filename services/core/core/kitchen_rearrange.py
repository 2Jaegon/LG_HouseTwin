"""하우니 주방 전체 재배치: 이동을 허용한 기존 가전 중 지금 옮기면 안 되는 것을 가르고, 옮긴 기존 물건 수를 순위에 쓴다.

배치·설치 판정과 결과 카드 네 묶음(service_plans._review_summary)은 여기서 하지 않는다.
"""
from __future__ import annotations

from recommender.kitchen_install import CONFIRMED

# 새 자리의 연결을 확인해야 옮길 수 있는 가전. 값: (확인할 현장 항목들, 보류 까닭)
CONNECTED = {
    "dishwasher": (("dishwasher_connections",),
                   "급배수·전원 연결 가전이라 새 자리의 급배수 연결을 확인하기 전에는 현재 자리에 둬요"),
    "cooktop": (("cooktop_power",),
                "전용 전원 연결 가전이라 새 자리의 전원 용량·배선을 확인하기 전에는 현재 자리에 둬요"),
    "water_purifier": (("sink_supply", "sink_drain"),
                       "급배수 연결 가전이라 새 자리의 급수·배수 연결을 확인하기 전에는 현재 자리에 둬요"),
}
BUILT_IN = "기존 장에 설치된 빌트인 가전이라 분리·이동 가능 여부를 확인하기 전에는 현재 자리에 둬요"


def hold_reason(category: str | None, placement: dict, site_checks: dict) -> str | None:
    """'설계 안에서 이동 허용'을 골라도 지금은 옮기지 않을 까닭. 옮겨도 되면 None."""
    if placement.get("in_cab"):
        return BUILT_IN
    rule = CONNECTED.get(category or "")
    # 설치 판정(kitchen_install._site)과 같은 기준: 실측·현장 확인값만 확인으로 본다 (스캔 짐작은 아님)
    if rule and not all((site_checks.get(key) or {}).get("state") == "ok"
                        and (site_checks.get(key) or {}).get("origin") in CONFIRMED for key in rule[0]):
        return rule[1]
    return None


def with_moves_rank(candidate) -> None:
    """'옮길 기존 물건 수'를 표시한다. plan_select.order_key가 설치·통로·동선·수납이 비슷한 안끼리만 덜 옮기는 안을 앞에 둔다.
    rank_key는 바꾸지 않는다: 일부·공사안과 같은 길이로 비교되기 때문이다."""
    if candidate.get("_rearrange"):
        return
    candidate["_rearrange"] = True
    candidate["_moved"] = len((candidate.get("furniture_changes") or {}).get("moves") or [])
