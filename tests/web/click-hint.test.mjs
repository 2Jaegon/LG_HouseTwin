import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// 가구·제품은 누르면 고르기만 하고, 옮기기는 끌거나 '이동' 버튼으로 한다.
// 안내 글이 예전처럼 '누르면 집어 든다'고 하면 고객이 헷갈린다.
const source = fs.readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8');

test('안내 글에 누르면 집어 든다는 말이 남아 있지 않다', () => {
  assert.doesNotMatch(source, /누르면 집어 들/);
  assert.doesNotMatch(source, /다시 누르면 내려놔요/);
});

test('스캔 가구 패널은 끌기와 이동 버튼으로 옮긴다고 알려 준다', () => {
  assert.match(source, /끌거나 '이동'을 눌러 옮겨요/);
});
