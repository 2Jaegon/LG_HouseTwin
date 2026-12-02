"""T876MEE1H1 only: own b91 source + exact gallery03/05/06, manual Type1.
Nominal mm/Z-up/-Y-front. Hidden profiles/pivots are reconstruction estimates.
"""
from pathlib import Path
import json,math
R=Path(__file__).resolve().parents[2];SKU='T876MEE1H1.CKOR';MODEL='T876MEE1H1';M=R/'models/lg/refrigerators'/SKU
BASE={p['name']:[p['lo'],p['hi']] for p in json.loads((M/'qa/baseline-cad.json').read_text('utf8'))['bodies']}
for id in BASE:
 if id.endswith('DoorBack'):BASE[id][1][1]=-360
PARTS=[];DOORS={};DRAWERS={};CUTS={'BodyCaseReused':[[[-418,-500,874],[418,418,1740]],[[-418,-500,48],[-12,418,789]],[[12,-500,48],[418,418,789]]]}
for side,sign in [('left',-1),('right',1)]:
 prefix=side.title();x0,x1=(-455,-5) if sign<0 else (5,455)
 for tier,z0,z1 in [('upper',859,1787),('lower',25,807)]:
  id=f'door_{tier}_{side}';names=[prefix+tier.title()+'Seal',prefix+tier.title()+'DoorBack']
  if not (tier=='upper' and side=='right'):names+=[prefix+tier.title()+'Panel',prefix+'Grip'+('Upper' if tier=='upper' else 'Lower')+'Lip']
  DOORS[id]=dict(pivot_mm=[sign*430,-441,z0],parent=None,sign=sign,max_deg=135,pose_deg=135 if tier=='upper' else 110,official_max_deg=135 if tier=='upper' else None,range_status='official refrigerator compartment135' if tier=='upper' else 'temporary135 software cap; manufacturer maximum unconfirmed',baseline=names)
  CUTS[prefix+tier.title()+'Seal']=[[[x0+12,-500,z0+12],[x1-12,-300,z1-12]]]
DOORS['door_magic_right']=dict(pivot_mm=[448,-453,859],parent='door_upper_right',sign=1,max_deg=110,pose_deg=100,official_max_deg=None,range_status='temporary110 software cap; manufacturer maximum unconfirmed',baseline=['RightUpperPanel','RightGripUpperLip','MagicSpaceLever'])
CUTS['RightUpperDoorBack']=[[[29,-500,886],[426,-300,1742]]]
def add(id,lo,hi,mat='liner',parent=None,bevel=.4,scope='interior'):
 p=dict(id=id,lo=lo,hi=hi,material=mat,parent=parent,bevel_mm=bevel,scope=scope);PARTS.append(p);return p
def ring(id,x0,x1,z0,z1,y0,y1,th,mat,parent=None):
 for name,a,b in [('left',[x0,y0,z0],[x0+th,y1,z1]),('right',[x1-th,y0,z0],[x1,y1,z1]),('bottom',[x0,y0,z0],[x1,y1,z0+th]),('top',[x0,y0,z1-th],[x1,y1,z1])]:add(id+'_'+name,a,b,mat,parent)
def round_xz(x0,x1,z0,z1,rad):
 points=[]
 for x,z,a in [(x1-rad,z1-rad,0),(x0+rad,z1-rad,math.pi/2),(x0+rad,z0+rad,math.pi),(x1-rad,z0+rad,3*math.pi/2)]:points += [[x+rad*math.cos(a+i*math.pi/8),z+rad*math.sin(a+i*math.pi/8)] for i in range(5)]
 return points
def bin(id,x0,x1,y0,y1,z,h,parent,mat='clear_bin'):
 add(id+'_floor',[x0,y0,z],[x1,y1,z+3],mat,parent)
 for end,y in [('front',y0),('back',y1-3)]:
  p=add(id+'_'+end,[x0,y,z],[x1,y+3,z+h],mat,parent,.15);p.update(shape='profile_xz',profile_mm=round_xz(x0,x1,z,z+h,5))
 for end,x in [('left',x0),('right',x1-3)]:
  p=add(id+'_'+end,[x,y0,z],[x+3,y1,z+h],mat,parent,.15);p.update(shape='profile_yz',profile_mm=[[y0,z],[y1,z],[y1,z+h],[y0+16,z+h],[y0,z+h-16]])
 add(id+'_front_rim',[x0,y0-2,z+h-6],[x1,y0+5,z+h+1],'edge',parent,.6)
