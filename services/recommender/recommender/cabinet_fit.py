"""맞춤장 안에 넣은 LG 가전을 LGE.COM 공식 설치 기준과 견준다 (docs/specs/builtin-kitchen.md).

- 기준은 data/catalog/install_rules.json에 모델별로 적힌 것만 쓴다. 같은 카테고리의 다른 모델 값으로 채우지 않는다.
- 장 안쪽 치수(cabinet.interior)만 본다. 측판·뒷판 두께는 거기서 이미 빠졌다.
- 결과 네 가지: fit 적합 · conditional 조건부 · no_fit 불가 · unknown 판정 불가.
  공식 기준이 없거나 필요한 실측값이 없으면 판정 불가. 단, 아는 본체 치수가 장을 초과하면 불가다. '적합'은 검사한 범위 기준이다.
- 3D 문 열림 간섭(근사)은 여기서 보지 않는다. 화면이 따로 계산해 따로 보여 준다 (apps/web/js/cabinet.js).
"""
from __future__ import annotations

import json
from pathlib import Path

from core.models import Product

from .cabinet import interior
from .door_clearance import door_front_check, dishwasher_installation_checks

RULES_PATH = Path(__file__).resolve().parents[3] / "data" / "catalog" / "install_rules.json"
AXES = {"w": "폭", "h": "높이", "d": "깊이"}
SOURCE_KO = {"designed": "설계값", "measured": "실측값", "scanned": "스캔값"}
VERDICT_KO = {"fit": "적합", "conditional": "조건부", "no_fit": "불가", "unknown": "판정 불가"}
_RANK = {"fit": 0, "conditional": 1, "unknown": 2, "no_fit": 3}
FLUSH_MM = 1  # 이 안이면 정면이 장과 맞는다


class Rules:
    def __init__(self, data: dict):
        self._rules = data["rules"]
        self._by_sku = {}
        for r in self._rules:
            for sku in r["applies_to"]:
                if sku in self._by_sku:
                    raise ValueError(f"{sku}에 기준이 둘: {self._by_sku[sku]['id']}, {r['id']}")
                self._by_sku[sku] = r

    def get(self, sku: str | None) -> dict | None:
        return self._by_sku.get(sku or "")

    def all(self) -> list[dict]:
        return list(self._rules)


def load_rules(path: Path = RULES_PATH) -> Rules:
    return Rules(json.loads(Path(path).read_text(encoding="utf-8")))


def _r(v: float | None):
    return None if v is None else int(round(v))


def _worst(vs) -> str:
    return max(vs, key=_RANK.get, default="fit")


def _axis(a: str, spec: dict, have, source: str) -> dict:
    ok = [b for b in spec["bands"] if b["verdict"] != "no_fit"]
    lo = min(b["lo"] for b in ok)
    his = [b.get("hi") for b in ok]
    hi = None if any(h is None for h in his) else max(his)
    need_text = f"{_r(lo):,}~{_r(hi):,}" if hi is not None else f"{_r(lo):,} 이상"
    out = {"axis": a, "label": AXES[a], "need_mm": _r(lo), "need_text": need_text, "recommend_mm": _r(spec.get("recommend")),
           "have_mm": _r(have), "short_mm": 0, "over_mm": 0, "source": source, "source_ko": SOURCE_KO[source], "basis": spec["basis"],
           "note": ""}
    if have is None:
        return {**out, "verdict": "unknown", "short_mm": None, "note": f"{AXES[a]} 실측값이 없어요"}
    band = next((b for b in spec["bands"] if b["lo"] <= have and (b.get("hi") is None or have < b["hi"])), None)
    if band:
        return {**out, "verdict": band["verdict"], "note": band.get("note", ""),
                "over_mm": _r(have - band["lo"]) if band["verdict"] == "no_fit" and hi is not None else 0}
    if have < lo:
        return {**out, "verdict": "no_fit", "short_mm": _r(lo - have), "note": f"{AXES[a]}이 {_r(lo - have):,} mm 부족해요"}
    return {**out, "verdict": "no_fit", "over_mm": _r(have - hi), "note": f"{AXES[a]}이 {_r(have - hi):,} mm 넘쳐요"}


