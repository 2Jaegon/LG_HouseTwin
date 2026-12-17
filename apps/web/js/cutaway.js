// 카메라 쪽 벽 고르기. 화면의 벽은 흐리게 하지 않는다 (지예 12-17: 벽이 투명하게 보이는 것 없앰).
// 지금은 추천 배치 사진(viewer previewShot)이 카메라를 가리는 벽을 찍는 동안만 숨길 때 쓴다 (wallFade < 1인 벽).
// 값은 예전 흐리기 정도 그대로라 0~1 사이로 카메라 쪽일수록 작다.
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
