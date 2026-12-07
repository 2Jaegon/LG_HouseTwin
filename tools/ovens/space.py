"""Documented installation reservation against current modeled geometry.
This checks the drawing, never fabricates measurements or certifies a real site.
"""
import math,copy
HOST_CATEGORIES={'cabinet','storage','kitchen_cabinet','counter','cabinetry'}

def profile(m,site=None,default=False):
 site=site or {};profiles=m['installation'].get('space_profiles',[]);id=site.get('installation_profile')
 if id:return next((p for p in profiles if p['id']==id),None)
 if m['installation']['type']=='freestanding':return profiles[0] if profiles else None
 draw=site.get('installation_drawing','');config=site.get('configuration','oven_only');location=site.get('location')
 for p in profiles:
  if draw==p['id']:return p
  upper=location in ['upper_cabinet','tall_cabinet_middle'];lower=location=='base_cabinet'
  legacy=(draw=='builtin-2023-08:p23:upper' and upper and m['installation'].get('opening')) or (draw=='warmer-manual:upper:p14' and upper) or (draw=='warmer-manual:lower:p16-18' and lower) or (m['sku']=='MZ3217BGS' and upper)
  if legacy and location in p['locations'] and config==p['configuration']:return p
 return profiles[0] if default and profiles else None

def select_site(m,id):
 p=profile(m,{'installation_profile':id}) if id else profile(m,default=True)
 if not p:raise ValueError('설치가이드에서 지원하는 설치 환경을 선택하세요.')
 return {'installation_profile':p['id'],'installation_drawing':p['id'],'location':p['location'],'configuration':p['configuration']}

def pose_context(x):return {'center_xz':[round(v,9) for v in x['center_xz']],'yaw_rad':round(x['yaw_rad'],9),'elevation_mm':x.get('oven_state',{}).get('elevation_mm',0)}
def bind_site(site,x):
 out=copy.deepcopy(site);out['_pose_context']=pose_context(x);return out
def stale_site(site,x):
 def observed(v):
  if isinstance(v,list):return any(observed(x) for x in v)
  if isinstance(v,dict):return v.get('source') in ['measured','scan','drawing','field_confirmed','synthetic_fixture'] or any(observed(x) for k,x in v.items() if not k.startswith('_'))
  return False
 observations=any(not k.startswith('_') and k!='construction' and observed(v) for k,v in site.items())
 return bool(observations and site.get('_pose_context') and site['_pose_context']!=pose_context(x))

def host_context(ob):return {'object_id':ob.object_id,'position':list(ob.position),'yaw_rad':ob.yaw_rad,'size_m':[ob.bbox_m.w,ob.bbox_m.h,ob.bbox_m.d]}

