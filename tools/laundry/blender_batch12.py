"""FG/RG exact-photo local improvements; immutable original Fusion/STEP/BLEND reused."""
from pathlib import Path
import sys,json,math,bpy
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tools/laundry'))
import blender_variants_r6 as v
from appearance_parts import mesh,lathe,material
from tower_appearance_r6 import cycles_backface_preview
from expansion_batch12 import MODELS as M,QA as Q,SKUS,GROUPS
def picture_material(name,file,emission=0):
 m=material(name,(.02,.02,.02),.48,0,.08);n=m.node_tree.nodes;l=m.node_tree.links;t=n.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(file),check_existing=True);t.image.pack();l.new(t.outputs['Color'],n['Principled BSDF'].inputs['Base Color']);l.new(t.outputs['Color'],n['Principled BSDF'].inputs['Emission Color']);n['Principled BSDF'].inputs['Emission Strength'].default_value=emission;return m
def detail(s,c):
 body=bpy.data.objects['Body'];door=bpy.data.objects['DoorHinge'];D=c['outer_dimensions_mm']['depth'];f=-D/2000+.05;df=-D/2000;z=.55;wash=s=='FG24EN'
 for obj in list(bpy.data.objects):
  if obj.name.startswith(('FG_RG_Legend','FG_RG_Option','FG_RG_Indicator','PlainMechanicalDial','DialRadialHighlight','FG_RG_ControlDisplay')):bpy.data.objects.remove(obj,do_unlink=True)
 m=picture_material('Exact-SKU LED static photograph',M/'groups'/GROUPS[s]/'source'/('control-'+s+'.png'),.10);w=.195;h=w/(232/70 if wash else 230/71);cx=.226;zz=.913
 o=mesh('FG_RG_ExactLEDPanel',[(cx-w/2,f-.0028,zz-h/2),(cx+w/2,f-.0028,zz-h/2),(cx+w/2,f-.0028,zz+h/2),(cx-w/2,f-.0028,zz+h/2)],[(0,1,2,3)],m,body);uv=o.data.uv_layers.new(name='ExactControlUV')
 for loop,p in zip(o.data.loops,[(0,0),(1,0),(1,1),(0,1)]):uv.data[loop.index].uv=p
 black=bpy.data.materials['Deep black door shell'];o=lathe('PlainMechanicalDial',[(0,f-.016),(.030,f-.016),(.032,f-.014),(.032,f-.007),(0,f-.005)],black,body,.910)
 for face in o.data.polygons:
  if face.index<128:face.use_smooth=False
 m=picture_material('Mechanical dial radial brushed face',M/'groups'/GROUPS[s]/'source'/'mechanical-dial-brush.png');m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.32
 r=.0308;vs=[(0,f-.01615,.910)]+[(r*math.cos(a),f-.01615,.910+r*math.sin(a)) for i in range(128) for a in [math.tau*i/128]];fs=[(0,i+1,(i+1)%128+1) for i in range(128)];o=mesh('PlainDialFlatBrushedFace',vs,fs,m,body);uv=o.data.uv_layers.new(name='DialRadialUV')
 for loop in o.data.loops:
  co=o.data.vertices[loop.vertex_index].co;uv.data[loop.index].uv=(.5+co.x/(2*r),.5+(co.z-.910)/(2*r))
 for face in o.data.polygons:face.use_smooth=False
 for key,ior in [('DoorGlass',1.08),('DoorGlassBowl',1.025)]:
  obj=bpy.data.objects[key];m=obj.data.materials[0].copy();m.name='Clear viewing glass approximation '+key;obj.data.materials[0]=m;v.color(m,'#aebbc4');n=m.node_tree.nodes['Principled BSDF'];n.inputs['IOR'].default_value=ior;n.inputs['Roughness'].default_value=.035;n.inputs['Transmission Weight'].default_value=1;m.use_backface_culling=True
 v.color(bpy.data.objects['DoorInnerLiner'].data.materials[0],'#242928')
 # Exact FG/RG photos have a flat black annulus, rather than a rounded tyre.
 bpy.data.objects.remove(bpy.data.objects['DoorOuterRim'],do_unlink=True)
 ro=.303 if wash else .300
 o=lathe('DoorOuterRim',[(ro,df+.030),(ro,df+.014),(ro-.001,df),(.281,df),(.239,df),(.221,df+.024),(.220,df+.034),(ro-.008,df+.039)],black,door,z)
 for face in o.data.polygons:
  if 256<=face.index<512:face.use_smooth=False
 black.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.28
 black.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.25
 if not wash:
  for name in ['PerforatedRearSector_0','PerforatedRearSector_1','PressedSectorLip_0','PressedSectorLip_1']:
   obj=bpy.data.objects.get(name)
   if obj:bpy.data.objects.remove(obj,do_unlink=True)
 bpy.data.materials['finish'].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.15 if not wash else .4
 # Sharpen the washer rear on its own830mm native unit; preserve original dryer.
 if wash:
  steel=bpy.data.objects['StampedRearDish'].data.materials[0];perf=bpy.data.objects['PerforatedRearSector_0'].data.materials[0]
  for obj in list(bpy.data.objects):
   if obj.name.startswith(('StampedRearDish','PerforatedRearSector','PressedSectorLip','RearPressedHub')):bpy.data.objects.remove(obj,do_unlink=True)
  seg=180;nr=36
  def yy(r,a):return .096-.040*math.sin(math.pi*min(r/.226,1))*(.13+.87*(.5+.5*math.cos(3*(a-math.pi/6)))**3)
  vs=[(r*math.cos(a),yy(r,a),z+r*math.sin(a)) for j in range(nr+1) for r in [.001+.225*j/nr] for i in range(seg) for a in [math.tau*i/seg]];fs=[(j*seg+i,(j+1)*seg+i,(j+1)*seg+(i+1)%seg,j*seg+(i+1)%seg) for j in range(nr) for i in range(seg)];mesh('FGThreeDirectionRear',vs,fs,steel,body)
  for idx,deg in enumerate([90,210,330]):
   vs=[];nr=18;na=40
   for j in range(nr+1):
    r=.14+.083*j/nr
    for i in range(na+1):a=math.radians(deg-29+58*i/na);vs.append((r*math.cos(a),yy(r,a)-.0012,z+r*math.sin(a)))
   fs=[(j*(na+1)+i,(j+1)*(na+1)+i,(j+1)*(na+1)+i+1,j*(na+1)+i+1) for j in range(nr) for i in range(na)];mesh('FGRearPerforated_'+str(idx),vs,fs,perf,body,uv=True)
  lathe('FGCentreHubRing',[(.014,.043),(.022,.043),(.031,.047),(.034,.056),(.028,.076),(.014,.076)],steel,body,z);lathe('FGHubSocket',[(0,.068),(.014,.068),(.014,.072),(0,.072)],bpy.data.materials['black'],body,z)
  cap=lathe('FGCentreHubCap',[(0,.0428),(.014,.0428),(.014,.045),(0,.045)],steel,body,z)
  for face in cap.data.polygons:
   if face.index<128:face.use_smooth=False
