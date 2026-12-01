"""Type2 B103 own original continuation; nominal mm/Z-up/-Y-front, not factory CAD."""
from pathlib import Path
import json,math
r=Path(__file__).resolve().parents[2]
BASE={b['name']:[b['lo'],b['hi'],'case' if b['name'] in ['BodyCase','TopCap'] else 'silver' if b['name']=='DoorPanel' else 'foot' if b['name'].startswith('Foot') else 'gasket' if b['name'] in ['DoorSeal','LowerBodyRecess'] else 'trim'] for b in json.loads((r/'models/lg/refrigerators/B103S14.AKOR/qa/baseline-cad.json').read_text('utf8'))['bodies']}
BASE['UpperPocketTrim'][1][2]=799.5
BASE['BodyCase']=[[-231.5,-191,14],[231.5,229,800],'case']
BASE['PocketShadow']=[[-212.5,-228,799.4],[212.5,-216,800.2],'grip']
BASE['LowerBodyRecess']=[[-212.5,-186,14],[212.5,-185,24],'grip']
DOOR=dict(node='door_main',pivot_mm=[227,-234,14],closed_position_glb_m=[.227,.014,.234],sign=1,max_deg=160,official_max_deg=None,photo_pose_deg=150,baseline=['DoorPanel','DoorSeal','UpperPocketTrim','LowerDoorTrim','PocketShadow'],range_status='160 software cap/150 approximate photo pose temporary; manufacturer maximum unconfirmed',axis_status='single fixed right pivot reconstructed from exact photos, not factory linkage')
CAVITIES=[([-212,-270,35],[212,200,779]),([-227,-270,14],[227,-169,800])]
SEAL_CUT=([-220,-260,25],[220,0,787]);GRIP_CUT=([-215,-242,800],[215,-209,807]);PARTS=[]
def add(id,lo,hi,mat='liner',parent=None,bevel=.4,scope='interior'):
 p=dict(id=id,lo=lo,hi=hi,material=mat,parent=parent,bevel_mm=bevel,scope=scope);PARTS.append(p);return p
def rounded(x0,x1,z0,z1,rad=4):
 pts=[]
 for x,z,a in [(x1-rad,z1-rad,0),(x0+rad,z1-rad,math.pi/2),(x0+rad,z0+rad,math.pi),(x1-rad,z0+rad,3*math.pi/2)]:pts += [[x+rad*math.cos(a+j*math.pi/8),z+rad*math.sin(a+j*math.pi/8)] for j in range(5)]
 return pts
def face(p,rad=4):
 a,b=p['lo'],p['hi'];p.update(shape='profile_xz',profile_mm=rounded(a[0],b[0],a[2],b[2],rad));return p
def circle(id,x,y,z,rad,depth,mat='dial'):
 p=add(id,[x-rad,y,z-rad],[x+rad,y+depth,z+rad],mat,None,.08);p.update(shape='profile_xz',profile_mm=[[x+rad*math.cos(j*math.pi/16),z+rad*math.sin(j*math.pi/16)] for j in range(32)]);return p