def _check(c: dict, cab: dict, rule: dict, nb: dict) -> dict:
    out = {"code": c["code"], "label": c["label"], "detail": c["detail"]}
    p = cab["parts"]
    if c["status"] == "rule":
        return {**out, "status": "ok"}
    if c["status"] in ("none", "site"):
        if c["code"] == "water" and nb.get("sink"):
            out["detail"] = "싱크 하부장이 옆에 있지만 " + c["detail"]
        return {**out, "status": c["status"]}
    if c["code"] == "side_fix":
        left = p.get("side_l", 0) > 0 or nb.get("left")
        right = p.get("side_r", 0) > 0 or nb.get("right")
        if left and right:
            return {**out, "status": "ok"}
        miss = "왼쪽" if not left else "오른쪽"
        return {**out, "status": "blocked", "detail": f"{miss}에 나사로 고정할 면이 없어요 (측판이나 옆 장이 필요해요)"}
    if c["code"] == "toe_kick":
        toe, over = p.get("toe_kick"), (rule.get("toe_kick_mm") or {}).get("over")
        if toe is None or over is None:
            return {**out, "status": "none"}
        if toe > over:
            return {**out, "status": "ok", "detail": f"걸레받이 {_r(toe)} mm, 이 모델이 맞는 높이예요"}
        return {**out, "status": "check", "detail": f"걸레받이 {_r(toe)} mm는 {over} mm 이하라 낮은 걸레받이용 모델을 봐야 해요"}
    return {**out, "status": "none"}


_CHECK_VERDICT = {"blocked": "no_fit", "check": "conditional"}


def _need(product: Product) -> tuple[dict, bool]:
    """몸체 + LG 설치가이드 여유(카탈로그 clearance_mm). 두 번째 값: 여유를 다 알았는지."""
    from .fit import required_space
    need, unknown = required_space(product)
    if product.category in ("refrigerator", "kimchi_refrigerator"):
        dims, clearance = product.product_dims_mm, product.clearance_mm
        sides = sum(clearance.lateral(side) or 0 for side in ("left", "right"))
        for axis, body, gap in (
            ("width", dims.w, max(sides, clearance.side_total or 0)),
            ("height", dims.h, clearance.top),
            ("depth", dims.d, clearance.back),
        ):
            if body is not None and gap is not None:
                # 카탈로그의 최소 장 내경과 별도로 명시된 설치 여유가 더 크면 둘 다 확보한다.
                need[axis] = max(need[axis] or 0, body + gap)
    return {"w": need["width"], "h": need["height"], "d": need["depth"]}, not unknown


def _bay_need(product: Product, need: dict | None) -> dict:
    """장 안에 비울 공간: 설치 공간(need: 빌려 온 값). 뚜껑형 김치냉장고는 뚜껑을 여는 높이까지."""
    need = dict(need or _need(product)[0])
    lid = product.install_mm.get("lid_open_height")
    if lid is not None and need["h"] is not None:
        need["h"] = max(need["h"], lid)
    return need


def _known_rows(peers) -> dict:
    """종류별로 LG 설치 여유를 다 아는 모델들의 (몸체, 설치 공간) mm."""
    rows: dict = {}
    for q in peers:
        qd = q.product_dims_mm
        if q.demo_only or None in (qd.w, qd.h, qd.d):  # 가상 제품의 값은 실제 모델에 빌려주지 않는다
            continue
        qn, known = _need(q)
        if known and None not in qn.values():
            row = (q.sku, {"w": qd.w, "h": qd.h, "d": qd.d}, qn)
            rows.setdefault(q.category, []).append(row)
            rows.setdefault((q.category, _built(q)), []).append(row)
    return rows


def _built(p: Product) -> bool:
    return (p.install_type or "").startswith("built_in")


def _borrow(product: Product, rows: dict) -> dict | None:
    d = product.product_dims_mm
    body = {"w": d.w, "h": d.h, "d": d.d}
    if any(v is None for v in body.values()) or _need(product)[1]:
        return None
    # 같은 설치 방식(빌트인끼리, 프리스탠딩끼리)을 먼저 본다. 빌트인 냉장고는 뒤 여유 0이 많아 섞으면 프리스탠딩이 벽에 붙는다
    mine = [(qb, qn) for sku, qb, qn in rows.get((product.category, _built(product)), []) if sku != product.sku] \
        or [(qb, qn) for sku, qb, qn in rows.get(product.category, []) if sku != product.sku]
    if not mine:
        return None
    same = [qn for qb, qn in mine if qb == body]
    if same:
        return {a: _int_mm(same[0][a]) for a in "whd"}
    return {a: _int_mm(body[a] + min(max(0.0, qn[a] - qb[a]) for qb, qn in mine)) for a in "whd"}


