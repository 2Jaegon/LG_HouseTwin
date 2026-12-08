"""Reuse reviewed oven edit parts, import new Fusion drawer solids in mm once.
Final detail dimensions and 200 mm drawer motion are visual previews only.
"""
from pathlib import Path
import bpy,json,math,sys,runpy,hashlib
from mathutils import Vector,Matrix
R=Path(__file__).resolve().parents[2];M=R/'models/lg/ovens';D=R/'docs/ovens-b2b'
H=runpy.run_path(str(R/'tools/ovens/refine_appearance_v2.py'),run_name='b2b_detail_helpers')
cube,cyl,path,material,aim=[H[k] for k in ['cube','cyl','path','material','aim']]
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def empty(n):
 o=bpy.data.objects.new(n,None);bpy.context.scene.collection.objects.link(o);return o
def bounds(obs):
 bpy.context.view_layer.update();vs=[o.matrix_world@Vector(v) for o in obs for v in o.bound_box];lo=[min(p[i] for p in vs) for i in range(3)];hi=[max(p[i] for p in vs) for i in range(3)];return {'min':lo,'max':hi,'size':[b-a for a,b in zip(lo,hi)]}
def action(o,name,field,closed,opened):
 if o.animation_data:o.animation_data_clear()
 for a in list(bpy.data.actions):
  if a.name.startswith(name):bpy.data.actions.remove(a)
 for f,v in [(1,closed),(31,opened)]:setattr(o,field,v);o.keyframe_insert(data_path=field,frame=f)
 a=o.animation_data.action;a.name=name
 for layer in a.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for fc in bag.fcurves:
     for k in fc.keyframe_points:k.interpolation='LINEAR'
 bpy.context.scene.frame_set(1)

