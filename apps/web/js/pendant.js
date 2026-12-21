// 조명 타일→마우스를 따라오는 미리보기→누른 자리에 놓기. 놓은 뒤 값을 바꾸면 미리보기→적용. 설치 판단은 서버가 계산하며 화면 모델은 계획 제안이다.
import {capturePanelState,restorePanelState} from './panelstate.js';
const esc=value=>String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const LIGHT_TYPES={pendant:'펜던트',floor:'바닥 스탠드',wall:'벽등',surface:'테이블 램프',ceiling_recessed:'천장 매입등',under_cabinet:'상부장 하부등'};
// 설명은 툴팁으로만 (사이드바에 긴 글을 두지 않는다)
const NOTE_LIB='사진을 참고한 시연 모델이에요. 설치 확인 전 계획 모델이라 치수·줄 조절 범위는 실제 제품 설치 기준이 아니에요';
const NOTE_PANEL='설치 확인 전 계획 모델 · 제조사 치수·조절 범위·전원·고정·방열·시공 자료 확인 필요';
/** 들고 있을 때 아래 안내 (설치 방식별로 누를 곳) */
export const HOLD_HINT={pendant:'천장에 달 곳을 누르세요',ceiling_recessed:'천장에 달 곳을 누르세요',floor:'바닥에 놓을 곳을 누르세요',wall:'달 벽 가까이를 누르세요',surface:'올려 둘 가구 윗면을 누르세요',under_cabinet:'달 상부장 아래를 누르세요'};
const WALL_LIGHT_MM=1600; // 벽등 처음 높이 (계획 시작값, 놓은 뒤 판에서 바꾼다)
const WALL_REACH_M=1.2; // 벽등: 누른 자리에서 이만큼 안의 가장 가까운 벽에 붙인다
const inside=(s,xz)=>{if(!s.c)return false;const c=Math.cos(s.yaw || 0),n=Math.sin(s.yaw || 0),dx=xz[0]-s.c[0],dz=xz[1]-s.c[1];return Math.abs(dx*c+dz*n)<=s.w/2&&Math.abs(-dx*n+dz*c)<=s.d/2;};
const reasonOf=check=>(check?.issues || []).find(i=>i.level==='no')?.label || '여기에는 놓을 수 없어요';
// 소품 탭 분류 버튼: 전체 · 조명 종류 · 커튼 · 인테리어 소품(러그·식물 등). place '' 전체, 조명 종류면 그 조명만, 'curtain'·'items'는 조명 없이
export const DECOR_PICKS=[['','전체'],...Object.entries(LIGHT_TYPES),['curtain','커튼'],['items','인테리어 소품']];
export function libraryHtml(catalog,active=null,{chips=false,place=''}={}){
  const chipRow=chips?`<div class="decor-picks" role="group" aria-label="소품 분류">${DECOR_PICKS.map(([k,label])=>`<button type="button" class="chip${k===place?' on':''}" data-decor-pick="${k}" aria-pressed="${k===place}">${label}</button>`).join('')}</div>`:'';
  const tile=m=>`<button class="dtile${m.key===active?' on':''}" data-light-model="${esc(m.key)}"><span class="dimg"><img src="${esc(m.thumb)}" alt="" loading="lazy"></span><span>${esc(m.name)}</span></button>`;
  const types=Object.entries(LIGHT_TYPES).filter(([k])=>!place||k===place);
  const groups=place&&!LIGHT_TYPES[place]?'':`<h3 title="${NOTE_LIB}">조명 <small class="lighting-tag">시연 모델</small></h3>${types.map(([k,label])=>`${place?'':`<h4>${label}</h4>`}<div class="dgrid">${(catalog.models || []).filter(m=>m.place===k).map(tile).join('')}</div>`).join('')}`;
  return `<section class="lighting-library">${chipRow}${groups}</section>`;
}

