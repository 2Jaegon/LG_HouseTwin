// 가전 비교에 필요한 인원·단일 공간·단일 영역만 받는다. 가전 선택은 이 흐름에서 바꾸지 않는다.
import { openEdit, editPolygon, editorHtml, wireEditor } from './kitchenarea.js';
import { kindOf, zoneName } from './areas.js';

const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const COMPARISON_SPACES={kitchen:'주방',living:'거실',bedroom:'침실',utility:'다용도실',other:'기타 공간'};
const countOf=profile=>Number.isInteger(profile?.people_count)?profile.people_count:/^[123]인$/.test(profile?.people||'')?Number(profile.people[0]):'';
const usableZone=z=>z?.zone_id&&z.polygon_m?.length>=3;
const copyZone=z=>({...z,polygon_m:z.polygon_m.map(p=>[...p])});
export function polygonArea(poly){return Math.abs(poly.reduce((sum,p,i)=>{const q=poly[(i+1)%poly.length];return sum+p[0]*q[1]-q[0]*p[1];},0))/2;}
export function comparisonZone(profile={},zones=[]){return zones.find(z=>usableZone(z)&&z.zone_id===profile.comparison_zone_id&&kindOf(z.purpose)===profile.comparison_space)||null;}
export function comparisonRequest(profile={},zones=[]){
  const zone=comparisonZone(profile,zones);
  return !zone?{before_area:true}:kindOf(zone.purpose)==='kitchen'?{scope:'kitchen',zone_id:zone.zone_id}:{scope:'space',space:kindOf(zone.purpose),zone_id:zone.zone_id};
}
export function comparisonSummaryHtml(profile={},zones=[]){
  const zone=comparisonZone(profile,zones),people=countOf(profile),ready=Number.isInteger(people)&&zone;
  const area=zone?polygonArea(zone.polygon_m):0;
  return `<div class="pfl-recommendations comparison-summary" role="group" aria-label="공간·가구원 정보에 맞춘 가전 비교">${ready?`<p class="comparison-facts"><span>${people}명</span><span>${esc(COMPARISON_SPACES[kindOf(zone.purpose)])}</span><span>${(area/3.305785).toFixed(2)}평 <small>(${Number(area.toFixed(2))} m²)</small></span></p>`:''}<button type="button" class="${ready?'link':'ghost small'}" data-comparison-edit${ready?' aria-label="가구원 수·공간 편집"':''}>${ready?'편집':'가구원 수·집 면적 입력'}</button></div>`;
}

/** 입력 초안은 원본 profile/zones와 분리한다. 저장은 마지막 확정에서만 호출한다. */
export function createComparisonDraft({profile={},zones=[],room}){
  const selected=comparisonZone(profile,zones);
  const state={step:0,people_count:countOf(profile),space:COMPARISON_SPACES[profile.comparison_space]?profile.comparison_space:null,zone_id:selected?.zone_id||null,editor:null,error:null,busy:false};
  const choices=()=>zones.filter(z=>usableZone(z)&&kindOf(z.purpose)===state.space);
  const selectZone=id=>{
    const zone=choices().find(z=>z.zone_id===id);if(!zone)return false;
    state.zone_id=id;
    // 기존 비정형 편집기를 그대로 쓰되 저장에는 실제 목적을 유지한다.
    state.editor=openEdit(room,[{...copyZone(zone),purpose:'kitchen'}],null,id);state.error=null;return true;
  };
  return {state,choices,selectZone,
    setPeople(value){const n=String(value).trim()===''?NaN:Number(value);if(!Number.isInteger(n)||n<1||n>12){state.people_count='';state.error='가구원 수를 1~12명으로 입력해 주세요';return false;}state.people_count=n;state.error=null;return true;},
    setSpace(space){if(!COMPARISON_SPACES[space])return false;if(state.space!==space){state.space=space;state.zone_id=null;state.editor=null;}state.error=null;return true;},
    newArea(){state.zone_id=null;state.editor=openEdit(room,[],null,null);state.error=null;},
    next(){if(state.step===0&&(!Number.isInteger(state.people_count)||state.people_count<1||state.people_count>12)){state.error='가구원 수를 입력해 주세요';return false;}if(state.step===1&&!state.space){state.error='리모델링할 공간을 골라 주세요';return false;}state.step=Math.min(2,state.step+1);if(state.step===2&&state.zone_id&&!state.editor)selectZone(state.zone_id);state.error=null;return true;},
    previous(){state.step=Math.max(0,state.step-1);state.error=null;},
  };
}
export function comparisonPayload(st){
  if(!Number.isInteger(st.people_count)||st.people_count<1||st.people_count>12||!COMPARISON_SPACES[st.space]||!st.editor)throw Error('인원·공간·영역을 확인해 주세요');
  return {people_count:st.people_count,people:st.people_count>=4?'4인 이상':`${st.people_count}인`,purpose:st.space,zone_id:st.zone_id,polygon_m:editPolygon(st.editor)};
}
export function comparisonBodyHtml(st,room,zones=[]){
  if(st.step===0)return `<h2>몇 명이 함께 사나요?</h2><label class="onb-model"><span>가구원 수</span><input type="number" min="1" max="12" step="1" inputmode="numeric" data-comparison-people value="${esc(st.people_count)}" aria-label="가구원 수"><span>명</span></label>`;
  if(st.step===1)return `<h2>어디를 리모델링하나요?</h2><div class="onb-chips big">${Object.entries(COMPARISON_SPACES).map(([id,label])=>`<button type="button" class="onb-chip${st.space===id?' on':''}" data-comparison-space="${id}" aria-pressed="${st.space===id}">${label}</button>`).join('')}</div>`;
  const choices=zones.filter(z=>usableZone(z)&&kindOf(z.purpose)===st.space);
  const editor=st.editor?editorHtml({...st.editor,saving:st.busy},room).replaceAll('주방 영역',`${COMPARISON_SPACES[st.space]} 영역`).replace(/<p class="hint-sm">영역에 닿은 실제 벽에만[\s\S]*?<\/p>/,''):'';
  return `<h2>${COMPARISON_SPACES[st.space]} 영역을 지정해 주세요</h2><div class="onb-chips">${choices.map(z=>`<button type="button" class="onb-chip${st.zone_id===z.zone_id?' on':''}" data-comparison-zone="${esc(z.zone_id)}" aria-pressed="${st.zone_id===z.zone_id}">${esc(z.name&&z.name!==z.purpose?z.name:COMPARISON_SPACES[st.space]||zoneName(z))} · ${(polygonArea(z.polygon_m)/3.305785).toFixed(2)}평</button>`).join('')}<button type="button" class="ghost small" data-comparison-new>새 영역 그리기</button></div>${editor}`;
}

