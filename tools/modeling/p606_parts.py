"""P606-specific photo reconstruction. CAD mm Z-up/-Y-front, not factory CAD.
Envelope1863 and upper110 are exact-model official. Undimensioned profiles and
linkage/travel are disclosed estimates. Catalogue exterior components retained.
"""
from math import sin,cos,pi
BASE={
 'Body':([-457,-279.5,17],[457,343.5,1863],'case'),
 'UpperDoor_-1':([-455.5,-353.7,858],[-1.5,-283.5,1863],'frame'),
 'UpperDoor_1':([1.5,-353.7,858],[455.5,-283.5,1863],'frame'),
 'Drawer_0':([-455.5,-353.7,20],[455.5,-283.5,544],'frame'),
 'Drawer_1':([-455.5,-353.7,580],[455.5,-283.5,815],'frame'),
 'CenterGrip':([-454,-291,815],[454,-286,858],'handle'),
 'LowerDrawerGrip':([-454,-291,544],[454,-286,580],'handle'),
 'DispenserInset':([-351,-291,964],[-88,-287,1295],'well'),
 'DispenserWell':([-263,-304,1058],[-178,-300,1193],'well'),
 'DispenserLip':([-350,-354.5,965],[-89,-291,971],'well'),
 'DispenserNozzle':([-239,-327,1182],[-224,-313,1196],'metal')}
for sx in [-1,1]:
 for sy in [-1,1]:
  x,y=sx*345,sy*260;BASE[f'Foot_{sx}_{sy}']=([x-15,y-15,0],[x+15,y+15,17],'gasket')
DOORS={}
for side,sgn,old in [('left',-1,'UpperDoor_-1'),('right',1,'UpperDoor_1')]:
 DOORS['door_upper_'+side]={'pivot_mm':[sgn*432,-328,858],'sign':sgn,'max_deg':110,'official_max_deg':110,'baseline':[old]+(['DispenserInset','DispenserWell','DispenserLip','DispenserNozzle'] if side=='left' else []),'inboard_peak_mm':13,'inboard_endpoint_mm':26,'forward_peak_mm':6,'translation_law':'inboard=13*sin(pi*f)+26*f; forward=6*sin(pi*f), f=degrees/110; reconstructed to match manual32 I1155 open-width footprint, not manufacturer linkage','range_status':'official refrigerator maximum and manual open width; pivot and path estimated'}
DRAWERS={'drawer_convertible':{'travel_mm':360,'official_travel_mm':None,'pose_fraction':.55,'baseline':['Drawer_1','CenterGrip'],'scope':'external','status':'temporary photo-derived viewing cap;55percent is estimated comparison pose'},'drawer_freezer':{'travel_mm':398,'official_travel_mm':None,'pose_fraction':1,'baseline':['Drawer_0','LowerDrawerGrip'],'scope':'external','status':'temporary viewing cap; open envelope reference is not certified rail stroke'}}
for side in ['left','right']:
 for kind in ['produce','fresh']:
  DRAWERS[f'drawer_upper_{side}_{kind}']={'travel_mm':240,'official_travel_mm':None,'parent_door':'door_upper_'+side,'minimum_door_open_deg':90,'scope':'internal','status':'temporary photo-derived travel and clearance threshold'}
TRAY={'node':'tray_freezer_upper','parent':'drawer_freezer','parent_compensation_mm':208,'additional_travel_mm':170,'official_travel_mm':None,'status':'reconstructed coordinated upper tray; not certified rail/linkage measurements'}
CAVITIES=[([-415,-500,868],[415,305,1810]),([-420,-500,568],[420,305,831]),([-420,-500,42],[420,305,553])]
DISP_CUT=([-352,-400,963],[-87,-284,1296])
PARTS=[]
def add(id,lo,hi,mat='liner',parent=None,bevel=.7,scope='interior',**kw):
 p=dict(id=id,lo=lo,hi=hi,material=mat,parent=parent,bevel_mm=bevel,scope=scope,**kw);PARTS.append(p);return p
