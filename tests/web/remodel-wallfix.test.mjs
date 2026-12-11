// 지예: 위 '벽 고치기'를 누르면 2D 평면도 편집으로 넘어간다. 3D 그대로 고치는 게 기본이고, 원하면 평면도로 바꿔 고친다.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const src = fs.readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const line = (needle) => src.split('\n').find((l) => l.includes(needle)) || '';

test("위 '벽 고치기'는 3D 벽 고치기를 켜고 끈다 (평면도 편집을 바로 열지 않는다)", () => {
  const click = line('getElementById("wallFixBtn").onclick');
  assert.match(click, /moveWallHandlers\.set\(/);
  assert.doesNotMatch(click, /openWallCheck/);
});

test("벽 카드에 '평면도에서 고치기'가 있고 그게 평면도 편집을 연다", () => {
  assert.match(src, /id="wmPlan"[^>]*>평면도에서 고치기</);
  const open = src.slice(src.indexOf('const openPlanEdit = '), src.indexOf('const openPlanEdit = ') + 300);
  assert.match(open, /openWallCheck\(/);
});

test("'벽 고치기' 버튼은 스캔 집에서도 보인다 (3D 옮기기·높이는 스캔 벽도 된다)", () => {
  assert.doesNotMatch(line('id="wallFixBtn"'), /\shidden>/);
});
