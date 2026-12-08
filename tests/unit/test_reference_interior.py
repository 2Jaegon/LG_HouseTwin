"""레퍼런스 마감도 선택한 영역·실제 벽·창을 지키는 표시용 부재다."""
from copy import deepcopy
import math

import pytest
from core.models import Room
from core.kitchen_area import near_or_in


def setup():
    room=Room.model_validate({'floor':[[0,0],[4,0],[4,3],[0,3]],'walls':[
        {'wall_id':'w1','start':[0,0],'end':[4,0],'thickness_m':.1,'scanned':{'length_m':4,'height_m':2.6}}],
        'openings':[{'opening_id':'win','type':'window','wall_id':'w1','offset_m':1,'width_m':1,'sill_m':1.1,'height_m':.8}]})
    upper={'placement_id':'u1','sku':'decor:cab_wall','wall_id':'w1','center_xz':[3,.25],
           'yaw_rad':math.pi/2,'size_m':[1,.8,.37],'base_m':1.6,'cab':{'kind':'wall'}}
    state={'placements':[upper,{'placement_id':'keep','sku':'LG_KEEP','size_m':[.9,1.8,.7],'center_xz':[3,2],'yaw_rad':0}],
           'materials':{'floor':'#123456'},'kitchen_assembly':{'runs':[{'wall_id':'w1','cabinets':[{'placement_id':'u1','tier':'wall','s0':2500,'w':1000}],
           'finishes':{'countertops':[{'s0':200,'s1':3800,'box':{'base_m':.88,'size_m':[3.6,.03,.62]}}]}}]}}
    spec={'reference_id':'manual_ref','zone_id':'selected','area':[[[0,0],[4,0],[4,3],[0,3]]], 'walls':[{'wall_id':'w1'}]}
    ref={'referenceId':'manual_ref','materialPreferences':{'floor':'#d4c3a4','backsplash':'#eeece6'},
         'detailPreferences':{'floor_kind':'wood','backsplash_pattern':'brick'},'finishPreferences':{'indirect_light':True}}
    walls={'w1':{'start':[0,0],'end':[4,0],'thickness_m':.1,'inward_hint':[2,2],'ceiling':{'mm':2600,'ok':True,'confirmed':False}}}
    return room,state,spec,ref,walls


def build(*args):
    from core.reference_interior import build_interior
    return build_interior(*args)


def test_actual_backsplash_avoids_window_and_light_is_a_proposal_with_unconfirmed_power():
    args=setup();before=deepcopy(args)
    result=build(*args)
    splash=[p for p in result['parts'] if p['kind']=='reference_backsplash']
    lights=[p for p in result['parts'] if p['kind']=='reference_light']
    assert splash and lights
    assert all(p['extras'].get('wall_range_mm') for p in splash+lights)
    for p in splash:
        cx,y,cz=p['center'];w,h,d=p['size']
        assert y+h/2<=1.6+.0001 and y-h/2>=.91-.0001
        # w1의 폭 축은 세계X. 창의 x=1..2 / y=1.1..1.9는 덮지 않는다.
        assert min(cx+w/2,2)-max(cx-w/2,1)<=1e-6 or min(y+h/2,1.9)-max(y-h/2,1.1)<=1e-6
        assert cz-d/2>=.05-1e-6
    assert all(p['extras']['proposal'] for p in lights)
    assert any(c['code']=='reference_lighting' and c['status']=='check' for c in result['checks'])
    assert result['zone_id']=='selected' and result['reference_id']=='manual_ref'
    assert args==before


@pytest.mark.parametrize('opening_type,sill,height',[('window',1.1,.9),('door',0,2.1)])
def test_backsplash_subtracts_openings_on_every_member_of_a_merged_wall(opening_type,sill,height):
    room,state,spec,ref,walls=setup()
    data=room.model_dump()
    data['walls'][0]['end']=[2,0]
    data['walls'].append({**deepcopy(data['walls'][0]),'wall_id':'w2','start':[2,0],'end':[4,0]})
    data['openings']=[{'opening_id':'second','type':opening_type,'wall_id':'w2','offset_m':.5,
                       'width_m':1,'height_m':height,'sill_m':sill}]
    walls['w1']['wall_ids']=['w1','w2']
    result=build(Room.model_validate(data),state,spec,ref,walls)
    splash=[p for p in result['parts'] if p['kind']=='reference_backsplash']
    assert splash
    for part in splash:
        x,y,_=part['center'];w,h,_=part['size']
        assert min(x+w/2,3.5)-max(x-w/2,2.5)<=1e-6 or min(y+h/2,sill+height)-max(y-h/2,sill)<=1e-6


