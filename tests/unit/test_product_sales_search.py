"""카탈로그 ID를 유지해도 첨부 판매 코드로 같은 제품을 찾는다."""
import json
from core.service import Catalog


def test_sales_and_body_codes_find_the_same_product_without_duplicate_catalog_rows(tmp_path):
    path=tmp_path/'products.json'
    path.write_text(json.dumps({'products':[{'sku':'65QNED65BBA','name':'LG QNED AI','category':'tv',
        'zone_fit':['living'],'install_type':'freestanding','source_url':None,'source_checked_at':None,
        'options':{'sales_code':'65QNED65BBS','model_code':'65QNED65BBA'}}]}),encoding='utf-8')
    catalog=Catalog([path])
    for query in ('65qned65bbs','65QNED65BBA'):
        assert [p.sku for p in catalog.search(query=query)]==['65QNED65BBA']
    assert catalog.search(query='65QNED65BBW')==[]
