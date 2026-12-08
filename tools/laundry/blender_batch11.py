"""WL/WA local edits on the frozen Fusion-derived frame; per-SKU photo textures."""
from pathlib import Path
import sys,json,math,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_tower_variants_r6 as v
from blender_variants_r6 import color
from appearance_parts import mesh,lathe,rounded_rect,material
from expansion_batch11 import ROOT,MODELS,QA,SKUS,GROUPS,NATIVE_GROUP,WL_GROUP,WA_GROUP,FLUSH_GROUP,PALETTES,dump,digest

def rear(body,wl,steel,perforated):
    z=.520;seg=180;nr=36
    def yy(r,a):
        lobes=(.5+.5*math.cos(3*(a-math.pi/6)))**(3 if wl else 5)
        return .096-(.040 if wl else .050)*math.sin(math.pi*min(r/.226,1))*(.13+.87*lobes)
    vs=[(r*math.cos(a),yy(r,a),z+r*math.sin(a)) for j in range(nr+1) for r in [.001+.225*j/nr] for i in range(seg) for a in [math.tau*i/seg]];fs=[(j*seg+i,(j+1)*seg+i,(j+1)*seg+(i+1)%seg,j*seg+(i+1)%seg) for j in range(nr) for i in range(seg)];mesh('Washer_LCDThreeDirectionPressedRear',vs,fs,steel,body,'Washer_DrumBack')
    for idx,deg in enumerate([90,210,330]):
        vs=[];nr=18;na=40;inner=.140 if wl else .090
        for j in range(nr+1):
            r=inner+(.223-inner)*j/nr
            for i in range(na+1):
                a=math.radians(deg-29+58*i/na);vs.append((r*math.cos(a),yy(r,a)-.0012,z+r*math.sin(a)))
        fs=[(j*(na+1)+i,(j+1)*(na+1)+i,(j+1)*(na+1)+i+1,j*(na+1)+i+1) for j in range(nr) for i in range(na)];mesh('Washer_LCDPerforatedRear_'+str(idx),vs,fs,perforated,body,uv=True)
    if wl:
        lathe('Washer_WLCentreHubRing',[(.014,.043),(.022,.043),(.031,.047),(.034,.056),(.028,.076),(.014,.076)],steel,body,z)
        black=bpy.data.materials['black'];lathe('Washer_WLHubSocket',[(0,.068),(.014,.068),(.014,.072),(0,.072)],black,body,z)
    else:
        cap=material('WA satin centre cap',(.62,.65,.65),.34,.7);o=lathe('Washer_WAFlatCentreCap',[(0,.041),(.025,.041),(.033,.045),(.035,.054),(.031,.068),(0,.068)],cap,body,z)
        for face in o.data.polygons:
            if face.index<128:face.use_smooth=False

def control(sku,c,create=False):
    name='TowerLCDPhotoPanel';obj=bpy.data.objects.get(name)
    if create:
        z=1.020;h=c['appearance_interface']['control_panel_display_height_m'];obj=mesh(name,[(-.350,-.368,z-h/2),(.350,-.368,z-h/2),(.350,-.368,z+h/2),(-.350,-.368,z+h/2)],[(0,1,2,3)],material('Exact-SKU static LCD panel',(.02,.02,.02),.38,0),bpy.data.objects['Body']);layer=obj.data.uv_layers.new(name='AspectPreservedControlUV')
        for loop,uv in zip(obj.data.loops,[(0,0),(1,0),(1,1),(0,1)]):layer.data[loop.index].uv=uv
    material_=obj.data.materials[0];nodes=material_.node_tree.nodes;links=material_.node_tree.links;node=nodes.get('ExactSKUControlTexture') or nodes.new('ShaderNodeTexImage');node.name='ExactSKUControlTexture';texture=ROOT/c['appearance_interface']['control_texture']['texture_file'];assert digest(texture)==c['appearance_interface']['control_texture']['texture_sha256'];node.image=bpy.data.images.load(str(texture),check_existing=True);node.image.pack();bsdf=nodes['Principled BSDF'];links.new(node.outputs['Color'],bsdf.inputs['Base Color']);links.new(node.outputs['Color'],bsdf.inputs['Emission Color']);bsdf.inputs['Emission Strength'].default_value=.14;bsdf.inputs['Roughness'].default_value=.50;bsdf.inputs['Specular IOR Level'].default_value=.08;bsdf.inputs['IOR'].default_value=1.1;obj['photo_provenance']=json.dumps(c['appearance_interface']['control_texture']);obj['static_display_not_appliance_controller']=True

