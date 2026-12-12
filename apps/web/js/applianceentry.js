import { recommendationBadge } from './kitchenrecommendations.js';
import { selectionSummary } from './catalogsections.js';

// 앞 단계에서 확정한 SKU 배열이 설계의 원본이다. 반복 SKU는 수량이며 자동 정리하지 않는다.
const validList=skus=>Array.isArray(skus)&&skus.length>0&&skus.length<=12&&skus.every(s=>typeof s==='string'&&s.trim().length>0&&s.length<=40);
const sameModels=(a,b)=>JSON.stringify([...a].sort())===JSON.stringify([...b].sort());

export const hasConfirmedAppliances=selection=>selection?.confirmed===true&&validList(selection.skus);

/** 종류만 고른 온보딩과 모델까지 확정한 선택을 구분한다. 옛 설계는 외부 선택의 초안이다. */
export function applianceSelection(profile={},assembly={}) {
  const planned=Array.isArray(profile?.planned)?profile.planned:[];
  const skus=planned.filter(p=>typeof p?.sku==='string'&&p.sku.trim()).map(p=>p.sku);
  const cat=(planned.find(p=>!p?.sku)||planned[0])?.category||null;
  if(skus.length)return {skus,cat,confirmed:skus.length===planned.length&&validList(skus),source:'profile'};
  const stored=assembly?.plan_options?.skus;
  return {skus:Array.isArray(stored)&&stored.every(s=>typeof s==='string')?[...stored]:[],cat,confirmed:false,source:'draft'};
}

/** 기존 선택을 중복 추가하지 않고 진입 제품·기존 세트에 필요한 수량을 채운다. */
export function mergeApplianceSeeds(skus=[],seeds=[]) {
  const result=[...skus],required=new Map();
  for(const sku of seeds)if(typeof sku==='string'&&sku.trim())required.set(sku,(required.get(sku)||0)+1);
  for(const [sku,count] of required)for(let n=result.filter(s=>s===sku).length;n<count;n++)result.push(sku);
  return result;
}

export function applianceSeeds(start={}) {
  const rows=start.rows||start.run?.rows||{};
  return Object.values(rows).flat().map(row=>typeof row?.app==='string'?row.app:row?.app?.sku).filter(s=>typeof s==='string'&&s.trim());
}

/** PUT 기본값으로 가족·공간을 지우지 않는다. owned를 생략해 기존 보유 가전 위치를 유지한다. */
export function plannedApplianceProfile(profile={},skus,productOf,{allowEmpty=false}={}) {
  if(!(allowEmpty&&Array.isArray(skus)&&!skus.length)&&!validList(skus))throw new Error('설계에 사용할 가전을 1~12대 선택해 주세요');
  const planned=skus.map(sku=>{
    const product=productOf(sku);
    if(!product||typeof product.category!=='string'||!product.category)throw new Error('선택한 모델 정보를 확인해 주세요');
    return {category:product.category,sku};
  });
  return {people:profile.people||'unknown',remodel:profile.remodel||'unknown',spaces:structuredClone(profile.spaces||{}),planned,
    ...Object.fromEntries(['people_count','comparison_space','comparison_zone_id'].filter(k=>Object.hasOwn(profile,k)).map(k=>[k,profile[k]])),
    ...(Object.hasOwn(profile,'area_m2')?{area_m2:profile.area_m2}:{})};
}

export function confirmedApplianceSelection(home,skus) {
  const saved=applianceSelection(home?.profile);
  if(!validList(skus)||!hasConfirmedAppliances(saved)||!sameModels(saved.skus,skus))throw new Error('저장된 가전 모델과 수량이 달라요. 선택을 다시 확인해 주세요');
  return {...saved,skus:[...skus],confirmed:true,source:'confirmed'};
}

export function planningEntryStart(start={}) {
  if(!start.run&&start.rows&&Object.values(start.rows).flat().length>1)return {...(start.room?{room:start.room}:{}),note:'선택한 가전 전체를 배치안에서 먼저 확인해 주세요'};
  return start;
}

