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
   for side,x0,x1 in [('left',-399,-20),('right',20,399)]:S.bin('multi_corner_'+side,x0,x1,-180,-30,878,10,None)
  # Narrow 698mm M616 has plain freezer door backs, four split shelves and no MagicSpace.
  if model.startswith('M616'):
   S.PARTS[:]=[p for p in S.PARTS if not p['id'].startswith('basket_lower_')]
   for p in S.PARTS:
    if 'door_liner' in p['id']:p['lo'][0]=max(p['lo'][0],-409);p['hi'][0]=min(p['hi'][0],409)
   for h in S.DOORS.values():h['pivot_mm'][1]=-420 # maps to a front proxy axis; unverified
  for tier,z in [('upper',855),('lower',803)]:
   for side,a,b in [('left',-395,-35),('right',35,395)]:S.add('individual_grip_'+tier+'_'+side,[a,-457,z],[b,-428,z+4],'dark','door_'+tier+'_'+side,.5,'exterior')
 # Apply the exact model's height/depth layout mapping to newly authored detail geometry only.
 for p in S.PARTS:
  p['lo']=[p['lo'][0],ymap(p['lo'][1]),zmap(p['lo'][2])];p['hi']=[p['hi'][0],ymap(p['hi'][1]),zmap(p['hi'][2])]
  if p.get('profile_mm'):p['profile_mm']=[[a if p['shape']=='profile_xz' else ymap(a),zmap(z)] for a,z in p['profile_mm']]
 for cuts in S.CUTS.values():
  for a,b in cuts:a[1],b[1],a[2],b[2]=ymap(a[1]),ymap(b[1]),zmap(a[2]),zmap(b[2])
 if not is_m and model.startswith('H'):S.BASE['BodyCaseReused'][1][2]=c['whd'][1]-20
 for id,h in S.DOORS.items():
  h['pivot_mm']=[h['pivot_mm'][0],ymap(h['pivot_mm'][1]),zmap(h['pivot_mm'][2])];official=c['upper_official_max_deg'] if '_upper_' in id else None
  h.update(max_deg=official or (110 if 'magic' in id or '_lower_' in id else 135),official_max_deg=official,visualization_motion=dict(inward_mm=0,forward_mm=0,source='authored display proxy, not measured'),evidence=dict(max_category='official_spec' if official else 'visualization_estimate',max_source=c['product_url'] if official else None,path_verified=False,installation_eligible=False))
  h['pose_deg']=h['max_deg'] if 'magic' not in id else 100
 for d in S.DRAWERS.values():d.update(parent=None,baseline=[],official_travel_mm=None)
 S.AUX={'mullion_fold':dict(position_mm=[-8,ymap(-348),zmap(889)],parent='door_upper_left',kind='rotation',axis=2,end=70)}
 if c['fold']:S.AUX['fold_shelf']=dict(position_mm=[0,0,0],parent=None,kind='translation',axis=1,end=210)
 S.FOLD=dict(available=c['fold'],node='fold_shelf' if c['fold'] else None,slide_mm=210 if c['fold'] else 0,stages=1 if c['fold'] else 0,status='one-stage style; travel estimated' if c['fold'] else 'official absent')
 if c['finish']=='글라스':S.MATERIALS['face']=[(.72,.696,.651),.16,0,0,1]
 if '화이트' in c['color']:S.MATERIALS['face']=[(.84,.85,.84),.35,.15,0,1]
 S.CONFIG=c;S.FAMILY='tall';S.NOMINAL=c['whd'];return S
