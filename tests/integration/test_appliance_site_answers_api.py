"""모델 실측이 실제 배치·설치 답변 API와 같은 판정을 쓴다."""
import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location('site_home_fixture', Path(__file__).with_name('test_home_utility.py'))
_home = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_home)
env = _home.env


def place(c, pid, sku, **kw):
    r = c.post(f'/api/projects/{pid}/placements', json={'sku': sku, 'center_xz': [2., 2.], 'yaw_rad': 0, 'snap': False, 'slot': False, **kw})
    assert r.status_code == 200, r.text
    return r.json()['placement']


def item(c, pid, pl):
    r = c.get(f'/api/projects/{pid}/install-check')
    assert r.status_code == 200, r.text
    return next(x for x in r.json()['items'] if x['placement_id'] == pl['placement_id'])


def answer(c, pid, pl, key, **kw):
    return c.put(f"/api/projects/{pid}/placements/{pl['placement_id']}/install-answer", json={'condition_type': key, **kw})


@pytest.mark.parametrize('height,expected', [(.75, 'no_fit'), (.85, 'fit')])
def test_oven_support_height_matches_actual_placement_and_site_check(env, height, expected):
    c, home, svc = env
    pid = home()
    place(c, pid, 'decor:table', size_m=[2., height, 1.])
    oven = place(c, pid, 'MLJ32ERS')
    assert oven['base_m'] == pytest.approx(height)
    result = item(c, pid, oven)
    support = next(x for x in result['feasibility']['checks'] if x['type'] == 'support_height')
    assert support['status'] == expected
    reasons = [x for x in oven['reasons'] if x['code'] == 'appliance_site_support_height']
    if expected == 'no_fit':
        assert oven['verdict'] == 'no_fit' and reasons[0]['verdict'] == 'no_fit'
        assert result['feasibility']['verdict'] == '부적격'
    else:
        assert not reasons


def test_laundry_select_answers_persist_and_do_not_approve_hardware(env):
    c, home, svc = env
    pid = home()
    tower = place(c, pid, 'W2421EEAMR')
    path = f"/api/projects/{pid}/placements/{tower['placement_id']}/install-answer"
    r = answer(c, pid, tower, 'laundry_tap_case', value='rear')
    assert r.status_code == 200, r.text
    result = item(c, pid, tower)
    assert result['site']['supported'] is True
    assert result['answers']['laundry_tap_case']['value'] == 'rear'
    assert any(q['type'] == 'laundry_tap_left' for q in result['site']['questions'])
    assert next(x for x in result['feasibility']['checks'] if x['type'] == 'laundry_tap_case')['status'] == 'pending'
    assert result['feasibility']['final_approval'] is False
    before = svc.get_project(pid)['install_answers']
    for key, value in [('laundry_tap_case', 'right_side'), ('laundry_tap_left', 'large'), ('installation_kit', 'X' * 121)]:
        r = c.put(path, json={'condition_type': key, 'value': value})
        assert r.status_code in (400, 422), r.text
    assert svc.get_project(pid)['install_answers'] == before


def test_move_invalidates_site_confirmation_but_preserves_stored_answers(env):
    c, home, svc = env
    pid = home()
    tower = place(c, pid, 'W2421EEAMR')
    assert answer(c, pid, tower, 'laundry_tap_case', value='rear').status_code == 200
    p = svc.get_project(pid)
    p['install_answers'][tower['placement_id']]['laundry_tap_case']['verified_by'] = 'technician'
    svc.db.put('project', pid, p)
    before = item(c, pid, tower)
    assert next(x for x in before['site']['checks'] if x['type'] == 'laundry_tap_case')['status'] == 'fit'
    r = c.patch(f"/api/projects/{pid}/placements/{tower['placement_id']}", json={'yaw_rad': 1.57, 'snap': False, 'slot': False})
    assert r.status_code == 200, r.text
    after = item(c, pid, tower)
    assert after['site']['answers_current'] is False
    assert next(x for x in after['site']['checks'] if x['type'] == 'laundry_tap_case')['status'] == 'pending'
    assert after['answers']['laundry_tap_case']['value'] == 'rear'
    assert svc.get_project(pid)['install_answers'][tower['placement_id']]['laundry_tap_case']['verified_by'] == 'technician'


def test_unknown_official_conditions_cannot_be_confirmed_by_customer(env):
    c, home, svc = env
    pid = home()
    dryer = place(c, pid, 'RD20KNTR')
    r = answer(c, pid, dryer, 'laundry_drain_mode', value='external_hose')
    assert r.status_code == 200, r.text
    assert answer(c, pid, dryer, 'drain_route_mm', value=1201).status_code == 200
    assert answer(c, pid, dryer, 'drain_hose_usable_mm', value=1200).status_code == 200
    result = item(c, pid, dryer)
    assert next(x for x in result['site']['checks'] if x['type'] == 'drain_route_mm')['status'] == 'no_fit'
    p = svc.get_project(pid)
    actual = next(x for x in p['scene_state']['placements'] if x['placement_id'] == dryer['placement_id'])
    assert actual['verdict'] == 'no_fit'
    before = p['install_answers']
    r = answer(c, pid, dryer, 'drain_hose_spec', confirmed=True)
    assert r.status_code in (400, 422), r.text
    assert svc.get_project(pid)['install_answers'] == before
    assert next(x for x in result['site']['checks'] if x['type'] == 'drain_hose_spec')['status'] == 'pending'


def test_unowned_microwave_keeps_existing_assessment(env):
    c, home, svc = env
    pid = home()
    microwave = place(c, pid, 'MW23FDI')
    result = item(c, pid, microwave)
    assert not result.get('site')
    assert all(not x['code'].startswith('appliance_site_') for x in microwave['reasons'])
