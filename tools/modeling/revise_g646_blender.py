"""Revise actual b36 BLEND in meters; preserve correct original exterior meshes.
Usage: blender -b --python tools/modeling/revise_g646_blender.py -- exterior|interior
"""
from pathlib import Path
import bpy, math, json, sys
from mathutils import Vector

REPO=Path(__file__).resolve().parents[2]
MODEL=REPO/'models/lg/refrigerators/G646GBB341.AKOR'
MODE=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'exterior'
SOURCE=MODEL/'source/v2/G646GBB341-v2.blend'
def dump(path,data): path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf-8')
def material(name,color,rough=.35,metal=0,transmission=0):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes=True; n=m.node_tree.nodes.get('Principled BSDF')
    n.inputs['Base Color'].default_value=(*color,1)
    n.inputs['Roughness'].default_value=rough; n.inputs['Metallic'].default_value=metal
    n.inputs['Transmission Weight'].default_value=transmission
    n.inputs['IOR'].default_value=1.47
    m.diffuse_color=(*color,1)
    return m
def box(name,lo,hi,mat=None,parent=None,bevel=.7):
    a=Vector(lo)*.001; b=Vector(hi)*.001
    bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)*.5)
    o=bpy.context.object; o.name=name; o.dimensions=b-a
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if mat: o.data.materials.append(mat)
    if bevel:
        mod=o.modifiers.new('Manufactured edge estimate','BEVEL'); mod.width=bevel*.001; mod.segments=3
        mod=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    if parent:
        world=o.matrix_world.copy(); o.parent=parent; o.matrix_world=world
    o['part_id']=name
    return o
def cut(o,lo,hi):
    tool=box('TEMP_CUT',lo,hi,bevel=0)
    bpy.context.view_layer.objects.active=o
    mod=o.modifiers.new('Reference aperture','BOOLEAN'); mod.operation='DIFFERENCE'; mod.solver='EXACT'; mod.object=tool
    bpy.ops.object.modifier_apply(modifier=mod.name); bpy.data.objects.remove(tool,do_unlink=True)
def zmap(o,old0,old1,new0,new1):
    for v in o.data.vertices: v.co.z=(new0+(v.co.z*1000-old0)*(new1-new0)/(old1-old0))*.001
def save_export():
    bpy.context.scene.unit_settings.system='METRIC'; bpy.context.scene.unit_settings.scale_length=1
    bpy.context.scene.render.engine='CYCLES'
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE))
    bpy.ops.export_scene.gltf(filepath=str(MODEL/'web/G646GBB341-closed.glb'),export_format='GLB',export_extras=True,export_animations=False,export_cameras=False,export_lights=False)

if MODE=='exterior':
    bpy.ops.wm.open_mainfile(filepath=str(MODEL/'source/baseline/G646-KnockOn.blend'))
    for o in list(bpy.data.objects):
        if o.type!='MESH': bpy.data.objects.remove(o,do_unlink=True)
        elif o.name.startswith('Lower'): zmap(o,27,860,27,813)
        elif o.name.startswith('Upper'): zmap(o,902,1860,860,1860)
        elif o.name=='HandlePocket0': zmap(o,860,902,813,860)
        elif o.name=='HandleLowerLip0': o.location.z-=.047
        elif o.name.startswith('Hinge'): o.location.z-=.042
    bpy.data.objects.remove(bpy.data.objects['KnockOnWindowOff_Estimated'],do_unlink=True)
    for n in ['Upper1Frame','Upper1Panel']: cut(bpy.data.objects[n],[84,-370,989],[376,-270,1732])
    mats={
      'door_finish':material('door_finish',(.72,.704,.666),.27),
      'case_finish':material('case_finish',(.025,.027,.03),.40,.2),
      'knock_frame':material('knock_frame',(.008,.009,.011),.17,.15),
      'door_edge':material('door_edge',(.014,.016,.018),.3,.15),
      'knock_glass':material('knock_glass',(.16,.20,.23),.11,.0,.8)}
    box('knockon_glass',[84,-354.5,989],[376,-351.5,1732],mats['knock_glass'],bevel=.6)
    for o in bpy.data.objects:
        if o.type=='MESH': o['part_id']=o.name; o['lineage']='b36 retained/revised' if o.name!='knockon_glass' else 'v2 reconstructed transparent aperture'
    save_export()
    dump(MODEL/'qa/exterior-revision.json',{'status':'WIP: exterior revised; interior not built','retained':['body outer envelope','feet','rear handles','door panel source meshes','hinge trim source meshes'],'revised':['photo-estimated split lower top813/upper bottom860 mm','window x84..376 z989..1732 mm with true aperture','beige/dark/glass material separation'],'nominal_mm':[914,1860,709],'scores':None})
    print('EXTERIOR_REVISION_SAVED')
elif MODE=='interior':
    raise RuntimeError('Interior stage supplied separately after exterior checkpoint')
