"""Tessellate the new Fusion rear parts and inspect final merged GLBs in Blender."""
from pathlib import Path
import json
import math
import os
import sys
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rear_r7 import ROOT, MODELS, QA, digest, dump
from blender_build import bounds, aim, linear


def parts():
    rows=json.loads((QA/'native-input.json').read_text(encoding='utf8'))
    selected=os.environ.get('LAUNDRY_R7_GROUPS')
    if selected:rows=[r for r in rows if r['group'] in selected.split(',')]
    for row in rows:
        g=row['group'];source=MODELS/'groups'/g/'source/r7';stem=g+'-rear-r7'
        receipt=json.loads((QA/(g+'-fusion.json')).read_text(encoding='utf8'))
        wanted={p['name']:p for p in receipt['new_parts']}
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.system='METRIC'
        mats={}
        for name,rgb,metal,rough in [('R7Cabinet',(.10,.11,.12),.02,.62),('R7Panel',(.58,.60,.61),.55,.55),('R7Shadow',(.20,.21,.22),.15,.65)]:
            m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes['Principled BSDF']
            c=(*[linear(v) for v in rgb],1);n.inputs['Base Color'].default_value=c
            n.inputs['Metallic'].default_value=metal;n.inputs['Roughness'].default_value=rough;m.diffuse_color=c
            m['finish_is_visual_estimate_not_verified_LG_material']=True;mats[name]=m
        bpy.ops.wm.obj_import(filepath=str(source/(stem+'-mm.obj')),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True)
        for o in list(bpy.data.objects):
            if o.type!='MESH' or o.name not in wanted:
                bpy.data.objects.remove(o,do_unlink=True);continue
            o.scale*=.001;bpy.context.view_layer.objects.active=o
            bpy.ops.object.select_all(action='DESELECT');o.select_set(True)
            bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
            o.data.materials.clear();o.data.materials.append(mats[wanted[o.name]['material']])
            o['native_fusion_part']=o.name;o['mechanical_dimensions_verified']=False
            o['detail_evidence']='Model-scoped official rear diagram; non-dimensioned display contours only'
            mod=o.modifiers.new('Display edge radius estimate','BEVEL');mod.width=.0005;mod.segments=2
            o.modifiers.new('Display weighted normals','WEIGHTED_NORMAL')
        assert {o.name for o in bpy.data.objects}==set(wanted)
        bpy.ops.wm.save_as_mainfile(filepath=str(source/(stem+'-parts.blend')))
        path=source/(stem+'-parts.glb')
        bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',export_yup=True,export_animations=False,export_apply=True,export_extras=True)
        dump(QA/(g+'-blender-parts.json'),{'group':g,'source_fusion':next(f for f in receipt['files'] if f['file'].endswith('.f3d')),
             'new_parts':len(wanted),'file':path.relative_to(ROOT).as_posix(),'sha256':digest(path),
             'material_colours_and_press_depth_are_display_estimates':True})
        print('R7_BLENDER_REAR_PARTS',g,len(wanted),flush=True)


