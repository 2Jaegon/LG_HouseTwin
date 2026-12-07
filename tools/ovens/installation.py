"""One authoritative oven evaluator. Preview geometry cannot pass physical checks."""
import math,copy
from space import profile as installation_profile
LABEL={'fit':'적합(확인된 검사 기준)','conditional':'조건부','no_fit':'불가','unknown':'확인 필요'}
NAMES={'support.level':'지지면 수평','support.heat_resistant':'지지판 내열성','support.w':'지지면 폭','support.d':'지지면 깊이','support.height':'빌트인 설치 높이','power.grounded':'접지 전원','power.plug_access':'플러그 접근성','power.cord_clear':'코드·플러그 간섭','vent.unblocked':'흡·배기구 가림','clearance.top':'상부 통풍 간격','clearance.left':'좌측 통풍 간격','clearance.right':'우측 통풍 간격','clearance.rear':'후면 통풍 간격','clearance.height':'설치 높이','location.open_counter':'개방된 설치 위치','recessed_installation':'맞춤장 매립 적용','location':'장 안 설치 위치','configuration':'오븐·드로어 구성','opening.width':'유효 개구 폭','opening.height':'유효 개구 높이','opening.depth':'유효 개구 깊이','opening.applicability':'정확한 SKU 장 규격','drawing.applicability':'설치도 적용 범위','cabinet.back_removed':'뒤판 제거 조건','cabinet.air_path':'공기 순환 통로','cabinet.fixing':'고정부','support.load':'받침 지지 하중','cabinet.vent_grille':'벤트그릴·가구 판넬','exact_appliance_combination':'다른 가전과 조합','use.tray':'트레이 인출 공간','use.person':'사람 작업 공간','delivery.route':'반입 경로','door.physical_sweep':'실물 문 전체 궤적'}
NAMES['scene.closed_geometry']='공식 본체 치수 기준의 배치 간섭'
NAMES.update({'depth.reference':'조합 전체 깊이 기준면','cabinet.air_path_width':'키큰장 후면 공기 통로 폭','cabinet.lower_support_and_vent':'하부장 받침·후면·그릴·판넬','warmer.physical_sweep':'실물 워밍드로어 인출 궤적'})
NAMES.update({'scene.installation_space':'설치가이드 여유 공간과 현재 도면','cabinet.rear_gap':'가구장 후면 공기 통로','clearance.left':'좌측 여유','clearance.right':'우측 여유','site.pose_applicability':'저장된 현장값의 현재 배치 적용'})
NAMES['scene.host_aperture']='선택한 장의 실제 개구와 삽입 본체'
def finite(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
def reading(v):
 if not isinstance(v,dict) or not finite(v.get('value')) or v.get('source') not in ['measured','scan','drawing','field_confirmed','synthetic_fixture'] or not v.get('datum'):return None
 return v['value']
def sampled(site,key):
 group=site.get(key,{})
 if not isinstance(group,dict):return None,False,[]
 samples=group.get('samples',[]);measured=[s for s in samples if isinstance(s,dict) and s.get('source')=='measured'];effective=measured or samples;vals=[reading(s) for s in effective];values=[v for v in vals if v is not None]
 return (min(values) if values else None),bool(group.get('coverage_complete')) and len(values)==len(effective) and bool(values),samples
def aggregate(cards):
 for status in ['no_fit','unknown','conditional']:
  if any(c['status']==status for c in cards):return status
 return 'fit'
def obb_overlap(a,b):
 # SAT for two 3D oriented boxes. Contact within 1e-9 is not penetrating.
 ca,ea,aa=a;cb,eb,ab=b;axes=aa+ab
 for u in aa:
  for v in ab:axes.append([u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]])
 dot=lambda u,v:sum(x*y for x,y in zip(u,v));diff=[y-x for x,y in zip(ca,cb)]
 for ax in axes:
  if dot(ax,ax)<1e-14:continue
  ra=sum(e*abs(dot(u,ax)) for u,e in zip(aa,ea));rb=sum(e*abs(dot(u,ax)) for u,e in zip(ab,eb))
  if abs(dot(diff,ax))>=ra+rb-1e-9:return False
 return True
