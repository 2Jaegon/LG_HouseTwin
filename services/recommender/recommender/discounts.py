"""LGE.COM 할인 저장본 (할인 시트 → data/catalog/discounts.json). 순수 Python.

- 쿠폰: 시트 상품_카탈로그의 '쿠폰할인'. 확정 할인으로 가격·합계에 넣는다.
- 카드 결제일 할인: 카드사 조건과 카드사별 월 한도가 있어 확정가에 넣지 않고 '최대 얼마 더'로 따로 보여 준다.
- 시트 판매가가 우리 카탈로그 판매가와 다르면 그 모델 할인은 넣지 않고 '확인 필요'.
- 쿠폰·카드 할인액은 시트 값 그대로 쓴다. 결제 수단별 할인(모델_결제혜택)은 시트의 할인율·한도·최소 결제로
  웹(apps/web/js/benefit.js)이 계산한다. 계산식(결제 금액 × 할인율, 100원 미만 버림)은 시트 카드할인액 418개와 모두 같다.
- 단짝 번들가(번들_짝제품)는 두 제품을 같이 놓았을 때만, 쿠폰가보다 쌀 때만 합계에 넣는다(웹에서 판정).
- 다품목 캐시백·회원·이벤트 같은 조건부 혜택은 금액을 정할 수 없어 합계에 넣지 않고 목록으로만 보여 준다(offers).
"""
from __future__ import annotations

import re

CARD_TITLE = "결제일 할인 7%"
NOTICE = "최종 혜택은 결제 시점의 LGE.COM·카드사 안내가 우선이에요."


def _int(v) -> int | None:
    s = str(v if v is not None else "").replace(",", "").strip()
    return int(float(s)) if re.fullmatch(r"\d+(\.\d+)?", s) else None


def _card_rule(master_rows: list[dict]) -> dict:
    row = next((r for r in master_rows if r.get("제목", "").strip() == CARD_TITLE), None)
    if row is None:
        return {"title": None, "issuers": [], "monthly_cap_krw": None, "rate": None, "items": {}}
    cond = row.get("받는_조건", "")
    m = re.search(r"대상 카드:\s*([^/]+(?:/[^/]+?)*?)\s*(?:/ |$)", cond)
    issuers = [x.strip() for x in m.group(1).split("/") if x.strip()] if m else []
    cap = re.search(r"월\s*(\d+)\s*만원\s*한도", cond)
    return {"benefit_id": row.get("benefit_id"), "title": CARD_TITLE, "issuers": issuers,
            "monthly_cap_krw": int(cap.group(1)) * 10_000 if cap else None,
            "rate": _int(row.get("최대_할인율(%)")), "condition": cond,
            "source_url": row.get("대표_URL"), "checked_at": row.get("최종_확인시각"), "items": {}}


PAY_KINDS = {"결제일 할인", "간편결제", "제휴카드"}  # 무이자 할부·금액 없는 특별 캐시백은 할인액 계산에 안 쓴다
# 시트 대상_가전 → 우리 카탈로그 종류. 없는 이름(가구·오디오·PC 등)은 우리 제품과 상관없다
SHEET_CATS = {
    "냉장고": ["refrigerator"], "김치냉장고": ["kimchi_refrigerator"], "세탁기": ["washer", "wash_tower", "washer_dryer"],
    "건조기": ["dryer", "wash_tower"], "스타일러": ["styler"], "식기세척기": ["dishwasher"], "인덕션": ["cooktop"],
    "조리가전": ["cooktop", "oven", "microwave"], "공기청정기": ["air_purifier"], "에어컨": ["air_conditioner"],
    "정수기": ["water_purifier"], "제습기": ["dehumidifier"], "가습기": ["humidifier"], "청소기": ["vacuum"],
    "TV": ["tv", "portable_tv"], "안마의자": ["massage_chair"], "슈케어": ["shoe_care"], "와인셀러": ["wine_cellar"],
}