for g in json.loads((D/'groups.json').read_text('utf8')):
 sku=g['representative'];folder=M/sku;m=json.loads((folder/'metadata/contract.json').read_text('utf8'));recipe=json.loads((M/'groups'/g['id']/'recipe.json').read_text('utf8'));base=recipe['base_sku'];old=M/base/'source'/(base+'.blend');src=folder/'source'/(sku+'.blend')
 bpy.ops.wm.open_mainfile(filepath=str(old),load_ui=False);sc=bpy.context.scene;sc.frame_set(1)
 for o in list(sc.objects):
  if o.type in ['LIGHT','CAMERA']:bpy.data.objects.remove(o,do_unlink=True)
  elif o.name.startswith('V2_Fixed_lower_fascia'):bpy.data.objects.remove(o,do_unlink=True)
 for o in list(sc.objects):
  if o.parent is None:o.location+=Vector((0,-.053,.137))
 door=bpy.data.objects['OvenDoorHinge'];door.rotation_euler=(0,0,0)
 # Swap the upper photo to this exact D SKU; packed base source stays unchanged.
 photo=bpy.data.materials.get('Official_photo_markings')
 assert photo and photo.use_nodes
 tex=next(n for n in photo.node_tree.nodes if n.type=='TEX_IMAGE');tex.image=bpy.data.images.load(str(folder/'source/upper-front.jpg'),check_existing=False);tex.image.pack()
 # The combination photo shows a continuous moving front down to the warmer
 # seam. Remove the solo reconstruction's45 mm fixed strip and extend the
 # lower moving frame, preserving official mechanism fields as unknown.
 bpy.context.view_layer.update()
 for o in door.children:
  if o.type=='MESH' and o.name.startswith(('Door_','SKU_Door')):
   inv=o.matrix_world.inverted()
   for v in o.data.vertices:
    q=o.matrix_world@v.co
    if q.z<=.1821:q.z=.137;v.co=inv@q
   if o.name.startswith('SKU_Door'):
    for i,uv in enumerate(o.data.uv_layers.active.data):uv.uv.y=((o.matrix_world@o.data.vertices[o.data.loops[i].vertex_index].co).z-.137)/.459
  if o.name.startswith(('V2_Handle_grip','V2_Handle_standoff')):o.location.z-=.014
 for o in sc.objects:
  if o.name.startswith('V2_Fascia_control'):o.location.z-=.0073
 bpy.context.view_layer.update()
 worlds={o:o.matrix_world.copy() for o in door.children};door.location.z=.153;bpy.context.view_layer.update()
 for o,world in worlds.items():o.matrix_world=world
 housing=empty('WarmerHousing');drawer=empty('WarmerDrawer');steel=material('Warmer_brushed_steel',(.64,.66,.68),.3,.88);dark=material('Warmer_dark_seam',(.018,.021,.024),.48,.15);finish=bpy.data.materials['finish']
 materials={'shell':material('Warmer_zinc_case',(.46,.48,.5),.5,.65),'finish':finish,'steel':steel}
 # Only newly added drawer solids are imported. The upper model is already in m.
 bpy.ops.object.select_all(action='DESELECT');existing=set(sc.objects)
 bpy.ops.wm.obj_import(filepath=str(M/'groups'/g['id']/'source'/(g['id']+'-mm.obj')),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True)
 specs={p['name']:p for p in recipe['parts'] if p['parent'].startswith('Warmer')};imported=[]
 for o in set(sc.objects)-existing:
  name=o.name.split('.')[0]
  if name not in specs:bpy.data.objects.remove(o,do_unlink=True);continue
  p=specs[name];o.name=name;o.scale=(.001,)*3;bpy.context.view_layer.objects.active=o;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
  o.data.materials.clear();o.data.materials.append(materials[p['material']]);o.parent=drawer if p['parent']=='WarmerDrawer' else housing;o.matrix_parent_inverse=Matrix.Identity(4)
  mod=o.modifiers.new('Reconstructed folded edge','BEVEL');mod.width=.00065;mod.segments=3;o.modifiers.new('Sheet normals','WEIGHTED_NORMAL');imported.append(o)
 assert len(imported)==len(specs),(len(imported),len(specs))
 # Independent rack, rolled pan edges, telescopic rail segments and fixing holes.
 for x in [-244,244]:path('Warmer_rack_side',[(x,-245,28),(x,155,28)],1.5,steel,drawer)
 for y in range(-240,156,17):path('Warmer_rack_bar',[(-244,y,28),(244,y,28)],1.1,steel,drawer)
 for x in [-246,246]:
  for y in [-225,140]:cube('Warmer_rack_foot',[x-2,y-2,17],[x+2,y+2,29],steel,drawer,1)
 for x in [-270,270]:
  cube('Warmer_moving_runner',[x-2,-245,39],[x+2,178,49],steel,drawer,.6)
  for y in [-205,150]:cyl('Warmer_runner_fastener',2.3,1.2,(x,y,45),dark,drawer,(0,math.pi/2,0),16)
 cube('Warmer_vent_grille',[-296,-287,133],[296,-277,137],finish,housing,.6)
 for x in range(-260,261,14):cube('Warmer_vent_slot',[x,-287.6,134],[x+8,-286,136],dark,housing,.3)
 # Photo source for lower exact-SKU front (upper seam belongs to fixed housing).
 ma=bpy.data.materials.new('Warmer_exact_SKU_photo');ma.use_nodes=True;nodes=ma.node_tree.nodes;nodes.clear();out=nodes.new('ShaderNodeOutputMaterial');em=nodes.new('ShaderNodeEmission');tx=nodes.new('ShaderNodeTexImage');tx.image=bpy.data.images.load(str(folder/'source/warmer-front.jpg'));tx.image.pack();ma.node_tree.links.new(tx.outputs['Color'],em.inputs['Color']);ma.node_tree.links.new(em.outputs[0],out.inputs[0])
 mesh=bpy.data.meshes.new('Warmer_front_markings');mesh.from_pydata([(-.297,-.2877,0),(.297,-.2877,0),(.297,-.2877,.1328),(-.297,-.2877,.1328)],[],[(0,1,2,3)]);mesh.uv_layers.new()
 for loop,uv in zip(mesh.uv_layers[0].data,[(0,0),(1,0),(1,1),(0,1)]):loop.uv=uv
 face=bpy.data.objects.new('Warmer_front_markings',mesh);sc.collection.objects.link(face);face.parent=drawer;face.data.materials.append(ma)
 # Handle forms differ: dark thin bar / broad bowed stainless grip.
 if '385' in sku:
  cube('Warmer_grip',[-218,-317,104],[218,-301,120],material('Warmer_black_handle',(.035,.037,.039),.28,.35),drawer,4)
  for x in [-209,209]:cube('Warmer_grip_mount',[x-6,-304,103],[x+6,-287,119],dark,drawer,2)
 else:
  # Curved ribbon grip with a smooth front bow; editable segments in native source.
  verts=[]
  for x in range(-240,241,12):
   y=-303-12*(1-(x/240)**2)
   verts.extend([(x*.001,y*.001,.092),(x*.001,(y-7)*.001,.112)])
  faces=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(len(verts)//2-1)];me=bpy.data.meshes.new('Bowed_warmer_handle');me.from_pydata(verts,[],faces);o=bpy.data.objects.new('Bowed_warmer_handle',me);sc.collection.objects.link(o);o.parent=drawer;o.data.materials.append(steel);mod=o.modifiers.new('Rolled metal thickness','SOLIDIFY');mod.thickness=.004;mod=o.modifiers.new('Soft rolled corners','BEVEL');mod.width=.002;mod.segments=4
  for x in [-233,233]:cube('Warmer_grip_mount',[x-5,-304,91],[x+5,-287,113],steel,drawer,2)
 for o in [housing,drawer]:o['reconstruction']='Exact D-SKU photos/manual, detail locations estimated; not OEM CAD'
 drawer['preview_translation_mm']=200;drawer['official_translation_mm']='unverified'
 action(door,'OvenDoorOpen','rotation_euler',(0,0,0),(math.pi/2,0,0));action(drawer,'WarmingDrawerOpen','location',(0,0,0),(0,-.2,0));sc.frame_end=31;sc.render.fps=30;sc.frame_set(1)
 bpy.context.view_layer.update();boxes=[]
 for o in door.children:
  if o.type not in ['MESH','CURVE']:continue
  bb=bounds([o]);lo=[v*1000 for v in bb['min']];hi=[v*1000 for v in bb['max']];boxes.append({'name':o.name,'min':[lo[0],lo[2],-hi[1]],'max':[hi[0],hi[2],-lo[1]]})
 preview={'basis':'Exact D-SKU manual/photo, reused upper oven geometry; preview only','pivot_web_mm':[door.location.x*1000,door.location.z*1000,-door.location.y*1000],'door_boxes_web_mm':boxes}
 dump(folder/'qa/preview-geometry-v2.json',preview);m['motion'].update(preview);dump(folder/'metadata/contract.json',m)
 actual=bounds([o for o in sc.objects if o.type in ['MESH','CURVE']]);native_parts=sum(o.type in ['MESH','CURVE'] for o in sc.objects)
 for im in bpy.data.images:
  if im.source=='FILE' and im.has_data:im.pack()
 bpy.ops.wm.save_as_mainfile(filepath=str(src),check_existing=False);bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False);sc=bpy.context.scene;door=bpy.data.objects['OvenDoorHinge'];drawer=bpy.data.objects['WarmerDrawer'];sc.frame_set(1)
 packed=[im.name for im in bpy.data.images if im.source=='FILE' and im.packed_file];assert any('upper-front' in n for n in packed) and any('warmer-front' in n for n in packed),packed
 actions=[door.animation_data.action,drawer.animation_data.action];door.animation_data.action=None;drawer.animation_data.action=None
 sc.render.engine='CYCLES';sc.cycles.samples=16;sc.cycles.use_denoising=True;sc.render.resolution_x=1000;sc.render.resolution_y=900;sc.render.resolution_percentage=100;sc.render.threads_mode='FIXED';sc.render.threads=8;sc.render.film_transparent=True;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA';sc.view_settings.view_transform='Standard';sc.view_settings.look='None';sc.view_settings.exposure=-.2;sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.3
 helpers=[]
 for pos,power,size in [((-.7,-1.2,1.8),70,1.2),((1,-.5,1.3),40,.8),((-.2,.8,1.6),80,1),((0,-1.5,.45),15,1.1)]:
  data=bpy.data.lights.new('QA_softbox','AREA');data.energy=power;data.shape='DISK';data.size=size;o=bpy.data.objects.new('QA_softbox',data);sc.collection.objects.link(o);o.location=pos;aim(o,(0,0,.3));helpers.append(o)
 data=bpy.data.cameras.new('QA_Camera');cam=bpy.data.objects.new('QA_Camera',data);sc.collection.objects.link(cam);sc.camera=cam;data.type='ORTHO';helpers.append(cam)
 for name,deg,travel,pos in [('front',0,0,(0,-2,.3)),('oblique',0,0,(.9,-2,.7)),('mid',45,0,(.9,-2,.85)),('open',90,0,(.8,-2,1)),('drawer',0,.2,(.8,-2,.9)),('both-open',90,.2,(.8,-2,1)),('side',0,0,(2,-.1,.4))]:
  door.rotation_euler.x=math.radians(deg);drawer.location.y=-travel;bpy.context.view_layer.update();obs=[o for o in sc.objects if o.type in ['MESH','CURVE']];bb=bounds(obs);center=Vector([(a+b)/2 for a,b in zip(bb['min'],bb['max'])]);cam.location=center+Vector(pos)-Vector((0,0,.3));aim(cam,center);rot=cam.rotation_euler.to_matrix().transposed();vs=[rot@(o.matrix_world@Vector(v)-center) for o in obs for v in o.bound_box];span=[max(v[i] for v in vs)-min(v[i] for v in vs) for i in [0,1]];data.ortho_scale=max(span[0],span[1]*1000/900)*1.12;sc.render.filepath=str(folder/'qa'/(name+'.png'));bpy.ops.render.render(write_still=True)
 door.animation_data.action=actions[0];drawer.animation_data.action=actions[1];sc.frame_set(1)
 for o in helpers:bpy.data.objects.remove(o,do_unlink=True)
 for pname in ['Body','OvenDoorHinge','OvenTray','WarmerHousing','WarmerDrawer']:
  par=bpy.data.objects[pname];groups={}
  for o in list(par.children):
   if o.type in ['MESH','CURVE']:groups.setdefault(tuple(ma.name for ma in o.data.materials),[]).append(o)
  for materials,obs in groups.items():
   bpy.ops.object.select_all(action='DESELECT')
   for o in obs:o.select_set(True)
   bpy.context.view_layer.objects.active=obs[0];bpy.ops.object.convert(target='MESH')
   if len(obs)>1:bpy.ops.object.join()
   bpy.context.object.name=pname+'_'+materials[0]+'_web'
 dest=folder/'web'/(sku+'.glb');bpy.ops.export_scene.gltf(filepath=str(dest),export_format='GLB',export_yup=True,export_animations=True,export_animation_mode='ACTIONS',export_materials='EXPORT',export_extras=True)
 dump(folder/'qa/finalize.json',{'sku':sku,'blend_reopened':True,'base_upper_model_reused':base,'base_source_sha256':sha(old),'native_source_sha256':sha(src),'web_glb_sha256':sha(dest),'native_parts':native_parts,'actual_closed_size_m_cad':actual['size'],'packed_images':packed,'new_fusion_parts_imported':len(imported),'unit':'old BLEND m unchanged; new Fusion OBJ mm converted0.001 once','official_mechanism_fields_changed':False,'independent_motion_clips':['OvenDoorOpen','WarmingDrawerOpen'],'physical_depth_conflict_retained':True})
 print('B2B_NATIVE_REOPENED_RENDERED_EXPORTED',sku,flush=True)