export function placementBody(model,fields,dryRun=true){
  const body={model:model.key,dry_run:dryRun};
  for(const key of ['table_id','support_id','wall_id'])if(fields[key])body[key]=fields[key];
  if(fields.center_xz)body.center_xz=fields.center_xz.map(Number);
  for(const key of ['bottom_mm','gap_mm','height_mm','length_mm','spacing_mm','ceiling_void_mm'])if(fields[key]!==''&&fields[key]!=null)body[key]=Number(fields[key]);
  if(fields.row_deg!==''&&fields.row_deg!=null)body.row_rad=Number(fields.row_deg)*Math.PI/180;
  const site={};for(const key of ['power','support'])if(fields[key]==='yes'||fields[key]==='no')site[key]=fields[key]==='yes';
  if(Object.keys(site).length)body.site_checks=site;
  if(fields.on!==undefined)body.on=fields.on;
  return body;
}

const CSS=`.lighting-panel{display:grid;gap:10px;padding:10px 0}.lighting-panel[hidden]{display:none}.lighting-panel label{display:grid;gap:4px;font-size:13px}.lighting-panel input,.lighting-panel select{max-width:100%;min-height:34px}.lighting-controls{display:grid;grid-template-columns:1fr 1fr;gap:8px}.lighting-actions{display:flex;flex-wrap:wrap;gap:6px}.lighting-note{font-size:12px;color:#6b6060;line-height:1.5}.lighting-issue{padding:6px;background:#fff0d1;font-size:12px}.lighting-issue.no{background:#fbe3e1}.lighting-library .dgrid{max-height:none;display:grid;grid-template-columns:repeat(auto-fill,minmax(76px,1fr));gap:8px}.decor-picks{display:flex;flex-wrap:wrap;gap:6px;margin:2px 0 14px}.lighting-library h4{margin:12px 0 6px;font-size:13px;font-weight:600}.lighting-panel .lighting-check,.lighting-ceiling .lighting-check{display:flex;align-items:center;gap:6px}.lighting-check input{min-height:0;width:auto;margin:0}.lighting-ceiling{display:grid;gap:8px;padding:10px 0}.lighting-ceiling label{display:grid;gap:4px;font-size:13px}.lighting-tag{font-size:11px;font-weight:500;color:#6b6060;margin-left:4px}.lighting-panel h3{margin:0;font-size:14px}`;
export function mountLighting(host,ctx){
  let catalog={models:[]},view={chips:false,place:''},ceiling=null,active=null,selected=null,fields={},draft=null,busy=false,error=null,disposed=false,generation=0,contextGeneration=0,holding=null;
  const memory={};
  const request=(suffix,method,body)=>ctx.api(`/api/projects/${encodeURIComponent(ctx.pid)}${suffix}`,{method,body:body===undefined?undefined:JSON.stringify(body)});
  const lights=()=>ctx.getScene()?.ceiling_lights || [];
  const current=()=>draft?.light || lights().find(l=>l.light_id===selected);
  const model=()=>catalog.models.find(m=>m.key===active || m.key===current()?.model);
  const restore=()=>{ctx.restore?.();};
  const invalidate=()=>{++generation;draft=null;busy=false;error=null;restore();};
  const seed=light=>{fields={center_xz:light?.center_xz?[...light.center_xz]:null,row_deg:(light?.row_rad || 0)*180/Math.PI,bottom_mm:light?.bottom_mm ?? '',gap_mm:light?.gap_mm ?? 800,height_mm:light?.height_mm ?? (model()?.place==='wall'?WALL_LIGHT_MM:''),
    spacing_mm:light?.spacing_mm ?? (model()?.spacing?.default_mm || ''),length_mm:light?.length_mm ?? 600,ceiling_void_mm:light?.ceiling_void_mm ?? '',wall_id:light?.wall_id || '',support_id:light?.support_id || '',table_id:light?.table_id || '',on:light?.on!==false,
    power:light?.site_checks?.power===true?'yes':light?.site_checks?.power===false?'no':'unknown',support:light?.site_checks?.support===true?'yes':light?.site_checks?.support===false?'no':'unknown'};};
  const notify=async response=>{if(response.scene_state)await ctx.onScene?.(response);};
  const route=()=>selected?[`/ceiling-lights/${encodeURIComponent(selected)}`,'PATCH']:['/ceiling-lights','POST'];
  const bodyOf=(f,dryRun)=>{const body=placementBody(model(),f,dryRun);if(selected)delete body.model;return body;};
  // 누른(가리킨) 자리를 설치 방식에 맞춰 읽는다: 벽등은 가까운 벽, 램프·하부등은 아래 가구, 펜던트는 식탁 위면 식탁에
  const aim=(xz,hit={})=>{
    const m=model(),mounts=ceiling?.mounts || {},f={...fields,center_xz:[...xz]},hid=hit.type==='object'?'obj:'+hit.id:hit.id;
    const sups=(mounts.supports || []).filter(s=>s.kind===(m.place==='under_cabinet'?'underside':'surface'));
    const support=sups.find(s=>s.id===hid) || sups.find(s=>inside(s,xz));
    if(m.place==='surface'||m.place==='under_cabinet')f.support_id=support?.id || '';
    if(m.place==='pendant')f.table_id=support&&(/table|island/.test(support.sku || '')||['table','island'].includes(support.category))?support.id:'';
    if(m.place==='wall'){
      let best=null;
      for(const w of mounts.walls || []){const dx=w.b[0]-w.a[0],dz=w.b[1]-w.a[1],len=Math.hypot(dx,dz);if(!len)continue;const u=[dx/len,dz/len],s=Math.max(0,Math.min(len,(xz[0]-w.a[0])*u[0]+(xz[1]-w.a[1])*u[1])),q=w.a.map((v,i)=>v+u[i]*s),d=Math.hypot(xz[0]-q[0],xz[1]-q[1]);if(!best||d<best.d)best={w,q,d};}
      if(best&&(best.d<=WALL_REACH_M||best.w.id===hid)){const w=best.w;f.wall_id=w.id;f.center_xz=best.q.map((v,i)=>v+w.inward[i]*w.thickness_m/2);f.row_deg=Math.atan2(-w.inward[0],w.inward[1])*180/Math.PI;}
      else f.wall_id='';
    }
    return f;
  };
  // 놓거나 고른 조명의 편집 칸이 보이게 (목록이 길어 화면 밖에 있을 수 있다)
  const reveal=()=>host.querySelector?.('.lighting-panel')?.scrollIntoView?.({block:'nearest'});
  const endHold=()=>{if(!holding)return;clearTimeout(holding.timer);holding=null;ctx.disarm?.();};
  const cancelHold=()=>{if(!holding)return;endHold();ctx.ghost?.(null);render();};
  // 들고 있는 조명: 가리킨 자리로 바로 옮겨 보이고, 잠깐 멈추면 서버가 높이·벽·가구에 맞춘 모양으로 다시 그린다 (저장 안 함)
  const ghostId=()=>selected || 'ghost';
  const hover=(xz,hit)=>{
    const h=holding;if(!h||disposed||busy)return;const f=aim(xz,hit);ctx.ghostMove?.(ghostId(),f.center_xz);
    clearTimeout(h.timer);h.timer=setTimeout(async()=>{
      const mine=++h.seq,[path,method]=route();
      try{const r=await request(path,method,bodyOf(f,true));if(holding!==h||mine!==h.seq||disposed||busy)return;
        if(r.check?.can_place){ctx.ghost?.({...r.light,light_id:ghostId()});ctx.hint?.(h.hint);}else ctx.hint?.(`${reasonOf(r.check)} · ${h.hint}`);
      }catch{}
    },120);
  };
  // 누른 자리에 바로 놓는다(옮긴다). 못 놓으면 까닭을 알리고, 들고 있던 조명은 그대로 들고 있다
  const commit=async f=>{
    if(busy||!model())return false;const mine=++generation,[path,method]=route();let placed=false;busy=true;error=null;draft=null;render();
    try{const r=await request(path,method,bodyOf(f,false));
      if(disposed||mine!==generation)return false;
      if(r.applied){endHold();placed=true;selected=r.light.light_id;active=r.light.model;seed(r.light);await notify(r);ctx.toast?.(method==='POST'?'조명을 놓았어요':'조명을 옮겼어요');return true;}
      ctx.toast?.(reasonOf(r.check),true);return false;
    }catch(e){if(mine===generation)ctx.toast?.(e.message,true);return false;}
    finally{if(mine===generation){busy=false;render();if(placed)reveal();}}
  };
  const hold=()=>{
    const m=model();if(busy||!m)return;if(holding)endHold();
    const hint=`${HOLD_HINT[m.place] || '놓을 곳을 누르세요'} · Esc 취소`;holding={seq:0,timer:0,hint};
    // 가리키는 높이: 천장 조명은 천장, 벽등은 벽등 높이, 램프·하부등은 가구 높이쯤 (화면에서 마우스 바로 아래에 오게)
    const plane_m={pendant:(ceiling?.base?.mm || 2400)/1000,ceiling_recessed:(ceiling?.base?.mm || 2400)/1000,wall:(Number(fields.height_mm) || WALL_LIGHT_MM)/1000,surface:.75,under_cabinet:1.4}[m.place] ?? 0;
    ctx.arm?.((xz,hit={})=>{if(disposed||!holding)return;return commit(aim(xz,hit));},{hover,hint,plane_m});
  };
  // 놓은 조명의 값(높이·회전·확인 항목)을 바꾸면 바로 미리보고, 적용을 누르면 저장한다
  const preview=async()=>{
    const m=model();if(!m||!fields.center_xz||busy)return;const mine=++generation,[path,method]=route();busy=true;error=null;
    const body=bodyOf(fields,true);render();
    try{const response=await request(path,method,body);
      if(disposed||mine!==generation)return;
      draft={body,light:response.light,check:response.check};
      if(response.check?.can_place)await notify(response);else restore();
    }catch(e){if(mine===generation){error=e.message;restore();}}
    finally{if(mine===generation){busy=false;render();}}
  };
  const apply=async()=>{
    if(!draft?.check?.can_place||busy)return;const mine=++generation,body={...draft.body,dry_run:false},[path,method]=route();busy=true;render();
    try{const response=await request(path,method,body);
      if(disposed||mine!==generation)return;
      if(response.applied){selected=response.light.light_id;active=response.light.model;draft=null;seed(response.light);await notify(response);ctx.toast?.('바꾼 값을 적용했어요');}
      else{draft={body:{...body,dry_run:true},light:response.light,check:response.check};restore();}
    }catch(e){if(mine===generation){error=e.message;restore();}}
    finally{if(mine===generation){busy=false;render();}}
  };
  const startNew=key=>{if(busy)return;invalidate();endHold();selected=null;active=key;seed(null);ctx.onSelect?.(null);render();hold();};
  const number=(key,label)=>`<label>${label}<input type="number" step="any" data-light-field="${key}" value="${esc(fields[key] ?? '')}"></label>`;
  const choose=(key,label,options)=>`<label>${label}<select data-light-field="${key}"><option value="">선택해 주세요</option>${options.map(x=>`<option value="${esc(x.id)}"${fields[key]===x.id?' selected':''}>${esc(x.label || x.id)}</option>`).join('')}</select></label>`;
  const verdict=check=>{
    if(!check)return '';const all=(check.issues || []).map(i=>i.label).join('\n'),no=(check.issues || []).filter(i=>i.level==='no');
    return `<p title="${esc(all)}"><b>${check.state==='blocked'?'설치불가':check.can_place?'놓을 수 있어요 · 설치 확인 필요':'추가 확인 필요'}</b></p>${no.map(i=>`<p class="lighting-issue no">${esc(i.label)}</p>`).join('')}`;
  };
  function render(){
    if(disposed)return;const panel=capturePanelState(host,memory),m=selected?model():null,L=current(),check=draft?.check || (L?.issues?{state:L.state,can_place:L.state!=='blocked',issues:L.issues}:null);
    const supports=ceiling?.mounts?.supports || [],walls=ceiling?.mounts?.walls || [];
    // 커튼·인테리어 소품만 볼 때는 천장 높이 칸도 숨긴다
    const offLights=view.chips&&view.place&&!LIGHT_TYPES[view.place];
    let controls='';
    if(m){
      if(m.place==='pendant')controls+=fields.table_id?number('gap_mm','상판 → 조명 최하단 (mm)'):number('bottom_mm','바닥 → 조명 최하단 (mm)');
      if(m.lamps>1)controls+=number('spacing_mm','등 간격 (mm)');
      if(m.place==='wall')controls+=choose('wall_id','장착할 벽',walls)+number('height_mm','벽등 높이 (mm)');
      if(['surface','under_cabinet'].includes(m.place))controls+=choose('support_id','장착할 가구 면',supports.filter(s=>s.kind===(m.place==='surface'?'surface':'underside')));
      if(m.place==='under_cabinet')controls+=number('length_mm','LED 바 길이 (mm)');
      if(m.place==='ceiling_recessed')controls+=number('ceiling_void_mm','천장 속 매입 공간 (mm)');
      controls+=number('row_deg','회전 (°)');
    }
    // 놓은 조명을 고르면 편집 칸이 목록 위에 온다 (목록 맨 아래에 숨지 않게)
    const edit=m?`<section class="lighting-panel" aria-label="조명 배치 편집"><h3 title="${NOTE_PANEL}">${esc(m.name)} · ${LIGHT_TYPES[m.place]}</h3>
      <div class="lighting-actions"><button data-light-arm title="누르면 조명이 마우스를 따라와요. 옮길 곳을 누르세요">옮기기</button><button data-light-another title="같은 조명을 하나 더 들어요">하나 더 놓기</button><button data-light-delete>삭제</button></div>
      <div class="lighting-controls">${controls}${['power','support'].map(k=>`<label>${k==='power'?'전원·배선':'구조 지지·고정'}<select data-light-field="${k}">${[['unknown','확인 필요'],['yes','현장 확인함'],['no','설치할 수 없음']].map(([v,l])=>`<option value="${v}"${fields[k]===v?' selected':''}>${l}</option>`).join('')}</select></label>`).join('')}</div><label class="lighting-check"><input type="checkbox" data-light-field="on"${fields.on?' checked':''}>화면 조명 켜기</label>
      ${verdict(check)}${draft?`<div class="lighting-actions"><button class="primary" data-light-apply${!draft.check?.can_place?' disabled':''}>바꾼 값 적용</button><button data-light-cancel>되돌리기</button></div>`:''}</section>`:'';
    const ceilingBox=offLights?'':`<details class="lighting-ceiling"><summary>천장 높이</summary><label>천장 높이 (mm)<input data-light-ceiling type="number" step="any" value="${esc(ceiling?.base?.mm ?? '')}"></label><label>출처<select data-light-ceiling-source>${[['measured','실측'],['scan','스캔'],['reported','직접 입력']].map(([v,l])=>`<option value="${v}"${ceiling?.base?.src===v?' selected':''}>${l}</option>`).join('')}</select></label><label class="lighting-check"><input type="checkbox" data-light-ceiling-confirmed${ceiling?.base?.confirmed?' checked':''}>이 높이를 확인했어요</label><button data-light-ceiling-save title="빈 높이를 저장하면 확인값을 해제해요. 스캔 출처를 실측으로 자동 변경하지 않아요">천장 정보 저장</button></details>`;
    host.innerHTML=`<style>${CSS}</style>${edit}${libraryHtml(catalog,holding||selected?active:null,view)}${error?`<p class="lighting-issue no">${esc(error)}</p>`:''}${ceilingBox}`;
    // 분류 버튼은 보기만 바꾼다 (고른 조명은 그대로)
    host.querySelectorAll('[data-decor-pick]').forEach(b=>b.addEventListener('click',()=>{view.place=b.dataset.decorPick;ctx.onPlace?.(view.place);render();}));
    // 같은 타일을 다시 누르면 내려놓는다
    host.querySelectorAll('[data-light-model]').forEach(button=>button.addEventListener('click',()=>{if(busy)return;if(holding&&!selected&&active===button.dataset.lightModel){cancelHold();return;}startNew(button.dataset.lightModel);}));
    host.querySelectorAll('[data-light-field]').forEach(input=>input.addEventListener('change',()=>{if(busy)return;const key=input.dataset.lightField;const next=input.type==='checkbox'?input.checked:input.value;invalidate();fields[key]=next;render();preview();}));
    host.querySelector('[data-light-arm]')?.addEventListener('click',()=>{if(busy)return;invalidate();render();hold();});
    // 놓은 조명을 고른 채로는 옮기기가 그 조명을 옮긴다: 같은 모델을 새로 하나 더 놓는 길을 따로 둔다
    host.querySelector('[data-light-another]')?.addEventListener('click',()=>startNew(model()?.key));
    host.querySelector('[data-light-apply]')?.addEventListener('click',apply);
    host.querySelector('[data-light-cancel]')?.addEventListener('click',()=>{if(busy)return;invalidate();seed(current());render();});
    host.querySelector('[data-light-delete]')?.addEventListener('click',async()=>{if(busy)return;invalidate();endHold();busy=true;const mine=++generation;try{const r=await request(`/ceiling-lights/${encodeURIComponent(selected)}`,'DELETE');if(!disposed&&mine===generation){selected=null;active=null;await notify(r);}}catch(e){if(mine===generation)error=e.message;}finally{if(mine===generation){busy=false;render();}}});
    host.querySelector('[data-light-ceiling-save]')?.addEventListener('click',async()=>{if(busy)return;const input=host.querySelector('[data-light-ceiling]'),value=input.value.trim();const body={base_mm:value===''?null:Number(value),base_source:host.querySelector('[data-light-ceiling-source]').value,base_confirmed:host.querySelector('[data-light-ceiling-confirmed]').checked};invalidate();busy=true;const mine=++generation;try{const r=await request('/ceiling','PUT',body);if(!disposed&&mine===generation){ceiling={...ceiling,...r};await notify({...r,applied:true});}}catch(e){if(mine===generation)error=e.message;}finally{if(mine===generation){busy=false;render();}}});
    if(busy)host.querySelectorAll('button:not([data-decor-pick]),input,select').forEach(el=>{el.disabled=true;});
    restorePanelState(host,panel);
  }
  const refreshContext=async()=>{const mine=++contextGeneration;try{const info=await request('/ceiling');if(disposed||mine!==contextGeneration)return;ceiling=info;render();return info;}catch(e){if(!disposed&&mine===contextGeneration){error=e.message;render();}}};
  const ready=ctx.api('/api/ceiling-lights/models').then(async data=>{if(disposed)return;catalog=data;ctx.onModels?.(data.models);render();await refreshContext();}).catch(e=>{if(!disposed){error=e.message;render();}});
  render();
  return {ready,renderLibrary:render,refreshContext,cancelHold,
    setView(next){if(disposed)return;Object.assign(view,next);render();},
    select(id){if(disposed||busy||(draft?.light?.light_id===id&&id))return;endHold();invalidate();selected=id;const L=lights().find(l=>l.light_id===id);active=L?.model || null;seed(L);const pl=model()?.place;if(view.chips&&view.place&&pl&&view.place!==pl){view.place=pl;ctx.onPlace?.(pl);}ctx.onSelect?.(id);render();if(id)reveal();},
    /** 3D에서 끌어 놓은 자리에 바로 옮겨 저장한다. 못 놓으면 제자리로. 바쁘면 false */
    moveTo(id,xz){if(disposed||busy)return false;if(selected!==id)this.select(id);invalidate();commit({...fields,center_xz:[...xz]}).then(ok=>{if(!ok)restore();});return true;},
    dispose(){if(disposed)return;endHold();disposed=true;invalidate();host.innerHTML='';},
  };
}
