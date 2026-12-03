"""Incremental v2: classify existing small containers; sourced surface printing only.

No mechanical values or physical installation rules are inferred from these photos.
"""
from pathlib import Path
import json,copy,hashlib
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/kimchi-20261203';V=D/'details-v2'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,q):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

def revise_plan(m,small):
 p=read(m/'metadata/geometry-plan.json')
 if p.get('details_revision')=='v2':
  baseline=next(x for x in read(V/'baseline.json')['models'] if x['sku']==m.name)
  p['parts']=[{k:v for k,v in q.items() if k!='node'} for q in baseline['motion']['parts']]
  for key in ['details_revision','small_container_count','small_included_in_total']:p.pop(key,None)
 old=copy.deepcopy(p);code=m.name.split('.')[0]
 if not small:return p,[]
 parts=p['parts'];groups={}
 for x in parts:
  if x.get('accessory'):groups.setdefault(x['container_id'],[]).append(x)
 changed=[]
 def refit(id,a,b,small_type=False):
  ps=groups[id];lo=[min(x['lo'][i] for x in ps if not x['id'].endswith(('clip_l','clip_r','grip','lid_handle'))) for i in range(3)];hi=[max(x['hi'][i] for x in ps if not x['id'].endswith(('clip_l','clip_r','grip','lid_handle'))) for i in range(3)]
  factors=[(b[i]-a[i])/(hi[i]-lo[i]) for i in range(3)]
  def pt(v):return [a[i]+(v[i]-lo[i])*factors[i] for i in range(3)]
  for x in ps:
   x['lo']=pt(x['lo']);x['hi']=pt(x['hi'])
   if x.get('profile_mm'):x['profile_mm']=[[a[1]+(y-lo[1])*factors[1],a[2]+(z-lo[2])*factors[2]] for y,z in x['profile_mm']]
   x['container_type']='small' if small_type else 'main';x['shape_basis']='exact-SKU official photo; dimensions estimated';changed.append(x['id'])
  if not small_type:return
  x,y,z=a;X,Y,Z=b;w=X-x;dep=Y-y
  # A molded front recess and two open rectangular grip loops: actual separate solids.
  extra=[('front_inset',[x+w*.12,y-1,z+(Z-z)*.15],[X-w*.12,y+1,Z-20]),('rim_front',[x-1,y-2,Z-7],[X+1,y+2,Z-3]),('rim_back',[x-1,Y-2,Z-7],[X+1,Y+2,Z-3])]
  for j,yy in enumerate([y+dep*.12,Y-dep*.23]):
   for n,aa,bb in [('left',[x+w*.22,yy,Z],[x+w*.26,yy+dep*.11,Z+5]),('right',[x+w*.74,yy,Z],[x+w*.78,yy+dep*.11,Z+5]),('bar',[x+w*.22,yy,Z+3],[x+w*.78,yy+3,Z+7])]:extra.append((f'loop{j}_{n}',aa,bb))
  for n,aa,bb in extra:
   q=dict(id=id+'_'+n,lo=aa,hi=bb,material='kimchi' if n=='front_inset' else 'lid',parent=None,bevel_mm=1.2,category='visualization_estimate',accessory=True,container_id=id,container_type='small',shape_basis='exact-SKU official photo; dimensions estimated');parts.append(q);changed.append(q['id'])
 if code.startswith(('Z495','Z484')):
  ids=sorted(k for k in groups if k.startswith('kimchi_upper'));assert len(ids)==small
  shelf=next(x for x in parts if x['id']=='shelf_0_0');width=2*(abs(shelf['lo'][0])-8);left=-width/2;cw=width/4;front=shelf['lo'][1]+25
  if code.startswith('Z484'):
   fresh=next(x for x in parts if x['id']=='upper_fresh_0_front');bottom=fresh['hi'][2]+12;levels=[bottom,shelf['hi'][2]+8];height=185;depth=220
  else:
   levels=[shelf['hi'][2]+8,next(x for x in parts if x['id']=='shelf_0_1')['hi'][2]+8];height=205;depth=235
  for i,id in enumerate(ids):
   xx=left+(i%4)*cw+7;zz=levels[i//4];refit(id,[xx,front,zz],[xx+cw-14,front+depth,zz+height],True)
 else:
  ids=sorted(k for k in groups if k.startswith('kimchi_well1'));assert len(ids)==5 and small==2
  ps=[x for id in ids for x in groups[id]];x=min(q['lo'][0] for q in ps)+5;X=max(q['hi'][0] for q in ps)-5;y=min(q['lo'][1] for q in ps)+3;Y=max(q['hi'][1] for q in ps)-3;top=max(q['hi'][2] for q in ps)-14;mid=(y+Y)/2;h=260
  # Right5 = rear2 main + front1 main below + front2 small above. Left4 unchanged.
  layouts=[([x,y,top-2*h-15],[X,mid-6,top-h-15]),([x,mid+6,top-2*h-15],[X,Y,top-h-15]),([x,mid+6,top-h],[X,Y,top])]
  for id,(a,b) in zip(ids[:3],layouts):refit(id,a,b)
  for j,id in enumerate(ids[3:]):
   xx=x+j*(X-x)/2+4;refit(id,[xx,y,top-h],[xx+(X-x)/2-8,mid-6,top],True)
 p['small_container_count']=small;p['small_included_in_total']=True;p['details_revision']='v2';assert p['nodes']==old['nodes'] and p['container_count']==old['container_count']
 return p,changed

def prints(m,c,p):
 from PIL import Image
 code=c['model'];spec=[];by={x['id']:x for x in p['parts']};base=p['base']
 def surface(id,img,rect,target,label,axis='front',parent=None):
  # target = center in CAD mm, width and height in local surface coordinates.
  spec.append(dict(id='print_'+id,image='large-m'+img+'.jpg',crop_px=rect,target=target,axis=axis,parent=parent,label=label,source_category='official_photo_surface_print',dimensions_status='photo_estimate',mechanical_use=False))
 def face(id,img,rect,part,label,width=None,height=None):
  q=by[part] if part in by else dict(lo=base[part][0],hi=base[part][1]);a,b=q['lo'],q['hi'];surface(id,img,rect,[(a[0]+b[0])/2,a[1]-(1.5 if part=='upper_filter' else .25),(a[2]+b[2])/2,width or (b[0]-a[0])*.96,height or (b[2]-a[2])*.9],label,parent=q.get('parent'))
 if code.startswith('Z386'):
  face('fresh_filter','04',[710,417,791,440],'upper_filter','Pure Fresh Filter',100,27)
  face('fresh_bin','04',[726,709,770,724],'upper_fresh_0_front','신선보관실',70,20)
  face('cold_guard','04',[728,603,770,620],'cold_guard_0_1','신선보관실',70,22)
  q=by['upper_light'];a,b=q['lo'],q['hi'];surface('door_cooling','04',[626,245,873,257],[0,a[1]-.3,b[2]-7,260,12],'DOOR COOLING+')
 elif code.startswith(('Z495','Z484','Z490','Z330')):
  img='02' if code.startswith('Z484') else '03';rect=[634,179,862,225] if code.startswith('Z484') else [578,174,923,192] if code.startswith('Z490') else [629,175,862,225] if code.startswith('Z495') else [540,199,933,230]
  if 'upper_control_strip' in by:face('controls',img,rect,'upper_control_strip','LG / controls / status icons',460 if code.startswith(('Z495','Z484')) else 620,26)
  else:
   a,b=base['TopCap'];surface('controls',img,rect,[0,a[1]-.4,c['whd_mm'][1]-20,560,27],'LG / controls / ThinQ')
  if code.startswith('Z484'):
   face('airflow',img,[692,335,809,389],'upper_filter','Multi Air Flow',105,39)
   for j,rect in enumerate([[618,701,661,715],[839,701,884,715]]):face('fresh_bin'+str(j),img,rect,'upper_fresh_'+str(j)+'_front','신선보관실',70,22)
  if code.startswith(('Z490','Z330')):
   for q in p['parts']:
    if q['id'].startswith('cold_guard_'):
     face(q['id'],img,[594,313,653,340] if code.startswith('Z490') else [719,335,781,362],q['id'],'vegetable / meat / fish icons',78,35)
 else:
  img='04' if code.startswith('Z225') else '03';rect=[634,763,853,821] if code.startswith('Z225') else [642,727,857,786] if code.startswith('K225') else [638,713,843,768] if code.startswith('K220') else [683,737,822,797] if code.startswith('K135') else [679,744,824,805]
  face('controls',img,rect,'ChestControl','LG / modes / lock / status icons')
  for id,q in by.items():
   if id.startswith('lid_filter_') and '_vent' not in id:
    idx=int(id.rsplit('_',1)[1]);rect=([498,263,621,408] if idx==0 else [872,263,994,408]) if code.startswith('Z225') else ([515,275,633,424] if idx==0 else [864,275,983,424]) if code.startswith('K225') else ([512,272,626,411] if idx==0 else [855,272,969,411]) if code.startswith('K220') else [677,314,828,431] if code.startswith('K135') else [679,310,826,421]
    a,b=q['lo'],q['hi'];surface(id,img,rect,[(a[0]+b[0])/2,(a[1]+b[1])/2,a[2]-.8,(b[0]-a[0])*.98,(b[1]-a[1])*.98],'듀얼탈취' if code.startswith(('K135','Z135','K220')) else '듀얼쿨링 / 듀얼탈취',axis='underside',parent=q['parent'])
 for q in spec:
  src=m/'references/details-v2'/q['image'];im=Image.open(src);crop=im.crop(q['crop_px']);file=m/'references/details-v2'/(q['id']+'.png');crop.save(file);q.update(path=file.relative_to(m).as_posix(),sha256=sha(file),source_sha256=sha(src),source_url=next(x['url'] for x in read(m/'references/details-v2/evidence.json')['images'] if x['path'].endswith(q['image'])),pixels=list(crop.size),source_image_area_fraction=crop.width*crop.height/(im.width*im.height))
  assert q['source_image_area_fraction']<.02
 return spec

def main():
 summary=[]
 for c in read(D/'selection.json')['models']:
  m=R/'models/lg/kimchi-refrigerators'/c['sku'];e=read(m/'references/details-v2/evidence.json');small=e['small_container_count'];plan,changed=revise_plan(m,small)
  # Idempotency: baseline geometry read from Git snapshot when re-running this tool.
  if small:write(m/'metadata/geometry-plan.json',plan)
  ps=prints(m,c,plan);e.update(reference_status='visually_reviewed_print_regions_and_container_configuration',small_included_in_total=True,source_geometry_dimensions='photo estimates; count official',prints=ps);write(m/'references/details-v2/evidence.json',e)
  meta=dict(sku=c['sku'],revision='v2',small_count=small,total_count=plan['container_count'],small_included_in_total=True,changed_geometry_ids=changed,prints=ps,official_limits_unchanged=True,physical_installation='needs_verification',limitations='Print pixels preserved from exact-SKU official photos, including unresolved small lettering; no invented OCR. Surface sizes, hidden container dimensions, axes, lid angles and drawer travels are not measured.')
  write(m/'metadata/details-v2.json',meta);summary.append(dict(sku=c['sku'],small_count=small,total_count=plan['container_count'],print_count=len(ps)))
 write(V/'scope.json',dict(models=summary,small_count=sum(x['small_count'] for x in summary),small_is_subset=True,prints=sum(x['print_count'] for x in summary),physical_installation='needs_verification'))
 print(summary)
if __name__=='__main__':main()
