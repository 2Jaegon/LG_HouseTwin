"""D20 local drum derivative; immutable native frame and exact SKU display controls."""
from pathlib import Path
import sys,json,math,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_tower_variants_r6 as v
from blender_variants_r6 import color
from appearance_parts import mesh,lathe,label,line,material
from expansion_batch10 import ROOT,MODELS,QA,SKUS,GROUP,GROUPS,NATIVE_GROUP,PALETTES,dump,digest

def build():
    source=MODELS/'groups'/NATIVE_GROUP/'source'/(NATIVE_GROUP+'.blend');before=digest(source)
    bpy.ops.wm.open_mainfile(filepath=str(source));body=bpy.data.objects['Body'];steel=bpy.data.objects['Dryer_StampedRearDish'].data.materials[0]
    perforated=next(o.data.materials[0] for o in bpy.data.objects if o.name.startswith('Dryer_PerforatedRearSector'))
    for o in list(bpy.data.objects):
        if o.name.startswith('Dryer_') and any(k in o.name for k in ['StampedRearDish','PerforatedRearSector','PressedSectorLip','RearPressedHub']):bpy.data.objects.remove(o,do_unlink=True)
    z=1.478
    def yy(r):return .089-.026*math.sin(math.pi*min(max((r-.098)/.128,0),1))
    seg=180;nr=30;verts=[(r*math.cos(a),yy(r),z+r*math.sin(a)) for j in range(nr+1) for r in [.098+.128*j/nr] for i in range(seg) for a in [math.tau*i/seg]]
    faces=[(j*seg+i,(j+1)*seg+i,(j+1)*seg+(i+1)%seg,j*seg+(i+1)%seg) for j in range(nr) for i in range(seg)]
    mesh('Dryer_D20AnnularPressedRear',verts,faces,steel,body,'Dryer_DrumBack')
    for idx,deg in enumerate([30,90,150,215,325]):
        width=24 if deg==90 else 30;na=24;nr=10;vs=[]
        for j in range(nr+1):
            r=.178+.045*j/nr
            for i in range(na+1):
                a=math.radians(deg-width/2+width*i/na);vs.append((r*math.cos(a),yy(r)-.0012,z+r*math.sin(a)))
        fs=[(j*(na+1)+i,(j+1)*(na+1)+i,(j+1)*(na+1)+i+1,j*(na+1)+i+1) for j in range(nr) for i in range(na)]
        mesh('Dryer_D20PerforatedRear_'+str(idx),vs,fs,perforated,body,uv=True)
    cap=material('D20 flat grey central cap',(.46,.50,.51),.52,.05)
    cap_object=lathe('Dryer_D20FlatCentralCap',[(0,.056),(.078,.056),(.090,.060),(.094,.071),(.090,.085),(0,.085)],cap,body,z)
    for face in cap_object.data.polygons:
        if face.index<128:face.use_smooth=False
    lathe('Dryer_D20CentreCapMetalRim',[(.089,.060),(.096,.064),(.098,.073),(.095,.082),(.092,.076)],steel,body,z)
    lathe('Dryer_D20SmallCentreFastener',[(0,.054),(.003,.054),(.0035,.056),(.003,.059),(0,.059)],steel,body,z)
    folder=MODELS/'groups'/GROUP/'source';folder.mkdir(parents=True,exist_ok=True)
    bpy.context.scene['native_source_group']=NATIVE_GROUP;bpy.context.scene['local_D20_drum_dimensions']='Photo display estimates; no hidden geometry or installation-interface approval.'
    bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(folder/(GROUP+'.blend')));assert digest(source)==before
    native=[MODELS/'groups'/NATIVE_GROUP/'source'/(NATIVE_GROUP+ext) for ext in ['.f3d','.step','.blend']]
    dump(QA/'shared-native-reference.json',{'native_source_group':NATIVE_GROUP,'new_native_CAD_files':0,'new_local_geometry_groups':1,'immutable_reused_files':[{'file':p.relative_to(ROOT).as_posix(),'sha256':digest(p)} for p in native],'prior_native_reopen_evidence':'models/lg/laundry/groups/'+NATIVE_GROUP+'/qa','native_scope':'50-body Fusion/STEP editable frame and coarse parts; this batch adds editable Blender D20 display drum. No color CAD clones.'})
    print('D20_LOCAL_DRUM_BUILT_NATIVE_FRAME_UNCHANGED',flush=True)

