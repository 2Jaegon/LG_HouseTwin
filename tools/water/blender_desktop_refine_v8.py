"""Use existing BLEND files and the amended STEP-derived mesh, retaining pivots."""
import bpy,json,hashlib
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
# Match the amended native WS511SH: remove guessed raised indicator solids.
F=M/'WS511SH';bpy.ops.wm.open_mainfile(filepath=str(F/'source/WS511SH.blend'))
for o in list(bpy.context.scene.objects):
    if o.name.startswith('StatusIndicator'):bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=str(F/'source/WS511SH.blend'))
bpy.ops.export_scene.gltf(filepath=str(F/'web/WS511SH.glb'),export_format='GLB',export_yup=True,export_extras=True,export_animations=False)
F=M/'WD522MC';bpy.ops.wm.open_mainfile(filepath=str(F/'source/WD522MC.blend'));bpy.context.scene.frame_set(1)
assert bpy.data.objects.get('DeskNozzleStem')
bpy.data.objects.remove(bpy.data.objects['DeskNozzleStem'],do_unlink=True)
old=set(bpy.context.scene.objects)
bpy.ops.wm.obj_import(filepath=str(F/'source/WD522MC-mm.obj'),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True)
added=[o for o in bpy.context.scene.objects if o not in old]
bpy.context.view_layer.update()
# STEP preserves solids but renames bodies. Identify the uniquely-sized amended solid.
candidates=[o for o in added if all(abs(a-b)<.01 for a,b in zip(o.dimensions,[60,52,60]))]
assert len(candidates)==1,[(o.name,list(o.dimensions)) for o in added]
housing=candidates[0];housing.name='DeskNozzleHousing'
for o in added:
    if o!=housing:bpy.data.objects.remove(o,do_unlink=True)
housing.scale*=.001;bpy.context.view_layer.objects.active=housing;bpy.ops.object.select_all(action='DESELECT');housing.select_set(True);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
housing.parent=bpy.data.objects['DesktopOutletPivot'];housing.data.materials.clear();finish=bpy.data.materials['Finish_Preview_Beige'];housing.data.materials.append(finish)
mod=housing.modifiers.new('Photo estimated housing radius','BEVEL');mod.width=.002;mod.segments=4;housing.modifiers.new('Normals','WEIGHTED_NORMAL');housing['detail_verified']=False
rgb=[((v/255+.055)/1.055)**2.4 for v in [232,225,215]];finish.diffuse_color=(*rgb,1);finish.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*rgb,1)
img=bpy.data.images.load(str(R/'docs/water/references-v8/WD522MC-front-official.jpg'));img.pack()
mat=bpy.data.materials.new('WD522MC_OfficialFront_ControlPrint');mat.use_nodes=True;bsdf=mat.node_tree.nodes['Principled BSDF'];bsdf.inputs['Roughness'].default_value=.32
tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=img;mat.node_tree.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
bpy.context.view_layer.update()
for o in bpy.context.scene.objects:
    if o.type!='MESH' or not any(o.name.startswith(n) for n in ['DeskCanopy','DeskBlackPanel','DeskDisplay','DeskControl','DeskDispenseIcon']):continue
    o.data.materials.append(mat);idx=len(o.data.materials)-1;uv=o.data.uv_layers.new(name='OfficialFrontUV');o.data.uv_layers.active=uv;uv.active_render=True
    for poly in o.data.polygons:
        if poly.normal.y<-.9:
            poly.material_index=idx
            for li in poly.loop_indices:
                v=o.matrix_world@o.data.vertices[o.data.loops[li].vertex_index].co
                uv.data[li].uv=(.347+(v.x+.066)/.132*.306,.638+(v.z-.236)/.127*.284)
    o['control_print_source']='https://static.lge.co.kr/kr/images/water-purifiers/md10822828/gallery/medium01.jpg'
chrome=bpy.data.materials.new('WD522MC_NozzleSteel');chrome.use_nodes=True;p=chrome.node_tree.nodes['Principled BSDF'];p.inputs['Metallic'].default_value=.9;p.inputs['Base Color'].default_value=(.3,.3,.3,1)
bpy.data.objects['DeskNozzle'].data.materials.clear();bpy.data.objects['DeskNozzle'].data.materials.append(chrome)
assert housing.parent.name=='DesktopOutletPivot'
bpy.ops.wm.save_as_mainfile(filepath=str(F/'source/WD522MC.blend'))
bpy.ops.export_scene.gltf(filepath=str(F/'web/WD522MC.glb'),export_format='GLB',export_yup=True,export_extras=True,export_animations=True)
bpy.ops.wm.open_mainfile(filepath=str(F/'source/WD522MC.blend'));assert bpy.data.objects['DeskNozzleHousing'].parent.name=='DesktopOutletPivot'
(F/'qa/roundtrip-v8.json').write_text(json.dumps(dict(sku='WD522MC',existing_blend_reused=True,step_mesh_imported=True,reopened_blend=True,reimported_final_glb=False,appearance_score=None,browser_verified=False,source_pipeline='existing Fusion archive amendment -> STEP -> Fusion OBJ mm bridge -> existing Blender -> GLB'),indent=2),'utf8')
