"""Import actual Fusion OBJ, assign materials, separate door, export and reimport QA."""
from pathlib import Path
import bpy,json,math,sys,os
from mathutils import Vector,Matrix
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry'
sys.path.insert(0,str(Path(__file__).resolve().parent))
from appearance_parts import add_details
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf8')
def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def mat(name,rgb,rough=.4,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes['Principled BSDF'];c=(*[linear(v) for v in rgb],1);n.inputs['Base Color'].default_value=c;n.inputs['Metallic'].default_value=metal;n.inputs['Roughness'].default_value=rough;m.diffuse_color=c;return m
def parent(o,p):
    bpy.context.view_layer.update();world=o.matrix_world.copy();o.parent=p;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=p.matrix_world.inverted()@world
def empty(name,loc):o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.location=loc;return o
def bounds(objects):
    bpy.context.view_layer.update();vs=[o.matrix_world@Vector(v) for o in objects if o.type=='MESH' for v in o.bound_box];lo=[min(v[i] for v in vs) for i in range(3)];hi=[max(v[i] for v in vs) for i in range(3)];return {'min':lo,'max':hi,'size':[b-a for a,b in zip(lo,hi)]}
def aim(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def text(name,value,size,pos,material,par):
    c=bpy.data.curves.new(name,'FONT');c.body=value;c.size=size;c.align_x='CENTER';c.align_y='CENTER';c.resolution_u=3
    font=Path('C:/Windows/Fonts/malgun.ttf')
    if font.exists():c.font=bpy.data.fonts.load(str(font))
    o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);o.location=pos;o.rotation_euler.x=math.pi/2;o.data.materials.append(material);parent(o,par);return o
def texture(m):
    size=128;im=bpy.data.images.new('Drum perforation visual texture',width=size,height=size);pixels=[]
    for y in range(size):
        for x in range(size):
            dx=(x+4*(y//16%2))%16-8;dy=y%16-8;v=.15 if dx*dx+dy*dy<7 else .62;pixels.extend([v,v,v,1])
    im.pixels=pixels;im.pack();n=m.node_tree.nodes.new('ShaderNodeTexImage');n.image=im;m.node_tree.links.new(n.outputs['Color'],m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    return im
def build(gid,skus,control_profile=None,render_qa=True,import_criterion_mm=None,details_builder=None):
    folder=M/'groups'/gid;report=json.loads((folder/'qa/fusion.json').read_text('utf8'));first_contract=json.loads((M/skus[0]/'metadata/contract.json').read_text('utf8'));D=first_contract['outer_dimensions_mm']['depth'];washer=first_contract['category']=='washer';maxangle=first_contract['motion']['preview']['angle_deg'];preview_pivot=first_contract['motion']['preview']['pivot_m'];z=preview_pivot[1]
    bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.render.fps=30;scene.frame_end=31
    mats={k:mat(k,*v) for k,v in {'finish':((.88,.86,.80),.32,.12),'charcoal':((.11,.12,.12),.4,.25),'black':((.025,.028,.03),.22,.1),'rubber':((.26,.27,.27),.64,0),'steel':((.63,.66,.68),.22,.88),'grey':((.25,.27,.28),.43,.2),'glass':((.15,.19,.21),.12,.05),'label':((.56,.56,.53),.6,0)}.items()}
    n=mats['glass'].node_tree.nodes['Principled BSDF'];n.inputs['Transmission Weight'].default_value=.7;n.inputs['IOR'].default_value=1.48;n.inputs['Alpha'].default_value=.48;mats['glass'].surface_render_method='DITHERED'
    mats['glass_clear']=mat('Moulded clear inner door visual estimate',(.64,.69,.71),.18,.02);clear=mats['glass_clear'].node_tree.nodes['Principled BSDF'];clear.inputs['Transmission Weight'].default_value=.8;clear.inputs['Alpha'].default_value=.45;clear.inputs['IOR'].default_value=1.48;mats['glass_clear'].surface_render_method='DITHERED'
    mats['charcoal'].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.02
    mats['charcoal'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.62
    mats['charcoal'].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.08
    mats['charcoal'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*[linear(v) for v in (.035,.040,.042)],1)
    mats['finish'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.40
    mats['finish'].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.03
    mats['finish'].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.25
    mats['recess']=mat('Recessed warm polymer',(.52,.51,.47),.42,0)
    mats['filter']=mat('Ivory lint filter',(.73,.75,.73),.45,0)
    perforated=mat('Perforated drum (photo estimate)',(.65,.68,.70),.3,.72);texture(perforated)
    bpy.ops.wm.obj_import(filepath=str(folder/'source'/(gid+'-mm.obj')),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True)
    imported=[o for o in scene.objects if o.type=='MESH'];body=empty('Body',(0,0,0));door=empty('DoorHinge',(preview_pivot[0],-preview_pivot[2],z));new={p['name']:p for p in report['new_parts']}
    for o in imported:
        o.scale*=.001;bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.select_set(False)
        name=o.name;p=new.get(name,{});key=p.get('material')
        if not key:
            key='finish' if name in ['detergent_drawer','service_hatch'] else 'black' if any(v in name for v in ['display','dial','Mark','handle','Foot']) else 'charcoal'
        o.data.materials.clear();o.data.materials.append(mats[key]);o['native_fusion_part']=name;o['detail_evidence']='official envelope; photo estimated detail'
        if name in ['DrumWall','DrumBack']:
            o.data.materials.clear();o.data.materials.append(perforated)
            uv=o.data.uv_layers.new(name='PerforationUV') if not o.data.uv_layers else o.data.uv_layers.active
            for loop in o.data.loops:
                co=o.matrix_world@o.data.vertices[loop.vertex_index].co
                if name=='DrumWall':u=(math.atan2(co.z-z,co.x)/math.tau+.5)*24;v=(co.y+D/2000-.05)*12
                else:u=co.x*20;v=(co.z-z)*20
                uv.data[loop.index].uv=(u,v)
        if not name.startswith('DoorGlass'):
            mod=o.modifiers.new('Photo edge radius estimate','BEVEL');mod.width=.001 if name not in ['FrontPanelWithAperture','DoorOuterRim'] else .002;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
        parent(o,door if p.get('parent')=='DoorHinge' else body)
    expected=[first_contract['outer_dimensions_mm'][k]/1000 for k in ['width','depth','height']];actual=bounds(imported);import_tolerance=import_criterion_mm/1000 if import_criterion_mm is not None else .001 if skus[0] in ['FG24EN','RG20GN'] else .0001;assert max(abs(a-b) for a,b in zip(expected,actual['size']))<import_tolerance,(expected,actual)
    preserved_white_rim=None
    if control_profile=='traditional_white_door':
        native_rim=bpy.data.objects['DoorOuterRim'];preserved_white_rim=native_rim.copy();preserved_white_rim.data=native_rim.data.copy();preserved_white_rim.name='WhiteDoorOuterRimNative';bpy.context.collection.objects.link(preserved_white_rim)
    detail_profile=(details_builder or add_details)(body,door,D,washer,mats)
    if control_profile and control_profile.startswith('traditional'):
        from traditional_appearance import traditional_controls
        traditional_controls(body,door,D,mats,white_door=control_profile=='traditional_white_door',preserved_white_rim=preserved_white_rim);detail_profile['control_profile']=control_profile
    if control_profile=='plain_dial' or skus[0] in ['FG24EN','RG20GN']:
        from commerce_appearance import plain_controls
        plain_controls(body,D,washer,mats);detail_profile['control_profile']='FG/RG plain dial; independently photo-derived'
    dump(folder/'qa/appearance-r2-profile.json',detail_profile)
    for frame,angle in [(1,0),(31,maxangle)]:door.rotation_euler.z=math.radians(-angle);door.keyframe_insert(data_path='rotation_euler',frame=frame)
    action=door.animation_data.action;action.name='DoorOpen';track=door.animation_data.nla_tracks.new();track.name='DoorOpen';track.strips.new('DoorOpen',1,action);track.mute=True;door.animation_data.action=None;door.rotation_euler.z=0
    scene.frame_set(1);bpy.context.view_layer.update()
    for sku in skus:
        contract=json.loads((M/sku/'metadata/contract.json').read_text('utf8'));rgb=tuple(int(contract['finish']['hex_approx'][i:i+2],16)/255 for i in [1,3,5]);mats['finish'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*[linear(v) for v in rgb],1)
        for key,color in [('recess',(.055,.075,.067) if sku in ['FX25GAR','RG20GN'] else (.70,.68,.63)),('brand_photo',(.68,.69,.69) if sku in ['FX25GAR','RG20GN'] else (.27,.28,.28))]:mats[key].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*[linear(v) for v in color],1)
        for kind,angle in [('interactive',0),('closed',0),('open',contract['motion']['preview']['angle_deg'])]:
            door.rotation_euler.z=-math.radians(angle);scene.frame_set(1);bpy.context.view_layer.update();dest=M/sku/'web';dest.mkdir(parents=True,exist_ok=True)
            bpy.ops.export_scene.gltf(filepath=str(dest/f'{sku}-{kind}.glb'),export_format='GLB',export_yup=True,export_animations=kind=='interactive',export_animation_mode='NLA_TRACKS',export_apply=True,export_extras=True)
        door.rotation_euler.z=0
        if sku==skus[0]:bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(folder/'source'/(gid+'.blend')))
    if not render_qa:
        print('FUSION_TO_BLEND_SOURCE_BUILT',gid,skus,flush=True);return
    # Every comparison render below comes from reimporting the exported GLB.
    for sku in skus:
        bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;bpy.ops.import_scene.gltf(filepath=str(M/sku/'web'/f'{sku}-interactive.glb'));meshes=[o for o in scene.objects if o.type=='MESH'];door=bpy.data.objects.get('DoorHinge');assert door;door.animation_data_clear();door.rotation_mode='XYZ';door.rotation_euler=(0,0,0);bb=bounds(meshes)
        assert max(abs(a-b) for a,b in zip(bb['size'],[.7,D*.001,.99]))<.001,bb
        door=bpy.data.objects.get('DoorHinge');assert door;door.animation_data_clear();door.rotation_mode='XYZ';qa=M/sku/'qa';qa.mkdir(parents=True,exist_ok=True)
        scene.world=bpy.data.worlds.new('QA studio');scene.world.use_nodes=True;wn=scene.world.node_tree.nodes;wl=scene.world.node_tree.links;wn['Background'].inputs['Color'].default_value=(.8,.8,.8,1);lp=wn.new('ShaderNodeLightPath');mix=wn.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.18,.18,.18,1);mix.inputs[2].default_value=(.95,.95,.95,1);wl.new(lp.outputs['Is Glossy Ray'],mix.inputs[0]);wl.new(mix.outputs['Color'],wn['Background'].inputs['Strength'])
        scene.render.engine='CYCLES';scene.cycles.samples=32 if os.environ.get('LAUNDRY_RENDER_DRAFT')=='1' else 64;scene.cycles.use_denoising=True;scene.render.resolution_x=880;scene.render.resolution_y=1000;scene.render.resolution_percentage=100;scene.render.film_transparent=True;scene.render.image_settings.color_mode='RGBA';scene.view_settings.view_transform='AgX'
        bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=1.15
        for loc,power,size in [((1.6,-2.4,2.4),180,2.3),((-1.9,-1.8,1.3),140,1.5),((0,.3,2.7),70,1.4)]:
            bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object;light.data.energy=power;light.data.shape='DISK';light.data.size=size;aim(light,(0,0,.5))
        results=[]
        views=[('closed-front',(0,-3.5,.80),0),('closed-threequarter',(1.10,-3.5,.92),0),('closed-side',(3.5,0,.73),0),('mid-threequarter',(1.5,-3.5,1.0),55 if maxangle==115 else maxangle/2),('open-front',(-.075,-3.5,.80),maxangle),('open-threequarter',(1.6,-3.5,1.0),maxangle)]
        if os.environ.get('LAUNDRY_RENDER_DRAFT')=='1':views=[v for v in views if v[0] in ['closed-front','open-front']]
        for name,pos,angle in views:
            door.rotation_euler.z=-math.radians(angle);cam.location=pos;cam.data.ortho_scale=1.50 if maxangle>130 and angle else 1.25 if angle else 1.10;aim(cam,(-.18 if maxangle>130 and angle else -.075 if angle else 0,-.05,.50));scene.render.filepath=str(qa/(name+'.png'));bpy.ops.render.render(write_still=True);results.append({'file':name+'.png','preview_angle':angle})
        if os.environ.get('LAUNDRY_RENDER_DRAFT')!='1':
            detail_views=[('control-detail',Vector((0,-3,.96)),Vector((0,-D/2000+.05,.91)),.43,0,(1200,650)),('drum-detail',Vector((0,-3,.75)),Vector((0,-.10,.55)),.61,115 if washer else 120,(1000,1000))]
            for name,pos,target,scale,angle,size in detail_views:
                door.rotation_euler.z=-math.radians(angle);bpy.context.view_layer.update();cam.location=pos;cam.data.ortho_scale=scale;aim(cam,target);scene.render.resolution_x,scene.render.resolution_y=size;scene.render.filepath=str(qa/(name+'.png'));bpy.ops.render.render(write_still=True);results.append({'file':name+'.png','preview_angle':angle,'detail':True})
            door.rotation_euler.z=-math.radians(115 if washer else 120);bpy.context.view_layer.update();normal=door.matrix_world.to_3x3()@Vector((0,1,0))
            for name,local,scale in [('door-inner-detail',(0,-D/2000+.05,.55),.67),('latch-detail',(.268,-D/2000+.06,.55),.12)]:
                local_pivot=Vector((-.282,-D/2000+.030,.55));target=door.matrix_world@(Vector(local)-local_pivot)
                cam.location=target+normal*.9+Vector((0,0,.06 if scale>.2 else .025));cam.data.ortho_scale=scale;aim(cam,target);scene.render.resolution_x=900;scene.render.resolution_y=1000;scene.render.filepath=str(qa/(name+'.png'));bpy.ops.render.render(write_still=True);results.append({'file':name+'.png','preview_angle':115 if washer else 120,'detail':True})
        dump(qa/'glb.json',{'sku':sku,'appearance_revision':'r2','reimported_export':True,'bounds_m':bb,'door_node':True,'texture_embedded':True,'renders':results,'physical_sweep_verified':False,'native_to_glb_tolerance_mm':1,'tolerance_scope':'pipeline QA only, not LG manufacturing tolerance','studio':{'transparent_background':True,'comparison_composited_on_white':True,'world_diffuse':.18,'world_glossy':.95,'exposure':scene.view_settings.exposure},'appearance_profile':detail_profile})
    print('COMPLETED',gid,skus,flush=True)
if __name__=='__main__':
    build('LW-FX25',['FX25GAR','FX25EAR'])
    build('LD-RD20ENER-824',['RD20ENER'])
