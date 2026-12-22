"""배치안 고르기·설명 (docs/hauni-flow/LAYOUT_PLAN.md 5-2, 5-5, 5-6). 순수 계산이고 모델 판단을 부르지 않는다.

- 순서: 설치 → 못 가는 곳 → 좁은 곳은 늘 앞. 그 뒤 동선 묶음(작업 순서·걷는 거리)과 수납·작업대 묶음의 순서만
  고객이 고른 우선에 따라 바뀐다. 사진 요청은 설치와 접근 가능성을 확인한 뒤 구도·마감으로 순위를 정한다.
- 걷는 거리 1 m, 수납 50 L, 작업대 300 mm보다 작은 차이는 같은 칸으로 본다. 그래야 뒤 묶음이 순서에 쓰인다 (프로젝트 계획값).
- 처음에 보이는 것은 최대 3개: 주 추천, 설비 유지안, 편의 개선안(주 추천이 덜 본 쪽이 더 나은 안: 수납 우선안 또는 동선 우선안).
  서로 다른 배치(벽 역할·가전 순서·아일랜드 유무)여야 하고,
  역할에 맞는 안이 없으면 다른 배치로 채우되 억지로 만들지 않는다.
- 설명은 계산값에서만 만든다. 권장 통로 폭(data/rules/builtin_layout.json advice)은 안내에만 쓰고 후보를 떨어뜨리지 않는다.
"""
from __future__ import annotations

import json
import math

from .assembly import RULES_PATH

WALK_STEP_M, STORAGE_STEP_L, PREP_STEP_MM = 1.0, 50.0, 300.0
ROLE_KO = {"main": "주 추천", "keep": "설비 유지안", "better": "편의 개선안", "other": "다른 배치"}
LAYOUT_KO = {"straight": "일자형", "l": "ㄱ자형", "u": "ㄷ자형", "galley": "11자형", "island": "아일랜드형", "peninsula": "반도형"}
CONSTRUCTION_KO = {"keep": "기존 설비 그대로", "furniture": "가구 변경만", "utilities": "전기·급배수 변경 검토"}
ADVICE = json.loads(RULES_PATH.read_text(encoding="utf-8")).get("advice") or {}


def _n(value, digits=0) -> str:
    return f"{value:,.{digits}f}"


def arrangement(c: dict) -> tuple:
    """배치의 뼈대: 벽마다 가전 순서 + 아일랜드. 수납장 수나 몇 cm 차이는 넣지 않는다.
    식기세척기가 싱크 왼쪽인지 오른쪽인지는 같은 배치로 본다 (둘 중 나은 쪽만 앞에 보이게)."""
    walls = []
    for w in c.get("_walls") or c.get("walls") or []:
        order = [(m["role"], m.get("sku")) for m in w.get("modules") or []
                 if m.get("tier", "base") == "base" and (m["role"] in ("sink", "dishwasher", "cooktop") or m["role"] == "tall" and m.get("sku"))]
        for i in range(len(order) - 1):
            if {order[i][0], order[i + 1][0]} == {"sink", "dishwasher"}:
                order[i:i + 2] = sorted(order[i:i + 2], reverse=True)
        if order or not w.get("modules"):
            walls.append((w["wall_id"], tuple(order) or tuple(sorted(w.get("roles") or []))))
    spec = c.get("spec") or {}
    return (tuple(sorted(walls)), bool(c.get("island")), spec.get("island_function"), c.get("layout") == "peninsula",
            spec.get("island_order"))


def _movement(c: dict) -> dict:
    return (c.get("assessment") or {}).get("movement") or {}


def _walk(c: dict) -> float:
    m = _movement(c)
    return (m.get("length_m") or 0) + (m.get("operation_length_m") or 0)


def _status(c: dict) -> str:
    return ((c.get("assessment") or {}).get("installation") or {}).get("status") or "check"


def _passage(c: dict) -> tuple:
    m = _movement(c)
    return ({"pass": 0, "check": 1, "blocked": 2}[_status(c)], (m.get("unreachable") or 0) + (m.get("operation_unreachable") or 0),
            (m.get("narrow_count") or 0) + (m.get("operation_narrow_count") or 0))


def _flow(c: dict) -> tuple:
    return (_movement(c).get("sequence_penalty") or 0, math.floor(_walk(c) / WALK_STEP_M))


def _room(c: dict) -> tuple:
    m = c.get("_m") or {}
    return (-math.floor((m.get("storage_l") or 0) / STORAGE_STEP_L), -math.floor((m.get("prep_mm") or 0) / PREP_STEP_MM))


