"""Additional installation assessment. Construction consent is never completion evidence."""
from pathlib import Path
import copy,json,math
from combination import pair_checks
from physical_path import swept_door,tray_path
RULES=json.loads((Path(__file__).resolve().parents[2]/'models/lg/ovens/shared/installation-conditions-v2.json').read_text('utf8'))
DECISION={'fit':'space_satisfied','conditional':'work_required','no_fit':'not_possible','unknown':'needs_verification'}
LABELS={'space_satisfied':'공간 충족','work_required':'추가 작업 필요','not_possible':'현재 조건 불가','needs_verification':'확인 필요'}
SOURCES=['measured','scan','drawing','field_confirmed','synthetic_fixture']
SCOPES=RULES['permission_scopes']
def number(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
def record(v):return isinstance(v,dict) and v.get('source') in SOURCES and bool(v.get('datum'))
def value(v):return v.get('value') if record(v) else None
def obj(v):return v if isinstance(v,dict) else {}
def apply(m,site,state,result):
 r=RULES['models'][m['sku']];cards=result['checks'];stale=bool(site.get('_pose_context_stale'));src=r['source'];guide=result.get('placement_space',{});guide=(guide or {}).get('profile')
 def ref(page):return {**src,'page':page,'scope':'모델 공식 요구. 현장 관측과 별도.'}
 def obs(v):return record(v) and not stale
 def add(id,name,status,actual,required,reason,points,measurement=None,page=11,refs=None):
  units={'support.capacity':'kg','support.heat_rating':'°C','power.voltage':'V','power.extension_rating':'A','power.outlet_position':'mm','features.geometry':'mm','features.closed_clearance':'mm','door.measured_path':'mm / °','tray.measured_path':'mm','service.extraction_distance':'mm','delivery.aperture':'mm'}
  c={'id':id,'name':name,'sku':m['sku'],'status':status,'label':LABELS[DECISION[status]],'actual':actual,'required':required,'unit':units.get(id),'datum':' / '.join(points),'source':src['url'],'evidence':'official_requirement_and_separate_site_observation','measurement':measurement,'next_action':reason,'reason':reason,'measurement_points':points,'references':refs or [ref(page)]};cards.append(c);return c
 def flag(id,name,rec,points,page=11):
  v=value(rec) if obs(rec) and rec.get('source')!='scan' else None;v=v if isinstance(v,bool) else None
  return add(id,name,'unknown' if v is None else ('fit' if v else 'no_fit'),v,True,'누락·스캔 형상만으로 설비 상태를 확정하지 않습니다.' if v is None else ('현장 확인 기록의 해당 조건 충족.' if v else '확인된 조건이 충족되지 않았습니다.'),points,rec,page)
 def compare(id,name,rec,minimum,points,page=11,maximum=None):
  v=value(rec) if obs(rec) and not (isinstance(rec,dict) and rec.get('source')=='scan' and id in ['support.capacity','support.heat_rating','power.voltage']) else None;known=number(v) and number(minimum);status='unknown' if not known else ('no_fit' if v<minimum or maximum is not None and v>maximum else 'fit')
  return add(id,name,status,v,{'min':minimum,'max':maximum},'현재 관측값과 해당 모델·구성의 기준을 비교. 미확인 기준을0으로 채우지 않습니다.',points,rec,page)
 # Explicit installation scope: absent declarations stay unknown.
 enclosed=value(site.get('installation.enclosed'));requested=site.get('installation.requested')
 if enclosed is None and isinstance(site.get('enclosed_cabinet'),bool):enclosed=site['enclosed_cabinet']
 if requested is None and guide:requested='builtin' if guide['kind']=='builtin' else 'open_counter'
 policy=r['installation_policy'];status='unknown'
 if m['installation']['type']=='freestanding':
  if enclosed is True or requested=='builtin':status='no_fit'
  elif requested=='open_counter' and enclosed is False and obs(site.get('installation.enclosed')):status='fit'
 else:
  if requested=='builtin' and guide and site.get('location') in guide['locations'] and site.get('configuration')==guide['configuration']:status='fit'
  elif requested=='open_counter' and policy['open_counter']=='prohibited':status='no_fit'
 add('installation.allowed','모델별 일반·빌트인 설치 허용',status,{'requested':requested,'enclosed':enclosed},policy,'일반형은 밀폐 공간·수납장 설치 금지. 빌트인은 해당 SKU의 확인된 구성에 한정하며 개방 지지대 사용을 자동 허용하지 않습니다.',['제품을 둘러싼 장의 개방·폐쇄 상태','설치 위치와 제품 구성'],site.get('installation.enclosed'),policy['source']['page'])
 for c in cards:
  if c['id']=='recessed_installation':c.update(status=status,actual={'requested':requested,'enclosed':enclosed},reason='모델별 설치 허용 항목과 같은 판정. 일반형 수납장 설치를 자동 허용하지 않음.',references=[ref(policy['source']['page'])])
 # Inlet/outlet topology must be observed, not inferred from a rear numeric gap.
 routes=obj(site.get('vent_routes'));checks=[value(routes.get(k)) if obs(routes.get(k)) and routes[k].get('source')!='scan' else None for k in ['inlet_clear','outlet_clear','connected_to_room']]
 status='no_fit' if any(v is False for v in checks) else ('fit' if all(v is True for v in checks) else 'unknown')
 add('vent.route','흡입·배기와 외부 연결 경로',status,routes,{'inlet_clear':True,'outlet_clear':True,'connected_to_room':True},'이격 치수와 실제 흡배기 경로를 따로 확인합니다. 막힌 뒤판·그릴·선반·배선도 검사하세요.',['흡기구 전 구간','배기구에서 실내까지 연결 통로','뒤판·그릴·선반·전선 막힘'],routes,guide['source']['page'] if guide else 11,refs=[guide['source']] if guide else None)
 # Capacity/temperature are not inferred from material appearance or oven envelope.
 cap=site.get('support.capacity_kg');payload=value(site.get('support.payload_kg'));mass=value(site.get('support.appliance_mass_kg'));officialmass=m.get('weight_kg',{}).get('value')
 mass=mass if number(mass) else officialmass
 minimum=r['support_load_min_kg']
 if minimum is None:minimum=mass+payload if number(mass) and number(payload) and payload>=0 else None
 c=compare('support.capacity','선반·받침 지지하중',cap,minimum,['선반 지지점·브래킷·고정 나사','제품·용기·최대 적재를 포함한 허용 하중'],r.get('support_load_page') or 11);c['reason']='SKS 공식 가구장50 kg 조건과 현장 내하중 비교.' if r['support_load_min_kg'] else '공식 본체 무게와 현장 추가 적재를 구분. 다른 모델의50 kg 기준을 복사하지 않음.'
 compare('support.heat_rating','선반·주변 가구 내열 온도',site.get('support.heat_rating_c'),r['heat_min_c'],['선반·가구문·접착제의 내열 사양','열기·증기 접촉 부위'],(r['heat_pages'] or [11])[0]);flag('support.heat_verification','현장 재료·고정부 내열 확인',site.get('support.heat_verified'),['재료 사양서와 현장 확인자·확인일'],9 if r['heat_min_c'] else 11)
 # Full molding/toe-kick records are in product X/right,Y/up,Z/front coordinates.
 features=site.get('features',[]);inventory=obj(site.get('feature_inventory'));featureboxes=[];feature_issues=[];elevation=state.get('elevation_mm',0)
 for f in features if isinstance(features,list) else []:
  if not isinstance(f,dict):feature_issues.append('invalid_record');continue
  keys=['width_mm','height_mm','projection_mm','recess_mm','floor_base_mm','reference_z_mm','center_x_mm']
  if not obs(f) or any(not number(f.get(k)) for k in keys) or f['width_mm']<=0 or f['height_mm']<=0 or f['projection_mm']<=0 or f['recess_mm']<0:feature_issues.append(f.get('kind'));continue
  z=m['outer_mm']['d']['value']/2+f['reference_z_mm']-f['recess_mm'];featureboxes.append({'id':f.get('kind'),'min':[f['center_x_mm']-f['width_mm']/2,f['floor_base_mm']-elevation,z],'max':[f['center_x_mm']+f['width_mm']/2,f['floor_base_mm']+f['height_mm']-elevation,z+f['projection_mm']],'source':f['source'],'datum':f['datum']})
 complete=all(obs(inventory.get(k)) and isinstance(value(inventory[k]),bool) and (value(inventory[k]) is False or any(b['id']==k for b in featureboxes)) for k in ['wall_molding','toe_kick']) and not feature_issues
 add('features.geometry','벽 몰딩·걸레받이 높이·돌출·후퇴', 'fit' if complete else 'unknown',{'features':features,'inventory':inventory,'invalid':feature_issues},'두 부위의 존재 여부와 형상·설치 높이 기준면 확인','몰딩과 걸레받이의 높이·돌출·후퇴를 제품 지지면 높이로 변환합니다. 조사하지 않은 부위를 없음으로 처리하지 않습니다.',['바닥→몰딩/걸레받이 하단·상단','제품 전면 기준선→장 기준면','돌출량·후퇴량·폭'],features)
 from physical_path import overlaps
 w,h,d=[m['outer_mm'][k]['value'] for k in ['w','h','d']];body={'min':[-w/2,0,-d/2],'max':[w/2,h,d/2]};bodyhits=[b['id'] for b in featureboxes if overlaps(body,b)]
 add('features.closed_clearance','몰딩·걸레받이와 닫힌 본체', 'no_fit' if bodyhits else ('fit' if complete else 'unknown'),bodyhits,{'body_collision':False},'공식 표 본체와 입력된 몰딩·걸레받이 형상의 도면 간섭입니다. 문 전체 경로는 별도입니다.',['제품 지지면 높이','몰딩·걸레받이의 높이·돌출·후퇴'],features)
 # Preview sweep sees these features, but cannot certify the real mechanism.
 if not isinstance(site.get('obstacles_mm'),list):site['obstacles_mm']=[]
 site['obstacles_mm'].extend(featureboxes)
 physical=copy.deepcopy(site.get('physical_obstacles',[]));obstacles_valid=isinstance(physical,list);physical=physical if obstacles_valid else []
 physical.extend(featureboxes);coverage=obstacles_valid and obs(site.get('path.obstacles_complete')) and site['path.obstacles_complete'].get('source') in ['measured','field_confirmed','synthetic_fixture'] and value(site.get('path.obstacles_complete')) is True and complete and all(inventory[k].get('source') in ['measured','field_confirmed','synthetic_fixture'] for k in ['wall_molding','toe_kick'])
 door=swept_door(site.get('door_measurement',{}) if not stale else {},physical,coverage)
 add('door.measured_path','실측 기반 문 전체 개폐 경로',door['status'],door,{'full_path':True,'official_mechanism_confirmed':False},door['reason'],['제품 전면선·지지면','하단 축·이동축 여부','문·손잡이 전체 외곽','중간 각도와 몰딩·걸레받이·인접 문'],site.get('door_measurement'))
 tray=tray_path(site.get('tray_measurement',{}) if not stale else {},physical,coverage)
 add('tray.measured_path','트레이 전체 인출 경로',tray['status'],tray,{'full_travel_clear':True},tray['reason'],['트레이 끝단·손잡이·용기 외곽','문을 연 상태의 전체 인출 끝점'],site.get('tray_measurement'))
 for id,name in [('use.person_verified','사람의 사용·작업 공간'),('service.extraction_clear','정비용 제품 인출 공간'),('delivery.turns_clear','반입 경로·문폭·회전 구간'),('cabinet.modification_review','필요 가구 수정·고정 작업 확인')]:flag(id,name,site.get(id),['사용/인출 끝점→맞은편 장애물','현관·복도·출입문·회전 구간' if id.startswith('delivery') else '현재 장과 부속·플러그·배선 경로'])
 service=obj(site.get('service'));required=value(service.get('required_extraction_mm')) if obs(service.get('required_extraction_mm')) else None
 compare('service.extraction_distance','정비 인출에 필요한 전면 거리',service.get('available_mm'),required if number(required) and required>0 else None,['제품을 완전히 인출한 끝점과 정비 도구·배선 여유','제품 전면에서 맞은편 장애물까지']);cards[-1]['measurement']={'available':service.get('available_mm'),'required':service.get('required_extraction_mm')}
 delivery=obj(site.get('delivery'));actual=[value(delivery.get(k)) if obs(delivery.get(k)) else None for k in ['bottleneck_w_mm','bottleneck_h_mm']];envelope=[value(delivery.get(k)) if obs(delivery.get(k)) else None for k in ['envelope_w_mm','envelope_h_mm','envelope_d_mm']];known=all(number(x) and x>0 for x in actual+envelope)
 add('delivery.aperture','반입 직선 구간 병목과 운반 외곽','unknown' if not known else ('fit' if actual[0]>=envelope[0] and actual[1]>=envelope[1] else 'no_fit'),actual,{'transport_envelope_mm':envelope},'운반 방향을 확인한 직선 구간의 최소 개구 비교입니다. 포장·손잡이·운반구 포함 외곽을 실측하고 회전·계단은 별도로 확인하세요.',['운반 방향의 최소 문폭·유효 높이','포장/손잡이/운반구 포함 실제 폭·높이·깊이'],delivery)
 # Separate outlets, circuits, and concurrent operation. No P/V shortcut certifies wiring.
 electric=obj(site.get('electrical'));compare('power.voltage','공급 전압',electric.get('voltage_v'),220,['분전반 표기와 콘센트 공급 전압'],5,220)
 flag('power.socket_exclusive','오븐 전용 콘센트 사용',electric.get('exclusive_socket'),['현재 콘센트 연결 제품·분기 멀티탭'],5)
 connection=value(electric.get('connection_type')) if obs(electric.get('connection_type')) else None
 add('power.connection','벽면·연장 콘센트 연결 방식','fit' if connection in ['direct_wall','extension'] else 'unknown',connection,'벽면 전용 연결 우선, 연장 사용은 해당 모델 별도 조건','연장 사용 여부·접지·정격 전류를 분리해 확인합니다. 연결 방식만으로 회로 적합을 확정하지 않습니다.',['벽면 콘센트부터 제품 플러그까지 전체 연결'],electric.get('connection_type'),5)
 if connection=='extension':compare('power.extension_rating','연장 콘센트 정격 전류',electric.get('extension_rating_a'),r['extension_min_a'],['연장 콘센트의 정격 표시·접지 단자·제품 단독 연결'],5)
 elif connection!='direct_wall':add('power.extension_rating','연장 콘센트 정격 전류','unknown',None,{'min_if_extension':r['extension_min_a']},'벽면 직결인지 연장 사용인지 먼저 확인하세요.',['벽면부터 제품까지 연결 및 정격 표시'],page=5)
 position=electric.get('outlet_position',{});position_ok=obs(position) and isinstance(position.get('value'),list) and len(position['value'])==3 and all(number(v) for v in position['value'])
 add('power.outlet_position','콘센트·플러그 위치', 'fit' if position_ok else 'unknown',position,{'coordinate_mm':'제품 전면/지지면 기준 X,Y,Z'},'위치 기록은 플러그 접근·코드 간섭 및 전원 용량 충족과 별도입니다.',['플러그 포함 가장 돌출한 점','제품 전면과 지지면 기준 콘센트 중심'],position,5)
 mode=value(electric.get('circuit_mode')) if obs(electric.get('circuit_mode')) else None;review=obj(electric.get('qualified_review'));other=obj(obj(site.get('combination')).get('other')).get('sku');needed={m['sku']}|({other} if isinstance(other,str) and other else set());reviewed=obs(review) and review.get('source') in ['field_confirmed','synthetic_fixture'] and review.get('value') is True and review.get('reviewer_role')=='qualified_electrician' and isinstance(review.get('appliance_skus'),list) and needed.issubset(set(s for s in review['appliance_skus'] if isinstance(s,str)))
 add('power.circuit','전용·공유 회로와 현장 전기 검토','fit' if mode in ['dedicated','shared'] and reviewed else 'unknown',{'mode':mode,'review':review},'실제 회로·차단기·배선·전체 연결 부하의 전문 확인','전용 콘센트가 전용 회로를 뜻하지 않습니다. 회로 변경 허용만으로 통과시키지 않습니다.',['분전반 차단기·배선 굵기·회로 식별','인덕션·식기세척기를 포함한 연결 제품'],electric,5)
 simultaneous=electric.get('simultaneous_high_load',{});s=value(simultaneous) if obs(simultaneous) else None
 add('power.simultaneous','인덕션·식세기 등 고부하 동시 사용','unknown' if not isinstance(s,bool) else ('no_fit' if s and r['simultaneous_high_load_prohibited'] else 'fit'),s,False,'정확 모델 설명서의 고부하 동시 사용 주의. 브랜드·큰 차단기·공사 허용으로 자동 해제하지 않습니다.',['사용 계획과 같은 콘센트/회로에 연결된 모든 가전'],simultaneous,r['simultaneous_page'])
 cards.extend({**c,'sku':m['sku'],'label':LABELS[DECISION[c['status']]],'unit':'mm' if c['id']=='pair.lower_gap' else None,'datum':' / '.join(c['measurement_points']),'source':c['references'][0]['url'],'next_action':c['reason'],'evidence':'pair_registry_and_site_observation'}for c in pair_checks(m,site,r))
 pair=next(c for c in cards if c['id']=='pair.scope')
 for c in cards:
  if c['id']=='exact_appliance_combination':c.update(status=pair['status'],actual=pair['actual'],required=pair['required'],reason=pair['reason'],references=pair['references'])
 # Construction plans may reclassify a fixable failure, but never mark it fit.
 construction=obj(site.get('construction'));permissions=obj(construction.get('permissions'));plans=obj(construction.get('plans'));work=[]
 mapping={'opening.width':'cabinet_modification','opening.height':'cabinet_modification','opening.depth':'cabinet_modification','cabinet.back_removed':'back_panel_removal','cabinet.rear_gap':'ventilation_modification','vent.route':'ventilation_modification','support.capacity':'support_reinforcement','support.heat_rating':'support_reinforcement','power.socket_exclusive':'electrical_work','power.voltage':'electrical_work','delivery.turns_clear':'route_modification','service.extraction_clear':'cabinet_modification','features.closed_clearance':'toe_kick_modification' if 'toe_kick' in bodyhits else 'molding_removal','door.measured_path':'cabinet_modification'}
 for c in cards:
  c.setdefault('reason',c.get('next_action') or '현재값과 기준을 확인하세요.');c.setdefault('measurement_points',[c.get('datum') or '제품 전면·지지면과 해당 장애물의 가장 가까운 점'])
  page=11;reference=ref(page)
  if guide and (c['id'].startswith(('opening.','cabinet.','scene.','drawing.'))):reference=guide['source']
  if c.get('source')==m['source']['product']['url']:reference={'url':c['source'],'page':None,'locator':'제품 상세 스펙·설치환경','version':m['source']['product'].get('checked_at'),'sku':m['sku']}
  c.setdefault('references',[reference]);c['comparison']={'actual':c.get('actual'),'required':c.get('required'),'unit':c.get('unit')}
  c['requirement_origin']='user_requested_site_check_no_invented_manufacturer_minimum' if c['id'].startswith(('door.measured','tray.measured','service.','delivery.','features.','use.person_verified','cabinet.modification')) else 'official_rule_or_documented_design_constraint'
  c['input_evidence']=copy.deepcopy(c.get('measurement'));c['input_evidence_kind']='current_model_geometry' if c.get('evidence','').startswith(('current_scene','documented_rule')) else 'recorded_site_observation' if c.get('measurement') is not None else 'missing'
  c['prerequisite_work']=[];c['current_condition_status']=c['status'];scope=mapping.get(c['id']);plan=obj(plans.get(c['id']));permission=permissions.get(scope) if scope else None;allowed=permission.get('allowed') is True if isinstance(permission,dict) else False
  if c['status']=='no_fit' and scope:
   req=c.get('required');v=plan.get('proposed_value');feasible=obs(plan) and plan.get('source') in ['measured','field_confirmed','synthetic_fixture'] and plan.get('feasibility_confirmed') is True and bool(plan.get('description')) and allowed;valid=False
   if isinstance(req,dict) and number(req.get('min')) and number(v):valid=v>=req['min'] and (req.get('max') is None or v<=req['max'])
   elif req is True and v is True:valid=True
   if feasible and valid:
    c['status']='conditional';c['reason']='현재 조건은 불충족. 공식 기준을 만족하는 수정 계획·공사 허용·현장 시공 가능성을 확인했으나 작업과 재검사가 남아 있습니다.'
   workrow={'check_id':c['id'],'scope':scope,'permission':copy.deepcopy(permission),'plan':copy.deepcopy(plan),'required_before_pass':['실제 작업 완료','작업 후 현재 위치에서 다시 측정·확인'],'official_references':c['references'],'feasibility_confirmed':bool(feasible and valid),'work_completed':False}
   c['prerequisite_work'].append(workrow);work.append(workrow)
  c['decision']=DECISION[c['status']]
  if c['status']=='conditional' and c['current_condition_status']=='conditional' and c['id'] in ['cabinet.rear_gap','scene.installation_space']:
   c['official_alternative_in_place']=True;c['decision']='space_satisfied' if next(x for x in cards if x['id']=='vent.route')['status']=='fit' else 'needs_verification';c['reason']='공식 절개 대안 치수와 확인 기록이 있습니다. 통로의 실제 연결·막힘 확인은 별도이며 미확인 시 보류합니다.'
  c['decision_label']=LABELS[c['decision']];c['label']=c['decision_label']
  c['real_site_approval']=False
 groups={k:[c['id'] for c in cards if c['decision']==k] for k in LABELS}
 result.update(schema_version=2,assessment={'schema_version':2,'groups':groups,'labels':LABELS,'work_permissions':copy.deepcopy(permissions),'work_items':work,'rule_revision':2,'physical_site_approval':False,'appearance_validation_performed':False,'code_tests_are_site_approval':False},construction_permissions_only_never_pass=True)
 return result
