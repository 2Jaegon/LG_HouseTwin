"""Own D646 28-body draft revised from exact gallery/guide. Hidden geometry is estimated."""
from pathlib import Path
import json,math
R=Path(__file__).resolve().parents[2];MODEL='D646GBB041';SKU=MODEL+'.CKOR';M=R/'models/lg/refrigerators'/SKU
BASE={b['name']:[b['lo'],b['hi']] for b in json.loads((M/'qa/baseline-cad.json').read_text('utf8'))['bodies']}
for name in ['Upper-1Frame','Upper-1Panel','Upper1Frame','Upper1Panel']:BASE[name][0][2]=910
for name in ['MiddleFrame','MiddlePanel']:BASE[name][1][2]=863
BASE['HandlePocket0'][0][2]=863;BASE['HandlePocket0'][1][2]=897
BASE['HandleLowerLip0'][0][2]=859;BASE['HandleLowerLip0'][1][2]=863
for side,sgn in [('-1',-1),('1',1)]:
 BASE['HingePlate0_'+side][0][2]=901;BASE['HingePlate0_'+side][1][2]=904
 BASE['HingePin0_'+side][0][2]=899;BASE['HingePin0_'+side][1][2]=906
 # Retain these legacy solids as lower drawer rail brackets/fasteners, not lower hinges.
 BASE['HingePlate1_'+side]=[[-408 if sgn<0 else 400,-230,540],[-400 if sgn<0 else 408,240,544]]
 BASE['HingePin1_'+side]=[[-406 if sgn<0 else 402,-222,536],[-402 if sgn<0 else 406,-218,540]]
CUTS={'BodyCase':[[[-421,-291,923],[421,318,1819]],[[-421,-291,626],[421,318,853]],[[-421,-291,44],[421,318,560]]]}
MATERIALS={
 'glass_face':[(.72,.696,.651),.16,0,0,1],
 'case':[(.025,.026,.029),.43,.08,0,1],
 'dark':[(.007,.009,.011),.38,.03,0,1],
 'liner':[(.86,.89,.90),.29,0,0,1],
 'glass':[(.68,.80,.83),.10,0,.35,.34],
 'clear':[(.35,.43,.47),.13,0,.25,.35],
 'bin_edge':[(.065,.085,.10),.24,.20,0,.65],
 'smoke':[(.19,.23,.26),.22,0,.13,.70],
 'metal':[(.46,.51,.53),.24,.72,0,1],
 'silver':[(.52,.57,.59),.24,.60,0,1],
 'light':[(.95,.98,1),.25,0,0,1]}
DOORS={
 'door_upper_left':dict(pivot_mm=[-418.5,-336.5,910],sign=-1,max_deg=110,official_max_deg=110,pose_deg=110,
   baseline=['Upper-1Frame','Upper-1Panel']),
 'door_upper_right':dict(pivot_mm=[418.5,-336.5,910],sign=1,max_deg=110,official_max_deg=110,pose_deg=110,
   baseline=['Upper1Frame','Upper1Panel'])}
for id,h in DOORS.items():h.update(parent=None,range_status='official upper refrigerator110 only',
 evidence=dict(max_category='official_spec',max_source='https://www.lge.co.kr/product/refrigerators/d646gbb041',pivot_category='visualization_estimate',path_verified=False,installation_eligible=False),
 visualization_motion=dict(inward_mm=28,forward_mm=24,law='inward*sin(pi*t/2), forward*sin(pi*t), t=angle/110; visualization estimate, not factory law',source='tools/modeling/d646_parts.py'))
DRAWERS={
 'drawer_middle':dict(travel_mm=380,pose_fraction=.55,official_travel_mm=None,parent=None,baseline=['MiddleFrame','MiddlePanel','HandlePocket0','HandleLowerLip0']),
 'drawer_lower':dict(travel_mm=390,pose_fraction=1,official_travel_mm=None,parent=None,baseline=['LowerFrame','LowerPanel','HandlePocket1','HandleLowerLip1']),
 'drawer_veg_left':dict(travel_mm=200,official_travel_mm=None,parent_door='door_upper_left',minimum_door_open_deg=90,parent=None,baseline=[]),
 'drawer_veg_right':dict(travel_mm=200,official_travel_mm=None,parent_door='door_upper_right',minimum_door_open_deg=90,parent=None,baseline=[]),
 'drawer_fresh_left':dict(travel_mm=170,official_travel_mm=None,parent_door='door_upper_left',minimum_door_open_deg=90,parent=None,baseline=[]),
 'drawer_fresh_right':dict(travel_mm=170,official_travel_mm=None,parent_door='door_upper_right',minimum_door_open_deg=90,parent=None,baseline=[]),
 'tray_lower':dict(travel_mm=180,official_travel_mm=None,parent='drawer_lower',minimum_parent_fraction=.5,baseline=[])}
