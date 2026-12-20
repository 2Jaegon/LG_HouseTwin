import { cloneNeeds } from "./catalogconversation.js";
import { guidedKitchen } from "./hauniguided.js";
// 추천 순서·근거는 서버 결과를 표시한다. 고른 모델이나 대수는 변경하지 않는다.
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const number=(n,unit)=>Number.isFinite(n)?`${n.toLocaleString('ko-KR',{maximumFractionDigits:2})}${unit}`:'';
const validRecommendation=row=>row&&typeof row.sku==='string'&&!!row.sku.trim()
  &&['category','label'].every(k=>row[k]==null||typeof row[k]==='string')
  &&(row.rank==null||Number.isFinite(row.rank))
  &&(row.reasons==null||Array.isArray(row.reasons)&&row.reasons.every(reason=>typeof reason==='string'
    ||reason&&typeof reason==='object'&&!Array.isArray(reason)&&['label','reason'].every(k=>reason[k]==null||typeof reason[k]==='string')));
// 하우니 대화로 모은 가전 조건 (서버 core/appliance_needs.py merge_needs와 같은 모양). 대화와 왼쪽 패널이 같은 것을 보낸다
const needsOf=fs=>cloneNeeds(fs.needs);
export function recommendationRequest(fs) {
  let needs=fs.catalogComparison?cloneNeeds(fs.catalogComparison.needs):needsOf(fs);
  if (fs.recommendationFocus) needs = {...needs, wanted: [fs.recommendationFocus], query: null};
  return {...(fs.scope==='kitchen'||fs.scope==='space'?{scope:fs.scope,zone_id:fs.zone?.zone_id}:{scope:'wall',wall_id:fs.wall_id,wall_range_mm:fs.wall_range_mm}),...(needs?{needs}:{}),...(fs.guide_survey?{prefer_install_docs:true}:{}),...(guidedKitchen(fs)&&fs.pickMode==='recommend'&&!fs.catalogComparison?{modeled_only:true}:{}),...(fs.catalogComparison?.people_count?{comparison_people_count:fs.catalogComparison.people_count}:{})};
}
export const recommendationKey=(fs,profile)=>JSON.stringify([recommendationRequest(fs),fs.zone?.polygon_m,fs.clear,fs.site,profile]);
export async function loadRecommendations(fs,api,pid,{profile,current=()=>true,changed,context,force=false}={}) {
  const key=recommendationKey(fs,profile);
  if(!force&&fs.recommendation_key===key)return;
  const seq=fs.recommendation_seq=(fs.recommendation_seq||0)+1;
  fs.recommendation_key=key;fs.recommendationsLoading=true;fs.recommendationError=null;fs.recommendations=[];fs.recommendation_groups=null;fs.budget_question=null;
  try {
    const r=await api(`/api/projects/${encodeURIComponent(pid)}/assembly/recommendations`,{method:'POST',body:JSON.stringify(recommendationRequest(fs))});
    if(seq!==fs.recommendation_seq||key!==recommendationKey(fs,profile)||!current())return;
    if(!r||!Array.isArray(r.recommendations)||r.recommendations.some(row=>!validRecommendation(row)))throw new Error('추천 응답을 확인하지 못했어요. 다시 시도해 주세요.');
    const seen=new Set();
    fs.planning_context=r.planning_context||{};fs.recommendations=(Array.isArray(r.recommendations)?r.recommendations:[]).filter(row=>typeof row?.sku==='string'&&!seen.has(row.sku)&&seen.add(row.sku));fs.recommendation_revision=r.revision;
    fs.recommendation_groups=Array.isArray(r.groups)?r.groups:null;fs.budget_question=r.budget_question||null;fs.category_metadata=r.category_metadata||[];fs.combination=r.combination||null;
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
/** 가구원 수 한 줄. 서버는 모르면 'unknown'을 보낸다. */
export function householdText(h) {
  if(Number.isInteger(h?.people_count))return `가구원 수 ${h.people_count}명`;
  if(h?.confirmed_count===true&&h.label&&h.label!=='unknown')return h.label;
  if(Number.isInteger(h?.minimum_people))return `${h.minimum_people}인 이상`;
  return '가구원 수 모름';
}
export function recommendationsHtml(fs,{title=true,retryLabel='추천 다시 읽기'}={}) {
  const c=fs.planning_context,h=c?.household,house=c?.house,kitchen=c?.kitchen;
  if(!c&&!fs.recommendationsLoading&&!fs.recommendationError)return '';
  const area=(o)=>[number(o.area_m2,'㎡'),number(o.pyeong,'평')].filter(Boolean).join(' · ');
  return `<div class="pfl-recommendations">${title?'<b>추천 기준</b>':''}${fs.recommendationsLoading?'<p>추천 모델을 읽는 중…</p>':''}${house?`<p>집 ${house.area_m2?`${area(house)} <small>${house.confirmed?'직접 입력':'바닥 면적으로 추정'}</small>`:'면적 확인 필요'}</p>`:''}${kitchen?`<p>주방 ${kitchen.area_m2?area(kitchen):'면적 확인 필요'}${Number.isFinite(kitchen.width_mm)&&Number.isFinite(kitchen.depth_mm)?` · ${number(kitchen.width_mm,'')} × ${number(kitchen.depth_mm,' mm')}`:''}</p>`:''}<p>${esc(householdText(h))}</p>${fs.recommendationError?`<p class="pfl-err">${esc(fs.recommendationError)}</p><button class="ghost small" data-pf-recommendations-retry>${esc(retryLabel)}</button>`:''}</div>`;
}
