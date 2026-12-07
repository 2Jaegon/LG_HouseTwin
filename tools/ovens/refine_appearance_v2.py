"""Photo/manual-led appearance refinement. All V2 detail dimensions are visual estimates.

Loads the existing Fusion-derived, datum-verified BLEND. Never updates official
hinge, sweep, aperture or installation facts. Native CAD envelope is retained.
"""
from pathlib import Path
import bpy, json, math, sys, hashlib
from mathutils import Vector, Matrix
R=Path(__file__).resolve().parents[2]; M=R/'models/lg/ovens'
ARGS=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
# In-memory background preferences only; do not write user settings/cache paths.
fp=bpy.context.preferences.filepaths
if 'NONE' in {v.identifier for v in fp.bl_rna.properties['file_preview_type'].enum_items}:fp.file_preview_type='NONE'
fp.use_auto_save_temporary_files=False

def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def material(name,col,rough=.4,metal=0):
 m=bpy.data.materials.get(name) or bpy.data.materials.new(name);m.use_nodes=True
 n=m.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(*[linear(v) for v in col],1);n.inputs['Roughness'].default_value=rough;n.inputs['Metallic'].default_value=metal
 return m
def attach(o,par):
 o.name='V2_'+o.name;world=o.matrix_basis.copy();o.parent=par;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=par.matrix_basis.inverted()@world
 o['evidence']='Exact-SKU official photographs / usage-manual visible features; detail dimensions photo estimates';return o
def cube(name,lo,hi,mat,par,bev=1):
 a,b=Vector(lo)*.001,Vector(hi)*.001;bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)/2);o=bpy.context.object;o.name=name;o.dimensions=b-a;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mat)
 if bev:
  mod=o.modifiers.new('Pressed edge','BEVEL');mod.width=bev*.001;mod.segments=4;o.modifiers.new('Face normals','WEIGHTED_NORMAL')
 return attach(o,par)
def cyl(name,r,depth,pos,mat,par,rot=(0,0,0),n=64):
 bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r*.001,depth=depth*.001,location=Vector(pos)*.001,rotation=rot);o=bpy.context.object;o.name=name;o.data.materials.append(mat)
 bevel=o.modifiers.new('Rolled edge','BEVEL');bevel.width=min(.65,depth*.2)*.001;bevel.segments=2
 for p in o.data.polygons:p.use_smooth=len(p.vertices)==4
 return attach(o,par)
def path(name,pts,r,mat,par,closed=False):
 cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.resolution_u=1;cu.bevel_depth=r*.001;cu.bevel_resolution=2
 sp=cu.splines.new('POLY');sp.points.add(len(pts)-1)
 for p,v in zip(sp.points,pts):p.co=(*[x*.001 for x in v],1)
 sp.use_cyclic_u=closed;o=bpy.data.objects.new(name,cu);bpy.context.collection.objects.link(o);o.data.materials.append(mat);return attach(o,par)
def rectpts(x0,x1,z0,z1,r,y,n=8):
 pts=[]
 for cx,cz,start in [(x1-r,z1-r,0),(x0+r,z1-r,90),(x0+r,z0+r,180),(x1-r,z0+r,270)]:
  for j in range(n+1):
   a=math.radians(start+j*90/n);pts.append((cx+r*math.cos(a),y,cz+r*math.sin(a)))
 return pts
def surface(name,verts,faces,mat,par):
 mesh=bpy.data.meshes.new(name);mesh.from_pydata([[v*.001 for v in p] for p in verts],[],faces);mesh.update();o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);o.data.materials.append(mat)
 for p in mesh.polygons:p.use_smooth=True
 return attach(o,par)
def ring(name,outer,inner,y,mat,par):
 a=rectpts(*outer,y);b=rectpts(*inner,y);N=len(a);return surface(name,a+b,[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)],mat,par)
def tunnel(name,x0,x1,z0,z1,front,rear,rad,mat,par):
 pts=rectpts(x0,x1,z0,z1,rad,front);back=rectpts(x0,x1,z0,z1,rad,rear);N=len(pts)
 return surface(name,pts+back,[(i,i+N,(i+1)%N+N,(i+1)%N) for i in range(N)]+[tuple(range(N,2*N))],mat,par)
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def bbox(objects):
 bpy.context.view_layer.update();pts=[o.matrix_world@Vector(v) for o in objects if o.type=='MESH' for v in o.bound_box];lo=[min(p[i] for p in pts) for i in range(3)];hi=[max(p[i] for p in pts) for i in range(3)];return {'min':lo,'max':hi,'size':[b-a for a,b in zip(lo,hi)]}