def host_aperture(m,site,x,room):
 from installation import sampled
 id=site.get('cabinet.host_object_id');ob=next((o for o in room.objects if o.object_id==id),None);p=profile(m,site)
 if not ob or ob.category not in HOST_CATEGORIES or not p or p['kind']!='builtin':return {'selected':False,'status':'unknown','conflicts':[]}
 result={'selected':True,'object_id':id,'status':'unknown','conflicts':[],'source':'selected modeled cabinet + user located aperture; not an automatic cavity measurement'}
 flag=site.get('cabinet.opening_at_placement',{});valid=isinstance(flag,dict) and flag.get('value') is True and flag.get('source') in ['measured','drawing','field_confirmed','synthetic_fixture'] and flag.get('datum')
 if not valid or stale_site(site,x) or site.get('_host_context')!=host_context(ob):return {**result,'reason':'장 개구 위치·치수를 현재 배치 기준으로 확인하고 저장해야 합니다.'}
 values=[sampled(site,'opening.'+k) for k in ['width','height','depth']]
 if any(v is None or not complete or v<=0 for v,complete,samples in values):return {**result,'reason':'유효 개구 폭·높이·깊이의 전 구간 확인값이 필요합니다.'}
 aw,ah,ad=[r[0] for r in values];a=x['yaw_rad'];right=(math.sin(a),-math.cos(a));front=(math.cos(a),math.sin(a));cx,cz=x['center_xz'];elev=x.get('oven_state',{}).get('elevation_mm',0)/1000
 points=[]
 for u in [-ob.bbox_m.w/2,ob.bbox_m.w/2]:
  for v in [-ob.bbox_m.d/2,ob.bbox_m.d/2]:
   xx=ob.position[0]+u*math.cos(ob.yaw_rad)+v*math.sin(ob.yaw_rad)-cx;zz=ob.position[2]-u*math.sin(ob.yaw_rad)+v*math.cos(ob.yaw_rad)-cz;points.append((1000*(xx*right[0]+zz*right[1]),1000*(xx*front[0]+zz*front[1])))
 hostlo=[min(q[0] for q in points),(ob.position[1]-ob.bbox_m.h/2-elev)*1000,min(q[1] for q in points)];hosthi=[max(q[0] for q in points),(ob.position[1]+ob.bbox_m.h/2-elev)*1000,max(q[1] for q in points)]
 result.update(host_box_local_mm=[hostlo,hosthi],aperture_mm={'w':aw,'h':ah,'d':ad})
 if abs(math.sin(ob.yaw_rad-(math.pi/2-a)))>1e-8:return {**result,'reason':'장 개구 방향과 제품 방향을 확인해야 합니다. 회전된 장 외형의 AABB로 적합을 만들지 않습니다.'}
 result['aligned']=True
 body=p.get('insertion_body_mm',{});projection=p.get('front_projection_mm')
 if not all(isinstance(body.get(k),(int,float)) for k in ['w','h','d']) or projection is None:return {**result,'reason':'삽입 본체·전면 기준면이 미확인인 조합입니다. 장 외형 겹침만으로 적합/불가를 확정하지 않습니다.'}
 frontplane=m['outer_mm']['d']['value']/2-projection;fault=[]
 if body['w']>aw+1e-6:fault.append('삽입 본체보다 좁은 실제 개구')
 if body['h']>ah+1e-6:fault.append('삽입 본체보다 낮은 실제 개구')
 if frontplane-body['d']<hosthi[2]-ad-1e-6:fault.append('실제 개구 뒤쪽과 삽입 본체 간섭')
 if frontplane<hosthi[2]-1e-6:fault.append('전면 테두리가 장 앞면 안으로 들어감')
 if -aw/2<hostlo[0]-1e-6 or aw/2>hosthi[0]+1e-6 or hostlo[1]>1e-6 or ah>hosthi[1]+1e-6:fault.append('입력한 개구 위치/치수가 선택한 장 외형과 맞지 않음')
 return {**result,'status':'no_fit' if fault else 'fit','conflicts':fault,'reason':'공식 삽입 본체와 사용자가 위치를 확인한 개구를 비교. 전면 테두리는 개구 바깥에 남겨야 합니다.'}

def host_obstacle_slabs(host):
 if not host.get('aligned'):return None
 lo,hi=host['host_box_local_mm'];a=host['aperture_mm'];xl=max(lo[0],-a['w']/2);xr=min(hi[0],a['w']/2);yb=max(lo[1],0);yt=min(hi[1],a['h']);zb=max(lo[2],hi[2]-a['d']);parts=[('left',lo,[xl,hi[1],hi[2]]),('right',[xr,lo[1],lo[2]],hi),('bottom',[xl,lo[1],lo[2]],[xr,yb,hi[2]]),('top',[xl,yt,lo[2]],[xr,hi[1],hi[2]]),('rear',[xl,yb,lo[2]],[xr,yt,zb])]
 return [{'id':host['object_id']+':'+name,'min':l,'max':h,'source':'selected cabinet minus user-located aperture','representation':'aligned cabinet residual AABB'}for name,l,h in parts if all(b>a for a,b in zip(l,h))]

def cutout_verified(p,site):
 from installation import reading
 cut=p.get('rear_cutout_alternative_mm');flag=site.get('cabinet.rear_cutout_clear',{})
 if not cut or site.get('_pose_context_stale'):return False
 w=reading(site.get('cabinet.rear_cutout_width'));d=reading(site.get('cabinet.rear_cutout_depth'))
 return bool(w is not None and d is not None and w>=cut['width'] and d>=cut['depth'] and isinstance(flag,dict) and flag.get('value') is True and flag.get('source') in ['measured','drawing','field_confirmed','synthetic_fixture'] and flag.get('datum'))

