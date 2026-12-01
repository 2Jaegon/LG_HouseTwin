"""Exact A202S photo reconstruction, CAD mm Z-up/-Y-front. Not factory CAD.
Preserve20 existing BLEND parts;12 already in parametric CAD,8 mirrored into CAD.
135deg is a software cap; fixed pivot calibrated to manual15 F/G, not a factory axis.
"""
from math import sin,cos,pi
BASE={
'BodyCase':([-300,-260.5,20],[300,284.5,1311],'case'),
'DoorPanel':([-299,-314.5,26],[299,-262.5,1304],'silver'),
'DoorSeal':([-298,-262.5,22],[298,-260.5,1309],'gasket'),
'TopCap':([-300,-314.5,1311],[300,284.5,1383],'case'),
'UpperPocketTrim':([-299,-314.5,1304],[299,-262.5,1310.8],'silver'),
'LowerDoorTrim':([-299,-314.5,20],[299,-262.5,26],'silver'),
'PocketShadow':([-273,-300,1308.8],[273,-270,1309.6],'grip'),
'LowerBodyRecess':([-281,-206.5,20],[281,-205.5,30],'grip'),
'A202ControlFace':([-275,-314.4,1350],[275,-314.1,1379],'control'),
'A202ControlMark_0':([-48,-314.49,1364],[-35,-314.44,1367],'mark'),
'A202ControlMark_1':([-27,-314.49,1364],[-14,-314.44,1367],'mark'),
'A202ControlMark_2':([-6,-314.49,1357],[27,-314.44,1373],'control'),
'A202ControlMark_3':([39,-314.49,1364],[55,-314.44,1367],'mark'),
'A202PocketBack':([-274.5,-293.3,1316.5],[274.5,-292.3,1345.5],'grip'),
'RearCarry_-1':([-237.5,284.5,1358],[-172.5,314.5,1375],'case'),
'RearCarry_1':([172.5,284.5,1358],[237.5,314.5,1375],'case')}
for sx in [-1,1]:
 for sy in [-1,1]:
  x,y=sx*275,269 if sy==1 else -279.5;BASE[f'Foot_{sx}_{sy}']=([x-10.5,y-10.5,0],[x+10.5,y+10.5,20],'foot')
DOOR={'node':'door_main','pivot_mm':[280,-264,20],'closed_position_glb_m':[.280,.020,.264],'sign':1,'max_deg':135,'official_max_deg':None,'photo_pose_deg':125,'baseline':['DoorPanel','DoorSeal','UpperPocketTrim','LowerDoorTrim','PocketShadow'],'range_status':'temporary software cap, exact official angle not found','axis_status':'fixed right pivot reconstructed against manual15 F1160/G1025 envelopes; not factory linkage'}
LEVELS=[(1035,1195),(857,1025),(679,847),(501,669),(323,491),(95,313)]
DRAWERS={'drawer_ice':{'travel_mm':220,'official_travel_mm':None,'minimum_door_open_deg':100,'status':'temporary viewing cap and guard; ordinary pull, not service removal'}}
for i,(z0,z1) in enumerate(LEVELS,1):DRAWERS[f'drawer_freezer_{i}']={'travel_mm':245 if i==6 else 275,'official_travel_mm':None,'minimum_door_open_deg':100,'status':'temporary viewing cap and guard; latch release/clockwise service removal not ordinary motion'}
CAVITIES=[([-250,-400,82],[250,233,1306]),([-299,-400,20],[299,-242,1311]),([257,-400,20],[301,-207,1311])]
SEAL_CUT=([-279,-400,44],[279,0,1294])
PARTS=[]
def add(id,lo,hi,mat='liner',parent=None,bevel=.5,scope='interior',**kw):
 p=dict(id=id,lo=lo,hi=hi,material=mat,parent=parent,bevel_mm=bevel,scope=scope,**kw);PARTS.append(p);return p