add('rear_cover_proxy',[-211,229,40],[211,241,770],'case',None,.8,'exterior')
for x in [-215,212]:add('grip_end_'+str(x),[x,-240,800],[x+3,-209,807],'case',None,.3,'exterior')
add('lower_hinge_pin',[218,-237,14],[228,-220,18],'metal',None,.3,'exterior')
for name,a,b in [('back',[-210,197,34],[210,205,779]),('left',[-219,-167,32],[-210,205,779]),('right',[210,-167,32],[219,205,779]),('floor',[-210,-167,29],[210,205,37]),('ceiling',[-210,-167,779],[210,205,787])]:add('liner_'+name,a,b)
for x in [-220,211]:add('front_return_'+str(x),[x,-191,29],[x+9,-167,789],'liner',None,.6)
face(add('lower_rear_step',[-205,142,39],[205,200,79],'liner',None,.6),4)
for x in [-160,-96,-32,32,96,160]:face(add('lower_back_rib_'+str(x),[x,194,83],[x+2,197,251],'liner',None,.2),.8)
add('vegetable_front_guard',[-207,-101,107],[207,-95,116],'liner',None,1)
# Type2 cooling compartment. Independent inner flap/removal is unconfirmed.
face(add('cooling_back',[-199,160,659],[143,166,777],'cooler',None,.6),7)
add('cooling_floor',[-200,-125,655],[143,166,659],'cooler',None,.8)
for x in [-204,143]:add('cooling_side_'+str(x),[x,-125,659],[x+4,166,777],'cooler',None,.7)
p=face(add('cooling_front_rim',[-204,-128,654],[147,-124,781],'cooler',None,.2),9);p['holes']=[rounded(-198,141,661,775,6)]
# A visible inset evaporator plate/curved-pipe proxy, not an invented hinged door.
p=face(add('cooling_back_inset',[-186,157,668],[132,160,766],'cooler',None,.3),6);p['holes']=[rounded(-182,128,672,762,4)]
for name,a,b in [('floor',[-190,-114,660],[-80,42,662]),('left',[-190,-114,662],[-188,42,672]),('right',[-82,-114,662],[-80,42,672]),('front',[-190,-114,662],[-80,-112,672]),('back',[-190,40,662],[-80,42,672])]:add('ice_tray_'+name,a,b,'ice',None,.3)
for j in range(1,5):add('ice_tray_row_'+str(j),[-188,-114+j*31,662],[-82,-112+j*31,671],'ice',None,.2)
add('ice_tray_mid',[-136,-112,662],[-134,40,671],'ice',None,.2)
face(add('thermostat_housing',[153,-130,650],[211,-110,781],'liner',None,.8),4)
circle('thermostat_dial',182,-135,714,17,5,'dial');circle('thermostat_face',182,-135.2,714,13.5,.2,'liner')
add('dial_pointer',[180.8,-135.5,722],[183.2,-135.2,730],'ink',None,.1)
for i in range(11):
 a=math.radians(-65+i*27);circle('dial_tick_'+str(i),182+23*math.sin(a),-130.3,714+23*math.cos(a),.55,.3,'ink')
add('drip_tray_floor',[-205,-129,630],[145,177,633],'shelf',None,.5)
for name,a,b in [('front',[-211,-134,626],[211,-128,646]),('left',[-208,-128,632],[-204,177,641]),('right',[143,-128,632],[147,177,641]),('back',[-208,174,632],[147,178,641])]:add('drip_tray_'+name,a,b,'liner',None,.5)
# Two real spaced wire racks. Circular16-sided profiles, not opaque slabs.
for level in [480,286]:
 for i in range(23):
  x=-199+i*398/22;rad=1.25;p=add(f'wire_{level}_{i}',[x-rad,-105,level-rad],[x+rad,183,level+rad],'wire',None,0);p.update(shape='profile_xz',profile_mm=[[x+rad*math.cos(j*math.pi/8),level+rad*math.sin(j*math.pi/8)] for j in range(16)])
 for y in [-104,182]:
  rad=1.6;p=add(f'wire_cross_{level}_{y}',[-204,y-rad,level-rad],[204,y+rad,level+rad],'wire',None,0);p.update(shape='profile_yz',profile_mm=[[y+rad*math.cos(j*math.pi/8),level+rad*math.sin(j*math.pi/8)] for j in range(16)])
 for x in [-214,205]:add(f'shelf_support_{level}_{x}',[x,-161,level-8],[x+9,186,level-3],'liner',None,.5)
 for x in [-214,207]:
  for z in [level-28,level+28]:add(f'guide_{level}_{x}_{z}',[x,-154,z],[x+7,-135,z+5],'liner',None,.5)
