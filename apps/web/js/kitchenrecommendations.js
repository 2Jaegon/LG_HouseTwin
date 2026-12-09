// 추천 순서·근거는 서버 결과를 표시한다. 고른 모델이나 대수는 변경하지 않는다.
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const number=(n,unit)=>Number.isFinite(n)?`${n.toLocaleString('ko-KR',{maximumFractionDigits:2})}${unit}`:'';
export function recommendationRequest(fs) {
  return fs.scope==='kitchen'?{scope:'kitchen',zone_id:fs.zone?.zone_id}:{scope:'wall',wall_id:fs.wall_id,wall_range_mm:fs.wall_range_mm};
}
export const recommendationKey=(fs,profile)=>JSON.stringify([recommendationRequest(fs),fs.zone?.polygon_m,fs.clear,fs.site,profile]);
export async function loadRecommendations(fs,api,pid,{profile,current=()=>true,changed,context,force=false}={}) {
  const key=recommendationKey(fs,profile);
  if(!force&&fs.recommendation_key===key)return;
  const seq=fs.recommendation_seq=(fs.recommendation_seq||0)+1;
  fs.recommendation_key=key;fs.recommendationsLoading=true;fs.recommendationError=null;fs.recommendations=[];
  try {
    const r=await api(`/api/projects/${encodeURIComponent(pid)}/assembly/recommendations`,{method:'POST',body:JSON.stringify(recommendationRequest(fs))});
    if(seq!==fs.recommendation_seq||key!==recommendationKey(fs,profile)||!current())return;
    fs.planning_context=r.planning_context||{};fs.recommendations=Array.isArray(r.recommendations)?r.recommendations:[];fs.recommendation_revision=r.revision;
    context?.(fs.planning_context);
  } catch(e) {if(seq===fs.recommendation_seq&&current())fs.recommendationError=e.message||'추천 정보를 읽지 못했어요';}
  finally {if(seq===fs.recommendation_seq){fs.recommendationsLoading=false;changed?.();}}
}
export function rankedProducts(products,fs) {
  const ranks=new Map((fs.recommendations||[]).map((r,i)=>[r.sku,Number.isFinite(r.rank)?r.rank:i]));
  return products.map((p,i)=>({p,i})).sort((a,b)=>(ranks.get(a.p.sku)??Infinity)-(ranks.get(b.p.sku)??Infinity)||a.i-b.i).map(x=>x.p);
}
/** 기본 제품 목록은 서버 추천 SKU가 들어 있는 제품군부터 보인다. 사용자가 고른 가격·크기 정렬은 유지한다. */
export function rankedFamilies(families,fs,sort='') {
  if(sort)return [...families];
  const ranks=new Map((fs.recommendations||[]).map((r,i)=>[r.sku,Number.isFinite(r.rank)?r.rank:i]));
  const rank=f=>Math.min(...f.variants.map(v=>ranks.get(v.sku)??Infinity));
  return families.map((f,i)=>({f,i})).sort((a,b)=>rank(a.f)-rank(b.f)||a.i-b.i).map(x=>x.f);
}
export function recommendationBadge(fs) {
  const h=fs.planning_context?.household;
  return h?.confirmed_count===true&&Number.isInteger(h.people_count)?'인원수 기반 추천':Number.isInteger(h?.minimum_people)&&h.minimum_people>=4?`${h.minimum_people}명 이상 가구 참고 추천`:'공간 기준 추천';
}
export function recommendationsHtml(fs) {
  const c=fs.planning_context,h=c?.household,house=c?.house,kitchen=c?.kitchen;
  if(!c&&!fs.recommendationsLoading&&!fs.recommendationError)return '';
  return `<div class="pfl-recommendations"><b>공간·가구원 정보에 맞춘 가전 비교</b>${fs.recommendationsLoading?'<p>추천 모델을 읽는 중…</p>':''}${house?`<p>집 전용면적 ${[number(house.area_m2,'㎡'),number(house.pyeong,'평')].filter(Boolean).join(' · ')||'확인 필요'} <small>${house.confirmed?'직접 확인한 면적':'바닥에서 계산한 추정 · 확인 필요'}</small></p>`:''}${kitchen?`<p>선택 주방 ${[number(kitchen.area_m2,'㎡'),number(kitchen.pyeong,'평')].filter(Boolean).join(' · ')||'확인 필요'}${Number.isFinite(kitchen.width_mm)&&Number.isFinite(kitchen.depth_mm)?` · ${number(kitchen.width_mm,'')} × ${number(kitchen.depth_mm,' mm')}`:''}</p>`:''}<p>${esc(h?.label||'가구원 수 모름')}${h?.confirmed_count===true?'':Number.isInteger(h?.minimum_people)?' · 정확 인원수 미확인':' · 가구원 수 입력 필요'}</p><p class="hint-sm">추천은 용량·공간 비교용이에요. 선택한 모델은 자동으로 바꾸지 않고 설치 조건은 별도로 검사해요.</p><button class="link" data-pf-household-edit>가구원 수·집 면적 입력</button>${fs.recommendationError?`<p class="pfl-err">${esc(fs.recommendationError)}</p><button class="ghost small" data-pf-recommendations-retry>추천 다시 읽기</button>`:''}</div>`;
}
