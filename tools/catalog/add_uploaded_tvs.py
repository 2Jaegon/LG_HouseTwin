"""검증된 LG PDP JSON과 import-plan으로 TV만 등록한다. 첨부 코드·HTML 실행 없음.

URL을 유일하게 공유하는 기존 SKU는 유지한다. 새 제품의 치수·가격·판매 상태는
공식 캐시에서만 읽으며, GLB bbox·업로더의 설치 승인/이격 주장은 사용하지 않는다.
"""
from __future__ import annotations

import argparse
import copy
from datetime import date
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


def normalize_product_url(url: str) -> str:
    """공식 PDP의 /product/·대소문자·query만 정규화한다. stand/wall은 구분한다."""
    parsed = urlsplit(url)
    path = parsed.path.lower().replace("/product/", "/").rstrip("/")
    if parsed.scheme.lower() != "https" or parsed.hostname not in ("www.lge.co.kr", "lge.co.kr") or not path.startswith("/tvs/"):
        raise ValueError("공식 LG TV 제품 URL이 필요해요")
    return "https://www.lge.co.kr" + path


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def _form(name):
    forms = [form for text, form in (("스탠드형", "stand"), ("벽걸이형", "wall")) if text in name]
    return forms[0] if len(forms) == 1 else None


def official_dimensions(page, incoming, form):
    dims = dict.fromkeys("whd")
    key = {"stand":"스탠드 포함크기 (WxHxD, mm)", "wall":"스탠드 제외크기 (WxHxD, mm)"}.get(form)
    raw = (page.get("specs") or {}).get(key) if key else None
    axes = re.split(r"\s*[x×]\s*", raw or "")
    if len(axes) != 3:
        return dims
    for axis, text in zip("whd", axes):
        choices = text.replace(",", "").split("/")
        if not all(re.fullmatch(r"\s*\d+(?:\.\d+)?\s*", s) for s in choices):
            continue
        values = [float(s) for s in choices]
        if len(values) == 1 and _number(values[0]):
            dims[axis] = values[0]
        elif incoming == "115QNED90BS" and axis == "h" and 1524 in values and 1554 in values:
            # 공식 사양의 두 단계 중 첨부 시각 모델과 같은 낮은 스탠드 단계. bbox를 스펙으로 삼지 않는다.
            dims[axis] = 1524
    return dims


def _new_product(page, incoming, form, dims, checked):
    specs = page.get("specs") or {}
    grade = re.fullmatch(r"\s*([1-5])등급\s*", specs.get("에너지소비효율등급") or "")
    price = page.get("price_krw")
    price = price if isinstance(price, int) and not isinstance(price, bool) and price >= 1000 else None
    status = page.get("model_status")
    status = status if status in ("ACTIVE", "SOLD_OUT", "NOT_FOR_SALE", "DISCONTINUED") else None
    options = {"sales_code": incoming, "model_code": page["model"]}
    if specs.get("디스플레이 종류"):
        options["kind"] = specs["디스플레이 종류"]
    screen = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*cm\s*", specs.get("화면 사이즈 (베젤 미포함)") or "")
    if screen:
        options["screen_cm"] = float(screen[1])
    return {"sku":incoming,"name":page["name"],"category":"tv","zone_fit":["living","bedroom"],"install_type":"freestanding",
            "product_dims_mm":dims,"required_space_mm":dict.fromkeys("whd"),"clearance_mm":dict.fromkeys(("side","top","back")),
            "door_swing_mm":None,"cutout_mm":dict.fromkeys("whd"),"spec_notes":[],"options":options,
            "cmf_options":[dict.fromkeys(("color","material","finish","hex_approx"))],"source_url":page["source_url"],"source_checked_at":checked,
            "sale_status":status,"sale_checked_at":checked if status else None,"price_krw":price,"price_checked_at":checked if price is not None else None,
            "energy_grade":int(grade[1]) if grade else None,"energy_parts":{},"energy_checked_at":checked,
            "install_form":form,"install_mm":{},"needs_drain":None,"model_3d":None,"demo_only":False}


