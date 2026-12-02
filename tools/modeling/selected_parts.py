"""Per-SKU continued sources, configured only after exact gallery review.
Reuses construction code, never another SKU's finished mesh as an original.
Unmeasured details and every axis/path are display estimates.
"""
from pathlib import Path
from types import SimpleNamespace
import json,math
from selected_batch import R,config,read
def build(sku):
 c=config(sku);model=c['model'];family='g031' if model.startswith('G646') else 'd646' if model.startswith('D646') else None
 if family:
  text=(R/'tools/modeling'/f'{family}_parts.py').read_text('utf8');old='G646GBB031' if family=='g031' else 'D646GBB041';suffix='AKOR' if family=='g031' else 'CKOR'
  text=text.replace(old,model).replace("SKU=MODEL+'."+suffix+"'","SKU='"+sku+"'")
  # Some D source revisions predate the four added bracket bodies. Preserve own body count.
  text='\n'.join(line for line in text.splitlines() if not ("BASE['HingePlate1_" in line or "BASE['HingePin1_" in line))
  ns={'__file__':str(R/'tools/modeling'/f'{family}_parts.py')};exec(compile(text,'own-source-family-blueprint','exec'),ns);S=SimpleNamespace(**ns)
  if not c['fold']:
   S.PARTS[:]=[p for p in S.PARTS if not (p['id'].startswith(('fold_shelf','shelf_middle_left','shelf_middle_right')))]
   S.add('shelf_middle_full',[-409,-148,1446],[409,303,1452],'glass',bevel=.5);S.add('shelf_middle_full_front',[-410,-153,1444],[410,-147,1454],'silver')
  if not c['metal_back']:
   for p in S.PARTS:
    if p['id']=='upper_back':p['material']='liner'
  # Two shallow storage compartments are visible; do not label them Fresh Custom on021.
  if model.endswith('021'):
   S.DRAWERS={id.replace('drawer_fresh_','drawer_storage_'):d for id,d in S.DRAWERS.items()}
   for p in S.PARTS:
    if p['parent']:p['parent']=p['parent'].replace('drawer_fresh_','drawer_storage_')
    if p['id'].startswith('fresh_') and p['id'].endswith('_front'):p['material']='smoke'
  if c['finish']=='메탈':S.MATERIALS['glass_face']=[(.72,.704,.666),.36,.15,0,1]
  if c['finish']=='스테인리스':S.MATERIALS['glass_face']=[(.49,.51,.50),.28,.75,0,1]
  S.AUX={'mullion_fold':dict(position_mm=[-8,-279,928],parent='door_upper_left',kind='rotation',axis=2,end=70)}
  if c['fold']:S.AUX['fold_shelf']=dict(position_mm=[0,0,0],parent=None,kind='translation',axis=1,end=210)
  S.FOLD=dict(available=c['fold'],node='fold_shelf' if c['fold'] else None,slide_mm=210 if c['fold'] else 0,stages=1 if c['fold'] else 0,status='manual one-stage style, distance estimated' if c['fold'] else 'official feature absent')
  for p in S.PARTS:
   if p['id']=='door_cooling_slot':p['lo'][1]=-275;p['hi'][1]=-269
   if p['id']=='front_floor_plinth':p['lo'][2]=17;p['hi'][2]=24
   if p['id'] in ['middle_light','lower_light']:p['lo'][1]=300;p['hi'][1]=305
  S.CONFIG=c;S.FAMILY=family;S.NOMINAL=c['whd']
  for id,h in S.DOORS.items():
   official=c['upper_official_max_deg'] if '_upper_' in id else None;h['official_max_deg']=official;h['evidence']['max_source']=c['product_url'] if official else None
  for d in S.DRAWERS.values():d.setdefault('parent',None);d.setdefault('baseline',[]);d.setdefault('official_travel_mm',None)
  return S
 if model.startswith(('T87','H87','M876','M616')):return tall_four(c)
 if model.startswith(('Q405','S8')):return stacked_or_side(c)
 raise ValueError('Family blueprint not yet configured '+sku)

