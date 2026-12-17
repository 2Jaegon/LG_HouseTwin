import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// 왼쪽 판(휴대폰은 아래 시트) 오른쪽 위 접기 단추(‹)가 머리 글자를 덮지 않게 (12-18 지예: '도면 윤곽 기준'이 단추 밑에 깔림).
// 머리가 따로 없는 판(도면에서 만든 가구·스캔된 가구)은 맨 위 판정 띠가 머리 노릇을 한다.
// 실제 겹침은 tests/e2e/dock_head.js로 창 폭·판마다 잰다.
const redesign = fs.readFileSync(new URL('../../apps/web/redesign.css', import.meta.url), 'utf8');
const rule = (sel) => {
  const i = redesign.indexOf(sel);
  assert.ok(i >= 0, `규칙 없음: ${sel}`);
  return redesign.slice(i, redesign.indexOf('}', i));
};

test('desktop dock: verdict strip is a 60px head that leaves room for the fold button', () => {
  const r = rule('.studio:not(.app, .walking, .run-on):is(.wall-sel, .alt-sel, .cab-sel, .laundry-sel) .side #insp > .verdict-strip:first-child');
  assert.match(r, /min-height: 60px/);
  assert.match(r, /padding: 8px 60px 8px 16px/); // 접기 단추: 칸 오른쪽 16px 안쪽 36px
});

test('phone sheet: verdict strip head leaves room for the 44px fold button', () => {
  const r = rule('.studio.app:is(.wall-sel, .alt-sel, .cab-sel, .laundry-sel) .side #insp > .verdict-strip:first-child');
  assert.match(r, /min-height: 60px/);
  assert.match(r, /padding: 8px 64px 8px 16px/); // 접기 단추: 오른쪽 12px 안쪽 44px
});
