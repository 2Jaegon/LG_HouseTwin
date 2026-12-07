"""Import actual Fusion tessellation in mm, convert once, add appearance detail and preview animation."""
from pathlib import Path
import bpy,json,math,sys,hashlib
from mathutils import Vector,Matrix
R=Path(__file__).resolve().parents[2];M=R/'models/lg/ovens';args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def mat(name,col,rough=.4,metal=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*[linear(v) for v in col],1);m.use_nodes=True;n=m.node_tree.nodes['Principled BSDF'];n.inputs['Base Color'].default_value=m.diffuse_color;n.inputs['Roughness'].default_value=rough;n.inputs['Metallic'].default_value=metal;return m
def empty(name,pos=(0,0,0)):
 o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.location=pos;return o
def parent(o,p):world=o.matrix_basis.copy();o.parent=p;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=p.matrix_basis.inverted()@world
def cube(name,lo,hi,ma,par,bev=.5):
 a,b=Vector(lo)*.001,Vector(hi)*.001;bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)/2);o=bpy.context.object;o.name=name;o.dimensions=b-a;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(ma)
 if bev:mod=o.modifiers.new('Photo estimated radius','BEVEL');mod.width=bev*.001;mod.segments=3;o.modifiers.new('Normal','WEIGHTED_NORMAL')
 parent(o,par);return o
def cyl(name,radius,depth,pos,ma,par,rot=(0,0,0),vertices=48):
 bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=radius*.001,depth=depth*.001,location=Vector(pos)*.001,rotation=rot);o=bpy.context.object;o.name=name;o.data.materials.append(ma);parent(o,par);return o
def plane(name,rect,y,uv,ma,par):
 x0,z0,x1,z1=rect;u0,v0,u1,v1=uv;mesh=bpy.data.meshes.new(name);mesh.from_pydata([(x0*.001,y*.001,z0*.001),(x1*.001,y*.001,z0*.001),(x1*.001,y*.001,z1*.001),(x0*.001,y*.001,z1*.001)],[],[(0,1,2,3)]);mesh.uv_layers.new()
 for l,v in zip(mesh.uv_layers[0].data,[(u0,v0),(u1,v0),(u1,v1),(u0,v1)]):l.uv=v
 o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);o.data.materials.append(ma);parent(o,par);return o