def rounded(x0,x1,z0,z1,rad=5):
 rad=min(rad,(x1-x0)/2,(z1-z0)/2);pts=[]
 for a,b,t in [(x1-rad,z1-rad,0),(x0+rad,z1-rad,pi/2),(x0+rad,z0+rad,pi),(x1-rad,z0+rad,3*pi/2)]:
  for j in range(5):
   q=t+j*pi/8;pts.append([a+rad*cos(q),b+rad*sin(q)])
 return pts
def face(p,rad=5):
 a,b=p['lo'],p['hi'];p.update(shape='profile_xz',profile_mm=rounded(a[0],b[0],a[2],b[2],rad));return p
def scoop(x0,x1,z0,z1,rad=10,dip=24):
 pts=[]
 for j in range(5):
  a=j*pi/8;pts.append([x1-rad+rad*cos(a),z1-rad+rad*sin(a)])
 for j in range(1,21):
  x=(x1-rad)+(x0+rad-(x1-rad))*j/20;u=(x-(x0+x1)/2)/((x1-x0)/2-rad);pts.append([x,z1-dip*(1-u*u)])
 for a,b,t in [(x0+rad,z1-rad,pi/2),(x0+rad,z0+rad,pi),(x1-rad,z0+rad,3*pi/2)]:
  for j in range(5):
   v=t+j*pi/8;pts.append([a+rad*cos(v),b+rad*sin(v)])
 return pts
# Exterior refinement over existing original geometry.
for z in [1350,1378.3]:add('control_edge_'+str(z).replace('.','_'),[-274,-314.48,z],[274,-314.1,z+.7],'metal',None,.1,'exterior')
for x in [-278,275]:add('pocket_end_return_'+str(x),[x,-313,1312],[x+3,-292,1345],'case',None,.5,'exterior')
add('pocket_floor_lip',[-273,-313.5,1309.6],[273,-292,1310.7],'silver','door_main',.3,'exterior')
for z in [18,1308]:add('right_hinge_shoe_'+str(z),[282,-278,z],[299,-250,z+3],'metal',None,.7,'exterior')
add('door_left_edge_highlight',[-298.6,-314.45,28],[-297.9,-313.9,1302],'metal','door_main',.2,'exterior')
# Hollow white stepped liner and all seven internal levels.
for id,a,b in [('back',[-249,226,84],[249,233,1306]),('floor',[-250,-241,74],[250,233,83]),('ceiling',[-250,-241,1303],[250,233,1310]),('left',[-257,-241,79],[-250,233,1306]),('right',[250,-241,79],[257,233,1306]),('front_left',[-281,-242,75],[-250,-234,1306]),('front_right',[250,-207,75],[281,-199,1306]),('front_lower',[-281,-242,43],[281,-234,82])]:add('liner_'+id,a,b)
for i,(z0,z1) in enumerate([*LEVELS,(1205,1290)]):
 add('support_'+str(i),[-247,-234,z0-5],[247,221,z0-1],'shelf')
 for x in [-250,247]:add(f'guide_{i}_{x}',[x,-232,z0+4],[x+3,219,z0+10],'liner')
for i,(z0,z1) in enumerate(LEVELS,1):
 par=f'drawer_freezer_{i}';back=105 if i==6 else 215
 p=face(add(par+'_frame',[-247,-241,z0],[247,-236.5,z1],'liner',par,.6),12);p['holes']=[rounded(-233,233,z0+12,z1-11,10)]
 p=add(par+'_scooped_front',[-231,-239,z0+13],[231,-235.5,z1-13],'clear',par,.6);p.update(shape='profile_xz',profile_mm=scoop(-231,231,z0+13,z1-13,11,24))
 add(par+'_floor',[-235,-234,z0+9],[235,back,z0+12],'clear',par,.6)
 face(add(par+'_back',[-235,back-3,z0+12],[235,back,z1-16],'clear',par,.5),5)
 for side,x in [('left',-239),('right',235)]:
  p=add(par+'_'+side,[x,-235,z0+12],[x+4,back,z1-10],'clear',par,.5);p.update(shape='profile_yz',profile_mm=[[-235,z0+20],[-226,z0+12],[back-8,z0+12],[back,z0+20],[back,z1-16],[back-8,z1-10],[-225,z1-10],[-235,z1-22]])
 for x in [-239,235]:add(par+'_rim_'+str(x),[x,-234,z1-13],[x+4,back,z1-9],'clear_edge',par,.8)
 add(par+'_front_lower_bead',[-230,-240,z0+13],[230,-235,z0+16],'clear_edge',par,.8)
 for x in [-242,238]:add(par+'_runner_tab_'+str(x),[x,back-33,z0+30],[x+4,back-18,z0+39],'liner',par,.5)
