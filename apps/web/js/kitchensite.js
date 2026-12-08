// 현장 답은 확인 근거와 함께 저장한다. 모름을 설치 가능으로 바꾸지 않는다.
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const SITE_QUESTIONS = [
  ['hood_support', '천장에 후드를 단단히 고정할 수 있나요?'],
  ['beam_clearance', '후드 자리에 보나 천장 단차가 없나요?'],
  ['exhaust_route', '후드에서 바깥까지 배기관을 연결할 수 있나요?'],
  ['exhaust_exit', '배기를 내보낼 실외 배출구가 있나요?'],
  ['hood_power', '후드 자리에 전원이 있나요?'],
  ['cooktop_power', '인덕션 모델에 맞는 전원을 연결할 수 있나요?'],
  ['compatibility', '선택한 후드와 인덕션을 함께 설치할 수 있는지 확인했나요?'],
  ['sink_supply', '싱크를 놓을 자리에 급수를 연결할 수 있나요?'],
  ['sink_drain', '싱크를 놓을 자리에서 배수를 연결할 수 있나요?'],
  ['dishwasher_connections', '식기세척기에 급수·배수·전원을 연결할 수 있나요?'],
];
export function normalizeSite(site = {}) {
  return { ...Object.fromEntries(['hood_model','hood_height_mm','hood_height_origin'].filter(k=>site[k] !== undefined).map(k=>[k,site[k]])), hood_mount: ['ceiling','wall'].includes(site.hood_mount) ? site.hood_mount : 'unknown',
    site_checks: Object.fromEntries(SITE_QUESTIONS.map(([key]) => {
      const c = site.site_checks?.[key];
      return [key, { ...c, state: ['ok','bad'].includes(c?.state) ? c.state : 'unknown', origin: ['measured','scan'].includes(c?.origin) ? c.origin : 'reported' }];
    })) };
}
export function siteAnswer(site, key, state) {
  if (!SITE_QUESTIONS.some(([k]) => k === key) || !['unknown','ok','bad'].includes(state)) return site;
  return normalizeSite({ ...site, site_checks: { ...site?.site_checks, [key]: { state, origin: 'reported' } } });
}
export function siteHtml(fs) {
  if (fs.site === undefined) return `<p class="hint-sm">${fs.siteError ? `설비 정보를 읽지 못했어요: ${esc(fs.siteError)}` : '설비 정보를 읽는 중…'}</p>${fs.siteError ? '<button class="ghost small" data-pf-site-retry>다시 읽기</button>' : ''}`;
  const site = normalizeSite(fs.site), off = fs.siteSaving ? ' disabled' : '';
  return `<details class="pfl-site"><summary>후드·전원·급배수 확인 <small>모르면 그대로 두세요</small></summary>
    <p class="hint-sm">현재 확인한 사실을 알려 주세요. 공사를 고려하는 것만으로 설치 조건이 충족되지는 않아요. 모델별 설치 기준은 따로 검사해요.</p>
    ${SITE_QUESTIONS.map(([key,label]) => `<label class="pfl-site-question"><span>${label}</span><select data-pf-site="${key}"${off}>${[['unknown','모름 · 확인 필요'],['ok','가능 확인'],['bad','설치 불가로 확인']].map(([value,title]) => `<option value="${value}"${site.site_checks[key].state === value ? ' selected' : ''}>${title}</option>`).join('')}</select><small>${site.site_checks[key].origin === 'scan' ? '스캔에서 얻은 정보 · 현장 확인 필요' : site.site_checks[key].origin === 'measured' ? '실측·확인 정보' : '사용자가 알려 준 정보'}</small></label>`).join('')}
    <label class="pfl-site-question"><span>확인한 후드 모델</span><input data-pf-site-field="hood_model" value="${esc(site.hood_model)}" placeholder="모르면 비워 두세요"${off}></label>
    <label class="pfl-site-question"><span>후드를 달 위치</span><select data-pf-site-field="hood_mount"${off}>${[['unknown','아직 모름'],['ceiling','천장'],['wall','벽']].map(([v,t])=>`<option value="${v}"${site.hood_mount===v?' selected':''}>${t}</option>`).join('')}</select></label>
    <label class="pfl-site-question"><span>인덕션 유리 윗면~후드 밑면 높이</span><input type="number" min="1" step="10" data-pf-site-field="hood_height_mm" value="${site.hood_height_mm ?? ''}" placeholder="확인한 경우만 입력"${off}><small>mm · ${site.hood_height_origin === 'scan' ? '스캔값, 확인 필요' : site.hood_height_origin === 'measured' ? '실측값' : '알려 주신 값'}</small></label>
    ${fs.siteError ? `<p class="pfl-err" role="alert">${esc(fs.siteError)}</p>` : ''}
    <button class="ghost small" data-pf-site-save${!fs.siteDirty || fs.siteSaving ? ' disabled' : ''}>${fs.siteSaving ? '저장하는 중…' : '확인한 설비 정보 저장'}</button>
    ${fs.siteDirty ? '<p class="hint-sm">설비 정보를 저장한 뒤 배치안을 다시 만들어 주세요.</p>' : ''}</details>`;
}
