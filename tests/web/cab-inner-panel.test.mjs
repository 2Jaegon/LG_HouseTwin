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
