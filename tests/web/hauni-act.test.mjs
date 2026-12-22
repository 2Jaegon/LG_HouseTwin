// 하우니가 직접 하기: 질문 카드(추천 하나·알아서 해 줘)와 커서 단계 차례
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
globalThis.window ??= {};
const { recommended, questionHtml, runSteps, agentFlow, cursorRun } = await import('../../apps/web/js/hauniact.js');

const q = { key: 'sku', question: '어떤 모델로 할까요?', choices: [
  { id: 'A', label: '디오스 식기세척기', sub: '폭 600 mm', recommended: false },
  { id: 'B', label: '<b>오브제</b>', recommended: true },
] };

test('추천 칩은 서버가 정한 하나, 없으면 첫 번째', () => {
  assert.equal(recommended(q).id, 'B');
  assert.equal(recommended({ choices: [{ id: 'x' }, { id: 'y' }] }).id, 'x');
});

test('질문 카드: 몇 번째인지, 추천 표시, 알아서 해 줘, 설명은 툴팁, 이름은 이스케이프', () => {
  const h = questionHtml(q, 2, 4);
  assert.match(h, /2\/4/);
  assert.equal((h.match(/ag-rec/g) || []).length, 1);
  assert.match(h, /data-ag-auto/);
  assert.match(h, /title="폭 600 mm"/);
  assert.ok(!h.includes('<b>오브제</b>') && h.includes('&lt;b&gt;'));
});

const fakeCursor = () => {
  const log = [];
  return { log, skipped: false, moveTo: async (at) => log.push(['move', at]), click: async () => log.push(['click']) };
};

test('단계마다 커서가 자리로 가서 누른 뒤 일을 한다', async () => {
  const cursor = fakeCursor(), done = [];
  await runSteps([
    { at: () => [1, 2], act: () => done.push('a') },
    { at: () => null, act: () => done.push('b') }, // 화면에 없는 곳은 움직이지 않고 일만
  ], { cursor });
  assert.deepEqual(cursor.log, [['move', [1, 2]], ['click']]);
  assert.deepEqual(done, ['a', 'b']);
});

test('건너뛰면 남은 움직임 없이 일만 끝까지', async () => {
  const cursor = fakeCursor(), done = [];
  await runSteps([
    { at: () => [1, 1], act: () => { done.push('a'); cursor.skipped = true; } },
    { at: () => [2, 2], act: () => done.push('b') },
  ], { cursor });
  assert.equal(cursor.log.filter((x) => x[0] === 'move').length, 1);
  assert.deepEqual(done, ['a', 'b']);
});

test('화면을 떠나면(alive=false) 다음 단계를 하지 않는다', async () => {
  const cursor = fakeCursor(), done = [];
  let live = true;
  await assert.rejects(runSteps([
    { act: () => { done.push('a'); live = false; } },
    { act: () => done.push('b') },
  ], { cursor, alive: () => live }), /cancelled/);
  assert.deepEqual(done, ['a']);
});


// 질문에 답하지 않고 새로 '넣어 줘'라고 하면 앞 질문은 버리고 새 질문으로 (멈춰 있지 않게)
test('답 안 한 질문은 새 요청이 오면 버린다', async () => {
  const el = () => ({ innerHTML: '', className: '', children: [], append(c) { this.children.push(c); }, insertAdjacentHTML(_, h) { this.innerHTML += h; },
    querySelectorAll: () => [], querySelector: () => ({}) });
  globalThis.document.createElement = el;
  const flow = agentFlow({ spots: async () => ({ spots: [], colors: [] }) });
  const d = { message: '', questions: [q], replace: [] };
  const a = el(), b = el();
  const first = flow.start(a, d);
  await new Promise((r) => setTimeout(r, 0));
  void flow.start(b, d);
  await first;
  assert.match(a.children[0].innerHTML, /새 요청으로 넘어갔어요/);
  assert.equal(b.children.length, 1); // 새 요청은 첫 질문을 띄웠다
});

