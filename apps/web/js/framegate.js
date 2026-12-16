// 3D를 이번 장에 다시 그릴지 (viewer.js renderFrame). 바뀌는 것이 없으면 방금 곱게 그린 장을 그대로 둔다.
// 걸어 보기도 편집기도 같다. 편집기는 손을 대면(마우스·키·휠, viewer API) 바로 깨고, 쉬는 동안에도 가끔 다시 그린다.
export const QUIET_MS = 500; // 마지막으로 움직인 뒤 이만큼 지나야 쉰다 (그 사이에 가볍게 그린 장이 곱게 바뀐다)
const WALK_EVERY_MS = 150, EDIT_EVERY_MS = 400; // 쉬는 동안 다시 그리는 간격. 걸을 때는 다시 걸을 때 첫 장이 안 밀리게 더 자주

export const quietEvery = (walk) => (walk ? WALK_EVERY_MS : EDIT_EVERY_MS);

/** true면 이번 장은 건너뛴다. 시각은 performance.now() ms */
export function quietSkip({ walk, forceLite, sunBusy, now, lastBusy, wakeAt, drawnAt }) {
  if (forceLite || sunBusy) return false;
  return now - Math.max(lastBusy, wakeAt) > QUIET_MS && now - drawnAt < quietEvery(walk);
}

// '3D로 만드는 중' 화면(makeflow.js)이 편집기를 덮고 있으면(inert) 사람이 못 본다. 매 장 곱게 그리면 그 화면이 버벅인다.
// 가끔만 그려 셰이더·그림자를 미리 데워 두고, 덮개가 걷히면 평소대로 그린다
export const COVERED_EVERY_MS = 1200; // 600이면 휴대폰에서 그리는 데만 시간의 30% 넘게 썼다
export const coveredSkip = (covered, now, drawnAt) => covered && now - drawnAt < COVERED_EVERY_MS;