/** 모든 맞춤가구 진입의 공통 문. 선택 취소/실패 동안 기존 편집기를 유지한다. */
export function createApplianceEntry({getSelection,choose,enter,prepare=null,onError=()=>{},requireSaved=false}) {
  let pending=null;
  return (start={})=>{
    if(pending)return pending;
    let finish;
    const task=new Promise(resolve=>{finish=resolve;});pending=task;
    (async()=>{
      if(prepare&&await prepare()===false)return false;
      const current=getSelection(),seeded=mergeApplianceSeeds(current.skus,applianceSeeds(start));
      if(!hasConfirmedAppliances(current)||JSON.stringify(seeded)!==JSON.stringify(current.skus)){
        if(requireSaved){onError(new Error('LG 제품 목록에서 사용할 모델과 수량을 선택·저장한 뒤 설계해 주세요'));return false;}
        const selected=await choose({...current,skus:seeded});
        if(!validList(selected))return false;
        const latest=getSelection();
        if(!hasConfirmedAppliances(latest)||!sameModels(latest.skus,selected))return false;
        const required=applianceSeeds(start);
        if(JSON.stringify(mergeApplianceSeeds(selected,required))!==JSON.stringify(selected)){
          onError(new Error('이 제품으로 장을 만들려면 해당 제품을 선택 목록에 유지해 주세요'));
          return false;
        }
      }
      await enter(start);return true;
    })().then(result=>{pending=null;finish(result);},error=>{pending=null;onError(error);finish(false);});
    return task;
  };
}

const htmlEsc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const selectable=p=>p&&!p.demo_only&&p.listed!==false&&['ACTIVE','SOLD_OUT'].includes(p.sale_status)&&['w','h','d'].every(k=>Number.isFinite(p.product_dims_mm?.[k])&&p.product_dims_mm[k]>0);
export function inlineApplianceCardHtml(product,state,recommendations={}){
  if(product?.demo_only)return '';
  const sku=product.sku,n=state.skus.filter(s=>s===sku).length,blocked=!selectable(product)||state.saving&&state.editing;
  const rec=recommendations.recommendations?.find(r=>r.sku===sku);
  const verdict=rec?.installation_status||rec?.status||rec?.verdict;
  const check=['no_fit','unmet','blocked','not_installable'].includes(verdict)?'설치불가':['check','need_check','unknown','site','needs_verification'].includes(verdict)?'설치 확인 필요':null;
  const badge=rec?.label==='인원수 기반 추천'?recommendationBadge(recommendations):rec?.label||recommendationBadge(recommendations);
  return `<div class="design-model" data-design-model="${htmlEsc(sku)}">${rec?`<span class="kit-tag rec">${htmlEsc(badge)}</span>${check?`<small class="design-install-status">${check}</small>`:''}`:''}<button type="button" class="small ghost" data-design-add="${htmlEsc(sku)}"${blocked||state.skus.length>=12?' disabled':''}>${n?'1대 더':'설계에 담기'}</button><label>수량 <input type="number" min="0" max="12" step="1" data-design-qty="${htmlEsc(sku)}" aria-label="${htmlEsc(sku)} 설계 수량" value="${n}"${blocked?' disabled':''}></label>${!selectable(product)?'<small>실제 판매 모델·제품 치수 확인 필요</small>':''}</div>`;
}
export function inlineApplianceEntryHtml(state,nameOf=s=>s,{mode='lg',productOf=()=>null,variantsOf=()=>[]}={}){
  const summary=selectionSummary(state.skus,productOf),n=summary.quantity,builtin=mode==='builtin',disabled=state.saving&&state.editing?' disabled':'';
  const color=p=>p?.color||(p?.cmf_options||[]).map(c=>c.color).filter(Boolean).join(' / ');
  const rows=summary.rows.map(({sku,quantity,product:p,unitKrw})=>{
    const variants=variantsOf(sku).filter(selectable);
    const edit=builtin?`<div class="picked-controls">${variants.length>1?`<select data-picked-variant="${htmlEsc(sku)}" aria-label="${htmlEsc(sku)} 모델·색상 변경"${disabled}>${variants.map(v=>`<option value="${htmlEsc(v.sku)}"${v.sku===sku?' selected':''}>${htmlEsc(color(v)||v.sku)} · ${htmlEsc(v.sku)}</option>`).join('')}</select>`:''}<label>수량 <input type="number" min="0" max="12" step="1" data-picked-qty="${htmlEsc(sku)}" aria-label="${htmlEsc(sku)} 선택 수량" value="${quantity}"${disabled}></label><button type="button" class="ghost small" data-picked-remove="${htmlEsc(sku)}" aria-label="${htmlEsc(sku)} 선택에서 빼기"${disabled}>빼기</button></div>`:'';
    return `<li><b>${htmlEsc(p?.name||nameOf(sku))} ${quantity}대</b><small>${htmlEsc(sku)}${color(p)?` · ${htmlEsc(color(p))}`:''} · ${unitKrw===null?'가격 확인 필요':`${unitKrw.toLocaleString('ko-KR')}원`}</small>${edit}</li>`;
  }).join('');
  const picked=n?`<details class="design-picked" id="${builtin?'builtinPicked':'lgPicked'}"><summary>선택한 가전 ${n}대</summary><ul>${rows}</ul><p>제품 가격 합계 ${summary.totalKrw===null?'확인 필요':`${summary.totalKrw.toLocaleString('ko-KR')}원`}</p></details>`:`<span class="design-hint">선택한 가전 0대</span>`;
  const acts=state.editing?`<span class="design-acts"><button type="button" class="ghost small" data-design-cancel${state.saving?' disabled':''}>변경 취소</button><button type="button" class="primary small" data-design-commit${state.saving||!n?' disabled':''}>변경 완료</button></span>`:builtin?`<button type="button" class="${state.ready?'primary':'ghost'} small" data-run-new${state.ready?'':' disabled'}>직접 설계하기</button>`:`<button type="button" class="ghost small" data-design-view>빌트인에서 보기</button>`;
  const hint=builtin?(n?'<p class="design-note">설계 선택이며, 공간 배치는 별도예요.</p>':'<button type="button" class="linklike" data-design-browse>설계할 가전 고르기</button>'):'';
  return `<div class="design-row">${picked}${acts}</div>${hint}${state.saving?'<p class="design-note" role="status">선택을 저장하는 중…</p>':''}${state.error?`<p class="pfl-err design-note" role="alert">${htmlEsc(state.error)} <button type="button" class="link" data-design-retry>다시 저장</button></p>`:''}`;
}

