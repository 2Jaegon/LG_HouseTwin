// API questions and receipts are shared by the editor and chat.
const esc = value => String(value).replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
})[c]);

export const needsKitchenCheck = fs => !!(fs.hauni && fs.areaFirst && fs.scope === 'kitchen' &&
  fs.zone?.zone_id && fs.pickMode !== 'none');

export function kitchenCheckRequest(fs, newSkus = fs.skus, placed = []) {
  if (!needsKitchenCheck(fs)) return null;
  const existing = { ...fs.existing };
  if (!fs.no_appliances && !fs.photoDesign && ['manual', 'recommend'].includes(fs.pickMode)) {
    for (const {id, sku, canAutoMove} of placed) {
      if (!Object.hasOwn(existing, id)) existing[id] = { sku, mode: canAutoMove ? 'move' : 'keep' };
    }
  }
  for (const id of fs.photoDesign?.keepIds || []) {
    if (existing[id]) existing[id] = { ...existing[id], mode: 'keep' };
  }
  return { new_skus: [...newSkus], existing, answers: fs.kitchenCheckAnswers || {} };
}

function selection(fs) {
  return JSON.stringify([fs.scope, fs.zone?.zone_id, fs.pickMode === 'none', fs.skus, fs.existing]);
}

export function syncKitchenCheck(fs) {
  const old = fs.kitchenCheckSelection;
  const now = selection(fs);
  // The server checks each receipt against live evidence. Changing one role
  // should not erase the user's answer for the other role.
  if (old && old !== now) fs.kitchenCheckPrompt = null;
  fs.kitchenCheckSelection = now;
}

export function kitchenQuestions(fs) {
  if (!needsKitchenCheck(fs)) return [];
  return (fs.kitchenCheckPrompt || []).filter(item => fs.kitchenCheckAnswers?.[item.key]?.basis !== item.basis);
}

export function acceptKitchenAnswer(fs, key, action) {
  const item = kitchenQuestions(fs).find(i => i.key === key && i.actions.some(a => a.key === action));
  if (!item || action === 'recommend') return false;
  fs.kitchenCheckAnswers = { ...fs.kitchenCheckAnswers, [key]: { answer: action, basis: item.basis } };
  return true;
}

export function kitchenCheckHtml(items) {
  if (!items.length) return '';
  return `<div class="hd-kitchen-check" aria-label="배치안 만들기 전 가전 확인">${items.map(item => `<div>
    <p>${esc(item.question)}</p>
    <div class="chips">${item.actions.map(a => `<button type="button" class="ghost small" data-kcheck="${esc(item.key)}" data-kanswer="${esc(a.key)}">${esc(a.label)}</button>`).join('')}</div>
  </div>`).join('')}</div>`;
}

export function wireKitchenCheck(root, choose) {
  root.querySelectorAll('[data-kcheck]').forEach(b => {
    b.onclick = () => choose(b.dataset.kcheck, b.dataset.kanswer);
  });
}
