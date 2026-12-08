"""RH10 compact controls/three-spoke drum; photos, never mechanical measurements."""
import bpy,math
from mathutils import Matrix
from appearance_parts import *
from appearance_parts import add_details as original_details
def add_details(body,door,D,washer,mats):
 before=set(bpy.data.objects);result=original_details(body,door,D,False,mats)
 remove=('Drawer','Control','Touch','Power','Start','Pause','Dial','LED_','OptionLegend','Brand','SidePressedGrip','RearPressed','StampedRear','PerforatedRear','PressedSector','DoorLock')
 T=Matrix.Translation((0,-.033,.440))@Matrix.Diagonal((.88,.90,.88,1))@Matrix.Translation((0,0,-.550))
 for o in [o for o in bpy.data.objects if o not in before]:
  if o.name.startswith(remove):bpy.data.objects.remove(o,do_unlink=True);continue
  o.matrix_world=T@o.matrix_world
 for o in [o for o in bpy.data.objects if o.name.startswith(('TankHandleRecess','ControlDisplay','ControlDial'))]:bpy.data.objects.remove(o,do_unlink=True)
 black=material('RH10 black trim',(.025,.027,.029),.36,.05);ink=material('RH10 printed ink',(.15,.17,.18),.6,0);led=material('RH10 dim LED',(.55,.56,.58),.55,0);silver=material('RH10 brushed silver',(.68,.70,.72),.42,.65);bezel=material('RH10 SKU dial bezel',(.025,.028,.03),.43,.1);f=-.285;z=.440
 # Drawer is the upper condensate tank, never a steam/water inlet.
 rounded_rect('RH10TankSeam',-.1865,f-.001,.790,.187,.096,.004,black,body,True)
 rounded_rect('RH10TankGrip',-.185,f+.014,.764,.146,.025,.009,black,body);line('RH10TankTopLip',[(-.261,f-.002,.777),(-.110,f-.002,.777)],.001,mats['finish'],body)
 # Rounded crescent floor/lip masks the coarse rectangular native grip cut.
 xs=[-.260+.150*i/48 for i in range(49)];curve=[.752+.024*((x+.185)/.075)**2 for x in xs]
 verts=[(x,f-.0022,.752) for x in xs]+[(x,f-.0022,zz) for x,zz in zip(xs,curve)];mesh('RH10TankCrescentMask',verts,[(i,i+1,50+i,49+i) for i in range(48)],mats['finish'],body)
 verts=[]
 for j in range(13):
  t=j/12
  for x,zz in zip(xs,curve):verts.append((x,f-.002+.020*math.sin(t*math.pi/2),.776*(1-t)+zz*t))
 mesh('RH10TankCurvedRecess',verts,[(j*49+i,(j+1)*49+i,(j+1)*49+i+1,j*49+i+1) for j in range(12) for i in range(48)],mats['finish'],body)
 arc('RH10BrandCircle',.007,f-.002,.823,0,360,ink,body,.00045,x=-.270);label('RH10Brand','LG',.010,(-.250,f-.002,.823),ink,body);label('RH10Tromm','TROMM 건조기',.0075,(-.166,f-.002,.822),ink,body)
 lathe('RH10DialBezel',[(.001,f-.003),(.033,f-.003),(.035,f-.007),(.034,f-.012),(.001,f-.012)],bezel,body,.796)
 # A flat metallic dial with directional brushing instead of an LCD.
 face=mesh('RH10MechanicalDial',[(0,f-.0122,.796)]+[(.027*math.cos(i*TAU/128),f-.0122,.796+.027*math.sin(i*TAU/128)) for i in range(128)],[(0,i+1,(i+1)%128+1) for i in range(128)],silver,body)
 for p in face.data.polygons:p.use_smooth=False
 for i in range(12):
  shade=.48+.27*(.5+.5*math.cos(i*TAU/12*2));mat=material('RH10 dial radial brushed sector '+str(i),(shade,shade+.012,shade+.02),.45,.65)
  aa=i*TAU/12;bb=(i+1)*TAU/12;ob=mesh('RH10DialBrush',[(0,f-.0123,.796),(.0265*math.cos(aa),f-.0123,.796+.0265*math.sin(aa)),(.0265*math.cos(bb),f-.0123,.796+.0265*math.sin(bb))],[(0,1,2)],mat,body)
  for poly in ob.data.polygons:poly.use_smooth=False
 for side,words in [(-1,['표준','소량급속','타월','셔츠','울/섬세','기능성의류','살균']),(1,['이불','침구털기','패딩리프레쉬','아웃도어','찬바람','온풍','다운로드코스'])]:
  for i,s in enumerate(words):
   zz=.832-i*.010;xx=side*.048;label('RH10Course',s,.0045,(xx,f-.002,zz),ink,body,align='RIGHT' if side<0 else 'LEFT');line('RH10CourseLeader',[(side*.032,f-.002,zz),(side*.044,f-.002,zz)],.00025,ink,body)
 for x in [-.060,.060]:
  lathe('RH10LowerButton',[(.0001,f-.002),(.010,f-.002),(.010,f-.004),(.0001,f-.004)],silver,body,.758,x=x)
 arc('RH10Power',.0045,f-.0042,.758,-48,228,ink,body,.00035,x=-.060);line('RH10PowerStem',[(-.060,f-.0043,.764),(-.060,f-.0043,.758)],.0004,ink,body)
 mesh('RH10Play',[(.056,f-.0043,.754),(.056,f-.0043,.762),(.062,f-.0043,.758)],[(0,2,1)],ink,body);line('RH10Pause',[(.064,f-.0043,.754),(.064,f-.0043,.762)],.0004,ink,body)
 rounded_rect('RH10LEDPanel',.195,f-.002,.800,.170,.068,.001,black,body)
 label('RH10StaticSegments','8:88',.017,(.137,f-.0028,.807),led,body)
 for i,s in enumerate(['건조정도','건조시간','예약']):label('RH10PanelOption',s,.0037,(.190+i*.035,f-.0028,.817),led,body)
 for i,s in enumerate(['시간추가','시간줄임','콘덴서케어','구김방지','알림음']):label('RH10PanelBottom',s,.0034,(.126+i*.033,f-.0028,.774),led,body)
 label('RH10TenYear','10',.010,(.274,f-.002,.747),ink,body);label('RH10ThinQ','ThinQ',.004,(.273,f-.002,.840),ink,body)
 glass=bpy.data.materials['Clear viewing glass approximation'];gn=glass.node_tree.nodes['Principled BSDF'];gn.inputs['Base Color'].default_value=(*[linear(v) for v in (.68,.72,.76)],1);gn.inputs['Transmission Weight'].default_value=.95;gn.inputs['Roughness'].default_value=.07
 steel=bpy.data.materials['Polished stamped stainless'];steel.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.55;steel.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.38;perf=bpy.data.materials['Stamped steel perforation']
 lathe('RH10RearBackingDisk',[(.0001,.093),(.202,.093)],steel,body,z,closed=False)
 lathe('RH10RearRolledRim',[(.198,.088),(.205,.088),(.207,.090),(.205,.094),(.198,.092)],steel,body,z)
 # Three large perforated sectors, with a Y brace and small centre hub.
 for s,center in enumerate([90,210,330]):
  verts=[]
  for j in range(18):
   r=.035+(.196-.035)*j/17
   for i in range(45):
    a=math.radians(center-52+104*i/44);verts.append((r*math.cos(a),.090-.014*(1-r/.2),z+r*math.sin(a)))
  faces=[(j*45+i,(j+1)*45+i,(j+1)*45+i+1,j*45+i+1) for j in range(17) for i in range(44)];mesh('RH10ThreeSector_'+str(s),verts,faces,perf,body,uv=True)
 for a in [30,150,270]:
  aa=math.radians(a);p=[(r*math.cos(aa),.069+.020*r/.2,z+r*math.sin(aa)) for r in [.025,.08,.15,.198]];line('RH10RearYBrace',p,.006,steel,body)
 lathe('RH10RearHub',[(.0001,.064),(.018,.064),(.027,.069),(.029,.077),(.026,.085),(.001,.087)],steel,body,z)
 blue=material('RH10 hub centre blue',(.25,.32,.40),.3,.5);lathe('RH10RearHubCentre',[(.0001,.062),(.006,.062),(.007,.064),(.0001,.064)],blue,body,z)
 # Narrow presses: RH10 has five tracks, without the two handle dimples of F17.
 contour=material('RH10 side press',(.42,.44,.45),.6,0)
 for side in [-1,1]:
  for y in [-.235,-.125,-.015,.095,.205]:
   pts=[]
   for dy,dz,start in [(.031-.015,.350-.015,0),(-.031+.015,.350-.015,90),(-.031+.015,-.350+.015,180),(.031-.015,-.350+.015,270)]:
    for i in range(17):
     a=math.radians(start+i*90/16);pts.append((side*.30004,y+dy+.015*math.cos(a),.440+dz+.015*math.sin(a)))
   line('RH10SidePress',pts+[pts[0]],.00025,contour,body)
 result.update(control_profile='RH10 mechanical dial/right LED',door_radius_m=.265,center_height_m=.440,drum_rear_sectors=3,geometry_local_transform='Only photo cosmetic parts; dedicated native body is not scaled.',physical_motion_verified=False);return result