def tall_four(c):
 sku=c['sku'];model=c['model'];text=(R/'tools/modeling/t876_parts.py').read_text('utf8').replace("SKU='T876MEE1H1.CKOR';MODEL='T876MEE1H1'",f"SKU='{sku}';MODEL='{model}'")
 ns={'__file__':str(R/'tools/modeling/t876_parts.py')};exec(compile(text,'own-tall-family-blueprint','exec'),ns);S=SimpleNamespace(**ns)
 is_m=model.startswith('M');upper0=902 if model.startswith('M616') else 857 if model.startswith('M876') else 859;lower1=860 if model.startswith('M616') else 815 if model.startswith('M876') else 807
 def zmap(z):
  if z<=807:return 27+(z-25)*(lower1-27)/(807-25) if is_m else z
  if z<859:return lower1+(z-807)*(upper0-lower1)/(859-807)
  return upper0+(z-859)*(c['whd'][1]-upper0)/(1787-859)
 def ymap(y):return -283+(y+349)*601/775 if model.startswith('M616') else y
 if not c['magic_count']:
  del S.DOORS['door_magic_right'];S.DOORS['door_upper_right']['baseline']+=['RightUpperPanel','RightGripUpperLip'];S.CUTS.pop('RightUpperDoorBack',None)
  S.PARTS[:]=[p for p in S.PARTS if not p['id'].startswith(('magic_','right_portal_latch'))]
  S.add('upper_right_door_liner',[14,-359,886],[448,-355,1738],'liner','door_upper_right',.8)
 if not c['fold']:
  S.PARTS[:]=[p for p in S.PARTS if p['parent'] not in ['fold_front','fold_rear']]
  S.add('shelf_right_plain',[5,-184,1478],[401,389,1484],'glass');S.add('shelf_right_plain_grip',[5,-191,1474],[401,-181,1486],'edge')
 else:
  for p in S.PARTS:
   if p['parent']=='fold_rear':p['parent']=None;p['lo'][2]+=8;p['hi'][2]+=8
   if p['parent']=='fold_front':p['parent']='fold_shelf'
 if is_m:
  # Own M-series source uses Frame/Panel IDs, not the T/H source's panels/backs.
  S.CUTS={'BodyCase':S.CUTS.pop('BodyCaseReused')};S.BASE['BodyCase'][1][2]=c['whd'][1]-20
  for id,h in list(S.DOORS.items()):
   if 'magic' in id:continue
   tier,side=id.split('_')[1:];prefix=tier.title()+('-1' if side=='left' else '1');h['baseline']=[prefix+'Frame',prefix+'Panel'];S.BASE[prefix+'Frame'][1][1]=-290 if model.startswith('M616') else -360
   if tier=='upper' and c['magic_count']:
    h['baseline'].remove(prefix+'Panel');magic='door_magic_'+side
    if magic not in S.DOORS:S.DOORS[magic]=dict(S.DOORS['door_magic_right'],parent=id,sign=-1)
    S.DOORS[magic]['baseline']=[prefix+'Panel'];S.DOORS[magic]['parent']=id
    x0,x1=(-455,-5) if side=='left' else (5,455);S.CUTS[prefix+'Frame']=[[[x0+24,-500,886],[x1-24,-300,1742]]]
   h['pivot_mm'][2]=859 if tier=='upper' else 25
  if c['magic_count']==2:
   S.DOORS['door_magic_left']['pivot_mm']=[-448,-453,859]
   S.PARTS[:]=[p for p in S.PARTS if p['id']!='upper_left_door_liner']
   for p in list(S.PARTS):
    if p['id'].startswith(('magic_carrier','magic_outer_back','magic_inner_seal')):
     q=dict(p);q['lo']=p['lo'].copy();q['hi']=p['hi'].copy();q['lo'][0],q['hi'][0]=-p['hi'][0],-p['lo'][0];q['id']='left_'+p['id'];q['parent']=p['parent'].replace('right','left');S.PARTS.append(q)
   for side,x0,x1 in [('left',-448,-14),('right',14,448)]:S.ring('outer_core_'+side,x0,x1,870,1776,-457,-417,8,'liner','door_magic_'+side)
   for side,x in [('left',-418),('right',414)]:S.add('side_LED_'+side,[x,-305,1150],[x+4,-298,1640],'light')
   for side,x0,x1 in [('left',-399,-20),('right',20,399)]:
    for name,a,b in [('floor',[x0,-180,880],[x1,-30,882]),('front',[x0,-180,882],[x1,-178,889]),('back',[x0,-32,882],[x1,-30,889]),('left',[x0,-178,882],[x0+2,-32,889]),('right',[x1-2,-178,882],[x1,-32,889])]:S.add('multi_corner_'+side+'_'+name,a,b,'clear_bin',bevel=.2)
  # Narrow 698mm M616 has plain freezer door backs, four split shelves and no MagicSpace.
  if model.startswith('M616'):
   S.PARTS[:]=[p for p in S.PARTS if not p['id'].startswith('basket_lower_')]
   for p in S.PARTS:
    if 'door_liner' in p['id']:p['lo'][0]=max(p['lo'][0],-409);p['hi'][0]=min(p['hi'][0],409)
   for h in S.DOORS.values():h['pivot_mm'][1]=-420 # maps to a front proxy axis; unverified
  for tier,z in [('upper',855),('lower',803)]:
   for side,a,b in [('left',-395,-35),('right',35,395)]:S.add('individual_grip_'+tier+'_'+side,[a,-457,z],[b,-428,z+4],'dark','door_'+tier+'_'+side,.5,'exterior')
 for side in ['right','left']:
  if 'door_magic_'+side in S.DOORS:
   x0,x1=(-425,-40) if side=='left' else (40,425);S.add('magic_white_back_'+side,[x0,-413,900],[x1,-409,1730],'liner','door_magic_'+side,.8)
 # Removable twelve-cell ice tray seen/identified by the exact ice-tray configuration.
 for name,a,b in [('floor',[-360,60,608],[-190,220,611]),('front',[-360,60,611],[-190,63,632]),('back',[-360,217,611],[-190,220,632]),('left',[-360,63,611],[-357,217,632]),('right',[-193,63,611],[-190,217,632])]:S.add('ice_tray_'+name,a,b,'liner','drawer_freezer_left_3',.5)
 for i in range(1,6):
  x=-360+i*170/6;S.add('ice_cell_'+str(i),[x,63,611],[x+2,217,630],'liner','drawer_freezer_left_3',.3)
 S.add('ice_cell_cross',[-357,139,611],[-193,141,630],'liner','drawer_freezer_left_3',.3)
 # Apply the exact model's height/depth layout mapping to newly authored detail geometry only.
 for p in S.PARTS:
  p['lo']=[p['lo'][0],ymap(p['lo'][1]),zmap(p['lo'][2])];p['hi']=[p['hi'][0],ymap(p['hi'][1]),zmap(p['hi'][2])]
  if model.startswith('M616') and p['id'].startswith('individual_grip_'):p['lo'][1]=-348.5;p['hi'][1]=-325
  if p.get('profile_mm'):p['profile_mm']=[[a if p['shape']=='profile_xz' else ymap(a),zmap(z)] for a,z in p['profile_mm']]
 for cuts in S.CUTS.values():
  for a,b in cuts:a[1],b[1],a[2],b[2]=ymap(a[1]),ymap(b[1]),zmap(a[2]),zmap(b[2])
 if not is_m and model.startswith('H'):S.BASE['BodyCaseReused'][1][2]=c['whd'][1]-20
 for id,h in S.DOORS.items():
  h['pivot_mm']=[h['pivot_mm'][0],ymap(h['pivot_mm'][1]),zmap(h['pivot_mm'][2])];official=c['upper_official_max_deg'] if '_upper_' in id else None
  h.update(max_deg=official or (110 if 'magic' in id or '_lower_' in id else 135),official_max_deg=official,visualization_motion=dict(inward_mm=0,forward_mm=0,source='authored display proxy, not measured'),evidence=dict(max_category='official_spec' if official else 'visualization_estimate',max_source=c['product_url'] if official else None,path_verified=False,installation_eligible=False))
  h['pose_deg']=h['max_deg'] if 'magic' not in id else 100
  h['range_status']=('official upper refrigerator '+str(h['max_deg']) if official else 'temporary visualization '+str(h['max_deg'])+'; official unconfirmed')
 for d in S.DRAWERS.values():d.update(parent=None,baseline=[],official_travel_mm=None)
 S.AUX={'mullion_fold':dict(position_mm=[-8,ymap(-348),zmap(889)],parent='door_upper_left',kind='rotation',axis=2,end=70)}
 if c['fold']:S.AUX['fold_shelf']=dict(position_mm=[0,0,0],parent=None,kind='translation',axis=1,end=210)
 S.FOLD=dict(available=c['fold'],node='fold_shelf' if c['fold'] else None,slide_mm=210 if c['fold'] else 0,stages=1 if c['fold'] else 0,status='one-stage style; travel estimated' if c['fold'] else 'official absent')
 if c['finish']=='글라스':S.MATERIALS['face']=[(.72,.696,.651),.16,0,0,1]
 if '화이트' in c['color']:S.MATERIALS['face']=[(.84,.85,.84),.35,.15,0,1]
 S.CONFIG=c;S.FAMILY='tall';S.NOMINAL=c['whd'];return S

