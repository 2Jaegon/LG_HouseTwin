// 사진은 디자인 방향이다. 실제 반영·설치 판정은 서버의 생성 결과로만 표시한다.
import { styleThumbnail, styleThumbnailHtml } from './stylesthumbnail.js';
const esc = s => String(s ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const list = x => Array.isArray(x) ? x : [];
export const referenceId = ref => ref?.id || ref?.reference_id || null;
const text = x => typeof x === 'string' ? x : [x?.label || x?.title, x?.reason || x?.message || x?.why].filter(Boolean).join(': ');
const imagePath = value => typeof value === 'string' && /^\/?img\/kitchen-references\/[a-zA-Z0-9_-]+\.(?:png|jpe?g|webp)$/.test(value) ? `/${value.replace(/^\//,'')}` : null;

function designSummary(ref, aiExamples) {
  const summary = typeof ref.summary === 'string' ? ref.summary : list(ref.summary).map(text).join(' · ');
  const details = ref.details || ref.detailPreferences || {};
  const choices = [
    details.upper_niche === true ? '상부장 하단 오픈 니치' : details.upper_niche === false ? '닫힌 상부장 구성' : '',
    details.appliance_niche === true ? '가전 수납 니치' : '',
    {brick:'벽돌 패턴 벽면',vertical:'세로 패턴 벽면',solid:'단색 벽면',unknown:'벽면 패턴 확인 필요'}[details.backsplash_pattern],
    {wood:'목재 계열 바닥',tile:'타일 계열 바닥',unknown:'바닥 마감 확인 필요'}[details.floor_kind],
  ].filter(Boolean);
  const colors = list(ref.colors).map(x=>typeof x === 'string' ? x : x?.label || x?.name || '').filter(Boolean);
  const generated=aiExamples&&styleThumbnail(referenceId(ref));
  const observations = ref.photo_checked && !ref.image ? list(ref.evidence) : [];
  return `<div class="rg-summary"><b>${generated?'스타일에 반영한 디자인':'사진에서 참고할 디자인'}</b>${summary ? `<p>${esc(summary)}</p>` : ''}${colors.length ? `<p>색상: ${esc(colors.join(' · '))}</p>` : ''}${choices.length ? `<p>${esc(choices.join(' · '))}</p>` : ''}${observations.map(item=>`<p>${esc(text(item))}</p>`).join('')}${!generated&&ref.source ? `<small>사진·분석 출처: ${esc(ref.source)}${ref.photo_checked === false ? ' · 사진 확인 필요' : ''}</small>` : ''}</div>`;
}

export function referenceGalleryHtml(state, {context='plan',aiExamples=false}={}) {
  const refs = list(state.references || state.refs), selected = state.reference_id || null;
  const attr = context === 'home' ? 'data-ref' : 'data-pf-reference';
  const failed = list(state.referenceImageFailures), busy = !!state.referenceApplying;
  // 서버가 대표(featured)를 맨 앞에 두고 정렬해 보낸다. 그 순서를 그대로 쓴다.
  const options = [{id:'',title:'기본 구성 · 직접 고르기'},...refs];
  const cards = options.map(ref=>{
    const id = referenceId(ref) || '', active = (selected || '') === id, image = !failed.includes(id) && imagePath(ref.image);
    const generated=aiExamples&&styleThumbnail(id);
    const badge = ref.featured ? '<span class="rg-badge">대표</span>' : '';
    const colors = ref.photo_checked && !ref.image && !generated
      ? list(ref.colors).filter(v=>typeof v === 'string' && /^#[0-9a-f]{6}$/i.test(v)).slice(0, 4) : [];
    const swatches = colors.length ? `<span class="rg-swatches" aria-hidden="true">${colors.map(color=>`<span style="background:${color}"></span>`).join('')}</span>` : '';
    const poster = image&&!generated ? `<img data-rg-image="${esc(id)}" src="${esc(image)}" alt="" loading="lazy">` : '';
    const fallback = `<span class="rg-fallback"${poster ? ' hidden' : ''}>${id ? '사진 준비 중' : '내 조건으로 설계'}</span>`;
    const media = generated&&!failed.includes(id) ? styleThumbnailHtml(generated, `data-rg-image="${esc(id)}"`)
      : `<span class="rg-media">${badge}${swatches || poster + fallback}</span>`;
    const labels=list(ref.colors).slice(0,3).map(v=>typeof v==='string'?v:v?.label||v?.name).filter(Boolean);
    return `<button type="button" class="rg-card${active ? ' on' : ''}" data-rg-select="${esc(id)}" ${attr}="${esc(id)}" aria-pressed="${active}"${busy ? ' disabled' : ''}>${media}<b>${esc(ref.title || '주방 스타일')}</b>${labels.length?`<small class="ai-style-materials">${esc(labels.join(' · '))}</small>`:''}</button>`;
  }).join('');
  const current = refs.find(ref=>referenceId(ref) === selected);
  return `<section class="reference-gallery" aria-label="주방 사진 스타일"><h4>사진 스타일 고르기 <small>선택 사항</small></h4><p class="hint-sm">사진만으로 치수·설치 조건을 확정하지 않아요. 선택한 영역과 가전은 그대로 유지해요.</p><div class="rg-list">${cards}</div>${state.referencesLoading ? '<p class="hint-sm">사진 스타일을 읽는 중…</p>' : ''}${state.referenceError ? `<p class="pfl-err" role="alert">${esc(state.referenceError)}</p><button class="ghost small" data-rg-retry>사진 목록 다시 읽기</button>` : ''}${current ? designSummary(current,aiExamples) : ''}</section>`;
}

export function wireReferenceGallery(root, {select,imageFailed,retry}={}) {
  root.querySelectorAll('[data-rg-select]').forEach(button=>button.addEventListener('click',()=>select?.(button.dataset.rgSelect || null)));
  root.querySelector('[data-rg-retry]')?.addEventListener('click',()=>retry?.());
  root.querySelectorAll('[data-rg-image]').forEach(img=>img.addEventListener('error',()=>{
    img.hidden = true;
    const fallback = img.parentElement?.querySelector('.rg-fallback');
    if (fallback) fallback.hidden = false;
    imageFailed?.(img.dataset.rgImage);
  }));
}

export function referenceResultHtml(report, {title='사진 스타일 반영 결과'}={}) {
  if (!report || !['applied','changed','excluded','skipped','unknown','checks'].some(key=>list(report[key]).length)) return '';
  const group = (label,items) => !items.length ? '' : `<div class="rg-report-group"><b>${label}</b><ul>${items.map(x=>`<li>${esc(text(x) || '상세 확인 필요')}</li>`).join('')}</ul></div>`;
  return `<details class="pfl-assessment rg-report"><summary>${esc(title)}</summary>${group('반영한 것',list(report.applied))}${group('바꾼 것',list(report.changed))}${group('뺀 것',[...list(report.excluded),...list(report.skipped)])}${group('현장 확인',[...list(report.unknown),...list(report.checks)])}<p class="hint-sm">실제 가구 구성과 함께 확인해 주세요. 사진의 치수·전원·배관·후드 조건을 확정한 결과는 아니에요.</p></details>`;
}

export function referenceSelection(context) {
  const value = context || {}, out = {};
  for (const key of ['skus','scope','wall_id','wall_range_mm','zone_id','clear','island_functions','island_seating','island_shapes','dining_mode','dining_seats','display_tall','hood_style']) {
    if (value[key] !== undefined && value[key] !== null) out[key] = Array.isArray(value[key]) ? [...value[key]] : value[key];
  }
  return out;
}

/** 우리 집 추천 조합의 사진 스타일 선택 조건. 편집 중인 설계 흐름이 있으면 그것, 없으면 저장한 설계안 조건.
 * 3D 미리보기 중(homeReal 있음)에는 미리보기 전 장면으로 계산한다. 미리보기 장면으로 계산하면
 * 미리보기만으로 조건이 바뀐 것처럼 보여 '이 레퍼런스로 적용'이 늘 막힌다. */
export function homeReferenceContext({active=null, scene=null, homeReal=null, plannedSkus=[]}={}) {
  if (active) return active;
  return storedReferenceSelection((homeReal || scene)?.kitchen_assembly || null, {skus: plannedSkus});
}

/** 저장한 설계와 다음 사진 비교에 동일한 선택 조건을 쓴다. 실제 후보 형태는 단일 값이다. */
export function storedReferenceSelection(assembly,fallback={}) {
  if(!assembly)return referenceSelection(fallback);
  const spec=assembly.spec || {},fromSpec=referenceSelection({
    skus:spec.requested_skus,scope:spec.scope,zone_id:spec.zone_id || assembly.zone_id,
    wall_id:spec.start_wall || spec.walls?.[0]?.wall_id,wall_range_mm:spec.wall_range_mm,clear:spec.clear_objects,
    island_shapes:spec.island_shape?[spec.island_shape]:undefined,island_seating:spec.island_seating,
    dining_mode:spec.dining_mode,dining_seats:spec.dining_seats,
    display_tall:spec.composition?.display_tall,hood_style:spec.composition?.hood_style,
  });
  const result={...referenceSelection(fallback),...fromSpec,...referenceSelection(assembly.plan_options)};
  if(result.scope==='wall')delete result.zone_id;
  else if(result.scope==='kitchen'){delete result.wall_id;delete result.wall_range_mm;}
  return result;
}
