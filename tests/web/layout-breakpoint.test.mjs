import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const remodel = read('../../apps/web/js/remodel.js');
const redesign = read('../../apps/web/redesign.css');

test('휴대폰 배치 기준(APP_MAX_W)과 PC 판 미디어쿼리 시작 폭이 맞물린다', () => {
  const max = Number(remodel.match(/const APP_MAX_W = (\d+);/)[1]);
  // 편집기(.studio) 판만 본다. 첫 화면(body[data-route="home"])은 따로 761px를 쓴다
  const mins = [...redesign.matchAll(/@media \(min-width: (\d+)px\) \{([^@]{0,600})/g)].filter((m) => m[2].includes('.studio')).map((m) => Number(m[1]));
  assert.ok(mins.length > 0);
  // 사이가 비면 휴대폰 틀도 PC 판도 아닌 폭이 생긴다 (예전 901~1100px)
  for (const n of mins) assert.equal(n, max + 1, `min-width ${n}px는 ${max + 1}px여야 해요`);
});

test('시트 높이는 바뀔 때만 3D에 알린다 (viewer API를 부르면 쉬던 3D가 깨어난다)', () => {
  const block = remodel.slice(remodel.indexOf('setBottomInset') - 400, remodel.indexOf('setBottomInset') + 400);
  assert.match(block, /if \(px !== shown\)/);
  assert.doesNotMatch(remodel, /viewer\.setBottomInset\?\.\(cover\)/);
});