def register_front(door,h,builtin,sks,db,dt,water_base=False):
 # Register the full photographed front to the case edge. SKS controls are on
 # the moving full-height door, as shown by the exact manual's opened drawing.
 target_top=h-5 if sks else (h-1 if not builtin else h*.783)
 target_bottom=45 if (builtin and not sks) or water_base else db
 if True:
  bpy.context.view_layer.update()
  for o in list(door.children):
   if o.type=='MESH' and o.name.startswith(('Door_','SKU_Door')):
    inv=o.matrix_world.inverted()
    for v in o.data.vertices:
     q=o.matrix_world@v.co
     if q.z*1000>=dt-.1:q.z=target_top*.001;v.co=inv@q
     if q.z*1000<=db+.1:q.z=target_bottom*.001;v.co=inv@q
   if o.name.startswith('SKU_Door'):
    for i,loop in enumerate(o.data.uv_layers.active.data):
     q=o.matrix_world@o.data.vertices[o.data.loops[i].vertex_index].co;loop.uv.y=(q.z*1000-(0 if builtin else 14))/(h if builtin else h-14)
  if sks:
   for name in ['Fixed_Control','SKU_Fixed_Control_Markings']:
    o=bpy.data.objects.get(name)
    if o:bpy.data.objects.remove(o,do_unlink=True)
  elif builtin:
   for name in ['Fixed_Control','SKU_Fixed_Control_Markings']:
    o=bpy.data.objects.get(name)
    if not o:continue
    inv=o.matrix_world.inverted()
    for v in o.data.vertices:
     q=o.matrix_world@v.co
     if q.z*1000<h-75:q.z=(target_top+2)*.001;v.co=inv@q
    if name.startswith('SKU_'):
     for i,loop in enumerate(o.data.uv_layers.active.data):loop.uv.y=(o.matrix_world@o.data.vertices[o.data.loops[i].vertex_index].co).z*1000/h
  if (builtin and not sks) or water_base:
   worlds={o:o.matrix_world.copy()for o in door.children};door.location.z=target_bottom*.001;bpy.context.view_layer.update()
   for o,world in worlds.items():o.matrix_world=world
  dt=target_top
 return target_bottom,dt
def animation(door):
 if door.animation_data:
  previous=door.animation_data.action;door.animation_data_clear()
  if previous and previous.users==0:bpy.data.actions.remove(previous)
 door.rotation_euler=(0,0,0)
 for f,a in [(1,0),(31,math.pi/2)]:door.rotation_euler.x=a;door.keyframe_insert(data_path='rotation_euler',frame=f)
 a=door.animation_data.action;a.name='OvenDoorOpen'
 for layer in a.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for fc in bag.fcurves:
     for k in fc.keyframe_points:k.interpolation='LINEAR'
 bpy.context.scene.frame_set(1)

