// 마감 조합 고르기. 견본 색은 마감 항목의 미리보기 근사색이다 (사진 픽셀 색을 원색으로 쓰지 않는다).
import { styleThumbnail, styleThumbnailHtml } from './stylesthumbnail.js';
// 관찰 상태(사진에서 확인 · 추정 · 확인 불가)와 배색 해석은 서버 데이터 그대로 보여 준다.
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const list = x => Array.isArray(x) ? x : [];

const GROUP_KO = {upper: '상부장', lower: '하부장', tall: '키큰장', island: '아일랜드', counter: '상판', island_counter: '아일랜드 상판'};
const PART_KO = {...GROUP_KO, backsplash: '작업벽', glass: '유리', handle: '손잡이', accent: '포인트', floor: '바닥', end_panel: '측판'};
const COLOR_TAG_KO = {white: '화이트', black: '다크 톤', gray: '그레이', beige: '베이지', green: '그린', blue: '네이비',
  wood_look: '우드', stone_look: '스톤', bright_mood: '밝은 분위기', warm_mood: '따뜻한 분위기'};
const STATUS_KO = {photo: '사진에서 확인', estimate: '추정', unknown: '확인 불가'};

function finishIndex(finishes) {
  const out = {};
  for (const [group, items] of Object.entries(finishes || {})) for (const f of list(items)) if (f?.id) out[f.id] = {...f, group};
  return out;
}

function swatches(pal, index, labels=false) {
  return Object.entries(GROUP_KO).map(([g, ko]) => {
    const fid = pal.groups?.[g]?.front || pal.groups?.[g]?.top, f = fid && index[fid];
    const sw=f?.hex ? `<span class="pal-sw k-${esc(f.kind)}" title="${esc(ko)} · ${esc(f.label)}" style="--sw:${esc(f.hex)}"><i></i></span>` : '';
    return sw&&labels?`<span class="dp-part">${sw}<small>${esc(ko)}</small></span>`:sw;
  }).join('');
}

function materials(pal, index) {
  const keys = [pal.groups?.lower?.front, pal.groups?.island?.front, pal.groups?.counter?.top];
  const labels = [...new Set(keys.map(k => index[k]?.label).filter(Boolean))];
  return labels.length ? `<small class="ai-style-materials">${esc(labels.join(' · '))}</small>` : '';
}

export function profilePartsHtml(profile, finishes, preserve=[], members=[]) {
  if (!profile) return "";
  const index=finishIndex(finishes), groups=profile.groups||{};
  const materialsFor=(keys,slot,keep)=>keep?"현재 마감":[...new Set(keys.map(k=>index[groups[k]?.[slot]]?.label).filter(Boolean))].join(" · ")||"현재 마감";
  const present=group=>!members.length||members.includes(group);
  const doors=materialsFor(["upper","lower","tall","island"].filter(present),"front",preserve.includes("cabinet"));
  const tops=materialsFor([["lower","counter"],["island","island_counter"]].filter(([group])=>present(group)).map(([,top])=>top),"top",preserve.includes("countertop"));
  return `<p class="hd-profile-parts"><span>장 문짝 · ${esc(doors)}</span><span>상판 · ${esc(tops)}</span></p>`;
}

function observedRows(pal) {
  return list(pal.observed).map(o => `<li><span>${esc(PART_KO[o.part] || o.part)}</span><em class="pal-st st-${esc(o.status)}">${esc(STATUS_KO[o.status] || '확인 불가')}</em></li>`).join('');
}

function principleRows(pal) {
  return list(pal.principles).map(p => `<li><em class="pal-st st-interp">해석</em> ${esc(p.text)}</li>`).join('');
}

/** palettes: GET /api/kitchen-palettes의 palettes. finishes: 마감 항목 묶음 (panel·top·handle·glass). */
export function paletteCardsHtml(palettes, currentId, finishes) {
  const index = finishIndex(finishes);
  const cards = list(palettes).map(pal => {
    const on = pal.palette_id === currentId;
    return `<div class="pal-card${on ? ' on' : ''}"><button type="button" class="pal-pick" data-pal="${esc(pal.palette_id)}" aria-pressed="${on}">${styleThumbnailHtml(styleThumbnail(pal.palette_id))}<b>${esc(pal.label)}</b>${materials(pal,index)}<span class="pal-sws">${swatches(pal, index)}</span></button>`
      + `<details class="pal-more"><summary>부위별 관찰</summary><ul class="pal-obs">${observedRows(pal)}</ul>${pal.principles?.length ? `<ul class="pal-why">${principleRows(pal)}</ul>` : ''}</details></div>`;
  }).join('');
  return `<div class="pal-list" role="group" aria-label="마감 조합">${cards}</div><p class="hint-sm">색은 미리보기 근사예요. 마감만 바뀌고 장 위치·치수·판정은 그대로예요.</p>`;
}

export function wirePalettePicker(root, {apply} = {}) {
  root.querySelectorAll('[data-pal]').forEach(b => b.addEventListener('click', () => apply?.(b.dataset.pal)));
}

/** 고객 카드에는 자체 마감 견본만 쓴다. 레퍼런스 사진·출처·관찰 원문은 렌더하지 않는다. */
export function profileCardsHtml(profiles,currentId,finishes){
  const index=finishIndex(finishes);
  const cards=list(profiles).filter(p=>p?.profile_id&&p.ready_for_preview!==false).map(p=>{
    const on=p.profile_id===currentId;
    const required=list(p.scope_constraints?.requires_any_visible_groups).map(g=>GROUP_KO[g]).filter(Boolean);
    const tags = list(p.style_tags).length
      ? [...new Set([...p.style_tags, ...list(p.tags).map(tag=>COLOR_TAG_KO[tag]).filter(Boolean)])] : [];
    const tagHtml = tags.length ? `<span class="dp-tags">${tags.map(tag=>`<span>${esc(tag)}</span>`).join('')}</span>` : '';
    return `<div class="pal-card${on?' on':''}"><button type="button" class="pal-pick" data-design-profile="${esc(p.profile_id)}" aria-pressed="${on}">${styleThumbnailHtml(styleThumbnail(p.profile_id), '', tags.length ? '3D 마감 견본' : undefined)}<b>${esc(p.label)}</b>${materials(p,index)}${tagHtml}<span class="pal-sws dp-sws">${swatches(p,index,true)}</span></button>${list(p.matched_styles).length?`<p class="hint-sm">스타일 참고: ${list(p.matched_styles).map(s=>esc(s.label||s.id)).join(" · ")}</p>`:""}${required.length?`<p class="hint-sm">${esc(required.join(' 또는 '))}이 있는 배치에서 적용할 수 있어요.</p>`:''}</div>`;
  }).join('');
  return `<div class="pal-list" role="group" aria-label="색·마감 프로필">${cards}</div>${cards?'<p class="hint-sm">색은 자체 마감 견본의 근사예요. 적용할 때 설치·통로·문 열림을 다시 확인해요.</p>':''}`;
}
