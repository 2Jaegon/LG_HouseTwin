// 이중 커튼 패널: 창만 골라 달고, 열기·닫기 두 버튼으로 여닫고, 겉 색만 바꾼다. 판정·치수는 서버가 정한다.
// 웹에 놓을 수 있는지(geometry_state)와 실제 시공 가능(installation_state, 늘 확인 전)을 나눠 보여 준다.
import {capturePanelState, restorePanelState} from './panelstate.js';

const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const STATE = {ok: '웹 배치 가능', limited: '완전 개방 어려움', conflict: '간섭 있음', relink: '다시 연결 필요',
  need_ceiling: '천장 높이 입력 필요', blocked: '놓을 수 없음'};
const HIDDEN = new Set(['relink', 'need_ceiling', 'blocked']);
// 열기는 속 반 + 겉 다(낮에 빛은 들이고 시선은 가리는 모습), 닫기는 둘 다 닫는다. 속·겉 따로 여닫기는 화면에서 뺐다
const OPEN_BUTTONS = [['open', '커튼 열기', {inner: 0.5, outer: 1}], ['close', '커튼 닫기', {inner: 0, outer: 0}]];
const MOUNTS = [['ceiling', '천장형 (천장 바로 아래)'], ['wall_top', '벽 상단형 (창 위 150 mm)']];
const NOTE = '<p class="ct-note"><span class="ct-badge check">시공 확인 전</span> 웹 배치 계획이에요. 레일 고정 바탕·창짝 여는 방향은 현장에서 확인해 주세요.</p>';
const key = (t) => (t ? `${t.kind}:${t.id}` : '');
const parse = (v) => { const i = String(v || '').indexOf(':'); return i > 0 ? {kind: v.slice(0, i), id: v.slice(i + 1)} : null; };

export function issueLines(curtain) {  // 같은 문장(다른 물건)은 한 줄로 묶고 몇 곳인지 붙인다
  const seen = new Map();
  for (const i of curtain?.issues || []) {
    const level = i.level === 'no' ? 'no' : 'check', k = level + '|' + i.label;
    if (seen.has(k)) seen.get(k).n++; else seen.set(k, {level, label: i.label, n: 1});
  }
  return [...seen.values()].map((x) => ({level: x.level, text: x.n > 1 ? `${x.label} (${x.n}곳)` : x.label}));
}

const windowOptions = (windows, current, mark = true) => windows.map((w) =>
  `<option value="${esc(key(w))}"${key(w) === current ? ' selected' : ''}>${esc(w.label)}${mark && w.curtain_id ? ' (커튼 있음)' : ''}</option>`).join('');

// 3D에 안 그려지는 커튼(창이 없어짐·천장 높이 모름·달 수 없음)은 눌러 고를 수 없으니 빈 패널에 목록으로 남긴다
const attentionHtml = (list, windows) => list.length ? `<div class="ct-attn"><p class="hint-sm">손볼 커튼</p>${list.map((c) => {
  const w = windows.find((x) => key(x) === key(c.target));
  return `<button class="btn ghost" data-ct-pick="${esc(c.curtain_id)}">이중 커튼 · ${esc(w?.label || '연결한 창 없음')} — ${esc(STATE[c.geometry_state] || c.geometry_state)}</button>`;
}).join('')}</div>` : '';

