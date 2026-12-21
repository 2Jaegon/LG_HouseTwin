import test from 'node:test';
import assert from 'node:assert/strict';
import { stayOnBack } from '../../apps/web/js/backguard.js';

// 편집기에서 브라우저 뒤로 가기(마우스 옆 단추·트랙패드 밀기 포함)는 열린 창·모드를 닫고 편집기에 남는다 (지예 12-21:
// 영역·설비나 치수 재기를 하다 뒤로 가면 처음 업로드 화면으로 가서 처음부터 다시 해야 했다).

function fakeWindow() {
  const L = {};
  const stack = [{ state: null }];
  let i = 0;
  const win = {
    addEventListener: (t, f) => ((L[t] ||= []).push(f)),
    removeEventListener: (t, f) => (L[t] = (L[t] || []).filter((x) => x !== f)),
    history: {
      get state() { return stack[i].state; },
      get length() { return stack.length; },
      pushState(s) { stack.splice(i + 1); stack.push({ state: s }); i++; },
    },
  };
  const fire = (t, e = {}) => (L[t] || []).forEach((f) => f(e));
  const back = () => { i--; fire('popstate', { state: stack[i].state }); };
  return { win, fire, back, at: () => i };
}
const btn = (shown = true) => { const b = { clicks: 0, click() { this.clicks++; }, getClientRects: () => (shown ? [1] : []) }; return b; };
const fakeDoc = (map) => {
  const keys = [];
  return { keys, querySelectorAll: (s) => map[s] || [], body: { dispatchEvent: (e) => keys.push(e.key) } };
};

test('a user press arms one guard entry; back pops it and stays', () => {
  const { win, fire, back, at } = fakeWindow();
  const doc = fakeDoc({});
  const off = stayOnBack({ win, doc, KeyEvent: class { constructor(t, o) { this.key = o.key; } } });
  assert.equal(win.history.length, 1); // 아무것도 안 누르면 넣지 않는다 (브라우저가 이런 항목은 건너뛴다)
  fire('pointerdown');
  fire('pointerdown');
  assert.equal(win.history.length, 2); // 한 번만
  back();
  assert.equal(at(), 0); // 첫 화면 쪽으로 더 가지 않는다
  fire('pointerdown');
  assert.equal(win.history.length, 2); // 다시 누르면 다시 막는다
  off();
  fire('pointerdown');
  back();
  assert.equal(at(), 0);
});

test('back closes the topmost open window first, else sends Escape', () => {
  const { win, fire, back } = fakeWindow();
  const hp = btn(), insp = btn(), hidden = btn(false);
  const doc = fakeDoc({ '#mvClose': [hidden], '#hpClose': [hp], '#inspClose': [insp] });
  stayOnBack({ win, doc, KeyEvent: class { constructor(t, o) { this.key = o.key; } } });
  fire('pointerdown'); back();
  assert.equal(hp.clicks, 1); // 영역·설비 창이 고른 것 판보다 먼저
  assert.equal(insp.clicks, 0);
  assert.equal(hidden.clicks, 0);
  const none = fakeDoc({});
  const w2 = fakeWindow();
  stayOnBack({ win: w2.win, doc: none, KeyEvent: class { constructor(t, o) { this.key = o.key; } } });
  w2.fire('keydown'); w2.back();
  assert.deepEqual(none.keys, ['Escape']); // 열린 창이 없으면 Esc와 같게 (모드 끝내기)
});

test('a page state pushed above the guard (product detail) is left to its owner', () => {
  const { win, fire, back } = fakeWindow();
  const hp = btn();
  const doc = fakeDoc({ '#hpClose': [hp] });
  stayOnBack({ win, doc, KeyEvent: class { constructor(t, o) { this.key = o.key; } } });
  fire('pointerdown');
  win.history.pushState({ hdProductDetail: 'p_1' }); // wallrun.js 제품 상세
  back(); // 상세만 닫힌다 (wallrun이 한다)
  assert.equal(hp.clicks, 0);
  back(); // 이제 막아 둔 항목이 빠진다 → 창 닫기
  assert.equal(hp.clicks, 1);
});

test('a page already pressed (just made the house) is guarded right away', () => {
  const { win, back } = fakeWindow();
  win.navigator = { userActivation: { hasBeenActive: true } };
  const hp = btn();
  stayOnBack({ win, doc: fakeDoc({ '#hpClose': [hp] }), KeyEvent: class { constructor(t, o) { this.key = o.key; } } });
  assert.equal(win.history.length, 2);
  back();
  assert.equal(hp.clicks, 1);
});
