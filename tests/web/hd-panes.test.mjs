// 하우니와 설계하기 판도 위에 탭으로 나눈다: 공간 / 가전 / 설계 조건 / 미리보기 (지예 12-17, ui-rules.md 12장)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { HD_TABS, hdPaneOf, hdPick, isTip } from '../../apps/web/js/hdpanes.js';
import { revealPane } from '../../apps/web/js/panetabs.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('탭 이름과 순서', () => {
  assert.deepEqual(HD_TABS.map(([k, t]) => [k, t]), [['space', '공간'], ['apps', '가전'], ['wish', '설계 조건'], ['preview', '미리보기']]);
});

test('단계 칸마다 들어갈 탭', () => {
  assert.equal(hdPaneOf({ section: 'location' }), 'space');
  assert.equal(hdPaneOf({ section: 'appliances' }), 'apps');
  assert.equal(hdPaneOf({ section: 'model-picker' }), 'apps');
  assert.equal(hdPaneOf({ section: 'site' }), 'wish');
  assert.equal(hdPaneOf({ section: 'reference' }), 'wish');
  assert.equal(hdPaneOf({ section: 'wishes' }), 'wish');
  assert.equal(hdPaneOf({ section: 'design-style' }), 'wish');
  assert.equal(hdPaneOf({ section: 'design-profiles' }), 'wish');
  assert.equal(hdPaneOf({ section: 'area-finishes' }), 'wish');
  assert.equal(hdPaneOf({ section: 'interests' }), 'wish');
  assert.equal(hdPaneOf({ section: 'results' }), 'preview');
  // 이름 없는 칸: 미리보기·적용 칸, 가전 없이 가구 고르기 칸, 그 밖은 앞 칸을 따른다
  assert.equal(hdPaneOf({ preview: true }, 'wish'), 'preview');
  assert.equal(hdPaneOf({ browse: true }, 'space'), 'apps');
  assert.equal(hdPaneOf({}, 'wish'), 'wish');
  assert.equal(hdPaneOf({}), 'space');
});

test('처음 보이는 탭: 고른 탭 > 공간 안 정했으면 공간 > 공간 다음 탭', () => {
  assert.equal(hdPick(['space', 'apps', 'wish'], 'wish', true), 'wish');
  assert.equal(hdPick(['space', 'apps'], 'preview', true), 'apps');
  assert.equal(hdPick(['space', 'apps', 'wish'], null, false), 'space');
  assert.equal(hdPick(['space', 'wish'], null, true), 'wish');
  assert.equal(hdPick(['space'], null, true), 'space');
});

test('설명 문장은 title로 옮기고 숫자·상태 글은 둔다', () => {
  assert.ok(isTip('도면에서 영역을 눌러도 고를 수 있어요. 한 번에 한 영역만 설계해요.'));
  assert.ok(isTip('미리보기는 집을 바꾸지 않아요. \'이 안 적용\'을 눌러야 바뀌어요.'));
  assert.ok(!isTip('이 공간에 놓은 가전은 없어요'));
  assert.ok(!isTip('가전을 선택하면 배치안을 만들 수 있어요.'));
  assert.ok(!isTip('공간을 고르면 그 공간의 크기·설치 방식에 맞춰 추천해요.'));
  assert.ok(!isTip('주방 영역을 읽는 중…'));
  assert.ok(!isTip('2,156 × 3,022 mm · 1.71평'));
});

test('숨은 탭 안 칸으로 보낼 때는 그 탭을 먼저 연다', () => {
  let clicked = null;
  const tab = { click: () => (clicked = 'apps') };
  const root = { parentElement: null, querySelector: (s) => (s === '[data-pane-tab="apps"]' ? tab : null) };
  const pane = { hidden: true, dataset: { pane: 'apps' }, parentElement: root };
  const el = { closest: () => pane };
  revealPane(el);
  assert.equal(clicked, 'apps');
  clicked = null; pane.hidden = false; revealPane(el);
  assert.equal(clicked, null);
});

test('하우니 판을 그릴 때 탭을 붙이고, 칸으로 보내는 곳은 탭을 연다', () => {
  const wallrun = read('../../apps/web/js/wallrun.js');
  const remodel = read('../../apps/web/js/remodel.js');
  assert.match(wallrun, /import \{ hauniPanes \} from "\.\/hdpanes\.js"/);
  const panes = read('../../apps/web/js/hdpanes.js');
  const styles = read('../../apps/web/redesign.css');
  assert.match(panes, /pfl\.after\(footer\)/);
  assert.match(panes, /kids\.push\(\[footer, "wish"\]\)/);
  assert.match(styles, /run-ed:not\(\.folded\) > \[data-panel-section="furniture-review"\] \{\s*position: sticky; bottom: 0/);
  assert.match(wallrun, /if \(st\.flow\?\.hauni\) hauniPanes\(mount, st, tab=>\{/);
  assert.match(wallrun, /revealPane\(mount\.querySelector\('\[data-panel-section="appliances"\]'\)\)/);
  assert.match(remodel, /revealPane\(detail\)/);
});
