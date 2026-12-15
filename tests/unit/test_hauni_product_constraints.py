from types import SimpleNamespace

import pytest

from core import ai_products
from core.models import Product
from recommender.finder import Conditions, find_products


def test_compute_positive_categories_without_changing_mentioned_categories():
    text = "김치는 안 먹어서 김치냉장고 말고 그냥 냉장고"
    assert ai_products.categories_named(text) == ["kimchi_refrigerator", "refrigerator"]
    assert ai_products.categories_requested(text) == ["refrigerator"]
    assert ai_products.rule_based_products(text).conditions() == {"category": "refrigerator"}
    assert ai_products.categories_requested("김냉하고 식세기 둘 다") == ["kimchi_refrigerator", "dishwasher"]
    assert ai_products.categories_requested("냉장고는 빼고") == []


@pytest.mark.parametrize(("prompt", "conditions"), [
    ("200만원대 식기세척기", {"category": "dishwasher", "price_min": 2_000_000, "price_max": 2_999_999}),
    ("150만 원부터 250만 원까지 식기세척기", {"category": "dishwasher", "price_min": 1_500_000, "price_max": 2_500_000}),
    ("65인치 TV 추천해 줘", {"category": "tv", "screen_inches": 65}),
    ("200만 원 넘지 않는 냉장고", {"category": "refrigerator", "price_max": 2_000_000}),
    ("200만원 초과하지 않는 냉장고", {"category": "refrigerator", "price_max": 2_000_000}),
    ("65인치보다 큰 TV", {"category": "tv"}),
    ("65인치보다 작은 TV", {"category": "tv"}),
    ("냉장고 600에서 800리터 사이", {"category": "refrigerator", "capacity_min": 600, "capacity_max": 800}),
    ("600L~800L 냉장고", {"category": "refrigerator", "capacity_min": 600, "capacity_max": 800}),
])
def test_conditions_match_stated_ranges_and_tv_class(prompt, conditions):
    assert ai_products.rule_based_products(prompt).conditions() == conditions


def test_finder_filters_actual_tv_class_before_limiting(catalog_tvs):
    want = ai_products.rule_based_products("65인치 TV")
    found = find_products(catalog_tvs, Conditions(**want.conditions(), limit=3))
    assert [row["product"]["sku"] for row in found["items"]] == ["65QNED65BBA", "OLED65C5ENA"]


@pytest.fixture
def catalog_tvs():
    from core import config
    import json
    rows = json.loads((config.ROOT / "data/catalog/products.json").read_text(encoding="utf8"))["products"]
    selected = {row["sku"]: Product.model_validate(row) for row in rows
                if row["sku"] in {"OLED77B6BNA", "65QNED65BBA", "OLED65C5ENA"}}
    return [selected[sku] for sku in ("OLED77B6BNA", "65QNED65BBA", "OLED65C5ENA")]


@pytest.mark.parametrize(("prompt", "explicit"), [
    ("깊이 70cm 안에 들어가는 김치냉장고", {"category": "kimchi_refrigerator", "space_d": 700}),
    ("300만 원 이하 냉장고 보여 줘", {"category": "refrigerator", "price_max": 3_000_000}),
    ("65인치 TV 추천해 줘", {"category": "tv", "screen_inches": 65}),
    ("김치냉장고 말고 그냥 냉장고", {"category": "refrigerator"}),
    ("베이지색 김치냉장고 있어?", {"category": "kimchi_refrigerator", "color": "베이지"}),
    ("800L 이상 화이트 냉장고", {"category": "refrigerator", "color": "화이트", "capacity_min": 800}),
    ("일반형 냉장고 400만 원 이하", {"category": "refrigerator", "install": "freestanding", "price_max": 4_000_000}),
])
def test_successful_provider_respects_explicit_facts(prompt, explicit):
    incomplete = ai_products.ProductIntent(wants_products=False, also_style=False, category="dishwasher")
    parse = lambda **_: SimpleNamespace(stop_reason="end_turn", parsed_output=incomplete)
    fake = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    got = ai_products.interpret_products(prompt, client=fake)
    assert got.engine == "claude" and got.wants_products
    assert got.conditions() == explicit


@pytest.mark.parametrize(("prompt", "provider_fields", "expected"), [
    ("200만원 미만 냉장고", {"price_min": 1_000_000, "price_max": 2_000_000},
     {"category": "refrigerator", "price_max": 1_999_999}),
    ("65인치 이상 TV", {"screen_inches": 65, "space_w": 1651}, {"category": "tv"}),
    ("200만 원 넘지 않는 냉장고", {"price_max": 2_000_000}, {"category": "refrigerator", "price_max": 2_000_000}),
    ("200만원 초과하지 않는 냉장고", {"price_max": 2_000_000}, {"category": "refrigerator", "price_max": 2_000_000}),
    ("65인치보다 큰 TV", {}, {"category": "tv"}),
    ("65인치보다 작은 TV", {}, {"category": "tv"}),
    ("김치냉장고는 빼고", {"category": "kimchi_refrigerator"}, {}),
    ("베이지 말고 화이트 냉장고", {"color": "화이트"}, {"category": "refrigerator", "color": "화이트"}),
    ("100~200만원 냉장고", {"price_min": 1_000_000, "price_max": 2_000_000},
     {"category": "refrigerator", "price_min": 1_000_000, "price_max": 2_000_000}),
    ("냉장고 600에서 800리터 사이", {"capacity_min": 720, "capacity_max": 880},
     {"category": "refrigerator", "capacity_min": 600, "capacity_max": 800}),
    ("광파오븐 블랙으로", {}, {"category": "oven", "color": "블랙"}),
])
def test_provider_retains_ambiguous_ranges_and_obeys_explicit_exclusions(prompt, provider_fields, expected):
    result = ai_products.ProductIntent(wants_products=True, also_style=False, **provider_fields)
    msg = SimpleNamespace(parsed=result)
    parse = lambda **_: SimpleNamespace(choices=[SimpleNamespace(message=msg)])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse)))
    got = ai_products.interpret_products_with_openai(prompt, client=client, provider="gemini")
    assert got.engine == "gemini" and got.conditions() == expected
    if not expected:
        assert not got.wants_products
