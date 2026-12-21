// 하우니로 공간 꾸미기 (12-22 지예): 스타일 → 치우기·장 놓기를 커서로 → 빈 가전 칸마다 가전 고르기. 카드는 짧게
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
globalThis.window ??= {};
const { lanesOf, sceneOf, styleTilesHtml, intentHtml, summaryHtml, bayHtml, basisHtml, spaceFlow } = await import('../../apps/web/js/haunispace.js');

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

const ids = (ss) => ss.placements.map((x) => x.placement_id);

test('두 손으로: 치울 것·하부장 줄·상부장 줄을 따로 세우고, 단계마다 근거 한 줄 (12-22 지예: 여러 커서가 동시에)', () => {
  const o = { ...out,
    cleared: out.cleared.map((c) => ({ ...c, why: '새 주방 자리 앞' })),
    modules: [{ id: 'pl_5', label: '하부장', xz: [1, 3.3], y: 0.45, lane: 'base', why: '수납 600 mm (300~900 mm 안)' },
      { id: 'pl_6', label: '냉장고 칸', xz: [2, 3.3], y: 1.1, lane: 'base', why: '키큰 가전장은 줄 끝 · 칸 폭 997 mm' },
      { id: 'pl_9', label: '상부장', xz: [1, 3.4], y: 1.9, lane: 'upper', why: '밑면 1,450 mm · 높이 950 mm' }],
    scene_state: { ...fin, placements: [...fin.placements, pl('pl_9', { cab: { kind: 'wall' } })] } };
  const L = lanesOf(ss0, o);
  assert.deepEqual(L.clear.map((s) => s.ids), [['pl_1'], ['pl_2'], ['o2']]); // 장 안 가전(inside)은 장과 같이 빠지니 따로 안 누른다
  assert.deepEqual(L.base.map((s) => s.ids), [['pl_5'], ['pl_6']]);
  assert.deepEqual(L.upper.map((s) => s.ids), [['pl_9']]);
  assert.equal(L.base[1].why, '키큰 가전장은 줄 끝 · 칸 폭 997 mm');
  assert.equal(L.clear[0].why, '새 주방 자리 앞');
  assert.match(L.base[0].say, /하부장 1\/2/);
  assert.deepEqual(L.upper[0].at, { xz: [1, 3.4], y: 1.9 }); // 커서는 물건 가운데 높이를 가리킨다
  // 장면: 치우는 중에는 처음 장면에서 뺀 것만, 세우는 중에는 남긴 것 + 지금까지 세운 것(장 안 가전 같이). 마감은 마지막에
  assert.deepEqual(ids(sceneOf(ss0, o, { gone: new Set(['pl_2']), hid: new Set(), shown: new Set(), building: false })), ['pl_1', 'pl_4']);
  const mid = sceneOf(ss0, o, { gone: new Set(['pl_1', 'pl_2']), hid: new Set(['o2']), shown: new Set(['pl_6', 'pl_9']), building: true });
  assert.deepEqual(ids(mid), ['pl_4', 'pl_6', 'pl_7', 'pl_9']);
  assert.deepEqual(mid.hidden_objects, ['o2']);
  assert.equal(mid.materials.wall, 'old');
  assert.equal(ss0.placements.length, 4); // 처음 장면은 건드리지 않는다
});

test('단계가 많으면 묶어서 (치우기 8번·하부장 8번·상부장 6번 안)', () => {
  const many = Array.from({ length: 20 }, (_, i) => ({ kind: 'placement', id: `c${i}`, label: '의자', xz: [i, 0], y: 0.4, inside: false }));
  const mods = Array.from({ length: 30 }, (_, i) => ({ id: `m${i}`, label: '장', xz: [i, 1], y: 0.4, lane: i % 3 ? 'base' : 'upper' }));
  const s0 = { placements: many.map((c) => pl(c.id)), hidden_objects: [] };
  const f = { placements: mods.map((m) => pl(m.id, { cab: { kind: 'base' } })), hidden_objects: [] };
  const L = lanesOf(s0, { ok: true, scene_state: f, cleared: many, modules: mods });
  assert.ok(L.clear.length <= 8 && L.base.length <= 8 && L.upper.length <= 6);
  assert.equal(L.clear.flatMap((s) => s.ids).length, 20);
  // 설계 규칙으로 자리를 정한 장은 묶지 않고 따로 (근거가 묶음에 가려지지 않게). 수납장만 묶는다
  const keyed = mods.map((m, i) => ({ ...m, key: i === 4 || i === 5 }));
  const K = lanesOf(s0, { ok: true, scene_state: f, cleared: [], modules: keyed });
  assert.ok(K.base.some((s) => s.ids.length === 1 && s.ids[0] === 'm4') && K.base.some((s) => s.ids.length === 1 && s.ids[0] === 'm5'));
  assert.ok(K.base.length <= 10);
  assert.equal(K.base.flatMap((s) => s.ids).length, 20);
  assert.equal(L.base.flatMap((s) => s.ids).length + L.upper.flatMap((s) => s.ids).length, 30);
});