def sweep_preview(contract,site):
 # Coordinates mm: X right, Y up, Z front. Obstacles already in product frame.
 p=contract['motion'].get('pivot_web_mm');boxes=contract['motion'].get('door_boxes_web_mm',[]);obstacles=site.get('obstacles_mm',[]);hits=[]
 if not p or not boxes:return {'status':'unknown','reason':'preview collision shape unavailable','physical':False}
 for angle in range(0,91):
  t=math.radians(angle);co,si=math.cos(t),math.sin(t);axes=[[1,0,0],[0,co,si],[0,-si,co]]
  for box in boxes:
   lo,hi=box['min'],box['max'];c=[(x+y)/2 for x,y in zip(lo,hi)];e=[(y-x)/2 for x,y in zip(lo,hi)];dy,dz=c[1]-p[1],c[2]-p[2];c=[c[0],p[1]+co*dy-si*dz,p[2]+si*dy+co*dz]
   for ob in obstacles:
    if not all(isinstance(ob.get(k),list) and len(ob[k])==3 and all(finite(v) for v in ob[k]) for k in ['min','max']):continue
    oc=[(x+y)/2 for x,y in zip(ob['min'],ob['max'])];oe=[(y-x)/2 for x,y in zip(ob['min'],ob['max'])]
    if obb_overlap((c,e,axes),(oc,oe,[[1,0,0],[0,1,0],[0,0,1]])):hits.append({'angle_deg':angle,'part':box['name'],'obstacle':ob.get('id'),'source':ob.get('source')})
 return {'status':'collision' if hits else 'no_collision_sampled','step_deg':1,'continuous_path_certified':False,'physical':False,'hits':hits,'reason':'photo-derived rigid-axis preview only; exact swept path unresolved'}
