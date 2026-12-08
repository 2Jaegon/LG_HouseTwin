"""사진 기반 시연 조명의 형상과 미확인 설치 조건을 분리한다."""
import copy
import importlib
import json
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FLOOR = [[0, 0], [6, 0], [6, 5], [0, 5]]
CEILING = {"base": {"mm": 2600, "ok": True, "confirmed": True, "src": "measured"}, "zones": []}


def policy():
    return importlib.import_module("recommender.light_policy")


def models():
    return policy().load_catalog(ROOT / "data/lights")['models']


def model(key):
    return next(x for x in models() if x['key'] == key)


def environment(**values):
    return {"polygons": [FLOOR], "walls": [], "boxes": [], "supports": [], "door_sweeps": [], **values}


def check(key='dome1', ceiling=None, env=None, **setup):
    return policy().evaluate(model(key), {"center_xz": [3, 2], "bottom_mm": 1700, **setup}, CEILING if ceiling is None else ceiling, environment() if env is None else env)


def codes(result):
    return {x['code'] for x in result['issues']}


def test_catalog_has_all_15_separate_installation_types_and_preserved_assets():
    import hashlib
    catalog = policy().load_catalog(ROOT / "data/lights")
    assert len(catalog['models']) == 15
    assert {x['place'] for x in catalog['models']} == {'pendant', 'floor', 'wall', 'surface', 'ceiling_recessed', 'under_cabinet'}
    manifest = json.loads((ROOT / 'data/lights/import_manifest.json').read_text(encoding='utf-8'))
    assert len(manifest['models']) == 15
    for item in manifest['models']:
        assert hashlib.sha256((ROOT / item['file']).read_bytes()).hexdigest() == item['sha256']
    assert all(x['installation_verified'] is False for x in catalog['models'])


@pytest.mark.parametrize('key', ['dome1','dome3','wave1','bell2','saucer1','globe1','pebble6','ribbon2','loop1','linear1'])
def test_pendants_change_only_cord_length_and_keep_unknown_installation(key):
    m = model(key)
    before = copy.deepcopy(m)
    result = check(key, bottom_mm=2600-m['fixed_mm']-500)
    assert result['geometry_state'] == 'ok'
    assert result['can_place'] is True
    assert result['state'] == result['installation_state'] == 'check'
    assert result['installation_verified'] is False
    assert len(result['lamps']) == m['lamps']
    assert all(x['cord_mm'] == 500 for x in result['lamps'])
    assert {'manufacturer_installation_unknown','power_unknown','support_unknown'} <= codes(result)
    assert m == before


def test_unknown_ceiling_never_invents_a_height_or_saves():
    result = check(ceiling={'base': {'mm': None, 'ok': False}, 'zones': []})
    assert result['can_place'] is False
    assert result['geometry_state'] == 'need_ceiling'
    assert 'ceiling_unknown' in codes(result)
    assert all(x['anchor_y_mm'] is None for x in result['lamps'])


def test_scan_ceiling_is_proposal_with_provenance_and_never_confirmed():
    c = {'base': {'mm': 2600, 'ok': True, 'confirmed': False, 'src': 'scan'}, 'zones': []}
    result = check(ceiling=c)
    assert result['can_place'] is True
    assert result['ceiling']['base'] == c['base']
    assert 'ceiling_unconfirmed' in codes(result)
    assert result['state'] == 'check'


@pytest.mark.parametrize('condition', ['power', 'support', 'manufacturer_installation'])
def test_confirmed_bad_site_conditions_cannot_be_overridden_by_geometry(condition):
    result = check(site_checks={condition: False})
    assert result['state'] == 'blocked'
    assert result['can_place'] is False
    assert condition+'_unavailable' in codes(result)


def test_step_height_is_computed_for_each_independent_canopy():
    c = copy.deepcopy(CEILING)
    c['zones'] = [{'id':'step','kind':'ceiling','height_mm':2400,'confirmed':False,'source':'scan','polygon_m':[[3.4,1],[5,1],[5,3],[3.4,3]]}]
    result = check('dome3', ceiling=c, spacing_mm=650)
    assert [x['anchor_y_mm'] for x in result['lamps']] == [2600,2600,2400]
    assert result['lamps'][0]['cord_mm']-result['lamps'][2]['cord_mm'] == 200
    assert result['state'] == 'check'


@pytest.mark.parametrize('kind', ['opening','beam'])
def test_canopy_cannot_straddle_a_ceiling_opening_or_step(kind):
    c = copy.deepcopy(CEILING)
    c['zones'] = [{'id':'step','kind':kind,'height_mm':2400,'polygon_m':[[3,1],[5,1],[5,3],[3,3]]}]
    result = check(ceiling=c)
    assert result['can_place'] is False
    assert result['state'] == 'blocked'


@pytest.mark.parametrize('bottom', [-1, 2500])
def test_floor_or_too_short_cord_blocks_without_scaling_the_model(bottom):
    assert check(bottom_mm=bottom)['can_place'] is False


def test_full_shade_and_concave_boundary_are_checked():
    notched = [[0,0],[6,0],[6,5],[3.05,5],[3.05,1.9],[2.95,1.9],[2.95,5],[0,5]]
    result = check('linear1', env=environment(polygons=[notched]))
    assert result['can_place'] is False
    assert 'outside_room' in codes(result)


@pytest.mark.parametrize('obstacle', ['boxes','door_sweeps'])
def test_shade_and_cord_must_clear_furniture_and_door_opening(obstacle):
    box = {'id':'door','label':'문 열림','c':[3,2],'yaw':0,'w':.5,'d':.5,'z0_mm':0,'z1_mm':2400}
    assert check(env=environment(**{obstacle:[box]}))['can_place'] is False