def borrow_need(product: Product, peers) -> dict | None:
    """이 모델에 LG 설치 여유 값이 없을 때 장 안에 둘 설치 공간(mm). 여유를 알면 None.
    같은 종류에서 몸체(폭·높이·깊이)가 같은 모델의 공식 설치 공간을 쓰고, 없으면 같은 종류 모델들의
    가장 작은 여유를 몸체에 더한다. 장 크기·장 안 자리만 이걸로 잡고, 판정은 그대로 '여유 정보 없음'이다."""
    return _borrow(product, _known_rows(peers))


def borrowed_clearances(products) -> dict:
    """LG 여유 값이 없는 모델마다 빌린 여유(mm) {sku: {side, back, top}}. 벽에 붙일 자리만 이걸로 잡는다 (판정은 그대로)."""
    rows, out = _known_rows(products), {}
    for p in products:
        need = _borrow(p, rows)
        if need:
            d = p.product_dims_mm
            out[p.sku] = {"side": max(0, (need["w"] - d.w) / 2), "back": max(0, need["d"] - d.d), "top": max(0, need["h"] - d.h)}
    return out


def size_bay(cab: dict, product: Product, need: dict | None = None) -> dict:
    """공식 기준이 없는 가전에 맞춰 새 장 크기를 잡는다: 몸체 + LG 설치가이드 여유(카탈로그 clearance_mm)가 들어가게.
    여유를 모르면 몸체만큼만 잡는다 (판정은 그대로 '판정 불가'·'설치 여유 확인 필요').
    - 냉장고장·가전 키큰장: 폭·깊이는 딱 맞게, 높이는 위 수납장을 줄이고 모자라면 장을 키운다.
    - 식기세척기 자리: 폭만 맞추고, 하부장 줄 높이·깊이는 모자랄 때만 키운다.
    - 오븐·전자레인지 키큰장: 폭을 맞추고, 가전 칸 높이·장 깊이는 모자랄 때만 키운다.
    - TV월: 가운데 TV 칸이 모자랄 때만 키운다. 인덕션 하부장은 공식 타공 치수로만 잡으니 그대로 둔다."""
    from .cabinet import PART_RANGE, _side_total, normalize
    need = _bay_need(product, need)  # need: 여유 값이 없는 모델에 빌려 온 설치 공간 (borrow_need)
    kind = cab["kind"]
    if any(need[a] is None for a in "whd") or kind == "cooktop_base":
        return cab
    p, o = dict(cab["parts"]), dict(cab["outer_mm"])
    sides, back = _side_total(p), p.get("back", 0)
    if kind == "tvwall":
        o["w"] = max(o["w"], need["w"] + 2 * p.get("side_w", 0))
        o["d"] = max(o["d"], need["d"] + back)
        if o["h"] - p.get("upper_h", 0) - p.get("media_h", 0) < need["h"]:
            p["upper_h"] = max(0, o["h"] - p.get("media_h", 0) - need["h"])
            o["h"] = max(o["h"], need["h"] + p.get("media_h", 0))
    elif kind == "dishwasher":
        o["w"] = need["w"] + sides
        o["d"] = max(o["d"], need["d"] + back)
        o["h"] = max(o["h"], need["h"] + p.get("counter", 0))
    elif kind == "oven_tall":
        o["w"] = need["w"] + sides
        o["d"] = max(o["d"], need["d"] + back)
        p["niche_h"] = max(p.get("niche_h", 0), need["h"])
        o["h"] = max(o["h"], p.get("niche_y", 0) + p["niche_h"])
    else:  # 냉장고장·가전 키큰장 (UPPER_BAYS)
        o = {"w": need["w"] + sides, "d": need["d"] + back, "h": max(o["h"], need["h"])}
        p["upper_h"] = min(o["h"] - need["h"], PART_RANGE["upper_h"][1])  # 아주 낮은 세탁기는 장을 낮춘다
        o["h"] = need["h"] + p["upper_h"]
    o = {a: _int_mm(v) for a, v in o.items()}
    return normalize({**cab, "outer_mm": o, "parts": p})


