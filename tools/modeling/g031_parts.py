"""G031 own22-body source; gallery-observed layout, explicitly estimated internals/path."""
from pathlib import Path
import json,math
R=Path(__file__).resolve().parents[2];MODEL='G646GBB031';SKU=MODEL+'.AKOR';M=R/'models/lg/refrigerators'/SKU
BASE={b['name']:[b['lo'],b['hi']] for b in json.loads((M/'qa/baseline-cad.json').read_text('utf8'))['bodies']}
CUTS={'BodyCase':[[[-421,-291,915],[421,318,1819]],[[-421,-291,50],[-16,318,846]],[[16,-291,50],[421,318,846]]]}
MATERIALS={'glass_face':[(.72,.696,.651),.16,0,0,1],'case':[(.025,.026,.029),.43,.08,0,1],
 'dark':[(.007,.009,.011),.38,.03,0,1],'liner':[(.86,.89,.90),.29,0,0,1],
 'glass':[(.68,.80,.83),.10,0,.35,.34],'clear':[(.35,.43,.47),.13,0,.25,.35],
 'bin_edge':[(.065,.085,.10),.24,.20,0,.65],'smoke':[(.19,.23,.26),.22,0,.13,.70],
 'metal':[(.46,.51,.53),.24,.72,0,1],'silver':[(.52,.57,.59),.24,.60,0,1],
 'metal_fresh':[(.43,.46,.46),.32,.65,0,1],'frosted':[(.65,.73,.77),.23,0,.10,.85],
 'light':[(.95,.98,1),.25,0,0,1]}
DOORS={}
for tier,z in [('upper',902),('lower',27)]:
 for side,sgn,prefix in [('left',-1,tier.capitalize()+'-1'),('right',1,tier.capitalize()+'1')]:
  official=110 if tier=='upper' else None
  DOORS['door_'+tier+'_'+side]=dict(pivot_mm=[sgn*418.5,-336.5,z],sign=sgn,max_deg=110,official_max_deg=official,pose_deg=110,baseline=[prefix+'Frame',prefix+'Panel'],parent=None,
   range_status='official upper refrigerator110 only' if official else 'visualization temporary110; official freezer maximum unconfirmed',
   evidence=dict(max_category='official_spec' if official else 'visualization_estimate',max_source='https://www.lge.co.kr/product/refrigerators/g646gbb031' if official else None,pivot_category='visualization_estimate',path_verified=False,installation_eligible=False),
   visualization_motion=dict(inward_mm=28,forward_mm=24,law='inward*sin(pi*t/2), forward*sin(pi*t), t=angle/110; visualization estimate, not factory law',source='tools/modeling/g031_parts.py'))
DRAWERS={}
for side in ['left','right']:
 for kind,travel in [('veg',200),('fresh',170)]:
  DRAWERS['drawer_'+kind+'_'+side]=dict(travel_mm=travel,official_travel_mm=None,parent_door='door_upper_'+side,minimum_door_open_deg=90,parent=None,baseline=[])
 for n in range(1,4):
  DRAWERS['drawer_freezer_'+side+'_'+str(n)]=dict(travel_mm=260,official_travel_mm=None,parent_door='door_lower_'+side,minimum_door_open_deg=90,parent=None,baseline=[])
for d in DRAWERS.values():d['travel_status']='visualization estimate; not measured runner length';d['interlock_status']='visualization handling guard, not manufacturer clearance rule'
PARTS=[]
def add(id,lo,hi,material='liner',parent=None,exterior=False,bevel=0,**kw):
 PARTS.append(dict(id=id,lo=lo,hi=hi,material=material,parent=parent,scope='exterior' if exterior else 'interior',bevel_mm=bevel,**kw))
def xz(id,pts,y0,y1,mat,parent=None,exterior=False):
 add(id,[min(x for x,z in pts),y0,min(z for x,z in pts)],[max(x for x,z in pts),y1,max(z for x,z in pts)],mat,parent,exterior,shape='profile_xz',profile_mm=pts)