@pytest.mark.parametrize('polygon',[
    [[0,0],[4,0],[4,1],[1,1],[1,3],[0,3]],
    [[0,0],[4,0],[3,3],[1,2],[0,3]],
])
def test_floor_pattern_is_clipped_to_one_selected_concave_region(polygon):
    args=list(setup());args[2]['area']=[polygon];args[3]['detailPreferences']['floor_kind']='tile'
    result=build(*args)
    floors=[p for p in result['parts'] if p['kind']=='reference_floor']
    assert floors and len(floors)<500
    area=0
    for part in floors:
        surface=part['extras']['reference_surface']
        points=surface['polygon_m']
        assert all(near_or_in(v,polygon,1e-7) for v in points)
        for a,b in zip(points,points[1:]+points[:1]):
            assert near_or_in([(a[0]+b[0])/2,(a[1]+b[1])/2],polygon,1e-7)
        area+=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1])))/2
    wanted=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(polygon,polygon[1:]+polygon[:1])))/2
    assert .96*wanted<area<=wanted+1e-6


def test_missing_region_does_not_repaint_the_whole_home_and_open_edge_is_not_a_wall():
    args=list(setup());args[2]['area']=[];args[2]['zone_id']=None;args[2]['walls']=[]
    result=build(*args)
    assert not result['parts']
    assert result['report']['excluded']
    args=list(setup());args[4]={}
    result=build(*args)
    assert not any(p['kind']=='reference_backsplash' for p in result['parts'])


def test_wall_scope_can_style_actual_selected_wall_without_repainting_floor():
    args=list(setup());args[2].update(scope='wall',zone_id=None,area=[])
    result=build(*args)
    assert any(p['kind']=='reference_backsplash' for p in result['parts'])
    assert not any(p['kind']=='reference_floor' for p in result['parts'])


def test_fallback_render_uses_concave_floor_triangles_not_the_bounding_box(tmp_path,monkeypatch):
    from worker import plan_render as render
    from recommender.ceiling_finish import _triangulate
    polygon=[[0,0],[4,0],[4,1],[1,1],[1,3],[0,3]]
    surface={'polygon_m':polygon,'height_m':.004,'triangles':_triangulate(polygon)}
    part={'name':'reference:floor','kind':'reference_floor','center':[2,.004,1.5],'size':[4,.001,3],
          'yaw':0,'color':'#ff0011','extras':{'reference_surface':surface}}
    monkeypatch.setattr(render,'boxes_for_room',lambda *_:[part])
    original=render.ImageDraw.Draw;calls=[]
    class Recorder:
        def __init__(self,*args):self.draw=original(*args)
        def polygon(self,points,**kw):calls.append(points);return self.draw.polygon(points,**kw)
    monkeypatch.setattr(render.ImageDraw,'Draw',Recorder)
    render.render_png(setup()[0],tmp_path/'floor.png',size=(400,300))
    assert len(calls)==len(surface['triangles'])
    assert all(len(points)==3 for points in calls)


def test_refreshed_region_removes_old_parts_and_unknown_preferences_create_nothing():
    args=list(setup());args[1]['kitchen_assembly']['reference_design']={'reference_id':'old','parts':[{'name':'old'}]}
    args[3]={'referenceId':'manual_ref'}
    result=build(*args)
    assert result['parts']==[]
    assert result['reference_id']=='manual_ref'


