"""공식 ACTIVE와 정보전용/보유품 사용을 구매 가능으로 혼동하지 않는다."""
import json
import pytest
from core.models import Product
from core.service import Catalog


def product(eligible):
    return Product(sku='INFO', name='정보 전용 시험 모델', category='dryer', zone_fit=[], install_type='freestanding',
                   product_dims_mm={'w': 700, 'h': 990, 'd': 830}, source_url=None, source_checked_at=None,
                   sale_status='ACTIVE', options={'purchase_eligible': eligible})


@pytest.mark.parametrize('eligible', ['false', 0.0])
def test_information_only_active_model_is_not_on_sale(eligible):
    p = product(eligible)
    assert p.sale_status == 'ACTIVE'
    assert p.on_sale is False


@pytest.mark.parametrize('with_lineup', [False, True])
def test_all_catalog_mode_keeps_owned_model_but_hides_purchase_entry(tmp_path, with_lineup):
    source = tmp_path / 'products.json'
    source.write_text(json.dumps({'products': [product('false').model_dump()]}), encoding='utf-8')
    lineup = tmp_path / 'lineup.json'
    lineup.write_text(json.dumps({'models': {'INFO': {'family_id': 'info'}}}), encoding='utf-8')
    catalog = Catalog([source], lineup=lineup if with_lineup else None)
    p = catalog.get('INFO')
    assert p.sale_status == 'ACTIVE'
    assert p.product_dims_mm.h == 990
    assert p.listed is False