def _official_range(rule: dict) -> dict:
    """공식 기준에서 설치할 수 있는 안쪽 범위 {축: (최소, 최대|None)}. 조건부 구간까지 들어간다 (불가만 뺀다)."""
    if rule.get("schema") == 2:
        from .bay import _need_text
        out = {}
        for a in "whd":
            ok = [b for b in rule["inner"][a]["bands"] if b["verdict"] in ("fit", "conditional") and "at" not in b]
            his = [b.get("to_inc", b.get("to")) for b in ok]
            out[a] = (_need_text(ok)[0], None if None in his else max(his))
        return out
    out = {}
    for a in "whd":
        ok = [b for b in rule["axes"][a]["bands"] if b["verdict"] != "no_fit"]
        his = [b.get("hi") for b in ok]
        out[a] = (min(b["lo"] for b in ok), None if None in his else round(max(his), 1))
    return out


def hold_bay(cab: dict, product: Product, rule: dict | None, need: dict | None = None) -> dict:
    """새 장의 안쪽이 이 제품 설치 규격(공식 범위, 없으면 몸체 + 설치 여유)을 벗어나면 벗어난 만큼만 되돌린 장 (지예 12-19).
    벗어나지 않으면 받은 cab을 그대로 돌려준다. 검사·기본값 채우기는 하지 않는다 (부르는 쪽이 normalize).
    높이는 위 수납장(upper_h)·가전 칸(niche_h)부터 조절하고, 그래도 모자라면 장을 키운다."""
    from .cabinet import UPPER_BAYS, _designed
    kind = cab["kind"]
    if cab.get("mode", "new") != "new" or kind == "cooktop_base":
        return cab
    if rule:
        limits = _official_range(rule)
    else:
        need = _bay_need(product, need)
        limits = {a: (need[a], None) for a in "whd"}
    have = _designed(cab)
    diff = {}
    for a, (lo, hi) in limits.items():
        if lo is not None and have[a] < lo - 0.05:
            diff[a] = lo - have[a]
        elif hi is not None and have[a] > hi + 0.05:
            diff[a] = hi - have[a]
    if not diff:
        return cab
    o, p = dict(cab["outer_mm"]), dict(cab["parts"])
    for a, dv in diff.items():
        if a in "wd":
            o[a] = _int_mm(o[a] + dv)
        elif kind == "oven_tall":
            p["niche_h"] = _int_mm(p.get("niche_h", 0) + dv)
            o["h"] = max(o["h"], _int_mm(p.get("niche_y", 0) + p["niche_h"]))
        elif kind in UPPER_BAYS or kind == "tvwall":
            upper = p.get("upper_h", 0) - dv
            p["upper_h"] = _int_mm(max(0, upper))
            o["h"] = _int_mm(o["h"] + max(0, -upper))
        else:
            o["h"] = _int_mm(o["h"] + dv)
    return {**cab, "outer_mm": o, "parts": p}


def _int_mm(v: float) -> int | float:
    return int(v) if float(v).is_integer() else v


def _bay_clearance(product: Product, inside: dict) -> dict:
    """세탁기·워시타워·건조기·스타일러·슈케어 칸. 이 가전들은 LG 빌트인(장 안 매입) 공식 기준이 없다.
    몸체 + 설치가이드 여유가 안 들어가면 불가, 들어가도 판정 불가(공식 기준 없음)로 둔다."""
    need, known = _need(product)
    short = [(a, need[a] - inside[a]) for a in "whd" if need[a] is not None and inside[a] is not None and inside[a] < need[a]]
    fits = None if any(need[a] is None for a in "whd") else not short
    out = {"rule_id": None, "axes": [], "checks": [], "source_url": product.source_url,
           "clearance": {"need_mm": {a: _r(need[a]) for a in "whd"}, "known": known, "fits": fits},
           "scope": "LG 빌트인 공식 기준이 없는 가전이라 몸체와 설치가이드 여유만 장 안쪽과 견줬어요"}
    if short:
        a, mm = short[0]
        what = "몸체와 설치 여유" if known else "몸체"
        return {**out, "verdict": "no_fit", "verdict_ko": VERDICT_KO["no_fit"],
                "summary": f"{what}가 들어가려면 장 안쪽 {AXES[a]}이 {_r(mm):,} mm 부족해요"}
    if fits is None:
        return {**out, "verdict": "unknown", "verdict_ko": VERDICT_KO["unknown"],
                "summary": "가전 치수 공개 정보가 다 없어 장 안에 들어가는지 판정할 수 없어요"}
    if not known:
        return {**out, "verdict": "unknown", "verdict_ko": VERDICT_KO["unknown"],
                "summary": "몸체는 들어가요. LG 설치 여유 값이 없어 설치 여유는 현장에서 확인해 주세요"}
    return {**out, "verdict": "unknown", "verdict_ko": VERDICT_KO["unknown"],
            "summary": "LG 설치가이드 여유까지 장 안에 들어가요. 장 안 매입은 공식 기준이 없어 판정 불가예요"}