def refine(folder):
 sku=folder.name;src=folder/'source'/(sku+'.blend');m=json.loads((folder/'metadata/contract.json').read_text('utf8'));r=json.loads((M/'groups'/m['geometry_group']/'recipe.json').read_text('utf8'));kind=m['visual_kind'];builtin=m['installation']['type']=='builtin';sks=kind=='sks';classic=kind in ['builtin941','builtin385'];w,h,d=r['official_mm'];f=r['front_mm'];db=r['door_bottom_mm'];dt=r['door_top_mm']
 bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False);sc=bpy.context.scene;sc.frame_set(1);body=bpy.data.objects['Body'];door=bpy.data.objects['OvenDoorHinge'];tray=bpy.data.objects['OvenTray'];assert body.get('front_datum_repaired')
 if door.animation_data:door.animation_data_clear()
 door.rotation_euler=(0,0,0)
 db,dt=register_front(door,h,builtin,sks,db,dt,kind=='oven32')
 # Delete only old appearance reconstruction, retain native shell and door envelope.
 prefixes=('V2_','Cavity_','Mouth_','Turntable_','Fan_','Tray_Support','Side_Emboss','Roof_Heater','Inner_Door_','Side_Vent')
 for o in list(sc.objects):
  if o.name.startswith(prefixes) or o.name in ['Control_Dial','Handle_Left','Handle_Right','Handle_Grip','Recessed_Grip']:bpy.data.objects.remove(o,do_unlink=True)
 steel=material('V2_satin_stainless',(.63,.66,.68),.21,.88);polish=material('V2_polished_stainless',(.70,.73,.75),.12,.94);dark=material('V2_charcoal',(.022,.025,.028),.48,.1);rubber=material('V2_gasket',(.014,.016,.018),.77);edge=material('V2_metal_edge',(.31,.33,.35),.26,.75);glass=material('V2_inner_glass',(.025,.031,.035),.17,.22);enamel=material('V2_enamel',(.085,.09,.095),.24,.35);white=material('V2_label',(.81,.82,.79),.8)
 if sks:steel=polish
 photo=bpy.data.materials.get('Official_photo_markings')
 if photo:
  p=photo.node_tree.nodes.get('Principled BSDF');p.inputs['Roughness'].default_value=.72;p.inputs['Specular IOR Level'].default_value=.04;p.inputs['Metallic'].default_value=0
  # A low-contrast photograph must not acquire a second strong studio reflection.
  tx=next(n for n in photo.node_tree.nodes if n.type=='TEX_IMAGE');photo.node_tree.links.new(tx.outputs['Color'],p.inputs['Emission Color']);p.inputs['Emission Strength'].default_value=.18
  # A color-to-surface decal is the exporter's supported KHR_materials_unlit
  # path. Surrounding solid parts retain PBR; no unsupported shader mix in GLB.
  photo.node_tree.links.new(tx.outputs['Color'],photo.node_tree.nodes.get('Material Output').inputs['Surface']);photo['appearance_basis']='exact-SKU photograph decal; unlit markings, PBR solid shell/relief'
 # Use documented cavity dimensions where present; the position/radii stay visual estimates.
 if kind in ['slim39','old39','black39']:cw,ch,cd,cx,bottom=395,262,378,-33,31
 elif kind=='oven32':cw,ch,cd,cx,bottom=440,235,310,0,55
 elif kind in ['builtinMZO','builtinMZL']:cw,ch,cd,cx,bottom=440,204,420,0,63
 elif classic:cw,ch,cd,cx,bottom=430,265,360,0,36
 else:cw,ch,cd,cx,bottom=452,264,367,0,40
 front=f+(38 if builtin else 32);rear=min(d/2-15,front+cd);x0=cx-cw/2;x1=cx+cw/2;top=bottom+ch;radius=18 if not sks else 24
 tunnel('Pressed_cavity',x0,x1,bottom,top,front,rear,radius,steel,body)
 ring('Mouth_black_choke',(-w/2+10,w/2-10,14,h-9,8),(x0,x1,bottom,top,radius),front-.6,dark,body)
 path('Cavity_rolled_mouth',rectpts(x0+1,x1-1,bottom+1,top-1,radius,front-1),1.1,polish,body,True)
 # Asymmetric black latch/control column and warning strips visible in the exact 39L photos.
 if kind in ['slim39','old39','black39']:
  cube('Right_inner_menu',[x1+15,front-2,bottom-7],[w/2-11,front+2,top+10],dark,body,2)
  for zz in range(round(bottom+36),round(top-12),17):
   for xx in [x1+25,x1+48,x1+69]:cube('Menu_mark',[xx,front-2.2,zz],[xx+13,front-2.1,zz+.8],edge,body,0)
  for xx in [x0+6,x0+75,x0+147]:
   cube('Safety_label',[xx,front-2,top+3],[xx+63,front-1,top+12],white,body,.3)
   for j in range(7):cube('Label_ink',[xx+4+j*8,front-2.1,top+5],[xx+7+j*8,front-2,top+10],dark,body,0)
 if kind in ['oven32','builtinMZO','builtinMZL']:
  apron_top=(h-12 if kind=='oven32' else h*.783-4)
  cube('Brushed_inner_apron',[-w/2+14,front-2,top+5],[w/2-14,front-.6,apron_top],steel,body,1)
  for xx in [-w/2+22,w/2-31]:cube('Inner_latch_recess',[xx,front-2.2,top+20],[xx+9,front-2.1,top+43],dark,body,1)
  if kind=='oven32':
   for xx in [-190,-95,0,95,190]:cube('Apron_vent',[xx-35,front-2.3,top+42],[xx+35,front-2.1,top+47],dark,body,2)
   # The label texture is a crop of this exact SKU's official opened photograph.
   crop=folder/'source/inner-apron-label.jpg'
   if crop.exists():
    ma=bpy.data.materials.get('V2_exact_inner_label') or bpy.data.materials.new('V2_exact_inner_label');ma.use_nodes=True;nd=ma.node_tree.nodes;tx=nd.get('Label photo') or nd.new('ShaderNodeTexImage');tx.name='Label photo';tx.image=bpy.data.images.load(str(crop),check_existing=True);tx.image.pack();ma.node_tree.links.new(tx.outputs['Color'],nd.get('Material Output').inputs['Surface'])
    o=surface('Exact_inner_label',[(-w/2+23,front-2.4,h-36),(w/2-23,front-2.4,h-36),(w/2-23,front-2.4,h-13),(-w/2+23,front-2.4,h-13)],[(0,1,2,3)],ma,body);o.data.uv_layers.new()
    for uv,p in zip(o.data.uv_layers.active.data,[(0,0),(1,0),(1,1),(0,1)]):uv.uv=p
 # Pressed side ribs and rack levels, following usage-manual family configuration.
 levels=[bottom+36,bottom+90,bottom+144,bottom+198] if sks else ([bottom+24,bottom+85,top-48] if kind=='oven32' else [bottom+45,top-64])
 for side in [-1,1]:
  xx=x0+2.5 if side<0 else x1-2.5
  for j,z in enumerate(levels):
   # Curved rectangular pressed channel, separated front/rear on SKS.
   for ya,yb in ([(front+32,(front+rear)/2-14),((front+rear)/2+16,rear-35)] if sks else [(front+35,rear-35)]):
    pts=[(xx,ya,z),(xx+side*2,ya+8,z+7),(xx+side*2,yb-9,z+7),(xx,yb,z)]
    path('Side_pressed_channel',pts,3.2 if sks else 2.6,polish,body)
   if sks or kind=='oven32':path('Tray_runner',[(xx-side*3,front+16,z-3),(xx-side*7,front+20,z),(xx-side*7,rear-22,z)],1.6,polish,body)
  for yy in [front+29,rear-26]:
   for z in [bottom+31,top-24]:cyl('Cavity_fastener',2.4,1,(xx,yy,z),edge,body,(0,math.pi/2,0),16)
  # Mica/lamp covers are distinct from structural ribs.
  if side>0:cube('Mica_cover',[xx-1,front+88,top-94],[xx+.2,front+146,top-40],enamel,body,4)
 # Rear fan on the documented 32/39L/SKS views. MZO/MZL photographs show
 # rectangular side perforations and a pressed rear, so use that distinct form.
 fc=(cx,rear-2,bottom+ch*.56);fr=min(74,ch*.31)
 if kind not in ['builtinMZO','builtinMZL']:
  cyl('Rear_fan_press',fr+13,2.2,fc,steel,body,(math.pi/2,0,0),96)
  for rad in [fr-4,fr+10]:path('Fan_guard_bead',[(cx+rad*math.cos(a*math.tau/96),rear-4,bottom+ch*.56+rad*math.sin(a*math.tau/96)) for a in range(96)],.9,polish,body,True)
  for ix in range(-11,12):
   for iz in range(-11,12):
    if 8<ix*ix+iz*iz<112:cyl('Fan_hole',1.2,0.4,(cx+ix*5.5,rear-4.1,bottom+ch*.56+iz*5.5),dark,body,(math.pi/2,0,0),8)
 else:
  for side in [-1,1]:
   xx=x0+2 if side<0 else x1-2
   for yy in range(round(front+85),round(front+173),6):
    for zz in range(round(bottom+63),round(top-15),6):cyl('Side_perforation',1.2,.4,(xx,yy,zz),dark,body,(0,math.pi/2,0),8)
 for side in [-1,1]:
  path('Rear_pressed_panel',[(cx+side*(fr+20),rear-3,bottom+20),(cx+side*(fr+24),rear-4,bottom+ch*.42),(cx+side*(fr+19),rear-4,top-24)],4,polish,body)
 # Roof heater and protective grid are separate visible wire geometry.
 for xx in [cx-cw*.24,cx+cw*.24]:
  path('Roof_heater',[(xx,front+32,top-8),(xx,rear-34,top-8)],2.7,enamel,body)
 for yy in range(round(front+45),round(rear-30),24):path('Roof_guard',[(x0+35,yy,top-13),(x1-35,yy,top-13)],.75,steel,body)
 # Correct accessories: rectangular enamel tray for SKS; round plate for other families.
 if sks:
  tw,td=cw-35,rear-front-33;ym=(front+rear)/2
  cube('Rectangular_enamel_pan',[cx-tw/2,ym-td/2,bottom+15],[cx+tw/2,ym+td/2,bottom+18],enamel,tray,7)
  pts=[(cx-tw/2+6,ym-td/2+6,bottom+22),(cx+tw/2-6,ym-td/2+6,bottom+22),(cx+tw/2-6,ym+td/2-6,bottom+22),(cx-tw/2+6,ym+td/2-6,bottom+22)]
  path('Tray_rolled_lip',pts,2,polish,tray,True)
  cube('Steam_water_tank',[x0+7,front-5,top+7],[x1-7,front+9,top+27],dark,body,3)
  cube('Tank_recess',[x0+44,front-6,top+13],[x1-44,front-5,top+23],edge,body,3)
 else:
  rad=min(cw/2-15,(rear-front)/2-10);ym=(front+rear)/2
  if kind in ['slim39','old39','black39']:
   plate=material('V2_glass_turntable',(.60,.65,.66),.23,.16)
  else:plate=enamel
  cyl('Turntable_center',17,10,(cx,ym,bottom+5),edge,body,n=48)
  for a in [0,120,240]:
   aa=math.radians(a);cyl('Roller',5,6,(cx+(rad-25)*math.cos(aa),ym+(rad-25)*math.sin(aa),bottom+7),dark,body,(math.pi/2,0,aa),20)
  cyl('Round_plate',rad,3.5,(cx,ym,bottom+12),plate,tray,n=128)
  for rr,zz in [(rad-1,bottom+15),(rad-7,bottom+13),(rad-15,bottom+12)]:path('Plate_rolled_rim',[(cx+rr*math.cos(a*math.tau/128),ym+rr*math.sin(a*math.tau/128),zz) for a in range(128)],1,plate,tray,True)
 # Inner door: layered glass, raised choke perimeter, latch notches and bumper pads.
 iy=f+(35.7 if builtin else 29.7);wx0,wx1,wz0,wz1=r['window_mm'];ox0,ox1,oz0,oz1=-w/2+11,w/2-11,db+9,dt-9
 if kind=='oven32':wx0,wx1,wz0,wz1=-w*.385,w*.385,108,dt-72
 ring('Door_choke_moulding',(ox0,ox1,oz0,oz1,9),(wx0-7,wx1+7,wz0-6,wz1+6,12),iy,dark,door)
 cube('Door_inner_glazing',[wx0,iy-3,wz0],[wx1,iy-.6,wz1],glass,door,5)
 for inset,rad,ma in [(2,1.1,rubber),(7,.9,edge),(12,.6,dark)]:path('Door_seal',rectpts(ox0+inset,ox1-inset,oz0+inset,oz1-inset,9,iy+1.6),rad,ma,door,True)
 path('Glazing_edge',rectpts(wx0-2,wx1+2,wz0-2,wz1+2,9,iy+1.7),1,edge,door,True)
 for xx in [ox0+11,ox1-11]:
  for zz in [oz0+15,oz1-16]:
   cyl('Door_pad',3.5,1.4,(xx,iy+2,zz),rubber,door,(math.pi/2,0,0),20)
   cyl('Door_screw',1.5,.6,(xx+6,iy+2,zz),edge,door,(math.pi/2,0,0),12)
  cube('Door_latch',[xx-2.5,iy+1,oz0+33],[xx+2.5,iy+5,oz0+48],dark,door,1)
 # Exterior relief is registered to the exact photographed controls, avoiding the old duplicate dial.
 if not classic and not sks:
  kx,kz,kr=((w-4)*(.9025-.5),14+(h-14)*.5896,16.5) if kind=='slim39' else (((w-4)*.072,14+(h-14)*.8865,17.6) if kind=='oven32' else (((w-4)*.4045,14+(h-14)*.351,18) if kind in ['old39','black39'] else (((w-4)*.068 if kind=='builtinMZL' else 0),h*(1-68/647) if kind=='builtinMZL' else h*(1-95/639),18.4 if kind=='builtinMZL' else 15.6)))
  dialma=dark if kind in ['slim39','oven32','black39'] else bpy.data.materials.get('finish')
  cyl('Control_dial',kr,7,(kx,f-3,kz),dialma,body if builtin else door,(math.pi/2,0,0),96)
  path('Dial_bezel',[(kx+(kr+.8)*math.cos(a*math.tau/96),f-6.0,kz+(kr+.8)*math.sin(a*math.tau/96)) for a in range(96)],.45,edge,body if builtin else door,True)
 if classic:
  # MZ941 has two knobs and five small push buttons on the fixed upper fascia.
  positions=[(-35.3,11.8),(35.3,11.8),(-115.8,5.6),(-80.5,5.6),(80.5,5.6),(114.9,5.6),(150.2,5.6)] if kind=='builtin941' else [(0,13.5)]+[((u/608-.5)*(w-4),5)for u in [144,172,200,229,258,350,379,407,436,465]]
  for xx,rr in positions:cyl('Fascia_control',rr,3.5,(xx,f-2,h*(1-70/467) if kind=='builtin941' else h*(1-68/469)),steel if kind=='builtin941' else dark,body,(math.pi/2,0,0),48)
 if kind=='builtinMZO':
  for u in [198,238,277,317,357,484,523,563,603,643]:cyl('Fascia_button',5.5,2.5,((u/840-.5)*(w-4),f-1.5,h*(1-95/639)),bpy.data.materials.get('finish'),body,(math.pi/2,0,0),32)
 if (builtin and not sks) or kind=='oven32':
  # The lower vent/fascia remains fixed when the door opens.
  base=0 if builtin else 14;uvtop=(db-2-base)/(h-base)
  o=surface('Fixed_lower_fascia_photo',[(-w/2,f-.2,base),(w/2,f-.2,base),(w/2,f-.2,db-2),(-w/2,f-.2,db-2)],[(0,1,2,3)],photo,body);o.data.uv_layers.new()
  for loop,uv in zip(o.data.uv_layers.active.data,[(0,0),(1,0),(1,uvtop),(0,uvtop)]):loop.uv=uv
  if kind=='oven32':cube('Water_tank_drawer',[-w*.44,f+1,18],[w*.44,f+80,42],dark,body,2)
 if builtin and not sks:
  hz=h*(1-124/467) if classic else (h*(1-178/639) if kind=='builtinMZO' else h*(1-175/647));handlema=steel if kind in ['builtin941','builtinMZL'] else (dark if kind=='builtin385' else bpy.data.materials.get('finish'))
  half=w*(.402 if kind=='builtin941' else .365 if kind=='builtin385' else .405)
  for xx in [-half+6,half-6]:cube('Handle_standoff',[xx-6,f-25,hz-6],[xx+6,f+1,hz+8],handlema,door,3)
  cube('Handle_grip',[-half,f-34,hz-11],[half,f-22,hz+11],handlema,door,5)
 if not builtin:
  # Long top-rear louvres and separate case seams follow the official manual view.
  for xx in range(round(-w*.22),round(w*.22),7):cube('Top_vent',[xx,d*.16,h-.7],[xx+2,d*.38,h-.45],dark,body,.3)
  for side in [-1,1]:
   for yy in [d*.24,d*.39]:cyl('Case_screw',2,.6,(side*(w/2-.3),yy,39),edge,body,(0,math.pi/2,0),12)
 if kind in ['builtinMZO','builtinMZL']:
  casing=material('V2_galvanized_case',(.72,.73,.74),.34,.58)
  for o in sc.objects:
   if o.name.startswith('Shell_'):o.data.materials[0]=casing
  sw=r['insertion_visual_mm'][0];sy=min(p['lo'][1]for p in r['parts']if p['name'].startswith('Shell_'));ey=d/2-8
  for side in [-1,1]:
   xx=side*(sw/2+.1)
   for ya,yb,za,zb in [(sy+18,ey-10,28,h-30),(sy+40,ey-32,110,h-70),(sy+68,ey-60,112,170),(sy+68,ey-60,190,241)]:
    pts=[(xx,p[0],p[2])for p in rectpts(ya,yb,za,zb,8,0)];path('Case_pressed_bead',pts,1.0,casing,body,True)
   for zz in [61,77]:path('Case_lower_bead',[(xx,sy+36,zz),(xx,ey-22,zz)],1.0,casing,body)
   if side>0:
    for zz in range(round(h*.61),round(h*.75),9):
     for yy in range(round(sy+86),round(sy+204),29):cube('Case_louvre',[xx-.15,yy,zz],[xx+.15,yy+18,zz+3],dark,body,.8)
  ztop=min(h-2,max(p['hi'][2]for p in r['parts']if p['name']=='Shell_Top')-.2)
  for xx in [-sw*.23,sw*.23]:
   path('Case_top_press',[(p[0],p[2],ztop)for p in rectpts(xx-43,xx+43,sy+45,ey-42,8,0)],1.0,casing,body,True)
 # Geometry-only dimensional audit. Rendering ground/lights are added after saving.
 animation(door);sc.frame_end=31;sc.render.fps=30
 # Curves must be editable in BLEND and are tessellated for GLB later.
 actual=bbox([o for o in sc.objects if o.type=='MESH']);native=bbox([o for o in sc.objects if o.type=='MESH' and not o.name.startswith(('V2_','Handle_','SKU_'))])
 expected=[w*.001,d*.001,h*.001]
 if not builtin:
  # The front-most dial is included in published freestanding total depth.
  native['size'][1]=actual['size'][1]
 err=max(abs(a-b) for a,b in zip(native['size'],expected))*1000
 assert err<.08,(sku,err,native,expected)
 body['appearance_revision']=2;body['detail_positions_are_photo_estimates']=True
 bpy.context.view_layer.update();boxes=[]
 for o in door.children:
  if o.type not in ['MESH','CURVE']:continue
  pts=[o.matrix_world@Vector(v)for v in o.bound_box];lo=[min(p[i]for p in pts)*1000 for i in range(3)];hi=[max(p[i]for p in pts)*1000 for i in range(3)]
  boxes.append({'name':o.name,'min':[lo[0],lo[2],-hi[1]],'max':[hi[0],hi[2],-lo[1]]})
 dump(folder/'qa/preview-geometry-v2.json',{'basis':'photo/manual appearance reconstruction; preview only; official mechanism unverified','pivot_web_mm':[door.location.x*1000,door.location.z*1000,-door.location.y*1000],'door_boxes_web_mm':boxes})
 bpy.ops.wm.save_as_mainfile(filepath=str(src),check_existing=False)
 bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False);sc=bpy.context.scene;door=bpy.data.objects['OvenDoorHinge'];sc.frame_set(1);action=door.animation_data.action;door.animation_data.action=None
 sc.render.engine='CYCLES';sc.cycles.samples=16;sc.cycles.use_denoising=True;sc.render.resolution_x=960;sc.render.resolution_y=768;sc.render.resolution_percentage=100;sc.render.threads_mode='FIXED';sc.render.threads=8;sc.render.film_transparent=True;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA';sc.view_settings.view_transform='Standard';sc.view_settings.look='None';sc.view_settings.exposure=-.2
 sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.35,.35,.35,1);sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.25
 lights=[]
 for pos,power,size in [((-.7,-1.2,1.6),55,1.2),((1,-.5,1.2),35,.8),((-.2,.8,1.6),75,1.0),((0,-1.5,.45),12,1.1)]:
  data=bpy.data.lights.new('QA_softbox','AREA');data.energy=power;data.shape='RECTANGLE';data.size=size;data.size_y=size*.5;o=bpy.data.objects.new('QA_softbox',data);sc.collection.objects.link(o);o.location=pos;aim(o,(0,0,h*.0005));lights.append(o)
 data=bpy.data.cameras.new('QA_camera');cam=bpy.data.objects.new('QA_camera',data);sc.collection.objects.link(cam);sc.camera=cam;data.type='ORTHO'
 for view,pos,angle in [('front',(0,-2,h*.0005),0),('side',(2,0,h*.0005),0),('oblique',(.87,-2,h*.0005+.32),0),('mid',(.87,-2,h*.0005+.36),48),('open',(.8,-2,h*.0005+.70),90),('interior',(.35,-1.8,h*.0005+.48),90)]:
  door.rotation_euler.x=math.radians(angle);bpy.context.view_layer.update();points=[o.matrix_world@Vector(v) for o in sc.objects if o.type in ['MESH','CURVE'] for v in o.bound_box];center=Vector([(min(p[i] for p in points)+max(p[i] for p in points))/2 for i in range(3)]);cam.location=center+Vector(pos)-Vector((0,0,h*.0005));aim(cam,center);rot=cam.rotation_euler.to_matrix().transposed();projected=[rot@(p-center)for p in points];span=[max(p[i]for p in projected)-min(p[i]for p in projected)for i in range(2)];data.ortho_scale=max(span[0],span[1]*sc.render.resolution_x/sc.render.resolution_y)*1.10;sc.render.filepath=str(folder/'qa'/(view+'.png'));bpy.ops.render.render(write_still=True)
 door.animation_data.action=action;sc.frame_set(1)
 for o in lights+[cam]:bpy.data.objects.remove(o,do_unlink=True)
 before=len([o for o in sc.objects if o.type in ['MESH','CURVE']])
 # Batch per rigid parent/material for web; preserve independent native edit parts.
 for pname in ['Body','OvenDoorHinge','OvenTray']:
  par=bpy.data.objects[pname];groups={}
  for o in list(par.children):
   if o.type in ['MESH','CURVE']:groups.setdefault(tuple(ma.name for ma in o.data.materials),[]).append(o)
  for materials,objects in groups.items():
   bpy.ops.object.select_all(action='DESELECT')
   for o in objects:o.select_set(True)
   bpy.context.view_layer.objects.active=objects[0];bpy.ops.object.convert(target='MESH')
   if len(objects)>1:bpy.ops.object.join()
   bpy.context.object.name=pname+'_'+materials[0]+'_web'
 dest=folder/'web'/(sku+'.glb');bpy.ops.export_scene.gltf(filepath=str(dest),export_format='GLB',export_yup=True,export_animations=True,export_animation_mode='ACTIONS',export_materials='EXPORT',export_extras=True)
 rec=json.loads((folder/'qa/finalize.json').read_text('utf8'));rec.update(appearance_revision=2,blend_reopened=True,native_parts=before,web_meshes_before=before,web_meshes_after=len([o for o in sc.objects if o.type=='MESH']),native_source_sha256=sha(src),web_glb_sha256=sha(dest),nominal_body_size_m_cad=native['size'],actual_closed_size_m_cad=actual['size'],nominal_dimension_max_error_mm=err)
 dump(folder/'qa/finalize.json',rec);dump(folder/'qa/appearance-v2.json',{'sku':sku,'revision':2,'source_sha256':sha(src),'glb_sha256':sha(dest),'features':['rounded pressed cavity','model-family accessory configuration','rolled rim and supports',('side perforation panels and pressed rear' if kind in ['builtinMZO','builtinMZL'] else 'perforated fan guard'),'roof heater grid','layered inner door/choke/gasket','latches/pads/fasteners','registered controls','corrected photo reflectance','studio matched comparison'], 'cavity_visual_mm':[cw,ch,cd],'cavity_detail_position_basis':'photo/manual reconstruction; not installation or mechanism measurements','official_mechanism_fields_changed':False,'comparison_pose_deg':48,'comparison_pose_is_official':False})
 print('APPEARANCE_V2_REOPENED_EXPORTED',sku,err,flush=True)

if __name__=='__main__':
 for folder in sorted(p for p in M.iterdir() if (p/'metadata/contract.json').exists()):
  if ARGS and folder.name not in ARGS:continue
  refine(folder)
 rows=[json.loads(p.read_text('utf8')) for p in M.glob('*/qa/finalize.json')];dump(R/'docs/ovens/native-source-tests.json',{'passed':len(rows)==20 and all(x.get('front_datum_repaired') for x in rows),'records':rows})
