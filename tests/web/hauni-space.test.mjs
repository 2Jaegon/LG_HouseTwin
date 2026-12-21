// 하우니로 공간 꾸미기 (12-22 지예): 스타일 → 치우기·장 놓기를 커서로 → 빈 가전 칸마다 가전 고르기. 카드는 짧게
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
globalThis.window ??= {};
const { stagesOf, styleTilesHtml, intentHtml, summaryHtml, bayHtml, spaceFlow } = await import('../../apps/web/js/haunispace.js');

const pl = (id, extra = {}) => ({ placement_id: id, sku: 'X', center_xz: [1, 1], size_m: [0.6, 0.9, 0.6], base_m: 0, ...extra });
const ss0 = { placements: [pl('pl_1'), pl('pl_2', { cab: { kind: 'fridge' } }), pl('pl_3', { in_cab: 'pl_2' }), pl('pl_4')],
  hidden_objects: [], materials: { wall: 'old' } };
const fin = { placements: [pl('pl_4'), pl('pl_5', { cab: { kind: 'base' } }), pl('pl_6', { cab: { kind: 'fridge' } }), pl('pl_7', { in_cab: 'pl_6' }), pl('pl_8', { sku: 'decor:table' })],
  hidden_objects: ['o2', 'o3'], materials: { wall: 'new' } };
const out = {
  ok: true, scene_state: fin,
  cleared: [{ kind: 'placement', id: 'pl_1', label: '냉장고', xz: [1, 3], y: 0.9, inside: false },
    { kind: 'placement', id: 'pl_2', label: '냉장고 칸', xz: [2, 3], y: 1.1, inside: false },
    { kind: 'placement', id: 'pl_3', label: '냉장고', xz: [2, 3], y: 0.9, inside: true },
    { kind: 'object', id: 'o2', label: '소파', xz: [3, 2.9], y: 0.4, inside: false }],
  modules: [{ id: 'pl_5', label: '하부장', xz: [1, 3.3], y: 0.45, front: [0, 1] }, { id: 'pl_6', label: '냉장고 칸', xz: [2, 3.3], y: 1.1, front: [0, 1] }],
};

test('단계: 치운 것 하나씩(장 안 가전은 장과 같이) → 장 하나씩(장 안 가전 같이) → 마지막에 마감·식탁까지 서버 장면 그대로', () => {
  const st = stagesOf(ss0, out);
  const ids = (s) => s.ss.placements.map((x) => x.placement_id);
  assert.deepEqual(st.map((s) => s.kind), ['clear', 'clear', 'clear', 'build', 'build', 'finish']);
  assert.deepEqual(ids(st[0]), ['pl_2', 'pl_3', 'pl_4']);
  assert.deepEqual(ids(st[1]), ['pl_4']); // 장을 빼면 장 안 가전도 같이 (원래 자리로 되돌아가지 않는다)
  assert.deepEqual(st[2].ss.hidden_objects, ['o2']);
  assert.deepEqual(ids(st[3]), ['pl_4', 'pl_5']);
  assert.deepEqual(ids(st[4]), ['pl_4', 'pl_5', 'pl_6', 'pl_7']);
  assert.equal(st[4].ss.materials.wall, 'old'); // 마감은 마지막에
  assert.equal(st.at(-1).ss, fin);
  assert.deepEqual(st[0].at, { xz: [1, 3], y: 0.9 }); // 커서는 물건 가운데 높이를 가리킨다
  assert.match(st[3].say, /하부장 1\/2/);
  assert.equal(ss0.placements.length, 4); // 처음 장면은 건드리지 않는다
});

test('단계가 많으면 묶어서 (치우기 8번·장 12번 안)', () => {
  const many = Array.from({ length: 20 }, (_, i) => ({ kind: 'placement', id: `c${i}`, label: '의자', xz: [i, 0], y: 0.4, inside: false }));
  const mods = Array.from({ length: 30 }, (_, i) => ({ id: `m${i}`, label: '장', xz: [i, 1], y: 0.4 }));
  const s0 = { placements: many.map((c) => pl(c.id)), hidden_objects: [] };
  const f = { placements: mods.map((m) => pl(m.id, { cab: { kind: 'base' } })), hidden_objects: [] };
  const st = stagesOf(s0, { ok: true, scene_state: f, cleared: many, modules: mods });
  assert.ok(st.filter((s) => s.kind === 'clear').length <= 8);
  assert.ok(st.filter((s) => s.kind === 'build').length <= 12);
  assert.equal(st.filter((s) => s.kind === 'clear').at(-1).ss.placements.length, 0);
});

