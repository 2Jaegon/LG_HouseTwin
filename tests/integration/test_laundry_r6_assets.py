"""56개 실제 interactive GLB·SKU·문 rig·썸네일의 재현 가능한 이관 계약."""
import hashlib
import json
from pathlib import Path

import pytest

from core import config
from core.service import Catalog
from tests.integration.test_product_models import read_glb

ROOT=Path(__file__).resolve().parents[2]
REGISTRY=json.loads((ROOT/'data/catalog/laundry_r6.json').read_text(encoding='utf8'))
CATALOG={p['sku']:p for p in json.loads((ROOT/'data/catalog/products.json').read_text(encoding='utf8'))['products']}
MODELS=ROOT/'apps/web/models/products'
INDEX=json.loads((MODELS/'index.json').read_text(encoding='utf8'))['models']
HANDOFF=json.loads((MODELS/'handoff.json').read_text(encoding='utf8'))['models']


@pytest.mark.parametrize('sku',REGISTRY['models'])
def test_each_exact_sku_keeps_official_body_dimensions_name_and_source(sku):
    row=REGISTRY['models'][sku]
    product=CATALOG[sku]
    dimensions=row['dimensions_mm']
    assert product['product_dims_mm']==dict(zip('whd',[dimensions['width'],dimensions['height'],dimensions['depth']]))
    assert product['category']==row['category'] and '\ufffd' not in product['name']
    assert product['source_url'].startswith('https://www.lge.co.kr/') and product['source_checked_at']


@pytest.mark.parametrize('sku',REGISTRY['models'])
def test_each_interactive_glb_has_verified_encoded_and_original_hashes_and_exact_door_nodes(sku):
    row=REGISTRY['models'][sku]
    entry=INDEX[sku]
    asset=MODELS/entry['file']
    assert hashlib.sha256(asset.read_bytes()).hexdigest()==entry['asset_sha256']
    assert HANDOFF[sku]['raw_sha256']==row['raw_sha256']
    gltf=read_glb(asset)
    assert 'EXT_meshopt_compression' in gltf['extensionsRequired'] and not gltf.get('animations')
    rig=json.loads((MODELS/entry['rig']).read_text(encoding='utf8'))
    doors={'DoorHingeWasher','DoorHingeDryer'} if row['category']=='wash_tower' else {'DoorHinge'}
    assert set(rig['hinges'])==doors
    assert doors <= {node.get('name') for node in gltf['nodes']}
    assert all(hinge.get('official_max_deg') is None for hinge in rig['hinges'].values())
    assert rig['physical_collision_eligible'] is False


@pytest.mark.parametrize('sku',REGISTRY['models'])
def test_each_model_has_a_real_product_thumbnail(sku):
    image=ROOT/'apps/web/img/products'/f'{sku}.webp'
    data=image.read_bytes()
    assert data[:4]==b'RIFF' and data[8:12]==b'WEBP' and len(data)>200


def test_one_body_units_are_single_products_and_info_only_dryer_is_existing_use_only():
    assert len(REGISTRY['models'])==56
    assert sum(row['category']=='wash_tower' for row in REGISTRY['models'].values())==20
    assert sum(row['category']=='washer' for row in REGISTRY['models'].values())==16
    assert sum(row['category']=='dryer' for row in REGISTRY['models'].values())==20
    catalog=Catalog([ROOT/'data/catalog/products.json'],ROOT/'data/catalog/lineup.json')
    info=catalog.get('RG20GN')
    assert not info.listed and not info.on_sale and 'RG20GN' in INDEX
    assert info.options['purchase_eligible']=='false'
    assert all(catalog.get(sku).category=='wash_tower' for sku,row in REGISTRY['models'].items() if row['category']=='wash_tower')
