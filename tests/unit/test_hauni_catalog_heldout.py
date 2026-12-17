"""구현 예문과 별도로 잡은 수치·어순·품목 회귀 문장."""
from copy import deepcopy
import pytest
from core.appliance_needs import merge_needs, read_needs
from core.appliance_rank import rank_appliances
from core.hauni_draft import read_design_turn
from test_hauni_catalog_conditions import product, draft


@pytest.mark.parametrize('text,people,wanted',[
 ('다섯 식구예요. 제습기랑 청소기를 알아볼래요',5,['dehumidifier','vacuum']),
 ('저와 아내, 아들 하나가 살아요. 정수기를 사고 싶어요',3,['water_purifier']),
 ('세 명이 살고 세탁기, TV 순으로 살 거예요',3,['washer','tv']),
 ('여섯 명이고 오븐은 그대로 쓸래요. 공기청정기부터',6,['air_purifier']),
])
def test_varied_household_and_order(text,people,wanted):
    read=read_needs(text)
    assert read['people_count']==people and read['buy']==wanted


@pytest.mark.parametrize('text,expected',[
 ('건조기는 67만 원, 제습기는 39만 원 아래로 각각',{'dryer':670_000,'dehumidifier':390_000}),
 ('정수기는 119만 원이고 전자레인지는 31만 원 이내',{'water_purifier':1_190_000,'microwave':310_000}),
])
def test_changed_category_budget_numbers(text,expected):
    assert read_needs(text)['caps']==expected


@pytest.mark.parametrize('text,kind,axis,value',[
 ('제습기 본체 깊이 43cm 이하','body','d',430),
 ('건조기 설치 높이 1.1m 이내','space','h',1100),
 ('정수기 타공 폭 28mm 아래로','cutout','w',28),
])
def test_changed_dimension_units(text,kind,axis,value):
    got=read_needs(text)
    assert next(iter(got['dimensions'].values()))==[{'kind':kind,'axis':axis,'max_mm':value}]


@pytest.mark.parametrize('text',['2인용 식탁도 볼래','6인용 식탁을 놓고 싶어','3구 쿡탑 2대가 필요해'])
def test_spec_numbers_do_not_replace_known_household(text):
    assert 'people_count' not in read_needs(text)


def test_qty_two_plus_one_total_and_shortfall():
    products=[product('DRY11','dryer',430_000),product('AIR22','air_purifier',240_000)]
    needs={'wanted':['dryer','air_purifier'],'quantities':{'dryer':2,'air_purifier':1},'budget_krw':1_150_000,'budget_scope':'total'}
    out=rank_appliances(products,{},[],needs)
    assert out['combination']['total_krw']==1_100_000 and out['combination']['remaining_krw']==50_000
    needs['budget_krw']=1_000_000
    assert rank_appliances(products,{},[],needs)['combination']['deficit_krw']==100_000


def test_common_model_prefix_returns_variants_instead_of_unregistered():
    products=[product('WP77W','water_purifier',name='정수기 화이트'),product('WP77B','water_purifier',name='정수기 베이지')]
    out=rank_appliances(products,{},[],{'query':'wp77'})
    assert out['query_status']=='found' and set(out['rows'])=={'WP77W','WP77B'}
    assert rank_appliances(products,{},[],{'query':'WP88'})['query_status']=='unregistered'


def test_owned_purchase_interest_does_not_change_selected_quantity():
    original=draft({'wanted':['dryer']}); original['skus']=['KEPT','KEPT']
    d=deepcopy(original)
    out=read_design_turn('냉장고는 그대로 쓸게, 정수기만 새로 살래.',d)
    assert out['patch']['needs']['wanted']==['water_purifier']
    assert out['patch']['needs']['owned']==['refrigerator']
    assert not out['patch'].get('skus') and d==original


def test_explicit_model_selection_is_separate_from_inspection():
    products=[product('NEW77','dryer')]
    assert read_design_turn('NEW77 자세히 보여줘',draft(),products=products)['patch']=={}
    selected=read_design_turn('NEW77 설계에 담아줘',draft(),products=products)
    assert selected['patch']['skus']==['NEW77']