def reservation(m,site=None):
 p=profile(m,site);w,h,d=[m['outer_mm'][k]['value'] for k in ['w','h','d']]
 if not p:return {'profile':None,'box_mm':None,'status':'unknown','note':'설치 환경·정확한 장 도면을 선택해야 이격을 검사할 수 있습니다.'}
 if p['kind']=='freestanding':
  c=p['clearances_mm'];box=[[-w/2-c['left'],0,-d/2-c['rear']],[w/2+c['right'],h+c['top'],d/2]]
  basis='제품 외측 + 공식 좌/우/후면/상부 여유'
 else:
  aperture=p['aperture_mm'];depth=aperture['depth']['min'];projection=p.get('front_projection_mm');projection=projection if projection is not None else 0
  # Conservative design reservation: cabinet aperture depth starts behind the
  # documented face projection, then add the separate cabinet-back air path.
  channel=0 if cutout_verified(p,site or {}) else p['rear_channel_mm']
  rear=min(-d/2,d/2-projection-depth)-channel;width=max(w,aperture['width']['min']);height=max(h,aperture['height']['min'] if aperture.get('height') else h)
  box=[[-width/2,0,rear],[width/2,height,d/2]];basis='전면 테두리·장 개구 깊이·후면 공기 통로를 구분한 보수적 설계 예약 공간'
 return {'profile':p,'box_mm':box,'body_mm':[w,h,d],'status':'design','basis':basis,'documented_cutout_route_used':p['kind']=='builtin' and cutout_verified(p,site or {}),'manufacturer_per_side_mm':p['per_side_official_mm'],'physical_installation_certified':False}