def bucket(id,x0,x1,y0,y1,z0,z1,parent,front='clear',body='liner',thick=7,front_height=None):
 add(id+'_floor',[x0,y0,z0],[x1,y1,z0+thick],body,parent,bevel=1)
 add(id+'_back',[x0,y1-thick,z0+thick],[x1,y1,z1],body,parent,bevel=1)
 top=z1 if front_height is None else z0+front_height
 xz(id+'_front',[[x0,z0+thick],[x1,z0+thick],[x1,top-8],[x1-10,top],[x0+10,top],[x0,top-8]],y0,y0+thick,front,parent)
 for side,a,b in [('left',x0,x0+thick),('right',x1-thick,x1)]:
  pts=[[y0,z0+thick],[y1,z0+thick],[y1,z1],[y0+22,z1],[y0,top-8]]
  add(id+'_'+side,[a,y0,z0+thick],[b,y1,z1],body,parent,shape='profile_yz',profile_mm=pts,bevel=1)
add('top_main_cover',[-431,-287,1831],[431,310,1851],'case',exterior=True,bevel=2)
for x in [-390,-300,-210,210,300,390]:add('top_rib_'+str(x),[x,-200,1851],[x+4,230,1854],'dark',exterior=True)
for side,x in [('left',-433),('right',411)]:add('upper_hinge_cover_'+side,[x,-348,888],[x+22,-301,900],'dark',exterior=True,bevel=2)
for tier,z in [('upper',902),('lower',856)]:
 for side,x0,x1 in [('left',-397,-35),('right',35,397)]:
  add('grip_recess_'+tier+'_'+side,[x0,-348,z],[x1,-327,z+4],'dark','door_'+tier+'_'+side,True,bevel=1)
add('front_floor_plinth',[-433,-307,27],[433,-288,39],'dark',exterior=True)

def cavity(id,x0,x1,z0,z1,back='liner'):
 add(id+'_back',[x0,309,z0],[x1,318,z1],back,bevel=1)
 add(id+'_floor',[x0,-288.5,z0],[x1,309,z0+7],'liner',bevel=1)
 add(id+'_ceiling',[x0,-288.5,z1-7],[x1,309,z1],'liner',bevel=1)
 for side,a,b in [('left',x0,x0+8),('right',x1-8,x1)]:add(id+'_'+side,[a,-288.5,z0+7],[b,309,z1-7],'liner',bevel=1)
cavity('upper',-421,421,915,1819,'metal_fresh')
for side,x0,x1 in [('left',-421,-16),('right',16,421)]:cavity('freezer_'+side,x0,x1,50,846)
add('upper_control_header',[-404,-270,1784],[404,-259,1812],'silver',bevel=1)
add('upper_display',[-64,-271.2,1791],[64,-270,1806],'dark')
add('top_light_diffuser',[-381,-225,1808],[381,202,1811],'light',bevel=1)
add('door_cooling_slot',[-380,-281,1775],[380,-275,1780],'dark')
add('UV_filter_body',[-42,297,1557],[42,309,1578],'silver',bevel=1)
add('UV_filter_grille',[-35,295.8,1563],[35,297,1572],'dark')
add('back_rack',[-8,299,1300],[8,308,1462],'silver')
for i in range(13):add('rack_slot_'+str(i),[-3,297.8,1308+i*11],[3,299,1312+i*11],'dark')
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
  parent='drawer_'+kind+'_'+side;bucket(kind+'_'+side,x0,x1,-143,293,z0,z1,parent,front='smoke' if kind=='veg' else 'silver')
  add(kind+'_'+side+'_grip',[x0+15,-147,z1-11],[x1-15,-142,z1-5],'dark',parent,bevel=1)
 add('fresh_top_cover_'+side,[x0,-147,1032],[x1,300,1037],'glass')

