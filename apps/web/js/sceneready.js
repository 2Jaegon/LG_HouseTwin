// '3D를 다 그렸다' 신호. viewer.js가 보내고, 만드는 중 화면(makeflow.js)이 밑에서 3D가 다 그려지길 기다린다.
export const SCENE_READY = "lgb:scene-ready";
export const MADE = "lgb:made"; // 만드는 중 화면이 닫혀 3D 화면이 보이기 시작했다
const CHECK_MS = 120;
const MAX_CHECKS = 100; // 곁딸린 파일이 끝없이 오면 12초쯤에서 그만 기다린다

/** 3D 파일을 붙인 뒤(ok=false면 못 받음), 가구 모델·무늬까지 다 받고 화면에 그릴 틈을 두고 알린다.
 *  rAF가 아니라 타이머를 쓴다: 뒤에 있는 탭에서도 신호가 가야 집이 열린다 */
export function announceScene(url, ok, busy = () => false, target = document, wait = (f) => setTimeout(f, CHECK_MS)) {
  let quiet = 0, checks = 0;
  const check = () => {
    quiet = busy() ? 0 : quiet + 1;
    if (!ok || quiet >= 2 || ++checks >= MAX_CHECKS) target.dispatchEvent(Object.assign(new Event(SCENE_READY), { url, ok }));
    else wait(check);
  };
  wait(check);
}

/** 집 pid의 3D가 다 그려질 때까지. → true(그렸다) | false(못 받았거나 timeoutMs 지남) */
export function waitScene(pid, target = document, timeoutMs = 25000) {
  return new Promise((resolve) => {
    const done = (ok) => { clearTimeout(timer); target.removeEventListener(SCENE_READY, on); resolve(ok); };
    const on = (e) => { if (e.url.includes(`/projects/${pid}/`)) done(e.ok); };
    const timer = setTimeout(done, timeoutMs, false);
    target.addEventListener(SCENE_READY, on);
  });
}

/** 셰이더를 브라우저가 따로 만들게 하고(compileAsync), 그동안 busy로 그리기를 쉬게 한다.
 *  처음 그릴 때 한꺼번에 만들면 화면이 1~2초 멈춘다 ('3D로 만드는 중' 화면이 버벅였다). maxMs가 지나면 그냥 그린다 */
export function shaderGate(maxMs = 3000) {
  let n = 0;
  return {
    get busy() { return n > 0; },
    /** obj만 준비하고 빛·그림자는 target 장면 기준. 놓은 제품까지 넣으면 그 사이 다시 그려 지운 재질에서 three가 오류를 내고 멈춘다 */
    prepare(renderer, obj, camera, target = obj) {
      if (!renderer?.compileAsync) return Promise.resolve();
      n += 1;
      let job, timer;
      try { job = Promise.resolve(renderer.compileAsync(obj, camera, target)).catch(() => {}); } catch { job = Promise.resolve(); }
      return Promise.race([job, new Promise((r) => (timer = setTimeout(r, maxMs)))]).then(() => { clearTimeout(timer); n -= 1; });
    },
  };
}
