// 맞춤장 안쪽 칸 고치기 (지예 12-19): 칸 수·칸 치수를 바꿔도 장 바깥 크기는 그대로, 넣은 숫자는 그대로 들어간다
import test from 'node:test';
import assert from 'node:assert/strict';
import { cells, cfgDiff, evenly, linesOf, maxCount, maxSize, regions, setCount, setDepth, setSize, withLines } from '../../apps/web/js/cabinner.js';
import { layout } from '../../apps/web/js/cabinet.js';

const wall = (inner, o = {}) => ({ kind: 'wall', outer_mm: { w: 800, h: 700, d: 350, ...o }, finish: {},
  parts: { side_l: 18, side_r: 18, back: 9, shelves: 2, doors: 2, style: 'open', ...(inner ? { inner } : {}) } });
const main = (cab) => { const r = regions(cab).main; return { r, lines: linesOf(cab, 'main', r) }; };
const sizes = (r, lines, k) => cells(r, lines).map((c) => Math.round(c[k] * 10) / 10);
const near = (a, b) => assert.ok(Math.abs(a - b) < 0.2, `${a} ${b}`);

test('칸 수를 바꾸면 고르게 나뉘고 그림에 선반이 그만큼 생긴다', () => {
  const cab = wall(), { r, lines } = main(cab);
  const five = setCount(r, lines, 5, 0);
  assert.equal(new Set(sizes(r, five, 'h')).size, 1);
  const p = layout({ ...cab, parts: { ...cab.parts, inner: withLines(cab, 'main', five) } }).parts;
  assert.equal(p.filter((q) => q.role === 'shelf').length, 4);
  assert.equal(lines[0].cells.length, 3); // 받은 것은 그대로
});

test('세로 줄을 늘리면 같은 선반으로 나뉜 줄이 하나 더 생긴다', () => {
  const { r, lines } = main(wall());
  const two = setCount(r, lines, 2);
  assert.deepEqual(two.map((q) => q.cells.length), [3, 3]);
  assert.deepEqual(sizes(r, two, 'w'), Array(6).fill(373));
});

test('한 칸 높이를 정하면 나머지가 남는 만큼 나눠 갖는다', () => {
  const { r, lines } = main(wall());
  const h = sizes(r, setSize(r, lines, 300, 0, 0), 'h');
  assert.equal(h[0], 300); near(h[1], (628 - 300) / 2); assert.equal(h[1], h[2]);
});

test('모든 칸을 정해 둔 뒤 하나를 바꾸면 다음 칸이 나머지를 받는다', () => {
  const { r, lines } = main(wall());
  let l = setSize(r, lines, 300, 0, 0);
  l = setSize(r, l, 200, 1, 0);
  l = setSize(r, l, 150, 2, 0); // 300 + 200 + 150 > 628
  const h = sizes(r, l, 'h');
  assert.equal(h[2], 150); assert.equal(h[1], 200); near(h[0], 278);
});

test('들어갈 수 없는 치수는 받지 않고, 가장 큰 값까지는 받는다', () => {
  const { r, lines } = main(wall()), max = maxSize(r, lines, 0);
  assert.equal(setSize(r, lines, max + 1, 0, 0), null);
  assert.equal(setSize(r, lines, 20, 0, 0), null);
  assert.equal(sizes(r, setSize(r, lines, max, 0, 0), 'h')[0], max);
});

test('비우면 다시 고르게', () => {
  const { r, lines } = main(wall());
  assert.equal(new Set(sizes(r, setSize(r, setSize(r, lines, 300, 0, 0), null, 0, 0), 'h')).size, 1);
});

test('칸 깊이는 앞에서부터, 끝까지면 값을 남기지 않는다', () => {
  const { r, lines } = main(wall());
  const l = setDepth(r, lines, 200, 0, 1);
  assert.deepEqual(sizes(r, l, 'd')[1], 200);
  assert.equal('d' in setDepth(r, l, 318, 0, 1)[0].cells[1], false);
  assert.equal(setDepth(r, l, 900, 0, 1), null);
});

