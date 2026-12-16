import copy
import importlib
from types import SimpleNamespace

import pytest
from core.models import Room


def service():
    mixin=importlib.import_module('core.service_lights').LightMixin
    room=Room.model_validate({'walls':[{'wall_id':'w1','start':[0,0],'end':[6,0],'thickness_m':.1,'scanned':{'length_m':6,'height_m':2.6}}],
                              'floor':[[0,0],[6,0],[6,5],[0,5]],'objects':[]})
    class TestService(mixin):
        def __init__(self):
            self.p={'project_id':'p','version':1,'scan':{'room_json':'fixture'},'scene_state':{'placements':[]}}
            self.room=room;self.saves=0;self.catalog=SimpleNamespace(get=lambda sku: (_ for _ in ()).throw(KeyError(sku)))
        def get_project(self,pid):return copy.deepcopy(self.p)
        def _load_room(self,pid):return self.room
        def _save_project(self,p):self.saves+=1;self.p=copy.deepcopy(p);self.p['version']+=1;return copy.deepcopy(self.p)
    return TestService()


def prepare(s):
    s.set_ceiling('p',{'base_mm':2600,'base_source':'measured','base_confirmed':True})


def test_preview_and_apply_share_policy_and_recheck_latest_collision():
    s=service();prepare(s)
    body={'model':'dome1','center_xz':[3,2],'bottom_mm':1700}
    before=copy.deepcopy(s.p);r=s.place_light('p',body)
    assert r['applied'] is False and r['check']['can_place'] is True
    assert r['scene_state']['ceiling_lights'][0]['installation_verified'] is False
    assert s.p==before
    s.p['scene_state']['placements'].append({'placement_id':'new','sku':'decor:storage','center_xz':[3,2],'size_m':[1,2.5,1],'base_m':0,'yaw_rad':0})
    blocked=s.place_light('p',{**body,'dry_run':False})
    assert blocked['applied'] is False and blocked['check']['state']=='blocked'
    assert not s.p['scene_state'].get('ceiling_lights')


def test_plan_light_is_saved_as_check_and_keeps_dimensions_on_update():
    s=service();prepare(s)
    args={'model':'dome1','center_xz':[3,2],'bottom_mm':1700,'dry_run':False}
    r=s.place_light('p',args);assert r['applied'] is True
    L=r['light'];assert L['state']=='check' and L['installation_verified'] is False
    updated=s.update_light('p',L['light_id'],{'bottom_mm':1800,'dry_run':False})
    assert updated['light']['lamps'][0]['cord_mm']==L['lamps'][0]['cord_mm']-100
    assert updated['light']['model']==L['model']
    assert s.delete_light('p',L['light_id'])['scene_state']['ceiling_lights']==[]


def test_unknown_height_and_confirmed_bad_support_cannot_be_saved():
    s=service()
    s.set_ceiling('p',{'base_mm':None})
    assert not s.place_light('p',{'model':'dome1','center_xz':[3,2],'dry_run':False})['applied']
    prepare(s)
    assert not s.place_light('p',{'model':'dome1','center_xz':[3,2],'site_checks':{'support':False},'dry_run':False})['applied']


def test_ceiling_scan_provenance_clear_and_height_change_rebuilds_lengths():
    s=service();info=s.ceiling_info('p')
    assert info['base']['src']=='scan' and info['base']['confirmed'] is False
    prepare(s);r=s.place_light('p',{'model':'dome1','center_xz':[3,2],'bottom_mm':1700,'dry_run':False})
    old=r['light']['lamps'][0]['cord_mm']
    s.set_ceiling('p',{'base_mm':2700,'base_source':'measured','base_confirmed':True})
    assert s.p['scene_state']['ceiling_lights'][0]['lamps'][0]['cord_mm']==old+100
    s.set_ceiling('p',{'base_mm':None})
    assert s.ceiling_info('p')['base']['mm'] is None
    assert s.p['scene_state']['ceiling_lights'][0]['state']=='check'
    assert 'ceiling_unknown' in {x['code'] for x in s.p['scene_state']['ceiling_lights'][0]['issues']}


def test_floor_wall_table_and_under_cabinet_use_real_mounts():
    s=service();prepare(s)
    s.p['scene_state']['placements']=[{'placement_id':'table','sku':'decor:table','center_xz':[3,2],'size_m':[1.8,.8,.9],'base_m':0,'yaw_rad':1.5707963267948966},
                                     {'placement_id':'upper','sku':'decor:cab_wall','cab':{'kind':'wall'},'center_xz':[4,2],'size_m':[1.2,.7,.4],'base_m':1.6,'yaw_rad':1.5707963267948966}]
    assert s.place_light('p',{'model':'table1','support_id':'table','center_xz':[3,2]})['check']['can_place']
    assert s.place_light('p',{'model':'undercab1','support_id':'upper','center_xz':[4,2],'length_mm':900})['check']['can_place']
    assert s.place_light('p',{'model':'sconce1','wall_id':'w1','center_xz':[2,.05],'height_mm':1600})['check']['can_place']
    assert s.place_light('p',{'model':'floor1','center_xz':[1,2]})['check']['can_place']


