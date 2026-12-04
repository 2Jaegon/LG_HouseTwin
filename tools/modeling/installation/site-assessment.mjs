import {planInstallation,stableKey} from './layout-engine.mjs';
export const ASSESSMENT_VERSION='site-assessment-20261204-v2';
export const OUTCOMES={space_satisfied:'공간 충족',additional_work_required:'추가 작업 필요',not_feasible_current_conditions:'현재 조건 불가',needs_verification:'확인 필요'};
export const WORK_SCOPES={cabinet_modify:'가구장 수정',ventilation_modify:'흡·배기 통로 작업',water_route:'급수 배관·관통 작업',floor_leveling:'바닥 수평 보완',remove_molding:'벽 몰딩 제거',modify_toe_kick:'하부장 걸레받이 수정',electrical_work:'전기 작업',delivery_work:'반입 경로·분해 작업'};
const finite=x=>typeof x==='number'&&Number.isFinite(x),nn=x=>finite(x)&&x>=0,pos=x=>finite(x)&&x>0;
const proof=s=>s&&['scan','measurement','site_confirmation','design'].includes(s.evidence?.kind)&&typeof s.evidence.source==='string'&&s.evidence.source.trim().length>0;
const truth=(s,k)=>proof(s)&&typeof s[k]==='boolean';
const numeric=(s,k)=>proof(s)&&nn(s[k]);
export const placementKey=layout=>stableKey({sku:layout.sku,layout_input_key:layout.input_key,placement:layout.placement});
export function assessInstallation(contract,input={},site={}){
 const receivedSite=site;site=site&&typeof site==='object'&&!Array.isArray(site)?site:{};input=input&&typeof input==='object'&&!Array.isArray(input)?input:{};
 const identityMismatch=site.sku!=null&&site.sku!==contract.sku;if(identityMismatch)site={};
 const layout=planInstallation(contract,input),rules=contract.site_requirements||{},key=placementKey(layout),items=[];
 const result={version:ASSESSMENT_VERSION,sku:contract.sku,placement_key:key,items,physical_installation:'needs_verification',field_approved:false,appearance_accuracy_reviewed:false,production_deployed:false};
 const add=(id,state,reason,comparison,points,prerequisites=[],sections=[],sources=[],extra={})=>{
  const evidence=sections.filter(Boolean).map(s=>s.evidence).filter(Boolean);
  items.push({id,state,label:OUTCOMES[state],reason,comparison:comparison??null,measurement_points:points,prerequisites,input_evidence:evidence,official_sources:sources.flat().filter(Boolean),scope:evidence.length&&evidence.every(e=>e.kind!=='design')?'documented_site_input':'design_or_missing_input',...extra});
 };
 const pending=(id,reason,points,sections=[],sources=[],extra={})=>add(id,'needs_verification',reason,null,points,['공식 수치와 해당 위치의 입력 근거 확인'],sections,sources,extra);
 const work=(id,reason,comparison,points,scope,sections=[],sources=[])=>{
  const permission=site.construction?.allowed?.[scope];
  add(id,permission===false?'not_feasible_current_conditions':'additional_work_required',reason+(permission===false?' · 필요한 작업이 사용자 허용 범위 밖임':' · 허용 여부와 작업 완료·재검증은 별도'),comparison,points,[(WORK_SCOPES[scope]||'해당 작업')+'의 설계·가능 여부 확인','완료 근거 확보 후 치수·경로 재측정'],sections,sources,{construction_scope:scope,construction_allowed:typeof permission==='boolean'?permission:null,construction_evidence:site.construction?.evidence??null,permission_is_not_completion:true});
 };
 const compare=(id,value,minimum,points,section,sources,scope='cabinet_modify',unit='mm')=>{
  if(!finite(value)||!finite(minimum))return pending(id,'비교 치수 또는 정확 모델 기준 미확인',points,[section],sources);
  if(value+1e-7<minimum)return work(id,'현재 입력 조건에서 필요한 공간 미달',{available:value,required:minimum,shortfall:minimum-value,unit},points,scope,[section],sources);
  add(id,'space_satisfied','해당 수치의 공간 조건 충족 · 실물 설치 승인 아님',{available:value,required:minimum,unit},points,[],[section],sources);
 };
 const profile=contract.profiles?.find(p=>p.id===layout.profile_id),geometry=site.geometry||{evidence:{kind:'design',source:'현재 배치 설계 입력'}};
 if(identityMismatch)pending('site_identity','다른 모델의 현장 입력은 적용하지 않음',['현장 기록의 정확 SKU·모델 접미사'],[],[],{comparison:{input_sku:receivedSite.sku,required_sku:contract.sku}});
 add('installation_type',contract.type?.category&&contract.type.category!=='unknown'?'space_satisfied':'needs_verification','설치 유형 분류만 확인하며 가구장 통풍·패널 부착 가능 여부와 별도',{type:contract.type?.category},['정확 제품 모델·설치 유형'],[],[],[contract.type?.source_url?{url:contract.type.source_url,file:contract.type.source}:null]);
 for(const condition of profile?.conditions||[]){const c=site.conditions?.[condition.id];if(!proof(c)||c.verified!==true)pending('condition_'+condition.id,'설계 체크 표시와 실제 적용 근거는 별도 확인',[condition.label],[c],profile.sources||[]);else add('condition_'+condition.id,'space_satisfied','해당 설치 조건의 적용 근거만 확인',{condition:condition.label,verified:true},[condition.label],[],[c],profile.sources||[]);}
 for(const id of ['width','height','depth','rear_gap']){
  const a=layout.items.find(x=>x.id===id),value=a?.available_mm??a?.designed_mm,limit=a?.required_mm;
  if(a?.state==='met')add('layout_'+id,'space_satisfied','선택 공식 프로필과 현재 설계 입력의 수치 비교',{available_mm:value,required_mm:limit},[id==='rear_gap'?'뒤판 안쪽·콘센트/보강재 최전면부터 제품 후면':'가구장 내측 '+id],[],[geometry],profile?.sources||[]);
  else if(a?.state==='not_met')work('layout_'+id,'현재 장 치수 부족 · 제품 축소·후면 여유 감소로 해결하지 않음',{available_mm:value,required_mm:limit},['가구장 내측 '+id],'cabinet_modify',[geometry],profile?.sources||[]);
  else pending('layout_'+id,'해당 축의 공식 기준 또는 유효한 장 치수 미확인',['가구장 내측 '+id],[geometry],profile?.sources||[]);
 }
 const actualRaise=numeric(site.floor||{},'resulting_raise_mm')?site.floor.resulting_raise_mm:null;
 const floorPoseChanged=actualRaise!==null&&Math.abs(actualRaise-(input.base_height_mm??0))>1e-7;
 const current=s=>!!layout.placement&&s?.pose_key===key&&!floorPoseChanged;
 const vent=site.ventilation||{},vr=rules.ventilation||{};
 if(!proof(vent)||!['continuous','blocked'].includes(vent.route_status)||!current(vent))pending('ventilation_path','후면 공간만으로 흡·배기 충족을 단정할 수 없음 · 현재 배치의 연속 통로 확인 필요',['흡기구→뒤판/걸레받이/상부 개구→실내 배출구'],[vent],profile?.sources||[]);
 else if(vent.route_status==='blocked')work('ventilation_path','현재 흡·배기 경로가 막혀 있음',{route_status:'blocked'},['흡기구·뒤판·걸레받이·상부 배출구'],'ventilation_modify',[vent],profile?.sources||[]);
 else add('ventilation_path','space_satisfied','입력 근거에 연결된 연속 경로만 확인 · 통풍 성능 검증 별도',{route_status:'continuous'},['실내까지 연속 흡·배기 경로'],[],[vent],profile?.sources||[]);
 for(const side of ['inlet','outlet']){
  const field=side+'_area_cm2',min=vr['minimum_'+field];
  if(!pos(min)||!vr.area_source||!numeric(vent,field)||!current(vent))pending('ventilation_'+side,'모델별 유효 개구 면적 기준 또는 실측 미확인',[side+' 그릴의 가림 제외 유효 면적'],[vent],[vr.area_source]);
  else compare('ventilation_'+side,vent[field],min,[side+' 유효 개구 면적(cm²)'],vent,[vr.area_source],'ventilation_modify','cm²');
 }
 if(contract.type?.category==='fully_integrated')pending('integrated_panel','정확 모델의 가구도어 질량·두께·고정·경첩 조건 확인 필요',['가구 패널·경첩·연속 환기구'],[site.panel],[contract.type?.fully_integrated_panel_evidence]);
 const w=rules.water||{},water=site.water||{};
 if(w.required!==true){
  if(w.required===false)add('water_applicability','space_satisfied','공식 디스펜서/트레이 구성상 외부 급수 경로 판정 대상 아님',{external_supply_required:false},['정확 모델의 얼음·정수 구성'],[],[],w.sources||[],{applies:false});
  else pending('water_applicability','정확 모델의 외부 급수 필요 여부 미확인 · 호스 경로를 임의 판정하지 않음',['급수 연결이 필요한 기능·모델 구성'],[],w.sources||[],{applies:null});
 }else{
  add('water_applicability','space_satisfied','공식 얼음·정수 기능 사용을 위한 외부 급수 대상',{external_supply_required:true},['정확 모델 급수 연결부'],[],[],w.sources||[]);
  if(!truth(water,'connection_present'))pending('water_connection','연결점 실재·사용 가능 상태 확인 필요',['상수도 분기점·차단 밸브'],[water],w.sources||[]);
  else if(!water.connection_present)work('water_connection','현재 사용 가능한 급수 연결점 없음',{connection_present:false},['분기점 신설 위치'],'water_route',[water],w.sources||[]);
  else add('water_connection','space_satisfied','연결점 존재 확인만 해당하며 경로·길이는 별도',{connection_present:true},['상수도 분기점·차단 밸브'],[],[water],w.sources||[]);
  if(!numeric(water,'pressure_kpa')||!w.pressure_source||!Array.isArray(w.pressure_kpa)||w.pressure_kpa.length!==2||!w.pressure_kpa.every(nn)||w.pressure_kpa[0]>w.pressure_kpa[1])pending('water_pressure','해당 연결점의 수압 또는 모델별 범위 미확인',['급수 분기점의 수압(kPa)'],[water],[w.pressure_source]);
  else if(water.pressure_kpa<w.pressure_kpa[0]||water.pressure_kpa>w.pressure_kpa[1])work('water_pressure','공식 수압 범위 밖임',{measured_kpa:water.pressure_kpa,required_range_kpa:w.pressure_kpa},['실제 연결점 수압'],'water_route',[water],[w.pressure_source]);
  else if(w.upper_pressure_boundary_warning&&water.pressure_kpa===w.pressure_kpa[1])pending('water_pressure','설명서 상한에서 파손 주의 문구도 겹치므로 설치자 확인 필요',['실제 연결점 수압'],[water],[w.pressure_source],{comparison:{measured_kpa:water.pressure_kpa,required_range_kpa:w.pressure_kpa}});
  else add('water_pressure','space_satisfied','공식 수압 범위와 출처 있는 입력 비교',{measured_kpa:water.pressure_kpa,required_range_kpa:w.pressure_kpa},['급수 분기점'],[],[water],[w.pressure_source]);
  const route=water.route||{},segments=route.segments;
  const routeKnown=proof(route)&&current(route)&&route.endpoints_verified===true&&route.full_route_surveyed===true&&typeof route.connection_id==='string'&&route.connection_id.trim()&&typeof route.inlet_id==='string'&&route.inlet_id.trim()&&Array.isArray(segments)&&segments.length>0&&segments.every(s=>s&&pos(s.length_mm)&&typeof s.crosses_walkway==='boolean'&&typeof s.island_gap==='boolean'&&typeof s.requires_penetration==='boolean');
  if(!routeKnown)pending('water_route','가까운 거리만으로 연결 가능 가정 금지 · 연결점부터 제품까지 전체 경로/현재 위치 근거 필요',['연결점→각 가구/벽 관통부→통로→아일랜드→제품 급수구'],[route],w.sources||[],{stale_pose:proof(route)&&!current(route)});
  else{
   const length=segments.reduce((s,x)=>s+x.length_mm,0),loop=route.service_loop_mm,total=nn(loop)?length+loop:null;
   if(!nn(loop)||!numeric(route,'usable_hose_length_mm'))pending('water_route_length','실제 경로와 여유 루프·사용 가능한 호스 길이 확인 필요',['전체 경로 구간·유지보수용 여유 호스'],[route],w.sources||[],{comparison:{route_length_mm:length,service_loop_mm:loop??null}});
   else compare('water_route_length',route.usable_hose_length_mm,total,['구간 합계+실측 여유 루프 대 실제 호스 길이'],route,w.sources||[],'water_route');
   for(const [id,flag,complete,point] of [['penetration','requires_penetration','penetration_completed','가구 관통부·구조/배선/배관 위치'],['walkway','crosses_walkway','protected_crossing_verified','보행 통로 횡단부'],['island','island_gap','continuous_bridge_verified','아일랜드와 벽/바닥 사이 단절부']]){
    const relevant=segments.filter(s=>s[flag]);
    if(!relevant.length)add('water_'+id,'space_satisfied','전체 조사 경로에 해당 제약 구간 없음',{affected_segments:0},[point],[],[route],w.sources||[]);
    else if(relevant.every(s=>s[complete]===true&&typeof s.completion_source==='string'&&s.completion_source.trim()))add('water_'+id,'space_satisfied','작업 완료·경로 확인 근거가 있는 구간',{affected_segments:relevant.length,completed:true},[point],[],[route],w.sources||[]);
    else work('water_'+id,'현재 경로에 미완료 관통/횡단/단절 구간 있음',{affected_segments:relevant.length,completed:false},[point],'water_route',[route],w.sources||[]);
   }
   if(!pos(w.maximum_hose_length_mm)||!pos(w.minimum_bend_radius_mm))pending('water_manufacturer_route_limits','제조사 허용 호스 총 길이·굽힘 조건 미확인 · 실측 길이 충족만으로 급수 전체 승인 금지',['해당 호스 품번·총 길이·굽힘 반경'],[route],w.sources||[]);
   else{compare('water_bend_radius',route.minimum_bend_radius_mm,w.minimum_bend_radius_mm,['가장 작은 실제 굽힘 반경'],route,w.sources||[],'water_route');if(length>w.maximum_hose_length_mm)work('water_manufacturer_route_limits','공식 최대 호스 길이 초과',{route_mm:length,maximum_mm:w.maximum_hose_length_mm},['전체 호스 경로'],'water_route',[route],w.sources||[]);else add('water_manufacturer_route_limits','space_satisfied','공식 길이 한계 비교',{route_mm:length,maximum_mm:w.maximum_hose_length_mm},['전체 호스 경로'],[],[route],w.sources||[]);}
  }
 }
 const floor=site.floor||{},fr=rules.floor||{};
 if(!numeric(floor,'step_mm')||!truth(floor,'level_verified'))pending('floor_level','바닥 단차·수평의 실제 입력 근거 필요',['네 모서리·전후/좌우 바닥 기준 높이'],[floor],[fr.source]);
 else if(floor.step_mm===0&&floor.level_verified)add('floor_level','space_satisfied','입력 근거에서 단차0·수평 확인',{step_mm:0},['제품 네 지지점'],[],[floor],[fr.source]);
 else if(!floor.level_verified&&fr.source)work('floor_level','현장 입력에서 불수평이 확인됨 · 공식 조절 방법 적용 후 다시 측정',{step_mm:floor.step_mm,level_verified:false},['네 지지점과 조절 후 제품 최고점'],'floor_leveling',[floor],[fr.source]);
 else if(!finite(fr.maximum_floor_step_mm))pending('floor_level','단차가 있으나 정확 모델 조절 가능 단차/경사 한계 미확인',['네 지지점 높이·바닥 경사'],[floor],[fr.source],{comparison:{step_mm:floor.step_mm,official_maximum_mm:null}});
 else if(!floor.level_verified||floor.step_mm>fr.maximum_floor_step_mm)work('floor_level','현재 단차·수평 조건을 보완해야 함',{step_mm:floor.step_mm,maximum_mm:fr.maximum_floor_step_mm},['네 지지점'],'floor_leveling',[floor],[fr.source]);
 else add('floor_level','space_satisfied','공식 허용 범위와 입력 비교',{step_mm:floor.step_mm,maximum_mm:fr.maximum_floor_step_mm},['네 지지점'],[],[floor],[fr.source]);
 const range=fr.adjustable_leg_extension_range_mm;
 if(!numeric(floor,'leg_extension_mm'))pending('adjustable_legs','현재 조절다리 인출량과 출처 필요',['조절 전후 각 다리 실제 인출량'],[floor],[fr.source]);
 else if(floor.leg_extension_mm===0)add('adjustable_legs','space_satisfied','추가 인출0 입력만 확인 · 바닥 수평과 별도',{leg_extension_mm:0},['각 조절다리'],[],[floor],[fr.source]);
 else if(!Array.isArray(range)||range.length!==2||!range.every(nn)||range[0]>range[1]||!fr.source)pending('adjustable_legs','조절다리 공식 인출 허용 범위 미확인 · 문 높이 조절량과 혼동 금지',['각 다리 인출량·제조사 허용 한계'],[floor],[fr.source],{comparison:{leg_extension_mm:floor.leg_extension_mm,official_range_mm:null}});
 else if(floor.leg_extension_mm<range[0]||floor.leg_extension_mm>range[1])work('adjustable_legs','공식 다리 인출 범위를 벗어남',{leg_extension_mm:floor.leg_extension_mm,official_range_mm:range},['각 조절다리'],'floor_leveling',[floor],[fr.source]);
 else add('adjustable_legs','space_satisfied','공식 다리 범위와 입력 비교',{leg_extension_mm:floor.leg_extension_mm,official_range_mm:range},['각 조절다리'],[],[floor],[fr.source]);
 const raise=numeric(floor,'resulting_raise_mm')?floor.resulting_raise_mm:null,base=input.base_height_mm??0;
 if(raise===null||!layout.cabinet||!nn(profile?.clearances_mm?.top))pending('adjusted_height','조절 후 제품 상승량·장 내측 높이·공식 상부 여유 확인 필요',['수평 조절 후 바닥→제품 최상단·장 상판 안쪽'],[floor],profile?.sources||[]);
 else compare('adjusted_height',layout.cabinet.inner_whd_mm[1],contract.nominal_whd_mm[1]+raise+profile.clearances_mm.top,['조절 후 제품 최고점→장 상판 안쪽'],floor,profile.sources||[],'cabinet_modify');
 if(floorPoseChanged)pending('adjusted_pose','실측 상승량과 현재 제품 배치 높이가 다름 · 높이 반영 후 급수·개폐·전기 경로 재검사',['제품 바닥 기준면'],[floor],[fr.source],{comparison:{measured_raise_mm:raise,current_base_mm:base}});
 const obs=site.obstacles||{},categories=rules.motion?.required_obstacle_categories||['wall_molding','furniture_toe_kick','adjacent_appliance','adjacent_furniture'];
 for(const category of categories){
  if(!proof(obs)||!current(obs)||!Array.isArray(obs.objects)||!Array.isArray(obs.surveyed_categories)||!obs.surveyed_categories.includes(category))pending('obstacle_'+category,'해당 종류를 따로 조사한 현재 배치 근거 필요',[category==='wall_molding'?'벽에 부착된 몰딩의 위치·높이·돌출':category==='furniture_toe_kick'?'하부장 걸레받이의 위치·높이·후퇴량':'인접 제품·가구의 본체/손잡이/동작 범위'],[obs],profile?.sources||[]);
  else{
   const objects=obs.objects.filter(o=>o&&o.category===category),confirmed=objects.filter(o=>o.confirmed_contact===true&&typeof o.contact_source==='string'&&o.contact_source.trim());
   if(confirmed.length)work('obstacle_'+category,'현재 위치에서 접촉이 확인된 별도 장애물 있음',{contact_ids:confirmed.map(x=>x.id)},[category],'wall_molding'===category?'remove_molding':category==='furniture_toe_kick'?'modify_toe_kick':'cabinet_modify',[obs],profile?.sources||[]);
   else if(objects.length)pending('obstacle_'+category,'장애물이 있으므로 전체 실물 경로·접촉 여부 확인 필요 · 상자 겹침만으로 불가 확정 금지',[category+'와 본체/문/서랍/김치통/뚜껑 사이'],[obs],profile?.sources||[],{comparison:{object_ids:objects.map(o=>o.id)},preview_only:true});
   else add('obstacle_'+category,'space_satisfied','분리 조사한 영역에서 해당 장애물 없음 · 동작 전체 검증 별도',{surveyed_objects:0},[category],[],[obs],profile?.sources||[]);
  }
 }
 const motion=site.motion||{},mr=rules.motion||{},covered=Array.isArray(motion.covered_actions)?motion.covered_actions:[],obstacleCoverage=Array.isArray(motion.covered_obstacle_categories)?motion.covered_obstacle_categories:[],missing=(mr.required_actions||[]).filter(x=>!covered.includes(x));
 if(!proof(motion)||!current(motion)||floorPoseChanged||motion.whole_continuous_range!==true||missing.length||!categories.every(x=>obstacleCoverage.includes(x)))pending('full_motion_path','전체 중간 구간·모든 문/서랍/김치통 인출/뚜껑과 인접 가구·가전 범위 확인 필요',['현재 동일 배치의 모든 동작 경로·필요 동시 개방 조합'],[motion],[mr.physical_path_source],{missing_actions:missing,stale_pose:proof(motion)&&(!current(motion)||floorPoseChanged),preview:motion.preview_report??null});
 else if(!mr.physical_model_path_verified||!mr.physical_path_source)pending('full_motion_path','전체 재현 경로 검사는 실물 경첩 검증과 별도 · 임시 경로의 통과/충돌로 설치 적합·불가 확정 금지',['정확 SKU 개폐 평면도/상면 영상과 본체 기준 최대 돌출'],[motion],[mr.physical_path_source],{preview:motion.preview_report??null});
 else if(motion.confirmed_collision===true)work('full_motion_path','공식 실물 경로와 현장 장애물의 간섭이 확인됨',{collision:true},['간섭 부품과 장애물'],'cabinet_modify',[motion],[mr.physical_path_source]);
 else if(motion.confirmed_collision===false)add('full_motion_path','space_satisfied','근거 있는 전체 경로와 현재 위치의 공간 비교만 충족',{whole_continuous_range:true},['전체 개폐·인출 범위'],[],[motion],[mr.physical_path_source]);
 else pending('full_motion_path','전체 범위의 접촉 판정 결과 미확인',['전체 개폐·인출 범위'],[motion],[mr.physical_path_source]);
 const delivery=site.delivery||{},segments=delivery.segments;
 if(!proof(delivery)||!current(delivery)||delivery.full_route_surveyed!==true||delivery.turns_verified!==true||!Array.isArray(segments)||!segments.length||!segments.every(s=>s&&Array.isArray(s.clear_wh_mm)&&s.clear_wh_mm.length===2&&s.clear_wh_mm.every(pos)&&Array.isArray(s.handling_envelope_wh_mm)&&s.handling_envelope_wh_mm.length===2&&s.handling_envelope_wh_mm.every(pos)&&typeof s.envelope_source==='string'&&s.envelope_source.trim()))pending('delivery_route','현재 목표 위치까지 포장/검증된 분해 상태의 반입 외형·모든 병목·회전 구간 정보 필요',['현관·복도 회전·엘리베이터·계단·창문 전 경로'],[delivery],[rules.delivery?.source]);
 else{
  const bad=segments.filter(s=>s.clear_wh_mm.some((n,i)=>n<s.handling_envelope_wh_mm[i]));
  if(bad.length)work('delivery_route','검증된 반입 취급 외형이 일부 구간보다 큼',{failed_segments:bad},['실제 병목·회전 구간'],'delivery_work',[delivery],[rules.delivery?.source]);
  else add('delivery_route','space_satisfied','전 구간의 출처 있는 취급 외형과 유효 통과 폭·높이 비교',{segments},['모든 반입 구간·회전'],[],[delivery],[rules.delivery?.source]);
 }
 const maintenance=site.maintenance||{},minimum=rules.maintenance?.minimum_extraction_mm;
 if(!proof(maintenance)||!current(maintenance)||!numeric(maintenance,'available_extraction_mm')||!pos(minimum)||!rules.maintenance?.source||maintenance.disconnect_access_verified!==true)pending('maintenance_extraction','모델별 서비스 인출량·전면 유효 공간·전기/급수 분리 접근 정보 필요',['제품 앞→아일랜드/가구·플러그/밸브 분리 위치'],[maintenance],[rules.maintenance?.source]);
 else compare('maintenance_extraction',maintenance.available_extraction_mm,minimum,['유지보수 인출 전면 공간'],maintenance,[rules.maintenance?.source]);
 const electric=site.electrical||{},er=rules.electrical||{};
 for(const [id,field,limit] of [['voltage','voltage_v',er.voltage_v],['frequency','frequency_hz',er.frequency_hz]]){
  if(!numeric(electric,field)||!pos(limit)||!er.source)pending('electrical_'+id,'제품 정격 또는 해당 콘센트 공급 정보 확인 필요',['제품 전용 콘센트의 '+field],[electric],[er.source]);
  else if(electric[field]!==limit)work('electrical_'+id,'제품 정격과 공급값 불일치',{actual:electric[field],required:limit},['콘센트 공급 '+field],'electrical_work',[electric],[er.source]);
  else add('electrical_'+id,'space_satisfied','해당 정격값만 일치 · 전기 전체 승인 아님',{actual:electric[field],required:limit},['콘센트 공급 '+field],[],[electric],[er.source]);
 }
 for(const [field,required,source] of [['grounded',er.grounding_required,er.grounding_source],['dedicated_socket',er.dedicated_socket_required,er.dedicated_socket_source]]){
  if(required!==true||!truth(electric,field))pending('electrical_'+field,'공식 연결 조건 또는 현장 콘센트 상태 확인 필요',['접지 단자·누전 보호·동시 연결 상태'],[electric],[source]);
  else if(!electric[field])work('electrical_'+field,'현재 콘센트가 확인된 공식 연결 조건을 충족하지 않음',{[field]:false},['접지·전용 콘센트'],'electrical_work',[electric],[source]);
  else add('electrical_'+field,'space_satisfied','해당 콘센트 조건 입력만 충족',{[field]:true},['접지·전용 콘센트'],[],[electric],[source]);
 }
 if(!proof(electric)||!current(electric)||floorPoseChanged||electric.whole_cord_route_verified!==true||!numeric(electric,'cord_usable_length_mm')||!numeric(electric,'cord_route_length_mm')||!truth(electric,'outlet_accessible')||!truth(electric,'extension_used'))pending('electrical_connection','제품 이동/상승 후 실제 전원선 경로·길이·접근·연장선 사용 상태 확인 필요',['제품 전원선 출구→콘센트 전체 경로'],[electric],[er.source],{stale_pose:proof(electric)&&(!current(electric)||floorPoseChanged)});
 else if(!electric.outlet_accessible||electric.extension_used)pending('electrical_connection','접근 불가 또는 연장선 사용은 정확 설명서·전문 설치자 확인 필요',['콘센트 접근·연장선/멀티탭 상태'],[electric],[er.source]);
 else compare('electrical_connection',electric.cord_usable_length_mm,electric.cord_route_length_mm,['전원선 실제 여유 길이'],electric,[er.source],'electrical_work');
 pending('electrical_capacity','회로 허용 용량·보호장치·연결 적합은 별도 전기 확인 필요 · 월간 소비전력을 전류로 바꾸지 않음',['분전반·차단기·전선·접지 계통'],[electric],[er.source]);
 result.counts=Object.fromEntries(Object.keys(OUTCOMES).map(k=>[k,items.filter(x=>x.state===k).length]));
 result.input_key=stableKey({version:ASSESSMENT_VERSION,contract_revision:contract.revision,asset_sha256:contract.asset_sha256,layout_input_key:layout.input_key,site:receivedSite});
 result.requires_reassessment_on=['product_position','yaw','base_height','floor_adjustment','cabinet_geometry','obstacles','utilities_route','evidence','construction_scope'];
 return result;
}
