import {esc,guard} from './core.js';
// World mm, field-measured geometry. This never changes a product contract.
export function mountWaterGeometry(panel,getData,save){
 const form=document.createElement('fieldset');form.innerHTML=`<legend>실측 장애물·외장품·정비 공간</legend><p>배수 트랩, 경첩, 선반 등의 실제 범위를 입력하세요. 외장품은 설치 현장의 기록이며 제품 공식 구성품으로 등록되지 않습니다.</p><div data-boxes></div><button type="button" data-add>범위 추가</button><button type="button" data-save>범위 저장</button><p data-message aria-live="polite"></p>`;
 panel.querySelector('[data-result]').before(form);
 const add=(kind='obstacles_mm',b={})=>{
  const row=document.createElement('fieldset');row.innerHTML=`<label>종류<select data-kind>${[['obstacles_mm','장애물'],['installed_components_mm','현장 외장품'],['service_volumes_mm','비워 둘 정비 공간'],['walkway_volumes_mm','통로 공간']].map(([k,l])=>`<option value="${k}" ${kind===k?'selected':''}>${l}</option>`).join('')}</select></label><label>이름<input data-id value="${esc(b.id||'')}"></label>${['min','max'].map(k=>`<div>${k==='min'?'최소':'최대'} 좌표 mm ${['X','Y','Z'].map((axis,i)=>`<label>${axis}<input data-${k}="${i}" type="number" step="any" value="${b[k]?.[i]??''}"></label>`).join('')}</div>`).join('')}<label><input data-verified type="checkbox" ${b.verified?'checked':''}>실측으로 확인한 범위</label><button type="button" data-remove>이 범위 삭제</button>`;
  row.querySelector('[data-remove]').onclick=()=>row.remove();form.querySelector('[data-boxes]').append(row);
 };
 for(const key of ['obstacles_mm','installed_components_mm','service_volumes_mm','walkway_volumes_mm'])for(const b of getData().site[key]||[])add(key,b);
 form.querySelector('[data-add]').onclick=()=>add();
 form.querySelector('[data-save]').onclick=guard(async()=>{
  const site=structuredClone(getData().site);for(const key of ['obstacles_mm','installed_components_mm','service_volumes_mm','walkway_volumes_mm'])site[key]=[];
  const ids=new Set();
  for(const row of form.querySelector('[data-boxes]').children){
   const id=row.querySelector('[data-id]').value.trim();if(!id||ids.has(id))throw Error('각 범위에 서로 다른 이름을 입력하세요.');ids.add(id);
   const b={id,verified:row.querySelector('[data-verified]').checked};
   for(const k of ['min','max'])b[k]=[...row.querySelectorAll(`[data-${k}]`)].map(e=>e.value.trim()===''?NaN:Number(e.value));
   if([...b.min,...b.max].some(v=>!Number.isFinite(v))||b.min.some((v,i)=>v>=b.max[i]))throw Error('유효한 최소·최대 좌표를 입력하세요.');
   site[row.querySelector('[data-kind]').value].push(b);
  }
  await save({site});form.querySelector('[data-message]').textContent='저장했습니다. 미실측 범위의 간섭은 확인 필요로 표시합니다.';
 });
}
