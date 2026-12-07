"""F17 exact-photo display geometry; all internal placement values are visual estimates."""
import bpy,math
from mathutils import Matrix,Vector
from appearance_parts import *
from appearance_parts import add_details as original_details

def add_details(body,door,D,washer,mats):
 before=set(bpy.data.objects);result=original_details(body,door,D,washer,mats)
 remove=('DrawerSeam','DrawerHandle','ControlDisplay','ControlDial','TouchButton','PowerGlyph','PowerStem','StartTriangle','PauseStem','DialStandard','DialSubtext','DialOption','TouchLegend','LED_','OptionLegend','Brand','LowerServiceHatch','ServiceHatchSeam','ServiceHatchPull','SidePressedGrip')
 created=[o for o in bpy.data.objects if o not in before]
 T=Matrix.Translation((0,0,.510))@Matrix.Diagonal((.95,1,.95,1))@Matrix.Translation((0,0,-.550))
 for o in created:
  if o.name.startswith(remove):bpy.data.objects.remove(o,do_unlink=True);continue
  world=T@o.matrix_world
  if o.parent==body:world.translation.y-=.018
  o.matrix_world=world
 for o in [o for o in bpy.data.objects if o.name.startswith(('TouchButton','ServiceHatchPull'))]:bpy.data.objects.remove(o,do_unlink=True)
 f=-.358;z=.510
 black=material('F17 black polymer',(.025,.028,.030),.45,0,.2);ink=material('F17 printed ink',(.65,.67,.68),.6,0);dim=material('F17 dim panel ink',(.29,.31,.32),.6,0)
 silver=material('F17 thin metal edging',(.65,.68,.70),.36,.7);dial=material('F17 satin grey dial',(.23,.25,.27),.45,.6)
 # Main door is an uninterrupted, deeply tinted round glass facade.
 dark=material('F17 dark front viewing glass visual estimate',(.028,.031,.036),.15,.06,.25);n=dark.node_tree.nodes['Principled BSDF'];n.inputs['Transmission Weight'].default_value=.10;n.inputs['IOR'].default_value=1.08
 dark.use_backface_culling=True
 face=mesh('F17FullDarkDoorFront',[(0,-.3901,z)]+[(.2858*math.cos(i*TAU/128),-.3901,z+.2858*math.sin(i*TAU/128)) for i in range(128)],[(0,i+1,(i+1)%128+1) for i in range(128)],dark,door)
 for polygon in face.data.polygons:polygon.use_smooth=False
 lathe('F17DoorPerimeterHairline',[(.2875,-.3898),(.2880,-.3898),(.2880,-.3888),(.2875,-.3888)],silver,door,z)
 rounded_rect('F17DrawerSeam',-.200,f-.001,.8625,.200,.105,.005,black,body,True)
 rounded_rect('F17DrawerGrip',-.207,f+.014,.8495,.148,.024,.006,black,body)
 line('F17DrawerLip',[(-.278,f-.002,.859),(-.136,f-.002,.859)],.001,silver,body)
 arc('F17BrandCircle',.007,f-.002,.899,0,360,ink,body,.0005,x=-.275);label('F17Brand','LG',.010,(-.253,f-.002,.899),ink,body)
 line('F17BrandL',[(-.275,f-.0023,.904),(-.275,f-.0023,.895),(-.270,f-.0023,.895)],.00045,ink,body)
 lathe('F17DialEdge',[(.001,f-.003),(.030,f-.003),(.030,f-.011),(.029,f-.013),(.001,f-.013)],silver,body,.875)
 cap=mesh('F17DialFlatFace',[(0,f-.0132,.875)]+[(.028*math.cos(i*TAU/128),f-.0132,.875+.028*math.sin(i*TAU/128)) for i in range(128)],[(0,i+1,(i+1)%128+1) for i in range(128)],dial,body)
 for poly in cap.data.polygons:poly.use_smooth=False
 for x in [-.065,.065]:lathe('F17Button',[(.001,f-.003),(.011,f-.003),(.011,f-.004),(.001,f-.004)],black,body,.875,x=x)
 arc('F17PowerGlyph',.0048,f-.0043,.875,-48,228,ink,body,.0004,x=-.065);line('F17PowerStem',[(-.065,f-.0044,.881),(-.065,f-.0044,.875)],.0004,ink,body)
 mesh('F17Start',[(.061,f-.0044,.871),(.061,f-.0044,.879),(.067,f-.0044,.875)],[(0,2,1)],ink,body);line('F17Pause',[(.068,f-.0044,.871),(.068,f-.0044,.879)],.0004,ink,body)
 rounded_rect('F17RightPanel',.1975,f-.002,.875,.185,.060,.003,black,body)
 for i,s in enumerate(['표준','인공지능세탁','이불','소량급속','알뜰삶음','다운로드코스']):label('F17Course',s,.0043,(.112,f-.0028,.897-i*.008),ink if i==0 else dim,body,align='LEFT')
 for i,s in enumerate(['세탁','헹굼','탈수','물온도','예약']):
  x=.176+i*.022;label('F17Option',s,.0035,(x,f-.0028,.854),ink,body)
  for j in range(3):rounded_rect('F17Indicator',x,f-.0028,.870+j*.007,.0015,.0015,.0003,dim,body)
 label('F17Turbo','터보샷',.004,(.275,f-.0028,.896),ink,body);label('F17ThinQ','ThinQ',.005,(.280,f-.0028,.833),ink,body)
 rounded_rect('F17RightServiceCover',.195,f-.001,.074,.150,.100,.006,mats['finish'],body);rounded_rect('F17RightServiceSeam',.195,f-.0015,.074,.151,.101,.006,black,body,True)
 surround=material('F17 dark aperture surround',(.10,.11,.12),.40,.05,.20)
 for o in bpy.data.objects:
  if o.name.startswith('PaintedApertureCollar'):o.data.materials.clear();o.data.materials.append(surround)
 for o in [o for o in bpy.data.objects if o.name.startswith('RearPressedHub')]:bpy.data.objects.remove(o,do_unlink=True)
 capmat=material('F17 plain silver rear cap',(.80,.82,.84),.45,.35)
 cap=mesh('F17PlainRearCap',[(0,.030,z)]+[(.033*math.cos(i*TAU/128),.030,z+.033*math.sin(i*TAU/128)) for i in range(128)],[(0,i+1,(i+1)%128+1) for i in range(128)],capmat,body)
 for polygon in cap.data.polygons:polygon.use_smooth=False
 # Dedicated F17 black sides and two carry grips, from exact side05.
 contour=material('F17 side press contour',(.28,.30,.31),.65,0);grip=material('F17 side grip recess',(.33,.36,.37),.7,0)
 for side in [-1,1]:
  for center in [-.270,-.090,.090,.270]:
   pts=[]
   for dy,dz,start,rr in [(.047-.018,.415-.018,0,.018),(-.047+.018,.415-.018,90,.018),(-.047+.044,-.415+.044,180,.044),(.047-.044,-.415+.044,270,.044)]:
    for i in range(17):
     a=math.radians(start+i*90/16);pts.append((side*.32504,center+dy+rr*math.cos(a),.485+dz+rr*math.sin(a)))
   line('F17SidePress',pts+[pts[0]],.00025,contour,body)
  for center in [-.270,.270]:
   pts=[(side*.32504,center+.031*math.cos(i*TAU/64),.275+.010*math.sin(i*TAU/64)) for i in range(65)];mesh('F17GripRecess',[(side*.32505,center,.275)]+pts,[(0,i+1,(i+1)%len(pts)+1) for i in range(len(pts))],grip,body);line('F17GripLip',pts,.0003,silver,body)
 result.update(control_profile='F17 right LED / small mechanical dial',physical_motion_verified=False,prototype_only=False,center_height_m=.510,door_radius_m=.288);return result
