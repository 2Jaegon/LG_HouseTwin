"""Continue preserved exterior parts; exact per-SKU layout and bounded illustrative motion.

All coordinates mm/Z-up/-Y-front. Hidden dimensions/material values are photo estimates.
No reconstructed motion is eligible for real installation approval.
"""
from pathlib import Path
import json,re,hashlib
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/kimchi-20261203'
def read(p):return json.loads(p.read_text('utf-8-sig'))
def write(p,q):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
from types import SimpleNamespace
import math

def build(sku):
 m=R/'models/lg/kimchi-refrigerators'/sku;c=read(m/'metadata/model-configuration.json');baseline=read(m/'qa/baseline-blend.json');official=read(m/'references/official-product.json');val=lambda key:next((x['value'] for x in official['fields'] if x['label']==key),None)
 W,H,DEP=c['whd_mm'];w=W/2;front=-DEP/2;rear=DEP/2;chest='뚜껑' in c['product_type'];two=c['doors'] in ['2도어','4도어'];parts=[];nodes={};cuts={};base={};original={x['id']:x for x in baseline['parts']}
 all_lo=[min(p['lo'][i] for p in original.values()) for i in range(3)];all_hi=[max(p['hi'][i] for p in original.values()) for i in range(3)];target_lo=[-w,front,0];target_hi=[w,rear,H]
 for name,p in original.items():
  lo=[target_lo[i]+(p['lo'][i]-all_lo[i])*(target_hi[i]-target_lo[i])/(all_hi[i]-all_lo[i]) for i in range(3)];hi=[target_lo[i]+(p['hi'][i]-all_lo[i])*(target_hi[i]-target_lo[i])/(all_hi[i]-all_lo[i]) for i in range(3)];base[name]=[lo,hi]
 def add(id,a,b,mat='liner',parent=None,bevel=0.8):
  assert all(x<y for x,y in zip(a,b)),(id,a,b)
  p=dict(id=id,lo=a,hi=b,material=mat,parent=parent,bevel_mm=bevel,category='visualization_estimate');parts.append(p);return p
 def ring(id,a,b,t,mat,parent=None):
  x,y,z=a;X,Y,Z=b
  for n,lo,hi in [('left',[x,y,z],[x+t,Y,Z]),('right',[X-t,y,z],[X,Y,Z]),('top',[x+t,y,Z-t],[X-t,Y,Z]),('bottom',[x+t,y,z],[X-t,Y,z+t])]:add(id+'_'+n,lo,hi,mat,parent)
 def binbox(id,a,b,parent=None,mat='clear',lid=False,accessory=False):
  x,y,z=a;X,Y,Z=b;t=3
  add(id+'_floor',[x+t,y+t,z],[X-t,Y-t,z+3],mat,parent)
  for n,lo,hi in [('front',[x,y,z+2],[X,y+t,Z]),('back',[x,Y-t,z+2],[X,Y,Z]),('left',[x,y+t,z+2],[x+t,Y-t,Z]),('right',[X-t,y+t,z+2],[X,Y-t,Z])]:
   p=add(id+'_'+n,lo,hi,mat,parent)
   if n in ['left','right']:
    p['shape']='profile_yz';p['profile_mm']=[[y+t,z+2],[Y-t,z+2],[Y-t,Z-8],[Y-14,Z],[y+15,Z],[y+t,Z-10]]
  add(id+'_grip',[x+15,y-2,Z-14],[X-15,y+3,Z-7],'rail',parent)
  if lid:
   add(id+'_lid',[x-1,y-1,Z],[X+1,Y+1,Z+5],'lid',parent,2)
   for side,xx in [('l',x-3),('r',X-3)]:add(id+'_clip_'+side,[xx,(y+Y)/2-15,Z-7],[xx+6,(y+Y)/2+15,Z+6],'lid',parent)
   add(id+'_lid_handle',[x+(X-x)*.3,y+12,Z+5],[x+(X-x)*.7,y+21,Z+11],'rail',parent)
  if accessory:
   for p in parts:
    if p['id'].startswith(id+'_'):p['accessory']=True;p['container_id']=id
 def container_grid(prefix,count,a,b,parent=None,rows_override=None,top_align=False):
  if not count:return
  x,y,z=a;X,Y,Z=b;cols=2 if X-x>420 else 1;rows=rows_override or (2 if count>cols else 1);levels=math.ceil(count/(cols*rows));cw=(X-x)/cols;cd=(Y-y)/rows;h=min(280 if top_align else 160,(Z-z)/levels-12)
  if top_align:z=Z-levels*(h+12)
  for i in range(count):
   col=i%cols;row=(i//cols)%rows;level=i//(cols*rows);xx=x+col*cw+7;yy=y+row*cd+7;zz=z+level*(h+12)
   binbox(prefix+f'_{i+1:02}',[xx,yy,zz],[xx+cw-14,yy+cd-14,zz+h],parent,'kimchi',True,True)
 count_text=val('김치통 개수') or '';ns=[int(x) for x in re.findall(r'\d+',count_text)];total=ns[0] if ns else 0
 if chest:
  lid_names=sorted(n for n in base if re.fullmatch(r'ChestLid_\d+',n));assert len(lid_names)==(2 if two else 1)
  case=next(n for n in base if n in ['ChestCase','ChestCaseReused']);body_top=base[case][1][2];bodyfront=base[case][0][1];bodyrear=base[case][1][1];cw=(W-72-(16 if two else 0))/(2 if two else 1)
  wells=[]
  for i,name in enumerate(lid_names):
   lo,hi=base[name];node='lid_'+str(i+1);nodes[node]=dict(kind='rotation',axis=0,sign=-1,anchor_mm=[(lo[0]+hi[0])/2,hi[1]-12,lo[2]],max_deg=90,official_max_deg=None,software_limit_status='temporary_visualization',travel_mm=None)
   for n in base:
    if re.search(r'_(\d+)$',n) and n.startswith(('ChestLid','ChestGripShadow','ChestHandleTrim')) and n.endswith('_'+str(i)):original[n]['parent']=node
   x=-w+36+i*(cw+16);a=[x,bodyfront+36,125];b=[x+cw,bodyrear-36,body_top+7];wells.append((a,b));cuts.setdefault(case,[]).append([a,b]);
   if 'ChestTopRim' in base:cuts.setdefault('ChestTopRim',[]).append([a,[b[0],b[1],H]])
   add('well_'+str(i)+'_floor',[a[0],a[1],a[2]],[b[0],b[1],a[2]+3],'metal')
   for n,aa,bb in [('left',[a[0],a[1],a[2]],[a[0]+3,b[1],body_top]),('right',[b[0]-3,a[1],a[2]],[b[0],b[1],body_top]),('front',[a[0]+3,a[1],a[2]],[b[0]-3,a[1]+3,body_top]),('back',[a[0]+3,b[1]-3,a[2]],[b[0]-3,b[1],body_top])]:add('well_'+str(i)+'_'+n,aa,bb,'metal')
   z=lo[2]-6;add('lid_'+str(i)+'_inner',[lo[0]+15,lo[1]+16,z],[hi[0]-15,hi[1]-16,z+5],'liner' if c['model'].startswith('K135') else 'dark',node,4)
   x,y,X,Y=lo[0]+10,lo[1]+10,hi[0]-10,hi[1]-10
   for side,a,b in [('left',[x,y,z-2],[x+3,Y,z+2]),('right',[X-3,y,z-2],[X,Y,z+2]),('front',[x+3,y,z-2],[X-3,y+3,z+2]),('rear',[x+3,Y-3,z-2],[X-3,Y,z+2])]:add('lid_seal_'+str(i)+'_'+side,a,b,'gasket',node)
   cx=(lo[0]+hi[0])/2;cy=(lo[1]+hi[1])/2;add('lid_filter_'+str(i),[cx-36,cy-34,z-10],[cx+36,cy+34,z],'liner',node)
   for j in range(6):add(f'lid_filter_{i}_vent{j}',[cx-22+j*8,cy-18,z-10.5],[cx-20+j*8,cy+18,z-10],'dark',node,.1)
  dist=ns[1:] if len(ns)>1 else [total];assert sum(dist)==total or len(wells)==1,(sku,dist)
  for i,(a,b) in enumerate(wells):container_grid('kimchi_well'+str(i),dist[i] if i<len(dist) else total//len(wells),[a[0]+4,a[1]+4,145],[b[0]-4,b[1]-4,body_top-12],top_align=True)
 else:
  assert 'BodyCase' in base
  # Preserve the exterior master but open actual three compartment cavities.
  upper_ids=[n for n in base if n.startswith('Upper') and n.endswith('Panel')];assert len(upper_ids)==(2 if c['doors']=='4도어' else 1)
  up_bottom=min(base[n][0][2] for n in upper_ids);mid_lo=base['MiddlePanel'][0][2];mid_hi=base['MiddlePanel'][1][2];low_lo=base['LowerPanel'][0][2];low_hi=base['LowerPanel'][1][2];bodyfront=base['BodyCase'][0][1];back=rear-60;inner_x=w-32
  base['TopCap']=[[-w+10,bodyfront+2,H-34],[w-10,rear-8,H-5]]
  zones=[('upper',up_bottom+25,H-58),('middle',mid_lo+15,mid_hi-12),('lower',low_lo+22,low_hi-14)]
  for name,z,Z in zones:
   cuts.setdefault('BodyCase',[]).append([[-inner_x,bodyfront-2,z],[inner_x,back,Z]])
   add(name+'_back',[-inner_x,back-4,z],[inner_x,back,Z],'metal' if name=='upper' and (c['metal_fresh']=='O' or c['model'].startswith('Z495')) else 'liner')
   for s in [-1,1]:add(name+('_left' if s<0 else '_right'),[(-inner_x if s<0 else inner_x-3),bodyfront,z],[(-inner_x+3 if s<0 else inner_x),back,Z])
   add(name+'_floor',[-inner_x,bodyfront,z],[inner_x,back,z+4]);add(name+'_ceiling',[-inner_x,bodyfront,Z-4],[inner_x,back,Z])
  for name,zz,ZZ in [('middle',mid_lo,mid_hi),('lower',low_lo,low_hi)]:
   node='drawer_'+name;travel=min(400,DEP*.53);nodes[node]=dict(kind='translation',axis=1,sign=-1,anchor_mm=[0,0,0],travel_mm=travel,official_travel_mm=None,software_limit_status='temporary_visualization')
   for n in base:
    if n.startswith(name.title()):original[n]['parent']=node
   if 'HandleLowerLip'+('0' if name=='middle' else '1') in original:original['HandleLowerLip'+('0' if name=='middle' else '1')]['parent']=node
   binbox(name+'_basket',[-inner_x+8,bodyfront+8,zz+25],[inner_x-8,back-12,ZZ-15],node,'liner')
   if c['model'].startswith('Z386') and name=='middle':
    add('middle_tray',[-inner_x+15,bodyfront+15,ZZ-70],[inner_x-15,back-20,ZZ-65],'clear',node)
   for s in [-1,1]:
    xx=s*(inner_x-4);add(name+'_slide'+str(s),[xx-3,bodyfront+12,zz+50],[xx+3,back-15,zz+65],'rail',node)
   for j in range(12):add(name+'_vent'+str(j),[-inner_x+27+j*(2*inner_x-54)/12,back-10,ZZ-60],[-inner_x+31+j*(2*inner_x-54)/12,back-7,ZZ-35],'dark',node,.3)
  maxdeg=int(re.search(r'\d+',c['upper_angle_text'])[0]) if c['upper_angle_text'] else 110
  for i,id in enumerate(upper_ids):
   lo,hi=base[id];s=1 if len(upper_ids)==1 or (lo[0]+hi[0])>0 else -1;node='door_right' if s>0 else 'door_left';nodes[node]=dict(kind='rotation',axis=2,sign=s,anchor_mm=[s*(w-17),front+47,up_bottom],max_deg=maxdeg,official_max_deg=maxdeg,software_limit_status='official_upper_angle_only',path_status='photo_reconstructed_unverified',compound_visualization=c['installation_type']=='fit_max')
   for n in base:
    if n.startswith(id[:-5]):original[n]['parent']=node
   doorback=base[id[:-5]+'Frame'][1][1]
   add(node+'_liner',[lo[0]+10,doorback+1,lo[2]+12],[hi[0]-10,doorback+7,hi[2]-12],'liner',node,4)
   ring(node+'_gasket',[lo[0]+5,doorback-1,lo[2]+6],[hi[0]-5,doorback+4,hi[2]-6],5,'gasket',node)
   if s<0 and len(upper_ids)>1:add('left_door_mullion',[hi[0]-5,doorback+5,lo[2]+20],[hi[0]+10,doorback+22,hi[2]-25],'liner',node)
   if len(upper_ids)>1 or not c['model'].startswith('Z330'):
    for j,f in enumerate([.30,.72] if c['model'].startswith('Z484') else [.12,.42,.75] if len(upper_ids)>1 else [.15,.72]):
     z=lo[2]+(hi[2]-lo[2])*f;binbox(node+'_basket'+str(j),[lo[0]+25,doorback+12,z],[hi[0]-25,doorback+105,z+92],node,'clear')
  shelves=int(val('강화유리 선반')) if (val('강화유리 선반') or '').isdigit() else (6 if c['model'].startswith('Z403') else 4);split=c['model'].startswith(('Z495','Z490','Z403','Z484'));levels=shelves//2 if split else shelves
  if split and not c['model'].startswith('Z484'):add('upper_divider',[-5,bodyfront,up_bottom+25],[5,back,H-58])
  if c['model'].startswith('Z484'):add('upper_rear_shelf_rail',[-5,back-12,up_bottom+280],[5,back-4,H-210],'rail')
  for k in range(levels):
   z=up_bottom+(475+k*210 if c['model'].startswith('Z484') else 155+k*(H-up_bottom-260)/max(levels,1))
   for j in range(2 if split else 1):
    a=-inner_x+12+(inner_x if split else 0)*j;b=(0 if j==0 else inner_x)-12 if split else inner_x-12
    add(f'shelf_{j}_{k}',[a,bodyfront+12,z],[b,back-8,z+4],'glass')
    add(f'shelf_{j}_{k}_trim',[a,bodyfront+10,z-2],[b,bodyfront+17,z+6],'rail')
    if c['model'].startswith(('Z330','Z490','Z403')):add(f'cold_guard_{j}_{k}',[a,bodyfront+8,z+5],[b,bodyfront+11,z+110],'clear')
    if c['model'].startswith('Z386') and k in [1,2]:add(f'cold_guard_{j}_{k}',[a,bodyfront+8,z+5],[b,bodyfront+11,z+95],'clear')
  if c['model'].startswith(('Z386','Z484')):
   for j in range(2 if len(upper_ids)>1 else 1):
    a=-inner_x+12+(inner_x if len(upper_ids)>1 else 0)*j;b=(-12 if j==0 else inner_x-12) if len(upper_ids)>1 else inner_x-12
    binbox('upper_fresh_'+str(j),[a,bodyfront+10,up_bottom+32],[b,back-15,up_bottom+(250 if c['model'].startswith('Z484') else 150)],None,'clear')
  if len(upper_ids)>1:
   add('upper_control_strip',[-w+20,bodyfront-1,H-64],[w-20,bodyfront+3,H-34],'dark')
   for j in range(9):add('upper_control_mark_'+str(j),[-75+j*17,bodyfront-1.4,H-49],[-72+j*17,bodyfront-.9,H-45],'liner',None,.1)
  add('upper_display',[-75,back-8,H-155],[75,back-3,H-134],'dark')
  add('upper_light',[-inner_x+35,bodyfront+25,H-63],[inner_x-35,bodyfront+42,H-59],'light')
  add('upper_filter',[-55,back-10,H-210],[55,back-3,H-170],'liner')
  for j in range(7):add('filter_slot_'+str(j),[-42+j*13,back-11,H-198],[-39+j*13,back-10,H-181],'dark',None,.2)
  if len(ns)>=4:distribution=ns[1:4]
  elif c['model'].startswith('Z330'):distribution=[0,2,2]
  else:distribution=[0,total//2,total-total//2]
  assert sum(distribution)==total,(sku,ns,distribution)
  upper_n,middle_n,lower_n=distribution
  container_grid('kimchi_upper',upper_n,[-inner_x+20,bodyfront+30,up_bottom+170],[inner_x-20,back-25,H-120],rows_override=1 if c['model'].startswith(('Z386','Z403')) else 2)
  container_grid('kimchi_middle',middle_n,[-inner_x+20,bodyfront+25,mid_lo+35],[inner_x-20,back-25,mid_hi-22],'drawer_middle')
  container_grid('kimchi_lower',lower_n,[-inner_x+20,bodyfront+25,low_lo+35],[inner_x-20,back-25,low_hi-22],'drawer_lower')
 parents={n:original[n].get('parent') for n in base}
 return SimpleNamespace(M=m,C=c,BASE=base,CUTS=cuts,PARTS=parts,NODES=nodes,PARENTS=parents,CONTAINER_COUNT=total,CHEST=chest)

if __name__=='__main__':
 for it in read(D/'selection.json')['models']:
  s=build(it['sku']);write(s.M/'metadata/geometry-plan.json',dict(units='mm',up='Z',front='-Y',origin='floor_center',base=s.BASE,cuts=s.CUTS,parts=s.PARTS,nodes=s.NODES,parents=s.PARENTS,container_count=s.CONTAINER_COUNT,all_hidden_dimensions_estimated=True));print(it['model'],len(s.BASE),len(s.PARTS))