for d in DRAWERS.values():d['travel_status']='visualization estimate; not actual runner length or guide400mm datum'
PARTS=[]
def add(id,lo,hi,material='liner',parent=None,exterior=False,bevel=0,**kw):
 PARTS.append(dict(id=id,lo=lo,hi=hi,material=material,parent=parent,scope='exterior' if exterior else 'interior',bevel_mm=bevel,**kw))
def xz(id,pts,y0,y1,mat,parent=None,exterior=False):
 add(id,[min(x for x,z in pts),y0,min(z for x,z in pts)],[max(x for x,z in pts),y1,max(z for x,z in pts)],mat,parent,exterior,shape='profile_xz',profile_mm=pts)
def bucket(id,x0,x1,y0,y1,z0,z1,parent,front='clear',body='liner',thick=7):
 add(id+'_floor',[x0,y0,z0],[x1,y1,z0+thick],body,parent,bevel=1)
 add(id+'_back',[x0,y1-thick,z0+thick],[x1,y1,z1],body,parent,bevel=1)
 add(id+'_front',[x0,y0,z0+thick],[x1,y0+thick,z1],front,parent,bevel=1)
 for side,a,b in [('left',x0,x0+thick),('right',x1-thick,x1)]:
  pts=[[y0,z0+thick],[y1,z0+thick],[y1,z1],[y0+22,z1],[y0,z1-15]]
  add(id+'_'+side,[a,y0,z0+thick],[b,y1,z1],body,parent,shape='profile_yz',profile_mm=pts,bevel=1)

# Fixed outer covers, guide-correct splits and curved grips.
add('top_main_cover',[-431,-287,1831],[431,310,1851],'case',exterior=True,bevel=2)
for x in [-390,-300,-210,210,300,390]:add('top_rib_'+str(x),[x,-200,1851],[x+4,230,1854],'dark',exterior=True)
for id,z,parent in [('middle',863,'drawer_middle'),('lower',573,'drawer_lower')]:
 pts=[[-452,z-4],[452,z-4],[452,z+22],[421,z+22],[350,z+7],[-350,z+7],[-421,z+22],[-452,z+22]]
 xz(id+'_sculpted_grip',pts,-354.5,-327,'dark',parent,True)
for s,x in [('left',-433),('right',411)]:
 add('upper_hinge_cover_'+s,[x,-348,900],[x+22,-301,908],'dark',exterior=True,bevel=2)
add('front_floor_plinth',[-433,-307,27],[433,-288,39],'dark',exterior=True)

for id,z0,z1 in [('upper',923,1819),('middle',626,853),('lower',44,560)]:
 add(id+'_back',[-421,309,z0],[421,318,z1],'liner',bevel=1)
 add(id+'_floor',[-421,-288.5,z0],[421,309,z0+7],'liner',bevel=1)
 add(id+'_ceiling',[-421,-288.5,z1-7],[421,309,z1],'liner',bevel=1)
 for side,x0,x1 in [('left',-421,-413),('right',413,421)]:add(id+'_'+side,[x0,-288.5,z0+7],[x1,309,z1-7],'liner',bevel=1)
add('upper_control_header',[-404,-270,1784],[404,-259,1812],'silver',bevel=1)
add('upper_display',[-64,-271.2,1791],[64,-270,1806],'dark')
add('top_light_diffuser',[-381,-225,1808],[381,202,1811],'light',bevel=1)
add('door_cooling_slot',[-380,-281,1775],[380,-275,1780],'dark')
add('UV_filter_body',[-42,297,1557],[42,309,1578],'silver',bevel=1)
add('UV_filter_grille',[-35,295.8,1563],[35,297,1572],'dark')
add('back_rack',[-8,299,1300],[8,308,1462],'silver')
for i in range(13):add('rack_slot_'+str(i),[-3,297.8,1308+i*11],[3,299,1312+i*11],'dark')

# Three shelf levels, right one-stage sliding section at the middle level.
for name,z in [('top',1606),('produce_cover',1238)]:
 add('shelf_'+name+'_glass',[-409,-148,z],[409,303,z+6],'glass',bevel=.5)
 add('shelf_'+name+'_front',[-410,-153,z-2],[410,-147,z+8],'silver',bevel=.8)
add('shelf_middle_left',[-409,-148,1446],[-5,303,1452],'glass',bevel=.5)
add('shelf_middle_left_front',[-410,-153,1444],[-5,-147,1454],'silver')
add('shelf_middle_right_rear',[5,58,1452],[409,303,1458],'glass',bevel=.5)
add('fold_shelf_glass',[5,-148,1444],[409,57,1450],'glass','fold_shelf',bevel=.5)
add('fold_shelf_front',[5,-153,1442],[410,-147,1452],'silver','fold_shelf')
for side,x in [('left',-411),('right',404)]:
 for z in [1230,1438,1598]:add('shelf_support_'+side+'_'+str(z),[x,-125,z],[x+7,290,z+6],'liner')