def render():
    rows=json.loads((QA/'native-input.json').read_text(encoding='utf8'))
    contracts={p.parent.parent.name:json.loads(p.read_text(encoding='utf8')) for p in MODELS.glob('*/metadata/contract.json')}
    wanted=os.environ.get('LAUNDRY_R7_SKUS')
    skus=wanted.split(',') if wanted else sorted(s for s,c in contracts.items() if c['category']!='wash_tower')
    representatives={r['skus'][0] for r in rows}
    for sku in skus:
        c=contracts[sku];g=c['geometry_group'];source=MODELS/'groups'/g/'source/r7'
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path=MODELS/sku/'web'/f'{sku}-interactive.glb'
        bpy.ops.import_scene.gltf(filepath=str(path));scene=bpy.context.scene
        door=bpy.data.objects['DoorHinge'];door.animation_data_clear();door.rotation_mode='XYZ';door.rotation_euler=(0,0,0)
        meshes=[o for o in bpy.data.objects if o.type=='MESH'];box=bounds(meshes)
        assert not bpy.data.objects.get('RearMotorCover')
        assert all(bpy.data.objects.get('R7RearPlate') for _ in [0])
        if sku in representatives:
            scene['rear_revision']='r7';scene['rear_source']=json.dumps(c['rear_appearance'],ensure_ascii=False)
            scene['editable_Fusion_STEP_source']=str(source.relative_to(ROOT))
            scene.frame_end=31
            for frame,angle in [(1,0),(31,c['motion']['preview']['angle_deg'])]:
                door.rotation_euler.z=-math.radians(angle);door.keyframe_insert(data_path='rotation_euler',frame=frame)
            action=door.animation_data.action;action.name='DoorOpen'
            track=door.animation_data.nla_tracks.new();track.name='DoorOpen'
            track.strips.new('DoorOpen',1,action);track.mute=True;door.animation_data.action=None
            scene.frame_set(1);door.rotation_euler.z=0
            bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(source/(g+'-complete-r7.blend')))
            door.animation_data_clear()
        scene.world=bpy.data.worlds.new('R7 review studio');scene.world.use_nodes=True
        scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.8,.8,.8,1)
        scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.4
        scene.render.engine='CYCLES';scene.cycles.samples=16;scene.cycles.use_denoising=True
        device='CPU'
        prefs=bpy.context.preferences.addons['cycles'].preferences
        for backend in ['OPTIX','CUDA']:
            try:
                prefs.compute_device_type=backend;prefs.get_devices()
                devices=[d for d in prefs.devices if d.type==backend]
                if devices:
                    for d in prefs.devices:d.use=d.type==backend
                    scene.cycles.device='GPU';device=backend;break
            except (TypeError,RuntimeError):
                continue
        scene.render.resolution_x=640;scene.render.resolution_y=760;scene.render.resolution_percentage=100
        scene.render.film_transparent=True;scene.render.image_settings.color_mode='RGBA';scene.view_settings.view_transform='AgX'
        bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=1.2
        for loc,power,size in [((1.7,2.4,2.4),180,2.2),((-1.6,2.4,1.5),150,1.8),((1,-2.2,1.8),150,1.8)]:
            bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=size;aim(o,(0,0,.5))
        out=QA/'models'/sku;out.mkdir(parents=True,exist_ok=True)
        views=[('rear',(0,3.5,.75),0),('rear-threequarter',(1.9,3.5,1.1),0)]
        if sku in representatives:
            views += [('closed-front',(0,-3.5,.8),0),('open-threequarter',(1.6,-3.5,1.0),c['motion']['preview']['angle_deg'])]
        view_filter=os.environ.get('LAUNDRY_R7_VIEWS')
        if view_filter:views=[v for v in views if v[0] in view_filter.split(',')]
        renders=[]
        for name,pos,angle in views:
            door.rotation_euler.z=-math.radians(angle);bpy.context.view_layer.update()
            scene.render.resolution_x=1000 if angle else 640
            current=bounds(meshes);center=Vector([(a+b)/2 for a,b in zip(current['min'],current['max'])])
            cam.location=Vector(pos)+center-Vector((0,0,.5));aim(cam,center)
            bpy.context.view_layer.update()
            inv=cam.matrix_world.inverted()
            corners=[inv@Vector((x,y,z)) for x in [current['min'][0],current['max'][0]]
                     for y in [current['min'][1],current['max'][1]] for z in [current['min'][2],current['max'][2]]]
            width=max(v.x for v in corners)-min(v.x for v in corners)
            height=max(v.y for v in corners)-min(v.y for v in corners)
            cam.data.ortho_scale=1.12*max(height,width/(scene.render.resolution_x/scene.render.resolution_y))
            world_corners=[Vector((x,y,z)) for x in [current['min'][0],current['max'][0]]
                           for y in [current['min'][1],current['max'][1]] for z in [current['min'][2],current['max'][2]]]
            # Blender's orthographic scale depends on sensor fit / image aspect.
            # Check the actual camera projection instead of assuming its axis.
            for attempt in range(4):
                projected=[world_to_camera_view(scene,cam,p) for p in world_corners]
                extent=max(max(abs(p.x-.5)*2,abs(p.y-.5)*2) for p in projected)
                if extent<=.90:break
                cam.data.ortho_scale*=extent/.88
                bpy.context.view_layer.update()
            assert all(.035<=p.x<=.965 and .035<=p.y<=.965 for p in projected),'Review framing clips the product/door'
            scene.render.filepath=str(out/(name+'.png'))
            bpy.ops.render.render(write_still=True)
            renders.append({'file':(out/(name+'.png')).relative_to(ROOT).as_posix(),'sha256':digest(out/(name+'.png')),'door_angle_display_only':angle,
                            'camera_projected_bounds_ndc':{'min':[min(p.x for p in projected),min(p.y for p in projected)],'max':[max(p.x for p in projected),max(p.y for p in projected)]},
                            'full_product_and_door_in_frame':True})
        previous=out/'blender-qa.json'
        if view_filter and previous.exists():
            old=json.loads(previous.read_text(encoding='utf8'))
            if old.get('glb_sha256')==digest(path):
                replaced={r['file'] for r in renders}
                renders=[r for r in old.get('renders',[]) if r['file'] not in replaced]+renders
        dump(out/'blender-qa.json',{'sku':sku,'reimported_final_glb':True,'glb_sha256':digest(path),
             'bounds_m':box,'rear_profile':c['rear_appearance']['profile'],'renders':renders,'render_device':device,
             'rear_dimensions_or_material_accuracy_approved':False,'physical_installation_approved':False})
        print('R7_FINAL_GLB_RENDERED',sku,len(renders),flush=True)


if __name__=='__main__':
    if '--render-r7' in sys.argv:render()
    else:parts()
