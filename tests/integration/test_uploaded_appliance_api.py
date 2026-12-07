"""실제 카탈로그→API 선택→새 모델 정적 파일→배치 판정의 연결."""
import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from api import main
from core.models import Room
from core.service import Catalog,Service

ROOT=Path(__file__).resolve().parents[2]
MANIFEST=json.loads((ROOT/'data/models/uploaded-appliances-2026-12-07.json').read_text(encoding='utf-8'))


@pytest.fixture
def env(tmp_path):
    svc=Service(storage=tmp_path/'st',catalog=Catalog([ROOT/'data/catalog/products.json'],ROOT/'data/catalog/lineup.json'))
    main.app.dependency_overrides[main.get_service]=lambda:svc
    with TestClient(main.app) as client:
        yield svc,client
    main.app.dependency_overrides.clear()


def test_all_eighty_can_be_selected_and_serve_the_exact_replacement_models_and_thumbnails(env):
    _,client=env
    products={p['sku']:p for p in client.get('/api/catalog').json()}
    variants={v['sku']:v for f in client.get('/api/catalog/families').json() for v in f['variants']}
    checked=set()
    for model in MANIFEST['models']:
        sku=model['app_sku']
        assert sku in products and sku in variants
        assert products[sku]['listed'] and not products[sku]['demo_only']
        assert variants[sku]['thumb']==f'img/products/{sku}.webp'
        for url,sha in ((f"/models/products/{model['output_file']}",model['output_sha256']),
                        ('/'+model['thumbnail_file'].removeprefix('apps/web/'),model['thumbnail_sha256'])):
            if url in checked:continue
            result=client.get(url)
            assert result.status_code==200,url
            assert hashlib.sha256(result.content).hexdigest()==sha,url
            checked.add(url)
        if products[sku]['category']=='tv':
            assert sku in {p['sku'] for p in client.get('/api/catalog',params={'q':model['incoming_sku']}).json()}


def test_real_uploaded_air_purifier_placement_keeps_official_size_and_visible_review(env):
    svc,client=env
    pid=svc.create_project_from_usdz((ROOT/'data/samples/synthetic_room.usdz').read_bytes(),'uploaded-api.usdz')['project_id']
    svc._save_room(pid,Room(walls=[],floor=[[0,0],[8,0],[8,8],[0,8]]))
    result=client.post(f'/api/projects/{pid}/placements',json={'sku':'AS155GWDL','center_xz':[4,4],'yaw_rad':0})
    assert result.status_code==200,result.text
    placement=result.json()['placement']
    official=svc.catalog.get('AS155GWDL').product_dims_mm
    assert placement['size_m']==[official.w/1000,official.h/1000,official.d/1000]
    assert placement['model_review']['state']=='check'
    assert placement['verdict'] in ('conditional','unknown')
    assert placement['env_m']['left']>0 and placement['env_m']['front']>0
    saved=client.get(f'/api/projects/{pid}').json()['scene_state']['placements']
    assert next(p for p in saved if p['placement_id']==placement['placement_id'])['model_review']==placement['model_review']
