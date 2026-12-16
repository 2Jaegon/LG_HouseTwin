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


def test_exact_short_sku_beats_longer_prefix_even_when_more_expensive():
    out=rank_appliances([product('MODEL123X','water_purifier',100_000),product('MODEL123','water_purifier',900_000)],{},[],
        {'wanted':['dishwasher'],'query':'model 123'})
    assert out['groups'][0]['category']=='water_purifier'
    assert out['groups'][0]['skus'][0]=='MODEL123'


def test_two_exact_models_return_both_for_comparison():
    out=rank_appliances([product('MODEL123','water_purifier'),product('DRY456','dryer')],{},[],
        {'query':'MODEL123 DRY456'})
    assert {sku for g in out['groups'] for sku in g['skus']}=={'MODEL123','DRY456'}


def test_unregistered_query_has_distinct_reason_not_installation_failure():
    out=rank_appliances([product('DRY456','dryer')],{},[],{'query':'NOTREGISTERED999'})
    assert out['query_status']=='unregistered' and not out['rows']


def test_strict_dishwasher_capacity_does_not_filter_other_categories():
    out=rank_appliances([product('R1','refrigerator'),product('D1','dishwasher',name='식기세척기 14인용')],{},[],
        {'wanted':['refrigerator','dishwasher'],'prefs':{'place_settings':14,'strict':['place_settings']}})
    assert out['groups'][0]['skus']==['R1']


def test_reference_resolves_visible_order_or_asks_when_earlier_color_is_ambiguous():
    products=[product('A123','water_purifier',name='베이지 정수기'),product('B456','water_purifier',name='화이트 정수기')]
    d={**draft(), 'displayed_skus':['B456','A123'],'viewed_skus':['A123','B456']}
    out=read_design_turn('두 번째 것 보여줘',d,products=products)
    assert out['candidate_needs']['query']=='A123' and out['patch']=={}
    out=read_design_turn('두 번째 것 말고 아까 본 베이지로',d,products=products)
    assert out['candidate_needs']['query']=='A123'
    d['viewed_skus']=['A123','B456','C789']
    products.append(product('C789','water_purifier',name='베이지 정수기'))
    out=read_design_turn('아까 베이지 보여줘',d,products=products)
    assert out['patch']=={} and set(out['reference_candidates'])=={'A123','C789'}


def test_new_catalog_category_aliases_are_read_without_code_changes():
    p=product('NEW123','new_appliance',category_label='새가전',category_aliases='신형기기|신기')
    got=read_needs('신형기기만 새로 살래',products=[p])
    assert got['buy']==['new_appliance']
    out=read_design_turn('신형기기만 새로 살래',draft(),products=[p])
    assert out['patch']['needs']['wanted']==['new_appliance']


def test_conditional_price_stays_labeled_and_unknown_total_stays_unknown():
    products=[product('COND1','dryer',400_000,price_kind='card',price_condition='해당 카드로 결제'),product('UNKNOWN','washer',None)]
    out=rank_appliances(products,{},[],{'wanted':['dryer','washer']})
    assert out['rows']['COND1']['price_condition']=='해당 카드로 결제'
    assert out['combination']['total_krw'] is None
    assert out['combination']['items'][0]['price_kind']=='card'


@pytest.mark.parametrize('text,wanted',[
    ('제습기도 보고 싶어',['water_purifier','dehumidifier']),
    ('제습기만 살래',['dehumidifier']),
    ('정수기는 제외하고 제습기 추천',['dehumidifier']),
])
def test_heldout_followups_preserve_intent_difference(text,wanted):
    assert merge_needs({'wanted':['water_purifier']},read_needs(text))['wanted']==wanted


def test_unit_quantity_before_category_is_not_household():
    got=read_needs('두 대의 건조기를 대당 75만 원 아래로')
    assert got['quantities']=={'dryer':2}
    assert got['unit_caps']=={'dryer':750_000} and not got.get('people_count')


def test_existing_style_tag_suffix_does_not_match_unrelated_european_style():
    out=read_design_turn('북유럽풍인데 블랙 상판은 그대로 유지하고 정수기를 살래',draft())
    assert out['patch']['finish']==['북유럽']
    assert out['patch']['preserve_finishes']==['countertop']


def test_explicit_price_order_precedes_soft_household_preferences():
    out=rank_appliances([product('BIG','refrigerator',900_000,name='냉장고 650L'),product('SMALL','refrigerator',300_000,name='냉장고 350L')],
        {'household':{'minimum_people':4}},[],{'wanted':['refrigerator'],'sort':'price_asc'})
    assert out['groups'][0]['skus']==['SMALL','BIG']


