// 맞춤장 '안쪽' 탭과 '치수' 탭 그림 (지예 12-19)
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.document = { getElementById: () => null };
globalThis.window = { LGB_API: '' };
const { cabInnerHtml, outerFigHtml } = await import('../../apps/web/js/cabinnerpanel.js');
const { cabPanelHtml } = await import('../../apps/web/js/kitchen.js');

const cab = (kind, parts = {}, o = { w: 800, h: 700, d: 350 }) => ({ kind, mode: 'new', outer_mm: o, finish: {}, parts: { side_l: 18, side_r: 18, back: 9, ...parts } });
const open = cab('wall', { shelves: 2, doors: 2, style: 'open' });
const count = (html, re) => [...html.matchAll(re)].length;

test('칸마다 누를 자리가 있고 고른 칸 치수를 고치는 칸이 셋', () => {
  const html = cabInnerHtml(open, { line: 0, cell: 1 });
  assert.equal(count(html, /data-ci-cell="/g), 3);
  assert.match(html, /data-ci-cell="0-1"[^>]*aria-pressed="true"/);
  for (const a of ['w', 'h', 'd']) assert.match(html, new RegExp(`data-ci-mm="${a}"`));
  assert.match(html, /aria-label="칸 높이 \(mm\)"/);
});

test('없는 칸을 고르고 있었으면 첫 칸으로', () => {
  assert.match(cabInnerHtml(open, { line: 4, cell: 9 }), /data-ci-cell="0-0"[^>]*aria-pressed="true"/);
});

test('한 줄뿐이면 너비는 장 너비를 따라가서 고칠 수 없다', () => {
  assert.match(cabInnerHtml(open, {}), /data-ci-mm="w"[^>]*disabled/);
  assert.doesNotMatch(cabInnerHtml(open, {}), /data-ci-mm="h"[^>]*disabled/);
});

test('나눌 자리가 여럿이면 자리를 고른다', () => {
  const tall = cab('tall', { style: 'homecafe', shelves: 4, toe_kick: 100, niche_y: 900, niche_h: 600 }, { w: 800, h: 2300, d: 600 });
  assert.deepEqual([...cabInnerHtml(tall, {}).matchAll(/data-ci-region="(\w+)"/g)].map((m) => m[1]), ['up', 'niche', 'low']);
  assert.equal(count(cabInnerHtml(open, {}), /data-ci-region/g), 0);
});

test("안쪽 탭은 나눌 수 있는 장에만, 선반·서랍 개수 칸은 안쪽 탭으로 옮겼다", () => {
  const html = (c) => cabPanelHtml({ x: { placement_id: 'c', cab: c }, kind: { label: '장' }, finishes: {}, page: 'inner' });
  assert.match(html(open), /data-pane-tab="inner"[^>]*aria-selected="true"/);
  assert.doesNotMatch(html(open), /data-p-shelves/);
  assert.doesNotMatch(html(cab('dishwasher')), /data-pane-tab="inner"/);
});

test('치수 탭은 그림 둘레에 너비·높이·깊이', () => {
  const html = outerFigHtml(open);
  for (const a of ['w', 'h', 'd']) assert.match(html, new RegExp(`data-o${a}`));
  assert.match(html, /너비[\s\S]*<svg[\s\S]*높이[\s\S]*깊이/);
});

// 3D 축 손잡이로 칸 치수 고치기 (지예 12-22: 장 안쪽은 X·Y·Z 축을 끌어서)
const { innerAxes, innerAxisEdit, innerBox } = await import('../../apps/web/js/cabinnerpanel.js');
const { cells: cellsOf, linesOf: linesOf2, regions: regionsOf } = await import('../../apps/web/js/cabinner.js');

test('축 손잡이: 장을 따라가는 축(칸이 하나)은 없고, 나머지는 지금 값·범위·움직이는 쪽을 준다', () => {
  const ax = innerAxes(open, { id: 'c', line: 0, cell: 1 });
  assert.equal(ax.w, null); // 세로 줄이 하나라 너비는 장 너비를 따라간다
  assert.ok(ax.h && ax.d);
  const c = cellsOf(regionsOf(open).main, linesOf2(open, 'main', regionsOf(open).main)).find((q) => q.line === 0 && q.cell === 1);
  assert.equal(ax.h.mm, Math.round(c.h));
  assert.equal(ax.d.mm, Math.round(c.d));
  assert.deepEqual(ax.h.dir, [0, -1, 0]); // 선반 칸은 위에서부터 쌓여 높이를 키우면 밑면이 내려간다
  assert.deepEqual(ax.d.dir, [0, 0, -1]); // 깊이는 앞에서부터: 키우면 뒷면이 뒤로 간다
  assert.ok(ax.h.min >= 50 && ax.h.max > ax.h.mm);
  const b = innerBox(open, { line: 0, cell: 1 });
  assert.equal(ax.h.at[1], b[1]); // 손잡이는 움직이는 면에 붙는다
  assert.equal(ax.d.at[2], b[2]);
});

test('축 손잡이: 가로 칸이 둘이면 너비도 끈다 (오른쪽 면이 움직인다)', () => {
  const two = { ...open, parts: { ...open.parts, inner: { main: [{ mm: null, cells: [{ mm: null }] }, { mm: null, cells: [{ mm: null }] }] } } };
  const ax = innerAxes(two, { line: 0, cell: 0 });
  assert.ok(ax.w);
  assert.deepEqual(ax.w.dir, [1, 0, 0]);
  assert.equal(ax.w.at[0], innerBox(two, { line: 0, cell: 0 })[3]);
});

test('축 끌기 값은 숫자 칸에 넣은 것과 같고, 범위 밖이면 끝 값으로 붙는다', () => {
  const st = { line: 0, cell: 1 }, ax = innerAxes(open, st);
  const inner = innerAxisEdit(open, st, 'h', ax.h.mm + 40);
  const after = innerAxes({ ...open, parts: { ...open.parts, inner } }, st);
  assert.equal(after.h.mm, ax.h.mm + 40);
  const big = innerAxisEdit(open, st, 'h', 99999), small = innerAxisEdit(open, st, 'h', 1);
  assert.equal(innerAxes({ ...open, parts: { ...open.parts, inner: big } }, st).h.mm, ax.h.max);
  assert.equal(innerAxes({ ...open, parts: { ...open.parts, inner: small } }, st).h.mm, 50);
  assert.equal(innerAxisEdit(open, st, 'w', 300), null); // 따라가는 축은 못 바꾼다
  const deep = innerAxisEdit(open, st, 'd', ax.d.mm - 100);
  assert.equal(innerAxes({ ...open, parts: { ...open.parts, inner: deep } }, st).d.mm, ax.d.mm - 100);
});

test('안쪽 칸 치수 칸은 장·자리·칸별로 처음 값을 기억할 범위를 단다', () => {
  assert.match(cabInnerHtml(open, { id: 'c9', line: 0, cell: 1 }), /class="ci-fields"[^>]*data-orig="cab:c9:in:main:0-1"/);
});
