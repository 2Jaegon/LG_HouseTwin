export const guidedKitchen = fs => !!(fs.hauni && fs.areaFirst && fs.scope === 'kitchen' && fs.zone?.zone_id);

export const usesFurnitureReview = fs => guidedKitchen(fs) && !fs.no_appliances && fs.pickMode !== 'none';

export const furnitureReviewStep = fs => usesFurnitureReview(fs) && fs.furniture_review_started
  ? fs.furniture_review_step || 'furniture' : null;

// 메인 하우니의 설계 맥락은 프로젝트에 이미 저장한 영역과 선택에서 읽는다.
export function mainChatDrafts(saved, zones, shared, inventory = () => ({})) {
  const regions = saved?.v === 2 ? saved.regions || {} : saved?.zone_id ? { [saved.zone_id]: saved } : {};
  const active = zones.some(z => z.zone_id === saved?.zone_id) ? saved.zone_id : shared?.zone_id;
  return zones.filter(({ zone_id }) => zone_id === active || zone_id === shared?.zone_id || regions[zone_id])
    .sort((a, b) => Number(b.zone_id === active) - Number(a.zone_id === active)).slice(0, 30)
    .map(zone => {
      const { zone_id } = zone;
      const row = regions[zone_id] || {};
      const { placed = [], owned = [] } = inventory(zone);
      const keepExisting = row.pickMode === 'keep' || row.keepExisting === true;
      const existing = [...new Set([
        ...placed.filter(id => ['keep', 'move'].includes(row.existing?.[id]?.mode)),
        ...(keepExisting ? owned : []),
      ])].filter(id => typeof id === 'string' && id && id.length <= 80).slice(0, 50);
      const skus = (Array.isArray(row.skus) ? row.skus : []).filter(s => typeof s === 'string' && s && s.length <= 40).slice(0, 12);
      const fromShared = zone_id === shared?.zone_id && !row.no_appliances && row.pickMode !== 'keep'
        && !Object.keys(row.existing || {}).length
        && (!skus.length || JSON.stringify([...skus].sort()) === JSON.stringify([...shared.skus].sort()));
      return {
        zone_id, active: zone_id === active, skus: fromShared && !skus.length ? [...shared.skus] : skus,
        appliances_confirmed: !!(row.furniture_review_started || row.no_appliances || fromShared || (keepExisting && existing.length)),
        ...(existing.length ? { existing_ids: existing } : {}),
        ...(row.furniture_review_started ? { furniture_review_started: true } : {}),
        ...(['furniture', 'construction', 'finish'].includes(row.furniture_review_step) ? { furniture_review_step: row.furniture_review_step } : {}),
        ...(['keep', 'furniture', 'utilities'].includes(row.construction) ? { construction: row.construction } : {}),
        ...(['storage', 'flow'].includes(row.priority) ? { priority: row.priority } : {}),
        ...(Array.isArray(row.finish) && row.finish.length ? { finish: row.finish.filter(s => typeof s === 'string' && s.length <= 20).slice(0, 6) } : {}),
        ...(row.no_appliances ? { no_appliances: true } : {}),
      };
    });
}

export function safeHandoffStage(fs, requested, ready, confirmed) {
  if (!fs.zone?.zone_id) return 'area';
  if (fs.zone.purpose !== 'kitchen') return requested === 'finish' ? 'finish' : 'furniture';
  if (fs.needs_wall) return 'wall';
  if (fs.no_appliances) return 'finish';
  if (!ready || !confirmed) return 'appliances';
  const step = furnitureReviewStep(fs);
  if (!step || step === 'furniture') return 'furniture';
  if (!fs.construction) return 'construction';
  return step === 'finish' && requested === 'preview' ? 'preview' : 'finish';
}

export function preparedChoices(mode) {
  const choices = mode === 'buy'
    ? [['recommend', '우리 집에 맞는 가전 추천'], ['manual', '내가 직접 모델 고르기']]
    : [['keep', '유지할 가전이 있어요'], ['buy', '모두 새로 살게요']];
  return choices.map(([value, label]) => ({ action: 'prepare', mode: value, label }));
}

export const hasKeptAppliances = (fs, registered = []) => Object.keys(fs.existing || {}).length > 0 || registered.length > 0;

export const SURVEY_QUESTIONS = {
  people: '함께 사는 분이 몇 명이에요?',
  products: '이번에 어떤 가전을 새로 사거나 바꾸실 생각이에요?',
  budget: '새로 살 가전 전체에 얼마 정도 생각하세요?',
  cabinet: '냉장고를 넣을 기존 장의 안쪽 가로·높이·깊이를 알려 주세요.',
  cutout: '인덕션을 교체할 상판의 타공 가로·깊이를 알려 주세요.',
};

export function surveyStep(summary) {
  if (!summary?.guide_survey || summary.appliance_picker_open) return null;
  if (!summary.people_count) return 'people';
  if (!summary.needs?.wanted?.length) return 'products';
  if (!summary.guide_budget_done && !summary.needs?.budget_krw &&
      !Object.keys(summary.needs?.caps || {}).length && !Object.keys(summary.needs?.unit_caps || {}).length) return 'budget';
  if (summary.guide_fit && !summary.guide_fit_done) return summary.guide_fit;
  return null;
}

export function guidanceChoices(step) {
  if (step === 'budget') return [{label:'아직 미정',say:'예산은 아직 미정이에요'}];
  if (step === 'cabinet' || step === 'cutout') return [{label:'실측 필요',say:'실측 필요'}];
  return [];
}

export function nextRequested(needs, skus, category) {
  const counts = new Map();
  for (const sku of skus) {
    const kind = category(sku);
    counts.set(kind, (counts.get(kind) || 0) + 1);
  }
  return (needs?.wanted || []).find(kind => (counts.get(kind) || 0) < (needs.quantities?.[kind] || 1)) || null;
}

export function ownedSubmission({category, model, w, h, d, zone_id}) {
  if (!category || !zone_id) throw new Error('영역과 가전 종류를 골라 주세요');
  const code = String(model || '').trim();
  const values = [w, h, d];
  const dimensions = values.map(Number);
  const measured = values.some(v => v !== undefined && v !== null && v !== '');
  if ((!code || measured) && !dimensions.every(v => Number.isFinite(v) && v > 0 && v <= 10000)) {
    throw new Error('가로·높이·깊이 치수를 모두 mm로 입력해 주세요');
  }
  return {category, zone_id, ...(code ? {model: code} : {}), ...(measured ? {dimensions_mm: dimensions} : {})};
}