add('upper_control_header',[-418,-352,1740],[418,-340,1774],'screen',None,.6,'exterior')
add('right_portal_latch',[21,-421,877],[39,-413,898],'dark','door_upper_right',.5,'exterior')
for id,a,b in [('back',[-416,414,878],[416,426,1739]),('left',[-430,-330,871],[-416,426,1740]),('right',[416,-330,871],[430,426,1740]),('floor',[-418,-330,869],[418,426,880]),('ceiling',[-418,-330,1737],[418,426,1745])]:add('upper_'+id,a,b)
add('top_LED',[-315,-260,1734],[315,-225,1739],'light')
add('upper_filter',[-100,403,1538],[100,413,1625],'liner')
add('upper_cold_return',[-300,404,1644],[300,414,1655],'liner')
for i in range(17):add('upper_vent_'+str(i),[-275+i*32,402,1646],[-257+i*32,405,1649],'dark',None,.1)
for side,x0,x1 in [('left',-416,-17),('right',17,416)]:
 for id,a,b in [('back',[x0,414,50],[x1,426,788]),('left',[x0-10,-330,48],[x0,426,789]),('right',[x1,-330,48],[x1+10,426,789]),('floor',[x0,-330,44],[x1,426,54]),('ceiling',[x0,-330,784],[x1,426,795])]:add('freezer_'+side+'_'+id,a,b)
 add('freezer_'+side+'_LED',[x0+60,-260,781],[x1-60,-215,786],'light')
 for i in range(13):add('freezer_'+side+'_vent_'+str(i),[x0+42+i*23,409,736],[x0+49+i*23,413,762],'dark',None,.1)
 for i,(z,h) in enumerate([(70,190),(336,174),(584,140)]):
  id=f'drawer_freezer_{side}_{i+1}';DRAWERS[id]=dict(parent_door='door_lower_'+side,travel_mm=280,minimum_door_open_deg=90,travel_status='temporary photo estimate; not factory runner length')
  bin(id,x0+15,x1-15,-176,395,z,h,id);add(id+'_handle',[x0+15,-187,z+h-23],[x1-15,-174,z+h-8],'liner',id)
for side,x0,x1 in [('left',-401,-5),('right',5,401)]:
 for i,z in enumerate([1274,1478]):
  parent='fold_rear' if side=='right' and i==1 else None
  if parent:
   add('fold_front_glass',[x0,-184,z],[x1,78,z+6],'glass','fold_front',.25)
   add('fold_rear_glass',[x0,78,z],[x1,389,z+6],'glass',parent,.25)
   add('fold_front_grip',[x0,-191,z-4],[x1,-181,z+8],'edge','fold_front')
  else:add('shelf_'+side+'_'+str(i),[x0,-184,z],[x1,389,z+6],'glass');add('shelf_'+side+'_'+str(i)+'_grip',[x0,-191,z-4],[x1,-181,z+8],'edge')
  for x in [x0,x1-5]:add('shelf_support_'+side+str(i)+'_'+str(x),[x,-186,z-10],[x+5,394,z],'metal')
 id='drawer_veg_'+side;DRAWERS[id]=dict(parent_door='door_upper_'+side,travel_mm=265,minimum_door_open_deg=90,travel_status='temporary photo estimate')
 bin(id,x0,x1,-174,390,892,193,id);add(id+'_handle',[x0+10,-186,1062],[x1-10,-172,1077],'liner',id)
 add(id+'_lid',[x0,-180,1090],[x1,391,1096],'glass')
bin('fresh_tray',-380,-190,-170,150,1388,65,None);add('fresh_tray_handle',[-380,-180,1434],[-190,-169,1444],'edge')
# Inner full-door carrier and outer MagicSpace face are distinct on the right.
for side,sign in [('left',-1),('right',1)]:
 x0,x1=(-448,-14) if sign<0 else (14,448);main='door_upper_'+side;lower='door_lower_'+side
 if side=='right':ring('magic_carrier',x0,x1,887,1742,-412,-355,18,'liner',main);ring('magic_outer_back',x0,x1,870,1776,-417,-410,8,'liner','door_magic_right')
 else:add('upper_left_door_liner',[x0,-359,886],[x1,-355,1738],'liner',main,.8)
 add('lower_'+side+'_door_liner',[x0,-359,45],[x1,-355,788],'liner',lower,.8)
 bx0,bx1=(-401,-42) if sign<0 else (42,401)
 for i,(z,h) in enumerate([(930,100),(1280,110),(1570,105)]):bin('basket_upper_'+side+'_'+str(i+1),bx0,bx1,-339,-235,z,h,main)
 for i,(z,h) in enumerate([(75,85),(331,85),(584,85)]):bin('basket_lower_'+side+'_'+str(i+1),bx0 if side=='left' else 78,bx1 if side=='right' else -78,-333,-241,z,h,lower)
ring('magic_inner_seal',30,430,895,1735,-416,-412,4,'gasket','door_upper_right')
add('mullion_white',[-15,-350,889],[-5,-334,1735],'liner','mullion_fold')
add('mullion_rubber',[-18,-353,889],[-15,-334,1735],'gasket','mullion_fold')
for side,x in [('left',-6),('right',1)]:add('shelf_center_support_'+side,[x,300,1210],[x+5,402,1510],'metal')
MATERIALS={'face':([.72,.704,.666],.35,.15,0,1),'case':([.022,.026,.031],.5,.1,0,1),'liner':([.82,.85,.86],.3,0,0,1),'glass':([.70,.79,.82],.1,0,.4,.32),'clear_bin':([.58,.67,.71],.12,0,.1,.22),'edge':([.22,.28,.31],.23,.3,0,.55),'metal':([.36,.40,.44],.28,.7,0,1),'gasket':([.045,.05,.055],.7,0,0,1),'dark':([.008,.012,.016],.6,0,0,1),'screen':([.018,.022,.026],.2,0,0,1),'light':([.9,.97,1],.3,0,0,1)}
def base_material(id):
 return 'face' if id.endswith('Panel') else 'gasket' if id.endswith('Seal') else 'dark' if id.startswith('Foot') or 'GripBack' in id or 'Lever' in id else 'metal' if 'Hinge' in id and 'Cover' not in id else 'case'
for p in PARTS:assert all(a<b for a,b in zip(p['lo'],p['hi'])),p['id']
