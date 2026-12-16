// 설치 답변의 select·실측·확인을 같은 저장 API로 보낸다. 계산/공식 미확인은 입력으로 승인하지 않는다.
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const selected = (actual, expected) => actual === expected ? ' selected' : '';
const confirmation = (value, label) => `<select name="confirmed" aria-label="${esc(label)} 현장 확인"><option value="">확인 답변</option><option value="true"${selected(value,true)}>예</option><option value="false"${selected(value,false)}>아니요</option></select>`;

export function readInstallAnswer(form, kind = 'legacy') {
  const value = form.get('value'), confirmed = form.get('confirmed');
  let parsed = value == null || value === '' ? null : value;
  if (parsed != null && (kind === 'number' || kind === 'legacy')) {
    parsed = Number(parsed);
    if (!Number.isFinite(parsed)) throw Error('유한한 측정값을 입력해 주세요');
  }
  return {value: kind === 'confirmed' ? null : parsed,
    confirmed: confirmed === 'true' ? true : confirmed === 'false' ? false : null};
}

export function renderInstallAnswers(item) {
  const site = item.site?.supported ? item.site : null, questions = site?.questions || [];
  const own = new Set((site?.checks || []).map(c=>c.type));
  // 지원 범위 밖의 기존 항목은 기존 숫자+확인+사진 양식을 유지한다.
  const publicMethods = new Set(['site_question','customer_measurement','technician','measurement','scan_or_measure']);
  const candidates = [...(item.feasibility?.checks || []), ...(item.feasibility?.open || [])];
  // 이미 불가/충족된 입력도 수정할 수 있다. 충돌 이유·공식 검토·계산값은 질문 정의가 아니다.
  const legacy = [...new Map(candidates.filter(c=>!own.has(c.type) && !String(c.type).startsWith('appliance_site_')
    && publicMethods.has(c.method) && c.input_type !== null && c.input !== 'existing_pose_check').map(c=>[c.type,c])).values()];
  const saved = item.answers || {};
  const title = (q) => `<b>${esc(q.label || q.note || q.type)}</b>${q.required == null ? '' : ` · 기준 ${esc(Array.isArray(q.required)?q.required.join(' ~ '):q.required)} ${esc(q.unit || '')}`}${/^https:\/\//.test(q.source_url || '')?` <a href="${esc(q.source_url)}" target="_blank" rel="noopener">LG 근거</a>`:''}`;
  const form = (q) => {
    const answer = saved[q.type] || {}, kind = q.input_type || 'legacy', label = q.label || q.note || q.type;
    if (q.input_type === null || q.method === 'official_review' || q.method === 'derived_geometry') return `<li>${title(q)}</li>`;
    let input;
    if (kind === 'select') input = `<select name="value" aria-label="${esc(label)}"><option value="">선택해 주세요</option>${(q.options||[]).map(o=>`<option value="${esc(o.value)}"${selected(answer.value,o.value)}>${esc(o.label)}</option>`).join('')}</select>`;
    else if (kind === 'confirmed') input = confirmation(answer.confirmed, label);
    else if (kind === 'text') input = `<input type="text" name="value" maxlength="120" value="${esc(answer.value)}" aria-label="${esc(label)}" placeholder="키트 모델명">`;
    else input = `<input type="number" name="value" step="any" value="${esc(answer.value)}" aria-label="${esc(label)} 측정값" placeholder="측정값">${kind==='legacy'?confirmation(answer.confirmed,label):''}`;
    return `<li>${title(q)}<form class="install-answer" data-pl="${esc(item.placement_id)}" data-type="${esc(q.type)}" data-input="${esc(kind)}">${input}<input type="file" name="photo" accept="image/jpeg,image/png,image/webp" aria-label="현장 사진"><button class="small" type="submit">저장</button></form></li>`;
  };
  const editable = new Set(questions.map(q=>q.type));
  const legacyReadOnly = [...new Map(candidates.filter(c=>!own.has(c.type)
    && (c.input_type===null || c.method==='derived_geometry' || c.method==='official_review')).map(c=>[c.type,c])).values()];
  const review = [...(site ? (site.checks || []).filter(c=>!editable.has(c.type) && (c.input_type === null || c.method==='derived_geometry' || c.method==='official_review')) : []), ...legacyReadOnly];
  const stale = site?.answers_current === false ? '<p class="hint-sm">위치·방향이나 주변 조건이 달라졌어요. 이전 입력은 보존했으니 현재 자리에서 다시 확인해 주세요.</p>' : '';
  return `<details><summary>설치 조건과 확인 자료 입력</summary>${stale}<ul>${[...questions,...legacy,...review].map(form).join('')}</ul></details>`;
}