def test_low_lamp_in_known_walkway_is_blocked_and_not_just_aesthetic_warning():
    r = check(env=environment(walkways=[FLOOR]),bottom_mm=1800)
    assert r['can_place'] is False
    assert 'walkway_headroom' in codes(r)


def test_floor_fixture_is_anchored_to_floor_and_collision_checked():
    r = check('floor1')
    assert r['position_y_mm'] == 0
    assert r['bounds_mm']['min'][1] == 0
    assert r['can_place'] is True
    box={'id':'cab','label':'가구','c':[3,2],'yaw':0,'w':1,'d':1,'z0_mm':0,'z1_mm':900}
    assert check('floor1',env=environment(boxes=[box]))['can_place'] is False


def support(kind='surface', height=800):
    return {'id':'host','kind':kind,'c':[3,2],'yaw':0,'w':1.8,'d':.8,'height_mm':height}


def test_table_fixture_requires_real_support_and_all_of_its_base_on_surface():
    assert check('table1')['can_place'] is False
    r=check('table1',support_id='host',env=environment(supports=[support()]))
    assert r['can_place'] is True and r['position_y_mm'] == 800
    assert check('table1',center_xz=[3.8,2],support_id='host',env=environment(supports=[support()]))['can_place'] is False


def test_wall_fixture_needs_actual_wall_front_direction_and_opening_clearance():
    wall={'id':'w1','a':[0,0],'b':[6,0],'thickness_m':.1,'inward':[0,1],'height_mm':2600,'openings':[]}
    env=environment(mount_walls=[wall])
    r=check('sconce1',center_xz=[3,.05],wall_id='w1',height_mm=1700,row_rad=0,env=env)
    assert r['can_place'] is True and r['position_y_mm'] == 1700
    assert check('sconce1',center_xz=[3,2],wall_id='w1',height_mm=1700,env=env)['can_place'] is False
    assert check('sconce1',center_xz=[3,.05],wall_id='w1',height_mm=1700,row_rad=math.pi,env=env)['can_place'] is False
    wall['openings']=[{'s0_mm':2500,'s1_mm':3500,'y0_mm':0,'y1_mm':2100}]
    assert check('sconce1',center_xz=[3,.05],wall_id='w1',height_mm=1700,env=env)['can_place'] is False


def test_recessed_body_requires_cavity_and_preserves_cutout_check():
    r=check('downlight1')
    assert r['position_y_mm'] == 2600 and r['state'] == 'check'
    assert 'cavity_unknown' in codes(r) and 'cutout_unknown' in codes(r)
    assert check('downlight1',ceiling_void_mm=80)['can_place'] is False
    assert check('downlight1',ceiling_void_mm=160)['can_place'] is True


def test_under_cabinet_led_stretches_profile_only_and_must_fit_real_underside():
    s=support('underside',1500)
    r=check('undercab1',support_id='host',length_mm=1200,env=environment(supports=[s]))
    assert r['can_place'] is True and r['position_y_mm'] == 1500
    assert r['length_mm'] == 1200
    assert check('undercab1',support_id='host',length_mm=2000,env=environment(supports=[s]))['can_place'] is False


@pytest.mark.parametrize('value', [float('nan'),float('inf'),True])
def test_invalid_numeric_inputs_are_blocked(value):
    assert check(center_xz=[value,2])['can_place'] is False


def test_small_opening_inside_canopy_is_not_missed_by_boundary_samples():
    c=copy.deepcopy(CEILING)
    c['zones']=[{'id':'tiny','kind':'opening','height_mm':None,'polygon_m':[[3.015,2.015],[3.025,2.015],[3.025,2.025],[3.015,2.025]]}]
    result=check(ceiling=c)
    assert not result['can_place'] and result['state']=='blocked'


def test_floor_lamp_cannot_enclose_an_entire_short_wall_segment():
    r=check('floor1',env=environment(walls=[([2.95,2],[3.05,2],.1)]))
    assert not r['can_place'] and 'hits_wall' in codes(r)


def test_sconce_cannot_extend_above_the_actual_mounting_wall():
    wall={'id':'short','a':[0,0],'b':[6,0],'thickness_m':.1,'inward':[0,1],'height_mm':1750,'openings':[]}
    r=check('sconce1',center_xz=[3,.05],wall_id='short',height_mm=1700,row_rad=0,env=environment(mount_walls=[wall]))
    assert not r['can_place']


def test_shared_rail_checks_entire_span_and_unknown_or_open_ceiling():
    P=importlib.import_module('recommender.pendant')
    assert P.ceiling_rail(CEILING,(2,2),(4,2))['state']=='ok'
    assert P.ceiling_rail({'base':{'ok':False},'zones':[]},(2,2),(4,2))['state']=='need_ceiling'
    c=copy.deepcopy(CEILING);c['zones']=[{'id':'hole','kind':'opening','polygon_m':[[2.8,1.9],[3.2,1.9],[3.2,2.1],[2.8,2.1]]}]
    assert P.ceiling_rail(c,(2,2),(4,2))['state']=='blocked'


def test_table_frame_and_relative_follow_keep_rotation_and_top_dimensions():
    P=importlib.import_module('recommender.pendant')
    fr=P.table_frame({'center_xz':[2,2],'size_m':[.8,.76,1.8],'yaw_rad':0,'base_m':.1})
    assert fr['top_mm']==860 and fr['w']==1.8
    rel=P.rel_to_table(fr,(2.3,2.1),.2)
    center,row=P.follow_pose(fr,rel)
    assert center==pytest.approx((2.3,2.1)) and row==pytest.approx(.2)
