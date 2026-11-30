"""Photo-reconstructed internal geometry in CAD mm. Not manufacturer CAD.
Shared box primitives keep the editable Fusion and Blender revision in agreement.
"""
PARTS=[]
def add(id,lo,hi,mat='liner',parent=None,bevel=.8):
    PARTS.append(dict(id=id,lo=lo,hi=hi,material=mat,parent=parent,bevel_mm=bevel))
def bin(id,x0,x1,y0,y1,z,h,parent,mat='smoke',th=3):
    add(id+'_bottom',[x0,y0,z],[x1,y1,z+th],mat,parent)
    add(id+'_front',[x0,y0,z],[x1,y0+th,z+h],mat,parent)
    add(id+'_back',[x0,y1-th,z],[x1,y1,z+h],mat,parent)
    add(id+'_left',[x0,y0,z],[x0+th,y1,z+h],mat,parent)
    add(id+'_right',[x1-th,y0,z],[x1,y1,z+h],mat,parent)
    add(id+'_rim',[x0,y0-1,z+h-4],[x1,y0+5,z+h+1],'metal',parent,.5)

CAVITIES=[([-414,-355,885],[414,280,1808]),([-414,-355,65],[-20,280,800]),([20,-355,65],[414,280,800])]
DOORS={
 'door_upper_left':{'pivot_mm':[-455.5,-288.5,860],'sign':-1,'pose_deg':110,'min_deg':0,'max_deg':110,'official_max_deg':110,'range_status':'official_product_spec_refrigerator_compartment','baseline':['Upper-1Frame','Upper-1Panel']},
 'door_upper_right':{'pivot_mm':[455.5,-288.5,860],'sign':1,'pose_deg':110,'min_deg':0,'max_deg':110,'official_max_deg':110,'range_status':'official_product_spec_refrigerator_compartment','baseline':['Upper1Frame','Upper1Panel','knockon_glass']},
 'door_lower_left':{'pivot_mm':[-455.5,-288.5,27],'sign':-1,'pose_deg':110,'min_deg':0,'max_deg':110,'official_max_deg':None,'range_status':'provisional_software_cap_not_confirmed_freezer_maximum','baseline':['Lower-1Frame','Lower-1Panel']},
 'door_lower_right':{'pivot_mm':[455.5,-288.5,27],'sign':1,'pose_deg':110,'min_deg':0,'max_deg':110,'official_max_deg':None,'range_status':'provisional_software_cap_not_confirmed_freezer_maximum','baseline':['Lower1Frame','Lower1Panel']}}
from g646_hinge_motion import decorate_hinges
DOORS=decorate_hinges(DOORS)
MOTION_CONTRACT={'glb_axis':'Y','blender_axis':'Z','rotation_sign_preserved':True,'input':'absolute degrees','clamp':True,'accumulate_rotation':False,'upper_range':'official 0..110','lower_range':'provisional software 0..110, official maximum unknown','official_spec_source':'https://www.lge.co.kr/product/refrigerators/g646gbb341','motion_path':'G646 guide-constrained virtual two-axis path; both translation and rotation are serialized','virtual_axis_dimensions_official':False,'installation_family':'fit_max_2026_g646'}
DRAWERS={}
# Open upper liner, front flange and rounded-looking separate edge strips.
for id,lo,hi in [
 ('upper_back',[-414,274,885],[414,282,1808]),
 ('upper_left_wall',[-414,-288,885],[-404,282,1808]),
 ('upper_right_wall',[404,-288,885],[414,282,1808]),
 ('upper_floor',[-414,-288,876],[414,282,887]),
 ('upper_ceiling',[-414,-288,1798],[414,282,1808]),
 ('upper_left_flange',[-440,-291,873],[-414,-278,1830]),
 ('upper_right_flange',[414,-291,873],[440,-278,1830]),
 ('upper_top_flange',[-440,-291,1808],[440,-278,1830])]: add(id,lo,hi)
for side,x0,x1 in [('left',-414,-20),('right',20,414)]:
 for id,lo,hi in [
  ('back',[x0,273,65],[x1,281,800]),('leftwall',[x0,-288,65],[x0+8,281,800]),
  ('rightwall',[x1-8,-288,65],[x1,281,800]),('floor',[x0,-288,58],[x1,281,68]),
  ('ceiling',[x0,-288,791],[x1,281,801])]: add('freezer_'+side+'_'+id,lo,hi)
 for i in range(15):
  cx=x0+35+i*21
  add(f'freezer_{side}_vent_{i}',[cx,270,748],[cx+8,272,782],'vent',None,.3)
# Upper shelf planes, polished front edging and recessed support rails.
for i,z in enumerate([1410,1575]):
 add(f'shelf_{i}_glass',[-400,-157,z],[400,265,z+6],'glass')
 add(f'shelf_{i}_front',[-400,-164,z-3],[400,-153,z+7],'metal')
 for side,x in [('left',-402),('right',394)]:
  add(f'shelf_{i}_{side}_support',[x,-160,z-9],[x+8,267,z],'liner')
