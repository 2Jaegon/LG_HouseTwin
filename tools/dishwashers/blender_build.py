"""Blender 5.3: import native Fusion OBJ in mm, scale once, refine, animate, export."""
from pathlib import Path
import bpy,json,math,sys,hashlib
from mathutils import Vector,Matrix
R=Path(__file__).resolve().parents[2];M=R/'models/lg/dishwashers'
sys.path.insert(0,str(Path(__file__).resolve().parent))
from interior_detail import refine
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
groups=json.loads((M/'shared/geometry-groups.json').read_text('utf8'))

def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf8')
def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def mat(name,rgb,rough=.4,metal=0,emission=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes['Principled BSDF'];color=(*[linear(v) for v in rgb],1)
    n.inputs['Base Color'].default_value=color;n.inputs['Roughness'].default_value=rough;n.inputs['Metallic'].default_value=metal
    if emission:n.inputs['Emission Color'].default_value=color;n.inputs['Emission Strength'].default_value=emission
    m.diffuse_color=color;return m
def empty(name,pos=(0,0,0)):
    o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.location=pos;return o
def parent(o,p):
    # All assembly roots and new details are unparented here. Their local TRS is
    # current without forcing a complete scene evaluation for every wire.
    assert o.parent is None and p.parent is None
    world=o.matrix_basis.copy();o.parent=p;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=p.matrix_basis.inverted()@world
def bounds(objects):
    bpy.context.view_layer.update();vs=[o.matrix_world@Vector(v) for o in objects if o.type=='MESH' for v in o.bound_box]
    lo=[min(v[i] for v in vs) for i in range(3)];hi=[max(v[i] for v in vs) for i in range(3)]
    return {'min':lo,'max':hi,'size':[b-a for a,b in zip(lo,hi)]}
def curve(name,points,radius,material,par=None):
    data=bpy.data.curves.new(name,'CURVE');data.dimensions='3D';data.resolution_u=1;data.bevel_depth=radius*.001;data.bevel_resolution=1;data.resolution_u=1
    s=data.splines.new('POLY');s.points.add(len(points)-1)
    for p,co in zip(s.points,points):p.co=(*[v*.001 for v in co],1)
    o=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(o);o.data.materials.append(material)
    if par:parent(o,par)
    return o
def cube(name,lo,hi,material,par=None,bevel=.6):
    a,b=Vector(lo)*.001,Vector(hi)*.001;bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)/2);o=bpy.context.object;o.name=name;o.dimensions=b-a;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(material)
    if bevel:mod=o.modifiers.new('Estimated edge radius','BEVEL');mod.width=bevel*.001;mod.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL')
    if par:parent(o,par)
    return o
def text(name,value,size,pos,material,par,front=True):
    data=bpy.data.curves.new(name,'FONT');data.body=value;data.size=size*.001;data.align_x='CENTER';data.align_y='CENTER';data.space_character=1.05;data.resolution_u=3
    font=Path('C:/Windows/Fonts/malgun.ttf')
    if font.exists():data.font=bpy.data.fonts.load(str(font))
    o=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(o);o.location=Vector(pos)*.001;o.rotation_euler.x=math.pi/2 if front else 0;o.data.materials.append(material);parent(o,par)
    bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.convert(target='MESH');o.select_set(False)
    return o
def stash(o,name,path,start,end):
    for frame,val in [(1,start),(31,end)]:setattr(o,path,val);o.keyframe_insert(data_path=path,frame=frame)
    a=o.animation_data.action;a.name=name
    for layer in a.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for f in bag.fcurves:
                    for k in f.keyframe_points:k.interpolation='LINEAR'
    t=o.animation_data.nla_tracks.new();t.name=name;t.strips.new(name,1,a);t.mute=True;o.animation_data.action=None;setattr(o,path,start)