for side,x0,x1 in [('left',-408,-5),('right',5,408)]:
 for kind,z0,z1 in [('veg',1039,1230),('fresh',939,1029)]:
  parent='drawer_'+kind+'_'+side;bucket(kind+'_'+side,x0,x1,-143,293,z0,z1,parent,front='smoke' if kind=='veg' else 'silver',body='liner')
  add(kind+'_'+side+'_grip',[x0+15,-147,z1-11],[x1-15,-142,z1-5],'dark',parent,bevel=1)
 add('fresh_top_cover_'+side,[x0,-147,1032],[x1,300,1037],'glass')

for side,x0,x1 in [('left',-438,-20),('right',20,438)]:
 parent='door_upper_'+side
 add('door_'+side+'_white_liner',[max(x0,-409),-288.5,935],[min(x1,409),-279,1808],'liner',parent,bevel=3)
 for n,z in enumerate([1050,1370,1660]):
  bx0,bx1=max(x0+18,-409),min(x1-18,409)
  bucket('basket_'+side+'_'+str(n),bx0,bx1,-280,-164,z,z+98,parent,front='clear',body='clear',thick=4)
  add('basket_'+side+'_'+str(n)+'_rim',[bx0,-166,z+95],[bx1,-162,z+100],'bin_edge',parent)
  for x in [x0+30,x1-39]:add('basket_clip_'+side+'_'+str(n)+'_'+str(x),[x,-279,z+20],[x+9,-274,z+58],'liner',parent,bevel=1)
 # Seal rings and raised white channel edges follow the entire door.
 for mat,offset,t,y in [('dark',0,5,-292),('liner',7,4,-291.8)]:
  add('door_'+side+'_'+mat+'_top',[x0-offset,y,1834],[x1+offset,y+3,1834+t],mat,parent)
  add('door_'+side+'_'+mat+'_bottom',[x0-offset,y,919],[x1+offset,y+3,919+t],mat,parent)
  for edge,x in [('L',x0-offset),('R',x1+offset-t)]:add('door_'+side+'_'+mat+'_'+edge,[x,y,924],[x+t,y+3,1834],mat,parent)
add('cold_mullion',[-9,-288,935],[9,-280,1807],'liner','mullion_fold',bevel=1)
add('cold_mullion_seal',[-2,-290,935],[2,-288,1807],'dark','mullion_fold')

bucket('middle_basket',-407,407,-274,283,642,844,'drawer_middle',front='liner')
add('middle_divider',[-238,-261,650],[-232,273,842],'clear','drawer_middle',bevel=1)
bucket('lower_basket',-407,407,-273,282,65,394,'drawer_lower',front='liner')
add('lower_divider',[-4,-262,75],[4,271,393],'liner','drawer_lower',bevel=1)
bucket('lower_upper_tray',-395,395,-264,267,410,543,'tray_lower',front='clear')
add('lower_tray_divider',[-3,-251,418],[3,255,538],'liner','tray_lower')
add('ice_tray',[-342,76,545],[-196,242,551],'clear','tray_lower')
for side,a,b in [('left',-416,-409),('right',409,416)]:
 for name,z,parent in [('middle',635,'drawer_middle'),('lower',76,'drawer_lower')]:
  add('rail_'+name+'_'+side+'_fixed',[a,-254,z],[b,281,z+13],'metal')
  ra,rb=(-411,-408) if side=='left' else (408,411)
  add('rail_'+name+'_'+side+'_moving',[ra,-270,z+14],[rb,270,z+25],'silver',parent)
  for k,y in enumerate([-215,-40,170]):add('rail_fastener_'+name+'_'+side+'_'+str(k),[a-1,y,z+3],[b+1,y+5,z+8],'dark')
for name,z in [('middle',839),('lower',549)]:add(name+'_light',[-310,175,z],[310,180,z+4],'light')

def base_material(id):
 if id.endswith('Panel'):return 'glass_face'
 if id=='BodyCase' or id=='TopCap' or id.startswith('RearCarry'):return 'case'
 if id.startswith('Hinge'):return 'metal'
 return 'dark'

def hinge_pose(id,deg):
 h=DOORS[id];t=max(0,min(deg,h['max_deg']))/h['max_deg'];x,y,z=h['pivot_mm'];inward=h['visualization_motion']['inward_mm']*math.sin(math.pi*t/2);forward=h['visualization_motion']['forward_mm']*math.sin(math.pi*t)
 return [x-h['sign']*inward,y-forward,z],h['sign']*math.radians(deg)
