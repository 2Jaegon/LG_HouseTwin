"""Full catalogue lookup is independent of placement and current room filters."""
from pathlib import Path

import pytest

from core.models import Product
from core.service import Catalog

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def real_catalog():
    return Catalog([ROOT / "data/catalog/products.json"], ROOT / "data/catalog/lineup.json")


def product(sku="CHECK-A", category="water_purifier", **changes):
    return Product.model_validate({"sku": sku, "name": "검증 정수기", "category": category,
        "zone_fit": ["kitchen"], "install_type": "freestanding", "source_url": None,
        "source_checked_at": None, **changes})


def test_every_registered_exact_sku_is_the_first_result(real_catalog):
    wrong = []
    for p in real_catalog.products:
        found = real_catalog.search(query=p.sku)
        if p.withdrawn:  # 철회한 모델은 새로 고르는 검색에 나오지 않는다. 놓아 둔 집은 get으로 연다
            if any(x.sku == p.sku for x in found) or real_catalog.get(p.sku) is not p:
                wrong.append((p.sku, "withdrawn"))
        elif not found or found[0].sku != p.sku:
            wrong.append((p.sku, found[0].sku if found else None))
    assert wrong == []
    assert any(p.withdrawn for p in real_catalog.products)


def test_exact_model_normalizes_case_and_spacing(real_catalog):
    assert real_catalog.search(query="  wu 923 acb ")[0].sku == "WU923ACB"


def test_current_filters_are_kept_unless_global_model_lookup_is_requested(real_catalog):
    assert real_catalog.search(query="X321GB3S", category="dishwasher", zone="bedroom") == []
    found = real_catalog.search(query="X321GB3S", category="dishwasher", zone="bedroom", global_model_query=True)
    assert found[0].sku == "X321GB3S"


def test_all_registered_categories_have_labels_and_matching_candidates(real_catalog):
    from core.catalog_query import category_metadata, categories_in_text
    metadata = category_metadata(real_catalog.products)
    assert {m["id"] for m in metadata} == {p.category for p in real_catalog.products}
    for item in metadata:
        assert categories_in_text(item["label"], real_catalog.products) == [item["id"]]
        found = real_catalog.search(query=item["label"])
        assert found and {p.category for p in found} == {item["id"]}


def test_category_mentions_preserve_order_without_nested_names(real_catalog):
    from core.catalog_query import categories_in_text
    assert categories_in_text("냉장고는 그대로, 김치 냉장고와 정수기를 볼래", real_catalog.products) == [
        "refrigerator", "kimchi_refrigerator", "water_purifier"]
    assert categories_in_text("워시콤보와 건조기를 비교해", real_catalog.products) == ["washer_dryer", "dryer"]
    assert categories_in_text("이동식 tv와 TV", real_catalog.products) == ["portable_tv", "tv"]


def test_new_category_and_aliases_are_read_from_catalogue_data():
    from core.catalog_query import category_metadata, categories_in_text, query_products
    p = product("N1", "new_appliance", options={"category_label": "새가전", "category_aliases": "새 가전|신규가전",
                "aliases": "신형 추천모델|별칭 모델", "sales_code": "SALE-100", "model_code": "BODY-100"})
    assert category_metadata([p]) == [{"id": "new_appliance", "label": "새가전", "aliases": ["new_appliance", "새가전", "새 가전", "신규가전"]}]
    assert categories_in_text("신규가전부터 볼래", [p]) == ["new_appliance"]
    for query in ("별칭 모델", "sale-100", "body-100"):
        assert query_products([p], query, category="dishwasher", global_model_query=True) == [p]
        assert query_products([p], query, category="dishwasher") == []


def test_shared_name_query_keeps_color_and_spec_variants():
    from core.catalog_query import query_products
    beige = product("N-1", name="같은 정수기", cmf_options=[{"color": "베이지"}])
    white = product("N-2", name="같은 정수기", cmf_options=[{"color": "화이트"}])
    assert query_products([beige, white], "같은 정수기") == [beige, white]
    assert query_products([beige, white], "정수기 베이지") == [beige]
    assert query_products([beige, white], "N-") == [beige, white]


def test_lookup_does_not_hide_unlisted_unpriced_or_missing_3d_models():
    from core.catalog_query import query_products
    p = product(listed=False, price_krw=None, model_3d=None, sale_status="DISCONTINUED")
    assert query_products([p], p.sku) == [p]
    assert not p.on_sale and not p.model_3d


def test_model_mentions_use_registered_identifiers_and_do_not_match_suffixes(real_catalog):
    from core.catalog_query import model_matches_in_text
    found = model_matches_in_text("due6bg 말고 WU 923 ACB 보고 싶어", real_catalog.products)
    assert [p.sku for p in found] == ["DUE6BG", "WU923ACB"]
    assert model_matches_in_text("NOTWU923ACBX 보고 싶어", real_catalog.products) == []


def test_shared_model_code_returns_all_registered_color_variants(real_catalog):
    from core.catalog_query import query_products
    model_code = "65NU850BENA"
    expected = [p.sku for p in real_catalog.products if p.options.get("model_code") == model_code]
    found = query_products(real_catalog.products, model_code, category="dishwasher", global_model_query=True)
    assert expected and [p.sku for p in found] == expected


def test_empty_or_unknown_lookup_is_safe(real_catalog):
    from core.catalog_query import query_products, model_matches_in_text
    assert query_products(real_catalog.products, "unregisteredXYZ987") == []
    assert query_products(real_catalog.products, " ") == real_catalog.products
    assert model_matches_in_text("", real_catalog.products) == []