// 포인터로 고른 벽·영역 "벽지 바꿔 줘": 칠할 곳·색이 하나뿐이면 묻지 않고, 탭 → 칠할 곳 → 벽지 → 색 차례로 칠한다
test('벽지 칠하기: 탭·칠할 곳·벽지·색 차례로 누르고 고른 곳·색으로 칠한다', async () => {
  const node = () => ({ innerHTML: '', className: '', style: {}, children: [], classList: { add() {}, remove() {} }, isConnected: false,
    setAttribute() {}, remove() {}, append(c) { this.children.push(c); }, insertAdjacentHTML(_, h) { this.innerHTML += h; }, querySelectorAll: () => [], querySelector: () => ({}) });
  globalThis.document.createElement = node;
  globalThis.document.body = node();
  globalThis.matchMedia = () => ({ matches: true }); // 움직임 줄이기: 커서는 바로 간다
  globalThis.addEventListener ??= () => {}; globalThis.removeEventListener ??= () => {};
  globalThis.innerWidth ??= 1024; globalThis.innerHeight ??= 768;
  const calls = [];
  const rec = (name, ret = null) => (...a) => { calls.push([name, ...a]); return ret; };
  const flow = agentFlow({
    openBot: () => {}, alive: () => true,
    finishTab: rec('finishTab', [1, 1]), openFinish: rec('openFinish'), placeChip: rec('placeChip'), pickPlace: rec('pickPlace'),
    kindTab: rec('kindTab', [2, 2]), showKind: rec('showKind'), swatch: rec('swatch', [3, 3]), paint: async (...a) => { calls.push(['paint', ...a]); },
  });
  const box = node();
  await flow.start(box, { action: 'paint', kind: 'wall', message: '거실 벽지를 칠할게요.', questions: [
    { key: 'place', question: '어디를 칠할까요?', one: '고른 곳', choices: [{ id: 'z_013', label: '거실', recommended: true }] },
    { key: 'tone', question: '벽지 색은요?', choices: [{ id: 'w1:#AEB9C2', finish_id: 'w1', hex: '#AEB9C2', label: '직물 더스티 블루', recommended: true }] },
  ] });
  assert.deepEqual(calls.map((c) => c[0]), ['finishTab', 'openFinish', 'placeChip', 'pickPlace', 'kindTab', 'showKind', 'swatch', 'paint']);
  assert.deepEqual(calls.at(-1), ['paint', 'w1', '#AEB9C2', 'z_013']);
  assert.deepEqual(calls.find((c) => c[0] === 'showKind'), ['showKind', 'wall']);
  assert.match(box.innerHTML, /고른 곳/);
  assert.match(box.innerHTML, /거실 벽지를 칠했어요/);
});

test('벽 하나는 색 칩을 눌렀을 때만 고른 벽 ID로 칠한다', async () => {
  const button = { dataset: { ag: '0' } };
  const box = { innerHTML: '', append(slot) { this.slot = slot; }, insertAdjacentHTML(_, h) { this.innerHTML += h; } };
  globalThis.document.createElement = () => ({ querySelectorAll: () => [button], querySelector: () => ({}) });
  const calls = [];
  const flow = agentFlow({ paintWall: (...args) => calls.push(args) });
  const pending = flow.start(box, { action: 'paint', wall_id: 'w5', message: '이 벽만 바꿀게요.', questions: [
    { key: 'tone', question: '이 벽을 어떤 색으로 바꿀까요?', choices: [
      { id: 'w1:#AB927C', finish_id: 'w1', hex: '#AB927C', label: '웜 베이지', recommended: true },
    ] },
  ] });
  assert.match(box.slot.innerHTML, /어떤 색/);
  assert.deepEqual(calls, []);
  button.onclick();
  await pending;
  assert.deepEqual(calls, [['w1', '#AB927C', 'w5']]);
  assert.match(box.innerHTML, /선택한 벽을 웜 베이지/);
});