face(add('door_inner_liner',[-215,-196,29],[215,-192.5,787],'liner','door_main',.7),10)
for x in [-194,185]:
 p=add('door_side_molding_'+str(x),[x,-185,43],[x+9,-108,780],'liner','door_main',.4);p.update(shape='profile_yz',profile_mm=[[-185,43],[-143,43],[-108,75],[-108,188],[-162,218],[-180,239],[-180,700],[-180,780],[-185,780]])
for center in [-120,0,120]:
 x0,x1=center-49,center+49;pts=[[x0,190],[x1,190],[x1,361]]+[[center+49*math.cos(j*math.pi/16),361+49*math.sin(j*math.pi/16)] for j in range(1,17)]
 p=add('door_bottle_arch_'+str(center),[x0,-185,190],[x1,-181,410],'liner','door_main',.15);p.update(shape='profile_xz',profile_mm=pts)
add('bottle_floor',[-190,-184,68],[190,-108,74],'liner','door_main',.8)
face(add('bottle_front',[-190,-114,80],[190,-108,175],'liner','door_main',.7),5)
for x in [-192,185]:
 p=add('bottle_side_'+str(x),[x,-184,70],[x+7,-108,199],'liner','door_main',.15);p.update(shape='profile_yz',profile_mm=[[-184,70],[-108,70],[-108,175],[-117,182],[-165,199],[-184,180]])
add('middle_rack_floor',[-185,-184,430],[185,-120,436],'liner','door_main',.7)
face(add('middle_rack_front',[-185,-126,480],[185,-118,515],'liner','door_main',.6),4)
for x in [-189,183]:add('middle_rack_side_'+str(x),[x,-184,433],[x+6,-118,515],'liner','door_main',.6)
add('upper_pocket_floor',[-151,-184,724],[151,-138,730],'liner','door_main',.6)
p=face(add('upper_pocket_front',[-151,-143,730],[151,-137,773],'liner','door_main',.5),10);p['holes']=[rounded(-138,138,749,768,8)]
for x in [-151,146]:add('upper_pocket_side_'+str(x),[x,-184,728],[x+5,-138,773],'liner','door_main',.6)
p=add('egg_insert',[-146,-181,746],[146,-143,749],'ice','door_main',.15);p.update(shape='profile_xy',profile_mm=[[-146,-181],[146,-181],[146,-143],[-146,-143]],holes=[[[x+12*math.cos(j*math.pi/16),-162+12*math.sin(j*math.pi/16)] for j in range(32)] for x in [-110,-66,-22,22,66,110]])
MATERIALS={'silver':((.42,.44,.46),.26,.83,0,1),'case':((.12,.13,.14),.45,.15,0,1),'trim':((.10,.11,.12),.42,.2,0,1),'metal':((.38,.40,.42),.3,.75,0,1),'liner':((.86,.88,.89),.3,0,0,1),'cooler':((.65,.70,.75),.35,.10,0,1),'wire':((.83,.86,.88),.25,.12,0,1),'shelf':((.65,.70,.74),.25,.10,0,1),'ice':((.88,.91,.93),.25,0,0,1),'gasket':((.29,.30,.30),.75,0,0,1),'grip':((.018,.022,.025),.5,0,0,1),'foot':((.015,.018,.02),.68,0,0,1),'ink':((.012,.017,.019),.55,0,0,1),'dial':((.02,.025,.027),.48,0,0,1)}
for p in PARTS:
 assert all(b>a for a,b in zip(p['lo'],p['hi'])),p['id']
 if p.get('shape'):
  axes=(0,2) if p['shape']=='profile_xz' else (1,2) if p['shape']=='profile_yz' else (0,1)
  for pts in [p['profile_mm'],*p.get('holes',[])]:assert all(p['lo'][axes[k]]-1e-6<=v<=p['hi'][axes[k]]+1e-6 for point in pts for k,v in enumerate(point)),p['id']