def evaluate(m,site=None,state=None):
 site=copy.deepcopy(site or {});state=state or {};rule=m['installation'];cards=[];src=m['source']['product']['url'];guide=installation_profile(m,site);guide_applied=False
 def card(id,status,actual=None,required=None,unit=None,datum=None,source=src,next_action='정확한 SKU 기준의 자료와 현장값을 확인하세요.',evidence='same_sku_official',original=None):
  cards.append(dict(id=id,name=NAMES.get(id,id),sku=m['sku'],status=status,label=LABEL[status],actual=actual,required=required,unit=unit,datum=datum,evidence=evidence,source=source,measurement=original,next_action=next_action))
 def compare(id,rec,lo,hi=None,datum=None,source=src):
  v=reading(rec);status='unknown' if v is None else ('no_fit' if v<lo or (hi is not None and v>hi) else 'fit')
  card(id,status,v,{'min':lo,'max':hi},'mm',datum,source,original=rec)
 def flag(k,label,official_action=None,applicable=True,reference=src):
  v=site.get(k);confirmed=isinstance(v,dict) and v.get('source') in ['measured','drawing','field_confirmed','synthetic_fixture'] and v.get('datum') and isinstance(v.get('value'),bool)
  actual=v['value'] if confirmed else None;status='unknown' if actual is None or not applicable else ('fit' if actual else ('conditional' if official_action and v.get('planned_official_action')==official_action else 'no_fit'))
  card(k,status,actual,True,None,label,source=reference,evidence='user_requested_site_check; same-unit/site observation when measured; not a new manufacturer numeric limit',next_action=('정확한 SKU·설치 구성에서 이 조건의 적용 여부를 먼저 확인하세요.' if not applicable else (official_action or '현장 상태를 확인하고 기록하세요.')),original=v)
 if 'scene.closed_geometry' in site:
  geom=site['scene.closed_geometry'];card('scene.closed_geometry','no_fit' if geom['collision'] else 'fit',geom,{'collision':False},datum='공식 표의 닫힌 본체 치수와 화면 배치 높이 기준. 핸들 포함/제외·미확인 깊이·실물 개폐는 모델별 근거를 별도 확인.',evidence='current_scene_geometry',next_action='본체가 벽·가구와 겹치면 위치를 조정하세요. 핸들 돌출·통풍·개구·전원·실제 개폐는 각 항목에서 별도 확인하세요.')
 if 'scene.installation_space' in site:
  space=site['scene.installation_space'];gp=space.get('profile');card('scene.installation_space',space['status'],{'침범':[(v['label']) for v in space.get('conflicts',[])],'검사':'현재 도면상 본체·설치 예약 공간'}, {'설치환경':gp['label'] if gp else '선택 필요','좌우':gp['per_side_official_mm'] if gp else None,'예약공간mm':space.get('box_mm')},datum=space.get('basis') or '설치 환경을 선택하세요.',source=gp['source']['url'] if gp else src,evidence='documented_rule_applied_to_current_model_geometry; not a site measurement',next_action=space['note'])
 if site.get('scene.host_aperture',{}).get('selected'):
  host=site['scene.host_aperture'];card('scene.host_aperture',host['status'],host.get('conflicts') or host.get('aperture_mm'),guide.get('insertion_body_mm') if guide else None,'mm','사용자가 현재 배치에서 위치를 확인한 실제 개구. 장 외형 박스와 구분',source=guide['source']['url'] if guide else src,evidence=host['source'],next_action=host['reason'])
 for k,label in [('support.level','지지면 수평'),('support.heat_resistant','지지판 내열성'),('power.grounded','접지 전원'),('power.plug_access','플러그 접근성'),('power.cord_clear','코드·플러그 돌출 간섭 없음'),('vent.unblocked','흡·배기구 가림 없음')]:flag(k,label)
 if rule['type']=='freestanding':
  for k,f in rule['clearance_mm'].items():compare('clearance.'+k,site.get('clearance.'+k),f['value'],datum=f['datum'])
  for axis in ['w','d']:card('support.'+axis,'unknown',reading(site.get('support.'+axis)),{'required_foot_support_footprint':None,'official_outer':m['outer_mm'][axis]['value']},'mm','effective support surface; outer envelope is not a verified foot footprint',next_action='받침·발 위치와 지지 하중을 실측해 확인하세요. 외형 치수를 최소 지지면으로 단정하지 않습니다.',original=site.get('support.'+axis))
  flag('location.open_counter','개방된 지지대/위치 사용이 확인됨')
  # A closed cavity cannot inherit a built-in pass from envelope fit.
  card('recessed_installation','unknown' if site.get('enclosed_cabinet') is True else 'fit',site.get('enclosed_cabinet'),False,datum='freestanding installation scope',next_action='맞춤장 매립은 정확한 SKU 설치환경과 장 구성의 공식 확인 필요')
 else:
  location=site.get('location');draw=site.get('installation_drawing');combo_applied=False
  if guide:
   gp=guide;ref=gp['source']['url'];config=site.get('configuration');location=site.get('location');guide_applied=location in gp['locations'] and config==gp['configuration']
   card('configuration','fit' if config==gp['configuration'] else ('no_fit' if rule.get('warmer_combination') and config=='oven_only' else 'unknown'),config,gp['configuration'],datum='선택한 정확 SKU 설치가이드 구성',source=ref)
   card('drawing.applicability','fit' if guide_applied else 'unknown',site.get('installation_profile') or draw,gp['id'],datum=gp['datum']+' / '+str(gp['source']['page'])+'쪽',source=ref,next_action='설치 환경·장 위치·오븐/서랍 조합을 가이드와 일치시켜 확인하세요.')
   if m['sku']=='MZ3217BGS':card('location','no_fit' if location=='base_cabinet' else ('fit' if guide_applied else 'unknown'),location,'tall_cabinet_middle',datum='SKS는 하부장 및 상부 쿡탑 불가',source=ref)
   for axis in ['width','height','depth']:
    value,complete,samples=sampled(site,'opening.'+axis);limit=gp['aperture_mm'].get(axis);status='unknown'
    if guide_applied and limit and value is not None:
     if value<limit['min'] or limit.get('max') is not None and value>limit['max']:status='no_fit'
     elif complete:status='fit'
    card('opening.'+axis,status,value,limit,'mm',gp['datum'],ref,original=samples,next_action='유효 개구 전 구간의 최소값과 최대 허용값을 확인하세요. 하부장 높이는 받침·그릴·판넬 기준을 별도 대조하세요.')
   for side in ['left','right']:card('clearance.'+side,'unknown',reading(site.get('clearance.'+side)),{'individual_manufacturer_minimum_mm':None,'guide_opening_width':gp['aperture_mm']['width']},'mm','측면 개별 최소값은 제시되지 않음; 전면 플랜지595 mm와 삽입 본체/개구를 구분',ref,original=site.get('clearance.'+side),next_action='좌우를 각각0 mm 또는100 mm로 단정하지 마세요. 가이드 유효 개구와 삽입 본체·고정 나사·통풍 경로를 확인하세요.')
   rear=site.get('cabinet.rear_gap',site.get('cabinet.air_path_width'));value=reading(rear);required=gp['rear_channel_mm'];status='unknown'
   cut=gp.get('rear_cutout_alternative_mm');cw=reading(site.get('cabinet.rear_cutout_width'));cd=reading(site.get('cabinet.rear_cutout_depth'));cut_confirm=site.get('cabinet.rear_cutout_clear',{});route=cut and cw is not None and cd is not None and cw>=cut['width'] and cd>=cut['depth'] and isinstance(cut_confirm,dict) and cut_confirm.get('value') is True and cut_confirm.get('source') in ['measured','drawing','field_confirmed','synthetic_fixture'] and cut_confirm.get('datum')
   if guide_applied:
    if value is not None and value>=required:status='fit'
    elif route:status='conditional'
    elif value is not None and (not cut or cw is not None and cd is not None):status='no_fit'
   card('cabinet.rear_gap',status,value,{'min':required,'official_cutout_alternative_mm':cut},'mm',gp['rear_channel_datum'],ref,original=rear,next_action='공기 순환 통로가 외부까지 연결되고 막히지 않았는지 확인하세요. 하부장 절개 대안은 실제20×540 mm와 통로 확보를 따로 기록하세요.')
   if 'cabinet.air_path_width' in site:card('cabinet.air_path_width',status,value,{'min':required},'mm',gp['rear_channel_datum'],ref,original=rear)
   if gp.get('support_height_min_mm') is not None and guide_applied:compare('support.height',site.get('support.height'),gp['support_height_min_mm'],datum='바닥부터 지지면',source=ref)
   if gp.get('depth_reference_unresolved'):card('depth.reference','unknown',required=gp['uncertainties'],datum='제품/장 깊이 기준면 미해결; 개구 깊이 검사 통과와 구분',source=ref)
   if gp.get('rear_cutout_alternative_mm'):card('cabinet.lower_support_and_vent','unknown',required='받침/메탈앵글, 높이 기준, 벤트그릴과 판넬 간격',datum=str(gp['source']['page'])+'쪽 하부장 도면',source=ref)
   back=site.get('cabinet.back_removed',{});hole=reading(site.get('cabinet.back_hole_diameter'));confirmed=isinstance(back,dict) and back.get('source') in ['measured','drawing','field_confirmed','synthetic_fixture'] and back.get('datum') and isinstance(back.get('value'),bool);alt=gp.get('back_hole_alternative_mm');status='unknown'
   if guide_applied:
    if confirmed and back['value'] or alt and hole is not None and hole>=alt:status='fit'
    elif confirmed and not back['value'] and (not alt or hole is not None):status='no_fit'
   card('cabinet.back_removed',status,{'removed':back.get('value') if confirmed else None,'hole_mm':hole},{'removed':True,'drawing_specific_hole_alternative_mm':alt},datum='선택한 설치 구성에 한정한 뒤판 조건',source=ref,next_action='상부장 구멍 대안을 하부장에 복사하지 말고 선택한 도면의 뒤판·통풍 경로를 확인하세요.')
   if rule.get('warmer_combination'):card('warmer.physical_sweep','unknown',required={'official_travel_mm':None},datum='정확한 서랍 인출·핸들 궤적',source=ref)
  elif rule.get('warmer_combination'):
   config=site.get('configuration');op=rule['drawing_options'].get(draw)
   combo_applied=bool(op and location in op['locations'] and config=='oven_with_warming_drawer')
   ref=rule['manual_url']
   card('configuration','fit' if config=='oven_with_warming_drawer' else ('no_fit' if config=='oven_only' else 'unknown'),config,'oven_with_warming_drawer',datum='exact D SKU includes oven + warming drawer',source=ref)
   card('drawing.applicability','fit' if combo_applied else 'unknown',draw,list(rule['drawing_options']),datum='exact combination and upper/lower configuration; never use oven-only drawing',source=ref)
   for axis in ['width','height','depth']:
    value,complete,samples=sampled(site,'opening.'+axis);limit=op.get(axis) if combo_applied else None;status='unknown'
    if limit and value is not None:
     if value<limit['min'] or limit['max'] is not None and value>limit['max']:status='no_fit'
     elif complete:status='fit'
    card('opening.'+axis,status,value,limit,'mm',op['datum'] if combo_applied else 'drawing not selected',ref,original=samples,next_action='하부장 597 mm 받침 위치와 48 mm 받침/645 mm 장/패널 기준은 별도로 확인하세요.' if axis=='height' and (not op or not op.get('height')) else '선택한 정확한 조합 도면의 유효 개구를 전 구간 실측하세요.')
   card('depth.reference','unknown',required={'PDP_combination_depth':575,'manual_warmer_body_depth':508,'manual_front_thickness':21},unit='mm',datum='depth datums unresolved; table and manual dimensions not merged',source=ref,next_action='575 mm 표와 508+21 mm 상세도의 기준면을 제조사에 확인하세요.')
   if combo_applied and draw=='warmer-manual:upper:p14':compare('cabinet.air_path_width',site.get('cabinet.air_path_width'),45,datum='upper combination rear air circulation path',source=ref)
   else:card('cabinet.lower_support_and_vent','unknown',required='lower combination: rear min10 or documented20x540 cutout; 48 mm equal blocks/metal angles; grille and min10 decoration spacing',datum='manual p16-18, distinct support/airflow datum checks',source=ref,next_action='정확한 하부장 도면과 현장 받침·통풍·벤트그릴·가구판넬을 대조하세요.')
   card('warmer.physical_sweep','unknown',required={'official_travel_mm':m['warmer']['official_travel_mm']['value']},datum='exact lower drawer, rails and handle sweep',source=ref,next_action='200 mm 서랍 미리보기는 추정값입니다. 실물 인출량·도어 동시 열림·사람 공간을 실측하세요.')
  elif m['sku']=='MZ3217BGS':
   card('location', 'no_fit' if location=='base_cabinet' else ('fit' if location=='tall_cabinet_middle' else 'unknown'),location,'tall_cabinet_middle',datum='installation position')
   compare('support.height',site.get('support.height'),850,datum='floor to support plane')
   config=site.get('configuration','oven_only');dims=rule['configuration_options'].get(config)
   card('configuration','fit' if dims else 'unknown',config,list(rule['configuration_options']),datum='oven and separately purchased LZ8811G composition')
   for axis,limit in zip(['width','height','depth'],dims or [None]*3):
    v,complete,samples=sampled(site,'opening.'+axis)
    status='unknown'
    if axis!='depth' and limit is not None and complete:status='fit' if v>=limit else 'no_fit'
    card('opening.'+axis,status,v,limit,'mm','table aperture; depth datum unresolved',original=samples,next_action='깊이는 표/도면의 556/550mm 및 제품471/559mm 기준면 확인' if axis=='depth' else '가장 좁은 유효 개구를 실측하세요.')
  elif rule.get('opening'):
   op=rule['opening'];applicable=draw=='builtin-2023-08:p23:upper' and location in ['upper_cabinet','tall_cabinet_middle']
   card('drawing.applicability','fit' if applicable else 'unknown',draw,'builtin-2023-08:p23:upper',datum='configuration-specific drawing',source=op['source'],next_action='하부장 도면은 패널·그릴 시작/끝면 검토가 별도로 필요')
   for axis in ['width','height','depth']:
    v,complete,samples=sampled(site,'opening.'+axis);lim=op[axis];status='unknown'
    if applicable and v is not None:
     if v<lim['min'] or (lim['max'] is not None and v>lim['max']):status='no_fit'
     elif complete:status='fit'
    card('opening.'+axis,status,v,lim,'mm',op['datum'],op['source'],original=samples)
   compare('support.height',site.get('support.height'),850,datum='upper drawing floor to support plane',source=op['source']) if applicable else card('support.height','unknown',datum='lower or upper configuration unresolved')
  else:
   card('opening.applicability','unknown',required='exact SKU installation drawing',datum='PDP built-in name does not establish aperture',next_action='정확한 SKU 설치도와 모순된 PDP 통풍 문구의 적용 범위를 확인하세요.')
  classic_applied=bool(rule.get('opening')) and draw=='builtin-2023-08:p23:upper' and location in ['upper_cabinet','tall_cabinet_middle']
  if rule.get('warmer_combination') and not guide:
   back=site.get('cabinet.back_removed',{});hole=reading(site.get('cabinet.back_hole_diameter'));confirmed=isinstance(back,dict) and back.get('source') in ['measured','drawing','field_confirmed','synthetic_fixture'] and back.get('datum') and isinstance(back.get('value'),bool)
   status='unknown'
   if combo_applied:
    upper=draw=='warmer-manual:upper:p14'
    if confirmed and back['value'] or upper and hole is not None and hole>=100:status='fit'
    elif confirmed and not back['value'] and (not upper or hole is not None):status='no_fit'
   card('cabinet.back_removed',status,{'removed':back.get('value') if confirmed else None,'hole_diameter':hole},{'removed':True,'upper_only_alternative_hole_min_diameter_mm':100},datum='manual upper alternative hole; lower back removal excludes structural reinforcement only',source=rule['manual_url'],next_action='키큰장 도면은 뒤판 제거 또는 최소 지름100 mm 구멍을 확인하세요. 하부장은 강도 보강 부분 외 뒤판 제거가 필요하며 같은 구멍 대안을 복사하지 않습니다.')
  for k,label,action in [('cabinet.back_removed','뒤판과 공기순환 경로','공식 도면대로 뒤판 제거'),('cabinet.air_path','도면의 공기통로',None),('cabinet.fixing','고정부',None),('support.load','받침 지지하중',None),('cabinet.vent_grille','구성별 벤트그릴·패널',None)]:
   if k=='cabinet.back_removed' and (rule.get('warmer_combination') or guide):continue
   flag(k,label,action,applicable=guide_applied or classic_applied or combo_applied,reference=guide['source']['url'] if guide else (rule['opening']['source'] if classic_applied else rule.get('manual_url',src)))
  card('exact_appliance_combination','unknown' if site.get('stacked_with') else 'fit',site.get('stacked_with'),None,datum='exact pair + composition drawing',next_action='인덕션 아래·가전 적층은 두 SKU와 조합 도면 확인')
 for k,label in [('use.tray','트레이 인출 공간'),('use.person','사람 작업 공간'),('delivery.route','반입 경로')]:flag(k,label)
 card('door.physical_sweep','unknown',required={'pivot':m['door']['official_pivot_mm']['value'],'max_angle':m['door']['official_max_deg']['value']},datum='exact product front + support datum',next_action='실측한 축·최대각·이동축·핸들 외곽으로 연속 충돌 검수')
 if site.get('_pose_context_stale'):
  for c in cards:
   if c.get('measurement') is not None and not c['id'].startswith('scene.'):
    c.update(status='unknown',label=LABEL['unknown'],evidence='saved_site_record_pose_mismatch',next_action='배치 위치·각도·높이가 달라져 기존 현장값을 다시 확인해야 합니다. 원래 입력은 보존했습니다.')
  card('site.pose_applicability','unknown',datum='측정 당시 위치/각도/높이와 현재 배치 비교',next_action='현재 위치에서 다시 측정하거나 기존 값의 적용을 확인한 뒤 저장하세요.')
 result={'schema_version':1,'sku':m['sku'],'checks':cards,'state':state,'original_site_values':site,'physical_installation_guaranteed':False,'placement_space':site.get('scene.installation_space'),'site_measurements_stale':bool(site.get('_pose_context_stale'))}
 from conditions import apply
 result=apply(m,site,state,result);result.update(verdict=aggregate(cards),label=LABEL[aggregate(cards)],motion_preview=sweep_preview(m,site))
 return result
def hownee_context(m,site,state=None):return evaluate(m,site,state)
