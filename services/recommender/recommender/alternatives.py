"""배치 불가·조건부 제품의 대안 추천 (docs/specs/fit-rules.md '대안 추천').

고객이 놓은 제품이 불가(no_fit)나 조건부(conditional)일 때만, 같은 종류 제품을 같은 자리·방향에서 다시 판정해
들어가는 것을 고르고 줄 세운다. 판정은 넘겨받은 judge가 하고(자유 배치 판정 그대로), 이 모듈은 고르기·순서·까닭 문장만 맡는다.

순서: 들어가는지(적합 > 조건부) → 원래 문제를 몇 개 풀었는지 → 설치 형태 → 용량 → 가격 → 색.
적합이면 추천하지 않고, 판정 불가면 추천 대신 모자란 정보를 먼저 묻는다. 순수 Python.
"""
from __future__ import annotations

from typing import Callable, Iterable, Optional

from core.models import Product

from .finder import color_group

LIMIT = 3
_RANK = {"fit": 0, "conditional": 1}
_LABEL = {"fit": "적합", "conditional": "조건부", "no_fit": "불가", "unknown": "판정 불가"}
_FORM_KO = {"built_in": "빌트인", "built_in_look": "빌트인 핏", "freestanding": "일반형"}

# 판정 까닭 → 어떤 성질을 바꾸면 풀리는지
CAUSE = {
    "hits_wall": "footprint", "overlaps_object": "footprint", "overlaps_placement": "footprint", "outside_room": "footprint",
    "tight": "footprint", "door_blocked": "footprint", "surface_overhang": "footprint",
    "ceiling_low": "height", "ceiling_tight": "height", "covers_window": "height",
    "clearance_blocked": "clearance",
    "front_blocked": "front", "passage_narrow": "front", "door_swing_assumed": "front",
    "needs_wall": "mount", "needs_counter": "mount",
    "entry_narrow": "entry",
}
UTILITY = "utility"  # 전원·급배수가 기존 설비로 안 되는 것 (공사가 필요함)

Judge = Callable[[Product], dict]
Utility = Callable[[Product], Optional[dict]]


def _problems(reasons: Iterable[dict]) -> list[dict]:
    return [r for r in reasons if r.get("verdict") in ("no_fit", "conditional")]


def _capacity(p: Product) -> Optional[float]:
    v = p.options.get("capacity_l")
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _color(p: Product) -> Optional[str]:
    o = p.cmf_options[0] if p.cmf_options else None
    return color_group(o.color, o.hex_approx) if o else None


def _ratio(a: Optional[float], b: Optional[float]) -> float:
    """b 대비 a가 얼마나 다른지 (모르면 가장 멀게)."""
    if a is None or not b:
        return 1.0
    return abs(a - b) / b


def _clear_total(p: Product) -> float:
    c = p.clearance_mm
    side = c.side_total if c.side_total is not None else (c.lateral("left") or 0) + (c.lateral("right") or 0)
    return side + (c.top or 0) + (c.back or 0)


def _diff(base: Product, c: Product) -> dict:
    bd, cd = base.product_dims_mm, c.product_dims_mm
    dim = lambda a, b: None if a is None or b is None else round(a - b)  # noqa: E731
    bp, cp, bc, cc = base.price_krw, c.price_krw, _capacity(base), _capacity(c)
    return {"price_krw": None if bp is None or cp is None else cp - bp,
            "price_pct": None if not bp or cp is None else round((cp - bp) / bp * 100),
            "capacity_l": None if bc is None or cc is None else round(cc - bc, 1) if (cc - bc) % 1 else int(cc - bc),
            "w_mm": dim(cd.w, bd.w), "h_mm": dim(cd.h, bd.h), "d_mm": dim(cd.d, bd.d)}


def _utility_lines(u: Optional[dict]) -> tuple[list[str], list[str]]:
    """(추천 이유, 남은 확인) 전원·급배수 문장."""
    if not u:
        return [], []
    items = {i["code"]: i["status"] for i in u.get("items") or []}
    good, left = [], []
    if "power" in (u.get("needs") or []) and items.get("power_loc") == "met":
        good.append("현재 콘센트 위치를 사용할 수 있어요.")
    if any(items.get(f"{k}_loc") in ("site", "unmet") for k in ("water", "drain") if k in (u.get("needs") or [])):
        left.append("급배수 연결은 현장 확인이 필요해요.")
    if u.get("plan_kind") == "work":
        left.append("이 자리에서는 " + ", ".join(u.get("work_ko") or ["설비 공사"]) + "가 필요해요.")
    return good, left


def _dims_lines(base: Product, c: Product, causes: set[str], fits: bool) -> list[str]:
    bd, cd = base.product_dims_mm, c.product_dims_mm
    axes = []
    if causes & {"footprint", "entry"}:
        axes += [("폭이", "작아", cd.w, bd.w), ("깊이가", "얕아", cd.d, bd.d)]
    if "height" in causes:
        axes.append(("높이가", "낮아", cd.h, bd.h))
    tail = " 현재 공간에 배치할 수 있어요." if fits else "요."
    return [f"선택한 제품보다 {word} {round(b - a)}mm {adj}{tail}"
            for word, adj, a, b in axes if a is not None and b is not None and b > a]