def import_uploaded_tvs(catalog, official, plan, checked_at):
    """I/O 없는 사본 변환 → (catalog, 변경/치수 불일치 보고). 기존 가격·치수는 보존한다."""
    date.fromisoformat(checked_at)
    out = copy.deepcopy(catalog)
    products = out["products"]
    rows = [r for r in plan["models"] if r["category"] == "tv"]
    incoming = [r["incoming_sku"] for r in rows]
    if len(incoming) != len(set(incoming)) or set(incoming) != set(official):
        raise ValueError("TV 판매 코드와 공식 캐시가 일대일로 대응해야 해요")
    if len({r["sku"] for r in rows}) != len(rows):
        raise ValueError("TV canonical SKU를 중복 지정할 수 없어요")
    by_url = {}
    for p in products:
        if p["category"] == "tv" and p.get("source_url"):
            by_url.setdefault(normalize_product_url(p["source_url"]), []).append(p)
    report = []
    for row in rows:
        sales = row["incoming_sku"]
        page = official[sales]
        name, body = page.get("name"), page.get("model")
        if not isinstance(name, str) or not name.strip() or not isinstance(body, str) or not body:
            raise ValueError("공식 제품명과 본체 모델 코드가 필요해요")
        full = page.get("sku") or ""
        if full.split(".")[0] != sales:
            raise ValueError(f"공식 판매 코드 불일치: {sales}")
        url = normalize_product_url(page["source_url"])
        if page.get("final_url") and normalize_product_url(page["final_url"]) != url:
            raise ValueError(f"다른 PDP로 이동한 제품: {sales}")
        form = _form(name)
        stem = url.rsplit("/", 1)[-1]
        if stem != body.lower() + ("-"+form if form else ""):
            raise ValueError(f"공식 본체 모델과 PDP가 달라요: {sales}")
        matches = by_url.get(url, [])
        if len(matches) > 1:
            raise ValueError(f"같은 공식 URL의 기존 제품이 여러 개예요: {sales}")
        target = matches[0]["sku"] if matches else sales
        if row["sku"] != target or not matches and any(p["sku"] == target for p in products):
            raise ValueError(f"계획의 canonical SKU와 공식 URL이 달라요: {sales}")
        dims = official_dimensions(page, sales, form)
        existing = bool(matches)
        p = matches[0] if existing else _new_product(page, sales, form, dims, checked_at)
        disagreement = (p["product_dims_mm"] != dims) if existing and all(v is not None for v in dims.values()) else False
        if not existing:
            products.append(p)
            by_url[url] = [p]
        p.setdefault("options", {}).update(sales_code=sales, model_code=body)
        p["install_form"] = form
        notes = [f"공식 PDP {checked_at} 재확인: 판매 코드 {sales}, 본체 모델 {body}, 설치 형태 {form or '미확인'}. "
                 "공식 확인 값만 추가하고 기존 SKU·제품 치수·할인 기준 가격은 유지함."]
        if not existing:
            notes.append("스탠드 포함 본체 치수." if form == "stand" else "스탠드 제외 본체 치수. 벽걸이 브래킷 포함 돌출 깊이가 아님.")
            notes.append("설치 공간·이격·전원·벽 구조 지지·브래킷 호환은 별도 확인 필요. 시각 모델은 설치 승인 근거가 아님.")
        if sales == "115QNED90BS":
            notes.append("공식 스탠드 포함 높이는 1524 / 1554 mm 두 단계. 첨부 시각 모델과 같은 낮은 단계 1524 mm를 선택함. 높은 단계·설치 조건의 승인을 뜻하지 않음.")
        for note in notes:
            if note not in p.setdefault("spec_notes", []):
                p["spec_notes"].append(note)
        report.append({"incoming_sku":sales,"sku":target,"added":not existing,"dimension_mismatch":
                       {"existing":p["product_dims_mm"],"official":dims} if disagreement else None})
    return out, report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("catalog", "official", "plan", "checked-at"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--output", help="명시할 때만 갱신된 카탈로그 JSON을 저장한다")
    args = parser.parse_args(argv)
    read = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    result, report = import_uploaded_tvs(read(args.catalog), read(args.official), read(args.plan), args.checked_at)
    if args.output:
        Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