# Lower upper-compartment storage: 2 deep + 2 shallow drawers.
for side,x0,x1 in [('left',-397,-4),('right',4,397)]:
 for tier,z,h in [('produce',1030,182),('fresh',899,112)]:
  id=f'drawer_upper_{side}_{tier}'
  DRAWERS[id]={'travel_mm':220,'minimum_door_open_deg':85,'source':'03 + manual pp19; estimated travel'}
  bin(id,x0,x1,-151,253,z,h,id)
  add(id+'_handle',[x0+34,-158,z+h-18],[x1-34,-149,z+h-8],'handle',id)
  add(id+'_ledge',[x0,-157,z+h+4],[x1,260,z+h+10],'glass')
# Lower storage: three open bins per side; each separately pullable.
for side,x0,x1 in [('left',-400,-34),('right',34,400)]:
 for i,(z,h) in enumerate([(82,258),(370,181),(573,180)]):
  id=f'drawer_freezer_{side}_{i+1}'
  DRAWERS[id]={'travel_mm':260,'minimum_door_open_deg':85,'source':'05 + manual p20; estimated travel'}
  bin(id,x0,x1,-260,251,z,h,id,'frosted',4)
  add(id+'_handle',[x0+38,-266,z+h-20],[x1-38,-257,z+h-7],'handle',id)
  if i<2: add(id+'_runner',[x0,-263,z+h+12],[x1,255,z+h+19],'metal')
# Inner liners, separate flexible gasket borders and upper baskets.
for id,d in DOORS.items():
 left=id.endswith('left'); upper='upper' in id
 x0,x1=(-440,-18) if left else (18,440)
 z0,z1=(878,1830) if upper else (44,795)
 if id=='door_upper_right':
  for n,a,b in [('left',[x0,-288,z0],[84,-278,z1]),('right',[376,-288,z0],[x1,-278,z1]),('bottom',[84,-288,z0],[376,-278,989]),('top',[84,-288,1732],[376,-278,z1])]: add(id+'_liner_'+n,a,b,'liner',id)
 else: add(id+'_liner',[x0,-288,z0],[x1,-278,z1],'liner',id)
 for n,a,b in [('left',[x0-3,-294,z0],[x0+3,-286,z1]),('right',[x1-3,-294,z0],[x1+3,-286,z1]),('bottom',[x0,-294,z0],[x1,-286,z0+6]),('top',[x0,-294,z1-6],[x1,-286,z1])]: add(id+'_gasket_'+n,a,b,'gasket',id,1.6)
 if upper:
  bx0,bx1=(-404,-50) if left else (50,404)
  for i,(z,h) in enumerate([(1045,96),(1400,100),(1650,112)]):
   bin(f'basket_{id}_{i+1}',bx0,bx1,-273,-170,z,h,id,'basket',3)
  for x in [bx0-6,bx1+1]: add(id+f'_basket_rail_{x}',[x,-277,1030],[x+5,-267,1770],'liner',id)
 else:
  for i,z in enumerate([250,450,650]): add(id+f'_rib_{i}',[x0+15,-278,z],[x1-15,-272,z+8],'liner',id,3)
# Folding cold-air mullion: source confirms function, fold trajectory estimated.
add('cold_air_mullion',[-9,-291,887],[7,-265,1818],'gasket','mullion_fold',2)
add('mullion_face',[-7,-294,895],[5,-290,1810],'metal','mullion_fold',1)
# Rear feature plate, UV vent, digital control and lighting bar.
add('rear_fan_plate',[-85,265,1360],[85,274,1590],'liner')
add('rear_uv_panel',[-53,261,1510],[53,265,1531],'handle')
for i in range(6): add(f'rear_uv_slot_{i}',[-42+i*14,259,1518],[-34+i*14,261,1522],'vent',None,.3)
add('rear_vertical_duct',[-17,260,1237],[17,272,1400],'metal')
for i in range(9): add(f'rear_duct_slot_{i}',[-9,258,1250+i*14],[9,260,1253+i*14],'vent',None,.3)
add('upper_ceiling_light',[-360,-266,1792],[360,-245,1799],'lamp')
add('upper_top_vent',[-350,260,1738],[350,272,1770],'liner')
for i in range(25): add(f'upper_vent_slot_{i}',[-332+i*27,258,1749],[-315+i*27,260,1753],'vent',None,.3)
add('inner_control_face',[390,-269,1170],[403,-245,1355],'handle')
add('inner_control_screen',[389,-270,1280],[404,-268,1326],'screen')
# Small manual ice tray shown in left top freezer gallery; no invented dispenser.
bin('ice_tray',-382,-239,-240,-140,664,40,'drawer_freezer_left_3','liner',2)
for i in range(5): add(f'ice_tray_division_{i}',[-375+i*26,-235,668],[-373+i*26,-145,696],'liner','drawer_freezer_left_3',.5)

from g646_detail_specs import refine_parts
PARTS=refine_parts(PARTS)
