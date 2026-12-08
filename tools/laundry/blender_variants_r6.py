"""Reuse the existing Fusion-derived native shape; export SKU materials and reimport for QA."""
from pathlib import Path
import hashlib,json,math,os,sys
import bpy
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from blender_build import bounds,aim,linear,parent
from expansion_r6 import ROOT,MODELS,QA,SKUS,PALETTES,GROUPS,dump,digest

GROUP='LD-RD20ENER-824'
SOURCE=MODELS/'groups'/GROUP/'source'/(GROUP+'.blend')

def color(material, hexcode):
    rgb=[int(hexcode[i:i+2],16)/255 for i in [1,3,5]]
    value=(*[linear(a) for a in rgb],1)
    material.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=value
    material.diffuse_color=value

def export(skus=None):
    before=digest(SOURCE);rows=[];source_hashes={}
    saved=set()
    for sku in (skus or SKUS):
        gid=GROUPS[sku];source=globals().get('SOURCE_BY_GROUP',{}).get(gid,SOURCE)
        source_hashes[str(source)]=digest(source);bpy.ops.wm.open_mainfile(filepath=str(source))
        door=bpy.data.objects['DoorHinge'];door.rotation_euler.z=0
        c=json.loads((MODELS/sku/'metadata/contract.json').read_text(encoding='utf-8'))
        finish=bpy.data.materials['finish'];cabinet=bpy.data.materials['charcoal']
        color(finish,c['finish']['hex_approx']);color(cabinet,c['finish']['cabinet_hex_approx'])
        finish.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=PALETTES[sku]['metallic']
        finish.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=PALETTES[sku].get('roughness',.35 if sku=='RD20VNR' else .4)
        white_cabinet=sum(int(c['finish']['cabinet_hex_approx'][i:i+2],16) for i in [1,3,5])>600
        dark_front=sum(int(c['finish']['hex_approx'][i:i+2],16) for i in [1,3,5])<360
        cabinet.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.24 if white_cabinet else .08
        cabinet.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.45 if white_cabinet else .62
        if bpy.data.materials.get('Recessed warm polymer'):color(bpy.data.materials['Recessed warm polymer'],'#252b2b' if dark_front else '#b2ada1')
        if bpy.data.materials.get('Brand print grey'):color(bpy.data.materials['Brand print grey'],'#b0b1ae' if dark_front else '#454747')
        if PALETTES[sku].get('inner_door'):
            color(bpy.data.materials['Inner door graphite moulding'],PALETTES[sku]['inner_door'])
        # Multiple open cosmetic glass shells otherwise double-refract in the GLB importer.
        # This is a display shader correction, not a measured optical property of LG glass.
        glass=bpy.data.materials['Clear viewing glass approximation'].node_tree.nodes['Principled BSDF']
        glass.inputs['IOR'].default_value=1.08
        glass.inputs['Roughness'].default_value=.035
        glass.inputs['Specular IOR Level'].default_value=.28
        bpy.context.scene['glass_shader_ior_is_visual_correction']=True
        if gid!=GROUP and gid not in globals().get('SOURCE_BY_GROUP',{}):
            native=MODELS/'groups'/gid
            report=json.loads((native/'qa/fusion.json').read_text(encoding='utf-8'))
            names={p['name']:p for p in report['new_parts']}
            existing=set(bpy.data.objects)
            bpy.ops.wm.obj_import(filepath=str(native/'source'/(gid+'-mm.obj')),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True)
            added=[o for o in bpy.data.objects if o not in existing]
            bpy.ops.object.select_all(action='DESELECT')
            for o in added:
                p=names.get(o.name)
                if not p:bpy.data.objects.remove(o,do_unlink=True);continue
                o.scale*=.001;o.select_set(True);bpy.context.view_layer.objects.active=o;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.select_set(False)
                o.data.materials.clear();o.data.materials.append(bpy.data.materials[p['material']]);o['native_fusion_part']=o.name
                o['detail_evidence']='Exact-SKU manual and official photo; local position is visual estimate'
                parent(o,bpy.data.objects['Body'])
            assert all(bpy.data.objects.get(n) is not None for n in names)
            bpy.context.scene['cad_extension_source']=(native/'source'/(gid+'.f3d')).relative_to(ROOT).as_posix()
        hook=globals().get('VARIANT_DETAIL_HOOK')
        if hook:hook(sku,c)
        bpy.context.scene['sku_material_presets']=json.dumps(PALETTES)
        bpy.context.scene['reuse_source']=str(source.relative_to(ROOT))
        bpy.context.scene['physical_motion_verified']=False
        if gid not in saved:
            tag=globals().get('VARIANT_TAG')
            suffix='-'+tag+'-variants.blend' if tag else ('-variants.blend' if gid.endswith('-r6') else '-r6-variants.blend')
            dest=MODELS/'groups'/gid/'source'/(gid+suffix);bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(dest));saved.add(gid)
        web=MODELS/sku/'web';web.mkdir(parents=True,exist_ok=True)
        for kind,angle in [('interactive',0),('closed',0),('open',c['motion']['preview']['angle_deg'])]:
            bpy.context.scene.frame_set(1);door.rotation_euler.z=-math.radians(angle);bpy.context.view_layer.update()
            path=web/(sku+'-'+kind+'.glb')
            bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,export_animations=kind=='interactive',export_animation_mode='NLA_TRACKS',export_apply=True,export_extras=True)
            rows.append({'sku':sku,'state':kind,'file':path.relative_to(ROOT).as_posix(),'sha256':digest(path),'bytes':path.stat().st_size})
    assert digest(SOURCE)==before
    assert all(digest(Path(p))==sha for p,sha in source_hashes.items())
    dest=QA/'exports.json'
    old=json.loads(dest.read_text(encoding='utf-8'))['exports'] if dest.exists() else []
    old_sources=json.loads(dest.read_text(encoding='utf-8')).get('source_blend_sha256_by_path',{}) if dest.exists() else {}
    source_map={**old_sources,**{Path(p).relative_to(ROOT).as_posix():sha for p,sha in source_hashes.items()}}
    assert all(digest(ROOT/p)==sha for p,sha in source_map.items())
    rows=[r for r in old if r['sku'] not in (skus or SKUS)]+rows
    accounting=globals().get('GEOMETRY_ACCOUNTING',{'new_unique_shapes':1,'reused_existing_shapes':1,'derived_steam_geometry':'LD-RD20-Steam-824-r6'})
    dump(dest,{'source_blend_sha256':before,'source_blend_sha256_by_path':source_map,'source_unchanged':True,'shared_existing_geometry':GROUP,'used_geometry_groups':sorted(set(GROUPS.values())),**accounting,'exports':rows,'appearance_approved':False})