def order_key(c: dict, priority: str | None = None, settled: bool = False) -> tuple:
    """작은 값이 앞. priority: 'flow'(기본) | 'storage'.
    settled: 설비를 그대로 쓰기로 한 요청. 설치·통행이 같으면 표시한 기존 설비를 쓰는 안을 먼저 본다."""
    groups = _room(c) + _flow(c) if priority == "storage" else _flow(c) + _room(c)
    aesthetics = ((c.get("assessment") or {}).get("aesthetics") or {}).get("score") or 0
    # 냉장고와 김치냉장고는 붙여 두는 쪽을 먼저 본다 (강제는 아님): 보관 구역을 나눈 안은 같은 조건에서 뒤
    # 주방 전체 재배치: 설치·통로·동선(걸음 수 구간)·수납이 비슷하면 기존 물건을 덜 옮기는 안이 앞 (kitchen_rearrange.with_moves_rank)
    moved = (c.get("_moved", 0),) if c.get("_rearrange") else ()
    status, unreachable, narrow = _passage(c)
    photo_match = c.get("_photo_match")
    if photo_match and photo_match.get("source") == "kitchen_vision":
        photo_island = -1 if status < 2 and c.get("_photo_island_first") else status
        return (photo_island, 0, 0, _utility(c) if settled else 0, -photo_match["score"], unreachable + narrow,
                *groups, *moved, bool((c.get("spec") or {}).get("storage_split")),
                round(_walk(c), 2), -(c.get("layout_reference") or {}).get("score", 0), -aesthetics, c["id"])
    return (status, unreachable, 0 if photo_match else narrow, _utility(c) if settled else 0,
            -photo_match["score"] if photo_match else -c.get("_photo_similarity", 0), narrow, *groups, *moved,
            bool((c.get("spec") or {}).get("storage_split")),
            round(_walk(c), 2), -(c.get("layout_reference") or {}).get("score", 0), -aesthetics, c["id"])


def _utility(c: dict) -> int:
    return {"existing": 0, "work": 2}.get((c.get("_home") or {}).get("kind"), 1)


def facts(c: dict) -> dict:
    """안 하나의 계산값. 문장(text)은 이 값으로만 만든다."""
    m, mv = c.get("_m") or {}, _movement(c)
    home = c.get("_home") or {}
    routes = [r for k in ("work_routes", "operation_routes") for r in mv.get(k) or []] or list(mv.get("entry_routes") or [])
    widths = [r["min_width_m"] for r in routes if r.get("reachable") and r.get("min_width_m") is not None]
    checks = sum(x.get("status") == "check" for x in ((c.get("assessment") or {}).get("installation") or {}).get("checks") or [])
    walk, storage, prep = round(_walk(c), 1), round(m.get("storage_l") or 0), round((m.get("prep_mm") or 0) / 10) * 10
    narrow = (mv.get("narrow_count") or 0) + (mv.get("operation_narrow_count") or 0)
    unreachable = (mv.get("unreachable") or 0) + (mv.get("operation_unreachable") or 0)
    works = list(dict.fromkeys(home.get("works") or []))
    out = {"walk_m": {"value": walk, "text": f"걷는 거리 합계 {_n(walk, 1)} m"},
           "prep_mm": {"value": prep, "text": f"빈 작업대 길이 {_n(prep)} mm"},
           "storage_l": {"value": storage, "text": f"수납 {_n(storage)} L"},
           "narrow": {"value": narrow, "text": f"폭 900 mm 미만 구간 {narrow}곳" if narrow else "폭 900 mm 미만 구간 없음"},
           "unreachable": {"value": unreachable, "text": f"연결되지 않는 경로 {unreachable}개" if unreachable else "모든 작업 지점에 갈 수 있음"},
           "checks": {"value": checks, "text": f"설치 전 확인할 것 {checks}개" if checks else "추가 확인 항목 없음"},
           "work": {"value": works, "text": "필요한 공사: " + "·".join(works) if works
                    else "표시한 기존 설비를 그대로 써요" if home.get("kind") == "existing" else "설비 위치를 표시하지 않아 공사 여부는 확인이 필요해요"}}
    if widths:
        mm = round(min(widths) * 1000)
        out["min_width_mm"] = {"value": mm, "text": f"가장 좁은 통로 {_n(mm)} mm"}
    aisle = (c.get("island") or {}).get("aisle_mm") if isinstance(c.get("island"), dict) else None
    if aisle:
        out["island_aisle_mm"] = {"value": round(aisle), "text": f"아일랜드 둘레 통로 {_n(aisle)} mm"}
    return out


