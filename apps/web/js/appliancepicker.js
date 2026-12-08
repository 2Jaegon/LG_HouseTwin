// 맞춤가구 진입 전의 가전 선택 초안. 확정 콜백 전에는 저장하거나 실물을 배치하지 않는다.
import { APP_CATS } from './planflow.js';
import { capturePanelState, restorePanelState } from './panelstate.js';
import { rankedProducts, recommendationBadge } from './kitchenrecommendations.js';

const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const dimensions=p=>p?.product_dims_mm;
const hasDimensions=p=>['w','h','d'].every(k=>Number.isFinite(dimensions(p)?.[k])&&dimensions(p)[k]>0);
const forSale=p=>p&&!p.demo_only&&p.listed!==false&&['ACTIVE','SOLD_OUT'].includes(p.sale_status);
const installLabel={built_in:'빌트인',built_in_look:'빌트인 핏',freestanding:'독립형',free_standing:'독립형'};
const number=value=>Number.isFinite(value)?value.toLocaleString('ko-KR',{maximumFractionDigits:2}):'확인 필요';

/** getSelection은 {skus,cat} 복사본, onConfirm은 중복을 보존한 SKU 배열만 받는다. */
export function mountAppliancePicker(mount,ctx,start={}) {
  const categories=ctx.categories?.length?ctx.categories:APP_CATS;
  const st={skus:[...(start.skus||[])],cat:categories.some(([id])=>id===start.cat)?start.cat:categories[0][0],q:'',busy:false,error:null,
    recommendations:[],planning_context:null,recommendationsLoading:false,recommendationError:null};
  const memory={},quantityDrafts=new Map();let disposed=false,revision=0,listeners=[];
  const count=sku=>st.skus.filter(s=>s===sku).length;
  const catalog=()=>{const rows=ctx.products();return Array.isArray(rows)?[...new Map(rows.filter(p=>p?.sku).map(p=>[p.sku,p])).values()]:[];};
  const getSelection=()=>({skus:[...st.skus],cat:st.cat});
  const invalid=p=>{
    if(!p)return '모델 정보를 확인할 수 없어요';
    if(p.demo_only)return '가상 제품은 선택할 수 없어요';
    if(!forSale(p))return '판매 상태 확인 필요';
    if(!categories.some(([id])=>id===p.category))return '맞춤가구 대상 가전 종류 확인 필요';
    return hasDimensions(p)?null:'제품 치수 확인 필요';
  };
  const clearListeners=()=>{listeners.forEach(([el,type,fn])=>el.removeEventListener(type,fn));listeners=[];};
  const dispose=()=>{if(disposed)return;disposed=true;revision++;clearListeners();};
  const cancel=()=>{if(disposed||st.busy)return;dispose();ctx.onCancel?.();};
  const wire=(selector,type,fn)=>mount.querySelectorAll(selector).forEach(el=>{
    const handler=event=>{if(!disposed&&!st.busy)return fn(event,el);};
    el.addEventListener(type,handler);listeners.push([el,type,handler]);
  });
  const changeQuantity=(sku,next)=>{
    const old=count(sku),product=catalog().find(p=>p.sku===sku);
    if(!Number.isInteger(next)||next<0||st.skus.length-old+next>12){st.error='가전은 전체 12대까지, 모델별 수량은 0 이상의 정수로 골라 주세요';return false;}
    if(next>old&&invalid(product)){st.error=invalid(product);return false;}
    if(next>old)st.skus.push(...Array(next-old).fill(sku));
    else {let remove=old-next;for(let i=st.skus.length-1;i>=0&&remove>0;i--)if(st.skus[i]===sku){st.skus.splice(i,1);remove--;}}
    quantityDrafts.delete(sku);st.error=null;return true;
  };
  const canConfirm=()=>{
    const bySku=new Map(catalog().map(p=>[p.sku,p]));
    return !st.busy&&st.skus.length>0&&st.skus.length<=12&&!quantityDrafts.size&&!st.skus.some(s=>invalid(bySku.get(s)));
  };
  const typedQuantity=el=>{
    const raw=el.value;quantityDrafts.set(el.dataset.apQty,raw);
    changeQuantity(el.dataset.apQty,raw.trim()===''?NaN:Number(raw));
    const button=mount.querySelector('[data-ap-confirm]');if(button)button.disabled=!canConfirm();
  };
  const confirm=async()=>{
    if(!canConfirm())return;
    st.busy=true;st.error=null;render();
    try {
      const result=await ctx.onConfirm([...st.skus]);
      if(disposed)return;
      if(result!==false){dispose();return;}
      st.error='선택을 확정하지 못했어요. 다시 시도해 주세요';
    } catch(error) {if(!disposed)st.error=error?.message||'선택을 확정하지 못했어요. 다시 시도해 주세요';}
    finally {st.busy=false;if(!disposed)render();}
  };
  const recommendationHtml=()=>{
    const context=st.planning_context,h=context?.household,house=context?.house;
    const reasons=st.recommendationError?`<p class="pfl-err">${esc(st.recommendationError)}</p><button type="button" class="ghost small" data-ap-retry${st.busy?' disabled':''}>추천 다시 읽기</button>`:'';
    if(!context&&!st.recommendationsLoading&&!reasons)return '';
    return `<div class="pfl-recommendations" data-panel-section="picker-recommendations">${st.recommendationsLoading?'<p>추천 모델을 읽는 중…</p>':''}${h?`<p>${esc(h.label||'가구원 수 모름')}${h.confirmed_count===true?'':h.minimum_people>=4?' · 정확 인원수 미확인':' · 가구원 수 입력 필요'}</p>`:''}${house?`<p>집 전용면적 ${number(house.area_m2)}㎡${Number.isFinite(house.pyeong)?` · ${number(house.pyeong)}평`:''} · ${house.confirmed===true?'직접 확인한 면적':'추정 · 확인 필요'}</p>`:''}<p class="hint-sm">추천은 용량·공간 비교용이에요. 모델을 자동으로 바꾸지 않으며, 선택한 제품의 설치 조건은 배치안에서 따로 확인해요.</p>${reasons}</div>`;
  };
  function render() {
    if(disposed)return;
    const saved=capturePanelState(mount,memory),rows=catalog(),bySku=new Map(rows.map(p=>[p.sku,p]));
    const products=rankedProducts(rows.filter(p=>forSale(p)&&p.category===st.cat),st).filter(p=>`${p.name||''} ${p.sku}`.toLowerCase().includes(st.q.toLowerCase()));
    const selected=[...new Set(st.skus)],invalidSelection=st.skus.some(s=>invalid(bySku.get(s)));
    clearListeners();
    mount.innerHTML=`<section class="appliance-picker" data-ap-picker aria-label="가전 먼저 고르기">
      <header><h2>가전 먼저 고르기</h2><p>설계에 넣을 모델과 수량을 먼저 골라 주세요. 선택한 제품 크기를 유지해 맞춤가구를 설계해요.</p></header>
      ${recommendationHtml()}<div class="re-chips" role="tablist" aria-label="가전 종류">${categories.map(([id,label])=>`<button type="button" class="re-chip${st.cat===id?' on':''}" data-ap-cat="${esc(id)}" role="tab" aria-selected="${st.cat===id}"${st.busy?' disabled':''}>${esc(label)}</button>`).join('')}</div>
      <label class="pfl-site-question"><span>모델명·모델 번호 검색</span><input type="search" data-ap-q value="${esc(st.q)}"${st.busy?' disabled':''}></label>
      <ul class="pfl-list" data-panel-scroll="picker-models" aria-label="가전 모델">${products.map(p=>{
        const problem=invalid(p),rec=st.recommendations.find(r=>r.sku===p.sku),dims=dimensions(p);
        return `<li><span><b>${esc(p.name||p.sku)}</b><small>${esc(p.sku)} · ${installLabel[p.install_type]||'설치 방식 확인 필요'}${p.sale_status==='SOLD_OUT'?' · 일시품절':''}</small>${hasDimensions(p)?`<small>폭 ${number(dims.w)} × 높이 ${number(dims.h)} × 깊이 ${number(dims.d)} mm</small>`:''}${rec?`<span class="kit-tag check">${esc(recommendationBadge(st))}</span>${rec.reasons?.length?`<small>${esc(rec.reasons.map(r=>typeof r==='string'?r:r?.label||r?.reason||'').join(' · '))}</small>`:''}`:''}${problem?`<small class="pfl-err">${esc(problem)}</small>`:''}</span><button type="button" class="primary small" data-ap-add="${esc(p.sku)}"${st.busy||!!problem||st.skus.length>=12?' disabled':''}>+ 1대 넣기</button></li>`;
      }).join('')||'<li>맞는 모델이 없어요</li>'}</ul>
      <div class="pfl-picked" data-panel-section="picker-selected"><h3>선택한 가전 ${st.skus.length}대 / 최대 12대</h3>${selected.length?`<ul>${selected.map(sku=>{const p=bySku.get(sku),problem=invalid(p);return `<li><span><b>${esc(p?.name||ctx.nameOf?.(sku)||sku)}</b><small>${esc(sku)}${problem?` · ${esc(problem)}`:''}</small></span><button type="button" class="ghost small" data-ap-minus="${esc(sku)}" aria-label="${esc(sku)} 한 대 빼기"${st.busy?' disabled':''}>− 1대</button><label><span>수량</span><input type="number" min="0" max="12" step="1" data-ap-qty="${esc(sku)}" aria-label="${esc(sku)} 수량" value="${esc(quantityDrafts.get(sku)??count(sku))}"${st.busy?' disabled':''}></label><button type="button" class="ghost small" data-ap-add="${esc(sku)}" aria-label="${esc(sku)} 한 대 더하기"${st.busy||!!problem||st.skus.length>=12?' disabled':''}>+ 1대</button></li>`;}).join('')}</ul>`:'<p>모델을 1대 이상 골라 주세요.</p>'}${invalidSelection?'<p class="pfl-err">확인할 모델이 남아 있어요. 해당 모델을 변경하거나 수량을 0으로 바꿔 주세요.</p>':''}</div>
      ${st.error?`<p class="pfl-err" role="alert">${esc(st.error)}</p>`:''}<div class="re-acts"><button type="button" class="ghost" data-ap-cancel${st.busy?' disabled':''}>취소</button><button type="button" class="primary" data-ap-confirm${st.busy||!st.skus.length||st.skus.length>12||invalidSelection||quantityDrafts.size?' disabled':''}>${st.busy?'선택 확인 중…':'선택한 가전으로 맞춤가구 설계'}</button></div></section>`;
    wire('[data-ap-cat]','click',(_,el)=>{st.cat=el.dataset.apCat;render();});
    wire('[data-ap-q]','input',(_,el)=>{st.q=el.value;render();});
    wire('[data-ap-add]','click',(_,el)=>{changeQuantity(el.dataset.apAdd,count(el.dataset.apAdd)+1);render();});
    wire('[data-ap-minus]','click',(_,el)=>{changeQuantity(el.dataset.apMinus,count(el.dataset.apMinus)-1);render();});
    // input 때 유효 수량을 반영한다. 재렌더된 number input은 blur에서 change가 나지 않을 수 있다.
    wire('[data-ap-qty]','input',(_,el)=>typedQuantity(el));
    wire('[data-ap-qty]','change',(_,el)=>{typedQuantity(el);render();});
    wire('[data-ap-confirm]','click',confirm);wire('[data-ap-cancel]','click',cancel);wire('[data-ap-retry]','click',loadRecommendations);
    restorePanelState(mount,saved);
  }
  async function loadRecommendations() {
    if(disposed||!ctx.requestRecommendations)return;
    const request=++revision;st.recommendationsLoading=true;st.recommendationError=null;render();
    try {
      const result=await ctx.requestRecommendations();if(disposed||request!==revision)return;
      st.recommendations=Array.isArray(result?.recommendations)?result.recommendations.filter(r=>r?.sku):[];
      st.planning_context=result?.planning_context||null;st.recommendation_revision=result?.revision;
    } catch(error) {if(!disposed&&request===revision)st.recommendationError=error?.message||'추천 정보를 읽지 못했어요';}
    finally {if(!disposed&&request===revision){st.recommendationsLoading=false;render();}}
  }
  render();loadRecommendations();
  return {getSelection,dispose,cancel};
}
