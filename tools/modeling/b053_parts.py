"""B053 type1 visible photo reconstruction, mm/Z-up/-Y-front; not factory CAD."""
from pathlib import Path
import json,math
r=Path(__file__).resolve().parents[2]
BASE={b['name']:[b['lo'],b['hi'],'case' if b['name']=='BodyCase' else 'silver' if b['name']=='DoorPanel' else 'foot' if b['name'].startswith('Foot') else 'gasket' if b['name'] in ['DoorSeal','LowerBodyRecess','PocketShadow'] else 'trim'] for b in json.loads((r/'models/lg/refrigerators/B053S14.AKOR/qa/baseline-cad.json').read_text('utf8'))['bodies']}
BASE['BodyCase']=[[-221.5,-180,14],[221.5,215,494],'case']
BASE['DoorSeal']=[[-219.5,-190,16],[219.5,-180,492],'gasket']
BASE['PocketShadow']=[[144,-217,489],[202,-195,490],'grip']
BASE['LowerBodyRecess']=[[-202.5,-176,14],[202.5,-175,24],'grip']
DOOR=dict(node='door_main',pivot_mm=[217,-218,14],closed_position_glb_m=[.217,.014,.218],sign=1,max_deg=160,official_max_deg=None,photo_pose_deg=150,baseline=['DoorPanel','DoorSeal','UpperPocketTrim','LowerDoorTrim','PocketShadow'],range_status='160deg temporary software cap;150deg photo reconstruction pose, not official angles',axis_status='single right fixed pivot reconstructed from visible hinge; hidden pivot not measured')
CAVITIES=[([-203,-250,32],[203,186,477]),([-217,-250,14],[217,-168,494])]
SEAL_CUT=([-211,-250,24],[211,0,484]);GRIP_CUT=([141,-219,489],[204,-193,503])
PARTS=[]
def add(id,lo,hi,mat='liner',parent=None,bevel=.5,scope='interior'):
 p=dict(id=id,lo=lo,hi=hi,material=mat,parent=parent,bevel_mm=bevel,scope=scope);PARTS.append(p);return p
def rounded(x0,x1,z0,z1,rad=4):
 pts=[]
 for x,z,a in [(x1-rad,z1-rad,0),(x0+rad,z1-rad,math.pi/2),(x0+rad,z0+rad,math.pi),(x1-rad,z0+rad,3*math.pi/2)]:
  pts += [[x+rad*math.cos(a+j*math.pi/8),z+rad*math.sin(a+j*math.pi/8)] for j in range(5)]
 return pts
def face(p,rad=4):
 a,b=p['lo'],p['hi'];p.update(shape='profile_xz',profile_mm=rounded(a[0],b[0],a[2],b[2],rad));return p
def circle(id,x,y,z,rad,depth,mat='dial',parent=None):
 p=add(id,[x-rad,y,z-rad],[x+rad,y+depth,z+rad],mat,parent,.1);p.update(shape='profile_xz',profile_mm=[[x+rad*math.cos(a*math.pi/24),z+rad*math.sin(a*math.pi/24)] for a in range(48)]);return p
# Source envelope/body depth follows newer type1 D395/E405; hidden rear cover is a proxy.
add('rear_cover_proxy',[-201,215,40],[201,225,469],'case',None,.8,'exterior')
add('pocket_front_lip',[142,-221,488.5],[204,-218.5,492],'trim','door_main',.4,'exterior')
for x in [141,203]:add('pocket_end_'+str(x),[x,-219,488.5],[x+1,-193,494],'trim','door_main',.3,'exterior')
add('lower_hinge_pin',[208,-221,14],[217,-207,18],'metal',None,.3,'exterior')
# Main white liner and lower back embossed channels.
for name,a,b in [('back',[-201,183,34],[201,190,478]),('left',[-208,-166,32],[-201,190,478]),('right',[201,-166,32],[208,190,478]),('floor',[-201,-166,29],[201,190,36]),('ceiling',[-201,-166,477],[201,190,483])]:add('liner_'+name,a,b)
for x in [-210,201]:add('front_return_'+str(x),[x,-180,29],[x+9,-166,483],'liner',None,.7)
for x in [-151,-101,-51,-1,49,99,149]:face(add('lower_back_rib_'+str(x),[x,178,63],[x+3,183,234],'liner',None,.4),1)
face(add('rear_step',[-196,145,50],[196,184,62],'liner',None,1),4)
# Open upper cooling surface: no separate door and no freezer capacity claim.
face(add('cooling_back',[-192,148,383],[131,154,474],'cooler',None,1),7)
add('cooling_floor',[-192,-163,380],[131,154,384],'cooler',None,1)
for x in [-195,131]:add('cooling_side_'+str(x),[x,-163,383],[x+3,154,474],'cooler',None,1)
face(add('cooling_front_rim',[-195,-165,379],[134,-161,476],'cooler',None,.3),10)['holes']=[rounded(-190,129,385,471,7)]
face(add('thermostat_housing',[137,-171,376],[195,-153,475],'liner',None,1),4)
circle('thermostat_dial',166,-176,422,16,5,'dial')
circle('thermostat_face',166,-176.2,422,12.8,.2,'liner')
add('dial_pointer',[164.9,-176.5,430],[167.1,-176.2,438],'ink',None,.1)
for i in range(11):
 a=math.radians(-65+i*27);x=166+21*math.sin(a);z=422+21*math.cos(a);circle('dial_tick_'+str(i),x,-171.3,z,.55,.3,'ink')
