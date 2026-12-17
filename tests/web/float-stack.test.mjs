import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// 오른쪽 아래에 떠 있는 것들은 아래부터 하우니 단추 → 구매·설치 → 우리 집 맞추기 카드로 쌓는다 (12-16 지예).
// 예전엔 셋이 서로 모르는 숫자(하우니 위 끝 92px, 구매·설치 88px, 맞추기 카드 104px)라 사이드바를 접으면 겹쳤다.
// 실제 겹침은 tests/e2e/float_overlap.js로 창 폭·상태마다 잰다.
const read = (f) => fs.readFileSync(new URL(`../../apps/web/${f}`, import.meta.url), 'utf8');
const studio = read('studio.css'), redesign = read('redesign.css'), remodel = read('js/remodel.js');

test('purchase card sits above the Hauni button (24 + 68 + 12 gap)', () => {
  assert.match(studio, /\.studio:not\(\.app\) \.side \{ margin: 0 12px 104px 0; \}/);
  assert.doesNotMatch(studio, /\.studio:not\(\.app\) \.side \{ margin: 0 12px 88px 0; \}/);
});

test('setup guide sits above the purchase card when the sidebar is folded', () => {
  assert.match(remodel, /new ResizeObserver\(\(\[e\]\) => [^\n]*setProperty\("--order-card-h", `\$\{e\.target\.offsetHeight\}px`\)\)\.observe\(document\.getElementById\("orderBar"\)\)/);
  assert.match(redesign, /\.studio\.lib-folded:not\(\.app\) \.setup-guide \{ bottom: calc\(104px \+ var\(--order-card-h, 0px\) \+ 12px\); \}/);
});

test('narrow screens put the Hauni tip under the button, not over the switch row', () => {
  assert.match(redesign, /\.studio\.app \.bot-hint \{ top: calc\(100% \+ 8px\); bottom: auto; right: 0; border-radius: 16px 4px 16px 16px; \}/);
});

// 이 줄은 redesign.css의 @media (max-width: 699px) 묶음 안에 있다 (태블릿은 막대와 단추가 안 겹친다)
test('phone hides the Hauni button while the selection action bar is open', () => {
  assert.match(redesign, /\n\.studio\.app:has\(#actBar:not\(\[hidden\]\)\) \.bot:not\(\.open\) \{ display: none; \}/);
});

// 고른 제품 위에 뜨는 도구 막대는 물건을 따라다녀서, 물건이 3D 아래쪽에 있으면 하우니 단추·말풍선·미니맵 밑으로 들어갔다.
// 막대가 그런 것과 겹치면 그 위로 올린다 (가장 아래 것부터 차례로, 틈 8px).
import { liftAbove } from '../../apps/web/js/floatclear.js';

test('action bar is lifted above floating buttons it would cover', () => {
  const bot = { left: 880, right: 948, top: 560, bottom: 628 }, hint = { left: 600, right: 860, top: 570, bottom: 616 };
  assert.equal(liftAbove({ left: 700, right: 980, top: 540, height: 60 }, [hint, bot]), 560 - 8 - 60);
  assert.equal(liftAbove({ left: 100, right: 380, top: 540, height: 60 }, [hint, bot]), 540); // 옆이 비면 그대로
  assert.equal(liftAbove({ left: 700, right: 980, top: 300, height: 60 }, [hint, bot]), 300); // 위에 있으면 그대로
  const hint2 = { ...hint, top: 568 }; // 말풍선 위로 올린 막대 아래 끝이 단추 위 끝에 딱 닿으면 틈 8px만큼 더
  assert.equal(liftAbove({ left: 700, right: 980, top: 540, height: 60 }, [hint2, bot]), 560 - 8 - 60);
  const card = { left: 640, right: 948, top: 440, bottom: 552 };
  assert.equal(liftAbove({ left: 700, right: 980, top: 540, height: 60 }, [hint, bot, card]), 440 - 8 - 60); // 올린 자리에서 또 걸리면 그 위로
});
