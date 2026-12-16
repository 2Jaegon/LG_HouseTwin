"""PR #253: full catalog intent, atomic conditions, read-only comparisons and quantity-aware rank."""
from copy import deepcopy

import pytest

from core.appliance_needs import merge_needs, read_needs
from core.appliance_rank import rank_appliances
from core.hauni_draft import read_design_turn
from core.models import Product


def product(sku, category, price=500_000, w=300, name=None, **options):
    return Product.model_validate(dict(sku=sku, name=name or sku, category=category, zone_fit=['kitchen'],
        install_type='freestanding', product_dims_mm={'w':w,'h':800,'d':500}, source_url=None,
        source_checked_at=None, sale_status='ACTIVE', price_krw=price, options=options))


def draft(needs=None):
    return {'area_first':True, 'zone_id':'k1', 'zones':[{'zone_id':'k1','name':'주방','purpose':'kitchen'}],
            'scope':'kitchen', 'needs':needs or {}, 'skus':['OWNED-SKU'], 'asked':'appliance_selection'}


@pytest.mark.parametrize('text,wanted', [
    ('정수기 보여줘',['water_purifier']), ('워시타워랑 건조기 비교하고 싶어',['wash_tower','dryer']),
    ('공기청정기부터 TV도 볼래',['air_purifier','tv']), ('냉장고는 그대로 쓰고 정수기만 살래',['water_purifier']),
    ('냉장고는 그대로, 김치냉장고만 바꿀래',['kimchi_refrigerator'])])
def test_all_categories_and_ownership(text,wanted):
    assert read_needs(text)['buy']==wanted


def test_atomic_correction_replace_and_budget():
    previous={'wanted':['cooktop','dishwasher'], 'owned':['refrigerator'], 'budget_krw':1_500_000,'prefs':{'color':'베이지'}}
    got=merge_needs(previous,read_needs('식기세척기는 빼고 정수기만 볼게. 예산도 80만 원으로 바꿔줘.'))
    assert got['wanted']==['water_purifier']
    assert got['excluded']==['dishwasher']
    assert got['owned']==['refrigerator']
    assert got['budget_krw']==800_000
    assert got['prefs']['color']=='베이지'
    assert merge_needs(got,read_needs('건조기도'))['wanted']==['water_purifier','dryer']


def test_clear_budget_keeps_other_conditions():
    previous={'wanted':['water_purifier'],'budget_krw':800_000,'budget_scope':'total',
              'caps':{'water_purifier':700_000},'prefs':{'color':'화이트'},'quantities':{'water_purifier':2}}
    got=merge_needs(previous,read_needs('예산 제한만 풀어'))
    assert got['budget_krw'] is None and got['caps']=={}
    assert got['wanted']==previous['wanted'] and got['prefs']==previous['prefs'] and got['quantities']==previous['quantities']


def test_separate_category_and_unit_budgets():
    got=read_needs('인덕션은 80만 원, 식기세척기는 120만 원 이하로 각각')
    assert got['caps']=={'cooktop':800_000,'dishwasher':1_200_000}
    got=read_needs('건조기 두 대를 한 대당 90만 원 이하로')
    assert got['quantities']=={'dryer':2} and got['unit_caps']=={'dryer':900_000}


@pytest.mark.parametrize('text,count,burners,quantity',[
    ('셋이 살고 3구 인덕션 한 대가 필요해',3,3,1),
    ('다섯 명이고 인덕션 두 대를 4구로 살래',5,4,2),
])
def test_numbers_keep_their_meaning(text,count,burners,quantity):
    got=read_needs(text)
    assert (got['people_count'],got['prefs']['burners'],got['quantities']['cooktop'])==(count,burners,quantity)


@pytest.mark.parametrize('text,cat,kind,axis,mm',[
    ('인덕션 본체 폭 35cm 이하로','cooktop','body','w',350),
    ('정수기 설치 공간 깊이 0.6m 이하','water_purifier','space','d',600),
    ('인덕션 타공 가로 560mm 이하','cooktop','cutout','w',560),
])
def test_dimension_targets_units_and_axes(text,cat,kind,axis,mm):
    assert {'kind':kind,'axis':axis,'max_mm':mm} in read_needs(text)['dimensions'][cat]


