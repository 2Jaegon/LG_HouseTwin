"""LG exact pair·전용 키트와 표시용 치수를 현장 설치 승인과 구분한다."""
import copy
import math

import pytest

from core.models import Product


def product(sku, category, height=990, width=700, depth=830):
    return Product.model_validate({"sku":sku,"name":sku,"category":category,"zone_fit":["utility"],
        "install_type":"freestanding","product_dims_mm":{"w":width,"h":height,"d":depth},
        "source_url":"https://www.lge.co.kr/product/dryers/"+sku.lower(),"source_checked_at":"2026-12-08"})


@pytest.fixture
def pair():
    return {"lower":"FX25GAR","upper":"RD20ENER","recommended_kit":"WMKITG","compatibility":"confirmed",
            "source":{"url":"https://www.lge.co.kr/product/all-in-one-laundry/kx25ga20enr","checked_at":"2026-12-08"},
            "live_verified":True,"mounting":{"offset_m":None,"installed_height_mm":None,"front_alignment_mm":None},
            "preview":{"kit_thickness_m":.015,"physical_dimensions_verified":False}}


def review(lower, upper, kit="WMKITG", rules=None):
    from core.laundry_stack import review_pair
    return review_pair(lower,upper,kit,rules=rules)


def test_exact_pair_with_documented_kit_can_be_planned_but_unknown_mounting_stays_check(pair):
    result=review(product('FX25GAR','washer'),product('RD20ENER','dryer'),rules={"pairs":[pair]})
    assert result['can_stack'] is True and result['compatibility']=='confirmed'
    assert result['status']=='check' and result['checks'] and result['source_urls']
    assert result['mounting']=={"offset_m":None,"installed_height_mm":None,"front_alignment_mm":None}
    assert result['preview']=={"gap_mm":15,"confirmed":False}


@pytest.mark.parametrize('kit',[None,'OTHER','WMKITE',''])
def test_missing_or_other_kit_is_unconfirmed_without_becoming_proven_impossible(pair,kit):
    result=review(product('FX25GAR','washer'),product('RD20ENER','dryer'),kit,rules={"pairs":[pair]})
    assert result['can_stack'] is False and result['status']=='check'
    assert result['compatibility']=='confirmed'


def test_same_width_or_model_family_never_proves_an_unlisted_pair(pair):
    result=review(product('FX25EAR','washer'),product('RD20ENER','dryer'),rules={"pairs":[pair]})
    assert result['status']=='check' and result['compatibility']=='unknown' and not result['can_stack']


@pytest.mark.parametrize('lower,upper',[
    (('RD20ENER','dryer'),('FX25GAR','washer')),
    (('W2320WANR','wash_tower'),('RD20ENER','dryer')),
    (('FX25GAR','washer'),('W2320WANR','wash_tower')),
    (('FH25','washer_dryer'),('RD20ENER','dryer')),
    (('F22AAAA','washer'),('RD20ENER','dryer')),
])
def test_reverse_one_body_combo_and_explicit_f22_exclusion_are_blocked(pair,lower,upper):
    result=review(product(*lower),product(*upper),rules={"pairs":[pair]})
    assert result['status']=='blocked' and not result['can_stack']


@pytest.mark.parametrize('patch',[{"live_verified":False},{"source":None},{"source":{"url":"https://other.invalid/fake","checked_at":"2026-12-08"}}])
def test_uploaded_truthy_compatibility_without_official_checked_evidence_cannot_allow_stacking(pair,patch):
    pair.update(patch)
    result=review(product('FX25GAR','washer'),product('RD20ENER','dryer'),rules={"pairs":[pair]})
    assert result['status']=='check' and not result['can_stack']


def test_guide_pair_without_exact_kit_cannot_be_applied(pair):
    pair['recommended_kit']=None
    result=review(product('FX25GAR','washer'),product('RD20ENER','dryer'),None,rules={"pairs":[pair]})
    assert result['status']=='check' and not result['can_stack']


def test_missing_model_size_stays_unknown_without_scaling_or_defaults(pair):
    lower,upper=product('FX25GAR','washer'),product('RD20ENER','dryer',height=None)
    result=review(lower,upper,rules={"pairs":[pair]})
    assert result['status']=='check' and not result['can_stack']


def test_stack_geometry_preserves_model_sizes_count_and_links_using_only_labelled_preview_gap(pair):
    from core.laundry_stack import stack_geometry
    lower={'placement_id':'washer','sku':'FX25GAR','center_xz':[2,3],'yaw_rad':math.pi/2,'size_m':[.7,.99,.83],'base_m':0}
    upper=product('RD20ENER','dryer',depth=820)
    before=copy.deepcopy((lower,upper))
    result=review(product('FX25GAR','washer'),upper,rules={"pairs":[pair]})
    pose=stack_geometry(lower,upper,result)
    assert pose['center_xz']==[2,3] and pose['yaw_rad']==math.pi/2 and pose['base_m']==pytest.approx(1.005)
    assert pose['size_m']==[.7,.99,.82] and pose['stack_on']=='washer' and pose['stack_kit']=='WMKITG'
    assert pose['stack_review']['status']=='check' and pose['stack_review']['preview']['confirmed'] is False
    assert (lower,upper)==before


def test_unknown_pair_cannot_produce_a_stack_pose(pair):
    from core.laundry_stack import stack_geometry
    lower={'placement_id':'washer','sku':'UNKNOWN','center_xz':[2,3],'yaw_rad':0,'size_m':[.7,.99,.83]}
    upper=product('RD20ENER','dryer')
    result=review(product('UNKNOWN','washer'),upper,rules={"pairs":[pair]})
    with pytest.raises(ValueError):stack_geometry(lower,upper,result)


def test_packaged_registry_keeps_seven_exact_rows_including_pairs_outside_the_56_models():
    from core.laundry_stack import read_rules
    rows=read_rules()['pairs']
    assert len(rows)==7
    assert any(row['lower']=='FX24KNTR' and row['upper']=='RD20KNT' for row in rows)
    assert any(row['lower']=='FX25ESC' and row['recommended_kit'] is None for row in rows)
    assert all(row['mounting']['installed_height_mm'] is None for row in rows)
    assert all(row['preview']['physical_dimensions_verified'] is False for row in rows)


def test_default_registry_can_plan_the_live_verified_green_pair_without_claiming_field_approval():
    result=review(product('FX25GAR','washer'),product('RD20ENER','dryer'))
    assert result['can_stack'] is True and result['status']=='check'
    assert result['checks'][0]['source']['checked_at']=='2026-12-08'