def _fridge_clearance(product: Product, inside: dict) -> dict:
    """일반형은 장 치수 위반을 검사하되 힌지·서랍 미확인을 적합으로 바꾸지 않는다."""
    out = _bay_clearance(product, inside)
    needs, _known = _need(product)
    axes = []
    for a in "whd":
        need, have = needs[a], inside[a]
        short = max(0, need-have) if need is not None and have is not None else None
        verdict = "unknown" if short is None else "no_fit" if short > 0 else "fit"
        axes.append({"axis": a, "label": AXES[a], "have_mm": _r(have), "need_mm": _r(need),
                     "need_text": "확인 필요" if need is None else f"{_r(need):,} 이상",
                     "recommend_mm": None, "short_mm": _r(short), "over_mm": 0,
                     "source": inside["source"], "source_ko": SOURCE_KO[inside["source"]],
                     "basis": "모델 본체와 등록된 설치 여유", "note": "", "verdict": verdict})
    checks = [{"code": key, "label": label, "status": "check", "detail": detail}
              for key, label, detail in (
                  ("hinge_axis", "측판 끝과 힌지 위치", "측판 끝보다 힌지가 앞으로 나오는지 현장 확인이 필요해요"),
                  ("door_sweep", "좌우 문 회전", "3D 근사와 모델별 공식 문 도면을 함께 확인해 주세요"),
                  ("drawer_pull", "서랍·선반 인출", "문을 연 뒤 실제 인출 경로와 김치통·선반을 꺼낼 공간을 확인해 주세요"))]
    lid = product.install_mm.get("lid_open_height")
    if lid is not None and product.product_dims_mm.h is not None and lid > product.product_dims_mm.h:
        have = inside["h"]
        blocked = have is not None and have < lid
        checks.append({"code": "lid_open_height", "label": "뚜껑 개방 높이", "status": "blocked" if blocked else "check",
                       "have_mm": _r(have), "need_mm": lid,
                       "detail": f"뚜껑을 열려면 바닥 기준 {lid:g} mm가 필요해요. 실제 회전 경로·용기 인출은 별도 확인해 주세요"})
        if blocked:
            out.update(verdict="no_fit", verdict_ko=VERDICT_KO["no_fit"], summary=f"장 안에서 뚜껑 개방 높이 {lid:g} mm를 확보할 수 없어요")
    return {**out, "axes": axes, "checks": checks}