def test_hypothetical_preserves_draft_and_budget():
    d=draft({'wanted':['cooktop','dishwasher'],'budget_krw':800_000,'budget_scope':'total'})
    original=deepcopy(d)
    out=read_design_turn('300만 원이면 어떤 조합이 가능해? 비교만 하고 현재 예산은 바꾸지 마.',d)
    assert out['intent']=='hypothetical' and out['patch']=={}
    assert out['candidate_needs']['budget_krw']==3_000_000
    assert d==original


def test_lookup_and_comparison_do_not_select_models_or_replace_current_needs():
    d=draft({'wanted':['cooktop'],'budget_krw':800_000})
    out=read_design_turn('워시타워랑 건조기 비교하고 싶어',d)
    assert out['intent']=='compare' and out['patch']=={}
    assert out['candidate_needs']['wanted']==['wash_tower','dryer']
    out=read_design_turn('WU923ACB 보고 싶어',d)
    assert out['intent']=='lookup' and out['patch']=={}
    assert out['candidate_needs']['query']=='WU923ACB'


def test_cross_room_request_does_not_change_selected_area():
    out=read_design_turn('거실 TV랑 건조기 추천해줘',draft())
    assert out.get('patch',{}).get('zone_id','k1')=='k1'
    assert out.get('candidate_needs',out['patch'].get('needs',{}))['wanted']==['tv','dryer']


def test_style_and_preserved_countertop_with_appliance_interest():
    out=read_design_turn('주방은 북유럽풍으로, 검정 상판은 그대로 두고 식기세척기만 새로 사고 싶어.',draft())
    assert '북유럽' in out['patch']['finish']
    assert out['patch']['preserve_finishes']==['countertop']
    assert out['patch']['needs']['wanted']==['dishwasher']
    assert not out['patch'].get('skus')


def test_all_products_remain_searchable_without_assets_or_room_fit():
    p=product('DRY1','dryer')
    out=rank_appliances([p],{},[],{'wanted':['dryer']})
    assert out['groups'][0]['skus']==['DRY1']
    assert out['rows']['DRY1']['install']=='check'
    assert out['rows']['DRY1']['capabilities']['lookup'] is True


def test_explicit_dimension_filter_and_missing_installation_are_separate():
    out=rank_appliances([product('SMALL','cooktop',w=300),product('BIG','cooktop',w=575)],{},[],
       {'wanted':['cooktop'],'dimensions':{'cooktop':[{'kind':'body','axis':'w','max_mm':350}]}})
    assert out['groups'][0]['skus']==['SMALL']
    assert out['rows']['SMALL']['body_fit'] is True and out['rows']['SMALL']['install']=='check'


def test_strict_specs_filter_but_inferred_household_does_not():
    out=rank_appliances([product('C2','cooktop',name='인덕션 2구'),product('C3','cooktop',name='인덕션 3구')],{},[],
        {'wanted':['cooktop'],'prefs':{'burners':3,'strict':['burners']}})
    assert out['groups'][0]['skus']==['C3']


def test_quantity_total_budget_including_single_category():
    out=rank_appliances([product('D1','dryer',600_000),product('D2','dryer',900_000)],{},[],
        {'wanted':['dryer'],'quantities':{'dryer':2},'budget_krw':1_500_000,'budget_scope':'total'})
    assert out['groups'][0]['skus'][0]=='D1'
    assert out['combination']['total_krw']==1_200_000
    assert out['combination']['remaining_krw']==300_000
    assert out['rows']['D1']['quantity']==2


def test_combination_failure_reports_deficit_and_unknown_price_not_zero():
    out=rank_appliances([product('D1','dryer',900_000)],{},[],
        {'wanted':['dryer'],'quantities':{'dryer':2},'budget_krw':1_500_000,'budget_scope':'total'})
    assert out['groups'][0]['skus']==[]
    assert out['combination']['deficit_krw']==300_000
    out=rank_appliances([product('UNKNOWN','dryer',None)],{},[],{'wanted':['dryer']})
    assert out['combination']['total_krw'] is None and out['combination']['price_complete'] is False


def test_size_sort_uses_real_body_volume():
    out=rank_appliances([product('LARGE','air_purifier',w=600),product('SMALL','air_purifier',w=200)],{},[],
        {'wanted':['air_purifier'],'sort':'size_asc'})
    assert out['groups'][0]['skus']==['SMALL','LARGE']