export function openComparisonBrief({profile,zones,room,save,onDone=()=>{},onClose=()=>{},markKitchenArea=()=>{},document:doc=globalThis.document}){
  const draft=createComparisonDraft({profile,zones,room}),st=draft.state,previous=doc.activeElement;
  const box=doc.createElement('section');box.className='onb comparison-brief';box.setAttribute('role','dialog');box.setAttribute('aria-modal','true');box.setAttribute('aria-label','가구원과 리모델링 영역');doc.body.append(box);
  let closed=false;
  const dispose=()=>{if(closed)return;closed=true;box.remove();markKitchenArea(null);};
  const close=()=>{if(st.busy||closed)return;dispose();onClose();previous?.focus?.({preventScroll:true});};
  const preview=()=>markKitchenArea(st.step===2&&st.editor?editPolygon(st.editor):null);
  async function submit(){
    if(st.busy)return;
    try{const payload=comparisonPayload(st);st.busy=true;st.error=null;render();const result=await save(payload);if(closed)return;st.busy=false;close();onDone(result);}
    catch(error){if(closed)return;st.busy=false;st.error=error.message||'저장하지 못했어요. 다시 확인해 주세요';render();}
  }
  function render(){
    if(st.editor)st.editor.saving=st.busy;
    box.innerHTML=`<div class="onb-card"><div class="onb-top"><span>${st.step+1} / 3</span><button type="button" class="linklike" data-comparison-close${st.busy?' disabled':''}>취소</button></div><div class="onb-body">${comparisonBodyHtml(st,room,zones)}${st.error?`<p class="pfl-err" role="alert">${esc(st.error)}</p>`:''}</div><div class="onb-foot">${st.step?`<button type="button" class="ghost" data-comparison-prev${st.busy?' disabled':''}>이전</button>`:'<span></span>'}${st.step<2?'<button type="button" class="primary" data-comparison-next>다음</button>':''}</div></div>`;
    box.querySelector('[data-comparison-close]')?.addEventListener('click',close);
    box.querySelector('[data-comparison-prev]')?.addEventListener('click',()=>{draft.previous();render();});
    box.querySelector('[data-comparison-people]')?.addEventListener('input',event=>{st.people_count='';draft.setPeople(event.target.value);});
    box.querySelector('[data-comparison-next]')?.addEventListener('click',()=>{draft.next();render();});
    box.querySelectorAll('[data-comparison-space]').forEach(button=>button.addEventListener('click',()=>{draft.setSpace(button.dataset.comparisonSpace);render();}));
    box.querySelectorAll('[data-comparison-zone]').forEach(button=>button.addEventListener('click',()=>{draft.selectZone(button.dataset.comparisonZone);render();}));
    box.querySelector('[data-comparison-new]')?.addEventListener('click',()=>{draft.newArea();render();});
    if(st.editor&&st.step===2){wireEditor(box,st.editor,room,{changed:preview});box.querySelector('[data-ka-ok]')?.addEventListener('click',submit);box.querySelector('[data-ka-cancel]')?.addEventListener('click',close);}
    preview();
    box.querySelector(st.step===0?'[data-comparison-people]':st.step===1?'[data-comparison-space]':'[data-comparison-zone]')?.focus?.({preventScroll:true});
  }
  box.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();close();}if(event.key==='Tab'){const nodes=[...box.querySelectorAll('button:not([disabled]),input:not([disabled])')];const first=nodes[0],last=nodes.at(-1);if(event.shiftKey&&doc.activeElement===first){event.preventDefault();last?.focus();}else if(!event.shiftKey&&doc.activeElement===last){event.preventDefault();first?.focus();}}});
  render();box.querySelector('[data-comparison-people]')?.focus({preventScroll:true});
  return {close,dispose,state:st};
}