def _method(name: str) -> str:
    """'신한카드' → '신한'. 제휴카드('LGE.COM 신한카드')와 간편결제 이름은 그대로."""
    n = (name or "").strip()
    return n[:-2] if n.endswith("카드") and " " not in n else n


def _payments(pay_rows, ours: set[str]) -> dict:
    out: dict[str, list] = {}
    for r in pay_rows:
        sku, kind, rate = r.get("모델코드", "").strip(), r.get("종류", "").strip(), _int(r.get("할인율(%)"))
        if sku not in ours or kind not in PAY_KINDS or not rate or not r.get("카드·결제수단", "").strip():
            continue
        row = {"method": _method(r["카드·결제수단"]), "kind": kind, "rate": rate, "cap_krw": _int(r.get("최대한도")),
               "min_krw": _int(r.get("최소결제")), "label": r.get("혜택", "").strip()}
        if row not in out.setdefault(sku, []):
            out[sku].append(row)
    return out


def _bundles(bundle_rows, ours: set[str]) -> list:
    best: dict[frozenset, dict] = {}
    for r in bundle_rows:
        a, b = r.get("본품_모델코드", "").strip(), r.get("짝_모델코드", "").strip()
        nums = [_int(r.get(k)) for k in ("본품_번들가", "본품_할인", "짝_번들가", "짝_할인")]
        if a not in ours or b not in ours or a == b or None in nums:
            continue
        x = {"a": a, "b": b, "a_bundle_krw": nums[0], "a_discount_krw": nums[1], "b_bundle_krw": nums[2],
             "b_discount_krw": nums[3], "source_url": r.get("출처_URL")}
        k = frozenset((a, b))
        if k not in best or nums[1] + nums[3] < best[k]["a_discount_krw"] + best[k]["b_discount_krw"]:
            best[k] = x  # 같은 짝을 두 페이지가 다르게 보여 주면 작은 쪽(확실한 쪽)
    return sorted(best.values(), key=lambda x: (x["a"], x["b"]))


def _offers(master_rows, day: str) -> list:
    out, titles = [], set()
    for r in master_rows:
        title, cls = r.get("제목", "").strip(), r.get("분류", "").strip()
        end = r.get("종료일", "").strip()
        if (cls == "구독" or ("구독" in title and "구매" not in title) or "베스트샵" in r.get("채널", "")
                or "단짝" in title or "무이자" in title or title in titles
                or (cls == "카드·결제" and not _int(r.get("최대_금액")))):
            continue  # 구독 전용·베스트샵 매장·무이자는 LGE.COM 구매와 상관없고, 단짝 번들·결제 수단 할인율은 다른 곳에서 계산한다
        if day and re.fullmatch(r"\d{4}-\d{2}-\d{2}", end) and end < day:
            continue
        labels = [x.strip() for x in r.get("대상_가전", "").split(",") if x.strip()]
        cats = list(dict.fromkeys(c for x in labels for c in SHEET_CATS.get(x, [])))
        if labels and not cats:
            continue
        multi = cls == "다품목·패키지" or "다품목" in title
        titles.add(title)
        out.append({"id": r.get("benefit_id"), "title": title, "kind": "다품목" if multi else "조건부", "cats": cats,
                    "max_krw": _int(r.get("최대_금액")), "rate": _int(r.get("최대_할인율(%)")), "end": end or None,
                    "condition": r.get("받는_조건", "").strip(), "source_url": r.get("대표_URL")})
    return out


