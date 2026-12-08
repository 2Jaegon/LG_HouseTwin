// 세탁기·건조기 적층 후보. 호환·설치 판정은 서버 결과를 보존하고 적용 때 다시 검사한다.
import {capturePanelState,restorePanelState} from './panelstate.js';
import {LAUNDRY_R6_SKUS} from './rigs/laundry-r6-models.js';

const managedLaundry=new Set(LAUNDRY_R6_SKUS);
export function hasLaundryOpenDoor(placement,rig){
  return managedLaundry.has(placement?.sku)&&(rig?.open===true||[rig?.state,placement?.laundry_door_state].some(state=>Object.values(state||{}).some(angle=>typeof angle==='number'&&Number.isFinite(angle)&&angle>0)));
}
export function laundryOpenBoundsHtml(drawn){
  const size=drawn?['w','h','d'].map(axis=>Math.round(drawn[axis]*1000).toLocaleString('en-US')).join(' × ')+' mm':'모델을 불러오는 중';
  return `<p class="hint-sm" data-laundry-motion-bounds>현재 문 열림 표시 범위: ${size} · 시각화용 현재 자세의 외곽이에요. 닫힘 검사 외형과 구분하며 문 전체 회전 경로의 실제 간섭은 확인이 필요해요.</p>`;
}

