"""M876-only photo reconstruction in mm; shared CAD/Blender part specification.
Exact envelope and upper135deg are official. Other coordinates/ranges are estimates.
"""
PARTS=[]
def add(id,lo,hi,mat='liner',parent=None,bevel=.8):PARTS.append(dict(id=id,lo=lo,hi=hi,material=mat,parent=parent,bevel_mm=bevel))
def ring(id,x0,x1,z0,z1,y0,y1,th,mat,parent=None):
 for side,lo,hi in [('left',[x0,y0,z0],[x0+th,y1,z1]),('right',[x1-th,y0,z0],[x1,y1,z1]),('bottom',[x0,y0,z0],[x1,y1,z0+th]),('top',[x0,y0,z1-th],[x1,y1,z1])]:add(id+'_'+side,lo,hi,mat,parent)
def bin(id,x0,x1,y0,y1,z,h,parent,mat='clear_bin',th=3):
 for side,lo,hi in [('bottom',[x0,y0,z],[x1,y1,z+th]),('front',[x0,y0,z],[x1,y0+th,z+h]),('back',[x0,y1-th,z],[x1,y1,z+h]),('left',[x0,y0,z],[x0+th,y1,z+h]),('right',[x1-th,y0,z],[x1,y1,z+h])]:add(id+'_'+side,lo,hi,mat,parent)
 add(id+'_rim',[x0,y0-2,z+h-5],[x1,y0+5,z+h+1],'metal',parent,.5)
DOORS={}
for side,sign in [('left',-1),('right',1)]:
 for tier,z in [('upper',857),('lower',27)]:
  id='door_'+tier+'_'+side;prefix=('Upper' if tier=='upper' else 'Lower')+('-1' if sign<0 else '1')
  DOORS[id]={'pivot_mm':[sign*418.5,-441,z],'parent':None,'sign':sign,'max_deg':135,'pose_deg':135 if tier=='upper' else 110,'official_max_deg':135 if tier=='upper' else None,'range_status':'official_refrigerator_compartment' if tier=='upper' else 'temporary135_software_viewing_cap_not_official_stop','baseline':[prefix+'Frame']+([prefix+'Panel'] if tier=='lower' else [])}
 id='door_magic_'+side
 DOORS[id]={'pivot_mm':[sign*448,-453,857],'parent':'door_upper_'+side,'sign':sign,'max_deg':110,'pose_deg':100,'official_max_deg':None,'range_status':'temporary110_software_viewing_cap_not_official_stop','baseline':['Upper'+('-1' if sign<0 else '1')+'Panel']}
CAVITIES=[([-414,-500,880],[414,378,1785]),([-414,-500,62],[-15,378,791]),([15,-500,62],[414,378,791])]
for id,lo,hi,mat in [
 ('upper_metal_back',[-410,367,885],[410,379,1780],'metal_back'),('upper_left_liner',[-421,-349,875],[-410,379,1790],'liner'),('upper_right_liner',[410,-349,875],[421,379,1790],'liner'),('upper_floor',[-414,-349,872],[414,379,886],'liner'),('upper_ceiling',[-414,-349,1776],[414,379,1790],'liner'),('upper_ceiling_light',[-355,-275,1774],[355,-215,1780],'light'),('upper_control_panel',[-400,-357,1786],[400,-347,1840],'vent'),('upper_control_screen',[80,-360,1796],[292,-356,1828],'screen'),('upper_uv_filter',[-105,358,1590],[105,366,1680],'liner')]:add(id,lo,hi,mat)
for x in [-406,400]:add('upper_side_LED_'+str(x),[x,-290,940],[x+6,-280,1745],'light')
for side,x0,x1 in [('left',-410,-17),('right',17,410)]:
 for id,lo,hi in [('back',[x0,366,65],[x1,379,789]),('left',[x0-8,-349,60],[x0,379,792]),('right',[x1,-349,60],[x1+8,379,792]),('floor',[x0,-349,55],[x1,379,67]),('ceiling',[x0,-349,786],[x1,379,801])]:add('freezer_'+side+'_'+id,lo,hi)
 add('freezer_'+side+'_LED',[x0+60,-230,782],[x1-60,-185,787],'light')
 for i in range(13):add('freezer_'+side+'_vent_'+str(i),[x0+40+i*23,361,726],[x0+49+i*23,366,762],'vent')
# Four half-width shelf planes, individually supported. No G646 shelf layout reuse.
for side,x0,x1 in [('left',-399,-3),('right',3,399)]:
 for i,z in enumerate([1250,1495]):
  add('shelf_'+side+'_'+str(i)+'_glass',[x0,-190,z],[x1,355,z+6],'glass')
  add('shelf_'+side+'_'+str(i)+'_front',[x0,-197,z-4],[x1,-187,z+8],'metal')
  for edge,x in [('outer',x0),('inner',x1-6)]:add('shelf_'+side+'_'+str(i)+'_'+edge+'_rail',[x,-192,z-12],[x+6,355,z],'metal')