# Shallow ice tray, exact cell grid unconfirmed. Real walls/dividers, not an opaque box.
for name,a,b in [('floor',[-183,-151,384],[-79,4,386]),('left',[-183,-151,386],[-181,4,396]),('right',[-81,-151,386],[-79,4,396]),('front',[-183,-151,386],[-79,-149,396]),('back',[-183,2,386],[-79,4,396])]:add('ice_tray_'+name,a,b,'ice',None,.4)
for j in range(1,5):add('ice_tray_row_'+str(j),[-181,-151+j*31,386],[-81,-149+j*31,395],'ice',None,.3)
add('ice_tray_mid',[-132,-149,386],[-130,2,395],'ice',None,.3)
# One fixed plastic shelf with separate drip pan and raised lips; no lower drawer.
add('shelf_plastic',[-198,-160,254],[198,155,257],'shelf',None,.4)
for name,a,b in [('front',[-198,-164,250],[198,-158,260]),('back',[-198,152,257],[198,156,263]),('left',[-198,-158,257],[-194,153,263]),('right',[194,-158,257],[198,153,263])]:add('shelf_edge_'+name,a,b,'liner',None,.7)
for x in [-201,196]:add('shelf_support_'+str(x),[x,-159,246],[x+5,155,252],'liner',None,.5)
add('drip_tray_floor',[-185,-153,258],[117,145,260],'liner',None,.5)
for name,a,b in [('left',[-187,-153,260],[-184,145,268]),('right',[116,-153,260],[119,145,268]),('front',[-187,-156,258],[119,-152,268]),('back',[-187,142,260],[119,146,268])]:add('drip_tray_'+name,a,b,'liner',None,.5)
for y in [-140,-118,-96,-74,-52,-30,-8,14,36,58,80,102,124]:add('shelf_right_rib_'+str(y),[124,y,258],[190,y+3,260],'shelf',None,.2)
# Main door liner; upper integrated egg pocket and lower bottle basket.
face(add('door_inner_liner',[-205,-189,29],[205,-182,481],'liner','door_main',.7),10)
for x in [-184,175]:
 p=add('door_side_molding_'+str(x),[x,-182,43],[x+9,-106,472],'liner','door_main',.6);p.update(shape='profile_yz',profile_mm=[[-182,43],[-140,43],[-106,75],[-106,167],[-151,193],[-177,222],[-177,399],[-177,430],[-177,472],[-182,472]])
add('bottle_floor',[-180,-181,63],[180,-94,69],'liner','door_main',1)
face(add('bottle_front',[-178,-101,108],[178,-94,156],'liner','door_main',1),5)
for x in [-182,175]:
 p=add('bottle_side_'+str(x),[x,-181,66],[x+7,-94,175],'liner','door_main',.2);p.update(shape='profile_yz',profile_mm=[[-181,66],[-94,66],[-94,156],[-105,163],[-163,175],[-181,160]])
add('upper_pocket_floor',[-124,-181,403],[124,-123,408],'liner','door_main',.7)
p=face(add('upper_pocket_front',[-124,-128,405],[124,-122,469],'liner','door_main',.7),13);p['holes']=[rounded(-104,104,429,463,12)]
for x in [-124,119]:add('upper_pocket_side_'+str(x),[x,-181,405],[x+5,-123,463],'liner','door_main',.8)
# Removable egg insert in upper pocket; six concave openings illustrated in stock photo.
p=add('egg_insert',[-112,-179,424],[112,-130,427],'ice','door_main',.2);p.update(shape='profile_xy',profile_mm=[[-112,-179],[112,-179],[112,-130],[-112,-130]],holes=[[[x+13*math.cos(j*math.pi/16),-154+13*math.sin(j*math.pi/16)] for j in range(32)] for x in [-90,-54,-18,18,54,90]])
MATERIALS={'silver':((.42,.44,.46),.26,.83,0,1),'case':((.12,.13,.14),.45,.15,0,1),'trim':((.10,.11,.12),.42,.2,0,1),'metal':((.38,.40,.42),.3,.75,0,1),'liner':((.86,.88,.89),.3,0,0,1),'cooler':((.65,.70,.75),.35,.10,0,1),'shelf':((.76,.81,.85),.22,0,0,.70),'ice':((.88,.91,.93),.25,0,0,1),'gasket':((.29,.30,.30),.75,0,0,1),'grip':((.018,.022,.025),.5,0,0,1),'foot':((.015,.018,.02),.68,0,0,1),'ink':((.012,.017,.019),.55,0,0,1),'dial':((.02,.025,.027),.48,0,0,1)}
for p in PARTS:
 assert all(b>a for a,b in zip(p['lo'],p['hi'])),p['id']
 if p.get('shape'):
  axes=(0,2) if p['shape']=='profile_xz' else (1,2) if p['shape']=='profile_yz' else (0,1)
  for points in [p['profile_mm'],*p.get('holes',[])]:
   assert all(p['lo'][axes[k]]-1e-6<=v<=p['hi'][axes[k]]+1e-6 for point in points for k,v in enumerate(point)),p['id']