def build_snapshot(summary_rows: list[dict], master_rows: list[dict], catalog_rows: list[dict], our_skus: set[str],
                   pay_rows: list[dict] = (), bundle_rows: list[dict] = ()) -> dict:
    """시트 탭(요약_현황·혜택_마스터·상품_카탈로그·모델_결제혜택·번들_짝제품) 행 → discounts.json 내용."""
    meta = {r.get("항목", "").strip(): r.get("값", "").strip() for r in summary_rows}
    checked = meta.get("기준시각(KST)")
    day = (checked or "")[:10]
    card = _card_rule(master_rows)
    discounts = []
    for r in catalog_rows:
        sku = r.get("모델코드", "").strip()
        if sku not in our_skus or r.get("상태", "").strip() != "ACTIVE":
            continue
        base = _int(r.get("판매가"))
        if base is None:
            continue
        coupon, card_amt = _int(r.get("쿠폰할인")) or 0, _int(r.get("카드할인액")) or 0
        if coupon:
            discounts.append({"sku": sku, "kind": "coupon", "channel": "LGE.COM", "start": day, "end": "상시", "stackable": False,
                              "condition": "LGE.COM 상품 쿠폰", "amount_krw": coupon, "base_price_krw": base,
                              "max_benefit_price_krw": _int(r.get("최대혜택가")),
                              "source_url": r.get("출처_URL"), "checked_at": checked, "verified": True})
        if card_amt and card["title"]:
            card["items"][sku] = {"base_price_krw": base, "amount_krw": card_amt}
    return {"_note": "할인 시트(LGE.COM 수집)에서 가져온 값. 손으로 고치지 말고 scripts/import_benefits.py로 다시 받는다. "
                     "항목: sku, channel, start, end(YYYY-MM-DD 또는 상시), stackable, condition, amount_krw 또는 rate, source_url, checked_at, verified. "
                     "하나라도 비었거나 verified가 false거나 base_price_krw가 지금 판매가와 다르면 계산에 넣지 않고 '확인 필요'로 보여 준다.",
            "snapshot": {"source": "할인 시트 (LGE.COM 수집)", "checked_at": checked, "status": meta.get("수집상태"), "notice": NOTICE},
            "discounts": sorted(discounts, key=lambda d: d["sku"]), "card": card,
            "payments": _payments(pay_rows, our_skus), "bundles": _bundles(bundle_rows, our_skus), "offers": _offers(master_rows, day)}


def benefit_of(snap: dict, sku: str, price_krw: int | None) -> dict:
    """한 제품의 할인. status: '적용' / '확인 필요'(판매가가 달라요) / None(할인 정보 없음)."""
    none = {"status": None, "coupon_krw": 0, "price_after_coupon_krw": price_krw, "card_krw": 0, "max_benefit_price_krw": None, "reason": None}
    if price_krw is None:
        return none
    coupon = next((d for d in snap.get("discounts", []) if d.get("sku") == sku and d.get("kind") == "coupon"), None)
    card = (snap.get("card") or {}).get("items", {}).get(sku)
    if coupon is None and card is None:
        return none
    base = (coupon or card)["base_price_krw"]
    if base != price_krw:
        return {**none, "status": "확인 필요", "reason": f"할인 시트 판매가({base:,}원)가 지금 판매가와 달라요"}
    c = coupon["amount_krw"] if coupon else 0
    k = card["amount_krw"] if card else 0
    return {"status": "적용", "coupon_krw": c, "price_after_coupon_krw": price_krw - c, "card_krw": k,
            "max_benefit_price_krw": price_krw - c - k, "reason": None}


def total_of(snap: dict, lines: list[tuple[str, int | None]]) -> dict:
    """여러 제품 합계. 쿠폰은 더하고, 카드 할인은 카드사별 월 한도를 넘지 않게 자른다."""
    lst = cp = card = check = unknown = 0
    for sku, price in lines:
        if price is None:
            unknown += 1
            continue
        b = benefit_of(snap, sku, price)
        lst += price
        cp += b["coupon_krw"]
        card += b["card_krw"]
        check += b["status"] == "확인 필요"
    cap = (snap.get("card") or {}).get("monthly_cap_krw")
    capped = cap is not None and card > cap
    return {"list_krw": lst, "coupon_krw": cp, "after_coupon_krw": lst - cp, "card_krw": cap if capped else card,
            "card_capped": capped, "needs_check": check, "unknown_price": unknown}
