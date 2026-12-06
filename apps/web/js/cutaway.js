// 돌하우스 보기: 카메라 쪽 벽을 흐리게 해서 집 안이 보이게 한다.
// 예전에는 12%까지 비치고 경계에서 확 바뀌어서, 돌리다 보면 벽이 통째로 사라졌다 나타났다.
// 이제는 FADE 밑으로는 안 흐리고, 카메라 방향과 내려다보는 각도에 따라 서서히 흐려진다.
export const FADE = 0.3;          // 가장 흐릴 때 불투명도 (벽 면은 계속 보일 만큼)
const LO = 0.15, HI = 0.6;        // 가운데→벽, 가운데→카메라 방향이 LO만큼 같으면 흐려지기 시작, HI면 FADE
const TOP_LO = 50, TOP_HI = 70;   // 이보다 가파르게 내려다보면 가릴 게 없어 서서히 원래대로

const smooth = (a, b, x) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** 벽(가운데 x, z)의 불투명도 배율. center = 집 가운데, cam = 카메라 (x, z), pitchDeg = 내려다보는 각도 */
export function wallFade(wall, center, cam, pitchDeg) {
  const wx = wall[0] - center[0], wz = wall[1] - center[1], cx = cam[0] - center[0], cz = cam[1] - center[1];
  const wl = Math.hypot(wx, wz), cl = Math.hypot(cx, cz);
  if (wl < 0.3 || cl < 1e-6) return 1;
  const d = (wx * cx + wz * cz) / (wl * cl);
  const k = smooth(LO, HI, d) * (1 - smooth(TOP_LO, TOP_HI, pitchDeg));
  return k <= 0 ? 1 : k >= 1 ? FADE : 1 - (1 - FADE) * k;
}