export function curtainPanelHtml({curtain = null, model = null, windows = [], pending = null, armed = false, error = null, attention = []} = {}) {
  const err = error ? `<p class="ct-issue no">${esc(error)}</p>` : '';
  if (pending) {
    const w = windows.find((x) => key(x) === key(pending.target));
    return `<section class="ct-panel" aria-label="커튼 교체 확인"><h3>이중 커튼</h3>
      <p>${esc(w?.label || '이 창')}에는 이미 커튼이 있어요. 새 커튼으로 바꿀까요? 겹쳐 달지는 않아요.</p>
      <div class="ct-actions"><button class="btn" data-ct-replace="yes">교체</button><button class="btn ghost" data-ct-replace="no">그대로 두기</button></div>${NOTE}${err}</section>`;
  }
  if (!curtain) {
    return `<section class="ct-panel" aria-label="커튼"><h3>커튼</h3>
      <button class="dtile ct-card${armed ? ' on' : ''}" data-ct-arm><span>이중 커튼</span><small>속 시어 + 겉 웨이브 · 창에만 달아요</small></button>
      ${armed ? '<p class="hint-sm">커튼을 달 창을 눌러 주세요. 벽·문·빈 곳에는 달 수 없어요. <button class="btn ghost" data-ct-cancel>그만</button></p>' : ''}
      ${windows.length ? `<label>창 목록에서 고르기<select data-ct-window><option value="">창을 골라 주세요</option>${windowOptions(windows, '')}</select></label>
      <button class="btn" data-ct-place>이 창에 달기</button>` : '<p class="hint-sm">이 집에는 커튼을 달 창이 없어요. 꾸미기에서 창을 넣으면 거기에도 달 수 있어요.</p>'}
      ${attentionHtml(attention, windows)}${NOTE}${err}</section>`;
  }
  const st = curtain.geometry_state, drawable = !HIDDEN.has(st), off = drawable ? '' : ' disabled';
  const w = windows.find((x) => key(x) === key(curtain.target));
  const pct = (v) => `${Math.round((v ?? 0) * 100)}%`;
  const colorName = (model?.colors || []).find((c) => c.id === curtain.outer_color)?.label || curtain.outer_color;
  const colors = (model?.colors || []).map((c) => `<button class="ct-swatch" data-ct-color="${esc(c.id)}" aria-pressed="${c.id === curtain.outer_color}" title="${esc(c.label)}" style="--sw:${esc(c.hex)}"><span>${esc(c.label)}</span></button>`).join('');
  const issues = issueLines(curtain).map((i) => `<li class="ct-issue ${i.level}">${esc(i.text)}</li>`).join('');
  const relink = `<div class="ct-relink"${st === 'relink' ? ' data-ct-attention' : ''}><label>${st === 'relink' ? '다시 연결할 창' : '다른 창으로 옮기기'}<select data-ct-relink-to><option value="">창을 골라 주세요</option>${windowOptions(windows.filter((x) => !x.curtain_id || x.curtain_id === curtain.curtain_id), key(curtain.target), false)}</select></label><button class="btn ghost" data-ct-relink>다시 연결</button></div>`;
  const ceiling = st === 'need_ceiling'
    ? `<div class="ct-ceiling"><label>천장 높이 (mm)<input type="number" step="any" min="1" data-ct-ceiling placeholder="예: 2400"></label><button class="btn" data-ct-ceiling-save>천장 높이 저장</button></div>` : '';
  return `<section class="ct-panel" aria-label="이중 커튼 편집"><h3>이중 커튼 · ${esc(w?.label || '연결한 창 없음')}</h3>
    <p class="ct-badges"><span class="ct-badge ${esc(st)}">${esc(STATE[st] || st)}</span> <span class="ct-badge check">시공 확인 전</span></p>
    ${drawable ? `<p class="hint-sm">속 ${pct(curtain.inner_open)} 열림 · 겉 ${pct(curtain.outer_open)} 열림</p>` : ''}
    <div class="ct-open" role="group" aria-label="여닫기">${OPEN_BUTTONS.map(([k, label]) => `<button class="btn ghost" data-ct="${k}"${off}>${label}</button>`).join('')}</div>
    <p class="hint-sm">커튼 색 · ${esc(colorName)}</p>
    <div class="ct-colors" role="group" aria-label="겉커튼 색 (속커튼은 아이보리 고정)">${colors}</div>
    <label>레일 설치 방식<select data-ct-mount>${MOUNTS.map(([k, label]) => `<option value="${k}"${curtain.mount === k ? ' selected' : ''}>${label}</option>`).join('')}</select></label>
    ${issues ? `<ul class="ct-issues">${issues}</ul>` : ''}${ceiling}${relink}
    <div class="ct-actions"><button class="btn ghost" data-ct-delete>커튼 지우기</button><button class="btn ghost" data-ct-close>닫기</button></div>${NOTE}${err}</section>`;
}