def build():
    source=MODELS/'groups'/NATIVE_GROUP/'source'/(NATIVE_GROUP+'.blend');before=digest(source)
    for gid in dict.fromkeys(GROUPS.values()):
        sku=next(s for s in SKUS if GROUPS[s]==gid);c=json.loads((MODELS/sku/'metadata/contract.json').read_text(encoding='utf-8'));bpy.ops.wm.open_mainfile(filepath=str(source));body=bpy.data.objects['Body'];steel=bpy.data.objects['Washer_WThreeWingRear'].data.materials[0];perforated=bpy.data.objects['Washer_WPerforatedSector_0'].data.materials[0]
        prefixes=('TowerCentralControl','TowerRowDivider','TowerSegmentDisplay','TowerPower','TowerMode','TowerCourse','TowerOption','TowerControlIndicator','TowerStart','TowerPause','TowerCircleStatus','Washer_WThreeWingRear','Washer_WPerforatedSector','Washer_WCentreHub')
        for obj in list(bpy.data.objects):
            if obj.name.startswith(prefixes):bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.objects['TowerThinQ'].data.body='';rear(body,gid==WL_GROUP,steel,perforated)
        if gid==FLUSH_GROUP:
            for obj in list(bpy.data.objects):
                if obj.name in ['DetergentDrawer'] or obj.name.startswith(('TowerDrawerSeam','TowerDrawerGrip')):bpy.data.objects.remove(obj,do_unlink=True)
            rounded_rect('TowerFlushDrawerFace',-.215,-.3667,.8875,.195,.085,.005,bpy.data.materials['finish'],body);rounded_rect('TowerFlushDrawerSeam',-.215,-.3670,.8875,.195,.085,.005,bpy.data.materials['black'],body,True)
        control(sku,c,True)
        # Front viewing glass and the inner bowl use separate display optics.
        for key in ['Washer','Dryer']:
            obj=bpy.data.objects[key+'_DoorGlass'];m=obj.data.materials[0].copy();m.name='Clear viewing glass approximation '+key+' outer sheen';obj.data.materials[0]=m;n=m.node_tree.nodes['Principled BSDF'];color(m,'#aebbc4');n.inputs['IOR'].default_value=1.08;n.inputs['Roughness'].default_value=.035;n.inputs['Transmission Weight'].default_value=1;m.use_backface_culling=True
        bpy.context.scene['sku']=sku;bpy.context.scene['representative_source_sku']=sku;bpy.context.scene['native_source_group']=NATIVE_GROUP;bpy.context.scene['local_shape_scope']='Photo-display estimates for LCD face,3-direction rear and drawer. No physical interface or hinge approval.';folder=MODELS/'groups'/gid/'source';folder.mkdir(parents=True,exist_ok=True);bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(folder/(gid+'.blend')));assert digest(source)==before
    native=[MODELS/'groups'/NATIVE_GROUP/'source'/(NATIVE_GROUP+ext) for ext in ['.f3d','.step','.blend']];dump(QA/'shared-native-reference.json',{'native_source_group':NATIVE_GROUP,'new_native_CAD_files':0,'new_local_geometry_groups':3,'immutable_reused_files':[{'file':p.relative_to(ROOT).as_posix(),'sha256':digest(p)} for p in native],'prior_native_reopen_evidence':'docs/laundry/expansion-60/batch-08/native-reopen.json','native_scope':'Frozen50-body Fusion/STEP frame. New Blender LCD/rear/drawer derivatives; no color CAD clones.'});print('THREE_LCD_LOCAL_DERIVATIVES_BUILT',flush=True)

def detail(sku,c):
    lower=c['finish']['hex_approx'];upper=c['finish']['upper_hex_approx'];white=c['finish']['cabinet_hex_approx']=='#efefed'
    for name,hexv in [('finish',lower),('upper_finish',upper)]:
        n=bpy.data.materials[name].node_tree.nodes['Principled BSDF'];n.inputs['Metallic'].default_value=PALETTES[sku]['metallic'];n.inputs['Roughness'].default_value=PALETTES[sku]['roughness'];n.inputs['Specular IOR Level'].default_value=.15 if hexv in ['#202e29','#1c2440'] else .5
    color(bpy.data.materials['Tower brand ink'],'#b8c0bb' if upper=='#202e29' else '#262829');brand=bpy.data.materials['Tower brand ink'].node_tree.nodes['Principled BSDF'];brand.inputs['Specular IOR Level'].default_value=0;brand.inputs['Roughness'].default_value=.8;color(bpy.data.materials['recess'],'#19221e' if lower in ['#202e29','#1c2440'] else '#b8b8b0')
    side=next(m for m in bpy.data.materials if m.name.lower()=='tower side press contour');color(side,'#c6c8c4' if white else '#666b6d')
    n=bpy.data.materials['charcoal'].node_tree.nodes['Principled BSDF'];n.inputs['Specular IOR Level'].default_value=.24 if white else .08;n.inputs['Roughness'].default_value=.45 if white else .62
    color(bpy.data.objects['Dryer_DoorInnerLiner'].data.materials[0],PALETTES[sku]['dryer_inner']);control(sku,c)
    for m in bpy.data.materials:
        if m.name.startswith('Polished stamped stainless'):m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.24
    # Rebuild clips using each exact photo's recorded preview pose.
    for d in c['motion']['preview']['doors']:
        door=bpy.data.objects[d['node']];door.animation_data_clear();name=d['key'].capitalize()+'DoorOpen'
        if bpy.data.actions.get(name):bpy.data.actions.remove(bpy.data.actions[name])
        for frame,angle in [(1,0),(31,d['angle_deg'])]:door.rotation_euler.z=-math.radians(angle);door.keyframe_insert(data_path='rotation_euler',frame=frame)
        action=door.animation_data.action;action.name=name;track=door.animation_data.nla_tracks.new();track.name=name;track.strips.new(name,1,action);track.mute=True;door.animation_data.action=None;door.rotation_euler.z=0
    bpy.context.scene.frame_set(1)

v.ROOT=ROOT;v.MODELS=MODELS;v.QA=QA;v.SKUS=SKUS;v.GROUPS=GROUPS;v.PALETTES=PALETTES;v.VARIANT_TAG='batch11';v.VARIANT_DETAIL_HOOK=detail;v.REUSE_IDENTICAL_RENDER_VIEWS=True
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['export']
    if args[0]=='build':build()
    elif args[0]=='export':v.export(args[1:] or SKUS)
    elif args[0]=='render':
        for sku in args[1:] or SKUS:v.render(sku)