def aim(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()

for group in groups:
    if args and group['id'] not in args:continue
    gd=M/'groups'/group['id'];rec=json.loads((gd/'recipe.json').read_text('utf8'));cad=json.loads((gd/'qa/fusion.json').read_text('utf8'))
    representative=group['representative'];meta=json.loads((M/representative/'metadata/contract.json').read_text('utf8'))
    bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1;scene.render.fps=30;scene.frame_end=31
    mats={k:mat(k,*v) for k,v in {'finish':((.847,.82,.745),.32,.18),'charcoal':((.13,.14,.14),.48,.18),'black':((.035,.04,.04),.62,0),'steel':((.57,.6,.61),.24,.82),'rack':((.44,.46,.47),.31,.45),'grey':((.24,.26,.27),.48,.12),'dispenser':((.3,.32,.32),.42,.2),'blue':((.17,.28,.35),.4,.2),'light':((1,.96,.82),.2,0,2),'label':((.48,.46,.43),.55,0),'red':((.55,.12,.12),.5,0)}.items()}
    for key,rgb,rough,metal in [('steel',(.73,.75,.76),.13,.94),('rack',(.24,.25,.25),.26,.25),('grey',(.22,.235,.24),.38,.08)]:
        mats[key]=mat(key+' photo estimate',rgb,rough,metal)
    mats['handle']=mat('Brushed handle estimate',(.73,.74,.73),.26,.7)
    mats['brass']=mat('Steam insert visual estimate',(.73,.48,.17),.27,.7)
    # Import the actual Fusion tessellation, then convert mm to m exactly once.
    bpy.ops.wm.obj_import(filepath=str(gd/'source'/(group['id']+'-mm.obj')),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True)
    imported=[o for o in scene.objects if o.type=='MESH'];specs={p['name']:p for p in rec['parts']}
    assert len(imported)==len(specs),(len(imported),len(specs))
    nodes={'body':empty('Body'),'door':empty('DoorHinge',Vector(rec['pivot_mm'])*.001)}
    for key in rec['racks']:nodes[key]=empty('Rack_'+key)
    for o in imported:
        assert o.name in specs,o.name
        o.scale*=.001;bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.select_set(False)
        p=specs[o.name];o.data.materials.clear();o.data.materials.append(mats[p['material']]);o['evidence']='visualization_estimate';o['native_fusion_part']=o.name
        actual=bounds([o]);assert max(abs(actual[k][i]*1000-cad['parts_bounds_mm'][o.name][{'min':'lo','max':'hi'}[k]][i]) for k in ['min','max'] for i in range(3))<.02,o.name
        if o.name=='HandleSlope':
            for v in o.data.vertices:
                if v.co.z>.756 and v.co.y<-.28:v.co.y+=.012
        mod=o.modifiers.new('Estimated edge radius','BEVEL');mod.width=(1.9 if o.name.startswith('Rack_') else p['bevel_mm'])*.001;mod.segments=4;o.modifiers.new('Normals','WEIGHTED_NORMAL');parent(o,nodes[p['parent']])
    original_bounds=bounds(imported);assert max(abs(a-b) for a,b in zip(original_bounds['size'],[.598,.567,.815]))<.00002
    # The real lower brace has clipped stamped sections and visible threaded feet.
    for x in [-268,268]:
        for y in [-230,240]:
            ob=bpy.data.objects.get(f'LevelFoot_{x}_{y}')
            if ob:bpy.data.objects.remove(ob,do_unlink=True)
            bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.014,depth=.009,location=(x*.001,y*.001,.0045));o=bpy.context.object;o.name=f'LevelFoot_{x}_{y}';o.data.materials.append(mats['black']);parent(o,nodes['body'])
            for z in range(12,38,4):
                bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=.0085,depth=.002,location=(x*.001,y*.001,z*.001));o=bpy.context.object;o.name='FootThread';o.data.materials.append(mats['black']);parent(o,nodes['body'])
    for x in [-180,-60,60,180]:
        cube('StampedBraceSection',[x-58,-253,54],[x+58,-250,min(rec['pivot_mm'][2]-4,110)],mats['steel'],nodes['body'],4)
        curve('BraceStampRib',[(x-45,-253.2,61),(x-37,-253.2,74),(x+37,-253.2,74),(x+45,-253.2,61)],1.1,mats['grey'],nodes['body'])
    # Door's rolled tub edge and stamped channels remain attached to the door.
    bottom=rec['panel_bottom_mm']
    for x in [-274,274]:curve('DoorRolledEdge',[(x,-248,bottom+25),(x,-248,785)],3.2,mats['steel'],nodes['door'])
    for z in [bottom+30,760]:curve('DoorPressedChannel',[(-263,-250,z),(-250,-246,z+12),(250,-246,z+12),(263,-250,z)],3.0,mats['steel'],nodes['door'])
    cube('DetergentFlipLid',[-214,-236,591],[-92,-234,662],mats['grey'],nodes['door'],4)
    for z in [610,619,628]:curve('DispenserGrip',[(-160,-233.5,z),(-125,-233.5,z)],1,mats['black'],nodes['door'])
    if meta['rack_configuration']['value'].get('스팀')=='O':
        for x in [-180,-70,70,180]:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=1,location=(x*.001,-.248,(bottom+90)*.001));o=bpy.context.object;o.name='SteamJetRim';o.scale=(.020,.006,.020);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mats['steel']);parent(o,nodes['door'])
            bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=.006,depth=.003,location=(x*.001,-.240,(bottom+90)*.001),rotation=(math.pi/2,0,0));o=bpy.context.object;o.name='SteamJetNozzle';o.data.materials.append(mats['grey']);parent(o,nodes['door'])
    if 'cutlery' not in rec['racks']:
        for z in range(265,390,14):
            curve('CutleryBasketRib',[(130,-76,z),(242,-76,z)],1.5,mats['black'],nodes['lower'])
        for x in range(144,236,15):curve('CutleryBasketVertical',[(x,-76,260),(x,-76,392)],1.3,mats['black'],nodes['lower'])
    # Extra wire geometry is additive appearance detail, never an installation source.
    for key,r in rec['racks'].items():
        par=nodes[key];x=r['width']/2;front=r['front'];back=front+r['depth'];b=r['bottom'];top=r['top'];thin=1.7 if key!='cutlery' else 1.3
        for n,xx in enumerate(range(int(-x+14),int(x),22 if key!='cutlery' else 16)):
            level=b+(18 if key=='upper' and (abs(xx)>160 or abs(xx)<45) else 0)
            curve(f'{key}_wireU_{n}',[(xx,front,top),(xx,front+3,level),(xx,back-3,level),(xx,back,top)],thin,mats['rack'],par)
        for n,yy in enumerate(range(int(front+14),int(back),29)):
            curve(f'{key}_wireCross_{n}',[(-x,yy,top),(-x+3,yy,b),(x-3,yy,b),(x,yy,top)],thin,mats['rack'],par)
        if key!='cutlery':
            for xx in [-160,-90,20,90,175]:
                for n,yy in enumerate(range(int(front+35),int(back-10),35)):
                    curve(f'{key}_tine_{xx}_{n}',[(xx,yy,b+1),(xx,yy-12,b+75)],1.5,mats['rack'],par)
            for xx in [-x,x]:
                for yy in [front+50,back-50]:
                    bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=.011,depth=.009,location=(xx*.001,yy*.001,(b-8)*.001),rotation=(0,math.pi/2,0));wheel=bpy.context.object;wheel.name=f'{key}_wheel';wheel.data.materials.append(mats['black']);parent(wheel,par)
        if key=='upper' and not meta['sku'].startswith('DUE1'):
            for xx in [-260,195]:
                cube('CupShelf', [xx,front+30,top-12],[xx+65,back-20,top-8],mats['grey'],par)
    # Visible lower spray arm, sump and drain filter; intentionally simplified.
    for name,radius,depth,pos,ma in [('Filter',.045,.018,(.11,.08,.185),'grey'),('SaltCap',.031,.014,(-.15,-.13,.184),'grey'),('SprayHub',.032,.04,(0,0,.205),'grey')]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=radius,depth=depth,location=pos);o=bpy.context.object;o.name=name;o.data.materials.append(mats[ma]);parent(o,nodes['body'])
    curve('LowerSprayArm',[(-210,-80,205),(0,0,213),(210,70,205)],9,mats['grey'],nodes['body'])
    if meta['rack_configuration']['value'].get('세척 노즐 - 스테인리스 커버')=='O':curve('SpraySteelCover',[(-190,-74,216),(0,0,224),(190,64,216)],5,mats['steel'],nodes['body'])
    fronttouch='전면' in meta['control_location']['value']
    if fronttouch:
        words=['전원','자동','1시간','일반','강력','조용','살균','헹굼','예약','시작/정지']
        for i,v in enumerate(words):text('ControlLabel_'+str(i),v,3.5,[-250+i*55.5,-283.5,784],mats['label'],nodes['door'])
        text('TimeDisplay','1:00',12,[10,-283.5,780],mats['light'],nodes['door'])
    else:
        text('TimeDisplay','1:00',15,[0,-283.5,782],mats['light'],nodes['door'])
        words=['전원','자동','1시간','강력','조용','살균','헹굼','시작']
        for i,v in enumerate(words):text('TopControl_'+str(i),v,4,[-250+i*70,-270,808.1],mats['label'],nodes['door'],front=False)
    # Small own hardware details that match the visible chassis vocabulary.
    for x in [-265,265]:
        for z in [45,80,700]:
            bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=.0032,depth=.002,location=(x*.001,-.253,z*.001),rotation=(math.pi/2,0,0));o=bpy.context.object;o.name='BracketScrew';o.data.materials.append(mats['steel']);parent(o,nodes['body'])
    refine(rec,meta,nodes,mats,curve,cube,parent,text)
    # Curves must be mesh for GLB. Convert only this task's local scene objects.
    bpy.ops.object.select_all(action='DESELECT')
    wires=[o for o in scene.objects if o.type=='CURVE']
    for o in wires:o.select_set(True)
    if wires:
        bpy.context.view_layer.objects.active=wires[0];bpy.ops.object.convert(target='MESH')
    bpy.ops.object.select_all(action='DESELECT')
    stash(nodes['door'],'DoorOpen','rotation_euler',(0,0,0),(math.pi/2,0,0))
    if meta['motion']['auto_open']['value']:stash(nodes['door'],'AutoDry','rotation_euler',(0,0,0),(math.radians(10),0,0))
    for key,o in [(k,nodes[k]) for k in rec['racks']]:stash(o,'Rack_'+key,'location',(0,0,0),(0,-meta['motion']['preview']['rack_travel_m'][key],0))
    scene.frame_set(1)
    def mute(on):
        for o in nodes.values():
            if o.animation_data:
                for t in o.animation_data.nla_tracks:t.mute=on
    def pose(angle=0,rack=0):
        mute(True);scene.frame_set(1);nodes['door'].rotation_euler.x=math.radians(angle)
        for key in rec['racks']:nodes[key].location.y=-meta['motion']['preview']['rack_travel_m'][key]*rack
        bpy.context.view_layer.update()
    for sku in group['skus']:
        sm=json.loads((M/sku/'metadata/contract.json').read_text('utf8'));f=sm['finish']['hex_approx'].lstrip('#');rgb=[int(f[i:i+2],16)/255 for i in [0,2,4]]
        color=(*[linear(c) for c in rgb],1);mats['finish'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=color;mats['finish'].diffuse_color=color
        mats['finish'].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.72 if sm['finish']['name']=='스테인리스' else .18
        out=M/sku/'web';out.mkdir(parents=True,exist_ok=True);nodes['body']['sku']=sku;nodes['body']['geometry_group']=group['id'];nodes['door']['preview_only']=True
        def export(kind,animated=False):
            bpy.ops.export_scene.gltf(filepath=str(out/f'{sku}-{kind}.glb'),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
        pose();export('closed');mute(False);export('interactive',True);pose(90,.55);export('open');pose()
    # Editable group source and studio comparison use the declared representative finish.
    f=meta['finish']['hex_approx'].lstrip('#');rgb=[int(f[i:i+2],16)/255 for i in [0,2,4]];color=(*[linear(c) for c in rgb],1)
    mats['finish'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=color;mats['finish'].diffuse_color=color
    source=gd/'source'/(group['id']+'.blend');bpy.ops.wm.save_as_mainfile(filepath=str(source))
    # Reopen the actual saved source and verify object hierarchy and dimensions.
    bpy.ops.wm.open_mainfile(filepath=str(source));scene=bpy.context.scene
    nodes={'body':bpy.data.objects['Body'],'door':bpy.data.objects['DoorHinge'],**{key:bpy.data.objects['Rack_'+key] for key in rec['racks']}}
    saved_bounds=bounds([o for o in scene.objects if o.type=='MESH']);assert max(abs(a-b) for a,b in zip(saved_bounds['size'],[.598,.567,.815]))<.0002,saved_bounds
    report={'group':group['id'],'skus':group['skus'],'blender_version':bpy.app.version_string,'imported_real_fusion_obj':True,'scale_applied_once':.001,'fusion_meshes':len(imported),'mesh_count':sum(o.type=='MESH' for o in scene.objects),'closed_bounds_blender_m':saved_bounds,'saved_and_reopened':True,'negative_scale_objects':[o.name for o in scene.objects if o.matrix_world.determinant()<0],'preview_motion_only':True,'export_axes':'Blender Z-up/-Y front -> glTF Y-up/+Z front','rack_nodes':list(rec['racks']),'clips': ['DoorOpen',*[('Rack_'+k) for k in rec['racks']],*(['AutoDry'] if meta['motion']['auto_open']['value'] else [])]}
    report.update(mesh_count_scope='editable Blender parts before web batching',web_stage='node tools/dishwashers/optimize_web.mjs; see docs/dishwashers/optimization-tests.json')
    dump(gd/'qa/blender.json',report)
    # Studio geometry is created after saved/exported assets, excluded from GLB and BLEND.
    scene.render.engine='CYCLES';scene.cycles.samples=16;scene.cycles.use_denoising=True;scene.render.resolution_x=900;scene.render.resolution_y=1000;scene.render.resolution_percentage=100;scene.view_settings.view_transform='AgX'
    world=bpy.data.worlds.new('Studio');world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.7,.7,.7,1);world.node_tree.nodes['Background'].inputs[1].default_value=.4;scene.world=world
    cube('StudioFloor',[-5000,-5000,-25],[5000,5000,-5],mat('floor',(.85,.84,.81),.8),bevel=0)
    for name,loc,power,size in [('Key',(-2,-3,3),420,3),('Fill',(2,-1,2),260,2),('Rim',(0,3,2.5),330,2),('FrontSoftbox',(0,-2,1.1),160,1.3)]:
        data=bpy.data.lights.new(name,'AREA');data.energy=power;data.size=size;o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=loc;aim(o,(0,0,.4))
    camera=bpy.data.objects.new('StudioCamera',bpy.data.cameras.new('StudioCamera'));scene.collection.objects.link(camera);scene.camera=camera;camera.data.type='ORTHO';camera.data.ortho_scale=1.06
    for name,pos,angle,rack in [('closed-front',(0,-3,.41),0,0),('closed-threequarter',(-1.7,-3,1.35),0,0),('closed-side',(-3,0,.41),0,0),('open-threequarter',(-1.5,-3.4,1.9),90,.55),('mid-threequarter',(-1.5,-3.4,1.6),45,0),('open-front',(0,-2.7,1.0),90,0)]:
        pose(angle,rack);camera.location=pos;aim(camera,(0,-.15 if angle else 0,.39));camera.data.ortho_scale=1.45 if angle else 1.06
        camera.data.type='PERSP' if name=='open-front' else 'ORTHO';camera.data.lens=86
        scene.cycles.samples=32 if angle else 16
        scene.render.filepath=str(gd/'qa'/(name+'.png'));bpy.ops.render.render(write_still=True)
    print('DISHWASHER_GROUP_COMPLETE',group['id'],group['skus'],flush=True)