export function mountCurtains(host, ctx) {
  let models = [], windows = [], selected = null, pending = null, armed = false, error = null, disposed = false, seq = 0, inflight = 0, chain = Promise.resolve();
  const memory = {};
  const req = (suffix, method, body) => ctx.api(`/api/projects/${encodeURIComponent(ctx.pid)}${suffix}`, {method, body: body === undefined ? undefined : JSON.stringify(body)});
  const curtains = () => ctx.getScene()?.curtains || [];
  const current = () => curtains().find((c) => c.curtain_id === selected) || null;
  const model = () => models.find((m) => m.key === (current()?.model || 'double_wave')) || models[0] || null;
  const fail = (e) => { if (!disposed) ctx.toast?.(e?.message || String(e), true); };
  const stopArm = () => { if (armed) { armed = false; ctx.disarm?.(); } };
  const loadWindows = async () => { try { windows = (await req('/curtains/windows')).windows || []; error = null; } catch (e) { error = e.message; } render(); };
  const apply = async (r) => { if (!disposed) await ctx.onScene?.(r); };
  const place = async (target, replace = false) => {
    stopArm(); render();
    try {
      const r = await req('/curtains', 'POST', {model: 'double_wave', target, replace});
      if (disposed) return;
      if (r.conflict) { pending = {target, conflict_id: r.conflict.curtain_id}; render(); return; }
      pending = null; selected = r.curtain?.curtain_id || null;
      await apply(r); ctx.viewer?.selectCurtain?.(selected); await loadWindows();
    } catch (e) { fail(e); }
  };
  const targetOf = (hit) => {
    if (hit?.type === 'curtain') return curtains().find((c) => c.curtain_id === hit.id)?.target || null;
    const kind = hit?.type === 'opening' ? 'opening' : hit?.type === 'placement' ? 'placement' : null;
    return kind && windows.some((w) => w.kind === kind && w.id === hit.id) ? {kind, id: hit.id} : null;
  };
  const onPick = (hit) => { const t = targetOf(hit); if (!t) { ctx.toast?.('창문을 골라 주세요', true); return; } place(t); };
  const arm = () => { pending = null; selected = null; armed = true; ctx.viewer?.selectCurtain?.(null); ctx.arm?.(onPick); render(); };
  // 여닫기·색·방식: 화면은 바로 움직이고 요청은 차례로 보낸다. 가장 나중 요청의 답만 장면에 반영해 거꾸로 튀지 않는다
  const patch = (body, open) => {
    const id = selected, mine = ++seq;
    if (!id) return chain;
    if (open) ctx.viewer?.setCurtainOpen?.(id, open);
    inflight++;
    chain = chain.then(async () => {
      let r = null, error = null;
      try { r = await req(`/curtains/${encodeURIComponent(id)}`, 'PATCH', body); } catch (e) { error = e; } finally { inflight--; }
      if (error) fail(error);
      if (mine === seq) await apply(error ? {reload: true} : r);  // 받은 답을 반영할 때는 더 기다리는 요청이 없다 → 다시 읽기도 막히지 않는다
    });
    return chain;
  };
  const on = (selector, event, fn) => host.querySelectorAll(selector).forEach((el) => el.addEventListener(event, () => fn(el)));
  function wire() {
    on('[data-ct-arm]', 'click', () => (armed ? (stopArm(), render()) : arm()));
    on('[data-ct-cancel]', 'click', () => { stopArm(); render(); });
    on('[data-ct-place]', 'click', () => { const t = parse(host.querySelector('[data-ct-window]')?.value); if (!t) { ctx.toast?.('창문을 골라 주세요', true); return; } place(t); });
    on('[data-ct-replace]', 'click', (el) => { const p = pending; if (!p) return; if (el.dataset.ctReplace === 'yes') place(p.target, true); else { pending = null; render(); } });
    on('[data-ct]', 'click', (el) => {
      if (el.disabled) return;
      const open = OPEN_BUTTONS.find(([k]) => k === el.dataset.ct)?.[2];
      if (open) patch({inner_open: open.inner, outer_open: open.outer}, {...open});
    });
    on('[data-ct-color]', 'click', (el) => patch({outer_color: el.dataset.ctColor}));
    on('[data-ct-mount]', 'change', (el) => patch({mount: el.value}));
    on('[data-ct-relink]', 'click', async () => {
      const t = parse(host.querySelector('[data-ct-relink-to]')?.value);
      if (!t) { ctx.toast?.('창문을 골라 주세요', true); return; }
      await patch({target: t}); await loadWindows();
    });
    on('[data-ct-delete]', 'click', async () => {
      const id = selected; if (!id) return;
      try { const r = await req(`/curtains/${encodeURIComponent(id)}`, 'DELETE'); selected = null; ctx.viewer?.selectCurtain?.(null); await apply(r); await loadWindows(); }
      catch (e) { fail(e); }
    });
    on('[data-ct-pick]', 'click', (el) => { selected = el.dataset.ctPick; pending = null; stopArm(); ctx.viewer?.selectCurtain?.(selected); render(); });
    on('[data-ct-close]', 'click', () => { selected = null; ctx.viewer?.selectCurtain?.(null); render(); });
    on('[data-ct-ceiling-save]', 'click', async () => {
      const mm = Number(host.querySelector('[data-ct-ceiling]')?.value);
      if (!Number.isFinite(mm) || mm <= 0) { ctx.toast?.('천장 높이를 mm로 입력해 주세요', true); return; }
      try { const r = await req('/ceiling', 'PUT', {base_mm: mm, base_source: 'reported', base_confirmed: true}); await apply({applied: true, scene_state: r.scene_state}); render(); }
      catch (e) { fail(e); }
    });
  }
  function render() {
    if (disposed) return;
    const state = capturePanelState(host, memory);
    host.innerHTML = curtainPanelHtml({curtain: pending ? null : current(), model: model(), windows, pending, armed, error,
      attention: curtains().filter((c) => HIDDEN.has(c.geometry_state))});
    restorePanelState(host, state);
    wire();
  }
  const ready = ctx.api('/api/curtains/models').then(async (data) => {
    if (disposed) return;
    models = data.models || []; ctx.onModels?.(models); await loadWindows();
  }).catch((e) => { if (!disposed) { error = e.message; render(); } });
  return {
    ready,
    select(id) { selected = id || null; pending = null; stopArm(); ctx.viewer?.selectCurtain?.(selected); render(); },
    selected: () => selected,
    busy: () => inflight > 0,  // 보낸 변경이 아직 다 안 돌아옴: 그동안 다시 읽은 중간 상태로 덮지 않는다
    render,
    refresh: loadWindows,
    dispose() { if (disposed) return; stopArm(); disposed = true; host.innerHTML = ''; },
  };
}
