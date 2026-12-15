import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// 휴대폰에서 고른 것의 도구 막대(이동·회전·복사·고정) 위에 하우니 말풍선 팁이 겹쳐 단추 이름을 가렸다 (12-15)
test('phone layout hides the Hauni tip while the selection action bar is open', () => {
  const css = fs.readFileSync(new URL('../../apps/web/redesign.css', import.meta.url), 'utf8');
  assert.match(css, /\.studio\.app:has\(#actBar:not\(\[hidden\]\)\)\s+\.bot-hint\s*\{\s*display:\s*none\s*!important;?\s*\}/);
});