DRAWERS={}
for id,x0,x1,z,h in [('drawer_upper_left_lower',-399,-8,900,115),('drawer_upper_left_upper',-399,-8,1037,145),('drawer_upper_right_fresh',8,399,900,282)]:
 DRAWERS[id]={'parent_door':'door_upper_'+('left' if 'left' in id else 'right'),'travel_mm':280,'minimum_door_open_deg':90,'travel_status':'estimated'}
 bin(id,x0,x1,-183,353,z,h,id)
 add(id+'_grip',[x0+24,-194,z+h-26],[x1-24,-181,z+h-12],'metal',id)
 add(id+'_cover',[x0,-188,z+h+5],[x1,355,z+h+11],'glass')
for side,x0,x1 in [('left',-398,-30),('right',30,398)]:
 for i,(z,h) in enumerate([(83,196),(352,184),(590,122 if side=='left' else 102)]):
  id='drawer_freezer_'+side+'_'+str(i+1);DRAWERS[id]={'parent_door':'door_lower_'+side,'travel_mm':300,'minimum_door_open_deg':90,'travel_status':'estimated'}
  bin(id,x0,x1,-180,350,z,h,id)
  add(id+'_grip',[x0,-190,z+h-25],[x1,-179,z+h-8],'liner',id)
# Carrier frames stay with full doors. Exterior covers open independently.
for side,sign in [('left',-1),('right',1)]:
 x0,x1=(-442,-16) if sign<0 else (16,442);main='door_upper_'+side;outer='door_magic_'+side;lower='door_lower_'+side
 ring(main+'_white_portal',x0,x1,885,1782,-454,-344,19,'liner',main)
 ring(outer+'_back_edge',x0-9,x1+9,862,1850,-456,-425,12,'liner',outer)
 ring(main+'_gasket',x0-4,x1+4,872,1827,-356,-347,6,'gasket',main)
 ring(lower+'_gasket',x0-4,x1+4,40,802,-356,-347,6,'gasket',lower)
 add(lower+'_liner',[x0,-350,44],[x1,-339,796],'liner',lower)
 bx0,bx1=(-402,-42) if sign<0 else (42,402)
 for i,(z,h) in enumerate([(948,105),(1310,108),(1605,110)]):bin('basket_upper_'+side+'_'+str(i+1),bx0,bx1,-417,-234,z,h,main)
 for i,(z,h) in enumerate([(90,86),(310,90),(562,90)]):bin('basket_freezer_'+side+'_'+str(i+1),bx0,bx1,-334,-241,z,h,lower)
 # Hidden lever beneath each outer door, not an external protruding handle.
 add(outer+'_hidden_button',[sign*180-15,-444,861],[sign*180+15,-429,868],'vent',outer)
ring('knockon_inner_trim',80,377,1014,1696,-454,-443,8,'liner','door_magic_right')
add('knockon_glass',[86,-458.9,1020],[371,-455.9,1690],'knock_glass','door_magic_right',.4)
# Distinct twin ice units, from exact model manual p21 and gallery11.
for side,x0,x1,kind in [('left',-382,-50,'mini_cube'),('right',50,382,'craft')]:
 add('ice_'+kind+'_housing',[x0,30,714],[x1,338,771],'liner')
 add('ice_'+kind+'_front',[x0+10,22,717],[x1-10,31,756],'liner')
 add('ice_'+kind+'_seam',[x0+20,20,724],[x1-20,23,728],'vent')
for side,x in [('left',-10),('right',4)]:add('upper_center_shelf_support_'+side,[x,270,1220],[x+6,362,1510],'metal')
add('mullion_face',[-13,-360,889],[-4,-337,1777],'liner','mullion_fold')
add('mullion_seal',[-15,-363,891],[-13,-335,1775],'gasket','mullion_fold')
for i in range(18):add('upper_air_slot_'+str(i),[-270+i*30,359,1725],[-255+i*30,365,1730],'vent')
MATERIALS={'liner':([.76,.79,.80],.29,0,0,1),'metal_back':([.42,.46,.49],.33,.65,0,1),'metal':([.36,.40,.43],.24,.7,0,1),'glass':([.75,.84,.87],.06,0,1,1),'clear_bin':([.48,.56,.60],.08,0,.08,.24),'gasket':([.055,.060,.065],.65,0,0,1),'vent':([.012,.016,.020],.58,0,0,1),'screen':([.026,.038,.050],.19,0,0,1),'light':([.86,.94,1],.28,0,0,1),'knock_glass':([.12,.16,.20],.06,0,1,1)}
from m876_detail_specs import refine_parts
PARTS=refine_parts(PARTS)
MATERIALS.update(clear_edge=([.13,.17,.19],.13,0,.15,.62),handle=([.13,.15,.16],.34,0,0,1),case_detail=([.022,.026,.031],.4,.2,0,1))