def clips(c):
    for d in c['motion']['preview']['doors']:
        door=bpy.data.objects[d['node']];door.animation_data_clear();name=d['key'].capitalize()+'DoorOpen'
        if bpy.data.actions.get(name):bpy.data.actions.remove(bpy.data.actions[name])
        for frame,angle in [(1,0),(31,d['angle_deg'])]:
            door.rotation_euler.z=-math.radians(angle);door.keyframe_insert(data_path='rotation_euler',frame=frame)
        action=door.animation_data.action;action.name=name;track=door.animation_data.nla_tracks.new();track.name=name;track.strips.new(name,1,action);track.mute=True;door.animation_data.action=None;door.rotation_euler.z=0
    bpy.context.scene.frame_set(1)

def detail(sku,c):
    # Common finish helpers use their own palette table; these four use the same optical settings.
    lower=c['finish']['hex_approx'];upper=c['finish']['upper_hex_approx'];white=c['finish']['cabinet_hex_approx']=='#efefed'
    for name,hexv in [('finish',lower),('upper_finish',upper)]:
        n=bpy.data.materials[name].node_tree.nodes['Principled BSDF'];n.inputs['Metallic'].default_value=.02;n.inputs['Roughness'].default_value=.42;n.inputs['Specular IOR Level'].default_value=.15 if hexv=='#202e29' else .5
    color(bpy.data.materials['Tower brand ink'],'#b8c0bb' if upper=='#202e29' else '#4c5254');color(bpy.data.materials['recess'],'#19221e' if lower=='#202e29' else '#b8b8b0');color(bpy.data.materials['Tower side press contour'],'#c6c8c4' if white else '#666b6d')
    n=bpy.data.materials['charcoal'].node_tree.nodes['Principled BSDF'];n.inputs['Specular IOR Level'].default_value=.24 if white else .08;n.inputs['Roughness'].default_value=.45 if white else .62
    color(bpy.data.objects['Dryer_DoorInnerLiner'].data.materials[0],PALETTES[sku]['dryer_inner'])
    bpy.data.objects['TowerThinQ'].data.body=c['appearance_interface']['right_brand']
    body=bpy.data.objects['Body'];ink=bpy.data.materials['Tower soft printed control ink'];y=-.3677
    for o in list(bpy.data.objects):
        if o.name.startswith(('TowerOption_','TowerControlIndicator_','TowerD20Option','TowerD20Warranty')):bpy.data.objects.remove(o,do_unlink=True)
    for key,zz in [('dryer',1.044),('washer',.996)]:
        left=['절약모드','건조정도','시간건조'] if key=='dryer' else ['세탁','헹굼','탈수']
        for i,word in enumerate(left):
            x=.052+i*.039;label('TowerD20Option_'+key,word,.0037,(x,y,zz-.010),ink,body)
            for j in range(3):line('TowerD20OptionIndicator_'+key,[(x-.001,y,zz+.003+j*.006),(x+.001,y,zz+.003+j*.006)],.0004,ink,body)
        words=(['스팀','콘덴서케어','스팀리프레쉬','통살균'] if c['appearance_interface']['dryer_steam_controls'] else ['구김방지','콘덴서케어','패딩리프레쉬','통살균']) if key=='dryer' else ['터보샷','건조준비','물온도','통살균']
        for i,word in enumerate(words):
            x=.175+(i%2)*.040;zrow=zz+.014-(i//2)*.024;label('TowerD20OptionAction_'+key,word,.0034,(x,y,zrow),ink,body);line('TowerD20OptionUnderline_'+key,[(x-.014,y,zrow-.007),(x+.014,y,zrow-.007)],.0002,ink,body)
    if c['appearance_interface']['warranty_10_badge']:
        label('TowerD20Warranty10','10',.016,(.328,y,1.020),ink,body);label('TowerD20WarrantyWords','INVERTER',.0028,(.306,y,1.025),ink,body)
    clips(c)

v.ROOT=ROOT;v.MODELS=MODELS;v.QA=QA;v.SKUS=SKUS;v.GROUPS=GROUPS;v.PALETTES=PALETTES;v.VARIANT_TAG='batch10';v.VARIANT_DETAIL_HOOK=detail
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['export']
    if args[0]=='build':build()
    elif args[0]=='export':v.export(args[1:] or SKUS)
    elif args[0]=='render':
        for sku in args[1:] or SKUS:v.render(sku)