def _cooktop_clearance(product: Product, cab: dict, inside: dict) -> dict:
    """유리 외형은 상판, 매립 본체는 장 몸통, 타공은 공식 타공 치수와 각각 견준다."""
    from .cabinet import _side_total
    from .cooktop_install import cabinet_cutout_items, rules_for

    outer, parts = cab["outer_mm"], cab["parts"]
    dimensions = product.product_dims_mm
    embedded = ((rules_for(product.sku) or {}).get("product_envelope") or {}).get("embedded_body") or {}
    body_space = {"w": outer["w"] - _side_total(parts), "d": outer["d"] - parts.get("back", 0)}
    checks, outline = [], {}

    def compare(code, label, need, have):
        short = max(0, need-have) if need is not None and have is not None else None
        status = "site" if short is None else "blocked" if short else "ok"
        detail = (f"{label}이 {_r(short):,} mm 부족해요" if short else
                  f"{label} 치수 확인이 필요해요" if short is None else f"{label} 치수 범위 안이에요")
        checks.append({"code": code, "label": label, "status": status, "detail": detail,
                       "have_mm": _r(have), "need_mm": _r(need), "short_mm": _r(short)})

    for axis, key in (("w", "width"), ("d", "depth")):
        need, have = getattr(dimensions, axis), outer[axis]
        compare(f"countertop_{axis}", f"상판 {AXES[axis]}", need, have)
        outline[axis] = {"product_mm": _r(need), "have_mm": _r(have),
                         "fits": None if need is None else have >= need, "surface": "countertop"}
        if product.install_type != "freestanding":
            spec = embedded.get(key) or {}
            need = spec.get("value") if spec.get("status") != "확인 필요" else None
            compare(f"embedded_{axis}", f"매립 본체 공간 {AXES[axis]}", need, body_space[axis])
    # 장 전체 높이는 매립 여유 높이가 아니다. 받침판·서랍 등 실제 기준면은 기존 설치 판정에서 확인한다.
    outline["h"] = {"product_mm": _r(dimensions.h), "have_mm": None, "fits": None, "surface": "embedded_space"}
    if product.install_type != "freestanding":
        origin = "design" if inside["source"] == "designed" else "measured"
        for item in cabinet_cutout_items(product.sku, inside, origin):
            have, need = item["used_mm"], item["official_mm"]
            checks.append({"code": item["code"], "label": item["label"],
                           "status": {"fail": "blocked", "candidate": "ok"}.get(item["verdict"], "site"),
                           "detail": item["reason"] or "공식 타공 치수와 같아요. 설치 승인은 아니에요",
                           "have_mm": have, "need_mm": need, "source": item["source"],
                           "short_mm": max(0, need-have) if have is not None and need is not None else None})
    checks.append({"code": "cooktop_installation", "label": "설치 조건", "status": "site",
                   "detail": "받침·방열·전원·후드는 기존 인덕션 설치 판정에서 별도로 확인해 주세요"})
    blocked = next((item for item in checks if item["status"] == "blocked"), None)
    verdict = "no_fit" if blocked else "unknown"
    return {"sku": product.sku, "mode": cab["mode"], "inside_mm": inside, "outline": outline, "front": None,
            "verdict": verdict, "verdict_ko": VERDICT_KO[verdict], "rule_id": None, "axes": [], "checks": checks,
            "source_url": product.source_url,
            "scope": "유리 외형·장 내부 매립 공간·공식 타공 치수를 구분해 비교했어요. 남은 설치 조건은 별도 확인이 필요해요",
            "summary": blocked["detail"] if blocked else "상판과 타공을 구분해 비교했어요. 인덕션 설치 조건 확인이 필요해요"}


