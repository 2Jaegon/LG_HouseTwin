// 한 벽면으로 이어진 도면·스캔 구간. 판정용 원본 벽은 합치거나 바꾸지 않는다.
// recommender/wallspan.py와 같은 허용 오차·순서 (m).
const LINE_M = 0.025, JOIN_M = 0.03, ANGLE_SIN = Math.sin(Math.PI / 180);
const length = (w) => Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
const height = (w) => w.measured?.height_m || w.scanned?.height_m || 0;

export function wallChains(walls) {
  const remaining = [...walls], out = [];
  while (remaining.length) {
    const root = remaining.shift(), a = root.start, L = length(root);
    const u = L ? [(root.end[0] - a[0]) / L, (root.end[1] - a[1]) / L] : [1, 0];
    const along = (p) => (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1];
    const sameLine = (w) => {
      const size = length(w);
      if (!L || !size) return false;
      const cross = Math.abs(u[0] * (w.end[1] - w.start[1]) - u[1] * (w.end[0] - w.start[0])) / size;
      const distance = Math.max(...[w.start, w.end].map((p) => Math.abs(u[0] * (p[1] - a[1]) - u[1] * (p[0] - a[0]))));
      return cross <= ANGLE_SIN && distance <= LINE_M
        && Math.abs((w.thickness_m || .1) - (root.thickness_m || .1)) <= .02
        && Math.abs(height(w) - height(root)) <= .05;
    };
    let lo = 0, hi = L, changed = true;
    const ids = new Set([root.wall_id]);
    while (changed) {
      changed = false;
      for (const w of [...remaining]) {
        if (!sameLine(w)) continue;
        const [x, y] = [along(w.start), along(w.end)].sort((a, b) => a - b);
        if (x > hi + JOIN_M || y < lo - JOIN_M) continue;
        lo = Math.min(lo, x); hi = Math.max(hi, y);
        ids.add(w.wall_id); remaining.splice(remaining.indexOf(w), 1); changed = true;
      }
    }
    out.push({ wall_id: root.wall_id, wall_ids: walls.filter((w) => ids.has(w.wall_id)).map((w) => w.wall_id),
      start: [a[0] + lo * u[0], a[1] + lo * u[1]], end: [a[0] + hi * u[0], a[1] + hi * u[1]] });
  }
  return out;
}

// 벽면을 나누는 벽: 벽면에서 이만큼 안에 닿고 이만큼 넘게 뻗은 벽, 양 끝 이만큼 안은 모서리 (recommender/wallspan.py face_span과 같은 값)
const FACE_TOUCH_M = .15, FACE_REACH_M = .3, FACE_END_M = .15;

/** chain 가운데 누른 쪽 점(toward)이 든 벽면. 그 쪽으로 뻗어 나온 다른 벽(주방·발코니 사이 벽 등)이 나누고, 뒤쪽에만 붙은 벽은 안 나눈다.
 *  toward가 없거나 나누는 벽이 없으면 chain 그대로 (지예 12-22: 주방 벽을 눌렀는데 발코니 벽도 같이 골라짐) */
export function faceSpan(chain, walls, toward) {
  const a = chain.start, b = chain.end, L = Math.hypot(b[0] - a[0], b[1] - a[1]);
  if (!toward || L < 1e-9) return chain;
  const u = [(b[0] - a[0]) / L, (b[1] - a[1]) / L];
  const along = (p) => (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1];
  const off = (p) => u[0] * (p[1] - a[1]) - u[1] * (p[0] - a[0]);
  const side = Math.sign(off(toward));
  if (!side) return chain;
  const ids = new Set(chain.wall_ids);
  const half = Math.max(...walls.filter((w) => ids.has(w.wall_id)).map((w) => w.thickness_m || .1)) / 2;
  const touch = half + FACE_TOUCH_M, reach = half + FACE_REACH_M, cuts = [];
  for (const w of walls) {
    if (ids.has(w.wall_id)) continue;
    const [[s0, d0], [s1, d1]] = [w.start, w.end].map((q) => [along(q), side * off(q)]);
    if (Math.min(d0, d1) > touch || Math.max(d0, d1) < reach) continue; // 이 벽면에 닿아 누른 쪽으로 뻗은 벽만
    const ss = Math.abs(d1 - d0) > 1e-6 // 벽면 앞 띠(0 ~ reach) 안에서 차지하는 자리
      ? [0, reach].map((d) => s0 + (s1 - s0) * (Math.min(Math.max(d, Math.min(d0, d1)), Math.max(d0, d1)) - d0) / (d1 - d0)) : [s0, s1];
    const h = (w.thickness_m || .1) / 2, lo = Math.min(...ss) - h, hi = Math.max(...ss) + h;
    if (hi > FACE_END_M && lo < L - FACE_END_M) cuts.push([lo, hi]);
  }
  if (!cuts.length) return chain;
  let sc = Math.min(Math.max(along(toward), 0), L);
  for (const [lo, hi] of cuts) if (lo < sc && sc < hi) sc = sc - lo < hi - sc ? lo - 1e-6 : hi + 1e-6; // 나누는 벽 두께 안이면 가까운 쪽
  const mids = (keep) => cuts.filter(keep).map(([x, y]) => (x + y) / 2); // 끝은 나누는 벽 가운데 선 (모서리 벽과 같게)
  const lo = Math.max(0, ...mids(([, y]) => y <= sc)), hi = Math.min(L, ...mids(([x]) => x >= sc));
  // 3D 벽은 문·창 둘레로 같은 이름 조각이 여럿이라 조각 하나라도 이 구간에 들면 그 벽
  const inside = (w) => { const x = along(w.start), y = along(w.end); return Math.min(Math.max(x, y), hi) - Math.max(Math.min(x, y), lo) > .01; };
  const members = [...new Set(chain.wall_ids)].filter((id) => walls.some((w) => w.wall_id === id && inside(w)));
  if (!members.length || hi - lo < .01) return chain;
  return { wall_id: members[0], wall_ids: members, start: [a[0] + lo * u[0], a[1] + lo * u[1]], end: [a[0] + hi * u[0], a[1] + hi * u[1]] };
}

/** Saved furniture keeps the exact wall members used when it was placed. */
export function selectableWallChains(walls, runs = []) {
  const used = new Set(), saved = [];
  for (const run of runs) {
    const ids = run.wall_ids || [run.wall_id];
    saved.push(...wallChains(walls.filter((w) => ids.includes(w.wall_id))));
    ids.forEach((id) => used.add(id));
  }
  const order = new Map(walls.map((w, i) => [w.wall_id, i]));
  return [...wallChains(walls.filter((w) => !used.has(w.wall_id))), ...saved]
    .sort((a, b) => order.get(a.wall_id) - order.get(b.wall_id));
}
