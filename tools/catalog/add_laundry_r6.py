"""기존53개의 공식 본체·가격은 보존하고 R6 신규3개와 구매/보유품 구분을 추가한다."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def update_catalog(catalog, registry):
    known={product['sku']:product for product in catalog['products']}
    for sku,row in registry['models'].items():
        if sku in known:
            continue
        dims=row['dimensions_mm']
        opened=(row.get('motion') or {}).get('official_open_depth') or {}
        amount=opened.get('value')
        door=amount-dims['depth'] if isinstance(amount,(float,int)) and amount>dims['depth'] else None
        tower=row['category']=='wash_tower'
        product={'sku':sku,'name':row['name'],'category':row['category'],'zone_fit':['utility'],
            'install_type':'freestanding','product_dims_mm':dict(zip('whd',[dims['width'],dims['height'],dims['depth']])),
            'required_space_mm':{'w':None,'h':None,'d':None},'clearance_mm':{'side':None,'top':None,'back':None},
            'door_swing_mm':door,'cutout_mm':{'w':None,'h':None,'d':None},
            'spec_notes':['LG 공식 제품 본체 치수. 적층 키트 실장 높이·현장 설치 승인이 아니다.',
                '전달받은 모델 묶음 R6로 표현한다. 제조사 설치 도면을 대신하지 않는다.',
                '도어 열림 깊이는 전체 제품의 공식 열린 깊이에서 닫힌 깊이를 뺀 값이며, 개별 문 각도·스윕·적층 위치를 뜻하지 않는다.'],
            'options':{'purchase_eligible':'true' if row['purchase_eligible'] else 'false',
                **({'wash_kg':25,'dry_kg':21} if tower else {'dry_kg':20})},
            'cmf_options':[{'color':row['finish']['name'],'material':None,'finish':None,'hex_approx':row['finish'].get('hex_approx')}],
            'source_url':row['source']['url'],'source_checked_at':registry['checked_at'],
            'sale_status':row['sale_status'],'sale_checked_at':registry['checked_at'],
            'price_krw':row['price_krw'],'price_checked_at':row['source']['checked_at'],
            'energy_grade':None if tower else 3,'energy_parts':{'세탁':1,'건조':1} if tower else {},
            'energy_checked_at':registry['checked_at'],'model_3d':None,'demo_only':False}
        if not row['purchase_eligible']:
            product['spec_notes'].append('LGE.COM은 제품정보만 제공한다. 신규 구매 추천에서 제외하고 명시한 기존 보유품으로만 사용한다.')
        catalog['products'].append(product)
        known[sku]=product
    return catalog


if __name__=='__main__':
    catalog_file=ROOT/'data/catalog/products.json'
    registry=json.loads((ROOT/'data/catalog/laundry_r6.json').read_text(encoding='utf8'))
    catalog=json.loads(catalog_file.read_text(encoding='utf8'))
    before=len(catalog['products'])
    update_catalog(catalog,registry)
    catalog_file.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('신규 제품',len(catalog['products'])-before,'개. 기존 제품 본체·가격 변경 없음')
