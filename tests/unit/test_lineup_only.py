"""내놓는 모델 목록(data/catalog/lineup.json): 전달받은 묶음에 3D 모델이 있는 제품만 목록·추천에 나온다."""
import json
from datetime import date

from core import config
from core.service import Catalog
from recommender.finder import Conditions, find_products

LINEUP = config.ROOT / "data" / "catalog" / "lineup.json"
MODELS = json.loads(LINEUP.read_text(encoding="utf-8"))["models"]
# 2026-12-20 가전 감사에서 결함이 나온 모델. 새로 고르는 목록에서만 빼고, 저장된 집을 위해 카탈로그와 3D 모델은 남긴다
WITHDRAWN = set("""AS356NGMA HY706RSUAB MW23WD M616GBB0M1 Z484GBB172 Z484GBB173
G646GBB021 G646GBB031 G646GBB341 G646MEE021 D646GBB041 D646MEE021 D646SLL041
F17NTPR F24VDSPR F24WDLPR F24WDWPR FG24EN FX23GNGR FX23WNAR FX25EAR FX25GAR
W2321EEAM W2520WZNM WA2525EGP6R WA2525TAP6R WA2525TTP6R WA2525UUP6R WA2525YMP6R""".split())


def catalog(lineup=LINEUP) -> Catalog:
    return Catalog([config.ROOT / "data" / "catalog" / "products.json"], lineup)


def test_lineup_is_the_handed_over_models_on_sale_and_all_are_in_the_catalog():
    cat = catalog()
    # 485 SKU 묶음 가운데 2026-11-25에 LGE.COM에서 팔던 412개 + 2026-12-03 냉장고 전달본(27개)으로 새로 올린 16개
    # + 2026-12-03 김치냉장고 6개 다시 올림, MLJ32PWSO 추가, 세탁 전달본으로 새로 올린 FG24EN
    assert len(MODELS) == 439  # 기존512에서 R7 밖 구형 세탁44개, 감사 결함 29개를 신규선택에서 제외
    assert set(MODELS) <= {p.sku for p in cat.products}
    assert {p.sku for p in cat.products if p.listed} == set(MODELS)


def test_every_lineup_row_has_lgecom_source_and_checked_sale_status():
    for p in catalog().products:
        if not p.listed:
            continue
        assert p.source_url.startswith("https://www.lge.co.kr/"), p.sku
        assert p.source_checked_at and date.fromisoformat(p.source_checked_at) <= date.today(), p.sku
        if p.sale_checked_at:
            assert date.fromisoformat(p.sale_checked_at) <= date.today(), p.sku
        d = p.product_dims_mm
        assert None not in (d.w, d.h, d.d), p.sku
        if p.sale_status in ("ACTIVE", "SOLD_OUT"):
            assert p.price_krw, p.sku


def test_only_lineup_models_on_sale_can_be_found():
    cat = catalog()
    on_sale = {p.sku for p in cat.products if p.on_sale}
    assert on_sale and on_sale <= set(MODELS)
    assert "Z386MEE221" in on_sale  # 2026-11-25 묶음에 들어 있다
    assert "FQ18GV3EK2" not in on_sale  # 묶음에 모델이 없는 제품(에어컨)은 팔고 있어도 목록에서 빠진다
    assert "DUE6GL" not in on_sale and "BEI3GQK" not in on_sale  # 묶음에 있어도 단종·출시 전이면 안 나온다
    found = find_products(cat.products, Conditions(limit=None), None, None)
    assert {it["product"]["sku"] for it in found["items"]} <= on_sale


def test_products_outside_lineup_stay_readable_for_homes_saved_earlier():
    p = catalog().get("FQ18GV3EK2")
    assert p.listed is False and p.on_sale is False


def test_audit_failed_models_are_not_offered_but_saved_homes_can_still_open_them():
    cat = catalog()
    assert len(WITHDRAWN) == 29 and not WITHDRAWN & set(MODELS)
    assert set(json.loads(LINEUP.read_text(encoding="utf-8"))["withdrawn"]) == WITHDRAWN
    found = find_products(cat.products, Conditions(limit=None), None, None)
    assert not WITHDRAWN & {it["product"]["sku"] for it in found["items"]}
    drawn = json.loads((config.ROOT / "apps/web/models/products/index.json").read_text(encoding="utf-8"))["models"]
    for sku in WITHDRAWN:
        assert cat.get(sku).listed is False and cat.get(sku).on_sale is False
        assert not [p for p in cat.search(query=sku) if p.sku == sku and p.listed]
        assert (config.ROOT / "apps/web/models/products" / drawn[sku]["file"]).exists(), sku


def test_without_lineup_file_everything_is_listed():
    assert all(p.listed == p.purchase_eligible for p in catalog(None).products)
    assert catalog(None).get('RG20GN').listed is False


def test_families_follow_the_handed_over_grouping():
    # 화면에 내놓는 묶음(visible_families): 철회한 모델은 놓아 둔 집을 열 때만 쓰여 여기 섞이지 않는다
    fams = [f for f in catalog().visible_families() if any(v["listed"] for v in f["variants"])]
    by_first = {}
    for f in fams:
        groups = {MODELS[v["sku"]]["family_id"] for v in f["variants"]}
        assert len(groups) == 1, f["family_id"]  # 치수가 같아도 다른 제품군은 섞이지 않는다
        by_first[groups.pop()] = f
    # 냉장고·김치냉장고·광파오븐 전달본(2026-12-03)은 모델마다 하나, 식기세척기·세탁 전달본은 형상 그룹(DW-01~14 등)마다 하나
    assert len(by_first) == 268  # R7 선택 모델의 형상 그룹, 구형은 기존 집에서만 조회
    dw03 = {v["sku"] for v in by_first["LG-dishwashers-21-web-20261203:DW-03"]["variants"]}
    assert dw03 == {"DUE6BGE", "DUE6GLE"}  # 색만 다른 모델은 한 제품군
    # 글라이드 레일 유무로 형상이 달라 제품군이 나뉘어도, 다른 점은 메모로 남는다
    due5 = {v["sku"]: v for f in fams for v in f["variants"] if v["sku"] in ("DUE5BGE", "DUE5BGHE")}
    assert due5["DUE5BGE"]["note"] == "상단 글라이드 레일 없음" and due5["DUE5BGHE"]["note"] == "상단 글라이드 레일 있음"
