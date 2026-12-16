"""정수기 타공 기준과 모델별 필수 배수가 실제 판정으로 이어진다."""
import json
from pathlib import Path

import pytest

from core.models import Product
from recommender.feasibility import assess
from recommender import utility as U

ROOT = Path(__file__).resolve().parents[2]
PRODUCTS = {p['sku']: Product.model_validate(p) for p in json.loads((ROOT / 'data/catalog/products.json').read_text(encoding='utf-8'))['products']}
BUILTINS = ['WU523AWB', 'WU523ACB', 'WU923AS', 'WU923ACB', 'WU823AS', 'WU923AWB']
AT = {'center_xz': [1., 1.], 'size_m': [.2, .4, .4], 'yaw_rad': 0.}


def check(sku, value, verified_by='customer'):
    result = assess({'verdict': 'fit', 'reasons': []}, PRODUCTS[sku], {'checks': []},
                    {'faucet_hole_diameter': {'value': value, 'verified_by': verified_by}})
    return result, next(c for c in result['checks'] if c['type'] == 'faucet_hole_diameter')


@pytest.mark.parametrize('sku', BUILTINS)
def test_model_faucet_hole_is_nominal_not_a_minimum(sku):
    result, hole = check(sku, 80, 'technician')
    assert hole['status'] == 'no_fit'
    assert hole['required'] == 28
    assert result['verdict'] == '부적격'


@pytest.mark.parametrize('value', [27, 29, 51.9, 52, 80])
def test_any_other_hole_size_does_not_become_an_accepted_28mm_hole(value):
    _, hole = check('WU523AWB', value, 'technician')
    assert hole['status'] == 'no_fit'


def test_correct_customer_measurement_still_requires_site_verification():
    result, hole = check('WU523AWB', 28)
    assert hole['status'] == 'pending'
    assert result['final_approval'] is False


def test_correct_technician_measurement_only_satisfies_hole_condition():
    result, hole = check('WU523AWB', 28, 'technician')
    assert hole['status'] == 'fit'
    assert result['verdict'] == '확인 필요'


@pytest.mark.parametrize('value', [None, True, float('nan'), float('inf')])
def test_missing_or_nonfinite_hole_measurement_stays_unverified(value):
    _, hole = check('WU523AWB', value, 'technician')
    assert hole['status'] == 'pending'


@pytest.mark.parametrize('sku', ['WD520MH', 'WD525ACB', 'WD525AHB', 'WD723RH'])
def test_exact_model_drain_requirement_reaches_utility_plan(sku):
    product = PRODUCTS[sku]
    assert product.needs_drain is True
    result = U.judge(product.model_dump(), AT, [])
    assert 'drain' in result['needs']
    assert next(i for i in result['items'] if i['code'] == 'drain_loc')['status'] == 'site'
    assert result['complete'] is False


def test_unknown_drain_requirement_is_not_guessed_from_other_water_models():
    product = PRODUCTS['WD520AWB']
    assert product.needs_drain is None
    result = U.judge(product.model_dump(), AT, [])
    assert 'drain' not in result['needs']
    assert result['complete'] is False


def test_confirmed_absent_required_drain_is_not_only_an_optional_question():
    result = assess({'verdict': 'fit', 'reasons': []}, PRODUCTS['WD525ACB'], {'checks': []},
                    {'drain': {'confirmed': False, 'verified_by': 'technician'}})
    drain = next(c for c in result['checks'] if c['type'] == 'drain')
    assert drain['required_condition'] is True
    assert drain['status'] == 'no_fit'
    assert result['verdict'] == '부적격'


def test_proposed_drain_and_unverified_hose_are_never_satisfied_by_a_pin():
    product = PRODUCTS['WD525ACB'].model_dump()
    pins = [{'pin_id': kind, 'kind': kind, 'xz': [1., 1.], 'status': 'candidate', 'conn_checked': True}
            for kind in ('power', 'water', 'drain')]
    result = U.judge(product, AT, pins)
    items = {i['code']: i for i in result['items']}
    assert items['drain_loc']['status'] == 'unmet'
    assert items['drain_cond']['status'] == 'unmet'
    assert items['hose_drain']['status'] == 'site'
    assert result['plan_kind'] == 'work'
    assert result['complete'] is False