/** 일반 목록은 직렬 자동 저장, 설계에서 돌아온 변경은 완료 전까지 로컬 초안이다. */
export function createInlineApplianceSelection({initial={},productOf,save,onChange=()=>{},onSaved=()=>{}}){
  const st={skus:[...(initial.skus||[])],confirmed:!!initial.confirmed,saving:false,error:null,editing:false};
  let disposed=false,seq=0,pending=null,dirty=false,baseline=null;
  const state=()=>({...st,skus:[...st.skus],ready:!st.saving&&!st.error&&!st.editing&&!dirty&&hasConfirmedAppliances(st)});
  const emit=()=>{if(!disposed)onChange(state());};
  function flush(){
    if(pending)return pending;
    st.saving=true;emit();
    pending=(async()=>{
      let accepted=null;
      while(dirty&&!disposed){
        dirty=false;const mine=seq,skus=[...st.skus];
        try{
          const saved=await save(skus);
          if(disposed)return null;
          if(mine!==seq){dirty=true;continue;}
          if(!Array.isArray(saved?.skus)||!sameModels(saved.skus,skus)||skus.length&&!hasConfirmedAppliances(saved))throw Error('서버에 저장한 모델·수량을 확인해 주세요');
          st.confirmed=skus.length>0;st.error=null;accepted=skus;onSaved(saved);
        }catch(error){if(disposed)return null;if(mine!==seq){dirty=true;continue;}st.confirmed=false;st.error=error.message||'선택 저장에 실패했어요';accepted=null;break;}
      }
      return accepted;
    })().finally(()=>{pending=null;st.saving=false;emit();});
    return pending;
  }
  const api={state,
    setQuantity(sku,n){
      if(disposed||st.editing&&st.saving)return false;
      const old=st.skus.filter(s=>s===sku).length;
      if(!Number.isInteger(n)||n<0||st.skus.length-old+n>12||n>old&&!selectable(productOf(sku))){st.error='실제 모델의 수량을 0~12대, 전체 12대 이내로 골라 주세요';st.confirmed=false;emit();return false;}
      if(n>old)st.skus.push(...Array(n-old).fill(sku));else{let remove=old-n;st.skus=st.skus.filter(s=>s!==sku||remove--<=0);}
      seq++;dirty=true;st.confirmed=false;st.error=null;emit();if(!st.editing)flush();return true;
    },
    replaceSku(from,to){
      if(disposed||st.editing&&st.saving||!st.skus.includes(from))return false;
      if(from===to)return true;
      if(!selectable(productOf(to))){st.error='변경할 모델의 판매 상태·치수를 확인해 주세요';emit();return false;}
      st.skus=st.skus.map(s=>s===from?to:s);seq++;dirty=true;st.confirmed=false;st.error=null;emit();if(!st.editing)flush();return true;
    },
    beginEdit(){if(disposed||st.saving)return false;baseline={...st,skus:[...st.skus]};st.editing=true;emit();return true;},
    async commit(){if(!st.editing||!st.skus.length)return null;dirty=true;const saved=await flush();if(saved&&!disposed){st.editing=false;baseline=null;emit();}return saved;},
    cancel(){if(!st.editing||st.saving)return;seq++;dirty=false;Object.assign(st,baseline,{skus:[...baseline.skus],editing:false});baseline=null;emit();},
    retry(){if(disposed||st.editing)return api.commit();dirty=true;st.error=null;return flush();},
    sync(selection){if(disposed||st.saving||st.editing||dirty||st.error)return;Object.assign(st,{skus:[...selection.skus],confirmed:!!selection.confirmed,error:null});emit();},
    dispose(){disposed=true;seq++;},
  };return api;
}