test('설계 근거: 접힌 목록 하나, 숫자 그대로, 권장과 다른 것은 표시', () => {
  assert.equal(basisHtml([]), '');
  const h = basisHtml([{ id: 'triangle', label: '작업 삼각형 (한 변 1.2~2.7 m)', value: '냉장고–싱크 2.7 m · 싱크–인덕션 1.4 m', ok: true, kind: '권장' },
    { id: 'tall_end', label: '<b>키큰</b> 가전장은 줄 끝', value: '가운데', ok: false, kind: '권장' }]);
  assert.match(h, /<details class="sp-basis">/);
  assert.match(h, /설계 근거 2가지/);
  assert.match(h, /냉장고–싱크 2\.7 m · 싱크–인덕션 1\.4 m/);
  assert.equal((h.match(/class="no"/g) || []).length, 1);
  assert.ok(!h.includes('<b>키큰</b>') && h.includes('&lt;b&gt;'));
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
  // 다시 읽기는 꾸미기를 부르기 전에 멈춘다: 서버가 저장한 새 장면을 2초 다시 읽기가 먼저 그리면 커서가 누르기도 전에 냉장고가 사라졌다
  assert.deepEqual(order.slice(0, 4), ['hold', 'design', 'remember', 'frame']);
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

test('"추천대로"면 스타일을 묻지 않고 바로 꾸미고, 가전은 커서가 카드의 추천 칩을 직접 눌러 넣는다 (사람이 누르는 것과 같은 길)', async () => {
  env();
  const calls = [];
  let isOpen = true;
  // 카드 안 칩: 누르면 카드의 onclick이 받는다 (진짜 화면과 같은 길)
  globalThis.document.createElement = () => {
    const n = node();
    n.querySelector = (sel) => {
      const m = /data-id="([^"]+)"\]\[data-sku="([^"]+)"/.exec(sel);
      if (!m || !n.innerHTML.includes(`data-sku="${m[2]}"`)) return null;
      const chip = { dataset: { sp: 'bay', id: m[1], sku: m[2] }, disabled: false, scrollIntoView() {}, getBoundingClientRect: () => ({ left: 1, top: 1, width: 2, height: 2 }),
        click() { calls.push(['chip', m[1], m[2], isOpen]); n.onclick({ target: { closest: () => chip } }); } };
      return chip;
    };
    return n;
  };
  const bays = [{ id: 'pl_6', label: '냉장고 칸', w_mm: 997, sku: null, options: [{ sku: 'S8', name: '양문형' }, { sku: 'G646', name: '냉장고', recommended: true }] },
    { id: 'pl_7', label: '인덕션 칸', w_mm: 800, sku: null, options: [{ sku: 'BEI3', name: '인덕션', recommended: true }] }];
  const flow = spaceFlow(deps(calls, { ...out, style: { id: 'modern', label: '모던', palette: [] }, summary: [], bays, notes: [] },
    { openBot: (o) => { isOpen = o; }, botOpen: () => isOpen }));
  const box = node();
  await flow.start(box, { type: 'space_design', step: 'build', message: '', style: { id: 'modern', label: '모던', palette: [] },
    intent: { space: 'kitchen', wall_id: 'w3', label: '#a 벽 3', clear: true, fill: true } });
  assert.deepEqual(calls.find((c) => c[0] === 'design')[1], { space: 'kitchen', wall_id: 'w3', style: 'modern', clear: true, fill: false });
  const after = calls.slice(calls.findIndex((c) => c[0] === 'refresh'));
  assert.deepEqual(after.filter((c) => c[0] === 'chip'), [['chip', 'pl_6', 'G646', true], ['chip', 'pl_7', 'BEI3', true]]); // 대화창이 열린 채 누른다
  assert.deepEqual(after.filter((c) => c[0] === 'setBay'), [['setBay', 'pl_6', 'G646'], ['setBay', 'pl_7', 'BEI3']]);
  assert.equal(calls.filter((c) => c[0] === 'remember').length, 1); // 되돌리기는 한 번 그대로
  assert.match(box.children[0].innerHTML, /적합/);
});

test('"추천대로"인데 대화창을 X로 닫아 두었으면 다시 열지 않고, 커서 없이 추천 가전만 칸마다 넣는다', async () => {
  env();
  const calls = [], opens = [];
  const bays = [{ id: 'pl_6', label: '냉장고 칸', w_mm: 997, sku: null, options: [{ sku: 'G646', name: '냉장고', recommended: true }] },
    { id: 'pl_7', label: '인덕션 칸', w_mm: 800, sku: null, options: [{ sku: 'BEI3', name: '인덕션', recommended: true }] }];
  const flow = spaceFlow(deps(calls, { ...out, style: { id: 'modern', label: '모던', palette: [] }, summary: [], bays, notes: [] },
    { openBot: (o) => opens.push(o), botOpen: () => false }));
  const box = node();
  await flow.start(box, { type: 'space_design', step: 'build', message: '', style: { id: 'modern', label: '모던', palette: [] },
    intent: { space: 'kitchen', wall_id: 'w3', label: '#a 벽 3', clear: true, fill: true } });
  assert.ok(!opens.includes(true), '닫아 둔 대화창은 열지 않는다');
  assert.deepEqual(calls.filter((c) => c[0] === 'setBay'), [['setBay', 'pl_6', 'G646'], ['setBay', 'pl_7', 'BEI3']]);
  assert.match(box.children[0].innerHTML, /적합/);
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