def test_hypothetical_addition_keeps_current_items_without_mutating_draft():
    d=draft({'wanted':['cooktop'],'budget_krw':800_000,'budget_scope':'total'})
    out=read_design_turn('정수기도 추가하면 얼마야?',d)
    assert out['intent']=='hypothetical' and out['patch']=={}
    assert out['candidate_needs']['wanted']==['cooktop','water_purifier']
    assert d['needs']['wanted']==['cooktop']


@pytest.mark.parametrize('text',['예산을 230만 원 정도로 올리면 어때?','230만 원 정도라면 어떤 조합이 나와?'])
def test_heldout_conditional_budget_wording_remains_read_only(text):
    d=draft({'wanted':['cooktop'],'budget_krw':800_000,'budget_scope':'total'})
    out=read_design_turn(text,d)
    assert out['intent']=='hypothetical' and out['patch']=={}
    assert out['candidate_needs']['budget_krw']==2_300_000


def test_existing_room_tv_unit_flow_is_not_changed_into_television_shopping():
    d={**draft(), 'zone_id':'l1','zones':[{'zone_id':'l1','name':'거실','purpose':'living'}]}
    out=read_design_turn('TV장을 추가할게요',d)
    assert out['patch']['interests']==['tv_storage']
    assert not out['patch'].get('needs')


def test_total_budget_failure_does_not_claim_individually_affordable_item_is_over_budget():
    out=rank_appliances([product('D1','dryer',700_000),product('A1','air_purifier',900_000)],{},[],
        {'wanted':['dryer','air_purifier'],'budget_krw':1_500_000,'budget_scope':'total'})
    assert out['combination']['deficit_krw']==100_000
    assert all(g['empty']['code']=='total_budget' for g in out['groups'] if g['requested'])


def test_exact_sku_selection_does_not_add_other_variants_with_shared_model_code():
    products=[product('MODEL77A','tv',model_code='MODEL77A'),product('MODEL77B','tv',model_code='MODEL77A')]
    out=read_design_turn('MODEL77A 설계에 추가해 줘',draft(),products=products)
    assert out['patch']['skus']==['MODEL77A']
    lookup=read_design_turn('MODEL77A 자세히 보여줘',draft(),products=products)
    assert lookup['candidate_needs']['query']=='MODEL77A'


def test_shared_model_code_selection_asks_for_variant_instead_of_adding_all():
    products=[product('MODEL77A','tv',model_code='SERIES77'),product('MODEL77B','tv',model_code='SERIES77')]
    out=read_design_turn('SERIES77 설계에 담아 줘',draft(),products=products)
    assert out['patch']=={}
    assert set(out['reference_candidates'])=={'MODEL77A','MODEL77B'}


def test_model_only_explicit_quantity_preserved_in_selection():
    products=[product('DISH77','dishwasher')]
    out=read_design_turn('DISH77 두 대 설계에 담아 줘',draft(),products=products)
    assert out['patch']['skus']==['DISH77']
    assert out['patch']['sku_quantities']=={'DISH77':2}
    assert out['patch']['needs']['quantities']=={'dishwasher':2}


def test_catalog_request_with_family_does_not_trigger_layout_preview():
    out=read_design_turn('넷이 살아요. 식기세척기 보여줘',draft())
    assert out['patch']['people_count']==4
    assert not out['patch'].get('preview')


def test_hypothetical_household_is_explicit_candidate_context_only():
    out=read_design_turn('만약 여섯 명이면 어떤 식기세척기가 좋아? 비교만 해줘',draft())
    assert out['patch']=={} and out['candidate_people_count']==6


def test_model_query_keeps_this_turn_sort_budget_dimensions_but_not_old_restrictions():
    previous={'wanted':['refrigerator'],'budget_krw':100_000,'prefs':{'color':'베이지'},'caps':{'refrigerator':80_000}}
    out=read_design_turn('DUE6 중 150만 원 이하 싼 순으로 보여줘',draft(previous))
    candidate=out['candidate_needs']
    assert candidate['query']=='DUE6' and candidate['sort']=='price_asc'
    assert candidate['budget_krw']==1_500_000 and candidate['caps']=={} and candidate['prefs']=={}
    assert out['patch']=={}
    out=read_design_turn('DUE6 중 본체 폭 65cm 이하만 보여줘',draft(previous))
    assert out['candidate_needs']['dimensions']['*']==[{'kind':'body','axis':'w','max_mm':650}]
    assert out['candidate_needs']['budget_krw'] is None
