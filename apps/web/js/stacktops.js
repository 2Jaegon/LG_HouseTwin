// 올려 두는 가전(전자레인지·정수기·TV 등)이 올라설 수 있는 윗면. 서버 Service._surfaces와 같은 규칙이어야
// 끄는 동안 화면에 올라간 높이와 놓은 뒤 저장된 높이가 같다 (tests/integration/test_drag_onto_top.py가 목록을 맞춰 본다)
export const PRODUCT_HOSTS = new Set([
  "decor:table", "decor:coffee", "decor:desk", "decor:dresser", "decor:basecab", "decor:island", "decor:islandtable", "decor:tvstand",
  "decor:cab_sink", "decor:cab_drawer", "decor:cab_dishwasher", "decor:cab_counter",
  "decor:cab_base", "decor:cab_cooktop_base", "decor:cab_corner", "decor:cab_island_storage",
]);
export const SCANNED_TOPS = new Set(["table", "storage"]); // 스캔한 탁자·수납장
export const PRODUCT_SURFACE_MAX_M = 1.2; // 이보다 높은 윗면에는 올리지 않는다

// 폭 축 방향 a(라디안)인 w×d 사각형 윗면
const top = (id, [cx, cz], a, w, d, y) => ({
  id, top: y,
  has: ([x, z]) => {
    const dx = x - cx, dz = z - cz;
    return Math.abs(dx * Math.cos(a) + dz * Math.sin(a)) <= w / 2 && Math.abs(-dx * Math.sin(a) + dz * Math.cos(a)) <= d / 2;
  },
});

/** 놓은 가구·장·식기세척기 위 상판 중 받침이 되는 윗면 [{id, top, has([x,z])}]. skipId = 지금 들고 있는 것 */
export function placementTops(list, skipId = null) {
  const out = [];
  for (const p of list || []) {
    if (!p.size_m || p.placement_id === skipId) continue;
    const yaw = (p.yaw_rad ?? Math.PI / 2) - Math.PI / 2;
    const y = Number(p.base_m || 0) + p.size_m[1];
    if (PRODUCT_HOSTS.has(p.sku) && y <= PRODUCT_SURFACE_MAX_M) out.push(top(p.placement_id, p.center_xz, yaw, p.size_m[0], p.size_m[2], y));
    const c = p.slot; // 식기세척기 위로 이어진 상판
    if (c && c.look !== "tallcab" && c.top_m <= PRODUCT_SURFACE_MAX_M) {
      const u = (c.right_m - c.left_m) / 2, f = p.yaw_rad ?? Math.PI / 2;
      out.push(top(p.placement_id, [p.center_xz[0] + Math.cos(yaw) * u + Math.cos(f) * c.off_m, p.center_xz[1] + Math.sin(yaw) * u + Math.sin(f) * c.off_m],
        yaw, p.size_m[0] + c.left_m + c.right_m, c.depth_m, Number(c.top_m)));
    }
  }
  return out;
}

/** xz 자리에서 올라설 가장 높은 윗면 {id, top} (없으면 null = 바닥) */
export const hostAt = (tops, xz) => tops.reduce((m, t) => (t.top > (m?.top ?? 0) && t.has(xz) ? t : m), null);
export const topAt = (tops, xz) => hostAt(tops, xz)?.top ?? 0;
