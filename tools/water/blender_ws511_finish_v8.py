"""Preserve the imported CAD meshes; map observed control printing as a surface finish."""
import bpy,json,hashlib
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WS511SH'
bpy.ops.wm.open_mainfile(filepath=str(F/'source/WS511SH.blend'))
image=bpy.data.images.load(str(R/'docs/water/references-v8/WS511SH-front-official.jpg'),check_existing=True);image.pack()
mat=bpy.data.materials.new('WS511SH_OfficialFront_ControlPrint');mat.use_nodes=True
bsdf=mat.node_tree.nodes.get('Principled BSDF');bsdf.inputs['Roughness'].default_value=.45
tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=image;mat.node_tree.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
o=bpy.data.objects['UpperControls'];o.data.materials.append(mat);index=len(o.data.materials)-1
uv=o.data.uv_layers.new(name='OfficialFrontUV')
o.data.uv_layers.active=uv;uv.active_render=True
for polygon in o.data.polygons:
    if polygon.normal.y < -.9:
        polygon.material_index=index
        for li in polygon.loop_indices:
            v=o.matrix_world@o.data.vertices[o.data.loops[li].vertex_index].co
            uv.data[li].uv=(.403+(v.x+.13)/.26*.194, .825+(v.z-1.027)/.131*.095)
o['control_print_source']='https://static.lge.co.kr/kr/images/water-purifiers/md10646834/gallery/medium01.jpg'
o['control_print_scope']='photo mapped front print; not calibrated color or verified control geometry'
finish=bpy.data.materials.get('SKU_WS511SH')
for obj in bpy.context.scene.objects:
    if obj.name.startswith('StatusIndicator'):
        obj.data.materials.clear();obj.data.materials.append(finish)
    # Fusion duplicates carry a colon suffix; resolve their recipe role explicitly.
    if obj.name.startswith('Outlet'):
        obj.data.materials.clear();obj.data.materials.append(bpy.data.materials['Nozzle_Metal'])
bpy.ops.wm.save_as_mainfile(filepath=str(F/'source/WS511SH.blend'))
bpy.ops.export_scene.gltf(filepath=str(F/'web/WS511SH.glb'),export_format='GLB',export_yup=True,export_extras=True,export_animations=False)
# Reopen BLEND and then separately reimport the actual delivery GLB.
bpy.ops.wm.open_mainfile(filepath=str(F/'source/WS511SH.blend'))
assert any(im.packed_file for im in bpy.data.images if im.name.startswith('WS511SH-front'))
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=str(F/'web/WS511SH.glb'))
scene=bpy.context.scene;meshes=[o for o in scene.objects if o.type=='MESH'];bpy.context.view_layer.update()
coords=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
lo=Vector([min(v[i] for v in coords) for i in range(3)]);hi=Vector([max(v[i] for v in coords) for i in range(3)]);size=[v*1000 for v in hi-lo]
assert all(abs(a-b)<.2 for a,b in zip(size,[260,467,1158])),size
assert len([o for o in meshes if o.name.startswith('RecessFlute')])==39
assert all(n in bpy.data.objects for n in ['FixedAssembly','DesktopOutletPivot','WaterHeadPivot'])
out=F/'qa/v8-final-glb';out.mkdir(exist_ok=True)
scene.render.engine='CYCLES';scene.cycles.samples=16;scene.cycles.use_denoising=True
scene.render.resolution_x=800;scene.render.resolution_y=800;scene.render.resolution_percentage=100
scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.8,.8,.8,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8
scene.render.film_transparent=True
bpy.ops.object.light_add(type='AREA',location=(1,-3,3));bpy.context.object.data.energy=400;bpy.context.object.data.size=3
bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=1.4;target=(lo+hi)/2
for name,pos in [('front',(0,-3,target.z)),('side',(3,0,target.z)),('threequarter',(2,-3,target.z+1))]:
    cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
result=dict(sku='WS511SH',bounds_xyz_mm=size,glb_sha256=hashlib.sha256((F/'web/WS511SH.glb').read_bytes()).hexdigest(),reopened_blend=True,reimported_final_glb=True,embedded_control_texture=True,mesh_count=len(meshes),visual_score=None,browser_verified=False,estimated_details=['lever dimensions','flute pitch','material reflectance'])
(F/'qa/roundtrip-v8.json').write_text(json.dumps(result,indent=2),'utf8');print(json.dumps(result))
