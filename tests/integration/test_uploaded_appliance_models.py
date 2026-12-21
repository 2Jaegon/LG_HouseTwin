"""첨부 80개 제품의 실제 선택/형상/색상/교체·보존 계약."""
from collections import Counter
from functools import lru_cache
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest
from core.service import Catalog
from tests.catalog_history import before_jiyeon_installation_updates
from .test_product_models import bbox_mm, read_glb

ROOT=Path(__file__).resolve().parents[2]
MODELS=ROOT/'apps/web/models/products'
FIXTURE=json.loads((ROOT/'tests/fixtures/uploaded-appliances-2026-12-07.json').read_text(encoding='utf-8'))
TARGET={m['sku'] for m in FIXTURE['models']}
MANIFEST=ROOT/'data/models/uploaded-appliances-2026-12-07.json'


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def canonical(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


@lru_cache
def manifest():
    assert MANIFEST.is_file(),'첨부 모델 이관 출처·checksum 기록이 필요하다'
    return read(MANIFEST)


@lru_cache
def installed_files():return {f['source_key']:f for f in manifest()['files']}


@lru_cache
def doc(file):return read_glb(MODELS/file)


def test_all_uploaded_models_are_registered_and_visible_without_duplicate_tv_identities():
    idx,lineup=read(MODELS/'index.json')['models'],read(ROOT/'data/catalog/lineup.json')['models']
    assert TARGET<=set(idx),sorted(TARGET-set(idx))
    assert TARGET<=set(lineup),sorted(TARGET-set(lineup))
    catalog=Catalog([ROOT/'data/catalog/products.json'],ROOT/'data/catalog/lineup.json')
    for model in FIXTURE['models']:
        product=catalog.get(model['sku'])
        assert product.on_sale and product.listed and not product.demo_only,model['sku']
        assert product.category==model['category']
        if model['category']=='tv':
            assert product.options['sales_code']==model['incoming_sku']
    assert len({m['app_sku'] for m in manifest()['models']})==80
    assert Counter(p.category for p in (catalog.get(m['sku']) for m in FIXTURE['models']))==dict.fromkeys(('tv','air_purifier','water_purifier','cooktop'),20)


@pytest.mark.parametrize('model',FIXTURE['models'],ids=lambda m:m['incoming_sku'])
def test_uploaded_shape_material_variant_and_datum_are_preserved_without_resizing(model):
    entry=read(MODELS/'index.json')['models'][model['sku']]
    source=FIXTURE['glbs'][model['source_key']]
    info=installed_files()[model['source_key']]
    assert info['raw_sha256']==source['source_sha256']
    assert info['output_file']==entry['file'] and digest(MODELS/entry['file'])==info['output_sha256']
    gltf=doc(entry['file'])
    assert 'EXT_meshopt_compression' in gltf.get('extensionsUsed',[])
    assert Counter(n.get('name','') for n in gltf['nodes'])==Counter(source['node_names'])
    assert sum(len(m['primitives']) for m in gltf['meshes'])==source['primitive_count']
    assert {v['name'] for v in gltf['extensions']['KHR_materials_variants']['variants']}==set(source['variants'])
    assert entry['variant']==model['variant'] and entry['variant'] in source['variants']
    actual=bbox_mm(gltf)
    for axis in ('w','h','d','y0','cx','cz'):
        assert actual[axis]==pytest.approx(source['bbox_mm'][axis],abs=.15),(model['sku'],axis)
    handoff=read(MODELS/'handoff.json')['models'][model['sku']]
    assert handoff['y0_mm']==pytest.approx(actual['y0'],abs=1)


def test_separate_water_purifier_faucets_keep_their_real_files_and_offsets():
    installed=read(MODELS/'companions.json')['models']
    for model in FIXTURE['models']:
        if not model['companion_source_key']:continue
        info=installed_files()[model['companion_source_key']]
        companion=installed[model['sku']]
        assert companion['file']==info['output_file']
        assert companion['offset_m']==model['companion']['offset_m']
        assert companion['variant']==model['companion']['variant']
        assert digest(MODELS/companion['file'])==info['output_sha256']
        source=FIXTURE['glbs'][model['companion_source_key']]
        actual=bbox_mm(doc(companion['file']))
        for axis in ('w','h','d','y0','cx','cz'):
            assert actual[axis]==pytest.approx(source['bbox_mm'][axis],abs=.15)


def test_unrelated_products_and_shared_files_are_preserved_and_replaced_files_are_recoverable():
    baseline=FIXTURE['baseline']
    laundry=read(ROOT/'data/models/laundry-r6-2026-12-08.json')
    r7=read(ROOT/'data/models/laundry-r7-2026-12-09.json')
    # 원래80모델 이관의 보존 해시는 그대로 둔다. 이후 명시 교체된 R6 행만 해당 직전 행으로 복원해 대조한다.
    def before_laundry(kind,rows):
        result=dict(rows)
        for revision in (r7,laundry):
            for sku,old in revision['previous_metadata'].get(kind,{}).items():
                if old is None:result.pop(sku,None)
                else:result[sku]=old
        return result
    for key,path in (('index',MODELS/'index.json'),('lineup',ROOT/'data/catalog/lineup.json'),('companions',MODELS/'companions.json')):
        data=read(path)
        assert canonical({k:v for k,v in before_laundry(key,{**data['models'],**data.get('withdrawn',{})}).items() if k not in TARGET})==baseline[f'{key}_untargeted_sha256']
    tv={m['sku'] for m in FIXTURE['models'] if m['category']=='tv'}
    old=laundry['previous_metadata']['catalog']
    catalog=[old.get(p['sku'],p) for p in before_jiyeon_installation_updates(read(ROOT/'data/catalog/products.json')['products'])]
    # 설치가이드 이격(옆·위·뒤 여유, 필요 공간, 그 근거 메모)은 이관 뒤에 따로 넣었으니 그 제품의 세 필드만 빼고 대조한다
    spec=importlib.util.spec_from_file_location('setup_guide',ROOT/'tools/catalog/add_setup_guide_clearance.py')
    guide_tool=importlib.util.module_from_spec(spec);spec.loader.exec_module(guide_tool)
    guided={sku for rule in guide_tool.RULES for sku in rule[0]}
    guide=('clearance_mm','required_space_mm','spec_notes')
    rows=[{k:v for k,v in p.items() if not (p['sku'] in guided and k in guide)} for p in catalog if p is not None and p['sku'] not in tv]
    assert canonical(rows)==baseline['catalog_untargeted_without_setup_guide_sha256']
    archives={a['file']:a for a in manifest()['archived_models']}
    archives.update({a['file']:{**a,'archive_file':laundry['archive']+'/'+a['file']} for a in laundry['archived_files']})
    for old,sha in baseline['old_models'].items():
        path=MODELS/old if (MODELS/old).is_file() else ROOT/archives[old]['archive_file']
        assert digest(path)==sha,old
