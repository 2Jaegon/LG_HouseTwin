"""R7 실물 파일 교체·단일 활성 파일·기존 배치와 제조사 사실 보존."""
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest
from core.service import Catalog
from tests.catalog_history import before_jiyeon_installation_updates, before_all_model_envelope_reviews
from .test_product_models import read_glb, bbox_mm

ROOT=Path(__file__).resolve().parents[2]
MODELS=ROOT/'apps/web/models/products'
read=lambda p:json.loads(p.read_text(encoding='utf-8'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
canonical=lambda a:hashlib.sha256(json.dumps(a,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
FIX=read(ROOT/'tests/fixtures/laundry-r7.json')
REG=read(ROOT/'data/catalog/laundry_r6.json')
INDEX=read(MODELS/'index.json')['models']
HANDOFF=read(MODELS/'handoff.json')['models']


def test_active_revision_is_r7_and_all_56_identities_are_unique():
    assert REG['revision']==FIX['revision']
    assert REG['archive_sha256']==FIX['archive_sha256']
    assert len(REG['models'])==len({m['sales_code'] for m in FIX['models']})==56
    assert Counter(m['category'] for m in REG['models'].values())=={'washer':16,'dryer':20,'wash_tower':20}
    assert canonical(REG['pairs'])==FIX['baseline']['pairs_sha256']


@pytest.mark.parametrize('model',FIX['models'],ids=lambda m:m['sku'])
def test_each_model_uses_the_exact_r7_bytes_once_with_compatible_motion(model):
    sku=model['sku'];entry=INDEX[sku];row=REG['models'][sku]
    assert entry['file']==model['web_file']
    assert sha(MODELS/entry['file'])==entry['asset_sha256']==model['web_sha256']
    assert list(MODELS.glob(sku+'-interactive-*.glb'))==[MODELS/entry['file']]
    assert row['raw_sha256']==HANDOFF[sku]['raw_sha256']==model['raw_sha256']
    assert row['asset_revision']=='R7' and HANDOFF[sku]['package_id']==FIX['revision']
    assert row['archive_sha256']==HANDOFF[sku]['archive_sha256']==FIX['archive_sha256']
    assert row['full_sales_code']==model['sales_code'] and row['physical_installation_approved'] is False
    rig=read(MODELS/entry['rig']);doc=read_glb(MODELS/entry['file'])
    assert rig['package_id']==FIX['revision'] and rig['physical_collision_eligible'] is False
    hinges={'DoorHingeWasher','DoorHingeDryer'} if row['category']=='wash_tower' else {'DoorHinge'}
    assert set(rig['hinges'])==hinges <= {n.get('name') for n in doc['nodes']}
    assert all(h['official_max_deg'] is None for h in rig['hinges'].values())
    actual=bbox_mm(doc)
    for axis in ('w','h','d'):assert actual[axis]==pytest.approx(model['bbox_mm'][axis],abs=1)


def test_new_selection_has_only_r7_models_and_existing_legacy_products_stay_readable():
    cats={'washer','dryer','wash_tower'}
    catalog=Catalog([ROOT/'data/catalog/products.json'],ROOT/'data/catalog/lineup.json')
    withdrawn=set(read(ROOT/'data/catalog/lineup.json')['withdrawn'])  # 2026-12-20 감사에서 뺀 세탁기·워시타워
    expected={m['sku'] for m in FIX['models']} - {'RG20GN'} - withdrawn
    assert {p.sku for p in catalog.products if p.listed and p.category in cats}==expected
    assert len(FIX['retired'])==44
    for sku in FIX['retired']:
        assert catalog.get(sku).listed is False
        assert sku in INDEX  # 기존 집의 모델을 다른 SKU로 바꾸거나 삭제하지 않는다.
    assert catalog.get('RG20GN').purchase_eligible is False and 'RG20GN' in INDEX


def test_replaced_r6_files_are_recoverable_outside_web_and_towers_are_reused():
    report=read(ROOT/'data/models/laundry-r7-2026-12-09.json')
    assert report['archive_sha256']==FIX['archive_sha256']
    assert report['changed_models']==36 and report['reused_models']==20
    assert report['retired_from_new_selection']==FIX['retired']
    for m in FIX['models']:
        if m['changed']:
            assert not (MODELS/m['previous_file']).exists()
            assert sha(ROOT/report['archive']/m['previous_file'])==m['previous_sha256']
        else:assert m['previous_file']==m['web_file'] and m['category']=='wash_tower'
    used={v['file'] for v in INDEX.values()}|{v['file'] for v in read(MODELS/'companions.json')['models'].values()}
    assert {p.name for p in MODELS.glob('*.glb')}==used
    assert sum((MODELS/n).stat().st_size for n in used)<275_000_000


def test_product_facts_and_non_laundry_models_and_choices_are_unchanged():
    ids={m['sku'] for m in FIX['models']};base=FIX['baseline']
    products=before_jiyeon_installation_updates(read(ROOT/'data/catalog/products.json')['products']);cats={p['sku']:p['category'] for p in products}
    # 설치가이드 이격(옆·위·뒤 여유, 필요 공간, 근거 메모)은 R7 뒤에 따로 넣었으니 그 제품의 세 필드만 빼고 대조한다
    spec=importlib.util.spec_from_file_location('setup_guide',ROOT/'tools/catalog/add_setup_guide_clearance.py')
    guide_tool=importlib.util.module_from_spec(spec);spec.loader.exec_module(guide_tool)
    guided={sku for rule in guide_tool.RULES for sku in rule[0]};guide=('clearance_mm','required_space_mm','spec_notes')
    assert canonical([{k:v for k,v in p.items() if not (p['sku'] in guided and k in guide)} for p in products])==base['products_without_setup_guide_sha256']
    assert canonical({k:v for k,v in INDEX.items() if k not in ids})==base['non_laundry_index_sha256']
    assert canonical({k:v for k,v in before_all_model_envelope_reviews(HANDOFF).items() if k not in ids})==base['non_laundry_handoff_sha256']
    lineup=read(ROOT/'data/catalog/lineup.json');lineup={**lineup['models'],**lineup['withdrawn']}
    assert canonical({k:v for k,v in lineup.items() if cats.get(k) not in {'washer','dryer','wash_tower'}})==base['non_laundry_lineup_sha256']