// 포인터로 고른 벽 "#벽 냉장고를 포함한 맞춤장": 묻고(고를 게 하나면 바로) → 서버가 짠 안 → 커서가 설계 창에 장을 하나씩 놓고 판정을 본 뒤, 대화는 이어 간다
const cabNode = () => ({ innerHTML: '', className: '', style: {}, children: [], classList: { add() {}, remove() {} }, isConnected: false,
  setAttribute() {}, remove() {}, append(c) { this.children.push(c); }, insertAdjacentHTML(_, h) { this.innerHTML += h; },
  querySelector: () => null,
  // 칩 단추: innerHTML에서 data-cab 단추를 읽어 누를 수 있게 (한 번 읽은 단추는 같은 것을 돌려준다)
  querySelectorAll(sel) {
    if (sel !== '[data-cab]') return [];
    this.btns ??= [...this.innerHTML.matchAll(/<button[^>]*data-cab="([^"]+)"([^>]*)>([^<]*)/g)].map(([, cab, rest, text]) => ({
      text, dataset: { cab, ...Object.fromEntries([...rest.matchAll(/data-(\w+)="([^"]*)"/g)].map(([, k, v]) => [k, v])) } }));
    return this.btns;
  } });
const cabEnv = () => {
  globalThis.document.createElement = cabNode;
  globalThis.document.querySelectorAll = () => [];
  globalThis.document.body = cabNode();
  globalThis.matchMedia = () => ({ matches: true });
  globalThis.addEventListener ??= () => {}; globalThis.removeEventListener ??= () => {};
  globalThis.innerWidth ??= 1024; globalThis.innerHeight ??= 768;
};
const cabPlanOk = () => ({ wall_id: 'w5', room: 'kitchen', inward_xz: [3.6, 2], run_id: null, answers: { apps: ['G646'], fill: 'base_wall', finish: 'lightoak', at: 'left' },
  rows: { base: [{ preset: 'bay_fridge', app: { sku: 'G646' }, s_mm: 0 }, { preset: 'base_door', s_mm: 955 }], wall: [{ preset: 'wall_door', s_mm: 955 }] },
  spots: [{ tier: 'base', xz: [3.4, 1.9], y: 0.45, label: '냉장고 칸' }, { tier: 'base', xz: [2.6, 1.9], y: 0.45, label: '여닫이 하부장' },
    { tier: 'wall', xz: [2.6, 1.95], y: 1.95, label: '여닫이 상부장' }],
  summary: ['냉장고 칸 · 폭 955 mm · 맞아요'], message: '주방 쪽에 짰어요.', blockers: [],
  apps_info: [{ sku: 'G646', category: 'refrigerator', label: '냉장고' }] });
const cabDeps = (calls, plan, over = {}) => ({
  alive: () => true, openBot: () => {}, scroll: () => {},
  cabPlan: async (...a) => { calls.push(['cabPlan', ...a]); return typeof plan === 'function' ? plan() : plan; },
  wallScreen: (wid) => { calls.push(['wallScreen', wid]); return [10, 10]; },
  openPlan: async (p) => { calls.push(['openPlan', p.rows.base.length + p.rows.wall.length]); return true; },
  screenAt: (s) => { calls.push(['screenAt', s.label]); return [20, 20]; },
  stepPlan: (p) => { calls.push(['stepPlan', p.rows.base.length + p.rows.wall.length]); return true; },
  verdictBox: () => { calls.push(['verdictBox']); return [30, 30]; },
  planReady: async () => { calls.push(['planReady']); return true; },
  planBlock: () => null,
  setCab: (c) => calls.push(['setCab', c]),
  editing: () => true,
  ...over,
});

test('맞춤장 짜기: 답을 모아 짜고, 커서가 벽을 누른 뒤 장을 하나씩 놓고 판정을 보고, 대화는 이어 간다', async () => {
  cabEnv();
  const calls = [];
  const plan = cabPlanOk();
  const flow = agentFlow(cabDeps(calls, plan));
  const one = (key, c) => ({ key, question: key, choices: [{ ...c, recommended: true }] });
  const box = cabNode();
  await flow.start(box, { action: 'cabinet', step: 'ask', message: '주방 쪽 벽에 짤게요.',
    cab: { wall_id: 'w5', toward_xz: [3.5, 2], prompt: '#866c2 냉장고를 포함한 맞춤장', label: '벽', answers: { apps: [] } },
    options: { fill: one('fill', { id: 'base_wall', label: '하부장+상부장' }), finish: one('finish', { id: 'lightoak', label: '라이트 오크' }), more: [{ id: 'oven', label: '오븐' }] },
    questions: [
      one('model:refrigerator', { id: 'G646', sku: 'G646', label: '오브제 냉장고' }),
      one('more', { id: 'none', label: '없어요' }),
      { ...one('model:oven', { id: 'O1', sku: 'O1', label: '광파오븐' }), when: { more: ['oven'] } }, // 오븐을 안 골랐으니 묻지 않는다
      one('fill', { id: 'base_wall', label: '하부장+상부장' }), one('finish', { id: 'lightoak', label: '라이트 오크' }), one('at', { id: 'left', label: '왼쪽 끝' }),
    ] });
  const cp = calls.find((c) => c[0] === 'cabPlan');
  assert.deepEqual(cp.slice(1), ['w5', [3.5, 2], { apps: ['G646'], fill: 'base_wall', finish: 'lightoak', at: 'left' }]);
  // 벽을 누르면 빈 설계 창이 열리고, 장은 한 번에 뜨지 않고 하나씩 (자리를 누른 뒤) 늘어난다
  assert.deepEqual(calls.map((c) => c.join(':')), ['cabPlan:w5:3.5,2:[object Object]', 'wallScreen:w5', 'openPlan:0',
    'screenAt:냉장고 칸', 'stepPlan:1', 'screenAt:여닫이 하부장', 'stepPlan:2', 'screenAt:여닫이 상부장', 'stepPlan:3',
    'verdictBox', 'planReady', `setCab:${calls.find((c) => c[0] === 'setCab')[1]}`]);
  assert.deepEqual(calls.at(-1)[1], { wall_id: 'w5', toward_xz: [3.6, 2], label: '벽', prompt: '#866c2 냉장고를 포함한 맞춤장', answers: plan.answers });
  assert.doesNotMatch(box.innerHTML, /광파오븐/);
  assert.match(box.innerHTML, /\/5</); // 오븐 모델은 안 물어서 다섯 개
  const card = box.children.at(-1);
  assert.match(card.innerHTML, /냉장고 칸 · 폭 955 mm/);
  assert.match(card.innerHTML, /이대로 저장/);
  assert.match(card.innerHTML, /\+ 오븐/);
});

test('맞춤장: 놓아 본 안에 안 되는 칸이 있으면 저장 칩 없이 까닭을 말한다', async () => {
  cabEnv();
  const calls = [];
  const flow = agentFlow(cabDeps(calls, cabPlanOk(), { planBlock: () => '냉장고·김치냉장고장: 문이 옆 장에 걸려요' }));
  const box = cabNode();
  await flow.start(box, { action: 'cabinet', step: 'edit', message: '다시 짤게요.', cab: { wall_id: 'w5', toward_xz: [3.5, 2], prompt: '#866c2 맞춤장', answers: {} }, answers: { apps: ['G646'] } });
  const card = box.children.at(-1);
  assert.doesNotMatch(card.innerHTML, /이대로 저장/);
  assert.match(card.innerHTML, /아직 저장할 수 없어요/);
  assert.match(card.innerHTML, /문이 옆 장에 걸려요/);
});

test('맞춤장: 둘 자리가 없으면 설계 창을 열지 않고, 걸린 가구를 치우고 다시 짜거나 다른 벽을 고르게 한다', async () => {
  cabEnv();
  const calls = [];
  let n = 0;
  const stuck = { ...cabPlanOk(), rows: { base: [], wall: [] }, spots: [], summary: [], blocked: { code: 'overlaps_object' },
    message: '이 벽에는 냉장고 칸을 둘 자리가 없어요. 스캔한 가구와 겹쳐요.', blockers: [{ id: 'o2', label: '소파' }] };
  const flow = agentFlow(cabDeps(calls, () => (n++ ? cabPlanOk() : stuck), {
    clearObjects: async (ids) => calls.push(['clearObjects', ...ids]),
    otherWall: (text) => calls.push(['otherWall', text]),
  }));
  const box = cabNode();
  await flow.start(box, { action: 'cabinet', step: 'edit', message: '짤게요.', cab: { wall_id: 'w5', toward_xz: [3.5, 2], prompt: '#866c2 냉장고를 포함한 맞춤장', answers: {} }, answers: { apps: ['G646'] } });
  assert.ok(!calls.some((c) => c[0] === 'openPlan'), '자리가 없으면 설계 창을 열지 않는다');
  const card = box.children.at(-1);
  assert.match(card.innerHTML, /둘 자리가 없어요/);
  const btns = card.querySelectorAll('[data-cab]');
  assert.deepEqual(btns.map((b) => b.text), ['소파 치우고 다시 짜기', '다른 벽 고르기']);
  await btns[0].onclick();
  assert.deepEqual(calls.find((c) => c[0] === 'clearObjects'), ['clearObjects', 'o2']);
  assert.equal(calls.filter((c) => c[0] === 'cabPlan').length, 2); // 치운 뒤 같은 답으로 다시 짠다
  assert.ok(calls.some((c) => c[0] === 'openPlan'));
  const b2 = cabNode(); // 다른 벽 고르기: 포인터를 켜고 하던 말(번호 뺀)을 입력란에 남긴다
  await agentFlow(cabDeps([], stuck, { otherWall: (t) => calls.push(['otherWall', t]) })).start(b2, { action: 'cabinet', step: 'edit', message: '',
    cab: { wall_id: 'w5', toward_xz: [3.5, 2], prompt: '#866c2 냉장고를 포함한 맞춤장', answers: {} }, answers: {} });
  await b2.children.at(-1).querySelectorAll('[data-cab]').at(-1).onclick();
  assert.deepEqual(calls.at(-1), ['otherWall', '냉장고를 포함한 맞춤장']);
});

test('커서가 끝나면 대화창은 시작할 때 그대로: 계산 중에 X로 닫은 대화창은 다시 열지 않는다, 건너뛰기 손잡이는 뗀다', async () => {
  const addE = globalThis.addEventListener, removeE = globalThis.removeEventListener;
  try {
    for (const open of [true, false]) {
      cabEnv();
      const on = new Set();
      globalThis.addEventListener = (t, f) => on.add(`${t}:${f}`);
      globalThis.removeEventListener = (t, f) => on.delete(`${t}:${f}`);
      let isOpen = open;
      const opens = [];
      const flow = agentFlow(cabDeps([], cabPlanOk(), { botOpen: () => isOpen, openBot: (o) => { isOpen = o; opens.push(o); } }));
      await flow.start(cabNode(), { action: 'cabinet', step: 'edit', message: '다시 짤게요.', cab: { wall_id: 'w5', toward_xz: [3.5, 2], prompt: '#866c2 맞춤장', answers: {} }, answers: { apps: ['G646'] } });
      assert.equal(isOpen, open, open ? '열려 있던 대화창은 다시 연다' : '닫아 둔 대화창은 닫힌 채로');
      assert.equal(opens[0], false, '커서가 움직이는 동안은 닫는다');
      assert.equal(on.size, 0, '건너뛰기 손잡이가 남지 않는다');
    }
  } finally { globalThis.addEventListener = addE; globalThis.removeEventListener = removeE; }
});

test('커서 여러 개: 이름표가 따로, 근거는 둘째 줄, 화면을 누르면 모두 건너뛴다, 대화창을 열어 둔 채로도 (12-22 지예)', async () => {
  const addE = globalThis.addEventListener, removeE = globalThis.removeEventListener;
  try {
    cabEnv();
    const on = new Map();
    globalThis.addEventListener = (t, f) => on.set(t, f);
    globalThis.removeEventListener = (t) => on.delete(t);
    const opens = [];
    let got = null;
    await cursorRun({ openBot: (o) => opens.push(o), botOpen: () => true }, async (cs) => {
      got = cs;
      cs[0].say('싱크 하부장 2/6', '인덕션 1.4 m (작업 삼각형 한 변 1.2~2.7 m)');
      on.get('pointerdown')({ type: 'pointerdown', stopPropagation() {}, preventDefault() {} });
    }, { names: ['하부장', '상부장'], keepBot: true });
    assert.deepEqual(got.map((c) => c.name), ['하부장', '상부장']);
    assert.ok(got.every((c) => c.skipped));
    assert.equal(got[0].why, '인덕션 1.4 m (작업 삼각형 한 변 1.2~2.7 m)');
    assert.ok(!opens.includes(false), '대화창을 닫지 않는다');
    assert.equal(on.size, 0);
  } finally { globalThis.addEventListener = addE; globalThis.removeEventListener = removeE; }
});
