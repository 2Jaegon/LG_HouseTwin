// 고치기 칸마다 처음 값 보여 주기 (지예 12-22: 모든 수정하기에 고치기 전 수치를)
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document = { getElementById: () => null };
globalThis.window = { LGB_API: '' };
const mem = new Map();
globalThis.localStorage = { getItem: (k) => mem.get(k) ?? null, setItem: (k, v) => mem.set(k, String(v)) };
globalThis.location = { hash: '#/c/p1' };
const { fieldOf, remember, origOf, wasLabel, resetOrig } = await import('../../apps/web/js/origval.js');

test('칸 이름은 첫 data-* 속성 (data-orig는 빼고), 없으면 id·aria-label', () => {
  assert.equal(fieldOf([['type', 'number'], ['data-ci-mm', 'w']]), 'ci-mm=w');
  assert.equal(fieldOf([['data-ow', '']]), 'ow');
  assert.equal(fieldOf([['id', 'wmCeil']]), '#wmCeil');
  assert.equal(fieldOf([['aria-label', '가구원 수']]), '@가구원 수');
  assert.equal(fieldOf([['class', 'x']]), null);
});

test('처음 본 값만 기억한다: 고친 뒤 다시 그려도 원래 값은 그대로', () => {
  resetOrig();
  assert.equal(remember('cab:a', 'ow', '600'), 600);
  assert.equal(remember('cab:a', 'ow', '650'), 600);
  assert.equal(origOf('cab:a', 'ow'), 600);
  assert.equal(origOf('cab:b', 'ow'), null);
});

test('빈 값은 처음 값으로 치지 않는다 (나중에 값이 들어오면 그때)', () => {
  resetOrig();
  assert.equal(remember('ceil', '#wmCeil', ''), null);
  assert.equal(remember('ceil', '#wmCeil', '2400'), 2400);
});

test('다른 집이면 따로 기억한다', () => {
  resetOrig();
  remember('wall:w1', 'wsn=h', '2400');
  globalThis.location.hash = '#/c/p2/x';
  assert.equal(origOf('wall:w1', 'wsn=h'), null);
  globalThis.location.hash = '#/c/p1';
  assert.equal(origOf('wall:w1', 'wsn=h'), 2400);
});

test('새로 고쳐도 남는다 (localStorage)', async () => {
  resetOrig();
  remember('op:o1', 'endmm=w', '900');
  const again = await import('../../apps/web/js/origval.js?again');
  assert.equal(again.origOf('op:o1', 'endmm=w'), 900);
});

test('표시: 그대로면 "원래 600", 바뀌면 "원래 600 → 650"', () => {
  assert.deepEqual(wasLabel(600, '600'), { text: '원래 600', changed: false });
  assert.deepEqual(wasLabel(1200, '1250'), { text: '원래 1,200 → 1,250', changed: true });
  assert.deepEqual(wasLabel(600, ''), { text: '원래 600 → 비움', changed: true });
  assert.equal(wasLabel(null, '600'), null);
});

test('고치기 판마다 처음 값을 기억할 범위를 단다', async () => {
  const { cabPanelHtml } = await import('../../apps/web/js/kitchen.js');
  const cab = { kind: 'wall', mode: 'new', outer_mm: { w: 800, h: 700, d: 350 }, finish: {}, parts: { side_l: 18, side_r: 18, back: 9, shelves: 1, doors: 2, style: 'open' } };
  assert.match(cabPanelHtml({ x: { placement_id: 'c7', cab }, kind: { label: '장' }, finishes: {}, page: 'size' }), /class="cab-panel" data-orig="cab:c7"/);
});
