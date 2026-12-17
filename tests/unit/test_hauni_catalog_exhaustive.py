"""실제 카탈로그 전체를 대화 해석 → 추천 카드 경로로 검증한다."""
from pathlib import Path

import pytest

from core.appliance_needs import read_needs
from core.appliance_rank import rank_appliances
from core.catalog_query import category_metadata
from core.service import Catalog


@pytest.mark.slow
def test_every_actual_appliance_model_and_category_reaches_conversation_results():
    root=Path(__file__).resolve().parents[2]
    catalog=Catalog([root/'data/catalog/products.json'],root/'data/catalog/lineup.json')
    products=[p for p in catalog.products if not p.demo_only]
    assert products
    missing=[]
    for product in products:
        out=rank_appliances(products,{},[],{'query':product.sku,'wanted':['dishwasher']})
        requested=[g for g in out['groups'] if g['requested']]
        first=requested[0]['skus'][0] if requested and requested[0]['skus'] else None
        if first!=product.sku:
            missing.append((product.sku,first))
    assert missing==[]
    for category in category_metadata(products):
        read=read_needs(category['label']+' 보여줘',products)
        assert category['id'] in read['buy'], (category,read)
