// 채광 북쪽: 평면 나침반 돌리기와 '방위 미정' 한 줄.
// 주소는 해 위치만 알려 준다. 집이 어느 쪽을 보는지는 도면 방위표(plan)나 직접 돌린 나침반(manual)으로만 안다 (sim/orientation.py)
const KNOWN = { plan: "도면 방위표에서 읽은 북쪽이에요. 평면의 나침반을 끌어 돌리면 바꿀 수 있어요",
  manual: "평면의 나침반으로 맞춘 북쪽이에요. 나침반을 끌어 돌리거나 숫자를 고쳐 바꿀 수 있어요" };
const UNKNOWN_TIP = "집이 어느 쪽을 보는지 아직 몰라 큰 창을 남쪽으로 보고 계산했어요. 평면의 나침반을 끌어 북쪽을 맞추거나 각도를 적어 주세요. 도면에 방위표(N 화살표)가 있으면 도면을 올릴 때 자동으로 읽어요";

/** 나침반 가운데 (cx, cy)에서 누른 곳 (px, py) 쪽을 북쪽으로: 집 좌표 각도 (평면 위쪽에서 시계 방향, 정수 0~359).
 *  viewDeg: 평면을 돌려 본 각도 (나침반은 northDeg + viewDeg로 그려진다) */
export function compassNorth(cx, cy, px, py, viewDeg = 0) {
  const screen = (Math.atan2(px - cx, -(py - cy)) * 180) / Math.PI;
  return ((Math.round(screen - viewDeg) % 360) + 360) % 360;
}

/** 사이드바에 쓸 것: known(도면·직접으로 정했나), deg(숫자만), line(모를 때 한 줄), tip(설명은 툴팁으로) */
export function northInfo(site) {
  const has = site?.north_deg != null;
  const known = has && site.north_basis in KNOWN;
  return { known, deg: has ? Math.round(site.north_deg) % 360 : null,
    line: known ? "" : "방위 미정 · 큰 창을 남쪽으로 가정했어요", tip: known ? KNOWN[site.north_basis] : UNKNOWN_TIP };
}