def test_manual_furniture_and_door_opening_are_not_ignored_by_sync():
    s=service();prepare(s)
    s.place_light('p',{'model':'floor1','center_xz':[3,2],'dry_run':False})
    s.p['scene_state']['placements'].append({'placement_id':'manual','sku':'decor:storage','locked':True,'center_xz':[3,2],'size_m':[1,1,1],'base_m':0,'yaw_rad':0})
    s._sync_lights(s.p)
    assert s.p['scene_state']['placements'][0]['locked'] is True
    assert s.p['scene_state']['ceiling_lights'][0]['state']=='blocked'


def test_finite_and_strict_validation_is_enforced_beyond_api():
    s=service();prepare(s)
    from core.service import Invalid
    with pytest.raises(Invalid):s.set_ceiling('p',{'base_mm':float('nan')})
    with pytest.raises(Invalid):s.place_light('p',{'model':'dome1','center_xz':[3,2],'exec':'bad'})


def test_partial_measured_wall_height_is_preferred_to_its_higher_scan():
    s=service();wall=s.room.walls[0]
    s.room=s.room.model_copy(update={'walls':[wall.model_copy(update={'measured':__import__('core.models',fromlist=['MeasuredDims']).MeasuredDims(height_m=2.3)}),wall.model_copy(update={'wall_id':'w2'})]})
    c=s.ceiling_info('p')['base']
    assert c['mm']==2300 and c['confirmed'] is False and c['src']=='mixed'


def test_existing_selected_kitchen_ceiling_only_applies_to_its_own_polygon():
    s=service();s.p['scene_state'].update(kitchen={'ceiling_mm':2400},kitchen_assembly={'zone_id':'z','zone_polygon_m':[[2,1],[4,1],[4,3],[2,3]],'runs':[]})
    inside=s.place_light('p',{'model':'dome1','center_xz':[3,2],'bottom_mm':1700})
    outside=s.place_light('p',{'model':'dome1','center_xz':[1,2],'bottom_mm':1700})
    assert inside['light']['lamps'][0]['anchor_y_mm']==2400
    assert outside['light']['lamps'][0]['anchor_y_mm']==2600


def test_explicit_table_follow_moves_as_a_unit_and_keeps_old_position_if_blocked():
    s=service();prepare(s)
    table={'placement_id':'table','sku':'decor:table','center_xz':[2,2],'size_m':[1.8,.8,.9],'base_m':0,'yaw_rad':1.5707963267948966}
    s.p['scene_state']['placements']=[table]
    r=s.place_light('p',{'model':'dome1','table_id':'table','follow':True,'dry_run':False})
    table=s.p['scene_state']['placements'][0];table['center_xz']=[3,2]
    s._sync_lights(s.p);light=s.p['scene_state']['ceiling_lights'][0]
    assert light['center_xz']==[3,2]
    table['center_xz']=[4,2]
    s.p['scene_state']['placements'].append({'placement_id':'block','sku':'decor:storage','center_xz':[4,2],'size_m':[.8,2.5,.8],'base_m':0,'yaw_rad':0})
    s._sync_lights(s.p)
    assert light['center_xz']==[3,2] and light['state']=='blocked'


def test_catalog_product_door_space_is_reserved_without_placement_metadata():
    s=service();prepare(s)
    s.catalog=SimpleNamespace(get=lambda sku:SimpleNamespace(category='refrigerator',install_type='freestanding',door_swing_mm=700,install_mm={}))
    s.p['scene_state']['placements']=[{'placement_id':'fridge','sku':'FRIDGE','center_xz':[3,2],'size_m':[.8,2,.7],'base_m':0,'yaw_rad':0}]
    result=s.place_light('p',{'model':'floor1','center_xz':[4.1,2]})
    assert result['check']['state']=='blocked'
    assert any('문' in i['label'] for i in result['check']['issues'])


def test_real_mount_names_are_readable_and_keep_sku_for_support_type():
    s=service();prepare(s)
    s.p['scene_state']['placements']=[{'placement_id':'table','sku':'decor:table','center_xz':[3,2],'size_m':[1.8,.8,.9],'base_m':0,'yaw_rad':0}]
    support=s.ceiling_info('p')['mounts']['supports'][0]
    assert support['label']=='식탁' and support['sku']=='decor:table'


def test_low_half_wall_does_not_pull_light_ceiling_below_3d_ceiling():
    # 3D 천장(walk.js ceilingHeight)처럼 천장까지 닿는 벽만 본다. 1 m 허리벽이 천장을 1 m로 끌어내리면 안 된다
    s=service();wall=s.room.walls[0]
    low=wall.model_copy(update={'wall_id':'half','scanned':wall.scanned.model_copy(update={'height_m':1.0})})
    s.room=s.room.model_copy(update={'walls':[wall,low]})
    c=s.ceiling_info('p')['base']
    assert c['mm']==2600 and c['src']=='scan'
