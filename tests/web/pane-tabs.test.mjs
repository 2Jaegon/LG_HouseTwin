// 판 하나에 기능이 여럿이면 창·문 카드처럼 위에 탭으로 나눈다 (지예 12-17, ui-rules.md 12장)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { paneTabs, paneAttr, wirePaneTabs } from '../../apps/web/js/panetabs.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const remodel = read('../../apps/web/js/remodel.js');

test('탭 줄: 고른 탭만 눌림, 설명은 title로', () => {
  const html = paneTabs('벽 고치기', [['size', '크기', '테두리를 끌어 "길이"를'], ['move', '옮기기']], 'move');
  assert.match(html, /role="tablist" aria-label="벽 고치기"/);
  assert.match(html, /style="--n:2"/);
  assert.match(html, /data-pane-tab="move" class="on" aria-selected="true"/);
  assert.match(html, /data-pane-tab="size" class="" aria-selected="false" title="테두리를 끌어 &quot;길이&quot;를"/);
  assert.equal(paneAttr('size', 'move'), 'data-pane="size" hidden');
  assert.equal(paneAttr('move', 'move'), 'data-pane="move"');
});

test('탭을 누르면 그 칸만 보이고 고른 탭을 알려 준다', () => {
  const el = (d) => ({ dataset: d, hidden: false, cls: new Set(), attrs: {},
    classList: { toggle(c, on) { on ? this.o.cls.add(c) : this.o.cls.delete(c); } },
    setAttribute(k, v) { this.attrs[k] = v; } });
  const tabs = [el({ paneTab: 'a' }), el({ paneTab: 'b' })].map((t) => (t.classList.o = t, t));
  const panes = [el({ pane: 'a' }), el({ pane: 'b' })];
  const box = { querySelectorAll: (s) => (s === '[data-pane-tab]' ? tabs : s === '[data-pane]' ? panes : []) };
  let picked = null;
  wirePaneTabs(box, (k) => (picked = k));
  tabs[1].onclick();
  assert.equal(picked, 'b');
  assert.deepEqual(panes.map((p) => p.hidden), [true, false]);
  assert.deepEqual(tabs.map((t) => t.attrs['aria-selected']), ['false', 'true']);
  assert.ok(tabs[1].cls.has('on') && !tabs[0].cls.has('on'));
});

const block = (from, to) => remodel.slice(remodel.indexOf(from), remodel.indexOf(to, remodel.indexOf(from)));

test('벽 고치기 카드는 크기·옮기기·철거 탭이고 설명 문단이 없다', () => {
  const b = block('<p class="wm-meta">', 'const $ = (id)');
  assert.match(b, /paneTabs\("벽 고치기"/);
  for (const k of ['size', 'move', 'remove']) assert.match(b, new RegExp(`paneAttr\\("${k}"`));
  assert.doesNotMatch(b, /<p class="hint-sm">[^<$]/, '설명 문단은 탭 title로 옮긴다');
});

test('창·문 카드: 고른 창·문이 있으면 넣기도 탭, 설명 문단이 없다', () => {
  const b = block('const opCard = (box) =>', 'moveWallHandlers = {');
  assert.match(b, /\["add", "더 넣기"/);
  assert.doesNotMatch(b, /<p class="hint-sm">[^<$]/);
});

test('고른 제품 판: 판정·자리 실측·문 열기를 탭으로', () => {
  const b = block('const fv = familyOf(x.sku)?.variants', 'box.querySelector("#inspDetail").onclick');
  assert.match(b, /paneTabs\("고른 제품"/);
  for (const k of ['fit', 'site']) assert.match(b, new RegExp(`paneAttr\\("${k}"`));
});

test('도면·실측 창: 도면과 벽 길이 재기를 탭으로, 머리 설명 문단 없음', () => {
  const b = block('<section class="extra-pop"', '</section>');
  assert.match(b, /paneTabs\("도면·실측"/);
  assert.doesNotMatch(b, /<p class="hint-sm">[^<$]/);
});

test('3D 위 안내 한 줄은 짧게 (40자 안)', () => {
  for (const k of ['OP_HINT', 'ARM_HINT', 'PICKED_HINT']) {
    const m = remodel.match(new RegExp(`const ${k} = "([^"]+)"`));
    assert.ok(m, k);
    assert.ok(m[1].length <= 40, `${k}: ${m[1].length}자 "${m[1]}"`);
  }
});
