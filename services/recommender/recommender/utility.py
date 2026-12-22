"""전원·급배수 연결 판정 (docs/specs/utility-pins.md).

- 공간 배치 판정(fit/pose)과 따로 돌려준다. 이 모듈은 '설비'만 본다.
- 위치 확인(loc)과 연결 조건 확인(cond)은 따로 본다. 핀 하나 찍었다고 연결 조건을 통과시키지 않는다.
- 핀 상태: existing(기존 위치 확인) · estimated(기존 위치 추정) · candidate(신설·이설 후보).
  candidate는 어떤 경우에도 기존 설비로 보지 않는다.
- 식기세척기 호스는 입력한 실제 경로를 공식 호스 길이와 비교한다. 공식 값이 없으면 통과시키지 않는다.
  직선거리나 추정 핀만으로는 절대 통과시키지 않는다.
- 필수 항목 목록이 공식 자료로 다 정해지지 않았으면(complete=false) 비율을 만들지 않는다.
결과 상태: met(충족) · unmet(미충족) · site(현장 확인 필요) · na(해당 없음, 집계에서 뺀다).
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

NEEDS_FILE = Path(__file__).resolve().parents[3] / "data" / "catalog" / "utility_needs.json"

# 이 제품에 쓰일 핀을 고르는 거리 (제품 테두리에서). 앱이 '어느 핀이 이 제품 것인지' 짐작할 때만 쓴다.
# 공식 값이 아니고, 판정을 통과시키는 근거로 쓰지 않는다. 사용자가 핀을 제품에 직접 이으면(for_id) 거리를 안 본다.
NEAR_M = 1.0

KIND_KO = {"power": "콘센트", "water": "급수", "drain": "배수"}
NEED_KO = {"power": "전원", "water": "급배수", "drain": "급배수"}
STATUS_KO = {"met": "충족", "unmet": "미충족", "site": "현장 확인 필요", "na": "해당 없음"}
PIN_KO = {"existing": "기존 위치 확인", "estimated": "기존 위치 추정", "candidate": "신설·이설 후보"}
WORK_KO = {"add_outlet": "콘센트·회로 추가", "move_plumbing": "급배수관 신설", "relocate_plumbing": "급배수관 이설",
           "relocate_outlet": "콘센트 이설", "move_sink": "싱크대 위치 변경", "hose_extend": "호스 연결·연장"}
# 공사 묶음: 호스 연결·연장은 배관 공사가 아니고, 급배수관·싱크대 이동과 콘센트·회로 추가도 서로 다른 공사다
WORK_GROUP = {"add_outlet": "콘센트", "relocate_outlet": "콘센트", "move_plumbing": "급배수", "relocate_plumbing": "급배수",
              "move_sink": "싱크대", "hose_extend": "호스"}


@lru_cache(maxsize=1)
def _table() -> dict:
    return json.loads(NEEDS_FILE.read_text(encoding="utf-8"))


def needs_for(product: dict) -> dict:
    """제품 → {needs, hose, complete, missing, basis}. 모르는 종류는 전원만 보고 complete=false."""
    t = _table()
    row = t["categories"].get(product.get("category") or "")
    if row is None:
        return {"needs": ["power"], "hose": False, "complete": False,
                "missing": ["이 종류의 설치 연결 조건 공식 자료"], "basis": None}
    needs = list(row["needs"])
    complete, missing = bool(row.get("complete")), list(row.get("missing") or [])
    name = product.get("name") or ""
    if "water" not in needs and any(w in name for w in t.get("water_name_words", [])):
        needs.append("water")
        complete = False
        missing.append("급수 연결 조건 공식 값 (모델별)")
    hose = bool(row.get("hose"))
    if product.get("category") == "water_purifier" and product.get("needs_drain") is True:
        if "drain" not in needs:
            needs.append("drain")
        hose = True
        complete = False
        missing.append("모델별 배수 호스 실제 경로·허용 길이 확인")
    return {"needs": needs, "hose": hose, "complete": complete, "missing": missing,
            "basis": row.get("basis")}


def _edge_dist(xz, at: dict) -> float:
    """핀 → 제품 바닥 사각형 테두리까지 거리 (안이면 0)."""
    cx, cz = at["center_xz"]
    w, _, d = at.get("size_m") or (0.0, 0.0, 0.0)
    yaw = at.get("yaw_rad") or 0.0
    dx, dz = xz[0] - cx, xz[1] - cz
    # 제품 앞이 yaw 방향. 폭 축은 그와 직각
    fx, fz = math.cos(yaw), math.sin(yaw)
    along_d, along_w = dx * fx + dz * fz, -dx * fz + dz * fx
    ox, oz = max(0.0, abs(along_w) - w / 2), max(0.0, abs(along_d) - d / 2)
    return math.hypot(ox, oz)


ORDER = {"existing": 0, "estimated": 1, "candidate": 2}


def _pin_for(kind: str, at: dict, pins: list[dict]) -> dict | None:
    """이 제품에 쓰는 핀: 직접 이은 핀 → 가까운 핀(기존 확인 > 추정 > 후보, 같으면 가까운 순)."""
    mine = [p for p in pins if p.get("kind") == kind]
    pid = at.get("placement_id")
    linked = [p for p in mine if pid and p.get("for_id") == pid]
    near = linked or [p for p in mine if _edge_dist(p["xz"], at) <= NEAR_M]
    if not near:
        return None
    return min(near, key=lambda p: (ORDER.get(p.get("status"), 9), _edge_dist(p["xz"], at)))


def _item(code: str, label: str, status: str, why: str, pin: dict | None = None) -> dict:
    return {"code": code, "label": label, "status": status, "status_ko": STATUS_KO[status], "why": why,
            "pin_id": pin.get("pin_id") if pin else None, "pin_status": pin.get("status") if pin else None}


def _loc(kind: str, p: dict | None) -> dict:
    ko = KIND_KO[kind]
    if p is None:
        return _item(f"{kind}_loc", f"{ko} 위치", "site", f"{ko} 위치를 아직 표시하지 않았어요 (미확인)")
    st = p.get("status")
    if st == "existing":
        return _item(f"{kind}_loc", f"{ko} 위치", "met", f"기존 {ko} 위치를 확인했어요", p)
    if st == "estimated":
        return _item(f"{kind}_loc", f"{ko} 위치", "site", f"기존 {ko} 위치를 추정한 거라 현장에서 확인해야 해요", p)
    return _item(f"{kind}_loc", f"{ko} 위치", "unmet", f"신설·이설 후보만 있어요. 기존 {ko}가 아니라 공사가 필요해요", p)


def _cond(kind: str, p: dict | None, official_ok: bool) -> dict:
    ko = KIND_KO[kind]
    label = {"power": "전원 연결 조건 (회로·접지)", "water": "급수 연결 조건 (수전)", "drain": "배수 연결 조건"}[kind]
    if p is None:
        return _item(f"{kind}_cond", label, "site", f"{ko} 위치를 모르면 연결 조건도 확인할 수 없어요")
    if p.get("status") == "candidate":
        return _item(f"{kind}_cond", label, "unmet", "아직 없는 설비라 공사 뒤에 확인할 수 있어요", p)
    if not p.get("conn_checked"):
        return _item(f"{kind}_cond", label, "site", "위치만 표시했어요. 연결 조건은 아직 확인하지 않았어요", p)
    if not official_ok:
        return _item(f"{kind}_cond", label, "site", "확인했다고 표시했지만 비교할 공식 기준이 없어요 (공식 기준 추가 확인 필요)", p)
    return _item(f"{kind}_cond", label, "met", "연결 조건을 확인했어요", p)


def _hose(kind: str, p: dict | None, limit_mm: float | None) -> dict:
    ko = KIND_KO[kind]
    code, label = f"hose_{kind}", f"{ko} 호스 경로"
    if p is None or p.get("status") == "candidate":
        return _item(code, label, "site", f"연결할 기존 {ko} 위치가 없어 호스 경로를 볼 수 없어요", p)
    route = p.get("route") or {}
    length = route.get("length_m")
    if not isinstance(length, (int, float)) or length <= 0:
        return _item(code, label, "site", "실제 호스 경로를 입력하지 않았어요. 직선거리로는 판정하지 않아요", p)
    if limit_mm is None:
        return _item(code, label, "site", f"입력한 경로 {length:.2f} m · 모델별 호스 길이 공식 자료가 없어 비교하지 못했어요", p)
    if length * 1000 <= limit_mm:
        return _item(code, label, "met", f"입력한 경로 {length:.2f} m가 공식 호스 길이 {limit_mm:.0f} mm 안이에요", p)
    return _item(code, label, "unmet", f"입력한 경로 {length:.2f} m가 공식 호스 길이 {limit_mm:.0f} mm보다 길어요", p)


def summarize(items: list[dict], complete: bool) -> str:
    if not complete:
        return "공식 기준 추가 확인 필요"
    counted = [i for i in items if i["status"] != "na"]
    met = sum(1 for i in counted if i["status"] == "met")
    return f"필수 {len(counted)}항목 중 {met}항목 확인 완료"


def judge(product: dict, at: dict, pins: list[dict], hose_limit_mm: dict | None = None) -> dict:
    """제품 하나(자리 at)의 설비 판정. hose_limit_mm: {"water": mm, "drain": mm} 공식 값이 있을 때만."""
    n = needs_for(product)
    official_cond = n["complete"]
    used, out, work = {}, [], []
    for kind in n["needs"]:
        p = _pin_for(kind, at, pins)
        used[kind] = p
        out.append(_loc(kind, p))
        out.append(_cond(kind, p, official_cond))
        if n["hose"] and kind in ("water", "drain"):
            h = _hose(kind, p, (hose_limit_mm or {}).get(kind))
            out.append(h)
            if h["status"] == "unmet":  # 입력한 실제 경로가 공식 호스 길이보다 길 때만 (공식 값이 없으면 연장이라고도 하지 않는다)
                work.append("hose_extend")
        if p is not None and p.get("status") == "candidate":
            if kind == "power":
                work.append("relocate_outlet" if p.get("from_pin") else "add_outlet")
            else:
                work.append("relocate_plumbing" if p.get("from_pin") else "move_plumbing")
    if work:
        kind = "work"
    elif all(p is not None for p in used.values()):
        kind = "existing"
    else:
        kind = "unknown"
    return {"sku": product.get("sku"), "needs": n["needs"], "items": out, "complete": n["complete"],
            "missing": [] if n["complete"] else n["missing"], "summary": summarize(out, n["complete"]),
            "plan_kind": kind, "work": sorted(set(work)), "work_ko": [WORK_KO[w] for w in sorted(set(work))]}


def _marked(product: dict, at: dict, pins: list[dict]) -> tuple[list[str], list[str]]:
    """(근처에 표시한 핀이 없는 설비, 신설·이설 후보뿐인 설비). 추정 핀도 표시한 것으로 본다."""
    none, cand = [], []
    for kind in needs_for(product)["needs"]:
        p = _pin_for(kind, at, pins)
        if p is None:
            none.append(KIND_KO[kind])
        elif p.get("status") == "candidate":
            cand.append(KIND_KO[kind])
    return none, cand


def missing(product: dict, at: dict, pins: list[dict]) -> list[str]:
    """제품 판정을 설치 불가로 만드는 설비: 근처에 표시한 핀이 아예 없는 것 (지예 12-22). 후보 핀은 공사 필요라 넣지 않는다."""
    return _marked(product, at, pins)[0]


def warn_lines(product: dict, at: dict, pins: list[dict]) -> list[str]:
    """놓을 때 바로 띄우는 경고. 필요한 설비가 근처에 표시돼 있지 않거나 신설·이설 후보뿐일 때만."""
    none, cand = _marked(product, at, pins)
    out = []
    if none:  # 콘센트·급수·배수 모두 모음으로 끝나 조사는 '가'
        out.append(f"근처에 표시된 {'·'.join(none)}가 없어요. 영역·설비 창에서 찍어 두거나 현장에서 확인해 주세요")
    if cand:
        out.append(f"근처 {'·'.join(cand)}는 신설·이설 후보뿐이라 공사가 필요해요")
    return out


def headline(space_verdict: str | None, r: dict) -> str:
    """'공간 배치 가능 · 급배수 확인 필요'처럼 공간 판정과 설비 판정을 한 줄에 나눠 적는다."""
    space = {"fit": "공간 배치 가능", "conditional": "공간 배치 가능(조건부)", "no_fit": "공간 배치 어려움"}.get(
        space_verdict or "", "공간 확인 필요")
    if r["work"]:
        groups = list(dict.fromkeys(WORK_GROUP[w] for w in r["work"]))
        if groups == ["호스"]:
            return f"{space} · 호스 연결·연장 검토 필요"
        return f"{space} · {'·'.join(g for g in groups if g != '호스')} 공사 필요"
    open_needs = []
    for i in r["items"]:
        if i["status"] in ("met", "na"):
            continue
        k = i["code"].split("_")[0] if not i["code"].startswith("hose") else i["code"].split("_")[1]
        ko = NEED_KO[k]
        if ko not in open_needs:
            open_needs.append(ko)
    if open_needs:
        return f"{space} · {'·'.join(open_needs)} 확인 필요"
    if not r["complete"]:
        return f"{space} · 공식 기준 추가 확인 필요"
    return f"{space} · 연결 조건 확인 완료"


def default_hidden(r: dict, space_profile: dict | None) -> bool:
    """사용자가 '기존 연결점 그대로 사용'을 골랐으면 공사가 필요한 안은 기본 추천에서 뺀다."""
    return r["plan_kind"] == "work" and (space_profile or {}).get("utility") == "existing"