def stacked_or_side(c):
 sku=c['sku'];model=c['model'];M=R/'models/lg/refrigerators'/sku;BASE={p['name']:[p['lo'],p['hi']] for p in read(M/'qa/baseline-cad.json')['bodies']};PARTS=[];DOORS={};DRAWERS={};CUTS={}
 mats={'face':[(.72,.704,.666),.36,.15,0,1],'case':[(.025,.026,.029),.44,.08,0,1],'dark':[(.007,.009,.011),.38,.03,0,1],'liner':[(.86,.89,.90),.29,0,0,1],'glass':[(.68,.80,.83),.10,0,.35,.34],'clear':[(.35,.43,.47),.13,0,.25,.35],'bin_edge':[(.065,.085,.10),.24,.20,0,.65],'smoke':[(.19,.23,.26),.22,0,.13,.70],'metal':[(.46,.51,.53),.24,.72,0,1],'light':[(.95,.98,1),.25,0,0,1]}
 if '그라파이트' in c['color']:mats['face']=[(.075,.085,.092),.34,.25,0,1]
 def add(id,lo,hi,material='liner',parent=None,bevel=0,scope='interior',**kw):PARTS.append(dict(id=id,lo=lo,hi=hi,material=material,parent=parent,bevel_mm=bevel,scope=scope,**kw))
 def bucket(id,x0,x1,y0,y1,z0,z1,parent,mat='clear',fh=None):
  fh=z1 if fh is None else z0+fh;add(id+'_floor',[x0,y0,z0],[x1,y1,z0+5],mat,parent,1);add(id+'_back',[x0,y1-5,z0+5],[x1,y1,z1],mat,parent,1)
  add(id+'_front',[x0,y0,z0+5],[x1,y0+5,fh],mat,parent,1)
  for name,a,b in [('L',x0,x0+5),('R',x1-5,x1)]:
   pts=[[y0,z0+5],[y1,z0+5],[y1,z1],[y0+18,z1],[y0,fh-5]];add(id+'_'+name,[a,y0,z0+5],[b,y1,z1],mat,parent,.6,shape='profile_yz',profile_mm=pts)
  add(id+'_grip',[x0+6,y0-3,fh-10],[x1-6,y0+6,fh-4],'bin_edge',parent,.7)
 def cavity(id,x0,x1,z0,z1,front,back):
  CUTS.setdefault('BodyCaseReused',[]).append([[x0,front-3,z0],[x1,back+8,z1]])
  for name,a,b in [('back',[x0,back,z0],[x1,back+8,z1]),('floor',[x0,front,z0],[x1,back,z0+6]),('ceiling',[x0,front,z1-6],[x1,back,z1]),('left',[x0,front,z0+6],[x0+6,back,z1-6]),('right',[x1-6,front,z0+6],[x1,back,z1-6])]:add(id+'_'+name,a,b,bevel=1)
 def door(id,pivot,sign,names,parent=None,max_deg=120):
  DOORS[id]=dict(pivot_mm=pivot,sign=sign,parent=parent,max_deg=max_deg,pose_deg=max_deg,official_max_deg=None,range_status='temporary visualization cap; exact official maximum unconfirmed',baseline=names,visualization_motion=dict(inward_mm=0,forward_mm=0),evidence=dict(max_category='visualization_estimate',max_source=None,path_verified=False,installation_eligible=False))
 def drawer(id,parent_door,x0,x1,y0,y1,z0,z1,travel,mat='smoke',fh=None):
  DRAWERS[id]=dict(parent=None,parent_door=parent_door,travel_mm=travel,official_travel_mm=None,minimum_door_open_deg=90,travel_status='visualization estimate, not measured',baseline=[]);bucket(id,x0,x1,y0,y1,z0,z1,id,mat,fh)
 def shelf(id,x0,x1,z,y0,y1):add(id+'_glass',[x0,y0,z],[x1,y1,z+6],'glass',bevel=.5);add(id+'_edge',[x0,y0-4,z-2],[x1,y0+2,z+8],'metal',bevel=.7)
 if model.startswith('Q'):
  cavity('upper',-318,318,822,1828,-282,310);cavity('freezer',-318,318,45,748,-282,310)
  for tier,z0,z1 in [('upper',805,1860),('lower',22,764.5)]:
   door('door_'+tier+'_right',[348.5,-300,z0],1,[tier.title()+'Seal',tier.title()+'DoorBack',tier.title()+'GlassPanel']);CUTS[tier.title()+'Seal']=[[[ -325,-500,z0+15],[325,-250,z1-15]]]
   add(tier+'_door_liner',[-306,-285,z0+30],[306,-278,1818 if tier=='upper' else z1-32],'liner','door_'+tier+'_right',2)
  for z in [1560,1370]:shelf('upper_shelf_'+str(z),-306,306,z,-169,303)
  drawer('drawer_veg','door_upper_right',-304,304,-172,300,1042,1220,200);drawer('drawer_storage','door_upper_right',-304,304,-172,300,855,1020,190)
  for z in [1230,1030]:shelf('crisper_cover_'+str(z),-306,306,z,-177,303)
  for n,z in enumerate([1650,1400,1110]):bucket('upper_basket_'+str(n),-298,298,-277,-176,z,z+102,'door_upper_right')
  for n,z0,z1,fh in [(1,555,711,80),(2,318,536,195),(3,68,300,218)]:drawer('drawer_freezer_'+str(n),'door_lower_right',-304,304,-261,299,z0,z1,215,'clear',fh)
  bucket('ice_tray',-270,-100,95,245,635,661,'drawer_freezer_1','liner')
  for z in [575,625,675]:
   for x in [-210,20]:add('back_molding_'+str(z)+'_'+str(x),[x,306,z],[x+155,310,z+4],'metal')
  add('upper_filter',[-60,302,1510],[60,310,1540]);add('upper_LED',[-270,-240,1817],[270,-215,1821],'light');add('door_cooling',[-280,-277,1798],[280,-272,1803],'dark')
 else:
  for side,x0,x1 in [('left',-426,-87),('right',-35,426)]:
   cavity('inside_'+side,x0,x1,45,1750,-341.5,414);prefix=side.title();names=[id for id in BASE if id.startswith(prefix) and ('Door' in id or 'Panel' in id or 'Seal' in id or 'Grip' in id)]
   for id in names:
    if id.endswith('DoorBack'):BASE[id][1][1]=-355
   magic=side=='right' and c['magic_count']>0
   if magic:names.remove('RightUpperPanel')
   door('door_'+side,[(-456.5 if side=='left' else 456.5),-350,25],-1 if side=='left' else 1,names)
   sx0,sx1=(-438,-80) if side=='left' else (-43,438);CUTS[prefix+'Seal']=[[[sx0,-500,45],[sx1,-250,1768]]]
   if magic:
    door('door_magic_right',[448,-453,850],1,['RightUpperPanel']+(['MagicSpaceLever'] if 'MagicSpaceLever' in BASE else []),'door_right',110);CUTS['RightDoorBack']=[[[ -32,-500,880],[427,-300,1745]]]
    add('right_lower_liner',[x0+12,-355,60],[x1-12,-348,817],'liner','door_right',2)
    for name,a,b in [('L',[-43,-400,854],[-28,-350,1760]),('R',[428,-400,854],[443,-350,1760]),('top',[-43,-400,1745],[443,-350,1760]),('base',[-43,-400,854],[443,-350,869])]:add('magic_carrier_'+name,a,b,'liner','door_right')
    add('magic_back_white',[-32,-406,873],[427,-400,1742],'liner','door_magic_right',2)
   else:add('door_liner_'+side,[x0+12,-355,60],[x1-12,-348,1740],'liner','door_'+side,2)
   for z in [1420,1150,850]:shelf('shelf_'+side+'_'+str(z),x0+10,x1-10,z,-183,405)
   shelf('produce_cover_'+side,x0+10,x1-10,615,-190,405)
   drawer('drawer_'+side+'_1','door_'+side,x0+12,x1-12,-182,401,342,600,260)
   drawer('drawer_'+side+'_2','door_'+side,x0+12,x1-12,-182,401,68,325,260)
   zs=[1450,1200,975,570,330] if side=='left' else [1450,1180,820,365]
   for n,z in enumerate(zs):bucket('basket_'+side+'_'+str(n),x0+16 if side=='left' else -8,-118 if side=='left' else x1-16,-338,-231,z,z+108,'door_'+side)
   add('LED_'+side,[x0+35,-245,1736],[x1-35,-225,1741],'light')
   for n,z in enumerate([1640,1430,1170]):
    add('air_grille_'+side+'_'+str(n),[x0+40,407,z],[x1-40,414,z+9],'dark')
  CUTS['BodyCaseReused'].append([[-184,-345,1752],[184,-322,1780]])
  add('upper_display',[-180,-333,1756],[180,-324,1776],'dark',scope='exterior')
  if c['magic_count']:add('hidden_magic_button',[440,-451,857],[447,-439,876],'dark','door_magic_right',scope='exterior')
 def base_material(id):
  if 'Panel' in id or id in ['LeftDoor','RightDoor']:return 'face'
  if 'Seal' in id:return 'dark'
  return 'case' if 'Case' in id or 'DoorBack' in id else 'metal' if 'Hinge' in id else 'dark'
 return SimpleNamespace(M=M,MODEL=model,SKU=sku,BASE=BASE,PARTS=PARTS,DOORS=DOORS,DRAWERS=DRAWERS,CUTS=CUTS,MATERIALS=mats,AUX={},FOLD=dict(available=False,node=None,slide_mm=0,stages=0,status='absent'),CONFIG=c,FAMILY='Q' if model.startswith('Q') else 'side-by-side',NOMINAL=c['whd'],base_material=base_material)