def rounded(a0,a1,b0,b1,rad=5):
 rad=min(rad,(a1-a0)/2,(b1-b0)/2);pts=[]
 for a,b,t in [(a1-rad,b1-rad,0),(a0+rad,b1-rad,pi/2),(a0+rad,b0+rad,pi),(a1-rad,b0+rad,3*pi/2)]:
  for j in range(5):
   q=t+j*pi/8;pts.append([a+rad*cos(q),b+rad*sin(q)])
 return pts
def face(p,rad=5):
 a,b=p['lo'],p['hi'];p.update(shape='profile_xz',profile_mm=rounded(a[0],b[0],a[2],b[2],rad));return p
def ring(id,x0,x1,z0,z1,y0,y1,th,mat,parent,scope='interior'):
 for edge,a,b in [('left',[x0,y0,z0],[x0+th,y1,z1]),('right',[x1-th,y0,z0],[x1,y1,z1]),('top',[x0,y0,z1-th],[x1,y1,z1]),('bottom',[x0,y0,z0],[x1,y1,z0+th])]:add(id+'_'+edge,a,b,mat,parent,.8,scope)
def bin(id,x0,x1,y0,y1,z,h,parent,mat='acrylic',front_y='minus'):
 for edge,a,b in [('floor',[x0,y0,z],[x1,y1,z+3]),('front',[x0,y0,z],[x1,y0+3,z+h]),('back',[x0,y1-3,z],[x1,y1,z+h]),('left',[x0,y0,z],[x0+3,y1,z+h]),('right',[x1-3,y0,z],[x1,y1,z+h])]:
  p=add(id+'_'+edge,a,b,mat,parent,.4)
  if edge in ['front','back']:face(p,6)
  if edge in ['left','right']:p.update(shape='profile_yz',profile_mm=[[y0,z+9],[y0+12,z],[y1-8,z],[y1,z+8],[y1,z+h-5],[y1-5,z+h],[y0+6,z+h],[y0,z+h-5]])
 front=y0 if front_y=='minus' else y1-3
 add(id+'_rim',[x0,front-1,z+h-4],[x1,front+4,z+h+1],'clear_edge',parent,1)
 for j,x in enumerate([x0+5,x1-8]):add(id+'_corner_'+str(j),[x,front-1,z+7],[x+3,front+4,z+h-6],'clear_edge',parent,1)
# EXTERIOR: glass skins over retained catalogue frames, real dispenser well.
for side,x0,x1 in [('left',-453.5,-3.5),('right',3.5,453.5)]:
 p=add('upper_'+side+'_glass_face',[x0,-354.5,860],[x1,-352.5,1861],'beige','door_upper_'+side,.6,'exterior')
 if side=='left':p['cut']=DISP_CUT
for id,z0,z1 in [('drawer_convertible',582,813),('drawer_freezer',22,542)]:
 add(id+'_glass_face',[-453.5,-354.5,z0],[453.5,-352.5,z1],'beige',id,.6,'exterior')
for id,z in [('drawer_convertible',815),('drawer_freezer',544)]:
 add(id+'_grip_front_lip',[-452,-354.5,z],[452,-345,z+6],'handle',id,2,'exterior')
 add(id+'_grip_recess_floor',[-451,-345,z],[451,-287,z+4],'handle',id,2,'exterior')
ring('dispenser_rim',-352,-87,963,1296,-354.5,-349.5,3,'frame','door_upper_left','exterior')
add('dispenser_control_screen',[-350,-354.3,1199],[-89,-350.5,1294],'screen','door_upper_left',1,'exterior')
for side,x0,x1 in [('left',-351,-347),('right',-92,-88)]:add('dispenser_well_return_'+side,[x0,-350,971],[x1,-287,1199],'well','door_upper_left',.6,'exterior')
add('dispenser_ceiling',[-347,-350,1195],[-92,-287,1200],'well','door_upper_left',.6,'exterior')
for j in range(6):add('dispenser_tray_slot_'+str(j),[-337,-344+j*7,971],[-102,-342+j*7,972],'metal','door_upper_left',.4,'exterior')
for j,x in enumerate([-317,-291,-154,-128]):add('dispenser_indicator_'+str(j),[x,-354.5,1242],[x+3,-354.1,1244],'light','door_upper_left',.2,'exterior')
for side,x0,x1 in [('left',-445,-414),('right',414,445)]:
 add('rear_handle_'+side,[x0,343.5,1730],[x1,354.5,1790],'case',None,2,'exterior')
 add('upper_hinge_cover_'+side,[x0,-291,1841],[x1,-245,1863],'frame',None,3,'exterior')