def render(sku,view_names=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    contract=json.loads((MODELS/sku/'metadata/contract.json').read_text(encoding='utf-8'))
    dims=contract['outer_dimensions_mm'];open_angle=contract['motion']['preview']['angle_deg']
    path=MODELS/sku/'web'/(sku+'-interactive.glb');bpy.ops.import_scene.gltf(filepath=str(path))
    reimport_hook=globals().get('REIMPORT_MATERIAL_HOOK')
    if reimport_hook:reimport_hook(sku,path)
    scene=bpy.context.scene;door=bpy.data.objects['DoorHinge'];door.animation_data_clear();door.rotation_mode='XYZ';door.rotation_euler=(0,0,0)
    bb=bounds(list(scene.objects));assert max(abs(a-b) for a,b in zip(bb['size'],[dims[k]/1000 for k in ['width','depth','height']]))<.001
    scene.world=bpy.data.worlds.new('R6 neutral studio');scene.world.use_nodes=True
    wn=scene.world.node_tree.nodes;wl=scene.world.node_tree.links;wn['Background'].inputs['Color'].default_value=(.8,.8,.8,1)
    lp=wn.new('ShaderNodeLightPath');mix=wn.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.18,.18,.18,1);mix.inputs[2].default_value=(.95,.95,.95,1)
    wl.new(lp.outputs['Is Glossy Ray'],mix.inputs[0]);wl.new(mix.outputs['Color'],wn['Background'].inputs['Strength'])
    scene.render.engine='CYCLES';scene.cycles.samples=32;scene.cycles.use_denoising=True
    scene.render.threads_mode='FIXED';scene.render.threads=globals().get('RENDER_THREADS',12)
    scene.render.resolution_x=880;scene.render.resolution_y=1000;scene.render.resolution_percentage=100
    scene.render.film_transparent=True;scene.render.image_settings.color_mode='RGBA';scene.view_settings.view_transform='AgX'
    bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO'
    for loc,power,size in [((1.6,-2.4,2.4),180,2.3),((-1.9,-1.8,1.3),140,1.5),((0,.3,2.7),70,1.4)]:
        bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object;light.data.energy=power;light.data.shape='DISK';light.data.size=size;aim(light,(0,0,.5))
    out=MODELS/sku/'qa';out.mkdir(parents=True,exist_ok=True);renders=[]
    views=[('closed-front',(0,-3.5,.80),(0,-.05,.50),1.10,0),
           ('closed-threequarter',(1.1,-3.5,.92),(0,-.05,.50),1.10,0),
           ('closed-side',(3.5,0,.73),(0,-.05,.50),1.10,0),
           ('mid-threequarter',(1.5,-3.5,1.0),(-.075,-.05,.50),1.25,open_angle/2),
           ('open-front',(-.075,-3.5,.80),(-.075,-.05,.50),1.25,open_angle),
           ('open-threequarter',(1.6,-3.5,1.0),(-.075,-.05,.50),1.25,open_angle),
           ('control-detail',(0,-3,.96),(0,-.362,.91),.43,0),
           ('drum-detail',(0,-3,.75),(0,-.10,.55),.61,open_angle)]
    views+=globals().get('EXTRA_RENDER_VIEWS',{}).get(sku,[])
    overrides=globals().get('VIEW_OVERRIDES',{});views=[overrides.get(v[0],v) for v in views]
    if view_names is not None:views=[v for v in views if v[0] in view_names]
    if os.environ.get('LAUNDRY_RENDER_DRAFT')=='1':views=[v for v in views if v[0] in ['closed-front','open-front']]
    controls_only=os.environ.get('LAUNDRY_RENDER_CONTROL_ONLY')=='1'
    if controls_only:views=[v for v in views if v[0]=='control-detail']
    for name,pos,target,scale,angle in views:
        door.rotation_euler.z=-math.radians(angle);cam.location=pos;cam.data.ortho_scale=.78 if name=='control-detail' else scale;aim(cam,target)
        scene.render.resolution_x,scene.render.resolution_y=(1200,650) if name=='control-detail' else (880,1000)
        scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
        renders.append({'file':name+'.png','sha256':digest(out/(name+'.png')),'preview_angle_deg':angle})
        print('R6_RENDER_DONE',sku,name,flush=True)
    previous=out/'glb-r6.json'
    if (controls_only or view_names is not None) and previous.exists():
        old=json.loads(previous.read_text(encoding='utf-8'));assert old['source_glb_sha256']==digest(path)
        replaced={r['file'] for r in renders};renders=[r for r in old['renders'] if r['file'] not in replaced]+renders
    dump(out/'glb-r6.json',{'sku':sku,'source_glb_sha256':digest(path),'export_reimported':True,'bounds_m':bb,
                           'native_to_glb_tolerance_mm':1,'tolerance_scope':'internal file QA, not manufacturer tolerance',
                           'renders':renders,'renderer_material_semantics':globals().get('REIMPORT_SEMANTICS'),
                           'preview_pivot_and_angle_estimated':True,'physical_collision_eligible':False})

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if not args or args[0]=='export':export(args[1:] or None)
    if not args or args[0]!='export':
        for sku in (args[1:] if args and args[0]=='render' else SKUS):render(sku)
