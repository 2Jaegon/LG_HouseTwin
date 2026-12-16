from core.models import Dims, Product
from recommender.cabinet import normalize, suggest
from recommender.cabinet_fit import judge, load_rules


def p():
    return Product(sku='DEE6BGE',name='검증용',category='dishwasher',zone_fit=['kitchen'],install_type='built_in',
                   product_dims_mm=Dims(w=598,h=815,d=567),source_url=None,source_checked_at=None)


def test_low_toe_height_is_checked_by_real_cabinet_judge():
    cab=normalize({'kind':'dishwasher','mode':'existing','measured_mm':{'w':600,'h':820,'d':600},'parts':{'toe_kick':120}})
    result=judge(p(),cab,load_rules().get(p().sku),{'front':[],'front_checked':True,'leg_lift_mm':5})
    assert result['verdict']=='no_fit'
    assert next(c for c in result['checks'] if c['code']=='dw_leg_height')['status']=='blocked'


def test_space_available_does_not_approve_missing_hose_and_fixation():
    cab=normalize({'kind':'dishwasher','mode':'existing','measured_mm':{'w':600,'h':835,'d':600},'parts':{'toe_kick':120}})
    result=judge(p(),cab,load_rules().get(p().sku),{'front':[],'front_checked':True,'leg_lift_mm':20})
    assert result['verdict']=='conditional'
    assert next(c for c in result['checks'] if c['code']=='dw_hose_space')['status']=='site'


def test_new_low_model_suggests_100mm_toe_but_explicit_value_is_kept():
    rule=load_rules().get(p().sku)
    assert suggest('dishwasher',rule)['parts']['toe_kick']==100
    assert suggest('dishwasher',rule,{'parts':{'toe_kick':120}})['parts']['toe_kick']==120
