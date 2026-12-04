// 돌하우스 컷어웨이: 카메라 쪽 벽은 허리 높이로 잘라서 집 안이 보이게 한다.
// (예전에는 반투명으로 만들었는데, 각도에 따라 어떤 벽은 유리처럼 비치고 어떤 벽은 서 있어 이상해 보였다)
export const CUT_H = 1.0;        // 잘린 벽 높이 (m). 문·창이 어디 있는지는 보일 만큼
const IN = 0.35, OUT = 0.2;      // 가운데→벽 방향과 가운데→카메라 방향이 이만큼 같으면 자른다. 한 번 잘리면 OUT 밑으로 가야 다시 선다
const TOP_DEG = 70;              // 이보다 가파르게 내려다보면 가릴 게 없어 자르지 않는다

/** 벽(가운데 x, z)을 자를지. center = 집 가운데, cam = 카메라 (x, z), pitchDeg = 내려다보는 각도, was = 지금 잘려 있는지 */
export function isCut(wall, center, cam, pitchDeg, was) {
  if (pitchDeg >= TOP_DEG) return false;
  const wx = wall[0] - center[0], wz = wall[1] - center[1], cx = cam[0] - center[0], cz = cam[1] - center[1];
  const wl = Math.hypot(wx, wz), cl = Math.hypot(cx, cz);
  if (wl < 0.3 || cl < 1e-6) return false;
  const d = (wx * cx + wz * cz) / (wl * cl);
  return d > (was ? OUT : IN);
}