def test_stale_reference_is_rejected_before_any_candidate_can_change_the_scene(tmp_path,monkeypatch):
    from core.service import Service
    svc=Service(storage=tmp_path/'st')
    def touched(*args):raise AssertionError('stale 레퍼런스를 배치하기 전에 거부해야 한다')
    monkeypatch.setattr(svc,'_clear_planned_zone',touched)
    p={'scene_state':{'placements':[]}}
    spec={'scope':'kitchen','zone_id':'z','layout':'straight','walls':[],
          'reference_id':'ref_white_vertical','reference_revision':'0'*64}
    before=deepcopy(p)
    result,q=svc._try_spec(Room(walls=[]),p,spec,{})
    assert result['ok'] is False and q is None
    assert result['issues'][0]['code']=='reference_stale' and p==before


def test_reference_palette_updates_only_owned_cabinets_and_not_another_zone(tmp_path):
    from core.service import Service
    from recommender.cabinet import normalize
    svc=Service(storage=tmp_path/'st')
    p={'scene_state':{'placements':[{'placement_id':name,'cab':normalize({'kind':'base'})} for name in ('selected','other')],
       'kitchen_assembly':{'runs':[{'cabinets':[{'placement_id':'selected'},{'placement_id':'other'}]}],'style':{'front':'walnut'}}}}
    other=deepcopy(p['scene_state']['placements'][1])
    svc._asm_set_finish(p,{'front':'warmwhite_matte','handle':'push'},placement_ids={'selected'})
    assert p['scene_state']['placements'][0]['cab']['finish']['handle']=='push'
    assert p['scene_state']['placements'][1]==other
    assert p['scene_state']['kitchen_assembly']['style']=={'front':'walnut'}


def test_cabinetry_report_describes_only_actual_caps_and_adjacent_tall_units():
    from core.reference_interior import cabinetry_report
    placements=[{'placement_id':name,'cab':{'kind':'fridge' if name=='f' else 'tall',
        'ceiling_finish':{'state':'on','height_mm':120,'parts':[{'name':'ceiling_fill_0'}],
          'checks':[{'label':'천장 높이 확인 필요'}]}}} for name in ('f','t')]
    runs=[{'cabinets':[{'placement_id':'f','s0':0,'w':900},{'placement_id':'t','s0':900,'w':600}]}]
    out=cabinetry_report(placements,runs)
    assert any('천장까지' in x and '시안' in x for x in out['applied'])
    assert any('키큰장 블록' in x for x in out['applied'])
    assert '천장 높이 확인 필요' in out['unknown']
    placements[0]['cab']['ceiling_finish']['state']='need_ceiling'
    placements[1]['cab']['ceiling_finish']['parts']=[]
    runs[0]['cabinets'][1]['s0']=2000
    missing=cabinetry_report(placements,runs,prefer_block=True)
    assert missing['applied']==[]
    assert any('키큰장 블록' in x for x in missing['changed'])


def test_exported_glb_contains_exact_reference_surfaces_and_light_material(tmp_path):
    import json,struct
    from worker.glb import boxes_for_room,write_glb
    room,state,spec,ref,walls=setup()
    from recommender.cabinet import normalize
    state['placements'][0]['cab']=normalize({'kind':'wall','outer_mm':{'w':1000,'h':800,'d':370}})
    state['kitchen_assembly']['runs'][0]['finishes']['countertops'][0]['box'].update(center_xz=[2,.34],yaw_rad=math.pi/2)
    design=build(room,state,spec,ref,walls)
    state['kitchen_assembly']['reference_design']=design
    boxes=boxes_for_room(room,state)
    parts=[b for b in boxes if b.get('extras',{}).get('reference_part')]
    assert len(parts)==len(design['parts'])
    path=write_glb(parts,tmp_path/'reference.glb')
    data=path.read_bytes();length=struct.unpack_from('<I',data,12)[0];gltf=json.loads(data[20:20+length])
    floor=next(n for n in gltf['nodes'] if n['extras']['kind']=='reference_floor')
    assert floor['scale']==[1,1,1] and floor['translation']==[0,0,0]
    primitive=gltf['meshes'][floor['mesh']]['primitives'][0]
    assert gltf['accessors'][primitive['attributes']['POSITION']]['count']>=3
    assert any(m.get('emissiveFactor') for m in gltf['materials'])
