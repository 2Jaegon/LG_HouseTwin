import {guard} from './core.js';
export function mountFieldRouteReview(panel,getData,save){
 const policy=getData().contract.route_policy;
 if(policy?.mode!=='installer_field_assessment')return;
 const form=document.createElement('fieldset');
 form.innerHTML='<legend>설치기사 현장 경로 확인</legend><p>고정 최대 호스 길이가 공개되지 않은 SKU입니다. 현재 연결점과 실제 경로, 수압·배수 구조를 확인한 기사 기록만 입력하세요. 공사 허용은 확인 기록이 아닙니다.</p>';
 for(const key of Object.keys(policy.segments)){
  const block=document.createElement('div');block.dataset.segment=key;
  block.innerHTML=`<strong>${key==='supply'?'급수':'배수'}</strong><label>판정<select data-decision><option value="">미확인</option><option value="true">기사 확인: 현재 경로 가능</option><option value="false">기사 확인: 현재 경로 불가</option></select></label><label>확인 기록 식별자<input data-record></label><label>확인 날짜<input data-date type="date"></label><label><input data-pressure type="checkbox">기사의 수압 확인</label><label><input data-drain type="checkbox">기사의 배수 구조 확인</label>`;
  const a=getData().site.routes?.[key]?.installer_assessment||{};
  block.querySelector('[data-decision]').value=typeof a.acceptable==='boolean'?String(a.acceptable):'';
  block.querySelector('[data-record]').value=a.record_id||'';block.querySelector('[data-date]').value=a.checked_at||'';
  block.querySelector('[data-pressure]').checked=a.water_pressure_checked===true;block.querySelector('[data-drain]').checked=a.drain_layout_checked===true;
  form.append(block);
 }
 const button=document.createElement('button');button.type='button';button.textContent='기사 확인 기록 저장';form.append(button);
 panel.querySelector('[data-result]').before(form);
 button.onclick=guard(async()=>{
  const d=getData(),site=structuredClone(d.site);site.routes={...site.routes};site.evidence={...site.evidence};
  for(const b of form.querySelectorAll('[data-segment]')){
   const key=b.dataset.segment,r={...site.routes[key]},v=b.querySelector('[data-decision]').value;
   r.installer_assessment={acceptable:v===''?null:v==='true',record_id:b.querySelector('[data-record]').value.trim(),checked_at:b.querySelector('[data-date]').value,water_pressure_checked:b.querySelector('[data-pressure]').checked,drain_layout_checked:b.querySelector('[data-drain]').checked,kind:'site_verified',pose_revision:d.state.pose_revision,points_mm:structuredClone(r.points_mm||null)};
   site.routes[key]=r;site.evidence[key+':installer_assessment']={kind:'site_verified',measurement_point:policy.segments[key].datum};
  }
  await save({site});
 });
}
