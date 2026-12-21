// 편집기에서 브라우저 뒤로 가기: 열린 창·모드를 닫고 편집기에 남는다 (지예 12-21).
// 집을 만든 첫 화면(#/new)이 바로 뒤 기록이라, 마우스 옆 단추·트랙패드 밀기·뒤로 가기 한 번에 처음 업로드 화면으로 돌아갔다.
// 사람이 누를 때마다 같은 주소로 기록을 하나 넣어 둔다 (누르지 않고 넣은 기록은 크롬이 뒤로 가기에서 건너뛴다).
// 뒤로 가기로 그 기록이 빠지면 맨 위 창의 닫기를 누르고, 열린 창이 없으면 Esc를 보낸다.

// 위에 뜨는 창부터. 보이는 것 중 처음 것 하나만 닫는다
export const CLOSERS = [
  "#pdClose", "#mvClose", "#wcClose", "#hoClose", "#pfClose", "#renderClose", "#extraClose", "#keysClose", "#orderClose",
  "#hpClose", "#hpDone", "#measureCancel", "#drClose", "#reCeilClose", "#rePalClose", "#wmClose", "#botClose", "#inspClose",
];

export function topCloser(doc) {
  for (const s of CLOSERS) for (const b of doc.querySelectorAll(s)) if (b.getClientRects().length) return b;
  return null;
}

/** 편집기에 붙인다. 돌려준 함수로 뗀다 */
export function stayOnBack({ win = window, doc = document, KeyEvent = globalThis.KeyboardEvent } = {}) {
  const ours = (s) => !!s?.lgbStay;
  let last = win.history.state;
  const arm = () => {
    if (win.history.state) return; // 우리 것이 이미 있거나 다른 화면(제품 상세 등)이 쓴 기록 위
    win.history.pushState({ lgbStay: true }, "");
    last = win.history.state;
  };
  const onPop = () => {
    const was = last;
    last = win.history.state;
    if (!ours(was) || ours(last)) return; // 남이 넣은 기록(제품 상세)은 그쪽이 닫는다
    const b = topCloser(doc);
    if (b) b.click();
    else doc.body.dispatchEvent(new KeyEvent("keydown", { key: "Escape", bubbles: true }));
  };
  if (win.navigator?.userActivation?.hasBeenActive) arm(); // 막 '3D로 만들기'를 누른 같은 문서: 바로 막아도 크롬이 건너뛰지 않는다
  win.addEventListener("pointerdown", arm, true);
  win.addEventListener("keydown", arm, true);
  win.addEventListener("popstate", onPop);
  return () => {
    win.removeEventListener("pointerdown", arm, true);
    win.removeEventListener("keydown", arm, true);
    win.removeEventListener("popstate", onPop);
  };
}