test('스타일 타일: 추천 하나, 색 띠, 이름 이스케이프, 누를 수 있는 크기', () => {
  const h = styleTilesHtml([{ id: 'modern', label: '모던', palette: ['#d9d6d0', '#8a8580', '#2f2f2f'], recommended: true },
    { id: 'x', label: '<b>나</b>', palette: ['#fff', '#000', '#111'], recommended: false }]);
  assert.equal((h.match(/sp-rec/g) || []).length, 1);
  assert.match(h, /data-sp="style" data-id="modern"/);
  assert.match(h, /background:#d9d6d0/);
  assert.ok(!h.includes('<b>나</b>'));
});

test('의도 줄: 고른 벽·공간·치우기·가전까지 짧은 꼬리표로', () => {
  const h = intentHtml({ label: '#5fe3c 벽 3', space: 'kitchen', clear: true, fill: false });
  assert.match(h, /#5fe3c 벽 3/);
  assert.match(h, /주방/);
  assert.match(h, /치우고/);
  assert.ok(!h.includes('가전까지'));
});

test('요약은 이름·값 줄, 가전 칸은 후보 칩(추천 표시)과 빈 칸 표시', () => {
  assert.match(summaryHtml([{ k: '배치', v: '일자형 · 벽 3' }]), /<dt>배치<\/dt><dd>일자형 · 벽 3<\/dd>/);
  const bay = { id: 'pl_7', label: '냉장고 칸', w_mm: 997, sku: null,
    options: [{ sku: 'G646', name: 'LG 디오스 냉장고 Fit & Max', recommended: true, official: true }, { sku: 'M876', name: 'LG 냉장고', recommended: false, official: false }] };
  const h = bayHtml(bay);
  assert.match(h, /빈 칸/);
  assert.match(h, /997 mm/);
  assert.equal((h.match(/data-sp="bay"/g) || []).length, 2);
  assert.equal((h.match(/sp-rec/g) || []).length, 1);
});

// ---- 흐름: 가짜 화면 ----
const node = () => {
  const n = { innerHTML: '', className: '', style: {}, children: [], dataset: {}, classList: { add() {}, remove() {}, toggle() {} }, isConnected: true,
    setAttribute() {}, remove() {}, append(c) { n.children.push(c); }, insertAdjacentHTML(_, h) { n.innerHTML += h; },
    querySelector: () => null, querySelectorAll: () => [] };
  return n;
};
const press = (card, sp, data = {}) => card.onclick({ target: { closest: () => ({ dataset: { sp, ...data }, disabled: false }) } });
const env = () => {
  globalThis.document.createElement = node;
  globalThis.document.body = node();
  globalThis.matchMedia = () => ({ matches: true });
  globalThis.addEventListener ??= () => {}; globalThis.removeEventListener ??= () => {};
  globalThis.innerWidth ??= 1024; globalThis.innerHeight ??= 768;
};
const deps = (calls, res, over = {}) => ({
  alive: () => true, openBot: () => {}, botOpen: () => true, scroll: () => {},
  state: () => ss0,
  design: async (body) => { calls.push(['design', body]); return res; },
  hold: (on) => calls.push(['hold', on]),
  frame: async (w, pts, dir) => calls.push(['frame', w, pts, dir]),
  screenOf: async (xz) => { calls.push(['screenOf', xz]); return [5, 5]; },
  show: (ss) => calls.push(['show', ss.placements.length]),
  remember: () => calls.push(['remember']),
  refresh: async () => calls.push(['refresh']),
  setBay: async (id, sku) => { calls.push(['setBay', id, sku]); return { verdict: 'fit', reason: '' }; },
  otherWall: () => calls.push(['otherWall']),
  ...over,
});

test('스타일을 고르면 그 스타일로 꾸미고, 치우기·장 놓기를 단계로 보여 준 뒤 요약·빈 칸을 띄운다', async () => {
  env();
  const calls = [];
  const res = { ...out, style: { id: 'natural', label: '내추럴', palette: ['#e8dccb', '#a8845e', '#6f7d5c'] }, summary: [{ k: '배치', v: '일자형 · 벽 3' }],
    bays: [{ id: 'pl_6', label: '냉장고 칸', w_mm: 997, sku: null, options: [{ sku: 'G646', name: '냉장고', recommended: true }] }], notes: [] };
  const flow = spaceFlow(deps(calls, res));
  const box = node();
  const d = { type: 'space_design', step: 'style', message: '어떤 스타일로 꾸밀까요?',
    intent: { space: 'kitchen', wall_id: 'w3', label: '#5fe3c 벽 3', clear: true, fill: false },
    styles: [{ id: 'modern', label: '모던', palette: ['#1', '#2', '#3'], recommended: true }, { id: 'natural', label: '내추럴', palette: ['#1', '#2', '#3'], recommended: false }] };
  const run = flow.start(box, d);
  await new Promise((r) => setTimeout(r, 0));
  const card = box.children[0];
  assert.match(card.innerHTML, /sp-styles/);
  await press(card, 'style', { id: 'natural' });
  await run;
  assert.deepEqual(calls.find((c) => c[0] === 'design')[1], { space: 'kitchen', wall_id: 'w3', style: 'natural', clear: true, fill: false });
  const order = calls.map((c) => c[0]).filter((k) => ['design', 'remember', 'hold', 'frame', 'show', 'refresh'].includes(k));
  assert.deepEqual(order.slice(0, 4), ['design', 'remember', 'hold', 'frame']);
  assert.equal(calls.filter((c) => c[0] === 'show').length, 6);
  assert.deepEqual(order.slice(-2), ['hold', 'refresh']);
  // 시점은 한 번: 치울 것과 놓을 장이 다 보이게 그 자리들을 넘긴다
  const fr = calls.find((c) => c[0] === 'frame');
  assert.equal(fr[1], 'w3');
  assert.ok(fr[2].length >= out.modules.length && fr[2].every((p) => p.length === 2));
  // 장 앞면들이 보는 쪽에서 본다 (줄 옆에서 보면 앞 장이 뒤 장을 가렸다)
  assert.ok(Math.abs(Math.hypot(...fr[3]) - 1) < 1e-9 && fr[3][1] > 0.99, String(fr[3]));
  assert.match(card.innerHTML, /<dt>배치<\/dt>/);
  assert.match(card.innerHTML, /빈 칸/);
  // 칸에서 가전을 고르면 그 칸에 넣고 판정을 그 줄에 보인다
  await press(card, 'bay', { id: 'pl_6', sku: 'G646' });
  assert.deepEqual(calls.find((c) => c[0] === 'setBay'), ['setBay', 'pl_6', 'G646']);
  assert.match(card.innerHTML, /적합/);
});

test('"추천대로"면 스타일을 묻지 않고 바로 꾸민다', async () => {
  env();
  const calls = [];
  const flow = spaceFlow(deps(calls, { ...out, style: { id: 'modern', label: '모던', palette: [] }, summary: [], bays: [], notes: [] }));
  const box = node();
  await flow.start(box, { type: 'space_design', step: 'build', message: '', style: { id: 'modern', label: '모던', palette: [] },
    intent: { space: 'kitchen', wall_id: 'w3', label: '#a 벽 3', clear: true, fill: true } });
  assert.deepEqual(calls.find((c) => c[0] === 'design')[1], { space: 'kitchen', wall_id: 'w3', style: 'modern', clear: true, fill: true });
});

test('못 꾸미면 까닭과 함께 치우고 다시 꾸미기·다른 벽 고르기 (아무것도 안 바꿨으니 되돌리기는 남기지 않는다)', async () => {
  env();
  const calls = [];
  let n = 0;
  const flow = spaceFlow(deps(calls, null, {
    design: async (body) => { calls.push(['design', body]); return n++ ? { ...out, style: { id: 'modern', label: '모던', palette: [] }, summary: [], bays: [], notes: [] }
      : { ok: false, reasons: ['자리가 모자라요'], would_clear: ['소파'] }; },
  }));
  const box = node();
  await flow.start(box, { type: 'space_design', step: 'build', message: '', style: { id: 'modern', label: '모던', palette: [] },
    intent: { space: 'kitchen', wall_id: 'w3', label: '#a 벽 3', clear: false, fill: true } });
  const card = box.children[0];
  assert.match(card.innerHTML, /자리가 모자라요/);
  assert.match(card.innerHTML, /소파 치우고 다시 꾸미기/);
  assert.ok(!calls.some((c) => c[0] === 'remember'));
  await press(card, 'retry');
  assert.equal(calls.filter((c) => c[0] === 'design').at(-1)[1].clear, true);
  assert.ok(calls.some((c) => c[0] === 'remember'));
});

test('새 공간 카드가 뜨면 예전 카드는 막는다 (되돌린 뒤 예전 칸을 누르면 없는 장을 고치려 했다)', async () => {
  env();
  const calls = [];
  const res = { ...out, style: { id: 'modern', label: '모던', palette: [] }, summary: [], notes: [],
    bays: [{ id: 'pl_6', label: '냉장고 칸', w_mm: 997, sku: null, options: [{ sku: 'G646', name: '냉장고', recommended: true }] }] };
  const flow = spaceFlow(deps(calls, res));
  const d = { type: 'space_design', step: 'build', message: '', style: res.style, intent: { space: 'kitchen', wall_id: 'w3', label: '#a 벽 3', clear: true, fill: false } };
  const a = node(), b = node();
  await flow.start(a, d);
  await flow.start(b, d);
  await press(a.children[0], 'bay', { id: 'pl_6', sku: 'G646' });
  assert.ok(!calls.some((c) => c[0] === 'setBay'));
  await press(b.children[0], 'bay', { id: 'pl_6', sku: 'G646' });
  assert.ok(calls.some((c) => c[0] === 'setBay'));
});

test('추천대로 넣은 칸은 모델 대신 판정을 보인다 (판정 없이 초록 칸에 모델 코드만 떠서 맞는다는 뜻으로 읽혔다)', () => {
  const h = bayHtml({ id: 'pl_6', label: '냉장고 칸', w_mm: 979, sku: 'G646', verdict: 'conditional', options: [{ sku: 'G646', name: '냉장고', recommended: true }] });
  assert.match(h, /v-conditional/);
  assert.match(h, /조건부/);
});