def scene_space(m,site,x,room,project,hidden=(),contracts=None):
 from installation import obb_overlap
 from recommender.pose import inside_room
 site=copy.deepcopy(site or {});site['_pose_context_stale']=stale_site(site,x);r=reservation(m,site);p=r['profile'];host=host_aperture(m,site,x,room)
 if not p:return {**r,'status':'unknown','conflicts':[]}
 if p['kind']=='builtin' and (site.get('location') not in p['locations'] or site.get('configuration')!=p['configuration']):return {**r,'status':'unknown','conflicts':[],'note':'설치 환경·위치·오븐/서랍 구성을 선택한 설치도와 일치시켜 주세요.'}
 if host.get('host_box_local_mm'):
  channel=0 if r.get('documented_cutout_route_used') else p['rear_channel_mm'];r['box_mm'][0][2]=min(r['box_mm'][0][2],host['host_box_local_mm'][0][2]-channel)
 lo,hi=r['box_mm'];center=[(a+b)/2000 for a,b in zip(lo,hi)];half=[(b-a)/2000 for a,b in zip(lo,hi)];a=x['yaw_rad'];cx,cz=x['center_xz'];elev=x.get('oven_state',{}).get('elevation_mm',0)/1000
 right=[math.sin(a),0,-math.cos(a)];up=[0,1,0];front=[math.cos(a),0,math.sin(a)];axes=[right,up,front]
 c=[cx+center[0]*right[0]+center[2]*front[0],elev+center[1],cz+center[0]*right[2]+center[2]*front[2]];box=(c,half,axes);conflicts=[]
 def conflict(id,label,kind):conflicts.append({'id':id,'label':label,'kind':kind})
 minheight=p.get('support_height_min_mm') if p['kind']=='builtin' else p['clearances_mm'].get('height')
 if minheight is not None and elev*1000<minheight-1e-6:conflict('support-height','화면 지지면이 가이드 최소 높이 '+str(minheight)+' mm 미만','height')
 for xx in [lo[0],hi[0]]:
  for zz in [lo[2],hi[2]]:
   point=(cx+xx/1000*right[0]+zz/1000*front[0],cz+xx/1000*right[2]+zz/1000*front[2])
   if not inside_room(room,point):conflict('room-boundary','실내 경계','boundary');break
 for wall in room.walls:
  start,end=wall.start,wall.end;length=math.dist(start,end)
  if not length:continue
  t=[(end[0]-start[0])/length,0,(end[1]-start[1])/length];normal=[-t[2],0,t[0]];scanned=getattr(wall,'scanned',None);height=getattr(scanned,'height_m',None) if scanned is not None else None
  if isinstance(scanned,dict):height=scanned.get('height_m')
  measured=getattr(wall,'measured',None);mh=getattr(measured,'height_m',None) if measured is not None else None
  height=mh or height;height=height if isinstance(height,(int,float)) and height>0 else max(elev+hi[1]/1000,3)
  other=([(start[0]+end[0])/2,height/2,(start[1]+end[1])/2],[length/2,height/2,(wall.thickness_m or .1)/2],[t,up,normal])
  if obb_overlap(box,other):conflict(wall.wall_id,'벽 '+wall.wall_id,'wall')
 for ob in room.objects:
  if ob.object_id in hidden:continue
  if host['selected'] and ob.object_id==host['object_id']:continue
  yaw=ob.yaw_rad;other=(list(ob.position),[ob.bbox_m.w/2,ob.bbox_m.h/2,ob.bbox_m.d/2],[[math.cos(yaw),0,-math.sin(yaw)],up,[math.sin(yaw),0,math.cos(yaw)]])
  if obb_overlap(box,other):conflict(ob.object_id,getattr(ob,'label',None) or ob.object_id,'room_object')
 for other in project['scene_state']['placements']:
  if other['placement_id']==x['placement_id']:continue
  yaw=other['yaw_rad'];size=other['size_m'];oe=other.get('oven_state',{}).get('elevation_mm',0)/1000
  ob=([other['center_xz'][0],oe+size[1]/2,other['center_xz'][1]],[s/2 for s in size],[[math.sin(yaw),0,-math.cos(yaw)],up,[math.cos(yaw),0,math.sin(yaw)]])
  if obb_overlap(box,ob):conflict(other['placement_id'],other['sku'],'placement')
  # Protect an existing oven's ventilation even when the new product faces away
  # and its own reservation does not touch the existing body.
  om=(contracts or {}).get(other['sku']);os=copy.deepcopy(other.get('oven_site',{}))
  if om:
   os['_pose_context_stale']=stale_site(os,other);orr=reservation(om,os);gp=orr['profile']
   if gp and orr.get('box_mm') and (gp['kind']=='freestanding' or os.get('location') in gp['locations'] and os.get('configuration')==gp['configuration']):
    ol,oh=orr['box_mm'];hostother=host_aperture(om,os,other,room)
    if hostother.get('host_box_local_mm'):ol[2]=min(ol[2],hostother['host_box_local_mm'][0][2]-(0 if orr.get('documented_cutout_route_used') else gp['rear_channel_mm']))
    oc=[(l+h)/2000 for l,h in zip(ol,oh)];oa=[[math.sin(yaw),0,-math.cos(yaw)],up,[math.cos(yaw),0,math.sin(yaw)]]
    otherbox=([other['center_xz'][0]+oc[0]*oa[0][0]+oc[2]*oa[2][0],oe+oc[1],other['center_xz'][1]+oc[0]*oa[0][2]+oc[2]*oa[2][2]],[(h-l)/2000 for l,h in zip(ol,oh)],oa)
    ownbody=([cx,elev+r['body_mm'][1]/2000,cz],[v/2000 for v in r['body_mm']],axes)
    if obb_overlap(ownbody,otherbox):conflict(other['placement_id'],other['sku']+'의 설치 여유 공간','existing_oven_reservation')
 for message in host.get('conflicts',[]):conflict(host['object_id'],message,'host_aperture')
 status='no_fit' if conflicts else ('unknown' if host['selected'] and host['status']=='unknown' else ('conditional' if r.get('documented_cutout_route_used') else 'fit'))
 return {**r,'status':status,'host_aperture':host,'conflicts':list({(v['id'],v['label']):v for v in conflicts}.values()),'pose':pose_context(x),'evidence':'current_modeled_geometry','note':'도면상 예약 공간 검사입니다. 전원·받침·가구 실제 개구·공기 순환 연결·실물 개폐는 별도 확인합니다.'}
