// 하우니가 직접 하기: 질문 카드(추천 하나·알아서 해 줘)와 커서 단계 차례
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
globalThis.window ??= {};
const { recommended, questionHtml, runSteps, agentFlow } = await import('../../apps/web/js/hauniact.js');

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
