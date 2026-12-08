import {esc,guard} from './core.js';
// Reuses the dishwasher utility location_m / present / accessible convention.
// Numeric entry records measured positions; it does not invent a scan detection.
export function mountWaterSite(panel,getData,save){
 const data=getData();
 const s=data.site, form=document.createElement('fieldset');form.className='water-site';
 const tri=(key,label,v)=>`<label>${label}<select data-tri="${key}"><option value="">미확인</option><option value="true" ${v===true?'selected':''}>확인됨</option><option value="false" ${v===false?'selected':''}>없음 / 미충족</option></select></label>`;
 const num=(key,label,v)=>`<label>${label}<input data-num="${key}" type="number" step="any" value="${v??''}"></label>`;
 const pinNames=[['water_pin','inlet_valve','급수'],['drain_pin','drain_branch','배수'],['power_pin','outlet','전원']];
 form.innerHTML=`<legend>설비와 실측 정보</legend><p>미입력은 미확인입니다. 실제 확인한 위치·경로만 입력하세요.</p>`+
 pinNames.map(([k,shared,label])=>{const pin=s[k]||{},u=s.utilities?.[shared]||{};return `<fieldset><legend>${label} 핀</legend>${tri(k+'status','존재 확인',pin.status==='confirmed'?true:pin.status==='absent'?false:null)}${tri(k+'access','접근 가능',u.accessible)}${[0,1,2].map(i=>num(k+i,['X','높이 Y','Z'][i]+' mm',pin.location_mm?.[i]??(u.location_m?.[i]!=null?u.location_m[i]*1000:null))).join('')}</fieldset>`;}).join('')+
 num('water_pressure_kpa','급수 수압 kPa',s.water_pressure_kpa)+num('ambient_c','설치 장소 온도 °C',s.ambient_c)+num('wall_gap_mm','본체–벽 최소 거리 mm',s.wall_gap_mm)+
 [['body_pose_measured','본체 위치 실측'],['support','상판 전체 지지·수평 실측'],['mount','고정 조건 확인'],['clearances','이격 조건 확인'],['power','전원 규격·접지 확인']].map(([k,l])=>tri(k,l,s[k])).join('')+
 (data.contract.placement==='under_sink'?`<fieldset><legend>하부장 실측</legend>${['internal_whd_mm','opening_whd_mm'].map(k=>[0,1,2].map(i=>num(k+i,(k==='internal_whd_mm'?'내부 유효 ':'문 개구부 ')+['폭','높이','깊이'][i]+' mm',s[k]?.[i])).join('')).join('')}${tri('cabinet_measured','장 치수 실측',s.cabinet_measured)}${tri('lower_pose_measured','본체 위치 실측',s.lower_pose_measured)}${tri('service','필터 교체·정비 공간 확인',s.service)}${tri('external','필수 외장품 공간 확인',s.external)}</fieldset>`:'')+
 `<label>호스 통과 방식<select data-drill>${[['unknown','확인 필요'],['not_needed','통과 타공 불필요'],['existing','기존 구멍'],['new_required','추가 타공 필요'],['feasibility_unknown','타공 가능 여부 확인 필요']].map(([v,l])=>`<option value="${v}" ${s.hose_passage===v?'selected':''}>${l}</option>`).join('')}</select></label>`+
 `<fieldset><legend>급수 실제 경로</legend><p>경유점을 한 줄에 X, Y, Z(mm)로 입력합니다. 직선거리만으로 연결 가능을 판정하지 않습니다. 공식 길이 기준 미확인 SKU는 계속 확인 필요입니다.</p><textarea data-route aria-label="급수 실제 경로">${esc((s.routes?.supply?.points_mm||[]).map(p=>p.join(', ')).join('\n'))}</textarea>${tri('route_confirmed','실제 경로 확인',s.routes?.supply?.confirmed)}</fieldset><button type="button" data-save-site>설비 실측 저장</button><p data-site-message aria-live="polite"></p>`;
 const provenance=document.createElement('label');provenance.innerHTML='이번 설비 입력 근거<select data-site-evidence><option value="unknown">미확인</option><option value="measured">실측</option><option value="site_verified">현장 확인</option><option value="scan">스캔</option></select>';form.querySelector('[data-save-site]').before(provenance);provenance.querySelector('select').value=s.input_evidence_kind||'unknown';
 const official=document.createElement('fieldset');official.innerHTML='<legend>모델 설명서 확인 항목</legend>'+(data.contract.installation_checks||[]).map(r=>typeof r.expected==='boolean'?tri(r.key,r.datum,s[r.key]):num(r.key,r.datum+' '+(r.unit||''),s[r.key])).join('');
 if(data.contract.maintenance?.required)official.innerHTML+=tri('service_access_confirmed','전면 덮개 및 필터 인출 가능',s.service_access_confirmed)+`<label>정비 공간 입력 근거<select data-service-source><option value="unknown">미확인</option><option value="measured" ${s.service_access_source==='measured'?'selected':''}>실측</option><option value="site_confirmed" ${s.service_access_source==='site_confirmed'?'selected':''}>현장 확인</option><option value="scan" ${s.service_access_source==='scan'?'selected':''}>스캔만 확인</option></select></label>`;
 if(official.children.length>1)form.querySelector('[data-save-site]').before(official);
 panel.querySelector('[data-result]').before(form);
 form.querySelector('[data-save-site]').onclick=guard(async()=>{
  const current=getData();const result=structuredClone(current.site);const bool=k=>{const v=form.querySelector(`[data-tri="${k}"]`)?.value;return v==='true'?true:v==='false'?false:null;};
  const number=k=>{const v=form.querySelector(`[data-num="${k}"]`)?.value;return v==null||v.trim()===''?null:Number(v);};
  result.evidence={...result.evidence};
  const kind=form.querySelector('[data-site-evidence]').value;result.input_evidence_kind=kind;
  for(const rule of current.contract.installation_checks||[]){result[rule.key]=typeof rule.expected==='boolean'?bool(rule.key):number(rule.key);result.evidence[rule.key]={kind,measurement_point:rule.datum};}
  if(current.contract.maintenance?.required){result.service_access_confirmed=bool('service_access_confirmed');result.service_access_source=form.querySelector('[data-service-source]').value;result.evidence.filter_access={kind:result.service_access_source==='site_confirmed'?'site_verified':result.service_access_source,measurement_point:'전면 덮개 인출 및 필터 상승·인출 동선'};}
  result.utilities={...result.utilities};
  for(const [k,shared] of pinNames){const v=bool(k+'status'),pos=[0,1,2].map(i=>number(k+i)),complete=pos.every(Number.isFinite);result[k]={status:v===true?'confirmed':v===false?'absent':'unknown',location_mm:complete?pos:null};result.utilities[shared]={present:v,accessible:bool(k+'access'),location_m:complete?pos.map(x=>x/1000):null,source:'user_measured'};}
  for(const k of ['water_pressure_kpa','ambient_c','wall_gap_mm'])result[k]=number(k);
  for(const k of ['body_pose_measured','support','mount','clearances','power','cabinet_measured','lower_pose_measured','service','external'])if(form.querySelector(`[data-tri="${k}"]`))result[k]=bool(k);
  for(const k of ['internal_whd_mm','opening_whd_mm']){const v=[0,1,2].map(i=>number(k+i));if(v.every(Number.isFinite))result[k]=v;else delete result[k];}
  for(const key of ['water_pin','drain_pin','power_pin','water_pressure_kpa','ambient_c','wall_gap_mm','support','mount','clearances','power','cabinet','service','external','hose_passage']){const fact=current.contract.installation_facts?.[key];result.evidence[key]={kind,measurement_point:fact?.datum||'선택한 제품의 해당 설비·지지·정비 공간 현장 확인'};}
  result.hose_passage=form.querySelector('[data-drill]').value;
  const raw=form.querySelector('[data-route]').value.trim(),points=raw?raw.split(/\n/).map(line=>line.split(',').map(x=>Number(x.trim()))):[];
  if(points.length&&(points.length<2||points.some(p=>p.length!==3||p.some(v=>!Number.isFinite(v)))))throw Error('경로는 두 개 이상의 X,Y,Z 경유점으로 입력하세요.');
  const changed=JSON.stringify(points)!==JSON.stringify(result.routes?.supply?.points_mm||[]);
  if(changed){result.routes={...result.routes,supply:{...result.routes?.supply,continuous:null,crosses_walkway:null,protected_crossing:null}};}
  result.routes={...result.routes,supply:{...result.routes?.supply,points_mm:points,confirmed:bool('route_confirmed')===true,pose_revision:current.state.pose_revision}};
  await save({site:result});data.site=result;form.querySelector('[data-site-message]').textContent='저장됨. 공식 근거가 없는 항목은 확인 필요로 유지합니다.';
 });
}