def advice(f: dict) -> list[dict]:
    """권장값보다 좁은 곳 안내. 후보를 떨어뜨리는 기준이 아니다 (팀 제안값)."""
    out = []
    for key, rule, what in (("min_width_mm", "work_aisle_one_cook", "한 사람 작업 통로"), ("island_aisle_mm", "island_aisle", "아일랜드 둘레 통로")):
        want, got = ADVICE.get(rule), (f.get(key) or {}).get("value")
        if want and got is not None and got < want:
            out.append({"code": rule, "origin": "proposal", "label": f"{f[key]['text']}: {what} 권장 {_n(want)} mm보다 좁아요 (권장값이라 추천에서 빼지는 않았어요)"})
    return out


def _change(c: dict) -> tuple:
    home = c.get("_home") or {}
    return (len(set(home.get("works") or [])), _utility(c), len(c.get("replaces") or []), len(c.get("clears") or []), len(home.get("moves") or []))


def _delta(value: float, unit: str, digits=0) -> str:
    return f"{'+' if value > 0 else '−'}{_n(abs(value), digits)} {unit}"


def compare(c: dict, main: dict) -> list[str]:
    """주 추천과의 차이 (계산값)."""
    a, b = facts(c), facts(main)
    out = []
    for key, label, unit, digits, least in (("walk_m", "걷는 거리", "m", 1, 0.1), ("storage_l", "수납", "L", 0, 10), ("prep_mm", "빈 작업대", "mm", 0, 50)):
        d = a[key]["value"] - b[key]["value"]
        if abs(d) >= least:
            out.append(f"주 추천보다 {label} {_delta(d, unit, digits)}")
    return out


def _kept(c: dict, main: dict) -> str:
    def say(x):
        home, n = x.get("_home") or {}, len(x.get("replaces") or [])
        works = home.get("works") or []
        return f"바꾸는 기존 장 {n}곳, " + ("공사 " + "·".join(dict.fromkeys(works)) if works
                                        else "표시한 기존 설비 사용" if home.get("kind") == "existing" else "설비 위치 확인 필요")
    return f"기존 것을 더 남겨요: {say(c)} (주 추천: {say(main)})"


def choose(cands: list[dict], priority: str | None = None, limit: int = 3, settled: bool = False) -> tuple[list[dict], int]:
    """돌려줌: (앞에 보일 안 + 나머지, 앞에 보일 수). 설치 불가 안은 뺀다. 입력은 바꾸지 않는다."""
    ok = sorted((c for c in cands if not c.get("blocking") and _status(c) != "blocked"), key=lambda c: order_key(c, priority, settled))
    if not ok:
        return [], 0
    main = ok[0]
    first = "수납·작업대를" if priority == "storage" else "동선을"
    fm = facts(main)
    photo_ranked = bool(main.get("_photo_match"))
    vision_match = (main.get("_photo_match") or {}).get("source") == "kitchen_vision"
    comparison = ("가전 설치 이격과 문 열림을 확인한 안 중 사진의 배치와 마감에 가까워요" if vision_match
                  else "설치와 접근을 확인한 안 중 사진의 구도와 마감에 가까워요" if photo_ranked or main.get("_photo_similarity")
                  else f"{first} 먼저 비교한 순서에서 가장 앞이에요")
    picked = [(main, "main", [comparison, fm["walk_m"]["text"], fm["storage_l"]["text"] + " · " + fm["prep_mm"]["text"]])]
    used = {arrangement(main)}

    def others():
        return [c for c in ok if arrangement(c) not in used]
    rest = others()
    if rest and not photo_ranked:  # 설비 유지안: 주 추천보다 기존 것을 덜 바꾸는 안
        k = min(rest, key=lambda c: (_change(c), order_key(c, priority, settled)))
        if _change(k) < _change(main):
            picked.append((k, "keep", [_kept(k, main)] + compare(k, main)))
            used.add(arrangement(k))
    other_priority = "flow" if priority == "storage" else "storage"
    measure = _flow if priority == "storage" else _room
    better = [c for c in others() if _passage(c) == _passage(main) and any(x < y for x, y in zip(measure(c), measure(main)))]
    if better and len(picked) < limit and not photo_ranked:  # 편의 개선안: 설치·통행은 같은 수준이고 다른 쪽(수납·작업대 또는 동선)이 더 나은 안
        b = min(better, key=lambda c: order_key(c, other_priority))
        picked.append((b, "better", [("동선이" if priority == "storage" else "수납·작업대가") + " 주 추천보다 나은 안이에요"] + compare(b, main)))
        used.add(arrangement(b))
    if main["layout"] == "straight" and len(picked) < limit and not photo_ranked:
        wall = (main.get("spec") or {}).get("walls") or []
        if len(wall) == 1 and {"sink", "cooktop"} <= set(wall[0]["roles"]):
            def alternate_order(c):
                other = (c.get("spec") or {}).get("walls") or []
                return (c["layout"] == "straight" and len(other) == 1 and other[0]["wall_id"] == wall[0]["wall_id"]
                        and bool(other[0].get("cooktop_first")) != bool(wall[0].get("cooktop_first"))
                        and _passage(c) == _passage(main))

            if not any(alternate_order(c) for c, _, _ in picked[1:]):
                alternative = next((c for c in others() if alternate_order(c)), None)
                if alternative:
                    picked.append((alternative, "other", ["같은 벽에서 세척과 조리 위치를 바꾼 안이에요"] + compare(alternative, main)))
                    used.add(arrangement(alternative))
    for c in ok:  # 남은 자리는 서로 다른 배치로 (같은 배치의 수납만 다른 안은 넣지 않는다)
        if len(picked) >= limit:
            break
        if arrangement(c) not in used:
            picked.append((c, "other", [f"형태: {LAYOUT_KO.get(c.get('layout'), c.get('layout'))}"] + compare(c, main)))
            used.add(arrangement(c))
    better = "동선 우선안" if priority == "storage" else "수납 우선안"
    top = [{**c, "pick": {"role": role, "role_ko": better if role == "better" else ROLE_KO[role], "why": why,
                          "verification": "checked" if _status(c) == "pass" else "conditional"}} for c, role, why in picked]
    ids = {c["id"] for c in top}
    return top + [c for c in ok if c["id"] not in ids], len(top)