test('장이 작아져 줄여 그리던 칸은 고칠 때 지금 보이는 치수로 굳는다', () => {
  const inner = { main: [{ mm: 500, cells: [{ mm: 250 }, { mm: 250 }, { mm: null }] }, { mm: null, cells: [{ mm: null }] }] };
  const { r, lines } = main(wall(inner, { w: 400, h: 400 }));
  const out = setCount(r, lines, 2, 1);
  for (const line of [null, 0, 1]) {
    const it = line == null ? out : out[line].cells, total = line == null ? r.box[3] - r.box[0] : r.box[4] - r.box[1];
    assert.ok(it.reduce((a, q) => a + (q.mm || 0), 0) + 18 * (it.length - 1) <= total);
  }
});

test('좁은 장은 칸 수가 50 mm에서 멈춘다', () => {
  const { r, lines } = main(wall(null, { w: 200 }));
  assert.equal(maxCount(r, lines), 2);
  assert.equal(setCount(r, lines, 6).length, 2);
});

test('아일랜드 뒤쪽 서랍은 뒤에서 본 순서', () => {
  const cab = { kind: 'island_storage', outer_mm: { w: 1200, h: 900, d: 900 }, finish: {}, parts: { counter: 30, toe_kick: 100, storage: 'both', drawers: 2 } };
  const b = layout(cab).parts.filter((p) => /^b\d_drawer1$/.test(p.name));
  assert.equal(b.length, 2);
  assert.ok(b.find((p) => p.name === 'b1_drawer1').box[0] > b.find((p) => p.name === 'b2_drawer1').box[0]);
});

test('양쪽 서랍 아일랜드는 앞뒤 서랍이 속에서 겹치지 않게 깊이를 반씩 나눈다', () => {
  const cab = { kind: 'island_storage', outer_mm: { w: 1200, h: 900, d: 900 }, finish: {}, parts: { counter: 30, toe_kick: 100, storage: 'both', drawers: 2 } };
  const { front, back } = regions(cab);
  assert.equal(front.box[2], 0); assert.equal(back.box[5], 0);
  assert.equal(front.box[5], -back.box[2]);
  const one = regions({ ...cab, parts: { ...cab.parts, storage: 'front' } }).front;
  assert.ok(one.box[5] - one.box[2] > front.box[5] - front.box[2], '한쪽만이면 끝까지');
});

test('고르게 나누기는 장을 줄인 뒤에도 들어가는 칸 수로만 나눈다', () => {
  const cab = wall({ main: [{ mm: null, cells: Array.from({ length: 9 }, () => ({ mm: null })) }] }, { h: 500 });
  const { r, lines } = main(cab), even = evenly(r, lines);
  assert.ok(cells(r, even).every((c) => c.h >= 50), '50 mm보다 좁은 칸이 없다');
  assert.ok(even[0].cells.length > 1);
});

test('세트를 저장한 뒤 되돌리면 그때와 달라진 설정만 적어 보낸다', () => {
  const keys = ['kind', 'outer_mm', 'parts'], inner = { main: [{ mm: null, cells: [{ mm: null }] }] };
  const was = { kind: 'wall', outer_mm: { w: 800, h: 700 }, parts: { shelves: 2 } };
  assert.deepEqual(cfgDiff(was, { kind: 'wall', outer_mm: { h: 700, w: 800 }, parts: { shelves: 2 } }, keys), {}, '같으면 아무것도 안 적는다');
  assert.deepEqual(cfgDiff(was, { ...was, parts: { shelves: 2, inner } }, keys), { parts: { shelves: 2, inner: {} } }, '나누기 전이었으면 비운 값');
  assert.deepEqual(cfgDiff(was, { ...was, outer_mm: { w: 600, h: 700 } }, keys), { outer_mm: { w: 800, h: 700 } }, '바깥 크기도 그때대로');
  assert.deepEqual(cfgDiff(was, { ...was, parts: { shelves: 1 } }, keys, { parts: { inner } }), { parts: { shelves: 2, inner } }, '그때 이미 고쳐 둔 값이 먼저');
});