v.MODELS=M;v.QA=Q;v.SKUS=SKUS;v.GROUPS=GROUPS;v.SOURCE_BY_GROUP={g:R/'models/lg/laundry/groups'/g/'source'/(g+'.blend') for g in GROUPS.values()};v.PALETTES={s:{'metallic':.03,'roughness':.42} for s in SKUS};v.VARIANT_TAG='batch12';v.VARIANT_DETAIL_HOOK=detail;v.RENDER_THREADS=8;v.REIMPORT_MATERIAL_HOOK=lambda *_:cycles_backface_preview();v.REIMPORT_SEMANTICS='QA-only Cycles backface substitution reproduces exported single-sided GLTF; not exported shader changes.'
v.EXTRA_RENDER_VIEWS={}
v.VIEW_OVERRIDES={
 'mid-threequarter':('mid-threequarter',(1.5,-3.5,1.0),(-.12,-.05,.50),1.40,70),
 'open-front':('open-front',(-.18,-3.5,.80),(-.18,-.05,.50),1.50,140),
 'open-threequarter':('open-threequarter',(1.1,-3.5,1.0),(-.20,-.05,.50),1.65,140)}
for s in SKUS:
 c=json.loads((M/s/'metadata/contract.json').read_text(encoding='utf-8'));D=c['outer_dimensions_mm']['depth'];a=math.radians(c['motion']['preview']['angle_deg']);pivot=(-.282,-D/2000+.030,.55);normal=(math.sin(a),math.cos(a),0);extra=[]
 for name,local,scale in [('door-inner-detail',(0,-D/2000+.050,.55),.67),('latch-detail',(.268,-D/2000+.060,.55),.12)]:
  x=local[0]-pivot[0];y=local[1]-pivot[1];target=(pivot[0]+math.cos(a)*x+math.sin(a)*y,pivot[1]-math.sin(a)*x+math.cos(a)*y,local[2]);pos=(target[0]+normal[0]*.9,target[1]+normal[1]*.9,target[2]+(.06 if scale>.2 else .025));extra.append((name,pos,target,scale,math.degrees(a)))
 v.EXTRA_RENDER_VIEWS[s]=extra
args=sys.argv[sys.argv.index('--')+1:]
if args[0]=='export':v.export()
else:
 for s in args[1:] or SKUS:
  angle=json.loads((M/s/'metadata/contract.json').read_text(encoding='utf-8'))['motion']['preview']['angle_deg']
  for name in ['mid-threequarter','open-front','open-threequarter']:
   old=v.VIEW_OVERRIDES[name];v.VIEW_OVERRIDES[name]=(*old[:4],angle/2 if name.startswith('mid') else angle)
  v.render(s,view_names=['open-threequarter'] if args[0]=='render-open-quarter' else ['mid-threequarter','open-front','open-threequarter'] if args[0]=='render-open' else ['closed-front','open-front','control-detail','drum-detail'] if args[0]=='pilot' else None)
