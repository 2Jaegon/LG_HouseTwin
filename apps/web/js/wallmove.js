// 발코니 확장: 고른 벽을 수직으로 끌 때의 화면 계산. 좌표는 room.json과 같은 [x, z] m.
// 옮긴 뒤 닿은 벽이 늘고 주는 것·새시와 합치기·저장은 서버(worker/wall_edit.move_wall)가 한다.
export const SNAP_M = 0.1;  // 나란한 벽 줄·면에서 이 안이면 붙는다
export const GRID_M = 0.01; // 아니면 10 mm 단위
const PARALLEL_SIN = 0.09;  // 서버와 같다 (약 5°)
const MIN_OVERLAP_M = 0.1;

const unit = (w) => {
  const dx = w.end[0] - w.start[0], dz = w.end[1] - w.start[1], L = Math.hypot(dx, dz) || 1;
  return [dx / L, dz / L];
};

/** 벽에 수직이고 집 가운데(모든 벽 끝점의 평균)에서 멀어지는 쪽. 서버 wall_edit.outward와 같은 식 */
export function outward(w, walls) {
  const [ux, uz] = unit(w), n = [-uz, ux];
  const pts = walls.flatMap((x) => [x.start, x.end]);
  const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length, cz = pts.reduce((s, p) => s + p[1], 0) / pts.length;
  const mx = (w.start[0] + w.end[0]) / 2, mz = (w.start[1] + w.end[1]) / 2;
  return (mx - cx) * n[0] + (mz - cz) * n[1] >= 0 ? n : [-n[0], -n[1]];
}

/** 점 p가 벽 줄에서 바깥쪽으로 얼마나 (m, 안쪽은 -) */
export function pullDistance(w, p, walls) {
  const n = outward(w, walls);
  return (p[0] - w.start[0]) * n[0] + (p[1] - w.start[1]) * n[1];
}

/** 끌다가 멈출 곳: 나란하고 길이가 겹치는 다른 벽의 가운데 줄(합치기)과 맞닿는 면. [{d, kind: "line" | "face", wall_id}] */
export function moveStops(w, walls) {
  const [ux, uz] = unit(w), n = outward(w, walls), L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
  const along = (p) => (p[0] - w.start[0]) * ux + (p[1] - w.start[1]) * uz;
  const out = [];
  for (const x of walls) {
    if (x.wall_id === w.wall_id) continue;
    const [vx, vz] = unit(x);
    if (Math.abs(ux * vz - uz * vx) > PARALLEL_SIN) continue;
    const a = along(x.start), b = along(x.end);
    if (Math.min(L, Math.max(a, b)) - Math.max(0, Math.min(a, b)) < MIN_OVERLAP_M) continue;
    const mid = [(x.start[0] + x.end[0]) / 2, (x.start[1] + x.end[1]) / 2];
    const d = (mid[0] - w.start[0]) * n[0] + (mid[1] - w.start[1]) * n[1];
    const gap = ((w.thickness_m || 0.1) + (x.thickness_m || 0.1)) / 2;
    out.push({ d, kind: "line", wall_id: x.wall_id }, { d: d - Math.sign(d) * gap, kind: "face", wall_id: x.wall_id });
  }
  return out;
}

/** 끈 거리 d를 붙일 자리. free(Alt)면 붙지 않고 1 mm 단위 → {d, stop} */
export function snapMove(w, d, walls, { free = false, tol = SNAP_M } = {}) {
  if (free) return { d: Math.round(d * 1000) / 1000, stop: null };
  let stop = null;
  for (const s of moveStops(w, walls)) if (Math.abs(s.d - d) <= tol && (!stop || Math.abs(s.d - d) < Math.abs(stop.d - d))) stop = s;
  return stop ? { d: Math.round(stop.d * 1000) / 1000, stop: { ...stop, d: Math.round(stop.d * 1000) / 1000 } } : { d: Math.round(d / GRID_M) * GRID_M, stop: null };
}

/** 새시까지: 바깥쪽으로 가장 가까운 나란한 벽의 가운데 줄까지 거리 (없으면 null) */
export function sashDistance(w, walls) {
  const ds = moveStops(w, walls).filter((s) => s.kind === "line" && s.d > 0.05).map((s) => s.d);
  return ds.length ? Math.round(Math.min(...ds) * 1000) / 1000 : null;
}

/** 바깥쪽으로 d 옮긴 벽 자리 {start, end} */
export function movedSeg(w, d, walls) {
  const [nx, nz] = outward(w, walls), r = (v) => Math.round(v * 1000) / 1000;
  return { start: [r(w.start[0] + nx * d), r(w.start[1] + nz * d)], end: [r(w.end[0] + nx * d), r(w.end[1] + nz * d)] };
}
