"""정수기 수량·위치를 바꾸지 않고 설치 입력과 설비 검토가 재계산된다."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location('water_home_fixture', Path(__file__).with_name('test_home_utility.py'))
_home = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_home)
env = _home.env


def placed(c, pid, sku):
    response = c.post(f'/api/projects/{pid}/placements', json={'sku': sku, 'center_xz': [2., 2.], 'yaw_rad': 0, 'snap': False})
    assert response.status_code == 200, response.text
    return response.json()['placement']


def test_required_drain_is_in_actual_utility_response(env):
    c, home, svc = env
    pid = home()
    pl = placed(c, pid, 'WD525ACB')
    before = c.get(f'/api/projects/{pid}').json()['scene_state']['placements']
    result = c.get(f'/api/projects/{pid}/utility-check').json()
    mine = next(p for p in result['products'] if p['placement_id'] == pl['placement_id'])
    assert 'drain' in mine['utility']['needs']
    assert next(i for i in mine['utility']['items'] if i['code'] == 'drain_loc')['status'] == 'site'
    assert c.get(f'/api/projects/{pid}').json()['scene_state']['placements'] == before


def test_oversize_faucet_hole_survives_answer_save_and_reload_as_blocked(env):
    c, home, svc = env
    pid = home()
    pl = placed(c, pid, 'WU523AWB')
    before = c.get(f'/api/projects/{pid}').json()['scene_state']['placements']
    response = c.put(f"/api/projects/{pid}/placements/{pl['placement_id']}/install-answer", json={
        'condition_type': 'faucet_hole_diameter', 'value': 80, 'confirmed': True})
    assert response.status_code == 200, response.text
    hole = next(i for i in response.json()['checks'] if i['type'] == 'faucet_hole_diameter')
    assert hole['status'] == 'no_fit'
    result = c.get(f'/api/projects/{pid}/install-check').json()
    mine = next(i for i in result['items'] if i['placement_id'] == pl['placement_id'])
    assert next(i for i in mine['feasibility']['checks'] if i['type'] == 'faucet_hole_diameter')['status'] == 'no_fit'
    assert c.get(f'/api/projects/{pid}').json()['scene_state']['placements'] == before
    assert svc.get_project(pid)['install_answers'][pl['placement_id']]['faucet_hole_diameter']['value'] == 80


def test_water_install_review_includes_the_same_required_drain(env):
    c, home, svc = env
    pid = home()
    pl = placed(c, pid, 'WD525ACB')
    project = svc.get_project(pid)
    result = svc._kitchen_install_review(svc.get_room(pid), project, {}, placements=[pl])
    assert next(i for i in result['checks'] if i['code'] == 'drain_loc')['status'] == 'check'
    assert next(i for i in result['checks'] if i['code'] == 'hose_drain')['status'] == 'check'


def test_failing_hole_answer_can_be_edited_and_restored_after_reload(env):
    c, home, svc = env
    pid=home()
    pl=placed(c,pid,'WU523AWB')
    endpoint=f"/api/projects/{pid}/placements/{pl['placement_id']}/install-answer"
    assert c.put(endpoint,json={'condition_type':'faucet_hole_diameter','value':80}).status_code==200
    def current():
        return next(x for x in c.get(f'/api/projects/{pid}/install-check').json()['items'] if x['placement_id']==pl['placement_id'])
    blocked=current()
    assert blocked['answers']['faucet_hole_diameter']['value']==80
    assert next(x for x in blocked['feasibility']['checks'] if x['type']=='faucet_hole_diameter')['status']=='no_fit'
    assert c.put(endpoint,json={'condition_type':'faucet_hole_diameter','value':28}).status_code==200
    corrected=current()
    assert corrected['answers']['faucet_hole_diameter']['value']==28
    assert next(x for x in corrected['feasibility']['checks'] if x['type']=='faucet_hole_diameter')['status']=='pending'
    assert svc.get_project(pid)['install_answers'][pl['placement_id']]['faucet_hole_diameter']['value']==28