# Upper opaque ice-storage tier and separate manual ice forms, not an automatic ice maker.
for edge,a,b in [('front',[-247,-241,1205],[247,-236,1290]),('floor',[-238,-236,1213],[238,210,1217]),('back',[-238,207,1217],[238,211,1287]),('left',[-242,-236,1217],[-238,210,1287]),('right',[238,-236,1217],[242,210,1287])]:
 p=add('ice_bin_'+edge,a,b,'ice_white','drawer_ice',.8)
 if edge in ['front','back']:face(p,10)
face(add('ice_handle_recess',[-47,-241.4,1267],[47,-241.0,1273],'grip','drawer_ice',.1),2)
for j,x0 in enumerate([-195,15]):
 x1=x0+180;y0,y1=-190,100;z=1217
 add(f'ice_form_{j}_floor',[x0,y0,z],[x1,y1,z+2],'ice_white','drawer_ice',1)
 for k,x in enumerate([x0,x1-2]):add(f'ice_form_{j}_side_{k}',[x,y0,z+2],[x+2,y1,z+22],'ice_white','drawer_ice',1)
 for k,y in enumerate([y0,y1-2]):add(f'ice_form_{j}_end_{k}',[x0,y,z+2],[x1,y+2,z+22],'ice_white','drawer_ice',1)
 for k in range(1,5):add(f'ice_form_{j}_row_{k}',[x0,y0+k*(y1-y0)/5-1,z+2],[x1,y0+k*(y1-y0)/5+1,z+20],'ice_white','drawer_ice',.8)
 add(f'ice_form_{j}_column',[x0+89,y0,z+2],[x0+91,y1,z+20],'ice_white','drawer_ice',.8)
# No door baskets: white embossed liner, five separated bands and perimeter seal.
face(add('door_inner_liner',[-279,-260.4,46],[279,-252.5,1294],'liner','door_main',1.1),7)
for band in range(5):
 z=125+band*211;face(add(f'door_relief_band_{band}',[-255,-252.5,z],[255,-250.5,z+196],'liner','door_main',.7),8)
 for row in range(3):
  for col in range(8):
   x=-210+col*60;zz=z+39+row*48;p=add(f'door_emboss_{band}_{row}_{col}',[x-2.5,-250.5,zz-4],[x+2.5,-249.5,zz+4],'liner','door_main',.18);p.update(shape='profile_xz',profile_mm=[[x+2.5*cos(a*pi/8),zz+4*sin(a*pi/8)] for a in range(16)])
for p in PARTS:
 if p.get('profile_mm'):
  pts=p['profile_mm'];p['profile_mm']=[q for i,q in enumerate(pts) if i==0 or max(abs(q[k]-pts[i-1][k]) for k in range(2))>1e-8]
MATERIALS={
'silver':((.43,.45,.47),.23,.82,0,1),'case':((.22,.24,.25),.36,.45,0,1),
'metal':((.48,.50,.51),.23,.8,0,1),'gasket':((.18,.19,.19),.7,0,0,1),'foot':((.012,.015,.018),.65,0,0,1),
'grip':((.025,.030,.032),.48,0,0,1),'control':((.006,.009,.010),.19,.05,0,1),
'mark':((.83,.90,.92),.3,0,0,1),'liner':((.86,.88,.89),.29,0,0,1),
'shelf':((.69,.72,.73),.27,.2,0,1),'ice_white':((.90,.92,.93),.23,0,0,1),
'clear':((.65,.72,.82),.10,0,0,.32),'clear_edge':((.83,.87,.94),.13,0,0,.60)}
