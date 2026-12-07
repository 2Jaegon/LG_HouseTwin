import {esc,guard} from './core.js';
const bt={unsupported:'미지원 · 직렬 호환과 별도',unverified:'확인 필요',supported:'지원 확인'};
export function stackingHtml(option,profile={},result=null){
 const heading=profile.role==='upper'?'이 건조기를 세탁기 위에 둘 수 있나요?':'이 세탁기 위에 건조기를 둘 수 있나요?';
 if(!option)return `<section class="laundry-stack-card" data-stack-card data-stack-status="choose_partner"><h4>${heading}</h4><p>짝 ${profile.role==='upper'?'세탁기':'건조기'}를 선택해 호환 여부를 확인하세요.</p><p>${esc(profile.label||'정확한 두 모델과 설치 키트의 공식 확인이 필요합니다.')}</p>${profile.documented_pairs?.length?`<p>공식 확인 짝 제품: ${profile.documented_pairs.map(p=>esc(p.partner_sku)+' · '+esc(p.required_kit||'키트 확인 필요')).join(' / ')}</p>`:''}</section>`;
 const active=option.current_group&&result?.mode==='stacked';
 return `<section class="laundry-stack-card" data-stack-card data-stack-status="${esc(option.status)}"><h4>${heading}</h4><strong class="stack-state" data-stack-verdict>${esc(option.label)}</strong><div class="stack-order" aria-label="세탁기 아래 건조기 위"><div>위 · 건조기 <b>${esc(option.upper_sku)}</b></div><small>설치 키트 · ${esc(option.required_kit||'정확한 키트 확인 필요')}</small><div>아래 · 세탁기 <b>${esc(option.lower_sku)}</b></div></div><p data-stack-kit>필요 키트: <b>${esc(option.required_kit||'확인 필요')}</b></p><p>${option.status==='confirmed'?'표시된 두 모델과 문서상 키트의 조합 기준입니다.':esc(option.reason)}</p><p data-stack-site>현재 공간: ${active?esc(result.site.label):'위아래 배치 후 별도 검사 필요'}</p><p data-stack-bluetooth>블루투스: ${esc(bt[option.bluetooth]||'확인 필요')}</p>${option.assembly_preview_only?'<p>정확한 조립 치수·설치 완료 높이 미확인 · 3D 배치는 미리보기입니다.</p>':''}<p>키트 조달·전원·배수·바닥·문 개폐·반입·작업 공간은 별도 확인합니다.</p>${option.source?.url?`<a data-stack-source href="${esc(option.source.url)}" target="_blank" rel="noopener noreferrer">LG 공식 호환 근거 · ${esc(option.source.locator||'구성품·직렬 설치')}</a>`:''}<p><small>조합 호환은 현재 구매 가능 여부나 최종 설치 승인을 뜻하지 않습니다.</small></p></section>`;
}
export function mountStackingChooser(panel,data,save){
 const profile=data.stacking||{},select=panel.querySelector('[data-partner]'),mode=panel.querySelector('[data-mode]'),apply=panel.querySelector('[data-apply-mode]'),quick=panel.querySelector('[data-stack-apply]'),holder=panel.querySelector('[data-stack-view]');
 if(!select||!holder)return;
 const option=()=>profile.options?.find(x=>x.partner_id===select.value);
 function paint(){const row=option();holder.innerHTML=stackingHtml(row,profile,data.result);quick.disabled=!row?.preview_available;quick.textContent=row?.preview_available?'건조기를 위에 배치 · 문서상 키트 선택':row?.status==='incompatible'?'위아래 배치 불가':'호환·키트 확인 후 배치';mode.querySelector('option[value=stacked]').disabled=!row?.preview_available;apply.disabled=mode.value!=='standalone'&&(!row||mode.value==='stacked'&&!row.preview_available);panel.querySelector('[data-apply-offer]').disabled=!row;}
 const body=()=>({mode:mode.value,partner_id:select.value||null,...(mode.value==='stacked'?{kit:option()?.required_kit}:{})});
 const review=()=>{panel.dataset.stackingDirty='true';paint();};
 select.onchange=review;mode.onchange=review;apply.onclick=guard(()=>save(body()));quick.onclick=guard(()=>{if(!option()?.preview_available)return;mode.value='stacked';return save(body());});paint();
}