def judge(product: Product, cab: dict, rule: dict | None, neighbours: dict | None = None) -> dict:
    """장(cabinet.normalize 결과) 안에 product를 넣었을 때의 공식 기준 판정.
    neighbours: {"left": 옆에 붙은 장이 있음, "right": …, "sink": 옆에 싱크 하부장} — 좌우 고정면·배관 안내에만 쓴다."""
    nb = neighbours or {}
    inside = interior(cab)
    if rule is None and cab["kind"] == "cooktop_base" and product.category == "cooktop":
        return _cooktop_clearance(product, cab, inside)
    src = inside["source"]
    dims = product.product_dims_mm
    pd = {"w": dims.w, "h": dims.h, "d": dims.d}
    outline = {a: {"product_mm": _r(pd[a]), "have_mm": _r(inside[a]),
                   "fits": None if pd[a] is None or inside[a] is None else inside[a] >= pd[a]} for a in "whd"}
    front = None
    if pd["d"] is not None and inside["d"] is not None:
        off = _r(pd["d"] - inside["d"])
        front = {"offset_mm": off, "state": "flush" if abs(off) <= FLUSH_MM else "protrudes" if off > 0 else "recessed"}
    base = {"sku": product.sku, "mode": cab["mode"], "inside_mm": inside, "outline": outline, "front": front}
    if cab["kind"] == "furniture":  # 일반 가구장: 빌트인 기준 칸이 아니라 몸체 + LG 설치가이드 여유가 안쪽에 들어가는지 (지예 12-22)
        out = (_fridge_clearance if product.category in ("refrigerator", "kimchi_refrigerator", "freezer") else _bay_clearance)(product, inside)
        return {**base, **out, "scope": "일반 가구장이라 가전 몸체와 LG 설치가이드 여유만 장 안쪽과 견줬어요"}
    if rule is None and cab["kind"] == "fridge" and product.install_type == "freestanding":
        return {**base, **_fridge_clearance(product, inside)}
    if rule is None and cab["kind"] == "appliance_tall":
        return {**base, **_bay_clearance(product, inside)}
    if rule is None:
        # 다른 치수나 공식 설치 여유가 없어도 확인된 본체 초과를 판정 불가로 낮추지 않는다.
        # 규칙에 명시된 전면 돌출 등은 아래 공식 규칙 분기에서 그대로 처리한다.
        blocked = [a for a in "whd" if outline[a]["fits"] is False]
        axes = [_axis(a, {"bands": [{"lo": pd[a], "verdict": "fit"}],
                          "basis": "모델 본체 외형만 비교 (공식 설치 여유 미확인)"}, inside[a], src) for a in blocked]
        verdict = "no_fit" if blocked else "unknown"
        summary = (f"가전 본체가 들어가려면 장 안쪽 {AXES[blocked[0]]}이 {_r(pd[blocked[0]]-inside[blocked[0]]):,} mm 부족해요. 공식 설치 조건은 별도 확인이 필요해요"
                   if blocked else "공식 설치 기준이 없어 외형만 견줬어요. 공식 설치 여부는 판정 불가예요")
        return {**base, "verdict": verdict, "verdict_ko": VERDICT_KO[verdict], "rule_id": None, "axes": axes, "checks": [],
                "source_url": product.source_url, "scope": "LG 공식 설치 기준이 없는 모델이라 제품 외형과 장 안쪽만 견줬어요",
                "summary": summary}
    axes = [_axis(a, rule["axes"][a], inside[a], src) for a in "whd"]
    checks = [_check(c, cab, rule, nb) for c in rule.get("checks", [])]
    if product.category == "dishwasher":
        checks.append(door_front_check(product, rule, nb))
        checks.extend(dishwasher_installation_checks(product, cab, rule, nb))
    pending_site = ["conditional" for c in checks if c["code"].startswith("dw_") and c["status"] == "site"]
    verdict = _worst([x["verdict"] for x in axes] + [_CHECK_VERDICT[c["status"]] for c in checks if c["status"] in _CHECK_VERDICT] + pending_site)
    looked = ["장 안쪽 폭·높이·깊이"] + [c["label"] for c in checks if c["status"] in ("ok", "blocked", "check")]
    scope = f"검사한 범위: {', '.join(looked)} ({SOURCE_KO[src]} 기준)"
    if src == "designed":
        scope += ". 새 장 설계값이라 현장 실측이 아니에요"
    site = [c["label"] for c in checks if c["status"] == "site"]
    if site:
        scope += f". {'·'.join(site)}은 현장 확인"
    if verdict == "no_fit":
        bad = next((x for x in axes if x["verdict"] == "no_fit"), None)
        if bad:
            summary = bad["note"] if bad["short_mm"] or bad["over_mm"] else f"{bad['label']}: {bad['note']}"
            if bad["short_mm"]:
                summary = f"{bad['label']}이 {bad['short_mm']:,} mm 부족해요"
            elif bad["over_mm"]:
                summary = f"{bad['label']}이 {bad['over_mm']:,} mm 넘쳐요. {bad['note']}".rstrip(". ")
        else:
            summary = next(c["detail"] for c in checks if c["status"] == "blocked")
    elif verdict == "unknown":
        summary = "실측값이 없는 치수가 있어 판정 불가예요"
    elif verdict == "conditional":
        x = next((x for x in axes if x["verdict"] == "conditional"), None)
        summary = (f"{x['label']}: {x['note']}" if x else next(c["detail"] for c in checks if c["status"] in ("check", "site")))
    else:
        summary = "LG 공식 기준 안에 들어가요 (검사한 범위 기준)"
    # 3D 근사 검사용 식기세척기 문 밑 높이: 가이드의 걸레받이 기준(150)에 다리를 올린 만큼 (가이드: 올린 만큼 기준이 바뀐다)
    kick = (rule.get("toe_kick_mm") or {}).get("nominal")
    if kick is not None:
        lift = 0 if inside["h"] is None or pd["h"] is None else min(max(inside["h"] - pd["h"], 0), rule.get("leg_adjust_max_mm", 0))
        base["door_bottom_mm"] = _r(kick + lift)
    return {**base, "verdict": verdict, "verdict_ko": VERDICT_KO[verdict], "rule_id": rule["id"], "rule_title": rule["title"],
            "axes": axes, "checks": checks, "source_url": rule["source_url"], "source_title": rule["source_title"],
            "checked_at": rule["checked_at"], "scope": scope, "summary": summary}