const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const text=check=>typeof check==='string'?check:check?.label||check?.reason||check?.message||check?.code||'설치 조건 확인 필요';
const statusLabel=status=>({pass:'검사 항목 충족',check:'확인 필요',blocked:'설치 불가'}[status]||'확인 필요');
const checks=value=>Array.isArray(value)?value:[];
const reviews=result=>[result?.review,result?.laundry_result?.review].filter(Boolean);
const blocked=review=>review?.status==='blocked'||checks(review?.checks).some(c=>c?.status==='blocked');
const resultBlocked=result=>reviews(result).some(blocked);
const checkHtml=items=>items.length?`<ul class="pfl-checks">${items.map(c=>`<li><b>${statusLabel(c?.status)}</b> · ${esc(text(c))}</li>`).join('')}</ul>`:'';
function sourceHtml(candidate){
  const urls=[...(candidate.source_urls||[]),...checks(candidate.checks).map(c=>c?.source?.url)].filter(u=>typeof u==='string'&&/^https:\/\//.test(u));
  return urls.length?`<details class="pfl-assessment"><summary>호환·설치 자료</summary>${[...new Set(urls)].map((u,i)=>`<p><a href="${esc(u)}" target="_blank" rel="noopener noreferrer">자료 ${i+1}</a></p>`).join('')}</details>`:'';
}

/** onScene은 전체 응답을 받는다. dispose는 임시 미리보기만 복원하고 부모의 새 DOM은 지우지 않는다. */
export function mountLaundryPanel(host,ctx,placement){
  const lowerId=placement.placement_id;
  const requestApi=(suffix,options)=>ctx.api(`/api/projects/${encodeURIComponent(ctx.pid)}${suffix}`,options);
  const st={loading:false,busy:null,data:null,index:-1,target:'',error:null,result:null,preview:false,previewRequest:null,applied:false,placements:[],owned:[]};
  const memory={};let disposed=false,generation=0,listeners=[],motionListeners=[],motionSignature='';
  const name=sku=>ctx.nameOf?.(sku)||sku;
  const selected=()=>st.data?.candidates?.[st.index];
  const existing=c=>st.placements.filter(p=>p.sku===c.upper_sku&&p.placement_id&&p.placement_id!==lowerId);
  const owned=c=>st.owned.includes(c.upper_sku);
  const candidateBlocked=c=>!c||c.can_stack!==true||c.compatibility==='incompatible'||blocked(c)||c.requires_existing_upper&&!existing(c).length&&!owned(c);
  const options=c=>[
    ...existing(c).map((p,i)=>({value:`id:${p.placement_id}`,label:`기존 배치 ${i+1} · ${name(c.upper_sku)} 재사용`})),
    ...(!existing(c).length&&owned(c)?[{value:'owned',label:`보유 제품 1대 배치 · ${name(c.upper_sku)}`}]:[]),
    ...(!c.requires_existing_upper?[{value:'new',label:`새 제품 1대 추가 · ${name(c.upper_sku)}`}]:[]),
  ];
  const cleanup=()=>{listeners.forEach(([el,type,fn])=>el.removeEventListener(type,fn));listeners=[];};
  const reset=()=>{
    const restore=st.preview||st.busy==='preview';generation++;st.preview=false;st.previewRequest=null;st.busy=null;st.result=null;st.error=null;st.applied=false;
    if(restore)ctx.restore?.();
  };
  const dispose=()=>{if(disposed)return;reset();disposed=true;cleanup();clearMotion();};
  const choose=(index,invalidate=true)=>{
    const c=st.data?.candidates?.[index];if(st.busy==='apply'||candidateBlocked(c))return;
    if(invalidate)reset();st.index=index;
    const current=st.data.current_stack?.placement_id;
    st.target=existing(c).find(p=>p.placement_id===current)?`id:${current}`:existing(c)[0]?`id:${existing(c)[0].placement_id}`:'';
  };
  const request=()=>{
    const c=selected();if(st.data?.one_body||candidateBlocked(c)||!options(c).some(o=>o.value===st.target))return null;
    return {lower_id:lowerId,...(st.target.startsWith('id:')?{upper_id:st.target.slice(3)}:{upper_sku:c.upper_sku}),...(c.kit_sku?{kit_sku:c.kit_sku}:{})};
  };
  const wire=(selector,type,fn)=>host.querySelectorAll(selector).forEach(el=>{
    const listener=event=>{if(!disposed&&!st.loading&&st.busy!=='apply')return fn(event,el);};
    el.addEventListener(type,listener);listeners.push([el,type,listener]);
  });
  const fail=response=>{
    const review=reviews(response)[0],issue=checks(response?.issues)[0];
    return issue?text(issue):checks(review?.checks).map(text).join(' · ')||'적층 조건을 다시 확인해 주세요';
  };
  async function run(dryRun){
    if(disposed||st.busy||!dryRun&&!st.preview)return;
    const body=dryRun?request():st.previewRequest;if(!body)return;
    if(dryRun)reset();
    const version=++generation;st.busy=dryRun?'preview':'apply';st.error=null;render();
    try{
      const response=await requestApi('/laundry-stacks',{method:'POST',body:JSON.stringify({...body,dry_run:dryRun})});
      if(disposed||version!==generation)return;
      st.result=response;
      const accepted=response?.ok===true&&!resultBlocked(response)&&!!response.scene_state&&(dryRun?response.preview===true&&response.applied===false:response.applied===true);
      if(!accepted){if(st.preview)ctx.restore?.();st.preview=false;st.previewRequest=null;st.error=fail(response);ctx.toast?.(st.error,true);return;}
      st.preview=dryRun;st.previewRequest=dryRun?{...body}:null;st.applied=!dryRun;
      await ctx.onScene(response);
      if(!dryRun&&!disposed)ctx.toast?.('건조기를 이 배치로 쌓았어요. 남은 설치 확인 항목을 확인해 주세요');
    }catch(error){
      if(disposed||version!==generation)return;
      if(st.preview)ctx.restore?.();st.preview=false;st.previewRequest=null;st.error=error?.message||'적층 정보를 받지 못했어요';ctx.toast?.(st.error,true);
    }finally{if(!disposed&&version===generation){st.busy=null;render();}}
  }
  async function unstack(){
    if(disposed||st.busy||!st.data?.current_stack)return;
    st.busy='apply';st.error=null;render();
    try{
      const id=st.data.current_stack.placement_id;
      const preview=await requestApi(`/placements/${encodeURIComponent(id)}/laundry-unstack`,{method:'POST',body:JSON.stringify({dry_run:true})});
      if(preview?.ok!==true||resultBlocked(preview)){st.error=fail(preview);return;}
      const result=await requestApi(`/placements/${encodeURIComponent(id)}/laundry-unstack`,{method:'POST',body:JSON.stringify({dry_run:false})});
      if(result?.ok!==true||resultBlocked(result)){st.error=fail(result);return;}
      await ctx.onScene(result);
    }catch(error){st.error=error?.message||'직렬 해제 조건을 확인해 주세요';}
    finally{if(!disposed){st.busy=null;render();}}
  }
  async function load(){
    if(disposed||st.busy==='apply')return;reset();const version=++generation;st.loading=true;st.data=null;st.index=-1;st.target='';render();
    try{
      const data=await requestApi(`/placements/${encodeURIComponent(lowerId)}/laundry`);
      if(disposed||version!==generation)return;
      st.data={...data,candidates:Array.isArray(data?.candidates)?data.candidates:[]};
      st.placements=[...(ctx.placements?.()||[])];
      if(data.current_stack?.placement_id&&!st.placements.some(p=>p.placement_id===data.current_stack.placement_id))st.placements.push(data.current_stack);
      st.owned=(ctx.ownedSkus?.()||[]).map(value=>typeof value==='string'?value:value?.sku).filter(Boolean);
      const candidates=st.data.candidates;
      const index=candidates.findIndex(c=>!candidateBlocked(c)&&existing(c).length);
      choose(index>=0?index:candidates.findIndex(c=>!candidateBlocked(c)),false);
    }catch(error){if(!disposed&&version===generation)st.error=error?.message||'적층 후보를 읽지 못했어요';}
    finally{
      if(!disposed&&version===generation){st.loading=false;render();}
    }
  }
  function clearMotion(){motionListeners.forEach(([node,fn])=>node.removeEventListener('input',fn));motionListeners=[];motionSignature='';}
  function doorRows(){
    const placements=ctx.placements?.()||[placement],ids=new Set([placement.placement_id]),stack=st.data?.current_stack;
    if(stack?.stack_review?.can_stack){ids.add(stack.placement_id);if(stack.stack_on)ids.add(stack.stack_on);}
    return [...ids].flatMap(id=>{
      const member=placements.find(row=>row.placement_id===id)||placement,rig=ctx.getDoors?.(id);
      return (rig?.parts||[]).filter(part=>part.kind==='door'&&Number.isFinite(part.max)&&part.max>0)
        .map(part=>({id,sku:member.sku,part:part.id,label:part.label,max:part.max,value:rig.state?.[part.id]||0}));
    });
  }
  function refreshMotion(){
    if(disposed||!ctx.getDoors)return;
    const holder=host.querySelector('[data-laundry-motion]');if(!holder)return;
    const rows=doorRows(),signature=JSON.stringify(rows.map(row=>[row.id,row.part,row.max,row.label]));
    if(signature!==motionSignature){
      clearMotion();motionSignature=signature;
      holder.innerHTML=`<h4>문 개별 조작 · 시각화 추정</h4><p>모델별 표시 각도이며 공식 최대 각도나 실제 간섭 통과 근거가 아니에요.</p>${rows.map((row,i)=>`<label class="pfl-door-control"><span>${esc(row.sku)} · ${esc(row.label)}</span><input type="range" min="0" max="${row.max}" step="1" value="${row.value}" aria-label="${esc(row.sku)} ${esc(row.label)} 각도" data-laundry-door-input="${i}"><output>${row.value}° · 시각화 추정</output></label>`).join('')||'<p data-laundry-motion-pending>문 모델을 불러오는 중이에요. 준비되면 개별 조작이 나타나요.</p>'}`;
      for(const input of holder.querySelectorAll('[data-laundry-door-input]')){
        const row=rows[Number(input.dataset.laundryDoorInput)];if(!row)continue;
        const fn=()=>{
          const requested=Number(input.value);if(disposed||!Number.isFinite(requested))return;
          const value=Math.max(0,Math.min(row.max,requested)),applied=ctx.setDoorPart?.(row.id,row.part,value);
          if(applied==null)return;input.value=String(applied);
          const output=input.parentElement?.querySelector('output');if(output)output.textContent=`${applied}° · 시각화 추정`;
        };
        input.addEventListener('input',fn);motionListeners.push([input,fn]);
      }
    }else{
      for(const input of holder.querySelectorAll('[data-laundry-door-input]')){
        const row=rows[Number(input.dataset.laundryDoorInput)];if(!row)continue;
        if(input!==host.ownerDocument?.activeElement)input.value=String(row.value);
        const output=input.parentElement?.querySelector('output');if(output)output.textContent=`${row.value}° · 시각화 추정`;
      }
    }
  }
  function dryerHtml(data){
    if(data?.category!=='dryer')return '';
    return `<section data-laundry-dryer-choices><h4>이 건조기를 세탁기 위에 둘 수 있나요?</h4>${(data.lower_candidates||[]).map(row=>`<article><p>아래 세탁기 <b>${esc(row.lower_sku)}</b> · 필요 키트 <b>${esc(row.kit_sku||'확인 필요')}</b></p><p>${row.compatibility==='confirmed'?'공식 조합 호환 확인':row.compatibility==='incompatible'?'호환 불가':'호환 확인 필요'} · 현장 설치 확인 필요</p>${sourceHtml(row)}${(row.existing_lower_ids||[]).map(id=>`<button type="button" class="ghost small" data-lp-lower="${esc(id)}">아래 ${esc(row.lower_sku)} 선택 · 직렬 배치 검토</button>`).join('')||'<p>이 세탁기를 공간에 먼저 배치한 뒤 선택해 주세요. 제품을 자동으로 추가하거나 교체하지 않아요.</p>'}</article>`).join('')||'<p>공식 아래 세탁기와 키트를 확인해야 해요.</p>'}</section>`;
  }
  function rearHtml(rear){
    if(!rear)return '';
    const source=rear.source||{},url=source.url||rear.source_url||'',page=source.pdf_page||source.page||rear.pdf_page;
    const official=/^https:\/\/(?:www\.lge\.co\.kr|gscs-b2c\.lge\.com)(?:\/|$)/.test(url);
    return `<details class="pfl-assessment" data-laundry-rear><summary>후면 형상 · 공식 자료와 확인 범위</summary><p>모델별 공식 후면 자료에 따른 표시 형상이에요. 실제 돌출 길이·접속부 좌표·재질 정확도는 확인 필요해요.</p><p>정밀 기구 치수 검증: ${rear.mechanical_dimensions_verified===true?'확인 기록 참조':'확인 필요'} · 공식 돌출 치수: ${rear.verified_projection_mm==null?'미확인':esc(rear.verified_projection_mm)+' mm'}</p>${official?`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">LG 공식 후면 근거${page?' · '+esc(page)+'쪽':''}</a>`:'<p>모델별 공식 근거는 전달본 계약의 rear_appearance를 참조해 주세요.</p>'}</details>`;
  }
  function render(){
    if(disposed)return;const saved=capturePanelState(host,memory);cleanup();clearMotion();
    const c=selected(),oneBody=st.data?.one_body;
    const showPreviewGap=st.preview||st.applied||st.data?.current_stack?.stack_review?.can_stack===true;
    const resultReviews=reviews(st.result),review=resultReviews[0];
    host.innerHTML=`<section class="laundry-panel" data-laundry-panel aria-label="세탁기·건조기 적층"><h3>세탁기·건조기 적층</h3><div data-laundry-motion></div>
      ${rearHtml(st.data?.rear_appearance)}${dryerHtml(st.data)}${st.loading?'<p>공식 호환 조합을 확인하는 중…</p>':''}${st.error?`<p class="pfl-err" role="alert">${esc(st.error)}</p><button type="button" class="ghost small" data-lp-retry>후보 다시 확인</button>`:''}
      ${oneBody?'<p>일체형 워시타워는 한 제품이에요. 위에 건조기를 추가 적층하지 않아요.</p>':st.data?`
      <p class="hint-sm">선택한 ${st.data.category==='dryer'?'건조기':'세탁기'} ${esc(name(st.data.sku||placement.sku))}. ${st.data.category==='dryer'?'아래에 둘 세탁기를 선택하면 공식 직렬 후보를 확인할 수 있어요.':'기존 건조기를 먼저 재사용해요.'}</p>
      ${st.data.current_stack?`<p>현재 쌓은 건조기: ${esc(name(st.data.current_stack.sku))}</p><button type="button" class="ghost small" data-lp-unstack${st.busy?' disabled':''}>직렬 해제 · 바닥에 나란히 배치</button>`:''}
      ${st.data.category==='washer'?`<div class="pfl-cards">${st.data.candidates.map((item,i)=>`<article class="pfl-assessment"><button type="button" class="re-chip${i===st.index?' on':''}" data-lp-candidate="${i}" aria-pressed="${i===st.index}"${candidateBlocked(item)||st.busy==='apply'?' disabled':''}>${esc(name(item.upper_sku))}</button><p>필요 키트: ${esc(item.kit_sku||'확인 필요')} · ${item.compatibility==='confirmed'?'공식 호환 조합':item.compatibility==='incompatible'?'호환 불가':'호환 확인 필요'} · ${statusLabel(item.status)}</p>${item.requires_existing_upper?'<p class="hint-sm">기존 배치 또는 보유 제품 등록이 필요한 모델이에요. 새 구매로 추가하지 않아요.</p>':''}<p>블루투스: ${esc(({unsupported:'미지원 · 물리 호환과 별도',supported:'지원 확인',unverified:'확인 필요'})[item.bluetooth]||'확인 필요')} · 키트 조달 확인 필요</p>${checkHtml(checks(item.checks))}${sourceHtml(item)}</article>`).join('')||'<p>이 모델의 적층 후보가 없어요. 공식 호환 모델·키트를 확인해 주세요.</p>'}</div>`:''}
      ${c&&st.data.category==='washer'?`<label class="pfl-site-question"><span>사용할 건조기</span><select data-lp-target${st.busy==='apply'?' disabled':''}><option value=""${st.target===''?' selected':''}>제품 사용 방식을 선택해 주세요</option>${options(c).map(o=>`<option value="${esc(o.value)}"${o.value===st.target?' selected':''}>${esc(o.label)}</option>`).join('')}</select></label><p>${st.target==='new'?'새 제품 1대 추가':st.target==='owned'?'보유 제품 1대 배치':st.target?'기존 배치 건조기 재사용':'선택 전에는 제품을 추가하지 않아요'}</p><div class="re-acts"><button type="button" class="ghost" data-lp-preview${!request()||st.busy?' disabled':''}>${st.busy==='preview'?'미리 보는 중…':'적층 미리보기'}</button>${st.preview&&!resultBlocked(st.result)?`<button type="button" class="primary" data-lp-apply${st.busy?' disabled':''}>${st.busy==='apply'?'다시 검증하는 중…':'이 배치로 쌓기'}</button>`:''}${st.preview||st.busy==='preview'?'<button type="button" class="ghost" data-lp-cancel>미리보기 취소</button>':''}</div>`:''}
      ${showPreviewGap?'<p class="hint-sm">직렬 미리보기의 제품 사이 15 mm 간격은 공식 설치 치수가 아니에요.</p>':''}<p class="hint-sm">설치 높이·키트·전원·배기·제품 간 공간은 현장 확인이 필요해요.</p>`:''}
      ${st.result?`<div class="pfl-assessment"><b>${resultBlocked(st.result)?'설치 불가':statusLabel(review?.status)}</b>${resultReviews.map(r=>checkHtml(checks(r.checks))).join('')}${!review?'<p>설치 조건 확인 필요</p>':''}${st.applied?'<p>배치에 적용했어요. 확인 필요 항목은 그대로 남아요.</p>':''}</div>`:''}</section>`;
    wire('[data-lp-lower]','click',(_,el)=>ctx.selectLower?.(el.dataset.lpLower));
    wire('[data-lp-unstack]','click',()=>unstack());
    wire('[data-lp-candidate]','click',(_,el)=>{choose(Number(el.dataset.lpCandidate));render();});
    wire('[data-lp-target]','change',(_,el)=>{reset();st.target=el.value;render();});
    wire('[data-lp-preview]','click',()=>run(true));wire('[data-lp-apply]','click',()=>run(false));
    wire('[data-lp-cancel]','click',()=>{reset();render();});wire('[data-lp-retry]','click',load);
    restorePanelState(host,saved);refreshMotion();
  }
  load();return {dispose,refreshMotion};
}