for side,x0,x1 in [('left',-438,-20),('right',20,438)]:
 parent='door_upper_'+side
 add('door_'+side+'_white_liner',[max(x0,-409),-288.5,935],[min(x1,409),-279,1808],'liner',parent,bevel=3)
 for n,z in enumerate([1050,1370,1660]):
  bx0,bx1=max(x0+18,-409),min(x1-18,409);bucket('basket_'+side+'_'+str(n),bx0,bx1,-280,-164,z,z+98,parent,front='clear',body='clear',thick=4)
  add('basket_'+side+'_'+str(n)+'_rim',[bx0,-166,z+95],[bx1,-162,z+100],'bin_edge',parent)
  for x in [x0+30,x1-39]:add('basket_clip_'+side+'_'+str(n)+'_'+str(x),[x,-279,z+20],[x+9,-274,z+58],'liner',parent,bevel=1)
for tier,z0,z1 in [('upper',919,1834),('lower',53,839)]:
 for side,x0,x1 in [('left',-438,-20),('right',20,438)]:
  parent='door_'+tier+'_'+side
  for mat,off,t,y in [('dark',0,5,-292),('liner',7,4,-291.8)]:
   for edge,z in [('top',z1),('bottom',z0)]:add(tier+'_'+side+'_'+mat+'_'+edge,[x0-off,y,z],[x1+off,y+3,z+t],mat,parent)
   for edge,x in [('L',x0-off),('R',x1+off-t)]:add(tier+'_'+side+'_'+mat+'_'+edge,[x,y,z0+5],[x+t,y+3,z1],mat,parent)
add('cold_mullion',[-9,-288,935],[9,-280,1807],'liner','mullion_fold',bevel=1)
add('cold_mullion_seal',[-2,-290,935],[2,-288,1807],'dark','mullion_fold')
for side,x0,x1 in [('left',-408,-32),('right',32,408)]:
 parent='door_lower_'+side
 add('freezer_door_'+side+'_liner',[x0,-288.5,64],[x1,-279,834],'liner',parent,bevel=3)
 for n,z in enumerate([270,520,765]):add('freezer_door_'+side+'_rib_'+str(n),[x0+12,-279,z],[x1-12,-274,z+5],'liner',parent,bevel=1)
 for n,z0,z1,fh in [(1,622,807,104),(2,379,601,180),(3,68,357,243)]:
  id='freezer_'+side+'_'+str(n);p='drawer_'+id
  bucket(id,x0,x1,-260,293,z0,z1,p,front='frosted',body='clear',front_height=fh)
  add(id+'_front_grip',[x0+10,-264,z0+fh-12],[x1-10,-259,z0+fh-6],'silver',p,bevel=1)
 for n in range(9):
  x=x0+27+n*37;add('freezer_vent_'+side+'_'+str(n),[x,306,812],[x+4,309,835],'dark')
 add('freezer_light_'+side,[x0+30,160,836],[x1-30,220,839],'light')
# A removable open ice tray, not an automatic ice maker.
bucket('ice_tray',-369,-192,88,251,743,773,'drawer_freezer_left_1',front='liner',body='liner',thick=3)
for n in range(1,6):add('ice_cell_x_'+str(n),[-369+n*29,91,746],[-367+n*29,248,770],'liner','drawer_freezer_left_1')
add('ice_cell_cross',[-366,168,746],[-195,171,770],'liner','drawer_freezer_left_1')
def base_material(id):
 if id.endswith('Panel'):return 'glass_face'
 if id=='BodyCase' or id=='TopCap' or id.startswith('RearCarry'):return 'case'
 if id.startswith('Hinge'):return 'metal'
 return 'dark'
def hinge_pose(id,deg):
 h=DOORS[id];deg=max(0,min(deg,h['max_deg']));t=deg/h['max_deg'];x,y,z=h['pivot_mm'];inward=h['visualization_motion']['inward_mm']*math.sin(math.pi*t/2);forward=h['visualization_motion']['forward_mm']*math.sin(math.pi*t)
 return [x-h['sign']*inward,y-forward,z],h['sign']*math.radians(deg)
