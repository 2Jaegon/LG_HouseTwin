// '3D로 만드는 중' 게이지 한 걸음 (makeflow.js가 쓴다). 순수 계산이라 node 테스트로 본다: tests/web/makegauge.test.mjs
// 게이지는 실제 진행(target)을 넘지 않고, 기다리는 동안에는 PLAY_SEC보다 빨리 차지 않는다.
export const PLAY_SEC = 7;
const FOLLOW_SEC = 0.35; // 실제 진행을 따라붙는 빠르기
// 한 걸음에 쳐 주는 가장 긴 시간. 0.1초였을 때는 화면이 초당 2번만 그려지면 7초짜리가 39초 걸렸다.
// 탭이 뒤에 있으면 타이머가 1초에 한 번 돈다. 그 한 번을 온전히 쳐 줘야 실제 시간대로 간다.
const MAX_STEP_SEC = 1;

/** 지금 보이는 값 shown(0~1)에서 dtSec초 뒤에 보일 값. 뒤로 가지 않는다.
 *  playSec: 0에서 다 차기까지 가장 짧은 시간. 3D를 다 그렸으면 짧게 줘서 바로 넘어간다 */
export function stepGauge(shown, target, dtSec, playSec = PLAY_SEC) {
  const dt = Math.max(0, Math.min(MAX_STEP_SEC, dtSec));
  const follow = shown + (target - shown) * (1 - Math.exp(-dt / FOLLOW_SEC));
  const next = Math.max(shown, Math.min(follow, shown + dt / playSec));
  return target >= 1 && 1 - next < 0.002 ? 1 : next;
}