def aim(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def bounds():
 bpy.context.view_layer.update();vs=[o.matrix_world@Vector(v) for o in bpy.context.scene.objects if o.type=='MESH' and not o.hide_render for v in o.bound_box];a=[min(v[i] for v in vs) for i in range(3)];b=[max(v[i] for v in vs) for i in range(3)];return {'min':a,'max':b,'size':[y-x for x,y in zip(a,b)]}
groups=json.loads((M/'shared/geometry-groups.json').read_text('utf8'));records=[]
for g in groups:
 if args and g['id'] not in args:continue
 gd=M/'groups'/g['id'];r=json.loads((gd/'recipe.json').read_text('utf8'));cad=json.loads((gd/'qa/fusion.json').read_text('utf8'));w,h,d=r['official_mm'];kind=r['kind'];builtin=kind.startswith('builtin') or kind=='sks';f=r['front_mm'];db=r['door_bottom_mm'];dt=r['door_top_mm'];c=r['cavity']
 bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1
 mats={k:mat(k,*v) for k,v in {'shell':((.17,.18,.19),.4,.2),'finish':((.85,.84,.80),.3,.1),'steel':((.68,.70,.71),.21,.9),'charcoal':((.055,.06,.064),.5,.1),'glass':((.025,.03,.033),.13,.2),'handle':((.7,.71,.72),.23,.8),'black':((.07,.073,.076),.5,.05)}.items()}
 bpy.ops.wm.obj_import(filepath=str(gd/'source'/(g['id']+'-mm.obj')),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True);imported=[o for o in scene.objects if o.type=='MESH'];specs={p['name']:p for p in r['parts']};assert len(imported)==len(specs),(len(imported),len(specs));body=empty('Body');door=empty('OvenDoorHinge',Vector(r['pivot_mm'])*.001)
 body['front_datum_repaired']=bool(r.get('front_datum_repaired',False))
 for o in imported:
  p=specs[o.name];o.scale*=.001;bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.select_set(False);o.data.materials.clear();o.data.materials.append(mats[p['material']]);o['source']='Fusion actual mm tessellation';o['evidence']='photo reconstruction detail'
  vs=[o.matrix_world@Vector(v) for v in o.bound_box]
  assert max(abs(min(v[i] for v in vs)*1000-cad['parts_bounds_mm'][o.name]['lo'][i]) for i in range(3))<.05,o.name
  if o.name=='CAD_Dial_Envelope':bpy.data.objects.remove(o,do_unlink=True);continue
  mod=o.modifiers.new('Photo radius','BEVEL');mod.width=p['bevel_mm']*.001;mod.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL');parent(o,door if p['parent']=='Door' else body)
 # Cavity turntable, stamped side panels, fan guard and mesh, rails, roof heaters.
 center_y=(c['front']+c['rear'])/2;bottom=c['bottom'];top=c['top'];cw=c['width'];radius=min(cw/2-15,(c['rear']-c['front'])/2-10)
 cyl('Turntable_Enamel',radius,5,(0,center_y,bottom+6),mats['charcoal'],body)
 cyl('Turntable_Rim',radius-3,1,(0,center_y,bottom+9),mats['steel'],body)
 # Rear circular fan guard and fine perforation dots are represented geometrically.
 cyl('Fan_Guard',min(77,(top-bottom)*.32),3,(0,c['rear']-3,(top+bottom)/2),mats['steel'],body,(math.pi/2,0,0))
 for ix in range(-7,8):
  for iz in range(-7,8):
   if ix*ix+iz*iz<49:cyl('Fan_Perforation',1.8,1,(ix*7,c['rear']-5,(top+bottom)/2+iz*7),mats['black'],body,(math.pi/2,0,0),8)
 for x in [-cw/2+6,cw/2-6]:
  for z in [bottom+26,bottom+top*.2,top-34]:cube('Tray_Support_Rail',[x-2,c['front']+7,z],[x+2,c['rear']-8,z+4],mats['steel'],body,1)
  for z in [bottom+45,bottom+90,top-45]:cube('Side_Emboss',[x-1,c['front']+35,z],[x+1,c['rear']-25,z+3],mats['steel'],body,1)
 for x in [-cw*.3,cw*.3]:cyl('Roof_Heater',3,c['rear']-c['front']-30,(x,center_y,top-9),mats['charcoal'],body,(math.pi/2,0,0))
 # Real visible side ventilation is a photographic reconstruction, not an installation datum.
 for side in [-1,1]:
  xx=side*(w/2-2 if not builtin else r['insertion_visual_mm'][0]/2+.2)
  for zz in range(round(h*.30),round(h*.55),11):
   for yy in range(round(-d*.15),round(d*.2),18):cube('Side_Vent',[xx-.6,yy,zz],[xx+.6,yy+11,zz+2.5],mats['charcoal'],body,0)
 for z in [db+12,dt-12]:cube('Inner_Door_Gasket',[-w*.45,f+29,z],[w*.45,f+31,z+5],mats['black'],door,2)
 if kind!='sks':
  kx,kz,kr=(w*.405,h*.623,15) if kind=='slim39' else ((w*.145,h*.898,16) if kind=='oven32' else ((w*.405,h*.40,15) if kind in ['old39','black39'] else ((45 if kind=='builtinMZL' else 0),h-48,15)))
  cyl('Control_Dial',kr,7,(kx,f-3,kz),mats['finish'] if kind in ['old39','builtinMZO','builtinMZL'] else mats['charcoal'],body if builtin else door,(math.pi/2,0,0))
 # Tray is a separately movable visual part; tray clearance never follows door clearance.
 tray=empty('OvenTray');cube('Pullout_Tray',[-cw*.42,c['front']+12,bottom+31],[cw*.42,c['rear']-12,bottom+34],mats['charcoal'],tray,2)
 # Markings/finish derive from each exact SKU photograph. Texture isn't geometric evidence.
 photo=bpy.data.materials.new('Official_photo_markings');photo.use_nodes=True;nd=photo.node_tree.nodes;tex=nd.new('ShaderNodeTexImage');pbr=nd.get('Principled BSDF');photo.node_tree.links.new(tex.outputs['Color'],pbr.inputs['Base Color']);pbr.inputs['Roughness'].default_value=.32
 facebottom=0 if builtin else 14;facetop=h
 def uvz(z):return (z-facebottom)/(facetop-facebottom)
 decals=[]
 decals.append(plane('SKU_Door_Finish_and_Markings',(-w/2+2,db,w/2-2,dt),f-.15,(0,uvz(db),1,uvz(dt)),photo,door))
 if builtin:decals.append(plane('SKU_Fixed_Control_Markings',(-w/2,h-76,w/2,h),f-.16,(0,uvz(h-76),1,1),photo,body))
 def rgb(hex):return tuple(int(hex[i:i+2],16)/255 for i in [1,3,5])
 for sku in g['skus']:
  m=json.loads((M/sku/'metadata/contract.json').read_text('utf8'));im=bpy.data.images.load(str(M/sku/'source/front-photo-texture.jpg'),check_existing=True);im.pack();tex.image=im
  for key,col in [('finish',m['finish']['hex_approx']),('shell',m['finish']['shell_hex_approx'])]:
   ma=mats[key];ma.diffuse_color=(*[linear(v) for v in rgb(col)],1);ma.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=ma.diffuse_color
  if kind=='sks':mats['finish'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.008,.009,.01,1)
  # NLA action is included; web controller also supports instance-local direct pose.
  door.rotation_euler=(0,0,0);scene.frame_set(1);door.keyframe_insert(data_path='rotation_euler',frame=1);door.rotation_euler.x=math.pi/2;door.keyframe_insert(data_path='rotation_euler',frame=31);action=door.animation_data.action;action.name='OvenDoorOpen'
  for layer in action.layers:
   for strip in layer.strips:
    for bag in strip.channelbags:
     for fc in bag.fcurves:
      for k in fc.keyframe_points:k.interpolation='LINEAR'
  scene.frame_set(1);door.rotation_euler.x=0;scene.frame_end=31;scene.render.fps=30;closed=bounds();dest=M/sku/'web';dest.mkdir(parents=True,exist_ok=True)
  bpy.ops.export_scene.gltf(filepath=str(dest/(sku+'.glb')),export_format='GLB',export_yup=True,export_animations=True,export_animation_mode='ACTIONS',export_materials='EXPORT',export_extras=True)
  if door.animation_data:door.animation_data_clear()
  # Save a per-SKU edit source with packed markings and shared native CAD provenance.
  src=M/sku/'source';src.mkdir(exist_ok=True);bpy.ops.wm.save_as_mainfile(filepath=str(src/(sku+'.blend')),check_existing=False)
  # Consistent orthographic front, side, oblique, mid, fully-open snapshots.
  scene.render.engine='CYCLES';scene.cycles.samples=6;scene.render.resolution_x=800;scene.render.resolution_y=640;scene.render.resolution_percentage=100;scene.render.threads_mode='FIXED';scene.render.threads=4
  if not scene.world:scene.world=bpy.data.worlds.new('StudioWorld')
  scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.8,.8,.8,1);scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.7;scene.render.image_settings.file_format='PNG';scene.view_settings.view_transform='AgX'
  lights=[]
  for pos,power,size in [((1,-2,2.5),180,2),((-1,-1,1),90,1.5),((0,2,2),140,1.8)]:
   data=bpy.data.lights.new('Studio','AREA');data.energy=power;data.shape='DISK';data.size=size;light=bpy.data.objects.new('Studio',data);scene.collection.objects.link(light);light.location=pos;aim(light,(0,0,h*.0005));lights.append(light)
  data=bpy.data.cameras.new('QA_Camera');camera=bpy.data.objects.new('QA_Camera',data);scene.collection.objects.link(camera);scene.camera=camera;data.type='ORTHO';data.ortho_scale=max(w,h,d)*.00165
  qa=M/sku/'qa';qa.mkdir(exist_ok=True)
  for view,pos,angle in [('front',(0,-2,h*.0005),0),('side',(2,-.1,h*.0007),0),('oblique',(1,-1.6,1),0),('mid',(1,-1.6,1),45),('open',(1,-1.6,1),90)]:
   camera.location=pos;aim(camera,(0,-.07,h*.0005));door.rotation_euler.x=math.radians(angle);scene.render.filepath=str(qa/(view+'.png'));bpy.ops.render.render(write_still=True)
  door.rotation_euler.x=0
  for o in lights+[camera]:bpy.data.objects.remove(o,do_unlink=True)
  bpy.ops.wm.save_as_mainfile(filepath=str(src/(sku+'.blend')),check_existing=False)
  record={'sku':sku,'group':g['id'],'cad_imported':True,'mm_to_m_conversions':1,'closed_bounds_m_cad_axes':closed,'official_outer_mm':r['official_mm'],'handle_extra_is_preview':builtin and kind!='sks','preview_open_deg':90,'physical_mechanism_confirmed':False,'meshes':len([o for o in scene.objects if o.type=='MESH']),'glb_sha256':hashlib.sha256((dest/(sku+'.glb')).read_bytes()).hexdigest()};dump(qa/'build.json',record);records.append(record);print('OVEN_BUILT',sku,flush=True)
 dump(gd/'qa/blender.json',{'group':g['id'],'records':[x for x in records if x['group']==g['id']]})
dump(R/'docs/ovens/blender-build.json',records)
