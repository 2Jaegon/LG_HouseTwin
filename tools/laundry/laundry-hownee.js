import {esc} from './core.js';
const labels={pass:'공간 충족',conditional:'추가 작업 필요',no_fit:'현재 조건 불가',unknown:'확인 필요'};
const combination={confirmed:'조합 호환 확인',incompatible:'호환 불가',needs_confirmation:'호환 확인 필요',not_applicable:'단독·병렬 배치에는 직렬 호환 판정이 적용되지 않습니다'};
const value=v=>v==null?'확인 필요':typeof v==='object'?JSON.stringify(v):String(v);
function sourceHtml(s){
 if(!s||typeof s!=='object')return '';
 const url=s.url||s.resolved_url;let safe=false;try{const u=new URL(url);safe=u.protocol==='https:'&&(u.hostname==='www.lge.co.kr'||u.hostname.endsWith('.lge.com'));}catch{}
 const page=s.pdf_page||s.page||s.printed_page,text=(s.model||'LG 공식 근거')+(page?' · '+page+'쪽':'');return safe?`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>`:esc(text);
}
export function adviceHtml(r,question='stack'){
 const checks=r.site.checks,selected=question==='work'?checks.filter(c=>c.status==='conditional'||c.status==='no_fit'):checks.filter(c=>c.status!=='pass');
 let intro=question==='stack'?(r.mode==='one_body'?'건조부가 위에 있는 원바디 한 제품입니다. 단품 두 대의 직렬 조합으로 분리하지 않습니다.':`${combination[r.compatibility.status]||'호환 확인 필요'} · 문서상 키트 ${r.compatibility.recommended_kit||'확인 필요'}.`):question==='work'?'공사 허용만으로 통과하지 않습니다. 필요한 선행 작업과 현장 근거를 확인하세요.':'현재 배치에서 추가로 확인할 항목입니다.';
 if(question==='stack'&&r.preview_only)intro+=' 정확한 조립 치수 또는 문 기구 경로가 미확인이므로 배치는 미리보기입니다.';
 const groups=Object.entries(labels).map(([status,label])=>({status,label,rows:selected.filter(c=>c.status===status)})).filter(g=>g.rows.length);
 return `<p data-hownee-status data-status="${esc(r.site.status)}"><b>${esc(r.site.label)}</b></p><p>${esc(intro)}</p><p>블루투스: ${esc(r.compatibility.bluetooth==='unsupported'?'미지원':r.compatibility.bluetooth==='supported'?'지원 확인':r.compatibility.bluetooth==='not_applicable'?'해당 없음':'해당 기능 확인 필요')}</p>${groups.map(g=>`<details data-hownee-group="${g.status}"><summary>${g.label} ${g.rows.length}항목</summary>${g.rows.map(c=>`<article data-hownee-check="${esc(c.id)}"><p><b>${esc(c.sku||'배치 공통')}</b> · ${esc(c.reason)}</p><p>입력: ${esc(value(c.comparison?.actual))} / 공식 조건: ${esc(value(c.comparison?.required))} ${esc(c.comparison?.unit||'')} ${esc(c.comparison?.operator||'')}</p><p>실측 지점: ${esc(c.measurement?.datum||'확인 필요')} · ${esc((c.measurement?.point_ids||[]).join(', ')||'지점 미입력')}<br>입력 근거: ${esc(c.input_evidence?.source||'미입력')}</p>${c.work?.action?`<p>공사 허용: ${c.work.allowed===true?'허용':c.work.allowed===false?'허용 안 함':'미확인'} · 완료·재확인 전입니다.</p>`:''}${c.prerequisites?.length?`<p>선행 작업: ${esc(c.prerequisites.join(' / '))}</p>`:''}<p>${(c.official_sources||[]).map(sourceHtml).join(' · ')}</p></article>`).join('')}</details>`).join('')}${!groups.length?'<p>이 질문에 해당하는 추가 작업 항목이 없습니다. 다른 필수 확인 항목과 현장 설치를 별도로 확인하세요.</p>':''}<p>${esc(r.statement)}</p>`;
}
export function mountHowneeAdvice(panel,r){
 const host=panel.querySelector('[data-hownee-host]');if(!host)return;
 host.innerHTML='<details data-hownee><summary>하우니 설치 안내</summary><p>현재 배치의 설치 판정으로 안내합니다.</p><div><button class="small" data-hownee-question="stack">위아래로 둘 수 있나요?</button><button class="small" data-hownee-question="pending">무엇을 확인해야 하나요?</button><button class="small" data-hownee-question="work">추가 작업은 무엇인가요?</button></div><div data-hownee-answer aria-live="polite"></div></details>';
 host._canonicalResult=r;host.dataset.question='stack';host.querySelectorAll('[data-hownee-question]').forEach(b=>b.onclick=()=>{host.dataset.question=b.dataset.howneeQuestion;host.querySelector('[data-hownee-answer]').innerHTML=adviceHtml(host._canonicalResult,host.dataset.question);});updateHowneeAdvice(panel,r);
}
export function updateHowneeAdvice(panel,r){const host=panel.querySelector('[data-hownee-host]');if(!host)return;host._canonicalResult=r;host.querySelector('[data-hownee-answer]').innerHTML=adviceHtml(r,host.dataset.question||'stack');}
