import {guard} from './core.js';
import {mountFieldRouteReview} from './water-field-route-controls.js';
export function mountWaterReview(panel,getData,save){
 mountFieldRouteReview(panel,getData,save);
 const s=getData().site,form=document.createElement('fieldset');
 const tri=(k,label,v)=>`<label>${label}<select data-review="${k}"><option value="">미확인</option><option value="true" ${v===true?'selected':''}>확인됨</option><option value="false" ${v===false?'selected':''}>충족하지 않음</option></select></label>`;
 form.innerHTML=`<legend>공사 범위와 경로 확인</legend><label>공사 허용 범위<select data-scope>${[['unknown','모름'],['none','무수정'],['furniture','가구 일부 수정'],['utilities','전기·배관 검토']].map(([k,l])=>`<option value="${k}" ${s.work_scope===k?'selected':''}>${l}</option>`).join('')}</select></label><label>이번 입력 근거<select data-evidence><option value="scan">스캔</option><option value="measured">실측</option><option value="site_verified">현장 확인</option><option value="unknown">미확인</option></select></label><p>허용 범위만으로 설치 가능으로 바뀌지 않습니다. 단절된 아일랜드는 연속 경로가 확보될 때까지 통과하지 않습니다.</p>${tri('continuous','급수 경로가 끝까지 연속됨',s.routes?.supply?.continuous)}${tri('crosses_walkway','급수 호스가 통로를 횡단함',s.routes?.supply?.crosses_walkway)}${tri('protected_crossing','횡단 구간의 보호 통로 확보',s.routes?.supply?.protected_crossing)}${getData().contract.placement==='under_sink'?tri('body_extraction_clear','본체 인출 경로 확보',s.body_extraction_clear)+tri('filter_replacement_clear','필터 교환 경로 확보',s.filter_replacement_clear):''}<button type="button">추가 확인 저장</button>`;
 panel.querySelector('[data-result]').before(form);
 form.querySelector('button').onclick=guard(async()=>{
  const data=getData(),site=structuredClone(data.site),kind=form.querySelector('[data-evidence]').value;
  site.work_scope=form.querySelector('[data-scope]').value;site.evidence={...site.evidence};site.routes={...site.routes};
  for(const el of form.querySelectorAll('[data-review]')){
   const key=el.dataset.review,value=el.value==='true'?true:el.value==='false'?false:null;
   if(['continuous','crosses_walkway','protected_crossing'].includes(key)){site.routes.supply={...site.routes.supply,[key]:value};site.evidence['supply:'+key]={kind,measurement_point:'급수 연결 시작점부터 종단까지 전체 경로'};}
   else{site[key]=value;site.evidence[key]={kind,measurement_point:'하부장 개구부부터 본체·필터의 인출 경로'};}
  }
  await save({site});
 });
}
