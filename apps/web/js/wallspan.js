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
