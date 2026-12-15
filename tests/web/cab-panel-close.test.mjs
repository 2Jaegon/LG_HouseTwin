import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// 장 편집 판의 닫기도 다른 판처럼 머리 줄 X(insp-close)라야 판 접기 단추와 겹치지 않는다 (12-15, 1024px에서 '닫기'가 '닫'으로 잘림)
// kitchen.js는 불러올 때 document를 써서 소스를 읽어 본다
test('cabinet panel close button uses the shared header close style', () => {
  const src = fs.readFileSync(new URL('../../apps/web/js/kitchen.js', import.meta.url), 'utf8');
  const btn = src.match(/<button[^>]*id="inspClose"[^>]*>/)[0];
  assert.match(btn, /class="[^"]*\binsp-close\b/);
});