def conflicts(*, scope: str, appliances: list[str], why: list[str], partial: list[list[str]], work: int, cleared: int, blocked: int,
              construction: str | None, walls_limited: bool) -> dict:
    """배치안이 하나도 없을 때: 함께는 만족할 수 없는 조건과, 하나를 바꾸면 되는 길. verified=False는 계산해 보지 않은 제안이다."""
    place = "이 벽" if scope == "wall" else "이 주방"
    conditions = [f"고른 가전 {len(appliances)}대 ({', '.join(appliances)})"] if appliances else []
    conditions.append(f"{place}의 쓸 수 있는 구간" + (f": {why[0]}" if why else ""))
    if blocked:
        conditions.append("지금 자리를 유지하는 기존 가전")
    if work and construction in ("keep", "furniture"):
        conditions.append(f"공사 범위: {CONSTRUCTION_KO[construction]}")
    relax = []
    for gone in list(dict.fromkeys(tuple(g) for g in partial))[:3]:
        relax.append({"kind": "drop", "verified": True, "label": f"{', '.join(gone)}{'을' if _batchim(gone[-1]) else '를'} 빼면 놓을 수 있어요"})
    if blocked:
        relax.append({"kind": "move", "verified": True,
                      "label": f"유지하기로 한 기존 가전을 '설계 안에서 이동 허용'으로 바꾸면 놓을 수 있는 안이 있어요 (그 자리와 겹친 안 {blocked}개)"})
    if work:
        relax.append({"kind": "construction", "verified": True,
                      "label": f"공사 범위를 '{CONSTRUCTION_KO['utilities']}'로 바꾸면 {work}개 안이 있어요 (공사가 되는지는 현장 확인이 필요해요)"})
    if cleared:
        relax.append({"kind": "clear", "verified": True, "label": f"벽 앞 스캔 가구를 치우면 {cleared}개 안이 있어요"})
    if scope == "wall":
        relax.append({"kind": "scope", "verified": False, "label": "벽 한 면 대신 주방 전체로 범위를 넓혀 보세요"})
    if walls_limited:
        relax.append({"kind": "walls", "verified": False, "label": "쓰지 않기로 한 벽을 다시 켜 보세요"})
    if not any(r["verified"] for r in relax):
        relax.append({"kind": "model", "verified": False, "label": "폭이 더 좁은 모델로 바꿔 보세요 (가전은 자동으로 빼거나 바꾸지 않아요)"})
    return {"conditions": conditions, "relax": relax,
            "message": " + ".join(c.split(":")[0].split(" (")[0] for c in conditions) + "은 함께 만족할 수 없어요. 아래 중 하나를 바꾸면 됩니다."}


def _batchim(word: str) -> bool:
    last = ord(word[-1]) - 0xAC00 if word else -1
    return 0 <= last < 11172 and last % 28 != 0
