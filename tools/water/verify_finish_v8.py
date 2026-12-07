"""Repair active UV selection, reopen and render the final GLB (not source scene)."""
import bpy,json,hashlib,os
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2]
for sku,node,uvname in [('WS511SH','UpperControls','OfficialFrontUV'),('WU523ACB','HeadArm','OfficialTopUV'),('WD522MC','DeskCanopy','OfficialFrontUV')]:
    if os.environ.get('WATER_QA_SKUS') and sku not in os.environ['WATER_QA_SKUS'].split(','):continue
    F=R/'models/lg/water-purifiers'/sku
    bpy.ops.wm.open_mainfile(filepath=str(F/'source'/(sku+'.blend')))
    obj=bpy.data.objects[node];uv=obj.data.uv_layers[uvname];obj.data.uv_layers.active=uv;uv.active_render=True
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(F/'source'/(sku+'.blend')))
    bpy.ops.export_scene.gltf(filepath=str(F/'web'/(sku+'.glb')),export_format='GLB',export_yup=True,export_extras=True,export_animations=sku.startswith('WU'))
    bpy.ops.wm.open_mainfile(filepath=str(F/'source'/(sku+'.blend')))
    assert bpy.data.objects[node].data.uv_layers[uvname].active_render
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.gltf(filepath=str(F/'web'/(sku+'.glb')))
    scene=bpy.context.scene;scene.frame_set(1);bpy.context.view_layer.update()
    meshes=[o for o in scene.objects if o.type=='MESH'];coords=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
    sizes=[(max(v[i] for v in coords)-min(v[i] for v in coords))*1000 for i in range(3)]
    out=F/'qa/v8-final-glb';out.mkdir(exist_ok=True)
    scene.render.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True
    scene.render.resolution_x=800;scene.render.resolution_y=800;scene.render.resolution_percentage=100;scene.render.film_transparent=True
    scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.7,.7,.7,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.5
    bpy.ops.object.light_add(type='AREA',location=(1,-3,3));bpy.context.object.data.energy=300;bpy.context.object.data.size=3
    bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO'
    if sku.startswith('WU'):
        for obj in bpy.data.objects['LowerAssembly'].children_recursive:obj.hide_render=True
    if sku=='WD522MC':
        assert bpy.data.objects['DeskNozzleHousing'].parent.name=='DesktopOutletPivot'
    target=Vector((0,0,.579)) if sku.startswith('WS') else Vector((0,0,.1815)) if sku.startswith('WD') else Vector((0,-.06,.14));cam.data.ortho_scale=1.4 if sku.startswith('WS') else .56 if sku.startswith('WD') else .4
    views=[('front',(0,-3,target.z)),('side',(3,0,target.z)),('threequarter',(2,-3,target.z+1))]
    if sku.startswith('WU'):views += [('top',(0,-.06,3))]
    for name,pos in views:
        cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
    if sku=='WD522MC':
        bpy.data.objects['DesktopOutletPivot'].location.z-=.06;cam.location=(0,-3,target.z);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(out/'outlet-lowered-60mm.png');bpy.ops.render.render(write_still=True)
    qa=json.loads((F/'qa/roundtrip-v8.json').read_text('utf8'));qa.update(active_control_uv_verified=True,reimported_final_glb=True,mesh_count=len(meshes),bounds_xyz_mm=sizes,glb_sha256=hashlib.sha256((F/'web'/(sku+'.glb')).read_bytes()).hexdigest())
    (F/'qa/roundtrip-v8.json').write_text(json.dumps(qa,indent=2),'utf8')
