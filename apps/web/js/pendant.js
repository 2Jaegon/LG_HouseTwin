// 조명 선택→위치·길이 미리보기→명시 적용. 설치 판단은 서버가 계산하며 화면 모델은 계획 제안이다.
import {capturePanelState,restorePanelState} from './panelstate.js';
const esc=value=>String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const LIGHT_TYPES={pendant:'펜던트',floor:'바닥 스탠드',wall:'벽등',surface:'테이블 램프',ceiling_recessed:'천장 매입등',under_cabinet:'상부장 하부등'};
// 소품 탭 분류 버튼: 전체 · 조명 종류 · 커튼 · 인테리어 소품(러그·식물 등). place '' 전체, 조명 종류면 그 조명만, 'curtain'·'items'는 조명 없이
export const DECOR_PICKS=[['','전체'],...Object.entries(LIGHT_TYPES),['curtain','커튼'],['items','인테리어 소품']];
export function libraryHtml(catalog,active=null,{chips=false,place=''}={}){
  const chipRow=chips?`<div class="decor-picks" role="group" aria-label="소품 분류">${DECOR_PICKS.map(([k,label])=>`<button type="button" class="chip${k===place?' on':''}" data-decor-pick="${k}" aria-pressed="${k===place}">${label}</button>`).join('')}</div>`:'';
  const tile=m=>`<button class="dtile${m.key===active?' on':''}" data-light-model="${esc(m.key)}"><span class="dimg"><img src="${esc(m.thumb)}" alt="" loading="lazy"></span><span>${esc(m.name)}</span></button>`;
  const types=Object.entries(LIGHT_TYPES).filter(([k])=>!place||k===place);
  const groups=place&&!LIGHT_TYPES[place]?'':`<h3>조명 · 설치 확인 전 계획 모델</h3><p class="hint-sm">사진을 참고한 시연 모델이에요. 치수·줄 조절 범위는 실제 제품 설치 기준이 아니에요.</p>${types.map(([k,label])=>`${place?'':`<h4>${label}</h4>`}<div class="dgrid">${(catalog.models || []).filter(m=>m.place===k).map(tile).join('')}</div>`).join('')}`;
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

const CSS=`.lighting-panel{display:grid;gap:10px;padding:10px 0}.lighting-panel[hidden]{display:none}.lighting-panel label{display:grid;gap:4px;font-size:13px}.lighting-panel input,.lighting-panel select{max-width:100%;min-height:34px}.lighting-controls{display:grid;grid-template-columns:1fr 1fr;gap:8px}.lighting-actions{display:flex;flex-wrap:wrap;gap:6px}.lighting-note{font-size:12px;color:#6b6060;line-height:1.5}.lighting-issue{padding:6px;background:#fff0d1;font-size:12px}.lighting-issue.no{background:#fbe3e1}.lighting-library .dgrid{max-height:none;display:grid;grid-template-columns:repeat(auto-fill,minmax(76px,1fr));gap:8px}.decor-picks{display:flex;flex-wrap:wrap;gap:6px;margin:2px 0 14px}.lighting-library h4{margin:12px 0 6px;font-size:13px;font-weight:600}`;
export function mountLighting(host,ctx){
  let catalog={models:[]},view={chips:false,place:''},ceiling=null,active=null,selected=null,fields={},draft=null,busy=false,error=null,disposed=false,generation=0,contextGeneration=0;
  const memory={};
  const request=(suffix,method,body)=>ctx.api(`/api/projects/${encodeURIComponent(ctx.pid)}${suffix}`,{method,body:body===undefined?undefined:JSON.stringify(body)});
  const lights=()=>ctx.getScene()?.ceiling_lights || [];
  const current=()=>draft?.light || lights().find(l=>l.light_id===selected);
  const model=()=>catalog.models.find(m=>m.key===active || m.key===current()?.model);
  const restore=()=>{ctx.restore?.();};
  const invalidate=()=>{++generation;draft=null;busy=false;error=null;restore();};
  const seed=light=>{fields={center_xz:light?.center_xz?[...light.center_xz]:null,row_deg:(light?.row_rad || 0)*180/Math.PI,bottom_mm:light?.bottom_mm ?? '',gap_mm:light?.gap_mm ?? 800,height_mm:light?.height_mm ?? '',
    spacing_mm:light?.spacing_mm ?? (model()?.spacing?.default_mm || ''),length_mm:light?.length_mm ?? 600,ceiling_void_mm:light?.ceiling_void_mm ?? '',wall_id:light?.wall_id || '',support_id:light?.support_id || '',table_id:light?.table_id || '',on:light?.on!==false,
    power:light?.site_checks?.power===true?'yes':light?.site_checks?.power===false?'no':'unknown',support:light?.site_checks?.support===true?'yes':light?.site_checks?.support===false?'no':'unknown'};};
  const notify=async response=>{if(response.scene_state)await ctx.onScene?.(response);};
  const preview=async()=>{
    const m=model();if(!m||!fields.center_xz){ctx.toast?.('조명을 놓을 바닥 위치 또는 실제 벽·가구 면을 먼저 골라 주세요',true);return;}
    if(busy)return;const mine=++generation;busy=true;error=null;
    const body=placementBody(m,fields,true);if(selected)delete body.model;
    render();
    try{const response=await request(selected?`/ceiling-lights/${encodeURIComponent(selected)}`:'/ceiling-lights',selected?'PATCH':'POST',body);
      if(disposed||mine!==generation)return;
      draft={body,light:response.light,check:response.check};
      if(response.check?.can_place)await notify(response);else restore();
    }catch(e){if(mine===generation){error=e.message;restore();}}
    finally{if(mine===generation){busy=false;render();}}
  };
  const apply=async()=>{
    if(!draft?.check?.can_place||busy)return;const mine=++generation,body={...draft.body,dry_run:false};busy=true;render();
    try{const response=await request(selected?`/ceiling-lights/${encodeURIComponent(selected)}`:'/ceiling-lights',selected?'PATCH':'POST',body);
      if(disposed||mine!==generation)return;
      if(response.applied){selected=response.light.light_id;active=response.light.model;draft=null;seed(response.light);await notify(response);ctx.toast?.('설치 확인이 필요한 계획 조명을 적용했어요');}
      else{draft={body:{...body,dry_run:true},light:response.light,check:response.check};restore();}
    }catch(e){if(mine===generation){error=e.message;restore();}}
    finally{if(mine===generation){busy=false;render();}}
  };
  const arm=()=>{if(busy)return;ctx.arm?.((xz,hit={})=>{
    if(disposed||busy)return;invalidate();fields.center_xz=[...xz];
    const m=model(),mounts=ceiling?.mounts || {},id=hit.type==='object'?'obj:'+hit.id:hit.id;
    const support=(mounts.supports || []).find(s=>s.id===id&&s.kind===(m.place==='under_cabinet'?'underside':'surface'));
    if(m.place==='surface'||m.place==='under_cabinet')fields.support_id=support?.id || fields.support_id;
    if(m.place==='pendant')fields.table_id=support&&(/table|island/.test(support.sku || '')||['table','island'].includes(support.category))?support.id:'';
    if(m.place==='wall'){
      const wall=(mounts.walls || []).find(w=>w.id===(hit.type==='wall'?hit.id:fields.wall_id));
      if(wall){fields.wall_id=wall.id;const dx=wall.b[0]-wall.a[0],dz=wall.b[1]-wall.a[1],len=Math.hypot(dx,dz),u=[dx/len,dz/len],s=Math.max(0,Math.min(len,(xz[0]-wall.a[0])*u[0]+(xz[1]-wall.a[1])*u[1]));fields.center_xz=wall.a.map((v,i)=>v+u[i]*s+wall.inward[i]*wall.thickness_m/2);fields.row_deg=Math.atan2(-wall.inward[0],wall.inward[1])*180/Math.PI;}
    }
    ctx.disarm?.();render();preview();
  });ctx.toast?.('놓을 위치를 누르세요. 벽등·가구 위·하부등은 실제 장착 면을 선택해 주세요');};
  const number=(key,label)=>`<label>${label}<input type="number" step="any" data-light-field="${key}" value="${esc(fields[key] ?? '')}"></label>`;
  const choose=(key,label,options)=>`<label>${label}<select data-light-field="${key}"><option value="">선택해 주세요</option>${options.map(x=>`<option value="${esc(x.id)}"${fields[key]===x.id?' selected':''}>${esc(x.label || x.id)}</option>`).join('')}</select></label>`;
  function render(){
    if(disposed)return;const panel=capturePanelState(host,memory),m=model(),L=current(),check=draft?.check;
    const supports=ceiling?.mounts?.supports || [],walls=ceiling?.mounts?.walls || [];
    // 커튼·인테리어 소품만 볼 때는 조명을 고르지 않았으면 조명 칸(천장 높이)도 숨긴다
    const offPanel=view.chips&&view.place&&!LIGHT_TYPES[view.place]&&!m;
    let controls='';
    if(m){
      if(m.place==='pendant')controls+=fields.table_id?number('gap_mm','상판 → 조명 최하단 (mm, 설계값)'):number('bottom_mm','바닥 → 조명 최하단 (mm)');
      if(m.lamps>1)controls+=number('spacing_mm','등 간격 (mm, 시연 범위)');
      if(m.place==='wall')controls+=choose('wall_id','장착할 실제 벽',walls)+number('height_mm','벽등 원점 높이 (mm)');
      if(['surface','under_cabinet'].includes(m.place))controls+=choose('support_id','실제 가구 장착 면',supports.filter(s=>s.kind===(m.place==='surface'?'surface':'underside')));
      if(m.place==='under_cabinet')controls+=number('length_mm','LED 바 길이 (mm, 시연값)');
      if(m.place==='ceiling_recessed')controls+=number('ceiling_void_mm','확인한 천장 속 매입 공간 (mm)');
      controls+=number('row_deg','회전 (°)');
    }
    host.innerHTML=`<style>${CSS}</style>${libraryHtml(catalog,active,view)}<section class="lighting-panel"${offPanel?' hidden':''} aria-label="조명 배치 편집">${m?`<h3>${esc(m.name)} · ${LIGHT_TYPES[m.place]}</h3><p class="lighting-note">설치 확인 전 계획 모델 · 제조사 치수·조절 범위·전원·고정·방열·시공 자료 확인 필요</p><button data-light-arm>${selected?'이 조명 옮기기':'위치·장착 면 선택'}</button>${selected?'<button data-light-another>같은 조명 하나 더 놓기</button>':''}${fields.center_xz?`<p class="lighting-note">선택 위치 ${fields.center_xz.map(v=>Number(v).toFixed(3)).join(', ')} m</p>`:''}<div class="lighting-controls">${controls}${['power','support'].map(k=>`<label>${k==='power'?'전원·배선':'구조 지지·고정'}<select data-light-field="${k}">${[['unknown','확인 필요'],['yes','현장 확인함'],['no','설치할 수 없음']].map(([v,l])=>`<option value="${v}"${fields[k]===v?' selected':''}>${l}</option>`).join('')}</select></label>`).join('')}</div><label><input type="checkbox" data-light-field="on"${fields.on?' checked':''}>화면 조명 켜기</label>
      ${check?`<p><b>${check.state==='blocked'?'설치불가':check.can_place?'배치 가능 · 설치 확인 필요':'배치 전 추가 확인 필요'}</b></p>${(check.issues || []).map(i=>`<p class="lighting-issue ${esc(i.level)}">${esc(i.label)}</p>`).join('')}${(check.lamps || []).length?`<p class="lighting-note">등별 줄 길이 ${(check.lamps || []).map(l=>l.cord_mm==null?'미정':Math.round(l.cord_mm)+' mm').join(' / ')}</p>`:''}`:''}
      <div class="lighting-actions"><button data-light-preview>미리보기·다시 검증</button><button data-light-apply${!check?.can_place?' disabled':''}>계획 조명 적용</button><button data-light-cancel>미리보기 취소</button>${selected?'<button data-light-delete>조명 삭제</button>':''}</div>`:''}
      ${error?`<p class="lighting-issue no">${esc(error)}</p>`:''}<details><summary>천장 높이와 출처</summary><label>천장 높이 (mm)<input data-light-ceiling type="number" step="any" value="${esc(ceiling?.base?.mm ?? '')}"></label><label>출처<select data-light-ceiling-source>${[['measured','실측'],['scan','스캔'],['reported','직접 입력']].map(([v,l])=>`<option value="${v}"${ceiling?.base?.src===v?' selected':''}>${l}</option>`).join('')}</select></label><label><input type="checkbox" data-light-ceiling-confirmed${ceiling?.base?.confirmed?' checked':''}>이 높이를 확인했어요</label><button data-light-ceiling-save>천장 정보 저장</button><p class="lighting-note">빈 높이를 저장하면 확인값을 해제해요. 스캔 출처를 실측으로 자동 변경하지 않아요.</p></details></section>`;
    // 분류 버튼은 보기만 바꾼다 (미리보기·고른 조명은 그대로)
    host.querySelectorAll('[data-decor-pick]').forEach(b=>b.addEventListener('click',()=>{view.place=b.dataset.decorPick;ctx.onPlace?.(view.place);render();}));
    host.querySelectorAll('[data-light-model]').forEach(button=>button.addEventListener('click',()=>{if(busy)return;invalidate();selected=null;active=button.dataset.lightModel;seed(null);ctx.onSelect?.(null);render();arm();}));
    host.querySelectorAll('[data-light-field]').forEach(input=>input.addEventListener('change',()=>{if(busy)return;const key=input.dataset.lightField;const next=input.type==='checkbox'?input.checked:input.value;invalidate();fields[key]=next;render();}));
    host.querySelector('[data-light-arm]')?.addEventListener('click',arm);
    // 적용한 조명을 고른 채로는 위치 선택이 그 조명을 옮긴다: 같은 모델을 새로 하나 더 놓는 길을 따로 둔다
    host.querySelector('[data-light-another]')?.addEventListener('click',()=>{if(busy)return;const key=model()?.key;invalidate();selected=null;active=key;seed(null);ctx.onSelect?.(null);render();arm();});
    host.querySelector('[data-light-preview]')?.addEventListener('click',preview);
    host.querySelector('[data-light-apply]')?.addEventListener('click',apply);
    host.querySelector('[data-light-cancel]')?.addEventListener('click',()=>{if(busy)return;invalidate();ctx.disarm?.();render();});
    host.querySelector('[data-light-delete]')?.addEventListener('click',async()=>{if(busy)return;invalidate();busy=true;const mine=++generation;try{const r=await request(`/ceiling-lights/${encodeURIComponent(selected)}`,'DELETE');if(!disposed&&mine===generation){selected=null;active=null;await notify(r);}}catch(e){if(mine===generation)error=e.message;}finally{if(mine===generation){busy=false;render();}}});
    host.querySelector('[data-light-ceiling-save]')?.addEventListener('click',async()=>{if(busy)return;const input=host.querySelector('[data-light-ceiling]'),value=input.value.trim();const body={base_mm:value===''?null:Number(value),base_source:host.querySelector('[data-light-ceiling-source]').value,base_confirmed:host.querySelector('[data-light-ceiling-confirmed]').checked};invalidate();busy=true;const mine=++generation;try{const r=await request('/ceiling','PUT',body);if(!disposed&&mine===generation){ceiling={...ceiling,...r};await notify({...r,applied:true});}}catch(e){if(mine===generation)error=e.message;}finally{if(mine===generation){busy=false;render();}}});
    if(busy)host.querySelectorAll('button:not([data-decor-pick]),input,select').forEach(el=>{el.disabled=true;});
    restorePanelState(host,panel);
  }
  const refreshContext=async()=>{const mine=++contextGeneration;try{const info=await request('/ceiling');if(disposed||mine!==contextGeneration)return;ceiling=info;render();return info;}catch(e){if(!disposed&&mine===contextGeneration){error=e.message;render();}}};
  const ready=ctx.api('/api/ceiling-lights/models').then(async data=>{if(disposed)return;catalog=data;ctx.onModels?.(data.models);render();await refreshContext();}).catch(e=>{if(!disposed){error=e.message;render();}});
  render();
  return {ready,renderLibrary:render,refreshContext,
    setView(next){if(disposed)return;Object.assign(view,next);render();},
    select(id){if(disposed||busy||draft?.light?.light_id===id)return;invalidate();selected=id;const L=lights().find(l=>l.light_id===id);active=L?.model || null;seed(L);const pl=model()?.place;if(view.chips&&view.place&&pl&&view.place!==pl){view.place=pl;ctx.onPlace?.(pl);}ctx.disarm?.();ctx.onSelect?.(id);render();},
    /** 3D에서 끌어 놓은 자리로 옮겨 미리보기 (적용은 사용자가 누른다). 바쁘면 false */
    moveTo(id,xz){if(disposed||busy)return false;if(selected!==id)this.select(id);invalidate();fields.center_xz=[...xz];render();preview();return true;},
    dispose(){if(disposed)return;disposed=true;invalidate();ctx.disarm?.();host.innerHTML='';},
  };
}
