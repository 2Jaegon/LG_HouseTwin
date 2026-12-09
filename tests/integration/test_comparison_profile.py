"""가구원·선택 공간 입력은 기존 선택을 보존하고, 같은 집의 단일 영역으로 비교한다."""
import copy
import json
import pytest
from fastapi.testclient import TestClient
from api import main
from core.service import Service, Catalog
from core.models import Product

@pytest.fixture
def home(tmp_path,monkeypatch):
    s=Service(storage=tmp_path/'st')
    s.catalog=Catalog([main.config.ROOT/'data/catalog/products.json'],main.config.ROOT/'data/catalog/lineup.json')
    monkeypatch.setattr(s,'_rebuild',lambda pid,*a,**k:{'project_id':pid,'scene_state':copy.deepcopy(s.get_project(pid)['scene_state'])})
    pid=s.create_project_from_usdz((main.config.ROOT/'data/samples/synthetic_room.usdz').read_bytes(),'s.usdz')['project_id']
    s.put_home_profile(pid,{'people':'4인 이상','area_m2':84,'remodel':'partial','planned':[{'category':'refrigerator','sku':'G646MEE021'}]*2,'spaces':{'kitchen':{'on':True,'sink':'keep','utility':'existing'}}})
    main.app.dependency_overrides[main.get_service]=lambda:s
    with TestClient(main.app) as c:
        z=c.post(f'/api/projects/{pid}/zones',json={'purpose':'utility','name':'선택 세탁실','polygon_m':[[1,1],[4,1],[4,3],[1,3]]}).json()
        yield s,c,pid,z['zone_id']
    main.app.dependency_overrides.clear()

def test_exact_four_and_selected_space_are_saved_without_replacing_existing_choices(home):
    s,c,p,z=home;before=s.get_home(p)
    r=c.put(f'/api/projects/{p}/home/profile',json={'people_count':4,'comparison_space':'utility','comparison_zone_id':z})
    assert r.status_code==200,r.text
    profile=r.json()['profile']
    assert profile['people_count']==4 and profile['people']=='4인 이상'
    assert profile['comparison_zone_id']==z and profile['comparison_space']=='utility'
    for key in ('planned','spaces','area_m2','remodel'):assert profile[key]==before['profile'][key]
    assert r.json()['owned']==before['owned']
    got=c.post(f'/api/projects/{p}/assembly/recommendations',json={'scope':'space','space':'utility','zone_id':z})
    assert got.status_code==200,got.text
    ctx=got.json()['planning_context'];assert ctx['household']['confirmed_count'] is True
    assert ctx['household']['people_count']==4 and ctx['household']['label']=='4인'
    assert ctx['selected_space']['area_m2']==6 and ctx['selected_space']['zone_id']==z
    assert ctx['selected_space']['purpose']=='utility'
    assert got.json()['recommendations'] and all(x['status']=='check' for x in got.json()['recommendations'])
    assert {x['category'] for x in got.json()['recommendations']}<={'washer','dryer','wash_tower','washer_dryer','styler'}

@pytest.mark.parametrize('count',[0,13,True,'4',4.5])
def test_exact_count_rejects_coercion_and_invalid_values_without_changing_profile(home,count):
    s,c,p,z=home;before=s.get_home(p)
    assert c.put(f'/api/projects/{p}/home/profile',json={'people_count':count}).status_code==422
    assert s.get_home(p)==before

def test_comparison_rejects_missing_and_different_purpose_zone_and_can_clear_selection(home):
    s,c,p,z=home;before=s.get_home(p)
    for fields in ({'comparison_space':'kitchen','comparison_zone_id':z},{'comparison_space':'utility','comparison_zone_id':'z_missing'}):
        assert c.put(f'/api/projects/{p}/home/profile',json=fields).status_code in (404,422)
        assert s.get_home(p)==before
    assert c.put(f'/api/projects/{p}/home/profile',json={'people_count':6,'comparison_space':'utility','comparison_zone_id':z}).status_code==200
    assert c.put(f'/api/projects/{p}/home/profile',json={'area_m2':90}).json()['profile']['people_count']==6
    got=c.put(f'/api/projects/{p}/home/profile',json={'comparison_space':None,'comparison_zone_id':None,'people_count':None})
    assert got.status_code==200 and got.json()['profile']['people_count'] is None
    assert got.json()['profile']['comparison_zone_id'] is None
    assert len(got.json()['profile']['planned'])==2

def test_space_request_never_borrows_a_different_zone_or_changes_selected_models(home):
    s,c,p,z=home;before=s.get_project(p)['scene_state']
    assert c.post(f'/api/projects/{p}/assembly/recommendations',json={'scope':'space','space':'living','zone_id':z}).status_code==422
    assert c.post(f'/api/projects/{p}/assembly/recommendations',json={'scope':'space','space':'utility','before_area':True,'zone_id':z}).status_code==422
    assert s.get_project(p)['scene_state']==before


def test_generic_space_kitchen_uses_the_same_wall_rules_as_kitchen_comparison(home):
    s,c,p,_=home
    zone=c.post(f'/api/projects/{p}/zones',json={'purpose':'kitchen','polygon_m':[[1,1],[4,1],[4,3],[1,3]]}).json()
    before=copy.deepcopy(s.get_project(p)['scene_state'])
    dedicated=c.post(f'/api/projects/{p}/assembly/recommendations',json={'scope':'kitchen','zone_id':zone['zone_id']})
    generic=c.post(f'/api/projects/{p}/assembly/recommendations',json={'scope':'space','space':'kitchen','zone_id':zone['zone_id']})
    assert dedicated.status_code==generic.status_code==200
    assert generic.json()==dedicated.json()
    assert s.get_project(p)['scene_state']==before

def test_capacity_comparison_uses_catalog_values_and_excludes_concave_gaps():
    from core.kitchen_context import recommend_space_appliances
    def washer(sku,kg):
        return Product.model_validate({'sku':sku,'name':sku,'category':'washer','zone_fit':['utility'],'install_type':'freestanding','product_dims_mm':{'w':700,'h':1000,'d':750},'options':{'wash_kg':kg},'sale_status':'ACTIVE','source_url':'https://www.lge.co.kr/washer/'+sku,'source_checked_at':'2026-12-08'})
    products=[washer('small',7),washer('large',25)];before=copy.deepcopy(products)
    ctx={'household':{'minimum_people':4,'confirmed_count':True,'people_count':4},'selected_space':{'purpose':'utility','polygon_m':[[0,0],[4,0],[4,4],[0,4]]}}
    got=recommend_space_appliances(products,ctx)
    assert got[0]['sku']=='large' and all(x['status']=='check' for x in got)
    ctx['household'].update(minimum_people=1,people_count=1)
    assert recommend_space_appliances(products,ctx)[0]['sku']=='small'
    ctx['selected_space']['polygon_m']=[[0,0],[4,0],[4,.4],[.4,.4],[.4,4],[0,4]]
    assert recommend_space_appliances(products,ctx)==[]
    assert products==before
