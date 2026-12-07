import {esc,guard} from './core.js';
export function mountWaterSurface(panel,getData,save){
 const d=getData();if(d.contract.placement==='under_sink')return;
 const kind=d.contract.placement==='floor_standing'?'floor':'countertop',s=d.site.selected_surface||{};
 const box=document.createElement('fieldset');box.innerHTML=`<legend>선택한 ${kind==='floor'?'바닥':'상판'} 기준 배치</legend><p>기본 높이는 미리보기입니다. 실제 설치면 ID·높이·유효 경계를 입력하세요.</p><label>설치면 ID<input data-id value="${esc(s.id||'')}"></label><label>상면 높이 mm<input data-top type="number" value="${s.top_y_mm??''}"></label><label>입력 근거<select data-evidence>${[['unknown','미확인'],['scan','스캔'],['measured','실측'],['site_verified','현장 확인']].map(([v,l])=>`<option value="${v}" ${v===s.evidence?'selected':''}>${l}</option>`).join('')}</select></label>${['최소 X','최소 Z','최대 X','최대 Z'].map((l,i)=>`<label>${l} mm<input data-bound="${i}" type="number" value="${s.bounds_xz_mm?.[i]??''}"></label>`).join('')}<button type="button">선택 설치면 적용</button>`;
 panel.querySelector('[data-result]').before(box);box.querySelector('button').onclick=guard(()=>{
  const nums=[box.querySelector('[data-top]'),...box.querySelectorAll('[data-bound]')];if(nums.some(n=>n.value.trim()===''||!Number.isFinite(Number(n.value))))throw Error('설치면 높이와 경계를 입력하세요.');
  const selected_surface={id:box.querySelector('[data-id]').value.trim(),kind,top_y_mm:Number(nums[0].value),bounds_xz_mm:nums.slice(1).map(n=>Number(n.value)),evidence:box.querySelector('[data-evidence]').value};
  return save({site:{...getData().site,selected_surface}});
 });
}