for j in range(10):add('case_left_vent_'+str(j),[-457,195+j*6,85],[-456.6,198+j*6,145],'vent',None,.2,'exterior')
# Hollow case linings, the upper metal back and photos' visible front returns.
for id,lo,hi,mat in [('upper_back',[-414,296,874],[414,305,1809],'metal_back'),('upper_floor',[-415,-279,858],[415,305,872],'liner'),('upper_ceiling',[-415,-279,1808],[415,305,1820],'liner'),('upper_light',[-350,-250,1805],[350,-205,1810],'light'),('upper_filter_cover',[-390,-120,1760],[390,-60,1802],'liner')]:add(id,lo,hi,mat)
for side,x in [('left',-422),('right',415)]:
 add('upper_'+side+'_wall',[x,-279,865],[x+7,305,1815],'liner')
 add('upper_'+side+'_LED',[x+2,-265,910],[x+5,-255,1785],'light')
for name,z0,z1 in [('convertible',568,831),('freezer',42,553)]:
 add(name+'_case_back',[-419,297,z0],[419,305,z1],'liner')
 add(name+'_case_floor',[-420,-279,z0-6],[420,305,z0+4],'liner')
 for x in [-426,420]:add(name+'_case_side_'+str(x),[x,-279,z0],[x+6,305,z1],'liner')
 add(name+'_case_ceiling',[-420,-279,z1],[420,305,z1+8],'liner')
 add(name+'_LED',[-300,-235,z1-5],[300,-195,z1],'light')
# Two full-width upper shelf levels; lower one has a front sliding/folding part.
for i,z in enumerate([1410,1590]):
 for half,y0,y1,par in ([('back',54,296,None),('front',-145,50,'folding_shelf')] if i==0 else [('full',-145,296,None)]):
  p=add(f'shelf_{i}_{half}_glass',[-399,y0,z],[399,y1,z+6],'glass',par,.3);p.update(shape='profile_xy',profile_mm=rounded(-399,399,y0,y1,3))
  add(f'shelf_{i}_{half}_rim',[-399,y0-5,z-3],[399,y0+2,z+7],'metal',par,.6)
 for x in [-400,394]:add(f'shelf_{i}_rail_{x}',[x,-145,z-10],[x+6,296,z],'metal')
 add(f'shelf_{i}_rear_mount',[-25,267,z-23],[25,296,z+5],'metal')
for side,x0,x1 in [('left',-399,-5),('right',5,399)]:
 for kind,z,h,mat in [('produce',1045,182,'smoke'),('fresh',898,108,'fresh_satin')]:
  id=f'drawer_upper_{side}_{kind}';bin(id,x0,x1,-145,293,z,h,id,mat)
  face(add(id+'_grip',[x0+18,-155,z+h-22],[x1-18,-144,z+h-8],'metal',id,1),3)
  add(id+'_lid',[x0,-149,z+h+4],[x1,296,z+h+10],'glass')
# Inner left door is ice/dispenser housing; only the right door has3baskets.
for side,x0,x1 in [('left',-441,-15),('right',15,441)]:
 id='door_upper_'+side;face(add(id+'_liner',[x0,-283,883],[x1,-280,1837],'liner',id,1),13)
 ring(id+'_gasket',x0-5,x1+5,874,1845,-289,-284,5,'gasket',id)