def _reason_lines(base: Product, c: Product, causes: set[str], fits: bool, diff: dict) -> list[str]:
    out = _dims_lines(base, c, causes, fits)
    if "clearance" in causes and (gap := _clear_total(base) - _clear_total(c)) > 0:
        out.append(f"필요한 설치 여유(옆·위·뒤)가 {round(gap)}mm 적어요.")
    if "front" in causes and base.door_swing_mm is not None and c.door_swing_mm is not None \
            and (gap := base.door_swing_mm - c.door_swing_mm) > 0:
        out.append(f"문 열림 공간이 {round(gap)}mm 적게 필요해요.")
    if "mount" in causes and c.install_type != base.install_type:
        out.append(f"설치 형태가 {_FORM_KO[c.install_type]}이라 이 자리에 놓을 수 있어요.")
    cap, pct = diff["capacity_l"], diff["price_pct"]
    cap_t = None if cap is None else "용량은 같" if cap == 0 else f"용량은 {abs(cap)}L {'작' if cap < 0 else '크'}"
    price_t = None if pct is None else "가격은 같아요." if pct == 0 else f"가격은 {abs(pct)}% {'낮아요' if pct < 0 else '높아요'}."
    if cap_t and price_t:
        out.append(f"{cap_t}고 {price_t}")
    elif cap_t:
        out.append(f"{cap_t}아요." if cap else "용량은 같아요.")
    elif price_t:
        out.append(price_t)
    return out


def _summary(p: Product) -> dict:
    d = p.product_dims_mm
    return {"sku": p.sku, "name": p.name, "category": p.category, "install_type": p.install_type,
            "price_krw": p.price_krw, "capacity_l": _capacity(p), "dims_mm": {"w": d.w, "h": d.h, "d": d.d},
            "color": p.cmf_options[0].color if p.cmf_options else None, "demo_only": p.demo_only}


def _candidates(base: Product, pool: Iterable[Product]) -> list[Product]:
    out = []
    for c in pool:
        d = c.product_dims_mm
        if c.sku == base.sku or c.category != base.category or not c.on_sale or None in (d.w, d.h, d.d):
            continue
        out.append(c)
    return out


def recommend_alternatives(base: Product, base_check: dict, pool: Iterable[Product], judge: Judge,
                           utility: Optional[Utility] = None, family_of: Optional[Callable[[str], Optional[str]]] = None,
                           limit: int = LIMIT) -> dict:
    """base_check: 지금 자리의 판정 {"verdict", "reasons"}. judge(제품) → 같은 자리 판정 {"verdict", "reasons", "pose"}.
    utility(제품) → 그 자리의 전원·급배수 판정(recommender.utility.judge 결과) 또는 None.
    family_of(sku) → 색만 다른 묶음 id. 한 묶음에서 하나만 추천한다."""
    verdict = base_check.get("verdict")
    reasons = base_check.get("reasons") or []
    head = {"base": _summary(base), "base_verdict": verdict, "base_checks": [r["label"] for r in _problems(reasons)]}
    if verdict == "fit":
        return {**head, "status": "not_needed", "items": [], "message": "지금 자리에 설치할 수 있어서 대안이 필요 없어요."}
    if verdict not in ("no_fit", "conditional"):
        missing = [r["label"] for r in reasons if r.get("verdict") == "unknown"]
        return {**head, "status": "need_info", "items": [], "missing": missing,
                "message": "추천 전에 모자란 정보를 먼저 넣어 주세요: 공간 치수, 전원·급배수 위치"}

    problems = {r["code"] for r in _problems(reasons)}
    base_u = utility(base) if utility else None
    if base_u and base_u.get("plan_kind") == "work":
        problems.add(UTILITY)
    causes = {CAUSE[c] for c in problems if c in CAUSE}
    allowed = {"fit"} if verdict == "conditional" else {"fit", "conditional"}

    scored = []
    for c in _candidates(base, pool):
        r = judge(c)
        if r.get("verdict") not in allowed:
            continue
        u = utility(c) if utility else None
        left_codes = {x["code"] for x in _problems(r.get("reasons") or [])}
        if u and u.get("plan_kind") == "work":
            left_codes.add(UTILITY)
        resolved = sorted(problems - left_codes)
        diff = _diff(base, c)
        fits = r["verdict"] == "fit"
        good_u, left_u = _utility_lines(u)
        item = {**_summary(c), "verdict": r["verdict"], "label": _LABEL[r["verdict"]], "pose": r.get("pose"),
                "diff": diff, "resolved": resolved,
                "reasons": _reason_lines(base, c, causes, fits, diff) + good_u,
                "remaining": [x["label"] for x in _problems(r.get("reasons") or [])] + left_u}
        key = (_RANK[r["verdict"]], -(len(resolved) / len(problems)) if problems else 0,
               0 if c.install_type == base.install_type or "mount" in causes else 1,
               _ratio(_capacity(c), _capacity(base)), _ratio(c.price_krw, base.price_krw),
               0 if _color(c) == _color(base) else 1, c.sku)
        scored.append((key, item))

    items, seen = [], set()
    for _, it in sorted(scored, key=lambda kv: kv[0]):
        # 색만 다른 제품은 하나만: 묶음 id, 그리고 묶음이 갈려 있어도 크기·설치 형태가 같으면 같은 것으로 본다
        d = it["dims_mm"]
        keys = {("shape", d["w"], d["h"], d["d"], it["install_type"]),
                ("family", (family_of(it["sku"]) if family_of else None) or it["sku"])}
        if keys & seen:
            continue
        seen |= keys
        items.append(it)
        if len(items) >= limit:
            break
    if not items:
        msg = "이 자리에 들어가는 같은 종류 제품을 찾지 못했어요. 자리를 옮기거나 가구를 치워 보세요."
    elif verdict == "no_fit":
        msg = "지금 자리에는 놓을 수 없어요. 같은 자리에 들어가는 비슷한 제품이에요."
    else:
        msg = "지금 제품은 설치 전에 확인할 것이 있어요. 여유가 더 있는 제품이에요."
    return {**head, "status": "recommend", "items": items, "message": msg}