face(add('left_ice_housing',[-405,-274,1010],[-39,-155,1785],'liner','door_upper_left',1.5),9)
face(add('left_ice_cover',[-408,-153,1250],[-51,-149,1770],'liner','door_upper_left',.8),6)
add('left_ice_cover_seam',[-408,-155,1246],[-51,-149,1249],'handle','door_upper_left',.4)
add('left_ice_cover_latch',[-407,-154,1438],[-392,-145,1500],'liner','door_upper_left',2)
for i,(z,h) in enumerate([(1045,110),(1402,110),(1660,102)]):
 bin('basket_right_'+str(i+1),43,410,-275,-171,z,h,'door_upper_right',front_y='plus')
 add('basket_right_'+str(i+1)+'_divider',[174,-272,z+3],[177,-172,z+h-3],'acrylic','door_upper_right',.5)
# Convertible shallow bin and one divider. Deep freezer has two lower partitions
# and a separate coordinated upper tray; none of these are hinged doors.
bin('convertible_bin',-411,411,-279,291,588,214,'drawer_convertible','liner')
add('convertible_divider',[-205,-273,592],[-201,283,795],'liner','drawer_convertible',1)
bin('freezer_deep_bin',-411,411,-279,292,65,310,'drawer_freezer','liner')
add('freezer_deep_center_divider',[-3,-273,69],[3,285,365],'liner','drawer_freezer',1.5)
# Gallery05: Quick Baskets hang near the inner front rim, above the deep floor.
# The upper tray occupies the rear part, leaving the front pockets clear even
# when closed. Heights/depths are still photo estimates, not measured values.
for side,x0,x1 in [('left',-400,-9),('right',9,400)]:bin('freezer_front_quick_'+side,x0,x1,-272,-151,290,140,'drawer_freezer','acrylic')
bin('freezer_upper_tray',-409,409,-120,291,391,141,'tray_freezer_upper','acrylic')
add('freezer_upper_tray_divider',[-215,-116,395],[-211,286,526],'acrylic','tray_freezer_upper',.7)
for id,z0,z1 in [('drawer_convertible',581,816),('drawer_freezer',49,539)]:
 ring(id+'_gasket',-443,443,z0,z1,-286,-281,5,'gasket',id)
 for x in [-417,411]:
  add(id+'_runner_'+str(x),[x,-271,z0+13],[x+6,292,z0+27],'metal',id,.6)
  add(id+'_fixed_runner_'+str(x),[x,-269,z0+8],[x+6,290,z0+12],'metal')
add('mullion_face',[-10,-290,886],[-1,-274,1835],'liner','mullion_fold')
add('mullion_seal',[-13,-292,886],[-10,-272,1835],'gasket','mullion_fold')
face(add('uv_module',[-88,286,1474],[88,295,1549],'liner',None,1),5)
for i in range(11):add('uv_slot_'+str(i),[-70+i*13,284,1480],[-65+i*13,287,1484],'vent',None,.2)
add('back_sensor',[-9,285,1260],[9,293,1378],'metal')
for i in range(11):add('back_sensor_slot_'+str(i),[-5,283,1270+i*9],[5,286,1273+i*9],'vent',None,.2)
for i in range(17):add('upper_air_slot_'+str(i),[-260+i*31,291,1744],[-242+i*31,296,1748],'vent',None,.2)
MATERIALS={
 'case':([.012,.014,.017],.42,.05,0,1),'frame':([.006,.008,.010],.28,0,0,1),
 'beige':([.70,.68,.64],.23,0,0,1),'liner':([.86,.88,.885],.29,0,0,1),
 'well':([.035,.038,.042],.35,.12,0,1),'screen':([.003,.005,.008],.11,0,0,1),
 'metal':([.30,.34,.37],.22,.52,0,1),'metal_back':([.78,.80,.82],.35,.18,0,1),
 'glass':([.89,.94,.95],.015,0,.98,.42),'acrylic':([.90,.94,.97],.008,0,1,1),
 'clear_edge':([.09,.12,.15],.13,0,.35,.65),'smoke':([.065,.070,.075],.12,0,.2,.92),
 'fresh_satin':([.57,.59,.61],.27,.28,0,1),'gasket':([.008,.010,.012],.69,0,0,1),
 'handle':([.022,.028,.035],.26,0,0,1),'vent':([.012,.016,.02],.58,0,0,1),
 'light':([.88,.94,1],.24,0,0,1)}
